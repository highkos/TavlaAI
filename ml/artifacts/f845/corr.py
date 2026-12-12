import json, numpy as np
def load(p):
    d = {}
    for line in open(p, encoding="utf-8"):
        line = line.strip()
        if not line: continue
        try: r = json.loads(line)
        except json.JSONDecodeError: continue
        d[int(r["pair"])] = [float(v) for v in r["scores"]]
    return d
a = load("ml/runs/f845/ck_P3c.jsonl"); b = load("ml/runs/f845/ck_P4.jsonl")
common = sorted(set(a) & set(b))
sa = np.array([sum(a[i]) for i in common]); sb = np.array([sum(b[i]) for i in common])
print("pairs", len(common))
print("corr(pair sums) = %.4f" % np.corrcoef(sa, sb)[0,1])
print("sd a %.4f  sd b %.4f  sd diff %.4f" % (sa.std(ddof=1), sb.std(ddof=1), (sb-sa).std(ddof=1)))
print("indep sd diff would be %.4f" % np.sqrt(sa.var(ddof=1)+sb.var(ddof=1)))
d = sb - sa
print("diff mean %.4f  se %.4f" % (d.mean(), d.std(ddof=1)/np.sqrt(d.size)))
ident = int((d == 0).sum())
print("identical pairs %d (%.3f)" % (ident, ident/len(common)))
nz = d[d != 0]
print("non-identical: n=%d mean %.4f sd %.4f" % (nz.size, nz.mean(), nz.std(ddof=1)))
# per-game correlation
ga = np.array([v for i in common for v in a[i]]); gb = np.array([v for i in common for v in b[i]])
print("corr(per game) = %.4f" % np.corrcoef(ga, gb)[0,1])