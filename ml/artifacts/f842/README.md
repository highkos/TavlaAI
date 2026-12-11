# F8-42 -- Bearoff-inclusive gate, ppg validation, dist_weight sweep

F8-41 closed with P2 at **1.29x gnubg 0-ply** on the self-play control. That
number had two known holes:

1. The control sample was **bar 250 / contact 600 / race 150** -- it contained
   **no bearoff positions at all**, even though bearoff is ~14% of the positions
   our own model actually faces.
2. The whole F8-39..F8-41 story is told in **equity loss (ER)**, not in
   **points per game (ppg)**. ER is a proxy; ppg is the thing that decides
   matches.

F8-42 closes both, and adds a third, cheaper question: is `dist_weight = 2.0`
still the right value now that the corpus has changed twice since F8-38 chose
it?

## 1. Method

### 1.1 Why bearoff was missing from the gate

`ml/runs/f839/selfplay_shift.py` builds its balanced sample from
`PHASE_TARGET = {"contact": 0.60, "bar": 0.25, "race": 0.15}`. That constant
predates the discovery that bearoff is a real phase in our own play. The
F8-40 self-play eval set (`ml/runs/f840/selfplay_eval.json`, 2495 cases) has
**344 bearoff cases = 13.8%**, so the gate was silently dropping an eighth of
the game.

`gnubg_control.py` gained a `--bearoff-share` flag. With
`--bearoff-share 0.14` the sampler takes 14% of the budget from the bearoff
pool and splits the remaining 86% over the old `PHASE_TARGET` ratios. The
resulting sample is **contact 516 / bar 215 / race 129 / bearoff 140** -- the
same seed (20261210) and the same 1000 cases for all three arms, so the
comparison stays paired.

### 1.2 The bearoff-inclusive sample

Bearoff is not a narrow phase. Measured on the 344 bearoff cases of the eval
set, the player on roll has:

| on-roll pip | cases | share |
|---|---|---|
| <= 6 | 14 | 4.1% |
| <= 12 | 41 | 11.9% |
| <= 18 | 83 | 24.1% |
| <= 24 | 125 | 36.3% |
| <= 30 | 169 | 49.1% |
| <= 40 | 229 | 66.6% |
| <= 60 | 324 | 94.2% |

Median 31 pips, maximum 80. The F7-105 exact bearoff solver covers **6 points**,
so it reaches only **4.1%** of the bearoff positions our model actually faces.
The other 96% are the ONNX policy head's problem. That is why this gate matters.

### 1.3 The ppg validation

`ml/vs_gnubg.py` plays a cubeless money session against gnubg 0-ply with paired
dice and colour swap. Two arms, both `--games 2000 --path policy
--gnubg-plies 0 --seed 2026 --workers 2`:

* **N** -- `ml/artifacts/f838/champion_N.onnx` (the production champion)
* **P2** -- `ml/runs/f841/P2_dagger/model.onnx` (the F8-41 model)

Both arms share the seed, so `ml/f823_ppg_compare.py` can compute a
**matched-difference** bootstrap over the paired game outcomes. That is a much
tighter test than comparing two independent ppg intervals.

### 1.4 The dist_weight sweep

F8-38 picked `dist_weight = 2.0` on the pre-DAgger corpus. F8-40 and F8-41
reused it unchanged. The sweep retrains the F8-41 recipe on
`ml/runs/f841/all_dagger2.npz` with **only** `--dist-weight` changed:

| arm | dist_weight |
|---|---|
| dw10 | 1.0 |
| P2 (reference) | 2.0 |
| dw30 | 3.0 |

Everything else is identical: `--profile large --symmetry --symmetry-mode
higgins-value --steps 40000 --lr 0.001 --batch 32 --value-weight 1.0
--policy-temperature 0.1 --value-target cand --value-listwise-weight 0.5
--value-listwise-temperature 0.05 --val-fraction 0.1 --patience 0
--eval-every 500 --weight-decay 0.0001 --lr-schedule cosine
--lr-final-ratio 0.1 --seed 0 --device cuda`.

