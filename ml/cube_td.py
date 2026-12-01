"""F8-11: kup agini TD dongusune baglar.

Kup agi (F8-08) bugune kadar **yalnizca** gnubg'nin cubeful equity etiketleriyle
egitildi (SL). F7-104 hamle kalitesinin kupe transfer olmadigini gosterdi;
TD-Gammon kupu hic ogrenmedi. Dunya sampiyonu hedefi icin kup kararlari da
TD dongusunde olmali.

Bu modul kup kararlarini **gercek oyun sonuclarina** baglar:

1. Deger agi (hamle secimi) + kup agi (kup karari) ile para oyunu oynanir.
2. Her kup karari (221'lik vektor, agin iki ciktisi, alinan karar) kaydedilir.
3. Oyun biter; gerceklesen puan Beyaz bakisinda ``Z`` olur.
4. Kararlar icin TD(lambda) hedefi geriye dogru kurulur (ara odul yok, gamma=1).
5. Kup agi bu hedeflerle ince ayar edilir (on-policy: **alinan** dalin ciktisi).

Hedef formulu (Beyaz bakisi, ``V[t] = equity[t] * turn[t]``)::

    G[T-1] = Z
    G[t]   = (1 - lam) * V[t+1] + lam * G[t+1]

Karar verenin bakisina cevrim: ``y[t] = G[t] * turn[t]``.

``doublePass`` karari egitime **girmez**: gerceklesen deger tam olarak
``cubeValue``'dir (sabit), gradyan uretmez.
"""

from __future__ import annotations

