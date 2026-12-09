using System;
using Backgammon.Core;

namespace Backgammon.Tests
{
    /// <summary>
    /// F8-31: <see cref="BoardPhaseClassifier"/> ve <see cref="PhaseAwareEvaluator"/> testleri.
    /// </summary>
    [TestFixture]
    public sealed class PhaseAwareTests
    {
        // ------------------------------------------------------------------
        // Siniflandirici
        // ------------------------------------------------------------------

        [Test]
        public void Classify_WhiteOnBar_IsBar()
        {
            BackgammonState s = SearchTestSupport.WhiteOnBar();
            Assert.That(BoardPhaseClassifier.Classify(s.board), Is.EqualTo(BoardPhase.Bar));
        }

        [Test]
        public void Classify_BlackOnBar_IsBar()
        {
            BackgammonState s = SearchTestSupport.BlackOnBar();
            Assert.That(BoardPhaseClassifier.Classify(s.board), Is.EqualTo(BoardPhase.Bar));
        }

        [Test]
        public void Classify_MidGame_IsContact()
        {
            BackgammonState s = SearchTestSupport.MidGame();
            Assert.That(BoardPhaseClassifier.Classify(s.board), Is.EqualTo(BoardPhase.Contact));
        }

        [Test]
        public void Classify_BearOff_IsRace()
        {
            BackgammonState s = SearchTestSupport.BearOff();
            Assert.That(BoardPhaseClassifier.Classify(s.board), Is.EqualTo(BoardPhase.Race));
        }

        [Test]
        public void Classify_StartingPosition_IsContact()
        {
            var s = new BackgammonState();
            Assert.That(BoardPhaseClassifier.Classify(s.board), Is.EqualTo(BoardPhase.Contact));
        }

        [Test]
        public void Classify_RejectsWrongBoardLength()
        {
            var shortBoard = new sbyte[25];
            Assert.Throws<ArgumentException>(() => BoardPhaseClassifier.Classify(shortBoard));
        }

        [Test]
        public void IsRace_AgreesWithClassify()
        {
            BackgammonState race = SearchTestSupport.BearOff();
            BackgammonState contact = SearchTestSupport.MidGame();
            Assert.That(BoardPhaseClassifier.IsRace(race.board), Is.True);
            Assert.That(BoardPhaseClassifier.IsRace(contact.board), Is.False);
        }

        /// <summary>
        /// Python <c>er_harness.classify_phase</c> ile <b>ayni</b> etiketler. Tahtalar
        /// <c>ml/artifacts/reference_corpus_v3.json</c> icinden alinmistir; beklenen etiketler
        /// Python tarafinda hesaplanmistir. Bu, iki dildeki tanimin kaymasini yakalar.
        /// </summary>
        [TestCase("v2-8017", BoardPhase.Contact,
            new sbyte[] { 0, -8, -2, 0, -1, 1, -2, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, -1, 0, 0, 2, 3, 4, 5, 0 })]
        [TestCase("v2-8096", BoardPhase.Contact,
            new sbyte[] { 0, -1, 0, -1, 1, -1, -6, 0, -1, 0, 0, 0, 2, 0, 1, 0, 1, 2, -1, 6, 0, 1, -1, 1, -3, 0 })]
        [TestCase("v2-7983", BoardPhase.Contact,
            new sbyte[] { 0, -2, 1, -2, 0, 0, -4, 0, 0, 0, 1, 0, 1, -4, 0, 2, 0, -1, 3, 3, 0, -1, -1, 2, 2, 0 })]
        [TestCase("v2-7948", BoardPhase.Bar,
            new sbyte[] { 0, 2, -1, -5, 0, -1, -2, 0, -2, 1, 1, 0, 0, -1, 0, -1, 0, 1, 0, 3, -1, 0, 4, 2, 1, -1 })]
        [TestCase("v2-7937", BoardPhase.Bar,
            new sbyte[] { 1, 2, 0, -3, -1, 0, -4, 0, -1, 0, 0, 0, 3, -4, 0, 0, 0, 2, 0, 4, -1, 0, 3, 0, -1, 0 })]
        [TestCase("v2-7966", BoardPhase.Race,
            new sbyte[] { 0, 0, -1, -8, 0, 0, -2, 0, 0, 0, -1, -1, 0, 0, 0, 0, 0, 0, 0, -1, 0, -1, 0, 3, 7, 0 })]
        [TestCase("v2-8073", BoardPhase.Race,
            new sbyte[] { 0, 0, -8, -3, -2, 0, -1, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 2, 3, 8, 0 })]
        [TestCase("v2-8075", BoardPhase.Race,
            new sbyte[] { 0, 0, -7, -2, -2, 0, -1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 0, 1, 0, 0, 0, 2, 2, 9, 0 })]
        public void Classify_MatchesPythonReferenceLabels(string name, BoardPhase expected, sbyte[] board)
        {
            Assert.That(board.Length, Is.EqualTo(AfterStateList.BoardSize), name);
            Assert.That(BoardPhaseClassifier.Classify(board), Is.EqualTo(expected), name);
        }

