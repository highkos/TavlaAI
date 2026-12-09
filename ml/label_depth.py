"""Etiket derinligi teshisi -- F8-25.3 pilotu.

Neden. F8-25 capalama mekanizmasini kurdu ve ER kaymasini durdurdu
(v3 ER 0,012414 -> 0,006586, anlamsiz), ama ppg kazanci vermedi
(+0,0420, %95 GA [-0,1560; +0,2400]). Teshis: eksik olan mekanizma
degil **capa kalitesi** -- F8-20 korpusu gnubg 2-ply etiketidir, yani
zaten sahip oldugumuz ogretmen seviyesi. F8-25.3 daha guclu bir
ogretmen ister.

Neden `hint`. gnubg `eval` en fazla 2-ply uretir (F6-32); daha derin
hakem yalnizca `hint` protokoluyle alinir (`gnubg_hint.HINT_MAX_PLIES
= 4`). `hint` ayrica her hamlenin 6 sinifli olasiliklarini da basar,
yani tek cagri hem politika hem deger hedefini verir.

Bu modul **etiketleme yapmaz**; once "daha derin ogretmen gercekten
farkli mi" sorusunu olcer. Iki ana sayi:

  loss2vs4 = eq4[best2] - eq4[best4]     # politika: siralama kaybi
  distL1    = |p2[best2] - p4[best2]|_1  # deger: 6 sinifli dagilim kaymasi

`loss2vs4`, 2-ply ogretmenin sectigi hamlenin 4-ply ogretmenin gozunde
ne kadar kaybettigidir. F8-29'un `oddEr` tabani 0,008866'dir; kayip bu
tabanin yarisina (0,00443) ulasmiyorsa 4-ply etiketler ER tabanini
dusuremez.

On-kayitli karar kurali (F8-25.3 pilotu)
----------------------------------------
1. **Politika olcutu:** `mean(loss2vs4) >= 0,5 * oddEr` (>= 0,00443).
   Saglanirsa 4-ply politika etiketi ER tabanini anlamli dusurebilir.
2. **Deger olcutu:** `mean(distL1) >= 0,05`. 6 sinifli dagilimda 0,05
   toplam degisim, sinif basina ortalama ~0,008 kayma demektir; ayni
   dagilimda 0, tamamen ayrik dagilimlarda 2. Esik bir yargi
   kararidir, olculen dagilimla birlikte raporlanir.
3. **Karar:** (1) -> **ACIK** (politika ve deger); yalnizca (2) ->
   **KISMI** (yalnizca deger hedefi); ikisi de degil -> **KAPALI**.

`bestAgrees` orani karar kuralina **girmez**; teshis icin raporlanir
(kayip 0 ise oran zaten 1'dir, yani bilgi tasimaz).
"""
from __future__ import annotations

import argparse
import concurrent.futures
import json
import sys
from pathlib import Path
from typing import Any, Sequence

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent))

import corpus2  # noqa: E402
import gnubg_er  # noqa: E402
import gnubg_hint  # noqa: E402
import label_antisymmetry  # noqa: E402

DEFAULT_GNUBG = Path(r"F:\Program Files (x86)\gnubg\gnubg-cli.exe")
DEFAULT_CORPUS = Path(__file__).resolve().parent / "artifacts" / "reference_corpus_v3.json"
DEFAULT_SHALLOW = 2
DEFAULT_DEEP = 4
DEFAULT_TIMEOUT = 900

#: F8-29 `oddEr` tabani -- karar kuralinin referansi.
ODD_ER_FLOOR = 0.008866

#: Politika olcutu: kayip, tabanin bu kadari kadar olmali.
LOSS_RATIO = 0.5

#: Deger olcutu: 6 sinifli dagilimda ortalama toplam degisim.
DIST_L1_FLOOR = 0.05


def _equities(
    moves: Sequence[gnubg_er.HintMove], case: dict[str, Any]
) -> tuple[dict[int, float], dict[int, tuple[float, ...]], int]:
    """`hint` listesini afterstate indeksine gore equity/probs sozlugune cevirir."""
    matched, failures = gnubg_hint.map_hints(moves, case)
    eq: dict[int, float] = {}
    probs: dict[int, tuple[float, ...]] = {}
    for hint, idx in matched:
        eq[idx] = float(hint.equity)
        if hint.probs is not None:
            probs[idx] = tuple(float(p) for p in hint.probs)
    return eq, probs, len(failures)


