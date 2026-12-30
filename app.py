from contextlib import contextmanager
import importlib
import inspect
import json
import os
import sqlite3
import sys
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parent
os.environ.setdefault("CHROMAPATCH_ROOT", str(ROOT))
os.environ.setdefault("MPLBACKEND", "Agg")
os.environ.setdefault("GRADIO_ANALYTICS_ENABLED", "False")

PORT = int(os.environ.get("PORT", "10000"))
os.environ.setdefault("GRADIO_SERVER_NAME", "0.0.0.0")
os.environ.setdefault("GRADIO_SERVER_PORT", str(PORT))

if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def _ensure_dirs():
    for rel in ("data", "data/uploads", "runtime", "runtime/models", "runtime/exports"):
        (ROOT / rel).mkdir(parents=True, exist_ok=True)
    secrets_file = ROOT / "runtime" / "secrets.json"
    if not secrets_file.exists():
        secrets_file.write_text("{}", encoding="utf-8")


def _instantiate_from_module(mod_names, class_names, fallback_factory):
    for mod_name in mod_names:
        try:
            mod = importlib.import_module(mod_name)
        except Exception:
            continue
        for cls_name in class_names:
            cls = getattr(mod, cls_name, None)
            if not callable(cls):
                continue
            for args, kwargs in (
                ((), {}),
                ((ROOT / "data" / "chromapatch.db",), {}),
                ((str(ROOT / "data" / "chromapatch.db"),), {}),
                ((ROOT,), {}),
                ((str(ROOT),), {}),
                ((), {"root_dir": ROOT}),
                ((), {"base_dir": ROOT}),
            ):
                try:
                    sig = inspect.signature(cls)
                    req = [
                        p for p in sig.parameters.values()
                        if p.default is inspect.Parameter.empty
                        and p.kind in (p.POSITIONAL_ONLY, p.POSITIONAL_OR_KEYWORD)
                    ]
                    if len(args) < len(req) and not any(
                        p.kind == p.VAR_POSITIONAL for p in sig.parameters.values()
                    ):
                        continue
                    obj = cls(*args, **kwargs)
                    print(f"[INIT] {mod_name}.{cls_name} -> OK", flush=True)
                    return obj
                except Exception:
                    continue
    obj = fallback_factory()
    print(f"[INIT] fallback -> {type(obj).__name__}", flush=True)
    return obj


class _SafeDict(dict):
    def __getitem__(self, key):
        return super().get(key, 0)


class _FallbackDB:
    def __init__(self, db_path: Path):
        self.db_path = Path(db_path)
        self.conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        self.conn.row_factory = sqlite3.Row

    @contextmanager
    def connect(self):
        try:
            yield self.conn
            self.conn.commit()
        except Exception:
            self.conn.rollback()
            raise

    @contextmanager
    def connection(self):
        with self.connect() as conn:
            yield conn

    def get_conn(self):
        return self.conn

    def execute(self, *args, **kwargs):
        return self.conn.execute(*args, **kwargs)

    def commit(self):
        return self.conn.commit()

    def close(self):
        return self.conn.close()

    def __getattr__(self, name):
        low = name.lower()
        if any(k in low for k in ("kpi", "stats", "summary", "counts", "metrics", "info")):
            return lambda *a, **kw: _SafeDict({"patches": 0, "samples": 0, "models": 0, "records": 0, "events": 0})
        if any(k in low for k in ("list", "all", "rows", "history", "records", "models")):
            return lambda *a, **kw: []
        return lambda *a, **kw: None


