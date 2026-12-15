"""Sentinel-2 rule baseline (PREREGISTRATION §5, made concrete by Amendment 2).

Fixed form, three thresholds:
- clearing month: first month with NDVI < t1 and BSI > t2, holding for 2 consecutive months;
- roof month: first month after clearing with brightness > t3 and BSI < t2, holding 2 months;
- predict DC if both are found, otherwise "other". It never predicts warehouse.

Tuning runs on Loudoun training sites only. This module refuses any site whose ID is not a
training ID (R, RN or RP plus digits) or whose geometry falls outside the train area.

    python -m dcfa.baseline          # grid search, writes data/baseline/
"""

from __future__ import annotations

import hashlib
import json
from itertools import product

import geopandas as gpd
import numpy as np
import pandas as pd

from dcfa import geo, prereg, s2_series

BANDS = ["B02", "B03", "B04", "B08", "B11", "B12"]
HOLD = 2  # months a condition must hold (§5.3, §5.4)
BLOCK_M = 5_000
N_FOLDS = 5
TRAIN_TAG = "train_v2"
OUT_DIR = geo.ROOT / "data" / "baseline"
TRAIN_ID = r"^R(N|P)?\d+$"
WINDOW = ("2017-01", "2026-11")  # months the thresholds were tuned on; pinned for the test run

T1 = np.round(np.arange(0.20, 0.50 + 1e-9, 0.05), 2)   # NDVI
T2 = np.round(np.arange(-0.10, 0.20 + 1e-9, 0.05), 2)  # BSI
T3 = np.round(np.arange(0.08, 0.20 + 1e-9, 0.02), 2)   # brightness


# ---- series -------------------------------------------------------------------------------

def band_cube(series: pd.DataFrame, site_ids: list[str], months: list[str]) -> dict[str, np.ndarray]:
    """Bands as (site, month) arrays. A month is missing only if the site has no row there or
    n_clear == 0 (§5.1). Interior gaps are filled linearly in time; leading and trailing gaps
    take the nearest observed month (they cannot be filled linearly)."""
    s = series[series.n_clear > 0]
    out = {}
    for b in BANDS:
        w = s.pivot(index="site_id", columns="month", values=b).reindex(
            index=site_ids, columns=months)
        w = w.T.interpolate(method="linear", limit_area="inside").ffill().bfill().T
        out[b] = w.to_numpy(dtype=float)
    return out


def indices(c: dict[str, np.ndarray]) -> dict[str, np.ndarray]:
    """NDVI, BSI, NDBI and visible brightness. BSI = ((B11+B04)-(B08+B02))/((B11+B04)+(B08+B02))."""
    with np.errstate(invalid="ignore", divide="ignore"):
        ndvi = (c["B08"] - c["B04"]) / (c["B08"] + c["B04"])
        a, b = c["B11"] + c["B04"], c["B08"] + c["B02"]
        bsi = (a - b) / (a + b)
        ndbi = (c["B11"] - c["B08"]) / (c["B11"] + c["B08"])
    bright = (c["B02"] + c["B03"] + c["B04"]) / 3
    return {"ndvi": ndvi, "bsi": bsi, "ndbi": ndbi, "bright": bright}


# ---- rule ---------------------------------------------------------------------------------

def _first_hold(cond: np.ndarray, after: np.ndarray | None = None) -> np.ndarray:
    """Index of the first month starting a run of HOLD True months (strictly after `after`,
    if given), or -1."""
    run = cond[:, : cond.shape[1] - HOLD + 1].copy()
    for k in range(1, HOLD):
        run &= cond[:, k: cond.shape[1] - HOLD + 1 + k]
    if after is not None:
        cols = np.arange(run.shape[1])[None, :]
        run &= (cols > after[:, None]) & (after[:, None] >= 0)
    first = run.argmax(axis=1)
    return np.where(run.any(axis=1), first, -1)


