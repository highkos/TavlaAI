import json, sys
sys.path.insert(0, "ml")
sys.path.insert(0, "ml/runs/f839")
from selfplay_shift import _balanced_sample, _load_corpus
import gnubg_er

arms = {t: json.load(open("ml/runs/f842/control_%s_bearoff.json" % t, encoding="utf-8"))
        for t in ("N", "P", "P2")}
corpus = _load_corpus("ml/runs/f840/selfplay_eval.json")
cases = _balanced_sample(corpus["cases"], 1000, 20261210, 0.14)
idx = [i for i, c in enumerate(cases) if c["phase"] == "bearoff"]
print("bearoff n=%d" % len(idx))
for t in ("N", "P", "P2"):
    v = [arms[t]["perCase"]["policy"][i] for i in idx]
    nz = [x for x in v if x > 0]
    top = sorted(v, reverse=True)[:5]
    print("%-3s ort %.6f  sifir-disi %d/%d  en buyuk 5 %s" % (
        t, sum(v)/len(v), len(nz), len(v), ["%.4f" % x for x in top]))
print()
print("P2'nin en kotu 8 bearoff vakasi (N ile karsilastirmali):")
rows = []
for i in idx:
    p2 = arms["P2"]["perCase"]["policy"][i]
    n = arms["N"]["perCase"]["policy"][i]
    c = cases[i]
    on = gnubg_er.pip_count(c["board"], c["turn"])
    opp = gnubg_er.pip_count(c["board"], 1 - c["turn"])
    rows.append((p2, n, on, opp, c["name"]))
rows.sort(reverse=True)
for p2, n, on, opp, name in rows[:8]:
    print("  %-12s P2 %.4f  N %.4f  sirada %2d pip  rakip %3d pip" % (name, p2, n, on, opp))