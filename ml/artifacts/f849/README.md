# F8-49 -- do 3-ply labels carry information the model lacks?

F8-46 planned a long training run first and 3-ply re-labelling afterwards, on
the theory that the model would converge to the 2-ply label ceiling and then
need deeper labels to go further. F8-46a ran that long training (P5, 500000
steps). This phase tests the premise directly: **are the 2-ply labels actually
the binding constraint?**

The answer is no, and the measurement is unambiguous.

## 1. What was measured

Three label sets on the **same** 1000 positions (`diag_positions.json`, seed
9000, `max_plies` 40):

| set | labeler | positions | candidates | masked |
|---|---|---|---|---|
| `probe_eval.npz` | `eval_afterstates(plies=2)` | 1000 | 21784 | 0.000 |
| `diag_2ply.npz` | `hint --plies 2` (training labels) | 1000 | 21784 | 0.343 |
| `diag_3ply.npz` | `hint --plies 3` | 878 | 13973 | 0.280 |

`eval_afterstates(plies=2)` is the reference the ER metric scores against
(`value_diag.DEFAULT_PLIES = 2`), so it is the ground truth for this question.

## 2. Cost and coverage

| labeler | s/position | positions kept | candidates kept |
|---|---|---|---|
| `hint --plies 2` | 0.59 | 1000/1000 | 21784/21784 |
| `hint --plies 3` | 4.34 | 878/1000 | 13973/21784 |
| `eval_afterstates(plies=2)` | 0.55 | 1000/1000 | 21784/21784 |

3-ply `hint` is **7.4x** slower than 2-ply and, worse, it is *lossy*: 122
positions were dropped and the dropped ones are exactly the high-candidate
contact positions (3-ply `hint` hits the 60 s timeout there). The surviving
878 are biased toward race/bearoff. A 3-ply corpus built this way would not be
comparable to the 2-ply corpus -- it would differ in candidate mask as well as
in label value.

Extrapolating 4.34 s/position to the 164370-position corpus gives **198 hours**
(~8 days) of wall clock at 12-way parallelism. gnubg is not CPU-bound here
(10-12 concurrent `gnubg-cli` processes each accumulate only tens of seconds of
CPU), so more shards do not help.

`eval_afterstates(plies=2)` is the interesting alternative: same speed as
2-ply `hint`, full coverage, no masking, and its labels *are* the reference.

## 3. The label ceiling

`labelCeiling` = the ER a perfect imitator of a label set would score against
the 2-ply eval reference.

| label set | label ceiling | positions |
|---|---|---|
| `hint --plies 2` | **0.000026** | 1000 |
| `hint --plies 3` | 0.001488 | 863 |

The 2-ply labels are **essentially perfect** against the 2-ply reference: the
move `hint --plies 2` picks is the `eval`-optimal move in all but a handful of
cases. There is no label error to remove.

3-ply labels score 57x *worse* against the same reference, because 3-ply and
2-ply disagree on 8.8% of positions (`bestMoveAgreement2v3 = 0.912`) and the
reference is 2-ply. Under a 2-ply yardstick, 3-ply labels are a regression.

## 4. The model is nowhere near the ceiling

| arm | ER vs eval 2-ply | ER vs hint 2-ply | ER vs hint 3-ply |
|---|---|---|---|
| P4 | 0.005237 | 0.005238 | 0.005616 |
| P5 | 0.005143 | 0.005138 | 0.005517 |

Two things follow.

First, `erVsEval2` and `erVsHint2` are identical to four decimals. The labels
and the reference are the same thing, so the model's error is **not** label
error.

Second, the model is equally far from the 3-ply labels (0.0055) as from the
2-ply labels (0.0051). Its error is **label-independent**: it is the model's
own approximation error, and swapping the target does not touch it.

The model sits 200x above the 2-ply label ceiling (0.0051 vs 0.000026).

## 5. In-sample vs out-of-sample

2000 positions sampled from the training corpus `all_dagger3c.npz`, scored
against the labels stored in the same file:

| arm | in-sample ER | out-of-sample ER (selfplay) | gap |
|---|---|---|---|
| P4 | 0.003698 | 0.005114 | +38% |
| P5 | 0.003554 | 0.004183 | +18% |

The model cannot fit its own training labels below 0.0035. That is 137x the
label ceiling, on data it has seen. So the residual is a **fit** limit
(capacity / features / objective), not a data or label limit.

