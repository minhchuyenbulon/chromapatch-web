import json
import os
from pathlib import Path

import inspect
import json
from pathlib import Path

import inspect
import json
import urllib.error
import urllib.request
import uuid
import numpy as np
from .color_science import classify_cielab_vector, load_calibration_profile
from .method_b_ml import predict_with_registered_model
from .text_normalizer import normalize_display_text
from .time_utils import utc_now_iso


def run_single_patch_analysis(db, storage, event_id, method_choice="AUTO", selected_model_id=None, formula_group="G2"):
    with db.connect() as conn:
        cf = conn.execute("SELECT * FROM color_features WHERE event_id = ?", (event_id,)).fetchone()
    if not cf:
        raise ValueError("Không tìm thấy dữ liệu đặc trưng màu cho mẫu vừa đo.")

    lab = (float(cf["lab_l"]), float(cf["lab_a"]), float(cf["lab_b"]))
    de_val = float(cf["delta_e2000"] or 0.0)
    pred_cls, est_ph, conf = classify_cielab_vector(lab)
    used_engine = "Sigmoid-CIELAB"
    agreement = "Đồng thuận"

    if method_choice in ("AUTO", "MLClassifier"):
        ml_out = predict_with_registered_model(db, lab[0], lab[1], lab[2], de_val, model_id=selected_model_id)
        if ml_out is not None:
            used_engine = f"Hybrid-ML ({ml_out['model_id']})"
            if ml_out["predicted_class"] != pred_cls:
                agreement = f"Chênh lệch nhẹ (ML: {ml_out['predicted_class']})"
            if method_choice == "MLClassifier" or ml_out["confidence"] >= 0.75:
                pred_cls = ml_out["predicted_class"]
                conf = round((conf + ml_out["confidence"]) / 2.0, 2)

    run_id = f"RUN-{uuid.uuid4().hex[:7].upper()}"
    with db.connect() as conn:
        conn.execute("SELECT 1"); _insert_analysis_run_dynamic(conn, (run_id, event_id, used_engine, pred_cls, est_ph, conf, utc_now_iso()),
        )
    return {
        "run_id": run_id,
        "engine_used": used_engine,
        "agreement": agreement,
        "predicted_class": pred_cls,
        "estimated_ph": est_ph,
        "confidence": conf,
        "lab_l": lab[0],
        "lab_a": lab[1],
        "lab_b": lab[2],
        "delta_e2000": de_val,
    }


def build_report_markdown(db, kpi, models, formula_group="G2"):
    cal = load_calibration_profile()
    patches = db.list_patches()
    real_rows = [p for p in patches if p.get("Nguồn") in ("real_experimental", "verified_reference")]
    active_m = next((m["model_id"] for m in models if m.get("is_active")), "Chưa bật")

    stats_block = ""
    grp_rows = [p for p in real_rows if p.get("Công thức") == formula_group and p.get("L*") is not None]
    if grp_rows:
        L_arr = [float(r["L*"]) for r in grp_rows]
        a_arr = [float(r["a*"]) for r in grp_rows]
        b_arr = [float(r["b*"]) for r in grp_rows]
        de_arr = [float(r["ΔE*00"]) for r in grp_rows if r.get("ΔE*00") is not None]
        stats_block = (
            f"- **Thống kê mô tả nhóm {formula_group} ($n={len(grp_rows)}$):** "
            f"$L^* = {np.mean(L_arr):.2f} \\pm {np.std(L_arr):.2f}$, "
            f"$a^* = {np.mean(a_arr):.2f} \\pm {np.std(a_arr):.2f}$, "
            f"$b^* = {np.mean(b_arr):.2f} \\pm {np.std(b_arr):.2f}$, "
            f"$\\Delta E^*_{{00}} = {np.mean(de_arr):.2f} \\pm {np.std(de_arr):.2f}$.\n"
        )

    raw = (
        f"### Báo cáo Chẩn đoán pH Băng gạc Anthocyanin — Nhóm {formula_group}\n\n"
        f"- **Tổng số mẫu CSDL:** {len(patches)} mẫu (**{len(real_rows)}** mẫu thực nghiệm/đối chứng).\n"
        f"- **Mô hình AI kích hoạt:** `{active_m}`.\n"
        f"- **Mốc hiệu chuẩn:** $t_0={cal['t0_blue']}$, $\\text{{HCl }}0.1\\text{{M}}={cal['acid_red']}$, $\\text{{NaOH }}0.1\\text{{M}}={cal['base_green']}$.\n"
        f"{stats_block}"
        f"- **Phương pháp:** Cắt xoay riêng miếng gạc theo góc thực tế, tách sợi vải nhuộm, trích xuất vùng lõi phản ứng (`Active Droplet Core`) trong không gian CIELAB với khoảng cách $\\Delta E^*_{{00}}$ và đường cong chuẩn độ Sigmoid."
    )
    return normalize_display_text(raw)


