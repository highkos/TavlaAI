"""F8-19 -- bearoff teshis korpusu.

``reference_corpus_v2.json`` icinde **tek bir bearoff vakasi yok**
(``phaseCounts.bearoff == 0``): ``corpus2.PHASE_SHARES`` bearoff'u hic
orneklemiyor. F8-19'un ana hipotezi tam da bearoff kapsamasi oldugu icin
bu bosluk kapatilmali.

Bu modul ayri bir **teshis** kumesi uretir; ana 350 vakalik kumeye
dokunmaz, boylece F8-16/17/18 olcumleri karsilastirilabilir kalir.
Kume, yeni taban korpusun bearoff kaynagiyla **ayni** ornekleyiciyi
kullanir (``phase_corpus._sample_bearoff``), yani tek tarafli ve iki
tarafli bearoff karisimi olcumde de temsil edilir.

``ml/bearoff_ref.py`` ile karistirilmamalidir: o, Faz 5 tek tarafli
bearoff CDF tablosunun bagimsiz Python referansidir.
"""

from __future__ import annotations

import argparse
import json
import random
from pathlib import Path
from typing import Any, Sequence

import er_harness
import gnubg_er
import phase_corpus as PC

BEAROFF_DIAG_VERSION = 1
DEFAULT_COUNT = 80
DEFAULT_SEED = 19
DEFAULT_OUT = Path(__file__).resolve().parent / "artifacts" / "reference_bearoff_v1.json"
MIN_AFTERSTATES = 2


class BearoffDiagError(RuntimeError):
    """Bearoff teshis kumesi hatasi."""


def build_cases(
    count: int = DEFAULT_COUNT,
    *,
    seed: int = DEFAULT_SEED,
    two_sided_share: float = PC.DEFAULT_BEAROFF_TWO_SIDED_SHARE,
) -> list[dict[str, Any]]:
    """``count`` adet bearoff vakasi uretir (en az 2 afterstate sart)."""
    if count <= 0:
        raise BearoffDiagError("count pozitif olmali: %r" % (count,))
    rng = random.Random(seed)
    cases: list[dict[str, Any]] = []
    seen: set[tuple] = set()
    attempts = 0
    limit = count * 2000
    while len(cases) < count and attempts < limit:
        attempts += 1
        position = PC._sample_bearoff(rng, two_sided_share)
        if position is None:
            continue
        board = list(position["board"])
        key = tuple(board)
        if key in seen:
            continue
        case = er_harness._case_from_position(
            "bo-%04d" % (len(cases) + 1),
            (board, int(position["turn"]), list(position["dice"]),
             int(position["whiteOff"]), int(position["blackOff"])),
        )
        if case["phase"] != "bearoff":
            continue
        if len(case["afterStates"]) < MIN_AFTERSTATES:
            continue
        seen.add(key)
        cases.append(case)
    if len(cases) < count:
        raise BearoffDiagError(
            "%d/%d vaka uretilemedi (%d deneme)" % (len(cases), count, attempts)
        )
    return cases


def build_corpus(
    count: int = DEFAULT_COUNT,
    *,
    seed: int = DEFAULT_SEED,
    two_sided_share: float = PC.DEFAULT_BEAROFF_TWO_SIDED_SHARE,
) -> dict[str, Any]:
    """Teshis kumesini ``reference_corpus_v2`` ile ayni bicimde kurar."""
    cases = build_cases(count, seed=seed, two_sided_share=two_sided_share)
    names = [case["name"] for case in cases]
    return {
        "corpusVersion": BEAROFF_DIAG_VERSION,
        "generator": "ml/bearoff_diag.py",
        "seed": int(seed),
        "twoSidedShare": float(two_sided_share),
        "targetPositions": int(count),
        "phaseCounts": {"bearoff": len(cases)},
        "headlinePhases": ["bearoff"],
        "diagnosticPhases": [],
        "splits": {"test": names},
        "notes": [
            "F8-19 teshis kumesi: ana 350 vakalik kumede bearoff yok.",
            "Ornekleyici phase_corpus._sample_bearoff ile ayni.",
        ],
        "cases": cases,
    }