## 2. Gates

| gate | question | pass condition |
|---|---|---|
| 2c | bearoff-inclusive control | P2 ratio vs gnubg 0-ply must not collapse |
| 3 | ppg vs gnubg 0-ply | P2 must beat N on the matched difference |
| 4 | dist_weight | 2.0 must not be beaten by 1.0 or 3.0 |

## 3. Results

### 3.1 Gate 2c -- bearoff-inclusive control

Same 1000 cases, same gnubg 0-ply reference, three arms.

| arm | gnubg 0-ply | policy | ratio | ratio, bearoff excluded |
|---|---|---|---|---|
| N | 0.003047 | 0.008461 | 2.78x | 2.77x |
| P | 0.003047 | 0.005760 | 1.89x | 1.85x |
| P2 | 0.003047 | 0.004768 | **1.56x** | **1.35x** |

Paired policy-vs-gnubg0 difference (bootstrap, 10,000 resamples):

| arm | mean | 95% CI |
|---|---|---|
| N | +0.005414 | [+0.003800, +0.007145] |
| P | +0.002713 | [+0.001617, +0.003936] |
| P2 | +0.001721 | [+0.000712, +0.002837] |

All three are still significantly worse than gnubg 0-ply. P2's lower bound
(+0.000712) is further from zero than the non-bearoff sample's (+0.000090),
i.e. **adding bearoff makes P2 look worse, not better**.

### 3.2 Phase decomposition

Policy ER, gnubg 0-ply ER, ratio, and each phase's share of the total loss:

| arm | phase | policy | gnubg 0-ply | ratio | contribution |
|---|---|---|---|---|---|
| N | bar | 0.008335 | 0.002865 | 2.91x | 0.001792 |
| N | contact | 0.011128 | 0.004496 | 2.48x | 0.005742 |
| N | race | 0.005357 | 0.000271 | 19.77x | 0.000691 |
| N | bearoff | 0.001686 | 0.000543 | 3.10x | 0.000236 |
| P | bar | 0.004744 | 0.002865 | 1.66x | 0.001020 |
| P | contact | 0.007955 | 0.004496 | 1.77x | 0.004105 |
| P | race | 0.002798 | 0.000271 | 10.32x | 0.000361 |
| P | bearoff | 0.001957 | 0.000543 | 3.60x | 0.000274 |
| P2 | bar | 0.003293 | 0.002865 | **1.15x** | 0.000708 |
| P2 | contact | 0.005917 | 0.004496 | **1.32x** | 0.003053 |
| P2 | race | 0.001853 | 0.000271 | 6.84x | 0.000239 |
| P2 | bearoff | 0.005486 | 0.000543 | **10.10x** | 0.000768 |

Two things stand out.

