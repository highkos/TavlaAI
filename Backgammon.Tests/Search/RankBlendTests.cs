using System;
using Backgammon.Core;
using NUnit.Framework;

namespace Backgammon.Tests
{
    /// <summary>
    /// F8-33: kökte <b>sıralama karışımı</b> (<see cref="SearchSettings.RankBlendWeight"/>).
    /// </summary>
    /// <remarks>
    /// <para>
    /// <b>Neden:</b> F8-32 (n=1000, eşli bootstrap) değer kafasının politika kafasından her fazda
    /// anlamlı kötü olduğunu gösterdi (D: +0,006742). Motor 0-ply'de hamleyi <b>değer kafasıyla</b>
    /// seçiyor; karışım iki kafayı da aynı ileri geçişten aldığı için ek maliyetsiz.
    /// </para>
    /// <para>
    /// <b>Sözleşme:</b> <c>w = 0</c> davranışı <b>birebir</b> F8-33 öncesiyle aynıdır; karışım
    /// yalnızca kökte, yalnızca politika öncelikleri kullanılabilirken uygulanır ve
    /// <see cref="SearchResult.EvaluationScore"/> seçilen adayın değer kafası equity'si olarak kalır.
    /// </para>
    /// </remarks>
    [TestFixture]
    public sealed class RankBlendTests
    {
        private static readonly EngineSettings Es = EngineSettings.Default;

        /// <summary>
        /// Aday indeksine göre değer/öncelik atayan deterministik değerlendirici.
        /// </summary>
        /// <remarks>
        /// <c>offset</c> her zaman 0'dır (kök, depth 0), yani <c>results[i]</c> doğrudan aday
        /// <c>i</c>'ye karşılık gelir.
        /// </remarks>
        private sealed class ScriptedEvaluator : IPositionEvaluator, IPolicyEvaluator
        {
            private readonly float[] _values;
            private readonly float[] _priorities;

            public ScriptedEvaluator(float[] values, float[] priorities)
            {
                _values = values ?? throw new ArgumentNullException(nameof(values));
                _priorities = priorities ?? throw new ArgumentNullException(nameof(priorities));
            }

            public int Version
            {
                get { return 1; }
            }

            public void EvaluateBatch(AfterStateList list, int offset, int count, int perspective,
                                      in VectorizerScalars scalars, Span<float> results)
            {
                for (int i = 0; i < count; i++)
                {
                    results[i] = _values[i];
                }
            }

            public void ScoreBatch(AfterStateList list, int offset, int count, int perspective,
                                   in VectorizerScalars scalars, Span<float> results)
            {
                for (int i = 0; i < count; i++)
                {
                    results[i] = _priorities[i];
                }
            }
        }

        /// <summary>Değer azalan, öncelik artan: iki kafa <b>zıt</b> adayı işaret eder.</summary>
        private static ScriptedEvaluator Opposed()
        {
            int cap = AfterStateList.DefaultCapacity;
            var values = new float[cap];
            var priorities = new float[cap];
            for (int i = 0; i < cap; i++)
            {
                values[i] = 1.0f - 0.0001f * i;
                priorities[i] = 0.001f * i;
            }

            return new ScriptedEvaluator(values, priorities);
        }

        /// <summary>Değer azalan, öncelik <b>sabit</b>: politika sinyali yok.</summary>
        private static ScriptedEvaluator FlatPolicy()
        {
            int cap = AfterStateList.DefaultCapacity;
            var values = new float[cap];
            var priorities = new float[cap];
            for (int i = 0; i < cap; i++)
            {
                values[i] = 1.0f - 0.0001f * i;
                priorities[i] = 1.0f;
            }

            return new ScriptedEvaluator(values, priorities);
        }

        private static SearchSettings Settings(float weight, bool policyOrdering = true)
        {
            return new SearchSettings
            {
                DepthPly = 0,
                MaxCandidatesRoot = 0,
                MaxCandidatesInner = 0,
                UseAlphaBeta = true,
                UseStar1 = true,
                UseEvalCache = false,
                UsePolicyOrdering = policyOrdering,
                ExactRootScores = false,
                PolicyTemperature = 1.0f,
                TranspositionCapacity = 0,
                UseBearoffCutoff = false,
                DistillMode = false,
                RankBlendWeight = weight
            };
        }

        private static SearchResult Run(BackgammonState state, SearchSettings ss,
                                        IPositionEvaluator evaluator, IPolicyEvaluator? policy,
                                        out SearchWorkspace ws)
        {
            ws = new SearchWorkspace(16);
            return BackgammonSearch.Search(state, ss, Es, ws, evaluator, policy);
        }

