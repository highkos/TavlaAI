"""F8-15: faz uzmanlarinin taban aga karsi olcumu.

Kontrol kosusu (tum egitim kumesi) ile her uzman ayni dogrulama dosyasi
uzerinde karsilastirilir. Tek metrik ER'dir (secuilen hamlenin gnubg
equity kaybi); top-1 ve deger MSE ikincil olarak raporlanir.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

PHASE_REPORT_VERSION = 1
DEFAULT_RUNS = Path("ml/runs")
DEFAULT_JSON = Path("ml/artifacts/f815_phase_experts.json")
DEFAULT_MD = Path("ml/artifacts/f815_phase_experts.md")
GROUPS = ("contact", "race", "other")
METRICS = ("er", "top1", "valueMse")


class PhaseReportError(RuntimeError):
    """Rapor uretilemediginde firlatilir."""


def load_eval(path: Path) -> dict[str, Any]:
    """Tek bir ``eval_*.json`` dosyasini okur ve dogrular."""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    for key in ("positions", "top1", "valueMse"):
        if key not in data:
            raise PhaseReportError("%s: %r eksik" % (path, key))
    if not data.get("positions"):
        raise PhaseReportError("%s: pozisyon sayisi sifir" % (path,))
    return data


def _mean(values: list[float]) -> float | None:
    clean = [float(v) for v in values if v is not None]
    return sum(clean) / len(clean) if clean else None


def _stdev(values: list[float]) -> float | None:
    clean = [float(v) for v in values if v is not None]
    if len(clean) < 2:
        return None
    mean = sum(clean) / len(clean)
    var = sum((v - mean) ** 2 for v in clean) / (len(clean) - 1)
    return var ** 0.5


def collect(runs: Path) -> dict[str, dict[str, dict[str, Any]]]:
    """``runs/f815_<kosu>/seed<N>/eval_<grup>.json`` dosyalarini toplar.

    Donus: ``{kosu: {grup: olcum}}``. Ayni grup icin birden fazla tohum
    varsa metrikler **tohum ortalamasi** olarak raporlanir; tek bir tohumu
    secmek karsilastirmayi sansa baglar. Tohum sayisi ve ER standart
    sapmasi ``seeds`` / ``erStd`` alanlarinda tutulur.
    """
    runs = Path(runs)
    if not runs.is_dir():
        raise PhaseReportError("kosu dizini yok: %s" % (runs,))
    out: dict[str, dict[str, dict[str, Any]]] = {}
    for run_dir in sorted(runs.glob("f815_*")):
        if not run_dir.is_dir():
            continue
        name = run_dir.name[len("f815_") :]
        per_group: dict[str, dict[str, Any]] = {}
        for group in GROUPS:
            samples: list[dict[str, Any]] = []
            for seed_dir in sorted(run_dir.glob("seed*")):
                path = seed_dir / ("eval_%s.json" % (group,))
                if not path.exists():
                    continue
                data = load_eval(path)
                data["seed"] = seed_dir.name
                data["path"] = str(path)
                samples.append(data)
            if not samples:
                continue
            merged: dict[str, Any] = {
                "positions": int(samples[0]["positions"]),
                "seeds": [s["seed"] for s in samples],
                "paths": [s["path"] for s in samples],
            }
            for metric in METRICS:
                values = [s.get(metric) for s in samples]
                merged[metric] = _mean(values)
                merged[metric + "Std"] = _stdev(values)
            merged["erPositions"] = int(samples[0].get("erPositions") or 0)
            per_group[group] = merged
        if per_group:
            out[name] = per_group
    if not out:
        raise PhaseReportError("hicbir eval_*.json bulunamadi: %s" % (runs,))
    return out


def compare(
    control: dict[str, dict[str, Any]],
    expert: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    """Iki kosuyu grup bazinda karsilastirir; ER farki isaretli raporlanir."""
    rows: dict[str, Any] = {}
    for group in GROUPS:
        base = control.get(group)
        cand = expert.get(group)
        if base is None or cand is None:
            continue
        row: dict[str, Any] = {
            "positions": int(cand["positions"]),
            "control": {m: base.get(m) for m in METRICS},
            "expert": {m: cand.get(m) for m in METRICS},
            "controlSeeds": list(base.get("seeds") or []),
            "expertSeeds": list(cand.get("seeds") or []),
            "expertErStd": cand.get("erStd"),
        }
        for metric in METRICS:
            a = base.get(metric)
            b = cand.get(metric)
            if a is None or b is None:
                row["delta" + metric[0].upper() + metric[1:]] = None
                continue
            row["delta" + metric[0].upper() + metric[1:]] = float(b) - float(a)
        er_a = base.get("er")
        er_b = cand.get("er")
        if er_a and er_b is not None:
            row["erRatio"] = float(er_b) / float(er_a)
        rows[group] = row
    return rows


def verdict(rows: dict[str, Any], *, min_gain: float = 0.01) -> dict[str, Any]:
    """Her grup icin "uzman kazandi mi" karari.

    ``min_gain`` ER'de en az bu oran kadar iyilesme ister; altinda kalan
    fark gurultu sayilir ve taban ag korunur.
    """
    decisions: dict[str, str] = {}
    for group, row in rows.items():
        ratio = row.get("erRatio")
        if ratio is None:
            decisions[group] = "olculemedi"
        elif ratio <= 1.0 - min_gain:
            decisions[group] = "uzman"
        else:
            decisions[group] = "taban"
    return {
        "minGain": min_gain,
        "decisions": decisions,
        "route": sorted(g for g, d in decisions.items() if d == "uzman"),
    }


def render_markdown(report: dict[str, Any]) -> str:
    """Raporu markdown tablosuna cevirir."""
    lines = [
        "# F8-15 — Faz uzmanlari olcumu",
        "",
        "Kontrol: tum egitim kumesi (`all.npz`). Uzmanlar ayni kumenin faz",
        "filtrelenmis hali. Olcum her zaman `val_<grup>.npz` uzerinde.",
        "",
        "| Grup | Pozisyon | Kontrol ER | Uzman ER | ER orani | Kontrol top-1 | Uzman top-1 | Tohum | Karar |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    decisions = report.get("verdict", {}).get("decisions", {})
    for group in GROUPS:
        row = report["comparison"].get(group)
        if row is None:
            continue
        ratio = row.get("erRatio")
        lines.append(
            "| %s | %d | %.6f | %.6f | %s | %.4f | %.4f | %d | %s |"
            % (
                group,
                row["positions"],
                row["control"]["er"] or 0.0,
                row["expert"]["er"] or 0.0,
                "-" if ratio is None else "%.4f" % (ratio,),
                row["control"]["top1"] or 0.0,
                row["expert"]["top1"] or 0.0,
                len(row.get("expertSeeds") or []),
                decisions.get(group, "-"),
            )
        )
    lines.append("")
    route = report.get("verdict", {}).get("route") or []
    lines.append(
        "Yonlendirme: %s"
        % (", ".join(route) if route else "yok (taban ag korunur)",)
    )
    return "\n".join(lines) + "\n"


def build_report(runs: Path, *, control: str = "control", min_gain: float = 0.01) -> dict[str, Any]:
    """Tum kosulari toplayip kontrolle karsilastiran raporu uretir."""
    collected = collect(runs)
    if control not in collected:
        raise PhaseReportError("kontrol kosusu yok: %r" % (control,))
    base = collected[control]
    experts: dict[str, Any] = {}
    merged: dict[str, Any] = {}
    for name, per_group in collected.items():
        if name == control:
            continue
        rows = compare(base, per_group)
        if not rows:
            continue
        experts[name] = rows
        for group, row in rows.items():
            merged.setdefault(group, row)
    if not merged:
        raise PhaseReportError("karsilastirilacak uzman kosusu yok")
    return {
        "version": PHASE_REPORT_VERSION,
        "control": control,
        "runs": sorted(collected),
        "comparison": merged,
        "experts": experts,
        "verdict": verdict(merged, min_gain=min_gain),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="F8-15 faz uzmani raporu")
    parser.add_argument("--runs", type=Path, default=DEFAULT_RUNS)
    parser.add_argument("--control", default="control")
    parser.add_argument("--min-gain", type=float, default=0.01)
    parser.add_argument("--json", type=Path, default=DEFAULT_JSON)
    parser.add_argument("--md", type=Path, default=DEFAULT_MD)
    args = parser.parse_args(argv)

    report = build_report(args.runs, control=args.control, min_gain=args.min_gain)
    args.json.parent.mkdir(parents=True, exist_ok=True)
    args.json.write_text(
        json.dumps(report, indent=2, sort_keys=True, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    args.md.write_text(render_markdown(report), encoding="utf-8")
    print(render_markdown(report))
    return 0


if __name__ == "__main__":
    sys.exit(main())
