using System;
using System.Collections.Generic;
using System.IO;
using Backgammon.Core;

namespace Backgammon.Inference.Tests
{
    /// <summary>
    /// F8-50.41: <see cref="OnnxEnsembleEvaluator"/> sozlesme testleri.
    /// </summary>
    [TestFixture]
    public sealed class EnsembleEvaluatorTests
    {
        private static string ModelDir
        {
            get { return Path.Combine(TestContext.CurrentContext.TestDirectory, "Models"); }
        }

        private static string V1Path
        {
            get { return Path.Combine(ModelDir, "model_v1.onnx"); }
        }

        private static string V2Path
        {
            get { return Path.Combine(ModelDir, "model_output_version_2.onnx"); }
        }

        private static VectorizerScalars MoneyScalars()
        {
            return new VectorizerScalars(1, 0, 0, 0, 0, false);
        }

        private static AfterStateList BuildList(int minCount, out int nonTerminal)
        {
            var list = new AfterStateList(512);
            nonTerminal = 0;

            var rng = new Xoshiro256StarStar(0x5EEDF6BUL);
            var state = new BackgammonState();
            var scratch = new AfterStateList();
            var tmp = new BackgammonState();

            while (nonTerminal < minCount)
            {
                BackgammonEngine.NewGame(state, MatchSettings.MoneyGame);

                int plies = 0;
                while (plies < 200 && nonTerminal < minCount)
                {
                    GameResult result;
                    if (BackgammonEngine.IsGameOver(state, out result))
                    {
                        break;
                    }

                    BackgammonEngine.RollDice(state, rng);
                    scratch.Clear();
                    LegalMoveGenerator.GenerateAfterStates(state, EngineSettings.Default, scratch);

                    if (scratch.Count == 0)
                    {
                        BackgammonEngine.PassTurn(state);
                        plies++;
                        continue;
                    }

                    for (int i = 0; i < scratch.Count && nonTerminal < minCount; i++)
                    {
                        if (scratch.IsTerminal[i])
                        {
                            continue;
                        }

                        tmp.CopyFrom(state);
                        BackgammonEngine.LoadAfterState(tmp, scratch, i);
                        list.Add(tmp, scratch.Sequences[i]);
                        nonTerminal++;
                    }

                    int pick = (int)(rng.NextUInt() % (uint)scratch.Count);
                    BackgammonEngine.LoadAfterState(state, scratch, pick);
                    plies++;
                }
            }

            return list;
        }

        private static void Softmax(float[] logits, int count, float[] dst)
        {
            float max = logits[0];
            for (int i = 1; i < count; i++)
            {
                if (logits[i] > max)
                {
                    max = logits[i];
                }
            }

            float sum = 0f;
            for (int i = 0; i < count; i++)
            {
                dst[i] = MathF.Exp(logits[i] - max);
                sum += dst[i];
            }

            for (int i = 0; i < count; i++)
            {
                dst[i] /= sum;
            }
        }

        [Test]
        public void Ensemble_OfOne_MatchesSingleEvaluator()
        {
            using OnnxModelHandle handle = OnnxModelHandle.Load(V2Path, OnnxEvaluatorOptions.Default);
            using var single = new OnnxPolicyValueEvaluator(handle, OnnxEvaluatorOptions.Default);
            using var ensemble = new OnnxEnsembleEvaluator(new[] { handle }, OnnxEvaluatorOptions.Default);

            AfterStateList list = BuildList(24, out int n);
            var scalars = MoneyScalars();

            var singleValues = new float[n];
            var singlePriorities = new float[n];
            var ensembleValues = new float[n];
            var ensemblePriorities = new float[n];

            single.EvaluateAndScoreBatch(list, 0, n, 1, scalars, singleValues, singlePriorities);
            ensemble.EvaluateAndScoreBatch(list, 0, n, 1, scalars, ensembleValues, ensemblePriorities);

            for (int i = 0; i < n; i++)
            {
                Assert.That(ensembleValues[i], Is.EqualTo(singleValues[i]).Within(1e-6f), "value " + i);
                Assert.That(ensemblePriorities[i], Is.EqualTo(singlePriorities[i]).Within(1e-6f), "priority " + i);
            }
        }

