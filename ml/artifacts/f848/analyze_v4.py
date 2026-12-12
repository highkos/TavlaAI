"""F8-48: butun kollari temsili kumede (eval_v4) olcer.

F8-47 temsili bir degerlendirme kumesi kurdu (eval_v4, 1599 vaka, gercek
oyun faz paylari, `self` dislanmis). Bu betik o kumede **butun gecmis
kollari** olcup esli karsilastirir.

Kullanim:
    python ml/artifacts/f848/analyze_v4.py

Girdi: ml/artifacts/f848/value_diag_v4_<kol>.json (value_diag --per-case).
Cikti: arms_v4.json, paired_v4.json, fit_v4.json
"""
import json
import os
import random

HERE = os.path.dirname(os.path.abspath(__file__))
ARMS = ["N", "P", "P2", "P3", "P3b", "P3c", "P3d", "P4", "dw10", "dw30"]
PPG = {"N": -0.115, "P2": -0.0245, "P3c": -0.0135, "P3d": -0.0765, "P4": -0.004}
RESAMPLES = 20000
SEED = 20261214


def load():
    out = {}
    for a in ARMS:
        p = os.path.join(HERE, "value_diag_v4_%s.json" % a)
        d = json.load(open(p, encoding="utf-8"))
        out[a] = d
    return out


def paired(da, db):
    diffs = [x - y for x, y in zip(da, db)]
    mean = sum(diffs) / len(diffs)
    rng = random.Random(SEED)
    boots = []
    for _ in range(RESAMPLES):
        s = 0.0
        for _ in range(len(diffs)):
            s += diffs[rng.randrange(len(diffs))]
        boots.append(s / len(diffs))
    boots.sort()
    lo = boots[int(0.025 * len(boots))]
    hi = boots[int(0.975 * len(boots)) - 1]
    return {
        "mean": mean,
        "ciLow": lo,
        "ciHigh": hi,
        "aBetter": sum(1 for x in diffs if x < 0),
        "bBetter": sum(1 for x in diffs if x > 0),
        "tie": sum(1 for x in diffs if x == 0),
        "significant": bool(lo > 0 or hi < 0),
    }


def rank(vals):
    order = sorted(range(len(vals)), key=lambda i: vals[i])
    r = [0] * len(vals)
    for pos, i in enumerate(order):
        r[i] = pos + 1
    return r


def main():
    data = load()
    n = len(data["P4"]["perCase"]["policy"])
    for a in ARMS:
        if len(data[a]["perCase"]["policy"]) != n:
            raise SystemExit("%s: n uyusmuyor" % a)

    arms = {}
    for a in ARMS:
        pol = data[a]["paths"]["policy"]
        arms[a] = {
            "er": pol["mean"],
            "ciLow": pol["ciLow"],
            "ciHigh": pol["ciHigh"],
            "exactMatchRate": pol["exactMatchRate"],
            "phaseMeans": pol["phaseMeans"],
            "ppg0": PPG.get(a),
        }
    json.dump({"caseCount": n, "arms": arms}, open(os.path.join(HERE, "arms_v4.json"), "w"),
              indent=2, sort_keys=True)

    pairs = {}
    for a in ARMS:
        if a == "P4":
            continue
        pairs["P4_vs_%s" % a] = paired(data["P4"]["perCase"]["policy"],
                                      data[a]["perCase"]["policy"])
    json.dump({"caseCount": n, "resamples": RESAMPLES, "seed": SEED, "pairs": pairs},
              open(os.path.join(HERE, "paired_v4.json"), "w"), indent=2, sort_keys=True)

    have = [a for a in ARMS if PPG.get(a) is not None]
    have.sort(key=lambda a: PPG[a])
    pa = [PPG[a] for a in have]
    ea = [arms[a]["er"] for a in have]
    m = len(have)
    rp, re = rank(pa), rank(ea)
    d2 = sum((rp[i] - re[i]) ** 2 for i in range(m))
    rho = 1 - 6 * d2 / (m * (m * m - 1))
    mx = sum(pa) / m
    my = sum(ea) / m
    sxy = sum((pa[i] - mx) * (ea[i] - my) for i in range(m))
    sxx = sum((pa[i] - mx) ** 2 for i in range(m))
    b = sxy / sxx
    a0 = my - b * mx
    ss = sum((ea[i] - my) ** 2 for i in range(m))
    res = sum((ea[i] - (a0 + b * pa[i])) ** 2 for i in range(m))
    json.dump({
        "arms": have,
        "ppg": pa,
        "er": ea,
        "spearman": rho,
        "slope": b,
        "intercept": a0,
        "r2": 1 - res / ss,
        "ppgPerEr": 1.0 / b,
    }, open(os.path.join(HERE, "fit_v4.json"), "w"), indent=2, sort_keys=True)

    print("%-5s %9s %9s %9s %6s" % ("arm", "ER", "lo", "hi", "exact"))
    for a in sorted(ARMS, key=lambda x: arms[x]["er"]):
        v = arms[a]
        print("%-5s %9.6f %9.6f %9.6f %6.3f" % (a, v["er"], v["ciLow"], v["ciHigh"],
                                                v["exactMatchRate"]))
    print()
    print("%-12s %9s %9s %9s %s" % ("pair", "mean", "lo", "hi", "sig"))
    for k in sorted(pairs):
        v = pairs[k]
        print("%-12s %9.6f %9.6f %9.6f %s" % (k, v["mean"], v["ciLow"], v["ciHigh"],
                                              "*" if v["significant"] else ""))
    print()
    print("Spearman rho = %.4f (n=%d)" % (rho, m))
    print("ER = %.6f + %.6f * ppg, R2 = %.4f, ppg/ER = %.2f" % (a0, b, 1 - res / ss, 1.0 / b))


if __name__ == "__main__":
    main()