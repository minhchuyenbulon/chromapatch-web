import json
import math
import os
import re
import sqlite3
from datetime import datetime

import gradio as gr
import numpy as np
from PIL import Image

try:
    import cv2
except ImportError:
    cv2 = None

MAX_CHROME_TABS = 10
DB_DEFAULT = "/content/CHROMAPATCH/data/chromapatch.db"
MEM_JSON_PATH = "/content/CHROMAPATCH/data/verified_color_memory.json"

PATCH_PALETTE = [
    ("#10b981", (16, 185, 129), "Xanh lá"),
    ("#06b6d4", (6, 182, 212), "Xanh ngọc"),
    ("#f59e0b", (245, 158, 11), "Vàng cam"),
    ("#8b5cf6", (139, 92, 246), "Tím"),
    ("#ec4899", (236, 72, 153), "Hồng"),
    ("#3b82f6", (59, 130, 246), "Xanh dương"),
    ("#14b8a6", (20, 184, 166), "Ngọc bích"),
    ("#f97316", (249, 115, 22), "Cam đất"),
    ("#84cc16", (132, 204, 22), "Xanh chanh"),
    ("#6366f1", (99, 102, 241), "Chàm"),
]


def to_rgb_array(img):
    if img is None:
        return None
    if isinstance(img, dict):
        for k in ("composite", "background", "image", "array"):
            if k in img and img[k] is not None:
                return to_rgb_array(img[k])
        return None
    if isinstance(img, str) and os.path.exists(img):
        return np.array(Image.open(img).convert("RGB"))
    if isinstance(img, np.ndarray):
        if img.size == 0:
            return None
        if img.ndim == 2:
            return np.stack([img] * 3, axis=-1)
        return img[:, :, :3].copy()
    if hasattr(img, "convert"):
        return np.array(img.convert("RGB"))
    return None


def normalize_roi_list(roi_list):
    out = []
    for idx, item in enumerate((roi_list or [])[:MAX_CHROME_TABS], start=1):
        hex_c, rgb_c, c_name = PATCH_PALETTE[(idx - 1) % len(PATCH_PALETTE)]
        d = dict(item)
        d["index"] = idx
        d["hex_color"] = hex_c
        d["rgb_color"] = list(rgb_c)
        d["color_name"] = c_name
        d["cx"] = round(float(np.clip(d.get("cx", 50.0), 5.0, 95.0)), 1)
        d["cy"] = round(float(np.clip(d.get("cy", 50.0), 5.0, 95.0)), 1)
        d["w"] = round(float(np.clip(d.get("w", 28.0), 5.0, 95.0)), 1)
        d["h"] = round(float(np.clip(d.get("h", 28.0), 5.0, 95.0)), 1)
        d["angle"] = round(float(np.clip(d.get("angle", 0.0), -45.0, 45.0)), 1)
        out.append(d)
    if not out:
        out = normalize_roi_list([{"cx": 50.0, "cy": 50.0, "w": 28.0, "h": 28.0, "angle": 0.0}])
    return out


