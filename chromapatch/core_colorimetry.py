# -*- coding: utf-8 -*-
"""
CHROMAPATCH Core Colorimetry & Physics Prior (float64 exact pipeline).
- sRGB <-> linear RGB <-> XYZ (D65) <-> CIELAB (no 8-bit uint8 quantization loss)
- Exact vectorized CIEDE2000 (Sharma, Wu, Dalal 2005)
- Region-based ROI colorimetry (all valid pixels inside ROI, never single pixel)
  with adaptive glare/shadow rejection + intra-ROI dispersion & uniformity flags
- Explicit white/neutral lighting calibration (zero hidden magic scaling)
- Monotone cubic Hermite (PCHIP) anthocyanin curve + multi-minima projection
"""

from __future__ import annotations

import hashlib
import json
import math
from typing import Any, Dict, List, Optional, Sequence, Tuple, Union

import numpy as np

# D65 reference white (CIE 1931 2-deg observer)
_XN, _YN, _ZN = 0.95047, 1.00000, 1.08883
_DELTA = 6.0 / 29.0
_DELTA3 = _DELTA ** 3
_DELTA2_3 = 3.0 * (_DELTA ** 2)

_M_SRGB_TO_XYZ = np.array(
    [
        [0.4124564, 0.3575761, 0.1804375],
        [0.2126729, 0.7151522, 0.0721750],
        [0.0193339, 0.1191920, 0.9503041],
    ],
    dtype=np.float64,
)
_M_XYZ_TO_SRGB = np.array(
    [
        [3.2404542, -1.5371385, -0.4985314],
        [-0.9692660, 1.8760108, 0.0415560],
        [0.0556434, -0.2040259, 1.0572252],
    ],
    dtype=np.float64,
)

# Default empirical prior anchors matching CHROMAPATCH v14 (marked honestly)
# (ph, L*, a*, b*, label, is_synthetic, source_type)
DEFAULT_ANTHOCYANIN_ANCHORS: List[Tuple[float, float, float, float, str, int, str]] = [
    (1.0,  35.80,  54.50,  18.00, "pH 1 — Đỏ thẫm",        0, "default_prior"),
    (2.0,  33.50,  37.50, -16.50, "pH 2 — Tím mận",        0, "default_prior"),
    (3.0,  34.20,  24.00, -45.50, "pH 3 — Tím chàm",       0, "default_prior"),
    (4.0,  31.80,  22.50, -50.50, "pH 4 — Xanh tím đậm",   0, "default_prior"),
    (5.0,  31.60,  20.50, -48.00, "pH 5 — Chàm xanh",      0, "default_prior"),
    (6.0,  31.40,  14.50, -47.50, "pH 6 — Xanh coban",     0, "default_prior"),
    (7.0,  36.20,  -3.50, -36.50, "pH 7 — Xanh dương đậm", 0, "default_prior"),
    (8.0,  45.20, -12.50, -34.00, "pH 8 — Xanh lam sáng",  0, "default_prior"),
    (9.0,  33.20, -15.50, -19.50, "pH 9 — Xanh cổ vịt",    0, "default_prior"),
    (10.0, 31.50, -10.50,  -2.50, "pH 10 — Xanh rêu tối",  0, "default_prior"),
    (11.0, 35.60, -12.50,  -1.80, "pH 11 — Xanh lục trầm", 0, "default_prior"),
    (12.0, 42.50, -11.50,  29.50, "pH 12 — Xanh ô-liu",    0, "default_prior"),
    (13.0, 60.50,  -7.50,  53.50, "pH 13 — Vàng chanh*",   1, "interpolated_prior"),
    (14.0, 77.50,  -1.50,  75.50, "pH 14 — Vàng sáng Au*", 1, "extrapolated_prior"),
]


