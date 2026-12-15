"""Phase 3 model (PREREGISTRATION §6 as made concrete by Amendment 3).

- NAIP chips: 512 m x 512 m box centred on the site's representative point, resampled to
  1.0 m/px (512 x 512), years 2018/2021/2023/2025; only 2025 feeds the classifier.
- Backbone: SatlasPretrain Aerial_SwinB_SI, frozen; site feature = global average of the last
  stage (1,024 numbers); input RGB / 255.
- Sentinel-2: yearly medians 2017-2026 of NDVI, BSI, NDBI, brightness (40 numbers), from the
  same filled series as the baseline.
- Head: L2 logistic regression; variants V1 (NAIP), V2 (S2), V3 (both) x C in {0.01, 0.1, 1};
  folds = baseline.folds; threshold on pooled out-of-fold probabilities.

Training side only until the freeze: every entry point calls baseline.check_train_only.

    python -m dcfa.model chips      # render training chips
    python -m dcfa.model embed      # frozen embeddings for training sites
    python -m dcfa.model fit        # variants, selection, freeze bundle
"""

from __future__ import annotations

import hashlib
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
from PIL import Image

from dcfa import baseline, geo, naip, prereg, s2_series

CHIP_M = 512
CHIP_PX = 512
YEARS = (2018, 2021, 2023, 2025)
MODEL_YEAR = 2025
CHIP_DIR = geo.ROOT / "data" / "cache" / "model_chips"
WEIGHTS = geo.ROOT / "data" / "cache" / "weights" / "aerial_swinb_si.pth"
WEIGHTS_SHA256 = "f8abf21cadaab2a71859e9d172bec4e5d6b7cc9710882a2f6a4d8aae826db036"
DERIVED = geo.ROOT / "data" / "derived" / "model"
OUT_DIR = geo.ROOT / "data" / "model"
S2_YEARS = list(range(2017, 2027))
CS = (0.01, 0.1, 1.0)
VARIANTS = ("V1", "V2", "V3")
THRESHOLDS = np.round(np.arange(0.05, 0.95 + 1e-9, 0.05), 2)


# ---- chips --------------------------------------------------------------------------------

def chip_path(site_id: str, year: int) -> Path:
    return CHIP_DIR / f"{site_id}_{year}.png"


def render_chip(site_id: str, lon: float, lat: float, year: int) -> Path | None:
    """512 m box at 1.0 m/px; area-averaged (BOX) from the native 0.3/0.6 m pixels."""
    out = chip_path(site_id, year)
    if out.exists():
        return out
    arr = naip.read_mosaic(lon, lat, year, CHIP_M / 2)
    if arr is None:
        return None
    img = Image.fromarray(arr).resize((CHIP_PX, CHIP_PX), Image.Resampling.BOX)
    CHIP_DIR.mkdir(parents=True, exist_ok=True)
    img.save(out)
    return out


def site_points(sites: gpd.GeoDataFrame) -> list[tuple[str, float, float]]:
    rp = sites.to_crs(geo.UTM).geometry.representative_point().to_crs(geo.WGS84)
    return list(zip(sites.site_id, rp.x, rp.y, strict=True))


def render_all(sites: gpd.GeoDataFrame, years=YEARS, workers: int = 4) -> pd.DataFrame:
    jobs = [(s, x, y, yr) for s, x, y in site_points(sites) for yr in years]
    with ThreadPoolExecutor(workers) as ex:
        got = list(ex.map(lambda j: render_chip(*j), jobs))
    return pd.DataFrame({"site_id": [j[0] for j in jobs], "year": [j[3] for j in jobs],
                         "ok": [p is not None for p in got]})


def model_chip(site_id: str) -> tuple[Path, int]:
    """The 2025 chip, or the most recent earlier year if 2025 is missing (flagged)."""
    for yr in sorted(YEARS, reverse=True):
        p = chip_path(site_id, yr)
        if p.exists():
            return p, yr
    raise FileNotFoundError(f"no chip for {site_id}")


# ---- backbone -----------------------------------------------------------------------------