        // ------------------------------------------------------------------
        // Ayarlar
        // ------------------------------------------------------------------

        [Test]
        public void Default_BlendsOnlyRace()
        {
            PhaseAwareOptions o = PhaseAwareOptions.Default;
            Assert.That(o.BarAlpha, Is.EqualTo(1f));
            Assert.That(o.ContactAlpha, Is.EqualTo(1f));
            Assert.That(o.RaceAlpha, Is.EqualTo(0.5f));
            Assert.That(o.DisablePhaseReadout, Is.False);
            Assert.That(o.AnyBlend, Is.True);
        }

        [Test]
        public void MeasuredProfile_MatchesF830Numbers()
        {
            PhaseAwareOptions o = PhaseAwareOptions.MeasuredProfile;
            Assert.That(o.BarAlpha, Is.EqualTo(1f));
            Assert.That(o.ContactAlpha, Is.EqualTo(0.9f));
            Assert.That(o.RaceAlpha, Is.EqualTo(0.4f));
        }

        [Test]
        public void AlphaFor_MapsEveryPhase()
        {
            PhaseAwareOptions o = PhaseAwareOptions.MeasuredProfile;
            Assert.That(o.AlphaFor(BoardPhase.Bar), Is.EqualTo(1f));
            Assert.That(o.AlphaFor(BoardPhase.Contact), Is.EqualTo(0.9f));
            Assert.That(o.AlphaFor(BoardPhase.Race), Is.EqualTo(0.4f));
        }

        [Test]
        public void AnyBlend_FalseWhenAllAlphasAreOne()
        {
            var o = new PhaseAwareOptions { BarAlpha = 1f, ContactAlpha = 1f, RaceAlpha = 1f };
            Assert.That(o.AnyBlend, Is.False);
        }

        [TestCase(-0.1f)]
        [TestCase(1.1f)]
        [TestCase(float.NaN)]
        public void Validate_RejectsOutOfRangeAlpha(float alpha)
        {
            var o = new PhaseAwareOptions { BarAlpha = 1f, ContactAlpha = 1f, RaceAlpha = alpha };
            Assert.Throws<ArgumentOutOfRangeException>(() => o.Validate());
        }

        // ------------------------------------------------------------------
        // Dekorator
        // ------------------------------------------------------------------

        [Test]
        public void Constructor_RejectsNullInner()
        {
            Assert.Throws<ArgumentNullException>(
                () => new PhaseAwareEvaluator(null, PhaseAwareOptions.Default));
        }

        [Test]
        public void Constructor_RejectsInvalidOptions()
        {
            var bad = new PhaseAwareOptions { BarAlpha = 1f, ContactAlpha = 1f, RaceAlpha = 2f };
            Assert.Throws<ArgumentOutOfRangeException>(
                () => new PhaseAwareEvaluator(new PerspectiveEvaluator(), bad));
        }

        [Test]
        public void Version_DiffersFromInner()
        {
            var inner = new PerspectiveEvaluator { Version = 7 };
            var evaluator = new PhaseAwareEvaluator(inner, PhaseAwareOptions.Default);
            Assert.That(evaluator.Version, Is.Not.EqualTo(inner.Version));
        }

        [Test]
        public void IsExactFor_ForwardsToInner()
        {
            var inner = new ExactPerspectiveEvaluator();
            var evaluator = new PhaseAwareEvaluator(inner, PhaseAwareOptions.Default);
            Assert.That(evaluator.IsExactFor(SearchTestSupport.BearOff().board), Is.True);
        }

