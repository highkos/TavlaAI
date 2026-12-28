using System;
using System.Collections.Generic;
using System.IO;
using System.Text.Json;
using Backgammon.Core;
using Backgammon.Inference;
using NUnit.Framework;

namespace Backgammon.Inference.Tests
{
    /// <summary>
    /// F8-13: Faz 7 kup aginin C# koprusu (<see cref="CubeNetHandle"/> +
    /// <see cref="OnnxCubeEvaluator"/>).
    /// </summary>
    /// <remarks>
    /// <para>
    /// <b>Parite sozlesmesi:</b> <c>ml/artifacts/cube/cube_parity.json</c> Python tarafinda
    /// (<c>gnubg_er.vectorize</c> + <c>ml/runs/cube/model.onnx</c>) uretilir. Testler hem
    /// <b>vektorlestirici</b> paritesini hem <b>ag cikisi</b> paritesini hem de <b>karar
    /// kurali</b> paritesini dogrular. Ucunden biri bozulursa urun sessizce yanlis kup karari
    /// verirdi.
    /// </para>
    /// <para>
    /// <b>Birim:</b> ag cikisi normalize cubeful equity'dir; <c>doublePass</c> her baglamda
    /// tam olarak <see cref="CubeNetHandle.NormalizedCube"/>'dur (olculdu: para, 5-away, 9-away).
    /// </para>
    /// </remarks>
    [TestFixture]
    public sealed class CubeNetTests
    {
        private const int VectorSize = BackgammonVectorizer.InputVectorSize;

        /// <summary>Vektorlestirici paritesi icin tolerans (float32 toplama sirasi).</summary>
        private const float VectorTolerance = 1e-6f;

        /// <summary>ONNX cikti paritesi icin tolerans (Python ile ayni ag).</summary>
        private const double NetTolerance = 1e-5;

        private static string CubeModelPath
        {
            get { return Path.Combine(TestContext.CurrentContext.TestDirectory, "Models", "cube_model.onnx"); }
        }

        private static string ParityPath
        {
            get { return Path.Combine(TestContext.CurrentContext.TestDirectory, "Models", "cube_parity.json"); }
        }

        private static CubeNetHandle LoadCubeNet()
        {
            return CubeNetHandle.Load(CubeModelPath, OnnxEvaluatorOptions.Default);
        }

        // ------------------------------------------------------------------
        // Parite dosyasi
        // ------------------------------------------------------------------

        private sealed class ParityCase
        {
            public string Name { get; set; } = string.Empty;
            public int[] Board { get; set; } = Array.Empty<int>();
            public int Turn { get; set; }
            public int WhiteOff { get; set; }
            public int BlackOff { get; set; }
            public int MatchLength { get; set; }
            public int WhiteScore { get; set; }
            public int BlackScore { get; set; }
            public bool IsCrawfordGame { get; set; }
            public int CubeValue { get; set; }
            public int CubeOwner { get; set; }
            public float[] Vector { get; set; } = Array.Empty<float>();
            public double NoDouble { get; set; }
            public double DoubleTake { get; set; }
        }

        private sealed class ParityFile
        {
            public int Version { get; set; }
            public int CubeNetVersion { get; set; }
            public string[] TargetOrder { get; set; } = Array.Empty<string>();
            public double NormalizedCube { get; set; }
            public int Count { get; set; }
            public List<ParityCase> Cases { get; set; } = new List<ParityCase>();
        }

        private static ParityFile? _parity;

        private static ParityFile Parity
        {
            get
            {
                if (_parity == null)
                {
                    Assert.That(File.Exists(ParityPath), Is.True, "parite dosyasi yok: " + ParityPath);
                    _parity = JsonSerializer.Deserialize<ParityFile>(
                        File.ReadAllText(ParityPath),
                        new JsonSerializerOptions { PropertyNameCaseInsensitive = true });
                    Assert.That(_parity, Is.Not.Null, "parite dosyasi okunamadi: " + ParityPath);
                }

                return _parity!;
            }
        }