def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def load_backbone(device: str = "mps"):
    import satlaspretrain_models as sp
    import torch
    from satlaspretrain_models.utils import Backbone

    if sha256(WEIGHTS) != WEIGHTS_SHA256:
        raise ValueError("backbone checkpoint hash mismatch")
    w = torch.load(WEIGHTS, map_location="cpu", weights_only=False)
    m = sp.Model(num_channels=3, multi_image=False, backbone=Backbone.SWINB, fpn=False,
                 weights=w)
    return m.eval().to(device)


def embed(paths: list[Path], device: str = "mps", batch: int = 8) -> np.ndarray:
    import torch

    m = load_backbone(device)
    out = []
    with torch.no_grad():
        for i in range(0, len(paths), batch):
            x = np.stack([np.asarray(Image.open(p).convert("RGB")) for p in paths[i:i + batch]])
            t = torch.from_numpy(x).permute(0, 3, 1, 2).float().div(255).to(device)
            feats = m(t)[-1]  # last stage: (B, 1024, 16, 16)
            out.append(feats.mean(dim=(2, 3)).cpu().numpy())
    return np.concatenate(out).astype(np.float32)


# ---- training data ------------------------------------------------------------------------

def train_sites() -> gpd.GeoDataFrame:
    return baseline.load_sites()  # runs check_train_only


def s2_summary(ix: dict[str, np.ndarray], months: list[str]) -> np.ndarray:
    """Yearly medians 2017-2026 of NDVI, BSI, NDBI, brightness: (site, 40)."""
    yrs = np.array([int(m[:4]) for m in months])
    cols = []
    for k in ("ndvi", "bsi", "ndbi", "bright"):
        for y in S2_YEARS:
            cols.append(np.nanmedian(ix[k][:, yrs == y], axis=1))
    return np.stack(cols, axis=1)


def s2_inputs(site_ids: list[str], tag: str = baseline.TRAIN_TAG
              ) -> tuple[dict[str, np.ndarray], list[str]]:
    months = baseline.window_months(tag)  # pinned 2017-01..2026-11, same as the baseline
    assert months[0] == prereg.S2_START
    series = s2_series.load(tag)
    series = series[series.month.isin(months)]
    return baseline.indices(baseline.band_cube(series, site_ids, months)), months


# ---- construction month (Amendment 3 §5) --------------------------------------------------

def start_month(ndvi: np.ndarray, months: list[str]) -> list[str]:
    """Month m (2018-01 .. last-12) maximizing mean NDVI[m-12:m] - mean NDVI[m:m+12]."""
    lo = months.index("2018-01")
    hi = len(months) - 12
    out = []
    for row in ndvi:
        drop = [row[m - 12:m].mean() - row[m:m + 12].mean() for m in range(lo, hi + 1)]
        out.append(months[lo + int(np.argmax(drop))])
    return out


# ---- fitting ------------------------------------------------------------------------------

def design(variant: str, emb: np.ndarray, s2x: np.ndarray) -> np.ndarray:
    return {"V1": emb, "V2": s2x, "V3": np.hstack([emb, s2x])}[variant]


def make_head(c: float):
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler

    return make_pipeline(StandardScaler(),
                         LogisticRegression(C=c, solver="lbfgs", max_iter=5000))


def oof_proba(x: np.ndarray, y: np.ndarray, fold: np.ndarray, c: float) -> np.ndarray:
    p = np.zeros(len(y))
    for k in range(baseline.N_FOLDS):
        tr, te = fold != k, fold == k
        p[te] = make_head(c).fit(x[tr], y[tr]).predict_proba(x[te])[:, 1]
    return p


def best_threshold(p: np.ndarray, y: np.ndarray) -> tuple[float, float]:
    """Threshold maximizing DC F1 over 0.05..0.95; ties go to the smaller threshold."""
    scores = [baseline.f1(p >= t, y) for t in THRESHOLDS]
    j = int(np.argmax(scores))
    return float(THRESHOLDS[j]), float(scores[j])


