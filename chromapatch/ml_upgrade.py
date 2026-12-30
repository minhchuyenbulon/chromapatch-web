import json
import math
import os
from pathlib import Path
import re
import sqlite3
from datetime import datetime

import gradio as gr
import numpy as np

try:
    import cv2
except ImportError:
    cv2 = None

DB_DEFAULT = "/content/CHROMAPATCH/data/chromapatch.db"
MEM_JSON_PATH = "/content/CHROMAPATCH/data/verified_color_memory.json"


def _get_db_path(db=None):
    if db is not None:
        p = getattr(db, "db_path", getattr(db, "path", None))
        if p:
            return str(p)
    return DB_DEFAULT


def ciede2000(lab1, lab2):
    """Tính khoảng cách màu tri giác chuẩn quốc tế CIEDE2000 (ΔE00)."""
    L1, a1, b1 = float(lab1[0]), float(lab1[1]), float(lab1[2])
    L2, a2, b2 = float(lab2[0]), float(lab2[1]), float(lab2[2])

    C1 = math.sqrt(a1 * a1 + b1 * b1)
    C2 = math.sqrt(a2 * a2 + b2 * b2)
    C_bar = 0.5 * (C1 + C2)
    C_bar7 = C_bar ** 7
    G = 0.5 * (1.0 - math.sqrt(C_bar7 / (C_bar7 + 25.0 ** 7)))

    a1p = (1.0 + G) * a1
    a2p = (1.0 + G) * a2
    C1p = math.sqrt(a1p * a1p + b1 * b1)
    C2p = math.sqrt(a2p * a2p + b2 * b2)

    h1p = 0.0 if (b1 == 0 and a1p == 0) else math.degrees(math.atan2(b1, a1p)) % 360.0
    h2p = 0.0 if (b2 == 0 and a2p == 0) else math.degrees(math.atan2(b2, a2p)) % 360.0

    dLp = L2 - L1
    dCp = C2p - C1p

    if C1p * C2p == 0:
        dhp = 0.0
    elif abs(h2p - h1p) <= 180.0:
        dhp = h2p - h1p
    elif h2p - h1p > 180.0:
        dhp = h2p - h1p - 360.0
    else:
        dhp = h2p - h1p + 360.0

    dHp = 2.0 * math.sqrt(C1p * C2p) * math.sin(math.radians(0.5 * dhp))

    Lp_bar = 0.5 * (L1 + L2)
    Cp_bar = 0.5 * (C1p + C2p)

    if C1p * C2p == 0:
        hp_bar = h1p + h2p
    elif abs(h1p - h2p) <= 180.0:
        hp_bar = 0.5 * (h1p + h2p)
    elif h1p + h2p < 360.0:
        hp_bar = 0.5 * (h1p + h2p + 360.0)
    else:
        hp_bar = 0.5 * (h1p + h2p - 360.0)

    T = (
        1.0
        - 0.17 * math.cos(math.radians(hp_bar - 30.0))
        + 0.24 * math.cos(math.radians(2.0 * hp_bar))
        + 0.32 * math.cos(math.radians(3.0 * hp_bar + 6.0))
        - 0.20 * math.cos(math.radians(4.0 * hp_bar - 63.0))
    )
    d_theta = 30.0 * math.exp(-(((hp_bar - 275.0) / 25.0) ** 2))
    Cp_bar7 = Cp_bar ** 7
    RC = 2.0 * math.sqrt(Cp_bar7 / (Cp_bar7 + 25.0 ** 7))
    Lp_50_sq = (Lp_bar - 50.0) ** 2
    SL = 1.0 + (0.015 * Lp_50_sq) / math.sqrt(20.0 + Lp_50_sq)
    SC = 1.0 + 0.045 * Cp_bar
    SH = 1.0 + 0.015 * Cp_bar * T
    RT = -math.sin(math.radians(2.0 * d_theta)) * RC

    return math.sqrt(
        (dLp / SL) ** 2
        + (dCp / SC) ** 2
        + (dHp / SH) ** 2
        + RT * (dCp / SC) * (dHp / SH)
    )


def _ph_class_label(ph_val):
    if ph_val < 5.5:
        return "ACIDIC"
    elif ph_val <= 8.0:
        return "NEUTRAL"
    return "ALKALINE"


def _ph_to_hex_color(ph_val):
    """Nội suy mã màu trực quan tương ứng giá trị pH trên thanh chỉ thị."""
    stops = [
        (1.0, (220, 38, 38)),
        (3.0, (249, 115, 22)),
        (5.0, (234, 179, 8)),
        (6.5, (132, 204, 22)),
        (7.5, (16, 185, 129)),
        (9.0, (6, 182, 212)),
        (11.0, (37, 99, 235)),
        (13.5, (124, 58, 237)),
    ]
    v = max(1.0, min(14.0, float(ph_val)))
    for i in range(len(stops) - 1):
        p0, c0 = stops[i]
        p1, c1 = stops[i + 1]
        if p0 <= v <= p1:
            t = (v - p0) / (p1 - p0)
            r = int(c0[0] + t * (c1[0] - c0[0]))
            g = int(c0[1] + t * (c1[1] - c0[1]))
            b = int(c0[2] + t * (c1[2] - c0[2]))
            return f"#{r:02x}{g:02x}{b:02x}"
    return "#7c3aed"


def _render_ph_slider_preview(ph_val, ai_ph=None):
    v = float(ph_val or 7.0)
    hex_c = _ph_to_hex_color(v)
    cls_txt = _ph_class_label(v)
    diff_html = ""
    if ai_ph is not None and float(ai_ph) > 0:
        delta = v - float(ai_ph)
        sign = "+" if delta >= 0 else ""
        diff_html = f"<span style='margin-left:12px;color:#475569;'>| AI đoán: <b>{float(ai_ph):.2f}</b> (Hiệu chỉnh: <b>{sign}{delta:.2f}</b>)</span>"
    return (
        f"<div style='display:flex;align-items:center;gap:12px;padding:10px 14px;border-radius:10px;"
        f"background:#f8fafc;border:1px solid #cbd5e1;margin-top:4px;'>"
        f"<span style='display:inline-block;width:28px;height:28px;border-radius:8px;background:{hex_c};"
        f"border:2px solid #ffffff;box-shadow:0 0 0 1px #94a3b8;'></span>"
        f"<div style='font-size:14px;color:#0f172a;'>"
        f"Mức pH đang chọn: <b style='font-size:16px;color:{hex_c};'>{v:.2f}</b> "
        f"<span style='padding:2px 8px;border-radius:999px;background:#e2e8f0;font-size:12px;font-weight:700;'>{cls_txt}</span>"
        f"{diff_html}</div></div>"
    )


