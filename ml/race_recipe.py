"""F8-16: yaris korpusunun **genel** ER'ye etkisi.

F8-15 (ASSUMPTIONS F8-15.15) faz verisinin faz ER'sini 2.08x iyilestirdigini
gosterdi ama **genel** ER'ye (dolayisiyla oyun gucune) etkisini olcmedi.
Bu modul iki kosuyu standart referans korpusunda (`reference_corpus_v2.json`)
karsilastirir: toplam ER ve faz kirilimi, eslesmis bootstrap ile.

Karar kurali kosudan **once** sabittir (:data:`DECISION_RULE`).
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any, Sequence

import capacity_train
import er_harness
import gnubg_er
import race_corpus

RACE_RECIPE_VERSION = 1
DEFAULT_CORPUS = capacity_train.DEFAULT_CORPUS
DEFAULT_JSON = Path("ml/artifacts/f816_race_recipe.json")
DEFAULT_MD = Path("ml/artifacts/f816_race_recipe.md")
PHASES = ("contact", "bar", "race")
MIN_GAIN = 0.01
RACE_MIN_GAIN = 0.10
#: Yayilmis yaris uretecinin **yapisal** pip siniri (``race_corpus`` ile
#: ayni). 15 tasla en dusuk pip 30'dur; bu sinirin altindaki yaris
#: pozisyonlari ancak tas toplanmissa olusur (F8-17).
WINDOW_LOW = race_corpus.MIN_PIPS
WINDOW_HIGH = race_corpus.MAX_PIPS

DECISION_RULE = (
    "Yaris korpusu uretim recetesine girer ancak ve ancak (a) toplam ER "
    "eslesmis bootstrap'ta anlamli kotulesmiyorsa (fark <= 0 veya %95 GA "
    "sifiri iceriyorsa) VE (b) yaris fazi ER'si en az %10 iyilesiyorsa."
)


class RaceRecipeError(RuntimeError):
    """Olcum ya da rapor uretilemediginde firlatilir."""


def load_corpus(path: Path) -> dict[str, Any]:
    """Referans korpusu okur ve temel alanlari dogrular."""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    for key in ("cases", "splits"):
        if key not in data:
            raise RaceRecipeError("%s: %r eksik" % (path, key))
    if not data["cases"]:
        raise RaceRecipeError("%s: vaka yok" % (path,))
    return data


def select_cases(corpus: dict[str, Any], split: str = "test") -> list[dict[str, Any]]:
    """``split`` bolunmesindeki vakalari korpustaki sirayla doner."""
    if split == "all":
        return list(corpus["cases"])
    names = corpus["splits"].get(split)
    if not names:
        raise RaceRecipeError("bolunme yok: %r" % (split,))
    wanted = set(names)
    picked = [c for c in corpus["cases"] if c.get("name") in wanted]
    if len(picked) != len(wanted):
        missing = sorted(wanted - {c.get("name") for c in picked})
        raise RaceRecipeError("korpusta bulunamayan vaka: %r" % (missing[:5],))
    return picked


def _summary(losses: Sequence[float]) -> dict[str, Any]:
    """Ortalama ER, standart hata ve vaka sayisi."""
    clean = [float(v) for v in losses]
    n = len(clean)
    if n == 0:
        return {"count": 0, "er": None, "se": None}
    mean = sum(clean) / n
    if n < 2:
        return {"count": n, "er": mean, "se": None}
    var = sum((v - mean) ** 2 for v in clean) / (n - 1)
    return {"count": n, "er": mean, "se": math.sqrt(var / n)}


def measure_model(
    model: Path,
    cases: Sequence[dict[str, Any]],
    *,
    gnubg: Path,
    plies: int = gnubg_er.DEFAULT_PLIES,
    timeout: int = gnubg_er.DEFAULT_TIMEOUT,
    progress: bool = True,
    persistent: bool = True,
    hint: bool = False,
) -> dict[str, Any]:
    """Tek bir modeli olcer; toplam ve faz bazinda ER kirilimi doner.

    ``persistent=True`` + ``hint=False`` varsayilandir: ER degeri degismez,
    olcum ~20 kat hizlanir (bkz. :func:`gnubg_er.measure`).
    """
    model = Path(model)
    if not model.is_file():
        raise RaceRecipeError("model yok: %s" % (model,))
    results, skipped = gnubg_er.measure(
        model,
        list(cases),
        gnubg=gnubg,
        plies=plies,
        timeout=timeout,
        progress=progress,
        persistent=persistent,
        hint=hint,
    )
    if not results:
        raise RaceRecipeError("hicbir pozisyon olculemedi: %s" % (model,))
    phase_of = {str(c.get("name")): str(c.get("phase") or "?") for c in cases}
    buckets: dict[str, list[float]] = {p: [] for p in PHASES}
    losses: dict[str, float] = {}
    for r in results:
        losses[str(r.name)] = float(r.equity_loss)
        phase = phase_of.get(str(r.name), "?")
        buckets.setdefault(phase, []).append(float(r.equity_loss))
    return {
        "model": str(model),
        "plies": int(plies),
        "positions": len(results),
        "skipped": list(skipped),
        "overall": _summary([r.equity_loss for r in results]),
        "byPhase": {p: _summary(v) for p, v in buckets.items() if v},
        "caseLosses": losses,
    }


def _matrix(
    measurements: Sequence[dict[str, Any]], phase: str | None
) -> tuple[list[list[float]], list[str]]:
    """Tohum x vaka kayip matrisi; ``phase`` verilirse o fazla sinirlanir.

    Vaka adlari da dondurulur: kume (oyun) bazli bootstrap icin gerekir.
    """
    names: list[str] | None = None
    rows: list[list[float]] = []
    for m in measurements:
        losses = m["caseLosses"]
        if phase is None:
            keys = sorted(losses)
        else:
            keys = sorted(k for k in losses if m.get("phaseOf", {}).get(k) == phase)
        if names is None:
            names = keys
        elif keys != names:
            raise RaceRecipeError("tohumlar ayni vakalari olcmedi")
        rows.append([float(losses[k]) for k in keys])
    if not rows or not names:
        raise RaceRecipeError("bos olcum matrisi (faz=%r)" % (phase,))
    return rows, names


def compare(
    control: Sequence[dict[str, Any]],
    treatment: Sequence[dict[str, Any]],
    *,
    resamples: int = capacity_train.BOOTSTRAP_RESAMPLES,
    seed: int = 0,
    groups: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Iki kosuyu toplam ve faz bazinda eslesmis bootstrap ile karsilastirir.

    ``groups`` vaka adi -> kume (oyun) eslemesidir. Verilirse bootstrap
    kume duzeyinde yapilir; referans korpusu oyun basina onlarca vaka
    urettigi icin vaka duzeyi ornekleme guven araligini daraltir.
    """
    if len(control) != len(treatment):
        raise RaceRecipeError(
            "tohum sayisi farkli: %d vs %d" % (len(control), len(treatment))
        )
    out: dict[str, Any] = {}
    for phase in (None,) + PHASES:
        key = "overall" if phase is None else phase
        try:
            a, names = _matrix(control, phase)
            b, other = _matrix(treatment, phase)
        except RaceRecipeError:
            continue
        if other != names:
            raise RaceRecipeError("kontrol ve tedavi ayni vakalari olcmedi (faz=%r)" % (key,))
        cluster_ids = None
        if groups is not None:
            cluster_ids = [groups.get(n) for n in names]
            if any(g is None for g in cluster_ids):
                raise RaceRecipeError("kume eslemesi eksik (faz=%r)" % (key,))
        try:
            boot = capacity_train.paired_bootstrap(
                a, b, resamples=resamples, seed=seed, groups=cluster_ids
            )
        except ValueError as exc:
            raise RaceRecipeError("bootstrap basarisiz (%s): %s" % (key, exc)) from exc
        base = sum(sum(r) for r in a) / (len(a) * len(a[0]))
        cand = sum(sum(r) for r in b) / (len(b) * len(b[0]))
        out[key] = {
            "cases": len(a[0]),
            "seeds": len(a),
            "clusters": boot.get("clusters"),
            "controlEr": base,
            "treatmentEr": cand,
            "ratio": (cand / base) if base else None,
            "diff": boot["diff"],
            "ciLow": boot["ciLow"],
            "ciHigh": boot["ciHigh"],
            "pTwoSided": boot["pTwoSided"],
            "significant": boot["significant"],
        }
    if "overall" not in out:
        raise RaceRecipeError("toplam ER karsilastirilamadi")
    return out


