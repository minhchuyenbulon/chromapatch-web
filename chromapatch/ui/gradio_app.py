# === AUTO-ADDED: SEQUENTIAL ROI SCAN + SAFE PH RANGE (0.0 - 14.0) ===
import base64 as _cp_b64
import io as _cp_io
import inspect as _cp_inspect
import json as _cp_json
import os as _cp_os
import re as _cp_re
import tempfile as _cp_tmp
from datetime import datetime as _cp_dt
import numpy as _cp_np
from PIL import Image as _cp_pil_img
from chromapatch.multipatch import (
    normalize_roi_list as _cp_norm_rois,
    extract_deskewed_patch as _cp_extract_patch,
    render_clean_roi_background as _cp_render_clean_bg,
    render_deskewed_workbench as _cp_render_deskew_wb,
    render_google_chrome_tabs_html as _cp_chrome_tabs,
    add_roi_slot as _cp_add_roi_slot,
    remove_roi_slot as _cp_del_roi_slot,
    render_dual_spectrum_html as _cp_render_spectrum,
    render_multi_patch_cards_html as _cp_render_cards,
    get_next_sequential_codes as _cp_next_codes,
    load_split_tables_with_checkbox as _cp_load_chk_tables,
    delete_checked_samples_and_refresh as _cp_del_chk_rows,
    toggle_all_checkboxes as _cp_toggle_chk,
    save_calibrated_ph_from_spectrum as _cp_save_spec_ph,
)



def _cp_ph_range_label(ph_val, lighting_mode='NORMAL_LIGHT'):
    try:
        from chromapatch.ph_ml_engine import format_ph_range
        return format_ph_range(float(ph_val), lighting_mode=lighting_mode)['expr']
    except Exception:
        import math
        p = max(1.0, min(14.0, float(ph_val or 7.0)))
        lo = max(1, min(13, int(math.floor(p - 0.5))))
        hi = max(lo + 1, min(14, int(math.ceil(p + 0.5))))
        return f'{lo} < x < {hi}'


def _cp_extract_accurate_metrics(step_aligned, fallback_ph=7.0, fallback_cls="NEAR_NEUTRAL", fallback_cf=85):
    html_s = str(step_aligned[2] or "") if len(step_aligned) > 2 else ""
    md_s = str(step_aligned[3] or "") if len(step_aligned) > 3 else ""
    combined = f"{md_s}\n{html_s}"

    head_only = re.split(r"(?:Lịch sử|History|TN-\d+)", combined, maxsplit=1)[0]

    ph_val = None
    ph_patterns = [
        r"pH\s*dự\s*đoán\s*</[^>]+>\s*<[^>]+>\s*([0-9]+(?:\.[0-9]+)?)",
        r"pH\s*dự\s*đoán\s*[:：]?\s*([0-9]+(?:\.[0-9]+)?)",
        r"Độ\s*pH\s*chẩn\s*đoán\s*[:：]?\s*\*{0,2}`?pH\s*=\s*([0-9]+(?:\.[0-9]+)?)`?\*{0,2}",
        r"(?<![A-Za-z0-9_])pH\s*[=:]\s*([0-9]+(?:\.[0-9]+)?)",
    ]
    for pat in ph_patterns:
        m = re.search(pat, head_only, flags=re.IGNORECASE | re.DOTALL)
        if m:
            val = float(m.group(1))
            if 0.0 <= val <= 14.0:
                ph_val = round(val, 2)
                break

    if ph_val is None:
        try:
            ph_val = round(max(0.0, min(14.0, float(fallback_ph))), 2)
        except Exception:
            ph_val = 7.0

    cf_val = None
    cf_patterns = [
        r"Độ\s*tin\s*cậy\s*([0-9]{1,3})\s*%",
        r"độ\s*tin\s*cậy\s*`?([0-9]{1,3})\s*%`?",
        r"Tin\s*cậy\s*[:：]?\s*([0-9]{1,3})\s*%",
    ]
    for pat in cf_patterns:
        m = re.search(pat, head_only, flags=re.IGNORECASE)
        if m:
            c = int(float(m.group(1)))
            if 1 <= c <= 100:
                cf_val = c
                break
    if cf_val is None:
        cf_val = int(fallback_cf) if fallback_cf is not None else 85

    if ph_val < 6.5:
        cls_val = "ACIDIC"
    elif ph_val <= 7.5:
        cls_val = "NEAR_NEUTRAL"
    else:
        cls_val = "ALKALINE"

    return ph_val, cls_val, cf_val


def _cp_clamp_ph(val, default=7.0):
    try:
        v = float(val)
        if _cp_np.isnan(v) or _cp_np.isinf(v):
            return float(default)
        return max(0.0, min(14.0, round(v, 2)))
    except Exception:
        return float(default)

def _cp_patch_to_thumb_uri(rgb_arr):
    if rgb_arr is None or not isinstance(rgb_arr, _cp_np.ndarray) or rgb_arr.size == 0:
        return ""
    try:
        im = _cp_pil_img.fromarray(rgb_arr.astype(_cp_np.uint8)).resize((72, 72), _cp_pil_img.Resampling.BILINEAR)
        buf = _cp_io.BytesIO()
        im.save(buf, format="JPEG", quality=75)
        b64_str = _cp_b64.b64encode(buf.getvalue()).decode("ascii")
        return f"data:image/jpeg;base64,{b64_str}"
    except Exception:
        return ""

def _cp_save_temp_png(rgb_arr):
    if rgb_arr is None or not isinstance(rgb_arr, _cp_np.ndarray) or rgb_arr.size == 0:
        return None
    try:
        _cp_os.makedirs("/tmp/cp_patches", exist_ok=True)
        fd, pth = _cp_tmp.mkstemp(prefix="roi_", suffix=".png", dir="/tmp/cp_patches")
        _cp_os.close(fd)
        _cp_pil_img.fromarray(rgb_arr.astype(_cp_np.uint8)).save(pth, format="PNG")
        return pth
    except Exception:
        return None

def _cp_find_record(sel_val, records):
    if not records:
        return None
    s_raw = str(sel_val or "").strip()
    if not s_raw:
        return records[0]
    for r in records:
        if str(r.get("sample_code", "")).strip() == s_raw:
            return r
    for r in records:
        lbl = f"{r.get('label', '')} • {r.get('sample_code', '')}"
        if lbl in s_raw or str(r.get("sample_code", "")) in s_raw:
            return r
    return records[0]

def _cp_split_db_rows_chk(val):
    if val is None:
        return [], []
    if isinstance(val, dict):
        if "value" in val:
            e_v, t_v = _cp_split_db_rows_chk(val["value"])
            d1, d2 = dict(val), dict(val)
            d1["value"], d2["value"] = e_v, t_v
            return d1, d2
        if "data" in val:
            e_d, t_d = _cp_split_db_rows_chk(val["data"])
            d1, d2 = dict(val), dict(val)
            d1["data"], d2["data"] = e_d, t_d
            return d1, d2
        return val, val
    if hasattr(val, "columns") and hasattr(val, "iloc"):
        return _cp_split_db_rows_chk(val.values.tolist())
    if isinstance(val, (list, tuple)):
        exp_r, tr_r = [], []
        for row in val:
            if not isinstance(row, (list, tuple)) or len(row) == 0:
                continue
            has_bool = isinstance(row[0], bool)
            code_val = row[1] if (has_bool and len(row) > 1) else row[0]
            clean_row = list(row) if has_bool else ([False] + list(row))
            if str(code_val or "").strip().upper().startswith("VIRT"):
                tr_r.append(clean_row)
            else:
                exp_r.append(clean_row)
        return exp_r, tr_r
    return [], []

def _cp_wrap_split_output(fn, out_idx, is_single=False):
    def _transform(res):
        if is_single:
            return _cp_split_db_rows_chk(res)
        if isinstance(res, (list, tuple)):
            res_l = list(res)
            if 0 <= out_idx < len(res_l):
                e_part, t_part = _cp_split_db_rows_chk(res_l[out_idx])
                return tuple(res_l[:out_idx] + [e_part, t_part] + res_l[out_idx + 1:])
        return res

    if _cp_inspect.isgeneratorfunction(fn):
        def _gen(*args, **kwargs):
            for item in fn(*args, **kwargs):
                yield _transform(item)
        return _gen

    def _wrap(*args, **kwargs):
        return _transform(fn(*args, **kwargs))
    return _wrap

def _cp_align_outputs(raw_res, expected_len):
    if expected_len <= 0:
        return []
    if expected_len == 1:
        if isinstance(raw_res, (list, tuple)):
            return [raw_res[0] if len(raw_res) > 0 else gr.update()]
        return [raw_res]
    if isinstance(raw_res, (list, tuple)):
        arr = list(raw_res)
    else:
        arr = [raw_res]
    if len(arr) < expected_len:
        arr = arr + [gr.update()] * (expected_len - len(arr))
    elif len(arr) > expected_len:
        arr = arr[:expected_len]
    return arr

def _cp_extract_ph_from_obj(obj):
    if isinstance(obj, dict):
        for k in ("estimated_ph", "measured_ph", "predicted_ph", "ph_pred", "ph_est", "ph_value"):
            if k in obj and obj[k] is not None:
                try:
                    v = float(obj[k])
                    if 0.0 <= v <= 14.0:
                        return round(v, 2)
                except Exception:
                    pass
    return None


def _cp_parse_metrics_from_aligned(aligned_list, step_raw=None, patch_label=""):
    parts = []
    for x in (aligned_list or []):
        if isinstance(x, str):
            # Bỏ phần bảng lịch sử phía sau nếu có để tránh lấy nhầm pH mẫu cũ
            cut = re.split(r"(?:Lịch sử|History|TN-\d+|VIRT-)", x, maxsplit=1)[0]
            parts.append(cut)
    txt_s = "\n".join(parts)
    txt_plain = re.sub(r"<[^>]+>", " ", txt_s)
    txt_plain = re.sub(r"\s+", " ", txt_plain).strip()

    ph_v = None
    ph_patterns = [
        r"pH\s*dự\s*đoán\s*[:：]?\s*([0-9]+(?:\.[0-9]+)?)",
        r"Độ\s*pH\s*chẩn\s*đoán\s*[:：]?\s*\*{0,2}`?pH\s*=\s*([0-9]+(?:\.[0-9]+)?)`?\*{0,2}",
        r"(?<![A-Za-z0-9_])pH\s*=\s*([0-9]+(?:\.[0-9]+)?)",
        r"(?<![A-Za-z0-9_])pH\s*:\s*([0-9]+(?:\.[0-9]+)?)",
    ]
    for pat in ph_patterns:
        m = re.search(pat, txt_plain, flags=re.IGNORECASE)
        if m:
            cand = float(m.group(1))
            if 0.0 <= cand <= 14.0:
                ph_v = round(cand, 2)
                break

    if ph_v is None:
        ph_v = _cp_extract_ph_from_obj(step_raw)
    if ph_v is None:
        ph_v = 7.0

    cf_v = "-"
    for pat_cf in (
        r"Độ\s*tin\s*cậy\s*[:：]?\s*`?([0-9]{1,3}(?:\.[0-9]+)?)\s*%`?",
        r"Tin\s*cậy\s*[:：]?\s*`?([0-9]{1,3}(?:\.[0-9]+)?)\s*%`?",
    ):
        m_cf = re.search(pat_cf, txt_plain, flags=re.IGNORECASE)
        if m_cf:
            cf_v = m_cf.group(1)
            break

    if ph_v < 6.5:
        cls_v = "ACIDIC"
    elif ph_v <= 7.5:
        cls_v = "NEAR_NEUTRAL"
    else:
        cls_v = "ALKALINE"

    return _cp_clamp_ph(ph_v), cls_v, cf_v


def _cp_extract_accurate_metrics(step_aligned, fallback_ph=7.0, fallback_cls="NEAR_NEUTRAL", fallback_cf="-"):
    p, c, cf = _cp_parse_metrics_from_aligned(step_aligned)
    return p, c, (cf if cf != "-" else fallback_cf)


def _cp_sanitize_item_for_retry(val):
    if isinstance(val, _cp_np.ndarray):
        if val.ndim in (2, 3) and val.size >= 12:
            p = _cp_save_temp_png(val)
            if p:
                return p
        return None
    return val

def _cp_run_legacy_safe(orig_fn, step_args, img_idx, crop_arr):
    fn_label = getattr(orig_fn, "__qualname__", getattr(orig_fn, "__name__", "diag_fn"))

    def _exec(args_tuple):
        if _cp_inspect.isgeneratorfunction(orig_fn):
            last_v = None
            for item in orig_fn(*args_tuple):
                last_v = item
            return last_v
        return orig_fn(*args_tuple)

    try:
        return _exec(tuple(step_args)), ""
    except Exception as ex:
        err_s = str(ex)
        if "truth value of an array" in err_s:
            alt_args = []
            png_path = _cp_save_temp_png(crop_arr) if crop_arr is not None else None
            for idx_a, item_a in enumerate(step_args):
                if idx_a == img_idx and png_path:
                    alt_args.append(png_path)
                else:
                    alt_args.append(_cp_sanitize_item_for_retry(item_a))
            try:
                return _exec(tuple(alt_args)), ""
            except Exception as ex2:
                return None, f"[{fn_label}] {ex2}"
        return None, f"[{fn_label}] {err_s}"

def _cp_make_smart_diag(orig_fn, diag_in_list, base_out_len, db_obj):
    def _smart_runner(*all_args):
        orig_args = list(all_args[:-2])
        scan_mode = all_args[-2]
        mp_st = all_args[-1] or {}
        rois = _cp_norm_rois(mp_st.get("rois", []))
        _cp_cur_idx = max(0, min(len(rois) - 1, int(mp_st.get("active", 0) or 0))) if rois else 0
        _cp_sl_map = {'cp-roi-cx': 'cx', 'cp-roi-cy': 'cy', 'cp-roi-w': 'w', 'cp-roi-h': 'h', 'cp-roi-ang': 'angle'}
        if rois:
            for _si, _sc in enumerate(diag_in_list):
                if _si >= len(orig_args): break
                _seid = str(getattr(_sc, 'elem_id', '') or '').strip()
                if _seid in _cp_sl_map and orig_args[_si] is not None:
                    try: rois[_cp_cur_idx][_cp_sl_map[_seid]] = float(orig_args[_si])
                    except Exception: pass

        img_idx, code_idx = None, None
        for i, comp in enumerate(diag_in_list):
            c_cls = type(comp).__name__
            if img_idx is None and c_cls == "Image":
                img_idx = i
            elif code_idx is None and c_cls == "Textbox":
                lbl = str(getattr(comp, "label", "") or "").lower()
                if "mã" in lbl or "code" in lbl or "sample" in lbl:
                    code_idx = i

        db_p = str(getattr(db_obj, "db_path", getattr(db_obj, "path", "/content/CHROMAPATCH/data/chromapatch.db")))
        raw_img = orig_args[img_idx] if (img_idx is not None and img_idx < len(orig_args)) else None
        is_multi = (scan_mode == "🧩 Quét nhiều gạc" or len(rois) >= 2) and (raw_img is not None)

        records = []
        first_aligned = [gr.update()] * base_out_len
        batch_code = _cp_dt.now().strftime("RUN-%Y%m%d-%H%M%S")

        if not is_multi:
            crop0 = _cp_extract_patch(raw_img, rois[0]) if raw_img is not None else None
            step0_args = list(orig_args)
            if img_idx is not None and crop0 is not None:
                step0_args[img_idx] = crop0
            step_raw, err_s = _cp_run_legacy_safe(orig_fn, step0_args, img_idx, crop0)
            if err_s:
                first_aligned = [gr.update()] * base_out_len
                if first_aligned:
                    first_aligned[0] = f"⚠️ Lỗi chẩn đoán: {err_s}"
                ph_v, cls_v, cf_v = 7.0, "NEUTRAL", "-"
            else:
                first_aligned = _cp_align_outputs(step_raw, base_out_len)
                ph_v, cls_v, cf_v = _cp_parse_metrics_from_aligned(first_aligned, step_raw, "Miếng #1")

            sc = str(orig_args[code_idx]).strip() if (code_idx is not None and str(orig_args[code_idx]).strip()) else "TN-01"
            records.append({
                "index": 1,
                "label": "Miếng #1",
                "sample_code": sc,
                "ai_ph": _cp_clamp_ph(ph_v),
                "cls_label": cls_v,
                "conf": cf_v,
                "hex": rois[0]["hex_color"],
                "thumb_uri": _cp_patch_to_thumb_uri(crop0),
                "err_msg": err_s,
            })
        else:
            raw_code = str(orig_args[code_idx]).strip() if (code_idx is not None and orig_args[code_idx] is not None) else ""
            seq_codes = _cp_next_codes(db_p, raw_code, len(rois))

            for idx_r, r_item in enumerate(rois):
                patch_lbl = f"Miếng #{r_item['index']}"
                crop_i = _cp_extract_patch(raw_img, r_item)
                step_args = list(orig_args)
                if img_idx is not None and crop_i is not None:
                    step_args[img_idx] = crop_i
                if code_idx is not None:
                    step_args[code_idx] = seq_codes[idx_r]

                step_raw, err_s = _cp_run_legacy_safe(orig_fn, step_args, img_idx, crop_i)
                if err_s:
                    records.append({
                        "index": r_item["index"],
                        "label": patch_lbl,
                        "sample_code": seq_codes[idx_r],
                        "ai_ph": 7.0,
                        "cls_label": "NEUTRAL",
                        "conf": "-",
                        "hex": r_item["hex_color"],
                        "thumb_uri": _cp_patch_to_thumb_uri(crop_i),
                        "err_msg": err_s,
                    })
                    continue

                step_aligned = _cp_align_outputs(step_raw, base_out_len)
                if idx_r == 0:
                    first_aligned = step_aligned

                ph_v, cls_v, cf_v = _cp_parse_metrics_from_aligned(step_aligned, step_raw, patch_lbl)
                records.append({
                    "index": r_item["index"],
                    "label": patch_lbl,
                    "sample_code": seq_codes[idx_r],
                    "ai_ph": _cp_clamp_ph(ph_v),
                    "cls_label": cls_v,
                    "conf": cf_v,
                    "hex": r_item["hex_color"],
                    "thumb_uri": _cp_patch_to_thumb_uri(crop_i),
                    "err_msg": "",
                })

        rec0 = records[0] if records else {"index": 1, "label": "Miếng #1", "sample_code": "TN-01", "ai_ph": 7.0, "hex": "#10b981"}
        ph0_safe = _cp_clamp_ph(rec0["ai_ph"])
        radio_choices = [(f"{r['label']} • {r['sample_code']} (AI: {_cp_clamp_ph(r['ai_ph']):.2f})", r["sample_code"]) for r in records] or [("Miếng #1 • TN-01", "TN-01")]
        spec_html = _cp_render_spectrum(ph0_safe, ph0_safe, rec0["sample_code"], rec0["label"], rec0["hex"])
        cards_html = _cp_render_cards(records, batch_code) if is_multi else ""
        mp_md = gr.update(value=cards_html, visible=bool(cards_html))

        extra_out = [
            mp_md,
            gr.update(visible=True),
            gr.update(choices=radio_choices, value=rec0["sample_code"], visible=(len(records) >= 2)),
            spec_html,
            ph0_safe,
            "",
            records,
        ]
        return tuple(first_aligned + extra_out)

    return _smart_runner

