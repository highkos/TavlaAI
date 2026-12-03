"""F8-14 -- acilis olcumu ve raporu (adim 9).

Neden ayri bir olcum betigi: acilis korpusu **skor baglamli** etiketler tasir;
``gnubg_hint.measure`` her pozisyon icin gnubg'yi yeniden calistirir ve skor
baglamini bilmez. Burada hakem **korpusun kendisidir** (etiketler zaten skor
duyarli gnubg ``hint`` ciktisidir), boylece olcum hem bedava hem de dogru
baglamda olur.

Olculen buyuklukler:

``top1``
    Modelin sectigi hamle gnubg'nin en iyi hamlesi mi?
``er``
    Secilen hamlenin gnubg equity'si ile en iyi equity arasindaki fark
    (yalnizca etiketli adaylar uzerinden; etiketsiz aday **maskelenir**).
``coverage``
    Etiketli aday orani (gnubg ``hint`` en fazla 10 hamle basar).

Kirilimlar: skor baglami, plan, ply ve plan cifti.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Sequence

import numpy as np

import gnubg_er
import opening_book as OB
import opening_corpus as OC
import opening_gate as OG
import opening_plan as OP
import train_opening_v2 as TR

#: Rapor semasi surumu.
REPORT_VERSION = 1

#: Varsayilan cikti.
DEFAULT_OUT = "ml/artifacts/opening_report_v2.md"

#: Varsayilan JSON ozeti.
DEFAULT_JSON = "ml/artifacts/opening_report_v2.json"


class OpeningReportError(RuntimeError):
    """Olcum hatasi."""


# ----------------------------------------------------------------------
# Skorlama
# ----------------------------------------------------------------------


def score_dataset(
    dataset: TR.OpeningDataset, scorer: Any
) -> np.ndarray:
    """Her pozisyon icin modelin sectigi aday indeksini dondurur."""
    chosen = np.zeros(len(dataset), dtype=np.int64)
    for i in range(len(dataset)):
        block = dataset.candidates(i)
        logits = np.asarray(scorer.logits(block.tolist()), dtype=np.float64)
        if logits.shape[0] != block.shape[0]:
            raise OpeningReportError(
                "skorlayici %d aday icin %d logit dondurdu"
                % (block.shape[0], logits.shape[0])
            )
        chosen[i] = int(np.argmax(logits))
    return chosen


def evaluate(
    dataset: TR.OpeningDataset,
    chosen: np.ndarray,
    equities: Sequence[Sequence[float | None]],
) -> dict[str, np.ndarray]:
    """Pozisyon basina kayip/eslesme/gecerlilik dizilerini uretir."""
    n = len(dataset)
    if len(equities) != n:
        raise OpeningReportError(
            "equity listesi uzunlugu (%d) veri kumesiyle (%d) uyusmuyor"
            % (len(equities), n)
        )
    loss = np.full(n, np.nan, dtype=np.float64)
    hit = np.zeros(n, dtype=bool)
    valid = np.zeros(n, dtype=bool)
    for i in range(n):
        row = equities[i]
        known = [j for j, e in enumerate(row) if e is not None]
        if not known:
            continue
        best = max(known, key=lambda j: row[j])
        pick = int(chosen[i])
        if pick >= len(row) or row[pick] is None:
            # Etiketsiz aday secildi: kayip **maskelenir** (negatif sayilmaz).
            continue
        valid[i] = True
        hit[i] = pick == best
        loss[i] = float(row[best]) - float(row[pick])
    return {"loss": loss, "hit": hit, "valid": valid}


def _group_stats(
    loss: np.ndarray, hit: np.ndarray, valid: np.ndarray, keys: np.ndarray
) -> dict[str, dict[str, float]]:
    out: dict[str, dict[str, float]] = {}
    for key in sorted({str(k) for k in keys}):
        mask = np.asarray([str(k) == key for k in keys]) & valid
        count = int(mask.sum())
        if count == 0:
            out[key] = {"count": 0, "er": float("nan"), "top1": float("nan")}
            continue
        out[key] = {
            "count": count,
            "er": float(np.mean(loss[mask])),
            "top1": float(np.mean(hit[mask])),
        }
    return out


def summarize(
    dataset: TR.OpeningDataset,
    result: dict[str, np.ndarray],
    *,
    contexts: Sequence[str],
) -> dict[str, Any]:
    """Tek bir modelin ozetini ve kirilimlarini uretir."""
    loss, hit, valid = result["loss"], result["hit"], result["valid"]
    count = int(valid.sum())
    context_names = np.asarray([contexts[int(c)] for c in dataset.context])
    plan_names = np.asarray([OP.PLANS[int(p)] for p in dataset.plan])
    pair_names = np.asarray(
        [
            "%s/%s" % (OP.PLANS[int(p)], OP.PLANS[int(o)])
            for p, o in zip(dataset.plan, dataset.opponent_plan)
        ]
    )
    return {
        "positions": int(len(dataset)),
        "covered": count,
        "coverage": (count / len(dataset)) if len(dataset) else 0.0,
        "er": float(np.mean(loss[valid])) if count else float("nan"),
        "top1": float(np.mean(hit[valid])) if count else float("nan"),
        "byContext": _group_stats(loss, hit, valid, context_names),
        "byPlan": _group_stats(loss, hit, valid, plan_names),
        "byPly": _group_stats(loss, hit, valid, dataset.ply.astype(str)),
        "byPair": _group_stats(loss, hit, valid, pair_names),
    }


# ----------------------------------------------------------------------
# Rapor
# ----------------------------------------------------------------------


def _fmt(value: float, digits: int = 4) -> str:
    if value is None or not np.isfinite(value):
        return "-"
    return ("%." + str(digits) + "f") % value


def _table(title: str, rows: dict[str, dict[str, float]]) -> list[str]:
    lines = ["### %s" % title, "", "| Grup | n | ER | top-1 |", "|---|---|---|---|"]
    for key, stats in rows.items():
        lines.append(
            "| %s | %d | %s | %s |"
            % (key, int(stats["count"]), _fmt(stats["er"]), _fmt(stats["top1"]))
        )
    lines.append("")
    return lines


def render_markdown(report: dict[str, Any]) -> str:
    lines = [
        "# F8-14 -- Acilis agi olcumu",
        "",
        "| Alan | Deger |",
        "|---|---|",
        "| Korpus | `%s` |" % report["corpus"],
        "| Pozisyon | %d |" % report["positions"],
        "| Skor baglami | %d |" % len(report["contexts"]),
        "| Hakem | gnubg `hint`, %d-ply, skor duyarli |" % report["labelPlies"],
        "",
        "## Modeller",
        "",
        "| Model | Kapsama | ER | top-1 |",
        "|---|---|---|---|",
    ]
    for name, summary in report["models"].items():
        lines.append(
            "| %s | %.1f%% (%d/%d) | **%s** | %s |"
            % (
                name,
               100.0 * summary["coverage"],
               summary["covered"],
               summary["positions"],
               _fmt(summary["er"]),
               _fmt(summary["top1"]),
            )
        )
    lines.append("")

    if report.get("holdoutSeed") is not None:
        lines.extend(
            [
                "## Held-out (egitimin gormedigi %d%%; tohum %d)"
                % (round(100 * report["valFraction"]), report["holdoutSeed"]),
                "",
                "| Model | Kapsama | ER | top-1 |",
                "|---|---|---|---|",
            ]
        )
        for name, summary in report["models"].items():
            hold = summary.get("holdout")
            if not hold:
                continue
            lines.append(
                "| %s | %.1f%% (%d/%d) | **%s** | %s |"
                % (
                    name,
                    100.0 * hold["coverage"],
                    hold["covered"],
                    hold["positions"],
                    _fmt(hold["er"]),
                    _fmt(hold["top1"]),
                )
            )
        lines.append("")

    for name, summary in report["models"].items():
        lines.append("## %s" % name)
        lines.append("")
        lines.extend(_table("Skor baglamina gore", summary["byContext"]))
        lines.extend(_table("Plana gore", summary["byPlan"]))
        lines.extend(_table("Ply'a gore", summary["byPly"]))

    if report.get("book"):
        book = report["book"]
        lines.extend(
            [
                "## Acilis kitabi",
                "",
                "| Alan | Deger |",
                "|---|---|",
                "| Giris | %d |" % book["entries"],
                "| Kapsanan | %d/%d |" % (book["covered"], book["eligible"]),
                "| Oran | %.1f%% |" % (100.0 * book["rate"]),
                "",
            ]
        )

    if report.get("gate"):
        gate = report["gate"]
        lines.extend(
            [
                "## Kapi",
                "",
                "| Alan | Deger |",
                "|---|---|",
                "| Kitap ply | < %d |" % gate["bookPlies"],
                "| Ag ply | %d - %d |" % (gate["bookPlies"], gate["openingPlies"] - 1),
                "| Taban ply | >= %d |" % gate["openingPlies"],
                "",
            ]
        )

    if report.get("notes"):
        lines.append("## Notlar")
        lines.append("")
        for note in report["notes"]:
            lines.append("- %s" % note)
        lines.append("")
    return "\n".join(lines)


def holdout_indices(
    dataset: TR.OpeningDataset, *, seed: int, val_fraction: float = 0.2
) -> np.ndarray:
    """``train_opening``in dogrulama bolmesini **birebir** yeniden uretir.

    Egitim ``rng = np.random.default_rng(seed)`` + ``rng.permutation(n)``
    kullanir; ayni tohum ayni bolmeyi verir. Boylece rapor, egitimin hic
    gormedigi pozisyonlari olcer (sizinti yok).
    """
    rng = np.random.default_rng(int(seed))
    order = rng.permutation(len(dataset))
    n_val = int(round(len(dataset) * val_fraction))
    if n_val == 0:
        return np.zeros(0, dtype=np.int64)
    return np.sort(order[:n_val])


def build_report(
    corpus: dict[str, Any],
    *,
    models: dict[str, Any],
    book: OB.OpeningBook | None = None,
    notes: Sequence[str] = (),
    holdout_seed: int | None = None,
    val_fraction: float = 0.2,
) -> dict[str, Any]:
    """Korpus + skorlayicilar -> rapor sozlugu."""
    contexts = [c["name"] for c in corpus.get("contexts") or []]
    dataset = TR.build_dataset(corpus)
    summaries: dict[str, Any] = {}
    # ``build_dataset`` pozisyonlari **ayni sirada** gezdigi icin equity
    # satirlari da ayni sirada yeniden kurulur.
    equities = _dataset_equities(corpus, contexts)
    holdout = (
        None
        if holdout_seed is None
        else holdout_indices(dataset, seed=holdout_seed, val_fraction=val_fraction)
    )
    for name, scorer in models.items():
        chosen = score_dataset(dataset, scorer)
        result = evaluate(dataset, chosen, equities)
        summaries[name] = summarize(dataset, result, contexts=contexts)
        if holdout is not None and holdout.size:
            mask = np.zeros(len(dataset), dtype=bool)
            mask[holdout] = True
            sub = dataset.subset(mask)
            sub_equities = [equities[int(i)] for i in holdout]
            sub_result = evaluate(sub, chosen[holdout], sub_equities)
            summaries[name]["holdout"] = summarize(sub, sub_result, contexts=contexts)

    report: dict[str, Any] = {
        "version": REPORT_VERSION,
        "corpus": corpus.get("source", "opening_corpus_v2.json"),
        "positions": int(corpus.get("positionCount", 0)),
        "contexts": contexts,
        "labelPlies": int(corpus.get("labelPlies", 0)),
        "models": summaries,
        "notes": list(notes),
        "holdoutSeed": None if holdout_seed is None else int(holdout_seed),
        "valFraction": float(val_fraction),
    }
    if book is not None:
        report["book"] = OB.book_coverage(book, corpus)
    report["gate"] = OG.OpeningGate(book=book).to_dict()
    return report


def _dataset_equities(
    corpus: dict[str, Any], contexts: Sequence[str]
) -> list[list[float | None]]:
    """``build_dataset`` ile **ayni sirada** equity satirlarini uretir."""
    rows: list[list[float | None]] = []
    for position in corpus.get("positions") or []:
        candidates = position.get("candidates") or []
        if not candidates:
            continue
        for name in contexts:
            label = (position.get("labels") or {}).get(name)
            if not label or label.get("mappingFailures"):
                continue
            best_index = int(label.get("bestIndex", -1))
            if not 0 <= best_index < len(candidates):
                continue
            if label.get("bestEquity") is None:
                continue
            rows.append(list(label.get("equities") or []))
    return rows


# ----------------------------------------------------------------------
# CLI
# ----------------------------------------------------------------------


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="F8-14 acilis olcumu")
    parser.add_argument("--corpus", default=TR.DEFAULT_CORPUS)
    parser.add_argument("--model", action="append", default=[],
                        help="ad=yonn yolu (birden fazla verilebilir)")
    parser.add_argument("--book", default=None)
    parser.add_argument("--holdout-seed", type=int, default=None,
                        help="egitimin dogrulama bolmesini yeniden uret (sizintisiz olcum)")
    parser.add_argument("--val-fraction", type=float, default=0.2)
    parser.add_argument("--out", default=DEFAULT_OUT)
    parser.add_argument("--json", default=DEFAULT_JSON)
    args = parser.parse_args(argv)

    corpus = json.loads(Path(args.corpus).read_text(encoding="utf-8"))
    models: dict[str, Any] = {}
    for spec in args.model:
        if "=" not in spec:
            print("--model ad=yonn biciminde olmali: %r" % spec, file=sys.stderr)
            return 2
        name, path = spec.split("=", 1)
        models[name] = gnubg_er.OnnxScorer(Path(path))
    if not models:
        print("en az bir --model gerekli", file=sys.stderr)
        return 2

    book = OB.OpeningBook.load(args.book) if args.book else OB.build_book(corpus)
    report = build_report(
        corpus,
        models=models,
        book=book,
        holdout_seed=args.holdout_seed,
        val_fraction=args.val_fraction,
    )
    Path(args.json).write_text(json.dumps(report, indent=1), encoding="utf-8")
    Path(args.out).write_text(render_markdown(report), encoding="utf-8")
    print("rapor: %s" % args.out)
    for name, summary in report["models"].items():
        print(
            "  %-12s ER=%s top1=%s kapsama=%.1f%%"
            % (name, _fmt(summary["er"]), _fmt(summary["top1"]), 100.0 * summary["coverage"])
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
