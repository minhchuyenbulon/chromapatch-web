import importlib
import inspect
import os
import runpy
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
os.environ.setdefault("CHROMAPATCH_ROOT", str(ROOT))
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import gradio as gr


def _find_blocks_in_module(mod):
    # 1. Thử các hàm tạo app phổ biến (kể cả không có type annotation gr.Blocks)
    for name, val in inspect.getmembers(mod):
        if not callable(val) or name.startswith("_"):
            continue
        if any(k in name.lower() for k in ("build", "create", "make", "get", "app", "ui", "demo")):
            try:
                sig = inspect.signature(val)
                required = [
                    p for p in sig.parameters.values()
                    if p.default is inspect.Parameter.empty
                    and p.kind in (p.POSITIONAL_ONLY, p.POSITIONAL_OR_KEYWORD)
                ]
                if len(required) == 0:
                    res = val()
                    if isinstance(res, gr.Blocks):
                        return res
            except Exception:
                continue

    # 2. Thử các biến Gradio Blocks có sẵn
    for name in ("demo", "app", "blocks", "ui", "interface", "gradio_app"):
        obj = getattr(mod, name, None)
        if isinstance(obj, gr.Blocks):
            return obj

    # 3. Quét mọi thuộc tính là gr.Blocks
    for _, obj in inspect.getmembers(mod):
        if isinstance(obj, gr.Blocks):
            return obj
    return None


def _run_module_as_main(mod_name: str):
    rel = Path(*mod_name.split(".")).with_suffix(".py")
    target = ROOT / rel
    if target.exists():
        os.environ["GRADIO_SERVER_NAME"] = "0.0.0.0"
        os.environ["GRADIO_SERVER_PORT"] = os.environ.get("PORT", "7860")
        runpy.run_path(str(target), run_name="__main__")
        return True
    return False


def main():
    candidates = [
        "chromapatch.ui.gradio_app",
        "chromapatch.gradio_app",
        "chromapatch.app",
        "chromapatch.web_app",
    ]
    last_err = None
    for mod_name in candidates:
        try:
            mod = importlib.import_module(mod_name)
            blocks = _find_blocks_in_module(mod)
            if blocks is not None:
                port = int(os.environ.get("PORT", "7860"))
                try:
                    blocks.queue()
                except Exception:
                    pass
                blocks.launch(server_name="0.0.0.0", server_port=port, share=False)
                return
            if _run_module_as_main(mod_name):
                return
        except Exception as e:
            last_err = e

    # In danh sách tên có trong chromapatch.ui.gradio_app để dễ sửa chính xác
    try:
        ui_mod = importlib.import_module("chromapatch.ui.gradio_app")
        attrs = [k for k in dir(ui_mod) if not k.startswith("__")]
    except Exception as e:
        attrs = [f"import_err: {e}"]

    raise ImportError(
        f"Không tìm thấy Gradio Blocks. Last error: {last_err}. "
        f"Attrs in chromapatch.ui.gradio_app: {attrs}"
    )


if __name__ == "__main__":
    main()