def pip_window(case: dict[str, Any]) -> tuple[int, int]:
    """Pozisyonun (en az, en cok) pip sayisi."""
    board = case["board"]
    a = gnubg_er.pip_count(board, -1)
    b = gnubg_er.pip_count(board, 1)
    return (a, b) if a <= b else (b, a)


def window_buckets(
    cases: Sequence[dict[str, Any]],
    *,
    low: int = WINDOW_LOW,
    high: int = WINDOW_HIGH,
) -> dict[str, list[str]]:
    """Vakalari yaris korpusu pip penceresine gore gruplar.

    ``below`` = bir taraf ``low`` pip'in altinda (oyun sonu yarisi),
    ``above`` = bir taraf ``high`` pip'in ustunde (uzun yaris),
    ``in`` = pencere icinde.
    """
    out: dict[str, list[str]] = {"in": [], "below": [], "above": []}
    for case in cases:
        lo, hi = pip_window(case)
        name = str(case.get("name"))
        if lo < low:
            out["below"].append(name)
        elif hi > high:
            out["above"].append(name)
        else:
            out["in"].append(name)
    return out


def window_diagnosis(
    control: Sequence[dict[str, Any]],
    treatment: Sequence[dict[str, Any]],
    cases: Sequence[dict[str, Any]],
    *,
    low: int = WINDOW_LOW,
    high: int = WINDOW_HIGH,
    phase: str | None = "race",
) -> dict[str, Any]:
    """Faz sonucunu pip penceresine gore ayristirir (tani, karar degil).

    Karar kurali :func:`verdict` icindedir; bu fonksiyon yalnizca "neden"
    sorusunu cevaplar. Yaris korpusu ureteci pip'i ``[low, high]``
    araliginda tutar; bu pencerenin **disindaki** yaris pozisyonlari
    egitimde hic gorulmez. ``phase`` verilirse yalnizca o fazin vakalari
    sayilir (varsayilan ``"race"``).
    """
    if len(control) != len(treatment):
        raise RaceRecipeError(
            "tohum sayisi farkli: %d vs %d" % (len(control), len(treatment))
        )
    if phase is not None:
        cases = [c for c in cases if str(c.get("phase") or "?") == phase]
    buckets = window_buckets(cases, low=low, high=high)
    out: dict[str, Any] = {
        "low": int(low),
        "high": int(high),
        "phase": phase,
        "buckets": {},
    }
    for key, names in buckets.items():
        if not names:
            continue
        a = [m["caseLosses"][n] for m in control for n in names if n in m["caseLosses"]]
        b = [m["caseLosses"][n] for m in treatment for n in names if n in m["caseLosses"]]
        if not a or not b:
            continue
        base = sum(a) / len(a)
        cand = sum(b) / len(b)
        out["buckets"][key] = {
            "cases": len(names),
            "controlEr": base,
            "treatmentEr": cand,
            "ratio": (cand / base) if base else None,
        }
    return out