        [Test]
        public void IsExactFor_FalseWhenInnerDoesNotImplementIt()
        {
            var evaluator = new PhaseAwareEvaluator(new PerspectiveEvaluator(), PhaseAwareOptions.Default);
            Assert.That(evaluator.IsExactFor(SearchTestSupport.BearOff().board), Is.False);
        }

        [Test]
        public void EvaluateBatch_Disabled_IsPurePassThrough()
        {
            var inner = new PerspectiveEvaluator();
            PhaseAwareOptions options = PhaseAwareOptions.Default;
            options.DisablePhaseReadout = true;
            var evaluator = new PhaseAwareEvaluator(inner, options);

            AfterStateList list = BuildList(SearchTestSupport.BearOff());
            var results = new float[list.Count];
            evaluator.EvaluateBatch(list, 0, list.Count, 1, default, results);

            Assert.That(inner.Calls, Is.EqualTo(1));
            for (int i = 0; i < list.Count; i++)
            {
                Assert.That(results[i], Is.EqualTo(PerspectiveEvaluator.ValueOf(1, i)).Within(1e-6f));
            }
        }

        [Test]
        public void EvaluateBatch_ContactOnly_DoesNotPayForSecondPass()
        {
            var inner = new PerspectiveEvaluator();
            var evaluator = new PhaseAwareEvaluator(inner, PhaseAwareOptions.Default);

            AfterStateList list = BuildList(SearchTestSupport.MidGame());
            var results = new float[list.Count];
            evaluator.EvaluateBatch(list, 0, list.Count, 1, default, results);

            Assert.That(inner.Calls, Is.EqualTo(1));
            for (int i = 0; i < list.Count; i++)
            {
                Assert.That(results[i], Is.EqualTo(PerspectiveEvaluator.ValueOf(1, i)).Within(1e-6f));
            }
        }

        [Test]
        public void EvaluateBatch_Race_BlendsBothPerspectives()
        {
            var inner = new PerspectiveEvaluator();
            var evaluator = new PhaseAwareEvaluator(inner, PhaseAwareOptions.Default);

            AfterStateList list = BuildList(SearchTestSupport.BearOff());
            var results = new float[list.Count];
            evaluator.EvaluateBatch(list, 0, list.Count, 1, default, results);

            Assert.That(inner.Calls, Is.EqualTo(2));
            for (int i = 0; i < list.Count; i++)
            {
                float vTurn = PerspectiveEvaluator.ValueOf(1, i);
                float vOpp = PerspectiveEvaluator.ValueOf(-1, i);
                float expected = (0.5f * vTurn) - (0.5f * vOpp);
                Assert.That(results[i], Is.EqualTo(expected).Within(1e-6f));
            }
        }

        [Test]
        public void EvaluateBatch_RaceWithAlphaOne_IsPurePassThrough()
        {
            var inner = new PerspectiveEvaluator();
            var options = new PhaseAwareOptions { BarAlpha = 1f, ContactAlpha = 1f, RaceAlpha = 1f };
            var evaluator = new PhaseAwareEvaluator(inner, options);

            AfterStateList list = BuildList(SearchTestSupport.BearOff());
            var results = new float[list.Count];
            evaluator.EvaluateBatch(list, 0, list.Count, 1, default, results);

            Assert.That(inner.Calls, Is.EqualTo(1));
            for (int i = 0; i < list.Count; i++)
            {
                Assert.That(results[i], Is.EqualTo(PerspectiveEvaluator.ValueOf(1, i)).Within(1e-6f));
            }
        }

        [Test]
        public void EvaluateBatch_MixedBatch_BlendsOnlyRaceRows()
        {
            var inner = new PerspectiveEvaluator();
            var evaluator = new PhaseAwareEvaluator(inner, PhaseAwareOptions.Default);

            AfterStateList list = BuildMixedList();
            var results = new float[list.Count];
            evaluator.EvaluateBatch(list, 0, list.Count, 1, default, results);

            Assert.That(inner.Calls, Is.EqualTo(2));
            for (int i = 0; i < list.Count; i++)
            {
                bool race = BoardPhaseClassifier.IsRace(list.BoardOf(i));
                float vTurn = PerspectiveEvaluator.ValueOf(1, i);
                float vOpp = PerspectiveEvaluator.ValueOf(-1, i);
                float expected = race ? (0.5f * vTurn) - (0.5f * vOpp) : vTurn;
                Assert.That(results[i], Is.EqualTo(expected).Within(1e-6f), "satir " + i);
            }
        }