import argparse
import json
import random
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Sequence

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parent
for _p in (str(HERE), str(REPO_ROOT)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import cube_net  # noqa: E402
import gnubg_er  # noqa: E402
from er_paths import DICE_ROLLS, terminal_equity  # noqa: E402
from tools import reference_gen as refgen  # noqa: E402

CUBE_TD_VERSION = 1

#: Varsayilan oyun sayisi. Her oyun ~0,2 s; 200 oyun ~40 s.
DEFAULT_GAMES = 200

#: TD(lambda). F4-41'den beri hamle TD'sinde 1,0 (saf MC) kullaniliyor cunku
#: baslangicta yanli bootstrap kalibrasyonu bozuyordu. Kup agi **onceden
#: egitilmis** basladigi icin bootstrap artik yanli degil; 0,7 makul.
DEFAULT_LAMBDA = 0.7

#: Oyun basina ust sinir (aborted isaretlenir).
DEFAULT_MAX_PLIES = 400

DEFAULT_SEED = 20261205

#: Kup degeri ust siniri. Kup agi yalnizca ``cubeValue = 1`` etiketleriyle
#: egitildi (F8-11 teshisi); deger buyudukce agin girdisi egitim dagiliminin
#: disina cikar. Sinir, TD dongusunun patlamasini engeller.
DEFAULT_MAX_CUBE = 8

#: Ince ayar ogrenme orani (SL agirliklarini bozmamak icin kucuk).
DEFAULT_LR = 3e-4
#: TD kaybinin SL agina (donmus kopya) L2 ankraj agirligi. 0 -> ankraj yok.
DEFAULT_ANCHOR_WEIGHT = 1.0


class CubeTdError(RuntimeError):
    """Kup TD islemi yapilamadi."""


# ----------------------------------------------------------------------
# Kayitlar
# ----------------------------------------------------------------------


@dataclass
class CubeDecision:
    """Tek bir kup karari."""

    ply: int
    turn: int
    vector: list[float]
    cube_value: int
    cube_owner: int
    action: str
    no_double: float
    double_take: float
    equity: float

    def to_dict(self) -> dict[str, Any]:
        return {
            "ply": self.ply,
            "turn": self.turn,
            "cubeValue": self.cube_value,
            "cubeOwner": self.cube_owner,
            "action": self.action,
            "noDouble": self.no_double,
            "doubleTake": self.double_take,
            "equity": self.equity,
        }


@dataclass
class CubeGame:
    """Kup oynanmis tek oyun."""

    decisions: list[CubeDecision] = field(default_factory=list)
    terminal_points: float = 0.0
    plies: int = 0
    aborted: bool = False
    doubles: int = 0
    passes: int = 0

    def to_dict(self) -> dict[str, Any]:
        return {
            "decisions": [d.to_dict() for d in self.decisions],
            "terminalPoints": self.terminal_points,
            "plies": self.plies,
            "aborted": self.aborted,
            "doubles": self.doubles,
            "passes": self.passes,
        }


@dataclass
class CubeTdSample:
    """Egitim ornegi: vektor -> TD hedefi (alinan dal)."""

    vector: list[float]
    target: float
    action: str
    cube_value: int
    no_double: float
    double_take: float


# ----------------------------------------------------------------------
# Yardimcilar
# ----------------------------------------------------------------------


def _dice_list(roll: tuple[int, int]) -> list[int]:
    d1, d2 = roll
    return [d1, d1, d1, d1] if d1 == d2 else [d1, d2]


def cube_values(net: Any, vectors: Sequence[Sequence[float]], *, device: str = "cpu") -> list[list[float]]:
    """Kup agini verilen vektorlerde calistirir; ``[[noDouble, doubleTake], ...]``."""
    import torch  # noqa: PLC0415

    if not vectors:
        return []
    net.eval()
    x = torch.tensor([list(v) for v in vectors], dtype=torch.float32, device=device)
    with torch.no_grad():
        out = net(x).to("cpu").tolist()
    return [[float(row[0]), float(row[1])] for row in out]


# ----------------------------------------------------------------------
# Oyun
# ----------------------------------------------------------------------


def play_cube_game(
    scorer: Any,
    cube: Any,
    rng: random.Random,
    *,
    max_plies: int = DEFAULT_MAX_PLIES,
    board: Sequence[int] | None = None,
    turn: int = 1,
    white_off: int = 0,
    black_off: int = 0,
    cube_value: int = 1,
    cube_owner: int = 0,
    max_cube: int = DEFAULT_MAX_CUBE,
    device: str = "cpu",
) -> CubeGame:
    """Kup oynanmis tek para oyunu.

    Hamle secimi deger aginin argmax'i (1-ply), kup karari kup aginin
    ``decide``'i. Rakip oynayamiyorsa sira atlanir. Oyun ``max_plies`` icinde
    bitmezse ``aborted`` isaretlenir ve ``terminal_points`` 0 olur.
    """
    cur_board = list(refgen.START_BOARD if board is None else board)
    wo, bo = int(white_off), int(black_off)
    cur_turn = int(turn)
    cv, owner = int(cube_value), int(cube_owner)
    game = CubeGame()
    ply = 0

    while ply < max_plies:
        exact = terminal_equity(cur_board, wo, bo, cur_turn)
        if exact is not None:
            # Normalize birim: puan / cubeValue. Kup degeri carpani sadelesir.
            game.terminal_points = float(exact) * cur_turn
            game.plies = ply
            return game

        # Kupu **sahibi olmayan** oyuncu ciftler; merkezdeyse her iki taraf.
        if owner == 0 or owner != cur_turn:
            vector = gnubg_er.vectorize(
                cur_board, wo, bo, cube_value=cv, cube_owner=owner, perspective=cur_turn
            )
            no_double, double_take = cube_values(cube, [vector], device=device)[0]
            info = cube_net.decide([no_double, double_take])
            action = "noDouble"
            if info["shouldDouble"] and cv < max_cube:
                if info["shouldTake"]:
                    action = "doubleTake"
                    cv *= 2
                    owner = cur_turn
                    game.doubles += 1
                else:
                    action = "doublePass"
                    game.passes += 1
                    game.decisions.append(
                        CubeDecision(ply, cur_turn, vector, cv, owner, action,
                                     no_double, double_take, float(info["bestValue"]))
                    )
                    # Reddedilen cift: ciftleyen **mevcut** kup degerini kazanir.
                    game.terminal_points = float(cur_turn)
                    game.plies = ply
                    return game
            game.decisions.append(
                CubeDecision(ply, cur_turn, vector, cv, owner, action,
                             no_double, double_take, float(info["bestValue"]))
            )

        roll = rng.choice(DICE_ROLLS)
        max_steps, states = refgen.legal_after_states(
            cur_board, cur_turn, _dice_list(roll), wo, bo
        )
        if max_steps == 0 or not states:
            cur_turn = -cur_turn
            ply += 1
            continue

        ordered = sorted(states)
        vectors = [
            gnubg_er.vectorize(b, w, k, perspective=cur_turn) for (b, w, k) in ordered
        ]
        values = scorer.values(vectors)
        best = max(range(len(values)), key=lambda i: values[i])
        cur_board = list(ordered[best][0])
        wo, bo = int(ordered[best][1]), int(ordered[best][2])
        cur_turn = -cur_turn
        ply += 1

    game.aborted = True
    game.plies = ply
    game.terminal_points = 0.0
    return game


# ----------------------------------------------------------------------
# TD hedefleri
# ----------------------------------------------------------------------


def cube_td_targets(game: CubeGame, lam: float = DEFAULT_LAMBDA) -> list[float]:
    """Kup kararlari icin TD(lambda) hedefleri (karar verenin bakisindan)."""
    if not 0.0 <= lam <= 1.0:
        raise CubeTdError("lam [0,1] araliginda olmali: %r" % (lam,))
    if game.aborted:
        raise CubeTdError("iptal edilen oyunun hedefi yok")

    n = len(game.decisions)
    if n == 0:
        return []

    white = [d.equity * d.turn for d in game.decisions]
    g = [0.0] * n
    g[n - 1] = float(game.terminal_points)
    for t in range(n - 2, -1, -1):
        g[t] = (1.0 - lam) * white[t + 1] + lam * g[t + 1]
    return [g[t] * game.decisions[t].turn for t in range(n)]


def build_td_samples(
    games: Sequence[CubeGame], lam: float = DEFAULT_LAMBDA
) -> list[CubeTdSample]:
    """Oyunlardan egitim ornekleri; ``doublePass`` disarida (sabit hedef)."""
    samples: list[CubeTdSample] = []
    for game in games:
        if game.aborted or not game.decisions:
            continue
        targets = cube_td_targets(game, lam)
        for decision, target in zip(game.decisions, targets):
            if decision.action == "doublePass":
                continue
            samples.append(
                CubeTdSample(
                    vector=decision.vector,
                    target=float(target),
                    action=decision.action,
                    cube_value=int(decision.cube_value),
                    no_double=float(decision.no_double),
                    double_take=float(decision.double_take),
                )
            )
    return samples


# ----------------------------------------------------------------------
# Egitim
# ----------------------------------------------------------------------


def train_cube_td(
    samples: Sequence[CubeTdSample],
    *,
    init: Any = None,
    steps: int = 2000,
    lr: float = DEFAULT_LR,
    batch: int = 64,
    seed: int = 0,
    device: str = "cpu",
    hidden: Sequence[int] = (256, 256, 128),
    decision_weight: float = cube_net.DEFAULT_DECISION_WEIGHT,
    hinge_margin: float = cube_net.HINGE_MARGIN,
    weight_decay: float = 1e-4,
    anchor_weight: float = DEFAULT_ANCHOR_WEIGHT,
    quiet: bool = False,
) -> tuple[Any, dict[str, Any]]:
    """Kup agini TD hedefleriyle ince ayar eder; ``(net, report)``.

    Kayip: **alinan dalin** ciktisi uzerinde MSE + SL'deki karar hinge'i
    + ``anchor_weight`` * (SL agina L2 uzaklik).

    Ankraj terimi kritik: 200 oyunluk self-play TD hedefleri gnubg'nin
    uzman cubeful equity etiketlerinden cok daha gurultulu. Ankrajsiz
    ince ayar agi bozar (olculdu: karar uyumu 0,9726 -> 0,5098). Ankraj,
    TD'yi SL bilgisinin etrafinda kucuk bir duzeltme olarak tutar.
    ``init`` verilmezse sifirdan kurulur (onceden egitilmis ag beklenir).
    """
    import copy  # noqa: PLC0415

    import numpy as np  # noqa: PLC0415
    import torch  # noqa: PLC0415

    if len(samples) < 8:
        raise CubeTdError("en az 8 ornek gerekli: %d" % len(samples))

    x = torch.tensor([s.vector for s in samples], dtype=torch.float32)
    y = torch.tensor([s.target for s in samples], dtype=torch.float32)
    cube = torch.tensor([float(s.cube_value) for s in samples], dtype=torch.float32)
    branch = torch.tensor(
        [0 if s.action == "noDouble" else 1 for s in samples], dtype=torch.long
    )
    sign = torch.tensor(
        [-1.0 if s.action == "noDouble" else 1.0 for s in samples], dtype=torch.float32
    )

    # `init` cagiranin agidir; onu yerinde degistirmeyiz (ankraj da
    # bozulmamis kopyadan alinmali).
    net = (
        copy.deepcopy(init)
        if init is not None
        else cube_net.build_cube_net(hidden=hidden, seed=seed)
    )
    net.to(device)
    anchor = None
    if anchor_weight > 0.0 and init is not None:
        anchor = copy.deepcopy(net).to(device)
        anchor.eval()
        for param in anchor.parameters():
            param.requires_grad_(False)
    net.train()
    opt = torch.optim.Adam(
        [p for p in net.parameters() if p.requires_grad], lr=lr, weight_decay=weight_decay
    )
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(
        opt, T_max=max(1, steps), eta_min=lr * 0.1
    )

    rng = np.random.default_rng(seed)
    n = len(samples)
    started = time.time()
    history: list[float] = []
    for step in range(1, steps + 1):
        sel = torch.from_numpy(rng.integers(0, n, size=min(batch, n)))
        pred = net(x[sel].to(device))
        picked = pred.gather(1, branch[sel].unsqueeze(1).to(device)).squeeze(1)
        mse = ((picked - y[sel].to(device)) ** 2).mean()
        if decision_weight > 0.0:
            margin = torch.minimum(cube[sel].to(device), pred[:, 1]) - pred[:, 0]
            hinge = torch.relu(hinge_margin - margin * sign[sel].to(device)).mean()
            loss = mse + decision_weight * hinge
        else:
            loss = mse
        if anchor is not None:
            with torch.no_grad():
                ref = anchor(x[sel].to(device))
            loss = loss + anchor_weight * ((pred - ref) ** 2).mean()
        opt.zero_grad(set_to_none=True)
        loss.backward()
        opt.step()
        sched.step()
        history.append(float(loss.detach().cpu()))
        if not quiet and step % max(1, steps // 10) == 0:
            print("  adim %d/%d kayip=%.5f" % (step, steps, history[-1]), flush=True)

    net.eval()
    report = {
        "version": CUBE_TD_VERSION,
        "samples": n,
        "steps": steps,
        "lr": lr,
        "batch": batch,
        "decisionWeight": decision_weight,
        "hingeMargin": hinge_margin,
        "weightDecay": weight_decay,
        "anchorWeight": anchor_weight,
        "seed": seed,
        "device": device,
        "params": int(cube_net.parameter_count(net)),
        "seconds": round(time.time() - started, 2),
        "firstLoss": history[0] if history else None,
        "lastLoss": history[-1] if history else None,
        "lossHistory": [round(v, 6) for v in history[:: max(1, len(history) // 50)]],
    }
    return net, report


# ----------------------------------------------------------------------
# Oyun uretimi
# ----------------------------------------------------------------------


def generate_games(
    scorer: Any,
    cube: Any,
    *,
    games: int = DEFAULT_GAMES,
    seed: int = DEFAULT_SEED,
    max_plies: int = DEFAULT_MAX_PLIES,
    max_cube: int = DEFAULT_MAX_CUBE,
    device: str = "cpu",
    progress: bool = False,
) -> list[CubeGame]:
    """``games`` adet kup oynanmis para oyunu (deterministik)."""
    rng = random.Random(int(seed))
    out: list[CubeGame] = []
    for index in range(int(games)):
        out.append(
            play_cube_game(
                scorer, cube, rng, max_plies=max_plies, max_cube=max_cube, device=device
            )
        )
        if progress and (index + 1) % 25 == 0:
            print("  %d/%d oyun" % (index + 1, games), flush=True)
    return out


def summarize_games(games: Sequence[CubeGame]) -> dict[str, Any]:
    """Oyun kumesi ozeti (tani icin)."""
    total = len(games)
    aborted = sum(1 for g in games if g.aborted)
    decisions = sum(len(g.decisions) for g in games)
    doubles = sum(g.doubles for g in games)
    passes = sum(g.passes for g in games)
    plies = [g.plies for g in games if not g.aborted]
    points = [g.terminal_points for g in games if not g.aborted]
    return {
        "games": total,
        "aborted": aborted,
        "decisions": decisions,
        "decisionsPerGame": round(decisions / total, 3) if total else 0.0,
        "doubles": doubles,
        "passes": passes,
        "meanPlies": round(sum(plies) / len(plies), 2) if plies else 0.0,
        "meanPoints": round(sum(points) / len(points), 4) if points else 0.0,
    }


# ----------------------------------------------------------------------
# CLI
# ----------------------------------------------------------------------


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="cube_td", description="F8-11: kup agi TD dongusu")
    sub = parser.add_subparsers(dest="command", required=True)

    play = sub.add_parser("play", help="kup oynanmis oyunlar uret ve ozetle")
    play.add_argument("--model", required=True, help="deger agi ONNX (hamle secimi)")
    play.add_argument("--cube", required=True, help="kup agi ONNX")
    play.add_argument("--games", type=int, default=DEFAULT_GAMES)
    play.add_argument("--seed", type=int, default=DEFAULT_SEED)
    play.add_argument("--max-plies", type=int, default=DEFAULT_MAX_PLIES)
    play.add_argument("--max-cube", type=int, default=DEFAULT_MAX_CUBE)
    play.add_argument("--device", default="cpu")
    play.add_argument("--out", help="oyunlari JSON'a yaz")
    play.add_argument("--json", help="ozet JSON")
    play.add_argument("--progress", action="store_true")

    train = sub.add_parser("train", help="TD hedefleriyle ince ayar")
    train.add_argument("--model", required=True, help="deger agi ONNX (hamle secimi)")
    train.add_argument("--cube", required=True, help="baslangic kup agi ONNX")
    train.add_argument("--out", required=True, help="cikti checkpoint (.pt)")
    train.add_argument("--games", type=int, default=DEFAULT_GAMES)
    train.add_argument("--steps", type=int, default=2000)
    train.add_argument("--lr", type=float, default=DEFAULT_LR)
    train.add_argument("--batch", type=int, default=64)
    train.add_argument("--lam", type=float, default=DEFAULT_LAMBDA)
    train.add_argument("--seed", type=int, default=DEFAULT_SEED)
    train.add_argument("--max-plies", type=int, default=DEFAULT_MAX_PLIES)
    train.add_argument("--max-cube", type=int, default=DEFAULT_MAX_CUBE)
    train.add_argument("--device", default="cpu")
    train.add_argument("--json")
    train.add_argument(
        "--anchor-weight", type=float, default=DEFAULT_ANCHOR_WEIGHT,
        help="SL agina L2 ankraj agirligi (0 -> ankraj yok)",
    )
    train.add_argument("--quiet", action="store_true")

    return parser


def _load_cube_net(path: str | Path, device: str = "cpu") -> Any:
    """ONNX kup agini torch'a cevirir (yeniden egitim icin)."""
    import torch  # noqa: PLC0415

    net = cube_net.build_cube_net()
    state = torch.load(str(path), map_location="cpu")
    if isinstance(state, dict) and "model" in state:
        state = state["model"]
    net.load_state_dict(state)
    net.to(device)
    net.eval()
    return net


def _cmd_play(args: argparse.Namespace) -> int:
    scorer = gnubg_er.OnnxScorer(Path(args.model))
    cube = _load_cube_net(args.cube, args.device)
    games = generate_games(
        scorer, cube, games=args.games, seed=args.seed,
        max_plies=args.max_plies, max_cube=args.max_cube,
        device=args.device, progress=args.progress,
    )
    summary = summarize_games(games)
    if args.out:
        Path(args.out).write_text(
            json.dumps([g.to_dict() for g in games], indent=1), encoding="utf-8"
        )
    if args.json:
        Path(args.json).write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))
    return 0


def _cmd_train(args: argparse.Namespace) -> int:
    import torch  # noqa: PLC0415

    scorer = gnubg_er.OnnxScorer(Path(args.model))
    cube = _load_cube_net(args.cube, args.device)
    games = generate_games(
        scorer, cube, games=args.games, seed=args.seed,
        max_plies=args.max_plies, max_cube=args.max_cube,
        device=args.device, progress=not args.quiet,
    )
    samples = build_td_samples(games, args.lam)
    if not args.quiet:
        print("  %d oyun -> %d ornek" % (len(games), len(samples)), flush=True)
    net, report = train_cube_td(
        samples, init=cube, steps=args.steps, lr=args.lr, batch=args.batch,
        seed=args.seed, device=args.device, anchor_weight=args.anchor_weight,
        quiet=args.quiet,
    )
    report["games"] = summarize_games(games)
    report["lambda"] = args.lam
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    torch.save({"model": net.state_dict(), "cubeTd": report}, str(args.out))
    if args.json:
        Path(args.json).write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in report.items() if k != "lossHistory"}, indent=2))
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "play":
        return _cmd_play(args)
    if args.command == "train":
        return _cmd_train(args)
    raise CubeTdError("bilinmeyen komut: %r" % (args.command,))


if __name__ == "__main__":
    raise SystemExit(main())
