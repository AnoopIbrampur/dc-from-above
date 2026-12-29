"""The single test run and its scoring (§7, Amendments 1 to 5).

    python -m dcfa.final_test ready       # checks only; computes nothing on a test site
    python -m dcfa.final_test download    # Sentinel-2 series for the test sites (resumable)
    python -m dcfa.final_test predict     # both frozen methods, once, into one hashed file
    python -m dcfa.final_test score       # every registered score, from that file

`download` and `predict` refuse to start until Amendment 5 is recorded as adopted in PREREGISTRATION.md, and
`predict` refuses to run twice.
"""

from __future__ import annotations

import csv
import json
import sys
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd

from dcfa import (
    audit,
    audit_result,
    audit_views,
    baseline,
    brackets,
    geo,
    model,
    naip,
    prereg,
    s2_series,
)

PREREG = geo.ROOT / "docs" / "PREREGISTRATION.md"
OUT_DIR = geo.ROOT / "data" / "test_run"
TAG = "test"
POINT_DISC_M = 60  # Amendment 2: point-only sites are read over a 60 m-radius disc
WORKERS = 4
CAMPUS_TWIN = "T0019"  # beside T0020; dropped in the count-the-campus-once version


def sweep_weight() -> float:
    d = json.loads((geo.ROOT / "data" / "labels" / "sweep_summary.json").read_text())
    return d["eligible_cells"] / d["cells_swept"]


# ---- inputs -------------------------------------------------------------------------------

def chip_sites() -> gpd.GeoDataFrame:
    """The 436 frame sites and S0001 with their own outlines or points; photo chips use these."""
    frame = gpd.read_file(audit.FRAME).to_crs(geo.WGS84)[["site_id", "geometry"]]
    swept = gpd.read_file(audit_views.SWEEP_DC).to_crs(geo.WGS84)[["site_id", "geometry"]]
    return pd.concat([frame, swept], ignore_index=True)


