"""F8-42: bearoff-dahil kapi, ppg dogrulamasi ve dist_weight supurmesi.

Uc olcum tek dosyada toplanir:

  1. bearoff kapi  -- control_<tag>_bearoff.json (bar/contact/race/bearoff)
                      vs control_<tag>_1000.json (bar/contact/race)
  2. ppg           -- ppg_<tag>.json + ppg_compare.json
  3. dist_weight   -- er_dw10_1000.json / er_dw30_1000.json vs er_P2_1000.json

Kullanim:
  python ml/runs/f842/analyze.py --out ml/runs/f842/three_way.json
"""
import argparse
import json
import os
import random
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__)))))
F841 = os.path.join(ROOT, "ml", "runs", "f841")
F842 = os.path.join(ROOT, "ml", "runs", "f842")
ARMS = ("N", "P", "P2")
PHASES = ("bar", "contact", "race", "bearoff")
BOOTSTRAP = 10000
BOOTSTRAP_SEED = 20261211


def _load(path):
    if not os.path.exists(path):
        return None
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def _paired(a, b, samples=BOOTSTRAP, seed=BOOTSTRAP_SEED):
    rng = random.Random(seed)
    d = [x - y for x, y in zip(a, b)]
    n = len(d)
    means = sorted(sum(d[rng.randrange(n)] for _ in range(n)) / n
                   for _ in range(samples))
    mean = sum(d) / n
    lo = means[int(0.025 * samples)]
    hi = means[int(0.975 * samples)]
    better = "a" if hi < 0 else ("b" if lo > 0 else "tie")
    return {"mean": mean, "ciLow": lo, "ciHigh": hi, "better": better,
            "caseCount": n}


def _bootstrap_mean(values, samples=BOOTSTRAP, seed=BOOTSTRAP_SEED):
    rng = random.Random(seed)
    n = len(values)
    means = sorted(sum(values[rng.randrange(n)] for _ in range(n)) / n
                   for _ in range(samples))
    return means[int(0.025 * samples)], means[int(0.975 * samples)]


def _control_block(tag, suffix):
    path = os.path.join(F842, "control_%s%s.json" % (tag, suffix))
    data = _load(path)
    if data is None:
        return None
    paths = data["paths"]
    pol = paths["policy"]
    g0 = paths["gnubg0"]
    counts = data["phaseCounts"]
    total = float(sum(counts.values()))
    contrib = {}
    for phase in PHASES:
        pm = (pol.get("phaseMeans") or {}).get(phase)
        if pm is None:
            continue
        contrib[phase] = pm * counts[phase] / total
    excl = None
    if "bearoff" in counts:
        rest = total - counts["bearoff"]
        pol_rest = sum(contrib[p] for p in contrib if p != "bearoff") * total / rest
        g0_rest = sum((g0["phaseMeans"][p] * counts[p] / total)
                      for p in contrib if p != "bearoff") * total / rest
        excl = {"policy": pol_rest, "gnubg0": g0_rest,
                "ratio": pol_rest / g0_rest if g0_rest else None}
    return {
        "file": os.path.relpath(path, ROOT).replace("\\", "/"),
        "caseCount": data["caseCount"],
        "phaseCounts": counts,
        "bearoffShare": data.get("bearoffShare"),
        "gnubg0": {"mean": g0["mean"], "phaseMeans": g0.get("phaseMeans")},
        "policy": {
            "mean": pol["mean"],
            "exactMatchRate": pol.get("exactMatchRate"),
            "phaseMeans": pol.get("phaseMeans"),
        },
        "ratio": pol["mean"] / g0["mean"] if g0["mean"] else None,
        "contribution": contrib,
        "bearoffExcluded": excl,
        "paired": data.get("paired", {}).get("policy_vs_gnubg0"),
        "perCase": data.get("perCase", {}).get("policy"),
    }


def _ppg_block(tag):
    data = _load(os.path.join(F841, "ppg_%s.json" % tag))
    if data is None:
        return None
    keep = {}
    for key in ("games", "wins", "winRate", "ppg", "ppgCiLow", "ppgCiHigh",
                "standardError", "matchedDiff", "matchedDiffCiLow",
                "matchedDiffCiHigh", "plyPerGame", "path", "gnubgPlies",
                "seed", "model"):
        if key in data:
            keep[key] = data[key]
    return keep


def _er_block(path):
    data = _load(path)
    if data is None:
        return None
    summary = data.get("summary")
    if summary is None:
        return None
    per_case = data.get("perCase") or []
    by_phase = {}
    for row in per_case:
        by_phase.setdefault(row["phase"], []).append(row["loss"])
    phase_means = {k: sum(v) / len(v) for k, v in by_phase.items() if v}
    losses = [row["loss"] for row in per_case]
    ci = _bootstrap_mean(losses) if losses else (None, None)
    return {
        "file": os.path.relpath(path, ROOT).replace("\\", "/"),
        "caseCount": data.get("caseCount"),
        "phaseCounts": data.get("phaseCounts"),
        "mean": summary.get("mean"),
        "ciLow": ci[0],
        "ciHigh": ci[1],
        "median": summary.get("median"),
        "max": summary.get("max"),
        "exactMatchRate": summary.get("exactMatchRate"),
        "phaseMeans": phase_means,
        "perCase": per_case,
    }