class _FallbackStorage:
    def __init__(self, root: Path):
        self.root = Path(root)
        self.uploads_dir = self.root / "data" / "uploads"
        self.models_dir = self.root / "runtime" / "models"
        self.exports_dir = self.root / "runtime" / "exports"
        self.secrets_path = self.root / "runtime" / "secrets.json"

    def ensure_dirs(self):
        _ensure_dirs()

    def load_secrets(self):
        if not self.secrets_path.exists():
            return {}
        try:
            data = json.loads(self.secrets_path.read_text(encoding="utf-8"))
            return data if isinstance(data, dict) else {}
        except Exception:
            return {}

    def save_secrets(self, data: dict):
        self.secrets_path.parent.mkdir(parents=True, exist_ok=True)
        safe = data if isinstance(data, dict) else {}
        self.secrets_path.write_text(json.dumps(safe, ensure_ascii=False, indent=2), encoding="utf-8")
        return safe

    def load_json(self, path, default=None):
        p = Path(path)
        if not p.is_absolute():
            p = self.root / p
        if not p.exists():
            return {} if default is None else default
        try:
            return json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            return {} if default is None else default

    def save_json(self, path, data):
        p = Path(path)
        if not p.is_absolute():
            p = self.root / p
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

    def __getattr__(self, name):
        return lambda *a, **kw: None


def _patch_kpi_if_needed(ui_mod):
    kpi_fn = getattr(ui_mod, "_kpi_html", None)
    if not callable(kpi_fn):
        return
    def _safe_kpi(*args, **kwargs):
        try:
            res = kpi_fn(*args, **kwargs)
            return res if isinstance(res, str) else ""
        except TypeError as e:
            if "NoneType" in str(e):
                return (
                    "<div class='cp-kpi-row'>"
                    "<div class='cp-kpi-card'><b>Mẫu CSDL:</b> 0</div>"
                    "<div class='cp-kpi-card'><b>Trạng thái:</b> Sẵn sàng</div>"
                    "</div>"
                )
            raise
    setattr(ui_mod, "_kpi_html", _safe_kpi)


def _inject_ui_assets(demo, ui_mod):
    import gradio as gr
    css = getattr(ui_mod, "CP_CSS", "") or ""
    head_js = getattr(ui_mod, "CP_HEAD_JS", "") or ""
    if css or head_js:
        with demo:
            if css and not getattr(demo, "_cp_css_injected", False):
                gr.HTML(f"<style>{css}</style>", visible=True)
                setattr(demo, "_cp_css_injected", True)
            if head_js and not getattr(demo, "_cp_js_injected", False):
                gr.HTML(f"<script>{head_js}</script>", visible=True)
                setattr(demo, "_cp_js_injected", True)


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

    db = _instantiate_from_module(
        mod_names=("chromapatch.db", "chromapatch.database", "chromapatch.storage"),
        class_names=("Database", "DB", "SQLiteStore", "StorageDB", "ChromapatchDB"),
        fallback_factory=lambda: _FallbackDB(ROOT / "data" / "chromapatch.db"),
    )
    storage = _instantiate_from_module(
        mod_names=("chromapatch.storage", "chromapatch.io_storage"),
        class_names=("Storage", "StorageManager", "ArtifactStorage", "FileStorage"),
        fallback_factory=lambda: _FallbackStorage(ROOT),
    )

    from chromapatch.ui import gradio_app as ui_mod  # type: ignore
    _patch_kpi_if_needed(ui_mod)

    build_fn = getattr(ui_mod, "build_gradio_app", None)
    if not callable(build_fn):
        raise ImportError("Không tìm thấy build_gradio_app trong chromapatch.ui.gradio_app")

    print("[3/4] Calling build_gradio_app(db, storage) ...", flush=True)
    raw_app = build_fn(db, storage)
    demo = _extract_blocks(raw_app)
    if demo is None:
        raise TypeError(f"build_gradio_app trả về {type(raw_app).__name__}, không phải gr.Blocks")

    _inject_ui_assets(demo, ui_mod)

    try:
        demo.queue(max_size=10)
    except Exception as e:
        print(f"[WARN] queue skipped: {e}", flush=True)

    launch_sig = inspect.signature(demo.launch)
    launch_kwargs = {
        "server_name": "0.0.0.0",
        "server_port": PORT,
        "share": False,
    }
    if "show_error" in launch_sig.parameters:
        launch_kwargs["show_error"] = True
    if "allowed_paths" in launch_sig.parameters:
        launch_kwargs["allowed_paths"] = [str(ROOT), str(ROOT / "data"), str(ROOT / "runtime")]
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