def detect(ix: dict[str, np.ndarray], t1: float, t2: float, t3: float
           ) -> tuple[np.ndarray, np.ndarray]:
    """(clearing month index, roof month index) per site; -1 where not found."""
    clear = _first_hold((ix["ndvi"] < t1) & (ix["bsi"] > t2))
    roof = _first_hold((ix["bright"] > t3) & (ix["bsi"] < t2), after=clear)
    return clear, roof


def predict(ix: dict[str, np.ndarray], t1: float, t2: float, t3: float) -> np.ndarray:
    return detect(ix, t1, t2, t3)[1] >= 0


def f1(pred: np.ndarray, y: np.ndarray) -> float:
    tp = int((pred & y).sum())
    fp, fn = int((pred & ~y).sum()), int((~pred & y).sum())
    return 0.0 if tp == 0 else 2 * tp / (2 * tp + fp + fn)


def grid() -> list[tuple[float, float, float]]:
    """Grid points in tie-break order: smaller t1 index first, then t2, then t3."""
    return list(product(T1, T2, T3))


def best(scores: list[float]) -> int:
    """Index of the highest score; on ties the earliest in grid order wins."""
    return int(np.argmax(np.asarray(scores)))  # argmax returns the first maximum


# ---- sites and folds ----------------------------------------------------------------------

def load_sites() -> gpd.GeoDataFrame:
    sites = gpd.read_file(geo.ROOT / "data" / "train" / "train_sites.geojson")
    check_train_only(sites)
    return sites[sites.label != "cant_tell"].reset_index(drop=True)


def check_train_only(sites: gpd.GeoDataFrame) -> None:
    bad = ~sites.site_id.str.match(TRAIN_ID)
    if bad.any():
        raise ValueError(f"non-training site IDs reached the baseline: {list(sites.site_id[bad])}")
    roles = pd.Series(geo.assign_role(sites))
    if (roles != "train").any():
        raise ValueError(f"sites outside the train area: {list(sites.site_id[roles != 'train'])}")


def folds(sites: gpd.GeoDataFrame) -> np.ndarray:
    """5 km UTM blocks, assigned to 5 folds at random (seed 20261214)."""
    p = sites.to_crs(geo.UTM).geometry.representative_point()
    block = (np.floor(p.x / BLOCK_M).astype(int).astype(str) + "_"
             + np.floor(p.y / BLOCK_M).astype(int).astype(str))
    uniq = sorted(block.unique())
    order = np.random.default_rng(prereg.SEED).permutation(len(uniq))
    fold_of = {uniq[j]: i % N_FOLDS for i, j in enumerate(order)}
    return block.map(fold_of).to_numpy()


def window_months(tag: str) -> list[str]:
    """The pinned month window, after checking the tag's month files cover it with no gap."""
    have = {f.stem for f in (s2_series.OUT_ROOT / tag).glob("*.parquet")}
    want = pd.period_range(*WINDOW, freq="M").strftime("%Y-%m").tolist()
    missing = [m for m in want if m not in have]
    if missing:
        raise ValueError(f"{tag}: month files missing inside the pinned window: {missing}")
    return want


def apply_frozen(tag: str, site_ids: list[str]) -> pd.DataFrame:
    """The frozen baseline on any sites' series, cut to the pinned window."""
    frozen = json.loads((OUT_DIR / "thresholds.json").read_text())
    if tuple(frozen["months"]) != WINDOW:
        raise ValueError("pinned window differs from the one the thresholds were tuned on")
    t = frozen["thresholds"]
    months = window_months(tag)
    series = s2_series.load(tag)
    ix = indices(band_cube(series[series.month.isin(months)], site_ids, months))
    clear, roof = detect(ix, t["t1_ndvi"], t["t2_bsi"], t["t3_brightness"])
    return pd.DataFrame({"site_id": site_ids, "pred_dc": roof >= 0,
                         "clear_month": [months[i] if i >= 0 else "" for i in clear],
                         "roof_month": [months[i] if i >= 0 else "" for i in roof]})


# ---- search -------------------------------------------------------------------------------

