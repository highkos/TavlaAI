# YOL HARİTASI — TavlaAI / Faz 8 → Dünya Şampiyonu

> Durum: 2026-12-28. Bu belge Faz 8'in kalan yolunu, 4-ply kararını ve Kaggle
> planını tek yerde toplar. Kanıt bağlantıları `PHASES.md`, `ARCHITECTURE.md`,
> `ASSUMPTIONS.md`, `KAGGLE.md` ve `ml/artifacts/` altındadır.

---

## 0. Hedef tanımı

| Seviye | ER (küpsüz, gnubg 2-ply referans) | Not |
|---|---|---|
| En iyi insanlar | ≈ 0,02–0,03 | literatür |
| **İnsan dünya şampiyonu** | **≈ 0,0025** | literatür |
| gnubg 4-ply + büyük ağ | ≈ 0,003 | "Kainat şampiyonu" bandı |
| Faz 6 hedefi (2-ply) | **< 0,02** | insan dünya şampiyonu |
| Faz 6 hedefi (3-ply) | **< 0,01** | insan dünya şampiyonu |

İki yapısal uyarı:

1. **Bütün ER ölçümlerimiz küpsüzdür.** Dünya şampiyonu seviyesi küp kararlarını
   da içerir; küp hatası bağımsız ve toplanabilirdir (PHASES §3212,
   ASSUMPTIONS 4364/4401).
2. **Damıtma öğretmeni geçemez** (PHASES 8197). 2-ply etiketle eğitilen model
   2-ply'ın kendisini geçemez; şampiyonluk için daha güçlü hedef (rollout/TD)
   ve çıkarım araması gerekir.

---

## 1. Mevcut durum (ölçülen)

| Ölçüt | Değer | Kaynak |
|---|---|---|
| Şampiyon | P4 (ppg ile seçildi) | F8-48 |
| self-play ER (6811) | 0,002936 (P16f) / 0,002623 (ens6) | F8-50.36 |
| refv3 ER (1000) | 0,006548 (P16f) / 0,005945 (P12) | F8-50.36 |
| ppg (gnubg 2-ply, küpsüz) | **−0,0386** (ens5, 4400 oyun) … −0,1360 (ENS) | F8-50.46 |
| ppg (gnubg 2-ply, **küp açık**) | **−0,2845** [−0,5318; −0,0384] (ens5, 4400 oyun, gnubg küp danışmanı) | F8-50.47 |
| Kazanma | %48,3 (ens5) | `ppg_ens5_2ply.md` |
| gnubg 0-ply statik ER | 0,002708 | F8-37 |
| gnubg 1-ply ER | 0,001835 | F8-37 |
| Ağ | `large` 221-512-512-512, 642 567 parametre | `train_report.json` |
| Küp ER'si (n=2958, hedef 0,02) | **0,0001** (denetimli ağ, uyum %99,7) | F8-50.39 |
| Küp ağı, **ayrı oyunlarda** (n=3226) | karar uyumu **0,9507**, kabul 0,9730, küp kaybı 0,0036 (eski ağ: 0,8174 / 0,8360 / 0,0241) | F8-50.48 |

**Okuma.** Politikamız gnubg'nin kendi 0-ply ve 1-ply değerlendiricisiyle
istatistiksel olarak aynı seviyede (F8-37). gnubg 2-ply'a karşı ens5 ile
−0,039 ppg gerideyiz (GA [−0,079; +0,002] — sıfırı içeriyor, yani başabaş
iddia edilemez ama dışlanamaz da). Önceki en iyi −0,1060 (P11) idi; ens5
ENS'e karşı +0,128 ppg **anlamlı**, P11'e karşı +0,068 ppg anlamsız (kapı
gücü ~0,11 ppg). Dünya şampiyonu değiliz.

---

## 2. Kapanan kaldıraçlar (tekrar denenmez)

| Kaldıraç | Deney | Sonuç |
|---|---|---|
| 4-ply `hint` etiketi | F8-25.3 | **KAPALI** — 4-ply ≈ 2-ply öğretmen |
| 3-ply `hint` etiketi | F8-49 | 7,4× yavaş, kayıplı; 2-ply hakeminde 57× daha kötü |
| Topluluk damıtma | F8-50.34 | anlamlı daha kötü (+0,000364) |
| Topluluk üye ekleme 3→5→6 | F8-50.33 | doydu |
| 1-ply arama | F8-26/36/37 | kazanç yok; gnubg'nin kendi 1-ply'ı da geçmiyor |
| Kapasite 2,8× (30k veri) | F8-33 | −%3,7 (eşik %15) |
| Sıcaklık, aday maskesi, ikili sıralama | F8-32/34 | kapalı |
| DAgger 7 korpus büyümesi (500K) | F8-50.36 | anlamlı kazanç yok |
| 100K adım bütçesi | F8-50.35 (P16c) | anlamlı daha kötü (+0,000294) |