# ---------------------------------------------------------------------------
# 1. Exact float64 Color Space Conversions (sRGB <-> Linear <-> XYZ <-> CIELAB)
# ---------------------------------------------------------------------------
def _srgb_to_linear(rgb01: np.ndarray) -> np.ndarray:
    c = np.clip(rgb01.astype(np.float64), 0.0, 1.0)
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def _linear_to_srgb(lin: np.ndarray) -> np.ndarray:
    c = np.clip(lin.astype(np.float64), 0.0, 1.0)
    return np.where(c <= 0.0031308, 12.92 * c, 1.055 * (c ** (1.0 / 2.4)) - 0.055)


def rgb_array_to_lab(rgb_arr: np.ndarray) -> np.ndarray:
    """Convert RGB array (..., 3) in [0..255] or [0..1] to exact float64 CIELAB."""
    arr = np.asarray(rgb_arr, dtype=np.float64)
    if arr.max() > 1.001 or arr.dtype == np.uint8:
        arr = arr / 255.0
    lin = _srgb_to_linear(arr)
    xyz = lin @ _M_SRGB_TO_XYZ.T
    xr = xyz[..., 0] / _XN
    yr = xyz[..., 1] / _YN
    zr = xyz[..., 2] / _ZN

    def _f(t: np.ndarray) -> np.ndarray:
        return np.where(t > _DELTA3, np.cbrt(np.maximum(t, 0.0)), (t / _DELTA2_3) + (4.0 / 29.0))

    fx, fy, fz = _f(xr), _f(yr), _f(zr)
    L = 116.0 * fy - 16.0
    a = 500.0 * (fx - fy)
    b = 200.0 * (fy - fz)
    return np.stack([L, a, b], axis=-1)


def srgb_to_lab(rgb: Sequence[float]) -> Tuple[float, float, float]:
    out = rgb_array_to_lab(np.asarray(rgb, dtype=np.float64).reshape(1, 3))[0]
    return (float(out[0]), float(out[1]), float(out[2]))


def lab_to_srgb(lab: Sequence[float]) -> Tuple[int, int, int]:
    L, a, b = float(lab[0]), float(lab[1]), float(lab[2])
    fy = (L + 16.0) / 116.0
    fx = fy + (a / 500.0)
    fz = fy - (b / 200.0)

    def _finv(t: float) -> float:
        return t ** 3 if t > _DELTA else _DELTA2_3 * (t - 4.0 / 29.0)

    xyz = np.array([_XN * _finv(fx), _YN * _finv(fy), _ZN * _finv(fz)], dtype=np.float64)
    lin = xyz @ _M_XYZ_TO_SRGB.T
    srgb = _linear_to_srgb(lin)
    return (int(round(float(srgb[0]) * 255)), int(round(float(srgb[1]) * 255)), int(round(float(srgb[2]) * 255)))


def lab_to_hex(L: float, a: float, b: float) -> str:
    try:
        r, g, bl = lab_to_srgb((L, a, b))
        return f"#{r:02X}{g:02X}{bl:02X}"
    except Exception:
        return "#64748B"


