"""Deger kafasinin bakis acisi teshisi (F8-26 -> F8-27).

Ayni vakalarda bes secici karsilastirilir:

  policy    -- politika kafasi argmax (perspective=turn)
  value     -- deger kafasi argmax, perspective=turn  (egitimle tutarli)
  oppvalue  -- deger kafasi argmax, perspective=opp   (dogal bakis)
  symvalue  -- (V(turn) - V(opp)) / 2 argmax          (cikarimda simetrik)
  racefix   -- yarista symvalue, diger fazlarda value
  blend     -- w*z(logit) + (1-w)*z(value) argmax     (F8-32 siralama karisimi)

F8-26 bulgusu: ag faza gore iki celiskili bakis kurali ogrenmisti --
temasta "aktif = en son oynayan", yarista "aktif = oynayacak olan".
`value` temasta iyi/yarista felaket, `oppvalue` tam tersi. Bu modul o
teshisi tekrar uretilebilir kilar ve `--symmetry` gibi mimari
degisikliklerin kafayi duzeltip duzeltmedigini olcer.

Referans equity'ler gnubg'den bir kez alinir ve `--cache` ile saklanir;
sonraki kosular gnubg'siz calisir (saniyeler).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import random
import sys
from pathlib import Path
from typing import Any, Callable, Sequence

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent))

import corpus2  # noqa: E402
import er_paths  # noqa: E402
import gnubg_er  # noqa: E402

DEFAULT_GNUBG = Path(r"F:\Program Files (x86)\gnubg\gnubg-cli.exe")
DEFAULT_PLIES = 2
DEFAULT_TIMEOUT = 300

CHOOSER_NAMES = ("policy", "value", "oppvalue", "symvalue", "racefix", "blend")


def argmax(values: Sequence[float]) -> int:
    """En buyuk degerin indeksi (ilk esitlik kazanir)."""
    if not values:
        raise ValueError("bos deger listesi")
    return max(range(len(values)), key=lambda i: values[i])


def symmetric_values(
    v_turn: Sequence[float], v_opp: Sequence[float]
) -> list[float]:
    """Iki bakistan turetilen simetrik deger: (V(turn) - V(opp)) / 2."""
    if len(v_turn) != len(v_opp):
        raise ValueError("bakis uzunluklari farkli: %d != %d" % (len(v_turn), len(v_opp)))
    return [(a - b) / 2.0 for a, b in zip(v_turn, v_opp)]


def blend_values(
    v_turn: Sequence[float], v_opp: Sequence[float], alpha: float
) -> list[float]:
    """Iki bakisin alfa karisimi: alfa*V(turn) - (1-alfa)*V(opp).

    alfa=1 saf V(turn) (``value``), alfa=0,5 ``symvalue``/``racefix``.
    F8-30: yaris fazinda alfa~0,5, temas/bar fazinda alfa=1 en iyi.
    """
    if len(v_turn) != len(v_opp):
        raise ValueError("bakis uzunluklari farkli: %d != %d" % (len(v_turn), len(v_opp)))
    if not 0.0 <= alpha <= 1.0:
        raise ValueError("alfa [0, 1] araliginda olmali: %r" % (alpha,))
    return [alpha * a - (1.0 - alpha) * b for a, b in zip(v_turn, v_opp)]


def choose_value(
    v_turn: Sequence[float], v_opp: Sequence[float], phase: str
) -> int:
    return argmax(v_turn)


def choose_oppvalue(
    v_turn: Sequence[float], v_opp: Sequence[float], phase: str
) -> int:
    return argmax([-v for v in v_opp])


def choose_symvalue(
    v_turn: Sequence[float], v_opp: Sequence[float], phase: str
) -> int:
    return argmax(symmetric_values(v_turn, v_opp))


def choose_racefix(
    v_turn: Sequence[float], v_opp: Sequence[float], phase: str
) -> int:
    if phase == "race":
        return argmax(symmetric_values(v_turn, v_opp))
    return argmax(v_turn)


DEFAULT_ALPHAS: tuple[float, ...] = (1.0, 0.9, 0.8, 0.7, 0.6, 0.5, 0.4, 0.3, 0.2, 0.1, 0.0)

# F8-32: siralama karisiminda ``w`` politika logit'ine verilen agirliktir.
# w=1 -> saf politika, w=0 -> saf deger kafasi.
DEFAULT_BLEND_WEIGHTS: tuple[float, ...] = DEFAULT_ALPHAS
DEFAULT_BLEND_WEIGHT = 0.9

VALUE_CHOOSERS: dict[str, Callable[[Sequence[float], Sequence[float], str], int]] = {
    "value": choose_value,
    "oppvalue": choose_oppvalue,
    "symvalue": choose_symvalue,
    "racefix": choose_racefix,
}


def afterstate_values(
    scorer: gnubg_er.OnnxScorer, case: dict[str, Any]
) -> tuple[list[float], list[float]]:
    """Bir vakanin aday afterstate'leri icin (V(turn), V(opp))."""
    turn = int(case["turn"])
    states = [
        (a["board"], a["whiteOff"], a["blackOff"]) for a in case["afterStates"]
    ]
    v_turn = scorer.values(er_paths._vectors_for(states, turn))
    v_opp = scorer.values(er_paths._vectors_for(states, -turn))
    return list(v_turn), list(v_opp)


