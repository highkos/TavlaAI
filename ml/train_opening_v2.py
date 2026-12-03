"""F8-14 -- acilis agi egitimi (adim 5).

Neden ayri bir egitim betigi: acilis korpusu **skor baglamli** ve **plan
katmanli** bir veri kumesidir; ``gnubg_distill.train_policy_head`` skor/plan
alanlarini bilmez. Bu betik ayni kayip ailesini kullanir ama iki ek terim
ekler::

    L = CE(policy_logit, best)
      + w_v * MSE(value, best_equity)
      + w_p * CE(plan_logits, plan)

``plan_logits`` **yardimci** bir kafadir (``rank_head`` gibi): govde
ozelliklerinden bes plan sinifini tahmin eder, egitimden sonra **atilir**.
Amaci, govdeyi plan ayrimina duyarli yapmak -- boylece acilis agi "hangi
yapidayim" bilgisini deger/politika cikisina tasir.

Zorunlu kisit (prompt G2): egitim **warm-start** ile baslar. Sifirdan egitim
300 pozisyonla anlamsizdir; ``large`` 30K taban agi hem deger hem politika
yolunu zaten kurmustur, acilis egitimi yalnizca skor duyarliligini ve plan
farkindaligini ekler.
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Sequence

import numpy as np
import torch

import gnubg_er
import opening_corpus
import opening_plan
from model import CAPACITY_PROFILES, build_model, parameter_count

#: Egitim semasi surumu.
TRAIN_VERSION = 1

#: Varsayilan korpus.
DEFAULT_CORPUS = "ml/artifacts/opening_corpus_v2.json"

#: Varsayilan cikti dizini.
DEFAULT_OUT_DIR = "ml/artifacts/opening"

#: Varsayilan warm-start profili.
DEFAULT_PROFILE = "large"

#: Varsayilan kayip agirliklari.
DEFAULT_VALUE_WEIGHT = 1.0
DEFAULT_PLAN_WEIGHT = 0.25

#: Prompt kisiti: en az 5 tohum.
MIN_SEEDS = 5

#: Plan sinif sayisi.
PLAN_COUNT = len(opening_plan.PLANS)


class OpeningTrainError(RuntimeError):
    """Egitim/veri kumesi hatasi."""


# ----------------------------------------------------------------------
# Veri kumesi
# ----------------------------------------------------------------------


@dataclass
class OpeningDataset:
    """Duzensiz aday kumesi + skor/plan ust verisi."""

    x: np.ndarray
    offsets: np.ndarray
    best: np.ndarray
    y: np.ndarray
    plan: np.ndarray
    context: np.ndarray
    ply: np.ndarray
    #: ``[N]`` rakip plani (``opening_plan.PLANS`` indeksi); kirilim raporu icin.
    opponent_plan: np.ndarray | None = None
    meta: dict[str, Any] = field(default_factory=dict)

    def __len__(self) -> int:
        return int(self.best.shape[0])

    def candidates(self, i: int) -> np.ndarray:
        return self.x[int(self.offsets[i]) : int(self.offsets[i + 1])]

    def subset(self, mask: np.ndarray) -> "OpeningDataset":
        """Pozisyon bazli alt kume (dogrulama ayrimi icin)."""
        mask = np.asarray(mask, dtype=bool)
        if int(mask.shape[0]) != len(self):
            raise OpeningTrainError("maske uzunlugu veri kumesiyle uyusmuyor")
        keep = np.flatnonzero(mask)
        counts = np.diff(self.offsets)
        pieces = [self.x[int(self.offsets[i]) : int(self.offsets[i + 1])] for i in keep]
        x = np.concatenate(pieces) if pieces else np.zeros((0, self.x.shape[1]), np.float32)
        offsets = np.zeros(len(keep) + 1, dtype=np.int64)
        if keep.size:
            offsets[1:] = np.cumsum(counts[keep])
        return OpeningDataset(
            x=x.astype(np.float32, copy=False),
            offsets=offsets,
            best=self.best[keep].astype(np.int64, copy=False),
            y=self.y[keep].astype(np.float32, copy=False),
            plan=self.plan[keep].astype(np.int64, copy=False),
            context=self.context[keep].astype(np.int64, copy=False),
            ply=self.ply[keep].astype(np.int64, copy=False),
            opponent_plan=(
                None
                if self.opponent_plan is None
                else self.opponent_plan[keep].astype(np.int64, copy=False)
            ),
            meta=dict(self.meta),
        )


def _context_vector_args(context: opening_corpus.ScoreContext) -> dict[str, Any]:
    return {
        "match_length": int(context.match_length),
        "white_score": int(context.white_score),
        "black_score": int(context.black_score),
        "is_crawford": bool(context.is_crawford),
    }


def build_dataset(
    corpus: dict[str, Any],
    *,
    contexts: Sequence[str] | None = None,
    require_opening: bool = False,
) -> OpeningDataset:
    """Korpustan egitim veri kumesini kurar.

    Her ``(pozisyon, baglam)`` cifti bir ornektir; aday vektorleri **o
    baglamin** skor alanlariyla vektorize edilir. Bu, ayni tahtanin farkli
    skorlarda farkli vektor uretmesini saglar -- agin skor duyarliligi buradan
    gelir.
    """
    by_name = opening_corpus.CONTEXT_BY_NAME
    wanted = list(contexts) if contexts is not None else [c.name for c in opening_corpus.SCORE_CONTEXTS]
    for name in wanted:
        if name not in by_name:
            raise OpeningTrainError("bilinmeyen skor baglami: %r" % (name,))

    plan_index = {name: i for i, name in enumerate(opening_plan.PLANS)}
    context_index = {name: i for i, name in enumerate(wanted)}

    vectors: list[np.ndarray] = []
    offsets: list[int] = [0]
    best: list[int] = []
    values: list[float] = []
    plans: list[int] = []
    opp_plans: list[int] = []
    ctxs: list[int] = []
    plies: list[int] = []
    skipped = 0

    for position in corpus.get("positions") or []:
        if require_opening and not position.get("opening", True):
            continue
        candidates = position.get("candidates") or []
        if not candidates:
            skipped += 1
            continue
        turn = int(position["turn"])
        plan_name = str(position.get("plan", "racing"))
        if plan_name not in plan_index:
            skipped += 1
            continue
        opp_name = str(position.get("opponentPlan", "racing"))
        if opp_name not in plan_index:
            skipped += 1
            continue
        for name in wanted:
            label = (position.get("labels") or {}).get(name)
            if not label or label.get("mappingFailures"):
                skipped += 1
                continue
            best_index = int(label.get("bestIndex", -1))
            if not 0 <= best_index < len(candidates):
                skipped += 1
                continue
            best_equity = label.get("bestEquity")
            if best_equity is None:
                skipped += 1
                continue
            args = _context_vector_args(by_name[name])
            block = np.empty((len(candidates), gnubg_er.VECTOR_SIZE), dtype=np.float32)
            for slot, cand in enumerate(candidates):
                block[slot] = gnubg_er.vectorize(
                    cand["board"],
                    int(cand["whiteOff"]),
                    int(cand["blackOff"]),
                    perspective=turn,
                    **args,
                )
            vectors.append(block)
            offsets.append(offsets[-1] + len(candidates))
            best.append(best_index)
            values.append(float(best_equity))
            plans.append(plan_index[plan_name])
            opp_plans.append(plan_index[opp_name])
            ctxs.append(context_index[name])
            plies.append(int(position.get("ply", 0)))

    if not best:
        raise OpeningTrainError("korpus egitilebilir ornek uretmedi")

    x = np.concatenate(vectors).astype(np.float32, copy=False)
    return OpeningDataset(
        x=x,
        offsets=np.asarray(offsets, dtype=np.int64),
        best=np.asarray(best, dtype=np.int64),
        y=np.asarray(values, dtype=np.float32),
        plan=np.asarray(plans, dtype=np.int64),
        context=np.asarray(ctxs, dtype=np.int64),
        ply=np.asarray(plies, dtype=np.int64),
        opponent_plan=np.asarray(opp_plans, dtype=np.int64),
        meta={
            "contexts": wanted,
            "plans": list(opening_plan.PLANS),
            "skipped": skipped,
            "positions": int(len(best)),
            "vectors": int(x.shape[0]),
        },
    )


# ----------------------------------------------------------------------
# Yardimci plan kafasi
# ----------------------------------------------------------------------


def make_plan_head(hidden_dim: int, plan_count: int = PLAN_COUNT):
    """Govde ozelliklerinden plan sinifi tahmin eden **egitim-disi** kafa."""
    import torch.nn as nn  # noqa: PLC0415

    return nn.Linear(int(hidden_dim), int(plan_count))


# ----------------------------------------------------------------------
# Egitim
# ----------------------------------------------------------------------


def _batch_indices(rng: np.random.Generator, n: int, batch: int) -> np.ndarray:
    if batch >= n:
        return np.arange(n)
    return rng.choice(n, size=int(batch), replace=False)


def _pad_batch(dataset: OpeningDataset, idx: np.ndarray):
    """Duzensiz aday kumesinden esit genislikli parti kurar (maske ile)."""
    counts = np.diff(dataset.offsets)[idx]
    width = int(counts.max()) if counts.size else 0
    if width <= 0:
        raise OpeningTrainError("bos parti")
    block = np.zeros((len(idx), width, dataset.x.shape[1]), dtype=np.float32)
    mask = np.zeros((len(idx), width), dtype=bool)
    for row, i in enumerate(idx):
        start = int(dataset.offsets[i])
        stop = int(dataset.offsets[i + 1])
        block[row, : stop - start] = dataset.x[start:stop]
        mask[row, : stop - start] = True
    return block, mask


def _flatten(block, mask, torch, device="cpu"):
    """``[B, W, 221]`` partisini ``HigginsNet``in bekledigi ``[B*W, 221]``e cevirir.

    ``HigginsNet`` 2-B giris bekler (``flip_index`` son eksende indeksler);
    dolgu satirlari da agdan gecer, bu yuzden maske **sonradan** uygulanir.
    """
    rows, width, dim = block.shape
    xb = torch.from_numpy(block).reshape(rows * width, dim).to(device)
    mb = torch.from_numpy(mask).to(device)
    return xb, mb, (rows, width)


def train_opening(
    dataset: OpeningDataset,
    *,
    warm_start: Path | None = None,
    profile: str = DEFAULT_PROFILE,
    seed: int = 0,
    steps: int = 1500,
    lr: float = 3e-4,
    batch: int = 64,
    value_weight: float = DEFAULT_VALUE_WEIGHT,
    plan_weight: float = DEFAULT_PLAN_WEIGHT,
    weight_decay: float = 1e-4,
    val_fraction: float = 0.2,
    eval_every: int = 100,
    patience: int = 6,
    device: str = "cpu",
    progress: Any = None,
) -> dict[str, Any]:
    """Tek tohum icin acilis agini egitir; en iyi dogrulama adimini doner."""
    import torch  # noqa: PLC0415
    import torch.nn.functional as F  # noqa: PLC0415

    if len(dataset) == 0:
        raise OpeningTrainError("bos veri kumesi egitilemez")
    if steps <= 0:
        raise OpeningTrainError("steps > 0 olmali")
    if not 0.0 <= val_fraction < 1.0:
        raise OpeningTrainError("val_fraction [0, 1) araliginda olmali")

    torch.manual_seed(seed)
    rng = np.random.default_rng(seed)

    n = len(dataset)
    order = rng.permutation(n)
    n_val = int(round(n * val_fraction))
    val_idx = np.sort(order[:n_val]) if n_val else np.zeros(0, dtype=np.int64)
    train_idx = np.sort(order[n_val:]) if n_val else np.arange(n)
    if train_idx.size == 0:
        raise OpeningTrainError("egitim bolumu bos (val_fraction cok buyuk)")

    model = build_model(
        output_version=2,
        profile=profile,
        symmetry=True,
        symmetry_mode="higgins",
        seed=seed,
    )
    if warm_start is not None:
        state = torch.load(str(warm_start), map_location="cpu")
        # ``capacity_train`` ``{"model": state_dict, ...}`` yazar; eski
        # betikler ``{"state_dict": ...}`` veya ciplak state_dict yazabilir.
        if isinstance(state, dict):
            for key in ("state_dict", "model"):
                if key in state and isinstance(state[key], dict):
                    state = state[key]
                    break
        missing, unexpected = model.load_state_dict(state, strict=False)
        if unexpected:
            raise OpeningTrainError(
                "warm-start'ta fazladan anahtar: %s" % (sorted(unexpected)[:5],)
            )
        if progress is not None:
            progress("warm-start", 0, 0.0, {"missing": len(missing)})

    model.to(device)
    plan_head = make_plan_head(model.backbone.out_dim).to(device)
    params = list(model.parameters()) + list(plan_head.parameters())
    optimizer = torch.optim.AdamW(params, lr=lr, weight_decay=weight_decay)

    def evaluate(indices: np.ndarray) -> dict[str, float]:
        if indices.size == 0:
            return {"loss": float("nan"), "top1": float("nan"), "valueMse": float("nan"), "planAcc": float("nan")}
        model.eval()
        plan_head.eval()
        total = 0.0
        correct = 0
        value_sq = 0.0
        plan_correct = 0
        with torch.no_grad():
            for start in range(0, indices.size, batch):
                idx = indices[start : start + batch]
                block, mask = _pad_batch(dataset, idx)
                xb, mb, shape = _flatten(block, mask, torch, device)
                probs, policy_logit = model(xb)
                logits = policy_logit.squeeze(-1).view(shape).masked_fill(
                    ~mb, float("-inf")
                )
                target = torch.from_numpy(dataset.best[idx]).to(device)
                ce = F.cross_entropy(logits, target)
                value = (probs * _equity_weights(probs)).sum(dim=-1).view(shape)
                yb = torch.from_numpy(dataset.y[idx]).to(device)
                mse = F.mse_loss(value.mean(dim=1), yb)
                hidden = model.backbone(xb).view(shape[0], shape[1], -1)
                plan_logits = plan_head(hidden[:, 0, :])
                pb = torch.from_numpy(dataset.plan[idx]).to(device)
                plan_ce = F.cross_entropy(plan_logits, pb)
                total += float(ce + value_weight * mse + plan_weight * plan_ce) * len(idx)
                correct += int((logits.argmax(dim=-1) == target).sum())
                value_sq += float(((value.mean(dim=1) - yb) ** 2).sum())
                plan_correct += int((plan_logits.argmax(dim=-1) == pb).sum())
        count = int(indices.size)
        return {
            "loss": total / count,
            "top1": correct / count,
            "valueMse": value_sq / count,
            "planAcc": plan_correct / count,
        }

    best_state: dict[str, Any] | None = None
    best_plan_state: dict[str, Any] | None = None
    best_step = 0
    best_val = float("inf")
    stale = 0
    history: list[dict[str, Any]] = []

    for step in range(1, steps + 1):
        model.train()
        plan_head.train()
        idx = _batch_indices(rng, int(train_idx.size), batch)
        idx = train_idx[idx]
        block, mask = _pad_batch(dataset, idx)
        xb, mb, shape = _flatten(block, mask, torch, device)
        probs, policy_logit = model(xb)
        logits = policy_logit.squeeze(-1).view(shape).masked_fill(~mb, float("-inf"))
        target = torch.from_numpy(dataset.best[idx]).to(device)
        ce = F.cross_entropy(logits, target)
        value = (probs * _equity_weights(probs)).sum(dim=-1).view(shape)
        yb = torch.from_numpy(dataset.y[idx]).to(device)
        mse = F.mse_loss(value.mean(dim=1), yb)
        hidden = model.backbone(xb).view(shape[0], shape[1], -1)
        plan_logits = plan_head(hidden[:, 0, :])
        pb = torch.from_numpy(dataset.plan[idx]).to(device)
        plan_ce = F.cross_entropy(plan_logits, pb)
        loss = ce + value_weight * mse + plan_weight * plan_ce

        optimizer.zero_grad(set_to_none=True)
        loss.backward()
        optimizer.step()

        if eval_every > 0 and step % eval_every == 0:
            metrics = evaluate(val_idx if val_idx.size else train_idx)
            metrics["step"] = step
            metrics["trainLoss"] = float(loss)
            history.append(metrics)
            if progress is not None:
                progress("step", step, float(loss), metrics)
            if metrics["loss"] < best_val - 1e-6:
                best_val = metrics["loss"]
                best_step = step
                best_state = {
                    k: v.detach().clone() for k, v in model.state_dict().items()
                }
                best_plan_state = {
                    k: v.detach().clone() for k, v in plan_head.state_dict().items()
                }
                stale = 0
            else:
                stale += 1
                if patience > 0 and stale >= patience:
                    break

    if best_state is not None:
        model.load_state_dict(best_state)
        plan_head.load_state_dict(best_plan_state)
    model.eval()

    final = evaluate(val_idx if val_idx.size else train_idx)
    return {
        "seed": int(seed),
        "profile": profile,
        "steps": int(steps),
        "bestStep": int(best_step),
        "bestValLoss": float(best_val),
        "val": final,
        "trainSize": int(train_idx.size),
        "valSize": int(val_idx.size),
        "params": int(parameter_count(model)),
        "history": history,
        "model": model,
        "planHead": plan_head,
    }


def _equity_weights(probs):
    """``probs`` [B, 6] -> [6] agirlik vektoru (``equity_from_exclusive`` ile ayni)."""
    import torch  # noqa: PLC0415

    return torch.tensor(
        [1.0, 2.0, 3.0, -1.0, -2.0, -3.0], dtype=probs.dtype, device=probs.device
    )


# ----------------------------------------------------------------------
# Disa aktarma
# ----------------------------------------------------------------------


class _OpeningExport(torch.nn.Module):
    """ONNX sozlesmesi: ``features -> probs, policy_logit[, plan_logits]``.

    Plan kafasi **egitim-disi** oldugu icin ayri bir cikis olarak eklenir;
    boylece plan siniflandirici da tek modelde dagitilabilir (adim 3/4).
    """

    def __init__(self, model, plan_head=None):
        super().__init__()
        self.model = model
        self.plan_head = plan_head

    def forward(self, x):
        probs, logit = self.model(x)
        if self.plan_head is None:
            return probs, logit
        return probs, logit, self.plan_head(self.model.backbone(x))


def export_opening_onnx(model, out: Path, *, plan_head=None, opset: int = 17) -> Path:
    """Egitilmis acilis agini ONNX'e yazar (mevcut sozlesme korunur)."""
    import torch  # noqa: PLC0415

    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    # ONNX disa aktarimi CPU'da yapilir; egitim CUDA'da bitmis olabilir.
    model.to("cpu")
    if plan_head is not None:
        plan_head.to("cpu")
    dummy = torch.zeros(1, gnubg_er.VECTOR_SIZE, dtype=torch.float32)
    model.eval()
    wrapper = _OpeningExport(model, plan_head).eval()
    names = ["probs", "policy_logit"]
    if plan_head is not None:
        names.append("plan_logits")
    torch.onnx.export(
        wrapper,
        dummy,
        str(out),
        input_names=["features"],
        output_names=names,
        dynamic_axes={"features": {0: "batch"}, **{n: {0: "batch"} for n in names}},
        opset_version=int(opset),
        do_constant_folding=True,
    )
    return out