        [Test]
        public void EvaluateBatch_BlackPerspective_UsesOppositeView()
        {
            var inner = new PerspectiveEvaluator();
            var evaluator = new PhaseAwareEvaluator(inner, PhaseAwareOptions.Default);

            AfterStateList list = BuildList(SearchTestSupport.BearOff());
            var results = new float[list.Count];
            evaluator.EvaluateBatch(list, 0, list.Count, -1, default, results);

            for (int i = 0; i < list.Count; i++)
            {
                float vTurn = PerspectiveEvaluator.ValueOf(-1, i);
                float vOpp = PerspectiveEvaluator.ValueOf(1, i);
                float expected = (0.5f * vTurn) - (0.5f * vOpp);
                Assert.That(results[i], Is.EqualTo(expected).Within(1e-6f));
            }
        }

        [Test]
        public void ScoreBatch_IsPurePassThrough()
        {
            var inner = new PerspectiveEvaluator();
            var evaluator = new PhaseAwareEvaluator(inner, PhaseAwareOptions.Default);

            AfterStateList list = BuildList(SearchTestSupport.BearOff());
            var priorities = new float[list.Count];
            evaluator.ScoreBatch(list, 0, list.Count, 1, default, priorities);

            Assert.That(inner.ScoreCalls, Is.EqualTo(1));
            Assert.That(inner.EvaluateCalls, Is.EqualTo(0));
            for (int i = 0; i < list.Count; i++)
            {
                Assert.That(priorities[i], Is.EqualTo(PerspectiveEvaluator.PriorityOf(i)).Within(1e-6f));
            }
        }

        [Test]
        public void EvaluateAndScoreBatch_MatchesSeparateCalls()
        {
            var inner = new PerspectiveEvaluator();
            var evaluator = new PhaseAwareEvaluator(inner, PhaseAwareOptions.Default);

            AfterStateList list = BuildList(SearchTestSupport.BearOff());
            var combinedValues = new float[list.Count];
            var combinedPriorities = new float[list.Count];
            evaluator.EvaluateAndScoreBatch(list, 0, list.Count, 1, default, combinedValues, combinedPriorities);

            var separateValues = new float[list.Count];
            var separatePriorities = new float[list.Count];
            evaluator.EvaluateBatch(list, 0, list.Count, 1, default, separateValues);
            evaluator.ScoreBatch(list, 0, list.Count, 1, default, separatePriorities);

            for (int i = 0; i < list.Count; i++)
            {
                Assert.That(combinedValues[i], Is.EqualTo(separateValues[i]).Within(1e-6f));
                Assert.That(combinedPriorities[i], Is.EqualTo(separatePriorities[i]).Within(1e-6f));
            }
        }

        [Test]
        public void EvaluateAndScoreBatch_ContactOnly_DelegatesToInnerCombined()
        {
            var inner = new PerspectiveEvaluator();
            var evaluator = new PhaseAwareEvaluator(inner, PhaseAwareOptions.Default);

            AfterStateList list = BuildList(SearchTestSupport.MidGame());
            var values = new float[list.Count];
            var priorities = new float[list.Count];
            evaluator.EvaluateAndScoreBatch(list, 0, list.Count, 1, default, values, priorities);

            Assert.That(inner.CombinedCalls, Is.EqualTo(1));
            Assert.That(inner.Calls, Is.EqualTo(2));
        }

        [Test]
        public void EvaluateBatch_RejectsNonZeroOffset()
        {
            var evaluator = new PhaseAwareEvaluator(new PerspectiveEvaluator(), PhaseAwareOptions.Default);
            AfterStateList list = BuildList(SearchTestSupport.BearOff());
            var results = new float[list.Count];
            Assert.Throws<ArgumentException>(
                () => evaluator.EvaluateBatch(list, 1, list.Count - 1, 1, default, results));
        }