        /// <summary>Kök adayları arasında en yüksek / en düşük <c>Score</c>'lu diziyi bulur.</summary>
        private static MoveSequence Extreme(ReadOnlySpan<RootCandidate> candidates, bool highest)
        {
            MoveSequence best = default;
            float bestScore = highest ? float.NegativeInfinity : float.PositiveInfinity;
            for (int i = 0; i < candidates.Length; i++)
            {
                float s = candidates[i].Score;
                if (highest ? s > bestScore : s < bestScore)
                {
                    bestScore = s;
                    best = candidates[i].Sequence;
                }
            }

            return best;
        }

        [Test]
        public void Default_BlendOff()
        {
            Assert.That(SearchSettings.Default.RankBlendWeight, Is.EqualTo(0f),
                        "F8-33: Default geriye dönük uyumlu kalmalı (karışım kapalı)");
            Assert.That(SearchSettings.Reference(1).RankBlendWeight, Is.EqualTo(0f),
                        "F8-33: Reference karışımsız kalmalı");
        }

        [Test]
        public void Strength_IsZeroPlyPlusBlend()
        {
            SearchSettings s = SearchSettings.Strength;
            SearchSettings d = SearchSettings.Default;

            Assert.That(s.RankBlendWeight, Is.EqualTo(0.9f), "F8-32 taraması w = 0,9'u optimal buldu");
            Assert.That(s.DepthPly, Is.EqualTo(0),
                        "F8-35: 1-ply arama değer kafası düzeldikçe daha da zararlı (hedef uyumsuzluğu)");
            Assert.That(s.IsProductionViable, Is.True, "depth 0 üretimde geçerli olmalı");
            Assert.That(s.MaxCandidatesRoot, Is.EqualTo(d.MaxCandidatesRoot));
            Assert.That(s.MaxCandidatesInner, Is.EqualTo(d.MaxCandidatesInner));
            Assert.That(s.UseAlphaBeta, Is.EqualTo(d.UseAlphaBeta));
            Assert.That(s.UseStar1, Is.EqualTo(d.UseStar1));
            Assert.That(s.UseEvalCache, Is.EqualTo(d.UseEvalCache));
            Assert.That(s.UsePolicyOrdering, Is.EqualTo(d.UsePolicyOrdering));
            Assert.That(s.ExactRootScores, Is.EqualTo(d.ExactRootScores));
            Assert.That(s.PolicyTemperature, Is.EqualTo(d.PolicyTemperature));
            Assert.That(s.TranspositionCapacity, Is.EqualTo(d.TranspositionCapacity));
            Assert.That(s.UseBearoffCutoff, Is.EqualTo(d.UseBearoffCutoff));
            Assert.That(s.DistillMode, Is.EqualTo(d.DistillMode));
        }

        [Test]
        public void Weight_OutOfRange_Throws()
        {
            BackgammonState state = SearchTestSupport.MidGame();
            ScriptedEvaluator ev = Opposed();

            Assert.That(ThrowsOnWeight(state, ev, -0.01f), Is.True, "negatif ağırlık reddedilmeli");
            Assert.That(ThrowsOnWeight(state, ev, 1.01f), Is.True, "1'den büyük ağırlık reddedilmeli");
            Assert.That(ThrowsOnWeight(state, ev, 0f), Is.False, "0 geçerli olmalı");
            Assert.That(ThrowsOnWeight(state, ev, 1f), Is.False, "1 geçerli olmalı");
        }

        private static bool ThrowsOnWeight(BackgammonState state, ScriptedEvaluator ev, float weight)
        {
            var ws = new SearchWorkspace(16);
            try
            {
                BackgammonSearch.Search(state, Settings(weight), Es, ws, ev, ev);
                return false;
            }
            catch (ArgumentException)
            {
                return true;
            }
        }

        [Test]
        public void WeightZero_SelectsValueArgmax()
        {
            BackgammonState state = SearchTestSupport.MidGame();
            ScriptedEvaluator ev = Opposed();

            SearchWorkspace ws;
            SearchResult r = Run(state, Settings(0f), ev, ev, out ws);

            Assert.That(r.CandidateCount, Is.GreaterThan(1), "test için birden çok aday gerekli");
            Assert.That(r.BestSequence.ToString(), Is.EqualTo(Extreme(r.RootCandidates, true).ToString()),
                        "w = 0 iken seçim değer kafasının argmax'ı olmalı");
        }

