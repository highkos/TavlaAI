using System;
using Backgammon.Core;

namespace Backgammon.UI.Tests
{
    /// <summary>
    /// F8-13: <see cref="GameOrchestrator"/>'un enjekte edilen
    /// <see cref="ICubeDecisionEvaluator"/>'u kullanmasi.
    /// </summary>
    /// <remarks>
    /// <para>
    /// Bu dosya <b>baglanti</b> testidir: agin kendisi (ONNX paritesi, karar kurali) ayri yerde
    /// (<c>Backgammon.Inference.Tests/CubeNetTests.cs</c>) dogrulanir. Burada yalnizca
    /// "enjekte edilen degerlendirici gercekten cagriliyor mu, enjekte edilmezse Faz 5 davranisi
    /// korunuyor mu" sorusu yanitlanir.
    /// </para>
    /// </remarks>
    [TestFixture]
    public sealed class CubeEvaluatorWiringTests
    {
        /// <summary>Cagri sayan ve sabit karar donduren sahte kup degerlendiricisi.</summary>
        private sealed class FakeCubeEvaluator : ICubeDecisionEvaluator
        {
            private readonly CubeDecision _decision;

            internal FakeCubeEvaluator(CubeDecision decision)
            {
                _decision = decision;
            }

            internal int DecideCalls;
            internal int ShouldDoubleCalls;
            internal int ShouldTakeCalls;
            internal int LastPerspective;

            public CubeDecision Decide(BackgammonState state, int perspective)
            {
                DecideCalls++;
                LastPerspective = perspective;
                return _decision;
            }

            public bool ShouldDouble(BackgammonState state)
            {
                ShouldDoubleCalls++;
                return _decision.ShouldDouble;
            }

            public bool ShouldTake(BackgammonState state)
            {
                ShouldTakeCalls++;
                return _decision.ShouldTake;
            }
        }

        /// <summary>
        /// Ilk oyuncuyu belirler ve zar attirir. Kup kurali geregi zar atmadan once teklif edilir;
        /// <see cref="GameOrchestrator.TryOfferDouble"/> atilmis ama oynanmamis zari geri alir.
        /// </summary>
        private static void RollOnce(GameOrchestrator orchestrator)
        {
            int guard = 0;
            while (orchestrator.State.phase == GamePhase.DetermineFirstPlayer && guard++ < 100)
            {
                orchestrator.RollDice();
            }

            Assert.That(orchestrator.State.phase, Is.EqualTo(GamePhase.Moving));
        }

        private static GameOrchestratorOptions Options(ICubeDecisionEvaluator? cube)
        {
            return new GameOrchestratorOptions
            {
                Evaluator = new FakeEvaluator(),
                Bearoff = null,
                Met = null,
                Distribution = null,
                SearchSettings = SearchSettings.Default,
                EngineSettings = EngineSettings.Default,
                Random = new Xoshiro256StarStar(0x7A71A_0013UL),
                MaxPlies = 0,
                CubeEvaluator = cube
            };
        }

        [Test]
        public void EvaluateCube_UsesInjectedEvaluator()
        {
            var expected = new CubeDecision(true, false, 0.25, -0.75, 1.0, false, false);
            var fake = new FakeCubeEvaluator(expected);

            using (var orchestrator = new GameOrchestrator(Options(fake)))
            {
                orchestrator.NewMatch(0, false);

                CubeDecision actual = orchestrator.EvaluateCube();

                Assert.That(fake.DecideCalls, Is.EqualTo(1), "enjekte edilen degerlendirici cagrilmali");
                Assert.That(fake.LastPerspective, Is.EqualTo(orchestrator.State.turn));
                Assert.That(actual.ShouldDouble, Is.True);
                Assert.That(actual.ShouldTake, Is.False);
                Assert.That(actual.EquityNoDouble, Is.EqualTo(0.25));
                Assert.That(actual.EquityDoubleTake, Is.EqualTo(-0.75));
                Assert.That(actual.EquityDoublePass, Is.EqualTo(1.0));
            }
        }

        /// <summary>
        /// Enjeksiyon yoksa kapali-form <see cref="EquityCubeAdvisor"/> kurulur; davranis Faz 5
        /// ile ayni kalir (istisna yok, karar uretiliyor).
        /// </summary>
        [Test]
        public void EvaluateCube_WithoutInjection_FallsBackToEquityAdvisor()
        {
            using (var orchestrator = new GameOrchestrator(Options(null)))
            {
                orchestrator.NewMatch(0, false);

                CubeDecision decision = orchestrator.EvaluateCube();

                // Baslangic pozisyonu: ciftleme noktasinin altinda, teklif yok.
                Assert.That(decision.ShouldDouble, Is.False);
                Assert.That(decision.IsDeadCube, Is.False);
            }
        }

        /// <summary>
        /// Rakibin yaniti tekliften <b>once</b> hesaplanir; enjekte edilen degerlendiricinin
        /// <c>ShouldTake</c> sonucu <see cref="GameOrchestrator.PendingOpponentTake"/>'e yansimali.
        /// </summary>
        [Test]
        public void TryOfferDouble_UsesInjectedEvaluatorForOpponentTake()
        {
            var expected = new CubeDecision(true, false, 0.9, -0.9, 1.0, false, false);
            var fake = new FakeCubeEvaluator(expected);

            using (var orchestrator = new GameOrchestrator(Options(fake)))
            {
                orchestrator.NewMatch(0, false);
                RollOnce(orchestrator);

                bool offered = orchestrator.TryOfferDouble();

                Assert.That(offered, Is.True, "baslangic pozisyonunda kup teklif edilebilmeli");
                Assert.That(fake.DecideCalls, Is.EqualTo(1));
                Assert.That(orchestrator.PendingOpponentTake, Is.False,
                            "sahte degerlendirici 'kabul etme' dedi");
            }
        }
    }
}
