using System;
using System.Collections.Generic;
using System.IO;
using Backgammon.Core;
using Microsoft.ML.OnnxRuntime;

namespace Backgammon.Inference
{
    /// <summary>
    /// F8-13: Faz 7 küp ağının (<c>ml/cube_net.py</c>) ONNX tanıtıcısı.
    /// </summary>
    /// <remarks>
    /// <para>
    /// <b>Neden ayrı tanıtıcı?</b> <see cref="OnnxModelHandle"/> politika/değer ağının
    /// sözleşmesini doğrular: <c>model_version</c> metadata'sı, <c>policy_logit</c> ve
    /// <c>probs</c> çıktıları. Küp ağı bunların <b>hiçbirine</b> sahip değildir; tek çıktısı
    /// <c>cube_equity</c> (<c>[B, 2]</c>) ve metadata'sı <c>cube_net_version</c> ile
    /// <c>target_order</c>'dır. Aynı sınıfa sıkıştırmak iki farklı sözleşmeyi tek doğrulamaya
    /// bağlardı.
    /// </para>
    /// <para>
    /// <b>Birim:</b> çıktı <b>normalize</b> cubeful equity'dir (küp değeri 1,0). Ölçüldü:
    /// 400 etiketli vakanın <b>tamamında</b> <c>doublePass</c> tam olarak <b>1,0</b>'dur ve
    /// bu her maç bağlamında geçerlidir (para n=100, 5-away n=200, 9-away n=100; min = max =
    /// 1,0). Bu yüzden <see cref="NormalizedCube"/> sabittir ve gerçek puan için sonuç
    /// <c>cubeValue</c> ile çarpılır.
    /// </para>
    /// <para>
    /// <b>İş parçacığı güvenliği:</b> tanıtıcı paylaşılabilir; her iş parçacığı kendi
    /// <see cref="OnnxCubeEvaluator"/> örneğini kurmalıdır (tamponlar orada yaşar).
    /// </para>
    /// </remarks>
    public sealed class CubeNetHandle : IDisposable
    {
        /// <summary>ONNX girdi adı (<c>ml/cube_net.py</c> <c>export_cube_net</c>).</summary>
        public const string InputName = "features";

        /// <summary>ONNX çıktı adı.</summary>
        public const string OutputName = "cube_equity";

        /// <summary>Ağın ürettiği hedef sayısı: <c>noDouble</c>, <c>doubleTake</c>.</summary>
        public const int TargetCount = 2;

        /// <summary>Çıktı sütun sırası (metadata <c>target_order</c>).</summary>
        public const string TargetOrder = "noDouble,doubleTake";

        /// <summary>Bu köprünün desteklediği en büyük <c>cube_net_version</c>.</summary>
        public const uint SupportedCubeNetVersion = 1;

        /// <summary>
        /// Normalize küp birimi. <c>doublePass</c> karar anında bu değerden yeniden kurulur
        /// (ağ onu tahmin etmez; etiketin <c>doublePass</c> sütunu zaten tam olarak budur).
        /// </summary>
        public const double NormalizedCube = 1.0;

        private readonly InferenceSession _session;
        private readonly uint _cubeNetVersion;
        private readonly string _arch;
        private readonly string _modelPath;
        private readonly bool _usesCuda;
        private bool _disposed;

        private CubeNetHandle(InferenceSession session, uint cubeNetVersion, string arch, string modelPath,
                              bool usesCuda)
        {
            _session = session;
            _cubeNetVersion = cubeNetVersion;
            _arch = arch;
            _modelPath = modelPath;
            _usesCuda = usesCuda;
        }

        /// <summary>ONNX metadata <c>cube_net_version</c>.</summary>
        public uint CubeNetVersion
        {
            get { return _cubeNetVersion; }
        }

        /// <summary>ONNX metadata <c>arch</c> (örn. <c>cube-sym-221-256-256-128</c>).</summary>
        public string Arch
        {
            get { return _arch; }
        }

        /// <summary>Yüklenen dosyanın yolu.</summary>
        public string ModelPath
        {
            get { return _modelPath; }
        }

        /// <summary>CUDA yürütme sağlayıcısı kullanılıyor mu?</summary>
        public bool UsesCuda
        {
            get { return _usesCuda; }
        }

        /// <summary>Paylaşılan ONNX oturumu (yalnızca <see cref="OnnxCubeEvaluator"/> içindir).</summary>
        internal InferenceSession Session
        {
            get { return _session; }
        }