        [Test]
        public void Ensemble_OfTwo_EqualsMeanOfMembers()
        {
            using OnnxModelHandle h1 = OnnxModelHandle.Load(V2Path, OnnxEvaluatorOptions.Default);
            using OnnxModelHandle h2 = OnnxModelHandle.Load(V2Path, OnnxEvaluatorOptions.Default);
            using var m1 = new OnnxPolicyValueEvaluator(h1, OnnxEvaluatorOptions.Default);
            using var m2 = new OnnxPolicyValueEvaluator(h2, OnnxEvaluatorOptions.Default);
            using var ensemble = new OnnxEnsembleEvaluator(new[] { h1, h2 }, OnnxEvaluatorOptions.Default);

            AfterStateList list = BuildList(24, out int n);
            var scalars = MoneyScalars();

            var v1 = new float[n];
            var v2 = new float[n];
            var l1 = new float[n];
            var l2 = new float[n];
            m1.EvaluateAndScoreLogitsBatch(list, 0, n, 1, scalars, v1, l1);
            m2.EvaluateAndScoreLogitsBatch(list, 0, n, 1, scalars, v2, l2);

            var expectedLogits = new float[n];
            var expectedPriorities = new float[n];
            for (int i = 0; i < n; i++)
            {
                expectedLogits[i] = 0.5f * (l1[i] + l2[i]);
            }

            Softmax(expectedLogits, n, expectedPriorities);

            var values = new float[n];
            var priorities = new float[n];
            ensemble.EvaluateAndScoreBatch(list, 0, n, 1, scalars, values, priorities);

            for (int i = 0; i < n; i++)
            {
                Assert.That(values[i], Is.EqualTo(0.5f * (v1[i] + v2[i])).Within(1e-6f), "value " + i);
                Assert.That(priorities[i], Is.EqualTo(expectedPriorities[i]).Within(1e-6f), "priority " + i);
            }
        }

        [Test]
        public void Ensemble_CombinedBatch_MatchesSeparateCalls()
        {
            using OnnxModelHandle h1 = OnnxModelHandle.Load(V2Path, OnnxEvaluatorOptions.Default);
            using OnnxModelHandle h2 = OnnxModelHandle.Load(V2Path, OnnxEvaluatorOptions.Default);
            using var ensemble = new OnnxEnsembleEvaluator(new[] { h1, h2 }, OnnxEvaluatorOptions.Default);

            AfterStateList list = BuildList(24, out int n);
            var scalars = MoneyScalars();

            var combinedValues = new float[n];
            var combinedPriorities = new float[n];
            ensemble.EvaluateAndScoreBatch(list, 0, n, 1, scalars, combinedValues, combinedPriorities);

            var separateValues = new float[n];
            var separatePriorities = new float[n];
            ensemble.EvaluateBatch(list, 0, n, 1, scalars, separateValues);
            ensemble.ScoreBatch(list, 0, n, 1, scalars, separatePriorities);

            for (int i = 0; i < n; i++)
            {
                Assert.That(combinedValues[i], Is.EqualTo(separateValues[i]).Within(1e-6f), "value " + i);
                Assert.That(combinedPriorities[i], Is.EqualTo(separatePriorities[i]).Within(1e-6f), "priority " + i);
            }
        }

        [Test]
        public void Ensemble_IsDeterministic()
        {
            using OnnxModelHandle h1 = OnnxModelHandle.Load(V2Path, OnnxEvaluatorOptions.Default);
            using OnnxModelHandle h2 = OnnxModelHandle.Load(V2Path, OnnxEvaluatorOptions.Default);
            using var ensemble = new OnnxEnsembleEvaluator(new[] { h1, h2 }, OnnxEvaluatorOptions.Default);

            AfterStateList list = BuildList(24, out int n);
            var scalars = MoneyScalars();

            var aValues = new float[n];
            var aPriorities = new float[n];
            var bValues = new float[n];
            var bPriorities = new float[n];

            ensemble.EvaluateAndScoreBatch(list, 0, n, 1, scalars, aValues, aPriorities);
            ensemble.EvaluateAndScoreBatch(list, 0, n, 1, scalars, bValues, bPriorities);

            for (int i = 0; i < n; i++)
            {
                Assert.That(bValues[i], Is.EqualTo(aValues[i]), "value " + i);
                Assert.That(bPriorities[i], Is.EqualTo(aPriorities[i]), "priority " + i);
            }
        }

