# -*- coding: utf-8 -*-
"""
CHROMAPATCH Interactive Reference Anchors Manager (pH 1–14).
Backed directly by SQLite `ph_reference_anchors` + exact float64 CIELAB conversions.
Detects curve_hash drift against the active Residual GPR model so users never mix
stale AI residuals with edited reference anchors.
"""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import pandas as pd

from .core_colorimetry import (
    DEFAULT_ANTHOCYANIN_ANCHORS,
    extract_roi_stats,
    lab_to_hex,
    srgb_to_lab,
)
from .ph_ml_engine import (
    DEFAULT_MODEL_DIR,
    _db_connect,
    _model_meta_path,
    ensure_upgraded_schema,
    load_curve_for_context,
)

ANCHOR_COLUMNS = [
    "anchor_id",
    "pH",
    "Nhãn màu",
    "L*",
    "a*",
    "b*",
    "HEX",
    "Nhóm công thức",
    "Nguồn",
    "Nội suy?",
]


def hex_to_lab_exact(hex_code: str) -> Tuple[float, float, float]:
    h = str(hex_code or "").strip().lstrip("#")
    if len(h) == 3:
        h = "".join(ch * 2 for ch in h)
    if len(h) != 6:
        raise ValueError(f"Mã HEX không hợp lệ: {hex_code}")
    r = int(h[0:2], 16)
    g = int(h[2:4], 16)
    b = int(h[4:6], 16)
    L, a, bv = srgb_to_lab((r, g, b))
    return (round(L, 3), round(a, 3), round(bv, 3))


def list_anchors_df(db: Any, formula_group: str = "GLOBAL_PRIOR") -> pd.DataFrame:
    ensure_upgraded_schema(db, seed_default_anchors=True)
    fg = str(formula_group or "GLOBAL_PRIOR").strip()
    with _db_connect(db) as conn:
        rows = conn.execute(
            """
            SELECT anchor_id, ph_value, label, lab_l, lab_a, lab_b, hex_code,
                   formula_group, source_type, is_synthetic
            FROM ph_reference_anchors
            WHERE formula_group = ?
            ORDER BY ph_value ASC, anchor_id ASC
            """,
            (fg,),
        ).fetchall()
    data = []
    for aid, ph, lbl, L, a, b, hx, rfg, src_t, is_syn in rows:
        hx_clean = hx if hx else lab_to_hex(L, a, b)
        data.append([
            int(aid),
            round(float(ph), 2),
            str(lbl or f"pH {float(ph):.1f}"),
            round(float(L), 3),
            round(float(a), 3),
            round(float(b), 3),
            hx_clean,
            str(rfg or fg),
            str(src_t or "empirical_measured"),
            "Có" if int(is_syn or 0) == 1 else "Không",
        ])
    return pd.DataFrame(data, columns=ANCHOR_COLUMNS)


def _df_input_to_rows(df_input: Any) -> List[List[Any]]:
    if isinstance(df_input, pd.DataFrame):
        return df_input.values.tolist()
    if isinstance(df_input, dict) and "data" in df_input:
        return list(df_input["data"])
    if isinstance(df_input, (list, tuple)):
        return [list(r) for r in df_input]
    return []


def check_model_curve_sync(
    db: Any,
    formula_group: str = "GLOBAL_PRIOR",
    model_dir: Optional[Path] = None,
) -> Tuple[bool, str]:
    mdir = Path(model_dir) if model_dir else DEFAULT_MODEL_DIR
    meta_fp = _model_meta_path(mdir)
    if not meta_fp.exists():
        return True, "Chưa có mô hình AI học thêm — đang dùng trực tiếp đường cong PCHIP mốc chuẩn."
    try:
        meta = json.loads(meta_fp.read_text(encoding="utf-8"))
        curve, _ = load_curve_for_context(db, formula_group=formula_group)
        saved_hashes = meta.get("curve_hashes", {})
        expected = saved_hashes.get(str(formula_group), meta.get("global_curve_hash"))
        if expected and expected != curve["curve_hash"]:
            return False, "⚠️ Bảng mốc chuẩn đã đổi so với lúc huấn luyện AI — hãy bấm Huấn luyện lại để đồng bộ."
        return True, f"✅ Đồng bộ đường cong ({curve['curve_hash']}) với mô hình {meta.get('active_strategy', 'PRIOR_ONLY')}."
    except Exception as exc:
        return False, f"Không kiểm tra được đồng bộ curve_hash: {exc}"