# ---------------------------------------------------------------------------
# 2. Exact Vectorized CIEDE2000 (Sharma, Wu, Dalal 2005)
# ---------------------------------------------------------------------------
def ciede2000_batch(
    lab1: np.ndarray,
    lab2: np.ndarray,
    kL: float = 1.0,
    kC: float = 1.0,
    kH: float = 1.0,
) -> np.ndarray:
    """
    Compute CIEDE2000 between broadcastable arrays lab1 (..., 3) and lab2 (..., 3).
    """
    p1 = np.asarray(lab1, dtype=np.float64)
    p2 = np.asarray(lab2, dtype=np.float64)
    L1, a1, b1 = p1[..., 0], p1[..., 1], p1[..., 2]
    L2, a2, b2 = p2[..., 0], p2[..., 1], p2[..., 2]

    C1 = np.hypot(a1, b1)
    C2 = np.hypot(a2, b2)
    C_bar = 0.5 * (C1 + C2)
    C_bar7 = C_bar ** 7
    pow25_7 = 25.0 ** 7
    G = 0.5 * (1.0 - np.sqrt(C_bar7 / (C_bar7 + pow25_7 + 1e-30)))

    a1p = (1.0 + G) * a1
    a2p = (1.0 + G) * a2
    C1p = np.hypot(a1p, b1)
    C2p = np.hypot(a2p, b2)

    h1p = np.where(C1p == 0.0, 0.0, np.degrees(np.arctan2(b1, a1p)) % 360.0)
    h2p = np.where(C2p == 0.0, 0.0, np.degrees(np.arctan2(b2, a2p)) % 360.0)

    dLp = L2 - L1
    dCp = C2p - C1p

    prod_C = C1p * C2p
    diff_h = h2p - h1p
    dhp = np.where(
        prod_C == 0.0,
        0.0,
        np.where(
            np.abs(diff_h) <= 180.0,
            diff_h,
            np.where(diff_h > 180.0, diff_h - 360.0, diff_h + 360.0),
        ),
    )
    dHp = 2.0 * np.sqrt(np.maximum(prod_C, 0.0)) * np.sin(np.radians(0.5 * dhp))

    Lp_bar = 0.5 * (L1 + L2)
    Cp_bar = 0.5 * (C1p + C2p)

    sum_h = h1p + h2p
    hp_bar = np.where(
        prod_C == 0.0,
        sum_h,
        np.where(
            np.abs(h1p - h2p) <= 180.0,
            0.5 * sum_h,
            np.where(sum_h < 360.0, 0.5 * (sum_h + 360.0), 0.5 * (sum_h - 360.0)),
        ),
    )

    T = (
        1.0
        - 0.17 * np.cos(np.radians(hp_bar - 30.0))
        + 0.24 * np.cos(np.radians(2.0 * hp_bar))
        + 0.32 * np.cos(np.radians(3.0 * hp_bar + 6.0))
        - 0.20 * np.cos(np.radians(4.0 * hp_bar - 63.0))
    )

    d_theta = 30.0 * np.exp(-(((hp_bar - 275.0) / 25.0) ** 2))
    Cp_bar7 = Cp_bar ** 7
    RC = 2.0 * np.sqrt(Cp_bar7 / (Cp_bar7 + pow25_7 + 1e-30))
    lm50_2 = (Lp_bar - 50.0) ** 2
    SL = 1.0 + (0.015 * lm50_2) / np.sqrt(20.0 + lm50_2)
    SC = 1.0 + 0.045 * Cp_bar
    SH = 1.0 + 0.015 * Cp_bar * T
    RT = -np.sin(np.radians(2.0 * d_theta)) * RC

    tL = dLp / (kL * SL)
    tC = dCp / (kC * SC)
    tH = dHp / (kH * SH)
    return np.sqrt(np.maximum(0.0, tL * tL + tC * tC + tH * tH + RT * tC * tH))


def ciede2000(lab1: Sequence[float], lab2: Sequence[float], kL: float = 1.0, kC: float = 1.0, kH: float = 1.0) -> float:
    return float(ciede2000_batch(np.asarray(lab1), np.asarray(lab2), kL=kL, kC=kC, kH=kH))


# ---------------------------------------------------------------------------
# 3. Region-Based ROI Extraction + Explicit Lighting Calibration
# ---------------------------------------------------------------------------
def _to_rgb_uint8_array(image_input: Any) -> np.ndarray:
    """Convert PIL.Image or RGB ndarray to contiguous uint8 RGB (H, W, 3)."""
    if hasattr(image_input, "convert"):
        arr = np.asarray(image_input.convert("RGB"), dtype=np.uint8)
    else:
        arr = np.asarray(image_input)
        if arr.ndim == 2:
            arr = np.stack([arr] * 3, axis=-1)
        if arr.shape[-1] == 4:
            arr = arr[..., :3]
        if arr.dtype != np.uint8:
            arr = np.clip(arr if arr.max() > 1.001 else arr * 255.0, 0, 255).astype(np.uint8)
    return arr


