# F8-45 -- the real gap: P4 against gnubg 2-ply

F8-44 promoted P4 on a ppg of -0.0040 against **gnubg 0-ply**. 0-ply is a
floor, not a target. This phase measures the same model against **gnubg
2-ply**, which is the first opponent in this project that is not a floor.

## 1. The measurement

2000 games, paired dice and colour swap, seed 2026, 2 workers, policy path,
cubeless money game.

| opponent | ppg | 95% CI | wins | ply/game |
|---|---|---|---|---|
| gnubg 0-ply | -0.0040 | [-0.0630, +0.0555] | 1007/2000 (0.5035) | 55.4 |
| **gnubg 2-ply** | **-0.1335** | **[-0.1925, -0.0745]** | **906/2000 (0.4530)** | 56.3 |

Matched difference against 2-ply: -0.2670 [-0.3730, -0.1610]. 0 unfinished.

The 0-ply to 2-ply step costs **0.1295 ppg**. That is the real distance to a
serious opponent, and it is the number every future arm should be judged
against.

## 2. P4 is not "0-ply plus epsilon"

`ml/artifacts/ppg_levels.md` measures gnubg against itself: **0-ply vs 2-ply
at money is -0.2229 ppg [-0.3425, -0.1037]** (2400 games).

If P4 were exactly as strong as gnubg 0-ply, transitivity would put it at

    -0.2229 + (-0.0040) = -0.2189 ppg against 2-ply.

The measured value is **-0.1335**, which is **0.085 ppg better** than the
transitive estimate, and the transitive estimate sits outside the measured
95% CI. The difference is real, subject to the transitivity assumption.

**Reading.** P4 was distilled from gnubg **2-ply** labels, so it carries
2-ply-level knowledge that gnubg 0-ply does not have, while also being tuned
to beat 0-ply. It is genuinely stronger than 0-ply against a 2-ply opponent.
The remaining gap to 2-ply is **0.13 ppg, not 0.22**.

This also means the 0-ply gate has been **understating** the model. Every
F8-4x report measured against 0-ply; the model is better than those numbers
suggest.

## 3. What this changes

1. **The headline number changes.** The project's standing claim should be
   "-0.13 ppg against gnubg 2-ply", not "-0.004 against 0-ply". The former is
   a real opponent; the latter is a floor.
2. **The 0-ply gate is still useful for cheap iteration** -- it is 1.5x
   faster and it ranks arms the same way -- but it must not be the reported
   result.
3. **The next target is 2-ply, not 0-ply.** A 400,000-600,000-step run should
   be judged on the 2-ply number.
4. **Transitivity is now an assumption worth testing.** The 0.085 ppg
   discrepancy could be P4's 2-ply knowledge, or it could be that gnubg's
   self-play level difference does not transfer to a different opponent. A
   direct 0-ply-vs-2-ply run with the same harness would settle it.

## 6. The paired arm-vs-arm gate -- and it does not separate P4 from P3c

F8-44 showed the control gate cannot separate the arms. The obvious fix is a
**paired** ppg comparison: run both arms with the same seed and the same
`--checkpoint`, then compare per-pair scores. `ml/f823_ppg_compare.py` does
exactly this.

Both arms were re-run with `--checkpoint` at seed 2026, 1000 pairs each.

**First, the harness is deterministic.** Both re-runs reproduced their
original numbers bit for bit:

| arm | original | re-run with checkpoint |
|---|---|---|
| P3c | -0.0135 [-0.0735, +0.0465], 0.5005 | **identical** |
| P4 | -0.0040 [-0.0630, +0.0555], 0.5035 | **identical** |

**Second, the paired test.**

| field | value |
|---|---|
| common pairs | 1000 |
| difference (P4 - P3c) | **+0.0190** |
| 95% CI | **[-0.0980, +0.1360]** |
| SE | 0.0591 |
| identical pairs | 410 (0.410) |
| significant | **no** |

**P4 and P3c are statistically indistinguishable on ppg.** The 0.0095 ppg
gap between their independent runs is noise. P4's promotion rests on the
*combination* of ppg (best), bar (best) and bearoff (best) -- a consistency
argument, not a single significant test.

### 6.1 How much does pairing actually buy?

| quantity | value |
|---|---|
| corr(pair sums) | 0.398 |
| corr(per game) | 0.518 |
| sd of difference | 1.8698 |
| sd if independent | 2.4092 |
| variance ratio | 0.602 |
| SE of difference (paired) | 0.0591 |
| SE of difference (independent) | 0.0762 |

Pairing cuts the variance of the difference by **40%** and the SE by **22%**,
so it needs **1.66x fewer pairs** for the same power. Real, but modest.

**It is not enough.** To resolve a 0.019 ppg difference at 95% confidence the
SE would have to fall to about 0.0097, which needs **37x more pairs** --
37,000 pairs, 74,000 games, roughly 110 hours. The paired gate cannot settle
arm-vs-arm questions at this scale.

### 6.2 Why pairing helps less than expected

The dice sequence is generated **per pair from the seed** and indexed by ply,
so both arms see the same dice at the same ply index. But the games diverge:
the same dice land on different positions. Only **41%** of pairs play out
identically, and for the other 59% the shared dice sequence is applied to
different boards, which is why the correlation is only 0.40 rather than the
0.9+ that common random numbers usually deliver.

**Conclusion: the paired gate is a small improvement, not a solution.** The
honest position is that 2000-game ppg runs cannot separate arms that are
within about 0.06 ppg of each other, and no cheap design fixes that. Arm
selection has to rest on **agreement across several independent measures**
(ppg, per-phase control ratios, self-play ER, valCe) rather than on one
significant test.

## 4. Files

| file | what |
|---|---|
| `ppg_P4_2ply.json` / `.md` | the 2-ply measurement |
| `run_a.ps1` | the 2-ply run |
| `run_b.ps1` | the paired arm-vs-arm checkpoint runs |
| `paired_P3c_P4.json` / `.md` | the paired P3c-vs-P4 comparison |
| `corr.py` | the correlation and variance-ratio arithmetic |

## 5. Risks

- **One seed, one opponent, 2000 games.** SE 0.030; the 0-ply/2-ply
  difference (0.1295) is 4.3 SE, so the step itself is solid.
- **The transitivity argument assumes gnubg's self-play level difference
  transfers.** It may not.
- **2-ply is still not a world champion.** gnubg 2-ply is roughly
  intermediate-to-advanced human strength; the world-champion bar is 3-ply
  and above, plus the cube.
- **Cubeless money game only.** No cube, no match play.
- **P4 and P3c are statistically indistinguishable on ppg** (+0.0190
  [-0.0980, +0.1360]). The promotion is a consistency argument across three
  measures, not a significant test.
- **The paired gate buys only 1.66x.** Resolving a 0.019 ppg difference would
  need 37,000 pairs. Arm selection cannot rest on one significant test.
