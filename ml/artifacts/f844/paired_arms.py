import json, sys, os
sys.path.insert(0, r"F:\Projects\VijualStudioski\TavlaAI_Project\ml")
import value_diag

arms = {}
for tag, p in (("P2","ml/runs/f842/control_P2_bearoff.json"),
               ("P3c","ml/runs/f843/control_P3c_bearoff.json"),
               ("P3d","ml/runs/f843/control_P3d_bearoff.json")):
    if not os.path.exists(p):
        print("MISSING", p); continue
    d = json.load(open(p, encoding="utf-8"))
    arms[tag] = d
    print(tag, "n=", d["caseCount"], "policy mean=", d["paths"]["policy"]["mean"],
          "gnubg0 mean=", d["paths"]["gnubg0"]["mean"])

tags = list(arms)
for i in range(len(tags)):
    for j in range(i+1, len(tags)):
        a, b = tags[i], tags[j]
        la = arms[a]["perCase"]["policy"]; lb = arms[b]["perCase"]["policy"]
        if len(la) != len(lb):
            print(a, b, "len mismatch", len(la), len(lb)); continue
        d = value_diag.paired_difference(la, lb, samples=20000)
        print("%s vs %s: %+.6f [%+.6f, %+.6f] better=%s" % (
            a, b, d["mean"], d["ciLow"], d["ciHigh"], d["better"]))