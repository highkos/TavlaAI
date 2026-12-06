"""F8-23 -- iki ppg kolunu karsilastirir (kollar arasi eslesmis fark).

`vs_gnubg.py` her cift icin **skor** yazar. Iki kol da ayni `seed` ile
kosuldugunda ayni zar dizisini gorur, bu yuzden ciftler kollar arasinda
eslesir. Iki ag hamlelerin cogunda anlasirsa oyun ayni gider ve fark
tam olarak sifir olur; bu degiskenligi buyuk olcude dusurur.

Bu modul **karar kurali degildir**. On-kayitli kural `PHASES.md` bolum 75'te:
kol basina ppg ve %95 GA. Buradaki eslesmis test yalnizca yon gosterir.

Kullanim::

    python f823_ppg_compare.py --control ml/runs/f823/f821s0_search1.jsonl \
        --treatment ml/runs/f823/f822s0_search1.jsonl \
        --out ml/artifacts/f823_ppg_compare.json \
        --md ml/artifacts/f823_ppg_compare.md
"""

from __future__ import annotations

import argparse
import io
import json
import math
from pathlib import Path
from typing import Any, Sequence

import numpy as np

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parent

REPORT_VERSION = 1
BOOTSTRAP_RESAMPLES = 20000
BOOTSTRAP_SEED = 20261125
ALPHA = 0.05


class CompareError(RuntimeError):
    """Karsilastirma yapilamaz."""


def load_pairs(path: str | Path) -> dict[int, list[float]]:
    """Denetim noktasini okur: cift numarasi -> iki oyunun skoru."""
    path = Path(path)
    if not path.exists():
        raise CompareError("denetim noktasi yok: %s" % path)
    pairs: dict[int, list[float]] = {}
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if not line:
                continue
            try:
                record = json.loads(line)
            except json.JSONDecodeError:
                # Yarim yazilmis son satir: yeniden oynanacak, atla.
                continue
            pairs[int(record["pair"])] = [float(v) for v in record["scores"]]
    if not pairs:
        raise CompareError("denetim noktasi bos: %s" % path)
    return pairs


def _bootstrap_ci(values: np.ndarray, resamples: int, seed: int) -> tuple[float, float]:
    if values.size == 0:
        return float("nan"), float("nan")
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, values.size, size=(resamples, values.size))
    means = values[idx].mean(axis=1)
    return float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5))


def arm_summary(pairs: dict[int, list[float]], *, resamples: int, seed: int) -> dict[str, Any]:
    """Bir kolun ppg ozeti (oyun basina puan)."""
    games = [score for pair in sorted(pairs) for score in pairs[pair]]
    values = np.asarray(games, dtype=float)
    low, high = _bootstrap_ci(values, resamples, seed)
    return {
        "pairs": len(pairs),
        "games": int(values.size),
        "ppg": float(values.mean()),
        "ppgCiLow": low,
        "ppgCiHigh": high,
        "ppgStdError": float(values.std(ddof=1) / math.sqrt(values.size)) if values.size > 1 else float("nan"),
        "winRate": float((values > 0).mean()),
    }


def paired_compare(
    control: dict[int, list[float]],
    treatment: dict[int, list[float]],
    *,
    resamples: int = BOOTSTRAP_RESAMPLES,
    seed: int = BOOTSTRAP_SEED,
) -> dict[str, Any]:
    """Ortak ciftler uzerinde eslesmis fark: `d_i = sum(treatment) - sum(control)`."""
    common = sorted(set(control) & set(treatment))
    if len(common) < 2:
        raise CompareError("ortak cift sayisi yetersiz: %d" % len(common))
    diffs = np.asarray(
        [sum(treatment[i]) - sum(control[i]) for i in common], dtype=float
    )
    low, high = _bootstrap_ci(diffs, resamples, seed)
    identical = int(np.count_nonzero(diffs == 0.0))
    return {
        "pairs": len(common),
        "games": 2 * len(common),
        "diffMean": float(diffs.mean()),
        "diffCiLow": low,
        "diffCiHigh": high,
        "diffStdError": float(diffs.std(ddof=1) / math.sqrt(diffs.size)),
        "identicalPairs": identical,
        "identicalRate": float(identical / len(common)),
        "significant": bool(low > 0.0 or high < 0.0),
        "resamples": int(resamples),
        "alpha": ALPHA,
    }


