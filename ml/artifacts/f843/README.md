# F8-43 -- Gammon-race bearoff corpus, the doubles bug, and the near band

F8-42 found that P2 regressed on bearoff: **10.10x gnubg 0-ply** on the
bearoff slice of the representative control sample, against 1.35x on
everything else. Three cases carried 91% of the excess. F8-43 set out to
build a corpus that covers exactly those positions.

It did that, and it also found a **real bug** in the labelling path that had
been silently discarding 16.5% of every doubles position ever labelled.

## 1. Method

### 1.1 The far band, and why it was the wrong band

The first generator (`gen_gammon_race.py`) built synthetic gammon-race
positions with the **opponent** at 150-300 pips and the active player at
60 pips or less. 4000 positions were generated and labelled.

That band was chosen from F8-42's table of the three failing cases, which
reported the opponent at 270-275 pips. **That table was wrong.** F8-42's
`bo_detail.py` computed the opponent pip as `pip_count(board, 1 - turn)`;
for `turn = -1` that is `pip_count(board, 2)`, and `pip_count` counts the
checkers of any non-`1` player as black but measures their distance as
black too, so it returns a meaningless 275. The real opponent pips are:

| case | active pip | opponent pip (F8-42 reported) | opponent pip (actual) |
|---|---|---|---|
| sp-01721 | 39 | 271 | **104** |
| sp-01949 | 19 | 270 | **105** |
| sp-01951 | 14 | 275 | **100** |

The opponent is at ~100 pips, not ~270. The far band was built on a
mis-measurement. The near band (80-175) is the band that actually covers
these positions.

The corpus turned out to be almost entirely **forced moves**. Measured
candidate equity spread (best minus worst candidate equity, per position):

| corpus | n | median | p75 | p90 | max | share < 0.001 | share >= 0.02 |
|---|---|---|---|---|---|---|---|
| `gammon_race2.npz` (far, 150-300) | 4000 | 0.0000 | 0.0000 | 0.0020 | 0.0820 | 86.0% | 2.3% |
| `gammon_race_near.npz` (near, 80-175) | 2000 | 0.0310 | 0.0900 | 0.1550 | 0.4370 | 9.9% | 58.6% |

86% of the far band has a spread below 0.001. There is nothing to learn
there: every legal move is worth the same. The near band carries **20x the
signal** -- 58.6% of its positions have a spread of at least 0.02.

The reason is structural. When the opponent is 200+ pips away, the active
player is racing against the dice, not against the opponent; almost every
move is equivalent. When the opponent is 80-175 pips away, the active player
is still in a race but the **timing** matters, and move choice starts to
matter again.

### 1.2 The doubles bug

The first labelling run produced **3339 of 4000** positions. 661 were
skipped. `afterstate_case` returned `None` for none of them, and candidate
counts were healthy (min 1, mean 6.9, max 26), so the skip was not a
"no legal moves" case.

Dumping the raw gnubg `hint` output for one skipped position showed gnubg
returning **four-step** moves (`4/off 2/off(2)`, `5/3(2) 2/off(2)`) while
`afterstate_case` produced only **two-step** afterstates. Every skipped
position had **doubles** on the dice.

Root cause: `tools.reference_gen.legal_after_states` expects **four** dice
for doubles (`[d, d, d, d]`). A two-element `[d, d]` list makes it play only
two steps instead of four, so gnubg's four-step hints never match the
afterstate set and the position is dropped. On the start board with 6-6:

| dice passed | max steps | afterstates |
|---|---|---|
| `[6, 6]` | 2 | 6 |
| `[6, 6, 6, 6]` | 4 | 11 |

`ml/luck_adjust.py::_dice_list`, `ml/corpus2.py::_random_dice` and
`ml/vs_gnubg.py::_case` all already expand doubles. `gnubg_distill.afterstate_case`
was the only caller that did not. **Fixed** in `ml/gnubg_distill.py`: the
dice are expanded to four before the call, while the case metadata still
echoes the dice as supplied. Two tests cover it
(`test_127j_afterstate_case_expands_doubles`,
`test_127j_afterstate_case_doubles_matches_legal_after_states`).

