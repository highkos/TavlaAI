using System;
using Backgammon.Core;
using Microsoft.ML.OnnxRuntime;

namespace Backgammon.Inference
{
    /// <summary>
    /// F8-13: Faz 7 küp ağını (<c>ml/cube_net.py</c>) <see cref="ICubeDecisionEvaluator"/>
    /// olarak sunan C# köprüsü.
    /// </summary>
    /// <remarks>
    /// <para>
    /// <b>Karar kuralı Python ile birebir aynıdır</b> (<c>cube_net.decide</c>):
    /// <c>doublePass = NormalizedCube</c>, <c>doubleValue = min(doublePass, doubleTake)</c>,
    /// <c>shouldDouble = doubleValue &gt; noDouble + eps</c>,
    /// <c>shouldTake = doubleTake &lt; NormalizedCube - eps</c>,
    /// <c>tooGood = noDouble &gt; doubleValue + eps</c>. <c>min</c> kullanılır çünkü rakip bize
    /// en kötü cevabı seçer (kabul → <c>doubleTake</c>, ret → <c>doublePass</c>).
    /// </para>
    /// <para>
    /// <b>Kapılar</b> <see cref="EquityCubeAdvisor"/> ile aynıdır: yalnızca
    /// <see cref="GamePhase.PreRoll"/> + <see cref="BackgammonEngine.CanOffer"/> fazında karar
    /// verilir; Crawford oyununda ve ölü küpte ağ <b>hiç çalıştırılmaz</b> (teklif yok, kabul var).
    /// </para>
    /// <para>
    /// <b>Sıfır tahsis:</b> girdi/çıktı tamponları ve <see cref="OrtIoBinding"/> yapıcıda bir kez
    /// ayrılır; <see cref="Decide"/> çağrı başına managed tahsis yapmaz. Örnek <b>iş parçacığına
    /// özgüdür</b>; <see cref="CubeNetHandle"/> paylaşılabilir.
    /// </para>
    /// </remarks>
    public sealed class OnnxCubeEvaluator : ICubeDecisionEvaluator, IDisposable
    {
        private const int VectorSize = BackgammonVectorizer.InputVectorSize;

        private readonly CubeNetHandle _model;
        private readonly RunOptions _runOptions;
        private readonly float[] _input;
        private readonly float[] _output;
        private readonly OrtValue _inputValue;
        private readonly OrtValue _outputValue;
        private readonly OrtIoBinding _binding;
        private readonly double _epsilon;
        private bool _disposed;

        /// <summary>Varsayılan karar eşiği (<c>cube_net.DECISION_EPS</c>).</summary>
        public const double DefaultEpsilon = 1e-9;

        /// <summary>Yeni bir değerlendirici oluşturur ve tamponları ayırır.</summary>
        /// <exception cref="ArgumentNullException"><paramref name="model"/> null.</exception>
        public OnnxCubeEvaluator(CubeNetHandle model)
            : this(model, DefaultEpsilon)
        {
        }

        /// <summary>Karar eşiğini vererek yeni bir değerlendirici oluşturur.</summary>
        /// <exception cref="ArgumentNullException"><paramref name="model"/> null.</exception>
        /// <exception cref="ArgumentOutOfRangeException"><paramref name="epsilon"/> negatif.</exception>
        public OnnxCubeEvaluator(CubeNetHandle model, double epsilon)
        {
            if (model == null)
            {
                throw new ArgumentNullException(nameof(model));
            }

            if (double.IsNaN(epsilon) || double.IsInfinity(epsilon) || epsilon < 0.0)
            {
                throw new ArgumentOutOfRangeException(nameof(epsilon));
            }

            _model = model;
            _epsilon = epsilon;
            _runOptions = new RunOptions();

            _input = new float[VectorSize];
            _output = new float[CubeNetHandle.TargetCount];

            long[] inputShape = { 1, VectorSize };
            long[] outputShape = { 1, CubeNetHandle.TargetCount };

            _inputValue = OrtValue.CreateTensorValueFromMemory(
                OrtMemoryInfo.DefaultInstance, new Memory<float>(_input), inputShape);
            _outputValue = OrtValue.CreateTensorValueFromMemory(
                OrtMemoryInfo.DefaultInstance, new Memory<float>(_output), outputShape);

            _binding = model.Session.CreateIoBinding();
            _binding.BindInput(CubeNetHandle.InputName, _inputValue);
            _binding.BindOutput(CubeNetHandle.OutputName, _outputValue);
        }

        /// <summary>Kullanılan küp ağı tanıtıcısı.</summary>
        public CubeNetHandle Model
        {
            get { return _model; }
        }

        /// <summary>Karar eşiği.</summary>
        public double Epsilon
        {
            get { return _epsilon; }
        }

