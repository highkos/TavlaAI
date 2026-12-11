import os, sys
import numpy as np
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
for name in ("gammon_race2.npz", "gammon_race_near.npz"):
    d = np.load(os.path.join(ROOT, "ml", "runs", "f843", name), allow_pickle=True)
    offs = d["offsets"]; ce = d["cand_equity"]
    n = len(offs) - 1
    sp = []
    for i in range(n):
        row = ce[int(offs[i]):int(offs[i+1])]
        row = row[np.isfinite(row)]
        if len(row) >= 2:
            sp.append(float(row.max() - row.min()))
    sp = np.array(sp)
    print("%-24s n=%d  spread med %.4f  p75 %.4f  p90 %.4f  max %.4f  <0.001 %.1f%%  >=0.02 %.1f%%" % (
        name, n, np.median(sp), np.percentile(sp,75), np.percentile(sp,90), sp.max(),
        100.0*(sp<0.001).mean(), 100.0*(sp>=0.02).mean()))