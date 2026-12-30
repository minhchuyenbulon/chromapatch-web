import json
import math
import time
import uuid
import zipfile
from pathlib import Path

import cv2
import numpy as np

from .image_quality import auto_detect_oriented_roi_pct, extract_oriented_roi_patch, load_bgr_image
from .time_utils import utc_now_iso

CAL_PATH = Path("/content/CHROMAPATCH/data/calibration_profile.json")
SCALE_VERSION = "v14_empirical_gold"

# Bộ 14 mốc chuẩn CIELAB (pH 1..12 từ ảnh thật + pH 13 nội suy ảo + pH 14 vàng sáng Au)
EMPIRICAL_PH1_14_CONTROL_POINTS = [
    (1.0,  35.80,  54.50,  18.00),  # pH 1: Đỏ thẫm (#A51C38)
    (2.0,  33.50,  37.50, -16.50),  # pH 2: Tím mận (#80346A)
    (3.0,  34.20,  24.00, -45.50),  # pH 3: Tím chàm (#4E469C)
    (4.0,  31.80,  22.50, -50.50),  # pH 4: Xanh tím đậm (#35429E)
    (5.0,  31.60,  20.50, -48.00),  # pH 5: Chàm xanh (#394299)
    (6.0,  31.40,  14.50, -47.50),  # pH 6: Xanh coban (#284699)
    (7.0,  36.20,  -3.50, -36.50),  # pH 7: Xanh dương đậm (#145A92)
    (8.0,  45.20, -12.50, -34.00),  # pH 8: Xanh lam sáng (#0E74A6)
    (9.0,  33.20, -15.50, -19.50),  # pH 9: Xanh cổ vịt (#11556E)
    (10.0, 31.50, -10.50,  -2.50),  # pH 10: Xanh rêu tối (#344E4D)
    (11.0, 35.60, -12.50,  -1.80),  # pH 11: Xanh lục trầm (#3A5956)
    (12.0, 42.50, -11.50,  29.50),  # pH 12: Xanh ô-liu (#62692E)
    (13.0, 60.50,  -7.50,  53.50),  # pH 13 (ảo): Vàng chanh ánh lục (#A2941E)
    (14.0, 77.50,  -1.50,  75.50),  # pH 14: Vàng sáng Au / vàng lá (#E2BE12)
]

CLITORIA_PH1_14_RGB = {
    1:  (165, 28, 56),
    2:  (128, 52, 106),
    3:  (78, 70, 156),
    4:  (53, 66, 158),
    5:  (57, 66, 153),
    6:  (40, 70, 153),
    7:  (20, 90, 146),
    8:  (14, 116, 166),
    9:  (17, 85, 110),
    10: (52, 78, 77),
    11: (58, 89, 86),
    12: (98, 105, 46),
    13: (162, 148, 30),
    14: (226, 190, 18),
}
CLITORIA_PH1_12_RGB = CLITORIA_PH1_14_RGB

REAL_GAUZE_ANCHORS_RGB = [
    ("pH 1 (Đỏ thẫm)", 1.0, (165, 28, 56)),
    ("pH 4 (Xanh tím)", 4.0, (53, 66, 158)),
    ("pH 7 (Xanh dương)", 7.0, (20, 90, 146)),
    ("pH 10 (Xanh rêu tối)", 10.0, (52, 78, 77)),
    ("pH 12 (Xanh ô-liu)", 12.0, (98, 105, 46)),
    ("pH 13 (Vàng chanh ảo)", 13.0, (162, 148, 30)),
    ("pH 14 (Vàng sáng Au)", 14.0, (226, 190, 18)),
]

DEFAULT_CAL_PROFILE = {
    "scale_version": SCALE_VERSION,
    "t0_blue": [36.2, -3.5, -36.5],
    "acid_red": [35.8, 54.5, 18.0],
    "base_green": [42.5, -11.5, 29.5],
    "alkali_gold": [77.5, -1.5, 75.5],
    "files": {"t0": "Mặc định (pH 7)", "acid": "Mặc định (pH 1)", "base": "Mặc định (pH 12-14)"},
}

PH1_14_CSS_GRADIENT = (
    "linear-gradient(90deg,"
    "#a51c38 0%,#80346a 7.7%,#4e469c 15.4%,#35429e 23.1%,#394299 30.8%,"
    "#284699 38.5%,#145a92 46.2%,#0e74a6 53.8%,#11556e 61.5%,#344e4d 69.2%,"
    "#3a5956 76.9%,#62692e 84.6%,#a2941e 92.3%,#e2be12 100%)"
)


def _interpolate_spectrum_from_points(points):
    pts = sorted(points, key=lambda x: x[0])
    merged = []
    for pt in pts:
        if merged and abs(pt[0] - merged[-1][0]) < 0.25:
            prev = merged[-1]
            merged[-1] = (
                0.5 * (prev[0] + pt[0]),
                0.5 * (prev[1] + pt[1]),
                0.5 * (prev[2] + pt[2]),
                0.5 * (prev[3] + pt[3]),
            )
        else:
            merged.append(pt)

    phs = np.array([p[0] for p in merged], dtype=np.float64)
    Ls = np.array([p[1] for p in merged], dtype=np.float64)
    as_ = np.array([p[2] for p in merged], dtype=np.float64)
    bs = np.array([p[3] for p in merged], dtype=np.float64)

    grid_ph = np.linspace(1.0, 14.0, 53)
    return list(zip(
        grid_ph.tolist(),
        np.interp(grid_ph, phs, Ls).tolist(),
        np.interp(grid_ph, phs, as_).tolist(),
        np.interp(grid_ph, phs, bs).tolist(),
    ))


_BASE_SPECTRUM_GRID = _interpolate_spectrum_from_points(EMPIRICAL_PH1_14_CONTROL_POINTS)


def _ph_band_meta(ph_val: float):
    v = float(ph_val)
    if v < 3.0:
        return "MÔI TRƯỜNG AXIT MẠNH (Đỏ thẫm – Tím mận)", "#a51c38"
    if v < 6.5:
        return "MÔI TRƯỜNG AXIT YẾU (Chàm – Xanh coban)", "#35429e"
    if v <= 7.8:
        return "MÔI TRƯỜNG TRUNG TÍNH (Xanh dương)", "#145a92"
    if v < 11.5:
        return "MÔI TRƯỜNG KIỀM NHẸ – VỪA (Lam – Cổ vịt – Rêu)", "#11556e"
    if v < 12.8:
        return "MÔI TRƯỜNG KIỀM MẠNH (Xanh ô-liu)", "#62692e"
    return "MÔI TRƯỜNG KIỀM CỰC ĐẠI (Vàng chanh – Vàng sáng Au)", "#ca8a04"