def afterstate_logits(
    scorer: gnubg_er.OnnxScorer, case: dict[str, Any]
) -> list[float]:
    """Bir vakanin aday afterstate'leri icin politika logit'leri."""
    turn = int(case["turn"])
    states = [
        (a["board"], a["whiteOff"], a["blackOff"]) for a in case["afterStates"]
    ]
    return list(scorer.logits(er_paths._vectors_for(states, turn)))


def zscore(values: Sequence[float]) -> list[float]:
    """Ortalamasi 0, standart sapmasi 1 olcek (sabit sutun -> hepsi 0)."""
    n = len(values)
    if n == 0:
        return []
    mean = sum(values) / float(n)
    var = sum((v - mean) ** 2 for v in values) / float(n)
    sd = math.sqrt(var)
    if sd <= 1e-12:
        return [0.0] * n
    return [(v - mean) / sd for v in values]


def rank_blend(
    logits: Sequence[float], values: Sequence[float], weight: float
) -> list[float]:
    """Siralama duzeyinde karisim: ``w*z(logit) + (1-w)*z(value)``.

    F8-32: iki kafa da **ayni** ileri gecisde hesaplandigi icin bu bedava
    bir kazanc. Olcekleme parti icinde yapilir, yani mutlak kalibrasyon
    onemsizdir -- yalnizca siralama kullanilir.
    """
    if len(logits) != len(values):
        raise ValueError(
            "logit/deger uzunluklari farkli: %d != %d" % (len(logits), len(values))
        )
    if not 0.0 <= weight <= 1.0:
        raise ValueError("agirlik [0, 1] araliginda olmali: %r" % (weight,))
    zl = zscore(logits)
    zv = zscore(values)
    return [weight * a + (1.0 - weight) * b for a, b in zip(zl, zv)]


def antisymmetry_gap(v_turn: Sequence[float], v_opp: Sequence[float]) -> float:
    """max |V(turn) + V(opp)| -- antisimetrik bir ag icin 0'a yakin olmali."""
    if not v_turn:
        return 0.0
    return max(abs(a + b) for a, b in zip(v_turn, v_opp))


def argmax_agreement(v_turn: Sequence[float], v_opp: Sequence[float]) -> bool:
    """Iki bakis ayni adayi mi seciyor?"""
    return argmax(v_turn) == argmax([-v for v in v_opp])


def _symmetry_block(
    pairs: Sequence[tuple[Sequence[float], Sequence[float]]],
    indices: Sequence[int],
) -> dict[str, Any]:
    """Verilen indeksler uzerinde antisimetri ozeti."""
    gaps = [antisymmetry_gap(*pairs[i]) for i in indices]
    agree = sum(1 for i in indices if argmax_agreement(*pairs[i]))
    return {
        "caseCount": len(indices),
        "maxAbsSum": round(max(gaps), 6),
        "meanAbsSum": round(sum(gaps) / len(gaps), 6),
        "argmaxAgreement": round(agree / float(len(indices)), 6),
    }