def _inspect_schema(conn):
    info = {}
    for tbl in ["batches", "patches", "observation_events", "color_features", "analysis_runs", "color_id_memory", "ml_models"]:
        try:
            cols = [r[1] for r in conn.execute(f"PRAGMA table_info({tbl})").fetchall()]
            info[tbl] = cols
        except Exception:
            info[tbl] = []
    return info


def _load_verified_memory(db_path):
    """Đọc toàn bộ mẫu màu đã được chuẩn hóa từ JSON memory + bảng SQLite."""
    items = {}
    if os.path.exists(MEM_JSON_PATH):
        try:
            with open(MEM_JSON_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
            for row in data:
                key = row.get("event_id") or f"{row.get('sample_code')}_{row.get('L'):.2f}_{row.get('a'):.2f}_{row.get('b'):.2f}"
                items[key] = row
        except Exception:
            pass

    if os.path.exists(db_path):
        try:
            with sqlite3.connect(db_path) as conn:
                schema = _inspect_schema(conn)
                e_cols = schema.get("observation_events", [])
                p_cols = schema.get("patches", [])
                cf_cols = schema.get("color_features", [])

                ph_candidates = [c for c in ("nominal_ph", "reference_ph", "verified_ph", "true_ph") if c in e_cols]
                if ph_candidates and cf_cols:
                    ph_col = ph_candidates[0]
                    join_p = "LEFT JOIN patches p ON e.patch_id = p.patch_id" if ("patch_id" in e_cols and "patch_id" in p_cols) else ""
                    code_col = "p.sample_code" if "sample_code" in p_cols else "e.event_id"
                    grp_col = "p.formula_group" if "formula_group" in p_cols else "''"
                    l_col = "cf.lab_l" if "lab_l" in cf_cols else ("cf.l_star" if "l_star" in cf_cols else None)
                    a_col = "cf.lab_a" if "lab_a" in cf_cols else ("cf.a_star" if "a_star" in cf_cols else None)
                    b_col = "cf.lab_b" if "lab_b" in cf_cols else ("cf.b_star" if "b_star" in cf_cols else None)

                    if l_col and a_col and b_col:
                        q = f"""
                            SELECT e.event_id, {code_col}, {grp_col}, e.{ph_col}, {l_col}, {a_col}, {b_col}
                            FROM observation_events e
                            {join_p}
                            JOIN color_features cf ON cf.event_id = e.event_id
                            WHERE e.{ph_col} IS NOT NULL
                        """
                        for r in conn.execute(q).fetchall():
                            if r[0] not in items and r[4] is not None:
                                items[r[0]] = {
                                    "event_id": r[0],
                                    "sample_code": r[1] or r[0],
                                    "formula_group": r[2] or "",
                                    "verified_ph": float(r[3]),
                                    "L": float(r[4]),
                                    "a": float(r[5]),
                                    "b": float(r[6]),
                                    "updated_at": "DB",
                                }
        except Exception:
            pass
    return list(items.values())


def apply_color_memory_calibration(lab, raw_ph, raw_conf, formula_group="", db_path=DB_DEFAULT):
    """Đối chiếu màu CIE LAB với CSDL đã học; nếu trùng màu (ΔE00 <= 1.5) thì neo sát pH đã lưu."""
    mem_list = _load_verified_memory(db_path)
    if not mem_list or lab is None:
        return raw_ph, raw_conf, None

    scored = []
    for m in mem_list:
        try:
            de = ciede2000(lab, (m["L"], m["a"], m["b"]))
            eff_de = de * (0.85 if (formula_group and m.get("formula_group") == formula_group) else 1.0)
            scored.append((eff_de, de, m))
        except Exception:
            continue

    if not scored:
        return raw_ph, raw_conf, None

    scored.sort(key=lambda x: x[0])
    _, best_raw_de, best_match = scored[0]

    neighbors = [x for x in scored[:3] if x[1] <= 5.0]
    if not neighbors:
        return raw_ph, raw_conf, {
            "matched": False,
            "nearest_code": best_match["sample_code"],
            "de00": round(best_raw_de, 2),
            "nearest_ph": round(float(best_match["verified_ph"]), 2),
        }

    w_sum = 0.0
    ph_w_sum = 0.0
    for _, d_raw, item in neighbors:
        w = 1.0 / ((d_raw + 0.12) ** 2)
        w_sum += w
        ph_w_sum += w * float(item["verified_ph"])
    mem_ph = ph_w_sum / w_sum

    if best_raw_de <= 1.5:
        alpha = 0.96
    elif best_raw_de <= 3.0:
        alpha = 0.80 - 0.25 * ((best_raw_de - 1.5) / 1.5)
    else:
        alpha = 0.45 * math.exp(-0.35 * (best_raw_de - 3.0))

    calibrated_ph = round(alpha * mem_ph + (1.0 - alpha) * float(raw_ph), 2)
    mem_conf = min(99.0, max(float(raw_conf), round(98.5 - best_raw_de * 2.2, 1)))

    return calibrated_ph, mem_conf, {
        "matched": True,
        "nearest_code": best_match["sample_code"],
        "de00": round(best_raw_de, 2),
        "nearest_ph": round(float(best_match["verified_ph"]), 2),
        "alpha": round(alpha * 100),
    }


def _apply_iqr_glare_shadow_mask(rgb_arr):
    """Loại bỏ 15% pixel phản quang lóa trắng và 15% pixel khe tối cục bộ (giữ nguyên khung ROI)."""
    arr_f = rgb_arr.astype(np.float32)
    luma = 0.299 * arr_f[:, :, 0] + 0.587 * arr_f[:, :, 1] + 0.114 * arr_f[:, :, 2]
    q15 = float(np.percentile(luma, 15))
    q85 = float(np.percentile(luma, 85))
    valid_mask = (luma >= q15) & (luma <= q85)
    if np.count_nonzero(valid_mask) < 25:
        return rgb_arr.copy()

    clean_arr = rgb_arr.copy()
    for ch in range(3):
        med_val = np.median(rgb_arr[:, :, ch][valid_mask])
        ch_data = clean_arr[:, :, ch]
        ch_data[~valid_mask] = np.uint8(med_val)
        clean_arr[:, :, ch] = ch_data
    return clean_arr


def _generate_image_variants(img):
    """Tạo 4 biến thể tiền xử lý bảo toàn nguyên vẹn khung ROI (Lọc lóa IQR, Cân bằng trắng, Làm mịn sợi)."""
    variants = [("Lượt 1: Ảnh ROI gốc chuẩn", img)]
    if img is None:
        return variants

    try:
        if isinstance(img, str) and os.path.exists(img):
            if cv2 is not None:
                bgr = cv2.imread(img)
                arr = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB) if bgr is not None else None
            else:
                from PIL import Image
                arr = np.array(Image.open(img).convert("RGB"))
        elif isinstance(img, np.ndarray):
            arr = img.copy()
        else:
            arr = np.array(img.convert("RGB"))
    except Exception:
        return variants

    if arr is None or arr.ndim != 3 or arr.shape[0] < 16 or arr.shape[1] < 16:
        return variants

    iqr_arr = _apply_iqr_glare_shadow_mask(arr)
    variants.append(("Lượt 2: Lọc điểm lóa & khe tối (IQR 15-85%)", iqr_arr))

    arr_f = iqr_arr.astype(np.float32)
    mean_rgb = np.mean(arr_f, axis=(0, 1)) + 1e-5
    gray_val = float(np.mean(mean_rgb))
    wb_arr = np.clip(arr_f * (gray_val / mean_rgb), 0, 255).astype(np.uint8)
    variants.append(("Lượt 3: Cân bằng trắng + Lọc điểm lóa", wb_arr))

    if cv2 is not None:
        denoise_arr = cv2.medianBlur(iqr_arr, 5)
    else:
        denoise_arr = iqr_arr.copy()
    variants.append(("Lượt 4: Làm mịn kết cấu sợi gạc", denoise_arr))

    return variants


