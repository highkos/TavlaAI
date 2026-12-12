import json, os, random, sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
REF = os.path.join(ROOT, "ml", "artifacts", "reference_corpus_v3.json")
OUT = os.path.join(ROOT, "ml", "runs", "f847", "eval_v5.json")
REAL_SHARES = {"contact": 0.433, "bar": 0.323, "race": 0.072, "bearoff": 0.171}
TARGET = 1600
SEED = 20261215
KEEP = ("gnubg2", "random")

src = json.load(open(REF, encoding="utf-8"))
pool = list(src["cases"]) + list(src["diagnostic"])
by_phase = {}
for c in pool:
    if str(c.get("source")) not in KEEP:
        continue
    by_phase.setdefault(str(c.get("phase")), []).append(c)

rng = random.Random(SEED)
picked = []
for ph, share in REAL_SHARES.items():
    want = int(round(share * TARGET))
    have = by_phase.get(ph, [])
    if want > len(have):
        raise SystemExit("%s: %d > %d" % (ph, want, len(have)))
    picked.extend(rng.sample(have, want))
    print("%-8s %4d / %5d" % (ph, want, len(have)))

names = [c["name"] for c in picked]
assert len(set(names)) == len(names)
counts = {}
for c in picked:
    counts[str(c["phase"])] = counts.get(str(c["phase"]), 0) + 1
payload = {
    "corpusVersion": 5,
    "generator": "ml/runs/f847/eval_v5.py",
    "derivedFrom": "ml/artifacts/reference_corpus_v3.json",
    "seed": SEED,
    "targetPositions": TARGET,
    "realPlayShares": REAL_SHARES,
    "excludedSources": ["self"],
    "note": "eval_v4'un bagimsiz tekrari (farkli tohum) -- aracin kararliligi testi.",
    "phaseCounts": counts,
    "cases": picked,
    "splits": {"all": names},
}
json.dump(payload, open(OUT, "w", encoding="utf-8", newline="\n"), indent=2, sort_keys=True)
print("toplam", len(picked), counts)