def ph_to_hex(ph_val: float) -> str:
    stops = [
        (1.0,  (165, 28, 56)),
        (2.0,  (128, 52, 106)),
        (3.0,  (78, 70, 156)),
        (4.0,  (53, 66, 158)),
        (5.0,  (57, 66, 153)),
        (6.0,  (40, 70, 153)),
        (7.0,  (20, 90, 146)),
        (8.0,  (14, 116, 166)),
        (9.0,  (17, 85, 110)),
        (10.0, (52, 78, 77)),
        (11.0, (58, 89, 86)),
        (12.0, (98, 105, 46)),
        (13.0, (162, 148, 30)),
        (14.0, (226, 190, 18)),
    ]
    v = max(1.0, min(14.0, float(ph_val)))
    for i in range(len(stops) - 1):
        p0, c0 = stops[i]
        p1, c1 = stops[i + 1]
        if p0 <= v <= p1:
            t = (v - p0) / (p1 - p0)
            r = int(round(c0[0] + t * (c1[0] - c0[0])))
            g = int(round(c0[1] + t * (c1[1] - c0[1])))
            b = int(round(c0[2] + t * (c1[2] - c0[2])))
            return f"#{r:02x}{g:02x}{b:02x}"
    return "#e2be12"


def load_calibration_profile() -> dict:
    if CAL_PATH.exists():
        try:
            data = json.loads(CAL_PATH.read_text(encoding="utf-8"))
            if all(k in data for k in ("t0_blue", "acid_red", "base_green")):
                is_old_default = str(data.get("files", {}).get("t0", "")).startswith("Mặc định") and data.get("scale_version") != SCALE_VERSION
                if not is_old_default:
                    return data
        except Exception:
            pass
    return dict(DEFAULT_CAL_PROFILE)


def save_calibration_profile(prof: dict):
    prof.setdefault("scale_version", SCALE_VERSION)
    CAL_PATH.parent.mkdir(parents=True, exist_ok=True)
    CAL_PATH.write_text(json.dumps(prof, ensure_ascii=False, indent=2), encoding="utf-8")


def lab_to_hex(lab) -> str:
    L, a, b = float(lab[0]), float(lab[1]), float(lab[2])
    arr = np.uint8([[[np.clip(L * 255.0 / 100.0, 0, 255), np.clip(a + 128.0, 0, 255), np.clip(b + 128.0, 0, 255)]]])
    rgb = cv2.cvtColor(arr, cv2.COLOR_LAB2RGB)[0, 0]
    return f"#{int(rgb[0]):02x}{int(rgb[1]):02x}{int(rgb[2]):02x}"


def _lab_to_hex_safe(L, a, b):
    try:
        return lab_to_hex((L, a, b))
    except Exception:
        return "#145a92"



lab_to_hex_str = _lab_to_hex_safe
def compute_ciede2000(lab1, lab2) -> float:
    L1, a1, b1 = float(lab1[0]), float(lab1[1]), float(lab1[2])
    L2, a2, b2 = float(lab2[0]), float(lab2[1]), float(lab2[2])

    C1 = math.hypot(a1, b1)
    C2 = math.hypot(a2, b2)
    C_bar = 0.5 * (C1 + C2)
    G = 0.5 * (1.0 - math.sqrt((C_bar ** 7) / (C_bar ** 7 + 25.0 ** 7)))

    a1p = (1.0 + G) * a1
    a2p = (1.0 + G) * a2
    C1p = math.hypot(a1p, b1)
    C2p = math.hypot(a2p, b2)

    h1p = 0.0 if (b1 == 0 and a1p == 0) else (math.degrees(math.atan2(b1, a1p)) % 360.0)
    h2p = 0.0 if (b2 == 0 and a2p == 0) else (math.degrees(math.atan2(b2, a2p)) % 360.0)

    dLp = L2 - L1
    dCp = C2p - C1p
    if C1p * C2p == 0:
        dhp = 0.0
    elif abs(h2p - h1p) <= 180.0:
        dhp = h2p - h1p
    elif (h2p - h1p) > 180.0:
        dhp = (h2p - h1p) - 360.0
    else:
        dhp = (h2p - h1p) + 360.0

    dHp = 2.0 * math.sqrt(C1p * C2p) * math.sin(math.radians(dhp / 2.0))
    Lbp = 0.5 * (L1 + L2)
    Cbp = 0.5 * (C1p + C2p)

    if C1p * C2p == 0:
        hbp = h1p + h2p
    elif abs(h1p - h2p) <= 180.0:
        hbp = 0.5 * (h1p + h2p)
    elif (h1p + h2p) < 360.0:
        hbp = 0.5 * (h1p + h2p + 360.0)
    else:
        hbp = 0.5 * (h1p + h2p - 360.0)

    T = (
        1.0
        - 0.17 * math.cos(math.radians(hbp - 30.0))
        + 0.24 * math.cos(math.radians(2.0 * hbp))
        + 0.32 * math.cos(math.radians(3.0 * hbp + 6.0))
        - 0.20 * math.cos(math.radians(4.0 * hbp - 63.0))
    )
    dTheta = 30.0 * math.exp(-(((hbp - 275.0) / 25.0) ** 2))
    RC = 2.0 * math.sqrt((Cbp ** 7) / (Cbp ** 7 + 25.0 ** 7))
    SL = 1.0 + (0.015 * ((Lbp - 50.0) ** 2)) / math.sqrt(20.0 + ((Lbp - 50.0) ** 2))
    SC = 1.0 + 0.045 * Cbp
    SH = 1.0 + 0.015 * Cbp * T
    RT = -math.sin(math.radians(2.0 * dTheta)) * RC

    de = math.sqrt(
        (dLp / SL) ** 2
        + (dCp / SC) ** 2
        + (dHp / SH) ** 2
        + RT * (dCp / SC) * (dHp / SH)
    )
    return round(float(de), 2)


def ciede2000_distance(lab1, lab2) -> float:
    return compute_ciede2000(lab1, lab2)