def nested_oof(emb: np.ndarray, s2x: np.ndarray, y: np.ndarray, fold: np.ndarray
               ) -> tuple[np.ndarray, list[dict]]:
    """Honest estimate: for each outer fold, choose configuration and threshold by inner
    out-of-fold F1 on the other 4 folds (same tie-breaks), refit there, score the held-out
    fold. Reported only; the frozen model is chosen on all folds."""
    pred = np.zeros(len(y), dtype=bool)
    picks = []
    for k in range(baseline.N_FOLDS):
        tr, te = fold != k, fold == k
        best_f, best_cfg = -1.0, None
        for v, c in configs():
            x = design(v, emb, s2x)[tr]
            p = np.zeros(int(tr.sum()))
            for j in sorted(set(fold[tr])):
                itr, ite = fold[tr] != j, fold[tr] == j
                p[ite] = make_head(c).fit(x[itr], y[tr][itr]).predict_proba(x[ite])[:, 1]
            t, f = best_threshold(p, y[tr])
            if f > best_f:  # strict: earlier configuration wins ties
                best_f, best_cfg = f, (v, c, t)
        v, c, t = best_cfg
        head = make_head(c).fit(design(v, emb, s2x)[tr], y[tr])
        pred[te] = head.predict_proba(design(v, emb, s2x)[te])[:, 1] >= t
        picks.append({"fold": k, "variant": v, "C": c, "threshold": t,
                      "inner_f1": round(best_f, 4),
                      "held_out_f1": round(baseline.f1(pred[te], y[te]), 4)})
    return pred, picks


def configs() -> list[tuple[str, float]]:
    """Tie-break order: V1 before V2 before V3, then smaller C."""
    return [(v, c) for v in VARIANTS for c in CS]


# ---- embeddings, fit and freeze -----------------------------------------------------------

EMB_TRAIN = DERIVED / "embeddings_train.npz"


def embed_train() -> None:
    sites = train_sites()
    picks = [model_chip(s) for s in sites.site_id]
    emb = embed([p for p, _ in picks])
    DERIVED.mkdir(parents=True, exist_ok=True)
    np.savez(EMB_TRAIN, site_id=np.array(sites.site_id, dtype=str),
             year=np.array([y for _, y in picks]),
             emb=emb)
    print(emb.shape, "fallback years:", sum(y != MODEL_YEAR for _, y in picks))


def load_emb(site_ids: list[str], path: Path = EMB_TRAIN) -> np.ndarray:
    z = np.load(path)
    pos = {s: i for i, s in enumerate(z["site_id"])}
    return z["emb"][[pos[s] for s in site_ids]]


def tell_labels(site_ids: list[str]) -> pd.DataFrame:
    from dcfa import tells

    t = pd.read_csv(tells.LABELS).set_index("site_id")
    return t.loc[site_ids, list(tells.TELLS)]


def _prf(p: np.ndarray, y: np.ndarray) -> dict:
    tp = int((p & y).sum())
    return {"f1": round(baseline.f1(p, y), 4), "precision": round(tp / max(int(p.sum()), 1), 4),
            "recall": round(tp / max(int(y.sum()), 1), 4), "tp": tp,
            "fp": int((p & ~y).sum()), "fn": int((~p & y).sum())}


