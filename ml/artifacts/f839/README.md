# F8-39 -- Distribution shift: our model is out of distribution on its own positions

## 1. Purpose

F8-38 closed the value head's gammon blindness and produced champion N
(ER 0.006207 on the 1000-case gnubg corpus, better than gnubg 0-ply's
0.006912). Yet N's playing strength against gnubg 2-ply is still about
-0.21 ppg. This experiment asks why the ER number and the playing
strength disagree.

The suspicion: the evaluation corpus is **gnubg 2-ply self-play**
(`sourceCounts` = `{gnubg2: 950, self: 0, random: 50}`). Our model plays
at roughly 0-ply strength, so the positions it reaches in its own games
are positions gnubg 2-ply would never create. If those positions are
outside the training distribution, the corpus ER **understates** the
real in-game error rate.

## 2. Method

Three measurements, all on champion N (`ml/artifacts/f838/champion_N.onnx`).

**2.1 Self-play generation.** 60 games of N vs N per set, two independent
sets (seeds 20261210 and 777), using `corpus2._play_game` with
`corpus2._model_chooser` (policy-head argmax, the product's
`ArgMaxCandidate`). Deduplicated by canonical board hash.

| set | games | decisions | unique cases | contact | bar | race | bearoff | closed |
|---|---|---|---|---|---|---|---|---|
| A | 60 | 3072 | 2589 | 1267 | 779 | 185 | 347 | 11 |
| B | 60 | 3084 | 2604 | 1279 | 745 | 190 | 372 | 18 |