# ----------------------------------------------------------------------
# CLI
# ----------------------------------------------------------------------


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="F8-14 acilis agi egitimi")
    parser.add_argument("--corpus", default=DEFAULT_CORPUS)
    parser.add_argument("--out-dir", default=DEFAULT_OUT_DIR)
    parser.add_argument("--warm-start", default=None)
    parser.add_argument("--profile", default=DEFAULT_PROFILE)
    parser.add_argument("--seeds", type=int, default=MIN_SEEDS)
    parser.add_argument("--steps", type=int, default=1500)
    parser.add_argument("--lr", type=float, default=3e-4)
    parser.add_argument("--batch", type=int, default=64)
    parser.add_argument("--value-weight", type=float, default=DEFAULT_VALUE_WEIGHT)
    parser.add_argument("--plan-weight", type=float, default=DEFAULT_PLAN_WEIGHT)
    parser.add_argument("--val-fraction", type=float, default=0.2)
    parser.add_argument("--device", default="cpu")
    parser.add_argument("--report", default=None)
    args = parser.parse_args(argv)

    corpus = json.loads(Path(args.corpus).read_text(encoding="utf-8"))
    dataset = build_dataset(corpus)
    print(
        "veri kumesi: %d pozisyon, %d vektor, %d baglam"
        % (len(dataset), dataset.x.shape[0], len(dataset.meta["contexts"]))
    )

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    warm = Path(args.warm_start) if args.warm_start else None

    results: list[dict[str, Any]] = []
    for seed in range(int(args.seeds)):
        run = train_opening(
            dataset,
            warm_start=warm,
            profile=args.profile,
            seed=seed,
            steps=args.steps,
            lr=args.lr,
            batch=args.batch,
            value_weight=args.value_weight,
            plan_weight=args.plan_weight,
            val_fraction=args.val_fraction,
            device=args.device,
            progress=lambda tag, step, loss, extra: print(
                "  [%s] %s %d loss=%.4f %s"
                % (seed, tag, step, loss, {k: round(v, 4) for k, v in extra.items() if isinstance(v, float)})
            ),
        )
        model = run.pop("model")
        plan_head = run.pop("planHead")
        ckpt = out_dir / ("opening_%s_seed%d.pt" % (args.profile, seed))
        torch.save(
            {"model": model.state_dict(), "planHead": plan_head.state_dict()},
            str(ckpt),
        )
        onnx_path = out_dir / ("opening_%s_seed%d.onnx" % (args.profile, seed))
        export_opening_onnx(model, onnx_path, plan_head=plan_head)
        run["checkpoint"] = str(ckpt)
        run["onnx"] = str(onnx_path)
        results.append(run)
        print(
            "tohum %d: bestStep=%d valLoss=%.4f top1=%.4f valueMse=%.5f planAcc=%.4f"
            % (
                seed,
                run["bestStep"],
                run["bestValLoss"],
                run["val"]["top1"],
                run["val"]["valueMse"],
                run["val"]["planAcc"],
            )
        )

    report = {
        "version": TRAIN_VERSION,
        "corpus": args.corpus,
        "profile": args.profile,
        "warmStart": args.warm_start,
        "seeds": int(args.seeds),
        "steps": int(args.steps),
        "valueWeight": float(args.value_weight),
        "planWeight": float(args.plan_weight),
        "dataset": dataset.meta,
        "runs": results,
    }
    report_path = Path(args.report) if args.report else out_dir / "opening_train_report.json"
    report_path.write_text(json.dumps(report, indent=1), encoding="utf-8")
    print("rapor: %s" % report_path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
