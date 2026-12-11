"""F8-43: gammon-yarisi bearoff korpusu -- P3 vs P2 vs N.

Uc olcum tek dosyada toplanir:

  1. bearoff kapi  -- control_<tag>_bearoff.json (bar/contact/race/bearoff)
  2. duz kontrol   -- control_<tag>_1000.json (bar/contact/race)
  3. self-play ER  -- er_<tag>_1000.json

F8-42'nin ``analyze.py`` dosyasindan turetilmistir; fark, P3'un
``ml/runs/f843`` altinda olmasi ve uc spesifik vakanin (sp-01721,
sp-01949, sp-01951) tek tek izlenmesidir.

Kullanim:
  python ml/runs/f843/analyze.py --out ml/runs/f843/three_way.json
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
F843 = os.path.join(ROOT, "ml", "runs", "f843")
ARMS = ("N", "P", "P2", "P3", "P3b", "P3c", "P3d")
PHASES = ("bar", "contact", "race", "bearoff")
BOOTSTRAP = 10000
BOOTSTRAP_SEED = 20261211
WATCH = ("sp-01721", "sp-01949", "sp-01951")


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


def _arm_dir(tag):
    return F843 if tag.startswith("P3") else F842


def _control_block(tag, suffix):
    path = os.path.join(_arm_dir(tag), "control_%s%s.json" % (tag, suffix))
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
    if "bearoff" in counts and counts["bearoff"] < total:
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
    names = [c.get("name") for c in cases]
    return ({p: [i for i, q in enumerate(phases) if q == p] for p in PHASES},
            names)


def _watch_cases(names):
    out = {}
    for tag in WATCH:
        idx = [i for i, n in enumerate(names) if n == tag]
        if idx:
            out[tag] = idx[0]
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(F843, "three_way.json"))
    args = ap.parse_args()

    out = {"bearoff": {}, "plain": {}, "er": {}, "phasePaired": {},
           "watch": {}}

    for tag in ARMS:
        out["bearoff"][tag] = _control_block(tag, "_bearoff")
        out["plain"][tag] = _control_block(tag, "_1000")

    masks, names = _phase_masks()
    pairs = [("P3", "P2"), ("P3", "N"), ("P2", "N")]
    for tag in ARMS:
        if tag not in ("N", "P", "P2"):
            pairs.append((tag, "P2"))
    for phase in PHASES:
        idx = masks[phase]
        block = {}
        for a, b in pairs:
            ba = out["bearoff"].get(a)
            bb = out["bearoff"].get(b)
            if ba is None or bb is None:
                continue
            la = [ba["perCase"][i] for i in idx]
            lb = [bb["perCase"][i] for i in idx]
            block["%s_vs_%s" % (a, b)] = _paired(la, lb)
        out["phasePaired"][phase] = block

    watch = _watch_cases(names)
    for tag, idx in watch.items():
        row = {"index": idx}
        for arm in ARMS:
            blk = out["bearoff"].get(arm)
            if blk is not None:
                row[arm] = blk["perCase"][idx]
        out["watch"][tag] = row

    for tag in ARMS:
        path = os.path.join(_arm_dir(tag), "er_%s_1000.json" % tag)
        out["er"][tag] = _er_block(path)

    for tag in ARMS:
        blk = out["bearoff"].get(tag)
        if blk:
            blk.pop("perCase", None)
        blk = out["plain"].get(tag)
        if blk:
            blk.pop("perCase", None)
        blk = out["er"].get(tag)
        if blk:
            blk.pop("perCase", None)

    with open(args.out, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(out, fh, indent=1, sort_keys=True)
        fh.write("\n")

    print("=== bearoff kapi (bar/contact/race/bearoff) ===")
    for tag in ARMS:
        b = out["bearoff"].get(tag)
        p = out["plain"].get(tag)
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

    print("=== izlenen vakalar (bearoff ornegi) ===")
    for tag, row in out["watch"].items():
        parts = ["%s %.4f" % (a, row[a]) for a in ARMS if a in row]
        print("  %-9s idx %-4d %s" % (tag, row["index"], "  ".join(parts)))

    print("=== self-play ER (n=1000) ===")
    for tag in ARMS:
        d = out["er"].get(tag)
        if d is None:
            print("  %-3s yok" % tag)
            continue
        print("  %-3s ER %.6f [%.6f, %.6f]  tam-eslesme %.3f" % (
            tag, d["mean"], d["ciLow"], d["ciHigh"], d["exactMatchRate"]))
        pm = d["phaseMeans"] or {}
        print("       bar %.6f  contact %.6f  race %.6f" % (
            pm.get("bar", 0.0), pm.get("contact", 0.0), pm.get("race", 0.0)))

    print("\nyazildi: %s" % args.out)


if __name__ == "__main__":
    main()