---

## 3. 4-ply sorusu — karar

**Soru:** "4-ply daha iyi sonuç verecekse EVREN'de 4-ply (Kainat şampiyonu)
yapabiliriz."

**Cevap: 4-ply `hint` etiketi için koşul zaten test edildi ve yanlış çıktı.**

F8-25.3 (PHASES §85), 60 vaka (20 bar / 20 temas / 20 yarış), 2-ply vs 4-ply,
ön-kayıtlı karar kuralı:

| Ölçüt | Eşik | Ölçülen | Geçti |
|---|---|---|---|
| `mean(loss2vs4)` | ≥ 0,00443 | **0,00045** | hayır (9,8× altında) |
| `mean(distL1)` | ≥ 0,050 | **0,01240** | hayır (4,0× altında) |

- 60 vakanın **55'inde** iki derinlik aynı hamleyi seçiyor (`p90 = 0`).
- Ortalama politika kaybı **0,045 millipuan** — `oddEr`'in (0,008866) yirmide biri.
- Yarışta 4-ply **hiçbir şey eklemiyor** (`loss` tam 0).
- 4-ply `hint` 9,6 s/pozisyon; 118k pozisyon ≈ **55 saat** (gnubg CPU'ya bağlı
  değil, paralellik yardım etmiyor). Boşa yatırım.

F8-49 bunu tamamlıyor: modelin hatası **etiketten bağımsız** (P4: 0,005237 vs
eval 2-ply, 0,005616 vs hint 3-ply) ve model 2-ply etiket tavanının
(0,000026) **200 katı** uzağında. Yani darboğaz etiket derinliği değil.

**Sonuç:** 4-ply'ı GPU'da etiket/öğretmen olarak üretmek GPU saatini boşa
harcar. 4-ply'ın iki farklı kullanımı var:

| Kullanım | Karar | Not |
|---|---|---|
| Etiket / öğretmen | **KAPALI** | F8-25.3, F8-49 |
| Hakem / ölçüm | Pahalı, gerekirse | 9,6 s/pozisyon; yalnızca zirveyi ayırmak için |

"Kainat şampiyonu" bandına giden yol daha derin gnubg etiketi değil:
**rollout/TD hedefleri + çok daha büyük ağ + çok daha fazla veri + arama + küp.**

---

## 4. Açık kaldıraçlar

| Kaldıraç | Durum | Kanıt |
|---|---|---|
| Reçete / adım bütçesi (500K) | **KAPANDI** — P17 anlamlı kazanç yok | F8-50.36, F8-50.38 |
| 3T rollout değer hedefi | **KAPANDI** — 3T-cal üretim checkpoint'inde nötr (`receteye-girmez`) | F8-10, F8-12, F8-23 |
| Topluluk (ürün olarak) | **BİTTİ** — `OnnxEnsembleEvaluator` + `--ensemble`; varsayılan değil (7,8x gecikme, search1 farkı anlamlı değil) | F8-50.32/33, F8-50.41 |
| Küp ağı | Denetimli ağ 0,0001 (n=2958, 29 bağlam + açılış tahtası); 4-ply **yapılmaz** (4,4–9,8x maliyet, 0/20 karar farkı); Crawford kapılı, `matchLength` vektörde yok | F8-50.39, F8-50.40 |
| Çıkarım araması 2-ply | Değer kafası arama bileşeni olarak eğitilmeli | F8-37 |
| Veri + kapasite birlikte | 100k+ pozisyon, `xlarge` | `KAGGLE.md` §7 |
| TD kendi kendine oyun | F8-24/25 nötr; çapa kalitesi sınır | F8-25 |
| 3T etiketli çapa (TD) | **KAPANDI** — probe iyileşiyor (CE/MAE/egim), ER iyileşmiyor; kontrolden anlamlı kötü | F8-25 3T tekrarı, PHASES §103.116 |
| ppg kapısı (küpsüz) | **ÖLÇÜLDÜ** — ens5 −0,0386 [−0,0793; +0,0020], 4400 oyun; ENS'e karşı +0,128 **anlamlı**, P11'e karşı +0,068 anlamsız (kapı gücü ~0,11 ppg) | F8-50.46, PHASES §103.117 |
| Cubeful ppg | **ÖLÇÜLDÜ** — `ml/cubeful_ppg.py`; ens5 −0,2845 [−0,5318; −0,0384], 4400 oyun, gnubg küp danışmanı (küp kararı eşit, ölçülen hamle kalitesi). Küpsüz −0,0386'ya göre 7,4x kötü; GA sıfırı içermiyor | F8-50.47, PHASES §103.118 |
| Küp ağı korpusu | **KAPANDI** — eski korpus aşırı uyumdu (gerçek oyunda MAE 0,477, uyum %76); gerçek oyun korpusuyla (22 236 vaka) yeniden eğitildi, ayrı oyunlarda uyum 0,8174 -> 0,9507 | F8-50.48, PHASES §103.119 |

