"""F8-50.6: iki self-play ER ciktisini esli karsilastirir.

`selfplay_shift.py er` ciktilari ayni korpusu, ayni tohumu ve ayni vaka
sirasini kullanir; bu yuzden perCase listeleri birebir hizalanabilir.

Kullanim:
    python ml/artifacts/f850/paired_er.py A.json B.json [--out sonuc.json]

A - B isaretini raporlar: negatifse A daha iyi (daha az kayip).
"""
import argparse
import json
import random

RESAMPLES = 20000
SEED = 20261214


def load(path):
    d = json.load(open(path, encoding="utf-8"))
    cases = d["perCase"]
    return [c["name"] for c in cases], [float(c["loss"]) for c in cases], d["summary"]


def paired(da, db, resamples=RESAMPLES, seed=SEED):
    diffs = [x - y for x, y in zip(da, db)]
    mean = sum(diffs) / len(diffs)
    rng = random.Random(seed)
    boots = []
    n = len(diffs)
    for _ in range(resamples):
        s = 0.0
        for _ in range(n):
            s += diffs[rng.randrange(n)]
        boots.append(s / n)
    boots.sort()
    lo = boots[int(0.025 * len(boots))]
    hi = boots[int(0.975 * len(boots)) - 1]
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
    ap.add_argument("a")
    ap.add_argument("b")
    ap.add_argument("--out", default=None)
    args = ap.parse_args(argv)

    na, da, sa = load(args.a)
    nb, db, sb = load(args.b)
    if na != nb:
        raise SystemExit("vaka sirasi uyusmuyor: %d vs %d" % (len(na), len(nb)))

    r = paired(da, db)
    print("A = %s  ER = %.6f  tam isabet = %.4f" % (args.a, sa["mean"], sa["exactMatchRate"]))
    print("B = %s  ER = %.6f  tam isabet = %.4f" % (args.b, sb["mean"], sb["exactMatchRate"]))
    print("A - B ortalama = %+.6f  GA [%+.6f, %+.6f]" % (r["mean"], r["ciLow"], r["ciHigh"]))
    print("A daha iyi %d / B daha iyi %d / esit %d" % (r["aBetter"], r["bBetter"], r["tie"]))
    print("anlamli: %s" % r["significant"])

    payload = {
        "a": {"path": args.a, "er": sa["mean"], "exactMatchRate": sa["exactMatchRate"]},
        "b": {"path": args.b, "er": sb["mean"], "exactMatchRate": sb["exactMatchRate"]},
        "paired": r,
    }
    if args.out:
        with open(args.out, "w", encoding="utf-8", newline="\n") as fh:
            json.dump(payload, fh, indent=2, sort_keys=True)
            fh.write("\n")
        print("yazildi: %s" % args.out)


if __name__ == "__main__":
    main()