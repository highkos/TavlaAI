"""F8-23 Kol A -- 3T etiketlemesi icin pozisyon listesi uretir.

`gnubg_distill label-policy --positions-file` hazir bir liste bekler:
`[[board, turn, dice, whiteOff, blackOff], ...]`. Bu modul listeyi
**deterministik** olarak uretir ve ayni tohumla ikinci kez uretip
karsilastirarak kendini dogrular.

Neden yeni bir liste: mevcut korpuslar (`capacity100k_rd`,
`f819/policy_new`) yalnizca **aday vektorlerini** saklar, pozisyonun
kendisini saklamaz. Aday vektorunden tahtayi geri kurmak kirilgan
olurdu; ayni dagilimdan yeni bir liste uretmek hem basit hem de
kontrol/tedavi kollarini **ayni korpusa** oturtur (tek degisken:
deger hedefi).
"""

from __future__ import annotations

import argparse
import io
import json
from pathlib import Path
from typing import Any, Sequence

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parent

DEFAULT_COUNT = 100_000
DEFAULT_SEED = 20261201
DEFAULT_MAX_PLIES = 40


class PositionsError(RuntimeError):
    """Pozisyon listesi uretilemedi ya da kendini dogrulayamadi."""


def generate(
    count: int = DEFAULT_COUNT,
    *,
    seed: int = DEFAULT_SEED,
    max_plies: int = DEFAULT_MAX_PLIES,
) -> list[list[Any]]:
    """`gnubg_distill.generate_positions` sarmalayicisi (JSON'a hazir liste)."""
    import gnubg_distill  # noqa: PLC0415

    if count <= 0:
        raise PositionsError("count > 0 olmali")
    raw = gnubg_distill.generate_positions(
        int(count), seed=int(seed), max_plies=int(max_plies)
    )
    return [
        [
            [int(v) for v in board],
            int(turn),
            [int(d) for d in dice],
            int(white_off),
            int(black_off),
        ]
        for board, turn, dice, white_off, black_off in raw
    ]


def self_check(
    count: int = DEFAULT_COUNT,
    *,
    seed: int = DEFAULT_SEED,
    max_plies: int = DEFAULT_MAX_PLIES,
) -> dict[str, Any]:
    """Ayni tohumla iki kez uretir; listeler birebir ayni olmali."""
    first = generate(count, seed=seed, max_plies=max_plies)
    second = generate(count, seed=seed, max_plies=max_plies)
    if first != second:
        raise PositionsError("uretim deterministik degil")
    if len(first) != int(count):
        raise PositionsError("istenen %d, uretilen %d" % (count, len(first)))
    return {"count": len(first), "seed": int(seed), "maxPlies": int(max_plies), "deterministic": True}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="F8-23 Kol A pozisyon listesi")
    parser.add_argument("--out", required=True, help="cikti positions.json")
    parser.add_argument("--count", type=int, default=DEFAULT_COUNT)
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    parser.add_argument("--max-plies", type=int, default=DEFAULT_MAX_PLIES)
    parser.add_argument("--no-check", action="store_true", help="kendini dogrulamayi atla")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    report: dict[str, Any] = {}
    if not args.no_check:
        report["selfCheck"] = self_check(
            args.count, seed=args.seed, max_plies=args.max_plies
        )
    positions = generate(args.count, seed=args.seed, max_plies=args.max_plies)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    io.open(out, "w", encoding="utf-8", newline="\n").write(
        json.dumps(positions, separators=(",", ":"))
    )
    report["count"] = len(positions)
    report["out"] = str(out)
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
