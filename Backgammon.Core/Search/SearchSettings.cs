namespace Backgammon.Core
{
    /// <summary>
    /// Faz 3 v7 Bölüm 4.2: arama ayarları.
    /// </summary>
    /// <remarks>
    /// <see cref="Default"/> değerleri <b>YER TUTUCUDUR, GÜÇ AYARI DEĞİLDİR</b> (Bölüm 10).
    /// Gerçek seçim, ağ hazır olduktan sonra Faz 4'te sabit seed'li kıyaslamalarla yapılacaktır.
    /// </remarks>
    public struct SearchSettings
    {
        /// <summary>
        /// Faz 7 §5.2 / F7-09: <b>üretimde</b> kullanılabilir en yüksek arama derinliği.
        /// </summary>
        /// <remarks>
        /// Gerçek ONNX modeliyle depth 2 p95 <b>4,50 s</b> (medium) / <b>13,68 s</b> (large)
        /// ölçüldü; bütçe 2 s. Maliyet ONNX <b>çağrı sayısıyla</b> doğrusaldır (depth 2 =
        /// 84×84 = 7 056 yaprak şans düğümü). Depth 1 p95 0,09 s'dir (bütçenin %4,5'i).
        /// Depth 2 yalnızca <b>çevrimdışı</b> (damıtma öğretmeni) kullanılabilir.
        /// </remarks>
        public const int ProductionDepthPly = 1;

        /// <summary>Chance (zar) katmanı sayısı. 0..<see cref="SearchWorkspace.MaxSupportedPly"/>.</summary>
        public int DepthPly;

        /// <summary>
        /// Bu ayarlar üretimde kullanılabilir mi (F7-09)?
        /// </summary>
        /// <remarks>
        /// <c>DepthPly &lt;= <see cref="ProductionDepthPly"/></c> olmalıdır. Daha derin arama
        /// yalnızca çevrimdışı damıtma hedefi üretiminde meşrudur ve üretim yollarından
        /// (<c>Backgammon.UI</c>, <c>Backgammon.SelfPlay</c>) çağrılmamalıdır.
        /// </remarks>
        public bool IsProductionViable
        {
            get { return DepthPly >= 0 && DepthPly <= ProductionDepthPly; }
        }

        /// <summary>
        /// Üretim dışı derinlikte <see cref="System.ArgumentOutOfRangeException"/> atar.
        /// </summary>
        /// <param name="what">Hata iletisinde görünecek çağrı adı.</param>
        public void EnsureProductionViable(string what)
        {
            if (!IsProductionViable)
            {
                throw new System.ArgumentOutOfRangeException(
                    nameof(DepthPly),
                    DepthPly,
                    (what ?? "arama") + ": üretimde en fazla depth " + ProductionDepthPly +
                    " kullanılabilir (F7-09: depth 2 p95 4,50 s > 2 s bütçesi).");
            }
        }

        /// <summary>0 = kısıtsız; aksi halde kökte politika sırasına göre ilk K aday derin aranır.</summary>
        public int MaxCandidatesRoot;

        /// <summary>0 = kısıtsız; aksi halde iç düğümlerde politika sırasına göre ilk K aday.</summary>
        public int MaxCandidatesInner;

        /// <summary>Alfa-beta budaması. Referans testi için kapatılabilir.</summary>
        public bool UseAlphaBeta;

        /// <summary>Star1 (chance düğümü budaması).</summary>
        public bool UseStar1;

        /// <summary>Değerlendirme önbelleği (transposition / eval cache).</summary>
        public bool UseEvalCache;

        /// <summary>false ise statik değer sıralamasına düşülür.</summary>
        public bool UsePolicyOrdering;

        /// <summary>true: kökte tüm adaylar tam pencereyle aranır (eğitimde ZORUNLU).</summary>
        public bool ExactRootScores;

        /// <summary>Kök politika hedefi için softmax sıcaklığı. <c>&lt;= 0</c> → <c>ArgumentException</c>.</summary>
        public float PolicyTemperature;

        /// <summary>
        /// Faz 6 §9.2: transposition table kapasitesi (girdi sayısı). <b>0 = kapalı</b> — Faz 5
        /// davranışı birebir korunur (Test 75).
        /// </summary>
        /// <remarks>
        /// Yalnızca <b>kesin</b> (tam pencerede hesaplanmış) değerler saklanır ve yalnızca kesin
        /// isabetler kullanılır; bu yüzden TT sonucu <b>değiştirmez</b> (Test 78).
        /// </remarks>
        public int TranspositionCapacity;

        /// <summary>
        /// Faz 6 §9.2: saf bearoff bölgesinde aramayı kes (kesin DB varsa). Varsayılan <c>false</c>.
        /// </summary>
        /// <remarks>
        /// Yalnızca değerlendirici <see cref="IExactValueEvaluator"/> uyguluyorsa ve pozisyon için
        /// <b>kesin</b> değer verebiliyorsa etkilidir. Saf yarışta kesin değer, her derinlikteki
        /// arama sonucuna eşit olduğu için sonuç değişmez (Test 77, Test 78).
        /// </remarks>
        public bool UseBearoffCutoff;

        /// <summary>
        /// Faz 7 §5.4 / Test 99: arama damıtma modu. Varsayılan <c>false</c>.
        /// </summary>
        /// <remarks>
        /// <para>
        /// <c>true</c> iken <see cref="SearchResult.RootValue"/> doldurulur: seçilen en iyi
        /// afterstate'in <b>6 çıktılı sonuç dağılımı</b>. Bu, damıtmanın <b>değer hedefidir</b>;
        /// <see cref="SearchResult.BestSequence"/> ise <b>politika hedefidir</b>.
        /// </para>
        /// <para>
        /// <b>Maliyet:</b> bir ek değerlendirici çağrısı (yalnızca kökte, yalnızca bir kayıt).
        /// Bu yüzden varsayılan <c>false</c>'tur ve üretim yollarında açılmaz.
        /// </para>
        /// <para>
        /// Değerlendirici <see cref="IOutcomeDistributionEvaluator"/> uygulamıyorsa
        /// <see cref="SearchResult.RootValue"/> <c>null</c> kalır; arama <b>hata vermez</b>
        /// (damıtma hedefi üretilemez, bu çağıranın sorunudur).
        /// </para>
        /// <para>
        /// <b>v1 model:</b> <c>output_version &lt; 2</c> model dağılım üretemediği için
        /// <see cref="System.NotSupportedException"/> atar. Bu bilinçlidir — damıtma sessizce
        /// değer hedefsiz bırakılmaz.
        /// </para>
        /// </remarks>
        public bool DistillMode;

        /// <summary>
        /// F8-33: kok seciminde <b>siralama karisimi</b> agirligi. <c>0</c> = kapali.
        /// </summary>
        /// <remarks>
        /// <para>
        /// <c>&gt; 0</c> iken kokte en iyi hamle <c>argmax(w·z(politika) + (1−w)·z(deger))</c>
        /// ile secilir; <c>z</c> aday kumesi <b>icinde</b> hesaplanir, yani mutlak kalibrasyon
        /// onemsizdir. Iki kafa da ayni ileri gecisden geldigi icin <b>ek maliyet yoktur</b>.
        /// </para>
        /// <para>
        /// <b>Neden:</b> F8-32 (n=1000, esli test) deger kafasinin politika kafasindan her fazda
        /// anlamli kotu oldugunu gosterdi (D: +0,006742). Karisim HV32'de anlamli daha iyi
        /// (−0,000366) ve <c>w = 0,9</c> uc fazda da optimal. Motor 0-ply'de hamleyi <b>deger
        /// kafasiyla</b> seciyor; bu, olculebilir en kotu secici.
        /// </para>
        /// <para>
        /// <b>Sozlesme:</b> yalnizca <b>kokte</b> ve yalnizca politika oncelikleri kullanilabilir
        /// oldugunda uygulanir (<see cref="UsePolicyOrdering"/> ve politika degerlendiricisi
        /// gerekir). <see cref="SearchResult.EvaluationScore"/> secilen adayin <b>deger kafasi</b>
        /// equity'si olarak kalir; yani skor ile hamle tutarli kalir.
        /// </para>
        /// <para>
        /// <c>0</c> iken davranis <b>birebir</b> F8-32 oncesiyle aynidir.
        /// </para>
        /// </remarks>
        public float RankBlendWeight;

        /// <summary>Yer tutucu varsayılanlar (Bölüm 10).</summary>
        public static SearchSettings Default
        {
            get
            {
                return new SearchSettings
                {
                    DepthPly = 1,
                    MaxCandidatesRoot = 0,
                    MaxCandidatesInner = 0,
                    UseAlphaBeta = true,
                    UseStar1 = true,
                    UseEvalCache = true,
                    UsePolicyOrdering = true,
                    ExactRootScores = false,
                    PolicyTemperature = 1.0f,
                    TranspositionCapacity = 0,
                    UseBearoffCutoff = false,
                    DistillMode = false,
                    RankBlendWeight = 0f
                };
            }
        }

        /// <summary>Budamasız, cache'siz, politika sıralamasız referans ayarları.</summary>
        public static SearchSettings Reference(int depthPly)
        {
            return new SearchSettings
            {
                DepthPly = depthPly,
                MaxCandidatesRoot = 0,
                MaxCandidatesInner = 0,
                UseAlphaBeta = false,
                UseStar1 = false,
                UseEvalCache = false,
                UsePolicyOrdering = false,
                ExactRootScores = true,
                PolicyTemperature = 1.0f,
                TranspositionCapacity = 0,
                UseBearoffCutoff = false,
                DistillMode = false,
                RankBlendWeight = 0f
            };
        }

        /// <summary>
        /// F8-33 / F8-35: <b>guc</b> ayarlari -- <see cref="Default"/> + siralama karisimi,
        /// 1-ply arama <b>kapatilmis</b>.
        /// </summary>
        /// <remarks>
        /// <para>
        /// <see cref="RankBlendWeight"/> = <c>0,9</c>. Sampiyon modelde (HV32) F8-32
        /// taramasi bu degeri uc fazda da minimum buldu (bar 0,004404 / contact 0,007642 /
        /// yaris 0,002900). F8-33 bunun <b>modele ozgu</b> oldugunu gosterdi: Kol H/I'de bar
        /// 0,7-1,0, contact 0,8, yaris 0,8-1,0 istiyor. F8-35'in yeni sampiyonu Kol L de ayni
        /// sekilde faz basina farkli agirlik istiyor (bar 0,3 / contact 0,6 / yaris 0,9).
        /// <c>0,9</c> yine de saglam bir uzlasma (her fazda minimuma yakin) ve faz basina ayar
        /// gerektirmez. <see cref="Default"/> geriye donuk uyumluluk icin karisimsiz kalir.
        /// </para>
        /// <para>
        /// <b><see cref="DepthPly"/> = 0 (F8-35, F8-36).</b> F8-35, 1-ply aramanin deger
        /// kafasi duzeldikce <b>daha da zararli</b> oldugunu olctu (Kol L: ER 0,006709 ->
        /// 0,012224, esli fark +0,005515 [+0,003278, +0,008153]; Kol J: +0,003755; HV32:
        /// +0,003292). Acik deger kafasi duzeldikce <b>buyuyor</b>, yani neden deger
        /// kafasinin zayifligi degil.
        /// </para>
        /// <para>
        /// F8-36 iki rakip aciklamayi ayirdi. <b>Max yanliligi (winner's curse)
        /// reddedildi:</b> yanit secimini politika kafasina birakmak (<c>search1p</c>)
        /// <c>search1</c> ile istatistiksel olarak ayni cikti (Kol J'de fark tam 0,000000),
        /// politika agirlikli beklenti (<c>search1m</c>) ise anlamli olcude <b>kotu</b>.
        /// <b>Hedef uyusmazligi dogrulandi:</b> deger kafasi <c>cand</c> hedefiyle, yani
        /// dogrudan <c>eq[a]</c> ile egitiliyor -- ER'nin olctugu buyuklugun ta kendisi.
        /// 0-ply argmax bu yuzden zaten dogru kestiricidir. 1-ply arama
        /// <c>V1(a) = -E[max_o V_o(o)]</c> hesaplar; bu <c>eq[a]</c> degil, ustelik
        /// derinlik olarak gnubg <b>1-ply</b>'a karsilik gelir, olcum ise gnubg
        /// <b>2-ply</b> referansina karsi yapiliyor.
        /// </para>
        /// <para>
        /// Arama kazanci icin deger kafasinin <b>arama bileseni</b> olarak egitilmesi
        /// gerekir: etiket, afterstate'in kendi equity'si degil, arama derinligindeki
        /// degeri olmali. gnubg'nin 0/1/2-ply netlerini ayri egitmesinin nedeni budur.
        /// O calisma yapilana kadar bu fabrika <see cref="DepthPly"/> = 0 kullanir.
        /// </para>
        /// </remarks>
        public static SearchSettings Strength
        {
            get
            {
                SearchSettings s = Default;
                s.DepthPly = 0;
                s.RankBlendWeight = 0.9f;
                return s;
            }
        }
    }
}