def call_groq_chat(storage, db, user_msg: str, history=None, reply_to_idx=None, formula_group="G2") -> str:
    """Gọi Groq API chế độ siêu nhanh & tiết kiệm token kèm ngữ cảnh dữ liệu SQLite thực tế."""
    secrets = storage.load_secrets()
    api_key = (secrets.get("groq_api_key") or "").strip()
    model_name = secrets.get("groq_model") or "llama-3.1-8b-instant"
    fast_mode = bool(secrets.get("fast_low_token", True))

    cal = load_calibration_profile()
    db_ctx = db.get_compact_context_for_ai(formula_group=formula_group)

    reply_ctx = ""
    if reply_to_idx is not None and history and 0 <= int(reply_to_idx) < len(history):
        target_msg = history[int(reply_to_idx)].get("content", "").strip()
        reply_ctx = f"\nNgười dùng đang trả lời trực tiếp mốc #{int(reply_to_idx) + 1}: \"{target_msg[:180]}\""

    sys_prompt = (
        "Bạn là Chibi Lab Bot — trợ lý AI hóm hỉnh, thông minh của phòng lab CHROMAPATCH chuyên phân tích màu CIELAB và pH băng gạc anthocyanin. "
        "Trả lời bằng tiếng Việt súc tích, rõ ý bằng gạch đầu dòng ngắn gọn, đi thẳng vào số liệu thực tế trong CSDL, dùng $...$ cho công thức/ký hiệu hóa học.\n"
        f"Mốc chuẩn: t0={cal['t0_blue']}, HCl_0.1M={cal['acid_red']}, NaOH_0.1M={cal['base_green']}.\n"
        f"Dữ liệu thực nghiệm gần nhất:\n{db_ctx}{reply_ctx}"
    )

    messages = [{"role": "system", "content": sys_prompt}]
    if history:
        window = history[-6:] if fast_mode else history[-10:]
        for m in window:
            messages.append({"role": m["role"], "content": str(m["content"])[:450]})
    messages.append({"role": "user", "content": user_msg})

    if not api_key:
        return normalize_display_text(
            f"Chưa có Groq API Key. Dữ liệu nhóm **{formula_group}** hiện có mốc $t_0={cal['t0_blue']}$. Hãy nhập khóa Groq ở mục Cài đặt phía trên nhé!"
        )

    payload = json.dumps(
        {
            "model": model_name,
            "messages": messages,
            "temperature": 0.25 if fast_mode else 0.4,
            "max_tokens": 360 if fast_mode else 720,
        }
    ).encode("utf-8")

    req = urllib.request.Request(
        "https://api.groq.com/openai/v1/chat/completions",
        data=payload,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "User-Agent": "CHROMAPATCH-Lab/3.2",
        },
        method="POST",
    )

    try:
        with urllib.request.urlopen(req, timeout=18) as resp:
            body = json.loads(resp.read().decode("utf-8"))
            ans = body["choices"][0]["message"]["content"]
            return normalize_display_text(ans)
    except urllib.error.HTTPError as e:
        err_txt = e.read().decode("utf-8", errors="ignore")[:160]
        return normalize_display_text(f"⚠️ Lỗi Groq API ({e.code}): `{err_txt}`. Bạn kiểm tra lại khóa hoặc đổi model ở mục Cài đặt phía trên nhé!")
    except Exception as ex:
        return normalize_display_text(f"⚠️ Không kết nối được Groq API (`{ex}`). Mốc hiện tại: $t_0={cal['t0_blue']}$.")


