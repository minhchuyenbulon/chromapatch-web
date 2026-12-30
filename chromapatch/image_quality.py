import cv2
import numpy as np
from PIL import Image, ImageDraw


def load_bgr_image(image_path: str) -> np.ndarray:
    data = np.fromfile(str(image_path), dtype=np.uint8)
    bgr = cv2.imdecode(data, cv2.IMREAD_COLOR)
    if bgr is None:
        raise ValueError(f"Không thể đọc tệp ảnh: {image_path}")
    return bgr


def assess_image_quality(bgr: np.ndarray) -> dict:
    gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
    sharpness = round(float(cv2.Laplacian(gray, cv2.CV_64F).var()), 1)
    glare_pct = round(float((gray > 248).mean() * 100.0), 2)
    status = "Tốt"
    if sharpness < 45:
        status = "Cảnh báo: Ảnh hơi mờ"
    elif glare_pct > 12.0:
        status = "Cảnh báo: Chói sáng mạnh"
    return {"sharpness": sharpness, "glare_pct": glare_pct, "status": status}


def _order_quad_points(pts: np.ndarray) -> np.ndarray:
    rect = np.zeros((4, 2), dtype=np.float32)
    s = pts.sum(axis=1)
    rect[0] = pts[np.argmin(s)]
    rect[2] = pts[np.argmax(s)]
    diff = np.diff(pts, axis=1)
    rect[1] = pts[np.argmin(diff)]
    rect[3] = pts[np.argmax(diff)]
    return rect


def _apply_trim_box(bgr_img: np.ndarray, trim_box=None) -> np.ndarray:
    if trim_box is None or bgr_img is None or bgr_img.size == 0:
        return bgr_img
    tx1, ty1, tx2, ty2 = [float(v) for v in trim_box]
    tx1 = max(0.0, min(90.0, tx1))
    ty1 = max(0.0, min(90.0, ty1))
    tx2 = max(tx1 + 10.0, min(100.0, tx2))
    ty2 = max(ty1 + 10.0, min(100.0, ty2))
    h, w = bgr_img.shape[:2]
    x1 = int(round(w * tx1 / 100.0))
    y1 = int(round(h * ty1 / 100.0))
    x2 = max(x1 + 4, int(round(w * tx2 / 100.0)))
    y2 = max(y1 + 4, int(round(h * ty2 / 100.0)))
    return bgr_img[y1:y2, x1:x2]


