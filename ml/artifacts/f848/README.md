# F8-48 -- every arm on the representative set

F8-47 built a representative evaluation set (`ml/artifacts/f847/eval_v4.json`,
1599 cases, real-play phase shares, `self` excluded) and measured P4 on it.
This phase measures **every historical arm** on the same set and asks the
question F8-44 could not answer: does any single number rank the models?

## 1. The measurement

`value_diag.py --corpus ml/artifacts/f847/eval_v4.json --split all --plies 2
--cache ml/runs/f847/ref_v4.json --per-case`, one run per arm. The gnubg
2-ply reference is cached, so each arm costs only model inference.

| arm | ER | 95% CI | exact | bar | contact | race |
|---|---|---|---|---|---|---|
| **P4** | **0.004840** | [0.003867, 0.005950] | 0.754 | 0.003598 | 0.006818 | 0.006078 |
| P3 | 0.005689 | [0.004482, 0.007113] | 0.754 | 0.004632 | 0.007263 | 0.002557 |
| P | 0.005814 | [0.004604, 0.007253] | 0.741 | 0.004544 | 0.007688 | 0.003930 |
| P3c | 0.005814 | [0.004608, 0.007249] | 0.744 | 0.004750 | 0.007619 | 0.004478 |
| dw10 | 0.005817 | [0.004674, 0.007191] | 0.743 | 0.004547 | 0.007801 | 0.003304 |
| P2 | 0.005853 | [0.004640, 0.007284] | 0.743 | 0.005143 | 0.007784 | 0.001930 |
| dw30 | 0.005931 | [0.004715, 0.007383] | 0.740 | 0.004878 | 0.008131 | 0.003052 |
| P3d | 0.006014 | [0.004815, 0.007459] | 0.742 | 0.005135 | 0.008016 | 0.002670 |
| N | 0.006143 | [0.004919, 0.007593] | 0.741 | 0.005012 | 0.007465 | 0.004183 |
| P3b | 0.006208 | [0.004944, 0.007704] | 0.730 | 0.004621 | 0.008310 | 0.005713 |

The whole field spans 0.0048-0.0062 -- a 28% range. P4 is the only arm below
0.005, and it also has the highest exact-match rate (0.754, tied with P3).

## 2. Paired comparison

The unpaired CIs all overlap, so the ranking above is not by itself
significant. The paired bootstrap on the same 1599 cases is:

| pair | mean diff | 95% CI | significant |
|---|---|---|---|
| P4 - N | -0.001303 | [-0.002583, -0.000146] | yes |
| P4 - P3b | -0.001368 | [-0.002500, -0.000437] | yes |
| P4 - P3d | -0.001174 | [-0.002350, -0.000149] | yes |
| P4 - dw30 | -0.001091 | [-0.002291, -0.000033] | yes |
| P4 - dw10 | -0.000977 | [-0.002100, -0.000004] | yes (marginal) |
| P4 - P3c | -0.000974 | [-0.002095, -0.000060] | yes |
| P4 - P2 | -0.001013 | [-0.002223, +0.000074] | no |
| P4 - P | -0.000974 | [-0.002169, +0.000084] | no |
| P4 - P3 | -0.000849 | [-0.002040, +0.000168] | no |

P4 is significantly better than 6 of 9 arms and tied with 3 (P, P2, P3).
Pairing is what buys the resolution: the unpaired SE is ~0.0005, the paired
SE ~0.0005 on the difference but with the case-difficulty variance removed,
so a 0.001 effect becomes visible.

## 3. Does ER rank the arms?

> **Correction (section 6).** The rho = -1.0000 below is a single-set result.
> An independent replicate of the same design gives rho = -0.60. Read section
> 6 before using this ranking.

Five arms have a measured ppg against gnubg 0-ply:

| arm | ppg (0-ply) | ER (v4) |
|---|---|---|
| N | -0.1150 | 0.006143 |
| P3d | -0.0765 | 0.006014 |
| P2 | -0.0245 | 0.005853 |
| P3c | -0.0135 | 0.005814 |
| P4 | -0.0040 | 0.004840 |

**Spearman rho = -1.0000.** The ER ordering is exactly the ppg ordering.
This is the first measure in the project that ranks the arms correctly --
F8-44's valCe did not (P4 0.121540 vs P3c 0.121641, i.e. P4 better, but the
self-play ER went the other way), and F8-45's paired ppg gate could not
separate them at all.