def _extract_metrics_from_output(res_tuple):
    full_text = ""
    if isinstance(res_tuple, (list, tuple)):
        for item in res_tuple:
            if isinstance(item, str):
                full_text += "\n" + item
    elif isinstance(res_tuple, str):
        full_text = res_tuple

    conf = 75.0
    m_conf = re.search(r"Tin cậy\s*([0-9]+(?:\.[0-9]+)?)\s*%", full_text)
    if m_conf:
        conf = float(m_conf.group(1))

    ph_val = None
    m_ph = re.search(r"pH\s*(?:dự đoán|chẩn đoán)?\s*[:=]\s*([0-9]+(?:\.[0-9]+)?)", full_text)
    if m_ph:
        ph_val = float(m_ph.group(1))

    lab = None
    m_l = re.search(r"L\*\s*=\s*(-?[0-9]+(?:\.[0-9]+)?)", full_text)
    m_a = re.search(r"a\*\s*=\s*(-?[0-9]+(?:\.[0-9]+)?)", full_text)
    m_b = re.search(r"b\*\s*=\s*(-?[0-9]+(?:\.[0-9]+)?)", full_text)
    if m_l and m_a and m_b:
        lab = (float(m_l.group(1)), float(m_a.group(1)), float(m_b.group(1)))

    return ph_val, conf, lab


def _cleanup_trial_events(db_path, keep_ids, allowed_winner_id=None):
    if not os.path.exists(db_path):
        return
    try:
        with sqlite3.connect(db_path) as conn:
            cur_ids = [r[0] for r in conn.execute("SELECT event_id FROM observation_events").fetchall()]
            to_delete = [eid for eid in cur_ids if eid not in keep_ids and eid != allowed_winner_id]
            for eid in to_delete:
                for tbl in ["analysis_runs", "color_features", "observation_events"]:
                    try:
                        conn.execute(f"DELETE FROM {tbl} WHERE event_id = ?", (eid,))
                    except Exception:
                        pass
            conn.commit()
    except Exception:
        pass


def run_multipass_diagnosis(orig_fn, db, *args, **kwargs):
    """Chạy chẩn đoán đa lượt (bảo toàn ROI), chọn độ tin cậy cao nhất và đối chiếu bộ nhớ màu."""
    db_path = _get_db_path(db)

    img_idx = None
    orig_img = None
    for idx, val in enumerate(args):
        if isinstance(val, np.ndarray) or (hasattr(val, "size") and hasattr(val, "mode")):
            img_idx = idx
            orig_img = val
            break
        if isinstance(val, str) and os.path.exists(val) and val.lower().endswith((".png", ".jpg", ".jpeg", ".webp", ".bmp")):
            img_idx = idx
            orig_img = val
            break

    if img_idx is None or orig_img is None:
        res = orig_fn(*args, **kwargs)
        return _postprocess_winner_result(res, db_path, None, [("Lượt 1: Dữ liệu trực tiếp", 0.0, None)])

    before_ids = set()
    if os.path.exists(db_path):
        try:
            with sqlite3.connect(db_path) as conn:
                before_ids = {r[0] for r in conn.execute("SELECT event_id FROM observation_events").fetchall()}
        except Exception:
            pass

    variants = _generate_image_variants(orig_img)
    candidates = []

    for label, var_img in variants:
        call_args = list(args)
        call_args[img_idx] = var_img

        pre_pass_ids = set()
        if os.path.exists(db_path):
            try:
                with sqlite3.connect(db_path) as conn:
                    pre_pass_ids = {r[0] for r in conn.execute("SELECT event_id FROM observation_events").fetchall()}
            except Exception:
                pass

        try:
            res = orig_fn(*call_args, **kwargs)
        except Exception:
            continue

        post_pass_ids = set()
        if os.path.exists(db_path):
            try:
                with sqlite3.connect(db_path) as conn:
                    post_pass_ids = {r[0] for r in conn.execute("SELECT event_id FROM observation_events").fetchall()}
            except Exception:
                pass

        created_ids = list(post_pass_ids - pre_pass_ids)
        pass_evt_id = created_ids[0] if created_ids else None

        ph_val, conf, lab = _extract_metrics_from_output(res)
        eff_score = conf
        if lab is not None and ph_val is not None:
            _, mem_conf, mem_info = apply_color_memory_calibration(lab, ph_val, conf, db_path=db_path)
            if mem_info and mem_info.get("matched"):
                eff_score = max(eff_score, mem_conf)

        candidates.append({
            "label": label,
            "res": res,
            "ph": ph_val,
            "conf": conf,
            "eff_score": eff_score,
            "lab": lab,
            "event_id": pass_evt_id,
        })

    if not candidates:
        return orig_fn(*args, **kwargs)

    winner = max(candidates, key=lambda c: c["eff_score"])
    winner_evt_id = winner["event_id"]

    _cleanup_trial_events(db_path, before_ids, allowed_winner_id=winner_evt_id)

    summary_rows = [(c["label"], c["conf"], c["ph"]) for c in candidates]
    return _postprocess_winner_result(winner["res"], db_path, winner_evt_id, summary_rows, winner_label=winner["label"])