def extract_deskewed_patch(img, roi_item, pad_ratio=0.04):
    rgb = to_rgb_array(img)
    if rgb is None:
        return None
    h_img, w_img = rgb.shape[:2]
    cx = (float(roi_item.get("cx", 50.0)) / 100.0) * w_img
    cy = (float(roi_item.get("cy", 50.0)) / 100.0) * h_img
    rw = (float(roi_item.get("w", 28.0)) / 100.0) * w_img * (1.0 + pad_ratio)
    rh = (float(roi_item.get("h", 28.0)) / 100.0) * h_img * (1.0 + pad_ratio)
    angle = float(roi_item.get("angle", 0.0))

    if cv2 is not None and abs(angle) > 0.2:
        M = cv2.getRotationMatrix2D((cx, cy), angle, 1.0)
        work = cv2.warpAffine(rgb, M, (w_img, h_img), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
    else:
        work = rgb

    x1 = max(0, int(round(cx - rw / 2.0)))
    y1 = max(0, int(round(cy - rh / 2.0)))
    x2 = min(w_img, int(round(cx + rw / 2.0)))
    y2 = min(h_img, int(round(cy + rh / 2.0)))

    if x2 - x1 < 12 or y2 - y1 < 12:
        return np.ascontiguousarray(rgb.copy(), dtype=np.uint8)
    crop = work[y1:y2, x1:x2].copy()
    return np.ascontiguousarray(crop, dtype=np.uint8)


def _draw_ref_rot_roi(canvas, roi_item):
    if cv2 is None:
        return canvas
    h_img, w_img = canvas.shape[:2]
    cx = (float(roi_item["cx"]) / 100.0) * w_img
    cy = (float(roi_item["cy"]) / 100.0) * h_img
    rw = (float(roi_item["w"]) / 100.0) * w_img
    rh = (float(roi_item["h"]) / 100.0) * h_img
    angle = float(roi_item.get("angle", 0.0))
    rgb_c = tuple(int(v) for v in roi_item.get("rgb_color", (6, 182, 212)))
    idx = roi_item.get("index", 1)

    rect = ((cx, cy), (rw, rh), angle)
    pts = np.intp(cv2.boxPoints(rect))
    thick = max(2, int(round(min(h_img, w_img) * 0.0035)))
    cv2.drawContours(canvas, [pts], 0, rgb_c, thick)

    xs, ys = pts[:, 0], pts[:, 1]
    bx, by = int(max(4, np.min(xs))), int(max(20, np.min(ys) - 5))
    label = f"ROI #{idx}"
    f_scale = max(0.5, min(h_img, w_img) / 900.0)
    (tw, th), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, f_scale, 1)
    cv2.rectangle(canvas, (bx, by - th - 6), (min(w_img - 2, bx + tw + 10), by + 3), rgb_c, -1)
    cv2.putText(canvas, label, (bx + 5, by - 2), cv2.FONT_HERSHEY_SIMPLEX, f_scale, (255, 255, 255), 1, cv2.LINE_AA)
    return canvas


def render_clean_roi_background(img, roi_list, active_idx=0, show_full_roi=False):
    rgb = to_rgb_array(img)
    if rgb is None:
        return None
    canvas = rgb.copy()
    if not show_full_roi:
        return canvas
    rois = normalize_roi_list(roi_list)
    active_idx = max(0, min(len(rois) - 1, int(active_idx)))
    for i, item in enumerate(rois):
        if i != active_idx:
            _draw_ref_rot_roi(canvas, item)
    return canvas


def render_deskewed_workbench(img, roi_list, active_idx=0, show_full_patches=False):
    rgb = to_rgb_array(img)
    if rgb is None:
        return None
    rois = normalize_roi_list(roi_list)
    active_idx = max(0, min(len(rois) - 1, int(active_idx)))

    if not show_full_patches:
        item = rois[active_idx]
        return extract_deskewed_patch(rgb, item)

    crops = []
    cell_w, cell_h = 240, 240
    for i, item in enumerate(rois):
        c = extract_deskewed_patch(rgb, item)
        if c is None:
            continue
        pil_c = Image.fromarray(c).resize((cell_w - 16, cell_h - 42), Image.Resampling.LANCZOS)
        tile = np.full((cell_h, cell_w, 3), 248, dtype=np.uint8)
        tile[34:34 + (cell_h - 42), 8:8 + (cell_w - 16)] = np.array(pil_c)
        if cv2 is not None:
            rgb_c = tuple(int(v) for v in item["rgb_color"])
            border_t = 4 if i == active_idx else 2
            cv2.rectangle(tile, (0, 0), (cell_w - 1, cell_h - 1), rgb_c, border_t)
            cv2.rectangle(tile, (0, 0), (cell_w - 1, 28), rgb_c, -1)
            lbl = f"Mieng #{item['index']}"
            cv2.putText(tile, lbl, (8, 20), cv2.FONT_HERSHEY_SIMPLEX, 0.52, (255, 255, 255), 1, cv2.LINE_AA)
        crops.append(tile)

    if not crops:
        return None

    cols = min(3, len(crops))
    rows_n = math.ceil(len(crops) / cols)
    gap = 10
    grid = np.full((rows_n * cell_h + (rows_n - 1) * gap, cols * cell_w + (cols - 1) * gap, 3), 255, dtype=np.uint8)
    for idx, tile in enumerate(crops):
        r = idx // cols
        c = idx % cols
        y0 = r * (cell_h + gap)
        x0 = c * (cell_w + gap)
        grid[y0:y0 + cell_h, x0:x0 + cell_w] = tile
    return grid