def s2_sites(sites: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    """The same sites with every point replaced by its 60 m disc. Without this a point reads one pixel."""
    out = sites.to_crs(geo.UTM)
    point = out.geometry.geom_type == "Point"
    out.loc[point, "geometry"] = out.geometry[point].buffer(POINT_DISC_M)
    return out.to_crs(geo.WGS84)


def require_adopted(text: str | None = None) -> None:
    if "### Amendment 5 (adopted" not in (PREREG.read_text() if text is None else text):
        raise SystemExit("Amendment 5 is not adopted: the test run needs the user's approval first")


def _has_photo(job: tuple[float, float]) -> bool:
    return bool(naip.items_in_box(*job, model.CHIP_M / 2, model.MODEL_YEAR))


def ready() -> dict:
    """Everything that can be checked without computing anything on a test site."""
    sites = chip_sites()
    pts = model.site_points(sites)
    with ThreadPoolExecutor(2) as ex:
        photo = list(ex.map(_has_photo, [(x, y) for _, x, y in pts]))
    frozen = json.loads((model.OUT_DIR / "freeze.json").read_text())
    base = json.loads((baseline.OUT_DIR / "thresholds.json").read_text())
    labels = load_labels("v2")
    return {
        "sites": len(sites), "unique": sites.site_id.is_unique,
        "labels_match_sites": set(labels.site_id) == set(sites.site_id),
        "dc": int((labels.label == "dc").sum()), "cant_tell": int((labels.label == "cant_tell").sum()),
        "points_as_discs": int((sites.geometry.geom_type == "Point").sum()),
        "smallest_s2_area_m2": round(float(s2_sites(sites).to_crs(geo.UTM).area.min())),
        "no_2025_photo": [p[0] for p, ok in zip(pts, photo, strict=True) if not ok],
        "head_hash_ok": model.sha256(model.OUT_DIR / "head.pkl") == frozen["hashes"]["head.pkl"],
        "backbone_hash_ok": model.sha256(model.WEIGHTS) == model.WEIGHTS_SHA256,
        "window_ok": tuple(frozen["preprocessing"]["s2_window"]) == baseline.WINDOW == tuple(base["months"]),
        "brackets": brackets.BRACKETS.exists(),
        "s2_months_on_disk": len(list((s2_series.OUT_ROOT / TAG).glob("*.parquet"))),
        "already_run": (OUT_DIR / "predictions.csv").exists(),
        "amendment_5_adopted": "### Amendment 5 (adopted" in PREREG.read_text(),
    }


# ---- the run ------------------------------------------------------------------------------

def _months(job: tuple[str, str, list[str]]) -> None:
    s2_series.run(Path(job[0]), job[1], job[2])


def download(sites: gpd.GeoDataFrame, tag: str, months: list[str]) -> None:
    """Months do not depend on each other, so several run at once. Finished months are skipped."""
    folder = s2_series.OUT_ROOT / tag
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / "sites.geojson"
    s2_sites(sites).to_file(path, driver="GeoJSON")
    with ProcessPoolExecutor(WORKERS) as ex:
        list(ex.map(_months, [(str(path), tag, [m]) for m in months]))


def fall_back_chips(sites: gpd.GeoDataFrame) -> list[str]:
    """Amendment 3 §2: a site with no 2025 photo uses its most recent earlier one."""
    model.render_all(sites, years=(model.MODEL_YEAR,))
    used = []
    for sid, lon, lat in model.site_points(sites):
        if model.chip_path(sid, model.MODEL_YEAR).exists():
            continue
        used.append(sid)
        for year in sorted(model.YEARS, reverse=True)[1:]:
            if model.render_chip(sid, lon, lat, year):
                break
    return used


def apply(sites: gpd.GeoDataFrame, tag: str, emb_path: Path, allow_test: bool = False) -> pd.DataFrame:
    """Both frozen methods on the same sites, one row per site."""
    if not allow_test:
        baseline.check_train_only(sites)
    baseline.window_months(tag)  # every month must be on disk before anything is computed
    missing = set(sites.site_id) - set(s2_series.load(tag).site_id)
    if missing:
        raise ValueError(f"sites with no Sentinel-2 series: {sorted(missing)}")
    fall_back_chips(sites)
    m = model.predict(sites, tag, emb_path, allow_test=allow_test).set_index("site_id")
    b = baseline.apply_frozen(tag, sites.site_id.tolist()).set_index("site_id")
    out = m.rename(columns={"proba": "model_proba", "pred_dc": "model_dc", "start_month": "model_month"})
    out["baseline_dc"] = b.pred_dc
    out["baseline_month"] = b.clear_month.where(b.pred_dc, "")
    out["baseline_roof_month"] = b.roof_month
    return out.reset_index()


def save_once(pred: pd.DataFrame, folder: Path = OUT_DIR) -> dict:
    path = folder / "predictions.csv"
    if path.exists():
        raise SystemExit(f"{path} exists: the test run happens once")
    folder.mkdir(parents=True, exist_ok=True)
    pred.to_csv(path, index=False)
    manifest = {"predictions.csv": model.sha256(path), "sites": len(pred),
                "labels": {f.name: model.sha256(f) for f in (audit.LABELS, audit_result.V2, brackets.BRACKETS, brackets.BRACKETS_LOTS)},
                "head.pkl": model.sha256(model.OUT_DIR / "head.pkl"),
                "thresholds.json": model.sha256(baseline.OUT_DIR / "thresholds.json"),
                "chips_not_2025": pred.site_id[pred.chip_year != model.MODEL_YEAR].tolist()}
    (folder / "manifest.json").write_text(json.dumps(manifest, indent=1) + "\n")
    return manifest


def load_predictions(folder: Path = OUT_DIR) -> pd.DataFrame:
    path = folder / "predictions.csv"
    if model.sha256(path) != json.loads((folder / "manifest.json").read_text())["predictions.csv"]:
        raise SystemExit("predictions.csv is not the file the run wrote")
    return pd.read_csv(path, keep_default_na=False)


# ---- labels -------------------------------------------------------------------------------

def load_labels(version: str) -> pd.DataFrame:
    """site_id, label, confidence, stratum, weight. S0001 is a high-confidence `dc` in both versions."""
    frame = pd.read_csv({"v1": audit.LABELS, "v2": audit_result.V2}[version], keep_default_na=False)
    frame = frame[["site_id", "label", "confidence"]].assign(stratum="frame", weight=1.0)
    s = pd.read_csv(audit_result.SWEEP_V2, keep_default_na=False)
    s = s[s.label == "dc"][["site_id", "label", "confidence"]].assign(stratum="sweep", weight=sweep_weight())
    return pd.concat([frame, s], ignore_index=True)


def with_auditor_classes(labels: pd.DataFrame) -> pd.DataFrame:
    """Version 2 with the auditor's blind answer where a warehouse/other difference was not reviewed."""
    with audit_result.V2.open(newline="") as fh:
        ids = {r["site_id"] for r in csv.DictReader(fh) if r["source"] == "v1, auditor differed"}
    blind = json.loads((audit.LABELS.with_name("audit_answers.json")).read_text())["blind"]
    out = labels.copy()
    out["label"] = [blind[i]["label"] if i in ids else v for i, v in zip(out.site_id, out.label, strict=True)]
    return out


# ---- scores -------------------------------------------------------------------------------

def prf(tp, fp, fn):
    """Precision, recall and F1; 0 where nothing was called or present. Works on arrays."""
    tp, fp, fn = (np.asarray(v, dtype=float) for v in (tp, fp, fn))
    with np.errstate(invalid="ignore", divide="ignore"):
        p, r, f = tp / (tp + fp), tp / (tp + fn), 2 * tp / (2 * tp + fp + fn)
    return np.nan_to_num(p), np.nan_to_num(r), np.nan_to_num(f)


def resample_counts(stratum: np.ndarray, n: int = prereg.BOOTSTRAP_N, seed: int = prereg.SEED) -> np.ndarray:
    """(resample, site) counts; sites are drawn with replacement inside their own stratum."""
    rng = np.random.default_rng(seed)
    out = np.zeros((n, len(stratum)))
    for s in sorted(set(stratum)):
        where = np.flatnonzero(stratum == s)
        out[:, where] = rng.multinomial(len(where), np.full(len(where), 1 / len(where)), size=n)
    return out


def compare(y: np.ndarray, calls: dict[str, np.ndarray], weight: np.ndarray, stratum: np.ndarray) -> dict:
    """Each method's precision, recall and F1 with intervals, and the paired F1 difference model - baseline."""
    draws = resample_counts(stratum) * weight
    out, boot = {}, {}
    for name, p in calls.items():
        cells = [p & y, p & ~y, ~p & y]
        point = prf(*(weight[c].sum() for c in cells))
        dist = prf(*(draws[:, c].sum(axis=1) for c in cells))
        boot[name] = dist[2]
        out[name] = {k: {"value": round(float(v), 4), "ci95": _ci(d)}
                     for k, v, d in zip(("precision", "recall", "f1"), point, dist, strict=True)}
        out[name]["sites"] = dict(zip(("tp", "fp", "fn"), (int(c.sum()) for c in cells), strict=True))
    if {"model", "baseline"} <= set(calls):
        gap = out["model"]["f1"]["value"] - out["baseline"]["f1"]["value"]
        ci = _ci(boot["model"] - boot["baseline"])
        out["model_minus_baseline_f1"] = {"value": round(gap, 4), "ci95": ci}
        out["model_beats_baseline"] = bool(gap > 0 and ci[0] > 0)
    return out | {"n_sites": len(y), "n_dc": int(y.sum()), "dc_weight": round(float(weight[y].sum()), 3)}


def _ci(d: np.ndarray) -> list[float]:
    return [round(float(v), 4) for v in np.percentile(d, [2.5, 97.5])]


def three_class(label: np.ndarray, called: np.ndarray, weight: np.ndarray) -> dict:
    """Rows are true classes. The warehouse column is always empty, and its precision and F1 are 0."""
    guess = np.where(called, "dc", "other")
    names = ("dc", "warehouse", "other")
    m = {t: {g: round(float(weight[(label == t) & (guess == g)].sum()), 3) for g in names} for t in names}
    per = {}
    for c in names:
        tp = m[c][c]
        p, r, f = prf(tp, sum(m[t][c] for t in names) - tp, sum(m[c].values()) - tp)
        per[c] = {"precision": round(float(p), 4), "recall": round(float(r), 4), "f1": round(float(f), 4)}
    return {"matrix": m, "per_class": per, "macro_f1": round(float(np.mean([v["f1"] for v in per.values()])), 4)}


def timing(rows: list[dict], month: dict[str, str]) -> dict:
    """Hit rate, miss in months, coverage and the null reference over the scored brackets."""
    if not rows:
        return {"sites": 0}
    inside = {r["site_id"]: brackets.months(r["after"], r["by"]) for r in rows}
    miss = {i: brackets.miss(month[i], v) for i, v in inside.items() if month[i]}
    n = len(rows)
    return {"sites": n, "hits": sum(v == 0 for v in miss.values()),
            "hit_rate": round(sum(v == 0 for v in miss.values()) / n, 4),
            "coverage": round(len(miss) / n, 4),
            "null_hit_rate": round(float(np.mean([brackets.null_hit_rate(v) for v in inside.values()])), 4),
            "median_bracket_months": float(np.median([len(v) for v in inside.values()])),
            "miss_months_median": float(np.median(list(miss.values()))) if miss else None,
            "miss_months_p90": float(np.percentile(list(miss.values()), 90)) if miss else None}


def score(pred: pd.DataFrame, labels: dict[str, pd.DataFrame], bracket_rows: list[dict],
          probe_thresholds: dict[str, float] | None = None, auditor: pd.DataFrame | None = None,
          lot_rows: list[dict] | None = None) -> dict:
    pred = pred.set_index("site_id")
    flag = {m: pred[f"{m}_dc"].astype(str).eq("True") for m in ("model", "baseline")}
    out: dict = {"left_out_cant_tell": {v: int((t.label == "cant_tell").sum()) for v, t in labels.items()}}

    def run(t: pd.DataFrame) -> dict:
        ids = t.site_id.tolist()
        return compare((t.label == "dc").to_numpy(), {m: f.loc[ids].to_numpy() for m, f in flag.items()},
                       t.weight.to_numpy(), t.stratum.to_numpy())

    for v, t in labels.items():
        t = t[t.label != "cant_tell"]
        cuts = {"all": t, "high_confidence": t[t.confidence == "high"], "campus_once": t[t.site_id != CAMPUS_TWIN]}
        for name, c in cuts.items():
            out[f"{v}|{name}|weighted"] = run(c)
            out[f"{v}|{name}|frame_only"] = run(c[c.stratum == "frame"])
    main = labels["v2"][labels["v2"].label != "cant_tell"]
    ids = main.site_id.tolist()
    tables = {"version_2": main} | ({"auditor_classes": auditor[auditor.site_id.isin(ids)]} if auditor is not None else {})
    out["three_class"] = {
        f"{name}|{m}|{cut}": three_class(c.label.to_numpy(), f.loc[c.site_id].to_numpy(), c.weight.to_numpy())
        for name, t in tables.items() for m, f in flag.items()
        for cut, c in (("weighted", t), ("frame_only", t[t.stratum == "frame"]))}
    out["probes"] = {
        k: compare((main.label == "dc").to_numpy(),
                   {k: pred.loc[ids, f"probe_{k}_score"].astype(float).to_numpy() >= cut},
                   main.weight.to_numpy(), main.stratum.to_numpy())
        for k, cut in (probe_thresholds or {}).items()}
    conf = labels["v2"].set_index("site_id").confidence

    def starts(rows: list[dict]) -> dict:
        scored = [r for r in rows if r["scored"] == "yes"]
        return {f"{m}|{c}": timing([r for r in scored if c == "all" or conf[r["site_id"]] == c],
                                   pred[f"{m}_month"].to_dict())
                for m in ("model", "baseline") for c in ("all", "high", "low")}

    out["construction_start"] = starts(bracket_rows)
    if lot_rows is not None:
        out["construction_start_lots_undisturbed"] = starts(lot_rows)
    out["brackets_not_scored"] = [r["site_id"] + ": " + r["scored"][4:] for r in bracket_rows if r["scored"] != "yes"]
    return out


def main(cmd: str) -> None:
    if cmd == "ready":
        print(json.dumps(ready(), indent=1))
    elif cmd == "download":
        require_adopted()
        months = pd.period_range(*baseline.WINDOW, freq="M").strftime("%Y-%m").tolist()
        download(chip_sites(), TAG, months)
        baseline.window_months(TAG)
    elif cmd == "predict":
        require_adopted()
        if (OUT_DIR / "predictions.csv").exists():
            raise SystemExit("predictions.csv exists: the test run happens once")
        pred = apply(chip_sites(), TAG, model.DERIVED / "embeddings_test.npz", allow_test=True)
        print(json.dumps(save_once(pred), indent=1))
    elif cmd == "score":
        rows, lots = ([*csv.DictReader(f.open(newline=""))] for f in (brackets.BRACKETS, brackets.BRACKETS_LOTS))
        frozen = json.loads((model.OUT_DIR / "freeze.json").read_text())
        cut = {p["tell"]: p["dc_threshold"] for p in frozen["probes"] if p["built"]}
        labels = {v: load_labels(v) for v in ("v2", "v1")}
        out = score(load_predictions(), labels, rows, cut, with_auditor_classes(labels["v2"]), lots)
        (OUT_DIR / "scores.json").write_text(json.dumps(out, indent=1) + "\n")
        print(json.dumps({k: out[k] for k in ("v2|all|weighted", "v2|all|frame_only")}, indent=1))
    else:
        print(__doc__)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "")