def extract_patch_cielab(bgr: np.ndarray, roi_spec, white_box=None) -> dict:
    img = bgr.copy().astype(np.float32)
    if white_box is not None:
        wx1, wy1, wx2, wy2 = white_box
        ref_patch = img[max(0, wy1):max(1, wy2), max(0, wx1):max(1, wx2)]
        if ref_patch.size > 0:
            mean_bgr = ref_patch.mean(axis=(0, 1))
            gains = 235.0 / np.maximum(mean_bgr, 10.0)
            img = np.clip(img * gains, 0, 255)

    cx_p, cy_p, w_p, h_p, ang_d = roi_spec[:5]
    trim_box = roi_spec[6] if len(roi_spec) >= 7 else None
    patch_bgr = extract_oriented_roi_patch(img.astype(np.uint8), cx_p, cy_p, w_p, h_p, ang_d, trim_box=trim_box)

    hsv = cv2.cvtColor(patch_bgr, cv2.COLOR_BGR2HSV)
    dyed_mask = (hsv[:, :, 1] > 32) & (hsv[:, :, 2] > 22) & (hsv[:, :, 2] < 245)
    lab_img = cv2.cvtColor(patch_bgr, cv2.COLOR_BGR2LAB).astype(np.float32)
    lab_img[:, :, 0] *= 100.0 / 255.0
    lab_img[:, :, 1] -= 128.0
    lab_img[:, :, 2] -= 128.0

    pixels = lab_img[dyed_mask] if int(dyed_mask.sum()) >= 25 else lab_img.reshape(-1, 3)
    med = np.median(pixels, axis=0)
    return {
        "L": round(float(med[0]), 2),
        "a": round(float(med[1]), 2),
        "b": round(float(med[2]), 2),
        "n_pixels": int(pixels.shape[0]),
    }


def _build_full_spectrum_curve(db=None):
    if db is None:
        return _BASE_SPECTRUM_GRID

    control_points = list(EMPIRICAL_PH1_14_CONTROL_POINTS)
    try:
        with db.connect() as conn:
            tbls = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
            if "color_id_memory" in tbls:
                rows = conn.execute(
                    "SELECT confirmed_ph, lab_l, lab_a, lab_b, predicted_class FROM color_id_memory "
                    "WHERE confirmed_ph IS NOT NULL AND confirmed_ph >= 0.5 AND confirmed_ph <= 14.0"
                ).fetchall()
                for cph, ml, ma, mb, pcls in rows:
                    if ml is None or ma is None or mb is None:
                        continue
                    if abs(float(ml) - 50.0) < 0.1 and abs(float(ma)) < 0.1 and abs(float(mb)) < 0.1:
                        continue
                    if str(pcls or "").startswith("ANCHOR_EMPIRICAL"):
                        continue
                    control_points.append((float(cph), float(ml), float(ma), float(mb)))
    except Exception:
        return _BASE_SPECTRUM_GRID

    return _interpolate_spectrum_from_points(control_points)


def _project_onto_spectrum(lab_vec, spectrum, w_L=0.75, w_a=1.25, w_b=1.20):
    L0, a0, b0 = float(lab_vec[0]), float(lab_vec[1]), float(lab_vec[2])
    best_dist = 1e9
    best_ph = 7.0
    for i in range(len(spectrum) - 1):
        p1, l1, a1, b1 = spectrum[i]
        p2, l2, a2, b2 = spectrum[i + 1]
        vl, va, vb = (l2 - l1) * w_L, (a2 - a1) * w_a, (b2 - b1) * w_b
        wl, wa, wb = (L0 - l1) * w_L, (a0 - a1) * w_a, (b0 - b1) * w_b
        seg_len2 = vl * vl + va * va + vb * vb
        t = 0.0 if seg_len2 < 1e-9 else max(0.0, min(1.0, (wl * vl + wa * va + wb * vb) / seg_len2))
        pl, pa, pb = l1 + t * (l2 - l1), a1 + t * (a2 - a1), b1 + t * (b2 - b1)
        d_seg = ((w_L * (L0 - pl)) ** 2 + (w_a * (a0 - pa)) ** 2 + (w_b * (b0 - pb)) ** 2) ** 0.5
        if d_seg < best_dist:
            best_dist = d_seg
            best_ph = p1 + t * (p2 - p1)
    return best_ph, best_dist


def classify_cielab_vector(lab_vec):
    best_ph, best_dist = _project_onto_spectrum(lab_vec, _BASE_SPECTRUM_GRID, w_L=0.75, w_a=1.25, w_b=1.20)
    est_ph = round(float(max(1.0, min(14.0, best_ph))), 2)
    conf = round(float(np.clip(0.99 - 0.008 * best_dist, 0.58, 0.99)), 2)
    if est_ph < 6.5:
        pred_cls = "ACIDIC"
    elif est_ph <= 7.6:
        pred_cls = "NEAR_NEUTRAL"
    else:
        pred_cls = "ALKALINE"
    return pred_cls, est_ph, conf


def build_ph_spectrum_html(est_ph: float, pred_cls: str, conf: float, sample_lab, base_lab) -> str:
    ph_v = float(np.clip(float(est_ph), 1.0, 14.0))
    pct = float(np.clip((ph_v - 1.0) / 13.0 * 100.0, 1.0, 99.0))
    hex_sample = lab_to_hex(sample_lab)
    hex_base = lab_to_hex(base_lab)
    badge_bg = {"ACIDIC": "#fee2e2", "NEAR_NEUTRAL": "#dbeafe", "ALKALINE": "#fef9c3" if ph_v >= 12.5 else "#dcfce7"}.get(pred_cls, "#f1f5f9")
    badge_fg = {"ACIDIC": "#a51c38", "NEAR_NEUTRAL": "#145a92", "ALKALINE": "#a16207" if ph_v >= 12.5 else "#15803d"}.get(pred_cls, "#0f172a")
    cls_vn = {"ACIDIC": "MÔI TRƯỜNG AXIT", "NEAR_NEUTRAL": "TRUNG TÍNH", "ALKALINE": "MÔI TRƯỜNG KIỀM"}.get(pred_cls, pred_cls)

    return f"""
    <div style="padding:12px 14px;border-radius:12px;background:#ffffff;border:1.5px solid #cbd5e1;box-shadow:0 4px 12px rgba(15,23,42,0.06);">
      <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:6px;margin-bottom:8px;">
        <span style="padding:3px 10px;border-radius:999px;background:{badge_bg};color:{badge_fg};font-weight:800;font-size:12px;">{cls_vn} ({pred_cls})</span>
        <span style="font-size:14px;font-weight:800;color:#0f172a;">pH dự đoán: <span style="color:{badge_fg};font-size:17px;">{ph_v:.2f}</span> <span style="font-size:12px;color:#64748b;">(Tin cậy {conf:.0%})</span></span>
      </div>
      <div style="position:relative;height:16px;border-radius:999px;background:{PH1_14_CSS_GRADIENT};margin:12px 0 6px 0;border:1px solid #94a3b8;">
        <div style="position:absolute;left:{pct:.1f}%;top:-5px;transform:translateX(-50%);width:6px;height:26px;background:#0f172a;border:2px solid #ffffff;border-radius:3px;box-shadow:0 2px 5px rgba(0,0,0,0.4);"></div>
      </div>
      <div style="display:flex;justify-content:space-between;font-size:11px;color:#475569;font-weight:600;margin-bottom:8px;">
        <span>pH 1 (Đỏ)</span><span>pH 4 (Chàm)</span><span>pH 7 (Xanh dương)</span><span>pH 11 (Rêu)</span><span>pH 14 (Vàng Au)</span>
      </div>
      <div style="display:flex;align-items:center;gap:12px;font-size:12px;color:#334155;border-top:1px solid #e2e8f0;padding-top:7px;">
        <span style="display:flex;align-items:center;gap:5px;"><i style="display:inline-block;width:14px;height:14px;border-radius:4px;background:{hex_base};border:1px solid #475569;"></i> Gốc t₀</span>
        <span>→</span>
        <span style="display:flex;align-items:center;gap:5px;"><i style="display:inline-block;width:14px;height:14px;border-radius:4px;background:{hex_sample};border:1px solid #475569;"></i> Mẫu đo ({hex_sample})</span>
      </div>
    </div>
    """