        /// <summary>Parite vakasindan <see cref="BackgammonState"/> kurar (PreRoll).</summary>
        private static BackgammonState StateOf(ParityCase c)
        {
            var s = new BackgammonState();
            Array.Clear(s.board, 0, BackgammonState.BoardSize);
            for (int i = 0; i < BackgammonState.BoardSize; i++)
            {
                s.board[i] = (sbyte)c.Board[i];
            }

            s.whiteBorneOff = (byte)c.WhiteOff;
            s.blackBorneOff = (byte)c.BlackOff;
            s.turn = (sbyte)c.Turn;
            s.cubeValue = c.CubeValue;
            s.cubeOwner = (sbyte)c.CubeOwner;
            s.matchLength = c.MatchLength;
            s.whiteScore = c.WhiteScore;
            s.blackScore = c.BlackScore;
            s.isCrawfordGame = c.IsCrawfordGame;
            s.phase = GamePhase.PreRoll;
            s.hash = BackgammonEngine.ComputeZobristHash(s);
            return s;
        }

        // ------------------------------------------------------------------
        // Yukleme ve metadata
        // ------------------------------------------------------------------

        [Test]
        public void Load_ValidCubeModel_ExposesMetadata()
        {
            using (CubeNetHandle model = LoadCubeNet())
            {
                Assert.That(model.CubeNetVersion, Is.EqualTo(CubeNetHandle.SupportedCubeNetVersion));
                Assert.That(model.Arch, Is.Not.Null.And.Not.Empty);
                Assert.That(model.Arch, Does.Contain("cube"));
                Assert.That(model.ModelPath, Is.EqualTo(CubeModelPath));
                Assert.That(model.UsesCuda, Is.False);
            }
        }

        [Test]
        public void Load_EmptyPath_Throws()
        {
            Assert.Throws<ArgumentException>(
                () => CubeNetHandle.Load(string.Empty, OnnxEvaluatorOptions.Default));
        }

        [Test]
        public void Load_MissingFile_Throws()
        {
            string missing = Path.Combine(TestContext.CurrentContext.TestDirectory, "Models", "yok_boyle.onnx");
            Assert.Throws<FileNotFoundException>(
                () => CubeNetHandle.Load(missing, OnnxEvaluatorOptions.Default));
        }

        /// <summary>
        /// Politika/deger modeli kup modeli olarak yuklenemez: <c>cube_net_version</c> ve
        /// <c>target_order</c> metadata'si yoktur. Bu, iki sozlesmenin karismasini engeller.
        /// </summary>
        [Test]
        public void Load_PolicyValueModel_Throws()
        {
            Assert.Throws<InvalidDataException>(
                () => CubeNetHandle.Load(InferenceTestSupport.ModelPath, OnnxEvaluatorOptions.Default));
        }

        // ------------------------------------------------------------------
        // Vektorlestirici paritesi
        // ------------------------------------------------------------------

        [Test]
        public void Vectorizer_MatchesPythonFixture()
        {
            var buffer = new float[VectorSize];
            int checkedCases = 0;

            foreach (ParityCase c in Parity.Cases)
            {
                BackgammonState s = StateOf(c);
                BackgammonVectorizer.Vectorize(s, c.Turn, buffer);

                for (int i = 0; i < VectorSize; i++)
                {
                    Assert.That(buffer[i], Is.EqualTo(c.Vector[i]).Within(VectorTolerance),
                                "vaka '" + c.Name + "' eleman " + i);
                }

                checkedCases++;
            }

            Assert.That(checkedCases, Is.EqualTo(Parity.Count));
            Assert.That(checkedCases, Is.GreaterThanOrEqualTo(20));
        }

        // ------------------------------------------------------------------
        // Ag cikisi paritesi
        // ------------------------------------------------------------------

        [Test]
        public void Net_MatchesPythonFixture()
        {
            using (CubeNetHandle model = LoadCubeNet())
            using (var evaluator = new OnnxCubeEvaluator(model))
            {
                foreach (ParityCase c in Parity.Cases)
                {
                    double noDouble;
                    double doubleTake;
                    evaluator.EvaluateVector(c.Vector, out noDouble, out doubleTake);

                    Assert.That(noDouble, Is.EqualTo(c.NoDouble).Within(NetTolerance),
                                "noDouble, vaka '" + c.Name + "'");
                    Assert.That(doubleTake, Is.EqualTo(c.DoubleTake).Within(NetTolerance),
                                "doubleTake, vaka '" + c.Name + "'");
                }
            }
        }