**2.2 Distribution classifier.** A 221-dim position descriptor (mean of
the case's afterstate vectors) is fed to an L2 logistic regression
trained to separate the 1000 gnubg-corpus cases from the self-play
cases. 5-fold cross-validated AUC. Reported both pooled and **within
each phase**, so the phase-mix difference cannot explain the result.

**2.3 ER on self-play positions.** 250 cases sampled per set, phase
balanced to the corpus proportions (contact 60% / bar 25% / race 15%),
measured against a gnubg 2-ply reference with a persistent session.

**2.4 The control that matters.** The same 250-case measurement is run
on a matched sample of the gnubg corpus, and **gnubg 0-ply's own ER is
measured on both samples with the identical code path**. If the
self-play positions were merely *harder*, gnubg 0-ply would degrade
there too. If gnubg 0-ply stays flat while we collapse, the positions
are not harder -- we are out of distribution.

## 3. Result 1 -- the distributions are almost perfectly separable

| scope | n (ref / self) | AUC | sd |
|---|---|---|---|
| pooled | 1000 / 2589 | **0.9904** | 0.0030 |
| contact only | 600 / 1267 | **0.9874** | 0.0033 |
| bar only | 250 / 779 | **0.9967** | 0.0009 |
| race only | 150 / 185 | **0.9840** | 0.0083 |

AUC 0.99 means a linear read-out of the 221-dim features separates the
two sets almost perfectly. This is not a phase-mix artifact: the
separation survives inside every phase.

Largest standardized mean differences (Cohen d, self-play minus corpus):

| feature | d | corpus mean | self-play mean |
|---|---|---|---|
| 17 | +0.970 | +0.101 | +0.518 |
| 173 | +0.951 | +0.094 | +0.565 |
| 169 | +0.753 | +0.391 | +0.750 |
| 21 | +0.690 | +0.409 | +0.702 |
| 3 | -0.669 | +0.493 | +0.101 |
| 177 | +0.667 | +0.155 | +0.480 |
| 18 | +0.667 | +0.037 | +0.252 |
| 13 | +0.661 | +0.185 | +0.470 |
| 191 | -0.645 | +0.532 | +0.107 |
| 52 | -0.643 | +0.146 | +0.041 |

## 4. Result 2 -- ER is 1.9x to 2.4x worse on our own positions

| set | n | overall | contact | bar | race |
|---|---|---|---|---|---|
| corpus (N) | 1000 | 0.006207 | 0.007068 | 0.004964 | 0.003327 |
| self-play A | 250 | **0.011848** | **0.016493** | 0.005387 | 0.004053 |
| self-play B | 250 | **0.014880** | **0.020060** | 0.009452 | 0.003289 |
| ratio A | | 1.91x | **2.33x** | 1.09x | 1.22x |
| ratio B | | 2.40x | **2.84x** | 1.90x | 0.99x |

The damage is concentrated in **contact**, the phase where the game is
decided. Bar and race are roughly unchanged.

Bootstrap CI on contact ER (20000 resamples):

| set | contact ER | 95% CI | excludes corpus 0.007068? |
|---|---|---|---|
| A | 0.016493 | [0.009767, 0.024360] | yes |
| B | 0.020060 | [0.011440, 0.031860] | yes |

The excess is concentrated, like every other loss in this project: in
set A, 44/150 contact cases are non-zero and the worst 5 carry 44% of
the contact loss. Removing the worst 10 leaves 0.005779 -- *below* the
corpus value. So the effect is "about ten positions per 150 where the
model has no signal", not a diffuse degradation.

## 5. Result 3 -- the control: the positions are not harder

Identical code path, identical 250-case phase-balanced sample, gnubg
2-ply reference, persistent sessions.

| sample | gnubg 0-ply ER | our policy ER | ratio |
|---|---|---|---|
| gnubg corpus | 0.005568 | **0.004776** | **0.86x** (we are better) |
| N self-play | **0.002452** | 0.011848 | **4.83x** (we are worse) |

Paired differences against gnubg 0-ply on the same cases:

| sample | policy - gnubg0 | 95% CI | verdict |
|---|---|---|---|
| gnubg corpus | -0.000792 | [-0.002888, +0.001236] | tie |
| N self-play | **+0.009396** | [+0.005096, +0.014252] | **worse** |

Difference-in-differences (20000 bootstrap resamples):

**+0.010188, 95% CI [+0.004908, +0.015928] -- significant.**

This is the decisive number. gnubg 0-ply is *better* on our self-play
positions (0.002452) than on its own corpus positions (0.005568), so
the positions are objectively **easier**, not harder. Our model is
nevertheless 4.8x worse there than gnubg 0-ply, while being 0.86x
(better) on the corpus.

## 6. Interpretation

The corpus ER of 0.006207 is a **best case measured on the teacher's
distribution**. In its own games the model's error rate is 0.012-0.015,
roughly double. That reconciles the ER number with the -0.21 ppg
playing strength: the model is not as good as its corpus ER suggests,
because it spends most of a real game in positions it created itself.

This is textbook **compounding error / covariate shift** in imitation
learning. The training set is gnubg 2-ply self-play; the model plays
worse than gnubg 2-ply; therefore the states it visits drift off the
training distribution; therefore its error there is higher; therefore
it drifts further.

It also explains three earlier negative results:

1. **Capacity and data scale did not help** (F7-129, 30k and 100k).
   Adding more gnubg-distribution data does not cover the states the
   model actually visits.
2. **1-ply search did not help** (F8-36, F8-37). Search re-uses the
   same value head, which is the thing that is wrong off-distribution.
3. **The oracle gap** (min of policy and value = 0.0021 vs 0.0062).
   Both heads fail on the *same* off-distribution positions, so a
   chooser between them cannot recover much.

## 7. The fix: DAgger

The standard remedy is DAgger (Ross, Gordon and Bagnell, 2011):
aggregate the learner's own visited states into the training set, label
them with the expert, and retrain. Concretely:

1. Play N vs N (and N vs gnubg 2-ply) to collect the states N actually
   reaches. Generation is cheap -- no gnubg needed, ~1 minute per 60
   games.
2. Label those states with gnubg 2-ply per-candidate equity and the
   6-class `dist` target, exactly as the existing corpus is labelled.
3. Mix into the training set (e.g. 118k corpus + 30k aggregated) and
   retrain with N's recipe (`dist_weight = 2.0`).
4. Re-measure on **both** corpora: the gnubg corpus (must not regress)
   and a fresh self-play set (must improve).

Success criterion: self-play contact ER falls from ~0.018 to below
0.010 while corpus ER stays at or below 0.0065.

Cost estimate: 30k positions x gnubg 2-ply at ~1.0 s/case over 6
workers is about 1.4 h of labelling, plus ~45 min of training.

## 8. Residual risks

- **n = 250 per self-play set.** The contact CI is wide
  ([0.0098, 0.0244] and [0.0114, 0.0319]). The direction is replicated
  across two independent sets and the difference-in-differences is
  significant, but the magnitude is uncertain.
- **The self-play sample is N's own style.** A different champion would
  produce a different distribution. The finding is about *this* model.
- **The 221-dim descriptor is a mean over afterstates.** It is a coarse
  position summary; a per-afterstate classifier might separate even
  better, so 0.99 is a lower bound on the separability.
- **Bearoff and closed phases are excluded** from the ER measurement
  (the corpus has none), but they are 13% of self-play positions. The
  real in-game error rate includes them.
- **DAgger can overfit to the current model's mistakes.** Each round
  shifts the state distribution; the standard practice is 2-3 rounds
  with fresh aggregation, not one.

## 9. Files

- `ml/artifacts/f839/README.md` -- this document
- `ml/artifacts/f839/selfplay_shift.py` -- `gen` / `shift` / `er` subcommands
- `ml/artifacts/f839/gnubg_control.py` -- the gnubg 0-ply control
- `ml/artifacts/f839/shift_N.json` -- classifier result
- `ml/artifacts/f839/er_selfplay_N.json`, `er_selfplay_N_b.json` -- self-play ER
- `ml/artifacts/f839/control_N.json`, `control_ref.json` -- the control