import json, random

def load(p):
    return json.load(open(p, encoding="utf-8"))["perCase"]["policy"]

def paired(a, b, samples=10000, seed=20261211):
    d = [x - y for x, y in zip(a, b)]
    rng = random.Random(seed)
    k = len(d)
    means = sorted(sum(d[rng.randrange(k)] for _ in range(k)) / k
                   for _ in range(samples))
    return sum(d) / k, means[int(0.025 * samples)], means[int(0.975 * samples)], k

arms = {
    "P2": load("ml/artifacts/f841/value_diag_P2.json"),
    "dw10": load("ml/runs/f842/dw10/value_diag.json"),
    "dw30": load("ml/runs/f842/dw30/value_diag.json"),
}
for a, b in (("dw30", "P2"), ("dw10", "P2"), ("dw30", "dw10")):
    m, lo, hi, k = paired(arms[a], arms[b])
    v = "a" if hi < 0 else ("b" if lo > 0 else "tie")
    print("%-5s - %-5s %+.6f [%+.6f, %+.6f] %s  n=%d" % (a, b, m, lo, hi, v, k))