But the *level* mapping is still not linear:

```
ER = 0.005373 - 0.007708 * ppg,  R2 = 0.5003,  implied -129.7 ppg/ER
```

R2 = 0.50 with a perfect rank correlation means the relationship is monotone
but strongly non-linear. The first four arms span 0.00033 ER for 0.10 ppg
(303 ppg/ER); P4 alone spans 0.00097 ER for 0.0095 ppg (10 ppg/ER). P4 is an
outlier: a small ppg gain bought a large ER gain.

So ER is a **rank** instrument, not a **level** instrument. That is exactly
the F8-45.2 multi-measure rule, now with a measure that actually ranks.

## 4. Where P4's advantage lives

P4 is best on bar (0.003598, the lowest of all ten arms) and contact
(0.006818, second lowest after P3's 0.007263). On race it reads worst
(0.006078 vs 0.0019-0.0057 for everyone else) -- but that is an n=115
artefact; see section 7.

That is consistent with F8-44's per-phase control ratios (P4 best on bar
1.073x and bearoff 2.394x) and it is a warning: P4's race play regressed and
nothing in the pipeline noticed, because the reference corpus's race sample
is 150 one-sided cases.

## 5. Consequence

1. **eval_v4 is the standard evaluation set from now on.** Every arm
   comparison uses it, with `--per-case` so the paired test is available.
2. **P4 is confirmed as the champion** on a measure that ranks correctly.
3. **Race needs its own block.** The n=115 race sample is too small to rank
   the arms; section 7 builds a 560-case block and the ranking changes.
4. **Do not read the ER level as ppg.** Use the rank.

## 6. Stability: a second set of the same design

`eval_v4` is one draw. `eval_v5.py` builds a second draw with the same design
(same phase shares, same pools, same `self` exclusion) but a different seed
(20261215), and the five arms that have a ppg measurement were measured on it
too.

| arm | v4 | v5 | combined | shift |
|---|---|---|---|---|
| **P4** | 0.004840 | 0.005488 | **0.005164** | +0.000648 |
| P3d | 0.006014 | 0.006051 | 0.006032 | +0.000037 |
| P2 | 0.005853 | 0.006217 | 0.006035 | +0.000364 |
| P3c | 0.005814 | 0.006357 | 0.006085 | +0.000543 |
| N | 0.006143 | 0.007187 | 0.006665 | +0.001044 |

Every arm is *harder* on v5. The set-level shift is +0.000527 on average with
sd 0.000370, i.e. **sigma_set ~ 0.000262**. So the absolute ER level carries a
set-level uncertainty of ~0.0003 that the within-set bootstrap does not see --
the bootstrap conditions on the set.

The paired differences are much more stable, because the set-level error is
common mode and cancels:

| pair | v4 | v5 | shift |
|---|---|---|---|
| P4 - N | -0.001303 | -0.001699 | -0.000396 |
| P4 - P2 | -0.001013 | -0.000729 | +0.000284 |
| P4 - P3c | -0.000974 | -0.000869 | +0.000105 |
| P4 - P3d | -0.001174 | -0.000563 | +0.000611 |

**The ranking does not fully survive.** Spearman rho against ppg:

| set | rho |
|---|---|
| v4 | -1.0000 |
| v5 | -0.6000 |
| combined | -0.6000 |

The flip is P3d and P3c, whose true difference is below 0.0006 -- the same
order as the paired-difference instability. So the perfect -1.0000 in section
3 was **partly luck**.

What does survive:

1. **P4 is the best arm.** It is first on both sets, and its gap to the pack
   (0.0009-0.0017) is larger than the instability.
2. **N is the worst arm.** Last on both sets.
3. **The middle three (P3d, P2, P3c) are indistinguishable.** Combined they
   span 0.00005 -- 12x smaller than sigma_set. No ER measurement at this n can
   order them, and the ppg data agrees: they sit within 0.02 ppg of each other
   and F8-45's paired ppg gate could not separate them either.

So the honest statement is: **ER separates the champion and the floor from the
pack, but not the pack from itself.** rho is between -0.6 and -1.0 depending
on the draw.

## 7. The race block: P4 is mid-pack, not worst

Section 4 read P4 as the worst arm on race. That came from 115 cases with a
SE of 0.0031. `race_block.py` collects **every** non-`self` race case in v3
(`cases` + `diagnostic`) into one 560-case block and the five arms with a ppg
measurement were measured on it.