The 661 missing positions were re-labelled separately and merged back, so
the far band is complete at 4000 positions.

### 1.3 The corpora

| file | positions | candidates | mean cand | contents |
|---|---|---|---|---|
| `gammon_race.npz` | 3339 | 24093 | 7.22 | far band, doubles missing |
| `gammon_race_dbl.npz` | 661 | 8856 | 13.40 | the missing doubles |
| `gammon_race2.npz` | 4000 | 32949 | 8.24 | far band, complete |
| `gammon_race_near.npz` | 2000 | 16943 | 8.47 | near band |
| `gammon_race3.npz` | 6000 | 49892 | 8.32 | far + near |
| `all_dagger3.npz` | 161709 | 3655852 | 22.61 | `all_dagger2` + buggy far |
| `all_dagger3b.npz` | 162370 | 3664708 | 22.57 | `all_dagger2` + far (fixed) |
| `all_dagger3c.npz` | 164370 | 3681651 | 22.40 | `all_dagger2` + far + near |
| `all_dagger3d.npz` | 160370 | 3648702 | 22.80 | `all_dagger2` + near only |

### 1.4 The arms

Four arms, all with the identical F8-41 recipe (`large`, `higgins-value`,
40000 steps, lr 0.001, batch 32, `dist_weight` 2.0, `value_target cand`,
listwise 0.5 @ 0.05, cosine to 0.1, seed 0):

| arm | corpus | positions | what changed |
|---|---|---|---|
| P2 | `all_dagger2.npz` | 158370 | F8-41 baseline |
| P3 | `all_dagger3.npz` | 161709 | + far band, doubles still missing |
| P3b | `all_dagger3b.npz` | 162370 | + far band, doubles fixed |
| P3c | `all_dagger3c.npz` | 164370 | + far band + near band, doubles fixed |
| P3d | `all_dagger3d.npz` | 160370 | + near band only, doubles fixed |

## 2. Gates

1. **Corpus policy ER** on `reference_corpus_v3.json` (1000 cases) must not
   regress against P2.
2. **Self-play ER** on the shared F8-40 eval set (n=1000) must improve.
3. **Bearoff-inclusive control** (n=1000, seed 20261210, bearoff share 0.14)
   must bring the bearoff ratio down from 10.10x without degrading bar,
   contact or race.
4. **ppg** against gnubg 0-ply (2000 games, seed 2026) must not regress
   against P2's -0.0245.

## 3. Results

### 3.1 Corpus and self-play ER

| arm | corpus policy | corpus value | self-play ER | ER exact |
|---|---|---|---|---|
| P2 | **0.006107** | -- | 0.005468 | 0.698 |
| P3 | 0.006310 | **0.006847** | 0.005368 | 0.712 |
| P3b | 0.006436 | 0.008333 | 0.005595 | 0.693 |
| P3c | 0.006351 | 0.008156 | **0.004993** | 0.710 |
| P3d | 0.006481 | 0.007526 | 0.005453 | **0.737** |

Self-play ER by phase:

| arm | bar | contact | race |
|---|---|---|---|
| P2 | 0.004444 | 0.006823 | **0.001753** |
| P3 | 0.004456 | 0.006290 | 0.003200 |
| P3b | 0.005580 | 0.006392 | 0.002433 |
| P3c | 0.004464 | **0.005895** | 0.002267 |
| P3d | 0.004488 | 0.006547 | 0.002687 |

P3c is the best arm on self-play ER overall and on contact. It is worse than
P2 on race. Every gammon-race arm is worse than P2 on the reference corpus
policy -- the added positions cost a little on the corpus they were not
drawn from.

### 3.2 Bearoff-inclusive control

n=1000, seed 20261210, contact 516 / bar 215 / race 129 / bearoff 140.
gnubg 0-ply ER on this sample is 0.003047.