def _cp_make_smart_save(orig_fn, save_in_list, base_out_len, db_obj):
    def _save_runner(*all_args):
        orig_args = list(all_args[:-2])
        scan_mode = all_args[-2]
        mp_st = all_args[-1] or {}
        rois = _cp_norm_rois(mp_st.get("rois", []))

        img_idx, code_idx = None, None
        for i, comp in enumerate(save_in_list):
            c_cls = type(comp).__name__
            if img_idx is None and c_cls == "Image":
                img_idx = i
            elif code_idx is None and c_cls == "Textbox":
                lbl = str(getattr(comp, "label", "") or "").lower()
                if "mã" in lbl or "code" in lbl or "sample" in lbl:
                    code_idx = i

        db_p = str(getattr(db_obj, "db_path", getattr(db_obj, "path", "/content/CHROMAPATCH/data/chromapatch.db")))
        raw_img = orig_args[img_idx] if (img_idx is not None and img_idx < len(orig_args)) else None
        is_multi = (scan_mode == "🧩 Quét nhiều gạc" or len(rois) >= 2)

        if not is_multi:
            step_raw, _ = _cp_run_legacy_safe(orig_fn, orig_args, img_idx, raw_img)
            return tuple(_cp_align_outputs(step_raw, base_out_len))

        raw_code = str(orig_args[code_idx]).strip() if (code_idx is not None and orig_args[code_idx] is not None) else ""
        seq_codes = _cp_next_codes(db_p, raw_code, len(rois))
        saved_codes = []
        last_aligned = [gr.update()] * base_out_len

        for idx_r, r_item in enumerate(rois):
            crop_i = _cp_extract_patch(raw_img, r_item) if raw_img is not None else None
            step_args = list(orig_args)
            if img_idx is not None and crop_i is not None:
                step_args[img_idx] = crop_i
            if code_idx is not None:
                step_args[code_idx] = seq_codes[idx_r]
            step_raw, err_s = _cp_run_legacy_safe(orig_fn, step_args, img_idx, crop_i)
            if not err_s:
                last_aligned = _cp_align_outputs(step_raw, base_out_len)
                saved_codes.append(seq_codes[idx_r])

        if saved_codes and last_aligned:
            for j, val_j in enumerate(last_aligned):
                if isinstance(val_j, str) and ("lưu" in val_j.lower() or "thành công" in val_j.lower() or "mẫu" in val_j.lower() or j == 0):
                    last_aligned[j] = f"✅ **Đã lưu {len(saved_codes)} mẫu nhiều gạc:** `{', '.join(saved_codes)}`"
                    break

        return tuple(last_aligned)

    return _save_runner
# ==============================================================================

from chromapatch.ml_upgrade import build_ml_calibration_tab, run_multipass_diagnosis
import sqlite3
import json
import uuid
from PIL import Image
from chromapatch.color_science import (
    compute_comprehensive_ph_from_lab,
    _build_accurate_spectrum_html,
    retrain_incremental_ph_model,
    _lab_to_hex_safe,
)


_CP_ACTIVE_LIGHTING = ["NORMAL_LIGHT"]
_CP_LAST_DIAG = {
    "sample_code": "",
    "estimated_ph": None,
    "lab_l": 40.0,
    "lab_a": 0.0,
    "lab_b": 0.0,
    "lighting_mode": "NORMAL_LIGHT",
    "formula_group": "G2+Ca",
}


def _make_unique_sample_code(db, raw_code):
    import datetime, random
    base = (raw_code or "").strip()
    tag = f"{datetime.datetime.now().strftime('%H%M%S')}_{random.randint(10, 99)}"
    cand = f"{base or 'MAU'}_{tag}" if (not base or base.upper() in ("TN2-01", "SAMPLE", "MAU")) else base
    existing = set()
    try:
        for r in (db.list_patches(limit=3000) or []):
            c = str(r.get("sample_code") or "").strip()
            if c:
                existing.add(c)
    except Exception:
        pass
    if cand not in existing:
        return cand
    idx = 2
    while f"{cand}_{idx:02d}" in existing:
        idx += 1
    return f"{cand}_{idx:02d}"

import html
import inspect
import re
from pathlib import Path
import matplotlib.pyplot as plt
import pandas as pd
import gradio as gr

from ..assistant_engine import build_report_markdown, call_groq_chat, run_single_patch_analysis
from ..color_science import (
    estimate_ph_from_real_gauze_anchors,
    estimate_ph_from_clitoria_scale,
    build_ph_spectrum_html,
    calibrate_and_augment_from_refs,
    lab_to_hex,
    load_calibration_profile,
    process_and_store_event_image,
)
from ..image_quality import (
    assess_image_quality,
    auto_detect_oriented_roi_pct,
    load_bgr_image,
    render_cropped_gauze_pil,
    render_oriented_roi_preview,
)
from ..method_b_ml import (
    build_cielab_trajectory_plot,
    list_registered_models,
    set_model_approval_and_active,
    train_and_register_classifier,
)
from ..text_normalizer import normalize_display_text
from .styles_and_js import CP_CSS, CP_HEAD_JS

import gradio as _gr_base_mod
import importlib as _cp_imp
_CP_LATEX_DELIMS = [
    {"left": "$$", "right": "$$", "display": True},
    {"left": "$", "right": "$", "display": False},
]
_BASE_GR_MARKDOWN = _cp_imp.import_module('gradio.components.markdown').Markdown
def _cp_markdown(*args, **kwargs):
    kwargs.setdefault("latex_delimiters", _CP_LATEX_DELIMS)
    return _BASE_GR_MARKDOWN(*args, **kwargs)
_cp_markdown._cp_orig = _BASE_GR_MARKDOWN
_cp_markdown._cp_is_wrapper = True
gr.Markdown = _cp_markdown
gr.Markdown = _cp_markdown


def _normalize_history(history):
    out = []
    if not history:
        return out
    for item in history:
        if isinstance(item, dict) and "role" in item:
            c = item.get("content", "")
            if isinstance(c, list):
                c = " ".join(str(x.get("text", x)) if isinstance(x, dict) else str(x) for x in c)
            out.append({"role": item["role"], "content": normalize_display_text(str(c))})
        elif isinstance(item, (list, tuple)) and len(item) >= 2:
            if item[0]:
                out.append({"role": "user", "content": normalize_display_text(str(item[0]))})
            if item[1]:
                out.append({"role": "assistant", "content": normalize_display_text(str(item[1]))})
    return out


def _clean_num(val):
    if val is None:
        return None
    try:
        f = float(val)
        return None if pd.isna(f) else f
    except Exception:
        return None



def _extract_antiglare_lab_from_pil(pil_img, fallback_lab):
    try:
        if pil_img is None:
            return fallback_lab
        import cv2
        import numpy as np

        rgb = np.asarray(pil_img.convert("RGB"), dtype=np.uint8)
        if rgb.size == 0:
            return fallback_lab
        h, w = rgb.shape[:2]
        y0, y1 = int(h * 0.12), max(int(h * 0.88), int(h * 0.12) + 1)
        x0, x1 = int(w * 0.12), max(int(w * 0.88), int(w * 0.12) + 1)
        core = rgb[y0:y1, x0:x1]
        if core.size == 0:
            core = rgb

        bgr = cv2.cvtColor(core, cv2.COLOR_RGB2BGR)
        lab_u8 = cv2.cvtColor(bgr, cv2.COLOR_BGR2LAB).reshape(-1, 3).astype(np.float32)
        L = lab_u8[:, 0] * (100.0 / 255.0)
        a = lab_u8[:, 1] - 128.0
        b = lab_u8[:, 2] - 128.0
        chroma = np.sqrt(a * a + b * b)

        non_glare = ~((L > 68.0) & (chroma < 22.0))
        if np.count_nonzero(non_glare) >= max(25, int(0.15 * len(L))):
            L, a, b, chroma = L[non_glare], a[non_glare], b[non_glare], chroma[non_glare]

        if len(chroma) >= 20 and np.percentile(chroma, 75) > 18.0:
            thr = np.percentile(chroma, 40)
            rich = chroma >= thr
            if np.count_nonzero(rich) >= 15:
                return (float(np.median(L[rich])), float(np.median(a[rich])), float(np.median(b[rich])))

        return (float(np.median(L)), float(np.median(a)), float(np.median(b)))
    except Exception:
        return fallback_lab


def _next_sequential_sample_code(db, current_code=None, keep_if_unused=False) -> str:
    import re
    existing = set()
    latest_pref = "TN-"
    max_num_by_pref = {}

    try:
        rows = db.list_patches(limit=3000) or []
        for idx, r in enumerate(rows):
            c = str(r.get("sample_code") or "").strip()
            if not c:
                continue
            existing.add(c)
            m = re.match(r"^([A-Za-z0-9]+[-_])(\d+)$", c)
            if m:
                pref = m.group(1)
                num = int(m.group(2))
                if idx == 0:
                    latest_pref = pref
                max_num_by_pref[pref.upper()] = max(max_num_by_pref.get(pref.upper(), 0), num)
    except Exception:
        pass

    cur = str(current_code or "").strip()
    if keep_if_unused and cur and cur not in existing:
        return cur

    m_cur = re.match(r"^([A-Za-z0-9]+[-_])(\d+)$", cur)
    if m_cur:
        pref = m_cur.group(1)
        width = max(2, len(m_cur.group(2)))
        start_n = max(max_num_by_pref.get(pref.upper(), 0), int(m_cur.group(2))) + 1
    else:
        pref = latest_pref or "TN-"
        width = 2
        start_n = max_num_by_pref.get(pref.upper(), 0) + 1

    cand = f"{pref}{start_n:0{width}d}"
    while cand in existing:
        start_n += 1
        cand = f"{pref}{start_n:0{width}d}"
    return cand


def _draw_roi_target_overlay(cropped_pil, sub_box_pct, picked_pt_pct, mode_norm):
    if cropped_pil is None:
        return None
    from PIL import ImageDraw
    img = cropped_pil.copy()
    draw = ImageDraw.Draw(img)
    iw, ih = img.size
    bx1, by1, bx2, by2 = [float(v) for v in sub_box_pct]
    px, py = float(picked_pt_pct[0]), float(picked_pt_pct[1])

    x1 = max(1, int(round(iw * bx1 / 100.0)))
    y1 = max(1, int(round(ih * by1 / 100.0)))
    x2 = min(iw - 2, max(x1 + 4, int(round(iw * bx2 / 100.0))))
    y2 = min(ih - 2, max(y1 + 4, int(round(ih * by2 / 100.0))))
    cx = int(round(iw * px / 100.0))
    cy = int(round(ih * py / 100.0))

    col = (244, 63, 94) if mode_norm == "MAX_REACTION" else (250, 204, 21)
    w_line = max(2, int(round(min(iw, ih) / 70)))
    draw.rectangle([x1, y1, x2, y2], outline=col, width=w_line)
    r = max(4, int(round(min(iw, ih) / 28)))
    draw.ellipse([cx - r, cy - r, cx + r, cy + r], outline=col, width=w_line)
    draw.line([(cx - r - 4, cy), (cx + r + 4, cy)], fill=col, width=max(1, w_line - 1))
    draw.line([(cx, cy - r - 4), (cx, cy + r + 4)], fill=col, width=max(1, w_line - 1))
    return img



# === CHROMAPATCH_SAFE_ZIP_HELPER ===
def _cp_build_safe_zip_archive(root_dir, out_name="CHROMAPATCH_tab2_backup.zip"):
    import datetime, shutil, sqlite3, zipfile
    from pathlib import Path
    root = Path(root_dir)
    out_dir = Path(str(Path(__file__).resolve().parent / "exports"))
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    zip_path = out_dir / f"{Path(out_name).stem}_{stamp}.zip"
    snap_dir = Path("/tmp/cp_zip_snap")
    shutil.rmtree(snap_dir, ignore_errors=True)
    snap_dir.mkdir(parents=True, exist_ok=True)

    skip_dirs = {"__pycache__", ".git", "exports"}
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for p in sorted(root.rglob("*")):
            rel = p.relative_to(root)
            if any(part in skip_dirs or ".bak" in part for part in rel.parts):
                continue
            if not p.is_file() or p.is_symlink():
                continue
            if p.suffix in (".pyc",):
                continue
            if p.suffix == ".db":
                snap_db = snap_dir / p.name
                try:
                    src_conn = sqlite3.connect(str(p))
                    dst_conn = sqlite3.connect(str(snap_db))
                    src_conn.backup(dst_conn)
                    dst_conn.close()
                    src_conn.close()
                    zf.write(snap_db, arcname=str(Path(root.name) / rel))
                    continue
                except Exception:
                    pass
            try:
                zf.write(p, arcname=str(Path(root.name) / rel))
            except Exception:
                continue
    return str(zip_path)

