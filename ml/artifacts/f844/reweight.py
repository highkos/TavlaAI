"""F8-44c: kontrol kapisini gercek oyun faz karisimiyla yeniden agirliklandir."""
import json, os, sys
sys.path.insert(0, r"F:\Projects\VijualStudioski\TavlaAI_Project\ml")

ROOT = r"F:\Projects\VijualStudioski\TavlaAI_Project"
mix = json.load(open(os.path.join(ROOT, "ml/runs/f844/phase_mix.json"), encoding="utf-8"))
real = mix["mix"]
print("gercek oyun faz karisimi:", real)

arms = {}
for tag, p in (("P2","ml/runs/f842/control_P2_bearoff.json"),
               ("P3c","ml/runs/f843/control_P3c_bearoff.json"),
               ("P3d","ml/runs/f843/control_P3d_bearoff.json")):
    d = json.load(open(os.path.join(ROOT, p), encoding="utf-8"))
    arms[tag] = d["paths"]["policy"]["phaseMeans"]

ctrl = {"contact": 0.516, "bar": 0.215, "race": 0.129, "bearoff": 0.140}
print()
print("%-5s %10s %10s %10s" % ("arm", "control", "realW", "ratio"))
base = None
for tag, pm in arms.items():
    c = sum(ctrl[k] * pm.get(k, 0.0) for k in ctrl)
    r = sum(real.get(k, 0.0) * pm.get(k, 0.0) for k in ctrl)
    print("%-5s %10.6f %10.6f %10.3f" % (tag, c, r, r / c))
    if base is None: base = r
print()
print("gercek agirlikli siralama (kucuk = iyi):")
for tag, pm in sorted(arms.items(), key=lambda kv: sum(real.get(k,0.0)*kv[1].get(k,0.0) for k in ctrl)):
    r = sum(real.get(k, 0.0) * pm.get(k, 0.0) for k in ctrl)
    print("  %-5s %.6f" % (tag, r))