def render_google_chrome_tabs_html(
    roi_list,
    active_idx=0,
    show_full=True,
    bar_ns="r",
    tab_prefix="ROI",
    toggle_cmd="TOG_R",
    off_label="Chỉ hiện tab này",
    on_label="Full ROI",
):
    rois = normalize_roi_list(roi_list)
    active_idx = max(0, min(len(rois) - 1, int(active_idx)))
    can_close = len(rois) > 1

    tabs_html = []
    for i, r in enumerate(rois):
        is_act = (i == active_idx)
        next_is_act = (i + 1 == active_idx)
        hex_c = r["hex_color"]

        if is_act:
            tab_style = (
                "background:#ffffff;color:#0f766e;font-weight:700;"
                "border-radius:10px;border:1.5px solid #0d9488;margin:4px 0;height:34px;"
                "box-shadow:0 2px 6px rgba(13,148,136,0.16);z-index:3;"
            )
        else:
            tab_style = (
                "background:rgba(255,255,255,0.68);color:#475569;font-weight:500;"
                "border-radius:10px;border:1px solid #cbd5e1;margin:4px 0;height:34px;z-index:1;"
            )

        divider_html = ""
        if not is_act and not next_is_act and i < len(rois) - 1:
            divider_html = ""

        close_html = ""
        if can_close:
            close_html = (
                f"<span data-cp-cmd='DEL:{i}' title='Đóng tab này' "
                f"style='margin-left:auto;width:20px;height:20px;border-radius:50%;"
                f"display:inline-flex;align-items:center;justify-content:center;font-size:15px;"
                f"color:#5f6368;line-height:1;cursor:pointer;flex-shrink:0;'>×</span>"
            )

        tabs_html.append(
            f"<div data-cp-cmd='SEL:{i}' title='Chọn {tab_prefix} #{i+1}' "
            f"style='cursor:pointer;user-select:none;display:inline-flex;align-items:center;"
            f"min-width:112px;max-width:160px;padding:0 8px 0 12px;font-size:13px;"
            f"font-family:-apple-system,BlinkMacSystemFont,Segoe UI,Roboto,sans-serif;"
            f"position:relative;box-sizing:border-box;{tab_style}'>"
            f"<span style='pointer-events:none;display:inline-block;width:10px;height:10px;border-radius:50%;"
            f"background:{hex_c};margin-right:8px;flex-shrink:0;'></span>"
            f"<span style='pointer-events:none;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;margin-right:6px;'>"
            f"{tab_prefix} #{i+1}</span>"
            f"{close_html}"
            f"</div>"
            f"{divider_html}"
        )

    add_btn_html = ""
    if len(rois) < MAX_CHROME_TABS:
        add_btn_html = (
            f"<div data-cp-cmd='ADD:0' title='Thêm tab ROI mới (+)' "
            "style='cursor:pointer;user-select:none;display:inline-flex;align-items:center;justify-content:center;"
            "width:28px;height:28px;border-radius:50%;margin:7px 0 3px 6px;"
            "color:#3c4043;font-size:21px;font-weight:400;line-height:1;flex-shrink:0;'>+</div>"
        )

    track_bg = "#1a73e8" if show_full else "#9aa0a6"
    knob_left = "20px" if show_full else "2px"
    state_txt = on_label if show_full else off_label
    txt_color = "#1a73e8" if show_full else "#3c4043"

    toggle_switch_html = (
        f"<div data-cp-cmd='{toggle_cmd}:0' role='switch' aria-checked='{'true' if show_full else 'false'}' "
        f"title='Bấm để bật/tắt chế độ xem toàn bộ' "
        f"style='cursor:pointer;user-select:none;margin:6px 6px 5px auto;padding:3px 10px 3px 6px;"
        f"border-radius:999px;background:#ffffff;border:1px solid #cbd5e1;"
        f"display:inline-flex;align-items:center;gap:8px;white-space:nowrap;flex-shrink:0;'>"
        f"<span style='pointer-events:none;position:relative;display:inline-block;width:36px;height:18px;"
        f"border-radius:999px;background:{track_bg};transition:background 0.18s ease;'>"
        f"<span style='position:absolute;top:2px;left:{knob_left};width:14px;height:14px;"
        f"border-radius:50%;background:#ffffff;box-shadow:0 1px 2px rgba(0,0,0,0.3);transition:left 0.18s ease;'></span>"
        f"</span>"
        f"<span style='pointer-events:none;font-size:12px;font-weight:600;color:{txt_color};'>{state_txt}</span>"
        f"</div>"
    )

    return (
        "<div class='cp-chrome-strip' style='display:flex;align-items:center;flex-wrap:wrap;gap:6px;padding:6px 8px;"
        "background:#e2e8f0;border-radius:10px;border:1px solid #cbd5e1;"
        "min-height:44px;margin-bottom:6px;'>"
        f"{''.join(tabs_html)}{add_btn_html}{toggle_switch_html}"
        "</div>"
    )


