from __future__ import annotations

import uuid
# -*- coding: utf-8 -*-
"""
CHROMAPATCH Adaptive Physics-Informed Residual ML Engine.
- Non-destructive SQLite migrations (ph_reference_anchors + ROI stat cols)
- Strict deduplicated training sample collector (never trains on estimated_ph)
- Heteroscedastic Residual GPR (Constant * Matern-3/2 + WhiteKernel)
  with hierarchical per-formula refinement & Bayesian precision fusion
- Honest LOO-CV / GroupKFold evaluation comparing:
    0) Pure CIEDE2000 PCHIP prior
    1) Legacy 10-feature global Ridge (apples-to-apples baseline)
    2) Local CIEDE2000 Nadaraya-Watson kernel residual
    3) Residual GPR + Uncertainty Gate (promoted only if safe)
- Curve-hash sync guard: disables stale residual corrections if anchors change
"""


import json
import math
import pickle
import sqlite3
import time
import warnings
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

import numpy as np
from sklearn.gaussian_process import GaussianProcessRegressor
from sklearn.gaussian_process.kernels import ConstantKernel, Matern, WhiteKernel
from sklearn.model_selection import GroupKFold, LeaveOneOut

from .core_colorimetry import (
    DEFAULT_ANTHOCYANIN_ANCHORS,
    build_pchip_curve,
    ciede2000_batch,
    extract_roi_stats,
    lab_to_hex,
    project_lab_to_curve,
)

ENGINE_VERSION = "v2_hybrid_residual_gpr"
DEFAULT_CAL_PATH = Path("/content/CHROMAPATCH/data/calibration_profile.json")
DEFAULT_MODEL_DIR = Path("/content/CHROMAPATCH/runtime/models")


def _ph_band_meta(ph_val: float) -> Tuple[str, str]:
    p = float(ph_val)
    if p < 2.5:
        return "AXIT MẠNH (ĐỎ → TÍM MẬN)", "#B91C1C"
    if p < 6.0:
        return "AXIT YẾU (TÍM CHÀM → XANH COBAN)", "#4338CA"
    if p < 8.5:
        return "TRUNG TÍNH / KIỀM NHẸ (XANH DƯƠNG → LAM)", "#0284C7"
    if p < 11.5:
        return "KIỀM VỪA (CỔ VỊT → LỤC RÊU)", "#0F766E"
    return "KIỀM MẠNH (Ô-LIU → VÀNG Au)", "#A16207"


def _db_connect(db: Any):
    if db is None:
        return None
    if hasattr(db, "connect") and callable(db.connect):
        return db.connect()
    db_path = getattr(db, "db_path", getattr(db, "path", db))
    return sqlite3.connect(str(db_path))


def _ensure_column(conn: sqlite3.Connection, table: str, col: str, col_def: str) -> None:
    cols = {r[1] for r in conn.execute(f"PRAGMA table_info({table})").fetchall()}
    if col not in cols:
        conn.execute(f"ALTER TABLE {table} ADD COLUMN {col} {col_def}")