def process_and_store_event_image(db, storage, event_id, image_path, roi_spec, white_box=None, provenance="real_experimental"):
    bgr = load_bgr_image(image_path)
    feat = extract_patch_cielab(bgr, roi_spec, white_box=white_box)
    cal = load_calibration_profile()
    base_lab = tuple(cal["t0_blue"])
    de00 = compute_ciede2000((feat["L"], feat["a"], feat["b"]), base_lab)
    fid = f"CF-{uuid.uuid4().hex[:8].upper()}"
    with db.connect() as conn:
        _insert_color_feature_row(
            conn,
            fid,
            event_id,
            feat["L"],
            feat["a"],
            feat["b"],
            de00,
            json.dumps(roi_spec),
            provenance,
            utc_now_iso(),
        )
    return {"feature_id": fid, "L": feat["L"], "a": feat["a"], "b": feat["b"], "delta_e2000": de00, "base_lab": base_lab}


def calibrate_and_augment_from_refs(ref_files, db, storage, formula_group="G2+Ca"):
    paths = []
    extract_dir = Path("/content/CHROMAPATCH/data/ref_unpack")
    extract_dir.mkdir(parents=True, exist_ok=True)
    for f in ref_files:
        p = Path(str(f))
        if p.suffix.lower() == ".zip":
            with zipfile.ZipFile(p, "r") as zf:
                zf.extractall(extract_dir)
            for ext in ("*.jpg", "*.jpeg", "*.png", "*.webp"):
                paths.extend(sorted(extract_dir.rglob(ext)))
        else:
            paths.append(p)

    if len(paths) < 3:
        raise ValueError("Cần đủ 3 ảnh mốc gốc (t0 xanh dương, HCl 0.1M đỏ, NaOH 0.1M xanh ô-liu/vàng).")

    measured = []
    for p in paths[:6]:
        bgr = load_bgr_image(str(p))
        cx, cy, w, h, ang = auto_detect_oriented_roi_pct(bgr)
        feat = extract_patch_cielab(bgr, (cx, cy, w, h, ang, 5))
        measured.append({"path": p, "name": p.name, "L": feat["L"], "a": feat["a"], "b": feat["b"]})

    acid_item = max(measured, key=lambda x: x["a"])
    t0_item = min([m for m in measured if m is not acid_item] or measured, key=lambda x: x["b"])
    rem = [m for m in measured if m not in (acid_item, t0_item)] or measured
    base_item = max(rem, key=lambda x: x["b"] - 0.5 * x["a"])

    prof = {
        "scale_version": SCALE_VERSION,
        "t0_blue": [t0_item["L"], t0_item["a"], t0_item["b"]],
        "acid_red": [acid_item["L"], acid_item["a"], acid_item["b"]],
        "base_green": [base_item["L"], base_item["a"], base_item["b"]],
        "alkali_gold": [77.5, -1.5, 75.5],
        "files": {"t0": t0_item["name"], "acid": acid_item["name"], "base": base_item["name"]},
    }
    save_calibration_profile(prof)

    bid = db.get_or_create_default_batch(formula_group, "verified_reference")
    anchors = [
        ("REF-ACID-pH1", 1.0, prof["acid_red"], acid_item["path"]),
        ("REF-NEUT-pH7", 7.0, prof["t0_blue"], t0_item["path"]),
        ("REF-BASE-pH12", 12.0, prof["base_green"], base_item["path"]),
    ]
    for code, ph_v, lab_v, orig_p in anchors:
        sp = storage.save_uploaded_image(str(orig_p))
        pid = db.create_patch(bid, code, formula_group=formula_group, nominal_ph=ph_v, measured_ph=ph_v, provenance="verified_reference")
        eid = db.create_observation_event(pid, time_min=5.0, is_baseline=(ph_v == 7.0), observed_ph=ph_v, image_path=sp, provenance="verified_reference")
        de0 = compute_ciede2000(lab_v, prof["t0_blue"])
        with db.connect() as conn:
            _insert_color_feature_row(
                conn,
                f"CF-{uuid.uuid4().hex[:8].upper()}",
                eid,
                lab_v[0],
                lab_v[1],
                lab_v[2],
                de0,
                "[]",
                "verified_reference",
                utc_now_iso(),
            )

    rng = np.random.default_rng(42)
    created = 0
    for ph_grid, l_ref, a_ref, b_ref in _BASE_SPECTRUM_GRID:
        noisy = np.array([l_ref, a_ref, b_ref], dtype=np.float64) + rng.normal(0, [1.1, 1.3, 1.3])
        de_v = compute_ciede2000(noisy, prof["t0_blue"])
        pid = db.create_patch(
            bid,
            f"VIRT-pH{ph_grid:.2f}",
            formula_group=formula_group,
            nominal_ph=round(float(ph_grid), 2),
            measured_ph=round(float(ph_grid), 2),
            provenance="synthetic_titration",
        )
        eid = db.create_observation_event(
            pid,
            time_min=5.0,
            observed_ph=round(float(ph_grid), 2),
            provenance="synthetic_titration",
        )
        with db.connect() as conn:
            _insert_color_feature_row(
                conn,
                f"CF-{uuid.uuid4().hex[:8].upper()}",
                eid,
                round(float(noisy[0]), 2),
                round(float(noisy[1]), 2),
                round(float(noisy[2]), 2),
                de_v,
                "[]",
                "synthetic_titration",
                utc_now_iso(),
            )
        created += 1

    return {"profile": prof, "created_virtual": created}


