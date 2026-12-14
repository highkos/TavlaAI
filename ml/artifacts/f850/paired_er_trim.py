"""F8-50.6: kirpilmis eslesmis bootstrap.

Ust `k` vaka (|fark|'a gore) atildiktan sonra A - B farki anlamli mi?
"""
import argparse
import json
import random

RESAMPLES = 20000
SEED = 20261214


def load(path):
    d = json.load(open(path, encoding="utf-8"))
    return [float(c["loss"]) for c in d["perCase"]]


def boot(diffs, resamples=RESAMPLES, seed=SEED):
    n = len(diffs)
    mean = sum(diffs) / n
    rng = random.Random(seed)
    bs = []
    for _ in range(resamples):
        s = 0.0
        for _ in range(n):
            s += diffs[rng.randrange(n)]
        bs.append(s / n)
    bs.sort()
    return mean, bs[int(0.025 * len(bs))], bs[int(0.975 * len(bs)) - 1]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("a")
    ap.add_argument("b")
    args = ap.parse_args()
    da, db = load(args.a), load(args.b)
    diffs = [x - y for x, y in zip(da, db)]
    order = sorted(range(len(diffs)), key=lambda i: -abs(diffs[i]))
    print("A = %s" % args.a.split("/")[-1])
    print("B = %s" % args.b.split("/")[-1])
    print("")
    for trim in (0, 1, 5, 10, 25, 50):
        keep = sorted(order[trim:])
        sub = [diffs[i] for i in keep]
        m, lo, hi = boot(sub)
        sig = "ANLAMLI" if (lo > 0 or hi < 0) else "degil"
        print("ust %2d |fark| atildi (n=%4d): A-B = %+.6f  GA [%+.6f, %+.6f]  %s"
              % (trim, len(sub), m, lo, hi, sig))


if __name__ == "__main__":
    main()