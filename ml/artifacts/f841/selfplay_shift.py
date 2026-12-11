"""F8-39 -- dagilim kaymasi teshisi.

Soru: degerlendirme korpusu gnubg 2-ply kendi kendine oyunundan geliyor
(``sourceCounts`` icinde ``self`` = 0). Modelimiz ise ~0-ply seviyesinde
oynuyor. Kendi oyununda ulastigi pozisyonlar egitim dagiliminin disinda
kaliyor mu?

Uc alt komut:

``gen``    sampiyonun kendi kendine oynadigi oyunlardan karar pozisyonlari
           uretir (gnubg gerekmez, yalnizca ONNX).
``shift``  gnubg korpusu ile self-play pozisyonlarini ayirt eden dogrusal
           siniflandirici egitir; AUC ve Cohen d raporlar (gnubg gerekmez).
``er``     self-play orneginde gnubg 2-ply hakemle ER olcer.

Kullanim:
  python ml/runs/f839/selfplay_shift.py gen   --model M.onnx --games 60 --out sp.json
  python ml/runs/f839/selfplay_shift.py shift --selfplay sp.json --out shift.json
  python ml/runs/f839/selfplay_shift.py er    --model M.onnx --selfplay sp.json --limit 250 --out er.json
"""

from __future__ import annotations

import argparse
import io
import json
import random
import sys
from pathlib import Path

import numpy as np

ML_DIR = Path(__file__).resolve().parents[2]
if str(ML_DIR) not in sys.path:
    sys.path.insert(0, str(ML_DIR))

import corpus2  # noqa: E402
import gnubg_er  # noqa: E402

DEFAULT_GNUBG = Path(r"F:\Program Files (x86)\gnubg\gnubg-cli.exe")
DEFAULT_CORPUS = ML_DIR / "artifacts" / "reference_corpus_v3.json"
PHASE_TARGET = {"contact": 0.60, "bar": 0.25, "race": 0.15}


def _load_corpus(path: Path) -> dict:
    return json.load(io.open(path, encoding="utf-8"))


