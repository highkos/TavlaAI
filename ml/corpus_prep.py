"""F8-07: korpus hazirligi -- tek ``policy_*.npz`` -> per-Net dosya duzeni.

``corpus-sl`` per-Net mufredat bekler: ``contact`` Net'i temas, ``race`` Net'i
yaris pozisyonlarini gorur. Etiketleme cikisi tek bir ``policy_*.npz``
oldugunda bu ayrim **bir kez, burada** yapilir ve iki ayri dosya yazilir.

Neden onemli: ``load_sl_corpus`` manifestteki ``data`` alanini aynen kullanir.
Manifest her iki Net'e de ``all.npz`` derse ayrim **sessizce atlanir** ve
``race`` Net'i tum korpusla egitilir -- F8-03'un "kucuk Net buyuk Net'i siler"
bulgusunu tetikleyen tam senaryo. Bu tuzak F8-04 kosusunda gerceklesti.
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

import gnubg_distill as gd

#: Net adi -> (varsayilan epoch, varsayilan alpha takvimi).
DEFAULT_PLAN = {
    "contact": (2, [1e-3, 3e-4]),
    "race": (2, [2e-3, 5e-4]),
}


def prepare_corpus(
    src: Path,
    dst_dir: Path,
    *,
    note: str = "",
    epochs: int | None = None,
    contact_alpha: list[float] | None = None,
    race_alpha: list[float] | None = None,
    batch: int = 64,
) -> dict:
    """``src`` korpusunu ``dst_dir``'e per-Net dosyalarla yazar; manifest doner.

    ``all.npz`` de kopyalanir (yeniden uretilebilirlik icin), ama manifest
    **ona isaret etmez** -- aksi hâlde ayrim atlanir.
    """
    src = Path(src)
    dst_dir = Path(dst_dir)
    if not src.is_file():
        raise FileNotFoundError("korpus dosyasi yok: " + str(src))
    dst_dir.mkdir(parents=True, exist_ok=True)
    all_npz = dst_dir / "all.npz"
    if not all_npz.is_file():
        shutil.copyfile(src, all_npz)

    dataset = gd.load_policy_dataset(all_npz)
    split = gd.split_by_contact(dataset)

    alphas = {
        "contact": list(contact_alpha) if contact_alpha else list(DEFAULT_PLAN["contact"][1]),
        "race": list(race_alpha) if race_alpha else list(DEFAULT_PLAN["race"][1]),
    }
    nets: dict[str, dict] = {}
    for name in ("contact", "race"):
        part = split.get(name)
        if part is None or len(part) == 0:
            print("[uyari] %s alt kumesi bos, atlandi" % name, file=sys.stderr)
            continue
        out_npz = dst_dir / (name + ".npz")
        gd.save_policy_dataset(part, out_npz)
        nets[name] = {
            "data": out_npz.name,
            "epochs": int(epochs if epochs is not None else DEFAULT_PLAN[name][0]),
            "alpha": alphas[name],
        }
    if not nets:
        raise ValueError("korpus ikiye ayrilamadi (temas ve yaris ikisi de bos)")

    manifest = {
        "source": src.name,
        "note": note,
        "nets": nets,
        "batch": int(batch),
        "counts": {
            "total": int(len(dataset)),
            "contact": int(len(split.get("contact", []))),
            "race": int(len(split.get("race", []))),
        },
    }
    (dst_dir / "manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    return manifest


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="korpusu per-Net dosya duzenine cevir")
    p.add_argument("--src", type=Path, required=True, help="policy_*.npz")
    p.add_argument("--out-dir", type=Path, required=True)
    p.add_argument("--note", default="")
    p.add_argument("--epochs", type=int, default=None)
    p.add_argument("--contact-alpha", type=float, nargs=2, default=None)
    p.add_argument("--race-alpha", type=float, nargs=2, default=None)
    p.add_argument("--batch", type=int, default=64)
    args = p.parse_args(argv)
    m = prepare_corpus(
        args.src,
        args.out_dir,
        note=args.note,
        epochs=args.epochs,
        contact_alpha=args.contact_alpha,
        race_alpha=args.race_alpha,
        batch=args.batch,
    )
    c = m["counts"]
    print(
        "%s: toplam=%d temas=%d yaris=%d (%.1f%% yaris)"
        % (
            args.out_dir,
            c["total"],
            c["contact"],
            c["race"],
            100.0 * c["race"] / max(1, c["total"]),
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())