        [Test]
        public void WeightOne_SelectsPolicyArgmax()
        {
            BackgammonState state = SearchTestSupport.MidGame();
            ScriptedEvaluator ev = Opposed();

            SearchWorkspace ws;
            SearchResult r = Run(state, Settings(1f), ev, ev, out ws);

            Assert.That(r.BestSequence.ToString(), Is.EqualTo(Extreme(r.RootCandidates, false).ToString()),
                        "w = 1 iken seçim politika kafasının argmax'ı olmalı");
        }

        [Test]
        public void WeightZeroAndOne_Disagree()
        {
            BackgammonState state = SearchTestSupport.MidGame();
            ScriptedEvaluator ev = Opposed();

            SearchWorkspace ws0;
            SearchResult r0 = Run(state, Settings(0f), ev, ev, out ws0);
            SearchWorkspace ws1;
            SearchResult r1 = Run(state, Settings(1f), ev, ev, out ws1);

            Assert.That(r0.BestSequence.ToString(), Is.Not.EqualTo(r1.BestSequence.ToString()),
                        "zıt kafalar farklı aday seçmeli (aksi halde test anlamsız)");
        }

        [Test]
        public void WeightNineTenths_FollowsPolicy()
        {
            BackgammonState state = SearchTestSupport.MidGame();
            ScriptedEvaluator ev = Opposed();

            SearchWorkspace ws;
            SearchResult r = Run(state, Settings(0.9f), ev, ev, out ws);

            Assert.That(r.BestSequence.ToString(), Is.EqualTo(Extreme(r.RootCandidates, false).ToString()),
                        "w = 0,9 iken politika sinyali baskın olmalı");
        }

        [Test]
        public void Blend_ScoreMatchesChosenCandidate()
        {
            BackgammonState state = SearchTestSupport.MidGame();
            ScriptedEvaluator ev = Opposed();

            SearchWorkspace ws;
            SearchResult r = Run(state, Settings(0.9f), ev, ev, out ws);

            float chosen = float.NaN;
            for (int i = 0; i < r.RootCandidates.Length; i++)
            {
                if (r.RootCandidates[i].Sequence.ToString() == r.BestSequence.ToString())
                {
                    chosen = r.RootCandidates[i].Score;
                    break;
                }
            }

            Assert.That(float.IsNaN(chosen), Is.False, "seçilen aday kök adaylar arasında olmalı");
            Assert.That(r.EvaluationScore, Is.EqualTo(chosen).Within(SearchTestSupport.Tolerance),
                        "F8-33: skor seçilen adayın değer kafası equity'si olmalı (skor/hamle tutarlı)");
        }

        [Test]
        public void FlatPolicy_FallsBackToValueRanking()
        {
            BackgammonState state = SearchTestSupport.MidGame();
            ScriptedEvaluator ev = FlatPolicy();

            SearchWorkspace ws;
            SearchResult r = Run(state, Settings(0.9f), ev, ev, out ws);

            Assert.That(r.BestSequence.ToString(), Is.EqualTo(Extreme(r.RootCandidates, true).ToString()),
                        "sabit politika sütunu (sd = 0) karışıma katkı vermemeli");
        }

        [Test]
        public void NoPolicyEvaluator_FallsBackToValueRanking()
        {
            BackgammonState state = SearchTestSupport.MidGame();
            ScriptedEvaluator ev = Opposed();

            SearchWorkspace ws;
            SearchResult r = Run(state, Settings(0.9f), ev, null, out ws);

            Assert.That(r.BestSequence.ToString(), Is.EqualTo(Extreme(r.RootCandidates, true).ToString()),
                        "politika değerlendiricisi yoksa karışım uygulanamaz");
        }

        [Test]
        public void PolicyOrderingDisabled_FallsBackToValueRanking()
        {
            BackgammonState state = SearchTestSupport.MidGame();
            ScriptedEvaluator ev = Opposed();

            SearchWorkspace ws;
            SearchResult r = Run(state, Settings(0.9f, policyOrdering: false), ev, ev, out ws);

            Assert.That(r.BestSequence.ToString(), Is.EqualTo(Extreme(r.RootCandidates, true).ToString()),
                        "UsePolicyOrdering = false iken politika öncelikleri hiç hesaplanmaz");
        }

