import json
import re
import sqlite3
import uuid
from pathlib import Path
from .time_utils import utc_now_iso


class DatabaseManager:
    def __init__(self, db_path="/content/CHROMAPATCH/data/chromapatch.db"):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()
        self._migrate_and_repair_schema()

    def connect(self):
        conn = sqlite3.connect(str(self.db_path), timeout=30.0, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL;")
        return conn

    def _table_cols(self, conn, table_name: str) -> set:
        try:
            return {r[1] for r in conn.execute(f"PRAGMA table_info({table_name})").fetchall()}
        except Exception:
            return set()

    def _init_schema(self):
        with self.connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS batches (
                    batch_id TEXT PRIMARY KEY,
                    batch_name TEXT,
                    formula_group TEXT,
                    provenance TEXT,
                    created_at TEXT
                );
                CREATE TABLE IF NOT EXISTS patches (
                    patch_id TEXT PRIMARY KEY,
                    batch_id TEXT,
                    sample_code TEXT,
                    formula_group TEXT,
                    assay_type TEXT,
                    substrate_type TEXT,
                    nominal_ph REAL,
                    measured_ph REAL,
                    estimated_ph REAL,
                    predicted_class TEXT,
                    confidence REAL,
                    delta_e2000 REAL,
                    method_used TEXT,
                    lighting_mode TEXT,
                    lab_l REAL,
                    lab_a REAL,
                    lab_b REAL,
                    use_for_ai INTEGER DEFAULT 0,
                    provenance TEXT,
                    created_at TEXT
                );
                CREATE TABLE IF NOT EXISTS observation_events (
                    event_id TEXT PRIMARY KEY,
                    patch_id TEXT,
                    time_min REAL,
                    is_baseline INTEGER,
                    baseline_event_id TEXT,
                    observed_ph REAL,
                    predicted_class TEXT,
                    confidence REAL,
                    method_used TEXT,
                    lighting_mode TEXT,
                    roi_json TEXT,
                    image_path TEXT,
                    roi_preview_path TEXT,
                    cropped_image_path TEXT,
                    provenance TEXT,
                    created_at TEXT
                );
                CREATE TABLE IF NOT EXISTS color_features (
                    event_id TEXT PRIMARY KEY,
                    lab_l REAL,
                    lab_a REAL,
                    lab_b REAL,
                    delta_e2000 REAL,
                    predicted_class TEXT,
                    estimated_ph REAL,
                    confidence REAL,
                    anchor_label TEXT,
                    roi_json TEXT,
                    provenance TEXT,
                    created_at TEXT
                );
                CREATE TABLE IF NOT EXISTS analysis_runs (
                    run_id TEXT PRIMARY KEY,
                    observation_event_id TEXT,
                    event_id TEXT,
                    method_used TEXT,
                    engine_used TEXT,
                    model_id TEXT,
                    predicted_class TEXT,
                    estimated_ph REAL,
                    confidence REAL,
                    details_json TEXT,
                    created_at TEXT
                );
                CREATE TABLE IF NOT EXISTS ml_models (
                    model_id TEXT PRIMARY KEY,
                    model_name TEXT,
                    algorithm TEXT,
                    accuracy REAL,
                    artifact_path TEXT,
                    is_active INTEGER,
                    approval_status TEXT,
                    created_at TEXT
                );
                """
            )
            self.ensure_color_memory_table(conn=conn)

    def _migrate_and_repair_schema(self):
        """Tự động bổ sung cột còn thiếu cho DB cũ và khôi phục dữ liệu pH/ảnh bị lệch cột."""
        alters = [
            "ALTER TABLE patches ADD COLUMN estimated_ph REAL",
            "ALTER TABLE patches ADD COLUMN predicted_class TEXT",
            "ALTER TABLE patches ADD COLUMN confidence REAL",
            "ALTER TABLE patches ADD COLUMN delta_e2000 REAL",
            "ALTER TABLE patches ADD COLUMN method_used TEXT",
            "ALTER TABLE patches ADD COLUMN lighting_mode TEXT",
            "ALTER TABLE patches ADD COLUMN lab_l REAL",
            "ALTER TABLE patches ADD COLUMN lab_a REAL",
            "ALTER TABLE patches ADD COLUMN lab_b REAL",
            "ALTER TABLE patches ADD COLUMN use_for_ai INTEGER DEFAULT 0",
            "ALTER TABLE observation_events ADD COLUMN predicted_class TEXT",
            "ALTER TABLE observation_events ADD COLUMN confidence REAL",
            "ALTER TABLE observation_events ADD COLUMN method_used TEXT",
            "ALTER TABLE observation_events ADD COLUMN lighting_mode TEXT",
            "ALTER TABLE observation_events ADD COLUMN roi_json TEXT",
            "ALTER TABLE observation_events ADD COLUMN roi_preview_path TEXT",
            "ALTER TABLE observation_events ADD COLUMN cropped_image_path TEXT",
            "ALTER TABLE color_features ADD COLUMN predicted_class TEXT",
            "ALTER TABLE color_features ADD COLUMN estimated_ph REAL",
            "ALTER TABLE color_features ADD COLUMN confidence REAL",
            "ALTER TABLE color_features ADD COLUMN anchor_label TEXT",
            "ALTER TABLE color_features ADD COLUMN roi_json TEXT",
            "ALTER TABLE analysis_runs ADD COLUMN event_id TEXT",
            "ALTER TABLE analysis_runs ADD COLUMN engine_used TEXT",
            "ALTER TABLE analysis_runs ADD COLUMN model_id TEXT",
            "ALTER TABLE analysis_runs ADD COLUMN details_json TEXT",
        ]
        with self.connect() as conn:
            for stmt in alters:
                try:
                    conn.execute(stmt)
                except Exception:
                    pass
            self._repair_legacy_records_in_conn(conn)
            conn.commit()

    def _repair_legacy_records_in_conn(self, conn):
        p_cols = self._table_cols(conn, "patches")
        e_cols = self._table_cols(conn, "observation_events")
        f_cols = self._table_cols(conn, "color_features")
        r_cols = self._table_cols(conn, "analysis_runs")

        # 1. Dọn giá trị 0.0 giả ở measured_ph / nominal_ph khi người dùng bỏ trống ô nhập liệu
        if {"measured_ph", "provenance"}.issubset(p_cols):
            use_ai_cond = "AND COALESCE(use_for_ai, 0) = 0" if "use_for_ai" in p_cols else ""
            nom_cond = "AND COALESCE(nominal_ph, 0.0) = 0.0" if "nominal_ph" in p_cols else ""
            conn.execute(
                f"UPDATE patches SET measured_ph = NULL WHERE provenance = 'real_experimental' AND measured_ph = 0.0 {nom_cond} {use_ai_cond}"
            )
            if "nominal_ph" in p_cols:
                conn.execute(
                    "UPDATE patches SET nominal_ph = NULL WHERE provenance = 'real_experimental' AND nominal_ph = 0.0 AND measured_ph IS NULL"
                )

        # 2. Khôi phục các bản ghi analysis_runs cũ bị lệch cột
        valid_classes = {"ACIDIC", "NEAR_NEUTRAL", "ALKALINE"}
        if r_cols and {"run_id", "estimated_ph"}.issubset(r_cols):
            runs = conn.execute("SELECT rowid, * FROM analysis_runs").fetchall()
            for row in runs:
                rd = dict(row)
                r_rowid = rd["rowid"]
                raw_eid = rd.get("event_id") or rd.get("observation_event_id")
                raw_cat = str(rd.get("created_at") or "")
                raw_eng = str(rd.get("engine_used") or "")
                raw_mid = str(rd.get("model_id") or "")
                raw_cls = str(rd.get("predicted_class") or "")
                raw_conf = rd.get("confidence")

                fixed_eid = raw_eid
                fixed_cat = raw_cat
                fixed_cls = raw_cls if raw_cls in valid_classes else None
                fixed_conf = None

                if raw_cat.startswith("EVT-"):
                    fixed_eid = raw_cat
                    fixed_cat = ""
                for cand in (raw_cls, raw_eng, raw_mid):
                    if cand in valid_classes:
                        fixed_cls = cand
                        break
                for cand_num in (raw_conf, raw_cls):
                    try:
                        if cand_num is not None and str(cand_num).strip() != "":
                            v = float(cand_num)
                            if 0.0 <= v <= 1.0:
                                fixed_conf = v
                                break
                    except Exception:
                        pass

                if fixed_eid:
                    conn.execute(
                        """
                        UPDATE analysis_runs
                        SET observation_event_id = ?,
                            event_id = ?,
                            predicted_class = COALESCE(?, predicted_class),
                            confidence = COALESCE(?, confidence),
                            created_at = COALESCE(NULLIF(?, ''), created_at)
                        WHERE rowid = ?
                        """,
                        (fixed_eid, fixed_eid, fixed_cls, fixed_conf, fixed_cat, r_rowid),
                    )

        # 3. Đồng bộ ngược estimated_ph, LAB, ΔE*00, predicted_class, confidence giữa 4 bảng
        if p_cols and e_cols:
            p_id_col = "patch_id" if "patch_id" in p_cols else "id"
            e_id_col = "event_id" if "event_id" in e_cols else "id"
            e_pid_col = "patch_id" if "patch_id" in e_cols else p_id_col

            events = conn.execute("SELECT rowid, * FROM observation_events").fetchall()
            for ev_row in events:
                ed = dict(ev_row)
                eid = ed.get(e_id_col)
                pid = ed.get(e_pid_col)
                if not eid:
                    continue

                p_row = conn.execute(f"SELECT * FROM patches WHERE {p_id_col} = ? LIMIT 1", (pid,)).fetchone() if pid else None
                pd_d = dict(p_row) if p_row else {}

                cf_row = None
                if f_cols:
                    f_eid_col = "event_id" if "event_id" in f_cols else e_id_col
                    cf_row = conn.execute(
                        f"SELECT * FROM color_features WHERE {f_eid_col} = ? ORDER BY rowid DESC LIMIT 1",
                        (eid,),
                    ).fetchone()
                cd = dict(cf_row) if cf_row else {}

                ar_row = None
                if r_cols:
                    ar_row = conn.execute(
                        "SELECT * FROM analysis_runs WHERE event_id = ? OR observation_event_id = ? ORDER BY rowid DESC LIMIT 1",
                        (eid, eid),
                    ).fetchone()
                ad = dict(ar_row) if ar_row else {}

                est_ph = (
                    pd_d.get("estimated_ph")
                    if pd_d.get("estimated_ph") is not None
                    else (
                        cd.get("estimated_ph")
                        if cd.get("estimated_ph") is not None
                        else (
                            ad.get("estimated_ph")
                            if ad.get("estimated_ph") is not None
                            else (
                                ed.get("observed_ph")
                                if (ed.get("observed_ph") is not None and float(ed.get("observed_ph")) > 0.0)
                                else None
                            )
                        )
                    )
                )

                pred_cls = None
                for c_cand in (pd_d.get("predicted_class"), cd.get("predicted_class"), ad.get("predicted_class"), ed.get("predicted_class")):
                    if c_cand in valid_classes:
                        pred_cls = c_cand
                        break
                if pred_cls is None and est_ph is not None:
                    v_ph = float(est_ph)
                    pred_cls = "ACIDIC" if v_ph < 6.0 else ("ALKALINE" if v_ph > 8.0 else "NEAR_NEUTRAL")

                conf = pd_d.get("confidence") if pd_d.get("confidence") is not None else (cd.get("confidence") if cd.get("confidence") is not None else ad.get("confidence"))
                m_used = pd_d.get("method_used") or ad.get("method_used") or ed.get("method_used")
                ll = cd.get("lab_l") if cd.get("lab_l") is not None else pd_d.get("lab_l")
                la = cd.get("lab_a") if cd.get("lab_a") is not None else pd_d.get("lab_a")
                lb = cd.get("lab_b") if cd.get("lab_b") is not None else pd_d.get("lab_b")
                de00 = cd.get("delta_e2000") if cd.get("delta_e2000") is not None else pd_d.get("delta_e2000")
                roi_j = ed.get("roi_json") or cd.get("roi_json")

                if est_ph is not None:
                    conn.execute(
                        f"UPDATE observation_events SET observed_ph = ?, predicted_class = COALESCE(?, predicted_class), confidence = COALESCE(?, confidence), method_used = COALESCE(?, method_used), roi_json = COALESCE(?, roi_json) WHERE {e_id_col} = ?",
                        (float(est_ph), pred_cls, conf, m_used, roi_j, eid),
                    )
                    if pid and p_row:
                        conn.execute(
                            f"""
                            UPDATE patches
                            SET estimated_ph = ?,
                                predicted_class = COALESCE(?, predicted_class),
                                confidence = COALESCE(?, confidence),
                                delta_e2000 = COALESCE(?, delta_e2000),
                                method_used = COALESCE(?, method_used),
                                lab_l = COALESCE(?, lab_l),
                                lab_a = COALESCE(?, lab_a),
                                lab_b = COALESCE(?, lab_b)
                            WHERE {p_id_col} = ?
                            """,
                            (float(est_ph), pred_cls, conf, de00, m_used, ll, la, lb, pid),
                        )
                    if cf_row:
                        f_eid_col = "event_id" if "event_id" in f_cols else e_id_col
                        conn.execute(
                            f"UPDATE color_features SET estimated_ph = ?, predicted_class = COALESCE(?, predicted_class), confidence = COALESCE(?, confidence) WHERE {f_eid_col} = ?",
                            (float(est_ph), pred_cls, conf, eid),
                        )

    def save_complete_diagnostic_result(
        self,
        *,
        patch_id: str,
        event_id: str,
        sample_code: str,
        formula_group: str,
        estimated_ph: float,
        predicted_class: str,
        confidence: float,
        lab_l: float,
        lab_a: float,
        lab_b: float,
        delta_e2000: float,
        method_used: str,
        lighting_mode: str = "NORMAL_LIGHT",
        anchor_label: str = "",
        roi_json: str = None,
        image_path: str = None,
        roi_preview_path: str = None,
        cropped_image_path: str = None,
        measured_ph=None,
        nominal_ph=None,
    ):
        """Ghi đồng bộ 100% dữ liệu chẩn đoán & đường dẫn ảnh vào cả 4 bảng SQLite."""
        with self.connect() as conn:
            p_cols = self._table_cols(conn, "patches")
            e_cols = self._table_cols(conn, "observation_events")
            f_cols = self._table_cols(conn, "color_features")
            r_cols = self._table_cols(conn, "analysis_runs")

            p_id_col = "patch_id" if "patch_id" in p_cols else "id"
            e_id_col = "event_id" if "event_id" in e_cols else "id"

            if p_cols and patch_id:
                conn.execute(
                    f"""
                    UPDATE patches
                    SET sample_code = COALESCE(NULLIF(?, ''), sample_code),
                        formula_group = COALESCE(NULLIF(?, ''), formula_group),
                        estimated_ph = ?,
                        predicted_class = ?,
                        confidence = ?,
                        delta_e2000 = ?,
                        method_used = ?,
                        lighting_mode = ?,
                        lab_l = ?,
                        lab_a = ?,
                        lab_b = ?,
                        measured_ph = COALESCE(?, measured_ph),
                        nominal_ph = COALESCE(?, nominal_ph)
                    WHERE {p_id_col} = ?
                    """,
                    (
                        sample_code,
                        formula_group,
                        float(estimated_ph),
                        str(predicted_class),
                        float(confidence),
                        float(delta_e2000),
                        str(method_used),
                        str(lighting_mode or "NORMAL_LIGHT"),
                        float(lab_l),
                        float(lab_a),
                        float(lab_b),
                        float(measured_ph) if measured_ph is not None else None,
                        float(nominal_ph) if nominal_ph is not None else None,
                        patch_id,
                    ),
                )

            if e_cols and event_id:
                conn.execute(
                    f"""
                    UPDATE observation_events
                    SET observed_ph = ?,
                        predicted_class = ?,
                        confidence = ?,
                        method_used = ?,
                        lighting_mode = ?,
                        roi_json = COALESCE(?, roi_json),
                        image_path = COALESCE(?, image_path),
                        roi_preview_path = COALESCE(?, roi_preview_path),
                        cropped_image_path = COALESCE(?, cropped_image_path)
                    WHERE {e_id_col} = ?
                    """,
                    (
                        float(estimated_ph),
                        str(predicted_class),
                        float(confidence),
                        str(method_used),
                        str(lighting_mode or "NORMAL_LIGHT"),
                        roi_json,
                        image_path,
                        roi_preview_path,
                        cropped_image_path,
                        event_id,
                    ),
                )

            if f_cols and event_id:
                f_eid_col = "event_id" if "event_id" in f_cols else e_id_col
                conn.execute(
                    f"""
                    UPDATE color_features
                    SET lab_l = ?,
                        lab_a = ?,
                        lab_b = ?,
                        delta_e2000 = ?,
                        predicted_class = ?,
                        estimated_ph = ?,
                        confidence = ?,
                        anchor_label = COALESCE(NULLIF(?, ''), anchor_label),
                        roi_json = COALESCE(?, roi_json)
                    WHERE {f_eid_col} = ?
                    """,
                    (
                        float(lab_l),
                        float(lab_a),
                        float(lab_b),
                        float(delta_e2000),
                        str(predicted_class),
                        float(estimated_ph),
                        float(confidence),
                        str(anchor_label or ""),
                        roi_json,
                        event_id,
                    ),
                )

            if r_cols and event_id:
                conn.execute(
                    """
                    UPDATE analysis_runs
                    SET estimated_ph = ?,
                        predicted_class = ?,
                        confidence = ?,
                        method_used = ?,
                        engine_used = ?
                    WHERE event_id = ? OR observation_event_id = ?
                    """,
                    (
                        float(estimated_ph),
                        str(predicted_class),
                        float(confidence),
                        str(method_used),
                        str(method_used),
                        event_id,
                        event_id,
                    ),
                )
            conn.commit()

    def audit_fix_and_sort_database(self) -> dict:
        stats = {"total_valid": 0, "removed_broken": 0, "renamed_codes": 0, "synced_rows": 0}
        with self.connect() as conn:
            self._repair_legacy_records_in_conn(conn)
            p_cols = self._table_cols(conn, "patches")
            e_cols = self._table_cols(conn, "observation_events")
            f_cols = self._table_cols(conn, "color_features")
            if not p_cols:
                return stats

            p_id_col = "patch_id" if "patch_id" in p_cols else ("id" if "id" in p_cols else "rowid")

            if e_cols:
                e_id_col = "event_id" if "event_id" in e_cols else ("id" if "id" in e_cols else "rowid")
                e_pid_col = "patch_id" if "patch_id" in e_cols else p_id_col
                cur_orphan = conn.execute(
                    f"DELETE FROM observation_events WHERE {e_pid_col} IS NULL OR TRIM(CAST({e_pid_col} AS TEXT)) = '' "
                    f"OR {e_pid_col} NOT IN (SELECT {p_id_col} FROM patches WHERE {p_id_col} IS NOT NULL)"
                )
                stats["removed_broken"] += max(0, cur_orphan.rowcount or 0)

                if f_cols:
                    f_eid_col = "event_id" if "event_id" in f_cols else e_id_col
                    cur_cf = conn.execute(
                        f"DELETE FROM color_features WHERE {f_eid_col} IS NULL "
                        f"OR {f_eid_col} NOT IN (SELECT {e_id_col} FROM observation_events WHERE {e_id_col} IS NOT NULL)"
                    )
                    stats["removed_broken"] += max(0, cur_cf.rowcount or 0)

            order_col = "created_at ASC, rowid ASC" if "created_at" in p_cols else "rowid ASC"
            rows = conn.execute(f"SELECT rowid, {p_id_col}, sample_code FROM patches ORDER BY {order_col}").fetchall()

            used_codes = set()
            next_tn_idx = 1

            for r_rowid, pid, sc_raw in rows:
                sc = str(sc_raw or "").strip()
                need_rename = (not sc) or (sc in used_codes) or (sc.upper() in ("TN2-01", "SAMPLE", "MAU"))
                if need_rename:
                    m_pref = re.match(r"^([A-Za-z0-9]+[-_])(\d+)$", sc)
                    pref = m_pref.group(1) if m_pref else "TN-"
                    width = max(2, len(m_pref.group(2))) if m_pref else 2
                    cand = f"{pref}{next_tn_idx:0{width}d}"
                    while cand in used_codes:
                        next_tn_idx += 1
                        cand = f"{pref}{next_tn_idx:0{width}d}"
                    next_tn_idx += 1
                    if "sample_code" in p_cols and cand != sc:
                        conn.execute("UPDATE patches SET sample_code = ? WHERE rowid = ?", (cand, r_rowid))
                        stats["renamed_codes"] += 1
                    sc = cand
                used_codes.add(sc)

            conn.commit()
            stats["total_valid"] = len(rows)
            stats["synced_rows"] = len(rows)
        return stats

    def get_or_create_default_batch(self, formula_group="G2", provenance="real_experimental"):
        with self.connect() as conn:
            cols_info = conn.execute("PRAGMA table_info(batches)").fetchall()
            col_names = [row[1] for row in cols_info]
            row = conn.execute(
                "SELECT batch_id FROM batches WHERE formula_group = ? AND provenance = ? LIMIT 1",
                (formula_group, provenance),
            ).fetchone()
            if row:
                return row[0]
            bid = f"BATCH-{formula_group}-{provenance[:4].upper()}"
            now_str = utc_now_iso() if "utc_now_iso" in globals() else ""
            defaults = {
                "batch_id": bid,
                "formula_group": formula_group,
                "provenance": provenance,
                "name": f"Default {formula_group} ({provenance})",
                "title": f"Default {formula_group} ({provenance})",
                "description": "",
                "notes": "Auto-created default batch",
                "created_at": now_str,
                "updated_at": now_str,
            }
            vals = [defaults.get(c, None) for c in col_names]
            placeholders = ", ".join(["?"] * len(col_names))
            col_list = ", ".join(col_names)
            conn.execute(
                f"INSERT OR IGNORE INTO batches ({col_list}) VALUES ({placeholders})",
                vals,
            )
            found = conn.execute(
                "SELECT batch_id FROM batches WHERE formula_group = ? AND provenance = ? LIMIT 1",
                (formula_group, provenance),
            ).fetchone()
            return found[0] if found else bid

    def list_saved_diagnostic_choices(self, limit: int = 200):
        try:
            with self.connect() as conn:
                p_cols = self._table_cols(conn, "patches")
                e_cols = self._table_cols(conn, "observation_events")
                f_cols = self._table_cols(conn, "color_features")

                if not p_cols or not e_cols:
                    return []

                p_id_col = "patch_id" if "patch_id" in p_cols else "id"
                e_id_col = "event_id" if "event_id" in e_cols else "id"
                e_patch_col = "patch_id" if "patch_id" in e_cols else p_id_col
                code_expr = "p.sample_code" if "sample_code" in p_cols else f"p.{p_id_col}"
                grp_expr = "p.formula_group" if "formula_group" in p_cols else "'G2'"
                ts_expr = "COALESCE(NULLIF(e.created_at,''), p.created_at, '')"
                cls_expr = "COALESCE(NULLIF(p.predicted_class,''), NULLIF(e.predicted_class,''), '')"
                img_expr = "COALESCE(NULLIF(e.roi_preview_path,''), NULLIF(e.image_path,''), '')"

                if f_cols:
                    f_event_col = "event_id" if "event_id" in f_cols else e_id_col
                    ph_expr = "COALESCE(p.estimated_ph, cf.estimated_ph, e.observed_ph, p.measured_ph, p.nominal_ph)"
                    sql = f"""
                        SELECT e.{e_id_col}, {code_expr}, {grp_expr}, {ph_expr}, {cls_expr}, {ts_expr}, {img_expr}
                        FROM observation_events e
                        LEFT JOIN patches p ON e.{e_patch_col} = p.{p_id_col}
                        LEFT JOIN color_features cf ON cf.{f_event_col} = e.{e_id_col}
                        ORDER BY {ts_expr} DESC, e.rowid DESC
                        LIMIT ?
                    """
                else:
                    ph_expr = "COALESCE(p.estimated_ph, e.observed_ph, p.measured_ph, p.nominal_ph)"
                    sql = f"""
                        SELECT e.{e_id_col}, {code_expr}, {grp_expr}, {ph_expr}, {cls_expr}, {ts_expr}, {img_expr}
                        FROM observation_events e
                        LEFT JOIN patches p ON e.{e_patch_col} = p.{p_id_col}
                        ORDER BY {ts_expr} DESC, e.rowid DESC
                        LIMIT ?
                    """
                rows = conn.execute(sql, (int(limit),)).fetchall()
                choices = []
                for eid, code, grp, ph_val, cls_val, ts, img_p in rows:
                    ph_str = f"pH = {float(ph_val):.2f}" if ph_val is not None else "chưa có pH"
                    cls_tag = f" ({cls_val})" if cls_val else ""
                    img_icon = "🖼️" if img_p else "📊"
                    ts_short = str(ts or "")[:16].replace("T", " ")
                    label = f"{img_icon} {code or eid} [{grp or 'G2'}] • {ph_str}{cls_tag}" + (f" • {ts_short}" if ts_short else "")
                    choices.append((label, eid))
                return choices
        except Exception:
            return []

    def get_saved_diagnostic_detail(self, event_id):
        if not event_id:
            return None
        try:
            with self.connect() as conn:
                p_cols = self._table_cols(conn, "patches")
                e_cols = self._table_cols(conn, "observation_events")
                f_cols = self._table_cols(conn, "color_features")
                r_cols = self._table_cols(conn, "analysis_runs")

                e_id_col = "event_id" if "event_id" in e_cols else "id"
                p_id_col = "patch_id" if "patch_id" in p_cols else "id"
                e_patch_col = "patch_id" if "patch_id" in e_cols else p_id_col

                erow = conn.execute(
                    f"SELECT * FROM observation_events WHERE CAST({e_id_col} AS TEXT) = ? LIMIT 1",
                    (str(event_id),),
                ).fetchone()
                if not erow:
                    erow = conn.execute(
                        "SELECT * FROM observation_events WHERE CAST(rowid AS TEXT) = ? LIMIT 1",
                        (str(event_id),),
                    ).fetchone()
                if not erow:
                    return None
                e_dict = dict(erow)

                p_dict = {}
                pid_val = e_dict.get(e_patch_col)
                if pid_val is not None and p_cols:
                    prow = conn.execute(
                        f"SELECT * FROM patches WHERE {p_id_col} = ? LIMIT 1",
                        (pid_val,),
                    ).fetchone()
                    if prow:
                        p_dict = dict(prow)

                f_dict = {}
                if f_cols:
                    f_event_col = "event_id" if "event_id" in f_cols else e_id_col
                    frow = conn.execute(
                        f"SELECT * FROM color_features WHERE {f_event_col} = ? ORDER BY rowid DESC LIMIT 1",
                        (str(event_id),),
                    ).fetchone()
                    if frow:
                        f_dict = dict(frow)

                r_dict = {}
                if r_cols:
                    rrow = conn.execute(
                        "SELECT * FROM analysis_runs WHERE event_id = ? OR observation_event_id = ? ORDER BY rowid DESC LIMIT 1",
                        (str(event_id), str(event_id)),
                    ).fetchone()
                    if rrow:
                        r_dict = dict(rrow)

                est_ph = (
                    p_dict.get("estimated_ph")
                    if p_dict.get("estimated_ph") is not None
                    else (
                        f_dict.get("estimated_ph")
                        if f_dict.get("estimated_ph") is not None
                        else (
                            r_dict.get("estimated_ph")
                            if r_dict.get("estimated_ph") is not None
                            else (
                                e_dict.get("observed_ph")
                                if e_dict.get("observed_ph") is not None
                                else (p_dict.get("measured_ph") if p_dict.get("measured_ph") is not None else p_dict.get("nominal_ph"))
                            )
                        )
                    )
                )
                meas_ph = p_dict.get("measured_ph")
                nom_ph = p_dict.get("nominal_ph")

                lab_l = f_dict.get("lab_l") if f_dict.get("lab_l") is not None else (p_dict.get("lab_l") if p_dict.get("lab_l") is not None else f_dict.get("L"))
                lab_a = f_dict.get("lab_a") if f_dict.get("lab_a") is not None else (p_dict.get("lab_a") if p_dict.get("lab_a") is not None else f_dict.get("a"))
                lab_b = f_dict.get("lab_b") if f_dict.get("lab_b") is not None else (p_dict.get("lab_b") if p_dict.get("lab_b") is not None else f_dict.get("b"))
                de00 = f_dict.get("delta_e2000") if f_dict.get("delta_e2000") is not None else (p_dict.get("delta_e2000") if p_dict.get("delta_e2000") is not None else f_dict.get("de00"))

                pred_cls = (
                    p_dict.get("predicted_class")
                    or f_dict.get("predicted_class")
                    or r_dict.get("predicted_class")
                    or e_dict.get("predicted_class")
                    or "NEAR_NEUTRAL"
                )
                conf = (
                    p_dict.get("confidence")
                    if p_dict.get("confidence") is not None
                    else (
                        f_dict.get("confidence")
                        if f_dict.get("confidence") is not None
                        else (r_dict.get("confidence") if r_dict.get("confidence") is not None else 0.9)
                    )
                )
                method_used = (
                    p_dict.get("method_used")
                    or r_dict.get("method_used")
                    or e_dict.get("method_used")
                    or "Sigmoid-CIELAB"
                )

                return {
                    "event_id": str(event_id),
                    "patch_id": pid_val,
                    "sample_code": p_dict.get("sample_code") or pid_val or str(event_id),
                    "formula_group": p_dict.get("formula_group") or "G2",
                    "provenance": e_dict.get("provenance") or p_dict.get("provenance") or "real_experimental",
                    "created_at": e_dict.get("created_at") or p_dict.get("created_at") or "",
                    "image_path": e_dict.get("image_path") or p_dict.get("image_path"),
                    "roi_preview_path": e_dict.get("roi_preview_path"),
                    "cropped_image_path": e_dict.get("cropped_image_path"),
                    "roi_json": e_dict.get("roi_json") or f_dict.get("roi_json"),
                    "lighting_mode": p_dict.get("lighting_mode") or e_dict.get("lighting_mode") or "NORMAL_LIGHT",
                    "anchor_label": f_dict.get("anchor_label") or "",
                    "lab_l": lab_l,
                    "lab_a": lab_a,
                    "lab_b": lab_b,
                    "delta_e2000": de00,
                    "estimated_ph": est_ph,
                    "measured_ph": meas_ph,
                    "nominal_ph": nom_ph,
                    "predicted_class": pred_cls,
                    "confidence": conf,
                    "method_used": method_used,
                }
        except Exception:
            return None

    def delete_saved_event(self, event_id) -> bool:
        if not event_id:
            return False
        try:
            with self.connect() as conn:
                e_cols = self._table_cols(conn, "observation_events")
                f_cols = self._table_cols(conn, "color_features")
                r_cols = self._table_cols(conn, "analysis_runs")
                e_id_col = "event_id" if "event_id" in e_cols else "id"
                if f_cols:
                    f_event_col = "event_id" if "event_id" in f_cols else e_id_col
                    conn.execute(f"DELETE FROM color_features WHERE {f_event_col} = ?", (event_id,))
                if r_cols:
                    conn.execute("DELETE FROM analysis_runs WHERE event_id = ? OR observation_event_id = ?", (event_id, event_id))
                cur = conn.execute(f"DELETE FROM observation_events WHERE {e_id_col} = ?", (event_id,))
                return cur.rowcount > 0
        except Exception:
            return False

    def update_latest_patch_measured_ph(self, sample_code: str, ph_value: float) -> bool:
        try:
            with self.connect() as conn:
                p_cols = self._table_cols(conn, "patches")
                if not p_cols or "measured_ph" not in p_cols:
                    return False
                p_id_col = "patch_id" if "patch_id" in p_cols else "id"
                row = None
                if sample_code and "sample_code" in p_cols:
                    row = conn.execute(
                        f"SELECT {p_id_col} FROM patches WHERE sample_code = ? ORDER BY rowid DESC LIMIT 1",
                        (str(sample_code).strip(),),
                    ).fetchone()
                # CP_SAFE: bỏ fallback ghi đè pH
                if not row:
                    return False
                pid_val = row[0]
                use_ai_sql = ", use_for_ai = 1" if "use_for_ai" in p_cols else ""
                conn.execute(f"UPDATE patches SET measured_ph = ?{use_ai_sql} WHERE {p_id_col} = ?", (float(ph_value), pid_val))
                return True
        except Exception:
            return False

    def _table_exists(self, conn, table_name: str) -> bool:
        try:
            row = conn.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name=? LIMIT 1",
                (table_name,),
            ).fetchone()
            return row is not None
        except Exception:
            return False

    def _safe_count(self, conn, sql: str, params=()) -> int:
        try:
            row = conn.execute(sql, params).fetchone()
            return int(row[0]) if row and row[0] is not None else 0
        except Exception:
            return 0

    def get_kpis(self) -> dict:
        patches_cnt = 0
        real_cnt = 0
        models_cnt = 0
        try:
            with self.connect() as conn:
                if self._table_exists(conn, "patches"):
                    patches_cnt = self._safe_count(conn, "SELECT COUNT(*) FROM patches")
                    p_cols = self._table_cols(conn, "patches")
                    if "provenance" in p_cols:
                        real_cnt = self._safe_count(
                            conn,
                            "SELECT COUNT(*) FROM patches WHERE provenance IN ('real_experimental', 'verified_reference')",
                        )
                    else:
                        real_cnt = patches_cnt
                for m_tbl in ("ml_models", "registered_models", "models"):
                    if self._table_exists(conn, m_tbl):
                        models_cnt = max(models_cnt, self._safe_count(conn, f"SELECT COUNT(*) FROM {m_tbl}"))
        except Exception:
            pass
        return {
            "patches": patches_cnt,
            "real_samples": real_cnt,
            "models": models_cnt,
        }

    def list_patches(self, formula_group="ALL", predicted_class="ALL", source_filter="ALL", limit: int = 500):
        try:
            with self.connect() as conn:
                if not self._table_exists(conn, "patches"):
                    return []
                p_cols = self._table_cols(conn, "patches")
                e_exists = self._table_exists(conn, "observation_events")
                f_exists = self._table_exists(conn, "color_features")

                e_cols = self._table_cols(conn, "observation_events") if e_exists else set()
                f_cols = self._table_cols(conn, "color_features") if f_exists else set()

                p_id = "patch_id" if "patch_id" in p_cols else ("id" if "id" in p_cols else "rowid")
                code_col = "p.sample_code" if "sample_code" in p_cols else f"p.{p_id}"
                grp_col = "p.formula_group" if "formula_group" in p_cols else "'G2'"
                prov_col = "p.provenance" if "provenance" in p_cols else "'real_experimental'"
                cls_col = "p.predicted_class" if "predicted_class" in p_cols else "''"
                nom_col = "p.nominal_ph" if "nominal_ph" in p_cols else "NULL"
                meas_col = "p.measured_ph" if "measured_ph" in p_cols else "NULL"
                conf_col = "ROUND(p.confidence, 2)" if "confidence" in p_cols else "NULL"
                light_col = "COALESCE(p.lighting_mode, 'NORMAL_LIGHT')" if "lighting_mode" in p_cols else "'NORMAL_LIGHT'"
                ts_col = "p.created_at" if "created_at" in p_cols else "''"

                joins = []
                select_extra = []

                if e_exists:
                    e_id = "event_id" if "event_id" in e_cols else ("id" if "id" in e_cols else "rowid")
                    e_pid = "patch_id" if "patch_id" in e_cols else p_id
                    est_expr = "ROUND(COALESCE(p.estimated_ph, e.observed_ph), 2)" if "estimated_ph" in p_cols else "ROUND(e.observed_ph, 2)"
                    img_flag = "CASE WHEN COALESCE(e.roi_preview_path, e.image_path) IS NOT NULL THEN '✅ Có ảnh' ELSE '—' END"
                    joins.append(
                        f"LEFT JOIN observation_events e ON e.{e_pid} = p.{p_id} "
                        f"AND e.rowid = (SELECT MAX(e2.rowid) FROM observation_events e2 WHERE e2.{e_pid} = p.{p_id})"
                    )
                    select_extra.extend([f"{est_expr} AS estimated_ph", f"{img_flag} AS image_status"])
                else:
                    est_expr = "ROUND(p.estimated_ph, 2)" if "estimated_ph" in p_cols else "NULL"
                    select_extra.extend([f"{est_expr} AS estimated_ph", "'—' AS image_status"])

                if f_exists and e_exists:
                    e_id = "event_id" if "event_id" in e_cols else ("id" if "id" in e_cols else "rowid")
                    f_eid = "event_id" if "event_id" in f_cols else ("id" if "id" in f_cols else "rowid")
                    l_col = "ROUND(COALESCE(cf.lab_l, p.lab_l), 2)" if "lab_l" in p_cols else "ROUND(cf.lab_l, 2)"
                    a_col = "ROUND(COALESCE(cf.lab_a, p.lab_a), 2)" if "lab_a" in p_cols else "ROUND(cf.lab_a, 2)"
                    b_col = "ROUND(COALESCE(cf.lab_b, p.lab_b), 2)" if "lab_b" in p_cols else "ROUND(cf.lab_b, 2)"
                    de_col = "ROUND(COALESCE(cf.delta_e2000, p.delta_e2000), 2)" if "delta_e2000" in p_cols else "ROUND(cf.delta_e2000, 2)"
                    joins.append(
                        f"LEFT JOIN color_features cf ON cf.{f_eid} = e.{e_id} "
                        f"AND cf.rowid = (SELECT MAX(cf2.rowid) FROM color_features cf2 WHERE cf2.{f_eid} = e.{e_id})"
                    )
                    select_extra.extend([f"{l_col} AS L", f"{a_col} AS a", f"{b_col} AS b", f"{de_col} AS delta_e2000"])
                else:
                    select_extra.extend(["NULL AS L", "NULL AS a", "NULL AS b", "NULL AS delta_e2000"])

                where_clauses = []
                params = []

                if formula_group and formula_group != "ALL" and "formula_group" in p_cols:
                    where_clauses.append("p.formula_group = ?")
                    params.append(formula_group)

                if predicted_class and predicted_class != "ALL" and "predicted_class" in p_cols:
                    where_clauses.append("p.predicted_class = ?")
                    params.append(predicted_class)

                if source_filter and source_filter != "ALL" and "provenance" in p_cols:
                    if source_filter == "REAL_ONLY":
                        where_clauses.append("p.provenance IN ('real_experimental', 'verified_reference')")
                    elif source_filter == "VIRTUAL_ONLY":
                        where_clauses.append("p.provenance = 'synthetic_titration'")

                where_sql = ("WHERE " + " AND ".join(where_clauses)) if where_clauses else ""
                join_sql = "\n".join(joins)
                extra_sql = ", " + ", ".join(select_extra) if select_extra else ""

                sql = f"""
                    SELECT
                        {code_col} AS sample_code,
                        {grp_col} AS formula_group,
                        {cls_col} AS predicted_class,
                        {conf_col} AS confidence,
                        {nom_col} AS nominal_ph,
                        {meas_col} AS measured_ph
                        {extra_sql},
                        {light_col} AS lighting_mode,
                        {prov_col} AS provenance,
                        {ts_col} AS created_at
                    FROM patches p
                    {join_sql}
                    {where_sql}
                    ORDER BY p.rowid DESC
                    LIMIT ?
                """
                params.append(int(limit))
                cur = conn.execute(sql, params)
                col_names = [d[0] for d in cur.description]
                return [dict(zip(col_names, r)) for r in cur.fetchall()]
        except Exception:
            return []

    def create_patch(
        self,
        batch_id,
        sample_code,
        formula_group="G2",
        assay_type="PH_RESPONSE",
        substrate_type="DROPWISE_GAUZE",
        nominal_ph=None,
        measured_ph=None,
        provenance="real_experimental",
    ):
        pid = f"PATCH-{uuid.uuid4().hex[:8].upper()}"
        now_str = utc_now_iso() if "utc_now_iso" in globals() else ""
        with self.connect() as conn:
            p_cols = [r[1] for r in conn.execute("PRAGMA table_info(patches)").fetchall()]
            mapping = {
                "patch_id": pid,
                "id": pid,
                "batch_id": batch_id,
                "sample_code": sample_code,
                "formula_group": formula_group,
                "assay_type": assay_type,
                "substrate_type": substrate_type,
                "nominal_ph": nominal_ph,
                "measured_ph": measured_ph,
                "provenance": provenance,
                "created_at": now_str,
                "updated_at": now_str,
            }
            usable_cols = [c for c in p_cols if c in mapping]
            vals = [mapping[c] for c in usable_cols]
            placeholders = ", ".join(["?"] * len(usable_cols))
            col_list = ", ".join(usable_cols)
            conn.execute(f"INSERT INTO patches ({col_list}) VALUES ({placeholders})", vals)
        return pid

    def create_observation_event(
        self,
        patch_id,
        time_min=5.0,
        is_baseline=False,
        observed_ph=None,
        image_path=None,
        provenance="real_experimental",
        event_id=None,
    ):
        eid = event_id or f"EVT-{uuid.uuid4().hex[:8].upper()}"
        now_str = utc_now_iso() if "utc_now_iso" in globals() else ""
        with self.connect() as conn:
            e_cols = [r[1] for r in conn.execute("PRAGMA table_info(observation_events)").fetchall()]
            mapping = {
                "event_id": eid,
                "id": eid,
                "patch_id": patch_id,
                "time_min": time_min,
                "is_baseline": 1 if is_baseline else 0,
                "observed_ph": observed_ph,
                "image_path": str(image_path) if image_path is not None else None,
                "provenance": provenance,
                "created_at": now_str,
                "updated_at": now_str,
            }
            usable_cols = [c for c in e_cols if c in mapping]
            vals = [mapping[c] for c in usable_cols]
            placeholders = ", ".join(["?"] * len(usable_cols))
            col_list = ", ".join(usable_cols)
            conn.execute(f"INSERT INTO observation_events ({col_list}) VALUES ({placeholders})", vals)
        return eid

    def ensure_color_memory_table(self, conn=None):
        sql = """
            CREATE TABLE IF NOT EXISTS color_id_memory (
                memory_id TEXT PRIMARY KEY,
                color_id TEXT NOT NULL,
                hex_code TEXT NOT NULL,
                lab_l REAL NOT NULL,
                lab_a REAL NOT NULL,
                lab_b REAL NOT NULL,
                confirmed_ph REAL NOT NULL,
                predicted_class TEXT NOT NULL,
                formula_group TEXT DEFAULT 'G2',
                roi_mode TEXT DEFAULT 'CENTER_BOX',
                patch_id TEXT,
                created_at TEXT
            )
        """
        if conn is not None:
            conn.execute(sql)
            return
        with self.connect() as c2:
            c2.execute(sql)

    def save_color_id_for_learning(
        self,
        color_id: str,
        hex_code: str,
        lab_tuple,
        confirmed_ph: float,
        predicted_class: str,
        formula_group: str = "G2",
        roi_mode: str = "CENTER_BOX",
        patch_id: str = None,
    ) -> str:
        self.ensure_color_memory_table()
        mid = f"CMEM-{uuid.uuid4().hex[:8].upper()}"
        now_s = utc_now_iso() if "utc_now_iso" in globals() else ""
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO color_id_memory (
                    memory_id, color_id, hex_code, lab_l, lab_a, lab_b,
                    confirmed_ph, predicted_class, formula_group, roi_mode, patch_id, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    mid,
                    str(color_id),
                    str(hex_code),
                    float(lab_tuple[0]),
                    float(lab_tuple[1]),
                    float(lab_tuple[2]),
                    float(confirmed_ph),
                    str(predicted_class),
                    str(formula_group or "G2"),
                    str(roi_mode or "CENTER_BOX"),
                    patch_id,
                    now_s,
                ),
            )
        return mid

    def find_similar_color_memories(self, lab_tuple, formula_group: str = None, top_k: int = 5):
        self.ensure_color_memory_table()
        L0, a0, b0 = float(lab_tuple[0]), float(lab_tuple[1]), float(lab_tuple[2])
        with self.connect() as conn:
            if formula_group:
                rows = conn.execute(
                    "SELECT memory_id, color_id, hex_code, lab_l, lab_a, lab_b, confirmed_ph, predicted_class, formula_group, roi_mode FROM color_id_memory WHERE formula_group = ?",
                    (str(formula_group),),
                ).fetchall()
                if not rows:
                    rows = conn.execute(
                        "SELECT memory_id, color_id, hex_code, lab_l, lab_a, lab_b, confirmed_ph, predicted_class, formula_group, roi_mode FROM color_id_memory"
                    ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT memory_id, color_id, hex_code, lab_l, lab_a, lab_b, confirmed_ph, predicted_class, formula_group, roi_mode FROM color_id_memory"
                ).fetchall()
        scored = []
        for r in rows:
            dist = ((float(r[3]) - L0) ** 2 + (float(r[4]) - a0) ** 2 + (float(r[5]) - b0) ** 2) ** 0.5
            scored.append({
                "memory_id": r[0],
                "color_id": r[1],
                "hex_code": r[2],
                "lab": (float(r[3]), float(r[4]), float(r[5])),
                "confirmed_ph": float(r[6]),
                "predicted_class": r[7],
                "formula_group": r[8],
                "roi_mode": r[9],
                "lab_dist": round(float(dist), 3),
            })
        scored.sort(key=lambda x: x["lab_dist"])
        return scored[: int(top_k)]


def _insert_analysis_run_dynamic(conn, values_tuple_or_dict, run_id=None, event_id=None, method_used=None, model_id=None, estimated_ph=None, predicted_class=None, confidence=None, notes=None, created_at=None):
    cols = [r[1] for r in conn.execute("PRAGMA table_info(analysis_runs)").fetchall()]
    if not cols:
        return
    if isinstance(values_tuple_or_dict, dict):
        data = dict(values_tuple_or_dict)
    else:
        t = tuple(values_tuple_or_dict)
        if len(t) == 7:
            data = {
                "run_id": t[0],
                "event_id": t[1],
                "method_used": t[2],
                "predicted_class": t[3],
                "estimated_ph": t[4],
                "confidence": t[5],
                "created_at": t[6],
            }
        else:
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
        "observation_event_id": data.get("event_id"),
        "event_id": data.get("event_id"),
        "method_used": data.get("method_used"),
        "engine_used": data.get("method_used"),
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
