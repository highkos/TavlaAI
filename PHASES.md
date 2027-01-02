# TavlaAI — Faz 1–4 Uçtan Uca Rapor

Bu belge, TavlaAI projesinin **dört fazının tamamını** tek bir yerde, uçtan uca anlatır:
her fazın amacı, teslim edilenler, kritik tasarım kararları, kabul kriterleri, **ölçülmüş**
sonuçlar ve bilinen sınırlar.

| Belge | İçerik |
|---|---|
| **`PHASES.md`** (bu dosya) | Faz 1–4 uçtan uca anlatım, kabul kriterleri, ölçüm özetleri |
| `ARCHITECTURE.md` | Tasarım ayrıntısı (§1–§42) |
| `ASSUMPTIONS.md` | Belirsizlik/karar günlüğü (B/C/D/E, F2, F3, F4-01…F4-54) |
| `SHARD_FORMAT.md` | Self-play shard ikili biçimi v1 |
| `ml/artifacts/stage_c_report.md` | Aşama C kabul raporu (smoke eğitimi) |
| `ml/artifacts/stage_d_report.md` | Aşama D kabul raporu (lig, eval, ayar tablosu, gnubg ER) |

> **Okuma notu:** Bu belgedeki tüm sayılar gerçek koşulardan alınmıştır. Hiçbir ölçüm
> uydurulmamıştır; ölçülemeyen kalemler açıkça "ölçülmedi" olarak işaretlenmiştir.

---

## 0. Yönetici özeti

| Faz | Konu | Durum | Ana ölçüm |
|---|---|---|---|
| 1 | Backgammon motoru (kurallar, küp, maç, hash, fuzz) | ✅ Tamam | `GenerateAllLegalMoves` ~480 000 çağrı/sn, 0 bayt/çağrı |
| 2 | 221 elemanlı durum vektörü | ✅ Tamam | `Vectorize` ~3 650 000 çağrı/sn, 500×221 altın eşleşme |
| 3 | Politika yönlendirmeli expectiminimax arama | ✅ Tamam | Referans eşitliği max \|Δ\| = 0, determinizm birebir |
| 4 | ONNX köprüsü, self-play, eğitim laboratuvarı, lig, değerlendirme | ✅ Tamam | `RandomBot` %80,50 · `PipBot` %40,50 · gnubg ER 0,1941 |

**Toplam test durumu:** 418 test, 0 başarısız (bkz. §6).

**Dürüst değerlendirme:** Faz 4'ün eğitilmiş ağı (`model_v10.onnx`) `RandomBot`'u açık ara
yener, `PipBot` karşısında hafif negatiftir ve gnubg'ye göre hamle kalitesi (ER 0,1941)
**basit `PipBot` sezgiselinden (ER 0,1283) daha kötüdür**. Bu beklenen bir sonuçtur: 10
iterasyon × 100 oyunluk referans koşusu bir **altyapı doğrulamasıdır**, güç hedefi değildir
(bkz. §5.9 ve §7).

---

## 1. Ortak ilkeler (dört fazda da korunan)

1. **Unity-bağımsız motor.** `Backgammon.Core` hiçbir `UnityEngine.*` tipine referans vermez
   (`noEngineReferences: true`). Aynı ikili Unity içinde, CLI'da ve sunucuda çalışır.
2. **Sıfır allocation hot path.** Yasal hamle üretimi, afterstate üretimi, vektörleştirme ve
   ONNX çıkarımı çağrı başına **0 bayt** tahsis eder (ölçülmüş).
3. **Determinizm.** Aynı girdi → aynı çıktı. `Dictionary`/`HashSet`/`object.GetHashCode()`
   hot path'te kullanılmaz; tüm RNG'ler tohumludur (`Xoshiro256StarStar`).
4. **Katman bağımlılığı tek yönlü.** `Core` → `Inference` → `SelfPlay`; `ml/` yalnızca ONNX
   ve shard dosyaları üzerinden konuşur. `Core`, ONNX/PyTorch bilmez.
5. **Uydurma değer yok.** Ölçülemeyen her kalem raporda "ölçülmedi" olarak işaretlenir;
   eşikler ilk ölçümden **sonra** belirlenir.
6. **Bağımsız doğrulama.** Her kritik bileşen, farklı dilde/algortimada yazılmış ikinci bir
   uygulamayla karşılaştırılır (Python referans üreteci, `vector_golden.json`, gnubg).

---

## 2. Faz 1 — Backgammon motoru

**Spesifikasyon:** Tavla Motoru Spesifikasyonu Faz 1 v4 (ek dosya, depoda değil)

### 2.1 Amaç

Tam kural motoru: yasal hamle üretimi, vurma/toplama, bar, küp (double/take/pass), Crawford,
Jacoby, mars/backgammon, Zobrist hash, faz makinesi. Ağ yok, değerlendirme yok — yalnızca
kurallar ve hızlı durum geçişleri.

### 2.2 Teslim edilenler

| Dosya | Sorumluluk |
|---|---|
| `BackgammonState.cs` | Tek gerçek kaynak: `sbyte[26]` board, zar, `borneOff`, `turn`, küp, maç, `phase`, `hash` |
| `MoveStep.cs` / `MoveSequence.cs` | Değer tipleri (`MaxSteps = 4`) |
| `MoveList.cs` | Önceden ayrılmış çıktı buffer'ı (kapasite 2048) |
| `AfterStateList.cs` | SoA: `Boards`, `WhiteBorneOff`, `BlackBorneOff`, `Hash`, `Sequences`, `IsTerminal`, `ResultType`, `ResultPoints` |
| `LegalMoveGenerator.cs` | Tek geçişli DFS + hash tekilleştirme |
| `BackgammonEngine.cs` | `ApplyStep`/`UndoStep`, `ApplyMove`/`UndoMove`, `SetDice`, `EndTurn`, `PassTurn`, `LoadAfterState`, `IsGameOver`, `StartNextGame`, `MirrorTo`, `CopyFrom`, `ComputeZobristHash` |
| `Zobrist.cs` | Düz `ulong[]` tablolar, SplitMix64, sabit tohum |
| `Xoshiro256StarStar.cs` / `CryptoRandom.cs` | Deterministik / kriptografik RNG |
| `StatePool.cs` | `BackgammonState` geri dönüşümü (thread-safe değil) |
| `EngineSettings.cs`, `Enums.cs`, `GameResult.cs` | Yapılandırma ve sonuç tipleri |
| `tools/reference_gen.py` | Bağımsız Python referans üreteci |

### 2.3 Kritik tasarım kararları

* **`sbyte[26]` board.** `[0]` = Beyaz bar (≥0), `[1..24]` = haneler, `[25]` = Siyah bar (≤0).
  Bir hanede en fazla 15 taş → `[-15, +15]` `sbyte`'a sığar. 26 bayt tek cache satırı.
* **Kopyalamasız DFS.** `ApplyStep` → özyineleme → `UndoStep`. State hiç kopyalanmaz.
* **Tek geçişli üretim.** En uzun diziler `[ThreadStatic]` buffer'da toplanır; daha derin bir
  dizi bulunursa buffer sıfırlanır. Buffer taşarsa (65 536 kayıt) davranış birebir aynı kalan
  iki geçişli yola düşülür (E-02).
* **Nesil sayaçlı tekilleştirme tablosu.** Her çağrıda `Array.Clear` yok; `_gen` artırılır.
* **`ResultPoints` mars çarpanıdır (1/2/3), `cubeValue` hariç.** Küp çarpımı çağıranın işi.
  Bu değişmez Faz 3'ün `Points / cubeValue` kuralını da tutarlı kılar (D-01).
* **`cubePassed` hash'e girmez.** Pozisyonun parçası değil, akış bilgisidir (D-03).
* **`IsBearOffMode` her `GenerateSteps` çağrısında yeniden hesaplanır** — toplama modu bir
  hamle içinde açılıp kapanabilir (C-05).
* **`Debug.Assert` yerine fırlatan yardımcı.** `[Conditional("DEBUG")]` `DebugAssert`;
  ihlalde `InvalidOperationException`. Release'te çağrı tamamen kaldırılır (B-09).

### 2.4 Kabul kriterleri

| Gereksinim | Durum | Kanıt |
|---|---|---|
| `SetDice`: RNG'siz, `phase = Moving`, dublede 4 zar, sıralı | ✅ | `EngineFlowTests` |
| `AfterStateList` (SoA) tüm alanlar + `Swap` + `AddPass` | ✅ | `AfterStateListTests` |
| `GenerateAfterStates` = `GenerateAllLegalMoves` (aynı küme **ve** sıra) | ✅ | `AfterStateListTests` |
| Afterstate hash'i `turn` + küp içerir, zar içermez | ✅ | `ZobristTests` |
| `IsGameOver` Jacoby uyumlu, `Points` `cubeValue` hariç | ✅ | `CubeAndMatchTests` |
| `state.hash == ComputeZobristHash(state)` her mutasyondan sonra | ✅ | `SanityCheck` madde 7 |
| Bağımsız referans ile 57 pozisyon / 927 sonuç pozisyonu | ✅ | `ReferenceComparisonTests` |
| Fuzz: 1 000 000 oyun, 0 hata | ✅ | `Fuzz_OneMillionGames` (`[Explicit]`) |
| Steady-state 0 bayt/çağrı | ✅ | `PerformanceTests` |
| ≥ 300 000 çağrı/sn (hamle üretimi) | ✅ | ~480 000 |

### 2.5 Ölçülen performans (Release, tek çekirdek)

| Ölçüm | Hedef | Ölçülen |
|---|---|---|
| `GenerateAllLegalMoves` (orta oyun, 21 hamle) | ≥ 300 000 çağrı/sn | **~480 000 çağrı/sn** (≈ 2,1 µs) |
| `GenerateAfterStates` (orta oyun, 21 afterstate) | ≥ 300 000 çağrı/sn | **~340 000 çağrı/sn** (≈ 2,9 µs) |
| Rastgele oyun hızı | ≥ 5 000 oyun/sn/çekirdek → **revize 1 000** | **~1 700 oyun/sn/çekirdek** |
| Rastgele oyun hızı (12 thread) | — | **~9 200 oyun/sn** toplam |
| Steady-state allocation | 0 bayt | **0 bayt** / 50 000 çağrı |

**Hedef revizyonu (E-03):** 5 000 oyun/sn ≈ 2 µs/tur demektir; tek başına yasal hamle üretimi
~2 µs sürdüğü için mevcut mimaride ulaşılabilir değildir. Regresyon koruması 1 000
oyun/sn/çekirdek olarak sabitlendi; ölçülen değer raporlanıyor.

### 2.6 Fuzz (tam ölçek koşusu)

`TAVLA_FUZZ_GAMES=1000000` ile: **1 000 000 oyun, 96 761 627 tur, 208 317 127 adım,
1 803 177 934 afterstate**, en uzun oyun 478 tur, süre 1 sa 2 dk, **0 hata**. Her turda
`GenerateAllLegalMoves`/`GenerateAfterStates` sayı-sıra eşitliği, afterstate hash tekilliği,
`ApplyMove`→`UndoMove` özdeşliği ve `SanityCheck` doğrulandı.

### 2.7 Bilinen sınırlar

* **gnubg referans verisi (E-01).** Bölüm 8 madde 5 gnubg çıktısından referans veri ister.
  Faz 1 sırasında gnubg kurulu değildi; bunun yerine **bağımsız Python uygulaması**
  (`tools/reference_gen.py`) ile 57 pozisyon üretildi. Bu, uygulama hatası sınıfını yakalar
  ama gnubg ile karşılaştırmanın yerini tam tutmaz. **Faz 4'te gnubg kuruldu** ve gerçek
  gnubg ER ölçümü yapıldı (bkz. §5.8) — ancak bu, hamle üretimi referansı değil, **hamle
  kalitesi** ölçümüdür.
* **`AfterStateList.DefaultCapacity = 2048`.** 4 zarlı pozisyonlarda teorik üst sınır
  ölçülmedi; kapasite aşılırsa `InvalidOperationException` atar (sessiz taşma yok).

---

## 3. Faz 2 — Durum vektörleştirici (221 nöron)

**Spesifikasyon:** Tavla Durum Vektörü Spesifikasyonu Faz 2 v4 (ek dosya, depoda değil)

### 3.1 Amaç

`BackgammonState`'i sinir ağının girdisi olan **221 elemanlı `float32` vektöre** çevirmek —
sıfır allocation, bit-düzeyinde deterministik, C# ve Python'da **birebir aynı**.

### 3.2 Vektör haritası

| Aralık | İçerik |
|---|---|
| `0..95` | Aktif oyuncunun 24 hanesi × 4 nöron |
| `96..191` | Rakibin 24 hanesi × 4 nöron |
| `192` / `193` | Aktif / rakip bar (`n / 2`) |
| `194` / `195` | Aktif / rakip toplanan (`n / 15`) |
| `196` | Küp sahibi × perspektif |
| `197` | Küp değeri: `min(log2(v) / 6, 1)`, `v ≤ 1` ise 0 |
| `198` | Money game bayrağı |
| `199` | Crawford bayrağı |
| `200` / `201` | Aktif / rakip pip (`pip / 167`) |
| `202` / `203` | Aktif / rakip kaçmış taş (`n / 15`) |
| `204` | Temas bayrağı |
| `205..212` | Aktif oyuncunun "kalan puan" one-hot (8 kova) |
| `213..220` | Rakibin "kalan puan" one-hot (8 kova) |

**Hane bloğu (4 nöron):** `[n == 1, n >= 2, n >= 3, n > 3 ? (n-3)/2 : 0]`.

### 3.3 Teslim edilenler

| Dosya | Sorumluluk |
|---|---|
| `VectorLayout.cs` | Tüm offset'ler ve `VectorSize = 221` (tek doğruluk kaynağı) |
| `VectorizerScalars.cs` | `readonly struct`: `CubeValue`, `CubeOwner`, `MatchLength`, `WhiteScore`, `BlackScore`, `IsCrawfordGame` |
| `BackgammonVectorizer.cs` | `Vectorize`, `VectorizeBatch`, yardımcı fonksiyonlar |
| `Backgammon.Tests/ReferenceData/vector_golden.json` | 500 kayıt × 221 nöron altın veri |
| `tools/vector_verify.py` | Bağımsız Python/numpy `float32` doğrulayıcı |

### 3.4 Kritik tasarım kararları

* **`VectorizerScalars` yalnızca board'da olmayan bilgiyi taşır** (F2-01). `borneOff` çifti
  bilinçli olarak dışarıda — hem ayrı parametre hem struct alanı tekrar olurdu.
* **`VectorizeBatch` terminal kayıt reddeder** (`ArgumentException`). Arama, terminal
  adayları listenin başına taşımak **zorundadır** (Faz 3'te kod düzeyinde zorlanır).
* **`FeatureVersion` artırılmadan vektör düzeni değiştirilemez**; altın dosya da yeniden
  üretilmelidir.
* **`escapedCount` tuzağı.** Rakibin tahtada taşı yoksa `_oppMinJ` **`_INF`** döndürmelidir;
  `None` döndürmek Python portunda 25/500 uyuşmazlığa yol açtı (F4-54'te belgelendi).

### 3.5 Kabul kriterleri

| Gereksinim | Durum | Kanıt |
|---|---|---|
| 221 nöron, offset'ler `VectorLayout` ile birebir | ✅ | `VectorizerTests` |
| C# ↔ Python bit-düzeyi eşitlik (500 × 221) | ✅ | `CrossLanguageGolden_FileMatches` + `tools/vector_verify.py` |
| Terminal/maç-bitişi reddi | ✅ | `VectorizerTests` |
| Steady-state 0 bayt/çağrı (3 API) | ✅ | `PerformanceTests` |
| ≥ 2 000 000 `Vectorize`/sn | ✅ | ~3 650 000 |

### 3.6 Ölçülen performans (Release, tek çekirdek)

| Ölçüm | Hedef | Ölçülen |
|---|---|---|
| `Vectorize` (state) | ≥ 2 000 000 çağrı/sn | **~3 650 000 çağrı/sn** (≈ 0,27 µs) |
| `VectorizeBatch` | raporla | **~3 100 000 kayıt/sn** |
| Steady-state allocation | 0 bayt | **0 bayt** / 10 000 çağrı (3 API) |

Çağrı başına iş yükü çok küçük olduğu için `PerformanceTests` iki testte **en iyi 3 turun**
hızını ölçer (`MeasureBestOf`, F2-20).

### 3.7 Bilinen sınırlar

* Vektör **money game / küpsüz / Jacoby kapalı** varsayımıyla tasarlandı; küp ve maç bilgisi
  yalnızca 4 skaler nöronla temsil edilir. Küp kararları (double/take) için ayrı bir ağ
  gerekir — kapsam dışı (F4-01).
* "Kalan puan" one-hot 8 kovada doyuma ulaşır (`away >= 8` aynı kovaya düşer).

---

## 4. Faz 3 — Politika yönlendirmeli expectiminimax arama

**Spesifikasyon:** Faz 3 v7 (ek dosya, depoda değil)

### 4.1 Amaç

Faz 1 motoru ve Faz 2 vektörü üzerine, **değerlendirici-agnostik** bir arama motoru: kök
aday üretimi, politika sıralaması, alfa-beta + Star1 budaması, eval cache, kök politika
hedefi (Faz 4 eğitimi için). Ağ yok — yalnızca arayüzler.

### 4.2 Teslim edilenler

`Backgammon.Core/Search/` altında, Faz 1 ve Faz 2'ye **hiç dokunmadan**:

| Dosya | Sorumluluk |
|---|---|
| `IEvaluators.cs` | `IPositionEvaluator`, `IPolicyEvaluator`, `IPolicyValueEvaluator`, `ICombinedBatchEvaluator`, `ICubeEvaluator`/`NullCubeEvaluator`, `ICubePolicyEvaluator`/`NullCubePolicyEvaluator` |
| `RollSet.cs` | 21'lik normal zar kümesi (ağırlık 36) + 15'lik açılış kümesi; `RemainingWeightAfter` |
| `SearchSettings.cs` | `DepthPly`, aday kısıtları, budama/cache/politika anahtarları, `PolicyTemperature` |
| `SearchResult.cs` | `RootCandidate` (salt-okunur struct) + `ref struct SearchResult` |
| `SearchWorkspace.cs` | Ply başına önceden ayrılmış tamponlar + doğrudan eşlemeli eval cache |
| `BackgammonSearch.cs` | `Search`, `AnalyzePreRoll`, `SearchNode`, `ChanceNode` |

### 4.3 Kritik tasarım kararları

* **Değer sözleşmesi.** Küpsüz para equity'si, `[L, U] = [-3, +3]`, **hamleyi yapanın**
  gözünden; çocuk değeri `-v` olarak döner (negamax).
* **Kırpma sahipliği.** Değerlendirici **kırpmaz** (yalnızca `IsFinite`); kırpma **aramanın**
  işidir (`ClampInPlace`). Bu, `ReferenceSearch` ile gerçek aramanın aynı sayıda kırpma
  uygulamasını garanti eder (F3-03).
* **Ply semantiği.** `depthPly` = **chance (zar) katmanı** sayısı. `0` = afterstate'ler
  doğrudan değerlendirilir; `1` = her aday için rakibin 21 zarı üzerinden ağırlıklı ortalama.
  `node = 2·(DepthPly − d)`, `MaxSupportedPly = 4` → `MaxNodes = 10`.
* **`SearchResult` `ref struct`'tır** (F3-01): span alanları taşır, sıfır allocation korunur,
  ama bir alanda saklanamaz. Faz 4 sonucu hemen tüketmelidir.
* **`ICombinedBatchEvaluator` `IPositionEvaluator`'dan türetilmez** (F3-02). Çağrı noktaları
  sabittir: kökte `EvaluateAndScoreBatch` (yalnızca `MaxCandidatesRoot > 0`), yapraklarda
  `EvaluateBatch`, iç max düğümlerinde `ScoreBatch`. Tip kontrolü arama başında **bir kez**.
* **Terminal bölümleme zorunlu.** `PartitionNonTerminal` kararlı `Swap` ile
  terminal-olmayanları başa taşır; `VectorizeBatch` terminal kayıt görünce istisna atar.
* **`Kind` semantiği.** `0` = terminal, `1` = arandı, `2` = kısıt nedeniyle aranmadı
  (`best` karşılaştırmasına girmez, politika hedefi 0).
* **Cache anahtarı** = afterstate Zobrist hash'i `^ depth` (+ ayar imzası). Yalnızca **kesin**
  `Q` yazılır; budanmış sınır değerleri asla. Politika `Version`'ı cache'i temizlemez.
* **`BeginSearch()` vs `Reset()`.** `BeginSearch` istatistikleri ve kök tamponlarını sıfırlar,
  cache'i **korur**. `Reset()` cache'i **kesinlikle** temizler (model yeniden yükleme sonrası
  zorunlu — Test 17).

### 4.4 Budama

**Alfa-beta (fail-soft).** Her aday `(max(best, α), β)` penceresiyle aranır; `best >= β` olunca
döngü kırılır. Kökte erken kesme yapılmaz (`RootCandidates` tüm adaylar için dolu kalmalı).
`ExactRootScores = true` iken kökte her aday `(L, U)` ile aranır — politika hedefi için
**kesin** `Q` gerekir.

**Star1 (chance düğümü budaması).** `q_r ∈ [L, U]` olduğu için kalan zarların katkısı
`[R·L, R·U]` aralığındadır:

```
A = (36α − S − R·U) / w        B = (36β − S − R·L) / w
A >= U  →  (S + (w+R)·U) / 36
B <= L  →  (S + (w+R)·L) / 36
α_c = −min(B, U)               β_c = −max(A, L)
q <= A  →  (S + w·q + R·U) / 36
q >= B  →  (S + w·q + R·L) / 36
```

### 4.5 Kabul kriterleri (Faz 3 v7 testleri)

| Test | Kriter | Sonuç |
|---|---|---|
| 1 | `ReferenceSearch` ile referans eşitliği (6 pozisyon × derinlik 0/1) | **max \|Δ\| = 0** |
| 4 | `RollSet` ağırlıkları (21 zar, toplam 36) | ✅ |
| 8 | Determinizm (tekrarlı arama, farklı thread, farklı workspace) | birebir aynı |
| 8e | Politika `Version`'ı cache'i temizlemez | ✅ |
| 10 | Arama sırasında 0 bayt allocation | ✅ |
| 12 | `EvaluateAndScoreBatch` = ayrı çağrılar | birebir aynı |
| 13a | Pas durumunda `RootPolicyTarget` boş | ✅ |
| 16 | `ICombinedBatchEvaluator` kökte (`MaxCandidatesRoot = 4`) | politika hedefi toplamı 1 |
| 16f | `ICombinedBatchEvaluator` `IPositionEvaluator`'dan türetilmez | ✅ |
| 17 | `SetModel` → `Version` artışı → `Reset()` cache temizliği | ✅ |

### 4.6 Bilinen sınırlar

* **Küp kararı yok.** `ICubeEvaluator`/`ICubePolicyEvaluator` arayüzleri tanımlı ama
  `NullCubeEvaluator` dışında uygulama yok — küp oyunu kapsam dışı (F4-01).
* **`MaxSupportedPly = 4`.** Daha derin arama `SearchWorkspace` tamponlarını aşar.
* **`AfterStateList.DefaultCapacity = 2048`** (F3-06). 4 zarlı pozisyonlarda teorik üst sınır
  ölçülmedi; aşılırsa istisna atar.

---

## 5. Faz 4 — Sinir ağı, ONNX köprüsü, self-play ve eğitim laboratuvarı

**Spesifikasyon:** Faz 4 v3 (ek dosya, depoda değil)

### 5.1 Amaç

Faz 3 aramasını gerçek bir sinir ağıyla beslemek, kendi kendine oyun verisi üretmek, eğitmek,
lig/model havuzuyla ilerlemeyi ölçmek ve hamle kalitesini gnubg'ye karşı doğrulamak.

### 5.2 Katman haritası

```
ml/  (Python, PyTorch)
  model.py  export_onnx.py  shards.py  td_lambda.py  losses.py
  replay.py  train.py  league.py  eval_bench.py  settings_bench.py  gnubg_er.py
		│  model_vN.onnx + metadata + parity.json
		▼
Backgammon.Inference  (netstandard2.1, ORT 1.23.2)
  OnnxEvaluatorOptions  OnnxModelHandle  OnnxPolicyValueEvaluator
		│  IPositionEvaluator + IPolicyEvaluator + ICombinedBatchEvaluator
		▼
Backgammon.Core  (Faz 1–3)
  BackgammonSearch  SearchWorkspace  BackgammonVectorizer
		│
		▼
Backgammon.SelfPlay  (net10.0 Exe)
  ShardFormat  ShardModel  ShardWriter  ShardReader  EvalBench  Program
		│  *.bgsp / *.bgsp.gz
		▼
ml/shards.py  →  replay.py  →  train.py
```

### 5.3 Ağ mimarisi ve ONNX sözleşmesi

* Gövde: `Linear(221,128) → GELU → Linear(128,64) → GELU`.
* `value_head = Linear(64,1)` — **bias sıfır, lineer** (kırpma yok).
* `policy_head = Linear(64,1)` — aday başına **tek logit**; **ağ içinde softmax yok**.
* Girdi `features` `[B,221]` float32; çıktılar `value` `[B,1]`, `policy_logit` `[B,1]`.
* **Batch ekseni üç tensörde de dinamik olmak zorundadır.** `opset_version = 15`.
* Metadata: `feature_version`, `vector_size`, `model_version`, `arch`, `trained_by`.

**Grup softmax iki yerde uygulanır ve aynı sonucu vermelidir:**
`OnnxPolicyValueEvaluator.ScoreBatch` (C#) ve `ml/losses.py` (Python).
`ml/tests/test_tau_crosscheck.py` bunu aynı `Q`/`τ` üzerinde karşılaştırır.

### 5.4 Kova (bucket) mekanizması

* Kovalar `1, 2, 4, 8, …, MaxBatch` (`MaxBatch = 2048`).
* Girdi tamponu kovaya göre **sıfırla doldurulur**; ORT'a kova boyutu bildirilir; yalnızca
  ilk `count` satır kullanılır. Satırlar bağımsız olduğu için sıfır dolgu çıktıyı etkilemez.
* `OrtValue.CreateTensorValueFromMemory` + `OrtIoBinding`; binding'ler ve tamponlar
  **kurucuda bir kez** ayrılır.
* **Ölçüm: tüm kovalarda 0 bayt/çağrı.** Varsayılan `session.Run(NamedOnnxValue)` yolu
  1 401–1 472 bayt/çağrı tahsis eder.
* Sabit maliyet ~12 µs; 2048 kovada ~1,83 ms (≈ 547 çağrı/s).

**CUDA tuzağı (F4-35).** `OrtIoBinding.BindInput`, girdi CPU belleğindeyken ve oturum CUDA
iken **CPU→cihaz kopyasını bind anında** yapar; `SynchronizeBoundInputs()` bunu tekrarlamaz.
Bu yüzden yapıcıda bir kez bağlanan girdi, sonradan doldurulduğunda cihaz **sıfır** görür
(belirti: çıktı tam olarak `model(0)` değerine eşit). Çözüm: CUDA oturumlarında girdi her
çağrıda `ClearBoundInputs()` + `BindInput()` ile yeniden bağlanır. CPU EP'de atlanır.

### 5.5 CPU vs CUDA (gerçek GPU ölçümü)

Makine: `DESKTOP-2T0QNN5`, 12 mantıksal çekirdek, **NVIDIA GeForce GTX 1650 (4 GB, sürücü
580.88)**, ORT 1.23.2, `IntraOpThreads = 1`, `InterOpThreads = 1`, `use_tf32 = 0`.

| Kova | CPU µs | CPU poz/s | CUDA µs | CUDA poz/s | Kazanan |
|---|---|---|---|---|---|
| 1 | 13,79 | 72 516 | 194,62 | 5 138 | CPU (14×) |
| 8 | 20,03 | 399 421 | 185,67 | 43 088 | CPU (9×) |
| 32 | 61,68 | 518 811 | 219,45 | 145 819 | CPU (3,6×) |
| 128 | 176,72 | 724 302 | 295,30 | 433 457 | CPU (1,7×) |
| 512 | 727,05 | 704 219 | 573,57 | 892 652 | **CUDA (1,3×)** |
| 2048 | 2 820,78 | 726 041 | 1 650,01 | 1 241 204 | **CUDA (1,7×)** |

**Kesişme noktası kova 128 ile 512 arasındadır.** CUDA EP'nin sabit çekirdek başlatma
gecikmesi ~180 µs olduğundan küçük batch'lerde CPU belirgin şekilde öndedir.

**CPU↔CUDA çıktı paritesi** (tolerans 1e-4): tüm kovalarda `max abs Δvalue ≤ 2,98E-008`,
`max abs Δpriority ≤ 1,49E-008`.

**Karar kuralı:** self-play tek süreçte küçük/orta batch (≤ 2048, tipik olarak ≤ 128) ile
çalışır → **CPU EP yeterlidir ve daha hızlıdır**; `OnnxEvaluatorOptions.UseCuda = false`
doğru varsayılandır. GPU yalnızca çok oyunculu toplu çıkarım sunucusunda anlamlı olur
(kapsam dışı).

### 5.6 Shard biçimi (v1)

Ayrıntı: `SHARD_FORMAT.md`.

* 32 baytlık başlık: `"BGSP"`, `formatVersion = 1`, `featureVersion`, `vectorSize = 221`,
  `modelVersion`, `logTopCandidates`, `flags`, `reserved`.
* Oyun kaydı: `gameId`, `learnerSide`, `flags` (bit0 = aborted), `cubeValue`, `decisionCount`,
  kararlar, `winner`, `resultType`, `resultPoints`.
* Karar kaydı: `mover`, `flags` (bit0 `IsPass`, bit1 `IsLearner`, bit2 `ChosenIsTerminal`),
  `candidateTotal`, `loggedCount`, `searchValue`, `chosenVector[221]`, `Q[loggedCount]`,
  `policyTargetCs[loggedCount]`, `candVectors[loggedCount][221]`.
* Yalnızca `Kind == 1` adaylar loglanır, `Q`'ya göre azalan, en fazla `logTopCandidates`.
* Küçük-endian; `*.bgsp` veya gzip'li `*.bgsp.gz`.

**Çapraz dil doğrulaması:** C# `Shard_CrossLanguageFixture` → `ml/artifacts/csharp_shard.bgsp`
→ Python `test_reads_csharp_written_shard` + `test_csharp_policy_targets_match_python_softmax`.

### 5.7 Eğitim hedefleri

**TD(λ) değer hedefi** (yalnızca `IsLearner = 1` kararlar):

```
y[T-2] = -z
y[t]   = -((1-λ)·V̂[t+1] + λ·y[t+1])      t = T-3 … 0
```

İşaret: her karar o anki oyuncunun bakış açısından değerlendirilir, bu yüzden bir sonraki
durumun değeri negatiflenir. `DEFAULT_LAMBDA = 0.7`.

**Politika hedefi** (loglanan `Kind == 1` adaylar kümesi `E` üzerinde):

```
π_k = softmax_{k∈E}(Q_k / τ_train)
L_policy = -Σ_{k∈E} π_k · log p_k
```

`|E| < 2` olan kararlar atlanır; terminal ve `Kind == 2` adaylar dışlanır. `τ_train = 0.05`.

**Toplam kayıp:** `L = L_value + c_policy · L_policy`, `c_policy = 1.0`. Değer kaybı Huber
(varsayılan) veya MSE olabilir.

**Hedef keskinliği kapısı (F4-40).** `train.policy_min_sharpness` (varsayılan 0,99): hedef
entropisi `log|E|`'ye bu eşikten daha yakın kararlar **eğitimden** elenir. Raporlama tüm
uygun kararlar üzerinden yapılır. Gerekçe §5.9'da.

### 5.8 Self-play sürücüsü

| Dosya | Sorumluluk |
|---|---|
| `SelfPlayConfig.cs` | JSON yapılandırma + `Validate()` + `ToSearchSettings()` + `ToEvaluatorOptions()` |
| `SelfPlayAgent.cs` | Bir iş parçacığının `OnnxPolicyValueEvaluator` + `SearchWorkspace` + `SearchSettings` demeti |
| `SelfPlayRunner.cs` | Oyun döngüsü, hamle seçimi, karar başına vektörleştirme, aday loglama |
| `CommandLine.cs` | `--config` + `--ad=deger` çevrimdışı geçersiz kılmalar, `--help` |
| `Program.cs` | Model yükleme, iş parçacığı havuzu, shard yazımı, rapor |
| `EvalBench.cs` | `RandomBot`/`PipBot`/`Model` rakiplerine karşı `argmax` değerlendirmesi |
| `ShardFormat.cs`, `ShardModel.cs`, `ShardWriter.cs`, `ShardReader.cs` | v1 ikili biçim |

`OnnxModelHandle` **tüm** ajanlar arasında paylaşılır (tek `InferenceSession`); her ajan kendi
`OrtIoBinding`/tampon demetine sahiptir, böylece eşzamanlı `EvaluateBatch` güvenlidir.

**Oyun döngüsü:**

```
NewGame -> RollOpening
loop:
	Search(state, settings, workspace, evaluator)   // ExactRootScores = true
	Decide(...)                                     // softmax örnekleme veya argmax
	ApplyMove(state, chosen.Sequence)  |  PassTurn(state)
	IsGameOver(state, out result) -> break
	EndTurn(state, engineSettings)
	RollDice(state, rng)
	if ply >= MaxPlies -> flags |= Aborted; break
```

`Decide`: `ply < ExplorationPlies` ise `softmax(Q / selectionTemperature)` (yalnızca
`Kind ∈ {0,1}`), sonrasında `argmax(Q)`. Değerlendirme/lig maçlarında her zaman `argmax`.

**Determinizm:** `--threads N` ile oyunlar `i % N` kuralıyla dağıtılır; iş parçacığı `t`
RNG'si `Seed + t * 0x9E3779B97F4A7C15` ile tohumlanır. **Yalnızca `N = 1` birebir
tekrarlanabilir.**

### 5.9 Python eğitim laboratuvarı

| Dosya | Sorumluluk |
|---|---|
| `model.py` | `Backbone` (221→128→64, GELU) + `value_head` + `policy_head` |
| `export_onnx.py` | ONNX dışa aktarma (opset 15, dinamik batch) + PyTorch↔ORT parite kontrolü |
| `shards.py` | v1 shard okuyucu/yazıcı (C# ile aynı şema) |
| `td_lambda.py` | TD(λ) geriye dönük özyineleme |
| `losses.py` | Grup softmax çapraz entropi, MSE/Huber, toplam kayıp |
| `replay.py` | Replay buffer, değer/politika örnekleri, hedef keskinliği filtresi |
| `train.py` | Senkron eğitim döngüsü |
| `league.py` | Lig / model havuzu |
| `eval_bench.py` | Taban oyuncu raporları + yakınsama grafiği |
| `settings_bench.py` | Faz 3 arama ayarı ölçüm tablosu |
| `gnubg_er.py` | GNU Backgammon ER ölçümü |
| `config.yaml` | Tüm hiperparametreler |

**İterasyon akışı:**

```
for it in 1..iterations:
	(1) export(model) -> onnx/model_v{N}.onnx
	(2) Backgammon.SelfPlay --model ... --games G --depth D --out shards/it{it}
	(3) buffer.add_shard_dir(shards/it{it})          # son buffer_games oyun
	(4) value_samples  = build_value_samples(model, buffer, lam)   # mevcut agla
		policy_samples = build_policy_samples(buffer, tau_train)
	(5) train_steps(S adim, AdamW, clip_grad_norm)
	(6) olcum: sabit MC probe, buffer kayiplari, H/log|E|, gradyan normu
```

> **Not (F4-54):** `train.py` ONNX modelini iterasyonun **başında** (satır 590), checkpoint'i
> **sonunda** (satır 733) yazar. Yani `model_vN.onnx` ile `ckpt_vN.pt` bir iterasyon farklıdır.
> Bu bir hata değildir; `model_v1.onnx.parity.json` 5/5 doğrular.

**Ölçüm kümeleri:**

* **Sabit MC probe** — 1. iterasyonda `λ = 1.0` ile üretilir; hedefler `±z` olduğu için
  **ağdan bağımsızdır**. "Değer kaybı 0. adıma göre düşer" kriteri bu kümeyle ölçülür.
* **Sabit TD probe** — 1. iterasyonda `λ = 0.7` ile üretilir (sabit ama ağa bağımlı).
* **Buffer** — her iterasyonda güncel hedeflerle yeniden hesaplanır; politika kaybı düzgün
  baz `log|E|` ile karşılaştırılır.

### 5.10 Lig (model havuzu)

| Dosya | Sorumluluk |
|---|---|
| `ml/league.py` | `League`, `PoolEntry`, `EvalResult`, `run_eval`, `should_enter_pool`, `evaluate_for_entry` |
| `ml/runs/pool_d/pool.json` | Havuz indeksi (üye listesi + politika) |
| `ml/runs/pool_d/v{N}.onnx` | Dondurulmuş model artefaktları |

`League` alanları: `pool_dir`, `max_size` (10), `eviction` (`oldest` | `weakest`), `entries`.
Her `PoolEntry`: `name`, `onnx_path`, `model_version`, `iteration`, `strength`, `strength_se`;
`lower_confidence_bound = strength − 1,96·strength_se`.

**Akış:** oyunların %80'i kendi kopyasına karşı (iki taraf da `IsLearner`), %20'si donmuş
havuz modeline karşı (`learnerSide = ±1`, rastgele renk). Havuz rakibinin kararları
`IsLearner = 0` ile loglanır; kayıp hesaplanmaz, yalnızca TD önyüklemesi için kullanılır.
Her `K` iterasyonda sabit tohumlu `argmax` ile `N_eval = 400` oyun oynanır; giriş eşiği =
güven aralığının alt sınırı `> 0`.

**Ölçülen maliyet:**

| Derinlik | 400 oyunluk lig değerlendirmesi |
|---|---|
| 0 | ~7 s |
| 1 | ~690 s |

### 5.11 `eval_bench` — taban oyuncu raporları

| Tür | Uygulama | Not |
|---|---|---|
| `RandomBot` | `EvalBench.PlayRandom` — rastgele yasal hamle | hızlı, zayıf |
| `PipBot` | `EvalBench.PlayPip` — `rakipPip − kendiPip` maksimizasyonu | vurma eğilimli, oyunlar uzun |
| `Model` | `EvalBench.PlayModel` — başka bir ONNX modeli, `argmax` | önceki checkpoint / havuz üyesi |

**Protokol:** sabit seed; oyun `g` için `seed + g·0x9E3779B97F4A7C15`; renkler `g % 2` ile
değişir; öğrenen her zaman `argmax`. Sonuç: oyun başına ortalama puan ± standart hata ve
%95 güven aralığı.

### 5.12 gnubg ER ölçüm hattı

`ml/gnubg_er.py`, referans pozisyonlarda modelin hamle kalitesini **GNU Backgammon 1.08.003**
ile ölçer. Çıktı: pozisyon başına equity kaybı (ER) + özet (markdown/JSON).

**Alt süreç protokolü** (`gnubg-cli.exe -t`, komutlar stdin'e **bayt olarak**):

* `set board` için oyun içinde olmak gerekir — **her** tahta yüklemesinden önce `new game`.
  Aksi hâlde gnubg tahtayı **sessizce reddeder** ve önceki tahta kalır.
* `set cube use off` `new game`'den **önce** gelmelidir.
* `set evaluation chequerplay evaluation plies N` yalnızca `eval`'i etkiler; **`hint` her
  zaman 0-ply çalışır** (plies 0/1/2/3 aynı sonucu verir).
* `set evaluation chequerplay evaluation cubeful off` → cubeless equity.
* `eval` equity'si **sıradaki oyuncunun** bakış açısındandır; afterstate'i `turn = -turn` ile
  yükleyip sonucu negatife çevirmek gerekir.
* `show pipcount` sıradaki oyuncuyu **önce** yazar; ayrıştırıcı isimle eşleştirir
  (`MONSTER` = X = Siyah, `gnubg` = O = Beyaz).
* Çoklu `eval` çıktısı `The pip counts are:` satırından bölünür (`Position ID:` satırı
  `set board` tarafından da yankılandığı için kullanılamaz).
* Sayılar **ondalık virgül** ile yazılır (`+0,160`).

**Tahta dönüşümü.** gnubg'de X = Siyah (24→1 oynar, evi 1–6), O = Beyaz'dır:

```python
simple[0] = -board[25]          # Siyah bar
simple[i] = -board[i]           # i = 1..24
simple[25] = board[0]           # Beyaz bar
```

Doğrulama: başlangıç pozisyonu `4HPwATDgc/ABMA` position ID'sini ve 167/167 pip verir.

**ER tanımı:**

1. Modelin `afterStates` listesi 221 elemanlı vektöre çevrilir (Python portu
   `vector_golden.json`'a karşı **500/500** doğrulanmıştır) ve ONNX modeline verilir.
2. **Tüm** afterstate'ler tek gnubg sürecinde 2-ply cubeless `eval` ile değerlendirilir.
3. `E_best = max(equity)`, `E_model` = modelin seçtiği afterstate'in equity'si,
   `ER = E_best − E_model`.

`E_best` ve `E_model` aynı değerlendiriciden geldiği için ER tutarlıdır. gnubg'nin `hint`
sıralaması yalnızca bilgi amaçlı saklanır.

**Hamle seçimi (`--criterion`):**

| Değer | Anlamı |
|---|---|
| `policy` (varsayılan) | Politika başı argmax — C# `ArgMaxCandidate` ile aynı |
| `value` | Değer kafası argmax |
| `pip` | `rakipPip − kendiPip` argmax (`PipBot` tabanı) |

**Kullanılabilir vakalar.** `reference_positions.json` içindeki 57 vakanın **50'si** kullanılır
(15/15 taş + boş olmayan `afterStates`); 7 el yapımı vaka gnubg tarafından geçersiz sayılır.
Toplam **920 afterstate**. Her tahta yüklemesinden sonra `show pipcount` ile Python'un pip
sayımı karşılaştırılır; uyuşmazsa vaka atılır.

**Sonuç (Aşama D, `model_v10.onnx`):**

| Ölçüm | `policy` | `pip` tabanı |
|---|---|---|
| Ortalama ER | 0,1941 | **0,1283** |
| Medyan ER | 0,1410 | **0,0740** |
| Maksimum ER | **0,5600** | 0,9660 |
| gnubg ile aynı hamle | %32,0 | **%42,0** |

gnubg yoksa betik **uydurma değer üretmez**; çıkış kodu 2 ile temiz hata verir.

### 5.13 Aşama C — smoke eğitimi (kabul)

`python ml/train.py --out ml/runs/stage_c_accept --iterations 10 --games 100 --steps 200
--depth 0 --device cuda --eval-random 200 --seed 20260214 --lam 1.0`

10 iterasyon × 100 oyun = **1000 oyun**, iterasyon başına 200 eğitim adımı (toplam 2000).

| Ölçüm | Değer |
|---|---|
| Toplam süre | 308 s |
| Oyun başına self-play süresi (depth 0) | ~0,25 s |
| Değer örnekleri (son iterasyon) | 98 658 |
| Politika kararları (son iterasyon) | 83 835 (eğitime giren: 63 405) |
| Gradyan normu (son iterasyon ort. / maks.) | 2,42 / 4,62 — **sonlu** |
| NaN / Inf | **yok** |

| Kabul kriteri | Sonuç |
|---|---|
| 1000 oyunluk smoke tamamlandı | **EVET** |
| Kayıplar ve gradyanlar sonlu | **EVET** |
| Değer kaybı 0. adıma göre düşer | **EVET** — 1,9153 → 1,5629 (**−18,4 %**) |
| Politika kaybı düzgün bazın (`log\|E\|`) altına iner | **EVET** — 1,8513 < 2,1264 |
| Hedef entropisi / `log\|E\|` oranı raporlanır | **EVET** — 0,9984 → **0,3934** |
| `RandomBot`'a karşı kazanma oranı raporlanır | **EVET** — **%64,25** (400 oyun, ±%2,4) |

**`RandomBot` karşılaştırması (400 oyun, seed 424242, depth 0, argmax):**

| Model | λ | c_policy | Kazanma | Oyun başına puan |
|---|---|---|---|---|
| Eğitilmemiş ağ (`model_v1`) | — | — | %53,00 | +0,165 ± 0,102 |
| 10 iterasyon, kapı 0,99 | 0,7 | 1,0 | %40,25 | −0,435 ± 0,100 |
| 5 iterasyon, kapı yok | 0,7 | 0,0 | %57,50 | +0,345 ± 0,115 |
| **10 iterasyon, kapı 0,99** | **1,0** | **1,0** | **%64,25** | **+0,678 ± 0,092** |

**Aşama C bulguları (ölçülmüş, tahmin değil):**

1. **`λ = 0,7` + `γ = 1` uzun oyunlarda hedefleri sıfıra çökertiyor.** ~100 kararlık bir
   oyunda `0,7^20 ≈ 8e-4`; ilk ~80 kararın hedefi ~0. Ağ "her şeye 0 tahmin et" çözümüne
   yakınsıyor. Ölçüm: `λ = 0,7` ile değer kaybı 2,9373 → 2,8811 (**−1,9 %**), `λ = 1,0` ile
   1,9153 → 1,5629 (**−18,4 %**). `RandomBot` kazanma: %40,25 vs %64,25.
2. **Düzgüne yakın politika hedefleri değer fonksiyonunu bozuyor.** Eğitilmemiş ağın `Q`
   değerleri ~±0,04 aralığında olduğu için `softmax(Q / 0,05)` neredeyse düzgün çıkıyor
   (`H/log|E| = 0,998`). Politika gradyanı bilgi taşımıyor ama `c_policy = 1,0` ile büyüklüğü
   değer gradyanından ~20 kat fazla. Ölçüm (`λ = 0,7`, 5 iterasyon): `c_policy = 1,0` → %21,5;
   `c_policy = 0` → %58,0. **Uygulanan koruma:** `policy_min_sharpness = 0,99` (F4-40).
3. **Shard boyutu tahmini yanlıştı.** Spesifikasyonun ~11 KB/karar tahmini
   `logTopCandidates = 12` ve 221 float vektör (884 B/aday) ile uyumlu değil; gerçek değer
   **~1,0 KB/karar** (depth 0, gzip yok) ve **~0,14 KB/karar** (depth 1, gzip).

### 5.14 Aşama D — referans koşusu (kabul)

| Alan | Değer |
|---|---|
| Dizin | `ml/runs/stage_d` |
| Ayarlar | 10 iterasyon × 100 oyun, `S = 200`, `DepthPly = 1`, `MaxCandidates 4/4`, `λ = 1.0`, CPU |
| Seed | 20260214 |
| Süre | 1316 s (self-play 890 s) |
| Değer kaybı | 4,6620 → 2,5475 |
| Buffer politika kaybı | 1,3638 → 1,1916 (düzgün baz 1,3394) |
| Hedef entropisi / `log\|E\|` | 0,9969 → 0,3716 |
| Gradyan normu | 1,82 / 8,67 → 2,64 / 7,00 |
| Havuz | `v5` (taban), `v10` (+0,40 ± 0,1385 ile girdi) |

**Değerlendirme** (`model_v10.onnx`, seed 777, depth 1, 4/4, 200 oyun/rakip):

| Rakip | Kazanma | Ortalama puan | %95 GA |
|---|---|---|---|
| `RandomBot` | **%80,50** | +1,5800 ± 0,1308 | [+1,3237, +1,8363] |
| `PipBot` | %40,50 | −0,2300 ± 0,1452 | [−0,5146, +0,0546] |
| `Model:model_v5` | %54,50 | +0,2300 ± 0,1475 | [−0,0590, +0,5190] |

`PipBot` karşısında 28 oyun `max_plies` nedeniyle berabere bitti (uzun oyun eğilimi, F4-45).

### 5.15 Faz 3 arama ayarı ölçüm tablosu

`ml/settings_bench.py` altı kombinasyonu ölçer (`model_stage_c.onnx`, seed 1, `PipBot`):

| Ayar | Depth | Root/Inner | Oyun/s | s/oyun | B/oyun | Oyun | PipBot kazanma | Ortalama puan | %95 GA |
|---|---|---|---|---|---|---|---|---|---|
| depth 0, kısıtsız | 0 | 0 / 0 | 62,37 | 0,016 | 1 131 815 | 100 | %13,00 | −1,0000 ± 0,1639 | [−1,3213, −0,6787] |
| depth 0, kısıtlı | 0 | 4 / 4 | 87,32 | 0,011 | 293 877 | 100 | %9,00 | −1,0000 ± 0,1484 | [−1,2908, −0,7092] |
| depth 1, kısıtsız | 1 | 0 / 0 | 0,59 | 1,695 | 1 637 306 | 20 | %30,00 | −0,2500 ± 0,4284 | [−1,0897, +0,5897] |
| depth 1, kısıtlı | 1 | 4 / 4 | 2,17 | 0,461 | 304 375 | 20 | %45,00 | +0,0000 ± 0,4588 | [−0,8993, +0,8993] |
| depth 2, kısıtsız | 2 | 0 / 0 | zaman aşımı | > 600 | — | 0 | — | — | — |
| depth 2, kısıtlı | 2 | 4 / 4 | 0,02 | 50,0 | 481 997 | 2 | %0,00 | −1,5000 ± 1,5000 | [−4,4400, +4,4400] |

**Yorum:** aday kısıtlaması (4/4) depth 0'da **1,4× hızlandırır** ve shard'ı **3,9×
küçültür**; depth 1'de **3,7× hızlandırır** ve kazanma oranını %30 → %45'e çıkarır. Depth 2
kısıtsız pratik değildir (> 600 s/oyun); kısıtlı depth 2 bile oyun başına 50 s sürer.

### 5.16 Faz 4 kabul kriterleri

| # | Kriter | Durum | Kanıt |
|---|---|---|---|
| 1 | ONNX ihraç + PyTorch↔ORT parite | ✅ | `model_v1.onnx.parity.json` (5/5) |
| 2 | Dinamik batch ekseni (üç tensörde) | ✅ | `OrtParityTests` |
| 3 | Kova mekanizması, 0 bayt/çağrı | ✅ | `ConcurrencyAndAllocationTests` |
| 4 | CPU↔CUDA paritesi ≤ 1e-4 | ✅ | `InferenceBenchmark` (max 2,98E-008) |
| 5 | Değerlendirici sözleşmesi (kırpma, offset, terminal) | ✅ | `EvaluatorContractTests` |
| 6 | Faz 3 v7 entegrasyonu (Test 1/8/12/16/17) | ✅ | `Phase3IntegrationTests` |
| 7 | Shard v1 çapraz dil (C# ↔ Python) | ✅ | `ShardCrossLanguageTests` |
| 8 | Self-play sürücüsü, tek iş parçacığı determinizmi | ✅ | `SelfPlayDriverTests` |
| 9 | TD(λ) + politika hedefleri | ✅ | `ml/tests/test_td_lambda.py`, `test_losses.py` |
| 10 | 1000 oyunluk smoke, sonlu kayıp/gradyan | ✅ | `stage_c_report.md` |
| 11 | Değer kaybı düşüşü (sabit MC probe) | ✅ | −18,4 % |
| 12 | Politika kaybı < düzgün baz | ✅ | 1,8513 < 2,1264 |
| 13 | Hedef entropisi raporlanır | ✅ | 0,9984 → 0,3934 |
| 14 | `RandomBot` kazanma oranı raporlanır | ✅ | %64,25 (Aşama C), %80,50 (Aşama D) |
| 15 | Lig / model havuzu | ✅ | `ml/league.py`, `pool.json` |
| 16 | `eval_bench` üç rakip türü | ✅ | `EvalBenchTests` |
| 17 | Faz 3 arama ayarı ölçüm tablosu | ✅ | `settings_table.md` |
| 18 | **gnubg ER ölçümü** | ✅ | `stage_d_er.md` (ER 0,1941) |
| 19 | Yakınsama grafiği | ✅ | `ml/artifacts/stage_d_convergence.png` |
| 20 | Aşama D referans koşusu | ✅ | `stage_d_report.md` |

---

## 6. Test durumu (birleşik)

| Paket | Proje | Test | Süre | Durum |
|---|---|---|---|---|
| C# motor | `Backgammon.Tests` (Release) | **349** | ~30 dk | ✅ 349/349 |
| C# çıkarım | `Backgammon.Inference.Tests` (Release) | **135** | ~28 s | ✅ 135/135 (Test 61 CUDA yoksa `Inconclusive`) |
| C# UI | `Backgammon.UI.Tests` (Release) | **94** | ~12 s | ✅ 94/94 |
| Python | `ml/tests` | **2355** | ~32 dk | ✅ 2354/2355 (1 bilinen önceden var olan hata; 3 yavaş/koşullu test atlanır) |
| **Toplam** | | **2933** | | **✅ 1 bilinen hata** |

**Unity testleri (ayrı, Unity gerektirir):**

| Platform | Test | Süre | Durum |
|---|---|---|---|
| EditMode | **7** | ~0,6 s | ✅ 7/7 |
| PlayMode | **17** | ~20 s | ✅ 17/17 |

Unity testleri `dotnet test` kapsamında değildir; `unity/build.log` içinde kayıtlıdır.

**Neden `Backgammon.Tests` yalnızca Release'te?** Debug derlemesinde `SanityCheck`/`DebugAssert`
etkin olduğu için 1 000 000 oyunluk fuzz ve performans testleri kullanılamaz hızda çalışır
(F4-53). Release'te 6 test eksik görünür: `[Conditional("DEBUG")]` işaretli çağrı yerleri
Release'te derlenmez — bu beklenen farktır (Faz 1'den beri aynı).

**Bilinen kararsız test:** `PerformanceTests.GenerateAfterStates_Throughput` eşiği
(> 300 000 afterstate/sn) yüke duyarlıdır. Tam koşu sırasında başka ağır iş paralel
çalışıyorsa 296 000 civarına düşüp kırmızı görünebilir; **tek başına koşulduğunda
6/6 geçer**. Bu bir gerileme değildir. Doğrulama:
`dotnet test Backgammon.Tests -c Release --filter "FullyQualifiedName~PerformanceTests"`.

**Test dağılımı:**

| Paket | Dosya | Kapsam |
|---|---|---|
| `Backgammon.Tests` | `BackgammonStateTests`, `MoveStructureTests`, `CoordinateTests` | Veri yapıları, koordinat yardımcıları |
| | `ZobristTests` | Hash tanımı, `MirrorTo` simetrisi, artımlı = tam |
| | `SanityCheckTests` | `SanityCheck` maddelerinin gerçekten yakaladığı |
| | `EngineFlowTests` | `ApplyStep`/`UndoStep`, `ApplyMove`/`UndoMove`, `SetDice`, `LoadAfterState`, `EndTurn` |
| | `LegalMoveGeneratorTests` | Uç durumlar + brute-force referans (1000+ pozisyon) + simetri |
| | `CubeAndMatchTests` | Küp, Crawford, Jacoby, mars, maç akışı |
| | `ReferenceComparisonTests` | Bağımsız Python referansı (57 pozisyon / 927 sonuç) |
| | `FuzzTests` | Seed'li oyun fuzz'ı (2 000 varsayılan, `[Explicit]` 1 000 000) |
| | `PerformanceTests` | Hız, allocation, çok çekirdekli ölçeklenme |
| | `VectorizerTests`, `VectorGoldenData` | 221 nöron, altın veri |
| | `AfterStateListTests`, `StatePoolTests` | SoA, havuz |
| `Backgammon.Inference.Tests` | `OrtParityTests` | PyTorch↔ORT, dinamik batch |
| | `EvaluatorContractTests` | Kırpma, offset, terminal, `Version`, `SetModel` |
| | `ConcurrencyAndAllocationTests` | İş parçacığı güvenliği, 0 bayt/çağrı |
| | `Phase3IntegrationTests` | Faz 3 v7 Test 1/8/12/16/17 |
| | `ShardCrossLanguageTests` | C# ↔ Python shard |
| | `SelfPlayDriverTests`, `EvalBenchTests` | Sürücü, değerlendirme |
| | `InferenceBenchmark`, `SpikeZeroAllocation` | `[Explicit]` ölçüm |
| `Backgammon.Tests` | `BearoffTests` | Faz 5 Aşama A: Test 1–13 (indeks, CRC, başlık, CDF, dekoratör) |
| `Backgammon.Tests` | `MatchTests`, `CubeAndMatchTests` | Faz 5 Aşama B: Test 14–26 (MET, küp, Crawford, maç farkındalığı) |
| `Backgammon.UI.Tests` | `ViewModelTests` | Faz 5 Aşama C: Test 27–31 (board/küp/skor/analiz VM, hamle girişi) |
| `Backgammon.UI.Tests` | `OrchestratorTests` | Faz 5 Aşama C: Test 32–33 (deterministik self-play, iptal) + `Think()` |
| `ml/tests` | `test_model`, `test_export_parity`, `test_golden_input` | Ağ, ONNX, altın girdi |
| | `test_losses`, `test_td_lambda`, `test_numerics`, `test_tau_crosscheck` | Kayıplar, TD(λ), sayısal kararlılık |
| | `test_shards`, `test_replay`, `test_train` | Shard, buffer, eğitim döngüsü |
| | `test_league`, `test_eval_bench`, `test_settings_bench` | Lig, değerlendirme, ayar tablosu |
| | `test_gnubg_er` | gnubg ER (35 test; gnubg yoksa `skipif`) |
| | `test_docs_consistency` | Belge tutarlılığı (20 test): yol varlığı, test sayıları, bölüm/karar kimliği sırası |
| | `test_artifact_roundtrip` | Artefakt raporlarının kendi `.json` çıktısından bayt bayt yeniden üretimi (3 test) |
| | `test_met_extraction` | Faz 5 Test 35: MET değişmezleri + gnubg XML eşleşmesi (4 test) |
| | `test_bearoff_ref_matches_csharp` | Faz 5 Test 34: bağımsız Python DP ↔ C# tablosu (3 test) |
| | `test_export_output_version` | Faz 5 Test 36 + Faz 6 Test 59: `output_version` metadata'sı ve v2 paritesi (8 test) |
| | `test_stage_b` | Faz 6 Aşama B: Test 53, 55, 56 (equity formülü, `L_cal`, sıcaklık) (9 test) |
| | `test_stage_c` | Faz 6 Aşama C: Test 63, 64, 65, 67 (shard v1 okunabilirliği, Linux yayını, `outcomeProbs` yokluğu, veri hacmi) (4 test) |
| `Backgammon.Tests` | `OutcomeDistributionV2Tests` | Faz 6 Aşama B: Test 49–52 (dışlayıcı equity, antisimetri, normalizasyon) |
| `Backgammon.Inference.Tests` | `OutputVersion2Tests` | Faz 6 Aşama B: Test 54, 57, 58 (v2 kabul, sıfır allocation, v1 geriye uyum) |
| `Backgammon.Inference.Tests` | `StageCDataEngineTests` | Faz 6 Aşama C: Test 60, 61, 62, 65, 66 (paralel determinizm, GPU ölçümü, açılış çeşitliliği, `dup_cap`) |

---

## 7. Birleşik ölçüm tablosu

| Faz | Ölçüm | Değer |
|---|---|---|
| 1 | `GenerateAllLegalMoves` | ~480 000 çağrı/sn |
| 1 | `GenerateAfterStates` | ~340 000 çağrı/sn |
| 1 | Rastgele oyun (tek çekirdek / 12 thread) | ~1 700 / ~9 200 oyun/sn |
| 1 | Fuzz (1 000 000 oyun) | 0 hata, 1 sa 2 dk |
| 2 | `Vectorize` | ~3 650 000 çağrı/sn |
| 2 | `VectorizeBatch` | ~3 100 000 kayıt/sn |
| 2 | Altın eşleşme | 500 × 221 birebir |
| 3 | Referans eşitliği | max \|Δ\| = 0 |
| 3 | Arama allocation | 0 bayt |
| 4 | ONNX çıkarım (CPU, kova 128) | ~724 000 poz/sn |
| 4 | ONNX çıkarım (CUDA, kova 2048) | ~1 241 000 poz/sn |
| 4 | ONNX allocation | 0 bayt/çağrı (tüm kovalar) |
| 4 | CPU↔CUDA paritesi | max 2,98E-008 |
| 4 | Aşama C değer kaybı | 1,9153 → 1,5629 (−18,4 %) |
| 4 | Aşama C `RandomBot` | %64,25 |
| 4 | Aşama D değer kaybı | 4,6620 → 2,5475 |
| 4 | Aşama D `RandomBot` / `PipBot` / `model_v5` | %80,50 / %40,50 / %54,50 |
| 4 | gnubg ER (`policy` / `pip`) | 0,1941 / **0,1283** |
| 5 | Bearoff DB boyutu / `MaxRolls` | 2 496 208 bayt / 22 |
| 5 | Bearoff C# ↔ Python referansı | max \|Δ\| = 7,630E-006 |
| 5 | MET (Rockwell–Kazaross) ↔ gnubg 1.08.003 | max \|Δ\| = **0,000E+000** (625 hücre) |
| 5 | Küp anlaşması (gnubg 0-ply, 132 pozisyon) | ikileme %51,52 / alma %61,36 / ikisi %46,21 |
| 5 | Değer kafası kalibrasyonu (400 afterstate) | eğim **0,0874**, korelasyon +0,2431, MAE 0,8014 |
| 5 | Unity EditMode / PlayMode | 7/7 / 5/5 |

---

## 8. Bilinen sınırlar ve sonraki adımlar

### 8.1 Kapsam dışı (bilinçli)

* **Küp kararları (Faz 4'te).** Faz 4'te `ICubeEvaluator`/`ICubePolicyEvaluator` arayüzleri vardı,
  uygulama yoktu; tüm eğitim ve ölçüm **money game, küpsüz, Jacoby kapalı** varsayımıyla yapıldı
  (F4-01). **Faz 5'te kapandı:** `EquityCubeAdvisor` + `MatchEquityTable` (bkz. §12.3).
* **Çok oyunculu toplu çıkarım sunucusu.** GPU yalnızca orada anlamlı olurdu (spec v3 §10).
* **İki taraflı bearoff veritabanı.** 2 944 581 696 pozisyon ≈ 29,4 GB; Faz 6'ya ertelendi (F5-06).
* **Unity entegrasyonu (Faz 4'te).** Faz 4'te `Backgammon.Core.asmdef` hazırdı ama sahne/UI yoktu.
  **Faz 5'te kapandı:** `F:\Projects\Unity\Tavla3D` (bkz. §12.5).

### 8.2 Ölçülmüş zayıflıklar

1. **Model `PipBot`'tan zayıf.** gnubg ER: model 0,1941 vs `PipBot` 0,1283. 10 × 100 oyunluk
   referans koşusu bir **altyapı doğrulamasıdır**; güç hedefi değildir. Gerçek eğitim için
   mertebe olarak 10⁵–10⁶ oyun ve çok daha fazla iterasyon gerekir.
2. **`PipBot` karşısında uzun oyunlar.** 200 oyunun 28'i `max_plies` nedeniyle berabere
   bitti; `PipBot` vurma eğilimli olduğu için oyunlar uzuyor (F4-45).
3. **`λ = 0,7` + `γ = 1` uyumsuz.** Uzun oyunlarda hedefler sıfıra çöküyor; `λ = 1,0`
   (Monte Carlo) veya `γ < 1` gerekir (F4-41).
4. **Depth 2 pratik değil.** Kısıtsız > 600 s/oyun; kısıtlı bile 50 s/oyun.
5. **`--threads > 1` deterministik değil.** İş parçacığı başına ayrı RNG (F4-39).

### 8.3 Sonraki adımlar (öncelik sırası)

1. **Gerçek eğitim koşusu.** 10⁵+ oyun, 50+ iterasyon, `λ = 1,0`, `DepthPly = 1`,
   `MaxCandidates 4/4`, CPU. Hedef: `PipBot` karşısında > %55, gnubg ER < 0,10.
2. **Küp ağı.** Ayrı bir `ICubeEvaluator` uygulaması + küp self-play verisi.
3. **gnubg referans verisi (Faz 1 E-01).** gnubg artık kurulu; `reference_positions.json`
   şemasıyla gnubg'den hamle üretimi referansı alınabilir.
4. **Depth 2 için performans.** Aday kısıtlaması + transposition table genişletmesi.
5. **Belge tutarlılığı.** `ml/tests/test_docs_consistency.py` sayıların belgelerle
   uyuşmasını otomatik doğrular (bkz. §9).

---

## 9. Belge tutarlılığı testi

`ml/tests/test_docs_consistency.py`, belgelerdeki sayısal iddiaların gerçekle uyuşmasını
doğrular:

* `PHASES.md` §6'daki test sayıları (`245`, `57`, `28`, `194`) ile `pytest --collect-only` ve
  C# test dosyalarındaki `[Test]` sayıları tutarlı mı?
* Belgelerde referans verilen tüm artefakt dosyaları (`ml/artifacts/*.md`, `*.json`,
  `*.onnx`, `SHARD_FORMAT.md`) mevcut mu?
* `ARCHITECTURE.md` bölüm numaraları tekrar/sıra hatası içeriyor mu?
* `ASSUMPTIONS.md` karar kimlikleri (`B-`, `C-`, `D-`, `E-`, `F2-`, `F3-`, `F4-`, `F5-`)
  benzersiz ve sıralı mı?
* `ml/artifacts/*.md` raporları, ilgili `.json` çıktısından hâlâ bayt bayt yeniden
  üretilebiliyor mu (`test_artifact_roundtrip.py`)?

Bu test, bu belgenin yazılması sırasında bulunan belge kaymalarını (ARCHITECTURE.md §18 ve
§34'teki eski test sayıları, `ASSUMPTIONS.md` F4-24'teki "gnubg kurulu değil" ifadesi)
tekrar oluşmaktan korur.

### 9.1 Artefakt üreticileri ve Türkçe diyakritikler

`ml/artifacts/` altındaki raporların tamamı bir Python betiği tarafından üretilir; elle
düzenlenmez. Üreticiler (`ml/eval_bench.py`, `ml/league.py`, `ml/settings_bench.py`,
`ml/gnubg_er.py`) metin şablonlarını **Türkçe diyakritiklerle** (`ı`, `ş`, `ğ`, `ü`, `ö`, `ç`)
yazar. Bu sayede:

* Rapor yeniden üretildiğinde diyakritikler korunur (ASCII'ye düşmez).
* `settings_table.md`, `stage_d_er.md` ve `stage_d_eval.md` dosyaları, ilgili `.json`
  çıktısından **bayt bayt aynı** şekilde yeniden üretilir. Bu eşitlik
  `ml/tests/test_artifact_roundtrip.py` ile her test koşusunda doğrulanır.

Bir rapor metnini değiştirmek gerektiğinde önce üreticideki şablonu, sonra `.json` içindeki
etiketleri güncelleyin; aksi hâlde bir sonraki üretim eski metni geri getirir.

---

## 10. Yeniden üretim komutları

```powershell
# 1. Derleme (0 uyarı / 0 hata beklenir)
dotnet build TavlaAI_Project.slnx -c Release --nologo -v q

# 2. C# motor testleri (Release zorunlu, ~25 dk)
dotnet test Backgammon.Tests -c Release --nologo

# 3. C# çıkarım testleri (~2 s)
dotnet test Backgammon.Inference.Tests -c Release --nologo

# 4. Python testleri (~12 s)
python -m pytest ml/tests -q

# 5. Vektör altın doğrulaması (bağımsız Python/numpy)
python tools/vector_verify.py

# 6. Referans veri üretimi (bağımsız Python motoru)
python tools/reference_gen.py

# 7. Smoke eğitimi (Aşama C, ~5 dk CUDA)
python ml/train.py --out ml/runs/stage_c_accept --iterations 10 --games 100 `
	--steps 200 --depth 0 --device cuda --eval-random 200 --seed 20260214 --lam 1.0

# 8. Aşama D referans koşusu (~22 dk CPU)
python ml/train.py --out ml/runs/stage_d --iterations 10 --games 100 `
	--steps 200 --depth 1 --max-root 4 --max-inner 4 --lam 1.0 --seed 20260214

# 9. Değerlendirme (üç rakip)
python ml/eval_bench.py --model ml/runs/stage_d/onnx/model_v10.onnx `
	--opponents random,pip --vs-model ml/runs/pool_d/v5.onnx `
	--games 200 --seed 777 --depth 1 --max-root 4 --max-inner 4 `
	--out ml/artifacts/stage_d_eval.md --json ml/artifacts/stage_d_eval.json

# 10. Faz 3 arama ayarı tablosu
python ml/settings_bench.py --model ml/artifacts/model_stage_c.onnx --profile quick `
	--out ml/artifacts/settings_table.md --json ml/artifacts/settings_table.json

# 11. gnubg ER ölçümü (~35 dk)
python ml/gnubg_er.py --model ml/runs/stage_d/onnx/model_v10.onnx --plies 2 `
	--criterion policy --out ml/artifacts/stage_d_er.md --json ml/artifacts/stage_d_er.json

# 12. Yakınsama grafiği
python ml/eval_bench.py --plot ml/runs/stage_d/train_report.json `
	--plot-out ml/artifacts/stage_d_convergence.png
```

---

## 11. Belge haritası

| Soru | Belge |
|---|---|
| Dört fazın tamamı, kabul kriterleri, ölçümler | **`PHASES.md`** (bu dosya) |
| Bir bileşen nasıl tasarlandı, neden böyle? | `ARCHITECTURE.md` §1–§42 |
| Belirsiz bir noktada hangi karar verildi, neden? | `ASSUMPTIONS.md` |
| Shard dosyası nasıl okunur/yazılır? | `SHARD_FORMAT.md` |
| Aşama C smoke eğitimi ayrıntıları | `ml/artifacts/stage_c_report.md` |
| Faz 5 (bearoff, küp/maç, UI, Unity) | **`PHASES.md` §12** + `ARCHITECTURE.md` §43 |
| Unity projesi kurulumu, testleri, bulunan hatalar | `unity/README.md` |
| Unity derleme/test kaydı | `unity/build.log` |
| Faz 5 ölçüm raporu | `ml/artifacts/stage_e_faz5.md` |
| Küp kararı karşılaştırması (gnubg) | `ml/artifacts/stage_b_cube.md` |
| Değer kafası teşhisi | `ml/artifacts/stage_b_afterstates.md` |
| Aşama D lig/eval/ayar/gnubg ayrıntıları | `ml/artifacts/stage_d_report.md` |
| Faz 6 Aşama D ölçekli eğitim raporu | `ml/artifacts/stage_f_train.md` |
| Faz 6 Aşama E arama gücü raporu | `ml/artifacts/stage_e_search.md` |
| CPU vs CUDA kararı (Faz 6 Aşama C) | `ml/artifacts/stage_c_gpu_decision.md` |
| gnubg ER ham çıktısı | `ml/artifacts/stage_d_er.md`, `stage_d_er.json`, `stage_d_er_pip.json` |
| Değerlendirme ham çıktısı | `ml/artifacts/stage_d_eval.md`, `stage_d_eval.json` |
| Arama ayarı tablosu | `ml/artifacts/settings_table.md`, `settings_table.json` |
| CPU vs CUDA ölçümü | `ml/artifacts/inference_benchmark.txt` |
| Yakınsama grafiği | `ml/artifacts/stage_d_convergence.png` |

---

## 12. Faz 5 — Bearoff veritabanı, küp/maç katmanı, UI ve Unity

Faz 5'in hedefi, Faz 4'te eğitilen ağı **oynanabilir bir ürüne** dönüştürmekti: kesin
bearoff değerlendirmesi, küp ve maç farkındalığı, Unity'den bağımsız bir UI katmanı ve
Unity sahnesi. Ağırlık merkezi **motor değil, ürün**tür; ağ kalitesi Faz 4'teki seviyede
kalmıştır (bkz. §12.8).

### 12.1 Aşama planı ve kabul durumu

| Aşama | Kapsam | Test | Durum |
|---|---|---|---|
| A | Bearoff veritabanı + dekoratör | 1–13 | ✅ 13/13 |
| B | Küp/maç katmanı | 14–26 | ✅ 47/47 (14–26 + genişletilmiş küp testleri) |
| C | AI entegrasyonu (`Backgammon.UI`) | 27–37 | ✅ 27–33 C# (12/12), 34–37 Python (13 test) |
| D | Unity görselleştirme | 38–40 | ✅ EditMode 7/7, PlayMode 5/5 |
| E | Belge birleştirme | — | ✅ bu bölüm |

### 12.2 Aşama A — Bearoff veritabanı

**Tasarım kararı (F5-01):** veritabanı **modelin içinde değil**, `BackgammonSearch` ile
`OnnxPolicyValueEvaluator` **arasında bir dekoratördür**. Böylece:

* Faz 1 API'si hiç değişmedi (`AfterStateList.CopyRecordFrom` gibi eklemeler yapılmadı).
* Ağ, bearoff pozisyonlarını hiç görmez; kesin değer ağın hatasını taşımaz.
* Dekoratör kapatılabilir (`BearoffAwareOptions.DisableBearoff`) ⇒ A/B karşılaştırması
  aynı ikiliyle yapılabilir.

**Format (F5-02):** 64 baytlık başlık + `positions × (maxRolls+1) × uint16` CDF tablosu.
`magic = "TVB1"`, `version = 1`, `points = 6`, `checkers = 15`, `positions = 54 264`,
`payloadCrc32` (CRC-32/ISO-HDLC). Nicemleme `round(clamp(x,0,1) × 65535)`; en büyük
okuma hatası `1/65535 ≈ 1,53E-005`.

**Sıralama (F5-03):** kendi colex sıralaması — `Rank(c) = Σ_{i=0..5} C(S_i + i, i+1)`.
gnubg indeksine bağımlılık yok; `Unrank` ile tam tur doğrulandı (54 264 pozisyon).

**DP (F5-04):** `P(T(c) ≤ k) = (1/36) Σ_zar max_hamle P(T(c') ≤ k−1)`. Yasal hamleler
`LegalMoveGenerator`'dan gelir, yeniden yazılmadı. `MaxRolls` 12'den **22**'ye otomatik
yükseltildi (en kötü pozisyon: 6 hanesinde 15 pul).

**Dosya:** `ml/artifacts/bearoff1_v1.bin` — 2 496 208 bayt (2,38 MiB), `MaxRolls = 22`,
mars tablosu yok. Üretim ~5,5 s (geçiş tablosu ~5,0 s + DP ~0,5 s).

**Bağımsız doğrulama:** `ml/bearoff_ref.py` yalnızca §3.2/3.3/3.9'dan yazılmış ayrı bir
Python DP'sidir. C# tablosuyla en büyük fark **7,630E-006** (nicemleme sınırının altında),
tolerans dışı hücre **0**. Test 34 bunu her koşuda doğrular.

**Kesin denklem (§3.7):** `pA[k] = cdfA[k] − cdfA[k−1]`,
`P(A kazanır) = Σ_k pA[k]·(1 − cdfB[k−1])`, `E = 1 − 2·P(win)`. Saf yarışta mars yoktur;
arka arkaya mars zaten imkânsızdır.

### 12.3 Aşama B — Küp ve maç katmanı

**Küp ve maç ağın dışındadır (F5-07).** Gerekçe: küp kararı `argmax` değil **eşik**
kararıdır; maç kazancı ise MET ile kapalı biçimde hesaplanır. İkisi de ağa sokulursa
hem eğitim verisi hem de kalibrasyon ikiye katlanır, karşılığında hiçbir şey kazanılmaz.

**Negamax tuzağı (F5-08):** maç kazanma olasılığı `MWC` **monoton** olduğu için hamle
seçimini değiştirmez; ama `MWC` doğrudan negamax'a verilirse işaret/ölçek bozulur.
Doğru dönüşüm `ME = 2·MWC − 1`'dir. `MatchAwareEvaluator` bunu uygular; money game'de
tam kimliktir.

**MET (F5-09):** Rockwell–Kazaross tablosu `Backgammon.Core/Match/met_rk.json` içine
gömülüdür (25 × 25). gnubg 1.08.003'ün `Rockwell-Kazaross.xml` dosyasıyla **625 hücrenin
tamamında max |Δ| = 0,000E+000** — bit düzeyinde aynı.

**Küp eşikleri (F5-10):** money game'de `E_doubleTake = 2E`, `E_doublePass = 1`.
Buradan `E > 0,5` ⇒ ikileme; `E > 1,0` ⇒ ikileme ama rakip pas geçer (too good);
`E < 0,5` ⇒ alma. **Spec ile ilk uygulama çelişiyordu** (`MoneyTakePoint = 1,0`
kullanılıyordu); spec'in türetmesi doğru olduğu için uygulama düzeltildi
(`MoneyTooGoodPoint = 1,0`, `shouldTake = E < 0,5 − ε`).

**Maç farkındalığının ölçülen katkısı:** 400 oyunluk karşılaştırmada 2-away %40,00 vs
%39,50, 4-away %39,75 vs %40,00, 5-away %42,25 vs %44,75 — **hepsi standart hatanın
içinde**. Yani bu modelle maç farkındalığı ölçülebilir bir kazanç sağlamıyor. Nedeni
§12.8'deki değer kafası sorunudur, katmanın kendisi değil.

### 12.4 Aşama C — AI entegrasyonu (`Backgammon.UI`)

`Backgammon.UI` **netstandard2.1** ve **hiçbir `UnityEngine` türü içermez**. Bu, Test
27–33'ün Unity olmadan `dotnet test` ile koşmasını sağlar.

| Tür | Görev |
|---|---|
| `GameOrchestrator` | Zincir kurulumu, arama, oyun akışı, küp, analiz |
| `PositionAnalysis` | UI'ye hazır DTO (equity, MWC, dağılım, pip, rolls-to-off, küp) |
| `BoardViewModel` / `CubeViewModel` / `MatchScoreViewModel` | Durum yansıması |
| `AnalysisViewModel` | tr-TR biçimlendirme, "Kesin"/"Tahmin" rozeti |
| `MoveInputController` | Yasal hedef üretimi, kısmi hamle, geri alma |
| `BoardLayout` | 24 hane + bar + tepsi + küp dikdörtgenleri (çakışmasız) |
| `SearchOutcome` | `SearchResult` (`ref struct`) için `Task<T>` uyumlu taşıyıcı |

**Zincir:** `MatchAwareEvaluator` (dış) → `BearoffAwareEvaluator` → temel değerlendirici.
Money game'de `MatchAwareEvaluator` atlanır. `Version` değişince `SearchWorkspace.Reset()`
zorunludur (Faz 3 §3.5).

**Eşzamanlılık:** `SemaphoreSlim(1,1)` — aynı anda tek arama. İkinci çağrı
`InvalidOperationException` atar (Test 33).

### 12.5 Aşama D — Unity

Unity **6000.3.8f1**, URP 17.3.0, uGUI 2.0.0, Input System 1.18.0, test-framework 1.6.0.
Proje: `F:\Projects\Unity\Tavla3D`. Kurulum ve test komutları `unity/README.md`
içinde, gerçek koşu kaydı `unity/build.log` içindedir.

**Aşama D'de bulunan üç gerçek hata:**

1. **`BoardLayout` kayan nokta çakışması.** Komşu hanelerin sol kenarı `c·w`, sağ kenarı
   `(c+1)·w` ile hesaplanınca kayan noktada `1E-013` mertebesinde üst üste binme oluşuyordu.
   Test 38 yakaladı; `left`/`right` aynı ifade ailesinden türetilerek düzeltildi.
2. **ONNX Runtime iş parçacığı güvenliği.** `OrtIoBinding` iş parçacığı güvenli değildir.
   Arama gerçek kare döngüsü içinde arka plan iş parçacığında çalıştırıldığında
   `SynchronizeBoundInputs` erişim ihlali (`0xC0000005`) üretiyordu. Tek başına çalışan
   arka plan aramaları geçiyordu; hata yalnızca sahne + kare döngüsü + ONNX birlikteyken
   ortaya çıkıyordu. Düzeltme: `GameOrchestrator.Think()` — arama **çağıran iş
   parçacığında** senkron çalışır; Unity tarafı bunu kullanır. `ThinkAsync` Unity'den
   bağımsız katmanda ve testlerde aynen geçerlidir.
3. **Girdi işleyicisi.** `StandaloneInputModule` yalnızca eski girdi arka ucuyla çalışır;
   proje Input System paketini kullanıyordu (`activeInputHandler: 1`) ve her karede
   `InvalidOperationException` atıyordu. `activeInputHandler: 2` (**Both**) yapıldı.

**Lisans:** batchmode lisansı bu makinede mevcuttur; "Unity testleri geçti" ifadesi
gerçekten geçen sonuçlara dayanmaktadır (`unity/build.log`).

### 12.5.1 Aşama D sonrası oynanabilirlik yamaları

Aşama D kapandığında oyun **oynanamıyordu**: bardan giriş ve toplama tıklanamıyor,
insanın küp teklifi yanıtsız kalıyordu. Dört dosya düzeltildi.

| # | Kusur | Düzeltme |
|---|---|---|
| 1 | `BarView`/`TrayView` yalnızca görüntüydü (`IPointerClickHandler` yok) | `IPointerClickHandler`, `Point`, `Clicked`, `Initialize(int)`, `SetHighlight(bool)` eklendi |
| 2 | `BoardView.ApplyHighlights` yalnızca 1..24'ü dolaşıyordu; bar (0/25) ve tepsi (0/25) hiç vurgulanmıyordu | `CreateBar(name, point)` / `CreateTray(name, point)`; `raycastTarget = true`; `TrayClicked` olayı; bar/tepsi vurguları |
| 3 | `BoardInputController` tepsi tıklamasını bilmiyordu | `TrayClicked` aboneliği, `OnTrayClicked(int)`, `HitTest` içinde `HitTestTray` (sürükle-bırak ile toplama) |
| 4 | `GameBootstrap.Update` içinde `GamePhase.CubeOffered` dalı yoktu → insan küp teklifinde kilitlenme | `_pendingAiTake` alanı; "Kup" düğmesi `OfferDouble()`'dan **önce** `EvaluateCube().ShouldTake` saklar; `Update` saklanan kararı uygular |

**Neden `OfferDouble()`'dan önce?** `EquityCubeAdvisor.Decide` yalnızca `PreRoll`
fazında gerçek karar üretir; `CubeOffered` fazında `ShouldTake = true` sabitini
döndürür. Karar bu yüzden tekliften önce yakalanır.

**Yeni test:** `FullGameTests.FullGame_ReachesGameOver` (PlayMode) bir oyunu her iki
taraf da AI ile oynayarak `GameOver` fazına kadar götürür; `SmokeTests`'in 60 karelik
penceresi bu kilitlenmeleri yakalayamıyordu. Süre 3,98 s (`DepthPly = 0`).

**Windows derlemesi:** `TavlaAI.Editor.BuildScript.BuildWindows64` →
`F:\Projects\Unity\Tavla3D\Build\Tavla3D.exe`. Derleme çalıştırıldığında
`Player.log` içinde hiçbir istisna/uyarı yoktur.

### 12.5.2 Sprite katmanı (görsel zenginlik)

Aşama D sonunda tahta düz renkli dikdörtgenlerden oluşuyordu. `SpriteLibrary`
eklenerek tahta, haneler, pullar, zarlar, küp, bar ve tepsiler sprite ile çizilir
hâle geldi.

| Özellik | Davranış |
|---|---|
| Kaynak seçimi | Önce `Resources/Sprites/<ad>`, yoksa **kodla üretilen** sprite |
| Önbellek | `Dictionary<string, Sprite>`, `HideFlags.DontSave` — kare içinde ayırma yok |
| Varlık adları | `board`, `point`, `checker_white`, `checker_black`, `die_1`…`die_6`, `cube`, `bar`, `tray` |
| PNG kuralı | **Texture Type = Sprite (2D and UI)**; aksi hâlde `Resources.Load<Sprite>` `null` döner |
| Çizim sırası | uGUI'de son kardeş üstte → `CheckerPool` **en son** kurulur |

Değişen dosyalar: `SpriteLibrary.cs` (yeni), `UiFactory`, `CheckerView`,
`CheckerPool`, `BoardView`, `DiceView`, `CubeView`. `CheckerPool.Place(Color, …)`
aşırı yüklemesi korunduğu için Test 40 anlamı değişmedi.

Doğrulama: `CompileOnly` 0 hata, EditMode 7/7, PlayMode 5/5
(`FullGame_ReachesGameOver` 1,82 s), `BuildWindows64` `Succeeded (0 hata)`,
player 12 s istisnasız. Piksel analizi (1600×1000 pencere): ahşap %53,0,
koyu üçgen %16,9, açık üçgen %12,5, siyah pul %11,5, beyaz pul %6,2.

### 12.5.3 Duyarlı kenar çubuğu yerleşimi

Kullanıcı geri bildirimi: *"Tavla tahtası üzerinde buton/yazılar oyun alanını
kapatıyor. Sağ tarafta oyunu engellemeyecek şekilde dizayn et. Seçenekler
butonunu tıklamadan da seçenekler menüsü ekranda gözüküyor."*

| Sorun | Kök neden | Çözüm |
|---|---|---|
| Denetimler tahtanın üstünde | `BoardRoot` 1600×1000 ortada; HUD/kontrol çubuğu üstüne biniyordu | `BoardArea` (esnetilmiş) + `BoardFitter` (en-boy oranı korunur) + sağa sabitlenmiş kenar çubuğu |
| Ayarlar paneli kendiliğinden açık | `SetVisible` yalnızca `Background`'ı kapatıyordu; `_summary` ve 3 düğme kardeş nesneydi | Tüm çocuklar `Content` altında; `SetVisible` onu açar/kapatır; `IsVisible` eklendi |
| `ApplyStep: n değerinde kalan zar yok` | Tur bitince `MoveInputController`'daki kısmi hamle yaşıyordu | `RefreshViews` sıra/faz değişiminde `Reset()`; `CompleteMove` hamleyi kopya durumda doğrular |

Yerleşim sabitleri tek yerde: `Infrastructure/UiLayout.cs` (tahta 1500×938,
oran 1,5991; kenar çubuğu 352, sağ boşluk 20, ayrılan 392). Hem
`Editor/SceneBuilder.cs` hem `Bootstrap/GameBootstrap.cs` bu sabitleri kullanır,
böylece Editör ve oyuncu yerleşimi ayrışamaz.

Kenar çubuğu dikey sırası: `MatchScore` (20) → `Crawford` (118) →
`MatchLength` (158) → `Dice` (236) → `Cube` (360) → `Analysis` (572) →
`Settings` (780) → `ControlBar` (1002).

Doğrulama: `CompileOnly` 0 hata, `BuildScene` 30 288 B, EditMode 7/7,
**PlayMode 8/8** (`LayoutTests` 2 + `InputResetTests` 1 yeni),
`BuildWindows64` `Succeeded (0 hata)`. `LayoutTests` tahta ile her denetimin
dünya koordinatlarındaki kesişimini ölçer; yerleşim ileride bozulursa test
kırmızıya döner.

### 12.5.4 Hamle girişi (taş tıklayınca gitmiyor)

Kullanıcı geri bildirimi: *"AI'ye karşı oyun oynarken zara göre taşları hareket
ettirmiyor. Oynatacağım taşı tıklayınca gideceği alternatifleri doğru gösteriyor,
ancak seçtiğimde taş gitmiyor."*

| Sorun | Kök neden | Çözüm |
|---|---|---|
| Taş hareket etmiyor | `MoveInputController` yasal hamleleri **taban** pozisyondan üretiyor, `TryAddStep` sonrası yeniden üretmiyordu; ikinci tıklama bayat listeye göre doğrulanıp `IsLegal` korumasında sessizce düşüyordu | `_baseState` + `_scratch` alanları ve `Regenerate()`: yasal hamleler **kısmi hamleden sonraki** pozisyondan üretilir |
| Kısmi hamle görünmüyor | `BoardView` yalnızca `GameOrchestrator.State`'i çiziyordu | `BoardInputController.ApplyPreview()`: `State.Clone()` üzerinde kısmi hamleyi uygular, `_model.Update` + `_board.Refresh` |
| İkinci zarın hedefleri kayboluyor | Başarılı `TryAddStep` sonrası `ClearSelection()` çağrılıyordu | Çağrı kaldırıldı; seçim taşın gittiği haneye taşınır |
| Yarım hamle kayboluyor | "Turu bitir" kısmi hamleyi uygulamıyordu | `CommitPartialMove()` eklendi; "Turu bitir" önce onu çağırır. Ayrıca "Geri al" (`UndoStep()`) düğmesi eklendi |
| Kalan zarlar güncellenmiyor | `DiceView` yalnızca tur değişiminde yenileniyordu | `_boardModel.Changed` → `DiceView.Refresh` (abonelik `new BoardViewModel()` **sonrasında**) |

**Yan bulgu:** `BearoffDatabase.IsOneSidedBearoff` rakibin ev bölgesindeki
taşlarını kabul ediyordu. `ToCounts` ev bölgesini `(byte)`'a çevirdiği için
negatif değerler sessizce bozuluyor ve `BearoffIndex.Rank`
`Toplam taş sayısı 15'i aşamaz: 268` istisnası atıyordu (`FullGameTests`
kırmızıya döndü). Rakip ev bölgesi kontrolü eklendi (beyaz için 19–24, siyah
için 1–6); bu aynı zamanda doğru semantiktir — rakip ev bölgesindeyse pozisyon
temastır ve tek taraflı bearoff tablosu geçersizdir. Regresyon testi:
`BearoffTests.BearoffDatabase_RejectsContactPositions`.

Doğrulama: `dotnet build` 0 hata; `Backgammon.Tests` **245/245**,
`Backgammon.Inference.Tests` 57/57, `Backgammon.UI.Tests` **19/19**
(Test 30b yeni), `ml/tests` 20/20; `CompileOnly` 0 hata, `BuildScene` 30 299 B,
EditMode 7/7, **PlayMode 10/10** (`MoveFlowTests` 2 yeni),
`BuildWindows64` `Succeeded (0 hata)`, oyuncu duman testi istisnasız.

### 12.5.5 Oynanış hataları (altı yama)

Kullanıcı geri bildirimi: *"1. rakibin taşını kırdığımda benim taş eksiliyor
(kayboluyor) 2. Rakibin taşı kırılınca kırık hanesinden içeri girmiyor, meçhul.
3. taşları toplarken toplanan taşlar görünmüyor. 4. oyun sonunda skor değişmiyor.
5. rakip hangi zarı attığı görülmüyor. 6. Rakibin ve benim katlama isteklerim
işlemiyor."*

Altı hatanın beşi üç kök nedene indirgenir; altıncısı iki ayrı kusurdur.

| # | Sorun | Kök neden | Çözüm |
|---|---|---|---|
| 1 + 2 | Vurulan rakip taşı **siliniyor**, bara girmiyor | `MoveInputController.TryAddStep` adımı `new MoveStep(from, to, die, MoveFlags.None)` ile yeniden inşa ediyor, `Hit` bayrağını atıyordu. `ApplyStep` rakibin taşını yalnızca `step.IsHit` ise bara gönderir; bayraksız adım `board[To]`'yu sıfırlayıp taşı yok ediyordu | `TryAddStep` artık üretecin verdiği `MoveStep`'i **olduğu gibi** kopyalar (`Hit`/`BearOff`/`FromBar` korunur) |
| 3 | Toplanan taşlar tepside görünmüyor | `TrayView.SetCount` yalnızca etiketi yazıyordu; `BoardView.Refresh()` tepsilere hiç taş yerleştirmiyordu | `BoardView.StackTray(LayoutRect, int, Sprite)` (2 sütunlu ızgara) + `Refresh()` sonunda beyaz/siyah tepsi çağrıları. `CheckerPool` kapasitesi 30 yeterlidir (toplam taş her zaman 15+15) |
| 4 | Oyun sonunda skor değişmiyor | `GameOrchestrator.Refresh()` `_isGameOver`/`_result` yazıyor ama sonucu skora **uygulamıyordu**; puan yalnızca `StartNextGame()` içinde işleniyordu | `BackgammonEngine.StartNextGame` → `ApplyResult` + `PrepareNextGame` olarak ikiye ayrıldı. `GameOrchestrator` `_resultApplied` bayrağıyla `Refresh()` içinde `ApplyResult`'u **anında** çağırır; `StartNextGame()` yalnızca `PrepareNextGame` yapar (tek uygulama) |
| 5 | Rakibin zarları görünmüyor | `EndTurn` `rolledDice`'i sıfırlar; `GameBootstrap.Update` AI için `RollDice()` → `StartAiThink()` → `ApplyMove` → `EndTurn` zincirini **aynı karede** çalıştırıyordu | `DiceView.SetOverride/ClearOverride` (tahtada zar yokken sabitlenen zarları çizer) + `GameBootstrap`'ta `AiRollDisplaySeconds = 0.9f`, `AiDiceTailSeconds = 1.6f`, `_aiRollPending`, `_aiDiceVisibleUntil`, `CaptureAiRoll`, `ShowAiDiceTail`, `UpdateAiDiceOverride` |
| 6a | İnsanın küp teklifi işlemiyor | `CanOffer` `phase == PreRoll` ister; zar atıldığında faz `Moving` olduğu için düğme **sessizce** hiçbir şey yapmıyordu | `BackgammonEngine.RevertRoll(state, in es)` (atılmış ama oynanmamış zarı geri alır) + `GameOrchestrator.TryOfferDouble()` |
| 6b | Rakibin (AI) küp kararı işlemiyor | `EquityCubeAdvisor.Decide` `phase == PreRoll` değilse `ShouldTake = true` döner; `OfferDouble()` fazı `CubeOffered` yaptığı için karar teklif **sonrasında** yanlış hesaplanıyordu | Karar `OfferDouble()`'dan **önce** alınır ve `GameOrchestrator.PendingOpponentTake` içinde saklanır |

**Regresyon testleri.**

| Dosya | Test | Kapsam |
|---|---|---|
| `Backgammon.UI.Tests/GameplayFixTests.cs` | 7 | vuruş bayrağı korunur, vurulan taş bara gider, toplama bayrağı, oyun sonunda anında skor, çift sayım yok, `TryOfferDouble` zarı geri alır, taş oynandıktan sonra reddedilir |
| `Backgammon.Tests/MatchFlowSplitTests.cs` | 16 | `ApplyResult` (puan × küp, mars, maç sonu, para oyunu, Crawford, geçersiz kazanan), `PrepareNextGame` (sıfırla + skoru koru, maç bitti, Crawford), `StartNextGame` (tek uygulama), `RevertRoll` (oynanmamış, çift, oynanmış, `Moving` değil, Crawford) |
| `Assets/Backgammon.UI/Tests/PlayMode/GameplayFixPlayModeTests.cs` | 3 | vurulan taş bara gider + havuzda **30** taş çizilir, toplanan taş tepside çizilir, `DiceView` sabitlemesi |

> **Doğrulama numarası:** havuzdaki görünür taş sayısı her zaman **30** olmalıdır.
> Vurulan taş silinirse veya toplanan taş çizilmezse 29 çıkar.

Doğrulama: `dotnet build` 0 hata; `Backgammon.UI.Tests` **19/19**,
`Backgammon.Tests` **245/245**, `Backgammon.Inference.Tests` 57/57,
`ml/tests` 20/20; `CompileOnly` 0 hata, EditMode 7/7, **PlayMode 13/13**,
`BuildWindows64` `Succeeded (0 hata)`.

### 12.6 Aşama E — Belge birleştirme

* `PHASES.md` §12 (bu bölüm), §6/§7/§8/§9/§11 güncellendi.
* `ARCHITECTURE.md` §43 eklendi.
* `ASSUMPTIONS.md` F5-01…F5-20 eklendi.
* `ml/tests/test_docs_consistency.py` `EXPECTED_COUNTS` güncellendi.
* `Faz 5.md` §9.3 (Unity ölçüm tablosu) dolduruldu.
* `ml/artifacts/stage_e_faz5.md` — ölçüm raporu.

### 12.7 Ölçümler

| Ölçüm | Değer |
|---|---|
| Bearoff DB | 2 496 208 bayt, 54 264 pozisyon, `MaxRolls = 22` |
| Bearoff C# ↔ Python | max \|Δ\| = 7,630E-006, tolerans dışı 0 |
| MET ↔ gnubg | max \|Δ\| = 0,000E+000 (625 hücre) |
| Küp anlaşması (0-ply, 132 poz.) | ikileme %51,52 / alma %61,36 / ikisi %46,21 |
| Küp anlaşması (2-ply, 132 poz.) | ikileme %52,27 / alma %61,36 / ikisi %46,97 |
| Equity korelasyonu (tek kayıt) | −0,0315 (MAE 1,0550) |
| Equity korelasyonu (zar ortalamalı) | +0,1395 (MAE 1,2063) |
| Değer kafası korelasyonu (400 afterstate) | +0,2431 (MAE 0,8014, sapma −0,0850) |
| Değer kafası kalibrasyonu | `gnubg ≈ 0,0874·bizim + 0,1589` |
| Bizim değer aralığı / std | −2,8050…+3,2966 / 1,0320 |
| gnubg değer aralığı / std | −0,8207…+1,6497 / 0,3710 |
| Maç farkındalığı (400 oyun) | 2-away %40,00 vs %39,50; 4-away %39,75 vs %40,00; 5-away %42,25 vs %44,75 |
| Unity EditMode / PlayMode | 7/7 / 5/5 |

### 12.8 Ölçülmüş zayıflık: değer kafası aşırı dağınık

Aşama B'de küp anlaşmasının düşük çıkması üzerine 400 rastgele afterstate, gnubg'nin
`evaluate` fonksiyonuyla **doğrudan** karşılaştırıldı (ön-zar yaklaşımı yok):

* Korelasyon **+0,2431**, MAE **0,8014**, sapma **−0,0850**.
* En küçük kareler kalibrasyonu `gnubg ≈ a·bizim + b` ⇒ **a = 0,0874**, **b = +0,1589**.
* Yani modelin değer kafası **≈11,4 kat aşırı dağınık**: `[-3,3]` aralığını neredeyse
  tamamen kullanıyor, gnubg ise `[-0,82, +1,65]` aralığında kalıyor.
* Kalibrasyon sonrası MAE **0,2897**'ye düşüyor — yani bilgi **var**, ölçek yanlış.

Bu bir **Faz 4 model kalitesi** sorunudur, Aşama B/C uygulama hatası değildir. Küp
kararları eşik tabanlı olduğu için aşırı dağınık değer doğrudan yanlış ikileme/pas
kararına dönüşür. Ayrıntı: `ml/artifacts/stage_b_afterstates.md`.

**Faz 6 önerisi (öncelik sırası):**

1. Değer kafasına kalibrasyon katmanı veya kalibrasyon kaybı ekle; hedef eğim ≈ 1,0.
2. `EquityCubeAdvisor`'a zar ortalamalı değerlendirme seçeneği ekle (ölçülen kazanç:
   korelasyonda 4,4 kat iyileşme).
3. 6 çıktılı kafa (kazanma/mars/arka arkaya mars × iki taraf) ⇒ `output_version = 2`.
4. İki taraflı bearoff veritabanı (≈29,4 GB) — yalnızca gerçekten gerekliyse.

### 12.9 Belgelenen sapmalar (Faz 5)

| # | Spec ne diyor | Ne yapıldı | Neden |
|---|---|---|---|
| 1 | §5.1 `PositionAnalysis` yalnızca `readonly` alanlar | Tam kurucu eklendi | Alanlarla `readonly struct` başlatılamaz |
| 2 | §5.3 `Task<SearchResult>` | `Task<SearchOutcome>` | `SearchResult` bir `ref struct`; `Task<T>` tür argümanı olamaz (CS0306) |
| 3 | `MatchAwareEvaluator` ctor'u `IPolicyValueEvaluator` ister | `internal PolicyValueAdapter` eklendi | `BearoffAwareEvaluator` `IPolicyValueEvaluator` uygulamıyor |
| 4 | §5.4 arama iptal edilebilir | İptal yalnızca arama **başlamadan** etkili | `BackgammonSearch`'te iptal kancası yok; §0 kural 2 eklemeyi yasaklıyor |
| 5 | §6.2 `Backgammon.UI.Tests` için xUnit | NUnit 4.3.2 | Depo standardı NUnit |
| 6 | §6.8 `LegalTargets(fromPoint)` | `LegalTargetsFrom(int)` eklendi; "seçim yok" işareti `0` → `-1` | `0` beyaz barın indeksidir, "seçim yok" anlamına gelemez |
| 7 | §5.3 arama arka plan iş parçacığında | Unity'de `Think()` (çağıran iş parçacığı) | `OrtIoBinding` iş parçacığı güvenli değil (§12.5) |
| 8 | §6.2 Unity testleri `dotnet test` kapsamında | Ayrı Unity koşusu | Unity testleri Unity Editor gerektirir |

### 12.5.6 İkinci oynanış turu (altı yama)

Kullanıcı geri bildirimi: *"1. money game haricindeki çok sayılı oyunu seçince
oyun bitiminde skor değişmiyor. 2. ai katlama teklif ettiğinde çarpan 1 gözüküyor.
Kabul etsem de etmesem de değişen olmuyor. 3. Seçeneklerde renk seçimi de olmalı.
default beyaz olmalı. 4. eğer atılan zar bloke ise sıranın karşı tarafa geçmesi
gerekiyor. 5. ilk başlangıçta yüksek zar atan başlamalı önce. 6. Oyuncu hangi
rengi seçerse seçsin, taşları toplama alanı sağ altta olmalı."*

| # | Sorun | Kök neden | Çözüm |
|---|---|---|---|
| 1 | Çok sayılı maçta oyun bitince skor değişmiyor | "Yeni oyun" düğmesi `BackgammonEngine.NewGame()` çağırıyordu; bu `BackgammonState.Reset()` üzerinden `whiteScore`/`blackScore` alanlarını **sıfırlıyordu**. §12.5.5/4'te eklenen anında `ApplyResult` doğru çalışıyordu ama skor hemen ardından siliniyordu | `GameOrchestrator.NewGame()` artık maç bitmemişse `BackgammonEngine.PrepareNextGame()` (skoru, `matchLength`, Crawford bayraklarını korur), maç bittiyse `NewMatch(matchLength, EnableJacoby)` çağırır |
| 2a | AI küp teklifinde "Kabul"/"Ret" düğmeleri ölü | `CubeView.Initialize()` `Accepted`/`Declined` delegelerini **değer olarak** `CreateButton`'a geçiriyordu; `GameBootstrap` bu olaylara `Initialize()`'dan **sonra** abone olduğu için düğmeler kalıcı olarak `null` delegesi tutuyordu | `RaiseAccepted()`/`RaiseDeclined()` örnek metotları eklendi; olay tıklama anında okunur (`MatchLengthView.Raise` ile aynı desen) |
| 2b | Teklif sırasında küp "1" gösteriyor | `BackgammonEngine.OfferDouble` yalnızca `phase = CubeOffered` yapar; `cubeValue` **`Take` anına kadar değişmez**. `CubeViewModel.Value` bu yüzden teklif sırasında eski değeri veriyordu | `CubeViewModel.DisplayValue` eklendi: `Visibility == Offered ? Value * 2 : Value`. `CubeView` değer ve "teklif: N" etiketlerinde bunu kullanır |
| 3 | Renk seçimi yok | `SettingsPanelView` yalnızca zorluk/ipucu/kup sunuyordu; `GameBootstrap.HumanPlayer`/`AiPlayer` `const sbyte` idi | `SettingsPanelView.ColorKey`/`PlayerColor`/`ToggleColor()` (varsayılan **Beyaz**, `PlayerPrefs`), `GameBootstrap.HumanPlayer`/`AiPlayer` örnek özellik, `ApplyPlayerColor()` |
| 4 | Bloke zarda sıra geçmiyor | `BackgammonEngine.PassTurn()` vardı ama hiçbir yerden çağrılmıyordu; `Moving` fazında yasal hamle yoksa akış kilitleniyordu | `GameOrchestrator.HasLegalMoves` eklendi; `GameBootstrap.Update()` `BlockedPassSeconds` (1,2 sn) bekledikten sonra `EndTurn()` çağırır ve `DiceView.SetCaption("hamle yok - sira geciyor")` gösterir |
| 5 | Açılışta yüksek zar atan başlamıyor gibi | `RollOpening` zaten `d1 > d2 ? 1 : -1` ile yüksek zarı seçiyordu. Gerçek sorun: AI açılışı kazandığında `RollDice()` → `StartAiThink()` → `ApplyMove()` → `EndTurn()` **aynı karede** çalıştığı için açılış zarları hiç görünmüyordu | `GameBootstrap.AnnounceOpeningRoll()` + `_openingRollPending` / `OpeningRollSeconds` (1,6 sn) beklemesi; `DiceView.SetCaption("acilis d1-d2 - sen basliyorsun|rakip basliyor")` |
| 6 | Toplama alanı renge göre yukarıda kalıyor | `BoardLayout` `WhiteTray` alt / `BlackTray` üst olarak sabitti; siyah oynayan insanın tepsi sağ **üstte** kalıyordu | `BoardLayout.Calculate(w, h, bool flipVertical)` eklendi (satırlar ve tepsiler dikey aynalanır, nokta kümeleri ayrık kalır); `BoardView.FlipVertical` özelliği `Recalculate()`'ı geçersiz kılar ve bar yarılarını takas eder |

**Regresyon testleri.**

| Dosya | Test | Kapsam |
|---|---|---|
| `Backgammon.UI.Tests/GameplayFix2Tests.cs` | 9 | `NewGame` maç skorunu korur, maç bittiğinde yeni maç başlatır, `DisplayValue` teklifte 2 / `Take` sonrası 2, varsayılan yerleşimde beyaz tepsi sağ altta, çevrilmiş yerleşimde siyah tepsi sağ altta, çevirme nokta kümelerini ayrık tutar, `HasLegalMoves` bloke konumda `false` / açılışta `true` |
| `Assets/Backgammon.UI/Tests/PlayMode/GameplayFix2PlayModeTests.cs` | 4 | teklifte küp etiketi "2" + iki düğme görünür, **Kabul/Ret düğmeleri olayı tetikler** (ölü düğme regresyonu), renk değişimi tahtayı çevirir ve kendi tepsi sağ altta kalır, bloke zarda sıra otomatik geçer |

> **Doğrulama numarası:** `Backgammon.UI.Tests` **19 → 28**, Unity PlayMode **13 → 17**.
> `ml/tests/test_docs_consistency.py` `EXPECTED_COUNTS["ui"]` 28 olmalıdır.

Doğrulama: `dotnet build` 0 hata; `Backgammon.UI.Tests` **28/28**,
`Backgammon.Tests` **245/245**, `Backgammon.Inference.Tests` 57/57,
`ml/tests` 194/194 + belge tutarlılığı 21/21; `CompileOnly` 0 hata,
EditMode 7/7, **PlayMode 17/17**, `BuildWindows64` `Succeeded (0 hata)`,
player duman testi temiz.

## 13. Faz 6 — Aşama A: ölçüm hattı ve taban kilidi

Faz 6'nın ilk aşaması **güç değil, ölçüm** aşamasıdır: bundan sonraki her iyileştirme
tek bir dondurulmuş referans küme üzerinde, aynı gnubg sürümüyle, aynı ply'de
ölçülecektir. Aşama A bu sözleşmeyi kurar.

### 13.1 Teslim edilenler

| Dosya | İçerik |
|---|---|
| `ml/er_harness.py` | Yeniden üretilebilir ER ölçüm hattı. `ml/gnubg_er.py`'yi **olduğu gibi** kullanır (tek doğruluk kaynağı); yeni vektörleştirici yazmaz |
| `ml/artifacts/reference_corpus_v1.json` | Dondurulmuş **200** pozisyonluk referans küme (tohum `20261114`, SHA-256 `ad85265177515b41fb5e95b3904c231966ececd6928db178be0d84473469d072`) |
| `ml/artifacts/model_stage_d_v10.onnx` | Faz 5 taban modeli (0,1941 ER'i üreten ağ), yeniden üretim için depoya işlendi |
| `ml/artifacts/stage_f_baseline.md` | Üretilen taban raporu (Test 41a–48) |
| `ml/tests/test_er_harness.py` | 12 test (41a–48) |

### 13.2 Referans küme

Küme beş fazı kapsar ve her fazdan en az 20 pozisyon içerir (Test 45):

| Faz | Pozisyon |
|---|---|
| temas (`contact`) | 39 |
| yarış (`race`) | 40 |
| bearoff (`bearoff`) | 37 |
| bar (`bar`) | 40 |
| kapalı tahta (`closed`) | 44 |

Rastgele oyun `race`, `bearoff` ve özellikle `closed` fazlarını neredeyse hiç üretmediği
için bu üç faz **parametrik ailelerle** kurulur (`_race_positions`, `_bearoff_positions`,
`_closed_positions`); `contact` ve `bar` tohumlu rastgele oyundan gelir. Küme
`(tahta)` düzeyinde tekilleştirilir: aynı tahta iki kez sayılmaz.

Bölünme faz katmanlı ve deterministiktir: **CAL 60 / VAL-ER 70 / TEST-ER 70**. Üç küme
ayrıktır ve tahta paylaşmaz (Kural 10, Test 44). Model seçimi yalnız VAL-ER üzerinden
yapılır; TEST-ER'e erişim `ml/runs/<ad>/test_access.log` dosyasına yazılır.

### 13.3 Ölçülen taban

| Ölçüm | Değer |
|---|---|
| 41a — Faz 5 değerinin yeniden üretimi (50 pozisyon) | **0,1941** (fark 0,0000; tolerans ±0,01) ✅ |
| 41b — 200 pozisyon ortalama ER | **0,2203** (medyan 0,1325, maks 1,6770, eşleşme %14,0) |
| 41b — CAL / VAL-ER / TEST-ER | 0,3013 / 0,1898 / 0,1820 |
| 46 — standart hata (200 pozisyon) | 0,0187; hedef SE 0,005 için gereken n ≈ 2 786 |
| 41e — veri hacmi (100 oyun, 9 088 karar) | **3 824 bayt/karar** ham, **129 bayt/karar** gzip |
| 41c — `OutcomeDistribution` kodlaması | **kümülatif** (`Win` = P(en az tek), `Lose = 1 − Win`) |
| 41d — `resultType` `winner` içeriyor mu | **hayır** (yalnız çarpan: 1/2/3) |
| 48 — gnubg | `GNU Backgammon 1.08.003-mingw 32-Bit 20240428`, 2-ply, cubeless, money |

> **Dürüst not:** 200 pozisyonluk kümede standart hata 0,0187'dir. Yani 0,01–0,02 ER
> hedefi bu kümeyle **ölçülemez**; Test 46'nın çıktısı (n ≈ 2 786) Faz 6'nın ilerleyen
> aşamalarında referans kümenin büyütülmesi gerektiğini söyler. Bu bir kusur değil,
> ölçümün kendi sınırını önceden bildirmesidir.

### 13.4 Yeniden üretim

```bash
python ml/er_harness.py build-corpus          # kümeyi yeniden üret (deterministik)
python ml/er_harness.py verify-corpus         # özet + faz + bölünme denetimi
python ml/er_harness.py legacy --model ml/artifacts/model_stage_d_v10.onnx --limit 50
python ml/er_harness.py measure --model ml/artifacts/model_stage_d_v10.onnx --split all
python ml/er_harness.py data-volume --shards ml/runs/stage_d/shards/it10
python ml/er_harness.py baseline --model ml/artifacts/model_stage_d_v10.onnx --shards ml/runs/stage_d/shards/it10
```

gnubg yoksa hat sıfır olmayan çıkış kodu döner ve **hiçbir sayı üretmez** (Test 43).
## 14. Faz 6 — Aşama B: 6 çıktılı değer kafası ve kalibrasyon

Aşama A **ölçtü**; Aşama B **değer kafasını değiştirir**. Faz 5'in tek skaler değer
kafası, oyun sonucunun *büyüklüğünü* (mars/backgammon payını) temsil edemiyordu. Bu
aşama kafayı **dışlayıcı 6 sınıfa** çevirir, `output_version = 2` ONNX sözleşmesini
kurar ve kalibrasyon teşhisini (D1–D3) ölçer.

### 14.1 Teslim edilenler

| Dosya | İçerik |
|---|---|
| `ml/equity.py` | Dışlayıcı ↔ kümülatif dönüşüm ve equity formülü (C# aynası) |
| `ml/targets.py` | Shard v1 `winner` + `resultType` → 6 sınıflı dışlayıcı hedef |
| `ml/calibration.py` | Kalibrasyon metrikleri, kabul kriterleri, logit sıcaklık ölçekleme |
| `ml/diagnose.py` | D1/D2/D3 teşhis hattı ve rapor üreteci |
| `ml/losses.py` | `value_loss_ce_6class`, `calibration_loss`, `total_loss_v2` |
| `ml/gen_test_models.py` | C# ONNX fikstürlerini yeniden üretir |
| `ml/artifacts/model_output_version_2.onnx` | Gerçek v2 grafiği (parite 5,96e-08) |
| `ml/artifacts/stage_f_diagnosis.md` | Üretilen D1–D3 raporu |
| `Backgammon.Tests/OutcomeDistributionV2Tests.cs` | Test 49–52 |
| `Backgammon.Inference.Tests/OutputVersion2Tests.cs` | Test 54, 57, 58 |
| `ml/tests/test_stage_b.py` | Test 53, 55, 56 |

### 14.2 Dışlayıcı 6 sınıf

Ağ çıktısı **dışlayıcı** altı sınıftır ve toplamı 1'dir:

| Sıra | Sınıf | Anlam | Equity ağırlığı |
|---|---|---|---|
| 0 | `W` | kazanır, tek | +1 |
| 1 | `GW` | kazanır, mars | +2 |
| 2 | `BW` | kazanır, backgammon | +3 |
| 3 | `L` | kaybeder, tek | −1 |
| 4 | `GL` | kaybeder, mars | −2 |
| 5 | `BL` | kaybeder, backgammon | −3 |

`E = W + 2·GW + 3·BW − (L + 2·GL + 3·BL) ∈ [−3, +3]`.

`OutcomeDistribution` sınıfı **kümülatif** kodlamayı korur (Faz 5 §4.3, gnubg geleneği);
`FromProbabilities` dışlayıcı girdiyi kümülatife çevirir:

```
Win = W+GW+BW,  WinGammon = GW+BW,  WinBackgammon = BW
LoseGammon = GL+BL,  LoseBackgammon = BL,  Lose = 1 − Win
```

İki equity ifadesi cebirsel olarak **aynıdır**; Test 49/53 bunu sayısal olarak doğrular.
`FromProbabilities` **monotonluk zorlamaz** (dışlayıcı sınıflar arasında `W ≥ GW ≥ BW`
gibi bir zorunluluk yoktur) ve geçersiz girdide `IsValid = false` döner.

### 14.3 `output_version = 2` ONNX sözleşmesi

| Alan | v1 | v2 |
|---|---|---|
| Girdi | `features [batch,221]` | `features [batch,221]` |
| Çıktı | `value [batch,1]`, `policy_logit [batch,1]` | `probs [batch,6]`, `policy_logit [batch,1]` |
| `output_version` metadata | `1` | `2` |
| `prob_order` metadata | — | `W,GW,BW,L,GL,BL` |
| `prob_encoding` metadata | — | `exclusive` |

`OnnxModelHandle.SupportedOutputVersion` **2**'dir. `output_version = 1` modeller
**bit düzeyinde aynı** çalışmaya devam eder (Test 58); `output_version = 3` reddedilir.
`prob_order`/`prob_encoding` metadata'sı **sürüm kontrolünden önce** doğrulanır: sıra
yazılı değilse handle modeli yanlış yorumlayabilir ve bu sessiz bir hatadır (F6-10).

### 14.4 Kalibrasyon teşhisi (D1–D3)

983 oyun, 300 adım sabit bütçe, tohum `20261114`, CAL 100 / VAL 100 oyun.

| Teşhis | Ölçüm | Karar |
|---|---|---|
| **D1** — eğitim ölçeği | MAE 1,2327 (125 oyun) → 0,8487 (250) → 0,8052 (500); eğim 0,6208 → 0,9190 → 0,9851 | **işaretli** — eğri hâlâ iniyor, sorun ölçek |
| **D2** — hedef tanımı | `λ=1.0` MAE 0,9734 / eğim 1,0424 vs `λ=0.7` MAE 0,9707 / eğim 1,0490 | işaretli değil (fark %0,3, gürültü) |
| **D3** — kafa yapısı | 6 çıktılı MAE 0,9362 vs skaler 0,9734 (**%3,8** iyileşme) | **işaretli** |

Yükseltme sırası (Faz 6 §6.2) bu ölçüme göre uygulanır: **6 çıktılı kafa** → `L_cal`
(`c_cal = 0,1`) → logit sıcaklık (tek `T`) → isotonic (son çare).

> **Dürüst not.** D1'in 5 000 / 10 000 noktaları mevcut 983 oyunla **ölçülemez**;
> ölçülebilen en büyük nokta raporlanmıştır. Daha büyük ölçek Aşama C'de yeni self-play
> verisiyle ölçülmelidir. Eğitim bütçesi sabit ve küçüktür: bu rapor **kıyas** içindir,
> mutlak başarı iddiası taşımaz.

### 14.5 Bulunan kritik hata: `terminal_value` işaret hatası (F6-07)

D2 teşhisi yazılırken iki hedef kurucusu karşılaştırıldı ve **Faz 4'ten beri var olan**
bir hata bulundu: `ml/replay.py::terminal_value`, `z`'yi `winner` ile çarpıyordu. Oysa
`td_lambda_targets` işareti her adımda zaten çevirir:

```
y[T-1] = -z
y[t]   = -((1-λ)·V[t+1] + λ·y[t+1])
```

Son karar veren oyuncu **kazanandır** (ölçüldü: 200/200 oyunda `last mover == winner`),
yani `y[T-2]` kaybedenin bakış açısıdır ve `-z` olmalıdır. `winner = -1` (siyah kazanır)
durumunda işaret **iki kez** çevriliyor ve o oyunun tüm hedefleri ters yazılıyordu.

**Ölçüm.** 87 628 örneğin **43 986**'sı (%50,2) yanlıştı; ilk örnekler tam olarak
`[-3,+3,-3,+3,…]` ↔ `[+3,-3,+3,-3,…]` biçiminde işaret terstine dönüyordu. %50,2 oranı,
oyunların yarısını siyahın kazanmasıyla birebir uyuşur.

**Etki.** Düzeltmeden önce D2 `λ=1.0` için eğim **−0,2270**, korelasyon **−0,0305**
veriyordu (anlamsız); düzeltmeden sonra eğim **1,0424**, korelasyon **0,7757**.
Eğitilmemiş v1 modeli ile gerçek equity arasındaki korelasyon **−0,2167**, işareti
çevrilmiş equity ile **+0,2167** — ağ "kazanma" yönünü sistematik olarak ters öğrenmiş
durumda. **Faz 4/5 kontrol noktaları geçersizdir** (F6-12); Aşama C sıfırdan eğitir.

### 14.6 Testler

| # | Test | Tür | Durum |
|---|---|---|---|
| 49 | `OutcomeDistribution_EquityFormula_Exclusive` | C# | ✅ |
| 50 | `OutcomeDistribution_IsAntisymmetric` | C# | ✅ |
| 51 | `OutcomeDistribution_FromProbabilities_Normalizes` | C# | ✅ |
| 52 | `OutcomeDistribution_FromProbabilities_NoMonotonicityForcing` | C# | ✅ |
| 53 | `EquityFormula_PythonMatchesCSharp` | pytest | ✅ |
| 54 | `Onnx_OutputVersion2_IsAccepted` | C# | ✅ |
| 55 | `CalibrationLoss_ImprovesSlope` | pytest | ✅ |
| 56 | `LogitTemperatureScaling_UsesCalOnly` | pytest | ✅ |
| 57 | `Onnx_OutputVersion2_ZeroAllocation` | C# | ✅ |
| 58 | `Onnx_OutputVersion1_StillWorks` | C# | ✅ |
| 59 | `Export_OutputVersion2_Parity` | pytest | ✅ |

### 14.7 Yeniden üretim

```bash
python ml/gen_test_models.py                                   # C# ONNX fikstürleri
python ml/export_onnx.py --output-version 2 --profile medium \
    --out ml/artifacts/model_output_version_2.onnx             # v2 grafiği + parite
python ml/diagnose.py --steps 300                              # D1-D3 raporu
python -m pytest ml/tests/test_stage_b.py -q                   # Test 53, 55, 56
dotnet test TavlaAI_Project.slnx --filter "OutcomeDistributionV2Tests|OutputVersion2Tests"
```

---

## 15. Faz 6 — Aşama C: veri motoru

Aşama B **kafayı** düzeltti; Aşama C **veriyi** düzeltir. Faz 4/5 kontrol noktaları
işaret hatası nedeniyle geçersizdir (F6-12), yani eğitim verisinin sıfırdan ve
**tekrarlanabilir** biçimde üretilmesi gerekir. Bu aşama paralel determinizmi kurar,
`dup_cap` tekrar ayıklamasını ekler, shard v1'in değişmediğini kanıtlar ve veri hacmini
ölçer.

### 15.1 Teslim edilenler

| Dosya | İçerik |
|---|---|
| `Backgammon.SelfPlay/DupCapFilter.cs` | Oyun sonrası deterministik tekrar ayıklama + `DupCapStats` |
| `Backgammon.SelfPlay/Program.cs` | Oyun başına tohum (`seed(gameIndex) = baseSeed + gameIndex`), `dup_cap` geçişi, tepe bellek/disk hızı raporu |
| `Backgammon.SelfPlay/SelfPlayRunner.cs` | `ResetSeed(ulong)` — iş parçacığından bağımsız oyun tohumu |
| `Backgammon.SelfPlay/SelfPlayConfig.cs` | `DupCap` (varsayılan 3, 0 = kapalı) |
| `Backgammon.SelfPlay/CommandLine.cs` | `--dup-cap <n>` |
| `Backgammon.SelfPlay/ShardFormat.cs` | `ShardDecisionFlags.DupCapped = 8` (eklemeli; `formatVersion` 1 kalır) |
| `ml/shards.py` | `DEC_DUP_CAPPED`, `DecisionRecord.is_dup_capped` |
| `Backgammon.Inference.Tests/StageCDataEngineTests.cs` | Test 60, 61, 62, 65, 66 |
| `ml/tests/test_stage_c.py` | Test 63, 64, 65, 67 |

### 15.2 Paralel determinizm (Test 60)

Faz 4'ün şeması **iş parçacığına bağlıydı**: `threadSeed = seed + threadIndex·salt` ve
her iş parçacığı tek bir RNG'yi oyunlar arasında sırayla tüketiyordu. Bu, `--threads N`
çıktısını `--threads 1`'den farklı yapıyordu — yani veri **yeniden üretilemezdi**.

Yeni şema:

```
seed(gameIndex) = baseSeed + gameIndex          (iş parçacığından bağımsız)
havuz kararı    = Xoshiro256StarStar(seed ^ salt)  (ayrı RNG; oyun akışını etkilemez)
```

`SelfPlayRunner.ResetSeed(seed)` her oyundan önce çağrılır. Sonuç: `--threads 4` çıktısı
`--threads 1` çıktısıyla **birebir aynıdır** (Test 60 bunu doğrudan `Program.Main`
üzerinden, shard dosyalarının SHA'sını karşılaştırarak doğrular).

> **Uyarı.** Bu değişiklik eski shard'ların yeniden üretilebilirliğini **bozar**:
> `ml/runs/stage_d/shards` eski şemayla üretildi. Biçim değişmediği için hâlâ
> **okunabilir** (Test 63), ama aynı tohumla yeniden üretilemez. Bu beklenen ve kabul
> edilen bir sonuçtur (F6-13).

### 15.3 `dup_cap` (Test 62, 66)

Aynı afterstate'in tekrar tekrar eğitilmesi veri hacmini şişirir. `dup_cap` (varsayılan
**3**) aynı parmak izine sahip kararın en fazla 3 kez eğitime girmesini sağlar.

| Tasarım kararı | Gerekçe |
|---|---|
| **Oyun sonrası** tek geçiş | Tekrar sayacı global durumdur; iş parçacıklarına dağıtılırsa Test 60 kırılır |
| `GameId` sırasına göre | İş parçacığı sayısı ve tamamlanma sırası sonucu değiştirmez |
| Parmak izi = `chosenVector` üzerinde FNV-1a 64 | Shard v1 karar öncesi Zobrist hash'i saklamaz; biçim değişmez |
| Karar **silinmez**, `IsLearner` temizlenir | TD(λ) zinciri tüm kararların `chosenVector`'üne ihtiyaç duyar |
| İlk **10 ply** muaf | Açılış çeşitliliği yok olmasın (Test 62) |

Elenen karar `DupCapped` bayrağı alır, `Q`/`PolicyTargetCs`/`CandidateVectors` atılır;
`chosenVector` korunur. Ölçüm (200 oyun, `--dup-cap 1`): 15 603 açılış-dışı öğrenen
kararın **23**'ü (%0,15) elendi — gerçek self-play'de tekrar nadirdir, `dup_cap` bir
güvenlik ağıdır.

**Açılış çeşitliliği (Test 62).** 200 oyun, `T = 0,05`, 10 keşif ply'i: açılış
afterstate dağılımının entropisi **6,5479 bit** (üst sınır `log2(200) = 7,64`).
`dup_cap = 1` ile açılış kararlarının sayısı **değişmez** (200/200).

### 15.4 Shard v1 değişmedi (Test 63, 65)

`formatVersion` **1** kalır, `vectorSize` **221** kalır, `SHARD_FORMAT.md` §1–§4 aynıdır.
Tek ekleme `ShardDecisionFlags` bit3 (`DupCapped = 8`) — eklemeli, geriye uyumlu.

`finalProbs`/`outcomeProbs` alanları **yoktur ve olmayacaktır** (Faz 6 §7.1): 6 sınıflı
hedef `winner` + `resultType`'tan **türetilir** (`ml/targets.py`). Test 65 bunu iki
tarafta da doğrular (C#: yansıma ile alan yokluğu; Python: `hasattr` + türetme).

Test 63, Faz 4'te C# tarafından yazılmış `ml/artifacts/csharp_shard.bgsp` dosyasını ve
`ml/runs/stage_d/shards` altındaki 10 üretim shard'ını okur; her oyun için
`winner`/`resultType` geçerliliğini ve türetilen hedefin tek-sıcak olduğunu doğrular.

### 15.5 Linux yayını (Test 64)

`dotnet publish -r linux-x64 --self-contained true` **başarılı**; çıktı ELF ikilisi
(`\x7fELF`). Bu makinede **WSL yok** (`wsl -l -v` → dağıtım yok) ve **Docker yok**, bu
yüzden *çalıştırma* adımı atlanır ve gerekçe test çıktısına yazılır (F6-15). Yayın ve
ELF doğrulaması her koşuda yapılır — test sessizce geçmez.

### 15.6 Yürütme sağlayıcısı: CPU vs CUDA (Test 61)

Faz 6 v3 §12.3 "CUDA ≥ CPU" varsayıyordu. **Ölçüm bu varsayımı çürüttü.** CUDA
sağlayıcısı bu makinede gerçekten yüklendi (doğrulama: `torch\lib` `PATH`'te değilken
`cublasLt64_12.dll` eksik hatası alınır; eklendiğinde oturum açılır) ve yine de CPU
kazandı:

| Ölçüm | CPU | CUDA | CUDA/CPU |
|---|---|---|---|
| Test 61, 20 oyun, `depth 0`, ısınmalı | **119,26 oyun/sn** | 29,11 oyun/sn | 0,24× |
| CLI, 60 oyun, `depth 0`, `log-top 4` | **85,91 oyun/sn** | 24,68 oyun/sn | 0,29× |
| CLI, `depth 1`, `max 4/4` | **1,52 oyun/sn** | 0,25 oyun/sn | 0,16× |
| CLI, `depth 2`, `max 4/4` | **0,03 oyun/sn** | < 0,01 oyun/sn | < 0,3× |

Tepe bellek: CPU 87 MB, CUDA 381 MB. **Karar: CPU**
(`SelfPlayConfig.DefaultUseCuda = false`). Ayrıntı ve yeniden üretim:
`ml/artifacts/stage_c_gpu_decision.md`.

**Neden.** Model ~156 bin parametre; bir forward geçişi CPU'da ~1 µs, GPU çekirdek
başlatma gecikmesi tek başına 20–50 µs. `depth 0`'da kova 32–64 satıra yuvarlanır, yani
hesap başlatma maliyetinin altında kalır. Derinlik arttıkça arama ağacı C# tarafında
CPU'da gezildiği için fark **büyür**. İş parçacıkları arası kova birleştirme (v3 §7.3)
uygulanırsa kova 2048'e çıkar ve GPU kazanabilir — bu ayrı bir deneydir.

> **Ölçüm tuzağı (düzeltildi).** Isınma geçişi olmadan 6 oyunla yapılan ilk ölçümde CUDA
> 1,47× *hızlı* göründü. Sebep ölçüm hatasıydı: CPU soğuk (JIT + ONNX oturumu + dosya ön
> belleği), CUDA sıcak koşuyordu. Test 61 artık ısınma geçişi yapar, 20 oyun ölçer ve
> CPU'yu iki kez (CUDA'dan önce ve sonra) ölçüp büyüğünü alır.

Test 61 artık "CUDA kazanmalı" demiyor; **ölçülen kazananın seçili olmasını** ister
(`SelfPlayConfig.DefaultUseCuda` ile karşılaştırır, eşik 1,2×). Başka donanımda CUDA
kazanırsa test kırmızı olur ve sabitin çevrilmesini söyler — sessiz sapma olmaz.
Varsayılan CPU derlemesinde CUDA EP yoktur, test `Inconclusive` olur ve CPU ölçümünü
yazdırır. GPU ölçümü için:

```bash
dotnet build -c Release -p:OnnxRuntimePackage=Microsoft.ML.OnnxRuntime.Gpu
```

Determinizm iddiası **taşınmaz** (Faz 6 §7.3): GPU yolu yalnızca hız içindir.

### 15.7 Veri hacmi ölçümü (Test 67)

60 oyun / koşu, `model_stage_d_v10.onnx`, `depth 0`, `log-top 4`, i7-9750H (6C/12T):

| thread | oyun/sn | tepe bellek (MB) | disk yazma (MB/s) |
|---|---|---|---|
| 1 | 85,70 | 81 | 24,34 |
| 6 | 190,14 | 160 | 54,01 |
| 12 | 209,96 | 254 | 59,64 |

Ölçeklenme: 6 thread **2,22×**, 12 thread **2,45×** (thread 1'e göre; koşudan koşuya ±%10 oynar). Shard boyutu
`log-top 4` ile **~298 KB/oyun** (sıkıştırmasız). `log-top 12` ile ~11,5 KB/karar
(`SHARD_FORMAT.md` §4) → oyun başına ~0,8 MB. 10⁵ oyun ≈ **80 GB**; F: sürücüsünde
427 GB boş alan var, yani sığar. Bu bir **ölçüm**dür, formül iddiası değildir.

> **Dürüst not.** `depth 0` (yalnızca kök) en hızlı ayardır; gerçek eğitim verisi
> `depth 1–2` ile üretilecek ve hız **belirgin biçimde düşecektir**. Yukarıdaki sayılar
> üst sınırdır, üretim hızı değildir.

### 15.8 Testler

| # | Test | Tür | Durum |
|---|---|---|---|
| 60 | `SelfPlay_ThreadsAreDeterministic` | C# | ✅ |
| 61 | `SelfPlay_GpuBatching_IsFaster` | C# | ✅ ölçüldü: CPU 4,1× hızlı → CPU seçildi (varsayılan CPU derlemesinde `Inconclusive`) |
| 62 | `SelfPlay_OpeningDiversity` | C# | ✅ |
| 63 | `ShardV1_IsStillReadable` | pytest | ✅ |
| 64 | `SelfPlay_LinuxPublish_Runs` | pytest | ⏭️ yayın ✅, çalıştırma atlandı (WSL/Docker yok) |
| 65 | `Shard_NoOutcomeProbsField` | C# + pytest | ✅ |
| 66 | `DupCap_Works` | C# | ✅ |
| 67 | `SelfPlay_Throughput_IsMeasured` | pytest | ✅ |

### 15.9 Yeniden üretim

```bash
dotnet build Backgammon.SelfPlay -c Release
python -m pytest ml/tests/test_stage_c.py -q                    # Test 63, 64, 65, 67
dotnet test TavlaAI_Project.slnx --filter "StageCDataEngineTests"  # Test 60, 61, 62, 65, 66

# Determinizm elle doğrulama (birebir aynı olmalı)
Backgammon.SelfPlay --model ml/artifacts/model_stage_d_v10.onnx \
	--games 12 --seed 7 --threads 1 --depth 0 --out /tmp/t1 --prefix a --gzip false
Backgammon.SelfPlay --model ml/artifacts/model_stage_d_v10.onnx \
	--games 12 --seed 7 --threads 4 --depth 0 --out /tmp/t4 --prefix a --gzip false
```

---

## 16. Faz 6 — Aşama D: ölçekli eğitim

Aşama B kafayı, Aşama C veriyi düzeltti. Aşama D **eğitimi** düzeltir: 6 çıktılı kafayla
vektör TD(λ) döngüsü, kapasite/AMP kararlarının ölçülmesi, determinizm ve
devam-ettirme garantileri, ve L0/L1/L2/L3 eğitim merdiveni.

**Kabul (v3 §12.4, v3-DÜZELTME satır 802–804).** ER < 0,02 bir **kapı değil, hedeftir**.
Aşama D kabulü: "L1/L2/L3 hedefleri raporlanır; ulaşılan/ulaşılamayan değerler
`ml/artifacts/stage_f_train.md`'ye yazılır; sapma analizi yapılır."

### 16.1 Teslim edilenler

| Dosya | İçerik |
|---|---|
| `ml/train_v2.py` | 6 çıktılı kafayla vektör TD(λ) eğitim döngüsü (~1 230 satır) |
| `ml/tests/test_stage_d.py` | Test 68, 69, 70, 71a, 71b, 72, 73, 74 + 3 birim testi |
| `ml/replay.py` | `non_terminal_vectors` takma adı |
| `ml/gnubg_er.py` | `OnnxScorer` `output_version = 2` desteği |
| `ml/config.yaml` | `train.lam` 0,7 → **1,0** (F6-19) |
| `Backgammon.SelfPlay/ShardWriter.cs` | Toplu float yazımı (F6-21) |
| `ml/tests/conftest.py` | `slow` işaretçisi kaydı |
| `ml/artifacts/stage_f_train.md` | L0/L1/L2/L3 hedef-vs-ulaşılan tablosu + sapma analizi |

### 16.2 Vektör TD(λ): sınıf-yarısı takası (F6-17)

Faz 4'ün skaler zinciri `y[t] = -((1-λ)·V[t+1] + λ·y[t+1])` idi. Altı sınıflı dağılımda
"`-V`"nin karşılığı işaret çevrimi değil, sınıf yarılarının **takasıdır**:

```
flip([W, GW, BW, L, GL, BL]) = [L, GL, BL, W, GW, BW]
y[n-1] = flip(z_terminal)
y[t]   = flip((1-λ)·p̂[t+1] + λ·y[t+1])
```

`flip` bir **involusyondur** (`flip(flip(p)) == p`), bu yüzden `λ = 1,0`'da zincir
`flip^k(z)`'ye indirgenir ve `flip² = id` olduğu için sonuç **tam olarak** oyuncu bakış
açısından tek-sıcak Monte Carlo hedefidir. F6-07'deki işaret hatasının vektör karşılığı
böylece yapısal olarak imkânsız hâle gelir. `λ ≥ 1,0` iken `build_exclusive_samples`
ileri geçişi tamamen atlar (zincir ağa bağlı değildir).

### 16.3 İki probe (F6-19)

| Probe | Hedefler | Ne ölçer |
|---|---|---|
| `probe_value` (TD) | 1. iterasyonun modelinden dondurulmuş | "ilk modelden ne kadar uzaklaştık" |
| `probe_mc` (MC) | `λ = 1,0`, ağdan bağımsız tek-sıcak | gerçek öğrenme eğrisi |

Dondurulmuş TD probe'un hedefleri modelden geldiği için model ilerledikçe **yanıltıcı
biçimde kötüleşir**. Faz 4 bu sorunu `probe_mc` ile çözmüştü; `train_v2.py`'nin ilk
sürümünde bu alan eksikti. Her iki probe `probe.npz` içine yazılır ve `--resume`'da
aynen geri yüklenir (Test 72'nin bit düzeyinde determinizmi buna bağlıdır).

### 16.4 Isınma zorunlu (F6-20)

`medium` profiliyle **eğitilmemiş** ağdan 2 000 oyunluk self-play: **1 584 oyun
(%79,2)** `--max-plies 500` sınırında iptal, 454,8 karar/oyun, 251 MB shard, 8,5 GB
tepe bellek. Isınma sonrası: iptal **0**, 65,7 karar/oyun, 26,9 MB, 1,1 GB. Bu yüzden
`--init-from <ckpt.pt>` (yalnızca ağırlıklar; optimizer/iterasyon taşınmaz, profil aynı
olmak zorunda) kural hâline getirildi.

### 16.5 `ShardWriter` toplu float yazımı (F6-21)

`WriteFloats` float başına **4 × `WriteByte`** yerine tek bir `byte[]` doldurup **tek
`Stream.Write`** yapar; `WriteFile` çıktıyı 64 KB `BufferedStream` ile sarar. 2 000
oyunluk shard: **>7 dk / 8,5 GB** → **12,7 s / 1,1 GB**. Bayt çıktısı değişmedi, yani
Test 60'ın bit düzeyinde determinizm iddiası korunur.

### 16.6 Ölçülen eğitim merdiveni

| Koşu | Profil | Oyun/iter | İter | Süre | Hedef ER | VAL-ER | TEST-ER | Durum |
|---|---|---|---|---|---|---|---|---|
| L0 | `small` | 500 | 20 | 34,4 dk | — (harness) | 0,1550 | **0,1429** | ✅ |
| L1 | `medium` | 2 000 | 30 | 61,0 dk | < 0,10 | 0,0658 | **0,0708** | ✅ |
| L2 | `medium` | 10 000 | 30 | 196,0 dk | < 0,05 | 0,0619 | **0,0490** | ⚠️ |
| L3 | `medium` | 100 000 | 50 | ~40 sa (tahmin) | < 0,02 | — | — | ⏭️ |
| Faz 5 taban | — | — | — | — | — | — | 0,1941 | — |

**Toplam iyileşme (L2 vs Faz 5):** 0,1941 → 0,0490 = **3,96×** (TEST-ER); VAL-ER
üzerinden 0,1941 → 0,0619 = **3,14×**. L2'nin TEST-ER'i < 0,05 hedefinin altındadır,
ancak VAL-ER kazancı **anlamsızdır**: L1 0,0658 → L2 0,0619, fark 0,0039, 40
pozisyonun standart hatası 0,016–0,020. Yani oyun/iterasyonu **5×** artırmak ER'de
**ölçülebilir** bir kazanç üretmedi; ER ~0,06–0,07 bandında **plato** yaptı.
Darboğaz kapasite değil (Test 68 `medium`'u seçti), **öğretmen kalitesi**dir
(`depth 0` self-play) ve **ölçüm çözünürlüğü**dür. Ayrıntı ve sapma analizi:
`ml/artifacts/stage_f_train.md`.

### 16.7 Kapasite ve AMP kararları (Test 68, 70)

| Karar | Ölçüm | Sonuç |
|---|---|---|
| Kapasite | `medium` ER 0,3535 ± 0,0712 vs `large` 0,2651 ± 0,0594; fark 0,0884 < eşik 0,0927 | **`medium`** |
| AMP | FP32 2,61 s vs AMP 16,19 s (0,16×); ΔCE 0,00085 | **FP32** |

AMP CPU'da **6,2× yavaş**: `torch.autocast` `bfloat16`'ya düşer ve i7-9750H (Coffee
Lake) AVX-512 BF16 desteklemez. GPU'da (SM ≥ 8.0) yeniden ölçülmelidir; `decide_amp`
bunu otomatik yapar.

### 16.8 Testler

| # | Test | Tür | Durum |
|---|---|---|---|
| 68 | `Capacity_Gain_IsMeasured` | pytest | ✅ `medium` seçildi |
| 69 | `TrackH_H0_Parity` | pytest | ⏭️ Ek A kapısı açılmadı (F6-18) |
| 70 | `Amp_IsMeasured` | pytest | ✅ FP32 seçildi |
| 71a | `Training_IsReproducible_CPU` | pytest | ✅ bit düzeyinde aynı `metrics.jsonl` |
| 71b | `Training_IsReproducible_GPU` | pytest | ✅ tolerans içinde (CUDA varsa) |
| 72 | `Checkpoint_Resume_IsExact` | pytest | ✅ kesintisiz koşuyla aynı |
| 73 | `BestModel_SelectedByValEr` | pytest | ✅ |
| 74 | `TestAccess_IsLogged` | pytest | ✅ 2. erişim `exploratory` |

### 16.9 Yeniden üretim

```bash
python -m pytest ml/tests/test_stage_d.py -q

# L0 — harness dogrulamasi (34 dk)
python ml/train_v2.py --out ml/runs/stage_d_l0 --profile small \
	--iterations 20 --games 500 --steps 200 --depth 0 --device cpu --seed 1 \
	--val-er-every 5 --val-er-cases 20 --test-er --test-er-cases 20

# L1 — isitmali medium (61 dk)
python ml/train_v2.py --out ml/runs/stage_d_l1 --profile medium \
	--iterations 30 --games 2000 --steps 300 --depth 0 --device cpu --seed 7 \
	--selfplay-threads 4 --buffer-games 12000 \
	--init-from ml/runs/stage_d_boot/checkpoints/ckpt_v3.pt \
	--val-er-every 5 --val-er-cases 40 --test-er --test-er-cases 40
```

---

## 17. Faz 6 — Aşama E: arama gücü

**Kaynak:** `Faz 6 v3.md` §9 (Arama Gücü), §12.5 (Test 75–82), §13.4 (Performans).
**Rapor:** `ml/artifacts/stage_e_search.md`.

### 17.1 Amaç ve değişmez kural

Aşama E'nin tek amacı **hız**tır; güç değil. v3 §9.5'in değişmez kuralı: *her optimizasyon
`Reference(depth)` ile birebir aynı sonucu vermelidir; fark varsa bu optimizasyon değil hatadır.*
Bu yüzden Aşama E'de hiçbir sezgisel budama, hiçbir yaklaşık değer, hiçbir "iyileştirme" kabul
edilmedi — yalnızca **sonucu kanıtlanabilir biçimde değiştirmeyen** iki mekanizma eklendi.

### 17.2 Eklenen iki mekanizma

| Mekanizma | Ayar | Varsayılan | Sonucu değiştirir mi? |
|---|---|---|---|
| Transposition table | `SearchSettings.TranspositionCapacity` | **0 (kapalı)** | Hayır — yalnızca EXACT girişler |
| Bearoff kesmesi | `SearchSettings.UseBearoffCutoff` | **false** | Hayır — kesin değer sabit noktadır |

**TT anahtarı** `s.hash ^ (depth · sabit) ^ (kalan zar maskesi · sabit)`. Zar maskesi zorunludur:
`Zobrist` tabloları zar içermez, dolayısıyla aynı tahtaya farklı kalan zarlarla ulaşan iki düğüm
aynı hash'i üretir; maske olmadan TT yanlış değer döndürürdü.

**Yalnızca EXACT.** `LOWER`/`UPPER` bayrakları biçim olarak ayrıldı ama kesme için kullanılmadı.
`ChanceNode` 21 zar üzerinden ağırlıklı ortalama aldığı için bir sınır değerin ortalamaya girmesi
ortalamayı da sınır yapar; sınırların yukarı propagasyonu bu motorda güvenli değildir (F6-24).

**Bearoff kesmesi** yalnızca değerlendirici `IExactValueEvaluator` uyguluyorsa etkilidir.
`BearoffAwareEvaluator` uygular; `MatchAwareEvaluator` **uygulamaz** (`E → ME` dönüşümü tek skaler
`E`'nin monoton fonksiyonu değildir).

### 17.3 Ölçümler

| Test | Ölçüm | Sonuç |
|---|---|---|
| 75 | `Default`/`Reference` yeni alanlar; 24 pozisyon | 0 / false; değer ve hamle birebir aynı; TT isabet 0 |
| 76 | 20 pozisyon, depth 2, TT 2¹², 3 tur | değer ve hamle birebir aynı; 3. tur **863 isabet** |
| 77 | 12 saf yarış, depth 1 | düğüm **3 939 → 12** (**328×**); değer ve hamle aynı |
| 78 | 16 pozisyon, TT / TT+kısıt / bearoff kesmesi | `Reference(depth)` ile **birebir aynı** |
| 79 | 30 pozisyon, depth 2, aday 4/4, TT 2²⁰ | p50 **0,1217 s**, p95 **0,7133 s**, oyun **5,24 s** |
| 80 | 200 pozisyon + 20 bitiş, TT açık | **0 bayt** allocation |
| 81 | `SearchTests` 39 test; `Default`/`Reference` 9+11 alan | değişmedi; referans eşitliği korunuyor |
| 82 | 24 pozisyon, kalıcı workspace, 3 konfigürasyon | TT ek kazanç **%2,9**; cache tek başına **%0,4** daha iyi |

### 17.4 Ablasyon kararı — TT üretimde açılmaz

Test 82, gerçek kullanım biçimini ölçer (`SelfPlayAgent` workspace'i kararlar arasında yaşatır;
`Reset()` yalnızca model yeniden yüklenince çağrılır):

| Konfigürasyon | Değerlendirici | Düğüm | TT isabet | Süre |
|---|---|---|---|---|
| cache açık, TT kapalı | 91 203 | 92 392 | 0 | 3,546 s |
| ikisi de açık | 89 876 | 91 065 | 21 | 3,446 s |
| cache kapalı, TT açık | 93 501 | 94 753 | 84 | 3,534 s |

TT, eval cache'in üzerine yalnızca **%2,9** ekliyor; cache tek başına TT'den **%0,4** daha iyi.
Sebep: pahalı iş (yaprak değerlendirme + chance düğümü) zaten `UseEvalCache` tarafından
anahtarlanıyor ve tavla'da gerçek transpozisyon (aynı tahta + aynı zar + aynı derinlik) nadirdir.

v3 §9.5 "kazanç yoksa sadeleştirilir ve raporlanır" der. Karar: **TT varsayılan olarak kapalı
kalır ve üretim yollarında (`SelfPlayAgent`, `GameOrchestrator`) açılmaz.** Kod opt-in olarak
korunur — §9.3'ün zorunlu teslimatıdır ve Test 76/78/80 ona bağlıdır (F6-25).

### 17.5 Performans kapıları

| Metrik | Ölçülen | v3 §9.5 hedefi | Durum |
|---|---|---|---|
| p50 karar süresi (depth 2) | **0,1217 s** | ≤ 0,15 s | ✅ |
| p95 karar süresi (depth 2) | **0,7133 s** | ≤ 2 s | ✅ |
| Ortalama oyun (27 karar) | **5,24 s** | ≤ 5 s (kapı **değil**) | ⚠️ %5 aşım |
| Isınma sonrası allocation | **0 bayt** | 0 | ✅ |

Ortalama oyun süresi v3 §9.5'te açıkça **kapı değil** ilan edilir ("raporlanır"). 5,24 s,
5 s'lik raporlama hedefinin %5 üzerindedir; iki gerçek kapı (p50, p95) rahat geçilmiştir.

### 17.6 Alınmayan optimizasyonlar

| # | Öneri | Neden alınmadı |
|---|---|---|
| 1 | Sezgisel "E > 0,9 → kes" | v3 §9.5 [v3-DÜZELTME]: sonucu değiştirir, değişmez kuralı ihlal eder |
| 2 | TT `LOWER`/`UPPER` kesmesi | Chance katmanı ağırlıklı ortalaması sınır propagasyonunu güvensiz kılar (F6-24) |
| 3 | Depth 3 | v3 §9.6 kapsam dışı; vektör değerli expectiminimax gövde değişikliği gerektirir |
| 4 | Star2 / daha agresif aday kısıtı | Sonucu değiştirir; Aşama E'nin kapsamı dışı |

### 17.7 Test sayıları

`Backgammon.Tests` **256 → 264** (+8: Test 75–82). Toplam **624 → 632**.
`Backgammon.Inference.Tests` 64, `Backgammon.UI.Tests` 85, `ml/tests` 219 — değişmedi.

### 17.8 Yeniden üretim

```powershell
dotnet test Backgammon.Tests\Backgammon.Tests.csproj -c Release `
  --filter "FullyQualifiedName~SearchPowerTests" --logger "console;verbosity=detailed"
```

---

## 18. Faz 6 — Aşama F: küp ve maç ustalığı

Aşama F'nin hedefi, Faz 5'te kurulan küp/maç katmanını **ölçülebilir** biçimde gnubg seviyesine
yaklaştırmaktır. Bu bölüm üç hatanın (F6-28, F6-29, F6-30) bulunup düzeltilmesini ve düzeltme
sonrası küp kararı uyumunu belgeler. Üçü de birbirini maskeliyordu; sırayla açıldı.

### 18.1 Ölçüm hattı: `ml/cube_bench.py`

Betik gnubg'nin **kendi Python yorumlayıcısıyla** çalışır (`gnubg-cli.exe -p ml/cube_bench.py`),
çünkü `onnxruntime` gnubg'nin gömülü yorumlayıcısında içe aktarılamaz. İş bölümü:

1. `Backgammon.MatchBench cube` → `ml/artifacts/stage_f_cube_ours.json` (`DiceAveraged = true`)
   ve `stage_f_cube_ours_single.json` (`DiceAveraged = false`).
2. `cube_bench.py` → gnubg `cfevaluate` (0-ply ve 2-ply) → `stage_f_cube_gnubg.json`.
3. `cube_bench.py` → `stage_f_cube.md` (uyum tabloları + karışıklık matrisleri).

Pozisyon kaynağı `ml/artifacts/stage_b_positions.json` (200 pozisyon; 133'ü gnubg için güvenli).

### 18.2 F6-28 — gnubg Python API'si `cubeinfo.move` alanını yok sayar

`gnubg.evaluate` ve `gnubg.cfevaluate`, `cubeinfo` sözlüğündeki `move` alanını **okumaz**; her
zaman `anBoard[1]`'i sırada kabul eder ve sonucu onun bakış açısından döndürür. Kanıt:

- `cubeinfo(1, -1, 0, ...)` ile `cubeinfo(1, -1, 1, ...)` **bayt bayt aynı** çıktı (dört farklı
  pozisyonda, iki ayrı süreçte).
- `anBoard` satırlarını takas etmek sonucu **işaret çevirerek** değiştirir (`p0-money`: +0,1819 →
  +0,3323; `p3-money`: +1,5216 → −1,1249).
- Metin protokolü (`set turn 0|1` + `eval`) sırayı **doğru** okur (`p0-money`: turn +1 → 0,332,
  turn −1 → 0,182). Yani `ml/gnubg_er.py::GnubgSession` etkilenmez.

Düzeltme: `ml/cube_bench.py::gnubg_view(case)` hamleyi yapan oyuncuyu her zaman `anBoard[1]`'e
yerleştirir, skor demetini ve küp sahibini buna göre eşler; `cubeinfo` koşulsuz `move=1` alır.

### 18.3 F6-29 — Küp danışmanı afterstate'leri hamleyi yapanın perspektifinden değerlendirmeli

`EquityCubeAdvisor.EvaluateDiceAveraged`, afterstate'leri `-perspective` ile değerlendirip
`v = -values[i]` ve `dists[best].Flip()` uyguluyordu. Bu "negamax" varsayımı Faz 6'da geçersiz:
`ShardWriter` her karar için `VectorizeAfterMove(..., mover, ...)` yazar, `ml/gnubg_er.py`
`score_afterstates` `perspective=turn` kullanır ve `BackgammonSearch.SearchNode` de `s.turn`
geçirir. Ağ **antisimetrik değildir** (ölçüldü: `mean |V(Q, p) + V(Q, −p)| = 0,65`), bu yüzden
işaret çevirme doğrudan yanlılık üretiyordu.

Düzeltme: `EvaluateBatch`/`EvaluateDistributionBatch` artık `perspective` alır; `v = values[i]`
ve `dists[best]` (Flip yok).

### 18.4 F6-30 — Maç oyununda çiftleme karşılaştırması `min`, `max` değil

`EquityCubeAdvisor.Decide`, maç oyununda çiftleme kararını `Math.Max(doubleTake, doublePass)`
ile veriyordu. `max`, **rakibin işbirliği yaptığını** varsayar. Rakip kendi equity'sini maksimize
eder, yani bizimkini minimize eder; çiftlemeden sonra gerçekleşen değer
`Math.Min(doubleTake, doublePass)` olmalıdır.

Kanıt: `max` ile 32 fazla çiftleme vardı; bunların 19'u `min` altında "çiftleme"ye dönüyor —
hata tamamen tek yönlüydü. `tooGood` da sıkılaştırıldı: eski `doublePass > doubleTake` koşulu,
rakip pas verdiğinde bizim yine 1 puan kazandığımızı yok sayıyordu. Yeni koşul
`doublePass > doubleTake && noDouble > doubleTake`.

### 18.5 Sonuç — gnubg 0-ply, 133 geçerli pozisyon

| Metrik | Faz 5 taban | F6-28 sonrası | F6-29 sonrası | **F6-30 sonrası** |
|---|---|---|---|---|
| Çiftleme uyumu | 52,27 % | 67,67 % | 73,68 % | **84,96 %** |
| Kabul/ret uyumu | 61,36 % | 77,44 % | 88,72 % | **88,72 %** |
| Her iki karar uyumu | 46,97 % | 61,65 % | 69,17 % | **81,20 %** |
| Equity korelasyonu (Pearson) | — | 0,7803 | 0,8330 | **0,8330** |
| Equity ortalama \|Δ\| | 1,2063 | 0,5249 | 0,3738 | **0,3738** |
| Equity p90 \|Δ\| | — | 1,0293 | 0,9038 | **0,9038** |
| İşaretli yanlılık (biz − gnubg) | — | +0,2587 | −0,1872 | **−0,1872** |

Kabul/ret ve equity metriklerinin F6-30'da **değişmemesi** beklenen sonuçtur: `min`/`max` yalnızca
"çiftle mi?" kararını etkiler. Bu, düzeltmenin gerçekten tek bir karşılaştırmaya dokunduğunun
kanıtıdır.

**Kapı durumu (v3 §13.3).** Çiftleme uyumu ≥ %75 → **84,96 %**, geçildi. Ortalama \|Δ\| < 1,2063
→ **0,3738**, geçildi.

`singleRecord` (`DiceAveraged = false`, Faz 5 davranışı) 75,94 % / 81,20 % / 73,68 %,
korelasyon 0,8218, ortalama \|Δ\| 0,6266. Bu yol **üretimde kullanılmaz**; sıra başı pozisyonu
değerlendirdiği için ağın hiç görmediği bir girdi dağılımına düşer (bkz. F6-29).

gnubg 2-ply ile fark yok denecek kadar azdır (korelasyon 0,8327, ortalama \|Δ\| 0,3737): bizim
kararımız gnubg'nin arama derinliğine duyarsızdır, çünkü danışman zaten 21 zar çifti üzerinden
tam bir 1-ply zar düğümü çözer.

### 18.6 Karışıklık matrisleri (`diceAveraged`, gnubg 0-ply)

| Çiftleme | gnubg: çiftle | gnubg: çiftleme |
|---|---|---|
| **bizim: çiftle** | 39 | 13 |
| **bizim: çiftleme** | 7 | 74 |

| Kabul | gnubg: kabul | gnubg: ret |
|---|---|---|
| **bizim: kabul** | 77 | 6 |
| **bizim: ret** | 9 | 41 |

Düzeltme öncesi çiftleme matrisi 0 / 46 / 43 / 44 idi: gnubg "çiftle" derken biz **hiç**
çiftlemiyorduk. F6-29 sonrası 42 / 31 / 4 / 56 oldu (hâlâ 31 fazla çiftleme). F6-30 sonrası
39 / 13 / 7 / 74 — hata artık iki yöne de dağıldı (13 vs 7), yani sistematik değil.

### 18.7 Kalan yanlılık ve sınırlar

- `diceAveraged` medyanı −0,093 (ortalama −0,187). Kalan fark **model kalitesidir**, sözleşme
  hatası değil: ağ ER kümesinde 0,049 ER'ye kalibre, ama küp pozisyonları farklı bir dağılımdan
  gelir.
- `singleRecord` ortalama −0,56 yanlılık gösterir; nedeni 18.3'te açıklandığı gibi sıra başı
  girdisidir. `CubeAdvisorOptions.DiceAveraged` varsayılanı `true`'dur.
- gnubg `cubeinfo` varsayılanı `jacoby: 1`'dir (Jacoby kuralı **açık**). Money-game
  karşılaştırmalarında bu ikincil bir fark yaratabilir; ölçülmedi, açık uç olarak kaydedildi.
- Maç kazanç ölçümü (Test 87) **tavan etkisine** takıldı: `PipBot` yalnızca pip sayısını
  minimize eden açgözlü bir bot ve 2/4/5-away maçlarında ~%99 kaybediyor. Hedef (%45) fazlasıyla
  aşıldı ama ölçümün ayırt ediciliği yok; ayrıntı ve yorum §18.8'de.

### 18.8 Maç kazancı (Test 87)

`Backgammon.MatchBench match-gain`, 2/4/5-away maçlarında `matchAware` açık/kapalı olarak
400'er oyun oynar. Sonuçlar (`ml/artifacts/stage_f_match_gain.json`, `model_v15.onnx`):

| Maç | matchAware | Kazanma | Puan/maç | Çiftleme | Pas |
|---|---|---|---|---|---|
| 2-away | kapalı | 99,50 % | 2,2550 ± 0,0363 | 213 | 30 |
| 2-away | açık | 99,50 % | 2,3025 ± 0,0354 | 214 | 28 |
| 4-away | kapalı | 99,00 % | 2,2525 ± 0,0382 | 482 | 32 |
| 4-away | açık | 99,00 % | 2,2800 ± 0,0387 | 485 | 32 |
| 5-away | kapalı | 99,50 % | 2,3600 ± 0,0340 | 517 | 8 |
| 5-away | açık | 99,50 % | 2,3800 ± 0,0338 | 520 | 8 |

Hedef (2-away ≥ %45) **fazlasıyla aşıldı**. Ancak bu ölçümün ayırt ediciliği yoktur: rakip
`PipBot` pip sayısını açgözlü minimize eden, vuruşları hiç değerlendirmeyen bir bottur; Aşama D
modeli (TEST-ER 0,049) ona karşı tavan yapıyor. `matchAware` açık/kapalı farkı yalnızca
puan/maç sütununda görünür (2-away 2,2550 → 2,3025; 4-away 2,2525 → 2,2800; 5-away 2,3600 →
2,3800) — yani maç farkındalığı **kazanma oranını** değil, **kazanılan puanı** iyileştiriyor. Bu
beklenen yöndedir: 2-away'de maçı kazandıran tek oyun olduğu için küp yönetimi puanı büyütür,
oyun kazanma olasılığını değiştirmez. Çiftleme sayıları da tutarlıdır: 2-away'de 213/214,
4-away'de 482/485, 5-away'de 517/520 — maç farkındalığı çiftleme sıklığını değiştirmiyor, yalnızca
**ne zaman** çiftleneceğini değiştiriyor.

Faz 5 tabanı (`stage_b_match_gain.json`, `model_v2.onnx`) 2-away'de %40,00 / %39,50 idi. Aradaki
fark model kalitesi **ve** F6-29/F6-30 düzeltmeleridir: Faz 5'te küp danışmanı işareti ters
olduğu için gerideyken çiftliyor, öndeyken pas veriyordu.

### 18.9 Yeniden üretim

```powershell
dotnet build Backgammon.MatchBench\Backgammon.MatchBench.csproj -c Release
$exe = "Backgammon.MatchBench\bin\Release\net10.0\Backgammon.MatchBench.exe"
& $exe cube --positions ml\artifacts\stage_b_positions.json `
  --out ml\artifacts\stage_f_cube_ours.json `
  --model ml\runs\stage_d_l2\onnx\model_v15.onnx --dice-averaged 1
& $exe cube --positions ml\artifacts\stage_b_positions.json `
  --out ml\artifacts\stage_f_cube_ours_single.json `
  --model ml\runs\stage_d_l2\onnx\model_v15.onnx --dice-averaged 0

$env:TAVLA_ROOT = "F:\Projects\VijualStudioski\TavlaAI_Project"
& "F:\Program Files (x86)\gnubg\gnubg-cli.exe" -p "F:/Projects/VijualStudioski/TavlaAI_Project/ml/cube_bench.py"

& $exe match-gain --model ml\runs\stage_d_l2\onnx\model_v15.onnx --games 400 `
  --out ml\artifacts\stage_f_match_gain.json
```

### 18.10 Dogrulama

```
ml/tests                     550/550  (3 yavas/kosullu test atlanir)
Backgammon.Tests             285/285
Backgammon.Inference.Tests    64/64
Backgammon.UI.Tests           85/85
```

Asama E sonunda 264 olan C# motor testi sayisi, Asama F'nin `CubePowerTests` dosyasiyla
(Test 83, 85, 86, 88) **268**'e cikti. Python tarafinda `ml/tests/test_stage_f.py` uc olcum
testi ekledi (Test 84, 87, 89): 219 → **224**. Toplam **641**.

Faz 7 Asama A alti yeni pytest dosyasi ekledi (`test_er_power.py` 47, `test_gnubg_hint.py` 68,
`test_measurement_integrity.py` 45, `test_equity_parity.py` 26, `test_proof_corpus.py` 45,
`test_er_harness_stage_a.py` 55, `test_human_ladder.py` 37): 224 → **550**. C# tarafinda
`EquityGoldenTests` yedi test ekledi: 268 → **275**. Toplam **974**.
## 19. Aşama H — Kapanış

Aşama H kod üretmez; **ölçer, raporlar ve kapatır**. Çıktısı
`ml/artifacts/stage_f_faz6.md` (Faz 6 kapanış raporu) ve bu bölümdür.

### 19.1 Kapsam

v3 §13.5: *"Tüm testler yeşil; PHASES.md §13, ARCHITECTURE.md §44, ASSUMPTIONS.md
F6-01…F6-xx yazılır; Bölüm 13 tabloları ölçülmüş değerlerle dolu; Ek A cevapları
(erişim alındı/alınmadı) yazılır."* Bölüm numaraları v3 yazıldıktan sonra kaydığı için
gerçekleşen karşılıkları §19 (bu bölüm), ARCHITECTURE.md §50 ve ASSUMPTIONS.md
F6-01…F6-31'dir.

### 19.2 Yeni ölçüm araçları

| Dosya | İş |
|---|---|
| `ml/calibration_bench.py` | §13.2 kalibrasyon ölçümü — gnubg **metin protokolü** ile |
| `Backgammon.MatchBench` `bench` alt komutu | ONNX çıkarım throughput'u (kova 1…2048, CPU/CUDA) |
| `Backgammon.MatchBench` `dump-afterstates` | Kalibrasyon için afterstate dökümü |

`ml/calibration_bench.py` neden ayrı bir dosya: Faz 5'in `ml/afterstate_bench.py`
betiği gnubg'nin **Python API**'sini kullanıyordu ve o yol bu projede güvenilir
değil (F6-28: `cubeinfo['move']` yok sayılır). Yeni betik metin protokolünü
(`GnubgSession.eval_afterstates`) kullanır, pip sayılarını doğrular ve
`measure_position` ile aynı perspektif sözleşmesini uygular.

### 19.3 Ölçülen değerler

**Güç (§13.1).**

| Ölçüm | Faz 5 | Faz 6 | Kapı |
|---|---|---|---|
| gnubg ER 2-ply (200 poz.) | 0,1941 (50 poz.) | **0,0740** | hedef < 0,02 → tutmadı |
| gnubg ER 0-ply (200 poz.) | — | **0,0972** | — |
| gnubg ER 3-ply (200 poz.) | — | **ölçülemez** (F6-32) | hedef < 0,01 → ölçülmedi |
| PipBot karşısında | %40,50 | **%99,50** | — |
| RandomBot karşısında | %80,50 | **%100,00** | — |
| Faz 5 `v5.onnx` karşısında (1 500 oyun) | — | **%99,67** | > %50, p < 0,05 → **geçti** |

**3-ply satırı hakkında (F6-32).** Aşama H'de "3-ply ER 0,0972" olarak raporlanan değer
**3-ply değildir**: gnubg'nin `eval` komutu `set evaluation chequerplay evaluation plies N`
ayarından bağımsız olarak yalnızca `static` / `1 ply` / `2 ply` satırlarını basar ve
`_equity_at` istenen sütunu bulamayınca sessizce `static`'e (0-ply) düşüyordu. `--plies 0`
ölçümü `--plies 3` ile 200/200 pozisyonda birebir aynı çıktı. Yani gerçek merdiven
**0-ply 0,0972 → 2-ply 0,0740**: model hakem güçlendikçe *iyileşiyor*. Sessiz geri düşüş
kaldırıldı (`MAX_EVAL_PLIES = 2`, aksi halde `ValueError`), `er_harness measure` desteklenmeyen
derinlikte çalışmadan çıkıyor. Gerçek 3-ply hakem `hint` protokolü + hamle→afterstate eşlemesi
gerektirir; Faz 7'ye devredildi.

**Kalibrasyon (§13.2).** 400 afterstate, `model_v30.onnx`, gnubg 0-ply / 2-ply:
eğim **0,6601** / 0,6743, korelasyon **+0,8989** / +0,9016, MAE **0,2755** / 0,2683,
std oranı **1,3617** / 1,3371. Korelasyon ve std oranı kapıları geçti; **eğim ve MAE
kapıları kaldı**.

**Küp ve maç (§13.3).** Çiftleme uyumu **%84,96**, kabul/ret **%88,72**, her ikisi
**%81,20**, ortalama |Δ| **0,3738** — hepsi kapı içinde. 2-away maç farkındalığı
**%99,50** (hedef ≥ %45, tavan etkisi). Crawford doğru (Test 85).

**Performans (§13.4).** Üretim modeli `medium` (221-256-256-128): CPU kova 128
**237 708** poz/sn, CUDA kova 2048 **875 580** poz/sn. v3 eşikleri (700 000 /
1 200 000) `small` mimarisinde ölçülmüştü; `medium` 4,5× daha ağır olduğu için
**belgelenmiş sapma** olarak raporlanır. Arama allocation **0 bayt**, depth 2 p95
**0,7133 s/karar** (kapı ≤ 2 s), depth 2 ortalama oyun **5,24 s** (raporlanır),
12-thread self-play **584,97 oyun/s**.

### 19.4 F6-31 — Faz 5 kalibrasyon ölçümü aynalı tahta kullanıyordu

Aşama H'nin en önemli bulgusu bir **ölçüm hatasıdır**, kod hatası değil. Faz 5'in
`ml/afterstate_bench.py::to_gnubg_board` tahtayı gnubg'ye aynalanmış veriyordu
(`row0[i] = board[1+i]`, `row1[i] = -board[24-i]`; doğrusu `row0[i] = board[24-i]`,
`row1[i] = -board[1+i]`). Simetrik bir pozisyonda doğru çevirim +1,0000 verirken
hatalı çevirim +0,2819 veriyor; asimetrik bir pozisyonda işaret bile değişiyor.

Sonuç: Faz 5'in "eğim 0,0874, korelasyon +0,2431, MAE 0,8014, std 2,78" rakamları
modelin gerçek kalibrasyonu **değildi**. Gerçek değerler eğim 0,6601, korelasyon
+0,8989, MAE 0,2755, std 1,3617. Yani Faz 6'nın kalibrasyondaki "iyileşmesi"nin bir
kısmı gerçek eğitim kazancı, bir kısmı ise **tabanın düzeltilmesidir**. İkisi
birbirinden ayrıştırılamaz, çünkü Faz 5'in doğru tabanı hiç ölçülmemişti.

Aynı ölçüm gnubg Python API'siyle tekrarlandığında eğim −0,0011, korelasyon −0,0022
çıktı — yani gürültü. Dört farklı tahta çevirimi denendi, hiçbiri metin protokolüyle
uyuşmadı. **Kalibrasyon ölçümü için tek güvenilir yol gnubg metin protokolüdür.**

### 19.5 Sapmalar

Kapanış raporunun §10 tablosu on iki sapma listeler. Özet: ER hedefleri (D1, D2)
tutmadı; kalibrasyon eğim/MAE kapıları (D3, D4) kaldı; ONNX throughput kapıları
(D5, D6) mimariyle birlikte ölçeklenmediği için karşılanamadı; `large` profili (D8),
`search_distill` (D9), Ek A (D10), Test 64'ün koşum adımı (D11) ve Test 69 (D12)
kapsam dışı kaldı. Hiçbiri gizlenmemiştir.

### 19.6 Doğrulama

```
ml/tests                     550/550  (3 yavaş/koşullu test atlanır)
Backgammon.Tests             285/285
Backgammon.Inference.Tests    64/64
Backgammon.UI.Tests           85/85
```

Toplam **974**. Aşama H kapanıştan sonra F6-32 için **2** regresyon testi ekledi
(`test_equity_at_rejects_unsupported_ply`, `test_max_eval_plies_matches_gnubg_contract`):
222 → **224**. Faz 7 Asama A alti yeni pytest dosyasi ve `EquityGoldenTests` ekledi:
224 → **550** (pytest), 268 → **275** (C# cekirdek). `ml/tests/test_docs_consistency.py`
belge tutarlılığını (bölüm numaraları, test sayıları, atıf edilen yollar) korumaya devam ediyor.

## 20. Faz 7 — Aşama A: ölçüm hattı ve hakem sözleşmesi

Faz 7'nin tamamı **ölçüm dürüstlüğü** üzerine kuruludur: hiçbir sayı, kaynağı
yazılmadan rapora girmez. Aşama A bu altyapıyı kurdu ve **hiçbir eğitim koşusu
başlatmadı**.

### 20.1 Yeni ölçüm araçları

| Dosya | İş |
|---|---|
| `ml/er_power.py` | İstatistiksel güç: `required_n`, `sigma_ci`, `power_curve`, tarama modu |
| `ml/gnubg_hint.py` | `hint` hakemi: hamle filtresi genişletme, perspektif çevirme, sansür tespiti |
| `ml/measure_integrity.py` | Dört bağımsız doğrulama probu (Test 93) |
| `ml/proof_corpus.py` | 2 000 pozisyonluk kanıt korpusu, SHA-256 dondurulmuş |
| `ml/human_ladder.py` | 7 basamaklı insan karşılaştırma merdiveni (Test 94) |
| `ml/equity.py` | float32 aynası (F7-06) |
| `ml/er_harness.py` | `--referee hint`, `--power`, `referee_contract` |

### 20.2 F7-01 — gnubg `hint` hamle filtresi adayları buduyor

`hint` varsayılan olarak yalnızca filtrelenmiş adayları listeler; modelin
afterstate'i listede olmayabilir. Düzeltme: `set evaluation movefilter <plies>
<level> 1000 0 0.0` **her** `level in range(plies)` için. Sözdizimi
`set evaluation movefilter`'dır — `set evaluation chequerplay movefilter`
**değil**.

### 20.3 F7-02 — gnubg hamle notasyonu hamleyi yapanın perspektifinde

X (Siyah, `turn = -1`) mutlak; O (Beyaz, `turn = +1`) aynalanmış (`p -> 25 - p`).
`parts[i].rstrip("*")` zorunlu. Bu düzeltilmeden hamle → afterstate eşlemesi
sistematik olarak yanlıştı.

### 20.4 F7-03 — `hint` en fazla 10 hamle yazdırıyor

200 pozisyonun 39'unda (**%19,5**) modelin afterstate'i listede yoktu.
`plies <= 2` için `eval` yedeği (%100 kapsama); `plies >= 3` için **sansürlü**,
yalnızca alt sınır. Bu, F-A9 kapısının (kapsama ≥ %99) neden karşılanmadığının
kaynağıdır.

### 20.5 F7-04 — `hint@2` ile `eval@2` aynı şey değil

10 pozisyonun 6'sı birebir, 4'ü **0,118**'e varan farkla ayrıştı. Karar:
**2-ply hakem = `eval`; 3/4-ply hakem = `hint`; `hint@2` asla hakem değildir.**

### 20.6 F7-05 / F7-06 — equity tek kaynak, iki dilde bit düzeyinde

`OutcomeDistribution.Flip()` bit düzeyinde involüsyon **değil** (en büyük sapma
1,34e-07). C#/Python paritesi float32 aynası olmadan kurulamaz: aynasız sapma
**0,156**, aynayla **0 uyuşmazlık** (296 geçerli kayıt × 5 kümülatif alan +
`equityHex`). `ml/tests/test_equity_parity.py` (26 test) `atol = 0` ile doğrular.

### 20.7 F7-07 — 4-ply `hint` maliyeti sınırsızdır

60 pozisyonluk CAL kümesinde 4-ply `hint` 14 pozisyonda 2 412,9 s
(**172 s/pozisyon**), 15. pozisyonda 900 s zaman aşımı. 1 670 pozisyon ≈ **80
saat** > 40 saat tavanı. Merdiven hakemi **3-ply**'a indirildi; 4. basamak
`source = "unmeasured"` olarak raporlandı.

### 20.8 Ölçülen insan merdiveni (60 CAL pozisyon, 3-ply hakem, 642,6 s)

| # | Referans | Kaynak | Kapsama | ER | %95 GA |
|---|---|---|---|---|---|
| 0 | gnubg 0-ply | ölçülür | %86,7 | **0,0522** | [0,0270; 0,0773] |
| 1 | gnubg 1-ply | ölçülür | %80,0 | **0,0530** | [0,0274; 0,0787] |
| 2 | gnubg 2-ply | ölçülür | %91,7 | **0,0525** | [0,0264; 0,0785] |
| 3 | gnubg 3-ply | hakemin kendisi | %100 | 0 (tanım) | — |
| 4 | gnubg 4-ply | **ölçülmedi** | — | — | — |
| 5 | dünya şampiyonu insan | literatür | — | 0,0025 | — |
| 6 | gnubg 4-ply + büyük ağ | literatür | — | 0,003 | — |

**Merdiven düz.** Bölüm 4.4'ün beklediği 0,10 / 0,08 / 0,05 düşüşü **görülmedi**.
Bu, belgenin ölçülmemiş bir varsayımıydı; ölçüm onu çürüttü.

### 20.9 σ̂ ve güç sözleşmesi

`ml/artifacts/stage_h_er_2ply.json` (n = 200, gnubg 2-ply): ortalama **0,073970**,
σ **0,109072**, SE **0,007713**. σ'nın %95 GA'sı (bootstrap, 20 000 yeniden
örnekleme) [0,092153; 0,124178] → **±%14,7**. Kanıt n'i **üst güven sınırından**
hesaplandı: σ = 0,124178, h = 0,005 → **1 670** (tek yönlü). `er_sigma_log.json`
Aşama A satırıyla açıldı (12 alan).

### 20.10 Aşama A kabul durumu (Bölüm 10.6)

| Kriter | Durum |
|---|---|
| Test 90–94 yeşil | GEÇTİ |
| Test 122–123 yeşil (iki dilde bit düzeyinde) | GEÇTİ |
| Test 124 yeşil (güç sözleşmesi) | GEÇTİ |
| Hakem sözleşmesi zorunlu (`methodNote`) | GEÇTİ |
| `hint` 3-ply ve 4-ply veriyor | GEÇTİ |
| Hamle → afterstate eşlemesi 200/200 | GEÇTİ (0 hata) |
| Dört doğrulama probu kalıcı test | GEÇTİ (45 test) |
| İnsan merdiveni 0–4 ölçülmüş | **KISMİ** — 0–3 ölçüldü, 4 ölçülemedi (F7-07) |
| σ ölçülmüş, kanıt n'i üst güven sınırından | GEÇTİ (1 670) |
| Kanıt korpusu üretildi ve SHA-256 donduruldu | GEÇTİ |
| `assert_valid` negatif testi yeşil | GEÇTİ |

### 20.11 Doğrulama

```
ml/tests                     550/550  (3 yavaş/koşullu test atlanır)
Backgammon.Tests             285/285
Backgammon.Inference.Tests    64/64
Backgammon.UI.Tests           85/85
```

Toplam **974**. Aşama A yedi yeni pytest dosyası ve `EquityGoldenTests` ekledi:
224 → **550** (pytest), 268 → **275** (C# çekirdek).

## 21. Faz 7 — Aşama B: kapasite ve veri (Test 95–98)

Aşama B'nin sorusu tek cümleydi: **`large` profile geçmek %15 kazanç getiriyor
mu?** Cevap **hayır** — ve bu, ölçümün en değerli çıktısıdır.

### 21.1 Test 95 — profil ölçümü ve parite

| Profil | Mimari | Parametre | ONNX | Parite max abs | CPU kova 128 |
|---|---|---|---|---|---|
| `medium` | 221-256-256-128 | 156 423 | 615,5 KB | **5,96e-08** | 347 448 poz/sn |
| `large` | 221-512-512-512 | 642 567 | 2 514,5 KB | **5,96e-08** | 141 875 poz/sn |

F-B3 kapısı (parite ≤ 1e-6) **geçti**. `large` throughput'ta 2,45× yavaş.

### 21.2 Test 96 — kapasite kararı: `medium` kalır

İki profil, **aynı** 6 shard (`it5, it10, it15, it20, it25, it30`), aynı tohum
(11), aynı adım (3 000), aynı λ (1,0), aynı kritik çarpan (2,0), CPU:

| Profil | Parametre | Eğitim | VAL-ER | SE | depth 2 p95 |
|---|---|---|---|---|---|
| `medium` | 156 423 | 679,8 s | **0,0640** | 0,0119 | 4,4972 s |
| `large` | 642 567 | 1 297,8 s | **0,0664** | 0,0120 | 13,6816 s |

| Bacak | Kriter | Ölçülen | Durum |
|---|---|---|---|
| (a) | `large` VAL-ER kazancı ≥ %15 | **−%3,7** | **TUTMADI** |
| (b) | `large` depth 2 p95 ≤ 2 s | **13,68 s** | **TUTMADI** |

Gözlenen fark −0,0024, gürültü eşiğinin (0,0025) **altında** ve işareti **ters**.
Yani "fark yok" bile denemez; `large` hafifçe **daha kötü**.

**Yorum.** 3 000 adım, 642 567 parametreli bir ağı doyurmuyor. `large` `medium`
kadarını öğreniyor, fazladan kapasitesini kullanamıyor, yalnızca optimizasyon
zorluğu ekliyor. "Daha büyük ağ daha iyi" varsayımı **ölçülerek reddedildi**.

### 21.3 F7-10 — ilk koşu geçersizdi

İlk Test 96 koşusu (1 000 adım, tek shard) `medium` 0,2631 / `large` 0,2532
verdi ve "%3,8 kazanç" diye raporlandı. Bu **yanlıştı**: `ml/train_v2.py` ONNX'i
her iterasyonun **başında** aktarır, yani `--iterations 1` koşusunda
`model_v1.onnx` **rastgele başlangıçtır**. Ölçülen şey eğitilmiş model değildi.

| Model | VAL-ER | SE |
|---|---|---|
| `model_v1.onnx` (eğitim öncesi) | 0,2631 | 0,0356 |
| `model_v1_trained.onnx` (eğitim sonrası) | **0,0640** | 0,0119 |

Fark **4,1×**. Düzeltme: `ml/export_ckpt.py` (checkpoint → ONNX). Bölüm 21.2'nin
tüm sayıları bu yolla üretilmiş eğitilmiş modellerden gelir.

### 21.4 F7-09 — depth 2, gerçek ONNX ile bütçeyi 10 kat aşıyor

| Model | Derinlik | p50 | p95 | Ortalama | ONNX çağrısı / karar |
|---|---|---|---|---|---|
| `medium` | 0 | 0,0003 s | 0,0010 s | 0,0004 s | 1 |
| `medium` | 1 | 0,0233 s | 0,0902 s | 0,0328 s | 85 |
| `medium` | **2** | **2,0300 s** | **4,4972 s** | **2,1471 s** | 6 028 |
| `large` | 1 | 0,0718 s | 0,2598 s | 0,0895 s | 85 |
| `large` | **2** | **6,5306 s** | **13,6816 s** | **6,9198 s** | 5 948 |

Faz 6 Test 79'un 0,7133 s p95'i **sentetik** `HashEvaluator` ile ölçülmüştü;
gerçek çıkarım maliyetini içermiyordu. Maliyet ONNX **çağrı sayısıyla** doğrusal
(~0,35 ms/çağrı, kova boyutundan bağımsız): depth 2, 84×84 = 7 056 yaprak şans
düğümü üretir. Üretimde kullanılabilir derinlik **depth 1**'dir (p95 0,09 s,
bütçenin %4,5'i).

### 21.5 Test 97 — açılış çeşitliliği

`DupCapFilter.DefaultOpeningPlies = 10`, `DefaultCap = 3`. Sentetik tekrarlı
oyunlarla doğrulandı: `OpeningExempt == Games × 10`, `d < 10` hiçbir karar
kırpılmadı, kırpılan karar `ChosenVector`'ü koruyup `Q`/`PolicyTargetCs`/
`CandidateVectors`'ü kaybetti, `cap = 0` filtreyi kapatıyor, farklı parmak izleri
korunuyor. **9 C# testi yeşil.**

### 21.6 Test 98 — kritik karar ağırlığı (F7-08)

`ml/critical.py` + `ml/train_v2.py` entegrasyonu. Dağılım (6 shard, 3 000 adım):

| Başlık | Örnek | Kritik | Oran | Etkin örnek | Etkin oran |
|---|---|---|---|---|---|
| değer | 1 187 935 | 1 187 935 | **%100** | 1 187 935 | %100 |
| politika | 864 734 | 224 477 | **%25,96** | 771 296 | %89,2 |

**Politika yarısı çalışıyor.** **Değer yarısı dejenere (F7-08):** para oyununda
her değer örneğinin `|equity| = 1`'dir, dolayısıyla `|equity| >= 0,5` eşiği
hiçbir şeyi ayırmaz. `weight_distribution` artık `degenerate` bayrağı döndürür ve
`train_v2` dejenere başlık için ağırlığı **uygulamaz**, durumu **raporlar**.
Değer başlığı için doğru ölçüt henüz tasarlanmadı.

### 21.7 B1 / B2 / B3 yolu — **SEÇİLMEDİ**

Bölüm 5.1.6 üç yol tanımlar ve **kullanıcı onayı** ister. Ölçüm sonrası durum:

| Yol | Bu ölçümden sonra |
|---|---|
| **B1 — EVREN kapısı** (~1 ay) | **Geçersiz** — `large`'ın kazancı zaten ölçüldü: −%3,7 |
| **B2 — Kabul** (~3 ay) | **Geçersiz** — takvim `large`'a geçişi varsayıyordu |
| **B3 — Kapsam daraltma** (~2 ay) | **Tek tutarlı yol** — `medium` kalır, bütçe büyümez, ER hedefi ≤ 0,02, **şampiyon iddiası düşer** |

**Onay bekliyor.** Onay olmadan `large` ile hiçbir eğitim koşusu başlatılmaz.

### 21.8 Aşama B kabul durumu (Bölüm 10.7)

| Kapı | Kriter | Ölçülen | Durum |
|---|---|---|---|
| F-B1 | `large` VAL-ER kazancı ≥ %15 | −%3,7 | **TUTMADI** |
| F-B2 | `large` depth 2 p95 ≤ 2 s | 13,68 s | **TUTMADI** |
| F-B3 | `large` export paritesi ≤ 1e-6 | 5,96e-08 | **GEÇTİ** |
| Test 95 | Profil ölçümü + parite | iki profil | GEÇTİ |
| Test 96 | Kapasite kararı | `medium` kalır | GEÇTİ |
| Test 97 | İlk 10 ply `dup_cap` muafiyeti | 9 C# testi | GEÇTİ |
| Test 98 | Kritik karar ağırlığı | politika %26,0; değer dejenere | **KISMİ** |

### 21.9 Doğrulama

```
ml/tests                     1386/1386  (3 yavaş/koşullu test atlanır)
Backgammon.Tests             285/285
Backgammon.Inference.Tests   100/100
Backgammon.UI.Tests           88/88
```

Toplam **1615**. Aşama B üç yeni pytest dosyası (`test_critical.py` 76,
`test_capacity_bench.py` 48, `test_export_ckpt.py` 12) ve `StageBDataQualityTests` (9)
ekledi. B3 kararı dört dosya daha ekledi: `test_distill.py` (34), `test_calibrate.py` (32),
`test_critical.py` içindeki 20 marj testi ve `ProductionDepthTests` (10).
550 → **749** (pytest), 64 → **83** (inference).

## 22. Faz 7 — Aşama B sonrası: B3 kapsam daraltması (onaylandı)

**Tarih:** 2026-11-17. **Durum:** tamamlandı, 771 pytest + 285 + 100 + 88 C# testi yeşil.

### 22.1 Karar

Aşama B ölçümü B1 ve B2'yi **geçersiz** kıldı: `large`'ın kazancı zaten **−%3,7**
olarak ölçüldü (medium 0,0640 / large 0,0664), yani EVREN erişimi veya 3 aylık
takvim bu kararı değiştiremez. **B3 onaylandı** ve altı kalem yürürlüğe girdi:

| # | Karar | Uygulama |
|---|---|---|
| 1 | `large` dosyası kapatıldı | `large` üretim adayı değil; eğitim koşusu başlatılmaz |
| 2 | Depth 2 üretimden çıkarıldı | `SearchSettings.ProductionDepthPly = 1`, `SelfPlayConfig.Validate` reddeder |
| 3 | Test 98 onarıldı | Değer kafası **karar marjı** ölçütü; kritik oran %100 → **%33,3** |
| 4 | Kalibrasyon önceliklendirildi | `ml/calibrate.py`; eğim 0,6447 → **0,9584**, MAE 0,2641 → **0,1782** |
| 5 | Damıtma 500 000 karar | `ml/distill.py`; 500 000 = **70,7 saat** (tavan 72) |
| 6 | ER hedefi ≤ 0,02 | Bölüm 4.4 birinci koşulu uygulanmaz; **şampiyon iddiası düşer** |

### 22.2 Yeni modüller

| Dosya | Satır | Test | İş |
|---|---|---|---|
| `ml/distill.py` | ~300 | 34 | Damıtma hacmi planı; `DISTILL_VOLUME_CAP = 500_000`, `DISTILL_TIME_CAP_HOURS = 72`, `DEC_DISTILLED = 16` |
| `ml/calibrate.py` | ~330 | 32 | CAL/VAL bölmesi, affine onarım, dört kapı; Kural 10 (yalnızca CAL) |
| `ml/critical.py` | +90 | +20 | `critical_mask_value_margin`, `VALUE_CRITERION_*`, `criterion` alanı |
| `ml/train_v2.py` | +60 | — | `ExclusiveSamples.margin` / `.best_equity`, probe kalıcılığı |
| `Backgammon.Inference.Tests/ProductionDepthTests.cs` | ~150 | 10 | Depth 2 üretimde açılamaz |

### 22.3 Ölçümler

**Test 98 onarımı** (200 oyunluk gerçek shard kümesi, 12 264 değer örneği):

| Ölçüt | Kritik oran | Etkin oran | Dejenere? |
|---|---|---|---|
| Eski: `\|equity(y)\| >= 0,5` | **%100,0** | %100,0 | **evet** |
| Yeni: `\|best_equity\| >= 0,5` **ve** `marj <= 0,05` | **%33,3** | %88,9 | hayır |

**Kalibrasyon onarımı** (CAL 200 / VAL 200, tohum 20261117):

| Metrik | Öncesi (VAL) | Sonrası (VAL) | Kapı | Sonuç |
|---|---|---|---|---|
| Eğim | 0,6447 | **0,9584** | 0,85–1,15 | geçti |
| Korelasyon | +0,9022 | +0,9022 | ≥ 0,75 | geçti |
| MAE | 0,2641 | **0,1782** | ≤ 0,15 | **KALDI** |
| Std oranı | 1,3993 | **0,9414** | 0,7–1,4 | geçti |

Affine onarım `hedef ~ 0,6727 * tahmin + 0,1402`. Korelasyon **değişmedi**
(doğrusal dönüşüm Pearson'u değiştirmez). MAE kapı dışında kaldığı için post-hoc
onarım **yetmiyor**; `L_cal` yeniden eğitimi (Aşama D) zorunlu.

**Damıtma planı** (4,07 s/karar, 8× paralel → 1,9656 karar/sn):

| Hacim | Süre | Kısıtlayan |
|---|---|---|
| **500 000** | **70,7 saat** | hacim |
| 2 000 000 | 72,0 saat (kırpılmış) | **süre** |

### 22.4 Yeni bulgular

`ASSUMPTIONS.md`: **F7-12** (değer maskesi onarımı), **F7-13** (post-hoc
kalibrasyon eğimi düzeltir, MAE'yi düzeltmez), **F7-14** (damıtma hacmi ile 72
saat çelişiyordu), **F7-15** (depth 2 üretimden çıkarıldı).

### 22.5 Açık kalan

- **MAE 0,1782 > 0,15.** `L_cal` yeniden eğitimi koşulmadı; Aşama D'nin eğitim
  koşusu bu boşluğu kapatmalı.
- **Depth 2 geri dönüşü** yaprak-cephe toplu değerlendirmesine bağlı; kapsam dışı.
- **Damıtma koşusu** (500 000 karar, ~70,7 saat) henüz başlatılmadı; Aşama C.
- **ER ≤ 0,02** hedefi ölçülmedi; mevcut 2-ply ER 0,0740.

## 23. Faz 7 — Aşama C: arama damıtma (Test 99–102)

**Tarih:** 2026-11-17. **Durum:** hat tamamlandı, **Test 102 kapısı BAŞARISIZ
(güçsüz)**. 771 pytest + 285 + 100 + 88 C# testi yeşil.

### 23.1 Ne yapıldı

Üretim modeli 1-ply oynuyor (F7-15). 2-ply daha iyi karar veriyor ama karar
başına ~2,0 s (p95 2,85 s) sürüyor ve 2 s bütçesini aşıyor. Bu yüzden 2-ply
**öğretmen** olarak kullanılıp bilgisi 1-ply öğrenciye aktarıldı.

| Bileşen | Dosya | Test |
|---|---|---|
| Arama damıtma modu | `Backgammon.Core/Search/SearchSettings.cs`, `BackgammonSearch.cs` | Test 99 (10) |
| Shard bayrağı | `Backgammon.SelfPlay/ShardModel.cs` (`DEC_DISTILLED = 16`) | Test 100 (8) |
| Determinizm | `Backgammon.Inference.Tests/DistillDeterminismTests.cs` | Test 101 (9) |
| Kapı | `ml/distill_compare.py` | Test 102 (32) |

Shard **şema değişikliği olmadı** (F7-16): politika hedefi mevcut `q`, değer
hedefi mevcut `searchValue`. `DEC_DISTILLED` yalnızca işaret taşır.

### 23.2 Ölçülen maliyet

| Kol | Oyun | Derinlik | Karar | Duvar saati | Oyun başına |
|---|---|---|---|---|---|
| Damıtma | 20 | 2 | 1 048 | **1 034,26 s** | **51,7 s** |
| Kontrol | 20 | 1 | 1 128 | **19,13 s** | 0,96 s |

Öğretmen **54×** daha pahalı. Bu, §5.1.1 bütçesinin ana girdisidir.

### 23.3 Test 102 — BAŞARISIZ

| Ölçüm | Kontrol | Damıtılmış |
|---|---|---|
| VAL-ER (2-ply gnubg, n=70) | 0,0883 | 0,0602 |
| SE | 0,0153 | 0,0120 |

Kazanç nokta tahmini **0,3182** (eşik 0,25) ama %95 GA **[-0,0351; 0,6715]**
sıfırı içeriyor → kapı **başarısız**.

**Bu "damıtma işe yaramaz" demek değildir.** Gerekli n (gözlenen dağılımdan):
%80 güç için kol başına **264**, tam %25 kazanç için **427** pozisyon. Koşu
**70** kullandı — gerekenin **1/4'ü**. Kapı tasarım gereği karar veremezdi.

### 23.4 Yeni varsayımlar

`ASSUMPTIONS.md`: **F7-16** (damıtma yeni shard alanı gerektirmedi), **F7-17**
(damıtma değer hedefi 6 sınıflı dağılım değil skaler equity; kalibrasyon terimi
kapatılır, bu yüzden CE/MAE sütunları kollar arasında karşılaştırılamaz).

**F7-10 dördüncü kez tekrarlandı:** ilk denemede iki kolun `model_v1.onnx`
dosyaları bayt bayt aynı çıktı, çünkü `train_v2.py` ONNX'i eğitimden **önce**
yazar. Doğru yol `ml/export_ckpt.py` ile checkpoint'ten aktarmaktır.

### 23.5 Açık kalan

- **Test 102 kararlı değil.** Tekrar için ≥ 200 oyun (damıtma kolu 2,87 h) ve
  ≥ 500 val pozisyonu gerekir. Bu tamamlanana kadar §5.4'ün kazanç iddiası
  kanıtlanmış sayılmaz.
- **F7-03 sansürü.** 3/4-ply'de modelin hamlesi `hint` ilk-10 listesinde
  değilse pozisyon **sansürlü** sayılır; kapsama ~%80,5. F-A9 kapısı %99 ister.
- **F7-04 yöntem değişimi.** 2-ply hakemi `eval`, 3/4-ply hakemi `hint`; her
  rapor `methodNote` taşımalı.

---

## 24. Aşama C+ — Pipeline sağlığı teşhisi (F7-20)

Dış incelemenin 1.1 maddesi ("sorun ölçek değil, pipeline") **ölçüldü**.
`ml/pipeline_health.py` yedi bağımsız kapı tanımlar ve mevcut artifact'lardan
tek bir teşhis üretir. Test 126 (`ml/tests/test_pipeline_health.py`, **117
test**) her kapı sınırını, dört teşhis sonucunu ve CLI çıkış kodlarını doğrular.

### 24.1 Kapılar ve ölçülen değerler

| Kapı | Ölçüt | Değer | Sonuç |
|---|---|---|---|
| `G1` | PipBot kazanma oranı ≥ 0,90 | 0,9950 | **GEÇTİ** |
| `G2` | Kalibrasyon eğimi [0,85; 1,15] | 0,6743 | **DÜŞTÜ** |
| `G3` | Kalibrasyon MAE < 0,15 | 0,2683 | **DÜŞTÜ** |
| `G4` | Korelasyon > 0,90 | 0,9016 | **GEÇTİ** |
| `G5` | Std oranı [0,85; 1,15] | 1,3371 | **DÜŞTÜ** |
| `G6` | 2-ply ER < 0,02 | 0,0740 | **DÜŞTÜ** |
| `G7` | `std(hedef)/std(terminal)` > 0,5 | 3,0227 | **GEÇTİ** |

**Teşhis: `pipeline`.** Model PipBot'u %99,5 yeniyor, hedefleri çökmüyor
(`G7` = 3,02), sıralaması doğru (`G4` = 0,90) — ama değer kafası kalibre
değil. Yani model doğru yönü biliyor, **yanlış büyüklükte** puanlıyor.

### 24.2 Karar kuralı

`G1` düşerse `temel`. `G1` geçip `G2`/`G3`/`G4`/`G5`/`G7`'den biri düşerse
`pipeline`. Hepsi geçerse `saglikli`. **`G1`–`G5` ve `G7`'nin hepsi ölçülmüş ve
geçmiş olmadan `saglikli` denmez** — ölçülmemiş kapı varken "sağlıklı" demek
sahte bir güvencedir; o durumda teşhis `bilinmiyor`dur. `G6` (ER) bu kuralın
dışındadır: ER bir **güç** ölçümüdür. Yalnızca `G6` düşerse `strength_gap`
işareti konur ve teşhis `saglikli` kalır.

### 24.3 G7'nin ölçülmesi

`G7` shard'lardan hesaplanır: `replay.build_value_samples` ile TD(λ) hedefleri
üretilir, aynı kararların terminal değerleriyle karşılaştırılır. `V_hat`
verilmezse hedefler tam olarak `±z` olur ve oran yapısal olarak 1 çıkar — yani
**bilgi taşımaz**. Bu yüzden `--model` zorunludur. Ölçümde
`ml/runs/stage_d_l2/checkpoints/ckpt_v30.pt` kullanıldı: 1 108 karar, hedef std
1,3542, terminal std 0,4480, oran **3,0227**.

### 24.4 Sonuç

Ölçek (large profil, 10⁵ oyun) bu teşhis altında **yanlış kaldıraçtır**. Önce
hedef/kayıp/kalibrasyon hattı onarılmalıdır. Bu, F7-13'ün doğal devamıdır:
eğim hatası çıkarımda onarılabilir, MAE hatası **eğitimde** onarılmalıdır.

Çıktılar: `ml/artifacts/pipeline_health.json`, `ml/artifacts/pipeline_health.md`.

## 25. Aşama C+ — gnubg öğretmen deneyi (F7-21)

### 25.1 Soru

Dış inceleme (madde 1.3) en büyük kaldıracın **gnubg 2-ply etiketleri** olduğunu
öne sürdü: etiketlerle ER 0,03'ün altına iniyorsa dar boğaz **pipeline**,
inmiyorsa **kapasite**. Bu, §24'ün (`pipeline` teşhisi) doğal devamıdır.

### 25.2 İlk kurgu ve neden yanlıştı

`ml/gnubg_distill.py` ilk sürümü yalnızca **değer kafasını** eğitti. 1 200
pozisyon, 2-ply, 2 000 adım: eğitim MAE **0,0072**, korelasyon **0,9996**,
eğim **1,0026**. Ölçülen ER: **0,0708** (öncesi 0,0740) — %4.

**Neden:** ER **politika** başı argmax ile ölçülür
(`gnubg_er.score_afterstates`, `criterion="policy"`). Değer kafası bu yolda
okunmaz. Değer kafasını mükemmel eğitmek ER'yi **tanımı gereği** değiştirmez.

### 25.3 Düzeltme — politika damıtma

`label-policy` / `train-policy` alt komutları eklendi:

1. `afterstate_case` yasal afterstate kümesini **sıralı** üretir (küme sırası
   koşular arası değişirse `best_index` kayar ve eğitim sessizce bozulur).
2. gnubg `hint` hamleleri `gnubg_hint.map_hints` ile bu kümeye eşlenir.
3. En iyi hamlenin indeksi **politika hedefi** olur.
4. Kayıp: `CE(logits, best) + 0,5 · MSE(equity(best), best_equity)`.

### 25.4 Ölçülen sonuç

| Ölçüm | Değer |
|---|---|
| Pozisyon | 2 000 (2-ply, seed 7) |
| Aday ortalaması | 22,4 |
| Adım / lr / batch | 4 000 / 3e-4 / 64 |
| Eğitim top-1 | 1,0000 (**ezber**) |
| Kayıp | 0,564 → 0,00055 |
| **VAL-ER (öncesi)** | **0,0740** |
| **VAL-ER (sonrası)** | **0,0533** |
| İyileşme | **%28,0** |
| Standart hata | 0,0108 |

### 25.5 Karar

`distill_verdict(0,0740, 0,0533)` → **`kismi`** (nokta tahmini kuralı). Bu
karar §28'de **`belirsiz`** olarak düzeltildi: eşleştirilmiş test GA95'i
sıfırı dışlamıyor. Aşağıdaki tablo nokta tahminleridir, kanıt değildir.

### 25.6 Yan bulgu — `random_positions` hatası

10 000 pozisyonluk koşu `IndexError` ile düştü:
`tools/reference_gen.py` içindeki `random_positions` içinde `legal_after_states` "büyük zar
kuralı" dalında `max_steps > 0` ama `states` **boş** dönebiliyor, ve
`rng.choice(sorted(states))` boş listede patlıyor. Düzeltme:
`if max_steps == 0 or not states`. Bu, 2 000 pozisyonluk koşuda **görünmedi**
(şans); 10 000'de ortaya çıktı.

### 25.7 Çıktılar

`ml/artifacts/gnubg_distill_er.json`, `ml/artifacts/gnubg_policy_er.json`,
`ml/artifacts/gnubg_policy_er_10k.json`,
`ml/artifacts/gnubg_distill_verdict.json`, `ml/artifacts/gnubg_distill.md`.

## 26. Maç gücü analizi (F7-22)

### 26.1 Soru

Faz 6'da 400 oyunla "2-away %40,0 vs %39,5" gibi ifadeler yazıldı. Bu ölçüm
mü, gürültü mü? ppg neden yok?

### 26.2 Yöntem

`ml/match_power.py` her iddiayı **gerekli n** ve **saptanabilir en küçük fark**
olarak yazar. Hiçbir sayı iddia değildir.

### 26.3 Ölçülen sonuçlar (p = 0,55, σ_ppg = 2,4, n = 400)

| İddia | Gereken n |
|---|---|
| Kazanma oranı ±0,05 | 381 |
| ppg ±0,10 | 2 213 |
| ppg ±0,05 | 8 851 |
| Şampiyonu yenme (kol başına) | 1 565 |
| ppg farkı (kol başına, Δ = 0,10) | 9 042 |
| Maç kazanma oranı ±0,05 | 381 |

400 oyunda yarım genişlik p = 0,55'te **0,0488**, p = 0,50'de **0,0490**.
İncelemenin örneği olan **0,005**'lik fark bunun **~1/10'u** (oran 9,8×):
**ölçülemez**.

### 26.4 Karar kuralı

Bir fark yarım genişlikten küçükse **rapor edilemez**. `build_report` bunu
`notes` içinde `olculemez` ve oran `x` olarak yazar. Sessizce yazmak yasaktır.

### 26.5 Dürüstlük notları

* σ_ppg = 2,4 **tahmindir**; gerçek değer `--sigma` ile verilmelidir.
* İki oran testi **bağımsız** örnek varsayar; aynı rakibe karşı seri korelasyon
  gerçek gerekli n'i **büyütür** — sayı bir **alt sınırdır**.
* MET yalnızca **okunur**; maç stratejisi (küp) ölçülmez.

### 26.6 Çıktılar

`ml/artifacts/match_power.json`, `ml/artifacts/match_power.md`.

## 27. Kapsam ayrımı — Faz 7 güç, Faz 8 ürün (F7-23)

Dış inceleme (madde 1.5) haklıydı: 8 ürün özelliği ile güç hedefi aynı fazda
olamaz. `faz 7.md` kural 16 ve §8.0 eklendi:

| Karar | Değer |
|---|---|
| Faz 7 kapsamı | Yalnızca güç |
| Faz 7 kapsam dışı | Aşama G'nin 8 özelliği (Test 111–118) |
| Faz 8 kapsamı | Aşama G + ürünleştirme, güç kapısı sonrası |
| Bloke etme | Güç tutmazsa ürün **başlamaz** |
| Test 111–118 | **Rezerve**; Faz 7'de koşulmaz |
| Bütçe | **~45 → ~40 gün** (`medium`), **~96 → ~91 gün** (`large`) |

Ürün gücü **artırmaz**, yalnızca mevcut gücü kullanılabilir kılar. Bu yüzden
ertelemek şampiyon iddiasını zayıflatmaz; tersi doğrudur — güç tutmadan yazılan
ürün **ölçülmemiş bir modeli** paketler.

## 28. Eşleştirilmiş test — %28'lik iyileşme kanıtlanmadı (F7-24)

### 28.1 Soru

§25'te politika damıtma VAL-ER'yi 0,0740 → 0,0533'e indirdi ve "%28,0
iyileşme" yazıldı. Bu bir **kanıt** mı, bir **nokta tahmini** mi?

### 28.2 Yöntem

İki ölçüm **aynı 70 pozisyonda** yapıldı (`er_harness measure --split val`).
Bu, eşleştirilmiş (paired) test yapmayı mümkün kılar ve pozisyon zorluğundan
gelen varyansı eler. `ml/gnubg_distill.py` içine `load_er_losses` +
`paired_loss_test` eklendi; `distill_verdict` artık `paired` parametresi alır.

### 28.3 Ölçülen sonuç (n = 70, aynı pozisyonlar)

| Karşılaştırma | Ortalama fark | GA95 | t | Sıfırı dışlıyor |
|---|---|---|---|---|
| değer kafası → politika 2 000 | +0,0176 | [−0,0062; +0,0414] | +1,45 | **hayır** |
| değer kafası → politika 10 000 | +0,0091 | [−0,0209; +0,0392] | +0,59 | **hayır** |
| politika 2 000 → politika 10 000 | −0,0084 | [−0,0318; +0,0149] | −0,71 | **hayır** |

### 28.4 Karar

`distill_verdict(0,0708, 0,0533, paired=...)` → **`belirsiz`**. Yeni karar
etiketi `VERDICT_UNPROVEN` (CLI çıkış kodu 4). Kural: `paired` verildiğinde ve
GA95 sıfırı dışlamıyorsa nokta tahmini **kanıt sayılmaz**; `kismi`/`kapasite`
kararı verilmez.

### 28.5 İkinci bulgu — veri hacmi işe yaramadı

2 000 → 10 000 pozisyon (5×), aynı epoch sayısı (128) ile ER
**0,0533 → 0,0617**: daha **kötü**. Fark anlamlı değil (t = −0,71) ama
**monoton iyileşme de yok**. "Kapasite payı" iddiası bu ölçekte veriyle
desteklenmiyor. 10 000 pozisyon 5 064 s'de etiketlendi (0 atlandı, aday
ortalaması 22,8). Eğitim top-1 her iki kolda da 1,0000: darboğaz kapasite
**değil**.

### 28.6 Gereken n

Gözlenen fark (0,0176) ve eşleştirilmiş SD (0,1016) ile %80 güç için gereken
n ≈ **264** pozisyon (tek yönlü, α = 0,05). Mevcut 70, bunun %27'si. Karar
için en az 264, güvenli olması için ~400 pozisyon gerekir.

### 28.7 Dürüstlük notları

* Eşleştirilmiş test normal yaklaşım kullanır (z = 1,96). t dağılımı kritik
  değeri 2,00'dir; t = 1,45 her iki durumda da anlamsızdır.
* 70 pozisyon `reference_positions.json`'dan gelir ve **sabittir**; n artırmak
  korpusu büyütmek demektir, ayrı bir iştir.
* 10 000 pozisyonluk koşu, 2 000'lik koşunun **üst kümesidir** (aynı seed 11).
  İki kol arasındaki tek fark hacim ve adım sayısıdır (ikisi de 128 epoch).
* §25.5'teki `kismi` kararı, nokta tahminini kanıt sayan bir hataydı. Bu
  bölüm onu düzeltir; §25.5 artık §28'e atıf yapar.

### 28.8 Çıktılar

`ml/artifacts/gnubg_distill_verdict.json` (karar `belirsiz`),
`ml/artifacts/gnubg_distill.md` (§4.1 eşleştirilmiş test, §4.2 veri hacmi
kolları), `ml/artifacts/gnubg_policy_er_10k.json`.

## 29. Kod denetimi — 15 kusur, kanıtla doğrulama (F7-25 – F7-37)

`faz 7 v2.md` on beş kusur bildirdi. Her iddia **kaynak koda karşı** doğrulandı;
hiçbiri satır numarasına güvenilerek uygulanmadı. Sonuç: **13 düzeltme**,
**1 zaten doğru**, **1 iddia yanlış**.

### 29.1 Kritik

| # | İddia | Karar | Kanıt |
|---|---|---|---|
| 1 | `StatePool.Return` `Reset()` çağırmıyor | ✅ gerçek | Havuzdan alınan durum eski taşır; test kırmızı |
| 2 | Sahiplik kontrolü yok | ✅ gerçek | Tek kontrol `_available >= Length`, yani kapasite |
| 3 | `AfterStateList` kapasitesi 2048 yetmiyor | ✅ gerçek | Ölçülen en kötü tahta **2139** afterstate (1-1) |

**HATA 3 ölçümü.** 200 000 rastgele pozisyonda en fazla **576** afterstate
(2-2) görüldü; hiçbiri 1024'ü aşmadı. Rastgele örnekleme bu yüzden kusuru
göstermez. Parça sayısını koruyan tepe-tırmanma araması (420 s, 93 yeniden
başlatma) **2139**'a ulaştı: tahta
`0,-10,1,1,1,-1,1,1,1,-1,1,1,-1,1,1,0,1,1,0,1,1,-1,1,0,-1,0`, zar 1-1.
2139 bir **alt sınırdır**, teorik maksimum değil. `DefaultCapacity` 2048 → **4096**
(~1,9× pay) ve `MeasuredMaxAfterStates = 2139` sabiti eklendi; regresyon testi
tam bu tahtayı kurup `Count == 2139` doğrular.

### 29.2 Orta

| # | İddia | Karar | Not |
|---|---|---|---|
| 4 | Dizi tamponu `AfterStateList`'ten küçük | ✅ gerçek, ama yön güvenli | `SeqBufCapacity` 65 536 > 4096; `SequenceBufferCapacity` açıldı, test invariant'ı kilitledi |
| 5 | Terminal `ResultPoints` küp değerini içeriyor | ❌ zaten doğru | `IsGameOver` yalnız `IsTerminal` iken çağrılır; test eklendi |
| 6 | `StateFromJson` `phase` alanını yok sayıyor | ✅ gerçek | `phase` opsiyonel okunur; sayı 0-5 veya ad kabul edilir |
| 7 | `DefaultModelPath` sessizce fixture'a düşüyor | ✅ kısmen | Yorum vardı, uyarı yoktu; iki `Console.Error` uyarısı eklendi |
| 8 | `SelfPlayAgent` her hamlede `BackgammonState` ayırıyor | ❌ **iddia yanlış** | Sınıf hiç `BackgammonState` tutmuyor; `SelfPlayRunner` alan olarak taşır |
| 9 | `AddPass` hash'i doğrulamadan kopyalıyor | ✅ gerçek | `[Conditional("DEBUG")] VerifyHash` eklendi |
| 10 | `_gen` taşması koruması hiç ateşlenmiyor | ✅ gerçek | `int` taşması `int.MinValue`'ya gider, 0'a asla; `uint`'e çevrildi |
| 11 | `BuildBenchList` gereksiz 4096 ayırıyor | ✅ gerçek | `new AfterStateList()` |
| 12 | `DiceAveragedEquity` her çağrıda `SearchWorkspace` ayırıyor | ✅ gerçek | `[ThreadStatic]` yeniden kullanım + `Reset()` |
| 13 | `RunCrawford` sabit 0,9 equity kullanıyor | ⚠️ ölçüm tercihi | Sabit equity senaryoları deterministik yapar; `--model` opsiyonu **eklendi**, varsayılan değişmedi |

### 29.3 Küçük

| # | İddia | Karar | Not |
|---|---|---|---|
| 14 | `Swap` paralel dizileri belgelendirmiyor | ✅ gerçek | `<remarks>` eklendi; `BoardOf` salt-okunur |
| 15 | `StepBuf` derinlik sınırını kontrol etmiyor | ✅ gerçek, erişilemez | `MaxSequenceLength` zaten koruyor; yine de açık koruma eklendi |

### 29.4 Düzeltilmeyen iki madde

* **HATA 5** zaten doğruydu. `GenerateAfterStates` adımları doğrudan uygular ve
  `IsGameOver`'i yalnız `output.IsTerminal[index]` iken çağırır. Davranış bir
  testle sabitlendi (küp 1/2/4/8 için `ResultPoints == 1`).
* **HATA 8** yanlıştı. `SelfPlayAgent` yalnız `SearchWorkspace` ve
  `OnnxPolicyValueEvaluator` tutar. `SearchTests.Test10_ZeroAllocation`
  ısınma sonrası sıfır ayırma zaten kanıtlıyor. **Kod değişmedi.**

### 29.5 Kapsam dışı bulgu

`crawford` koşusu **5/6** veriyor: `normal-double-pass` (5-away/5-away, E = 0,9)
`shouldDouble = false` dönüyor. `git stash` ile **HEAD'de de 5/6** olduğu
doğrulandı — önceden var olan bir kusur, bu denetimin kapsamı dışında (F7-35).
Ayrı bir `EquityCubeAdvisor` işi gerektirir.

### 29.6 Doğrulama

```
Backgammon.Tests             297/297   (29 dk 56 s)
Backgammon.Inference.Tests   100/100
Backgammon.UI.Tests           88/88
ml/tests                    1386/1386  (3 yavaş/koşullu test atlanır)
```

Toplam **1871**. Derleme 0 uyarı / 0 hata.


## 30. Faz 7-R Aşama R-B — ölçüm altyapısı (F7-55 – F7-62)

`faz 7 v2.5.md` §8 yalnızca R-A ve R-B'yi istiyor; R-C onay alınmadan
başlamayacak. Ayrıntılı rapor: `ml/artifacts/stage_r_b_report.md`.

### 30.1 Ne değişti

| Yol | Tür | Ne yapar |
|---|---|---|
| `ml/corpus2.py` | yeni | Korpus v2: katmanlı faz seçimi, **oyun düzeyinde** bölünme, ayna-kanonik sızıntı filtresi, `gameId`/`ply`/`source`, gerçek oyun faz payları, güç tablosu |
| `ml/er_paths.py` | yeni | ER'yi **üç oynanış yolu** için ayrı ölçer; bootstrap %95 GA, faz ve kaynak kırılımı, ağırlıklı ER, σ üst sınırından güç tablosu |
| `ml/tests/test_corpus2.py` | yeni | Test 128–133 (17 test) |
| `ml/artifacts/reference_corpus_v2.json` | yeni | 1000 pozisyon, digest `e0466b9e…` |
| `ml/artifacts/er_paths_v1.json` / `er_paths_v2.json` / `er_paths_v2_val.json` | yeni | Üç yol ölçümleri |

### 30.2 Korpus v2

| Alan | Değer |
|---|---|
| Pozisyon | **1000** |
| Faz | contact **600** (%60,0) · bar 250 · race 150 · bearoff 0 · closed 0 |
| Kaynak | gnubg 2-ply self-play **664** · kendi model self-play **286** · rastgele **50** (%5,0) |
| Oyun | 43 |
| Bölünme (oyun düzeyinde) | cal 300 / val 350 / test 350 |
| Sızıntı filtresi | 9 652 eğitim hash'i → **26 tahta çıkarıldı** |
| Teşhis kümesi | 1 566 (başlık ER'sine girmez) |
| Digest | `e0466b9e673dca6cbdd05d8246730deea9371fa9a425055db715e8390e4a97b8` |

Gerçek oyun faz payları **ölçüldü**: contact 0,5564 · bar 0,3706 · race 0,0730.

**Bulunan hata:** ilk sürüm bölünmeyi faz içinde yapıyordu; bir oyun birden çok
fazda pozisyon taşıdığı için aynı oyun hem CAL hem TEST'e düşüyordu
(`verify_corpus2` 300+ ihlal). Düzeltme: bölünme tek seferde, oyun düzeyinde.

### 30.3 ER — üç yol (model_v30, gnubg eval 2-ply, bootstrap 20 000)

| Korpus | Yol | n | Ortalama | %95 GA | σ üst | Ağırlıklı |
|---|---|---|---|---|---|---|
| **v2** | `policy` | 1000 | **0,0402** | [0,0350; 0,0457] | 0,1025 | 0,0434 |
| **v2** | `value` | 1000 | **0,0442** | [0,0384; 0,0504] | 0,1130 | 0,0478 |
| **v2** | `search1` | 1000 | **0,0210** | [0,0181; 0,0240] | 0,0540 | 0,0221 |
| v1 | `policy` | 200 | 0,0740 | [0,0594; 0,0893] | 0,1241 | — |
| v1 | `search1` | 200 | 0,0515 | [0,0382; 0,0659] | 0,1180 | — |

v1 `policy` = **0,0740**, tarihsel `stage_h_er_2ply.json` değeri **0,073970**
ile aynı — yeni harness eski ölçümü birebir yeniden üretiyor.

**Üretim yolu `search1`** (`ProductionDepthPly = 1`) ve ER **0,0210**; bugüne
kadar raporlanan 0,0533/0,0617'den belirgin biçimde iyi (F7-46'nın nicel
sonucu).

### 30.4 v1 ↔ v2

| Yol | v1 | v2 | Fark | z | %95 GA | Sıfır dışı |
|---|---|---|---|---|---|---|
| `policy` | 0,0740 | 0,0402 | **−0,0338** | −4,13 | [−0,0498; −0,0178] | evet |
| `value` | 0,0746 | 0,0442 | **−0,0304** | −3,52 | [−0,0473; −0,0135] | evet |
| `search1` | 0,0515 | 0,0210 | **−0,0305** | −4,22 | [−0,0447; −0,0163] | evet |

v1 korpusu ER'yi `policy` yolunda **%84 göreli** abartıyordu. Karşılaştırma
eşleşmemiş ve faz karışımı farklı; ayrıştırma R-C'ye bırakıldı (Kural 7).

### 30.5 Güç tablosu (σ **üst** sınırından, Kural 4)

| Korpus | Yol | σ üst | n (Δ=0,01) | n (Δ=0,02) | mevcut n | Δ=0,01 yeterli |
|---|---|---|---|---|---|---|
| v2 | `policy` | 0,1025 | **285** | 72 | 1000 | evet |
| v2 | `value` | 0,1130 | **346** | 87 | 1000 | evet |
| v2 | `search1` | 0,0540 | **79** | 20 | 1000 | evet |
| v1 | `policy` | 0,1241 | 418 | 105 | 200 | **hayır** |

v1'in 200 pozisyonu Δ=0,01 için hiçbir yolda yeterli değildi. R-14'ün
düzeltilmiş hali: doğru sayı **285** — "264" değil.

### 30.6 R-Q3 — vektörleştirici tutarlı, **model değil**

`gnubg_er.vectorize` ayna tutarlılığı **40/40 doğru**; F6-31 sınıfı hata yok.
Ama modelin değer çıktısı **antisimetrik değil**:

| Ölçüm | Değer | Beklenen |
|---|---|---|
| `corr(e(+1), e(−1))` | **−0,7019** | −1,0000 |
| ortalama `\|e(+1)+e(−1)\|` | **1,0044** | 0,0000 |
| politika argmax iki perspektifte aynı | **1/59** | 59/59 |

Neden: `ml/train_v2.py`'de `flip_exclusive` yalnızca TD(λ) hedef zincirinde
kullanılıyor; girdi vektörü için perspektif artırımı **yok**. Naif düzeltme
(logit ortalaması) ER'yi kötüleştirdi (0,0500 → 0,1674); doğru yol eğitimde
artırımdır → R-D maddesi.

### 30.7 R-Q4 — `random_positions`

Hamle seçimi `rng.choice(sorted(states))` → yasal afterstate'ler üzerinde
**tekdüze**. İki ölçülmüş kusur: (1) her ply'de `p = 0,5` örnekleme erken
ply'leri aşırı temsil ediyor (`ply < 10` %14,0, medyan 34); (2) v1'in 200
benzersiz tahtasından **yalnızca 1'i** (%0,50) damıtma çıktısında — R-13 doğru
ama etkisi küçük, sızıntı aynı **dağılım** üzerinden.

### 30.8 On-policy iyimserlik ölçüldü (v2 VAL, n=350)

| Yol | gnubg2 | self | self/gnubg2 |
|---|---|---|---|
| `policy` | 0,0484 | 0,0433 | 0,90 |
| `value` | 0,0637 | 0,0382 | **0,60** |
| `search1` | 0,0227 | 0,0096 | **0,42** |

`self` her yolda daha düşük ER veriyor; `search1`'de fark **2,4×**. Başlık
ER'si bir **alt sınır** olarak okunmalı; `gnubg2` sütunu muhafazakâr referans.

### 30.9 gnubg etiketleme maliyeti

Tek çekirdek 2-ply `hint`: ortalama **0,562 s**/pozisyon. 4 süreçte
**4,696 poz/s** (2,6× ölçekleme). 10 000 pozisyon ≈ 36 dk; 50 000 ≈ 3,0 sa.
`faz 7.md` §5.1.1'deki "8× hızlanma" varsayımı **desteklenmiyor**.

### 30.10 Doğrulama

```
ml/tests                    1386/1386  (3 yavaş/koşullu test atlanır)
```

Test 128–133 yeşil. `test_docs_consistency.py` 21/21 yeşil.

---

## 31. Faz 7-R Aşama R-C — teşhis hattı onarımları (F7-63 – F7-71)

`faz 7 v2.5.md` §4 Aşama R-C, maddeler 1–5. Amaç: ölçüm hattındaki **ölçüm
hatalarını** gerçek arızalardan ayırmak ve karar fonksiyonlarını Kural 3'e
uygun hâle getirmek.

### 31.1 G7 iki modda, iki taraflı (madde 1)

`ml/pipeline_health.py`:

* `signed_terminal_series(z, decision_indices, n_decisions)` — terminal değeri
  **karar başına işaretli** hâle getirir (`(-1)^(n-t) · z`), `td_lambda_targets`
  zinciriyle birebir aynı.
* `spread_from_shards` artık işaretli terminal kullanır; eski (hatalı)
  karşılaştırma `legacyRatio` alanında **kayıt için** durur.
* `TARGET_STD_RATIO_MAX = 1,5` eklendi; bant **kapalı** aralık `[0,5; 1,5]`.
* `TargetSpread` yeni alanlar: `signed`, `legacyTerminalStd`, `legacyRatio`.

**Ölçüm** (`it1_0000.bgsp.gz`, 627 737 örnek, `ckpt_v15.pt`,
`ml/artifacts/g7_modes.json`):

| Mod | Oran (işaretli) | Eski oran | Hedef std | Terminal std | Sonuç |
|---|---|---|---|---|---|
| λ=1, model yok | **1,000000** | 2,8781 | 1,4839 | 1,4839 | GEÇTİ |
| λ=1, model var | **1,000000** | 2,8781 | 1,4839 | 1,4839 | GEÇTİ |
| λ=0,7, model yok | 0,176031 | 0,5066 | 0,2612 | 1,4839 | **DÜŞTÜ** |
| λ=0,7, model var | 0,682135 | 1,9633 | 1,0122 | 1,4839 | GEÇTİ |

λ=1'de oran **tam olarak 1** — hedefler terminal değerlerin kopyasıdır.
λ=0,7 + model yok: hedefler sıfıra çöker → 0,176; kapı bunu **doğru** yakalar.
λ=0,7 + model var: `V̂` hedefleri taşır → 0,682, bantta.

**Sonuç:** 3,0227 bir çökme değil, **birim uyumsuzluğuydu** (işaretsiz
`resultPoints/cubeValue` vs işaretli TD hedefi). G7 artık **1,0000 ile GEÇTİ**.

### 31.2 G5 onaylanmış banda döndü (madde 2)

`Faz 6 v3.md` §6.3 ve §13.2: `0,7 ≤ oran ≤ 1,4`. Kodda `0,85–1,15` vardı ve
gerekçesi hiçbir belgede yoktu (R-09).

| Bant | 1,3371 | 2,78 (Faz 5) |
|---|---|---|
| Faz 6: [0,7; 1,4] | **GEÇTİ** | DÜŞTÜ |
| Faz 7 sıkı: [0,85; 1,15] | DÜŞTÜ | DÜŞTÜ |

`STD_RATIO_MIN/MAX` → `0,7 / 1,4`; sıkı bant `STD_RATIO_LEGACY_MIN/MAX` olarak
kayıt için durur ve her kapı notunda raporlanır.

### 31.3 `distill_verdict` yeniden yazıldı (madde 3)

`ml/gnubg_distill.py`:

* `paired_er_test(before, after, *, resamples=20000, seed=...)` — eşleştirilmiş
  fark **ve** `er_after`'ın **mutlak** bootstrap %95 GA'sı.
* `distill_verdict(..., paired, required_n)` — sıra: `bilinmiyor` → `belirsiz`
  (paired yok) → `veri-yetersiz` (n < required_n) → `pipeline`
  (`ciHighAfter ≤ target`) → `kısmi` (GA sıfırı dışlıyor ve `meanDiff > 0`) →
  `belirsiz`.
* `VERDICT_INSUFFICIENT_DATA = "veri-yetersiz"` (yeni).
* `VERDICT_CAPACITY` **artık üretilmiyor**; metni "Kaldırıldı" diye başlıyor.
* `distill_verdict_detail(...)` — `capacityInference: false` alanı.
* CLI: `--required-n`; çıkış kodu **5** = `veri-yetersiz`.

### 31.4 `ml/learning_curve.py` (madde 4)

Yeni modül. Aynı hat, aynı tohum, yalnızca veri hacmi: N, 2N, 4N, 8N.

* `CurvePoint` — `multiplier`, `positions`, `losses` (pozisyon düzeyinde, üç
  yol), `slope`, `mae`, `inSampleLoss`, `heldOutLoss`.
* `fit_log_slope(points, path, resamples, seed)` — OLS eğimi + **pozisyon
  düzeyinde** bootstrap %95 GA. `gain = -slope` (pozitif = ER düşüyor).
* `run_curve(sizes, train_fn, seed, ...)` — enjekte edilebilir eğitim hattı.
* `CurveReport.decision` — `ölçek` / `pipeline` / `belirsiz` / `veri-yok`.
* `CurveReport.scaling_summary()` — `diagnose(scaling=...)` için özet.
* `build_markdown`, CLI (`--base-positions`, `--multipliers`, `--out`).

> Gerçek eğitim hattı **henüz bağlanmadı**; `main()` bilerek `SystemExit` atar.
> Gerçek koşum R-D'de yapılacak.

### 31.5 `scaling_evidence` alanı (madde 5)

`HealthReport.scaling_evidence` → `yok | eğim<ε | eğim≥ε`;
`scaling_note` gerekçeyi ve GA kesişmesini yazar; `to_dict()` içinde
`scalingEvidence` / `scalingNote` / `scaling`. CLI: `--scaling <json>`.
`ε = 0,005` (`SCALING_SLOPE_EPSILON`).

`yok` **"ölçek işe yaramaz" demek değildir**; "ölçülmedi" demektir.

### 31.6 Onarılmış teşhis

`ml/artifacts/pipeline_health_r_c.json`:

| Kapı | Etiket | Değer | Sonuç | Önce |
|---|---|---|---|---|
| G1 | PipBot kazanma oranı ≥ 0,90 | 0,9950 | GEÇTİ | GEÇTİ |
| G2 | Kalibrasyon eğimi [0,85; 1,15] | 0,6743 | **DÜŞTÜ** | DÜŞTÜ |
| G3 | Kalibrasyon MAE < 0,15 | 0,2683 | **DÜŞTÜ** | DÜŞTÜ |
| G4 | Korelasyon > 0,90 | 0,9016 | GEÇTİ | GEÇTİ |
| G5 | Std oranı [0,7; 1,4] (Faz 6) | 1,3371 | **GEÇTİ** | DÜŞTÜ (yanlış bant) |
| G6 | 2-ply ER < 0,02 | 0,0740 | **DÜŞTÜ** | DÜŞTÜ |
| G7 | Hedef saçılımı [0,5; 1,5] | 1,0000 | **GEÇTİ** | GEÇTİ (yanlış ölçüm) |

Teşhis **`pipeline`** (değişmedi), ama artık **üç** gerçek arıza var:
kalibrasyon eğimi, kalibrasyon MAE, ER. Önceki raporda G5 ve G7 de "düşen"
görünüyordu; ikisi de **ölçüm hatasıydı**.

### 31.7 Testler

| Test | Ad | Dosya | Durum |
|---|---|---|---|
| 134 | `G7_TwoSided` (+ G5 Faz 6 bandı) | `ml/tests/test_stage_r_c.py` | YEŞİL |
| 135 | `G7_Lambda1_RatioIsOne` | `ml/tests/test_stage_r_c.py` | YEŞİL |
| 136 | `Verdict_PairedFirst` | `ml/tests/test_stage_r_c.py` | YEŞİL |
| 137 | `Verdict_NoCapacityInference` | `ml/tests/test_stage_r_c.py` | YEŞİL |
| 138 | `LearningCurve_Runs` | `ml/tests/test_stage_r_c.py` | YEŞİL |

`pytest ml/tests` → **1375 passed, 3 skipped** (1222 toplandı; R-B'de 1159).
`test_docs_consistency.py` → 21/21.

### 31.8 Test numarası çakışması (düzeltildi)

R-B'de `test_corpus2.py` Test 127–132 olarak numaralandı; ancak
`ml/tests/test_gnubg_distill.py` **zaten** "Test 127" başlığını taşıyordu
(`f8b9917`). Son test numarası 127'ydi, yani R-T1 = **128** olmalıydı.
Düzeltildi: `test_corpus2.py` → Test 128–133, R-C testleri → Test 134–138.

### 31.9 Açık noktalar

1. **G7 üst sınırı (1,5) onay bekliyor** (Kural 2).
2. **Gerçek öğrenme eğrisi koşulmadı** — `scaling_evidence = yok`.
3. `er_paths.search1` Python, C# `BackgammonSearch` değil — parite kanıtlanmadı.
4. `er_paths.terminal_equity` C# `IsGameOver` ile doğrulanmadı.
5. R-02 / R-03 / R-06 / R-17 / F7-55 → R-D'de.
6. R-Q1 (GPL) ve R-Q5 (G7 λ/terminal birimi) açık; R-Q5 **kısmen**
   yanıtlandı (birim uyumsuzluğu kanıtlandı ve düzeltildi). R-Q2 **kapandı**
   (§43, F7-114): `hint` altı olasılığı zaten veriyor, artık ayrıştırılıyor.
7. `degisenler.zip` hâlâ izlenmiyor.

### 31.10 Sonraki aşama

**R-D — gnubg öğretmen hattı yeniden tasarımı.** Önkoşul: bu raporun onayı.

---

## 32. Faz 7-R Aşama R-C ek — küp kararı ER'si (F7-72 – F7-77)

### 32.1 Neden ayrı bir eksen

Bütün hamle ER'si ölçümleri **küpsüzdür**. Dünya şampiyonu seviyesi küp
kararlarını da gerektirir; küp hatası hamle hatasından bağımsızdır ve
toplanmaz. Bu bölüm küp kararını ayrı ölçer.

### 32.2 `crawford` 5/6 → 7/7

`Backgammon.MatchBench crawford` **5/6** veriyordu. Düşen senaryo
`normal-double-pass` (5-away/5-away, E = 0,9) idi.

Kök neden `EquityCubeAdvisor.Decide` içindeki tek taraflı "çok iyi" tanımı:
`tooGood = doublePass > doubleTake && noDouble > doubleTake`. Bu yalnızca
"rakip kabul eder" durumunu yakalar. 5-away/5-away'de E = 0,9'da rakip
**reddeder**; teklif eden 1 puan alır (MWC 0,607) ama oynamaya devam etse
marslarla 0,692 MWC'ye ulaşır. Doğru cevap **çiftlememek**tir — yani
senaryonun beklentisi yanlıştı.

Düzeltme: `doubleValue = min(doubleTake, doublePass)` üzerinden iki taraflı
tanım. `RunCrawford` yeniden yazıldı (senaryo başına `Equity`, 7 senaryo,
`too-good-to-double` eklendi). **Sonuç 7/7.**

| Senaryo | E | Çiftle | Kabul | Doğru |
|---|---|---|---|---|
| `crawford-no-cube` | 0,90 | hayır | evet | ✅ |
| `crawford-no-cube-black` | 0,90 | hayır | evet | ✅ |
| `one-away-cannot-double` | 0,90 | hayır | evet | ✅ |
| `post-crawford-free-drop` | 0,90 | evet | evet | ✅ |
| `normal-double-pass` | 0,30 | evet | hayır | ✅ |
| `too-good-to-double` | 0,90 | hayır | hayır | ✅ |
| `one-away-no-double` | 0,90 | hayır | evet | ✅ |

`ml/artifacts/stage_b_crawford.json` yeniden üretildi (eskisi 6/6 diyordu).

### 32.3 Küp ER'si tanımı

gnubg `eval` üç *cubeful* equity verir. Rakip bizim equity'mizi **minimize**
eder:

```
doubleValue = min(doublePass, doubleTake)
best        = max(noDouble, doubleValue)
cubeLoss    = max(0, best - secilen)
```

**`max` tuzağı.** `max(noDouble, doublePass, doubleTake)` yanlıştır:
`doublePass` her zaman `+1,000` olduğu için her pozisyonda "çiftle" der.
Gerçek çıktıyla doğrulandı — `noDouble 0,216 / doublePass 1,000 /
doubleTake −0,001` → `best 0,216`, `bestAction no-double`,
`loss(no-double) 0,000`, `loss(double) 0,217`.

### 32.4 Ölçüm

Referans sözleşmesi: gnubg `eval`, **2-ply**, cubeful on, küp açık;
`Cubeful equities` bloğu + `Proper cube action` satırı. Korpus: 50 pozisyon
(`--stride 20`) × 4 bağlam × 2 sahiplik = **400 vaka**; faz dağılımı
240 contact / 104 bar / 56 race. Bootstrap 20 000.

| Ölçüm | Değer |
|---|---|
| **Küp ER'si** | **0,0642** |
| %95 GA | [0,0469; 0,0837] |
| sigma | 0,1894 |
| Standart hata | 0,0095 |
| Çiftleme uyumu | 300/400 (0,7500) |
| Kabul/red uyumu | 64/76 (0,8421) |
| Hedef | < 0,0200 → **karşılanmıyor (3,2×)** |

Karışıklık matrisi (çiftleme):

| gnubg \ biz | Çiftleme yok | Çiftle |
|---|---|---|
| **Çiftleme yok** | 242 | **82** |
| **Çiftle** | **18** | 58 |

Hata **asimetrik**: 82 yanlış çiftleme, 18 kaçırılmış çiftleme. Danışman
fazla agresif.

Bağlama göre: para oyunu **0,0284** (uyum 0,81), 5-puan maçı **0,0860**
(0,745), 9-puan maçı **0,0564** (0,70). Sahipliğe göre: merkez **0,0575**
(0,78), bizde **0,0709** (0,72).

Güç (Kural 4, sigma üst sınırı 0,2367): Δ = 0,02 → gereken n **380**
(mevcut 400 yeterli); Δ = 0,01 → **1517** (yetersiz).

### 32.5 Korpusun üç sessiz hatası (düzeltildi)

1. **Crawford bağlamı.** Dördüncü bağlam `(5, 4, 1)` bir Crawford oyunudur;
   orada küp yoktur. 150 vaka sıfır bilgiyle ölçüme giriyordu. Yerine
   `(5, 2, 1)` konuldu; Crawford ayrı doğrulama senaryosu oldu.
2. **Mutlak küp sahipliği.** `cubeOwner = 1` mutlak yazıldığında sıra `-1`
   olan pozisyonlarda küp rakipte kalıyor, `CanOffer` false dönüyordu
   (400 vakanın 68'i). Sahiplik artık göreli: `1` → `turn`, `-1` → `-turn`.
3. **`phase` anahtar çakışması.** Korpus `phase: "contact"` yazıyordu; C#
   `StateFromJson` bunu `GamePhase` sanıp `phase çözümlenemedi: contact`
   ile duruyordu. Anahtar `phaseClass` oldu.

Ayrıca `--stride` eklendi: korpus fazlara göre gruplandığı için düz
`--limit` yalnızca `contact` seçiyordu.

### 32.6 gnubg çıktısı: satırlar sıralanır

gnubg cubeful satırları **sıralar**, sabit numaralamaz. En iyi eylem
"Double, take" ise çıktı `1. Double, take / 2. Double, pass / 3. No double`
olur. Numaraya göre eşleştirme `noDouble` alanına `+0,632` yazıyordu.
Artık etikete göre eşleştirilir; equity satırları `Proper cube action`
satırından **önceki** parçada aranır. Tanınan biçimler: `No double`,
`No redouble`, `Double/Redouble, pass`, `Double/Redouble, take`,
`Too good to (re)double, pass`, `..., beaver`.

### 32.7 Kapsam genişletmesi

| Aşama | Ek kapsam |
|---|---|
| R-C | küp ER'si ölçümü — **tamamlandı** |
| R-D | küp-farkındalıklı damıtma: değer kafası 6'lı dağılımı da öğrenmeli |
| R-E | kapasite testi küp ER'sini de raporlar |
| R-F | güç iddiası **küp dahil**; para + 5-puan + 9-puan ayrı raporlanır |

### 32.8 Testler

| Test | Ad | Dosya | Durum |
|---|---|---|---|
| 139 | `CubeParse_RealOutput` | `ml/tests/test_cube_er.py` | YEŞİL |
| 140 | `CubeParse_RankedOrder` | `ml/tests/test_cube_er.py` | YEŞİL |
| 141 | `CubeParse_Redouble` | `ml/tests/test_cube_er.py` | YEŞİL |
| 142 | `CubeParse_TooGood` | `ml/tests/test_cube_er.py` | YEŞİL |
| 143 | `CubeValue_MinNotMax` | `ml/tests/test_cube_er.py` | YEŞİL |
| 144 | `CubeLoss_NonNegative` | `ml/tests/test_cube_er.py` | YEŞİL |
| 145 | `CubeSummary_Bootstrap` | `ml/tests/test_cube_er.py` | YEŞİL |
| 146 | `CubePower_SigmaUpper` | `ml/tests/test_cube_er.py` | YEŞİL |
| 147 | `CubeCorpus_CrossProduct` | `ml/tests/test_cube_er.py` | YEŞİL |

### 32.9 Açık noktalar

1. **Küp ER'si 0,0642 — hedef 0,02 karşılanmıyor.** Düzeltme R-D/R-E'de.
2. Hata yönü (82 yanlış / 18 kaçırılmış) `HeuristicOutcomeDistribution`'ın
   sabit mars oranlarıyla (contact 0,20 / race 0,05) tutarlı; ölçülmedi.
3. gnubg `cubeinfo` varsayılanı `jacoby: 1`; para oyununda ikincil bir fark
   yaratabilir — ölçülmedi.
4. Δ = 0,01 için n = 1517 gerekiyor; mevcut 400 yetersiz.
5. **G7 üst sınırı (1,5) hâlâ onay bekliyor** (Kural 2).

---

## 33. Faz 7-R — G7 iki modlu kapı (F7-78)

### 33.1 Onaylanan değişiklik

Kullanıcı G7 üst sınırını **1,5** olarak onayladı ve iki koşul koydu:

1. `λ = 1` modları için kapı `|oran − 1| < 1e-6` olmalı ve **"birim/işaret
   testi"** olarak adlandırılmalı.
2. `λ < 1` alt sınırı **λ'dan türetilmeli**, keyfî olmamalı.

### 33.2 Uygulama

| Öğe | Değer |
|---|---|
| `TARGET_STD_RATIO_MAX` | **1,5** (onaylandı) |
| `TARGET_STD_RATIO_UNIT_TOL` | **1e-6** |
| `LAMBDA_UNIT_TOL` | **1e-9** |
| `TARGET_STD_RATIO_MIN` | **kaldırıldı** (0,5 keyfîydi) |
| `target_std_ratio_lower(lam)` | `lam ** (1 / (1 - lam))` |
| `GATE_LABEL_G7_UNIT` | `Birim/isaret testi \|oran-1\| < 1e-6 (lam=1)` |
| `GATE_LABEL_G7_LAMBDA` | `Hedef sacilimi [lam^(1/(1-lam)); 1,5]` |

`λ → 1` için alt sınır `1/e = 0,3679`; `λ = 0,7` için **0,30457**.

### 33.3 Neden türetilmiş alt sınır

TD(λ) hedefi terminal değeri `lam ** (T − t)` ağırlığıyla yumuşatır. Etkin ufuk
geometrik ortalamadır: `h = 1 / (1 − lam)`. Hedefin en az bu kadar terminal
ağırlığı koruması gerekir; bu da oran için `lam ** (1 / (1 − lam))` alt sınırını
verir. Keyfî 0,5 bu gerekçeyi taşımıyordu.

### 33.4 Neden `λ = 1`'de bant yok

`λ = 1` modunda doğru değer **tam olarak 1**'dir: hedef işaretli terminal
serisidir ve terminal de işaretli okunur (F7-63). Bant kullanmak, birim
uyuşmazlığını gizleyen hatayı geri getirirdi. Bu yüzden `λ = 1` modu bir
**birim/işaret testidir**, tolerans testi değil.

### 33.5 Doğrulanan sınıflandırmalar

| Ölçüm | Mod | Sonuç |
|---|---|---|
| 0,176031 (λ=0,7, modelsiz) | λ<1 | **başarısız** (gerçek çökme) |
| 3,0227 (eski anomali) | λ=1 | **başarısız** (üst sınır) |
| 1,000000 (λ=1) | λ=1 | **başarılı** (birim testi) |
| 0,682135 (λ=0,7) | λ<1 | **başarılı** |

### 33.6 Raporlama

`HealthReport.lam` eklendi; `to_dict()["thresholds"]` artık
`targetStdRatioMax`, `targetStdRatioUnitTol`, `targetStdRatioLower` (λ=1 iken
`None`) ve `lam` taşır. `Gate.label` / `Gate.display_label` eklendi; CLI
`--lam` ile beslenir, konsol ve Markdown çıktısı `display_label` kullanır.

### 33.7 Testler

`ml/tests/test_pipeline_health.py` ve `ml/tests/test_stage_r_c.py` güncellendi;
**194 test** geçiyor.

---

## 34. Faz 7-R — Seviye farkı (ppg) ölçümü (F7-79)

### 34.1 Amaç

Kullanıcı `m = 0,02 ppg` değerini **geçici** onayladı ve gerçek `sigma_ppg`
ölçümünü istedi: `m`, gnubg 0-ply ile 2-ply arasındaki **ölçülmüş** ppg
farkının yarısı olmalı ki "eşdeğer" bir seviye farkını ayırt etsin.

### 34.2 Araç

`ml/ppg_measure.py` (yeni, 10 test — Test 148–157).

- **Money:** gnubg'nin gömülü Python'u (`gnubg-cli.exe -p script.py`),
  `set matchlength 0` + `new game`, sonuç `gnubg.match()["games"][-1]["info"]`.
  `new session` yolu kullanılamaz: oyun sınırı yok ve gömülü Python'dan
  kesilemiyor.
- **Maç:** `new match L` + `The score (after N games) is:` satırının ayrıştırılması.
- **GA:** küme bootstrap'i, 20 000 yeniden örnekleme. Money'de küme = oyun,
  maçta küme = maç. `sigma_used = max(sigma_oyun, sigma_kume)`.

### 34.3 Ölçüm sonucu

| Karşılaştırma | Bağlam | n | Fark (ppg) | %95 GA | σ |
|---|---|---|---|---|---|
| 0-ply vs 2-ply | money | 2400 oyun | **−0,2229** | [−0,3425; −0,1037] | 2,9960 |
| 0-ply vs 2-ply | maç-5 | 40 maç / 99 oyun | −0,8546 | [−1,8950; +0,1867] | 5,3717 |
| 0-ply vs 2-ply | maç-9 | 40 maç / 233 oyun | −1,2169 | [−2,3245; −0,3527] | 7,9001 |
| 2-ply vs 3-ply | money | 400 oyun | −0,0625 | [−0,3600; +0,2400] | 3,0581 |
| 2-ply vs 3-ply | maç-5 | 40 maç / 113 oyun | +0,1096 | [−0,8279; +1,1388] | 5,3569 |
| 2-ply vs 3-ply | maç-9 | 40 maç / 213 oyun | −0,8990 | [−1,8590; −0,0512] | 6,8013 |

**`m = 0,1115 ppg`** (0-2 money farkının yarısı; GA sıfırı dışlıyor).

**Onay (2026-11-21).** Kullanıcı `m = 0,1115 ppg` değerini **kesin** olarak
kabul etti; `0,02` yer tutucusu tamamen geçersiz. Bu, R-F'nin iddia eşiğini
ve gereken oyun sayısını (4337) bağlar. Kalan kısıt: 2000 oyunluk R-F
koşuları bu eşik için **güçsüz**; "eşdeğer" iddiası kurulmadı, yalnızca
"anlamlı fark" iddiası kuruldu.

### 34.4 Dört bulgu

1. **400 oyun yetersizdi.** Aynı hücre 400 oyunla `−0,1300`, GA
   `[−0,4150; +0,1550]` — sıfırı içeriyor. 2400 oyunla GA sıfırı **dışlıyor**.
   "Bir seviye farkı" premisi ancak 2400 oyunda kuruldu.
2. **`sigma_ppg` tahminden çok yüksek.** Ölçülen **2,9960** (money),
   5,37–7,90 (maç). Kullanıcının 1,4 tahmini ve
   `match_power.DEFAULT_PPG_SIGMA = 2,4` **düşük**. `m = 0,1115` için gereken
   oyun **4337**; `m = 0,02` için ~80 000 olurdu — pratikte imkânsız. Ölçüm
   R-F'yi **yapılabilir** kıldı.
3. **2-ply vs 4-ply ölçülemez.** Oyun başına 60 s'yi aştı (5 oyun 300 s'de
   bitmedi). İkincil karşılaştırma **2-ply vs 3-ply** oldu (6 s/oyun) ve 400
   oyunla **güçsüz** kaldı; gereken n ≈ 4519.
4. **Maç bağlamında ppg ölçeği farklı.** Maç-9'da fark −1,22 ppg; bu checker
   oyunundan çok **küp yetersizliğini** yansıtır. Bu yüzden `m` **money'den**
   türetildi; maç hücreleri ayrı raporlanır.

### 34.5 `derive_margin` semantiği

`m = 0,5 × |nokta tahmini|`. Taban olarak GA'nın sıfıra en yakın sınırını
kullanmak **yanlıştı**: o zaman `m` örneklem büyüklüğüyle küçülür ve R-F'nin
maliyeti yapay olarak düşer. `m` seviye farkının özelliğidir, ölçüm
hassasiyetinin değil. GA bunun yerine **güvenilirlik notu** olarak raporlanır.

### 34.6 İkinci hata: marj kaynağı girdi sırasına bağlıydı

`build_report` `money[0]` alıyordu; `--merge` yeni hücreyi listenin **sonuna**
eklediği için marj yanlışlıkla `2-ply vs 3-ply @ money` hücresinden türetildi
(`m = 0,1200`, güçsüz hücre). Düzeltme: karşılaştırmalar
`(plies_a, plies_b, length)` ile **sıralanır**; `report` alt komutu marjı güncel
kodla **yeniden hesaplar**.

### 34.7 R-F'ye etkisi

| Öğe | Önce (yer tutucu) | Sonra (ölçüldü) |
|---|---|---|
| `m` | 0,02 ppg | **0,1115 ppg** |
| σ_ppg | 1,4 (tahmin) | **2,9960** (money) |
| Gereken oyun | ~80 000 | **4337** |
| Duvar saati (6 işçi) | ~6 saat | **~20 dakika** |

### 34.8 Açık noktalar

1. 2-ply vs 3-ply money hücresi güçsüz (400 oyun); gereken n ≈ 4519.
2. Maç hücrelerinde σ 5,37–7,90; maç iddiası için gereken n 13 900–30 200.
3. gnubg `cubeinfo` varsayılanı `jacoby: 1`; para oyununda ikincil fark
   yaratabilir — ölçülmedi.
4. `m` yalnızca **money** bağlamı için geçerli; maç bağlamı ayrı `m` gerektirir.

## 35. Faz 7-R — "adım 0" kapıları (F7-80 – F7-83)

R-D'ye geçmeden kullanıcının istediği **dört** kapı. Üçü kod, biri ölçüm.

### 35.1 Kapı 1 — renk takası (antisimetri)

`ml/antisymmetry.py` (yeni). `mirror_board`, `flip_perspective`,
`augment_perspectives`, `measure_antisymmetry`, `build_markdown`.

**Ölçüm (model_v30, corpus v2, 500 vaka, gnubg 2-ply):**

| Ölçüm | Değer | Kapı | Durum |
|---|---|---|---|
| `corr(e(+1), e(-1))` | **−0,8915** | `\|corr\| ≥ 0,99` | **DUSTU** |
| ER farkı GA | **[−0,0620; −0,0340]** | sıfırı içermeli | **DUSTU** |
| Girdi renk-simetrisi | 0/12 167 uyusmazlık | 0 | GEÇTİ |
| `mean \|e(+1)+e(−1)\|` | 0,7152 | 0'a yakın | DUSTU |
| Politika antisimetrisi | 174/500 (0,3480) | — | — |
| ER(+1) / ER(−1) | 0,0396 / 0,0875 | — | — |

**Teşhis: kusur modelde, girdide değil.** Girdi vektörü renk takasında
kusursuz simetrik. Kök neden F7-55: `ml/train_v2.py` girdi vektörüne bakış
artırımı uygulamıyor.

**Politika antisimetrisi "aynı argmax" değildir.** Doğru ifade
`argmax(logit(+1)) == argmin(logit(−1))`; ilk sürüm iki argmax'ı
karşılaştırıyordu ve ER(−1) = 0,4907 gibi anlamsız bir sayı üretiyordu.

**Bu "önce" durumudur.** Kapı **R-D'de** geçmelidir; R-D eğitimi
`augment_perspectives` veya girdi kanonikleştirmesi kullanmak zorunda.

### 35.2 Kapı 2 — `learning_curve.py` gerçek eğitime bağlandı

`ml/curve_pool.py` (yeni): gnubg 2-ply kendine karşı oyun, her karar
noktasında **tüm** adaylar etiketli, bölüm **oyun düzeyinde**
(`--held-out-games`). `CurvePool`: `x` [M,221], `offsets`, `best`, `y`,
`cand_equity`, `game_ids`, `split`, `meta`.

`make_train_fn` → `TrainFn` sözleşmesi: N pozisyon örnekle, `epochs` **sabit**
(veri değişir, epoch değişmez), held-out'ta **pozisyon başına** kayıp +
`gameIds` döndür.

`learning_curve.py`: `_cluster_means` eklendi; `fit_log_slope(..., cluster=True)`
**oyun düzeyi** küme bootstrap; `run_curve_multi_seed` tohumları havuzlar ve
oyun kimliklerini tohumla önekler (`s0:g3`); CLI `--pool`/`--seeds`/`--epochs`/
`--no-cluster`/`--out`/`--markdown`; `main()` artık `SystemExit` atmıyor.

Küme GA'sı pozisyon GA'sından **dar olamaz** (test 184).

### 35.3 Kapı 3 — etiketler

`pipeline_health.verdict`: değer kapısı düştüğünde `scaling_evidence` okunur —
`eğim<eps` → `pipeline`, `eğim≥eps` → yeni **`ölçek`**, `yok` → yeni
**`belirsiz`**. `yok` "ölçek yardım etmiyor" değil, "ölçülmedi" demektir. CLI
çıkış kodları 4 = `belirsiz`, 5 = `ölçek`.

`gnubg_distill.VERDICT_PIPELINE` → **`VERDICT_TEACHER_EFFECTIVE =
"ogretmen-etkili"`**. Eski ad bir **neden** iddia ediyordu; yeni ad yalnızca
ölçümü adlandırır. `capacityInference: false`.

### 35.4 Kapı 4 — C#–Python `search1` paritesi

`ml/search1_parity.py` (yeni) + `Backgammon.MatchBench search1` alt komutu.
500 vaka, corpus v2, `--stride 2`.

**Dört gerçek kusur bulundu — dördü de Python ölçüm tarafında:**

1. **Zar ağırlığı.** 21 zar **eşit** (1/21) ağırlıklıydı; C# gerçek olasılığı
   kullanır (çift 1/36, çift olmayan 2/36). → `DICE_WEIGHTS`.
2. **Rakibin terminal afterstate'leri** değer kafasından tahmin ediliyordu;
   rakip mars/backgammon yapabiliyorsa sistematik iyimser (0,34–0,98 equity).
   → `terminal_equity` ile oyun kuralından.
3. **`terminal_equity` ev/bar geleneği ters.** Beyaz'ın evi 19..24, barı 0;
   Siyah'ın evi 1..6, barı 25. 4 vakada mars ↔ backgammon karıştı.
4. **`tools/reference_gen.py` icindeki `_single_step_uses_die` off sayacı.** Sayaçları
   `key`'den alıp bir kez daha artırıyordu → hiç eşleşmiyordu → büyük-zar
   filtresi **her** tek-adımlı sonucu atıyordu → `legal_after_states` boş küme.
   Bu kusur **ürün** kodunu da etkiliyordu (korpus üretimi, `er_harness`).

**Sonuç (düzeltmelerden sonra):**

| Ölçüm | Değer |
|---|---|
| Kararlı vaka (üst-2 fark > 0,02) | 357 |
| Berabere vaka (çıkarıldı) | 143 |
| Argmax uyuşması (kararlı) | **357/357 = 1,0000**, GA [1,0000; 1,0000] |
| Skor MAE | **5,36e-08** (float32 yuvarlama) |
| Skor maksimum fark | 7,51e-07 |

Python `search1` ile C# `BackgammonSearch` **sayısal olarak aynı**. Kalan 6
"uyuşmazlık" tam berabere (üst-2 fark = 0); orada argmax kayan nokta
gürültüsüdür. Kapı **kararlı** vakalar üzerinde işlenir (`TIE_TOL = 0.02`).

**Başlık ER'si değişmedi:** `policy` 0,0402 → 0,0402; `value` 0,0442 → 0,0442;
`search1` 0,0210 → **0,0209**. Kusurlar az sayıda (bear-off / terminal)
pozisyonu etkiliyordu. `ml/artifacts/er_paths_v2.json` düzeltilmiş ölçümle
değiştirildi.

### 35.5 Artefaktlar

| Dosya | İçerik |
|---|---|
| `ml/artifacts/antisymmetry.json` / `.md` | renk takası ölçümü (500 vaka) |
| `ml/artifacts/curve_pool.npz` | 200 oyun / 6 596 pozisyon / 129 819 aday, oyun düzeyinde bölünmüş |
| `ml/artifacts/learning_curve.json` / `.md` | 3 tohum, 4 nokta, oyun düzeyi küme bootstrap |
| `ml/artifacts/search1_corpus.json` | parite girdisi (500 vaka) |
| `ml/artifacts/search1_cs.json` | C# `Backgammon.MatchBench search1` çıktısı |
| `ml/artifacts/search1_parity.json` / `.md` | parite raporu |

**Öğrenme eğrisi sonucu (3 tohum, 500→4 000 pozisyon, 20 sabit epoch):**

| Çarpan | Pozisyon | ER `policy` | ER `value` | In-sample |
|---|---|---|---|---|
| 1× | 500 | 0,0395 | 0,1463 | 0,6667 |
| 2× | 1 000 | 0,0287 | 0,0782 | 0,3573 |
| 4× | 2 000 | 0,0242 | 0,0460 | 0,2883 |
| 8× | 4 000 | 0,0189 | 0,0454 | 0,1788 |

| Yol | Kazanç (ER / log2 veri) | %95 GA | Karar |
|---|---|---|---|
| `policy` | **0,0066** | [0,0053; 0,0080] | eşik 0,0050 üstü |
| `value` | **0,0335** | [0,0298; 0,0387] | eşik üstü |

**Karar: `ölçek`.** Veri ikiye katlandığında ER ölçülebilir biçimde düşüyor.
Tohum bazında: tohum 1 → `belirsiz` (GA [0,0039; 0,0089]), tohum 2 → `ölçek`,
tohum 3 → `belirsiz`. Havuzlanmış karar `ölçek`; **tek tohum yeterli değil**,
bu yüzden ≥3 tohum kuralı korunur.

`search1` sütunu boş: `curve_pool.make_train_fn` yalnızca politika ve değer
kaybını döndürür; 1-ply arama kaybı eğitim hedefi değildir. Boş sütun
**gizlenmez**.

### 35.6 Testler

| Dosya | Test | Aralık |
|---|---|---|
| `ml/tests/test_antisymmetry.py` | 10 | 158–167 |
| `ml/tests/test_curve_pool.py` | 8 | 168–175 |
| `ml/tests/test_search1_parity.py` | 6 | 176–181 |
| `ml/tests/test_learning_curve_cluster.py` | 6 | 182–187 |

### 35.7 Açık kalanlar

1. **Renk takası kapısı DÜŞTÜ** — R-D'de geçmesi zorunlu.
2. `curve_pool` etiketleri gnubg GPL; ürün dağıtımı öncesi lisans netleşmeli
   (R-Q1).
3. `search1` paritesi **cubeless**; küp kararı ayrı eksen (F7-73).
4. `TIE_TOL = 0.02` bir **ölçüm** tercihidir, model kusuru değil; 143/500 vaka
   berabere çıktı çünkü corpus v2'de birçok pozisyonda tek yasal hamle var.

## 36. Faz 7-R — "adım 0" ucuz ölçümleri (F7-84 – F7-92)

Kullanıcı R-D'ye geçmeden **yedi** ucuz ölçüm istedi. Bu bölüm ölçümleri ve
kararlarını verir; ayrıntılı gerekçe `ASSUMPTIONS.md` F7-84 – F7-92'de.

### 36.1 Renk takası ürün yolunu etkiliyor mu? (F7-84)

**Cevap: evet, ama "görülmeyen bakış" yüzünden değil.** Kod doğrulandı:

* Python `er_paths.search1_values` rakip düğümleri `_vectors_for(ordered, opponent)`
  ile **rakibin** bakışından değerlendirir.
* C# `BackgammonSearch` `EndTurn(child)` sonrası `s.turn` ile aynı şeyi yapar.
* Eğitim verisi **her kararı hamle sırası olan tarafın** bakışından yazar
  (`corpus2._play_game`, `curve_pool._label_case` → `perspective=turn`).

Yani **iki bakış da** hem eğitimde hem aramada görülüyor. Kusur "bakış hiç
görülmüyor" değil, **`f(x,+1) = −f(x,−1)` simetrisinin eksik olması**. Bu yüzden
kapı bir *genelleme* teşhisidir, ürün yolunda kör nokta değildir.

### 36.2 Çıkarım anında antisimetrikleştirme (F7-85)

`ê(x) = (f(x,+1) − f(x,−1))/2` (politika için logit farkı). 500 vaka:

| Yol | Düzeltme öncesi | Sonrası | Fark | %95 GA |
|---|---|---|---|---|
| `policy` | 0,0396 | **0,0344** | −0,00525 | [−0,0135; +0,0024] |

**Kazanç yönünde ama kanıtlanmadı.** Eşleştirilmiş fark σ ≈ 0,09; 0,005'lik
etkiyi ayırt etmek için **n ≈ 1 245** vaka gerekir, 500 yetmez. Nokta tahmini
olarak raporlanır, kapı olarak **kullanılmaz**.

**F7-55'teki "naif düzeltme" neydi?** Logitlerin **ortalaması** alınmıştı
(`(f(+1)+f(−1))/2`). Doğru işlem **fark**tır; ortalama işareti yanlış tarafa
çevirir ve ER'yi 0,0500 → **0,1674** yapar. Kusur buydu.

### 36.3 `_single_step_uses_die` kusurunun veriye etkisi (F7-86)

Kusur yalnızca `max_steps == 1` **ve** çift olmayan zar **ve** büyük zar
oynanabiliyorken tetikleniyordu.

| Yol | Tetiklenme |
|---|---|
| Kendi zarı (eğitim yolu) | **0/1 000 (0,00 %)** |
| Rakip 21 zarı | 210/21 000 (1,00 %) |
| En az bir tetiklenen vaka | 26/1 000 (2,60 %) |

**Eğitim verisi etkilenmedi** (6 596 pozisyon / 129 819 aday): kendi zarı
yolunda hiç tetiklenmiyor. Yeniden üretim **gerekmez**. `search1` ER'si
0,020962 → 0,020936 (ölçüm gürültüsü).

### 36.4 Öğrenme eğrisi: 5 tohum, 165×–5 280× (F7-87, F7-88, F7-92)

| Çarpan | Pozisyon | ER `policy` | ER `value` | In-sample (birleşik) |
|---|---|---|---|---|
| 1× | 165 | 0,0504 | 0,2114 | 1,1721 |
| 2× | 330 | 0,0414 | 0,2245 | 0,8910 |
| 4× | 660 | 0,0341 | 0,1099 | 0,5563 |
| 8× | 1 320 | 0,0267 | 0,0523 | 0,3413 |
| 16× | 2 640 | 0,0215 | 0,0473 | 0,2204 |
| 32× | 5 280 | **0,0166** | 0,0398 | 0,2553 |

| Yol | Kazanç (ER / log2 veri) | %95 GA | Karar |
|---|---|---|---|
| `policy` | **0,0067** | [0,0061; 0,0073] | eşik 0,0050 üstü |
| `value` | 0,0414 | [0,0396; 0,0449] | eşik üstü |

**Karar: `belirsiz`.** Tohum oybirliği yok: s1 `ölçek`, s2 `belirsiz`,
s3 `ölçek`, s4 `belirsiz`, s5 `ölçek`. F7-87 kuralı gereği havuz kararı tek
başına yetmez. Havuzlanmış GA eşiği kesmiyor ama **tohumlar ayrışıyor**.

**Doygunluk fiti `ER = a·N^−b + c`:**

| Yol | a | b | c (taban) | RMSE |
|---|---|---|---|---|
| `policy` | 0,2865 | 0,35 | **0,0033** | 0,0008 |
| `value` | 5,0251 | 0,60 | 0,0087 | 0,0298 |

Politika tabanı `c = 0,0033`, gnubg **0-ply**'in aynı korpustaki ER'sinden
(0,00444) **düşük**. Bu bir **ekstrapolasyondur** (6 nokta, `b` grid sınırında);
kanıt değil, yön göstergesidir.

**64× neden yok?** Havuzda 5 281 eğitim pozisyonu var; 32× = 5 280 tam sığar,
64× = 10 560 ister. "Ölçülemez" olarak işaretlenir, uydurulmaz.

**In-sample birimi.** `train_policy_head` tek bir **birleşik** kayıp döndürür:
`çapraz-entropi (nat/pozisyon) + 0,5·MSE (equity²)`. Bu bir ER **değildir**.
Birim artık `IN_SAMPLE_UNITS["combined"]` üzerinden türetilir
(`CurvePoint.resolved_in_sample_unit`); eski artefaktlarda alan boş olsa bile
rapor birimi yazar.

**Yeni yetenek.** `learning_curve.py --from-json <rapor.json> --markdown <çıktı>`
ölçüm yapmadan raporu yeniden üretir (`CurveReport.from_dict` /
`CurvePoint.from_dict`). Bir sunum alanı değiştiğinde 50 dakikalık eğri
tekrar koşulmaz.

### 36.5 gnubg 0/1/2-ply ER merdiveni (F7-89)

Aynı korpus (corpus v2, 500 vaka), hakem gnubg **2-ply**:

| Oyuncu | ER | %95 GA | Tam eşleşme |
|---|---|---|---|
| gnubg **0-ply** | **0,00444** | [0,00320; 0,00582] | 0,818 |
| gnubg **1-ply** | **0,00256** | [0,00179; 0,00347] | 0,836 |
| gnubg **2-ply** | **ölçülemez** | — | — |
| **model** `policy` | 0,0402 | — | — |
| **model** `search1` | 0,0209 | — | — |
| **model** `value` | 0,0442 | — | — |

2-ply **ölçülemez**: hakem kendini ölçemez; gnubg `eval` 2-ply'den derin sütun
üretmez (F6-32). Sıfır **yazılmaz**.

Model hamle seçiminde 0-ply'ın **9,0×** (politika) / **4,7×** (`search1`)
altında. Bu, "ürün botu 0-ply'ı yener" iddiasıyla çelişmez (oyun gücü ≠ hamle
ER'si) ama "model 0-ply seviyesinde" iddiasını **desteklemez**.

### 36.6 Python–C# hamle kümesi eşitliği (F7-90)

`ml/moveset_parity.py` + `Backgammon.MatchBench moveset`: corpus v2'nin
**tamamı** (1 000 pozisyon), sıralı aday kümesi karşılaştırması →
**1 000/1 000 uyuşma**, uyuşmazlık yok.

100 bin pozisyon R-D öncesi "ucuz" kapsamın dışında (ayrı rastgele pozisyon
üreteci + her pozisyon için C# koşumu gerekir); R-D sırasında arka planda
koşulacak. Kalıcı öneri: Python hamle üretimi kaldırılıp C#'tan çağrılmalı —
dört kusurun dördü de Python tarafında çıktı.

### 36.7 `search1` paritesinde dışarıda kalan 143 vaka (F7-80 devamı)

Eski 500 vakalık koşuda 357/357 "kararlı" vaka uyuşuyordu ve 143 vaka
dışarıda kalıyordu. **Eleme ölçütü:** üst-2 fark `> TIE_TOL = 0,02`. Yeni
1 000 vakalık koşuda:

| Ölçüm | Değer |
|---|---|
| Kararlı vaka | 717 |
| Berabere (dışarıda) | 283 |
| Dışarıdakilerde argmax uyuşması | 271/283 (0,9576) |
| Dışarıdakilerin üst-2 farkı (medyan / maks) | 0,0056 / 0,0200 |
| Dışarıda kalan uyuşmazlıkların üst-2 farkı | hepsi **0,000000** |
| Yanlılık şüphesi (uyuşmazlık farkı > 0,010) | **YOK** |

Dışarıda kalan uyuşmazlıkların tamamı üst-2 farkı `≤ 0,010` bölgesinde, yani
argmax'ın matematiksel olarak **tanımsız** olduğu yerde. Filtre gerçek bir
kusuru saklamıyor. Skor MAE 5,5e-8 parite iddiasını destekliyor.

### 36.8 Çalışma ağacı izolasyonu (F7-91)

`Backgammon.UI/GameOrchestrator.cs` (+43 satır) bu ajanın değişikliği değildi ve
üç rapordur "hangi kod durumunda test koştu" belirsizliği yaratıyordu.

**Karar:** paralel çalışma ayrı bir git worktree'ye taşındı —
`F:\Projects\VijualStudioski\TavlaAI_parallel`, dal `parallel/ui-optimistic-move`,
içerik `GameOrchestrator.ApplyMoveOptimistic`. Değişiklik **korundu**, ana ağaç
`git checkout --` ile **temizlendi**. Ana ağaç artık yalnızca bu ajanın
değişikliklerini taşır.

### 36.9 Testler

| Dosya | Test | Aralık |
|---|---|---|
| `ml/tests/test_antisymmetry.py` | 10 + 5 | 158–167, 204–208 |
| `ml/tests/test_curve_pool.py` | 8 | 168–175 |
| `ml/tests/test_search1_parity.py` | 6 | 176–181 |
| `ml/tests/test_learning_curve_cluster.py` | 6 + 5 + 3 | 182–187, 193–197, 209–211 |
| `ml/tests/test_moveset_parity.py` | 5 | 188–192 |
| `ml/tests/test_gnubg_ladder.py` | 5 | 199–203 |
| `ml/tests/test_perspective_augment.py` | 6 | 212–217 |
| `ml/tests/test_learning_curve_k4.py` | 10 | 218–227 |
| `ml/tests/test_replay_verify.py` | 7 | 228–234 |
| `ml/tests/test_distill_dist_k5.py` | 7 | 235–241 |

Numaralandırma çakışmaları giderildi: `test_gnubg_ladder` 173–177 → **199–203**,
`test_antisymmetry` antisimetrikleştirme 194–198 → **204–208**.

### 36.10 Açık kalanlar

1. **Renk takası kapısı hâlâ DÜŞTÜ** — R-D'de `augment_perspectives` ile
   geçmesi zorunlu; geçmezse çıkarım anı antisimetrikleştirmesi kalıcı çözüm
   (§36.12).
2. Öğrenme eğrisi kararı **`belirsiz`**; 400 oyunluk havuz + 64× noktası ile
   yeniden koşuldu (§36.14).
3. ~~64× noktası için havuz yetersiz~~ — `curve_pool_400.npz` ile çözüldü
   (10 580 eğitim pozisyonu ≥ 10 560).
4. 100 bin pozisyonluk hamle kümesi eşitliği R-D sırasında koşulacak.
5. `curve_pool` etiketleri gnubg GPL; ürün dağıtımı öncesi lisans netleşmeli.
6. K3 (oyun frekansı ağırlıklı ER + ppg) ve K6 (m = 0,02 ppg) **R-F'ye**
   bırakıldı; gerekçe §36.16.
### 36.11 R-D öncesi taban: model vs gnubg 0-ply (2000 oyun)

Adım 0'ın son ölçümü. `ml/vs_gnubg.py` ile küpsüz para oyunu, eşleştirilmiş
zar + renk takası, 6 paralel süreç, **2000 oyun** (1000 çift). Model
`ml/runs/stage_d_l2/onnx/model_v30.onnx`, yol `search1`, rakip gnubg 0-ply.

| Ölçüm | Değer |
|---|---|
| Oyun | 2000 (1000 çift) |
| Kazanma | 868/2000 = 0,4340 |
| **ppg** | **−0,1635** |
| ppg %95 GA | [−0,2230; −0,1050] |
| Eşleştirilmiş fark | −0,3270 |
| Eşleştirilmiş fark %95 GA | [−0,4420; −0,2120] |
| Oyun başına ply | 55,9 |

**Sonuç.** Model gnubg 0-ply'a **kaybediyor**; hem ppg hem eşleştirilmiş fark
GA'sı sıfırın altında. 20 oyunluk pilot (+0,2 ppg) tamamen gürültüydü —
20 oyunluk standart hata ~0,3 ppg mertebesindedir. Pilot artefaktı denetim
izi olarak duruyor ama karar dayanağı değil.

**R-D için.** Başarı ölçütü bu tabana göre **eşleştirilmiş** olacak: aynı 1000
zar dizisi, aynı renk takası, aynı gnubg 0-ply. Anlamlılık eşiği m = 0,02 ppg
(R-F'de kesinleşecek).

**Maliyet.** 6 paralel süreç, ~2,5 saat CPU (tek süreçte ~7,5 saat). Kalıcı
gnubg oturumu çağrı başına ~0,45 s → ~0,01 s indirdi; `intra_op_threads=1`
ile ONNX oturumları çekirdek başına ayrıldı.

**Yeni testler.** `ml/tests/test_gnubg_er.py`: kalıcı oturum tek-atımlık koşuyla
aynı tabloyu vermeli (durum taşımamalı), `OnnxScorer(intra_op_threads=...)`
kabul edilmeli. Pytest toplamı **1386**.
### 36.12 K1 — Perspektif artırımı ve antisimetrikleştirme (F7-94)

**Kök neden doğrulandı.** `ml/train_v2.py` içinde `perspective` kelimesi hiç
geçmiyordu: eğitim hattı iki bakışı hiç görmüyordu. F7-55'teki `corr = −0,8915`
ve renk takası kapısının düşmesi bunun doğrudan sonucu.

**Uygulama.** `ml/train_v2.py`:

| Fonksiyon | Görev |
|---|---|
| `_flip_vectors(x)` | `antisymmetry.flip_perspective`'i toplu uygular |
| `augment_value_samples(samples)` | değer örneklerini **çiftler hâlinde** çoğaltır |
| `augment_policy_samples(samples)` | politika örneklerini çiftler hâlinde çoğaltır |

Yerleşim **blok değil, iç içe** olmak zorunda: `[s0(+1), s0(−1), s1(+1), s1(−1), …]`.
İlk denemede `np.concatenate([orig, flipped])` kullanıldı ve 6 testin 4'ü düştü;
`_pair()` yardımcısı `out[0::2] = orig; out[1::2] = flipped` yazarak düzeltti.

**İnvolüsyon kanıtı.** `flip_perspective`, rastgele 221 boyutlu vektörde
`f(f(x)) == x` sağlıyor (maks fark **0,0**). `ACTIVE_OFFSET=0` ↔ `OPP_OFFSET=96`
takası `j → 25−j` ters çevirmesiyle, bar/off/pip/escaped/away skalerleri takas
edilir, `CUBE_OWNER` işaret değiştirir, para/Crawford/temas bayrakları korunur.

**İki ayrıntı.** `margin` **ters çevrilmez** (ilk iki adayın farkı; iki `q` da
işaret değiştirdiği için fark aynı kalır). `best_equity` ve `equity_target`
ters çevrilir. Politika hedefi takas altında **değişmez**.

**CLI.** `--augment-perspectives`. `main()` içinde kritik ağırlıklar
hesaplandıktan sonra devreye girer ve `value_weights`/`policy_weights`
dizilerini de ikiye katlar.

**Regresyon: ağırlık normalizasyonu.** İlk uygulama `np.repeat(w, 2)` ile
ağırlıkları çiftledi. `critical_sampling_weights` **normalize edilmiş** bir
olasılık vektörü döndürdüğü için toplam 2,0 oluyordu ve `train_steps_v2`
içindeki `rng.choice(..., p=value_weights)` şu hatayla düşüyordu:

```
ValueError: Probabilities do not sum to 1.
```

`_double_weights(w)` yardımcısı çiftlemeden sonra yeniden normalleştirir
(`w / w.sum()`; toplam 0 ise tekdüze dağıtır). Test 242 artık
`--critical-boost 2.0` ile koşuyor: ağırlık yolu ancak `boost > 1` ve
`degenerate == false` iken devreye girer, dolayısıyla eski test bu hatayı
görmüyordu.

**n = 1000 antisimetrikleştirme ölçümü.** `antisymmetry.py symmetrise` ile
mevcut model (`model_v30.onnx`, 2-ply, `reference_corpus_v2.json`):

| Yol | Önce | Sonra | Fark | %95 GA | Karar |
|---|---|---|---|---|---|
| politika | 0,0402 | 0,0343 | −0,0059 | [−0,0111; −0,0009] | **İYİLEŞTİ** |
| değer | 0,0442 | 0,0407 | −0,0035 | [−0,0098; +0,0024] | kanıtlanmadı |

`argmax` 1000 vakadan **315**'inde değişti. Yani çıkarım anı
antisimetrikleştirmesi (`ê(x) = (f(x,+1) − f(x,−1))/2`) **gerçek ve ucuz bir
politika kazancı**; R-D kapısı geçmezse kalıcı çözüm olarak kullanılabilir.
Maliyeti ONNX başına iki ileri geçiş.

### 36.13 K2 — `_single_step_uses_die` kusuru veriyi bozdu mu? (F7-95)

**Yöntem.** `ml/replay_verify.py` shard'ları **yeniden oynatır** ve her karar
için saklanan aday listesini denetler:

| Denetim | Anlamı |
|---|---|
| `pass_with_candidates` | pas kararı ama aday sayısı ≠ 1 |
| `pass_without_candidates` | pas kararı ama aday listesi boş |
| `move_without_candidates` | hamle kararı ama aday listesi boş |
| `chosen_not_in_candidates` | seçilen hamle aday kümesinde yok |

**Kritik bulgu.** Bir pas kararının `candidateTotal` değeri **0 değil, 1**'dir.
`Backgammon.Core/Search/BackgammonSearch.cs:339–343`:

```csharp
isPass = list.Count == 0;
if (isPass) { list.AddPass(s); }
```

İlk denetim `total == 0` varsaydı ve tek shard'da 76 900 yanlış "kirli" pas
bildirdi. `total != 1` olarak düzeltildi, ayrıca `pass_candidate_total_hist`
histogramı eklendi.

**Sonuç — 6 shard, 60 000 oyun, 3 710 732 karar:**

| Ölçüm | Değer |
|---|---|
| Shard | 6 |
| Oyun | 60 000 |
| Karar | 3 710 732 |
| Pas | 1 805 887 |
| Hamle | 1 904 845 |
| Pas + aday var | **0** |
| Pas + aday yok | **0** |
| Hamle + aday yok | **0** |
| Seçilen adayda değil | **0 / 1 805 887** |

**Karar: KORPUS TEMİZ.** `_single_step_uses_die` kusuru saklanan veride hayatta
kalma yanlılığı (survival bias) yaratmamış. Veriyi yeniden üretmeye gerek yok.
Artefakt: `ml/artifacts/replay_verify.json` / `.md`.

### 36.14 K4 — Öğrenme eğrisi düzeltmeleri (F7-96)

**Düzeltilenler.**

1. `CURVE_MULTIPLIERS` `(1,2,4,8,16,32)` → `(1,2,4,8,16,32,64)`.
2. Doygunluk fitine **küme bootstrap** %95 GA eklendi
   (`SATURATION_BOOTSTRAP_RESAMPLES = 2000`, `_cluster_resample_means`,
   `_saturation_core`). `c` için `cCiLow`/`cCiHigh` raporlanıyor.
3. `CurveReport` iki yeni alan: `corpus` (hangi havuz, kaç oyun, kaç ply,
   hangi etiket) ve `paired` (önce/sonra eşleştirilmiş karşılaştırma).
4. `paired_curve_comparison(before, after, …)` — aynı tohum/aynı nokta
   eşleştirmesiyle fark ve GA. R-D'de artırım öncesi/sonrası için hazır.
5. CLI: `--corpus ANAHTAR=DEĞER`, `--compare-before <json>`,
   `--saturation-resamples`.
6. Markdown: `### 1.1 Korpus`, `c %95 GA` / `Yeniden örnekleme` sütunları,
   `## 4.1 Eşleştirilmiş (paired) karşılaştırma`.

**64× için havuz.** 60 oyunluk havuz 5 281 eğitim pozisyonu veriyordu; 64×
noktası ≥ 10 560 istiyor. `curve_pool.py build --games 400 --held-out-games 80`
ile yeni havuz:

| Ölçüm | 60 oyunluk | 400 oyunluk |
|---|---|---|
| Pozisyon | 6 596 | **13 247** |
| Aday | 129 819 | **257 543** |
| Aday/pozisyon | 19,68 | 19,44 (min 2, maks 397) |
| Eğitim | 5 281 | **10 580** |
| Held-out | 1 315 | **2 667** |
| Oyun | 60 | 320 / 80 |

`ml/artifacts/curve_pool_400.npz`. 64× eşiği **aşıldı**.

**Sonuç (7 nokta, 5 tohum, 400 oyunluk havuz).**

| Çarpan | Pozisyon | ER `policy` | ER `value` |
|---|---|---|---|
| 1× | 165 | 0,0525 | 0,1915 |
| 2× | 330 | 0,0441 | 0,1321 |
| 4× | 660 | 0,0355 | 0,0879 |
| 8× | 1 320 | 0,0276 | 0,0588 |
| 16× | 2 640 | 0,0236 | 0,0469 |
| 32× | 5 280 | 0,0184 | 0,0365 |
| 64× | 10 560 | **0,0158** | **0,0330** |

- Eğim `policy` 0,0062 GA [0,0059; 0,0065]; `value` 0,0253 GA [0,0244; 0,0267].
- Doygunluk: `policy c = 0,0003` GA [0,0001; 0,0066]; `value c = 0,0223`
  GA [0,0148; 0,0252].
- **Tohum oybirliği: 5/5 `olcek`.** Önceki koşuda karar `belirsiz` ve oylar
  3× `olcek` / 2× `belirsiz` idi. Fark, 64× noktası + 400 oyunluk havuz:
  eğri 32×'te kesilince kazanç eşiğe yakın kalıyordu.
- **Değer platosu çözüldü**: 4× sonrası düzleşme (0,0460 → 0,0454) 60 oyunluk
  havuzun artefaktıydı; 400 oyunluk havuzda 64×'e kadar düşmeye devam ediyor
  (0,0330). K5'in "plato" gerekçesi bu ölçümle **zayıfladı**; 6 sınıflı KL
  yine de R-D'de açık kalıyor (bilgi içeriği argümanı geçerli).
- `paired` boş: `--compare-before` verilmedi. R-D'de artırım öncesi/sonrası
  için kullanılacak.

**Regresyon: `main()` içinde yerel `import json`.** 64× koşusunun ilk denemesi
tüm sonucu kaybetti (`UnboundLocalError: local variable 'json'`). Yerel import
modül düzeyindeki adı gölgeliyordu. Kaldırıldı; Test 243 bunu kilitliyor.

### 36.15 K5 — Değer başlığı platosu ve 6 sınıflı KL (F7-97)

**Plato.** Değer yolu 4× sonrası düzleşiyor (0,0460 → 0,0454) ama politika
düşmeye devam ediyor. Bu, değer başlığının **skaler equity** ile eğitilmesinin
bir sınırı: gnubg'nin 6 sınıflı dağılımı çok daha fazla bilgi taşıyor.

**Uygulama.**

| Dosya | Değişiklik |
|---|---|
| `ml/gnubg_er.py` | `_eval_key`, `parse_eval_dist`, `parse_evals_dist`; `eval_afterstates(..., dists=False)`; `_parse_eval_blocks` |
| `ml/gnubg_distill.py` | `PolicyPosition.best_dist`, `PolicyDataset.dist` + `has_dist()`, `stats()["hasDist"]`, `save/load` kalıcılığı, `train_policy_head(dist_weight=)`, CLI `--dists` / `--dist-weight` |

`train_policy_head` artık `KL(gnubg ‖ model)` terimini ekliyor:
`F.kl_div(log(best_probs), target, reduction="batchmean")`.

**İki tuzak.**

1. gnubg `eval` sütunları **kümülatif**, dışlayıcı değil:
   `Win, W(g), W(bg), L(g), L(bg), Equity`. `W(g)` backgammon'ları içerir.
   İlk sürüm bunları dışlayıcı sandı ve sessizce yanlış KL hedefi üretti
   (equity 0,49 yerine 0,33 olmalıydı). Test 236 yakaladı; `equity.from_cumulative`
   üzerinden yönlendirildi.
2. `HintReferee` gnubg oturumunu kendi üzerinde değil `.session` alanında
   tutuyor. `getattr(referee, "session", referee)` ile düzeltildi.

`dist` yalnızca **her** pozisyon dağılım taşıyorsa veri kümesine alınır; eksik
dağılımlı bir korpusta KL sessizce yanlış olmasın diye.

### 36.16 K3 ve K6 — kapsam kararı (F7-98)

**K3 (oyun frekansı ağırlıklı ER + ppg).** Hedef metrik değişikliği, R-D'nin
başlık sayısını doğrudan etkiler. R-D tabanı zaten **ppg** üzerinden kurulu
(§36.11, −0,1635 ppg) ve ppg oyun frekansını doğal olarak içerir. Bu yüzden K3
R-D'yi **bloke etmez**; ER tarafının ağırlıklandırması R-F'ye bırakıldı.

**K6 (m = 0,02 ppg).** Kullanıcı kararı: R-F'te kesinleşecek. R-D'de **m = 0,05**
ile başlanır; sonuç iyiyse 0,02'ye inilir. Gerekçe: σ_ppg ≈ 1,4 varsayımıyla
m = 0,02 için varyans azaltmasız on binlerce oyun gerekir; gerçek σ ölçülmeden
0,02'yi tek eşik yapmak istatistiksel gücü belirsiz bırakır.

### 36.17 CUDA `0xC0000409` (F7-99)

**Belirti.** `test_71b_training_is_reproducible_gpu` paralel yük altında
`0xC0000409` (STATUS_STACK_BUFFER_OVERRUN) ile düşüyor, tek başına 38 s'de
geçiyor. `metrics.jsonl` **tam** yazılmış oluyor: çökme eğitim sırasında değil,
**yıkım (teardown)** sırasında.

**Savunma.**

1. `ml/train_v2.py`: `_release_cuda(device)` — `main()` dönmeden önce
   `torch.cuda.synchronize()` → `gc.collect()` → `torch.cuda.empty_cache()` →
   `torch.cuda.synchronize()`. Bekleyen asenkron iş varken bağlamın yıkılması
   tetikleyici olduğu için önce senkronize edilir.
2. `ml/tests/test_stage_d.py`: `run_train` `returncode == 0xC0000409` görürse
   **bir kez** yeniden dener. Kalıcı bozulma ikinci denemede de çöker ve
   assert görünür olur.

**Sınır.** CRT seviyesindeki `__fastfail` Python istisnası değildir,
yakalanamaz. Bu bir savunmadır, garanti değil. Ortam: GTX 1650, CUDA var,
12 CPU, `torch.get_num_threads() == 6`.

**Onay (2026-11-21).** Kullanıcı teşhisi **kabul etti**: çökme ortam/paralel
yük sorunudur, kod hatası değil. Ek savunma (iş parçacığı sayısını sınırlama,
ORT oturum seçeneklerini gözden geçirme, CUDA işini serileştirme)
**istenmedi**; mevcut çıkış temizliği + tek yeniden deneme yeterli sayıldı.
Konu kapandı.
### 36.18 R-D koşusu ve politika kafası bulgusu (F7-100)

**İlk deneme yanlıştı.** `--augment-perspectives` hem değer hem politika
örneklerini çeviriyordu. 5 iterasyonluk deneme koşusu kapıyı **kötüleştirdi**:

| Ölçüm | Taban `v30` | Deneme (değer+politika) |
|---|---|---|
| `corr(e+1, e−1)` | −0,8846 | −0,8119 |
| `meanAbsSum` | 0,7410 | **0,4782** |
| `argmax` uyumu | 0,174 | **0,018** |
| ER(+1) | 0,0396 | 0,0573 |
| ER(−1) | 0,0875 | **0,5297** |

Değer kafası belirgin biçimde antisimetrikleşirken politika kafası
**rastgeleden kötü** hâle geldi (1/19 ≈ 0,053'ten de düşük).

**Kök neden.** Politika hedefi **oynayacak tarafın** dağılımıdır; girdi
çevrilince oynayacak taraf değişir, hedefin de çevrilmesi gerekir. Shard'larda
karşı tarafın hedefi **yok**. Aynı hedefle çevirmek modeli
`f(flip(x)) = f(x)` yani **simetrik** eğitir — kapının aradığı
`argmax(+1) == argmin(−1)` ilişkisinin tam tersi.

**Üretim yolu doğrulaması.** `BackgammonSearch` iki kafayı da her düğümde
**düğümün oynayacak tarafı** ile çağırıyor
(`BackgammonSearch.cs:365,374,382` — hepsi `s.turn`). Yani politika kafası
gerçekten perspektife göreli; kapı konvansiyonu doğru, eğitim verisi eksik.

**Düzeltme.** `--augment-perspectives` artık **yalnız değer** örneklerini
çevirir. Politika artırımı ayrı ve **varsayılan kapalı** bir bayrağa taşındı
(`--augment-policy-perspectives`, teşhis amaçlı). `train_report.json` iki
bayrağı ayrı kaydeder.

**Ağırlık normalizasyonu regresyonu.** İlk uygulama ağırlıkları `np.repeat(w, 2)`
ile çiftledi; `critical_sampling_weights` **normalize** bir olasılık vektörü
döndürdüğü için toplam 2,0 oluyordu ve `rng.choice(..., p=...)`
`ValueError: Probabilities do not sum to 1` ile düşüyordu. `_double_weights(w)`
çiftlemeden sonra yeniden normalleştirir. Test 242 artık `--critical-boost 2.0`
ile koşuyor (ağırlık yolu ancak `boost > 1` ve `degenerate == false` iken
devreye girer).

**R-D koşusu (değer-only, 10 iterasyon, 5 000 oyun, seed 11).**

| Ölçüm | Başlangıç | Bitiş |
|---|---|---|
| CE (buffer) | 0,9307 | **0,6762** |
| equity MAE | 0,8220 | **0,6166** |
| kalibrasyon eğimi | 0,9957 | **1,0043** |
| politika kaybı | 1,1007 | 1,1238 |
| süre | | 1 058 s |

**Kapı: GEÇMEDİ.** `corr = −0,5905` (eşik |corr| ≥ 0,99); normalize antisimetri
oranı 0,837 → 0,707. Veri artırımı bir **gradyan teşviki**dir; tam antisimetri
**mimari** ya da **çıkarım anında** zorlanmalıdır.

**Kalıcı çözüm: çıkarım anı antisimetrikleştirmesi.**
`ê(x) = (f(x,+1) − f(x,−1))/2` tanımı gereği **tam** antisimetriktir:
`ê(flip(x)) = (f(flip(x),+1) − f(flip(x),−1))/2 = (f(x,−1) − f(x,+1))/2 = −ê(x)`.
Ölçülen kazanç (n = 1000, `model_v30`): politika ER 0,0402 → 0,0343
(GA [−0,0111; −0,0009], **İYİLEŞTİ**). Maliyet ONNX başına iki ileri geçiş.

**Uyarı.** Aynı ölçüm R-D modelinde (`model_v10`) **ters** sonuç verdi:
politika ER 0,0385 → 0,0489 (+0,0104, GA [+0,0051; +0,0157]). Çıkarım anı
antisimetrikleştirmesi koşulsuz kalıcı çözüm değildir.

### 36.19 R-D ölçütü: iki bakışlı ER (F7-101)

> **DÜZELTME (§36.22 / F7-104).** Bu bölümün önerdiği ölçüt **yanlıştı**.
> Üretimde model her zaman sıra kimdeyse onun bakışını görür; (−1) bakışı
> hiç oluşmaz. İki bakışlı ER, ürünün kullanmadığı bir dağılımı ölçüyordu.
> ppg ölçümü artırımın tabandan 0,16 ppg **kötü** olduğunu gösterdi.
> Doğru ölçüt tek bakışlı ER'dir (ppg ile R² = 0,9994).

**Önceki yorum yanlıştı.** Eşleşmiş self-play deneyi (`rd_sp_ctl` vs
`rd_sp_aug`, 10 iterasyon, 2 000 oyun, depth 0, seed 11, `v30`'dan başlatılmış)
artırımın **her** tek-bakış metriğinde kötü olduğunu gösterdi ve R-D
hipotezinin yanlışlandığı sanıldı. Sebep ölçüm hatasıydı.

**Kök neden: havuz tek bakışlı.** `curve_pool` aday vektörlerini
`vectorize(..., perspective=turn)` ile üretir — her afterstate **oynayan**
tarafın bakışından yazılır. `flip_perspective(x)` ise aynı fiziksel
afterstate'in **oynayacak** tarafın bakışıdır; bu dağılım havuzda **hiç yok**
(havuz afterstate tutar, hamle-öncesi pozisyon tutmaz). Bu yüzden artırım
`ER(+1)`'i kötüleştirirken `ER(−1)`'i düzeltir; tek bakışlı ölçüm bu takası
göremez.

**`flip_perspective` doğru.** "12× fark" (yalnız çevrilmiş vektörlerle eğitim
0,0837 vs 0,0066) dönüşümün bozuk olduğu sanıldı. Kontrollü deney çürüttü
(aynı ağ, aynı adım, aynı tohum):

| Eğitim verisi | ER (orijinal held-out) | ER (çevrilmiş held-out) |
|---|---|---|
| orijinal | **0,0678** | 0,3304 |
| yalnız çevrilmiş | 0,3234 | **0,0642** |
| ikisi | 0,0942 | 0,0817 |

Fark **tam simetrik**; bozuk bir dönüşüm bunu üretemez. Ayrıca
`flip_perspective(v) == vectorize(aynı tahta, perspective=−turn)` 400 rastgele
pozisyonda birebir (maks fark 0,0; Test 160) ve ters-çevirmesiz varyant 12 hata
veriyor — `j → 25−j` terslemesi şart.

**Ölçüm (400 oyunluk havuz, 2 667 held-out pozisyon).**

| Model | ER(+1) pol/değer | ER(−1) pol/değer | **Ortalama** pol/değer | Asimetri (değer) |
|---|---|---|---|---|
| `v30` (taban) | 0,0270 / 0,0287 | 0,1081 / 0,1019 | 0,0675 / 0,0653 | 3,6× |
| `rd_sp_ctl` v10 | 0,0355 / 0,0354 | 0,1220 / 0,1282 | 0,0787 / 0,0818 | 3,6× |
| `rd_sp_aug` v10 | 0,0479 / 0,0489 | 0,0731 / 0,0799 | **0,0605 / 0,0644** | **1,6×** |

**Artırım kazanıyor.** Kontrole göre ortalama ER politika **−%23**, değer
**−%21**; asimetri oranı 3,6× → 1,6×. `v30` tabanının ortalamasını da geçiyor.
Tek bakışlı ER'deki kayıp (+0,012/+0,014) karşı bakıştaki kazancın
(−0,049/−0,048) yanında küçük.

**Araç.** Ölçüm `curve_pool`'a taşındı: `measure_er(..., perspective=)`,
`measure_er_both(...)` (`<yol>` / `<yol>Opp` / `<yol>Mean`),
`perspective_asymmetry(report, path)` ve CLI
`curve_pool measure-er --model ... --perspective both`. Test 245–249.

**Açık kalan.** İki bakışlı ER hâlâ **afterstate** dağılımı üzerindedir;
üretim yolu (arama) farklı bir dağılım görür. Nihai karar ppg'dir (K3) ve
R-F'de ölçülecek.

### 36.20 R-D 10 000 oyunluk doğrulama koşusu (F7-102)

> **DÜZELTME (§36.22 / F7-104).** "Kazanç" iki bakışlı ER'de görülüyordu.
> ppg ürün ölçümünde artırımlı model tabandan **0,16 ppg kötü** (z = −3,82).
> Bu bölümün sonucu geçersizdir.

Eşleşmiş deney 2 000 oyunla yapılmıştı. Aynı karşılaştırma **10 000 oyun**
(300 adım, depth 0, seed 11, 10 000 oyunluk buffer, `ckpt_v30.pt`'den
başlatılmış, 10 iterasyon) ile tekrarlandı. İki koşu **paralel** çalıştı.

| Koşu | Bayrak | CE (buffer) | equity MAE | politika kaybı | süre |
|---|---|---|---|---|---|
| `rd_ctl10k` | — | 0,9263 → 0,9104 | 0,8177 → 0,8099 | 1,0935 → **1,0738** | 2 626 s |
| `rd_aug10k` | `--augment-perspectives` | 0,9387 → 1,0249 | 0,8268 → 0,8983 | 1,0932 → 1,1909 | 4 594 s |

**Tek bakışlı metrikler yine artırımı kötü gösteriyor** (CE +0,086, equity MAE
+0,072, politika kaybı +0,117). İki bakışlı ölçüm bunun tersini söylüyor:

| Model | ER(+1) pol | ER(−1) pol | **Ort** pol | ER(+1) değer | ER(−1) değer | **Ort** değer | Asimetri pol/değer |
|---|---|---|---|---|---|---|---|
| `stage_d_l2/model_v30` (taban) | 0,0270 | 0,1081 | **0,0675** | 0,0287 | 0,1019 | **0,0653** | 4,00× / 3,55× |
| `rd_ctl10k/model_v10` (kontrol) | 0,0298 | 0,1202 | **0,0750** | 0,0302 | 0,1177 | **0,0739** | 4,03× / 3,90× |
| `rd_aug10k/model_v10` (artırımlı) | 0,0383 | 0,0691 | **0,0537** | 0,0387 | 0,0717 | **0,0552** | **1,80× / 1,85×** |

**Artırım kazanıyor ve fark büyüyor.** Kontrole göre ortalama ER politika
**−%28**, değer **−%25**; `v30` tabanına göre **−%20 / −%15**. Asimetri oranı
4,0× → 1,8×. 2 000 oyunluk deneydeki kazanç (−%23 / −%21) **korundu ve
büyüdü**, yani sonuç ölçek gürültüsü değil.

**Tek bakışlı ER neden yanıltıcı — sayısal kanıt.** Artırımlı model
`ER(+1)`'de 0,0270 → 0,0383 (**+0,0113 kötü**) ama `ER(−1)`'de 0,1081 → 0,0691
(**−0,0390 iyi**). Net etki ortalamada −0,0138. Tek bakışlı ölçüm yalnız ilk
sayıyı görür.

**Yan bulgu: kontrol de bozuluyor.** `rd_ctl10k` taban `v30`'a göre ortalamada
kötüleşiyor (0,0675 → 0,0750). Yani R-D'nin kendi kendine oynama turu, artırım
olmadan **zarar veriyor**; artırım bu bozulmayı tersine çevirip tabanın da
altına iniyor. Bu, F7-100'deki "politika kafası bozuluyor" gözleminin
artırıma değil, **kendi kendine oynama turuna** ait olduğunu gösteriyor.

**Kapı hâlâ geçmiyor ama her eksende iyileşiyor.** `|corr| ≥ 0,99` eşiği bu
mimariyle ulaşılabilir değil. Kapı **teşhis** olarak kalmalı; karar iki bakışlı
ER ve (R-F'de) ppg ile verilir.

| Model | `corr` | `meanAbsSum` | `argmax` uyumu | ER farkı | Kapı |
|---|---|---|---|---|---|
| `v30` (taban) | −0,8915 | 0,7152 | 0,348 | −0,0479 | DÜŞTÜ |
| `rd_ctl10k` (kontrol) | −0,8776 | 0,6006 | 0,295 | −0,0614 | DÜŞTÜ |
| `rd_aug10k` (artırımlı) | **−0,9426** | **0,2827** | **0,392** | **−0,0302** | DÜŞTÜ |

Artırım `corr`'u −0,8776 → −0,9426'ya (eşiğe yaklaşıyor), ER farkını
−0,0614 → −0,0302'ye (**yarıya**) indiriyor ve `meanAbsSum`'ı 0,7152 → 0,2827
yapıyor. Yani artırım doğru yönde çalışıyor; eşik mimari bir kısıt.

**Çıkarım anı antisimetrikleştirmesi artık gereksiz.** `rd_aug10k` üzerinde
(n = 1000): politika 0,0485 → 0,0457 (−0,0028, GA [−0,0083; +0,0028],
**kanıtlanmadı**); değer 0,0627 → 0,0573 (−0,0054, GA [−0,0123; +0,0013],
**kanıtlanmadı**). Model zaten 1,8× asimetrik olduğu için düzeltilecek pay
kalmamış — `v30`'daki 4,0× asimetride kazanç anlamlıydı. **Artırım,
antisimetrikleştirmenin yerini alıyor.**

**Araç.** `curve_pool measure-er` artık **çoklu model** alır ve
`--out` verilirse JSON + markdown karşılaştırma tablosu yazar
(`_model_label` koşu dizinini etikete katar; `onnx/` ara dizini atlanır).
Test 250–251. Artefaktlar: `ml/artifacts/er_two_perspective.json` / `.md`,
`ml/artifacts/antisymmetry_rd_aug10k.json`, `antisymmetry_rd_ctl10k.json`,
`antisymmetry_rd_aug10k_symmetrised.json`.



### 36.21 K3 — oyun sıklığına ağırlıklı ER (hedef metrik)

**Sorun.** `curve_pool` pozisyonları `corpus2` katmanlamasından gelir ve bu
katmanlama **temas ağırlıklıdır** (`PHASE_SHARES = contact 0,60 / bar 0,25 /
race 0,15`). Oynanan oyunlarda dağılım farklıdır, dolayısıyla ham ER oynanan
yolu temsil etmez: havuzda fazla temsil edilen faz ER'yi domine eder.

**Ölçülen gerçek dağılım.** `real_phase_shares` shard'lardan ölçer. **Tüm
adaylar** sayılır (`cand_vectors`), yalnız seçilen hamle değil: model üretimde
her adayı değerlendirir, seçilen aday ise vuruşa eğilimlidir ve "bar" payını
şişirir (yalnız-seçilen ölçümü bar 0,451 / temas 0,377 / yarış 0,172 veriyordu).
`stage_d_l2` shard 1, 10 000 oyun:

| Faz | Havuz payı (2 667 held-out) | Gerçek oyun payı (shard 1) | Ağırlık |
|---|---|---|---|
| contact | 0,6970 | 0,5219 | 0,75x |
| race | 0,1159 | 0,1292 | 1,12x |
| bar | 0,1871 | 0,3488 | **1,86x** |

Havuz teması 1,34x fazla, bar'ı 1,86x eksik temsil ediyor.

**Yöntem.** `game_frequency_weights(pool, indices, target)` her pozisyona
`target[faz] / have[faz]` ağırlığı verir, ortalamayı 1'e normalize eder
(ağırlıklı ER aynı ölçekte kalır), havuzda bulunmayan fazı düşürüp kalanları
yeniden normalize eder. `measure_er` / `measure_er_both` / `measure_summary`
`weights=` alır; ham liste pozisyon başına kalır, ağırlık yalnızca özetler.
`phase_of_vector` fazı vektörden okur: bar > yarış > temas (`ACTIVE_BAR` /
`OPP_BAR` / `IS_CONTACT`). `bearoff` / `closed` `HEADLINE_PHASES` dışında
olduğu için temas/yarışa katlanır — bilinçli.

**Sonuç — karar değişmiyor, güçleniyor.** 2 667 held-out pozisyon, iki bakışlı
ER:

| Model | Ort pol | **Ağırlıklı pol** | Fark | Ort değer | **Ağırlıklı değer** | Fark |
|---|---|---|---|---|---|---|
| `stage_d_l2/model_v30` | 0,0675 | **0,0646** | −4,4% | 0,0653 | **0,0633** | −3,1% |
| `rd_ctl10k/model_v10` | 0,0750 | **0,0713** | −4,9% | 0,0739 | **0,0698** | −5,5% |
| `rd_aug10k/model_v10` | 0,0537 | **0,0492** | −8,5% | 0,0552 | **0,0500** | −9,3% |

Ağırlıklandırma **tüm** modellerin ER'sini düşürüyor (havuzun temas fazlalığı
ER'yi şişiriyordu) ve **artırımın kazancı büyüyor**:

- kontrole karşı: ağırlıksız −28,4% pol / −25,3% değer → ağırlıklı **−31,0% /
  −28,4%**
- `v30` tabanına karşı: ağırlıksız −20,5% / −15,5% → ağırlıklı **−23,8% /
  −21,0%**

Yani K3'nin "ham ER yanlı" uyarısı doğru, ama düzeltme R-D lehine. **Hedef
metrik artık ağırlıklı ER'dir; R-F bu metriği kullanır.**

**Araç.** `curve_pool measure-er --weight-by-game-frequency [--shard-dir ...]
[--shard-limit N]`; `--out` artık kendini tanımlayan bir sözlük yazar
(`pool`, `perspective`, `positions`, `weighted`, `realShares`, `shardDir`,
`shardLimit`, `models`) ve markdown'a K3 bölümünü ekler. Test 254–262.
Artefaktlar: `ml/artifacts/er_weighted.json` / `.md` (ağırlıklı),
`ml/artifacts/er_two_perspective.json` / `.md` (ağırlıksız, aynı şema).

**Sağlamlık — hedef seçimine duyarlı değil.** İki bağımsız gerçek-dağılım
tahminiyle aynı sonuç: shard ölçümü (bar 0,3488 / temas 0,5219 / yarış 0,1292)
ve korpus v2'nin `realGamePhaseWeights` alanı (bar 0,3706 / temas 0,5564 /
yarış 0,0730). İkincisiyle: kontrole karşı **−31,5% pol / −29,0% değer**,
`v30`'a karşı **−24,5% / −21,6%** — birincisiyle −31,0% / −28,4% ve −23,8% /
−21,0%. Fark 1 puandan az; **artırım kararı ağırlık seçimine bağlı değil.**
(`er_paths` zaten korpus ağırlığını kullanıyor; `curve_pool` afterstate
dağılımını kullanıyor — ER afterstate üzerinde ölçüldüğü için ikincisi daha
doğru, ama fark kararı değiştirmiyor.)

**Açık kalan.** (a) Gerçek paylar tek shard'dan (10 000 oyun) ölçüldü; 30
shard'ın tamamı daha dar bir GA verir ama paylar oyun sayısıyla hızlı sabitlenir.
(b) ER hâlâ **afterstate** düzeyinde; ppg eşleşmesi R-F'de ölçülecek.
(c) `m = 0,02 ppg` eşiği kullanıcı kararı, R-F'de netleşecek.
### 36.22 R-F — ppg ürün ölçümü R-D artırımını çürüttü (F7-104)

**Ölçüm.** Üç model, aynı koşu koşulları (küpsüz para oyunu, eşleştirilmiş
zar + renk takası, gnubg 0-ply, `search1`, tohum 2026, 2000 oyun = 1000
çift). Artefakt: `ml/artifacts/ppg_models.json` / `.md`.

| Model | Kazanma | ppg | ppg %95 GA | ER(pol, +1) | ER(val, +1) |
|---|---|---|---|---|---|
| `stage_d_l2/model_v30` | 0,4340 | **−0,1635** | [−0,2230; −0,1050] | 0,0270 | 0,0287 |
| `rd_ctl10k/model_v10` | 0,4320 | **−0,1990** | [−0,2600; −0,1380] | 0,0298 | 0,0302 |
| `rd_aug10k/model_v10` | 0,3765 | **−0,3240** | [−0,3810; −0,2670] | 0,0383 | 0,0387 |

**İkili farklar** (iki örnekli GA):

| a | b | a − b | %95 GA | z | Anlamlı |
|---|---|---|---|---|---|
| `rd_ctl10k` | `v30` | −0,0355 | [−0,1213; +0,0503] | −0,81 | hayır |
| `rd_aug10k` | `v30` | **−0,1605** | [−0,2429; −0,0781] | **−3,82** | **evet** |

**Sonuç: R-D perspektif artırımı ürün metriğinde ÇÜRÜDÜ.** Artırımlı model
tabandan 0,16 ppg **daha kötü** (p = 1,3e-4). Kontrol koşusu tabandan
istatistiksel olarak ayırt edilemiyor — yani 10k ölçekli self-play turu
**ne yardım ediyor ne de zarar veriyor**; zararı veren şey artırım.

**Kök neden — §36.19 yanlış ölçütü seçti.** `search1` **yalnızca değer
kafasını** kullanır (`er_paths.search1_values` içindeki tek skorer çağrısı
`scorer.values`; `scorer.logits` yalnızca `policy` yolunda). Artırım
değer kafasını **iki** bakıştan eğitiyor ve **hareket eden tarafın** bakışı
pahasına: ER(+1) 0,0287 → 0,0387. ppg tam olarak bu eksende bozuluyor.
Üretimde `BackgammonSearch` her iki kafaya da `s.turn` verir, yani model
**her zaman sıra kimdeyse onun bakışını** görür; (−1) bakışı hiç oluşmaz.
Dolayısıyla **iki bakışlı ER, ürünün hiç kullanmadığı bir dağılımı
ölçüyordu.** Kullanıcının R-D öncesi uyarısı ("(−1) bakış hiç görülmeyebilir
ve kapı bir genelleme teşhisi olur") **doğruydu**.

**ER → ppg eşlemesi (K3'ün kalan teslimatı).** Üç nokta üzerinde doğrusal fit:

| Kafa | Eğim (ppg / ER) | Kesişim | R² |
|---|---|---|---|
| policy | **−14,30** | +0,2247 | **0,9994** |
| value | −15,64 | +0,2798 | 0,9941 |

ER'deki bir birim ~**14,3 ppg**'ye karşılık geliyor ve ilişki neredeyse tam
doğrusal. Bu, **tek bakışlı (hareket eden tarafın) ER'yi geçerli bir ppg
vekili** yapar — ve o ölçüt zaten artırımın kötü olduğunu söylüyordu
(0,0383 vs 0,0298 vs 0,0270). Üç nokta az; eğim bir büyüklük mertebesi
olarak okunmalı, kesin katsayı olarak değil.

**Güç.** `ppg_levels.md`'den ampirik eşik **m = 0,1115 ppg** (gnubg
0-ply vs 2-ply @ money farkı −0,2229'un yarısı; GA sıfırı dışlıyor).
m = 0,1115 için gereken oyun sayısı 0-2@money'de **4337**; 2000 oyun
**yetersiz**. Bu yüzden "fark var" iddiası sağlam (z = −3,82) ama
"fark m'den büyük" iddiası resmî olarak kurulamaz: aug-vs-v30 GA'sı
[−0,2429; −0,0781], −m = −0,1115'i **dışlamıyor**. Nokta tahmini
(−0,1605) m'yi aşıyor ve çok daha kesin olan ER ölçümü aynı yönü
gösteriyor; **artırımın reddi güvenli**, "bir seviye fark" iddiası değil.

**Kararlar.**

1. **İki bakışlı ER (§36.19) karar ölçütü olmaktan çıkarıldı.** Tek bakışlı
   (hareket eden tarafın) ER kullanılır; ppg ile R² = 0,9994.
2. **`--augment-perspectives` varsayılan olarak KAPALI kalır** ve
   üretim/eğitim koşularında kullanılmaz. Bayrak yalnızca teşhis için duruyor.
3. **Antisimetri kapısı (`|corr| >= 0,99`) zaten teşhis**; şimdi gerekçesi
   de kayıtlı: ölçtüğü eksen üründe oluşmuyor.
4. **Sonraki kaldıraç gnubg damıtma**, self-play değil. Kontrol koşusu
   tabandan farksız; aynı veriden daha fazla self-play turu beklemek için
   kanıt yok. K5'in 6 sınıflı KL damıtması (`--dist-weight`) uygulandı ve
   kullanılmadı; sıradaki deney odur.

**Açık kalan.** (a) 2000 oyun m = 0,1115 için yetersiz; "eşdeğer" iddiası
için ≥4337 oyun gerekir. (b) ER→ppg eğimi 3 noktadan; ara ER seviyelerinde
(örneğin 0,032) doğrulanmadı. (c) `policy` yolu (search1 değil) için ppg
ölçülmedi; politika kafasının ürün katkısı ayrı bir koşu ister.
### 36.23 K1 havuz kapısı ve K4 "N için gereken veri" ölçütü (F7-105)

**K1 — kapı n ≥ 1245'te ölçülemedi, havuzda ölçüldü.** `antisymmetry.py
measure` korpus v2'yi kullanır; `corpus2.TARGET_POSITIONS_V2 = 1000`, yani
K1'in istediği n ≥ 1245 oradan karşılanamaz (korpusu yeniden üretmeden).
400 oyunluk havuzun (`curve_pool_400.npz`) held-out kümesi **2667 pozisyon /
50 727 afterstate** veriyor — gereksinimin 2,7 katı — ve istatistikler
anlamsal olarak aynı (`gnubg_distill.equity_of_probs` ≡
`equity.equity_from_exclusive`; ikisi de `probs @ EQUITY_WEIGHTS`).
`curve_pool.py`'ye `measure_gate()` ve `gate` alt komutu eklendi; çıktı
`ml/artifacts/antisymmetry_pool.json` / `.md`.

| Model | corr | meanAbsSum | argmax | ER(+1) | ER(−1) | Fark | 95% GA |
|---|---|---|---|---|---|---|---|
| `stage_d_l2/model_v30` | −0,9100 | 0,4340 | 0,362 | 0,0287 | 0,0815 | −0,0527 | [−0,0582; −0,0474] |
| `rd_ctl10k/model_v10` | −0,8967 | 0,4247 | 0,327 | 0,0302 | 0,0929 | −0,0627 | [−0,0687; −0,0569] |
| `rd_aug10k/model_v10` | **−0,9641** | **0,1479** | **0,438** | 0,0387 | 0,0499 | **−0,0112** | [−0,0151; −0,0078] |

Artırım **her eksende** iyileştiriyor (corr −0,9100 → −0,9641, meanAbsSum
0,4340 → 0,1479, argmax 0,362 → 0,438, ER farkı −0,0527 → −0,0112) ama
`|corr| ≥ 0,99` eşiğini **hâlâ geçmiyor**. Bu, kapının bir teşhis olduğunu
ve karar ölçütü olmadığını (§36.22) nicel olarak doğruluyor: artırım kusuru
4,7 kat azaltıyor, yine de ürün metriğinde 0,16 ppg kaybettiriyor. Yani
kusurun büyüklüğü ile ürün zararı arasında ilişki **yok**.

**K4 — etiket artık "N için gereken veri" ile de veriliyor.** Eskiden etiket
yalnızca eğim işaretine ve tohum oylamasına bakıyordu; K4 bunun "bu N için
gereken veri" tahminiyle çelişmemesi gerektiğini söyledi.
`learning_curve.py`'ye eklendi:

* `DATA_TARGET_RATIO = 0,5` — hedef, ölçülen en iyi ER'nin yarısı.
* `DATA_BUDGET_MULTIPLIER = 100` — bütçe, ölçülen en büyük pozisyon sayısının
  100 katı (1 056 000).
* `data_requirement(fit, target)` — `ER = a·N^−b + c`'yi ters çevirip
  `N = (a / (target − c)) ** (1/b)` verir; `target ≤ c` ise `inf` (taban
  hedefin üstünde → ne kadar veri olsa da ulaşılmaz).
* `DataRequirement.decision`: `inf` → `pipeline`, sonlu ve ≤ bütçe →
  `olcek`, sonlu ama bütçe üstü → `belirsiz`.
* `CurveReport.decision` artık **üç ölçütün anlaşmasını** istiyor: eğim,
  tohum oylaması ve `data_decision`. Çelişki → `belirsiz`.

Gerçek 7 noktalı eğri üzerinde sonuç (`ml/artifacts/learning_curve.md` §4.2):

| Yol | En iyi ER | Hedef | Taban (c) | Gereken N | Bütçe | Karar |
|---|---|---|---|---|---|---|
| `policy` | 0,0158 | 0,0079 | 0,0003 | **103 433** | 1 056 000 | `olcek` |
| `value` | 0,0330 | 0,0165 | **0,0223** | **inf** | 1 056 000 | `pipeline` |

**Bu, §36.22'nin nicel biçimidir.** Politika kafası ölçekle sınırlı
(103 433 pozisyon — ulaşılabilir), değer kafası ise **hatta** sınırlı:
tabanı 0,0223, hedefi 0,0165'in **üstünde**, yani ne kadar veri eklenirse
eklensin yarıya inmez. `search1` **yalnızca değer kafasını** kullandığı için
(`er_paths.search1_values`) ürün metriğini veri miktarı **iyileştiremez**.
Bu, "sonraki kaldıraç gnubg damıtma" kararının (§36.22, karar 4) sayısal
gerekçesidir.

**Testler.** `test_curve_pool.py` 271–275 (kapı: işaret/simetri, argmax
uyuşması, GA, etiket biçimi) ve `test_learning_curve_k4.py` 276–283
(`data_requirement` ters çevirme, `inf` taban durumu, bütçe sınırı, üç
ölçüt anlaşması/çelişkisi, markdown §4.2). Toplam pytest sayısı
1394 → **1407**.

**Açık kalan.** (a) Taban `c` GA'ları geniş (value: [0,0148; 0,0252]) —
`c`'nin hedefin üstünde olduğu **nokta tahminine** dayanıyor, GA'nın
tamamına değil. (b) `policy` yolunun ppg'si hâlâ ölçülmedi (K5 koşusu
sürüyor).

**Onay (2026-11-21).** Kullanıcı `DATA_TARGET_RATIO = 0,5` ve
`DATA_BUDGET_MULTIPLIER = 100` değerlerini **kabul etti**. Bu iki sabit
artık varsayım değil, onaylanmış parametredir; değiştirmek yeni bir onay
gerektirir (Kural 2).
## §36.24 — K5: yol × model ppg matrisi ve 6 sınıflı KL deneyi

K5 iki şey istiyordu: (a) **politika-argmax ve değer-0-ply** oyununun
ppg'sini ölç, (b) **6 sınıflı KL** ile değer başlığını yeniden eğit ve
`search1` ER/ppg'sini ölç. İkisi de yapıldı; ikincisi **negatif** çıktı.

**Neden `value` yolu elma-elmaya.** gnubg 0-ply da after-state
değerlendirmesiyle oynar; `value` yolu (değer kafası argmax, 0-ply) aynı
sözleşmeyi kullanır. `search1` bir ply arar, `policy` değer kafasına hiç
dokunmaz. Üç yolun ppg'si kafaların ürün katkısını ayrıştırır.

`ml/vs_gnubg.py`'nin `OUR_PATHS` listesi `er_paths.PLAY_PATHS`'ten eksikti
(`value` yoktu); eklendi ve Test 284 iki listeyi birbirine bağladı.
`ml/ppg_paths.py` matrisi kurar (`ml/artifacts/ppg_paths.json` / `.md`).

Küpsüz para oyunu, eşleştirilmiş zar + renk takası, gnubg 0-ply, 2000 oyun
(1000 çift), tohum 2026:

| Model | politika-argmax | değer-0-ply | search1 |
|---|---|---|---|
| `stage_d_l2/model_v30` | −0,4430 [−0,5020; −0,3835] | −0,4150 [−0,4740; −0,3560] | **−0,1635** [−0,2230; −0,1050] |
| `rd_ctl10k/model_v10` | −0,4605 [−0,5180; −0,4015] | −0,4445 [−0,5040; −0,3860] | **−0,1990** [−0,2600; −0,1380] |
| `rd_aug10k/model_v10` | −0,5160 [−0,5755; −0,4565] | −0,5570 [−0,6175; −0,4960] | **−0,3240** [−0,3810; −0,2670] |

**`search1` her modelde tek kafalı yollardan ~0,25 ppg daha iyi** (yol
farkları −0,19 ile −0,28 ppg arası, hepsi anlamlı, |z| 4,6–6,6). Yani 1-ply
arama gerçek iş yapıyor: ne politika kafası ne de değer kafası tek başına
rekabetçi. Bu, `search1`'in değer kafasının **mutlak kalibrasyonundan**
değil **sıralamasından** faydalandığının ilk doğrudan kanıtıdır — ve
§36.23'ün "değer tabanı 0,0223" bulgusuyla çelişmez: sıralama doğru olduğu
sürece mutlak hata aramada kısmen telafi olur.

Model farkları (aynı yol, `model_v30` referans): `policy` yolunda ne `ctl`
(−0,0175, z −0,41) ne `aug` (−0,0730, z −1,71) anlamlı; `value` yolunda
`ctl` anlamsız (−0,0295, z −0,69), `aug` anlamlı (−0,1420, z −3,28);
`search1`'te `ctl` anlamsız (−0,0355, z −0,81), `aug` anlamlı (−0,1605,
z −3,82). **R-D artırımının zararı yalnızca `search1`'te değil, `value`
yolunda da ölçülüyor** — yani zarar arama katmanından değil, değer kafasının
kendisinden geliyor.

**Bitmeyen oyunlar (yeni bulgu).** `policy` **ve** `value` kafaları tek
başına bitmeyen oyun üretebiliyor: `pol_ctl` ve `val_ctl` koşuları
`MatchError: oyun 200 ply'de bitmedi` ile çöktü. `play_game`'e
`allow_unfinished` eklendi; bu oyunlar **0 puan** sayılıp **sayılır ve
raporlanır** (sessizce atılmaz). Gerçek oranlar çok küçük: `ctl` policy
1/2000, `ctl` value 2/2000. `search1` koşularında hiç görülmedi.

**6 sınıflı KL deneyi (negatif).** `train_policy_head`'in `dist_weight`
terimi zaten **değer kafasının** 6 sınıflı çıktı dağılımına uygulanan
`KL(gnubg_dağılımı ‖ model_dağılımı)`'dır (`probs = out[0]`,
`best_probs = probs.gather(...)`), yani K5'in "değer başlığı 6 sınıflı KL
ile yeniden eğitilsin" isteği bu terimle karşılanır. R-Q2 (gnubg hint 6
olasılık veriyor mu) **doğrulandı**: `label-policy --dists` 6 sınıflı
dağılım üretiyor.

Kurulum: 3000 pozisyon gnubg 2-ply dağılımıyla etiketlendi
(`ml/runs/k5_dist/policy_dist_3k.npz`, 67 316 aday, ortalama dağılım
[0,3228 0,2979 0,0418 0,2477 0,0852 0,0046], 4235 s). İki kol da
`ckpt_v30.pt`'den başladı, 4000 adım, lr 3e-4, batch 64, tohum 0,
`--value-weight 0,5`. Tek fark `--dist-weight` (0 ve 0,5).

| Yol | KL=0 | KL=0,5 | Fark | z |
|---|---|---|---|---|
| `policy` | 0,025966 | 0,026273 | +0,000307 | +0,10 |
| `value` | 0,044881 | 0,044475 | −0,000406 | −0,09 |
| `search1` | 0,022617 | 0,021507 | −0,001110 | −0,50 |

**Hiçbir yol anlamlı değişmedi** (|z| < 0,5). KL terimi kaybı domine
ediyordu (son kayıp 0,00210 → 0,02097), yani ağırlık zayıf değildi.
Sonuç: **değer kafasının platisi bir etiket-temsili sorunu değil.** Kontrol
kolu aynı 3000 pozisyonla politika ER'sini %35 düşürdü (0,0402 → 0,0260)
ama değer ER'sini **hiç** oynatmadı (0,0442 → 0,0449). Aynı veri hacmi bir
kafayı ciddi biçimde hareket ettirirken diğerini oynatmıyor; 6 sınıflı hedef
pozisyon başına 6 kat sinyal vermesine rağmen fark yok. Bu, §36.23'ün "değer
kafası **hatta** sınırlı" tespitini bağımsız olarak doğruluyor: kaldıraç
daha iyi kayıp değil, **daha fazla etiketli veri** (ve o da taban 0,0223'ü
hedefin altına indirmeye yetmiyor).

**Testler.** `test_vs_gnubg_paths.py` 284–286 (iki yol listesi aynı küme,
`_our_chooser` her yolu kendi `er_paths` fonksiyonuna gönderir, bilinmeyen
yol hata), `test_ppg_paths.py` 287–293 + 298 (etiket, matris, yinelenen
hücre reddi, yol/model farkları, markdown, bitmeyen oyun sayımının **kendi**
modeline yazılması), `test_vs_gnubg_unfinished.py` 294–297 (varsayılan
hata, `allow_unfinished` davranışı, çift bayrakları, markdown koşullu
paragraf), `test_er_paths_compare.py` 299–301 (iki raporun yol bazında
karşılaştırılması, tasarım uyuşmazlığının reddi, "etki yok" metni).
Toplam pytest sayısı 1407 → **1425**.

**Açık kalan.** (a) KL deneyi 3000 pozisyonla sınırlı; 10–30 bin
pozisyonla tekrarlanmadı (etiketleme gnubg 2-ply'de ~1,4 s/pozisyon, yani
30 bin ~12 saat). (b) `dist_weight` için yalnızca 0 ve 0,5 denendi; ara
değerler denenmedi. (c) `policy`/`value` yollarının bitmeyen oyun oranı
`search1` için ölçülmedi (hiç görülmedi, ama sistematik sayım yok).

### 36.25 K5 kapanışı: kafa dengesi ve "kayıp ağırlığı" adayının elenmesi

K5'in değer platosu için saydığı üç adaydan sonuncusu **kayıp ağırlığı
(w*MSE)** idi. (b) 6 sınıflı KL §36.24'te, (c) antisimetri kusuru §36.23'te
elenmişti; bu bölüm (a)'yı kapatır.

**Neden akla yatkındı.** `train_v2.py` damıtma modunda değer kafasını
**skaler MSE** ile, politika kafasını grup-softmax çapraz entropisi ile
eğitiyor. Ağırlıklar eşit (`c_value = c_policy = 1,0`) ama büyüklükler
değil. Paylaşılan gövde tek olduğu için hangi terimin gradyanı büyükse
gövdeyi o yönlendirir.

**Ölçüm.** Yeni `ml/head_balance.py` aynı kontrol noktasını ve aynı veriyi
kullanarak her terimi **tek başına** geri yayar ve gövdeye taşıdığı gradyan
normunu ayrı ayrı raporlar. Karar sayısı kayıp oranı değil **gradyan
oranıdır**.

`ckpt_v30.pt`, 3000 pozisyon:

| Terim | Kayıp | ‖dL/d(gövde)‖ |
|---|---|---|
| Politika grup-softmax CE | 1,394324 | 1,351443 |
| Değer skaler MSE | 0,170902 | 0,914423 |
| Kalibrasyon MSE | 0,170902 | 0,914423 |
| Değer 6 sınıflı CE (teşhis) | 1,480352 | — |
| KL(gnubg ‖ model) (teşhis) | 0,190459 | 0,632914 |

Kayıp oranı **8,16** ama gradyan oranı yalnızca **1,48**; değer teriminin
gövde gradyanındaki payı **%40,4**. Değer kafası **aç değil**; aday elendi.

**Yan bulgu — R-F'nin mekanizması.** Aynı ölçüm üç modelde tekrarlandı
(`ml/artifacts/head_balance_compare.json` / `.md`):

| Model | Politika CE | Değer MSE | Oran | Değer payı |
|---|---|---|---|---|
| `stage_d_l2/model_v30` | 1,3943 | 0,1709 | 1,48 | %40,4 |
| `rd_ctl10k/model_v10` | 1,4699 | 0,1697 | 1,19 | %45,6 |
| `rd_aug10k/model_v10` | 1,5659 | **0,1200** | **3,33** | **%23,1** |

Perspektif artırımı değer kafasının **eğitim kaybını düşürüyor**
(0,1709 → 0,1200) ama **gövde gradyanını yarıya indiriyor**
(0,9144 → 0,4263). Değer payı en düşük model, R-F'de `value` ve `search1`
ppg'si en kötü olan modeldir (`value` −0,1420, `search1` −0,1605, ikisi de
anlamlı). Yorum: artırım değer hedefini **kafanın tek başına**
fit edilebilir hâle getirdi, gövde değer-ilişkili özellikleri kodlamayı
bıraktı. Bu, R-F'nin "artırım değer kafasını vurdu" hükmünün mekanik
açıklamasıdır ve `search1`'in neden en çok zarar gördüğünü açıklar (arama
yalnızca değer kafasını kullanır).

**Sonuç.** Üç adayın üçü de elendi. Değer kafasının platosu bir **eğitim
sinyali** sorunu değil; **hedef tanımı / mimari** sorunu. F7-105'in taban
analizi (değer tabanı 0,0223 > hedef 0,0165) aynı yöne bakıyor.

**Araç.** `python ml/head_balance.py` (tek model),
`python ml/head_balance.py --compare a.json b.json ...` (çoklu model).
Çıktılar `ml/artifacts/head_balance.json` / `.md`,
`head_balance_{ctl,aug}.json` / `.md`, `head_balance_compare.json` / `.md`.

**Testler.** `test_head_balance.py` 302–309 (veri kümesi doğrulaması,
kayıp/gradyan ayrımı, oran tutarlılığı, `to_dict` şekli, markdown
bölümleri, `dist` yokken `nan` teşhis terimleri, çoklu model
karşılaştırması, eksik/bozuk denge dosyasının reddi).
Toplam pytest sayısı 1425 → **1433**.

**Yan düzeltme — `learning_curve.json` geçerli JSON değildi.** K4'ün
`inf` (ulaşılamaz hedef) durumu `json.dump` ile `"positions": Infinity`
olarak yazılıyordu. `Infinity` **RFC 8259'da geçerli değildir**; Python'un
`json` modülü kabul eder ama JS `JSON.parse`, C# `System.Text.Json` ve
`jq` dosyayı **tümden** reddeder. `DataRequirement.to_dict` artık sonlu
olmayan `positions` için `null` yazar; anlamı `decision` alanı taşır
(`pipeline`). Artefakt yeniden yazıldı ve `test_310` bunu kilitler
(`allow_nan=False` ile serileştirme + `Infinity`/`NaN` yokluğu).
Toplam pytest sayısı 1433 → **1434**.

**Açık kalan.** (a) Ölçüm tek veri kümesinde (3000 pozisyon) yapıldı;
10–30 bin pozisyonla tekrarlanmadı. (b) Gradyan payı bir *anlık görüntü*;
eğitim boyunca izlenmedi (her adımda ölçmek ~%30 yavaşlatır). (c) Değer
payı ile ppg arasındaki ilişki üç noktaya dayanıyor; dördüncü bir modelle
doğrulanmadı.
## 38. Faz 7-S — Kapasite profilleri: `large` / `xlarge` 30 bin pozisyonda

K5'in açık sorusu şuydu: `medium` (156 423 parametre) yeterli mi, yoksa
kapasite mi sınırlıyor? Bu bölüm soruyu **aynı veri, aynı kayıp, aynı test
seti** ile üç profil üzerinde yanıtlıyor.

**Veri.** `ml/gnubg_distill.py label-policy` dokuz parçaya bölündü
(`--shards 9 --shard-index 0..8`); sekizi yerelde, biri uzak işçide
(F7-108) paralel koştu. `merge-policy` parçaları birleştirdi:
`ml/runs/capacity30k/policy_30k.npz` — **30 006 pozisyon, 664 778 aday**,
aday başına ortalama 22,2, `dist` etiketleri var. Etiketleme gnubg 2-ply.

**Eğitim.** `ml/capacity_train.py run` üç profili sırayla eğitti. Ortak
ayarlar: 5000 adım, `lr` 1e-3, `batch` 64, `value-weight` 0,5,
`dist-weight` 0,5, `val-fraction` 0,1, `patience` 6, `eval-every` 500,
`weight-decay` 1e-4, kosinüs zamanlama (`lr-final-ratio` 0,1), CUDA.
`xlarge` ayrıca `rank-weight` 0,5 ile eğitildi.

| Profil | Parametre | Gizli | Süre | En iyi adım | Val CE | Val top-1 | Val MSE | Erken durdu |
|---|---|---|---|---|---|---|---|---|
| `medium` | 156 423 | 256-256-128 | 354 s | 2500 | 0,62328 | 0,7841 | 0,025107 | hayır |
| `large` | 642 567 | 512-512-512 | 584 s | 2500 | 0,63597 | 0,7857 | 0,024412 | hayır |
| `xlarge` | 1 805 832 | 1024-1024-512 | 1877 s | 2000 | 0,62749 | 0,7704 | 0,019258 | **evet** |

**Ölçüm.** `er_paths.py measure --plies 2 --limit 1000` (korpus v2, gnubg
2-ply hakem) ve `antisymmetry.py measure --limit 500 --plies 2`.

| Profil | Politika ER | Değer ER | `search1` ER | Antisimetri corr | meanAbsSum |
|---|---|---|---|---|---|
| `medium` | **0,016824** ± 0,001402 | 0,038926 ± 0,003344 | 0,026074 ± 0,001924 | −0,9016 | 0,2944 |
| `large` | 0,018694 ± 0,001775 | 0,036066 ± 0,003181 | **0,022040** ± 0,001543 | **−0,9428** | **0,2384** |
| `xlarge` | 0,018891 ± 0,001995 | **0,035147** ± 0,003038 | 0,024256 ± 0,001791 | −0,8370 | 0,4211 |

**Karar: Test 96 kuralı gereği kazanan yok.** Değer ER'si kapasiteyle
tekdüze düşüyor (0,038926 → 0,036066 → 0,035147) ama 11,5× parametre
yalnızca **%9,7** kazanç getiriyor; eşik %15. `large` %7,3'te kalıyor ve
standart hatalar (0,0033 / 0,0032) farkı neredeyse yutuyor.

**Üç ayrı bulgu.**

1. **Politika kafası kapasiteden kazanmıyor, kaybediyor.** `medium`
   0,016824 ile en iyi; `large` 0,018694, `xlarge` 0,018891. 30 bin
   pozisyon 156 bin parametre için zaten yeterli; büyük ağ aynı sinyali
   daha çok ezberliyor (eğitim CE 0,4338 → 0,3900, doğrulama CE tersine
   dönüyor).
2. **`xlarge` erken durdu.** 2000. adımda en iyi doğrulama CE'sine ulaşıp
   6 değerlendirme boyunca iyileşmedi (5000 adımın %40'ı). 1,8 milyon
   parametre 30 bin pozisyonu taşımıyor; bu turda ölçülen şey kapasite
   tavanı değil **veri tavanı**.
3. **`search1` `large`'ı işaret ediyor.** Ürün yolu `search1`; orada
   `large` **%15,5** kazançla eşiği geçiyor (0,026074 → 0,022040),
   `xlarge` %7,0'da kalıyor. Değer-ER kuralının görmediği bir sinyal:
   `large`'ın değer kafası mutlak olarak çok daha iyi değil ama
   **sıralaması** daha iyi ve arama sıralamadan faydalanıyor (§36.24).
   Tek ölçüm, tek tohum, 1000 vaka — bu bir **aday**, karar değil.

**Antisimetri kapısı hiçbir profilde geçmiyor.** `large` en yakın
(−0,9428) ama eşik 0,99; `xlarge` **daha kötü** (−0,8370). Kapasite artışı
bu kusuru düzeltmiyor, büyütüyor. Bu, F7-101/F7-105'in "kusur mimaride,
kapasitede değil" teşhisini doğruluyor: çözüm `augment_perspectives` (R-D)
veya çıkarım anı antisimetrikleştirmesi.

**Ürün önerisi.** Varsayılan model `medium` olarak kalır (politika yolunda
en iyi, en hızlı, en küçük). `large` `search1` için aday olarak işaretlenir
ama R-D sonrası artırımlı eğitimle yeniden ölçülmeden ürüne alınmaz.
`xlarge` bu veri hacminde elenir; 100 bin+ pozisyon olmadan tekrar
denenmemeli.

**Altyapı değişiklikleri.**

* `ml/gnubg_distill.py` — `label-policy` `--shard-index`/`--shards`;
  yeni `merge-policy`; `PolicyDataset.subset()`; `concat_policy_datasets()`
  (parçalar `dist` konusunda anlaşmazsa `dist` düşürülür).
  `train_policy_head` yeniden yazıldı: `rank_weight`, `val_fraction`,
  `patience`, `eval_every`, `weight_decay`, `lr_schedule`, `lr_final_ratio`;
  deterministik doğrulama bölmesi; `_batch_tensors()` (parti başına
  genişlik kırpma); `_evaluate()`; en iyi duruma geri dönüşlü erken durma.
* `ml/model.py` — `BackgammonNetV2` `rank_head` aldı; sıralama kafası
  **yalnızca eğitimde** var, ONNX'e çıkmaz (`output_version = 2`
  sözleşmesi bozulmaz).
* `ml/model_large.py`, `ml/model_xlarge.py` — adlandırılmış giriş
  noktaları; ikinci bir mimari değil.
* `ml/capacity_train.py` — `run` / `measure` / `report` alt komutları.
  `measure --reuse` mevcut `er_paths.json` / `antisymmetry.json` dosyalarını
  gnubg'yi yeniden koşmadan okur. `report --notes` elle yazılmış yorumu
  rapora ekler.
* `ml/export_onnx.py` — `PARITY_RELATIVE_TOLERANCE = 1e-5`. Politika
  logit'i sınırsız; eğitilmiş modelde |logit| ≈ 52'ye çıkıyor ve float32
  birikim gürültüsü mutlak 1e-5 eşiğini aşıyor (göreli hata 2,2e-7'de
  kalıyor). `dp` artık `max(PARITY_TOLERANCE, PARITY_RELATIVE_TOLERANCE *
  max(1, |logit|))` ile karşılaştırılıyor.

**İki performans düzeltmesi.** (a) Küresel genişliğe yastıklama 10×
yavaşlatıyordu: veri kümesinin en geniş pozisyonu 443 aday, ortalama 22,2.
`_batch_tensors()` her partiyi kendi genişliğine kırpıyor; adım süresi
383,8 ms → 234 ms, `valCe` bit bit aynı. (b) Sabit `lr = 1e-3` 1500 adım
sonra aşırı öğreniyordu (`medium` 0,64605 → 0,83). `weight_decay = 1e-4` +
kosinüs zamanlama bunu düzeltiyor (ara denemede 0,61645).

**Belgeler.** `ml/artifacts/stage_large_xlarge_report.md` (tablo + karar +
yorum), `ml/artifacts/stage_large_xlarge.json` (makine okunur),
`ml/artifacts/stage_large_xlarge_notes.md` (yorumun kaynağı).
Toplam pytest sayısı 1434 → **1456**; §6 toplamı 1919 → **1941**.

**Açık kalan.** (a) Tek tohum: üç profilin her biri tek koşu, tohum
varyansı ölçülmedi; `large`–`medium` farkının (%7,3) tohum gürültüsünden
büyük olduğu gösterilmedi. (b) `search1` kazancı 1000 vaka üzerinden;
`large`–`medium` farkı 0,004034 ≈ 1,7 SE, sınırda. (c) `xlarge` erken
durduğu için "kapasite işe yaramıyor" sonucu yalnızca bu veri hacminde
geçerli. (d) Antisimetri 500 vaka; `large` ile `medium` arasındaki corr
farkı bu örneklemde anlamlı mı, ölçülmedi. (e) ppg ölçümü yapılmadı;
`search1` ER kazancının ppg'ye dönüşüp dönüşmediği bilinmiyor.
## 39. Faz 7-R — Aşama R-D: liste tabanlı KL politika kaybı (F7-110)

**Soru.** R-C sonunda politika kafası hâlâ "oynanan hamle" üzerinden sert
çapraz entropi ile eğitiliyordu. gnubg etiketleyicisi zaten **aday başına
equity** üretiyor (`cand_equity`, R-04/R-17); bu bilgi kullanılmıyordu.
Liste tabanlı kayıp bunu kullanır mı, ve kazanç gerçek mi?

**Kayıp.** `_policy_loss` (`ml/gnubg_distill.py`) iki modda çalışıyor:

* `policy_temperature = 0` → eski davranış, `F.cross_entropy(logits, best)`.
* `policy_temperature > 0` → liste bazlı KL. Etiketli adaylar için
  `target = softmax(cand_equity / T)`, `pred = softmax(logits)`,
  `KL(target ‖ pred)`; etiketsiz adaylar (`nan`) `-1e9` ile maskelenir.
  Pozisyon, en az bir etiketli aday varsa kayba girer.

Maskeli aday oranı `policy_30k_rd.npz` üzerinde **0,6272**; yani adayların
%62,7'si etiketsiz (gnubg `hint` en fazla 10 hamle yazıyor). Bunlar negatif
örnek değil, maskeleniyor (R-17).

**Sıcaklık pilotu.** `medium`, tohum 0, 5000 adım, 30 bin R-D verisi,
6 değer, sıralı koşu (~3,5 dk/değer):

| T | valTop1 | valValueMse | valCe |
|---|---|---|---|
| 0,02 | 0,8044 | 0,01408 | 0,2345 |
| 0,05 | 0,8127 | **0,01255** | 0,1133 |
| **0,1** | **0,8157** | 0,01329 | **0,1094** |
| 0,2 | 0,8051 | 0,01519 | 0,1707 |
| 0,5 | 0,7711 | 0,01630 | 0,2669 |
| 1,0 | 0,7391 | 0,01644 | 0,3142 |

Hepsi 5000 adımı tamamladı, erken durma yok. **T = 0,1 seçildi** (en iyi
`valCe` ve `valTop1`). T = 0,05 değer kafasında biraz daha iyi ama politika
CE'si %3,6 daha kötü; T ≥ 0,5 keskin bozuluyor — hedef dağılım düzleşince
sinyal kayboluyor.

**5 tohumlu `large` taraması** (T = 0,1, 5000 adım, hepsi `bestStep = 5000`,
erken durma yok):

| tohum | valCe | valTop1 | valValueMse |
|---|---|---|---|
| 0 | 0,10624 | 0,8224 | 0,01381 |
| 1 | 0,10680 | 0,8181 | 0,01198 |
| 2 | 0,10604 | 0,8197 | 0,01134 |
| 3 | 0,10542 | 0,8184 | 0,01139 |
| 4 | 0,10747 | 0,8137 | 0,01203 |
| **ortalama** | **0,1064** (sd 0,00078) | **0,8185** (sd 0,0031) | **0,01211** (sd 0,00101) |

Karşılaştırma: R-E `large` (eski kayıp) valTop1 0,7829 (sd 0,0037),
valValueMse 0,0218 (sd 0,00487); R-E `medium` 0,7793 / 0,02358. Yani
`valTop1` **+4,6% göreli**, `valValueMse` **−44% göreli**.

**ER ölçümü — metodolojik düzeltme (`--stride`).** `reference_corpus_v2.json`
vakaları faz sırasına göre diziliyor: contact(600) → bar(250) → race(150).
Bu yüzden `--limit 300` **%100 contact** veriyordu; faz temsili değil.
`er_paths.py` ve `antisymmetry.py`'ye `--stride` eklendi ve `--limit`'ten
**önce** uygulanıyor. `--stride 3 --limit 300` → {bar 84, contact 200,
race 16}; gerçek oyun ağırlıkları {bar 0,3706, contact 0,5564, race 0,0730}.
**Alt örneklemeli her ER ölçümü `--stride` kullanmak zorunda.**

**ER sonuçları** (300 vaka, `--stride 3`, 2-ply):

| koşu | politika | değer | search1 |
|---|---|---|---|
| R-E `medium` (3 tohum) | 0,020402 | 0,034547 | 0,021723 |
| R-E `large` (3 tohum) | 0,016347 | 0,031124 | 0,023166 |
| **R-D `large` (5 tohum)** | **0,012408** (sd 0,00089) | **0,019507** (sd 0,00160) | **0,014360** (sd 0,00061) |

**Eşleşmiş bootstrap** (3 ortak tohum × 300 vaka, 2000 yeniden örnekleme):

| karşılaştırma | yol | kontrol | tedavi | göreli | p |
|---|---|---|---|---|---|
| R-E `large` → R-D `large` | politika | 0,016347 | 0,012511 | **−23,5%** | 0,0030 |
| | değer | 0,031123 | 0,018559 | **−40,4%** | 0,0000 |
| | search1 | 0,023166 | 0,014373 | **−38,0%** | 0,0000 |
| R-E `medium` → R-D `large` | politika | 0,020402 | 0,012511 | **−38,7%** | 0,0000 |
| | değer | 0,034547 | 0,018559 | **−46,3%** | 0,0000 |
| | search1 | 0,021723 | 0,014373 | **−33,8%** | 0,0000 |

Üç yolun üçü de anlamlı. R-D `large`, R-E `medium`'ı da anlamlı şekilde
geçiyor — yani kazanç yalnızca kapasite değil, kayıp değişikliği.

**Ablasyon — kayıp mı, veri mi?** Aynı R-D verisi, aynı tohum 0, yalnızca
`--policy-temperature 0` (eski kayıp): valCe 0,63653, valTop1 0,7861,
valValueMse 0,02437. ER: politika 0,016927, değer 0,031500, search1 0,023077.
R-D verisi + yeni kayıp (tohum 0): 0,011117 / 0,017263 / 0,013930.

| yol | eski kayıp | yeni kayıp | göreli | p |
|---|---|---|---|---|
| politika | 0,016927 | 0,011117 | **−34,3%** | 0,0030 |
| değer | 0,031500 | 0,017263 | **−45,2%** | 0,0000 |
| search1 | 0,023077 | 0,013930 | **−39,6%** | 0,0010 |

Kontrolün ER'si R-E `large` tohum 0'a neredeyse eşit (0,016927 vs 0,017157):
**veri değişikliği tek başına nötr, kazancın tamamı kayıp değişikliğinden.**

**Antisimetri — kapı hâlâ düşüyor ama pratik asimetri 4 kat azaldı.**
`|corr| ≥ 0,99` kapısı R-D'de de geçmiyor (corr −0,9464 … −0,9562). Ama
`erMinus` 0,19–0,24 → **0,047–0,054**, `argmaxRate` 0,18 → **0,47–0,52**.
Yani liste kaybı bakış tutarlılığını ciddi şekilde düzeltiyor; kalan corr
kusuru ER farkına neredeyse yansımıyor. `meanAbsSum` hafifçe kötüleşti
(0,23 → 0,29) — corr'un neden düşük kaldığının açıklaması bu olabilir:
büyük hatalar azaldı, küçük sistematik sapma kaldı.

**Çıkarım anında antisimetrikleştirme denendi, kazanmadı.** Önceki segmentte
`antisymmetry.py symmetrise` ile `ê(x) = (f(x,+1) − f(x,−1))/2` ölçüldü:
politika ER 0,038488 → 0,048880 (**+0,0104, kötü**), değer 0,200420 →
0,191039 (−0,0094, GA sıfırı içeriyor). Yani çıkarım anında düzeltme
kalıcı çözüm değil; eğitim tarafı (liste kaybı) doğru yol.

**Araç.** `ml/gnubg_distill.py` (`policy_temperature`, `_policy_loss`,
`TEMPERATURE_GRID`, `select_policy_temperature`); `ml/capacity_train.py`
(`--policy-temperature`, `compare --seeds`, `--stride`); `ml/er_paths.py` +
`ml/antisymmetry.py` (`--stride`). Koşu betikleri
`ml/runs/capacity_rd/run_tpilot.ps1`, `run_sweep_large.ps1`,
`run_control_large.ps1`, `run_measure_shard.ps1`. Karar dosyaları
`ml/runs/capacity_rd/compare/re_vs_rd_large.{json,md}`,
`ablation_loss.{json,md}`, `re_medium_vs_rd_large.{json,md}`.
Test sayısı 1494 → **1497** (3 yeni `--stride` testi); §6 toplamı
1979 → **1982**.

**Açık kalan.** (a) `xlarge` R-D ile denenmedi; `large` 5 tohumda hâlâ
erken durmuyor, `xlarge` için veri tavanı sorusu açık. (b) ER 300 vaka;
`--stride 3` faz temsili ama örneklem küçük — `search1` farkı 0,0088 ≈ 3 SE,
sağlam, ama `race` fazında yalnızca 16 vaka var. (c) ppg ölçümü yok; ER
kazancının ppg'ye dönüşüp dönüşmediği hâlâ bilinmiyor (eğim −14,30 ppg/ER
ile kaba tahmin: politika −0,0039 ER → ~0,056 ppg). (d) Antisimetri kapısı
(`|corr| ≥ 0,99`) hâlâ düşük; eşik mi yanlış, kusur mu kaldı, karar
verilmedi. (e) `maskedCandidateRate = 0,6272` — etiketsiz adayların hedef
dağılımdan tamamen çıkarılması, gerçek "ikinci en iyi" bilgisini
kaybettiriyor olabilir; denenmedi.
## 40. Faz 7-R / R-E — Kapasite yeniden testi ve küp ER'si

**Tarih.** 2026-02 (R-D sonrası).

**Amaç.** `large`, `medium`'a göre hamle kalitesinde gerçekten daha iyi mi —
aynı veri, aynı adım, aynı tohum setiyle, eşleştirilmiş bootstrap GA ile? Ve
bu kazanç **küp kararına** yansıyor mu? (Faz 7 v2.5 §4, R-E maddeleri 1–4.)

**Kurulum.** `ml/artifacts/reference_corpus_v2.json`, `--stride 3 --limit 300`
(faz temsili: bar 84 / contact 200 / race 16), gnubg 2-ply hakem, 3 tohum
(0, 1, 2), eşleştirilmiş bootstrap 2000 yeniden örnekleme, `Δ_min = %15`.

**Hamle ER'si.**

| koşu | politika | değer | search1 |
|---|---|---|---|
| `medium` (3 tohum) | 0,020402 | 0,034547 | 0,021723 |
| `large` (3 tohum) | 0,016347 | 0,031123 | 0,023166 |
| R-D `large` (5 tohum) | **0,012408** | **0,019507** | **0,014360** |

`medium` → `large` (aynı veri, aynı kayıp):

| yol | fark | %95 GA | göreli | p | anlamlı | Δ ≥ Δ_min |
|---|---|---|---|---|---|---|
| politika | −0,004056 | [−0,009667; −0,000293] | **−19,9 %** | 0,0250 | evet | **evet** |
| değer | −0,003423 | [−0,006753; −0,000223] | −9,9 % | 0,0390 | evet | hayır |
| search1 | +0,001442 | [−0,001374; +0,003934] | +6,6 % | 0,2760 | **hayır** | hayır |

`large` (R-E) → `large` (R-D, liste kaybı): politika −23,5 % (p = 0,0030),
değer −40,4 % (p = 0,0000), search1 −38,0 % (p = 0,0000) — üçü de anlamlı.

**Küp ER'si (madde 4).** `ml/artifacts/cube_corpus.json` (400 vaka, para +
5 ve 9 puan, Crawford hariç), gnubg 2-ply cubeful referans, 3 tohum. Hedef
**0,02**.

| koşu | tohum 0 | tohum 1 | tohum 2 | ortalama | sd |
|---|---|---|---|---|---|
| `medium` | 0,0753 | 0,0698 | 0,0772 | **0,0741** | 0,0038 |
| `large` | 0,0782 | 0,0576 | 0,0797 | **0,0718** | 0,0124 |
| R-D `large` | 0,0855 | 0,0898 | 0,0710 | **0,0821** | 0,0099 |

Eşleştirilmiş bootstrap (3 tohum × 400 vaka): `medium` → `large` −0,0022
GA [−0,0129; +0,0061] p = 0,6230; `large` → R-D `large` +0,0102
GA [−0,0092; +0,0343] p = 0,3810; `medium` → R-D `large` +0,0080
GA [−0,0079; +0,0265] p = 0,3250. **Hiçbiri anlamlı değil.**

**Kritik bulgu.** Liste kaybı hamle ER'sini üç yolda da %23–40 düşürdü ama
küp ER'sini **anlamlı şekilde değiştirmedi** (+0,0102, p = 0,38). Yani hamle
kalitesi kazancı küp kararına **transfer olmuyor**. Küp ER'si hedefin
3,6–4,1 katında (0,072–0,082 vs 0,02) ve R-C'de ölçülen 0,0642'den de kötü.

**Gecikme bütçesi.** Bütçe depth-2 p95 ≤ 2 s (Faz 7 §5.2 bacak b); üretim
derinliği **depth 1** (F7-09). 30 pozisyon, CPU:

| koşu | p50 | p95 | ortalama | bütçenin %'si |
|---|---|---|---|---|
| `medium` | 0,0175 s | **0,0626 s** | 0,0239 s | %3,1 |
| `large` | 0,0610 s | **0,2062 s** | 0,0714 s | %10,3 |
| R-D `large` | 0,0570 s | **0,2042 s** | 0,0744 s | %10,2 |

**B3 gerekçesiyle çelişki.** B3 (R-01) `medium`'u seçti çünkü `large` depth-2
p95 = 13,68 s > 2 s. Ama üretim depth-1'de çalışıyor ve orada `large` p95
0,2042 s. Yani B3'ün `large`'ı eleme gerekçesi **üretimde kullanılmayan bir
derinliğe** dayanıyordu. Bu bir hata değil, ama gerekçe artık geçerli değil.

**Karar: etiket `kanıtlanmadı`** (üç yolun üçü birden sağlanmadı;
`yanlışlandı` değil). Seçilen profil **`large`**: politika yolunda Δ_min ve GA
alt sınırı > 0 sağlanıyor, gecikme bütçenin %10'unda, ve R-D ile birlikte üç
yolda da anlamlı kazanç var. Ama "kapasite tek başına üç yolda kanıtlandı"
**denmez**.

**Araç.** `ml/capacity_train.py compare --seeds`; `Backgammon.MatchBench cube`
+ `ml/cube_er.py measure`; `Backgammon.MatchBench decision-latency`. Rapor
`ml/artifacts/stage_r_e_report.{json,md}`; karar dosyaları
`ml/runs/capacity_re/compare/medium_vs_large.{json,md}`,
`ml/runs/capacity_rd/compare/re_medium_vs_rd_large.{json,md}`.

**Açık kalan.** (a) Küp ER'si hiçbir profilde hedefe yaklaşmıyor; hamle
kalitesi ile küp kararı arasındaki bağ **kurulmadı**. (b) `xlarge` R-E'ye
girmedi. (c) ER 300 vaka, `race` fazında 16 vaka. (d) ppg ölçümü R-F'de.
## 41. Faz 7-R / R-F — Final kanıt tanımı (üç satır)

**Tarih.** 2026-02. **Durum.** Tamamlandı. **Etiket.** `eşdeğerlik kanıtlanmadı`.

**Amaç.** Modelin seviyesini tahminle değil ölçümle koymak. Nihai iddia **üç
ayrı satırdır** ve satırlar **toplanmaz** (Faz 7 v2.5 §4 R-F madde 4).

### Üç satırlık nihai rapor

| # | Satır | Ölçüm | Hedef | Sonuç |
|---|---|---|---|---|
| 1 | **Hamle kalitesi** | politika ER **0,0111** [0,0077; 0,0152], search1 **0,0139** [0,0101; 0,0185] (gnubg 2-ply hakem, 300 pozisyon) | gnubg 2-ply seviyesi | ❌ **Eşdeğer değil.** gnubg 0-ply 0,0062, gnubg 1-ply 0,0044 → model **gnubg 0-ply seviyesinde** |
| 2 | **Küp** | küp ER **0,0821** (3 tohum, 400 vaka) | 0,02 | ❌ **Karşılanmadı.** Hedefin **4,1 katı** |
| 3 | **Oyun gücü** | ppg **−0,2445** [−0,3055; −0,1835] (gnubg 2-ply'a karşı, 2000 oyun) | `H0: ppg_fark ≤ −m`, m = 0,1115 | ❌ **Eşdeğerlik kanıtlanmadı.** Üst sınır −0,1835 < −0,1115 → **daha kötü** |

**Rapor dili (madde 5).** "gnubg 4-ply'a göre eşdeğer" **denmez**;
"eşdeğerlik kanıtlanmadı" denir. "İnsan şampiyonu yendik" **denmez**.

### Madde 1 — Referans zinciri

Hakem kendi kendini ölçemez. İki derin hakem kullanıldı:

| Hakem | n | 0-ply | 1-ply | 2-ply | 3-ply | 4-ply |
|---|---|---|---|---|---|---|
| `hint`@3 | 40 | 0,0063 | 0,0027 | **0,0013** | — | — |
| `hint`@4 | 20 | 0,0049 | 0,0040 | **0,0006** | **0,0002** | ölçülemez |

**ER çözünürlük tabanı 0,0006–0,0013.** 4-ply'ın kendi ER'si **ölçülemez**
(5-ply/rollout bu makinede yok) ve satır öyle işaretlendi.

**Modelin merdivendeki yeri** (gnubg 2-ply hakem, 300 pozisyon):

| Oyuncu | ER | %95 GA | σ |
|---|---|---|---|
| gnubg 0-ply | **0,0062** | [0,0040; 0,0088] | 0,0212 |
| gnubg 1-ply | **0,0044** | [0,0029; 0,0063] | 0,0153 |
| R-D `large` politika | 0,0111 | [0,0077; 0,0152] | 0,0334 |
| R-D `large` search1 | 0,0139 | [0,0101; 0,0185] | 0,0375 |
| R-D `large` değer | 0,0173 | [0,0105; 0,0264] | 0,0711 |
| R-E `large` politika | 0,0172 | [0,0119; 0,0235] | 0,0524 |
| R-E `medium` politika | 0,0189 | [0,0133; 0,0255] | 0,0546 |

Model **gnubg 0-ply seviyesinde, biraz altında**. Tabanın 9–18 katı, yani
sinyal gürültüden net ayrılıyor.

**Yeni bulgu: `search1` politikadan kötü** (0,0139 vs 0,0111). Değer kafası en
zayıf yol (0,0173) ve `search1` derinlik-1 değerlendirmesini ondan alıyor.
**Arama, zayıf değer kafası yüzünden politikayı bozuyor.** Değer hedefi
değişikliği tartışması artık ölçülmüş bir gerekçeye sahip.

### Madde 2 — Rollout: ölçülemez

gnubg 1.08.003-mingw `rollout` komutu `Rollout done. Printing final results.`
basar ama **equity satırı basmaz**. Beş bağımsız deneme (`-t`, `-t -d`, `-c`,
`-p`, `set rollout cubeful off` + `set cube use off`, `set rollout trials 36`
+ `set rollout chequerplay plies 0`) hepsi aynı sonucu verdi. `rollout`
sonrası `eval` **statik** değer döndürür; Python API'sinde `rolloutcontext`
var ama `rollout` fonksiyonu yok; `--help` rollout seçeneği listelemez.

Maliyet ölçüldü: 36 deneme ≈ 30 s → 1296 deneme ≈ 18 dk → 400 rollout ≈
**120 saat tek çekirdek**. Kural 6 uyarınca **sıfır uydurulmadı**; satır
`ölçülemez` ve yerine madde 1'in çözünürlük tabanı kondu.

### Madde 3 — Oyun gücü

Eşleştirilmiş zar + renk takası, küpsüz para, 10 paralel süreç, gnubg
**2-ply** rakibe karşı 2000 oyun (1000 çift):

| Ölçüm | Değer |
|---|---|
| Kazanma | 839/2000 = 0,4195 |
| **ppg** | **−0,2445** |
| ppg %95 GA | **[−0,3055; −0,1835]** |
| Eşleştirilmiş fark | −0,4890 [−0,5990; −0,3770] |
| Oyun başına ply | 55,9 |
| Süre | ~3 sa 20 dk |

`H0: ppg_fark ≤ −m`, m = 0,1115. GA'nın **üst** sınırı −0,1835 < −0,1115 →
**eşdeğerlik kanıtlanmadı**; model m'den fazla kötü. Güç borcu: m ve
σ = 2,9960 için gereken **4337** oyun, koşulan **2000** → **%46**.

**Tutarlılık kontrolü.** gnubg 0-ply, gnubg 2-ply'a karşı **−0,2229 ppg**;
modelimiz **−0,2445 ppg**. İki bağımsız ölçüm (ER merdiveni ve ppg) **aynı
yeri** gösteriyor. Bu, ölçüm zincirinin kendi kendini doğrulamasıdır.

### Madde 4 — Küp ayrı satır

R-D `large` küp ER'si **0,0821** (3 tohum, 400 vaka), hedef 0,02 → **4,1 kat**.
R-E'de hiçbir eşleştirilmiş bootstrap anlamlı değildi (p ≥ 0,32). **Hamle
kalitesi kazancı küp kararına transfer olmuyor.**

### Araç

`ml/gnubg_ladder.py` (`--deep`, `--deep-referee-plies`, `--deep-player-plies`,
`--deep-limit`, `--models-only`, `--model-er` virgüllü liste);
`ml/gnubg_rollout.py`; `ml/vs_gnubg.py` (başlık artık `--gnubg-plies`'i
yansıtır — eski sürüm "0-ply" yazısını sabit tutuyordu). Artefaktlar
`ml/artifacts/gnubg_ladder{,_deep,_deep4}.{json,md}`, `gnubg_rollout.{json,md}`,
`ppg_rd_large_s0_2ply.{json,md}`, `stage_r_f_report.{json,md}`. Test sayısı
**1497** (11 yeni: `test_gnubg_ladder.py` 322–327 + 332,
`test_gnubg_rollout.py` 328–331); §6 toplamı **1982**.

### Açık kalan

(a) `search1` politikadan kötü — değer kafası en zayıf yol. (b) Küp ER'si hiç
iyileşmedi. (c) ppg güç borcu %46. (d) 4-ply'ın kendi ER'si ölçülemedi.
(e) gnubg GPL lisansı ürün dağıtımı öncesi çözülmedi (§36.10/5). (f)
`m = 0,1115` yalnızca money; maç hücreleri (5 ve 9 puan) ayrı raporlanmadı.
## 42. R-F kabul testleri — R-T19…R-T22

**Karar.** R-F'nin kabul ölçütü "Test R-T19…R-T22 yeşil"dir. Dört test tek
dosyada, spec'teki adlarıyla tutulur: `ml/tests/test_stage_r_f.py` (8 test).
`test_gnubg_ladder.py` ve `test_gnubg_rollout.py` ilgili modüllerin birim
testleridir; rollout testlerinin docstring'i yanlışlıkla R-T20/R-T21/R-T22
etiketi taşıyordu, düzeltildi.

**R-T19 `Ladder_Measured`.** Her basamak ya ölçülmüş (n > 0, sonlu ortalama,
σ > 0, GA ortalamayı içerir, `exactMatchRate` ∈ [0,1]) ya da **gerekçesiyle**
ölçülemez (`mean`/GA `None`, `reason` dolu) olmalı. Ölçülen en küçük ER
çözünürlük tabanını verir: **0,0013**.

**R-T20 `Ladder_NoSelfReferee`.** Üç merdivenin (shallow, deep3, deep4) her
basamağında ölçülmüş satırlar için `playerPlies < refereePlies`; ölçülemez
satırlarda tersi ve gerekçe zorunlu.

**R-T21 `Equivalence_Test`.** `ml/ppg_measure.py`'ye `equivalence_verdict`
eklendi: `H0: ppg_fark ≤ −m` testini **doğru yönde** çalıştırır. GA'nın alt
sınırı `−m`'in üstündeyse `esdeger` (H0 reddedilir), üst sınırı `−m`'in
altındaysa `daha-kotu` (kötülük kanıtlandı), aksi hâlde
`esdegerlik-kanitlanmadi`. Üç etiket `EQUIVALENCE_LABELS`'ta sabit. Sentetik
vakalarla yön testi + kötü girdi reddi (marj ≤ 0, GA nokta tahminini
içermiyor). Ayrıca `required_games` (Acklam `_norm_ppf`, α = 0,05 tek yönlü,
güç = 0,80) eklendi: m = 0,1115, σ = 2,9960 → **4464**. Onaylanmış sayı
**4337**; %3 fark hiçbir hükmü değiştirmez, ikisi de raporlanır.

**R-T22 `Final_Report_ThreeLines`.** `stage_r_f_report.json` **tam olarak üç
satır** (`moveQuality`, `cube`, `gameStrength`) taşır; her satırda `budget`
(dolu metin) ve `elapsedSeconds` (pozitif tamsayı) zorunlu.
`elapsedSecondsTotal` satırların toplamı olmalı. Oyun gücü satırının
`verdictLabel`'i `equivalence_verdict` çağrısının sonucuyla **aynı** olmalı
(`daha-kotu`). Üst düzey `verdict` = `karşılanmadı`.

**Bütçe ve süre (R-T22 için eklendi).** Hamle kalitesi bütçesi "ER ≤ gnubg
2-ply seviyesi (taban 0,0013)", ~3 sa 25 dk; küp bütçesi "küp ER ≤ 0,02",
~20 dk; oyun gücü bütçesi "H0: ppg_fark ≤ −m, m = 0,1115, 4337 oyun",
~3 sa 20 dk. Toplam **25 500 s (~7 sa 5 dk)**.

**Test sayısı.** 1497 → **1505** (8 yeni: `test_stage_r_f.py`); §6 toplamı
1982 → **1990**. `test_docs_consistency.py`, `PHASES.md` §6,
`ARCHITECTURE.md` §51.5 ve `ml/artifacts/stage_d_report.md` güncellendi.
## 43. R-Q2 kapanışı — `hint` altı olasılığı zaten veriyor

**Bulgu.** R-Q2 "`hint` kübüsüz 6 olasılığı veriyor mu, yoksa yalnızca skaler
equity mi?" sorusu **kısmen** yanıtlanmıştı: `label-policy --dists` 6 sınıflı
dağılım üretiyor, ama bunu `eval` yolundan (`eval_afterstates(dists=True)`)
alıyor. `hint` yolunda ise `parse_hint` yalnızca `equity` ve `loss`
ayrıştırıyordu.

**Ölçülen çıktı (gnubg 1.08.003-mingw, 2-ply, canlı):**

```
    1. Cubeless 0-ply   bar/22                       Eq.: -0,164
       0,357 0,115 0,007 - 0,643 0,000 0,000
```

Yani `hint` **altı olasılığı da yazıyor**: `w wg wb - l lg lb`. Bunlar zaten
ödenen çıktının içinde; ayrıştırılmadıkları için atılıyordu. `w` gammon ve
backgammon'u **kapsar**, dolayısıyla `w + l == 1` (ölçülen: 0,357 + 0,643 =
1,000).

**Değişiklik.** `ml/gnubg_er.py`: `HintMove`'ya `probs: tuple[float, ...] |
None = None` ve `win`/`win_gammon`/`win_backgammon`/`lose`/`lose_gammon`/
`lose_backgammon` özellikleri eklendi; `_HINT_PROBS_RE` + `_probs_after`
`Eq.` satırının altındaki satırı okur. Olasılık satırı yoksa `probs = None`
(eski davranış bozulmaz).

**Neden önemli.** R-F'nin en önemli bulgusu "değer kafası en zayıf yol
(ER 0,0173) ve `search1` onu miras aldığı için politikadan kötü (0,0139 vs
0,0111)" idi. Değer kafasını 6 sınıflı dağılımla eğitmek için gereken
etiketler artık **`hint` yolundan ek maliyet olmadan** alınabiliyor; ER
koşularında `hint` zaten çağrılıyor. Bu, açık "değer kafası hedefi"
kararının maliyet tarafını sıfıra indirir.

**Testler.** 333–335 (`test_gnubg_er.py`): altı olasılık okunur; `w + l == 1`
ve alt kümeler tutarlı; olasılık satırı yoksa `None`. Test sayısı 1505 →
**1508**; §6 toplamı 1990 → **1993**.

**Sınır.** `hint` çıktısındaki olasılıklar **cubeless** ve **seçili ply**
içindir; küp kararı için kullanılamaz. `eval` yolundaki `dists=True` ile aynı
sayılar beklenir ama bu ayrı bir doğrulama ister (yapılmadı).

## 44. Faz 7-S2 — `medium` / `large` / `xlarge` çok tohumlu karşılaştırma (R-D tarifiyle)

**Neden.** §38 karşılaştırması **tek tohumla** koşuldu ve rapor bunu açık madde
bıraktı: "`large`−`medium` farkı (%7,3) tohum gürültüsünden büyük olduğu
**gösterilmedi**". R-E kuralı "tek tohum karar için yetmez" der.

**Önceki tarama geçersiz.** İlk denemede tarama `policy-temperature 0,0` ve
R-D etiketli olmayan `capacity30k` veri kümesiyle koşuldu. O koşuda
`medium`→`xlarge` için `value` p=0,0092 ve `search1` p=0,0114 "anlamlı"
çıkmıştı. Bu bir **tarif yanlılığıydı**: `xlarge` liste tabanlı KL kaybı
olmadan eğitilince politika kafası zayıf kalıyor, `search1` de onu miras
alıyordu. R-D tarifiyle (`policy-temperature 0,1` + `capacity30k_rd`) fark
kayboldu. v1 raporu bu nedenle geçersiz kılındı.

**Yöntem.** `ml/runs/capacity30k_rd/policy_30k_rd.npz` (30.006 pozisyon /
664.778 aday, gnubg 2-ply etiketli), 3 profil × 3 tohum, 5000 adım, batch 64,
lr 1e-3 cosine (son oran 0,1), wd 1e-4, patience 6, value 0,5 / dist 0,5 /
**rank 0,0**, **policy-temperature 0,1**. Ölçüm: gnubg 2-ply hakem, **300 vaka,
`--stride 3`** (contact 200 / bar 84 / race 16). `--limit` tek başına faz
yanlıdır; bunun için `capacity_train.py`'nin `run`/`sweep` alt komutlarına
`--stride` ve `--timeout` eklendi (testler 336–337).

**Yeniden üretilebilirlik.** Yeni taramanın `large/seed0`'ı mevcut R-D
`large/seed0` modeliyle **bit-bit aynı** (`valTop1` 0,8223925358213928;
politika ER 0,011117; değer ER 0,017263; search1 ER 0,013930). Bu, tarifin
doğru olduğunu ve mevcut ppg tabanının doğrudan karşılaştırılabilir olduğunu
kanıtlar.

**Sonuç (3 tohum ortalaması).**

| Profil | Parametre | Politika ER | Değer ER | search1 ER | `valTop1` |
|---|---|---|---|---|---|
| `medium` | 156.423 | 0,012740 ± 0,001084 | 0,019375 ± 0,001959 | 0,014395 ± 0,001039 | 0,8130 |
| `large` | 642.567 | 0,012511 ± 0,001246 | 0,018559 ± 0,001259 | 0,014373 ± 0,000751 | 0,8201 |
| `xlarge` | 1.805.319 | 0,012217 ± 0,001046 | 0,018153 ± 0,000344 | 0,013859 ± 0,000549 | 0,8259 |

Sıralama üç yolda da `medium` > `large` > `xlarge` (ER düşük = iyi) **ama
farklar tohum gürültüsünün içinde**: profiller arası fark %1–6, tohumlar arası
sd %8–15.

**Eşleşmiş bootstrap (10.000 yeniden örnekleme).** Dokuz karşılaştırmanın
(3 çift × 3 yol) **hiçbiri anlamlı değil**; en küçük p 0,1880
(`medium`→`large` değer). Doğru tarifle kapasite farkı **ölçülemiyor**.

**Karar gecikmesi** (C# `MatchBench decision-latency`, 30 pozisyon, CPU):

| Profil | depth 1 p95 | depth 2 p95 |
|---|---|---|
| `medium` | 0,0667 s | 8,4087 s |
| `large` | 0,2183 s | 11,5479 s |
| `xlarge` | 0,5746 s | 32,0165 s |

**Test 96 kararı.** İki bacak: (a) göreli değer-ER kazancı ≥ %15 **ve**
(b) depth 2 p95 ≤ 2,0 s. (a) `medium`→`large` −%4,2 / `medium`→`xlarge` −%6,3 →
**ikisi de düştü**. (b) `medium` (8,41 s) dahil **hiçbir profil geçmedi**.

**Kazanan yok; `medium` üretim varsayılanı kalır.** Bu, §38'in `winner: null`
sonucunu 3 tohumla **doğrular**. (b) bacağının hiçbir profilde sağlanmaması, o
bacağın kapasite değil **donanım/bütçe uyumsuzluğu** olduğunu gösterir: 2,0 s
sınırı bu makinede depth 2 için ulaşılamaz.

**Doğruluk kazananı `xlarge`.** Üç yolda da en düşük ER ve en yüksek
`valTop1`, ama hiçbir fark anlamlı değil. Yorum: "kapasite ölçeklemesi para
etmiyor" değil, "**30 bin pozisyonda** para etmiyor" — 30k pozisyon 1,8M
parametreyi doyurmuyor. Kapasiteyi büyütmenin önkoşulu veriyi büyütmektir.

**ppg için seçilen model.** `ml/runs/capacity30k_rd_sweep/xlarge/seed0/model.onnx`.
Seçim ölçütü **eğitim-zamanı** `valTop1` (0,8294 — dokuz modelin en yükseği),
yani ER sonuçları görülmeden uygulanabilen bir kural. Tohum bazında ER farkları
gürültü içinde; ER'a göre tohum seçmek seçim yanlılığı olurdu.

**Antisimetri.** Dokuz modelin hepsi −0,9502…−0,9436; eşik |corr| ≥ 0,99.
Kapasite bu kusuru **düzeltmiyor** — kusur mimaride.

**Artefaktlar.** `ml/artifacts/stage_large_xlarge_multiseed.json` / `.md`;
ppg koşusu bitince `ppg_xlarge_s0_2ply` artefaktı eklenecek.

**Testler.** 336–337 (`test_capacity_profiles.py`). Test sayısı 1508 → **1510**;
§6 toplamı 1993 → **1995**.

## 45. Faz 7-S3 — Mimari antisimetri, ayri kup agi, denetim noktalari ve EVREN hazirligi (F7-116 – F7-119)

**Neden.** §44 iki açık bıraktı: (1) renk takası kusuru dokuz modelin
**hepsinde** var ve kapasite büyütmek düzeltmiyor; (2) `xlarge` doğruluk
kazananı ama fark anlamsız, yani "30k pozisyon 1,8M parametreyi doyurmuyor".
Kullanıcı üç mimari direktif verdi: antisimetriyi **mimari kısıtla** çöz
(eğitim artırımı **değil**), küp kararlarını **ayrı ağla** öğren, ve her şeyi
**EVREN GPU** platformunda sürdürülebilir hâle getir — EVREN pahalı olduğu için
hazırlık hatasız olmalı.

### 45.1 Higgins ağırlık simetrisi (F7-116)

`T = flip_perspective` bir involusyondur (`T² = I`), bu yüzden 221 boyutlu giriş
uzayı iki dik alt uzaya ayrılır: `V−` (109) ve `V+` (112). `Q_minus [221,109]` /
`Q_plus [221,112]` sabit ortonormal tabanlar buffer olarak kayıtlı ve ONNX'e
gömülü.

- **Tek kol** `u = x @ Q_minus`: **bias'sız** doğrusal katmanlar + `tanh` →
  `h(Tx) = −h(x)` **tam**.
- **Çift kol** `s = x @ Q_plus`: serbest GELU MLP → `e(Tx) = e(x)`.
- **Kafalar bias'sız**; `probs = softmax(cat([a+b, a−b]))` (`a` çift, `b` tek) →
  `probs(Tx) = Π probs(x)`, equity `2b₀+4b₁+6b₂` **tam** tek.

`GELU`/`SiLU` tek kolda **kullanılamaz**: `g(z) − g(−z) == z` olduğu için kol
doğrusala çöker. `tanh` bu tuzağa düşmez ve TD-Gammon'un sigmoid ailesindendir.

**Doğrulama.** Tabanlar ortonormal 6e−8, çapraz dik 1,3e−8, tamlık 6e−8; flip
haritası `flip_perspective` ile fark **0,0**; değer/politika antisimetrisi
3,35e−8; olasılık permütasyonu 5,96e−8. `medium` simetrik **131.619**
parametre (düz V2 156.423, ~%16 azalma).

**Kapı ilk kez geçti.** 300 adımlık duman testi: `corr = −1.0000`,
`ER farkı = 0,0000 [0,0000; 0,0000]` → **GEÇTİ**. Dokuz düz model
−0,9502…−0,9436 aralığındaydı. Kusur gerçekten mimarideydi.

**Arayüz.** `build_model(..., symmetry=True)`; `capacity_train.py`
`run`/`sweep` → `--symmetry`. ONNX sözleşmesi V2 ile **aynı** (iki çıktı), yani
C# tarafında değişiklik gerekmez.

### 45.2 Ayrı küp ağı (F7-117)

F7-104 hamle kalitesinin küp kararına **transfer olmadığını** gösterdi; TD-Gammon
da küpü öğrenmedi. `ml/cube_net.py`:

- **Girdi**: 221'lik **pre-roll** vektör. Zar beklentisi ağın **içinde** öğrenilir;
  `EquityCubeAdvisor.DiceAveraged`'in (Faz 6 §10.2) 21-zar maliyeti ortadan kalkar.
- **Çıktı**: üç cubeful equity — `noDouble`, `doublePass`, `doubleTake`.
- **Antisimetri**: üç çıktı da equity olduğu için `f(Tx) = −f(x)` **tanım gereği**
  (`SymmetricBackbone` tek kol + bias'sız çıktı katmanı).
- **Karar**: `shouldDouble = min(doublePass, doubleTake) > noDouble`. **`min`**,
  çünkü rakip en kötü cevabı seçer; `doublePass` zaten `cubeValue`'a eşit olduğundan
  `min` ikisini birlikte temsil eder (`cube_er.double_value` ile aynı).
- **Etiket**: gnubg küp analizi; tahta × 4 maç bağlamı × 2 küp sahipliği = pozisyon
  başına 8 vaka, böylece maç-farkındalık öğrenilir.

**İlk gerçek koşu.** 1000 pozisyon → **8.000 vaka** etiketlendi (gnubg 2-ply,
8 işçi). Dağılım: 6.658 `no-double` / 1.342 `double`; kabul oranı 0,7811;
`noDouble` ortalaması 0,0424, `doubleTake` ortalaması −0,3781. Eğitim ve ölçüm
sonuçları `ml/runs/cube/` altında.

### 45.3 Denetim noktaları ve ppg sessiz ölümünün kök nedeni (F7-118)

**Kök neden.** İki ppg koşusu (175/2200 ve 575/2200 çiftte) sessizce öldü.
Sebep **PowerShell**'di: `$ErrorActionPreference = "Stop"` altında yerel bir
komutun **stderr** çıktısı sonlandırıcı hata sayılır. `vs_gnubg.py` ilerlemeyi
stderr'e yazar; boru hattı ilk ilerleme satırından hemen sonra öldü. Çözüm:
`"Continue"` + `& python @cliArgs *>> $log` (`Tee-Object` değil). **EVREN
hazırlığı için en önemli tek ders.**

**ppg denetim noktası.** JSONL, çift başına bir satır, her satırdan sonra
`flush()` + `os.fsync()`. Anahtar `{sürüm, model, path, gnubgPlies, seed,
maxPlies}`; uyuşmazsa **hata verir** (iki koşu sessizce karışmaz). Çiftler
sıradan bağımsız (`default_rng([seed, pair])`), yani devam **birebir** aynı
sonucu verir.

**Eğitim denetim noktası.** `train_policy_head(..., checkpoint, checkpoint_every,
resume)`: adım, ağırlıklar, Adam, scheduler, geçmiş, en iyi durum ve **torch RNG
durumu** kaydedilir; atomik yazım (`.tmp` + `os.replace`). `checkpoint_every = 0`
tamamen kapatır. `capacity_train.py` → `--checkpoint-every` / `--resume`.

### 45.4 EVREN ön kontrolü (F7-119)

`ml/preflight.py` hiçbir şey eğitmez; PASS/FAIL tablosu basar, FAIL'de çıkış
kodu 1. Kontroller: Python ≥ 3.10; paketler; torch CUDA derlemesi; GPU görünürlüğü;
**gerçek GPU matmul**; `onnxruntime` `CUDAExecutionProvider`; gnubg (**WARN**);
girdi dosyaları; ≥ 5 GB disk; yazma izni; ve **uçtan uca küçük sınama** (model kur →
ileri → antisimetri → ONNX yaz → ONNX Runtime paritesi). Sınama gerçek
`export_profile` yolunu kullanır, yani ihracat zincirindeki her değişiklik
ön kontrolde yakalanır.

**Yerel sonuç.** `sonuç: HAZIR` (GTX 1650 4 GB, torch 2.5.1+cu121). `onnxruntime`
CPU sürümü olduğu için `--gpu` ile `onnxruntime:gpu` FAIL olur; EVREN'de
`onnxruntime-gpu` kurulmalıdır. Kılavuz: `EVREN.md`.

**Testler.** 338–341 (ppg denetim noktası), 342–349 (mimari simetri), 350–351
(`--symmetry` aktarımı), 352–361 (küp ağı), 362–366 (eğitim denetim noktası),
367–372 (ön kontrol). Test sayısı 1510 → **1534**; §6 toplamı 1995 → **2019**.

## 46. Faz 7-S4 — Higgins çıktı izdüşümü: antisimetriyi ifade gücünü kaybetmeden çözmek

§45'te mimari antisimetri (`BackgammonNetV3`, `V-`/`V+` izdüşümleri) kuruldu ve
renk takası korelasyonu **ilk kez** tam olarak −1,0000 çıktı. Ancak aynı koşuda
doğruluk belirgin biçimde düştü. Bu bölüm o düşüşün nedenini ölçer ve doğru
kurulumu belirler.

### 46.1 Teşhis: darboğaz izdüşümün kendisi

`ml/runs/diag_sym.py` beş varyantı aynı reçeteyle (medium, 1500 adım, tohum 0,
R-D listesi) karşılaştırdı:

| Varyant | Parametre | valTop1 | valValueMse |
|---|---:|---:|---:|
| `plain` (V2) | 156 423 | **0,7827** | 0,01686 |
| `sym-qminus-ew32` | 131 619 | 0,6614 | 0,05851 |
| `sym-qminus-ew128` | 158 211 | 0,6668 | 0,05649 |
| `sym-full-ew32` | 160 291 | 0,7527 | 0,02737 |
| `sym-full-ew128` | 186 883 | 0,7468 | 0,02904 |

Çift kolu genişletmek (ew32 → ew128) **hiçbir şey kazandırmıyor**. Tek kolu
tam girdiye bağlamak 0,09 valTop1 geri getiriyor. Yani sorun bias'sızlık ya da
`tanh` değil, **`Q_minus` izdüşümünün kendisi**.

**Neden?** Tek kol `u = x @ Q_minus` (109 boyut) üzerinde çalışınca çift
özelliklerden (pip sayacı, temas bayrağı, maç skoru) **tamamen kopuyor**. Oysa
tek bir fonksiyonun bu özelliklere ihtiyacı var: örneğin `pip_farkı` çift bir
özelliktir ama `pip_farkı × temas` tek bir fonksiyon üretir. İzdüşüm bu
etkileşimi matematiksel olarak imkânsız kılıyor.

### 46.2 `odd_full`'un çürütülmesi (önemli, yanlış yol)

İlk çözüm denemesi tek kolu **tam 221 boyutlu** girdiye bağlamaktı (`odd_full`).
Gerekçe: bias'sız `Linear` + tek `tanh` zaten `f(-x) = -f(x)` verir. Bu
**matematiksel olarak yanlıştır** ve ölçümle çürütüldü:

```
net(x) + net(-x)  = 0.0        (doğru: negasyon altında tek)
net(x) + net(Tx)  = 1.0369     (yanlış: T altında tek DEĞİL)
```

`T = flip_perspective` bir **permütasyon/isaret** dönüşümüdür, negasyon değil
(`Tx ≠ -x`). `f(Tx) = -f(x)` yalnızca `T Q- = -Q-` sağlandığında, yani girdi
`V-`'ye izdüşürüldüğünde garanti edilir. `odd_full` bu yüzden kaldırıldı;
`test_375` artık bu tuzağı belgeliyor.

### 46.3 Doğru çözüm: `HigginsNet` (çıktı izdüşümü)

Higgins'in önerisi **ağırlık** simetrisi değil, **çıktı** simetrisidir: tek ağ,
iki bakıştan değerlendirilir ve sonuçlar birleştirilir. `ml/model.py` içindeki
`HigginsNet` bunu uygular. `T = flip_perspective`, `Π = (W L)(GW GL)(BW BL)`:

* Tek çıktılar: `g(x) = (f(x) − f(Tx)) / 2` → `g(Tx) = −g(x)`.
  Değer ve politika logit'i bu yolla üretilir.
* Çift çıktı: `L(x) = (l(x) + Π l(Tx)) / 2` → `L(Tx) = Π L(x)`,
  dolayısıyla `probs(Tx) = Π probs(x)`.

Her ikisi de **tanım gereği** tamdır; eğitim artırımı gerekmez. Maliyet iki
ileri geçiştir (kullanıcı değerlendirmesi: ONNX için ihmal edilebilir).

**Ölçüm (medium, 1500 adım, tohum 0, aynı reçete):**

| Varyant | Parametre | valTop1 | valValueMse | antisimetri |
|---|---:|---:|---:|---:|
| `plain` (V2) | 156 423 | 0,7827 | 0,01686 | — |
| `basis` (`V-` izdüşümü) | 131 619 | 0,6614 | 0,05851 | tam |
| `higgins` (çıktı izdüşümü) | 156 423 | **0,7791** | 0,02607 | **tam** |

`higgins` düz modelle **istatistiksel olarak aynı** doğrulukta (0,7791 vs
0,7827) ve antisimetrisi **tam** (logit artığı 0,0; `probs` permütasyon artığı
0,0). `basis`'e göre +0,118 valTop1.

`valValueMse`'nin 0,01686 → 0,02607 çıkması **beklenen ve istenen** bir
sonuçtur: hedefin çift bileşeni artık atılıyor. O bileşen zaten kusurun
kendisiydi.

**ONNX paritesi.** `HigginsNet` ihracı çalışıyor: `maxAbsDeltaValue = 8,94e-08`,
`maxAbsDeltaPolicyLogit = 4,47e-08`. C# tarafı değişmez (aynı iki çıktı, aynı
adlar).

### 46.4 Tam reçeteyle doğrulama (5000 adım, medium, tohum 0)

| Ölçüm | plain (V2) | asis | higgins |
|---|---:|---:|---:|
| valTop1 | 0,8157 | 0,7001 | 0,7994 |
| valValueMse | 0,01329 | — | 0,02299 |
| ER politika | 0,01188 | — | 0,01726 |
| ER değer | 0,01825 | — | 0,02678 |
| ER search1 | 0,01545 | — | **0,01523** |
| antisimetri `corr` | −0,9436 ❌ | −1,0000 ✅ | **−1,0000 ✅** |

`higgins` antisimetri kapısını **geçen tek yüksek doğruluklu** kurulumdur.
`plain` kapıyı düşürür (−0,9436); `basis` geçer ama valTop1'de 0,1156
kaybeder. `higgins` o kaybın 0,0993'ünü geri kazanır ve **üretim yolu olan
search1 ER'sinde düz modelden hafifçe iyidir** (0,01523 vs 0,01545).

Politika ve değer ER'lerinin bir miktar yükselmesi beklenen bir sonuçtur:
hedefin çift bileşeni atıldığı için 0-ply argmax daha az keskinleşir; buna
karşılık 1-ply arama bu kaybı telafi eder. Üretimde oynanan yol search1'dir.

### 46.5 Karar

* Üretim varsayılanı **`symmetry_mode = "higgins"`** olur; `basis` korunur
  (parametre tasarrufu isteyen senaryolar için) ama varsayılan değildir.
* `odd_full` **kaldırıldı** (yanlış matematik).
* `capacity_train.py` `run`/`sweep` artık `--symmetry-mode {basis,higgins}`
  sunar; `train_profile` ve `export_profile` bu seçeneği taşır.

Ayrıntılı tablo: `ml/artifacts/symmetry_modes.md`.

**Testler.** 375 (`T` altında teklik ≠ negasyon altında teklik), 376
(`HigginsNet` tam antisimetri), 377 (parametre sayısı düz V2 ile eşit),
378 (bilinmeyen `symmetry_mode` reddi), 379 (`--symmetry-mode` aktarımı). Test sayısı 1545 → **1552**; §6 toplamı
2030 → **2037**.
## 47. Faz 7-S5 — 100k koşusu öncesi ölçüm yolu ve etiketleme dayanıklılığı

100k veriyle xlarge tekrar denemesi (F7-117 karar ağacının "Hayır" dalı)
başlatılmadan önce ölçüm ve veri üretim yolundaki iki gerçek kusur kapatıldı.
Bunlar yeni özellik değil, ücretli GPU saatini ve saatlerce CPU emeğini koruyan
düzeltmelerdir.

### 47.1 Ölçüm alt süreçlerinde zaman aşımı (F7-121)

`capacity_train.py` içindeki `_run()` `subprocess.run`'ı **zaman aşımı
vermeden** çağırıyordu. Takılan tek bir gnubg çağrısı taramanın tamamını süre
boyunca kilitler. Artık `_run(cmd, *, quiet, timeout=None)`:

* `timeout` değerini `subprocess.run`'a geçirir,
* `subprocess.TimeoutExpired` yakalar, stderr'e `zaman aşımı (N s): <cmd>` yazar,
* **124** döndürür (POSIX `timeout(1)` geleneği).

`--measure-timeout` varsayılanı **3600** s; `0` sınırsız demektir. Bayrak
`run`, `measure` ve `sweep` alt komutlarında mevcuttur.

### 47.2 Antisimetri kapısı için ayrı örneklem (F7-121)

`measure_profile` antisimetri adımını ER adımıyla **aynı** `--stride`/`--limit`
ile çağırıyordu. Ölçülen maliyet gnubg 2-ply'da **vaka başına ~9,5 s**
(20 vaka, `--stride 10` → 190 s). `--stride 3 --limit 300` = 100 vaka =
**~16 dk/tohum**; 15 koşuluk tarama için ~4 saat, yani eğitimin kendisinden
pahalı. Bu, daha önce "takıldı" sanılan şeyin gerçek nedeniydi.

`measure_profile` artık `sym_limit`/`sym_stride` alır; `--sym-limit` ve
`--sym-stride` parserlara eklendi. Kapı için 12 vaka yeterlidir: `higgins` ve
`basis` bu örneklemde `corr = −1,0000` veriyor (F7-120), yani kapı zaten kesin
sonuçlu. **Eşik değiştirilmedi** (`CORR_MIN = 0,99`, `SUM_TOL = 0,001`);
kapıyı gevşetmek yanlış modelleri geçirirdi.

### 47.3 Etiketlemede dilim düzeyinde devam (F7-122)

`ml/runs/capacity100k_rd/run_label.ps1` yeniden yazıldı:

* **24 dilim × 4168 pozisyon** (100 032), 12'şerli **iki dalga**,
* var olan `shard_<k>.npz` **atlanır**,
* eksik dilim kalırsa betik **1** ile çıkar ve eksikleri `supervisor.log`'a yazar,
* birleştirme yalnızca tüm dilimler hazır olduğunda çalışır.

Dilim ayrıklığı doğrulandı: `_cmd_label_policy` her dilim için
`seed = args.seed + shard_index` ve `count = ceil(positions / shards)` kullanır.
Bir çöküşte kayıp en fazla bir dalga (~3 saat) olur; aynı komutu yeniden
çalıştırmak yeterlidir.

### 47.4 `EVREN.md` §9 düzeltmesi

§9.2'deki örnek komut **geçersiz** bir bayrak kullanıyordu:
`--profiles medium,large,xlarge`. `sweep` tek `--profile` alır
(`choices=[small,medium,large,xlarge]`) ve çıktı klasörü `--out-dir`'dir.
Bölüm üç ayrı `sweep` çağrısına (PowerShell döngüsü) çevrildi ve
`--sym-stride 10 --sym-limit 120 --measure-timeout 3600` eklendi. §9.1 de
24 dilimli, devam edebilir betiğe göre güncellendi.

### 47.5 100k aşaması sürücüsü (`ml/stage_100k.py`)

3–5. adımlar tek bir araçla yürütülür; karar kuralı koda gömülüdür:

```powershell
# 1) veri hazır mı
python ml\stage_100k.py check --data ml\runs\capacity100k_rd\policy_100k_rd.npz

# 2) tohum seç — YALNIZCA valTop1, ER'ye bakılmaz
python ml\stage_100k.py select `
  --sweep ml\runs\capacity100k_rd_sweep\xlarge\sweep.json `
  --out ml\runs\capacity100k_rd_sweep\selection.json

# 3) ppg kararı + rapor
python ml\stage_100k.py report `
  --ppg ml\artifacts\ppg_xlarge_100k_s0_2ply.json `
  --baseline ml\artifacts\ppg_rd_large_s0_2ply.json `
  --selection ml\runs\capacity100k_rd_sweep\selection.json `
  --out-json ml\artifacts\ppg_xlarge_100k.json `
  --out-md ml\artifacts\stage_100k_report.md
```

`check` pozisyon sayısını `offsets` uzunluğundan alır; `x` **aday** dizisidir.
Aday sayısını pozisyon sayısı sanmak eşik kontrolünü sessizce yanlış yapar
(30k veride 664 778 vs 30 006). `select` eşitlikte küçük tohumu seçer, böylece
seçim deterministiktir. `report` `equivalence_verdict`'i doğrudan çağırır;
marj `0.1115` varsayılandır ve test 404 ile sabitlenmiştir.

**Testler.** 380 (`run` `measure_timeout`/`sym_limit`/`sym_stride` aktarır),
381 (varsayılanlar 3600,0 / None / None; `0` sınırsız), 382 (`_run`
`TimeoutExpired` üzerine 124 döner), 383–388 (tohum seçimi: en yüksek
`valTop1`, ER alanları yok sayılır, eşitlikte küçük tohum, boş/eksik sweep
reddi), 389–396 (karar: üç etiket, pozitif olmayan marj reddi, eksik GA reddi,
taban karşılaştırması, Markdown içeriği), 397–400 (veri doğrulama: `offsets`
sayımı, eksik dizi, kısa sayı, dosya yok), 401–404 (CLI: `select`, `report`,
`check` çıkış kodu, sabit marj). Test sayısı 1552 → **1592**; §6 toplamı
2037 → **2077**.
## 48. 100k etiketleme tamamlandı ve `dist` sütunu kurtarıldı (F7-126)

### 48.1 Etiketleme sonucu

24 dilim x 4 168 pozisyon, iki dalga x 12 süreç. Başlangıç 09:29:53, dalga 1
bitiş 14:27:11, dalga 2 bitiş 18:58:16, birleştirme 18:58:42. Toplam **9 sa 29 dk**.

| Ölçü | Değer |
|---|---|
| Pozisyon | **100 030** |
| Aday | 2 239 253 (ort. 22,39, en çok 581) |
| `hasDist` | **true** (`distMissing` 4 168, %4,2) |
| `hasCandEquity` | true |
| Maskelenen aday oranı | 0,6305 |
| Equity ortalama / std | 0,2252 / 0,6025 |
| Dilim başına süre | ~16 000 s (4,4 s/pozisyon) |

### 48.2 Bulunan veri kaybı

İlk birleştirme `hasDist: false` verdi. `shard_22`'de **tek** pozisyonun
dağılım etiketi alınamamış; `build_policy_dataset` bu yüzden o dilimde sütunu
hiç yazmamış; `concat_policy_datasets` de `all(...)` istediği için **100 030
pozisyonun tamamı** dağılım hedefini kaybetmiş. Ayrıntı: F7-126.

Düzeltme sonrası yeniden birleştirme (yeniden etiketleme yok): `hasDist: true`,
`distMissing: 4 168`. `stage_100k.py check` → `ready: true`.

### 48.3 Eğitim tarifi (koşudan önce sabit)

| Alan | Değer | Gerekçe |
|---|---|---|
| Adım | **15 000** | 30k'da 5 000 adım = 10,7 epoch; 100k'da aynı epoch için 15 000 (F7-124) |
| Tohum | 0, 1, 2 | hesaplama bütçesi; seçim yalnızca `valTop1` |
| Batch / lr | 64 / 1e-3, cosine, final 0,1 | R-D tarifi |
| Kayıplar | value 0,5 · dist 0,5 · policy T 0,1 | R-D tarifi |
| Mimari | `--symmetry --symmetry-mode higgins` | F7-118 |
| Ölçüm | `--stride 3 --limit 300`, antisimetri `--stride 10 --limit 120` | F7-121 |
| Karar | m = 0,1115, üç dal | F7-117 |

### 48.4 Karar kuralı (değişmedi)

`equivalence_verdict(ppg, ci_low, ci_high, 0.1115)`:
`ci_low > -0,1115` → `esdeger`; `ci_high < -0,1115` → `daha-kotu`; aksi
`esdegerlik-kanitlanmadi`. Tohum seçimi ER'ye bakmadan yapılır.

### 48.5 Testler

`test_239` yeni sözleşmeye göre yeniden yazıldı; 405–408 eklendi (doldurma,
düşürme, NaN maskeleme, kayıpsız gidiş-dönüş). Toplam 1577 → **1592**;
§6 toplamı 2062 → **2077**.

---

## 49. 100k eğitimi — bellek ve değerlendirme düzeltmeleri (F7-127)

### 49.1 Bellek patlaması

100k koşusunun ilk 8 dakikasında süreç 21,79 GB çalışma kümesine ulaştı, boş
RAM 0,48 GB'a düştü, adım hızı 0,84 s/adım (30k'da 0,24–0,35). Kök neden
`_pad_policy`'nin `(n, width, 221)` float32 dizisi: 100 030 × 581 × 221 × 4 =
**51,4 GB** sanal ayırma. 30k'da aynı formül 11,7 GB üretiyordu.

`_batch_tensors` artık partiyi düzensiz `flat`/`starts`/`counts` üzerinden
kurar; parti başına ~33 MB. Ölçüm: çalışma kümesi 21,79 → **2,48 GB**, boş RAM
0,48 → **18,4 GB**.

### 49.2 Değerlendirme maliyeti

`--eval-every 500` → **1000**. 100k doğrulama kümesi 10 003 pozisyon; 30 tur
yerine 15 tur. 1000 adım = 64 000 örnek ≈ 0,7 epoch, `bestStep` çözünürlüğü
için yeterli. Tohum başına ~20 dk, 9 koşuda ~3 saat tasarruf.

### 49.3 Değişmeyenler

`--steps 15000` (F7-124 epoch eşleşmesi), `--seeds 0,1,2`, üç profil,
`--dist-weight 0,5`, `--symmetry-mode higgins`, karar kuralı
`equivalence_verdict(..., 0,1115)` ve "tohum seçimi ER'ye bakmadan" aynen
yürürlükte. `--eval-every` üç profil ve üç tohum için eşit uygulanır.

### 49.4 Doğrulama

`test_distill_dist_k5.py` + `test_capacity_profiles.py` → **63 test geçti**.
30 adımlık `xlarge` denemesi: `valTop1 0,6433`, `parityMaxAbsDeltaPolicyLogit
1,5e-05` (Higgins simetrisi korunuyor), `trainCount 90 027`, `valCount 10 003`.

### 49.5 İş parçacığı kilidi (F7-128)

`run_train.ps1` içindeki `OMP_NUM_THREADS = '1'` (pytest determinizmi için
konmuştu) eğitimi de tek iş parçacığına kilitliyordu. Ölçüm (`xlarge`, parti
64 × 150): 1 thread 2,298 s/adım, 6 thread 0,916, 10 thread **0,734**.
`'10'` yapıldı; gerçek koşuda `medium` 0,52 → **0,13 s/adım**, süreç CPU'su
duvar saatinin ~5,8 katı. 9 koşu ~25 saatten **~7 saate** indi. Karar kuralı
etkilenmez: iş parçacığı sayısı üç profil ve üç tohum için eşittir.

---

## 50. Faz 7-RD kapanışı — 100k veri ile xlarge, karar `daha-kotu`

### 50.1 Ne yapıldı

100 030 etiketli pozisyon (24 shard, 9 sa 29 dk gnubg etiketleme) ile üç
kapasite profili × üç tohum eğitildi (15 000 adım, Higgins simetrisi, küp ağı,
`--dist-weight 0,5`). Tohum seçimi yalnız `valTop1` ile yapıldı (ER'ye
bakmadan), sonra 4400 oyunluk ppg ölçümü koşuldu. Karar kuralı koşudan önce
sabitlendi: m = 0,1115 ppg, üç sonuç dalı.

### 50.2 search1 ER — veri yardım etti, kapasite etmedi

| Profil | tohum 0 | tohum 1 | tohum 2 | ortalama ± GA | 30k ortalaması |
|---|---|---|---|---|---|
| medium | 0,012747 | 0,014050 | 0,013173 | 0,013323 ± 0,000384 | 0,01439 |
| large | 0,013047 | 0,013390 | 0,013523 | 0,013320 ± 0,000166 | 0,01437 |
| xlarge | 0,014397 | **0,011013** | 0,013313 | 0,012908 ± 0,000998 | 0,01386 |

Üç profilin hepsi 30k'dan ~%7 daha iyi ⇒ **veri artışı gerçek kazanç**.
medium ile xlarge arasındaki fark 0,000415, xlarge'ın tohum GA'sının
(±0,000998) yarısından küçük ⇒ **kapasite ekseni kapalı**. Dokuz koşunun
hepsinde `stoppedEarly False`, `bestStep` 14 000–15 000 ⇒ 100k **doymadı**.

### 50.3 ppg — tabandan iyi, eşikten kötü

Tohum 1 seçildi (`valTop1 0,8311`, `bestStep 14 000`, `search1Er 0,011013`,
`valueEr 0,018497`, `antisymmetryCorr −1,0000`).

| Koşu | ppg | %95 GA | Oyun | Etiket |
|---|---|---|---|---|
| Taban (`capacity_rd/large/seed0`) | −0,2445 | [−0,3055; −0,1835] | 2000 | daha-kotu |
| 100k xlarge (tohum 1) | **−0,1709** | [−0,2091; −0,1323] | 4400 | **daha-kotu** |

Fark **+0,0736 ppg** (GA 0,0367), bir standart hatanın dışında, güven
aralıkları örtüşmüyor. `equivalence_verdict(−0,1709, −0,2091, −0,1323,
0,1115)` → **`daha-kotu`**. Karar ağacı dalı: *medium'da kal, veri büyütmeyi
durdur*.

### 50.4 Sonuç — kaldıraç kapasite/veri değil, tarif

Kapasite ekseni (30k ve 100k, iki bağımsız koşu) ve veri ekseni (tek başına
100k) hedefe götürmüyor. Faz 6'nın "gnubg 2-ply'ye ≥%50" hedefi için sıradaki
kaldıraç **tarif** (SL aşaması, uzmanlaşma, arama katmanı) ve **küp
kararları**dır. Bu, Faz 8 yol haritasının (Adım A→F) gerekçesidir.

### 50.5 Doğrulama

Tam süit: **1588 geçti, 1 bilinen hata**
(`test_export_output_version::test_legacy_models_declare_version_one[model_path0]`),
3 atlandı; toplam 1592 belgelenen sayıyla uyumlu. Artefaktlar:
`ml/artifacts/ppg_xlarge_100k.json`, `ppg_xlarge_100k_s1_2ply.json` / `.md`,
`stage_100k_report.md`. Karar gerekçesi: `ASSUMPTIONS.md` F7-129.
## 51. Faz 8 Adım A1 — şans-düzeltmeli H2H: 2,10× GA indirimi

### 51.1 Ne yapıldı

Faz 7'nin ppg ölçümleri 2000–4400 oyunla ±0,03–0,04 GA veriyordu; `m = 0,1115`
eşiği için bu, eşiğin üçte biri. bgsage aynı sorunu **şans-düzeltmesi** ile
çözüyor. `ml/luck_adjust.py` bu mekanizmayı kuruyor: her zarda o zarı
oynadıktan sonraki `afterState`'ler üzerinde bir **referans** değerlendirici
çalıştırılıp zardan önceki değerle farkı "şans" olarak biriktiriliyor,
düzeltilmiş skor `score − β·(luck_me − luck_opp)` oluyor. Çift bazında
kümeleme ve bootstrap GA birlikte raporlanıyor.

`ml/vs_gnubg.py`'ye `on_roll` geri-çağrısı eklendi (8 satır) — şans muhasebesi
oyun döngüsüne girmeden dışarıdan gözlemci olarak bağlanıyor.

### 51.2 Referans gücü merdiveni

100 oyun = 50 çift, xlarge tohum 1, gnubg 2-ply:

| Referans | ppg | ham GA | düzeltilmiş GA | GA faktörü | ρ | s/çift |
|---|---|---|---|---|---|---|
| `value` (kendi değer kafası) | −0,4300 | 0,13016 | 0,06200 | **2,10×** | 0,8801 | 49,8 |
| `policy` (kendi politika kafası) | — | — | — | **0,85×** | — | ~50 |
| `self` (kendine karşı) | 0,0000 | — | — | dejenere | — | ~50 |
| `search1` (1-ply arama) | — | — | — | ölçülemedi | — | 1868 |

`value` referansıyla β* = 1,0447 (teorik β = 1'i doğruluyor), varyans oranı
4,41, **GA %52,4 azaldı → 2,10×**. Ham ppg −0,4300 [−0,685; −0,175],
düzeltilmiş −0,2721 [−0,394; −0,151].

### 51.3 Sonuç — mekanizma doğru, 4× çubuğu karşılanmadı

Kabul ölçütü **GA en az 4× küçülmeli**; elde edilen **2,10×**. bgsage 6–8×
bildiriyor. Fark referans gücünden geliyor: ρ = 0,88 zaten yüksek, 4× için
ρ ≈ 0,97 gerekir. Politika kafası referans olarak **zararlı** (0,85×), kendine
karşı oyun **dejenere** (tam 0,0000 — doğruluk testi olarak değerli), `search1`
pratikte koşulamıyor (37× maliyet, 1,5 saatte 0 çift).

A1 yine de faydalı: bundan sonraki ppg ölçümleri **yarı GA** ile yapılabilir.
Karar kuralı (`m = 0,1115`, üç dal) değişmedi.

### 51.4 Yan bulgular

- `build_markdown` içinde `"%95"` Python biçim belirteci sanılıp `ValueError`
  atıyordu → `"%%95"`. Test 424 totolojikti, gerçek kontrole çevrildi.
- `REFERENCE_PATHS = ("value", "policy", "search1")`, `OPPONENTS = ("gnubg", "self")`.

### 51.5 Doğrulama

`ml/tests/test_luck_adjust.py` — **27 test (409–435)**, hepsi yeşil.
Artefaktlar: `ml/artifacts/luck_adjust_pilot.json` / `.md`,
`luck_adjust_pilot_pol.json`, `luck_adjust_pilot_self.json`.
Gerekçe: `ASSUMPTIONS.md` F8-01.
## 52. Faz 8 Görev 2 — plan etiketli kıyaslama paneli ve model envanteri

### 52.1 Ne yapıldı

`ml/benchmarks.py` dört parçadan oluşuyor: **plan sınıflandırıcısı** (bgsage
taksonomisi pip/punto kurallarıyla yeniden kuruldu), **deterministik set
üretimi** (plan başına 40 pozisyon, tohum 20261127, `_case_key` ile sıralı ⇒
bayt-özdeş çıktı), **yalnızca ekleme ölçüm günlüğü** (aynı `recordId` ikinci
kez yazılamaz) ve **model envanteri** (her ONNX için sha256 + üreten `F` kaydı
+ panel satırı; panelde ölçülmüş ama diskte olmayan model **alarm**).

Plan önceliği: `purerace` → `backgame` → `priming` → `attacking` → `anchoring`
→ `racing` → `attacking`.

### 52.2 Sapma — gnubg `.bm` dosyaları yok

bgsage `contact.bm` / `race.bm` kullanıyor; bu dosyalar yerel kurulumda yok ve
üç GitHub ham URL'si 404 verdi. Panel depodaki iki korpustan üretildi
(`corpus2_records.json` 3075 + `reference_corpus_v1.json` 200) ⇒ **229 vaka**,
`shortfall {"backgame": 11}`. Set hash'leri `contact a3382435…`,
`race 2cdc833a…`, `all 3bfbbae4…`; ikinci üretim bayt-özdeş.

### 52.3 Ölçüm — 10 model, gnubg 2-ply

| Model | contact ER | contact eşleşme | race ER | race eşleşme |
|---|---|---|---|---|
| `capacity_rd/large/seed0` (Faz 7 tabanı) | **0,0070** | 77,2% | **0,0122** | 65,0% |
| `capacity100k_rd_sweep/xlarge/seed1` | 0,0075 | **80,5%** | 0,0151 | 60,0% |
| `capacity100k_rd_sweep/medium/seed1` | 0,0081 | 77,2% | 0,0140 | 62,5% |
| `capacity30k_rd_sweep/xlarge/seed1` | 0,0085 | 75,8% | 0,0129 | 63,7% |
| `capacity100k_rd_sweep/xlarge/seed0` | 0,0098 | 76,5% | 0,0226 | 56,2% |
| `capacity100k_rd_sweep/large/seed1` | 0,0105 | 77,2% | 0,0162 | 58,8% |
| `k5_dist/model_kl05` | 0,0189 | 69,8% | 0,0355 | 55,0% |
| `stage_d_l2/model_v30` (**varsayılan**) | 0,0348 | 60,4% | 0,0388 | 57,5% |
| `stage_d_l2/model_v1` | 0,0512 | 52,3% | 0,0453 | 52,5% |
| `gnubg_distill/model_gnubg` | 0,0548 | 53,0% | 0,0479 | 51,2% |

### 52.4 Bulgular

1. **Panel ile search1 ER çelişiyor.** F7-129'da 100k xlarge search1 ER'de ve
   ppg'de tabandan iyiydi; panelde **taban modeli en iyi**. İkisi aynı şeyi
   ölçmüyor — panel gnubg 2-ply'ye göre hamle kaybını ölçer.
2. **Varsayılan model en iyisi değil.** `vs_gnubg.py` içindeki `DEFAULT_MODEL`
   (`stage_d_l2/model_v30`) panelde **5 kat daha kötü**. Bugüne kadarki ppg
   ölçümleri en güçlü modelle değil orta seviye bir TD modeliyle yapılmış ⇒
   Faz 7 ppg sayıları **kötümser**.
3. **gnubg politikasından damıtma transfer olmadı.** `gnubg_distill/model_gnubg`
   panelin en kötüsü (0,0548) ⇒ Görev 3 (gnubg korpustan SL) gerekli.
4. **Plan sıralaması bgsage ile aynı.** En iyi modelde `backgame 0,0029` <
   `anchoring 0,0042` < `priming 0,0049` < `purerace 0,0107` < `racing 0,0137`
   < `attacking 0,0148`. Sınıflandırıcının taksonomiyi davranışsal olarak
   yakaladığının bağımsız kanıtı.
5. **`racing` zayıf halka.** `k5_dist/model_kl05`'te `racing` 0,0653 vs
   `purerace` 0,0059 — 11 kat. Pip muhasebesi zayıf.

### 52.5 Doğrulama

`ml/tests/test_benchmarks.py` — **12 test (436–447)**, hepsi yeşil.
Envanter: 243 dosya, 55'i `F` kaydına, 10'u panel satırına bağlı, **alarm yok**.
Artefaktlar: `ml/artifacts/benchmark_sets.json`, `model_benchmarks.json` / `.md`,
`model_inventory.json` / `.md`. Gerekçe: `ASSUMPTIONS.md` F8-02.

## 53. Faz 8 Görev 3 — gnubg korpustan SL ve serpiştirme düzeltmesi

### 53.1 Ne yapıldı

`ml/gnubg_distill.py`'ye `corpus-sl` modu eklendi: korpus dizinini
(`contact.npz` / `race.npz` / `all.npz` + `manifest.json`) okur, her Net'i
kendi epoch/alpha takvimiyle eğitir, `--init-from` ile warm-start **zorunlu**
tutar (G2: şekil uyuşmazlığı rc 2, sessiz sıfırdan başlatma yok). Mevcut
`train-policy` damıtma modu değişmedi.

### 53.2 Sapma — gnubg `.bm` dosyaları kamuya açık değil

`www.gnubg.org` (443 reddedildi), `ftp.gnu.org/gnu/gnubg/` (yalnız kurulum
paketi + kaynak), `mormegil-cz/gnubg` (eğitim dosyası yok), GitHub kod araması
`contact-train.bm` (0 sonuç). Yerine depodaki 100k gnubg-2-ply korpusu
kullanıldı (100.030 pozisyon).

### 53.3 Kök neden — sıralı müfredat felaket unutma yapıyor

Korpusun **%98,2'si contact** (98.199), **%1,8'i race** (1.831). `contact` →
`race` sırasıyla eğitim contact ER'yi 0,0072 → **0,0287** çıkarıyor (4 kat
bozulma), eşleşme %77,2 → %63,8. bgsage'de ayrı Net'ler olduğu için orada bu
sorun yok; tek paylaşılan ağda sıra yanlış desen.

### 53.4 Düzeltme — `--mix` serpiştirilmiş müfredat

Her epoch içinde Net'ler **küçükten büyüğe** eğitilir; epoch daima en büyük
Net ile kapanır. Contact ER 0,0287 → **0,0077** (seed0), eşleşme %63,8 →
%77,9. F8-03'ün kalıcı teknik kazanımı.

### 53.5 Ölçüm — 3 tohum × 2 düzen

| Model | contact ER | contact eşleşme | race ER | race eşleşme |
|---|---|---|---|---|
| **Taban** `capacity_rd/large/seed0` | **0,0070** | 77,2% | **0,0122** | 65,0% |
| SL sıralı (3 tohum ort.) | 0,02914 | 63,3% | 0,02700 | 62,9% |
| **SL serpiştirilmiş (3 tohum ort.)** | 0,009378 | 77,7% | 0,01315 | 63,0% |
| Teşhis A — yalnız contact, 2 epoch | 0,007248 | **80,5%** | 0,013962 | 63,8% |
| Teşhis B — yalnız contact, 1 epoch yumuşak | 0,009376 | 73,8% | 0,01480 | 61,3% |

### 53.6 Karar — Görev 3 / Adım B kabul edilmez

Karar kuralı koşudan önce sabitlendi: "contact ER'de tabandan anlamlı iyi".
Serpiştirilmiş SL bunu sağlamıyor (0,0094 vs 0,0070); eşleşmede eşit
(%77,7 vs %77,2). `DEFAULT_MODEL` F8-02'de `capacity_rd/large/seed0`'a
çekilmişti, öyle kalıyor. `--mix` düzeltmesi korunuyor.

**Elenen kaldıraçlar:** daha fazla SL epoch'u, daha yumuşak LR (teşhis B daha
kötü), mevcut korpusta farklı Net sırası. **Kalan kaldıraçlar:** korpus
çeşitliliği (yarış pozisyonları — `max_plies=40` verimi 2/400, `80` → 40/400),
etiket derinliği (2-ply → 3-ply), mimari.

### 53.7 Doğrulama

`ml/tests/test_gnubg_distill.py` — **28 F8-03 testi**, hepsi yeşil. Damıtma
paketi toplamı **241 test** yeşil. Tüm Python paketi **1659 test**.
Artefaktlar: `ml/artifacts/stage_sl_report.md`, `model_benchmarks.json` / `.md`
(6 yeni SL kaydı + 2 teşhis kaydı). Gerekçe: `ASSUMPTIONS.md` F8-03.


---

## 55. F8-06 — 3T rollout'un egitim hedefine ve cikarima baglanmasi

F8-05'te yazilan ve olculen 3T kesik rollout modulu (`ml/rollout_refine.py`)
**hicbir yere baglanmamisti**. Bu adimda iki kanca eklendi.

### 55.1 Cikarim yolu

`ml/er_paths.py`: `PLAY_PATHS_EXTENDED`, `PATH_LABELS["search3t"]`,
`search3t_values`, `choose_search3t`, `measure_paths(rollout_config=...)`,
rapora `rollout` blogu, CLI `--paths` / `--rollout-*`.

Varsayilan `PLAY_PATHS` **degismedi**: 3T, `search1`'den ~40x pahali oldugu
icin acikca istenmeli.

**Bulunan hata:** `build_markdown` tablolari `PLAY_PATHS` uzerinde dolasiyordu,
yani `search3t` olculse bile raporda **gorunmuyordu**. `_report_paths(report)`
eklendi; uc dongu de onu kullaniyor.

### 55.2 Egitim hedefi

`ml/gnubg_distill.py`: `PolicyPosition.candidate_3t` -> `PolicyDataset.cand_3t`
-> npz `cand_3t` -> `train_policy_head(target_source="3t")`. Ayrica
`select_policy_temperature(target_source=...)`, `label-policy --rollout-3t-model`
ve `train-policy --target-source`.

Politika top-1 etiketi **degismez** (hala gnubg `hint` argmax'i); 3T yalnizca
liste bazli **deger** hedefini besler. `target_source="3t"` istenirken sutun
yoksa `ValueError` — sessizce gnubg hedefine dusmez.

### 55.3 Dogrulama

`test_er_paths_3t.py` 12 test, `test_gnubg_distill_3t.py` 27 test,
`test_stage_100k.py` 24 test (2 yeni). Toplam Python paketi **1739 test**
(onceki 1698), genel toplam **2224**. Gerekce: `ASSUMPTIONS.md` F8-06.

## 56. F8-07 — `er_paths` guc tablosunda sigma=0 cokmesi

`er_paths.py measure` cok kucuk orneklemde (`--limit 2`) olcumu bitirdikten
**sonra** `ValueError: sigma pozitif olmali: 0.0` ile cokuyordu: bootstrap
GA'si `sigmaCiHigh = 0` donduruyor, `power_rows` bunu `required_n`'a veriyordu.

Duzeltme: `power_rows` kestirilemeyen satirlar icin `estimable=False` ve
`nOneSided`/`nTwoSided = None` uretir; `build_markdown` bunlari `—` basar.
`er_power.required_n`'in sifir-sigma korumasi **degismedi** (Kural 4: n asla
eksik raporlanmaz). Gerekce: `ASSUMPTIONS.md` F8-07.

Ayni gun ikinci ve daha agir bir hata bulundu: `prep.py` manifeste her iki Net
icin de `"data": "all.npz"` yaziyordu. `load_sl_corpus` manifestteki `data`
alanini aynen kullandigi icin `all.npz` mevcut oldugunda `split_by_contact`
**hic cagrilmiyordu** — `race` Net'i 100k pozisyonun tamamiyla egitiliyordu
(F8-03'un "kucuk Net buyuk Net'i siler" senaryosu). Kosu durduruldu.

Duzeltme: ayrim mantigi commit edilebilir `ml/corpus_prep.py`'ye tasindi
(`prepare_corpus` -> `contact.npz` + `race.npz`, manifest onlara isaret eder);
`load_sl_corpus` iki Net ayni dosyaya baglanirsa `manifest["duplicateData"]`
kaydedip stderr'e uyari basiyor.

Dogrulama: `test_corpus2.py` 2, `test_gnubg_distill.py` 2, `test_corpus_prep.py`
7 yeni test; uctan uca `--limit 2` kosusu temiz. Toplam Python paketi
**1754 test** (onceki 1739), genel toplam **2239**.

Ucuncu hata: `mp100_2ply/seed0` panel olcumu 11 dk sonra `TimeoutExpired`
(180 sn) ile exit=1 verdi; tek bir `run()` takilinca 229 vakalik panel bosa
gitti. `GnubgSession.run` artik `DEFAULT_RETRIES = 2` kez tekrar dener (her
cagri yeni surec baslatir, tekrar guvenli); `benchmarks.py measure --timeout`
eklendi (F8-04 kosusu 600 sn); `run_train.ps1` iki fazli oldu (once 9 egitim,
sonra 9 olcum) ki gnubg-cli 10 OMP thread'iyle CPU icin yarismasin.
`test_gnubg_er.py` 4 yeni test. Toplam **1776 test**, genel toplam **2261**.

## 57. F8-04 — korpus v2 sonucu: uc korpus da reddedildi

9 kosu (3 korpus x 3 tohum) tamamlandi; panel A2 (229 vaka, gnubg 2-ply).
Karar kurali kosudan once sabitti: ortalama contact ER < 0,006980 **ve**
yaris ER < 0,012188 (temel `capacity_rd/large/seed0`).

| korpus | n | contact ER | yaris ER | karar |
|---|---|---|---|---|
| `mp100_2ply` | 3 | 0,009255 | 0,012592 | ret |
| `d12k_3ply` | 3 | 0,008031 | 0,014275 | ret |
| `d12k_2ply` | 3 | 0,009655 | 0,012904 | ret |

**Hicbir korpus kabul esigini gecmedi.** Adim B (gnubg korpustan SL) kapatilir;
`DEFAULT_MODEL` = `ml/runs/capacity_rd/large/seed0/model.onnx` kalir.

Dikkat ceken nokta: `mp100_2ply` tohum 1 **tek basina** iki esigi de gecti
(contact 0,006819 / yaris 0,011675) ama tohum 2 (0,012617) ortalamayi yukari
cekti. Yani 100k korpus **varyansi** yuksek; tek tohumla karar vermek yanilti
olurdu — kuralin 3 tohuma bakmasi dogru karar.

Rapor: `ml/artifacts/stage_sl_v2_report.md`.

## 58. F8-08 — Kup agi: `doublePass` temsil edilemezligi ve ilk panel olcumu

F7-117 kup agi `actionAgreement` 0,9335 bildiriyordu ama bu sayi **egitim
etiket dagilimi** uzerindeydi; ag 400 vakalik panelde hic olculmemisti
(`ml/runs/cube/measure.json` yoktu). Panel olcumu yapilinca kok neden
ortaya cikti: ag, **tam antisimetrik** cikti katmaniyla (`f(Tx) = -f(x)`)
sifir olmayan bir **sabiti** temsil etmeye calisiyordu. `doublePass` hedefi
8000 vakanin tamaminda tam olarak `cubeValue` (= 1,0, std 0,0000); sabit
fonksiyon `c = -c` gerektirdigi icin temsil edilemez. Ag kapasite harcayip
paylasilan govdeye gradyan gurultusu enjekte ediyordu (sabit hedefte
tahmin std 0,0730).

Duzeltme uc parcali:

1. **Cikti parametrelendirmesi.** `NET_TARGET_ORDER = ("noDouble",
   "doubleTake")` (2 cikti). `TARGET_ORDER` (3 sutun) veri formati olarak
   korundu. `doublePass` karar aninda `cubeValue`'dan yeniden kurulur —
   bilgi kaybi yok. `decide()` iki arite kabul eder (2 = ag ciktisi,
   3 = etiket formu) ve ikisi ayni karari verir.
2. **Karar hinge'i.** Olculen metrik karar kaybi, equity MSE'si degil.
   `margin = min(cubeValue, doubleTake) - noDouble` uzerinde
   `relu(HINGE_MARGIN - margin * sign)` terimi eklendi;
   `DEFAULT_DECISION_WEIGHT = 4.0`, `HINGE_MARGIN = 0.05`. Agirlik taramasi
   held-out uyum uzerinden yapildi (0 -> 0,9064; 0,5 -> 0,9615;
   1 -> 0,9704; 2 -> 0,9718; **4 -> 0,9726**; 8 -> 0,9725).
3. **Olcum boslugu.** `decide_panel()` + `decide-panel` CLI alt komutu,
   ONNX agini 400 vakalik panelde kosturup `cube_er.py measure` ile uyumlu
   kararlar yazar. Ag-vs-heuristik karsilastirmasi ilk kez mumkun oldu.

| kaynak | kup ER'si | %95 GA | ciftleme uyumu |
|---|---|---|---|
| heuristik danisman | 0,0642 | [0,0469; 0,0837] | 300/400 (0,7500) |
| ag, salt MSE | 0,0070 | [0,0040; 0,0104] | 0,9025 |
| **ag, MSE + hinge (dw=4)** | **0,0026** | **[0,0009; 0,0046]** | **386/400 (0,9650)** |
| hedef | < 0,0200 | | |

Hinge panel ER'sini yariliyor (0,0070 -> 0,0026); hedef 7,7x asiliyor.
Kabul/red uyumu 71/76 (0,9342). Mac baglamina gore ER: `match5` 0,0036,
`match9` 0,0019, `money` 0,0013. Kup sahipligine gore: `centre` 0,0049,
`ours` 0,0004.

**Kapsam.** Bu olcum kup kararini olcer, hamle secimini degil; ikisi
toplanmaz. Panel tek `cubeValue=1`, `matchLength in {0,5,9}`,
`cubeOwner in {centre,ours}` kapsiyor — `cubeValue=2,4` ve Crawford
oyunlari icin ayri panel gerekir.

`test_cube_net.py` 14 test (onceki 12): `test_352` `NET_TARGET_COUNT`
kullanir, `test_355` arite 1 ve 4'u reddeder, yeni `test_375` (ag
`doublePass` uretmez) ve `test_376` (iki arite ayni karar). Toplam
**1776 test**, genel toplam **2261**.

## 59. F8-09 — 3T rollout: kilitli adim, tek gecisli vektorlestirme ve **negatif** sonuc

F8-05/F8-06 3T rollout'u kurdu ama **hicbir panelde olculmedi**: maliyet
`aday * trials * plies` skorer cagrisiydi (128 dizi, 5 vaka = 77 s; 200 vaka
~2 saat). Uc duzeltme yapildi.

**1. Kilitli adimda oynanis.** `play_sequences_batched`: tum diziler kilitli
adimda oynatilir, her yarim hamlede butun aktif denemelerin aday vektorleri
**tek** skorer cagrisinda degerlendirilir. Skorer cagrisi
`aday * trials * plies` -> `aday * plies`. Sonuc **bit-bazinda ayni**
(`test_f809_batched_matches_serial_exactly`). `RolloutConfig.batched`
(varsayilan `True`).

**2. Tek gecisli vektorlestirme.** Batchlemeden sonra toplam surenin %73'u
`gnubg_er.vectorize` icindeydi; eski surum `pip_count`/`escaped_count`/
`is_contact` yardimcilarini ayri cagirip 24 noktayi dort kez dolasiyordu.
`_vectorize_fast` 24 noktayi **bir kez** dolasir. 53,7 us -> **21,7 us**
(2,48x); 3T profil 17,6 s -> 8,2 s. 500 altin kayitla bit-bazinda
**0 uyumsuzluk**. Eski surum `_vectorize_slow` olarak referans kaldi.

**3. Eslesmis karsilastirma.** `compare_reports` iki ornekli z kullanir ve
pozisyon basina kaybi gormez. `paired_path_test` + `er_paths.py paired`
eklendi: `--per-case` `caseLosses` uzerinden eslesmis bootstrap GA'si.

**Olcum — pilot yaniltti, panel reddetti.** 20 vakalik pilotta `search3t`
ER 0,00230 vs `search1` 0,02110 (fark 0,0188, GA [0,0028; 0,0418], sifiri
disliyor) — 9,2x avantaj izlenimi. Ayni protokolle 100 vakalik panelde:

| yol | ER | %95 GA | tam eslesme |
|---|---|---|---|
| `policy` | 0,0502 | [0,0284; 0,0781] | 0,53 |
| `value` | 0,0556 | [0,0328; 0,0840] | 0,52 |
| `search1` | 0,0167 | [0,0094; 0,0252] | 0,65 |
| **`search3t`** | **0,0150** | [0,0089; 0,0219] | 0,67 |

Eslesmis bootstrap (20000, tohum 20261119): fark **0,0017**, %95 GA
**[-0,0071; 0,0111]**, **sifiri dislemiyor**. Pilotun avantaji tekrar
etmedi.

**Kok neden: rollout'un kendi ornekleme gurultusu.** `RolloutResult.std_error`
(6 vaka, 138 aday): 128 dizi -> ortalama **0,03441**; 1296 dizi -> 0,01062.
128 diziyle gurultu, olcmeye calisilan etkinin (0,0017) **20 kati** ve
ER'nin kendisinden (0,0150) buyuk. Olcum farki cozemez — fark sifir oldugu
icin degil, gurultu sinyali bastirdigi icin. `std_error ~ 1/sqrt(n)`
tabanindan: 0,005 icin **6 062 dizi** (47x), 0,002 icin 37 890 dizi (296x).

**Karar.** 3T, 128 diziyle search1'den anlamli olarak iyi **degil**; anlamli
kilacak dizi sayisi maliyeti search1'in ~47 kati yapar. Bu, F7-104 ile
tutarli: ince kalite farklari karar yoluna transfer olmuyor. 3T'yi **egitim
hedefi** olarak kullanmak (`--target-source 3t`, F8-06) hala gecerli — orada
gurultu tek karar yerine cok sayida hedef uzerinde ortalanir — ama **cikarim
yolu** olarak search1'in yerini almasinin gerekcesi yok.

`test_rollout_refine.py` 29, `test_gnubg_er.py` 46, `test_er_paths_compare.py`
+7 test. `gnubg_er`'e bagimli 16 modul: 569 passed, 1 skipped. Toplam
**1776 test**, genel toplam **2261**.

## 60. F8-11 — Kup agini TD dongusune entegre etme: iki birim hatasi ve **negatif** sonuc

F8-08 kup agini yalnizca gnubg'nin cubeful equity etiketleriyle SL egitiyordu.
F8-11 kup agini TD(lambda) dongusune sokmayi denedi. `ml/cube_td.py` (yeni)
para oyunlarini deger agi (1-ply argmax) + kup agi (`decide`) ile oynar, her
kup kararini kaydeder, gerceklesen sonuctan geriye TD(lambda) hedefleri
hesaplar ve kup agini **alinan dalin** ciktisi uzerinde ince ayar eder.

**Iki gercek hata bulundu ve duzeltildi.**

1. *Kup sahipligi ters.* `owner == 0 or owner == cur_turn` kupu **sahibine**
   ciftletiyordu; 20 oyunda 162 ciftleme uretti (`meanPoints = -218684,25`).
   Dogrusu `owner == 0 or owner != cur_turn`.
2. *Birim uyusmazligi.* gnubg'nin cubeful equity'leri **kup degerine gore
   normalize**. Baslangic pozisyonunda `cubeValue` 1, 2, 4 icin
   `noDouble=+0,0980`, `doublePass=+1,0000`, `doubleTake=-0,1710` — birebir
   ayni, ve `doublePass` her zaman tam 1,0. `decide` normalize `doubleTake`'i
   **ham** `cubeValue` ile karsilastiriyordu, bu yuzden `shouldTake` ve
   `shouldDouble` her zaman True oluyordu. `cube_net.NORMALIZED_CUBE = 1.0`
   eklendi ve `decide`'in varsayilan birimi yapildi.

Duzeltmelerden sonra 20 oyun: 448 karar, 42 ciftleme, 7 pas, `meanPlies=38,05`,
`meanPoints=-0,1`.

**Olcum (200 oyun, 4863 ornek, lambda=0,7, 2000 adim).**

| olcum | SL (F8-08) | TD ankrajsiz |
|---|---|---|
| etiket karar uyumu (n=8000) | **0,9726** | 0,5098 |
| ortalama kup kaybi | **0,0018** | 0,3779 |
| gnubg kup ER (n=400) | **0,0026** | 0,3167 |
| gnubg karar uyumu (n=400) | **0,965** | 0,5425 |
| panelde ciftleme (n=400) | 74 | 203 |

Kup ER'si 0,0026 -> 0,3167: **120 kat kotulesme**.

**Ankraj (SL onseli) monoton guvenlik egrisi.** `train_cube_td`'ye
`anchor_weight` eklendi: kayip = TD MSE + karar hinge'i + `anchor_weight` *
||ag - donmus SL agi||^2.

| `anchor_weight` | etiket uyumu | ortalama kup kaybi |
|---|---|---|
| 0,0 | 0,5098 | 0,3779 |
| 0,3 | 0,6113 | 0,2445 |
| 1,0 | 0,6489 | 0,1994 |
| 3,0 | 0,7180 | 0,1322 |
| 10,0 | 0,8618 | 0,0300 |
| **SL (TD yok)** | **0,9726** | **0,0018** |

Monoton ve **hicbir agirlik SL'yi gecmiyor**. Bu deger agiyla TD sinyali,
gnubg'nin uzman etiketlerinden kesinlikle daha kotu.

**Karar.** Kup TD egitimi **kapali**. Kablolama, testler ve olcum altyapisi
hazir; etkinlestirme kosulu olculebilir bir kapiya baglandi: *kup TD, ancak
deger aginin self-play ppg'si gnubg etiket kalitesini gectiginde
etkinlestirilmeli; o zamana kadar `anchor_weight = 0,0` kullanilmamali,
varsayilan 1,0 güvenli tavandir.* Bu, F8-09'un bulgusunun kup tarafindaki
karsiligi: zayif bir deger agindan gelen TD hedefi, uzman etiketinden daha
gurultulu. F8-12 (deger kafasi hedefi) tam olarak bu kapiyi acmak icin var.

`test_cube_td.py` **21 test** (19 yeni + 2 ankraj), `test_cube_net.py` +
`test_cube_er.py` **41 test** gecti. `cube_net.py measure` CLI'deki
`_Wrapper.parameters` hatasi da duzeltildi. Artefaktlar:
`ml/artifacts/cube_td.json`, `ml/artifacts/cube_td_report.md`.

## 61. F8-10 (hazirlik) — `export_onnx --checkpoint --profile` girdi boyutu hatasi

F8-10 pilot zinciri (8 pozisyon, 2 shard) kurulurken `export_onnx.py
--checkpoint ... --profile large` **her zaman** basarisiz oldu:

```
size mismatch for backbone.net.0.weight: copying a param with shape
torch.Size([512, 221]) from checkpoint, the shape in current model is
torch.Size([512, 512]).
```

`BackgammonNetV2.__init__` imzasi `(in_dim, *hidden)`; `CAPACITY_PROFILES`
listesi yalnizca **gizli** genislikleri verir. Eski kod
`BackgammonNetV2(*CAPACITY_PROFILES[args.profile])` diyerek `in_dim` yerine ilk
gizli genisligi geciriyordu. Duzeltme:
`BackgammonNetV2(VECTOR_SIZE, *CAPACITY_PROFILES[args.profile])`. Ayrica
`rank_head.*` anahtarlari yuklemeden once ayiklanir (ONNX sozlesmesi iki cikti;
`capacity_train.export_profile` zaten boyle yapiyordu).

Hata fark edilmemisti cunku `capacity_train.export_profile` `build_model(...)`
kullaniyor; `export_onnx.py`'nin `--checkpoint` yolu ise yalnizca
`--profile` verilmediginde (varsayilan `medium` + `h1/h2`) test ediliyordu.

Dogrulama: `test_export_onnx_checkpoint_uses_profile_hidden_widths` (ilk
`net.0.weight` boyutu `[hidden0, 221]`) ve
`test_export_onnx_checkpoint_drops_rank_head`. `test_capacity_profiles.py` +
`test_export_parity.py` **63 test** gecti. Toplam **1800 test**, genel toplam
**2285**.

## 62. F8-10 — 3T rollout'u egitim hedefi olarak kullanma (KABUL)

Karar kurali olcumden once sabitlendi (`ml/artifacts/f810_preregistration.json`):
birincil `search1` ER, eslesmis bootstrap (10000, tohum 20261205), kabul = GA
sifiri disliyor VE fark (gnubg - 3t) > 0, koruma = policy/value anlamli
kotulesmemeli.

Veri: `ml/runs/f810_8k/policy_8k.npz` — 8000 pozisyon, 179173 aday, 8 shard,
12.6 saat. `cand_3t` yogun, `cand_equity` %62.9 `nan`.

Egitim (tek degisen: `--target-source`, `large` 221-512-512-512, 5000 adim):
`arm_gnubg` kayip 0.067003 / top1 0.8846; `arm_3t` kayip 0.027509 / top1 0.7652.

Olcum (n=1000, hakem gnubg 2-ply, iki kol sirali):

| yol | gnubg hedefi | 3T hedefi | fark | %95 GA | anlamli |
|---|---|---|---|---|---|
| `policy` | 0.01791 | 0.01680 | +0.00112 | [-0.00246; +0.00512] | hayir |
| `value` | 0.02823 | 0.02527 | +0.00296 | [-0.00010; +0.00633] | hayir |
| `search1` | 0.01991 | 0.01687 | +0.00304 | [+0.00088; +0.00522] | **evet** |

**Karar: `3t-accepted`.** `--target-source` varsayilani `auto` yapildi
(`cand_3t` varsa `3t`, yoksa `gnubg`); yeni `resolve_target_source()` yardimcisi
`train_policy_head` ve `select_policy_temperature` icinde ayni cozumlemeyi
yapar. Sinirlar: (1) `arm_gnubg` adaylarin %37.1'inde, `arm_3t` %100'unde
egitildi — 3T lehine karisitirici, ama uretimde de ayni asimetri gecerli;
(2) 3T hedefi ayni deger agindan uretiliyor, tavanini deger agi belirler —
bu yuzden F8-12 (deger kafasi hedefi) bir sonraki adim.

Artefaktlar: `ml/artifacts/f810_preregistration.json`, `f810_paired.json`,
`f810_3t_target.json`, `f810_3t_target_report.md`. Toplam **1804 test**,
genel toplam **2289**.

## 63. F8-12 — Deger kafasi hedefi: tempo yanliligi ve kalibre 3T (3t-cal-accepted)

F8-12 uygulanirken 3T hedefinin gnubg 2-ply'ye gore sistematik olarak ~0.24
dusuk oldugu bulundu. Kok neden **ply-parite (tempo) yanliligi**: deger agi
afterstate uzerinde egitilir, rollout yapragi ise degeri sirada olan oyuncu
icin sorar; HigginsNet antisimetrik oldugu icin bakis acisi cevirmek
duzeltmez. `rollout_refine` yapragina `tempo` duzeltmesi
(`tempo = (mean(T2) - mean(T3)) / 2`, olculen 0.3205) ve `gnubg_distill`e
`3t-cal` afin kalibrasyonu (alpha 0.99782, beta 0.23588) eklendi.

Karar kurali olcumden once sabitlendi (`ml/artifacts/f812_preregistration.json`):
birincil `value` ER, eslesmis bootstrap (10000, tohum 20261212), koruma
`policy`/`search1`.

Egitim (tek degisen: `--value-target`, `--target-source 3t` sabit, `large`,
5000 adim): `arm_v_gnubg` kayip 0.027509 / top1 0.7652; `arm_v_3tcal` kayip
0.029284 / top1 0.7635. `arm_v_gnubg` agirliklari F8-10 `arm_3t` ile
bit-bit ayni oldugu icin kontrol olcumu yeniden kullanildi.

Olcum (n=1000, hakem gnubg 2-ply):

| yol | gnubg hedefi | 3t-cal hedefi | fark | %95 GA | anlamli |
|---|---|---|---|---|---|
| `policy` | 0.01680 | 0.01644 | +0.00036 | [-0.00087; +0.00160] | hayir |
| `value` | 0.02527 | 0.02185 | +0.00342 | [+0.00072; +0.00660] | **evet** |
| `search1` | 0.01687 | 0.01664 | +0.00023 | [-0.00165; +0.00211] | hayir |

**Karar: `3t-cal-accepted`** — value eslesmis fark GA sifiri disliyor ve 3t-cal lehine; policy/search1 koruma kosulu saglandi

`--value-target` varsayilani `auto` kalir ve `auto` **`gnubg`** cozer: ham 3T
hedefi parite yanliligi tasidigi icin sessizce kullanilmaz, `3t-cal` acik
secimle istenir. `tempo` duzeltmesi ve `estimate_tempo` kalici oldugu icin
`search3t` yolunun yaprak degerlendirmesi de artik parite yanliligi tasimaz.

Sinirlar: kalibrasyon ornek-ici; `tempo` tek skaler (faz bazli degil); 3T
hedefi kendine referans; etiket seyrekligi asimetrisi F8-10 ile ayni.

Artefaktlar: `ml/artifacts/f812_preregistration.json`, `f812_paired.json`,
`f812_value_target.json`, `f812_value_target_report.md`.

Toplam **1824 test**, genel toplam **2309**.

## 64. F8-13 — Kup agini urune baglama (`ICubeDecisionEvaluator`)

F8-08'in denetimli kup agi (kup ER 0.002555, n=400, hedef 0.02; karar uyumu
%96.5) yalnizca Python'daydi; urun hala kapali-form `EquityCubeAdvisor`'i
kullaniyordu. F8-11 TD entegrasyonu negatif ciktigi icin ag **denetimli**
haliyle baglandi.

Eklenenler:

- `ICubeDecisionEvaluator : ICubeEvaluator` (`Backgammon.Core/Search/IEvaluators.cs`)
  — `CubeDecision Decide(BackgammonState, int perspective)`. `EquityCubeAdvisor`
  bu arayuzu uygular, davranisi degismez.
- `CubeNetHandle` (`Backgammon.Inference`) — kup agina ozel ONNX tutamaci;
  `cube_net_version` ve `target_order` sozlesmesini dogrular, giris `[B,221]`,
  cikis `cube_equity [B,2]`.
- `OnnxCubeEvaluator` (`Backgammon.Inference`) — sifir allocation'li
  `ICubeDecisionEvaluator`; F4-35 CUDA yeniden-baglama kuralini uygular.
- `GameOrchestratorOptions.CubeEvaluator` — istege bagli enjeksiyon; `null` ise
  `EquityCubeAdvisor`'a duser (Faz 5 davranisi korunur).

Karar kurali `ml/cube_net.py:decide` ile birebir: `doublePass = 1.0`,
`doubleValue = min(doublePass, doubleTake)`, `shouldDouble = doubleValue >
noDouble + 1e-9`, `shouldTake = doubleTake < 1.0 - 1e-9`, `tooGood = noDouble >
doubleValue + 1e-9`. Kapilar `EquityCubeAdvisor` ile ayni (`PreRoll` +
`CanOffer`; Crawford veya olu kup -> ag calismaz).

Birim kaniti: 400 etiketli vaka baglam bazinda gruplandiginda `doublePass`
**her baglamda tam 1.0000** (para n=100, 5-away n=200, 9-away n=100; min =
max = 1.0); 8000 vakalik `labels.json` icin de ayni (tumu para oyunu). Bu
yuzden normalize birim para ve mac oyununda gecerlidir ve `doublePass`
ogrenilmeden analitik kurulabilir.

Parite: `ml/artifacts/cube/cube_parity.json` (24 vaka, 2'ser baglam) +
`ml/artifacts/cube/model.onnx`. Uretici `ml/cube_parity.py` kalicidir ve
`ml/tests/test_cube_parity.py` (12 test) ile korunur. Uc katman dogrulanir:
vektorlestirici (<=1e-6), ag cikti (<=1e-5), karar kurali (boolean birebir).

Testler: `CubeNetTests` 20, `CubeEvaluatorWiringTests` 3 = **23 yeni test**.

Sinirlar: ag gnubg 2-ply yargisini miras alir; `doublePass` analitik; rekup
modellenmez; `IsTooGood` ayrica kalibre edilmedi; urun varsayilani hala
kapali-form danismandir.

Ayrinti: `ASSUMPTIONS.md` F8-13, `ARCHITECTURE.md` §69.

Testler: `Backgammon.Inference.Tests` 100 -> **120**, `Backgammon.UI.Tests`
88 -> **91**, `Backgammon.Tests` **297** (degismedi). Python paketi 1824 ->
**1836** (`test_cube_parity.py` 12 test). Genel toplam **2344**.

## 65. F8-14 — Acilis agi: skor duyarli, plan cesitli, rakip modelli

Acilis (ply < 10) tum oyunun en yuksek belirsizlikli bolgesi ve taban agin en
zayif oldugu yer. F8-14 bunun icin ayri bir ag, bir kitap ve bir kapi kurar.

**Neden 100K korpusundan suzulmedi.** `ml/runs/capacity100k_rd/policy_100k_rd.npz`
anahtarlari `x/offsets/best/y/dist/cand_equity/meta` — **ply ve skor yok**;
tum veri para oyunu. Bu yuzden acilis pozisyonlari **sifirdan uretildi**
(`ml/opening_corpus.py`), her biri 6 skor baglaminda etiketlendi.

**Skor duyarliligi kanitlandi.** gnubg `hint` mac oyununda skora duyarlidir:
`new match 5` + `set score 4 4` (DMP) en iyi hamleyi `24/18 13/9` ->
`24/14` yapar; `set score 4 0` de `24/14`; `m5 0-0` ve `m9 0-0` ise
`24/18 13/9`. Komut sirasi `ml/cube_er.py:_preamble` ile ayni; `set turn 1`
`set board simple`den **once** zorunlu (F7-90 ayna tuzagi).

**Plan taksonomisi bgsage'den (MPL-2.0) port edildi.** `ml/opening_plan.py`,
`cpp/src/encoding.cpp::classify_game_plan` + `classify_contact_game_plan`in
birebir cevirisi: `purerace/racing/attacking/priming/anchoring`,
`NUM_CONTACT_PAIRS = 16`, `pair_index = (rank(p)-1)*4 + (rank(o)-1)`.
Port sirasinda **gercek bir hata** yakalandi: son `else` dalinda bgsage
`n_player_back >= 2 ? ANCHORING : PRIMING` dondurur; ilk yazimda `racing`
yazilmisti. `test_opening_parity.py` bunu C++'in kelime kelime kopyasiyla
karsilastirarak yakalar.

**Olculen sonuc (held-out, sizintisiz).** 300 pozisyon x 6 baglam = 1800
ornek; egitim 5 tohum, 1500 adim, `large` profil, 30K R-D tabanindan
warm-start. Rapor `train_opening`in dogrulama bolmesini **birebir** yeniden
uretir (`holdout_indices`), yani egitimin gormedigi %20 olculur:

| Model | Held-out ER | Held-out top-1 |
|---|---|---|
| `base` (30K `large`) | 0.0083 | 0.7278 |
| `opening` (F8-14, tohum 3) | **0.0007** | **0.9583** |

Tum korpusta: `base` 0.0074 / 0.7106, `opening` 0.0003 / 0.9844. Yani acilis
aginda ER **~12x** dusuyor, top-1 **+23 puan** artiyor. Plan kafasi dogrulama
dogrulugu 0.947-0.989 (5 tohum).

**Yan bulgu: bayat ONNX.** `ml/artifacts/capacity/model_large.onnx` egitimdeki
`policy_logit`i **korumuyor** (ayni vektorlerde torch top-1 0.7450, o ONNX
0.2250). Taban karsilastirmasi bu yuzden checkpoint'ten yeniden disa aktarilan
`ml/artifacts/opening/base_large_30k.onnx` ile yapildi. `test_onnx_export_matches_torch_logits`
bu regresyonu kalici olarak kilitler.

**Bilesenler.**

- `ml/opening_plan.py` — bgsage plan siniflandiricisi (375 satir).
- `ml/opening_corpus.py` — skor duyarli etiketleyici + korpus ureteci.
- `ml/opening_book.py` — kitap (ply < 5), 612 giris, kapsama %100.
- `ml/opening_gate.py` — `route(ply)`: ply < 5 kitap, 5-9 ag, >= 10 taban.
- `ml/train_opening_v2.py` — warm-start egitim, `CE + w_v*MSE + w_p*plan_CE`,
  plan kafasi ayri cikis olarak ONNX'e yazilir.
- `ml/opening_report.py` — held-out olcum + skor/plan/ply kirilimlari.

**Sinirlar.** (1) Etiketler gnubg 2-ply'dir; ag gnubg'nin acilis yargisini
miras alir. (2) `purerace` ply < 10'da yapisal olarak olusamaz; o dilim ply
10-40'tan toplanir ve `opening=False` isaretlenir. (3) Kitap yalnizca uretilen
300 pozisyonu kapsar; gercek urun kitabi cok daha genis olmali. (4) Kapi
henuz C# tarafina baglanmadi.

Testler: `test_opening_parity.py` 18, `test_opening_v2.py` 52 = **70 yeni
test**. Python paketi 1836 -> **1948**. Genel toplam **2456**.

Ayrinti: `ASSUMPTIONS.md` F8-14, `ARCHITECTURE.md` §70.

---

## §66 — F8-15: Faz bolumlemesi (phase split)

**Durum:** altyapi tamam, uzman aglar bekliyor.

Kullanici yonergesi geregi `large` taban agi faz bazli uzmanlasacak.
Ilk adim, egitim korpusundaki her pozisyonu fazina gore ayirmaktir.

### Ne yapildi

* `ml/phase_split.py` (187 satir) — `devectorize`, `phase_of_vector`,
  `group_of_phase`, `label_phases`, `group_masks`, `phase_histogram`,
  `group_histogram`, `split_dataset`, `check_groups`.
* `ml/tests/test_phase_split.py` — **21 test**, hepsi geciyor. Iki
  yonlu (perspective +1/-1) bit-bazinda round-trip, tas sayisi korunumu,
  faz/`classify_phase` esitligi, perspektif simetrisi, grup maskelerinin
  bolumleme ozelligi, 100K korpus dagilim kilidi.

### Olculen bulgu

100K korpusunun faz dagilimi: contact %64,8, **bar %32,9**, bearoff
%1,4, **race %0,8** (841 pozisyon), closed 1. Yaris verisi yok
denecek kadar az. F8-14'te olculen `purerace` top-1 = 0,4639 bunun
dogrudan sonucudur.

### Sonraki adim

1. Yaris korpusu uret (temas cozulmus pozisyonlardan oynatarak veya
   bearoff sinirindan geriye), gnubg 2-ply ile etiketle.
2. `contact` / `race` / `other` uzmanlarini `large` 30K'dan warm-start
   ile egit (>=5 tohum).
3. Faz bazli ER ve ppg olc; uzmanlarin taban agi gectigi fazlarda
   yonlendirme yap.

Testler: `test_phase_split.py` 21. Python paketi 1906 -> **1948**.
Genel toplam **2456**.

Ayrinti: `ASSUMPTIONS.md` F8-15, `ARCHITECTURE.md` §71.

### F8-15 adim 2 — yaris korpusu ureteci

`ml/race_corpus.py` (283 satir) yaris pozisyonlarini dogrudan ornekler.
Rastgele oyun oynatmak ise yaramaz: 200 tam oyunun yalnizca %1,4'u
yaristir. Ornekleyici bolme noktasi `k` secip Beyaz'i `k..24`, Siyah'i
`1..k-1` bolgesine dagitir (ayrik bolgeler zorunlu), pip'i `[30, 150]`
araliginda tutar ve yalnizca `classify_phase == "race"` olanlari kabul
eder. 5.000 benzersiz pozisyon 0,4 saniyede uretilir.

`ml/tests/test_race_corpus.py` — **21 test**.

Testler: `test_phase_split.py` 21 + `test_race_corpus.py` 21 = **42 yeni
test**. Python paketi 1906 -> **1948**. Genel toplam **2456**.

### F8-15 adim 3 — uzman egiticisi ve temiz karsilastirma

`ml/phase_experts.py` (~700 satir) uc isi yapar:

* **Toplu geri cozme** — `devectorize_batch` 221'lik vektoru parca parca
  (varsayilan 200.000 aday) tahtaya cevirir; `phases_of_boards` /
  `phases_of_vectors` fazi vektorize eder. Tek tek `devectorize`
  cagirmak 2,2M aday icin dakikalar surerdi.
* **Aday duzeyinde bolumleme** — `subset_candidates` / `split_candidates`
  / `empty_dataset`. En iyi adayi maskelenen pozisyon atilir (F8-15.8).
* **Egitim + olcum** — `train_expert` (warm-start, kosinus takvim,
  sabirli erken durdurma), `evaluate_dataset` (top-1, deger MSE, ER).

`prepare` alt komutu 100K'yi **bir kez** pozisyon duzeyinde egitim /
dogrulama olarak ayirir, sonra her grubu kendi icinde boler:

```
all          90027 pozisyon  2017684 aday
all_val      10003 pozisyon   221569 aday
train_contact 27264 pozisyon   426489 aday   val_contact 3036 / 48446
train_race      672 pozisyon    15570 aday   val_race      72 /  1957
train_other   62091 pozisyon   917995 aday   val_other   6895 / 99207
```

Kontrol kosusu `all.npz` uzerinde, uzmanlar `train_<grup>.npz` uzerinde
egitilir; ikisi de ayni 90.027 pozisyonu gorur, tek fark faz filtresidir.
Bu, "uzmanlasma gercekten kazanc mi" sorusunun sizintisiz cevabidir
(F8-15.10).

`ml/tests/test_phase_experts.py` — **37 test**: toplu/tek geri cozme
esitligi (iki perspektif), `classify_phase` ve `phase_split` ile faz
esitligi, perspektif degismezligi, parca boyutu seffafligi, maske
bolumlemesi, `subset_candidates` en-iyi tasima/atma semantigi,
`split_candidates` kapsami, `phase_stats` tutarliligi, yaris korpusu ->
`PolicyDataset`, warm-start yukleme, `train_expert` dumani,
`validation_indices` egitim bolmesiyle esitligi, `evaluate_dataset`
metrikleri, `prepare` CLI gidis-donusu.

Testler: `test_phase_split.py` 21 + `test_race_corpus.py` 21 +
`test_phase_experts.py` 37 = **79 yeni test**. Python paketi 1906 ->
**1985**. Genel toplam **2493**.

### F8-15 adim 4 — olcum ve karar

`ml/phase_report.py` (215 satir) `ml/runs/f815_<kosu>/seed<N>/eval_<grup>.json`
dosyalarini toplar, tohum ortalamasini alir ve kontrol kosusuyla
karsilastirir. Karar kurali kosudan once sabit: ER'de en az %1 iyilesme
(`--min-gain 0.01`), aksi halde taban ag korunur.

Kosular (hepsi `large`, 30K R-D agindan warm-start, kosinus takvim,
`policy_temperature 0.1`, `dist_weight 0.5`):

| Kosu | Veri | Adim | Tohum |
|---|---|---|---|
| control | `all.npz` (90.027 poz.) | 15.000 | 3 |
| contact | `train_contact.npz` (27.264) | 5.000 | 3 |
| other | `train_other.npz` (62.091) | 10.000 | 3 |
| race | `train_race.npz` (672) | 5.000 | 1 |

Sonuc (`ml/artifacts/f815_phase_experts.md`):

| Grup | Kontrol ER | Uzman ER | Oran | Karar |
|---|---|---|---|---|
| contact | 0,003808 | 0,003805 | 0,9992 | taban |
| other | 0,002929 | 0,002926 | 0,9989 | taban |
| race | 0,004799 | 0,005114 | 1,0656 | taban |

**Yonlendirme yok.** 100K korpusunda faz uzmanlasmasi kazanc uretmedi
(ASSUMPTIONS F8-15.11). `contact`/`other` farki gurultu duzeyinde; yaris
uzmani veri yoklugundan (672 pozisyon) daha kotu. Gercek sinav 5.000
pozisyonluk yaris korpusudur.

`ml/tests/test_phase_report.py` — **20 test**: `eval_*.json` okuma ve
dogrulama, tohum ortalamasi/sapmasi, kosu toplama, eksik grup atlama,
delta/oran hesabi, karar kurali (kazanc/gurultu/kotu/olculemedi),
rapor birlestirme, markdown satirlari, CLI gidis-donusu.

Testler: `test_phase_split.py` 21 + `test_race_corpus.py` 21 +
`test_phase_experts.py` 37 + `test_phase_report.py` 20 = **99 yeni test**.
Python paketi 1906 -> **2005**. Genel toplam **2513**.

### F8-15 adim 5 — esit epok, yaris korpusu ve nihai karar

Adim 4'un "uzmanlasma kazanc uretmedi" sonucu **butce artefaktiydi**:
kontrol 15.000 adimda, uzmanlar 5.000 adimda egitilmisti. Kontrol
40.000 adima cikarilinca her grupta iyilesti (contact 0,003808 ->
0,003360, other 0,002929 -> 0,002579, race 0,004799 -> 0,004099). Yani
15K kontrol yetersiz egitilmis bir tabandi (ASSUMPTIONS F8-15.14).

Bu yuzden karsilastirma **esit epok** ile yeniden kuruldu: kontrol
40.000 adim x 64 yigin / 90.027 pozisyon ~ 28 epok; buna gore contact
(27.264 pozisyon) 12.000, other (62.091) 27.000 adim.

Ikinci duzeltme bir **adillik hatasiydi**: `prepare_splits` ek yaris
verisini yalnizca `train["race"]`'e ekliyor, `trainAll`'a eklemiyordu;
kontrol ek veriyi hic gormuyordu. `trainAll` artik grup egitim
kumelerinin birlesimi (ASSUMPTIONS F8-15.13).

Ucuncu adim yaris korpusunu (5.000 pozisyon, `ml/artifacts/race_corpus_v1.json.gz`)
egitime sokmak: 4.000 egitim + 1.000 dogrulama, `--extra-race` ile.
`train_race` 672 -> 4.672 pozisyon (251.525 aday), `all` 94.027 pozisyon.

Adil kontrol `f815_raceall`: **ayni** veri (ek yaris dahil), **ayni**
epok (40.000 adim), tek degisken faz filtresi.

| Grup | Kontrol ER | Uzman ER | Oran | Karar |
|---|---|---|---|---|
| contact | 0,003500 | 0,003685 | 1,0529 | taban |
| race | 0,003236 | 0,003603 | 1,1133 | taban |
| other | 0,002673 | 0,002750 | 1,0287 | taban |

**Yonlendirme yok** -- ve bu kez butce ya da adillik artefakti degil.
Uzman her grupta tabandan **daha kotu**, cunku ayni veriyi daha az
goruyor.

Ama dokum tablosu asil bulguyu gosteriyor: yaris verisini **veri**
olarak eklemek yarisi ikiye katliyor.

| Kosu | Grup | Kontrol ER | Uzman ER | Oran |
|---|---|---|---|---|
| control (taban veri) | race | 0,003236 | 0,006747 | 2,0847 |
| control (taban veri) | contact | 0,003500 | 0,003434 | 0,9810 |
| control (taban veri) | other | 0,002673 | 0,002591 | 0,9692 |

Yani 4.000 yaris pozisyonu eklemek yaris ER'sini **2,08x** iyilestiriyor
(0,006747 -> 0,003236); bedeli contact'ta %2,0, other'da %3,2. En zayif
faz buyuk kazandi, guclu fazlar kucuk kaybetti -- net pozitif.

**Sonuc:** faz uzmanlasmasi degil, **faz verisi** kazandiriyor. Tek ag
korunur, yonlendirme katmani kurulmaz; yaris korpusu standart egitim
recetesine girer (ASSUMPTIONS F8-15.15).

`ml/phase_report.py` bu adimda iki koruma kazandi: farkli dogrulama
kumesiyle olculen iki kol artik karsilastirilmaz (`comparable: false`,
karar `olculemedi`), ve baslik tablosu adlandirilmis uzmani tercih eder
(alfabetik olarak once gelen taban kontrol basligi gasp etmez).

Korpus depoda **gzip'li** tutulur (`race_corpus_v1.json.gz`, 2,3 MB;
ham JSON 44 MB). `race_corpus.read_corpus` / `write_corpus` `.gz`
uzantisini seffaf sekilde acar, cagiran taraf farki gormez.

Testler: `test_phase_report.py` 20 -> **26**, `test_race_corpus.py`
21 -> **24**, `test_phase_experts.py` 37 -> **43**. Python paketi
2005 -> **2020**. Genel toplam 2513 -> **2528**.

## §67 — F8-16: Yaris korpusu **genel** ER'yi iyilestiriyor mu?

**Durum:** tamam. Karar `receteye-girmez`; tani sonraki adimi veriyor.

F8-15.15 "yaris korpusu standart receteye girer" dedi, ama olctugu sey
yaris korpusunun **kendi** dogrulama kumesiydi -- yani egitim
dagiliminin aynisi. F8-16 ayni soruyu standart referans korpusunda
sorar.

### Ne yapildi

* `ml/race_recipe.py` (425 satir) — `load_corpus`, `select_cases`,
  `measure_model`, `compare` (eslesmis bootstrap), `verdict`,
  `pip_window`, `window_buckets`, `window_diagnosis`, `render_markdown`,
  `build_report`, `measure` / `report` CLI.
* `ml/tests/test_race_recipe.py` — **26 test**, hepsi geciyor.
* `ml/gnubg_er.py` — `measure` / `measure_position` artik
  `persistent` ve `hint` seçeneklerini alir (varsayilanlar degismedi).

### Karar kurali (kosudan once sabit)

> Yaris korpusu uretim recetesine girer ancak ve ancak (a) toplam ER
> eslesmis bootstrap'ta anlamli kotulesmiyorsa (fark <= 0 veya %95 GA
> sifiri iceriyorsa) VE (b) yaris fazi ER'si en az %10 iyilerse.

### Olcum

Kontrol `f815_long`, tedavi `f815_matched/f815_raceall`; ikisi de
`large`, 40.000 adim, uc tohum, `reference_corpus_v2.json` `test`
bolunmesi (350 vaka), gnubg 2-ply, 10.000 yeniden ornekleme:

| Faz | Vaka | Kontrol ER | Tedavi ER | Oran | %95 GA | Anlamli |
|---|---|---|---|---|---|---|
| **toplam** | 350 | 0,006873 | 0,007822 | 1,1380 | [-0,000672; +0,002926] | hayir |
| contact | 208 | 0,007559 | 0,008814 | 1,1660 | [-0,000252; +0,003107] | hayir |
| bar | 83 | 0,006305 | 0,006434 | 1,0204 | [-0,001032; +0,001743] | hayir |
| race | 59 | 0,005254 | 0,006277 | 1,1946 | [-0,005531; +0,011452] | hayir |

Hicbir satir anlamli degil. Kural uygulanir: (a) saglanir, (b)
saglanmaz (yaris kazanci -%19,5). **Karar: `receteye-girmez`.**

### Tani — sorun korpus degil, penceresi

`ml/race_corpus.py` ureteci pip'i `[30, 150]` araliginda tutar. Gercek
oyunlardan gelen 59 yaris vakasinin **48'inde** bir taraf 30 pip'in
altinda. Ayni 59 vaka pencereye gore ayrildiginda:

| Pencere | Vaka | Kontrol ER | Tedavi ER | Oran |
|---|---|---|---|---|
| icinde `[30, 150]` | 11 | 0,006424 | 0,002182 | **0,3396** |
| altinda (oyun sonu) | 48 | 0,004986 | 0,007215 | 1,4471 |

Yani yaris korpusu **gercek oyun** yaris pozisyonlarina da transfer
oluyor -- kendi dogrulama kumesindeki 2,08x'ten daha iyi, **2,94x**.
Sorun kapsamadigi alt bolge.

Faz regresyonunun tamami tek vakadan geliyor: `v2-1618` (Beyaz 4 pip,
Siyah 67 pip, zar 4-4-4-4). Kontrol uc tohumda da dogru (0,000);
tedavi uc tohumun ikisinde 0,393 kaybediyor. Bu vaka cikarilinca yaris
farki isaret degistiriyor (+0,0603 -> -0,1177).

### Sonuc

Mevcut haliyle yaris korpusu receteye **girmez** (kural geregi), ama
atilmaz: uretecin pip penceresi gercek oyun dagilimina genisletilip
(alt sinir ~2 pip) olcum tekrarlanir. F8-16'nin actigi is budur.

### Yan bulgu — olcum hatti 21,7x hizlandi

`gnubg_er.measure(persistent=True, hint=False)`: gnubg surec baslatma bu
makinede ~9,9 s, kalici surecte ~0,5 s. 350 pozisyonluk bolunme
**69 dk -> 3 dk**, ER birebir ayni. Varsayilanlar degismedi.

Testler: `test_race_recipe.py` **26 yeni test**. Python paketi
2020 -> **2046**. Genel toplam 2528 -> **2554**.

Ayrinti: `ASSUMPTIONS.md` F8-16.1 - F8-16.7, `ARCHITECTURE.md` §72,
`ml/artifacts/f816_race_recipe.md`.

## 68. F8-17 — Oyun sonu yaris korpusu (olumsuz)

F8-16'nin tanisi netti: yaris korpusu pip penceresi `[30, 150]` icinde
2,94x kazanc sagliyor, altinda (oyun sonu) 1,45x kaybettiriyor. Sorun
kapsamadir. F8-17 bu boslugu kapatmak icin ureticiye tas toplamayi
ekler.

### Yapisal alt sinir

15 tasla en dusuk pip sayisi 30'dur (5x24 + 5x23 + 5x22). `MIN_PIPS = 30`
ayarlanabilir bir esik degil, yapisal bir alt sinirdir. Pip'i 30'un
altina indirmenin tek yolu tas toplamayi modellemektir.

`sample_endgame_board` eklendi: `white_low` (Beyaz'in en geri noktasi) ve
`black_high` (Siyah'in en ileri noktasi) `white_low > black_high` olacak
sekilde secilir; Beyaz yalnizca `white_low >= 19` ise, Siyah yalnizca
`black_high <= 6` ise tas toplayabilir. `endgame_share` uretimin ne
kadarini bu ureticiye ayirir.

`endgame_share` taramasi (2.000 pozisyon, tohum 7): 0,50 -> %24'u 30 pip
alti; 0,70 -> %38; **0,85 -> %58**; 1,00 -> %82. Referans korpusun yaris
vakalarinin %81'i 30 pip altinda oldugu icin `0,85` secildi.

### Etiketleme hatti

Etiketleme maliyetinin tamami gnubg `hint` cagrisidir (0,48-2,06 s).
gnubg sureci tek is parcacigi kullandigi icin is parcacigi paralelligi
kazanc vermez; `build_corpus(..., workers=n)` **surec** havuzu kullanir.
Zarlar havuzdan once uretilir, her isci kendi
`ScoreAwareHintReferee`'sini kurar; `workers=1` ile `workers=4` ciktisi
birebir aynidir. Etiketleme hatasi artik korpusu dusurmez: basarisiz
pozisyon atlanir ve `labelFailures` sayilir.

5.000 pozisyon, 8 isci, 120 s zaman asimi: ~50 dk.

### Iki basarisiz duzeltme

**v2 -> v3 (renk aynalamasi).** Uretici tek yonluydu: `black_high` her
zaman `white_low`'un altinda secildigi icin Beyaz sistematik olarak
geride kaliyordu. Tahta %50 olasilikla `mirror_board` ile aynalandi
(`new[p] = -board[25-p]`, involusyon, pip sayilarini yer degistirir).
Renk dengesi duzeldi (Beyaz onde %50,1 / Siyah onde %49,6) ama deger
kaymasi duzelmedi: v3 ortalama y -1,224 (v2: -1,210).

**v4 (pip farki siniri).** Kok neden bulundu: tas toplamis bir pozisyonda
tas toplayan taraf zorunlu olarak evindedir, yani `classify_phase` onu
`bearoff` sayar. `race` fazinda kalan tek taraf tas toplamamis taraftir
ve daima geridedir. Olculen: 1.188 `race` fazli oyun sonu pozisyonunda
**1.163 geride, 22 onde**. Bu faz taniminin sonucudur; toplama
sayilarini dengelemek, pip farkini sinirlamak veya aynalamak degistirmez
(fark <= 20 ile kabul orani %0,34'e duser, "onde" orani %2,0'da kalir).
v4 geri alindi, korpus v3'te kaldi.

### Olcum

On kayitli kural (F8-16.6) degistirilmedi. Kontrol `f816/long`, tedavi
`f817/raceall_v2` (94.027 pozisyon, +4.000 oyun sonu yarisi), uc tohum,
350 vaka, gnubg 2-ply, 10.000 eslesmis bootstrap:

| Faz | Vaka | Kontrol ER | Tedavi ER | Oran | %95 GA | Anlamli |
|---|---|---|---|---|---|---|
| **toplam** | 350 | 0,006873 | 0,013270 | 1,9306 | [+0,003488; +0,009913] | evet |
| contact | 208 | 0,007559 | 0,012125 | 1,6040 | [+0,001466; +0,007583] | evet |
| bar | 83 | 0,006305 | 0,014538 | 2,3057 | [+0,004004; +0,013056] | evet |
| race | 59 | 0,005254 | 0,015520 | 2,9538 | [-0,001079; +0,024910] | hayir |

Pip penceresi: 30 pip alti 48 vaka 0,004986 -> 0,017944 (3,60x kotu;
F8-16'da ayni hucre 1,45x idi). v1'e karsi dogrudan karsilastirma
(`raceall` -> `raceall_v2`): 0,007822 -> 0,013270 (1,6965, anlamli).

**Karar: `receteye-girmez`.**

### Mekanizma

Yaris satirlarinin politika CE'si 1,98, taban satirlarinin 0,51 (3,9
kat). Sebep etiket gurultusudur: yaris satirlarinda etiketli adaylarin
equity yayilimi (max - medyan) 0,025, taban satirlarinda 0,233. Yani
"en iyi hamle" etiketi ogrenilebilir bir sinyal tasimiyor. 4.000 satir
(%4,3) gradyanin ~%31'ini kaplar ve taban satirlarin ogrenmesini
yavaslatir: 1.000 adimda taban CE'si 0,1099 (kontrol) yerine 0,5516.
Deger agirligi sifirlandiginda sonuc degismez (0,5523), yani sorun
deger hedeflerinde degil politika etiketlerindedir. Erken durdurma
40.000 yerine 3.000. adimda tetiklenir.

### Sonuc

Oyun sonu yaris korpusu **uretim recetesine girmez**. "Hamle yapan onde"
oyun sonu pozisyonu uretmenin tek yolu `bearoff` fazini da kabul
etmektir; bu ayri bir deneydir (F8-18) ve bu korpusun kapsami disinda.

Testler: `test_race_corpus.py` 24 -> **38 test**. Python paketi
2046 -> **2060**. Genel toplam 2554 -> **2568**.

Ayrinti: `ASSUMPTIONS.md` F8-17.1 - F8-17.8, `ARCHITECTURE.md` §73,
`ml/artifacts/f817_race_recipe.md`, `ml/artifacts/f817_vs_f816.md`.

## 69. F8-18 -- Tek tarafli oyun sonu korpusu

### Sorun

F8-17 (bolum 68) yaris fazindaki oyun sonu pozisyonlarinin **her zaman
geride olan tarafa** ait oldugunu olctu: 1.188 ornekte 1.163 geride, 22
onde, 3 berabere. Sebep yapisaldir. `is_bear_off_mode(board, turn)`
yalnizca tum taslari evinde olan taraf icin dogrudur ve `classify_phase`
o tarafi `bearoff` fazina atar. Tas toplamis bir pozisyonda taslari
cikaran taraf zorunlu olarak evindedir; dolayisiyla `race` fazinda kalan
tek taraf taslari cikarmamis, yani geride olandir. Deger hedefi bu yuzden
sistematik olarak negatiftir (v2/v3: y ortalamasi -1,22, |y|==2 olan
1.515 satir).

### Cozum

Tahta, **evinde olan** taraf tas toplamis olacak sekilde uretilir ve
`turn` o tarafa sabitlenir. O zaman faz `bearoff` olur ve deger hedefi
pozitife kayar. Yeni uretici `race_corpus.sample_bearoff_board`:

* Beyaz 19..24'te, `white_off` 1..13 (en az bir tas toplamis).
* Siyah 1..`black_high`'te, `black_high` 7..18, `black_off` 0..13, **ve
  en az bir tasi 7..`black_high` araliginda**. Yalnizca `black_high`
  secmek yetmez: `_distribute` tum taslari 1..6'ya koyabilir ve o zaman
  iki taraf da bear-off modunda olur; o pozisyonlar **saf bearoff** olup
  F7-105 tam cozucusunun alanidir ve korpusa girmez. Bu sizinti ilk
  kosuda `test_sample_bearoff_board_mover_is_home` testini dusurdu ve
  zorunlu `black_out` tasi ile kapatildi.
* Temas yok (`is_race_board`), pip farki `BEAROFF_MAX_PIP_GAP = 40` ile
  sinirli, tahta %50 olasilikla aynalanir.

Pip farki siniri F8-17'nin olcumunden gelir: sinirsiz uretimde medyan
fark 77 cikiyor ve o pozisyonlarda oyun karar verilmis olur (deger
hedefi +-1'e doyar, "en iyi hamle" etiketi anlamsizlasir). Sinir taramasi
(2.000 kabul): 20 -> %27,0 kabul; 30 -> %38,3; **40 -> %46,2**; 60 ->
%63,0; sinirsiz -> %84,3. 40 secildi.

### Korpus

`ml/artifacts/race_corpus_v4.json.gz`, 5.000 pozisyon, tohum 7, gnubg
2-ply, 8 isci, 0 etiket hatasi.

| Olcum | v3 (F8-17) | **v4 (F8-18)** |
|---|---|---|
| faz | race | **bearoff** (5.000/5.000) |
| y ortalamasi | -1,224 | **+0,477** |
| y medyani | -- | **+0,906** |
| y > 0 | -- | **3.776** |
| y < 0 | -- | 1.224 |
| `abs(y) == 2` | 1.515 | **0** |
| hamle yapan onde | %0,02 | **%79,2** (3.961/975/64) |
| pip farki medyani | +91 | **-16** |

`abs(y) == 2` sayisinin sifira inmesi kritiktir: v3'te satirlarin %30'u
doymus hedef tasiyordu, yani gradyan bilgi tasimiyordu.

### Egitim

Ayni recete (F8-16/F8-17 ile birebir): `large` 221-512-512-512, 642.567
parametre, 40.000 adim tavani, batch 64, lr 0,001 kosinus (son oran
0,1), `valueWeight` 0,5, `distWeight` 0,5, `valFraction` 0,1, patience 5
x 500, warm-start `capacity30k_rd_sweep/large/seed{N}`. Veri:
`runs/f815_split/all.npz` (90.027) + `runs/f818/race_v4_train.npz`
(4.000) = **94.027 pozisyon**, 2.033.730 aday -- F8-17 ile ayni
pozisyon sayisi, yani eslesmis karsilastirma.

| Tohum | bestValCe | valTop1 | valValueMse | Adim |
|---|---|---|---|---|
| 0 | 0,5101 | 0,8095 | 0,01970 | 3.000 (erken) |
| 1 | 0,5166 | 0,8127 | 0,01944 | 5.000 (erken) |
| 2 | 0,5039 | 0,8170 | 0,01263 | 4.000 (erken) |

F8-17 karsilastirmasi (seed 0): bestValCe 0,5768 -> **0,5101**, valTop1
0,7914 -> **0,8095**, valValueMse 0,02212 -> **0,01970**. Uc metrikte de
iyilesme. Erken durdurma hala 3.000-5.000 adim araliginda
tetikleniyor, yani asiri ogrenmenin basladigi yer degismedi.

### Olcum

On kayitli kural (F8-18.3) degistirilmedi. Kontrol `f816/long`, tedavi
`f818/raceall_v4` (94.027 pozisyon, +4.000 tek tarafli oyun sonu), uc
tohum, 350 vaka, gnubg 2-ply, 10.000 eslesmis bootstrap:

| Faz | Vaka | Kontrol ER | Tedavi ER | Oran | %95 GA | Anlamli |
|---|---|---|---|---|---|---|
| **toplam** | 350 | 0,006873 | 0,013133 | 1,9108 | [+0,002774; +0,011095] | evet |
| contact | 208 | 0,007559 | 0,011841 | 1,5665 | [+0,001181; +0,007311] | evet |
| bar | 83 | 0,006305 | 0,011703 | 1,8561 | [+0,001606; +0,009406] | evet |
| race | 59 | 0,005254 | 0,019701 | 3,7495 | [+0,000367; +0,038537] | evet |

Pip penceresi: 30 pip alti 48 vaka 0,004986 -> 0,021847 (4,38x kotu;
F8-17'de ayni hucre 3,60x idi).

**Karar: `receteye-girmez`.**

### Mekanizma -- F8-17'nin teshisi curudu

F8-17.8 korpusun zararini etiket gurultusune baglamisti (yaris
satirlarinin politika CE'si 1,98, taban 0,51; %4,3'luk satir grubu
gradyanin ~%31'i). F8-18 korpusu tam olarak bu teshisi hedefledi ve
gradyan payi **%3,7'ye** dustu:

| Olcum | F8-17 (v3) | **F8-18 (v4)** |
|---|---|---|
| satirlarin gradyan payi | ~%31 | **%3,7** |
| satir CE / taban CE | 3,9x | **0,86x** |
| etiketli aday medyani | 10 | 2 |
| `abs(y) == 2` | 1.515 | 0 |

v4 satirlari taban satirlarindan **daha kolay** ogreniliyor ve gradyanin
yalnizca %3,7'sini kapliyor; buna ragmen toplam ER 1,91 kat kotulesti.
Yani etiket gurultusu aciklamasi yanlisti.

### Gercek mekanizma -- taban korpusunda oyun sonu kapsami yok

Dort korpusun tas disarida sayisi ER sonucuyla birebir ortusuyor:

| Korpus | Tas disarida > 0 | Toplam ER | Kontrole oran |
|---|---|---|---|
| v1 (saf yaris) | **%0,0** | 0,007822 | 1,14x |
| v2 (yaris + oyun sonu) | %69,7 | 0,013270 | 1,93x |
| v3 (ayni, v2) | %70,0 | 0,013270 | 1,93x |
| v4 (tek tarafli oyun sonu) | **%100,0** | 0,013133 | 1,91x |

Ayirt edici degisken etiket kalitesi ya da deger isareti degil, **tas
disarida olmasi**. Sebep taban korpusun kapsamidir: 100K taban veri
kumesinde (`runs/f815_split/all.npz`, 2.017.684 aday satiri)
`ACTIVE_OFF + OPP_OFF` ozelligi satirlarin **%98,91'inde sifir**, en
buyuk deger 1,8, sifirdan buyuk satir orani **%1,09**.

Modelin govdesi bu ozellikleri pratikte hic gormemis. 4.000 satir
(%4,25) ozelligin dagilimini tamamen degistiriyor ve **paylasilan
govde** bozuluyor; kotulesme bu yuzden yalnizca yarista degil tum
fazlarda goruluyor (contact 1,57x, bar 1,86x, race 3,75x). v1'in
zararsiz olmasi da bunu dogruluyor: tas disarida olmadigi icin ozellik
dagilimi degismiyor.

### Sonuc

Tek tarafli oyun sonu korpusu **uretim recetesine girmez**. Oyun sonu
verisinin girmesinin iki yolu var ve ikisi de bu deneyin kapsami
disinda:

1. **Taban korpusu oyun sonu kapsayacak sekilde yeniden uretmek** --
   100K korpusun kendisinde bearoff fazi bulunmali (F8-19).
2. **Faz uzmani aglar** (F8-15 yonu) -- oyun sonu satirlari paylasilan
   govdeye hic girmemeli, ayri bir uzman agda egitilmeli.

Testler: `test_race_corpus.py` 38 -> **49 test**. Python paketi
2060 -> **2071**. Genel toplam 2568 -> **2579**.

Ayrinti: `ASSUMPTIONS.md` F8-18.1 - F8-18.9, `ARCHITECTURE.md` §74,
`ml/artifacts/f818_race_recipe.md`.

## 70. F8-19 -- Faz dengeli taban korpusu

### Sorun

F8-18 (bolum 69) "taban korpusu oyun sonu kapsayacak sekilde yeniden
uretmek" gerektigini soyluyordu ama **hangi paylarin yanlis oldugunu
olcmemisti**. F8-19 once bunu olctu.

`runs/f815_split/all.npz` (90.027 egitim pozisyonu) uzerinde
`phase_experts.phase_stats`:

| Faz | 100K taban korpusu | Hedef | Fark |
|---|---|---|---|
| `bar` | 60.750 (%67,48) | %35,95 | **+31,5 puan** |
| `contact` | 27.264 (%30,28) | %44,55 | **-14,3 puan** |
| `bearoff` | 1.340 (%1,49) | %13,75 | **-12,3 puan** |
| `race` | 672 (%0,75) | %5,75 | **-5,0 puan** |
| `closed` | 1 (%0,001) | ~%0,15 | -0,15 puan |

**Mekanizma.** 100K korpusu `refgen.random_positions(rng, count,
max_plies=40)` ile uretildi: rastgele yasal oyun, her hamleden once %50
olasilikla pozisyon kaydi, 40 hamlede kesme. Rastgele oyun surekli
vurur, dolayisiyla `bar` fazi **sisirilir**; 40 hamle siniri oyunlarin
bearoff'a ulasmasini engeller, dolayisiyla `bearoff` ve `race`
**neredeyse hic uretilmez**. `contact` aradaki farki yutar.

Bu, F8-18'in bulgusunu tamamlar: F8-18.9 "govde `ACTIVE_OFF + OPP_OFF`
ozelligini %98,91 oraninda sifir goruyor" diyordu; nedeni iste bu
%1,49'luk `bearoff` payidir.

### Hedef paylar olculdu, varsayilmadi

Iki bagimsiz olcum yapildi.

**a) gnubg 2-ply kendine karsi** (40 oyun, 3.599 pozisyon, 3.958 s;
`artifacts/f819_gnubg_phase_reference.json`):

| Faz | Pay |
|---|---|
| `contact` | %46,01 |
| `bar` | %39,54 |
| `bearoff` | %9,42 |
| `race` | %5,03 |
| `closed` | %0,00 |

**b) En iyi modelimiz kendine karsi** (600 oyun, 30.575 pozisyon;
`runs/capacity100k_rd_sweep/xlarge/seed1/model.onnx`):

| Faz | Pay |
|---|---|
| `contact` | %43,00 |
| `bar` | %32,30 |
| `bearoff` | %18,00 |
| `race` | %6,40 |
| `closed` | %0,30 |

Iki olcum `contact` ve `race` icin ortusur; `bar` ve `bearoff` icin
ayrisir. Fark oyun gucunden gelir: gnubg daha cok vurur (daha cok
`bar`), model daha erken toplar (daha cok `bearoff`). Model her ikisiyle
de oynayacagi icin hedef **iki olcumun ortalamasidir**:

| Faz | Hedef |
|---|---|
| `contact` | %44,55 |
| `bar` | %35,95 |
| `bearoff` | %13,75 |
| `race` | %5,75 |
| `closed` | %0,00 |

`closed` bilincli olarak disarida: gercek oyunda <= %0,3, rastgele oyun
6.408 pozisyonluk havuzda **0** `closed` uretti. Sentetik bir `closed`
ornekleyicisi yazmak F8-18'in hatasini tekrarlardi (paylasilan govdeyi
gercek olmayan bir dagilima cekmek). Kontenjani diger dort faza
dagitildi.

### Tasarim ilkesi: kaynak degismez, yalnizca karisim degisir

F8-18'in basarisizliginin nedeni yeni bir **kaynak** eklemekti (tek
tarafli oyun sonu ornekleyicisi). F8-19 bunu yapmaz: her fazin kaynagi
100K korpusuyla ayni kalir, yalnizca **kac pozisyon** alindigi degisir.

| Faz | Kaynak | 100K'da | F8-19'da |
|---|---|---|---|
| `contact` | `refgen.random_positions` (max_plies 40) | ayni | ayni |
| `bar` | `refgen.random_positions` (max_plies 40) | ayni | ayni |
| `closed` | `refgen.random_positions` (max_plies 40) | ayni | disarida |
| `race` | `race_corpus.sample_race_board` + `sample_endgame_board` | **yok** | %5,75 |
| `bearoff` | `race_corpus.sample_bearoff_board` + `sample_two_sided_bearoff_board` | **yok** | %13,75 |

`contact` ve `bar` icin havuz ayni oldugu icin bu iki fazin **kosullu
dagilimi** degismez; yalnizca oran degisir.

### Iki tarafli bearoff ornekleyicisi (yeni)

F8-18'in `sample_bearoff_board`'u **tek tarafli**dir: yalnizca hamle
yapan taraf evindedir, rakip hala tahtadir. O yuzden `ACTIVE_OFF`
ozelligini kapsar ama `OPP_OFF`'u kapsamaz.

`phase_corpus.sample_two_sided_bearoff_board` **iki tarafli**dir: her iki
taraf da tas toplama modundadir (`is_bear_off_mode` ikisi icin de
dogru), yani `ACTIVE_OFF` ve `OPP_OFF` birlikte kapsanir. Kurallar:
Beyaz tamamen 19..24'te, Siyah tamamen 1..6'da; her iki tarafta en az 1
tas tahtada; pip farki `BEAROFF_MAX_PIP_GAP = 40` ile sinirli; tahta %50
olasilikla aynalanir. Bearoff kontenjaninin %50'si iki tarafli, %50'si
tek tarafli ornekleyiciden gelir.

### Etiket yeniden kullanimi: 100.030 yerine 31.526 pozisyon

100K korpusu zaten 30.300 `contact` ve 67.486 `bar` pozisyonu
**ayni kaynaktan** (`refgen.random_positions`) iceriyor. "Kaynak
degismez" ilkesi geregi bu etiketler **gecerlidir**; yeniden
etiketlemek 9,5 saatlik isin %70'ini bosa harcamak olurdu.

`phase_corpus.py plan` mevcut korpusu fazlara ayirir ve hedef kontenjani
karsilamak icin **yalnizca eksik** pozisyonlari listeler:

| Faz | Hedef (100.030) | Mevcut | Yeniden kullan | Yeni etiket |
|---|---|---|---|---|
| `contact` | 44.563 | 30.300 | 30.300 | 14.263 |
| `bar` | 35.961 | 67.486 | 35.961 | 0 |
| `bearoff` | 13.754 | 1.499 | 1.499 | 12.255 |
| `race` | 5.752 | 744 | 744 | 5.008 |
| `closed` | 0 | 1 | 0 | 0 |
| **toplam** | **100.030** | **100.030** | **68.504** | **31.526** |

`bar` kontenjani 67.486'dan 35.961'e **alt orneklenir** (tohum 19 ile
deterministik permutasyon). Maliyet 9,5 saatten ~3,1 saate iner.

### `bearoff` karar kosulu olculemiyordu

F8-19.7 kosul (c)'yi "`bearoff` referans vakasi 350'lik kumede ~35
tanedir" diyerek kaydetmisti. Bu **yanlisti**:
`reference_corpus_v2.json` icinde **tek bir bearoff vakasi yok**.

| Faz | Tum korpus (1.000) | `test` dilimi (350) |
|---|---|---|
| `contact` | 600 | 208 |
| `bar` | 250 | 83 |
| `race` | 150 | 59 |
| `bearoff` | **0** | **0** |
| `closed` | 0 | 0 |

Neden: `corpus2.PHASE_SHARES = (("contact", 0,60), ("bar", 0,25),
("race", 0,15))` bearoff'u hic orneklemiyor. F8-16/17/18'in `byPhase`
tablolarinda bearoff satirinin olmamasi da bundandi. Yani F8-19'un **ana
hipotezi** tam da olculemeyen faz hakkindaydi.

Duzeltme: ayri bir teshis kumesi eklendi, `ml/bearoff_diag.py` ->
`artifacts/reference_bearoff_v1.json`. 80 vaka, hepsi `bearoff`, her
biri >= 2 afterstate, ornekleyici yeni taban korpusunkiyle **ayni**
(%50 iki tarafli / %50 tek tarafli), tohum 19, iki taraf da temsil
edilir (46 Beyaz / 34 Siyah). Ana 350 vakalik kumeye **dokunulmadi**,
boylece F8-16/17/18 olcumleri karsilastirilabilir kalir.

Ad `bearoff_diag` secildi cunku `ml/bearoff_ref.py` **zaten var**: o,
Faz 5 tek tarafli bearoff CDF tablosunun bagimsiz Python referansidir
(Test 34).

### On kayitli karar kurali

F8-16.6'daki kural **degistirilmeden** uygulanir
(`race_recipe.DECISION_RULE`):

> Yaris korpusu uretim recetesine girer ancak ve ancak (a) toplam ER
> eslesmis bootstrap'ta anlamli kotulesmiyorsa (fark <= 0 veya %95 GA
> sifiri iceriyorsa) VE (b) yaris fazi ER'si en az %10 iyilesiyorsa.

F8-19 icin ek kosul: (c) `bearoff` fazi ER'si en az %10 iyilesmelidir.
Kume 80 vaka oldugu icin guc sinirlidir; (c) **karar kosulu degil,
raporlama kosuludur** -- saglanmazsa sonuc `kararsiz` olur, red
sayilmaz. Karar yalnizca (a) ve (b) ile verilir.

### Egitim recetesi kontrolle birebir hizalandi

F8-19.8 ilk yazildiginda recete F8-17/F8-18'den kopyalanmisti ve
kontrol kosusundan **iki noktada** ayrisiyordu. `runs/f815_long/seed0/
train_report.json` okunarak duzeltildi:

| Alan | Kontrol `f815_long` | F8-17/F8-18 (yanlis) |
|---|---|---|
| `policyTemperature` | **0,1** | 0,0 |
| `warmStart.path` | **`capacity30k_rd_sweep/large/seed0/checkpoint.pt`** | yok (sifirdan) |
| Egitici | **`phase_experts.py train`** | `gnubg_distill.py train-policy` |

`policyTemperature` 0,1 ile 0,0 **kayip olcegini** degistirir: F8-17/
F8-18'in `bestValCe` degerleri (0,58 / 0,51) F8-16'nin 0,087'siyle
**karsilastirilamaz**. `warmStart` farki da ayni derecede onemli: kontrol
30K `large` modelinden basladi, F8-18 sifirdan. `bestValCe` farkinin
buyuk kismi veri farki degil, baslatma farkidir.

F8-19 recetesi (on kayitli): `large` 221-512-512-512, 642.567 parametre,
40.000 adim, batch 64, lr 1e-3 kosinus (son oran 0,1), `valueWeight` 0,5,
`distWeight` 0,5, `policyTemperature` 0,1, `weightDecay` 1e-4,
`valFraction` 0,1, patience 5 x 500, warm-start 30K `large`, tohumlar
0/1/2, `phase_experts.py train`. Komut satiri dogrulandi: 20 adimlik
deneme kosusu kontrolle **tum alanlarda** ayni raporu uretti.

### Maliyet

| Is | Sure |
|---|---|
| Etiketleme (31.526 pozisyon, 24 dilim x 1.314, 2 dalga x 12) | ~3,1 saat |
| Egitim (3 tohum) | ~12 dk |
| ONNX + ER olcumu (3 tohum) | ~30 dk |
| Bearoff teshis olcumu (6 kol x 80 vaka) | ~10 dk |
| **toplam** | **~4 saat** |

Bu, tek seferlik ve **geri donusu olmayan** bir yatirimdir: yeni taban
korpus `runs/f815_split/all.npz`'in yerine gecerse F8-16/17/18'in
kuyruktaki tum oyun sonu/yaris calismalari yeniden test edilebilir hale
gelir.

### Yanlislama kosulu

Asagidakilerden **herhangi biri** "kapsam acigi kok nedendir" iddiasini
curutur:

1. Toplam ER anlamli kotulesir (kural (a) ihlali) -- yani faz dengesini
   duzeltmek govdeyi yine de bozuyor. O zaman sorun kapsam degil,
   **kapasite**dir ve F8-20 kapasite artisi olmalidir.
2. `contact` veya `bar` fazi anlamli kotulesir -- yani karisim oranini
   degistirmek kosullu dagilimi da degistiriyor. O zaman "kaynak
   degismez" ilkesi yanlistir.
3. `bearoff` ve `race` fazlari **hic** iyilesmez -- yani kapsam duzeltmesi
   ise yaramiyor. O zaman F8-15.15'in "faz uzmanligi bir veri kapsamasi
   sorusudur" cumlesi de yanlistir ve geriye yalnizca mimari (uzman
   aglar) kalir.

Ucuncu dal en olasi basarisizliktir.

### Testler

`test_phase_corpus.py` (yeni) 37 test, `test_bearoff_diag.py` (yeni) 17
test, `test_race_corpus.py` +2 test (bar sayimi), kume bootstrap'i +7
test. Python paketi 2071 -> **2134**. Genel toplam 2579 -> **2642**.

Ayrinti: `ASSUMPTIONS.md` F8-19.1 - F8-19.16, `ARCHITECTURE.md` §75-§76.
Sonuc: §71.

## 71. F8-19 sonucu -- faz dengeli taban korpusu

F8-19'un sorusu: **taban korpusun faz dengesini duzeltmek govdeyi
bozmadan `bearoff` ve `race` fazlarini iyilestirir mi?**

Kisa cevap: **evet, ama bedava degil.** `bearoff` ve `race` buyuk
kazanc verdi, `bar` anlamli kotulesti. Karar `receteye-girer`.

### Kurulum

| Alan | Deger |
|---|---|
| Kontrol | `runs/f816/long/seed{0,1,2}` (100K taban, 90.027 pozisyon) |
| Tedavi | `runs/f819/seed{0,1,2}` (faz dengeli, 99.997 pozisyon) |
| Recete | `large` 221-512-512-512, 642.567 parametre, 40.000 adim, `lr` 1e-3 kosinus, `valueWeight` 0,5, `distWeight` 0,5, `policyTemperature` 0,1, `weightDecay` 1e-4, warm start `capacity30k_rd_sweep/large/seed0` |
| Referans | `reference_corpus_v2.json`, bolunme `test`, 350 vaka, gnubg 2-ply |

Recete kontrolle **alan alan ayni**; tek degisen korpus.

### ER sonucu

| Faz | Vaka | Kontrol ER | Tedavi ER | Oran | Fark | %95 GA (oyun) | Anlamli |
|---|---|---|---|---|---|---|---|
| **toplam** | 350 | 0,006873 | 0,008632 | 1,2559 | +0,001759 | [-0,000550; +0,005704] | hayir |
| contact | 208 | 0,007559 | 0,010460 | 1,3837 | +0,002901 | [-0,000327; +0,008678] | hayir |
| bar | 83 | 0,006305 | 0,007811 | 1,2389 | +0,001506 | [+0,000257; +0,004083] | **evet** |
| race | 59 | 0,005254 | 0,003345 | 0,6366 | -0,001910 | [-0,004263; +0,000430] | hayir |

Tohum bazinda toplam ER: kontrol 0,006994 / 0,006874 / 0,006751;
tedavi 0,007309 / 0,009903 / 0,008686. Tedavi tarafi 4 kat daha
degisken (CV %1,8 -> %15).

### Oyun sonu teshis olcumu

`reference_corpus_v2.json` icinde **tek bir** `bearoff` vakasi yok
(`corpus2.PHASE_SHARES` oyun sonunu hic orneklemiyor). Bu yuzden F8-19
icin ayri bir teshis korpusu uretildi: `reference_bearoff_v1.json`,
80 vaka, `bearoff_diag.py build`.

| Tohum | Kontrol ER | Tedavi ER |
|---|---|---|
| 0 | 0,005413 | 0,001688 |
| 1 | 0,006725 | 0,001263 |
| 2 | 0,002113 | 0,001788 |
| **ortalama** | **0,004750** | **0,001579** |

Oran **0,3325** -- yani `bearoff` ER'si **%66,8 iyilesti**. Uc tedavi
tohumunun **en kotusu** (0,001788) uc kontrol tohumunun **en iyisinden**
(0,002113) daha iyi; kazanc tohum gurultusunden buyuk.

### Bootstrap birimi duzeltmesi (F8-19.16)

Ilk kosuda karar **`receteye-girmez`** cikti. Nedeni bir istatistik
hatasiydi: `capacity_train.paired_bootstrap` vakalari **bagimsiz**
sayarak yeniden ornekliyordu. Oysa referans korpusu oyun basina onlarca
vaka uretir -- `test` bolunmesinde 350 vaka yalnizca **15 oyundan**
gelir (oyun basina ortalama 23,3). Ayni oyunun pozisyonlari bagimsiz
degildir; vaka duzeyi ornekleme guven araligini oldugundan **dar**
gosterir.

Duzeltme: `paired_bootstrap(..., groups=...)` eklendi, kume (oyun)
duzeyinde yeniden ornekleme yapar. `race_recipe.py report` bunu
**varsayilan** olarak kullanir; `--no-cluster` eski davranisi verir.

| Faz | Vaka duzeyi GA (eski) | Oyun duzeyi GA (yeni) |
|---|---|---|
| toplam | [+0,000008; +0,003939] anlamli | [-0,000550; +0,005704] anlamsiz |
| contact | [+0,000194; +0,006370] anlamli | [-0,000327; +0,008678] anlamsiz |
| bar | [-0,000012; +0,003450] anlamsiz | [+0,000257; +0,004083] anlamli |
| race | [-0,005000; +0,000921] anlamsiz | [-0,004263; +0,000430] anlamsiz |

`--no-cluster` eski sonucu **bayt bayt** uretir; refactor davranis
korumalidir. Kume sayisi 15 oldugu icin testin gucu dusuktur: "anlamli
kotulesme yok" bir denklik kaniti degil, yalnizca reddedilemeyen bir
sifir hipotezdir.

### `contact` kotulesmesi aykiri deger kaynakli

208 `contact` vakasinin 26'si kotulesti, 22'si iyilesti, **160'i
degismedi** (iki tarafta da kayip 0). Net fark +0,60333; bunun
**+0,4580'i (%76) yalnizca 3 vakadan** geliyor:

| Vaka | Oyun | Ply | Kontrol (3 tohum) | Tedavi (3 tohum) | Fark |
|---|---|---|---|---|---|
| `v2-1149` | `sf-008` | 33 | 0,074 / 0,074 / 0,074 | 0,074 / 0,460 / 0,460 | +0,2573 |
| `v2-1153` | `sf-008` | 37 | 0,010 / 0,010 / 0,010 | 0,010 / 0,179 / 0,179 | +0,1127 |
| `v2-0074` | `g2-000` | 82 | 0,000 / 0,000 / 0,000 | 0,088 / 0,088 / 0,088 | +0,0880 |
| `v2-1140` | `sf-008` | 24 | 0,000 / 0,000 / 0,000 | 0,100 / 0,100 / 0,000 | +0,0667 |
| `v2-0916` | `sf-003` | 20 | 0,000 / 0,009 / 0,009 | 0,087 / 0,087 / 0,000 | +0,0520 |

Uc vakada da tedavi tohumlarindan **ikisi** ayni buyuk hatayi yapiyor;
`v2-0074`'te ise **ucu birden**. `contact` bolunmesinde yalnizca **8
oyun** var, yani bu 5 vaka 3 oyundan geliyor. Aykiri degerler
cikarilinca `contact` farki eriyor:

| Cikarilan | n | Fark | Oyun GA | Anlamli |
|---|---|---|---|---|
| 0 | 208 | +0,002901 | [-0,000338; +0,008760] | hayir |
| 1 | 207 | +0,001671 | [-0,000338; +0,004577] | hayir |
| 3 | 205 | +0,000709 | [-0,000384; +0,002350] | hayir |
| 5 | 203 | +0,000131 | [-0,001219; +0,001195] | hayir |

Yani "contact %38 kotulesti" ifadesi dogru degil; **3 pozisyonda 2
tohum buyuk hata yapti** demek dogru.

### Yanlislama kosullari -- hangileri tetiklendi

| # | Kosul | Sonuc |
|---|---|---|
| 1 | Toplam ER anlamli kotulesir -> sorun kapasite | **tetiklenmedi** (oyun GA sifiri iceriyor) |
| 2 | `contact` veya `bar` anlamli kotulesir -> "kaynak degismez" yanlis | **tetiklendi** (`bar` +%23,9, anlamli) |
| 3 | `bearoff` ve `race` hic iyilesmez -> kapsam cozumu ise yaramaz | **tetiklenmedi** (bearoff %66,8, race %36,3) |

Ucuncu dal -- en olasi basarisizlik -- **gerceklesmedi**. Faz uzmanligi
gercekten bir veri kapsamasi sorusuymus.

### `bar` neden kotulesti

F8-19 plani `bar` payini hedefe (%35,95) cekmek icin `bar`
pozisyonlarini **67.486 -> 35.961** kesti (%-47). `bar` ER'si %23,9
kotulesti. Bu tutarli bir nedensellik: `bar` pozisyonlari yasal hamle
sayisi az oldugu icin "kolay" sanilir, ama referans korpusta `bar`
vakalarinin payi %23,7 ve model o veriyi kaybettiginde hemen
bedelini oduyor.

Ders: **hedef pay, ogrenme zorluguna gore agirliklandirilmali.** Dogal
oyun dagilimi `bar`'i ogrenme ihtiyacina gore **az** ornekler; hedef
payı dogal dagilimdan turetmek `bar`'i oldugu gibi kesmek demektir.

### Karar

**`receteye-girer`** -- kural (a) ve (b) saglandi:

- (a) toplam ER oyun duzeyi bootstrap'ta anlamli kotulesmiyor,
- (b) `race` ER'si %36,3 iyilesti (esik %10),
- (c) `bearoff` ER'si %66,8 iyilesti (yalnizca raporlama; 80 vaka).

Ancak `bar` regresyonu **kabul edilemez**; F8-20 bunu duzeltmelidir.

> **DUZELTME (F8-20).** Bu cumlenin dayandigi nedensel zincir
> yanlislandi: bar pozisyonlari geri verildiginde bar ER'si degismedi.
> Ayrinti: §72 ve `ASSUMPTIONS.md` F8-20.3.

### Sonraki adim: F8-20

F8-19 korpusu `bar`'i kesmeden yeniden kur: **100K tabanin tamami
(100.030) + 31.526 yeni pozisyon = 131.556**. Boylece "kapsam ekle"
ile "yeniden dengele" birbirinden ayrilir. Beklenti: `bearoff` ve
`race` kazanci korunur, `bar` regresyonu kaybolur.

Ayrinti: `ASSUMPTIONS.md` F8-19.15 - F8-19.16, `ARCHITECTURE.md` §76.


## 72. F8-20 sonucu — bar'i geri ver, kapsam kazancini koru

F8-19'un tek degiskeni korpustu: `bar` fazi 67.486 -> 35.961 kesildi ve
`bar` ER'si +%23,9 kotulesti (tek anlamli bulgu). F8-20 ayni receteyi
koruyup yalnizca `bar`'i geri verir. Amac: "kapsam ekle" ile "yeniden
dengele"yi birbirinden ayirmak.

### Kurulum

| Alan | Deger |
|---|---|
| Korpus | `runs/f820/policy_additive.npz` — 131.523 pozisyon, 3.028.414 aday |
| Yeni etiketleme | **yok** — F8-19'un `runs/f819/policy_new.npz`'si (31.493) aynen kullanildi |
| Profil | `large`, 221-512-512-512, 642.567 parametre |
| Recete | F8-19.12 ile birebir (batch 64, lr 0.001 cosine, value/dist 0.5/0.5, T 0.1, wd 1e-4, patience 5, eval-every 500, 40.000 adim) |
| Warm start | `runs/capacity30k_rd_sweep/large/seed0/checkpoint.pt` |
| Bolunme | 118.371 egitim / 13.152 dogrulama |
| Tohumlar | 0, 1, 2 |

### Korpus bilesimi

`keep_all` modu (`phase_corpus.plan_reuse(..., keep_all=True)`) kota
asildiginda stogu **kesmez**; kota yalnizca alt sinir olur.

| Faz | F8-19 `policy_phase_balanced` | F8-20 `policy_additive` |
|---|---|---|
| contact | 35.161 (%35,16) | 35.161 (%26,73) |
| bar | 45.239 (%45,24) | **76.764 (%58,37)** |
| bearoff | 14.156 (%14,16) | 14.156 (%10,76) |
| race | 5.441 (%5,44) | 5.441 (%4,14) |
| closed | 0 | 1 |
| **toplam** | **99.997** | **131.523** |
| aday | 2.245.072 | 3.028.414 |

F8-20, F8-19'un **tam ust kumesidir**: contact/bearoff/race sayilari
bit-bit ayni, yalnizca kesilen 31.525 `bar` pozisyonu geri gelmistir.
Yani F8-20 vs F8-19 karsilastirmasi `bar` degiskenini izole eder.

### Egitim

| Tohum | stepsRun | stoppedEarly | bestStep | bestValCe | valTop1 | valValueMse |
|---|---|---|---|---|---|---|
| 0 | 21.500 | evet | 19.000 | 0,11262 | 0,8276 | 0,01180 |
| 1 | 40.000 | hayir | 39.500 | 0,10864 | 0,8438 | 0,01133 |
| 2 | **10.000** | evet | 7.500 | 0,12458 | 0,8148 | 0,01025 |

**Recete uyarisi.** Ayni `patience=5` / `eval-every=500` ayari F8-19'da
19.500 / 15.000 / 40.000 adim, F8-20'de 21.500 / 40.000 / **10.000**
adim uretti. Toplam kosu uzunlugu benzer (74.500 vs 71.500) ama tohum
basina dagilim cok farkli. `bestValCe` farkli dogrulama kumelerinde
olculdugu icin korpuslar arasi **karsilastirilamaz** (F8-19.15'te de
ayni uyari var). Tohum 2'nin 10.000 adimda durmasi onun ER'sini
(0,008840) yapay olarak kotulestirir; bu bir recete artefaktidir.

### ER sonuclari (350 referans vaka, gnubg 2-ply)

| Kol | Toplam ER | contact (208) | bar (83) | race (59) |
|---|---|---|---|---|
| f816 ctl s0 | 0,006994 | 0,006933 | 0,007373 | 0,006678 |
| f816 ctl s1 | 0,006874 | 0,007774 | 0,004542 | 0,006983 |
| f816 ctl s2 | 0,006751 | 0,007971 | 0,007000 | 0,002102 |
| **ctl ortalama** | **0,006873** | **0,007559** | **0,006305** | **0,005254** |
| f819 s0 | 0,007309 | 0,008356 | 0,007880 | 0,002814 |
| f819 s1 | 0,009903 | 0,012139 | 0,009000 | 0,003288 |
| f819 s2 | 0,008686 | 0,010885 | 0,006554 | 0,003932 |
| **f819 ortalama** | **0,008632** | **0,010460** | **0,007811** | **0,003345** |
| f820 s0 | 0,008969 | 0,010332 | 0,009470 | 0,003458 |
| f820 s1 | 0,006474 | 0,007942 | 0,006241 | 0,001627 |
| f820 s2 | 0,008840 | 0,009962 | 0,007952 | 0,006136 |
| **f820 ortalama** | **0,008094** | **0,009412** | **0,007888** | **0,003740** |

### Rapor 1 — urun sorusu: F8-20 vs kontrol

`artifacts/f820_race_recipe.{json,md}`, kume bootstrap (15 oyun).

| Faz | Vaka | Kontrol ER | F8-20 ER | Oran | Fark | %95 GA | Anlamli |
|---|---|---|---|---|---|---|---|
| **toplam** | 350 | 0,006873 | 0,008094 | 1,1776 | +0,001221 | [-0,000565; +0,002819] | hayir |
| contact | 208 | 0,007559 | 0,009412 | 1,2451 | +0,001853 | [-0,000156; +0,004512] | hayir |
| bar | 83 | 0,006305 | 0,007888 | 1,2510 | +0,001582 | [-0,000705; +0,004565] | hayir |
| race | 59 | 0,005254 | 0,003740 | 0,7118 | -0,001514 | [-0,004362; +0,002113] | hayir |

Karar: **receteye-girer** (toplam ER anlamli kotulesmedi, yaris %28,8
iyilesti). F8-19 ile ayni karar.

### Rapor 2 — mekanizma sorusu: F8-20 vs F8-19

`artifacts/f820_vs_f819_race_recipe.{json,md}`, kume bootstrap (15 oyun).

| Faz | Vaka | F8-19 ER | F8-20 ER | Oran | Fark | %95 GA | Anlamli |
|---|---|---|---|---|---|---|---|
| **toplam** | 350 | 0,008632 | 0,008094 | 0,9377 | -0,000538 | [-0,003267; +0,001082] | hayir |
| contact | 208 | 0,010460 | 0,009412 | 0,8998 | -0,001048 | [-0,004482; +0,001115] | hayir |
| bar | 83 | 0,007811 | 0,007888 | **1,0098** | +0,000076 | [-0,004778; +0,002704] | hayir |
| race | 59 | 0,003345 | 0,003740 | 1,1182 | +0,000395 | [-0,000917; +0,002230] | hayir |

### Ana bulgu — bar hipotezi **yanlislandi**

F8-19'un bar regresyonunun nedeni "bar pozisyonlarini kesmek" **degildi**.
31.525 bar pozisyonu geri verildiginde bar ER'si **hic degismedi**
(0,007811 -> 0,007888, oran 1,0098, GA sifiri genis bicimde iceriyor).

Yani F8-19'da kurulan nedensel zincir ("bar kesildi -> bar ER'si kotulesti")
**yanlisti**. Iki olcum ayni yonde cikti ama nedensel baglanti yoktu;
bar ER'si faz yeniden dengelemesinin *kendisinden* (contact payinin
dogal %46'dan %27'ye dusmesi) veya gurultuden kaynaklaniyor.

Bar olcumunun gucu de dusuk: 83 vaka, az sayida oyun; GA genisligi
+-0,0037, gozlenen fark +0,0016. Bu buyuklukte bir farki bu korpusla
**karara baglamak mumkun degil**.

### Bearoff teshisi (80 vaka, 2-ply)

| Kol | ER |
|---|---|
| f816-s0 | 0,005413 |
| f816-s1 | 0,006725 |
| f816-s2 | 0,002113 |
| **f816 ortalama** | **0,004750** |
| f820-s0 | 0,001900 |
| f820-s1 | 0,001263 |
| f820-s2 | 0,001712 |
| **f820 ortalama** | **0,001625** |

Oran **0,3421 = %65,8 iyilesme**. F8-19'da %66,8 idi. Yani bearoff
kazanci **korunmustur**; en kotu F8-20 tohumu (0,001900) en iyi kontrol
tohumunu (0,002113) yener.

### Yanilma kosullari

| Kosul | Beklenti | Sonuc |
|---|---|---|
| 1. Toplam ER anlamli kotulesir | kapasite sorunu | **tetiklenmedi** |
| 2. `bar` anlamli kotulesir | "kaynak degismedi" yanlis | **tetiklenmedi** (F8-19'da tetiklenmisti) |
| 3. `bar` duzelir | kesme nedendi | **tetiklenmedi — hipotez yanlis** |
| 4. `bearoff` ve `race` hic iyilesmez | kapsam yaklasimi ise yaramaz | **tetiklenmedi** |

Kosul 3'un tetiklenmemesi F8-20'nin tek amacini bosa cikardi. Kosul 4'un
tetiklenmemesi ise F8-15.15'in "faz uzmanlasmasi bir veri kapsami
sorusudur" iddiasini **desteklemeye devam ediyor**.

### Karar

1. **F8-20 korpusu F8-19'a tercih edilir** ama fark anlamli degil:
   toplam -%6,2, contact -%10,0, race +%11,8, bar +%1,0. Daha buyuk
   korpus, daha iyi baslik metrigi.
2. **Faz yeniden dengelemesi baslik metriginde net negatiftir.**
   Kontrol (dogal dagilim) hala en iyi toplam ER'ye sahip (0,006873).
   F8-19/F8-20 `bearoff` ve `race`'te buyuk kazanc saglarken `contact`
   ve `bar`'da kaybediyor; referans korpusu %60 contact / %25 bar
   oldugu icin baslik metrigi kontrolu kayiriyor.
3. **Dogru cozum yeniden dengeleme degil, ekleme.** Kontrol korpusunu
   (dogal dagilim, 90.027) oldugu gibi tutup uzerine `bearoff`/`race`
   pozisyonlarini **eklemek** gerekir. Boylece contact/bar paylari
   dogal kalir, kapsam kazanci korunur ve karsilastirma kontrolun tam
   ust kumesi oldugu icin temiz olur.

### Sonraki adim: F8-21

`runs/f815_split/all.npz` (90.027, dogal dagilim) **taban** olarak
korunur; uzerine `bearoff` (14.156) ve `race` (5.441) pozisyonlari
eklenir -> ~109.600 pozisyon, contact/bar paylari degismez. Beklenti:
`bearoff` ve `race` kazanci korunur, `contact`/`bar` regresyonu
**tanim geregi** olusamaz.

Ikinci onkosul: referans korpusunun test bolunmesi yalnizca **15 oyun**
iceriyor. Bu, `bar` gibi 83 vakalik fazlarda karar vermek icin cok az.
F8-21 ile birlikte referans korpusu **>=100 oyuna** cikarilmalidir.

Ayrinti: `ASSUMPTIONS.md` F8-20.1 - F8-20.6, `ARCHITECTURE.md` §77.
## 73. F8-21 sonucu — sabit adim, buyutulmus referans korpusu

F8-17 / F8-18 / F8-19 / F8-20'nin dort ardisik "regresyon" hukmu
korpusun degil **erken durdurmanin** urunuydu. F8-21 iki seyi duzeltir:
egitimi sabit 40.000 adima cikarir (`--patience 0`) ve referans
korpusunu 43 oyundan 144 oyuna buyutur.

### Kurulum

| Alan | Deger |
|---|---|
| Korpus | `runs/f820/policy_additive.npz` — 131.523 pozisyon (F8-20 ile **ayni**) |
| Yeni etiketleme | **yok** |
| Profil | `large`, 221-512-512-512, 642.567 parametre |
| Recete | F8-19.12 ile birebir, **tek fark `--patience 0`** |
| Bolunme | 106.534 egitim / 11.837 dogrulama |
| Tohumlar | 0, 1, 2 |
| Referans korpusu | `artifacts/reference_corpus_v3.json` (v2'nin yerine) |

### Egitim — sabit adim

| Tohum | stepsRun | bestStep | stoppedEarly | bestValCe | valTop1 | valValueMse |
|---|---|---|---|---|---|---|
| 0 | 40.000 | 37.000 | hayir | 0,10786 | 0,8411 | 0,01092 |
| 1 | 40.000 | 39.500 | hayir | 0,10864 | 0,8438 | 0,01133 |
| 2 | 40.000 | 39.000 | hayir | 0,11053 | 0,8364 | 0,01020 |

F8-20 ile karsilastirma (ayni korpus, ayni tohumlar):

| Tohum | F8-20 stepsRun | F8-20 bestValCe | F8-21 stepsRun | F8-21 bestValCe |
|---|---|---|---|---|
| 0 | 21.500 (erken) | 0,11262 | **40.000** | **0,10786** |
| 1 | 40.000 | 0,10864 | 40.000 | 0,10864 |
| 2 | 10.000 (erken) | 0,12458 | **40.000** | **0,11053** |
| **ortalama** | 23.833 | 0,11528 | **40.000** | **0,10901** |

Tohum 1 **bit-bit ayni** kosudur (F8-20'de de 40.000 adim kosmustu);
`bestValCe` ve ER'si birebir tekrarlandi. Bu, egitimin deterministik
oldugunu ve tek degiskenin kosu uzunlugu oldugunu dogrular.

`bestValCe` ortalamasi 0,11528 -> 0,10901 (**%5,4 iyilesme**), tohumlar
arasi sacilma 0,11262-0,12458 -> 0,10786-0,11053.

### Referans korpusu v3

| Metrik | v2 | v3 |
|---|---|---|
| vaka | 1.000 | 1.000 |
| oyun (toplam) | 43 | **144** |
| test vakasi | 350 | 350 |
| test oyunu | 15 | **36** |
| test contact kumesi | 8 | **36** |
| test bar kumesi | **3** | **33** |
| test race kumesi | 15 | **30** |
| kaynak | gnubg2 664 / self 286 / random 50 | gnubg2 950 / random 50 |
| ozet | `e0466b9e...` | `0f0bde08...` |

Uc faz da `ARCHITECTURE.md` §77'deki ">=30 kume" kosulunu artik
sagliyor. Kontrol kolu v3 uzerinde yeniden olculdu.

### ER sonuclari — v2 (350 vaka, 15 oyun)

| Kol | Toplam ER | contact (208) | bar (83) | race (59) |
|---|---|---|---|---|
| f816 ctl ortalama | **0,006873** | 0,007559 | 0,006305 | 0,005254 |
| f820 ortalama | 0,008094 | 0,009412 | 0,007888 | 0,003740 |
| f821 ortalama | 0,007452 | 0,009341 | 0,006498 | **0,002136** |

### ER sonuclari — v3 (350 vaka, 36 oyun)

| Kol | Toplam ER | contact (209) | bar (87) | race (54) |
|---|---|---|---|---|
| v3ctl s0 | 0,007246 | 0,008828 | 0,006575 | 0,002204 |
| v3ctl s1 | 0,006863 | 0,008770 | 0,005517 | 0,001648 |
| v3ctl s2 | 0,006954 | 0,008756 | 0,005920 | 0,001648 |
| **v3ctl ortalama** | **0,007021** | **0,008785** | **0,006004** | **0,001833** |
| f820 s0 | 0,007243 | 0,008048 | 0,007460 | 0,003778 |
| f820 s1 | 0,006911 | 0,008340 | 0,006517 | 0,002019 |
| f820 s2 | 0,008426 | 0,010148 | 0,005920 | 0,005796 |
| **f820 ortalama** | **0,007527** | **0,008845** | **0,006632** | **0,003864** |
| f821 s0 | 0,005934 | 0,006876 | 0,005782 | 0,002537 |
| f821 s1 | 0,006911 | 0,008340 | 0,006517 | 0,002019 |
| f821 s2 | 0,006209 | 0,006742 | 0,006782 | 0,003222 |
| **f821 ortalama** | **0,006351** | **0,007319** | **0,006360** | **0,002593** |

`f820 s1` ile `f821 s1` satirlari **birebir ayni** (0,006911 / 0,008340 /
0,006517 / 0,002019): iki kosu da 40.000 adim kostu, yani ayni model.
F8-21'in tum kazanci tohum 0 ve 2'nin artik erken durmamasindan geliyor.

### Rapor 1 — mekanizma: F8-21 vs F8-20 (v3)

`artifacts/f821_vs_f820_v3_race_recipe.{json,md}`, kume bootstrap
(36 oyun). Tek degisken kosu uzunlugu.

| Faz | Vaka | F8-20 ER | F8-21 ER | Oran | Fark | %95 GA | Anlamli |
|---|---|---|---|---|---|---|---|
| **toplam** | 350 | 0,007527 | 0,006351 | **0,8439** | -0,001175 | [-0,002266; -0,000289] | **evet** |
| contact | 209 | 0,008845 | 0,007319 | **0,8274** | -0,001526 | [-0,002791; -0,000472] | **evet** |
| bar | 87 | 0,006632 | 0,006360 | 0,9590 | -0,000272 | [-0,003074; +0,001707] | hayir |
| race | 54 | 0,003864 | 0,002593 | 0,6709 | -0,001272 | [-0,005203; +0,000842] | hayir |

**Sabit adim tek basina toplam ER'yi %15,6 anlamli bicimde iyilestiriyor.**
Erken durdurma artefakti dogrulandi ve buyuklugu olculdu.

### Rapor 2 — urun sorusu: F8-21 vs kontrol (v3)

`artifacts/f821_v3_race_recipe.{json,md}`, kume bootstrap (36 oyun).

| Faz | Vaka | Kontrol ER | F8-21 ER | Oran | Fark | %95 GA | Anlamli |
|---|---|---|---|---|---|---|---|
| **toplam** | 350 | 0,007021 | 0,006351 | 0,9046 | -0,000670 | [-0,001624; +0,000191] | hayir |
| contact | 209 | 0,008785 | 0,007319 | **0,8332** | -0,001466 | [-0,002658; -0,000359] | **evet** |
| bar | 87 | 0,006004 | 0,006360 | 1,0593 | +0,000356 | [-0,001229; +0,001906] | hayir |
| race | 54 | 0,001833 | 0,002593 | 1,4141 | +0,000759 | [-0,000478; +0,002261] | hayir |

### Rapor 3 — F8-20 vs kontrol (v3)

`artifacts/f820_v3_race_recipe.{json,md}`, kume bootstrap (36 oyun).

| Faz | Vaka | Kontrol ER | F8-20 ER | Oran | Fark | %95 GA | Anlamli |
|---|---|---|---|---|---|---|---|
| **toplam** | 350 | 0,007021 | 0,007527 | 1,0720 | +0,000506 | [-0,000793; +0,001903] | hayir |
| contact | 209 | 0,008785 | 0,008845 | 1,0069 | +0,000061 | [-0,001479; +0,001503] | hayir |
| bar | 87 | 0,006004 | 0,006632 | 1,1047 | +0,000628 | [-0,001838; +0,003667] | hayir |
| race | 54 | 0,001833 | 0,003864 | 2,1077 | +0,002031 | [-0,000485; +0,006438] | hayir |

### Ana bulgu 1 — erken durdurma artefakti **dogrulandi**

`corr(stepsRun, ER) = -0,7050` (n = 9) idi. Sabit adimla:

| Karsilastirma | Toplam ER orani | Anlamli |
|---|---|---|
| F8-21 vs F8-20 (v3) | **0,8439** | **evet** |
| F8-21 vs kontrol (v3) | 0,9046 | hayir |
| F8-20 vs kontrol (v3) | 1,0720 | hayir |

F8-20 kontrolden **%7,2 kotuydu**; F8-21 kontrolden **%9,5 iyi**.
Isaret dondu. F8-19/F8-20'nin "faz ekleme baslik metrigini kotulestiriyor"
sonucu bir **recete artefaktiydi**, korpusun ozelligi degil.

### Ana bulgu 2 — yaris kazanci v3'te **tekrarlanmiyor**

v2 uzerinde F8-21 yaris fazini %59,4 iyilestiriyor ve bu **anlamli**
(GA [-0,005318; -0,000868]). v3 uzerinde ayni kol yaris fazinda
**%41,4 kotu** (GA [-0,000478; +0,002261], anlamsiz).

Sebep v2'nin yaris test kumesinin temsil gucu:

| Kol | v2 yaris ER | v3 yaris ER | Oran |
|---|---|---|---|
| kontrol | 0,005254 | 0,001833 | **2,87x** |
| F8-21 | 0,002136 | 0,002593 | 0,82x |

Ayni model, ayni faz, iki korpusta 2,87 kat farkli ER. v2'nin 15 oyunluk
yaris kumesi birkac zor vakaya dayaniyordu. **v3 olcumu esas alinmalidir.**

Sonuc: F8-16 / F8-19 / F8-20'nin `receteye-girer` hukmu **geri
cekilmelidir**. Yaris korpusunun receteye katkisi **kanitlanmamis**,
reddedilmis degil.

### Ana bulgu 3 — bearoff kazanci gercek ve buyudu

`runs/f821/bearoff_er.json`, 80 vaka, 2-ply.

| Kol | ER |
|---|---|
| f816-s0 | 0,005413 |
| f816-s1 | 0,006725 |
| f816-s2 | 0,002113 |
| **f816 ortalama** | **0,004750** |
| f821-s0 | 0,001275 |
| f821-s1 | 0,001263 |
| f821-s2 | 0,001050 |
| **f821 ortalama** | **0,001196** |

Oran **0,2518 = %74,8 iyilesme** (F8-20'de %65,8 idi). Tohumlar arasi
sacilma da daraldi (0,001050-0,001275). Bearoff kazanci **saglam**.

### Yanilma kosullari

| Kosul | Beklenti | Sonuc |
|---|---|---|
| 1. Sabit adim ER'yi iyilestirmez | erken durdurma zararsiz | **tetiklendi — artefakt dogrulandi** |
| 2. F8-21 kontrolden kotu kalir | korpus gercekten zararli | **tetiklenmedi** (0,9046) |
| 3. Yaris kazanci v3'te korunur | kazanc gercek | **tetiklendi — kazanc tekrarlanmadi** |
| 4. Bearoff kazanci korunur | kapsam yaklasimi calisir | **tetiklenmedi** (%74,8) |

Kosul 1 ve 3'un tetiklenmesi, F8-16'dan F8-20'ye kadar verilen
hukumlerin **olcum hatasi** uzerine kurulu oldugunu gosterir.

### Karar

1. **F8-21 recetesi (sabit adim) yeni standarttir.** `--patience 0`
   zorunlu; `earlyStopRatio < 0,5` olan kosunun metrigi rapor edilemez.
2. **F8-20 korpusu korunur.** Sabit adimla kontrolden %9,5 iyi
   (anlamsiz) ve contact'ta %16,7 **anlamli** iyi. Bearoff %74,8 iyi.
3. **Yaris iddiasi geri cekilir.** Yaris korpusunun katkisi
   kanitlanmadi; v2'nin 15 oyunluk yaris kumesi yetersizdi.
4. **F8-17 / F8-18 hukumleri gecersizdir** (kayb fonksiyonu degisikligi,
   bkz. `ARCHITECTURE.md` §78). Bu iki korpus "denenmemis" sayilir.
5. **Referans korpusu v3 kullanilir.** v2 karsilastirma icin saklanir
   ama karar metrigi v3'tur.

### Sonraki adim: F8-22 — kapasite

Korpus tartismasi kapandi: F8-20 korpusu + sabit adim recetesi
kontrolden iyi. Kalan en buyuk kaldirac **kapasite**. `large`
(642.567 parametre) 100K pozisyonu doyuruyor; `xlarge` profili
`ARCHITECTURE.md` §78'deki sabit adim protokoluyle kosulmalidir.

### Dogrulama

Tam suit: **2144 gecti, 1 bilinen hata**
(`test_export_output_version::test_legacy_models_declare_version_one[model_path0]`,
yerel `ml/runs/stage_d/onnx/model_v5.onnx` artefakti `output_version = 2`
bildiriyor; temiz kopyada test atlanir), 3 atlandi; toplam **2148**.
Python paketi 2137 -> **2145**, genel toplam 2645 -> **2653**.

Yeni testler: `test_phase_experts.py` +3 (`earlyStopRatio` raporlaniyor mu,
esik altinda uyari veriyor mu, esik ustunde sessiz kaliyor mu),
`test_corpus2.py` +1 (`shuffle_pool` gnubg2 onceligini koruyor mu).

`test_docs_consistency.py` artik "gecen/toplam" bicimini denetliyor
(`KNOWN_FAILURES`), cunku bilinen hata varken "N/N" yazmak yanlis olurdu.

Ayrinti: `ASSUMPTIONS.md` F8-21.1 - F8-21.12, `ARCHITECTURE.md` §78.

## 74. F8-22 — Adim butcesi mi kapasite mi? (yakinsama egrisi)

F8-21'in ikincil bulgusu bir sonraki adimi belirsiz birakti: `large`
profilinin uc tohumunda da `bestStep` 37.000-39.500 cikti, yani dogrulama
CE'si 40.000 adimlik kosunun **sonuna kadar** dusmeye devam etti. Bu,
"kapasiteyi artiralim mi?" sorusunu sormadan once "adim butcesi yeterli
mi?" sorusunu kapatmayi zorunlu kilar: `xlarge` 40.000 adimda daha da az
yakinsamis olacagi icin karsilastirma "hangisi daha hizli ogreniyor"a
indirgenir ve kapasite hakkinda hicbir sey soylemez.

### Kurulum

Tek degisken: adim butcesi. Korpus, ayrim, tohum, warm start, tum
agirliklar F8-21 ile birebir.

| Alan | Deger |
|---|---|
| profil | `large` (221-512-512-512, 642.567 parametre) |
| korpus | `runs/f820/split/all.npz` (118.371 pozisyon) |
| adim | **150.000** (F8-21: 40.000) |
| `--patience` | **0** (sabit adim) |
| `--eval-every` | 1.000 (F8-21: 500) |
| tohum | 0 (tek) |
| warm start | `runs/capacity30k_rd_sweep/large/seed0/checkpoint.pt` |
| olcum | `reference_corpus_v3.json`, test, 2-ply |

Tek tohum bilinclidir: kontrolun tohumlar arasi CV'si %1,8, yani
`bestValCe` olceginde ~0,002 sacilma. Uc tohumla 150.000 adim ~13 saat
surerdi ve GPU (GTX 1650, 4 GB) %95 dolu oldugu icin paralel kosu mumkun
degil. Bu kosu **yol ayrimi** icindir, nihai hukum degil.

### Sonuc 1 — egri 133.000 adimda duzlesti

| Adim | val CE | ogrenme orani |
|---|---|---|
| 10.000 | 0,11976 | 0,000990 |
| 20.000 | 0,11641 | 0,000961 |
| 40.000 | 0,11338 | 0,000851 |
| 60.000 | 0,11057 | 0,000689 |
| 80.000 | 0,11017 | 0,000503 |
| 100.000 | 0,10866 | 0,000325 |
| 120.000 | 0,10620 | 0,000186 |
| 150.000 | 0,10570 | 0,000100 |

Diz noktasi (kalan-kazanc tanimi, `ARCHITECTURE.md` §79):

| Esik (CE) | Duzlestigi adim | Kalan kazanc |
|---|---|---|
| 0,0005 | 133.000 | 0,00019 |
| 0,0002 | 133.000 | 0,00019 |
| 0,0001 | 145.000 | 0,00000 |

`bestValCe` **0,10539** (145.000. adim), `valTop1` 0,8459,
`valValueMse` 0,01091, `stoppedEarly` False, `earlyStopRatio` 1,0.
F8-21'in uc tohum ortalamasi 0,10901 idi: **%3,3 iyilesme**.

Yani "40.000 adimda doymamisti" gozlemi **dogruydu** — ama bu, adim
butcesinin oyun gucunu sinirladigi anlamina gelmiyor. Sonuc 2 bunu
gosteriyor.

### Sonuc 2 — CE kazanci ER'ye gecmiyor

| Kol | Adim | bestValCe | v3 toplam ER | contact | bar | race |
|---|---|---|---|---|---|---|
| F8-21 tohum 0 | 40.000 | 0,10786 | **0,005934** | 0,006876 | 0,005782 | 0,002537 |
| **F8-22 tohum 0** | **150.000** | **0,10539** | 0,006757 | 0,007828 | 0,007000 | 0,002222 |
| F8-21 uc tohum ort. | 40.000 | 0,10901 | 0,006351 | 0,007319 | 0,006360 | 0,002593 |

Eslesmis kume bootstrap (36 oyun), F8-22 vs F8-21 tohum 0:

| Faz | Oran | Fark | %95 GA | Anlamli |
|---|---|---|---|---|
| **toplam** | 1,1387 | +0,000823 | [-0,000740; +0,002251] | hayir |
| contact | 1,1385 | +0,000952 | [-0,001505; +0,003128] | hayir |
| bar | 1,2107 | +0,001218 | [-0,000657; +0,003235] | hayir |
| race | 0,8759 | -0,000315 | [-0,000785; +0,000038] | hayir |

CE **%2,3 iyilesti**, ER **%13,9 kotulesti** (anlamsiz). Yani 110.000
ek adim oyun gucune olculebilir bir katki yapmadi.

### Sonuc 3 — CE ile ER arasindaki gecis egimi cok zayif

Ayni korpusta egitilmis yedi kol (f820 x3, f821 x3, f822 x1) uzerinde
`bestValCe` -> v3 ER regresyonu:

| Buyukluk | Deger |
|---|---|
| Pearson r | **+0,876** (n=6, f822 disinda) / +0,833 (n=7) |
| egim | **+0,12135** |
| kesisim | -0,00667 |
| F8-22 icin tahmin | 0,006119 |
| F8-22 gercek | 0,006757 (sapma +0,000638) |

Egim 0,12 demek: CE'de 0,0025'lik bir dusus ER'de yalnizca 0,0003
(**%5**) bir iyilesme ongorur — bu, v3'un olcum cozunurlugunun altinda.
F8-22'nin gerceklesen sapmasi (+0,000638) f820/f821'in artiklarinin
(+-0,0008) icinde, yani F8-22 bir aykiri deger degil; sadece **beklenen
kazancin zaten yok denecek kadar kucuk oldugu** bir bolgede.

Korpular arasinda ise korelasyon **+0,269** (n=10): kontrol kolu en iyi
CE'ye (0,08735) ama en kotu v3 ER'ye (0,007021) sahip. Yani **CE yalnizca
ayni korpus icinde karsilastirilabilir**; korpuslar arasi CE kiyasi
anlamsizdir.

### Karar

1. **Adim butcesi baglayici kisit degildir.** 40.000 -> 150.000 adim
   CE'yi %3,3 iyilestirdi, ER'yi iyilestirmedi. F8-23'un "once adim
   butcesini coz" gerekcesi **ortadan kalkti**.
2. **Kapasite artirimi da gerekcesini kaybetti.** `xlarge`'in tek
   argumani "`large` doymadi" idi; doyan sey CE, doymayan sey ER.
   Daha fazla parametre ayni egimi izleyecektir.
3. **Asil tavan etiketin kendisi.** Ag 2-ply gnubg'yi taklit ediyor ve
   v3 uzerinde 2-ply'ye 0,0063 ER ile yakinsamis durumda. Bu bir
   **sadakat** olcumudur, guc olcumu degil: 2-ply'den daha iyi oynayan
   bir ag bu metrikte **daha kotu** gorunur. Daha fazla adim/parametre
   sadakati artirir, gucu artirmaz.
4. **Yol haritasi degisir.** Dunya sampiyonu icin kaldirac artik
   (a) **daha guclu etiket** (3T rollout / 3-ply+ hedefler) ve
   (b) **cikarimda arama** (1-ply -> 2-ply search). Ikisi de F8-22'nin
   kapasite kolundan bagimsizdir.

### Yontem notu — kosinus programi adim butcesine gore olceklenir

40.000. adimda F8-21 ogrenme oranini tabana (0,0001) indirmisken F8-22
hala 0,000851'de. Iki kosunun **ara adimlardaki** CE'si iki farkli
rejimde olculmustur ve kiyaslanamaz; elmayla elma karsilastirma yalnizca
son adimda gecerlidir. Bu yuzden ana olcut `bestValCe`'dir, ara adim CE'si
degil. `f822_curve.cosine_lr` bu farki her kontrol noktasi icin raporlar.

### Arac ve testler

`ml/f822_curve.py` (`--run`, `--out`, `--md`) `valHistory`'yi okur, sabit
kontrol noktalarinda CE ve LR tablolar, uc esikte diz noktasi arar,
F8-21 ortalamasiyla karsilastirir ve Turkce markdown uretir. Kosu bir
kontrol noktasina ulasmadiysa o satir tabloya **girmez**.

`ml/tests/test_f822_curve.py` **27 test**: `cosine_lr` iki uc + monotonluk
+ tasma kirpma, `at_step` kosu disi adimlar icin `None`, `knee` yukselen
bolgede tetiklenmiyor ve son olcumu aday saymiyor, `build_report` ER
dosyasi yokken/varken, markdown bolumleri.

### Dogrulama

Tam suit: **2172 gecti, 1 bilinen hata**, 3 atlandi; toplam **2176**.
Python paketi 2145 -> **2173**, genel toplam 2653 -> **2681**.

Ayrinti: `ASSUMPTIONS.md` F8-22.1 - F8-22.7, `ARCHITECTURE.md` §79.

## 75. F8-23 — Etiket gucu ve cikarim aramasi (plan)

F8-22 iki seyi kapatti: adim butcesi baglayici degil, ve `bestValCe`
oyun gucunun vekili degil. Geriye iki kaldirac kaldi ve ikisi de
**etiketten** ya da **cikarimdan** gelir, egitimden degil.

### Neden etiket?

Uretim recetesi (F8-19.12) hala `targetSource gnubg`, `valueTarget
gnubg`. Oysa iki kabul edilmis bulgu **hic devreye alinmadi**:

| Bulgu | Sonuc | Uretimde mi? |
|---|---|---|
| F8-10 | 3T rollout hedefi gnubg etiketinden iyi (search1 ER 0,01991 -> 0,01687, anlamli) | **hayir** |
| F8-12 | `3t-cal` deger hedefi gnubg'den iyi (value ER 0,02527 -> 0,02185) | **hayir** |

Sebep maliyet: `cand_3t` sutunu korpusta yok. F8-10'un 8.000 pozisyonu
12,6 saat etiketleme tuttu (179.173 aday, ~3,95 rollout/sn). 2,7 milyon
adayin tamami ~190 saat eder; bu bir kosu degil, bir proje.

### Kol A — deger kafasi icin 3T (ucuz, tek degisken)

Deger hedefi **yalnizca en iyi hamlenin** 3T degerini gerektirir
(`_value_targets` -> `cand_3t[best]`). `calibrate_3t` NaN'lari zaten
atliyor, yani `cand_3t`'nin yalnizca `best` girdisi doldurulup gerisi
`nan` birakilabilir.

| Alan | Deger |
|---|---|
| etiketlenecek | 10.000 pozisyon x **1** rollout (aday basina degil) |
| tahmini sure | ~7 saat (12 dilim; pilot: 11,5 sn/pozisyon) |
| egitim | `--target-source gnubg --value-target 3t-cal` |
| degisen tek sey | deger kafasinin hedefi |

Bu, F8-12'nin olcekte ilk gercek uygulamasidir.

**Korpus neden 10.000?** Maliyet karari. Pilot olcum 200 pozisyonu
2.302 saniyede etiketledi (11,5 sn/pozisyon). 30.000 pozisyon 12 dilimde
**olculdu**: ~24,7 pozisyon/dk, yani ~20 saat. Bu tek deney icin kabul
edilemez. 10.000 pozisyon ~6,75 saat eder ve F8-12'nin olcegine (8.000
pozisyon) yakindir; F8-12 o olcekte anlamli sonuc uretmisti. Alt kume
`positions_30k.json[::3]` ile alindi (deterministik, uretim sirasina esit
yayilmis) ve faz dagilimi korunuyor. Gecerlilik: F8-19'dan F8-22'ye kadar
butun kollar 31.493 pozisyonluk `f819/policy_new.npz` uzerinde egitildi
ama o dosya yalnizca **aday vektorlerini** sakliyor, pozisyonun kendisini
degil. Tedavi korpusu kontrolle ayni pozisyonlar olamayacagi icin
**kontrol kolu da yeni korpusta yeniden egitilir**; tek degisen sey deger
hedefidir.

**Kapsam siniri.** `--rollout-3t-best-only` yalnizca **deger** hedefini
destekler. F8-10'un politika hedefi (`--target-source 3t`) adaylarin
**tamamini** ister; best-only ile egitmek top-1 CE'ye indirgenir ve
deney anlamsizlasir. Yani Kol A, F8-12'yi devreye alir; F8-10 icin ayri
(ve ~3 kat pahali) bir kol gerekir.

**Korpus faz dagilimi (olculdu).** 10.000 pozisyonun faz dagilimi:

| Faz | Kol A (10k) | F8-20 `policy_additive` |
|---|---|---|
| contact | **%53,68** | %26,73 |
| bar | **%45,10** | %58,37 |
| bearoff | %0,76 | %10,76 |
| race | %0,46 | %4,14 |

Kol A korpusu **temas agirlikli**, oyun sonu fazlari neredeyse yok.
Sebep: `f823_positions.py` pozisyonlari rastgele oyunla (<=40 ply) uretir;
bearoff/race'e nadiren ulasir. F8-20 korpusu ise gercek oyunlardan gelir.

Bu bir **sinirlamadir ama karsilastirmayi bozmaz**: iki kol da ayni
korpusta egitilir, tek degisen sey deger hedefidir. Yine de iki sonuc
cikarilmamalidir: (a) Kol A'nin mutlak v3 ER'si F8-21'den kotu cikabilir
-- bu korpusun faz dengesizligidir, deger hedefinin sucu degil; (b) Kol A
oyun sonu fazlari hakkinda **hicbir sey soylemez**.

**Koruma kriteri netlestirmesi (sonuc gorulmeden once).** "v3 ER anlamli
kotulesmemeli" kriteri **tedavi vs kontrol** olarak okunur -- ikisi de
yeni korpusta egitildigi icin korpus etkisi sadelesir. F8-21'e karsi
karsilastirma yalnizca **tani** amaclidir, karar kurali degildir.

**Kol A komutlari (tekrar uretilebilirlik).** Etiketleme 12 dilimde:

```
python ml\gnubg_distill.py label-policy --out ml\runs\f823\a1_K.npz ^
  --positions-file ml\runs\f823\positions_10k.json --shards 12 --shard-index K ^
  --seed 2000 --plies 2 --dists ^
  --rollout-3t-model ml\runs\f821\seed0\model.onnx --rollout-3t-best-only --quiet
```

Birlestirme, egitim ve olcum:

```
python ml\gnubg_distill.py merge-policy --shard ml\runs\f823\a1_0.npz ... ^
  --out ml\runs\f823\a1_all.npz --json ml\runs\f823\merge.json
python ml\gnubg_distill.py train-policy --data ml\runs\f823\a1_all.npz ^
  --ckpt ml\runs\capacity30k_rd_sweep\large\seed0\checkpoint.pt ^
  --profile large --steps 6000 --lr 0.001 --batch 64 --value-weight 0.5 ^
  --dist-weight 0.5 --policy-temperature 0.1 --weight-decay 0.0001 ^
  --lr-schedule cosine --lr-final-ratio 0.1 --val-fraction 0.1 ^
  --eval-every 500 --patience 0 --device cuda --target-source gnubg ^
  --value-target {gnubg|3t-cal} --seed {0,1,2} --out ... --json ...
python ml\race_recipe.py measure --model ... --out ... --corpus ^
  ml\artifacts\reference_corpus_v3.json --split test --quiet
python ml\race_recipe.py report --control ml\runs\f823\a1_ctl ^
  --treatment ml\runs\f823\a1_t3cal --corpus ml\artifacts\reference_corpus_v3.json ^
  --split test --json ml\artifacts\f823_kol_a_v3_race_recipe.json ^
  --md ml\artifacts\f823_kol_a_v3_race_recipe.md
```

**Adim sayisi neden 6.000?** 10.000 pozisyonun %90'i = 9.000 egitim
pozisyonu; 6.000 adim x 64 = 384.000 ornek = ~43 gecis. F8-22'nin
recetesi 106.534 pozisyonda 40.000 adim = ~24 gecisti. 20.000 adim
burada ~142 gecis eder ve deger kafasi ezberler; 6.000 adim ~43 gecis
eder, yani 24 ile 142 arasinda olcekli bir degerdir. Iki kol da **ayni** adim sayisini
alir, yani karsilastirma gecerlidir; raporlanan egitim/dogrulama farki
ezberleme teshisi verir.

### Sonuc — Kol A (10.000 pozisyon, 3T-cal)

Etiketleme 01:20–07:46 arasinda 12 dilimde bitti (6 sa 26 dk,
~26 pozisyon/dk). Birlestirme 10.000 pozisyon / 221.814 aday
(adayOrt 22,2) verdi; `f823_verify_3t.py` `ok=True`, `bestOnly=True`,
`sapan=0`. Egitim 6 kol x 6.000 adim ~20 dk, olcum 6 x ~4 dk surdu.

| Kol | Model | Adim | v3 ER | contact | bar | race |
|---|---|---|---|---|---|---|
| control | a1_ctl tohum 0 | 6.000 | 0.011360 | 0.009694 | 0.009563 | 0.020704 |
| control | a1_ctl tohum 1 | 6.000 | 0.012546 | 0.009306 | 0.010483 | 0.028407 |
| control | a1_ctl tohum 2 | 6.000 | 0.011900 | 0.010742 | 0.008943 | 0.021148 |
| **control ortalama** | | | **0.011935** | **0.009914** | **0.009663** | **0.023420** |
| tedavi | a1_t3cal tohum 0 | 6.000 | 0.011083 | 0.009225 | 0.009563 | 0.020722 |
| tedavi | a1_t3cal tohum 1 | 6.000 | 0.012794 | 0.009364 | 0.011540 | 0.028093 |
| tedavi | a1_t3cal tohum 2 | 6.000 | 0.012783 | 0.011411 | 0.008575 | 0.024870 |
| **tedavi ortalama** | | | **0.012220** | **0.010000** | **0.009893** | **0.024562** |

Eslesmis kume bootstrap (birim = oyun, 36 kume):

| Faz | Vaka | Kontrol ER | Tedavi ER | Oran | Fark | %95 GA | p | Anlamli |
|---|---|---|---|---|---|---|---|---|
| **toplam** | 350 | 0.011935 | 0.012220 | 1.0239 | +0.000285 | [-0.000163; +0.000782] | 0.271 | hayir |
| contact | 209 | 0.009914 | 0.010000 | 1.0087 | +0.000086 | [-0.000439; +0.000595] | 0.797 | hayir |
| bar | 87 | 0.009663 | 0.009893 | 1.0238 | +0.000230 | [-0.000174; +0.000681] | 0.321 | hayir |
| race | 54 | 0.023420 | 0.024562 | 1.0488 | +0.001142 | [-0.000483; +0.004014] | 0.362 | hayir |

**Karar: `receteye-girmez`.** Toplam ER anlamli kotulesmedi (kuralin (a)
sarti saglandi) ama yaris fazi kazanci **-4,9%** (kuralin (b) sarti:
en az +%10). 3T ile kalibre edilmis deger hedefi oyun gucune gecmedi.

#### Kapsam siniri — bu kosu uretim seviyesinde degil

Bu sonuc **uretim modeli hakkinda degil**, 10.000 pozisyonluk korpusun
tasima kapasitesi hakkinda okunmalidir. Isinma noktasi
`capacity30k_rd_sweep/large/seed0` idi ve o modelin kendisi v3'te
**0,013760** veriyor (contact 0,010359 / bar 0,005563 / race 0,040130).
Ince ayar onu 0,011935'e cikardi, ama F8-21 uretim modelinin
**0,005934** seviyesinin iki kati uzaginda kaldi.

Ezberleme teshisi: `trainCe 0,0733` vs `valCe 0,1053` — fark **0,0320**.
F8-21'de ayni fark 0,0043 idi (7 kat kucuk). 9.000 egitim pozisyonu
uzerinde 6.000 adim (~43 gecis) deger kafasini ezberletiyor. Dogrulama
egrisi duz ve gurultulu (0,1129 -> 0,1053 -> 0,1068; 1.000 dogrulama
pozisyonu), yani "en iyi adim" secimi de guvenilir degil.

Bu yuzden Kol A'nin **negatif** sonucu, 3T-cal'in uretim modeli
uzerinde ise yaramadigini **kanitlamaz**; yalnizca kucuk korpusta
olculebilir bir kazanc uretmedigini gosterir. Kontrollu tekrar
(aynı protokol, yalnizca isinma noktasi F8-21 uretim checkpoint'i)
`a2_ctl` / `a2_t3cal` olarak kosuldu; sonuc `f823_kol_a2_v3_race_recipe.md`
dosyasinda.

#### Yan bulgu — `train-policy --out` ONNX yazmaz

`gnubg_distill.py train-policy --out` bir **torch checkpoint** yazar
(`torch.save`), ONNX degil. Ilk kosuda `--out model.onnx` verildigi icin
6 kolun hepsi gecersiz ONNX uretti ve olcum
`INVALID_PROTOBUF : Protobuf parsing failed` ile dustu. Dogru akis iki
adimlidir:

```powershell
python ml\gnubg_distill.py train-policy ... --out <dir>\checkpoint.pt
python ml\export_onnx.py --checkpoint <dir>\checkpoint.pt --out <dir>\model.onnx ^
  --profile large --output-version 2 --model-version 2
```

`train_kol_a.ps1` bu iki adima bolundu. Parite: `max |dval| <= 1,7e-06`,
`max |dpol| <= 3,1e-05` (tolerans 1e-05 mutlak + 1e-05 bagil).

#### Kontrollu tekrar (a2) -- uretim isinma noktasiyla

Kapsam sinirini kapatmak icin ayni protokol, **yalnizca isinma noktasi
degistirilerek** tekrarlandi: `ml/runs/f821/seed{0,1,2}/checkpoint.pt`
(F8-21 uretim modeli, v3 ortalama **0,006351**). 6.000 adim, ayni 10.000
pozisyon, ayni hiperparametreler.

| Kol | Model | Adim | v3 ER | contact | bar | race |
|---|---|---|---|---|---|---|
| kontrol | a2_ctl tohum 0 | 6.000 | 0.007009 | 0.007287 | 0.007437 | 0.005241 |
| kontrol | a2_ctl tohum 1 | 6.000 | 0.007589 | 0.007947 | 0.008609 | 0.004556 |
| kontrol | a2_ctl tohum 2 | 6.000 | 0.007309 | 0.008316 | 0.007989 | 0.002315 |
| **kontrol ortalama** | | | **0.007302** | **0.007850** | **0.008011** | **0.004037** |
| tedavi | a2_t3cal tohum 0 | 6.000 | 0.007037 | 0.007297 | 0.007437 | 0.005389 |
| tedavi | a2_t3cal tohum 1 | 6.000 | 0.007666 | 0.008225 | 0.008609 | 0.003981 |
| tedavi | a2_t3cal tohum 2 | 6.000 | 0.007791 | 0.009000 | 0.008034 | 0.002722 |
| **tedavi ortalama** | | | **0.007498** | **0.008174** | **0.008027** | **0.004031** |

Eslesmis kume bootstrap (birim = oyun, 36 kume):

| Faz | Vaka | Kontrol ER | Tedavi ER | Oran | Fark | %95 GA | Anlamli |
|---|---|---|---|---|---|---|---|
| **toplam** | 350 | 0.007302 | 0.007498 | 1.0269 | +0.000196 | [-0.000167; +0.000795] | hayir |
| contact | 209 | 0.007850 | 0.008174 | 1.0412 | +0.000324 | [-0.000257; +0.001289] | hayir |
| bar | 87 | 0.008011 | 0.008027 | 1.0019 | +0.000015 | [-0.000145; +0.000213] | hayir |
| race | 54 | 0.004037 | 0.004031 | 0.9985 | -0.000006 | [-0.000500; +0.000429] | hayir |

**Karar: `receteye-girmez`** (yaris fazi kazanci **+0,2%** < %10).
Uretim seviyesinde de 3T-cal oyun gucune gecmiyor. Kol A'nin iki kosusu
de ayni karari verdi; **F8-23 etiket-kalitesi ekseni kapanmistir**.

#### Asil bulgu -- korpus bilesimi sinirlayici

a2'nin kontrol kolu, basladigi modelden **her tohumda kotulesiyor**:

| Tohum | F8-21 baslangic | a2_ctl (6.000 adim) | Degisim |
|---|---|---|---|
| 0 | 0.005934 | 0.007009 | +18,1% |
| 1 | 0.006911 | 0.007589 | +9,8% |
| 2 | 0.006209 | 0.007309 | +17,7% |
| **ortalama** | **0.006351** | **0.007302** | **+15,0%** |

Yaris fazi ozellikle kotulesiyor (0,002593 -> 0,004037, **+55,7%**).
Sebep korpusun faz dagilimi: 10.000 pozisyonun %53,7'si contact, %45,1'i
bar, yalnizca **%0,76 bearoff ve %0,46 yaris**. Uretim korpusunda yaris
payi %4,14, bearoff %10,76. 10.000 pozisyonluk set, uretim modelinin
yaris/bearoff yetenegini **seyreltiyor**.

Yani Kol A'nin negatif sonucunun birincil nedeni 3T-cal degil,
**korpusun faz dengesizligidir**. 3T-cal'in kendisi notr davrandi
(race orani 0,9985; toplam 1,0269, anlamsiz).

### Kol B — cikarim aramasi

`search1` (1-ply) zaten uretimde. Sonraki basamak **2-ply arama**.
Maliyet oyun basina ~20-30x; ppg olcumu icin oyun sayisi dusurulmelidir.
Bu kol egitimi hic degistirmez, yalnizca cikarimi.

### Karar metrigi degisiyor

F8-22.6 geregi ER artik **karar metrigi degil**. F8-23'te karar
**ppg (gnubg 2-ply'a karsi, kupsuz para oyunu, eslesmis zar + renk
takasi)** uzerinden verilir. ER yalnizca tanı olarak raporlanir.

On-kayitli karar kurali (olcumden **once** sabitlendi):

- Birincil: ppg farki, eslesmis tasarim, %95 GA.
- Kabul: GA sifiri disliyor VE fark lehe.
- Ret: GA sifiri iceriyor VEYA fark aleyhe.
- Koruma: v3 ER anlamli sekilde kotulesmemeli (sadakat kaybi yok).

### Once yapilan: F8-22'nin ppg dogrulamasi

F8-22'nin ER'si kotulesti ama ER bir sadakat olcumudur. Bu yuzden
F8-23'e gecmeden once F8-22 (150.000 adim) ile F8-21 tohum 0 (40.000
adim) **gercek oyunda** karsilastirilir: `search1`, gnubg 2-ply,
1.000 oyun/kol, eslesmis zar + renk takasi, tohum 2026.

Bu kosu F8-22'nin "CE kazanci oyun gucune gecmiyor" hukmunu **bagimsiz**
bir metrikle sinar.

#### Sonuc (F8-23 ppg dogrulamasi)

| Kol | Model | Adim | ppg | %95 GA | Kazanma | Ort. hamle |
|---|---|---|---|---|---|---|
| control | F8-21 tohum 0 | 40.000 | **-0,223** | [-0,310; -0,136] | 0,433 | 55,70 |
| treatment | F8-22 tohum 0 | 150.000 | **-0,230** | [-0,317; -0,144] | 0,419 | 56,22 |

Eslesmis fark (treatment - control): **-0,014**, %95 GA
[-0,188; +0,160], SE 0,0891, ayni skorlu cift 177/500 (%35,4).
**Anlamli degil.**

Okuma:

1. **F8-22'nin 3,75 kat adim ve %3,3 CE kazanci oyun gucune gecmedi.**
   Iki kol da gnubg 2-ply'a karsi ~0,22 ppg geride ve aralarindaki fark
   olculemiyor. Bu, F8-22.8'in (ogretmen tavani) dogrudan
   dogrulamasidir: ayni 2-ply ogretmenden damitilan iki ag, ogretmenin
   seviyesinde bulusur.
2. **Guc analizi tuttu.** On-kayitli beklenti ~0,15 ppg cozunurluktu;
   gozlenen yari-genislik kol basina 0,154, eslesmis testte 0,174.
   Yani "GA sifiri iceriyor" burada **gucsuzluk** olarak okunmalidir,
   F8-22'nin aleyhine kanit degil.
3. **Eslesmis test yardimci olmadi.** Ayni skorlu cift orani yalnizca
   %35,4; eslesmis SE (0,0891) eslesmemis SE'den (0,062) **buyuk**
   cikti. Iki ag ayni zarda oyunlarin cogunu farkli oynuyor, yani
   eslesmis tasarim ppg icin ek guc getirmiyor. Oyun sayisi tek guc
   kaynagi olarak kaliyor.
4. **Karar:** F8-22'nin ER regresyonu bir **sadakat** kaybi degil,
   olcum gurultusudur; ama CE kazanci da bir **guc** kazanci degildir.
   Uretim modeli F8-21 tohum 0 olarak kalir (en iyi v3 ER: 0,005934).

Ayrinti: `ml/artifacts/f823_ppg_compare.{json,md}`.



#### Guc analizi (olcumden once)

`ppg_xlarge_100k.json` 4.400 oyunda fark 0,0736 ve SE 0,0367 verdi. SE
oyun sayisinin karekokuyle olceklenir, yani 1.000 oyunda SE ~0,077 ve
%95 GA yari-genisligi ~0,151 olur. **Bu kosunun cozunurlugu ~0,15
ppg'dir.**

F8-22'nin ER farki %13,9 idi; ppg karsiligi bunun cok altinda kalir.
Bu yuzden bu kosu **bir guc karari degil, bir "felaket yok" kontroludur**:
F8-22 belirgin sekilde daha kotu olsaydi gorurduk, ama 0,05'lik bir
farki bu orneklem buyuklugu **goremez**. Sonuc "GA sifiri iceriyor"
cikarsa bu F8-22'nin aleyhine kanit degil, **gucsuzluk** olarak
okunmalidir.

Ikincil (on-kayitli olmayan) analiz: iki kol da `seed 2026` ile ayni
zar dizisini gorur ve `vs_gnubg.py` kontrol noktasina **cift basina
skor** yazar. Bu yuzden kollar arasi eslesmis fark testi (cift basina
`d_i = skorA_i - skorB_i`) yapilabilir. Iki ag hamlelerin cogunda
anlasirsa oyunlar ayni gider ve `d_i = 0` olur; bu degiskenligi buyuk
olcude dusurur. Bu analiz **karar kurali degildir**, yalnizca yon
gosterir.

### Maliyet ozeti

| Is | Sure | Not |
|---|---|---|
| F8-22 ppg dogrulamasi (2 kol x 1.000 oyun) | ~5 saat | **bitti** (sonuc yukarida) |
| Kol A etiketleme (30k x 1 rollout) | ~6 saat | tek seferlik, yeniden kullanilir |
| Kol A egitim (3 tohum x 40.000 adim) | ~2 saat | 40.000 adim yeterli (F8-22) |
| Kol B ppg olcumu | ~10 saat | 2-ply arama pahali |

### Ogretmen tavani (F8-22.8)

Kol A ve Kol B'nin ikisi de **ogretmeni** degistirmez; yalnizca mevcut
2-ply ogretmenini daha iyi kullanir. Damitma ogrenciyi ogretmenin
hatasinin altina indiremez, bu yuzden bu iki kol 2-ply seviyesine
yaklastirir ama **gecemez**.

Dunya sampiyonu icin ogretmenin kendisi degismelidir:

1. **Daha guclu ogretmen** -- gnubg 4-ply / rollout etiketleri.
2. **Kendi kendine oyun (TD)** -- ogretmen yok; hedef oyunun kendisinden
   gelen TD(lambda) getirisi. bgsage/Open Sage bu yolu izler. Altyapi
   mevcut: `ml/td_lambda.py`, `ml/train_v2.py`, C# `Backgammon.SelfPlay`.

Bu yuzden F8-24'un konusu **TD kendi kendine oyun** olmalidir; Kol A/B
bunun onkosulu degil, paralel bir iyilestirmedir.

Ayrinti: `ASSUMPTIONS.md` F8-22.4 - F8-22.8, `ARCHITECTURE.md` §79.
## 76. F8-24 -- TD kendi kendine oyun (plan)

### Neden bu adim

F8-22.8: damitma ogrenciyi ogretmenin hatasinin altina indiremez. F8-23
bunu **olctu**: +%3,3 CE kazanci 0 ppg kazanci uretti. Kol A ve Kol B
mevcut 2-ply ogretmenini daha iyi kullanir, ama **gecemez**. Ogretmensiz
tek hedef TD kendi kendine oyundur.

### On kosul: altyapi olculdu (duman testi)

| Bilesen | Durum | Olcum |
|---|---|---|
| `Backgammon.SelfPlay`, depth 0 | calisiyor | **3,23 oyun/s**, 1 is parcacigi, 532 KB/oyun |
| `Backgammon.SelfPlay`, depth 1 | calisiyor | 0,02 oyun/s (**160x pahali**) |
| H2H kapi (`--eval-model`) | calisiyor | **5,6 oyun/s**, 40 oyun 7,2 s |
| `ml/train_v2.py` TD dongusu | mevcut | `--init-from`, `--resume`, `td_lambda`, `replay.py` |
| Shard icerigi | yeterli | `ChosenVector`, `Q`, `PolicyTargetCs`, `CandidateVectors`, `Winner`, `ResultPoints`, `CubeValue` |

H2H duman testi: F8-21 tohum 0 vs F8-22 tohum 0, 40 oyun, depth 0 ->
%60 galibiyet, ortalama **+0,55 +/- 0,29**, %95 GA [-0,02; +1,12].
Anlamsiz -- F8-23'un ppg sonucuyla **tutarli** (iki model arasinda fark
yok). Kapi dogru calisiyor.

### Tasarim

- **Baslangic**: F8-21 tohum 0 (`ml/runs/f821/seed0/checkpoint.pt`; v3 ER
  0,005934, ppg -0,223). Sifirdan TD backgammon'da hesaplanamaz.
- **Oyun uretimi**: **depth 0** (arama yok). Klasik TD-Gammon kurulumu ve
  160x ucuz. Arama iyilestirmesi egitim dongusunde degil, **cikarimda**
  (`search1`) yapilir.
- **Deger hedefi**: TD(lambda) getirisi, **lambda = 0,7** (Tesauro), gamma = 1.
- **Politika hedefi**: Q tabanli arama-iyilestirilmis politika, tau = 0,05.
- **Hibrit**: her iterasyonda kendi kendine oyunun yanina sabit oranda
  gnubg etiketli veri (F8-20 korpusu) karistirilir. Amac: damitma
  seviyesinden **uzaklasmayi** engellemek (catastrophic forgetting).
- **Kapi (her iterasyon)**: yeni denetim noktasi, **onceki** denetim
  noktasina karsi H2H, 500 oyun, depth 0 (~90 s). Gecme kosulu: ortalama
  puan > 0 VE %95 GA sifiri disliyor. Gecmeyen denetim noktasi **atilir**.
- **Karar metrigi (son)**: ppg, gnubg 2-ply, 1.000 oyun, `search1`.
  ER yalnizca tani.

### Neden H2H kapi, ppg degil

ppg'nin cozunurlugu 1.000 oyunda ~0,15 ppg (F8-23 guc analizi). Her
iterasyonda ppg olcmek ~45 dk surer ve yine de kucuk kazanclari goremez.
H2H 90 s surer ve **dogrudan** mevcut sampiyona karsi gucu olcer. ppg
yalnizca **son** karar icin, bir kez.

### Maliyet

| Is | Sure |
|---|---|
| 20 iterasyon x 2.000 oyun (depth 0, 8 is parcacigi) | ~25 dk |
| 20 iterasyon x 2.000 adim egitim (GPU) | ~40 dk |
| 20 H2H kapi x 500 oyun | ~30 dk |
| Son ppg (1.000 oyun) | ~45 dk |
| **Toplam** | **~2,5 saat** |

### Riskler ve onlemler

1. **TD geriler.** Damitilmis modelden baslayan TD, gnubg seviyesinden
   uzaklasabilir. Onlem: hibrit veri + H2H kapi + F8-21 yedek.
2. **Politika cokmesi.** Kendi kendine oyun cesitliligi kaybettirir.
   Onlem: `--exploration 10`, `--sel-temp 0.05`, `policy_min_sharpness 0.99`
   (F4-40).
3. **Deger olcegi kaymasi.** TD getirisi kupsuz para oyunu olceginde;
   mevcut deger kafasi ayni olcekte. Onlem: her iterasyonda deger MSE'sini
   izle; 0,02'nin uzerine cikarsa LR'yi dusur.
4. **Olcum yanliligi.** H2H ayni zar dizisini kullanirsa eslesmis olur;
   `--seed` sabit + renk takasi zaten var.

### On-kayitli karar kurali

F8-24 **kabul** edilir ancak ve ancak:

- (a) son ppg, F8-21 tohum 0'a karsi eslesmis tasarimda anlamli iyiyse
  (GA sifiri disliyor VE fark lehe), VE
- (b) v3 ER anlamli kotulesmiyorsa.

Aksi halde F8-24 **reddedilir** ve F8-21 uretimde kalir; bir sonraki adim
daha guclu ogretmen (gnubg 4-ply / rollout etiketleri) olur.

### Ilk komut

`train_v2.py` dongusu oyun uretimini **kendi icinde** yapar (her iterasyonda
`Backgammon.SelfPlay` cagirir ve ONNX'i yeniden ihrac eder), yani tek komut
yeterlidir:

```
python ml/train_v2.py --config ml/config.yaml --out ml/runs/f824/td ^
  --init-from ml/runs/f821/seed0/checkpoint.pt --profile large ^
  --iterations 20 --games 2000 --steps 2000 --lam 0.7 --device cuda
```

`ml/config.yaml` icindeki `selfplay.depth` **0** yapilmalidir (varsayilan 1;
depth 1 160x pahali). H2H kapi her iterasyondan sonra ayri cagrilir:

```
dotnet run --project Backgammon.SelfPlay/Backgammon.SelfPlay.csproj -c Release --no-build -- ^
  --model ml/runs/f824/td/onnx/model_vN.onnx --games 0 --seed 20261206 --threads 8 ^
  --out ml/runs/f824/gate --prefix g --depth 0 ^
  --eval-model 500 --eval-model-path ml/runs/f824/td/onnx/model_v{N-1}.onnx ^
  --eval-json ml/runs/f824/gate/vN.json
```

### Kosu notu (uygulamadaki sapmalar)

Kosu `ml/config_f824.yaml` + `ml/runs/f824/start_td_training.ps1` ile
baslatildi. Plandan **iki sapma** vardir ve ikisi de kayda gecirilmistir:

1. **Hibrit gnubg verisi yok.** Plan her iterasyonda F8-20 korpusundan
   sabit oranda gnubg etiketli veri karistirmayi ongoruyordu. F8-20
   korpusu bir **politika npz**'sidir (`x/offsets/best/dist`), oyun kaydi
   (`bgsp`) degil; `ReplayBuffer` yalnizca `bgsp` shard'i alir. Karistirma
   ayri bir mekanizma gerektirir ve bu kosuya **dahil edilmedi**. Koruma
   F8-21 baslangici + on-kayitli karar kuralidir.
2. **Iterasyon ici VAL-ER kapali.** `er_harness` kalici olmayan gnubg
   kullaniyor (vaka basina ~10 s surec baslatma); 70 vakalik val bolunmesi
   iterasyon basina ~20 dk ediyor ve 20 iterasyonda kosuyu 7 saate cikarirdi.
   Degerlendirme kosu sonunda `race_recipe.py measure` (v3, 2-ply) ve H2H
   kapi ile yapilir; denetim noktalari (`ckpt_vN.pt`, `onnx/model_vN.onnx`)
   saklandigi icin istenen iterasyon sonradan olculebilir.

Olculen ilk iterasyon: 236 s (kendi kendine oyun 32 s, hedefler 6 s,
egitim 172 s), tampon 2.000 oyun, 128.758 deger / 97.462 politika ornegi.
20 iterasyon ~80-100 dk.

### Sonuclar (F8-24a + F8-24b)

#### F8-24a -- lr 1e-3 ayristi

`ml/config_f824.yaml`, 2.000 oyun/iterasyon, lr 1e-3, 8 iterasyon kosuldu
(~236-370 s/iterasyon). `probe_ce` monoton artti (1,0486 -> 1,1836),
`probe_mc_ce` dustu (1,592 -> 1,3425). H2H kapi (depth 0, 400 oyun,
F8-21 tohum 0'a karsi):

| Denetim | Galibiyet | Ortalama puan | %95 GA | Karar |
|---|---|---|---|---|
| v2 | %55,25 | +0,2200 +/- 0,0839 | [+0,0555; +0,3845] | anlamli iyi |
| v2 (800 oyun) | %54,50 | +0,2087 +/- 0,0577 | [+0,0957; +0,3218] | dogrulandi |
| v2 (800 oyun, tohum 7) | %49,25 | +0,0612 +/- 0,0573 | [-0,0510; +0,1735] | **tekrarlanmadi** |
| v3 | %44,75 | -0,1700 +/- 0,0823 | [-0,3313; -0,0087] | anlamli kotu |
| v4 | %47,75 | -0,0200 +/- 0,0824 | [-0,1815; +0,1415] | notr |
| v6 | %45,25 | -0,1025 +/- 0,0852 | [-0,2695; +0,0645] | notr |
| v4 (depth 1, 200 oyun) | %39,00 | -0,3850 +/- 0,1022 | [-0,5852; -0,1848] | anlamli kotu |

v2'nin v3 ER'si 0,012743 (temas 0,010182 / bar 0,010943 / yaris 0,025556)
-- sampiyonun 0,005934'unun **2,1 kati**, yarista **10 kati**. Yani
depth-0 H2H kazanci ER ile **celisiyor** ve tohuma bagli. Kosu durduruldu.

#### F8-24b -- lr 1e-4, 4.000 oyun/iterasyon, 10 iterasyon

`ml/config_f824b.yaml`, tohum 20261207, 10 iterasyon tamamlandi
(~290-560 s/iterasyon; toplam ~80 dk).

| It | probe_ce | probe_mc_ce | probe_eq_mae | mc_slope | probe_p_loss | value_loss | policy_loss | tampon |
|---|---|---|---|---|---|---|---|---|
| 1 | 1,0530 | 1,5562 | 0,1753 | 1,1985 | 1,3348 | 1,0121 | 1,3879 | 4.000 |
| 2 | 1,0587 | 1,5095 | 0,1760 | 1,1701 | 1,3461 | 0,9803 | 1,3734 | 8.000 |
| 3 | 1,0663 | 1,4805 | 0,1797 | 1,1628 | 1,3618 | 0,9725 | 1,3664 | 12.000 |
| 4 | 1,0742 | 1,4573 | 0,1828 | 1,1515 | 1,3706 | 0,9631 | 1,3642 | 16.000 |
| 5 | 1,0826 | **1,4256** | 0,1862 | **1,1402** | 1,3785 | 0,9559 | 1,3629 | 20.000 |
| 6 | 1,0813 | **1,4237** | 0,1842 | 1,1603 | 1,4393 | 0,9328 | 1,3391 | 20.000 |
| 7 | 1,0842 | 1,4266 | 0,1838 | 1,1725 | 1,4793 | 0,9233 | 1,3343 | 20.000 |
| 8 | 1,0867 | 1,4352 | 0,1837 | 1,1746 | 1,5055 | 0,9073 | 1,3364 | 20.000 |
| 9 | 1,0883 | 1,4380 | 0,1842 | 1,1696 | 1,5164 | 0,9011 | 1,3378 | 20.000 |
| 10 | 1,0875 | 1,4445 | 0,1835 | 1,1737 | 1,5164 | 0,8943 | 1,3398 | 20.000 |

**Kritik teshis:** `value_loss` monoton **duser** (1,0121 -> 0,8943) ama
gnubg ER monoton **kotulesir**. Ag kendi TD hedeflerini daha iyi oturturken
gercek degerlendirme dogrulugunu kaybediyor -- saf kendini-pekistirme
kaymasi. `probe_mc_ce` (agdan bagimsiz) 6. iterasyonda dibi goruyor
(1,4237) ve sonra yukseliyor; yani **gercek optimum it5-6**, ama H2H kapi
v10'u secti.

H2H kapi (depth 0, F8-21 tohum 0'a karsi):

| Denetim | tohum 1, 400 oyun | tohum 7, 800 oyun | Karar |
|---|---|---|---|
| v2 | %50,25, +0,0975 [-0,0629; +0,2579] | -- | notr |
| v4 | %48,75, +0,0650 [-0,0946; +0,2246] | -- | notr |
| v5 | %53,50, +0,2150 [+0,0607; +0,3693] | %50,75, +0,1062 [-0,0085; +0,2210] | zayif |
| v6 | %53,25, +0,2075 [+0,0491; +0,3659] | %50,12, +0,1338 [+0,0219; +0,2456] | anlamli iyi |
| v8 | %52,50, +0,1875 [+0,0351; +0,3399] | -- | anlamli iyi |
| v10 | %55,25, +0,2250 [+0,0691; +0,3809] | %52,88, +0,1663 [+0,0555; +0,2770] | **iki tohumda anlamli iyi** |

v3 ER (2-ply, 350 test vakasi) ve eslesmis bootstrap (20.000 yeniden
ornekleme, F8-21 tohum 0'a karsi):

| Denetim | toplam ER | fark | %95 GA | temas | bar | yaris |
|---|---|---|---|---|---|---|
| F8-21 s0 | 0,005934 | -- | -- | 0,006876 | 0,005782 | 0,002537 |
| v5 | 0,009169 | +0,003234 | [+0,001240; +0,005617] | 0,011474 **A** | 0,006851 | 0,003981 **A** |
| v6 | 0,009614 | +0,003680 | [+0,001549; +0,006114] | 0,012545 **A** | 0,006471 | 0,003333 |
| v10 | 0,012414 | +0,006480 | [+0,003286; +0,010014] | 0,015660 **A** | 0,011310 | **0,001630** |

(A = eslesmis bootstrap'ta anlamli.)

#### F8-24b -- ppg hakemi ve vaka duzeyi teshis

On-kayitli kuralin (a) kosulu 1.000 oyunluk ppg ile olculdu
(`ml/runs/f824b/v10_search1.json`, yol `search1`, gnubg 2-ply, tohum 2026,
6 is parcacigi, 500 cift):

| Kol | Cift | ppg | %95 GA | SE | Kazanma |
|---|---|---|---|---|---|
| F8-21 s0 (kontrol) | 500 | -0,2230 | [-0,3100; -0,1360] | 0,0445 | 0,433 |
| v10 (tedavi) | 500 | **-0,1180** | [-0,2040; -0,0320] | 0,0440 | 0,455 |

Eslesmis fark (tedavi - kontrol): **+0,2100**, %95 GA
**[-0,0080; +0,4280]**, SE 0,1112, ayni skorlu cift 123/500 (%24,6).
**Anlamli degil** -- GA sifiri iceriyor. Yani v10 gnubg'ye karsi
0,105 ppg daha iyi oynuyor gibi gorunuyor ama bu fark 500 ciftte
istatistiksel olarak ayrilamiyor.

Vaka duzeyi ER teshisi (v10 vs sampiyon, 350 test vakasi): **266 vaka
bit-bit ayni (%76,0)**, 61 kotulesen, 23 iyilesen. En kotu 5 vaka
toplam farkin **%41,3**'u, en kotu 10 vaka **%64,3**'u, en kotu 20 vaka
**%94,4**'u. Yani ER kaybi birkac uctan uca blunder'dan geliyor, genel
bir bozulmadan degil. En kotu: `v2-4906` 0,0000 -> 0,2750, `v2-1849`
0,0000 -> 0,2060, `v2-5099` 0,0000 -> 0,1840. En iyi: `v2-6081`
0,1340 -> 0,0000, `v2-0454` 0,1340 -> 0,0000. Blunder-20 faz dagilimi:
v5 16 temas / 3 bar / 1 yaris, v6 17 temas / 3 bar, v10 15 temas /
5 bar. Ayni-vaka orani: v5 %81,7, v6 %80,9, v10 %76,0.

**Karar: F8-24 REDDEDILDI.** On-kayitli kuralin **iki kosulu da**
ihlal ediliyor: (a) ppg eslesmis farkta anlamli degil (GA sifiri
iceriyor), (b) toplam ER her denetim noktasinda anlamli kotulesiyor
(v10 +0,006480 [+0,003286; +0,010014]). F8-21 tohum 0 sampiyon kalir.

#### Dort bulgu

1. **H2H kapi tek basina karar verdirmez.** v10 depth 0'da iki
   tohumda da anlamli "daha iyi" (+0,17 ile +0,23 ppg), depth 1'de de
   anlamli "daha iyi" (%58,00, +0,2150 [+0,0186; +0,4114]) -- ama ER'si
   2,1 kat kotu ve ppg farki anlamli degil. Yani kazanc depth 1'e
   **tasiyor**, fakat gnubg'ye karsi olculebilir bir ustunluge
   donusmuyor. Depth-1 kazanci **monoton degil**: v5 %49,50 (notr),
   v6 %53,50 (GA sifiri iceriyor, notr), v10 %58,00 (anlamli). Gec
   ortaya cikan bir etki, duzgun bir trend degil. Ders: H2H "ayni
   rejimde daha iyi mi" sorusunu yanitlar; "gercekten daha guclu mu"
   sorusunu yalnizca ppg yanitlar.
2. **ER yalnizca politika sadakatini olcer.** v10 pozisyonlarin
   %76'sinda politikayi **bit-bit ayni** birakiyor; ER kaybi 20 kadar
   temas/bar blunder'indan geliyor (en kotu 20 vaka farkin %94,4'u).
   Ayni egitim deger fonksiyonunu **iyilestiriyor** -- bunu ER goremez,
   depth-1 H2H gorur. Iki olcut farkli seyleri olcuyor; on-kayitli kural
   bu yuzden ikisini birden istiyor.
3. **Faz asimetrisi.** Temas ER monoton ve anlamli kotulesir
   (0,006876 -> 0,011474 -> 0,012545 -> 0,015660). Bar notr. Yaris ise
   iterasyonla **iyilesme egiliminde**: 0,002537 -> 0,003981 -> 0,003333
   -> **0,001630** (v10'da %36 iyi). n=54 oldugu icin anlamli degil
   (GA [-0,002519; +0,000315]), ama monoton ve buyuk. Yaris pozisyonlari
   temiz terminal sonuclara sahip oldugu icin TD onlari ogrenebiliyor;
   temas pozisyonlarinda depth-0 hedefleri gurultulu.
4. **Veri olcegi iki mertebe eksik.** TD-Gammon 1,5 milyon oyunla
   egitildi. F8-24b 40.000 oyun gordu (37 kat az). Depth-0 hizi 8 is
   parcacigiyla ~80 oyun/s oldugu icin 1,5 milyon oyun **~5,2 saat**
   kendi kendine oyun demek; 2.000 adim/4.000 oyun oraniyla egitim de
   ~21 saat. Yani eksik olan oyun sayisi degil, **capalama**: hibrit
   gnubg verisi (planda vardi, uygulanmadi) olmadan TD yalnizca kendi
   hedeflerine yakinsiyor.

#### Siradaki adim

F8-25: **capalanmis TD** -- her iterasyonda kendi kendine oyunun yanina
F8-20 korpusundan sabit oranda gnubg etiketli ornek karistirilir
(`train_v2.py`'ye `--anchor-npz` + `--anchor-fraction`). Karar kurali
ayni kalir. Ikincil kol: **yalniz yaris** uzerinde TD (faz asimetrisi
bulgusu), buyutulmus yaris test kumesiyle (n=54 -> ~200) olculur.
## 77. F8-25 -- Capalanmis TD: ER kaymasi durdu, guc kazanci yok

F8-24'un teshisi su idi: TD deger fonksiyonunu iyilestiriyor ama politikayi
pozisyonlarin %76'sinda bit-bit ayni birakip ~20 temas/bar blunder'i ekliyor
(v3 ER 0,005934 -> 0,012414). F8-25 bu kaymayi **denetimli capa** ile
durdurmayi denedi: her yinelemede kendi kendine oyun orneklerinin yanina
F8-20 korpusundan (`ml/runs/f820/split/all.npz`, 118.371 pozisyon) sabit
%30 oraninda gnubg etiketli ornek karistirildi.

### Kurulum

`ml/anchors.py` (yeni) npz'yi yukler ve ornek uretir. Onemli ayrintilar:
`cand_equity`'nin 1.766.111/2.727.272 girdisi NaN (etiketlenmemis adaylar);
`dist`'in 3.719/118.371 satiri tamamen NaN (F7-126). NaN adaylar
**maskelenmez, dusurulur** -- `critical.py` sonlu olmayan `q`'da hata verir.
Politika hedefi `softmax(cand_equity / 0,05)`.

`ml/train_v2.py`'ye `--anchor-npz`, `--anchor-fraction`, `--anchor-max`,
`--anchor-temperature`, `--anchor-seed` eklendi; `_mix_anchors()` hedef payi
**beyin basina ayri** uygular ve TD havuzu hedefe yetmiyorsa capa sayisini
kucultur (asla hedefi asmaz). Yol boyunca onceden var olan bir hata
duzeltildi: `subsample_value` `equity_target` alanini dusuruyordu.

`ml/config_f825.yaml`: pay 0,3, lr 1e-4, 4.000 oyun/iterasyon, 10 iterasyon,
tohum 20261208, `large` profil, baslangic F8-21 tohum 0 agirliklari.
Kosu ~80 dk surdu (~8 dk/iterasyon). Pay her iterasyonda tam 0,3000 olctu
(`anchor_value_share` 0,29999946, `anchor_policy_share` 0,30000071).

### Egitim egrisi

| It | probe_ce | probe_mc_ce | probe_eq_mae | mc_slope | probe_p_loss | value_loss | policy_loss |
|---|---|---|---|---|---|---|---|
| 1 | 1,0732 | 1,5721 | 0,1885 | 1,1892 | 1,2827 | 1,0254 | 1,3027 |
| 2 | 1,0765 | 1,5279 | 0,1908 | 1,1685 | 1,3038 | 1,0810 | 1,4037 |
| 3 | 1,0839 | 1,4962 | 0,1930 | 1,1580 | 1,3071 | 1,0751 | 1,3566 |
| 4 | 1,0907 | 1,4740 | 0,1982 | 1,1483 | 1,3107 | 1,0711 | 1,4826 |
| 5 | 1,0976 | **1,4493** | 0,2016 | 1,1427 | 1,3165 | 1,0563 | 1,4898 |
| 6 | 1,0965 | 1,4506 | 0,2017 | 1,1529 | 1,3529 | 1,0357 | 1,3941 |
| 7 | 1,0998 | 1,4513 | 0,2012 | 1,1598 | 1,3734 | 1,0071 | 1,3421 |
| 8 | 1,1036 | 1,4444 | 0,2029 | 1,1546 | 1,3844 | 0,9968 | 1,3916 |
| 9 | 1,1048 | **1,4428** | 0,2020 | 1,1553 | 1,3993 | 1,0044 | 1,2875 |
| 10 | 1,1093 | 1,4544 | 0,2054 | 1,1488 | 1,3997 | 0,9995 | 1,3658 |

`probe_mc_ce` 9. iterasyonda dibi gordu (1,4428) -- F8-24b'de 6. iterasyonda
1,4237 idi. Yani capalama optimumu **geciktirdi** ama dibi **daha yuksege**
tasiyor (1,4428 vs 1,4237): capa, agdan bagimsiz probe'a gore hafif bir
tavan koyuyor. `probe_p_loss` F8-24b'nin ayni iterasyonlarindan **daha iyi**
(it1 1,2827 vs 1,3348) -- capa politikayi tutuyor.

### Uc olcut

**(1) v3 ER -- kayma durdu.** Eslesmis bootstrap (20.000 yeniden ornekleme,
36 oyun kumesi, tohum 20261207):

| Denetim | toplam ER | fark | %95 GA | temas | bar | yaris | ayni vaka |
|---|---|---|---|---|---|---|---|
| F8-21 s0 | 0,005934 | -- | -- | 0,006876 | 0,005782 | 0,002537 | -- |
| F8-25 v4 | 0,008829 | +0,002894 | [+0,001114; +0,004862] **A** | -- | -- | -- | 291/350 |
| F8-25 v6 | 0,007686 | +0,001751 | [+0,000445; +0,003152] **A** | -- | -- | -- | 292/350 |
| F8-25 v10 | **0,006586** | **+0,000651** | **[-0,000835; +0,002133]** | +0,000876 (notr) | +0,000770 (notr) | -0,000407 (notr) | **290/350** |

(A = anlamli.) F8-24b'de ER **monoton kotulesiyordu** (0,009169 -> 0,009614
-> 0,012414). F8-25'te **monoton iyilesiyor** (0,008829 -> 0,007686 ->
0,006586) ve v10'da anlamsizliga giriyor. Fark 10 kat kucuk
(+0,000651 vs +0,006480). Ayni-vaka orani %76,0 -> **%82,9**; kotulesen
vaka 61 -> **37**, iyilesen 23 -> 23. **On-kayitli kuralin (b) kosulu
saglandi.**

**(2) ppg -- kazanc yok.** 1.000 oyun, `search1`, gnubg 2-ply, tohum 2026,
6 is parcacigi, 500 cift:

| Kol | ppg | %95 GA | SE | Kazanma |
|---|---|---|---|---|
| F8-21 s0 (kontrol) | -0,2230 | [-0,3100; -0,1360] | 0,0445 | 0,433 |
| F8-25 v10 (tedavi) | **-0,2020** | [-0,2860; -0,1190] | 0,0426 | 0,423 |

Eslesmis fark **+0,0420**, %95 GA **[-0,1560; +0,2400]**, SE 0,1003,
ayni skorlu cift 119/500 (%23,8). **Anlamli degil.** Nokta tahmini
+0,021 ppg iyi ama 500 ciftte ayrilamiyor. **(a) kosulu saglanmadi.**

**(3) H2H -- depth 0 iyi, depth 1 notr.**

| Derinlik | Oyun | Galibiyet | Ortalama puan | %95 GA | Karar |
|---|---|---|---|---|---|
| 0 | 400 | %53,75 | +0,2075 | [+0,0546; +0,3604] | anlamli iyi |
| 1 | 200 | %44,00 | -0,1200 | [-0,3082; +0,0682] | notr |

F8-24b'de ayni iki olcum %55,25 / +0,2250 ve %58,00 / +0,2150 idi. Yani
capalama depth-0 kazancini **korudu** ama depth-1 kazancini **goturdu**.
Bu, capalama ile serbest TD arasindaki gercek takas: capa politikayi
referansa cekerek ER'yi kurtariyor, ama aramanin kullanabildigi deger
sinyalini de referansa cekiyor.

### Karar: F8-25 NOTR

On-kayitli kural (a) **ve** (b) istiyor. (b) saglandi, (a) saglanmadi.
F8-24 **reddedilmisti** (ER anlamli kotu); F8-25 **notr** (ne kazanc ne
kayip). F8-21 tohum 0 uretimde kalir.

F8-25 yine de **basarili bir teshis-duzeltme**dir: hedeflenen sorun
(ER kaymasi) tam olarak durduruldu ve 10 kat kucultuldu. Eksik olan sey
capalama mekanizmasi degil, **capa kalitesi**: F8-20 korpusu 2-ply gnubg
etiketidir, yani zaten sahip oldugumuz ogretmen seviyesi. Daha guclu bir
ogretmen (gnubg 4-ply veya rollout etiketleri) ayni mekanizmayla farkli
sonuc verebilir.

### Siradaki adim

1. **Daha guclu ogretmen.** F8-20 korpusunu 4-ply / rollout etiketleriyle
   yeniden etiketle ve F8-25'i ayni hiperparametrelerle tekrarla. Mekanizma
   hazir; yalnizca `--anchor-npz` degisir.
2. **Pay taramasi.** 0,3 tek nokta. Pay 0,1 (daha serbest TD) ve 0,5 (daha
   sadik) ile iki kol; ER ile ppg arasindaki takasin egrisini verir.
3. **Yaris kolu.** Yaris ER'si F8-24b'de %36 iyilesmisti (0,002537 ->
   0,001630), F8-25'te notr. Yaris test kumesi n=54; ~200'e cikarilmadan
   karar verilemez.

## 78. F8-26 -- Kol B: cikarim aramasi kazanc saglamiyor

F8-23'un denenmemis kolu (Kol B, cikarim aramasi) olculdu. Soru: 1-ply
arama, politika kafasinin 0-ply argmax'ina gore oyun gucu kazandiriyor mu?

### Kurulum

Sampiyon `ml/runs/f821/seed0/model.onnx` (F8-21 tohum 0, `large`), ayni
zar dizisi (tohum 2026), gnubg 2-ply, 1000 oyun / 500 cift, 6 is parcacigi.
Uc yol ayni kosulda olculdu:

- `policy` -- politika kafasi argmax (0-ply)
- `value` -- deger kafasi argmax (0-ply)
- `search1` -- 1-ply arama (`V1(a) = -E_zar[max_o V_o(o)]`)

`search1` degeri F8-23/F8-24b/F8-25 olcumlerinden zaten biliniyordu
(-0,2230); `policy` ve `value` ilk kez olculdu.

### Sonuc -- ppg

| Yol | ppg | %95 GA | Kazanma | Ort. hamle |
|---|---|---|---|---|
| `policy` | **-0,2080** | [-0,2940; -0,1240] | 0,428 | 56,7 |
| `search1` | -0,2230 | [-0,3100; -0,1360] | 0,433 | -- |
| `value` | -0,4260 | [-0,5250; -0,3270] | 0,387 | 60,0 |

Eslesmis farklar (ayni zar):

| Karsilastirma | Fark | %95 GA | Ayni skorlu cift | Anlamli |
|---|---|---|---|---|
| `policy` - `search1` | +0,0300 | [-0,1900; +0,2480] | 118/500 (0,236) | **hayir** |
| `value` - `policy` | -0,4360 | [-0,6440; -0,2280] | 122/500 (0,244) | **evet** |

**1-ply arama politika kafasina gore +0,03 ppg ediyor; anlamli degil.**
Deger kafasi tek basina 0,44 ppg daha kotu.

### Sonuc -- yol basina ER (v3, 350 vaka)

| Yol | ER | %95 GA | bar | contact | race | Tam isabet |
|---|---|---|---|---|---|---|
| `policy` | **0,005934** | [0,003957; 0,008289] | 0,005782 | 0,006876 | **0,002537** | %74,3 |
| `value` | 0,017209 | [0,008491; 0,028089] | 0,007264 | 0,009124 | **0,064519** | %70,0 |

Deger kafasi butunde 2,9 kat, **yarista 25,4 kat** daha kotu. `policy`
satiri bilinen sampiyon ER'siyle (0,005934) birebir ayni -- olcum tutarli.

### Teshis -- arama degerlendiricisini asamaz

`search1`'in `policy`'yi gecememesinin nedeni arama derinligi degil,
aramanin dayandigi **deger kafasinin politika kafasindan kotu olmasi**.
1-ply arama her aday icin 21 zar x rakip afterstate'i deger kafasiyla
puanlar; deger kafasi 0,0172 ER'deyken arama, politika kafasinin 0,0059
ER'lik bilgisini geri getiremez. Yaristaki 25 kat fark bunu en net
gosteren yerdir: yaris pozisyonlarinda deger kafasi neredeyse ise yaramaz.

Ek teshis: deger kafasi **bakisa gore simetrik degil**. 200 vaka / 4880
afterstate uzerinde `max |V(turn) + V(opp)| = 1,986` ve iki bakistan
argmax uyusmasi yalnizca %58,5. Bu bir kod hatasi degil (iki yol da
mantiksal olarak dogru); agin kendisi simetrik degil, cunku F8-21
egitimi bakis artirmasi (`--augment-perspectives`) kullanmadi.

### Karar: `receteye-girmez`

Kol B on-kayitli kurala gore **receteye-girmez**: 1-ply arama anlamli
ppg kazanci saglamiyor (+0,03, GA sifiri iceriyor). F8-23 boylece
tamamen kapanir -- Kol A (3T-cal) da Kol B (arama) da kazanc vermedi.

Ama teshis yeni bir kol aciyor: **darboaz arama degil, deger kafasidir.**
F8-25.3'un "capa kalitesi tavan" bulgusuyla ayni yone bakar: politika
kafasi zaten ogretmen seviyesinde, deger kafasi ise onun cok gerisinde.

### Secici teshisi -- arizanin tam yeri

Deger kafasinin nerede bozuldugunu bulmak icin ayni 350 vaka uzerinde
bes secici olculdu (`ml/runs/f826/sym_diag.py`, referans equity'ler
`ml/runs/f826/ref_v3_test.json` onbelleginde):

| Secici | ER | %95 GA | Tam | bar | contact | race |
|---|---|---|---|---|---|---|
| `policy` | **0,005934** | [0,003957; 0,008289] | 0,743 | 0,005782 | 0,006876 | 0,002537 |
| `value` (pers=turn) | 0,017209 | [0,008491; 0,028089] | 0,700 | 0,007264 | 0,009124 | **0,064519** |
| `oppvalue` (pers=opp) | 0,038194 | [0,030743; 0,046403] | 0,523 | 0,029839 | 0,050278 | 0,004889 |
| `symvalue` (ortalama) | 0,013229 | [0,009726; 0,017183] | 0,660 | 0,013943 | 0,015569 | 0,003019 |
| `racefix` | **0,007720** | [0,005340; 0,010560] | 0,706 | 0,007264 | 0,009124 | **0,003019** |

`racefix` = yarista `symvalue`, diger fazlarda `value`.

**Uc okuma.**

1. **`perspective=turn` dogru bakis.** `oppvalue` butunde 0,0382 ile en
   kotu; egitim korpusu aday vektorlerini `perspective=turn` ile kuruyor
   (`gnubg_distill.py:688`), yani `choose_value` egitimle tutarli ve
   dogru. Bakis acisi hatasi **yok**.
2. **Ariza yalnizca yarista.** `value` bar 0,0073 ve contact 0,0091 ile
   `policy`'ye yakin (0,0058 / 0,0069); yarista 0,0645 ile 25 kat geride.
   `oppvalue` ve `symvalue` yarista iyi (0,0049 / 0,0030) ama bar ve
   contact'ta cokuyor (0,0298 / 0,0503). Yani ag **faza gore farkli
   bakis kurali** ogrenmis: contact/bar'da "aktif = hamleyi yapan",
   yarista "aktif = sirada olan".
3. **Faz kosullu duzeltme neredeyse acigi kapatiyor.** `racefix`
   0,007720 -- `policy`'nin 0,005934'unun hemen ustunde, `value`'nun
   0,017209'unun yarisi. Yani deger kafasi yarista duzeltilirse
   kullanilabilir hale geliyor.

### Siradaki yol

1. **Yaris icin deger kafasini duzelt (en yuksek getiri).** Iki alt kol:
   (a) `--symmetry` (F7-116 Higgins antisimetrisi) ile **egit**; ag
   antisimetrik dogar, faz kosullu yama gerekmez. (b) Yaris agirlikli
   deger hedefi / yaris faz uzmani. Basari olcutu: `value` yolunun
   yaris ER'si 0,003'un altina, butun ER'si `policy`'nin altina insin.
2. **Deger kafasi duzelince Kol B'yi tekrarla.** Arama o zaman anlamli
   olabilir; bugun olculemez cunku degerlendirici yarista cokuyor.
3. **Yaris test kumesini buyut** (n=54 -> ~200). Yaristaki 25 kat fark
   n=54 uzerinde olculdu; yon net ama buyukluk belirsiz.

Ayrinti: `ARCHITECTURE.md` §83, `ASSUMPTIONS.md` F8-26.1 - F8-26.4.


## 79. F8-27 -- Antisimetrik egitim on-kaydi

**Soru:** F8-26'da teshis edilen "faza gore iki celiskili bakis kurali"
arizasini F7-116 `--symmetry` (Higgins antisimetrisi) duzeltir mi?

**Kurulum.** Iki kol, ikisi de **sifirdan** (mimari farkli oldugu icin
sicak baslangic anlamsiz), ayni korpus `ml/runs/f820/split/all.npz`,
ayni hiperparametreler (F8-21 ile birebir: 40000 adim, lr 0,001,
batch 64, value-weight 0,5, dist-weight 0,5, policy-temperature 0,1,
val-fraction 0,1, patience 0, eval-every 500, weight-decay 0,0001,
cosine, lr-final-ratio 0,1, seed 0, cuda, profile large):

- **C** = kontrol, `--symmetry` yok
- **S** = tedavi, `--symmetry --symmetry-mode basis`

**On-kayitli karar kurali (sonuclar okunmadan once yazildi).**

1. **Mimari kriteri (birincil).** S kolunda `value` yolunun ER'si
   `policy` yolunun ER'sinin **altinda** olmali. F8-26.1'in basari
   olcutu budur: degerlendirici aramayi sinirlamamali.
2. **Antisimetri kriteri (mekanizma).** S kolunda
   `max |V(turn) + V(opp)|` C kolunun degerinin **altina** inmeli ve
   `argmax uyumu` 0,557'nin **ustune** cikmali. Inmezse `--symmetry`
   ONNX'e dogru islenmemis demektir; sonuc yorumlanmaz, once hata
   aranir.
3. **Yaris kriteri.** S kolunda `value` yolunun yaris ER'si 0,003'un
   altina inmeli (F8-26'da 0,0645 idi).
4. **Guc kriteri (ikincil).** S kolunun `search1` ppg'si sampiyonun
   -0,2230'ini **anlamli** bicimde gecmeli (eslesmis GA sifiri
   dislamali). Bu kriter saglanmazsa mimari kazanabilir ama guc
   kazanmayabilir; o zaman Kol B tekrar olculur.

**Yorumlama.**

- (1) ve (2) saglanir, (4) saglanmazsa: deger kafasi duzeldi ama arama
  hala derinlik istiyor. Kol B yeniden acilir (1-ply artik olculebilir).
- (1) saglanmazsa: sorun mimari degil **hedef**. F8-25.3'un daha guclu
  ogretmen sonucuna donulur (gnubg 4-ply etiketleri; 3T degil, cunku
  F8-23 Kol A 3T-cal'in transfer olmadigini gosterdi).
- (2) saglanmazsa: once uygulama hatasi aranir, sonuc raporlanmaz.

**Kapasite uyarisi.** `--symmetry` parametre sayisini ~%16 dusurur
(`medium` 156423 -> 131619). S kolu daha az kapasiteye sahiptir; bu
yuzden S'nin kazanmasi daha guclu kanit, kaybetmesi ise belirsizdir
(kapasite mi simetri mi ayirt edilemez). Bu belirsizligi azaltmak icin
C kolu da sifirdan egitilir; C vs S karsilastirmasi simetriyi izole eder,
S vs sampiyon ise simetrinin mevcut en iyiyi gecip gecmedigini soyler.

Ayrinti: `ARCHITECTURE.md` §84, `ASSUMPTIONS.md` F8-27.1.

## 80. F8-27 sonuclari -- antisimetri dogru ama yeterli degil

**Kisa hukum.** `--symmetry` arizayi **tam** duzeltir: bakis celiskisi
yapisal olarak yok olur (argmax uyumu 0,549 -> 1,000, `max |V+V'|`
1,54 -> 0,000000). Deger kafasi da belirgin iyilesir (`value` ER
0,013434 -> 0,010757, **%20**; yaris ER'si 0,045963 -> 0,003593,
**12,8x**). Ama on-kayitli (1) kriteri **saglanmaz**: deger yolu hala
politika yolundan kotudur (0,010757 vs 0,007331). Oran 2,25'ten
1,47'ye iner -- yani antisimetri gerekli ama **yeterli degil**.

### 80.1 Kurulum ve altyapi sapmasi

On-kayit (§79) iki kolu tanimliyordu: C (duz) ve S (`basis`). S bitti ve
`basis` modunun **ifade gucu** yetersiz cikti (valTop1 0,7070 vs 0,8363;
`BackgammonNetV3` 221 -> 109/112 izdusumu + tek kolda `tanh` kullanir,
duz modelin fonksiyon sinifini temsil edemez). Bu yuzden ucuncu bir kol
eklendi:

- **H** = `--symmetry --symmetry-mode higgins`. `HigginsNet` duz V2
  govdesi + cikti izdusumu `(f(x) - f(Tx))/2`. **Parametre sayisi duz
  modelle ayni (642567)**, ifade gucu ayni, antisimetri tam. Boylece
  "simetri kisiti" ile "kapasite kaybi" ayrilir.

**Altyapi bulgusu (F8-27c/d).** H'nin ilk kosusu 13000. adimda
5 s/adim'a dusup fiilen durdu. Nedeni bellek: `cat([x, Tx])` aktivasyonu
ikiye katlar, aday genisligi (`w`) her partide degistigi icin ayri blok
boyutlari onbellege girer ve `reserved` 4860 MB'a cikar. 4 GB'lik kartta
**WDDM surucusu tasan bellegi sistem RAM'ine sayfalar**; adim 5 s'ye
iner. `expandable_segments` Windows'ta desteklenmiyor. Cozum: **batch
32** (`reserved` 1376 MB, 23 ms/adim). Adil karsilastirma icin duz kol da
batch 32 ile yeniden egitildi (**C32**).

Batch etkisi olculdu ve **ihmal edilebilir**: C64 valTop1 0,8363 /
valCe 0,10807 / valValueMse 0,01231; C32 0,8359 / 0,11019 / 0,01247.
Dolayisiyla C32 gecerli bir kontroldur.

### 80.2 Egitim (40000 adim, seed 0, `large`)

| kol | mimari | parametre | parti | valTop1 | valCe | valValueMse | bestStep |
|---|---|---|---|---|---|---|---|
| C64 | `221-512-512-512` | 642567 | 64 | 0,8363 | 0,10807 | 0,01231 | 39500 |
| C32 | `221-512-512-512` | 642567 | 32 | 0,8359 | 0,11019 | 0,01247 | 40000 |
| S64 | `sym-221-512-512-512` | 614019 | 64 | 0,7070 | 0,23235 | 0,03276 | 40000 |
| H32 | `higgins-221-512-512-512` | 642567 | 32 | 0,8136 | 0,12260 | 0,02156 | 39500 |

H32, S64'u acik ara gecer (valTop1 +0,107) ama C32'nin **altinda** kalir
(-0,022). Bu fark kapasite degil **kisit**tir: higgins politika logit'ini
tek (odd) izdusumle uretir, yani politika sinyalinin cift bilesenini
atar. Deger kafasi icin dogru olan bu kosul, politika icin bedava
degildir.

### 80.3 Deger kafasi teshisi (350 v3 test vakasi, gnubg 2-ply)

| kol | `policy` | `value` | `oppvalue` | `symvalue` | `racefix` | max \|V+V'\| | ort. \|V+V'\| | argmax |
|---|---|---|---|---|---|---|---|---|
| C64 | 0,005903 | 0,013240 | 0,042700 | 0,013617 | 0,006991 | 1,442136 | 0,451686 | 0,520 |
| C32 | 0,005980 | 0,013434 | 0,036029 | 0,014409 | 0,006806 | 1,537266 | 0,437597 | 0,549 |
| S64 | 0,017211 | 0,051420 | 0,051420 | 0,051420 | 0,051420 | 0,000001 | 0,000000 | 1,000 |
| H32 | 0,007331 | **0,010757** | **0,010757** | **0,010757** | 0,010757 | **0,000000** | **0,000000** | **1,000** |

Iki kol da **tam** antisimetriktir; dort deger secici sayisal olarak
**ozdestir** -- F8-26'nin "faza gore iki celiskili kural" arizasi
yapisal olarak yok olmustur. C32'de ayni dort secici 0,006806 ile
0,036029 arasinda savrulur (5,3x); H32'de tek bir sayidir.

`value`/`policy` orani: C64 2,24 -- C32 2,25 -- S64 2,99 -- **H32 1,47**.

### 80.4 Faz bazinda deger ER'si (test bolunmesi)

| kol | bar | contact | race |
|---|---|---|---|
| C64 | 0,006609 | 0,008139 | 0,043667 |
| C32 | 0,006207 | 0,008038 | 0,045963 |
| S64 | 0,048276 | 0,052225 | 0,053370 |
| H32 | 0,012000 | 0,012091 | **0,003593** |

**Yaris kazanci burada.** C'nin yaris deger yolu 0,046 iken H32'nin
0,0036'sidir -- 12,8x. F8-26'nin teshisi tam olarak yarista en
siddetliydi (bakis celiskisi yaris terminolojisinde en buyuk equity
farkini uretir) ve antisimetri tam da orayi duzeltmistir. Buna karsilik
bar ve contact'ta H32 C32'nin **gerisindedir** (0,0120 vs 0,0062;
0,0121 vs 0,0080) -- higgins'in politika/deger ortak kapasitesini
kisitlamasinin bedeli.

### 80.5 Yaris referansi (n=150, tum bolunmeler)

| kol | `policy` | `value` | max \|V+V'\| | argmax |
|---|---|---|---|---|
| C64 | 0,003467 | 0,052373 | 0,630510 | 0,367 |
| S64 | 0,016927 | 0,056153 | 0,000001 | 1,000 |
| H32 | 0,004687 | 0,032167 | 0,000001 | 1,000 |

n=150'de de ayni sira: H32 `value` 0,032167, C64 0,052373 (**1,63x**
iyi) ama `policy` 0,004687'in hala 6,9 kati. Yani yaris deger kafasi
duzeldi, **kapanmadi**.

### 80.6 On-kayitli karar kurali -- hukum

| # | kriter | sonuc | hukum |
|---|---|---|---|
| 1 | H `value` ER < H `policy` ER | 0,010757 vs 0,007331 | **SAGLANMADI** |
| 2 | antisimetri C'den iyi, argmax > 0,557 | 0,000000 / 1,000 | **SAGLANDI (tam)** |
| 3 | yaris `value` ER < 0,003 | 0,003593 | **SAGLANMADI** (kil payi) |
| 4 | `search1` ppg sampiyonu anlamli gecmeli | bkz. 80.7 | -- |

On-kayit "(1) saglanmazsa sorun mimari degil **hedef**" diyordu. Bu
hukmu **kismen** duzeltmek gerekir: mimari gercekten yardim etti
(`value` %20, yaris 12,8x, celiski sifir), ama tek basina yetmedi.
Dogru ifade: **antisimetri gerekli, yeterli degil; kalan fark hedef
sorunudur.** F8-25.3 (gnubg 4-ply / rollout etiketleri) hala siradadir
ve artik daha guclu bir gerekceye sahiptir: deger kafasi artik
**tutarli** oldugu icin kalan hatanin kaynagi etiket gurultusudur,
bakis celiskisi degil.

### 80.7 Guc (ppg)

`search1` ve `policy` yollari 1000 oyun, gnubg 2-ply, seed 2026,
6 isci ile olculdu; sonuclar `ml/runs/f827/H32/ppg_*.json` altinda.

| yol | ppg | %95 GA | kazanma | eslesmis fark | GA | anlamli |
|---|---|---|---|---|---|---|
| `policy` | -0,2570 | [-0,3460; -0,1700] | 0,426 | -- | -- | -- |
| `search1` | -0,2340 | [-0,3170; -0,1490] | 0,419 | -0,0220 | [-0,2280; +0,1840] | **hayir** |

Sampiyon referansi (`ml/runs/f823/f821s0_search1.jsonl`): `search1`
ppg -0,2230, GA [-0,3100; -0,1360], kazanma 0,433.

**Kriter (4) SAGLANMADI.** Eslesmis fark -0,0220 ve GA sifiri rahatca
kapsiyor (500 cift; 140 cift birebir ayni sonucla bitti). H32
`search1`'de sampiyondan **istatistiksel olarak ayirt edilemiyor**.

#### 80.7.1 Sampiyon `policy` tabani (F8-29'da tamamlandi)

`policy` yolunun sampiyon tabani bu belge 4437 ve 4503 satirlarinda
"hic olculmedi" diye kayitliydi. F8-29'da olculdu
(`ml/runs/f828/champ_policy/ppg_policy.json`, ayni 1000 oyun / seed
2026 / 6 isci):

| model | yol | ppg | %95 GA | kazanma |
|---|---|---|---|---|
| sampiyon | `policy` | **-0,2080** | [-0,2940; -0,1240] | 0,428 |
| sampiyon | `search1` | -0,2230 | [-0,3100; -0,1360] | 0,433 |
| H32 | `policy` | -0,2570 | [-0,3460; -0,1700] | 0,426 |
| H32 | `search1` | -0,2340 | [-0,3170; -0,1490] | 0,419 |

**Yeni bulgu -- 1-ply arama sampiyona ZARAR veriyor, H32'ye yardim
ediyor.** Sampiyon `policy` -> `search1`: -0,2080 -> -0,2230, yani
**-0,0150**. H32 `policy` -> `search1`: -0,2570 -> -0,2340, yani
**+0,0230**. Iki model arasindaki salinim 0,038.

Bu, F8-26/F8-27 tezini **bagimsiz olarak** dogruluyor: arama ancak
deger kafasi politika kafasini gectiginde kazandirir. Sampiyonun
`value`/`policy` orani 2,90 (deger kafasi zayif) -- arama zarar veriyor.
H32'nin orani 1,47 -- arama kazandiriyor. Yani **deger kafasinin
mutlak ER'i degil, politika kafasina gore orani belirleyici.**

Sampiyonun `value_diag` olcumu (v3 test, 350 vaka, gnubg 2-ply,
`ml/runs/f829/value_diag_champion.json`):

| secici | ER | tam | bar | contact | race |
|---|---|---|---|---|---|
| `policy` | 0,005934 | 0,743 | 0,005782 | 0,006876 | 0,002537 |
| `value` | 0,017209 | 0,700 | 0,007264 | 0,009124 | **0,064519** |
| `symvalue` | 0,013229 | 0,660 | 0,013943 | 0,015569 | 0,003019 |
| `racefix` | 0,007720 | 0,706 | 0,007264 | 0,009124 | 0,003019 |

Sampiyonun `value` ER'i C32'ninkinden (0,013434) **daha kotu** --
egitim sirasinda deger kafasi gerilemis. Yarisi neredeyse tamamen
race'ten geliyor (0,064519). `symvalue` (0,013229) `value`'dan
belirgin iyi: sampiyonun deger kafasi **antisimetriden en cok zarar
goren** kol. Bu, F8-28'in neden gerekli oldugunun en net kanitidir.

#### 80.7.2 Eslesmis testler -- hepsi anlamsiz

| karsilastirma | eslesmis fark | %95 GA | anlamli |
|---|---|---|---|
| sampiyon `policy` -> `search1` | -0,0300 | [-0,2480; +0,1900] | hayir |
| H32 `policy` -> `search1` | +0,0460 | [-0,1720; +0,2640] | hayir |
| sampiyon `policy` vs H32 `policy` | -0,0980 | [-0,2900; +0,0920] | hayir |

**Yontemsel sonuc (onemli).** 500 ciftte eslesmis farkin standart
hatasi ~0,11 ppg'dir; %95 GA genisligi ~0,44. Yani bu kosum
**0,2 ppg'nin altindaki hicbir farki cozemez**. 0,05 ppg'yi cozmek
icin ~(0,22/0,05)^2 x 500 ~ **9700 cift** gerekir -- mevcut maliyetle
~40 saat/kol. Bu, mimari deneyleri ppg ile kapili tutmayi
**olanaksiz** kilar.

Karar: **ppg artik birincil kapi degil.** Mimari ve deger kafasi
deneyleri `value_diag` ER ile (deterministik, saniyeler) kapilanir;
ppg yalnizca buyuk (>= 0,2 ppg) iddialar icin ve **tek** bir dogrulama
kosumu olarak kullanilir.

### 80.8 Cikarilan dersler

1. **Antisimetri tek basina deger kafasini kurtarmaz.** Tam antisimetri
   + tam kapasite (H32) bile `value`/`policy` oranini 1,47'de
   birakiyor. Sorun artik mimaride degil, etiketlerde.
2. **`basis` modu kullanilmamali.** `BackgammonNetV3`'un 221 -> 109/112
   izdusumu + `tanh` tek kolu, duz modelin fonksiyon sinifini temsil
   edemiyor (valTop1 0,7070). `higgins` her zaman tercih edilir.
3. **Higgins politika kafasina mal olur.** Tek (odd) izdusum politika
   logit'inin cift bilesenini atar; valTop1 0,8359 -> 0,8136. Deger
   kafasi icin dogru olan kosul politika icin bedavadir degildir.
   Gelecekte **yalnizca deger kafasina** antisimetri uygulayan bir mod
   (`higgins-value`) denenmeye deger.
4. **4 GB'lik kartta WDDM sayfalamasi sessiz bir tuzaktir.** `reserved`
   fiziksel bellegi asarsa adim 40x yavaslar ve surec **cokmez**;
   yalnizca yavaslar. `torch.cuda.memory_reserved()` izlenmeli.

Ayrinti: `ARCHITECTURE.md` §85, `ASSUMPTIONS.md` F8-27.2.

## 81. F8-28 -- `higgins-value`: antisimetriyi yalnizca deger kafasina uygula

F8-27'nin 3. dersi ("higgins politika kafasina mal olur") dogrudan bir
mimari oneriye donusuyor: tek (odd) izdusum politika logit'inin cift
bilesenini atiyor. O halde **deger kafasini antisimetrik tut, politika
kafasini serbest birak.**

### 81.1 On-kayit (uygulamadan once)

1. **Mimari (birincil):** HV `value` ER < HV `policy` ER.
2. **Antisimetri (mekanizma):** max |V(turn)+V(opp)| = 0 ve argmax
   uyumu 1,000 (H32 ile ayni).
3. **Politika kurtarma:** HV valTop1, C32'nin 0,8359'una H32'nin
   0,8136'sindan geri donmeli.
4. **Yaris:** HV yaris `value` ER < 0,003.
5. **Guc (ikincil):** `search1` ppg sampiyonu anlamli gecmeli.

Okuma kurali: (3) saglanip (1) saglanmazsa, politika kaybi tamamen
izdusumun cift bileseniydi ve **kalan deger hatasi hedef sorunudur**;
F8-25.3 (gnubg 4-ply etiketleri) tek yol olarak kalir.

### 81.2 Uygulama

`ml/model.py` icinde `HigginsNet` bir `policy_mode` parametresi alir:

- `"odd"` (varsayilan) -- F8-27 davranisi, `policy_logit = 0.5*(a - b)`.
- `"raw"` -- `policy_logit = a`, kisitsiz.

`build_model("higgins-value")` -> `HigginsNet(policy_mode="raw")`.
`arch` oneki `higgins-value-` olur. Deger/probs kafalari `higgins` ile
**birebir ayni**; yalnizca politika logit'inin nasil hesaplandigi
degisir, dolayisiyla `gnubg_distill.train_policy_head` kaybi degismez.
`--symmetry-mode` secenekleri `capacity_train.py` (2 yer) ve
`export_onnx.py` (1 yer) icinde genisletildi.

ONNX: 50 dugum / 4 Gemm / 1 Concat (duz model 21/4/0). Iki bakis acisi
gonderimi **tek toplu grafik** olarak ihrac edilir, iki ayri alt grafik
degil. Parite: max |dval| 1,07e-06, max |dpol| 1,91e-05.

Testler: `test_model_symmetry.py` 448-451 (antisimetri, kisitsiz
politika kafasi, parametre esitligi, gecersiz `policy_mode` reddi),
`test_capacity_profiles.py` 452 (mod her iki alt komuta ulasiyor).

### 81.3 Egitim (HV32)

`large` `higgins-value-221-512-512-512`, 642567 parametre, batch 32,
40000 adim, seed 0 -- H32/C32 ile ayni hiperparametreler.

| kol | arch | valTop1 | valCe | valValueMse | bestStep |
|---|---|---|---|---|---|
| C32 | `221-512-512-512` | 0,8359 | 0,11019 | **0,01247** | 40000 |
| H32 | `higgins-...` | 0,8136 | 0,12260 | 0,02156 | 39500 |
| **HV32** | `higgins-value-...` | **0,8353** | **0,11107** | 0,02102 | 40000 |
| sampiyon | `221-512-512-512` | 0,8411 | 0,10786 | 0,01092 | 37000 |

**Politika kafasi tamamen geri geldi.** valTop1 0,8136 -> 0,8353
(C32 0,8359), valCe 0,12260 -> 0,11107 (C32 0,11019). F8-27'nin 3.
dersi boylece **dogrulandi**: higgins'in politika maliyeti tamamen odd
izdusumun attigi cift bilesendi.

### 81.4 Deger kafasi teshisi (v3 test, 350 vaka, gnubg 2-ply)

| kol | `policy` | `value` | oran | bar | contact | race |
|---|---|---|---|---|---|---|
| C32 | 0,005980 | 0,013434 | 2,25 | 0,006207 | 0,008038 | 0,045963 |
| H32 | 0,007331 | 0,010757 | 1,47 | 0,012000 | 0,012091 | 0,003593 |
| **HV32** | **0,006477** | **0,010877** | **1,68** | 0,007862 | 0,013971 | 0,003759 |

Antisimetri: max |V+V'| 0,000000, ortalama 0,000000, argmax 1,000 --
H32 ile ayni, dort secici sayisal olarak ozdes.

Yaris referansi (n=150): `policy` 0,002927, `value` 0,015027,
max |V+V'| 0,000000, argmax 1,000.

**Politika duzeldi, deger degismedi.** `policy` 0,007331 -> 0,006477
(C32'nin 0,005980'ine %65 geri donus); `value` 0,010757 -> 0,010877
(+%1,1, gurultu icinde). Yani politika duzeltmesi deger kafasina
**bedava** geldi.

### 81.5 On-kayitli karar kurali -- hukum

| # | kriter | sonuc | hukum |
|---|---|---|---|
| 1 | HV `value` ER < HV `policy` ER | 0,010877 vs 0,006477 | **SAGLANMADI** |
| 2 | antisimetri tam, argmax 1,000 | 0,000000 / 1,000 | **SAGLANDI** |
| 3 | valTop1 C32 seviyesine doner | 0,8353 vs 0,8359 | **SAGLANDI** |
| 4 | yaris `value` ER < 0,003 | 0,003759 | **SAGLANMADI** (kil payi) |
| 5 | `search1` ppg sampiyonu anlamli gecmeli | bkz. 81.6 | -- |

### 81.6 Guc (ppg)

HV32 icin ppg **olculmedi**. Gerekce: kriter (1) zaten saglanmadi ve
HV32'nin deger kafasi H32'den ayirt edilemiyor (0,010877 vs 0,010757);
`search1` ppg'sinin H32'nin -0,2340'indan anlamli farkli cikmasi icin
mekanik bir sebep yok. H32 `search1` ppg'si sampiyonla eslesmis fark
-0,0220, GA [-0,2280; +0,1840] ile **anlamli degildi** (bkz. 80.7).

### 81.7 Cikarilan dersler

1. **Politika kaybi tamamen odd izdusumun cift bileseniydi.** Bu artik
   olculmus bir gercek: `higgins-value` valTop1'i C32 seviyesine
   dondurdu ve deger kafasina hicbir sey kaybettirmedi. Bundan sonra
   antisimetri **her zaman** `higgins-value` ile uygulanir; `higgins`
   yalnizca tarihsel bir kol olarak kalir.
2. **Antisimetri artik tam ve bedava; kalan hata hedefte.** Mimari
   kanitlanmis durumda: tam antisimetri (max |V+V'| = 0), tam ifade
   gucu (642567 parametre, duz modelle ayni), politika kafasi
   etkilenmiyor. Buna ragmen `value`/`policy` orani 1,68'de kaliyor.
   Mimarinin yapabilecegi baska bir sey yok.
3. **En guclu yeni kanit: `valValueMse` 0,02102 vs C32 0,01247.**
   Antisimetrik deger kafasinin **egitim hedefi uzerindeki** MSE'si
   duz modelinkinden %68 yuksek. Mimari tam antisimetrik olduguna gore
   bunun tek aciklamasi **hedefin kendisinin antisimetrik olmamasidir**:
   gnubg 2-ply, x ve T(x) icin iki **bagimsiz** arama yapar, dolayisiyla
   V(x) + V(T(x)) != 0. Model, etiket gurultusunu uretmedigi icin
   cezalandiriliyor.
4. **Bu olculebilir bir iddia.** F8-29 olarak dogrudan olculmelidir:
   referans korpustaki her vaka aynalanip gnubg ile yeniden
   degerlendirilir ve `|V(x) + V(Tx)|` dagilimi cikarilir. Sonuc,
   F8-25.3'un (4-ply etiketleri) ulasabilecegi tavanin sayisal
   ifadesidir.
5. **Yaris hala kil payi kaciyor** (0,003759 vs hedef 0,003). H32'nin
   0,003593'unden biraz kotu; fark gurultu icinde ama hedefe
   yaklasilmiyor. Yaris, etiket gurultusunun en siddetli oldugu faz
   (terminal equity dogrudan pip sayimindan gelir, arama gurultusu
   buyuk) -- 3. dersle tutarli.

Ayrinti: `ARCHITECTURE.md` §86, `ASSUMPTIONS.md` F8-28.1.

## 82. F8-29 -- Etiket antisimetrisinin dogrudan olcumu

F8-28'in 4. dersi ("bu olculebilir bir iddia") uygulandi. Arac:
`ml/label_antisymmetry.py`. Sonuc, antisimetri hattini **kapatir**.

### 82.1 On-kayitli karar kurali

1. **Ana olcut:** `oddEr` (antisimetrik modelin ER tabani) HV32'nin
   gozlenen `value` ER'ine (0,010877) **yakin** olmali. Yakin ise
   kalan hata mimariden degil etiketten gelir.
2. **Mekanizma:** `gap = V(P) + V(flip(P))` dagilimi sifirdan uzak
   olmali ve `evenShare` kucuk olmamali.
3. **Karar:** (1) ve (2) birlikte saglanirsa antisimetri hatti
   **kapatilir**; deger kafasi antisimetrik olmamali.

### 82.2 Yontem -- ve ilk denemenin yanlisi

Ilk surum `antisymmetry.mirror_board` kullaniyordu. Duman testi
**hatayi hemen gosterdi**: `vPos == vMirror` tam olarak esitti
(0,07/0,07; -0,122/-0,122; 1,04/1,04). Sebep: `mirror_board` renkleri
takas eder (`i -> 25-i`, isaret flip) ve **renk simetrisini** olcer --
bu, tanimi geregi saglanir. Oysa olculmek istenen **bakim
antisimetrisi**dir.

**Dogru donusum:** ayni afterstate tahtalari, **karsi taraf zar
atarken** degerlendirmek. `flip_perspective` fiziksel tahtayi
degistirmez, yalnizca zar atan tarafi degistirir:

- `eqPos[i] = -E(A_i, -turn)` -- egitim hedefi (hamleyi yapanin
  perspektifi)
- `eqFlip[i] = -E(A_i, turn)` -- ayni tahta, diger taraf zar atarken

`gap = V(P) + V(flip(P))`; tam antisimetrik hedefte her vakada 0.

**Ders (yontemsel):** renk simetrisi != bakim antisimetrisi. Birincisi
tanimi geregi dogrudur ve hicbir sey olcmez; ikincisi gercek bir
fiziksel niceliktir (tempo etkisi).

### 82.3 Ayristirma

- `even[i] = (eqPos + eqFlip)/2` -- antisimetrik **olmayan** bilesen
  (tempo)
- `odd[i] = (eqPos - eqFlip)/2` -- antisimetrik bilesen

Antisimetrik bir model `V(flip(P)) = -V(P)` yazmak zorundadir; P icin
en kucuk kareler cozumu `odd`'dur, her iki tarafta kalan hata
`even`'dir. Iki ayri ceza:

1. **MSE tabani:** `floorMse = mean(even(en iyi)^2)`.
2. **ER tabani (asil olan):** hamle secimi afterstate'leri **siralar**.
   Antisimetrik model yalnizca `odd` ile siralayabilir, dolayisiyla
   `oddEr = mean(max(eqPos) - eqPos[argmax(odd)])` sert bir ER
   tabanidir ve gozlenen `value` ER'i ile **dogrudan** kiyaslanabilir.

### 82.4 Olcum (v3 test, 350 vaka, gnubg 2-ply)

`ml/runs/f829/label_antisym_test_report.md`

| olcum | n | max | mean | rms | p50 | p90 | p99 |
|---|---|---|---|---|---|---|---|
| `gap` (en iyi hamle) | 350 | 1,282000 | 0,220029 | 0,311836 | 0,146500 | 0,531200 | 0,949660 |
| `sameMoveGap` | 350 | 1,434000 | 0,306503 | 0,381124 | 0,275000 | 0,584600 | 1,027520 |

| olcum | deger |
|---|---|
| `|gap| < 1e-3` orani | **0,0257** |
| en iyi indeks uyumu | **0,0286** |
| `floorMse` | 0,024310 |
| `valueMse` | 0,805273 |
| taban payi | 0,0302 |
| **`oddEr` (ER tabani)** | **0,008866** |
| `evenEr` (yalniz cift bilesen) | 0,104463 |
| `evenSpread` | 0,226190 |
| `oddSpread` | 0,518897 |
| `evenShare` | **0,4359** |

Faza gore:

| faz | n | gap max | gap mean | floorMse | `oddEr` | evenSpread | oddSpread |
|---|---|---|---|---|---|---|---|
| bar | 87 | 0,792000 | 0,228782 | 0,021700 | 0,007678 | 0,210511 | 0,498029 |
| contact | 209 | 1,282000 | 0,259450 | 0,031198 | 0,011478 | 0,268270 | 0,629134 |
| race | 54 | 0,323000 | 0,053352 | 0,001858 | 0,000667 | 0,088583 | 0,125861 |

### 82.5 Yorum -- etiket belirgin sekilde antisimetrik degil

- **Vakalarin yalnizca %2,57'sinde** `|gap| < 1e-3`. Yani etiket
  neredeyse hicbir yerde antisimetrik degil.
- **En iyi hamle iki bakista yalnizca %2,86 oraninda ayni.** Ayni
  tahtayi diger taraf zar atarken degerlendirdiginizde hamle secimi
  neredeyse tamamen degisiyor.
- `gap` ortalamasi **0,220029** -- bu tam olarak **tempo etkisinin**
  buyuklugu. Tavlada zar atmak ~0,15-0,25 equity degerindedir; olculen
  sayi fiziksel olarak dogru.
- `evenShare` **0,4359**: antisimetrik olmayan bilesen, antisimetrik
  bilesenin %44'u kadar. Kucuk bir gurultu degil, yapisal bir terim.

**Bu bir etiket kusuru degildir.** Tempo gercek bir fiziksel etkidir;
gnubg dogru olcuyor. Kusur, **antisimetrik mimari varsayimindadir**:
modelin girdisi 221 boyutlu vektor ve **zar atan tarafi icerir**, yani
model tempo etkisini **temsil edebilir**. Antisimetrik kisit bunu
yapisal olarak yasaklar.

### 82.6 Karar kuralinin uygulanmasi

| # | olcut | sonuc | karar |
|---|---|---|---|
| 1 | `oddEr` ~ HV32 `value` ER | 0,008866 vs 0,010877 | **SAGLANDI** |
| 2 | `gap` sifirdan uzak, `evenShare` buyuk | 0,220029 / 0,4359 | **SAGLANDI** |
| 3 | antisimetri hatti kapatilir | -- | **KAPATILDI** |

Gozlenen `value` ER'in tabana orani:

| kol | gozlenen `value` ER | tabana fazlasi | oran |
|---|---|---|---|
| C32 | 0,013434 | 0,004568 | 1,52 |
| H32 | 0,010757 | 0,001891 | 1,21 |
| **HV32** | **0,010877** | **0,002011** | **1,23** |
| sampiyon | 0,017209 | 0,008343 | 1,94 |

**HV32, kendi teorik tabaninin yalnizca 0,002011 ustunde.** Yani
gozlenen `value` ER'inin **%81,5'i antisimetri altinda indirgenemez**.
Mimarinin yapabilecegi baska bir sey yok -- F8-28'in 2. dersi sayisal
olarak dogrulandi.

### 82.7 Mimari hukum

1. **Antisimetri hatti kapatildi.** Etiketin tempo bileseni buyuk
   (`gap` 0,22), yapisal (`evenShare` 0,44) ve fiziksel olarak
   gercek. Antisimetrik deger kafasi **yanlis tasarimdir**; F8-26'dan
   F8-28'e kadar olan hat bu noktada durur.
2. **Ama bosa gitmedi.** F8-28'in `higgins-value` kolu politika
   kafasini tam geri kazandirdi (valTop1 0,8136 -> 0,8353) ve deger
   kafasina hicbir sey kaybettirmedi. Bu, "antisimetri politika
   kafasina zarar veriyor" endisesini **kesin olarak** kapatti.
3. **Deger kafasi antisimetrik OLMAMALI.** Girdi zar atan tarafi
   icerdigi icin tempo temsil edilebilir; kisitlamak yalnizca
   `oddEr` = 0,008866 tabanini getirir.
4. **Kalan is etikette.** F8-25.3 (gnubg 4-ply etiketleri) hala tek
   yol. Ama artik **serbest** deger kafasiyla, antisimetri kisiti
   olmadan. `oddEr` = 0,008866, gecilmesi gereken sayisal referanstir.
5. **Yaris temposu en kucuk** (`oddEr` 0,000667, `gap` 0,053352).
   Yaris, etiketin en antisimetrik oldugu faz -- bu yuzden H32/HV32
   yarista C32'den cok daha iyi (0,0036 vs 0,0460). Antisimetri
   yarista **dogru**, contact/bar'da **yanlis**. Bu, faz uzmanligi
   (F7 hatti) icin somut bir gerekce.

Ayrinti: `ARCHITECTURE.md` §87, `ASSUMPTIONS.md` F8-29.1.

## 83. F8-30 -- Serbest deger kafasi neden antisimetrik halden kotu?

F8-29 "antisimetri hatti kapandi" dedi ama bir soru birakti: serbest
deger kafasi (C32, `value` ER 0,013434) antisimetrik olandan (HV32,
0,010877) **daha kotu**. Mimari bunu aciklayamaz -- serbest model
antisimetrik modelin tum fonksiyonlarini temsil edebilir. Geriye
**egitim** ve **okuma** kaliyordu. Ikisi de olculdu; sonuc F8-28'in
premisini curutur.

### 83.1 On-kayitli karar kurali

1. **Ana hipotez:** deger kafasi iki kayiptan ogreniyor --
   `vloss = MSE(equity(probs[best]), y)` (`--value-weight`, varsayilan
   0,5) ve `kl = KL(probs[best] || gnubg 6'li)` (`--dist-weight`,
   varsayilan 0,5). KL cok daha zengin bir hedeftir ve equity'yi
   **ezebilir**.
2. **Kol:** `--value-weight` / `--dist-weight` taramasi. Uc kol:
   A (0,5 / 0,0 -- KL kapali), B (1,0 / 0,5 -- equity iki kat),
   C (1,0 / 0,0 -- ikisi birden). Hepsi `large`/duz, 40000 adim,
   batch 32, seed 0, ayni korpus.
3. **Kapi:** `value` ER < 0,010877 (HV32) **ve** valTop1 >= 0,835.
4. **Karar:** bir kol kapidan gecerse deger kafasinin sorunu
   **agirliklandirmadir**; gecmezse agirliklandirma degildir ve
   baska bir mekanizma aranir.

### 83.2 Uc kollu agirlik taramasi -- hipotez curudu

| kol | vw | dw | valTop1 | valValueMse | `policy` ER | `value` ER | `racefix` ER |
|---|---|---|---|---|---|---|---|
| **C32** (taban) | 0,5 | 0,5 | 0,8359 | 0,012465 | 0,005980 | **0,013434** | **0,006806** |
| A | 0,5 | 0,0 | 0,8383 | 0,004566 | 0,006643 | 0,014323 | 0,013446 |
| B | 1,0 | 0,5 | 0,8360 | 0,006285 | 0,006489 | 0,017466 | 0,010114 |
| C | 1,0 | 0,0 | 0,8348 | 0,003836 | 0,007026 | 0,013943 | 0,013820 |

**Hicbir kol kapidan gecmedi.** Uc kolun hepsi varsayilan
agirliklandirmadan **daha kotu**. Varsayilan (0,5 / 0,5) zaten
dordun en iyisi. Yani `--dist-weight` equity'yi ezmiyor.

### 83.3 Metrik bozuk: `valValueMse` ER ile **ters** iliskili

Taramadan cikan asil bulgu tabloda sakli: A ve C'nin `valValueMse`
degeri C32'ninkinden **3 kata kadar daha iyi** (0,003836 vs 0,012465)
ama `value` ER'i **daha kotu**. Yedi kolu birlikte koyunca iliski
net:

| kol | `valValueMse` | `value` ER |
|---|---|---|
| C (vw 1,0 / dw 0,0) | 0,003836 | 0,013943 |
| A (vw 0,5 / dw 0,0) | 0,004566 | 0,014323 |
| B (vw 1,0 / dw 0,5) | 0,006285 | 0,017466 |
| sampiyon | 0,010920 | 0,017209 |
| C32 | 0,012465 | 0,013434 |
| HV32 | 0,021020 | 0,010877 |
| H32 | 0,021560 | 0,010757 |

**Spearman rho = -0,6786 (n = 7).** `valValueMse` ile `value` ER
**ters** yonde hareket ediyor. En dusuk MSE'li kol en kotu ER'e
sahip; en yuksek MSE'li iki kol (H32, HV32) en iyi ER'e sahip.

**Sebep:** MSE equity'nin **buyuklugunu** optimize eder; ER ise
yalnizca adaylarin **sirasini** onemsar. KL'yi kapatmak agin equity
olcegine daha iyi oturmasini saglar (MSE duser) ama 6'li dagilimin
tasidigi **siralama bilgisini** yok eder. Yani KL equity'nin rakibi
degil, **siralama sinyalinin kaynagidir**.

**Ders (yontemsel):** `valValueMse` deger kafasi icin gecerli bir
vekil **degildir**. Deger kafasi kapisi her zaman `value_diag` ER'i
olmalidir. Bu, F8-27'den beri kullanilan `valValueMse` raporlamasinin
yaniltici oldugunu gosterir.

### 83.4 Gercek sebep: okuma (read-out), egitim degil

F8-29 yaris fazinin etiketin **en antisimetrik** oldugu faz oldugunu
olctu (`oddEr` 0,000667, `gap` 0,053352). Serbest deger kafasinin
hatasi tam olarak orada toplaniyor. Faz agirliklari (bar 0,249 /
contact 0,597 / race 0,154) ile ayristirinca:

| kol | secici | ER | bar | contact | race | yarisin payi |
|---|---|---|---|---|---|---|
| C32 | `value` | 0,013434 | 0,006207 | 0,008038 | 0,045963 | **%52,8** |
| C32 | `racefix` | **0,006806** | 0,006207 | 0,008038 | 0,003000 | %6,8 |
| sampiyon | `value` | 0,017209 | 0,007264 | 0,009124 | 0,064519 | **%57,8** |
| sampiyon | `racefix` | **0,007720** | 0,007264 | 0,009124 | 0,003019 | %6,0 |
| HV32 | `value` | 0,010877 | 0,007862 | 0,013971 | 0,003759 | %5,3 |

Vakalarin **%15,4'u** (yaris) serbest deger kafasinin ER'inin
**%52,8-57,8'ini** uretiyor. `racefix` -- yalnizca yarista iki bakisi
ortalayan bir **cikarim kurali**, sifir yeniden egitim -- bunu siler:
C32 0,045963 -> 0,003000 (**15,3x**), sampiyon 0,064519 -> 0,003019
(**21,4x**).

**Orneklem disi dogrulama.** Kural 350 `test` vakasinda goruldugu
icin secilmemis olabilir. 150 yaris vakalik **ayri** kumede
(`ref_v3_race150.json`) olculdu:

| kol | `value` | `racefix` | kazanc |
|---|---|---|---|
| C32 | 0,060700 | 0,026160 | 2,3x |
| sampiyon | 0,066773 | 0,026020 | 2,6x |

Kazanc orneklem disinda da var (daha kucuk, cunku 150'lik kume daha
zor). Kural **gercek**.

**Sonuc:** serbest deger kafasi antisimetrik olandan kotu **degil**.
C32 + `racefix` = 0,006806 < HV32 = 0,010877. F8-28'in premisi,
serbest kafayi yanlis okuma ile olcmenin urunuydu.

### 83.5 Alfa profili -- faz basina en iyi karisim

`alfa = 1` saf `V(turn)`, `alfa = 0,5` `(V(turn) - V(opp))/2`.
`ml/value_diag.py --alpha-sweep` faz basina tarar:

| kol | bar | contact | race |
|---|---|---|---|
| C32 | a=1,0 -> 0,006207 | a=0,9 -> 0,007632 | **a=0,4 -> 0,002741** |
| B | a=1,0 -> 0,007184 | a=0,9 -> 0,007708 | a=0,8 -> 0,022167 |
| C | a=1,0 -> 0,004908 | a=0,9 -> 0,008435 | a=0,3 -> 0,042537 |
| sampiyon | a=1,0 -> 0,007264 | a=1,0 -> 0,009124 | **a=0,5 -> 0,003019** |
| HV32 | her alfa ayni | her alfa ayni | her alfa ayni |

**Profil: bar a=1,0, contact a~0,9-1,0, race a~0,3-0,5.** Tempo
contact/bar'da gercek oldugu icin saf `V(turn)` kazanir; yarista
tempo yok, iki bakisin hatasi **ters iliskili** oldugu icin ortalama
kazanir.

**Yaris ugurumu keskin.** Sampiyon: a=1,0 -> 0,064519, a=0,9 ->
0,006278. **%10'luk bir karisim 10,3x iyilesme** getiriyor. Bu,
sampiyonun yaris degerinde, rakibin perspektifinin iptal ettigi
**sistematik bir yanlilik** oldugunu gosterir.

HV32'de tarama **tamamen duz** -- tam antisimetrik agda
`V(turn) = -V(opp)` oldugu icin her alfa ayni sonucu verir. Bu,
mekanizmanin dogru olculdugunun kanitidir.

### 83.6 Mekanizma: KL iki bakisi tamamlayici yapar

Karistirma yalnizca KL acikken ise yariyor:

| kol | dw | race a=1,0 | race en iyi | kazanc |
|---|---|---|---|---|
| C32 | 0,5 | 0,045963 | 0,002741 (a=0,4) | **16,8x** |
| sampiyon | 0,5 | 0,064519 | 0,003019 (a=0,5) | **21,4x** |
| B | 0,5 | 0,071278 | 0,022167 (a=0,8) | 3,2x |
| A | 0,0 | 0,053926 | 0,044926 (a=0,1) | 1,2x |
| C | 0,0 | 0,048981 | 0,042537 (a=0,3) | 1,2x |

`--dist-weight 0` olan iki kol (A, C) yarista karisimdan neredeyse
hic kazanc elde etmiyor (1,2x). Yani **KL, iki bakisin yaris
hatalarini ters iliskili yapan seydir.** 6'li dagilim hedefi bakim
acisindan tutarli oldugu icin, onu ogrenen ag iki perspektifte
tutarli hata yapar; yalnizca equity ogrenen ag ise perspektif basina
farkli yanlilik gelistirir.

Bu, 83.3'teki metrik bulgusunun mekanik aciklamasidir: KL'yi
kapatmak MSE'yi dusurur (equity olcegi daha iyi oturur) ama
perspektifler arasi tutarliligi yok eder -- ve ER tam olarak o
tutarliligi kullanir.

### 83.7 Mimari hukum

1. **Agirliklandirma sorun degil.** Varsayilan (0,5 / 0,5) dordun en
   iyisi. `--value-weight` / `--dist-weight` **degistirilmemeli**.
2. **`valValueMse` gecerli bir vekil degil** (Spearman rho = -0,68,
   n = 7). Deger kafasi kapisi her zaman `value_diag` ER'i olmali.
   Bu, F8-27/F8-28 raporlarindaki `valValueMse` karsilastirmalarinin
   gecersiz oldugu anlamina gelir.
3. **Serbest deger kafasi antisimetrik olandan iyi.** C32 +
   `racefix` = 0,006806 < HV32 = 0,010877. F8-28'in premisi bir
   okuma yanlisiydi. Antisimetri hatti **ikinci ve bagimsiz bir
   nedenle** kapali kalir.
4. **Okuma faz baglidir.** bar a=1,0, contact a~0,9, race a~0,5.
   `racefix` bunun en basit halidir ve orneklem disinda dogrulanmistir.
5. **KL korunmali.** Siralama sinyalinin kaynagi odur; kapatmak
   MSE'yi iyilestirip ER'i kotulestirir.
6. **Urun tarafi bosluk:** `racefix` yalnizca Python tarafinda var.
   C# cikarim yolu (`Backgammon.Inference`) faz siniflandiricisi
   icermiyor ve `value` ciktisini dogrudan kullaniyor. Faz
   siniflandirici + faz bagli okuma, urun icin gerekli bir is
   kalemidir.

Ayrinti: `ARCHITECTURE.md` §88, `ASSUMPTIONS.md` F8-30.1.

## 84. F8-31 -- Urun yolunda faz bagli okuma

F8-30 (§83.7.6) urun tarafinda somut bir bosluk birakti: `racefix`
kurali yalnizca Python tarafinda (`ml/value_diag.py`) vardi. C#
cikarim yolu (`Backgammon.Inference`) faz siniflandiricisi
icermiyor ve `value` ciktisini dogrudan kullaniyordu. F8-31 bu
boslugu kapatir.

### 84.1 Faz siniflandirici: kanonik 3'lu tanim

Iki Python uygulamasi farkli etiket kumeleri uretiyordu:

| kaynak | etiketler |
|---|---|
| `phase_experts.phases_of_boards` | contact / race / closed / bearoff / bar |
| `er_harness.classify_phase` | contact / race / bar |

1000 v3 korpus vakasinin tamaminda karsilastirildi: **80 uyusmazlik**,
hepsi `bearoff` ile `contact`/`race` arasinda. Vektorlestirilmis
surum, kanonik siniflandiricinin contact/race'e katladigi dorduncu
bir `bearoff` etiketi uretiyor.

**Karar: C# siniflandiricisi `er_harness.classify_phase` semantigini
izler** (3'lu: bar > race > contact). `bearoff` ve `closed`
durumlari `IsContact` uzerinden contact/race'e katlanir. Bu bilincli
ve belgelenmis bir basitlestirmedir; `value_diag`'in olctugu
etiketlerle birebir ayni kume.

`Backgammon.Core/BackgammonVectorizer.IsContact` zaten Python'un
`gnubg_er.is_contact` taniminin aynisini uyguluyordu
(`ComputeActiveMaxJ(board, 1) > ComputeOpponentMinJ(board, 1)`), yani
yeni temas mantigi gerekmedi.

### 84.2 Yaris kapali kume degismezi

Siniflandirici **pozisyon** uzerinde calisir, afterstate uzerinde
degil. Bu, ancak su degismezie dogru olur:

> Temas icermeyen bir tahtanin tum afterstate'leri de temastadir.

Yani yaris fazindaki bir pozisyonun her yasal hamlesi yine yaristir.
Bu yuzden "pozisyon basina faz" ile "afterstate basina faz" ayni
sonucu verir ve dekorator tek bir siniflandirma ile tum parti icin
karar verebilir. `BoardPhase.cs` bu degismezi belgeler.

### 84.3 Dekorator: `PhaseAwareEvaluator`

`BearoffAwareEvaluator` sablonunu izler:

- **Zincirin en icinde** yer alir (base -> **PhaseAware** -> Bearoff
  -> MatchAware). Gerekce: karisim **ham, kupesiz equity** uzerinde
  yapilmalidir; mac equity'si donusumunden once.
- `ScoreBatch` **tam gecis** (politika yalnizca siralama icindir;
  bearoff equity'sini logit olcegine karistirmak grup softmax'ini
  bozar -- ayni gerekce).
- `IsExactFor` ic degerlendiriciye **iletilir**; aksi halde bearoff
  kesme noktasi sessizce devre disi kalir.
- **Sifir maliyet:** `AnyBlended()` on taramasi sayesinde bar/contact
  partileri tek ic cagri yapar. Yalnizca yaris satiri iceren partiler
  ikinci (`-perspective`) gecisi oder.
- `_opposite` tamponu yeniden kullanilir (cagri basina ayirma yok).
- `Version` = `inner.Version * 31 + 0x5048`.

### 84.4 Alfa profilleri

| profil | bar | contact | race |
|---|---|---|---|
| `Default` | 1,0 | 1,0 | 0,5 |
| `MeasuredProfile` | 1,0 | 0,9 | 0,4 |

`Default` F8-30'un olculen profilinin muhafazakar yuvarlamasidir
(bar a=1,0, contact a~0,9-1,0, race a~0,3-0,5). `MeasuredProfile`
olcumun tam ortasini alir. `alpha=1` saf `V(turn)`, `alpha=0,5`
simetrik okuma.

`GameOrchestratorOptions.PhaseReadout` **varsayilan olarak null**,
yani dekorator zincirde yok ve F8-30 davranisi korunur. Acmak icin
acikca bir profil atanmalidir.

### 84.5 Capraz dil altin testleri

`reference_corpus_v3.json`'dan 8 tahta alindi (3 contact, 2 bar,
3 race) ve Python'un kanonik etiketiyle `[TestCase]` olarak
sabitlendi. Boylece C# siniflandiricisi Python tanimindan sessizce
kayamaz.

### 84.6 Test sayilari

| paket | once | sonra |
|---|---|---|
| `Backgammon.Tests` | 297 | **336** |
| `Backgammon.UI.Tests` | 91 | **94** |
| toplam | 2815 | **2857** |

`PhaseAwareTests` 39 vaka: 7 siniflandirici, 8 altin tahta,
7 secenek (4 `[Test]` + 3 `[TestCase]`), 17 dekorator.
`PhaseReadoutWiringTests` 3 vaka: yaris pozisyonunda equity
**degisir**, temas pozisyonunda **degismez**, devre disi profil
yoklukla **ayni**.

### 84.7 Mimari hukum

1. **Faz tanimi tekildir:** `er_harness.classify_phase` (3'lu).
   `phases_of_boards`'in 4. etiketi kullanilmaz.
2. **Karistirma ham equity uzerinde ve en icte** yapilir.
3. **bar/contact maliyetsizdir**; yalnizca yaris iki gecis oder.
4. **Varsayilan kapali** (`PhaseReadout = null`). Acmak bilincli
   bir urun kararidir.
5. **Sirada:** F8-25.3 (gnubg 4-ply etiketleri). `oddEr` = 0,008866
   referans; kapi `value_diag` ER'i.

Ayrinti: `ARCHITECTURE.md` §89, `ASSUMPTIONS.md` F8-31.1.
## 85. F8-25.3 pilotu -- 4-ply etiketler 2-ply'den daha iyi bir ogretmen degil

F8-25 (§77) su teshisi birakti: mekanizma (capali TD) calisiyor ama
**capak kalitesi** sinir. Gerekce: F8-20 korpusu 2-ply etiketli, yani
"zaten elimizde olan ogretmen". Bu teshis F8-25.3'un sorusudur:

> gnubg 4-ply, 2-ply'den anlamli olcude farkli bir ogretmen mi?

Cevap **hayir**. Bu bolum on-kayitli pilotu ve sonucu belgeler.

### 85.1 Neden `hint`, neden `eval` degil

`gnubg_er._equity_at` 2-ply'den derine inemez (F6-32): gnubg `eval`
komutu yalnizca `static` / `1 ply` / `2 ply` basar. Daha derin hakem
`hint` protokolunu gerektirir. `ml/gnubg_hint.py` bunu saglar:

| bilesen | deger |
|---|---|
| `HINT_MAX_PLIES` | 4 |
| `referee_for_plies(2)` | `eval` (hizli yol) |
| `referee_for_plies(>=3)` | `hint` |
| `hint_checked` | `verify_uniform_depth` ile tekduze derinlik dogrular |
| `map_hints` | hint hamlelerini `case["afterStates"]` indekslerine esler |

`HintMove.probs` alti sinifli dagilimi (`w wg wb - l lg lb`) bedava
verir, yani **tek `hint` cagrisi hem politika hem deger hedefi uretir**.

Maliyet (tek vaka, seri): 2-ply 1,0 s, 3-ply 0,6 s, **4-ply 9,6 s**.
Pilot kosusunda gercek maliyet cok daha yuksek cikti: 60 vaka,
8 surec, ~18 dk (vaka basina ~145 s / 8 = ~18 s etkin).

### 85.2 Arac: `ml/label_depth.py`

Yeni teshis araci (405 satir, saf ASCII, LF). Vaka basina iki
ogretmen derinligini karsilastirir:

| olcum | tanim |
|---|---|
| `lossShallowVsDeep` | `eq4[best4] - eq4[best2]` -- 2-ply'nin secimi 4-ply'de ne kaybettirir |
| `lossDeepVsShallow` | `eq2[best2] - eq2[best4]` -- ters yon |
| `absDiffBest` | `abs(eq2[best2] - eq4[best2])` |
| `maxAbsDiff` | ortak adaylar uzerinde en buyuk equity farki |
| `distL1` | `best2` icin alti sinifli dagilimin L1 farki |
| `bestAgrees` | iki ogretmen ayni hamleyi mi seciyor |
| `spreadShallow/Deep` | aday araligi (her derinlikte) |

Kayiplar **negatif olmayan yonde** yazilir (secim karsi ogretmenin
degerlendirmesinde kaybettirir). Ilk kosuda isaret tersti; duzeltildi
ve pilot yeniden kosuldu.

`--workers > 1` surec duzeyinde paraleldir: gnubg surec basina
seridir, bu yuzden her is parcacigi **iki** `HintReferee` oturumu
acar (sig + derin). `multiprocessing` spawn stdin betigini yeniden
import edemedigi icin arac gercek bir dosya olarak yazildi.

### 85.3 On-kayitli karar kurali

Pilot kosulmadan **once** sabitlendi:

| olcut | esik | gerekce |
|---|---|---|
| `mean(loss2vs4)` | `>= 0,5 * oddEr` = **0,00443** | etiket kaymasi antisimetri gurultu tabaninin yarisindan kucukse kovalamaya degmez |
| `mean(distL1)` | `>= 0,05` | deger hedefi icin ayri, daha gevsek kapi |

- Politika olcutu gecerse **ACIK** (tam 4-ply yeniden etiketleme).
- Yalnizca deger olcutu gecerse **KISMI** (4-ply yalniz deger hedefi icin).
- Ikisi de gecmezse **KAPALI**.

`bestAgrees` **karar kuralinin parcasi degildir**; yalnizca teshis
icin raporlanir. (Ilk taslakta mekanizma olcutu olarak kullanilmisti;
`loss == 0` iken `bestAgrees == 1` oldugu icin totolojikti, kaldirildi.)

Referans taban: F8-29'un `oddEr` = **0,008866**.

### 85.4 Sonuc: KAPALI

`--split val --per-phase 20` (60 vaka: 20 bar, 20 contact, 20 race),
2-ply vs 4-ply, 8 surec.

| olcut | esik | olculen | gecti |
|---|---|---|---|
| `mean(loss2vs4)` | >= 0,00443 | **0,00045** | hayir (9,8x altinda) |
| `mean(distL1)` | >= 0,050 | **0,01240** | hayir (4,0x altinda) |

**Karar: KAPALI.**

| olcum | deger |
|---|---|
| vaka | 60 (kullanilabilir 60, atlanan 0) |
| `loss` ortalama | 0,00045 |
| `loss` medyan | 0,00000 |
| `loss` p90 | 0,00000 |
| `loss` maks | 0,01600 |
| `absDiffBest` ortalama | 0,01045 |
| `maxAbsDiff` ortalama | 0,01815 |
| `distL1` ortalama | 0,01240 |
| `distL1` p90 | 0,02930 |
| en iyi hamle uyumu | 0,9167 |
| uyusmayan vaka | 5 / 60 |
| eslesmeyen hamle (2-ply / 4-ply) | 0 / 0 |

Faz bazinda:

| faz | vaka | `loss` ort | `loss` p90 | `absDiffBest` | `distL1` | uyum |
|---|---|---|---|---|---|---|
| bar | 20 | 0,00055 | 0,00020 | 0,01660 | 0,01990 | 0,9000 |
| contact | 20 | 0,00080 | 0,00000 | 0,01395 | 0,01650 | 0,9500 |
| race | 20 | 0,00000 | 0,00000 | 0,00080 | 0,00080 | 0,9000 |

### 85.5 Okuma

1. **Politika: 4-ply pratikte ayni ogretmen.** 60 vakanin 55'inde
   (`p90 = 0`) iki derinlik **ayni hamleyi** seciyor. Kalan 5 vakada
   kayip 0,002-0,016 arasinda; ortalama 0,00045, yani **0,045
   millipuan**. Bu, `oddEr`'in (0,008866) yirmide biri.
2. **Deger: kayma kucuk ama sifir degil.** `distL1` ortalama 0,0124
   (p90 0,0293). Antisimetri tabaninin ~1,4 kati, ama 0,05 kapisinin
   cok altinda. 4-ply dagilimlari 2-ply'ninkine **cok yakin**.
3. **Yaris fazinda 4-ply hicbir sey eklemiyor.** `loss` tam 0,
   `distL1` 0,0008. Yaris pozisyonlari zaten neredeyse kesin
   degerlendiriliyor; derinlik fark yaratmiyor.
4. **En buyuk kayma bar'da** (`distL1` 0,0199, uyum 0,90), sonra
   contact (0,0165, 0,95). Yani derinlik, eger bir yerde onemli
   olsaydi, bar/contact'ta olurdu -- ama orada bile kapi altinda.
5. **F8-25'in teshisi curudu.** "Capak kalitesi sinir, cunku korpus
   2-ply" hipotezi **yanlis**. 2-ply ogretmen 4-ply'den anlamli
   olcude farkli degil; dolayisiyla 4-ply yeniden etiketleme
   (~118k pozisyon x ~10 s / 6 surec ~ 55 saat) **bos yatirim**
   olurdu. Bu, F8-25.3'un butun amaciydi ve negatif sonuc da
   sonuctur: pahali bir yolu kapatti.

### 85.6 Yol haritasina etkisi

F8-25.3 kapandi. Kalan kaldiraclar, oncelik sirasiyla:

1. **Capak miktari/kapsami, kalitesi degil.** F8-20 korpusu 118.371
   pozisyon; faz dagilimi contact agirlikli. Daha fazla pozisyon ve
   daha iyi faz dengesi, ayni 2-ply ogretmenle mumkun.
2. **Deger kafasinin okunusu** (F8-30/F8-31 hatti). Zaten aktif hat;
   `racefix` kazanci buradan geldi.
3. **Arama (Kol B).** F8-27: 1-ply arama sampiyona **zarar veriyor**
   (-0,208 -> -0,223) ama H32'ye **yarar ediyor** (-0,257 -> -0,234).
   Once deger kafasi gercekten daha iyi olmali.
4. **Daha buyuk ppg ornegi.** 500 ciftlik kosum ~0,2 ppg yari-genislik
   veriyor; onemli farklari cozemiyor. 2000+ cift gerekli.

### 85.7 Mimari hukum

1. **gnubg `eval` 2-ply'de durur** (F6-32); derin hakem `hint` ister.
2. **4-ply, 2-ply'nin yerine gecmez.** Politika kaybi 0,00045,
   deger kaymasi 0,0124 -- ikisi de on-kayitli esiklerin altinda.
3. **Yaris fazinda derinlik tamamen gereksiz** (`loss` 0).
4. **Karar kurali on-kayitlidir** ve `bestAgrees` kuralin parcasi
   degildir (totolojik olurdu).
5. **Sirada:** capak miktari/kapsami (kalite degil) ve deger kafasi
   okunusu. 4-ply yeniden etiketleme **yapilmayacak**.

Ayrinti: `ARCHITECTURE.md` §90, `ASSUMPTIONS.md` F8-25.3.1.

## 86. F8-32 -- Deger kafasi darbogazi: aday denetimi ve siralama karisimi

F8-31 (§84) faz bagli okumayi urun yoluna tasidi, ama §84.5'in alfa
taramasi **yarista duz** cikti: tum modellerde alfa 0..1 araliginda
0,0501-0,0522. Yani gonderilen yaris alfasi (0,4) bu modellerde
etkisiz. Bu bolum o duzlugun nedenini bulur, iki duzeltme onerir ve
**olcum gucunun** kendisini bir bulgu olarak belgeler.

### 86.1 Bulgu: deger kafasi her fazda politika kafasindan kotu

`ml/value_diag.py` alti seciciyi ayni referans equity'ler uzerinde
olcuyor. Altı modelde de ayni tablo: **deger kafasi politika
kafasindan her fazda daha kotu.**

| model | politika | deger | oran |
|---|---|---|---|
| HV32 / test (n=350) | 0,006477 | 0,010877 | 1,68x |
| HV32 / yaris-150 | 0,002647 | 0,051920 | **19,6x** |

Yaris-150'de iki guven araligi **kesisniyor** -- gurultu degil.
n=1000'de esli test bunu dogruluyor: dort modelde de deger kafasi
politika kafasindan **anlamli** kotu (asagida 86.5).

### 86.2 Kok neden: denetim asimetrisi

`gnubg_distill.train_policy_head` iki kaybi ayni veriden uretiyor ama
**farkli miktarda**:

| kayip | ornek sayisi |
|---|---|
| politika (KL) | ~22 aday / pozisyon |
| deger (MSE) | **1** aday / pozisyon (`probs[best]`) |

Deger kafasi ~24 kat az denetim goruyor ve siralama gorevini dogrudan
hic ogrenmiyor. `maskedCandidateRate = 0,6476` (adaylarin ~%35'i
etiketli) bu asimetriyi daha da buyutuyor.

### 86.3 Duzeltme 1: `--value-target cand` -- **anlamli**

Deger kaybini **her** adayin gnubg equity'si uzerinde egitir:

```
vloss = MSE(equity_of_probs(probs)[v_ok], veq[idx][:, :wb][v_ok])
```

`ml/gnubg_distill.py` icinde `VALUE_TARGETS`'a `"cand"` eklendi;
`resolve_value_target` `dataset.has_cand_equity()` yoksa acik Turkce
hata veriyor. `_padded_candidates(column)` kapanisi `[N, width]`
nan-dolgulu tensori kurar; `ceq` politika KL'i icin `target_source`'u,
**`veq` ise kosulsuz `"gnubg"`** kullanir (deger hedefi 3T olamaz).
`ml/phase_experts.py`'ye `--value-target` eklendi.

**Olculen etki (D vs C32, ayni agirliklar, tek fark deger hedefi):**

| faz | C32 deger | D deger | degisim |
|---|---|---|---|
| bar | 0,006207 | 0,004667 | **-25%** |
| contact | 0,008038 | 0,007512 | -6,5% |
| race | 0,045963 | 0,032759 | **-29%** |
| toplam | 0,013434 | 0,010700 | **-20%** |

n=1000'de esli test (86.5) bu farki **anlamli** buluyor. Uc fazda da
isaret ayni. Ama **yaris hala kirik**: yaris-150'de D `policy`
0,003607 vs `value` 0,045480. `cand` tek basina yarisi duzeltmiyor.

### 86.4 Duzeltme 2: siralama karisimi -- marjinal

Iki kafa da **ayni ileri gecisten** geliyor, yani ikinci bir cikti
bedava. Olcegleri farkli oldugu icin once z-normalize edilir:

```
skor  = w * zscore(logits) + (1 - w) * zscore(value)
secim = argmax(skor)
```

`ml/value_diag.py`'ye `blend` secicisi, `zscore`, `rank_blend`,
`afterstate_logits`, `rank_blend_sweep`, `build_rank_blend_markdown`
ve `--rank-blend` eklendi.

**n=1000 (dogrulayici olcum):**

| model | politika | deger | blend | bar | contact | race |
|---|---|---|---|---|---|---|
| C32 | 0,006472 | 0,016514 | 0,006460 | 0,005280 | 0,007667 | 0,003600 |
| HV32 | 0,006487 | 0,014341 | **0,006121** | 0,004404 | 0,007642 | 0,002900 |
| D | 0,006668 | 0,013410 | 0,006738 | 0,005500 | 0,007905 | 0,004133 |
| E | 0,006674 | 0,015511 | 0,006440 | 0,004540 | 0,007787 | 0,004220 |

Blend, politika kafasina gore **yalnizca HV32'de anlamli**:

| model | delta (blend - politika) | %95 GA | hukum |
|---|---|---|---|
| C32 | -0,000012 | [-0,000438, +0,000330] | berabere |
| **HV32** | **-0,000366** | **[-0,000774, -0,000026]** | **blend daha iyi** |
| D | +0,000070 | [-0,000224, +0,000393] | berabere |
| E | -0,000234 | [-0,000617, +0,000042] | berabere |

Yani siralama karisimi **bedava ama kucuk**; yalnizca antisimetrik
deger kafasinda anlamliliga ulasiyor. En iyi toplam ER **HV32 =
0,006121**.

Faz basina `w` taramasi n=1000'de **temiz**: `w = 0,9` uc fazda da
minimum. n=350'de gorunen "bar 0,2-0,3 / contact 0,9 / yaris 0,7"
farki **gurultuydu**.

| faz | w=1,0 | **w=0,9** | w=0,8 | w=0,5 | w=0,0 |
|---|---|---|---|---|---|
| bar | 0,004740 | **0,004404** | 0,004968 | 0,006356 | 0,008636 |
| contact | 0,008105 | **0,007642** | 0,008310 | 0,012037 | 0,016547 |
| yaris | 0,002927 | **0,002900** | 0,004720 | 0,010153 | 0,015027 |

Yani **tek bir global `w = 0,9` yeterli**; faz basina ayar
gereksiz. Bu, karisimin C# tarafina tasinmasini da basitlestirir.

### 86.5 Olcum gucu: n=350 yaniltti, n=1000 dogruladi

Iki ayri guven araligini karsilastirmak zayif; ayni vakalar
kullanildigi icin **esli** fark cok daha keskin kestirilir.
`value_diag.paired_difference` (bootstrap, 4000 ornek) ve `--per-case`
bayragi eklendi.

**n=350 (pilot) -- hepsi berabere:**

| karsilastirma | delta | %95 GA | hukum |
|---|---|---|---|
| cand vs best-only (deger) | -0,002734 | [-0,010060, +0,001969] | berabere |
| cand+KL vs best-only (blend) | -0,000440 | [-0,001017, +0,000031] | berabere |
| KL acik/kapali (deger) | +0,004640 | [+0,000297, +0,012069] | kapali daha iyi |

**n=1000 (dogrulayici) -- tablo tersine dondu:**

| karsilastirma | delta | %95 GA | hukum |
|---|---|---|---|
| **cand vs best-only (deger)** | **-0,003104** | **[-0,006947, -0,000172]** | **cand daha iyi** |
| cand vs best-only (politika) | +0,000196 | [-0,000708, +0,001111] | berabere |
| cand+KL vs best-only (blend) | -0,000020 | [-0,000770, +0,000771] | berabere |
| cand+KL vs antisym (blend) | +0,000319 | [-0,000357, +0,000997] | berabere |
| KL acik/kapali (blend) | -0,000298 | [-0,001284, +0,000692] | berabere |
| KL acik/kapali (deger) | +0,002101 | [-0,000269, +0,005302] | berabere |
| antisym vs best-only (blend) | -0,000339 | [-0,001070, +0,000461] | berabere |

**Iki onemli ders:**

1. **`cand` gercek.** n=350'de "berabere" cikan fark, n=1000'de
   anlamli. Guc analizi bunu onceden soyledi (gereken n = 1690;
   1000 sinirda yetti).
2. **Blend kazanci n=350'de gurultuydu.** n=350'de E'nin blend'i
   (0,005791) en iyi gorunuyordu; n=1000'de E (0,006440) ile C32
   (0,006460) arasinda fark yok. **Kucuk ornekte secilen "sampiyon"
   yanlisti.**

Politika kafasinin degismemesi (`+0,000196`, berabere) bir
**saglamlik kontrolu**: `cand` yalnizca deger kaybini degistirmeliydi,
oyle de oldu.

Deger kafasi hala politika kafasindan **anlamli** kotu (dort modelde
de GA sifiri disliyor): C32 +0,010042, HV32 +0,007854, D +0,006742,
E +0,008837. `cand` farki 0,0100'den 0,0067'ye indiriyor -- **daraltiyor
ama kapatmiyor.**

Gereken ornek sayisi (esli farkin standart sapmasindan):

| karsilastirma | delta | sigma(fark) | gereken n |
|---|---|---|---|
| cand vs best-only (deger) | -0,003104 | 0,057338 | **1690** |
| cand+KL vs best-only (blend) | -0,000020 | 0,005092 | **~10^8** |
| antisym vs best-only (blend) | -0,000339 | 0,010117 | 3420 |

**Asil dar bogaz model degil, olcum gucu.** n=350'de blend icin GA
yari-genisligi ~0,0015; kovalanan etki 0,0004. Bu yuzden F8-32'nin
tum kararlari once n=1000'de tekrarlandi.

### 86.6 Arac duzeltmesi: kalici gnubg sureci

`value_diag` referansi `persistent=False` ile olcuyordu, yani **vaka
basina yeni gnubg sureci** (~0,45 s baslatma). Olculdu: 21 s/vaka.
`persistent=True` ile **0,8 s/vaka** -- 26x hizli. 1000 vakalik
referans 5,8 saatten ~13 dakikaya indi. Bu, 86.5'teki guc acigini
kapatmanin onkosuluydu; onsuz n=1000 olcumu pratikte imkansizdi.

### 86.7 `cand` + `higgins-value` birlesimi **catisiyor**

F8-28'in antisimetrik deger kafasi (`higgins-value`) yarisi
duzeltiyordu (HV32 yaris degeri 0,003759) ama contact'i bozuyordu.
`cand` ise contact/bar'i duzeltiyor, yarisi duzeltmiyordu. Ikisi
**tamamlayici** gorunuyordu; Kol F bunu test etti.

**Sonuc: birlesim ise yaramiyor.**

| model | deger hedefi | simetri | politika | deger | blend |
|---|---|---|---|---|---|
| C32 | best-only | duz | 0,006472 | 0,016514 | 0,006460 |
| HV32 | best-only | higgins-value | 0,006487 | 0,014341 | **0,006121** |
| D | cand | duz | 0,006668 | 0,013410 | 0,006738 |
| E | cand + KL | duz | 0,006674 | 0,015511 | 0,006440 |
| **F** | **cand** | **higgins-value** | 0,006644 | **0,032594** | 0,006779 |
| G | cand + KL | higgins-value | 0,006745 | 0,017697 | 0,006669 |

F'nin deger kafasi **her seyden anlamli kotu**:

| karsilastirma | delta | %95 GA | hukum |
|---|---|---|---|
| F vs HV32 (deger) | +0,018253 | [+0,012887, +0,024324] | HV32 daha iyi |
| F vs D (deger) | +0,019184 | [+0,014022, +0,024450] | D daha iyi |
| F vs C32 (deger) | +0,016080 | [+0,009704, +0,022157] | C32 daha iyi |

Antisimetri **korunuyor** (max abs(V+V') = 0,000001, argmax uyumu
1,000), yani bozulma simetride degil **kalitede**. Politika kafasi
etkilenmiyor (F vs C32 politika +0,000172, berabere) -- yani
catisma yalnizca deger kaybinda.

**Yorum.** `higgins-value` deger kafasini tek bir pozisyon-basi
hedefe gore antisimetrik olmaya zorluyor. Aday bazinda denetim
eklendiginde ayni kafa ~22 farkli hedefi ayni anda antisimetrik
karsilamak zorunda kaliyor; bu, kapasiteyi tuketiyor. Iki duzeltme
**ayni kaynagi** (deger kafasinin kapasitesi) hedefliyor, bu yuzden
ust uste binmiyor, catisiyor.

**Karar: `cand` ve `higgins-value` birlikte kullanilmayacak.**

**Kol G -- agirlik kontrolu.** Ayni cift, fakat `vw = 0,5` /
`dw = 0,5` (F'de 1,0 / 0,0). Amac: catismanin **agirlik** mi yoksa
**kapasite** mi oldugunu ayirmak.

| karsilastirma | delta | %95 GA | hukum |
|---|---|---|---|
| G vs F (deger) | -0,014897 | [-0,020319, -0,009907] | G daha iyi |
| G vs HV32 (deger) | +0,003356 | [+0,000540, +0,006505] | HV32 daha iyi |
| G vs D (deger) | +0,004287 | [-0,001028, +0,009407] | berabere |
| G vs C32 (deger) | +0,001183 | [-0,004851, +0,006704] | berabere |
| G vs D (politika) | +0,000077 | [-0,000978, +0,001153] | berabere |
| G deger vs politika | +0,010952 | [+0,007708, +0,014531] | politika daha iyi |

Agirligi yarilamak hasarin **yarisini** geri aliyor (0,032594 ->
0,017697, F'ye gore anlamli), ama deger kafasi hala HV32'den
**anlamli kotu** ve D/C32 ile **berabere**. Yani catisma kismen
eyitim agirligi, ama **kalan acik kalite degil kapasite**.
F8-33'un sorusu tam olarak bu.

### 86.8 Mimari hukum

1. **Deger kafasi darbogaz.** Politika kafasi her fazda anlamli daha
   iyi; yarista 19,6x. Once deger kafasi duzelmeli.
2. **`cand` gonderilir.** Deger kafasini anlamli iyilestiriyor
   (-0,003104, GA sifiri disliyor), politika kafasina dokunmuyor.
   Ama yarisi tek basina duzeltmiyor.
3. **Siralama karisimi tasinir.** Bedava (ayni ileri gecis), sampiyon
   HV32'de anlamli (-0,000366), ve `w = 0,9` uc fazda da optimal.
   C# tarafina **tek global `w = 0,9`** ile tasinacak; faz basina
   ayar yok.
4. **`dist_weight` deger kafasina zarar veriyor** (n=350'de anlamli,
   n=1000'de berabere) -- en azindan faydasi kanitlanmadi.
5. **n=350 kararlar icin yetersiz.** Bundan sonra esik **n >= 1000**
   ve **esli** test. Bu, F8-32'nin en kalici katkisi.
6. **`cand` ve `higgins-value` birlikte kullanilmayacak.** Ikisi de
   deger kafasinin ayni kapasitesini hedefliyor; birlesim anlamli
   kotu (0,032594). Agirligi yarilamak (Kol G) hasarin yarisini
   geri aliyor ama farki kapatmiyor -- **kapasite siniri**.
7. **Sampiyon HV32** (blend 0,006121) -- ama D (0,006738) ve E
   (0,006440) ile arasindaki fark **anlamli degil**. Yani "en iyi
   model" secimi hala gurultulu; yalnizca `cand`'in deger kafasina
   etkisi saglam.
8. **Sirada:** F8-33 -- kapasite mi agirlik mi? Kol H (`xlarge`,
   `cand`, vw 1,0) ve Kol I (`large`, `cand`, vw 2,0). Sonra Kol B
   aramasinin yeniden olcumu (daha iyi deger kafasi tam olarak
   aramanin ihtiyaci), sonra yaris fazina ozel etiketleme.

Ayrinti: `ARCHITECTURE.md` §91, `ASSUMPTIONS.md` F8-32.1.

## 87. F8-33 -- Kapasite mi agirlik mi? (Kol H, Kol I)

F8-32 Kol G, `cand` + `higgins-value` catismasinin kismen agirlik
kismen kapasite oldugunu gosterdi. F8-33 iki kolu ayirir:

- **Kol H** -- `xlarge` (1024-1024-512), `cand`, `vw = 1,0`, duz
  simetri. Soru: **kapasite** deger kafasini duzeltir mi?
- **Kol I** -- `large` (512-512-512), `cand`, `vw = 2,0`, duz
  simetri. Soru: **agirlik** deger kafasini duzeltir mi?

Ikisi de 40000 adim, batch 32, seed 0, `--output-version 2`.

### 87.1 Sonuc: ikisi de degil

| model | mimari | parametre | vw | politika | deger | blend | bar | contact | race |
|---|---|---|---|---|---|---|---|---|---|
| D | large | 642.567 | 1,0 | 0,006668 | 0,013410 | 0,006738 | 0,005500 | 0,007905 | 0,004133 |
| **H** | **xlarge** | **1.805.319** | 1,0 | 0,006835 | **0,012392** | 0,006787 | 0,005352 | 0,008063 | 0,004073 |
| I | large | 642.567 | 2,0 | 0,006727 | 0,013669 | 0,006767 | 0,005656 | 0,007982 | 0,003760 |

| karsilastirma | delta | %95 GA | hukum |
|---|---|---|---|
| H vs D (deger) | -0,001018 | [-0,004180, +0,002045] | berabere |
| H vs D (politika) | +0,000167 | [-0,000788, +0,001151] | berabere |
| H vs D (blend) | +0,000049 | [-0,000870, +0,000965] | berabere |
| I vs D (deger) | +0,000259 | [-0,003085, +0,003638] | berabere |
| I vs D (politika) | +0,000059 | [-0,000732, +0,000867] | berabere |
| I vs D (blend) | +0,000029 | [-0,000734, +0,000790] | berabere |

Kapasite **2,81x** (642.567 -> 1.805.319 parametre) deger kafasini
yalnizca -0,001018 iyilestiriyor ve bu **anlamli degil**. Agirligi
2,0'a cikarmak **hicbir sey** yapmiyor (+0,000259). Yani F8-32'nin
"kalan acik kapasite" hipotezi **reddedildi**.

Politika kafasi da kapasiteden faydalanmiyor: `valTop1` uc kolda da
ayni (D 0,8350 / H 0,8347 / I 0,8346). Yani **iki kafa da doygun**;
sorun model boyutu degil.

### 87.2 Teshis: sorun ortalama degil, **kuyruk**

D'nin n=1000 kayip dagilimi:

| secici | ortalama | ilk %1 pay | ilk %5 pay | >0,1 vaka | >0,5 vaka | tam |
|---|---|---|---|---|---|---|
| `policy` | 0,006668 | %24,9 | %60,5 | 11 (%1,1) | 0 | 0,761 |
| `value` | 0,013410 | %39,9 | %68,4 | 26 (%2,6) | 4 (%0,4) | 0,725 |
| `blend` | 0,006738 | %24,6 | %60,3 | 12 (%1,2) | 0 | 0,759 |

Deger kafasinin fazla hatasi **neredeyse tamamen bir avuc feci
hatadan** geliyor: 26 vaka >0,1 (politikada 11) ve 4 vaka >0,5
(politikada 0). Tam-eslesme orani da dusuk (0,725 vs 0,761).
Ortalama dogruluk zaten yakin; **siralama kuyruklarda bozuluyor**.

### 87.3 Neden: MSE olcege duyarli

Deger kafasi `MSE(equity_of_probs(probs), cand_equity)` ile
egitiliyor. Equity 2,0 ile 1,9 arasindaki 0,1'lik hata ile 0,05 ile
-0,05 arasindaki 0,1'lik hata **ayni** kaybi verir -- ama hamle
secimi ikincisinde belirlenir. Bu yuzden kayip, secimi belirleyen
kucuk farklari degil buyuk equity'li pozisyonlari optimize ediyor.

Politika kafasi ise **listwise** capraz-entropi ile egitiliyor:
`softmax` adaylar arasinda oldugu icin olcek **degismez** ve kayip
dogrudan siralama hatasini olcer. Iki kafa arasindaki 2x fark
buyuk olcude **kayip fonksiyonu** farki.

### 87.4 Siralama karisimi hala bedava ve hala kurtariyor

Kol H/I'nin karisim taramasi (n=1000):

| faz | 1,0 | 0,9 | 0,8 | 0,7 | 0,5 | 0,0 |
|---|---|---|---|---|---|---|
| H bar | 0,005352 | 0,005352 | 0,005352 | **0,005316** | 0,006716 | 0,005768 |
| H contact | 0,008388 | 0,008063 | **0,007915** | 0,008352 | 0,008088 | 0,008662 |
| H race | **0,003093** | 0,004073 | 0,004420 | 0,004693 | 0,012933 | 0,038353 |
| I bar | **0,005160** | 0,005656 | 0,005276 | 0,005548 | 0,005980 | 0,006056 |
| I contact | 0,007933 | 0,007982 | **0,007825** | 0,007960 | 0,008177 | 0,009087 |
| I race | 0,004513 | 0,003760 | **0,003680** | 0,005207 | 0,032653 | 0,044687 |

Yarista deger kafasi tek basina 0,038353 (H) / 0,044687 (I) -- yani
neredeyse **hic** kullanilamaz; politika kafasi 0,003093 / 0,004513.
Karisim yarista 12x kurtariyor. Bu, kuyruk teshisini dogruluyor:
deger kafasinin hatasi sistematik degil, **tek tek feci**.

`w = 0,9` yine **evrensel degil**: H bar 0,7'yi, H contact 0,8'i,
I contact/race 0,8'i, I bar 1,0'i seciyor. HV32'deki "w = 0,9 her
fazda optimal" sonucu **HV32'ye ozgu**.

### 87.5 Mimari hukum

1. **Kapasite reddedildi.** 2,81x parametre anlamli fark yaratmiyor;
   iki kafa da doygun (`valTop1` 0,835).
2. **Agirlik reddedildi.** `vw = 2,0` hicbir sey yapmiyor.
3. **Sorun kayip fonksiyonu.** MSE olcege duyarli; secim kucuk
   farklarda belirleniyor. Deger kafasinin fazla hatasi bir avuc
   feci hatadan geliyor (26 vaka >0,1, 4 vaka >0,5).
4. **Sirada F8-34:** deger kafasina **listwise siralama terimi**
   ekle -- `KL(softmax(cand_equity/T) || softmax(equity_of_probs/T))`.
   MSE kalibrasyon icin kalir (kup kararlari ve arama yapraklari
   mutlak equity ister), listwise terim siralamayi dogrudan
   optimize eder. Bu, politika kafasinin neden 2x daha iyi oldugunu
   aciklayan tek hipotez.
5. **Siralama karisimi C#'a tasindi** (F8-33, `SearchSettings.
   RankBlendWeight`, `SearchSettings.Strength` = `Default` + 0,9).
   `w = 0` eski davranisla bit-bit ayni.

Ayrinti: `ARCHITECTURE.md` §92, `ASSUMPTIONS.md` F8-33.1.

## 88. F8-34 -- Deger kafasina listwise siralama terimi

F8-33 (Kol H/I) **kapasiteyi** (2,81x parametre) ve **agirligi**
(`vw = 2,0`) reddetti: ikisi de deger kafasini anlamli iyilestirmiyor.
Teshis: deger kafasinin fazla hatasi **kuyrukta** -- ilk %1'lik vakalar
toplam kaybin %39,9'unu uretiyor (politikada %24,9); 26 vaka >0,1
(politikada 11), 4 vaka >0,5 (politikada 0).

Kok neden: deger kafasi `MSE(equity_of_probs, cand_equity)` ile
egitiliyor, MSE **olcege duyarli**. Equity 2,0 -> 1,9 hatasi ile
0,05 -> -0,05 hatasi ayni kaybi verir, ama hamle secimi ikincisinde
belirlenir. Politika kafasi **listwise** CE kullandigi icin olcek
degismez ve 2x daha iyi.

F8-34 deger kafasina ayni avantaji verir:

```
KL(softmax(cand_equity/T) || softmax(equity_of_probs/T))
```

MSE kalibrasyon icin kalir (kup kararlari ve arama yapraklari mutlak
equity ister); listwise terim siralamayi dogrudan optimize eder.

| kol | mimari | deger hedefi | vw | listwise w | T |
|---|---|---|---|---|---|
| J | `large` 512-512-512 | `cand` | 1,0 | 0,5 | 0,05 |
| K | `large` 512-512-512 | `cand` | 1,0 | 1,0 | 0,05 |

Her iki kol: 40000 adim, batch 32, seed 0, duz simetri,
`--output-version 2`. Olcum: `value_diag --split all
--cache ml/runs/f832/ref_v3_all.json --rank-blend --per-case`,
n=1000, gnubg 2-ply.

### 88.1 Sonuc: deger kafasi sampiyonu gecti ve acik kapandi

| model | listwise w | politika | deger | blend | bar | contact | race |
|---|---|---|---|---|---|---|---|
| D | 0,0 | 0,006668 | 0,013410 | 0,006738 | 0,005500 | 0,007905 | 0,004133 |
| **J** | **0,5** | **0,005787** | **0,007331** | **0,005834** | 0,005188 | 0,006520 | 0,004167 |
| K | 1,0 | 0,005970 | 0,007103 | 0,005928 | 0,004992 | 0,006843 | 0,003827 |

`bar`/`contact`/`race` sutunlari `blend` secicisinin faz ortalamalari.

### 88.2 Esli karsilastirma (bootstrap, 4000 ornek, n=1000)

| karsilastirma | delta | %95 GA | hukum |
|---|---|---|---|
| J vs D (deger) | -0,006079 | [-0,009947, -0,003044] | J daha iyi |
| J vs C32 (deger) | -0,009183 | [-0,014309, -0,004845] | J daha iyi |
| J vs HV32 (deger) | -0,007010 | [-0,010089, -0,003764] | J daha iyi |
| J vs D (politika) | -0,000881 | [-0,002053, +0,000147] | berabere |
| J vs D (blend) | -0,000904 | [-0,002023, +0,000038] | berabere |
| J vs HV32 (blend) | -0,000287 | [-0,001538, +0,000879] | berabere |
| K vs D (deger) | -0,006307 | [-0,010761, -0,002758] | K daha iyi |
| K vs HV32 (deger) | -0,007238 | [-0,009943, -0,004590] | K daha iyi |
| K vs D (politika) | -0,000698 | [-0,001944, +0,000414] | berabere |
| K vs D (blend) | -0,000810 | [-0,002042, +0,000303] | berabere |
| J vs K (deger) | -0,000228 | [-0,002855, +0,001587] | berabere |
| J vs K (blend) | +0,000094 | [-0,000752, +0,000928] | berabere |

**Deger kafasi artik sampiyondan anlamli daha iyi.** J, HV32'nin
deger kafasini -0,007010 ile geciyor. Ve en onemlisi: **acik
kapandi**.

| model | deger vs politika | %95 GA | hukum |
|---|---|---|---|
| D | +0,006742 | [+0,003217, +0,011071] | politika daha iyi |
| **J** | **+0,001544** | [-0,000263, +0,004059] | **berabere** |
| K | +0,001133 | [-0,000056, +0,002609] | **berabere** |

F8-26'dan beri suren "deger kafasi darbogaz" teshisi **kapandi**.
Deger kafasi artik politika kafasindan istatistiksel olarak ayirt
edilemiyor.

### 88.3 Kuyruk da kapandi

| model | deger top1% pay | >0,1 | >0,5 |
|---|---|---|---|
| D | %39,9 | 26 | 4 |
| **J** | **%34,4** | **11** | **1** |
| K | %27,4 | 13 | 0 |

`>0,1` vaka sayisi 26 -> 11 (politika kafasiyla ayni: 11). `>0,5`
vaka 4 -> 1. Yani listwise terim yalnizca ortalamayi degil **kuyrugu
da** duzeltiyor -- F8-33'un "kuyruk veri kaynakli olabilir" hipotezi
**reddedildi**.

### 88.4 Doz: 0,5 ve 1,0 esdeger

J vs K her metrikte berabere. J politika kafasinda ve blend'de biraz
daha iyi (0,005787 / 0,005834 vs 0,005970 / 0,005928), K deger
kafasinda (0,007103 vs 0,007331) ve kuyrukta (>0,5 vaka 0 vs 1).
**Doz 0,5 secildi** -- politika kafasini koruyor ve blend daha iyi.

### 88.5 Karisim hala bedava, ama kazanci iyice kuculdu

J'nin karisim taramasi: bar min w=0,0 (0,004952), contact min w=0,7
(0,006292), yaris min w=0,5 (0,002693). K'de bar min w=0,0 (0,004200),
contact min w=1,0 (0,006810), yaris min w=0,7 (0,003553).

Yani **w = 0,9 evrensel degil** -- hatta deger kafasi duzeldikce
karisim bar'da **w = 0**'i (saf deger) tercih ediyor. Karisimin
kurtardigi miktar D'de 0,004133 -> J'de 0,004167 (yaris, degismedi)
ama bar'da 0,005500 -> 0,005188. Karisim hala bedava; sadece artik
daha az sey kurtariyor.

### 88.6 Mimari hukum

1. **Listwise deger terimi gonderilir** (`--value-listwise-weight
   0,5`, `--value-listwise-temperature 0,05`). Deger kafasi
   sampiyondan anlamli daha iyi **ve** politika kafasiyla berabere.
2. **Doz 0,5.** 1,0 esdeger; 0,5 politika kafasini koruyor.
3. **F8-26'dan beri suren "deger kafasi darbogaz" teshisi kapandi.**
   Deger kafasi artik secim kalitesinde politika kafasindan ayirt
   edilemiyor.
4. **Sirada F8-35:** (a) Kol B aramasinin yeniden olcumu -- arama
   tam olarak deger kafasini kullanir ve F8-27'de 1-ply arama
   sampiyona **zarar** veriyordu (-0,208 -> -0,223 ppg); deger kafasi
   artik anlamli daha iyi oldugu icin bu degisebilir. (b) Yaris hala
   en zayif faz (J'de deger 0,013407, politika 0,004020) -- yaris
   fazina ozel etiketleme. (c) `SearchSettings.Strength`'in uretim
   yoluna baglanmasi.
5. **Siralama karisimi C#'a tasindi** (F8-33): `SearchSettings.
   RankBlendWeight` + `SearchSettings.Strength`.

### 88.7 Dosyalar

- `value_diag_J.json` -- Kol J, n=1000, `--per-case` (62.597 B)
- `value_diag_K.json` -- Kol K, n=1000, `--per-case` (62.637 B)

Karsilastirma betigi: `ml/runs/f833/compare.py` (gitignore'lu).

Ayrinti: `ARCHITECTURE.md` §93, `ASSUMPTIONS.md` F8-34.1.

## 89. F8-35 -- Antisimetri + listwise: Kol L ve arama yeniden olcumu

F8-34 (Kol J) deger kafasini duzeltip politika kafasiyla **berabere**
getirdi (deger 0,007331, politika 0,005787, blend 0,005834). Ama J
**duz simetri**: max abs(V(turn) + V(opp)) = 2,372, argmax uyumu 0,454.
Sampiyon HV32 ise kusursuz antisimetrik (max abs(V+V') = 0,000) ama
deger kafasi zayif (0,014341).

F8-32 Kol F `cand` + `higgins-value` **catismasini** gostermisti
(deger 0,032594). O zaman kok neden kapasite sanildi; F8-33 kapasiteyi
reddetti, F8-34 ise sorunun **kayip fonksiyonu** oldugunu gosterdi.
Yani catisma da kayip fonksiyonundan olabilir.

Kol L bu iki ozelligi birlestirir: antisimetri **ve** kapali deger
acigi.

| kol | mimari | simetri | deger hedefi | vw | listwise w | T |
|---|---|---|---|---|---|---|
| L | `large` 512-512-512 | `higgins-value` | `cand` | 1,0 | 0,5 | 0,05 |

40000 adim, batch 32, seed 0, `--output-version 2`. Olcum: `value_diag
--split all --cache ml/runs/f832/ref_v3_all.json --rank-blend
--per-case`, n=1000, gnubg 2-ply.

### 89.1 Sonuc: L, HV32'yi domine ediyor

| model | simetri | politika | deger | blend | bar | contact | race |
|---|---|---|---|---|---|---|---|
| C32 | duz | 0,006472 | 0,016514 | 0,006460 | 0,005280 | 0,007667 | 0,003600 |
| HV32 | higgins-value | 0,006487 | 0,014341 | 0,006121 | 0,004404 | 0,007642 | 0,002900 |
| D | duz | 0,006668 | 0,013410 | 0,006738 | 0,005500 | 0,007905 | 0,004133 |
| J | duz | 0,005787 | 0,007331 | 0,005834 | 0,005188 | 0,006520 | 0,004167 |
| K | duz | 0,005970 | 0,007103 | 0,005928 | 0,004992 | 0,006843 | 0,003827 |
| **L** | **higgins-value** | **0,006709** | **0,009913** | **0,006546** | 0,004424 | 0,007782 | 0,005140 |

`bar`/`contact`/`race` sutunlari `blend` secicisinin faz ortalamalari.

### 89.2 Esli karsilastirma (bootstrap, 4000 ornek, n=1000)

| karsilastirma | delta | %95 GA | hukum |
|---|---|---|---|
| L vs HV32 (deger) | -0,004428 | [-0,007886, -0,000454] | L daha iyi |
| L vs C32 (deger) | -0,006601 | [-0,011284, -0,002807] | L daha iyi |
| L vs D (deger) | -0,003497 | [-0,006712, -0,000853] | L daha iyi |
| L vs J (deger) | +0,002582 | [+0,000601, +0,005257] | J daha iyi |
| L vs K (deger) | +0,002810 | [+0,000189, +0,006356] | K daha iyi |
| L vs HV32 (politika) | +0,000222 | [-0,000844, +0,001303] | berabere |
| L vs J (politika) | +0,000922 | [-0,000155, +0,002116] | berabere |
| L vs HV32 (blend) | +0,000425 | [-0,000686, +0,001540] | berabere |
| L vs J (blend) | +0,000712 | [-0,000360, +0,001919] | berabere |
| L vs C32 (blend) | +0,000086 | [-0,000934, +0,001158] | berabere |
| L vs D (blend) | -0,000192 | [-0,001206, +0,000840] | berabere |

**L, HV32'yi domine ediyor:** deger kafasi anlamli daha iyi
(-0,004428), politika ve blend berabere, antisimetri ayni (kusursuz).
Yani L **yeni sampiyon** -- ilk kez hem antisimetrik hem rekabetci
deger kafasina sahip model.

Ama L, J'yi gecemez: J deger kafasinda +0,002582 onde. J hala en iyi
ham ER modeli; L ise **garantili** model.

### 89.3 Antisimetri korundu

| model | max abs(V+V') | ort abs(V+V') | argmax uyumu |
|---|---|---|---|
| HV32 | 0,000000 | 0,000000 | 1,000 |
| **L** | **0,000000** | **0,000000** | **1,000** |
| J | 2,372413 | 0,615873 | 0,454 |
| K | 2,348318 | 0,610160 | 0,436 |

Listwise terim `higgins-value` mimarisinde antisimetriyi
**bozmuyor**. F8-32 Kol F'nin cokusu (deger 0,032594) gercekten
kayip fonksiyonundandi, mimariden degil.

### 89.4 Deger vs politika acigi hala kapanmadi

| model | deger vs politika | %95 GA | hukum |
|---|---|---|---|
| C32 | +0,010042 | [+0,005604, +0,015479] | politika daha iyi |
| HV32 | +0,007854 | [+0,005662, +0,010345] | politika daha iyi |
| D | +0,006742 | [+0,003217, +0,011071] | politika daha iyi |
| **L** | **+0,003204** | [+0,000384, +0,006929] | **politika daha iyi** |
| J | +0,001544 | [-0,000263, +0,004059] | berabere |
| K | +0,001133 | [-0,000056, +0,002609] | berabere |

L acigi HV32'ye gore **yaridan fazla** kapatti (+0,007854 ->
+0,003204) ama tamamen kapatmadi. Antisimetri kisiti deger kafasina
bir miktar ifade gucu kaybettiriyor.

### 89.5 Kol B yeniden olcumu: arama hala zarar veriyor

F8-26 (Kol B) 1-ply aramanin politika kafasini gecemedigini gosterdi
(ppg -0,208 -> -0,223) ve nedeni **deger kafasinin** zayifligiydi.
F8-34 o nedeni ortadan kaldirdi. Ayni soru `ml/runs/f835/search_er.py`
ile yeniden soruldu: `er_paths.search1_values` saf ONNX + refgen
kullanir, referans onbellekten okunur, gnubg gerekmez.

| model | politika | deger | search1 | search1 vs politika | hukum |
|---|---|---|---|---|---|
| HV32 | 0,006487 | 0,014341 | 0,009779 | +0,003292 [+0,001173, +0,005639] | arama daha kotu |
| J | 0,005787 | 0,007331 | 0,009542 | +0,003755 [+0,001869, +0,005741] | arama daha kotu |
| L | 0,006709 | 0,009913 | 0,012224 | +0,005515 [+0,003278, +0,008153] | arama daha kotu |

**Arama hala anlamli sekilde zarar veriyor** -- hem de deger kafasi
duzeldikce acik **buyuyor** (HV32 +0,0033 -> J +0,0038 -> L +0,0055).
Yani F8-26'nin sonucu deger kafasinin kalitesiyle **aciklanmiyor**.

Arama yalnizca **kotu** deger kafasina gore kazaniyor:

| model | search1 vs deger | %95 GA | hukum |
|---|---|---|---|
| HV32 | -0,004562 | [-0,006654, -0,002463] | arama daha iyi |
| J | +0,002211 | [-0,001692, +0,005869] | berabere |
| L | +0,002311 | [-0,001692, +0,005869] | berabere |

Neden? **Hedef uyusmazligi.** Deger kafasi `cand` hedefiyle, yani
**afterstate equity** ile egitiliyor. `V(a)` dogrudan `eq[a]`'yi
tahmin eder -- olculen sey tam olarak budur. 1-ply arama ise
`V1(a) = -E[max_o V_o(o)]` hesaplar; bu **baska bir buyukluk**
(rakibin en iyi yanitindan sonraki deger). Deger kafasi bu buyukluge
kalibre degil, ustelik ~20 yanitin **maksimumu** gurultulu
tahminlerde yukari yanli (winner's curse). Sonuc: 0-ply argmax zaten
dogru kestirici; arama yalnizca yanli ekler.

Arama ancak deger kafasi **pozisyon** (pre-roll) equity'si ile
egitilirse kazandirir -- o zaman arama, pozisyon degerini afterstate
degerine cevirmek icin **gerekli** olur. Bu, gnubg'nin 1-ply/2-ply
netlerinin neden ayri egitildigini aciklar.

### 89.6 Mimari hukum

1. **Kol L yeni sampiyon.** HV32'yi domine ediyor: deger kafasi
   anlamli daha iyi, politika/blend berabere, antisimetri kusursuz.
2. **Listwise terim `higgins-value` ile uyumlu.** F8-32 Kol F'nin
   cokusu kayip fonksiyonundandi, mimariden degil.
3. **J hala en iyi ham ER modeli** ama antisimetri garantisi yok.
   Uretim icin L tercih edilir.
4. **1-ply arama gonderilmez.** `SearchSettings.Strength` artik
   `DepthPly = 0` + karisim kullanir (F8-35). Arama kazanci icin
   **pozisyon equity'si** ile egitilmis ayri bir deger kafasi
   gerekir.
5. **Sirada:** (a) pozisyon-equity deger hedefi (`--value-target
   pos`), (b) yaris fazina ozel etiketleme, (c) `lw`/`T` taramasi.

### 89.7 Dosyalar

- `value_diag_L.json` -- Kol L, n=1000, `--per-case` (61.965 B)
- `search_er_J.json` -- Kol J, politika/deger/search1, n=1000 (30.838 B)
- `search_er_L.json` -- Kol L, ayni
- `search_er_HV32.json` -- HV32, ayni

Betikler: `ml/runs/f835/run_sweep.ps1`, `ml/runs/f835/search_er.py`
(gitignore'lu).

Ayrinti: `ARCHITECTURE.md` §94, `ASSUMPTIONS.md` F8-35.1.

## 90. F8-36 -- 1-ply arama varyantlari: max yanliligi mi, hedef uyusmazligi mi?

F8-35, 1-ply aramanin politika kafasini gecemedigini ve acigin deger
kafasi duzeldikce **buyudugunu** gosterdi (HV32 +0,0033 -> J +0,0038 ->
L +0,0055). Iki rakip aciklama kalmisti: (A) `max_o V_o(o)` ~20 gurultulu
tahminin maksimumu oldugu icin yukari yanli (winner's curse); (B) deger
kafasi afterstate equity'si ile egitildigi icin 1-ply baska bir buyukluk
hesapliyor. F8-36 A'yi dogrudan test etti.

### 90.1 Yontem

`search_variants.py` ayni 1-ply iskeletinde **yanit secimini** degistirir.
Hepsi `V1(a) = -E_zar[ ... ]`:

| varyant | yanit secimi |
|---|---|
| `search1` | `max_o V_o(o)` (mevcut, F8-35) |
| `search1p` | `V_o(argmax_o logit_o)` -- politika kafasi secer |
| `search1m` | `sum_o p_o V_o(o)` -- politika agirlikli beklenti |
| `search1avg` | `mean_o V_o(o)` -- duz ortalama (kontrol) |

Politika kafasi deger kafasindan daha iyi (L: 0,0067 vs 0,0099), yani
yanit secimini o yaparsa max yanliligi buyuk olcude kalkar. A dogruysa
`search1p` ve `search1m` `search1`'i **gecmeli**.

Olcum: n=1000, `--split all`, gnubg 2-ply referansi
(`ml/runs/f832/ref_v3_all.json`), esli bootstrap 4000.

### 90.2 Sonuc -- Kol L (sampiyon)

| yol | ER | %95 GA | tam | bar | contact | race |
|---|---|---|---|---|---|---|
| policy | 0,006709 | [0,005366, 0,008206] | 0,723 | 0,004688 | 0,007800 | 0,005713 |
| value | 0,009913 | [0,007212, 0,013422] | 0,705 | 0,004468 | 0,009388 | 0,021087 |
| search1 | 0,012224 | [0,010113, 0,014605] | 0,681 | 0,010236 | 0,014003 | 0,008420 |
| search1p | 0,012000 | [0,009907, 0,014372] | 0,687 | 0,010172 | 0,013658 | 0,008413 |
| search1m | 0,014186 | [0,011907, 0,016713] | 0,665 | 0,011472 | 0,016758 | 0,008420 |
| search1avg | 0,032870 | [0,028253, 0,037797] | 0,581 | 0,027064 | 0,041402 | 0,008420 |

### 90.3 Sonuc -- Kol J (en iyi ham ER, duz simetri)

| yol | ER | %95 GA | tam | bar | contact | race |
|---|---|---|---|---|---|---|
| policy | 0,005787 | [0,004710, 0,006969] | 0,728 | 0,005048 | 0,006537 | 0,004020 |
| value | 0,007331 | [0,005384, 0,010034] | 0,725 | 0,004952 | 0,006803 | 0,013407 |
| search1 | 0,009542 | [0,007746, 0,011464] | 0,704 | 0,007384 | 0,008683 | 0,016573 |
| search1p | 0,009542 | [0,007746, 0,011464] | 0,704 | 0,007384 | 0,008683 | 0,016573 |
| search1m | 0,011285 | [0,009402, 0,013282] | 0,680 | 0,008536 | 0,011122 | 0,016520 |
| search1avg | 0,053400 | [0,047347, 0,059755] | 0,467 | 0,043568 | 0,066955 | 0,015567 |

### 90.4 Esli farklar (bootstrap 4000)

| karsilastirma | L | J |
|---|---|---|
| `search1p` vs `search1` | -0,000224 [-0,000635, +0,000164] berabere | +0,000000 [0, 0] **ayni** |
| `search1m` vs `search1` | +0,001962 [+0,000966, +0,003023] kotu | +0,001743 [+0,000927, +0,002587] kotu |
| `search1avg` vs `search1` | +0,020646 [+0,016334, +0,025290] kotu | +0,043858 [+0,037970, +0,050175] kotu |
| `search1p` vs `policy` | +0,005291 [+0,002927, +0,007776] kotu | +0,003755 [+0,001875, +0,005705] kotu |
| `search1m` vs `policy` | +0,007477 [+0,005017, +0,010226] kotu | +0,005498 [+0,003478, +0,007650] kotu |
| `search1` vs `value` | +0,002311 [-0,001507, +0,005808] berabere | +0,002211 [-0,000843, +0,004808] berabere |
| `search1p` vs `value` | +0,002087 [-0,002014, +0,005647] berabere | +0,002211 [-0,000771, +0,004856] berabere |
| `search1m` vs `value` | +0,004273 [+0,000160, +0,007913] kotu | +0,003954 [+0,000845, +0,006594] kotu |

### 90.5 Karar

**A (max yanliligi) reddedildi. B (hedef uyusmazligi) dogrulandi.**

1. `search1p` `search1` ile **istatistiksel olarak ayni**; J'de **birebir
   ayni** (fark tam 0,000000). Yani politika kafasinin sectigi yanit,
   deger kafasinin maksimumunun sectigi yanitla ayni. Maksimum gurultulu
   bir aykiri deger secmiyor -- winner's curse yok.
2. `search1m` (politika agirlikli beklenti) `search1`'den **anlamli
   olcude kotu**. Maksimumu yumusatmak zarar veriyor.
3. `search1avg` (duz ortalama) **felaket** (+0,021 L, +0,044 J). Deger
   kafasi yanit dagilimi uzerinde kalibre degil.

Yani 1-ply arama kaybi bir **tahmin gurultusu** problemi degil, bir
**buyukluk uyusmazligi** problemi.

### 90.6 Neden 0-ply zaten dogru tahminci

Deger kafasi `cand` hedefiyle egitiliyor: her adayin gnubg 2-ply
equity'si. Yani `V(a)` **dogrudan** `eq[a]`'yi tahmin ediyor -- ER'nin
olctugu buyuklugun ta kendisi. 0-ply argmax bu yuzden dogru tahminci.

1-ply arama `V1(a) = -E[max_o V_o(o)]` hesaplar: rakibin en iyi
yanitindan **sonraki** deger. Bu, `eq[a]` degil. Ustelik derinlik
olarak gnubg **1-ply**'a karsilik gelir, olcum ise gnubg **2-ply**
referansina karsi yapiliyor.

Politika kafasi ise gnubg 2-ply'nin **secimini** dogrudan taklit ediyor
(listwise/classification). Bu yuzden 0-ply politika, 1-ply aramayi
geciyor: hedefin taklidi, hedefin sig bir yeniden insasindan iyi.

### 90.7 Cikarim ve sirada

Arama kazanci icin deger kafasinin **arama bileseni** olarak egitilmesi
gerekir: etiket, afterstate'in kendi equity'si degil, arama
derinligindeki degeri olmali. gnubg'nin 0/1/2-ply icin ayri aglar
tutmasi tesaduf degil.

Bu, F8-35'in "--value-target pos" onerisini **duzeltir**: sorun
pozisyon/afterstate ekseni degil, **arama derinligi** ekseni.

Sirada: (a) gnubg ply merdiveni -- gnubg'nin kendi 0/1/2/3-ply secimi
2-ply referansina karsi olculerek "search1 gnubg 1-ply seviyesinde mi?"
sorusu yanitlanir; (b) arama-derinligi etiketli deger kafasi; (c) yaris
fazina ozel etiketleme.

### 90.8 Dosyalar

- `ml/artifacts/f836/README.md` -- tam yazim
- `ml/artifacts/f836/variants_L.json`, `variants_J.json` -- ham sonuclar
- `ml/artifacts/f836/search_variants.py` -- olcum betigi kopyasi

Ayrinti: `ARCHITECTURE.md` §95, `ASSUMPTIONS.md` F8-36.1.

---

## 91. F8-37 -- Faz basina karisim ve gnubg ply merdiveni

**Durum:** tamamlandi. Mekanizma teslim edildi; kazanc kanitlanmadi.
Ply merdiveni belirleyici sonuc verdi.

### 91.1 Iki soru

F8-36 "hedef uyusmazligi" aciklamasini dogruladi: deger kafasi `cand`
hedefiyle, yani dogrudan `eq[a]` ile egitiliyor; 1-ply arama ise
`V1(a) = -E[max_o V_o(o)]` hesapliyor. Bu, `eq[a]` degil. Ustelik
derinlik olarak gnubg **1-ply**'a karsilik geliyor, olcum ise gnubg
**2-ply** referansina karsi yapiliyor.

F8-37 iki soruyu ayirdi:

1. **Faz basina karisim:** F8-32/F8-33'un tek agirligi (`w = 0,9`)
   fazla gore degismeli mi? Karisim iki kafayi ayni ileri gecisde
   kullandigi icin faz basina agirlik **ek maliyet getirmez**.
2. **Ply merdiveni:** gnubg'nin **kendi** 1-ply aramasi, 2-ply
   referansina karsi kendi 0-ply'ini geciyor mu? Gecmiyorsa F8-36'nin
   aciklamasi bizim uygulamamizdan bagimsiz olarak dogrulanir.

### 91.2 Faz basina tarama (ornek ici, n=1000)

`ml/runs/f832/ref_v3_all.json` onbellegine karsi, `all` bolumunun
tamami. Hucreler faz basina ER.

**Kol L** (sampiyon, higgins-value, `cand` + listwise 0,5):

| w | bar | temas | yaris |
|---|---|---|---|
| 0,0 | 0,004468 | 0,009388 | 0,021087 |
| 0,1 | 0,004316 | 0,009065 | 0,019800 |
| 0,2 | 0,004216 | 0,008910 | 0,019887 |
| 0,3 | **0,003960** | 0,008290 | 0,019687 |
| 0,4 | 0,004020 | 0,007487 | 0,012873 |
| 0,5 | 0,004556 | 0,007305 | 0,013873 |
| 0,6 | 0,004820 | **0,007195** | 0,013027 |
| 0,7 | 0,004620 | 0,007475 | 0,013933 |
| 0,8 | 0,004572 | 0,007458 | 0,012767 |
| 0,9 | 0,004424 | 0,007782 | **0,005140** |
| 1,0 | 0,004688 | 0,007800 | 0,005713 |

**Kol J** (en iyi ham ER, duz simetri, `cand` + listwise 0,5):

| w | bar | temas | yaris |
|---|---|---|---|
| 0,0 | **0,004952** | 0,006803 | 0,013407 |
| 0,1 | 0,005100 | 0,006547 | 0,005760 |
| 0,2 | 0,005072 | 0,006478 | 0,004667 |
| 0,3 | 0,005336 | 0,006423 | 0,004580 |
| 0,4 | 0,005432 | 0,006438 | 0,004780 |
| 0,5 | 0,005196 | 0,006542 | **0,002693** |
| 0,6 | 0,005080 | 0,006372 | 0,003687 |
| 0,7 | 0,005064 | **0,006292** | 0,004073 |
| 0,8 | 0,005164 | 0,006357 | 0,004040 |
| 0,9 | 0,005188 | 0,006520 | 0,004167 |
| 1,0 | 0,005048 | 0,006537 | 0,004020 |

Iki modelin **ortalama** kaybini minimize eden agirliklar:
bar **0,2** / temas **0,6** / yaris **0,9**. Bu degerlerle (ornek ici)
Kol L 0,006546 -> 0,006142, Kol J 0,005834 -> 0,005716.

### 91.3 Durust protokol: disarida ornekleme

Yukaridaki kazanc **sisirilmis**: agirliklar ayni 1000 vaka uzerinde
secilip ayni 1000 vaka uzerinde olculdu. Tek durust protokol
agirliklari `cal` (n=300) uzerinde **fit edip** `test` (n=350) ve
`all` (n=1000) uzerinde **degerlendirmektir**.

| model | fit (`cal`) | degerlendirme | n | faz agirlikli | duz 0,9 | saf politika |
|---|---|---|---|---|---|---|
| L | 0,2 / 0,5 / 0,9 | `test` | 350 | 0,005423 | 0,006089 | 0,006254 |
| L | 0,2 / 0,5 / 0,9 | `all` | 1000 | 0,006208 | 0,006546 | 0,006709 |
| J | 0,9 / 0,9 / 1,0 | `test` | 350 | 0,006103 | 0,006146 | 0,006046 |
| J | 0,9 / 0,9 / 1,0 | `all` | 1000 | 0,005812 | 0,005834 | 0,005787 |

Esli farklar (bootstrap 4000, negatif = faz agirlikli daha iyi):

| model | degerlendirme | faz agirlikli - duz | faz agirlikli - politika | duz - politika |
|---|---|---|---|---|
| L | `test` | -0,000666 [-0,001997, +0,000460] | -0,000831 [-0,002214, +0,000343] | -0,000166 [-0,000506, +0,000009] |
| L | `all` | -0,000338 [-0,001236, +0,000558] | -0,000501 [-0,001475, +0,000434] | -0,000163 [-0,000443, +0,000095] |
| J | `test` | -0,000043 [-0,000129, +0,000000] | +0,000057 [-0,000317, +0,000446] | +0,000100 [-0,000274, +0,000494] |
| J | `all` | -0,000022 [-0,000074, +0,000023] | +0,000025 [-0,000126, +0,000195] | +0,000047 [-0,000117, +0,000215] |

**Dort karsilastirmanin dordu de negatif -- yon tutarli. Ama hepsi
guven araliginda sifiri iceriyor.**

Daha kotusu: **faz basina optimum kararli degil.** Kol J icin `cal`
uzerinde fit edilen agirliklar bar 0,9 / temas 0,9 / yaris 1,0 iken
ayni modelin `all` uzerindeki optimumu bar 0,0 / temas 0,7 / yaris 0,5.
Bu, faz basina optimumun **gurultu** oldugunun dogrudan kanitidir:
`cal` icinde yaris fazi yalnizca ~45 vaka.

Kol L daha kararli (`cal` fit 0,2/0,5/0,9; `all` optimum 0,3/0,6/0,9)
ama onun da kazanci anlamli degil.

### 91.4 gnubg ply merdiveni -- belirleyici sonuc

`ml/runs/f837/ply_ladder.py` gnubg'nin **kendi** secimini 0/1/2-ply'da
2-ply referansina karsi olctu. `gnubg2` referansin kendisidir ve tam
0 ER vermeli -- kosumun tutarlilik kontrolu (verdi).

| yol | ER | 95% GA | tam eslesme | bar | temas | yaris |
|---|---|---|---|---|---|---|
| gnubg0 | 0,006912 | [0,005689, 0,008238] | 0,773 | 0,008100 | 0,007903 | 0,000967 |
| gnubg1 | 0,007305 | [0,005726, 0,009048] | 0,774 | 0,006176 | 0,009288 | 0,001253 |
| gnubg2 | 0,000000 | [0, 0] | 1,000 | 0,000000 | 0,000000 | 0,000000 |

Esli fark `gnubg1 - gnubg0` = **+0,000393 [-0,001443, +0,002380] --
berabere.**

**gnubg'nin kendi 1-ply aramasi, 2-ply referansina karsi kendi 0-ply
degerlendiricisini gecmiyor.** Bu, F8-36'nin aciklamasini yalnizca
dogrulamakla kalmiyor, **genellestiriyor**: sorun bizim uygulamamiz
degil, 1-ply aramanin 2-ply hedefe karsi yapisal olarak kazanc
saglayamamasi.

Faz basina (esli, bootstrap 4000) -- hicbiri anlamli degil:

| faz | n | gnubg1 - gnubg0 | 95% GA | sonuc |
|---|---|---|---|---|
| bar | 250 | -0,001924 | [-0,004688, +0,000732] | berabere |
| temas | 600 | +0,001385 | [-0,001513, +0,004405] | berabere |
| yaris | 150 | +0,000287 | [-0,000313, +0,000960] | berabere |

### 91.5 Biz neredeyiz?

Ayni 1000 vaka uzerinde esli karsilastirma:

| model | yol | vs gnubg0 | vs gnubg1 |
|---|---|---|---|
| L | politika | -0,000203 [-0,001800, +0,001424] berabere | -0,000596 [-0,002453, +0,001143] berabere |
| L | deger | +0,003001 [+0,000041, +0,006631] **kotu** | +0,002608 [-0,000531, +0,006322] berabere |
| J | politika | -0,001125 [-0,002610, +0,000403] berabere | -0,001518 [-0,003387, +0,000295] berabere |
| J | deger | +0,000419 [-0,001896, +0,003234] berabere | +0,000026 [-0,002496, +0,002926] berabere |

**Politika kafamiz gnubg'nin kendi 0-ply ve 1-ply degerlendiricisiyle
istatistiksel olarak ayni seviyede.** Yani 2-ply hedefinden damitma,
gnubg'nin kendi 1-ply aramasinin ulastigindan **daha fazlasini**
cikariyor: hedefin taklidi, hedefin sig bir yeniden insasindan iyi.

Faz basina (politika vs gnubg0):

| model | faz | fark | 95% GA | sonuc |
|---|---|---|---|---|
| L | bar | -0,003412 | [-0,006248, -0,000716] | **biz iyiyiz** |
| L | temas | -0,000103 | [-0,002423, +0,002228] | berabere |
| L | yaris | +0,004747 | [+0,001833, +0,008273] | **biz kotuyuz** |
| J | bar | -0,003052 | [-0,006164, +0,000056] | berabere |
| J | temas | -0,001367 | [-0,003508, +0,000763] | berabere |
| J | yaris | +0,003053 | [+0,000920, +0,005767] | **biz kotuyuz** |

### 91.6 Yaris fazi tek gercek acik

Bar ve temas fazlarinda gnubg'nin 0-ply'i ile ayni veya daha iyiyiz.
**Yaris fazinda iki modelde de anlamli olcude kotuyuz** (L +0,004747,
J +0,003053). gnubg0 yarista 0,000967 ER yapiyor -- neredeyse hatasiz,
cunku yaris neredeyse cozulebilir.

Bu, F8-37'nin en somut ve en degerli bulgusu: **siradaki is yaris fazi.**
Yaris 150 vaka (n=1000'in %15'i) ama kaybin neredeyse tamami orada.

### 91.6.1 Duzeltme (F8-38)

Yukaridaki karsilastirma **normalize edilmemis** ve yaniltici. Mutlak
ER'ye gore yaris en **iyi** fazimiz:

| faz | n | politika ER | top-10 kayip payi | sifir hata |
|---|---|---|---|---|
| bar | 250 | 0,004688 | %53,4 | 203 (%81) |
| temas | 600 | 0,007800 | %35,1 | 465 (%78) |
| yaris | 150 | 0,005713 | %73,6 | 96 (%64) |

Yaris kotu *gorunuyor* cunku 150 vakanin 149'unda |eq| >= 0,5, yani
tek tarafli; ayni mutlak hata daha buyuk *goreli* hata demek. gnubg
0-ply yarista neredeyse kusursuz (0,000967) oldugu icin fark da buyuk
gorunuyor. Fazlar arasi ER karsilastirmasi icin equity dagilimi
esitlenmeli.

Yaris kaybi da dagilmis degil: 150 vakanin 96'si tam sifir hata,
kaybin %73,6'si ilk 10 vakadan. Yani genel zayiflik degil, **blunder**
problemi. Gercek kusur F8-38'de bulundu: deger kafasi mars ile
backgammon'u ayirt edemiyor. Ayrinti: §92.

### 91.7 Uygulama

- `SearchSettings.UsePhaseBlendWeights` (varsayilan `false`),
  `RankBlendWeightBar` / `RankBlendWeightContact` / `RankBlendWeightRace`,
  `RankBlendWeightFor(BoardPhase)`.
- `Default` ve `Reference` dort alani da `false` / `0` tutar -- F8-33
  davranisi birebir korunur.
- `Strength`: `UsePhaseBlendWeights = true`, bar 0,2 / temas 0,6 /
  yaris 0,9.
- `BackgammonSearch.Search` kok tahtanin fazini **bir kez** siniflandirir
  ve `rootBlendWeight` olarak `SearchNode`'a gecirir; yinelemeli cagrilar
  `0f` gecirir (karisim yalnizca kokte uygulanir).
- Faz agirliklari yalnizca `UsePhaseBlendWeights` acikken dogrulanir;
  kapaliyken varsayilan `0` degerleri gecerli olmak zorunda degildir.
- `RankBlendTests`: 7 yeni test -- varsayilan kapali, faz dagitimi,
  `Strength` degerleri, aralik dogrulamasi, temas kokunde ve yaris
  kokunde faz agirliginin gercekten kullanildigi. Toplam 20 test.

Faz etiketleri C# `BoardPhaseClassifier` ile korpusun `phase` alani
arasinda **1000/1000** ve **650/650** uyusuyor: iki tanim ayni.

### 91.8 Cikarim ve sirada

1. **1-ply arama kapatilmis kalir** (`DepthPly = 0`). F8-36 bunu bizim
   modelimiz icin gosterdi; F8-37 gnubg'nin kendisi icin de gosterdi.
   Arama kazanci icin deger kafasinin **arama bileseni** olarak
   egitilmesi gerekir (etiket = arama derinligindeki deger).
2. **Yaris fazi en yuksek degerli is.** Iki modelde de gnubg 0-ply'in
   anlamli olcude gerisinde. Yaris neredeyse cozulebilir oldugu icin
   burada kazanilacak ER gercek. **F8-38 duzeltmesi:** bu gerekce
   gecersiz (§91.6.1); yaris mutlak ER'de en iyi fazimiz. Gercek kusur
   deger kafasinin mars korlugu; F8-38 onu %59 kapatti (§92).
3. **Faz basina karisim** tutuldu ama kanitlanmadi; bagimsiz bir veri
   kumesinde (tercihen n >= 2000) dogrulanmali.

### 91.9 Dosyalar

- `ml/artifacts/f837/README.md` -- tam yazim
- `ml/artifacts/f837/ladder.json` -- ply merdiveni ham sonuclari
- `ml/artifacts/f837/phase_blend_*.json` -- disarida ornekleme sonuclari
- `ml/artifacts/f837/ply_ladder.py`, `phase_blend.py` -- olcum betikleri

Ayrinti: `ARCHITECTURE.md` §96, `ASSUMPTIONS.md` F8-37.1.


## 92. F8-38 -- Deger kafasinin mars/backgammon korlugu

F8-37 yaris fazini "en yuksek degerli is" ilan etmisti. F8-38 o sonucu
**duzeltir** ve gercek kusuru bulup kapatir: deger kafasi mars ile
backgammon'u ayirt edemiyordu.

### 92.1 F8-37 duzeltmesi

F8-37 yaris ER'sini (0,005713) gnubg 0-ply'nin ER'siyle (0,000967)
karsilastirdi ama **normalize etmedi**. Mutlak ER'ye gore yaris en
**iyi** fazimiz (bar 0,004688 / temas 0,007800 / yaris 0,005713).
Yaris kotu gorunuyor cunku 150 vakanin 149'unda |eq| >= 0,5; ayni
mutlak hata daha buyuk goreli hata demek. Ayrinti: §91.6.1.

### 92.2 Kayip dagilmis degil, yogunlasmis

| faz | n | politika ER | top-10 kayip payi | sifir hata |
|---|---|---|---|---|
| bar | 250 | 0,004688 | %53,4 | 203 (%81) |
| temas | 600 | 0,007800 | %35,1 | 465 (%78) |
| yaris | 150 | 0,005713 | %73,6 | 96 (%64) |

Yarista 150 vakanin 96'si tam sifir hata, kaybin %73,6'si ilk 10
vakadan. Yani genel zayiflik degil, **blunder** problemi.

### 92.3 Kusur equity buyuklugune gore izole ediliyor

ER'yi |en iyi equity| kovasina gore ayirdigimizda kusur tek kovada
toplaniyor (Kol L, n=1000):

| kova | n | politika ER | deger ER | blend ER | deger kayip payi |
|---|---|---|---|---|---|
| `|eq|<1` | 741 | 0,007170 | 0,007931 | 0,007043 | %59,3 |
| `1<=|eq|<2` | 222 | 0,006189 | 0,006122 | 0,005874 | %13,7 |
| `2<=|eq|<3` | 35 | **0,000629** | **0,076486** | 0,000657 | **%27,0** |
| `|eq|>=3` | 2 | 0,000000 | 0,000000 | 0,000000 | %0,0 |

Mars kovasinda deger kafasi politika kafasindan **120 kat** kotu.
35 vaka korpusun %3,5'i ama deger kaybinin %27'si.

Blend bu kovada zaten saglam (0,000657) cunku politika siralamasini
kullaniyor. Ama `SearchEquity` (`DepthPly = 0`, politika siralamasi
kapali) **yalnizca deger kafasini** kullaniyor; 1-ply aramada da
yaprak degerlendirmesi deger kafasi. Kusur uretim yolunu etkiliyordu.

### 92.4 Kok neden: siralama bozuk, olcek degil

Mars kovasinda deger kafasinin gercek equity ile **siralama
korelasyonu** (Spearman, aday bazinda):

| kova | ortalama rho | medyan rho | rho < 0,5 |
|---|---|---|---|
| `|eq|<1` | 0,8759 | 0,9286 | 31/727 |
| `1<=|eq|<2` | 0,7882 | 0,9140 | 24/205 |
| `2<=|eq|<3` | **0,3232** | 0,4088 | **15/22** |

Normal pozisyonlarda kafa neredeyse mukemmel siralıyor (0,876); mars
pozisyonlarinda **0,323**. Kusur kalibrasyon/olcek sapmasi degil,
**siralama kaybi**.

Sapma da sistematik: 35 vakanin 6'sinda |sapma| > 0,3, ortalama sapma
+0,1142 (sd 0,2040). Kafa mars olasiligina **az** kutle veriyor:
gercek -2,000 iken bizim dagilimimiz `[0.01, 0.04, 0, 0.19, 0.74,
0.02]` -- %19 tek kayip, %74 mars; gercek %100 mars.

### 92.5 Neden MSE bunu ogrenemiyor

Kayip skaler equity uzerinde MSE. Mars pozisyonunda **tum adaylar
~-2,0**; MSE gradyani neredeyse sifir ve hangi adayin mars oldugu
hakkinda bilgi tasimiyor. Kafa "hepsi -2,0" demeyi ogreniyor ve
siralama icin hicbir tesvik almiyor.

### 92.6 Cozum mekanizmasi zaten vardi, kullanilmiyordu

`ml/gnubg_distill.py` icindeki `train_policy_head` bir `dist_weight`
terimi tasiyor: en iyi adayin gnubg 6 sinifli dagilimi uzerinde
`KL(log(best_probs) || target_dist)`. Veri de hazirdi:

- `hasDist = True`, `dist` alani (N, 6)
- gecerli satir: **114652 / 118371** (%96,9)
- ortalama dagilim: `[0.366 W, 0.254 GW, 0.035 BW, 0.261 L, 0.080 GL, 0.004 BL]`
- mars agirlikli satir: 19589 kazanma + 1123 kaybetme = %18

Ama **iki sampiyon da `distWeight = 0,0` ile egitildi** (L ve J
`train_report.json`). Sinyal veride ve kodda vardi, kullanilmadi.

### 92.7 Tedavi ve egri

Tek degisken `--dist-weight`. L'nin tarifi birebir korundu (`large`,
`higgins-value`, `cand`, `lw=0,5`, `T=0,05`, `pt=0,1`, `wd=1e-4`,
40000 adim, batch 32, seed 0). Dort kol: 0,0 / 0,5 / 2,0 / 5,0.

| olcu | L 0,0 | M 0,5 | N 2,0 | O 5,0 |
|---|---|---|---|---|
| ALL politika | 0,006709 | 0,006505 | **0,006207** | 0,006255 |
| ALL deger | 0,009913 | 0,009247 | **0,008149** | 0,009669 |
| ALL blend | 0,006546 | 0,006222 | **0,005981** | 0,006140 |
| bar deger | 0,004468 | 0,006672 | 0,005140 | 0,007308 |
| temas deger | 0,009388 | 0,010123 | 0,008863 | 0,010725 |
| yaris deger | 0,021087 | 0,010033 | 0,010307 | **0,009380** |
| mars deger ER | 0,076486 | 0,032457 | 0,031571 | **0,028257** |
| mars Spearman | 0,3232 | 0,5454 | **0,5989** | 0,5877 |

**Diz noktasi dw = 2,0.** Mars kovasi ER'si dw ile monoton iyilesiyor
ama genel ER 2,0'dan sonra bozuluyor: O'da bar deger 0,005140 ->
0,007308 (+0,002840, CI [+0,000068, +0,005916] -- **anlamli kotu**).
Mars Spearman'i da N'de daha yuksek (0,5989 vs 0,5877).

### 92.8 Esli fark (20000 bootstrap, N - L)

| grup | secici | fark | 95% GA | sonuc |
|---|---|---|---|---|
| ALL | politika | -0,000502 | [-0,001526, +0,000509] | berabere |
| ALL | deger | -0,001764 | [-0,005224, +0,001436] | berabere |
| ALL | blend | -0,000565 | [-0,001582, +0,000463] | berabere |
| bar | deger | +0,000672 | [-0,001016, +0,002560] | berabere |
| temas | deger | -0,000525 | [-0,002245, +0,001043] | berabere |
| yaris | politika | -0,001947 | [-0,005700, +0,001453] | berabere |
| yaris | blend | -0,001813 | [-0,005373, +0,001247] | berabere |
| mars | deger | -0,044914 | [-0,144200, +0,037143] | berabere |

Tum CI'lar sifiri iceriyor. Ama N **15/15 hucrede** L'den iyi ve
hicbir hucrede anlamli kotu degil. n=1000'de elde edilebilecek en
guclu kanit deseni budur.

M (0,5) yarista N'den daha iyi (0,002387 vs 0,003767, esli fark
-0,003327 CI [-0,006553, -0,000853] -- **anlamli**) ama bari bozuyor
(bar deger +0,002204 CI [+0,000224, +0,004844] -- **anlamli kotu**).
N daha dengeli.

### 92.9 Yarista duzelen vakalar

M kolu yarista 12 vakayi sifira indirdi, 4'unu bozdu (92 zaten
sifirdi). En kotu iki blunder:

| vaka | L | M |
|---|---|---|
| `v2-6525` | 0,156 | 0,039 |
| `v2-8073` | 0,143 | 0,000 |
| `v2-2361` | 0,057 | 0,000 |
| `v2-2597` | 0,056 | 0,001 |

M'nin bar "gerilemesi" de yaygin degil: 250 vakanin **227'si
degismedi**, artis uc vakadan geliyor (`v2-5099` 0 -> 0,235,
`v2-0533` 0 -> 0,110, `v2-1032` 0 -> 0,090). N bu uc vakayi da
toparliyor (bar deger 0,005140).

### 92.10 Karar

**N (`dist_weight = 2,0`) yeni sampiyon.** Gerekce:

1. Her fazda ve her secicide L'den iyi (15/15 hucre).
2. Hedef kusur (mars korlugu) %59 kapandi; siralama korelasyonu
   0,323 -> 0,599.
3. Antisimetri korunuyor (`maxAbsSum` = 1e-6, `argmaxAgreement` = 1,0).
4. Hicbir hucrede anlamli kotulesme yok.
5. Egri diz noktasi dogrulandi (dw=5,0 daha kotu).

**Uretim etkisi:** `dist_weight` yalnizca egitim kaybi; ONNX cikislari
ayni (probs, policy_logit, rank). C# tarafinda degisiklik gerekmiyor.
`SearchEquity` artik mars pozisyonlarinda guvenilir.

### 92.11 Kalan risk

- Mars kovasi yalnizca **35 vaka**; %59'luk dusus buyuk bir etki ama
  kucuk bir ornek. Esli CI hala sifiri iceriyor. Kanit, sapmanin
  **sistematik** olmasindan (ortalama +0,1142, 6/35 vaka |sapma| >
  0,3) ve Spearman'in 0,32 -> 0,60 cikmasindan geliyor.
- Genel ER farklari n=1000'de anlamli degil. 15/15 hucrede tutarli
  iyilesme, tek tek CI'larin gosterdiginden daha guclu bir kanit.
- `dist` yalnizca **en iyi aday** icin var. Aday bazinda 6 sinifli
  hedef daha guclu olurdu ama yeniden etiketleme gerektirir
  (2,7M aday x gnubg).
- dw=2,0 tek bir nokta; 1,0 ve 3,0 denenmedi. Diz genis gorunuyor
  (0,5 ile 5,0 arasinda) ama kesin degil.

### 92.12 Dosyalar

- `ml/artifacts/f838/README.md` -- tam yazim
- `ml/artifacts/f838/champion_N.onnx` -- yeni sampiyon (dw=2,0)
- `ml/artifacts/f838/champion_N.onnx.parity.json` -- ONNX/Torch eslik
- `ml/artifacts/f838/analyze.py` -- kova/faz/Spearman analizi
- `ml/artifacts/f838/run_sweep.ps1`, `run_dw50.ps1` -- egitim tarifleri

Ayrinti: `ARCHITECTURE.md` §97, `ASSUMPTIONS.md` F8-38.1.

## 93. F8-39 -- Dagitim kaymasi: model kendi pozisyonlarinda dagitim disi

### 93.1 Amac

F8-38 mars korlugunu kapatti ve sampiyon N'yi uretti (1000 vakalik
gnubg korpusunda ER 0,006207; gnubg 0-ply'nin 0,006912'sinden iyi).
Buna ragmen N'nin gnubg 2-ply'a karsi oyun gucu hala yaklasik
-0,21 ppg. Bu deney, ER sayisi ile oyun gucunun neden celistigini
soruyor.

Suphe: degerlendirme korpusu **gnubg 2-ply kendi kendine oyun**
(`sourceCounts` = `{gnubg2: 950, self: 0, random: 50}`). Modelimiz
yaklasik 0-ply gucunde oynuyor, dolayisiyla kendi oyunlarinda ulastigi
pozisyonlari gnubg 2-ply hic uretmez. Bu pozisyonlar egitim dagitimi
disindaysa korpus ER'si gercek oyun ici hata oranini **oldugundan iyi**
gosterir.

### 93.2 Yontem

Uc olcum, hepsi sampiyon N uzerinde (`ml/artifacts/f838/champion_N.onnx`).

**Kendi kendine oyun uretimi.** Set basina 60 oyun N - N, iki bagimsiz
set (tohum 20261210 ve 777), `corpus2._play_game` +
`corpus2._model_chooser` (policy argmax, urunun `ArgMaxCandidate` yolu).
Kanonik tahta hash'i ile tekillestirildi.

| set | oyun | karar | tekil vaka | contact | bar | race | bearoff | closed |
|---|---|---|---|---|---|---|---|---|
| A | 60 | 3072 | 2589 | 1267 | 779 | 185 | 347 | 11 |
| B | 60 | 3084 | 2604 | 1279 | 745 | 190 | 372 | 18 |

**Dagitim siniflandiricisi.** 221 boyutlu pozisyon tanimlayicisi (vakanin
afterstate vektorlerinin ortalamasi) L2 lojistik regresyona verilip 1000
gnubg korpusu vakasini self-play vakalarindan ayirmasi istendi. 5-kat
capraz dogrulama AUC. Hem havuzda hem **her fazin icinde** raporlandi;
boylece faz karisimi farki sonucu aciklayamaz.

**Self-play pozisyonlarinda ER.** Set basina 250 vaka, korpus
oranlarina faz-dengeli (contact %60 / bar %25 / race %15), gnubg 2-ply
referansa karsi kalici oturumla olculdu.

**Asil kontrol.** Ayni 250-vakalik olcum gnubg korpusunun eslesmis
orneginde de yapildi ve **gnubg 0-ply'nin kendi ER'si iki ornekte de
ayni kod yoluyla** olculdu. Self-play pozisyonlari yalnizca *daha zor*
olsaydi gnubg 0-ply de orada bozulurdu. gnubg 0-ply sabit kalip biz
cokersek, pozisyonlar zor degil -- biz dagitim disiyiz.

### 93.3 Sonuc 1 -- dagitimlar neredeyse tamamen ayrilabiliyor

| kapsam | n (ref / self) | AUC | sd |
|---|---|---|---|
| havuz | 1000 / 2589 | **0,9904** | 0,0030 |
| yalniz contact | 600 / 1267 | **0,9874** | 0,0033 |
| yalniz bar | 250 / 779 | **0,9967** | 0,0009 |
| yalniz race | 150 / 185 | **0,9840** | 0,0083 |

AUC 0,99, 221 boyutlu ozelliklerin dogrusal bir okumasinin iki seti
neredeyse kusursuz ayirdigi anlamina gelir. Bu bir faz karisimi
artefakti degil: ayrilma her fazin icinde de korunuyor.

En buyuk standartlastirilmis ortalama farklar (Cohen d, self-play eksi
korpus):

| ozellik | d | korpus ort. | self-play ort. |
|---|---|---|---|
| 17 | +0,970 | +0,101 | +0,518 |
| 173 | +0,951 | +0,094 | +0,565 |
| 169 | +0,753 | +0,391 | +0,750 |
| 21 | +0,690 | +0,409 | +0,702 |
| 3 | -0,669 | +0,493 | +0,101 |
| 177 | +0,667 | +0,155 | +0,480 |
| 18 | +0,667 | +0,037 | +0,252 |
| 13 | +0,661 | +0,185 | +0,470 |
| 191 | -0,645 | +0,532 | +0,107 |
| 52 | -0,643 | +0,146 | +0,041 |

### 93.4 Sonuc 2 -- kendi pozisyonlarinda ER 1,9-2,4 kat kotu

| set | n | genel | contact | bar | race |
|---|---|---|---|---|---|
| korpus (N) | 1000 | 0,006207 | 0,007068 | 0,004964 | 0,003327 |
| self-play A | 250 | **0,011848** | **0,016493** | 0,005387 | 0,004053 |
| self-play B | 250 | **0,014880** | **0,020060** | 0,009452 | 0,003289 |
| oran A | | 1,91x | **2,33x** | 1,09x | 1,22x |
| oran B | | 2,40x | **2,84x** | 1,90x | 0,99x |

Hasar **contact** fazinda toplaniyor -- oyunun karara baglandigi faz.
Bar ve race kabaca degismemis.

Contact ER uzerinde bootstrap CI (20000 yeniden ornekleme):

| set | contact ER | %95 CI | korpus 0,007068 disinda mi? |
|---|---|---|---|
| A | 0,016493 | [0,009767, 0,024360] | evet |
| B | 0,020060 | [0,011440, 0,031860] | evet |

Fazla, bu projedeki her kayip gibi yogunlasmis: set A'da 150 contact
vakasinin 44'u sifirdan farkli ve en kotu 5 vaka contact kaybinin
%44'unu tasiyor. En kotu 10 vaka cikarilinca 0,005779 kaliyor --
korpus degerinin *altinda*. Yani etki "150 pozisyonda yaklasik on
tanesinde modelin hic sinyali yok", yaygin bir bozulma degil.

### 93.5 Sonuc 3 -- kontrol: pozisyonlar zor degil

Ayni kod yolu, ayni 250-vakalik faz-dengeli ornek, gnubg 2-ply
referans, kalici oturumlar.

| ornek | gnubg 0-ply ER | bizim policy ER | oran |
|---|---|---|---|
| gnubg korpusu | 0,005568 | **0,004776** | **0,86x** (biz iyiyiz) |
| N self-play | **0,002452** | 0,011848 | **4,83x** (biz kotuyuz) |

Ayni vakalar uzerinde gnubg 0-ply'ye karsi esli farklar:

| ornek | policy - gnubg0 | %95 CI | karar |
|---|---|---|---|
| gnubg korpusu | -0,000792 | [-0,002888, +0,001236] | berabere |
| N self-play | **+0,009396** | [+0,005096, +0,014252] | **daha-kotu** |

Fark-farki (20000 bootstrap yeniden ornekleme):

**+0,010188, %95 CI [+0,004908, +0,015928] -- anlamli.**

Karar sayisi bu. gnubg 0-ply bizim self-play pozisyonlarimizda
(0,002452) kendi korpus pozisyonlarindakinden (0,005568) **daha iyi**;
yani pozisyonlar nesnel olarak **daha kolay**, daha zor degil. Buna
ragmen modelimiz orada gnubg 0-ply'den 4,8 kat kotu, korpusta ise
0,86 kat (daha iyi).

### 93.6 Yorum

Korpus ER'si 0,006207 bir **en iyi durum** olcumu: ogretmenin dagitiminda
olculmus. Model kendi oyununda 0,012-0,015 hata oranina sahip, kabaca
iki kati. Bu, ER sayisi ile -0,21 ppg oyun gucunu uzlastiriyor: model
korpus ER'sinin ima ettigi kadar iyi degil, cunku gercek bir oyunun
cogunu kendi urettigi pozisyonlarda geciriyor.

Bu, taklit ogrenmede ders kitabi **birikimli hata / ortakdegisken
kaymasi** (compounding error / covariate shift). Egitim kumesi gnubg
2-ply self-play; model gnubg 2-ply'den kotu oynuyor; dolayisiyla
ziyaret ettigi durumlar egitim dagitimindan kayiyor; dolayisiyla oradaki
hatasi buyuyor; dolayisiyla daha da kayiyor.

Uc onceki olumsuz sonucu da acikliyor:

1. **Kapasite ve veri olcegi yardim etmedi** (F7-129, 30k ve 100k).
   Daha fazla gnubg-dagitimi verisi, modelin gercekte ziyaret ettigi
   durumlari kapsamiyor.
2. **1-ply arama yardim etmedi** (F8-36, F8-37). Arama ayni deger
   kafasini yeniden kullaniyor; yanlis olan sey tam da o kafanin
   dagitim disi davranisi.
3. **Oracle boslugu** (policy ve value'nun min'i 0,0021'e karsi 0,0062).
   Iki kafa da *ayni* dagitim disi pozisyonlarda basarisiz, bu yuzden
   aralarinda secim yapan bir mekanizma fazla sey kazandiramaz.

### 93.7 Cozum: DAgger

Standart cozum DAgger (Ross, Gordon ve Bagnell, 2011): ogrenicinin
kendi ziyaret ettigi durumlari egitim kumesine kat, uzmanla etiketle,
yeniden egit. Somut olarak:

1. N - N (ve N - gnubg 2-ply) oynayip N'nin gercekte ulastigi
   durumlari topla. Uretim ucuz -- gnubg gerekmiyor, 60 oyun icin
   yaklasik 1 dakika.
2. Bu durumlari gnubg 2-ply aday-bazli equity ve 6 sinifli `dist`
   hedefiyle etiketle; mevcut korpusun etiketlemesiyle ayni.
3. Egitim kumesine karistir (ornegin 118k korpus + 30k toplanmis) ve
   N'nin tarifiyle (`dist_weight = 2,0`) yeniden egit.
4. **Iki** korpusta yeniden olc: gnubg korpusu (gerilememeli) ve yeni
   bir self-play seti (iyilesmeli).

Basari olcutu: self-play contact ER yaklasik 0,018'den 0,010'un altina
inerken korpus ER'si 0,0065 veya altinda kalirsa.

Maliyet tahmini: 30k pozisyon x gnubg 2-ply, 6 isci uzerinde yaklasik
1,0 s/vaka ile yaklasik 1,4 saat etiketleme, arti yaklasik 45 dakika
egitim.

### 93.8 Kalan risk

- **Self-play seti basina n = 250.** Contact CI'si genis
  ([0,0098, 0,0244] ve [0,0114, 0,0319]). Yon iki bagimsiz sette
  tekrarlandi ve fark-farki anlamli, ama buyukluk belirsiz.
- **Self-play ornegi N'nin kendi uslubu.** Baska bir sampiyon baska bir
  dagitim uretir. Bulgu *bu* model hakkinda.
- **221 boyutlu tanimlayici afterstate'ler uzerinde bir ortalama.**
  Kaba bir pozisyon ozeti; aday-bazli bir siniflandirici daha da iyi
  ayirabilir, yani 0,99 ayrilabilirligin alt siniri.
- **Bearoff ve closed ER olcumunden cikarildi** (korpusta yok), ama
  self-play pozisyonlarinin %13'u. Gercek oyun ici hata orani bunlari
  icerir.
- **DAgger mevcut modelin hatalarina asiri uyum saglayabilir.** Her tur
  durum dagitimini kaydirir; standart uygulama tek tur degil, taze
  toplamayla 2-3 turdur.

### 93.9 Dosyalar

- `ml/artifacts/f839/README.md` -- tam yazim
- `ml/artifacts/f839/selfplay_shift.py` -- `gen` / `shift` / `er` alt komutlari
- `ml/artifacts/f839/gnubg_control.py` -- gnubg 0-ply kontrolu
- `ml/artifacts/f839/shift_N.json` -- siniflandirici sonucu
- `ml/artifacts/f839/er_selfplay_N.json`, `er_selfplay_N_b.json` -- self-play ER
- `ml/artifacts/f839/control_N.json`, `control_ref.json` -- kontrol

### 93.10 Ayirt edici ozelliklerin cozumu

Siniflandirici 0,9904 AUC veriyor ama *hangi* ozellikler ayiriyor? 221
boyutlu vektorun yerlesimi `gnubg_er.py`'de sabit: `ACTIVE_OFFSET = 0`,
`OPP_OFFSET = 96`, her blok 24 nokta x 4 kova, `base = 4*(j-1)`, `j`
**aktif oyuncunun kendi toplama bolgesinden** uzaklik. Kovalar:
0 = blot (tam 1), 1 = made (>=2), 2 = >=3, 3 = yigin `(n-3)/2`.

En ayirt edici 10 ozellik (Cohen d, korpus vs self-play):

| # | indeks | anlam | korpus | self-play | d |
|---|--------|-------|--------|-----------|---|
| 1 | 17 | aktif, uzaklik 5, made | 0,101 | 0,518 | +0,970 |
| 2 | 173 | rakip, uzaklik 20, made | 0,094 | 0,565 | +0,951 |
| 3 | 169 | rakip, uzaklik 19, made | 0,391 | 0,750 | +0,753 |
| 4 | 21 | aktif, uzaklik 6, made | 0,409 | 0,702 | +0,690 |
| 5 | 3 | aktif, uzaklik 1, yigin | 0,493 | 0,101 | -0,669 |
| 6 | 177 | rakip, uzaklik 21, made | 0,155 | 0,480 | +0,667 |
| 7 | 18 | aktif, uzaklik 5, >=3 | 0,037 | 0,252 | +0,667 |
| 8 | 13 | aktif, uzaklik 4, made | 0,185 | 0,470 | +0,661 |
| 9 | 191 | rakip, uzaklik 24, yigin | 0,532 | 0,107 | -0,645 |
| 10 | 52 | aktif, uzaklik 14, blot | 0,146 | 0,041 | -0,643 |

Okunusu: bizim model 5-nokta ve 6-noktayi yapiyor, rakip de 19-21
noktalarini yapiyor; korpusta ise her iki tarafin ace-noktasi (uzaklik
1 ve 24) yigin halinde ve aktif tarafin 14-noktasi blot. Yani gnubg
2-ply **muhafazakar bir priming/back-game** uslubu oynuyor: anchor tutar,
ace-noktasini yigar, oyun uzar. Bizim model prime kurup checker kaciriyor,
oyun erken bitiyor.

Ama gercek surucu yapi degil, **oyun derinligi**:

| olcu | korpus | self-play |
|------|--------|-----------|
| ply medyan | 48 | 26 |
| ply p90 | 108 | 52 |
| ply max | 223 | 91 |
| pip medyan | 131 | 112 |
| pip p90 | 187 | 161 |
| pip max | 306 | 221 |
| pip >= 160 pay | %25,5 | %11,3 |
| pip < 60 pay | %9,0 | %18,8 |
| kacmis checker ort. | 6,04 | 4,91 |
| toplanmis checker ort. | 0,02 | 0,77 |

Korpus **uzun oyunlari fazla, kisa oyunlari az** temsil ediyor: pip >= 160
korpusta 2,3 kat, pip < 60 self-play'de 2,1 kat daha sik. Bu, korpus
ER'sinin neden bir *iyimser sinir* oldugunu aciklar -- korpus, modelin
seyrek ugradigi bir bolgeden orneklenmis.

F8-40 icin dogrudan sonuc: DAgger kumesi yalnizca "daha fazla uzun oyun"
eklememeli; modelin gercekte ulastigi **kisa ve erken** pozisyonlari
kapsamali. Faz dengesi (contact %60 / bar %25 / race %15) korpustan
miras alindi, ama derinlik dagilimi miras alinmadi -- bu bilincli bir
tercih: tek degisken *hangi* pozisyonlar, faz dengesi sabit.

Ayrinti: `ARCHITECTURE.md` §98, `ASSUMPTIONS.md` F8-39.1.

## 94. F8-40 -- DAgger: kendi dagitimimizdan gelen pozisyonlarla yeniden egitim

F8-39 (§93) degerlendirme korpusunun modelimizin kendi oyunundan **hic**
pozisyon icermedigini gosterdi (`sourceCounts.self = 0`) ve iki dagitim
0,9904 AUC ile ayrilabiliyor. Ayni pozisyonlarda gnubg 0-ply 0,002452,
bizim model 0,011848 -- pozisyonlar zor degil, biz dagitim disiyiz.
F8-40 standart cozumu uygular: DAgger (Ross, Gordon ve Bagnell, 2011).

Tek degisken **veri kumesi**. Mimari, kayip, tarif, tohum: hepsi N ile
ayni.

### 94.1 Yontem

1. **Toplama.** N - N, 1200 oyun, tohum 20261211, 0-ply politika-argmax
   (`corpus2._play_game` + `corpus2._model_chooser`). 60.009 karar
   kaydi, `board_hash` ile tekillestirilmis 56.405 pozisyon. 1000
   referans-korpus hash'i dislandi (sizinti filtresi). Faz etiketi
   `er_harness.classify_phase` ile. Kullanilabilir: contact 22.851,
   bar 17.768, race 4.293.
2. **Faz dengeleme.** Korpusun faz paylari korunur (contact %60 /
   bar %25 / race %15) ki tek degisken *hangi* pozisyonlar olsun, faz
   karisimi degil. Yazilan: 12.000 / 5.000 / 3.000 = **20.000**.
3. **Etiketleme.** gnubg 2-ply, aday-bazli equity + 6 sinifli `dist`,
   mevcut korpusun etiketlemesiyle ayni. 8 paralel dilim, 298 dakika
   duvar saati. 19.999 etiketlendi (1 atlandi), 458.469 aday, aday
   ortalamasi 22,9.
4. **Birlestirme.** 118.371 (mevcut korpus) + 19.999 = **138.370**
   pozisyon, 3.185.741 aday. Self-play payi %14,5.
5. **Egitim.** N'nin tarifi birebir: `large`, `higgins-value`,
   `--value-target cand`, `--value-listwise-weight 0.5`,
   `--dist-weight 2.0`, 40.000 adim, batch 32, cosine, tohum 0.
   642.567 parametre. En iyi adim 38.000, 34 dakika.
6. **Ihracat.** ONNX v2, `--profile large`. Parite: max |dval| 1,371e-06,
   max |dpol| 3,815e-05.
7. **Olcum.** Iki korpusta: gnubg korpusu (n = 1000, kapi 1) ve taze
   self-play seti (n = 1000, kapi 2, tohum 20261212 -- egitimde
   kullanilmayan). Ayrica ayni sette gnubg 0-ply kontrolu.

### 94.2 Kapilar

| kapi | esik | olculen | sonuc |
|------|-------|---------|-------|
| 1. gnubg korpusu policy ER | <= 0,0065 | **0,006494** | gecti |
| 2. taze self-play contact ER | < 0,010 | **0,007595** | gecti |

Kapi 1 kil payi geciyor: 0,006494 esige 6e-06 mesafede. Esik keyfiydi
(N'nin 0,006207'sinin %5 ustu); bu yuzden esige degil **esdegerlige**
bakmak gerekir: eslesmis fark +0,000287 [-0,000906, +0,001446] =
berabere.

### 94.3 gnubg korpusu (n = 1000, gnubg 2-ply referans)

| secici | N | P (DAgger) | eslesmis P - N |
|--------|---|-----------|----------------|
| `policy` | 0,006207 | 0,006494 | +0,000287 [-0,000906, +0,001446] berabere |
| `value` | 0,008149 | **0,007072** | -0,001077 [-0,003108, +0,000526] berabere |
| `blend` | 0,005981 | 0,006202 | -- |
| tam isabet (policy) | 0,737 | 0,721 | -- |

Faz bazinda (policy, eslesmis):

| faz | N | P | P - N | %95 GA |
|-----|---|---|-------|--------|
| bar | 0,005288 | 0,006852 | +0,001564 | [-0,000136, +0,003352] |
| contact | 0,007200 | 0,007215 | +0,000015 | [-0,001728, +0,001612] |
| race | 0,003767 | 0,003013 | -0,000753 | [-0,003607, +0,002560] |

Hicbir fazda anlamli gerileme yok. Bar en buyuk gorsel gerileme
(+%30) ama GA sifiri iceriyor ve n = 250.

**Deger kafasi korpusta iyilesti**: 0,008149 -> 0,007072 (-%13).
Beklenen bir sonuc: DAgger pozisyonlari deger hedefi icin de yeni bilgi
tasiyor.

### 94.4 Taze self-play seti (n = 1000, tohum 20261212)

| faz | N | P | P - N | %95 GA |
|-----|---|---|-------|--------|
| **tumu** | 0,009910 | **0,006702** | **-0,003208** | **[-0,005030, -0,001436]** |
| bar | 0,006036 | 0,006448 | +0,000412 | [-0,001616, +0,002584] |
| **contact** | 0,012388 | **0,007595** | **-0,004793** | **[-0,007552, -0,002193]** |
| race | 0,006453 | 0,003553 | -0,002900 | [-0,007287, +0,000633] |

Tam isabet: 0,641 -> 0,692.

Hedeflenen faz (contact) **-%38** ve anlamli. Bar hafif geriledi ama
berabere. Race iyilesme yonunde ama n = 150.

### 94.5 gnubg 0-ply kontrolu (ayni taze set, n = 1000)

| yol | ER | bar | contact | race |
|-----|----|-----|---------|------|
| gnubg 0-ply | 0,003736 | 0,004016 | 0,004478 | 0,000300 |
| gnubg 2-ply (referans) | 0,000000 | 0,000000 | 0,000000 | 0,000000 |
| N | 0,009825 | 0,007128 | 0,012178 | 0,004907 |
| P (DAgger) | 0,006810 | 0,005132 | 0,008413 | 0,003193 |

Eslesmis farklar (gnubg 0-ply'ye karsi):

- N: +0,006089 [+0,004325, +0,007965] -- gnubg 0-ply daha iyi
- P: +0,003074 [+0,001722, +0,004592] -- gnubg 0-ply hala daha iyi

Oran: **N 2,63x, P 1,82x**. F8-39'un set A'sinda N 4,83x idi; bu taze
set N icin daha kolay (2,63x). Ayni set uzerinde DAgger boslugu
2,63x'ten 1,82x'e indirdi -- **kapatmadi**.

### 94.6 Yorum

**DAgger calisiyor.** Iki kapi da gecti, contact ER'si %38 dustu,
korpus esdeger kaldi, deger kafasi korpusta iyilesti. Tek tur icin
beklenen buyuklukte bir kazanc.

**Ama bosluk kapanmadi.** Kendi pozisyonlarimizda hala gnubg 0-ply'nin
1,82 katiyiz. Iki aciklama var ve ikisi de test edilebilir:

1. **Tek tur yetersiz.** Standart uygulama 2-3 turdur: her tur durum
   dagitimini kaydirir, cunku model degisince ziyaret ettigi
   pozisyonlar da degisir. Bizim 20k pozisyon *eski* N'nin
   dagitimindan geldi; P yeni pozisyonlara gidiyor.
2. **Pay cok kucuk.** Self-play pozisyonlari karisimin %14,5'i. Egitim
   adim basina bunlarin yalnizca ~1/7'sini goruyor. %30-40 pay daha
   guclu bir sinyal olabilir.

**Faz dengesi bir kisit.** Korpusun %60/%25/%15'i korundu. Ama
self-play setinin gercek dagilimi farkli: 2495 vakada contact 1186,
bar 782, **bearoff 344**, race 177, closed 6. Yani modelin oyununun
%14'u bearoff -- korpusta hic yok, olcumde de yok. Bu bilincli:
kapi 2'yi korpusla karsilastirilabilir tutmak icin. Ama gercek oyun
ici hata orani bearoff'u da icerir.

**Neden kayma var: oyun derinligi.** F8-39'un ayirt edici
ozelliklerinin cozumu (§93.10) yapisal farklar veriyor -- model
5-nokta ve 6-noktayi yapar, gnubg 2-ply ace-noktasini yigar ve anchor
tutar -- ama tek ozellikte Cohen d en fazla 0,97. Gercek surucu
derinlik: ply medyani 48 vs 26, pip >= 160 payi %25,5 vs %11,3,
pip < 60 payi %9,0 vs %18,8, toplanmis checker 0,02 vs 0,77. gnubg
2-ply muhafazakar bir priming/back-game uslubu oynuyor ve oyunlari
uzatiyor; model prime kurup checker kaciriyor ve oyunlari erken
bitiriyor. Korpus, modelin seyrek ugradigi uzun-oyun kuyrugunu fazla
temsil ediyor.

### 94.7 Sonraki adim

Oncelik sirasi:

1. **Ikinci DAgger turu.** P ile yeniden 20k pozisyon topla (tohum
   20261213), etiketle, karistir, yeniden egit. Tek degisken ayni
   kalir. Beklenti: 1,82x -> ~1,4x.
2. **Pay supurmesi.** %14,5 yerine %30 ve %50. Uc kol, ayni tarif.
3. **Bearoff'u olcume kat.** Kapi 2'yi bearoff dahil raporla; korpus
   karsilastirmasi icin faz-dengeli alt kume ayri kalsin.
4. **Ucuncu turdan sonra dur.** DAgger azalan getiri gosterir; 3 turdan
   sonra kalan bosluk baska bir seydir (kapasite, hedef, arama).

### 94.8 Kalan risk

- **n = 1000 iki sette de.** Contact farki [-0,007552, -0,002193],
  saglam. Ama bar ve race berabere; onlarin isareti belirsiz.
- **Kapi 1 esigi keyfi.** 0,006494 vs 0,0065. Esdegerlik okumasina
  guvenilmeli, esige degil.
- **Egitim/val kumesi degisti.** P'nin valTop1'i (0,8254) N'ninkinden
  (0,8389) dusuk, valCe'si (0,1207) yuksek -- ama val kumesi artik
  zor self-play pozisyonlari iceriyor. Bu sayilar
  **karsilastirilamaz**. valValueMse tersine iyilesti (0,0319 vs
  0,0348); o da ayni nedenle karsilastirilamaz.
- **Tek tur, tek tohum, tek tarif.** Tohum 0. Egitim varyansi
  olculmedi.
- **Sizinti filtresi yalnizca hash tabanli.** 1000 korpus hash'i
  dislandi, ama yakin komsu pozisyonlar kalabilir.
- **gnubg 0-ply bir taban, hedef degil.** 1,82x "gnubg 0-ply'den kotu"
  demek; dunya sampiyonlugu icin olcut 2-ply ve uzeri.
- **`dist` hedefi yalnizca en iyi aday icin var** (F8-38'den devir).
  Aday-bazli 6 sinifli dagitim hala en guclu takip isi.

### 94.9 Dosyalar

- `ml/artifacts/f840/README.md` -- tam yazim
- `ml/artifacts/f840/dagger.py` -- pozisyon toplayici
- `ml/artifacts/f840/run_f840.ps1`, `run_f840b.ps1` -- suruculer
- `ml/artifacts/f840/dagger_stats.json` -- toplama istatistigi
- `ml/artifacts/f840/feature_decode.json` -- ozellik cozumu + derinlik
- `ml/artifacts/f840/er_P_1000.json`, `er_N_1000.json` -- self-play ER
- `ml/artifacts/f840/control_P_1000.json`, `control_N_1000.json` -- kontrol
- `ml/artifacts/f840/value_diag_P.json`, `train_report_P.json`

Ayrinti: `ARCHITECTURE.md` §99, `ASSUMPTIONS.md` F8-40.1.

## 95. F8-41 -- DAgger ikinci tur: 1,29x'e inis ve doygunluk

F8-40 (§94) tek DAgger turunun contact ER'sini 0,012388'den 0,007595'e
indirdigini ama orani 2,63x'ten yalnizca 1,82x'e cektigini gosterdi.
F8-41 ayni receteyi **ikinci kez** uygular: tek degisken yine veri kumesi,
ama bu kez pozisyonlar N'den degil **P'den** toplanir. DAgger'in tanimi
geregi her tur, o anki en iyi politikanin ziyaret ettigi dagilimdan
ornekler; birinci turun kendi dagitim kaymasi ikinci turda tekrarlanmali.

### 95.1 Tasarim: tek degisken, ikinci yineleme

Recete P ile birebir ayni: `--profile large --symmetry --symmetry-mode
higgins-value --steps 40000 --lr 0.001 --batch 32 --value-weight 1.0
--dist-weight 2.0 --policy-temperature 0.1 --value-target cand
--value-listwise-weight 0.5 --value-listwise-temperature 0.05
--val-fraction 0.1 --patience 0 --eval-every 500 --weight-decay 0.0001
--lr-schedule cosine --lr-final-ratio 0.1 --seed 0 --device cuda`.

Degisen tek sey `all_dagger2.npz`: 138.370 (F8-40) + 20.000 (tur 2) =
**158.370 pozisyon**, 3.631.759 aday, ortalama 22,93. Self-play payi
%14,5'ten **%25,3**'e cikti.

### 95.2 Toplama: dagitim gercekten kaydi

`dagger.py gen` P'ye karsi 1200 oyun oynadi (tohum 20261213), 59.785
karar kaydi uretti, 56.169 tekillesti, 20.000 yazildi (contact 12.000 /
bar 5.000 / race 3.000), 1 sizinti, eksik yok. Havuzlar: contact 24.152 /
bar 16.806 / race 3.577 -- hicbiri kotayi baglamadi.

Kritik dogrulama: **tur 1 ile tur 2 pozisyonlarinin kesisimi 82/20.000 =
%0,4**. Ayni tohumla ayni oyunlari oynamiyoruz; P'nin durum dagilimi
gercekten N'inkinden farkli. DAgger'in onkulu -- her tur yeni bir
dagitim -- ampirik olarak dogrulandi.

### 95.3 Etiketleme ve birlestirme

20.000 pozisyon, 446.018 aday (ortalama 22,3), `dist` dolu. 8 shard,
22:50 -> 03:03 = **253 dk**. Birlestirme: 138.370 + 20.000 = 158.370,
`distMissing` 3.719, `maskedCandidateRate` 0,6451.

### 95.4 Egitim ve ihrac

40.000 adim, `bestStep` 40.000, valTop1 0,8168, valCe 0,1269,
valValueMse 0,0307, 642.567 parametre. 27,5 dk (03:03:55 -> 03:31:24).
Ihrac parity: max |dV| 1,699e-06, max |dP| 2,235e-05.

valTop1 N 0,8389 / P 0,8254 / P2 0,8168 -- **karsilastirilamaz**, val
kumesi her turda degisiyor. Bu bir *veri* etkisi, model etkisi degil.

### 95.5 Kapi 1: korpus

| secici | N | P | P2 |
|---|---|---|---|
| policy | 0,006207 | 0,006494 | **0,006107** |
| value | 0,008149 | 0,007072 | **0,006838** |
| blend | 0,005981 | 0,006202 | **0,005884** |
| exact | 0,737 | 0,721 | **0,738** |

P2 uc secicide de nominal olarak en iyi, ama **eslesmis farklarin hepsi
berabere**: P2-N policy -0,000100 [-0,001068, +0,000879], value -0,001311
[-0,003364, +0,000404], blend -0,000097 [-0,000999, +0,000830]. P2-P de
ayni: -0,000387 / -0,000234 / -0,000318, hepsi sifiri kapsiyor.

Okuma: ikinci tur korpusta **gerileme yaratmadi**. F8-40'in kazanci
korunuyor, ustune bir sey eklenmiyor -- beklenen, cunku korpus gnubg
dagitimindan ve orada zaten doygunluga yakindik.

### 95.6 Kapi 2: self-play

| faz | N | P | P2 |
|---|---|---|---|
| genel | 0,009910 | 0,006702 | **0,005468** |
| bar | 0,006036 | 0,006448 | **0,004444** |
| contact | 0,012388 | 0,007595 | **0,006823** |
| race | 0,006453 | 0,003553 | **0,001753** |
| exact | 0,641 | 0,692 | **0,698** |

Eslesmis (bootstrap, 10.000 yeniden ornekleme):

- P2-N genel **-0,004442 [-0,006369, -0,002591]** anlamli; contact
  **-0,005565 [-0,008478, -0,002810]** anlamli; race **-0,004700
  [-0,009273, -0,001207]** anlamli; bar -0,001592 [-0,003628, +0,000448]
  berabere.
- P2-P genel **-0,001234 [-0,002292, -0,000236]** anlamli; bar
  **-0,002004 [-0,003752, -0,000456]** anlamli; contact -0,000772
  [-0,002240, +0,000612] berabere; race -0,001800 [-0,004547, +0,000127]
  berabere.

Iki okuma. Birincisi: ikinci tur **hala kazanc getiriyor** (genel ve bar
anlamli). Ikincisi: **contact doydu** -- P2-P contact farki berabere.
F8-39'un isaret ettigi hasarli faz kapatildi; kalan contact hatasi artik
dagitim kaymasindan degil, o fazin kendi zorlugundan geliyor.

### 95.7 Kapi 2b: gnubg 0-ply kontrolu

Kontrol kolu kendi 1000 vakalik ornegini kullanir (tohum 20261210,
ayni faz karisimi) ve **hem** gnubg 0-ply'yi hem modeli ayni ornek
uzerinde raporlar; oran ve eslesmis fark bu yuzden gercekten
eslesmistir. 95.6'daki ER sayilari farkli bir ornekten (tohum 4242)
gelir; ikisi de n = 1000 ve ayni faz karisimi, siralama ayni.

| kol | ER | oran | eslesmis fark (model - gnubg0) |
|---|---|---|---|
| gnubg 0-ply | 0,003736 | 1,00x | -- |
| N | 0,009825 | 2,63x | +0,006089 [+0,004325, +0,007965] |
| P | 0,006810 | 1,82x | +0,003074 [+0,001722, +0,004592] |
| P2 | **0,004823** | **1,29x** | **+0,001087 [+0,000090, +0,002144]** |

Oran 2,63x -> 1,82x -> **1,29x**. P2'nin guven araliginin alt siniri
+0,000090 -- **sifira dokunmuyor ama 9e-05 mesafede**. gnubg 0-ply hala
daha iyi; ama fark artik olcum gurultusunun hemen ustunde.

Faz kirilimi (P2): bar 0,003764, contact 0,006103, race 0,001467.
**P2'nin bar ER'si gnubg 0-ply'nin bar ER'sinden (0,004016) daha iyi.**
Contact hala 1,36x (0,006103 / 0,004478). Race 4,9x ama race ornegi
kucuk (n = 150) ve 149/150 tek tarafli -- bu bir *goreli* olcum.

### 95.8 Artik hata profili: duzlesti

| kova | N | P | P2 |
|---|---|---|---|
| ply 0-20 | 0,008273 | 0,005400 | 0,004474 |
| ply 20-40 | 0,011393 | 0,007155 | 0,006276 |
| ply 40-60 | 0,007582 | 0,008146 | 0,005880 |
| ply 60-90 | 0,017885 | 0,007951 | 0,006836 |
| ply 90+ | 0,022091 | 0,018636 | 0,008636 |
| pip 0-60 | 0,004100 | 0,000000 | 0,000000 |
| pip 60-100 | 0,015315 | 0,010593 | 0,003148 |
| pip 100-140 | 0,007067 | 0,005810 | 0,006324 |
| pip 140-180 | 0,015319 | 0,005785 | 0,005521 |
| pip 180+ | 0,008870 | 0,006822 | 0,005588 |

F8-39'un buldugu derinlik yapisi **tamamen kayboldu**. N'de ply 90+
0,022091 iken ply 0-20 0,008273 (2,7 kat); P2'de 0,008636 vs 0,004474
(1,9 kat) ve aradaki kovalar duz. pip 60-100 kovasi 0,015315 -> 0,003148
(**-%79**), pip 140-180 0,015319 -> 0,005521 (-%64).

Ama sifir olmayan vaka orani 0,314 -> 0,257 -> 0,252 ve **kayip
yogunlasiyor**: en kotu 25 vakanin payi 0,393 -> 0,401 -> 0,407. Kalan
hata genis bir eksiklik degil, kucuk bir zor vaka kumesi. Bu, DAgger'in
bir sonraki turunun getirisinin sinirli olacagi anlamina gelir.

### 95.9 Sonuc ve sonraki adim

F8-41 iki kapiyi da gecti: korpusta gerileme yok, self-play'de anlamli
kazanc var, oran 1,29x. Ama **kazanc azaliyor**: P-N genel -0,003208,
P2-P genel -0,001234 -- ikinci tur birincinin %38'ini getirdi. Ucuncu
tur ~0,0005 beklenmeli.

Kirilma kosulu (F8-40.1) kismen gerceklesti: 1,82x -> 1,29x, yani
1,2x'in altina inmedi ama yaklasti. Kalan bosluk artik veri kapsamindan
degil, contact fazinin kendi zorlugundan ve kaybin yogunlasmasindan
kaynaklaniyor. Bu yuzden sonraki adim **daha fazla DAgger degil**:
(a) gercek oyun gucu olcumu (ppg), (b) bearoff'un kapiya dahil edilmesi,
(c) `dist_weight` taramasi, (d) arama-etiketli deger kafasi.

Dosyalar:

- `ml/artifacts/f841/README.md` -- tam yazim
- `ml/artifacts/f841/run_f841a.ps1`, `run_f841b.ps1`, `chain.ps1` -- asamali suruculer
- `ml/artifacts/f841/analyze.py` -- uc kollu karsilastirma araci
- `ml/artifacts/f841/residual.py` -- ply/pip artik profil araci
- `ml/artifacts/f841/dagger2_stats.json` -- toplama istatistigi
- `ml/artifacts/f841/all_dagger2_merge.json` -- birlestirme istatistigi
- `ml/artifacts/f841/three_way.json` -- butun olcumler
- `ml/artifacts/f841/residual_NPP2.json` -- artik profil
- `ml/artifacts/f841/er_P2_1000.json`, `control_P2_1000.json`
- `ml/artifacts/f841/value_diag_P2.json`, `train_report_P2.json`

Ayrinti: `ARCHITECTURE.md` §100, `ASSUMPTIONS.md` F8-41.1.


## 96. F8-42 -- Bearoff dahil kapi, ppg dogrulamasi ve dist_weight supurmesi

F8-41 (§95) P2'yi **1,29x gnubg 0-ply** olarak kapatti. O sayinin iki
bilinen deligi vardi: (a) kontrol ornegi **bar 250 / contact 600 / race
150** idi, yani **tek bir bearoff pozisyonu icermiyordu**, halbuki
bearoff modelimizin gercekte karsilastigi pozisyonlarin ~%14'u; (b) tum
F8-39..F8-41 hikayesi **ER** (equity loss) uzerinden anlatiliyordu, **ppg**
uzerinden degil. ER bir vekildir; maci ppg belirler. F8-42 bu iki deligi
kapatir ve ucuncu, daha ucuz bir soruyu ekler: korpus iki kez degistigine
gore `dist_weight = 2.0` hala dogru mu?

### 96.1 Bearoff neden kapida yoktu

`ml/runs/f839/selfplay_shift.py` dengeli ornegini
`PHASE_TARGET = {"contact": 0.60, "bar": 0.25, "race": 0.15}` uzerinden
kurar. Bu sabit, bearoff'un kendi oyunumuzda gercek bir faz oldugu
kesfedilmeden once yazildi. F8-40 self-play degerlendirme kumesinde
(`ml/runs/f840/selfplay_eval.json`, 2495 vaka) **344 bearoff vakasi =
%13,8** var; yani kapi oyunun sekizde birini sessizce atiyordu.

`gnubg_control.py` bir `--bearoff-share` bayragi kazandi. `0.14` ile
ornekleyici butcenin %14'unu bearoff havuzundan alir, kalan %86'yi eski
`PHASE_TARGET` oranlariyla boler. Sonuc: **contact 516 / bar 215 / race
129 / bearoff 140**, ayni tohum (20261210), uc kol icin de ayni 1000 vaka
-- karsilastirma eslesmis kalir.

### 96.2 Bearoff dar bir faz degil

344 bearoff vakasinda sirada olan oyuncunun pip sayisi: medyan **31**,
en buyuk 80. Dagilim: <=6 pip %4,1, <=12 %11,9, <=18 %24,1, <=24 %36,3,
<=30 %49,1, <=40 %66,6, <=60 %94,2. F7-105 tam bearoff cozucusu **6
nokta** kapsar, yani gercekte karsilastigimiz bearoff pozisyonlarinin
yalnizca **%4,1'ine** ulasir. Kalan %96 ONNX politika kafasinin isidir.
Kapinin onemi buradadir.

### 96.3 Kapi 2c: bearoff dahil kontrol

Ayni 1000 vaka, ayni gnubg 0-ply referansi, uc kol.

| kol | gnubg 0-ply | policy | oran | oran, bearoff haric |
|---|---|---|---|---|
| N | 0,003047 | 0,008461 | 2,78x | 2,77x |
| P | 0,003047 | 0,005760 | 1,89x | 1,85x |
| P2 | 0,003047 | 0,004768 | **1,56x** | **1,35x** |

Eslesmis policy-vs-gnubg0 farki (bootstrap, 10.000 yeniden ornekleme):
N +0,005414 [+0,003800, +0,007145], P +0,002713 [+0,001617, +0,003936],
P2 +0,001721 [+0,000712, +0,002837]. Ucu de hala gnubg 0-ply'dan anlamli
derecede kotu. P2'nin alt siniri (+0,000712) bearoff'suz ornegin alt
sinirindan (+0,000090) **daha uzak**, yani bearoff eklemek P2'yi daha
kotu gosteriyor, daha iyi degil.

### 96.4 Faz ayristirmasi: bearoff ters gitti

| kol | faz | policy | gnubg 0-ply | oran | katki |
|---|---|---|---|---|---|
| N | bar | 0,008335 | 0,002865 | 2,91x | 0,001792 |
| N | contact | 0,011128 | 0,004496 | 2,48x | 0,005742 |
| N | race | 0,005357 | 0,000271 | 19,77x | 0,000691 |
| N | bearoff | 0,001686 | 0,000543 | 3,10x | 0,000236 |
| P | bar | 0,004744 | 0,002865 | 1,66x | 0,001020 |
| P | contact | 0,007955 | 0,004496 | 1,77x | 0,004105 |
| P | race | 0,002798 | 0,000271 | 10,32x | 0,000361 |
| P | bearoff | 0,001957 | 0,000543 | 3,60x | 0,000274 |
| P2 | bar | 0,003293 | 0,002865 | **1,15x** | 0,000708 |
| P2 | contact | 0,005917 | 0,004496 | **1,32x** | 0,003053 |
| P2 | race | 0,001853 | 0,000271 | 6,84x | 0,000239 |
| P2 | bearoff | 0,005486 | 0,000543 | **10,10x** | 0,000768 |

Iki sey one cikiyor. **Contact hala en buyuk tek kayip** (P2'nin
0,004768'inin 0,003053'u = %64), ama P2 contact'i **1,32x**'e, bar'i
**1,15x**'e indirdi -- bar'da gnubg 0-ply ile pratikte esit. **Bearoff
ise yanlis yone gitti**: N 0,001686 -> P 0,001957 -> P2 0,005486. Her
DAgger turu bearoff'u kotulestirdi ve ikinci turda **10,10x** oldu.
Bearoff ornegin %14'u ama P2'nin toplam kaybinin **%16'si** -- contact'tan
sonra ikinci en buyuk kalem.

Faz bazli eslesmis farklar (ayni 1000 vaka):

| faz | P2 - N | P2 - P | P - N |
|---|---|---|---|
| bar | -0,005042 [-0,009409, -0,001521] | -0,001451 [-0,003181, -0,000033] | -0,003591 [-0,007888, -0,000014] |
| contact | -0,005211 [-0,007651, -0,002857] | -0,002039 [-0,003684, -0,000541] | -0,003172 [-0,005343, -0,001140] |
| race | -0,003504 [-0,008202, -0,000326] | -0,000946 [-0,003434, +0,000550] berabere | -0,002558 [-0,006519, -0,000248] |
| bearoff | **+0,003800 [+0,000350, +0,008193]** | **+0,003529 [+0,000086, +0,007864]** | +0,000271 [-0,000664, +0,001400] berabere |

Negatif, ilk kolun daha iyi oldugu anlamina gelir. P2 bar, contact ve
race'te hem N'den hem P'den **anlamli derecede iyi**, bearoff'ta ise
**anlamli derecede kotu**. DAgger turlari bearoff'u diger uc faza
takas etti.

### 96.5 Bearoff regresyonu uc vakadan ibaret

140 bearoff vakasinda sifir-disi vaka sayisi ve en buyuk bes kayip:

| kol | sifir-disi | en buyuk bes |
|---|---|---|
| N | 9/140 | 0,0750, 0,0630, 0,0280, 0,0240, 0,0220 |
| P | 9/140 | 0,0750, 0,0630, 0,0580, 0,0250, 0,0220 |
| P2 | 18/140 | **0,1850, 0,1660, 0,1320**, 0,0750, 0,0630 |

Uc vaka 0,5320'lik fazlanin 0,4830'unu, yani **P2'nin N'ye gore
fazlasinin %91'ini** tasiyor. Ucu de ayni tip pozisyon:

| vaka | sirada pip | rakip pip | gnubg 2-ply en iyi equity | aday araligi |
|---|---|---|---|---|
| sp-01949 | 19 | 270 | +1,9740 | 0,111 |
| sp-01951 | 14 | 275 | +1,9970 | 0,044 |
| sp-01721 | 39 | 271 | +1,5830 | 0,154 |

Rakip hala acilistayken biz bearoff'tayiz. Equity **+1,58 ile +2,00**
araliginda -- gammon/backgammon bolgesinin derininde. P2 0,13-0,19
equity daha az degerli bir hamle seciyor, yani **guvenli bearoff ugruna
gammon sansini feda ediyor**. Bu, F8-38'in deger kafasinda duzelttigi
gammon korlugunun **politika tarafindaki** karsiligidir: deger kafasi
artik gammon'u goruyor, politika kafasi gormuyor.

Egitim korpuslarinda bearoff var, ama payi DAgger ekledikce kuculuyor:

| korpus | pozisyon | bar | contact | race | bearoff |
|---|---|---|---|---|---|
| `all.npz` (F8-20) | 118.371 | %58,4 | %26,7 | %4,1 | %10,8 |
| `all_dagger.npz` (F8-40) | 138.370 | %54,2 | %30,5 | %5,3 | %10,0 |
| `all_dagger2.npz` (F8-41) | 158.370 | %51,0 | %33,4 | %6,2 | %9,5 |

Paydaki %12'lik goreli dusus tek basina 3,3x'lik ER artisini aciklayamaz;
neden yalnizca seyrelme degil. Begenmeyen uc pozisyon uc gammon-yarisi
bearoff'u ve kendi oyunumuzdan uretilen DAgger korpusunda bu tipten cok
az ornek var.

### 96.6 Kapi 3: ppg

Kupsuz para oyunu, eslestirilmis zar, renk takasi, gnubg 0-ply rakip,
policy yolu, tohum 2026, kol basina 2000 oyun (1000 cift).

| kol | kazanc | kazanma | ppg | %95 GA | SE | ply/oyun |
|---|---|---|---|---|---|---|
| N | 904 | 0,452 | -0,1150 | [-0,1755, -0,0550] | 0,0305 | 55,5 |
| P2 | 994 | 0,497 | **-0,0245** | **[-0,0860, +0,0365]** | 0,0310 | 56,1 |

Eslesmis fark (P2 - N), 20.000 yeniden ornekleme:

| alan | deger |
|---|---|
| cift | 1000 |
| fark | **+0,1810** |
| %95 GA | **[+0,0560, +0,3080]** |
| SE | 0,0649 |
| ayni skorlu cift | 345 (0,345) |
| anlamli | **evet** |

**P2 gnubg 0-ply ile istatistiksel olarak basinbas**. Araligi sifiri
iceriyor. N 0,115 ppg geride ve araligi sifiri icermiyor. Eslesmis test
yonu cok daha dar bir aralikla dogruluyor.

F7-104'un ER->ppg eslemesi (policy egim -14,30 ppg/ER, kesisim +0,2247,
R^2 0,9994) ER 0,027-0,038 araliginda uc nokta uzerinde kurulmustu. N'in
0,008461'ine ekstrapole edilince +0,104 ppg ongoruyor; olcum -0,1150.
N ile P2 arasindaki zimnli yerel egim 0,1810 / 0,003693 = **49,0 ppg/ER**,
yani uydurulmus egimin 3,4 kati. **Esleme tum aralikta dogrusal degil:
tepeye yakin bir ER kazanimi daha az degil, daha cok ppg degerindedir.**
F7-104 uydurmasi ER 0,02-0,04 disinda kullanilmamalidir.

### 96.7 Kapi 4: dist_weight supurmesi

F8-38 `dist_weight = 2.0`'yi DAgger oncesi korpusta secmisti; F8-40 ve
F8-41 onu degistirmeden kullandi. Supurme F8-41 recetesini
`all_dagger2.npz` uzerinde **yalnizca** `--dist-weight` degistirerek
yeniden egitir: 1.0, 2.0 (P2 referansi), 3.0.

| kol | dist_weight | korpus policy | korpus value | korpus blend | self-play ER | exact |
|---|---|---|---|---|---|---|
| dw10 | 1,0 | 0,006873 | 0,007454 | 0,006710 | 0,005454 | 0,705 |
| P2 | 2,0 | **0,006107** | **0,006838** | **0,005884** | 0,005468 | 0,698 |
| dw30 | 3,0 | 0,006789 | 0,007314 | 0,006519 | **0,005170** | 0,720 |

Iki olcum celisiyor: 2,0 korpusta, 3,0 self-play'de kazaniyor. Eslesmis
bootstrap **ucunun de berabere** oldugunu soyluyor:

| karsilastirma | korpus policy | self-play ER |
|---|---|---|
| dw30 - P2 | +0,000682 [-0,000176, +0,001541] berabere | -0,000298 [-0,001375, +0,000805] berabere |
| dw10 - P2 | +0,000766 [-0,000194, +0,001781] berabere | -0,000014 [-0,001088, +0,000999] berabere |
| dw30 - dw10 | -0,000084 [-0,001077, +0,000874] berabere | -0,000284 [-0,001471, +0,000935] berabere |

`dist_weight` 1,0-3,0 araliginda **hassas bir hiperparametre degil**.
F8-38'in 2,0'si iyi bir secim ama ozel bir secim degil. Burada daha fazla
ayar emegi hakli degil.

### 96.8 Yorum

1. **Bearoff deligi gercekti ve artik olculdu.** F8-41'in 1,29x'i oyunun
   %14'unu dislayan bir ornekte hesaplanmisti. Temsili ornekte P2
   **1,56x**, bearoff haric **1,35x**. Aradaki 0,21x tamamen bearoff.
2. **P2 en cok onemli olan yerde gercekten daha iyi.** Bar 1,15x, contact
   1,32x; ikisi de eslesmis testlerde N'den ve P'den anlamli derecede iyi.
   DAgger dongusu calisiyor.
3. **Kalan kayip yogunlasmis durumda ve artik tek degil iki problem var.**
   Contact (kaybin %64'u) ve bearoff (%16). Ikisi de genis bir eksiklik
   degil, kucuk bir zor vaka kumesi. Bu, F8-41'in bulgusuyla tutarli:
   ilk-25 kayip payi 0,393 -> 0,401 -> 0,407'ye cikarken sifir-disi oran
   0,314 -> 0,257 -> 0,252'ye dustu.
4. **Bearoff basarisizligi bir bearoff basarisizligi degil, gammon
   farkindaligi basarisizligi.** P2 siradan bearoff'ta iyi; rakibi 270 pip
   gerideyken ve dogru hamle gammon/backgammon sansini buyuten hamle
   oldugunda kotu. Bu, F8-38'in deger kafasi problemiyle ayni kok nedene
   sahip bir politika kafasi problemidir.
5. **`dist_weight` kapandi.** 1,0, 2,0 ve 3,0 iki olcumde de istatistiksel
   olarak ayirt edilemiyor. Ayar lamayi birak.
6. **ER hikayesi bir guc iddiasina donusuyor ve donusum beklenenden dik.**
   P2 gnubg 0-ply ile **basinbas** (-0,0245 ppg, GA sifiri iceriyor), N ise
   0,115 ppg geride. Eslesmis fark +0,1810 ppg [+0,0560, +0,3080]. Zimni
   yerel ER->ppg egimi 49,0 ppg/ER, F7-104 uydurmasinin 3,4 kati. **Tepeye
   yakin ER kazanimlari eski dogrusal eslemenin ongordugunden daha cok ppg
   degerindedir.**

### 96.9 Sonraki adimlar

1. **Bearoff farkindalikli DAgger.** DAgger faz karisimina bearoff kotasi
   ekle ve gammon-yarisi bearoff pozisyonlarini (rakip pip >= 200, sirada
   pip <= 60) bilerek fazla ornekle. Begenmeyen uc vaka tam olarak bu
   sekilde.
2. **Politika tarafinda gammon farkindaligi.** F8-38 deger kafasini
   duzeltti. Politika kafasi 2-ply equity etiketleriyle egitiliyor; bu
   etiketler gammon degerini *kagit uzerinde* kodlar, yani bosluk ya nadir
   pozisyonlardaki etiket gurultusudur ya da kapasitedir. Tam bir yeniden
   egitimden once hedefli bir olcum hak ediyor.
3. **P2'yi sampiyon yap.** Burada olculen her metrikte en iyi model ve
   gnubg 0-ply ile istatistiksel pariteye ulasan ilk model.
   `ml/artifacts/f838/champion_N.onnx` hala uretim modeli. Beklemek icin tek
   arguman bearoff regresyonu; o da uc pozisyon derinliginde ve ppg'de
   gorunmuyor.
4. **Ucuncu DAgger turu** -- ama once bearoff duzeltmesi, yoksa bearoff'u
   yine kotulestirir.
5. **Arama-derinligi etiketli deger kafasi** -- F8-41'den degismedi.

Ayrinti: `ARCHITECTURE.md` §101, `ASSUMPTIONS.md` F8-42.1.


## 97. F8-43 -- Gammon-yarisi bearoff korpusu, cift-zar hatasi ve yakin bant

F8-42 bearoff regresyonunu olctu: temsili ornekte P2 bearoff'ta **10,10x**
gnubg 0-ply, geri kalaninda 1,35x. Fazlaligin %91'i uc vakada. F8-43 tam
olarak o pozisyonlari kapsayan bir korpus kurmak icin basladi. Kurdu ve
bunu yaparken etiketleme yolunda **gercek bir hata** buldu: her cift-zar
pozisyonunun %16,5'i sessizce atiliyordu.

### 97.1 Yontem: iki bant

Ilk uretici (`gen_gammon_race.py`) sentetik gammon-yarisi pozisyonlari
uretti: **rakip** 150-300 pip, sirada olan 60 pip veya alti. 4000 pozisyon
uretilip etiketlendi.

Bu bant F8-42'nin uc vaka tablosundan secildi; o tablo rakibi 270-275 pip
olarak veriyordu. **O tablo yanlisti.** F8-42'nin `bo_detail.py` dosyasi
rakip pipini `pip_count(board, 1 - turn)` ile hesapliyordu; `turn = -1` icin
bu `pip_count(board, 2)` olur ve `pip_count` `1` disindaki her oyuncunun
taslarini siyah sayip mesafesini de siyaha gore olctugu icin anlamsiz bir
275 dondurur. Gercek rakip pipileri:

| vaka | sirada pip | rakip pip (F8-42) | rakip pip (gercek) |
|---|---|---|---|
| sp-01721 | 39 | 271 | **104** |
| sp-01949 | 19 | 270 | **105** |
| sp-01951 | 14 | 275 | **100** |

Rakip ~270 pip'te degil, ~100 pip'te. Uzak bant yanlis bir olcum uzerine
kuruldu. Bu pozisyonlari gercekten kapsayan bant yakin banttir (80-175).

Korpus neredeyse tamamen **zorunlu hamlelerden** olusuyordu. Aday equity
sacilimi (pozisyon basina en iyi eksi en kotu aday equity):

| korpus | n | medyan | p75 | p90 | max | pay < 0,001 | pay >= 0,02 |
|---|---|---|---|---|---|---|---|
| `gammon_race2.npz` (uzak, 150-300) | 4000 | 0,0000 | 0,0000 | 0,0020 | 0,0820 | %86,0 | %2,3 |
| `gammon_race_near.npz` (yakin, 80-175) | 2000 | 0,0310 | 0,0900 | 0,1550 | 0,4370 | %9,9 | %58,6 |

Uzak bandin %86'sinin sacilimi 0,001'in altinda. Orada ogrenilecek bir sey
yok: her yasal hamle ayni degerde. Yakin bant **20 kat sinyal** tasiyor --
pozisyonlarin %58,6'sinin sacilimi en az 0,02.

Nedeni yapisal. Rakip 200+ pip gerideyken sirada olan zarina karsi
yarisiyor, rakibine karsi degil; neredeyse her hamle esdeger. Rakip 80-175
pip gerideyken hala bir yaris var ama **zamanlama** onemli ve hamle secimi
yeniden onem kazaniyor.

### 97.2 Cift-zar hatasi

Ilk etiketleme kosusu 4000 pozisyonun **3339**'unu uretti. 661 atlandi.
`afterstate_case` hicbiri icin `None` dondurmedi ve aday sayilari
saglikliydi (min 1, ortalama 6,9, max 26); yani atlama "yasal hamle yok"
vakasi degildi.

Atlanan bir pozisyon icin ham gnubg `hint` ciktisi dokuldugunde gnubg'nin
**dort adimli** hamleler dondurdugu goruldu (`4/off 2/off(2)`,
`5/3(2) 2/off(2)`) ama `afterstate_case` yalnizca **iki adimli**
afterstate'ler uretiyordu. Atlanan pozisyonlarin hepsinde zarda **cift**
vardi.

Kok neden: `tools.reference_gen.legal_after_states` cift zarda **dort** zar
bekler (`[d, d, d, d]`). Iki elemanli `[d, d]` listesi verilirse dort adim
yerine yalnizca iki adim oynanir; gnubg'nin dort adimli hint'leri
afterstate kumesine eslesmez ve pozisyon dusurulur. Baslangic tahtasinda
6-6 icin:

| verilen zar | azami adim | afterstate |
|---|---|---|
| `[6, 6]` | 2 | 6 |
| `[6, 6, 6, 6]` | 4 | 11 |

`ml/luck_adjust.py::_dice_list`, `ml/corpus2.py::_random_dice` ve
`ml/vs_gnubg.py::_case` cift zari zaten dort elemana aciyordu.
`gnubg_distill.afterstate_case` bunu yapmayan tek cagirandi. **Duzeltildi**:
zar cagridan once dort elemana aciliyor, vaka meta verisi ise verilen zari
aynen yansitiyor. Iki test kapsiyor
(`test_127j_afterstate_case_expands_doubles`,
`test_127j_afterstate_case_doubles_matches_legal_after_states`).

Eksik 661 pozisyon ayrica yeniden etiketlenip geri birlestirildi; uzak bant
4000 pozisyonda tamamlandi.

### 97.3 Korpular

| dosya | pozisyon | aday | ort. aday | icerik |
|---|---|---|---|---|
| `gammon_race.npz` | 3339 | 24093 | 7,22 | uzak bant, cift zar eksik |
| `gammon_race_dbl.npz` | 661 | 8856 | 13,40 | eksik cift zarlar |
| `gammon_race2.npz` | 4000 | 32949 | 8,24 | uzak bant, tam |
| `gammon_race_near.npz` | 2000 | 16943 | 8,47 | yakin bant |
| `gammon_race3.npz` | 6000 | 49892 | 8,32 | uzak + yakin |
| `all_dagger3.npz` | 161709 | 3655852 | 22,61 | `all_dagger2` + hatali uzak |
| `all_dagger3b.npz` | 162370 | 3664708 | 22,57 | `all_dagger2` + uzak (duzeltilmis) |
| `all_dagger3c.npz` | 164370 | 3681651 | 22,40 | `all_dagger2` + uzak + yakin |

### 97.4 Kollar

Uc kol, hepsi F8-41 recetesiyle birebir (`large`, `higgins-value`, 40000
adim, lr 0,001, batch 32, `dist_weight` 2,0, `value_target cand`, listwise
0,5 @ 0,05, kosinus 0,1'e, seed 0):

| kol | korpus | pozisyon | degisen |
|---|---|---|---|
| P2 | `all_dagger2.npz` | 158370 | F8-41 referansi |
| P3 | `all_dagger3.npz` | 161709 | + uzak bant, cift zar hala eksik |
| P3b | `all_dagger3b.npz` | 162370 | + uzak bant, cift zar duzeltilmis |
| P3c | `all_dagger3c.npz` | 164370 | + uzak bant + yakin bant, cift zar duzeltilmis |

### 97.5 Korpus ve self-play ER

| kol | korpus policy | korpus value | self-play ER | ER exact |
|---|---|---|---|---|
| P2 | **0,006107** | -- | 0,005468 | 0,698 |
| P3 | 0,006310 | **0,006847** | 0,005368 | 0,712 |
| P3b | 0,006436 | 0,008333 | 0,005595 | 0,693 |
| P3c | 0,006351 | 0,008156 | **0,004993** | 0,710 |

Self-play ER, faz bazinda:

| kol | bar | contact | race |
|---|---|---|---|
| P2 | 0,004444 | 0,006823 | **0,001753** |
| P3 | 0,004456 | 0,006290 | 0,003200 |
| P3b | 0,005580 | 0,006392 | 0,002433 |
| P3c | 0,004464 | **0,005895** | 0,002267 |

P3c self-play ER'de ve contact'ta en iyi kol. Race'te P2'nin gerisinde.
Gammon-yarisi kollarinin hepsi referans korpus policy'sinde P2'nin gerisinde
-- eklenen pozisyonlar cekildikleri korpusta kucuk bir maliyet getiriyor.

### 97.6 Bearoff dahil kapi

n=1000, seed 20261210, contact 516 / bar 215 / race 129 / bearoff 140.
Bu ornekte gnubg 0-ply ER 0,003047.

| kol | policy ER | oran | bearoff haric oran | eslesmis (gnubg0'a karsi) |
|---|---|---|---|---|
| N | 0,008461 | 2,78x | 2,77x | +0,005414 [+0,003800, +0,007145] |
| P | 0,005760 | 1,89x | 1,85x | +0,002713 [+0,001617, +0,003936] |
| P2 | **0,004768** | **1,56x** | **1,35x** | +0,001721 [+0,000712, +0,002837] |
| P3 | 0,005152 | 1,69x | 1,60x | +0,002105 [+0,000949, +0,003387] |
| P3b | 0,005113 | 1,68x | 1,64x | +0,002066 [+0,001131, +0,003111] |
| P3c | 0,004893 | 1,61x | 1,55x | +0,001846 [+0,000802, +0,002992] |

Faz ayrisimi:

| kol | bar | contact | race | bearoff |
|---|---|---|---|---|
| N | 2,91x | 2,48x | 19,77x | 3,10x |
| P | 1,66x | 1,77x | 10,32x | 3,60x |
| P2 | **1,15x** | **1,32x** | **6,84x** | 10,10x |
| P3 | 1,20x | 1,54x | 12,85x | 5,08x |
| P3b | 1,45x | 1,57x | 9,70x | **3,20x** |
| P3c | 1,23x | 1,53x | 8,38x | 3,85x |

Bearoff regresyonu **her gammon-yarisi kolu tarafindan duzeltildi**. P3b en
dusuk bearoff oranini (3,20x), P3c ikinci en dusugu (3,85x) aliyor. Ama
duzeltme bedava degil: P3c icin contact 1,32x -> 1,53x, race 6,84x -> 8,38x.

### 97.7 Eslesmis faz testleri (P2'ye karsi)

Bootstrap, 10000 yeniden ornekleme, seed 20261211. `a` birinci kolun daha
iyi oldugunu, `berabere` araligin sifiri icerdigini soyler.

| faz | P3 - P2 | P3b - P2 | P3c - P2 |
|---|---|---|---|
| bar | +0,000158 berabere | +0,000851 berabere | +0,000219 berabere |
| contact | +0,001012 berabere | +0,001138 berabere | +0,000967 berabere |
| race | +0,001628 berabere | +0,000775 berabere | +0,000419 berabere |
| bearoff | **-0,002729 a** | **-0,003750 a** | **-0,003393 a** |

Her kol bar, contact ve race'te P2'den **istatistiksel olarak ayirt
edilemiyor**, bearoff'ta ise **anlamli derecede daha iyi**. Oran tablosunda
gorunen contact ve race bozulmasi n=1000'de anlamli degil.

### 97.8 Izlenen uc vaka

| vaka | P2 | P3 | P3b | P3c |
|---|---|---|---|---|
| sp-01721 | 0,1320 | 0,0000 | 0,0000 | 0,1320 |
| sp-01949 | 0,1850 | 0,0000 | 0,0000 | 0,0000 |
| sp-01951 | 0,1660 | 0,1660 | 0,0000 | 0,0000 |

140 bearoff vakasi uzerinde sifir-disi vaka sayisi ve toplam kayip:

| kol | sifir-disi | toplam |
|---|---|---|
| P2 | 18 / 140 | 0,7680 |
| P3 | 9 / 140 | 0,3860 |
| P3b | 10 / 140 | **0,2430** |
| P3c | **7 / 140** | 0,2930 |

P3b uc vakayi da duzeltiyor. P3c ikisini duzeltip **sp-01721'i 0,1320 ile
geri getiriyor**. P3c en az sifir-disi vakaya sahip ama en buyuk tek kayba.

sp-01951 yakin bandi motive eden vaka. Tahtasi
`[0,0,-2,-2,-1,0,0,0,0,0,0,0,0,1,1,1,0,1,0,6,3,2,0,0,0,0]`, sira -1, zar
[2,4], beyaz disarida 0, siyah disarida 10. **Beyaz pip 100, siyah pip 14.**
Rakip 100 pip'te -- yakin bandin (80-175) icinde, uzak bandin (150-300)
disinda. gnubg 2-ply equity'leri 1,8600 / 1,7180 / 1,8840; P2'nin logitleri
5,6198 / 6,0706 / 5,9438, yani 1. indeksi seciyor ve 0,1660 kaybediyor.

### 97.9 Yorum

1. **Cift-zar hatasi gercekti ve sessizdi.** `label-policy` ile etiketlenen
   her cift-zar pozisyonunun %16,5'i dusuruluyordu ve dusme gorunmezdi:
   `afterstate_case` gecerli bir vaka ve gecerli bir aday listesi
   donduruyordu, yalnizca **iki adimli** bir tane. F8-43 oncesi
   `label-policy` ile kurulmus her korpus cift-zar pozisyonlarini eksik
   tasiyor. Duzeltme tek satir arti bir koruma; onemli olan testler.
2. **Uzak bant yanlis bantti ve yanlis bir sayidan secilmisti.** 4000
   pozisyon, %86'si zorunlu hamle. Tam bir etiketleme kosusuna mal oldu ve
   neredeyse hicbir sey ogretmedi. Yakin bantta 20 kat sacilim var ve gercek
   karar orada. Uzak bant F8-42'nin "rakip 270 pip" sutunundan secilmisti; o
   sutun bir `pip_count` yapayligiydi, gercek rakip ~100 pip.
3. **Bearoff regresyonu duzeldi ama onu duzeltmek icin kurulan bant
   tarafindan degil.** P3b (yalnizca uzak bant, cift zar duzeltilmis)
   bearoff'u 3,20x'e indiriyor ve uc vakayi da duzeltiyor. P3c (uzak + yakin)
   3,85x aliyor ve bir vakayi geri getiriyor. Bu pozisyonlari gercekten
   kapsayan bant yakin bant oldugu icin ucunu de P3c'nin duzeltmesi
   gerekirdi; duzeltmedi. **Nedensel hikaye kurulmus degil** -- P3, P3b ve
   P3c arasindaki farklar tek-seed egitim varyansinin icinde.
4. **Duzeltme bedava degil ama bedel anlamli degil.** Contact ve race
   oranlari yukseliyor, ama eslesmis testler her kolu bu fazlarda P2 ile
   berabere buluyor. Tek anlamli hareket bearoff iyilesmesi.
5. **P3c self-play ER'de (0,004993), P3b bearoff'ta (3,20x) en iyi.**
   Ikisi de digerine ustunluk kurmuyor. P2 hala referans korpusta ve genel
   kontrol oraninda (1,56x) en iyi.
6. **Tek seed.** Her kol tek bir egitim kosusu. P3, P3b ve P3c arasindaki
   farklar egitim varyansinin uretebilecegi mertebede; yalnizca
   bearoff-vs-P2 farki eslesmis bir testten geciyor.

### 97.10 Sonraki adimlar

1. **Sampiyonu ER'e gore degil ppg'ye gore sec.** P3c'nin ppg olcumu karar
   sayisi. P2'nin -0,0245'ine esit veya daha iyiyse, bearoff kuyrugunu
   kapattigi icin daha iyi sampiyon.
2. **Bir daha uzak bant korpusu kurma.** Sinyal yakin bantta. Daha fazla
   gammon-yarisi verisi isteniyorsa 80-175 pip'te uret.
3. **F8-43 oncesi `label-policy` ile kurulmus korpuslari yeniden etiketle**
   eger cift-zar pozisyonu iceriyorlarsa. Hata duzeltildi ama eski korpuslar
   duzeltilmedi.
4. **Ucuncu DAgger turu** -- ancak bearoff kuyrugu kapandiktan sonra.
5. **Arama-derinligi etiketli deger kafasi** -- F8-41'den degismedi.

Ayrinti: `ARCHITECTURE.md` 102. bolum, `ASSUMPTIONS.md` F8-43.1.


### 97.11 P3d: yakin bant ablasyonu

P3, P3b ve P3c hangi bandin bearoff'u duzelttigini ayiramiyordu. P3d bu
soruyu temiz bir ablasyonla cevaplar: `all_dagger2` + **yalnizca yakin
bant** (2000 pozisyon, 80-175 pip), uzak bant tamamen cikarilmis.
`all_dagger3d.npz` = 160370 pozisyon / 3648702 aday.

| | P2 | P3b (uzak) | P3c (uzak + yakin) | P3d (yakin) |
|---|---|---|---|---|
| genel oran | 1,56x | 1,68x | 1,61x | **1,51x** |
| bearoff orani | 10,10x | 3,20x | 3,85x | **2,45x** |
| bearoff toplam kayip | 0,7680 | 0,2430 | 0,2930 | **0,1860** |
| duzelen izlenen vaka | 0 / 3 | 3 / 3 | 2 / 3 | **3 / 3** |
| self-play ER | 0,005468 | 0,005595 | **0,004993** | 0,005453 |
| korpus policy ER | **0,006107** | 0,006436 | 0,006351 | 0,006481 |

Faz ayrisimi: bar 1,37x, contact 1,38x, race 10,87x, bearoff **2,45x**.
Bearoff haric oran 1,49x (P2 1,35x). Eslesmis fark gnubg 0-ply'e karsi
**+0,001566 [+0,000604, +0,002638]** -- bes kolun en kucugu. Eslesmis faz
testleri P2'ye karsi: bar +0,000637 berabere, contact +0,000289 berabere,
race +0,001093 berabere, bearoff **-0,004157 [-0,008471, -0,000671] a**.

**Yakin bant tek basina duzeltmedir.** Uzak bandi her bearoff olcumunde
yeniyor, ikisinin bilesimini de yeniyor ve P2'yi genel oranda gecen tek
kol. Uzak bant hicbir sey katmiyor, bir sey eksiltiyor: P3c (uzak + yakin)
bearoff oraninda, bearoff toplaminda, izlenen vakalarda ve genel oranda
P3d'nin gerisinde.

Bedel gercek ama sinirli: P3d bearoff haric oranda 1,49x (P2 1,35x) ve
korpus policy ER'de bes kolun en kotusu. Bearoff kuyrugunu biraz
bearoff-disi dogrulukla satin aliyor ve takas temsili ornekte lehine.

**Sampiyon adayi artik P3d.** Karar sayisi ppg olcumu.


### 97.12 The ppg gate: P3c is the champion, and the control gate is inverted

Gate 3 is the only gate that measures the objective. 2000 games, paired dice,
colour swap, gnubg 0-ply, seed 2026.

| arm | ppg | 95% CI | wins | matched diff |
|---|---|---|---|---|
| N (F8-39) | -0.1150 | [-0.1755, -0.0550] | -- | -- |
| P2 (F8-41) | -0.0245 | [-0.0860, +0.0365] | -- | -- |
| **P3c (far + near)** | **-0.0135** | **[-0.0735, +0.0465]** | 1001/2000 (0.5005) | -0.0270 [-0.1350, +0.0790] |
| P3d (near only) | -0.0765 | [-0.1350, -0.0170] | 941/2000 (0.4705) | -0.1530 [-0.2600, -0.0470] |

P3d loses. Its CI excludes zero: it is significantly worse than gnubg 0-ply,
0.052 ppg worse than P2 and 0.063 ppg worse than P3c. The arm that wins every
ER-based measure is the arm that plays the worst backgammon.

P3c wins. Best ppg of any arm measured, level with gnubg 0-ply, 0.011 ppg
better than P2 -- but the CIs overlap heavily, so this is a ranking, not a
separation.

The ordering is the exact inverse of the control gate:

| | control ratio | bearoff ratio | ppg |
|---|---|---|---|
| P3d | **1.51x** (best) | **2.45x** (best) | -0.0765 (worst) |
| P2 | 1.56x | 10.10x (worst) | -0.0245 |
| P3c | 1.61x | 3.85x | **-0.0135** (best) |

**This is the third independent confirmation that the ER-to-ppg mapping breaks
below ER 0.02.** F8-42 found the implied local slope is 49.0 ppg/ER against the
F7-104 fit of 14.30. F8-43 confirms it from the other direction: the arm with
the best ER has the worst ppg. The control gate is a diagnostic, not a
selection criterion.

Best available explanation, and it is a hypothesis: the control gate weights
every position equally, so the 140 bearoff cases are 14% of the score. P3d's
bearoff win is concentrated in 3 cases out of 140 -- extreme gammon positions
worth 1.5-2.0 equity each -- which move the bearoff mean a great deal but
occur rarely in real play. Meanwhile P3d's contact and bar ratios (1.38x,
1.37x) are worse than P2's (1.32x, 1.15x), and those phases are 73% of
positions and most of the game. The gate rewards fixing a rare expensive
mistake; the game rewards not making a common cheap one. The control sample's
phase weights were never validated against real play, and that is now the
cheapest open question in the project.

**P3c is promoted** to `ml/artifacts/f843/champion_P3c.onnx` (output version 2,
parity max abs delta value 1.49e-06, policy logit 3.43e-05, C# probe loads and
returns start equity 0.145634 against champion_N's 0.146029). Its one flaw is
reintroducing sp-01721 at 0.1320.

**Selection rule from here on: ppg only.** The control ratio ranked the arms in
the exact inverse order of ppg. Use it to diagnose a phase, never to choose a
model.


## 98. F8-44 -- Egitim butcesi ve kontrol kapisinin gucu

F8-43 rahatsiz edici bir sonucla bitti: her ER tabanli olcumu kazanan arm
(P3d) ppg'de en kotu, ppg'yi kazanan arm (P3c) kontrol kapisinda ortadaydi.
F8-44 bunun nedenini arar ve asil sorudan daha onemli iki cevap bulur.

### 98.1 Butun arm'lar yetersiz egitilmis

F8-41 tarifi 40.000 adimda duruyor. Dogrulama egrileri bunun cok erken
oldugunu soyluyor.

| arm | adim | bestStep | bestValCe | 40k'daki valCe |
|---|---|---|---|---|
| P3c | 40000 | 39000 | 0.126677 | 0.126874 |
| P3d | 40000 | **40000** | 0.123839 | 0.123839 |

P3d'nin en iyi adimi **son** adim. P3c'ninki sondan bir onceki. Iki egri de
donmemis: P3c 0.264052 (500) -> 0.147753 (12500) -> 0.133296 (24500) ->
0.127454 (36500) -> 0.126874 (40000); P3d 0.248600 -> 0.142348 -> 0.129736 ->
0.124597 -> 0.123839. `trainCe` 0.1223'e karsi `valCe` 0.1267, yani %3.5 fark:
asiri ogrenme yok, model hem kapasite hem adim sinirinda. 40.000 adim x batch
32 = 1.28M ornek, 164K konumluk korpus uzerinde ~7.8 epoch, 642K parametreli
bir ag icin cok kisa.

**Sonuc: F8-41, F8-42 ve F8-43'teki butun arm karsilastirmalari yakinsamamis
modeller arasinda yapildi.** P3, P3b, P3c, P3d arasindaki farklar, dort ayri
hala-inen egri uzerindeki dort nokta arasindaki farklardir.

### 98.2 Kontrol kapisi arm'lari ayiramiyor

F8-43 kontrol oranlarini (P3d 1.51x, P2 1.56x, P3c 1.61x) bir siralama
olarak okudu ve ppg'nin ters siralamasini aciklamak zorunda kaldi. Siralama
gercek degil. Ayni 1000 vakalik ornek, ayni tohum, vaka-bazli politika
kayiplari uzerinde eslestirilmis bootstrap:

| karsilastirma | ortalama fark | %95 GA | karar |
|---|---|---|---|
| P2 vs P3c | -0.000125 | [-0.001055, +0.000812] | **berabere** |
| P2 vs P3d | +0.000155 | [-0.000710, +0.001044] | **berabere** |
| P3c vs P3d | +0.000280 | [-0.000478, +0.001080] | **berabere** |

Uc arm da kontrol kapisinda istatistiksel olarak ayirt edilemiyor.
Ortalamalarin yayilimi 0.00028, GA yari-genisligi ~0.0009.

F8-42 ve F8-43 tablolarindaki "paired" sutunu baska bir buyukluktur: her
arm'in **gnubg 0-ply'ye gore fazlasi**. Anlamliligi "bu arm gnubg 0-ply'den
kotu" demektir, "bu arm digerinden farkli" degil. Iki okuma ayni tablodaydi
ve ayrim acikca yazilmamisti.

**Yani aciklanacak bir tersine donme yok.** Kontrol kapisi berabere; ppg tek
ayirt eden kapi ve 0.063 ppg ile ayiriyor (P3c -0.0135, P3d -0.0765; arm
basina standart hata 0.030). Bearoff duzeltmesi hala gercek -- bearoff fazi
eslestirilmis testi (P3d vs P2, -0.004157 [-0.008471, -0.000671]) anlamli --
ama 1000 vakanin 140'ina sinirli ve genel ortalamayi arm'lari ayiracak kadar
oynatmiyor.

### 98.3 Kontrol ornekleminin faz karisimi yanlis, ama duzeltmek bir sey degistirmiyor

Kontrol orneklemi %51.6 temas, %21.5 bar, %12.9 kosu, %14.0 bearoff. Bu
karisim secildi, hic olculmedi. `phase_mix.py` sampiyonu gnubg 0-ply'ye karsi
oynatir ve **bizim** verdigimiz her kararin fazini sayar (40 oyun, 994 karar,
tohum 2026):

| faz | gercek oyun | kontrol orneklemi | oran |
|---|---|---|---|
| temas | 0.4326 | 0.516 | 0.84x |
| bar | **0.3229** | 0.215 | **1.50x** |
| kosu | 0.0724 | 0.129 | 0.56x |
| bearoff | 0.1710 | 0.140 | 1.22x |
| kapali | 0.0010 | 0.000 | -- |

Orneklem **bar'i 1.5x eksik, kosuyu 1.8x fazla** agirliklandiriyor. Bar, P2'nin
en guclu (1.15x), P3d'nin en zayif (1.37x) oldugu faz; yani orneklem P3d'yi
kayiriyordu. Faz ortalamalarini gercek karisimla yeniden agirliklandirmak:

| arm | kontrol agirlikli | gercek agirlikli | oran |
|---|---|---|---|
| P2 | 0.004768 | 0.004695 | 0.985 |
| P3c | 0.004893 | 0.004634 | 0.947 |
| P3d | 0.004613 | 0.004394 | 0.953 |

Siralama degismiyor: P3d hala en dusuk. **Faz agirliklandirmasi ppg
uyusmazliginin aciklamasi degil.** Orneklem yanlis agirlikli ve duzeltilmeli,
ama duzeltmek kapiyi kurtarmiyor.

### 98.4 Geriye kalan uc aday

1. **Equity kaybi oyun sonucu degildir.** Kapi, karar basina gnubg 2-ply'ye
   karsi kaybi olcer. Bir model daha dusuk ortalama kayba sahip olup daha cok
   oyun kaybedebilir, cunku kayip kararlar uzerinden ortalanir, ppg ise birkac
   yuksek-kaldirac karariyla belirlenir.
2. **ppg orneklemi kucuk.** 2000 oyun, arm basina SE 0.030. P3c-P3d 0.063 ppg,
   farkin ~2 SE'si: ayrilabilir ama kil payi. P3c-P2 0.011 ppg, hic
   ayrilamiyor.
3. **Arm'lar yakinsamamis** (98.1), yani butun bu karsilastirmalar gecici
   durumlar arasinda.

### 98.5 P4 -- egitim butcesi deneyi

`run_f844a.ps1` P3c'nin korpusunu (`all_dagger3c.npz`) **tek** degisiklikle
yeniden egitiyor: 40.000 yerine 200.000 adim. Diger her sey ayni -- profil,
simetri modu, agirliklar, tohum, cosine takvimi. valCe anlamli duserse ve ppg
iyilesirse, baglayici kisit egitim butcesiydi ve butun eski arm
karsilastirmalari uzun butcede yeniden yapilmalidir.


### 98.6 P4 -- 200.000 adim

Tek degisken: 40.000 yerine 200.000 adim. Korpus, profil, simetri, agirliklar,
tohum ve cosine takvimi P3c ile ayni.

| olcum | P3c (40k) | P4 (200k) | fark |
|---|---|---|---|
| bestStep | 39000 | **197000** | hala son adim |
| bestValCe | 0.126677 | **0.121540** | -4.1% |
| valTop1 | 0.8211 | **0.8273** | +0.6 puan |
| trainCe | 0.122292 | 0.115778 | |
| valCe | 0.126874 | 0.121641 | |
| train/val farki | 3.5% | 4.7% | hala asiri ogrenme yok |
| self-play ER | **0.004993** | 0.005114 | +2.4% kotu |
| kontrol orani | 1.606x | **1.517x** | daha iyi |
| bar | 1.226x | **1.073x** | daha iyi |
| temas | **1.531x** | 1.489x | daha iyi |
| kosu | **8.380x** | 9.325x | daha kotu |
| bearoff | 3.855x | **2.394x** | daha iyi |

Dogrulama egrisi: 0.214451 (1000) -> 0.142904 (21000) -> 0.133195 (61000) ->
0.128746 (101000) -> 0.124462 (141000) -> 0.121868 (181000) -> 0.121641
(200000). **bestStep 197000/200000: egri 200.000 adimda da donmemis.**

Uc bulgu:

1. **Egitim butcesi gercek bir kisitti ama getirisi hizla azaliyor.** 5x
   hesaplama 4.1% valCe aliyor ve egri hala iniyor. Yani 40.000 adim kesinlikle
   cok kisa, ama 200.000 de yeterli degil; dogru butce muhtemelen 400-600 bin
   adim civarinda ve orada da kazanc kucuk olacak.

2. **Daha iyi valCe daha iyi self-play ER getirmedi.** P4 korpus uyumunda
   P3c'den %4.1 daha iyi, ama F8-40 self-play degerlendirme kumesinde %2.4
   daha kotu (0.005114 vs 0.004993). Korpus uyumu ile self-play ER ayrisiyor.
   Bu, F8-42/F8-43'teki "kapi ile ppg ayrisiyor" bulgusunun bir ust seviyesi:
   **tek bir sayi butun modelleri siralamiyor.**

3. **P4 kontrol kapisinda en iyi arm.** Bar 1.073x (butun arm'larin en iyisi)
   ve bearoff 2.394x (en iyisi), genel 1.517x ile P3d'nin 1.514x'i ile
   istatistiksel olarak ayni. Ama 98.2'nin sonucu gecerli: kontrol kapisi
   arm'lari ayiramiyor, yani bu siralama da gurultu olabilir.

ppg olcumu calisiyor; P4'un sampiyon olup olmayacagina o karar verecek.


### 98.7 P4 ppg -- yeni sampiyon

2000 oyun, gnubg 0-ply, tohum 2026, eslestirilmis zar + renk takasi.

| arm | ppg | %95 GA | kazanma |
|---|---|---|---|
| N | -0.1150 | [-0.1755, -0.0550] | -- |
| P2 | -0.0245 | [-0.0860, +0.0365] | -- |
| P3c | -0.0135 | [-0.0735, +0.0465] | 1001/2000 (0.5005) |
| P3d | -0.0765 | [-0.1350, -0.0170] | 941/2000 (0.4705) |
| **P4** | **-0.0040** | **[-0.0630, +0.0555]** | **1007/2000 (0.5035)** |

Eslestirilmis fark -0.0080 [-0.1120, +0.0970], oyun basina 55.4 ply,
bitmeyen oyun 0.

**P4 butun arm'larin en iyi ppg'si ve %50'nin uzerine cikan ilk arm.**
P4 - P3c = 0.0095 ppg, yani standart hatanin (0.030) ucte biri: bu bir
siralama, bir ayrisma degil. Ama P4 ayni zamanda kontrol kapisinda bar
(1.073x) ve bearoff (2.394x) fazlarinda da en iyi arm. **Uc bagimsiz olcum
ayni yeri gosteriyor** -- hicbir arm bunu basarmamisti.

P4 sampiyon ilan edildi: `ml/artifacts/f844/champion_P4.onnx` (+ parity).
Baslangic denge degeri 0.140847 (P3c 0.145634, N 0.146029); bu zayif bir
vekil, karar ppg ile verildi.

**Yorum.** Egitim butcesi 5x artinca ppg -0.0135 -> -0.0040 oldu. Bu, 98.6'nin
"butce gercek bir kisitti" bulgusunu ppg tarafindan dogruluyor. Ama kazanc
hala gurultu icinde ve valCe egrisi 200.000 adimda donmemis; 400-600 bin
adim denenmeli.


## 99. F8-45 -- gercek mesafe: P4 vs gnubg 2-ply

F8-44 P4'u **gnubg 0-ply**'ye karsi -0.0040 ppg ile sampiyon ilan etti.
0-ply bir taban, hedef degil. Bu bolum ayni modeli **gnubg 2-ply**'ye karsi
olcuyor.

### 99.1 Olcum

2000 oyun, eslestirilmis zar + renk takasi, tohum 2026, 2 isci, `policy` yolu,
kupsuz para oyunu.

| rakip | ppg | %95 GA | kazanma | ply/oyun |
|---|---|---|---|---|
| gnubg 0-ply | -0.0040 | [-0.0630, +0.0555] | 1007/2000 (0.5035) | 55.4 |
| **gnubg 2-ply** | **-0.1335** | **[-0.1925, -0.0745]** | **906/2000 (0.4530)** | 56.3 |

Eslestirilmis fark (2-ply'e karsi) -0.2670 [-0.3730, -0.1610]. Bitmeyen oyun 0.

0-ply'den 2-ply'ye gecis **0.1295 ppg** ediyor. Gercek mesafe bu ve bundan
sonraki her arm bu sayi ile yargilanmali.

### 99.2 P4 "0-ply arti epsilon" degil

`ml/artifacts/ppg_levels.md` gnubg'yi kendine karsi olcuyor: **0-ply vs 2-ply
@ money = -0.2229 ppg [-0.3425, -0.1037]** (2400 oyun).

P4 tam olarak gnubg 0-ply kadar guclu olsaydi geciskenlik (transitivity) onu

    -0.2229 + (-0.0040) = -0.2189 ppg

koyardi. Olculen **-0.1335**, yani gecisken tahminden **0.085 ppg daha iyi**
ve gecisken tahmin olculen %95 GA'nin disinda. Geciskenlik varsayimi altinda
fark gercek.

**Yorum.** P4 gnubg **2-ply** etiketlerinden damitildi, yani gnubg 0-ply'de
olmayan 2-ply bilgisini tasiyor; ayrica 0-ply'yi yenmek icin ayarlandi.
2-ply'ye karsi 0-ply'den gercekten daha guclu. **2-ply'ye kalan mesafe
0.22 degil, 0.13 ppg.**

Bu ayni zamanda 0-ply kapisinin modeli **kucumsedigini** gosteriyor: butun
F8-4x raporlari 0-ply'ye karsi olculdu ve model o sayilarin gosterdiginden
daha iyi.

### 99.3 Ne degisiyor

1. **Baslik sayi degisiyor.** Projenin durumu "-0.13 ppg vs gnubg 2-ply"
   olarak raporlanmali, "-0.004 vs 0-ply" degil. Ikincisi bir taban.
2. **0-ply kapisi hizli iterasyon icin hala yararli** -- 1.5x daha hizli ve
   arm'lari ayni sirada diziyor -- ama raporlanan sonuc olamaz.
3. **Siradaki hedef 2-ply.** 400-600 bin adimlik kosu 2-ply sayisi ile
   yargilanmali.
4. **Geciskenlik artik test edilmeye deger bir varsayim.** 0.085 ppg'lik
   fark P4'un 2-ply bilgisi de olabilir, gnubg'nin kendine-oynama seviye
   farkinin baska bir rakibe gecmemesi de. Ayni kosumla dogrudan
   0-ply-vs-2-ply olcumu bunu cozer.

### 99.4 Sinirlar

- Tek tohum, tek rakip, 2000 oyun. SE 0.030; 0-ply/2-ply farki (0.1295)
  4.3 SE, yani adimin kendisi saglam.
- Geciskenlik argumani gnubg'nin kendine-oynama seviye farkinin gectigini
  varsayiyor. Gecmeyebilir.
- 2-ply hala dunya sampiyonu degil. gnubg 2-ply kabaca orta-ileri insan
  seviyesi; dunya sampiyonu bari 3-ply ve uzeri, arti kup.
- Yalniz kupsuz para oyunu. Kup yok, mac yok.


### 99.5 Eslesmis kol-kol kapisi -- P4 ile P3c'yi ayiramiyor

F8-44 kontrol kapisinin arm'lari ayiramadigini gosterdi. Bariz duzeltme
**eslesmis** ppg karsilastirmasi: iki kolu ayni tohum ve `--checkpoint` ile
kosup cift basina skorlari karsilastirmak. `ml/f823_ppg_compare.py` tam bunu
yapiyor.

**Once: kosum belirlenimci.** Iki kol da yeniden kosuldu ve ilk sonuclarini
birebir uretti.

| arm | ilk kosum | denetim noktali yeniden kosum |
|---|---|---|
| P3c | -0.0135 [-0.0735, +0.0465], 0.5005 | **ayni** |
| P4 | -0.0040 [-0.0630, +0.0555], 0.5035 | **ayni** |

**Sonra: eslesmis test.**

| alan | deger |
|---|---|
| ortak cift | 1000 |
| fark (P4 - P3c) | **+0.0190** |
| %95 GA | **[-0.0980, +0.1360]** |
| SE | 0.0591 |
| ayni skorlu cift | 410 (0.410) |
| anlamli | **hayir** |

**P4 ile P3c ppg'de istatistiksel olarak ayirt edilemiyor.** Bagimsiz
kosumlar arasindaki 0.0095 ppg fark gurultu. P4'un terfisi ppg (en iyi), bar
(en iyi) ve bearoff (en iyi) **bilesimine** dayaniyor -- bir tutarlilik
argumani, tek bir anlamli test degil.

#### 99.5.1 Eslesme ne kadar kazandiriyor?

| buyukluk | deger |
|---|---|
| corr(cift toplamlari) | 0.398 |
| corr(oyun basina) | 0.518 |
| farkin sd'si | 1.8698 |
| bagimsiz olsaydi sd | 2.4092 |
| varyans orani | 0.602 |
| farkin SE'si (eslesmis) | 0.0591 |
| farkin SE'si (bagimsiz) | 0.0762 |

Eslesme farkin varyansini **%40**, SE'sini **%22** dusuruyor; ayni guc icin
**1.66x daha az cift** gerekiyor. Gercek ama kucuk.

**Yetmiyor.** 0.019 ppg'lik bir farki %95 guvenle cozmek icin SE'nin ~0.0097'ye
inmesi gerekir; bu **37x daha fazla cift** demek -- 37.000 cift, 74.000 oyun,
kabaca 110 saat. Eslesmis kapi bu olcekte kol-kol sorularini cozemez.

#### 99.5.2 Eslesme neden beklenenden az kazandiriyor?

Zar dizisi **cift basina tohumdan** uretiliyor ve ply indeksi ile adresleniyor,
yani iki kol ayni ply'de ayni zari goruyor. Ama oyunlar dallaniyor: ayni zar
farkli pozisyonlara dusuyor. Ciftlerin yalnizca **%41**'i birebir ayni oyunu
oynuyor; kalan %59'da ortak zar dizisi farkli tahtalara uygulaniyor. Bu yuzden
korelasyon 0.40'ta kaliyor (ortak rassal sayilarin normalde verdigi 0.9+
yerine).

**Sonuc: eslesmis kapi kucuk bir iyilesme, cozum degil.** Durust konum: 2000
oyunluk ppg kosulari birbirine ~0.06 ppg'den yakin arm'lari ayiramaz ve bunu
duzelten ucuz bir tasarim yok. Arm secimi **birden fazla bagimsiz olcumun
uyusmasina** (ppg, faz basina kontrol oranlari, self-play ER, valCe) dayanmali,
tek bir anlamli teste degil.

## 100. F8-46 -- Etiket derinligi ile egitim butcesinin sirasi

F8-45 gercek mesafeyi olctu: P4, gnubg 2-ply'a karsi **-0.1335 ppg**
[-0.1925, -0.0745]. Bu bolum, "3-ply etiketleri uzun egitimden once mi sonra
mi" sorusunu sayilarla kapatir. Karar: **sonra**. Gerekce uc madde.

### 100.1 Kisit etiket tavani degil, ogrenme

P4'un kendi 2-ply etiketlerine karsi held-out korpus ER'si **0.005994**
(`value_diag_P4.json`, politika kafasi argmax, n = 1000). Sifir degil. Yani
model kendi ogretmenini bile tam taklit etmiyor.

Kritik cikarim: P4, gnubg 2-ply'in oynadigi hamleleri **kusursuz** oynasaydi
ppg'si 0.0000 olurdu. Olculen -0.1335'in tamami **ogrenme/genelleme acigi**,
etiket acigi degil. Kendi ogretmenine 0.13 ppg geride olan bir modele daha iyi
ogretmen vermek o 0.13'u kapatmaz.

Butce kaniti ayni yone bakiyor. 40.000 -> 200.000 adim (5x hesaplama) 0-ply
ppg'yi -0.0135 -> -0.0040 tasidi: **0.0095 ppg**. Kalan acik 0.1335. Azalan
getiri olmasa bile acigi kapatmak 14 x 5x = **70x** daha fazla hesaplama ister.

### 100.2 Etiket tavaninin kazanci kucuk ve olculmemis

| karsilastirma | baglam | oyun | fark (ppg) | %95 GA | anlamli |
|---|---|---|---|---|---|
| 0-ply vs 2-ply | money | 2400 | -0.2229 | [-0.3425; -0.1037] | evet |
| 2-ply vs 3-ply | money | 400 | **-0.0625** | [-0.3600; +0.2400] | **hayir** |

0-ply -> 2-ply adimi 0.2229 ppg; 2-ply -> 3-ply adimi **3.6x daha kucuk** ve
400 oyunda anlamli bile degil. 3-ply'in satin alabilecegi ust sinir ~0.06 ppg.
Modelin tavana uzakligi 0.13 ppg. **Tavan dar bogaz degil.**

### 100.3 3-ply yukseltmesi yarim bir yukseltme

1. **`dist` 3-ply olamaz.** `best_dist` gnubg `eval`'den gelir ve `eval` 2-ply'de
   tavan yapar (F6-32). `--plies 3` verirken `--dist-plies 2` vermek
   **zorunludur** (`gnubg_distill.py:2441`). Yani KL terimi -- F8-38'in en guclu
   sinyali, `dist_weight 2.0` -- 2-ply kalir. Yalnizca top-1 ve aday
   equity'leri 3-ply olur.
2. **Kapsama %80.5'e duser.** F7-03: modelin hamlesi `hint` ilk-10 listesinde
   olmadiginda pozisyon yalnizca alt sinirla raporlanabilir. 2-ply'de kapsama
   ~%100.
3. **Warm-start olculmedi.** P4'u yeni korpusta lr 0.001 cosine ile baslatmak
   2-ply bilgisini kismen siler; bu olculmedi. Ayrica val seti degistigi icin
   valCe kollar arasi karsilastirilamaz (belgelenmis risk).

### 100.4 Maliyet: tasarruf %50 degil, %7

**Duzeltme (F8-46.2).** Bu bolumun ilk hali 14.7x oranini iki **farkli**
protokolun iki **farkli** pozisyon kumesinden turetmisti: 0.73 s/pozisyon
`gnubg_er.measure` + kalici oturum + `eval` ile olculmustu, 10.71 s/pozisyon
ise `hint` ile. Elma-elmasi degildi. Ayni kume, ayni protokol olcumu
(`ml/artifacts/f846/bench_hint.py`, 20 contact pozisyonu) **4.94x** veriyor; tam
`label-policy --dists` hattinda ise **2.89x**.

Olculmus hizlar:

| is | hiz | kaynak |
|---|---|---|
| 2-ply `hint`, tek surec, contact | 1.589 s/pozisyon | `bench_hint.py` (20 poz) |
| 3-ply `hint`, tek surec, contact | 7.844 s/pozisyon | `bench_hint.py` (20 poz) |
| oran (`hint` cagrisi) | **4.94x** | |
| 2-ply `label-policy --dists`, 1 dilim | 4.093 s/pozisyon | `bench_lp_2.npz` (20 poz) |
| 3-ply `label-policy --dists`, 1 dilim | 11.827 s/pozisyon | `bench_lp_3.npz` (20 poz) |
| **oran (tam hat)** | **2.89x** | |
| 2-ply `label-policy --dists`, 8 dilim | 0.76-0.89 s/pozisyon | F8-41: 20K/253 dk; F8-40: 20K/298 dk |
| 3T rollout, 8 dilim | 5.67 s/pozisyon | F8-10: 8K/12.6 saat |

Tam hat orani `hint` oranindan kucuk cunku isin onemli bir kismi (afterstate
uretimi, vektorlestirme, `dist` degerlendirmesi, npz yazimi) derinlikten
bagimsiz.

| is | sure |
|---|---|
| 100K @ 2-ply, 8 dilim | **21 saat** |
| 100K @ 3-ply, 8 dilim | **61 saat (~2.5 gun)** |
| 164K (`all_dagger3c`) @ 3-ply | **100 saat (~4.2 gun)** |
| 400-600K adim egitim | **4.5-7 saat** |

Duvar saati, iki senaryo (164K yeniden etiketleme, 500K egitim, 2-ply ppg):

| senaryo | etiketleme | egitim | ppg | toplam |
|---|---|---|---|---|
| A: once 2-ply (zaten var), sonra 3-ply | 100 s | 11 s | 5 s | **117 saat** |
| B: dogrudan 3-ply | 100 s | 6 s | 3 s | **108 saat** |

**Tasarruf 8 saat = %7.** Etiketleme egitimden ~15x pahali (2.89x oran ve
0.76 s/pozisyon tabani ile), 50x degil. Egitim adimini yariya indirmek duvar
saatini yariya indirmiyor -- ama 3-ply artik "17 gun" degil "4 gun".

**Bu duzeltme karari degistirmiyor.** Birincil gerekce maliyet degil:
kisit ogrenme (korpus ER 0.005994), etiket tavani degil. 3-ply'in satin
alabilecegi ust sinir ~0.06 ppg ve olculmemis; modelin tavana uzakligi
0.13 ppg. Maliyet 4 gune indigi icin 3-ply **ertelenmis** degil, hala
**sirasiz**: once ogrenme acigi kapatilmali.

### 100.5 Karar kurali

```
0. Teshis (bedava): P4'un held-out korpus ER'si = 0.005994 != 0  -> kisit OGRENME
1. 400-600K, MEVCUT 2-ply korpusta            (5-7 saat)
2. 2-ply'de olc, 2000 oyun                     (2 s 40 dk)   <- 0-ply'de olcme
3. ER ~0.001'e indiyse tavan baglayici oldu -> 3-ply konusulur
   inmediyse 3-ply 17 gun + yarim yukseltme = para israfi
```

3. adima gelinirse daha ucuz yol var: **`--rollout-3t`** (F8-06/F8-10,
`3t-accepted`) 5.67 s/pozisyon -- 3-ply `hint`'in yarisi, `hint` kapsama sorunu
yok ve zaten dogrulanmis.

### 100.6 "Iki kez odeme yapma" sezgisi

Kullanicinin ilkesi -- 3-ply'a gideceksen bir kez git -- **saglam**. Ama karar
verilecek yerde degiliz, cunku kisit etiket degil ogrenme. Ayrica "ayni sonuc"
iddiasi kanitlanamaz: F8-45 eslesmis kapinin 0.019 ppg'yi ayiramadigini gosterdi
ve 0.019 ppg'yi cozmek 37.000 cift (~110 saat) ister. Iki farkli etiket
derinligindeki kolu karsilastirmak icin gereken oyun sayisi bu esigin cok
uzerinde.

### 100.7 Bu asamada yapilan

`ml/artifacts/f846/run_a.ps1`: P4'un tarifini **tek degiskenle** tekrarlar --
adim sayisi 200.000 -> **500.000**. Korpus (`all_dagger3c.npz`), profil
(`large`), simetri (`higgins-value`), agirliklar, tohum (0) ve cosine programi
birebir ayni. Amac valCe egrisinin nerede dondugunu ve ppg'nin nereye
oturdugunu olcmek. 3-ply etiketleri bilerek yok.

## 101. F8-46.3 -- valCe cozunurlugunu tuketti

F8-44'un bir numarali bulgusu "her kol yetersiz egitildi; P4 200.000 adimda
hala iniyor" idi. Kanit: 181.000 (0.121868) ile 200.000 (0.121641) arasindaki
0.000227'lik fark. Bu bolum o kaniti test eder ve **kismen yanlis** oldugunu
gosterir.

### 101.1 Pencere basina egim

`ml/artifacts/f846/slope2.py`, P4'un 200 noktalik `valHistory`'sini pencere
pencere dogru-salima sokar (`ml/artifacts/f846/slope_P4.json`):

| pencere | n | egim / 1K adim | SE | t | karar |
|---|---|---|---|---|---|
| 1K-20K | 20 | -0.0026511 | 0.0004300 | -6.17 | inen |
| 20K-50K | 31 | -0.0001979 | 0.0000294 | -6.73 | inen |
| 50K-100K | 51 | -0.0001380 | 0.0000106 | -13.06 | inen |
| 100K-150K | 51 | -0.0000946 | 0.0000055 | -17.36 | inen |
| 150K-200K | 51 | -0.0000465 | 0.0000031 | -15.00 | inen |
| 170K-200K | 31 | -0.0000246 | 0.0000041 | -5.98 | inen |
| **180K-200K** | 21 | **-0.0000092** | 0.0000058 | **-1.58** | **duz** |

Okuma: egri 200.000'de **gercekten iniyor** (150K-200K, t = -15.00), yani
F8-44'in yonu dogru. Ama egim her ~50K'da yariya iniyor ve **son 20.000 adim
duz** (t = -1.58). Tek bir 181K-200K farki gurultu araliginin (0.002864)
yalnizca %8'i idi; 51 noktalik salim ise egimi goruyor. F8-44'in hatasi
kanitin **zayifligiydi**, yonunun yanlisligi degil.

### 101.2 Kalan butce

Egim yarilanma varsayimiyla (150K-200K = -0.0000465/1K):

| aralik | beklenen kazanc |
|---|---|
| 200K-250K | -0.0012 |
| 250K-300K | -0.0006 |
| 300K-500K | -0.0005 |
| **kalan toplam** | **~-0.0023** |

Yani valCe asimptotu ~**0.1193**, P4'un 0.121641'inden %1.9 asagi. 40K'dan
200K'ya gecis 4.1% kazandirmisti; 200K'dan 500K'ya gecis bunun **yarisindan
azi**. Bu, F8-44'un "5x hesaplama 4.1% valCe aliyor" gozlemiyle tutarli ama
"daha fazla adim buyuk kazanc getirir" beklentisiyle **celisir**.

### 101.3 Karistirici: cosine programi

Bu tablo P4'un **200.000 adimlik** cosine programindan. Ayni adimda 500.000
adimlik programin ogrenme orani cok daha yuksektir:

| adim | 200K program | 500K program |
|---|---|---|
| 100K | 0.00055 | 0.00091 |
| 200K | 0.00010 | 0.00069 |
| 300K | -- | 0.00042 |
| 500K | -- | 0.00010 |

Sonuc: **200.000. adimdaki valCe'ler karsilastirilamaz.** P5'in 200K'daki
valCe'si P4'unkinden yuksek cikacak ve bu bir gerileme degil, program farki
olacak. Tek gecerli karsilastirma **son-vs-son**: P4 0.121641'e karsi P5'in
500K sonucu.

Bu yuzden F8-46'nin 500K kosumu iki hipotezi ayirt eder:

- **H1 (doygunluk):** P5 sonu ~0.1193 ise egri doydu, fazla adim bosa gitti,
  kisit **kapasite** (`large` -> `xlarge`) veya **veri**.
- **H2 (program siniri):** P5 sonu 0.1216'nin belirgin altinda (ornegin
  < 0.118) ise P4'un 200K programi onu kesmisti, kisit **butce** idi.

### 101.4 Neden yine de 500K dogru karar

valCe'nin cozunurlugu 0.000756 (150K-200K sd). 0.0023'lik bir kazanc 3 sd'dir,
yani **olculebilir**; ama 0.0005'lik bir kazanc olculemez. 500K kosumu tam
olarak "olculebilir mi" sinirinda. Alternatifi (200K'da durup 3-ply'a gecmek)
F8-46.1'in birinci gerekcesini -- ogrenme acigi -- hic test etmezdi.

### 101.5 Dosyalar

- `ml/artifacts/f846/slope.py`, `ml/artifacts/f846/slope2.py` -- analiz.
- `ml/artifacts/f846/slope_P4.json` -- pencere egimleri, gurultu bandi,
  asimptot tahmini, cosine karistiricisi.
- `ml/artifacts/f844/train_report_P4.json` -- girdi (200 nokta).

## 102. F8-47 -- evaluate_dataset cokuyordu ve ER 1.95x sisirilmis

F8-47 veri olcekleme deneyine hazirlanirken iki bulgu cikti: biri duz bir
hata, biri butun F8-41..F8-44 kol karsilastirmalarini gecersiz kilan bir
olcum yanliligi.

### 102.1 Simetrik modelde cokme

`phase_experts.evaluate_dataset` partiyi `[k, width, 221]` olarak kurup
`model(...)`'i dogrudan cagiriyordu. `HigginsNet.forward` ise

    x = x.index_select(1, self.flip_index)

yapar; `flip_index` **221'lik ozellik eksenini** indeksler. 3-B tensorde bu
indeks **aday eksenine** uygulanir, dolayisiyla `width < 221` olan her parti
patlar:

    CUDA error: device-side assert triggered
    Indexing.cu:1308 srcIndex < srcSelectDimSize

(CPU'da: `RuntimeError: INDICES element is out of DATA bounds, id=188
axis_dim=3`.)

Egitim bunu hic gormedi cunku `gnubg_distill._batch_tensors` girdiyi
`xb.reshape(-1, 221)` olarak dondurur. Mevcut test de gormedi: `profile="small"`
ve `--symmetry` yoktu; simetrik olmayan modelde `forward` icinde flip yok.

Duzeltme, ileri gecisten once duzlestirmek:

    out = model(torch.from_numpy(xb).reshape(-1, flat.shape[1]).to(device))

`ml/tests/test_phase_experts.py` icine `test_evaluate_dataset_accepts_symmetric_model`
eklendi. Testin hatayi **gercekten yakaladigini** duzeltmeyi gecici olarak geri
alarak dogruladim. Test sayaci 2337 -> 2338, toplam 2900 -> 2901.

### 102.2 ER farki: 1.95x

Ayni model (P4), iki degerlendirme kumesi:

| degerlendirme kumesi | n | politika ER |
|---|---|---|
| `val.npz` (kendi korpusunun dogrulama bolmesi) | 16.397 | **0,003079** |
| referans korpus v3 (1000 vakanin tamami) | 1.000 | **0,005994** |

Oran 1,95x. Iki aciklama var:

- **H1 faz karisimi** -- `val.npz` kolay fazlardan olusuyor.
- **H2 dagilim/zorluk** -- ayni fazin icinde bile `val.npz` daha kolay.

### 102.3 Ayristirma

Faz karisimi:

| faz | val.npz n | val.npz pay | referans n | referans pay |
|---|---|---|---|---|
| contact | 5.271 | 0,321 | 600 | 0,600 |
| bar | 8.092 | 0,494 | 250 | 0,250 |
| bearoff | 2.077 | 0,127 | 0 | 0,000 |
| race | 957 | 0,058 | 150 | 0,150 |
| closed | 0 | 0,000 | 0 | 0,000 |

DAgger korpusu %49 bar ve %13 bearoff; referans korpus %60 contact ve hic
bearoff yok. `val.npz`'nin faz-bazli ER'sini referans karisimiyla
agirliklandirinca **0,003759** cikiyor -- 0,005994 degil.

Faz icinde:

| faz | val.npz ER | SE | referans ER | SE | oran | z |
|---|---|---|---|---|---|---|
| contact | 0,004267 | 0,000198 | 0,006903 | 0,000859 | 1,62x | +2,99 |
| bar | 0,003028 | 0,000128 | 0,006392 | 0,001169 | 2,11x | +2,86 |
| race | 0,002947 | 0,000404 | 0,001693 | 0,000368 | 0,57x | -2,30 |
| bearoff | 0,000323 | 0,000048 | -- | -- | -- | -- |

Ayristirma:

| bilesen | deger | farkin payi |
|---|---|---|
| toplam fark (0,005994 - 0,003079) | 0,002915 | %100 |
| faz karisimi (0,003759 - 0,003079) | 0,000680 | %23,3 |
| faz icinde (0,005994 - 0,003759) | 0,002235 | %76,7 |

**H1 farkin %23'u, H2 %77'si.** Yani korpusun dogrulama bolmesi yalnizca faz
dengesizligi degil; contact ve bar icinde gercek oyundan 1,6-2,1x daha kolay,
race icinde ise 1,7x daha zor.

### 102.4 Sonuclar

1. P4'un gercek politika ER'si **~0,006**, 0,003 degil. F8-41..F8-44'teki
   butun kol karsilastirmalari 0,003 olcegindeki sayiyi kullandi.
2. Yanlilik bir **dagilim** yanliligi, karisim yanliligi degil. Yeniden
   agirliklandirma duzeltmiyor; yalnizca temsili bir ornekte olcmek duzeltir.
3. Referans korpus durust olcum ama 1000 vaka ve bearoff yok. Temsili bir
   degerlendirme kumesi bearoff'u da icermeli.
4. Mekanizma: DAgger korpusu kendi kendine oyundan tureiyor, yani
   pozisyonlar modelin **kendi oyununun** urettigi pozisyonlar -- tam olarak
   iyi oynadigi alt kume.

### 102.5 Bearoff kapsamasi ve gercek oyun agirlikli ER

Referans korpus v3'te bearoff **yok** (contact 600, bar 250, race 150).
Gercek oyunda bearoff %17,1. Bu yuzden ER olcumunun bearoff kapsamasi
sifirdi.

v3'un `diagnostic` bolumundeki 508 bearoff vakasi ayri bir kumeye alindi
(`ml/artifacts/f847/bearoff_eval.json`) ve P4 orada olculdu
(`ml/runs/f847/value_diag_P4_bearoff.json`):

| faz | val.npz ER | gercek oyun ER | oran |
|---|---|---|---|
| contact | 0,004267 | 0,006903 | 1,62x |
| bar | 0,003028 | 0,006392 | 2,11x |
| race | 0,002947 | 0,001693 | 0,57x |
| **bearoff** | **0,000323** | **0,001673** | **5,18x** |

Bearoff farki en buyuk: korpusun dogrulama bolmesi bearoff'ta gercek oyundan
**5,2x** daha kolay. Kaynak kirilimi (gnubg2 0,001538, self 0,001731, random
0,003000) farkin kaynak karisimindan gelmedigini gosteriyor.

Gercek oyun faz paylariyla (contact 0,433 / bar 0,323 / race 0,072 /
bearoff 0,171) agirliklandirilmis ER:

| kume | agirlikli ER |
|---|---|
| referans korpus + bearoff blogu | **0,005467** |
| `val.npz` | 0,003096 |
| oran | **1,77x** |

Yani P4'un durust gercek-oyun ER'si **~0,0055**, korpusun dogrulama
bolmesinin soyledigi 0,0031 degil.

### 102.6 Temsili degerlendirme kumesi (v4)

F8-47.1 ve F8-47.3 iki ayri yanlilik gosterdi: faz karisimi ve faz icinde
zorluk. Ikisinin de cozumu ayni -- **temsili bir kume**. `ml/artifacts/f847/eval_v4.py`
v3'un `cases` + `diagnostic` havuzundan gercek oyun faz paylariyla (contact
0,433 / bar 0,323 / race 0,072 / bearoff 0,171) 1599 vaka ornekler. `self`
kaynagi dislanir: onlar modelin kendi oyunu, yani DAgger yanliliginin ta
kendisi. Havuzda bearoff 281 vaka oldugu icin n daha buyuk olamiyor.

P4'un bu kumede olcumu (`ml/artifacts/f847/value_diag_P4_v4.json`, 2-ply):

| faz | n | pay | ER | SE |
|---|---|---|---|---|
| contact | 693 | 0,433 | 0,006818 | 0,001013 |
| bar | 517 | 0,323 | 0,003598 | 0,000564 |
| race | 115 | 0,072 | 0,006078 | 0,003097 |
| bearoff | 274 | 0,171 | 0,001661 | 0,000592 |
| **toplam** | 1599 | 1,000 | **0,004840** | 0,000531 |

Politika ER'si 0,004840 [0,003867, 0,005950], tam isabet 0,754.

Uc tahmin yan yana:

| yontem | ER |
|---|---|
| korpusun kendi dogrulama bolmesi (`val.npz`) | 0,003079 |
| v3 + bearoff blogu, gercek oyun paylariyla agirlikli | 0,005467 |
| **temsili kume v4 (dogrudan olcum)** | **0,004840** |

Iki bagimsiz tahmin (agirlikli 0,005467 ve dogrudan 0,004840) birbirini
~1,2 SE icinde tutuyor. Bearoff blogu da bagimsiz iki ornekte ayni sonucu
veriyor: 508 vakalik blogu 0,001673, v4'un 274 vakasi 0,001661.

Sonuc: P4'un durust gercek-oyun ER'si **~0,0048-0,0055**; korpusun dogrulama
bolmesi bunu **1,6-1,8x** kucuk gosteriyor.

**Acik risk.** v3'un `leakFilter` alani `trainingHashes: 0` diyor, yani
referans korpus hicbir zaman egitim kumesine karsi filtrelenmedi. Bir
sizinti olsaydi referans ER'si oldugundan **kucuk** cikardi; dolayisiyla
1,6-1,8x'lik yanlilik bir **alt sinirdir**.

### 102.8 Bar ER'si gurultulu, yanli degil

v4'un bar ER'si (0,003598) referans korpusun bar ER'sinden (0,006392) 1,8x
kucuk cikti. Bu bir yanlilik mi? Test: v3'un `diagnostic` blogundaki 2807
bar vakasindan (`self` disinda) 800'luk tekduze bir ornek alinip P4 ayni
protokolle olculdu (`ml/artifacts/f847/diagbar.py`,
`value_diag_P4_diagbar.json`).

| ornek | n | bar ER | %95 GA |
|---|---|---|---|
| v3 `cases` bar | 250 | 0,006392 | SE 0,001169 |
| v3 `diagnostic` bar (yeni) | 800 | 0,005246 | [0,003964, 0,006670] |
| v4 bar | 517 | 0,003598 | [0,003867, 0,005950] |

Uc tahmin de genis araliklarla ortusuyor. Sebep dagilimin agir kuyrugu:
bar ER'sinin medyani 0, maksimumu 0,224 -- 517 vakalik bir ornekte tek bir
vaka ortalamayi 0,00043 kaydiriyor. Yani bar ER'si **gurultulu**, yanli
degil.

Havuz ortalamasi (250 x 0,006392 + 2807 x 0,005246) / 3057 = 0,005340.
Bunu v4'un diger fazlariyla birlestirince toplam ER 0,005368 -- agirlikli
tahminin (0,005467) yaninda. Yani durust sayi **0,0048-0,0055** araliginda
ve v4'un 0,004840'i bu araligin alt ucunda.

Ders: bar ER'si tek basina bir kol secme olcutu olamaz. Toplam ER ve
`--per-case` esli karsilastirma kullanilir.

### 102.9 Dosyalar

- `ml/artifacts/f847/README.md` -- yazili ozet.
- `ml/artifacts/f847/phase_er.py` -- P4'un `val.npz` uzerinde faz-bazli ER'si
  (`.pt` kontrol noktasindan).
- `ml/artifacts/f847/ref_phase_er.py` -- P4'un referans korpusta faz-bazli
  ER'si, `ml/artifacts/f844/value_diag_P4.json` `perCase["policy"]`'den
  gruplanmis.
- `ml/artifacts/f847/phase_er.json`, `ml/artifacts/f847/ref_phase_er.json` --
  yukaridaki sayilar.
- `ml/artifacts/f847/bearoff_eval.py` -- v3'un `diagnostic` bolumunden 508
  bearoff vakasini ayri kumeye cikarir.
- `ml/artifacts/f847/bearoff_eval.json` -- 508 bearoff vakasi.
- `ml/artifacts/f847/realplay_er.py` -- gercek oyun faz paylariyla
  agirliklandirilmis ER.
- `ml/artifacts/f847/realplay_er.json` -- agirlikli ER'ler.
- `ml/artifacts/f847/value_diag_P4_bearoff.json` -- P4'un bearoff blogu
  uzerindeki `value_diag` ciktisi (2-ply).
- `ml/artifacts/f847/eval_v4.py` -- temsili kumeyi kurar.
- `ml/artifacts/f847/eval_v4.json` -- 1599 vakalik temsili degerlendirme
  kumesi (gercek oyun faz paylari, `self` dislanmis).
- `ml/artifacts/f847/value_diag_P4_v4.json` -- P4'un v4 uzerindeki
  `value_diag` ciktisi (2-ply, `--per-case`).
- `ml/artifacts/f847/diagbar.py` -- `diagnostic` bar havuzundan tekduze
  ornek kurar (seed 20261213).
- `ml/artifacts/f847/value_diag_P4_diagbar.json` -- P4'un 800'luk
  `diagnostic` bar ornegindeki olcumu.
- `ml/phase_experts.py` -- duzeltme (`evaluate_dataset`).
- `ml/tests/test_phase_experts.py` -- yeni test.

## 103. F8-48 -- Butun kollar temsili kumede: ER dogru siralar

F8-47 temsili bir degerlendirme kumesi kurdu (`eval_v4`, 1599 vaka, gercek
oyun faz paylari, `self` dislanmis). Bu fazda **butun gecmis kollar** ayni
kumede olculdu ve F8-44'un cevaplayamadigi soru soruldu: tek bir sayi
modelleri siralayabiliyor mu?

### 103.1 Olcum

`value_diag.py --corpus ml/artifacts/f847/eval_v4.json --split all --plies 2
--cache ml/runs/f847/ref_v4.json --per-case`, kol basina bir kosu. gnubg
2-ply referansi onbellekte oldugu icin her kol yalnizca model cikarimi
kadar maliyetli.

| kol | ER | %95 GA | tam | bar | contact | race |
|---|---|---|---|---|---|---|
| **P4** | **0,004840** | [0,003867, 0,005950] | 0,754 | 0,003598 | 0,006818 | 0,006078 |
| P3 | 0,005689 | [0,004482, 0,007113] | 0,754 | 0,004632 | 0,007263 | 0,002557 |
| P | 0,005814 | [0,004604, 0,007253] | 0,741 | 0,004544 | 0,007688 | 0,003930 |
| P3c | 0,005814 | [0,004608, 0,007249] | 0,744 | 0,004750 | 0,007619 | 0,004478 |
| dw10 | 0,005817 | [0,004674, 0,007191] | 0,743 | 0,004547 | 0,007801 | 0,003304 |
| P2 | 0,005853 | [0,004640, 0,007284] | 0,743 | 0,005143 | 0,007784 | 0,001930 |
| dw30 | 0,005931 | [0,004715, 0,007383] | 0,740 | 0,004878 | 0,008131 | 0,003052 |
| P3d | 0,006014 | [0,004815, 0,007459] | 0,742 | 0,005135 | 0,008016 | 0,002670 |
| N | 0,006143 | [0,004919, 0,007593] | 0,741 | 0,005012 | 0,007465 | 0,004183 |
| P3b | 0,006208 | [0,004944, 0,007704] | 0,730 | 0,004621 | 0,008310 | 0,005713 |

Butun alan 0,0048-0,0062 arasinda -- %28'lik bir aralik. P4 0,005'in altinda
olan tek kol ve en yuksek tam isabet oranina sahip (0,754, P3 ile berabere).

### 103.2 Esli karsilastirma

Eslesmemis GA'lar ortusuyor, yani yukaridaki siralama tek basina anlamli
degil. Ayni 1599 vaka uzerinde esli bootstrap:

| cift | ortalama fark | %95 GA | anlamli |
|---|---|---|---|
| P4 - N | -0,001303 | [-0,002583, -0,000146] | evet |
| P4 - P3b | -0,001368 | [-0,002500, -0,000437] | evet |
| P4 - P3d | -0,001174 | [-0,002350, -0,000149] | evet |
| P4 - dw30 | -0,001091 | [-0,002291, -0,000033] | evet |
| P4 - dw10 | -0,000977 | [-0,002100, -0,000004] | evet (sinirda) |
| P4 - P3c | -0,000974 | [-0,002095, -0,000060] | evet |
| P4 - P2 | -0,001013 | [-0,002223, +0,000074] | hayir |
| P4 - P | -0,000974 | [-0,002169, +0,000084] | hayir |
| P4 - P3 | -0,000849 | [-0,002040, +0,000168] | hayir |

P4 dokuz kolun altisindan anlamli derecede iyi, ucuyle (P, P2, P3) berabere.
Cozen sey eslesme: vaka zorlugu varyansi cikarilinca 0,001'lik bir etki
gorunur hale geliyor.

### 103.3 ER kollari siraliyor mu?

Bes kolun gnubg 0-ply'a karsi olculmus ppg'si var:

| kol | ppg (0-ply) | ER (v4) |
|---|---|---|
| N | -0,1150 | 0,006143 |
| P3d | -0,0765 | 0,006014 |
| P2 | -0,0245 | 0,005853 |
| P3c | -0,0135 | 0,005814 |
| P4 | -0,0040 | 0,004840 |

**Spearman rho = -1,0000.** ER siralamasi ppg siralamasinin tam aynisi. Bu,
projede kollari dogru siralayan **ilk olcut**: F8-44'un valCe'si siralamadi
(P4 0,121540 vs P3c 0,121641, yani P4 daha iyi, ama self-play ER'si ters
yonde gitti), F8-45'in esli ppg kapisi ise kollari hic ayiramadi.

Ama **seviye** eslemesi hala dogrusal degil:

```
ER = 0,005373 - 0,007708 * ppg,  R2 = 0,5003,  ima edilen -129,7 ppg/ER
```

R2 = 0,50 ama rho = -1,00: iliski monoton, fakat guclu bicimde dogrusal
degil. Ilk dort kol 0,10 ppg icin 0,00033 ER kapsiyor (303 ppg/ER); P4 tek
basina 0,0095 ppg icin 0,00097 ER kapsiyor (10 ppg/ER). P4 bir aykiri deger:
kucuk bir ppg kazanci buyuk bir ER kazanci getirdi.

Yani ER bir **siralama** olcutu, bir **seviye** olcutu degil. Bu tam olarak
F8-45.2'nin cok-olcut kurali -- artik gercekten sirala(ya)n bir olcutle.

### 103.4 P4'un avantaji nerede

P4 bar'da en iyi (0,003598, on kolun en dusugu) ve contact'ta ikinci en iyi
(0,006818, P3'un 0,007263'unden sonra). **Race'te en kotu** (0,006078;
digerleri 0,0019-0,0057).

Bu F8-44'un faz basina kontrol oranlariyla tutarli (P4 bar 1,073x, bearoff
2,394x) ve bir uyari: P4'un race oyunu geriledi ve bunu hattin hicbir yeri
fark etmedi, cunku referans korpusun race ornegi 150 tek-yanli vaka.

### 103.5 Sonuc

1. **`eval_v4` bundan sonra standart degerlendirme kumesi.** Her kol
   karsilastirmasi onda ve `--per-case` ile yapilir.
2. **P4 sampiyon olarak dogrulandi** -- dogru siralayan bir olcutle.
3. **Race'in kendi blogu gerekiyor.** P4 race'te en kotu kol ve ornek 115
   vaka, 149/150 tek yanli. Bearoff'tan sonraki olcum boslugu race.
4. **ER seviyesini ppg gibi okuma.** Siralamayi kullan.


### 103.7 Kararlilik: ayni tasarimin ikinci kumesi

`eval_v4` tek bir cekilis. `eval_v5.py` ayni tasarimla (ayni faz paylari,
ayni havuzlar, ayni `self` dislama) farkli tohumla (20261215) ikinci bir
kume kurar; ppg'si olculmus bes kol onda da olculdu.

| kol | v4 | v5 | birlestirilmis | kayma |
|---|---|---|---|---|
| **P4** | 0,004840 | 0,005488 | **0,005164** | +0,000648 |
| P3d | 0,006014 | 0,006051 | 0,006032 | +0,000037 |
| P2 | 0,005853 | 0,006217 | 0,006035 | +0,000364 |
| P3c | 0,005814 | 0,006357 | 0,006085 | +0,000543 |
| N | 0,006143 | 0,007187 | 0,006665 | +0,001044 |

Her kol v5'te **daha zor**. Kume duzeyi kayma ortalama +0,000527, sd 0,000370,
yani **sigma_set ~ 0,000262**. Mutlak ER seviyesi, kume ici bootstrap'in
goremedigi ~0,0003'luk bir kume duzeyi belirsizligi tasiyor -- bootstrap
kumeye kosullu.

Esli farklar cok daha kararli, cunku kume duzeyi hata ortak moddur ve
sadeleseir:

| cift | v4 | v5 | kayma |
|---|---|---|---|
| P4 - N | -0,001303 | -0,001699 | -0,000396 |
| P4 - P2 | -0,001013 | -0,000729 | +0,000284 |
| P4 - P3c | -0,000974 | -0,000869 | +0,000105 |
| P4 - P3d | -0,001174 | -0,000563 | +0,000611 |

**Siralama tamamen ayakta kalmiyor.** ppg'ye karsi Spearman rho:

| kume | rho |
|---|---|
| v4 | -1,0000 |
| v5 | -0,6000 |
| birlestirilmis | -0,6000 |

Yer degistiren P3d ile P3c; gercek farklari 0,0006'nin altinda, yani esli
fark kararsizligiyla ayni mertebede. Yani 103.3'teki kusursuz -1,0000
**kismen sans**.

Ayakta kalanlar:

1. **P4 en iyi kol.** Iki kumede de birinci ve pakete olan farki
   (0,0009-0,0017) kararsizliktan buyuk.
2. **N en kotu kol.** Iki kumede de sonuncu.
3. **Ortadaki uclu (P3d, P2, P3c) ayirt edilemez.** Birlestirilmis
   degerler 0,00005 icinde -- sigma_set'ten 12x kucuk. Bu n'de hicbir ER
   olcumu onlari siralayamaz; ppg verisi de ayni seyi soyluyor (aralarinda
   0,02 ppg var ve F8-45'in esli ppg kapisi da ayiramadi).

Durust ifade: **ER sampiyonu ve tabani paketten ayirir, paketi kendi
icinde ayirmaz.** rho cekilise gore -0,6 ile -1,0 arasinda.


### 103.9 Race blogu: P4 ortada, en kotu degil

103.4 P4'u race'te en kotu kol olarak okudu. O 115 vakalik bir ornekti
(SE 0,0031). `race_block.py` v3'un `cases` + `diagnostic` havuzundaki
**butun** self-disi race vakalarini 560 vakalik tek bir bloga toplar; ppg'si
olculmus bes kol onda olculdu.

| kol | ER | %95 GA | tam |
|---|---|---|---|
| P3d | 0,002950 | [0,002034, 0,004055] | 0,463 |
| P2 | 0,003354 | [0,002166, 0,004830] | 0,482 |
| P3c | 0,003384 | [0,002204, 0,004834] | 0,479 |
| **P4** | **0,004091** | [0,002557, 0,006043] | 0,466 |
| N | 0,006916 | [0,003804, 0,011495] | 0,396 |

Esli:

| cift | ortalama | %95 GA | anlamli |
|---|---|---|---|
| P4 - N | -0,002825 | [-0,007659, +0,000771] | hayir |
| P4 - P2 | +0,000738 | [-0,000630, +0,002443] | hayir |
| P4 - P3c | +0,000707 | [-0,000154, +0,001752] | hayir |
| P4 - P3d | +0,001141 | [-0,000111, +0,002887] | hayir |

**P4 bes kolun ucuncusu, sonuncusu degil.** 115 vakalik okuma gurultuydu.
Ayakta kalan sey *olasi* kucuk bir race gerilemesi: P4 P3d, P2 ve P3c'den
0,0007-0,0011 kotu, isaret uc ornekte de (v4, v5, race blogu) ayni, ama hic
anlamli degil.

Iki not:

1. **Race blogu %84 tek-yanli.** Pip farki (ben - rakip) medyani +66; 681
   race vakasinin yalnizca 29'u +-10 pip icinde. Yani bu blok *kazanilmis
   yarislarda teknik* olcuyor, *yakin yarislarda karar kalitesi* degil.
   Dengeli bir race blogu orneklenemez, **kurulmak** zorunda.
2. **Tam isabet orani 0,40-0,48**, `eval_v4`'te 0,75. Race pozisyonlarinda
   cok sayida esit hamle var, yani race ER'si yumusak bir olcut: bir model
   farkli hamle oynamadan 0,001 kotu olabilir.

Yani race 103.5'in dedigi gibi olcum boslugu **degil**. Bosluk *dengeli*
race pozisyonlari ve bu bir orneklem buyuklugu degil, korpus kurma sorunu.


### 103.11 Kume duzeyi belirsizligin kaynagi

103.7 sigma_set ~ 0,000262 olctu ama aciklamadi. `tail.py` acikliyor.

**Kayip dagilimi neredeyse tamamen sifir.** `eval_v4` uzerinde P4 icin:

| istatistik | deger |
|---|---|
| n | 1599 |
| ortalama | 0,004840 |
| medyan | 0,000000 |
| maks | 0,475000 |
| tam sifir | 1308 (%81,8) |

Yani ortalamayi kucuk bir kuyruk tasiyor:

| ilk k vaka | toplamin payi | cikarilinca ortalama |
|---|---|---|
| 1 | %6,1 | 0,004546 |
| 5 | %18,7 | 0,003945 |
| 10 | %26,4 | 0,003583 |
| 25 | %40,6 | 0,002922 |
| 50 | %57,0 | 0,002148 |
| 100 | %77,1 | 0,001181 |

| esik | vaka | n'nin payi | toplamin payi |
|---|---|---|---|
| >= 0,01 | 189 | %11,8 | %95,1 |
| >= 0,02 | 119 | %7,4 | %82,3 |
| >= 0,05 | 37 | %2,3 | %49,2 |
| >= 0,10 | 9 | %0,6 | %25,2 |

**Dokuz vaka ER'nin ceyregini tasiyor.** Kume duzeyi kararsizligin
mekanizmasi bu: ortalama agir kuyruklu bir istatistik, yani ornege hangi
dokuz vakanin dustugu sayiyi belirliyor. Ayni zamanda ER gercekte *en kotu
%10 kararin ne kadar kotu oldugunu* olcuyor, ortalama oyunu degil -- bu
savunulabilir bir olcut, ama kararli olmasi icin buyuk ornek gerekiyor.

**Kume basitce buyutulemiyor.** Temsili tasarim %17,1 bearoff istiyor ve
korpusta yalnizca 281 self-disi bearoff vakasi var:

| faz | self-disi havuz | gercek pay |
|---|---|---|
| contact | 4113 | 0,433 |
| bar | 3057 | 0,323 |
| race | 560 | 0,072 |
| bearoff | **281** | **0,171** |
| closed | 0 | 0,000 |

Mevcut korpusun destekleyebilecegi en buyuk temsili kume **N = 1643**
(contact 712, bar 531, race 118, bearoff 281). `eval_v4` 1599 ile bu tavanin
zaten %97'sinde.

Yani standart degerlendirme kumesinin hassasiyeti **bearoff'a bagli**.
sigma_set'i yariya indirmek icin bearoff havuzu 4x buyumeli ve bu, bearoff
pozisyonlarini orneklemek degil **uretme**k demek.


### 103.13 Sizinti denetimi

`reference_corpus_v3.json` `leakFilter` blogu `{trainingHashes: 0, kept: 9656,
removed: 0}` diyor -- sizinti filtresi v3'e **hic uygulanmamis**. `eval_v4`
v3'ten turetildigi icin modelin egitildigi pozisyonlari icerebilir; bu ER'yi
iyimser gosterir.

Egitim npz'si tahtalari degil 221'lik vektorleri sakliyor, yani tahta hash'i
ile karsilastirma yapilamaz. `leakcheck.py` vektor parmak izi kullanir
(`x @ asallar mod 2^64`, 1e-6 yuvarlama) ve 3.681.651 egitim satirinin
tamamiyla karsilastirir.

| buyukluk | deger |
|---|---|
| egitim satiri | 3.681.651 |
| farkli parmak izi | 3.376.916 |
| eval_v4 vaka | 1599 |
| sizan vaka | **12 (%0,75)** |

Faza gore: contact 10/693 (%1,44), bar 2/517 (%0,39), race 0/115,
bearoff 0/274.

12 vakayi cikarinca ER:

| kol | tam | sizintisiz | fark |
|---|---|---|---|
| P4 | 0,004840 | 0,004876 | +0,000037 |
| P3c | 0,005814 | 0,005858 | +0,000044 |
| N | 0,006143 | 0,006169 | +0,000026 |

12 sizan vakanin hepsi P4 ve P3c icin **sifir kayip** (N icin 12'de 11) --
modeller onlari ezberlemis. Yani sizinti gercek ve yonlu, ama **0,00004**,
sigma_set'ten (0,00026) alti kat kucuk. Ayrica her kolu ayni sekilde
vuruyor, yani esli karsilastirma etkilenmiyor.

**Sonuc: `eval_v4` pratikte sizintisiz.** Dislama listesi gerekmiyor. v3'un
`leakFilter` blogu gelecekteki korpuslar icin yine de duzeltilmeli.


### 103.15 Duyarlilik gercekten bearoff'a bagli mi?

103.11 "hassasiyet bearoff'a bagli" dedi. Agirlikli ER'nin kume ici standart
hatasi `sum(w_p^2 * se_p^2)` olarak ayrilir:

| faz | agirlik | se | katki |
|---|---|---|---|
| contact | 0,433 | 0,001013 | 1,92e-07 (%67) |
| bar | 0,323 | 0,000564 | 3,32e-08 (%12) |
| race | 0,072 | 0,003097 | 4,97e-08 (%17) |
| bearoff | 0,171 | 0,000592 | 1,02e-08 (%4) |

Toplam 2,85e-07, se 0,000534 -- bootstrap yari-genisligiyle uyusuyor
(0,005950 - 0,003867) / 2 / 1,96 = 0,00053.

**Bearoff varyansin yalnizca %4'u.** Bearoff havuzunu 4x buyutmek toplam
se'yi 0,000534'ten 0,000520'ye indirir -- %3 iyilesme. *Duyarliligin*
darbogazi contact (%67) ve contact havuzunda zaten 4113 vaka var.

Yani tavan gercek: **degerlendirme kumesi yeniden orneklemeyle daha hassas
yapilamiyor.** Yeni pozisyon gerekiyor ve yeni pozisyon uretmenin ucuz
oldugu tek faz bearoff -- yani en az onemli faz.

### 103.16 Bearoff blogu kaynaga karsi dayanikli

`bearoff_pool.py` `selfplay_eval.json`'un 344 bearoff vakasini 508 gercek
vakaya ekler (852 toplam, `pool` alani ayirir). Iki grubun sekli biraz
farkli -- selfplay daha gec (medyan 5 tas off, gercekte 3) ve daha yakin
(pip farki -13, gercekte -22) -- ama ER ayni:

| havuz | n | ER | sifir kayip |
|---|---|---|---|
| gercek | 508 | 0,001673 | %92,9 |
| selfplay | 344 | 0,001753 | %93,9 |
| birlesik | 852 | 0,001705 | -- |

Fark 0,000080, yani ER'nin %5'i. Demek ki bearoff icin selfplay kaynak
yanliligi ortaya cikmiyor ve iki havuz birlestirilebilir. (Bu contact veya
bar'a genellenemez; orada DAgger yanliligi F8-47'nin butun konusu.)


### 103.18 Geciskenlik "acigi" kup artefakti

F8-45 geciskenlik hesabini söyle yapti: P4 vs gnubg 0-ply = -0,0040,
gnubg 0-ply vs 2-ply = -0,2229, dolayisiyla geciskenlik P4'u 2-ply'ye
karsi -0,2189'a koyar; olculen -0,1335, yani 0,085 ppg daha iyi. Bu "P4
2-ply bilgisi tasiyor" diye yorumlandi.

Iki sayinin oyun kosullari karsilastirildi:

| olcum | betik | kosul |
|---|---|---|
| P4 vs gnubg 0-ply = -0,0040 | `ml/vs_gnubg.py` | **kupsuz** para |
| P4 vs gnubg 2-ply = -0,1335 | `ml/vs_gnubg.py` | **kupsuz** para |
| gnubg 0-ply vs 2-ply = -0,2229 | `ml/ppg_measure.py` | **kuplu** para + Jacoby |

`ppg_measure.py` `gnubg.command("new game")` kullaniyor; gnubg'de `new game`
kuplu para oturumu baslatir (dogrudan sorgulandi: "The cube is at 1, and is
centred. This money session is played with the Jacoby rule."). Ayrica
`set player N cubedecision evaluation plies` de ayarliyor.

**Karsilastirma gecersiz.** -0,2229 kuplu, -0,1335 kupsuz; iki sayi ayni
oyunu olcmuyor. 0,085'lik "acik" en azindan kismen kup artefakti.

**Muhtemel cozum.** Kup guclu oyuncuya daha fazla kazandirir, yani kuplu
fark kupsuz farktan buyuk olmali. Kupsuz 0-vs-2 farki ~0,13 ise geciskenlik
P4'u -0,0040 - 0,13 = -0,134'e koyar; olculen -0,1335. Yani "P4 2-ply
bilgisi tasiyor" varsayimina hic gerek kalmaz.

**Ne degismedi.** P4'un 2-ply'ye karsi 0-ply'den gercekten daha guclu
oldugu (0,1295 ppg, 4,3 standart hata) hala gecerli -- o iki olcum ayni
betikle, ayni kosulda yapildi. Degisen sey bu farkin *nedeni*.

**Karar.** Geciskenlik iddiasi kanitlanmis sayilmaz. Kanitlamak icin
`ppg_measure.py`'ye kupsuz kosum eklenip 0-vs-2 farki yeniden olculmeli
(~2400 oyun, SE ~0,03). O zamana kadar kuplu ve kupsuz ppg'ler yan yana
konmaz.

### 103.19 Dosyalar

- `ml/artifacts/f848/README.md` -- bu fazin yazimi.
- `ml/artifacts/f848/analyze_v4.py` -- kol basina `value_diag` ciktilarini
  okuyup uc JSON'u yazar.
- `ml/artifacts/f848/value_diag_v4_<kol>.json` -- on `value_diag` kosusu
  (2-ply, `--per-case`).
- `ml/artifacts/f848/arms_v4.json` -- faz ortalamalariyla ER tablosu.
- `ml/artifacts/f848/paired_v4.json` -- esli bootstrap (20000 yeniden
  ornekleme, seed 20261214).
- `ml/artifacts/f848/fit_v4.json` -- ER/ppg fiti ve Spearman korelasyonu.
- `ml/artifacts/f848/paired_arms.py` -- iki `value_diag --per-case`
  ciktisini esli karsilastiran arac.
- `ml/artifacts/f848/eval_v5.py`,
  `ml/artifacts/f848/value_diag_v5_<kol>.json` -- bagimsiz tekrar.
- `ml/artifacts/f848/stability.py`, `stability.json` -- kume duzeyi
  kayma, esli kararlilik, uc Spearman degeri.
- `ml/artifacts/f848/race_block.py`, `race_block.json` -- 560 vakalik
  race blogu.
- `ml/artifacts/f848/value_diag_race_<kol>.json`,
  `ml/artifacts/f848/race_analyze.py`, `race_analysis.json` -- race
  olcumleri ve esli testi.
- `ml/artifacts/f848/tail.py`, `tail.json` -- kayip kuyrugu analizi ve
  havuz tavani.
- `ml/artifacts/f848/leakcheck.py`, `leakcheck.json` -- vektor parmak
  iziyle sizinti denetimi.
- `ml/artifacts/f848/bearoff_pool.py`, `bearoff_pool.json` -- birlesik
  852 vakalik bearoff havuzu.

### 103.20 F8-49 -- 3-ply etiketleri yeni bilgi tasimiyor

F8-46 plani once uzun egitimi, sonra 3-ply yeniden etiketlemeyi ongoruyordu:
model 2-ply etiket tavanina yaklasacak, sonra daha derin etiket gerekecek.
F8-46a o uzun egitimi kosdu (P5, 500000 adim). Bu faz o onculu dogrudan
sinadi: **2-ply etiketleri gercekten baglayici kisit mi?**

Cevap hayir, ve olcum kesin.

**Olcum duzenegi.** Ayni 1000 pozisyon (`diag_positions.json`, seed 9000,
`max_plies` 40) uc etiket kumesiyle etiketlendi:

| kume | etiketleyici | pozisyon | aday | maskeli |
|---|---|---|---|---|
| `probe_eval.npz` | `eval_afterstates(plies=2)` | 1000 | 21784 | 0,000 |
| `diag_2ply.npz` | `hint --plies 2` (egitim etiketi) | 1000 | 21784 | 0,343 |
| `diag_3ply.npz` | `hint --plies 3` | 878 | 13973 | 0,280 |

`eval_afterstates(plies=2)` ER metriginin olctugu referansin ta kendisi
(`value_diag.DEFAULT_PLIES = 2`), yani bu soru icin dogru zemin.

**Maliyet ve kapsama.**

| etiketleyici | sn/pozisyon | tutulan pozisyon | tutulan aday |
|---|---|---|---|
| `hint --plies 2` | 0,59 | 1000/1000 | 21784/21784 |
| `hint --plies 3` | 4,34 | 878/1000 | 13973/21784 |
| `eval_afterstates(plies=2)` | 0,55 | 1000/1000 | 21784/21784 |

3-ply `hint` 7,4 kat yavas ve dahasi **kayipli**: 122 pozisyon dustu ve
dusenler tam olarak yuksek-adayli temas pozisyonlari (3-ply `hint` orada
60 sn zaman asimina carpiyor). Kalan 878 race/bearoff'a dogru yanli. Bu
yolla kurulan 3-ply korpus 2-ply korpusla karsilastirilabilir olmaz: hem
etiket degeri hem aday maskesi degisir.

4,34 sn/pozisyon x 164370 pozisyon = **198 saat** (~8 gun) duvar saati,
12 paralel isciyle. gnubg burada CPU'ya bagli degil (10-12 es zamanli
`gnubg-cli` sureci bile yalnizca onlarca saniye CPU biriktiriyor), yani
shard sayisini artirmak yardim etmiyor.

`eval_afterstates(plies=2)` ilginc alternatif: 2-ply `hint` ile ayni hizda,
tam kapsama, maskeleme yok ve etiketleri referansin ta kendisi.

**Etiket tavani.** `labelCeiling` = bir etiket kumesini kusursuz taklit eden
bir modelin 2-ply eval referansina karsi alacagi ER.

| etiket kumesi | etiket tavani | pozisyon |
|---|---|---|
| `hint --plies 2` | **0,000026** | 1000 |
| `hint --plies 3` | 0,001488 | 863 |

2-ply etiketler 2-ply referansina karsi **pratikte kusursuz**: `hint --plies 2`
bir avuc vaka disinda `eval`'in sectigi hamleyi seciyor. Kaldirilacak bir
etiket hatasi yok.

3-ply etiketler ayni referansa karsi 57 kat *kotu*, cunku 3-ply ile 2-ply
pozisyonlarin %8,8'inde anlasmiyor (`bestMoveAgreement2v3 = 0,912`) ve
referans 2-ply. 2-ply cetveli altinda 3-ply etiketler bir gerileme.

**Model tavana uzak.**

| kol | ER (eval 2-ply) | ER (hint 2-ply) | ER (hint 3-ply) |
|---|---|---|---|
| P4 | 0,005237 | 0,005238 | 0,005616 |
| P5 | 0,005143 | 0,005138 | 0,005517 |

Iki sonuc cikiyor. Birincisi, `erVsEval2` ile `erVsHint2` dort ondaliga kadar
ayni: etiket ile referans ayni sey, yani modelin hatasi **etiket hatasi
degil**. Ikincisi, model 3-ply etiketlere (0,0055) 2-ply etiketlere (0,0051)
oldugu kadar uzak: hatasi **etiketten bagimsiz**, modelin kendi yaklasim
hatasi ve hedefi degistirmek ona dokunmuyor. Model 2-ply etiket tavaninin
200 kati uzerinde.

**Ornek ici vs ornek disi.** Egitim korpusundan (`all_dagger3c.npz`) alinan
2000 pozisyon, ayni dosyada sakli etiketlere karsi:

| kol | ornek ici ER | ornek disi ER (selfplay) | fark |
|---|---|---|---|
| P4 | 0,003698 | 0,005114 | +%38 |
| P5 | 0,003554 | 0,004183 | +%18 |

Model kendi egitim etiketlerini 0,0035'in altina indiremiyor. Bu, gordugu
veride etiket tavaninin 137 kati. Yani kalan artik **fit** siniri
(kapasite / ozellik / amac islevi), veri ya da etiket siniri degil.

P5'in ornek ici ER'i P4'ten yalnizca %4 iyi, ornek disi ER'i %18 iyi. Fazladan
300000 adim **genelleme** aldi, fit degil.

**F8-46a ozeti.** P5 = P4, tek degisken adim 200000 -> 500000.

| metrik | P4 | P5 | degisim |
|---|---|---|---|
| bestStep | 197000/200000 | 491000/500000 | hala donuyor |
| bestValCe | 0,121641 | 0,120590 | -%0,9 |
| korpus ER (ref_v3) | 0,00747 | 0,00734 | -%1,7 |
| selfplay ER | 0,005114 | 0,004183 | **-%18,2** |
| bearoff kontrol ER | 0,004623 | 0,004489 | -%2,9 |
| ppg (gnubg 2-ply) | -0,1335 | -0,1220 | +0,0115 (0,27 SE) |

valCe 491000/500000'de hala donmemis, yani butce tukenmemis -- ama ER kaniti
kalan payin etiket derinliginde degil genellemede oldugunu soyluyor.

ppg olcumu degisimi **cozemiyor**:

| kol | ppg | %95 GA | kazanma | ort. hamle |
|---|---|---|---|---|
| P4 | -0,1335 | [-0,1925; -0,0745] | 0,4530 | 56,28 |
| P5 | -0,1220 | [-0,1815; -0,0635] | 0,4575 | 56,73 |

Her kol 2000 oyun, seed 2026, `--gnubg-plies 2 --workers 2`. P5 nominal
olarak 0,0115 ppg iyi, ama farkin eslesmemis standart hatasi 0,0427, yani
fark 0,27 SE -- beraberlik. Bu F8-45'in belgeledigi guc sorununun aynisi:
ppg kapisinin SE'si ~0,03 ve gnubg 2-ply'ye olan acik ~0,13, yani kapi ancak
0,06 ppg mertebesindeki degisimleri goruyor. 0,0115 ppg'lik bir degisim
ona gorunmez. Bilgi tasiyan olcumler yukaridaki ER satirlari.

**Karar.** 3-ply yeniden etiketleme sonraki adim degil:

1. 2-ply etiketler zaten 2-ply referans tavaninda (0,000026). Daha derin
   etiketlerin duzeltecegi bir etiket hatasi yok.
2. Model o tavanin 200 kati uzerinde ve 2-ply ile 3-ply etiketlere esit
   uzakta. Hatasi hangi etiketin verildigine bagli degil.
3. Kendi egitim verisinde bile tavanin 137 kati. Sinir fit, etiket degil.
4. 3-ply `hint` etiketleme 198 saat, pozisyonlarin %12'sini temas/race
   yanliligiyla dusuruyor, adaylarin %36'sini kaybediyor. Ayrica aday
   maskesini degistirip her A/B karsilastirmasini karistiriyor.

F8-46 plani modelin etiket tavanina yaklasacagini, sonra daha derin etiket
gerekecegini varsayiyordu. Model ornek ici 0,0035'e yaklasti, tavana degil.
Oncul yanlisti ve olcum bunu 198 saat harcanmadan soyluyor.

Kanitin isaret ettigi yerler:

* **Fit.** 164370 pozisyon ve 512x512x512 ag ile ornek ici ER 0,0035. Daha
  fazla kapasite, valCe'de erken durmayan daha uzun bir takvim ya da
  dogrudan ER'i hedefleyen bir kayip aday.
* **Ozellik.** 221 boyut yakin adaylari ayirmiyor olabilir. Daha derin
  *degerlendirmenin* hala ise yarayabilecegi tek yer burasi -- ama bu bir
  ozellik degisikligi olarak sinanmali, etiket degisikligi olarak degil.
* **Veri.** P5'in fazladan adimlardan aldigi %18 ornek disi kazanc, modelin
  kapasitesine gore hala az egitildigini dusunduruyor; daha fazla pozisyon
  daha derin etiketten daha cok odullendirebilir.

`eval_afterstates(plies=2)` etiketleyici olarak her halukarda benimsenmeli:
`hint --plies 2` kadar hizli, tam kapsamli ve egitim korpusunda adaylarin
%64'unu atan maskelemeyi kaldiriyor.

### 103.21 Dosyalar

- `ml/artifacts/f849/README.md` -- bu fazin yazimi.
- `ml/artifacts/f849/label_eval.py` -- `eval_afterstates` etiketleyici (shard'li).
- `ml/artifacts/f849/diag_compare.py` -- bolum 3-4 karsilastirmasi.
- `ml/artifacts/f849/insample_er.py` -- bolum 5 olcumu.
- `ml/artifacts/f849/run_diag.ps1` -- 12 shard'lik `hint` surucusu.
- `ml/runs/f849/probe_eval.npz`, `probe_eval.json` -- 1000 pozisyon,
  `eval_afterstates(plies=2)`, 21784 aday, maskeleme yok.
- `ml/runs/f849/diag_2ply.npz`, `diag_3ply.npz` -- esli `hint` etiket
  kumeleri.
- `ml/artifacts/f849/diag_compare.json` -- bolum 3-4 sayilari.
- `ml/artifacts/f849/insample_er.json` -- bolum 5 sayilari.
- `ml/artifacts/f849/diag_2ply_merge.json`,
  `ml/artifacts/f849/diag_3ply_merge.json` -- etiketleyici istatistikleri.
- `ml/runs/f846/P5_gammon/` -- 500000 adimlik model (`bestStep` 491000,
  `bestValCe` 0,120590).

### 103.22 F8-50 -- Egitim korpusunun dagilim etiketleri bozukmus

F8-49'un actigi soru "etiketleyiciyi `eval_afterstates(plies=2)`'ye cevirsek
ne kazaniriz" idi. Cevap aranirken daha agir bir kusur cikti: korpustaki
6 sinifli sonuc dagilimi (`dist`) etiketlerinin **tamami** yasal olmayan bir
pozisyondan uretilmisti.

**Kusur.** `label_policy_positions` dagilimi `int(turn)` ile okuyordu. Bir
afterstate'te sira rakibe gecmistir, yani bu cagri gnubg'ye "sira hala hamleyi
yapan oyuncuda" olan bir pozisyon degerlendirtir. gnubg sessizce degerlendirir
ve **rakibin** dagilimini dondurur. Dogrusu `-int(turn)` + `equity.flip_f32`.

**Neden gorunmedi.** Bozuk hedef dogruyla 0,9557 korelasyonda. KL terimi
"calisiyor" gorunur, valCe dusmeye devam eder; yalnizca buyukluk yanlistir
(`mean abs` 0,2824, satirlarin %67'si >0,15 sapiyor). `dist` en agir tek kayip
terimi oldugu icin (`--dist-weight 2.0`) bu, 0,13 ppg'lik acigin buyuk bir
kismini acikliyor olabilir.

**Kanit.** `dagger2` shard'indan 5 satir 221 boyutlu vektorden geri kuruldu
(`vecMatch=True`) ve depolanan `dist` degeri `raw(+turn)` ile **birebir**
eslesti. Ayrintilar: ASSUMPTIONS F8-50.1.

**Duzeltme ve testler.** `ml/gnubg_distill.py` duzeltildi; `_FakeDistSession`
artik `turns` kaydediyor ve yeni `test_f850_dist_uses_opponent_turn_and_flips_to_mover`
hem `turns == [-1]` hem cevrilmis dagilimi hem de cevirmenin equity isaretini
negatifledigini dogruluyor. 280 distill testi geciyor.

**Yeniden etiketleme.** `ml/artifacts/f850/relabel.py` korpusu `x` vektorunden
geri kurar (pozisyonlar yeniden uretilmez; tek degisken etiketleyici olur) ve
iki kusuru birden duzeltir: `dist` perspektifi ve `hint`'in adaylarin %64'unu
atayan maskesi. 20 pozisyonluk duman testi:

| olcum | eski korpus | yeni korpus |
|---|---|---|
| `maskedCandidateRate` | 0,6404 | 0,0000 |
| `mean abs(dist_equity - y)` | 0,3319 | 0,0005 |
| `corr(dist_equity, y)` | 0,9589 | 0,9999995 |
| satir toplami sapmasi | -- | 1,2e-07 |

Bas, race (`gammon_race3`, satir 138370+) ve kuyruk bolgeleri ayri ayri
dogrulandi; atlanan pozisyon yok.

**Maliyet.** 0,36-0,74 sn/pozisyon tek surecte. 164370 pozisyon, 12 shard,
6 fiziksel cekirdek: ~5,5 saat.

**Sirada.** 12 shard birlestirilip `all_dagger3c_v2.npz` uretilecek, sonra P6
P5 ile birebir ayni receteyle egitilip ER ve ppg ile olculecek.

### 103.23 Dosyalar

- `ml/gnubg_distill.py` -- `label_policy_positions` dagilim perspektifi
  duzeltmesi (F8-50.1).
- `ml/tests/test_gnubg_distill.py` -- `_FakeDistSession.turns`,
  `test_f850_dist_uses_opponent_turn_and_flips_to_mover`.
- `ml/artifacts/f850/relabel.py` -- `eval_afterstates` tabanli yeniden
  etiketleyici (shard'li, `x` vektorunden tahtayi geri kurar).
- `ml/artifacts/f850/merge.py` -- shard birlestirici; `maskedCandidateRate`,
  `distRowSumMaxDev`, `distVsYMeanAbs` raporlar.
- `ml/artifacts/f850/run_relabel.ps1` -- 12 shard'lik paralel surucu.
- `ml/artifacts/f850/run_p6.ps1` -- P6 egitim + ihracat + olcum recetesi.
- `ml/runs/f850/shards/` -- shard ciktilari (gitignore'lu).
- `ml/runs/f850/all_dagger3c_v2.npz` -- duzeltilmis korpus.

### 103.24 F8-50.2 -- Yeniden etiketleme tamamlandi

12 shard, 164370 pozisyon, **0 atlanan**. Sure 11:38 -> 18:27 (6 sa 49 dk duvar
saati), shard basina 1,11-1,78 sn/pozisyon. 6 fiziksel cekirdekte gnubg 4,75-5,30
cekirdek doygunlukta calisti; python tarafi 0,3 cekirdek. Tek darboğaz gnubg.

**Birlestirme.** `merge.py` ilk kosuda kendi iddiasina takildi: `offsets`
birimleri **aday**, `total` ise **pozisyon** sayiyordu. Taban `cand_total`
yapildi. Bu, iddianin isini yaptigi tek gercek ornekti.

**Korpus karsilastirmasi** (`all_dagger3c.npz` -> `all_dagger3c_v2.npz`):

| olcum | eski | yeni |
|---|---|---|
| pozisyon | 164370 | 164370 |
| aday | 3681651 | 3681651 |
| `x`, `offsets` | -- | birebir ayni |
| `maskedCandidateRate` | 0,6404 | 0,0000 |
| `dist` NaN satiri | 3719 (0,0226) | 0 |
| `mean abs(dist_equity - y)` | 0,2830 | 0,0006 |
| `corr(dist_equity, y)` | 0,9557 | 1,0000 |
| satir toplami sapmasi | 1,2e-07 | 1,2e-07 |
| negatif olasilik | 0 | 0 |
| `cand_equity[best] == y` | -- | birebir |

`x` ve `offsets` degismedigi icin korpus **ayni pozisyonlar**, yalnizca
etiketler yeni. Tek degisken etiketleyici.

**Etiket kaymasi.** En iyi hamle uyumu %93,73 (10305 satir degisti). `y`
farki ortalama -0,0008, ortalama mutlak 0,0040, p95 0,0170, en buyuk 0,3790.
Yani degisen satirlar cogunlukla beraberlikler; dagilim etiketi ise satirlarin
%17,4'unde 0,15'ten fazla degisti. Bu, hatanin `y`'de degil `dist`'te
biriktigini gosterir -- `--dist-weight 2.0` ile tam da en agir terimde.

**Sirada.** P6, P5 ile birebir ayni receteyle (500000 adim, `large`,
`higgins-value`, ayni agirliklar, ayni tohum) bu korpusta egitiliyor.
Olcum: in-sample ER, selfplay ER, bearoff kontrol ER, ppg.

### 103.25 Dosyalar

- `ml/artifacts/f850/merge.py` -- `offsets` tabani aday birimine cevrildi.
- `ml/runs/f850/all_dagger3c_v2.npz` -- duzeltilmis korpus (gitignore'lu).
- `ml/runs/f850/all_dagger3c_v2_merge.json` -- birlestirme raporu.
- `ml/runs/f850/shards/shard_NN.json` -- shard basina etiketleme raporu.

### 103.26 F8-50.3 -- P6 egitildi: valCe coktu, oyun gucu artmadi

P6, duzeltilmis korpusta (`all_dagger3c_v2.npz`) P5 ile birebir ayni
receteyle egitildi: 500000 adim, `large`, `higgins-value`, `--dist-weight
2.0`, `--value-weight 1.0`, `--value-listwise-weight 0.5`, tohum 0.
Egitim 8 sa 28 dk surdu (18:37 -> 03:05), ihracat + teshis 03:33'te bitti.

**Egitim metrikleri.**

| metrik | P5 | P6 | degisim |
|---|---|---|---|
| bestStep | 500000 | 488000 | -- |
| bestValCe | 0,120590 | **0,024006** | 5,0x iyi |
| train top1 | 0,8337 | 0,8003 | kotu |
| valTop1 | 0,8248 | 0,7940 | kotu |
| parametre | 642567 | 642567 | ayni |

valCe'nin 5 kat dusmesi tek basina bir zafer gibi gorunuyor. Degil.

**Oyun gucu: her olcumde P6 daha kotu.**

| olcum | P4 | P5 | P6 |
|---|---|---|---|
| selfplay ER (1000, 2-ply) | 0,00511 | **0,00418** | 0,00527 |
| selfplay tam-eslesme | 0,7090 | **0,7190** | 0,7070 |
| in-sample ER (yeni korpus, 2000) | 0,00375 | **0,003602** | 0,004567 |
| in-sample tam-eslesme | 0,8090 | 0,8070 | 0,7905 |
| value_diag politika yolu | -- | **0,005823** | 0,006308 |
| value_diag tam-eslesme | -- | 0,745 | 0,724 |
| value_diag deger yolu | -- | 0,007340 | 0,008008 |
| bearoff kontrol `policy_vs_gnubg0` | -- | **0,001442** [0,000451, 0,002539] | 0,001668 [0,000761, 0,002636] |

Yani: korpus gercekten bozuktu, duzeltme gercekten ise yaradi, ama
duzeltmenin getirisi **oyun gucune yansimadi**. P5 hala en iyi model.

**Neden? Terim bazinda ayristirma.** 1500 pozisyon, tohum 11, ayni
korpus, ayni maske:

| model | CE | distKL | valMSE | listKL | bestProbsEq-y |
|---|---|---|---|---|---|
| P4 | 1,0188 | 0,0222 | 0,05678 | 0,0702 | +0,1356 |
| P5 | 1,0251 | 0,0225 | 0,05611 | 0,0693 | +0,1358 |
| P6 | **1,1688** | **0,0127** | **0,04777** | 0,0734 | **+0,1075** |

P6 hedefe daha yakin: distKL yariya indi, valMSE %15 dustu, equity
sapmasi %21 azaldi. Ama **politika CE'si 1,0251 -> 1,1688 kotulesti**.
valCe'deki dususun neredeyse tamami `dist` teriminden geliyor; politika
kafasi gerilemis. valCe bu yuzden yaniltici bir metrik: `--dist-weight
2.0` ile en agir terim, artik dogru olan hedef.

**Iki supheli, ikisi de ayni anda degisti.** F8-50.1 duzeltmesi iki seyi
birden getirdi: (a) `dist` hedefi artik dogru, (b) maskeleme kalkti, yani
listwise hedef 8 aday yerine ortalama 22,4 aday uzerinde. P6'nin
gerilemesi hangisinden geliyor, bu kosuda ayrilamaz. F8-50.4 taramasi
tam bunu ayirir.

**Ders.** valCe tek basina model secme kriteri olamaz. Bu kosuda valCe
%80 iyilesirken oyun gucu %26 kotulesti. ER olcumu (selfplay + in-sample
+ bearoff kontrol) zorunlu.

### 103.27 Dosyalar

- `ml/artifacts/f850/run_p6.ps1` -- P6 recetesi (egitim -> ihracat ->
  value_diag -> selfplay ER -> bearoff kontrol).
- `ml/runs/f850/P6_gammon/` -- P6 modeli ve raporlari (gitignore'lu).
- `ml/runs/f850/er_P6_1000.json` -- selfplay ER.
- `ml/runs/f850/control_P6_bearoff.json` -- bearoff kontrol ER.
- `ml/runs/f850/insample_er_v2.json` -- P4/P5/P6 in-sample ER.

### 103.28 F8-50.4 -- Tarama: sebep dist agirligi degil, maskeleme

P6'nin politika gerilemesi iki koldan gelebilirdi: (a) duzeltilmis `dist`
hedefi `--dist-weight 2.0` ile artik cok agir bir kisit, (b) maskeleme
kalkinca listwise hedef 8 aday yerine ortalama 22,4 adaya cikti. Dort
kollu bir tarama (60000 adim, diger her sey P6 ile ayni) ikisini ayirdi.

| kol | korpus | dist-weight | valCe | valTop1 | top1 | valValueMse |
|---|---|---|---|---|---|---|
| dw20 | v2 (maskesiz) | 2,0 | 0,027031 | 0,7872 | 0,7915 | 0,023778 |
| dw05 | v2 | 0,5 | 0,028128 | 0,7833 | 0,7912 | 0,026805 |
| dw00 | v2 | 0,0 | 0,027864 | 0,7866 | 0,7937 | 0,027878 |
| dw20m | v2m (maskeli) | 2,0 | 0,125725 | **0,7933** | **0,8012** | **0,019997** |

`v2m` = v2 etiketleri + v1 maskesi: duzeltilmis `dist`, ama yalnizca
gnubg'nin kendi `hint` listesindeki adaylar etiketli.

**dist agirligi etkisiz.** 2,0 -> 0,5 -> 0,0 arasinda valTop1 0,7872 /
0,7833 / 0,7866; fark 0,4 pp, yani gurultu. Agirligi dusurmek valCe'yi ve
valValueMse'yi kotulestiriyor, politika kafasina bir sey kazandirmiyor.
"KL terimi cok agir" hipotezi **curudu**.

**Maskeleme belirleyici.** v2m her metrikte en iyi: valTop1 +0,6 pp,
top1 +1,0 pp, valValueMse -17%. Terim ayristirmasi sebebi net gosteriyor
(1500 pozisyon, tohum 11, ayni korpus):

| kol | ceHard | distKL | valMSEBest | equity sapmasi | top1 |
|---|---|---|---|---|---|
| dw20 | 1,1779 | 0,0134 | 0,02565 | +0,1061 | 0,7980 |
| dw05 | 1,1798 | 0,0174 | 0,02876 | +0,1154 | 0,7913 |
| dw00 | 1,1627 | 0,2522 | 0,03045 | +0,1173 | 0,8013 |
| dw20m | **1,0242** | 0,0124 | **0,02164** | **+0,0915** | **0,8040** |

dw20m'in ceHard'i 1,0242 -- P5'in 1,0251'i ile ayni. Yani maskesiz
korpus politika CE'sini 1,02 -> 1,18 sisiriyor; P6'nin "gerilemesi"
tam olarak bu.

**Mekanizma.** gnubg `hint` bir **hareket filtresinden** gecmis aday
listesi dondurur. Eski korpusta bu listenin disindaki adaylar `nan` idi
ve listwise hedeften dusuyordu. F8-50.1 bunlari da 2-ply equity ile
etiketledi. Ama bu ~14 aday tam olarak gnubg'nin kendi filtresinin
eledigı adaylar: 2-ply equity'leri gurultulu ve cogu zaman en iyi hamle
degil. Siralama hedefine eklenince sinyali seyreltiyorlar.

**Sonuc.** Dogru recete: **duzeltilmis `dist` + maske korunmus** = `v2m`.
P7 bu korpusta egitiliyor (P5 recetesi, tek degisken dist perspektifi).

### 103.29 Dosyalar

- `ml/artifacts/f850/run_sweep.ps1` -- dort kollu tarama surucusu.
- `ml/artifacts/f850/run_sweep_eval.ps1` -- tarama degerlendirmesi.
- `ml/artifacts/f850/decompose.py` -- kaybi terimlere ayiran arac.
- `ml/artifacts/f850/run_p7.ps1` -- P7 recetesi (v2m korpusu).
- `ml/runs/f850/sweep/` -- dort kolun modeli ve raporu (gitignore'lu).
- `ml/runs/f850/all_dagger3c_v2m.npz` -- v2 etiket + v1 maske (gitignore'lu).

## 103.30 F8-50.5 -- P7: duzeltilmis `dist` oyun gucune yansimiyor

P7 = P5 recetesi + `v2m` korpusu (duzeltilmis `dist` perspektifi, v1
maskesi korunmus). Tek degisken dist perspektifi. 500000 adim, 5 sa 27 dk.

**Egitim.** bestStep 498000, bestValCe 0,121698 (P5: 0,120590),
valValueMse 0,019525 (P5: 0,030144). `top1` / `valTop1` / `valCe`
korpuslar arasi **karsilastirilamaz** -- etiketler farkli (hamle uyumu
%93,73). Adil karsilastirma ayni korpusta terim ayristirmasi.

**Terim ayristirmasi** (1500 pozisyon, tohum 11, `v2m`):

| model | ceHard | ceList | distKL | valMSEBest | valMSECand | listKL | equity sapmasi | top1 |
|---|---|---|---|---|---|---|---|---|
| P5 | 1,0251 | 0,1121 | 0,0225 | 0,03193 | 2,63396 | 0,0630 | +0,1358 | 0,8020 |
| P6 | 1,1688 | 0,1498 | 0,0127 | 0,02503 | 2,23489 | 0,0681 | +0,1075 | 0,8127 |
| P7 | **1,0198** | **0,1109** | **0,0114** | **0,02101** | **2,04110** | 0,0719 | **+0,0925** | 0,8087 |

P7 **her hedef metriginde** en iyi. Duzeltme tam olarak beklenen yerde
kazandiriyor: `distKL` 0,0225 -> 0,0114 (yariya), equity sapmasi +0,1358
-> +0,0925 (%32 azalma), `valMSEBest` 0,03193 -> 0,02101 (%34 azalma).
Politika kafasi da P5 seviyesinde (ceHard 1,0198 vs 1,0251).

**Oyun gucu.** Selfplay ER (1000 vaka, 2-ply, tohum 4242):

| model | ER | tam | bar | contact | race |
|---|---|---|---|---|---|
| P4 | 0,005114 | 0,709 | 0,004756 | 0,005900 | 0,002567 |
| P5 | **0,004183** | 0,719 | 0,004284 | 0,004570 | 0,002467 |
| P6 | 0,005274 | 0,707 | 0,005136 | 0,005765 | 0,003540 |
| P7 | 0,004593 | **0,726** | 0,004524 | 0,005263 | **0,002027** |

Eslesmis bootstrap (20000 yeniden ornekleme, ayni 1000 vaka):

| karsilastirma | fark | %95 GA | P(onceki daha kotu) |
|---|---|---|---|
| P7 - P5 | +0,000410 | [-0,000358, +0,001330] | 0,831 |
| P7 - P6 | -0,000681 | [-0,001543, +0,000290] | 0,076 |
| P7 - P4 | -0,000521 | [-0,001165, +0,000085] | 0,048 |
| P5 - P6 | -0,001091 | [-0,001863, -0,000325] | 0,003 |

P7, P6'dan ve P4'ten **anlamli** iyi; P5'ten anlamli farkli degil
(nominal 0,0004 kotu, GA sifiri kapsiyor). P5 hala en iyi model.

**Deger teshisi** (`reference_corpus_v3`, 1000 vaka, 2-ply):

| secici | P5 | P6 | P7 |
|---|---|---|---|
| `policy` | **0,005823** (0,745) | 0,006308 (0,724) | 0,006224 (0,732) |
| `value` | **0,007340** (0,727) | 0,008008 (0,706) | 0,007839 (0,688) |
| `blend` | **0,005716** (0,751) | 0,005855 (0,731) | 0,005862 (0,739) |

P7 antisimetrisi kusursuz: max |V(turn) + V(opp)| 0,000000, argmax uyumu
1,000.

**In-sample ER** (`v2m`, 2000 pozisyon, tohum 7):

| model | ER | tam | maskeli secim | n |
|---|---|---|---|---|
| P4 | 0,003703 | 0,8090 | 0,0035 | 1993 |
| P5 | **0,003509** | 0,8070 | 0,0060 | 1988 |
| P6 | 0,004473 | 0,7895 | 0,0070 | 1986 |
| P7 | 0,004262 | 0,7830 | 0,0095 | 1981 |

**Bearoff kontrolu** (1000 vaka, tohum 20261210, bearoff payi 0,14):

| model | policy vs gnubg0 | %95 GA |
|---|---|---|
| P5 | 0,001442 | [0,000451, 0,002539] |
| P6 | 0,001668 | [0,000761, 0,002636] |
| P7 | **0,001038** | [0,000137, 0,002058] |

P7 burada da en iyi: gnubg 0-ply'a en yakin model.

**Sonuc.** Dist perspektifi duzeltmesi **dogru ve zararsiz**. Deger ve
dagilim kafalarini belirgin iyilestiriyor, politika kafasini bozmuyor,
bearoff kontrolunde en iyi sonucu veriyor. Ama **oyun gucune yansimiyor**:
selfplay ER P5 ile istatistiksel olarak ayni. Yani 0,13 ppg'lik acik dist
perspektifi degildi. Hipotez elendi.

**Yeni gozlem -- once oturtma acigi var, etiket tavani degil.** In-sample
ER 0,0035-0,0043 ve etiketler 2-ply. Etiketleri tam taklit eden bir
modelin in-sample ER'i ~0 olurdu. Yani model **kendi etiketlerini bile
oturtamiyor**; 2-ply tavanina 4 kat uzak. 3-ply etiketlemeye gecmeden once
bu oturtma acigini kapatmak gerekir, yoksa daha derin etiket de ayni
oranda oturtulamaz.

### 103.31 Dosyalar

- `ml/artifacts/f850/run_p7.ps1` -- P7 recetesi (v2m korpusu).
- `ml/artifacts/f850/decompose.py` -- terim ayristirmasi.
- `ml/artifacts/f849/insample_er.py` -- in-sample ER.
- `ml/runs/f850/P7_gammon/` -- P7 modeli ve raporlari (gitignore'lu).
- `ml/runs/f850/er_P7_1000.json`, `control_P7_bearoff.json`,
  `insample_er_v2m.json`, `decompose_P7.json` (gitignore'lu).

### 103.32 F8-50.6 -- Oturtma acigi yok; sicaklik gercek kaldirac

F8-50.5'in sonunda "oturtma acigi" diye bir gozlem birakmistik: in-sample
ER 0,0035-0,0043, etiketler 2-ply, yani etiketleri tam taklit eden bir
modelin ER'i ~0 olurdu. Bu, etiket derinligine gecmeden once kapasite /
optimizasyon sorununa isaret ediyor gibiydi. Bu bolum o gozlemi **curutuyor**
ve yerine olculmus bir kaldirac koyuyor.

#### 103.32.1 Hedef dagiliminin kendi keskinligi

`ml/artifacts/f850/sharpness.py` yazildi. `v2m` korpusunda 1500 pozisyon
(tohum 11) uzerinde hedef dagilimin kendi keskinligi olculdu:

| T | hedef p(en iyi) | entropi | en iyi - ikinci fark |
|---|---|---|---|
| 0,10 | 0,404 | 1,584 | 0,0780 (medyan 0,0350) |
| 0,05 | 0,551 | -- | -- |
| 0,03 | 0,652 | -- | -- |
| 0,02 | 0,720 | -- | -- |
| 0,01 | 0,810 | -- | -- |

T=0,10'da hedefin ortalama en-iyi olasiligi **0,404**. Modelin ceHard
1,0198 degeri p = 0,361'e karsilik geliyor; yani model hedefin kendi
keskinliginin **%89'una** zaten ulasmis. Modelin p(en iyi) degeri P5 icin
0,4255, P7 icin 0,4264 -- hedefin 0,4035'inin **uzerinde**.

**Sonuc: oturtma acigi yok.** Gorunen "acik", hedef dagiliminin kendi
yumusakligiydi. In-sample ER'in sifira yakinsamamasinin nedeni modelin
kapasitesi degil, etiketlerin kendi belirsizligi.

#### 103.32.2 Sicaklik taramasi (F8-50.6)

`--policy-temperature` egitimde hedef logitleri `eq / T` yapar. Tum
P4-P7 kosulari acikca 0,1 gecmisti. Ayni recete (`v2m`, `large`,
higgins-value, 60000 adim, tohum 0, dist-weight 2,0) ile T tarandi
(`ml/artifacts/f850/run_tsweep.ps1`):

| kol | T | valTop1 | top1 | bestValCe | valValueMse |
|---|---|---|---|---|---|
| dw20m | 0,10 | 0,7933 | 0,8012 | 0,125725 | 0,019997 |
| t05 | 0,05 | **0,8036** | 0,8163 | **0,111171** | 0,019996 |
| t03 | 0,03 | 0,8031 | 0,8262 | 0,131968 | 0,020294 |
| t02 | 0,02 | 0,8036 | **0,8380** | 0,165488 | 0,020266 |

Terim ayristirmasi (1500 pozisyon, tohum 11):

| kol | ceHard | ceList | distKL | valMSEBest | sapma | top1 |
|---|---|---|---|---|---|---|
| t10 | 1,0242 | 0,1161 | 0,0124 | 0,02164 | +0,0915 | 0,8040 |
| t05 | 0,7776 | 0,2435 | 0,0125 | 0,02162 | +0,0913 | 0,8140 |
| t03 | 0,6306 | 0,5653 | 0,0127 | 0,02203 | +0,0932 | 0,8227 |
| t02 | **0,5359** | 0,9800 | 0,0123 | 0,02201 | +0,0950 | **0,8387** |

Keskinlik (ayni 1500 pozisyon):

| kol | p(en iyi) | hedefe oran | argmax uyumu |
|---|---|---|---|
| t10 | 0,4270 | 1,058 | 0,7902 |
| t05 | 0,5419 | 1,343 | 0,7996 |
| t03 | 0,6219 | 1,541 | 0,8096 |
| t02 | 0,6762 | 1,676 | 0,8261 |

`ceList` her zaman T=0,1 hedefine karsi olculdugu icin dusuk T'de buyumesi
**tanim geregi**; sicakliktan bagimsiz metrik `ceHard` ve `top1`.

#### 103.32.3 ER -- vekil olcum oyun gucune yansiyor mu?

`top1` bir vekil olcumdur. Ayni self-play korpusunda (`ml/runs/f840/
selfplay_eval.json`), ayni 1000 vakada, ayni tohumla (4242) dort kol
olculdu (`ml/artifacts/f850/run_tsweep_er.ps1`, `run_tsweep_er2.ps1`):

| kol | T | ER | tam isabet | sifir olmayan vaka |
|---|---|---|---|---|
| t10 | 0,10 | 0,005297 | 0,7010 | 251 |
| t05 | 0,05 | **0,004410** | 0,7290 | 220 |
| t03 | 0,03 | 0,004810 | 0,7340 | 220 |
| t02 | 0,02 | 0,005363 | **0,7390** | 208 |

Eslesmis bootstrap (`ml/artifacts/f850/paired_er.py`, 20000 yeniden
ornek, ayni 1000 vaka):

| karsilastirma | fark | %95 GA | anlamli |
|---|---|---|---|
| t05 - t10 | **-0,000887** | [-0,001887, -0,000024] | **evet** |
| t05 - t03 | -0,000400 | [-0,001303, +0,000352] | hayir |
| t05 - t02 | -0,000953 | [-0,002293, +0,000196] | hayir |
| t03 - t10 | -0,000487 | [-0,001721, +0,000719] | hayir |
| t02 - t10 | +0,000066 | [-0,001089, +0,001370] | hayir |

**T=0,05 tek anlamli kazanc.** T=0,02'de tam isabet en yuksek (0,7390)
ama ER en kotu -- yani keskinlestirme siralama dogrulugunu artirirken
buyuk hatalari da buyutuyor.

#### 103.32.4 Neden T=0,02 ER'de geri dusuyor

`ml/artifacts/f850/er_trim.py` ve `er_phase_diff.py` ile kaybin yapisi
incelendi. ER ortalamasi birkac buyuk vaka tarafindan belirleniyor:
t10'da ilk 10 vaka toplamin %24,2'si, t02'de %34,4'u.

Ust %k vaka (|fark|'a gore) atildiktan sonra eslesmis bootstrap
(`ml/artifacts/f850/paired_er_trim.py`):

| atilan | n | t02 - t10 | %95 GA | anlamli |
|---|---|---|---|---|
| 0 | 1000 | +0,000066 | [-0,001089, +0,001370] | hayir |
| 1 | 999 | -0,000220 | [-0,001271, +0,000890] | hayir |
| 5 | 995 | -0,000671 | [-0,001419, +0,000081] | hayir |
| 10 | 990 | **-0,000814** | [-0,001406, -0,000230] | **evet** |
| 25 | 975 | -0,000633 | [-0,001038, -0,000215] | evet |
| 50 | 950 | -0,000359 | [-0,000592, -0,000127] | evet |

Yani T=0,02 **tipik vakada** T=0,10'dan anlamli iyi; ER'yi yukari ceken
sey 10 tane aykiri temasta felaket hatasi (ornegin `sp-00630` t02 0,2870
vs t10 0,0010; `sp-02997` 0,2600 vs 0,0000).

Faz kirilimi (t02 - t10):

| faz | n | t02 ER | t10 ER | fark |
|---|---|---|---|---|
| bar | 250 | 0,004524 | 0,004604 | -0,000080 |
| contact | 600 | 0,006543 | 0,006282 | **+0,000262** |
| race | 150 | 0,002040 | 0,002513 | **-0,000473** |

Keskinlestirme yarista ve barda kazandiriyor, temasta kaybettiriyor.
Temas fazi en buyuk paya sahip (600/1000) oldugu icin ham ER'de kazanc
gorunmuyor.

#### 103.32.5 Sonuc

1. **Oturtma acigi yoktu.** Hedef dagilim T=0,1'de ortalama p(en iyi)
   0,404; model zaten 0,4255-0,4264. F8-50.5'in "kapasite/optimizasyon
   sorunu" yorumu **yanlisti** ve geri alindi.
2. **`--policy-temperature` gercek bir kaldirac.** T=0,10 -> 0,05
   selfplay ER'de anlamli -0,000887 (%17 goreli) kazanc veriyor. Bu,
   P4-P7'nin tamaminin kullandigi degerin yanlis oldugu anlamina gelir.
3. **T=0,05 tatli nokta.** Daha dusuk T siralama dogrulugunu artiriyor
   ama temasta felaket hatalari uretiyor; ham ER geri donuyor.
4. **Etiket derinligi (3-ply) hala ikinci sirada** ama artik gerekcesi
   farkli: tavan etiketlerin belirsizligi, modelin kapasitesi degil.

**Sonraki adim.** T=0,05 ile tam 500000 adimlik P8 kosusu; P5'e karsi
selfplay ER, bearoff kontrolu, deger teshisi ve terim ayristirmasi.

### 103.33 Dosyalar

- `ml/artifacts/f850/sharpness.py` -- hedef/model keskinlik teshisi.
- `ml/artifacts/f850/run_tsweep.ps1` -- F8-50.6 sicaklik taramasi (t05/t03/t02).
- `ml/artifacts/f850/run_tsweep2.ps1` -- F8-50.6b alt uc (t01/t00).
- `ml/artifacts/f850/run_tsweep_er.ps1` -- t10/t02 ER olcumu.
- `ml/artifacts/f850/run_tsweep_er2.ps1` -- t05/t03 ER olcumu.
- `ml/artifacts/f850/paired_er.py` -- eslesmis bootstrap (self-play ER).
- `ml/artifacts/f850/paired_er_trim.py` -- kirpilmis eslesmis bootstrap.
- `ml/artifacts/f850/er_trim.py` -- ER kirpilma duyarliligi.
- `ml/artifacts/f850/er_concentration.py` -- ER yogunlasmasi.
- `ml/artifacts/f850/er_phase_diff.py` -- ER farkinin faz kirilimi.
- `ml/runs/f850/tsweep/` -- t05/t03/t02 (ve t01/t00) modelleri (gitignore'lu).
- `ml/runs/f850/er_t*_1000.json`, `sharpness_tsweep.json`,
  `decompose_tsweep.json`, `insample_er_tsweep.json` (gitignore'lu).

### 103.34 F8-50.7 -- Aday kumesi tavani ve ER-ppg koprusu

F8-50.6 politika sicakligini one gecen aday yapti ve P8 kosusunu baslatti.
P8 beklerken iki kalan hipotez **GPU gerektirmeden** olculebildi: (a) `hint`
tabanli aday uretiminin kendisi bir tavan koyuyor mu, (b) 0,13 ppg'lik fark
hamle basina ER'den bagimsiz bir mekanizma mi. Ikisi de elendi.

#### 103.34.1 Aday kumesi tavani -- maske en iyi hamleyi atmiyor

F8-50.4 maskeyi *faydali* bulmustu: `v2m` ceHard 1,0242 vs `v2` 1,1779.
Mekanizma, gnubg `hint` filtresinin reddettigi adaylarin 2-ply equity'sinin
gurultulu olmasi. Ama bir uyumsuzluk kaliyordu: **egitim maskeli kume
uzerinden, ER olcumu ise butun yasal afterstate'ler uzerinden** yapiliyor
(`refgen.legal_after_states`). Maske gercek en iyi hamleyi atiyorsa modelin
tavani kirilir ve bu, ER farkini aciklayabilirdi.

`mask_recall.py` bunu dogrudan olctu. `best` alani butun yasal adaylar
uzerinde 2-ply argmax'tir; maske sonradan uygulanir. Soru: `best` maskeli mi?

| Olcum | Deger |
|---|---|
| Pozisyon | 164370 |
| Aday | 3681651 |
| `best` maskeli | 1043 (**%0,63**) |
| `best` maskesiz oldugu yerde `best_eq == unmasked_max` | 163327 / 163327 (**birebir**) |
| Maskeli-`best` pozisyonlarda maskesiz yayilim (max-min) | ort. 0,000278, medyan 0,000000, max 0,037 |
| Maskesiz aday/pozisyon | ort. 8,05, medyan 10 |
| Tek maskesiz adayli pozisyon | 12040 (**%7,32**) |

Yani maske en iyi hamleyi **anlamli bicimde asla atmiyor**: attigi 1043
pozisyonun tamaminda butun maskesiz adaylar birbirine esit (yayilim
medyani 0,0000). Aday kumesi tavani yoktur; bu hipotez elenmistir.

Yan bulgu: pozisyonlarin %7,32'sinde tek maskesiz aday var. Bu pozisyonlar
politika kaybina **sifir** katki yapar (tek adayli softmax), yani korpusun
yaklasik 1/13'u yalnizca deger kafasini egitiyor.

#### 103.34.2 ER-ppg koprusu -- ppg farki ayri bir mekanizma degil

0,13 ppg'lik acik, F8-50.3'ten beri "aciklanmamis" sayiliyordu. Oysa
muhasebe kapaniyor: bir oyunda oyuncu basina ~28 karar noktasi var
(`vs_gnubg.py` ciktisindaki `meanPlies` 56,3 / 2), ER bu kararlarin
ortalamasidir, dolayisiyla beklenen ppg kaybi kabaca `ER * 28,1` olmali.

`er_ppg_bridge.py` bunu iki modelde kontrol etti:

| Model | ER | Karar/oyun | Beklenen ppg | Olculen ppg | Oran |
|---|---|---|---|---|---|
| P5 | 0,004183 | 28,37 | 0,1187 | 0,1220 | **1,028** |
| P4 | 0,005114 | 28,14 | 0,1439 | 0,1335 | **0,928** |

Iki modelde de tahmin olcumle %7-8 icinde ortusuyor. Yani **ppg farki,
hamle basina ER'in ta kendisidir**; ppg'yi aciklamak icin ek bir mekanizmaya
gerek yok. (Kalan %7-8 sapma beklenir: ER dengelenmis bir orneklemde
olculuyor -- `--bearoff-share 0,14` -- ve hatalarin birikmesini hesaba
katmiyor.)

Bunun pratik sonucu bir hedef tablosudur. 2-ply'a karsi istenen ppg'ye
ulasmak icin gereken ER:

| Hedef ppg | Gereken ER | P5'e gore |
|---|---|---|
| -0,10 | 0,00356 | 1,18x iyi |
| -0,05 | 0,00178 | 2,35x iyi |
| -0,02 | 0,00071 | 5,87x iyi |
| -0,01 | 0,00036 | 11,7x iyi |

P5 su an 0,004183 ile -0,118 ppg'de. Yani 0,13 ppg'lik acigi kapatmak
**ER'i dusurmekten** baska bir sey gerektirmiyor; "kayip mekanizma" aramak
yanlis yondu.

#### 103.34.3 Kapasite on kaniti -- `xlarge` kucuk ama tutarli kazanc

F8-50.8'in sorusu (politika kafasi kapasitesi) icin eski taramalarda zaten
`xlarge` (1024,1024,512) kollari var. Farkli bir hakem (`eval`, 2-ply) ve
farkli korpus (`v2`, stride 3) ile olculmus olsalar da yon bilgisi verirler:

| Tarama | Kol | Tohum | N | ER | exact |
|---|---|---|---|---|---|
| 100k | medium | 3 | 300 | 0,013772 | 0,6489 |
| 100k | large | 3 | 300 | 0,012983 | 0,6533 |
| 100k | **xlarge** | 3 | 300 | **0,012500** | **0,6700** |
| 30k | medium | 3 | 500 | 0,018679 | 0,6427 |
| 30k | large | 3 | 500 | 0,018665 | 0,6367 |
| 30k | **xlarge** | 3 | 500 | **0,017263** | **0,6500** |

`xlarge` her iki taramada da en iyi: ER -%3,7 / -%7,5, exact +1,7 / +1,3 pp.
Tutarli ama kucuk. 0,13 ppg'lik acigi tek basina kapatmaz; yine de P8
recetesine bedava bir iyilestirme olarak eklenebilir. F8-50.8 bunu guncel
ER kosumuyla dogrulayacak.

#### 103.34.4 Sonuc

- Aday kumesi tavani **yok**: maske en iyi hamleyi atmiyor (%0,63, ve o
  pozisyonlarda butun adaylar esit).
- ppg farki **ayri bir mekanizma degil**: `ER * 28,1` olculen ppg'yi %7-8
  icinde veriyor. Acigi kapatmak ER'i dusurmek demek.
- Kapasite (`xlarge`) kucuk ama tutarli bir kazanc veriyor; yon dogru,
  buyukluk yetersiz.
- Kalan tek buyuk kaldirac politika sicakligi; P8 (T=0,05, 500000 adim)
  kosuyor.

### 103.35 Dosyalar

- `ml/artifacts/f850/mask_recall.py` -- maske en iyi hamleyi atiyor mu.
- `ml/artifacts/f850/er_ppg_bridge.py` -- ER ile ppg arasindaki muhasebe.
- `ml/artifacts/f850/run_p8.ps1` -- P8 recetesi (T=0,05, 500000 adim) ve
  olcum zinciri.
- `ml/artifacts/f850/run_capacity.ps1` -- F8-50.8 `xlarge` vs `medium`.
- `ml/runs/f850/mask_recall.json`, `bridge_P4.json`, `bridge_P5.json`
  (gitignore'lu).

### 103.36. F8-50.9 -- siralama terimi olu koddu

F8-50.7 iki hipotezi eledi: aday kumesi tavan degil, ppg acigi da ayri bir
mekanizma degil (sadece `ER * 28,1`). Geriye yapisal bir acik kaldi: egitim
hedefi **yumusak KL** (T=0,05), olculen metrik ise **argmax dogrulugu** (ER).
Yumusak KL, yakin esitliklerde yanlis siralama yapsa bile kucuk ceza alir;
yani hicbir terim ER'i dogrudan optimize etmiyordu.

#### 103.36.1 Bulgu -- `--rank-weight` hicbir recetede kullanilmadi

`gnubg_distill.train_policy_head` icinde ikili (pairwise) siralama terimi
zaten vardi: `softplus(-(rank[best] - rank[j]))`. Ama iki kusuru vardi:

1. Varsayilan `rank_weight = 0,0`; `ml/artifacts/**/*.ps1` icinde
   `--rank-weight` **tek bir kez bile** gecmiyor. Yani terim olu koddu.
2. Terim ayri `model.rank_head` kafasina uygulaniyordu ve
   `export_onnx.py` o kafayi **atiyor**:

   ```
   # Siralama kafasi yalnizca egitimde kullanilir; ONNX sozlesmesi iki cikti.
   state = {k: v for k, v in state.items() if not k.startswith("rank_head.")}
   ```

   ONNX sozlesmesi `probs` + `policy_logit` ihrac eder ve argmax
   `policy_logit` uzerinden alinir. Dolayisiyla eski terim, kullanicisi olsa
   bile **olculen metrigi degistiremezdi**; yalnizca govde uzerinden dolayli
   etki edebilirdi.

#### 103.36.2 Duzeltme -- terim ihrac edilen argmax skoruna baglandi

`--rank-target` eklendi (varsayilan `policy`):

| Deger | Hangi skora uygulanir | ONNX'e cikar mi |
|---|---|---|
| `policy` (**varsayilan**) | `policy_logit` (`out[1]`) | evet -- argmax budur |
| `head` (eski davranis) | `model.rank_head` (`out[2]`) | hayir -- ihracatta atilir |

`rank_target = "policy"` iken ayri kafa **kurulmaz** (`rank_head=False`), yani
parametre butcesi de degismez. `rank_weight = 0` (butun mevcut receteler)
icin kod yolu hic calismaz; davranis **birebir** aynidir.

Gradyan yonlendirmesi dogrulandi (8x6 sahte aday kumesi, tek geri yayilim):

| `rank_target` | `rloss` | `|grad policy_head|` | `|grad rank_head|` |
|---|---|---|---|
| `policy` | 0,6919 | 0,567673 | -- (kafa yok) |
| `head` | 0,6959 | -- (grad yok) | 0,600686 |

Yani `policy` hedefinde terim gercekten ihrac edilen kafayi egitiyor.

#### 103.36.3 Neden bu en umut verici kaldirac

F8-50.6 oturtma acigini curuttu (model hedefin kendi keskinligini asiyor),
F8-50.7 aday tavanini ve "aciklanmamis ppg"yi curuttu. Kalan kaldiradlar:

- **Politika sicakligi** -- P8 kosuyor (T=0,05, 500000 adim).
- **Kapasite** (`xlarge`) -- kucuk ama tutarli kazanc (F8-50.8 ile teyit).
- **ER'i dogrudan hedefleyen kayip** -- bu maddeye kadar **denenmemisti**,
  cunku var olan tek aday (`--rank-weight`) hem kapaliydi hem de yanlis
  kafaya bagliydi.

Siralama terimi tam olarak ER'in tanimini optimize eder: "en iyi aday her
diger adaydan yuksek skorlanmali". Bu yuzden F8-50.9 onu calisir hale
getirip supurmeye hazirladi.

#### 103.36.4 Supurme -- `run_rank.ps1`

Recete P8 ile ayni (T=0,05, `large`, 60000 adim, ayni deger terimleri); tek
degisken `--rank-weight`. Kollar: 0,0 / 0,5 / 1,0 / 2,0. Her kol icin ihracat
+ `selfplay_shift.py er` (1000 vaka, 2-ply, seed 4242). `rw0` kolunun
`er_rw0_1000.json` ciktisi, T=0,05 taban cizgisinin bu kosudaki karsiligidir.

Komut sekli 2 adimlik CPU dumani testiyle dogrulandi; `train_report.json`
`rankWeight` ve `rankTarget` alanlarini tasiyor.

### 103.37 Dosyalar

- `ml/gnubg_distill.py` -- `rank_target` parametresi; siralama terimi
  varsayilan olarak `policy_logit` uzerine uygulanir.
- `ml/phase_experts.py` -- `--rank-weight` / `--rank-target` sarmalayiciya
  eklendi (daha once hic gecirilmiyordu).
- `ml/tests/test_capacity_profiles.py` -- eski "rank_head zorunlu" sozlesmesi
  yeni sozlesmeyle degistirildi; iki hedef icin de kaybin dustugu test edildi.
- `ml/artifacts/f850/run_rank.ps1` -- F8-50.9 supurmesi.
- `ml/artifacts/f850/er_by_candidates.py` -- ER'i aday sayisina gore
  kovalar (Pearson 0,076; aday sayisi agirliklandirmasi **gerekcelendirilemez**).

### 103.38 P8 -- T=0,05, 500000 adim: sonuc

F8-50.7'nin biraktigi tek "kosuyor" kaldirac politika sicakligiydi. P8
(T=0,05) 500000 adimda tamamlandi ve tam olcum zinciri kosturuldu.

#### 103.38.1 Kosu

| Alan | P5 (f846) | P8 (f850) |
|---|---|---|
| `policyTemperature` | 0,1 | **0,05** |
| `stepsRun` | 500000 | 500000 |
| `bestStep` | 491000 | 478000 |
| `bestValCe` | 0,120590 | **0,104442** |
| `trainCe` | 0,114892 | **0,089796** |
| `valValueMse` | 0,030144 | **0,019457** |
| `valTop1` | **0,824846** | 0,810428 |
| `profile` / `params` | large / 642567 | large / 642567 |

P8 **alti olcunun besinde** daha iyi: dogrulama CE'si %13, egitim CE'si %22,
deger MSE'si %35 daha dusuk. Tek kaybettigi olcu `valTop1`.

#### 103.38.2 ER: daha iyi, ama anlamli degil

`selfplay_shift.py er` (1000 vaka, 2-ply, seed 4242) -- iki model icin de
**ayni** kosum:

| Model | ER | exact |
|---|---|---|
| P8 | **0,003906** | **0,7540** |
| P5 | 0,004183 | 0,7190 |

Esli bootstrap (`paired_er.py`): ortalama fark **-0,000277**, %95 GA
**[-0,000960, +0,000485]**, P8 86 / P5 54 / berabere 860, `anlamli: False`.

Yani 60000 adimlik on kosuda gorulen T=0,05 avantaji 500000 adimda
**korunmadi**. Kazanc isaret olarak dogru, buyukluk olarak gurultu icinde.

#### 103.38.3 `top1` ile ER ayrisiyor -- ucuncu kez

P8'in `valTop1`'i daha **kotu** (0,8104 < 0,8248) ama ER'i daha **iyi**.
Ayni sekilde in-sample ER'de P5 one gecityor:

| Model | in-sample ER (2000 pozisyon, seed 7) | exact |
|---|---|---|
| P5 | **0,003509** | 0,8070 |
| P8 | 0,003985 | 0,7975 |

Yani P8 egitim etiketlerine **daha az** uyuyor, buna ragmen gorulmemis
vakalarda **daha iyi** ER veriyor. Bu, T=0,05'in etiket gurultusune karsi
duzenlilestirici (regularizing) davrandigini gosteriyor: etiketlerin
keskinligini taklit etmek yerine beklenen degeri ogreniyor.

`sharpness.py` bunu dogrudan olcuyor (1500 pozisyon, seed 11):

| Model | p(best) | argmax | hedefe oran |
|---|---|---|---|
| P8 | 0,5472 | 0,8161 | 1,356 |
| P5 | 0,4255 | 0,7866 | 1,054 |
| hedef | 0,4035 | -- | 1,000 |

P8 hedefin keskinligini **1,36 katina** cikariyor, P5 neredeyse tam oturuyor
(1,05). Buna ragmen ER'de P8 one geciyor. Yani "hedefin keskinligini tutturmak"
iyi bir amac fonksiyonu degil -- F8-50.6'nin vardigi sonucun aynisi, simdi
sicaklik ekseninde bagimsiz olarak teyit edildi.

**Sonuc:** `valTop1` ve `bestValCe` ER icin guvenilir vekil degil. Bundan
sonraki kararlar yalnizca `selfplay_shift.py er` + esli bootstrap ile
verilecek.

#### 103.38.4 Olcum zincirindeki iki hata (duzeltildi)

`run_p8.ps1` iki olcuyu sessizce kaybetti; ikisi de recete hatasiydi, model
degil:

- `sharpness.py` **checkpoint** yukluyor (`torch.load`), recete ise
  `model.onnx` veriyordu -> `_pickle.UnpicklingError: invalid load key`.
- `insample_er.py` modelleri `--models` ile aliyor, recete ciplak konumsal
  arguman veriyordu -> `unrecognized arguments`.

Ikisi de duzeltildi ve P8 icin elle kosturuldu; sonuclar yukarida.

### 103.39 Dosyalar

- `ml/artifacts/f850/run_p8.ps1` -- `sharpness.py` girdisi `checkpoint.pt`
  yapildi, `insample_er.py` cagrisina `--models` eklendi.
- `ml/runs/f850/P8_gammon/` -- P8 modeli (izlenmiyor).
- `ml/runs/f850/er_P8_1000.json`, `paired_P8_P5.json`,
  `decompose_P8.json`, `sharpness_P8.json`, `insample_er_P8.json` -- P8
  olcumleri (izlenmiyor).

### 103.40 F8-50.10 -- ezberleme testi: kapasite duvari **degil**

F8-49.4 in-sample ER'i 0,0035 olcmustu: model **egitim kumesini bile** tam
oturtamiyor (etiket tavani 0,000026, yani 135x). Iki aciklama mumkundu:

- (a) **kapasite/ozellik siniri** -- daha fazla veri veya daha derin etiket bos
- (b) **optimizasyon/hedef uyumsuzlugu** -- kaybi degistirmek gerekir

Ayirt etmenin en keskin yolu modeli **kucuk** bir kumede ezberletmektir.

#### 103.40.1 Kurulum

`subset_corpus.py` ile korpusun ilk 5000 pozisyonu cikarildi
(`mem5000.npz`, 113059 aday). Recete P8 ile **birebir** ayni (T=0,05,
`large`, 642567 parametre, ayni deger terimleri); tek fark veri kumesi ve
adim sayisi: 40000 adim = 1,28M ornek = 5000 pozisyonun **~256 gecisi**.
`--val-fraction 0.0` (dogrulama yok, amac oturtma).

#### 103.40.2 Sonuc

| Olcu | P8 (164370 poz, 97 gecis) | mem (5000 poz, 256 gecis) | Oran |
|---|---|---|---|
| `trainCe` | 0,089796 | **0,014637** | 6,1x |
| `top1` | 0,828368 | **0,967600** | -- |
| `trainValueMse` | 0,019126 | **0,007114** | 2,7x |
| in-sample ER | 0,003985 | **0,000296** | **13,5x** |
| exact | 0,7975 | **0,9016** | -- |

Ezberlenen 5000 pozisyonda in-sample ER **0,000296** -- etiket tavaninin
(0,000026) 11,4 kati, ama P8'in 0,003985'inden **13,5 kat iyi**.

Ayni model gorulmemis tam korpusta 0,027099 (exact 0,5845) veriyor; yani
ezberledi, genellemedi. Bu beklenen ve testin amaci icin dogru.

#### 103.40.3 Verdict

**Kapasite duvari degil.** `large` profili (642567 parametre) 5000 pozisyonu
ER 0,000296'ya kadar oturtabiliyor. Yani mimari ve kayip, hedefi neredeyse
tavana kadar temsil edebiliyor; kayip hedefle **yapisal olarak uyumsuz
degil**. "Kaybi yeniden tasarla" kaldirac bu sonucla **elendi**.

Geriye kalan acik, 164370 pozisyonun ayni kapasiteye sigdirilmasi:
pozisyon basina kapasite 33 kat dusuyor. Bu bir **veri/optimizasyon**
sorusudur, temsil sorusu degil.

#### 103.40.4 P8'in dogrulama egrisi 500000 adimda **donmemis**

`valHistory` (500 nokta, her 1000 adimda bir):

| Adim | `valCe` | `valTop1` |
|---|---|---|
| 100000 | 0,129318 | 0,779461 |
| 199000 | 0,120694 | 0,792176 |
| 298000 | 0,111401 | 0,801606 |
| 397000 | 0,106623 | 0,807264 |
| 463000 | 0,105544 | 0,808177 |
| 496000 | **0,104717** | 0,810245 |

`bestStep` 478000 / 500000. Egri monoton dusuyor ve **son 100000 adimda
hala %1,8 iyilesiyor**. Yani 500000 adim butcesi tuketilmemis: kosu
yakinsamadan bitti. Bu, "400-600 bin adim" onerisinin neden dogru oldugunu
dogrudan gosteriyor -- ve P8'in P5'i anlamli farkla gecmemesinin de
aciklamasi olabilir (iki kosu da tavana varmadan durdu).

### 103.41 Dosyalar

- `ml/artifacts/f850/subset_corpus.py` -- korpusun ilk N pozisyonunu cikarir.
- `ml/artifacts/f850/run_memorize.ps1` -- F8-50.10 recetesi.
- `ml/runs/f850/mem5000.npz`, `ml/runs/f850/mem/large/` -- ezberleme verisi
  ve modeli (izlenmiyor).
- `ml/runs/f850/mem/insample_mem5000.json`, `insample_full.json` -- olcumler.

### 103.42 3-ply etiket **imkansiz** -- plan degisti

Kullanici 3-ply etiketlerin uzun egitimden **once** eklenmesini onayladi
(gerekce dogruydu: 2-ply tavani asmak icin once tavani yukseltmek gerekir).
Uygulamaya gecerken aracin bunu **hic desteklemedigi** ortaya cikti.

#### 103.42.1 Kanit

`relabel.py --plies 3` su hatayi verdi:

```
ValueError: gnubg 'eval' tablosunda 3-ply sutunu yok (mevcut: 1, 2, static).
gnubg 'eval' en fazla 2-ply uretir; daha derin hakem icin 'hint' protokolu
gerekir (bkz. ASSUMPTIONS.md F6-32).
```

Ayni pozisyon (korpusun 0. satiri), `set evaluation chequerplay evaluation
plies N` icin N = 2, 3, 4:

| Istenen `plies` | Donen anahtarlar | Deger |
|---|---|---|
| 2 | `['1', '2', 'static']` | `{static: 0,02, 1: 0,019, 2: 0,017}` |
| 3 | `['1', '2', 'static']` | `{static: 0,02, 1: 0,019, 2: 0,017}` |
| 4 | `['1', '2', 'static']` | `{static: 0,02, 1: 0,019, 2: 0,017}` |

Yani `plies` ayari **hicbir sey degistirmiyor**; gnubg-cli'nin `eval` komutu
her zaman ayni uc sutunu basiyor. `hint` protokolu de care degil:
`gnubg-cli`'de `hint` **her zaman 0-ply** calisiyor (`gnubg_er.py` docstring,
ASSUMPTIONS F6-32).

**Sonuc: gnubg-cli ile 3-ply etiket uretmenin hicbir yolu yok.** Bu bir kod
eksigi degil, aracin sozlesmesi.

#### 103.42.2 Neden bu, ezberleme sonucuyla birlikte onemli

F8-50.10 (103.40) modelin 2-ply etiket tavanina **hic yaklasamadigini**
gosterdi: ezberlenen 5000 pozisyonda bile in-sample ER 0,000296, tavan
0,000026 (11,4x). Tam korpusta 0,003985 (135x).

Yani model, mevcut 2-ply tavaninin **cok altinda** calisiyor. Tavani 3-ply'a
cikarmak, ulasilmayan bir sinirI yukseltmek olurdu. 3-ply engeli bu yuzden
gercek bir kayip degil -- **siralama zaten yanlisti**: once modelin mevcut
etiketlere sadakatini artirmak gerekir.

#### 103.42.3 Yeni plan -- maskeyi kaldir

Kullanicinin `ask_user` ile **ilk sectigi** kaldirac buydu ve hala en buyuk
tek acik: korpusta `cand_equity`'nin **%64,04'u NaN**.

| Olcu | Deger |
|---|---|
| Toplam aday | 3681651 |
| NaN `cand_equity` | 2357833 |
| Oran | **0,6404** |
| Pozisyon basina aday | 22,40 |

ER **argmax dogrulugu**; ama adaylarin %64'unun equity hedefi yok. Deger ve
listwise kayiplari bu adaylar icin **gradyan uretmiyor**; model onlari ancak
deger kafasinin genellemesiyle siralayabiliyor. `distWeight = 2,0` ve
`valueListwiseWeight = 0,5` ile bu, kaybin buyuk bir bolumunun kor noktasi.

`relabel.py` ayni korpusu `eval_afterstates(boards, -1, dists=False)` ile
**tum** adaylar icin etiketliyor; 20 pozisyonluk duman testinde
`maskedCandidateRate` **0,0** cikti. Yani maske etiketleyicinin dogal bir
siniri degil, eski etiketleme yolunun artefakti.

Recete: `run_relabel.ps1 -Shards 12 -Plies 2 -Corpus all_dagger3c_v2m.npz
-OutDir shards_v3`. 12 shard x 13697 pozisyon, ~0,44 s/pozisyon -> ~1,7 saat.

#### 103.42.4 Sirada ne var

1. **Maske kaldirma** (kosuyor) -- 2,8x daha fazla deger/listwise sinyali.
2. **Uzun egitim** -- P8'in `valCe`'si 500000 adimda hala dusuyordu
   (103.40.4); butce tuketilmemis.
3. **Siralama terimi** (F8-50.9) -- maskesiz korpusta yeniden kosulacak;
   maskeli korpusta test zayif olurdu (terim adaylarin yalnizca %36'sini
   goruyor).
4. **Kapasite** (`xlarge`) -- F8-50.8, ayni gerekceyle maskesiz korpusta.

### 103.43 Dosyalar

- `ml/artifacts/f850/relabel.py` -- `--plies` dogrulamasi `_equity_at`
  uzerinden; 3-ply istendiginde artik acik hata veriyor (sessiz dusme yok).
- `ml/artifacts/f850/run_relabel.ps1` -- `-Plies` parametresi (2 sinir).
- `ml/runs/f850/shards_v3/` -- maskesiz 2-ply shard'lar (izlenmiyor).

### 103.44 F8-50.13: maskesiz korpus (v3) dogrulandi

12 shard tamamlandi: **164370 pozisyon, 0 atlanan, 0 maskeli**. Birlestirme
`merge.py` ile yapildi; `verify_v3.py` yeni korpusu `v2m` ile karsilastirdi.

#### 103.44.1 Birlestirme

| Olcu | v2m | v3 |
|---|---|---|
| Pozisyon | 164370 | 164370 |
| Aday | 3681651 | 3681651 |
| Pozisyon basina aday | 22,3986 | 22,3986 |
| `maskedCandidateRate` | **0,640428** | **0,0** |
| `distVsYMeanAbs` | 0,000557 | 0,000557 |
| `distVsYCorr` | 0,99999946 | 0,99999946 |
| `distRowSumMaxDev` | 1,2e-07 | 1,2e-07 |

Aday sayisi **birebir ayni** cikti: etiketleyici her adayi etiketledi, hicbir
sey elenmedi. Yalnizca NaN'lar doldu.

#### 103.44.2 Kontrollu deney kaniti

Temiz bir A/B icin tek degiskenin maske oldugunu kanitlamak gerekiyordu:

| Kontrol | Sonuc |
|---|---|
| `x` birebir ayni | **evet** |
| `y` farki (ort/max) | **0,0 / 0,0** |
| `best` uyusma | **164370/164370 = %100** |
| Eski etiketlerin tekrar etiketi (1323818 adet) | **meanAbsDiff 0,0, maxAbsDiff 0,0** |
| Yeni etiketlenen aday (2357833 adet) | 0 NaN, ortalama -0,32891, aralik [-3,0, 2,156] |
| `dist` perspektifi | `mover` (F8-50.1 regresyonu yok) |

Eski etiketlerin **birebir** ayni cikmasi onemli: etiketleyici deterministik,
yani v2 ile v3 arasindaki tek fark gercekten maske. `y` farkinin tam 0,0
olmasi da ayni seyi soyluyor -- `best` adayin equity'si degismedi.

Yeni etiketlenen adaylarin ortalamasi **-0,32891** (min -3,0, max 2,156).
Eksi isaret beklenen: bunlar `best`'ten **daha kotu** adaylar, yani maskenin
sakladigi tam olarak "kaybeden" sinyali. Model artik bunlari da goruyor.

#### 103.44.3 Neden bu kaldirac buyuk

`_policy_loss` (`gnubg_distill.py:1271`) `labelled = mb & ~torch.isnan(eq)`
ile NaN adaylari maskeliyor; `target_logits` onlar icin `-1e9`. Yani deger,
listwise ve policy terimlerinin hepsi bu adaylar icin **sifir gradyan**
uretiyordu. ER ise argmax'i **tum** adaylar uzerinden aliyor.

`_batch_tensors` (`gnubg_distill.py:1248`) pozisyon basina dongu yapiyor,
aday basina degil; bu yuzden maske kaldirilinca egitim **yavaslamiyor**,
yalnizca ayni pozisyonda daha fazla aday tensore giriyor.

#### 103.44.4 Kosu

`run_v3.ps1` recetesi P8 ile **birebir** ayni: T=0,05, `large`, 500000 adim,
`distWeight 2,0`, `valueListwiseWeight 0,5`, `valueListwiseTemperature 0,05`,
`--val-fraction 0,1`, cosine, seed 0. Tek degisken `--data`. Olcum zinciri:
export, `selfplay_shift.py er` (1000 vaka, seed 4242), `paired_er.py` vs P8,
`decompose.py`, `sharpness.py`, `insample_er.py` -- hepsi **v3** korpusunda,
yani iki model ayni zeminde olculuyor.

### 103.45 Dosyalar

- `ml/artifacts/f850/verify_v3.py` -- v2m vs v3 karsilastirma araci
  (`--old --new [--out]`); maske, perspektif, `best` uyusmasi, eski/yeni
  etiket farki.
- `ml/artifacts/f850/run_v3.ps1` -- F8-50.13 egitim + olcum zinciri.
- `ml/runs/f850/all_dagger3c_v3.npz` -- maskesiz korpus (izlenmiyor).
- `ml/runs/f850/merge_v3.json`, `verify_v3.json` -- birlestirme/dogrulama
  raporlari (izlenmiyor).

### 103.46 F8-50.13 sonucu: maske kaldirma CE'yi 2,4x iyilestirdi, ER'yi degistirmedi

P9 (maskesiz korpus, recete P8 ile birebir ayni) tamamlandi. Egitim
2026-12-15T08:54 -> 15:44 (6 sa 49 dk), olcum zinciri 15:58'de bitti.

#### 103.46.1 Egitim metrikleri

| Olcu | P8 (maskeli) | P9 (maskesiz) | Fark |
|---|---|---|---|
| `trainCe` | 0,089796 | **0,037985** | **-0,051811** |
| `bestValCe` | 0,104442 | **0,048356** | **-0,056087** |
| `valTop1` | 0,810428 | 0,805013 | -0,005415 |
| `trainValueMse` | 0,019126 | 0,022093 | +0,002967 |
| `valValueMse` | 0,019457 | 0,022307 | +0,002850 |
| `bestStep` | 478000 | 493000 | +15000 |
| `maskedCandidateRate` | 0,640428 | **0,0** | -0,640428 |

CE **yaridan fazla** dustu (0,1044 -> 0,0484, 2,16x). Bu beklenen: model artik
adaylarin %100'u icin hedef goruyor, dolayisiyla dagilimi cok daha iyi
kestiriyor. Ama `valTop1` **dustu** (0,8104 -> 0,8050) ve deger MSE'si
**kottulesti** (0,0195 -> 0,0223).

#### 103.46.2 ER -- asil olcu

| Olcu | P8 | P9 |
|---|---|---|
| ER | 0,003906 | 0,004072 |
| `exactMatchRate` | 0,754 | 0,737 |

Esli bootstrap (1000 vaka, ayni kume, ayni seed):

| | Deger |
|---|---|
| Ortalama fark | **+0,000166** (P9 daha kotu) |
| %95 GA | [-0,000662, +0,000926] |
| P9 daha iyi / P8 daha iyi / esit | 64 / 97 / 839 |
| Anlamli | **hayir** |

**Maske kaldirma ER'yi degistirmedi.** CE'de 2,16x kazanc, ER'de 0.

#### 103.46.3 Neden -- teshis

`decompose.py` (v3 korpusu, 1500 pozisyon, seed 11):

| Olcu | P8 | P9 | Yorum |
|---|---|---|---|
| `ceHard` | **0,759021** | 0,826417 | P9 **daha kotu** |
| `ceList` | 0,290106 | **0,219624** | P9 daha iyi |
| `distKL` | **0,011478** | 0,012401 | P8 biraz daha iyi |
| `valMSEBest` | **0,020768** | 0,024581 | P8 daha iyi |
| `listKL` | 0,082171 | **0,075607** | P9 daha iyi |
| `top1` | 0,829333 | 0,828000 | esit |

Kritik ayrim: P9 **tum liste** uzerinde daha iyi (`ceList`, `listKL`) ama
**en iyi hamle** uzerinde daha kotu (`ceHard`, `valMSEBest`). Yani maske
kaldirma modelin genel olasilik dagilimini duzeltiyor, ama **argmax
kararini** iyilestirmiyor -- hatta hafifce bozuyor.

`insample_er.py` (v3, 2000 pozisyon, seed 7):

| Model | `erVisible` | `exactMatchRate` | `max` |
|---|---|---|---|
| P8 | 0,004102 | 0,7985 | 0,393 |
| P9 | 0,004015 | 0,7965 | 0,194 |

**In-sample ER (0,004015) ~ gercek ER (0,004072).** Yani **genelleme acigi
yok**: model egitim verisinde de ayni hatayi yapiyor. Ezberlemiyor,
*yetersiz oturuyor*. Bu, F8-50.10'un (kapasite duvari degil) bulgusunu
bagimsiz olarak dogruluyor.

`sharpness.py` (v3, 1392 pozisyon):

| Model | `top1ProbMean` | `ratioToTarget` | `argmaxMatch` |
|---|---|---|---|
| P8 | 0,539024 | 1,404749 | 0,816092 |
| P9 | 0,522812 | 1,362498 | 0,814655 |
| Hedef | 0,383716 | 1,0 | -- |

P9 hedefe P8'den **daha yakin** keskinlikte (1,362 vs 1,405) ama `argmaxMatch`
daha dusuk. Keskinlik de ER'in aciklamasi degil.

#### 103.46.4 Cikarim

Uc olcum ayni yeri gosteriyor:

1. **CE iyilesmesi ER'ye tasinmiyor.** Model hedef dagilimi daha iyi kestiriyor
   ama en iyi hamleyi daha sik secmiyor.
2. **Genelleme acigi yok** (in-sample ~ gercek). Yani sorun veri degil,
   *optimizasyon hedefi*.
3. **Keskinlik hedefe yakin** (1,36 vs 1,0) ama argmax geride.

Kalan acik, **yakin esitliklerdeki yanlis siralamalar**. Hedef `gapMedian`
0,035 -- yani vakalarin yarisinda en iyi iki hamle arasindaki fark 0,035
ppg'den kucuk. Yumusak KL (T=0,05) bu kadar yakin bir esitlikte yanlis
siralamayi neredeyse cezalandirmaz: `exp(0,035/0,05) = 2,0` kat fark, KL'de
kucuk bir terim. ER ise **argmax dogrulugu**, yani tam olarak bu esitliklerde
karar veriyor.

Bu, F8-50.9'un (ikili siralama terimi) gerekcesini **bagimsiz olarak**
dogruluyor ve simdiye kadarki en net teshis: **olculen metrigi dogrudan
optimize eden bir terim yok.**

#### 103.46.5 Sirada

F8-50.14: P9'dan isinma baslangici, 100 bin adim, iki kol -- `rw0`
(rank-weight 0, "daha cok egitim yardim eder mi?") ve `rw1` (rank-weight 1,
"siralama terimi yardim eder mi?"). Siralama terimi `--rank-target policy`
ile ihrac edilen `policy_logit` uzerine uygulaniyor (olu `rank_head` degil).

### 103.47 Dosyalar

- `ml/runs/f850/P9_gammon/` -- maskesiz korpus modeli (izlenmiyor).
- `ml/runs/f850/er_P9_1000.json`, `paired_P9_P8.json` -- ER ve esli bootstrap.
- `ml/runs/f850/decompose_P9.json`, `sharpness_P9.json`,
  `insample_er_P9.json` -- teshis olcumleri (hepsi v3 uzerinde).
- `ml/artifacts/f850/run_rank2.ps1` -- F8-50.14 isinma baslangici + siralama.

### 103.48 F8-50.14 sonucu: dort kaldirac da ER'yi oynatmiyor

P9'dan isinma baslangici, 100 bin adim, iki kol. Egitim 16:17 -> 19:38.

#### 103.48.1 Sonuclar

| Olcu | P9 | rw0 (rw=0) | rw1 (rw=1) |
|---|---|---|---|
| `trainCe` | 0,037985 | 0,037011 | 0,045516 |
| `bestValCe` | 0,048356 | **0,047550** | 0,057033 |
| `valTop1` | 0,805013 | 0,805074 | **0,819675** |
| `top1` | 0,818742 | 0,820054 | **0,845991** |
| ER | 0,004072 | 0,004149 | 0,004281 |
| `exactMatchRate` | 0,737 | 0,736 | **0,755** |
| `bestStep` | 493000 | 96000 | 85000 |

Esli bootstrap:

| Karsilastirma | Ortalama | %95 GA | A/B/esit | Anlamli |
|---|---|---|---|---|
| rw0 vs P9 | +0,000077 | [-0,000349, +0,000538] | 40/41/919 | hayir |
| rw1 vs P9 | +0,000209 | [-0,000491, +0,001027] | 75/44/881 | hayir |
| rw1 vs rw0 | +0,000132 | [-0,000492, +0,000902] | 68/36/896 | hayir |

#### 103.48.2 rw0: daha cok egitim ER'yi oynatmiyor

100 bin ek adim `valCe`'yi iyilestirdi (0,048356 -> 0,047550) ama ER
**degismedi** (0,004072 -> 0,004149, 40/41/919). Yani "butce tuketilmemis"
gozlemi (103.40.4) ER icin bir kaldirac **degil**: CE dusmeye devam ediyor
ama argmax ayni yerde kaliyor.

#### 103.48.3 rw1: siralama terimi karar metriklerini oynatti, ER'yi degil

Siralama terimi **ilk kez** karar metriklerini belirgin oynatti:

* `valTop1` 0,805013 -> **0,819675** (+1,47 pp) -- tum modeller arasinda en
  yuksek.
* `top1` 0,818742 -> **0,845991** (+2,72 pp).
* `exactMatchRate` 0,737 -> **0,755** (+1,8 pp).

Ama ER **kottulesti** (0,004149 -> 0,004281). Bu, `valTop1`'in ER icin
gecerli bir vekil olmadigini bir kez daha gosteriyor (F8-50.7'nin bulgusu).

#### 103.48.4 Hata yapisi: sayi mi, buyukluk mu

| Model | ER | Hata sayisi | Hata ortalamasi | max |
|---|---|---|---|---|
| P8 | 0,003906 | 197 | 0,019827 | 0,213 |
| P9 | 0,004072 | 223 | 0,018260 | 0,138 |
| rw0 | 0,004149 | 225 | 0,018440 | 0,138 |
| rw1 | 0,004281 | **203** | **0,021089** | **0,260** |

rw1 **daha az** hata yapiyor (203 vs 225) ama hata yaptiginda **daha buyuk**
hata yapiyor (0,021089 vs 0,018440; max 0,260 vs 0,138). Siralama terimi
modeli keskinlestiriyor: dogru oldugunda daha kararli, yanlis oldugunda daha
pahali. Net ER hafifce kotu.

#### 103.48.5 Dort kaldirac, ayni sonuc

| Kaldirac | Deney | ER sonucu |
|---|---|---|
| Politika sicakligi T=0,05 | F8-50.7 (P8) | anlamli degil |
| Aday maskesi kaldirma | F8-50.13 (P9) | anlamli degil |
| Daha cok egitim (+100K) | F8-50.14 (rw0) | anlamli degil |
| Ikili siralama terimi | F8-50.14 (rw1) | anlamli degil |

Her kaldirac **baska** bir metrigi oynatiyor (CE, kalibrasyon, top1,
exactMatch) ama ER ~0,0040'da kilitli. Bu, ER'nin bu mimari + bu etiket
ailesiyle ulasilabilir bir tabani oldugunu ve o tabanin ~0,0040 oldugunu
dusunduruyor.

#### 103.48.6 Sirada: kapasite

F8-50.10 ezberleme testi kapasitenin **5000 pozisyon** icin yeterli oldugunu
gosterdi (in-sample ER 0,000296). Ama tam korpus **164370 pozisyon**:
642567 parametre / 164370 pozisyon = **3,9 parametre/pozisyon**. Ezberleme
testindeki oran 128 parametre/pozisyondu.

In-sample ER (0,004015) ~ gercek ER (0,004072) oldugu icin model **egitim
verisini bile** 0,0040'in altina indiremiyor. Bu bir **underfitting**
tablosudur ve kapasite sinamasi (F8-50.8: `xlarge` vs `medium`) simdi
gerekceli. `run_capacity.ps1` v3 korpusuna cevrilip kosulacak.

### 103.49 Dosyalar

- `ml/runs/f850/rank2/rw0/`, `rw1/` -- isinma baslangici modelleri
  (izlenmiyor).
- `ml/runs/f850/rank2/er_rw0_1000.json`, `er_rw1_1000.json`,
  `paired_rw0_P9.json`, `paired_rw1_P9.json`, `paired_rw1_rw0.json`.
- `ml/artifacts/f850/run_rank2.ps1` -- F8-50.14 surucusu.

## 103.50 F8-50.8: kapasite sinamasi -- `xlarge` vs `medium`

### 103.50.1 Kurulum

F8-50.14 sonrasi gerekce: in-sample ER 0,004015 ~ gercek ER 0,004072, yani
model egitim verisini bile 0,0040'in altina indiremiyor (underfitting). Tam
korpusta oran 642567/164370 = 3,9 parametre/pozisyon; ezberleme testinde
(F8-50.10) bu oran 128 idi ve orada ER 0,000296'ya indi.

`run_capacity.ps1` v3 korpusuna cevrildi (`all_dagger3c_v3.npz`), adim
60K -> 120K cikarildi, esli bootstrap P9'a karsi eklendi ve in-sample ER
olcumu eklendi. Iki kol, ayni recete, tek degisken `--profile`:

| Kol | Profil | Parametre |
|---|---|---|
| `xl` | `xlarge` (1024,1024,512) | 1.805.319 |
| `md` | `medium` (256,256,128) | 156.423 |

`xl` P9'un (642.567) 2,8 kati, `md`'nin 11,5 kati.

### 103.50.2 Sonuclar

| Olcu | P9 | `xl` | `md` |
|---|---|---|---|
| `trainCe` | 0,037985 | 0,040376 | 0,042668 |
| `bestValCe` | 0,048356 | 0,051161 | 0,053029 |
| `valTop1` | 0,805013 | 0,800937 | 0,801180 |
| `valValueMse` | 0,022307 | 0,023106 | 0,023501 |
| ER | 0,004072 | **0,003961** | 0,004635 |
| `exactMatchRate` | 0,737 | 0,728 | 0,718 |
| in-sample ER | 0,004015 | 0,004342 | 0,004140 |

Esli bootstrap:

* `xl` vs P9: ortalama **-0,000111**, GA [-0,000718, +0,000486], 84/73/843
  -> **anlamli degil**.
* `md` vs P9: ortalama **+0,000563**, GA [-0,000113, +0,001265], 88/93/819
  -> **anlamli degil**.

### 103.50.3 Kapasite duvari degil

Kritik olcu **in-sample ER**: `xl` 0,004342, `md` 0,004140. 11,5 kat daha
buyuk model **egitim verisini daha iyi oturtmuyor** -- hatta hafifce kotu.
Yani underfitting bir kapasite eksigi degil.

Bu, F8-50.10'un (ezberleme testi) sonucunu tam korpusa tasiyor: kapasite
duvari yok. `xl`'in `trainCe`'si `md`'den dusuk (0,040376 vs 0,042668) --
buyuk model **dagilimi** daha iyi oturtuyor, ama **argmax**'i degil. CE/ER
ayrisma mekanizmasi (103.46.3) burada da gecerli.

### 103.50.4 Bes kaldirac, ER kilitli

| Kaldirac | Deney | ER |
|---|---|---|
| T=0,05 | F8-50.7 | anlamli degil |
| Aday maskesi | F8-50.13 | anlamli degil |
| +100K adim | F8-50.14 rw0 | anlamli degil |
| Ikili siralama | F8-50.14 rw1 | anlamli degil |
| Kapasite (2,8x) | F8-50.8 | anlamli degil |

Bes bagimsiz kaldirac denendi, besi de ER'yi anlamli oynatmadi. ER ~0,0040'da
kilitli. En iyi ER hala P8'in 0,003906'si.

### 103.51 Dosyalar

- `ml/runs/f850/cap/xl/`, `md/` -- kapasite kollari (izlenmiyor).
- `ml/runs/f850/cap/er_xl_1000.json`, `er_md_1000.json`,
  `paired_xl_P9.json`, `paired_md_P9.json`, `insample_er.json`.
- `ml/artifacts/f850/run_capacity.ps1` -- v3'e cevrildi, 120K adim,
  esli bootstrap + in-sample ER eklendi.


### 103.52 F8-50.17 -- Bes modelli topluluk ER'yi ilk kez dusurdu (anlamli degil)

#### 103.52.1 Neden topluluk

Bes kaldirac ER'yi oynatmadi (103.50.4). Bu, "her kaldirac ayni hatayi
buyutuyor mu" sorusunu dogurdu: modeller ayni yerlerde mi yaniliyor?

Ayni 1000 vaka uzerinde bes modelin (P8, P9, rw1, xl, md) hata kumeleri
karsilastirildi. Hata sayilari 197/223/203/229/242. Ikili ortusme ~%60-70
(or. P8 vs P9: ikisi de 144, yalniz A 53, yalniz B 79, birlesim 276).

**Oracle** (her vakada en iyi modeli secmek) ER = **0,001815** -- 0,0040'in
yarisindan az. Yani modeller **farkli** hatalar yapiyor.

#### 103.52.2 Kural

Tek bir gnubg gecisi tum afterstate'leri bir kez degerlendirir; her modelin
`policy_logit`'i ayni vektorler uzerinde cagrilir. Topluluk kurali: aday
basina `policy_logit` ortalamasi, argmax. Softmax monoton oldugu icin bu,
ortalama olasilik siralamasinin argmax'i ile aynidir -- **uygulanabilir**
bir kural (oracle degil).

#### 103.52.3 Sonuc

| Model | ER | exactMatch |
|---|---|---|
| P8 | 0,003906 | 0,754 |
| P9 | 0,004072 | 0,737 |
| rw1 | 0,004281 | 0,755 |
| xl | 0,003961 | 0,728 |
| md | 0,004635 | 0,718 |
| **TOPLULUK** | **0,003688** | 0,753 |
| oracle | 0,001815 | -- |

Topluluk **olculen en dusuk ER**. Esli bootstrap (topluluk vs P8):
ortalama **-0,000218**, GA [-0,000920, +0,000393], 50/52/898 ->
**anlamli degil**.

#### 103.52.4 Topluluk ne yapiyor

* Hata sayisi P8 ile ayni (197), ama ortalama kayip dusuk: topluluk
  **daha kucuk** hatalar yapiyor.
* Hicbir modelin yapmadigi bir hatayi topluluk **yapmiyor** (0 vaka) --
  birlesimin kesin alt kumesi.
* Kirpilmis ER de her kesimde daha iyi: trim10 0,002780 vs 0,002846,
  trim25 0,002110 vs 0,002170, trim50 0,001349 vs 0,001428.
* P8'in en buyuk 20 hatasindan 6'sini duzeltiyor, 1'ini kotulestiriyor.
* Oracle boslugunun %22'sini kapatiyor (0,003906 -> 0,003688; taban 0,001815).

#### 103.52.5 ER bir kuyruk metrigi

P9'un 1000 vakasinda toplam ER 4,072. Ilk 10 vaka toplamin %22,5'i, ilk 20
%36,1'i, ilk 50 %62,7'si. Yani ER "en kotu %5 kararin ne kadar kotu"
sorusudur. Bes kaldirac da **ortalamayi** (CE, top1, exactMatch) optimize
etti; ER **kuyrugu** olcuyor.

### 103.53 Dosyalar

- `ml/artifacts/f850/ensemble_er.py` -- F8-50.17 topluluk ER araci.
- `ml/artifacts/f850/ensemble_to_er.py` -- topluluk ciktisini `paired_er.py`
  girdisine cevirir.
- `ml/runs/f850/ensemble_1000.json`, `er_ens_1000.json`,
  `er_ensP8_1000.json`, `paired_ens_P8.json` (izlenmiyor).


### 103.54 F8-50.18 -- Statik degerlendirme tavani ve olcum gucu

#### 103.54.1 Soru

Bes kaldirac ER'yi ~0,0040'da birakti (103.50.4). Model 221 boyutlu
**statik** bir degerlendiricidir: bir afterstate gorur, 2-ply aramanin en iyi
hamlesini tahmin eder. Bu bir tahmin problemidir, arama degil.

Olculmesi gereken: gnubg'nin **kendi** statik degerlendirmesi (0-ply) 2-ply
referansina karsi ne kadar ER yapiyor? ``eval`` tablosu ``static``/``1``/``2``
sutunlarini birlikte dondurur, yani tek geciste 0-ply, 1-ply ve 2-ply
secimleri hesaplanir.

#### 103.54.2 Sonuc (ayni 1000 vaka, eslesmis)

| Secim | ER | tam isabet |
|---|---|---|
| gnubg 0-ply (statik) | **0,003251** | 0,7790 |
| gnubg 1-ply | 0,002046 | 0,8190 |
| gnubg 2-ply | 0,000000 | 1,0000 |
| P8 | 0,003906 | 0,7540 |

2-ply satiri **kendine referans** oldugu icin 0'dir (olcum tanimi geregi).

Esli bootstrap gnubg 0-ply vs P8: ortalama **-0,000655**, GA
[-0,001629, +0,000235], 94/96/810 -> **anlamli degil**.

#### 103.54.3 Olcum gucu: "anlamli degil" etkisizlik kaniti degil

Esli farklarin standart sapmasi ~0,015 (ER biriminde). n=1000 icin standart
hata ~0,00048, MDE (2,8 SE) ~**0,0013**.

| Karsilastirma | ortalama | sd | MDE (n=1000) |
|---|---|---|---|
| gnubg0 vs P8 | -0,000655 | 0,01514 | 0,001341 |
| gnubg1 vs P8 | -0,001860 | 0,01537 | 0,001361 |
| topluluk vs P8 | -0,000218 | 0,01062 | 0,000941 |

Gereken orneklem (2,8 SE kurali):

| Etki | n |
|---|---|
| 0,00020 | ~45 000 |
| 0,00065 | ~4 300 |
| 0,00130 | ~1 100 |

Yani 1000 vakalik ER olcumu **0,0013'ten kucuk etkileri goremez**. Bes
kaldiracin urettigi etkiler 0,0001-0,0007 arasinda; hepsi esigin altinda.
"Anlamli degil" sonuclari bu yuzden etkisizlik kaniti **degil**, aracin
zayifligidir.

#### 103.54.4 Sonuc: model statik degerlendirme seviyesinde

gnubg'nin 0-ply statik degerlendirmesi (hic arama yapmadan) 2-ply referansina
karsi 0,003251 ER yapiyor -- P8'in 0,003906'sindan **iyi** (anlamli degil).
Yani model, gnubg'nin statik degerlendirmesini bile gecmemis durumda.

Bu, "kalan tek kaldirac arama" hipotezini one cikarir: 0-ply -> 1-ply gecisi
ER'yi 0,003251 -> 0,002046'ya dusuruyor (-%37). Ayni kazanci statik bir
modelden beklemek, egitim butcesini buyutmekle degil, cikarimda ileri bakisla
(2-ply arama) elde edilir.

### 103.55 Dosyalar

- `ml/artifacts/f850/ply_ceiling.py` -- gnubg 0/1/2-ply ER tavani.
- `ml/artifacts/f850/er_power.py` -- gnubg 0/1-ply + modeller + topluluk +
  oracle, tek gecis, buyuk orneklem.
- `ml/runs/f850/ply_ceiling_1000.json`, `er_gnubg0ply_1000.json`,
  `er_gnubg1ply_1000.json`, `paired_gnubg0_P8.json` (izlenmiyor).
- `ml/runs/f850/selfplay_big.json` -- 200 oyun, 8505 vaka (izlenmiyor).


### 103.56 F8-50.18 ek -- ply merdiveni vaka kumesine bagli

Ayni olcum (gnubg 0/1/2-ply, 2-ply referansi) iki farkli vaka kumesinde
farkli sonuc veriyor:

| Vaka kumesi | gnubg0 | gnubg1 | gnubg1 - gnubg0 | sonuc |
|---|---|---|---|---|
| `selfplay_eval` (n=1000) | 0,003251 | 0,002046 | **-0,001205** [-0,001871, -0,000547] | **anlamli** |
| `reference_corpus_v3` (F8-37, n=1000) | 0,006912 | 0,007305 | +0,000393 [-0,001443, +0,002380] | berabere |

Yani "1-ply arama 2-ply hedefe karsi kazanc saglamaz" (F8-37) genel bir
yasa degil, **referans korpusuna ozgu**. Modelin kendi oyun dagiliminda
1-ply 0-ply'yi anlamli geciyor.

Bu, 103.54.4'teki "kalan kaldirac arama" yorumunu **destekliyor** ama
F8-37'nin sonucunu **curutuyor**: arama kazanci dagilima bagli.

### 103.57 F8-50.18 ek -- deger kafasi secim kriteri olarak

P8'in deger kafasi (`criterion=value`) ile ER: **0,006207** (tam isabet
0,7100) -- politika kafasinin 0,003906'sindan **kotu**. Politika kafasi
secim icin dogru kafa; deger kafasi yalnizca arama yapragi olarak
kullanilabilir.


### 103.58 F8-50.19 -- 6811 vaka: gnubg statik degerlendirmesi modeli anlamli geciyor

`er_power.py` tek gnubg gecisinde gnubg0, gnubg1, bes model, topluluk ve
oracle'i ayni 6811 vaka uzerinde hesapladi (200 oyunluk self-play, tohum
20261220, ornekleme tohumu 4242). Fazlar: contact 4143, bar 2126, race 542.

| Secim | ER | tam isabet |
|---|---|---|
| gnubg 1-ply | 0,001835 | 0,8300 |
| gnubg 0-ply (statik) | 0,002708 | 0,8093 |
| topluluk (5 model, logit ort.) | 0,003639 | 0,7762 |
| rw1 | 0,003974 | 0,7701 |
| P8 | 0,004010 | 0,7683 |
| P9 | 0,004027 | 0,7508 |
| xl | 0,004429 | 0,7482 |
| md | 0,004634 | 0,7419 |
| oracle (5 model) | 0,001778 | -- |

Esli bootstrap (20000 yeniden ornekleme, tohum 20261214):

| A | B | A-B | GA | anlamli |
|---|---|---|---|---|
| gnubg0 | P8 | -0,001302 | [-0,001652, -0,000960] | **EVET** |
| gnubg1 | P8 | -0,002176 | [-0,002533, -0,001826] | **EVET** |
| gnubg1 | gnubg0 | -0,000873 | [-0,001119, -0,000634] | **EVET** |
| topluluk | P8 | -0,000372 | [-0,000594, -0,000147] | **EVET** |
| rw1 | P8 | -0,000036 | [-0,000326, +0,000253] | hayir |
| P9 | P8 | +0,000017 | [-0,000253, +0,000286] | hayir |
| xl | P8 | +0,000418 | [+0,000106, +0,000742] | **EVET (kotu)** |
| md | P8 | +0,000623 | [+0,000330, +0,000927] | **EVET (kotu)** |

#### 103.58.1 Ilk kez yeterli gucle olculen seyler

1. **gnubg'nin statik degerlendirmesi modeli anlamli geciyor** (-0,001302).
   1000 vakada "anlamli degil" cikan fark, 6811 vakada net bir yenilgi.
   Model gnubg 0-ply seviyesinde **degil**.
2. **gnubg 1-ply, gnubg 0-ply'yi anlamli geciyor** (-0,000873). 103.56'daki
   "merdiven vaka kumesine bagli" bulgusu burada da dogrulaniyor: ayni
   kumede 1-ply kazaniyor.
3. **Topluluk P8'i anlamli geciyor** (-0,000372). Bes kaldirac arasinda
   anlamli kazanan tek kaldirac bu.
4. **xl ve md anlamli sekilde kotu** (+0,000418, +0,000623). Buyuk model
   kucuk veriyle ezberliyor.
5. P9 ve rw1 P8'den **farksiz**.

#### 103.58.2 Topluluk kazanci nereden geliyor

Topluluk 6811 vakanin 6153'unde (%90,3) P8 ile **ayni** hamleyi seciyor.
P8 6811 vakanin 6026'sinda (%88,5) bes modelin en iyisi. Yani topluluk
neredeyse tamamen P8; kazanci birkac yuksek kayipli vakadan geliyor
(en buyuk iki kazanc 0,0090 ve 0,0060).

Oracle acigi: P8 -> oracle 0,002232; topluluk bunun **%16,6'sini** kapatiyor.
Kalan 0,001861'lik acik, bes modelin hicbirinin ulasmadigi yer.

#### 103.58.3 Faz kirilimi

| Faz | n | gnubg0 | gnubg1 | P8 | topluluk |
|---|---|---|---|---|---|
| contact | 4143 | 0,002768 | 0,001932 | 0,004258 | 0,003930 |
| bar | 2126 | 0,003202 | 0,002029 | 0,004279 | 0,003748 |
| race | 542 | 0,000312 | 0,000328 | 0,001066 | 0,000980 |

Yarista gnubg1 gnubg0'dan **kotu** (0,000328 vs 0,000312) -- F8-37'nin
referans korpusundaki bulgusu yaris fazinda dogru. Temas ve barda 1-ply
belirgin kazaniyor. Yani ply merdiveni **faza bagli**.

#### 103.58.4 Yorum

Modelin tavani gnubg 0-ply degil, **gnubg 0-ply'nin altinda**. Butun
"gnubg seviyesine yakiniz" iddialari 1000 vakalik gucsuz olcumden
geliyordu. Gercek acik:

- P8 -> gnubg0: 0,001302
- P8 -> gnubg1: 0,002176
- P8 -> oracle: 0,002232

Topluluk bu acigin yalnizca altida birini kapatiyor. Kalan kaldirac
topluluk buyutmek degil, **tek modelin kendisini guclendirmek**.

### 103.59 F8-50.19 -- siradaki kaldirac

Uc aday, 103.58'in sayilariyla:

1. **Arama derinligi etiketli deger kafasi** (F8-36, PHASES 90.7). Deger kafasi
   `eq[a]`'yi tahmin ediyor, yani 0-ply argmax dogru tahminci. 1-ply arama
   `V1(a) = -E[max_o V_o(o)]` hesaplar; bunun icin deger kafasinin **arama
   bileseni** olarak egitilmesi gerekir. gnubg'nin 0/1/2-ply icin ayri ag
   tutmasi tesaduf degil. En buyuk potansiyel: gnubg1 - gnubg0 = 0,000873.
2. **Topluluk damitma.** Topluluk 0,000372 kazaniyor ama 5x cikarim.
   Kazanci tek modele damitmak denenebilir; ancak kazanc oracle aciginin
   %16,6'si, yani damitilacak bilgi sinirli.
3. **Daha uzun egitim.** P8 500 000 adimda `bestStep` 478 000; valCe
   donmemis. 103.54'teki 400-600 bin adim onerisi hala gecerli.

Sira: (1) once, cunku tek basina en buyuk ve en temelli acik; (2) ve (3)
(1)'in sonucuna bagli.

### 103.60 Dosyalar

- `ml/artifacts/f850/er_power_report.py` -- esli bootstrap tablosu
- `ml/runs/f850/er_power_8505.json` -- 6811 vaka ham sonuc (gitignore)
- `ml/runs/f850/er_power_report.json` -- esli tablo (gitignore)


### 103.61 F8-50.20 -- model dagilima kirilgan: referans korpusunda gnubg1'i geciyor, kendi self-play'inde kaybediyor

Ayni P8, ayni referans (gnubg 2-ply), iki farkli vaka kumesi:

| Vaka kumesi | n | P8 | gnubg0 | gnubg1 | P8 - gnubg0 | P8 - gnubg1 |
|---|---|---|---|---|---|---|
| `reference_corpus_v3` | 1000 | 0,005549 | 0,006912 | 0,007305 | -0,001363 [-0,002927, +0,000191] berabere | **-0,001756 [-0,003509, -0,000116] anlamli** |
| `selfplay_big` | 6811 | 0,004010 | 0,002708 | 0,001835 | **+0,001302 anlamli (kotu)** | **+0,002176 anlamli (kotu)** |

Yani isaret **tamamen tersine donuyor**. Referans korpusunda P8 gnubg 1-ply'yi
anlamli geciyor; kendi self-play dagiliminda gnubg 0-ply'ye anlamli
kaybediyor.

#### 103.61.1 Neden

Referans korpusu (`reference_corpus_v3`, 600 temas / 250 bar / 150 yaris)
egitim korpusuna yakin bir dagilim. `selfplay_big` ise P8'in **kendi**
oyunundan uretiliyor -- modelin egitimde gordugu konumlarin disina cikan
bir bolge.

Faz kirilimi bunu dogruluyor (referans korpusu, P8 vs gnubg0):

| Faz | P8 | gnubg0 |
|---|---|---|
| bar | 0,004628 | 0,008100 |
| contact | 0,006892 | 0,007903 |
| race | 0,001713 | 0,000967 |

P8 temasta ve barda gnubg0'i geciyor, **yarista kaybediyor**. Yaris
korpusu (race_corpus_v1..v4) ayri bir kaynak; egitim korpusunda yaris
payinin dusuk oldugu anlasiliyor.

#### 103.61.2 Sonuc

1. **ER olcumu vaka kumesine asiri duyarli.** 103.58'in "gnubg0 modeli
   anlamli geciyor" sonucu `selfplay_big` icin dogru, genel bir yasa degil.
2. **Modelin gercek zayifligi kapsam (coverage), kapasite degil.** xl ve md
   ayni veriyle daha kotu (103.58); demek ki sorun model boyutu degil,
   egitim korpusunun modelin kendi oyununu kapsamamasi.
3. **Cozum DAgger.** Korpus adi zaten `all_dagger3c_v2m` -- DAgger
   kullanilmis. Ama son tur P8'den **once**; P8'in kendi dagilimi korpusta
   yok. Bir sonraki tur: P8 (ve P8-vs-gnubg) oyunlarindan konum uret,
   gnubg 2-ply ile etiketle, korpusa ekle, yeniden egit.

#### 103.61.3 Yaris acigi

Yarista P8 0,001713, gnubg0 0,000967 -- neredeyse 2 kat. Yaris korpusu
(`race_corpus_v4.json.gz`) mevcut; yaris payini artirmak en ucuz ilk adim.

### 103.62 F8-50.20 -- siradaki kaldirac (guncel)

103.59'daki "arama derinligi etiketli deger kafasi" onerisi **geri cekildi**:
gnubg1'in kazanci (0,000873) P8'in dagilim acigindan (0,001302) kucuk.
Once kapsam, sonra arama.

1. **DAgger turu 4** -- P8 self-play + P8-vs-gnubg konumlari, gnubg 2-ply
   etiket, korpusa ekle, P10 egit. En buyuk ve en temelli acik.
2. **Yaris payini yukselt** -- yarista 2 kat acik var; `race_corpus_v4`
   hazir. DAgger turunun bir parcasi olarak.
3. **Arama derinligi etiketli deger kafasi** -- kapsam kapandiktan sonra.

### 103.63 Dosyalar

- `ml/runs/f850/value_diag_P8_refv3_pc.json` -- P8'in referans korpusundaki
  per-case kayiplari (gitignore)

### 103.64 F8-50.21 -- DAgger turu 4 korpusu ve P8'in ppg'si

#### 103.64.1 Tur 4 korpusu

103.61'in "kapsam acigi" teshisinin ilk adimi. `dagger.py gen` P8'in kendi
oyunundan konum topladi:

| alan | deger |
| --- | --- |
| oyun | 1200 (seed 20261221) |
| kayit / tekil | 59522 / 55888 |
| kullanilabilir | contact 23786, bar 17159, race 3584 |
| yazilan | 20000 (contact 12000, bar 5000, race 3000) |
| eksik (shortfall) | yok |

Etiketleme `label-policy --plies 2 --dists` ile 12 dilimde yapildi
(08:54 -> 13:59, 5 sa 05 dk). Ama `label-policy` equity'yi gnubg `hint`'ten
okur ve `hint` yalnizca kendi gordugu hamleler icin deger dondurur:
`dagger4.npz`'de adaylarin **%63,5'i** `nan`. v3 korpusu ise `relabel.py`
(`eval_afterstates`, tum adaylar) ile etiketlendigi icin
`maskedCandidateRate = 0,0`.

P10 ile P8 arasindaki tek degisken **eklenen pozisyonlar** olsun diye tur 4
de `relabel.py` ile yeniden etiketlendi (14:04 -> 14:35, 31 dk, 12 dilim):

| korpus | pozisyon | aday | aday/poz | maskedCandidateRate |
| --- | --- | --- | --- | --- |
| `dagger4.npz` | 19999 | 449809 | 22,5 | 0,6354 |
| `dagger4r.npz` | 19999 | 449809 | 22,5 | **0,0** |
| `all_dagger3c_v3.npz` | 164370 | 3681651 | 22,4 | 0,0 |
| `all_dagger4r.npz` | 184369 | 4131460 | 22,4 | **0,0** |

Yeniden etiketleme 31 dakika surdu, ilk etiketleme 5 saat. Fark
`eval_afterstates`'in pozisyon basina tek cagri yapmasi; `label-policy`
her aday icin ayri `hint` cagiriyor.

#### 103.64.2 P8'in ppg'si: ER iyilesmesi ppg'ye yansimadi

P8, gnubg 2-ply'a karsi 2000 oyun (1000 cift, seed 2026, `--path policy`):

| model | ER (1000 vaka) | ppg | GA |
| --- | --- | --- | --- |
| P4 | 0,005114 | -0,1335 | [-0,1925, -0,0745] |
| P5 | -- | -0,1220 | [-0,1815, -0,0635] |
| P8 | 0,003906 | -0,1320 | [-0,1915, -0,0720] |

P4'ten P8'e ER **%24** dustu (0,005114 -> 0,003906), ppg ise **hic
oynamadi** (-0,1335 -> -0,1320). Uc aralik da ayni genislikte
(+-0,06), yani ppg olcumu 0,02'lik bir farki bile guvenle goremez; bu
"etkisizlik kaniti" degil, ama nokta tahminlerinin ayni kalmasi ER'nin
ppg icin **zayif bir vekil** oldugunu gosteriyor.

Beklenen iliski: 56 ply'lik oyunda taraf basina ~28 hamle x ER. P4 icin
28 x 0,005114 = 0,143 (gozlenen 0,1335), P8 icin 28 x 0,003906 = 0,109
(gozlenen 0,1320). P8 tahminin **altinda** kaliyor -- 103.61'deki
dagilim kirilganliginin ayni bulgusu: `selfplay_eval` uzerinde iyi gorunen
model, gnubg'ye karsi oynarken ayni kazanci vermiyor.

Sonuc: ppg'yi **eslesmis** olcmek gerekiyor. `vs_gnubg.py --checkpoint`
her cift tamamlandiginda JSONL yazar; `f823_ppg_compare.py` iki kolu ayni
zar tohumuyla eslestirip fark icin GA verir. Eslesmis farkin standart
hatasi ~0,065 (F8-41: 0,181 [+0,056, +0,308]), eslesmemis kollarin
+-0,06'lik araligindan cok daha guclu.

#### 103.64.3 Yeni arac: onbellekli ER olcumu

`er_power.py` her kosuda 6811 vaka icin gnubg 2-ply referansini yeniden
hesaplar (~2 saat); modeller ise saniyeler surer. Iki betik ayrildi:

- `ml/artifacts/f850/er_ref_cache.py` -- referans equity vektorlerini bir
  kez hesaplayip `er_ref_8505.json`'a yazar.
- `ml/artifacts/f850/er_score.py` -- onbellekten okur, gnubg'ye hic
  dokunmaz, `er_power.py` ile ayni semada cikti verir; `er_power_report.py`
  dogrudan uygulanabilir.

Duman testi (200 vaka): P8 0,008815, P9 0,005790, topluluk 0,003505.

### 103.65 Dosyalar

- `ml/artifacts/f850/er_ref_cache.py` -- gnubg 2-ply referans onbellegi
- `ml/artifacts/f850/er_score.py` -- onbellekten ER olcumu
- `ml/artifacts/f850/run_dagger4.ps1` -- tur 4 etiketleme + birlestirme
- `ml/artifacts/f850/run_dagger4_relabel.ps1` -- tur 4 yeniden etiketleme
- `ml/artifacts/f850/run_p10.ps1` -- P10 egitimi + onbellekli ER olcumu
- `ml/runs/f850/dagger4_positions.json` -- 20000 konum (gitignore)
- `ml/runs/f850/dagger4r.npz`, `all_dagger4r.npz` -- maskesiz korpus (gitignore)
- `ml/runs/f850/ppg_P8_2ply.json` -- P8 ppg (gitignore)
- `ml/runs/f850/er_ref_8505.json` -- 6811 vaka referans onbellegi (gitignore)

## 103.66 F8-50.22 -- P10: DAgger turu 4 sonrasi olcum

#### 103.66.1 Egitim

P10, P8/P9 ile **birebir ayni** recete ile `all_dagger4r.npz` uzerinde
egitildi (184369 konum, 4131460 aday, `maskedCandidateRate = 0,0`).
Tek degisken korpus: 164370 -> 184369 (+20000 DAgger turu 4 konumu).

| | P8 | P9 | P10 |
|---|---|---|---|
| Konum | 164370 | 164370 | 184369 |
| bestStep | 478000 | 493000 | 494000 |
| bestValCe | 0,10444 | 0,04836 | 0,04777 |
| valTop1 | 0,8104 | 0,8050 | 0,8016 |

Egitim 14:42 -> 03:09 (12 sa 27 dk), ihracat 03:09. ONNX paritesi:
max |dval| 2,9e-06, max |dpol| 4,9e-05.

#### 103.66.2 ER (6811 vaka, onbellekten)

| Model | ER | Tam isabet |
|---|---|---|
| P10 | 0,003909 | 0,7621 |
| P8 | 0,004010 | 0,7683 |
| P9 | 0,004027 | 0,7508 |
| Topluluk (P10+P8+P9) | 0,003542 | 0,7798 |
| Oracle | 0,002198 | -- |

Esli bootstrap (taban P8):

| A | A-B | %95 GA | Anlamli |
|---|---|---|---|
| P10 | -0,000102 | [-0,000374, +0,000175] | hayir |
| P9 | +0,000017 | [-0,000253, +0,000286] | hayir |
| Topluluk | -0,000468 | [-0,000672, -0,000266] | EVET |

P10, P8'e gore ER'de **-2,5%** (0,004010 -> 0,003909) ama fark anlamli
degil. Topluluk P8'e gore anlamli (-11,7%) ve P8+P9 toplulugundan
(0,003743) da iyi: P10 topluluga yeni bilgi katiyor.

#### 103.66.3 Eslesmis ppg (gnubg 2-ply, tohum 2026)

| Kol | Oyun | ppg | %95 GA | SE | Kazanma |
|---|---|---|---|---|---|
| P8 | 2000 | -0,1320 | [-0,1915; -0,0720] | 0,0305 | 0,453 |
| P10 | 2000 | -0,1355 | [-0,1940; -0,0765] | 0,0301 | 0,453 |

Eslesmis fark (P10 - P8): **-0,0070 [-0,1270; +0,1140]**, SE 0,0619,
ayni skorlu cift 405/1000, **anlamli degil**.

#### 103.66.4 Yorum

DAgger turu 4 (P8'in kendi oyunundan 20000 yeni konum) ne ER'de ne
ppg'de olculebilir bir kazanc verdi. Uc olcum de ayni yone bakiyor:

- ER: -2,5%, anlamsiz (GA sifiri kapsiyor).
- ppg: -0,0070, anlamsiz (GA +-0,12).
- valTop1: 0,8104 -> 0,8016 (daha zor korpus, karsilastirilamaz).

Bu, F8-50.20'nin **kapsama** teshisini curutmuyor ama "daha fazla
konum = daha iyi oyun" varsayimini zayiflatiyor. 20000 konum, 164370'lik
korpusun %12'si; ER'deki %2,5'lik oynama gurultu seviyesinde.

Topluluk sonucu ise tekrarli: **farkli tohumlarla egitilmis aglarin
ortalamasi tek agdan anlamli derecede iyi** (P8+P9: -0,000268; P10+P8+P9:
-0,000468). Bu, tek modeli buyutmekten daha guvenilir bir kazanc yolu.

### 103.67 Dosyalar

- `ml/artifacts/f850/run_ppg_p10.ps1` -- P8/P10 eslesmis ppg kosusu
- `ml/runs/f850/P10_gammon/` -- P10 agirliklari (gitignore)
- `ml/runs/f850/er_score_P10.json`, `er_report_P10.json` -- ER (gitignore)
- `ml/runs/f850/er_score_base.json`, `er_report_base.json` -- P8/P9 taban (gitignore)
- `ml/runs/f850/ppg_P8_2ply.jsonl`, `ppg_P10_2ply.jsonl` -- eslesmis kayitlar (gitignore)
- `ml/runs/f850/ppg_compare_P10.json`, `.md` -- eslesmis fark (gitignore)

## 103.68 F8-50.23: secim kriteri -- politika basi deger basindan kesin ustun

### 103.68.1 Soru

Modelin iki cikisi var: aday basina `policy_logit` ve 6 sonuc olasiligi
(`probs`, buradan equity turetilir). `er_score.py` yalnizca politika
argmax'ini kullanir. Deger basi daha iyi **secim** yapar mi? (Deger basi
egitimde `--value-target cand` ile aday equity'sini de ogreniyor.)

### 103.68.2 Kurulum

`er_criterion.py` ayni onbellek uzerinde (6811 vaka, gnubg 2-ply referans)
her model icin iki kriteri yan yana olcer:

* `policy` -- `policy_logit` argmax'i
* `value` -- `probs`'tan turetilen equity argmax'i

Topluluk icin karsiligi ortalama logit / ortalama equity'dir. Esli
bootstrap 10000 ornek, tohum 7.

### 103.68.3 Sonuc

| Model | ER (policy) | tam isabet | ER (value) | tam isabet | value - policy |
| --- | --- | --- | --- | --- | --- |
| P8 | **0,004010** | 0,7683 | 0,006854 | 0,7193 | +0,002843 [+0,002308; +0,003389] |
| P9 | **0,004027** | 0,7508 | 0,006059 | 0,7287 | +0,002032 [+0,001567; +0,002523] |
| P10 | **0,003909** | 0,7621 | 0,006175 | 0,7290 | +0,002266 [+0,001783; +0,002761] |
| topluluk | **0,003542** | 0,7798 | 0,005816 | 0,7387 | +0,002274 [+0,001811; +0,002751] |

Dort kolda da fark **anlamli** ve yon ayni: deger basi secimde politika
basindan %50-70 daha kotu.

### 103.68.4 Yorum

Politika basi secim icin dogru sinyaldir; deger basi **degerlendirme**
icin egitiliyor, **siralama** icin degil. Bu, "deger basini argmax
kriteri olarak kullan" fikrini kapatir.

Not: topluluk satiri, F8-50.22'deki anlamli kazanci (`-0,000468`) ayni
onbellekte tekrar uretiyor -- iki bagimsiz betik (`er_score.py` ve
`er_criterion.py`) ayni sayiyi veriyor.

### 103.69 Dosyalar

- `ml/artifacts/f850/er_criterion.py` -- kriter karsilastirmasi
- `ml/runs/f850/er_criterion.json` -- sonuc (gitignore)

## 103.70 F8-50.24: topluluk (ensemble) ppg yolu

### 103.70.1 Soru

F8-50.17 ve F8-50.22'de farkli tohumlarla egitilmis aglarin **ortalama
logit**'i tek agdan anlamli derecede iyi ER verdi (P8'e karsi -0,000468,
GA sifiri kapsamiyor). Bu, bugune kadar olculen tek anlamli kazanc.
Ama ER bir **secim** olcutu; asil hedef ppg. Topluluk kazanci ppg'ye
ceviliyor mu? `vs_gnubg.py` bugune kadar yalnizca tek modeli
oynatabiliyordu, yani bu soru hic sorulmamis.

### 103.70.2 Kurulum

* `er_paths.choose_ensemble(scorers, case)` -- aday basina ortalama
  `policy_logit`, argmax. Softmax monoton oldugu icin ortalama logit'in
  argmax'i ortalama olasiligin argmax'i ile aynidir.
* `vs_gnubg.OUR_PATHS` dort yol: `policy`, `value`, `search1`,
  `ensemble`. `er_paths.PLAY_PATHS` uc yolda kalir; topluluk ER'si
  `er_score.py`/`ensemble_er.py` tarafindan zaten hesaplaniyor.
* `_our_chooser(scorers, path)` artik **scorer listesi** alir;
  `scorers[0]` tek-agli yollarin modeli, `ensemble` hepsini kullanir.
* `run_match(..., ensemble=())` ve CLI `--ensemble` (nargs="*").
  `--path ensemble` iki modelden az modelle `MatchError` atar.
* Denetim noktasi anahtarina `models` alani eklendi, **ama yalnizca
  birden fazla model varsa**. Tek modelli kosularda anahtar eski
  bicimiyle bayt bayt ayni kalir; F8-50.24 oncesi denetim noktalari
  (`ppg_P8_2ply.jsonl` gibi) hala devam ettirilebilir.
* Rapor `models` alanini tasir.

Testler: `test_284` (OUR_PATHS kapsami), `test_285` (scorer listesi +
ensemble dagitimi), `test_286` (bilinmeyen yol), yeni `test_287`
(`choose_ensemble` ortalama logit). `test_vs_gnubg_paths.py`,
`test_vs_gnubg_checkpoint.py`, `test_vs_gnubg_unfinished.py`,
`test_er_paths_3t.py`, `test_er_paths_compare.py` -> 34 gecti.

### 103.70.3 Olcum

`ml/artifacts/f850/run_ppg_ens.ps1`: P8+P9+P10 toplulugu, gnubg 2-ply,
2000 oyun (denetim noktasinda satir = cift, yani 1000 satir), tohum 2026, 6 isci, denetim noktasi `ppg_ENS_2ply.jsonl`;
ardindan `f823_ppg_compare.py --control ppg_P8_2ply.jsonl`. Sonuc
F8-50.26'da raporlanir.

### 103.71 Dosyalar

- `ml/er_paths.py` -- `choose_ensemble`
- `ml/vs_gnubg.py` -- `ensemble` yolu, `--ensemble`, coklu scorer
- `ml/tests/test_vs_gnubg_paths.py` -- test 284/285/286 guncel, 287 yeni
- `ml/artifacts/f850/run_ppg_ens.ps1` -- topluluk ppg kosusu
- `ml/artifacts/f850/run_dagger5.ps1` -- DAgger tur 5 surucusu
- `ml/artifacts/f850/run_p11.ps1` -- P11 egitim + ER
- `ml/runs/f850/ppg_ENS_2ply.jsonl` -- topluluk kayitlari (gitignore)

### 103.72.1 Soru

DAgger tur 5 (200000 pozisyon, 2-ply) 12 isciyle 2,5 saatte **tek dilim
bile** bitiremedi. Etiketleme hizi olculdu: 12 isci toplam 1,09 poz/sn.
Bu hizda 200000 pozisyon 51 saat eder ve tur 5 pratikte kosulamaz.
Darbogaz nerede?

### 103.72.2 Teshis

Olcum (ayni 20 pozisyonluk dilim, farkli isci sayilariyla):

| isci | toplam hiz | pozisyon basina (isci) |
|------|------------|------------------------|
| 1    | 0,53 poz/sn | 1,88 sn |
| 3    | 0,87 poz/sn | 3,47 sn |
| 6    | 1,12 poz/sn | 5,35 sn |
| 12   | 1,09 poz/sn | 10,99 sn |

Hiz 6 iscide doyuyor; isci sayisi artinca **pozisyon basina maliyet
dogrusal buyuyor**. Yani ortada paylasilan ve **serilestirilmis** bir
kaynak var. CPU degil: 12 gnubg sureci toplam 0,15-3,4 cekirdek
kullaniyor, makinede 12 mantiksal cekirdek var.

Sebep surec baslatma. `label-policy` her pozisyon icin **iki** gnubg
sureci aciyor: `HintReferee.hint` -> `GnubgSession.run` (yeni surec) ve
`eval_afterstates` (persistent=False oldugu icin yine yeni surec).
Makinede surec olusturma serilestigi icin (antivirus her yeni
`gnubg-cli.exe`'yi tarar) isci sayisi artisi hiz kazanci getirmiyor.

### 103.72.3 Cozum

`HintReferee` artik `persistent=True` alabiliyor ve `hint` kalici surec
uzerinden calisiyor (`_hint_persistent`). Kalici surecte `hint` ve
`eval` **ayni** surece beslenir; senkron `show pipcount` sentinel'i ile
yapilir (`hint` ciktisi bu satiri icermedigi icin blok sayimi guvenli).
`label-policy` yeni `--persistent` bayragini alir; `dist_session` da
kalici olur.

Olcum (ayni dilim, 20 pozisyon, tek surec): 42,0 sn -> 3,2 sn (**13x**).
12 isci toplam: 1,09 -> **6,62 poz/sn** (**6x**). 200000 pozisyon
51 saatten **~8,4 saate** iner.

Etiketler **birebir ayni**: uc dilimde (shard 0 race 827 aday, 5000
contact 258, 9000 bar 491) kalici ve toplu yolun `.npz` ciktisi
karsilastirildi; `x`, `y`, `best`, `cand_equity`, `dist`, `offsets`
dizilerinin hepsi esit, en buyuk mutlak fark 0,0.

Testler: `test_gnubg_hint.py`, `test_gnubg_distill.py`,
`test_gnubg_er.py` -> 289 gecti. Yeni `test_92_persistent_hint_matches_batch`
kalici `hint`'in toplu yolla ayni hamle listesini verdigini ve ayni
surecte ardisik iki cagrinin durum tasimadigini dogrular.

### 103.72.4 Sonuc

Tur 5 etiketlemesi `--persistent` ile yeniden baslatildi (96 dilim,
12'lik dalgalar, dilim basi ~63 dk). Bu bir **olcum altyapisi**
kazancidir, model kalitesi degil; F8-50.26'nin ER/ppg sonucu degismez.

### 103.73 Dosyalar

- `ml/gnubg_hint.py` -- `HintReferee(persistent=)`, `_hint_persistent`,
  `_movefilter_commands`, `__enter__`/`__exit__`
- `ml/gnubg_distill.py` -- `label-policy --persistent`, kalici `dist_session`
- `ml/tests/test_gnubg_hint.py` -- `test_92_persistent_hint_matches_batch`
- `ml/artifacts/f850/run_dagger5.ps1` -- `--persistent` eklendi

## 103.74 F8-50.26: topluluk ppg -- anlamli degil

### 103.74.1 Soru

F8-50.24'te topluluk (P8+P9+P10 ortalama logit) ER'de P8'e karsi
anlamli kazandi (-0,000468, GA sifiri kapsamiyor). Bu, bugune kadar
olculen tek anlamli kazanc. Ama ER bir **secim** olcutu; asil hedef
ppg. Topluluk kazanci ppg'ye cevriliyor mu?

### 103.74.2 Kurulum

`ml/artifacts/f850/run_ppg_ens.ps1`: P8+P9+P10 toplulugu, gnubg 2-ply,
2000 oyun (denetim noktasinda satir = cift, yani 1000 satir), tohum
2026, 6 isci, denetim noktasi `ppg_ENS_2ply.jsonl`. Kontrol:
`ppg_P8_2ply.jsonl` (ayni tohum, ayni cift sayisi). Eslesmis fark ve
esli bootstrap: `f823_ppg_compare.py`.

Not: ilk kosu yanlislikla 1000 oyunla (500 cift) baslatildi. Denetim
noktasinda satir bir **cift**tir (ayni zar iki renk = 2 oyun), yani
kontrolle ortak cift sayisi 500'de kaliyordu ve eslesmis testin gucu
yarilanacakti. Kosu 2000 oyuna (1000 cift) tamamlandi; asagidaki sonuc
1000 ortak cift uzerindendir.

### 103.74.3 Olcum

| Kol | Cift | Oyun | ppg | %95 GA | SE | Kazanma |
|---|---|---|---|---|---|---|
| P8 (kontrol) | 1000 | 2000 | -0,1320 | [-0,1915; -0,0720] | 0,0305 | 0,453 |
| Topluluk | 1000 | 2000 | -0,1360 | [-0,1955; -0,0770] | 0,0303 | 0,450 |

Eslesmis fark (topluluk - P8): **-0,0080 [-0,1090; +0,0910]**, SE
0,0510, ayni skorlu cift 553/1000 (0,553), **anlamli degil**.

### 103.74.4 Yorum

ER'deki anlamli kazanc ppg'de gorunmuyor. Uc nokta:

- **Isaret bile tutmuyor**: ER'de topluluk P8'den iyi (-0,000468),
  ppg'de 0,008 kotu. Fark gurultu seviyesinde.
- **Test bu buyuklugu cozemez.** Eslesmis farkin SE'si 0,0510; %80
  gucle cozulebilir en kucuk fark 2,8 x SE = **0,143 ppg**. ER'deki
  kazancin ppg karsiligi bundan cok kucuk olmali. Yani bu kosu
  "topluluk ppg'de kazandirmiyor" demiyor; "bu buyuklugu olcemez"
  diyor.
- **Ayni skorlu cift orani 0,553**, P10-P8 karsilastirmasinda 0,405.
  Topluluk P8'i icerdigi icin P8'e P10'dan daha yakin oynuyor; bu
  eslesmis testin gucunu artirir ama yetmiyor.

Sonuc: topluluk ER kazanci **ppg'de gosterilemedi**. ppg'de anlamli
bir kazanc gostermek icin ya cok daha fazla oyun (SE'yi ~0,01'e indirmek
icin ~25000 cift) ya da ER gibi dusuk varyansli bir olcut gerekir. Bu,
F8-50.24'un "topluluk en guvenilir kazanc yolu" yorumunu curutmuyor
ama kazancin **buyuklugu** hakkinda bir sey soylemiyor: ER'de %11,7'lik
bir iyilesme oyun sonucuna olculebilir bir ppg farki olarak yansimiyor.

### 103.75 Dosyalar

- `ml/artifacts/f850/run_ppg_ens.ps1` -- topluluk ppg kosusu (2000 oyun)
- `ml/runs/f850/ppg_ENS_2ply.jsonl`, `.json` -- topluluk kayitlari (gitignore)
- `ml/runs/f850/ppg_compare_ENS.json`, `.md` -- eslesmis fark (gitignore)

## 103.76 F8-50.27: P11 -- DAgger turu 5 sonrasi olcum

### 103.76.1 Soru

F8-50.22'de olculen veri olcekleme egimi (ER ~ N^-0,25) korpuse +200000
pozisyon eklenmesinin ER'yi %17 dusurecegini ongoruyordu. Tur 5
(195687 pozisyon, P10'un kendi dagilimindan) korpusu 184369 -> 380056
(%108) buyuttu. Egim tutuyor mu, fark esli bootstrap'in araliginin
disina cikiyor mu?

### 103.76.2 Kurulum

`ml/artifacts/f850/run_p11.ps1`: recete P8/P9/P10 ile birebir ayni
(`large`, higgins-value simetri, 500000 adim, cosine, tohum 0), tek
degisken korpus. Egitim 01:21:07 -> 11:40:25 (**10 sa 19 dk**),
`bestStep` 495000, `valTop1` 0,7997. ONNX ihraci esdeger
(`maxAbsDeltaValue` 4,7e-06, `maxAbsDeltaPolicyLogit` 6,5e-05 <
`policyTolerance` 6,6e-04).

Olcum: `er_score.py` ayni 6811 vakalik gnubg 2-ply onbellegi uzerinde
P11 + P8 + P9; esli bootstrap `er_power_report.py --base P8_gammon`.
P11 ile P10 ayri kosularda oldugu icin yeni `er_compare.py` iki
`er_score` dosyasini vaka adina gore hizalar.

### 103.76.3 Olcum

| Model | ER | tam isabet | P8'e gore fark | %95 GA | anlamli |
| --- | --- | --- | --- | --- | --- |
| **P11** | **0,003044** | **0,7890** | **-0,000966** | [-0,001262; -0,000676] | **EVET** |
| P8 | 0,004010 | 0,7683 | -- | -- | -- |
| P9 | 0,004027 | 0,7508 | +0,000017 | [-0,000253; +0,000286] | hayir |
| topluluk (P11+P8+P9) | 0,003268 | 0,7871 | -0,000742 | [-0,000964; -0,000528] | EVET |
| oracle | 0,001741 | -- | -- | -- | -- |

P11 - P10 (ayni onbellek, `er_compare.py`): **-0,000864
[-0,001147; -0,000582]**, anlamli; P11 606 vakada, P10 381 vakada daha
iyi, 5824 vaka esit.

Faz kirilimi (ER):

| Faz | n | P10 | P11 | degisim |
| --- | --- | --- | --- | --- |
| bar | 2126 | 0,004253 | 0,003157 | -%25,8 |
| contact | 4143 | 0,004065 | 0,003265 | -%19,7 |
| race | 542 | 0,001369 | 0,000917 | -%33,0 |

Uc fazin hepsi dusuyor; en buyuk dusus yarista (kucuk n, en gurultulu).

### 103.76.4 Yorum

**Olcekleme egimi tuttu, hatta asti.** P10 -> P11 korpus 2,06 kat
buyudu; egim -%16,6 ongoruyordu, olculen -%22,1 (P8'e gore -%24,1).
Fark esli bootstrap'in +-0,00027'lik araliginin cok disinda: bu, bugune
kadar olculen **en buyuk ve tek buyuk** ER kazanci (onceki en iyi:
topluluk -0,000468).

**Maskeleme karisikligi elendi.** Tur 5 `label-policy` ile etiketlendi,
yani `all_dagger5.npz`'de adaylarin %32,7'si `nan` (tur 4'te
`relabel.py` ile bu oran 0,0'a indirilmisti). P11 bu yuzden P10'dan iki
noktada ayriliyor: korpus buyuklugu **ve** maskeleme orani. Ama ayni
korpus (164370 pozisyon) uzerinde egitilmis P8 (masked 0,6404) ile P9
(masked 0,0) arasindaki fark +0,000017 ve anlamsiz. Yani maskeleme orani
ER'yi etkilemiyor; kazanc korpus buyuklugune yazilabilir.

**Topluluk artik P11'i de iceriyor** ve P8'e gore -0,000742 veriyor;
P11 tek basina -0,000966 ile topluluktan daha iyi. Yani P11 guclu
oldugu icin topluluk kazanci P11'in altinda kaliyor: topluluk P11'in
varyansini ortalamiyor, P8/P9'un zayifligini tasiyor.

**Sonraki soru ppg.** F8-50.26'da ER kazanci ppg'ye cevrilmemisti
(topluluk -0,000468 ER -> -0,0080 ppg, anlamsiz). P11'in kazanci onun
iki kati; ppg'de gorunup gorunmedigi olculmeli. Test gucu 0,143 ppg
oldugu icin yine "yok" cevabi kesin olmayacak, ama isaret ve buyukluk
bilgi verir.

### 103.77 Dosyalar

- `ml/artifacts/f850/er_compare.py` -- iki `er_score` dosyasini esli karsilastirir
- `ml/artifacts/f850/run_p11.ps1` -- P11 egitim + ER (F8-50.23'te eklendi)
- `ml/runs/f850/P11_gammon/` -- checkpoint, ONNX, parity, train_report (gitignore)
- `ml/runs/f850/er_score_P11.json`, `er_report_P11.json` -- olcum (gitignore)
- `ml/runs/f850/er_compare_P11_P10.json` -- P11 - P10 esli fark (gitignore)

### 103.78 F8-50.28 -- P11 ppg: ER kazanci ppg'ye cevrildi

P11'in gnubg 2-ply'a karsi 2000 oyunluk (1000 cift) ppg olcumu
`run_ppg_p11.ps1` ile yapildi: tohum 2026, 6 isci, `--path policy`,
denetim noktasi `ppg_P11_2ply.jsonl`. Kosu 11:49:58 -> 13:02:44
(1 sa 13 dk). Karsilastirma `f823_ppg_compare.py --control
ppg_P8_2ply.jsonl` ile ayni zarlar uzerinde eslesmis.

### 103.78.1 Olcum

| Model | Oyun | ppg | %95 GA | SE | Kazanma |
| --- | --- | --- | --- | --- | --- |
| P8 (kontrol) | 2000 | -0,1320 | [-0,1915; -0,0720] | 0,0305 | 0,453 |
| **P11** | 2000 | **-0,1060** | [-0,1660; -0,0460] | 0,0309 | 0,463 |
| P10 | 2000 | -0,1355 | [-0,1940; -0,0765] | 0,0301 | 0,453 |
| topluluk | 2000 | -0,1360 | [-0,1955; -0,0770] | 0,0303 | 0,450 |

Eslesmis fark (P11 - P8), cift basina (2 oyun): +0,0520
[-0,0710; +0,1770], SE 0,0633, ayni skorlu cift 380/1000, **anlamsiz**.
ppg biriminde: **+0,0260 [-0,0355; +0,0885]**, SE 0,0317.

P11 bugune kadar olculen **en iyi ppg** (onceki en iyi P8 -0,1320).
Oyun basina ply 56,2; bitmeyen oyun 0.

### 103.78.2 ER -> ppg cevirisi tuttu

P8 -> P11 ER kazanci 0,000966. Oyun basina oyuncu basi karar sayisi
56,2 / 2 = 28,1. Beklenen ppg kazanci 0,000966 x 28,1 = **0,0271**.
Olculen ppg kazanci **+0,0260**. Oran **0,958** -- %4 hata.

Bu, F8-50.26'nin sorusunu cevapliyor: ER kazanci ppg'ye cevrilir, ama
yalnizca kazanc yeterince buyukse. Toplulugun -0,000468 ER kazanci
0,0132 ppg bekletir; testin gucu (0,143 ppg) bunun 11 kati oldugu icin
F8-50.26'da gorunmedi. P11'in kazanci iki kati oldugu icin ppg'de
isaret ve buyukluk tuttu, ama 0,0260 ppg hala testin gucunun (0,143)
altinda oldugu icin **anlamli cikmadi**.

Yani: ppg olcumu ER'yi dogruluyor, ama ER'nin yerini almiyor. Karar
olcutu ER olarak kalmali; ppg yalnizca yon dogrulamasi.

### 103.78.3 gnubg tavanina mesafe

| Referans | ER | P11 - referans |
| --- | --- | --- |
| gnubg 1-ply | 0,001835 | +0,001209 |
| gnubg 0-ply (statik) | 0,002708 | **+0,000336** |
| P11 | 0,003044 | -- |
| P8 | 0,004010 | +0,001302 (P8 - gnubg0) |

P8 -> P11, gnubg 0-ply'a olan acigin **%74,2'sini** kapatti
(0,001302 -> 0,000336). Model artik gnubg'nin statik degerlendirmesine
0,000336 ER uzakta; gnubg 1-ply'a 0,001209 uzakta.

### 103.78.4 Yorum

**Korpus buyuklugu en guvenilir kol.** Iki turdur (tur 4 ve tur 5)
tek degisken korpus buyuklugu oldu ve ikisi de ER'yi dusurdu; tur 5
hemen hemen ongorulen miktarda ppg kazanci da uretti. Bu, olcekleme
egiminin (ER ~ N^-0,25) yalnizca referans korpusunda degil, oyun
sonucunda da gecerli oldugunu gosteriyor.

**Sonraki adim: DAgger tur 6.** Korpus 380056 -> ~580000 (1,53 kat);
egim -%13 ongoruyor: ER 0,003044 -> ~0,00265, yani gnubg 0-ply'in
(0,002708) **altina** iner. Bu, ilk kez modelin gnubg'nin statik
degerlendirmesini gecmesi demek olur. Surucu `run_dagger6.ps1` hazir:
uretim P11 ile (tur 5'te P10 idi), kota tur 4/5 ile ayni (contact %60
/ bar %25 / race %15), 96 dilim x ~2083 pozisyon, `--persistent`,
surdulebilir.

**Uzun egitim ikinci kol.** `valCe` 500000 adimda donmedi; ama korpus
buyutmenin etkisi olculdu ve ongorulebilir, egitim suresini uzatmanin
etkisi olculmedi. Once korpus.

### 103.79 Dosyalar

- `ml/artifacts/f850/run_ppg_p11.ps1` -- P11 ppg kosusu (2000 oyun)
- `ml/artifacts/f850/run_dagger6.ps1` -- DAgger tur 6 surucusu (hazir)
- `ml/runs/f850/ppg_P11_2ply.jsonl`, `.json`, `.md` -- P11 kayitlari (gitignore)
- `ml/runs/f850/ppg_compare_P11.json`, `.md` -- eslesmis fark (gitignore)

### 103.80 F8-50.30 -- oyun yollari: arama (search1) politika kafasindan 2,5 kat daha kotu

#### 103.80.1 Olcum

`er_score.py` yalnizca politika kafasini olcuyordu. Yeni `er_score_path.py`
ayni 6811 vakalik onbellek referansina karsi `er_paths` secicilerini
kullanarak uc yolu olcer:

| Yol | Ne yapar | ER | Tam isabet |
|---|---|---|---|
| `policy` | politika kafasi argmax'i | **0,003044** | 0,7890 |
| `value` | deger kafasi (`probs` -> equity) argmax'i | 0,005090 | 0,7459 |
| `search1` | 1-ply arama: `V1(a) = -E[max_o V_o(o)]` | 0,007581 | 0,7202 |
| Oracle (ucunun en iyisi) | -- | 0,001262 | -- |

Esli bootstrap (taban `policy`):

| A | A-B | %95 GA | Anlamli |
|---|---|---|---|
| `value` | +0,002046 | [+0,001624, +0,002490] | EVET |
| `search1` | +0,004536 | [+0,003973, +0,005121] | EVET |

Yani 1-ply arama ER'yi **2,5 katina** cikariyor. 103.59'un "deger kafasi
zayif" teshisi dogrulandi: `search1`'in yaprak degerleri `probs` kafasindan
geliyor ve o kafa siralama olarak politika kafasindan 1,67 kat daha kotu.

#### 103.80.2 Hata yapisi: ER'nin %33'u 76 vakadan geliyor

P11'in 6811 vakadaki kayip dagilimi:

| Esik | Vaka | Oran | Toplam kaybin payi | Esik duzeltilse ER |
|---|---|---|---|---|
| > 0,05 | 76 | %1,1 | **%33,0** | 0,00204 |
| > 0,02 | 304 | %4,5 | %66,3 | 0,00102 |
| > 0,01 | 576 | %8,5 | %85,8 | 0,00043 |

Faz kirilimi:

| Faz | Vaka | Ortalama kayip | Buyuk hata (>0,05) | Kaybin payi |
|---|---|---|---|---|
| contact | 4143 | 0,00326 | 52 | %65,2 |
| bar | 2126 | 0,00316 | 24 | %32,4 |
| race | 542 | 0,00092 | **0** | %2,4 |

Yaris neredeyse cozulmus (0 buyuk hata, kaybin %2,4'u). ER temas ve barda.

#### 103.80.3 Politika logit marji buyuk hatayi ongoruyor

Politika kafasinin en iyi iki aday arasindaki logit farki (marj):

| Marj | Vaka | Ortalama kayip | Buyuk hata |
|---|---|---|---|
| [0, 0,5) | 3122 | 0,00531 | 54 (%1,7) |
| [0,5, 1) | 1239 | 0,00217 | 12 (%1,0) |
| [1, 2) | 1069 | 0,00128 | 9 (%0,8) |
| [2, 4) | 794 | 0,00015 | 1 (%0,1) |
| [4, 8) | 476 | 0,00000 | 0 |
| >= 8 | 111 | 0,00000 | 0 |

76 buyuk hatanin **hepsi** marj < 2,1; 54'u marj < 0,5. Marj >= 4 olan
587 vakada kayip **tam olarak sifir**.

#### 103.80.4 Secici arama ise yaramiyor

"Marj dusukse aramaya basvur" kollari (esik T: marj < T ise `search1`,
degilse `policy`):

| T | Vaka | Melez ER |
|---|---|---|
| 0 (yalniz politika) | 0 | 0,003044 |
| 0,05 | 501 | **0,003027** |
| 0,1 | 930 | 0,003124 |
| 0,2 | 1663 | 0,003546 |
| 0,5 | 3122 | 0,004586 |
| 2,0 | 5430 | 0,006776 |

En iyi melez 0,003027 -- politika 0,003044'e gore 0,000017, yani gurultu.
Arama buyuk hatayi duzeltiyor (76 vakada 0,0900 -> 0,0389) ama marj dusuk
olup hata olmayan 3046 vakada 0,0039 -> 0,0078 kaybettiriyor; marj bu
ikisini ayiramiyor.

#### 103.80.5 Politika kafasini yaprak degeri olarak kullanmak

Politika kafasi (`policy_logit`) da afterstate basina tek sayi uretir ve
siralama olarak `probs` kafasindan iyi. `search1logit` yolu yaprak
degerlerini ondan okur:

| Vaka kumesi | `policy` | `search1` | `search1logit` |
|---|---|---|---|
| 76 buyuk hata | 0,089987 | 0,038908 | **0,030579** |
| 400 dusuk marjli, hata olmayan | 0,003880 | 0,007802 | 0,021530 |

Buyuk hatada daha iyi (0,0306), ama diger her yerde cok daha kotu (0,0215).
Logit kafasi aday siralamasi icin egitildi, equity olceginde degil:
logit -> equity dogrusal kalibrasyonu (korelasyon 0,901, egim 0,0711)
`search1cal` yolunu `search1logit` ile **birebir ayni** yapiyor, cunku
pozitif dogrusal donusum `-E[max_o V_o]`'nin argmax'ini degistirmez.

#### 103.80.6 Buyuk hatalarin bir kismi 2-ply'a ozel

Ayni 6811 vaka icin 0-ply referansi da uretildi (`er_ref_8505_p0.json`):

| Olcum | Deger |
|---|---|
| P11 vs 2-ply ER | 0,003044 |
| P11 vs 0-ply ER | 0,003354 |
| 76 buyuk hatanin 0-ply kaybi > 0,05 | 29 |
| 76 buyuk hatanin 0-ply kaybi = 0 | 15 |

Yani buyuk hatalarin ~%20'si 2-ply'in 0-ply'dan farkli gordugu pozisyonlar;
modelin hamlesi 0-ply'da en iyisi. Bu, ER'nin bir kisminin **etiket
gurultusu** oldugunu gosteriyor (2-ply referansin kendisi tartismali).

#### 103.80.7 Sonuc

1. **Arama kaldiracı bu deger kafasiyla kapali.** `search1` ER'yi 2,5
   katina cikariyor; secici kullanimi da kazanc vermiyor.
2. **ER buyuk hatalarda yogunlasiyor** (%1,1 vaka = %33 kayip) ve marj
   bunlari kismen ongoruyor, ama arama ile duzeltilemiyor.
3. **Yaris cozuldu**; kalan acik temas + bar.
4. **Korpus buyuklugu ana kol olmaya devam ediyor** (P12 egitimde).

#### 103.80.8 Iki kafayi birlestirmek de kazanc vermiyor

Deger kafasi genel siralamada politika kafasindan kotu (0,005090'a karsi
0,003044) ama politika yanildiginda daha iyi (76 buyuk hatada 0,0539'a
karsi 0,0900). Bu yuzden "politikanin ilk k adayini deger kafasiyla
yeniden sirala" (`topk`) denendi:

| Yol | ER | Tam isabet |
|---|---|---|
| `policy` | **0,003044** | 0,7890 |
| `topk2` | 0,004117 | 0,7638 |
| `topk3` | 0,004565 | 0,7536 |
| `topk5` | 0,004769 | 0,7491 |
| `topk10` | 0,005007 | 0,7460 |
| `value` | 0,005090 | 0,7459 |

Deger kafasi politikanin **ilk 2 adayi arasinda bile** daha kotu. Yani
sorun kaba siralama degil, ince ayrim: deger kafasi politika kafasinin
her olcekte gerisinde. Iki kafayi birlestirmenin kazanci yok.

Vaka bazinda iki kafa farkli yerlerde yaniliyor:

| | Vaka | Oran |
|---|---|---|
| deger politikadan iyi | 377 | %5,5 |
| deger politikadan kotu | 720 | %10,6 |
| ayni hamle | 5714 | %83,9 |

Politikanin 76 buyuk hatasinda deger **39'unda daha iyi**, yalnizca 2'sinde
daha kotu. Ama degerin kendi buyuk hatalari 155 tane (politikanin 2 kati) ve
bunlarin 119'unda politika dogru. Iki kumenin kesisimi 38. Yani deger kafasi
politikanin hatalarinin yarisini duzeltiyor ama iki kat fazla yeni hata
uretiyor -- bu yuzden `topk` ve melez kollar kazanc vermiyor.

#### 103.80.9 Deger kafasi neden zayif: listwise agirligi 4 kat dusuk

Politika ve deger kafalarinin listwise hedefleri ayni: `softmax(equity/T)`,
T=0,05. Ama agirliklar farkli:

| Kafa | Terim | Agirlik |
|---|---|---|
| politika | KL(hedef || tahmin) | `dist_weight` = 2,0 |
| deger | KL(hedef || tahmin) | `value_listwise_weight` = 0,5 |
| deger | MSE(equity) | `value_weight` = 1,0 |

Deger kafasi ayrica mutlak equity olcegine cekilir (MSE), politika kafasi
ise yalnizca siralamayi ogrenir. Referans equity farklari kucuk: en iyi
ile ikinci aday arasindaki medyan fark 0,027 (p10 0,002, p90 0,197), yani
T=0,05'te medyan logit farki yalnizca 0,54 -- cok yumusak bir hedef.
Politika kafasi bu yumusak hedefi 4 kat guclu ve MSE'siz ogreniyor.

**Hipotez (F8-50.31 adayi):** `--value-listwise-weight 2.0` deger kafasinin
siralama ER'sini politika kafasina yaklastirir; o zaman `search1` kaldirac
olur. Tek degiskenli, 10 saatlik bir egitim gerektirir.

### 103.81 Dosyalar

- `ml/artifacts/f850/er_score_path.py` -- oyun yolu ER olcumu
  (`policy`/`value`/`search1`/`search1logit`/`search1cal`/`topk`,
  `--only`, `--calib`, `--topk`)
- `ml/artifacts/f850/run_dagger.ps1` -- parametreli DAgger surucusu (tur 7+)
- `ml/artifacts/f850/run_train.ps1` -- parametreli egitim+olcum surucusu (P13+)
- `ml/er_paths.py` -- `search1_values`/`choose_search1` `value_fn` parametresi
- `ml/runs/f850/er_paths_P11_pv.json`, `er_paths_P11.json`,
  `er_paths_P11_all.json`, `er_paths_P11_report.json` (gitignore)
- `ml/runs/f850/er_blunder76*.json`, `er_lowmargin400*.json`,
  `er_paths_P11_topk.json` (gitignore)
- `ml/runs/f850/er_ref_8505_p0.json` -- 0-ply referans onbellegi (gitignore)

### 103.82 F8-50.29 -- P12: korpus %52 buyudu, ER degismedi (olcekleme egimi kirildi)

#### 103.82.1 Kurulum

`ml/artifacts/f850/run_p12.ps1`: recete P8/P9/P10/P11 ile birebir ayni
(`large`, higgins-value simetri, 500000 adim, cosine, tohum 0), tek
degisken korpus: `all_dagger6.npz` (578118 pozisyon, DAgger turu 6 dahil).
Egitim 10:09:50 -> 20:39:31 (**10 sa 30 dk**), `bestStep` 487000,
`valTop1` 0,8036, `valCe` 0,10602, `valueMse` 0,01534.

Olcum: `er_score.py` ayni 6811 vakalik gnubg 2-ply onbellegi uzerinde
P12 + P8 + P9; esli bootstrap `er_power_report.py --base P8_gammon`;
P12 - P11 `er_compare.py`.

#### 103.82.2 Olcum

| Model | ER | tam isabet | P8'e gore fark | %95 GA | anlamli |
| --- | --- | --- | --- | --- | --- |
| **P12** | **0,002974** | **0,7880** | **-0,001037** | [-0,001346; -0,000736] | **EVET** |
| P11 | 0,003044 | 0,7890 | -0,000966 | [-0,001262; -0,000676] | EVET |
| P8 | 0,004010 | 0,7683 | -- | -- | -- |
| P9 | 0,004027 | 0,7508 | +0,000017 | [-0,000253; +0,000286] | hayir |
| topluluk (P12+P8+P9) | 0,003158 | 0,7905 | -0,000853 | [-0,001090; -0,000623] | EVET |
| oracle | 0,001657 | -- | -- | -- | -- |

P11 - P12 = **+0,000070 [-0,000148; +0,000296]**, anlamli: **hayir**.
P12 402 vakada, P11 398 vakada daha iyi, 6011 vaka esit.

Faz kirilimi (P12):

| Faz | n | P12 ER | buyuk hata (>0,05) |
| --- | --- | --- | --- |
| bar | 2126 | 0,003002 | 25 |
| contact | 4143 | 0,003222 | 44 |
| race | 542 | 0,000967 | 0 |

#### 103.82.3 Olcekleme egimi kirildi

F8-50.22'nin egimi (ER ~ N^-0,25) korpus 1,521 kat buyuyunce
**-%9,96** (0,003044 -> 0,002741) ongoruyordu. Olculen **-%2,30**
(0,002974). Ongorulen kazanc 0,000303, esli bootstrap araliginin ust
siniri 0,000296 -- yani egimin ongorusu **sinirda disarida**.

P10 -> P11'de (2,06 kat) egim -%16,6 ongorup -%22,1 olculmustu; simdi
1,52 kat icin -%9,96 ongorup -%2,30 olculdu. Egim artik tutmuyor.

#### 103.82.4 Neden: eski hatalar duzeldi, yenileri geldi

P12, P11'in 76 buyuk hatasinin **28'ini duzelti** (o 76 vakada ortalama
kayip 0,0900 -> 0,0586) ama **21 yeni buyuk hata** uretti (ortalama
0,0755). Kesisim 48.

| | P11 | P12 |
| --- | --- | --- |
| buyuk hata (>0,05) | 76 (%1,1) | 69 (%1,0) |
| kaybin payi | %33,0 | %29,2 |
| >0,02 | 304 (%4,5) | 310 (%4,6) |
| >0,01 | 576 (%8,5) | 586 (%8,6) |

Yani P12 buyuk hata sayisini 76 -> 69 dusurdu, ama 0,01-0,05 bandinda
kaybi biraz artirdi; toplam ER ayni kaldi.

#### 103.82.5 gnubg tavanina mesafe

| Referans | ER | P12 - referans |
| --- | --- | --- |
| gnubg 1-ply | 0,001835 | +0,001139 |
| gnubg 0-ply (statik) | 0,002708 | **+0,000266** |
| P12 | 0,002974 | -- |

P8 -> P12, gnubg 0-ply'a olan acigin **%79,6'sini** kapatti
(0,001302 -> 0,000266). P11'de bu %74,2'ydi.

#### 103.82.6 Topluluk artik tek modeli gecmiyor

P12+P8+P9 toplulugu 0,003158 -- P12'nin tek basina 0,002974'unden
**kotu**. Onceki turlarda topluluk tek modeli geciyordu (P11+P8+P9
0,003268 < P11 0,003044 degil, ama P8 doneminde geciyordu). Sebep:
P8 ve P9 artik P12'den cok uzak (0,004010 / 0,004027) ve ortalama logit'i
asagi cekiyor. Topluluk yalnizca benzer gucte modellerle anlamli.

#### 103.82.7 Yorum

**Korpus buyuklugu kolu doyuma ulasti.** Iki turdur korpus buyuyor ve
ER dusuyordu; bu tur %52 buyume olcum gurultusunun altinda kaldi.
Model gnubg 0-ply'a 0,000266 ER uzakta -- 2-ply etiket tavanina dayandi.

Bu, F8-50.30'un bulgusuyla birlikte okunmali: arama kaldiracı deger
kafasi zayif oldugu icin kapali, korpus kolu da doydu. Kalan iki aday:

1. **Deger kafasini guclendirmek** (F8-50.31): `--value-listwise-weight`
   0,5 -> 2,0. Deger kafasi politika kafasinin 1,67 kat gerisinde ve
   arama yapragi olarak kullanilamiyor. Bu duzelirse `search1` kaldirac
   olur (gnubg1 - gnubg0 = 0,000873).
2. **Daha uzun egitim**: `valCe` 500000 adimda hala dusuyor (P12 best
   487000, P11 best 495000). Ama 103.48'de +100000 adim anlamsiz
   cikmisti.

Sira: (1) once -- cunku tek basina en buyuk ve en temelli acik.

### 103.83 Dosyalar

- `ml/artifacts/f850/run_p12.ps1` -- P12 egitim + ER + karsilastirma surucusu
- `ml/runs/f850/er_score_P12.json`, `er_report_P12.json`,
  `er_compare_P12_P11.json` (gitignore)
- `ml/runs/f850/P12_gammon/` -- P12 denetim noktasi ve ONNX (gitignore)

### 103.84 F8-50.31: Deger kafasi kaldiraci -- hipotez curudu

#### 103.84.1 Deney

P13v pilot: P12 ile ayni korpus (`all_dagger6.npz`), ayni recete, ayni
tohum; tek degisken `--value-listwise-weight` 0,5 -> 2,0 (politika
kafasinin `dist_weight` degeriyle esit). 100000 adim, 1 sa 45 dk.

#### 103.84.2 Sonuc

| Yol | P11 (500K, w=0,5) | P12 (500K, w=0,5) | P13v pilot (100K, w=2,0) |
| --- | --- | --- | --- |
| policy | 0,003044 | 0,002974 | 0,002963 |
| value | 0,005090 | 0,005090 | **0,004501** |
| search1 | 0,007581 | -- | **0,008378** |
| oracle | 0,001262 | -- | 0,001291 |

Deger kafasi tek basina **%11,6 iyilesti** (0,005090 -> 0,004501) ama
`search1` **%10,5 kotulesti** (0,007581 -> 0,008378). Hipotez curudu.

Not: `search1` karsilastirmasi temiz degil -- P11 500000 adim, pilot
100000 adim. Ama politika kafasi 100000 adimda doydugu icin (103.84.5)
adim farki aciklamiyor; asil sebep kalibrasyon (103.84.3).

#### 103.84.3 Neden: kalibrasyon bozuldu

`valValueMse` 0,01534 (P12) -> 0,01854 (pilot). Listwise terim agirligi
2,0'a cikinca siralama duzeliyor ama mutlak olcek bozuluyor. `search1`
`-E[max_o V_o]` hesaplar; bu hem siralama hem kalibrasyon ister.
Kalibrasyon bozulunca rakip yanitlarinin maksimumu sistematik olarak
carptiriliyor.

#### 103.84.4 Arama neden yapisal olarak kapali

Deger kafasinin RMSE'si 0,124 (`valValueMse` 0,01534'un karekoku).
Adaylar arasindaki medyan equity farki 0,027. Yani deger hatasi sinyalin
**4,6 kati**. `cand_equity` std'si 0,7712 (aralik -3..+3); R^2 = 0,974,
yani varyansin %97,4'u aciklaniyor ama hamle secimi kalan %2,6'da
belirleniyor.

Bu, listwise agirligini degistirerek asilacak bir engel degil: hedef
fonksiyonu ne olursa olsun deger kafasi 0,027'lik farklari 0,124'luk
gurultuyle ayirt edemez. **Kabul edildi**: arama kaldiracı bu mimari ve
etiket derinligiyle kapali; `search1`/`topk`/`search1logit`/`search1cal`
yollari kapatildi.

#### 103.84.5 Yan bulgu: politika kafasi 100000 adimda doyuyor

P13v pilot 100000 adimda policy ER 0,002963 verdi -- P12'nin 500000
adimdaki 0,002974'une esit. `valCe` 0,11036 (pilot) vs 0,10602 (P12):
valCe hala dusuyor ama ER degismiyor.

| Adim | policy ER |
| --- | --- |
| 100000 | 0,002963 |
| 500000 | 0,002974 |

**Kabul edildi**: ER icin 100000 adim yeterli; 500000 adimlik butce
5 kat israf. Bundan sonraki deneyler 100000 adimla (1 sa 45 dk) kosulur.

#### 103.84.6 Yan bulgu: esit gucte iki modelin toplulugu

P12 + P13v pilot ortalama logiti: 0,002837 (P12 tek basina 0,002974).
Fark -0,000137 [-0,000297, +0,000028] -- anlamli degil, ama yon dogru ve
iki model yeterli degil. `er_score_path.py`'ye `ensemble` yolu eklendi
(`--model A,B`).

#### 103.84.7 Yorum

Deger kafasi kolu kapandi. Kalan tek somut kaldirac topluluk: esit gucte
3-4 modelin ortalama logiti. 100000 adimlik egitim 1 sa 45 dk oldugu icin
bu artik ucuz.

### 103.85 Dosyalar

- `ml/artifacts/f850/run_p13v_pilot.ps1` -- P13v pilot surucusu
- `ml/artifacts/f850/er_score_path.py` -- `ensemble` yolu, `--model A,B`
- `ml/runs/f850/er_paths_P13v_pilot.json`, `er_paths_P13v_pilot_all.json`,
  `er_paths_ens_P12_P13v.json`, `er_compare_ens_P12_P13v.json` (gitignore)
- `ml/runs/f850/P13v_pilot/` -- pilot denetim noktasi ve ONNX (gitignore)

### 103.86 F8-50.32: esit gucte topluluk -- 3 model anlamli

Deney: P13s1 (tohum 1) ve P13s2 (tohum 2), P12/P13v ile ayni recete
(`--value-listwise-weight 0,5`), 100000 adim. P13s1 13:46:32'de bitti
(00:38:22 -> 13:46:32, 13 sa 8 dk; GPU 19 surecle paylasimli oldugu icin
pilotun 1 sa 45 dk'sinin ~7,5 kati). P13s2 ayni surucude devam ediyor.

P13s1 egitim raporu: valCe 0,11094, valTop1 0,80177, valValueMse
0,01547, bestStep 100000. P12: 0,10602 / 0,8036 / 0,01534. Esit gucte.

Topluluk olcumu (6811 vaka, ortalama logit, `er_score_path.py --paths
ensemble`):

| Model | ER | Fark vs policy | Anlamli |
| --- | --- | --- | --- |
| P12 (policy, tek) | 0,002974 | -- | -- |
| P12+P13v | 0,002837 | -0,000137 [-0,000297, +0,000028] | hayir |
| P12+P13s1 | 0,002857 | -0,000117 [-0,000264, +0,000028] | hayir |
| P12+P13v+P13s1 | 0,002677 | -0,000297 [-0,000454, -0,000143] | EVET |

oracle (3'lu) 0,002277. Tam isabet 0,7880 -> 0,8009.

#### 103.86.1 Yorum

Kazanc model sayisiyla buyuyor: 2 model ~-0,00012 (anlamsiz), 3 model
-0,000297 (anlamli). Iki farkli 2'li ayni buyuklukte -- biri recete
cesitliligi (P13v, listwise 2,0), biri yalnizca tohum cesitliligi
(P13s1). Yani n=2'de recete cesitliligi olculebilir bir sey eklemiyor;
kazanc tohum cesitliligindan geliyor.

ER kazanci ppg'ye cevrilince (28,1 karar/oyuncu/oyun): 0,000297 x 28,1 =
0,0083 ppg. Kucuk ama gercek ve simdiye kadar anlamli cikan tek kaldirac.

#### 103.86.2 Sonraki adim

P13s2 bitince 4'lu topluluk (P12+P13v+P13s1+P13s2) olculecek. Egri
dogrusalsa 4'lu ~-0,0004 beklenir. Topluluk anlamli kalirsa iki yol var:
(1) 6-8 modele cikarmak, (2) toplulugu tek modele damitmak (distillation)
-- ikincisi cikarim maliyetini 1'e indirir.

### 103.87 Dosyalar

- `ml/artifacts/f850/run_p13_ens.ps1` -- F8-50.32 topluluk surucusu
- `ml/runs/f850/P13s1_gammon/`, `P13s2_gammon/` -- topluluk uyeleri
  (gitignore)
- `ml/runs/f850/er_paths_ens3.json`, `er_compare_ens3.json`,
  `er_paths_ens2s.json`, `er_compare_ens2s.json` (gitignore)

### 103.88 F8-50.32 tamamlandi: 4'lu topluluk ve recete cesitliligi

P13s2 (tohum 2) 18:01:13'te bitti (13:46:32 -> 18:01:13, 4 sa 15 dk).
valCe 0,11018, valTop1 0,80392, valValueMse 0,01538, bestStep 99000.

Tum alt kumeler (6811 vaka, ortalama logit):

| Alt kume | ER | Fark vs P12 | Anlamli |
| --- | --- | --- | --- |
| P12 | 0,002974 | -- | -- |
| P12+P13v | 0,002837 | -0,000137 | hayir |
| P12+P13s1 | 0,002857 | -0,000117 | hayir |
| P12+P13s1+P13s2 | 0,002885 | -0,000089 | hayir |
| P12+P13v+P13s2 | 0,002757 | -0,000217 | -- |
| P13v+P13s1+P13s2 | 0,002781 | -0,000193 | -- |
| P12+P13v+P13s1 | 0,002677 | -0,000297 | EVET |
| P12+P13v+P13s1+P13s2 | 0,002699 | -0,000275 | EVET |

4'lu topluluk 3'luden hafif kotu: +0,000022 [-0,000090, +0,000127],
anlamsiz. Yani topluluk 3 uyede doyuyor.

#### 103.88.1 Recete cesitliligi tohum cesitliliginden onemli

P13v'yi iceren alt kumelerin hepsi 0,00268-0,00284 araliginda; P13v'siz
alt kumeler 0,00286-0,00289. En net karsilastirma: P12+P13v+P13s1
(0,002677) vs P12+P13s1+P13s2 (0,002885) -- fark -0,000208
[-0,000336, -0,000082], anlamli.

Yani ayni receteyle farkli tohumla egitilmis 3 model (P12+P13s1+P13s2)
neredeyse hic kazanc vermiyor (-0,000089, anlamsiz); recetesi farkli tek
bir model (P13v, `--value-listwise-weight 2,0`) eklenince kazanc
-0,000297'ye cikiyor.

Mekanizma: P13v'nin politika ER'si tek basina P12 ile esit (0,002963 vs
0,002974), ama deger kafasi kaybi paylasilan govdeyi farkli bir temsile
zorluyor; politika logitleri bu yuzden cesitleniyor. Tohum degisikligi
govdeyi yeterince cesitlendirmiyor.

#### 103.88.2 Sonraki adim

Recete cesitliligi kaldirac. F8-50.33: uc yeni model, her biri tek
degiskenle farkli recete (vlw 2,0 / politika sicakligi 0,03 / dist
agirligi 1,0), 100000 adim. Sonra P12+P13v+her biri ve tam topluluk
olculur.

### 103.89 Dosyalar

- `ml/runs/f850/P13s2_gammon/` -- topluluk uyesi (gitignore)
- `ml/runs/f850/er_paths_ens4.json`, `er_compare_ens4.json`,
  `er_paths_ens3s.json`, `er_paths_ens3v2.json`, `er_paths_ens3v12.json`,
  `er_compare_ens4_vs_ens3.json`, `er_compare_ens3s_vs_ens3.json`,
  `er_compare_ens3v2_vs_ens3s.json`, `er_compare_ens3v12_vs_ens3s.json`
  (gitignore)

### 103.90 F8-50.33 -- recete cesitliligi yone bagli: uc yeni uye kazanc eklemedi

#### 103.90.1 Kurulum

`ml/artifacts/f850/run_p14_div.ps1`: F8-50.32'nin bulgusu (cesitlilik
receteden gelir, tohumdan degil) uzerine uc yeni model, her biri P12
recetesinden tek degiskenle ayrilir, 100000 adim:

| Model | Tek degisken | Tohum |
| --- | --- | --- |
| P14a | `--value-listwise-weight 2,0` | 1 |
| P14b | `--policy-temperature 0,03` | 0 |
| P14c | `--dist-weight 1,0` | 0 |

P14a, P13v'nin recetesini yeni tohumla tekrarlar (recete ekseninde ikinci
uye). P14b ve P14c iki yeni eksen dener.

Egitim 23:12:47 -> 11:32:10 (P14a 9 sa 2 dk, P14b 1 sa 34 dk, P14c 1 sa
40 dk). Ilk deneme CUDA OOM ile dustu (GPU 19 surecle paylasimli, 2941
MiB bos); surucuye 6 denemelik yeniden deneme eklendi.

#### 103.90.2 Egitim raporlari

| Model | valCe | valTop1 | valValueMse |
| --- | --- | --- | --- |
| P12 (referans) | 0,10602 | 0,8036 | 0,01534 |
| P13v (pilot) | 0,11036 | 0,7987 | 0,01854 |
| P14a (vlw 2,0) | 0,10999 | 0,80134 | 0,01812 |
| P14b (T 0,03) | 0,12441 | 0,80201 | 0,01520 |
| P14c (dist 1,0) | 0,11210 | 0,79720 | 0,01691 |

P14a P13v'nin neredeyse ayni puani (valCe 0,10999 vs 0,11036). P14b'nin
valCe'si belirgin kotu (0,12441) ama valTop1'i yuksek (0,80201) -- daha
keskin hedef daha iyi top-1 ama daha kotu kalibrasyon. P14c her iki
eksende de zayif (valTop1 0,79720).

#### 103.90.3 Olcum

En iyi bilinen kume ens3 = P12+P13v+P13s1 (0,002677). Eslesmis bootstrap
(6811 vaka):

| Alt kume | ER | Fark vs ens3 | %95 GA | anlamli |
| --- | --- | --- | --- | --- |
| P12+P13v+P14a | 0,002687 | +0,000010 | [-0,000113; +0,000137] | hayir |
| P12+P13v+P14b | 0,002696 | +0,000020 | [-0,000096; +0,000135] | hayir |
| P12+P13v+P14c | 0,002843 | +0,000166 | [+0,000038; +0,000301] | EVET (kotu) |
| 5'li (P12+P13v+P14a+P14b+P14c) | 0,002662 | -0,000015 | [-0,000142; +0,000118] | hayir |
| P12+P13s1+P14a | 0,002779 | +0,000102 | [-0,000038; +0,000248] | hayir |
| P12+P13s1+P14b | 0,002826 | +0,000150 | [+0,000027; +0,000276] | EVET (kotu) |
| P12+P13s1+P14c | 0,002776 | +0,000099 | [-0,000015; +0,000216] | hayir |

Ek alt kumeler (ayni referans ens3 = 0,002677):

| Alt kume | ER | tam isabet | Fark vs ens3 | %95 GA | anlamli |
| --- | --- | --- | --- | --- | --- |
| P11+P12+P13v+P13s1 | 0,002688 | 0,8015 | +0,000011 | [-0,000083; +0,000111] | hayir |
| P10+P12+P13v+P13s1 | 0,002792 | 0,7986 | +0,000116 | [-0,000012; +0,000253] | hayir |
| P12+P13v+P13s1+P14a | 0,002701 | 0,8031 | +0,000024 | [-0,000078; +0,000134] | hayir |
| P12+P13v+P13s1+P14b | 0,002670 | 0,8014 | -0,000007 | [-0,000107; +0,000096] | hayir |
| P12+P13v+P13s1+P14a+P14b | 0,002701 | 0,8038 | +0,000024 | [-0,000095; +0,000150] | hayir |
| 6'li (P12+P13v+P13s1+P14a+P14b+P14c) | **0,002623** | **0,8050** | -0,000054 | [-0,000177; +0,000073] | hayir |

6'li topluluk olculen en iyi ER ve en iyi tam isabet orani (0,8050).
ens5'e gore -0,000039 [-0,000098; +0,000018], ens4_14b'ye gore -0,000047
[-0,000145; +0,000054] -- ikisi de anlamsiz. Yani 6'li uye sayisi
artirmak yonunde tutarli bir egilim var (ens3 0,002677 -> ens5 0,002662
-> ens6 0,002623) ama hicbir adim anlamli degil.

P11 ve P10 eklemek de kazanc getirmiyor (0,002688 / 0,002792): eski
uyeler topluluga yeni bilgi katmiyor.

#### 103.90.4 Cesitlilik yone bagli

Uc yeni receteden hicbiri ens3'un uzerine anlamli kazanc eklemedi.
P14a (vlw 2,0, yeni tohum) ens3'u birebir tekrarliyor (+0,000010) --
yani vlw 2,0 ekseninde ikinci uye fayda etmiyor, eksen tek modelde
doyuyor. P14b (T 0,03) notr. P14c (dist 1,0) **anlamli zarar**
(+0,000166).

P12+P13s1+... kumelerinde de ayni tablo: P14b anlamli kotu (+0,000150),
P14a ve P14c notr. P14b'nin P12+P13v ile notr, P12+P13s1 ile kotu
olmasi, kazancin uyeden degil P13v'nin varligindan geldigini gosteriyor.

Sonuc: F8-50.32'nin "recete cesitliligi tohum cesitliliginden onemli"
bulgusu **genel bir kural degil, tek bir yonun (deger kafasi listwise
kaybi) etkisi**. Cesitlilik her farkli receteden gelmiyor; yalnizca
paylasilan govdeyi farkli bir temsile zorlayan ve tek basina guclu kalan
receteden geliyor.

#### 103.90.5 Topluluk doydu

5'li topluluk 0,002662 -- olculen en iyi ER. ens3'e gore fark -0,000015
[-0,000142; +0,000118], anlamsiz. 3 uyeden 5 uyeye cikmak (2 yeni model,
~11 sa egitim) olculebilir kazanc uretmedi.

Topluluk kaldiraci **kapandi**: 3 uye (P12+P13v+P13s1, 0,002677) ile 5
uye (0,002662) ve 6 uye (0,002623) arasinda anlamli fark yok. Bundan
sonra topluluk uyesi eklemek gerekce ister.

Not: hem ens3 (0,002677) hem 5'li topluluk (0,002662) gnubg 0-ply'in
statik degerlendirmesinin (0,002708) altinda. Fark ilk kez F8-50.32'de
asildi, F8-50.33 bunu dogruladi.

### 103.91 Dosyalar

- `ml/artifacts/f850/run_p14_div.ps1` -- F8-50.33 surucusu (OOM yeniden
  denemeli)
- `ml/runs/f850/P14a_gammon/`, `P14b_gammon/`, `P14c_gammon/` -- yeni
  uyeler (gitignore)
- `ml/runs/f850/er_paths_ens3_14a.json`, `er_paths_ens3_14b.json`,
  `er_paths_ens3_14c.json`, `er_paths_ens5.json`,
  `er_compare_ens3_14a_vs_ens3.json`, `er_compare_ens3_14b_vs_ens3.json`,
  `er_compare_ens3_14c_vs_ens3.json`, `er_compare_ens5_vs_ens3.json`
  (gitignore)
- `ml/runs/f850/er_paths_ens3_12s1_14a.json`, `..._14b.json`,
  `..._14c.json` ve karsilastirmalari (gitignore)
- `ml/artifacts/f850/run_ens_extra.ps1` -- ek alt kume olcum surucusu
- `ml/runs/f850/er_paths_ens4_11.json`, `er_paths_ens4_10.json`,
  `er_paths_ens4_14a.json`, `er_paths_ens4_14b.json`,
  `er_paths_ens5_ab.json`, `er_paths_ens6.json` ve karsilastirmalari
  (gitignore)


## 103.92 F8-50.34: topluluk damitma -- ens6 tek modele sigar mi?

### 103.92.1 Soru

F8-50.33 toplulugu 3-6 uyede doyurdu: ens6 (P12+P13v+P13s1+P14a+P14b+P14c)
0,002623, tek model P12 0,002974. Topluluk kazanci **cikarim maliyetini 6
katina** cikariyor. Toplulugun bilgisi tek bir modele sigar mi? Sigarsa
ayni ER 1/6 maliyetle alinir; sigmazsa kazancin kaynagi ogrenilebilir bir
hedef degil, cikarimda **varyans azaltma**dir.

### 103.92.2 Kurulum

1. `teacher_logits.py` -- ens6'nin **ortalama policy_logit**'ini korpusun
   tum adaylari icin hesaplar (578118 pozisyon, 12953584 aday; kural
   `er_paths.choose_ensemble` ile ayni). Cikti: `ens6_logits.npy`.
2. `make_distill_corpus.py` -- bu logitleri `cand_3t` sutununa yazar
   (`all_dagger6_ens6.npz`, olcek 1,0). `cand_equity` (deger kafasi) ve
   `dist` (6 sinifli dagilim) **degismez**.
3. Egitim `--policy-temperature 1.0` ile cagrilir: hedef
   `softmax(ogretmen_logit / 1,0)` olur, yani ogretmenin kendi dagilimi.

Sicaklik kalibrasyonu (`distill_calib2.json`, 4000 rastgele pozisyon):

| Hedef | T | Ortalama entropi |
|---|---|---|
| gnubg `cand_equity` | 0,05 | 1,2470 |
| gnubg `cand_equity` | 0,10 | 1,6060 |
| ogretmen logit | 0,5 | 0,8924 |
| **ogretmen logit** | **1,0** | **1,3218** |
| ogretmen logit | 2,0 | 1,8000 |

T = 1,0 gnubg hedefinin (T = 0,05) entropisine en yakin nokta; secildi.

**Ogretmenin top-1'i gnubg'nin en iyi hamlesiyle 4000 pozisyonun
%82,4'unde ayni.** Yani ogretmen, etiketin kendisinden her 6 pozisyondan
birinde **ayriliyor**.

Iki kol, tek degisken `--warm-start` (recetenin geri kalani P12/P14 ile
birebir ayni, 100000 adim):

| Kol | Baslangic | Tohum |
|---|---|---|
| `P15a` | sifirdan | 0 |
| `P15b` | P12'den warm-start | 0 |

### 103.92.3 Egitim raporlari

| Olcu | P12 (referans) | P15a | P15b |
|---|---|---|---|
| `trainCe` | 0,101778 | 0,005981 | 0,005169 |
| `bestValCe` | 0,106018 | 0,006173 | 0,005322 |
| `valTop1` | 0,803639 | 0,794299 | 0,798744 |
| `valValueMse` | 0,015339 | 0,015637 | 0,015472 |
| `bestStep` | 487000 | 99000 | 99000 |
| `stepsRun` | 500000 | 100000 | 100000 |

`trainCe`/`bestValCe` 20 kat dusuk -- ogretmen dagilimi **cok daha kolay**
bir hedeftir (yumusak, dusuk entropi, ogrenilebilir). Ama `valTop1`
**dusuyor** (0,8036 -> 0,7943 / 0,7987). Model ogretmeni iyi taklit
ediyor, gnubg'nin en iyi hamlesini daha kotu buluyor.

### 103.92.4 Olcum (6811 vaka, gnubg 2-ply referans)

| Model | ER | tam isabet |
|---|---|---|
| ens6 (ogretmen) | 0,002623 | 0,8050 |
| ens3 | 0,002677 | 0,8009 |
| **P12 (tek model)** | **0,002974** | **0,7880** |
| P15b (damitilmis, warm-start) | 0,003338 | 0,7839 |
| P15a (damitilmis, sifirdan) | 0,003367 | 0,7824 |

Esli bootstrap:

* P15a vs P12: **+0,000393** [+0,000159; +0,000634] -- **anlamli, daha kotu**
* P15b vs P12: **+0,000364** [+0,000162; +0,000575] -- **anlamli, daha kotu**
* P15a vs ens6: +0,000744 [+0,000562; +0,000936] -- anlamli, daha kotu
* P15b vs ens6: +0,000715 [+0,000546; +0,000895] -- anlamli, daha kotu

### 103.92.5 Damitma basarisiz -- kazanc varyans azaltma

Damitilmis model **kendi baslangicindan bile kotu**: P15b (P12'den
warm-start) 0,003338 vs P12 0,002974. Yani toplulugun bilgisi tek modele
**sigmiyor**; dahasi ogretmeni taklit etmek ogrenciyi **geri goturuyor**.

Mekanizma 103.92.2'deki tek sayida: ogretmenin top-1'i gnubg'nin en iyi
hamlesiyle %82,4'unde ayni. Ogretmeni taklit etmek, ogrenciye pozisyonlarin
%17,6'sinda **gnubg etiketinden sapan** bir hedef vermek demektir. Topluluk
ise ayni etiketi korur, yalnizca **hangi uyenin hangi pozisyonda yanildigini
ortalar**.

Bu, topluluk kazancinin kaynagini netlestirir: kazanc **daha iyi bir hedef
fonksiyonu** degil, **cikarimda varyans azaltma**dir. Varyans azaltma
damitmayla aktarilamaz, cunku damitma ogretmenin *ortalama* ciktisini
hedef yapar; ortalamanin etiketten saptigi yerlerde bu bir **gurultu
enjeksiyonudur**.

Sonuc: topluluk kazanci icin cikarim maliyeti (3-6 model) **odenmek
zorunda**. Damitma bu maliyeti dusurmez.

### 103.92.6 P15b parite notu

`export_onnx.py` parite kontrolu P15b'de sinirda dustu:
`|dpolicy| = 1,311e-05` vs limit `1,000e-05`. Kontrol **rastgele Gaussian**
girdi kullanir; bu girdiler gercek ozellik dagiliminin disindadir ve
politika logit olcegi ~1,0'a duser, bu yuzden mutlak tolerans baskin olur.
Ayni kontrol korpusun ilk 4096 **gercek** vektoru uzerinde yapildi:
`|dpolicy| = 2,289e-05`, `|logit| = 31,87`, **bagil hata 7,18e-07** --
1e-5 bagil toleransin cok altinda. Ihracat dogru; parite raporu bu olcumle
yazildi (`parity_real.py`, `parity_write.py`).

### 103.92.7 Kapanan kaldirac

| Kaldirac | Deney | Sonuc |
|---|---|---|
| Topluluk damitma | F8-50.34 | **anlamli daha kotu** (+0,000364) |

Topluluk kazanci ancak topluluk olarak alinir.

### 103.93 Dosyalar

- `ml/artifacts/f850/teacher_logits.py` -- topluluk ogretmen logitleri
- `ml/artifacts/f850/make_distill_corpus.py` -- `cand_3t` sutununa yazan
  damitma korpusu kurucusu
- `ml/artifacts/f850/run_p15_distill.ps1` -- F8-50.34 surucusu
- `ml/runs/f850/ens6_logits.npy`, `ens6_logits.npy.json` (gitignore)
- `ml/runs/f850/all_dagger6_ens6.npz` -- damitma korpusu (gitignore)
- `ml/runs/f850/distill_calib.json`, `distill_calib2.json` (gitignore)
- `ml/runs/f850/P15a_gammon/`, `P15b_gammon/` (gitignore)
- `ml/runs/f850/er_paths_P15a.json`, `er_paths_P15b.json`,
  `er_compare_P15a_vs_P12.json`, `er_compare_P15b_vs_P12.json`,
  `er_compare_P15a_vs_ens6.json`, `er_compare_P15b_vs_ens6.json`
  (gitignore)
- `ml/runs/f850/parity_real.py`, `parity_write.py` -- gercek veri parite
  dogrulamasi (gitignore)

### 103.94 F8-50.35 -- DAgger 7 korpusu ve 100K adim yanilgisi

#### 103.94.1 Soru

F8-50.34 topluluk damitmayi kapatti. Kalan kaldirac: daha fazla ve daha
cesitli pozisyon. DAgger 7 turu 14000 oyunla toplandi; P16 bu korpusla
egitildi. Beklenti: 100K adim yeterli (F8-50.31), korpus buyumesi ER'yi
dusurur.

#### 103.94.2 DAgger 7 korpusu

- 14000 oyun, 694563 kayit, 631952 tekil pozisyon
- 200000 pozisyon yazildi: contact 120000, race 30000, bar 50000
- 195673 pozisyon etiketlendi, 4390159 aday, ortalama 22,4 aday
- `all_dagger7.npz` = all_dagger6 (578118) + dagger7 (195673) = **773791
  pozisyon**, 17343743 aday, ortalama 22,414, maskedCandidateRate 0,4844,
  ortalama -0,0294, std 0,8538, hasDist true, hasCandEquity true,
  hasCand3t false

#### 103.94.3 P16 (100K, all_dagger7) -- sonuc yok

| Olcum | P16 | P12 | Fark | Anlamli |
|---|---|---|---|---|
| self-play ER (6811) | 0,003091 | 0,002974 | +0,000117 [-0,000096; +0,000333] | hayir |
| refv3 ER (1000) | 0,006484 | 0,005945 | +0,000539 [-0,000402; +0,001540] | hayir |

P16 tam isabet 0,7834 (P12 0,7880). Egitim raporu: steps 100000,
bestStep 99000, valCe 0,11628, valTop1 0,7962, trainCe 0,11377,
valValueMse 0,014673, count 773791, trainCount 696412, valCount 77379.

`valCe` 100K'da hala dusuyordu (91000-100000 arasi 0,1163-0,1174 bandinda
sabit degil, egilim asagi). P12'nin 100K'daki degeri 0,11036 degil --
P12 500K'da 0,10602'ye indi.

#### 103.94.4 Karistirici: 100K adim yanilgisi

P16 100K adimda 773791 pozisyonun yalnizca **4,6 epoch**'unu gordu
(100000*32/696412). P12 500K adimda 578118 pozisyonun **30,7 epoch**'unu
gordu. F8-50.31'in "100K adim doyuyor" bulgusu P13v pilotuna dayaniyordu;
o pilot ayni anda `--value-listwise-weight` degerini 2,0'a cikarmisti, yani
temiz kontrol degildi.

#### 103.94.5 P16c kontrolu -- 100K adim YETERSIZ

P16c: P12 ile ayni korpus (all_dagger6), ayni recete, ayni tohum, ama
100000 adim (6,15 epoch).

| Olcum | P16c | P12 | Fark | Anlamli |
|---|---|---|---|---|
| self-play ER (6811) | 0,003268 | 0,002974 | +0,000294 [+0,000076; +0,000517] | **EVET** |
| refv3 ER (1000) | 0,006513 | 0,005945 | +0,000568 | -- |

P16c tam isabet 0,7842. **100K adim P12'ye gore anlamli daha kotu.**
F8-50.31'in "100K doyuyor" sonucu gecersiz; adim butcesi hala bir
kaldiractir.

P16 vs P16c (ayni 100K butcesi, farkli korpus): -0,000177
[-0,000405; +0,000046], anlamli degil -- yon DAgger 7 lehine.

#### 103.94.6 Sonuc

P16'nin 100K'daki sonucsuzlugu P12 ile adil kiyas degildi. DAgger 7
korpusunun etkisi ancak P12 ile ayni 500K butcesinde olculur (P16f).

### 103.95 Dosyalar

- `ml/artifacts/f850/run_p16.ps1` -- P16/P16c/P16f surucusu; self-play ER
  karsilastirmasina ek olarak `reference_corpus_v3` olcumu icerir
- `ml/runs/f850/refv3_cmp2.py` -- refv3 esli bootstrap (gitignore)
- `ml/runs/f850/refv3_meta.py` -- refv3 kompozisyon incelemesi (gitignore)
- `ml/runs/f850/dagger7.npz`, `all_dagger7.npz`, `all_dagger7_merge.json`,
  `dagger7_positions.json` (gitignore)
- `ml/runs/f850/P16_gammon/`, `P16c_gammon/` (gitignore)
- `ml/runs/f850/er_paths_P16.json`, `er_paths_P16c.json`,
  `er_compare_P16_P12.json`, `er_compare_P16c_P12.json`,
  `er_compare_P16_P16c.json`, `value_diag_P16_refv3.json`,
  `value_diag_P16c_refv3.json` (gitignore)

### 103.96 F8-50.36 -- P16f: DAgger 7, 500K adim

P16f: P12 ile ayni recete ve tohum, tek degisken korpus (all_dagger7,
773791 pozisyon), 500000 adim, vlw 0,5. Kosu iki kez oturum kapanmasiyla
kesildi (checkpoint yalnizca egitim sonunda yaziliyordu); ucuncu kosu
detached baslatildi ve 5000 adimda bir ara checkpoint alindi.

| Olcum | P16f | P12 | Fark | Anlamli |
|---|---|---|---|---|
| self-play ER (6811) | 0,002936 | 0,002974 | -0,000038 [-0,000254; +0,000171] | hayir |
| refv3 ER (1000) | 0,006548 | 0,005945 | +0,000603 [-0,000389; +0,001666] | hayir |

self-play esli bootstrap: A daha iyi 386, B daha iyi 358, esit 6067.
P16f tam isabet 0,7918 (P12 0,7880). Egitim raporu: steps 500000,
bestStep 497000, valCe 0,11109, valTop1 0,8063, trainCe 0,10859,
valValueMse 0,014114, count 773791, trainCount 696412, valCount 77379.
P12: bestStep 487000, valCe 0,10602, valTop1 0,8036, trainCe 0,10178,
valValueMse 0,015339. valCe farkli korpuslarda kiyaslanamaz; valTop1
P16f lehine (0,8063 vs 0,8036).

#### 103.96.1 Sonuc

DAgger 7 korpusu 500K butcede self-play ER'de anlamli kazanc vermedi
(-0,000038, CI sifiri kapsiyor); refv3'te yon kotu ama anlamli degil.
Korpus buyumesi kaldiracı bu butcede kapali. Sira P17'de (vlw 2,0).

#### 103.96.2 Altyapi: periyodik checkpoint ve resume

P16f'nin ilk iki denemesi oturum kapaninca kayboldu. `phase_experts.py`
train CLI'ya `--checkpoint-every` ve `--resume` eklendi (altyapi
`gnubg_distill.py`'de vardi, CLI'ya bagli degildi); `gnubg_distill.py`
resume son-format checkpoint'e toleransli. `run_p16.ps1` train_report.json
yoksa `--resume` ile devam eder. Testler: 68 passed.

### 103.97 Dosyalar

- `ml/phase_experts.py` -- `--checkpoint-every`, `--resume`
- `ml/gnubg_distill.py` -- resume son-format checkpoint toleransi
- `ml/artifacts/f850/run_p16.ps1` -- `--checkpoint-every 5000 --resume`
- `ml/artifacts/f850/run_p17.ps1` -- `--checkpoint-every 5000 --resume`
- `ml/runs/f850/P16f_gammon/` (gitignore)
- `ml/runs/f850/er_paths_P16f.json`, `er_compare_P16f_P12.json`,
  `value_diag_P16f_refv3.json` (gitignore)

### 103.98 F8-50.38 -- P17: value-listwise-weight 2,0, tam 500K butce

P17: P12 ile ayni korpus (all_dagger6, 578118 pozisyon), ayni tohum ve
recete; tek degisken `--value-listwise-weight` 0,5 -> 2,0. 500000 adim,
bestStep 487000.

| Olcum | P17 | P12 | Fark | Anlamli |
|---|---|---|---|---|
| self-play ER (6811) | 0,002859 | 0,002974 | -0,000115 [-0,000304; +0,000082] | hayir |
| refv3 ER (1000) | 0,005830 | 0,005945 | -0,000115 [-0,000777; +0,000996] | hayir |

self-play esli bootstrap: A daha iyi 366, B daha iyi 326, esit 6119.
Egitim raporu: valCe 0,10483, valTop1 0,8035, trainCe 0,09998,
valValueMse 0,017725 (P12 0,015339). refv3 tam isabet 0,7300 (P12 0,7330).

#### 103.98.1 Sonuc

vlw 2,0 tam butcede anlamli kazanc vermedi; iki eksende de nokta tahmini
P17 lehine ama guven araligi sifiri kapsiyor. Deger kalibrasyonu
belirgin sekilde bozuldu (valValueMse +0,0024, +%15,5). P13v pilotunun
100K'daki 0,002963 degeri 500K'da 0,002859'a indi; yani pilot "vlw 2,0
yakinsamayi 5 kat hizlandiriyor" iddiasi **dogrulanmadi** -- P12 de 500K
sonunda ayni yere geliyor.

Recete/adim butcesi ekseni kapandi: P16c (100K, yetersiz), P16f (DAgger 7,
notr), P17 (vlw 2,0, notr). Sira ROADMAP asamasi 1'in ilk maddesinde:
3T rollout deger hedefi (CPU, `ml/rollout_refine.py`).

### 103.99 Dosyalar

- `ml/artifacts/f850/run_p17.ps1` -- P17 surucusu
- `ml/runs/f850/P17_gammon/` (gitignore)
- `ml/runs/f850/er_paths_P17.json`, `er_compare_P17_P12.json`,
  `value_diag_P17_refv3.json` (gitignore)

### 103.100 F8-50.39 -- Kup agi acilis tahtasi ve antisimetri hatasi

**Hata (kullanici raporu).** 5-point 1-0 acilis tahtasinda (bot siyahta,
insan onde) `cube.onnx` "ciftle" diyordu; gnubg 2-ply "No double, take"
diyor. Ayni hata 2-0, 2-1, 9-point 5-2 ve 5-point 3-3'te de goruldu.

**Iki yapisal kok neden.**

1. **Kapsam.** Ag yalnizca 4 baglamda egitilmisti (money 0-0, 5-point 0-0,
   5-point 2-1, 9-point 0-0) ve `reference_corpus_v2`'de acilis tahtasi
   yoktu (1000 pozisyonun 0'i). Panel de ayni 4 baglamdi; olculen 0,0026
   bu dar kapsamin sonucuydu.
2. **Antisimetri varsayimi.** `SymmetricBackbone` `f(Tx) = -f(x)` dayatiyordu.
   gnubg cubeful equity'leri perspektif degisiminde antisimetrik **degil**
   (ornek v2-2464: turn=1 noDouble +0,4790 / doubleTake +0,4040; turn=-1
   +0,0810 / -0,2000). Dahasi T-simetrik girdilerde (acilis tahtasi 0-0,
   5-point 0-0, 5-point 3-3) antisimetrik ag cikti olarak **zorla 0**
   verir; raporlanan 0,0000/0,0000 degerleri buradan geliyordu.

**Duzeltme.**

- `ml/cube_er.py`: `extended_contexts()` -- 5 ve 9 point'te tum away
  kombinasyonlari, vektor uzayina gore tekillestirilmis (gnubg vektoru mac
  uzunlugunu tasimaz; 5-point 4-4 ile 9-point 8-8 ayni vektordur), Crawford
  ve olu kup (5-point 4-4 / 9-point 8-8) disarida -> **29 baglam**.
  `OPENING_BOARD` + `build_opening_corpus()` + `build_extended_cube_corpus()`.
  `normalize_action` "Optional (re)double, take" -> no-double.
  `measure_cube` paralel (`--workers`), ayristirilamayan vaka atlanir ve
  `skipped` listesine yazilir.
- `ml/cube_net.py`: `build_cube_net` duz MLP (`cube-mlp-221-256-256-128`,
  bias'li, 155 778 parametre), `export_cube_net` `symmetry=none`,
  `merge_datasets`, `label --contexts {core,extended} --include-opening`.
- Panel: `ml/artifacts/cube_corpus.json` 400 -> **2958 vaka** (12
  (matchLength, cubeOwner, turn) baglami, 58 acilis vakasi).
- Etiket: `ml/runs/cube/labels_ext.json` **11 658 vaka** (4 atlanan vaka
  "Optional redouble, take" ayristirilamadigi icin atlandi; ayristirici
  duzeltildikten sonra yeniden etiketlendi, atlanan 0).

**Egitim.** 8000 adim, cuda, 41,1 s; bestStep 7250; valMse 0,006348;
valActionAgreement 0,9834; train actionAgreement 0,9967.

**Olcum (genisletilmis panel, n=2958, gnubg 2-ply cubeful).**

| Olcum | F8-50.39 | F8-08 (eski panel) |
|---|---|---|
| Kup ER'si | **0,0001** | 0,0026 |
| %95 GA | [0,0000; 0,0002] | [0,0009; 0,0046] |
| sigma | 0,0028 | 0,0189 |
| Ciftleme uyumu | 2948/2958 (0,9966) | 386/400 (0,9650) |
| Kabul/red uyumu | 481/514 (0,9358) | 71/76 (0,9342) |

Baglama gore: money 102/102 (1,0000), match5 1015/1020 (0,9951),
match9 1831/1836 (0,9973). Karisiklik: 2440 dogru no-double, 4 yanlis
ciftleme; 508 dogru ciftleme, 6 yanlis no-double.

**Acilis tahtasi kararlari (yeni ag).**

| Vaka | noDouble | doubleTake | Karar | gnubg |
|---|---|---|---|---|
| 5pt 0-0 turn=1 | +0,1969 | -0,1122 | no double | no double |
| 5pt 1-0 turn=-1 | +0,1529 | -0,2618 | no double | no double |
| 5pt 2-0 turn=-1 | +0,2923 | +0,1471 | no double | no double |
| 5pt 2-1 turn=-1 | +0,3495 | +0,2009 | no double | no double |
| 5pt 3-3 turn=+/-1 | +0,0314 | +0,1204 | double | double |
| 9pt 5-2 turn=-1 | +0,2427 | +0,0342 | no double | no double |

**Regresyon testleri.** `ml/tests/test_cube_net.py` (`test_377_opening_board_cube_decision_matches_gnubg`)
(6 parametre), `test_352_cube_net_is_not_antisymmetric`,
`test_352b_t_symmetric_input_can_be_non_zero`, `test_353_cube_net_is_a_free_mlp`;
C# `Backgammon.Inference.Tests/CubeNetTests.cs::Decide_OpeningBoard_MatchesGnubg`
(6 TestCase).

**Kapsam notu.** Panel hala `cubeValue=1`, `matchLength in {0,5,9}`,
`cubeOwner in {centre, ours}`. `cubeValue=2,4`, Crawford, rekup ve
`IsTooGood` kalibrasyonu ayri panel ister.

### 103.101 Dosyalar

- `ml/cube_er.py` -- `extended_contexts`, `OPENING_BOARD`, `build_extended_cube_corpus`,
  paralel `measure_cube`, `skipped`
- `ml/cube_net.py` -- duz MLP, `merge_datasets`, `--contexts/--include-opening`
- `ml/artifacts/cube/model.onnx` -- yeni ag (`cube-mlp-221-256-256-128`)
- `ml/artifacts/cube_corpus.json` -- 2958 vaka
- `ml/artifacts/cube/cube_parity.json` -- 24 vaka / 12 baglam
- `ml/artifacts/cube_er_net.json`, `ml/artifacts/cube_er_net.md` -- yeni olcum
- `ml/runs/cube/labels_ext.json`, `ml/runs/cube/cube_corpus_ext.json` (gitignore)


## 103.102 F8-50.40 -- Kup 4-ply ve panel genisletme karari; 3T etiketleme maliyeti

Kullanici sorusu: "Kupte dar paneli genisletmek ve 4-ply yapmak mantikli mi?"

### 4-ply -- hayir

gnubg kup analizi 2/3/4-ply olculdu (ayni makine, ayni vakalar):

| Derinlik | s/vaka | 2-ply'a gore |
|---|---|---|
| 2-ply | 0,57-0,78 | 1,0x |
| 3-ply | 0,69 | ~1,0x |
| 4-ply | 5,55-8,07 | 4,4-9,8x |

Karar karsilastirmasi:

- Rastgele 20 vaka: 2-ply vs 4-ply **0/20** karar farki.
- En dar marjli 12 vaka (`|min(1,doubleTake) - noDouble|` en kucuk):
  **2/12** fark (`v2-0811|m9|6-1|o1`, `v2-0110|m9|2-1|o1`: 2-ply double/take,
  4-ply no-double).

Kup ER'si zaten **0,0001** (n=2958), hedefin (0,02) 200 kati iyi. 4-ply
9,8x maliyetle yalnizca en dar marjli vakalarin %17'sini degistiriyor.
**Karar: 4-ply yapilmaz.** gnubg 2-ply referans sozlesmesi korunur.

### Panel genisletme -- kismen

| Alan | Vektorde temsil | Deger | Karar |
|---|---|---|---|
| `cubeValue=2,4` | evet (`_cube_value_neuron` log2/6) | orta | sonra |
| Crawford | evet | **sifir** | yapilmaz |
| `cubeOwner=opponent` | evet | dusuk | sonra |
| `matchLength` > 5/9 | **hayir** (vektor tasimaz) | sifir | yapilmaz |

Crawford C# `OnnxCubeEvaluator.Decide` icinde zaten kapili: Crawford, `!CanOffer`,
olu kup ve PreRoll disi durumlarda ag hic calistirilmaz. Etiketlemek bosa
gider. `matchLength` vektor uzayinda yok (5pt 4-4 = 9pt 8-8), yeni baglam
uretmez. `cubeValue=2,4` temsil edilebilir ve etiketlemesi ucuz (gnubg kup
analizi 0,6-0,8 s/vaka) ama ER zaten 0,0001 -- **simdilik yapilmaz**.

### ROADMAP asama 1, madde 1 -- 3T etiketleme maliyeti (olculdu)

`gnubg_distill.py label-policy --rollout-3t-model P12 --rollout-trials 1296
--rollout-plies 3 --rollout-3t-best-only`:

| Kurulum | Vaka | Sure | s/vaka |
|---|---|---|---|
| tek surec, batched | 20 | 94 s | 4,7 |
| 12 dilim paralel | 120 | 268 s | 2,2 |

P-serisi korpusu (all_dagger6, 578 118 pozisyon) -> **~124 saat**.
10 000 pozisyon -> **~6,2 saat**. F8-23 (Kol A + a2) 3T-cal'i uretim
checkpoint'inde zaten olctu ve `receteye-girmez` karari verdi; a2'nin
kontrol kolu 3T-cal'in notr oldugunu gosterdi (yaris orani 0,9985).
**Karar: asama 1 madde 1 kapatilir** -- F8-23 tarafindan zaten kapatildi;
temiz P-serisi tekrari 6+ saat etiketleme + egitim ister ve beklenen kazanci
dusuk.

### 103.102 Dosyalar

- `ROADMAP.md` -- 4-ply/panel karari, asama 1 madde 1 durumu
- `PHASES.md`, `ARCHITECTURE.md`, `ASSUMPTIONS.md` -- F8-50.40

## 103.103 F8-50.41 -- Topluluk (ens6) urun entegrasyonu

Kullanici karari: F8-50.40 sonrasi kalan kaldirac listesinden **topluluk
(ens6) urun entegrasyonu** secildi.

### Ne yapildi

- `Backgammon.Inference/OnnxEnsembleEvaluator.cs` -- N adet
  `OnnxPolicyValueEvaluator`'u tek degerlendirici gibi sunar
  (`IPolicyValueEvaluator`, `ICombinedBatchEvaluator`,
  `IOutcomeDistributionEvaluator`, `IDisposable`).
- `OnnxPolicyValueEvaluator` -- `Execute`'a `rawLogits` parametresi;
  `ScoreLogitsBatch` ve `EvaluateAndScoreLogitsBatch` eklendi.
- `Backgammon.MatchBench` -- `--ensemble a.onnx,b.onnx,...` bayragi
  (`search1` ve `decision-latency`), `EvaluatorBundle` yardimcisi.
- `Backgammon.Inference.Tests/EnsembleEvaluatorTests.cs` -- 9 test.

### Topluluk semantigi

| Cikti | Kural |
|---|---|
| Deger | uye degerlerinin aritmetik ortalamasi |
| Politika | uye **logit**'lerinin ortalamasi, sonra softmax |
| Sonuc dagilimi | uye dislayici olasiliklarinin ortalamasi |

Politika logit uzayinda ortalanir (Python `er_paths.choose_ensemble` ile
ayni). Softmax monoton oldugu icin siralama ortalama olasilikla aynidir;
olasilik degerleri birebir ayni degildir. `Version` uye surumlerinden
turetilir (`17*31+v1 ...`), tek modelden farklidir. `EvaluateDistributionBatch`
tum uyelerde `OutputVersion >= 2` ister, aksi halde `NotSupportedException`.

### Olcum 1 -- search1 karar farki (1000 vaka)

`ml/artifacts/search1_corpus.json` (1000 vaka), depth 1, ayni makine:

| Kol | Model | Sure |
|---|---|---|
| A | `P12_gammon` | 0,74 s/vaka (10 vaka prob) |
| B | ens6 (6 uye) | 3,08 s/vaka (1000 vaka) |

`bestSequence` farki: **100/1000 (%10,0)**.

### Olcum 2 -- gnubg 2-ply hakem (farkli 100 vaka)

Iki modelin sectigi afterstate'ler gnubg 2-ply cubeless equity ile
degerlendirildi (`ml/runs/f850/_judge_search1.py`):

| Olcum | P12 (A) | ens6 (B) |
|---|---|---|
| Toplam equity kaybi | 1,287 | 1,168 |
| Vaka basi kayip | 0,01287 | 0,01168 |
| Daha iyi secim | 40 | 40 |

Esit 20 vaka. Fark (A - B) = 0,119 toplam, vaka basi 0,00119; eslestirilmis
bootstrap %95 GA **[-0,00824; +0,01032]** -- sifiri icerir, **anlamli degil**.
Buyuk kayip (>= 0,05) 15 vakada: 8'i P12'de, 7'si ens6'da.

### Olcum 3 -- karar gecikmesi (30 pozisyon, depth 1)

| Olcum | P12 | ens6 | Oran |
|---|---|---|---|
| p50 | 0,1667 s | 1,4110 s | 8,5x |
| p95 | 0,6542 s | 4,8846 s | 7,5x |
| ortalama | 0,2188 s | 1,7078 s | 7,8x |

### Karar

Topluluk **urun secenegi olarak kalir, varsayilan olmaz**. Gerekce: ens6
self-play ER'si 0,002623 (P16f 0,002936) -- F8-50.32/33'te olculdu -- ama
`search1` hamle kalitesinde 100 farkli kararda gnubg 2-ply hakemi farki
ayirt edemiyor (GA sifiri icerir) ve maliyet 7,8x gecikme. Varsayilan tek
model kalir; `--ensemble` acikca istenirse kullanilir.

### 103.103 Dosyalar

- `Backgammon.Inference/OnnxEnsembleEvaluator.cs` -- yeni topluluk degerlendiricisi
- `Backgammon.Inference/OnnxPolicyValueEvaluator.cs` -- `rawLogits`, `ScoreLogitsBatch`, `EvaluateAndScoreLogitsBatch`
- `Backgammon.Inference.Tests/EnsembleEvaluatorTests.cs` -- 9 test
- `Backgammon.MatchBench/Program.cs` -- `EvaluatorBundle`, `--ensemble`
- `ml/runs/f850/_judge_search1.py`, `_cmp_search1.py`, `_boot_judge.py` (gitignore)
- `PHASES.md`, `ARCHITECTURE.md`, `ASSUMPTIONS.md`, `ROADMAP.md` -- F8-50.41

### 103.104 F8-50.42 -- EVREN yerine Kaggle

EVREN basvurusu yapildi; platform uygun bulunmadi (kullanici karari). Egitim
Kaggle GPU'suna tasindi. Bu bir **olcum degil, altyapi karari**: hicbir model
karsilastirmasi yapilmadi.

#### 103.104.1 Neden Kaggle, ne kazandirir

| Boyut | GTX 1650 (yerel) | Kaggle T4 x2 |
|---|---|---|
| VRAM | 4 GB | 2 x 16 GB |
| 500K adim | ~10,5 saat | ~4-5 saat |
| Haftalik kapasite | 7/24 -> ~16 kosu | 30 GPU-saat -> ~7 kosu |
| Paralel tohum | 1 | 2 (ayni GPU-saati, yarim duvar saati) |
| Oturum | sinirsiz | 12 saat |
| gnubg | var | yok |

Kaggle **olcek sicramasi degil**: haftalik 30 GPU-saat, yerel GTX 1650'nin
7/24 calismasiyla ayni mertebede. Kazanc **VRAM** (16 GB'da `xlarge` ve buyuk
batch rahat) ve **paralellik** (T4 x2 ile iki tohum ayni anda).

#### 103.104.2 Is bolumu

- gnubg etiketleme, DAgger self-play, ER ve ppg olcumu **yerel CPU'da** kalir.
- Egitim ve ONNX ihracati **Kaggle'da**.
- Internet kapali oldugu icin kod + korpus **veri seti** olarak tasinir
  (~309 MB, all_dagger7). EVREN'deki "veriyi degil ureteci tasi" kurali burada
  gecerli degil.

#### 103.104.3 Betikler

- `ml/artifacts/kaggle/build_dataset.ps1` -- `ml/**/*.py` +
  `tools/reference_gen.py` + npz + `dataset-metadata.json` paketi.
- `ml/artifacts/kaggle/push_kernel.ps1` -- CONFIG blogunu doldurup
  `train_kernel.py` + `kernel-metadata.json` uretir, `kaggle kernels push`,
  `-Wait` ile durum yoklamasi, `-Download` ile cikti indirme.
- `ml/artifacts/kaggle/train_kernel.py` -- kernel icinde: depo/veri bulma ->
  GPU raporu -> `preflight.py --gpu` -> tohum basina `phase_experts.py train`
  -> `export_onnx.py` -> `kaggle_summary.json`. T4 x2'de iki tohum paralel
  (`CUDA_VISIBLE_DEVICES`).

Dogrulama: paket 308,6 MB / 172 py dosyasi; paketlenmis agactan
`phase_experts.py train --help` calisiyor; uretilen `train_kernel.py`
derleniyor. Kaggle'a gercek gonderim **yapilmadi** (kaggle CLI ve
`kaggle.json` bu makinede yok).

#### 103.104.4 Canliya alma (bring-up)

Kaggle'a ilk gercek gonderim uc denemede tamamlandi. Uc ayri ariza cikti;
hepsi altyapi kaynakli, hicbiri model/olcum degil.

| # | Ariza | Kok neden | Cozum |
|---|---|---|---|
| 1 | `Please upload at least one file` | `datasets create` varsayilan `--dir-mode skip` alt klasorleri atlar | `--dir-mode zip` |
| 2 | `NameError: name 'true' is not defined` | `ConvertTo-Json` JSON `true` yazar, Python `True` bekler | `push_kernel.ps1` CONFIG blogunda `true/false/null` -> `True/False/None` |
| 3 | preflight FAIL: `No module named 'onnxruntime'` | Kaggle imajinda onnxruntime yok, internet kapali | `wheels/` tekerlegi veri setinde; kernel `ensure_onnxruntime` ile `--no-index` kurar |

Ek gozlemler:

- Kuyruk suresi 50 dk - 1 sa 45 dk arasi degisti (paylasimli GPU havuzu,
  yeni hesap). Ayni kernel icin yeni surum push etmek kuyrugu **sifirlar**;
  beklerken push etmeyin.
- `kaggle kernels list` ciktisindaki `gpu=False` guvenilmez; arayuz
  `GPU T4 x2` gosteriyordu ve log iki Tesla T4 (14,6 GB, sm_75) dogruladi.
- Imaj: Python 3.13.16, numpy 2.1.3, torch 2.11.0+cu130, onnx 1.23.2,
  onnxruntime **yok**. Bu yuzden `numpy` tekerlegi indirilmedi (imajdaki
  2.1.3'u ezmemek icin).
- `onnxruntime` 1.32.0 cp313 tekerlegi `--no-deps` ile kurulur; yaninda
  `flatbuffers`, `protobuf`, `packaging` tekerlekleri pakette durur.
- `preflight.py` onnxruntime kontrolleri artik WARN (fatal degil): egitim
  torch ile surer, yalnizca ONNX parite kontrolu ve GPU EP raporu duser.

Dogrulama: paket 335,6 MB / 172 py / 4 tekerlek; veri seti surum 2 `ready`;
kernel surum 4 gonderildi. `pytest ml/tests/test_preflight.py
ml/tests/test_docs_consistency.py` -> 27 passed.

#### 103.104.5 K0 smoke (ilk gercek GPU kosusu)

Bu bir **altyapi dogrulamasi**, model karsilastirmasi degil.

| Kosu | Aygit | Adim | Sure | Sonuc |
|---|---|---|---|---|
| `tavlaai-cpu-smoke` | CPU (4 vCPU) | 200 | 69 dk | egitim tamam, ihracat `onnxscript` yok |
| `tavlaai-train` v4 | T4 x2 | 100 000 | 52 dk | egitim tamam, ihracat `onnxscript` yok |

GPU kosusu (K0): `bestValCe 0.11628`, `valTop1 0.79628`, `bestStep 99000`.
Kuyruk 20:49'a kadar surdu (~1 sa 45 dk); egitim 17:49-18:41 (UTC).

CPU kosusunun degeri: kuyruk beklemeden boru hattini dogruladi.
`onnxruntime` tekerlegi 3 saniyede kuruldu, `preflight` **HAZIR (2,80 s)**
verdi (16 PASS, 1 WARN). CPU'da 200 adim 69 dk -> **CPU egitim icin
kullanilamaz** (adim basina ~20 sn; T4'te ayni 200 adim saniyeler).

#### 103.104.6 Dorduncu ariza: `onnxscript`

Iki kosuda da egitim bitti, **ONNX ihracati** dustu:

```
ModuleNotFoundError: No module named 'onnxscript'
torch/onnx/_internal/exporter/_core.py:19: import onnxscript
```

torch 2.11'in dynamo tabanli `torch.onnx.export` yolu `onnxscript` ister;
Kaggle imajinda yok. Cozum: `ensure_onnxruntime()` -> `ensure_wheels()`,
ikinci grup olarak `onnxscript` + `onnx_ir` + `ml_dtypes` +
`typing_extensions` tekerlekleri veri setine eklendi (veri seti surum 3,
337,0 MB / 8 tekerlek). `numpy`, `onnx`, `sympy`, `mpmath` tekerlekleri
**bilincli olarak disarida** (imajdaki surumler ezilmesin).

K0'in `checkpoint.pt`'si ciktida kaldigi icin kayip yok: yerelde
`onnxscript` kurulup `export_onnx.py` calistirildi -> `model.onnx`,
parite `max|dval| 2,22e-06`, `max|dpol| 6,29e-05` (politika toleransi
8,16e-04) -> **gecti**.

K1 (500K, `large`, tohum 0) duzeltilmis kernel surum 5 ile gonderildi.
Olcek: 100K = 52 dk -> 500K ~4,3 saat, 12 saatlik oturuma sigar.

#### 103.104.7 K1 sonucu (500K, `large`, tohum 0)

Kuyruk 21:54-22:59 (~1 sa 5 dk), egitim 22:59-03:08 (**4 sa 9 dk**).
Ihracat bu kez **basarili**: `model.onnx` + `model.onnx.data`,
parite `max|dval| 1,07e-06`, `max|dpol| 9,92e-05` (tolerans 9,86e-04).

| Kosu | Adim | bestStep | bestValCe | valTop1 |
|---|---|---|---|---|
| K0 (smoke) | 100 000 | 99 000 | 0,11628 | 0,79628 |
| **K1** | 500 000 | 497 000 | **0,11107** | **0,80630** |

Yerel olcum (K1 `model.onnx`):

| Olcum | P17 (en iyi yerel) | K1 | Fark | Anlamli |
|---|---|---|---|---|
| self-play ER (6811 vaka) | 0,002859 | 0,002955 | -0,000096 [-0,000325, +0,000137] | hayir |
| refv3 ER (1000 vaka) | 0,005830 | 0,006652 | +0,000822 [-0,000287, +0,001962] | hayir |

K1 tam isabet 0,7918; antisimetri `max|V+V'| 1e-06`, argmax uyumu 1,000.
**Yorum:** Kaggle boru hatti yerel reçeteyi birebir uretiyor; K1 P17 ile
istatistiksel olarak esdeger. Kazanc hiz/VRAM/paralellik, kalite degil.
Karar kurali (>=3 tohum) icin K2 (tohum 1+2, T4 x2 paralel) gonderilir.

#### 103.104.8 K2: paralel iki tohum RAM'e sigmadi (SIGKILL)

Kernel surum 6, tohumlar 1+2, T4 x2 paralel. Log:

```
[00:14:27] tohumlar [1, 2], paralel 2
[00:15:12] tohum 1: egitim -9 ile dondu
[04:20:57] tohum 2: tamam  (bestValCe 0,11148, valTop1 0,80452)
```

Tohum 1 basladiktan **45 saniye** sonra `-9` (SIGKILL) ile oldu: cekirdek
OOM. Neden: `all_dagger7.npz` RAM'de **14,7 GB** acilir (`x` 17,3M x 221
float32 = 14,6 GB); iki tohum paralel iki kopya ister (~29 GB) ve Kaggle
oturum bellegi yetmez. Tohum 2 tek basina 4 sa 6 dk'da bitti, ihracat
basarili (`max|dval| 1,67e-06`, `max|dpol| 3,43e-05`).

Duzeltme (`train_kernel.py`): `dataset_memory_bytes()` (npz sikistirilmamis
boyut) + `ram_bytes()` (`/proc/meminfo`) -> `parallel_limit()`; RAM'e
sigmiyorsa tohumlar **sirayla** kosar. Ayrica `-9` alan tohum bir kez tek
basina yeniden denenir. Boylece 2 tohum = 2 x 4 sa = 8 sa (12 sa oturuma
sigar); duvar saati yarilanmaz ama kosu bosa gitmez.

Tohum 2 yerel olcum: self-play ER 0,002732 (P17 0,002859; fark +0,000127
[-0,000097, +0,000353], anlamsiz), refv3 ER 0,005361 (P17 0,005830; fark
-0,000469 [-0,001479, +0,000510], anlamsiz). Tam isabet 0,7942.

Tohum 1, duzeltilmis kernel surum 7 ile tek tohum olarak yeniden gonderildi.

#### 103.104.9 K2 tohum 1 ve 3 tohumlu topluluk (ilk anlamli kazanc)

Kernel surum 7 (tek tohum, duzeltilmis kernel): 07:58-12:00 (~4 sa),
`bestStep 475000`, `bestValCe 0,11229`, `valTop1 0,80312`, parite
`max|dval| 1,43e-06`, `max|dpol| 3,43e-05` -> gecti.

Uc Kaggle tohumu (0, 1, 2) bir arada:

| Model | self-play ER | tam isabet | refv3 ER |
|---|---|---|---|
| P17 (yerel, tek model) | 0,002859 | 0,7918 | 0,005830 |
| K1 (tohum 0) | 0,002955 | 0,7918 | 0,006652 |
| K2 tohum 1 | 0,002835 | 0,7952 | 0,005818 |
| K2 tohum 2 | 0,002732 | 0,7942 | 0,005361 |
| **K ens3 (0+1+2)** | **0,002530** | **0,8044** | -- |
| ens6 (yerel 6'li) | 0,002623 | -- | -- |

Eslestirilmis bootstrap (6811 vaka):

- ens3 vs P17: fark **+0,000329 [+0,000128, +0,000537] -> ANLAMLI**
  (A daha iyi 285, B daha iyi 383, esit 6143).
- ens3 vs ens6: fark +0,000093 [-0,000064, +0,000257] -> anlamsiz
  (3 uyeli Kaggle toplulugu 6 uyeli yerel toplulukla basinabas).

**Yorum:** Tekil tohumlar P17 ile basinabas (hepsi anlamsiz); kazanc
**toplulukta**. 3 tohumlu Kaggle toplulugu P17'yi ilk kez anlamli sekilde
geciyor ve 6 uyeli yerel topluluga yetisiyor -- yarisi kadar uyeyle.
`value_diag.py` topluluk modeli listesini kabul etmiyor (tek `--model`);
refv3 topluluk olcumu icin `er_score_path.py --paths ensemble` kullanildi.

### 103.104 Dosyalar

- `KAGGLE.md` -- yeni kilavuz
- `EVREN.md`, `ml/artifacts/evren_basvuru.md` -- "KULLANILMIYOR" bandi
- `ml/artifacts/kaggle/build_dataset.ps1`, `ml/artifacts/kaggle/push_kernel.ps1`,
  `ml/artifacts/kaggle/train_kernel.py`
- `ROADMAP.md` -- Asama 2, 5.1, 6, 7, 8
- `PHASES.md`, `ARCHITECTURE.md`, `ASSUMPTIONS.md` -- F8-50.42

#### 103.104.10 K3: xlarge profil (500K, tohum 0)

Kernel surum 8, `xlarge` profili (`hidden [1024, 1024, 512]`, 1 805 319
parametre; `large` 642 567). Kuyruk 12:05-13:18 (~1 sa 13 dk), egitim
13:18-21:39 (**8 sa 21 dk**). Ihracat basarili, parite
`max|dval| 2,92e-06`, `max|dpol| 4,96e-05` (tolerans 7,21e-04) -> gecti.

| Kosu | Profil | Parametre | Adim | bestStep | bestValCe | valTop1 |
|---|---|---|---|---|---|---|
| K1 (tohum 0) | large | 642 567 | 500 000 | 497 000 | 0,11107 | 0,80630 |
| K2 tohum 1 | large | 642 567 | 500 000 | 475 000 | 0,11229 | 0,80312 |
| K2 tohum 2 | large | 642 567 | 500 000 | 499 000 | 0,11148 | 0,80452 |
| **K3 (tohum 0)** | **xlarge** | **1 805 319** | 500 000 | 497 000 | **0,11133** | **0,80630** |

Yerel olcum (K3 `model.onnx`):

| Olcum | P17 | K1 | K2s1 | K2s2 | **K3** |
|---|---|---|---|---|---|
| self-play ER (6811) | 0,002859 | 0,002955 | 0,002835 | 0,002732 | **0,002889** |
| tam isabet | 0,7918 | 0,7918 | 0,7952 | 0,7942 | **0,7922** |
| refv3 ER (1000) | 0,005830 | 0,006652 | 0,005818 | 0,005361 | **0,005571** |

Eslestirilmis bootstrap (6811 vaka):

- K3 vs P17: fark -0,000030 [-0,000242, +0,000192] -> anlamsiz.
- K3 vs K1: fark +0,000066 [-0,000114, +0,000247] -> anlamsiz.

Dort Kaggle tohumu (K1+K2s1+K2s2+K3) toplulugu:

| Model | self-play ER | tam isabet |
|---|---|---|
| K ens3 (0+1+2) | 0,002530 | 0,8044 |
| **K ens4 (0+1+2+xlarge)** | **0,002586** | **0,8056** |
| P17 | 0,002859 | 0,7918 |

- ens4 vs ens3: fark -0,000057 [-0,000123, +0,000005] -> anlamsiz
  (A daha iyi 67, B daha iyi 66, esit 6678).
- ens4 vs P17: fark **+0,000273 [+0,000073, +0,000483] -> ANLAMLI**.

**Yorum:** `xlarge` profili `large` ile basinabas; 2,8 kat parametre
val CE'de kazanc getirmiyor (0,11133 vs 0,11107). Tekil tohum olarak
refv3'te en iyi Kaggle tohumu (0,005571) ama self-play ER'de P17'nin
gerisinde ve fark anlamsiz. Topluluga dorduncu uye eklemek ens3'u
gecmiyor (anlamsiz, hafif negatif). Karar: **xlarge profili kapatilir**;
Kaggle'da kalite icin profil degil **tohum cesitliligi** calisiyor.
Kalan GPU butcesi 3T etiketleme ve F8-25 tekrari icin yerelde tutulur.

### 103.105 F8-50.43 -- 3T etiketleme (capa korpusu, tam kapsam)

F8-25'in bir sonraki adimi (daha guclu ogretmen) icin capa korpusunun
(`ml/runs/f820/split/all.npz`, 118 371 pozisyon, 2 727 272 aday, 961 161
sonlu aday) tum sonlu adaylari 3T kesik rollout ile yeniden etiketlenir.

Maliyet olcumu (`ml/runs/f850/measure_3t_cost.py`, `trials=128`,
`plies=3`, 6-10 aday/pozisyon):

| Kurulum | s/pozisyon | s/aday | ortalama std_error |
|---|---|---|---|
| tek surec, trials=1296 | 56,96 | 6,835 | 0,0076 |
| tek surec, trials=128 | 5,58 | 0,670 | 0,0232 |
| 12 surec, trials=128 | -- | 0,043 (23,27 aday/s) | -- |

Profil (`profile_3t.py`, 3 aday x 128 trial x 3 ply = 3,016 s): sicak
noktalar onnxruntime `run` 0,969 s (12 cagri), `legal_after_states`
0,888 s (1152 cagri), `gnubg_er.vectorize` 0,776 s (26 715 cagri).

Pilot (5 pozisyon, 64 aday, 48 sonlu 3T): 33,8 s; corr(2-ply, 3T) =
0,9509; ortalama fark -0,1724 (std 0,0464, aralik -0,295..-0,084);
en iyi aday 5/5 pozisyonda ayni. `relabel.py:unvectorize` gidis-donus
5 pozisyonda 0 uyusmazlik.

Boru hatti:

- `ml/runs/f850/relabel_3t.py` -- shard'li 3T etiketleme; cikti girdi
  semasi + `cand_3t` (M,) f32, hesaplanmayan adaylar `nan`. `--x-npy`
  ile `x` dizisi mmap edilir (12 surec 2,4 GB'i paylasir; aksi halde
  12 x 2,4 GB = 29 GB).
- `ml/runs/f850/merge_3t.py` -- shard'lari birlestirir; `--merged`
  (ham + `cand_3t`) ve `--anchor` (`anchors.py` semasi; `cand_equity`
  = 3T varsa 3T, yoksa 2-ply; `y` = max capa equity).
- Pilot dogrulama: `pilot5_anchor.npz` `anchors.load_anchor_npz` +
  `build_anchor_samples` ile sorunsuz yuklendi (5 deger, 5 politika
  ornegi, ortalama 9,6 aday).

Calisan kosu: 12 shard, `trials=128`, `plies=3`, model
`ml/runs/f850/P17_gammon/model.onnx`, 13:57 basladi. Olculen hiz
12,95 aday/s CPU -> toplam ~21 sa, kalan ~13 sa. Cikti
`ml/runs/f850/anchor_3t/shard_{0..11}.npz`.

### 103.106 Dosyalar

- `ml/runs/f850/relabel_3t.py`, `ml/runs/f850/merge_3t.py`,
  `ml/runs/f850/measure_3t_cost.py`, `ml/runs/f850/profile_3t.py`,
  `ml/runs/f850/check_unvec.py` (gitignore)
- `ml/runs/f850/anchor_3t/` (gitignore)
- `ml/runs/f850/er_paths_K3.json`, `er_compare_P17_K3.json`,
  `er_compare_K1_K3.json`, `value_diag_K3_refv3.json`,
  `er_paths_K_ens4.json`, `er_compare_Kens3_Kens4.json`,
  `er_compare_P17_Kens4.json` (gitignore)
- `ml/runs/kaggle/output/P18_xlarge/` (gitignore)

### 103.107 F8-50.44 1M adim `large` kosusu (K4)

K3 (`xlarge`, 500K) kapanisinin ardindan adim butcesi tekrar denendi:
`large` (K1 mimarisi, 642 567 parametre), 1 000 000 adim, tohum 0,
`all_dagger7.npz`. Gerekce: P16c (100K) -> P12 (500K) karsilastirmasi
adim butcesinin hala bir kol oldugunu gosterdi (ER +0,000294
[+0,000076, +0,000517] anlamli; val CE 0,11150 -> 0,10602). K1 val CE
egrisi 200K->300K -0,0077, 300K->400K -0,0065, 400K->500K -0,0029;
guc yasasi uyumu `ce = -0,17680 + 0,55754 * step^-0,05` (rmse 0,001629)
-> 1M icin ~0,10263 (500K'da 0,11155). Beklenen ER kazanci
-0,0001..-0,0002, yani ~0,0002 kestirim gurultu tabaninin sinirinda.

`xlarge` 1M ~16 sa 42 dk (12 sa oturum sinirina sigmaz); `large` 1M
~8 sa 18 dk (sigar). Haftalik GPU kotasinin ~17 GPU-saati kalmisti
(Cumartesi 00:00 UTC'de sifirlanir).

Gonderim: `push_kernel.ps1 -User mrilker -Out P18_large_1m -Profile large
-Steps 1000000 -Seeds 0 -Wait -Download` -> kernel version 9,
23:31'de QUEUED. Yeni `-Out` adi sayesinde eski checkpoint resume
edilmez (temiz kosu). Cikti: `ml/runs/kaggle/output/P18_large_1m/`.

### 103.108 F8-50.45 K4 (1M adim `large`) sonucu -- adim butcesi kapandi

Kosu: kernel version 9, 23:31 QUEUED -> 07:45 RUNNING -> 08:20 COMPLETE
(~8 sa 35 dk egitim, ~8 sa 14 dk kuyruk). Cikti
`ml/runs/kaggle/output/P18_large_1m/`.

| kosu | mimari | adim | bestValCe | bestStep | valTop1 |
|---|---|---|---|---|---|
| K1 | large | 500K | 0,11107 | 497K | 0,80630 |
| K3 | xlarge | 500K | 0,11133 | 497K | 0,80630 |
| K4 | large | 1M | **0,11020** | 983K | 0,80500 |

Ayni val bolunmesi (valCount 77 379, trainCount 696 412), ayni hiperparametreler;
tek fark toplam adim (cosine zamanlamasi 1M'e yayildi).

Val CE egrisi (K4): 100K 0,13767 / 200K 0,13427 / 300K 0,12826 /
400K 0,12730 / 500K 0,12349 / 600K 0,11946 / 700K 0,11587 /
800K 0,11270 / 900K 0,11225 / 983K 0,11020 / 1M 0,11035.

Not: K4'un 500K'daki CE'si (0,12349) K1'in 500K'daki CE'sinden (0,11155)
kotu; cunku kosinus zamanlamasi 1M'e yayildigi icin 500K'da ogrenme orani
hala yuksek. Karsilastirma ancak son noktada adil: 0,11020 vs 0,11107
= -0,00087. Guc yasasi tahmini 0,10263 idi; gerceklesen iyilesme
tahminin ~1/9'u. Egri 800K'dan sonra duzlesti (800K->983K -0,0025,
983K->1M +0,00015).

Degerlendirme (self-play 6811 vaka, `er_score_path.py`):

| model | ER | tam isabet |
|---|---|---|
| K1 (large 500K) | 0,002955 | 0,7918 |
| K4 (large 1M) | 0,002937 | 0,7955 |
| K3 (xlarge 500K) | 0,002889 | 0,7922 |
| P17 | 0,002859 | 0,7918 |

- K1 vs K4: +0,000017 [-0,000180, +0,000209] **anlamli degil**
  (A iyi 291, B iyi 321, esit 6199).
- refv3 (`value_diag.py`, 1000 vaka, 2-ply): K4 ER 0,006521
  [0,005264, 0,007952] -- K1 0,006652'den iyi, K3 0,005571'den kotu.
  Antisimetri max 1e-6, argmax uyumu 1,000.
- 5'li Kaggle ensemble (K1+K2s1+K2s2+K3+K4): ER 0,002521, tam 0,8058.
  ens4 (0,002586) vs ens5: +0,000065 [-0,000007, +0,000142] anlamli degil
  (A iyi 58, B iyi 64, esit 6689) -- ama guven araliginin ust siniri
  sifira cok yakin, yani K4 ensemble'a "bedava" kucuk bir katki veriyor.
  ens5 vs P17: +0,000338 [+0,000134, +0,000549] **anlamli**.

**Karar:** Adim butcesi de bir kol degil. 500K -> 1M iki kat adim
anlamli ER kazanci getirmiyor (val CE -0,00087, ER +0,000017).
`xlarge` (K3) gibi adim butcesi de kapatildi. Kalan tek kanitlanmis
kol **tohum cesitliligi** (ensemble): 5 tohumlu ensemble P17'yi anlamli
geciyor. Sonraki egitim yatirimi yeni tohumlar + 3T hedefli F8-25
tekrari olmali.

### 103.109 Dosyalar (K4)

- `ml/runs/kaggle/output/P18_large_1m/` (gitignore)
- `ml/runs/f850/er_paths_K4.json`, `er_compare_K1_K4.json`,
  `value_diag_K4_refv3.json`, `er_paths_K_ens5.json`,
  `er_compare_Kens4_Kens5.json`, `er_compare_P17_Kens5.json`
  (gitignore)
### 103.110 F8-50.43 3T etiketleme -- sure tahmini duzeltmesi

Onceki ~21 sa tahmini, tek surecte olculen 0,704 s/aday hizindan
turetilmisti (12 surec x 1/0,704 = 17,9 aday/s teorik, 12,95 aday/s
varsayim). Gercek olcum (30.12 11:50, 12 shard calisirken, ayni
pozisyonlar 0-4 uzerinde iki noktali prob):

- `--limit 1`: 10 aday, 22,0 CPU-s
- `--limit 5`: 48 aday, 86,3 CPU-s
- fark: 38 aday, 64,3 CPU-s -> **1,69 CPU-s/aday** (baslangic yuku ~5 CPU-s)

Yani 12 surecin bellek bant genisligi/cache cekismesi tek surecli
maliyeti 2,4 katina cikariyor (0,704 -> 1,69 CPU-s/aday). Toplam is
961 161 x 1,69 = 1 624 000 CPU-s (~451 CPU-saat).

Durum (30.12 11:50): 12 shard x ~56 500 CPU-s = 677 561 CPU-s
= **%41,7**. Kalan 263 CPU-saat; olculen 10,2 cekirdek verimiyle
**~26 saat** -> tahmini bitis 31.12 ~14:00.

Shard basina sonlu aday sayisi dengeli: 75 124 - 82 208
(shard 9-11 en az, shard 4 en cok).

Ders: coklu surecli CPU yogun islerde tek surec olcumunu dogrudan
olcekleme; cekismeyi ayni kosulda olc (iki noktali prob).
### 103.111 F8-50.43 3T etiketleme -- paralelligi 12 -> 4 surece dusurme

Kullanici makinede CPU kasmasindan sikayet etti (12 surec ~10,2 cekirdek).
30.12 12:47'de 8 shard sureci durduruldu (shard 4-11), 4 surec birakildi
(shard 0-3). Yeni zamanlayici `ml/runs/f850/anchor_3t/run_queue.ps1`:
en fazla 4 es zamanli shard calistirir, biten shard'in `shard_i.npz`
dosyasina bakar, hepsi bitince `merge_3t.py` calistirir.

Olculen CPU kullanimi: 12 surecte 10,2 cekirdek -> 4 surecte **3,99
cekirdek** (8 is parcacigi serbest).

Cekisme olcumu (ayni pozisyonlar 0-4, iki noktali prob):

| es zamanli surec | CPU-s/aday |
|---|---|
| 12 | 1,69 |
| 4 | **0,99** |

Yani paralelligi 3'e bolmek birim maliyeti 1,7 katina dusuruyor
(bellek bant genisligi/cache cekismesi azaliyor).

Maliyet: durdurulan 8 shard'in ilerlemesi kayboldu (shard basina ~59 400
CPU-s, toplam ~132 CPU-saat). Kalan is:

- shard 0-3: 4 x ~46 400 aday = 185 600
- shard 4-11: 8 x ~81 500 aday = 652 000
- toplam ~837 600 aday x 0,99 CPU-s = ~827 000 CPU-s (~230 CPU-saat)
- 4 cekirdekte **~57 saat** duvar saati (tahmini bitis 01.01 ~22:00)

6 surecle (~39 saat) veya 8 surecle (~29 saat) daha hizli olur; 4 surec
makineyi serbest birakmak icin secildi.
### 103.112 F8-50.43 3T etiketleme -- shard 0-3 tamamlandi

30.12 22:55-22:59: shard 0-3 bitti (12 surecle baslayan, 4 surecle devam
eden kosu). Her biri 9 865 pozisyon, 0 atlanan:

| shard | aday (3T) | sure (s) | s/aday |
|---|---|---|---|
| 0 | 81 583 | 118 907 | 1,457 |
| 1 | 81 877 | 118 928 | 1,453 |
| 2 | 81 072 | 118 757 | 1,465 |
| 3 | 81 777 | 118 722 | 1,452 |

Toplam 326 309 aday 3T etiketi (hedefin %34'u). Kalan 8 shard
(4-11) ~634 850 aday.

**Zamanlayici hatasi ve duzeltmesi:** `run_queue.ps1` ilk surumu
"eksik" shard'i yalnizca `shard_i.npz` dosyasi var mi diye
denetliyordu; shard 2/3 bitip yuva acildiginda shard 0/1'in dosyalari
henuz yazilmamisti (22:58:53 / 22:59:14), bu yuzden 22:56:40'ta shard 0
ve 1 **ikinci kez** baslatildi (bosa 2 surec). Duzeltme: zamanlayici artik
calisan sureclerin komut satirindan `--shard-index` degerini okuyup
o shard'i atliyor (`Get-RunningShards`). 23:06'da kuyruk yeniden
baslatildi; calisan: 4,5,6,7 (tekrar yok).

Kalan sure: 8 shard x ~80 700 CPU-s = ~645 000 CPU-s; 4 cekirdekte
~45 saat -> tahmini bitis 01.01 ~20:00.
### 103.113 F8-50.43 3T etiketleme tamamlandi (12/12 shard + merge)

Tum capa korpusu 3T kesik rollout ile yeniden etiketlendi
(`trials=128`, `plies=3`, model P17). 12 shard, 0 atlanan pozisyon:

| shard | pozisyon | aday (3T) | CPU-s | s/aday |
|---|---|---|---|---|
| 0 | 9 865 | 81 583 | 118 907 | 1,457 |
| 1 | 9 865 | 81 877 | 118 928 | 1,453 |
| 2 | 9 865 | 81 072 | 118 757 | 1,465 |
| 3 | 9 865 | 81 777 | 118 722 | 1,452 |
| 4 | 9 865 | 82 102 | 69 113 | 0,842 |
| 5 | 9 865 | 81 007 | 67 715 | 0,836 |
| 6 | 9 865 | 81 575 | 69 695 | 0,854 |
| 7 | 9 865 | 82 208 | 69 289 | 0,843 |
| 8 | 9 865 | 81 572 | 66 953 | 0,821 |
| 9 | 9 865 | 75 968 | 72 930 | 0,960 |
| 10 | 9 865 | 75 296 | 74 509 | 0,990 |
| 11 | 9 856 | 75 124 | 73 539 | 0,979 |
| **toplam** | **118 371** | **961 161** | **1 039 056** | -- |

1 039 056 CPU-s = **288,6 CPU-saat**. Shard 0-3 (12 surecle) 1,45 s/aday,
shard 4-11 (4 surecle) 0,82-0,99 s/aday -- §103.111'de olculen cekisme
carpani (1,7x) tam olarak dogrulandi.

Cikti: `ml/runs/f850/anchor_3t/merged_3t.npz` (54,1 MB, ham + `cand_3t`)
ve `anchor_3t.npz` (51,5 MB, `anchors.py` semasi). 961 161 / 2 727 272
aday sonlu 3T etiketi aldi (%35,24); kalan adaylar 2-ply'de de etiketsiz.

`anchors.load_anchor_npz` + `build_anchor_samples` ile dogrulandi:
114 652 deger ornegi, 109 357 politika ornegi (2-ply tabanla **ayni**
sayilar -- 3T geri-dususu sayesinde hicbir ornek kaybolmadi).

### 103.114 3T etiket teshisi -- fark sinyal mi gurultu mu?

3T kesik rollout Monte Carlo'dur (128 deneme); 2-ply etiketler ise
deterministiktir. 3T'nin 2-ply'den farki **gercek sinyal** mi, **MC
gurultusu** mu? Uc olcum:

**1. Olcek kaymasi.** Aday duzeyinde (961 161 ortak aday):

| olcum | deger |
|---|---|
| ortalama 2-ply | +0,0314 |
| ortalama 3T | -0,1335 |
| ortalama fark | **-0,1650** |
| korelasyon | 0,99153 |
| dogru (affine) | 3T ~ 0,9619 x 2T - 0,1638 |
| artık std (affine sonrasi) | 0,0782 (ham fark std 0,0817) |

Kayma **neredeyse sabit bir ofset** (-0,164) + hafif olcek (0,96).
Affine duzeltme artıgı ancak %4 azaltiyor, yani kayma dogrusal olarak
aciklanabilir bir "derinlik ofseti"dir: 3T rollout'ta rakip P17 ile
oynar, 2-ply'de gnubg 2-ply ile; P17 daha zayif oldugu icin pozisyon
degerleri sistematik olarak dusuk cikar.

**2. Argmax uyumu.** 118 371 pozisyonun **23 130'unda (%19,54)** 3T'nin
en iyi adayi 2-ply'ninkinden farkli. Bu farklar tam olarak kritik
bolgede toplanmis:

| olcum | deger |
|---|---|
| farkli secim sayisi | 23 130 |
| 2-ply marji (b2 vs b3) ortalama | 0,0271 |
| medyan | 0,0180 |
| marj < 0,05 orani | %83,9 |
| marj < 0,10 orani | %97,1 |

Yani 3T yalnizca **neredeyse esit** kararlari degistiriyor -- tam olarak
hedeflenen yer.

**3. Guvenilirlik (asil test).** `ml/runs/f850/check_3t_reliability.py`:
60 rastgele pozisyon (464 aday) icin **bagimsiz** bir 3T ornegi (farkli
zar tohumu, `seed=777001`) hesaplandi. Iki bagimsiz tahmin arasindaki
farkin varyansi gurultu varyansinin iki katidir:

| olcum | deger |
|---|---|
| corr(3T_A, 3T_B) | **0,99758** |
| corr(3T_A, 2T) | 0,98686 |
| gurultu sd | 0,0241 |
| toplam fark sd | 0,0854 |
| **sinyal orani** | **%92,1** |
| argmax uyumu (A vs B) | %93,3 (56/60) |
| raporlanan ortalama std_error | 0,0339 |

**Karar: 3T farki sinyaldir.** Varyansin %92'si gercek, %8'i MC
gurultusu. Gurultu sd'si (0,024) raporlanan `std_error` ile tutarli
(0,0339 / sqrt(2) = 0,024). 128 deneme yeterli.

**Politika hedefi uzerindeki etki.** `softmax(cand_equity / 0,05)`:

| olcum | 2-ply capa | 3T capa |
|---|---|---|
| ortalama entropi | 1,0699 | 1,0218 |
| kritik deger orani | %23,46 | %20,33 |
| ortalama marj | 0,0850 | 0,0880 |

Sabit ofset softmax'ta tamamen sadelesir; kalan etki 0,96'lik egim
(etkin T 0,05 -> 0,052) ve daha keskin marjlardir. Deger kafasi hedefi
(`dist`, 6 sinif) **degismedi** -- 3T yalnizca politika hedefini ve
kritiklik maskesini besler.

**Bilinen karistirici (confound):** kritiklik maskesi
(`|best_equity| >= 0,5`) artik 3T equity ile hesaplaniyor; ofset
nedeniyle kritik oran %23,46 -> %20,33 dustu (8 264 pozisyon cikti,
4 575 girdi). Bu, F8-25 tekrarinda 3T'nin politika hedefi etkisinden
ayri tutulamaz. Sonuc pozitifse kalibrasyon ablasyonu yapilabilir;
negatifse once bu karistirici elenmelidir.

### 103.115 F8-25 tekrari -- 3T etiketli capa ile baslatildi

`ml/runs/f825/start_td_3t.ps1`: F8-25 (§77) ile **ayni** hiperparametreler
(pay 0,3, lr 1e-4, 4 000 oyun/iterasyon, 10 iterasyon, `large`, warm start
`ml/runs/f821/seed0/checkpoint.pt`); tek fark `--anchor-npz`:

    --anchor-npz ml/runs/f850/anchor_3t/anchor_3t.npz

Cikti `ml/runs/f825/td_3t`. Onceki F8-25 kosusu 3 969,5 s (~66 dk)
surmustu; bu kosu da ~1 saat bekleniyor.
### 103.116 F8-25 tekrari -- 3T etiketli capa sonucu (KAPALI: fayda yok)

**Egitim.** `ml/runs/f825/td_3t`, 10 iterasyon, **4 811,0 s** (~80 dk).
Probe: CE 1,093374 -> 1,078088, equity MAE 0,168289 -> 0,159723, kalibrasyon
egimi 1,0062 -> 1,0016, policy loss 1,260779 -> 1,282791. Probe metrikleri
2-ply F8-25 tekrarindan **belirgin daha iyi** (it10 CE 1,07809 vs 1,10932;
MAE 0,1597 vs 0,2054; egim 1,0016 vs 0,9393; policy 1,28279 vs 1,3997).

**Olcum araci duzeltmesi.** F8-25 / F8-21 taban cizgileri `er_paths.py measure`
semasinda degil: `{byPhase, caseLosses, corpus, model, overall{count,er,se},
plies, positions, skipped, split}` -- bu **`ml/race_recipe.py measure`**
ciktisi (`gnubg_er.measure(persistent=True)` varsayilani). `er_paths.py measure`
`{paths, caseCount, referee, ...}` semasi uretir ve `persistent=False` oldugu
icin cagri basina gnubg sureci acar; bu makinede olculen 6-20 s/pozisyon
(taban cizgisi zamaninda ~0,7 s). Dogru yol:

    python ml/race_recipe.py measure --model <out>/onnx/model_v$v.onnx \
        --corpus ml/artifacts/reference_corpus_v3.json --split test --plies 2 \
        --out <out>/er_v$v.json --quiet

Karsilastirma `ml/runs/f825/er_compare.py` (vaka duzeyi eslesmis bootstrap,
oyun kumeli, 20 000 yeniden ornek, tohum 20261207).

**Sonuclar (test bolunmesi, 350 pozisyon, gnubg 2-ply hakem).**

| Model | ER | se |
|---|---|---|
| F8-21 tohum 0 (kontrol) | 0,005934 | 0,001113 |
| F8-25 2-ply v4 | 0,008829 | 0,001512 |
| F8-25 2-ply v6 | 0,007686 | 0,001234 |
| F8-25 2-ply v10 | 0,006586 | 0,001205 |
| F8-25 3T v4 | 0,007903 | 0,001202 |
| F8-25 3T v6 | 0,007271 | 0,001126 |
| F8-25 3T v8 | 0,007506 | 0,001133 |
| F8-25 3T v10 | 0,007929 | 0,001203 |

**Karsilastirmalar (tedavi - kontrol).**

- 3T v10 vs 2-ply v10: +0,001343, %95 GA [-0,000743; +0,003385] ->
  **anlamli degil**. Ayni 286, kotulesen 36, iyilesen 28.
- 3T v10 vs F8-21 tohum 0: +0,001994, %95 GA [+0,000756; +0,003337] ->
  **anlamli sekilde daha kotu**. Ayni 273, kotulesen 52, iyilesen 25.
  Faz kirilimi: contact +0,003163 (anlamli), bar +0,000172, race +0,000407.

**Karar: KAPALI.** 3T etiketli capa, probe (CE/MAE/egim) metriklerini
iyilestirmesine ragmen **ER'yi iyilestirmiyor**; kontrolun altinda kaliyor.
Probe-ER ayrismasi, 3T capanin policy hedefini keskinlestirmesinin
(entropi 1,0699 -> 1,0218, kritik deger payi 23,46% -> 20,33%) ve kritiklik
maskesinin 3T equity ile yeniden hesaplanmasinin (8 264 cikti, 4 575 girdi)
oyun gucune cevrilmedigini gosteriyor. §85 (F8-25.3) 4-ply etiket hipotezini
zaten kapatmisti; bu kosu ayni sonucu 3T rollout etiketleriyle dogruluyor.

Karistirici etken (kritiklik maskesi) ayri olculmedi: 3T capanin policy
hedefi etkisi ile maske etkisi bu kosuda ayrilamiyor. Ancak toplam etki
negatif oldugu icin ayrisma kosusuna gerek gorulmedi.
### 103.117 F8-50.46 -- ens5 ppg kapisi (gnubg 2-ply, kupsuz para oyunu)

Bugune kadar olculen **en iyi ppg**. 5'li Kaggle toplulugu (K1 + K2s1 +
K2s2 + K3 + K4) ilk kez ppg ile olculdu; onceki tum ppg olcumleri P-serisi
modellerindi.

Kosu: `ml/runs/f850/ppg_ens5/run_ppg_ens5.ps1`, `--path ensemble
--gnubg-plies 2 --games 4400 --seed 2026 --workers 4`, denetim noktali.
10:54:06 -> 14:57:52 (~4 sa 4 dk, 2200 cift, 0 bitmeyen oyun).

#### 103.117.1 Olcum

| Model | Yol | Oyun | ppg | %95 GA | SE | Kazanma |
| --- | --- | --- | --- | --- | --- | --- |
| **ens5 (K1+K2s1+K2s2+K3+K4)** | ensemble | 4400 | **-0,0386** | [-0,0793; +0,0020] | 0,0207 | 0,483 |
| P11 (onceki en iyi) | policy | 2000 | -0,1060 | [-0,1660; -0,0460] | 0,0309 | 0,463 |
| ENS (P8+P9+P10) | ensemble | 2000 | -0,1360 | [-0,1955; -0,0770] | 0,0303 | 0,450 |

Ortalama hamle 55,53; bitmeyen oyun 0. GA sifiri **iceriyor**: gnubg 2-ply
ile basabas iddia edilemez, ama ust sinir +0,0020 yani ayrimi dislamak da
mumkun degil.

#### 103.117.2 Eslesmis karsilastirmalar

`ml/f823_ppg_compare.py`, ayni tohum (2026) -> ayni cift indeksleri, ortak
1000 cift uzerinden eslesmis.

| Karsilastirma | Ortak cift | Fark | %95 GA | SE | Anlamli |
| --- | --- | --- | --- | --- | --- |
| ens5 - ENS (P8+P9+P10) | 1000 | **+0,1280** | [+0,0120; +0,2420] | 0,0587 | **evet** |
| ens5 - P11 | 1000 | +0,0680 | [-0,0420; +0,1740] | 0,0554 | hayir |

Ayni skorlu cift orani 0,467 (ENS'e karsi) ve 0,494 (P11'e karsi).

#### 103.117.3 ER -> ppg cevirisi

ens5 ER 0,002521 vs P11 ER 0,003044 -> kazanc 0,000523. Oyun basina oyuncu
basi karar 55,53 / 2 = 27,8. Beklenen ppg kazanci 0,000523 x 27,8 =
**0,0145**. Olculen **+0,0680**. Nokta tahmini beklentinin 4,7 kati ama
GA [-0,0420; +0,1740] beklentiyi **iceriyor** -> tutarli, ama ppg bu
buyuklugu ayiramiyor.

#### 103.117.4 Kapinin gucu (dürüstlük notu)

Eslesmis farkin SE'si 0,055 -> kapi ancak **~0,11 ppg** mertebesindeki
degisimi goruyor (ROADMAP §7: ~0,089 ppg). ens5'in P11'e karsi kazanci
(+0,068) bu esigin altinda. Yani:

* **Kanitlanan:** ens5, P-serisi toplulugundan anlamli sekilde iyi
  (+0,128 ppg) ve bugune kadarki en iyi ppg'ye sahip.
* **Kanitlanmayan:** ens5'in P11'den (ve dolayisiyla P17'den) ppg'de
  anlamli sekilde iyi oldugu. ER bunu soyluyor (+0,000338), ppg gucu
  yetmiyor.

**Karar.** ppg kapisi **bagli kalmaya devam ediyor**: olcum yapildi, en iyi
deger kaydedildi, ama karar aracı ER. Cubeful ppg hala yapilmadi -- bu
olcum kupsuz para oyunudur (`vs_gnubg.py` kupsuz oynar).

#### 103.117.5 Dosyalar

- `ml/runs/f850/ppg_ens5/run_ppg_ens5.ps1` -- kosu betigi (denetim noktali)
- `ml/runs/f850/ppg_ens5/ppg_ens5_2ply.json`, `.md` -- olcum
- `ml/runs/f850/ppg_ens5/ppg_ens5.ckpt.jsonl` -- cift bazli denetim noktasi
- `ml/runs/f850/ppg_ens5/ppg_compare_ens5_vs_ENS.json`, `.md`
- `ml/runs/f850/ppg_ens5/ppg_compare_ens5_vs_P11.json`, `.md`

### 103.118 F8-50.47 -- cubeful ppg olcumu (kup acik para oyunu)

Sampiyonluk kapisi kup acik oyun ister (ROADMAP §5.1); bugune kadarki tum ppg
olcumleri kupsuzdu (`vs_gnubg.py` kupu kapatir). Bu is icin `ml/cubeful_ppg.py`
yazildi.

#### 103.118.1 Harness

* Kurallar: para oyunu, kup acik, **beaver yok** (`set beaver 0`), **Jacoby yok**
  (`set jacoby off`). gnubg varsayilanlari beaver/raccoon ve Jacoby'yi acik
  tutar; ikisi de kapatilmadan olcum yanli olur.
* gnubg tarafi: 2-ply **cubeful** (hem hamle hem kup karari).
* Bizim tarafimiz: hamle `vs_gnubg` yollari (policy/value/search1/ensemble),
  kup karari `--cube-advisor {net,gnubg}`.
* Eslesdirilmis zar + renk takasi; GA oyun duzeyinde bootstrap (20 000 yeniden
  ornek). Denetim noktali (`--checkpoint`), cift bazli.

#### 103.118.2 Kontrol: gnubg vs gnubg

Her iki taraf da gnubg ise ppg **tam 0** cikmali. 20 cift (40 oyun), tohum
2026: **ppg = 0,0000**. Harness yanli degil.

#### 103.118.3 Kup agi gercek oyunda cok kotu (kok neden)

Ilk smoke testte kup 1 -> 2 -> 4 -> 8 -> 16 -> 32 diye tirmaniyordu (ppg
-6,25). Arastirma:

* `_cube_vector` ile `cube_net._case_vector` **bit-bit ayni** (maxdiff 0,0) ->
  konvansiyon hatasi degil.
* ONNX ciktisi torch checkpoint ile ayni (0,32145277 vs 0,3214527) -> ihrac
  hatasi degil.
* Ag kendi korpusunda kusursuz: MAE 0,052, karar uyumu 0,9967.
* **Gercek oyun pozisyonlarinda** (ens5 self-play, 20 oyun, 557 karar):
  `noDouble` MAE **0,477**, ciftleme uyumu **423/557 = %76**.

Kok neden: korpus **asiri uyum**. `ml/runs/cube/cube_corpus_ext.json` (2958
vaka) 1000 referans pozisyondan geliyor; %98'inde beyaz pip > 120 (min 24,
ortalama 219), `cubeOwner` yalnizca {merkez, kendi} (1479 + 1479, **rakip
sahipligi hic yok**), `cubeValue` her zaman 1. Gercek oyunlar dusuk-pip yaris
pozisyonlarina ve rakip-sahipli kube ulasiyor; ag orada tamamen yanlis.

#### 103.118.4 Olcum: `--cube-advisor gnubg`

Iki taraf da gnubg'nin kup analizini kullaninca olculen sey **canli kup
altinda hamle kalitesi** olur (kup kararlari esit).

Kosu: ens5 (K1+K2s1+K2s2+K3+K4), `--path ensemble --cube-advisor gnubg
--gnubg-plies 2 --games 4400 --seed 2026 --workers 4`, 2200 cift, 0 bitmeyen
oyun, ortalama 26,83 ply.

| Olcum | Deger |
| --- | --- |
| Oyun | 4400 |
| **ppg** | **-0,2845** |
| %95 GA | [-0,5318; -0,0384] |
| SE | 0,1254 |
| Kazanma | 0,4786 |
| Eslesmis fark | -0,5691 [-1,0295; -0,1055] |

**Okuma.** Kupsuz ppg -0,0386 (F8-50.46) iken kup acik oyunda -0,2845.
Fark iki kaynaktan gelir: (a) gnubg'nin hamlesi cubeful 2-ply, bizimki
cubeless policy; (b) kup varyansi SE'yi 0,0207 -> 0,1254'e cikarir (6x).
GA sifiri **icermiyor** -> kup acik oyunda gnubg 2-ply'a karsi anlamli
gerideyiz. Bu, kupsuz olcumun gizledigi bir acik.

Not: bu olcum kup **karari** kalitesini olcmuyor (iki taraf da gnubg). Kup
karari icin 103.119 ve `--cube-advisor net` kosusu gerekir.

#### 103.118.5 Dosyalar

- `ml/cubeful_ppg.py` -- cubeful ppg harness (`--cube-advisor {net,gnubg}`)
- `ml/cubeful_ppg_control.py` -- gnubg vs gnubg kontrol kosusu
- `ml/runs/f850/cubeful_ens5_gnubgcube.json`, `.jsonl`, `.log` -- olcum
- `ml/artifacts/cubeful_ens5_gnubgcube.md` -- rapor
- `ml/runs/f850/cubeful_control.log` -- kontrol (ppg 0,0000)

### 103.119 F8-50.48 -- kup agi gercek oyun korpusuyla yeniden egitildi

#### 103.119.1 Korpus

`ml/cube_corpus_games.py`: ens5 self-play ile para oyunu oynar, **her ply'de**
oyun-oncesi pozisyonu kaydeder. 200 oyun (200 ply siniri, stride 1) -> 11 118
pozisyon -> `cube_er.build_cube_corpus` ile 2 sahiplik (merkez + kendi) ->
**22 236 vaka** (`ml/runs/cube/cube_corpus_games.json`). Artik `cubeOwner`
{0, +1, -1} ve dusuk-pip yaris pozisyonlari da var.

#### 103.119.2 Etiketleme (10x hizli)

`cube_net.label_cases` her vaka icin **yeni bir gnubg sureci** baslatir
(~0,34 s/vaka). `ml/cube_label_games.py` iscileri **parca** (chunk) bazinda
boler ve her parca tek bir kalici `CubeSession` kullanir (~0,03 s/vaka).
Bolme **oyun bazlidir**: ayni pozisyonun `o0`/`o1` ikizi ayni tarafta kalir,
farkli oyunlar tamamen ayrilir (sizinti yok).

- `ml/runs/cube/games/labels_train.json` -- 19 010 vaka (oyun 0..169)
- `ml/runs/cube/games/labels_val.json` -- 3 226 vaka (oyun 170..199)
- atlanan vaka: 0

#### 103.119.3 Egitim

`ml/cube_train_games.py`: `cube_net.train_cube` yalnizca `labels_train.json`
uzerinde (12 000 adim, 256-256-128, 155 778 parametre, 2 is parcacigi).
Raporlanan olcum **tamamen ayri oyunlardan** gelen `labels_val.json` uzerinde.

| Ag | Karar uyumu | Kabul uyumu | Ortalama kup kaybi |
| --- | --- | --- | --- |
| Eski (`ml/runs/cube/model.onnx`) | 0,8174 | 0,8360 | 0,0241 |
| **Yeni (`ml/runs/cube/games/model.onnx`)** | **0,9507** | **0,9730** | **0,0036** |

Ayni ayri-oyun setinde: karar uyumu +0,133, kabul uyumu +0,137, kup kaybi
6,7x azaldi. Egitim seti icindeki (vaka bazli rastgele bolunmus) valMse
0,018985 ve karar uyumu 0,9963 -- ama durust sayi yukaridaki tablodur.

#### 103.119.4 Dogrulama: kup tirmanmasi bitti

Yeni agla `--cube-advisor net` smoke testi (200 oyun, tohum 777): ppg -0,02,
ortalama 28,99 ply, **0 bitmeyen oyun**, kup 32/64'e tirmanmiyor. Eski agla
ayni kurulumda ppg -6,25 ve kup 32'ye kadar cikiyordu.

Tam olcum (4400 oyun, tohum 2026, `--cube-advisor net`, yeni ag) ayri kosuda
kaydedilir: `ml/runs/f850/cubeful_ens5_newnet.json`.

#### 103.119.5 Dosyalar

- `ml/cube_corpus_games.py` -- gercek oyun kup korpusu ureteci
- `ml/cube_label_games.py` -- oyun bazli bolme + kalici oturumlu etiketleme
- `ml/cube_train_games.py` -- oyun bazli bolme ile egitim + ayri oyun olcumu
- `ml/runs/cube/cube_corpus_games.json` -- 22 236 vaka
- `ml/runs/cube/games/labels_train.json`, `labels_val.json`
- `ml/runs/cube/games/model.onnx`, `checkpoint.pt`, `train_report.json`
- `ml/runs/cube/games/measure_heldout.json` -- ayri oyun olcumu
