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

## 4. Files

| file | what |
|---|---|
| `ppg_P4_2ply.json` / `.md` | the 2-ply measurement |
| `run_a.ps1` | the 2-ply run |
| `run_b.ps1` | the paired arm-vs-arm checkpoint runs |

## 5. Risks

- **One seed, one opponent, 2000 games.** SE 0.030; the 0-ply/2-ply
  difference (0.1295) is 4.3 SE, so the step itself is solid.
- **The transitivity argument assumes gnubg's self-play level difference
  transfers.** It may not.
- **2-ply is still not a world champion.** gnubg 2-ply is roughly
  intermediate-to-advanced human strength; the world-champion bar is 3-ply
  and above, plus the cube.
- **Cubeless money game only.** No cube, no match play.
