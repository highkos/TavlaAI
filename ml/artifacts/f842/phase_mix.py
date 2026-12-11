import sys, collections
sys.path.insert(0, "ml")
import numpy as np
import phase_experts

for name, path in (("all", "ml/runs/f820/split/all.npz"),
                   ("dagger1", "ml/runs/f840/all_dagger.npz"),
                   ("dagger2", "ml/runs/f841/all_dagger2.npz")):
    d = np.load(path, allow_pickle=True)
    x = d["x"]; off = np.asarray(d["offsets"], dtype=np.int64)
    best = np.asarray(d["best"], dtype=np.int64)
    ph = phase_experts.phases_of_vectors(x, 1)
    pos = ph[off[:-1] + best]
    c = collections.Counter(str(p) for p in pos)
    n = sum(c.values())
    print("%-8s %6d  %s" % (name, n, {k: "%d (%.1f%%)" % (v, 100.0*v/n) for k, v in sorted(c.items())}))