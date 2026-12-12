"""F8-49: 3-ply korpusu icin **ayni** pozisyonlari yeniden kur.

Neden gerekli: ``all_dagger3c.npz`` yalnizca 221 boyutlu ozellik vektorlerini
saklar, tahta (board) saklamaz. 3-ply ile yeniden etiketlemek icin tahtalar
sart. Neyse ki korpusun tamami deterministik olarak yeniden uretilebilir:

* ``capacity100k_rd``: 24 dilim, dilim k icin ``generate_positions(4168,
  seed=2000+k, max_plies=40)`` (F8-49.1'de 5/5 vektor eslesmesiyle dogrulandi).
* ``f819/positions.json``: faz dengeli ek pozisyonlar (hazir liste).
* ``f840/dagger_positions.json``, ``f841/dagger2_positions.json``: DAgger.
* ``f843/gammon_race_positions_fixed.json`` + ``gammon_race_near.json``.

Uretilen liste korpustan **buyuktur** (f820 faz dengelemesi ~13K pozisyonu
atmis). Tek degiskenli A/B icin tam korpus alt kumesi secilir: her pozisyonun
afterstate vektorleri parmak izine cevrilir ve korpusun ``best`` vektor parmak
izleriyle karsilastirilir. Eslesen pozisyon korpustadir ve ``best`` indeksi de
bedavaya gelir.

Cikti: ``positions_3ply.json`` (``[[board, turn, dice, wo, bo], ...]``) ve
``build_positions.json`` (sayimlar, kapsama, sureler).
"""

from __future__ import annotations

import argparse
import io
import json
import math
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "ml"))

import gnubg_distill as gd  # noqa: E402
import gnubg_er  # noqa: E402
import phase_corpus  # noqa: E402
import tools.reference_gen as refgen  # noqa: E402

def _primes(n: int) -> np.ndarray:
    """Ilk ``n`` asal sayi (parmak izi agirliklari)."""
    out: list[int] = []
    cand = 2
    while len(out) < n:
        if all(cand % p for p in out if p * p <= cand):
            out.append(cand)
        cand += 1
    return np.array(out, dtype=np.uint64)


PRIMES = _primes(221)


def fingerprint(vectors: np.ndarray) -> np.ndarray:
    """221 boyutlu vektoru 64 bit parmak izine cevirir (F8-48.5 ile ayni)."""
    q = np.rint(np.asarray(vectors, dtype=np.float64) * 1e6).astype(np.int64)
    u = q.astype(np.uint64)
    return (u * PRIMES[: u.shape[1]]).sum(axis=1, dtype=np.uint64)


def corpus_best_fingerprints(npz: Path) -> tuple[set[int], dict]:
    d = np.load(npz, allow_pickle=True)
    x = d["x"]
    off = d["offsets"]
    best = d["best"]
    n = len(best)
    fps: set[int] = set()
    for i in range(n):
        row = x[off[i] + int(best[i])]
        fps.add(int(fingerprint(row[None, :])[0]))
    return fps, {"positions": n, "candidates": int(x.shape[0])}


def capacity_positions(shards: int, total: int, seed: int, max_plies: int):
    per = int(math.ceil(total / shards))
    out = []
    for k in range(shards):
        out.extend(gd.generate_positions(per, seed=seed + k, max_plies=max_plies))
    return out


def read_json_positions(path: Path):
    return phase_corpus.read_positions_file(path)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--corpus", type=Path, default=ROOT / "ml/runs/f843/all_dagger3c.npz")
    ap.add_argument("--out", type=Path, default=ROOT / "ml/runs/f849/positions_3ply.json")
    ap.add_argument("--json", type=Path, default=ROOT / "ml/runs/f849/build_positions.json")
    args = ap.parse_args()

    t0 = time.time()
    print("korpus parmak izleri cikariliyor...", flush=True)
    corpus_fps, corpus_stats = corpus_best_fingerprints(args.corpus)
    print("  korpus:", corpus_stats, "benzersiz best fp:", len(corpus_fps), flush=True)

    sources: list[tuple[str, list]] = []
    print("capacity100k_rd pozisyonlari uretiliyor...", flush=True)
    sources.append(
        ("capacity100k_rd", capacity_positions(24, 100020, 2000, 40))
    )
    for name, rel in (
        ("f819", "ml/runs/f819/positions.json"),
        ("f840_dagger", "ml/runs/f840/dagger_positions.json"),
        ("f841_dagger2", "ml/runs/f841/dagger2_positions.json"),
        ("f843_race_fixed", "ml/runs/f843/gammon_race_positions_fixed.json"),
        ("f843_race_near", "ml/runs/f843/gammon_race_near.json"),
    ):
        p = ROOT / rel
        if p.exists():
            items = read_json_positions(p)
            sources.append((name, items))
            print("  %s: %d" % (name, len(items)), flush=True)
        else:
            print("  %s: YOK (%s)" % (name, p), flush=True)

    kept: list[list] = []
    per_source: dict[str, dict[str, int]] = {}
    seen: set[int] = set()
    for name, items in sources:
        hit = 0
        miss = 0
        dup = 0
        for board, turn, dice, wo, bo in items:
            case = gd.afterstate_case(board, turn, dice, wo, bo)
            if case is None:
                miss += 1
                continue
            vecs = np.array(
                [
                    gnubg_er.vectorize(
                        a["board"], a["whiteOff"], a["blackOff"], perspective=int(turn)
                    )
                    for a in case["afterStates"]
                ],
                dtype=np.float32,
            )
            fps = fingerprint(vecs)
            found = None
            for j, fp in enumerate(fps):
                if int(fp) in corpus_fps:
                    found = j
                    break
            if found is None:
                miss += 1
                continue
            key = int(fps[found])
            if key in seen:
                dup += 1
                continue
            seen.add(key)
            kept.append([list(board), int(turn), [int(d) for d in dice], int(wo), int(bo)])
            hit += 1
        per_source[name] = {"input": len(items), "kept": hit, "miss": miss, "dup": dup}
        print("  %s -> kept %d, miss %d, dup %d" % (name, hit, miss, dup), flush=True)

    report = {
        "corpus": str(args.corpus),
        "corpusStats": corpus_stats,
        "corpusBestFingerprints": len(corpus_fps),
        "kept": len(kept),
        "coverage": len(kept) / max(1, corpus_stats["positions"]),
        "perSource": per_source,
        "seconds": round(time.time() - t0, 1),
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with io.open(args.out, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(kept, fh)
    with io.open(args.json, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(report, fh, indent=2, sort_keys=True)
        fh.write("\n")
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
