"""F8-39 kontrolu -- self-play pozisyonlari sadece *zor* mu?

Self-play pozisyonlarinda bizim ER'miz gnubg korpusunun 2-3 kati cikti.
Bu iki seyden biri olabilir:

(a) pozisyonlar gercekten daha zor (herkes icin),
(b) pozisyonlar bizim modelimizin egitim dagiliminin disinda.

Ayirt etmek icin ayni ornekte **gnubg 0-ply**'nin ER'si olculur. gnubg
0-ply gnubg korpusunda 0,0069; eger self-play'de de ~0,007 civarinda
kalirsa pozisyonlar zor degil, sorun bizim modelimizde (b). Eger o da
2-3 katina cikarsa pozisyonlar zor (a).

Kullanim:
  python ml/runs/f839/gnubg_control.py --selfplay sp.json --model M.onnx --limit 250 --out ctl.json
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ML_DIR = Path(__file__).resolve().parents[2]
if str(ML_DIR) not in sys.path:
    sys.path.insert(0, str(ML_DIR))

import gnubg_er  # noqa: E402
import value_diag  # noqa: E402
from selfplay_shift import _balanced_sample, _phase_counts, _write  # noqa: E402

DEFAULT_GNUBG = Path(r"F:\Program Files (x86)\gnubg\gnubg-cli.exe")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--selfplay", required=True)
    ap.add_argument("--model", required=True)
    ap.add_argument("--limit", type=int, default=250)
    ap.add_argument("--seed", type=int, default=20261210)
    ap.add_argument("--bearoff-share", type=float, default=0.0)
    ap.add_argument("--gnubg", default=str(DEFAULT_GNUBG))
    ap.add_argument("--timeout", type=int, default=300)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    sp = json.load(open(args.selfplay, encoding="utf-8"))["cases"]
    sample = _balanced_sample(sp, args.limit, args.seed, args.bearoff_share)
    print("ornek %d, fazlar %s" % (len(sample), _phase_counts(sample)), file=sys.stderr)

    scorer = gnubg_er.OnnxScorer(Path(args.model))
    exe = gnubg_er.find_gnubg(args.gnubg)
    if exe is None:
        raise SystemExit("gnubg bulunamadi")

    losses = {"gnubg0": [], "gnubg2": [], "policy": []}
    phases = []
    with gnubg_er.GnubgSession(exe, plies=2, timeout=args.timeout,
                               persistent=True) as s2, \
         gnubg_er.GnubgSession(exe, plies=0, timeout=args.timeout,
                               persistent=True) as s0:
        for i, case in enumerate(sample, start=1):
            turn = int(case["turn"])
            boards = [a["board"] for a in case["afterStates"]]
            t2 = s2.eval_afterstates(boards, -turn)
            t0 = s0.eval_afterstates(boards, -turn)
            eq = [-gnubg_er._equity_at(t, 2) for t in t2]
            v0 = [-gnubg_er._equity_at(t, 0) for t in t0]
            bi = value_diag.argmax(eq)
            i0 = value_diag.argmax(v0)
            vecs = [
                gnubg_er.vectorize(a["board"], a["whiteOff"], a["blackOff"],
                                   perspective=turn)
                for a in case["afterStates"]
            ]
            ip = value_diag.argmax(scorer.logits(vecs))
            losses["gnubg2"].append(eq[bi] - eq[bi])
            losses["gnubg0"].append(eq[bi] - eq[i0])
            losses["policy"].append(eq[bi] - eq[ip])
            phases.append(case["phase"])
            if i % 25 == 0:
                print("[%d/%d]" % (i, len(sample)), file=sys.stderr)

    out = {"caseCount": len(sample), "phaseCounts": _phase_counts(sample),
           "bearoffShare": args.bearoff_share, "paths": {}, "perCase": {}}
    for name, v in losses.items():
        summary = gnubg_er.summarize([
            gnubg_er.PositionResult(
                name="x", turn=0, dice=[], afterstate_count=0,
                gnubg_best_index=0, gnubg_best_equity=0.0,
                gnubg_hint_move="", gnubg_hint_equity=0.0,
                model_afterstate_index=0, model_equity=0.0,
                equity_loss=x, model_value=0.0, exact_match=(x == 0.0),
            ) for x in v
        ])
        by = {}
        for ph, x in zip(phases, v):
            by.setdefault(ph, []).append(x)
        summary["phaseMeans"] = {k: round(sum(y) / len(y), 6) for k, y in by.items()}
        summary["phaseCounts"] = {k: len(y) for k, y in by.items()}
        out["paths"][name] = summary
        out["perCase"][name] = [round(x, 6) for x in v]
        print("%-8s ER=%.6f  bar=%.6f contact=%.6f race=%.6f" % (
            name, summary["mean"], summary["phaseMeans"].get("bar", 0.0),
            summary["phaseMeans"].get("contact", 0.0),
            summary["phaseMeans"].get("race", 0.0)))

    for name in ("gnubg0", "policy"):
        d = value_diag.paired_difference(losses[name], losses["gnubg0"], samples=20000)
        out.setdefault("paired", {})["%s_vs_gnubg0" % name] = d
        print("%-8s vs gnubg0 %+.6f [%+.6f, %+.6f] %s" % (
            name, d["mean"], d["ciLow"], d["ciHigh"], d["better"]))

    _write(Path(args.out), out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())