def measure_case(
    ref_shallow: gnubg_hint.HintReferee,
    ref_deep: gnubg_hint.HintReferee,
    case: dict[str, Any],
) -> dict[str, Any]:
    """Tek vaka icin iki ogretmen derinligini karsilastirir."""
    turn = int(case["turn"])
    board = case["board"]
    dice = case["dice"]

    moves_shallow, _ = ref_shallow.hint_checked(board, turn, dice)
    moves_deep, _ = ref_deep.hint_checked(board, turn, dice)

    eq_s, probs_s, fail_s = _equities(moves_shallow, case)
    eq_d, probs_d, fail_d = _equities(moves_deep, case)

    common = sorted(set(eq_s) & set(eq_d))
    row: dict[str, Any] = {
        "name": str(case.get("name", "?")),
        "phase": str(case.get("phase", "?")),
        "afterstates": len(case["afterStates"]),
        "common": len(common),
        "failuresShallow": fail_s,
        "failuresDeep": fail_d,
    }
    if len(common) < 2:
        row["skipped"] = "ortak aday < 2"
        return row

    best_s = max(common, key=lambda i: eq_s[i])
    best_d = max(common, key=lambda i: eq_d[i])

    row["bestAgrees"] = best_s == best_d
    # Kayip her zaman negatif olmayan yonde yazilir: secilen hamlenin
    # karsi ogretmenin degerlendirmesinde kaybettirdigi equity.
    row["lossShallowVsDeep"] = round(eq_d[best_d] - eq_d[best_s], 9)
    row["lossDeepVsShallow"] = round(eq_s[best_s] - eq_s[best_d], 9)
    row["absDiffBest"] = round(abs(eq_s[best_s] - eq_d[best_s]), 9)
    row["maxAbsDiff"] = round(max(abs(eq_s[i] - eq_d[i]) for i in common), 9)
    row["spreadShallow"] = round(
        max(eq_s[i] for i in common) - min(eq_s[i] for i in common), 9
    )
    row["spreadDeep"] = round(
        max(eq_d[i] for i in common) - min(eq_d[i] for i in common), 9
    )

    if best_s in probs_s and best_s in probs_d:
        row["distL1"] = round(
            sum(abs(a - b) for a, b in zip(probs_s[best_s], probs_d[best_s])), 9
        )
    else:
        row["distL1"] = None
    return row


#: Surec basina hakem cifti (`--workers > 1` icin).
_WORKER: dict[str, Any] = {}


def _worker_init(gnubg: str, shallow: int, deep: int, timeout: int) -> None:
    """Alt surecte iki gnubg oturumu acar (gnubg surec basina seridir)."""
    exe = Path(gnubg)
    _WORKER["shallow"] = gnubg_hint.HintReferee(exe, plies=shallow, timeout=timeout)
    _WORKER["deep"] = gnubg_hint.HintReferee(exe, plies=deep, timeout=timeout)


def _worker_case(case: dict[str, Any]) -> dict[str, Any]:
    """Tek vakayi alt surecte olcer."""
    return measure_case(_WORKER["shallow"], _WORKER["deep"], case)


def measure(
    cases: Sequence[dict[str, Any]],
    *,
    gnubg: Path = DEFAULT_GNUBG,
    shallow: int = DEFAULT_SHALLOW,
    deep: int = DEFAULT_DEEP,
    timeout: int = DEFAULT_TIMEOUT,
    workers: int = 1,
    progress: bool = True,
) -> list[dict[str, Any]]:
    """Tum vakalari olcer; `workers > 1` ise surec duzeyinde paralel."""
    if workers <= 1:
        ref_s = gnubg_hint.HintReferee(gnubg, plies=shallow, timeout=timeout)
        ref_d = gnubg_hint.HintReferee(gnubg, plies=deep, timeout=timeout)
        rows: list[dict[str, Any]] = []
        for i, case in enumerate(cases):
            rows.append(measure_case(ref_s, ref_d, case))
            if progress and (i + 1) % 10 == 0:
                print("  %d/%d" % (i + 1, len(cases)), file=sys.stderr)
        return rows

    rows = []
    with concurrent.futures.ProcessPoolExecutor(
        max_workers=int(workers),
        initializer=_worker_init,
        initargs=(str(gnubg), shallow, deep, timeout),
    ) as pool:
        for i, row in enumerate(pool.map(_worker_case, cases, chunksize=1)):
            rows.append(row)
            if progress and (i + 1) % 10 == 0:
                print("  %d/%d" % (i + 1, len(cases)), file=sys.stderr)
    return rows


