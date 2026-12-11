import json
for tag, p in (("P2","ml/runs/f842/control_P2_bearoff.json"),
               ("P3c","ml/runs/f843/control_P3c_bearoff.json"),
               ("P3d","ml/runs/f843/control_P3d_bearoff.json"),
               ("P4","ml/runs/f844/control_P4_bearoff.json")):
    d = json.load(open(p, encoding="utf-8"))
    g0 = d["paths"]["gnubg0"]; po = d["paths"]["policy"]
    print("%-4s policy %.6f  ratio %.3f  bar %.3f contact %.3f race %.3f bearoff %.3f" % (
        tag, po["mean"], po["mean"]/g0["mean"],
        po["phaseMeans"].get("bar",0)/g0["phaseMeans"].get("bar",1),
        po["phaseMeans"].get("contact",0)/g0["phaseMeans"].get("contact",1),
        po["phaseMeans"].get("race",0)/g0["phaseMeans"].get("race",1),
        po["phaseMeans"].get("bearoff",0)/g0["phaseMeans"].get("bearoff",1)))