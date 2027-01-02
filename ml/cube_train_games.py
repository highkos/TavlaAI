"""Gercek oyun kup korpusuyla kup agini egitir; **ayri oyunlardan** gelen
dogrulama setinde olcer.

`cube_net.train_cube` dogrulama bolumunu vaka bazinda rastgele secer. Burada
egitim seti yalnizca `labels_train.json` (oyun 0..169), olcum ise tamamen
ayri oyunlardan gelen `labels_val.json` (oyun 170..199). Boylece raporlanan
karar uyumu ve kup kaybi sizintisizdir.

Kullanim::

    python ml/cube_train_games.py --out-dir ml/runs/cube/games --steps 12000
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Sequence

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parent
for _p in (str(HERE), str(REPO_ROOT)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import cube_net  # noqa: E402

DEFAULT_DIR = "ml/runs/cube/games"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Gercek oyun kup agi egitimi")
    parser.add_argument("--dir", default=DEFAULT_DIR)
    parser.add_argument("--out-dir", default=DEFAULT_DIR)
    parser.add_argument("--steps", type=int, default=12000)
    parser.add_argument("--lr", type=float, default=1e-3)
    parser.add_argument("--batch", type=int, default=128)
    parser.add_argument("--val-fraction", type=float, default=0.1)
    parser.add_argument("--weight-decay", type=float, default=1e-4)
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--hidden", default="256,256,128")
    parser.add_argument("--decision-weight", type=float, default=cube_net.DEFAULT_DECISION_WEIGHT)
    parser.add_argument("--hinge-margin", type=float, default=cube_net.HINGE_MARGIN)
    parser.add_argument("--threads", type=int, default=2)
    parser.add_argument("--quiet", action="store_true")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    import torch  # noqa: PLC0415

    torch.set_num_threads(max(1, int(args.threads)))
    src = Path(args.dir)
    train_ds = cube_net.load_dataset(src / "labels_train.json")
    val_path = src / "labels_val.json"
    val_ds = cube_net.load_dataset(val_path) if val_path.exists() else None
    print(
        "egitim %d vaka, ayri oyun dogrulamasi %s"
        % (len(train_ds), len(val_ds) if val_ds is not None else "yok"),
        file=sys.stderr,
        flush=True,
    )
    net, report = cube_net.train_cube(
        train_ds,
        out_dir=Path(args.out_dir),
        steps=int(args.steps),
        lr=float(args.lr),
        batch=int(args.batch),
        val_fraction=float(args.val_fraction),
        weight_decay=float(args.weight_decay),
        seed=int(args.seed),
        device="cpu",
        hidden=cube_net._parse_hidden(args.hidden),
        quiet=bool(args.quiet),
        decision_weight=float(args.decision_weight),
        hinge_margin=float(args.hinge_margin),
    )
    parity = cube_net.export_cube_net(
        net, Path(args.out_dir) / "model.onnx", hidden=cube_net._parse_hidden(args.hidden)
    )
    (Path(args.out_dir) / "parity.json").write_text(
        json.dumps(parity, indent=2, sort_keys=True), encoding="utf-8"
    )
    print(
        "kup agi: params=%d valMse=%.6f karar uyumu=%.4f"
        % (report["params"], report["valMse"], report["actionAgreement"]),
        file=sys.stderr,
        flush=True,
    )
    if val_ds is not None:
        held = cube_net.measure_cube_net(net, val_ds)
        held["model"] = str(Path(args.out_dir) / "model.onnx")
        held["split"] = "ayri oyunlar (labels_val.json)"
        (Path(args.out_dir) / "measure_heldout.json").write_text(
            json.dumps(held, indent=2, sort_keys=True), encoding="utf-8"
        )
        print(
            "AYRI OYUN: karar uyumu=%.4f kup kaybi=%.4f (n=%d)"
            % (held["actionAgreement"], held["meanCubeLoss"], held.get("count", len(val_ds))),
            file=sys.stderr,
            flush=True,
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())