def _write(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    io.open(path, "w", encoding="utf-8", newline="\n").write(
        json.dumps(obj, indent=1, ensure_ascii=True) + "\n"
    )


# ----------------------------------------------------------------------
# gen
# ----------------------------------------------------------------------


def cmd_gen(args) -> int:
    scorer = gnubg_er.OnnxScorer(Path(args.model))
    rng = random.Random(args.seed)
    records = []
    for g in range(args.games):
        game_id = "sp-%04d" % g
        recs = corpus2._play_game(
            rng,
            game_id=game_id,
            source="self",
            chooser_factory=lambda turn: corpus2._model_chooser(scorer, turn),
            max_plies=corpus2.MAX_GAME_PLIES,
        )
        records.extend(recs)
        if (g + 1) % 10 == 0:
            print("  oyun %d/%d, kayit %d" % (g + 1, args.games, len(records)),
                  file=sys.stderr)

    cases = []
    for i, rec in enumerate(records):
        case = corpus2._case_from_record(rec, "sp-%05d" % i)
        if case is not None:
            cases.append(case)
    cases, dropped = corpus2._dedupe(cases)
    print("kayit %d -> vaka %d (tekrar %d)" % (len(records), len(cases), dropped),
          file=sys.stderr)

    counts = {}
    for c in cases:
        counts[c["phase"]] = counts.get(c["phase"], 0) + 1
    print("fazlar:", counts, file=sys.stderr)

    _write(Path(args.out), {"cases": cases, "phaseCounts": counts,
                            "games": args.games, "seed": args.seed,
                            "model": str(args.model)})
    return 0


# ----------------------------------------------------------------------
# shift
# ----------------------------------------------------------------------


def _case_vector(case: dict) -> np.ndarray:
    """Vaka icin 221 boyutlu betimleyici: afterstate vektorlerinin ortalamasi."""
    turn = int(case["turn"])
    vecs = [
        gnubg_er.vectorize(a["board"], a["whiteOff"], a["blackOff"], perspective=turn)
        for a in case["afterStates"]
    ]
    return np.asarray(vecs, dtype=np.float64).mean(axis=0)


def _auc(scores: np.ndarray, labels: np.ndarray) -> float:
    """Mann-Whitney AUC (etiket 1 = pozitif sinif)."""
    order = np.argsort(scores, kind="mergesort")
    ranks = np.empty(len(scores), dtype=np.float64)
    ranks[order] = np.arange(1, len(scores) + 1, dtype=np.float64)
    # esit skorlara ortalama sira
    sorted_scores = scores[order]
    i = 0
    while i < len(sorted_scores):
        j = i
        while j + 1 < len(sorted_scores) and sorted_scores[j + 1] == sorted_scores[i]:
            j += 1
        if j > i:
            ranks[order[i:j + 1]] = (i + j + 2) / 2.0
        i = j + 1
    pos = labels == 1
    n_pos = int(pos.sum())
    n_neg = int((~pos).sum())
    if n_pos == 0 or n_neg == 0:
        return float("nan")
    return float((ranks[pos].sum() - n_pos * (n_pos + 1) / 2.0) / (n_pos * n_neg))


def _logistic(x: np.ndarray, y: np.ndarray, *, l2: float = 1e-2,
              iters: int = 3000, lr: float = 0.5) -> np.ndarray:
    """Basit L2 lojistik regresyon (tam parti gradyan)."""
    n, d = x.shape
    w = np.zeros(d)
    b = 0.0
    for _ in range(iters):
        z = x @ w + b
        p = 1.0 / (1.0 + np.exp(-np.clip(z, -30, 30)))
        g = p - y
        gw = x.T @ g / n + l2 * w
        gb = g.mean()
        w -= lr * gw
        b -= lr * gb
    return np.concatenate([w, [b]])


def _predict(params: np.ndarray, x: np.ndarray) -> np.ndarray:
    z = x @ params[:-1] + params[-1]
    return 1.0 / (1.0 + np.exp(-np.clip(z, -30, 30)))


def cmd_shift(args) -> int:
    corpus = _load_corpus(Path(args.corpus))
    ref_cases = corpus2.select_cases(corpus, "all")
    sp = _load_corpus(Path(args.selfplay))["cases"]

    x_ref = np.stack([_case_vector(c) for c in ref_cases])
    x_sp = np.stack([_case_vector(c) for c in sp])
    x = np.concatenate([x_ref, x_sp])
    y = np.concatenate([np.zeros(len(x_ref)), np.ones(len(x_sp))])

    mu = x.mean(axis=0)
    sd = x.std(axis=0)
    sd[sd < 1e-9] = 1.0
    xs = (x - mu) / sd

    # 5 katli capraz dogrulama AUC
    rng = np.random.default_rng(args.seed)
    idx = rng.permutation(len(xs))
    folds = np.array_split(idx, 5)
    aucs = []
    for k in range(5):
        test = folds[k]
        train = np.concatenate([folds[j] for j in range(5) if j != k])
        params = _logistic(xs[train], y[train], l2=args.l2, iters=args.iters)
        aucs.append(_auc(_predict(params, xs[test]), y[test]))
    auc_mean = float(np.mean(aucs))
    auc_sd = float(np.std(aucs))

    # tam veri uzerinde Cohen d (en ayirt edici 10 ozellik)
    d_eff = (x_sp.mean(axis=0) - x_ref.mean(axis=0)) / sd
    top = np.argsort(-np.abs(d_eff))[:10]

    # faz kontrolu: her fazin kendi icinde AUC (karisim farkini dislar)
    per_phase = {}
    ref_phase = [c["phase"] for c in ref_cases]
    sp_phase = [c["phase"] for c in sp]
    for phase in ("contact", "bar", "race"):
        ri = [i for i, p in enumerate(ref_phase) if p == phase]
        si = [i for i, p in enumerate(sp_phase) if p == phase]
        if len(ri) < 20 or len(si) < 20:
            per_phase[phase] = {"reference": len(ri), "selfPlay": len(si),
                                "auc": None}
            continue
        xp = np.concatenate([x_ref[ri], x_sp[si]])
        yp = np.concatenate([np.zeros(len(ri)), np.ones(len(si))])
        mup = xp.mean(axis=0)
        sdp = xp.std(axis=0)
        sdp[sdp < 1e-9] = 1.0
        xps = (xp - mup) / sdp
        idxp = np.random.default_rng(args.seed).permutation(len(xps))
        foldsp = np.array_split(idxp, 5)
        aucsp = []
        for k in range(5):
            te = foldsp[k]
            tr = np.concatenate([foldsp[j] for j in range(5) if j != k])
            prm = _logistic(xps[tr], yp[tr], l2=args.l2, iters=args.iters)
            aucsp.append(_auc(_predict(prm, xps[te]), yp[te]))
        per_phase[phase] = {
            "reference": len(ri), "selfPlay": len(si),
            "auc": round(float(np.mean(aucsp)), 4),
            "aucSd": round(float(np.std(aucsp)), 4),
        }

    out = {
        "referenceCount": int(len(x_ref)),
        "selfPlayCount": int(len(x_sp)),
        "perPhaseAuc": per_phase,
        "aucFolds": [round(a, 4) for a in aucs],
        "aucMean": round(auc_mean, 4),
        "aucSd": round(auc_sd, 4),
        "l2": args.l2,
        "iters": args.iters,
        "topFeatures": [
            {"index": int(i), "cohensD": round(float(d_eff[i]), 4),
             "refMean": round(float(x_ref[:, i].mean()), 4),
             "selfMean": round(float(x_sp[:, i].mean()), 4)}
            for i in top
        ],
        "phaseCountsReference": corpus["phaseCounts"],
        "phaseCountsSelfPlay": _phase_counts(sp),
    }
    _write(Path(args.out), out)

    print("AUC %.4f +- %.4f (5 kat)" % (auc_mean, auc_sd))
    print("faz kontrolu (karisim farki dislandi):")
    for phase, row in per_phase.items():
        if row["auc"] is None:
            print("  %-8s n=%d/%d  AUC olculemez" % (phase, row["reference"], row["selfPlay"]))
        else:
            print("  %-8s n=%d/%d  AUC %.4f +- %.4f" % (
                phase, row["reference"], row["selfPlay"], row["auc"], row["aucSd"]))
    print("en ayirt edici ozellikler (index, Cohen d):")
    for row in out["topFeatures"]:
        print("  %3d  d=%+.3f  ref=%+.3f  self=%+.3f" % (
            row["index"], row["cohensD"], row["refMean"], row["selfMean"]))
    return 0


def _phase_counts(cases) -> dict:
    counts = {}
    for c in cases:
        counts[c["phase"]] = counts.get(c["phase"], 0) + 1
    return counts


# ----------------------------------------------------------------------
# er
# ----------------------------------------------------------------------


def _balanced_sample(cases, limit: int, seed: int, bearoff_share: float = 0.0):
    """Faz oranlarini degerlendirme korpusuna yaklastirarak ornek secer.

    ``bearoff_share`` > 0 ise orneklemin o payi bearoff'tan alinir; kalan
    contact/bar/race uzerinde PHASE_TARGET oranlariyla bolunur. Bearoff
    korpusta hic yok (F8-39) ama modelin oyununun ~%14'u; kapi 2'yi
    bearoff dahil raporlamak icin gereklidir.
    """
    rng = random.Random(seed)
    by_phase = {}
    for c in cases:
        by_phase.setdefault(c["phase"], []).append(c)
    picked = []
    bearoff_want = int(round(limit * bearoff_share)) if bearoff_share > 0 else 0
    main_limit = limit - bearoff_want
    for phase, share in PHASE_TARGET.items():
        pool = by_phase.get(phase, [])
        want = int(round(main_limit * share))
        if len(pool) <= want:
            picked.extend(pool)
        else:
            picked.extend(rng.sample(pool, want))
    if bearoff_want:
        pool = by_phase.get("bearoff", [])
        if len(pool) <= bearoff_want:
            picked.extend(pool)
        else:
            picked.extend(rng.sample(pool, bearoff_want))
    rng.shuffle(picked)
    return picked


def cmd_er(args) -> int:
    sp = _load_corpus(Path(args.selfplay))["cases"]
    sample = _balanced_sample(sp, args.limit, args.seed, args.bearoff_share)
    print("ornek %d vaka, fazlar %s" % (len(sample), _phase_counts(sample)),
          file=sys.stderr)

    results, skipped = gnubg_er.measure(
        Path(args.model),
        sample,
        gnubg=Path(args.gnubg),
        plies=args.plies,
        timeout=args.timeout,
        progress=True,
        criterion=args.criterion,
        persistent=True,
        hint=False,
    )
    summary = gnubg_er.summarize(results)
    phase_of = {c["name"]: c["phase"] for c in sample}
    per_case = [
        {"name": r.name, "phase": phase_of.get(r.name, "?"),
         "loss": round(r.equity_loss, 6),
         "modelIndex": r.model_afterstate_index,
         "bestIndex": r.gnubg_best_index,
         "exact": bool(r.exact_match)}
        for r in results
    ]
    out = {
        "caseCount": len(results),
        "skipped": skipped,
        "plies": args.plies,
        "criterion": args.criterion,
        "summary": summary,
        "perCase": per_case,
        "phaseCounts": _phase_counts(sample),
        "bearoffShare": args.bearoff_share,
        "model": str(args.model),
        "selfplay": str(args.selfplay),
    }
    _write(Path(args.out), out)
    print(json.dumps(summary, indent=1))
    return 0


# ----------------------------------------------------------------------
# CLI
# ----------------------------------------------------------------------


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="F8-39 dagilim kaymasi teshisi")
    sub = p.add_subparsers(dest="cmd", required=True)

    g = sub.add_parser("gen")
    g.add_argument("--model", required=True)
    g.add_argument("--games", type=int, default=60)
    g.add_argument("--seed", type=int, default=20261210)
    g.add_argument("--out", required=True)
    g.set_defaults(func=cmd_gen)

    s = sub.add_parser("shift")
    s.add_argument("--selfplay", required=True)
    s.add_argument("--corpus", default=str(DEFAULT_CORPUS))
    s.add_argument("--l2", type=float, default=1e-2)
    s.add_argument("--iters", type=int, default=3000)
    s.add_argument("--seed", type=int, default=20261210)
    s.add_argument("--out", required=True)
    s.set_defaults(func=cmd_shift)

    e = sub.add_parser("er")
    e.add_argument("--model", required=True)
    e.add_argument("--selfplay", required=True)
    e.add_argument("--limit", type=int, default=250)
    e.add_argument("--plies", type=int, default=2)
    e.add_argument("--criterion", default="policy")
    e.add_argument("--gnubg", default=str(DEFAULT_GNUBG))
    e.add_argument("--timeout", type=int, default=300)
    e.add_argument("--seed", type=int, default=20261210)
    e.add_argument("--bearoff-share", type=float, default=0.0)
    e.add_argument("--out", required=True)
    e.set_defaults(func=cmd_er)
    return p


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())