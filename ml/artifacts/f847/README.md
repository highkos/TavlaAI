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

## 5. A representative evaluation set (v4)

Both biases -- phase mix and within-phase difficulty -- have the same fix: a
set sampled with real-play phase shares. `eval_v4.py` draws 1599 cases from
v3's `cases` + `diagnostic` pools at contact 0.433 / bar 0.323 / race 0.072 /
bearoff 0.171. The `self` source is excluded: those positions are the model's
own play, i.e. the DAgger bias itself. The bearoff pool is only 281 cases, so
n cannot grow past ~1600.

P4 on this set (`value_diag_P4_v4.json`, 2-ply):

| phase | n | share | ER | SE |
|---|---|---|---|---|
| contact | 693 | 0.433 | 0.006818 | 0.001013 |
| bar | 517 | 0.323 | 0.003598 | 0.000564 |
| race | 115 | 0.072 | 0.006078 | 0.003097 |
| bearoff | 274 | 0.171 | 0.001661 | 0.000592 |
| **total** | 1599 | 1.000 | **0.004840** | 0.000531 |

Policy ER 0.004840 [0.003867, 0.005950], exact match 0.754.

Three estimates side by side:

| method | ER |
|---|---|
| the corpus's own val split (`val.npz`) | 0.003079 |
| v3 + bearoff block, real-play weighted | 0.005467 |
| **representative set v4 (direct measurement)** | **0.004840** |

The two independent estimates (0.005467 weighted, 0.004840 direct) agree to
within ~1.2 SE. The bearoff block also agrees across two independent samples:
0.001673 on the 508-case block, 0.001661 on v4's 274 cases.

So P4's honest real-play ER is **~0.0048-0.0055**, and the corpus val split
understates it by **1.6-1.8x**.

**Open risk.** v3's `leakFilter` block reports `trainingHashes: 0` -- the
reference corpus was never actually filtered against the training set. A leak
would make the reference ER *smaller*, so 1.6-1.8x is a **lower bound**.

### Is v4's bar ER biased?

v4's bar ER (0.003598) came out 1.8x below the reference corpus's (0.006392).
To test whether that is a bias, `diagbar.py` drew a uniform 800-case sample
from v3's `diagnostic` bar pool (2807 non-`self` cases) and P4 was measured on
it with the same protocol.

| sample | n | bar ER | 95% CI |
|---|---|---|---|
| v3 `cases` bar | 250 | 0.006392 | SE 0.001169 |
| v3 `diagnostic` bar | 800 | 0.005246 | [0.003964, 0.006670] |
| v4 bar | 517 | 0.003598 | [0.003867, 0.005950] |

All three overlap. The cause is the heavy tail: the bar ER median is 0, the
maximum 0.224, so in a 517-case sample a single case moves the mean by
0.00043. Bar ER is **noisy, not biased**.

The pool mean is (250 x 0.006392 + 2807 x 0.005246) / 3057 = 0.005340.
Combining that with v4's other phases gives a total of 0.005368 -- right next
to the weighted estimate (0.005467). So the honest number is **0.0048-0.0055**
and v4's 0.004840 sits at the low end of that range.

Consequence: bar ER alone cannot select an arm. Use the total ER and the
`--per-case` paired comparison.

## Files (continued)

* `bearoff_eval.py`, `bearoff_eval.json` -- the 508-case bearoff block.
* `realplay_er.py`, `realplay_er.json` -- real-play-weighted ER.
* `value_diag_P4_bearoff.json` -- P4 on the bearoff block (2-ply).
* `eval_v4.py`, `eval_v4.json` -- the representative evaluation set (1599 cases).
* `value_diag_P4_v4.json` -- P4 on v4 (2-ply, `--per-case`).
* `diagbar.py`, `value_diag_P4_diagbar.json` -- the bar-noise check (800 cases).
