# F8-47 -- evaluate_dataset bug + the 1.94x ER discrepancy

Two findings, both from preparing the data-scaling experiment.

## 1. `phase_experts.evaluate_dataset` crashed on every symmetric model

`evaluate_dataset` built its batch as `[k, width, 221]` and called
`model(...)` directly. `HigginsNet.forward` does

    x = x.index_select(1, self.flip_index)

where `flip_index` indexes the **221 feature axis**. On a 3-D tensor that
indexes the **candidate axis** instead, so any batch with `width < 221`
triggers

    CUDA error: device-side assert triggered
    Indexing.cu:1308 srcIndex < srcSelectDimSize

(CPU: `RuntimeError: INDICES element is out of DATA bounds, id=188 axis_dim=3`).

Training never hit it because `gnubg_distill._batch_tensors` returns
`xb.reshape(-1, 221)`. The existing test used `profile="small"` with no
`--symmetry`, and non-symmetric models have no flip in `forward`.

Fix: flatten before the forward pass.

    out = model(torch.from_numpy(xb).reshape(-1, flat.shape[1]).to(device))

New test `test_evaluate_dataset_accepts_symmetric_model` in
`ml/tests/test_phase_experts.py`. Verified to catch the bug by temporarily
reverting the fix.

## 2. The corpus val split understates the real ER by 1.94x

Same model (P4), two evaluation sets:

| evaluation set | n | policy ER |
|---|---|---|
| `val.npz` (own corpus val split) | 16,397 | **0.003079** |
| reference corpus v3 (all 1000) | 1,000 | **0.005994** |

Ratio 1.95x. Two candidate explanations:

* **H1 phase mix** -- `val.npz` is dominated by easy phases.
* **H2 distribution/hardness** -- even within a phase, `val.npz` is easier.

### Phase mix

| phase | val.npz n | val.npz share | ref n | ref share |
|---|---|---|---|---|
| contact | 5,271 | 0.321 | 600 | 0.600 |
| bar | 8,092 | 0.494 | 250 | 0.250 |
| bearoff | 2,077 | 0.127 | 0 | 0.000 |
| race | 957 | 0.058 | 150 | 0.150 |
| closed | 0 | 0.000 | 0 | 0.000 |

The DAgger corpus is 49% bar and 13% bearoff; the reference corpus is 60%
contact and has no bearoff at all. Reweighting `val.npz`'s per-phase ER to
the reference mix gives **0.003759**, not 0.005994.

### Within-phase

| phase | val.npz ER | SE | ref ER | SE | ratio | z |
|---|---|---|---|---|---|---|
| contact | 0.004267 | 0.000198 | 0.006903 | 0.000859 | 1.62x | +2.99 |
| bar | 0.003028 | 0.000128 | 0.006392 | 0.001169 | 2.11x | +2.86 |
| race | 0.002947 | 0.000404 | 0.001693 | 0.000368 | 0.57x | -2.30 |
| bearoff | 0.000323 | 0.000048 | -- | -- | -- | -- |

### Decomposition

| component | value | share of gap |
|---|---|---|
| total gap (0.005994 - 0.003079) | 0.002915 | 100% |
| phase mix (0.003759 - 0.003079) | 0.000680 | 23.3% |
| within-phase (0.005994 - 0.003759) | 0.002235 | 76.7% |

**H1 explains 23%, H2 explains 77%.** The corpus val split is not merely
phase-skewed; within contact and bar it is 1.6-2.1x easier than real play,
and within race it is 1.7x harder.

## What this means

1. P4's real policy ER is about **0.006**, not 0.003. Every F8-41..F8-44 arm
   comparison used the 0.003-scale number.
2. The bias is a **distribution** bias, not a mix bias. Reweighting cannot
   fix it; only evaluating on a representative sample can.
3. The reference corpus is the honest measure but has only 1000 cases and no
   bearoff. A representative evaluation set needs bearoff positions too.
4. The DAgger corpus is self-play derived: its positions are the ones the
   model's own play produced, which is exactly the subset it plays well.
   That is the mechanism.

## Files

* `phase_er.py` -- per-phase ER of P4 on `val.npz` (from the `.pt` checkpoint).
* `ref_phase_er.py` -- per-phase ER of P4 on the reference corpus, grouped
  from `ml/artifacts/f844/value_diag_P4.json` `perCase["policy"]`.
* `phase_er.json`, `ref_phase_er.json` -- the numbers above.

## 3. The reference corpus has no bearoff at all

`reference_corpus_v3.json` `cases` = contact 600, bar 250, race 150. Real play
is 43.3% contact / 32.3% bar / 7.2% race / **17.1% bearoff**. So the ER
measure had zero bearoff coverage.

The 508 bearoff cases in v3's `diagnostic` block were split out into
`bearoff_eval.json` and P4 was measured there with `value_diag` at 2-ply.

| phase | corpus val ER | real-play ER | ratio |
|---|---|---|---|
| contact | 0.004267 | 0.006903 | 1.62x |
| bar | 0.003028 | 0.006392 | 2.11x |
| race | 0.002947 | 0.001693 | 0.57x |
| **bearoff** | **0.000323** | **0.001673** | **5.18x** |

Bearoff ER 0.001673 [0.000886, 0.002577], exact match 0.669. By source:
gnubg2 0.001538 (n=264), self 0.001731 (n=227), random 0.003000 (n=17) -- the
gap is not a source-mix artefact.

### Real-play-weighted ER

| set | weighted ER |
|---|---|
| reference corpus + bearoff block | **0.005467** |
| `val.npz` | 0.003096 |
| ratio | **1.77x** |

P4's honest real-play ER is about **0.0055**, not 0.0031. Bearoff is the phase
where the corpus val split is most wrong (5.2x) -- and it is the only metric
that measured F8-42's bearoff regression.

## 4. Consequence

Arm comparisons from now on use a representative set that includes bearoff.
v3's 60% contact choice is right for *diagnosis*, wrong for *representation*.

## Files (continued)

* `bearoff_eval.py`, `bearoff_eval.json` -- the 508-case bearoff block.
* `realplay_er.py`, `realplay_er.json` -- real-play-weighted ER.
* `value_diag_P4_bearoff.json` -- P4 on the bearoff block (2-ply).