        /// <summary>
        /// <see cref="OnnxCubeEvaluator.Evaluate"/> (state -> vektor -> ag) ile
        /// <see cref="OnnxCubeEvaluator.EvaluateVector"/> (hazir vektor -> ag) ayni sonucu vermeli.
        /// </summary>
        [Test]
        public void Evaluate_StatePath_AgreesWithVectorPath()
        {
            using (CubeNetHandle model = LoadCubeNet())
            using (var evaluator = new OnnxCubeEvaluator(model))
            {
                foreach (ParityCase c in Parity.Cases)
                {
                    BackgammonState s = StateOf(c);

                    double stateNoDouble;
                    double stateDoubleTake;
                    evaluator.Evaluate(s, c.Turn, out stateNoDouble, out stateDoubleTake);

                    Assert.That(stateNoDouble, Is.EqualTo(c.NoDouble).Within(NetTolerance),
                                "noDouble, vaka '" + c.Name + "'");
                    Assert.That(stateDoubleTake, Is.EqualTo(c.DoubleTake).Within(NetTolerance),
                                "doubleTake, vaka '" + c.Name + "'");
                }
            }
        }

        // ------------------------------------------------------------------
        // Karar kurali paritesi (cube_net.decide)
        // ------------------------------------------------------------------

        /// <summary>Python <c>cube_net.decide</c> kuralinin C# karsiligi (referans).</summary>
        private static void ReferenceDecide(double noDouble, double doubleTake, double epsilon,
                                            out bool shouldDouble, out bool shouldTake, out bool tooGood)
        {
            double doublePass = CubeNetHandle.NormalizedCube;
            double doubleValue = Math.Min(doublePass, doubleTake);
            shouldDouble = doubleValue > noDouble + epsilon;
            shouldTake = doubleTake < doublePass - epsilon;
            tooGood = noDouble > doubleValue + epsilon;
        }

        [Test]
        public void Decide_MatchesPythonRule()
        {
            using (CubeNetHandle model = LoadCubeNet())
            using (var evaluator = new OnnxCubeEvaluator(model))
            {
                int doubles = 0;
                int takes = 0;

                foreach (ParityCase c in Parity.Cases)
                {
                    BackgammonState s = StateOf(c);
                    CubeDecision d = evaluator.Decide(s, c.Turn);

                    bool shouldDouble;
                    bool shouldTake;
                    bool tooGood;
                    ReferenceDecide(c.NoDouble, c.DoubleTake, OnnxCubeEvaluator.DefaultEpsilon,
                                    out shouldDouble, out shouldTake, out tooGood);

                    Assert.That(d.ShouldDouble, Is.EqualTo(shouldDouble), "shouldDouble, vaka '" + c.Name + "'");
                    Assert.That(d.ShouldTake, Is.EqualTo(shouldTake), "shouldTake, vaka '" + c.Name + "'");
                    Assert.That(d.IsTooGood, Is.EqualTo(tooGood), "tooGood, vaka '" + c.Name + "'");
                    Assert.That(d.EquityNoDouble, Is.EqualTo(c.NoDouble).Within(NetTolerance));
                    Assert.That(d.EquityDoubleTake, Is.EqualTo(c.DoubleTake).Within(NetTolerance));
                    Assert.That(d.EquityDoublePass, Is.EqualTo(CubeNetHandle.NormalizedCube));
                    Assert.That(d.IsDeadCube, Is.False);

                    if (d.ShouldDouble)
                    {
                        doubles++;
                    }

                    if (d.ShouldTake)
                    {
                        takes++;
                    }
                }

                // Panelin her iki dali da kapsadigini dogrula (yoksa test bos gecer).
                Assert.That(doubles, Is.GreaterThan(0), "panelde hic 'ciftle' karari yok");
                Assert.That(takes, Is.GreaterThan(0), "panelde hic 'kabul' karari yok");
            }
        }

        [Test]
        public void ShouldDouble_And_ShouldTake_AgreeWithDecide()
        {
            using (CubeNetHandle model = LoadCubeNet())
            using (var evaluator = new OnnxCubeEvaluator(model))
            {
                foreach (ParityCase c in Parity.Cases)
                {
                    BackgammonState s = StateOf(c);
                    CubeDecision d = evaluator.Decide(s, c.Turn);

                    Assert.That(evaluator.ShouldDouble(s), Is.EqualTo(d.ShouldDouble), c.Name);
                    Assert.That(evaluator.ShouldTake(s), Is.EqualTo(d.ShouldTake), c.Name);
                }
            }
        }