| arm | ER | 95% CI | exact |
|---|---|---|---|
| P3d | 0.002950 | [0.002034, 0.004055] | 0.463 |
| P2 | 0.003354 | [0.002166, 0.004830] | 0.482 |
| P3c | 0.003384 | [0.002204, 0.004834] | 0.479 |
| **P4** | **0.004091** | [0.002557, 0.006043] | 0.466 |
| N | 0.006916 | [0.003804, 0.011495] | 0.396 |

Paired:

| pair | mean | 95% CI | significant |
|---|---|---|---|
| P4 - N | -0.002825 | [-0.007659, +0.000771] | no |
| P4 - P2 | +0.000738 | [-0.000630, +0.002443] | no |
| P4 - P3c | +0.000707 | [-0.000154, +0.001752] | no |
| P4 - P3d | +0.001141 | [-0.000111, +0.002887] | no |

**P4 is third of five, not last.** The n=115 reading was noise. What survives
is a *possible* small race regression: P4 is worse than P3d, P2 and P3c by
0.0007-0.0011, with the same sign in all three samples (v4, v5, race block),
but never significant.

Two things worth recording:

1. **The race block is 84% one-sided.** Pip difference (me - opponent) has
   median +66; only 29 of 681 race cases are within +-10 pips. So this block
   measures *technique in won races*, not *decision quality in close races*.
   A balanced race block would have to be constructed, not sampled.
2. **Exact-match rate is 0.40-0.48**, against 0.75 on `eval_v4`. Race
   positions have many near-equal moves, so race ER is a soft measure: a
   model can be 0.001 worse without playing a different move.

So race is **not** the measurement gap section 5 claimed. The gap is
*balanced* race positions, and that is a corpus-construction problem, not a
sample-size problem.

## 8. Why the set-level uncertainty is what it is

Section 6 measured sigma_set ~ 0.000262 without explaining it. `tail.py` does.

**The loss distribution is almost all zeros.** On `eval_v4` with P4:

| statistic | value |
|---|---|
| n | 1599 |
| mean | 0.004840 |
| median | 0.000000 |
| max | 0.475000 |
| exactly zero | 1308 (81.8%) |

So the mean is carried by a small tail:

| top k cases | share of total loss | mean after removing them |
|---|---|---|
| 1 | 6.1% | 0.004546 |
| 5 | 18.7% | 0.003945 |
| 10 | 26.4% | 0.003583 |
| 25 | 40.6% | 0.002922 |
| 50 | 57.0% | 0.002148 |
| 100 | 77.1% | 0.001181 |

| threshold | cases | share of n | share of total loss |
|---|---|---|---|
| >= 0.01 | 189 | 11.8% | 95.1% |
| >= 0.02 | 119 | 7.4% | 82.3% |
| >= 0.05 | 37 | 2.3% | 49.2% |
| >= 0.10 | 9 | 0.6% | 25.2% |

**Nine cases carry a quarter of the ER.** That is the mechanism behind the
set-level instability: the mean is a heavy-tail statistic, so which nine cases
land in the sample decides the number. It also means ER is really measuring
*how bad the worst 10% of decisions are*, not average play -- which is a
defensible thing to measure, but it needs a large sample to be stable.

**The set cannot simply be made bigger.** The representative design needs
17.1% bearoff, and the corpus has only 281 non-`self` bearoff cases:

| phase | non-`self` pool | real-play share |
|---|---|---|
| contact | 4113 | 0.433 |
| bar | 3057 | 0.323 |
| race | 560 | 0.072 |
| bearoff | **281** | **0.171** |
| closed | 0 | 0.000 |

The largest representative set the current corpus can support is
**N = 1643** (contact 712, bar 531, race 118, bearoff 281). `eval_v4` at 1599
is already at 97% of that ceiling.

So the precision of the standard evaluation set is **bearoff-bound**. To
halve sigma_set the bearoff pool has to grow 4x, and that means generating
bearoff positions rather than sampling them.

### 8.1 But growing bearoff alone would not help much

The within-set standard error of the weighted ER decomposes as
`sum(w_p^2 * se_p^2)`:

| phase | weight | se | contribution |
|---|---|---|---|
| contact | 0.433 | 0.001013 | 1.92e-07 (67%) |
| bar | 0.323 | 0.000564 | 3.32e-08 (12%) |
| race | 0.072 | 0.003097 | 4.97e-08 (17%) |
| bearoff | 0.171 | 0.000592 | 1.02e-08 (4%) |