def _phase_masks():
    sys.path.insert(0, os.path.join(ROOT, "ml"))
    sys.path.insert(0, os.path.join(ROOT, "ml", "runs", "f839"))
    from selfplay_shift import _balanced_sample, _load_corpus  # noqa: PLC0415

    corpus = _load_corpus(os.path.join(ROOT, "ml", "runs", "f840",
                                       "selfplay_eval.json"))
    cases = _balanced_sample(corpus["cases"], 1000, 20261210, 0.14)
    phases = [c["phase"] for c in cases]
    return {p: [i for i, q in enumerate(phases) if q == p] for p in PHASES}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(F842, "three_way.json"))
    args = ap.parse_args()

    out = {"bearoff": {}, "plain": {}, "ppg": {}, "distWeight": {},
           "phasePaired": {}}

    for tag in ARMS:
        out["bearoff"][tag] = _control_block(tag, "_bearoff")
        out["plain"][tag] = _control_block(tag, "_1000")

    masks = _phase_masks()
    for phase in PHASES:
        idx = masks[phase]
        block = {}
        for a, b in (("P2", "N"), ("P2", "P"), ("P", "N")):
            la = [out["bearoff"][a]["perCase"][i] for i in idx]
            lb = [out["bearoff"][b]["perCase"][i] for i in idx]
            block["%s_vs_%s" % (a, b)] = _paired(la, lb)
        out["phasePaired"][phase] = block

    for tag in ("N", "P2"):
        out["ppg"][tag] = _ppg_block(tag)
    out["ppg"]["compare"] = _load(os.path.join(F841, "ppg_compare.json"))

    out["distWeight"]["P2"] = _er_block(os.path.join(F841, "er_P2_1000.json"))
    for tag in ("dw10", "dw30"):
        out["distWeight"][tag] = _er_block(
            os.path.join(F842, "er_%s_1000.json" % tag))

    for tag in ARMS:
        blk = out["bearoff"][tag]
        if blk:
            blk.pop("perCase", None)

    with open(args.out, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(out, fh, indent=1, sort_keys=True)
        fh.write("\n")

    print("=== bearoff kapi (bar/contact/race/bearoff) ===")
    for tag in ARMS:
        b = out["bearoff"][tag]
        p = out["plain"][tag]
        if b is None:
            print("  %-3s yok" % tag)
            continue
        line = "  %-3s n=%d  gnubg0 %.6f  policy %.6f  oran %.2fx" % (
            tag, b["caseCount"], b["gnubg0"]["mean"], b["policy"]["mean"],
            b["ratio"])
        if p is not None:
            line += "  (bearoff'suz ornek %.2fx)" % p["ratio"]
        print(line)
        print("       fazlar %s" % b["phaseCounts"])
        for phase in PHASES:
            pm = b["policy"]["phaseMeans"].get(phase)
            gm = b["gnubg0"]["phaseMeans"].get(phase)
            if pm is None:
                continue
            r = "" if not gm else "  oran %5.2fx" % (pm / gm)
            print("       %-8s policy %.6f  gnubg0 %.6f  katki %.6f%s" % (
                phase, pm, gm, b["contribution"][phase], r))
        ex = b["bearoffExcluded"]
        if ex:
            print("       bearoff haric: policy %.6f  gnubg0 %.6f  oran %.2fx" % (
                ex["policy"], ex["gnubg0"], ex["ratio"]))
        if b["paired"]:
            print("       eslesmis fark %+.6f [%+.6f, %+.6f] %s" % (
                b["paired"]["mean"], b["paired"]["ciLow"],
                b["paired"]["ciHigh"], b["paired"]["better"]))

    print("=== faz bazli eslesmis fark (bearoff ornegi) ===")
    for phase in PHASES:
        print("  %s" % phase)
        for key, d in out["phasePaired"][phase].items():
            print("    %-8s %+.6f [%+.6f, %+.6f] %s" % (
                key, d["mean"], d["ciLow"], d["ciHigh"], d["better"]))

    print("=== ppg (gnubg 0-ply, 2000 oyun) ===")
    for tag in ("N", "P2"):
        d = out["ppg"][tag]
        if d is None:
            print("  %-3s yok" % tag)
            continue
        print("  %-3s ppg %+.4f [%+.4f, %+.4f]  galibiyet %d/%d  %.1f ply/oyun" % (
            tag, d.get("ppg", 0.0), d.get("ppgCiLow", 0.0),
            d.get("ppgCiHigh", 0.0), d.get("wins", 0), d.get("games", 0),
            d.get("plyPerGame", 0.0)))
    cmp_ = out["ppg"]["compare"]
    if cmp_:
        print("  eslesmis P2-N %+.4f [%+.4f, %+.4f] %s" % (
            cmp_.get("mean", 0.0), cmp_.get("ciLow", 0.0),
            cmp_.get("ciHigh", 0.0), cmp_.get("better")))

    print("=== dist_weight supurmesi (self-play ER, n=1000) ===")
    for tag in ("P2", "dw10", "dw30"):
        d = out["distWeight"][tag]
        if d is None:
            print("  %-4s yok" % tag)
            continue
        print("  %-4s ER %.6f [%.6f, %.6f]  tam-eslesme %.3f" % (
            tag, d["mean"], d["ciLow"], d["ciHigh"], d["exactMatchRate"]))
        pm = d["phaseMeans"] or {}
        print("       bar %.6f  contact %.6f  race %.6f" % (
            pm.get("bar", 0.0), pm.get("contact", 0.0), pm.get("race", 0.0)))

    print("\nyazildi: %s" % args.out)


if __name__ == "__main__":
    main()