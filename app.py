import inspect
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
os.environ.setdefault("CHROMAPATCH_ROOT", str(ROOT))
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import gradio as gr
from chromapatch.ui import gradio_app as ui_mod  # type: ignore


def _resolve_demo():
    for fn_name in ("build_app", "create_app", "make_app", "get_app", "build_demo"):
        fn = getattr(ui_mod, fn_name, None)
        if callable(fn):
            sig = inspect.signature(fn)
            required = [
                p for p in sig.parameters.values()
                if p.default is inspect.Parameter.empty
                and p.kind in (p.POSITIONAL_ONLY, p.POSITIONAL_OR_KEYWORD)
            ]
            obj = fn() if len(required) == 0 else None
            if isinstance(obj, gr.Blocks):
                return obj

    for attr_name in ("demo", "app", "blocks", "ui"):
        obj = getattr(ui_mod, attr_name, None)
        if isinstance(obj, gr.Blocks):
            return obj

    raise ImportError(
        "Không tìm thấy Gradio Blocks (build_app/create_app/demo/app) trong chromapatch.ui.gradio_app"
    )


demo = _resolve_demo()

if __name__ == "__main__":
    port = int(os.environ.get("PORT", "7860"))
    try:
        demo.queue()
    except Exception:
        pass
    demo.launch(server_name="0.0.0.0", server_port=port, share=False)
