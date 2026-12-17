"""F8-44b: gercek oyunda karar fazi dagilimi.

Kontrol kapisi orneklemi %14 bearoff / %73 temas+bar. Bu oran hicbir zaman
gercek oyuna karsi dogrulanmadi. Bu betik sampiyon modeli gnubg 0-ply'ye
karsi oynatir ve **bizim** verdigimiz her kararin fazini sayar.

Amac: kontrol kapisinin faz agirliklarinin gercekci olup olmadigini olcmek.
F8-43'te kontrol kapisi ile ppg tam ters sirada cikti; nedeni buyuk olasilikla
bu agirliklar.
"""
import json
import os
import sys
from collections import Counter

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "ml"))
sys.path.insert(0, os.path.join(ROOT, "ml", "runs", "f839"))

import numpy as np  # noqa: E402

import gnubg_er  # noqa: E402
import phase_experts  # noqa: E402
import vs_gnubg  # noqa: E402

MODEL = os.path.join(ROOT, "ml", "artifacts", "f843", "champion_P3c.onnx")
OUT = os.path.join(ROOT, "ml", "runs", "f844", "phase_mix.json")
GAMES = int(sys.argv[1]) if len(sys.argv) > 1 else 300
SEED = 2026
MAX_PLIES = 200


def main() -> int:
    exe = gnubg_er.find_gnubg()
    session = gnubg_er.GnubgSession(exe, plies=0, timeout=300, persistent=True)
    scorer = gnubg_er.OnnxScorer(MODEL, intra_op_threads=1)
    our_choose = vs_gnubg._our_chooser([scorer], "policy")
    gnubg_choose = vs_gnubg._gnubg_chooser(session, 0)

    counts = Counter()
    per_game = []
    pairs = GAMES // 2
    for pair in range(pairs):
        rng = np.random.default_rng([SEED, pair])
        dice_seq = vs_gnubg._dice_sequence(rng, MAX_PLIES)
        for our_side in (1, -1):
            local = Counter()

            def on_roll(case, _side=our_side, _local=local):
                if int(case["turn"]) != _side:
                    return
                if not case["afterStates"]:
                    return
                vec = gnubg_er.vectorize(
                    case["board"], case["whiteOff"], case["blackOff"],
                    perspective=_side,
                )
                ph = str(phase_experts.phases_of_vectors(
                    np.asarray([vec], dtype=np.float32), 1)[0])
                _local[ph] += 1

            vs_gnubg.play_game(
                dice_seq=dice_seq, our_side=our_side,
                our_choose=our_choose, gnubg_choose=gnubg_choose,
                max_plies=MAX_PLIES, allow_unfinished=True, on_roll=on_roll,
            )
            counts.update(local)
            per_game.append(dict(local))
        if (pair + 1) % 25 == 0:
            print("cift %d/%d  %s" % (pair + 1, pairs, dict(counts)), flush=True)

    total = sum(counts.values())
    mix = {k: round(v / total, 4) for k, v in sorted(counts.items())}
    control = {"contact": 0.516, "bar": 0.215, "race": 0.129, "bearoff": 0.140}
    out = {
        "model": MODEL,
        "games": pairs * 2,
        "decisions": total,
        "counts": dict(counts),
        "mix": mix,
        "controlMix": control,
        "ratio": {k: (round(mix.get(k, 0.0) / control[k], 3) if control.get(k) else None)
                  for k in control},
        "perGame": per_game,
    }
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2)
    print(json.dumps({k: out[k] for k in ("games", "decisions", "counts", "mix", "ratio")},
                     indent=2))
    print("->", OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())