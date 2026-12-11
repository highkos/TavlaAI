import os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
sys.path.insert(0, os.path.join(ROOT, "ml"))
sys.path.insert(0, ROOT)
import tools.reference_gen as refgen
# Beyaz: 4 tas nokta 6'da (beyaz evi 19-24, ace 24). Beyaz icin mutlak 6 = 19.
b = [0]*26
b[19] = 4
b[1] = -11
b[2] = -4
for dice in ([2,2], [2,3], [6,6]):
    mx, keys = refgen.legal_after_states(b, 1, dice, 0, 0)
    print("dice", dice, "max_steps", mx, "n", len(keys))
    for k in sorted(keys)[:6]:
        print("   ", k[0][17:25], k[1], k[2])