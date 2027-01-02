"""Kup agi icin **gercek oyun** pozisyonlarindan korpus uretir.

Neden: `ml/runs/cube/cube_corpus_ext.json` 1000 referans pozisyonundan
(`reference_corpus_v2.json`) turetilmis 2958 vakadir. Ag bu korpusta
ezberler; gercek oyun pozisyonlarinda ortalama mutlak hata 0.05 -> 0.43
cikiyor (olculdu). Bu betik kendi kendine oynanan para oyunlarindan
**oyun ici** pozisyon toplar, boylece ag dagilim ici ogrenir.

Kullanim::

    python ml/cube_corpus_games.py --games 400 --out ml/runs/cube/cube_corpus_games.json
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Sequence

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parent
for _p in (str(HERE), str(REPO_ROOT)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import numpy as np  # noqa: E402

import cube_er  # noqa: E402
import er_paths  # noqa: E402
import gnubg_er  # noqa: E402
import vs_gnubg  # noqa: E402
from tools import reference_gen as refgen  # noqa: E402

DEFAULT_MODEL = "ml/runs/kaggle/output/P18_gammon/P18_gammon/seed0/model.onnx"
DEFAULT_OUT = "ml/runs/cube/cube_corpus_games.json"
DEFAULT_MAX_PLIES = 200


def _self_play_positions(
    scorer: gnubg_er.OnnxScorer,
    *,
    games: int,
    seed: int,
    max_plies: int,
    stride: int,
) -> list[dict[str, Any]]:
    """Kendi kendine oynanan para oyunlarindan **pre-roll** pozisyonlar."""
    positions: list[dict[str, Any]] = []
    for game in range(games):
        rng = np.random.default_rng([int(seed), int(game)])
        dice_seq = vs_gnubg._dice_sequence(rng, max_plies)
        board = list(refgen.START_BOARD)
        white_off = black_off = 0
        turn = 1
        for ply in range(max_plies):
            if ply % stride == 0:
                positions.append(
                    {
                        "name": "g%d-p%d" % (game, ply),
                        "board": list(board),
                        "turn": int(turn),
                        "whiteOff": int(white_off),
                        "blackOff": int(black_off),
                        "phase": "contact",
                    }
                )
            case = vs_gnubg._case(board, turn, dice_seq[ply], white_off, black_off)
            if not case["afterStates"]:
                turn = -turn
                continue
            index = int(er_paths.choose_policy(scorer, case))
            chosen = case["afterStates"][index]
            board = list(chosen["board"])
            white_off = int(chosen["whiteOff"])
            black_off = int(chosen["blackOff"])
            if er_paths.terminal_equity(board, white_off, black_off, 1) is not None:
                break
            turn = -turn
    return positions


def build(
    *,
    model: Path,
    games: int,
    seed: int,
    max_plies: int,
    stride: int,
    owners: Sequence[int],
    out: Path,
) -> dict[str, Any]:
    scorer = gnubg_er.OnnxScorer(model)
    positions = _self_play_positions(
        scorer, games=games, seed=seed, max_plies=max_plies, stride=stride
    )
    cases = cube_er.build_cube_corpus(
        positions, contexts=[(0, 0, 0)], owners=tuple(owners)
    )
    payload = {
        "version": 1,
        "source": "selfplay",
        "model": str(model),
        "games": int(games),
        "seed": int(seed),
        "stride": int(stride),
        "positions": len(positions),
        "count": len(cases),
        "cases": [case.to_dict() for case in cases],
    }
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    return payload


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Gercek oyun pozisyonlarindan kup korpusu")
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--games", type=int, default=400)
    parser.add_argument("--seed", type=int, default=2026)
    parser.add_argument("--max-plies", type=int, default=DEFAULT_MAX_PLIES)
    parser.add_argument("--stride", type=int, default=1)
    parser.add_argument("--owners", nargs="*", type=int, default=[0, 1])
    parser.add_argument("--out", default=DEFAULT_OUT)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    payload = build(
        model=Path(args.model),
        games=int(args.games),
        seed=int(args.seed),
        max_plies=int(args.max_plies),
        stride=int(args.stride),
        owners=args.owners,
        out=Path(args.out),
    )
    print(
        "pozisyon %d -> vaka %d -> %s"
        % (payload["positions"], payload["count"], args.out)
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())