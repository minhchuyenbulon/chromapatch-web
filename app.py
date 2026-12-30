import inspect
import os
import sys
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parent
os.environ.setdefault("CHROMAPATCH_ROOT", str(ROOT))
os.environ.setdefault("MPLBACKEND", "Agg")
os.environ.setdefault("GRADIO_ANALYTICS_ENABLED", "False")

PORT = int(os.environ.get("PORT", "7860"))
os.environ.setdefault("GRADIO_SERVER_NAME", "0.0.0.0")
os.environ.setdefault("GRADIO_SERVER_PORT", str(PORT))

if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def _ensure_dirs():
    for rel in ("data", "data/uploads", "runtime", "runtime/models"):
        (ROOT / rel).mkdir(parents=True, exist_ok=True)
    secrets_file = ROOT / "runtime" / "secrets.json"
    if not secrets_file.exists():
        secrets_file.write_text("{}", encoding="utf-8")


def _extract_blocks(obj):
    import gradio as gr
    if isinstance(obj, gr.Blocks):
        return obj
    if isinstance(obj, (tuple, list)):
        for item in obj:
            if isinstance(item, gr.Blocks):
                return item
    if isinstance(obj, dict):
        for item in obj.values():
            if isinstance(item, gr.Blocks):
                return item
    return None


def main():
    _ensure_dirs()
    print(f"[1/4] ROOT={ROOT} | PORT={PORT} | Python={sys.version.split()[0]}", flush=True)

    import gradio as gr
    print(f"[2/4] Gradio version={gr.__version__}", flush=True)

    from chromapatch.ui import gradio_app as ui_mod  # type: ignore

    build_fn = getattr(ui_mod, "build_gradio_app", None)
    if not callable(build_fn):
        raise ImportError(
            "Không tìm thấy hàm build_gradio_app trong chromapatch.ui.gradio_app"
        )

    sig = inspect.signature(build_fn)
    print(f"[3/4] Calling build_gradio_app{sig} ...", flush=True)

    required = [
        p for p in sig.parameters.values()
        if p.default is inspect.Parameter.empty
        and p.kind in (p.POSITIONAL_ONLY, p.POSITIONAL_OR_KEYWORD, p.KEYWORD_ONLY)
    ]
    if required:
        names = [p.name for p in required]
        raise TypeError(
            f"build_gradio_app cần tham số bắt buộc: {names} (chữ ký: {sig})"
        )

    raw_app = build_fn()
    demo = _extract_blocks(raw_app)
    if demo is None:
        raise TypeError(
            f"build_gradio_app() trả về {type(raw_app).__name__}, không phải gr.Blocks"
        )

    try:
        demo.queue(max_size=10)
    except TypeError:
        try:
            demo.queue()
        except Exception as e:
            print(f"[WARN] queue() skipped: {e}", flush=True)

    launch_sig = inspect.signature(demo.launch)
    launch_kwargs = {
        "server_name": "0.0.0.0",
        "server_port": PORT,
        "share": False,
    }
    if "show_error" in launch_sig.parameters:
        launch_kwargs["show_error"] = True
    if "allowed_paths" in launch_sig.parameters:
        launch_kwargs["allowed_paths"] = [str(ROOT / "data")]
    if "inbrowser" in launch_sig.parameters:
        launch_kwargs["inbrowser"] = False

    print(f"[4/4] Launching on 0.0.0.0:{PORT} ...", flush=True)
    demo.launch(**launch_kwargs)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        print("=== CHROMAPATCH STARTUP ERROR ===", flush=True)
        traceback.print_exc()
        sys.exit(1)