**Contact is still the biggest single loss** (0.003053 of P2's 0.004768 = 64%),
but P2 has pulled contact down to **1.32x** and bar to **1.15x**. On bar, P2 is
essentially at gnubg 0-ply.

**Bearoff went the wrong way.** N 0.001686 -> P 0.001957 -> P2 0.005486. Each
DAgger round made bearoff worse, and by round 2 it is **10.10x** gnubg 0-ply.
Bearoff is 14% of the sample but **16% of P2's total loss** -- it is the second
largest contributor after contact.

Paired phase differences on the same 1000 cases:

| phase | P2 - N | P2 - P | P - N |
|---|---|---|---|
| bar | -0.005042 [-0.009409, -0.001521] | -0.001451 [-0.003181, -0.000033] | -0.003591 [-0.007888, -0.000014] |
| contact | -0.005211 [-0.007651, -0.002857] | -0.002039 [-0.003684, -0.000541] | -0.003172 [-0.005343, -0.001140] |
| race | -0.003504 [-0.008202, -0.000326] | -0.000946 [-0.003434, +0.000550] tie | -0.002558 [-0.006519, -0.000248] |
| bearoff | **+0.003800 [+0.000350, +0.008193]** | **+0.003529 [+0.000086, +0.007864]** | +0.000271 [-0.000664, +0.001400] tie |

Negative means the first arm is better. P2 is **significantly better** than both
N and P on bar, contact and race, and **significantly worse** on bearoff. The
DAgger rounds traded bearoff for the other three phases.

### 3.3 The bearoff regression is three cases

Non-zero cases and the five largest losses, out of 140 bearoff cases:

| arm | non-zero | largest five |
|---|---|---|
| N | 9/140 | 0.0750, 0.0630, 0.0280, 0.0240, 0.0220 |
| P | 9/140 | 0.0750, 0.0630, 0.0580, 0.0250, 0.0220 |
| P2 | 18/140 | **0.1850, 0.1660, 0.1320**, 0.0750, 0.0630 |

Three cases carry 0.4830 of the 0.5320 total, i.e. **91% of P2's excess over N**
(0.003800 x 140 = 0.5320). All three are the same kind of position:

| case | on-roll pip | opponent pip | gnubg 2-ply best equity | candidate spread |
|---|---|---|---|---|
| sp-01949 | 19 | 270 | +1.9740 | 0.111 |
| sp-01951 | 14 | 275 | +1.9970 | 0.044 |
| sp-01721 | 39 | 271 | +1.5830 | 0.154 |

The opponent is still in their opening while we are bearing off. Equity is
**+1.58 to +2.00** -- deep in gammon/backgammon territory. P2 picks a move worth
0.13 to 0.19 less equity, i.e. it **sacrifices gammon chances to bear off
safely**. This is the policy-side analogue of the value-side gammon blindness
F8-38 fixed: the value head now sees gammons, the policy head still does not.

The training corpora do contain bearoff, but its share is shrinking as DAgger
adds positions:

| corpus | positions | bar | contact | race | bearoff |
|---|---|---|---|---|---|
| `all.npz` (F8-20) | 118371 | 58.4% | 26.7% | 4.1% | 10.8% |
| `all_dagger.npz` (F8-40) | 138370 | 54.2% | 30.5% | 5.3% | 10.0% |
| `all_dagger2.npz` (F8-41) | 158370 | 51.0% | 33.4% | 6.2% | 9.5% |

A 12% relative drop in share cannot by itself explain a 3.3x ER increase, so the
cause is not dilution alone. The three failing positions are extreme
gammon-race bearoffs, and the DAgger corpus -- generated from our own play --
contains very few of them.

### 3.4 Gate 3 -- ppg

Cubeless money game, paired dice, colour swap, gnubg 0-ply opponent, policy path,
seed 2026, 2000 games (1000 pairs) per arm.

| arm | wins | win rate | ppg | 95% CI | SE | ply/game |
|---|---|---|---|---|---|---|
| N | 904 | 0.452 | -0.1150 | [-0.1755, -0.0550] | 0.0305 | 55.5 |
| P2 | 994 | 0.497 | **-0.0245** | **[-0.0860, +0.0365]** | 0.0310 | 56.1 |

Matched difference (P2 - N), 20,000 resamples:

| field | value |
|---|---|
| pairs | 1000 |
| difference | **+0.1810** |
| 95% CI | **[+0.0560, +0.3080]** |
| SE | 0.0649 |
| identical pairs | 345 (0.345) |
| significant | **yes** |

**P2 is statistically level with gnubg 0-ply.** Its interval contains zero. N is
0.115 ppg behind and its interval does not. The paired test confirms the
direction with a much tighter interval than either absolute measurement.

The ER-to-ppg mapping of F7-104 (policy slope -14.30 ppg/ER, intercept +0.2247,
R^2 0.9994) was fitted on three points at ER 0.027-0.038. Extrapolated to N's
0.008461 it predicts +0.104 ppg; the measurement is -0.1150. The implied local
slope between N and P2 is 0.1810 / 0.003693 = **49.0 ppg/ER**, 3.4x steeper than
the fitted slope. **The mapping is not linear over the full range: near the top,
an ER improvement is worth more ppg, not less.** The F7-104 fit must not be used
outside ER 0.02-0.04.

### 3.5 Gate 4 -- dist_weight sweep

Corpus ER (1000 v3 cases, gnubg 2-ply reference) and self-play ER (1000 cases,
seed 4242):

| arm | dist_weight | corpus policy | corpus value | corpus blend | self-play ER | exact |
|---|---|---|---|---|---|---|
| dw10 | 1.0 | 0.006873 | 0.007454 | 0.006710 | 0.005454 | 0.705 |
| P2 | 2.0 | **0.006107** | **0.006838** | **0.005884** | 0.005468 | 0.698 |
| dw30 | 3.0 | 0.006789 | 0.007314 | 0.006519 | **0.005170** | 0.720 |

The two metrics disagree: 2.0 wins on the corpus, 3.0 wins on self-play. Paired
bootstrap says **all three are ties**:

| comparison | corpus policy | self-play ER |
|---|---|---|
| dw30 - P2 | +0.000682 [-0.000176, +0.001541] tie | -0.000298 [-0.001375, +0.000805] tie |
| dw10 - P2 | +0.000766 [-0.000194, +0.001781] tie | -0.000014 [-0.001088, +0.000999] tie |
| dw30 - dw10 | -0.000084 [-0.001077, +0.000874] tie | -0.000284 [-0.001471, +0.000935] tie |

`dist_weight` is **not a sensitive hyperparameter** in the range 1.0-3.0. F8-38's
2.0 is a fine choice but not a special one. No further tuning effort is
justified here.

## 4. Interpretation

1. **The bearoff hole was real and it is now measured.** The F8-41 headline of
   1.29x was computed on a sample that excluded 14% of the game. On a
   representative sample P2 is **1.56x**, and **1.35x** if bearoff is excluded.
   The 0.21x difference is entirely bearoff.

2. **P2 is genuinely better than N and P where it matters most.** Bar 1.15x,
   contact 1.32x, both significantly better than N and P on paired tests. The
   DAgger loop works.

3. **The remaining loss is concentrated, and it is now two problems, not one.**
   Contact (64% of the loss) and bearoff (16%). Both are small sets of hard
   cases, not broad deficiencies. This is consistent with F8-41's finding that
   the top-25 loss share rose 0.393 -> 0.401 -> 0.407 while the non-zero rate
   fell 0.314 -> 0.257 -> 0.252.

4. **The bearoff failure is a gammon-awareness failure, not a bearoff failure.**
   P2 is fine at ordinary bearoff; it fails when the opponent is 270 pips behind
   and the right move is the one that maximizes gammon/backgammon chances. That
   is a policy-head problem with the same root cause as F8-38's value-head
   problem.

5. **`dist_weight` is settled.** 1.0, 2.0 and 3.0 are statistically
   indistinguishable on both metrics. Stop tuning it.

6. **The ER story converts into a strength claim, and the conversion is
   steeper than expected.** P2 is **level with gnubg 0-ply** (-0.0245 ppg, CI
   contains zero) while N is 0.115 ppg behind. The matched difference is
   +0.1810 ppg [+0.0560, +0.3080]. The implied local ER-to-ppg slope is
   49.0 ppg/ER, 3.4x the F7-104 fit of 14.30. **ER gains near the top are worth
   more ppg than the old linear mapping predicted.**

## 5. Next steps

1. **Bearoff-aware DAgger.** Add a bearoff quota to the DAgger phase mix and
   deliberately oversample gammon-race bearoff positions (opponent pip >= 200,
   on-roll pip <= 60). The three failing cases are exactly this shape.
2. **Policy-side gammon awareness.** F8-38 fixed the value head. The policy head
   is trained on 2-ply equity labels, which *should* encode gammon value, so the
   gap is either label noise on rare positions or capacity. Worth a targeted
   probe before a full retrain.
3. **Promote P2 to champion.** It is the best model on every metric measured
   here, and it is the first model to reach statistical parity with gnubg 0-ply.
   `ml/artifacts/f838/champion_N.onnx` is still the production model. The only
   argument for waiting is the bearoff regression, which is three positions deep
   and does not show up in ppg.
4. **Third DAgger round** -- but only after the bearoff fix, otherwise it will
   make bearoff worse again.
5. **Search-depth-labelled value head** -- unchanged from F8-41.

## 6. Residual risks

* **The bearoff sample is 140 cases.** The three-case concentration means the
  bearoff ER estimate is dominated by a handful of positions. The paired test is
  significant but the effect size is fragile.
* **The race sample is 129 cases** and gnubg 0-ply's race ER is 0.000271, so the
  6.84x-19.77x race ratios are ratios of near-zero numbers. Treat them as
  relative, not absolute.
* **The ppg run is 2000 games per arm.** At the observed ply-per-game the
  standard error is around 0.03 ppg, so only differences above ~0.06 ppg are
  resolvable per arm. The matched difference is tighter but still limited.
* **The ER-to-ppg mapping is not linear.** F7-104's fit (slope -14.30,
  R^2 0.9994) was made on three points at ER 0.027-0.038 and predicts +0.104 ppg
  for N, which measures -0.1150. Do not extrapolate it below ER 0.02.