---

## 5. Yol haritası

### Aşama 0 — şimdi (2026-12-27/28)

1. **P17** (500K, all_dagger6, vlw 2,0) bitsin (~00:00). Ölç: self-play ER,
   refv3 ER, `refv3_cmp2.py`. Karar: vlw 2,0 tutulacak mı.
2. Sonucu F8-50.37 olarak belgele (PHASES §103.98, ARCHITECTURE §108.89,
   ASSUMPTIONS F8-50.37), test, commit, push.
3. **EVREN başvurusu — KAPANDI (F8-50.42).** Başvuru yapıldı, platform uygun
   bulunmadı. Eğitim **Kaggle** üzerinden yürür: `KAGGLE.md`.

### Aşama 1 — yerel (1–3 hafta)

Sıra, beklenen kazanç / maliyet oranına göre:

1. **3T değer hedefi (CPU) — KAPANDI (F8-50.40).** F8-23 (Kol A + a2)
   3T-cal'i üretim checkpoint'inde zaten ölçtü: `receteye-girmez`, kontrol kolu
   3T-cal'in nötr olduğunu gösterdi (yarış oranı 0,9985). Temiz P-serisi
   tekrarının maliyeti ölçüldü: 2,2 s/pozisyon (12 dilim) → all_dagger6
   (578 118) ~124 saat, 10 000 pozisyon ~6,2 saat. Beklenen kazanç düşük.
   - Ölçüt: self-play ER + refv3 ER, eşleştirilmiş bootstrap.
   - Maliyet: CPU saatleri; GPU saati yok.
2. **Küp ağı.** `ml/cube_net.py label/train/measure`. F8-50.39'da iki yapısal
   hata düzeltildi: (a) ağ yalnızca 4 bağlam ve açılış tahtası olmadan
   eğitilmişti, (b) `f(Tx) = -f(x)` antisimetri varsayımı gnubg cubeful
   equity'leri için geçersizdi (T-simetrik girdilerde çıktı zorla 0). Yeni ağ
   düz MLP (`cube-mlp-221-256-256-128`), 29 bağlam + açılış tahtası, 11 658
   etiket. Genişletilmiş panelde (n=2958) küp ER'si **0,0001** (GA
   [0,0000; 0,0002]), çiftleme uyumu %99,7 — hedefin 200 katı iyi. Kalan iş
   kapsam: panel yalnızca `cubeValue=1`, `matchLength in {0,5,9}`,
   `cubeOwner in {centre, ours}`; `cubeValue=2,4`, Crawford, reküp ve
   `IsTooGood` kalibrasyonu ayrı panel ister. Ağ gnubg 2-ply yargısını miras
   alır; ürün varsayılanı hâlâ kapalı-form danışman.
   - Ölçüt: genişletilmiş panelde küp ER'si (cubeful), gnubg 2-ply küp
     kararlarına karşı.
   - **4-ply yapılmaz (F8-50.40).** 4,4–9,8x maliyet, rastgele 20 vakada
     0/20 karar farkı, en dar marjlı 12 vakada 2/12 fark; ER zaten 0,0001.
     Panel genişletme: Crawford C# `Decide` içinde kapılı, `matchLength`
     vektörde yok; yalnızca `cubeValue=2,4` ve `cubeOwner=opponent` temsil
     edilebilir, ER 0,0001 olduğu için ertelendi.