        /// <summary>Küp ağını yükler, metadata'yı ve girdi-çıktı sözleşmesini doğrular.</summary>
        /// <exception cref="ArgumentException">Yol boş veya seçenekler geçersiz.</exception>
        /// <exception cref="FileNotFoundException">Dosya yok.</exception>
        /// <exception cref="InvalidDataException">Metadata eksik/uyumsuz veya sözleşme bozuk.</exception>
        /// <exception cref="NotSupportedException"><c>cube_net_version</c> bu köprüden yeni.</exception>
        public static CubeNetHandle Load(string modelPath, OnnxEvaluatorOptions options)
        {
            if (string.IsNullOrEmpty(modelPath))
            {
                throw new ArgumentException("modelPath bos olamaz.", nameof(modelPath));
            }

            if (!File.Exists(modelPath))
            {
                throw new FileNotFoundException("ONNX kup modeli bulunamadi: " + modelPath, modelPath);
            }

            OnnxEvaluatorOptions opts = options ?? OnnxEvaluatorOptions.Default;
            opts.Validate();

            var sessionOptions = new SessionOptions();
            sessionOptions.IntraOpNumThreads = opts.IntraOpThreads;
            sessionOptions.InterOpNumThreads = opts.InterOpThreads;
            sessionOptions.EnableCpuMemArena = true;
            sessionOptions.EnableMemoryPattern = true;

            if (opts.UseCuda)
            {
                using (var cuda = new OrtCUDAProviderOptions())
                {
                    cuda.UpdateOptions(new Dictionary<string, string>
                    {
                        { "use_tf32", opts.DisableTf32 ? "0" : "1" },
                    });
                    sessionOptions.AppendExecutionProvider_CUDA(cuda);
                }
            }

            InferenceSession session = null;
            try
            {
                session = new InferenceSession(modelPath, sessionOptions);
                Dictionary<string, string> meta = session.ModelMetadata.CustomMetadataMap;

                uint featureVersion = ParseUInt(meta, "feature_version");
                uint vectorSize = ParseUInt(meta, "vector_size");
                uint cubeNetVersion = ParseUInt(meta, "cube_net_version");

                if (featureVersion != (uint)BackgammonVectorizer.FeatureVersion)
                {
                    throw new InvalidDataException(
                        "feature_version uyumsuz: model=" + featureVersion +
                        ", vektorlestirici=" + BackgammonVectorizer.FeatureVersion);
                }

                if (vectorSize != (uint)BackgammonVectorizer.InputVectorSize)
                {
                    throw new InvalidDataException(
                        "vector_size uyumsuz: model=" + vectorSize +
                        ", vektorlestirici=" + BackgammonVectorizer.InputVectorSize);
                }

                if (cubeNetVersion == 0)
                {
                    throw new InvalidDataException("cube_net_version 0 olamaz (en az 1).");
                }

                if (cubeNetVersion > SupportedCubeNetVersion)
                {
                    throw new NotSupportedException(
                        "cube_net_version " + cubeNetVersion + " desteklenmiyor; bu kopru en fazla " +
                        SupportedCubeNetVersion + " destekler (F8-13).");
                }

                string targetOrder;
                if (!meta.TryGetValue("target_order", out targetOrder) || string.IsNullOrEmpty(targetOrder))
                {
                    throw new InvalidDataException("ONNX metadata 'target_order' eksik.");
                }

                if (!string.Equals(targetOrder, TargetOrder, StringComparison.Ordinal))
                {
                    throw new InvalidDataException(
                        "target_order uyumsuz: model='" + targetOrder + "', beklenen='" + TargetOrder + "'.");
                }

                string arch;
                meta.TryGetValue("arch", out arch);

                ValidateIoContract(session);

                return new CubeNetHandle(session, cubeNetVersion, arch, modelPath, opts.UseCuda);
            }
            catch
            {
                session?.Dispose();
                throw;
            }
            finally
            {
                sessionOptions.Dispose();
            }
        }

        private static uint ParseUInt(Dictionary<string, string> meta, string key)
        {
            string raw;
            if (!meta.TryGetValue(key, out raw) || string.IsNullOrEmpty(raw))
            {
                throw new InvalidDataException("ONNX metadata '" + key + "' eksik.");
            }

            uint value;
            if (!uint.TryParse(raw, System.Globalization.NumberStyles.Integer,
                               System.Globalization.CultureInfo.InvariantCulture, out value))
            {
                throw new InvalidDataException("ONNX metadata '" + key + "' tamsayi degil: '" + raw + "'.");
            }

            return value;
        }

        private static void ValidateIoContract(InferenceSession session)
        {
            var inputs = session.InputMetadata;
            if (inputs.Count != 1 || !inputs.ContainsKey(InputName))
            {
                throw new InvalidDataException(
                    "Kup modeli tek girdi bekler ('" + InputName + "'); bulunan: " + inputs.Count);
            }

            var inputShape = inputs[InputName].Dimensions;
            if (inputShape.Length != 2 || inputShape[1] != BackgammonVectorizer.InputVectorSize)
            {
                throw new InvalidDataException(
                    "Kup girdisi [B," + BackgammonVectorizer.InputVectorSize + "] olmali; bulunan: " +
                    ShapeText(inputShape));
            }

            var outputs = session.OutputMetadata;
            if (outputs.Count != 1 || !outputs.ContainsKey(OutputName))
            {
                throw new InvalidDataException(
                    "Kup modeli tek cikti bekler ('" + OutputName + "'); bulunan: " + outputs.Count);
            }

            var outputShape = outputs[OutputName].Dimensions;
            if (outputShape.Length != 2 || outputShape[1] != TargetCount)
            {
                throw new InvalidDataException(
                    "Kup ciktisi [B," + TargetCount + "] olmali; bulunan: " + ShapeText(outputShape));
            }
        }

        private static string ShapeText(int[] shape)
        {
            if (shape == null || shape.Length == 0)
            {
                return "[]";
            }

            var parts = new string[shape.Length];
            for (int i = 0; i < shape.Length; i++)
            {
                parts[i] = shape[i] < 0 ? "?" : shape[i].ToString(System.Globalization.CultureInfo.InvariantCulture);
            }

            return "[" + string.Join(",", parts) + "]";
        }

        /// <inheritdoc />
        public void Dispose()
        {
            if (_disposed)
            {
                return;
            }

            _disposed = true;
            _session.Dispose();
        }
    }
}
