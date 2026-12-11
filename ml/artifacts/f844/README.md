# F8-44 -- Training budget, and the control gate has no power

F8-43 ended with an uncomfortable result: the arm that won every ER-based
measure (P3d) was the worst on ppg, and the arm that won ppg (P3c) was
mid-pack on the control gate. F8-44 asks why, and finds two answers that
matter more than the original question.

## 1. Every arm is undertrained

The F8-41 recipe stops at 40,000 steps. The validation curves say that is
far too early.

| arm | steps | bestStep | bestValCe | valCe at 40k |
|---|---|---|---|---|
| P3c | 40000 | 39000 | 0.126677 | 0.126874 |
| P3d | 40000 | **40000** | 0.123839 | 0.123839 |

P3d's best step is the **last** step. P3c's is the second-to-last. Neither
curve has turned over:

```
P3c  step   500 ce 0.264052
     step 12500 ce 0.147753
     step 24500 ce 0.133296
     step 36500 ce 0.127454
     step 40000 ce 0.126874   <- still falling
P3d  step   500 ce 0.248600
     step 12500 ce 0.142348
     step 24500 ce 0.129736
     step 36500 ce 0.124597
     step 40000 ce 0.123839   <- still falling, and it is the best step
```

`trainCe` 0.1223 against `valCe` 0.1267 is a 3.5% gap, so this is **not**
overfitting -- the model is capacity-limited and step-limited at the same
time. 40,000 steps at batch 32 is 1.28M samples over a 164K-position corpus,
about 7.8 epochs, for a 642K-parameter network. That is a very short run.

**Consequence: every arm comparison in F8-41, F8-42 and F8-43 was made
between models that had not converged.** The differences between P3, P3b,
P3c and P3d are differences between four points on four still-descending
curves, not between four converged models.

## 2. The control gate cannot separate the arms

F8-43 read the control ratios 1.51x (P3d) / 1.56x (P2) / 1.61x (P3c) as an
ordering, and then had to explain why ppg ordered them the other way. The
ordering is not real. Paired bootstrap on the per-case policy losses, same
1000-case sample, same seed:

| comparison | mean difference | 95% CI | verdict |
|---|---|---|---|
| P2 vs P3c | -0.000125 | [-0.001055, +0.000812] | **tie** |
| P2 vs P3d | +0.000155 | [-0.000710, +0.001044] | **tie** |
| P3c vs P3d | +0.000280 | [-0.000478, +0.001080] | **tie** |

All three arms are statistically indistinguishable on the control gate. The
spread of the means is 0.00028 against a CI half-width of about 0.0009.

The "paired" column in the F8-42 and F8-43 tables is a different quantity: it
is each arm's **excess over gnubg 0-ply**, so its significance means "this
arm is worse than gnubg 0-ply", not "this arm differs from another arm". Both
readings were in the same table and the distinction was not made explicit.

**So there is no inversion to explain.** The control gate is a tie; ppg is
the only gate that separates the arms, and it separates them by 0.063 ppg
(P3c -0.0135 against P3d -0.0765) with a per-arm standard error of 0.030.

The bearoff improvement is still real -- the bearoff-phase paired test
(P3d vs P2, -0.004157 [-0.008471, -0.000671]) is significant. It is simply
confined to 140 of 1000 cases and does not move the overall mean enough to
separate the arms.

## 3. The control sample's phase mix is wrong, but fixing it changes nothing

The control sample is 51.6% contact, 21.5% bar, 12.9% race, 14.0% bearoff.
That mix was chosen, never measured. `phase_mix.py` plays the champion
against gnubg 0-ply and records the phase of every decision **we** make:

| phase | real play | control sample | ratio |
|---|---|---|---|
| contact | 0.4326 | 0.516 | 0.84x |
| bar | **0.3229** | 0.215 | **1.50x** |
| race | 0.0724 | 0.129 | 0.56x |
| bearoff | 0.1710 | 0.140 | 1.22x |
| closed | 0.0010 | 0.000 | -- |

40 games, 994 decisions, champion P3c against gnubg 0-ply, seed 2026. The
sample **under-weights bar by 1.5x** and over-weights race by 1.8x. Bar is
the phase where P2 is strongest (1.15x) and P3d weakest (1.37x), so the
sample was flattering P3d.

Re-weighting the per-phase means by the real mix:

| arm | control-weighted | real-weighted | ratio |
|---|---|---|---|
| P2 | 0.004768 | 0.004695 | 0.985 |
| P3c | 0.004893 | 0.004634 | 0.947 |
| P3d | 0.004613 | 0.004394 | 0.953 |

The ranking does not change: P3d is still lowest. **The phase weighting is
not the explanation for the ppg disagreement.** The sample is mis-weighted
and should be fixed, but fixing it does not rescue the gate.

## 4. What is left

Three candidates remain, and F8-44 does not separate them:

1. **Equity loss is not game outcome.** The gate measures loss against gnubg
   2-ply per decision. A model can have a lower mean loss and still lose
   more games, because loss is averaged over decisions while ppg is decided
   by a handful of high-leverage ones.
2. **The ppg sample is small.** 2000 games, SE 0.030 per arm. P3c against
   P3d is 0.063 ppg, about 2 SE of the difference -- separable, but only
   just. P3c against P2 is 0.011 ppg, which is not separable at all.
3. **The arms are not converged** (section 1), so all of these comparisons
   are between transient states.

## 5. P4 -- the training-budget experiment

`run_f844a.ps1` retrains P3c's corpus (`all_dagger3c.npz`) with **one**
change: 200,000 steps instead of 40,000. Everything else is identical --
same profile, same symmetry mode, same weights, same seed, same cosine
schedule. If valCe drops materially and ppg improves, the training budget
was the binding constraint and every earlier arm comparison has to be redone
at the longer budget.

## 6. Files

| file | what it is |
|---|---|
| `phase_mix.py` | plays the champion against gnubg 0-ply and counts decision phases |
| `phase_mix.json` | the result: 40 games, 994 decisions |
| `paired_arms.py` | pairwise paired bootstrap on the control per-case losses |
| `reweight.py` | re-weights the control phase means by the real phase mix |
| `run_f844a.ps1` | P4: 200,000-step retrain of the P3c corpus |

## 7. Residual risks

- **The phase mix is 40 games.** 994 decisions is enough for a proportion to
  about +/-3 points, but the games are one seed and one opponent.
- **The pairwise control tests reuse the same 1000-case sample** as F8-42 and
  F8-43, so they inherit its mis-weighting. They are still valid as
  arm-to-arm comparisons because all arms see the same cases.
- **P4 changes one variable but not the schedule shape.** A 200,000-step
  cosine anneal is a different schedule from a 40,000-step one, so P4 is not
  a pure "more of the same".
- **The undertrained finding does not by itself explain the ppg gap.** It
  explains why the arms are close together; it does not explain why the
  closest-to-gnubg arm plays worst.