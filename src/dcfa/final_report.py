"""Every registered number of the single test run as Markdown tables, from `scores.json` and nothing else.

    python -m dcfa.final_report     # prints the tables for docs/TEST_RESULTS.md

Written before the run finished, so the layout could not be chosen by the result.
"""

from __future__ import annotations

import json

from dcfa import final_test

METHOD = {"model": "Model", "baseline": "Baseline"}
VERSION = {"v2": "Audited labels (version 2)", "v1": "First labels (version 1)"}
CUT = {"all": "all sites", "high_confidence": "high-confidence labels only", "campus_once": "without T0019"}
WEIGHT = {"weighted": "frame + S0001 (weight 50.175)", "frame_only": "frame sites only"}


def table(head: list[str], rows: list[list]) -> str:
    lines = [head, ["---"] * len(head), *rows]
    return "\n".join("| " + " | ".join(str(c) for c in r) + " |" for r in lines) + "\n"


def with_ci(d: dict) -> str:
    return f"{d['value']:.3f} ({d['ci95'][0]:.3f} to {d['ci95'][1]:.3f})"


def classification(s: dict, version: str, cut: str) -> str:
    rows = []
    for w, name in WEIGHT.items():
        r = s[f"{version}|{cut}|{w}"]
        for m, label in METHOD.items():
            c = r[m]["sites"]
            rows.append([name, label, *(with_ci(r[m][k]) for k in ("precision", "recall", "f1")), c["tp"], c["fp"], c["fn"]])
    return table(["Sites", "Method", "Precision", "Recall", "F1", "Found", "False alarms", "Missed"], rows)


def difference(s: dict) -> str:
    rows = []
    for v, vn in VERSION.items():
        for c, cn in CUT.items():
            for w, wn in WEIGHT.items():
                r = s[f"{v}|{c}|{w}"]
                rows.append([vn, cn, wn, r["n_sites"], r["n_dc"], with_ci(r["model_minus_baseline_f1"]),
                             "yes" if r["model_beats_baseline"] else "no"])
    return table(["Labels", "Cut", "Sites", "Number", "Data centers", "Model F1 minus baseline F1", "Beats baseline"], rows)


def three_class(s: dict) -> str:
    out = []
    for key, r in s["three_class"].items():
        labels, method, w = key.split("|")
        head = f"**{METHOD[method]}, {labels.replace('_', ' ')}, {WEIGHT[w]}** (macro-F1 {r['macro_f1']:.3f})\n\n"
        rows = [[t, *(f"{v:g}" for v in r["matrix"][t].values()), *(f"{v:.3f}" for v in r["per_class"][t].values())]
                for t in r["matrix"]]
        out.append(head + table(["True class", "called dc", "called warehouse", "called other", "Precision", "Recall", "F1"], rows))
    return "\n".join(out)


def timing(part: dict) -> str:
    rows = []
    for key, r in part.items():
        m, conf = key.split("|")
        if not r["sites"]:
            rows.append([METHOD[m], conf, 0, *["-"] * 6])
            continue
        miss = [("-" if r[k] is None else f"{r[k]:g}") for k in ("miss_months_median", "miss_months_p90")]
        rows.append([METHOD[m], conf, r["sites"], f"{r['hits']} ({r['hit_rate']:.0%})", f"{r['null_hit_rate']:.0%}",
                     f"{r['coverage']:.0%}", *miss, f"{r['median_bracket_months']:g}"])
    return table(["Method", "Label confidence", "Sites", "Hits", "Hits by chance", "With a predicted month",
                  "Median miss (months)", "90th percentile miss", "Median bracket (months)"], rows)


def probes(s: dict) -> str:
    rows = [[k, *(with_ci(r[k][x]) for x in ("precision", "recall", "f1"))] for k, r in s["probes"].items()]
    return table(["Probe used alone", "Precision", "Recall", "F1"], rows)


def report(s: dict) -> str:
    left = s["left_out_cant_tell"]
    parts = ["## Main result: audited labels, all sites\n", classification(s, "v2", "all"),
             "## Model against baseline, every version\n", difference(s)]
    for v, vn in VERSION.items():
        for c, cn in CUT.items():
            if (v, c) != ("v2", "all"):
                parts += [f"### {vn}, {cn}\n", classification(s, v, c)]
    parts += ["## Three classes\n", three_class(s),
              "## Construction start, gravel lots read as graded ground (main)\n", timing(s["construction_start"]),
              "## Construction start, gravel lots read as car parks\n", timing(s["construction_start_lots_undisturbed"]),
              "## Single-feature probes\n", probes(s),
              f"Left out as `cant_tell`: {left['v2']} sites under version 2 and {left['v1']} under version 1.\n",
              "Start dates not scored: " + "; ".join(s["brackets_not_scored"]) + ".\n"]
    return "\n".join(parts)


if __name__ == "__main__":
    print(report(json.loads((final_test.OUT_DIR / "scores.json").read_text())))