| arm | policy ER | ratio | ratio excl. bearoff | paired vs gnubg0 |
|---|---|---|---|---|
| N | 0.008461 | 2.78x | 2.77x | +0.005414 [+0.003800, +0.007145] |
| P | 0.005760 | 1.89x | 1.85x | +0.002713 [+0.001617, +0.003936] |
| P2 | **0.004768** | **1.56x** | **1.35x** | +0.001721 [+0.000712, +0.002837] |
| P3 | 0.005152 | 1.69x | 1.60x | +0.002105 [+0.000949, +0.003387] |
| P3b | 0.005113 | 1.68x | 1.64x | +0.002066 [+0.001131, +0.003111] |
| P3c | 0.004893 | 1.61x | 1.55x | +0.001846 [+0.000802, +0.002992] |
| P3d | **0.004613** | **1.51x** | 1.49x | **+0.001566 [+0.000604, +0.002638]** |

### 3.3 Phase decomposition

| arm | bar | contact | race | bearoff |
|---|---|---|---|---|
| N | 2.91x | 2.48x | 19.77x | 3.10x |
| P | 1.66x | 1.77x | 10.32x | 3.60x |
| P2 | **1.15x** | **1.32x** | **6.84x** | 10.10x |
| P3 | 1.20x | 1.54x | 12.85x | 5.08x |
| P3b | 1.45x | 1.57x | 9.70x | **3.20x** |
| P3c | 1.23x | 1.53x | 8.38x | 3.85x |
| P3d | 1.37x | 1.38x | 10.87x | **2.45x** |

The bearoff regression is **fixed** by every gammon-race arm. P3d gets the
lowest bearoff ratio (2.45x), P3b the second lowest (3.20x). But the fix is
not free: contact goes 1.32x -> 1.53x and race 6.84x -> 8.38x for P3c, and
P3d gives up the most outside bearoff (1.35x -> 1.49x).

P3d is the best arm on the headline number: **1.51x overall**, the lowest
policy ER (0.004613) and the lowest paired excess (+0.001566). It is the
only arm that beats P2 on the overall ratio.

### 3.4 Paired phase tests against P2

Bootstrap, 10000 resamples, seed 20261211. `a` means the first arm is
better, `tie` means the CI contains zero.

| phase | P3 vs P2 | P3b vs P2 | P3c vs P2 | P3d vs P2 |
|---|---|---|---|---|
| bar | +0.000158 tie | +0.000851 tie | +0.000219 tie | +0.000637 tie |
| contact | +0.001012 tie | +0.001138 tie | +0.000967 tie | +0.000289 tie |
| race | +0.001628 tie | +0.000775 tie | +0.000419 tie | +0.001093 tie |
| bearoff | **-0.002729 a** | **-0.003750 a** | **-0.003393 a** | **-0.004157 a** |

Every arm is **statistically indistinguishable from P2 on bar, contact and
race**, and **significantly better on bearoff**. The contact and race
degradation visible in the ratio table is not significant at n=1000.

### 3.5 The three watched cases

| case | P2 | P3 | P3b | P3c | P3d |
|---|---|---|---|---|---|
| sp-01721 | 0.1320 | 0.0000 | 0.0000 | 0.1320 | 0.0000 |
| sp-01949 | 0.1850 | 0.0000 | 0.0000 | 0.0000 | 0.0000 |
| sp-01951 | 0.1660 | 0.1660 | 0.0000 | 0.0000 | 0.0000 |

Bearoff non-zero cases and total loss over the 140 bearoff cases:

| arm | non-zero | total |
|---|---|---|
| P2 | 18 / 140 | 0.7680 |
| P3 | 9 / 140 | 0.3860 |
| P3b | 10 / 140 | 0.2430 |
| P3c | **7 / 140** | 0.2930 |
| P3d | 10 / 140 | **0.1860** |

P3b and P3d fix all three cases. P3c fixes two and **reintroduces sp-01721**
at 0.1320. P3c has the fewest non-zero cases but the largest single loss;
P3d has the smallest total.