def add_roi_slot(roi_list):
    rois = [dict(x) for x in normalize_roi_list(roi_list)]
    if len(rois) >= MAX_CHROME_TABS:
        return rois, len(rois) - 1
    last = rois[-1]
    new_cx = last["cx"] + 12.0
    new_cy = last["cy"]
    if new_cx > 85.0:
        new_cx = 22.0
        new_cy = min(85.0, last["cy"] + 16.0)
    rois.append({
        "cx": new_cx,
        "cy": new_cy,
        "w": last["w"],
        "h": last["h"],
        "angle": 0.0,
    })
    rois = normalize_roi_list(rois)
    return rois, len(rois) - 1


def remove_roi_slot(roi_list, del_idx):
    rois = [dict(x) for x in normalize_roi_list(roi_list)]
    if len(rois) <= 1:
        return rois, 0
    idx = max(0, min(len(rois) - 1, int(del_idx)))
    rois.pop(idx)
    rois = normalize_roi_list(rois)
    new_idx = max(0, min(len(rois) - 1, idx))
    return rois, new_idx


def _ph_to_hex(ph_val):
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


def render_dual_spectrum_html(ai_ph, expert_ph=None, sample_code="", patch_label="", accent_hex="#10b981"):
    ai_v = max(1.0, min(14.0, float(ai_ph if ai_ph is not None else 7.0)))
    exp_v = max(1.0, min(14.0, float(expert_ph if expert_ph is not None else ai_v)))

    ai_pct = ((ai_v - 1.0) / 13.0) * 100.0
    exp_pct = ((exp_v - 1.0) / 13.0) * 100.0
    exp_hex = _ph_to_hex(exp_v)

    delta = exp_v - ai_v
    sign = "+" if delta >= 0 else ""
    cls_txt = "ACIDIC" if exp_v < 5.5 else ("NEUTRAL" if exp_v <= 8.0 else "ALKALINE")
    header_tag = f"{patch_label} • " if patch_label else ""
    code_tag = f"<code>{sample_code}</code>" if sample_code else "Mẫu hiện tại"

    ticks_html = "".join(
        f"<div style='position:absolute;left:{((p - 1.0) / 13.0) * 100.0:.2f}%;transform:translateX(-50%);"
        f"font-size:11px;color:#64748b;font-weight:600;'>{p}</div>"
        for p in range(1, 15)
    )

    return f"""
    <div style='padding:14px 16px;border-radius:12px;background:#ffffff;border:1px solid #cbd5e1;box-shadow:0 1px 4px rgba(0,0,0,0.04);width:100%;box-sizing:border-box;'>
      <div style='display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;margin-bottom:10px;'>
        <div style='font-size:14px;font-weight:700;color:#0f172a;'>
          🌈 Thanh quang phổ pH & Đối chiếu màu chuẩn ({header_tag}{code_tag})
        </div>
        <div style='display:flex;gap:10px;align-items:center;flex-wrap:wrap;font-size:13px;'>
          <span style='padding:3px 9px;border-radius:999px;background:#f1f5f9;color:#64748b;border:1px dashed #94a3b8;opacity:0.75;'>
            👻 KQ AI đo (mờ): <b>{ai_v:.2f}</b>
          </span>
          <span style='padding:3px 10px;border-radius:999px;background:{exp_hex}18;color:{exp_hex};border:1.5px solid {exp_hex};font-weight:700;'>
            🎯 pH chuẩn chọn: {exp_v:.2f} ({cls_txt} | Δ = {sign}{delta:.2f})
          </span>
        </div>
      </div>

      <div style='position:relative;height:68px;margin:6px 10px 4px 10px;'>
        <div style='position:absolute;left:{ai_pct:.2f}%;top:0px;transform:translateX(-50%);
                    font-size:11px;font-weight:700;color:#64748b;background:#f8fafc;
                    border:1px dashed #94a3b8;padding:1px 6px;border-radius:6px;opacity:0.65;white-space:nowrap;z-index:2;'>
          AI: {ai_v:.2f}
        </div>
        <div style='position:absolute;left:0;right:0;top:24px;height:20px;border-radius:999px;
                    background:linear-gradient(90deg,#a51c38 0%,#80346a 7.7%,#4e469c 15.4%,#35429e 23.1%,#394299 30.8%,#284699 38.5%,#145a92 46.2%,#0e74a6 53.8%,#11556e 61.5%,#344e4d 69.2%,#3a5956 76.9%,#62692e 84.6%,#a2941e 92.3%,#e2be12 100%);
                    box-shadow:inset 0 1px 3px rgba(0,0,0,0.28);'></div>
        <div style='position:absolute;left:{ai_pct:.2f}%;top:20px;height:28px;width:3px;
                    transform:translateX(-50%);border-left:3px dashed #334155;opacity:0.45;z-index:3;'
             title='Kết quả AI vừa đo: {ai_v:.2f}'></div>
        <div style='position:absolute;left:{exp_pct:.2f}%;top:17px;height:34px;width:6px;
                    transform:translateX(-50%);background:#ffffff;border:2.5px solid #0f172a;
                    border-radius:4px;box-shadow:0 2px 6px rgba(0,0,0,0.45);z-index:4;'
             title='pH chuẩn đang chọn: {exp_v:.2f}'></div>
        <div style='position:absolute;left:0;right:0;top:50px;height:16px;'>{ticks_html}</div>
      </div>
    </div>
    """


