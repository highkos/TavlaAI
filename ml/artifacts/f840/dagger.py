"""F8-40: DAgger -- ogrenicinin kendi ziyaret ettigi durumlari topla.

F8-39 bulgusu: degerlendirme korpusu gnubg 2-ply kendi kendine oyundan
geliyor (``sourceCounts.self = 0``). Modelimiz ~0-ply gucunde oynadigi
icin kendi oyununda ulastigi pozisyonlar korpustakilerden neredeyse
tamamen ayrilabiliyor (AUC 0,9904) ve orada hatasi 1,9-2,4 kat buyuk.
Kontrol olcumu bunun pozisyon zorlugu degil ortakdegisken kaymasi
oldugunu gosterdi (gnubg 0-ply bizim pozisyonlarimizda 0,002452,
kendi korpusunda 0,005568).

Bu betik DAgger toplama adimini yapar: N - N oyunlarindan karar
pozisyonlarini toplar, tekillestirir, degerlendirme korpusuna karsi
sizinti filtresinden gecirir ve faz dengeli bir pozisyon dosyasi yazar.
Etiketleme ``gnubg_distill.py label-policy --positions-file`` ile
yapilir; egitim korpusu ``merge-policy`` ile birlestirilir.
"""
from __future__ import annotations

import argparse
import json
import random
import sys
import time
from pathlib import Path

import corpus2
import er_harness
import gnubg_er

PHASE_TARGET = (("contact", 0.60), ("bar", 0.25), ("race", 0.15))


def _write(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2, sort_keys=True), encoding="utf-8")


def _leak_hashes(corpus_path: Path) -> set:
    if not corpus_path.is_file():
        return set()
    corpus = json.loads(corpus_path.read_text(encoding="utf-8"))
    out = set()
    for case in corpus.get("cases", []):
        out.add(
            corpus2.board_hash(
                case["board"], int(case["whiteOff"]), int(case["blackOff"])
            )
        )
    return out


def _quotas(total: int) -> dict:
    out = {}
    used = 0
    for index, (name, share) in enumerate(PHASE_TARGET):
        if index == len(PHASE_TARGET) - 1:
            out[name] = max(0, total - used)
        else:
            out[name] = int(round(total * share))
            used += out[name]
    return out


def cmd_gen(args) -> int:
    scorer = gnubg_er.OnnxScorer(Path(args.model))
    rng = random.Random(args.seed)
    leak = _leak_hashes(Path(args.corpus)) if args.corpus else set()
    if leak:
        print("sizinti filtresi: %d hash" % len(leak), file=sys.stderr)

    seen = set()
    by_phase = {}
    started = time.time()
    records = 0
    duplicates = 0
    leaked = 0

    for g in range(args.games):
        recs = corpus2._play_game(
            rng,
            game_id="dg-%05d" % g,
            source="self",
            chooser_factory=lambda turn: corpus2._model_chooser(scorer, turn),
            max_plies=corpus2.MAX_GAME_PLIES,
        )
        records += len(recs)
        for rec in recs:
            board = rec["board"]
            white_off = int(rec["whiteOff"])
            black_off = int(rec["blackOff"])
            h = corpus2.board_hash(board, white_off, black_off)
            if h in seen:
                duplicates += 1
                continue
            seen.add(h)
            if h in leak:
                leaked += 1
                continue
            phase = er_harness.classify_phase(board, int(rec["turn"]))
            if phase not in ("contact", "bar", "race"):
                continue
            by_phase.setdefault(phase, []).append(
                {
                    "board": list(board),
                    "turn": int(rec["turn"]),
                    "dice": [int(d) for d in rec["dice"]],
                    "whiteOff": white_off,
                    "blackOff": black_off,
                    "phase": phase,
                }
            )
        if (g + 1) % 50 == 0:
            print(
                "  oyun %d/%d kayit=%d tekil=%d (%.0f s)"
                % (g + 1, args.games, records, len(seen), time.time() - started),
                file=sys.stderr,
            )

    available = {k: len(v) for k, v in by_phase.items()}
    print("mevcut:", available, file=sys.stderr)

    quotas = _quotas(args.positions)
    picked = []
    shortfall = {}
    for phase, want in quotas.items():
        pool = by_phase.get(phase, [])
        rng.shuffle(pool)
        take = min(want, len(pool))
        if take < want:
            shortfall[phase] = want - take
        picked.extend(pool[:take])
    rng.shuffle(picked)

    payload = [
        [p["board"], p["turn"], p["dice"], p["whiteOff"], p["blackOff"]] for p in picked
    ]
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload), encoding="utf-8")

    counts = {}
    for p in picked:
        counts[p["phase"]] = counts.get(p["phase"], 0) + 1
    stats = {
        "games": args.games,
        "seed": args.seed,
        "model": str(args.model),
        "records": records,
        "unique": len(seen),
        "duplicates": duplicates,
        "leaked": leaked,
        "available": available,
        "quotas": quotas,
        "shortfall": shortfall,
        "written": len(picked),
        "phaseCounts": counts,
        "elapsedSeconds": round(time.time() - started, 1),
    }
    _write(Path(args.stats), stats)
    print(
        "yazildi=%d fazlar=%s eksik=%s -> %s"
        % (len(picked), counts, shortfall or "yok", out),
        file=sys.stderr,
    )
    return 0 if picked else 1


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="F8-40 DAgger pozisyon toplama")
    sub = p.add_subparsers(dest="cmd", required=True)

    g = sub.add_parser("gen", help="N - N oyunlarindan pozisyon topla")
    g.add_argument("--model", required=True)
    g.add_argument("--games", type=int, default=1000)
    g.add_argument("--seed", type=int, default=20261211)
    g.add_argument("--positions", type=int, default=20000)
    g.add_argument("--corpus", default="ml/artifacts/reference_corpus_v3.json")
    g.add_argument("--out", required=True)
    g.add_argument("--stats", required=True)
    g.set_defaults(func=cmd_gen)
    return p


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())