def _summary(rows: Sequence[dict[str, Any]]) -> dict[str, Any]:
    """Bir satir kumesi icin ozet istatistik."""
    usable = [r for r in rows if "skipped" not in r]
    if not usable:
        return {"count": len(rows), "usable": 0, "skipped": len(rows)}
    losses = [r["lossShallowVsDeep"] for r in usable]
    diffs = [r["maxAbsDiff"] for r in usable]
    best = [r["absDiffBest"] for r in usable]
    dists = [r["distL1"] for r in usable if r["distL1"] is not None]
    return {
        "count": len(rows),
        "usable": len(usable),
        "skipped": len(rows) - len(usable),
        "agreeRate": sum(1 for r in usable if r["bestAgrees"]) / len(usable),
        "loss": label_antisymmetry._stats(losses),
        "absDiffBest": label_antisymmetry._stats(best),
        "maxAbsDiff": label_antisymmetry._stats(diffs),
        "distL1": label_antisymmetry._stats(dists),
        "failuresShallow": sum(int(r["failuresShallow"]) for r in usable),
        "failuresDeep": sum(int(r["failuresDeep"]) for r in usable),
    }


def _phase_summary(rows: Sequence[dict[str, Any]]) -> dict[str, Any]:
    """Faz bazinda ozet."""
    out: dict[str, Any] = {}
    for phase in sorted({r["phase"] for r in rows}):
        out[phase] = _summary([r for r in rows if r["phase"] == phase])
    return out


def summarize(
    rows: Sequence[dict[str, Any]],
    *,
    shallow: int = DEFAULT_SHALLOW,
    deep: int = DEFAULT_DEEP,
) -> dict[str, Any]:
    """Raporu kurar ve on-kayitli karar kuralini uygular."""
    overall = _summary(rows)
    mean_loss = float(overall["loss"]["mean"]) if overall["usable"] else 0.0
    mean_dist = float(overall["distL1"]["mean"]) if overall["usable"] else 0.0

    criterion_policy = mean_loss >= LOSS_RATIO * ODD_ER_FLOOR
    criterion_value = mean_dist >= DIST_L1_FLOOR
    if criterion_policy:
        decision = "ACIK"
    elif criterion_value:
        decision = "KISMI"
    else:
        decision = "KAPALI"

    return {
        "shallow": int(shallow),
        "deep": int(deep),
        "oddErFloor": ODD_ER_FLOOR,
        "lossThreshold": LOSS_RATIO * ODD_ER_FLOOR,
        "distL1Floor": DIST_L1_FLOOR,
        "overall": overall,
        "byPhase": _phase_summary(rows),
        "criteria": {"policy": bool(criterion_policy), "value": bool(criterion_value)},
        "decision": decision,
        "rows": list(rows),
    }