P5's in-sample ER is only 4% better than P4's, but its out-of-sample ER is 18%
better. The extra 300000 steps bought **generalisation**, not fit.

## 6. F8-46a: the long training run

P5 = P4 with one variable changed, steps 200000 -> 500000.

| metric | P4 | P5 | change |
|---|---|---|---|
| bestStep | 197000/200000 | 491000/500000 | still turning |
| bestValCe | 0.121641 | 0.120590 | -0.9% |
| corpus ER (ref_v3) | 0.00747 | 0.00734 | -1.7% |
| selfplay ER | 0.005114 | 0.004183 | **-18.2%** |
| bearoff control ER | 0.004623 | 0.004489 | -2.9% |
| ppg vs gnubg 2-ply | -0.1335 | -0.1220 | +0.0115 (0.27 SE) |

valCe had still not turned at 491000/500000, so the budget is not exhausted --
but the ER evidence says the remaining headroom is in generalisation, not in
label depth.

The ppg measurement is the one that does *not* resolve the change:

| arm | ppg | 95% CI | win rate | mean plies |
|---|---|---|---|---|
| P4 | -0.1335 | [-0.1925, -0.0745] | 0.4530 | 56.28 |
| P5 | -0.1220 | [-0.1815, -0.0635] | 0.4575 | 56.73 |

2000 games each, seed 2026, `--gnubg-plies 2 --workers 2`. P5 is nominally
0.0115 ppg better, but the unpaired standard error of that difference is
0.0427, so the difference is 0.27 SE -- a tie. This is the same power problem
F8-45 documented: the ppg gate's SE is ~0.03 and the gap to gnubg 2-ply is
~0.13, so it can only see changes of order 0.06 ppg or larger. A 0.0115 ppg
change is invisible to it. The ER measurements above are the informative ones.

## 7. Conclusion

**3-ply re-labelling is not the next step.** The reasoning:

1. The 2-ply labels are already at the 2-ply reference ceiling (0.000026).
   There is no label error for deeper labels to fix.
2. The model is 200x above that ceiling, and equally far from 2-ply and 3-ply
   labels. Its error does not depend on which labels it is given.
3. Even in-sample, on its own training data, the model is 137x above the
   ceiling. The limit is fit, not labels.
4. 3-ply `hint` labelling costs 198 hours, drops 12% of positions with a
   contact/race bias, and loses 36% of candidates. It would also change the
   candidate mask, confounding any A/B comparison.

The F8-46 plan assumed the model would converge to the label ceiling and then
need deeper labels. It converged to 0.0035 in-sample instead, which is far from
the ceiling. The premise was wrong, and the measurement says so before 198
hours were spent.

What the evidence does point at:

* **Fit.** In-sample ER 0.0035 with 164370 positions and a 512x512x512 net.
  More capacity, a longer schedule without early stopping on valCe, or a
  loss that targets ER directly are all candidates.
* **Features.** 221 dimensions may not separate near-equal candidates. This is
  the one place where deeper *evaluation* could still matter -- but it would
  have to be tested as a feature change, not as a label change.
* **Data.** P5's 18% out-of-sample gain from more steps suggests the model is
  still under-trained relative to its capacity; more positions may pay off
  more than deeper labels.

`eval_afterstates(plies=2)` is worth adopting as the labeler regardless: it is
as fast as `hint --plies 2`, has full coverage, and removes the candidate
masking (0.343 on the diag set, 0.640 on the training corpus) that currently
discards most of the training signal.

## 8. Files

| file | contents |
|---|---|
| `ml/artifacts/f849/label_eval.py` | `eval_afterstates` labeler (sharded) |
| `ml/artifacts/f849/diag_compare.py` | the comparison in sections 3-4 |
| `ml/artifacts/f849/insample_er.py` | the in-sample measurement in section 5 |
| `ml/artifacts/f849/run_diag.ps1` | 12-shard `hint` driver |
| `ml/artifacts/f849/build_positions.py` | builds `diag_positions.json` |
| `diag_compare.json` | section 3-4 numbers |
| `insample_er.json` | section 5 numbers |
| `probe_eval.json` | section 2 cost/coverage for `eval_afterstates` |
| `diag_2ply_merge.json`, `diag_3ply_merge.json` | labeler stats |
| `ppg_P4_2ply.json`, `ppg_P5_2ply.json` | section 6 ppg measurements |
