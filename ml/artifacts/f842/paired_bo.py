import json, random, sys
sys.path.insert(0, "ml")
sys.path.insert(0, "ml/runs/f839")
from selfplay_shift import _balanced_sample, _load_corpus

def load(tag):
    return json.load(open("ml/runs/f842/control_%s_bearoff.json" % tag, encoding="utf-8"))

def paired(a, b, samples=10000, seed=20261211):
    rng = random.Random(seed)
    d = [x - y for x, y in zip(a, b)]
    n = len(d)
    means = []
    for _ in range(samples):
        means.append(sum(d[rng.randrange(n)] for _ in range(n)) / n)
    means.sort()
    return sum(d) / n, means[int(0.025 * samples)], means[int(0.975 * samples)]

arms = {t: load(t) for t in ("N", "P", "P2")}
corpus = _load_corpus("ml/runs/f840/selfplay_eval.json")
cases = _balanced_sample(corpus["cases"], 1000, 20261210, 0.14)
phases = [c["phase"] for c in cases]
print("faz sayilari", {p: phases.count(p) for p in sorted(set(phases))})
for t in ("N", "P", "P2"):
    pc = arms[t]["perCase"]["policy"]
    print("  %-3s perCase ort %.6f  paths ort %.6f" % (
        t, sum(pc) / len(pc), arms[t]["paths"]["policy"]["mean"]))

for phase in ("bar", "contact", "race", "bearoff"):
    idx = [i for i, p in enumerate(phases) if p == phase]
    print("== %s n=%d" % (phase, len(idx)))
    for a, b in (("P2", "N"), ("P2", "P"), ("P", "N")):
        la = [arms[a]["perCase"]["policy"][i] for i in idx]
        lb = [arms[b]["perCase"]["policy"][i] for i in idx]
        m, lo, hi = paired(la, lb)
        verdict = "a" if hi < 0 else ("b" if lo > 0 else "tie")
        print("   %s-%s %+.6f [%+.6f, %+.6f] %s" % (a, b, m, lo, hi, verdict))