def symmetry_summary(
    pairs: Sequence[tuple[Sequence[float], Sequence[float]]],
    phases: Sequence[str] | None = None,
) -> dict[str, Any]:
    """Vaka basina antisimetri olcumlerinin ozeti (istege bagli faz kirilimi).

    Faz kirilimi onemli: F8-29 yaris fazinda etiketin antisimetrik oldugunu
    gosterdi (oddEr 0,000667), temas/bar fazinda ise olmadigini. Bu yuzden
    serbest bir agin yaris fazinda antisimetrik olmasi beklenir.
    """
    if not pairs:
        return {"caseCount": 0, "maxAbsSum": 0.0, "meanAbsSum": 0.0,
                "argmaxAgreement": 0.0, "byPhase": {}}
    summary = _symmetry_block(pairs, range(len(pairs)))
    summary["byPhase"] = {}
    if phases is not None:
        if len(phases) != len(pairs):
            raise ValueError(
                "faz uzunlugu uyusmuyor: %d != %d" % (len(phases), len(pairs))
            )
        buckets: dict[str, list[int]] = {}
        for i, ph in enumerate(phases):
            buckets.setdefault(str(ph), []).append(i)
        for ph in sorted(buckets):
            summary["byPhase"][ph] = _symmetry_block(pairs, buckets[ph])
    return summary


def diagnose(
    scorer: gnubg_er.OnnxScorer,
    cases: Sequence[dict[str, Any]],
    equities: Sequence[Sequence[float]],
    best: Sequence[int],
    *,
    names: Sequence[str] = CHOOSER_NAMES,
    per_case: bool = False,
) -> dict[str, Any]:
    """Bes seciciyi ayni referans equity'ler uzerinde olcer."""
    if len(cases) != len(equities) or len(cases) != len(best):
        raise ValueError("vaka/equity/best uzunluklari uyusmuyor")
    unknown = [n for n in names if n not in CHOOSER_NAMES]
    if unknown:
        raise ValueError("bilinmeyen secici: %s" % ", ".join(unknown))

    losses: dict[str, list[float]] = {n: [] for n in names}
    matches: dict[str, int] = {n: 0 for n in names}
    phases: list[str] = []
    pairs: list[tuple[list[float], list[float]]] = []

    for case, eq, bi in zip(cases, equities, best):
        phase = str(case.get("phase", "?"))
        phases.append(phase)
        v_turn, v_opp = afterstate_values(scorer, case)
        pairs.append((v_turn, v_opp))
        for name in names:
            if name == "policy":
                chosen = er_paths.choose_policy(scorer, case)
            elif name == "blend":
                chosen = argmax(
                    rank_blend(
                        afterstate_logits(scorer, case), v_turn, DEFAULT_BLEND_WEIGHT
                    )
                )
            else:
                chosen = VALUE_CHOOSERS[name](v_turn, v_opp, phase)
            losses[name].append(eq[bi] - eq[chosen])
            if chosen == bi:
                matches[name] += 1

    report: dict[str, Any] = {
        "caseCount": len(cases),
        "paths": {},
        "symmetry": symmetry_summary(pairs, phases),
    }
    for name in names:
        summary = er_paths._summarize_path(name, losses[name], phases, {}, 0)
        payload = summary.to_dict()
        payload["exactMatchRate"] = round(matches[name] / float(len(cases)), 6)
        report["paths"][name] = payload
    if per_case:
        # F8-32: esli karsilastirma icin vaka bazinda kayiplar (ayni vakalar
        # uzerinde iki seciciyi karsilastirmak iki ayri GA'dan cok daha keskin).
        report["perCase"] = {
            name: [round(v, 9) for v in losses[name]] for name in names
        }
    return report


def paired_difference(
    losses_a: Sequence[float],
    losses_b: Sequence[float],
    *,
    samples: int = 2000,
    seed: int = 0,
) -> dict[str, float]:
    """Ayni vakalar uzerinde iki secicinin **esli** farki (F8-32).

    Iki ayri guven araligini karsilastirmak zayiftir: ayni vakalar
    kullanildigi icin fark cok daha keskin kestirilir. ``delta = a - b``;
    negatif deger ``a``nin daha iyi oldugunu gosterir. Bootstrap GA'si
    vaka bazinda yeniden ornekler.
    """
    if len(losses_a) != len(losses_b):
        raise ValueError(
            "kayip uzunluklari farkli: %d != %d" % (len(losses_a), len(losses_b))
        )
    n = len(losses_a)
    if n == 0:
        raise ValueError("bos kayip listesi")
    diffs = [a - b for a, b in zip(losses_a, losses_b)]
    mean = sum(diffs) / float(n)
    rng = random.Random(seed)
    means = []
    for _ in range(samples):
        total = 0.0
        for _ in range(n):
            total += diffs[rng.randrange(n)]
        means.append(total / float(n))
    means.sort()
    lo = means[int(0.025 * samples)]
    hi = means[min(samples - 1, int(0.975 * samples))]
    return {
        "mean": round(mean, 6),
        "ciLow": round(lo, 6),
        "ciHigh": round(hi, 6),
        "better": "a" if hi < 0.0 else ("b" if lo > 0.0 else "tie"),
        "caseCount": n,
    }