3. **Çıkarım araması 2-ply.** F8-37'nin sonucu: 1-ply kapalı; arama kazancı
   için değer kafası **arama bileşeni** olarak eğitilmeli (etiket = arama
   derinliğindeki değer). Bu, 3T hedefiyle aynı hattı paylaşır.
4. **Reçete süpürmesi (500K).** vlw, dist_weight, lr, batch; en az 3 tohum,
   tohum-ortalaması + eşleştirilmiş bootstrap.
5. **Topluluk (ens6) ürün entegrasyonu — BİTTİ (F8-50.41).**
   `OnnxEnsembleEvaluator` (değer ortalaması, politika logit ortalaması +
   softmax, dağılım olasılık ortalaması), `--ensemble` bayrağı
   (`search1`, `decision-latency`), 9 test. Ölçüm: 1000 vakada 100 farklı
   karar; gnubg 2-ply hakemi 40/40/20, bootstrap GA sıfırı içerir; gecikme
   7,8x. **Karar:** isteğe bağlı seçenek, varsayılan tek model kalır.

### Aşama 2 — Kaggle (haftada 30 GPU-saat)

| İş | İçerik | GPU saati |
|---|---|---|
| K0 | Veri seti + preflight + 100K adımlık smoke | ~0,5 |
| K1 | 500K adım, `large`, 1 tohum | ~4–5 |
| K2 | 500K adım, `large`, 2 tohum paralel (T4 x2) | ~8–10 |
| K3 | 500K adım, `xlarge`, 1 tohum | ~6–8 |
| K4 | 1M adım, `large`, 1 tohum | ~8–9 |

**Durum (F8-50.45):** K0-K4 tamamlandi. K1/K2/K3/K4 tekil tohumlari P17 ile
basabas (hepsi anlamsiz); kazanc **toplulukta**: 3 tohumlu Kaggle
toplulugu P17'yi ilk kez anlamli sekilde geciyor (self-play ER 0,002530
vs 0,002859). K3 `xlarge` profili `large` ile basinabas (val CE 0,11133
vs 0,11107) -> **xlarge kapatildi**. K4 (1M adim) da anlamli kazanc
getirmedi (val CE 0,11020 vs 0,11107; ER +0,000017 anlamsiz) -> **adim
butcesi de kapatildi**. Kaggle'da kalite icin profil de adim da degil
**tohum cesitliligi** calisiyor: 5 tohumlu topluluk ER 0,002521, P17'ye
karsi +0,000338 [+0,000134, +0,000549] anlamli. Dorduncu uye (K3) ens3'u
gecmiyor; besinci uye (K4) ens4'u anlamli gecmiyor ama kucuk katki veriyor.

- **Kod + korpus veri seti olarak taşınır** (internet kapalı, `git clone` yok).
  Paket ~309 MB; `ml/artifacts/kaggle/build_dataset.ps1`.
- Veri üretimi (gnubg etiketleme, DAgger self-play) ve ER/ppg ölçümü **yerel
  CPU'da**; GPU yalnızca eğitim.
- Kaggle'ın kazancı hız değil **VRAM + paralellik**: T4 16 GB'da `xlarge` ve
  büyük batch rahat; T4 x2 ile iki tohum paralel (aynı GPU-saati, yarım duvar
  saati).
- Oturum 12 saat; 500K adım T4'te ~4–5 saat, iki tohum ~8–10 saat — sığar.
- Kota Cumartesi 00:00 UTC'de sıfırlanır. Haftalık plan: K1 x2 + K2 x1 ≈ 18
  GPU-saat, kalan ~12 GPU-saat yeni kol denemelerine.
- Ayrıntı, komutlar ve arıza giderme: `KAGGLE.md`.

#### 5.1 Kaggle ile küp ağı bağımsız mı?

**Yürütmede evet, tavanda kısmen bağlı.**

