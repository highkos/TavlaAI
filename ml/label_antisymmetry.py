"""Etiket (gnubg referans) antisimetrisi olcumu -- F8-29.

Neden. F8-28 `higgins-value` ile deger kafasini **tam** antisimetrik
yapti (max |V+V'| = 0,000000), ifade gucunu korudu (642567 parametre)
ve politika kafasina hicbir sey kaybettirmedi. Buna ragmen
`value`/`policy` ER orani 1,68'de kaldi ve -- en onemlisi --
`valValueMse` 0,02102 cikti; duz model (C32) 0,01247. Yani
antisimetrik kafa **egitim hedefi uzerinde** %68 daha kotu.

Mimari tam antisimetrik olduguna gore bunun tek aciklamasi hedefin
antisimetrik olmamasidir. Bu modul o iddiayi dogrudan olcer.

## Olcum

Referans korpustaki her vaka P = (board, turn, dice) icin afterstate'ler
`A_i` olsun. `E(b, m)` gnubg'nin `b` tahtasini `m` oynayacakken verdigi
cubeless equity (oynayacak olanin bakisindan):

  eqPos[i]  = -E(A_i, -turn)     # sira `turn`'de  (egitim hedefi)
  eqFlip[i] = -E(A_i,  turn)     # ayni tahta, sira `-turn`'de

**Tahta aynalanmaz.** `flip_perspective` fiziksel tahtayi degistirmez;
yalnizca "kim oynayacak" bilgisini degistirir. Bu yuzden dogru olcum
ayni afterstate tahtalarini **karsi sirayla** degerlendirmektir.
(`mirror_board` renk takasidir ve renk simetrisini olcer -- o zaten
tanim geregi saglanir, antisimetri degildir.)

## Ayrisim

  even[i] = (eqPos[i] + eqFlip[i]) / 2     # antisimetrik OLMAYAN bilesen
  odd[i]  = (eqPos[i] - eqFlip[i]) / 2     # antisimetrik bilesen

Tam antisimetrik bir hedefte `even` her yerde 0'dir. Gercekte degildir:
sira avantaji ("tempo") cift bilesendir.

## Neden onemli -- iki ayri ceza

1. **MSE tabani.** Antisimetrik model V(flip) = -V yazmak zorundadir.
   Iki gozlemin karesel hatasini en kucuk yapan tek deger
   V = odd[i]'dir ve her iki taraftaki hata even[i] olur:

     floorMse = mean( even[i]^2 )   (en iyi afterstate uzerinden)

   Bu sayi `valValueMse` ile dogrudan karsilastirilabilir.

2. **ER tabani -- asil olan.** Hamle secimi afterstate'leri **siralar**.
   Antisimetrik model ancak `odd` ile siralayabilir. Bu yuzden
   ulasilabilecek en iyi ER:

     oddEr = mean( max(eqPos) - eqPos[argmax(odd)] )

   `even` bir pozisyon icinde **sabit** ise siralama etkilenmez ve
   `oddEr` ~ 0 olur; o zaman cift bilesen zararsizdir. `even` afterstate'ler
   arasinda degisiyorsa siralama bozulur ve `oddEr` gercek bir tabandir.
   Bu yuzden `evenSpread` / `oddSpread` orani da raporlanir.

`oddEr`, gozlenen `value` ER'i ile **dogrudan** karsilastirilabilir.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import json
import math
import sys
from pathlib import Path
from typing import Any, Sequence

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent))

import corpus2  # noqa: E402
import gnubg_er  # noqa: E402
import value_diag  # noqa: E402

DEFAULT_GNUBG = Path(r"F:\Program Files (x86)\gnubg\gnubg-cli.exe")
DEFAULT_PLIES = 2
DEFAULT_TIMEOUT = 300

#: `|gap|` bu esigin altindaysa etiket "antisimetrik" sayilir. gnubg
#: equity'leri 4 ondalikla basar, yuvarlama gurultusu ~1e-4'tur.
EXACT_TOL = 1e-3


def _percentile(values: Sequence[float], q: float) -> float:
    """Yuzdelik dilim (lineer interpolasyon, `q` 0..1)."""
    if not values:
        return 0.0
    ordered = sorted(values)
    if len(ordered) == 1:
        return ordered[0]
    pos = q * (len(ordered) - 1)
    lo = int(math.floor(pos))
    hi = min(lo + 1, len(ordered) - 1)
    frac = pos - lo
    return ordered[lo] * (1.0 - frac) + ordered[hi] * frac


def _stats(values: Sequence[float]) -> dict[str, float]:
    """Bir buyukluk listesi icin ozet istatistik."""
    if not values:
        return {"count": 0, "max": 0.0, "mean": 0.0, "rms": 0.0,
                "p50": 0.0, "p90": 0.0, "p99": 0.0}
    n = len(values)
    return {
        "count": n,
        "max": max(values),
        "mean": sum(values) / n,
        "rms": math.sqrt(sum(v * v for v in values) / n),
        "p50": _percentile(values, 0.50),
        "p90": _percentile(values, 0.90),
        "p99": _percentile(values, 0.99),
    }


def _spread(values: Sequence[float]) -> float:
    """Aralik (max - min); tek elemanli listede 0."""
    return (max(values) - min(values)) if values else 0.0


def measure_case(
    session: gnubg_er.GnubgSession,
    case: dict[str, Any],
    plies: int = DEFAULT_PLIES,
    *,
    eq_pos: Sequence[float] | None = None,
) -> dict[str, Any]:
    """Tek vaka icin iki bakisin equity'lerini olcer.

    ``eq_pos`` verilirse (onbellekten) yalnizca karsi bakis hesaplanir; bu
    olcumu **yarilar**. `eq_pos` egitim hedefiyle ayni tanima sahiptir:
    ``-E(A_i, -turn)``.
    """
    turn = int(case["turn"])
    boards = [a["board"] for a in case["afterStates"]]

    if eq_pos is None:
        tables_pos = session.eval_afterstates(boards, -turn)
        eq_pos = [-gnubg_er._equity_at(t, plies) for t in tables_pos]
    eq_pos = [float(v) for v in eq_pos]

    tables_flip = session.eval_afterstates(boards, turn)
    eq_flip = [-gnubg_er._equity_at(t, plies) for t in tables_flip]

    even = [(a + b) / 2.0 for a, b in zip(eq_pos, eq_flip)]
    odd = [(a - b) / 2.0 for a, b in zip(eq_pos, eq_flip)]

    best_pos = value_diag.argmax(eq_pos)
    best_flip = value_diag.argmax(eq_flip)
    best_odd = value_diag.argmax(odd)
    best_even = value_diag.argmax(even)
    v_pos = eq_pos[best_pos]
    v_flip = eq_flip[best_flip]

    return {
        "name": str(case.get("name", "?")),
        "phase": str(case.get("phase", "?")),
        "afterstates": len(boards),
        "eqPos": [round(v, 9) for v in eq_pos],
        "eqFlip": [round(v, 9) for v in eq_flip],
        "vPos": round(v_pos, 9),
        "vFlip": round(v_flip, 9),
        "gap": round(v_pos + v_flip, 9),
        "sameMoveGap": round(eq_pos[best_pos] + eq_flip[best_pos], 9),
        "bestIndexAgrees": best_pos == best_flip,
        "floorMse": round(((v_pos + v_flip) / 2.0) ** 2, 9),
        "oddEr": round(v_pos - eq_pos[best_odd], 9),
        "evenEr": round(v_pos - eq_pos[best_even], 9),
        "evenSpread": round(_spread(even), 9),
        "oddSpread": round(_spread(odd), 9),
    }


#: Surec basina gnubg oturumu (``--workers > 1`` icin).
_WORKER: dict[str, Any] = {}


def _worker_init(gnubg: str, plies: int, timeout: int) -> None:
    """Alt surecte tek bir gnubg oturumu acar."""
    _WORKER["session"] = gnubg_er.GnubgSession(
        Path(gnubg), plies=plies, timeout=timeout
    )
    _WORKER["plies"] = plies


def _worker_case(job: tuple[dict[str, Any], Sequence[float] | None]) -> dict[str, Any]:
    """Tek vakayi alt surecte olcer."""
    case, eq_pos = job
    return measure_case(
        _WORKER["session"], case, _WORKER["plies"], eq_pos=eq_pos
    )


def measure(
    session: gnubg_er.GnubgSession | None,
    cases: Sequence[dict[str, Any]],
    plies: int = DEFAULT_PLIES,
    *,
    pos_equities: Sequence[Sequence[float]] | None = None,
    progress: bool = True,
    workers: int = 1,
    gnubg: Path = DEFAULT_GNUBG,
    timeout: int = DEFAULT_TIMEOUT,
) -> list[dict[str, Any]]:
    """Tum vakalar icin etiket antisimetrisini olcer.

    ``workers > 1`` ise her alt surec kendi gnubg oturumunu acar; gnubg
    surec basina seridir, bu yuzden paralellik **surec** duzeyinde olmali.
    """
    jobs = [
        (case, pos_equities[i] if pos_equities is not None else None)
        for i, case in enumerate(cases)
    ]
    if workers <= 1:
        out: list[dict[str, Any]] = []
        for i, (case, cached) in enumerate(jobs, start=1):
            if progress:
                print("[%d/%d] %s" % (i, len(cases), case.get("name", "?")),
                      file=sys.stderr)
            out.append(measure_case(session, case, plies, eq_pos=cached))
        return out

    out = []
    with concurrent.futures.ProcessPoolExecutor(
        max_workers=workers,
        initializer=_worker_init,
        initargs=(str(gnubg), plies, timeout),
    ) as pool:
        for i, row in enumerate(pool.map(_worker_case, jobs), start=1):
            if progress and (i % 10 == 0 or i == len(jobs)):
                print("[%d/%d] %s" % (i, len(jobs), row["name"]), file=sys.stderr)
            out.append(row)
    return out


def summarize(rows: Sequence[dict[str, Any]]) -> dict[str, Any]:
    """Vaka satirlarindan rapor uretir."""
    n = len(rows)
    if not n:
        return {"caseCount": 0}
    gaps = [abs(float(r["gap"])) for r in rows]
    same = [abs(float(r["sameMoveGap"])) for r in rows]
    floors = [float(r["floorMse"]) for r in rows]
    scale = [float(r["vPos"]) ** 2 for r in rows]
    odd_er = [float(r["oddEr"]) for r in rows]
    even_er = [float(r["evenEr"]) for r in rows]
    even_sp = [float(r["evenSpread"]) for r in rows]
    odd_sp = [float(r["oddSpread"]) for r in rows]

    by_phase: dict[str, dict[str, Any]] = {}
    for phase in sorted({str(r["phase"]) for r in rows}):
        sub = [r for r in rows if str(r["phase"]) == phase]
        by_phase[phase] = {
            "count": len(sub),
            "gap": _stats([abs(float(r["gap"])) for r in sub]),
            "floorMse": sum(float(r["floorMse"]) for r in sub) / len(sub),
            "oddEr": sum(float(r["oddEr"]) for r in sub) / len(sub),
            "evenSpread": sum(float(r["evenSpread"]) for r in sub) / len(sub),
            "oddSpread": sum(float(r["oddSpread"]) for r in sub) / len(sub),
        }

    return {
        "caseCount": n,
        "gap": _stats(gaps),
        "sameMoveGap": _stats(same),
        "floorMse": sum(floors) / n,
        "valueMse": sum(scale) / n,
        "floorShare": (sum(floors) / sum(scale)) if sum(scale) else 0.0,
        "oddEr": sum(odd_er) / n,
        "evenEr": sum(even_er) / n,
        "evenSpread": sum(even_sp) / n,
        "oddSpread": sum(odd_sp) / n,
        "evenShare": (sum(even_sp) / sum(odd_sp)) if sum(odd_sp) else 0.0,
        "exactRate": sum(1 for g in gaps if g < EXACT_TOL) / n,
        "bestIndexAgreement": sum(1 for r in rows if r["bestIndexAgrees"]) / n,
        "byPhase": by_phase,
    }


def build_markdown(report: dict[str, Any]) -> str:
    """Raporu markdown tabloya cevirir."""
    if not report.get("caseCount"):
        return "# Etiket antisimetrisi (F8-29)\n\nvaka yok.\n"
    g = report["gap"]
    s = report["sameMoveGap"]
    lines = [
        "# Etiket antisimetrisi (F8-29)",
        "",
        "`gap = V(P) + V(flip(P))`; tam antisimetrik hedefte her vakada 0.",
        "",
        "| olcum | n | max | mean | rms | p50 | p90 | p99 |",
        "|---|---|---|---|---|---|---|---|",
        "| `gap` (en iyi hamle) | %d | %.6f | %.6f | %.6f | %.6f | %.6f | %.6f |"
        % (g["count"], g["max"], g["mean"], g["rms"], g["p50"], g["p90"], g["p99"]),
        "| `sameMoveGap` | %d | %.6f | %.6f | %.6f | %.6f | %.6f | %.6f |"
        % (s["count"], s["max"], s["mean"], s["rms"], s["p50"], s["p90"], s["p99"]),
        "",
        "| olcum | deger |",
        "|---|---|",
        "| `|gap| < %.0e` orani | %.4f |" % (EXACT_TOL, report["exactRate"]),
        "| en iyi indeks uyumu | %.4f |" % report["bestIndexAgreement"],
        "| `floorMse` = mean(even(en iyi)^2) | %.6f |" % report["floorMse"],
        "| `valueMse` = mean(V(P)^2) | %.6f |" % report["valueMse"],
        "| taban payi (`floorMse`/`valueMse`) | %.4f |" % report["floorShare"],
        "",
        "## ER tabani (asil olan)",
        "",
        "| olcum | deger |",
        "|---|---|",
        "| `oddEr` -- antisimetrik modelin ER tabani | %.6f |" % report["oddEr"],
        "| `evenEr` -- yalniz cift bilesenle ER | %.6f |" % report["evenEr"],
        "| `evenSpread` (pozisyon ici) | %.6f |" % report["evenSpread"],
        "| `oddSpread` (pozisyon ici) | %.6f |" % report["oddSpread"],
        "| `evenShare` = evenSpread/oddSpread | %.4f |" % report["evenShare"],
        "",
        "## Faza gore",
        "",
        "| faz | n | gap max | gap mean | floorMse | oddEr | evenSpread | oddSpread |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for phase, sub in report["byPhase"].items():
        lines.append(
            "| %s | %d | %.6f | %.6f | %.6f | %.6f | %.6f | %.6f |"
            % (phase, sub["count"], sub["gap"]["max"], sub["gap"]["mean"],
               sub["floorMse"], sub["oddEr"], sub["evenSpread"], sub["oddSpread"])
        )
    lines.append("")
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        description="Etiket (gnubg referans) antisimetrisi olcumu."
    )
    ap.add_argument("--corpus", type=Path, required=True)
    ap.add_argument("--split", default="test")
    ap.add_argument("--phase", default=None,
                    help="yalnizca bu fazi olc (bar/contact/race)")
    ap.add_argument("--gnubg", type=Path, default=DEFAULT_GNUBG)
    ap.add_argument("--plies", type=int, default=DEFAULT_PLIES)
    ap.add_argument("--timeout", type=int, default=DEFAULT_TIMEOUT)
    ap.add_argument("--workers", type=int, default=1,
                    help="paralel gnubg sureci sayisi (gnubg surec basina seridir)")
    ap.add_argument("--pos-cache", type=Path, default=None,
                    help="value_diag referans onbellegi; eqPos oradan okunur "
                         "(olcumu yarilar)")
    ap.add_argument("--cache", type=Path, default=None)
    ap.add_argument("--out", type=Path, default=None)
    ap.add_argument("--md", type=Path, default=None)
    return ap


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    corpus = json.load(open(args.corpus, encoding="utf-8"))
    cases = value_diag.filter_phase(
        corpus2.select_cases(corpus, args.split), args.phase
    )
    usable, skipped = gnubg_er.split_cases(cases)

    pos_equities = None
    if args.pos_cache:
        cached_pos = value_diag.load_reference(args.pos_cache, usable)
        if cached_pos is None:
            print("UYARI: --pos-cache kumeyle uyusmuyor, yok sayildi",
                  file=sys.stderr)
        else:
            pos_equities = cached_pos[0]
            print("eqPos onbellekten: %s" % args.pos_cache, file=sys.stderr)

    rows: list[dict[str, Any]] | None = None
    if args.cache and args.cache.exists():
        data = json.load(open(args.cache, encoding="utf-8"))
        if (data.get("caseCount") == len(usable)
                and data.get("digest") == value_diag.case_digest(usable)):
            print("onbellekten: %s" % args.cache, file=sys.stderr)
            rows = data["rows"]
    if rows is None:
        session = None
        if args.workers <= 1:
            session = gnubg_er.GnubgSession(
                args.gnubg, plies=args.plies, timeout=args.timeout
            )
        rows = measure(
            session, usable, args.plies,
            pos_equities=pos_equities,
            workers=args.workers,
            gnubg=args.gnubg,
            timeout=args.timeout,
        )
        if args.cache:
            args.cache.parent.mkdir(parents=True, exist_ok=True)
            json.dump(
                {"caseCount": len(usable),
                 "digest": value_diag.case_digest(usable),
                 "plies": args.plies, "rows": rows},
                open(args.cache, "w", encoding="utf-8"),
            )

    report = summarize(rows)
    report["corpus"] = str(args.corpus)
    report["split"] = args.split
    report["phase"] = args.phase
    report["plies"] = args.plies
    report["skipped"] = list(skipped)

    print()
    print(build_markdown(report))
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        json.dump(report, open(args.out, "w", encoding="utf-8"), indent=1)
    if args.md:
        args.md.parent.mkdir(parents=True, exist_ok=True)
        open(args.md, "w", encoding="utf-8", newline="\n").write(
            build_markdown(report)
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