def _postprocess_winner_result(res, db_path, winner_evt_id, summary_rows, winner_label="Lượt 1"):
    if not isinstance(res, tuple):
        return res

    ph_val, conf, lab = _extract_metrics_from_output(res)
    new_list = list(res)

    mem_note_md = ""
    if lab is not None and ph_val is not None:
        cal_ph, cal_conf, mem_info = apply_color_memory_calibration(lab, ph_val, conf, db_path=db_path)
        if mem_info and mem_info.get("matched"):
            new_cls = _ph_class_label(cal_ph)
            for i, item in enumerate(new_list):
                if isinstance(item, str):
                    updated = re.sub(
                        r"(pH\s*(?:dự đoán|chẩn đoán)?\s*[:=]\s*)[0-9]+(?:\.[0-9]+)?",
                        rf"\g<1>{cal_ph:.2f}",
                        item,
                    )
                    updated = re.sub(
                        r"(Tin cậy\s*)[0-9]+(?:\.[0-9]+)?(\s*%)",
                        rf"\g<1>{cal_conf:.0f}\g<2>",
                        updated,
                    )
                    updated = re.sub(r"\b(ACIDIC|NEUTRAL|ALKALINE)\b", new_cls, updated)
                    new_list[i] = updated

            if winner_evt_id and os.path.exists(db_path):
                try:
                    with sqlite3.connect(db_path) as conn:
                        conn.execute(
                            "UPDATE analysis_runs SET estimated_ph = ?, predicted_class = ?, confidence = ? WHERE event_id = ?",
                            (cal_ph, new_cls, cal_conf / 100.0 if cal_conf > 1 else cal_conf, winner_evt_id),
                        )
                        conn.commit()
                except Exception:
                    pass

            mem_note_md = (
                f"\n* 🎯 **Khớp bộ nhớ màu CSDL ({mem_info['alpha']}%):** Trùng màu với mẫu chuẩn **`{mem_info['nearest_code']}`** "
                f"($\\Delta E_{{00}} = {mem_info['de00']}$, pH chuẩn = `{mem_info['nearest_ph']:.2f}`) → Hiệu chỉnh pH = **`{cal_ph:.2f}`**."
            )
        elif mem_info:
            mem_note_md = (
                f"\n* 🧭 **Tham chiếu bộ nhớ màu:** Màu gần nhất trong CSDL là **`{mem_info['nearest_code']}`** "
                f"($\\Delta E_{{00}} = {mem_info['de00']}$ > ngưỡng khớp trực tiếp, pH = `{mem_info['nearest_ph']:.2f}`)."
            )

    multipass_md = ""
    if len(summary_rows) > 1:
        detail_bits = [f"{lbl.split(':')[0]} ({c:.0f}%)" for lbl, c, _ in summary_rows]
        multipass_md = (
            f"\n* 🔄 **Chẩn đoán đa lượt ({len(summary_rows)} cấu hình):** Chọn **{winner_label}** đạt độ tin cậy cao nhất "
            f"[{', '.join(detail_bits)}]."
        )

    for i in range(len(new_list) - 1, -1, -1):
        if isinstance(new_list[i], str) and ("Hồ sơ Chẩn đoán" in new_list[i] or "Tọa độ CIELAB" in new_list[i]):
            new_list[i] = new_list[i] + multipass_md + mem_note_md
            break

    return tuple(new_list)