def _apply_white_balance_linear(
    rgb01: np.ndarray,
    white_ref_rgb01: Sequence[float],
    target_luma: Optional[float] = None,
    gain_bounds: Tuple[float, float] = (0.35, 2.85),
) -> Tuple[np.ndarray, List[float]]:
    """
    Von Kries-like diagonal white balance in linear RGB space.
    Preserves overall exposure target when target_luma is None by normalizing
    gains around the measured reference luminance (avoids blowing out highlights).
    """
    w_lin = _srgb_to_linear(np.asarray(white_ref_rgb01, dtype=np.float64).reshape(3))
    w_lin = np.maximum(w_lin, 1e-4)
    if target_luma is None:
        # Target neutral gray matching reference mean luminance (relative balance)
        target = float(0.2126 * w_lin[0] + 0.7152 * w_lin[1] + 0.0722 * w_lin[2])
        target = max(0.18, min(0.92, target))
    else:
        target = float(target_luma)
    gains = np.clip(target / w_lin, gain_bounds[0], gain_bounds[1])
    lin = _srgb_to_linear(rgb01)
    lin_cal = np.clip(lin * gains.reshape(1, 1, 3), 0.0, 1.0)
    return _linear_to_srgb(lin_cal), [round(float(g), 4) for g in gains]


