using Backgammon.Core;

namespace Backgammon.UI
{
    /// <summary>
    /// Faz 5 Bolum 5.3: <see cref="GameOrchestrator"/> yapilandirmasi.
    /// </summary>
    /// <remarks>
    /// <b>Zorunlu:</b> <see cref="Evaluator"/> ve <see cref="Random"/>. Digerleri <c>null</c> olabilir;
    /// <c>null</c> olduklarinda ilgili dekorator zincire <b>girmez</b> (Bolum 2.1: money game'de
    /// <see cref="MatchAwareEvaluator"/> zincire girmez).
    /// </remarks>
    public sealed class GameOrchestratorOptions
    {
        /// <summary>Zorunlu: temel politika/deger degerlendiricisi.</summary>
        public IPolicyValueEvaluator Evaluator;

        /// <summary>Bearoff veritabani; <c>null</c> ise bearoff dekoratoru eklenmez.</summary>
        public BearoffDatabase Bearoff;

        /// <summary>
        /// F8-31: faz bagimli okuma ayarlari. <c>null</c> ise <see cref="PhaseAwareEvaluator"/>
        /// zincire <b>girmez</b> ve F8-30 oncesi davranis aynen korunur.
        /// </summary>
        /// <remarks>
        /// Verildiginde dekorator <b>en ice</b> (temel agin hemen ustune) girer: karisim ham kupssuz
        /// equity uzerinde yapilmalidir, mac equity'sine cevrildikten sonra degil. Bearoff dekoratoru
        /// bunun uzerine gelir ve cozulebilir kayitlari <b>tam</b> degerle degistirir.
        /// </remarks>
        public PhaseAwareOptions PhaseReadout;

        /// <summary>Mac equity tablosu; <c>null</c> ise varsayilan (gomulu) tablo kullanilir.</summary>
        public MatchEquityTable Met;

        /// <summary>Sonuc dagilimi degerlendiricisi; <c>null</c> ise sezgisel uygulama kullanilir.</summary>
        public IOutcomeDistributionEvaluator Distribution;

        /// <summary>Arama ayarlari.</summary>
        public SearchSettings SearchSettings;

        /// <summary>Motor ayarlari.</summary>
        public EngineSettings EngineSettings;

        /// <summary>Zorunlu: determinizm icin enjekte edilen rastgelelik.</summary>
        public IRandom Random;

        /// <summary>
        /// F8-13: kup kararini veren degerlendirici. <c>null</c> ise kapali-form
        /// <see cref="EquityCubeAdvisor"/> kurulur (Faz 5 davranisi aynen korunur).
        /// </summary>
        /// <remarks>
        /// Ogrenilmis kup agini (<c>Backgammon.Inference.OnnxCubeEvaluator</c>) baglamak icin
        /// buraya verin. Kapi/sozlesme <see cref="ICubeDecisionEvaluator"/> ile aynidir; arama
        /// zinciri (<see cref="Evaluator"/>) <b>etkilenmez</b>.
        /// </remarks>
        public ICubeDecisionEvaluator CubeEvaluator;

        /// <summary>Guvenlik siniri: en fazla kac chance katmani. <c>0</c> ise <see cref="SearchWorkspace.MaxSupportedPly"/>.</summary>
        public int MaxPlies;

        /// <summary>Dogrular ve varsayilanlari uygular.</summary>
        public void Validate()
        {
            if (Evaluator == null)
            {
                throw new System.ArgumentNullException(nameof(Evaluator));
            }

            if (Random == null)
            {
                throw new System.ArgumentNullException(nameof(Random));
            }

            if (MaxPlies < 0 || MaxPlies > SearchWorkspace.MaxSupportedPly)
            {
                throw new System.ArgumentOutOfRangeException(nameof(MaxPlies));
            }

            if (SearchSettings.PolicyTemperature <= 0f)
            {
                throw new System.ArgumentOutOfRangeException(nameof(SearchSettings));
            }
        }
    }
}
