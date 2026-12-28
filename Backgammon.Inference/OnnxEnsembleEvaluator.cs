using System;
using System.Collections.Generic;
using Backgammon.Core;

namespace Backgammon.Inference
{
    /// <summary>
    /// F8-50.41: N adet <see cref="OnnxPolicyValueEvaluator"/>'u tek degerlendirici gibi sunan
    /// topluluk (ensemble) sarmalayicisi.
    /// </summary>
    /// <remarks>
    /// <para>
    /// <b>Politika ortalamasi logit uzayinda yapilir</b> (Python <c>er_paths.choose_ensemble</c>
    /// ile ayni): uye logit'leri toplanip <c>N</c>'e bolunur, sonra softmax uygulanir. Softmax
    /// monoton oldugu icin bu, ortalama olasiligin argmax'i ile ayni sirayi verir; ancak olasilik
    /// degerleri birebir ayni degildir, bu yuzden logit uzayi tercih edilir.
    /// </para>
    /// <para>
    /// <b>Deger</b> uye degerlerinin aritmetik ortalamasidir. <b>Sonuc dagilimi</b> uye
    /// dagilimlarinin dislayici olasiliklarinin ortalamasidir.
    /// </para>
    /// <para>
    /// <b>Is parcacigina ozgudur</b> (uyeler gibi). <see cref="OnnxModelHandle"/>'lar paylasilabilir.
    /// <see cref="Version"/> uye surumlerinden turetilir; <c>SetModel</c> desteklenmez.
    /// </para>
    /// </remarks>
    public sealed class OnnxEnsembleEvaluator : IPolicyValueEvaluator, ICombinedBatchEvaluator,
                                                IOutcomeDistributionEvaluator, IDisposable
    {
        private readonly OnnxPolicyValueEvaluator[] _members;
        private readonly bool _withProbs;
        private readonly int _version;

        private float[] _scratchValues;
        private float[] _scratchLogits;
        private float[] _accumLogits;
        private float[] _accumProbs;
        private OutcomeDistribution[] _scratchDistributions;
        private bool _disposed;

        /// <summary>
        /// Uye modellerden topluluk degerlendiricisi kurar. En az bir model gerekir.
        /// </summary>
        public OnnxEnsembleEvaluator(IReadOnlyList<OnnxModelHandle> models, OnnxEvaluatorOptions options = null)
        {
            if (models == null)
            {
                throw new ArgumentNullException(nameof(models));
            }

            if (models.Count == 0)
            {
                throw new ArgumentException("Topluluk en az bir model icermelidir.", nameof(models));
            }

            OnnxEvaluatorOptions opts = options ?? OnnxEvaluatorOptions.Default;
            opts.Validate();

            _members = new OnnxPolicyValueEvaluator[models.Count];
            bool withProbs = true;
            int version = 17;
            try
            {
                for (int i = 0; i < models.Count; i++)
                {
                    OnnxModelHandle handle = models[i];
                    if (handle == null)
                    {
                        throw new ArgumentException("Topluluk uyesi " + i + " null.", nameof(models));
                    }

                    _members[i] = new OnnxPolicyValueEvaluator(handle, opts);
                    withProbs &= handle.OutputVersion >= 2;
                    version = unchecked(version * 31 + (int)handle.ModelVersion);
                }
            }
            catch
            {
                for (int i = 0; i < _members.Length; i++)
                {
                    _members[i]?.Dispose();
                }

                throw;
            }

            _withProbs = withProbs;
            _version = version;
        }

        /// <summary>Uye sayisi.</summary>
        public int Count
        {
            get { return _members.Length; }
        }

        /// <summary>Uye degerlendiriciler (salt okunur).</summary>
        public IReadOnlyList<OnnxPolicyValueEvaluator> Members
        {
            get { return _members; }
        }

        /// <inheritdoc/>
        public int Version
        {
            get { return _version; }
        }

        /// <inheritdoc/>
        public void EvaluateBatch(AfterStateList list, int offset, int count, int perspective,
                                  in VectorizerScalars scalars, Span<float> results)
        {
            Validate(list, offset, count, results.Length, "results");
            if (count == 0)
            {
                return;
            }

            EnsureValueCapacity(count);
            for (int i = 0; i < count; i++)
            {
                results[i] = 0f;
            }

            for (int m = 0; m < _members.Length; m++)
            {
                _members[m].EvaluateBatch(list, offset, count, perspective, scalars, _scratchValues);
                for (int i = 0; i < count; i++)
                {
                    results[i] += _scratchValues[i];
                }
            }

            float inv = 1f / _members.Length;
            for (int i = 0; i < count; i++)
            {
                results[i] *= inv;
            }
        }

        /// <inheritdoc/>
        public void ScoreBatch(AfterStateList list, int offset, int count, int perspective,
                               in VectorizerScalars scalars, Span<float> priorities)
        {
            Validate(list, offset, count, priorities.Length, "priorities");
            if (count == 0)
            {
                return;
            }

            EnsureLogitCapacity(count);
            for (int i = 0; i < count; i++)
            {
                _accumLogits[i] = 0f;
            }

            for (int m = 0; m < _members.Length; m++)
            {
                _members[m].ScoreLogitsBatch(list, offset, count, perspective, scalars, _scratchLogits);
                for (int i = 0; i < count; i++)
                {
                    _accumLogits[i] += _scratchLogits[i];
                }
            }

            float inv = 1f / _members.Length;
            for (int i = 0; i < count; i++)
            {
                _accumLogits[i] *= inv;
            }

            Softmax(_accumLogits, count, priorities);
        }

        /// <inheritdoc/>
        public void EvaluateAndScoreBatch(AfterStateList list, int offset, int count, int perspective,
                                          in VectorizerScalars scalars, Span<float> results, Span<float> priorities)
        {
            Validate(list, offset, count, results.Length, "results");
            if (priorities.Length < count)
            {
                throw new ArgumentException(
                    "priorities en az " + count + " eleman olmali: " + priorities.Length, nameof(priorities));
            }

            if (count == 0)
            {
                return;
            }

            EnsureValueCapacity(count);
            EnsureLogitCapacity(count);
            for (int i = 0; i < count; i++)
            {
                results[i] = 0f;
                _accumLogits[i] = 0f;
            }

            for (int m = 0; m < _members.Length; m++)
            {
                _members[m].EvaluateAndScoreLogitsBatch(
                    list, offset, count, perspective, scalars, _scratchValues, _scratchLogits);
                for (int i = 0; i < count; i++)
                {
                    results[i] += _scratchValues[i];
                    _accumLogits[i] += _scratchLogits[i];
                }
            }

            float inv = 1f / _members.Length;
            for (int i = 0; i < count; i++)
            {
                results[i] *= inv;
                _accumLogits[i] *= inv;
            }

            Softmax(_accumLogits, count, priorities);
        }

        /// <inheritdoc/>
        public void EvaluateDistributionBatch(AfterStateList list, int offset, int count, int perspective,
                                              in VectorizerScalars scalars, Span<OutcomeDistribution> results)
        {
            Validate(list, offset, count, results.Length, "results");
            if (!_withProbs)
            {
                throw new NotSupportedException(
                    "Sonuc dagilimi yalnizca output_version >= 2 modellerde uretilir.");
            }

            if (count == 0)
            {
                return;
            }

            EnsureDistributionCapacity(count);
            Array.Clear(_accumProbs, 0, count * OutcomeDistribution.ProbabilityCount);

            for (int m = 0; m < _members.Length; m++)
            {
                _members[m].EvaluateDistributionBatch(
                    list, offset, count, perspective, scalars, _scratchDistributions);
                for (int i = 0; i < count; i++)
                {
                    OutcomeDistribution d = _scratchDistributions[i];
                    if (!d.IsValid)
                    {
                        throw new ArgumentException(
                            "Uye " + m + " gecersiz sonuc dagilimi uretti (index " + i + ").", nameof(results));
                    }

                    int b = i * OutcomeDistribution.ProbabilityCount;
                    _accumProbs[b] += d.WinSingle;
                    _accumProbs[b + 1] += d.WinGammonOnly;
                    _accumProbs[b + 2] += d.WinBackgammonOnly;
                    _accumProbs[b + 3] += d.LoseSingle;
                    _accumProbs[b + 4] += d.LoseGammonOnly;
                    _accumProbs[b + 5] += d.LoseBackgammonOnly;
                }
            }

            float inv = 1f / _members.Length;
            for (int i = 0; i < count; i++)
            {
                int b = i * OutcomeDistribution.ProbabilityCount;
                results[i] = OutcomeDistribution.FromProbabilities(
                    _accumProbs[b] * inv, _accumProbs[b + 1] * inv, _accumProbs[b + 2] * inv,
                    _accumProbs[b + 3] * inv, _accumProbs[b + 4] * inv, _accumProbs[b + 5] * inv);
            }
        }

        /// <summary>Uye degerlendiricilerini serbest birakir.</summary>
        public void Dispose()
        {
            if (_disposed)
            {
                return;
            }

            _disposed = true;
            for (int i = 0; i < _members.Length; i++)
            {
                _members[i]?.Dispose();
            }
        }

        private void Validate(AfterStateList list, int offset, int count, int bufferLength, string paramName)
        {
            if (_disposed)
            {
                throw new ObjectDisposedException(nameof(OnnxEnsembleEvaluator));
            }

            if (list == null)
            {
                throw new ArgumentNullException(nameof(list));
            }

            if (offset != 0)
            {
                throw new ArgumentException("offset su an yalnizca 0 olabilir.", nameof(offset));
            }

            if (count < 0 || count > list.Count)
            {
                throw new ArgumentException(
                    "count 0.." + list.Count + " araliginda olmali: " + count, nameof(count));
            }

            if (bufferLength < count)
            {
                throw new ArgumentException(
                    paramName + " en az " + count + " eleman olmali: " + bufferLength, paramName);
            }
        }

        private void EnsureValueCapacity(int count)
        {
            if (_scratchValues == null || _scratchValues.Length < count)
            {
                _scratchValues = new float[count];
            }
        }

        private void EnsureLogitCapacity(int count)
        {
            if (_scratchLogits == null || _scratchLogits.Length < count)
            {
                _scratchLogits = new float[count];
            }

            if (_accumLogits == null || _accumLogits.Length < count)
            {
                _accumLogits = new float[count];
            }
        }

        private void EnsureDistributionCapacity(int count)
        {
            if (_scratchDistributions == null || _scratchDistributions.Length < count)
            {
                _scratchDistributions = new OutcomeDistribution[count];
            }

            int probs = count * OutcomeDistribution.ProbabilityCount;
            if (_accumProbs == null || _accumProbs.Length < probs)
            {
                _accumProbs = new float[probs];
            }
        }

        /// <summary>Grup softmax: <c>priorities[i] = exp(l[i]-max) / sum</c>.</summary>
        private static void Softmax(float[] logits, int count, Span<float> priorities)
        {
            if (count == 1)
            {
                priorities[0] = 1f;
                return;
            }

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
                float e = MathF.Exp(logits[i] - max);
                priorities[i] = e;
                sum += e;
            }

            float inv = 1f / sum;
            for (int i = 0; i < count; i++)
            {
                priorities[i] *= inv;
            }
        }
    }
}