# ---------------------------------------------------------------------------
# 1. Non-Destructive Schema Migration & Anchor Management
# ---------------------------------------------------------------------------
def ensure_upgraded_schema(db: Any, seed_default_anchors: bool = True) -> Dict[str, Any]:
    if db is None:
        return {"ok": False, "reason": "db_is_none"}
    seeded = 0
    with _db_connect(db) as conn:
        tbls = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS ph_reference_anchors (
                anchor_id INTEGER PRIMARY KEY AUTOINCREMENT,
                ph_value REAL NOT NULL,
                label TEXT,
                lab_l REAL NOT NULL,
                lab_a REAL NOT NULL,
                lab_b REAL NOT NULL,
                hex_code TEXT,
                formula_group TEXT NOT NULL DEFAULT 'GLOBAL_PRIOR',
                lighting_mode TEXT NOT NULL DEFAULT 'ALL',
                source_type TEXT NOT NULL DEFAULT 'default_prior',
                is_synthetic INTEGER NOT NULL DEFAULT 0,
                updated_at TEXT
            )
            """
        )

        if "color_id_memory" in tbls:
            _ensure_column(conn, "color_id_memory", "lighting_mode", "TEXT DEFAULT 'NORMAL_LIGHT'")
            _ensure_column(conn, "color_id_memory", "source_tier", "TEXT DEFAULT 'EXPERT_CONFIRMED_PH'")
            _ensure_column(conn, "color_id_memory", "sample_weight", "REAL DEFAULT 1.0")
            _ensure_column(conn, "color_id_memory", "image_group", "TEXT DEFAULT ''")

        if "color_features" in tbls:
            _ensure_column(conn, "color_features", "lab_std_l", "REAL")
            _ensure_column(conn, "color_features", "lab_std_a", "REAL")
            _ensure_column(conn, "color_features", "lab_std_b", "REAL")
            _ensure_column(conn, "color_features", "glare_ratio", "REAL")
            _ensure_column(conn, "color_features", "shadow_ratio", "REAL")
            _ensure_column(conn, "color_features", "n_pixels", "INTEGER")
            _ensure_column(conn, "color_features", "uniformity_flag", "TEXT")
            _ensure_column(conn, "color_features", "lighting_cal_status", "TEXT")

        if seed_default_anchors:
            cnt = conn.execute("SELECT COUNT(*) FROM ph_reference_anchors").fetchone()[0]
            if cnt == 0:
                from .config import utc_now_iso as _cp_utc_now; ts = _cp_utc_now()
                for ph, L, a, b, lbl, is_syn, src_t in DEFAULT_ANTHOCYANIN_ANCHORS:
                    conn.execute(
                        """
                        INSERT INTO ph_reference_anchors
                            (ph_value, label, lab_l, lab_a, lab_b, hex_code,
                             formula_group, lighting_mode, source_type, is_synthetic, updated_at)
                        VALUES (?, ?, ?, ?, ?, ?, 'GLOBAL_PRIOR', 'ALL', ?, ?, ?)
                        """,
                        (ph, lbl, L, a, b, lab_to_hex(L, a, b), src_t, int(is_syn), ts),
                    )
                    seeded += 1
        conn.commit()
    return {"ok": True, "seeded_anchors": seeded}


def load_curve_for_context(
    db: Any,
    formula_group: str = "G2+Ca",
    lighting_mode: str = "NORMAL_LIGHT",
) -> Tuple[Dict[str, Any], str]:
    """
    Load formula-specific anchor curve if >= 4 real anchors span >= 3 pH units,
    otherwise fall back to GLOBAL_PRIOR table, then DEFAULT_ANTHOCYANIN_ANCHORS.
    """
    fg = str(formula_group or "GLOBAL_PRIOR").strip()
    if db is not None:
        try:
            with _db_connect(db) as conn:
                tbls = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
                if "ph_reference_anchors" in tbls:
                    # 1) Formula-specific non-synthetic curve check
                    if fg and fg != "GLOBAL_PRIOR":
                        rows_fg = conn.execute(
                            """
                            SELECT ph_value, lab_l, lab_a, lab_b
                            FROM ph_reference_anchors
                            WHERE formula_group = ? AND COALESCE(is_synthetic, 0) = 0
                            ORDER BY ph_value ASC
                            """,
                            (fg,),
                        ).fetchall()
                        if len(rows_fg) >= 4 and (rows_fg[-1][0] - rows_fg[0][0]) >= 3.0:
                            # Include extrapolated pH 13-14 tail only if missing above max
                            max_fg = max(r[0] for r in rows_fg)
                            tail = [(p, L, a, b) for p, L, a, b, *_ in DEFAULT_ANTHOCYANIN_ANCHORS if p > max_fg + 0.5]
                            return build_pchip_curve(list(rows_fg) + tail), f"ANCHORS:{fg}"

                    # 2) Global prior table (includes prior knots for full 1..14 span)
                    rows_g = conn.execute(
                        """
                        SELECT ph_value, lab_l, lab_a, lab_b
                        FROM ph_reference_anchors
                        WHERE formula_group = 'GLOBAL_PRIOR'
                        ORDER BY ph_value ASC
                        """
                    ).fetchall()
                    if len(rows_g) >= 4:
                        return build_pchip_curve(rows_g), "ANCHORS:GLOBAL_PRIOR"
        except Exception:
            pass

    fallback = [(p, L, a, b) for p, L, a, b, *_ in DEFAULT_ANTHOCYANIN_ANCHORS]
    return build_pchip_curve(fallback), "DEFAULT_CODE_PRIOR"


# ---------------------------------------------------------------------------
# 2. Strict Deduplicated Dataset Collector
# ---------------------------------------------------------------------------
def collect_training_dataset(db: Any) -> List[Dict[str, Any]]:
    """
    Collect ONLY verified empirical samples with true pH labels.
    - Deduplicates by patch_id (prefers latest EXPERT_CONFIRMED_PH from color_id_memory)
    - EXCLUDES synthetic anchors (ANCHOR_EMPIRICAL*) and estimated_ph-only rows
    - Tracks group_id for leak-free GroupKFold across multiple ROIs from same photo
    """
    if db is None:
        return []

    by_key: Dict[str, Dict[str, Any]] = {}
    with _db_connect(db) as conn:
        tbls = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}

        # Source A: patches with real measured_ph (verified/approved for AI)
        if "patches" in tbls:
            p_cols = {r[1] for r in conn.execute("PRAGMA table_info(patches)").fetchall()}
            has_oe = "observation_events" in tbls
            has_cf = "color_features" in tbls
            if {"lab_l", "lab_a", "lab_b", "measured_ph"}.issubset(p_cols):
                if has_oe:
                    sql = """
                        SELECT p.patch_id, p.batch_id, p.sample_code, p.formula_group,
                               p.measured_ph, p.lighting_mode, p.lab_l, p.lab_a, p.lab_b,
                               p.use_for_ai, p.provenance,
                               (SELECT e.image_path FROM observation_events e
                                WHERE e.patch_id = p.patch_id ORDER BY e.rowid DESC LIMIT 1) AS img_path
                        FROM patches p
                        WHERE p.measured_ph IS NOT NULL AND p.measured_ph BETWEEN 0.5 AND 14.0
                    """
                else:
                    sql = """
                        SELECT patch_id, batch_id, sample_code, formula_group,
                               measured_ph, lighting_mode, lab_l, lab_a, lab_b,
                               use_for_ai, provenance, '' AS img_path
                        FROM patches
                        WHERE measured_ph IS NOT NULL AND measured_ph BETWEEN 0.5 AND 14.0
                    """
                for row in conn.execute(sql).fetchall():
                    pid, bid, scode, fg, mph, lmode, L, a, b, uai, prov, img_p = row
                    prov_s = str(prov or "").lower()
                    if not (int(uai or 0) == 1 or prov_s in ("verified_reference", "real_experiment", "expert_confirmed")):
                        continue
                    if L is None or a is None or b is None:
                        continue
                    Lf, af, bf = float(L), float(a), float(b)
                    if abs(Lf - 50.0) < 0.1 and abs(af) < 0.1 and abs(bf) < 0.1:
                        continue
                    pid_s = str(pid or "").strip()
                    key = f"PATCH:{pid_s}" if pid_s else f"LAB:{round(Lf,2)}:{round(af,2)}:{round(bf,2)}:{round(float(mph),2)}:{fg}"
                    grp = str(img_p or "").strip() or str(bid or "").strip() or str(scode or "").strip() or pid_s or key
                    sigma = 0.10 if prov_s in ("verified_reference", "expert_confirmed") else 0.14
                    by_key[key] = {
                        "sample_key": key,
                        "patch_id": pid_s,
                        "lab": (Lf, af, bf),
                        "true_ph": float(mph),
                        "formula_group": str(fg or "G2+Ca").strip(),
                        "lighting_mode": str(lmode or "NORMAL_LIGHT").upper(),
                        "source_tier": prov_s or "measured_patch",
                        "noise_sigma": sigma,
                        "group_id": grp,
                    }

        # Source B: color_id_memory expert-confirmed points (overrides patches on same patch_id)
        if "color_id_memory" in tbls:
            m_cols = {r[1] for r in conn.execute("PRAGMA table_info(color_id_memory)").fetchall()}
            sel_lm = "lighting_mode" if "lighting_mode" in m_cols else "'NORMAL_LIGHT'"
            sel_ig = "image_group" if "image_group" in m_cols else "''"
            sel_st = "source_tier" if "source_tier" in m_cols else "predicted_class"
            rows_m = conn.execute(
                f"""
                SELECT patch_id, lab_l, lab_a, lab_b, confirmed_ph, predicted_class,
                       formula_group, {sel_lm}, {sel_ig}, {sel_st}
                FROM color_id_memory
                WHERE confirmed_ph IS NOT NULL AND confirmed_ph BETWEEN 0.5 AND 14.0
                ORDER BY rowid ASC
                """
            ).fetchall()
            for pid, L, a, b, cph, pcls, fg, lmode, ig, st in rows_m:
                pcls_s = str(pcls or "")
                if pcls_s.startswith("ANCHOR_EMPIRICAL"):
                    continue
                if L is None or a is None or b is None:
                    continue
                Lf, af, bf = float(L), float(a), float(b)
                if abs(Lf - 50.0) < 0.1 and abs(af) < 0.1 and abs(bf) < 0.1:
                    continue
                pid_s = str(pid or "").strip()
                key = f"PATCH:{pid_s}" if pid_s else f"LAB:{round(Lf,2)}:{round(af,2)}:{round(bf,2)}:{round(float(cph),2)}:{fg}"
                prev = by_key.get(key, {})
                grp = str(ig or "").strip() or prev.get("group_id") or pid_s or key
                by_key[key] = {
                    "sample_key": key,
                    "patch_id": pid_s,
                    "lab": (Lf, af, bf),
                    "true_ph": float(cph),
                    "formula_group": str(fg or prev.get("formula_group") or "G2+Ca").strip(),
                    "lighting_mode": str(lmode or prev.get("lighting_mode") or "NORMAL_LIGHT").upper(),
                    "source_tier": str(st or pcls_s or "EXPERT_CONFIRMED_PH"),
                    "noise_sigma": 0.10,
                    "group_id": grp,
                }

    return list(by_key.values())


# ---------------------------------------------------------------------------
# 3. Feature Maps & Models (Legacy Ridge, Local Kernel, Heteroscedastic GPR)
# ---------------------------------------------------------------------------
def _legacy_ridge_features(L: float, a: float, b: float) -> List[float]:
    chroma = math.hypot(a, b)
    hue = math.atan2(b, a)
    return [
        1.0, L / 100.0, a / 60.0, b / 75.0, chroma / 75.0,
        math.sin(hue), math.cos(hue), (a * b) / 2000.0,
        a / (L + 10.0), b / (L + 10.0),
    ]


def _gpr_features(lab: Sequence[float], lighting_mode: str = "NORMAL_LIGHT") -> List[float]:
    # Fixed perceptual scaling avoids StandardScaler blowup on small n
    L, a, b = float(lab[0]), float(lab[1]), float(lab[2])
    is_ideal = 1.0 if str(lighting_mode).upper() == "IDEAL_LIGHT" else 0.0
    return [(L - 45.0) / 25.0, a / 30.0, b / 35.0, 0.5 * is_ideal]


class LegacyRidgeModel:
    """Replicates old 10-feature global Ridge + 0.40 blend cap for fair benchmarking."""

    def __init__(self, reg: float = 0.08):
        self.reg = float(reg)
        self.beta: Optional[np.ndarray] = None
        self.n_train = 0

    def fit(self, train_samples: Sequence[Dict[str, Any]], include_default_anchors: bool = True) -> "LegacyRidgeModel":
        rows = []
        if include_default_anchors:
            for p, L, a, b, *_ in DEFAULT_ANTHOCYANIN_ANCHORS:
                rows.append((L, a, b, p, 2.2))
        for s in train_samples:
            rows.append((s["lab"][0], s["lab"][1], s["lab"][2], s["true_ph"], 3.5))
        X = np.array([_legacy_ridge_features(r[0], r[1], r[2]) for r in rows], dtype=np.float64)
        y = np.array([r[3] for r in rows], dtype=np.float64)
        w = np.array([r[4] for r in rows], dtype=np.float64)
        W = np.diag(w)
        R = self.reg * np.eye(X.shape[1])
        R[0, 0] = 0.0
        self.beta = np.linalg.solve(X.T @ W @ X + R, X.T @ W @ y)
        self.n_train = len(rows)
        return self

    def predict_ph(self, lab: Sequence[float], prior_ph: float) -> float:
        if self.beta is None or self.n_train < 15:
            return float(prior_ph)
        x = np.array(_legacy_ridge_features(lab[0], lab[1], lab[2]), dtype=np.float64)
        ml_ph = float(np.clip(x @ self.beta, 1.0, 14.0))
        ml_w = min(0.40, 0.12 + 0.03 * (self.n_train - 14))
        return float(np.clip((1.0 - ml_w) * prior_ph + ml_w * ml_ph, 1.0, 14.0))


class LocalKernelResidualModel:
    """Fast CIEDE2000 Nadaraya-Watson residual learner (fallback & comparator)."""

    def __init__(self, bandwidth_de: float = 9.0, prior_pseudo_weight: float = 0.12):
        self.bandwidth_de = float(bandwidth_de)
        self.prior_pseudo_weight = float(prior_pseudo_weight)
        self.labs = np.zeros((0, 3), dtype=np.float64)
        self.res = np.zeros(0, dtype=np.float64)
        self.groups: List[str] = []
        self.lights: List[str] = []

    def fit(self, train_samples: Sequence[Dict[str, Any]], priors: Sequence[float]) -> "LocalKernelResidualModel":
        if not train_samples:
            return self
        self.labs = np.array([s["lab"] for s in train_samples], dtype=np.float64)
        self.res = np.array([float(s["true_ph"]) - float(p) for s, p in zip(train_samples, priors)], dtype=np.float64)
        self.groups = [str(s["formula_group"]) for s in train_samples]
        self.lights = [str(s["lighting_mode"]).upper() for s in train_samples]
        return self

    def predict_residual(self, lab: Sequence[float], formula_group: str = "G2+Ca", lighting_mode: str = "NORMAL_LIGHT") -> Tuple[float, float, float]:
        if len(self.res) == 0:
            return 0.0, 99.0, 0.0
        q = np.asarray(lab, dtype=np.float64).reshape(1, 3)
        de = ciede2000_batch(q, self.labs)
        fg_s = str(formula_group)
        lm_s = str(lighting_mode).upper()
        ctx_mult = np.array(
            [
                (1.0 if g == fg_s else 0.45) * (1.0 if lm == lm_s else 0.65)
                for g, lm in zip(self.groups, self.lights)
            ],
            dtype=np.float64,
        )
        kern = np.exp(-0.5 * ((de / self.bandwidth_de) ** 2)) * ctx_mult
        w_sum = float(np.sum(kern))
        denom = w_sum + self.prior_pseudo_weight
        pred_r = float(np.sum(kern * self.res) / denom)
        eff_share = float(np.clip(w_sum / denom, 0.0, 0.96))
        nearest_de = float(np.min(de))
        return pred_r, nearest_de, eff_share


class ResidualGPREngine:
    """
    Hierarchical Heteroscedastic Residual GPR:
    - Global residual GP learns systematic anthocyanin/camera offset r(x) = pH_true - pH_prior
    - Optional per-formula GP activates when a formula_group has >= 6 verified samples
      and fuses with global GP via inverse-variance precision weighting.
    - No arbitrary 0.40 cap: dense real data drives residual weight naturally via GP posterior;
      distant unseen colors automatically shrink residual to 0 and widen uncertainty.
    """

    def __init__(self, min_formula_samples: int = 6):
        self.min_formula_samples = int(min_formula_samples)
        self.global_gp: Optional[GaussianProcessRegressor] = None
        self.group_gps: Dict[str, GaussianProcessRegressor] = {}
        self.train_labs = np.zeros((0, 3), dtype=np.float64)
        self.train_groups: List[str] = []
        self.global_var_signal = 1.0
        self.global_var_noise = 0.04
        self.n_samples = 0

    @staticmethod
    def _make_kernel() -> Any:
        return (
            ConstantKernel(1.0, (0.04, 9.0))
            * Matern(length_scale=[1.0, 1.0, 1.0, 1.2], length_scale_bounds=[(0.12, 8.0), (0.12, 8.0), (0.12, 8.0), (0.25, 12.0)], nu=1.5)
            + WhiteKernel(noise_level=0.02, noise_level_bounds=(1e-3, 1.5))
        )

    @staticmethod
    def _extract_kernel_vars(gp: GaussianProcessRegressor) -> Tuple[float, float]:
        try:
            k = gp.kernel_
            var_sig = float(k.k1.k1.constant_value)
            var_noise = float(k.k2.noise_level)
            return max(1e-4, var_sig), max(1e-4, var_noise)
        except Exception:
            return 1.0, 0.04

    def fit(self, train_samples: Sequence[Dict[str, Any]], priors: Sequence[float]) -> "ResidualGPREngine":
        self.n_samples = len(train_samples)
        if self.n_samples < 3:
            self.global_gp = None
            return self

        X = np.array([_gpr_features(s["lab"], s["lighting_mode"]) for s in train_samples], dtype=np.float64)
        y = np.array([float(s["true_ph"]) - float(p) for s, p in zip(train_samples, priors)], dtype=np.float64)
        alpha = np.array([max(1e-3, float(s.get("noise_sigma", 0.12)) ** 2) for s in train_samples], dtype=np.float64)

        self.train_labs = np.array([s["lab"] for s in train_samples], dtype=np.float64)
        self.train_groups = [str(s["formula_group"]) for s in train_samples]

        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            gp = GaussianProcessRegressor(
                kernel=self._make_kernel(),
                alpha=alpha,
                normalize_y=False,  # Zero-mean prior so unseen regions return residual -> 0!
                n_restarts_optimizer=4,
                random_state=42,
            )
            gp.fit(X, y)
            self.global_gp = gp
            self.global_var_signal, self.global_var_noise = self._extract_kernel_vars(gp)

            # Per-formula specialized GP refinement
            self.group_gps = {}
            by_fg: Dict[str, List[int]] = {}
            for idx, fg in enumerate(self.train_groups):
                by_fg.setdefault(fg, []).append(idx)
            for fg, idxs in by_fg.items():
                if len(idxs) >= self.min_formula_samples:
                    gp_g = GaussianProcessRegressor(
                        kernel=self._make_kernel(),
                        alpha=alpha[idxs],
                        normalize_y=False,
                        n_restarts_optimizer=3,
                        random_state=42,
                    )
                    gp_g.fit(X[idxs], y[idxs])
                    self.group_gps[fg] = gp_g
        return self

    def predict_residual(
        self,
        lab: Sequence[float],
        formula_group: str = "G2+Ca",
        lighting_mode: str = "NORMAL_LIGHT",
    ) -> Dict[str, float]:
        if self.global_gp is None or len(self.train_labs) == 0:
            return {
                "residual_mean": 0.0,
                "std_total": 0.85,
                "ai_info_share": 0.0,
                "nearest_de00": 99.0,
                "used_group_gp": 0.0,
            }

        xq = np.array([_gpr_features(lab, lighting_mode)], dtype=np.float64)
        q_lab = np.asarray(lab, dtype=np.float64).reshape(1, 3)
        de_all = ciede2000_batch(q_lab, self.train_labs)
        nearest_de = float(np.min(de_all))

        m_g, s_g = self.global_gp.predict(xq, return_std=True)
        mean_r = float(m_g[0])
        var_tot = float(s_g[0] ** 2)
        var_sig, var_noise = self.global_var_signal, self.global_var_noise
        used_fg = 0.0

        fg_s = str(formula_group)
        if fg_s in self.group_gps:
            gp_f = self.group_gps[fg_s]
            m_f, s_f = gp_f.predict(xq, return_std=True)
            v_f = max(1e-4, float(s_f[0] ** 2))
            v_g = max(1e-4, var_tot)
            # Only let group GP take over when it actually reduces variance near formula data
            fg_mask = np.array([g == fg_s for g in self.train_groups], dtype=bool)
            nearest_fg_de = float(np.min(de_all[fg_mask])) if fg_mask.any() else 99.0
            if nearest_fg_de < 22.0:
                prec_g = 1.0 / v_g
                prec_f = 1.0 / v_f
                mean_r = float((prec_g * mean_r + prec_f * float(m_f[0])) / (prec_g + prec_f))
                var_tot = float(1.0 / (prec_g + prec_f))
                var_sig, var_noise = self._extract_kernel_vars(gp_f)
                used_fg = 1.0

        var_latent_post = max(0.0, var_tot - var_noise)
        ai_info_share = float(np.clip(1.0 - (var_latent_post / max(var_sig, 1e-4)), 0.0, 0.98))

        return {
            "residual_mean": mean_r,
            "std_total": math.sqrt(max(1e-4, var_tot)),
            "ai_info_share": ai_info_share,
            "nearest_de00": nearest_de,
            "used_group_gp": used_fg,
        }


# ---------------------------------------------------------------------------
# 4. Honest Cross-Validation Benchmark (LOO-CV / GroupKFold)
# ---------------------------------------------------------------------------
def evaluate_models_cv(
    samples: Sequence[Dict[str, Any]],
    curve_by_fg: Callable[[str], Dict[str, Any]],
) -> Dict[str, Any]:
    n = len(samples)
    if n == 0:
        return {"n_samples": 0, "cv_scheme": "NONE", "metrics": {}, "outliers": []}

    priors = np.array(
        [
            project_lab_to_curve(s["lab"], curve_by_fg(s["formula_group"]), s["lighting_mode"])["prior_ph"]
            for s in samples
        ],
        dtype=np.float64,
    )
    y_true = np.array([float(s["true_ph"]) for s in samples], dtype=np.float64)

    def _err_summary(preds: np.ndarray) -> Dict[str, float]:
        err = np.abs(preds - y_true)
        return {
            "mae": round(float(np.mean(err)), 4),
            "rmse": round(float(np.sqrt(np.mean(err ** 2))), 4),
            "max_err": round(float(np.max(err)), 4),
        }

    prior_metrics = _err_summary(priors)
    if n < 3:
        return {
            "n_samples": n,
            "cv_scheme": "INSUFFICIENT_DATA(<3)",
            "metrics": {"PRIOR_ONLY": prior_metrics},
            "outliers": [],
        }

    groups = [str(s.get("group_id") or s["sample_key"]) for s in samples]
    unique_groups = len(set(groups))
    if unique_groups >= 3 and unique_groups < n:
        n_splits = min(5, unique_groups)
        splitter = list(GroupKFold(n_splits=n_splits).split(np.zeros(n), y_true, groups))
        cv_scheme = f"GroupKFold(k={n_splits}, groups={unique_groups})"
    else:
        splitter = list(LeaveOneOut().split(np.zeros(n)))
        cv_scheme = f"LOO-CV(n={n})"

    pred_ridge = np.copy(priors)
    pred_kern = np.copy(priors)
    pred_gpr = np.copy(priors)
    std_gpr = np.full(n, 0.85, dtype=np.float64)

    for tr_idx, te_idx in splitter:
        tr_samples = [samples[i] for i in tr_idx]
        tr_priors = [float(priors[i]) for i in tr_idx]

        m_ridge = LegacyRidgeModel().fit(tr_samples, include_default_anchors=True)
        m_kern = LocalKernelResidualModel().fit(tr_samples, tr_priors)
        m_gpr = ResidualGPREngine().fit(tr_samples, tr_priors)

        for j in te_idx:
            sj = samples[j]
            pj = float(priors[j])
            pred_ridge[j] = m_ridge.predict_ph(sj["lab"], pj)
            rk, _, _ = m_kern.predict_residual(sj["lab"], sj["formula_group"], sj["lighting_mode"])
            pred_kern[j] = float(np.clip(pj + rk, 1.0, 14.0))
            gp_out = m_gpr.predict_residual(sj["lab"], sj["formula_group"], sj["lighting_mode"])
            pred_gpr[j] = float(np.clip(pj + gp_out["residual_mean"], 1.0, 14.0))
            std_gpr[j] = float(gp_out["std_total"])

    raw_cov95 = float(np.mean(np.abs(y_true - pred_gpr) <= 1.96 * std_gpr))
    z_scores = np.abs(y_true - pred_gpr) / np.maximum(std_gpr, 0.05)
    if n >= 8:
        uncertainty_scale = float(np.clip(float(np.quantile(z_scores, 0.95)) / 1.96, 1.0, 2.5))
    else:
        uncertainty_scale = 1.25
    cov95 = float(np.mean(np.abs(y_true - pred_gpr) <= 1.96 * std_gpr * uncertainty_scale))
    outliers = []
    for i in range(n):
        abs_e = float(abs(y_true[i] - pred_gpr[i]))
        if abs_e > 1.5:
            outliers.append({
                "sample_key": samples[i]["sample_key"],
                "true_ph": round(float(y_true[i]), 2),
                "prior_ph": round(float(priors[i]), 2),
                "cv_gpr_ph": round(float(pred_gpr[i]), 2),
                "abs_err": round(abs_e, 3),
            })

    gpr_m = _err_summary(pred_gpr)
    gpr_m["raw_ci95_coverage"] = round(raw_cov95, 4)
    gpr_m["ci95_coverage"] = round(cov95, 4)
    gpr_m["uncertainty_scale"] = round(uncertainty_scale, 4)

    return {
        "n_samples": n,
        "cv_scheme": cv_scheme,
        "metrics": {
            "PRIOR_ONLY": prior_metrics,
            "LEGACY_RIDGE": _err_summary(pred_ridge),
            "LOCAL_KERNEL": _err_summary(pred_kern),
            "RESIDUAL_GPR": gpr_m,
        },
        "outliers": outliers,
    }


# ---------------------------------------------------------------------------
# 5. Train, Gate, Persist & Predict API
# ---------------------------------------------------------------------------
def _model_meta_path(model_dir: Path) -> Path:
    return model_dir / "active_model.json"


def train_and_save_ph_model(
    db: Any,
    cal_path: Optional[Union[str, Path]] = None,
    model_dir: Optional[Union[str, Path]] = None,
    min_samples_for_gpr: int = 3,
) -> Dict[str, Any]:
    cal_file = Path(cal_path) if cal_path else DEFAULT_CAL_PATH
    mdir = Path(model_dir) if model_dir else DEFAULT_MODEL_DIR
    mdir.mkdir(parents=True, exist_ok=True)
    cal_file.parent.mkdir(parents=True, exist_ok=True)

    ensure_upgraded_schema(db, seed_default_anchors=True)
    samples = collect_training_dataset(db)

    curve_cache: Dict[str, Dict[str, Any]] = {}
    curve_src_cache: Dict[str, str] = {}

    def _get_curve(fg: str) -> Dict[str, Any]:
        if fg not in curve_cache:
            c, src = load_curve_for_context(db, formula_group=fg)
            curve_cache[fg] = c
            curve_src_cache[fg] = src
        return curve_cache[fg]

    global_curve, _ = load_curve_for_context(db, formula_group="GLOBAL_PRIOR")
    cv_report = evaluate_models_cv(samples, _get_curve)

    # Promotion gate: promote best ML model only if safe vs pure prior
    metrics = cv_report.get("metrics", {})
    prior_mae = metrics.get("PRIOR_ONLY", {}).get("mae", 99.0)
    gpr_mae = metrics.get("RESIDUAL_GPR", {}).get("mae", 99.0)
    kern_mae = metrics.get("LOCAL_KERNEL", {}).get("mae", 99.0)

    active_strategy = "PRIOR_ONLY"
    active_cv_mae = prior_mae
    gate_note = "Chưa đủ mẫu thực nghiệm (cần >= 3 mẫu xác nhận pH thật)."

    if len(samples) >= min_samples_for_gpr:
        if gpr_mae <= prior_mae + 0.05:
            active_strategy = "RESIDUAL_GPR"
            active_cv_mae = gpr_mae
            gate_note = f"Đã kích hoạt RESIDUAL_GPR (CV MAE {gpr_mae:.3f} vs Prior {prior_mae:.3f})."
        elif kern_mae <= prior_mae + 0.05:
            active_strategy = "LOCAL_KERNEL"
            active_cv_mae = kern_mae
            gate_note = f"GPR chưa tốt hơn Prior; dùng LOCAL_KERNEL (CV MAE {kern_mae:.3f} vs Prior {prior_mae:.3f})."
        else:
            active_strategy = "PRIOR_ONLY"
            active_cv_mae = prior_mae
            gate_note = f"Giữ PRIOR_ONLY để bảo vệ độ chính xác (GPR {gpr_mae:.3f}, Kernel {kern_mae:.3f} > Prior {prior_mae:.3f})."

    # Fit final artifacts on all verified empirical samples
    priors_all = [
        project_lab_to_curve(s["lab"], _get_curve(s["formula_group"]), s["lighting_mode"])["prior_ph"]
        for s in samples
    ]
    final_gpr = ResidualGPREngine().fit(samples, priors_all)
    final_kern = LocalKernelResidualModel().fit(samples, priors_all)
    final_ridge = LegacyRidgeModel().fit(samples, include_default_anchors=True)

    # Save versioned pickle bundle
    stamp = time.strftime("%Y%m%d_%H%M%S")
    model_id = f"HYBRID_{stamp}"
    artifact_path = mdir / f"{model_id}.pkl"
    curve_hashes = {fg: c["curve_hash"] for fg, c in curve_cache.items()}
    curve_hashes["GLOBAL_PRIOR"] = global_curve["curve_hash"]

    bundle = {
        "engine_version": ENGINE_VERSION,
        "model_id": model_id,
        "active_strategy": active_strategy,
        "global_curve_hash": global_curve["curve_hash"],
        "curve_hashes": curve_hashes,
        "gpr_engine": final_gpr,
        "kernel_model": final_kern,
        "legacy_ridge": final_ridge,
        "n_experimental_samples": len(samples),
        "uncertainty_scale": float(cv_report.get("metrics", {}).get("RESIDUAL_GPR", {}).get("uncertainty_scale", 1.0)),
        "cv_report": cv_report,
        "gate_note": gate_note,
        "created_at": time.strftime("%Y-%m-%d %H:%M:%S"),
    }
    with artifact_path.open("wb") as f:
        pickle.dump(bundle, f)

    meta = {
        "engine_version": ENGINE_VERSION,
        "model_id": model_id,
        "active_strategy": active_strategy,
        "artifact_path": str(artifact_path),
        "global_curve_hash": global_curve["curve_hash"],
        "curve_hashes": curve_hashes,
        "n_experimental_samples": len(samples),
        "cv_scheme": cv_report.get("cv_scheme"),
        "uncertainty_scale": float(bundle["uncertainty_scale"]),
        "cv_mae": active_cv_mae if len(samples) > 0 else None,
        "metrics": metrics,
        "outliers": cv_report.get("outliers", []),
        "gate_note": gate_note,
        "updated_at": bundle["created_at"],
    }
    _model_meta_path(mdir).write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")

    # Sync summary fields back to calibration_profile.json for existing UI
    profile: Dict[str, Any] = {}
    if cal_file.exists():
        try:
            profile = json.loads(cal_file.read_text(encoding="utf-8"))
        except Exception:
            profile = {}
    profile.update(
        {
            "engine_version": ENGINE_VERSION,
            "active_model_id": model_id,
            "active_strategy": active_strategy,
            "experimental_sample_count": len(samples),
            "training_sample_count": len(samples) + len(DEFAULT_ANTHOCYANIN_ANCHORS),
            "training_mae": round(float(active_cv_mae), 3) if len(samples) > 0 else 0.0,
            "cv_scheme": cv_report.get("cv_scheme"),
            "cv_metrics": metrics,
            "global_curve_hash": global_curve["curve_hash"],
            "incremental_ridge_weights": final_ridge.beta.tolist() if final_ridge.beta is not None else None,
            "updated_at": bundle["created_at"],
        }
    )
    cal_file.write_text(json.dumps(profile, ensure_ascii=False, indent=2), encoding="utf-8")

    # Register in SQLite ml_models table safely
    if db is not None:
        try:
            with _db_connect(db) as conn:
                tbls = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
                if "ml_models" in tbls:
                    if active_strategy != "PRIOR_ONLY":
                        conn.execute("UPDATE ml_models SET is_active = 0 WHERE algorithm LIKE 'HYBRID_%'")
                    # Convert MAE into a bounded intuitive score [0..1] for legacy column while storing MAE in name/status
                    score = max(0.0, min(1.0, 1.0 - (float(active_cv_mae) / 3.0))) if len(samples) > 0 else 0.0
                    conn.execute(
                        """
                        INSERT INTO ml_models (model_id, model_name, algorithm, accuracy, artifact_path, is_active, approval_status, created_at)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            model_id,
                            f"{active_strategy} (n={len(samples)}, CV MAE={active_cv_mae:.3f})" if len(samples) > 0 else "PRIOR_ONLY (no samples)",
                            f"HYBRID_{active_strategy}",
                            round(score, 4),
                            str(artifact_path),
                            1 if active_strategy != "PRIOR_ONLY" else 0,
                            "ACTIVE" if active_strategy != "PRIOR_ONLY" else "STANDBY",
                            bundle["created_at"],
                        ),
                    )
                    conn.commit()
        except Exception:
            pass

    return meta