        [Test]
        public void EvaluateBatch_RejectsTerminalRecord()
        {
            var evaluator = new PhaseAwareEvaluator(new PerspectiveEvaluator(), PhaseAwareOptions.Default);
            AfterStateList list = BuildList(SearchTestSupport.BearOff());
            list.IsTerminal[0] = true;
            var results = new float[list.Count];
            Assert.Throws<ArgumentException>(
                () => evaluator.EvaluateBatch(list, 0, list.Count, 1, default, results));
        }

        [Test]
        public void EvaluateBatch_ZeroCount_DoesNotCallInner()
        {
            var inner = new PerspectiveEvaluator();
            var evaluator = new PhaseAwareEvaluator(inner, PhaseAwareOptions.Default);
            AfterStateList list = BuildList(SearchTestSupport.BearOff());
            var results = new float[list.Count];
            evaluator.EvaluateBatch(list, 0, 0, 1, default, results);
            Assert.That(inner.Calls, Is.EqualTo(0));
        }

        // ------------------------------------------------------------------
        // Yardimcilar
        // ------------------------------------------------------------------

        private static AfterStateList BuildList(BackgammonState template)
        {
            var list = new AfterStateList(16);
            for (int i = 0; i < 4; i++)
            {
                list.AddPass(template);
            }

            return list;
        }

        private static AfterStateList BuildMixedList()
        {
            var list = new AfterStateList(16);
            list.AddPass(SearchTestSupport.MidGame());
            list.AddPass(SearchTestSupport.BearOff());
            list.AddPass(SearchTestSupport.WhiteOnBar());
            list.AddPass(SearchTestSupport.BearOff());
            return list;
        }

        /// <summary>
        /// Perspektife <b>duyarli</b> sahte degerlendirici: <c>perspective * 0.1 * (i+1) + 0.25</c>.
        /// Karisim <c>0.1 * (i+1)</c> verir, saf <c>V(hamle yapan)</c> ise <c>0.1 * (i+1) + 0.25</c>;
        /// boylece iki yol ayirt edilebilir.
        /// </summary>
        private sealed class PerspectiveEvaluator : IPolicyValueEvaluator, ICombinedBatchEvaluator
        {
            public int Version { get; set; }

            public int Calls;

            public int EvaluateCalls;

            public int ScoreCalls;

            public int CombinedCalls;

            public static float ValueOf(int perspective, int index)
            {
                return (perspective * 0.1f * (index + 1)) + 0.25f;
            }

            public static float PriorityOf(int index)
            {
                return 1f / (index + 1);
            }

            public void EvaluateBatch(AfterStateList list, int offset, int count, int perspective,
                                      in VectorizerScalars scalars, Span<float> results)
            {
                Calls++;
                EvaluateCalls++;
                for (int i = 0; i < count; i++)
                {
                    results[i] = ValueOf(perspective, i);
                }
            }

            public void ScoreBatch(AfterStateList list, int offset, int count, int perspective,
                                   in VectorizerScalars scalars, Span<float> priorities)
            {
                Calls++;
                ScoreCalls++;
                for (int i = 0; i < count; i++)
                {
                    priorities[i] = PriorityOf(i);
                }
            }

            public void EvaluateAndScoreBatch(AfterStateList list, int offset, int count, int perspective,
                                              in VectorizerScalars scalars, Span<float> results,
                                              Span<float> priorities)
            {
                CombinedCalls++;
                EvaluateBatch(list, offset, count, perspective, scalars, results);
                ScoreBatch(list, offset, count, perspective, scalars, priorities);
            }
        }

        /// <summary>Kesin deger verebilen sahte degerlendirici (decorator iletim testi).</summary>
        private sealed class ExactPerspectiveEvaluator : IPolicyValueEvaluator, IExactValueEvaluator
        {
            public int Version
            {
                get { return 1; }
            }

            public bool IsExactFor(ReadOnlySpan<sbyte> board)
            {
                return true;
            }

            public void EvaluateBatch(AfterStateList list, int offset, int count, int perspective,
                                      in VectorizerScalars scalars, Span<float> results)
            {
                for (int i = 0; i < count; i++)
                {
                    results[i] = 0f;
                }
            }

            public void ScoreBatch(AfterStateList list, int offset, int count, int perspective,
                                   in VectorizerScalars scalars, Span<float> priorities)
            {
                for (int i = 0; i < count; i++)
                {
                    priorities[i] = 1f / count;
                }
            }
        }
    }
}