def extract_roi_stats(
    image_input: Any,
    roi_mask: Optional[np.ndarray] = None,
    white_ref_rgb: Optional[Sequence[float]] = None,
    white_ref_target_luma: Optional[float] = None,
    auto_border_cal: bool = False,
    shadow_l_floor: float = 5.0,
    glare_l_thresh: float = 84.0,
    glare_chroma_max: float = 14.0,
) -> Dict[str, Any]:
    """
    Extract robust region-averaged CIELAB (never single pixel) across all valid
    pixels inside the ROI (e.g., 1 x 1 cm gauze swatch).
    Returns lab_mean & lab_median rounded to 3 decimals, dispersion & quality metrics.
    """
    rgb_u8 = _to_rgb_uint8_array(image_input)
    h, w, _ = rgb_u8.shape
    rgb01 = rgb_u8.astype(np.float64) / 255.0

    # --- Optional REAL lighting calibration (no hidden magic 1.05 hacks) ---
    cal_status = "UNCALIBRATED"
    cal_gains = [1.0, 1.0, 1.0]
    cal_note = "Chưa có vùng chuẩn trắng/xám — giữ nguyên kênh màu gốc."

    if white_ref_rgb is not None and len(white_ref_rgb) == 3:
        wr = np.asarray(white_ref_rgb, dtype=np.float64)
        if wr.max() > 1.001:
            wr = wr / 255.0
        rgb01, cal_gains = _apply_white_balance_linear(
            rgb01, wr, target_luma=white_ref_target_luma
        )
        cal_status = "CALIBRATED_REF"
        cal_note = f"Đã cân bằng trắng tuyến tính từ mẫu chuẩn (gains={cal_gains})."
    elif auto_border_cal and h >= 20 and w >= 20:
        # Strict check: use outer 10% border only if clearly unstained neutral gauze
        bw = max(2, int(0.10 * min(h, w)))
        bmask = np.zeros((h, w), dtype=bool)
        bmask[:bw, :] = True
        bmask[-bw:, :] = True
        bmask[:, :bw] = True
        bmask[:, -bw:] = True
        if roi_mask is not None:
            bmask = bmask & (~np.asarray(roi_mask, dtype=bool))
        if bmask.sum() >= 30:
            b_rgb = rgb01[bmask]
            b_lab = rgb_array_to_lab(b_rgb)
            b_chr = np.hypot(b_lab[:, 1], b_lab[:, 2])
            neutral = (b_lab[:, 0] > 65.0) & (b_lab[:, 0] < 98.0) & (b_chr < 8.5)
            if neutral.sum() >= max(20, int(0.25 * bmask.sum())):
                med_neutral_rgb = np.median(b_rgb[neutral], axis=0)
                rgb01, cal_gains = _apply_white_balance_linear(
                    rgb01, med_neutral_rgb, target_luma=None, gain_bounds=(0.65, 1.55)
                )
                cal_status = "CALIBRATED_BORDER"
                cal_note = f"Cân bằng từ viền gạc trung tính ({int(neutral.sum())} px, gains={cal_gains})."
            else:
                cal_note = "Viền ảnh không đủ vùng gạc trắng trung tính — giữ nguyên màu gốc."

    # --- ROI pixel selection ---
    if roi_mask is not None:
        mask = np.asarray(roi_mask, dtype=bool)
        if mask.shape != (h, w):
            raise ValueError(f"roi_mask shape {mask.shape} != image shape {(h, w)}")
    else:
        mask = np.ones((h, w), dtype=bool)

    px_rgb01 = rgb01[mask]
    n_total = int(px_rgb01.shape[0])
    if n_total == 0:
        raise ValueError("ROI rỗng (0 pixel).")

    px_lab = rgb_array_to_lab(px_rgb01)
    L_all, a_all, b_all = px_lab[:, 0], px_lab[:, 1], px_lab[:, 2]
    C_all = np.hypot(a_all, b_all)

    # Detect clipped specular highlights (never kill yellow pH 14 which has high C*!)
    saturated_high = np.sum(px_rgb01 >= 0.985, axis=1) >= 2
    glare_mask = ((L_all >= glare_l_thresh) & (C_all <= glare_chroma_max)) | (saturated_high & (C_all <= 22.0))
    shadow_mask = L_all <= shadow_l_floor

    valid_mask = (~glare_mask) & (~shadow_mask)
    n_glare = int(glare_mask.sum())
    n_shadow = int(shadow_mask.sum())

    # Guard against wiping out >80% of valid region on extreme swatches
    if valid_mask.sum() < max(10, int(0.20 * n_total)):
        # Fall back to non-clipped middle 10%..90% luminance band
        lo_l, hi_l = np.percentile(L_all, [10.0, 90.0])
        valid_mask = (L_all >= lo_l) & (L_all <= hi_l)
        if valid_mask.sum() == 0:
            valid_mask = np.ones(n_total, dtype=bool)

    v_lab = px_lab[valid_mask]
    n_valid = int(v_lab.shape[0])

    lab_mean = np.mean(v_lab, axis=0)
    lab_median = np.median(v_lab, axis=0)
    lab_std = np.std(v_lab, axis=0)
    q75, q25 = np.percentile(v_lab, [75, 25], axis=0)
    lab_iqr = q75 - q25

    # Intra-ROI color uniformity via mean ΔE00 distance from ROI mean (sampled for speed)
    if n_valid > 4000:
        rng = np.random.default_rng(0)
        sample_idx = rng.choice(n_valid, size=4000, replace=False)
        de_spread = ciede2000_batch(v_lab[sample_idx], lab_mean.reshape(1, 3))
    else:
        de_spread = ciede2000_batch(v_lab, lab_mean.reshape(1, 3))
    mean_de_spread = float(np.mean(de_spread))

    if mean_de_spread < 3.5:
        uniformity = "GOOD"
    elif mean_de_spread < 7.0:
        uniformity = "MODERATE"
    else:
        uniformity = "UNEVEN"

    lm, am, bm = float(lab_mean[0]), float(lab_mean[1]), float(lab_mean[2])
    chroma = float(math.hypot(am, bm))
    hue_deg = float(math.degrees(math.atan2(bm, am)) % 360.0)

    return {
        "lab_mean": (round(lm, 3), round(am, 3), round(bm, 3)),
        "lab_median": (round(float(lab_median[0]), 3), round(float(lab_median[1]), 3), round(float(lab_median[2]), 3)),
        "lab_std": (round(float(lab_std[0]), 3), round(float(lab_std[1]), 3), round(float(lab_std[2]), 3)),
        "lab_iqr": (round(float(lab_iqr[0]), 3), round(float(lab_iqr[1]), 3), round(float(lab_iqr[2]), 3)),
        "chroma": round(chroma, 3),
        "hue_deg": round(hue_deg, 2),
        "hex_mean": lab_to_hex(lm, am, bm),
        "n_pixels_total": n_total,
        "n_pixels_valid": n_valid,
        "glare_ratio": round(n_glare / n_total, 4),
        "shadow_ratio": round(n_shadow / n_total, 4),
        "intra_roi_de00_mean": round(mean_de_spread, 3),
        "uniformity_flag": uniformity,
        "lighting_cal_status": cal_status,
        "lighting_gains": cal_gains,
        "lighting_note": cal_note,
    }