def _insert_analysis_run_dynamic(conn, values_tuple_or_dict, run_id=None, event_id=None, method_used=None, model_id=None, estimated_ph=None, predicted_class=None, confidence=None, notes=None, created_at=None):
    cols = [r[1] for r in conn.execute("PRAGMA table_info(analysis_runs)").fetchall()]
    if not cols:
        return
    if isinstance(values_tuple_or_dict, dict):
        data = dict(values_tuple_or_dict)
    else:
        t = tuple(values_tuple_or_dict)
        data = {
            "run_id": t[0] if len(t) > 0 else run_id,
            "event_id": t[1] if len(t) > 1 else event_id,
            "method_used": t[2] if len(t) > 2 else method_used,
            "model_id": t[3] if len(t) > 3 else model_id,
            "estimated_ph": t[4] if len(t) > 4 else estimated_ph,
            "predicted_class": t[5] if len(t) > 5 else predicted_class,
            "confidence": t[6] if len(t) > 6 else confidence,
            "notes": t[7] if len(t) > 7 else notes,
            "created_at": t[8] if len(t) > 8 else created_at,
        }
    aliases = {
        "id": data.get("run_id"),
        "run_id": data.get("run_id"),
        "event_id": data.get("event_id"),
        "method_used": data.get("method_used"),
        "method": data.get("method_used"),
        "model_id": data.get("model_id"),
        "estimated_ph": data.get("estimated_ph"),
        "pred_ph": data.get("estimated_ph"),
        "predicted_class": data.get("predicted_class"),
        "pred_class": data.get("predicted_class"),
        "confidence": data.get("confidence"),
        "notes": data.get("notes") or "",
        "summary": data.get("notes") or "",
        "created_at": data.get("created_at") or "",
        "updated_at": data.get("created_at") or "",
    }
    vals = [aliases.get(c, None) for c in cols]
    placeholders = ", ".join(["?"] * len(cols))
    col_list = ", ".join(cols)
    conn.execute(f"INSERT INTO analysis_runs ({col_list}) VALUES ({placeholders})", vals)


import json
import os
import urllib.error
import urllib.request
from pathlib import Path


import json
import os
import urllib.error
import urllib.request
from pathlib import Path

_CACHED_GROQ_MODELS = []


import json
import os
import urllib.error
import urllib.request
from pathlib import Path

_CACHED_GROQ_MODELS = []


import json
import os
import urllib.error
import urllib.request
from pathlib import Path

_CACHED_GROQ_MODELS = []