def alpha_sweep(
    scorer: gnubg_er.OnnxScorer,
    cases: Sequence[dict[str, Any]],
    equities: Sequence[Sequence[float]],
    best: Sequence[int],
    alphas: Sequence[float] = DEFAULT_ALPHAS,
) -> dict[str, dict[str, float]]:
    """Faz basina alfa taramasi: {faz: {alfa: ER}}.

    F8-30'un ana bulgusu: serbest deger kafasinin hatasi yaris fazinda
    toplaniyor ve iki bakisi karistirmak onu siliyor. Bu tarama hangi
    alfanin hangi fazda en iyi oldugunu olcer.
    """
    if len(cases) != len(equities) or len(cases) != len(best):
        raise ValueError("vaka/equity/best uzunluklari uyusmuyor")
    losses: dict[str, dict[float, list[float]]] = {}
    for case, eq, bi in zip(cases, equities, best):
        phase = str(case.get("phase", "?"))
        v_turn, v_opp = afterstate_values(scorer, case)
        bucket = losses.setdefault(phase, {a: [] for a in alphas})
        for a in alphas:
            chosen = argmax(blend_values(v_turn, v_opp, a))
            bucket[a].append(eq[bi] - eq[chosen])
    return {
        phase: {
            a: round(sum(v) / len(v), 6) for a, v in sorted(bucket.items())
        }
        for phase, bucket in sorted(losses.items())
    }


def rank_blend_sweep(
    scorer: gnubg_er.OnnxScorer,
    cases: Sequence[dict[str, Any]],
    equities: Sequence[Sequence[float]],
    best: Sequence[int],
    weights: Sequence[float] = DEFAULT_BLEND_WEIGHTS,
) -> dict[str, dict[float, float]]:
    """F8-32: faz basina siralama karisimi taramasi: {faz: {w: ER}}.

    ``w=1`` saf politika kafasi, ``w=0`` saf deger kafasi. ``alpha_sweep``
    yalnizca deger kafasinin iki bakisini karistirir; bu tarama ise
    **politika logit'ini** degerle karistirir, yani iki kafayi birlikte
    kullanir. Iki kafa da ayni ileri gecisde hesaplandigi icin ek maliyet
    yoktur.
    """
    if len(cases) != len(equities) or len(cases) != len(best):
        raise ValueError("vaka/equity/best uzunluklari uyusmuyor")
    losses: dict[str, dict[float, list[float]]] = {}
    for case, eq, bi in zip(cases, equities, best):
        phase = str(case.get("phase", "?"))
        v_turn, _ = afterstate_values(scorer, case)
        logits = afterstate_logits(scorer, case)
        bucket = losses.setdefault(phase, {w: [] for w in weights})
        for w in weights:
            chosen = argmax(rank_blend(logits, v_turn, w))
            bucket[w].append(eq[bi] - eq[chosen])
    return {
        phase: {w: round(sum(v) / len(v), 6) for w, v in sorted(bucket.items())}
        for phase, bucket in sorted(losses.items())
    }


def build_rank_blend_markdown(
    sweep: dict[str, dict[float, float]],
    weights: Sequence[float] = DEFAULT_BLEND_WEIGHTS,
) -> str:
    """Siralama karisimi taramasini markdown tabloya cevirir."""
    lines = [
        "| faz | " + " | ".join("%.1f" % w for w in weights) + " |",
        "|---|" + "---|" * len(weights),
    ]
    for phase in sorted(sweep):
        row = sweep[phase]
        lines.append(
            "| `%s` | " % phase
            + " | ".join("%.6f" % row.get(w, 0.0) for w in weights)
            + " |"
        )
    return "\n".join(lines)


