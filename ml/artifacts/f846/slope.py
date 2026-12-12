"""F8-46: P4 val egrisinin son bolumunde egim var mi, yoksa gurultu mu?

F8-44 "valCe 200.000 adimda hala iniyor" dedi; kanit 181K (0.121868) ile
200K (0.121641) arasindaki 0.000227 farkiydi. Bu script o iddiayi test eder:
pencere basina dogru-salim, ve gurultu bandi.
"""
import json
import os
import statistics

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
PATH = os.path.join(ROOT, "ml", "artifacts", "f844", "train_report_P4.json")


def main():
    with open(PATH, encoding="utf-8") as fh:
        rep = json.load(fh)
    hist = [(int(h["step"]), float(h["ce"])) for h in rep["valHistory"]]
    hist.sort()

    print("=== pencere basina dogru-salim (valCe / 1000 adim) ===")
    print("%10s %10s %10s %10s %10s" % ("pencere", "ilk", "son", "fark", "egim/1k"))
    for lo, hi in ((1, 20), (20, 50), (50, 100), (100, 150), (150, 200)):
        win = [(s, c) for s, c in hist if lo * 1000 <= s <= hi * 1000]
        if len(win) < 2:
            continue
        first, last = win[0][1], win[-1][1]
        slope = (last - first) / ((win[-1][0] - win[0][0]) / 1000.0)
        print(
            "%4dK-%4dK %10.6f %10.6f %+10.6f %+10.7f"
            % (lo, hi, first, last, last - first, slope)
        )

    tail = [c for s, c in hist if s >= 150000]
    print("\n=== 150K-200K gurultu bandi ===")
    print("n=%d  min=%.6f  max=%.6f  aralik=%.6f  sd=%.6f" % (
        len(tail), min(tail), max(tail), max(tail) - min(tail), statistics.pstdev(tail)))
    print("181K -> 200K farki: %.6f  (gurultu araliginin %.0f%%'i)" % (
        hist[-1][1] - [c for s, c in hist if s == 181000][0],
        100.0 * abs(hist[-1][1] - [c for s, c in hist if s == 181000][0]) / (max(tail) - min(tail))))

    # en iyi adim hangi pencerede?
    best = min(hist, key=lambda p: p[1])
    print("\nen iyi valCe: %.6f @ %d" % (best[1], best[0]))
    for s, c in hist:
        if s >= 100000 and c <= best[1] + 0.0005:
            print("  %.6f @ %d  (en iyiden %+.6f)" % (c, s, c - best[1]))


if __name__ == "__main__":
    main()