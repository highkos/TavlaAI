# YOL HARİTASI — TavlaAI / Faz 8 → Dünya Şampiyonu

> Durum: 2026-12-27. Bu belge Faz 8'in kalan yolunu, 4-ply kararını ve EVREN
> planını tek yerde toplar. Kanıt bağlantıları `PHASES.md`, `ARCHITECTURE.md`,
> `ASSUMPTIONS.md`, `EVREN.md` ve `ml/artifacts/` altındadır.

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
| ppg (2000 oyun, gnubg 2-ply) | −0,1060 (P11, en iyi) … −0,1360 (ENS) | `ppg_*_2ply.md` |
| Kazanma | %46,3 (P11) | `ppg_P11_2ply.md` |
| gnubg 0-ply statik ER | 0,002708 | F8-37 |
| gnubg 1-ply ER | 0,001835 | F8-37 |
| Ağ | `large` 221-512-512-512, 642 567 parametre | `train_report.json` |
| Küp ER'si (n=2958, hedef 0,02) | **0,0001** (denetimli ağ, uyum %99,7) | F8-50.39 |

**Okuma.** Politikamız gnubg'nin kendi 0-ply ve 1-ply değerlendiricisiyle
istatistiksel olarak aynı seviyede (F8-37). gnubg 2-ply'a karşı −0,10 ppg
gerideyiz; bu "ileri-orta insan" bandıdır (f845). Dünya şampiyonu değiliz.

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

**Sonuç:** 4-ply'ı EVREN'de etiket/öğretmen olarak üretmek GPU saatini boşa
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
| Veri + kapasite birlikte | 100k+ pozisyon, `xlarge` | EVREN.md §9 |
| TD kendi kendine oyun | F8-24/25 nötr; çapa kalitesi sınır | F8-25 |

---

## 5. Yol haritası

### Aşama 0 — şimdi (2026-12-27/28)

1. **P17** (500K, all_dagger6, vlw 2,0) bitsin (~00:00). Ölç: self-play ER,
   refv3 ER, `refv3_cmp2.py`. Karar: vlw 2,0 tutulacak mı.
2. Sonucu F8-50.37 olarak belgele (PHASES §103.98, ARCHITECTURE §108.89,
   ASSUMPTIONS F8-50.37), test, commit, push.
3. **EVREN başvurusunu gönder** (`ml/artifacts/evren_basvuru.md`).

### Aşama 1 — yerel, EVREN'siz (1–3 hafta)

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

### Aşama 2 — EVREN açılırsa

| İş | İçerik | GPU saati |
|---|---|---|
| H0 | Preflight + Apptainer imajı + smoke test | < 0,05 |
| H1 | 100k pozisyon, `xlarge` tekrar (EVREN.md §9) | 2–5 |
| H2 | 10⁶ pozisyon, 200 iterasyon, `large`/`xlarge` → ER < 0,02 | 8–16 |
| H3 | 10⁶, 200, `xlarge` + depth-3 distill → ER < 0,01 | 32–64 |

- Veriyi değil **üreteci** taşı: C# self-play `linux-x64` self-contained.
- Veri üretimi ve ppg **CPU'da**; GPU yalnızca eğitim.
- B1 EVREN kapısı geçersiz (PHASES 2461): `large` kazancı zaten −%3,7 ölçüldü;
  EVREN erişimi "large'a geçişi" gerekçelendirmiyor.
- EVREN açıldığında ilk iş **Track H transferi** (`stage_f_train.md`).

#### 5.1 EVREN ile küp ağı bağımsız mı?

**Yürütmede evet, tavanda kısmen bağlı.**

| Boyut | Bağımsız mı | Gerekçe |
|---|---|---|
| İş paketleri | **Evet** | H0–H3 yalnızca hamle ağı (politika/değer) veri üretimi ve eğitimi; küp ağı H0–H3'te yok |
| Donanım | **Evet** | Küp ağı küçük (256,256,128; 11 658 etiket; 8000 adım) — CPU/GTX 1650 yeter; H200 gerekmez |
| Etiket üretimi | **Evet** | Küp etiketleri gnubg cubeful analizi (CPU); EVREN GPU'su etiket üretimini hızlandırmaz |
| Tavan | **Kısmen** | Küp ağı gnubg 2-ply yargısını miras alır; hamle ağı 3-ply+/rollout gücüne çıkarsa küp etiketleri de daha güçlü hakemle yenilenmeli (gnubg CPU işi) |
| Ölçüm kapısı | **Bağlı** | Şampiyonluk kapısı cubeful ppg ister; ER ölçümlerimiz küpsüz |
| Ürün | **Bağımsız** | Küp ağı üründe isteğe bağlı; varsayılan hâlâ kapalı-form danışman (F8-13) |

Sonuç: EVREN faslı küp ağını beklemez, küp ağı da EVREN'i beklemez. İkisi
paralel yürür; kesişim noktaları (a) güçlü hakemle küp etiketi yenileme ve
(b) cubeful ppg kapanış kapısıdır. F8-11 küp ağının TD döngüsüne sokulması
negatif çıktı (0,0026 → 0,3167); bu yol kapalı.

### Aşama 3 — şampiyonluk

1. Küp + 3-ply+ güç + arama birlikte.
2. 4-ply `hint` etiketi **değil**; rollout/TD ve büyük ağ.
3. Ölçüm: 3-ply hakem (gnubg `hint --plies 3`) + cubeful ppg.

---

## 6. EVREN başvurusu

- **Durum:** erişim yok (Faz 6 sonu: "SSB SSO erişimi yok; yalnızca Track L").
- **Yol:** SSB SSO (`kimlik.ssb.gov.tr`), "EVREN Kaşifi" (`/kasif`),
  `ssyz@ssb.gov.tr`, +90-312-411-9000.
- **Ön koşul değil:** Track H hızlandırıcıdır; Track L tek başına yeterli olmalı.
- **Başvuru metni:** `ml/artifacts/evren_basvuru.md`.
- **Ne zaman kullanılır:** Aşama 1 tükendiğinde veya 10⁶ pozisyon / büyük ağ
  ihtiyacı doğduğunda.

---

## 7. Ölçüm disiplini

- **ER sıralama aracı, ppg karar aracı** (F8-43/F8-48). ER seviye aracı değil.
- **En az 5 tohum**, tohum-ortalaması + eşleştirilmiş bootstrap (EVREN kuralı).
- ppg test gücü ~0,089 ppg; 0,019 ppg'yi ayırmak 37 000 çift oyun ister.
- ER → ppg çevrimi: ER × 28,1 karar/oyuncu/oyun (F8-50.28, oran 0,958);
  0,02 ER altında çevrim kırılıyor (F8-42/43).

---

## 8. Riskler ve dürüstlük notu

- **Takvim tahmini yok.** Yerel GTX 1650'de 500K adım ≈ 10,5 saat; 3-ply
  korpusu ≈ 198 saat ve kayıplı. EVREN olmadan Faz 6 hedefi (0,01–0,02 ER)
  aylar sürer ve belirsizdir.
- **Faz 6 açığı tahmini** (ölçüm değil): eğitim ölçeği ≈ %55, arama derinliği
  ≈ %25, 6-çıktılı değer kafası + kalibrasyon ≈ %15, kapasite ≈ %5.
- **H200'ün değeri** "daha hızlı eğitim" değil: paralel self-play veri üretimi
  ve çok daha büyük ağ. Mevcut ağ 642 567 parametre; H200'ün 989 TFLOPS bf16'sı
  bu ağ için anlamsız.
- **Damıtma öğretmeni geçemez.** Şampiyonluk için hedef kaynağı değişmeli.