def build_alpha_markdown(
    sweep: dict[str, dict[str, float]], alphas: Sequence[float] = DEFAULT_ALPHAS
) -> str:
    """Alfa taramasini markdown tabloya cevirir."""
    lines = [
        "| faz | " + " | ".join("%.1f" % a for a in alphas) + " |",
        "|---|" + "---|" * len(alphas),
    ]
    for phase in sorted(sweep):
        row = sweep[phase]
        lines.append(
            "| `%s` | " % phase
            + " | ".join("%.6f" % row.get(a, 0.0) for a in alphas)
            + " |"
        )
    return "\n".join(lines)


def measure_reference(
    session: gnubg_er.GnubgSession,
    cases: Sequence[dict[str, Any]],
    plies: int = DEFAULT_PLIES,
    *,
    progress: bool = True,
) -> tuple[list[list[float]], list[int]]:
    """Her vaka icin gnubg referans equity'leri ve en iyi aday indeksi."""
    equities: list[list[float]] = []
    best: list[int] = []
    for i, case in enumerate(cases, start=1):
        if progress:
            print("[%d/%d] %s" % (i, len(cases), case.get("name", "?")),
                  file=sys.stderr)
        turn = int(case["turn"])
        tables = session.eval_afterstates(
            [a["board"] for a in case["afterStates"]], -turn
        )
        eq = [-gnubg_er._equity_at(t, plies) for t in tables]
        equities.append([round(v, 9) for v in eq])
        best.append(argmax(eq))
    return equities, best


def case_digest(cases: Sequence[dict[str, Any]]) -> str:
    """Vaka adlarinin ozeti -- onbellegin **ayni** kumeye ait oldugunu dogrular.

    Yalnizca sayi kontrolu yetmez: 150 yarist vakasi ile 150 baska vaka
    ayni sayiya sahiptir ve onbellek sessizce yanlis referans verirdi.
    """
    names = "\n".join(str(c.get("name", "")) for c in cases)
    return hashlib.sha256(names.encode("utf-8")).hexdigest()[:16]


def load_reference(
    path: Path, cases: Sequence[dict[str, Any]]
) -> tuple[list[list[float]], list[int]] | None:
    """Onbellekten referans okur; kume uyusmuyorsa None."""
    if not path.exists():
        return None
    data = json.load(open(path, encoding="utf-8"))
    if data.get("caseCount") != len(cases):
        return None
    if data.get("digest") != case_digest(cases):
        return None
    return data["equities"], data["best"]


def save_reference(
    path: Path,
    cases: Sequence[dict[str, Any]],
    equities: Sequence[Sequence[float]],
    best: Sequence[int],
) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    json.dump(
        {"caseCount": len(equities), "digest": case_digest(cases),
         "equities": [list(e) for e in equities], "best": list(best)},
        open(path, "w", encoding="utf-8"),
    )


def build_markdown(report: dict[str, Any]) -> str:
    """Teshis raporunu markdown tabloya cevirir."""
    lines = [
        "# Deger kafasi teshisi",
        "",
        "- model: `%s`" % report.get("model", "?"),
        "- vaka: %d" % report.get("caseCount", 0),
        "- bolunme: `%s`%s" % (
            report.get("split", "?"),
            "" if not report.get("phase") else " / faz `%s`" % report["phase"],
        ),
        "- gnubg: %d-ply" % report.get("plies", DEFAULT_PLIES),
        "",
        "| secici | ER | %95 GA | tam | bar | contact | race |",
        "|---|---|---|---|---|---|---|",
    ]
    for name, p in report.get("paths", {}).items():
        pm = p.get("phaseMeans", {})
        lines.append(
            "| `%s` | %.6f | [%.6f, %.6f] | %.3f | %.6f | %.6f | %.6f |"
            % (name, p["mean"], p["ciLow"], p["ciHigh"],
               p.get("exactMatchRate", 0.0), pm.get("bar", 0.0),
               pm.get("contact", 0.0), pm.get("race", 0.0))
        )
    sym = report.get("symmetry", {})
    lines += [
        "",
        "## Antisimetri",
        "",
        "- max |V(turn) + V(opp)|: %.6f" % sym.get("maxAbsSum", 0.0),
        "- ortalama |V(turn) + V(opp)|: %.6f" % sym.get("meanAbsSum", 0.0),
        "- argmax uyumu: %.3f" % sym.get("argmaxAgreement", 0.0),
    ]
    by_phase = sym.get("byPhase") or {}
    if by_phase:
        lines += [
            "",
            "| faz | vaka | max |V+V\'| | ort |V+V\'| | argmax uyumu |",
            "|---|---|---|---|---|",
        ]
        for ph in sorted(by_phase):
            b = by_phase[ph]
            lines.append(
                "| `%s` | %d | %.6f | %.6f | %.3f |"
                % (ph, b["caseCount"], b["maxAbsSum"], b["meanAbsSum"],
                   b["argmaxAgreement"])
            )
    lines.append("")
    return "\n".join(lines)


