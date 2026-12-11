"""F8-41: DAgger sonrasi kalan hatanin nerede oldugu.

F8-39 kaymanin surucusunun oyun derinligi oldugunu gosterdi (ply medyani
48 vs 26, pip >= 160 payi %25,5 vs %11,3). Bu betik ayni soruyu DAgger
sonrasi icin sorar: kalan hata hala derin/uzun oyunlarda mi toplaniyor,
yoksa duzeldi mi? Cevap tur 2'nin ise yarayip yaramayacagini belirler.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import gnubg_er  # noqa: E402

PLY_BUCKETS = ((0, 20), (20, 40), (40, 60), (60, 90), (90, 10 ** 6))
PIP_BUCKETS = ((0, 60), (60, 100), (100, 140), (140, 180), (180, 10 ** 6))


def _load(path: Path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _bucket(value: int, buckets) -> str:
    for lo, hi in buckets:
        if lo <= value < hi:
            return "%d-%d" % (lo, hi) if hi < 10 ** 6 else "%d+" % lo
    return "?"


def _profile(cases, losses, key, buckets) -> dict:
    acc = {}
    for case, loss in zip(cases, losses):
        b = _bucket(key(case), buckets)
        slot = acc.setdefault(b, {"count": 0, "sum": 0.0, "nonzero": 0})
        slot["count"] += 1
        slot["sum"] += loss
        if loss > 0:
            slot["nonzero"] += 1
    total = sum(s["sum"] for s in acc.values()) or 1.0
    out = {}
    for b in sorted(acc, key=lambda x: int(x.split("-")[0].rstrip("+"))):
        s = acc[b]
        out[b] = {
            "count": s["count"],
            "mean": round(s["sum"] / s["count"], 6),
            "nonzeroRate": round(s["nonzero"] / s["count"], 4),
            "lossShare": round(s["sum"] / total, 4),
        }
    return out


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="F8-41 kalan hata profili")
    p.add_argument("--selfplay", required=True)
    p.add_argument("--er", nargs=2, action="append", required=True,
                   metavar=("LABEL", "PATH"))
    p.add_argument("--top", type=int, default=10)
    p.add_argument("--out", required=True)
    args = p.parse_args(argv)

    cases = {c["name"]: c for c in _load(Path(args.selfplay))["cases"]}
    report = {"profiles": {}, "top": {}}

    for label, path in args.er:
        d = _load(Path(path))
        rows = []
        for entry in d["perCase"]:
            case = cases.get(entry["name"])
            if case is None:
                continue
            board = case["board"]
            turn = int(case["turn"])
            pip = (gnubg_er.pip_count(board, turn)
                   + gnubg_er.pip_count(board, -turn))
            rows.append({
                "name": entry["name"],
                "phase": entry["phase"],
                "loss": entry["loss"],
                "ply": int(case["ply"]),
                "pip": pip,
            })
        ordered = [r for r in rows]
        report["profiles"][label] = {
            "caseCount": len(rows),
            "mean": round(sum(r["loss"] for r in rows) / len(rows), 6),
            "nonzeroRate": round(
                sum(1 for r in rows if r["loss"] > 0) / len(rows), 4),
            "byPly": _profile(ordered, [r["loss"] for r in ordered],
                              lambda c: c["ply"], PLY_BUCKETS),
            "byPip": _profile(ordered, [r["loss"] for r in ordered],
                              lambda c: c["pip"], PIP_BUCKETS),
        }
        worst = sorted(rows, key=lambda r: -r["loss"])[: args.top]
        report["top"][label] = worst

    Path(args.out).write_text(json.dumps(report, indent=2, sort_keys=True),
                              encoding="utf-8")
    print(json.dumps(report, indent=1, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())