def save_anchors_from_df(
    db: Any,
    df_input: Any,
    formula_group: str = "GLOBAL_PRIOR",
) -> Tuple[bool, str, pd.DataFrame]:
    """Validate and atomically replace anchors for the selected formula_group."""
    ensure_upgraded_schema(db, seed_default_anchors=True)
    fg = str(formula_group or "GLOBAL_PRIOR").strip()
    raw_rows = _df_input_to_rows(df_input)
    ts = time.strftime("%Y-%m-%d %H:%M:%S")

    parsed = []
    for i, r in enumerate(raw_rows):
        if len(r) < 6 or r[1] is None or str(r[1]).strip() == "":
            continue
        try:
            ph = float(r[1])
            L = float(r[3])
            a = float(r[4])
            b = float(r[5])
        except Exception:
            return False, f"❌ Dòng {i+1}: pH/L*/a*/b* phải là số hợp lệ.", list_anchors_df(db, fg)
        if not (0.5 <= ph <= 14.0):
            return False, f"❌ Dòng {i+1}: pH phải nằm trong [0.5, 14.0] (nhận {ph}).", list_anchors_df(db, fg)
        if not (0.0 <= L <= 100.0 and -128.0 <= a <= 128.0 and -128.0 <= b <= 128.0):
            return False, f"❌ Dòng {i+1}: giá trị CIELAB vượt miền hợp lệ.", list_anchors_df(db, fg)
        lbl = str(r[2] or f"pH {ph:.1f}").strip()
        src_t = str(r[8]).strip() if len(r) > 8 and r[8] else "user_edited"
        syn_raw = str(r[9]).strip().lower() if len(r) > 9 and r[9] is not None else "không"
        is_syn = 1 if syn_raw in ("có", "co", "1", "true", "yes") else 0
        parsed.append((ph, lbl, L, a, b, lab_to_hex(L, a, b), fg, "ALL", src_t, is_syn, ts))

    if len(parsed) < 2:
        return False, "❌ Cần tối thiểu 2 mốc chuẩn để dựng đường cong PCHIP.", list_anchors_df(db, fg)

    with _db_connect(db) as conn:
        conn.execute("DELETE FROM ph_reference_anchors WHERE formula_group = ?", (fg,))
        conn.executemany(
            """
            INSERT INTO ph_reference_anchors
                (ph_value, label, lab_l, lab_a, lab_b, hex_code,
                 formula_group, lighting_mode, source_type, is_synthetic, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            parsed,
        )
        conn.commit()

    synced, sync_msg = check_model_curve_sync(db, fg)
    note = f"✅ Đã lưu {len(parsed)} mốc chuẩn cho `{fg}`. {sync_msg}"
    return True, note, list_anchors_df(db, fg)


def upsert_single_anchor(
    db: Any,
    ph_value: float,
    lab_tuple: Sequence[float],
    label: str = "",
    formula_group: str = "GLOBAL_PRIOR",
    is_synthetic: bool = False,
    source_type: str = "empirical_measured",
) -> Tuple[str, pd.DataFrame]:
    ensure_upgraded_schema(db, seed_default_anchors=True)
    ph = max(0.5, min(14.0, float(ph_value)))
    L, a, b = round(float(lab_tuple[0]), 3), round(float(lab_tuple[1]), 3), round(float(lab_tuple[2]), 3)
    fg = str(formula_group or "GLOBAL_PRIOR").strip()
    lbl = str(label or f"pH {ph:.1f}").strip()
    hx = lab_to_hex(L, a, b)
    ts = time.strftime("%Y-%m-%d %H:%M:%S")

    with _db_connect(db) as conn:
        existing = conn.execute(
            "SELECT anchor_id FROM ph_reference_anchors WHERE formula_group = ? AND ABS(ph_value - ?) < 0.04 LIMIT 1",
            (fg, ph),
        ).fetchone()
        if existing:
            conn.execute(
                """
                UPDATE ph_reference_anchors
                SET ph_value=?, label=?, lab_l=?, lab_a=?, lab_b=?, hex_code=?,
                    source_type=?, is_synthetic=?, updated_at=?
                WHERE anchor_id=?
                """,
                (ph, lbl, L, a, b, hx, source_type, int(is_synthetic), ts, existing[0]),
            )
            action = "cập nhật"
        else:
            conn.execute(
                """
                INSERT INTO ph_reference_anchors
                    (ph_value, label, lab_l, lab_a, lab_b, hex_code,
                     formula_group, lighting_mode, source_type, is_synthetic, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, 'ALL', ?, ?, ?)
                """,
                (ph, lbl, L, a, b, hx, fg, source_type, int(is_synthetic), ts),
            )
            action = "thêm mới"
        conn.commit()

    _, sync_msg = check_model_curve_sync(db, fg)
    return f"✅ Đã {action} mốc pH {ph:.2f} ({hx}) cho `{fg}`. {sync_msg}", list_anchors_df(db, fg)


def reset_default_global_anchors(db: Any) -> Tuple[str, pd.DataFrame]:
    ensure_upgraded_schema(db, seed_default_anchors=False)
    ts = time.strftime("%Y-%m-%d %H:%M:%S")
    with _db_connect(db) as conn:
        conn.execute("DELETE FROM ph_reference_anchors WHERE formula_group = 'GLOBAL_PRIOR'")
        for ph, L, a, b, lbl, is_syn, src_t in DEFAULT_ANTHOCYANIN_ANCHORS:
            conn.execute(
                """
                INSERT INTO ph_reference_anchors
                    (ph_value, label, lab_l, lab_a, lab_b, hex_code,
                     formula_group, lighting_mode, source_type, is_synthetic, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, 'GLOBAL_PRIOR', 'ALL', ?, ?, ?)
                """,
                (ph, lbl, L, a, b, lab_to_hex(L, a, b), src_t, int(is_syn), ts),
            )
        conn.commit()
    _, sync_msg = check_model_curve_sync(db, "GLOBAL_PRIOR")
    return f"🔄 Đã khôi phục 14 mốc chuẩn mặc định (pH 13–14 gắn cờ nội suy). {sync_msg}", list_anchors_df(db, "GLOBAL_PRIOR")


def extract_anchor_from_image(
    image_pil: Any,
    white_ref_rgb: Optional[Sequence[float]] = None,
    auto_border_cal: bool = False,
) -> Dict[str, Any]:
    """Region-averaged extraction on central swatch region (never 1 pixel)."""
    import numpy as np
    arr = np.asarray(image_pil.convert("RGB"))
    h, w, _ = arr.shape
    y0, y1 = int(h * 0.25), max(int(h * 0.25) + 1, int(h * 0.75))
    x0, x1 = int(w * 0.25), max(int(w * 0.25) + 1, int(w * 0.75))
    mask = np.zeros((h, w), dtype=bool)
    mask[y0:y1, x0:x1] = True
    return extract_roi_stats(
        arr,
        roi_mask=mask,
        white_ref_rgb=white_ref_rgb,
        auto_border_cal=auto_border_cal,
    )


def render_anchors_gallery_html(db: Any, formula_group: str = "GLOBAL_PRIOR") -> str:
    df = list_anchors_df(db, formula_group=formula_group)
    if df.empty:
        return "<div style='padding:12px;color:#64748b;'>Chưa có mốc chuẩn riêng cho nhóm này (hệ thống đang dùng GLOBAL_PRIOR).</div>"
    stops = []
    min_p, max_p = float(df["pH"].min()), float(df["pH"].max())
    span = max(0.1, max_p - min_p)
    cards = []
    for _, row in df.iterrows():
        ph = float(row["pH"])
        pct = ((ph - min_p) / span) * 100.0
        hx = str(row["HEX"])
        L, a, b = float(row["L*"]), float(row["a*"]), float(row["b*"])
        syn = str(row["Nội suy?"]) == "Có"
        badge = "<span style='font-size:10px;padding:1px 6px;border-radius:999px;background:#fef3c7;color:#92400e;font-weight:700;'>Nội suy</span>" if syn else "<span style='font-size:10px;padding:1px 6px;border-radius:999px;background:#dcfce7;color:#166534;font-weight:700;'>Chuẩn</span>"
        stops.append(f"{hx} {pct:.1f}%")
        cards.append(
            f"<div style='border:1px solid #e2e8f0;border-radius:10px;padding:8px;background:#ffffff;text-align:center;'>"
            f"<div style='height:34px;border-radius:8px;background:{hx};border:1px solid rgba(15,23,42,0.12);margin-bottom:6px;'></div>"
            f"<div style='font-size:12px;font-weight:800;color:#0f172a;'>pH {ph:.1f}</div>"
            f"<div style='font-size:10px;color:#475569;font-family:monospace;'>{hx}</div>"
            f"<div style='font-size:10px;color:#64748b;'>L{L:.0f} a{a:.0f} b{b:.0f}</div>"
            f"<div style='margin-top:4px;'>{badge}</div>"
            f"</div>"
        )
    grad = f"linear-gradient(90deg, {', '.join(stops)})"
    return (
        f"<div style='margin-bottom:12px;'>"
        f"<div style='height:18px;border-radius:10px;background:{grad};border:1px solid rgba(15,23,42,0.15);margin-bottom:10px;'></div>"
        f"<div style='display:grid;grid-template-columns:repeat(auto-fill,minmax(108px,1fr));gap:8px;'>{''.join(cards)}</div>"
        f"</div>"
    )