def search(ix: dict[str, np.ndarray], y: np.ndarray, fold: np.ndarray) -> dict:
    pts = grid()
    preds = np.stack([predict(ix, *p) for p in pts])  # (grid, site)
    scores = [f1(pr, y) for pr in preds]
    chosen = best(scores)
    oof = np.zeros_like(y)
    per_fold = []
    for k in range(N_FOLDS):
        tr, te = fold != k, fold == k
        j = best([f1(pr[tr], y[tr]) for pr in preds])
        oof[te] = preds[j][te]
        per_fold.append({"fold": k, "n_sites": int(te.sum()), "n_dc": int(y[te].sum()),
                         "t1": float(pts[j][0]), "t2": float(pts[j][1]), "t3": float(pts[j][2]),
                         "f1_tune": round(f1(preds[j][tr], y[tr]), 4),
                         "f1_held_out": round(f1(preds[j][te], y[te]), 4)})
    return {"points": pts, "scores": scores, "chosen": chosen, "preds": preds,
            "oof": oof, "per_fold": per_fold}


def _sha(path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    sites = load_sites()
    series = s2_series.load(TRAIN_TAG)
    # month axis from the month files: a month with no scene under the cloud cap has a file
    # but no rows, and is filled like any month with no clear pixel (§5.1)
    months = sorted(f.stem for f in (s2_series.OUT_ROOT / TRAIN_TAG).glob("*.parquet"))
    expect = pd.period_range(months[0], months[-1], freq="M").strftime("%Y-%m").tolist()
    assert months == expect and months[0] == prereg.S2_START, "month files have gaps"
    empty = [m for m in months if m not in set(series.month)]
    missing = set(sites.site_id) - set(series.site_id)
    assert not missing, f"sites with no series: {sorted(missing)}"

    ids = sites.site_id.tolist()
    ix = indices(band_cube(series, ids, months))
    y = (sites.label == "dc").to_numpy()
    fold = folds(sites)
    r = search(ix, y, fold)

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    g = pd.DataFrame(r["points"], columns=["t1", "t2", "t3"])
    g["f1_all_sites"] = np.round(r["scores"], 4)
    g.to_csv(OUT_DIR / "cv_grid.csv", index=False)

    t1, t2, t3 = r["points"][r["chosen"]]
    clear, roof = detect(ix, t1, t2, t3)
    per_site = pd.DataFrame({
        "site_id": ids, "label": sites.label, "status": sites.status, "geom": sites.geom,
        "fold": fold, "dc": y, "pred_dc": roof >= 0, "oof_pred_dc": r["oof"],
        "clear_month": [months[i] if i >= 0 else "" for i in clear],
        "roof_month": [months[i] if i >= 0 else "" for i in roof]})
    per_site.to_csv(OUT_DIR / "train_predictions.csv", index=False)
    pd.DataFrame(r["per_fold"]).to_csv(OUT_DIR / "folds.csv", index=False)

    pred, oof = per_site.pred_dc.to_numpy(), per_site.oof_pred_dc.to_numpy()
    def prf(p):
        tp = int((p & y).sum())
        return {"f1": round(f1(p, y), 4), "precision": round(tp / max(p.sum(), 1), 4),
                "recall": round(tp / max(y.sum(), 1), 4), "tp": tp,
                "fp": int((p & ~y).sum()), "fn": int((~p & y).sum())}
    out = {
        "thresholds": {"t1_ndvi": float(t1), "t2_bsi": float(t2), "t3_brightness": float(t3)},
        "n_sites": len(ids), "n_dc": int(y.sum()), "months": [months[0], months[-1]],
        "series_tag": TRAIN_TAG, "months_with_no_scene": empty,
        "n_grid_points": len(r["points"]),
        "n_tied_at_best": int(np.sum(np.isclose(r["scores"], r["scores"][r["chosen"]]))),
        "all_sites_in_sample": prf(pred),
        "out_of_fold": prf(oof),
    }
    out["hashes"] = {f: _sha(OUT_DIR / f) for f in
                     ["cv_grid.csv", "folds.csv", "train_predictions.csv"]}
    (OUT_DIR / "thresholds.json").write_text(json.dumps(out, indent=2) + "\n")
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
