"""F8-48.4: ER'nin kuyruk yapisi ve temsili kumenin tavan boyu.

Iki soru:
  1. `eval_v4` uzerindeki ortalama ER'yi ne tasiyor? (kuyruk analizi)
  2. Temsili kume daha buyuk olabilir mi? (havuz tavani)

Kullanim:
    python ml/artifacts/f848/tail.py
"""
import collections
import json
import os
import statistics

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
REF = os.path.join(ROOT, "ml", "artifacts", "reference_corpus_v3.json")
REAL = {"contact": 0.433, "bar": 0.323, "race": 0.072, "bearoff": 0.171}
PHASES = ["contact", "bar", "race", "bearoff", "closed"]


def tail():
    d = json.load(open(os.path.join(HERE, "value_diag_v4_P4.json"), encoding="utf-8"))
    pol = d["perCase"]["policy"]
    n = len(pol)
    s = sorted(pol, reverse=True)
    tot = sum(pol)
    out = {
        "caseCount": n,
        "mean": tot / n,
        "median": statistics.median(pol),
        "max": s[0],
        "zeroCount": sum(1 for x in pol if x == 0),
        "topShare": {str(k): sum(s[:k]) / tot for k in (1, 5, 10, 25, 50, 100)},
        "trimmedMean": {str(k): sum(s[k:]) / (n - k) for k in (1, 5, 10, 25, 50, 100)},
        "thresholdShare": {},
    }
    for thr in (0.01, 0.02, 0.05, 0.10):
        c = sum(1 for x in pol if x >= thr)
        out["thresholdShare"][str(thr)] = {
            "count": c,
            "share": c / n,
            "lossShare": sum(x for x in pol if x >= thr) / tot,
        }
    return out


def ceiling():
    src = json.load(open(REF, encoding="utf-8"))
    pool = list(src["cases"]) + list(src["diagnostic"])
    c = collections.Counter((str(x["phase"]), str(x["source"])) for x in pool)
    avail = {p: c[(p, "gnubg2")] + c[(p, "random")] for p in PHASES}
    n_max = min(avail[p] / REAL[p] for p in REAL)
    binding = min(REAL, key=lambda p: avail[p] / REAL[p])
    return {
        "available": avail,
        "realShares": REAL,
        "maxRepresentativeSize": n_max,
        "bindingPhase": binding,
        "allocation": {p: n_max * REAL[p] for p in REAL},
    }


def main():
    t = tail()
    c = ceiling()
    payload = {"tail": t, "ceiling": c}
    json.dump(payload, open(os.path.join(HERE, "tail.json"), "w", encoding="utf-8"),
              indent=2, sort_keys=True)

    print("=== kuyruk (eval_v4, P4) ===")
    print("n=%d ortalama=%.6f medyan=%.6f maks=%.6f" % (
        t["caseCount"], t["mean"], t["median"], t["max"]))
    print("sifir kayip: %d (%.1f%%)" % (t["zeroCount"], 100.0 * t["zeroCount"] / t["caseCount"]))
    for k in ("1", "5", "10", "25", "50", "100"):
        print("  ilk %3s vaka toplamin %%%.1f'i; cikarilinca ortalama %.6f" % (
            k, 100.0 * t["topShare"][k], t["trimmedMean"][k]))
    for thr in ("0.01", "0.02", "0.05", "0.1"):
        v = t["thresholdShare"][thr]
        print("  >= %-4s : %4d vaka (%.1f%%), toplamin %%%.1f" % (
            thr, v["count"], 100.0 * v["share"], 100.0 * v["lossShare"]))

    print()
    print("=== havuz tavani ===")
    for p in PHASES:
        print("  %-8s self-disi %5d, gercek pay %.3f" % (p, c["available"][p], REAL.get(p, 0)))
    print("en buyuk temsili kume N = %.0f (darbogaz: %s)" % (
        c["maxRepresentativeSize"], c["bindingPhase"]))
    for p in REAL:
        print("  %-8s %5.0f" % (p, c["allocation"][p]))


if __name__ == "__main__":
    main()