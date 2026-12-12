import json, random

v3 = json.load(open("ml/artifacts/reference_corpus_v3.json"))
pool = [c for c in v3["diagnostic"] if c["phase"] == "bar" and c["source"] != "self"]
print("pool", len(pool))
rng = random.Random(20261213)
rng.shuffle(pool)
sel = pool[:800]
out = dict(v3)
out["cases"] = sel
out["diagnostic"] = []
out["phaseCounts"] = {"contact": 0, "race": 0, "bar": len(sel), "bearoff": 0, "closed": 0}
out["notes"] = ["F8-47: diagnostic bar pool sample, self excluded, seed 20261213"]
json.dump(out, open("ml/runs/f847/diag_bar.json", "w"), indent=1)
print("wrote", len(sel))