def extract_oriented_roi_patch(
    bgr: np.ndarray,
    cx_pct: float,
    cy_pct: float,
    w_pct: float,
    h_pct: float,
    angle_deg: float = 0.0,
    trim_box=None,
) -> np.ndarray:
    ih, iw = bgr.shape[:2]
    cx = float(np.clip(cx_pct, 2.0, 98.0)) / 100.0 * iw
    cy = float(np.clip(cy_pct, 2.0, 98.0)) / 100.0 * ih
    rw = max(12.0, float(np.clip(w_pct, 3.0, 96.0)) / 100.0 * iw)
    rh = max(12.0, float(np.clip(h_pct, 3.0, 96.0)) / 100.0 * ih)

    rect = ((cx, cy), (rw, rh), float(angle_deg))
    box = cv2.boxPoints(rect).astype(np.float32)
    ordered = _order_quad_points(box)

    out_w = max(24, int(round(rw)))
    out_h = max(24, int(round(rh)))
    dst = np.array(
        [[0, 0], [out_w - 1, 0], [out_w - 1, out_h - 1], [0, out_h - 1]],
        dtype=np.float32,
    )
    M = cv2.getPerspectiveTransform(ordered, dst)
    warped = cv2.warpPerspective(bgr, M, (out_w, out_h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    return _apply_trim_box(warped, trim_box=trim_box)


def auto_detect_oriented_roi_pct(bgr: np.ndarray):
    ih, iw = bgr.shape[:2]
    hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)
    s_ch = hsv[:, :, 1]
    v_ch = hsv[:, :, 2]

    mask = ((s_ch > 55) & (v_ch > 28) & (v_ch < 245)).astype(np.uint8) * 255
    k = cv2.getStructuringElement(cv2.MORPH_RECT, (7, 7))
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, k, iterations=2)
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, k, iterations=1)

    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    best_rect = None
    best_score = -1.0
    img_area = float(ih * iw)

    for cnt in contours:
        area = cv2.contourArea(cnt)
        if area < img_area * 0.0025 or area > img_area * 0.40:
            continue
        rect = cv2.minAreaRect(cnt)
        (rcx, rcy), (rw, rh), rang = rect
        if rw < 10 or rh < 10:
            continue
        aspect = max(rw, rh) / max(1.0, min(rw, rh))
        if aspect > 2.0:
            continue
        dist_center = np.hypot((rcx - iw * 0.5) / iw, (rcy - ih * 0.5) / ih)
        center_bonus = max(0.15, 1.35 - dist_center * 1.6)
        score = area * center_bonus
        if score > best_score:
            best_score = score
            best_rect = rect

    if best_rect is None:
        return 50.0, 50.0, 16.0, 16.0, 0.0

    (rcx, rcy), (rw, rh), rang = best_rect
    rw *= 0.85
    rh *= 0.85
    if rang < -45.0:
        rang += 90.0
        rw, rh = rh, rw

    cx_p = round(float(np.clip(rcx / iw * 100.0, 5.0, 95.0)), 1)
    cy_p = round(float(np.clip(rcy / ih * 100.0, 5.0, 95.0)), 1)
    w_p = round(float(np.clip(rw / iw * 100.0, 5.0, 90.0)), 1)
    h_p = round(float(np.clip(rh / ih * 100.0, 5.0, 90.0)), 1)
    ang_d = round(float(np.clip(rang, -90.0, 90.0)), 1)
    return cx_p, cy_p, w_p, h_p, ang_d


def render_oriented_roi_preview(
    bgr: np.ndarray,
    cx_pct: float,
    cy_pct: float,
    w_pct: float,
    h_pct: float,
    angle_deg: float = 0.0,
    num_points: int = 5,
    white_box=None,
) -> Image.Image:
    rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
    pil_img = Image.fromarray(rgb)
    draw = ImageDraw.Draw(pil_img)
    iw, ih = pil_img.size

    cx = float(cx_pct) / 100.0 * iw
    cy = float(cy_pct) / 100.0 * ih
    rw = float(w_pct) / 100.0 * iw
    rh = float(h_pct) / 100.0 * ih

    rect = ((cx, cy), (rw, rh), float(angle_deg))
    box = cv2.boxPoints(rect)
    pts = [(float(p[0]), float(p[1])) for p in box]
    draw.polygon(pts, outline=(16, 185, 129), width=max(2, int(round(min(iw, ih) / 220))))

    r_dot = max(3, int(round(min(iw, ih) / 180)))
    sample_pts = [(cx, cy)]
    if num_points >= 5:
        for px, py in pts:
            sample_pts.append((cx + 0.55 * (px - cx), cy + 0.55 * (py - cy)))
    for sx, sy in sample_pts:
        draw.ellipse((sx - r_dot, sy - r_dot, sx + r_dot, sy + r_dot), fill=(250, 204, 21), outline=(15, 23, 42))

    if white_box is not None:
        wx1, wy1, wx2, wy2 = white_box
        draw.rectangle([wx1, wy1, wx2, wy2], outline=(56, 189, 248), width=2)

    return pil_img


def render_cropped_gauze_pil(
    bgr: np.ndarray,
    cx_pct: float,
    cy_pct: float,
    w_pct: float,
    h_pct: float,
    angle_deg: float = 0.0,
    trim_box=None,
) -> Image.Image:
    patch = extract_oriented_roi_patch(bgr, cx_pct, cy_pct, w_pct, h_pct, angle_deg, trim_box=trim_box)
    rgb = cv2.cvtColor(patch, cv2.COLOR_BGR2RGB)
    return Image.fromarray(rgb)
