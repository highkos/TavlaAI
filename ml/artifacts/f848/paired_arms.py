"""F8-48: iki `value_diag --per-case` ciktisini esli karsilastirir.

Kullanim:
    python ml/artifacts/f848/paired_arms.py A.json B.json [--out sonuc.json]

A - B isaretini raporlar: negatifse A daha iyi (daha az kayip).
"""
import argparse
import json
import random

RESAMPLES = 20000
SEED = 20261214


def load(path):
    d = json.load(open(path, encoding="utf-8"))
    return d["perCase"]["policy"], d["paths"]["policy"]["mean"]


def paired(da, db, resamples=RESAMPLES, seed=SEED):
    diffs = [x - y for x, y in zip(da, db)]
    mean = sum(diffs) / len(diffs)
    rng = random.Random(seed)
    boots = []
    for _ in range(resamples):
        s = 0.0
        for _ in range(len(diffs)):
            s += diffs[rng.randrange(len(diffs))]
        boots.append(s / len(diffs))
    boots.sort()
    lo = boots[int(0.025 * len(boots))]
    hi = boots[int(0.975 * len(boots)) - 1]
    return {
        "caseCount": len(diffs),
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
    ap.add_argument("a")
    ap.add_argument("b")
    ap.add_argument("--out", default=None)
    ap.add_argument("--resamples", type=int, default=RESAMPLES)
    ap.add_argument("--seed", type=int, default=SEED)
    args = ap.parse_args(argv)

    da, ma = load(args.a)
    db, mb = load(args.b)
    if len(da) != len(db):
        raise SystemExit("vaka sayisi uyusmuyor: %d vs %d" % (len(da), len(db)))

    res = paired(da, db, args.resamples, args.seed)
    res["a"] = args.a
    res["b"] = args.b
    res["aEr"] = ma
    res["bEr"] = mb
    res["resamples"] = args.resamples
    res["seed"] = args.seed

    print("A = %s  ER %.6f" % (args.a, ma))
    print("B = %s  ER %.6f" % (args.b, mb))
    print("A - B = %.6f [%.6f, %.6f]  A<B %d  A>B %d  berabere %d  %s" % (
        res["mean"], res["ciLow"], res["ciHigh"], res["aBetter"], res["bBetter"],
        res["tie"], "ANLAMLI" if res["significant"] else "anlamsiz"))

    if args.out:
        json.dump(res, open(args.out, "w", encoding="utf-8"), indent=2, sort_keys=True)
        print("yazildi: %s" % args.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())