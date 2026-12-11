import json, random

def load(p):
    d = json.load(open(p, encoding="utf-8"))
    return {r["name"]: r for r in d["perCase"]}

def paired(a, b, samples=10000, seed=20261211):
    names = sorted(set(a) & set(b))
    d = [a[n]["loss"] - b[n]["loss"] for n in names]
    rng = random.Random(seed)
    k = len(d)
    means = sorted(sum(d[rng.randrange(k)] for _ in range(k)) / k
                   for _ in range(samples))
    return sum(d) / k, means[int(0.025 * samples)], means[int(0.975 * samples)], k

arms = {
    "P2": load("ml/runs/f841/er_P2_1000.json"),
    "dw10": load("ml/runs/f842/er_dw10_1000.json"),
    "dw30": load("ml/runs/f842/er_dw30_1000.json"),
}
for a, b in (("dw30", "P2"), ("dw10", "P2"), ("dw30", "dw10")):
    m, lo, hi, k = paired(arms[a], arms[b])
    v = "a" if hi < 0 else ("b" if lo > 0 else "tie")
    print("%-5s - %-5s %+.6f [%+.6f, %+.6f] %s  n=%d" % (a, b, m, lo, hi, v, k))

# faz bazli
for phase in ("bar", "contact", "race"):
    print("== %s" % phase)
    for a, b in (("dw30", "P2"), ("dw10", "P2")):
        sub_a = {n: r for n, r in arms[a].items() if r["phase"] == phase}
        sub_b = {n: r for n, r in arms[b].items() if r["phase"] == phase}
        m, lo, hi, k = paired(sub_a, sub_b)
        v = "a" if hi < 0 else ("b" if lo > 0 else "tie")
        print("   %-5s - %-5s %+.6f [%+.6f, %+.6f] %s  n=%d" % (a, b, m, lo, hi, v, k))