| Boyut | Bağımsız mı | Gerekçe |
|---|---|---|
| İş paketleri | **Evet** | K0–K3 yalnızca hamle ağı (politika/değer) eğitimi; küp ağı K0–K3'te yok |
| Donanım | **Evet** | Küp ağı küçük (256,256,128; 11 658 etiket; 8000 adım) — CPU/GTX 1650 yeter; Kaggle GPU'su gerekmez |
| Etiket üretimi | **Evet** | Küp etiketleri gnubg cubeful analizi (CPU); Kaggle GPU'su etiket üretimini hızlandırmaz |
| Tavan | **Kısmen** | Küp ağı gnubg 2-ply yargısını miras alır; hamle ağı 3-ply+/rollout gücüne çıkarsa küp etiketleri de daha güçlü hakemle yenilenmeli (gnubg CPU işi) |
| Ölçüm kapısı | **Bağlı** | Şampiyonluk kapısı cubeful ppg ister; ER ölçümlerimiz küpsüz |
| Ürün | **Bağımsız** | Küp ağı üründe isteğe bağlı; varsayılan hâlâ kapalı-form danışman (F8-13) |

Sonuç: Kaggle faslı küp ağını beklemez, küp ağı da Kaggle'ı beklemez. İkisi
paralel yürür; kesişim noktaları (a) güçlü hakemle küp etiketi yenileme ve
(b) cubeful ppg kapanış kapısıdır. F8-11 küp ağının TD döngüsüne sokulması
negatif çıktı (0,0026 → 0,3167); bu yol kapalı.

### Aşama 3 — şampiyonluk

1. Küp + 3-ply+ güç + arama birlikte.
2. 4-ply `hint` etiketi **değil**; rollout/TD ve büyük ağ.
3. Ölçüm: 3-ply hakem (gnubg `hint --plies 3`) + cubeful ppg.

---

## 6. Kaggle erişimi

- **Durum:** kullanılabilir (F8-50.42). EVREN başvurusu yapıldı, platform
  uygun bulunmadı; `EVREN.md` ve `ml/artifacts/evren_basvuru.md` tarihsel
  kayıt olarak kalır.
- **Kurulum:** kaggle.com hesabı + telefon doğrulaması + `kaggle.json`
  (`%USERPROFILE%\.kaggle\kaggle.json`) + `python -m pip install kaggle`.
- **Kılavuz:** `KAGGLE.md` (komutlar, kota bütçesi, arıza giderme).
- **Betikler:** `ml/artifacts/kaggle/build_dataset.ps1`,
  `ml/artifacts/kaggle/push_kernel.ps1`, `ml/artifacts/kaggle/train_kernel.py`.
- **Ne zaman kullanılır:** Aşama 1 tükendiğinde veya 10⁶ pozisyon / büyük ağ
  ihtiyacı doğduğunda. Ön koşul değil: Track L tek başına yeterli olmalı.

---

## 7. Ölçüm disiplini

- **ER sıralama aracı, ppg karar aracı** (F8-43/F8-48). ER seviye aracı değil.
- **En az 5 tohum**, tohum-ortalaması + eşleştirilmiş bootstrap (R-E kuralı).
- ppg test gücü ~0,089 ppg; 0,019 ppg'yi ayırmak 37 000 çift oyun ister.
- ER → ppg çevrimi: ER × 28,1 karar/oyuncu/oyun (F8-50.28, oran 0,958);
  0,02 ER altında çevrim kırılıyor (F8-42/43).

---

## 8. Riskler ve dürüstlük notu

- **Takvim tahmini yok.** Yerel GTX 1650'de 500K adım ≈ 10,5 saat; 3-ply
  korpusu ≈ 198 saat ve kayıplı. Kaggle haftada ~30 GPU-saat verir; bu
  GTX 1650'nin 7/24 çalışmasıyla (~16 koşu/hafta) aynı mertebede, yani
  **ölçek sıçraması değil**. Faz 6 hedefi (0,01–0,02 ER) aylar sürer ve
  belirsizdir.
- **Kaggle'ın gerçek kazancı VRAM + paralellik.** T4 16 GB'da `xlarge` ve
  büyük batch rahat; T4 x2 ile iki tohum paralel. Haftalık kota 7 x 500K adım
  koşusuna karşılık gelir.
- **Faz 6 açığı tahmini** (ölçüm değil): eğitim ölçeği ≈ %55, arama derinliği
  ≈ %25, 6-çıktılı değer kafası + kalibrasyon ≈ %15, kapasite ≈ %5.
- **Büyük GPU'nun değeri** "daha hızlı eğitim" değil: paralel self-play veri
  üretimi ve çok daha büyük ağ. Mevcut ağ 642 567 parametre; 989 TFLOPS bf16
  bu ağ için anlamsız.
- **Damıtma öğretmeni geçemez.** Şampiyonluk için hedef kaynağı değişmeli.