def verdict(rows: dict[str, Any], *, min_gain: float = MIN_GAIN, race_min_gain: float = RACE_MIN_GAIN) -> dict[str, Any]:
    """Sabit karar kuralini uygular (bkz. :data:`DECISION_RULE`)."""
    overall = rows["overall"]
    worse = overall["diff"] > 0.0 and overall["ciLow"] > 0.0
    race = rows.get("race")
    race_gain = None
    if race and race.get("ratio") is not None:
        race_gain = 1.0 - float(race["ratio"])
    race_ok = race_gain is not None and race_gain >= race_min_gain
    if worse:
        decision = "receteye-girmez"
        reason = "toplam ER anlamli kotulesti (fark %+.6f, GA [%+.6f; %+.6f])" % (
            overall["diff"],
            overall["ciLow"],
            overall["ciHigh"],
        )
    elif not race_ok:
        decision = "receteye-girmez"
        reason = "yaris fazi kazanci yetersiz (%s < %.0f%%)" % (
            "-" if race_gain is None else "%.1f%%" % (100.0 * race_gain,),
            100.0 * race_min_gain,
        )
    else:
        decision = "receteye-girer"
        reason = "toplam ER kotulesmedi, yaris fazi %.1f%% iyilesti" % (
            100.0 * race_gain,
        )
    return {
        "rule": DECISION_RULE,
        "minGain": min_gain,
        "raceMinGain": race_min_gain,
        "overallWorse": bool(worse),
        "raceGain": race_gain,
        "decision": decision,
        "reason": reason,
    }


def _fmt(value: Any, digits: int = 6) -> str:
    if value is None:
        return "-"
    return ("%." + str(digits) + "f") % (float(value),)


