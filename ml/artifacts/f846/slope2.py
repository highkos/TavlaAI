"""F8-46.3: valCe egrisinin son bolumunde egim istatistiksel olarak var mi?

Tek bir fark (181K vs 200K) gurultuye gomulur; 51 noktalik bir dogru-salim
daha duyarli. Bu script pencere basina egim + t istatistigi verir.
"""
import json
import math
import os

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
PATH = os.path.join(ROOT, "ml", "artifacts", "f844", "train_report_P4.json")


def regress(points):
    n = len(points)
    xs = [p[0] / 1000.0 for p in points]
    ys = [p[1] for p in points]
    mx = sum(xs) / n
    my = sum(ys) / n
    sxx = sum((x - mx) ** 2 for x in xs)
    sxy = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    slope = sxy / sxx
    intercept = my - slope * mx
    resid = [y - (intercept + slope * x) for x, y in zip(xs, ys)]
    dof = n - 2
    s2 = sum(r * r for r in resid) / dof
    se = math.sqrt(s2 / sxx)
    return slope, se, slope / se if se else 0.0, n


def main():
    with open(PATH, encoding="utf-8") as fh:
        rep = json.load(fh)
    hist = sorted((int(h["step"]), float(h["ce"])) for h in rep["valHistory"])

    print("=== pencere basina dogru-salim, t istatistigi ===")
    print("%12s %6s %14s %12s %8s %s" % ("pencere", "n", "egim/1k", "SE", "t", "karar"))
    for lo, hi in ((1, 20), (20, 50), (50, 100), (100, 150), (150, 200), (170, 200), (180, 200)):
        win = [(s, c) for s, c in hist if lo * 1000 <= s <= hi * 1000]
        if len(win) < 3:
            continue
        slope, se, t, n = regress(win)
        verdict = "INEN" if t < -1.96 else ("CIKAN" if t > 1.96 else "DUZ")
        print("%5dK-%4dK %6d %+14.7f %12.7f %+8.2f %s" % (lo, hi, n, slope, se, t, verdict))

    print("\n=== 200K'ya kadar toplam kazanc, pencere pencere ===")
    for lo, hi in ((1, 20), (20, 50), (50, 100), (100, 150), (150, 200)):
        win = [(s, c) for s, c in hist if lo * 1000 <= s <= hi * 1000]
        if len(win) < 2:
            continue
        print("%5dK-%4dK  %+.6f" % (lo, hi, win[-1][1] - win[0][1]))


if __name__ == "__main__":
    main()