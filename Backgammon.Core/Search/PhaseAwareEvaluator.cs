using System;

namespace Backgammon.Core
{
    /// <summary>
    /// F8-31: faz bagimli <b>okuma</b> (read-out) kuralini arama zincirine <b>decorator</b> olarak
    /// yerlestiren degerlendirici.
    /// </summary>
    /// <remarks>
    /// <para>
    /// <b>Motivasyon (F8-30).</b> Serbest deger kafasi, yaris fazinda sistematik bir bakis yanliligi
    /// tasir: <c>V(hamle yapan)</c> ile <c>-V(rakip)</c> ayni adayi secmez. Iki bakisi
    /// <c>alfa*V(hamle yapan) - (1-alfa)*V(rakip)</c> ile karistirmak bu yanliligi <b>yeniden
    /// egitim olmadan</b> siler. Olculen etki: <c>value</c> ER 0,013434 -> 0,006806 (C32) ve
    /// 0,017209 -> 0,007720 (sampiyon); yaris fazinda 15-21 kat.
    /// </para>
    /// <para>
    /// <b>Neden yalnizca yaris?</b> Bar ve temas fazlarinda <c>alfa = 1</c> en iyidir; karisim
    /// yalnizca yarista kazandirir. <see cref="PhaseAwareOptions"/> bunu yapilandirilabilir birakir.
    /// </para>
    /// <para>
    /// <b>Maliyet.</b> Karisim gereken toplu cagrida ic degerlendirici <b>iki kez</b> kosar
    /// (<c>+perspective</c> ve <c>-perspective</c>). Karisim gerektirmeyen cagrida <b>tek</b> kosar;
    /// bu yuzden bar/temas toplu cagrilari hicbir ek maliyet odemez.
    /// </para>
    /// <para>
    /// <b>Politika tam gecislidir.</b> <see cref="ScoreBatch"/> oldugu gibi iletilir: karisim
    /// yalnizca degeri degistirir, hamle sirasini degil.
    /// </para>
    /// <para>
    /// <b>Kirpma yapilmaz.</b> <c>[-3,3]</c> kirpmasi aramanin sorumlulugundadir (F4-02). Yalnizca
    /// savunmaci <c>float.IsFinite</c> kontrolu vardir.
    /// </para>
    /// <para>
    /// <b>Allocation:</b> karsi bakis tamponu isinma sonrasi yeniden kullanilir; cagri basina managed
    /// tahsis yapilmaz.
    /// </para>
    /// </remarks>
    public sealed class PhaseAwareEvaluator : IPolicyValueEvaluator, ICombinedBatchEvaluator,
                                              IExactValueEvaluator
    {
        private readonly IPolicyValueEvaluator _inner;
        private readonly PhaseAwareOptions _options;
        private readonly int _version;
        private float[] _opposite;

        /// <summary>Yeni bir faz bagimli okuma dekoratoru olusturur.</summary>
        /// <exception cref="ArgumentNullException"><paramref name="inner"/> null.</exception>
        public PhaseAwareEvaluator(IPolicyValueEvaluator inner, PhaseAwareOptions options)
        {
            if (inner == null)
            {
                throw new ArgumentNullException(nameof(inner));
            }

            PhaseAwareOptions opts = options ?? PhaseAwareOptions.Default;
            opts.Validate();

            _inner = inner;
            _options = opts;
            _version = unchecked((((IPositionEvaluator)inner).Version * 31) + 0x5048);
        }

        /// <summary>Ic degerlendirici.</summary>
        public IPolicyValueEvaluator Inner
        {
            get { return _inner; }
        }

        /// <summary>Kullanilan ayarlar.</summary>
        public PhaseAwareOptions Options
        {
            get { return _options; }
        }

        /// <summary>Faz bagimli okuma bu yapilandirmada etkin mi?</summary>
        public bool IsPhaseReadoutActive
        {
            get { return !_options.DisablePhaseReadout && _options.AnyBlend; }
        }

        /// <summary>Ic model surumu ile dekorator imzasinin bilesimi.</summary>
        public int Version
        {
            get { return _version; }
        }

        /// <summary>
        /// Ic degerlendirici kesin deger verebiliyorsa ayni yaniti iletir (decorator kurali).
        /// </summary>
        public bool IsExactFor(ReadOnlySpan<sbyte> board)
        {
            return _inner is IExactValueEvaluator exact && exact.IsExactFor(board);
        }

        // ------------------------------------------------------------------
        // IPositionEvaluator
        // ------------------------------------------------------------------

        public void EvaluateBatch(AfterStateList list, int offset, int count, int perspective,
                                  in VectorizerScalars scalars, Span<float> results)
        {
            Validate(list, offset, count, results);
            if (count == 0)
            {
                return;
            }

            if (!IsPhaseReadoutActive || !AnyBlended(list, offset, count))
            {
                _inner.EvaluateBatch(list, offset, count, perspective, scalars, results);
                return;
            }

            _inner.EvaluateBatch(list, offset, count, perspective, scalars, results);

            EnsureCapacity(count);
            var opposite = new Span<float>(_opposite, 0, count);
            _inner.EvaluateBatch(list, offset, count, -perspective, scalars, opposite);

            int end = offset + count;
            for (int i = offset; i < end; i++)
            {
                float alpha = _options.AlphaFor(BoardPhaseClassifier.Classify(BoardOf(list, i)));
                if (alpha >= 1f)
                {
                    continue;
                }

                float blended = (alpha * results[i]) - ((1f - alpha) * opposite[i - offset]);
                if (!float.IsFinite(blended))
                {
                    throw new InvalidOperationException(
                        "Faz karisimi sonlu olmayan deger uretti (indeks " + i + "): " + blended);
                }

                results[i] = blended;
            }
        }

        // ------------------------------------------------------------------
        // IPolicyEvaluator - tam gecis
        // ------------------------------------------------------------------

        public void ScoreBatch(AfterStateList list, int offset, int count, int perspective,
                               in VectorizerScalars scalars, Span<float> priorities)
        {
            _inner.ScoreBatch(list, offset, count, perspective, scalars, priorities);
        }

        // ------------------------------------------------------------------
        // ICombinedBatchEvaluator
        // ------------------------------------------------------------------

        public void EvaluateAndScoreBatch(AfterStateList list, int offset, int count, int perspective,
                                          in VectorizerScalars scalars, Span<float> results,
                                          Span<float> priorities)
        {
            Validate(list, offset, count, results);
            if (priorities.Length < count)
            {
                throw new ArgumentException(
                    "priorities en az " + count + " eleman olmali: " + priorities.Length, nameof(priorities));
            }

            if (count == 0)
            {
                return;
            }

            if (!IsPhaseReadoutActive || !AnyBlended(list, offset, count))
            {
                if (_inner is ICombinedBatchEvaluator combined)
                {
                    combined.EvaluateAndScoreBatch(list, offset, count, perspective, scalars, results, priorities);
                }
                else
                {
                    _inner.EvaluateBatch(list, offset, count, perspective, scalars, results);
                    _inner.ScoreBatch(list, offset, count, perspective, scalars, priorities);
                }

                return;
            }

            // Oncelikler tum aday kumesi uzerinde normalize edilmeli; bu yuzden iki ayri cagri.
            EvaluateBatch(list, offset, count, perspective, scalars, results);
            _inner.ScoreBatch(list, offset, count, perspective, scalars, priorities);
        }

        // ------------------------------------------------------------------
        // Yardimcilar
        // ------------------------------------------------------------------

        private bool AnyBlended(AfterStateList list, int offset, int count)
        {
            int end = offset + count;
            for (int i = offset; i < end; i++)
            {
                if (_options.AlphaFor(BoardPhaseClassifier.Classify(BoardOf(list, i))) < 1f)
                {
                    return true;
                }
            }

            return false;
        }

        private void EnsureCapacity(int count)
        {
            if (_opposite == null || _opposite.Length < count)
            {
                _opposite = new float[count];
            }
        }

        private static ReadOnlySpan<sbyte> BoardOf(AfterStateList list, int index)
        {
            return new ReadOnlySpan<sbyte>(list.Boards, index * AfterStateList.BoardSize,
                                           AfterStateList.BoardSize);
        }

        private static void Validate(AfterStateList list, int offset, int count, Span<float> results)
        {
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
                throw new ArgumentOutOfRangeException(nameof(count));
            }

            if (results.Length < count)
            {
                throw new ArgumentException("results en az count eleman icermeli.", nameof(results));
            }

            for (int i = offset; i < offset + count; i++)
            {
                if (list.IsTerminal[i])
                {
                    throw new ArgumentException(
                        "Terminal kayit degerlendiriciye gonderilemez (indeks " + i + ").", nameof(list));
                }
            }
        }
    }
}