# ==============================================================================
# PHẦN 2: GIAO DIỆN TAB 5 — TÌM KIẾM TRỰC TIẾP, BẢNG CHỌN & THANH KÉO pH MÀU
# ==============================================================================
def build_ml_calibration_tab(db, storage=None):
    db_path = _get_db_path(db)

    def _build_coverage_html(mem_items):
        bins = [
            ("pH < 5.0", 0.0, 5.0, "#ef4444"),
            ("5.0 – 6.0", 5.0, 6.0, "#f59e0b"),
            ("6.0 – 7.0", 6.0, 7.0, "#84cc16"),
            ("7.0 – 8.0", 7.0, 8.0, "#10b981"),
            ("8.0 – 9.0", 8.0, 9.0, "#06b6d4"),
            ("pH > 9.0", 9.0, 15.0, "#6366f1"),
        ]
        counts = []
        for label, lo, hi, col in bins:
            cnt = sum(1 for m in mem_items if lo <= float(m.get("verified_ph", -1)) < hi)
            counts.append((label, cnt, col))

        cards = ""
        for label, cnt, col in counts:
            warn = " ⚠️ Thiếu mẫu" if cnt < 2 else " ✅ Đủ mốc"
            bg = "#fef2f2" if cnt < 2 else "#f0fdf4"
            cards += (
                f"<div style='flex:1;min-width:120px;padding:8px 10px;border-radius:8px;background:{bg};"
                f"border-top:4px solid {col};text-align:center;'>"
                f"<div style='font-size:12px;font-weight:700;color:#334155;'>{label}</div>"
                f"<div style='font-size:16px;font-weight:800;color:#0f172a;margin:2px 0;'>{cnt} mẫu</div>"
                f"<div style='font-size:11px;color:#475569;'>{warn}</div></div>"
            )
        return (
            f"<div style='margin-bottom:8px;'>"
            f"<div style='font-size:13px;font-weight:600;color:#334155;margin-bottom:6px;'>"
            f"📊 Phân bố dữ liệu chuẩn hóa theo vùng pH (Tổng: {len(mem_items)} mẫu khóa chuẩn — nên có tối thiểu 2 mẫu/vùng):</div>"
            f"<div style='display:flex;gap:8px;flex-wrap:wrap;'>{cards}</div></div>"
        )

    def _fetch_real_samples(keyword=""):
        if not os.path.exists(db_path):
            return []
        q = (keyword or "").strip()
        with sqlite3.connect(db_path) as conn:
            schema = _inspect_schema(conn)
            e_cols = schema.get("observation_events", [])
            p_cols = schema.get("patches", [])
            cf_cols = schema.get("color_features", [])
            r_cols = schema.get("analysis_runs", [])

            join_p = "LEFT JOIN patches p ON e.patch_id = p.patch_id" if ("patch_id" in e_cols and "patch_id" in p_cols) else ""
            code_col = "p.sample_code" if "sample_code" in p_cols else "e.event_id"
            grp_col = "p.formula_group" if "formula_group" in p_cols else "''"
            sub_col = "p.substrate" if "substrate" in p_cols else "''"
            order_col = "e.created_at" if "created_at" in e_cols else ("e.observed_at" if "observed_at" in e_cols else "e.rowid")

            ph_true_cols = [c for c in ("nominal_ph", "reference_ph", "verified_ph", "true_ph") if c in e_cols]
            true_ph_expr = f"e.{ph_true_cols[0]}" if ph_true_cols else "NULL"

            join_cf = "LEFT JOIN color_features cf ON cf.event_id = e.event_id" if "event_id" in cf_cols else ""
            l_col = "cf.lab_l" if "lab_l" in cf_cols else "NULL"
            a_col = "cf.lab_a" if "lab_a" in cf_cols else "NULL"
            b_col = "cf.lab_b" if "lab_b" in cf_cols else "NULL"

            join_r = ""
            pred_ph_expr = "NULL"
            if "event_id" in r_cols:
                r_order = "created_at" if "created_at" in r_cols else "rowid"
                join_r = f"LEFT JOIN analysis_runs r ON r.run_id = (SELECT run_id FROM analysis_runs WHERE event_id = e.event_id ORDER BY {r_order} DESC LIMIT 1)"
                pred_ph_expr = "r.estimated_ph" if "estimated_ph" in r_cols else "NULL"

            img_cols = [f"e.{c}" for c in e_cols if any(k in c.lower() for k in ("image", "img", "path", "uri"))]
            if img_cols:
                real_cond = "(" + " OR ".join(f"TRIM(COALESCE({c}, '')) != ''" for c in img_cols) + f" OR UPPER(COALESCE({code_col}, '')) NOT LIKE 'VIRT%')"
            else:
                real_cond = f"UPPER(COALESCE({code_col}, '')) NOT LIKE 'VIRT%'"

            where_extra = (
                f"AND (UPPER(COALESCE({code_col}, '')) LIKE UPPER(?) "
                f"OR UPPER(COALESCE({grp_col}, '')) LIKE UPPER(?) "
                f"OR UPPER(COALESCE({sub_col}, '')) LIKE UPPER(?) "
                f"OR UPPER(COALESCE(e.event_id, '')) LIKE UPPER(?))"
            ) if q else ""
            params = (f"%{q}%", f"%{q}%", f"%{q}%", f"%{q}%") if q else ()

            sql = f"""
                SELECT e.event_id, {code_col}, {grp_col}, {sub_col}, {l_col}, {a_col}, {b_col}, {pred_ph_expr}, {true_ph_expr}
                FROM observation_events e
                {join_p}
                {join_cf}
                {join_r}
                WHERE {real_cond} {where_extra}
                ORDER BY {order_col} DESC
                LIMIT 60
            """
            return conn.execute(sql, params).fetchall()

    def _refresh_ml_dashboard(keyword="", keep_evt_id=None):
        rows = _fetch_real_samples(keyword)
        mem_items = _load_verified_memory(db_path)
        mem_by_evt = {m.get("event_id"): m.get("verified_ph") for m in mem_items if m.get("event_id")}

        choices = []
        table_rows = []
        for idx, r in enumerate(rows):
            evt_id, code, grp, sub, L, a, b, pred_ph, db_true_ph = r
            final_true_ph = mem_by_evt.get(evt_id, db_true_ph)
            status = "✅ Đã chuẩn hóa" if final_true_ph is not None else "⏳ Chưa gán pH chuẩn"
            pred_str = f"{float(pred_ph):.2f}" if pred_ph is not None else "-"
            true_str = f"{float(final_true_ph):.2f}" if final_true_ph is not None else "-"
            lab_str = f"({float(L):.1f}, {float(a):.1f}, {float(b):.1f})" if L is not None else "-"

            if idx < 10:
                choices.append((f"{status[:1]} {code} [{grp}] • AI: {pred_str} | Chuẩn: {true_str}", str(evt_id)))
            table_rows.append([str(evt_id), str(code), str(grp), str(sub), lab_str, pred_str, true_str, status])

        mem_table = [
            [
                m.get("sample_code", ""),
                m.get("formula_group", ""),
                f"({m.get('L', 0):.1f}, {m.get('a', 0):.1f}, {m.get('b', 0):.1f})",
                f"{float(m.get('verified_ph', 0)):.2f}",
                m.get("updated_at", ""),
            ]
            for m in mem_items
        ]

        valid_ids = [c[1] for c in choices]
        if keep_evt_id and str(keep_evt_id) in valid_ids:
            selected_evt = str(keep_evt_id)
        else:
            selected_evt = choices[0][1] if choices else None

        cov_html = _build_coverage_html(mem_items)
        radio_label = f"Kết quả mẫu thực nghiệm ({len(rows)} mẫu khớp — bấm chọn trực tiếp)"
        return (
            gr.update(choices=choices, value=selected_evt, label=radio_label),
            table_rows,
            mem_table,
            cov_html,
            selected_evt,
        )

    def _load_sample_for_training(evt_id):
        if not evt_id or not os.path.exists(db_path):
            return None, "⚠️ Chưa tìm thấy mẫu phù hợp.", 7.0, _render_ph_slider_preview(7.0), "", "", 0.0, 0.0, 0.0, 7.0
        with sqlite3.connect(db_path) as conn:
            schema = _inspect_schema(conn)
            e_cols = schema.get("observation_events", [])
            p_cols = schema.get("patches", [])
            cf_cols = schema.get("color_features", [])
            r_cols = schema.get("analysis_runs", [])

            join_p = "LEFT JOIN patches p ON e.patch_id = p.patch_id" if ("patch_id" in e_cols and "patch_id" in p_cols) else ""
            code_col = "p.sample_code" if "sample_code" in p_cols else "e.event_id"
            grp_col = "p.formula_group" if "formula_group" in p_cols else "''"
            img_cols = [c for c in e_cols if any(k in c.lower() for k in ("crop", "image", "img", "path"))]
            img_expr = f"e.{img_cols[0]}" if img_cols else "NULL"

            ph_true_cols = [c for c in ("nominal_ph", "reference_ph", "verified_ph", "true_ph") if c in e_cols]
            true_ph_expr = f"e.{ph_true_cols[0]}" if ph_true_cols else "NULL"

            join_cf = "LEFT JOIN color_features cf ON cf.event_id = e.event_id" if "event_id" in cf_cols else ""
            l_col = "cf.lab_l" if "lab_l" in cf_cols else "0.0"
            a_col = "cf.lab_a" if "lab_a" in cf_cols else "0.0"
            b_col = "cf.lab_b" if "lab_b" in cf_cols else "0.0"

            r_order = "created_at" if "created_at" in r_cols else "rowid"
            join_r = f"LEFT JOIN analysis_runs r ON r.run_id = (SELECT run_id FROM analysis_runs WHERE event_id = e.event_id ORDER BY {r_order} DESC LIMIT 1)" if "event_id" in r_cols else ""
            pred_expr = "r.estimated_ph" if "estimated_ph" in r_cols else "7.0"

            row = conn.execute(
                f"""SELECT {code_col}, {grp_col}, {img_expr}, {l_col}, {a_col}, {b_col}, {pred_expr}, {true_ph_expr}
                    FROM observation_events e {join_p} {join_cf} {join_r}
                    WHERE e.event_id = ?""",
                (evt_id,),
            ).fetchone()

        if not row:
            return None, "⚠️ Không tìm thấy dữ liệu mẫu.", 7.0, _render_ph_slider_preview(7.0), "", "", 0.0, 0.0, 0.0, 7.0

        code, grp, img_path, L, a, b, pred_ph, true_ph = row
        mem_items = {m.get("event_id"): m.get("verified_ph") for m in _load_verified_memory(db_path)}
        ai_val = float(pred_ph or 7.0)
        suggested_ph = round(float(mem_items.get(evt_id) or true_ph or ai_val), 2)

        display_img = img_path if (img_path and os.path.exists(str(img_path))) else None
        info_md = (
            f"#### 🧪 Mẫu đang hiệu chuẩn: **`{code}`** (Nhóm: `{grp}` • ID: `{evt_id}`)\n"
            f"* **Tọa độ màu CIE LAB:** `L* = {float(L or 0):.2f}`, `a* = {float(a or 0):.2f}`, `b* = {float(b or 0):.2f}`\n"
            f"* **AI chẩn đoán hiện tại:** `pH = {ai_val:.2f}`"
        )
        swatch_html = _render_ph_slider_preview(suggested_ph, ai_val)
        return display_img, info_md, suggested_ph, swatch_html, str(code), str(grp), float(L or 0), float(a or 0), float(b or 0), ai_val

    def _search_and_refresh_tab5(keyword):
        radio_upd, tbl_data, mem_tbl, cov_html, top_evt = _refresh_ml_dashboard(keyword)
        loaded = _load_sample_for_training(top_evt)
        return (radio_upd, tbl_data, mem_tbl, cov_html, *loaded)

    def _on_ml_table_click_and_load(evt: gr.SelectData, df_val):
        evt_id = None
        try:
            r_idx = evt.index[0] if isinstance(evt.index, (list, tuple)) else int(evt.index)
            if hasattr(df_val, "iloc"):
                if len(df_val) > r_idx:
                    evt_id = str(df_val.iloc[r_idx, 0])
            elif isinstance(df_val, dict) and "data" in df_val:
                rows_d = df_val["data"]
                if len(rows_d) > r_idx:
                    evt_id = str(rows_d[r_idx][0])
            elif isinstance(df_val, (list, tuple)) and len(df_val) > r_idx:
                evt_id = str(df_val[r_idx][0])
        except Exception:
            pass

        if not evt_id:
            return (gr.update(), *([gr.update()] * 10))
        loaded = _load_sample_for_training(evt_id)
        return (gr.update(value=evt_id), *loaded)

    def _save_verified_ph_and_retrain(evt_id, correct_ph, sample_code, formula_group, L, a, b, also_overwrite_run, keyword):
        if not evt_id:
            raise gr.Warning("Vui lòng chọn một mẫu thực nghiệm trước khi lưu!")
        correct_ph = round(float(correct_ph), 2)
        new_cls = _ph_class_label(correct_ph)
        try:
            from chromapatch.config import utc_now_iso as _cp_utc_now
        except Exception:
            from datetime import timezone as _tz
            _cp_utc_now = lambda: datetime.now(_tz.utc).isoformat()
        now_str = _cp_utc_now()
        with sqlite3.connect(db_path, timeout=30.0) as conn:
            schema = _inspect_schema(conn)
            p_cols = schema.get("patches", [])
            e_cols = schema.get("observation_events", [])
            r_cols = schema.get("analysis_runs", [])
            mem_cols = schema.get("color_id_memory", [])
            pid_found = None
            if "patch_id" in e_cols:
                _pr = conn.execute("SELECT patch_id FROM observation_events WHERE event_id = ? LIMIT 1", (evt_id,)).fetchone()
                if _pr and _pr[0]:
                    pid_found = _pr[0]
            if pid_found and p_cols and "measured_ph" in p_cols:
                _use_ai_sql = ", use_for_ai = 1" if "use_for_ai" in p_cols else ""
                conn.execute(f"UPDATE patches SET measured_ph = ?{_use_ai_sql} WHERE patch_id = ?", (correct_ph, pid_found))
            for c in ("nominal_ph", "reference_ph", "verified_ph", "true_ph"):
                if c in e_cols:
                    conn.execute(f"UPDATE observation_events SET {c} = ? WHERE event_id = ?", (correct_ph, evt_id))
            if also_overwrite_run and r_cols and "estimated_ph" in r_cols and "predicted_class" in r_cols:
                conn.execute("UPDATE analysis_runs SET estimated_ph = ?, predicted_class = ?, confidence = 0.99 WHERE event_id = ?", (correct_ph, new_cls, evt_id))
            if mem_cols:
                try:
                    import uuid as _cp_uuid
                    data_map = {
                        "memory_id": f"CMEM-{_cp_uuid.uuid4().hex[:8].upper()}",
                        "color_id": f"LAB-{round(float(L))}-{round(float(a))}-{round(float(b))}",
                        "hex_code": "#2563eb",
                        "lab_l": float(L), "lab_a": float(a), "lab_b": float(b),
                        "confirmed_ph": correct_ph, "predicted_class": "EXPERT_CONFIRMED_PH",
                        "formula_group": str(formula_group or "G2+Ca").strip(),
                        "roi_mode": "VERIFIED_UI", "patch_id": pid_found, "created_at": now_str,
                        "lighting_mode": "NORMAL_LIGHT", "source_tier": "EXPERT_CONFIRMED_PH",
                        "sample_weight": 1.0, "image_group": str(sample_code or ""), "event_id": evt_id,
                    }
                    valid_cols = [c for c in mem_cols if c in data_map]
                    if valid_cols:
                        if pid_found and "patch_id" in mem_cols:
                            conn.execute("DELETE FROM color_id_memory WHERE patch_id = ? AND predicted_class = 'EXPERT_CONFIRMED_PH'", (pid_found,))
                        placeholders = ", ".join(["?"] * len(valid_cols))
                        conn.execute(f"INSERT INTO color_id_memory ({', '.join(valid_cols)}) VALUES ({placeholders})", [data_map[c] for c in valid_cols])
                except Exception as _mem_err:
                    print(f"[WARN] color_id_memory sync failed: {_mem_err}")
            conn.commit()

        os.makedirs(os.path.dirname(MEM_JSON_PATH), exist_ok=True)
        existing = []
        if os.path.exists(MEM_JSON_PATH):
            try:
                with open(MEM_JSON_PATH, "r", encoding="utf-8") as f:
                    existing = json.load(f)
            except Exception:
                existing = []

        existing = [x for x in existing if x.get("event_id") != evt_id]
        existing.append({
            "event_id": evt_id,
            "sample_code": sample_code,
            "formula_group": formula_group,
            "L": float(L),
            "a": float(a),
            "b": float(b),
            "verified_ph": correct_ph,
            "updated_at": now_str,
        })
        with open(MEM_JSON_PATH, "w", encoding="utf-8") as f:
            json.dump(existing, f, ensure_ascii=False, indent=2)

        retrain_msg = ""
        try:
            from chromapatch.color_science import CAL_PATH as _CP_CAL_PATH
            from chromapatch.ph_ml_engine import save_confirmed_roi_and_retrain, train_and_save_ph_model
            _t5_row = None
            with db.connect() as _conn_t5:
                _t5_row = _conn_t5.execute(
                    """SELECT p.patch_id, COALESCE(p.formula_group, 'G2+Ca'),
                              COALESCE(e.lighting_mode, p.lighting_mode, 'NORMAL_LIGHT'),
                              COALESCE(cf.lab_l, p.lab_l), COALESCE(cf.lab_a, p.lab_a),
                              COALESCE(cf.lab_b, p.lab_b), COALESCE(e.image_path, '')
                       FROM observation_events e
                       JOIN patches p ON p.patch_id = e.patch_id
                       LEFT JOIN color_features cf ON cf.event_id = e.event_id
                       WHERE e.event_id = ? LIMIT 1""",
                    (evt_id,),
                ).fetchone()
            if _t5_row and all(v is not None for v in _t5_row[3:6]):
                _res_t5 = save_confirmed_roi_and_retrain(
                    db, patch_id=_t5_row[0], lab_tuple=(_t5_row[3], _t5_row[4], _t5_row[5]),
                    confirmed_ph=float(correct_ph), formula_group=str(_t5_row[1]),
                    lighting_mode=str(_t5_row[2]), image_group=str(_t5_row[6] or ""),
                    roi_mode="TAB5_CALIB", cal_path=_CP_CAL_PATH,
                )
                _mt = _res_t5["train_meta"]
                _mae_s = f"{_mt['cv_mae']:.3f}" if _mt.get("cv_mae") is not None else "N/A"
                retrain_msg = (
                    f" | Đồng bộ SQLite & huấn luyện **{_mt['active_strategy']}** "
                    f"(n={_mt['n_experimental_samples']}, {_mt['cv_scheme']} MAE = **{_mae_s}** pH)."
                )
            else:
                _mt = train_and_save_ph_model(db, cal_path=_CP_CAL_PATH)
                retrain_msg = f" | Không đủ LAB trong SQLite cho event {evt_id}; đã cập nhật JSON & kiểm định {_mt['active_strategy']}."
        except Exception as _t5_exc:
            retrain_msg = f" | ⚠️ Lỗi đồng bộ huấn luyện Tab 5: {type(_t5_exc).__name__}: {_t5_exc}"

        radio_upd, tbl_data, mem_tbl, cov_html, _ = _refresh_ml_dashboard(keyword, keep_evt_id=evt_id)
        banner = (
            f"✅ **Đã lưu pH chuẩn = `{correct_ph:.2f}` cho mẫu `{sample_code}`**{retrain_msg} "
            f"Từ giờ khi quét gặp màu tương tự ($\\Delta E_{{00}} \\le 1.5$), hệ thống sẽ trả về pH xấp xỉ `{correct_ph:.2f}`."
        )
        return banner, radio_upd, tbl_data, mem_tbl, cov_html

    with gr.Tab("🧠 5. Học máy & Hiệu chuẩn Thực nghiệm"):
        gr.HTML("""
        <style>
        #cp-ph-color-slider input[type="range"] {
            -webkit-appearance: none !important;
            appearance: none !important;
            height: 16px !important;
            border-radius: 999px !important;
            background: linear-gradient(90deg,#a51c38 0%,#80346a 7.7%,#4e469c 15.4%,#35429e 23.1%,#394299 30.8%,#284699 38.5%,#145a92 46.2%,#0e74a6 53.8%,#11556e 61.5%,#344e4d 69.2%,#3a5956 76.9%,#62692e 84.6%,#a2941e 92.3%,#e2be12 100%);
            box-shadow: inset 0 1px 3px rgba(0,0,0,0.3) !important;
            cursor: pointer !important;
        }
        #cp-ph-color-slider input[type="range"]::-webkit-slider-thumb {
            -webkit-appearance: none !important;
            width: 24px !important;
            height: 24px !important;
            border-radius: 50% !important;
            background: #ffffff !important;
            border: 3px solid #0f172a !important;
            box-shadow: 0 2px 6px rgba(0,0,0,0.35) !important;
            cursor: grab !important;
        }
        #cp-ph-color-slider input[type="range"]::-moz-range-thumb {
            width: 24px !important;
            height: 24px !important;
            border-radius: 50% !important;
            background: #ffffff !important;
            border: 3px solid #0f172a !important;
            box-shadow: 0 2px 6px rgba(0,0,0,0.35) !important;
            cursor: grab !important;
        }
        </style>
        """)
        gr.Markdown(
            "### 🧠 Huấn luyện & Khóa chuẩn Màu Thực nghiệm (Human-in-the-Loop)\n"
            "Gõ mã mẫu (VD: `tn-15`) vào ô tìm kiếm hoặc **bấm chọn trực tiếp mẫu trong danh sách / bảng bên dưới**, "
            "sau đó kéo **thanh pH dải màu** về đúng giá trị thực tế và bấm **Lưu kết quả & Nâng cấp thuật toán**."
        )
        ml_coverage_html = gr.HTML("")

        with gr.Row():
            ml_search_in = gr.Textbox(
                label="🔍 Tìm nhanh mẫu thực nghiệm (VD: tn-15, tn-08, G2+Ca...)",
                placeholder="Gõ ký tự bất kỳ để lọc ngay...",
                scale=6,
            )
            btn_ml_search = gr.Button("🔍 Tìm mẫu", variant="secondary", scale=2)
            btn_ml_reload = gr.Button("🔄 Hiện tất cả", scale=2)

        ml_sample_radio = gr.Radio(
            label="Kết quả mẫu thực nghiệm (Bấm chọn trực tiếp)",
            choices=[],
            value=None,
            interactive=True,
        )

        with gr.Row():
            with gr.Column(scale=4):
                ml_crop_img = gr.Image(label="Ảnh miếng gạc / hydrogel của mẫu", interactive=False, height=240)
            with gr.Column(scale=6):
                ml_sample_info = gr.Markdown("Chọn một mẫu ở trên hoặc bấm vào bảng bên dưới để bắt đầu hiệu chuẩn.")
                ml_ph_slider = gr.Slider(
                    minimum=1.0,
                    maximum=14.0,
                    step=0.05,
                    value=7.0,
                    label="🎨 Kéo thanh pH dải màu để chỉnh độ pH chuẩn (hoặc nhập số chính xác ở ô bên phải)",
                    elem_id="cp-ph-color-slider",
                )
                ml_ph_swatch_html = gr.HTML(_render_ph_slider_preview(7.0))
                with gr.Row():
                    ml_overwrite_chk = gr.Checkbox(label="Cập nhật luôn pH hiển thị của bản ghi cũ này (chỉ bật nếu muốn sửa lịch sử)", value=False, scale=5)
                    btn_ml_save_train = gr.Button("💾 Lưu kết quả & Nâng cấp thuật toán", variant="primary", scale=5)
                ml_feedback_md = gr.Markdown("")

        st_code = gr.State("")
        st_grp = gr.State("")
        st_L = gr.State(0.0)
        st_a = gr.State(0.0)
        st_b = gr.State(0.0)
        st_ai_ph = gr.State(7.0)

        with gr.Row():
            with gr.Column(scale=6):
                gr.Markdown("#### 📋 Danh sách mẫu thực nghiệm (Bấm trực tiếp vào dòng để chọn)")
                ml_samples_df = gr.Dataframe(
                    headers=["Event ID", "Mã mẫu", "Nhóm", "Nền", "CIE LAB", "AI đoán", "pH chuẩn", "Trạng thái"],
                    datatype=["str", "str", "str", "str", "str", "str", "str", "str"],
                    interactive=False,
                )
            with gr.Column(scale=4):
                gr.Markdown("#### 🎯 Kho màu chuẩn đã khóa (Bộ nhớ ΔE₀₀)")
                ml_memory_df = gr.Dataframe(
                    headers=["Mã mẫu", "Nhóm", "CIE LAB", "pH khóa chuẩn", "Cập nhật"],
                    datatype=["str", "str", "str", "str", "str"],
                    interactive=False,
                )

        # Khởi tạo dữ liệu và nạp sẵn thông tin mẫu đầu tiên
        init_radio, init_tbl, init_mem, init_cov, init_evt = _refresh_ml_dashboard("")
        ml_sample_radio.choices = init_radio["choices"]
        ml_sample_radio.value = init_radio["value"]
        ml_sample_radio.label = init_radio["label"]
        ml_samples_df.value = init_tbl
        ml_memory_df.value = init_mem
        ml_coverage_html.value = init_cov

        if init_evt:
            d_img, d_info, d_ph, d_sw, d_c, d_g, d_l, d_a, d_b, d_ai = _load_sample_for_training(init_evt)
            ml_crop_img.value = d_img
            ml_sample_info.value = d_info
            ml_ph_slider.value = d_ph
            ml_ph_swatch_html.value = d_sw
            st_code.value, st_grp.value, st_L.value, st_a.value, st_b.value, st_ai_ph.value = d_c, d_g, d_l, d_a, d_b, d_ai

        def _reset_and_reload():
            res = _search_and_refresh_tab5("")
            return ("", *res)

        ml_ph_slider.input(_render_ph_slider_preview, inputs=[ml_ph_slider, st_ai_ph], outputs=[ml_ph_swatch_html], show_progress="hidden")
        ml_ph_slider.change(_render_ph_slider_preview, inputs=[ml_ph_slider, st_ai_ph], outputs=[ml_ph_swatch_html], show_progress="hidden")

        search_outputs = [
            ml_sample_radio, ml_samples_df, ml_memory_df, ml_coverage_html,
            ml_crop_img, ml_sample_info, ml_ph_slider, ml_ph_swatch_html,
            st_code, st_grp, st_L, st_a, st_b, st_ai_ph,
        ]
        try:
            ml_search_in.input(_search_and_refresh_tab5, inputs=[ml_search_in], outputs=search_outputs, show_progress="hidden", trigger_mode="always_last")
        except TypeError:
            ml_search_in.input(_search_and_refresh_tab5, inputs=[ml_search_in], outputs=search_outputs, show_progress="hidden")
        ml_search_in.submit(_search_and_refresh_tab5, inputs=[ml_search_in], outputs=search_outputs)
        btn_ml_search.click(_search_and_refresh_tab5, inputs=[ml_search_in], outputs=search_outputs)
        btn_ml_reload.click(_reset_and_reload, inputs=[], outputs=[ml_search_in, *search_outputs])

        load_outputs = [ml_crop_img, ml_sample_info, ml_ph_slider, ml_ph_swatch_html, st_code, st_grp, st_L, st_a, st_b, st_ai_ph]
        ml_sample_radio.change(_load_sample_for_training, inputs=[ml_sample_radio], outputs=load_outputs)
        ml_samples_df.select(_on_ml_table_click_and_load, inputs=[ml_samples_df], outputs=[ml_sample_radio, *load_outputs])

        btn_ml_save_train.click(
            _save_verified_ph_and_retrain,
            inputs=[ml_sample_radio, ml_ph_slider, st_code, st_grp, st_L, st_a, st_b, ml_overwrite_chk, ml_search_in],
            outputs=[ml_feedback_md, ml_sample_radio, ml_samples_df, ml_memory_df, ml_coverage_html],
        )
