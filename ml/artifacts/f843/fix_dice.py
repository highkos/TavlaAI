"""F8-43: cift-zar duzeltmesi.

``gen_gammon_race.py`` zari iki elemanli yaziyordu; ``legal_after_states``
cift zarda **dort** zar bekler. Bu yuzden cift-zar pozisyonlari (4000'in
~1/6'si) etiketlenirken atlandi (gnubg'nin dort adimli hint hamleleri iki
adimli afterstate kumesine eslesmedi).

Bu betik:
  1. ``gammon_race_positions.json`` icindeki cift zarlari dort elemana acar
     ve ``gammon_race_positions_fixed.json`` yazar (tam 4000).
  2. Yalnizca cift-zar pozisyonlarini ``gammon_race_positions_dbl.json``
     olarak yazar (yeniden etiketlenecek alt kume).
"""
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__)))))
RUN = os.path.join(ROOT, "ml", "runs", "f843")


def main():
    src = os.path.join(RUN, "gammon_race_positions.json")
    with open(src, "r", encoding="utf-8") as fh:
        pos = json.load(fh)
    fixed = []
    dbl = []
    for board, turn, dice, wo, bo in pos:
        d = [int(x) for x in dice]
        if len(d) == 2 and d[0] == d[1]:
            d = [d[0]] * 4
            dbl.append([board, turn, d, wo, bo])
        fixed.append([board, turn, d, wo, bo])
    for name, payload in (("gammon_race_positions_fixed.json", fixed),
                          ("gammon_race_positions_dbl.json", dbl)):
        path = os.path.join(RUN, name)
        with open(path, "w", encoding="utf-8", newline="\n") as fh:
            json.dump(payload, fh)
        print("%s: %d" % (name, len(payload)))
    print("cift-zar orani: %.1f%%" % (100.0 * len(dbl) / len(fixed)))


if __name__ == "__main__":
    main()