"""F8-50.6: ER kaybinin yogunlasmasi -- birkac buyuk vaka mi belirliyor?"""
import json
import sys

for path in sys.argv[1:]:
    d = json.load(open(path, encoding="utf-8"))
    losses = sorted((float(c["loss"]) for c in d["perCase"]), reverse=True)
    n = len(losses)
    total = sum(losses)
    print("%s  n=%d  ER=%.6f  max=%.4f" % (path, n, total / n, losses[0]))
    for k in (1, 5, 10, 25, 50, 100):
        share = sum(losses[:k]) / total
        print("   ilk %3d vaka: toplamin %5.1f%%  (ER'a katki %+.6f)" % (k, 100 * share, sum(losses[:k]) / n))
    nonzero = [x for x in losses if x > 0]
    print("   sifir olmayan vaka: %d (%.1f%%)" % (len(nonzero), 100 * len(nonzero) / n))
    print("")