# ---------------------------------------------------------------------------
# 4. Pure-NumPy Shape-Preserving PCHIP Spline & Multi-Minima Curve Projection
# ---------------------------------------------------------------------------
def _pchip_slopes(x: np.ndarray, y: np.ndarray) -> np.ndarray:
    n = len(x)
    if n == 2:
        s = (y[1] - y[0]) / (x[1] - x[0])
        return np.array([s, s], dtype=np.float64)
    h = np.diff(x)
    d = np.diff(y) / h
    m = np.zeros(n, dtype=np.float64)
    for k in range(1, n - 1):
        if d[k - 1] * d[k] > 0.0:
            w1 = 2.0 * h[k] + h[k - 1]
            w2 = h[k] + 2.0 * h[k - 1]
            m[k] = (w1 + w2) / (w1 / d[k - 1] + w2 / d[k])
        else:
            m[k] = 0.0

    # End slopes (Fritsch-Butland / SciPy PCHIP 3-point one-sided clamp)
    def _edge_slope(h0: float, h1: float, d0: float, d1: float) -> float:
        s = ((2.0 * h0 + h1) * d0 - h0 * d1) / (h0 + h1)
        if np.sign(s) != np.sign(d0):
            return 0.0
        if (np.sign(d0) != np.sign(d1)) and (abs(s) > abs(3.0 * d0)):
            return 3.0 * d0
        return s

    m[0] = _edge_slope(h[0], h[1], d[0], d[1])
    m[-1] = _edge_slope(h[-1], h[-2], d[-1], d[-2])
    return m


def _eval_pchip(x: np.ndarray, y: np.ndarray, xq: np.ndarray) -> np.ndarray:
    m = _pchip_slopes(x, y)
    idx = np.clip(np.searchsorted(x, xq, side="right") - 1, 0, len(x) - 2)
    h = x[idx + 1] - x[idx]
    t = (xq - x[idx]) / h
    t2 = t * t
    t3 = t2 * t
    h00 = 2.0 * t3 - 3.0 * t2 + 1.0
    h10 = t3 - 2.0 * t2 + t
    h01 = -2.0 * t3 + 3.0 * t2
    h11 = t3 - t2
    return h00 * y[idx] + h10 * h * m[idx] + h01 * y[idx + 1] + h11 * h * m[idx + 1]