def render_multi_patch_cards_html(records, batch_code=""):
    if not records:
        return ""
    cards = []
    for r in records:
        ph_v = float(r.get("ai_ph", 7.0))
        c_hex = _ph_to_hex(ph_v)
        lbl = r.get("label", "Miếng #1")
        sc = r.get("sample_code", "TN-01")
        cls_v = r.get("cls_label") or ("ACIDIC" if ph_v < 5.5 else ("NEUTRAL" if ph_v <= 8.0 else "ALKALINE"))
        conf_v = r.get("conf", "-")
        thumb_uri = r.get("thumb_uri", "")
        err_txt = r.get("err_msg", "")
        img_tag = (
            f"<img src='{thumb_uri}' style='width:52px;height:52px;object-fit:cover;border-radius:8px;border:1.5px solid {c_hex};flex-shrink:0;' />"
            if thumb_uri else
            f"<div style='width:52px;height:52px;border-radius:8px;background:{c_hex}22;border:1.5px solid {c_hex};display:flex;align-items:center;justify-content:center;font-weight:700;color:{c_hex};flex-shrink:0;'>{ph_v:.1f}</div>"
        )
        err_badge = (
            f"<div style='margin-top:4px;font-size:11px;color:#b91c1c;background:#fef2f2;padding:2px 6px;border-radius:5px;border:1px solid #fecaca;'>⚠️ {err_txt}</div>"
            if err_txt else ""
        )
        cards.append(f"""
        <div style='display:flex;align-items:center;gap:10px;padding:10px 12px;border-radius:10px;
                    background:#ffffff;border:1px solid #e2e8f0;border-left:4px solid {c_hex};
                    box-shadow:0 1px 2px rgba(0,0,0,0.03);min-width:0;'>
          {img_tag}
          <div style='min-width:0;flex:1;'>
            <div style='display:flex;justify-content:space-between;align-items:center;gap:6px;'>
              <span style='font-weight:700;font-size:13px;color:#0f172a;white-space:nowrap;'>{lbl}</span>
              <code style='font-size:11px;background:#f1f5f9;padding:1px 6px;border-radius:5px;color:#334155;'>{sc}</code>
            </div>
            <div style='margin-top:4px;display:flex;align-items:baseline;gap:6px;flex-wrap:wrap;'>
              <span style='font-size:15px;font-weight:800;color:{c_hex};'>pH {ph_v:.2f}</span>
              <span style='font-size:11px;font-weight:600;padding:1px 6px;border-radius:999px;background:{c_hex}18;color:{c_hex};'>{cls_v}</span>
              <span style='font-size:11px;color:#64748b;'>Tin cậy: {conf_v}%</span>
            </div>
            {err_badge}
          </div>
        </div>
        """)
    batch_badge = f"<span style='font-size:12px;color:#475569;font-weight:500;'>Lần chạy: <code>{batch_code}</code></span>" if batch_code else ""
    return f"""
    <div style='padding:12px 14px;border-radius:12px;background:#f8fafc;border:1px solid #cbd5e1;margin-bottom:8px;width:100%;box-sizing:border-box;'>
      <div style='display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:6px;margin-bottom:10px;'>
        <div style='font-size:14px;font-weight:700;color:#0f172a;'>📋 Kết quả chi tiết {len(records)} miếng gạc đã quét</div>
        {batch_badge}
      </div>
      <div style='display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:10px;width:100%;'>
        {''.join(cards)}
      </div>
    </div>
    """