def fit() -> dict:
    import pickle

    import sklearn
    import torch

    from dcfa import tells

    sites = train_sites()
    ids = sites.site_id.tolist()
    y = (sites.label == "dc").to_numpy()
    fold = baseline.folds(sites)
    emb = load_emb(ids)
    ix, months = s2_inputs(ids)
    s2x = s2_summary(ix, months)

    rows, probs = [], {}
    for v, c in configs():
        p = oof_proba(design(v, emb, s2x), y, fold, c)
        t, f = best_threshold(p, y)
        probs[(v, c)] = p
        rows.append({"variant": v, "C": c, "threshold": t, "oof_f1": round(f, 4)})
    grid = pd.DataFrame(rows)
    j = int(np.argmax(grid.oof_f1.to_numpy()))  # first maximum = tie-break order
    v, c, thr = grid.variant[j], float(grid.C[j]), float(grid.threshold[j])
    p_oof = probs[(v, c)]

    nested_pred, nested_picks = nested_oof(emb, s2x, y, fold)
    head = make_head(c).fit(design(v, emb, s2x), y)
    p_in = head.predict_proba(design(v, emb, s2x))[:, 1]
    starts = start_month(ix["ndvi"], months)

    # explicit features: one probe per tell on the 2025 embedding (Amendment 3 §6)
    tl = tell_labels(ids)
    probe_rows, probes, probe_oof = [], {}, {}
    for t in tells.TELLS:
        yt = tl[t].to_numpy().astype(bool)
        if yt.sum() < 10:
            probe_rows.append({"tell": t, "n_pos": int(yt.sum()), "built": False})
            continue
        pt = oof_proba(emb, yt, fold, 0.1)
        score = 1 - pt if t == "docks" else pt
        tt, _ = best_threshold(score, y)
        probes[t] = make_head(0.1).fit(emb, yt)
        probe_oof[t] = score
        probe_rows.append({"tell": t, "n_pos": int(yt.sum()), "built": True,
                           "negated": t == "docks", "dc_threshold": tt,
                           "oof_dc": _prf(score >= tt, y)})

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    grid.to_csv(OUT_DIR / "cv_grid.csv", index=False)
    b = pd.read_csv(baseline.OUT_DIR / "train_predictions.csv", keep_default_na=False)
    b = b.set_index("site_id").loc[ids]
    per = pd.DataFrame({
        "site_id": ids, "label": sites.label, "status": sites.status, "geom": sites.geom,
        "fold": fold, "dc": y, "oof_proba": np.round(p_oof, 6), "oof_pred_dc": p_oof >= thr,
        "nested_pred_dc": nested_pred,
        "baseline_oof_pred_dc": b.oof_pred_dc.astype(str).eq("True").to_numpy(),
        "in_sample_proba": np.round(p_in, 6), "start_month": starts,
        **{f"probe_{t}_oof_score": np.round(s, 6) for t, s in probe_oof.items()}})
    per.to_csv(OUT_DIR / "train_predictions.csv", index=False)
    with open(OUT_DIR / "head.pkl", "wb") as f:
        pickle.dump({"variant": v, "C": c, "threshold": thr, "head": head,
                     "probes": probes}, f)

    oof_pred = per.oof_pred_dc.to_numpy()
    by = per.assign(hit=per.oof_pred_dc == per.dc).groupby(["label", "status", "geom"]).agg(
        n=("hit", "size"), flagged_dc=("oof_pred_dc", "sum"))
    out = {
        "chosen": {"variant": v, "C": c, "threshold": thr},
        "n_sites": len(ids), "n_dc": int(y.sum()),
        "nested_out_of_fold": _prf(nested_pred, y),
        "nested_folds": nested_picks,
        "out_of_fold_selected_on_same_folds": _prf(oof_pred, y),
        "baseline_out_of_fold": _prf(per.baseline_oof_pred_dc.to_numpy(), y),
        "oof_by_group": {"|".join(k): {"n": int(r.n), "flagged_dc": int(r.flagged_dc)}
                         for k, r in by.iterrows()},
        "probes": probe_rows,
        "preprocessing": {"chip_m": CHIP_M, "chip_px": CHIP_PX, "resample": "PIL BOX",
                          "model_year": MODEL_YEAR, "fallback": "most recent earlier year",
                          "centre": "site representative point (UTM 18N)",
                          "normalize": "RGB / 255", "feature": "mean of last Swin stage",
                          "s2": "yearly medians 2017-2026 of ndvi, bsi, ndbi, bright",
                          "s2_window": list(baseline.WINDOW)},
        "backbone": {"weights": WEIGHTS.name, "sha256": WEIGHTS_SHA256},
        "versions": {"torch": torch.__version__, "sklearn": sklearn.__version__,
                     "numpy": np.__version__, "python": sys.version.split()[0]},
        "seed": prereg.SEED,
    }
    out["hashes"] = {f: sha256(OUT_DIR / f) for f in
                     ["cv_grid.csv", "train_predictions.csv", "head.pkl"]}
    out["hashes"]["embeddings_train.npz"] = sha256(EMB_TRAIN)
    (OUT_DIR / "freeze.json").write_text(json.dumps(out, indent=2) + "\n")
    return out