        [Test]
        public void Ensemble_Distribution_IsMeanOfMembers()
        {
            using OnnxModelHandle h1 = OnnxModelHandle.Load(V2Path, OnnxEvaluatorOptions.Default);
            using OnnxModelHandle h2 = OnnxModelHandle.Load(V2Path, OnnxEvaluatorOptions.Default);
            using var m1 = new OnnxPolicyValueEvaluator(h1, OnnxEvaluatorOptions.Default);
            using var m2 = new OnnxPolicyValueEvaluator(h2, OnnxEvaluatorOptions.Default);
            using var ensemble = new OnnxEnsembleEvaluator(new[] { h1, h2 }, OnnxEvaluatorOptions.Default);

            AfterStateList list = BuildList(24, out int n);
            var scalars = MoneyScalars();

            var d1 = new OutcomeDistribution[n];
            var d2 = new OutcomeDistribution[n];
            var de = new OutcomeDistribution[n];
            m1.EvaluateDistributionBatch(list, 0, n, 1, scalars, d1);
            m2.EvaluateDistributionBatch(list, 0, n, 1, scalars, d2);
            ensemble.EvaluateDistributionBatch(list, 0, n, 1, scalars, de);

            for (int i = 0; i < n; i++)
            {
                Assert.That(de[i].Win, Is.EqualTo(0.5f * (d1[i].Win + d2[i].Win)).Within(1e-6f), "win " + i);
                Assert.That(de[i].WinGammon, Is.EqualTo(0.5f * (d1[i].WinGammon + d2[i].WinGammon)).Within(1e-6f), "gw " + i);
                Assert.That(de[i].LoseGammon, Is.EqualTo(0.5f * (d1[i].LoseGammon + d2[i].LoseGammon)).Within(1e-6f), "gl " + i);
                Assert.That(de[i].Equity, Is.EqualTo(0.5f * (d1[i].Equity + d2[i].Equity)).Within(1e-5f), "equity " + i);
            }
        }

        [Test]
        public void Ensemble_Version_DependsOnMembers()
        {
            using OnnxModelHandle h1 = OnnxModelHandle.Load(V2Path, OnnxEvaluatorOptions.Default);
            using OnnxModelHandle h2 = OnnxModelHandle.Load(V2Path, OnnxEvaluatorOptions.Default);
            using var single = new OnnxPolicyValueEvaluator(h1, OnnxEvaluatorOptions.Default);
            using var ensemble = new OnnxEnsembleEvaluator(new[] { h1, h2 }, OnnxEvaluatorOptions.Default);

            Assert.That(ensemble.Count, Is.EqualTo(2));
            int first = ensemble.Version;
            Assert.That(first, Is.Not.EqualTo(single.Version));
            Assert.That(ensemble.Version, Is.EqualTo(first));
        }

        [Test]
        public void Ensemble_RejectsEmptyAndNullMembers()
        {
            Assert.Throws<ArgumentNullException>(() => new OnnxEnsembleEvaluator(null!));
            Assert.Throws<ArgumentException>(() => new OnnxEnsembleEvaluator(Array.Empty<OnnxModelHandle>()));
            Assert.Throws<ArgumentException>(() => new OnnxEnsembleEvaluator(new OnnxModelHandle[] { null! }));
        }

        [Test]
        public void Ensemble_Dispose_ThrowsObjectDisposed()
        {
            using OnnxModelHandle h1 = OnnxModelHandle.Load(V2Path, OnnxEvaluatorOptions.Default);
            var ensemble = new OnnxEnsembleEvaluator(new[] { h1 }, OnnxEvaluatorOptions.Default);
            ensemble.Dispose();

            AfterStateList list = BuildList(8, out int n);
            var scalars = MoneyScalars();
            var values = new float[n];

            Assert.Throws<ObjectDisposedException>(() => ensemble.EvaluateBatch(list, 0, n, 1, scalars, values));
        }

        [Test]
        public void Ensemble_MixedOutputVersions_RejectsDistribution()
        {
            using OnnxModelHandle h1 = OnnxModelHandle.Load(V1Path, OnnxEvaluatorOptions.Default);
            using OnnxModelHandle h2 = OnnxModelHandle.Load(V2Path, OnnxEvaluatorOptions.Default);
            using var ensemble = new OnnxEnsembleEvaluator(new[] { h1, h2 }, OnnxEvaluatorOptions.Default);

            AfterStateList list = BuildList(8, out int n);
            var scalars = MoneyScalars();
            var dist = new OutcomeDistribution[n];

            Assert.Throws<NotSupportedException>(
                () => ensemble.EvaluateDistributionBatch(list, 0, n, 1, scalars, dist));
        }
    }
}
