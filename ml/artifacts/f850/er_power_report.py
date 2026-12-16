"""F8-50.18: `er_power.py` ciktisindan esli bootstrap tablosu uretir.

Tek kosuda hesaplanan tum anahtarlari (gnubg0, gnubg1, modeller, topluluk)
birbirine karsi esli karsilastirir. numpy varsa hizli, yoksa saf Python.

Kullanim:
    python ml/artifacts/f850/er_power_report.py er_power_6811.json \
        [--base P8] [--out rapor.json]
"""
import argparse
import json
import random

RESAMPLES = 20000
SEED = 20261214


def _boot_numpy(diffs, resamples, seed):
    import numpy as np

    arr = np.asarray(diffs, dtype=np.float64)
    rng = np.random.default_rng(seed)
    n = arr.size
    idx = rng.integers(0, n, size=(resamples, n))
    means = arr[idx].mean(axis=1)
    means.sort()
    return float(means[int(0.025 * resamples)]), float(means[int(0.975 * resamples) - 1])


def _boot_python(diffs, resamples, seed):
    rng = random.Random(seed)
    n = len(diffs)
    boots = []
    for _ in range(resamples):
        s = 0.0
        for _ in range(n):
            s += diffs[rng.randrange(n)]
        boots.append(s / n)
    boots.sort()
    return boots[int(0.025 * len(boots))], boots[int(0.975 * len(boots)) - 1]


def paired(da, db, resamples=RESAMPLES, seed=SEED):
    diffs = [x - y for x, y in zip(da, db)]
    n = len(diffs)
    mean = sum(diffs) / n
    try:
        lo, hi = _boot_numpy(diffs, resamples, seed)
    except ImportError:
        lo, hi = _boot_python(diffs, resamples, seed)
    return {
        "caseCount": n,
        "mean": mean,
        "ciLow": lo,
        "ciHigh": hi,
        "aBetter": sum(1 for x in diffs if x < 0),
        "bBetter": sum(1 for x in diffs if x > 0),
        "tie": sum(1 for x in diffs if x == 0),
        "significant": bool(lo > 0 or hi < 0),
    }


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("path")
    ap.add_argument("--base", default=None, help="taban anahtar (varsayilan: ilk model)")
    ap.add_argument("--out", default=None)
    args = ap.parse_args(argv)

    d = json.load(open(args.path, encoding="utf-8"))
    keys = d["keys"]
    per_case = d["perCase"]
    losses = {k: [float(c["choices"][k]["loss"]) for c in per_case] for k in keys}

    print("vaka sayisi: %d" % len(per_case))
    print()
    print("%-12s %10s %10s" % ("anahtar", "ER", "tam isabet"))
    for k in keys:
        s = d["summary"][k]
        print("%-12s %10.6f %10.4f" % (k, s["mean"], s["exactMatchRate"]))
    print("%-12s %10.6f" % ("oracle", d["oracle"]["mean"]))
    print()

    base = args.base
    if base is None:
        base = keys[2] if len(keys) > 2 else keys[0]

    pairs = []
    for k in keys:
        if k == base:
            continue
        pairs.append((k, base))
    if "gnubg1" in keys and "gnubg0" in keys:
        pairs.append(("gnubg1", "gnubg0"))

    print("%-12s %-12s %10s  %-24s %s" % ("A", "B", "A-B", "GA", "anlamli"))
    results = []
    for a, b in pairs:
        r = paired(losses[a], losses[b])
        results.append({"a": a, "b": b, **r})
        print(
            "%-12s %-12s %+10.6f  [%+.6f, %+.6f]  %s"
            % (a, b, r["mean"], r["ciLow"], r["ciHigh"], "EVET" if r["significant"] else "hayir")
        )

    if args.out:
        payload = {
            "path": args.path,
            "caseCount": len(per_case),
            "summary": d["summary"],
            "oracle": d["oracle"],
            "pairs": results,
        }
        with open(args.out, "w", encoding="utf-8", newline="\n") as fh:
            json.dump(payload, fh, indent=2, sort_keys=True)
            fh.write("\n")
        print("yazildi: %s" % args.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