def read_corpus(path: Path) -> dict[str, Any]:
    path = Path(path)
    if not path.is_file():
        raise BearoffDiagError("korpus yok: %s" % (path,))
    with open(path, encoding="utf-8") as handle:
        corpus = json.load(handle)
    if not corpus.get("cases"):
        raise BearoffDiagError("korpus bos: %s" % (path,))
    return corpus


def write_corpus(path: Path, corpus: dict[str, Any]) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as handle:
        json.dump(corpus, handle, indent=1, sort_keys=True, ensure_ascii=False)
        handle.write("\n")


def measure_arms(
    corpus: dict[str, Any],
    arms: Sequence[tuple[str, Path]],
    *,
    gnubg: Path,
    plies: int = gnubg_er.DEFAULT_PLIES,
    timeout: int = gnubg_er.DEFAULT_TIMEOUT,
    progress: bool = True,
) -> dict[str, Any]:
    """Her kolu teshis kumesinde olcer; ``{arm: olcum}`` doner."""
    import race_recipe

    cases = list(corpus["cases"])
    out: dict[str, Any] = {}
    for label, model in arms:
        out[label] = race_recipe.measure_model(
            Path(model),
            cases,
            gnubg=Path(gnubg),
            plies=plies,
            timeout=timeout,
            progress=progress,
        )
    return out


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="F8-19 bearoff teshis kumesi")
    sub = parser.add_subparsers(dest="command", required=True)

    b = sub.add_parser("build", help="teshis kumesini uret")
    b.add_argument("--count", type=int, default=DEFAULT_COUNT)
    b.add_argument("--seed", type=int, default=DEFAULT_SEED)
    b.add_argument("--two-sided-share", type=float, default=PC.DEFAULT_BEAROFF_TWO_SIDED_SHARE)
    b.add_argument("--out", type=Path, default=DEFAULT_OUT)
    b.add_argument("--quiet", action="store_true")

    m = sub.add_parser("measure", help="kollari teshis kumesinde olc")
    m.add_argument("--corpus", type=Path, default=DEFAULT_OUT)
    m.add_argument("--arm", action="append", default=[], metavar="ETIKET=MODEL.onnx")
    m.add_argument("--plies", type=int, default=gnubg_er.DEFAULT_PLIES)
    m.add_argument("--timeout", type=int, default=gnubg_er.DEFAULT_TIMEOUT)
    m.add_argument("--gnubg", type=Path, default=None)
    m.add_argument("--out", type=Path, required=True)
    m.add_argument("--quiet", action="store_true")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "build":
        corpus = build_corpus(
            args.count, seed=args.seed, two_sided_share=args.two_sided_share
        )
        write_corpus(args.out, corpus)
        if not args.quiet:
            print(
                "bearoff teshis kumesi: %d vaka -> %s"
                % (len(corpus["cases"]), args.out)
            )
        return 0
    if args.command == "measure":
        corpus = read_corpus(args.corpus)
        arms: list[tuple[str, Path]] = []
        for spec in args.arm:
            if "=" not in spec:
                raise BearoffDiagError("--arm ETIKET=YOL biciminde olmali: %r" % (spec,))
            label, path = spec.split("=", 1)
            arms.append((label, Path(path)))
        if not arms:
            raise BearoffDiagError("en az bir --arm gerekli")
        gnubg = args.gnubg or gnubg_er.find_gnubg()
        result = measure_arms(
            corpus,
            arms,
            gnubg=gnubg,
            plies=args.plies,
            timeout=args.timeout,
            progress=not args.quiet,
        )
        result["corpus"] = str(args.corpus)
        result["plies"] = int(args.plies)
        args.out.parent.mkdir(parents=True, exist_ok=True)
        with open(args.out, "w", encoding="utf-8", newline="\n") as handle:
            json.dump(result, handle, indent=2, sort_keys=True, ensure_ascii=False)
            handle.write("\n")
        if not args.quiet:
            for label, measurement in result.items():
                if not isinstance(measurement, dict):
                    continue
                overall = measurement.get("overall") or {}
                print(
                    "%-12s n=%d ER=%.6f (SE %.6f)"
                    % (
                        label,
                        int(overall.get("count", 0)),
                        float(overall.get("er", 0.0)),
                        float(overall.get("se", 0.0)),
                    )
                )
        return 0
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