def _insert_color_feature_row(conn, feature_id, event_id, L_val, a_val, b_val, de00_val, roi_json, provenance, created_at):
    cols = [r[1] for r in conn.execute("PRAGMA table_info(color_features)").fetchall()]
    if not cols:
        return
    mapping = {
        "feature_id": feature_id,
        "id": feature_id,
        "event_id": event_id,
        "lab_l": L_val,
        "L": L_val,
        "lab_a": a_val,
        "a": a_val,
        "lab_b": b_val,
        "b": b_val,
        "delta_e2000": de00_val,
        "de00": de00_val,
        "roi_json": roi_json,
        "roi_spec": roi_json,
        "provenance": provenance,
        "created_at": created_at,
        "updated_at": created_at,
    }
    vals = [mapping.get(c, None) for c in cols]
    placeholders = ", ".join(["?"] * len(cols))
    col_list = ", ".join(cols)
    conn.execute(f"INSERT INTO color_features ({col_list}) VALUES ({placeholders})", vals)


def _bgr_to_hex_and_color_id(bgr_pixel):
    b, g, r = [int(max(0, min(255, v))) for v in bgr_pixel[:3]]
    hex_code = f"#{r:02X}{g:02X}{b:02X}"
    lab_u8 = cv2.cvtColor(np.uint8([[[b, g, r]]]), cv2.COLOR_BGR2LAB)[0, 0]
    L_val = round(float(lab_u8[0]) * 100.0 / 255.0, 2)
    a_val = round(float(lab_u8[1]) - 128.0, 2)
    b_val = round(float(lab_u8[2]) - 128.0, 2)
    return f"CUI-{hex_code[1:]}", hex_code, (L_val, a_val, b_val)


def filter_reactive_gauze_pixels(gauze_bgr, ref_lab=None, reactive_ratio: float = 0.45):
    if gauze_bgr is None or getattr(gauze_bgr, "size", 0) == 0:
        return gauze_bgr

    small = cv2.resize(gauze_bgr, (min(160, gauze_bgr.shape[1]), min(160, gauze_bgr.shape[0])), interpolation=cv2.INTER_AREA)
    lab_img = cv2.cvtColor(small, cv2.COLOR_BGR2LAB).astype(np.float32)
    L_ch = lab_img[:, :, 0] * 100.0 / 255.0
    a_ch = lab_img[:, :, 1] - 128.0
    b_ch = lab_img[:, :, 2] - 128.0

    chroma = np.sqrt(a_ch ** 2 + b_ch ** 2)
    if ref_lab is not None:
        shift = np.sqrt(
            (L_ch - float(ref_lab[0])) ** 2
            + (a_ch - float(ref_lab[1])) ** 2
            + (b_ch - float(ref_lab[2])) ** 2
        )
        score = 0.75 * shift + 0.25 * chroma + np.maximum(0.0, -a_ch) * 0.45
    else:
        score = chroma

    flat_score = score.reshape(-1)
    flat_bgr = small.reshape(-1, 3).astype(np.float32)
    flat_L = L_ch.reshape(-1)
    non_glare_mask = flat_L < 88.0
    cand_score = np.where(non_glare_mask, flat_score, -1.0) if np.sum(non_glare_mask) >= max(20, int(0.2 * len(flat_score))) else flat_score

    k = max(12, min(len(cand_score), int(len(cand_score) * float(reactive_ratio))))
    top_idx = np.argpartition(cand_score, -k)[-k:]
    return flat_bgr[top_idx].reshape(-1, 1, 3).astype(np.uint8)