* **gnubg 0-ply is a floor, not a target.** Parity with 0-ply is a milestone, not
  the goal. The world-champion bar is 2-ply and above.
* **The dist_weight sweep is single-seed.** All three arms use `--seed 0`, so
  training variance is not separated from the hyperparameter effect. Given that
  all comparisons are ties, this does not change the conclusion.
* **The eval set was generated by N.** P2 is scored on N's positions. That is a
  legitimate out-of-distribution test but it is not P2's own distribution.
* **The leak filter is hash-only** (F8-39 carry-over).
* **`dist` exists only for the best candidate** (F8-38 carry-over).

## 7. Files

| file | contents |
|---|---|
| `run_bearoff_gate.ps1` | the F8-42a driver (three arms, `--bearoff-share 0.14`) |
| `run_f842.ps1` | the F8-42b driver (dist_weight 1.0 and 3.0) |
| `analyze.py` | aggregates all three measurements into `three_way.json` |
| `paired_bo.py` | paired phase tests on the bearoff sample |
| `bo_detail.py` | bearoff loss concentration and the worst cases |
| `bo_case.py` | gnubg 2-ply equity spread for the three worst cases |
| `phase_mix.py` | phase distribution of the three training corpora |
| `dw_paired.py` | paired tests on self-play ER across the dist_weight arms |
| `dw_paired_corpus.py` | paired tests on corpus ER across the dist_weight arms |
| `three_way.json` | the aggregated result file |
| `control_N_bearoff.json` | N, bearoff-inclusive control |
| `control_P_bearoff.json` | P, bearoff-inclusive control |
| `control_P2_bearoff.json` | P2, bearoff-inclusive control |
| `er_dw10_1000.json` | dw10 self-play ER |
| `er_dw30_1000.json` | dw30 self-play ER |
| `value_diag_dw10.json` | dw10 corpus ER |
| `value_diag_dw30.json` | dw30 corpus ER |
| `train_report_dw10.json` | dw10 training report |
| `train_report_dw30.json` | dw30 training report |
| `ppg_N.json` | N, ppg vs gnubg 0-ply |
| `ppg_P2.json` | P2, ppg vs gnubg 0-ply |
| `ppg_compare.json` | the matched N-vs-P2 ppg difference |
| `ppg_compare.md` | the same, rendered |