def build_markdown(report: dict[str, Any]) -> str:
    """Insan okunur rapor."""
    s = report["shallow"]
    d = report["deep"]
    o = report["overall"]
    lines = [
        "# F8-25.3 pilotu -- etiket derinligi (%d-ply vs %d-ply)" % (s, d),
        "",
        "gnubg `hint` protokolu; `eval` 2-ply'den derine inemez (F6-32).",
        "",
        "## Karar",
        "",
        "| olcut | esik | olculen | gecti |",
        "|---|---|---|---|",
        "| `mean(loss%dvs%d)` | >= %.5f | **%.5f** | %s |"
        % (s, d, report["lossThreshold"], o["loss"]["mean"],
           "evet" if report["criteria"]["policy"] else "hayir"),
        "| `mean(distL1)` | >= %.3f | **%.5f** | %s |"
        % (report["distL1Floor"], o["distL1"]["mean"],
           "evet" if report["criteria"]["value"] else "hayir"),
        "",
        "**Karar: %s**" % report["decision"],
        "",
        "## Genel",
        "",
        "| olcum | deger |",
        "|---|---|",
        "| vaka | %d (kullanilabilir %d, atlanan %d) |"
        % (o["count"], o["usable"], o["skipped"]),
        "| `loss` ortalama | %.5f |" % o["loss"]["mean"],
        "| `loss` medyan | %.5f |" % o["loss"]["p50"],
        "| `loss` p90 | %.5f |" % o["loss"]["p90"],
        "| `loss` maks | %.5f |" % o["loss"]["max"],
        "| `absDiffBest` ortalama | %.5f |" % o["absDiffBest"]["mean"],
        "| `maxAbsDiff` ortalama | %.5f |" % o["maxAbsDiff"]["mean"],
        "| `distL1` ortalama | %.5f |" % o["distL1"]["mean"],
        "| `distL1` p90 | %.5f |" % o["distL1"]["p90"],
        "| en iyi hamle uyumu | %.4f |" % o["agreeRate"],
        "| uyusmayan vaka | %d / %d |"
        % (o["usable"] - int(round(o["agreeRate"] * o["usable"])), o["usable"]),
        "| eslesmeyen hamle (%d-ply) | %d |" % (s, o["failuresShallow"]),
        "| eslesmeyen hamle (%d-ply) | %d |" % (d, o["failuresDeep"]),
        "",
        "## Faz bazinda",
        "",
        "| faz | vaka | `loss` ort | `loss` p90 | `absDiffBest` | `distL1` | uyum |",
        "|---|---|---|---|---|---|---|",
    ]
    for phase, p in report["byPhase"].items():
        if not p.get("usable"):
            lines.append(
                "| %s | %d | -- | -- | -- | -- | -- |" % (phase, p.get("count", 0))
            )
            continue
        lines.append(
            "| %s | %d | %.5f | %.5f | %.5f | %.5f | %.4f |"
            % (phase, p["usable"], p["loss"]["mean"], p["loss"]["p90"],
               p["absDiffBest"]["mean"], p["distL1"]["mean"], p["agreeRate"])
        )
    lines.append("")
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description="etiket derinligi teshisi (F8-25.3 pilotu)")
    ap.add_argument("--corpus", type=Path, default=DEFAULT_CORPUS)
    ap.add_argument("--split", default="val")
    ap.add_argument("--phase", default=None, help="yalnizca bu faz (contact/bar/race)")
    ap.add_argument("--limit", type=int, default=60, help="toplam vaka siniri (0 = hepsi)")
    ap.add_argument("--per-phase", type=int, default=0,
                    help="> 0 ise faz basina bu kadar vaka sec (dengeli)")
    ap.add_argument("--shallow", type=int, default=DEFAULT_SHALLOW)
    ap.add_argument("--deep", type=int, default=DEFAULT_DEEP)
    ap.add_argument("--gnubg", type=Path, default=DEFAULT_GNUBG)
    ap.add_argument("--timeout", type=int, default=DEFAULT_TIMEOUT)
    ap.add_argument("--workers", type=int, default=1)
    ap.add_argument("--out", type=Path, default=None)
    ap.add_argument("--md", type=Path, default=None)
    ap.add_argument("--quiet", action="store_true")
    return ap


def _select(cases: Sequence[dict[str, Any]], args: argparse.Namespace) -> list[dict[str, Any]]:
    """Vaka secimi: faz filtresi, faz basina denge, toplam sinir."""
    pool = list(cases)
    if args.phase:
        pool = [c for c in pool if str(c.get("phase")) == args.phase]
    if args.per_phase and args.per_phase > 0:
        chosen: list[dict[str, Any]] = []
        for phase in sorted({str(c.get("phase")) for c in pool}):
            part = [c for c in pool if str(c.get("phase")) == phase]
            chosen.extend(part[: int(args.per_phase)])
        pool = chosen
    if args.limit and args.limit > 0:
        pool = pool[: int(args.limit)]
    return pool


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.shallow < 0 or args.shallow > gnubg_hint.HINT_MAX_PLIES:
        print("--shallow 0..%d olmali" % gnubg_hint.HINT_MAX_PLIES, file=sys.stderr)
        return 2
    if args.deep > gnubg_hint.HINT_MAX_PLIES:
        print("--deep en fazla %d olabilir (F7-01)" % gnubg_hint.HINT_MAX_PLIES,
              file=sys.stderr)
        return 2
    if args.deep <= args.shallow:
        print("--deep > --shallow olmali", file=sys.stderr)
        return 2

    corpus = json.loads(Path(args.corpus).read_text(encoding="utf-8"))
    cases = _select(corpus2.select_cases(corpus, args.split), args)
    if not cases:
        print("vaka secilemedi", file=sys.stderr)
        return 2
    if not args.quiet:
        print("%d vaka, %d-ply vs %d-ply, %d is parcacigi"
              % (len(cases), args.shallow, args.deep, args.workers), file=sys.stderr)

    rows = measure(
        cases,
        gnubg=args.gnubg,
        shallow=args.shallow,
        deep=args.deep,
        timeout=args.timeout,
        workers=args.workers,
        progress=not args.quiet,
    )
    report = summarize(rows, shallow=args.shallow, deep=args.deep)
    report["corpus"] = str(args.corpus)
    report["split"] = args.split

    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(
            json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8"
        )
    md = build_markdown(report)
    if args.md:
        Path(args.md).parent.mkdir(parents=True, exist_ok=True)
        Path(args.md).write_text(md, encoding="utf-8")
    if not args.quiet:
        print(md)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())