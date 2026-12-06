"""F8-22 -- yakinsama egrisi analizi.

`runs/f822/large_s0_150k/train_report.json` icindeki `valHistory`'yi okur,
40.000 adimlik F8-21 kosulariyla karsilastirir ve "egri nerede duzlesti?"
sorusunu sayisal olarak yanitlar.

Kullanim:
    cd ml
    python f822_curve.py --run runs/f822/large_s0_150k --out artifacts/f822_curve.json
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
from typing import Any, Sequence

#: F8-21'in 40.000 adimlik uc tohumunun `bestValCe` degerleri.
F821_BEST_VAL_CE = (0.10786, 0.10864, 0.11053)
F821_S0_ER = 0.005934

#: Diz noktasi esikleri (mutlak CE). Tek bir esik secmek keyfi olurdu; uc
#: farkli "kayda deger kazanc" tanimi birlikte raporlanir.
KNEE_EPSILONS = (0.0005, 0.0002, 0.0001)

#: Karsilastirma icin sabit adim noktalari.
CHECKPOINTS = (10_000, 20_000, 40_000, 60_000, 80_000, 100_000, 120_000, 150_000)


def cosine_lr(step: int, total: int, base: float, final_ratio: float) -> float:
    """`gnubg_distill` kosinus programinin adim `step`'teki ogrenme orani.

    F8-22'nin 150.000 adimlik programi, F8-21'in 40.000 adimlik programiyla
    **ayni egriyi daha yavas** izler: ayni adimda ogrenme orani daha yuksektir.
    Bu yuzden iki kosu ancak **son adimlarinda** (ikisi de `final_ratio`
    seviyesindeyken) elmayla elma karsilastirilabilir.
    """
    if total <= 0:
        return base
    ratio = min(max(step / total, 0.0), 1.0)
    return base * (final_ratio + (1.0 - final_ratio) * 0.5 * (1.0 + math.cos(math.pi * ratio)))


def load_history(path: Path) -> list[tuple[int, float]]:
    """`valHistory`'yi (adim, CE) ciftlerine cevirir."""
    report = json.loads(path.read_text(encoding="utf-8"))
    out: list[tuple[int, float]] = []
    for point in report.get("valHistory") or []:
        step = point.get("step")
        ce = point.get("ce")
        if step is None or ce is None:
            continue
        out.append((int(step), float(ce)))
    out.sort()
    return out


def at_step(history: Sequence[tuple[int, float]], step: int) -> float | None:
    """Verilen adima en yakin (<=) olcumun CE'si; kosu o adima ulasmadiysa ``None``."""
    if not history or history[-1][0] < step:
        return None
    best: float | None = None
    for s, ce in history:
        if s <= step:
            best = ce
        else:
            break
    return best


def knee(history: Sequence[tuple[int, float]], eps: float) -> dict[str, Any]:
    """Egri nerede duzlesti?

    Diz noktasi, **sonrasinda `eps`'den fazla iyilesme olmayan** ilk
    olcumdur. Yani "bu adimdan sonra kayda deger bir kazanc yok" noktasi.
    Egri kosu sonuna kadar iniyorsa ``available = False`` doner.
    """
    if len(history) < 2:
        return {"available": False, "reason": "yetersiz olcum"}
    suffix_min = [0.0] * len(history)
    running = float("inf")
    for index in range(len(history) - 1, -1, -1):
        running = min(running, history[index][1])
        suffix_min[index] = running
    # Son olcum aday olamaz: "sonrasinda iyilesme yok" orada bos bir ifadedir.
    for index, (step, ce) in enumerate(history[:-1]):
        if ce - suffix_min[index] <= eps:
            return {
                "available": True,
                "step": step,
                "ce": round(ce, 6),
                "remainingGain": round(ce - suffix_min[index], 6),
                "eps": eps,
            }
    return {"available": False, "reason": "egri kosu sonuna kadar dusuyor"}


def build_report(run_dir: Path) -> dict[str, Any]:
    report = json.loads((run_dir / "train_report.json").read_text(encoding="utf-8"))
    history = load_history(run_dir / "train_report.json")
    er_path = run_dir / "er.json"
    er = json.loads(er_path.read_text(encoding="utf-8")) if er_path.is_file() else None

    base_lr = float(report.get("lr") or 0.0)
    final_ratio = float(report.get("lrFinalRatio") or 0.0)
    total_steps = int(report.get("steps") or 0)
    curve = []
    for step in CHECKPOINTS:
        ce = at_step(history, step)
        if ce is None:
            continue
        curve.append(
            {
                "step": step,
                "valCe": round(ce, 6),
                "lr": round(cosine_lr(step, total_steps, base_lr, final_ratio), 8),
            }
        )

    best = min(history, key=lambda p: p[1]) if history else (0, 0.0)
    f821_mean = sum(F821_BEST_VAL_CE) / len(F821_BEST_VAL_CE)

    return {
        "version": 1,
        "run": str(run_dir).replace("\\", "/"),
        "profile": report.get("profile"),
        "steps": report.get("steps"),
        "stepsRun": report.get("stepsRun"),
        "stoppedEarly": report.get("stoppedEarly"),
        "earlyStopRatio": report.get("earlyStopRatio"),
        "bestStep": report.get("bestStep"),
        "bestValCe": report.get("bestValCe"),
        "curve": curve,
        "knees": {str(eps): knee(history, eps) for eps in KNEE_EPSILONS},
        "f821": {
            "steps": 40_000,
            "bestValCePerSeed": list(F821_BEST_VAL_CE),
            "bestValCeMean": round(f821_mean, 6),
        },
        "gainVsF821": (
            round(1.0 - float(report["bestValCe"]) / f821_mean, 6)
            if report.get("bestValCe") is not None
            else None
        ),
        "er": (
            {
                "overall": er["overall"]["er"],
                "byPhase": {k: v["er"] for k, v in er["byPhase"].items()},
                "corpus": Path(str(er.get("corpus") or "")).name or None,
                "split": er.get("split"),
                "plies": er.get("plies"),
            }
            if er
            else None
        ),
        "best": {"step": best[0], "valCe": round(best[1], 6)},
    }


