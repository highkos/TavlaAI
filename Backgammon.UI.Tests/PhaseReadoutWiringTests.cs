using System;
using Backgammon.Core;

namespace Backgammon.UI.Tests
{
    /// <summary>
    /// F8-31: <see cref="GameOrchestratorOptions.PhaseReadout"/> gercekten zincire giriyor mu?
    /// </summary>
    /// <remarks>
    /// <see cref="PhaseAwareEvaluator"/> yalnizca <b>yaris</b> fazinda iki bakisi karistirir.
    /// Bu yuzden yaris pozisyonunda equity <b>degismeli</b>, temas pozisyonunda <b>degismemelidir</b>.
    /// Kullanilan sahte degerlendirici perspektife duyarlidir; karisim onu <c>0,2</c> kaydirir.
    /// </remarks>
    [TestFixture]
    public sealed class PhaseReadoutWiringTests
    {
        [Test]
        public void RacePosition_EquityChangesWhenPhaseReadoutEnabled()
        {
            double off = EquityOf(RacePosition(), null);
            double on = EquityOf(RacePosition(), PhaseAwareOptions.Default);
            Assert.That(on, Is.Not.EqualTo(off).Within(1e-9),
                "yaris fazinda karisim equity'yi degistirmeli");
        }

        [Test]
        public void ContactPosition_EquityUnchangedWhenPhaseReadoutEnabled()
        {
            double off = EquityOf(ContactPosition(), null);
            double on = EquityOf(ContactPosition(), PhaseAwareOptions.Default);
            Assert.That(on, Is.EqualTo(off).Within(1e-9),
                "temas fazinda varsayilan profil karisim yapmamali");
        }

        [Test]
        public void DisabledPhaseReadout_IsIdenticalToAbsent()
        {
            PhaseAwareOptions disabled = PhaseAwareOptions.Default;
            disabled.DisablePhaseReadout = true;
            double off = EquityOf(RacePosition(), null);
            double on = EquityOf(RacePosition(), disabled);
            Assert.That(on, Is.EqualTo(off).Within(1e-9));
        }

        private static double EquityOf(BackgammonState state, PhaseAwareOptions? phaseReadout)
        {
            var options = new GameOrchestratorOptions
            {
                Evaluator = new AsymmetricEvaluator(),
                Bearoff = null,
                Met = null,
                Distribution = null,
                SearchSettings = SearchSettings.Default,
                EngineSettings = EngineSettings.Default,
                Random = new Xoshiro256StarStar(0x8A31UL),
                MaxPlies = 0,
                PhaseReadout = phaseReadout
            };

            using (var orchestrator = new GameOrchestrator(options))
            {
                orchestrator.NewMatch(0, false);
                orchestrator.LoadState(state);
                return orchestrator.AnalyzeCurrent().Equity;
            }
        }

        /// <summary>Saf yaris: iki taraf da evinde, temas yok.</summary>
        private static BackgammonState RacePosition()
        {
            var s = Blank();
            s.board[19] = 3;
            s.board[20] = 3;
            s.board[21] = 3;
            s.board[22] = 3;
            s.board[23] = 3;

            s.board[1] = -3;
            s.board[2] = -3;
            s.board[3] = -3;
            s.board[4] = -3;
            s.board[5] = -3;
            s.hash = BackgammonEngine.ComputeZobristHash(s);
            return s;
        }

        /// <summary>Temas: taslar daginik, iki renk de birbirinin onunde.</summary>
        private static BackgammonState ContactPosition()
        {
            var s = Blank();
            s.board[1] = 2;
            s.board[6] = 3;
            s.board[12] = 4;
            s.board[17] = 3;
            s.board[20] = 3;

            s.board[24] = -2;
            s.board[19] = -3;
            s.board[13] = -4;
            s.board[8] = -3;
            s.board[5] = -3;
            s.hash = BackgammonEngine.ComputeZobristHash(s);
            return s;
        }

        private static BackgammonState Blank()
        {
            var s = new BackgammonState();
            for (int i = 0; i < BackgammonState.BoardSize; i++)
            {
                s.board[i] = 0;
            }

            s.whiteBorneOff = 0;
            s.blackBorneOff = 0;
            s.turn = 1;
            s.cubeValue = 1;
            s.cubeOwner = 0;
            s.matchLength = 0;
            s.whiteScore = 0;
            s.blackScore = 0;
            s.isCrawfordGame = false;
            s.crawfordPlayed = false;
            s.cubePassed = false;
            s.phase = GamePhase.PreRoll;
            s.hash = BackgammonEngine.ComputeZobristHash(s);
            return s;
        }

        /// <summary>
        /// Perspektife duyarli sahte degerlendirici: <c>perspective * 0,1 + 0,2</c>. Karisim
        /// <c>0,5*0,3 - 0,5*0,1 = 0,1</c> verir; saf bakis <c>0,3</c>.
        /// </summary>
        private sealed class AsymmetricEvaluator : IPolicyValueEvaluator
        {
            public int Version
            {
                get { return 1; }
            }

            public void EvaluateBatch(AfterStateList list, int offset, int count, int perspective,
                                      in VectorizerScalars scalars, Span<float> results)
            {
                float v = (perspective * 0.1f) + 0.2f;
                for (int i = 0; i < count; i++)
                {
                    results[i] = v;
                }
            }

            public void ScoreBatch(AfterStateList list, int offset, int count, int perspective,
                                   in VectorizerScalars scalars, Span<float> priorities)
            {
                float p = count > 0 ? 1f / count : 0f;
                for (int i = 0; i < count; i++)
                {
                    priorities[i] = p;
                }
            }
        }
    }
}