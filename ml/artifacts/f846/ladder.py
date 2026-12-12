"""F8-46: egitim butcesi merdiveni -- P4 (200K) ve P5 (500K) val egirleri.

Tek degisken adim sayisi oldugu icin iki egri ayni adimlarda karsilastirilabilir.
Amac: (a) valCe'nin nerede dondugunu bulmak, (b) her ikiye katlamanin marjinal
kazancini olcmek, (c) 500K'nin 200K'ya gore ne kadar getirdigini saymak.
"""
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
ARMS = [
    ("P4", "ml/artifacts/f844/train_report_P4.json", 200000),
    ("P5", "ml/runs/f846/P5_gammon/train_report.json", 500000),
]


def load(path):
    with open(os.path.join(ROOT, path), encoding="utf-8") as fh:
        return json.load(fh)


def curve(report):
    return {int(h["step"]): h for h in report.get("valHistory") or []}


def main():
    reports = {}
    for name, path, steps in ARMS:
        full = os.path.join(ROOT, path)
        if not os.path.exists(full):
            print("%-3s EKSIK %s" % (name, path))
            continue
        reports[name] = (load(path), steps)

    print("=== ozet ===")
    for name, (rep, steps) in reports.items():
        print(
            "%-3s steps=%-7d bestStep=%-7d bestValCe=%.6f valCe=%.6f trainCe=%.6f "
            "valTop1=%.4f valValueMse=%.6f"
            % (
                name,
                rep.get("stepsRun", 0),
                rep.get("bestStep", 0),
                rep.get("bestValCe", 0.0),
                rep.get("valCe", 0.0),
                rep.get("trainCe", 0.0),
                rep.get("valTop1", 0.0),
                rep.get("valValueMse", 0.0),
            )
        )

    curves = {name: curve(rep) for name, (rep, _) in reports.items()}
    common = sorted(set.intersection(*[set(c) for c in curves.values()])) if len(curves) > 1 else []
    if common:
        print("\n=== ortak adimlarda valCe ===")
        print("%8s %10s %10s %10s" % ("step", "P4", "P5", "P5-P4"))
        for step in common:
            a = curves["P4"][step]["ce"]
            b = curves["P5"][step]["ce"]
            print("%8d %10.6f %10.6f %+10.6f" % (step, a, b, b - a))

    for name, cur in curves.items():
        if not cur:
            continue
        steps = sorted(cur)
        print("\n=== %s: ikiye katlama basina marjinal kazanc ===" % name)
        print("%8s %10s %10s %10s" % ("step", "valCe", "delta", "delta/onceki"))
        prev = None
        for step in steps:
            ce = cur[step]["ce"]
            if prev is None:
                print("%8d %10.6f %10s %10s" % (step, ce, "-", "-"))
            else:
                d = ce - prev[1]
                rel = d / prev[1] if prev[1] else 0.0
                print("%8d %10.6f %+10.6f %+9.2f%%" % (step, ce, d, 100.0 * rel))
            prev = (step, ce)

        # egri dondu mu: son 5 olcumun en dusugu son olcum mu?
        tail = [cur[s]["ce"] for s in steps[-5:]]
        print(
            "son 5 olcum: %s -> min %.6f, son %.6f, dondu mu: %s"
            % (
                " ".join("%.6f" % v for v in tail),
                min(tail),
                tail[-1],
                "EVET" if tail[-1] > min(tail) else "HAYIR",
            )
        )


if __name__ == "__main__":
    main()