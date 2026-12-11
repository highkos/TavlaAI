import os, sys
import numpy as np
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
p = os.path.join(ROOT, "ml", "runs", "f843", "gammon_race2.npz")
d = np.load(p, allow_pickle=True)
print("keys", list(d.keys()))
offs = d["offsets"]
ce = d["cand_equity"]
n = len(offs) - 1
spreads = []
nvalid = []
for i in range(n):
    a, b = int(offs[i]), int(offs[i+1])
    row = ce[a:b]
    row = row[np.isfinite(row)]
    nvalid.append(len(row))
    if len(row) >= 2:
        spreads.append(float(row.max() - row.min()))
spreads = np.array(spreads)
nvalid = np.array(nvalid)
print("positions", n, "with >=2 valid", len(spreads))
print("valid candidates per position: min %d med %d max %d" % (nvalid.min(), int(np.median(nvalid)), nvalid.max()))
for q in (10, 25, 50, 75, 90, 95, 99):
    print("  spread p%-2d = %.4f" % (q, np.percentile(spreads, q)))
print("  spread mean %.4f  max %.4f" % (spreads.mean(), spreads.max()))
print("  spread < 0.001: %.1f%%   < 0.005: %.1f%%   >= 0.02: %.1f%%" % (
    100.0*(spreads < 0.001).mean(), 100.0*(spreads < 0.005).mean(), 100.0*(spreads >= 0.02).mean()))