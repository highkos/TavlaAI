"""F8-48.2: temsili kumenin kararlilik testi.

`eval_v4` ile ayni tasarimda, farkli tohumla ikinci bir kume (`eval_v5`)
kurulur ve ayni kollar onda da olculur. Amac: ER'nin **mutlak seviyesi** mi
yoksa **kol siralamasi** mi kumeden kumeye oynuyor?

Kullanim:
    python ml/artifacts/f848/stability.py
"""
import json
import os
import random

HERE = os.path.dirname(os.path.abspath(__file__))
ARMS = ["N", "P2", "P3c", "P3d", "P4"]
PPG = {"N": -0.115, "P2": -0.0245, "P3c": -0.0135, "P3d": -0.0765, "P4": -0.004}
RESAMPLES = 20000
SEED = 20261214


def load(tag):
    out = {}
    for a in ARMS:
        p = os.path.join(HERE, "value_diag_%s_%s.json" % (tag, a))
        out[a] = json.load(open(p, encoding="utf-8"))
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
    return mean, boots[int(0.025 * len(boots))], boots[int(0.975 * len(boots)) - 1]


def rank(vals):
    order = sorted(range(len(vals)), key=lambda i: vals[i])
    r = [0] * len(vals)
    for pos, i in enumerate(order):
        r[i] = pos + 1
    return r


def spearman(xs, ys):
    n = len(xs)
    rx, ry = rank(xs), rank(ys)
    d2 = sum((rx[i] - ry[i]) ** 2 for i in range(n))
    return 1 - 6 * d2 / (n * (n * n - 1))


def main():
    v4 = load("v4")
    v5 = load("v5")

    er4 = {a: v4[a]["paths"]["policy"]["mean"] for a in ARMS}
    er5 = {a: v5[a]["paths"]["policy"]["mean"] for a in ARMS}
    comb = {a: (er4[a] + er5[a]) / 2 for a in ARMS}

    shifts = [er5[a] - er4[a] for a in ARMS]
    mean_shift = sum(shifts) / len(shifts)
    var = sum((d - mean_shift) ** 2 for d in shifts) / (len(shifts) - 1)
    sigma_set = (var / 2) ** 0.5

    pairs = {}
    for a in ARMS:
        if a == "P4":
            continue
        m4, l4, h4 = paired(v4["P4"]["perCase"]["policy"], v4[a]["perCase"]["policy"])
        m5, l5, h5 = paired(v5["P4"]["perCase"]["policy"], v5[a]["perCase"]["policy"])
        pairs["P4_vs_%s" % a] = {
            "v4": {"mean": m4, "ciLow": l4, "ciHigh": h4},
            "v5": {"mean": m5, "ciLow": l5, "ciHigh": h5},
            "shift": m5 - m4,
        }

    order = sorted(ARMS, key=lambda a: PPG[a])
    pa = [PPG[a] for a in order]
    rho4 = spearman(pa, [er4[a] for a in order])
    rho5 = spearman(pa, [er5[a] for a in order])
    rhoc = spearman(pa, [comb[a] for a in order])

    payload = {
        "arms": ARMS,
        "erV4": er4,
        "erV5": er5,
        "erCombined": comb,
        "setShift": {"mean": mean_shift, "sd": var ** 0.5, "sigmaSet": sigma_set,
                     "perArm": {a: er5[a] - er4[a] for a in ARMS}},
        "pairs": pairs,
        "spearman": {"v4": rho4, "v5": rho5, "combined": rhoc},
        "orderV4": sorted(ARMS, key=lambda a: er4[a]),
        "orderV5": sorted(ARMS, key=lambda a: er5[a]),
        "orderCombined": sorted(ARMS, key=lambda a: comb[a]),
        "orderPpg": order,
    }
    json.dump(payload, open(os.path.join(HERE, "stability.json"), "w", encoding="utf-8"),
              indent=2, sort_keys=True)

    print("%-5s %9s %9s %9s %+9s" % ("arm", "v4", "v5", "birl.", "kayma"))
    for a in sorted(ARMS, key=lambda x: comb[x]):
        print("%-5s %9.6f %9.6f %9.6f %+9.6f" % (a, er4[a], er5[a], comb[a], er5[a] - er4[a]))
    print()
    print("set kaymasi: ortalama %+0.6f, sd %.6f, sigma_set %.6f" % (mean_shift, var ** 0.5, sigma_set))
    print()
    print("%-10s %9s %9s %9s" % ("cift", "v4", "v5", "fark"))
    for k in sorted(pairs):
        v = pairs[k]
        print("%-10s %9.6f %9.6f %+9.6f" % (k, v["v4"]["mean"], v["v5"]["mean"], v["shift"]))
    print()
    print("Spearman: v4 %.4f  v5 %.4f  birlestirilmis %.4f" % (rho4, rho5, rhoc))
    print("sira v4 :", payload["orderV4"])
    print("sira v5 :", payload["orderV5"])
    print("sira birl.:", payload["orderCombined"])
    print("sira ppg:", order)


if __name__ == "__main__":
    main()