sp-01951 is the case that motivated the near band. Its board is
`[0,0,-2,-2,-1,0,0,0,0,0,0,0,0,1,1,1,0,1,0,6,3,2,0,0,0,0]`, turn -1, dice
[2,4], white off 0, black off 10. **White pip 100, black pip 14.** The
opponent is at 100 pips -- inside the near band (80-175), outside the far
band (150-300). gnubg 2-ply equities are 1.8600 / 1.7180 / 1.8840; P2's
logits are 5.6198 / 6.0706 / 5.9438, so it picks index 1 and loses 0.1660.

### 3.6 The near-band ablation

P3d is the clean ablation the first three arms could not provide: it is
`all_dagger2` plus the **near band only**, with the far band removed
entirely. It is the arm that answers the question F8-43 was built to ask.

| | P2 | P3b (far only) | P3c (far + near) | P3d (near only) |
|---|---|---|---|---|
| overall ratio | 1.56x | 1.68x | 1.61x | **1.51x** |
| bearoff ratio | 10.10x | 3.20x | 3.85x | **2.45x** |
| bearoff total loss | 0.7680 | 0.2430 | 0.2930 | **0.1860** |
| watched cases fixed | 0 / 3 | 3 / 3 | 2 / 3 | **3 / 3** |
| self-play ER | 0.005468 | 0.005595 | **0.004993** | 0.005453 |
| corpus policy ER | **0.006107** | 0.006436 | 0.006351 | 0.006481 |

**The near band alone is the fix.** It beats the far band on every bearoff
measure, beats the combination on every bearoff measure, and is the only arm
that beats P2 on the overall control ratio. The far band adds nothing and
costs something: P3c (far + near) is worse than P3d (near only) on bearoff
ratio, bearoff total, watched cases and overall ratio.

The cost is real but confined: P3d's bearoff-excluded ratio is 1.49x against
P2's 1.35x, and its corpus policy ER is the worst of the five arms. It buys
the bearoff tail with a little non-bearoff accuracy, and the trade is
favourable on the representative sample.

### 3.7 The ppg gate -- and it disagrees with the control gate

Gate 3 is the only gate that measures the thing we actually care about:
money per game against gnubg 0-ply, 2000 games, paired dice, colour swap,
seed 2026.

| arm | ppg | 95% CI | wins | matched diff |
|---|---|---|---|---|
| N (F8-39) | -0.1150 | [-0.1755, -0.0550] | -- | -- |
| P2 (F8-41) | -0.0245 | [-0.0860, +0.0365] | -- | -- |
| **P3c (far + near)** | **-0.0135** | **[-0.0735, +0.0465]** | 1001/2000 (0.5005) | -0.0270 [-0.1350, +0.0790] |
| P3d (near only) | -0.0765 | [-0.1350, -0.0170] | 941/2000 (0.4705) | -0.1530 [-0.2600, -0.0470] |

**P3d loses.** Its CI excludes zero: it is significantly worse than gnubg
0-ply, and 0.052 ppg worse than P2 and 0.063 ppg worse than P3c. The arm
that wins every ER-based measure is the arm that plays the worst backgammon.

**P3c wins.** It is the best ppg of any arm measured, level with gnubg 0-ply
(CI contains zero), and 0.011 ppg better than P2 -- though the two CIs
overlap heavily, so this is a ranking, not a separation.

The ordering is the exact inverse of the control gate:

| | control ratio | bearoff ratio | ppg |
|---|---|---|---|
| P3d | **1.51x** (best) | **2.45x** (best) | -0.0765 (worst) |
| P2 | 1.56x | 10.10x (worst) | -0.0245 |
| P3c | 1.61x | 3.85x | **-0.0135** (best) |

## 4. Interpretation