def get_next_sequential_codes(db_path, raw_code_input, count):
    existing = set()
    max_tn = 0
    if os.path.exists(db_path):
        try:
            with sqlite3.connect(db_path) as conn:
                for (sc,) in conn.execute("SELECT sample_code FROM patches").fetchall():
                    if sc:
                        s_up = str(sc).strip().upper()
                        existing.add(s_up)
                        m = re.match(r"^TN-(\d+)$", s_up)
                        if m:
                            max_tn = max(max_tn, int(m.group(1)))
        except Exception:
            pass

    base = (raw_code_input or "").strip()
    m_in = re.match(r"^([A-Za-z]+)-(\d+)$", base)
    if m_in:
        prefix = m_in.group(1).upper()
        start_num = int(m_in.group(2))
        codes = []
        cur = start_num
        while len(codes) < count:
            cand = f"{prefix}-{cur:02d}"
            if cand not in existing:
                codes.append(cand)
                existing.add(cand)
            cur += 1
        return codes

    if base and count == 1 and base.upper() not in existing:
        return [base]

    if base and count > 1:
        codes = []
        cur = 1
        while len(codes) < count:
            cand = f"{base}-{cur}"
            if cand.upper() not in existing:
                codes.append(cand)
                existing.add(cand.upper())
            cur += 1
        return codes

    codes = []
    cur = max_tn + 1
    while len(codes) < count:
        cand = f"TN-{cur:02d}"
        if cand not in existing:
            codes.append(cand)
            existing.add(cand)
        cur += 1
    return codes