Total 2.85e-07, se 0.000534 -- which matches the bootstrap half-width
(0.005950 - 0.003867) / 2 / 1.96 = 0.00053.

**Bearoff is only 4% of the variance.** Growing the bearoff pool 4x would cut
the total se from 0.000534 to 0.000520 -- a 3% improvement. The binding
constraint on *precision* is contact (67%), and contact already has 4113
cases in the pool.

So the ceiling is real: **the evaluation set cannot be made more precise by
resampling.** It needs new positions, and the only phase where new positions
are cheap to make is bearoff -- which is the phase that matters least.

### 8.2 The bearoff block is robust to source

`bearoff_pool.py` adds the 344 bearoff cases from `selfplay_eval.json` to the
508 real ones (852 total, `pool` field separates them). The two groups have
slightly different shapes -- self-play is later (median 5 checkers off vs 3)
and closer (pip difference -13 vs -22) -- but the ER is the same:

| pool | n | ER | zero-loss |
|---|---|---|---|
| real | 508 | 0.001673 | 92.9% |
| self-play | 344 | 0.001753 | 93.9% |
| combined | 852 | 0.001705 | -- |

Difference 0.000080, i.e. 5% of the ER. So for bearoff the self-play source
bias does not manifest, and the two pools can be merged. (This does not
generalise to contact or bar, where the DAgger bias is the whole point of
F8-47.)

## 9. Leak audit

`reference_corpus_v3.json` reports `leakFilter: {trainingHashes: 0, kept: 9656,
removed: 0}` -- the leak filter was **never applied** to v3. `eval_v4` is
derived from v3, so it could contain positions the model trained on, which
would make the ER optimistic.

The training npz stores 221-feature vectors, not boards, so a board-hash
comparison is impossible. `leakcheck.py` uses a vector fingerprint instead
(`x @ primes mod 2^64`, rounded to 1e-6) over all 3,681,651 training rows.

| quantity | value |
|---|---|
| training rows | 3,681,651 |
| distinct fingerprints | 3,376,916 |
| eval_v4 cases | 1599 |
| leaked cases | **12 (0.75%)** |

By phase: contact 10/693 (1.44%), bar 2/517 (0.39%), race 0/115, bearoff 0/274.

Effect on the ER, removing the 12:

| arm | full | leak-free | shift |
|---|---|---|---|
| P4 | 0.004840 | 0.004876 | +0.000037 |
| P3c | 0.005814 | 0.005858 | +0.000044 |
| N | 0.006143 | 0.006169 | +0.000026 |

All 12 leaked cases have **zero loss** for P4 and P3c (11 of 12 for N) -- the
models memorised them. So the leak is real and directional, but it is
**0.00004**, six times smaller than sigma_set (0.00026). It also hits every
arm the same way, so the paired comparison is unaffected.

**Conclusion: `eval_v4` is effectively leak-free.** No exclusion list is
needed. The v3 `leakFilter` block should still be fixed for future corpora.

## Files

* `analyze_v4.py` -- reads the per-arm `value_diag` outputs, writes the three
  JSONs below.
* `value_diag_v4_<arm>.json` -- ten `value_diag` runs (2-ply, `--per-case`).
* `arms_v4.json` -- the ER table with per-phase means.
* `paired_v4.json` -- the paired bootstrap (20000 resamples, seed 20261214).
* `fit_v4.json` -- the ER/ppg fit and the Spearman correlation.
* `paired_arms.py` -- paired comparison of any two `value_diag --per-case`
  outputs (the reusable tool).
* `eval_v5.py`, `value_diag_v5_<arm>.json` -- the independent replicate.
* `stability.py`, `stability.json` -- the set-level shift, the paired
  stability, and the three Spearman values.
* `race_block.py`, `race_block.json` -- the 560-case race block.
* `value_diag_race_<arm>.json`, `race_analyze.py`, `race_analysis.json` --
  the race measurements and their paired test.
* `tail.py`, `tail.json` -- the loss-tail analysis and the pool ceiling.
* `leakcheck.py`, `leakcheck.json` -- the vector-fingerprint leak audit.
* `bearoff_pool.py`, `bearoff_pool.json` -- the merged 852-case bearoff pool.
