using System;

namespace Backgammon.Core
{
    /// <summary>F8-31: <see cref="PhaseAwareEvaluator"/> davranis ayarlari.</summary>
    /// <remarks>
    /// <para>
    /// <c>alfa = 1</c> saf <c>V(hamle yapan)</c> demektir (F8-30 oncesi davranis). <c>alfa = 0,5</c>
    /// iki bakisin simetrik ortalamasi: <c>(V(hamle yapan) - V(rakip)) / 2</c>.
    /// </para>
    /// <para>
    /// <b>F8-30 profili:</b> bar <c>1,0</c>, temas <c>~0,9-1,0</c>, yaris <c>~0,3-0,5</c>. Varsayilan
    /// yalnizca <b>yaris</b> karisimini acar (<c>0,5</c>); bu, olculen kazancin buyuk kismini
    /// (<c>value</c> ER 0,013434 -> 0,006806) saglar ve modelden bagimsiz olarak kararli cikti.
    /// </para>
    /// </remarks>
    public sealed class PhaseAwareOptions
    {
        /// <summary>Faz bagimli okumayi tamamen kapatir (A/B karsilastirmasi icin).</summary>
        public bool DisablePhaseReadout;

        /// <summary>Bar fazinda karisim agirligi. Varsayilan: <c>1,0</c> (karisim yok).</summary>
        public float BarAlpha;

        /// <summary>Temas fazinda karisim agirligi. Varsayilan: <c>1,0</c> (karisim yok).</summary>
        public float ContactAlpha;

        /// <summary>Yaris fazinda karisim agirligi. Varsayilan: <c>0,5</c> (simetrik).</summary>
        public float RaceAlpha;

        /// <summary>Varsayilan ayarlar: yalnizca yaris karisimi acik.</summary>
        public static PhaseAwareOptions Default
        {
            get
            {
                return new PhaseAwareOptions
                {
                    DisablePhaseReadout = false,
                    BarAlpha = 1f,
                    ContactAlpha = 1f,
                    RaceAlpha = 0.5f
                };
            }
        }

        /// <summary>F8-30 olculen profil (bar 1,0 / temas 0,9 / yaris 0,4).</summary>
        public static PhaseAwareOptions MeasuredProfile
        {
            get
            {
                return new PhaseAwareOptions
                {
                    DisablePhaseReadout = false,
                    BarAlpha = 1f,
                    ContactAlpha = 0.9f,
                    RaceAlpha = 0.4f
                };
            }
        }

        /// <summary>Faz icin karisim agirligi.</summary>
        public float AlphaFor(BoardPhase phase)
        {
            switch (phase)
            {
                case BoardPhase.Bar:
                    return BarAlpha;
                case BoardPhase.Race:
                    return RaceAlpha;
                default:
                    return ContactAlpha;
            }
        }

        /// <summary>Herhangi bir fazda karisim acik mi?</summary>
        public bool AnyBlend
        {
            get { return BarAlpha < 1f || ContactAlpha < 1f || RaceAlpha < 1f; }
        }

        /// <summary>Dogrular ve varsayilanlari uygular.</summary>
        public void Validate()
        {
            ValidateAlpha(BarAlpha, nameof(BarAlpha));
            ValidateAlpha(ContactAlpha, nameof(ContactAlpha));
            ValidateAlpha(RaceAlpha, nameof(RaceAlpha));
        }

        private static void ValidateAlpha(float alpha, string name)
        {
            if (!(alpha >= 0f && alpha <= 1f))
            {
                throw new ArgumentOutOfRangeException(name, alpha, "alfa [0,1] araliginda olmali.");
            }
        }
    }
}