def load_split_tables_with_checkbox(db_path=DB_DEFAULT, expected_headers=None):
    if not os.path.exists(db_path):
        return [], []
    with sqlite3.connect(db_path) as conn:
        def _cols(tbl):
            try:
                return [r[1] for r in conn.execute(f"PRAGMA table_info({tbl})").fetchall()]
            except Exception:
                return []

        p_cols = _cols("patches")
        e_cols = _cols("observation_events")
        r_cols = _cols("analysis_runs")
        cf_cols = _cols("color_features")
        if not (p_cols and "patch_id" in p_cols and "patch_id" in e_cols):
            return [], []

        order_e = "created_at" if "created_at" in e_cols else "rowid"
        order_r = "created_at" if "created_at" in r_cols else "rowid"
        nom_col = "e.nominal_ph" if "nominal_ph" in e_cols else ("e.reference_ph" if "reference_ph" in e_cols else "NULL")
        meas_col = "e.measured_ph" if "measured_ph" in e_cols else ("e.verified_ph" if "verified_ph" in e_cols else nom_col)
        pred_ph_col = "r.estimated_ph" if "estimated_ph" in r_cols else "NULL"
        pred_cls_col = "r.predicted_class" if "predicted_class" in r_cols else "''"
        conf_col = "r.confidence" if "confidence" in r_cols else "NULL"
        sub_col = "p.substrate" if "substrate" in p_cols else "''"
        grp_col = "p.formula_group" if "formula_group" in p_cols else "''"
        l_col = "cf.lab_l" if "lab_l" in cf_cols else "NULL"
        a_col = "cf.lab_a" if "lab_a" in cf_cols else "NULL"
        b_col = "cf.lab_b" if "lab_b" in cf_cols else "NULL"

        sql = f"""
            SELECT p.sample_code, {grp_col}, {sub_col}, {pred_cls_col}, {conf_col}, {nom_col}, {meas_col}, {pred_ph_col}, {l_col}, {a_col}, {b_col}
            FROM patches p
            LEFT JOIN observation_events e ON e.event_id = (
                SELECT event_id FROM observation_events WHERE patch_id = p.patch_id ORDER BY {order_e} DESC LIMIT 1
            )
            LEFT JOIN analysis_runs r ON r.run_id = (
                SELECT run_id FROM analysis_runs WHERE event_id = e.event_id ORDER BY {order_r} DESC LIMIT 1
            )
            LEFT JOIN color_features cf ON cf.event_id = e.event_id
            ORDER BY p.rowid DESC
        """
        exp_rows, train_rows = [], []
        for r in conn.execute(sql).fetchall():
            s_code, grp, sub, p_cls, conf, nom_ph, meas_ph, est_ph, L, a, b = r
            s_str = str(s_code or "")
            conf_v = round(float(conf), 2) if conf is not None else ""
            nom_v = round(float(nom_ph), 2) if nom_ph is not None else ""
            meas_v = round(float(meas_ph), 2) if meas_ph is not None else ""
            est_v = round(float(est_ph), 2) if est_ph is not None else ""

            if expected_headers:
                row_map = {
                    "sample_code": s_str,
                    "formula_group": grp or "",
                    "substrate": sub or "",
                    "predicted_class": p_cls or "",
                    "confidence": conf_v,
                    "nominal_ph": nom_v,
                    "measured_ph": meas_v,
                    "estimated_ph": est_v,
                    "lab_l": round(float(L), 2) if L is not None else "",
                    "lab_a": round(float(a), 2) if a is not None else "",
                    "lab_b": round(float(b), 2) if b is not None else "",
                }
                data_cells = [row_map.get(h, "") for h in expected_headers]
            else:
                data_cells = [s_str, grp or "", p_cls or "", conf_v, nom_v, meas_v, est_v]

            full_row = [False] + data_cells
            if s_str.strip().upper().startswith("VIRT"):
                train_rows.append(full_row)
            else:
                exp_rows.append(full_row)
        return exp_rows, train_rows