# ---- applying the frozen model --------------------------------------------------------

def predict(sites: gpd.GeoDataFrame, tag: str, emb_path: Path, allow_test: bool = False
            ) -> pd.DataFrame:
    """Apply the frozen bundle: chips -> fresh embeddings (saved to emb_path) -> S2 summary
    in the pinned window -> head.pkl and its threshold. Refuses test sites unless
    allow_test is set, which only the single test run may do."""
    import pickle

    if not allow_test:
        baseline.check_train_only(sites)
    frozen = json.loads((OUT_DIR / "freeze.json").read_text())
    if tuple(frozen["preprocessing"]["s2_window"]) != baseline.WINDOW:
        raise ValueError("pinned S2 window differs from the freeze")
    if sha256(OUT_DIR / "head.pkl") != frozen["hashes"]["head.pkl"]:
        raise ValueError("head.pkl hash differs from the freeze")
    with open(OUT_DIR / "head.pkl", "rb") as f:
        b = pickle.load(f)
    ids = sites.site_id.tolist()
    render_all(sites, years=(MODEL_YEAR,))
    picks = [model_chip(s) for s in ids]
    emb = embed([p for p, _ in picks])
    emb_path.parent.mkdir(parents=True, exist_ok=True)
    np.savez(emb_path, site_id=np.array(ids, dtype=str), year=np.array([y for _, y in picks]),
             emb=emb)
    ix, months = s2_inputs(ids, tag)
    s2x = s2_summary(ix, months)
    proba = b["head"].predict_proba(design(b["variant"], emb, s2x))[:, 1]
    dc = proba >= b["threshold"]
    starts = start_month(ix["ndvi"], months)
    out = pd.DataFrame({"site_id": ids, "proba": np.round(proba, 6), "pred_dc": dc,
                        "start_month": [m if d else "" for m, d in zip(starts, dc, strict=True)],
                        "chip_year": [y for _, y in picks]})
    for t, probe in b["probes"].items():
        pt = probe.predict_proba(emb)[:, 1]
        out[f"probe_{t}_score"] = np.round(1 - pt if t == "docks" else pt, 6)
    return out


def check_apply_on_train() -> dict:
    """Re-embed the training chips through predict() and compare with the fit."""
    sites = train_sites()
    fresh = DERIVED / "embeddings_train_recheck.npz"
    out = predict(sites, baseline.TRAIN_TAG, fresh)
    ref = pd.read_csv(OUT_DIR / "train_predictions.csv").set_index("site_id").loc[out.site_id]
    a, b = np.load(EMB_TRAIN)["emb"], np.load(fresh)["emb"]
    r = {"max_abs_embedding_diff": float(np.abs(a - b).max()),
         "max_abs_proba_diff": float(np.abs(out.proba.to_numpy() - ref.in_sample_proba).max()),
         "pred_dc_mismatches": int((out.pred_dc.to_numpy()
                                    != (ref.in_sample_proba >= json.loads(
                                        (OUT_DIR / "freeze.json").read_text()
                                    )["chosen"]["threshold"]).to_numpy()).sum()),
         "baseline_reapplied_mismatches": int((baseline.apply_frozen(
             baseline.TRAIN_TAG, out.site_id.tolist()).pred_dc.to_numpy()
             != pd.read_csv(baseline.OUT_DIR / "train_predictions.csv").set_index("site_id")
             .loc[out.site_id].pred_dc.to_numpy()).sum())}
    (OUT_DIR / "apply_check.json").write_text(json.dumps(r, indent=2) + "\n")
    return r


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "chips":
        r = render_all(train_sites())
        print(r.groupby("year").ok.agg(["sum", "count"]))
    elif cmd == "embed":
        embed_train()
    elif cmd == "check":
        print(json.dumps(check_apply_on_train(), indent=2))
    elif cmd == "fit":
        print(json.dumps(fit(), indent=2))
    else:
        print(__doc__)
