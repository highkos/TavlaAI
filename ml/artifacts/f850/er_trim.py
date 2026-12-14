"""F8-50.6: ER metriginin kirpilma duyarliligi.

ER ortalamasi birkac buyuk vaka tarafindan belirleniyor. Ust %1'i
kirptigimizda modeller arasindaki fark kaliyor mu?
"""
import json
import sys

paths = sys.argv[1:]
data = {}
for p in paths:
    d = json.load(open(p, encoding="utf-8"))
    data[p] = [float(c["loss"]) for c in d["perCase"]]

n = len(next(iter(data.values())))
print("vaka sayisi: %d" % n)
print("")
for trim in (0, 1, 5, 10, 25):
    print("--- ust %d vaka kirpildi (n=%d) ---" % (trim, n - trim))
    for p, losses in data.items():
        s = sorted(losses, reverse=True)[trim:]
        print("   %-46s ER = %.6f" % (p.split("/")[-1], sum(s) / len(s)))
    print("")