def delete_checked_samples_and_refresh(df_val, db_path=DB_DEFAULT, expected_headers=None):
    rows = []
    if hasattr(df_val, "values"):
        rows = df_val.values.tolist()
    elif isinstance(df_val, dict) and "data" in df_val:
        rows = df_val["data"]
    elif isinstance(df_val, (list, tuple)):
        rows = list(df_val)

    codes_to_delete = []
    for r in rows:
        if not isinstance(r, (list, tuple)) or len(r) < 2:
            continue
        chk = r[0]
        is_checked = (chk is True) or (str(chk).strip().lower() in ("true", "1", "yes", "✓", "checked"))
        if is_checked:
            c = str(r[1] or "").strip()
            if c:
                codes_to_delete.append(c)

    if not codes_to_delete:
        e_rows, t_rows = load_split_tables_with_checkbox(db_path, expected_headers)
        return "⚠️ Bạn chưa tích chọn ô checkbox bên trái dòng nào để xóa!", e_rows, t_rows

    if os.path.exists(db_path):
        with sqlite3.connect(db_path) as conn:
            for code in codes_to_delete:
                patch_ids = [r[0] for r in conn.execute("SELECT patch_id FROM patches WHERE sample_code = ?", (code,)).fetchall()]
                evt_ids = set()
                for pid in patch_ids:
                    for r in conn.execute("SELECT event_id FROM observation_events WHERE patch_id = ?", (pid,)).fetchall():
                        evt_ids.add(r[0])
                for r in conn.execute("SELECT event_id FROM observation_events WHERE event_id = ?", (code,)).fetchall():
                    evt_ids.add(r[0])

                for eid in evt_ids:
                    for tbl in ("analysis_runs", "color_features", "color_id_memory", "observation_events"):
                        try:
                            conn.execute(f"DELETE FROM {tbl} WHERE event_id = ?", (eid,))
                        except Exception:
                            pass
                for pid in patch_ids:
                    try:
                        conn.execute("DELETE FROM color_id_memory WHERE patch_id = ?", (pid,))
                        conn.execute("DELETE FROM patches WHERE patch_id = ?", (pid,))
                    except Exception:
                        pass
                try:
                    conn.execute("DELETE FROM color_id_memory WHERE sample_code = ?", (code,))
                except Exception:
                    pass
            conn.commit()

    if os.path.exists(MEM_JSON_PATH):
        try:
            with open(MEM_JSON_PATH, "r", encoding="utf-8") as f:
                arr = json.load(f)
            del_set = set(codes_to_delete)
            new_arr = [x for x in arr if str(x.get("sample_code", "")).strip() not in del_set]
            if len(new_arr) != len(arr):
                with open(MEM_JSON_PATH, "w", encoding="utf-8") as f:
                    json.dump(new_arr, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    e_rows, t_rows = load_split_tables_with_checkbox(db_path, expected_headers)
    msg = f"🗑️ **Đã xóa {len(codes_to_delete)} mẫu:** `{', '.join(codes_to_delete)}` và làm mới bảng."
    return msg, e_rows, t_rows


def toggle_all_checkboxes(df_val, select_all=True):
    rows = []
    if hasattr(df_val, "values"):
        rows = df_val.values.tolist()
    elif isinstance(df_val, dict) and "data" in df_val:
        rows = df_val["data"]
    elif isinstance(df_val, (list, tuple)):
        rows = list(df_val)
    return [[bool(select_all)] + list(r[1:]) for r in rows if isinstance(r, (list, tuple)) and len(r) >= 2]


def save_calibrated_ph_from_spectrum(sample_code, expert_ph, db_path=DB_DEFAULT):
    code = str(sample_code or "").strip()
    if not code:
        raise gr.Warning("Chưa có mẫu nào được đo để lưu hiệu chuẩn!")
    val_ph = round(float(expert_ph), 2)
    cls_lbl = "ACIDIC" if val_ph < 5.5 else ("NEUTRAL" if val_ph <= 8.0 else "ALKALINE")
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    L, a, b, grp, evt_id = 0.0, 0.0, 0.0, "", ""
    if os.path.exists(db_path):
        with sqlite3.connect(db_path) as conn:
            row = conn.execute(
                """SELECT e.event_id, p.formula_group, cf.lab_l, cf.lab_a, cf.lab_b
                   FROM patches p
                   JOIN observation_events e ON e.patch_id = p.patch_id
                   LEFT JOIN color_features cf ON cf.event_id = e.event_id
                   WHERE p.sample_code = ?
                   ORDER BY e.rowid DESC LIMIT 1""",
                (code,),
            ).fetchone()
            if row:
                evt_id, grp, L, a, b = row[0], row[1] or "", float(row[2] or 0), float(row[3] or 0), float(row[4] or 0)
                e_cols = [r[1] for r in conn.execute("PRAGMA table_info(observation_events)").fetchall()]
                for c in ("nominal_ph", "reference_ph", "verified_ph", "true_ph"):
                    if c in e_cols:
                        conn.execute(f"UPDATE observation_events SET {c} = ? WHERE event_id = ?", (val_ph, evt_id))
                conn.execute(
                    "UPDATE analysis_runs SET estimated_ph = ?, predicted_class = ?, confidence = 0.99 WHERE event_id = ?",
                    (val_ph, cls_lbl, evt_id),
                )
                conn.commit()

    if evt_id:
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
            "sample_code": code,
            "formula_group": grp,
            "L": L,
            "a": a,
            "b": b,
            "verified_ph": val_ph,
            "updated_at": now_str,
        })
        with open(MEM_JSON_PATH, "w", encoding="utf-8") as f:
            json.dump(existing, f, ensure_ascii=False, indent=2)

    return f"✅ **Đã khóa chuẩn `pH = {val_ph:.2f}` (`{cls_lbl}`) cho mẫu `{code}`** vào CSDL & Bộ nhớ màu $\\Delta E_{{00}}$!"