        [Test]
        public void WeightZero_MatchesNoPolicyRun()
        {
            BackgammonState state = SearchTestSupport.MidGame();
            ScriptedEvaluator ev = Opposed();

            SearchWorkspace wsA;
            SearchResult a = Run(state, Settings(0f), ev, ev, out wsA);
            SearchWorkspace wsB;
            SearchResult b = Run(state, Settings(0f), ev, null, out wsB);

            Assert.That(a.BestSequence.ToString(), Is.EqualTo(b.BestSequence.ToString()),
                        "F8-33: w = 0 davranışı F8-33 öncesiyle birebir aynı olmalı");
            Assert.That(a.EvaluationScore, Is.EqualTo(b.EvaluationScore).Within(SearchTestSupport.Tolerance));
        }

        [Test]
        public void Blend_DoesNotChangeCandidateScores()
        {
            BackgammonState state = SearchTestSupport.MidGame();
            ScriptedEvaluator ev = Opposed();

            SearchWorkspace ws0;
            SearchResult r0 = Run(state, Settings(0f), ev, ev, out ws0);
            SearchWorkspace ws9;
            SearchResult r9 = Run(state, Settings(0.9f), ev, ev, out ws9);
            Assert.That(r9.CandidateCount, Is.EqualTo(r0.CandidateCount),
                        "karışım aday kümesini değiştirmemeli");
            Assert.That(r9.EvaluatorCalls, Is.EqualTo(r0.EvaluatorCalls),
                        "karışım ek değerlendirici çağrısı yapmamalı (bedava kazanç)");
            Assert.That(r9.PolicyCalls, Is.EqualTo(r0.PolicyCalls),
                        "karışım ek politika çağrısı yapmamalı");
        }

        // ------------------------------------------------------------------
        // F8-37: faz basina karisim agirligi
        // ------------------------------------------------------------------

        [Test]
        public void PhaseWeights_OffByDefault()
        {
            Assert.That(SearchSettings.Default.UsePhaseBlendWeights, Is.False,
                        "F8-37: Default faz agirliklarini kullanmamali (F8-33 davranisi korunur)");
            Assert.That(SearchSettings.Reference(1).UsePhaseBlendWeights, Is.False,
                        "F8-37: Reference faz agirliklarini kullanmamali");
        }

        [Test]
        public void PhaseWeights_Disabled_FallsBackToUniformWeight()
        {
            var s = new SearchSettings
            {
                RankBlendWeight = 0.4f,
                UsePhaseBlendWeights = false,
                RankBlendWeightBar = 0.1f,
                RankBlendWeightContact = 0.2f,
                RankBlendWeightRace = 0.3f
            };

            Assert.That(s.RankBlendWeightFor(BoardPhase.Bar), Is.EqualTo(0.4f));
            Assert.That(s.RankBlendWeightFor(BoardPhase.Contact), Is.EqualTo(0.4f));
            Assert.That(s.RankBlendWeightFor(BoardPhase.Race), Is.EqualTo(0.4f));
        }

        [Test]
        public void PhaseWeights_Enabled_DispatchesPerPhase()
        {
            var s = new SearchSettings
            {
                RankBlendWeight = 0.4f,
                UsePhaseBlendWeights = true,
                RankBlendWeightBar = 0.1f,
                RankBlendWeightContact = 0.2f,
                RankBlendWeightRace = 0.3f
            };

            Assert.That(s.RankBlendWeightFor(BoardPhase.Bar), Is.EqualTo(0.1f));
            Assert.That(s.RankBlendWeightFor(BoardPhase.Contact), Is.EqualTo(0.2f));
            Assert.That(s.RankBlendWeightFor(BoardPhase.Race), Is.EqualTo(0.3f));
        }

        [Test]
        public void Strength_UsesPhaseWeights()
        {
            SearchSettings s = SearchSettings.Strength;

            Assert.That(s.UsePhaseBlendWeights, Is.True, "F8-37: Strength faz agirliklarini kullanmali");
            Assert.That(s.RankBlendWeightBar, Is.EqualTo(0.2f));
            Assert.That(s.RankBlendWeightContact, Is.EqualTo(0.6f));
            Assert.That(s.RankBlendWeightRace, Is.EqualTo(0.9f));
            Assert.That(s.RankBlendWeightFor(BoardPhase.Bar), Is.EqualTo(0.2f));
            Assert.That(s.RankBlendWeightFor(BoardPhase.Contact), Is.EqualTo(0.6f));
            Assert.That(s.RankBlendWeightFor(BoardPhase.Race), Is.EqualTo(0.9f));
        }