def extract_gauze_roi_and_color_id(bgr, roi_spec, roi_mode="CENTER_BOX", ref_lab=None):
    h, w = bgr.shape[:2]
    cx_p = float(roi_spec[0] if len(roi_spec) > 0 else 50.0)
    cy_p = float(roi_spec[1] if len(roi_spec) > 1 else 50.0)
    w_p = float(roi_spec[2] if len(roi_spec) > 2 else 16.0)
    h_p = float(roi_spec[3] if len(roi_spec) > 3 else 16.0)
    ang_d = float(roi_spec[4] if len(roi_spec) > 4 else 0.0)
    trim_box = roi_spec[6] if len(roi_spec) > 6 and roi_spec[6] else (0.0, 0.0, 100.0, 100.0)

    cx = (cx_p / 100.0) * w
    cy = (cy_p / 100.0) * h
    rw = max(12.0, (w_p / 100.0) * w)
    rh = max(12.0, (h_p / 100.0) * h)

    box = cv2.boxPoints(((cx, cy), (rw, rh), float(ang_d))).astype(np.float32)
    s = box.sum(axis=1)
    diff = np.diff(box, axis=1)
    ordered = np.array([box[np.argmin(s)], box[np.argmin(diff)], box[np.argmax(s)], box[np.argmax(diff)]], dtype=np.float32)
    out_w, out_h = max(24, int(round(rw))), max(24, int(round(rh)))
    dst = np.array([[0, 0], [out_w - 1, 0], [out_w - 1, out_h - 1], [0, out_h - 1]], dtype=np.float32)
    M = cv2.getPerspectiveTransform(ordered, dst)
    box_crop = cv2.warpPerspective(bgr, M, (out_w, out_h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    if box_crop.size == 0:
        box_crop = bgr[max(0, h // 4):max(1, 3 * h // 4), max(0, w // 4):max(1, 3 * w // 4)]

    tx1, ty1, tx2, ty2 = [float(v) for v in trim_box]
    ch, cw = box_crop.shape[:2]
    gx0 = max(0, min(cw - 1, int(cw * min(tx1, tx2) / 100.0)))
    gx1 = max(gx0 + 1, min(cw, int(cw * max(tx1, tx2) / 100.0)))
    gy0 = max(0, min(ch - 1, int(ch * min(ty1, ty2) / 100.0)))
    gy1 = max(gy0 + 1, min(ch, int(ch * max(ty1, ty2) / 100.0)))
    gauze = box_crop[gy0:gy1, gx0:gx1]
    if gauze.size == 0:
        gauze = box_crop

    gh, gw = gauze.shape[:2]
    mode_norm = "MAX_REACTION" if "MAX" in str(roi_mode).upper() else "CENTER_BOX"
    ref_L, ref_a, ref_b = (float(ref_lab[0]), float(ref_lab[1]), float(ref_lab[2])) if ref_lab is not None else (36.2, -3.5, -36.5)

    if mode_norm == "CENTER_BOX":
        mx0, mx1 = int(gw * 0.37), max(int(gw * 0.37) + 2, int(gw * 0.63))
        my0, my1 = int(gh * 0.37), max(int(gh * 0.37) + 2, int(gh * 0.63))
        sample_patch = gauze[my0:my1, mx0:mx1]
        if sample_patch.size == 0:
            sample_patch = gauze
        filtered_c = filter_reactive_gauze_pixels(sample_patch, ref_lab=(ref_L, ref_a, ref_b), reactive_ratio=0.28)
        mean_bgr = np.median(filtered_c.reshape(-1, 3), axis=0)
        picked_pt_pct = (50.0, 50.0)
        sub_box_pct = (37.0, 37.0, 63.0, 63.0)
    else:
        margin_x, margin_y = int(gw * 0.10), int(gh * 0.10)
        ix0, ix1 = margin_x, max(margin_x + 4, gw - margin_x)
        iy0, iy1 = margin_y, max(margin_y + 4, gh - margin_y)
        inner = gauze[iy0:iy1, ix0:ix1]
        if inner.size == 0:
            inner = gauze
            ix0, iy0, ix1, iy1 = 0, 0, gw, gh

        inner_lab = cv2.cvtColor(inner, cv2.COLOR_BGR2LAB).astype(np.float32)
        inner_L = inner_lab[:, :, 0] * 100.0 / 255.0
        inner_a = inner_lab[:, :, 1] - 128.0
        inner_b = inner_lab[:, :, 2] - 128.0

        ih_in, iw_in = inner.shape[:2]
        grid_n = 8
        best_score = -1e9
        best_bgr = None
        best_pt = (50.0, 50.0)
        best_box = (37.0, 37.0, 63.0, 63.0)

        for gy_i in range(grid_n):
            sy0 = int(ih_in * gy_i / grid_n)
            sy1 = max(sy0 + 2, int(ih_in * (gy_i + 1) / grid_n))
            for gx_i in range(grid_n):
                sx0 = int(iw_in * gx_i / grid_n)
                sx1 = max(sx0 + 2, int(iw_in * (gx_i + 1) / grid_n))
                cell_bgr = inner[sy0:sy1, sx0:sx1]
                if cell_bgr.size == 0:
                    continue
                cL = float(np.median(inner_L[sy0:sy1, sx0:sx1]))
                ca = float(np.median(inner_a[sy0:sy1, sx0:sx1]))
                cb = float(np.median(inner_b[sy0:sy1, sx0:sx1]))
                chroma = float((ca ** 2 + cb ** 2) ** 0.5)
                shift = float(((0.6 * (cL - ref_L)) ** 2 + (1.25 * (ca - ref_a)) ** 2 + (1.25 * (cb - ref_b)) ** 2) ** 0.5)
                glare_pen = 35.0 if (cL > 82.0 and chroma < 16.0) else 0.0
                score = 0.65 * shift + 0.55 * chroma - glare_pen
                if score > best_score:
                    best_score = score
                    best_bgr = np.median(cell_bgr.reshape(-1, 3), axis=0)
                    best_pt = (
                        round((ix0 + 0.5 * (sx0 + sx1)) / max(1.0, float(gw)) * 100.0, 1),
                        round((iy0 + 0.5 * (sy0 + sy1)) / max(1.0, float(gh)) * 100.0, 1),
                    )
                    best_box = (
                        round((ix0 + sx0) / max(1.0, float(gw)) * 100.0, 1),
                        round((iy0 + sy0) / max(1.0, float(gh)) * 100.0, 1),
                        round((ix0 + sx1) / max(1.0, float(gw)) * 100.0, 1),
                        round((iy0 + sy1) / max(1.0, float(gh)) * 100.0, 1),
                    )

        mean_bgr = best_bgr if best_bgr is not None else np.median(
            filter_reactive_gauze_pixels(inner, ref_lab=(ref_L, ref_a, ref_b), reactive_ratio=0.25).reshape(-1, 3),
            axis=0,
        )
        picked_pt_pct = best_pt
        sub_box_pct = best_box

    color_id, hex_code, lab_tuple = _bgr_to_hex_and_color_id(mean_bgr)
    return {
        "color_id": color_id,
        "hex_code": hex_code,
        "lab": lab_tuple,
        "roi_mode": mode_norm,
        "picked_pt_pct": picked_pt_pct,
        "sub_box_pct": sub_box_pct,
        "gauze_bgr": gauze,
    }


def blend_ph_with_color_memory(db, lab_tuple, algo_ph: float, formula_group: str = "G2"):
    matches = db.find_similar_color_memories(lab_tuple, formula_group=formula_group, top_k=3)
    if not matches:
        return round(float(algo_ph), 2), None, 0.0
    near = [m for m in matches if m["lab_dist"] < 18.0]
    if not near:
        return round(float(algo_ph), 2), matches[0], 0.0
    weights = [1.0 / (0.5 + m["lab_dist"] ** 1.5) for m in near]
    mem_ph = sum(w * m["confirmed_ph"] for w, m in zip(weights, near)) / sum(weights)
    closeness = max(0.0, min(1.0, 1.0 - (near[0]["lab_dist"] / 18.0)))
    alpha_mem = round(0.25 + 0.40 * closeness, 2)
    blended_ph = (1.0 - alpha_mem) * float(algo_ph) + alpha_mem * mem_ph
    return round(float(blended_ph), 2), near[0], alpha_mem


def rgb_to_cielab_tuple(rgb_tuple):
    r, g, b = [int(max(0, min(255, v))) for v in rgb_tuple[:3]]
    lab_u8 = cv2.cvtColor(np.uint8([[[b, g, r]]]), cv2.COLOR_BGR2LAB)[0, 0]
    return (
        round(float(lab_u8[0]) * 100.0 / 255.0, 2),
        round(float(lab_u8[1]) - 128.0, 2),
        round(float(lab_u8[2]) - 128.0, 2),
    )


def estimate_ph_from_clitoria_scale(lab_tuple):
    L0, a0, b0 = float(lab_tuple[0]), float(lab_tuple[1]), float(lab_tuple[2])
    scored = []
    for ph_val, rgb_v in CLITORIA_PH1_14_RGB.items():
        ref_l, ref_a, ref_b = rgb_to_cielab_tuple(rgb_v)
        dist = math.sqrt((L0 - ref_l) ** 2 + (a0 - ref_a) ** 2 + (b0 - ref_b) ** 2)
        scored.append((dist, float(ph_val)))
    scored.sort(key=lambda x: x[0])
    if scored[0][0] < 1e-6:
        return round(scored[0][1], 2), scored[0][0]
    top_n = scored[:3]
    weights = [1.0 / ((d + 1.5) ** 2) for d, _ in top_n]
    est_ph = sum(w * p for w, (_, p) in zip(weights, top_n)) / sum(weights)
    return round(float(max(1.0, min(14.0, est_ph))), 2), round(float(scored[0][0]), 2)


def estimate_ph_from_real_gauze_anchors(lab_tuple):
    L0, a0, b0 = float(lab_tuple[0]), float(lab_tuple[1]), float(lab_tuple[2])
    scored = []
    for label_s, ph_v, rgb_v in REAL_GAUZE_ANCHORS_RGB:
        rl, ra, rb = rgb_to_cielab_tuple(rgb_v)
        dist = math.sqrt((L0 - rl) ** 2 + (a0 - ra) ** 2 + (b0 - rb) ** 2)
        scored.append((dist, float(ph_v), label_s))
    scored.sort(key=lambda x: x[0])
    top2 = scored[:2]
    if top2[0][0] < 1e-6:
        return round(top2[0][1], 2), top2[0][2], round(top2[0][0], 2)
    w0 = 1.0 / ((top2[0][0] + 1.0) ** 2)
    w1 = 1.0 / ((top2[1][0] + 1.0) ** 2)
    est = (w0 * top2[0][1] + w1 * top2[1][1]) / (w0 + w1)
    return round(float(max(1.0, min(14.0, est))), 2), top2[0][2], round(float(top2[0][0]), 2)


def _extract_antiglare_lab_from_pil(pil_img, fallback_lab, lighting_mode="NORMAL_LIGHT"):
    try:
        if pil_img is None:
            L, a, b = float(fallback_lab[0]), float(fallback_lab[1]), float(fallback_lab[2])
        else:
            rgb = np.asarray(pil_img.convert("RGB"), dtype=np.uint8)
            if rgb.size == 0:
                L, a, b = float(fallback_lab[0]), float(fallback_lab[1]), float(fallback_lab[2])
            else:
                h, w = rgb.shape[:2]
                y0, y1 = int(h * 0.12), max(int(h * 0.88), int(h * 0.12) + 1)
                x0, x1 = int(w * 0.12), max(int(w * 0.88), int(w * 0.12) + 1)
                core = rgb[y0:y1, x0:x1] if (y1 > y0 and x1 > x0) else rgb

                lab_u8 = cv2.cvtColor(cv2.cvtColor(core, cv2.COLOR_RGB2BGR), cv2.COLOR_BGR2LAB).reshape(-1, 3).astype(np.float32)
                L_arr = lab_u8[:, 0] * (100.0 / 255.0)
                a_arr = lab_u8[:, 1] - 128.0
                b_arr = lab_u8[:, 2] - 128.0
                chroma = np.sqrt(a_arr * a_arr + b_arr * b_arr)

                non_glare = ~((L_arr > 74.0) & (chroma < 20.0))
                if np.count_nonzero(non_glare) >= max(25, int(0.15 * len(L_arr))):
                    L_arr, a_arr, b_arr, chroma = L_arr[non_glare], a_arr[non_glare], b_arr[non_glare], chroma[non_glare]

                if len(chroma) >= 20 and np.percentile(chroma, 75) > 16.0:
                    rich = chroma >= np.percentile(chroma, 40)
                    use_mask = rich if np.count_nonzero(rich) >= 15 else slice(None)
                    L, a, b = float(np.median(L_arr[use_mask])), float(np.median(a_arr[use_mask])), float(np.median(b_arr[use_mask]))
                else:
                    L, a, b = float(np.median(L_arr)), float(np.median(a_arr)), float(np.median(b_arr))

        if str(lighting_mode).upper() == "NORMAL_LIGHT":
            if L < 48.0:
                L = L + 0.12 * (48.0 - L)
            a *= 1.05
            b *= 1.05
        return (round(L, 2), round(a, 2), round(b, 2))
    except Exception:
        return fallback_lab


def _featurize_lab_vector(L, a, b):
    L, a, b = float(L), float(a), float(b)
    chroma = math.hypot(a, b)
    hue = math.atan2(b, a)
    return [
        1.0,
        L / 100.0,
        a / 60.0,
        b / 75.0,
        chroma / 75.0,
        math.sin(hue),
        math.cos(hue),
        (a * b) / 2000.0,
        a / (L + 10.0),
        b / (L + 10.0),
    ]




def collect_verified_training_samples(db):
    """Backward-compatible wrapper delegating to ph_ml_engine strict collector."""
    from .ph_ml_engine import collect_training_dataset
    return collect_training_dataset(db)


def retrain_incremental_ph_model(db, cal_path=None):
    from .ph_ml_engine import train_and_save_ph_model
    meta = train_and_save_ph_model(db, cal_path=cal_path or CAL_PATH)
    n_total = int(meta.get("n_experimental_samples", 0)) + len(EMPIRICAL_PH1_14_CONTROL_POINTS)
    mae = float(meta["cv_mae"]) if meta.get("cv_mae") is not None else 0.0
    return n_total, round(mae, 3)


def compute_comprehensive_ph_from_lab(
    lab_tuple,
    db=None,
    formula_group="G2+Ca",
    cropped_pil=None,
    lighting_mode="NORMAL_LIGHT",
    skip_pil_reextract=False,
    return_details=False,
    white_ref_rgb=None,
    auto_border_cal=False,
    **kwargs,
):
    from .ph_ml_engine import predict_ph_hybrid
    res = predict_ph_hybrid(
        lab_tuple=lab_tuple,
        db=db,
        formula_group=formula_group,
        lighting_mode=lighting_mode,
        cropped_pil=cropped_pil,
        white_ref_rgb=white_ref_rgb,
        auto_border_cal=auto_border_cal,
        skip_pil_reextract=skip_pil_reextract,
    )
    if return_details:
        return res
    return float(res["final_ph"]), str(res["band_label"]), round(float(res["best_de00"]), 2)


def _build_accurate_spectrum_html(
    ph_val,
    lab_tuple,
    band_label,
    lighting_mode="NORMAL_LIGHT",
    delta_lab=0.0,
    hybrid_details=None,
):
    from .ph_ml_engine import format_ph_range as _fmt_ph_range
    import html as _html
    det = hybrid_details if isinstance(hybrid_details, dict) else None
    ph_c = max(1.0, min(14.0, float(det["final_ph"] if det and det.get("final_ph") is not None else ph_val)))
    pct = ((ph_c - 1.0) / 13.0) * 100.0
    sample_hex = _lab_to_hex_safe(lab_tuple[0], lab_tuple[1], lab_tuple[2])
    conf_pct = int(det["confidence_pct"]) if det and det.get("confidence_pct") is not None else max(65, min(99, int(round(99.0 - 0.55 * float(delta_lab)))))
    de_show = float(det["best_de00"]) if det and det.get("best_de00") is not None else float(delta_lab)
    light_badge = "💡 Ánh sáng lý tưởng" if str(lighting_mode).upper() == "IDEAL_LIGHT" else "☀️ Ánh sáng thường"
    _roi_for_rng = det.get("roi_stats") if isinstance(det, dict) else None
    _ood_for_rng = bool(det.get("out_of_domain")) if isinstance(det, dict) else False
    _sig_for_rng = det.get("uncertainty_sigma") if isinstance(det, dict) else None
    _rng_info = _fmt_ph_range(ph_c, sigma=_sig_for_rng, lighting_mode=lighting_mode, roi_stats=_roi_for_rng, out_of_domain=_ood_for_rng) if (_roi_for_rng is not None or not (isinstance(det, dict) and isinstance(det.get("ph_range"), dict))) else det["ph_range"]
    _rng_expr = _html.escape(str(_rng_info.get("expr", "1 < x < 14")))
    _, accent = _ph_band_meta(ph_c)

    breakdown_html = ""
    warn_html = ""
    if det:
        prior_p = float(det.get("prior_ph", ph_c))
        res_d = float(det.get("residual_delta", 0.0))
        sig = float(det.get("uncertainty_sigma", 0.0))
        lo = float(det.get("ci_95_low", ph_c))
        hi = float(det.get("ci_95_high", ph_c))
        ai_sh = float(det.get("effective_ai_share_pct", 0.0))
        strat = _html.escape(str(det.get("strategy_used", "PRIOR_ONLY")))
        strat_bg = "#dcfce7" if "GPR" in strat or "KERNEL" in strat else "#e2e8f0"
        strat_fg = "#166534" if "GPR" in strat or "KERNEL" in strat else "#334155"
        nearest_txt = f" • ΔE mẫu gần nhất = {det['nearest_sample_de00']:.1f}" if det.get("nearest_sample_de00") is not None else ""
        roi_line = ""
        rs = det.get("roi_stats")
        if isinstance(rs, dict) and rs.get("n_pixels_valid"):
            roi_line = (
                f"<div style='font-size:11px;color:#475569;margin-top:4px;'>"
                f"ROI: <b>{int(rs['n_pixels_valid'])}</b> px hợp lệ • "
                f"Lóa đã lọc: <b>{float(rs.get('glare_ratio',0))*100:.1f}%</b> • "
                f"Đồng đều: <b>{_html.escape(str(rs.get('uniformity_flag','OK')))}</b> "
                f"(ΔE nội vùng {float(rs.get('intra_roi_de00_mean',0)):.2f})</div>"
            )
        breakdown_html = (
            f"<div style='margin:8px 0 10px 0;padding:8px 10px;border-radius:10px;background:#ffffff;border:1px solid #e2e8f0;'>"
            f"<div style='display:flex;flex-wrap:wrap;gap:6px;align-items:center;font-size:11.5px;color:#334155;'>"
            f"<span class='cp-hybrid-badge' style='background:{strat_bg};color:{strat_fg};'>{strat}</span>"
            f"<span>Nền PCHIP: <b>{prior_p:.2f}</b></span>"
            f"<span>• Hiệu chỉnh AI: <b>{res_d:+.2f}</b> (đóng góp {ai_sh:.0f}%)</span>"
            f"<span>• KTC 95%: <b>[{lo:.2f} – {hi:.2f}]</b> (±{sig:.2f})</span>"
            f"<span style='color:#64748b;'>{nearest_txt}</span>"
            f"</div>{roi_line}</div>"
        )
        warns = [str(w) for w in (det.get("warnings") or []) if w]
        if warns:
            li_html = "".join(f"<div>⚠️ {_html.escape(w)}</div>" for w in warns)
            warn_html = f"<div class='cp-hybrid-warn'>{li_html}</div>"

    return f"""
    <div class="cp-spec-card" style="padding:14px 16px;border-radius:12px;border:1px solid var(--border-color-primary,#cbd5e1);background:var(--background-fill-secondary,#f8fafc);">
      <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;margin-bottom:6px;flex-wrap:wrap;">
        <span style="font-size:12px;font-weight:700;letter-spacing:0.4px;color:{accent};">{_html.escape(str(band_label))}</span>
        <span style="font-size:11px;padding:2px 8px;border-radius:999px;background:rgba(59,130,246,0.12);color:var(--body-text-color,#1e293b);font-weight:600;">{light_badge}</span>
      </div>
      <div style="display:flex;align-items:baseline;gap:8px;margin-bottom:6px;flex-wrap:wrap;">
        <span style="font-size:15px;font-weight:600;color:var(--body-text-color,#334155);">Khoảng pH ước lượng:</span>
        <span style="font-size:25px;font-weight:800;color:{accent};font-family:ui-monospace,SFMono-Regular,Menlo,monospace;">{_rng_expr}</span>
        <span style="font-size:11.5px;color:#64748b;">(tâm gần đúng ~{ph_c:.1f})</span>
        <span style="font-size:12px;color:var(--body-text-color-subdued,#64748b);">(Độ tin cậy {conf_pct}% • ΔE00 = {de_show:.2f})</span>
      </div>
      {breakdown_html}
      <div style="position:relative;height:14px;border-radius:999px;background:{PH1_14_CSS_GRADIENT};box-shadow:inset 0 1px 3px rgba(0,0,0,0.28);margin:8px 4px 6px 4px;">
        <div style="position:absolute;left:calc({pct:.2f}% - 8px);top:-4px;width:16px;height:22px;border-radius:6px;background:#ffffff;border:3px solid {accent};box-shadow:0 2px 6px rgba(0,0,0,0.45);"></div>
      </div>
      <div style="display:flex;justify-content:space-between;font-size:11px;font-weight:600;color:var(--body-text-color-subdued,#64748b);margin-bottom:10px;padding:0 2px;">
        <span>pH 1 (Đỏ)</span>
        <span>pH 4 (Chàm)</span>
        <span>pH 7 (Xanh dương)</span>
        <span>pH 11 (Rêu)</span>
        <span>pH 14 (Vàng Au)</span>
      </div>
      <div style="display:flex;align-items:center;gap:8px;font-size:12px;color:var(--body-text-color,#334155);padding-top:6px;border-top:1px dashed var(--border-color-primary,#cbd5e1);">
        <span style="display:inline-block;width:14px;height:14px;border-radius:4px;background:#145a92;border:1px solid rgba(0,0,0,0.2);"></span>
        <span>Gốc t₀ (pH 7)</span>
        <span>→</span>
        <span style="display:inline-block;width:14px;height:14px;border-radius:4px;background:{sample_hex};border:1px solid rgba(0,0,0,0.25);"></span>
        <span><strong>Mẫu đo ({sample_hex})</strong></span>
      </div>
      {warn_html}
    </div>
    """


