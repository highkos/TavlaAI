"""F8-46: 2-ply vs 3-ply `hint` maliyeti -- ayni pozisyonlarda, ayni protokolle.

F8-46.1'deki 14.7x orani iki FARKLI olcumden turetildi (0.73 s/poz 2-ply,
10.71 s/poz 3-ply) ve iki olcumun pozisyon kumeleri ayni degildi. Bu script
orani tek bir kume uzerinde, tek bir protokolle olcer.
"""
import json
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
sys.path.insert(0, os.path.join(ROOT, "ml"))

import gnubg_hint  # noqa: E402

GNUBG = r"F:\Program Files (x86)\gnubg\gnubg-cli.exe"
CORPUS = os.path.join(ROOT, "ml", "artifacts", "reference_corpus_v3.json")
LIMIT = 20


def main():
    with open(CORPUS, encoding="utf-8") as fh:
        corpus = json.load(fh)
    cases = corpus["cases"][:LIMIT]
    print("pozisyon: %d, fazlar: %s" % (len(cases), sorted({c["phase"] for c in cases})))

    out = {"limit": len(cases), "phases": sorted({c["phase"] for c in cases}), "runs": {}}
    for plies in (2, 3):
        ref = gnubg_hint.HintReferee(GNUBG, plies=plies, timeout=900)
        t0 = time.time()
        ok = 0
        for case in cases:
            try:
                hints, _text = ref.hint(case["board"], case["turn"], case["dice"])
                if hints:
                    ok += 1
            except Exception as exc:  # noqa: BLE001
                print("  hata %s: %s" % (case["name"], exc))
        dt = time.time() - t0
        per = dt / len(cases)
        out["runs"][str(plies)] = {
            "seconds": round(dt, 2),
            "perPosition": round(per, 3),
            "hinted": ok,
            "count": len(cases),
        }
        print("%d-ply: %.1f s, %.3f s/pozisyon, hint %d/%d" % (plies, dt, per, ok, len(cases)))

    a = out["runs"]["2"]["perPosition"]
    b = out["runs"]["3"]["perPosition"]
    out["ratio"] = round(b / a, 2) if a else None
    print("oran (3-ply / 2-ply): %s" % out["ratio"])

    dest = os.path.join(ROOT, "ml", "runs", "f846", "bench_hint.json")
    with open(dest, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=2, ensure_ascii=True)
    print("yazildi %s" % dest)


if __name__ == "__main__":
    main()