def build_report(
    control_path: str | Path,
    treatment_path: str | Path,
    *,
    resamples: int = BOOTSTRAP_RESAMPLES,
    seed: int = BOOTSTRAP_SEED,
) -> dict[str, Any]:
    control = load_pairs(control_path)
    treatment = load_pairs(treatment_path)
    return {
        "reportVersion": REPORT_VERSION,
        "control": {"path": str(control_path), **arm_summary(control, resamples=resamples, seed=seed)},
        "treatment": {"path": str(treatment_path), **arm_summary(treatment, resamples=resamples, seed=seed)},
        "paired": paired_compare(control, treatment, resamples=resamples, seed=seed),
    }


def _fmt(value: float, digits: int = 4) -> str:
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return "n/a"
    return ("%." + str(digits) + "f") % value


def render_markdown(report: dict[str, Any]) -> str:
    control = report["control"]
    treatment = report["treatment"]
    paired = report["paired"]
    lines: list[str] = []
    lines.append("# F8-23 -- ppg karsilastirmasi (kollar arasi eslesmis)")
    lines.append("")
    lines.append("On-kayitli karar kurali `PHASES.md` bolum 75'tedir: kol basina ppg")
    lines.append("ve %95 GA. Asagidaki eslesmis test **karar kurali degildir**,")
    lines.append("yalnizca yon gosterir.")
    lines.append("")
    lines.append("## Kollar")
    lines.append("")
    lines.append("| Kol | Cift | Oyun | ppg | %95 GA | SE | Kazanma |")
    lines.append("|---|---|---|---|---|---|---|")
    for name, arm in (("control", control), ("treatment", treatment)):
        lines.append(
            "| %s | %d | %d | %s | [%s; %s] | %s | %s |"
            % (
                name,
                arm["pairs"],
                arm["games"],
                _fmt(arm["ppg"]),
                _fmt(arm["ppgCiLow"]),
                _fmt(arm["ppgCiHigh"]),
                _fmt(arm["ppgStdError"]),
                _fmt(arm["winRate"], 3),
            )
        )
    lines.append("")
    lines.append("## Eslesmis fark (treatment - control)")
    lines.append("")
    lines.append("| Alan | Deger |")
    lines.append("|---|---|")
    lines.append("| Ortak cift | %d |" % paired["pairs"])
    lines.append("| Fark | %s |" % _fmt(paired["diffMean"]))
    lines.append("| %%95 GA | [%s; %s] |" % (_fmt(paired["diffCiLow"]), _fmt(paired["diffCiHigh"])))
    lines.append("| SE | %s |" % _fmt(paired["diffStdError"]))
    lines.append("| Ayni skorlu cift | %d (%s) |" % (paired["identicalPairs"], _fmt(paired["identicalRate"], 3)))
    lines.append("| Anlamli | %s |" % ("evet" if paired["significant"] else "hayir"))
    lines.append("")
    lines.append("## Sonuc")
    lines.append("")
    if paired["significant"]:
        direction = "tedavi lehine" if paired["diffMean"] > 0 else "tedavi aleyhine"
        lines.append("Eslesmis fark anlamli ve **%s**." % direction)
    else:
        lines.append("Eslesmis fark anlamli degil; %95 GA sifiri iceriyor.")
    lines.append("")
    lines.append(
        "Ayni skorlu cift orani %s: iki ag ayni zarda ayni oyunu oynama"
        % _fmt(paired["identicalRate"], 3)
    )
    lines.append("egiliminde oldugu olcude eslesmis testin gucu artar.")
    lines.append("")
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="F8-23 ppg karsilastirmasi")
    parser.add_argument("--control", required=True, help="kontrol kolunun .jsonl denetim noktasi")
    parser.add_argument("--treatment", required=True, help="tedavi kolunun .jsonl denetim noktasi")
    parser.add_argument("--out", default="", help="JSON cikti yolu")
    parser.add_argument("--md", default="", help="Markdown cikti yolu")
    parser.add_argument("--resamples", type=int, default=BOOTSTRAP_RESAMPLES)
    parser.add_argument("--seed", type=int, default=BOOTSTRAP_SEED)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    report = build_report(
        args.control, args.treatment, resamples=args.resamples, seed=args.seed
    )
    text = json.dumps(report, indent=2, ensure_ascii=False) + "\n"
    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        io.open(args.out, "w", encoding="utf-8", newline="\n").write(text)
    else:
        print(text)
    if args.md:
        Path(args.md).parent.mkdir(parents=True, exist_ok=True)
        io.open(args.md, "w", encoding="utf-8", newline="\n").write(render_markdown(report))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