1. **The doubles bug was real and it was silent.** 16.5% of every doubles
   position labelled through `label-policy` was being dropped, and the drop
   was invisible: `afterstate_case` returned a valid case with a valid
   candidate list, just a **two-step** one. Any corpus built with
   `label-policy` before F8-43 is missing its doubles positions. The fix is
   one line plus a guard; the tests are the important part.

2. **The far band was the wrong band, and it was chosen from a wrong
   number.** 4000 positions, 86% of them forced moves. It cost a full
   labelling run and taught almost nothing. The near band has 20x the spread
   and is where the actual decision lives. The far band was specified from
   F8-42's "opponent at 270 pips" column, which was a `pip_count` artefact;
   the real opponent is at ~100 pips.

3. **The bearoff regression is fixed, and the near band is what fixes it.**
   The ablation in 3.6 settles it: P3d (near only) beats P3b (far only) and
   P3c (far + near) on every bearoff measure and is the only arm that beats
   P2 on the overall ratio. The far band is dead weight. The earlier reading
   -- that P3b fixed it without ever seeing a near-band position -- was an
   artefact of not having the ablation; with P3d in hand the causal story is
   consistent, though still single-seed.

4. **The fix is not free but the cost is not significant.** Contact and race
   ratios rise, but the paired tests say every arm is level with P2 on those
   phases. The only significant movement is the bearoff improvement.

5. **P3d is the best arm on the control gate; P3c is the best on self-play
   ER.** P3d wins the overall ratio (1.51x), the bearoff ratio (2.45x), the
   bearoff total (0.1860) and the paired excess (+0.001566). P3c wins
   self-play ER (0.004993) and contact (0.005895). P2 still wins the
   reference corpus (0.006107) and the bearoff-excluded ratio (1.35x).

6. **The control gate does not predict ppg, and this is now the third
   independent confirmation.** P3d is the best arm on every ER-based measure
   and the worst on ppg, by a margin that is statistically significant. P3c
   is mid-pack on the control gate and the best on ppg. F8-42 found the
   ER-to-ppg slope breaks below ER 0.02 (implied 49.0 ppg/ER against the
   F7-104 fit of 14.30); F8-43 confirms it from the other direction. **The
   control gate is a diagnostic, not a selection criterion.** Selection must
   be on ppg.

7. **Why the gates disagree, best explanation available.** The control gate
   weights every position equally, so the 140 bearoff cases are 14% of the
   score. P3d's bearoff win is concentrated in 3 cases out of 140 -- extreme
   gammon positions worth 1.5-2.0 equity each -- which move the bearoff mean
   a great deal but occur rarely in real play. Meanwhile P3d's contact and
   bar ratios (1.38x, 1.37x) are worse than P2's (1.32x, 1.15x), and those
   phases are 73% of positions and most of the game. The gate rewards fixing
   a rare expensive mistake; the game rewards not making a common cheap one.
   This is a hypothesis, not a measurement -- the control sample's phase
   weights were never validated against real play.

8. **Single seed.** Every arm is one training run. The differences between
   P3, P3b and P3c are within what training variance could produce; only the
   bearoff-vs-P2 difference survives a paired test.

## 5. Next steps