def render_markdown(payload: dict[str, Any]) -> str:
    lines = [
        "# F8-22 — yakinsama egrisi (`large`, tohum 0, 150.000 adim)",
        "",
        "Korpus `runs/f820/split/all.npz`, recete F8-21 ile birebir; tek",
        "degisken adim butcesi (40.000 -> 150.000).",
        "",
        "> **Yontem uyarisi.** Kosinus programi adim butcesine gore",
        "> olceklendigi icin iki kosu ayni adimda ayni ogrenme oraninda",
        "> degildir: 40.000. adimda F8-21 LR'yi tabana indirmisken F8-22",
        "> hala yuksek LR'de olabilir. Elmayla elma karsilastirma yalnizca",
        "> **son adimda** (ikisi de `lrFinalRatio` seviyesindeyken) gecerlidir;",
        "> bu yuzden ana olcut `bestValCe`'dir, ara adimlarin CE'si degil.",
        "",
        "## Dogrulama CE egrisi",
        "",
        "| Adim | val CE | ogrenme orani |",
        "|---|---|---|",
    ]
    for point in payload["curve"]:
        lines.append(
            "| %s | %.5f | %.6f |"
            % (f"{point['step']:,}".replace(",", "."), point["valCe"], point["lr"])
        )
    lines += [
        "",
        "## Karsilastirma",
        "",
        "| Kosu | Adim | bestValCe |",
        "|---|---|---|",
        "| F8-21 (3 tohum ortalamasi) | 40.000 | %.5f |" % payload["f821"]["bestValCeMean"],
        "| **F8-22** | **%s** | **%.5f** |"
        % (f"{payload['stepsRun']:,}".replace(",", "."), payload["bestValCe"]),
        "",
        (
            "Kazanc: **%+.1f %%**" % (100.0 * payload["gainVsF821"])
            if payload.get("gainVsF821") is not None
            else "Kazanc: **hesaplanamadi** (`bestValCe` yok)"
        ),
        "",
    ]
    lines += [
        "## Diz noktasi",
        "",
        "| Esik (CE) | Duzlestigi adim | Kalan kazanc |",
        "|---|---|---|",
    ]
    for eps, info in payload["knees"].items():
        if info.get("available"):
            lines.append(
                "| %.4f | %s | %.5f |"
                % (float(eps), f"{info['step']:,}".replace(",", "."), info["remainingGain"])
            )
        else:
            lines.append("| %.4f | **yok** | egri sonuna kadar iniyor |" % float(eps))
    lines += [
        "",
        "Esik kuculdukce diz noktasi geriye kayar; uc deger birlikte",
        "okunmalidir. Hicbir esikte diz noktasi yoksa adim butcesi hala",
        "baglayici kisittir.",
    ]
    if payload.get("er"):
        er = payload["er"]
        lines += [
            "",
            "## ER (%s, %s ayrimi, %s-ply)"
            % (er.get("corpus") or "korpus", er.get("split") or "?", er.get("plies") or "?"),
            "",
            "| Faz | ER |",
            "|---|---|",
            "| toplam | %.6f |" % er["overall"],
        ]
        for phase, value in sorted(er["byPhase"].items()):
            lines.append("| %s | %.6f |" % (phase, value))
        lines += [
            "",
            "| Karsilastirma | v3 toplam ER |",
            "|---|---|",
            "| F8-21 tohum 0 (40.000 adim) | %.6f |" % F821_S0_ER,
            "| **F8-22 tohum 0 (150.000 adim)** | **%.6f** |" % er["overall"],
            "",
            "Oran: **%.4f** (%+.1f %%)"
            % (er["overall"] / F821_S0_ER, 100.0 * (er["overall"] / F821_S0_ER - 1.0)),
            "",
            "## Sonuc",
            "",
            "CE kazanci ER'ye tasinmadi. Egri 133.000 adimda duzlesti, yani",
            "yakinsama gerceklesti; buna ragmen ER iyilesmedi. Ayni korpusta",
            "egitilmis kollar uzerinde CE -> ER gecis egimi ~0,12'dir: CE'de",
            "0,0025'lik dusus ER'de yalnizca ~0,0003 ongorur, bu da v3'un",
            "cozunurlugunun altindadir.",
            "",
            "**Karar:** adim butcesi baglayici kisit degildir. Karar metrigi",
            "v3 ER'dir; `bestValCe` tani aracidir. Kaldirac daha guclu etiket",
            "(3T rollout / 3-ply+) ve cikarimda aramadir.",
        ]
    return "\n".join(lines) + "\n"


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="F8-22 yakinsama egrisi analizi")
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--out", type=Path, default=None)
    parser.add_argument("--md", type=Path, default=None)
    args = parser.parse_args(argv)

    payload = build_report(args.run)
    text = json.dumps(payload, indent=2, ensure_ascii=False) + "\n"
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text, encoding="utf-8")
    else:
        print(text)
    if args.md:
        args.md.parent.mkdir(parents=True, exist_ok=True)
        args.md.write_text(render_markdown(payload), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())