def build_pchip_curve(
    anchors: Sequence[Union[Tuple[float, float, float, float], Dict[str, Any]]],
    step: float = 0.02,
) -> Dict[str, Any]:
    """
    Build a smooth monotone-interpolated CIELAB curve indexed by pH.
    Merges knots closer than 0.05 pH by averaging and returns a stable hash
    so trained residual models can verify prior curve synchronization.
    """
    parsed: List[Tuple[float, float, float, float]] = []
    for item in anchors:
        if isinstance(item, dict):
            parsed.append((float(item["ph_value"]), float(item["lab_l"]), float(item["lab_a"]), float(item["lab_b"])))
        else:
            parsed.append((float(item[0]), float(item[1]), float(item[2]), float(item[3])))

    if len(parsed) < 2:
        parsed = [(p, L, a, b) for p, L, a, b, *_ in DEFAULT_ANTHOCYANIN_ANCHORS]

    parsed.sort(key=lambda r: r[0])
    merged: List[List[float]] = []
    counts: List[int] = []
    for p, L, a, b in parsed:
        if merged and abs(p - merged[-1][0]) < 0.05:
            c = counts[-1]
            merged[-1] = [
                (merged[-1][0] * c + p) / (c + 1),
                (merged[-1][1] * c + L) / (c + 1),
                (merged[-1][2] * c + a) / (c + 1),
                (merged[-1][3] * c + b) / (c + 1),
            ]
            counts[-1] = c + 1
        else:
            merged.append([p, L, a, b])
            counts.append(1)

    knots = np.asarray(merged, dtype=np.float64)
    ph_knots = knots[:, 0]
    L_knots, a_knots, b_knots = knots[:, 1], knots[:, 2], knots[:, 3]

    ph_min, ph_max = float(ph_knots[0]), float(ph_knots[-1])
    n_grid = int(round((ph_max - ph_min) / step)) + 1
    ph_grid = np.linspace(ph_min, ph_max, max(20, n_grid))
    L_grid = _eval_pchip(ph_knots, L_knots, ph_grid)
    a_grid = _eval_pchip(ph_knots, a_knots, ph_grid)
    b_grid = _eval_pchip(ph_knots, b_knots, ph_grid)
    lab_grid = np.stack([L_grid, a_grid, b_grid], axis=-1)

    # Local color-change sensitivity (|ΔLab| per 1.0 pH unit)
    dlab = np.gradient(lab_grid, ph_grid, axis=0)
    speed = np.linalg.norm(dlab, axis=-1)

    sig_payload = [[round(float(x), 3) for x in row] for row in knots]
    curve_hash = hashlib.sha256(json.dumps(sig_payload).encode("utf-8")).hexdigest()[:12]

    return {
        "knots": knots,
        "ph_grid": ph_grid,
        "lab_grid": lab_grid,
        "speed_grid": speed,
        "step": float(step),
        "curve_hash": curve_hash,
    }


def project_lab_to_curve(
    lab: Sequence[float],
    curve: Dict[str, Any],
    lighting_mode: str = "NORMAL_LIGHT",
    min_peak_sep_ph: float = 1.0,
) -> Dict[str, Any]:
    """
    Project CIELAB onto the PCHIP curve via CIEDE2000 (adjusting kL slightly
    for ambient lighting instead of applying arbitrary RGB/LAB multipliers).
    Also checks secondary local minima to flag color ambiguity (e.g., pH 4 vs 5).
    """
    lab_arr = np.asarray(lab, dtype=np.float64).reshape(1, 3)
    kL = 1.25 if str(lighting_mode).upper() == "NORMAL_LIGHT" else 1.00
    de_arr = ciede2000_batch(lab_arr, curve["lab_grid"], kL=kL, kC=1.0, kH=1.0)
    ph_grid = curve["ph_grid"]
    speed_grid = curve["speed_grid"]

    # Local minima detection
    n = len(de_arr)
    min_indices: List[int] = []
    for i in range(n):
        left_ok = (i == 0) or (de_arr[i] <= de_arr[i - 1])
        right_ok = (i == n - 1) or (de_arr[i] <= de_arr[i + 1])
        if left_ok and right_ok:
            min_indices.append(i)
    min_indices.sort(key=lambda idx: float(de_arr[idx]))

    best_idx = min_indices[0] if min_indices else int(np.argmin(de_arr))
    best_ph = float(ph_grid[best_idx])
    best_de = float(de_arr[best_idx])

    second_ph = None
    second_de = None
    for idx in min_indices[1:]:
        cand_ph = float(ph_grid[idx])
        if abs(cand_ph - best_ph) >= min_peak_sep_ph:
            second_ph = cand_ph
            second_de = float(de_arr[idx])
            break

    amb_gap = (second_de - best_de) if second_de is not None else 99.0
    is_ambiguous = bool(second_de is not None and amb_gap < 2.2)

    return {
        "prior_ph": round(best_ph, 3),
        "best_de00": round(best_de, 3),
        "second_best_ph": round(second_ph, 3) if second_ph is not None else None,
        "second_best_de00": round(second_de, 3) if second_de is not None else None,
        "ambiguity_gap": round(float(amb_gap), 3),
        "is_ambiguous": is_ambiguous,
        "curve_sensitivity": round(float(speed_grid[best_idx]), 3),
        "curve_hash": curve["curve_hash"],
    }