        [Test]
        public void PhaseWeights_OutOfRange_Throws()
        {
            BackgammonState state = SearchTestSupport.MidGame();
            ScriptedEvaluator ev = Opposed();

            Assert.That(ThrowsOnPhaseWeight(state, ev, bar: -0.01f), Is.True, "negatif bar agirligi reddedilmeli");
            Assert.That(ThrowsOnPhaseWeight(state, ev, contact: 1.01f), Is.True, "1'den buyuk contact agirligi reddedilmeli");
            Assert.That(ThrowsOnPhaseWeight(state, ev, race: float.NaN), Is.True, "NaN yaris agirligi reddedilmeli");
            Assert.That(ThrowsOnPhaseWeight(state, ev), Is.False, "gecerli agirliklar kabul edilmeli");
        }

        private static bool ThrowsOnPhaseWeight(BackgammonState state, ScriptedEvaluator ev,
                                                float bar = 0.2f, float contact = 0.6f, float race = 0.9f)
        {
            SearchSettings ss = Settings(0.9f);
            ss.UsePhaseBlendWeights = true;
            ss.RankBlendWeightBar = bar;
            ss.RankBlendWeightContact = contact;
            ss.RankBlendWeightRace = race;

            var ws = new SearchWorkspace(16);
            try
            {
                BackgammonSearch.Search(state, ss, Es, ws, ev, ev);
                return false;
            }
            catch (ArgumentException)
            {
                return true;
            }
        }

        [Test]
        public void PhaseWeights_ContactRoot_UsesContactWeight()
        {
            BackgammonState state = SearchTestSupport.MidGame();
            ScriptedEvaluator ev = Opposed();

            Assert.That(BoardPhaseClassifier.Classify(state.board), Is.EqualTo(BoardPhase.Contact),
                        "MidGame temas fazinda olmali (testin onkosulu)");

            SearchWorkspace wsPolicy;
            SearchResult rPolicy = Run(state, PhaseSettings(bar: 0f, contact: 1f, race: 0f), ev, ev, out wsPolicy);
            Assert.That(rPolicy.BestSequence.ToString(), Is.EqualTo(Extreme(rPolicy.RootCandidates, false).ToString()),
                        "contact agirligi 1 iken politika argmax'i secilmeli");

            SearchWorkspace wsValue;
            SearchResult rValue = Run(state, PhaseSettings(bar: 1f, contact: 0f, race: 1f), ev, ev, out wsValue);
            Assert.That(rValue.BestSequence.ToString(), Is.EqualTo(Extreme(rValue.RootCandidates, true).ToString()),
                        "contact agirligi 0 iken deger argmax'i secilmeli (bar/yaris agirliklari yok sayilir)");
        }

        [Test]
        public void PhaseWeights_RaceRoot_UsesRaceWeight()
        {
            BackgammonState state = SearchTestSupport.BearOff();
            ScriptedEvaluator ev = Opposed();

            Assert.That(BoardPhaseClassifier.Classify(state.board), Is.EqualTo(BoardPhase.Race),
                        "BearOff yaris fazinda olmali (testin onkosulu)");

            SearchWorkspace wsPolicy;
            SearchResult rPolicy = Run(state, PhaseSettings(bar: 0f, contact: 0f, race: 1f), ev, ev, out wsPolicy);
            Assert.That(rPolicy.CandidateCount, Is.GreaterThan(1), "test icin birden cok aday gerekli");
            Assert.That(rPolicy.BestSequence.ToString(), Is.EqualTo(Extreme(rPolicy.RootCandidates, false).ToString()),
                        "yaris agirligi 1 iken politika argmax'i secilmeli");

            SearchWorkspace wsValue;
            SearchResult rValue = Run(state, PhaseSettings(bar: 1f, contact: 1f, race: 0f), ev, ev, out wsValue);
            Assert.That(rValue.BestSequence.ToString(), Is.EqualTo(Extreme(rValue.RootCandidates, true).ToString()),
                        "yaris agirligi 0 iken deger argmax'i secilmeli (bar/contact agirliklari yok sayilir)");
        }

        private static SearchSettings PhaseSettings(float bar, float contact, float race)
        {
            SearchSettings ss = Settings(0.5f);
            ss.UsePhaseBlendWeights = true;
            ss.RankBlendWeightBar = bar;
            ss.RankBlendWeightContact = contact;
            ss.RankBlendWeightRace = race;
            return ss;
        }
    }
}