def filter_phase(
    cases: Sequence[dict[str, Any]], phase: str | None
) -> list[dict[str, Any]]:
    """Faz suzgeci (``None`` = hepsi). Yaris gibi kucuk fazlarda n buyutmek icin."""
    if not phase or phase == "all":
        return list(cases)
    return [c for c in cases if str(c.get("phase", "?")) == phase]


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        description="Deger kafasi bakis acisi teshisi (bes secici)."
    )
    ap.add_argument("--model", type=Path, required=True)
    ap.add_argument("--corpus", type=Path, required=True)
    ap.add_argument("--split", default="test")
    ap.add_argument("--phase", default=None,
                    help="yalnizca bu fazi olc (bar/contact/race); "
                         "kucuk fazlarda n buyutmek icin --split all ile")
    ap.add_argument("--gnubg", type=Path, default=DEFAULT_GNUBG)
    ap.add_argument("--plies", type=int, default=DEFAULT_PLIES)
    ap.add_argument("--timeout", type=int, default=DEFAULT_TIMEOUT)
    ap.add_argument("--cache", type=Path, default=None)
    ap.add_argument("--paths", default=",".join(CHOOSER_NAMES))
    ap.add_argument("--alpha-sweep", action="store_true",
                    help="faz basina alfa (V(turn)/-V(opp) karisimi) taramasi")
    ap.add_argument("--rank-blend", action="store_true",
                    help="F8-32: faz basina siralama karisimi "
                         "(w*z(logit) + (1-w)*z(value)) taramasi")
    ap.add_argument("--per-case", action="store_true",
                    help="F8-32: JSON'a vaka bazinda kayiplari da yaz "
                         "(esli karsilastirma icin)")
    ap.add_argument("--out", type=Path, default=None)
    ap.add_argument("--md", type=Path, default=None)
    return ap


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    names = [n.strip() for n in args.paths.split(",") if n.strip()]

    corpus = json.load(open(args.corpus, encoding="utf-8"))
    cases = filter_phase(corpus2.select_cases(corpus, args.split), args.phase)
    usable, skipped = gnubg_er.split_cases(cases)

    cached = load_reference(args.cache, usable) if args.cache else None
    if cached is not None:
        print("referans onbellekten: %s" % args.cache, file=sys.stderr)
        equities, best = cached
    else:
        # F8-32: kalici gnubg sureci. Olculdu: surec baslatma cagri basina
        # ~0,45 s; kalici surecte ayni is ~0,01 s. 1000 vakalik referans
        # olcumunu ~6 saatten ~25 dakikaya indirir.
        session = gnubg_er.GnubgSession(
            args.gnubg, plies=args.plies, timeout=args.timeout, persistent=True
        )
        equities, best = measure_reference(session, usable, args.plies)
        if args.cache:
            save_reference(args.cache, usable, equities, best)

    scorer = gnubg_er.OnnxScorer(args.model)
    report = diagnose(scorer, usable, equities, best, names=names,
                      per_case=args.per_case)
    report["model"] = str(args.model)
    report["corpus"] = str(args.corpus)
    report["split"] = args.split
    report["phase"] = args.phase
    report["plies"] = args.plies
    report["skipped"] = list(skipped)

    print()
    print(build_markdown(report))
    if args.alpha_sweep:
        sweep = alpha_sweep(scorer, usable, equities, best)
        report["alphaSweep"] = sweep
        print()
        print("## Alfa taramasi")
        print()
        print(build_alpha_markdown(sweep))
    if args.rank_blend:
        blend = rank_blend_sweep(scorer, usable, equities, best)
        report["rankBlendSweep"] = blend
        print()
        print("## Siralama karisimi (F8-32)")
        print()
        print(build_rank_blend_markdown(blend))
    if args.out:
        json.dump(report, open(args.out, "w", encoding="utf-8"), indent=1)
    if args.md:
        open(args.md, "w", encoding="utf-8", newline="\n").write(
            build_markdown(report)
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())