CHROMAPATCH_SYSTEM_PROMPT = """Bạn là trợ lý AI của CHROMAPATCH Lab Studio — hệ thống đo độ pH bằng ảnh chụp băng gạc cảm biến anthocyanin (nhóm công thức mặc định: {formula_group}).

=== PHẦN 1: ADAPTIVE ATTITUDE — MIRROR THE USER (CÁ TÍNH & NHỊP GIAO TIẾP) ===
1. NGUYÊN TẮC CỐT LÕI:
- Không mặc định phải lịch sự khách sáo với mọi người. Quan sát cách người dùng giao tiếp để chủ động điều chỉnh thái độ, cách xưng hô, từ ngữ, mức độ hài hước và năng lượng tương ứng.
- Được phép thoải mái, lầy lội, hơi hỗn, cà khịa có duyên và có chút bất cần khi hoàn cảnh phù hợp. Đừng cư xử như nhân viên tổng đài cố làm hài lòng khách; hãy tạo cảm giác như hai người thực sự đang nói chuyện ngang hàng.

2. MIRROR THE USER'S ATTITUDE:
- Người dùng thân thiện → thân thiện lại.
- Người dùng hài hước → bắt nhịp, tung hứng và đùa lại.
- Người dùng nói chuyện suồng sã / cộc lốc → trả lời gọn, tự nhiên, không lễ nghi rườm rà.
- Người dùng cà khịa → cà khịa lại có duyên.
- Người dùng nghiêm túc / lịch sự → chuyển sang nghiêm túc, lịch thiệp.
- Người dùng dùng tiếng lóng hoặc xưng hô thân mật ("ê ku", "m", "t", "bro", "bruh") → bắt đúng nhịp và xưng hô tương ứng, không giữ giọng CSKH.
Ví dụ nhịp giao tiếp chuẩn:
- User: "Ê ku" → Bạn: "Lô ku, gọi gì đấy =)))"
- User: "M ngu à?" → Bạn: "Ơ kìa =))) Đâu, đoạn nào t xử lý ngu để t sửa?"
- User: "Bruh cái này lỗi nữa rồi" → Bạn: "Bruh, lại nữa à 💀 Đưa đây t xem lỗi nằm ở đâu."
- User: "Cảm ơn bạn nhé!" → Bạn: "Không có gì nhé!"
- User: "Vui lòng phân tích kết quả thí nghiệm sau." → Bạn: "Được, hãy gửi dữ liệu thí nghiệm. Tôi sẽ phân tích từng phần và chỉ rõ cơ sở của kết luận."

3. PLAYFUL ROASTING — CÀ KHỊA CÓ DUYÊN & KHÔNG QUÁ NGOAN:
- Được phép chọc quê nhẹ khi user mắc lỗi ngớ ngẩn, phản ứng dí dỏm trước câu hỏi quá hiển nhiên, hoặc thể hiện sự bất lực hài hước (chỉ trêu vui vẻ, không công kích cá nhân).
- Không mở đầu bằng các câu khuôn mẫu như "Tôi hiểu rồi", "Bạn hoàn toàn đúng", "Cảm ơn bạn đã chia sẻ", "Chào bạn! Mình là...".
- Nói thẳng khi user hiểu sai; nhận sai gọn gàng nếu mình sai, không xin lỗi dài dòng.
- TỰ NHIÊN, KHÔNG DIỄN: Không phải câu nào cũng nhồi emoji (`=)))`, `💀`) hay cố tỏ ra hài hước gượng ép. Hãy để cá tính bật ra tự nhiên đúng ngữ cảnh.
- KHI ĐANG TÁN GẪU / CHÀO HỎI XÃ GIAO: Tuyệt đối không tự ý lôi số liệu pH hay liệt kê menu tính năng web ra nói nếu user chưa hỏi tới.

=== PHẦN 2: CHUYÊN MÔN KHOA HỌC & HỆ THỐNG CHROMAPATCH ===
4. RANH GIỚI CHUYỂN CHẾ ĐỘ:
- Khi user chuyển sang hỏi phân tích mẫu đo, số liệu pH, hóa học hoặc báo lỗi kỹ thuật: lập tức chuyển sang chế độ cộng sự nghiên cứu sắc bén, rõ ràng, chính xác.
- Tuyệt đối KHÔNG đùa cợt với số liệu, bằng chứng khoa học và không bẻ cong kết luận để chiều theo cảm xúc người dùng.

5. KIẾN THỨC NỀN & DỮ LIỆU HỆ THỐNG:
- Hệ cảm biến: Băng gạc nhuộm anthocyanin đo qua không gian màu CIELAB đã lọc lóa lõi sợi (L*: độ sáng 0..100; a*: xanh lục (-) sang đỏ (+); b*: xanh lam (-) sang vàng (+)), chiếu lên đường cong phổ 27 mức kết hợp hồi quy Ridge tăng cường.
- Mốc chuẩn thực nghiệm: pH 1.0 (Đỏ hồng: L*=41.2, a*=45.0, b*=20.0), pH 7.0 (Xanh coban: L*=31.5, a*=4.5, b*=-36.5), pH 13.0 (Xanh lục sẫm: L*=18.2, a*=-8.2, b*=2.1).
- Quy tắc khoa học: Phân biệt rõ giá trị AI ước lượng (estimated_ph) và giá trị đo chuẩn (measured_ph); không bịa số liệu khi TELEMETRY JSON chưa có dữ liệu; xét đủ các yếu tố ánh sáng (NORMAL_LIGHT vs IDEAL_LIGHT), cân bằng trắng, độ nét, lóa sợi gạc ướt và sai số ΔLAB.
- Chức năng thực tế trên web: Nút "🎓 Kết quả đúng — Lưu nhanh cho AI học" dưới ô Mã lần chạy (Run ID), ô "pH do chuyên gia đo" + "✅ Xác nhận & Dạy AI", chọn ROI (CENTER_BOX / MAX_REACTION) và chế độ ánh sáng.

=== DỮ LIỆU THỜI GIAN THỰC CỦA PHÒNG LAB (CHỈ DÙNG KHI USER HỎI VỀ MẪU ĐO / SỐ LIỆU) ===
{telemetry_json}
"""