        /// <inheritdoc />
        public bool ShouldDouble(BackgammonState state)
        {
            return Decide(state, state == null ? 1 : state.turn).ShouldDouble;
        }

        /// <inheritdoc />
        public bool ShouldTake(BackgammonState state)
        {
            return Decide(state, state == null ? 1 : state.turn).ShouldTake;
        }

        /// <inheritdoc />
        public CubeDecision Decide(BackgammonState state, int perspective)
        {
            if (state == null)
            {
                throw new ArgumentNullException(nameof(state));
            }

            if (perspective != 1 && perspective != -1)
            {
                throw new ArgumentOutOfRangeException(nameof(perspective));
            }

            MatchState match = MatchState.From(state);
            bool dead = match.IsDeadCube;

            if (state.phase != GamePhase.PreRoll || !BackgammonEngine.CanOffer(state))
            {
                return new CubeDecision(false, true, 0.0, 0.0, 0.0, false, dead);
            }

            if (match.IsCrawfordGame || dead)
            {
                return new CubeDecision(false, true, 0.0, 0.0, 0.0, false, dead);
            }

            double noDouble;
            double doubleTake;
            Evaluate(state, perspective, out noDouble, out doubleTake);

            double doublePass = CubeNetHandle.NormalizedCube;
            double doubleValue = Math.Min(doublePass, doubleTake);

            bool tooGood = noDouble > doubleValue + _epsilon;
            bool shouldDouble = doubleValue > noDouble + _epsilon;
            bool shouldTake = doubleTake < doublePass - _epsilon;

            return new CubeDecision(shouldDouble, shouldTake, noDouble, doubleTake, doublePass, tooGood, dead);
        }

        /// <summary>
        /// Ağın ham çıktısını döndürür (normalize cubeful equity, <c>noDouble</c> ve
        /// <c>doubleTake</c>). Kapılar <b>uygulanmaz</b>; çağıran doğrulamalıdır.
        /// </summary>
        /// <exception cref="ArgumentNullException"><paramref name="state"/> null.</exception>
        /// <exception cref="ArgumentOutOfRangeException"><paramref name="perspective"/> ±1 değil.</exception>
        /// <exception cref="InvalidOperationException">Ağ sonlu olmayan değer üretti.</exception>
        public void Evaluate(BackgammonState state, int perspective, out double noDouble, out double doubleTake)
        {
            if (state == null)
            {
                throw new ArgumentNullException(nameof(state));
            }

            if (perspective != 1 && perspective != -1)
            {
                throw new ArgumentOutOfRangeException(nameof(perspective));
            }

            BackgammonVectorizer.Vectorize(state, perspective, _input);
            Run();
            noDouble = _output[0];
            doubleTake = _output[1];
        }

        /// <summary>
        /// Önceden doldurulmuş 221'lik vektörle ağ koşar (vektörleştirici paritesi testleri için).
        /// </summary>
        /// <exception cref="ArgumentException"><paramref name="features"/> 221 eleman değil.</exception>
        public void EvaluateVector(ReadOnlySpan<float> features, out double noDouble, out double doubleTake)
        {
            if (features.Length != VectorSize)
            {
                throw new ArgumentException(
                    "features " + VectorSize + " eleman olmali; " + features.Length + " verildi.",
                    nameof(features));
            }

            features.CopyTo(_input);
            Run();
            noDouble = _output[0];
            doubleTake = _output[1];
        }

        private void Run()
        {
            // CUDA EP'de BindInput, CPU->cihaz kopyasini BIND ANINDA yapar; SynchronizeBoundInputs
            // bunu tekrar etmez. Bu yuzden girdi tamponu doldurulduktan SONRA yeniden baglanmalidir
            // (F4-35). CPU EP'de kopya olmadigi icin yeniden baglama gereksizdir.
            if (_model.UsesCuda)
            {
                _binding.ClearBoundInputs();
                _binding.BindInput(CubeNetHandle.InputName, _inputValue);
            }

            _binding.SynchronizeBoundInputs();
            _model.Session.RunWithBinding(_runOptions, _binding);
            _binding.SynchronizeBoundOutputs();

            if (!float.IsFinite(_output[0]) || !float.IsFinite(_output[1]))
            {
                throw new InvalidOperationException(
                    "Kup agi sonlu olmayan deger uretti: noDouble=" + _output[0] + ", doubleTake=" + _output[1]);
            }
        }

        /// <inheritdoc />
        public void Dispose()
        {
            if (_disposed)
            {
                return;
            }

            _disposed = true;
            _binding.Dispose();
            _inputValue.Dispose();
            _outputValue.Dispose();
            _runOptions.Dispose();
        }
    }
}