def render_markdown(report: dict[str, Any]) -> str:
    """Raporu markdown tablosuna cevirir."""
    rows = report["comparison"]
    overall = rows.get("overall") or {}
    cluster_line = "Bootstrap birimi: **%s**." % (
        "oyun (kume)" if report.get("clusterBootstrap", True) else "vaka (kume yok sayilir)",
    )
    if overall.get("clusters"):
        cluster_line += " Kume sayisi: **%d** oyun (vaka basina ortalama %.1f)." % (
            int(overall["clusters"]),
            float(overall.get("cases") or 0) / float(overall["clusters"]),
        )
    lines = [
        "# Yaris recetesi karari — %s vs %s"
        % (report.get("control"), report.get("treatment")),
        "",
        "Korpus: `%s`, bolunme `%s`, gnubg %d-ply."
        % (
            Path(str(report.get("corpus"))).name,
            report.get("split"),
            int(report.get("plies") or 0),
        ),
        "Kontrol: `%s` (%d tohum). Tedavi: `%s` (%d tohum)."
        % (
            report.get("control"),
            len(report.get("controlSeeds") or []),
            report.get("treatment"),
            len(report.get("treatmentSeeds") or []),
        ),
        cluster_line,
        "",
        "| Faz | Vaka | Kontrol ER | Tedavi ER | Oran | Fark | %95 GA | Anlamli |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for key in ("overall",) + PHASES:
        row = rows.get(key)
        if row is None:
            continue
        lines.append(
            "| %s | %d | %s | %s | %s | %+.6f | [%+.6f; %+.6f] | %s |"
            % (
                "**toplam**" if key == "overall" else key,
                row["cases"],
                _fmt(row["controlEr"]),
                _fmt(row["treatmentEr"]),
                "-" if row["ratio"] is None else "%.4f" % (row["ratio"],),
                row["diff"],
                row["ciLow"],
                row["ciHigh"],
                "evet" if row["significant"] else "hayir",
            )
        )
    diag = report.get("windowDiagnosis") or {}
    buckets = diag.get("buckets") or {}
    if buckets:
        lines.extend(
            [
                "",
                "## Tani — pip penceresi",
                "",
                "Yaris korpusu ureteci pip'i `[%d, %d]` araliginda tutar; bu"
                % (int(diag["low"]), int(diag["high"])),
                "pencerenin disindaki yaris pozisyonlari egitimde gorulmez."
                " Asagidaki tablo yalnizca `%s` fazini sayar."
                % (diag.get("phase") or "tum",),
                "",
                "| Pencere | Vaka | Kontrol ER | Tedavi ER | Oran |",
                "|---|---|---|---|---|",
            ]
        )
        labels = {
            "in": "icinde",
            "below": "altinda (oyun sonu)",
            "above": "ustunde (uzun yaris)",
        }
        for key in ("in", "below", "above"):
            row = buckets.get(key)
            if row is None:
                continue
            lines.append(
                "| %s | %d | %s | %s | %s |"
                % (
                    labels[key],
                    row["cases"],
                    _fmt(row["controlEr"]),
                    _fmt(row["treatmentEr"]),
                    "-" if row["ratio"] is None else "%.4f" % (row["ratio"],),
                )
            )
    v = report["verdict"]
    lines.extend(
        [
            "",
            "## Karar",
            "",
            "Kural (kosudan once sabit): %s" % (v["rule"],),
            "",
            "- Toplam ER kotulesti mi: **%s**" % ("evet" if v["overallWorse"] else "hayir",),
            "- Yaris fazi kazanci: **%s**"
            % ("-" if v["raceGain"] is None else "%.1f%%" % (100.0 * v["raceGain"],),),
            "- Karar: **%s**" % (v["decision"],),
            "- Gerekce: %s" % (v["reason"],),
        ]
    )
    return "\n".join(lines) + "\n"


def _load_seeds(directory: Path) -> tuple[list[str], list[dict[str, Any]]]:
    """``<dir>/seed*/er.json`` dosyalarini tohum sirasiyla okur."""
    directory = Path(directory)
    if not directory.is_dir():
        raise RaceRecipeError("dizin yok: %s" % (directory,))
    seeds: list[str] = []
    payloads: list[dict[str, Any]] = []
    for seed_dir in sorted(directory.glob("seed*")):
        path = seed_dir / "er.json"
        if not path.exists():
            continue
        data = json.loads(path.read_text(encoding="utf-8"))
        if "caseLosses" not in data:
            raise RaceRecipeError("%s: caseLosses eksik" % (path,))
        seeds.append(seed_dir.name)
        payloads.append(data)
    if not payloads:
        raise RaceRecipeError("er.json bulunamadi: %s" % (directory,))
    return seeds, payloads


def build_report(
    control_dir: Path,
    treatment_dir: Path,
    *,
    corpus: Path = DEFAULT_CORPUS,
    split: str = "test",
    resamples: int = capacity_train.BOOTSTRAP_RESAMPLES,
    seed: int = 0,
    cluster: bool = True,
) -> dict[str, Any]:
    """Iki kosu klasorunu karsilastiran raporu uretir.

    ``cluster=True`` (varsayilan) bootstrap'i **oyun** duzeyinde yapar:
    referans korpusu oyun basina onlarca vaka uretir ve ayni oyunun
    pozisyonlari bagimsiz degildir. ``cluster=False`` eski vaka duzeyi
    davranisini verir (karsilastirma icin).
    """
    control_seeds, control = _load_seeds(control_dir)
    treatment_seeds, treatment = _load_seeds(treatment_dir)
    if control_seeds != treatment_seeds:
        raise RaceRecipeError(
            "tohum kumeleri farkli: %r vs %r" % (control_seeds, treatment_seeds)
        )
    data = load_corpus(corpus)
    phase_of = {str(c.get("name")): str(c.get("phase") or "?") for c in data["cases"]}
    game_of = {str(c.get("name")): str(c.get("gameId") or c.get("name")) for c in data["cases"]}
    for payload in control + treatment:
        payload["phaseOf"] = phase_of
    rows = compare(
        control,
        treatment,
        resamples=resamples,
        seed=seed,
        groups=game_of if cluster else None,
    )
    cases = select_cases(data, split)
    return {
        "version": RACE_RECIPE_VERSION,
        "corpus": str(corpus),
        "split": split,
        "plies": int(control[0].get("plies") or 0),
        "control": Path(control_dir).name,
        "treatment": Path(treatment_dir).name,
        "controlSeeds": control_seeds,
        "treatmentSeeds": treatment_seeds,
        "clusterBootstrap": bool(cluster),
        "comparison": rows,
        "windowDiagnosis": window_diagnosis(control, treatment, cases),
        "verdict": verdict(rows),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="F8-16 yaris korpusu recete olcumu")
    sub = parser.add_subparsers(dest="cmd", required=True)

    mea = sub.add_parser("measure", help="tek modeli olc ve er.json yaz")
    mea.add_argument("--model", type=Path, required=True)
    mea.add_argument("--out", type=Path, required=True)
    mea.add_argument("--corpus", type=Path, default=DEFAULT_CORPUS)
    mea.add_argument("--split", default="test")
    mea.add_argument("--plies", type=int, default=gnubg_er.DEFAULT_PLIES)
    mea.add_argument("--timeout", type=int, default=gnubg_er.DEFAULT_TIMEOUT)
    mea.add_argument("--gnubg", type=Path, default=None)
    mea.add_argument("--quiet", action="store_true")

    rep = sub.add_parser("report", help="iki kosu klasorunu karsilastir")
    rep.add_argument("--control", type=Path, required=True)
    rep.add_argument("--treatment", type=Path, required=True)
    rep.add_argument("--corpus", type=Path, default=DEFAULT_CORPUS)
    rep.add_argument("--split", default="test")
    rep.add_argument("--resamples", type=int, default=capacity_train.BOOTSTRAP_RESAMPLES)
    rep.add_argument("--seed", type=int, default=0)
    rep.add_argument(
        "--no-cluster",
        dest="cluster",
        action="store_false",
        help="bootstrap'i vaka duzeyinde yap (eski davranis)",
    )
    rep.add_argument("--json", type=Path, default=DEFAULT_JSON)
    rep.add_argument("--md", type=Path, default=DEFAULT_MD)
    rep.add_argument("--quiet", action="store_true")

    args = parser.parse_args(argv)
    if args.cmd == "measure":
        exe = gnubg_er.find_gnubg(args.gnubg)
        if exe is None:
            raise RaceRecipeError("gnubg-cli bulunamadi")
        cases = select_cases(load_corpus(args.corpus), args.split)
        payload = measure_model(
            args.model,
            cases,
            gnubg=exe,
            plies=args.plies,
            timeout=args.timeout,
            progress=not args.quiet,
        )
        payload["corpus"] = str(args.corpus)
        payload["split"] = args.split
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(
            json.dumps(payload, indent=2, sort_keys=True, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        if not args.quiet:
            print(
                "%s: ER %.6f (%d pozisyon)"
                % (args.model.name, payload["overall"]["er"], payload["positions"])
            )
        return 0

    report = build_report(
        args.control,
        args.treatment,
        corpus=args.corpus,
        split=args.split,
        resamples=args.resamples,
        seed=args.seed,
        cluster=args.cluster,
    )
    args.json.parent.mkdir(parents=True, exist_ok=True)
    args.json.write_text(
        json.dumps(report, indent=2, sort_keys=True, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    args.md.write_text(render_markdown(report), encoding="utf-8")
    if not args.quiet:
        print(render_markdown(report))
    return 0


if __name__ == "__main__":
    sys.exit(main())