        // ------------------------------------------------------------------
        // Kapilar
        // ------------------------------------------------------------------

        [Test]
        public void Decide_CrawfordGame_NeverDoubles()
        {
            using (CubeNetHandle model = LoadCubeNet())
            using (var evaluator = new OnnxCubeEvaluator(model))
            {
                ParityCase c = Parity.Cases[0];
                BackgammonState s = StateOf(c);
                s.matchLength = 5;
                s.whiteScore = 4;
                s.blackScore = 0;
                s.isCrawfordGame = true;

                CubeDecision d = evaluator.Decide(s, c.Turn);
                Assert.That(d.ShouldDouble, Is.False);
                Assert.That(d.ShouldTake, Is.True);
                Assert.That(d.EquityNoDouble, Is.EqualTo(0.0));
            }
        }

        [Test]
        public void Decide_DeadCube_NeverDoubles()
        {
            using (CubeNetHandle model = LoadCubeNet())
            using (var evaluator = new OnnxCubeEvaluator(model))
            {
                ParityCase c = Parity.Cases[0];
                BackgammonState s = StateOf(c);
                s.matchLength = 2;
                s.whiteScore = 1;
                s.blackScore = 0;
                s.cubeValue = 2;

                CubeDecision d = evaluator.Decide(s, c.Turn);
                Assert.That(d.ShouldDouble, Is.False);
                Assert.That(d.IsDeadCube, Is.True);
            }
        }

        [Test]
        public void Decide_NotPreRoll_NeverDoubles()
        {
            using (CubeNetHandle model = LoadCubeNet())
            using (var evaluator = new OnnxCubeEvaluator(model))
            {
                ParityCase c = Parity.Cases[0];
                BackgammonState s = StateOf(c);
                s.phase = GamePhase.Moving;

                CubeDecision d = evaluator.Decide(s, c.Turn);
                Assert.That(d.ShouldDouble, Is.False);
                Assert.That(d.ShouldTake, Is.True);
            }
        }

        /// <summary>Kup rakipteyse teklif edilemez (sahiplik kurali).</summary>
        [Test]
        public void Decide_OpponentOwnsCube_NeverDoubles()
        {
            using (CubeNetHandle model = LoadCubeNet())
            using (var evaluator = new OnnxCubeEvaluator(model))
            {
                ParityCase c = Parity.Cases[0];
                BackgammonState s = StateOf(c);
                s.cubeOwner = (sbyte)(-c.Turn);

                CubeDecision d = evaluator.Decide(s, c.Turn);
                Assert.That(d.ShouldDouble, Is.False);
            }
        }

        // ------------------------------------------------------------------
        // F8-50.39: acilis tahtasi regresyonu (kup bug raporu)
        // ------------------------------------------------------------------

        /// <summary>
        /// Acilis tahtasi (PreRoll, siyah sirada) icin <see cref="BackgammonState"/> kurar.
        /// <c>new BackgammonState()</c> zaten baslangic dizilimini yukler.
        /// </summary>
        private static BackgammonState OpeningState(int matchLength, int whiteScore, int blackScore)
        {
            var s = new BackgammonState();
            s.matchLength = matchLength;
            s.whiteScore = whiteScore;
            s.blackScore = blackScore;
            s.isCrawfordGame = false;
            s.cubeValue = 1;
            s.cubeOwner = 0;
            s.turn = -1;
            s.phase = GamePhase.PreRoll;
            s.hash = BackgammonEngine.ComputeZobristHash(s);
            return s;
        }