def build_gradio_app(db, storage):
    def _kpi_html():
        k = db.get_kpis()
        cal = load_calibration_profile()
        h0, ha, hb = lab_to_hex(cal["t0_blue"]), lab_to_hex(cal["acid_red"]), lab_to_hex(cal["base_green"])
        return (
            f"<div style='display:flex;gap:10px;flex-wrap:wrap;margin:8px 0;align-items:center;'>"
            f"<div class='cp-kpi-card' style='border-left-color:#0d9488;'>🧪 <b>Mẫu CSDL:</b> <span style='color:#0f766e;font-weight:800;'>{k['patches']}</span></div>"
            f"<div class='cp-kpi-card' style='border-left-color:#0284c7;'>🔬 <b>Mẫu thực nghiệm:</b> <span style='color:#0369a1;font-weight:800;'>{k['real_samples']}</span></div>"
            f"<div class='cp-kpi-card' style='border-left-color:#d97706;'>🤖 <b>Mô hình AI:</b> <span style='color:#b45309;font-weight:800;'>{k['models']}</span></div>"
            f"<div class='cp-kpi-card' style='border-left-color:#6366f1;display:flex;align-items:center;gap:6px;'>"
            f"🎨 <b>Mốc chuẩn:</b>"
            f"<span title='t₀' style='display:inline-block;width:15px;height:15px;border-radius:4px;background:{h0};border:1.5px solid #475569;'></span>"
            f"<span title='HCl 0.1M' style='display:inline-block;width:15px;height:15px;border-radius:4px;background:{ha};border:1.5px solid #475569;'></span>"
            f"<span title='NaOH 0.1M' style='display:inline-block;width:15px;height:15px;border-radius:4px;background:{hb};border:1.5px solid #475569;'></span>"
            f"</div></div>"
        )

    def _saved_dd_update():
        choices = db.list_saved_diagnostic_choices()
        val = choices[0][1] if choices else None
        return gr.update(choices=choices, value=val)

    def _inspect_saved_event(event_id):
        if not event_id:
            return None, None, "<div style='padding:12px;color:#64748b;'>Chưa có bản ghi chẩn đoán nào được lưu. Hãy đo một mẫu ở Tab 1!</div>", "Chưa có dữ liệu lưu."
        detail = db.get_saved_diagnostic_detail(event_id)
        if not detail:
            return None, None, "<div style='padding:12px;color:#e11d48;'>Không tìm thấy dữ liệu bản ghi này.</div>", ""

        cal = load_calibration_profile()
        est_ph_raw = detail.get("estimated_ph")
        est_ph = float(est_ph_raw) if est_ph_raw is not None else 7.0
        pred_cls = detail.get("predicted_class") or ("ACIDIC" if est_ph < 6.0 else ("ALKALINE" if est_ph > 8.0 else "NEAR_NEUTRAL"))
        conf = float(detail["confidence"] if detail.get("confidence") is not None else 0.9)
        lab_t = (
            float(detail["lab_l"] if detail.get("lab_l") is not None else 38.0),
            float(detail["lab_a"] if detail.get("lab_a") is not None else 0.0),
            float(detail["lab_b"] if detail.get("lab_b") is not None else -15.0),
        )
        spec_html = build_ph_spectrum_html(est_ph, pred_cls, conf, lab_t, tuple(cal["t0_blue"]))

        orig_pil, crop_pil = None, None
        img_status_note = ""

        p_prev_resolved = storage.resolve_path(detail.get("roi_preview_path"))
        p_crop_resolved = storage.resolve_path(detail.get("cropped_image_path"))
        p_orig_resolved = storage.resolve_path(detail.get("image_path"))

        if p_prev_resolved and p_prev_resolved.exists():
            try:
                from PIL import Image as _PILImg
                orig_pil = _PILImg.open(str(p_prev_resolved)).convert("RGB")
            except Exception:
                orig_pil = None

        if p_crop_resolved and p_crop_resolved.exists():
            try:
                from PIL import Image as _PILImg
                crop_pil = _PILImg.open(str(p_crop_resolved)).convert("RGB")
            except Exception:
                crop_pil = None

        roi_desc = ""
        roi_parsed = None
        if detail.get("roi_json"):
            try:
                roi_parsed = json.loads(str(detail["roi_json"]))
                if isinstance(roi_parsed, (list, tuple)) and len(roi_parsed) >= 5:
                    roi_desc = f"Tâm `({float(roi_parsed[0]):.1f}%, {float(roi_parsed[1]):.1f}%)`, Cỡ `{float(roi_parsed[2]):.1f}% × {float(roi_parsed[3]):.1f}%`, Góc `{float(roi_parsed[4]):.1f}°`"
            except Exception:
                roi_parsed = None

        if (orig_pil is None or crop_pil is None) and p_orig_resolved and p_orig_resolved.exists():
            try:
                bgr = load_bgr_image(str(p_orig_resolved))
                if isinstance(roi_parsed, (list, tuple)) and len(roi_parsed) >= 5:
                    cx_p, cy_p, w_p, h_p, ang_d = float(roi_parsed[0]), float(roi_parsed[1]), float(roi_parsed[2]), float(roi_parsed[3]), float(roi_parsed[4])
                    n_pts = int(roi_parsed[5]) if len(roi_parsed) > 5 else 5
                    t_box = tuple(roi_parsed[6]) if len(roi_parsed) > 6 and isinstance(roi_parsed[6], (list, tuple)) and len(roi_parsed[6]) == 4 else (0.0, 0.0, 100.0, 100.0)
                else:
                    cx_p, cy_p, w_p, h_p, ang_d = auto_detect_oriented_roi_pct(bgr)
                    n_pts = 5
                    t_box = (0.0, 0.0, 100.0, 100.0)
                if orig_pil is None:
                    orig_pil = render_oriented_roi_preview(bgr, cx_p, cy_p, w_p, h_p, ang_d, num_points=n_pts)
                if crop_pil is None:
                    crop_pil = render_cropped_gauze_pil(bgr, cx_p, cy_p, w_p, h_p, ang_d, trim_box=t_box)
            except Exception:
                pass

        if orig_pil is not None and crop_pil is not None:
            img_status_note = "✅ Đã lưu trọn bộ ảnh gốc ROI & miếng gạc cắt gọn"
        elif p_orig_resolved is None and detail.get("provenance") == "synthetic_titration":
            img_status_note = "🧬 Mẫu chuẩn độ ảo (không có ảnh chụp thực)"
        else:
            img_status_note = "⚠️ Bản ghi cũ trước khi nâng cấp chưa lưu tệp ảnh riêng"

        ph_diag_str = f"**`pH = {est_ph:.2f}`**" if est_ph_raw is not None else "`Chưa có dữ liệu pH`"
        err_line = ""
        if detail.get("measured_ph") is not None and est_ph_raw is not None:
            diff = abs(est_ph - float(detail["measured_ph"]))
            err_line = f"- **pH đo máy đối chiếu:** `{float(detail['measured_ph']):.2f}` (Sai số ΔpH = `{diff:.2f}`)\n"
        elif detail.get("nominal_ph") is not None:
            err_line = f"- **pH danh định dung dịch:** `{float(detail['nominal_ph']):.2f}`\n"

        hex_col = _lab_to_hex_safe(lab_t[0], lab_t[1], lab_t[2])
        light_lbl = "Ánh sáng lý tưởng" if detail.get("lighting_mode") == "IDEAL_LIGHT" else "Ánh sáng bình thường"
        ts_str = str(detail.get("created_at") or "")[:19].replace("T", " ")

        md_info = (
            f"#### 📋 Hồ sơ Chẩn đoán: `{detail['sample_code']}` (Nhóm `{detail['formula_group']}`)\n"
            f"- **🎯 Độ pH chẩn đoán:** {ph_diag_str} — **Phân lớp:** `{pred_cls}` (Độ tin cậy `{conf:.0%}`)\n"
            f"{err_line}"
            f"- **🎨 Tọa độ CIELAB:** L* = `{lab_t[0]:.2f}`, a* = `{lab_t[1]:.2f}`, b* = `{lab_t[2]:.2f}` | **Mã màu:** `{hex_col}` | **ΔE*₀₀ = `{float(detail.get('delta_e2000') or 0.0):.2f}`**\n"
            f"- **📐 Khung ROI & Môi trường:** {roi_desc or 'Tự động ôm sát gạc'} | `{light_lbl}`\n"
            f"- **🤖 Bộ giải thuật:** `{detail.get('method_used') or 'Sigmoid-CIELAB'}` | **Lưu trữ ảnh:** {img_status_note}\n"
            f"- **🕒 Thời điểm lưu:** `{ts_str}` | **Mã sự kiện:** `{detail['event_id']}`"
        )
        return orig_pil, crop_pil, spec_html, md_info

    def _delete_saved_record(event_id):
        if not event_id:
            raise gr.Error("Chưa chọn bản ghi cần xóa!")
        ok = db.delete_saved_event(event_id)
        if not ok:
            raise gr.Error("Không thể xóa bản ghi này!")
        choices = db.list_saved_diagnostic_choices()
        next_val = choices[0][1] if choices else None
        o_img, c_img, s_html, d_md = _inspect_saved_event(next_val)
        return (
            gr.update(choices=choices, value=next_val),
            o_img,
            c_img,
            s_html,
            d_md,
            pd.DataFrame(db.list_patches()),
            _kpi_html(),
            "🗑️ Đã xóa bản ghi chẩn đoán khỏi cơ sở dữ liệu.",
        )

    def _update_preview(img_path, cx_p, cy_p, w_p, h_p, ang_d, tx1, ty1, tx2, ty2, pts_mode, use_wb, wx1, wy1, wx2, wy2, roi_mode_val="1. Giữa hộp căn chỉnh (CENTER_BOX)"):
        if not img_path:
            return None, None
        from chromapatch.color_science import extract_gauze_roi_and_color_id
        bgr = load_bgr_image(img_path)
        ih, iw = bgr.shape[:2]
        n_pts = 5 if "5" in str(pts_mode) else 1
        trim_box = (
            float(_clean_num(tx1) if _clean_num(tx1) is not None else 0.0),
            float(_clean_num(ty1) if _clean_num(ty1) is not None else 0.0),
            float(_clean_num(tx2) if _clean_num(tx2) is not None else 100.0),
            float(_clean_num(ty2) if _clean_num(ty2) is not None else 100.0),
        )
        wbox = (
            int(iw * float(wx1 or 20) / 100.0),
            int(ih * float(wy1 or 18) / 100.0),
            int(iw * float(wx2 or 34) / 100.0),
            int(ih * float(wy2 or 28) / 100.0),
        ) if use_wb else None
        prev = render_oriented_roi_preview(
            bgr,
            float(cx_p or 50.0),
            float(cy_p or 50.0),
            float(w_p or 16.0),
            float(h_p or 16.0),
            float(ang_d or 0.0),
            num_points=n_pts,
            white_box=wbox,
        )
        cropped_pil = render_cropped_gauze_pil(
            bgr,
            float(cx_p or 50.0),
            float(cy_p or 50.0),
            float(w_p or 16.0),
            float(h_p or 16.0),
            float(ang_d or 0.0),
            trim_box=trim_box,
        )
        try:
            cal = load_calibration_profile()
            roi_spec_tmp = (
                float(cx_p or 50.0),
                float(cy_p or 50.0),
                float(w_p or 16.0),
                float(h_p or 16.0),
                float(ang_d or 0.0),
                n_pts,
                trim_box,
            )
            r_info = extract_gauze_roi_and_color_id(bgr, roi_spec_tmp, roi_mode=roi_mode_val, ref_lab=tuple(cal["t0_blue"]))
            cropped_pil = _draw_roi_target_overlay(
                cropped_pil,
                r_info.get("sub_box_pct", (37.0, 37.0, 63.0, 63.0)),
                r_info.get("picked_pt_pct", (50.0, 50.0)),
                r_info.get("roi_mode", "CENTER_BOX"),
            )
        except Exception:
            pass
        return prev, cropped_pil

    def _on_image_upload(img_path, pts_mode, use_wb, wx1, wy1, wx2, wy2, roi_mode_val="1. Giữa hộp căn chỉnh (CENTER_BOX)", cur_sample_code=""):
        next_code = _next_sequential_sample_code(db, cur_sample_code, keep_if_unused=True)
        if not img_path:
            return 50.0, 50.0, 16.0, 16.0, 0.0, 0.0, 0.0, 100.0, 100.0, None, None, "Chưa tải ảnh.", next_code
        bgr = load_bgr_image(img_path)
        qa = assess_image_quality(bgr)
        cx_p, cy_p, w_p, h_p, ang_d = auto_detect_oriented_roi_pct(bgr)
        prev, cropped_pil = _update_preview(
            img_path, cx_p, cy_p, w_p, h_p, ang_d, 0.0, 0.0, 100.0, 100.0,
            pts_mode, use_wb, wx1, wy1, wx2, wy2, roi_mode_val=roi_mode_val
        )
        qa_txt = f"📷 **Kiểm tra ảnh:** {qa['status']} (Độ nét: `{qa['sharpness']}`, Lóa sáng: `{qa['glare_pct']}%`)"
        return cx_p, cy_p, w_p, h_p, ang_d, 0.0, 0.0, 100.0, 100.0, prev, cropped_pil, qa_txt, next_code

    def _auto_retrain_from_new_samples():
        try:
            with db.connect() as conn:
                n_total = conn.execute("SELECT COUNT(*) FROM color_features").fetchone()[0]
                n_real = conn.execute("SELECT COUNT(*) FROM patches WHERE provenance IN ('real_experimental', 'verified_reference')").fetchone()[0]
            if n_total >= 12 and n_real >= 1:
                plt.close("all")
                tr = train_and_register_classifier(db, storage, "RandomForestClassifier", test_size=0.25)
                set_model_approval_and_active(db, tr["model_id"], approval_status="APPROVED", set_active=True)
                plt.close("all")
        except Exception:
            pass

    def _orig_analyze_single(
        img_path, sample_code, fg, assay_type, substrate_type, t_min, is_base, nom_ph, meas_ph,
        cx_p, cy_p, w_p, h_p, ang_d, tx1, ty1, tx2, ty2,
        pts_mode, use_wb, wx1, wy1, wx2, wy2, method_choice, sel_model, roi_mode_val='1. Giữa hộp căn chỉnh (CENTER_BOX)'
    ):
        if '_make_unique_sample_code' in globals():
            sample_code = _make_unique_sample_code(db, sample_code)
        if not img_path:
            raise gr.Error("Vui lòng tải ảnh miếng gạc lên trước khi đo!")
        try:
            clean_t = _clean_num(t_min)
            if clean_t is None:
                clean_t = 5.0
            clean_nom = _clean_num(nom_ph)
            clean_meas = _clean_num(meas_ph)

            eid = f"EVT-{uuid.uuid4().hex[:8].upper()}"
            saved_path = storage.save_uploaded_image(img_path, event_id=eid)
            bgr = load_bgr_image(saved_path)
            ih, iw = bgr.shape[:2]
            n_pts = 5 if "5" in str(pts_mode) else 1
            trim_box = (
                float(_clean_num(tx1) if _clean_num(tx1) is not None else 0.0),
                float(_clean_num(ty1) if _clean_num(ty1) is not None else 0.0),
                float(_clean_num(tx2) if _clean_num(tx2) is not None else 100.0),
                float(_clean_num(ty2) if _clean_num(ty2) is not None else 100.0),
            )
            roi_spec = (
                float(cx_p or 50.0),
                float(cy_p or 50.0),
                float(w_p or 16.0),
                float(h_p or 16.0),
                float(ang_d or 0.0),
                n_pts,
                trim_box,
            )
            wbox = (
                int(iw * float(wx1 or 20) / 100.0),
                int(ih * float(wy1 or 18) / 100.0),
                int(iw * float(wx2 or 34) / 100.0),
                int(ih * float(wy2 or 28) / 100.0),
            ) if use_wb else None

            active_fg = str(fg or "G2+Ca")
            _light_now = str(_CP_ACTIVE_LIGHTING[0] or "NORMAL_LIGHT")
            clean_code = (sample_code or "SAMPLE").strip() or "SAMPLE"

            bid = db.get_or_create_default_batch(active_fg, "real_experimental")
            pid = db.create_patch(
                bid,
                clean_code,
                formula_group=active_fg,
                assay_type=assay_type or "PH_RESPONSE",
                substrate_type=substrate_type or "DROPWISE_GAUZE",
                nominal_ph=clean_nom,
                measured_ph=clean_meas,
                provenance="real_experimental",
            )
            db.create_observation_event(
                pid,
                time_min=clean_t,
                is_baseline=bool(is_base),
                observed_ph=None,
                image_path=saved_path,
                provenance="real_experimental",
                event_id=eid,
            )
            feat_out = process_and_store_event_image(
                db, storage, eid, saved_path, roi_spec, white_box=wbox, provenance="real_experimental"
            )
            res = run_single_patch_analysis(
                db, storage, eid, method_choice=method_choice or "AUTO", selected_model_id=sel_model, formula_group=active_fg
            )

            prev, cropped_pil = _update_preview(
                saved_path, roi_spec[0], roi_spec[1], roi_spec[2], roi_spec[3], roi_spec[4],
                trim_box[0], trim_box[1], trim_box[2], trim_box[3], pts_mode, use_wb, wx1, wy1, wx2, wy2
            )
            vis_paths = storage.save_event_visual_artifacts(eid, orig_pil=prev, crop_pil=cropped_pil)

            _l_val = float(res["lab_l"])
            _a_val = float(res["lab_a"])
            _b_val = float(res["lab_b"])
            comp_ph, comp_anchor, comp_dist = compute_comprehensive_ph_from_lab(
                (_l_val, _a_val, _b_val),
                db=db,
                formula_group=active_fg,
                cropped_pil=cropped_pil,
                lighting_mode=_light_now,
            )
            final_ph = round(float(comp_ph), 2)
            final_cls = "ACIDIC" if final_ph < 6.0 else ("ALKALINE" if final_ph > 8.0 else "NEAR_NEUTRAL")
            final_conf = float(res.get("confidence") or 0.9)
            final_method = f"{res.get('engine_used', 'Hybrid-ML')} + Phổ thực nghiệm"

            # Ghi đồng bộ 100% kết quả & đường dẫn 3 ảnh vào cả 4 bảng SQLite
            db.save_complete_diagnostic_result(
                patch_id=pid,
                event_id=eid,
                sample_code=clean_code,
                formula_group=active_fg,
                estimated_ph=final_ph,
                predicted_class=final_cls,
                confidence=final_conf,
                lab_l=_l_val,
                lab_a=_a_val,
                lab_b=_b_val,
                delta_e2000=float(res["delta_e2000"]),
                method_used=final_method,
                lighting_mode=_light_now,
                anchor_label=str(comp_anchor or ""),
                roi_json=json.dumps(list(roi_spec)),
                image_path=saved_path,
                roi_preview_path=vis_paths.get("roi_preview_path"),
                cropped_image_path=vis_paths.get("cropped_image_path"),
                measured_ph=clean_meas,
                nominal_ph=clean_nom,
            )

            _CP_LAST_DIAG.update({
                "patch_id": pid,
                "event_id": eid,
                "sample_code": clean_code,
                "estimated_ph": final_ph,
                "lab_l": _l_val,
                "lab_a": _a_val,
                "lab_b": _b_val,
                "lighting_mode": _light_now,
                "formula_group": active_fg,
            })

            _auto_retrain_from_new_samples()

            spec_html = _build_accurate_spectrum_html(
                final_ph, (_l_val, _a_val, _b_val), comp_anchor, lighting_mode=_light_now, delta_lab=comp_dist
            )
            err_note = ""
            if clean_meas is not None:
                abs_err = abs(final_ph - clean_meas)
                err_note = f" | **Sai số so với máy đo:** ΔpH = `{abs_err:.2f}`"

            trim_note = ""
            if any(abs(v - d) > 0.5 for v, d in zip(trim_box, (0.0, 0.0, 100.0, 100.0))):
                trim_note = f" | **Gọt lõi sạch:** `({trim_box[0]:.0f}%, {trim_box[1]:.0f}%) → ({trim_box[2]:.0f}%, {trim_box[3]:.0f}%)`"

            card = (
                f"### Kết quả mẫu `{clean_code}` (`{final_method}` — {res['agreement']})\n"
                f"- **🎯 Độ pH chẩn đoán:** **`pH = {final_ph:.2f}`** (`{final_cls}`, độ tin cậy `{final_conf:.0%}`){err_note}\n"
                f"- **CIELAB:** L* = `{_l_val}`, a* = `{_a_val}`, b* = `{_b_val}` | **ΔE*₀₀:** `{res['delta_e2000']}`\n"
                f"- **Khung ROI:** Tâm `({roi_spec[0]:.1f}%, {roi_spec[1]:.1f}%)`, Cỡ `{roi_spec[2]:.1f}% × {roi_spec[3]:.1f}%`, Góc `{roi_spec[4]:.1f}°`{trim_note}\n"
                f"- **💾 Trạng thái lưu trữ:** Đã lưu trọn bộ thông số pH & 3 ảnh gốc/ROI/cắt gọn (`{eid}`)."
            )
            return prev, cropped_pil, spec_html, card, res["run_id"], _kpi_html(), pd.DataFrame(db.list_patches()), _saved_dd_update()
        except Exception as exc:
            raise gr.Error(f"Lỗi khi đo mẫu: {type(exc).__name__}: {exc}") from exc

    def _analyze_single(*args, **kwargs):
        res = run_multipass_diagnosis(_orig_analyze_single, db, *args, **kwargs)
        if isinstance(res, tuple) and len(res) == 8:
            return (*res, gr.update())
        return res

    def _quick_save_measured_ph(sample_code, quick_ph):
        if quick_ph is None or pd.isna(quick_ph):
            raise gr.Error("Nhập giá trị pH đo máy trước khi xác nhận!")
        ok = db.update_latest_patch_measured_ph(sample_code or "SAMPLE", float(quick_ph))
        if not ok:
            raise gr.Error("Không tìm thấy mã mẫu vừa đo để cập nhật!")
        _auto_retrain_from_new_samples()
        return f"✅ Đã lưu `pH đo máy = {float(quick_ph):.2f}` cho mẫu `{sample_code}` và tự huấn luyện lại AI!", pd.DataFrame(db.list_patches()), _kpi_html(), _saved_dd_update()

    def _analyze_batch(files, fg, batch_auto_roi, cx_p, cy_p, w_p, h_p, ang_d, pts_mode, use_wb, wx1, wy1, wx2, wy2, method_choice, sel_model):
        if not files:
            raise gr.Error("Vui lòng chọn ít nhất 1 ảnh để đo hàng loạt!")
        active_fg = str(fg or "G2+Ca")
        _light_now = str(_CP_ACTIVE_LIGHTING[0] or "NORMAL_LIGHT")
        bid = db.get_or_create_default_batch(active_fg, "real_experimental")
        n_pts = 5 if "5" in str(pts_mode) else 1
        rows_out = []
        for idx, fp in enumerate(files, start=1):
            eid = f"EVT-{uuid.uuid4().hex[:8].upper()}"
            saved_path = storage.save_uploaded_image(fp, event_id=eid)
            bgr = load_bgr_image(saved_path)
            ih, iw = bgr.shape[:2]
            if batch_auto_roi:
                bcx, bcy, bw, bh, bang = auto_detect_oriented_roi_pct(bgr)
            else:
                bcx, bcy, bw, bh, bang = float(cx_p or 50), float(cy_p or 50), float(w_p or 16), float(h_p or 16), float(ang_d or 0)
            roi_spec = (bcx, bcy, bw, bh, bang, n_pts, (0.0, 0.0, 100.0, 100.0))
            wbox = (int(iw * float(wx1 or 20) / 100.0), int(ih * float(wy1 or 18) / 100.0), int(iw * float(wx2 or 34) / 100.0), int(ih * float(wy2 or 28) / 100.0)) if use_wb else None
            code = _make_unique_sample_code(db, f"{active_fg}-TN2-{idx:02d}")
            pid = db.create_patch(bid, code, formula_group=active_fg, provenance="real_experimental")
            db.create_observation_event(pid, time_min=5.0, is_baseline=False, image_path=saved_path, provenance="real_experimental", event_id=eid)
            process_and_store_event_image(db, storage, eid, saved_path, roi_spec, white_box=wbox, provenance="real_experimental")
            res = run_single_patch_analysis(db, storage, eid, method_choice=method_choice or "AUTO", selected_model_id=sel_model, formula_group=active_fg)
            prev, cropped_pil = _update_preview(saved_path, bcx, bcy, bw, bh, bang, 0.0, 0.0, 100.0, 100.0, pts_mode, use_wb, wx1, wy1, wx2, wy2)
            vis_paths = storage.save_event_visual_artifacts(eid, orig_pil=prev, crop_pil=cropped_pil)
            comp_ph, comp_anchor, _ = compute_comprehensive_ph_from_lab((float(res["lab_l"]), float(res["lab_a"]), float(res["lab_b"])), db=db, formula_group=active_fg, cropped_pil=cropped_pil, lighting_mode=_light_now)
            final_ph = round(float(comp_ph), 2)
            final_cls = "ACIDIC" if final_ph < 6.0 else ("ALKALINE" if final_ph > 8.0 else "NEAR_NEUTRAL")
            db.save_complete_diagnostic_result(
                patch_id=pid,
                event_id=eid,
                sample_code=code,
                formula_group=active_fg,
                estimated_ph=final_ph,
                predicted_class=final_cls,
                confidence=float(res.get("confidence") or 0.9),
                lab_l=float(res["lab_l"]),
                lab_a=float(res["lab_a"]),
                lab_b=float(res["lab_b"]),
                delta_e2000=float(res["delta_e2000"]),
                method_used=res["engine_used"],
                lighting_mode=_light_now,
                anchor_label=str(comp_anchor or ""),
                roi_json=json.dumps(list(roi_spec)),
                image_path=saved_path,
                roi_preview_path=vis_paths.get("roi_preview_path"),
                cropped_image_path=vis_paths.get("cropped_image_path"),
            )
            rows_out.append({
                "Mã mẫu": code,
                "Góc ROI": f"{bang:.1f}°",
                "Phân lớp": final_cls,
                "pH dự đoán": final_ph,
                "ΔE*00": res["delta_e2000"],
                "L*": res["lab_l"],
                "a*": res["lab_a"],
                "b*": res["lab_b"],
            })
        _auto_retrain_from_new_samples()
        return pd.DataFrame(rows_out), _kpi_html(), pd.DataFrame(db.list_patches()), _saved_dd_update()

    def _run_ref_calibration(ref_files, fg):
        if not ref_files:
            raise gr.Error("Vui lòng chọn file .zip chứa 3 ảnh gốc hoặc chọn cùng lúc 3 ảnh mẫu!")
        res = calibrate_and_augment_from_refs(ref_files, db, storage, formula_group=fg or "G2")
        prof = res["profile"]
        plt.close("all")
        tr = train_and_register_classifier(db, storage, "RandomForestClassifier", test_size=0.25)
        set_model_approval_and_active(db, tr["model_id"], approval_status="APPROVED", set_active=True)
        models = list_registered_models(db)
        df_m = pd.DataFrame([
            {
                "Mã mô hình": m["model_id"],
                "Thuật toán": m["model_name"],
                "Độ chính xác": f"{m['metrics']['accuracy']:.1%}",
                "Trạng thái": m["approval_status"],
                "Đang bật": "✅" if m["is_active"] else "",
            }
            for m in models
        ])
        msg = (
            f"✅ **Đã hiệu chuẩn xong 3 ảnh gốc & kích hoạt AI (`{tr['model_id']}` — độ chính xác {tr['metrics']['accuracy']:.1%})!**\n"
            f"- 🔵 **Mẫu t₀:** `{prof['files']['t0']}` → L* = `{prof['t0_blue'][0]}`, a* = `{prof['t0_blue'][1]}`, b* = `{prof['t0_blue'][2]}`\n"
            f"- 🟢 **Mẫu NaOH 0.1M:** `{prof['files']['base']}` → L* = `{prof['base_green'][0]}`, a* = `{prof['base_green'][1]}`, b* = `{prof['base_green'][2]}`\n"
            f"- 🔴 **Mẫu HCl 0.1M:** `{prof['files']['acid']}` → L* = `{prof['acid_red'][0]}`, a* = `{prof['acid_red'][1]}`, b* = `{prof['acid_red'][2]}`\n"
            f"- 🧬 Đã sinh thêm **{res['created_virtual']} mẫu chuẩn độ** dọc theo đường cong Sigmoid."
        )
        return msg, pd.DataFrame(db.list_patches()), _kpi_html(), df_m, gr.update(choices=[m["model_id"] for m in models], value=tr["model_id"]), _saved_dd_update()

    def _filter_patches(f_grp, f_cls, f_src):
        return pd.DataFrame(db.list_patches(f_grp, f_cls, f_src))

    def _export_excel():
        rows = db.list_patches()
        out_p = storage.export_table_file(rows)
        return out_p, f"✅ Đã xuất bảng số liệu ra tệp `{out_p}`."

    def _backup_zip(include_code):
        try:
            zp = storage.create_backup_zip(include_code=bool(include_code))
            zp_path = Path(str(zp)) if zp else None
            if not zp_path or not zp_path.exists() or zp_path.stat().st_size == 0:
                zp = _cp_build_safe_zip_archive(Path(__file__).resolve().parents[2], include_code=bool(include_code))
                zp_path = Path(zp)
            return str(zp_path), f"Đã xuất file ZIP: {zp_path.name} ({zp_path.stat().st_size / 1024:.1f} KB)"
        except Exception as e:
            try:
                zp = _cp_build_safe_zip_archive(Path(__file__).resolve().parents[2], include_code=bool(include_code))
                zp_path = Path(zp)
                return str(zp_path), f"Đã xuất ZIP dự phòng (bỏ qua lỗi gốc: {e})"
            except Exception as e2:
                return None, f"Lỗi xuất ZIP: {e2}"

    def _sync_drive_ui():
        try:
            return storage.sync_google_drive()
        except Exception as ex:
            return f"⚠️ Không đồng bộ được Google Drive: `{ex}`"

    def _train_ui(algo, t_size):
        out = train_and_register_classifier(db, storage, algorithm=algo, test_size=t_size)
        set_model_approval_and_active(db, out["model_id"], approval_status="APPROVED", set_active=True)
        models = list_registered_models(db)
        df_m = pd.DataFrame([
            {
                "Mã mô hình": m["model_id"],
                "Thuật toán": m["model_name"],
                "Độ chính xác": f"{m['metrics']['accuracy']:.1%}",
                "Trạng thái": m["approval_status"],
                "Đang bật": "✅" if m["is_active"] else "",
            }
            for m in models
        ])
        return df_m, gr.update(choices=[m["model_id"] for m in models], value=out["model_id"]), out["fig_cm"], out["fig_fi"], out["fig_traj"], _kpi_html()

    def _gen_report(fg):
        models = list_registered_models(db)
        return build_report_markdown(db, db.get_kpis(), models, formula_group=fg)

    def _toggle_drawer(is_open):
        nxt = not bool(is_open)
        return nxt, gr.update(visible=nxt)

    def _save_groq_cfg(api_key, model_name, fast_mode):
        storage.save_secrets(
            {
                "groq_api_key": (api_key or "").strip(),
                "groq_model": model_name,
                "fast_low_token": bool(fast_mode),
            }
        )
        return f"✅ Đã lưu cấu hình Groq (`{model_name}`, Tiết kiệm token: {'Bật' if fast_mode else 'Tắt'})."

    def _on_select_msg(history, evt: gr.SelectData):
        clean_hist = _normalize_history(history)
        raw_idx = evt.index[0] if isinstance(evt.index, (list, tuple)) else evt.index
        try:
            idx = int(raw_idx)
        except (TypeError, ValueError):
            return None, gr.update(visible=False), ""
        if not (0 <= idx < len(clean_hist)):
            return None, gr.update(visible=False), ""
        target = clean_hist[idx]
        who = "Chibi Bot" if target["role"] == "assistant" else "Bạn"
        first_line = target["content"].strip().splitlines()[0] if target["content"].strip() else ""
        snippet = re.sub(r"[#*$\\`]+", "", first_line)
        snippet = re.sub(r"\s+", " ", snippet).strip()
        if len(snippet) > 30:
            snippet = snippet[:30] + "…"
        banner_html = (
            f'<div class="cp-reply-bar" data-msg-idx="{idx}" title="Nhấp để cuộn tới mốc #{idx + 1}">'
            f'↩️ <b>Mốc #{idx + 1} ({who}):</b> “{html.escape(snippet)}”'
            f'</div>'
        )
        return idx, gr.update(visible=True), banner_html

    def _cancel_reply():
        return None, gr.update(visible=False), ""

    def _chat_submit(msg, history, reply_idx, fg):
        import gradio as _gr
        from chromapatch.assistant_engine import safe_chromapatch_reply
        u_txt = str(msg or '').strip()
        base_hist = history if isinstance(history, (list, tuple)) else (reply_idx if 'reply_idx' and isinstance(reply_idx, (list, tuple)) else [])
        hist = list(base_hist)
        if not u_txt:
            return '', hist, hist, _gr.update()
        ctx = globals().get('_CP_LAST_DIAG', {})
        fg_now = str(ctx.get('formula_group') or 'G2+Ca') if isinstance(ctx, dict) else 'G2+Ca'
        try:
            reply = safe_chromapatch_reply(u_txt, db=db, diag_payload=ctx, formula_group=fg_now, history=hist)
        except Exception as _e:
            reply = f'⚠️ Lỗi trợ lý ({type(_e).__name__}): {_e}'
        is_msg_dict = True
        if hist and isinstance(hist[0], (list, tuple)):
            is_msg_dict = False
        if is_msg_dict:
            hist.append({'role': 'user', 'content': u_txt})
            hist.append({'role': 'assistant', 'content': str(reply)})
        else:
            hist.append((u_txt, str(reply)))
        return '', hist, hist, _gr.update(visible=False)

    init_secrets = storage.load_secrets()
    init_saved_choices = db.list_saved_diagnostic_choices()
    init_saved_val = init_saved_choices[0][1] if init_saved_choices else None

    blocks_kwargs = {"title": "CHROMAPATCH Lab Studio v3.3"}
    if "css" in inspect.signature(gr.Blocks.__init__).parameters:
        blocks_kwargs["css"] = CP_CSS
    if "head" in inspect.signature(gr.Blocks.__init__).parameters:
        blocks_kwargs["head"] = CP_HEAD_JS

    welcome_bot = [
        {
            "role": "assistant",
            "content": "Bíp bíp! 🤖 Mình là **Chibi Lab Bot**. Cần soi **ΔE*₀₀**, kiểm tra độ tin cậy pH hay so sánh công thức nào thì nhắn mình nhé!",
        }
    ]
    chatbot_kwargs = {"label": "Hội thoại", "height": 260, "value": welcome_bot}
    cb_params = inspect.signature(gr.Chatbot.__init__).parameters
    if "type" in cb_params:
        chatbot_kwargs["type"] = "messages"
    if "latex_delimiters" in cb_params:
        chatbot_kwargs["latex_delimiters"] = _CP_LATEX_DELIMS

    with gr.Blocks(**blocks_kwargs) as demo:
        with gr.Row(elem_id="cp-top-header-row"):
            with gr.Column(scale=8):
                gr.HTML(
                    """
                    <div class="cp-hero-banner">
                      <div class="cp-hero-top-flex">
                        <div>
                          <h2>🔬 CHROMAPATCH v3.3 — Studio Phân tích & Dự đoán pH Băng gạc Anthocyanin</h2>
                          <div class="cp-hero-sub">Căn ROI & gọt sạch viền ngoại cảnh • Hiệu chuẩn 3 mốc chuẩn • Trợ lý Chibi Lab Bot</div>
                        </div>
                        <div class="cp-mode-switcher" role="group" aria-label="Chọn giao diện thiết bị">
                          <button type="button" class="cp-mode-btn active" data-cp-mode="pc" onclick="window.__cpSetDeviceMode && window.__cpSetDeviceMode('pc')">🖥️ Chế độ PC</button>
                          <button type="button" class="cp-mode-btn" data-cp-mode="mobile" onclick="window.__cpSetDeviceMode && window.__cpSetDeviceMode('mobile')">📱 Chế độ Điện thoại</button>
                        </div>
                      </div>
                    </div>
                    """
                )
                kpi_box = gr.HTML(_kpi_html())
            with gr.Column(scale=4):
                fg_in = gr.Radio(["G0", "G1", "G2", "G2+Ca"], value="G2+Ca", label="Nhóm công thức hoạt động", elem_id="cp-fg-selector")

        with gr.Tabs():
            with gr.Tab("1. Studio Phân tích Ảnh & Đo màu"):
                with gr.Row(elem_id="cp-tab1-main-row"):
                    with gr.Column(scale=5, elem_id="cp-tab1-left-col"):
                        img_in = gr.Image(type="filepath", label="Tải ảnh miếng gạc (hoặc dán ảnh)", elem_id="cp-mob-img-in")
                        _cp_scan_mode = gr.Radio(
                            choices=['🔹 Quét gạc đơn', '🧩 Quét nhiều gạc'],
                            value='🧩 Quét nhiều gạc',
                            label='Chế độ quét ảnh miếng gạc',
                            interactive=True,
                        )
                        _cp_chrome_cmd = gr.Textbox(value='', elem_id='cp_chrome_cmd_box', container=False, label='')
                        _cp_chrome_fire = gr.Button('exec', elem_id='cp_chrome_fire_btn')
                        _cp_mp_state = gr.State({'rois': [{'index': 1, 'cx': 50.0, 'cy': 50.0, 'w': 28.0, 'h': 28.0, 'angle': 0.0, 'hex_color': '#10b981', 'rgb_color': [16, 185, 129], 'color_name': 'Xanh lá'}], 'active': 0, 'full_roi': False, 'full_patch': False})
                        qa_banner = gr.Markdown("Chưa tải ảnh.", elem_id="cp-mob-qa")
                        with gr.Row(elem_id="cp-mob-code-row"):
                            sample_code_in = gr.Textbox(
                                value=_next_sequential_sample_code(db, "TN-01", keep_if_unused=True),
                                label="Mã mẫu (Tự tăng theo thứ tự)",
                                scale=7,
                            )
                            btn_next_code = gr.Button("🔢 Mã tiếp theo", scale=3)
                        with gr.Row(elem_id="cp-mob-meta-1"):
                            assay_in = gr.Radio(["PH_RESPONSE", "KINETIC_SERIES"], value="PH_RESPONSE", label="Loại thí nghiệm")
                            sub_in = gr.Radio(["DROPWISE_GAUZE", "HYDROGEL_PATCH"], value="DROPWISE_GAUZE", label="Nền mẫu")
                        with gr.Row(elem_id="cp-mob-meta-2"):
                            t_min_in = gr.Number(value=5.0, label="Thời điểm (phút)")
                            is_base_in = gr.Checkbox(value=False, label="Là mẫu gốc t = 0")
                        with gr.Row(elem_id="cp-mob-meta-3"):
                            nom_ph_in = gr.Number(value=None, label="pH danh định")
                            meas_ph_in = gr.Number(value=None, label="pH đo máy")
                        with gr.Accordion("Tùy chỉnh ROI (Xoay, Thu phóng) & Gọt lõi gạc", open=True, elem_id="cp-roi-sliders-accordion"):
                            # btn_auto_roi đã được di chuyển lên phía trên
                            pts_in = gr.Radio(["5 điểm (Tâm + 4 góc)", "1 điểm tâm"], value="5 điểm (Tâm + 4 góc)", label="Điểm lấy mẫu")
                            with gr.Row():
                                roi_cx_in = gr.Slider(5, 95, value=50, step=0.5, label="Tâm X (%)", elem_id="cp-roi-cx")
                                roi_cy_in = gr.Slider(5, 95, value=50, step=0.5, label="Tâm Y (%)", elem_id="cp-roi-cy")
                            with gr.Row():
                                roi_w_in = gr.Slider(5, 90, value=16, step=0.5, label="Rộng ROI (%)", elem_id="cp-roi-w")
                                roi_h_in = gr.Slider(5, 90, value=16, step=0.5, label="Cao ROI (%)", elem_id="cp-roi-h")
                            roi_ang_in = gr.Slider(-90, 90, value=0, step=0.5, label="Góc xoay ROI (độ)", elem_id="cp-roi-ang")
                            gr.Markdown("**✂️ Gọt tinh chỉnh ảnh miếng gạc đã xoay thẳng (loại bỏ ngón tay / ngoại cảnh):**")
                            with gr.Row():
                                trim_x1_in = gr.Slider(0, 80, value=0.0, step=1.0, label="Gọt trái (%)", elem_id="cp-trim-x1")
                                trim_x2_in = gr.Slider(20, 100, value=100.0, step=1.0, label="Cắt phải (%)", elem_id="cp-trim-x2")
                            with gr.Row():
                                trim_y1_in = gr.Slider(0, 80, value=0.0, step=1.0, label="Gọt trên (%)", elem_id="cp-trim-y1")
                                trim_y2_in = gr.Slider(20, 100, value=100.0, step=1.0, label="Cắt dưới (%)", elem_id="cp-trim-y2")
                            btn_reset_trim = gr.Button("↺ Đặt lại khung cắt sạch gạc (0–100%)", size="sm")
                            use_wb_in = gr.Checkbox(value=False, label="Cân bằng trắng nền chuẩn")
                            with gr.Row():
                                wx1_in = gr.Slider(0, 90, value=20, step=1, label="WX1 (%)")
                                wy1_in = gr.Slider(0, 90, value=18, step=1, label="WY1 (%)")
                                wx2_in = gr.Slider(10, 100, value=34, step=1, label="WX2 (%)")
                                wy2_in = gr.Slider(10, 100, value=28, step=1, label="WY2 (%)")
                        with gr.Row(elem_id="cp-mob-method-row"):
                            method_in = gr.Dropdown(["AUTO", "RuleEngine", "MLClassifier"], value="AUTO", label="Phương pháp")
                            model_dd = gr.Dropdown(choices=[], value=None, label="Mô hình AI")
                        with gr.Column(elem_id="cp-mob-batch-box"):
                            batch_files_in = gr.File(file_count="multiple", label="Đo hàng loạt nhiều ảnh (TN2)")
                            batch_auto_roi_in = gr.Checkbox(value=True, label="Tự động căn khung ROI riêng cho từng ảnh trong lô")
                            btn_run_batch = gr.Button("📦 Đo hàng loạt nhiều ảnh")

                    with gr.Column(scale=7, elem_id="cp-tab1-right-col"):
                        with gr.Row(elem_id="cp-mob-action-row"):
                            btn_run_single = gr.Button("🔬 Đo & Chẩn đoán mẫu", variant="primary", scale=6)
                            btn_reload_roi = gr.Button("🔄 Load lại ảnh ROI & Gọt", variant="secondary", scale=4)
                        roi_mode_in = gr.Radio(
                            ["1. Giữa hộp căn chỉnh (CENTER_BOX)", "2. Điểm phản ứng cao nhất (MAX_REACTION)"],
                            value="1. Giữa hộp căn chỉnh (CENTER_BOX)",
                            label="🎯 Chế độ đo màu ROI",
                            elem_id="cp-mob-roi-mode",
                        )
                        btn_auto_roi = gr.Button("✨ Tự căn khung ROI ôm sát miếng gạc", variant="primary")
                        cp_lighting_radio = gr.Radio(
                            choices=[
                                ('☀️ Môi trường ánh sáng bình thường', 'NORMAL_LIGHT'),
                                ('💡 Môi trường ánh sáng lý tưởng', 'IDEAL_LIGHT'),
                            ],
                            value='NORMAL_LIGHT',
                            label='Chế độ ánh sáng môi trường (Áp dụng ngay khi chẩn đoán)',
                            elem_id='cp-mob-lighting',
                        )
                        cp_lighting_radio.change(fn=lambda m: _CP_ACTIVE_LIGHTING.__setitem__(0, m), inputs=[cp_lighting_radio], outputs=[])
                        _cp_roi_chrome_bar = gr.HTML(value=_cp_chrome_tabs([{'index': 1, 'hex_color': '#10b981', 'color_name': 'Xanh lá'}], 0, False, bar_ns='r', tab_prefix='ROI', toggle_cmd='TOG_R', off_label='Chỉ hiện tab này', on_label='Full ROI'))
                        roi_preview = gr.Image(
                            label="Bàn soi ROI Trực tiếp (Chỉnh thanh trượt Tâm X/Y, Rộng/Cao, Góc xoay để ôm sát miếng gạc)",
                            type="pil",
                            height=330,
                            elem_id="cp-live-roi-img",
                        )
                        with gr.Row(elem_id="cp-mob-swatch-spec-row"):
                            with gr.Column(scale=5):
                                _cp_swatch_chrome_bar = gr.HTML(value=_cp_chrome_tabs([{'index': 1, 'hex_color': '#10b981', 'color_name': 'Xanh lá'}], 0, False, bar_ns='s', tab_prefix='Miếng', toggle_cmd='TOG_S', off_label='Chỉ hiện tab này', on_label='Tất cả miếng'))
                                cropped_swatch_img = gr.Image(
                                    label="Miếng gạc đã xoay thẳng & gọt ngoại cảnh",
                                    type="pil",
                                    height=175,
                                    elem_id="cp-cropped-swatch-img",
                                )
                                _cp_mp_summary_md = gr.HTML('', visible=False, elem_id='cp_mp_cards_wide')
                                with gr.Group(visible=False, elem_id='cp_post_spec_wide') as _cp_post_spec_box:
                                    _cp_spec_patch_radio = gr.Dropdown(choices=[('Miếng #1 • TN-01', 'TN-01')], value='TN-01', allow_custom_value=True, label='Chọn miếng gạc để đối chiếu & hiệu chuẩn pH trên thanh quang phổ', visible=False, interactive=True)
                                    _cp_post_spec_html = gr.HTML('')
                                    with gr.Row():
                                        _cp_post_spec_slider = gr.Slider(minimum=0.0, maximum=14.0, step=0.02, value=7.0, label='🎚️ Kéo chỉnh pH chuẩn thực tế (Vạch mờ trên thanh là KQ AI đo)', scale=7)
                                        _cp_btn_save_spec = gr.Button('💾 Lưu pH chuẩn cho mẫu này', variant='primary', scale=3)
                                    _cp_post_spec_msg = gr.Markdown('')
                                _cp_mp_records_state = gr.State([])
                            with gr.Column(scale=7):
                                spectrum_html = gr.HTML("<div style='padding:12px;border:1px dashed #94a3b8;border-radius:10px;background:#fff;color:#475569;'>Thanh quang phổ pH & đối chiếu màu sẽ hiển thị sau khi đo.</div>")
                        result_card = gr.Markdown("Chưa có kết quả đo.", elem_id="cp-mob-result-card")
                        last_run_id = gr.Textbox(label="Mã lần chạy (Run ID)", interactive=False, elem_id="cp-mob-run-id")
                        btn_instant_ai_learn = gr.Button('🎓 Kết quả đúng — Lưu nhanh cho AI học (Không cần chỉnh pH)', variant='primary', elem_id='cp-mob-instant-learn')
                        instant_ai_learn_status = gr.HTML('')
                        with gr.Row(elem_id="cp-mob-quick-ph"):
                            quick_ph_in = gr.Slider(0.0, 14.0, value=7.0, step=0.05, label="pH chuẩn chuyên gia (0 – 14)", visible=False)
                            btn_quick_ph = gr.Button("✅ Xác nhận & Dạy AI")
                        quick_ph_msg = gr.Markdown("", elem_id="cp-mob-quick-msg")
                        batch_tbl = gr.Dataframe(label="Kết quả đo hàng loạt", elem_id="cp-mob-batch-tbl")

            with gr.Tab("2. Xem lại Kết quả Đã lưu & Dữ liệu"):
                with gr.Accordion("🔍 Xem lại Chi tiết Kết quả Chẩn đoán Đã lưu (Mới nhất lên đầu)", open=True):
                    with gr.Row(elem_id="cp-tab2-nav-row"):
                        search_scope_radio = gr.Radio(
                            choices=["📸 Mẫu thực nghiệm (Có ảnh)", "🤖 Dữ liệu ảo AI (Không ảnh)", "📋 Tất cả"],
                            value="📸 Mẫu thực nghiệm (Có ảnh)",
                            label="Nguồn dữ liệu",
                            scale=4,
                        )
                        sample_search_box = gr.Textbox(
                            label="🔍 Tìm mẫu đã lưu (Gõ mã mẫu, VD: tn-16)",
                            placeholder="Gõ ký tự bất kỳ để lọc mẫu...",
                            scale=5,
                        )
                        saved_event_dd = gr.Dropdown(visible=False, 
                            choices=init_saved_choices,
                            value=init_saved_val,
                            label="Chọn bản ghi chẩn đoán đã lưu (Sắp xếp mới nhất → cũ nhất)",
                            allow_custom_value=False,
                            scale=6,
                         filterable=False, interactive=True,)
                        btn_prev_saved = gr.Button("⬅️ Mẫu trước", scale=1)
                        btn_next_saved = gr.Button("➡️ Mẫu sau", scale=1)
                        btn_refresh_saved = gr.Button("🔄 Làm mới", scale=1)
                        btn_delete_saved = gr.Button("🗑️ Xóa bản ghi", scale=2)
                    search_results_radio = gr.Radio(
                        choices=[],
                        value=None,
                        label="Kết quả khớp (Bấm chọn mẫu cần xem)",
                        visible=False,
                    )
                    active_sample_banner = gr.HTML(
                        value="<div style='padding:8px 14px;border-radius:8px;background:#f1f5f9;border-left:4px solid #64748b;font-size:13px;color:#334155;'>ℹ️ Chưa chọn mẫu cụ thể — đang hiển thị bản ghi mặc định.</div>"
                    )

                    with gr.Row(elem_id="cp-tab2-imgs-row"):
                        saved_orig_img = gr.Image(label="Ảnh gốc & khung ROI", type="pil", height=210, scale=4)
                        saved_crop_img = gr.Image(label="Miếng gạc cắt gọn", type="pil", height=210, scale=3)
                        with gr.Column(scale=5):
                            saved_spectrum_html = gr.HTML("<div style='padding:12px;color:#64748b;'>Chọn mẫu ở trên để xem thanh quang phổ pH.</div>")
                            saved_detail_md = gr.Markdown("Chưa chọn mẫu.")

                with gr.Row():
                    with gr.Column(scale=7):
                        with gr.Row():
                            f_grp_in = gr.Dropdown(["ALL", "G0", "G1", "G2", "G2+Ca"], value="ALL", label="Lọc công thức", scale=2)
                            f_cls_in = gr.Dropdown(["ALL", "ACIDIC", "NEAR_NEUTRAL", "ALKALINE"], value="ALL", label="Lọc phân lớp", scale=2)
                            f_src_in = gr.Dropdown([("Tất cả", "ALL"), ("Chỉ mẫu thật/chuẩn", "REAL_ONLY"), ("Mẫu chuẩn độ ảo", "VIRTUAL_ONLY")], value="ALL", label="Lọc nguồn", scale=3)
                            btn_audit_fix_db = gr.Button("🛠️ Kiểm tra, Sửa lỗi & Sắp xếp Dữ liệu", variant="primary", scale=4)
                        db_audit_report = gr.Markdown("")
                        _cp_db_view_mode = gr.Radio(
                            choices=['🧪 Mẫu thực nghiệm', '🤖 Mẫu huấn luyện thuật toán'],
                            value='🧪 Mẫu thực nghiệm',
                            label='Chọn phần dữ liệu CSDL muốn xem (tự động ẩn phần còn lại)',
                            interactive=True,
                        )
                        with gr.Group(visible=True) as _cp_grp_exp:
                            patches_tbl = gr.Dataframe(
                                label='🧪 Bảng mẫu thực nghiệm (TN) — Tích ô bên trái để chọn xóa',
                                headers=['Chọn xóa', 'sample_code', 'formula_group', 'predicted_class', 'confidence', 'nominal_ph', 'measured_ph', 'estimated_ph'],
                                datatype=['bool', 'str', 'str', 'str', 'str', 'str', 'str', 'str'],
                                interactive=True,
                            )
                            with gr.Row():
                                _cp_btn_chk_all_exp = gr.Button('☑️ Chọn tất cả', size='sm', scale=2)
                                _cp_btn_unchk_exp = gr.Button('⬜ Bỏ chọn', size='sm', scale=2)
                                _cp_btn_del_exp = gr.Button('🗑️ Xóa các kết quả thực nghiệm đã tích chọn', variant='stop', scale=6)
                            _cp_del_exp_msg = gr.Markdown('')
                        with gr.Group(visible=False) as _cp_grp_train:
                            patches_tbl_train = gr.Dataframe(
                                label='🤖 Bảng mẫu huấn luyện thuật toán (VIRT) — Tích ô bên trái để chọn xóa',
                                headers=['Chọn xóa', 'sample_code', 'formula_group', 'predicted_class', 'confidence', 'nominal_ph', 'measured_ph', 'estimated_ph'],
                                datatype=['bool', 'str', 'str', 'str', 'str', 'str', 'str', 'str'],
                                interactive=True,
                            )
                            with gr.Row():
                                _cp_btn_chk_all_tr = gr.Button('☑️ Chọn tất cả', size='sm', scale=2)
                                _cp_btn_unchk_tr = gr.Button('⬜ Bỏ chọn', size='sm', scale=2)
                                _cp_btn_del_train = gr.Button('🗑️ Xóa các mẫu huấn luyện đã tích chọn', variant='stop', scale=6)
                            _cp_del_train_msg = gr.Markdown('')
                        with gr.Row():
                            btn_export_xlsx = gr.Button("📥 Xuất bảng số liệu Excel / CSV")
                            xlsx_file_out = gr.File(label="Tệp số liệu xuất ra")
                    with gr.Column(scale=5):
                        gr.Markdown("#### 🎯 Hiệu chuẩn 3 Mốc Gốc (.zip hoặc 3 ảnh)", visible=False)
                        ref_files_in = gr.File(
                            file_count="multiple",
                            label="Thả file .zip chứa 3 ảnh gốc (t₀ xanh chàm, HCl 0.1M đỏ, NaOH 0.1M xanh lục) hoặc 3 ảnh lẻ",
                        )
                        btn_calib_refs = gr.Button("🧬 Hiệu chuẩn 3 ảnh gốc + Sinh 45 mẫu chuẩn độ + Bật AI", variant="primary", visible=False)
                        gr.Markdown("---")
                        include_code_in = gr.Checkbox(value=True, label="Gói kèm toàn bộ mã nguồn trang web vào .zip")
                        with gr.Row():
                            btn_zip = gr.Button("🗜️ Nén .zip sao lưu")
                            btn_drive_sync = gr.Button("☁️ Đồng bộ Google Drive")
                        zip_file_out = gr.File(label="Tải file .zip sao lưu")
                        util_msg = gr.Markdown("")
                        gr.Markdown("---")
                        gr.Markdown("#### 🧹 Đặt lại Dữ liệu & Huấn luyện AI từ đầu")
                        chk_confirm_reset_db = gr.Checkbox(value=False, label="Xác nhận xóa mẫu thí nghiệm/ảo (giữ mẫu gốc & mốc chuẩn)")
                        btn_reset_keep_base = gr.Button("🗑️ Xóa dữ liệu, giữ mỗi mẫu gốc & cho AI học lại từ đầu", variant="stop")
                        reset_status_md = gr.Markdown("")

            with gr.Tab("3. Phòng Lab AI & Không gian Màu"):
                with gr.Row():
                    algo_in = gr.Dropdown(["RandomForestClassifier", "GradientBoostingClassifier", "DecisionTreeClassifier"], value="RandomForestClassifier", label="Thuật toán")
                    t_size_in = gr.Slider(0.1, 0.4, value=0.25, step=0.05, label="Tỷ lệ tập kiểm thử")
                    btn_train = gr.Button("🚀 Huấn luyện & Kích hoạt AI", variant="primary")
                models_tbl = gr.Dataframe(label="Danh sách mô hình AI")
                with gr.Row():
                    traj_plot = gr.Plot(value=build_cielab_trajectory_plot(db), label="Quỹ đạo màu CIELAB (a*, b*)")
                    cm_plot = gr.Plot(label="Confusion Matrix")
                    fi_plot = gr.Plot(label="Feature Importance")

            with gr.Tab("4. Xuất Báo cáo Khoa học"):
                btn_rep = gr.Button("📄 Tạo dự thảo báo cáo", variant="primary")
                rep_md = gr.Markdown("")

            # Tab 5: Học máy & Hiệu chuẩn Thực nghiệm + Bộ nhớ màu ΔE00
            build_ml_calibration_tab(db, storage)

        drawer_open_state = gr.State(False)
        reply_to_state = gr.State(None)
        btn_fab = gr.Button("", elem_id="cp-chat-fab")

        with gr.Column(visible=False, elem_id="cp-chat-drawer") as chat_drawer:
            gr.HTML(
                """
                <div id="cp-chat-header-bar" title="Kéo thanh này để di chuyển • Kéo góc ↖ hoặc cạnh trái/trên để đổi cỡ">
                  <div style="display:flex;align-items:center;gap:6px;">
                    <span style="font-size:18px;">🤖</span>
                    <b style="font-size:13.5px;color:#0f172a;">Chibi Lab Bot</b>
                    <span style="font-size:10.5px;background:#ccfbf1;color:#0f766e;padding:1px 6px;border-radius:999px;font-weight:700;">Groq Fast</span>
                  </div>
                  <div style="display:flex;gap:4px;">
                    <span class="cp-size-pill" data-cp-size="s" title="Cỡ nhỏ">Nhỏ</span>
                    <span class="cp-size-pill" data-cp-size="m" title="Cỡ vừa">Vừa</span>
                    <span class="cp-size-pill" data-cp-size="l" title="Cỡ lớn">Lớn</span>
                  </div>
                </div>
                """
            )
            with gr.Column(elem_id="cp-chat-body-scroll"):
                with gr.Accordion("⚙️ Cài đặt Groq API & Chế độ Tiết kiệm Token", open=False):
                    groq_key_in = gr.Textbox(value=init_secrets.get("groq_api_key", ""), type="password", label="Groq API Key (Lưu vĩnh viễn)")
                    with gr.Row():
                        groq_model_in = gr.Dropdown(
                            [
                                ("Llama-3.1-8B-Instant (Siêu nhanh & Ít tốn token)", "llama-3.1-8b-instant"),
                                ("Llama-3.3-70B-Versatile (Phân tích chuyên sâu)", "llama-3.3-70b-versatile"),
                            ],
                            value=init_secrets.get("groq_model", "llama-3.1-8b-instant"),
                            label="Model AI",
                        )
                        fast_token_in = gr.Checkbox(value=bool(init_secrets.get("fast_low_token", True)), label="Nén ngữ cảnh tiết kiệm token")
                    btn_save_groq = gr.Button("💾 Lưu cấu hình Groq", size="sm")
                    groq_cfg_msg = gr.Markdown("")

                chat_bot = gr.Chatbot(**chatbot_kwargs)
                with gr.Row(visible=False, elem_id="cp-reply-row") as reply_bar_row:
                    reply_banner = gr.HTML("", elem_id="cp-reply-html")
                    btn_cancel_reply = gr.Button("✕", size="sm", elem_id="cp-reply-cancel")
                with gr.Row():
                    qp1 = gr.Button("Đánh giá mẫu vừa đo", size="sm")
                    qp2 = gr.Button("So sánh G2 vs G2+Ca", size="sm")
                    qp3 = gr.Button("Kiểm tra độ lệch TN2", size="sm")
                chat_in = gr.Textbox(placeholder="Nhập câu hỏi về kết quả đo, pH, ΔE*₀₀...", label="Tin nhắn")
                btn_send = gr.Button("Gửi", variant="primary")

        roi_sliders = [roi_cx_in, roi_cy_in, roi_w_in, roi_h_in, roi_ang_in]
        trim_controls = [trim_x1_in, trim_y1_in, trim_x2_in, trim_y2_in]
        wb_controls = [pts_in, use_wb_in, wx1_in, wy1_in, wx2_in, wy2_in]

        def _step_saved_choice(cur_eid, step_delta):
            choices = db.list_saved_diagnostic_choices()
            if not choices:
                return None
            ids = [c[1] for c in choices]
            if cur_eid not in ids:
                return ids[0]
            idx = ids.index(cur_eid)
            new_idx = max(0, min(len(ids) - 1, idx + int(step_delta)))
            return ids[new_idx]

        def _audit_fix_and_sort_ui():
            try:
                stats = db.audit_fix_and_sort_database()
                try:
                    n_tr, mae = retrain_incremental_ph_model(db, cal_path=None)
                    ai_note = f"Đã cập nhật lại trên **{n_tr} mẫu sạch** (MAE = `{mae}` pH)."
                except Exception as ai_ex:
                    ai_note = f"Giữ nguyên bộ trọng số hiện tại ({ai_ex})."
                choices = db.list_saved_diagnostic_choices()
                top_val = choices[0][1] if choices else None
                o_img, c_img, s_html, d_md = _inspect_saved_event(top_val)
                next_sc = _next_sequential_sample_code(db, "TN-01", keep_if_unused=True)
                report = (
                    f"✅ **Đã kiểm tra, sửa lỗi & sắp xếp lại CSDL thành công!**\n"
                    f"- **Tổng mẫu hợp lệ:** `{stats['total_valid']}` | **Đã dọn bản ghi lỗi/mồ côi:** `{stats['removed_broken']}` | "
                    f"**Mã mẫu trùng đã đánh số lại thứ tự:** `{stats['renamed_codes']}` | **Bản ghi đồng bộ LAB/pH:** `{stats['synced_rows']}`\n"
                    f"- **Mô hình AI Ridge:** {ai_note} Mã mẫu tiếp theo sẵn sàng: `{next_sc}`."
                )
                return (
                    pd.DataFrame(db.list_patches()),
                    gr.update(choices=choices, value=top_val),
                    o_img,
                    c_img,
                    s_html,
                    d_md,
                    _kpi_html(),
                    next_sc,
                    report,
                )
            except Exception as exc:
                choices = db.list_saved_diagnostic_choices()
                top_val = choices[0][1] if choices else None
                return (
                    pd.DataFrame(db.list_patches()),
                    gr.update(choices=choices, value=top_val),
                    None,
                    None,
                    "<div style='padding:12px;color:#e11d48;'>Không thể tải ảnh xem trước.</div>",
                    "",
                    _kpi_html(),
                    "TN-01",
                    f"⚠️ **Lỗi khi kiểm tra CSDL:** `{type(exc).__name__}: {exc}`",
                )

        btn_next_code.click(
            lambda cur: _next_sequential_sample_code(db, cur, keep_if_unused=False),
            inputs=[sample_code_in],
            outputs=[sample_code_in],
        )

        img_in.change(
            _on_image_upload,
            [img_in] + wb_controls + [roi_mode_in, sample_code_in],
            roi_sliders + trim_controls + [roi_preview, cropped_swatch_img, qa_banner, sample_code_in],
        )
        btn_auto_roi.click(
            _on_image_upload,
            [img_in] + wb_controls + [roi_mode_in, sample_code_in],
            roi_sliders + trim_controls + [roi_preview, cropped_swatch_img, qa_banner, sample_code_in],
        )
        btn_reload_roi.click(
            _update_preview,
            [img_in] + roi_sliders + trim_controls + wb_controls + [roi_mode_in],
            [roi_preview, cropped_swatch_img],
        )
        roi_mode_in.change(
            _update_preview,
            [img_in] + roi_sliders + trim_controls + wb_controls + [roi_mode_in],
            [roi_preview, cropped_swatch_img],
        )
        btn_reset_trim.click(lambda: (0.0, 0.0, 100.0, 100.0), outputs=trim_controls)

        for comp in wb_controls:
            comp.change(
                _update_preview,
                [img_in] + roi_sliders + trim_controls + wb_controls + [roi_mode_in],
                [roi_preview, cropped_swatch_img],
            )

        btn_run_single.click(_cp_make_smart_diag((_cp_wrap_split_output((_analyze_single), 6, is_single=False)), list([img_in, sample_code_in, fg_in, assay_in, sub_in, t_min_in, is_base_in, nom_ph_in, meas_ph_in]
            + roi_sliders
            + trim_controls
            + wb_controls
            + [method_in, model_dd, roi_mode_in]), 10, locals().get('db', None)), inputs=list([img_in, sample_code_in, fg_in, assay_in, sub_in, t_min_in, is_base_in, nom_ph_in, meas_ph_in]
            + roi_sliders
            + trim_controls
            + wb_controls
            + [method_in, model_dd, roi_mode_in]) + [_cp_scan_mode, _cp_mp_state], outputs=list([roi_preview, cropped_swatch_img, spectrum_html, result_card, last_run_id, kpi_box, patches_tbl, patches_tbl_train, saved_event_dd, sample_code_in]) + [_cp_mp_summary_md, _cp_post_spec_box, _cp_spec_patch_radio, _cp_post_spec_html, _cp_post_spec_slider, _cp_post_spec_msg, _cp_mp_records_state])
        btn_quick_ph.click(_cp_wrap_split_output((_quick_save_measured_ph), 1, is_single=False), [sample_code_in, quick_ph_in], [quick_ph_msg, patches_tbl, patches_tbl_train, kpi_box, saved_event_dd])
        btn_run_batch.click(
            _cp_wrap_split_output((_analyze_batch), 2, is_single=False),
            [batch_files_in, fg_in, batch_auto_roi_in] + roi_sliders + wb_controls + [method_in, model_dd],
            [batch_tbl, kpi_box, patches_tbl, patches_tbl_train, saved_event_dd],
        )
        btn_calib_refs.click(_cp_wrap_split_output((_run_ref_calibration), 1, is_single=False), [ref_files_in, fg_in], [util_msg, patches_tbl, patches_tbl_train, kpi_box, models_tbl, model_dd, saved_event_dd])

        saved_event_dd.change(_inspect_saved_event, [saved_event_dd], [saved_orig_img, saved_crop_img, saved_spectrum_html, saved_detail_md])

        def _make_sample_banner(evt_id):
            if not evt_id:
                return '<div style="padding:8px 14px;border-radius:8px;background:#f1f5f9;border-left:4px solid #64748b;font-size:13px;">ℹ️ Chưa chọn mẫu.</div>'
            try:
                _db_file = getattr(db, 'db_path', getattr(db, 'path', '/content/CHROMAPATCH/data/chromapatch.db'))
                with sqlite3.connect(str(_db_file)) as _conn:
                    r = _conn.execute(
                        '''SELECT p.sample_code, p.formula_group, r.estimated_ph, CASE WHEN ((TRIM(COALESCE(e.image_path, '')) != '') OR (TRIM(COALESCE(e.roi_preview_path, '')) != '') OR (TRIM(COALESCE(e.cropped_image_path, '')) != '')) THEN 1 ELSE 0 END
                           FROM observation_events e LEFT JOIN patches p ON e.patch_id = p.patch_id LEFT JOIN analysis_runs r ON r.run_id = (SELECT run_id FROM analysis_runs WHERE event_id = e.event_id ORDER BY created_at DESC LIMIT 1)
                           WHERE e.event_id = ?''',
                        (evt_id,)
                    ).fetchone()
                if r:
                    is_real = (r[3] == 1)
                    badge = '📸 ẢNH THỰC NGHIỆM TẢI LÊN' if is_real else '🤖 DỮ LIỆU ẢO AI TẠO (KHÔNG CÓ ẢNH)'
                    bg = '#ecfdf5' if is_real else '#fffbeb'
                    bd = '#0d9488' if is_real else '#d97706'
                    tc = '#065f46' if is_real else '#92400e'
                    return (
                        f'<div style="padding:10px 14px;border-radius:8px;background:{bg};border-left:5px solid {bd};color:{tc};font-size:14px;display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;">'
                        f'<span>✅ <b>Đang xem mẫu: {r[0]}</b> (Nhóm: {r[1]} • pH = {float(r[2] or 0):.2f})</span>'
                        f'<span style="font-size:12px;font-weight:700;padding:3px 10px;border-radius:999px;background:rgba(255,255,255,0.85);">{badge} • ID: {evt_id}</span>'
                        f'</div>'
                    )
            except Exception as _e:
                pass
            return f'<div style="padding:8px 14px;border-radius:8px;background:#f1f5f9;font-size:13px;">Đang xem bản ghi: <b>{evt_id}</b></div>'

        def _live_filter_samples(keyword, scope):
            q = (keyword or '').strip()
            if scope == '📸 Mẫu thực nghiệm (Có ảnh)':
                scope_sql = '''((TRIM(COALESCE(e.image_path, '')) != '') OR (TRIM(COALESCE(e.roi_preview_path, '')) != '') OR (TRIM(COALESCE(e.cropped_image_path, '')) != ''))'''
            elif scope == '🤖 Dữ liệu ảo AI (Không ảnh)':
                scope_sql = '''NOT ((TRIM(COALESCE(e.image_path, '')) != '') OR (TRIM(COALESCE(e.roi_preview_path, '')) != '') OR (TRIM(COALESCE(e.cropped_image_path, '')) != ''))'''
            else:
                scope_sql = '1=1'
            if not q and scope == '📋 Tất cả':
                return gr.update(choices=[], value=None, visible=False)
            try:
                _db_file = getattr(db, 'db_path', getattr(db, 'path', '/content/CHROMAPATCH/data/chromapatch.db'))
                with sqlite3.connect(str(_db_file)) as _conn:
                    if q:
                        rows = _conn.execute(
                            f'''SELECT e.event_id, p.sample_code, p.formula_group, r.estimated_ph, r.predicted_class, e.created_at,
                                       CASE WHEN ((TRIM(COALESCE(e.image_path, '')) != '') OR (TRIM(COALESCE(e.roi_preview_path, '')) != '') OR (TRIM(COALESCE(e.cropped_image_path, '')) != '')) THEN '📸' ELSE '🤖' END as tag
                                FROM observation_events e LEFT JOIN patches p ON e.patch_id = p.patch_id LEFT JOIN analysis_runs r ON r.run_id = (SELECT run_id FROM analysis_runs WHERE event_id = e.event_id ORDER BY created_at DESC LIMIT 1)
                                WHERE ({scope_sql}) AND (UPPER(COALESCE(p.sample_code, '')) LIKE UPPER(?) OR UPPER(COALESCE(p.formula_group, '')) LIKE UPPER(?))
                                ORDER BY e.created_at DESC LIMIT 10''',
                            (f'%{q}%', f'%{q}%')
                        ).fetchall()
                    else:
                        rows = _conn.execute(
                            f'''SELECT e.event_id, p.sample_code, p.formula_group, r.estimated_ph, r.predicted_class, e.created_at,
                                       CASE WHEN ((TRIM(COALESCE(e.image_path, '')) != '') OR (TRIM(COALESCE(e.roi_preview_path, '')) != '') OR (TRIM(COALESCE(e.cropped_image_path, '')) != '')) THEN '📸' ELSE '🤖' END as tag
                                FROM observation_events e LEFT JOIN patches p ON e.patch_id = p.patch_id LEFT JOIN analysis_runs r ON r.run_id = (SELECT run_id FROM analysis_runs WHERE event_id = e.event_id ORDER BY created_at DESC LIMIT 1)
                                WHERE ({scope_sql})
                                ORDER BY e.created_at DESC LIMIT 10'''
                        ).fetchall()
            except Exception as _err:
                return gr.update(choices=[(f'⚠️ Lỗi CSDL: {_err}', '')], value=None, visible=True)
            if not rows:
                return gr.update(choices=[(f'⚠️ Không có mẫu nào trong nhóm "{scope}" khớp với "{q}"', '')], value=None, visible=True)
            choices = [
                (f'{r[6]} {r[1]} [{r[2]}] • pH = {float(r[3] or 0):.2f} ({r[4]}) • {str(r[5])[:16].replace("T", " ")}', r[0])
                for r in rows
            ]
            return gr.update(choices=choices, value=None, visible=True)

        def _pick_searched_sample(evt_id, cur_dd_val, cur_kw, cur_scope):
            target_id = evt_id if evt_id else cur_dd_val
            if not target_id:
                n_out = len([saved_orig_img, saved_crop_img, saved_spectrum_html, saved_detail_md])
                return (*([gr.update()] * n_out), gr.update(), gr.update(), gr.update())
            _db_file = getattr(db, 'db_path', getattr(db, 'path', '/content/CHROMAPATCH/data/chromapatch.db'))
            with sqlite3.connect(str(_db_file)) as _conn:
                exists = _conn.execute('SELECT 1 FROM observation_events WHERE event_id = ?', (target_id,)).fetchone()
            if not exists:
                refreshed_radio = _live_filter_samples(cur_kw, cur_scope)
                warn_banner = '<div style="padding:10px 14px;border-radius:8px;background:#fef2f2;border-left:5px solid #dc2626;color:#991b1b;font-size:13px;">⚠️ Bản ghi này vừa được xóa khỏi CSDL. Danh sách tìm kiếm đã được làm mới!</div>'
                return (None, None, '', '⚠️ *Bản ghi không còn tồn tại trong CSDL.*', gr.update(), warn_banner, refreshed_radio)
            res = _inspect_saved_event(target_id)
            banner = _make_sample_banner(target_id)
            if isinstance(res, tuple):
                return (*res, gr.update(value=target_id), banner, gr.update())
            return res

        try:
            sample_search_box.input(_live_filter_samples, inputs=[sample_search_box, search_scope_radio], outputs=[search_results_radio], show_progress='hidden', trigger_mode='always_last')
        except TypeError:
            sample_search_box.input(_live_filter_samples, inputs=[sample_search_box, search_scope_radio], outputs=[search_results_radio], show_progress='hidden')
        search_scope_radio.change(_live_filter_samples, inputs=[sample_search_box, search_scope_radio], outputs=[search_results_radio], show_progress='hidden')
        search_results_radio.change(_pick_searched_sample, inputs=[search_results_radio, saved_event_dd, sample_search_box, search_scope_radio], outputs=[saved_orig_img, saved_crop_img, saved_spectrum_html, saved_detail_md, saved_event_dd, active_sample_banner, search_results_radio])
        saved_event_dd.change(_make_sample_banner, inputs=[saved_event_dd], outputs=[active_sample_banner], show_progress='hidden')



        btn_prev_saved.click(lambda cur: _step_saved_choice(cur, -1), inputs=[saved_event_dd], outputs=[saved_event_dd])
        btn_next_saved.click(lambda cur: _step_saved_choice(cur, 1), inputs=[saved_event_dd], outputs=[saved_event_dd])
        btn_refresh_saved.click(lambda: _saved_dd_update(), outputs=[saved_event_dd])
        btn_refresh_saved.click(_live_filter_samples, inputs=[sample_search_box, search_scope_radio], outputs=[search_results_radio], show_progress='hidden')
        btn_refresh_saved.click(_make_sample_banner, inputs=[saved_event_dd], outputs=[active_sample_banner], show_progress='hidden')
        btn_delete_saved.click(
            _cp_wrap_split_output((_delete_saved_record), 5, is_single=False),
            [saved_event_dd],
            [saved_event_dd, saved_orig_img, saved_crop_img, saved_spectrum_html, saved_detail_md, patches_tbl, patches_tbl_train, kpi_box, util_msg],
        )
        btn_delete_saved.click(_live_filter_samples, inputs=[sample_search_box, search_scope_radio], outputs=[search_results_radio], show_progress='hidden')
        btn_delete_saved.click(_make_sample_banner, inputs=[saved_event_dd], outputs=[active_sample_banner], show_progress='hidden')
        btn_audit_fix_db.click(
            _cp_wrap_split_output((_audit_fix_and_sort_ui), 0, is_single=False),
            inputs=[],
            outputs=[patches_tbl, patches_tbl_train, saved_event_dd, saved_orig_img, saved_crop_img, saved_spectrum_html, saved_detail_md, kpi_box, sample_code_in, db_audit_report],
        )
        demo.load(_inspect_saved_event, [saved_event_dd], [saved_orig_img, saved_crop_img, saved_spectrum_html, saved_detail_md])

        for f_comp in [f_grp_in, f_cls_in, f_src_in]:
            f_comp.change(_cp_wrap_split_output((_filter_patches), 0, is_single=False), [f_grp_in, f_cls_in, f_src_in], [patches_tbl, patches_tbl_train])
        btn_export_xlsx.click(_export_excel, outputs=[xlsx_file_out, util_msg])
        btn_zip.click(_backup_zip, [include_code_in], [zip_file_out, util_msg])
        btn_drive_sync.click(_sync_drive_ui, outputs=[util_msg])

        def _reset_keep_baseline_and_retrain(confirm_reset):
            if not confirm_reset:
                try:
                    gr.Warning("⚠️ Hãy tích ô xác nhận trước khi xóa dữ liệu.")
                except Exception:
                    pass
                return False, "⚠️ Chưa tích ô xác nhận.", gr.update(), gr.update(), gr.update(), gr.update(), gr.update(), gr.update()
            db_fp = str(getattr(db, "db_path", getattr(db, "path", PROJECT_DIR / "data/chromapatch.db")))
            kept, deleted = 0, 0
            with sqlite3.connect(db_fp) as conn:
                tbls = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
                base_p, base_e = set(), set()
                if "patches" in tbls:
                    for (pid,) in conn.execute("SELECT patch_id FROM patches WHERE provenance='verified_reference'").fetchall():
                        if pid: base_p.add(str(pid))
                if "observation_events" in tbls:
                    for eid, pid in conn.execute("SELECT event_id, patch_id FROM observation_events WHERE COALESCE(is_baseline,0)=1 OR COALESCE(time_min,5.0)=0 OR provenance='verified_reference'").fetchall():
                        if eid: base_e.add(str(eid))
                        if pid: base_p.add(str(pid))
                    if base_p:
                        pm = ",".join(["?"]*len(base_p))
                        for (eid,) in conn.execute(f"SELECT event_id FROM observation_events WHERE patch_id IN ({pm})", list(base_p)).fetchall():
                            if eid: base_e.add(str(eid))
                for tbl, col in [("analysis_runs", "event_id"), ("color_features", "event_id"), ("observation_events", "event_id")]:
                    if tbl in tbls:
                        cols = {c[1] for c in conn.execute(f"PRAGMA table_info({tbl})").fetchall()}
                        kcol = col if col in cols else ("observation_event_id" if "observation_event_id" in cols else None)
                        if kcol and base_e:
                            em = ",".join(["?"]*len(base_e))
                            conn.execute(f"DELETE FROM {tbl} WHERE {kcol} NOT IN ({em})", list(base_e))
                        elif kcol:
                            conn.execute(f"DELETE FROM {tbl}")
                if "patches" in tbls:
                    before = conn.execute("SELECT COUNT(*) FROM patches").fetchone()[0]
                    if base_p:
                        pm = ",".join(["?"]*len(base_p))
                        conn.execute(f"DELETE FROM patches WHERE patch_id NOT IN ({pm})", list(base_p))
                    else:
                        conn.execute("DELETE FROM patches")
                    kept = conn.execute("SELECT COUNT(*) FROM patches").fetchone()[0]
                    deleted = max(0, before - kept)
                if "color_id_memory" in tbls:
                    conn.execute("DELETE FROM color_id_memory WHERE COALESCE(predicted_class,'') NOT LIKE 'ANCHOR_EMPIRICAL%'")
                if "ml_models" in tbls:
                    conn.execute("DELETE FROM ml_models")
                conn.commit()
            n_tr, mae = retrain_incremental_ph_model(db, cal_path=None)
            df_all = pd.DataFrame(db.list_patches())
            return False, f"🧹 Đã xóa {deleted} mẫu (giữ {kept} mẫu gốc) • AI học lại {n_tr} điểm (MAE={mae}).", df_all, df_all, _kpi_html(), _saved_dd_update(), pd.DataFrame(), gr.update(choices=[], value=None)

        btn_reset_keep_base.click(_reset_keep_baseline_and_retrain, inputs=[chk_confirm_reset_db], outputs=[chk_confirm_reset_db, reset_status_md, patches_tbl, patches_tbl_train, kpi_box, saved_event_dd, models_tbl, model_dd])
        btn_train.click(_train_ui, [algo_in, t_size_in], [models_tbl, model_dd, cm_plot, fi_plot, traj_plot, kpi_box])
        btn_rep.click(_gen_report, [fg_in], [rep_md])

        btn_fab.click(_toggle_drawer, [drawer_open_state], [drawer_open_state, chat_drawer])
        btn_save_groq.click(_save_groq_cfg, [groq_key_in, groq_model_in, fast_token_in], [groq_cfg_msg])
        chat_bot.select(_on_select_msg, [chat_bot], [reply_to_state, reply_bar_row, reply_banner])
        btn_cancel_reply.click(_cancel_reply, outputs=[reply_to_state, reply_bar_row, reply_banner])
        chat_in.submit(_chat_submit, [chat_in, chat_bot, reply_to_state, fg_in], [chat_in, chat_bot, reply_to_state, reply_bar_row])
        btn_send.click(_chat_submit, [chat_in, chat_bot, reply_to_state, fg_in], [chat_in, chat_bot, reply_to_state, reply_bar_row])

        qp1.click(lambda: "Đánh giá độ tin cậy và chỉ số ΔE*₀₀ của mẫu vừa đo gần nhất.", outputs=[chat_in])
        qp2.click(lambda: "So sánh ngắn gọn độ nhạy chuyển màu CIELAB giữa nhóm G2 và G2+Ca.", outputs=[chat_in])
        qp3.click(lambda: "Kiểm tra độ ổn định và sai số pH của các mẫu thực nghiệm TN2 hiện có.", outputs=[chat_in])
        # === CSS CHIA RỘNG SANG PHẢI CHO THẺ KẾT QUẢ & THANH QUANG PHỔ ===
        gr.HTML('''<style>
        #cp_mp_cards_wide, #cp_post_spec_wide {
          width: 100% !important; max-width: 100% !important;
        }
        @media (min-width: 900px) {
          #cp_mp_cards_wide { margin-right: -45vw !important; width: 145% !important; z-index: 2; position: relative; }
          #cp_post_spec_wide { margin-right: -45vw !important; width: 145% !important; z-index: 2; position: relative; }
        }
        </style>''')
        # === CHỐT LƯU ROI ĐANG CHỈNH RỒI MỚI CHUYỂN TAB ===
        gr.HTML('''<style>
        #cp_chrome_cmd_box, #cp_chrome_fire_btn {
          position: fixed !important; left: -3000px !important; top: 0 !important;
          width: 60px !important; height: 24px !important; opacity: 0.01 !important; pointer-events: none !important;
        }
        .cp-chrome-strip [data-cp-cmd^='SEL:']:hover { background: rgba(255,255,255,0.55) !important; }
        .cp-chrome-strip [data-cp-cmd^='ADD:']:hover, .cp-chrome-strip [data-cp-cmd^='DEL:']:hover { background: rgba(60,64,67,0.14) !important; }
        </style>''')
        _cp_sl_list = [roi_cx_in, roi_cy_in, roi_w_in, roi_h_in, roi_ang_in]
        
        def _cp_commit_cur_sliders(rois, cur_idx, sl_vals):
            if not rois or not sl_vals:
                return rois
            c_idx = max(0, min(len(rois) - 1, int(cur_idx)))
            keys = ('cx', 'cy', 'w', 'h', 'angle')
            for i_k, k_name in enumerate(keys):
                if i_k < len(sl_vals) and sl_vals[i_k] is not None:
                    rois[c_idx][k_name] = float(sl_vals[i_k])
            return _cp_norm_rois(rois)
        
        def _cp_build_chrome_outputs(img, rois, active_idx, full_r, full_p, refresh_bg=False):
            idx = max(0, min(len(rois) - 1, int(active_idx)))
            new_st = {'rois': rois, 'active': idx, 'full_roi': bool(full_r), 'full_patch': bool(full_p)}
            bar_roi = _cp_chrome_tabs(rois, idx, bool(full_r), bar_ns='r', tab_prefix='ROI', toggle_cmd='TOG_R', off_label='Chỉ hiện tab này', on_label='Full ROI')
            bar_sw = _cp_chrome_tabs(rois, idx, bool(full_p), bar_ns='s', tab_prefix='Miếng', toggle_cmd='TOG_S', off_label='Chỉ hiện tab này', on_label='Tất cả miếng')
            r_img = _cp_render_clean_bg(img, rois, idx, bool(full_r)) if (refresh_bg and img is not None) else gr.update()
            d_img = _cp_render_deskew_wb(img, rois, idx, bool(full_p)) if img is not None else gr.update()
            cur = rois[idx]
            sl_vals = [float(cur['cx']), float(cur['cy']), float(cur['w']), float(cur['h']), float(cur['angle'])][:len(_cp_sl_list)]
            return (new_st, bar_roi, bar_sw, r_img, d_img, *sl_vals)
        
        _cp_chrome_outs = [_cp_mp_state, _cp_roi_chrome_bar, _cp_swatch_chrome_bar, roi_preview, cropped_swatch_img, *_cp_sl_list]
        _cp_no_op_outs = [gr.update() for _ in _cp_chrome_outs]
        
        def _cp_on_mode_or_img_manual(mode, img, st):
            st = dict(st or {})
            rois = [dict(x) for x in _cp_norm_rois(st.get('rois', []))]
            idx = max(0, min(len(rois) - 1, int(st.get('active', 0))))
            return _cp_build_chrome_outputs(img, rois, idx, bool(st.get('full_roi', False)), bool(st.get('full_patch', False)), refresh_bg=True)
        
        def _cp_on_chrome_cmd_save_first(cmd_str, img, st, *sl_vals):
            raw = str(cmd_str or '').strip()
            if not raw:
                return tuple(_cp_no_op_outs)
            st = dict(st or {})
            prev_idx = int(st.get('active', 0))
            rois = [dict(x) for x in _cp_norm_rois(st.get('rois', []))]
            rois = _cp_commit_cur_sliders(rois, prev_idx, sl_vals)
            next_idx = max(0, min(len(rois) - 1, prev_idx))
            full_r = bool(st.get('full_roi', False))
            full_p = bool(st.get('full_patch', False))
            need_bg = False
            parts = raw.split(':')
            if len(parts) >= 2:
                act, arg = parts[0], parts[1]
                if act == 'SEL':
                    next_idx = max(0, min(len(rois) - 1, int(arg)))
                    need_bg = full_r
                elif act == 'ADD':
                    rois, next_idx = _cp_add_roi_slot(rois)
                    need_bg = full_r
                elif act == 'DEL':
                    rois, next_idx = _cp_del_roi_slot(rois, int(arg))
                    need_bg = full_r
                elif act == 'TOG_R':
                    full_r = not full_r
                    need_bg = True
                elif act == 'TOG_S':
                    full_p = not full_p
            return _cp_build_chrome_outputs(img, rois, next_idx, full_r, full_p, refresh_bg=need_bg)
        
        def _cp_on_user_slider_release(img, st, *sl_vals):
            st = dict(st or {})
            cur_idx = int(st.get('active', 0))
            rois = [dict(x) for x in _cp_norm_rois(st.get('rois', []))]
            rois = _cp_commit_cur_sliders(rois, cur_idx, sl_vals)
            full_r = bool(st.get('full_roi', False))
            full_p = bool(st.get('full_patch', False))
            new_st = {'rois': rois, 'active': cur_idx, 'full_roi': full_r, 'full_patch': full_p}
            if img is None:
                return new_st, gr.update(), gr.update()
            r_img = _cp_render_clean_bg(img, rois, cur_idx, True) if full_r else gr.update()
            d_img = _cp_render_deskew_wb(img, rois, cur_idx, full_p)
            return new_st, r_img, d_img
        
        _cp_scan_mode.change(_cp_on_mode_or_img_manual, inputs=[_cp_scan_mode, img_in, _cp_mp_state], outputs=_cp_chrome_outs, show_progress='hidden')
        img_in.change(_cp_on_mode_or_img_manual, inputs=[_cp_scan_mode, img_in, _cp_mp_state], outputs=_cp_chrome_outs, show_progress='hidden')
        _cp_chrome_fire.click(_cp_on_chrome_cmd_save_first, inputs=[_cp_chrome_cmd, img_in, _cp_mp_state, *_cp_sl_list], outputs=_cp_chrome_outs, show_progress='hidden', queue=False)
        for _sl_native in _cp_sl_list:
            _sl_native.release(_cp_on_user_slider_release, inputs=[img_in, _cp_mp_state, *_cp_sl_list], outputs=[_cp_mp_state, roi_preview, cropped_swatch_img], show_progress='hidden')
            _sl_native.change(_cp_on_user_slider_release, inputs=[img_in, _cp_mp_state, *_cp_sl_list], outputs=[_cp_mp_state, roi_preview, cropped_swatch_img], show_progress='hidden')
        
        _cp_db_ref = locals().get('db', None)
        _cp_db_path_ref = str(getattr(_cp_db_ref, 'db_path', getattr(_cp_db_ref, 'path', '/content/CHROMAPATCH/data/chromapatch.db')))
        _cp_base_hdrs = ['sample_code', 'formula_group', 'predicted_class', 'confidence', 'nominal_ph', 'measured_ph', 'estimated_ph']
        def _cp_on_toggle_view(mode):
            is_exp = (mode == '🧪 Mẫu thực nghiệm')
            return gr.update(visible=is_exp), gr.update(visible=not is_exp)
        _cp_db_view_mode.change(_cp_on_toggle_view, inputs=[_cp_db_view_mode], outputs=[_cp_grp_exp, _cp_grp_train], show_progress='hidden')
        
        _cp_btn_chk_all_exp.click(lambda df: _cp_toggle_chk(df, True), inputs=[patches_tbl], outputs=[patches_tbl], show_progress='hidden')
        _cp_btn_unchk_exp.click(lambda df: _cp_toggle_chk(df, False), inputs=[patches_tbl], outputs=[patches_tbl], show_progress='hidden')
        _cp_btn_chk_all_tr.click(lambda df: _cp_toggle_chk(df, True), inputs=[patches_tbl_train], outputs=[patches_tbl_train], show_progress='hidden')
        _cp_btn_unchk_tr.click(lambda df: _cp_toggle_chk(df, False), inputs=[patches_tbl_train], outputs=[patches_tbl_train], show_progress='hidden')
        
        _cp_btn_del_exp.click(
            lambda df: _cp_del_chk_rows(df, _cp_db_path_ref, _cp_base_hdrs),
            inputs=[patches_tbl],
            outputs=[_cp_del_exp_msg, patches_tbl, patches_tbl_train],
        )
        _cp_btn_del_train.click(
            lambda df: _cp_del_chk_rows(df, _cp_db_path_ref, _cp_base_hdrs),
            inputs=[patches_tbl_train],
            outputs=[_cp_del_train_msg, patches_tbl, patches_tbl_train],
        )
        
        def _cp_on_spec_slider_drag(expert_ph, sel_code, records):
            ep_v = _cp_clamp_ph(expert_ph)
            rec = _cp_find_record(sel_code, records)
            if not rec:
                return _cp_render_spectrum(ep_v, ep_v, 'TN-01', 'Miếng #1', '#10b981')
            return _cp_render_spectrum(_cp_clamp_ph(rec['ai_ph']), ep_v, rec['sample_code'], rec['label'], rec['hex'])
        
        def _cp_on_spec_patch_switch(sel_code, records):
            rec = _cp_find_record(sel_code, records)
            if not rec:
                return gr.update(), 7.0, _cp_render_spectrum(7.0, 7.0, 'TN-01', 'Miếng #1', '#10b981')
            sc = rec['sample_code']
            ph_v = _cp_clamp_ph(rec.get('ai_ph', 7.0))
            return gr.update(value=sc), ph_v, _cp_render_spectrum(ph_v, ph_v, sc, rec['label'], rec['hex'])
        
        def _cp_on_save_spec_and_reload(sel_code, expert_ph, records):
            ep_v = _cp_clamp_ph(expert_ph)
            rec = _cp_find_record(sel_code, records)
            target_code = rec["sample_code"] if rec else str(sel_code or "TN-01").strip()
            target_patch_id = rec.get("patch_id") if rec else None

            msg = _cp_save_spec_ph(
                target_code, ep_v, _cp_db_path_ref, patch_id=target_patch_id
            )

            try:
                from chromapatch.color_science import (
                    CAL_PATH,
                    collect_verified_training_samples,
                    lab_to_hex_str,
                    retrain_incremental_ph_model,
                )
                db.ensure_color_memory_table()
                with db.connect() as conn:
                    row = conn.execute(
                        """SELECT p.patch_id, p.sample_code, p.formula_group,
                                  cf.lab_l, cf.lab_a, cf.lab_b
                           FROM patches p
                           JOIN observation_events e ON e.patch_id = p.patch_id
                           LEFT JOIN color_features cf ON cf.event_id = e.event_id
                           WHERE (? IS NOT NULL AND p.patch_id = ?)
                              OR (? IS NULL AND p.sample_code = ?)
                           ORDER BY e.rowid DESC LIMIT 1""",
                        (target_patch_id, target_patch_id, target_patch_id, target_code),
                    ).fetchone()

                if not row or any(v is None for v in row[3:6]):
                    msg += (
                        " | Đã lưu pH, nhưng thiếu LAB của ROI nên chưa thể đưa "
                        "mẫu này vào huấn luyện."
                    )
                else:
                    patch_db_id, db_code, formula_group, lab_l, lab_a, lab_b = row
                    with db.connect() as conn:
                        conn.execute(
                            """DELETE FROM color_id_memory
                               WHERE patch_id = ?
                                 AND predicted_class = 'EXPERT_CONFIRMED_PH'""",
                            (str(patch_db_id),),
                        )

                    db.save_color_id_for_learning(
                        color_id=f"LAB-{round(lab_l)}-{round(lab_a)}-{round(lab_b)}",
                        hex_code=lab_to_hex_str(lab_l, lab_a, lab_b),
                        lab_tuple=(float(lab_l), float(lab_a), float(lab_b)),
                        confirmed_ph=ep_v,
                        predicted_class="EXPERT_CONFIRMED_PH",
                        formula_group=str(formula_group or "G2+Ca"),
                        roi_mode="MULTI_ROI",
                        patch_id=str(patch_db_id),
                    )

                    n_samples = len(collect_verified_training_samples(db))
                    n_total, mae = retrain_incremental_ph_model(db, cal_path=CAL_PATH)
                    msg += (
                        f" | Đã đưa ROI `{db_code}` vào bộ nhớ học; "
                        f"{n_samples} mẫu pH thực, {n_total} điểm tính cả mốc chuẩn; "
                        f"LOO-CV MAE={mae:.3f}."
                    )
            except Exception as exc:
                msg += f" | Lỗi lưu/huấn luyện: {type(exc).__name__}: {exc}"

            e_rows, t_rows = _cp_load_chk_tables(_cp_db_path_ref, _cp_base_hdrs)
            return msg, e_rows, t_rows

        _cp_post_spec_slider.input(_cp_on_spec_slider_drag, inputs=[_cp_post_spec_slider, _cp_spec_patch_radio, _cp_mp_records_state], outputs=[_cp_post_spec_html], show_progress='hidden')
        _cp_post_spec_slider.change(_cp_on_spec_slider_drag, inputs=[_cp_post_spec_slider, _cp_spec_patch_radio, _cp_mp_records_state], outputs=[_cp_post_spec_html], show_progress='hidden')
        _cp_spec_patch_radio.select(_cp_on_spec_patch_switch, inputs=[_cp_spec_patch_radio, _cp_mp_records_state], outputs=[_cp_spec_patch_radio, _cp_post_spec_slider, _cp_post_spec_html], show_progress='hidden')
        _cp_spec_patch_radio.change(_cp_on_spec_patch_switch, inputs=[_cp_spec_patch_radio, _cp_mp_records_state], outputs=[_cp_spec_patch_radio, _cp_post_spec_slider, _cp_post_spec_html], show_progress='hidden')
        _cp_btn_save_spec.click(_cp_on_save_spec_and_reload, inputs=[_cp_spec_patch_radio, _cp_post_spec_slider, _cp_mp_records_state], outputs=[_cp_post_spec_msg, patches_tbl, patches_tbl_train])
        
        _cp_chrome_js = '''() => {
          if (!window._cpChromeTabBridgeV16) {
            window._cpChromeTabBridgeV16 = true;
            let _lastFire = 0;
            document.addEventListener('click', function(e) {
              const target = e.target.closest('[data-cp-cmd]');
              if (!target) return;
              const now = Date.now();
              if (now - _lastFire < 180) return;
              _lastFire = now;
              e.preventDefault();
              e.stopPropagation();
              const cmd = target.getAttribute('data-cp-cmd');
              if (!cmd) return;
              const activeEl = document.activeElement;
              if (activeEl && (activeEl.tagName === 'INPUT' || activeEl.tagName === 'TEXTAREA')) {
                activeEl.dispatchEvent(new Event('change', { bubbles: true }));
              }
              setTimeout(() => {
                const payload = cmd + ':' + Date.now();
                const box = document.querySelector('#cp_chrome_cmd_box textarea, #cp_chrome_cmd_box input');
                const fireBtn = document.querySelector('#cp_chrome_fire_btn button') || document.querySelector('#cp_chrome_fire_btn');
                if (!box || !fireBtn) return;
                const proto = box.tagName === 'TEXTAREA' ? window.HTMLTextAreaElement.prototype : window.HTMLInputElement.prototype;
                const setter = Object.getOwnPropertyDescriptor(proto, 'value').set;
                setter.call(box, payload);
                box.dispatchEvent(new Event('input', { bubbles: true }));
                fireBtn.click();
              }, 35);
            }, true);
          }
        }'''

        btn_open_anc_bridge = gr.Button("Mở mốc chuẩn", elem_id="cp-open-anc-bridge-btn", visible=True)
        gr.HTML("""<style>#cp-open-anc-bridge-btn{position:fixed!important;left:-9999px!important;opacity:0!important;pointer-events:none!important;}</style>""")

        demo.load(None, None, None, js=_cp_chrome_js)

        demo.load(None, None, None, js="""() => {
          if (window._cpAncBridgeBound) return;
          window._cpAncBridgeBound = true;
          document.addEventListener('click', (ev) => {
            const t = ev.target.closest('[data-cp-open-anchors], #cp-kpi-ref-anchors-btn');
            if (!t) return;
            ev.preventDefault();
            const b = document.querySelector('#cp-open-anc-bridge-btn button') || document.querySelector('#cp-open-anc-bridge-btn');
            if (b) b.click();
          }, true);
        }""")


    def _instant_learn_latest_prediction(sample_code_val=""):
        sc = str(_CP_LAST_DIAG.get('sample_code') or sample_code_val or '').strip()
        eph = _CP_LAST_DIAG.get('estimated_ph')
        ll = float(_CP_LAST_DIAG.get('lab_l', 40.0))
        la = float(_CP_LAST_DIAG.get('lab_a', 0.0))
        lb = float(_CP_LAST_DIAG.get('lab_b', 0.0))
        fg_used = str(_CP_LAST_DIAG.get('formula_group') or 'G2+Ca')

        if not sc or eph is None:
            try:
                recent = db.list_patches(limit=5) or []
                if recent:
                    top = recent[0]
                    sc = str(top.get('sample_code') or sc or '').strip()
                    if top.get('estimated_ph') is not None:
                        eph = float(top['estimated_ph'])
                    if top.get('lab_l') is not None:
                        ll = float(top['lab_l'])
                    if top.get('lab_a') is not None:
                        la = float(top['lab_a'])
                    if top.get('lab_b') is not None:
                        lb = float(top['lab_b'])
                    if top.get('formula_group'):
                        fg_used = str(top['formula_group'])
            except Exception:
                pass

        if not sc or eph is None:
            try:
                gr.Warning("⚠️ Chưa có lần chẩn đoán nào! Hãy bấm Đo & Chẩn đoán một ảnh trước.")
            except Exception:
                pass
            return (
                "<div class='cp-instant-warn-card'>⚠️ <b>Chưa có dữ liệu chẩn đoán để lưu!</b> Hãy tải ảnh miếng gạc và bấm <b>🔬 Đo &amp; Chẩn đoán mẫu</b> trước rồi bấm nút này nhé.</div>",
                pd.DataFrame(db.list_patches()),
                _kpi_html(),
                _saved_dd_update(),
            )

        val = round(float(eph), 2)
        hx = _lab_to_hex_safe(ll, la, lb)
        db.update_latest_patch_measured_ph(sc, val)
        try:
            db.save_color_id_for_learning(
                color_id=f"LAB-{int(round(ll))}-{int(round(la))}-{int(round(lb))}",
                hex_code=hx,
                lab_tuple=(ll, la, lb),
                confirmed_ph=val,
                predicted_class="AI_INSTANT_VERIFIED",
                formula_group=fg_used,
                roi_mode="CENTER_BOX",
                patch_id=sc,
            )
        except Exception:
            pass

        n_tr, mae = retrain_incremental_ph_model(db, cal_path=None)
        try:
            gr.Info(f"🎓 Đã lưu pH = {val:.2f} (mẫu {sc}) cho AI học! ({n_tr} mẫu huấn luyện)")
        except Exception:
            pass

        html_banner = (
            f"<div class='cp-instant-confirm-card'>"
            f"🎓 <b>Đã lưu nhanh kết quả AI dự đoán <code>pH = {val:.2f}</code></b> "
            f"(mẫu <code>{sc}</code> • công thức <code>{fg_used}</code> • L*={ll:.1f}, a*={la:.1f}, b*={lb:.1f}) cho AI học!<br>"
            f"⚡ Mô hình hồi quy đã tự động huấn luyện lại: <b>{n_tr} mẫu chuẩn</b> (MAE = <code>{mae}</code> pH)."
            f"</div>"
        )
        return html_banner, pd.DataFrame(db.list_patches()), _kpi_html(), _saved_dd_update()

    with demo:
        btn_instant_ai_learn.click(
            fn=_cp_wrap_split_output((_instant_learn_latest_prediction), 1, is_single=False),
            inputs=[sample_code_in],
            outputs=[instant_ai_learn_status, patches_tbl, patches_tbl_train, kpi_box, saved_event_dd],
        )
    return demo


def _make_unique_sample_code(db, raw_code: str) -> str:
    import datetime, random
    base = (raw_code or "").strip()
    now_tag = datetime.datetime.now().strftime("%H%M%S")
    rand_tag = f"{random.randint(10, 99)}"
    if not base or base.upper() in ("TN2-01", "SAMPLE", "MAU"):
        candidate = f"{base or 'MAU'}_{now_tag}_{rand_tag}"
    else:
        candidate = base

    existing = set()
    try:
        rows = db.list_patches(limit=50000) or []
        for r in rows:
            c = str(r.get("sample_code") or "").strip()
            if c:
                existing.add(c)
    except Exception:
        pass

    if candidate not in existing:
        return candidate

    idx = 2
    while f"{candidate}_{idx:02d}" in existing:
        idx += 1
    return f"{candidate}_{idx:02d}"