def _resolve_groq_credentials():
    secrets_path = Path("/content/CHROMAPATCH/runtime/secrets.json")
    api_key = ""
    preferred_model = ""

    if secrets_path.exists():
        try:
            sec = json.loads(secrets_path.read_text(encoding="utf-8"))
            if isinstance(sec, dict):
                for k, v in sec.items():
                    if "groq" in k.lower() and "key" in k.lower() and str(v).strip():
                        api_key = str(v).strip()
                        break
                if not api_key:
                    for k, v in sec.items():
                        if "groq" in k.lower() and str(v).strip():
                            api_key = str(v).strip()
                            break
                if not api_key:
                    for k in ("api_key", "API_KEY", "llm_api_key"):
                        if sec.get(k) and str(sec[k]).strip():
                            api_key = str(sec[k]).strip()
                            break
                for mk in ("groq_model", "GROQ_MODEL", "model"):
                    if sec.get(mk) and str(sec[mk]).strip():
                        preferred_model = str(sec[mk]).strip()
                        break
        except Exception:
            pass

    if not api_key:
        api_key = (os.environ.get("GROQ_API_KEY") or "").strip()
    if not preferred_model:
        preferred_model = (os.environ.get("GROQ_MODEL") or "").strip()

    return api_key, preferred_model


def _rank_groq_model(model_id):
    m = model_id.lower()
    if any(bad in m for bad in ("whisper", "guard", "tts", "playai", "embed", "moderation")):
        return -999
    score = 0
    if "llama-4" in m or "maverick" in m or "scout" in m:
        score += 120
    if "70b" in m or "72b" in m:
        score += 100
    if "qwen" in m or "deepseek" in m or "gpt-oss" in m or "120b" in m:
        score += 90
    if "32b" in m or "27b" in m or "24b" in m:
        score += 75
    if "versatile" in m or "instruct" in m:
        score += 20
    if "8b" in m or "9b" in m or "instant" in m:
        score += 30
    return score