        /// <summary>
        /// F8-50.39: acilis tahtasinda kup karari gnubg ile ayni olmali.
        /// </summary>
        /// <remarks>
        /// F8-08 agi yalnizca 4 mac baglaminda egitildi ve acilis tahtasini hic gormedi;
        /// ayrica <c>f(Tx) = -f(x)</c> antisimetri zorunlulugu T-simetrik girdilerde
        /// (0-0, 3-3) ciktiyi sifira sabitliyordu. Bug raporu: 5-point 1-0'da bot
        /// (siyah, sirada) haksiz yere teklif ediyordu; gnubg "No double, take" diyor.
        /// </remarks>
        [TestCase(5, 1, 0, false)]
        [TestCase(5, 2, 0, false)]
        [TestCase(5, 2, 1, false)]
        [TestCase(5, 3, 3, true)]
        [TestCase(9, 5, 2, false)]
        [TestCase(5, 0, 0, false)]
        public void Decide_OpeningBoard_MatchesGnubg(
            int matchLength, int whiteScore, int blackScore, bool expectedDouble)
        {
            using (CubeNetHandle model = LoadCubeNet())
            using (var evaluator = new OnnxCubeEvaluator(model))
            {
                BackgammonState s = OpeningState(matchLength, whiteScore, blackScore);

                CubeDecision d = evaluator.Decide(s, s.turn);

                Assert.That(
                    d.ShouldDouble,
                    Is.EqualTo(expectedDouble),
                    string.Format(
                        "m{0} {1}-{2}: noDouble={3:F4} doubleTake={4:F4}",
                        matchLength, whiteScore, blackScore, d.EquityNoDouble, d.EquityDoubleTake));
            }
        }

        // ------------------------------------------------------------------
        // Sozlesme / savunma
        // ------------------------------------------------------------------

        [Test]
        public void Decide_NullState_Throws()
        {
            using (CubeNetHandle model = LoadCubeNet())
            using (var evaluator = new OnnxCubeEvaluator(model))
            {
                Assert.Throws<ArgumentNullException>(() => evaluator.Decide(null, 1));
            }
        }

        [Test]
        public void Decide_BadPerspective_Throws()
        {
            using (CubeNetHandle model = LoadCubeNet())
            using (var evaluator = new OnnxCubeEvaluator(model))
            {
                BackgammonState s = StateOf(Parity.Cases[0]);
                Assert.Throws<ArgumentOutOfRangeException>(() => evaluator.Decide(s, 0));
                Assert.Throws<ArgumentOutOfRangeException>(() => evaluator.Decide(s, 2));
            }
        }

        [Test]
        public void EvaluateVector_WrongLength_Throws()
        {
            using (CubeNetHandle model = LoadCubeNet())
            using (var evaluator = new OnnxCubeEvaluator(model))
            {
                double a;
                double b;
                Assert.Throws<ArgumentException>(() => evaluator.EvaluateVector(new float[VectorSize - 1], out a, out b));
            }
        }

        [Test]
        public void Constructor_NullModel_Throws()
        {
            Assert.Throws<ArgumentNullException>(() => new OnnxCubeEvaluator(null));
        }

        [Test]
        public void Constructor_NegativeEpsilon_Throws()
        {
            using (CubeNetHandle model = LoadCubeNet())
            {
                Assert.Throws<ArgumentOutOfRangeException>(() => new OnnxCubeEvaluator(model, -1.0));
            }
        }

        [Test]
        public void Dispose_IsIdempotent()
        {
            CubeNetHandle model = LoadCubeNet();
            var evaluator = new OnnxCubeEvaluator(model);
            evaluator.Dispose();
            evaluator.Dispose();
            model.Dispose();
            model.Dispose();
        }

        /// <summary>
        /// F8-13 kabul kriteri: <see cref="OnnxCubeEvaluator.Decide"/> cagri basina managed
        /// tahsis yapmaz (isinma sonrasi).
        /// </summary>
        [Test]
        public void Decide_DoesNotAllocate()
        {
            using (CubeNetHandle model = LoadCubeNet())
            using (var evaluator = new OnnxCubeEvaluator(model))
            {
                BackgammonState s = StateOf(Parity.Cases[0]);

                for (int i = 0; i < 20; i++)
                {
                    evaluator.Decide(s, s.turn);
                }

                long before = GC.GetAllocatedBytesForCurrentThread();
                for (int i = 0; i < 50; i++)
                {
                    evaluator.Decide(s, s.turn);
                }

                long after = GC.GetAllocatedBytesForCurrentThread();
                Assert.That(after - before, Is.EqualTo(0L),
                            "Decide cagri basina tahsis yapmamali; olculen: " + (after - before) + " bayt");
            }
        }
    }
}