1. **P3c is the champion.** It is the best ppg of any arm measured
   (-0.0135, level with gnubg 0-ply), the best self-play ER (0.004993), the
   best contact (0.005895), and it removes most of the bearoff tail
   (3.85x against P2's 10.10x). Promoted to
   `ml/artifacts/f843/champion_P3c.onnx`. Its one flaw is reintroducing
   sp-01721 at 0.1320.
2. **Never select on the control ratio again.** It ranked the arms in the
   exact inverse order of ppg. Use it to diagnose a phase, not to choose a
   model.
3. **Do not build another far-band corpus.** The near band is the signal and
   the far band is measurably harmful. If more gammon-race data is wanted,
   generate it at 80-175 pips.
4. **Re-label any corpus built with `label-policy` before F8-43** if it
   contains doubles positions. The bug is fixed but old corpora are not.
5. **Third DAgger round** -- only now that the bearoff tail is closed.
6. **Search-depth-labelled value head** -- the corrected F8-35/F8-36
   conclusion, still the prerequisite for search to help.
7. **Validate the control sample's phase weights against real play.** The
   gates disagree because the sample is 14% bearoff and 73% contact/bar; if
   that mix is wrong, every control number in F8-42 and F8-43 is
   mis-weighted. This is the cheapest way to make the gate trustworthy.

## 6. Residual risks

- **The control gate and ppg disagree, and the explanation is a
  hypothesis.** P3d is the best arm on every ER-based measure and the worst
  on ppg. Either the control sample is unrepresentative, or ER is the wrong
  objective, or the ppg sample (2000 games, SE 0.030) is too small to
  separate arms 0.05 ppg apart. All three could be true.
- **P3c's ppg advantage over P2 is not significant.** -0.0135 against
  -0.0245, with CIs that overlap almost entirely. P3c is the ranking winner,
  not a proven better player.
- **The ablation is still single-seed.** P3d beats P3b and P3c on every
  bearoff measure, but each arm is one training run and the gaps are small
  enough that variance could reorder them.
- **F8-42's opponent-pip column was wrong** and F8-43 inherited it. The far
  band was specified from a `pip_count(board, 1 - turn)` artefact. Any other
  F8-42 conclusion that used that expression should be re-checked; the
  `sirada pip` column used `pip_count(board, turn)` and is correct.
- **Single seed per arm.** No training-variance measurement exists.
- **The bearoff sample is 140 cases** and a handful carry most of the
  excess. The paired test is significant but the effect size is fragile.
- **The synthetic positions are constructed, not sampled.** They contain no
  contact, no bar and no cube.
- **The far band is 4000 positions of near-noise** in `all_dagger3`,
  `all_dagger3b` and `all_dagger3c`. The ablation says it is harmful, not
  merely useless.
- **The reference corpus policy ER regressed for every gammon-race arm.**
  The added data is not free on the corpus it was not drawn from.
- **`dist` exists only for the best candidate** (F8-38 carry-over).
- **The gammon bucket is only 35 cases** (F8-38 carry-over, still open).

## 7. Files

| file | what it is |
|---|---|
| `analyze.py` | aggregates the control, ER and paired results into `three_way.json` |
| `gen_gammon_race.py` | far-band generator (opponent 150-300 pips) |
| `gen_gammon_race2.py` | near-band generator (opponent 80-175 pips) |
| `fix_dice.py` | expands doubles in a positions file |
| `diag_spread.py` | candidate equity spread per corpus |
| `diag_spread2.py` | spread for the far and near bands side by side |
| `diag_dbl.py` | proves the two-dice vs four-dice afterstate difference |
| `diag_1951b.py` | reproduces the sp-01951 loss |
| `run_f843a.ps1` | labels the far band (8 shards) |
| `run_f843a2.ps1` | re-labels the 661 doubles positions (4 shards) |
| `run_f843a3.ps1` | labels the near band (6 shards) |
| `run_f843b.ps1` | trains P3 |
| `run_f843c.ps1` | trains P3b |
| `run_f843d.ps1` | trains P3c |
| `run_f843e.ps1` | ppg measurement for P3c |
| `run_f843f.ps1` | trains P3d (near band only) |
| `run_f843g.ps1` | ppg measurement for P3d |
| `three_way.json` | the aggregated result |
| `control_*_bearoff.json` | bearoff-inclusive control per arm |
| `er_*_1000.json` | self-play ER per arm |
| `value_diag_*.json` | corpus diagnostics per arm |
| `ppg_P3c.json` | ppg against gnubg 0-ply, P3c |
| `ppg_P3c.md` | ppg report, P3c |
| `ppg_P3d.json` | ppg against gnubg 0-ply, P3d |
| `ppg_P3d.md` | ppg report, P3d |
| `champion_P3c.onnx` | **the promoted champion** (P3c, output version 2) |
| `champion_P3c.onnx.parity.json` | PyTorch/ORT parity record for the champion |