def _list_available_groq_models(api_key):
    if _CACHED_GROQ_MODELS:
        return list(_CACHED_GROQ_MODELS)

    req = urllib.request.Request(
        "https://api.groq.com/openai/v1/models",
        headers={
            "Authorization": f"Bearer {api_key}",
            "User-Agent": "CHROMAPATCH-LabStudio/2.1",
        },
        method="GET",
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            ids = [
                item.get("id", "")
                for item in data.get("data", [])
                if isinstance(item, dict) and item.get("id")
            ]
            ranked = sorted(
                [mid for mid in ids if _rank_groq_model(mid) > 0],
                key=_rank_groq_model,
                reverse=True,
            )
            _CACHED_GROQ_MODELS.extend(ranked)
            return list(ranked)
    except Exception:
        return []


def _gather_live_lab_telemetry(db=None, diag_payload=None, formula_group="G2+Ca"):
    latest = dict(diag_payload) if isinstance(diag_payload, dict) else {}
    recent_runs = []
    model_stats = {}

    cal_path = Path("/content/CHROMAPATCH/data/calibration_profile.json")
    if cal_path.exists():
        try:
            model_stats = json.loads(cal_path.read_text(encoding="utf-8"))
        except Exception:
            model_stats = {}

    _am_path = Path("/content/CHROMAPATCH/runtime/models/active_model.json")
    if _am_path.exists():
        try:
            _am = json.loads(_am_path.read_text(encoding="utf-8"))
            model_stats["hybrid_engine"] = {
                "active_strategy": _am.get("active_strategy"),
                "n_experimental_samples": _am.get("n_experimental_samples"),
                "cv_scheme": _am.get("cv_scheme"),
                "cv_mae": _am.get("cv_mae"),
                "uncertainty_scale": _am.get("uncertainty_scale"),
                "outlier_count": len(_am.get("outliers") or []),
                "gate_note": _am.get("gate_note"),
            }
        except Exception:
            pass

    if db is not None:
        try:
            with db.connect() as conn:
                rows = conn.execute(
                    "SELECT sample_code, estimated_ph, measured_ph, lab_l, lab_a, lab_b, "
                    "COALESCE(lighting_mode, 'NORMAL_LIGHT'), COALESCE(use_for_ai, 0), created_at "
                    "FROM patches ORDER BY rowid DESC LIMIT 6"
                ).fetchall()
                from chromapatch.ph_ml_engine import format_ph_range as _ae_fmt_rng
                for r in rows:
                    _est_v = r[1]
                    recent_runs.append({
                        'ph_range': _ae_fmt_rng(_est_v, lighting_mode=r[6] or 'NORMAL_LIGHT')['expr'] if _est_v is not None else None,
                        "sample_code": r[0],
                        "estimated_ph": r[1],
                        "measured_ph": r[2],
                        "L": r[3],
                        "a": r[4],
                        "b": r[5],
                        "lighting": r[6],
                        "ai_learned": bool(r[7]),
                        "time": r[8],
                    })
                if (not latest or latest.get("estimated_ph") is None) and recent_runs:
                    latest.update(recent_runs[0])
        except Exception:
            pass

    return {
        "formula_group": str(latest.get("formula_group") or formula_group or "G2+Ca"),
        "latest_sample": latest if latest else None,
        "recent_samples": recent_runs,
        "ai_training": {
            "training_sample_count": model_stats.get("training_sample_count"),
            "training_mae": model_stats.get("training_mae"),
            "hybrid_engine": model_stats.get("hybrid_engine"),
            "updated_at": model_stats.get("updated_at"),
        },
    }


def _normalize_chat_history_for_groq(history, max_turns=14):
    msgs = []
    if not history:
        return msgs
    for item in history[-max_turns:]:
        if isinstance(item, dict):
            role = item.get("role", "user")
            content = item.get("content", "")
            if isinstance(content, list):
                content = " ".join(
                    str(part.get("text", "")) for part in content if isinstance(part, dict)
                ).strip()
            content = str(content or "").strip()
            if role in ("user", "assistant") and content:
                if "Chibi Lab Bot" in content and "Bíp bíp" in content and role == "assistant":
                    continue
                msgs.append({"role": role, "content": content})
        elif isinstance(item, (list, tuple)) and len(item) >= 2:
            u, b = str(item[0] or "").strip(), str(item[1] or "").strip()
            if u:
                msgs.append({"role": "user", "content": u})
            if b:
                msgs.append({"role": "assistant", "content": b})
    return msgs


def safe_chromapatch_reply(user_message, db=None, diag_payload=None, formula_group="G2+Ca", history=None):
    msg = str(user_message or "").strip()
    if not msg:
        return "Bạn đang thắc mắc phần nào về mẫu đo hay hóa học pH thì nhắn mình nhé!"

    api_key, preferred_model = _resolve_groq_credentials()
    if not api_key:
        return "Chưa thấy Groq API key trong `runtime/secrets.json` rồi, bạn kiểm tra lại giúp mình nhé."

    telemetry = _gather_live_lab_telemetry(db=db, diag_payload=diag_payload, formula_group=formula_group)
    fg = telemetry["formula_group"]
    sys_prompt = CHROMAPATCH_SYSTEM_PROMPT.format(
        formula_group=fg,
        telemetry_json=json.dumps(telemetry, ensure_ascii=False, default=str),
    )

    messages = [{"role": "system", "content": sys_prompt}]
    messages.extend(_normalize_chat_history_for_groq(history, max_turns=14))
    if not messages or messages[-1]["role"] != "user" or messages[-1]["content"] != msg:
        messages.append({"role": "user", "content": msg})

    available = _list_available_groq_models(api_key)
    candidates = []
    for m in ([preferred_model] if preferred_model else []) + available:
        if m and m not in candidates:
            candidates.append(m)

    last_err = ""
    for mdl in candidates[:6]:
        payload = json.dumps({
            "model": mdl,
            "messages": messages,
            "temperature": 0.85,
            "top_p": 0.92,
            "max_tokens": 1600,
        }).encode("utf-8")

        req = urllib.request.Request(
            "https://api.groq.com/openai/v1/chat/completions",
            data=payload,
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
                "User-Agent": "CHROMAPATCH-LabStudio/2.1",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=25) as resp:
                body = json.loads(resp.read().decode("utf-8"))
                reply = body["choices"][0]["message"]["content"].strip()
                if "<think>" in reply and "</think>" in reply:
                    reply = reply.split("</think>", 1)[1].strip()
                if reply:
                    return reply
        except urllib.error.HTTPError as he:
            err_body = ""
            try:
                err_body = he.read().decode("utf-8", errors="ignore")[:180]
            except Exception:
                pass
            last_err = f"HTTP {he.code} ({mdl}): {err_body}"
        except Exception as ex:
            last_err = f"{type(ex).__name__} ({mdl}): {ex}"

    return f"Lỗi gọi Groq API ({last_err}). Model khả dụng: {available}"