def _load_active_bundle(model_dir: Path) -> Optional[Dict[str, Any]]:
    meta_fp = _model_meta_path(model_dir)
    if not meta_fp.exists():
        return None
    try:
        meta = json.loads(meta_fp.read_text(encoding="utf-8"))
        art_fp = Path(meta.get("artifact_path", ""))
        if not art_fp.is_file():
            return None
        with art_fp.open("rb") as f:
            return pickle.load(f)
    except Exception:
        return None


def predict_ph_hybrid(
    lab_tuple: Sequence[float],
    db: Any = None,
    formula_group: str = "G2+Ca",
    lighting_mode: str = "NORMAL_LIGHT",
    cropped_pil: Any = None,
    white_ref_rgb: Optional[Sequence[float]] = None,
    auto_border_cal: bool = False,
    skip_pil_reextract: bool = False,
    model_dir: Optional[Union[str, Path]] = None,
    roi_stats: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Full transparent hybrid prediction:
    - Extracts region-averaged ROI stats if cropped_pil is given (no single pixel, no magic 1.05 hack!)
    - Projects onto PCHIP anchor curve via CIEDE2000 (flags color ambiguity)
    - Applies Residual GPR (or Local Kernel fallback) ONLY if curve_hash is in sync!
    - Returns full scientific breakdown: prior_ph, residual_delta, final_ph, ±1.96σ, OOD & warnings
    """
    mdir = Path(model_dir) if model_dir else DEFAULT_MODEL_DIR
    warnings_out: List[str] = []

    if roi_stats is None and cropped_pil is not None and not skip_pil_reextract:
        roi_stats = extract_roi_stats(
            cropped_pil,
            white_ref_rgb=white_ref_rgb,
            auto_border_cal=auto_border_cal,
        )
        lab_use = roi_stats["lab_mean"]
    else:
        lab_use = (round(float(lab_tuple[0]), 3), round(float(lab_tuple[1]), 3), round(float(lab_tuple[2]), 3))

    if roi_stats is not None:
        if roi_stats.get("uniformity_flag") == "UNEVEN":
            warnings_out.append(f"Màu vùng ROI không đều (ΔE00 nội vùng = {roi_stats.get('intra_roi_de00_mean')}).")
        if float(roi_stats.get("glare_ratio", 0.0)) > 0.25:
            warnings_out.append(f"Tỷ lệ điểm lóa cao ({roi_stats['glare_ratio']*100:.1f}%) — đã tự lọc bỏ.")

    curve, curve_src = load_curve_for_context(db, formula_group=formula_group, lighting_mode=lighting_mode)
    proj = project_lab_to_curve(lab_use, curve, lighting_mode=lighting_mode)
    prior_ph = float(proj["prior_ph"])
    best_de = float(proj["best_de00"])

    if proj["is_ambiguous"]:
        warnings_out.append(
            f"Vùng màu gần tương đương giữa pH ~{proj['prior_ph']:.1f} và pH ~{proj['second_best_ph']:.1f} "
            f"(chênh ΔE00 = {proj['ambiguity_gap']:.2f})."
        )

    bundle = _load_active_bundle(mdir)
    strategy_used = "PRIOR_ONLY"
    residual_delta = 0.0
    std_total = 0.70 + 0.02 * best_de
    ai_info_share = 0.0
    nearest_de = 99.0
    used_group_gp = False
    model_id = None
    curve_out_of_sync = False

    if bundle is not None:
        model_id = bundle.get("model_id")
        saved_hashes = bundle.get("curve_hashes", {})
        expected_hash = saved_hashes.get(str(formula_group), bundle.get("global_curve_hash"))
        if expected_hash and expected_hash != curve["curve_hash"]:
            curve_out_of_sync = True
            warnings_out.append("Bảng mốc chuẩn vừa thay đổi — tạm tắt hiệu chỉnh AI cũ, hãy huấn luyện lại.")
        else:
            strat = str(bundle.get("active_strategy", "PRIOR_ONLY"))
            if strat == "RESIDUAL_GPR" and bundle.get("gpr_engine") is not None:
                gp_out = bundle["gpr_engine"].predict_residual(lab_use, formula_group=formula_group, lighting_mode=lighting_mode)
                residual_delta = float(gp_out["residual_mean"])
                std_total = float(gp_out["std_total"]) * float(bundle.get("uncertainty_scale", 1.0))
                ai_info_share = float(gp_out["ai_info_share"])
                nearest_de = float(gp_out["nearest_de00"])
                used_group_gp = bool(gp_out["used_group_gp"] > 0.5)
                strategy_used = "RESIDUAL_GPR+GROUP" if used_group_gp else "RESIDUAL_GPR"
            elif strat == "LOCAL_KERNEL" and bundle.get("kernel_model") is not None:
                rk, nd, eff = bundle["kernel_model"].predict_residual(lab_use, formula_group=formula_group, lighting_mode=lighting_mode)
                residual_delta = float(rk)
                nearest_de = float(nd)
                ai_info_share = float(eff)
                std_total = (0.25 + 0.03 * min(nd, 25.0)) * float(bundle.get("uncertainty_scale", 1.0))
                strategy_used = "LOCAL_KERNEL"

    out_of_domain = bool((best_de > 24.0) if strategy_used == "PRIOR_ONLY" else (nearest_de > 18.0 and best_de > 10.0))
    if out_of_domain:
        warnings_out.append(
            f"Ngoài vùng hiệu chuẩn gần nhất (ΔE00 mẫu thật = {nearest_de:.1f}, mốc chuẩn = {best_de:.1f})."
        )

    final_ph = float(np.clip(prior_ph + residual_delta, 1.0, 14.0))
    ci_low = float(np.clip(final_ph - 1.96 * std_total, 1.0, 14.0))
    ci_high = float(np.clip(final_ph + 1.96 * std_total, 1.0, 14.0))

    # Grounded confidence score: combines predictive std, curve distance, and ambiguity
    conf_raw = 98.0 - 22.0 * std_total - 0.65 * max(0.0, best_de - 4.0)
    if proj["is_ambiguous"]:
        conf_raw -= 10.0
    if out_of_domain:
        conf_raw -= 12.0
    confidence_pct = int(max(30, min(98, round(conf_raw))))

    band_label, accent = _ph_band_meta(final_ph)

    return {
        "final_ph": round(final_ph, 2),
        "prior_ph": round(prior_ph, 2),
        "residual_delta": round(residual_delta, 3),
        "uncertainty_sigma": round(std_total, 3),
        "ci_95_low": round(ci_low, 2),
        "ci_95_high": round(ci_high, 2),
        "effective_ai_share_pct": round(ai_info_share * 100.0, 1),
        "confidence_pct": confidence_pct,
        "best_de00": round(best_de, 2),
        "nearest_sample_de00": round(nearest_de, 2) if nearest_de < 90.0 else None,
        "is_ambiguous": proj["is_ambiguous"],
        "out_of_domain": out_of_domain,
        "curve_out_of_sync": curve_out_of_sync,
        "curve_source": curve_src,
        "strategy_used": strategy_used,
        "model_id": model_id,
        "used_group_gp": used_group_gp,
        "band_label": band_label,
        "ph_range": format_ph_range(final_ph, sigma=std_total, lighting_mode=lighting_mode, out_of_domain=out_of_domain),
        "accent_color": accent,
        "lab_used": lab_use,
        "roi_stats": roi_stats,
        "warnings": warnings_out,
    }


def save_confirmed_roi_and_retrain(
    db: Any,
    patch_id: Optional[str],
    lab_tuple: Sequence[float],
    confirmed_ph: float,
    formula_group: str = "G2+Ca",
    lighting_mode: str = "NORMAL_LIGHT",
    image_group: str = "",
    roi_mode: str = "MULTI_ROI",
    cal_path: Optional[Union[str, Path]] = None,
    model_dir: Optional[Union[str, Path]] = None,
) -> Dict[str, Any]:
    """Atomic expert label save + immediate model retraining with real CV readout."""
    ensure_upgraded_schema(db, seed_default_anchors=True)
    Lf, af, bf = float(lab_tuple[0]), float(lab_tuple[1]), float(lab_tuple[2])
    cph = float(np.clip(float(confirmed_ph), 0.5, 14.0))
    fg = str(formula_group or "G2+Ca").strip()
    lm = str(lighting_mode or "NORMAL_LIGHT").upper()
    pid_s = str(patch_id or "").strip()
    hx = lab_to_hex(Lf, af, bf)
    ts = time.strftime("%Y-%m-%d %H:%M:%S")

    with _db_connect(db) as conn:
        if pid_s:
            conn.execute(
                "UPDATE patches SET measured_ph = ?, use_for_ai = 1 WHERE patch_id = ?",
                (cph, pid_s),
            )
            conn.execute(
                "DELETE FROM color_id_memory WHERE patch_id = ? AND predicted_class = 'EXPERT_CONFIRMED_PH'",
                (pid_s,),
            )
        conn.execute(
            """
            INSERT INTO color_id_memory
                (memory_id, color_id, hex_code, lab_l, lab_a, lab_b, confirmed_ph,
                 predicted_class, formula_group, roi_mode, patch_id,
                 lighting_mode, source_tier, sample_weight, image_group, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, 'EXPERT_CONFIRMED_PH', ?, ?, ?, ?, 'EXPERT_CONFIRMED_PH', 1.0, ?, ?)
            """,
            (
                f"CMEM-{uuid.uuid4().hex[:8].upper()}",
                f"LAB-{round(Lf)}-{round(af)}-{round(bf)}",
                hx, Lf, af, bf, cph, fg, roi_mode, pid_s or None, lm, str(image_group or ""), ts,
            ),
        )
        conn.commit()

    meta = train_and_save_ph_model(db, cal_path=cal_path, model_dir=model_dir)
    return {
        "saved_ph": cph,
        "patch_id": pid_s,
        "hex_code": hx,
        "train_meta": meta,
        "message": (
            f"Đã lưu nhãn pH={cph:.2f} ({fg}, {lm}) • Mẫu thực nghiệm: {meta['n_experimental_samples']} "
            f"• Mô hình: {meta['active_strategy']} • {meta['cv_scheme']} MAE={meta['cv_mae']}"
        ),
    }


def format_ph_range(
    ph_val: float,
    sigma: Optional[float] = None,
    lighting_mode: str = "NORMAL_LIGHT",
    roi_stats: Optional[Dict[str, Any]] = None,
    out_of_domain: bool = False,
) -> Dict[str, Any]:
    """Khoảng pH gọn (mặc định 1 đơn vị, VD: 9 < x < 10); chỉ nới khi OOD/lỗi nặng."""
    import math

    ph_c = max(1.0, min(14.0, float(ph_val)))
    if ph_c <= 1.05:
        return {"low": 1, "high": 2, "expr": "x <= 2", "half_width": 0.5, "boundary_note": "Biên axit mạnh"}
    if ph_c >= 13.95:
        return {"low": 13, "high": 14, "expr": "13 <= x", "half_width": 0.5, "boundary_note": "Biên kiềm mạnh"}

    # Khoảng 1 bậc cơ sở: [k, k+1) -> hiển thị k < x < k+1 (vd 9.0..9.99 -> 9 < x < 10)
    lo_int = int(math.floor(ph_c + 1e-9))
    lo_int = max(1, min(13, lo_int))
    hi_int = lo_int + 1

    severe_issue = bool(out_of_domain)
    if isinstance(roi_stats, dict):
        if str(roi_stats.get("uniformity_flag", "")).upper() == "UNEVEN" and float(roi_stats.get("intra_roi_de00_mean", 0.0) or 0.0) > 12.0:
            severe_issue = True
        if float(roi_stats.get("glare_ratio", 0.0) or 0.0) > 0.45:
            severe_issue = True

    if severe_issue:
        lo_int = max(1, lo_int - 1)
        hi_int = min(14, hi_int + 1)

    return {
        "low": lo_int,
        "high": hi_int,
        "expr": f"{lo_int} < x < {hi_int}",
        "half_width": (hi_int - lo_int) / 2.0,
        "boundary_note": "Đã nới biên do OOD/ROI bất thường" if severe_issue else "",
    }


