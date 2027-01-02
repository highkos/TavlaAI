"""Gercek oyun kup korpusunu etiketler ve **oyun bazli** egitim/dogrulama boler.

`cube_net.label_cases` her vaka icin yeni bir gnubg sureci baslatir (~0.34 s/vaka).
Burada isciler **parca** (chunk) alir ve her parca tek bir kalici `CubeSession`
kullanir (~0.03 s/vaka), yani ~10 kat hizli.

Bolme **oyun** bazlidir: ayni pozisyonun iki kup sahipligi (`o0`, `o1`) ayni
tarafta kalir; farkli oyunlarin pozisyonlari tamamen ayrilir.

Kullanim::

    python ml/cube_label_games.py --corpus ml/runs/cube/cube_corpus_games.json \
        --out-dir ml/runs/cube/games --workers 2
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

import cube_er  # noqa: E402
import cube_net  # noqa: E402
import gnubg_er  # noqa: E402

DEFAULT_CORPUS = "ml/runs/cube/cube_corpus_games.json"
DEFAULT_OUT_DIR = "ml/runs/cube/games"


def _game_of(name: str) -> int:
    head = name.split("|", 1)[0]
    if not head.startswith("g"):
        return -1
    return int(head[1:].split("-", 1)[0])


def _label_chunk(payload: tuple[list[dict[str, Any]], str, int]) -> list[Any]:
    cases, exe, plies = payload
    session = cube_er.CubeSession(Path(exe), plies=int(plies), timeout=300)
    rows: list[Any] = []
    for case in cases:
        try:
            analysis, _text = session.analyse(case)
        except cube_er.CubeErError:
            rows.append(None)
            continue
        cube_value = int(case.get("cubeValue", 1) or 1)
        rows.append(
            (
                cube_net._case_vector(case),
                [float(analysis[key]) for key in cube_net.TARGET_ORDER],
                str(case.get("name", "")),
                str(analysis["action"]),
                float(analysis["doubleTake"]) < float(cube_value),
            )
        )
    return rows


def _label(cases: list[dict[str, Any]], exe: Path, plies: int, workers: int) -> Any:
    workers = max(1, min(int(workers), len(cases)))
    size = (len(cases) + workers - 1) // workers
    chunks = [cases[i : i + size] for i in range(0, len(cases), size)]
    payloads = [(chunk, str(exe), int(plies)) for chunk in chunks]
    if workers == 1:
        results = [_label_chunk(payloads[0])]
    else:
        from concurrent.futures import ProcessPoolExecutor  # noqa: PLC0415

        with ProcessPoolExecutor(max_workers=workers) as pool:
            results = list(pool.map(_label_chunk, payloads))
    rows: list[Any] = []
    skipped: list[str] = []
    for chunk, chunk_rows in zip(chunks, results):
        for case, row in zip(chunk, chunk_rows):
            if row is None:
                skipped.append(str(case.get("name", "")))
            else:
                rows.append(row)
    return cube_net.CubeDataset(
        vectors=[row[0] for row in rows],
        targets=[row[1] for row in rows],
        names=[row[2] for row in rows],
        actions=[row[3] for row in rows],
        takes=[row[4] for row in rows],
        meta={
            "gnubgPlies": int(plies),
            "gnubg": str(exe),
            "workers": int(workers),
            "skipped": skipped,
        },
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Gercek oyun kup korpusu etiketleme")
    parser.add_argument("--corpus", default=DEFAULT_CORPUS)
    parser.add_argument("--out-dir", default=DEFAULT_OUT_DIR)
    parser.add_argument("--val-games", type=int, default=30)
    parser.add_argument("--plies", type=int, default=2)
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--gnubg", default=None)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    payload = json.loads(Path(args.corpus).read_text(encoding="utf-8"))
    cases: list[dict[str, Any]] = payload["cases"]
    games = sorted({_game_of(case["name"]) for case in cases})
    val_games = set(games[-int(args.val_games):]) if args.val_games > 0 else set()
    train_cases = [c for c in cases if _game_of(c["name"]) not in val_games]
    val_cases = [c for c in cases if _game_of(c["name"]) in val_games]
    print(
        "oyun %d (dogrulama %d) -> egitim %d vaka, dogrulama %d vaka"
        % (len(games), len(val_games), len(train_cases), len(val_cases)),
        file=sys.stderr,
        flush=True,
    )
    exe = Path(args.gnubg) if args.gnubg else gnubg_er.find_gnubg()
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    for label, subset in (("train", train_cases), ("val", val_cases)):
        if not subset:
            continue
        dataset = _label(subset, exe, int(args.plies), int(args.workers))
        path = cube_net.save_dataset(dataset, out_dir / ("labels_%s.json" % label))
        print(
            "%s: %s (%d vaka, atlanan %d)"
            % (label, path, len(dataset), len(dataset.meta.get("skipped") or [])),
            file=sys.stderr,
            flush=True,
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())