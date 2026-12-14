"""F8-50.6: ER farkinin faz kirilimi ve buyuk hatalarin kimligi."""
import json
import sys

a_path, b_path = sys.argv[1], sys.argv[2]
A = json.load(open(a_path, encoding="utf-8"))
B = json.load(open(b_path, encoding="utf-8"))
ca, cb = A["perCase"], B["perCase"]
assert [c["name"] for c in ca] == [c["name"] for c in cb]

print("A = %s" % a_path.split("/")[-1])
print("B = %s" % b_path.split("/")[-1])
print("")

phases = {}
for x, y in zip(ca, cb):
    ph = x["phase"]
    d = phases.setdefault(ph, {"n": 0, "a": 0.0, "b": 0.0})
    d["n"] += 1
    d["a"] += float(x["loss"])
    d["b"] += float(y["loss"])

print("%-10s %5s %10s %10s %12s" % ("faz", "n", "A ER", "B ER", "A-B"))
for ph in sorted(phases):
    d = phases[ph]
    print("%-10s %5d %10.6f %10.6f %+12.6f"
          % (ph, d["n"], d["a"] / d["n"], d["b"] / d["n"], (d["a"] - d["b"]) / d["n"]))
print("")

diffs = [(float(x["loss"]) - float(y["loss"]), x["name"], x["phase"],
          float(x["loss"]), float(y["loss"])) for x, y in zip(ca, cb)]
diffs.sort(reverse=True)
print("A'nin B'den en cok kotu oldugu 10 vaka:")
for d, name, ph, la, lb in diffs[:10]:
    print("   %-10s %-8s A=%.4f B=%.4f  fark=%+.4f" % (name, ph, la, lb, d))
print("")
print("A'nin B'den en cok iyi oldugu 10 vaka:")
for d, name, ph, la, lb in diffs[-10:]:
    print("   %-10s %-8s A=%.4f B=%.4f  fark=%+.4f" % (name, ph, la, lb, d))