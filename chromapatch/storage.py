import sqlite3
import json
import shutil
import uuid
import zipfile
from pathlib import Path
import pandas as pd

DEFAULT_GROQ_KEY = ""


class ProjectStorage:
    def __init__(self, root_dir="/content/CHROMAPATCH"):
        self.root_dir = Path(root_dir)
        self.data_dir = self.root_dir / "data"
        self.runtime_dir = self.root_dir / "runtime"
        self.exports_dir = self.root_dir / "exports"
        self.uploads_dir = self.data_dir / "uploads"
        self.secrets_path = self.runtime_dir / "secrets.json"
        for p in [self.data_dir, self.runtime_dir, self.exports_dir, self.uploads_dir]:
            p.mkdir(parents=True, exist_ok=True)
        self._ensure_default_secrets()

    def _ensure_default_secrets(self):
        if not self.secrets_path.exists():
            self.save_secrets(
                {
                    "groq_api_key": DEFAULT_GROQ_KEY,
                    "groq_model": "llama-3.1-8b-instant",
                    "fast_low_token": True,
                }
            )

    def load_secrets(self) -> dict:
        self._ensure_default_secrets()
        try:
            data = json.loads(self.secrets_path.read_text(encoding="utf-8"))
            if not data.get("groq_api_key"):
                data["groq_api_key"] = DEFAULT_GROQ_KEY
            data.setdefault("groq_model", "llama-3.1-8b-instant")
            data.setdefault("fast_low_token", True)
            return data
        except Exception:
            return {
                "groq_api_key": DEFAULT_GROQ_KEY,
                "groq_model": "llama-3.1-8b-instant",
                "fast_low_token": True,
            }

    def save_secrets(self, cfg: dict):
        self.secrets_path.parent.mkdir(parents=True, exist_ok=True)
        self.secrets_path.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")

    def resolve_path(self, raw_path):
        """Giải mã đường dẫn ảnh chính xác ngay cả khi giải nén .zip sang thư mục/máy khác."""
        if not raw_path:
            return None
        p = Path(str(raw_path))
        if p.exists():
            return p
        parts = p.parts
        if "data" in parts:
            idx = parts.index("data")
            cand = self.root_dir / Path(*parts[idx:])
            if cand.exists():
                return cand
        cand2 = self.uploads_dir / p.name
        if cand2.exists():
            return cand2
        return None

    def save_uploaded_image(self, src_path, event_id: str = None) -> str:
        """Lưu bản sao ảnh độc lập theo từng mã sự kiện (chống ghi đè clipboard.png)."""
        if isinstance(src_path, str) or hasattr(src_path, "__fspath__"):
            src = Path(src_path)
        elif hasattr(src_path, "path") and src_path.path:
            src = Path(src_path.path)
        elif hasattr(src_path, "name"):
            src = Path(src_path.name)
        else:
            src = Path(str(src_path))
        ext = src.suffix.lower() if src.suffix else ".png"
        if ext not in (".png", ".jpg", ".jpeg", ".webp", ".bmp", ".jfif"):
            ext = ".png"
        tag = (event_id or f"IMG-{uuid.uuid4().hex[:10].upper()}").strip()
        event_dir = self.uploads_dir / tag
        event_dir.mkdir(parents=True, exist_ok=True)
        dest = event_dir / f"original{ext}"
        if not src.exists():
            raise FileNotFoundError(f"Không tìm thấy tệp ảnh nguồn: {src}")
        if src.resolve() != dest.resolve():
            shutil.copy2(src, dest)
        return str(dest)

    def save_event_visual_artifacts(self, event_id: str, orig_pil=None, crop_pil=None) -> dict:
        """Lưu đồng bộ ảnh gốc kèm khung ROI & ảnh miếng gạc đã cắt gọn cho từng lần đo."""
        tag = (event_id or f"IMG-{uuid.uuid4().hex[:10].upper()}").strip()
        event_dir = self.uploads_dir / tag
        event_dir.mkdir(parents=True, exist_ok=True)
        out = {"roi_preview_path": None, "cropped_image_path": None}
        if orig_pil is not None:
            p_prev = event_dir / "roi_preview.png"
            orig_pil.save(str(p_prev), format="PNG")
            out["roi_preview_path"] = str(p_prev)
        if crop_pil is not None:
            p_crop = event_dir / "cropped_gauze.png"
            crop_pil.save(str(p_crop), format="PNG")
            out["cropped_image_path"] = str(p_crop)
        return out

    def _sqlite_backup_to_file(self, src_db: Path, dst_db: Path) -> bool:
        try:
            dst_db.parent.mkdir(parents=True, exist_ok=True)
            with sqlite3.connect(str(src_db), timeout=30.0) as sconn:
                try:
                    sconn.execute("PRAGMA wal_checkpoint(PASSIVE)")
                except Exception:
                    pass
                with sqlite3.connect(str(dst_db), timeout=30.0) as dconn:
                    sconn.backup(dconn)
            return dst_db.exists() and dst_db.stat().st_size > 0
        except Exception:
            return False


    def create_backup_zip(self, include_code: bool = True) -> str:
        import datetime, shutil, sqlite3, zipfile
        from pathlib import Path

        root = Path(getattr(self, "root_dir", None) or getattr(self, "base_dir", None) or Path(__file__).resolve().parents[1])
        if not (root / "app.py").exists() and (root.parent / "app.py").exists():
            root = root.parent

        out_dir = Path(getattr(self, "exports_dir", None) or (root / "exports"))
        out_dir.mkdir(parents=True, exist_ok=True)
        stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        kind = "full" if include_code else "data"
        out_zip = out_dir / f"chromapatch_{kind}_backup_{stamp}.zip"

        snap_dir = Path("/tmp/cp_storage_zip_snap")
        shutil.rmtree(snap_dir, ignore_errors=True)
        snap_dir.mkdir(parents=True, exist_ok=True)

        skip_dirs = {"__pycache__", ".git", "exports"}
        code_exts = {".py", ".js", ".css", ".html", ".json", ".toml", ".cfg", ".ini", ".md"}

        with zipfile.ZipFile(out_zip, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
            for f in sorted(root.rglob("*")):
                rel = f.relative_to(root)
                if any(part in skip_dirs or ".bak" in part for part in rel.parts):
                    continue
                if not f.is_file() or f.is_symlink() or f.suffix == ".pyc":
                    continue
                if not include_code and f.suffix.lower() in code_exts:
                    continue
                if f.name == "chromapatch.db" or f.suffix == ".db":
                    snap_db = snap_dir / f.name
                    try:
                        s_conn = sqlite3.connect(str(f))
                        d_conn = sqlite3.connect(str(snap_db))
                        s_conn.backup(d_conn)
                        d_conn.close()
                        s_conn.close()
                        zf.write(snap_db, arcname=str(rel))
                        continue
                    except Exception:
                        pass
                try:
                    zf.write(f, arcname=str(rel))
                except Exception:
                    continue

        return str(out_zip)
    def export_table_file(self, rows: list) -> str:
        df = pd.DataFrame(rows)
        xlsx_path = self.exports_dir / "chromapatch_measurements.xlsx"
        try:
            df.to_excel(xlsx_path, index=False)
            return str(xlsx_path)
        except Exception:
            csv_path = self.exports_dir / "chromapatch_measurements.csv"
            df.to_csv(csv_path, index=False, encoding="utf-8-sig")
            return str(csv_path)

    def sync_google_drive(self) -> str:
        from google.colab import drive

        drive.mount("/content/drive", force_remount=False)
        vault = Path("/content/drive/MyDrive/CHROMAPATCH_Vault")
        vault.mkdir(parents=True, exist_ok=True)
        copied = 0
        for src in sorted(self.root_dir.rglob("*")):
            if src.is_file() and "__pycache__" not in src.parts and not src.name.endswith(".pyc"):
                rel = src.relative_to(self.root_dir)
                dst = vault / rel
                dst.parent.mkdir(parents=True, exist_ok=True)
                if not dst.exists() or src.stat().st_mtime > dst.stat().st_mtime:
                    shutil.copy2(src, dst)
                    copied += 1
        return f"Đã đồng bộ {copied} tệp mới lên Google Drive (`MyDrive/CHROMAPATCH_Vault`)."
