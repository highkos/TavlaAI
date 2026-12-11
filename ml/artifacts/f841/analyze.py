"""F8-41: uc yonlu karsilastirma (N / P / P2).

Ayni taze self-play setinde (tohum 20261212) eslesmis bootstrap ile
politika ER'sini karsilastirir; gnubg 0-ply kontrolunu ve gnubg
korpusundaki value_diag sonuclarini da ayni tabloya koyar.
"""
from __future__ import annotations

import argparse
import json
import random
import sys
from pathlib import Path

PHASES = ("bar", "contact", "race", "bearoff")


def _load(path: Path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _paired(a, b, samples: int = 10000, seed: int = 7) -> dict:
    """b - a eslesmis farkinin bootstrap GA'si."""
    n = len(a)
    assert n == len(b), (n, len(b))
    diffs = [b[i] - a[i] for i in range(n)]
    mean = sum(diffs) / n
    rng = random.Random(seed)
    means = []
    for _ in range(samples):
        s = 0.0
        for _ in range(n):
            s += diffs[rng.randrange(n)]
        means.append(s / n)
    means.sort()
    lo = means[int(0.025 * samples)]
    hi = means[int(0.975 * samples) - 1]
    better = "a" if hi < 0 else ("b" if lo > 0 else "tie")
    return {
        "mean": round(mean, 6),
        "ciLow": round(lo, 6),
        "ciHigh": round(hi, 6),
        "better": better,
        "caseCount": n,
    }


def _er_series(path: Path):
    d = _load(path)
    losses = [c["loss"] for c in d["perCase"]]
    phases = [c["phase"] for c in d["perCase"]]
    return d, losses, phases


def _phase_subset(losses, phases, phase):
    return [losses[i] for i in range(len(losses)) if phases[i] == phase]


def _mean(xs):
    return round(sum(xs) / len(xs), 6) if xs else None


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="F8-41 uc yonlu karsilastirma")
    p.add_argument("--er", nargs=2, action="append", required=True,
                   metavar=("LABEL", "PATH"))
    p.add_argument("--control", nargs=2, action="append", default=[],
                   metavar=("LABEL", "PATH"))
    p.add_argument("--diag", nargs=2, action="append", default=[],
                   metavar=("LABEL", "PATH"))
    p.add_argument("--samples", type=int, default=10000)
    p.add_argument("--out", required=True)
    args = p.parse_args(argv)

    report = {"er": {}, "control": {}, "corpus": {}}

    series = {}
    for label, path in args.er:
        d, losses, phases = _er_series(Path(path))
        series[label] = (losses, phases)
        report["er"][label] = {
            "mean": _mean(losses),
            "exactMatchRate": d["summary"]["exactMatchRate"],
            "phaseMeans": {ph: _mean(_phase_subset(losses, phases, ph))
                           for ph in PHASES},
            "phaseCounts": d["phaseCounts"],
        }

    labels = [l for l, _ in args.er]
    report["erPaired"] = {}
    for i in range(len(labels)):
        for j in range(i + 1, len(labels)):
            a, b = labels[i], labels[j]
            la, pa = series[a]
            lb, pb = series[b]
            entry = {"overall": _paired(la, lb, args.samples)}
            for ph in PHASES:
                sa = _phase_subset(la, pa, ph)
                sb = _phase_subset(lb, pb, ph)
                if len(sa) >= 20 and len(sa) == len(sb):
                    entry[ph] = _paired(sa, sb, args.samples)
            report["erPaired"]["%s_vs_%s" % (b, a)] = entry

    for label, path in args.control:
        d = _load(Path(path))
        report["control"][label] = {
            "paths": {k: {"mean": v["mean"], "phaseMeans": v.get("phaseMeans")}
                      for k, v in d["paths"].items()},
            "paired": d.get("paired", {}),
        }

    for label, path in args.diag:
        d = _load(Path(path))
        report["corpus"][label] = {
            k: {"mean": d["paths"][k]["mean"],
                "exactMatchRate": d["paths"][k]["exactMatchRate"],
                "phaseMeans": d["paths"][k]["phaseMeans"]}
            for k in ("policy", "value", "blend")
        }
        report["corpus"][label]["symmetry"] = d["symmetry"]

    diag_labels = [l for l, _ in args.diag]
    if len(diag_labels) >= 2:
        report["corpusPaired"] = {}
        for i in range(len(diag_labels)):
            for j in range(i + 1, len(diag_labels)):
                a, b = diag_labels[i], diag_labels[j]
                da = _load(Path(dict(args.diag)[a]))
                db = _load(Path(dict(args.diag)[b]))
                entry = {}
                for k in ("policy", "value", "blend"):
                    entry[k] = _paired(da["perCase"][k], db["perCase"][k],
                                       args.samples)
                report["corpusPaired"]["%s_vs_%s" % (b, a)] = entry

    Path(args.out).write_text(json.dumps(report, indent=2, sort_keys=True),
                              encoding="utf-8")
    print(json.dumps(report, indent=1, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())