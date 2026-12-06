"""F8-23 Kol A: 3T etiketlerinin ``best-only`` degismezini dogrular.

``--rollout-3t-best-only`` yalnizca **en iyi adayin** 3T degerini hesaplar.
Bu, ``cand_3t`` sutununda pozisyon basina **tam olarak bir** sonlu deger
birakmali ve o deger ``best`` indeksinde olmalidir. Aksi halde
``_value_targets`` sessizce ``nan`` okur ve egitim gnubg hedefine duser --
yani "3T ile egittim" sanilan bir kosu aslinda hic 3T gormemis olur.

Bu modul o sessiz hatayi yakalar.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import numpy as np

import gnubg_distill


class VerifyError(RuntimeError):
    """Dogrulama yapilamadi (veri eksik ya da bozuk)."""


def best_out_of_range(best: np.ndarray, counts: np.ndarray) -> np.ndarray:
    """``best`` indeksi kendi pozisyon blogunun disina tasan pozisyonlar."""
    return (best < 0) | (best >= counts)


def verify(dataset: "gnubg_distill.PolicyDataset") -> dict[str, Any]:
    """``best-only`` 3T degismezlerini olcer.

    Donen sozlukteki ``ok`` yalnizca butun degismezler tutunca ``True`` olur.
    """
    if len(dataset) == 0:
        raise VerifyError("veri kumesi bos")
    if not dataset.has_cand_3t():
        raise VerifyError("veri kumesinde cand_3t sutunu yok")

    offsets = np.asarray(dataset.offsets, dtype=np.int64)
    best = np.asarray(dataset.best, dtype=np.int64)
    cand = np.asarray(dataset.cand_3t, dtype=np.float64)
    counts = np.diff(offsets)

    if best.shape[0] != int(offsets.shape[0]) - 1:
        raise VerifyError("best uzunlugu offsets'in bildirdigi pozisyon sayisiyla uyusmuyor")
    if cand.shape[0] != int(dataset.x.shape[0]):
        raise VerifyError("cand_3t uzunlugu aday sayisiyla uyusmuyor")

    bad = best_out_of_range(best, counts)
    n_bad = int(bad.sum())
    finite = np.isfinite(cand)

    # Gecerli pozisyonlarin best indekslerinin global aday konumlari.
    good = ~bad
    best_global = (offsets[:-1] + best)[good]
    best_finite = finite[best_global] if best_global.size else np.zeros(0, dtype=bool)

    stray = finite.copy()
    stray[best_global] = False

    positions_with = int(best_finite.sum())
    positions_missing = int(len(dataset) - positions_with - n_bad)
    stray_finite = int(stray.sum())
    total_finite = int(finite.sum())

    best_only = stray_finite == 0 and total_finite == positions_with
    ok = n_bad == 0 and best_only and positions_missing == 0
    return {
        "positions": int(len(dataset)),
        "candidates": int(dataset.x.shape[0]),
        "totalFinite": total_finite,
        "positionsWith3t": positions_with,
        "positionsMissing3t": positions_missing,
        "strayFinite": stray_finite,
        "bestOutOfRange": n_bad,
        "bestOnly": bool(best_only),
        "ok": bool(ok),
    }


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="f823_verify_3t",
        description="F8-23 Kol A 3T etiketlerini dogrula (best-only degismezleri)",
    )
    p.add_argument("--data", type=Path, required=True, help="politika npz")
    p.add_argument("--json", type=Path, default=None, help="rapor JSON yolu")
    p.add_argument("--quiet", action="store_true")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if not Path(args.data).is_file():
        print("[hata] veri kumesi yok: " + str(args.data), file=sys.stderr)
        return 2
    try:
        report = verify(gnubg_distill.load_policy_dataset(args.data))
    except VerifyError as exc:
        print("[hata] " + str(exc), file=sys.stderr)
        return 2
    if args.json:
        Path(args.json).parent.mkdir(parents=True, exist_ok=True)
        Path(args.json).write_text(
            json.dumps(report, indent=2, sort_keys=True), encoding="utf-8"
        )
    if not args.quiet:
        print(
            "pozisyon=%d aday=%d 3tVar=%d 3tYok=%d sapan=%d bestOnly=%s ok=%s"
            % (
                report["positions"],
                report["candidates"],
                report["positionsWith3t"],
                report["positionsMissing3t"],
                report["strayFinite"],
                report["bestOnly"],
                report["ok"],
            )
        )
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
