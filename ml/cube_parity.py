"""C#-Python kup agi paritesi - F8-13.

Neden gerekli. ``ml/cube_net.py`` kup agi Python'da yazildi; urun ise
``Backgammon.Inference.OnnxCubeEvaluator`` kullanir. Ikisinin **ayni vektoru**
ve **ayni karari** urettigini kanitlamak icin bu modul kucuk, sabit bir
korpusu iki tarafta degerlendirir.

Neden baglam basina 2 vaka. Kup karari mac baglamina (``matchLength``,
``cubeOwner``, ``turn``) duyarlidir; tek baglamdan ornek almak pariteyi
zayiflatir. Her baglamdan 2'ser vaka alinir.

Cikti ``ml/artifacts/cube/cube_parity.json``; C# tarafi
``Backgammon.Inference.Tests/CubeNetTests.cs`` bu dosyayi okur ve uc katmani
dogrular: vektorlestirici (<=1e-6), ag cikti (<=1e-5), karar kurali (boolean
birebir).

Kullanim::

    python ml/cube_parity.py
    python ml/cube_parity.py --corpus ml/artifacts/cube_corpus.json \
        --model ml/artifacts/cube/model.onnx --per-context 2
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import numpy as np

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import cube_net  # noqa: E402
import gnubg_er  # noqa: E402

#: Parite dosyasi surumu.
PARITY_VERSION = 1

#: Varsayilan korpus (400 vaka, tum mac baglamlari).
DEFAULT_CORPUS = "ml/artifacts/cube_corpus.json"

#: Varsayilan model (depoya islenmis kopya; ``ml/runs/`` gitignore'da).
DEFAULT_MODEL = "ml/artifacts/cube/model.onnx"

#: Varsayilan cikti.
DEFAULT_OUT = "ml/artifacts/cube/cube_parity.json"

#: Baglam basina vaka sayisi.
DEFAULT_PER_CONTEXT = 2


def _rel(path: Path) -> str:
    """Depo-goreli yol; depo disindaysa mutlak yolu oldugu gibi dondurur."""
    try:
        return path.relative_to(REPO_ROOT).as_posix()
    except ValueError:
        return path.as_posix()


def _context(case: dict[str, Any]) -> tuple[int, int, int]:
    """Kup kararini etkileyen mac baglami."""
    return (
        int(case.get("matchLength", 0) or 0),
        int(case.get("cubeOwner", 0) or 0),
        int(case.get("turn", 1) or 1),
    )


def select_cases(
    cases: list[dict[str, Any]], per_context: int
) -> list[dict[str, Any]]:
    """Her ``(matchLength, cubeOwner, turn)`` baglamindan ``per_context`` vaka secer.

    Secim **deterministiktir**: korpustaki siraya gore ilk ``per_context`` vaka.
    Boylece ayni korpus her zaman ayni fixture'i uretir.
    """
    if per_context < 1:
        raise ValueError("per_context >= 1 olmali: %r" % (per_context,))

    seen: dict[tuple[int, int, int], int] = {}
    picked: list[dict[str, Any]] = []
    for case in cases:
        key = _context(case)
        n = seen.get(key, 0)
        if n >= per_context:
            continue
        seen[key] = n + 1
        picked.append(case)
    return picked


def build_parity(
    corpus_path: Path, model_path: Path, per_context: int
) -> dict[str, Any]:
    """Parite fixture'ini uretir."""
    import onnxruntime as ort

    with corpus_path.open(encoding="utf-8") as f:
        corpus = json.load(f)
    cases = corpus["cases"] if isinstance(corpus, dict) else corpus
    picked = select_cases(cases, per_context)

    vectors = [cube_net._case_vector(case) for case in picked]
    sess = ort.InferenceSession(str(model_path), providers=["CPUExecutionProvider"])
    pred = sess.run(["cube_equity"], {"features": np.asarray(vectors, dtype=np.float32)})[0]

    rows: list[dict[str, Any]] = []
    for case, vector, equities in zip(picked, vectors, pred.tolist()):
        rows.append(
            {
                "name": case.get("name", ""),
                "board": [int(v) for v in case["board"]],
                "turn": int(case.get("turn", 1) or 1),
                "whiteOff": int(case.get("whiteOff", 0) or 0),
                "blackOff": int(case.get("blackOff", 0) or 0),
                "matchLength": int(case.get("matchLength", 0) or 0),
                "whiteScore": int(case.get("whiteScore", 0) or 0),
                "blackScore": int(case.get("blackScore", 0) or 0),
                "isCrawfordGame": bool(case.get("isCrawfordGame", False)),
                "cubeValue": int(case.get("cubeValue", 1) or 1),
                "cubeOwner": int(case.get("cubeOwner", 0) or 0),
                "vector": [float(v) for v in vector],
                "noDouble": float(equities[0]),
                "doubleTake": float(equities[1]),
            }
        )

    return {
        "version": PARITY_VERSION,
        "count": len(rows),
        "cubeNetVersion": cube_net.CUBE_NET_VERSION,
        "normalizedCube": cube_net.NORMALIZED_CUBE,
        "targetOrder": list(cube_net.NET_TARGET_ORDER),
        "source": "%s + %s" % (_rel(corpus_path), _rel(model_path)),
        "cases": rows,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="C#-Python kup agi paritesi (F8-13)")
    parser.add_argument("--corpus", default=DEFAULT_CORPUS)
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--out", default=DEFAULT_OUT)
    parser.add_argument("--per-context", type=int, default=DEFAULT_PER_CONTEXT)
    args = parser.parse_args(argv)

    corpus_path = (REPO_ROOT / args.corpus).resolve()
    model_path = (REPO_ROOT / args.model).resolve()
    out_path = (REPO_ROOT / args.out).resolve()

    if not corpus_path.is_file():
        print("korpus yok: %s" % corpus_path, file=sys.stderr)
        return 2
    if not model_path.is_file():
        print("model yok: %s" % model_path, file=sys.stderr)
        return 2

    parity = build_parity(corpus_path, model_path, args.per_context)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", encoding="utf-8", newline="\n") as f:
        json.dump(parity, f, ensure_ascii=False, indent=1, sort_keys=True)
        f.write("\n")

    contexts = {_context(c) for c in parity["cases"]}
    print(
        "yazildi %s | %d vaka | %d baglam | hedef %s"
        % (_rel(out_path), parity["count"], len(contexts),
           ",".join(parity["targetOrder"]))
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
