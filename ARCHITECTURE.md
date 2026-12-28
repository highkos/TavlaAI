# TavlaAI — Mimari Özeti (Faz 1–4)

> Bu dosya dört fazın **tasarım** belgesidir. Uçtan uca anlatım, kabul kriterleri ve
> ölçüm özetleri için `PHASES.md`; karar gerekçeleri için `ASSUMPTIONS.md`;
> shard ikili biçimi için `SHARD_FORMAT.md` kullanılır.

**Bölüm haritası**

| Bölüm | Faz | Konu |
|---|---|---|
| §1–§11 | 1 | Motor, veri modeli, yasal hamle üretimi, küp/maç akışı, fuzz, benchmark |
| §12–§18 | 2 | 221 elemanlı durum vektörü, normalizasyon, çapraz dil eşitliği |
| §19–§26 | 3 | Politika yönlendirmeli expectiminimax, ply semantiği, budama, cache |
| §27–§34 | 4 | ONNX köprüsü, ağ mimarisi, kova mekanizması, shard, eğitim hedefleri |
| §35–§37 | 4 | Self-play sürücüsü, Python eğitim laboratuvarı, Aşama C ölçümü |
| §38–§42 | 4 | Lig/model havuzu, `eval_bench`, ayar tablosu, Aşama D, gnubg ER |

Bu doküman, dört fazın (`Tavla_Motoru_Spesifikasyonu_Faz1_v4.md`,
`Tavla_Durum_Vektoru_Spesifikasyonu_Faz2_v4.md`, Faz 3 v7 ve Faz 4 v3) uygulanmış
mimarisini özetler. Belirsiz noktalarda alınan kararlar ve gerekçeleri `ASSUMPTIONS.md`
dosyasındadır; bu doküman yalnızca **ne** ve **neden** sorusuna cevap verir.

---

## 1. Katman ayrımı

```
TavlaAI_Project/
├── Backgammon.Core/          → Unity'den bağımsız, saf C# (netstandard2.1, C# 9)
│   ├── Backgammon.Core.asmdef        (Unity tarafı: noEngineReferences = true)
│   └── *.cs
├── Backgammon.Tests/         → NUnit test projesi (net10.0)
│   ├── Backgammon.Tests.asmdef       (Unity tarafı: Editor-only, test runner referanslı)
│   └── *.cs
├── tools/reference_gen.py    → Bağımsız Python referans üreteci (bkz. §9)
├── ASSUMPTIONS.md            → Belirsizlik/karar günlüğü
└── ARCHITECTURE.md           → bu dosya
```

**Kural:** `Backgammon.Core` hiçbir Unity tipine (`UnityEngine.*`, `MonoBehaviour`, `Vector3`,
`Random`) referans vermez. Bu, motorun hem Unity içinde hem de bağımsız bir sunucu/CLI
sürecinde (Faz 3/4 arama motoru) aynen kullanılabilmesini sağlar. `Backgammon.Core.asmdef`
içindeki `noEngineReferences: true` bunu Unity tarafında da zorunlu kılar.

`Backgammon.Core.csproj` bilinçli olarak muhafazakâr ayarlanmıştır:

| Ayar | Değer | Gerekçe |
|---|---|---|
| `TargetFramework` | `netstandard2.1` | Unity 2021.2+ ile uyumlu en geniş ortak payda |
| `LangVersion` | `9.0` | Unity'nin desteklediği C# sürümü |
| `Nullable` | `disable` | Unity derleyicisiyle uyum; null kontrolleri elle yapılır |
| `AllowUnsafeBlocks` | `false` | Spesifikasyon unsafe kod istemiyor; `Span`/`stackalloc` yeterli |
| `ImplicitUsings` | `disable` | Unity tarafında örtük `using` yok |

---

## 2. Veri modeli

### 2.1 `BackgammonState` — tek gerçek kaynak

`BackgammonState` bir `sealed class`'tır (struct değil): arama sırasında **kopyalanmaz**,
`ApplyStep`/`UndoStep` ile yerinde mutasyona uğratılır. Alanlar:

| Alan | Tip | Açıklama |
|---|---|---|
| `board` | `readonly sbyte[26]` | `[0]` Beyaz bar (≥0), `[1..24]` haneler, `[25]` Siyah bar (≤0) |
| `rolledDice` | `readonly byte[2]` | Atılan zarlar (duble ise iki slot aynı) |
| `remainingDice` | `readonly byte[4]` | Oynanmayan zarlar, **her zaman sıralı** |
| `remainingCount` | `int` | Oynanmayan zar sayısı (dublede 4'e kadar) |
| `whiteBorneOff` / `blackBorneOff` | `byte` | Toplanan taş sayısı |
| `turn` | `sbyte` | `+1` Beyaz, `-1` Siyah |
| `cubeValue`, `cubeOwner` | `int`, `sbyte` | Küp değeri (2'nin kuvveti) ve sahibi (`-1/0/+1`) |
| `matchLength`, `whiteScore`, `blackScore` | `int` | Maç bağlamı |
| `isCrawfordGame`, `crawfordPlayed`, `cubePassed` | `bool` | Crawford/red bayrakları |
| `phase` | `GamePhase` | Faz makinesi (§5) |
| `hash` | `ulong` | Zobrist anahtarı, **artımlı** güncellenir |

`sbyte` seçimi bilinçlidir: bir hanede en fazla 15 taş olabilir, yani `[-15, +15]` aralığı
`sbyte`'a sığar. 26 baytlık board tek bir cache satırına sığar; `AfterStateList`'te 26 baytlık
kopyalar `Array.Copy` ile tek hamlede taşınır.

### 2.2 `MoveStep` / `MoveSequence` — değer tipleri

`MoveStep` (`From`, `To`, `Die`, `Flags`) ve `MoveSequence` (`Count`, `S0..S3`) **struct**'tır ve
`readonly` alan taşımaz; böylece `MoveList` içinde bitişik dizide durur ve kopyalama maliyeti
yoktur. `MoveSequence.MaxSteps = 4` sabittir (duble üst sınırı), dolayısıyla dizi tahsisi
gerekmez.

`MoveFlags` bit alanıdır: `Hit = 1`, `BearOff = 2`, `FromBar = 4`. `BearOff` ve `Hit` asla
birlikte set edilmez (toplanan taş vurulamaz).

### 2.3 `MoveList` — önceden ayrılmış çıktı buffer'ı

`MoveList` sabit kapasiteli (`DefaultCapacity = 2048`) bir `MoveSequence[]` sarmalayıcısıdır.
`Add` kapasite aşılırsa **istisna atar** (sessiz veri kaybı yerine gürültülü hata). Üretici her
çağrıda yeni liste döndürmez; çağıran listeyi yeniden kullanır.

### 2.4 `AfterStateList` — SoA (Structure of Arrays)

Faz 2/3'ün arama katmanı, her yasal hamlenin **sonuç pozisyonunu** tek tek `BackgammonState`
kopyalayarak tutmak yerine düz dizilerde tutar:

```
Boards          : sbyte[Capacity * 26]   // tüm board'lar bitişik
WhiteBorneOff   : byte[Capacity]
BlackBorneOff   : byte[Capacity]
Hash            : ulong[Capacity]
Sequences       : MoveSequence[Capacity]
IsTerminal      : bool[Capacity]
ResultType      : byte[Capacity]         // 0 = değil, 1 = Single, 2 = Gammon, 3 = Backgammon
ResultPoints    : byte[Capacity]         // mars çarpanı; cubeValue HARİÇ
```

Neden SoA: (a) tek `Array.Copy` ile board kopyalanır, (b) arama katmanı yalnızca `Hash` ve
`ResultPoints` üzerinde tarama yaparken board verisine hiç dokunmaz (cache dostu), (c) `Swap(i, j)`
tüm alanları tutarlı biçimde takas eder (Faz 3'ün "en iyi N hamleyi öne al" optimizasyonu için).

`ResultPoints` **mars çarpanıdır** (1/2/3); `cubeValue` çarpımı çağıranın sorumluluğundadır
(Spesifikasyon 2.3b). Jacoby kuralı `EngineSettings.EnableJacoby && matchLength == 0 &&
cubeOwner == 0` iken uygulanır.

### 2.5 `StatePool`

`Rent()`/`Return()` ile `BackgammonState` geri dönüşümü. **Thread-safe değildir** — her thread
kendi havuzunu kullanır (Spesifikasyon 3'ün "paylaşımlı mutable veri yok" kuralı).

---

## 3. Sıfır-allocation stratejisi

Hot path'te (yasal hamle üretimi + afterstate üretimi) **hiçbir heap tahsisi yapılmaz**. Ölçüm:
`PerformanceTests.*_SteadyState_ZeroAllocation` → 50.000 çağrıda **0 byte**.

Bunu sağlayan mekanizmalar:

1. **Kopyalamasız DFS.** `ApplyStep` → özyineleme → `UndoStep`. State hiç kopyalanmaz.
2. **`[ThreadStatic]` scratch buffer'lar.** `LegalMoveGenerator` içinde:
   - `_stepBuf` — derinlik başına bir `MoveStep[24]` (bir zarın üretebileceği en fazla adım)
   - `_seqBuf` / `_seqHashBuf` — tek geçişli toplama buffer'ı (65536 kayıt)
   - `_dedupHash` / `_dedupIndex` / `_dedupGen` — açık adreslemeli tekilleştirme tablosu
   - `_scratchMoves` — `GenerateAfterStates`'in ara `MoveList`'i
3. **Nesil sayacı (generation counter) ile tablo temizliği.** Tekilleştirme tablosu her çağrıda
   `Array.Clear` ile sıfırlanmaz; `_gen` artırılır ve eski nesil kayıtlar "boş" sayılır. Nesil
   taşarsa (2³¹ çağrı) tablo bir kez gerçekten temizlenir.
4. **Önceden ayrılmış çıktı.** `MoveList` ve `AfterStateList` çağıran tarafından bir kez
   ayrılır, `Clear()` ile yeniden kullanılır.
5. **`in` parametreleri.** `MoveSequence`, `EngineSettings` gibi struct'lar `in` ile geçirilir.

---

## 4. Zobrist hash ve artımlı güncelleme

`Zobrist` sınıfı düz (`flat`) `ulong[]` tablolar kullanır; sabit tohum `0x9E3779B97F4A7C15UL`
ve SplitMix64 ile üretilir — yani tablolar **deterministiktir** ve süreçler arasında aynıdır
(Faz 3'ün cache'i diske yazılabilsin diye).

Hash kapsamı (Spesifikasyon 2.1):

| Dahil | Hariç |
|---|---|
| `board[0..25]` (barlar dahil) | `rolledDice`, `remainingDice`, `remainingCount` |
| `whiteBorneOff`, `blackBorneOff` | `phase` |
| `turn` | `matchLength`, skorlar, Crawford bayrakları, `cubePassed` |
| `cubeValue` (log2 indeksi), `cubeOwner` | |

`turn == -1` iken `TurnKey` XOR'lanır, `+1` iken hiçbir şey XOR'lanmaz — böylece `EndTurn`
**her zaman** `TurnKey` XOR'layabilir.

**Değişmez kural:** her mutasyondan sonra `state.hash == ComputeZobristHash(state)`.
Bu, `SanityCheck` maddesi 7 ile Debug'da her adımda doğrulanır ve testlerde
`AssertHashConsistent` yardımcısıyla ayrıca kontrol edilir.

`MirrorTo` hash'i **tam yeniden hesaplar** (artımlı değil) — hot path'te değildir ve
`dst.board[i] = -src.board[25 - i]` dönüşümü artımlı XOR ile ifade edilemez.

---

## 5. Faz makinesi

```
  ┌──────────────────────┐
  │ DetermineFirstPlayer │  RollOpening
  └──────────┬───────────┘
			 ▼
  ┌──────► PreRoll ◄──────────────────┐
  │   (küp teklifi serbest)           │
  │                                   │
  │ OfferDouble          EndTurn      │
  ▼                      (CanOffer)   │
CubeOffered ──Take──► WaitForRoll ────┤
  │                        │          │
  │ Pass                   │ RollDice │
  ▼                        ▼          │
GameOver                 Moving ──────┘
					(ApplyMove → GameOver olabilir)
```

- `phase = GameOver` geçişinin **tek yeri** `ApplyMove`'un sonudur (Spesifikasyon 4.6) — buna ek
  olarak küp reddi (`Pass`) doğrudan `GameOver` yapar ve `cubePassed = true` işaretler.
- `EndTurn`, `PassTurn` ve `LoadAfterState` **asla** `GameOver` yapmaz.
- `LoadAfterState` önkoşulu: `dst.turn` zaten hamleyi yapan oyuncudur; metot `turn`'ü değiştirmez.

---

## 6. Yasal hamle üretimi

`LegalMoveGenerator` iki genel API sunar:

```csharp
static void GenerateAllLegalMoves(BackgammonState s, MoveList output);
static void GenerateAfterStates(BackgammonState s, in EngineSettings es, AfterStateList output);
```

İkisi **aynı kümeyi ve aynı sırayı** üretir (Spesifikasyon 7); `GenerateAfterStates` pratikte
`GenerateAllLegalMoves`'un çıktısını adım adım uygulayıp `AfterStateList`'e yazar.

### 6.1 Algoritma — tek geçişli DFS + tekilleştirme

1. `remainingDice` üzerinde DFS; her düğümde `GenerateSteps` o zar için yasal adımları üretir.
2. DFS sırasında **en uzun** diziler `_seqBuf`'a toplanır. Daha derin bir dizi bulunursa buffer
   sıfırlanır (`count = 0`) — böylece sonuçta yalnızca maksimum uzunluktaki diziler kalır
   (Spesifikasyon 5.1 madde 1 ve 5.4).
3. Maksimum uzunluk belirlendikten sonra **büyük zar kuralı** uygulanır: yalnızca tek zar
   oynanabiliyorsa ve büyük zar oynanabiliyorsa, yalnızca büyük zarı kullanan diziler tutulur.
4. Kalan diziler **hash tabanlı** tekilleştirilir: aynı sonuç pozisyonuna götüren dizilerden
   yalnızca biri (kanonik olan) yazılır.
5. `_seqBuf` taşarsa (65536 kayıt) davranış birebir aynı kalmak üzere klasik iki geçişli yola
   (`Emit`) düşülür.

### 6.2 Kural uygulama noktaları

| Kural | Yer |
|---|---|
| Bar önceliği (barda taş varsa yalnızca giriş) | `GenerateSteps` başı |
| Bloke hane (`CanLand`) | `GenerateSteps` |
| Vurma (`IsBlot` → `MoveFlags.Hit`) | `GenerateSteps` |
| Toplama modu (`IsBearOffMode`) | `GenerateSteps`, her çağrıda yeniden hesaplanır |
| "Geride taş varken toplama yasağı" (`HasPieceFurtherBack`) | `GenerateSteps` |
| Maksimum zar kuralı | `Collect` (en uzun dizi filtresi) |
| Büyük zar kuralı | `ResolveBigDieRestriction` |
| Tekilleştirme | `Record` + `IsCanonicallyBefore` |

`IsBearOffMode` her `GenerateSteps` çağrısında yeniden hesaplanır (karar C-05): toplama modu bir
hamle içinde **açılabilir** (son ev dışı taş eve girince) veya **kapanabilir** (taş vurulup bara
gidince), dolayısıyla düğüm başında bir kez hesaplanması yanlış olur.

### 6.3 Determinizm

Aynı girdi (board + zar + turn) her zaman **aynı sırada** aynı çıktıyı üretir:

- `remainingDice` sıralı tutulur, DFS bu sırayla gezer.
- Tekilleştirmede aynı hash'e düşen dizilerden kanonik olanı `(From, To, Die)` sözlük sırasına
  göre seçilir (`IsCanonicallyBefore`).
- Hiçbir yerde `Dictionary`, `HashSet` veya `object.GetHashCode()` kullanılmaz (bunların
  enumerasyon sırası çalıştırmalar arasında değişebilir).

---

## 7. Rastgelelik

`IRandom` arayüzü (`NextUInt()`, `RollDie()`) iki uygulama ile gelir:

| Sınıf | Kullanım | Özellik |
|---|---|---|
| `Xoshiro256StarStar` | Arama, fuzz, tekrar üretilebilir simülasyon | `ulong` tohum, SplitMix64 ile başlatma, reddetme örneklemesi ile tarafsız `RollDie` |
| `CryptoRandom` | Gerçek oyun zarı | 256 baytlık tamponlu `RandomNumberGenerator`, `IDisposable` |

`RollDie()` **reddetme örneklemesi** kullanır (`NextUInt() % 6` değil): modulo yanlılığı
deterministik simülasyonlarda ölçülebilir sapma yaratır.

---

## 8. Test stratejisi

| Dosya | Kapsam |
|---|---|
| `BackgammonStateTests`, `MoveStructureTests`, `CoordinateTests` | Veri yapıları, koordinat yardımcıları |
| `ZobristTests` | Hash tanımı, `MirrorTo` simetrisi, artımlı = tam |
| `SanityCheckTests` | `SanityCheck` maddelerinin gerçekten yakaladığı |
| `EngineFlowTests` | `ApplyStep`/`UndoStep`, `ApplyMove`/`UndoMove`, `SetDice`, `LoadAfterState`, `EndTurn` |
| `LegalMoveGeneratorTests` | Elle yazılmış uç durumlar (bar, bloke, maksimum zar, büyük zar, duble 4/3/2/1, toplama, toplama modunun açılması/kapanması, Beyaz **ve** Siyah) + **brute-force referans karşılaştırması** (1000+ rastgele pozisyon) + simetri |
| `CubeAndMatchTests` | Küp, Crawford, Jacoby, mars, maç akışı |
| `ReferenceComparisonTests` | **Bağımsız Python referansı** ile 57 pozisyon / 927 sonuç pozisyonu |
| `FuzzTests` | Seed'li oyun fuzz'ı (varsayılan 2.000, `[Explicit]` 1.000.000) + maç akışı fuzz'ı |
| `PerformanceTests` | Hız, allocation, çok çekirdekli ölçeklenme |

**Bağımsız doğrulama katmanı.** `LegalMoveGenerator` iki ayrı bağımsız kaynakla karşılaştırılır:

1. `LegalMoveGeneratorTests` içindeki **brute-force referans üreteci** — aynı projede ama
   tamamen farklı bir algoritma (dizi listesi + sonuç pozisyonu kümesi, tekilleştirme tablosu yok).
2. `tools/reference_gen.py` — **farklı dilde** (Python) bağımsız uygulama; çıktısı
   `ReferenceData/reference_positions.json` olarak sabitlenmiştir.

---

## 9. Spesifikasyon Bölüm 7 kontrol listesi

| Gereksinim | Durum | Yer |
|---|---|---|
| `SetDice(state, d1, d2)`: RNG'siz, `phase = Moving`, dublede 4 zar, sıralı | ✅ | `BackgammonEngine.SetDice` |
| `AfterStateList` (SoA) tüm alanlar + `Swap` + `AddPass` | ✅ | `AfterStateList.cs` |
| `GenerateAfterStates` ile `GenerateAllLegalMoves` aynı küme/sıra | ✅ | `LegalMoveGenerator.cs`, test: `AfterStateListTests` |
| Afterstate hash'i `turn` ve küp bilgisini içerir, zar içermez | ✅ | `Zobrist.cs`, test: `ZobristTests` |
| `LoadAfterState` + `EndTurn` | ✅ | `BackgammonEngine.cs` |
| `IsGameOver(state, out GameResult)`, Jacoby uyumlu, `Points` cubeValue hariç | ✅ | `BackgammonEngine.IsGameOver` |
| `MirrorTo`, `CopyFrom`, `ComputeZobristHash` | ✅ | `BackgammonEngine.cs` |
| `DistanceToOff`, `IsHome`, `BarIndex` herkese açık | ✅ | `BackgammonEngine.cs` |
| `state.hash` her mutasyondan sonra `ComputeZobristHash` ile eşit | ✅ | `SanityCheck` madde 7 + testler |
| `ApplyStep`/`UndoStep` tam sözde kod uyumu | ✅ | `BackgammonEngine.cs` |
| `AfterStateList.ResultPoints` Jacoby uygulanmış, `cubeValue` hariç | ✅ | `LegalMoveGenerator.GenerateAfterStates` |

---

## 10. Ölçülen performans (Release, tek çekirdek)

| Ölçüm | Spesifikasyon hedefi | Ölçülen |
|---|---|---|
| `GenerateAllLegalMoves` (orta oyun, 21 hamle) | ≥ 300.000 çağrı/sn | **~480.000 çağrı/sn** (≈ 2,1 µs) |
| `GenerateAfterStates` (orta oyun, 21 afterstate) | ≥ 300.000 çağrı/sn | **~340.000 çağrı/sn** (≈ 2,9 µs) |
| Rastgele oyun hızı | ≥ 5.000 oyun/sn/çekirdek | **~1.700 oyun/sn/çekirdek** (revize: 1.000, bkz. E-03) |
| Rastgele oyun hızı (12 thread) | — | **~9.200 oyun/sn** toplam |
| Steady-state allocation | 0 byte | **0 byte** / 50.000 çağrı |

Hedef revizyonlarının gerekçesi `ASSUMPTIONS.md` E-02 ve E-03'te.

---

## 11. Faz 2-4 için notlar

- **Faz 2 (değerlendirme):** `AfterStateList` doğrudan tüketilebilir; `Hash` alanı cache
  anahtarıdır, `ResultPoints` terminal kayıtlarda nihai skoru verir.
- **Faz 3 (arama):** `StatePool` + `LoadAfterState` + `EndTurn` üçlüsü, ağaç düğümlerini
  kopyalamadan ilerletmeyi sağlar. `MirrorTo` ile "sıradaki oyuncu hep +1" perspektifi elde
  edilir; bu, aynı pozisyonun iki perspektifte iki kez değerlendirilmesini önler.
- **Faz 4 (paralel):** Paylaşımlı mutable veri yoktur; her thread kendi `BackgammonState`,
  `MoveList`, `AfterStateList` ve `IRandom` örneğini kullanır. `[ThreadStatic]` scratch
  buffer'lar bunu otomatik olarak sağlar.

---

# Tavla Motoru — Faz 2 (Durum Vektörü) Mimari Özeti

Faz 2, Faz 1 motorunun ürettiği `AfterStateList` kayıtlarını **221 nöronluk sabit boyutlu
bir `float` vektörüne** dönüştürür. Ağ mimarisi, eğitim ve arama bu fazın kapsamı dışındadır
(spesifikasyon Bölüm 7).

## 12. Katman ve dosya yerleşimi

| Dosya | Sorumluluk |
|---|---|
| `Backgammon.Core/VectorLayout.cs` | 221 nöronun **tüm** indeks sabitleri; `ActivePointIndex(j,k)`, `OppPointIndex(j,k)` |
| `Backgammon.Core/VectorizerScalars.cs` | `readonly struct` — 6 skaler alan + `From(state)` |
| `Backgammon.Core/BackgammonVectorizer.cs` | `Vectorize` (2 aşırı yükleme), `VectorizeBatch`, yardımcı fonksiyonlar, doğrulama |
| `Backgammon.Tests/VectorTestSupport.cs` | Test yardımcıları (pozisyon kurma, çözme, bit karşılaştırma) |
| `Backgammon.Tests/VectorGoldenData.cs` | Altın JSON şeması + üretim yardımcısı |
| `Backgammon.Tests/VectorizerTests.cs` | Bölüm 5'in 12 test grubu (22 test) |
| `Backgammon.Tests/ReferenceData/vector_golden.json` | 500 kayıtlık çapraz dil altın dosyası |
| `tools/vector_verify.py` | **Bağımsız** Python (numpy `float32`) doğrulayıcı |

`BackgammonVectorizer` **statiktir** ve **durum tutmaz**; `BackgammonState`'i değiştirmez,
`ComputeZobristHash` çağırmaz (spesifikasyon Bölüm 6, E4).

## 13. Vektör haritası (221 nöron)

```
  0 ..  95   Aktif oyuncu hane bloğu      (24 hane x 4 nöron)
 96 .. 191   Rakip hane bloğu             (24 hane x 4 nöron)
192          ActiveBar      = aktifBar / 2
193          OppBar         = rakipBar / 2
194          ActiveOff      = aktifToplanan / 15
195          OppOff         = rakipToplanan / 15
196          CubeOwner      = cubeOwner * perspective
197          CubeValue      = min(log2(cubeValue) / 6, 1)
198          IsMoneyGame    = (matchLength == 0)
199          IsCrawford     = isCrawfordGame
200          ActivePip      = aktifPip / 167
201          OppPip         = rakipPip / 167
202          ActiveEscaped  = aktifKaçak / 15
203          OppEscaped     = rakipKaçak / 15
204          IsContact      = (aktifMaxJ > jOppMin)
205 .. 212   ActiveAway[0..7]  one-hot
213 .. 220   OppAway[0..7]     one-hot
```

### 13.1 Hane bloğu (4 nöron)

`j = DistanceToOff(point, perspective)` (1 = toplamaya en yakın, 24 = en uzak),
`k = 0..3`, indeks `blockOffset + 4*(j-1) + k`:

| `k` | Ad | Değer |
|---|---|---|
| 0 | `Blot` | `N == 1` |
| 1 | `Gate` | `N >= 2` |
| 2 | `ThreePlus` | `N >= 3` |
| 3 | `Density` | `N > 3 ? (N-3)/2f : 0` |

**Kritik:** rakip bloğu da **aynı `j` çerçevesini** kullanır — rakip kendi çerçevesine
çevrilmez (spesifikasyon Bölüm 1.2). Bu sayede `Vectorize(s, -p)` çağrısı aktif/rakip
bloklarını yer değiştirir ve hane sırasını tersine çevirir (Bölüm 5 madde 3).

Bar taşları hane bloklarına **girmez**; yalnızca `ActiveBar`/`OppBar` nöronlarında görünür.

### 13.2 Yardımcı tanımlar (Bölüm 3)

| Fonksiyon | Tanım |
|---|---|
| `CalculatePipCount` | `Σ n·DistanceToOff(p, player)` (p = 1..24) + `bar·25`. Başlangıç 167, en fazla 375 |
| `jOppMin` | Rakip barda taş varsa `0`; tahtada taşı yoksa `+∞`; aksi halde `min DistanceToOff(p, perspective)` |
| `aktifMaxJ` | Aktif barda taş varsa `25`; tahtada taşı yoksa `0`; aksi halde `max j` |
| `GetEscapedCheckersCount` | `j < jOppMin` olan tahtadaki taşlar (bar ve toplanmış sayılmaz) |
| `IsContact` | `aktifMaxJ > jOppMin` — perspektiften bağımsız, simetrik |

## 14. Normalizasyon ve bit-düzeyi sözleşmesi

* Tüm aritmetik **`float` (float32)** ve **tek bölme** ile yapılır: `pip / 167f`,
  `bar / 2f`, `escaped / 15f`, `log2 / 6f`. `* (1f/167f)` **kullanılmaz** — float32'de
  yuvarlama farklı olur ve C#/Python bit eşitliği bozulur (spesifikasyon Bölüm 1.3).
* Bilinçli doygunluk yalnızca iki yerde: `CubeValue` (`min(.,1)`) ve away one-hot kovalama.
* `Math.Log2` / `BitOperations.Log2` **kullanılmaz**; `log2` tamsayı bit-kaydırma döngüsüyle
  hesaplanır (F2-15). Böylece 2'nin kuvveti olmayan küp değerleri de deterministiktir.
* `Vectorize` **ilk 221 elemanın tamamını** yazar (kirli buffer'a güvenilmez) ve 221'in
  ötesine **dokunmaz** (Bölüm 5 madde 6).

## 15. Terminal ve maç-bitişi reddi (Bölüm 4.1)

`Vectorize`, `Vectorize(board, ...)` ve `VectorizeBatch` şu durumlarda `ArgumentException`
fırlatır:

1. `borneOff == 15` (oyun bitmiş),
2. `matchLength > 0 && away <= 0` (maç bitmiş),
3. `VectorizeBatch` için ayrıca `list.IsTerminal[i] == true`.

`Debug.Assert(false)` **kullanılmaz** — VS test host'u `Debug.Fail`'i `DebugAssertException`'a
çevirip `ArgumentException`'dan önce attığı için sözleşmeyi bozar (F2-10).

## 16. Çapraz dil eşitliği

`ReferenceData/vector_golden.json` şeması (spesifikasyon Bölüm 5 madde 11):

```json
{
  "featureVersion": 1,
  "vectorSize": 221,
  "generatedBy": "Faz 2 v4 test suite",
  "records": [
    { "board": [26 int], "whiteBorneOff": int, "blackBorneOff": int,
      "cubeValue": int, "cubeOwner": int, "matchLength": int,
      "whiteScore": int, "blackScore": int, "isCrawfordGame": bool,
      "perspective": int, "vectorHex": "221 uint32 hex, virgülle ayrılmış" }
  ]
}
```

* Üretim: `[Explicit]` test `GenerateCrossLanguageGolden` → `VectorGoldenData.Write`.
  500 kayıt, seed `0x2F2600D5EEDUL`.
* Doğrulama: `CrossLanguageGolden_FileMatches` (C# tarafı) + `tools/vector_verify.py`
  (bağımsız Python/numpy `float32` tarafı). Son ölçüm: **500 × 221 nöron birebir eşleşti**.
* `FeatureVersion` artırılmadan vektör düzeni **değiştirilemez**; altın dosya da yeniden
  üretilmelidir.

## 17. Ölçülen performans (Release, tek çekirdek)

| Ölçüm | Spesifikasyon hedefi | Ölçülen |
|---|---|---|
| `Vectorize` (state) | ≥ 2.000.000 çağrı/sn | **~3.650.000 çağrı/sn** (≈ 0,27 µs) |
| `VectorizeBatch` | raporla | **~3.100.000 kayıt/sn** |
| Steady-state allocation | 0 byte | **0 byte** / 10.000 çağrı (3 API) |

Çağrı başına iş yükü çok küçük olduğu için `PerformanceTests` iki testte **en iyi 3 turun**
hızını ölçer (`MeasureBestOf`); gerekçe `ASSUMPTIONS.md` F2-20.

## 18. Test durumu

> **Tarihsel kayıt.** Bu tablo Faz 2 tamamlandığındaki durumu gösterir. Güncel sayılar için
> `PHASES.md` §6 ve bu dosyanın §34'üne bakın.

| Derleme | Toplam | Geçti | Başarısız |
|---|---|---|---|
| Debug | 169 | **169** | 0 |
| Release | 194 | **194** | 0 |

Release'te 6 test eksik görünür: `[Conditional("DEBUG")]` işaretli `SanityCheck`/`DebugAssert`
çağrı yerleri Release'te derlenmez. Bu beklenen farktır (Faz 1'den beri aynı).

---

# Faz 3 — Politika Yönlendirmeli Expectiminimax Arama

## 19. Katman ve dosya yerleşimi

`Backgammon.Core\Search\` altında, Faz 1 ve Faz 2'ye **hiç dokunmadan**:

| Dosya | Sorumluluk |
|---|---|
| `IEvaluators.cs` | `IPositionEvaluator`, `IPolicyEvaluator`, `IPolicyValueEvaluator`, `ICombinedBatchEvaluator`, `ICubeEvaluator`/`NullCubeEvaluator`, `ICubePolicyEvaluator`/`NullCubePolicyEvaluator` |
| `RollSet.cs` | 21'lik normal zar kümesi (ağırlık toplamı 36) ve 15'lik açılış kümesi; `RemainingWeightAfter` Star1 için |
| `SearchSettings.cs` | `DepthPly`, aday kısıtları, budama/cache/politika anahtarları, `PolicyTemperature`; `Default` ve `Reference(depth)` |
| `SearchResult.cs` | `RootCandidate` (salt-okunur struct) ve `ref struct SearchResult` |
| `SearchWorkspace.cs` | Ply başına önceden ayrılmış state/liste/skor/sıra tamponları, kök tamponları, doğrudan eşlemeli eval cache |
| `BackgammonSearch.cs` | `Search`, `AnalyzePreRoll`, `SearchNode`, `ChanceNode` ve yardımcılar |

**Bağımlılık yönü:** `Search` → `LegalMoveGenerator` (Faz 1), `BackgammonEngine` (Faz 1),
`VectorizerScalars` (Faz 2). Faz 1/2, Faz 3'ü **bilmez**. Ağ (Faz 4) yalnızca arayüzleri uygular.

## 20. Değer sözleşmesi ve negamax

* Değer = **küpsüz (cubeless) para equity'si**, küp değeri 1'e normalize, aralık `[L, U] = [-3, +3]`.
* Her değer **hamleyi yapan** oyuncunun (mover) gözündendir. Çocuk düğümün değeri üst düğüme
  `-v` olarak döner (negamax). `turn` çevrildiği için perspektif otomatik döner.
* **Kırpma sahipliği:** değerlendirici `[-3,3]`'e kırpmaz, yalnızca `float.IsFinite` doğrular.
  Kırpma **aramanın** sorumluluğundadır (`ClampInPlace`). Bu ayrım, `ReferenceSearch` ile gerçek
  aramanın **aynı sayıda** kırpma uygulamasını garanti eder (Test 1).
* Terminal değer: `list.ResultPoints[i] / cubeValue` — `AfterStateList`'ten **doğrudan** okunur,
  değerlendiriciye hiç gidilmez.

## 21. Ply semantiği ve düğüm yerleşimi

`depthPly` = **chance (zar) katmanı** sayısı. `0` = afterstate'ler doğrudan değerlendirilir;
`1` = her aday için rakibin 21 zarı üzerinden ağırlıklı ortalama.

```
node = 2·(DepthPly − d)      max düğümü
node + 1                     o düğümün chance çalışma state'i
node + 2                     alt max düğümü
```

`MaxSupportedPly = 4` → `MaxNodes = 10`, en büyük indeks 8. Her düğümün **kendi**
`AfterStateList`'i, `staticScores`, `policyScores`, `candidateOrder`, `kinds` tamponu vardır;
üst düğümün listesi alt düğüm tarafından bozulmaz (undo yerine ply başına kopya).

Alt düğüme geçiş sırası **sabittir** (Faz 1 v4 §4.5 önkoşulu):

```
dst.CopyFrom(parent) → LoadAfterState(dst, list, i) → EndTurn(dst) → SetDice(dst, d1, d2)
```

## 22. Aday üretimi, bölümleme ve sıralama

1. `LegalMoveGenerator.GenerateAfterStates(s, es, list)` — Faz 1 ile **aynı** küme ve sıra.
   Liste boşsa `list.AddPass(s)` (pas afterstate'i; hash `s.hash` ile **aynıdır**).
2. **Terminal bölümleme (zorunlu):** `PartitionNonTerminal` kararlı `Swap` ile
   terminal-olmayanları başa taşır. `VectorizeBatch` terminal kayıt görünce
   `ArgumentException` attığı için bölümleme **kod düzeyinde zorlanır**.
3. **Politika yolu** (`UsePolicyOrdering && policy != null && nonTerminal > 1`):
   `ScoreBatch` → negatifler 0'a kırpılır (**yeniden normalize edilmez**, softmax ağın işi).
   Terminal-olmayanlar önceliğe göre azalan (kararlı), terminal adaylar **sonda**
   (`ResultPoints` azalan).
4. **Statik yol:** `EvaluateBatch` → terminal adaylar **başta** (`ResultPoints` azalan),
   terminal-olmayanlar statik skora göre azalan.
5. Sıralama **indeks dizisi üzerinde insertion sort** (kararlı, allocation'sız).
6. `MaxCandidatesRoot/Inner > 0` ise politika sırasına göre ilk `K` aday derin aranır;
   kalanlar `Kind = 2` olur, **`best` karşılaştırmasına girmez**. Kökte `Score` = statik `Eval0`,
   `PolicyTarget = 0`. İç düğümlerde tamamen atlanır (statik çağrı bile yapılmaz).

`ICombinedBatchEvaluator` çağrı noktaları **sabittir** (spec §3.3 adım 5): kökte
`MaxCandidatesRoot > 0` iken `EvaluateAndScoreBatch`; yapraklarda yalnızca `EvaluateBatch`;
iç max düğümlerinde yalnızca `ScoreBatch`. Tip kontrolü **arama başında bir kez** yapılır.

## 23. Budama

### 23.1 Alfa-beta (fail-soft)

`UseAlphaBeta = true` iken her aday `(max(best, α), β)` penceresiyle aranır; `best >= β` olunca
döngü kırılır. Kökte **erken kesme yapılmaz** (`RootCandidates` tüm adaylar için dolu kalmalı);
pencere yine daraltılır. `ExactRootScores = true` iken kökte her aday `(L, U)` ile aranır ve
kesme yapılmaz — politika hedefi için **kesin** `Q` gerekir.

### 23.2 Star1 (chance düğümü budaması)

`q_r ∈ [L, U]` olduğu için kalan zarların katkısı `[R·L, R·U]` aralığındadır. `S` = o ana kadarki
ağırlıklı toplam, `w` = zarın ağırlığı, `R = RemainingWeightAfter[r]`:

```
A = (36α − S − R·U) / w        B = (36β − S − R·L) / w
A >= U  →  (S + (w+R)·U) / 36
B <= L  →  (S + (w+R)·L) / 36
α_c = −min(B, U)               β_c = −max(A, L)
q <= A  →  (S + w·q + R·U) / 36
q >= B  →  (S + w·q + R·L) / 36
```

`UseStar1 = false` iken çocuklara tam pencere verilir ve 21 zarın tamamı işlenir.

## 24. Kök politika hedefi (Faz 4 eğitimi için)

`ExactRootScores = true` iken `RootPolicyTarget` doldurulur: `π(a) = softmax(Q(a)/τ)`, yalnızca
`Kind ∈ {0, 1}` adaylar için; `Kind = 2` → `0`. Sayısal kararlılık için `max(Q)` çıkarılır.
`τ <= 0` → `ArgumentException`. `ExactRootScores = false` iken `RootPolicyTarget.Length == 0`
(boş span, `null` değil). Hiç yasal hamle yoksa `IsPass = true` ve hedef boştur.

**Terminal adaylar (`Kind = 0`) softmax'a girer** (`PolicyTarget > 0`), ancak Faz 4 politika
cross-entropy'sinde **hariç tutulur**: politika ağı terminal adaylar için hiç çağrılmaz, ağın
çıktısı tanımsızdır. `Kind = 2` adaylar da hariç tutulur (aranmadılar).

## 25. Eval cache

* Doğrudan eşlemeli, "her zaman değiştir", `2^cacheBits` giriş (varsayılan `2^20`).
* Anahtar: afterstate Zobrist hash'i `^ depth` (+ ayar imzası). Değer: **yalnızca kesin** `Q`.
  Budanmış (sınır) değerler asla yazılmaz.
* `EnsureCacheConsistent(evaluator.Version, SettingsSignature(ss))` yalnızca **değeri** etkileyen
  değişimde cache'i temizler. `SettingsSignature = MaxCandidatesInner·2 | (UsePolicyOrdering ? 1 : 0)`.
* **Politika `Version`'ı cache anahtarına girmez ve cache'i temizlemez** (politika yalnızca sırayı
  etkiler, `Q`'yu etkilemez).
* `Search`/`AnalyzePreRoll` başında `BeginSearch()` çağrılır: istatistikleri ve kök tamponlarını
  sıfırlar, **cache'i korur**. `Reset()` ise cache'i **kesinlikle** temizler (model yeniden
  yükleme sonrası zorunlu — Test 17).

## 26. Determinizm

* Aynı `(state, ayarlar, değerlendirici, politika)` → **aynı sonuç** (tekrar, farklı thread,
  farklı workspace).
* Aday sırası, tie-break (eşitlikte düşük indeks) ve zar sırası sabittir.
* Cache açık/kapalı ve `UsePolicyOrdering` açık/kapalı **değeri değiştirmez**; yalnızca hızı
  değiştirir. Arama içinde RNG kullanılmaz.
---

# Faz 4 — Sinir Ağı, ONNX Köprüsü, Self-Play ve Eğitim Laboratuvarı

## 27. Katman haritası

```
┌──────────────────────────────────────────────────────────────────────┐
│  ml/  (Python, PyTorch)                                              │
│  model.py  export_onnx.py  shards.py  td_lambda.py  losses.py        │
│  gen_golden_outputs.py  gen_test_models.py  tests/                   │
└───────────────┬──────────────────────────────────────────────────────┘
                │  model_v1.onnx + metadata + parity.json
                ▼
┌──────────────────────────────────────────────────────────────────────┐
│  Backgammon.Inference  (netstandard2.1, ORT 1.23.2)                  │
│  OnnxEvaluatorOptions  OnnxModelHandle  OnnxPolicyValueEvaluator     │
└───────────────┬──────────────────────────────────────────────────────┘
                │  IPositionEvaluator + IPolicyEvaluator + ICombinedBatchEvaluator
                ▼
┌──────────────────────────────────────────────────────────────────────┐
│  Backgammon.Core  (Faz 1–3)                                          │
│  BackgammonSearch  SearchWorkspace  BackgammonVectorizer             │
└───────────────┬──────────────────────────────────────────────────────┘
                │
                ▼
┌──────────────────────────────────────────────────────────────────────┐
│  Backgammon.SelfPlay  (net10.0 Exe)                                  │
│  ShardFormat  ShardModel  ShardWriter  ShardReader  Program          │
└───────────────┬──────────────────────────────────────────────────────┘
                │  *.bgsp / *.bgsp.gz
                ▼
        ml/shards.py  →  replay.py  →  train.py
```

`Backgammon.Core` **hiçbir** ONNX/PyTorch bağımlılığı taşımaz; ağ erişimi tamamen
`Backgammon.Inference` içindedir. Bu, Faz 1'den beri korunan "motor Unity-bağımsız ve
sıfır-tahsis" ilkesinin devamıdır.

## 28. Ağ mimarisi ve ONNX sözleşmesi

* Gövde: `Linear(221,128) → GELU → Linear(128,64) → GELU`.
* `value_head = Linear(64,1)`, **bias sıfır, lineer** (kırpma yok).
* `policy_head = Linear(64,1)` — aday başına **tek logit**; **ağ içinde softmax yok**.
* Girdi `features` `[B,221]` float32; çıktılar `value` `[B,1]`, `policy_logit` `[B,1]`.
* **Batch ekseni üç tensörde de dinamik olmak zorundadır.**
* `opset_version = 15`.
* Metadata: `feature_version`, `vector_size`, `model_version`, `arch`, `trained_by`.

Grup softmax'ı iki yerde uygulanır ve **ikisi de aynı sonucu vermelidir**:
`OnnxPolicyValueEvaluator.ScoreBatch` (C#, çıkarım) ve `ml/losses.py` (Python, eğitim).
`ml/tests/test_tau_crosscheck.py` bu iki uygulamayı aynı `Q`/`τ` üzerinde karşılaştırır.

## 29. Değerlendirici: kova (bucket) mekanizması

* Kovalar `1, 2, 4, 8, …, MaxBatch` (ikinin kuvvetleri, `MaxBatch = 2048`).
* Girdi tamponu kovaya göre **sıfırla doldurulur**; ORT'a kova boyutu bildirilir; yalnızca
  ilk `count` satır kullanılır. Sıfır dolgu çıktıyı etkilemez çünkü satırlar bağımsızdır.
* `OrtValue.CreateTensorValueFromMemory(OrtMemoryInfo, Memory<T>, long[] shape)` +
  `OrtIoBinding` yolu kullanılır. Binding'ler ve tamponlar **kurucuda bir kez** ayrılır.
* Ölçüm: **tüm kovalarda 0 bayt/çağrı** (bkz. `ASSUMPTIONS.md` F4-13). Varsayılan
  `session.Run(NamedOnnxValue)` yolu 1 401–1 472 bayt/çağrı tahsis eder.
* Sabit maliyet ~12 µs; 2048 kovada ~1,83 ms (≈547 çağrı/s).

### 29.1 Aşama B: nihai uygulama ayrıntıları

* **Kova tablosu:** `MaxBatch` ikinin kuvvetine yuvarlanır (`log2` + 1 kova). Her kova için
  `float[] Input` (`size * 221`), `float[] ValueOut` (`size`), `float[] PolicyOut` (`size`),
  üç `OrtValue` ve bir `OrtIoBinding` **yapıcıda** ayrılır.
* **`GC.AllocateArray` yok:** `netstandard2.1` hedefinde mevcut değil (CS0117). Düz dizi
  kullanılır; ORT `Memory<T>`'yi `OrtValue` ömrü boyunca sabitler → çağrı başına tahsis 0.
* **Dolgu temizliği:** `Bucket.DirtyRows` izlenir; önceki çağrı daha büyük `count`
  kullandıysa kuyruk `Array.Clear` ile sıfırlanır.
* **Tek çalıştırma:** `SynchronizeBoundInputs` → `RunWithBinding` → `SynchronizeBoundOutputs`.
  Her çağrıda **her iki** çıktı da hesaplanır; yalnızca istenen doldurulur.
* **CUDA'da girdi yeniden baglanir:** `OrtIoBinding.BindInput` CPU->cihaz kopyasini bind
  aninda yaptigi icin, CUDA oturumlarinda tampon doldurulduktan sonra
  `ClearBoundInputs()` + `BindInput()` cagrilir (bkz. 29.3). CPU EP'de atlanir.
* **Parçalama:** `count > MaxBatch` → `MaxBatch`'lik parçalar. Değerler doğrudan yazılır;
  politika logitleri `_logits` tamponunda toplanıp softmax **tüm `count` üzerinde bir kez**
  uygulanır (grup softmax parçalanamaz). `_logits` yalnızca bu yolda ve yalnızca büyüdüğünde
  ayrılır.
* **`SetModel`:** yeni oturum → **kova tablosu yeniden kurulur** (eski bağlamalar/tanıtacılar
  `Dispose`). Bu yüzden yalnızca boştayken çağrılabilir.
* **`Dispose`:** tüm `OrtValue`/`OrtIoBinding`/`RunOptions` serbest bırakılır; idempotent.

### 29.2 Ölçüm (spec v3 §4.6)

`ml/artifacts/inference_benchmark.txt` (`InferenceBenchmark`, `[Explicit]`).
ORT 1.23.2, `IntraOpThreads = 1`, `InterOpThreads = 1`, `use_tf32 = 0`,
12 mantıksal çekirdek, **NVIDIA GeForce GTX 1650 (4 GB, sürücü 580.88)**:

| Kova | CPU µs | CPU poz/s | CUDA µs | CUDA poz/s | Kazanan |
|---|---|---|---|---|---|
| 1 | 13,79 | 72 516 | 194,62 | 5 138 | CPU (14×) |
| 8 | 20,03 | 399 421 | 185,67 | 43 088 | CPU (9×) |
| 32 | 61,68 | 518 811 | 219,45 | 145 819 | CPU (3,6×) |
| 128 | 176,72 | 724 302 | 295,30 | 433 457 | CPU (1,7×) |
| 512 | 727,05 | 704 219 | 573,57 | 892 652 | **CUDA (1,3×)** |
| 2048 | 2 820,78 | 726 041 | 1 650,01 | 1 241 204 | **CUDA (1,7×)** |

**Kesişme noktası kova 128 ile 512 arasındadır.** CUDA EP'nin sabit çekirdek başlatma
gecikmesi ~180 µs olduğundan küçük batch'lerde CPU belirgin şekilde öndedir; CPU EP ise
128 ve üzerinde ~725 000 pozisyon/s'de doyuma ulaşır (tek çekirdek).

**CPU↔CUDA çıktı paritesi** (tolerans 1e-4; `InferenceBenchmark` bunu doğrular):

| Kova | max abs Δvalue | max abs Δpriority |
|---|---|---|
| 1 | 5,588E-009 | 0,000E+000 |
| 8 | 1,118E-008 | 1,490E-008 |
| 32 | 1,863E-008 | 1,863E-009 |
| 128 | 2,235E-008 | 9,313E-010 |
| 512 | 2,980E-008 | 2,328E-010 |
| 2048 | 2,980E-008 | 5,821E-011 |

**Karar kuralı:** self-play tek süreçte küçük/orta batch (≤ 2048, tipik olarak ≤ 128) ile
çalışır → **CPU EP yeterlidir ve daha hızlıdır**; `OnnxEvaluatorOptions.UseCuda = false`
doğru varsayılandır. GPU yalnızca çok oyunculu toplu çıkarım sunucusunda anlamlı olur ve
kapsam dışıdır (spec v3 §10).

### 29.3 CUDA EP kurulumu ve `BindInput` tuzağı

Ayrı bir CUDA/cuDNN kurulumu **gerekmedi**: `torch 2.5.1+cu121`, ORT 1.23.2'nin istediği
cuDNN 9 ve CUDA 12 DLL'lerini `%APPDATA%\Python\Python310\site-packages\torch\lib`
altında barındırır. Bu dizin `PATH`'e eklendiğinde CUDA EP yüklenir. Makinedeki
`cudnn64_8.dll` çok eskidir. ORT paketi `Backgammon.Inference.csproj` içindeki
`$(OnnxRuntimePackage)` özelliğiyle değiştirilir
(`-p:OnnxRuntimePackage=Microsoft.ML.OnnxRuntime.Gpu`).

**Kritik:** `OrtIoBinding.BindInput`, girdi `OrtValue`'su CPU belleğindeyken ve oturumun
cihazı CUDA iken **CPU→cihaz kopyasını bind anında** yapar; `SynchronizeBoundInputs()`
bunu tekrarlamaz. Bu yüzden yapıcıda bir kez bağlanan girdi, sonradan `VectorizeBatch` ile
doldurulduğunda cihaz **sıfır** görür (çıktı tam olarak `model(0)` değerine eşit olur).
Çözüm: CUDA oturumlarında girdi, tampon doldurulduktan **sonra** her çağrıda
`ClearBoundInputs()` + `BindInput()` ile yeniden bağlanır. CPU EP'de kopya olmadığı için
yeniden bağlama yapılmaz. Yeniden bağlama yönetilen tahsis yapmaz → 0 bayt/çağrı korunur.
`OnnxModelHandle.UsesCuda` bu dalı yönetir.

## 30. Değerlendirici sözleşmesi

| Yön | Kural |
|-----|-------|
| Kırpma | **Değerlendirici kırpmaz.** Yalnızca `float.IsFinite` savunma kontrolü; sonlu değilse `InvalidOperationException`. Kırpma `BackgammonSearch.ClampInPlace`'e aittir. |
| `offset` | **Her zaman 0.** `VectorizeBatch` offset kabul etmez; `offset != 0` → `ArgumentException`. |
| Terminal kayıt | `EvaluateBatch`/`ScoreBatch` aralığında terminal kayıt varsa `ArgumentException` (arama terminal-olmayanları öne taşımak zorundadır). |
| `ScoreBatch` normalizasyonu | Çıktı **grup softmax**'tır: `count` aday üzerinde toplam 1. `count == 0` → no-op. `count == 1` → `1.0`. |
| `Version` | Tek özellik = `model.ModelVersion`; hem değer hem politika sürümü. |
| `SetModel` | Yalnızca boştayken; yeni sürüm **büyük** olmalı; sonrasında çağıran `SearchWorkspace.Reset()` çağırmalı. |
| İş parçacığı | `OnnxModelHandle` paylaşılabilir; `OnnxPolicyValueEvaluator` **paylaşılamaz** (binding durumu var). |

### 30.1 Sonluluk ihlali

Model `NaN`/`Inf` üretirse `ArgumentException`. `Debug.Assert` **kullanılmaz** (VS test ana
bilgisayarı `Debug.Fail`'i amaçlanan istisnadan önce yansıtır). Kırpma yapılmaz.

### 30.2 Faz 3 v7 entegrasyon sonucu (spec v3 §8 Test 16)

`Phase3IntegrationTests` gerçek `model_v1.onnx` ile koşar; referans araması
`Backgammon.Tests` kaynağından `<Compile Include=... Link=...>` ile paylaşılır.

| Faz 3 v7 testi | Sonuç |
|---|---|
| 1 — referans eşitliği (6 pozisyon × derinlik 0/1) | **max \|Δ\| = 0** |
| 8 — determinizm (tekrarlı arama) | birebir aynı |
| 12 — `EvaluateAndScoreBatch` = ayrı çağrılar | birebir aynı |
| 16 — `ICombinedBatchEvaluator` kökte (`MaxCandidatesRoot = 4`) | politika hedefi toplamı 1 |
| 17 — `SetModel` → `Version` artışı → `Reset()` cache temizliği | doğrulandı |

## 31. Faz 3 v7 uyumluluk raporu

Faz 4 değerlendiricisi Faz 3 v7 arama motoruna **hiçbir değişiklik yapılmadan** takılır.
Aşağıdaki maddeler Faz 3 v7 sözleşmesinin Faz 4 tarafından nasıl karşılandığını belgeler.

### 31.1 `ICombinedBatchEvaluator` çağrı noktaları
Faz 3 v7 §3.3/§4.1 gereği çağrı noktaları **sabittir** ve Faz 4 bunları değiştirmez:

| Konum | Çağrılan yöntem | Koşul |
|-------|-----------------|-------|
| Kök, aday değerlendirme | `EvaluateAndScoreBatch` | yalnızca `MaxCandidatesRoot > 0` |
| Yaprak (depth 0) | `EvaluateBatch` | her zaman (terminal-olmayanlar için) |
| İç maks düğüm | `ScoreBatch` | her zaman |

Tip kontrolü (`evaluator is ICombinedBatchEvaluator`) **arama başında bir kez** yapılır.
`ICombinedBatchEvaluator` bilinçli olarak `IPositionEvaluator`'dan **türetilmez**
(Faz 3 v7 Test 16f). `OnnxPolicyValueEvaluator` üç arayüzü de uygular; arama onu
`ICombinedBatchEvaluator` olarak gördüğünde tek ORT çağrısıyla hem değer hem logit üretir.

### 31.2 `offset` kısıtı
`VectorizeBatch` offset parametresi almaz. Bu yüzden `EvaluateBatch(list, offset, count, …)`
`offset != 0` durumunda `ArgumentException` fırlatır. Arama, terminal-olmayanları listenin
**başına** taşıdığı için (`PartitionNonTerminal` + `Swap`) her zaman `offset = 0` kullanır.
Bu kısıt `Test08d_NonZeroOffsetThrows` ile doğrulanır.

### 31.3 Kırpma sahipliği
Faz 3 v7 §3.4: "değerlendiriciler `[-3,3]` aralığına kırpmaz; kırpma aramanın işidir."
Faz 4 ağı lineer değer başlığı kullanır ve **kırpma yapmaz**; yalnızca `IsFinite` kontrolü
vardır. `Test11b_ValuesAreFiniteAndUnclipped` hem sonluluğu hem de grafikte `Clip` düğümü
**bulunmadığını** doğrular. `ReferenceSearch` de aynı kurala uyar (kırpma tam olarak bir kez,
yaprak `EvaluateBatch` sonucunda).

### 31.4 `Reset()` ve cache temizliği
Faz 3 v7 §3.5 / Test 17: değer `Version` değişimi cache'i geçersiz kılar; `Reset()` cache'i
**kesinlikle** temizler; `BeginSearch()` **temizlemez** (yalnızca istatistik ve kök
tamponlarını sıfırlar). Faz 4'te model değişimi `SetModel` ile yapılır ve
`OnnxPolicyValueEvaluator.Version` yeni `ModelVersion`'ı döndürür; `Search` bir sonraki
çağrıda `EnsureCacheConsistent` üzerinden cache'i temizler. Ek olarak `SetModel` sonrası
`Reset()` çağrısı **çağıranın sorumluluğundadır** (F4-15) ve
`Test15f_SetModelThenWorkspaceResetClearsCache` bunu doğrular.

### 31.5 Determinizm
Aynı `(state, ayarlar, model)` → aynı sonuç. `IntraOpThreads = 1`, `DisableTf32 = true`,
sabit kova boyutu ve sıfır dolgu bunu garanti eder. `Test13`, `Test13b`, `Test13c` ve
`Test14b` sırasıyla tek oturum, farklı oturum, farklı parti bileşimi ve paralel arama
determinizmini doğrular.

## 32. Shard biçimi (v1)

Ayrıntılı belge: `SHARD_FORMAT.md`. Özet:

* 32 baytlık başlık: `"BGSP"`, `formatVersion = 1`, `featureVersion`, `vectorSize = 221`,
  `modelVersion`, `logTopCandidates`, `flags`, `reserved`.
* Oyun kaydı: `gameId`, `learnerSide`, `flags` (bit0 = aborted), `cubeValue`,
  `decisionCount`, kararlar, `winner`, `resultType`, `resultPoints`.
* Karar kaydı: `mover`, `flags` (bit0 IsPass, bit1 IsLearner, bit2 ChosenIsTerminal),
  `candidateTotal`, `loggedCount`, `searchValue`, `chosenVector[221]` (terminal değilse),
  `Q[loggedCount]`, `policyTargetCs[loggedCount]`, `candVectors[loggedCount][221]`.
* Yalnızca `Kind == 1` adaylar loglanır, `Q`'ya göre azalan sıralanır, en fazla
  `logTopCandidates` tanesi yazılır (`0` = hepsi).
* Küçük-endian; `*.bgsp` veya gzip'li `*.bgsp.gz`.

Çapraz dil doğrulaması: C# `Shard_CrossLanguageFixture` → `ml/artifacts/csharp_shard.bgsp`
→ Python `test_reads_csharp_written_shard` + `test_csharp_policy_targets_match_python_softmax`.

## 33. Eğitim hedefleri

### 33.1 TD(λ) değer hedefi
`γ = 1`, ödül yalnızca oyun sonunda. `z = resultPoints / cubeValue` (kazanan için pozitif).

```
y[T-2] = -z
y[t]   = -((1-λ)·V̂[t+1] + λ·y[t+1])      t = T-3 … 0
```

İşaret: her karar o anki oyuncunun bakış açısından değerlendirilir, bu yüzden bir sonraki
durumun değeri negatiflenir. Yalnızca `IsLearner = 1` kararlar değer kaybına girer.
Terminal pozisyonlar ağa asla girmez. `DEFAULT_LAMBDA = 0.7`.

### 33.2 Politika hedefi
Loglanan `Kind == 1` adaylar kümesi `E` üzerinde:

```
π_k = softmax_{k∈E}(Q_k / τ_train)
L_policy = -Σ_{k∈E} π_k · log p_k
```

`|E| < 2` olan kararlar atlanır; terminal ve `Kind == 2` adaylar dışlanır. `τ_train = 0.05`.
Sayısal kararlılık için maksimum çıkarma uygulanır.

### 33.3 Toplam kayıp
`L = L_value + c_policy · L_policy`, `c_policy = 1.0`. Değer kaybı Huber (varsayılan) veya
MSE olabilir; `ml/losses.py` ikisini de sunar.

## 34. Test stratejisi

| Katman | Proje | Kapsam |
|--------|-------|--------|
| Python | `ml/tests/` | ONNX ihraç/eşlik, kayıplar, TD(λ), shard biçimi, altın girdi, τ çapraz kontrolü, sayısal kararlılık |
| C# çıkarım | `Backgammon.Inference.Tests` | ORT eşliği, dinamik batch, determinizm, değerlendirici sözleşmesi, shard çapraz dil, kova allocation, iş parçacığı güvenliği |
| C# motor | `Backgammon.Tests` | Faz 1–3 (değişmedi) |

Eşik (güncel): Python `206/206`, C# çıkarım `60/60`, C# motor `256/256`, C# UI `85/85` (Release).
Unity testleri ayrı koşar (EditMode 7/7, PlayMode 4/4). Ayrıntılı tablo: `PHASES.md` §6.

---

## 35. Self-play sürücüsü (`Backgammon.SelfPlay`)

### 35.1 Bileşenler

| Dosya | Sorumluluk |
|---|---|
| `SelfPlayConfig.cs` | JSON yapılandırma + `Validate()` + `ToSearchSettings()` + `ToEvaluatorOptions()` |
| `SelfPlayAgent.cs` | Bir iş parçacığının `OnnxPolicyValueEvaluator` + `SearchWorkspace` + `SearchSettings` demeti |
| `SelfPlayRunner.cs` | Oyun döngüsü, hamle seçimi, karar başına vektörleştirme, aday loglama |
| `CommandLine.cs` | `--config` + `--ad=deger` çevrimdışı geçersiz kılmalar, `--help` |
| `Program.cs` | Model yükleme, iş parçacığı havuzu, shard yazımı, rapor |
| `EvalBench.cs` | `RandomBot`'a karşı `argmax` değerlendirmesi (`--eval-random N`) |
| `ShardFormat/Model/Writer/Reader.cs` | v1 ikili biçim (bkz. §32) |

`OnnxModelHandle` **tüm** ajanlar arasında paylaşılır (tek `InferenceSession`); her ajan
kendi `OrtIoBinding`/tampon demetine sahiptir, böylece eşzamanlı `EvaluateBatch` güvenlidir.

### 35.2 Oyun döngüsü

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

`Decide` seçimi: `ply < ExplorationPlies` ise `softmax(Q / selectionTemperature)`
(yalnızca `Kind ∈ {0,1}`), sonrasında `argmax(Q)`. Değerlendirme/lig maçlarında her zaman
`argmax`.

### 35.3 Karar başına veri

1. Seçilen aday için `_scratch.CopyFrom(_state)` → `ApplyMove(sequence)` → `Vectorize(_scratch, mover, buf)`.
   **`EndTurn` çağrılmaz** (spec v3 §5.2).
2. `Kind == 0` ise `ChosenIsTerminal` set edilir, vektör yazılmaz.
3. `IsLearner` ise `FillLoggedCandidates`: yalnızca `Kind == 1` adaylar, `Q`'ya göre azalan,
   en fazla `LogTopCandidates`; `Q`, `PolicyTargetCs` (`RootCandidate.PolicyTarget`) ve
   `CandidateVectors` yazılır.
4. Geçiş kararında vektör mevcut pozisyondur (bkz. `ASSUMPTIONS.md` F4-36).

### 35.4 İş parçacıkları ve determinizm

`--threads N` ile oyunlar `i % N` kuralıyla dağıtılır; iş parçacığı `t` RNG'si
`Seed + t * 0x9E3779B97F4A7C15` ile tohumlanır. **Yalnızca `N = 1` birebir
tekrarlanabilir** (spec v3 §5.1).

---

## 36. Python eğitim laboratuvarı

### 36.1 Dosya düzeni

| Dosya | Sorumluluk |
|---|---|
| `model.py` | `Backbone` (221→128→64, GELU) + `value_head` + `policy_head` |
| `export_onnx.py` | ONNX dışa aktarma (opset 15, dinamik batch) + PyTorch↔ORT parite kontrolü |
| `shards.py` | v1 shard okuyucu/yazıcı (C# ile aynı şema) |
| `td_lambda.py` | TD(λ) geriye dönük özyineleme |
| `losses.py` | Grup softmax çapraz entropi, MSE/Huber, toplam kayıp |
| `replay.py` | Replay buffer, değer/politika örnekleri, hedef keskinliği filtresi |
| `train.py` | Senkron eğitim döngüsü (dışa aktar → self-play → buffer → hedefler → adımlar → ölçüm) |
| `config.yaml` | Tüm hiperparametreler (spec v3 §6.6 yer tutucuları) |
| `tests/` | 194 test |

### 36.2 İterasyon akışı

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

### 36.3 Ölçüm kümeleri

* **Sabit MC probe** — 1. iterasyonda `lam = 1.0` ile üretilir; hedefler `±z` olduğu için
  **ağdan bağımsızdır**. "Değer kaybı 0. adıma göre düşer" kriteri bu kümeyle ölçülür.
* **Sabit TD probe** — 1. iterasyonda `lam = 0.7` ile üretilir (sabit ama ağa bağımlı).
* **Buffer** — her iterasyonda güncel hedeflerle yeniden hesaplanır; politika kaybı
  düzgün baz `log|E|` ile karşılaştırılır.

### 36.4 Hedef keskinliği kapısı

`train.policy_min_sharpness` (varsayılan 0,99): hedef entropisi `log|E|`'ye bu eşikten
daha yakın kararlar **eğitimden** elenir. Raporlama tüm uygun kararlar üzerinden yapılır.
Gerekçe ve ölçümler: `ASSUMPTIONS.md` F4-40.

---

## 37. Aşama C ölçüm özeti

| Ölçüm | Değer |
|---|---|
| 1000 oyunluk smoke (10 × 100, depth 0, CUDA) | 308 s |
| Değer kaybı (sabit MC probe) | 1,9153 → 1,5629 (**−18,4 %**) |
| Politika kaybı (buffer) | 1,8513 < düzgün baz 2,1264 |
| Hedef entropisi / `log\|E\|` | 0,9984 → 0,3934 |
| `RandomBot` kazanma (400 oyun) | **%64,25** (eğitilmemiş ağ: %53,00) |
| Shard boyutu (depth 0, gzip yok) | ~885 KB/oyun, ~1,0 KB/karar |
| Shard boyutu (depth 1, gzip) | ~94 KB/oyun, ~0,14 KB/karar |

Ayrıntılı tablo ve bulgular: `ml/artifacts/stage_c_report.md`.
---

## 38. Lig (model havuzu)

### 38.1 Bileşenler

| Dosya | Sorumluluk |
|---|---|
| `ml/league.py` | `League`, `PoolEntry`, `EvalResult`, `run_eval`, `should_enter_pool`, `evaluate_for_entry` |
| `ml/runs/pool/pool.json` | Havuz indeksi (üye listesi + politika) |
| `ml/runs/pool/v{N}.onnx` | Dondurulmuş model artefaktları |

`League` alanları: `pool_dir`, `max_size` (10), `eviction` (`oldest` | `weakest`),
`entries`. Her `PoolEntry`: `name`, `onnx_path`, `model_version`, `iteration`,
`strength`, `strength_se`; `lower_confidence_bound = strength − 1,96·strength_se`.

### 38.2 Akış

```
train.py
  ├─ League.load(pool_dir)                    # pool.json
  ├─ her iterasyon:
  │    ├─ pool_opponent = league.select_opponent(rng, 1.0)   # havuz doluysa her zaman bir üye
  │    ├─ Backgammon.SelfPlay --pool-model <o> --pool-fraction 0.20
  │    │     └─ oyun başına %20 havuz rakibi, IsLearner = 0
  │    └─ eğitim
  └─ her `every` iterasyonda: update_league()
       ├─ havuz boş  → mevcut modeli karşılaştırma tabanı olarak ekle
       └─ havuz dolu → strongest()'e karşı n_eval oyun
                        LCB = mean − 1.96·SE > entry_threshold  ⇒  havuza gir
                        maxSize aşılırsa eviction (oldest | weakest) + artefakt sil
```

C# sürücü oyun akışında `%80` öğrenen-öğrenen, `%20` öğrenen-havuz üretir. Havuz
rakibinin kararları `IsLearner = 0` olarak loglanır; o kararlar için değer/politika kaybı
hesaplanmaz, yalnızca TD zincirinde bootstrap olarak kullanılır.

**Önemli:** oyun başına havuz oranı **yalnızca** C# sürücüsünde uygulanır; `train.py`
iterasyon seçiminde oran uygulamaz (bkz. `ASSUMPTIONS.md` F4-51).

### 38.3 Havuza giriş

```
her K iterasyonda:
    strongest = league.strongest()
    if strongest is None:  -> mevcut model taban olarak eklenir
    else:
        r = evaluate_for_entry(league, onnx, games=N_eval, seed=sabit, depth=D)
        if r.lower_confidence_bound > entry_threshold:  -> havuza ekle
```

Giriş sırasında ONNX havuz klasörüne kopyalanır; boyut aşılırsa politikaya göre bir üye
(ve dosyası) çıkarılır.

### 38.4 Ölçülen maliyet

| Derinlik | 400 oyunluk lig değerlendirmesi |
|---|---|
| 0 | ~7 s |
| 1 | ~690 s |

Bu yüzden `every`/`n_eval` derinliğe göre ayarlanmalıdır (bkz. `ASSUMPTIONS.md` F4-48).

### 38.5 Havuz dosyası

`pool.json`: `{ maxSize, eviction, entries: [{ name, onnx_path, model_version,
iteration, strength, strength_se }] }`. `onnx_path` havuz klasörüne görelidir;
eleme sırasında dosya da silinir.

### 38.6 Önceki checkpoint ile karşılaştırma

```powershell
python ml/eval_bench.py --model <yeni>.onnx --vs-model <eski>.onnx --games 400
```

`--vs-model` tekrarlanabilir; her model için ayrı bir `Model:<dosya adı>` satırı üretilir.
Çok rakipli JSON birleştirmesi Python tarafında yapılır (F4-52).

---
## 39. `eval_bench` — taban oyuncu raporları

### 39.1 Rakip türleri

| Tür | Uygulama | Not |
|---|---|---|
| `RandomBot` | `EvalBench.PlayRandom` — rastgele yasal hamle | hızlı, zayıf |
| `PipBot` | `EvalBench.PlayPip` — `rakipPip − kendiPip` maksimizasyonu | vurma eğilimli, oyunlar uzun |
| `Model` | `EvalBench.PlayModel` — başka bir ONNX modeli, `argmax` | önceki checkpoint / havuz üyesi |

### 39.2 Protokol

Sabit seed; oyun `g` için `seed + g·0x9E3779B97F4A7C15`; renkler `g % 2` ile değişir;
öğrenen her zaman `argmax`. Sonuç: oyun başına ortalama puan ± standart hata ve %95 GA.

### 39.3 Çıktı

`--eval-json` ile makine okunur JSON (bkz. `ASSUMPTIONS.md` F4-46);
`ml/eval_bench.py --out report.md` ile markdown tablo;
`ml/eval_bench.py --plot train_report.json --plot-out chart.png` ile dört panelli
yakınsama grafiği.

---

## 40. Faz 3 arama ayarı ölçüm tablosu

`ml/settings_bench.py` altı kombinasyonu ölçer:

| Ayar | DepthPly | MaxRoot / Inner |
|---|---|---|
| kısıtsız | 0, 1, 2 | 0 / 0 |
| kısıtlı | 0, 1, 2 | 4 / 4 |

Her kombinasyon için iki ölçüm:

1. **Verim** — `Backgammon.SelfPlay --log-top 0 --threads 1`; konsol çıktısındaki
   `oyun/s` ve `B/oyun` ayrıştırılır.
2. **Güç** — `PipBot`'a karşı ortalama puan ± standart hata.

`quick` profili: depth 0 → (20, 100), depth 1 → (4, 20), depth 2 → (1, 2)
(self-play, değerlendirme oyun sayıları). Depth 2 tek oyun başına ~76 s sürdüğü için
örneklem küçüktür ve tabloda bu açıkça belirtilir.

---

## 41. Aşama D kabul çalıştırması (referans)

| Alan | Değer |
|---|---|
| Dizin | `ml/runs/stage_d` |
| Ayarlar | 10 iterasyon × 100 oyun, `S = 200`, `DepthPly = 1`, `MaxCandidates 4/4`, `λ = 1.0`, CPU |
| Süre | 1316 s (self-play 890 s) |
| Değer kaybı | 4.662 → 2.548 |
| Buffer politika kaybı | 1.364 → 1.192 (düzgün baz 1.339) |
| Hedef entropisi / `log\|E\|` | 0.997 → 0.372 |
| Havuz | `v5` (taban), `v10` (+0.40 ± 0.139 ile girdi) |
| `RandomBot` | %80.50, +1.58 ± 0.13 |
| `PipBot` | %40.50, −0.23 ± 0.15 |
| `model_v5` | %54.50, +0.23 ± 0.15 |

Ayrıntılı rapor: `ml/artifacts/stage_d_report.md`.

---

## 42. gnubg ER ölçüm hattı

`ml/gnubg_er.py`, referans pozisyonlarda modelin hamle kalitesini GNU Backgammon'a karşı
ölçer. Çıktı: pozisyon başına equity kaybı (ER) + özet (markdown/JSON).

### 42.1 Alt süreç protokolü

`gnubg-cli.exe -t` (metin modu) başlatılır, komutlar **stdin'e bayt olarak** yazılır.
Kritik kurallar:

* `set board` için oyun içinde olmak gerekir — **her** tahta yüklemesinden önce `new game`.
  Aksi hâlde gnubg tahtayı **sessizce reddeder** ve önceki tahta kalır.
* `set cube use off` `new game`'den **önce** gelmelidir.
* `set evaluation chequerplay evaluation plies N` yalnızca `eval`'i etkiler; `hint` her zaman
  0-ply çalışır.
* `set evaluation chequerplay evaluation cubeful off` → cubeless equity.
* `eval` equity'si **sıradaki oyuncunun** bakış açısındandır; afterstate'i `turn = -turn`
  ile yükleyip sonucu negatife çevirmek gerekir.
* `show pipcount` sıradaki oyuncuyu **önce** yazar; ayrıştırıcı isimle eşleştirir
  (`MONSTER` = X = Siyah, `gnubg` = O = Beyaz).
* Çoklu `eval` çıktısı `The pip counts are:` satırından bölünür (`Position ID:` satırı
  `set board` tarafından da yankılandığı için kullanılamaz).
* Sayılar **ondalık virgül** ile yazılır (`+0,160`).

### 42.2 Tahta dönüşümü

gnubg'de X = Siyah (24→1 oynar, evi 1–6), O = Beyaz'dır. Proje tahtası
(`board[0]` = Beyaz bar, `board[1..24]` = noktalar, `board[25]` = Siyah bar; + = Beyaz):

```python
simple[0] = -board[25]          # Siyah bar
simple[i] = -board[i]           # i = 1..24
simple[25] = board[0]           # Beyaz bar
```

Doğrulama: başlangıç pozisyonu `4HPwATDgc/ABMA` position ID'sini ve 167/167 pip verir.

### 42.3 ER tanımı

1. Modelin `afterStates` listesi 221 elemanlı vektöre çevrilir (Python portu
   `vector_golden.json`'a karşı 500/500 doğrulanmıştır) ve ONNX modeline verilir.
2. **Tüm** afterstate'ler tek gnubg sürecinde 2-ply cubeless `eval` ile değerlendirilir.
3. `E_best = max(equity)`, `E_model` = modelin seçtiği afterstate'in equity'si,
   `ER = E_best − E_model`.

`E_best` ve `E_model` aynı değerlendiriciden geldiği için ER tutarlıdır. gnubg'nin `hint`
sıralaması yalnızca bilgi amaçlı saklanır.

### 42.4 Hamle seçimi (`--criterion`)

| Değer | Anlamı |
|---|---|
| `policy` (varsayılan) | Politika başı argmax — C# `ArgMaxCandidate` ile aynı |
| `value` | Değer kafası argmax |
| `pip` | `rakipPip − kendiPip` argmax (`PipBot` tabanı) |

### 42.5 Kullanılabilir vakalar

`reference_positions.json` içindeki 57 vakanın 50'si kullanılır (15/15 taş + boş olmayan
`afterStates`); 7 el yapımı vaka gnubg tarafından geçersiz sayılır. Toplam 920 afterstate.
Her tahta yüklemesinden sonra `show pipcount` ile Python'un pip sayımı karşılaştırılır;
uyuşmazsa vaka atılır.

### 42.6 Sonuç (Aşama D, `model_v10.onnx`)

| Ölçüm | `policy` | `pip` tabanı |
|---|---|---|
| Ortalama ER | 0.1941 | 0.1283 |
| Medyan ER | 0.1410 | 0.0740 |
| Maksimum ER | 0.5600 | 0.9660 |
| gnubg ile aynı hamle | %32.0 | %42.0 |

gnubg yoksa betik **uydurma değer üretmez**; çıkış kodu 2 ile temiz hata verir.

---

## 43. Faz 5 — Bearoff, küp/maç katmanı, UI ve Unity

### 43.1 Katman şeması

```
Unity (MonoBehaviour)                 F:\Projects\Unity\Tavla3D
        |  (yalnızca veri: Backgammon.UI türleri)
Backgammon.UI                         netstandard2.1, UnityEngine YOK
        |  GameOrchestrator
Backgammon.Core                       motor + arama + bearoff + küp/maç
        |  IPositionEvaluator / IPolicyEvaluator
Backgammon.Inference                  ONNX Runtime köprüsü
```

**Kural:** `Backgammon.UI` hiçbir `UnityEngine` türü içermez. Bu sayede Test 27–33
Unity olmadan `dotnet test` ile koşar. Unity'ye bağımlı her şey `Assets/Backgammon.UI/`
altındaki MonoBehaviour'lardadır.

### 43.2 Bearoff veritabanı

**Neden dekoratör?** Veritabanı modelin içine gömülseydi ağ, bearoff pozisyonlarını da
öğrenmek zorunda kalırdı; hâlbuki bu pozisyonların değeri **kesin** olarak hesaplanabilir.
`BearoffAwareEvaluator`, `BackgammonSearch` ile `OnnxPolicyValueEvaluator` arasına girer:

```
BackgammonSearch
   -> MatchAwareEvaluator        (maç varsa)
      -> BearoffAwareEvaluator   (bearoff ise kesin değer yazar)
         -> OnnxPolicyValueEvaluator
```

**"Üzerine yaz" stratejisi.** Toplu değerlendirme bölümlenmez; iç değerlendirici tüm
partiyi bir kez değerlendirir, sonra bearoff kayıtları kesin değerle **üzerine yazılır**.
`SkipInnerForPureBearoffBatches` açıksa ve parti tamamen bearoff ise iç çağrı hiç yapılmaz.
Bu tasarım Faz 1 API'sine (`AfterStateList.CopyRecordFrom` gibi) hiçbir ekleme gerektirmez.

**Format.** 64 baytlık başlık + `positions × (maxRolls+1) × uint16` CDF tablosu.

| Alan | Değer |
|---|---|
| `magic` | `"TVB1"` (`0x31425654`) |
| `version` | 1 |
| `points` / `checkers` | 6 / 15 |
| `positions` | 54 264 |
| `maxRolls` | 22 (üretici otomatik yükseltir) |
| `flags` | bit 0 = mars tablosu var |
| `payloadCrc32` | CRC-32/ISO-HDLC |

Okuma `MemoryMappedFile` ile yapılır; `File.ReadAllBytes` **yasak** (2,38 MiB dosya
kopyalanmaz, sayfalar talep üzerine eşlenir).

**Sıralama.** Kendi colex sıralaması: `Rank(c) = Σ_{i=0..5} C(S_i + i, i+1)`.
gnubg indeksine bağımlılık yoktur; `Unrank` ile 54 264 pozisyonun tamamı tur doğrulandı.

**Kesin denklem.** `pA[k] = cdfA[k] − cdfA[k−1]`,
`P(A kazanır) = Σ_k pA[k]·(1 − cdfB[k−1])`, `E = 1 − 2·P(win)`. Saf yarışta mars yoktur.
`float.IsFinite` denetimi vardır; bozuk veri `InvalidOperationException` atar.

**Kapsam.** Yalnızca **tek taraflı** bearoff. İki taraflı tablo 2 944 581 696 pozisyon
(≈29,4 GB) olduğu için Faz 6'ya ertelendi (F5-06).

### 43.3 Küp ve maç katmanı

**Küp ve maç ağın dışındadır.** Küp kararı `argmax` değil **eşik** kararıdır; maç kazancı
ise MET ile kapalı biçimde hesaplanır. İkisi de ağa sokulursa eğitim verisi ve kalibrasyon
ikiye katlanır, karşılığında hiçbir şey kazanılmaz.

**Negamax güvenliği.** `MWC` monoton olduğu için hamle seçimini değiştirmez, ama doğrudan
negamax'a verilirse işaret/ölçek bozulur. Doğru dönüşüm:

```
ME = 2 · MWC − 1
```

`MatchAwareEvaluator` bunu uygular; money game'de tam kimliktir. `Version` maç hash'ini
içerir, böylece maç değişince arama önbelleği geçersizleşir.

**MET.** Rockwell–Kazaross tablosu `Backgammon.Core/Match/met_rk.json` içine gömülüdür
(25 × 25, `EmbeddedResource`). gnubg 1.08.003'ün `Rockwell-Kazaross.xml` dosyasıyla
**625 hücrenin tamamında max |Δ| = 0,000E+000**.

**Küp eşikleri (money game).**

| Büyüklük | Türetme | Değer |
|---|---|---|
| `MoneyDoublePoint` | `max(2E, 1) > E` | 0,5 |
| `MoneyTooGoodPoint` | `E > 1` ⇒ ikileme ama pas | 1,0 |
| `shouldTake` | `−2E ≥ −1` ⇒ `E ≤ 0,5` | `E < 0,5 − ε` |

`E_doubleTake = 2E`, `E_doublePass = 1,0`. Maçta eşikler MET üzerinden hesaplanır;
Crawford oyununda küp yoktur (`CubeVisibility.Hidden`).

**Ölçülen katkı.** 400 oyunluk maç farkındalığı karşılaştırmasında farklar standart
hatanın içinde kaldı. Nedeni katman değil, değer kafasının aşırı dağınık olmasıdır
(bkz. §43.7).

### 43.4 `Backgammon.UI`

| Tür | Sorumluluk |
|---|---|
| `GameOrchestrator` | Zincir kurulumu, arama, oyun akışı, küp, analiz |
| `GameOrchestratorOptions` | Değerlendirici, bearoff, MET, dağılım, arama/motor ayarları, RNG |
| `PositionAnalysis` | UI'ye hazır DTO: equity, MWC, dağılım, pip, rolls-to-off, küp |
| `BoardViewModel` | 24 hane + bar + toplanan pullar + zar + sıra + faz |
| `CubeViewModel` | `Hidden` / `Centered` / `Owned` / `Offered` |
| `MatchScoreViewModel` | Skor, maç uzunluğu, away-score, Crawford/post-Crawford |
| `AnalysisViewModel` | tr-TR biçimlendirme, "Kesin"/"Tahmin" rozeti, `—` bilinmeyen |
| `MoveInputController` | Yasal hedef üretimi, kısmi hamle, geri alma |
| `BoardLayout` | 24 hane + bar + tepsi + küp dikdörtgenleri (çakışmasız) |
| `SearchOutcome` | `SearchResult` (`ref struct`) için `Task<T>` uyumlu taşıyıcı |
| `PolicyValueAdapter` | `IPositionEvaluator` + `IPolicyEvaluator` → `IPolicyValueEvaluator` |
| `DicePairs` | 21 sırasız zar çifti + ağırlıklar (toplam 36) |

**Zincir kurulumu.** `EnsureChain()` bileşik bir `_chainKey` hesaplar (değerlendirici
sürümü, bearoff sürümü, MET sürümü, dağılım sürümü, maç hash'i). Anahtar değişince
`SearchWorkspace.Reset()` **zorunludur** (Faz 3 §3.5).

**Eşzamanlılık.** `SemaphoreSlim(1,1)` — aynı anda tek arama. İkinci çağrı
`InvalidOperationException` atar. `IsSearching` bayrağı UI'nin kilit durumunu yansıtır.

**İki arama yolu.**

| Yol | Nerede | Davranış |
|---|---|---|
| `ThinkAsync(ct[, budget])` | Unity'den bağımsız katman, testler | `Task.Run` ile arka planda |
| `Think()` | Unity (`GameBootstrap`) | Çağıran iş parçacığında senkron |

`Think()`'in varlık nedeni §43.6'daki ONNX Runtime kısıtıdır.

### 43.5 Unity katmanı

Unity **6000.3.8f1**, URP 17.3.0, uGUI 2.0.0, Input System 1.18.0, test-framework 1.6.0.
Proje `F:\Projects\Unity\Tavla3D` altındadır; kurulum ve test komutları `unity/README.md`
içinde, gerçek koşu kaydı `unity/build.log` içindedir.

```
Assets/
  Plugins/            Backgammon.Core.dll, Backgammon.Inference.dll, Backgammon.UI.dll,
                      Microsoft.ML.OnnxRuntime.dll, x86_64/onnxruntime.dll
  StreamingAssets/    models/model.onnx, bearoff/bearoff1_v1.bin
  Backgammon.UI/
    Scripts/          Bootstrap, Board, Dice, Cube, Match, Analysis, Settings, Input,
                      Infrastructure
    Editor/           SceneBuilder, BuildScript
    Tests/            EditMode (Test 38-40), PlayMode (duman + ONNX arka uç)
  Scenes/Main.unity   SceneBuilder tarafından üretilir
```

**Sahne üretimi kod ile yapılır** (`SceneBuilder`), elle değil. Böylece sahne yeniden
üretilebilir ve `SceneLoads` testi gerçek sahneyi doğrular.

**Nesne havuzu.** `CheckerPool` 30 pulu önceden oluşturur; çalışma anında `Instantiate`
çağrısı **sıfırdır** (Test 40).

**Girdi.** `activeInputHandler: 2` (**Both**). `StandaloneInputModule` eski girdi arka
ucunu gerektirir; yalnızca Input System açıkken her karede `InvalidOperationException`
atıyordu.

### 43.6 İş parçacığı modeli (ölçülmüş kısıt)

`OrtIoBinding` **iş parçacığı güvenli değildir**. Unity/Mono altında arama gerçek kare
döngüsü içinde arka plan iş parçacığında çalıştırıldığında `SynchronizeBoundInputs`
erişim ihlali (`0xC0000005`) üretir. Tek başına çalışan arka plan aramaları geçer; hata
yalnızca sahne + kare döngüsü + ONNX birlikteyken ortaya çıkar.

Bu yüzden Unity tarafı `GameOrchestrator.Think()` kullanır: arama **çağıran iş
parçacığında** senkron çalışır. 1 katmanlı arama önbellekli toplu değerlendirme ile birkaç
on milisaniyede biter; kare hızı etkilenmez. `ThinkAsync` Unity'den bağımsız katmanda ve
testlerde aynen geçerlidir (Test 33).

### 43.7 Ölçülen değerler

| Ölçüm | Değer |
|---|---|
| Bearoff DB | 2 496 208 bayt, 54 264 pozisyon, `MaxRolls = 22` |
| Bearoff C# ↔ Python | max \|Δ\| = 7,630E-006 |
| MET ↔ gnubg | max \|Δ\| = 0,000E+000 (625 hücre) |
| Küp anlaşması (0-ply) | ikileme %51,52 / alma %61,36 / ikisi %46,21 |
| Değer kafası korelasyonu | +0,2431 (MAE 0,8014) |
| Değer kafası kalibrasyonu | `gnubg ≈ 0,0874·bizim + 0,1589` |
| Unity EditMode / PlayMode | 7/7 / 23/23 |
| `Backgammon.Tests` (çekirdek) | 245/245 |
| `Backgammon.UI.Tests` | 45/45 |
| `Backgammon.Inference.Tests` | 57/57 |
| `ml/tests` (pytest) | 194 geçti / 1 atlandı |

> **Not:** `PerformanceTests` içindeki hız eşikleri (`RandomGame_Throughput*`) makine yüküne
> duyarlıdır. Test paketi tek başına çalıştırılmalıdır; Unity derlemesi / PlayMode testleriyle
> aynı anda koşulursa eşik aşımı nedeniyle yanlış kırmızı verebilir.

**Değer kafası aşırı dağınık.**
karşılaştırıldığında eğim **0,0874** çıktı: model `[-3,3]` aralığını neredeyse tamamen
kullanıyor, gnubg `[-0,82, +1,65]` aralığında kalıyor. Kalibrasyon sonrası MAE
0,8014 → 0,2897'ye düşüyor, yani bilgi var ama ölçek yanlış. Bu bir **Faz 4 model
kalitesi** sorunudur; küp kararları eşik tabanlı olduğu için doğrudan yanlış
ikileme/pas kararına dönüşür. Ayrıntı: `ml/artifacts/stage_b_afterstates.md`.

### 43.8 İkinci oynanış turu — durum sahipliği dersleri

Altı kullanıcı hatası, üç mimari derse indirgenir.

**(a) Skor sahibi tek yer olmalı.** `BackgammonState.Reset()` maç alanlarını
(`whiteScore`, `blackScore`, `matchLength`, Crawford bayrakları) da sıfırlar. Bu yüzden
`BackgammonEngine.NewGame()` **yalnızca yeni maç** için doğrudur. Parti geçişi
`PrepareNextGame()` ile yapılır; o da skoru korur. `GameOrchestrator.NewGame()` artık bu
ayrımı uygular:

```
NewGame()
  mac bittiyse  -> NewMatch(matchLength, EnableJacoby)
  aksi halde    -> ApplyResult (bekleyen) + PrepareNextGame
```

**(b) Olay delegeleri kurulum anında kopyalanmamalı.** `CubeView.Initialize()` içinde
`CreateButton(..., model.Accepted)` gibi bir çağrı, abonelik sonradan yapıldığında
düğmeyi kalıcı olarak ölü bırakır. Kural: düğme her zaman **örnek metot** alır
(`RaiseAccepted`), olayı tıklama anında okur. `MatchLengthView.Raise` bu desenin
referansıdır.

**(c) Türetilmiş görünüm değerleri modelde hesaplanmalı.** `OfferDouble` küp değerini
`Take` anına kadar değiştirmez (motor kuralı doğrudur: teklif henüz kabul edilmedi).
Görünümün "teklif edilen değer"i göstermesi gerekir; bu yüzden `CubeViewModel.DisplayValue`
eklendi. Unity katmanı `Value` yerine `DisplayValue` kullanır.

**Yerleşim çevirme.** "Kendi toplama alanın her zaman sağ altta" kuralı
`BoardLayout.Calculate(w, h, humanTrayBottom)` ile yerleşime taşındı; `BoardView.HumanTrayBottom`
yalnızca bir bayrak. `BoardInputController` değişmedi çünkü isabet testi tepsi `Image`
dikdörtgenlerini okur ve `BoardView` onları yeniden yerleştirir — **yerleşim tek
kaynaktan** gelir.

**Tahta aynalanmaz (üçüncü oynanış turu dersi).** İlk sürüm tahtayı dikey olarak
dikey aynalıyordu (hane satırları 13..24 alta iniyordu). Renk değiştirildiğinde tahta
tanınmaz hale geliyordu: üçgen yönü hane numarasından (`point > 12`) türetildiği için
tüm üçgenler ters dönüyor, bar yarıları ve pulların yığılma kenarı da kayıyordu.
Kural artık şu: **hane yerleşimi oyuncu renginden bağımsızdır**; yalnızca tepsi yarıları
takas edilir. Üçgen yönü de satırdan türetilir (`BoardPointView.SetFaceFlipped`).

**Sıra kuralları motorda.** Üçüncü turda üç kural `BackgammonEngine`'e taşındı ve
tek doğruluk kaynağı yapıldı:

| Kural | API |
|---|---|
| Zar yalnızca sıra başında atılır | `BackgammonEngine.CanRoll` → `GameOrchestrator.CanRoll` → "Zar" düğmesi `interactable` |
| Zarların tamamı oynanamıyorsa sıra kapanır (5-5'te 2 hamle) | `BackgammonEngine.ShouldEndTurn` → `GameOrchestrator.ApplyMove` |
| Son taş toplandıysa oyun biter | `BackgammonEngine.IsGameOver` → `GameOrchestrator.Refresh` |

Bardan giriş zorunluluğu `LegalMoveGenerator`'da zaten vardı; ancak
`MoveInputController` her dizinin **tüm** adımlarını hedef olarak yayınladığı için
oyuncu barda taş varken ikinci adımı seçebiliyordu. `_mustEnterFromBar` bayrağı bu
sızıntıyı kapatır.

**Bloke zar.** `BackgammonEngine.PassTurn()` motorda vardı ama akış onu çağırmıyordu.
`GameOrchestrator.HasLegalMoves` + `GameBootstrap`'ta 1,2 sn'lik bekleme, kullanıcıya
"hamle yok - sira geciyor" geri bildirimini verirken sırayı devreder.

### 43.9 Dördüncü oynanış turu — bayat oyuncu derlemesi dersi

Kullanıcı üç hata bildirdi: (1) Siyah oynarken toplama bölgesinde Beyaz taş
vurunca kendi taşının eksilmesi, (2) insan kazandığında yapay zekânın hamle yapmaya
devam etmesi, (3) skorun güncellenmemesi. Ayrıca "hangi renk seçilirse seçilsin kendi
toplama alanı sağ altta olmalı" şartı yeniden hatırlatıldı.

**Üçü de kaynak kodda tekrarlanamadı.** Önce regresyon testleri yazıldı
(`GameplayFix4Tests` + `GameplayFix4PlayModeTests`), sonra üretim kodu okundu:

| Bildirim | Kanıt |
|---|---|
| Vurulan taş siliniyor | `BackgammonEngine.ApplyStep` vurma dalı taşı **rakip barına** yazar (`board[oppBar] += opp`), silmez. `Hit_InBearOffArea_KeepsAllThirtyCheckers` 30 pulun tamamını doğrular. |
| Oyun bitince rakip oynuyor | `GameBootstrap.Update()` `IsGameOver` iken erken döner; `GameOrchestrator.ApplyMove` `EndTurn`'ü `phase == Moving` ile korur. `HumanWin_EndsGame_UpdatesScore_AndStopsAi` 10 kare boyunca sıra/zar/faz/skorun değişmediğini doğrular. |
| Skor güncellenmiyor | `GameOrchestrator.Refresh()` `_isGameOver && !_resultApplied` iken `ApplyResult` çağırır ve `_resultApplied` ile **bir kez** uygular. |
| Tepsi sağ altta | `BoardLayout.Calculate(w, h, humanTrayBottom)` yalnızca tepsileri takas eder; `GameBootstrap.ApplyPlayerColor` `HumanTrayBottom = _humanPlayer < 0` atar. |

**Kök neden: bayat oyuncu derlemesi.** `Build\Tavla3D.exe` 11.11.2026 tarihliydi,
kaynaklar ise 12.11.2026. Kullanıcı düzeltmelerden **önceki** çalıştırılabilir dosyayı
deniyordu. Ders: **davranış raporu ile kaynak kodu çeliştiğinde önce derleme
zaman damgalarını karşılaştır.**

**Yine de iki motor sertleştirmesi yapıldı.**

**(a) `EndTurn` oyun bitti bilgisini korur.** `BackgammonEngine.EndTurn` artık
`phase == GameOver` veya `whiteBorneOff/blackBorneOff >= 15` iken **hiçbir şey yapmaz**.
Önceden "Turu bitir" düğmesi ya da bloke-zar yolu son taş toplandıktan sonra fazı
`GameOver`'dan çıkarıp sırayı çevirebiliyordu. Tek doğruluk kaynağı motordur; UI'ya
güvenilmez.

**(b) Varsayılan renk testleri renkten bağımsız.** Varsayılan oyuncu rengi Siyah
olduğundan `MoveFlowTests.ClickClick_PlaysBothDiceAndMovesChecker` giriş kilidine
takılıyordu (`BoardInputController.IsLocked = state.turn != HumanPlayer || phase != Moving`).
Test artık `ApplyPlayerColor(1, true)` ile oyuncuyu Beyaz yapıp devam eder; üretim
kodunda değişiklik gerekmedi.

**Yeni test envanteri.**

| Dosya | Kapsam |
|---|---|
| `Backgammon.UI.Tests\GameplayFix4Tests.cs` | 9 test: vurma sonrası 15+15 taş, ev bölgesinde blot vurma hamlesinin üretilmesi, `EndTurn`'ün oyun sonu koruması, skorun bir kez uygulanması, tepsi yarısı, hane dikdörtgenlerinin renkten bağımsızlığı, hane 1/24 geometrisi |
| `Unity\...\PlayMode\GameplayFix4PlayModeTests.cs` | 3 test: tahtada 30 pulun tamamının görünür ve tahta içinde kalması, insan kazanınca skor + AI durması, her iki renkte tepsinin sağ altta olması |

### 43.10 Beşinci oynanış turu — yığın etiketi çizim sırası ve tahta kontrastı

Kullanıcı iki madde bildirdi: (1) Siyah oynarken toplama bölgesine yakın bir Beyaz
taşı vurunca Siyah taş sayısının 14'e düşmesi, (2) tahtanın orta alanının daha
kontrastlı olması, "oyunun içi" gibi görünmesi.

**Taş kaybı motorda yok — kanıt fuzz testi.** Önce iddiayı çürütecek test yazıldı.
`GameplayFix5Tests.Orchestrator_RandomGames_NeverLoseCheckers` 25 rastgele oyun
oynar; **her hamleden sonra** ve her `AnalyzeCurrent()` çağrısından sonra
`CountPieces(+1) == 15`, `CountPieces(-1) == 15`, toplam 30 ve bar işaret tutarlılığı
doğrulanır. Test geçti: motor hiçbir yolda taş silmiyor. `ApplyStep` vurma dalı taşı
rakip barına yazar, `UndoStep` bunun tam tersidir.

**Kök neden: çizim sırası.** `BoardPointView.CountLabel` hane dikdörtgeninin
çocuğuydu; hane dikdörtgenleri `CheckerPool`'dan **önce** oluşturulduğu için uGUI
çizim sırasında etiket pulların **altında** kalıyordu. 5'ten kalın yığınlarda sayı
görünmüyor, bu da "taş eksildi" izlenimi veriyordu. Düzeltme: `Initialize` sonunda
24 etiketin tamamı `_root`'a yeniden ebeveynlenir (havuzdan sonra), `Recalculate`
bunları hane dikdörtgenlerine yerleştirir ve okunabilirlik için her birine siyah
`Outline` (1,5 px) eklenir.

**Kontrast.** Tahtanın orta şeridi opak ve koyu yapıldı; haneler arasındaki aydınlık
farkı büyütüldü ve oyun alanını ikiye bölen ince bir orta çizgi eklendi.

| Öğe | Önce | Sonra |
|---|---|---|
| `PointLight` | `(0.90, 0.86, 0.74, 0.95)` | `(0.96, 0.92, 0.80, 0.98)` |
| `PointDark` | `(0.45, 0.20, 0.18, 0.95)` | `(0.33, 0.11, 0.10, 0.98)` |
| `BarColor` | yok (yumuşak alfa şerit) | `(0.11, 0.08, 0.06, 0.96)` — opak |
| `TrayColor` | yok | `(0.16, 0.12, 0.09, 0.82)` |
| `CenterLineColor` | yok | `(0.05, 0.035, 0.025, 0.55)` |
| `SpriteLibrary.CreateBar` | alfa ile solan şerit | opak, koyu kenarlı, iç highlight'lı kabartma |

`CenterLine` görseli tepsinin sol kenarına kadar uzanır ve yüksekliği
`max(2, boardHeight * 0.004)`'tür. Canlı oyuncuda orta hat boyunca örneklenen
parlaklık: bar bölgesi 12–29, oyun alanı 79–101 — kontrast gözle görülür.

**Yeni test envanteri.**

| Dosya | Kapsam |
|---|---|
| `Backgammon.UI.Tests\GameplayFix5Tests.cs` | 3 test: 25 oyunluk fuzz (her hamlede 15+15 taş), her iki renkte ev bölgesinde vurma sonrası 15 taş |
| `Unity\...\PlayMode\GameplayFix5PlayModeTests.cs` | 2 test: 3 rastgele oyunda her hamleden sonra 30 pulun görünmesi (15 beyaz + 15 siyah sprite), orta alan kontrastı (bar opaklığı > 0,85, bar parlaklığı < 0,20, hane parlaklık farkı > 0,35, `CenterLine` varlığı) |

### 43.11 Altıncı oynanış turu — bar tonu ve sahte orta çizgi

Kullanıcı iki görsel hata bildirdi: (1) kontrast değişikliğinden sonra **Siyah pul
kırıldığında** (bar üzerinde) neredeyse görünmez olması, (2) üçgenlerin buluştuğu
yerde **ince bir çizgi** çizilmiş gibi görünmesi ve tahtanın bütünlüğünü bozması.

**Bar tonu: koyu → açık ahşap.** §43.10'da bar neredeyse siyah yapılmıştı
(`0.11, 0.08, 0.06`). Siyah pulun gövdesi `(40, 42, 50)` yani parlaklık ~0,17; bar
ise ~0,09. Aradaki fark 0,08 — pul pratikte kayboluyordu. Orta ton da yetmedi:
tahta zemini koyu ahşap (parlaklık ~0,30–0,42) olduğu için orta tonlu bar yine
zemine karışıyordu. Çözüm **açık ahşap** tonudur; hem koyu zeminden hem iki pul
renginden net ayrılır.

| Öğe | §43.10 | §43.11 |
|---|---|---|
| `BarColor` | `(0.11, 0.08, 0.06, 0.96)` | `(0.70, 0.56, 0.40, 0.98)` |
| `TrayColor` | `(0.16, 0.12, 0.09, 0.82)` | `(0.66, 0.52, 0.37, 0.90)` |
| `CreateBar` gölge aralığı | `0.55 … 1.00` | `0.80 … 1.00` (kenar ×0,45) |

Ölçülen sonuç (canlı oyuncu, 1600×1000): bar parlaklığı **143,6/255 = 0,56**;
Siyah pul gövdesi 42,2/255 = 0,17 → fark **0,40**. Beyaz pul 0,93 → fark 0,37.
Bar sprite'ı eskiden kendi rengini 0,55'e kadar karartıyordu; gölge aralığı
daraltıldı ki ton korunsun.

**Siyah pula açık dış kontur.** Bar tonundan bağımsız güvence olarak
`SpriteLibrary.CreateChecker` artık dış banda ayrı bir `edge` rengi verir: Siyah
pul `(178, 184, 200)` (açık), Beyaz pul `(148, 140, 124)` (koyu). Böylece Siyah pul
koyu kırmızı hanede de (parlaklık ~0,18, gövdeyle neredeyse aynı) konturuyla
ayrılır. Alfa rampası `(1-d)*14` → `(1-d)*18` yapıldı; kontur 2–3 piksel kalınlıkta
ve doygun çizilir.

**Sahte orta çizgi kaldırıldı.** §43.10'da eklenen `CenterLine` görseli iki hane
satırının birleştiği yere 4 piksel kalınlığında koyu bir şerit çiziyordu; kullanıcı
bunu "üçgenlerin kesiştiği yerde ince bir çizgi" olarak gördü ve tahtanın
bütünlüğünü bozduğunu bildirdi. `CenterLineColor`, `_centerLine` alanı, görselin
oluşturulması ve yerleşimi tamamen silindi. Orta alanı ayırma işini artık **bar
tonu** yapar; ek bir çizgi gerekmez.

**Test güncellemesi.** `BoardMiddle_HasStrongContrast` yerine
`BoardMiddle_IsDistinct_AndBlackCheckerStaysReadable` yazıldı. Test artık:

- bar opaklığı > 0,85 ve **gerçek** parlaklığı (renk × sprite maskesi) 0,20–0,75
  aralığında,
- açık/koyu hane parlaklık farkı > 0,35,
- `CenterLine` **yok**,
- `|bar − Siyah gövde| > 0,15` ve `|bar − Beyaz gövde| > 0,15`,
- Siyah pulun dış konturu koyu haneden > 0,15 açık

koşullarını doğrular. Sprite maskeleri `Texture2D.GetPixels32()` ile okunur
(dokular `Apply(false, false)` ile okunabilir kalır).

### 43.12 Yedinci oynanış turu — koyu hanede Siyah pul görünürlüğü

Kullanıcı şunu bildirdi: "Siyah taş, beyaz taşı toplama bölgesine yakın noktalarda
(1, 2 ya da 3. nokta) kırdığında siyah taş gözükmüyor, 14 adet taş varmış gibi
görünüyor. Tavla engine değil de görsele aktarılan kısım hatalı olabilir." Ardından
sorunun **2. noktada** oluştuğunu doğruladı.

**Önce motor suçsuz ilan edildi.** `GameplayFix6PlayModeTests` içine
`Hit_OnDarkPoint2_KeepsThirtyCheckers_AndRendersHitter` eklendi. Test, Siyah 14 taş
6. noktada + 1 taş 5. noktada, Beyaz 1 blot 2. noktada + 14 taş 13. noktada
durumunu kurar, `SetDice(4, 4)` ile 6→2 vuruşunu oynar ve şunları doğrular:

- `board[2] == human`, `model.PointAt(2).Owner == human`, `Count == 1`,
- `WhiteBar.Count == 1`, `CountPieces(±1) == 15`,
- `CheckerPool.VisibleCount == 30`,
- 2. noktanın dikdörtgeni **içinde** tam olarak **1** Siyah pul var, boyutu sıfırdan
  büyük ve `Image.enabled == true`.

Test geçti: motor, `BoardViewModel` ve `CheckerPool` doğru çalışıyordu. Yerleşim
dökümü (`DumpPlacements`) vurucu Siyah pulu `pos=(969.83, -752.02)` noktasında,
2. noktanın `(969.83, -391.00) 90.08×391` dikdörtgeninin **içinde** gösterdi.

**Kök neden: saf kontrast.** Pul çiziliyordu ama görünmüyordu. Ölçüm:

| Öğe | Parlaklık (0–1) |
|---|---|
| `PointDark` (eski `0.33, 0.11, 0.10`) | 0,156 |
| Siyah pul gövdesi (eski `(40, 42, 50)`) | 0,165 |

Fark **0,009** — pratikte aynı renk. §43.11'de eklenen açık dış kontur 2–3 pikseldi
ve 60 piksel çapındaki pulda yeterince okunmuyordu.

**Palet düzeltmesi.**

| Öğe | §43.11 | §43.12 |
|---|---|---|
| `PointDark` | `(0.33, 0.11, 0.10, 0.98)` | `(0.26, 0.08, 0.07, 0.98)` |
| Siyah pul gövdesi | `(40, 42, 50)` | `(52, 56, 68)` |
| Siyah pul dış konturu | `(178, 184, 200)` | `(216, 222, 236)` |
| Beyaz pul dış konturu | `(148, 140, 124)` | `(104, 96, 82)` |
| Kontur bandı | `d > 0.84` | `d > 0.76` |

Kontur bandı yarıçapın ~%24'üne çıktı (60 piksel pulda ~7 piksel). Beyaz pulun
konturu da simetrik olarak koyulaştırıldı; aksi hâlde **açık** hanede Beyaz pul
aynı sorunu yaşıyordu (ölçülen fark 0,006).

**Ölçülen sonuç (canlı oyuncu, 1600×1000, `fix7_smoke.png`).** 24. nokta (koyu)
üzerindeki Siyah pul, yatay taramada:

- hane yüzü `(56, 20, 17)` → parlaklık 0,108,
- pul dış konturu `(216, 222, 235)` → 0,869 (fark **0,76**),
- pul gövdesi `(52, 56, 68)` → 0,220 (fark 0,11).

Açık hanedeki Beyaz pul: kontur `(104, 96, 82)` = 0,379, hane `(203, 194, 168)` =
0,761 (fark 0,38), gövde `(240, 236, 225)` = 0,926. Bar `(167, 134, 95)` = 0,542,
tepsi `(140, 108, 74)` = 0,44 — §43.11 tonları korundu, tahta bütünlüğü bozulmadı.

**Test güncellemesi.** `BlackChecker_OnDarkPoint_IsReadable` eklendi; `PointLight` /
`PointDark` alanlarını yansıma ile okur, `SpriteLibrary` dokularını 16 noktalı
halka örnekleyerek gerçek pul parlaklıklarını ölçer ve şu eşikleri doğrular:

- `lightLum − darkLum > 0.35`,
- `|blackEdge − darkLum| > 0.30`, `|blackBody − darkLum| > 0.08`,
- `|blackBody − lightLum| > 0.30`, `|whiteEdge − lightLum| > 0.30`,
- `|whiteBody − darkLum| > 0.30`, `|blackBody − whiteBody| > 0.30`.

**Ders.** "Taş kayboldu" şikâyeti her zaman durum hatası değildir. Önce yerleşimi
kanıtlayan bir test yazmak (kaç pul çizildi, hangi dikdörtgenin içinde) hatayı
motor ile görsel katman arasında kesin olarak böler; bu turda motoru temize
çıkardı ve tek bir palet düzeltmesine indirgedi.

### 43.13 Sekizinci oynanış turu — küp kilidi, açılış zarı ve tepsi görünümü

Üç ayrı şikâyet; ikisi motor, biri görsel.

**1. `x128` küp teklifi oyunu kilitliyordu (motor hatası).** Money game'de küp
`1 → 2 → 4 → 8 → 16 → 32 → 64` diye ikiye katlanır. `CanOfferAtTurnStart`
yalnızca Crawford ve ölü küp kurallarını kontrol ediyordu; **üst sınır yoktu**.
`64` iken yapılan teklif kabul edilince `cubeValue = 128` oluyor, `Take()`
`Refresh()` çağırıyor, `Refresh()` ilk iş olarak `MatchState.From(_state)`
yapıyor ve `MatchState` yapıcısı `cubeValue > 64` için
`ArgumentOutOfRangeException` atıyordu. İstisna `Changed` olayını hiç
tetiklemediği için tüm görünümler bayat kalıyordu: ne zar atılabiliyor ne taş
oynanabiliyordu.

Düzeltme iki katmanlı:

- `CanOfferAtTurnStart` artık `s.cubeValue >= MatchState.MoneyGameMaxCube`
  durumunda `false` döner. Böylece `64`'te teklif hiç kurulmaz; AI de teklif
  etmez (`GameBootstrap` `CanOffer` kontrolünü kullanır).
- `GameOrchestrator.Take()` / `Pass()` artık `phase != CubeOffered` ise hiçbir
  şey yapmaz. Savunma amaçlı: faz dışı bir çağrı küpü aralık dışına taşıyamaz.

Ayrıca "Kup" düğmesi `_cubeModel.CanOffer` değerine göre pasifleşir; oyuncu
teklif edilemeyen durumda düğmeye basıp "hiçbir şey olmuyor" sanmaz.

**2. Açılış zarında kimin hangi zarı attığı belli değildi.** Motor açılışta iki
zarı `rolledDice` içinde **sırasız** tutar (`RollOpening`: `d1`, `d2`, yüksek
olan başlar). Bu yüzden "sen/rakip" atfı motorda yapılamaz. `DiceView`'a
`SetOpeningRoll(humanDie, aiDie, humanStarts)` eklendi:

- kazananın zarı daima **büyük** olandır → `humanStarts` ise insanın zarı
  `max(d1,d2)`, değilse `min(d1,d2)`;
- her zarın altına `Sen` / `Rakip` etiketi yazılır (zar yüzleri 80 → 72 px,
  etiket bandı `y = 74`, kalan-zar satırı `y = 92`; panel yüksekliği 112
  değişmedi);
- kalan-zar satırı `acilis: sen X - rakip Y (sen basliyorsun)` gösterir.

Açılış gösterimi normal zar gösteriminden **önce** gelir (`_openingActive`).
`SetOverride` ve `SetCaption` açılış gösterimini kapatır; `ClearOpeningRoll`
açıkça temizler. `AnnounceOpeningRoll` gösterimi kurduktan hemen sonra
`DiceView.Refresh(_boardModel)` çağırır — `RollDice()` zaten `RefreshViews()`
tetiklediği için, o karede açılış gösterimi henüz kurulmamış olurdu ve etiketler
bir sonraki kareye (yani hiç) kalmazdı.

**3. Toplama alanı bar gibi görünmeliydi.** `SpriteLibrary.Tray` artık
`Bar`'ı döndürür (aynı sprite örneği) ve `BoardView.TrayColor = BarColor`.
Böylece doku, kenar kabartması ve opaklık **birebir** aynıdır. Eski tepsi
dokusu kenarlara doğru saydamlaşan 128×32 yatay bir şeritti; yenisi bar ile
aynı 32×128 dikey kabartma şerididir. **Genişlik ve yükseklik değişmedi**:
`BoardLayout` hâlâ `trayWidth = width * 0.08`, tepsi tam yükseklik.

**Ölçülen sonuç (canlı oyuncu, 1622×1056, `fix8_seq_13.png`).** Bar şeridi
`x 567..629`, tepsi `x 1173..1261`. Örneklenen yedi yükseklikte (200…800) her
iki şerit de **aynı** pikseli verir: `(177, 141, 101)`; ortalama `(170, 136, 97)`.
Açılış zarı karesinde (`fix8_seq_06.png`) etiketler: mavi `Sen` `x 1386..1407`
(merkez 1395) tam olarak birinci zarın (merkez 1396) altında, kırmızı `Rakip`
`x 1451..1482` (merkez 1466) ikinci zarın (merkez 1466) altında.

**Testler.**

- `Backgammon.UI.Tests/GameplayFix6Tests.cs` (yeni, 3 test):
  `CanOffer_AtMaxCubeValue_IsFalse`,
  `TryOfferDouble_AtMaxCubeValue_IsRefused_AndGameStaysPlayable`,
  `DoublingUpToMaxCube_KeepsStateValid_AndStopsAtMax`.
- `PlayMode/GameplayFix7PlayModeTests.cs` (yeni, 4 test):
  `CubeAtMaxValue_DoesNotFreezeGame_AndCubeButtonIsDisabled`,
  `OpeningRoll_LabelsWhichDieBelongsToWhom`,
  `OpeningRoll_IsVisibleImmediatelyAfterFirstRoll`,
  `Tray_LooksLikeBar_WithoutChangingSize` (aynı `Sprite.texture` örneği, aynı
  renk, doku tamamen opak, tepsi bar'dan geniş ve aynı yükseklikte).

**Ders.** Küp gibi sınırlı bir alanı ikiye katlayan her yol, alanın **üst
sınırını** da kontrol etmek zorundadır. `MatchState` sınırı biliyordu ama
`CanOffer` bilmiyordu; istisna da `Refresh()` içinde atıldığı için "oyun
dondu" olarak göründü — hata mesajı hiçbir yere yazılmadı.

### 43.14 Dokuzuncu oynanış turu — zar rastgeleliği

**Şikâyet.** "Zarlar her zaman aynı sıra ile geliyor; önce 5-2 sonra 6-6 gibi.
Random olması gerekiyor."

**Kök neden.** `GameBootstrap.Initialize` orkestratörü **sabit** bir tohumla
kuruyordu:

```csharp
Random = new Xoshiro256StarStar(0x7A71A_0005UL),
```

Motor deterministiktir ve rastgeleliği `IRandom` olarak **dışarıdan** alır
(Bölüm 3) — bu doğru tasarım, çünkü aynı tohum aynı oyunu üretir ve bu
benchmark/fuzz/self-play için zorunludur. Hata, **host** tarafında canlı oyuna
da sabit tohum verilmesiydi: her uygulama açılışında aynı zar dizisi geliyordu.

**Düzeltme.** `Backgammon.UI/DiceRandom.cs` eklendi:

- `DiceRandom.NewSeed()` → 64 bit tohum, `RandomNumberGenerator` (işletim
  sistemi CSPRNG'si) ile üretilir;
- `PlatformNotSupportedException` / `CryptographicException` durumunda
  `DateTime.UtcNow.Ticks ^ Guid.NewGuid().GetHashCode() ^ Environment.TickCount`
  yedeğine düşer;
- `DiceRandom.Create()` → `new Xoshiro256StarStar(NewSeed())`.

`GameBootstrap` artık `Random = DiceRandom.Create()` kullanır. Tohum **bir kez**,
orkestratör kurulurken alınır; `NewGame` / `NewMatch` aynı akışı sürdürür, yani
her yeni oyun dizinin devamını alır (yeniden tohumlamak akışı bozar ve
determinizmi anlamsız kılardı).

**Determinizm sözleşmesi korunur.** `Xoshiro256StarStar(seed)` değişmedi; aynı
tohum hâlâ aynı diziyi verir. Testler kendi sabit tohumlarını enjekte etmeye
devam eder (`GameplayFix6Tests`, `OrchestratorTests`, PlayMode testleri).

**Testler.**

- `Backgammon.UI.Tests/DiceRandomTests.cs` (yeni, 4 test):
  `NewSeed_ProducesDifferentValues` (32 çağrıda ≥31 farklı tohum),
  `Create_ProducesDifferentDiceSequences`,
  `Create_ProducesAllSixFaces` (600 atışta 1…6 hepsi),
  `FixedSeed_IsStillReproducible` (determinizm bozulmadı).
- `PlayMode/GameplayFix8PlayModeTests.cs` (yeni, 3 test):
  `Dice_AreNotFromTheOldFixedSeed` (canlı orkestratörün `_options.Random`'ı
  üzerinden 24 atış, eski sabit tohumun dizisiyle **aynı olmamalı**),
  `Dice_OpeningRollsVaryAcrossNewGames` (8 açılış zarı → en az 2 farklı çift),
  `Dice_SuccessiveRollsVary` (40 atış → en az 11 farklı çift).

**Ölçülen sonuç (canlı oyuncu, iki ayrı başlatma).** Açılış zarı kareleri
(`fix9_a_18.png`, `fix9_b_18.png`) piksel farkı: zar bölgesinde 962 piksel
> 20 fark. Zar yüzlerindeki pip sayısı (bağlı bileşen sayımı):

| Başlatma | 1. zar | 2. zar |
|---|---|---|
| A | 6 | 1 |
| B | 4 | 2 |

Aynı karelerde `Sen` / `Rakip` etiketleri de görünür durumda — §43.13'teki
açılış gösterimi rastgelelik düzeltmesinden etkilenmedi.

**Ders.** Deterministik motor tasarımı, host'un da deterministik olması
gerektiği anlamına gelmez. Tohum **motorun** değil **uygulamanın** kararıdır;
varsayılan değer her zaman işletim sisteminden gelmelidir, sabit tohum ise
yalnızca testlerde açıkça verilmelidir.

### 43.15 Dokuzuncu oynanış turu — bayat `Hit` bayrağı ve taş kaybı

**Şikâyet.** "Siyah ile oynarken 6-4 zar geldi. 8 ve 6'dan Beyaz'ı 2'de kırdım,
kapı almam gerekiyorken 2'nin üzerinde tek bir siyah taş vardı. İlerleyen oyunda
da orada tek taş göründü, toplamda 14 siyah taş verdi."

**Kök neden — `MoveInputController`'ın adım projeksiyonu.** Girdi katmanı,
oynanacak adımı `LegalMoveGenerator.GenerateAllLegalMoves` çıktısının **tüm**
adımlarını tarayarak buluyordu:

```csharp
for (int m = 0; m < moves.Count; m++)
{
    MoveSequence seq = moves.Moves[m];
    for (int k = 0; k < seq.Count; k++)   // <-- k > 0 tehlikeli
    {
        if (seq[k].From == from && seq[k].To == to) { ... }
    }
}
```

`GenerateAllLegalMoves` **maksimum uzunluktaki** dizileri üretir ve aynı son
duruma ulaşan dizileri Zobrist hash ile tekilleştirir. Bir dizinin `k > 0`
adımı, dizinin **kendi ara durumuna** aittir; o adımın `MoveFlags.Hit` biti
güncel (taban) duruma göre **bayattır**.

Somut olay: 6→2 (kırış) oynandıktan sonra kalan zar yeniden üretilir. Taban
listede `8->2 d6 f1 | 6->2 d4 f0` dizisi vardır; `8->2` adımı `Hit` bayrağıyla
bulunur. Oysa 2 numaralı hanede artık **kendi** taş vardır. `ApplyStep`, `Hit`
görünce:

```csharp
s.board[oppBar] += opp;
s.board[step.To] = 0;      // <-- az önce konan kendi taşını siler
s.board[step.To] += turn;
```

Sonuç: 14 siyah taş, 2'de tek siyah taş, boş bar. Şikâyetle birebir aynı.

Aynı tarama ikinci bir kusur da üretiyordu: `k > 0` adımlarının `From` alanı
bir **ara** hane olduğu için, o anda **boş** olan hanelerden hedef teklif
edilebiliyordu (ör. 3 boşken `3->2`).

**Neden "listede var mı?" filtresi de yanlış.** İlk düzeltme denemesi
`GenerateStepsFrom` çıktısını "bu `(From, To, Die)` üçlüsü hamle listesinde
geçiyor mu?" ile süzüyordu. Bu da hatalıdır: tekilleştirme yüzünden bazı
**yasal ilk adımlar** listede hiç görünmez. Örnek: 3-1 açılışında `19->22`
adımı yoktur, çünkü `19->20->23` aynı son duruma ulaşır ve tekilleştirmede
kazanan odur. Listeye bakan bir arayüz oyuncudan **yasal bir hamleyi saklar**.

**Düzeltme — motorda iki yeni API.**

1. `LegalMoveGenerator.GenerateStepsFrom(BackgammonState s, int fromPoint,
   MoveStep[] buffer)` — verilen **güncel** durumdan, kalan her zar için tek
   adımlar üretir (özel `GenerateSteps` yeniden kullanılır). Bayraklar her
   zaman günceldir; boş haneden adım çıkmaz. Maksimum uzunluk ve büyük zar
   kurallarını uygulamaz.

2. `LegalMoveGenerator.GenerateFirstSteps(BackgammonState s, MoveList
   maxLengthMoves, int fromPoint, MoveStep[] buffer)` — arayüzün kullanması
   gereken **doğru** projeksiyon. `GenerateStepsFrom` çıktısındaki her aday
   için:

   ```
   probe.CopyFrom(s); ApplyStep(probe, step);
   rest = MaxSequenceLength(probe, restrictDie, 1);
   keep  <=>  1 + rest == maxCount
   ```

   `maxCount = maxLengthMoves.Moves[0].Count`, `restrictDie =
   ResolveBigDieRestriction(s, maxCount)`. Böylece "bu ilk adım oyuncuyu
   maksimum uzunlukta bir diziye götürüyor mu?" sorusu **tekilleştirmeden
   bağımsız** olarak, kaba kuvvetle aynı sonucu vererek yanıtlanır.

   `MaxSequenceLength` özyinelemeli bir DFS'tir (`StepBuf[depth]`,
   `ApplyStep`/`UndoStep`, `depth > MoveSequence.MaxSteps` koruması) ve en
   uzun devamı döndürür. Kopya durum `[ThreadStatic] _probeState` üzerindedir;
   çağıranın durumu **asla** değişmez.

`MoveInputController.CollectTargets` ve `TryFindStep` artık
`GenerateFirstSteps` çağırır; `IsInMaxLengthMove` silindi.

**Savunma katmanları.** İki ek koruma eklendi:

- `BackgammonEngine.ApplyStep` içinde
  `DebugAssert(!step.IsHit || s.board[step.To] == -turn, "Hit adımında hedefte
  tam olarak bir rakip taş olmalı.")` — bayat bayrak artık sessizce taş
  silmek yerine hata verir. (`DebugAssert` Release'te de **fırlatır**.)
- `GameOrchestrator.ApplyMove` hamleyi önce bir **kopya** duruma uygular,
  iki tarafın taş sayısını karşılaştırır ve korunmadıysa hamleyi reddeder
  (`Debug.Assert(false, ...)`). Yani hatalı bir hamle tahtaya hiç ulaşmaz.

**Testler.**

- `Backgammon.UI.Tests/GameplayFix9Tests.cs` (yeni, 6 test):
  `Position_IsValid`, `Engine_ApplyMove_HitThenStack_KeepsFifteenEach`,
  `InputController_HitThenStack_KeepsFifteenEach`,
  `InputController_ReverseOrder_KeepsFifteenEach` (şikâyetteki sıra),
  `EveryLegalMove_ConservesCheckers` (40 rastgele pozisyon),
  `InputController_EveryProjectedStep_ConservesCheckers`
  (8 pozisyon × 26 kaynak hane).
- `Backgammon.Tests/FirstStepProjectionTests.cs` (yeni, 6 test) — tamamen
  bağımsız kaba kuvvet oracle'ı (`BruteForceMaxLength`, `AllStepsForDie`,
  `BruteForceFirstTargets`):
  `StepsFrom_EmptyPoint_YieldsNothing`,
  `StepsFrom_EveryStepIsApplicableAndConservesCheckers`,
  `FirstSteps_MatchBruteForceOracle` (25 pozisyon × 26 hane),
  `FirstSteps_IncludeDedupedAwayFirstMove` (3-1 açılışında hem `19->20` hem
  `19->22` teklif edilmeli),
  `FirstSteps_RespectBarPriority`,
  `FirstSteps_RespectBigDieRestriction`.
- `Backgammon.UI.Tests/ViewModelTests.MoveInputController_LegalTargets`
  beklentisi de `GenerateFirstSteps` ile kurulacak şekilde yeniden yazıldı;
  eski beklenti hatalı semantiği (tüm adımları tarama) kodluyordu.
- `PlayMode/GameplayFix9PlayModeTests.cs` (yeni, 2 test) — gerçek
  `GameBootstrap` + `BoardInputController` + `BoardViewModel` üzerinden
  şikâyetteki pozisyon: `HitThenStack_KeepsFifteenCheckersEach` ve
  `ReverseOrder_KeepsFifteenCheckersEach`. Her ikisi de motor tarafında
  15/15 taş, bar'da 1 Beyaz, 2'de 2 Siyah; görsel modelde de aynı sayıları
  doğrular.

**Doğrulama.** `Backgammon.UI.Tests` 61/61, `FirstStepProjectionTests` 6/6,
hedefli `Backgammon.Tests` (LegalMoveGenerator/CubeAndMatch/Fuzz) 65/65,
Unity PlayMode 36/36, EditMode 7/7, `BuildWindows64` başarılı.

**Ders.** Bir arama motorunun **çıktısı** (tekilleştirilmiş, en iyi/en uzun
diziler) ile **girdi katmanının ihtiyacı** (bu haneden şu an hangi adımlar
yasal) aynı şey değildir. Arayüz, motorun iç temsili üzerinden akıl
yürütmemeli; ihtiyacı olan soruyu motorun **kendi API'siyle** sormalıdır.
Ayrıca: bir bayrak alanı (`MoveFlags`) yalnızca üretildiği durum için geçerlidir;
durum değiştiğinde bayrak da yeniden üretilmelidir.

---

### 43.16 Onuncu tur — renk değiştirince tahtanın bakış açısı

**İstek.** "Renk değiştir seçeneği tercih edildiğinde (varsayılan Siyah) beyaz
renk siyah, siyah renk beyaz olsun; yani taşları oyuncu her iki renkte de aynı
yöne hareket ettirmiş olsun."

**Kök neden.** Motor Beyaz'ı `1 -> 24`, Siyah'ı `24 -> 1` yönünde hareket
ettirir. Tahta yerleşimi renkten bağımsız olduğu için (§43.12) oyuncu Beyaz
oynadığında kendi taşları ekranda **ters yöne** gidiyor gibi görünüyordu:
Siyah oynarken ev bölgesi sağ altta ve taşlar aşağı doğru akarken, Beyaz
oynarken ev bölgesi sağ üstte ve taşlar yukarı doğru akıyordu. Yalnızca
tepsilerin yer değiştirmesi (`HumanTrayBottom`) bu algıyı düzeltmiyordu.

**Çözüm — hane numaralarını 180° döndür.** `BoardLayout` artık bir `flip`
parametresi alır. `flip == true` iken hane `p`, **görsel yuvaya** `25 - p`
çizilir:

```
görsel yuva = flip ? (25 - hane) : hane
```

`BoardLayout.VisualSlot(point)` bu eşlemeyi verir; `PointAt(point)` artık
`Points[VisualSlot(point) - 1]` döndürür. `Points` dizisi **görsel yuvaya**
göre indekslidir (eskiden hane numarasına göreydi; aynalamasız durumda ikisi
aynıdır).

Oyuncu Beyaz oynarken `flip = true`:

| | Siyah oynarken | Beyaz oynarken |
|---|---|---|
| Oyuncunun ev bölgesi | 1..6 → yuva 1..6 (sağ alt) | 19..24 → yuva 6..1 (sağ alt) |
| Rakibin ev bölgesi | 19..24 → yuva 19..24 (sağ üst) | 1..6 → yuva 24..19 (sağ üst) |
| Oyuncunun hareketi | yuva `p -> p - z` | yuva `25-p -> 25-p-z` = aynı yön |
| Oyuncunun toplama kenarı | yuva 1 (sağ alt) | yuva 1 (sağ alt) |

Yani oyuncunun taşları **her iki renkte de görsel yuvayı küçültür** (sağ alta
doğru akar) ve ev bölgesi **her zaman sağ altta** kalır.

**Değişmeyenler (bilinçli).** Tahta çerçevesi, bar şeridi ve tepsi şeridi
aynalanmaz; yalnızca hane numaraları döner. `BoardLayout.Calculate(w, h,
humanTrayBottom, flip)` bu iki kararı **ayrı** tutar: tepsi yarımları
`humanTrayBottom`'a, hane yönü `flip`'e bağlıdır.

**Üçgen rengi.** Renk hane numarasına değil **görsel yuvaya** göre seçilir
(`BoardView.Recalculate` → `SetFaceColor(PointColor(_layout.VisualSlot(point)))`).
Aksi halde aynalama açık/koyu deseni de döndürür ve tahta "başka bir tahta"
gibi görünürdü. Bu sayede iki bakış açısında ekrandaki desen **birebir aynı**.

**Bar yarımları.** Eskiden sabitti (Beyaz üst, Siyah alt). Artık ev
bölgelerini izler: `whiteBarBottom = PointAt(19).Y >= height/2`. Böylece her
oyuncunun kırık taşları kendi ev bölgesine yakın yarımda birikir. Varsayılan
Siyah için sonuç **eskisiyle aynıdır** (Beyaz üst, Siyah alt); yalnızca Beyaz
oynanırken takas olur.

**Dokunulan dosyalar.**

- `Backgammon.UI/BoardLayout.cs` — `_flip` alanı, `Flip` ve `VisualSlot`,
  `Calculate(w, h, humanTrayBottom, flip)` aşırı yüklemesi; `PointAt` artık
  `VisualSlot` üzerinden.
- `Assets/Backgammon.UI/Scripts/Board/BoardView.cs` — `FlipPoints` özelliği
  (değişince yerleşim önbelleğini geçersiz kılar), `Recalculate` flip'i geçirir,
  üçgen rengi görsel yuvaya göre atanır, bar yarımları ev bölgesinden türetilir.
- `Assets/Backgammon.UI/Scripts/Board/BoardPointView.cs` — `SetFaceColor`.
- `Assets/Backgammon.UI/Scripts/Bootstrap/GameBootstrap.cs` —
  `ApplyPlayerColor` artık `BoardView.FlipPoints = _humanPlayer > 0` de yapar.

**Girdi katmanı.** `BoardInputController` ham motor hane numaralarıyla çalışır
ve `_board.Points[point - 1].Rect` üzerinden isabet testi yapar. `Points[i]`
görsel yuva `i + 1`'in dikdörtgenini tuttuğu ve `BoardPointView.Point` hâlâ
motor hane numarası olduğu için tıklama/sürükleme **hiç değişmeden** doğru
çalışır.

**Testler.**

- `Backgammon.UI.Tests/BoardPerspectiveTests.cs` (14 test): `VisualSlot`
  eşlemesi ve permütasyon olması, aralık denetimi, aynalamada hane
  dikdörtgenlerinin ayrık ve tahta içinde kalması, tahta/bar/tepsi
  dikdörtgenlerinin değişmemesi, `PointAt` ile `Points[VisualSlot]`
  tutarlılığı, oyuncunun ev bölgesinin her iki renkte sağ altta olması,
  oyuncunun taşlarının her iki renkte **aynı görsel yön**de gitmesi
  (`VisualSlot(hedef) == VisualSlot(kaynak) - zar`), toplama kenarının sağ
  altta olması, `flip` ile `humanTrayBottom` bağımsızlığı.
- `Assets/Backgammon.UI/Tests/PlayMode/GameplayFix10PlayModeTests.cs`
  (3 test): `FlipPoints` hane 1 ile 24'ün yerini takas eder ve bar yarımlarını
  takas ederken tepsi yerini korur; her iki flip durumunda da her pul **kendi**
  hanesinin dikdörtgeni içinde kalır; her iki renkte oyuncunun ev bölgesi sağ
  altta, rakibinki sağ üstte ve toplama kenarı sağ altta.
- `GameplayFix4PlayModeTests.HumanTray_IsBottomRight_ForBothColors`
  güncellendi: eski "hane dikdörtgenleri renkten bağımsız kalmalı" beklentisi
  artık geçersiz (aynalama tam olarak bunu değiştirir); yerine `FlipPoints`
  bayrağı ve ev bölgesinin sağ altta kalması doğrulanıyor.

**Doğrulama.** `Backgammon.UI.Tests` 75/75, Unity PlayMode 39/39, EditMode 7/7,
`BuildWindows64` başarılı. Canlı oyuncu karşılaştırması (aynı ikili, iki
başlatma, `tavla.color` kayıt defteri anahtarıyla Siyah/Beyaz):
bar şeridinde **0** farklı piksel, tepsi şeridinde 109.716 pikselin 585'i
(%0,5 — yalnızca toplanmış taşlar), açık/koyu üçgen piksel sayıları %3
içinde (99.471/153.054 ve 102.220/156.029), toplam 103.915 piksel farklı
(taşlar aynalandı). Yani tahta çerçevesi ve desen **birebir aynı**, taşlar
aynalanmış.

**Ders.** "Tahta dönmesin" ile "taşlar aynı yöne gitsin" çelişmez: döndürülen
şey tahta değil, **hane numaralarının yerleşimidir**. Çerçeve, bar ve tepsi
sabit kalırken hane eşlemesi 180° döndürüldüğünde oyuncunun ev bölgesi ve
hareket yönü her iki renkte aynı olur. Ayrıca bir görsel öğenin rengi,
"hangi numaralı hane" sorusuna değil "ekranın neresi" sorusuna bağlanmalıdır;
aksi halde aynalama deseni de döndürür.

---

### 43.17 On birinci tur — orta bant (ucgen uclari birlesmiyor)

**Istek.** "Tavla tahtasindaki asagidaki ucgenin uc noktasi ile yukaridaki ucgenin uc
noktalari birbirine cok yakin; gercek bir tavla tahtasinda ust ucgen ile alt ucgen arasinda
bir miktar mesafe olmali. (Belki ileride logo vs koyabilirim orta alana.)"

**Kok neden.** `BoardLayout` iki hane satirini tam olarak tahta yuksekliginin yarisina
oturtuyordu (`rowHeight = height * 0.5`). Ucgen sprite'inin ucu dikdortgenin kenarinda
bittigi icin ust satirin ucu ile alt satirin ucu **ayni cizgide** bulusuyordu. Gercek bir
tahtada ucgen uclari orta cizgide birlesmez; arada tahta yuzeyi gorunur.

**Cozum — orta bant.** `BoardLayout` iki satiri `CenterGapRatio` kadar ayirir:

```
centerGap   = height * CenterGapRatio        // 0.06
gapHalf     = centerGap * 0.5
pointHeight = rowHeight - gapHalf

ust satir : Y = 0,               H = pointHeight
alt satir : Y = rowHeight + gapHalf, H = pointHeight
```

Boylece ust satirin alt kenari `rowHeight - gapHalf`, alt satirin ust kenari
`rowHeight + gapHalf` olur; aradaki bosluk tam olarak `centerGap`'tir. Ucgen uclari bandin
kenarinda biter, banda **girmez**.

**Neden 0.06?** 1080 px yuksekliginde ~65 px, canli oyuncuda (774 px tahta) ~46 px
hesaplanan bant; sprite'in ucundaki saydamlik/anti-aliasing ile birlikte ekranda ~60 px
gorunur (tahta yuksekliginin ~%7,8'i). Daha kucuk degerde uclar yeniden "birlesik" gorunur,
daha buyuk degerde haneler kisalir ve 15'lik yiginlar sikisir.

**Yeni API.**

- `BoardLayout.CenterGapRatio` (`const float`, `0.06`).
- `BoardLayout.CenterGap` — bandin yuksekligi (piksel).
- `BoardLayout.CenterBand` — bandin dikdortgeni (tam tahta genisligi). Ileride logo/rozet
  yerlestirmek icin hazir; bar ve tepsi seritleri bu bandin uzerinden **kesintisiz** gecer
  (gercek tahtada da oyledir), bu yuzden bant "oyun alani" bandidir.

**Bozulmayanlar.**

- Bar ve tepsi seritleri hala **tam yuksekliktedir**; orta bant onlari bolmez.
- `flip` (bakIs acisi) ve `humanTrayBottom` bant konumunu/olculerini **degistirmez**.
- Hane dikdortgenleri hala birbiriyle kesismez ve tahta sinirlari icindedir.
- Pullar hala **kendi** hanesinin dikdortgeni icinde kalir; orta banda tasmaz. Pul boyutu
  `min(genislik, yukseklik/6) * 0.92` oldugu icin bant kadar (~%6) kuculur; 15 pul hala
  haneye tam sigar (`step = (H - size) / 14`).
- Orta banda tiklamak hicbir haneyi secmez (`BoardInputController.HitTest` `-1` doner);
  bant gorsel bir ayiricidir, hedef degildir.

**Dokunulan dosyalar.**

- `Backgammon.UI/BoardLayout.cs` — `CenterGapRatio`, `CenterGap`, `CenterBand`, bant
  hesabi ve iki satirin yeni `Y`/`Height` degerleri.
- `Backgammon.UI.Tests/GameplayFix2Tests.cs` — iki test `PointAt(1).Y == 250f` gibi
  **tam yarim yukseklik** bekliyordu; artik "hane 1 bandin altinda, hane 24 bandin ustunde"
  olcutu kullaniliyor (bant eklendigi icin satirlar tam yaridan baslamaz).

**Testler.**

- `Backgammon.UI.Tests/BoardCenterGapTests.cs` (10 test): bant her en-boy oraninda pozitif
  ve yukseklikle orantili; genislik degisince bant degismiyor; ust/alt hane dikdortgenleri
  bandin dogru tarafinda; `CenterBand` satirlar arasi bosluga birebir esit; bant tam tahta
  genisliginde; bant hicbir haneyle kesismiyor; `flip`/`humanTrayBottom` bandi
  degistirmiyor; bar ve tepsi tam yukseklikte; hane dikdortgenleri hala ayrik ve tahta
  icinde; 15 pul hala haneye sigiyor.
- `Assets/Backgammon.UI/Tests/PlayMode/GameplayFix11PlayModeTests.cs` (4 test): **gercekten
  cizilen** `BoardPointView.Rect` dikdortgenleri olculerek uclar arasinda bosluk oldugu ve
  bunun `height * CenterGapRatio` oldugu; bosluk her iki renkte ayni; bar ve tepsi
  yarimlari birlesince tam yukseklik kaplandigi; acilis diziliminde **hicbir pulun** orta
  banda girmedigi.

**Dogrulama.** `Backgammon.UI.Tests` 85/85, Unity PlayMode 43/43, EditMode 7/7,
`BuildWindows64` basarili. Canli oyuncu (1622x1056, tahta 1469x774): ust satirin ucu
`y=356`, alt satirin ucu `y=417` -> ekranda **60 px** bosluk (hesaplanan 46 px + sprite
ucundaki saydamlik). Siyah ve Beyaz bakis acilarinda bant ayni.

**Ders.** Bir gorsel ogenin "ucu" dikdortgenin kenarinda bitiyorsa, iki ogeyi ayirmanin yolu
onlari farkli dikdortgenlere koymaktir; sprite'a bosluk cizmek yerine **yerlesimi** ayirmak
hem test edilebilir hem de olcek bagimsizdir. Ayrica "satir yuksekligi = tahta/2" gibi bir
varsayim, tahtaya sonradan eklenen her dekoratif bant tarafindan bozulur; bu yuzden
satirlarin konumu tek bir sabitten (`CenterGapRatio`) turetilmelidir.

## 44. Faz 6 — Aşama A: ölçüm hattı ve taban kilidi

Faz 6'nın ilk aşaması güç değil **ölçüm** aşamasıdır. Bundan sonraki her iyileştirme tek
bir dondurulmuş referans küme üzerinde, aynı gnubg sürümüyle, aynı ply'de ölçülür.

### 44.1 Neden yeni bir hat?

Faz 4'te yazılan `ml/gnubg_er.py` ölçümü **doğru** yapıyordu ama **yeniden üretilebilir
değildi**: vaka dosyası 57 pozisyondu, 50'si kullanılabiliyordu, bölünme yoktu ve
istatistiksel güç raporlanmıyordu. 0,1941 sayısı bu yüzden tek bir koşuya bağlıydı.

`ml/er_harness.py` bu boşluğu kapatır ve **`gnubg_er.py`'yi olduğu gibi kullanır**:
vektörleştirme, gnubg oturumu, afterstate değerlendirmesi ve ER tanımı tek bir yerde
kalır (Kural 3). Yeni modül yalnız küme, bölünme, güç, veri hacmi ve rapor katmanlarını
ekler.

### 44.2 Referans küme

`ml/artifacts/reference_corpus_v1.json` — 200 pozisyon, tohum `20261114`,
SHA-256 `ad85265177515b41fb5e95b3904c231966ececd6928db178be0d84473469d072`.

Rastgele oyun `race`, `bearoff` ve özellikle `closed` fazlarını neredeyse hiç üretmez
(ölçüldü: 600 adayda `closed` = 0). Bu yüzden üç faz **parametrik ailelerle** kurulur:

| Aile | Kurulum |
|---|---|
| `_closed_positions` | Siyahın 1..6 haneleri 2'şer taşla kapalı; kalan 3 siyah taşı 8..18'de; beyaz 7..24'e dağıtılır ve **7 numarada en az bir beyaz taş** teması garanti eder |
| `_race_positions` | Siyah 1..8, beyaz 11..18: siyahın en ileri taşı beyazın en geri taşının gerisinde (temas yok), beyaz evde olmadığı için bearoff da değil |
| `_bearoff_positions` | Beyazın 15 taşı 19..24'te; siyah 1..12'de (beyazın evi yalnız beyazın) |

`contact` ve `bar` tohumlu rastgele oyundan gelir. Küme **tahta düzeyinde** tekilleştirilir:
aynı tahta iki kez sayılmaz, çünkü aynı tahta bölünmeler arasında sızıntıdır (Kural 10).

Faz dağılımı: temas 39, yarış 40, bearoff 37, bar 40, kapalı tahta 44 (Test 45: her biri ≥ 20).

### 44.3 Bölünme ve sızıntı koruması

Bölünme **faz katmanlı** ve deterministiktir: her fazın üyeleri tohumla karıştırılır, sonra
%30 / %35 / %35 oranıyla CAL / VAL-ER / TEST-ER'e dağıtılır → **60 / 70 / 70**.

* Üç küme ayrıktır ve **tahta paylaşmaz** (Test 44).
* Model seçimi yalnız **VAL-ER** üzerinden yapılır; TEST-ER'e erişim
  `ml/runs/<ad>/test_access.log` dosyasına yazılır (Bölüm 8.7).
* CAL yalnız kalibrasyon içindir (Bölüm 6.4).

### 44.4 Ölçülen taban

| Ölçüm | Değer |
|---|---|
| 41a — Faz 5 değerinin yeniden üretimi (50 pozisyon) | **0,1941** (fark 0,0000; tolerans ±0,01) |
| 41b — 200 pozisyon ortalama ER | **0,2203** (medyan 0,1325, maks 1,6770, eşleşme %14,0) |
| 41b — CAL / VAL-ER / TEST-ER | 0,3013 / 0,1898 / 0,1820 |
| 46 — standart hata (200 pozisyon) | 0,0187; hedef SE 0,005 için gereken n ≈ 2 786 |
| 41e — veri hacmi (100 oyun, 9 088 karar) | **3 824 bayt/karar** ham, **129 bayt/karar** gzip |
| 41c — `OutcomeDistribution` kodlaması | **kümülatif** |
| 41d — `resultType` `winner` içeriyor mu | **hayır** (yalnız çarpan 1/2/3) |
| 48 — gnubg | `GNU Backgammon 1.08.003-mingw 32-Bit 20240428`, 2-ply, cubeless, money |

**41c ayrıntısı.** `OutcomeDistribution` alanları `Win`, `WinGammon`, `WinBackgammon`,
`LoseGammon`, `LoseBackgammon`; `Lose = 1 − Win` türetilir ve değişmez
`WinBackgammon ≤ WinGammon ≤ Win`'dir. Yani sınıf **kümülatif** (gnubg geleneği) kodlama
kullanır. Faz 6'nın `FromProbabilities` metodu **dışlayıcı** girdi alıp sınıf içinde bu
kodlamaya dönüştürecektir (Bölüm 5.1).

**41d ayrıntısı.** `GameResultType` = `{None=0, Single=1, Gammon=2, Backgammon=3}` yalnız
çarpanı taşır; `SelfPlayRunner` `game.Winner` ve `game.ResultType`'ı **ayrı** alanlara
yazar. 6 sınıflı hedef türetilirken `winner` ayrı alandan okunmalıdır.

**41e ayrıntısı.** v1 belgesindeki "11,5 KB/karar" iddiası ölçümle **çürütüldü**: gerçek
değer 3 824 bayt/karar (ham) ve 129 bayt/karar (gzip). `log_top_candidates = 12` olduğu
için ham boyut büyüktür; disk maliyeti sıkıştırmayla ~30 kat düşer.

### 44.5 Ölçümün kendi sınırı

200 pozisyonluk kümede standart hata **0,0187**'dir. Faz 6'nın hedefi 0,01–0,02 ER
olduğuna göre bu küme hedefi **ayırt edemez**; Test 46'nın çıktısı (n ≈ 2 786) referans
kümenin ilerleyen aşamalarda büyütülmesi gerektiğini söyler. Bu, ölçümün kendi sınırını
önceden bildirmesidir — bir kusur değil, tasarım gereğidir.

### 44.6 Determinizm ve uydurma değer yasağı

* Aynı tohum → aynı küme (SHA-256 sabit), aynı model + CPU → aynı ER (Test 42).
* gnubg yoksa hat sıfır olmayan çıkış kodu döner ve **hiçbir sayı üretmez** (Test 43);
  `stage_f_baseline.md` yazılmaz.
* Rapor `ml/er_harness.py` tarafından **üretilir**; hiçbir sayı elle yazılmaz.

### 44.7 Yeniden üretim

```bash
python ml/er_harness.py build-corpus
python ml/er_harness.py verify-corpus
python ml/er_harness.py legacy --model ml/artifacts/model_stage_d_v10.onnx --limit 50
python ml/er_harness.py measure --model ml/artifacts/model_stage_d_v10.onnx --split all
python ml/er_harness.py data-volume --shards ml/runs/stage_d/shards/it10
python ml/er_harness.py baseline --model ml/artifacts/model_stage_d_v10.onnx --shards ml/runs/stage_d/shards/it10
```

**Dogrulama.** `ml/tests` **194/194** (1 yavaş test varsayılan atlanır), belge tutarlılığı
21/21. Aşama A testleri: 41a, 41b, 41c, 41d, 41e, 42, 43, 44, 45, 46, 47, 48.
## 45. Faz 6 — Aşama B: 6 çıktılı değer kafası, `output_version = 2` ve kalibrasyon

Aşama A ölçtü; Aşama B **değer kafasını değiştirir**. Faz 5'in tek skaler değer kafası
oyun sonucunun *büyüklüğünü* (mars/backgammon payını) temsil edemiyordu: kalibrasyon
eğimi 0,2431, MAE 0,8014, std oranı 2,78 — ağ equity'nin yönünü kısmen biliyor ama
büyüklüğünü fena halde abartıyordu. Bu bölüm kafanın nasıl değiştiğini, ONNX
sözleşmesinin nasıl evrildiğini ve teşhisin ne bulduğunu anlatır.

### 45.1 Neden 6 sınıf?

Tek skaler değer kafası `E ∈ [−3, +3]` üretir ama **dağılımı** üretmez. Küp kararı
(Bölüm 10.3) ve maç farkındalığı mars/backgammon olasılıklarını ayrı ayrı ister; skaler
kafadan bunları geri kazanmanın yolu yoktur. Dışlayıcı 6 sınıf hem equity'yi hem
dağılımı verir ve `E` doğrusal bir fonksiyonla türetilir — yani kafa **daha fazla bilgi**
taşır, aynı sayıyı üretir.

### 45.2 Dışlayıcı kodlama ve equity

| Sıra | Sınıf | Anlam | Ağırlık |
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

İki equity ifadesi cebirsel olarak **aynıdır**; Test 49 (C#) ve Test 53 (Python) bunu
sayısal olarak doğrular. `ml/equity.py` bu formülün Python aynasıdır ve **tek doğruluk
kaynağı C# tarafıdır** (Kural 3): Test 53 ayrıca C# kaynağındaki ifade metnini okuyup
beklenen biçimde durduğunu denetler, böylece iki taraf sessizce ayrışamaz.

**Monotonluk zorlanmaz.** Dışlayıcı sınıflar arasında `W ≥ GW ≥ BW` gibi bir zorunlu
sıralama yoktur (bir oyuncu çoğu zaman tek kazanırken mars da kazanabilir). Kümülatif
değişmezler (`WinBackgammon ≤ WinGammon ≤ Win`) dönüşümden **kendiliğinden** sağlanır;
`FromProbabilities` bunları kırpma ile garanti eder ama dışlayıcı değerleri değiştirmez.

**Geçersiz dağılım nötr değer üretir.** `FromProbabilities` negatif, NaN, sonsuz veya
toplam 0 girdide `IsValid = false` döner. Bu durumda `Equity` **0,0** verir (F6-09):
`Win = 0` olduğu için `Lose = 1 − Win = 1` oluyor ve eski kod **−1,0** döndürüyordu —
"nötr" değil "kesin kayıp" gibi okunan yanıltıcı bir sayı.

### 45.3 `output_version = 2` ONNX sözleşmesi

| Alan | v1 | v2 |
|---|---|---|
| Girdi | `features [batch,221]` | `features [batch,221]` |
| Çıktı | `value [batch,1]`, `policy_logit [batch,1]` | `probs [batch,6]`, `policy_logit [batch,1]` |
| `output_version` | `1` | `2` |
| `prob_order` | — | `W,GW,BW,L,GL,BL` |
| `prob_encoding` | — | `exclusive` |

`OnnxModelHandle.SupportedOutputVersion` **2**'dir. `output_version = 1` modeller **bit
düzeyinde aynı** çalışmaya devam eder (Test 58); `output_version = 3` reddedilir.

**Metadata sürüm kontrolünden önce doğrulanır** (F6-10). Sürüm 2'nin tek anlamı "6
çıktı, dışlayıcı, bu sırayla"dır; sıra metadata'da yazılı değilse handle modeli yanlış
yorumlayabilir ve `W` ile `L` yer değiştirirse equity işaret değiştirir — sessiz ve çok
pahalı bir hata. Eksik metadata `InvalidDataException`, desteklenmeyen sürüm
`NotSupportedException` fırlatır.

`ml/export_onnx.py` `--output-version {1,2}` ve `--profile` alır; `BackgammonNetV2`
`(probs, policy_logit)` döndürür. `ml/artifacts/model_output_version_2.onnx` gerçek v2
grafiğidir (mimari `221-256-256-128`, PyTorch ↔ ORT paritesi **5,96e-08**).

### 45.4 Kayıp fonksiyonu

```
L = c_value · L_value + c_policy · L_policy + c_cal · L_cal
L_value = −Σ_i t_i · log p_i          (6 sınıflı çapraz entropi)
L_cal   = mean((E_pred − E_target)²)  (equity kalibrasyonu)
```

`c_value = 1,0`, `c_cal = 0,1` (Faz 6 §5.3). `L_cal` **tek başına CE'nin garanti
etmediği** şeyi zorlar: dağılımın *beklenen değerinin* doğru olmasını. Test 55 bunu
kasıtlı olarak eksik (mars payını göremeyen) bir model üzerinde ölçer: `c_cal = 0` eğim
**1,5929**, `c_cal = 0,1` eğim **1,4969** — 1'e daha yakın; MAE 0,3123 → 0,2763.

### 45.5 Kalibrasyon teşhisi (D1–D3)

`ml/diagnose.py` üç hipotezi **aynı bütçeyle** (300 adım, tohum `20261114`, 983 oyun,
CAL 100 / VAL 100) yarıştırır. Amaç mutlak başarı değil **kıyas**tır.

| Teşhis | Ölçüm | Karar |
|---|---|---|
| **D1** — eğitim ölçeği | MAE 1,2327 (125 oyun) → 0,8487 (250) → 0,8052 (500); eğim 0,6208 → 0,9190 → 0,9851 | **işaretli** — eğri hâlâ iniyor, sorun ölçek |
| **D2** — hedef tanımı | `λ=1.0` MAE 0,9734 / eğim 1,0424 vs `λ=0.7` MAE 0,9707 / eğim 1,0490 | işaretli değil (fark %0,3, gürültü) |
| **D3** — kafa yapısı | 6 çıktılı MAE 0,9362 vs skaler 0,9734 (**%3,8** iyileşme) | **işaretli** |

Yükseltme sırası (Faz 6 §6.2) bu ölçüme göre uygulanır: **6 çıktılı kafa** → `L_cal` →
logit sıcaklık (tek `T`) → isotonic (son çare). D2 işaretli olmadığı için `λ` varsayılanı
**1,0** kalır (F6-08): TD hedefi başlangıçta yanlıdır (bootstrap ağının kendi hatasını
hedefe yazar), MC hedefi yanlı değildir, yalnız varyansı yüksektir.

**Sıcaklık yalnız CAL kümesinden öğrenilir** (Kural 10, Test 56). `fit_temperature`
imzası tek bir küme alır — eğitim/doğrulama kümesi parametresi **yoktur**; bu API
yüzeyiyle sızıntı yapısal olarak imkânsızdır. Tek bir `T` öğrenilir, sınıf başına `T`
yoktur (`assert_single_temperature` bunu zorlar). `p_i' ~ p_i ** (1/T)` dönüşümü
`softmax(log p / T)` ile aynıdır; entropi `T` ile kesin olarak artar, equity büyüklüğü
eleman bazında monoton olmak zorunda değildir (`E` sıfırı geçebilir).

### 45.6 Bulunan kritik hata: `terminal_value` işaret hatası (F6-07)

D2 teşhisi yazılırken iki hedef kurucusu (`build_dataset` ve
`build_value_samples(lam=1.0)`) karşılaştırıldı ve **Faz 4'ten beri var olan** bir hata
bulundu: `ml/replay.py::terminal_value`, `z`'yi `winner` ile çarpıyordu. Oysa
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
Aşama A'nın 0,1941 / 0,2203 taban sayıları geçerlidir (ölçüm doğruydu, model zayıftı)
ama bu modeller Aşama C/D'ye başlangıç noktası olamaz.

### 45.7 Testler

| # | Test | Tür | Dosya |
|---|---|---|---|
| 49 | `OutcomeDistribution_EquityFormula_Exclusive` | C# | `Backgammon.Tests/OutcomeDistributionV2Tests.cs` |
| 50 | `OutcomeDistribution_IsAntisymmetric` | C# | aynı |
| 51 | `OutcomeDistribution_FromProbabilities_Normalizes` | C# | aynı |
| 52 | `OutcomeDistribution_FromProbabilities_NoMonotonicityForcing` | C# | aynı |
| 53 | `EquityFormula_PythonMatchesCSharp` | pytest | `ml/tests/test_stage_b.py` |
| 54 | `Onnx_OutputVersion2_IsAccepted` | C# | `Backgammon.Inference.Tests/OutputVersion2Tests.cs` |
| 55 | `CalibrationLoss_ImprovesSlope` | pytest | `ml/tests/test_stage_b.py` |
| 56 | `LogitTemperatureScaling_UsesCalOnly` | pytest | aynı |
| 57 | `Onnx_OutputVersion2_ZeroAllocation` | C# | `Backgammon.Inference.Tests/OutputVersion2Tests.cs` |
| 58 | `Onnx_OutputVersion1_StillWorks` | C# | aynı |
| 59 | `Export_OutputVersion2_Parity` | pytest | `ml/tests/test_export_output_version.py` |

### 45.8 Yeniden üretim

```bash
python ml/gen_test_models.py                                   # C# ONNX fikstürleri
python ml/export_onnx.py --output-version 2 --profile medium \
	--out ml/artifacts/model_output_version_2.onnx             # v2 grafiği + parite
python ml/diagnose.py --steps 300                              # D1-D3 raporu
python -m pytest ml/tests/test_stage_b.py -q                   # Test 53, 55, 56
dotnet test TavlaAI_Project.slnx --filter "OutcomeDistributionV2Tests|OutputVersion2Tests"
```

**Doğrulama (Aşama B kapanışı).** `ml/tests` **206/206** (1 yavaş test varsayılan atlanır), `Backgammon.Tests`
**256/256**, `Backgammon.Inference.Tests` **60/60**, `Backgammon.UI.Tests` **85/85**.
Aşama B testleri: 49, 50, 51, 52, 53, 54, 55, 56, 57, 58, 59.

---

## 46. Faz 6 — Aşama C: veri motoru (paralel determinizm, `dup_cap`, hacim)

Aşama B modelin **kafasını** düzeltti. Aşama C verinin **kendisini** düzeltir: Faz 4/5
kontrol noktaları işaret hatası yüzünden geçersizdir (F6-12), dolayısıyla eğitim verisi
sıfırdan, **yeniden üretilebilir** biçimde üretilmelidir. Aşama C dört söz verir:
(1) `--threads N` çıktısı `--threads 1` ile aynıdır, (2) aynı afterstate sınırsız
tekrarlanmaz, (3) shard v1 biçimi değişmez, (4) veri hacmi ölçülmüştür.

### 46.1 Neden eski şema yeniden üretilemiyordu

Faz 4'ün `Program.cs`'i tohumu **iş parçacığına** bağlıyordu:

```csharp
// ESKI (Faz 4/5) — kaldirildi
ulong threadSeed = config.Seed + (ulong)threadIndex * ScheduleSeedSalt;
var rng = new Xoshiro256StarStar(threadSeed);
// her is parcacigi tek RNG'yi oyunlar arasinda sirayla tuketiyordu
```

İki bağımsız kusur vardı:

1. **İş parçacığı sayısı veriyi değiştiriyordu.** `--threads 4` ile `--threads 1` farklı
   oyunlar üretir; yani "aynı tohum = aynı veri" garantisi yoktu.
2. **Oyun-tohum eşlemesi belirsizdi.** Hangi oyunun hangi RNG akışını aldığı, iş
   parçacıklarının tamamlanma sırasına bağlıydı — yani duvar saati bağımlı.

Bu, Faz 6'nın tüm ölçüm mantığını çürütür: aynı veri kümesini iki kez üretemezseniz
Aşama D/E'deki karşılaştırmalar anlamsızdır.

### 46.2 Yeni şema: oyun başına tohum

```csharp
// YENI — Program.PlayOne
runner.ResetSeed(config.Seed + gameId);          // oyun akisini belirleyen tek RNG
var poolRng = new Xoshiro256StarStar(gameSeed ^ ScheduleSeedSalt);  // ayri RNG
```

* `seed(gameIndex) = baseSeed + gameIndex` — **iş parçacığından bağımsız**.
* Havuz (pool) kararı ayrı bir RNG'den çekilir; böylece havuz seçimi oyunun zar
  akışını **tedirgin etmez**. Aksi hâlde `--pool` bayrağı veriyi değiştirirdi.
* `SelfPlayRunner._rng` artık `readonly` değil; `ResetSeed(ulong)` tek satırlık bir
  atama. Oyun içi hiçbir kod tohum kaynağını bilmez.

**Sonuç (Test 60).** `--threads 1` ve `--threads 4` çıktı shard'ları **birebir aynıdır**
(SHA-256 eşit). Test bunu `Program.Main`'i iki kez çağırıp dosya hash'lerini
karşılaştırarak doğrular; yani iddia kod yolunun tamamını kapsar.

**Bedeli (F6-13).** `ml/runs/stage_d/shards` eski şemayla üretildi; biçim aynı olduğu
için **okunabilir** (Test 63) ama aynı tohumla **yeniden üretilemez**. Kabul edildi:
bu shard'lar zaten işaret hatası taşıyor (F6-12) ve eğitimde kullanılmayacak.

### 46.3 `dup_cap`: oyun sonrası tekrar ayıklama

Aynı afterstate'in tekrar tekrar öğrenilmesi gradyanı çarpıtır ve diski şişirir.
`dup_cap` (varsayılan **3**, `0` = kapalı) aynı parmak izli kararın en fazla `n` kez
öğrenen kümesine girmesine izin verir.

Tasarım kısıtları ve çözümleri:

| Kısıt | Çözüm |
|---|---|
| Sayaç global durumdur; iş parçacıklarına dağıtılırsa Test 60 kırılır | **Oyun sonrası** tek geçiş (`DupCapFilter.Apply`) |
| Sonuç tamamlanma sırasına bağlı olmamalı | `GameId`'ye göre sırala, sonra gez |
| Shard v1 karar-öncesi Zobrist hash'i saklamaz, biçim değişmemeli | Parmak izi = `chosenVector` float32 baytları üzerinde **FNV-1a 64** |
| TD(λ) zinciri her kararın `chosenVector`'üne ihtiyaç duyar | Karar **silinmez**: `IsLearner` temizlenir, `DupCapped` (bit3) kurulur, `Q`/`PolicyTargetCs`/`CandidateVectors` boşaltılır |
| Açılış çeşitliliği yok olmasın (Test 62) | İlk `DefaultOpeningPlies = 10` karar muaf |

`BackgammonState.hash` karar düzeyinde kullanılamaz: zarı **içermez**, yani aynı taş
dizilimi farklı zarlarla aynı hash'i verir. Bu yüzden vektör parmak izi seçildi.

**Ölçüm.** 200 oyun, `--dup-cap 1`: 15 603 açılış-dışı öğrenen kararın **23**'ü
(%0,15) elendi. Rastgele self-play'de tekrar nadirdir; `dup_cap` bir hızlandırıcı değil,
**güvenlik ağıdır** — ileride güçlü politika ile tekrar oranı artacaktır.

### 46.4 Biçim sözleşmesi korunur

`formatVersion` **1**, `vectorSize` **221**, `SHARD_FORMAT.md` §1–§4 değişmedi. Tek
ekleme `ShardDecisionFlags` bit3 (`DupCapped = 8`) — eklemeli ve geriye uyumlu, eski
okuyucular bilinmeyen biti yok sayar.

`finalProbs`/`outcomeProbs` alanı **yoktur ve olmayacaktır** (Faz 6 §7.1). 6 sınıflı
hedef `winner` + `resultType`'tan türetilir (`ml/targets.py` içindeki `exclusive_target`). Test 65
bunu iki tarafta doğrular: C# tarafında yansıma ile alan yokluğu, Python tarafında
`hasattr` + türetilen hedefin tek-sıcak olması.

### 46.5 Linux yayını ve yürütme sağlayıcısı kararı

`dotnet publish -r linux-x64 --self-contained true` başarılı, çıktı ELF (`\x7fELF`).
Bu makinede **WSL yok** ve **Docker yok**; bu yüzden Test 64'ün *çalıştırma* adımı
atlanır ve gerekçe çıktıya yazılır (F6-15). Yayın + ELF doğrulaması her koşuda yapılır.

**CPU vs CUDA.** Faz 6 v3 §12.3 "CUDA ≥ CPU" varsayıyordu; ölçüm bunu çürüttü. CUDA
execution provider gerçekten yüklendi (doğrulama: `torch\lib` `PATH`'te değilken
`cublasLt64_12.dll` eksik hatası alınır) ve yine de CPU kazandı:

| Ölçüm | CPU | CUDA | CUDA/CPU |
|---|---|---|---|
| Test 61, 20 oyun, `depth 0`, ısınmalı | **119,26 oyun/sn** | 29,11 oyun/sn | 0,24× |
| CLI, 60 oyun, `depth 0`, `log-top 4` | **85,91 oyun/sn** | 24,68 oyun/sn | 0,29× |
| CLI, `depth 1`, `max 4/4` | **1,52 oyun/sn** | 0,25 oyun/sn | 0,16× |
| CLI, `depth 2`, `max 4/4` | **0,03 oyun/sn** | < 0,01 oyun/sn | < 0,3× |

Tepe bellek: CPU 87 MB, CUDA 381 MB. Karar `SelfPlayConfig.DefaultUseCuda = false`
olarak sabitlendi; ayrıntı `ml/artifacts/stage_c_gpu_decision.md` (F6-16).

**Neden.** Model ~156 bin parametre; forward geçişi CPU'da ~1 µs, GPU çekirdek başlatma
gecikmesi 20–50 µs. `depth 0`'da kova 32–64 satıra yuvarlanır, hesap başlatma
maliyetinin altında kalır. Derinlik arttıkça arama ağacı C# tarafında CPU'da gezildiği
için fark büyür. İş parçacıkları arası kova birleştirme (v3 §7.3) uygulanırsa kova
2048'e çıkar ve GPU kazanabilir — ayrı deney.

> **Ölçüm tuzağı.** Isınma geçişi olmadan 6 oyunla yapılan ilk ölçümde CUDA 1,47×
> *hızlı* göründü; sebep ölçüm hatasıydı (CPU soğuk, CUDA sıcak). Test 61 artık ısınma
> geçişi yapar, 20 oyun ölçer ve CPU'yu iki kez ölçüp büyüğünü alır.

Test 61 "CUDA kazanmalı" demez; **ölçülen kazananın seçili olmasını** ister (eşik 1,2×).
Başka donanımda CUDA kazanırsa test kırmızı olur ve sabitin çevrilmesini söyler. GPU
ölçümü için:

```bash
dotnet build -c Release -p:OnnxRuntimePackage=Microsoft.ML.OnnxRuntime.Gpu
```

Determinizm iddiası GPU yoluna **taşınmaz** (Faz 6 §7.3): GPU yalnızca hız içindir.

### 46.6 Ölçülen veri hacmi

60 oyun/koşu, `model_stage_d_v10.onnx`, `depth 0`, `log-top 4`, i7-9750H (6C/12T):

| thread | oyun/sn | tepe bellek (MB) | disk yazma (MB/s) |
|---|---|---|---|
| 1 | 85,70 | 81 | 24,34 |
| 6 | 190,14 | 160 | 54,01 |
| 12 | 209,96 | 254 | 59,64 |

Ölçeklenme: 6 thread **2,22×**, 12 thread **2,45×** (koşudan koşuya ±%10 oynar). `log-top 4` ile ~298 KB/oyun;
`log-top 12` ile ~11,5 KB/karar → ~0,8 MB/oyun. 10⁵ oyun ≈ **80 GB** (F: üzerinde
427 GB boş). Bunlar **ölçüm**dür, formül değil.

> **Dürüst sınır.** `depth 0` yalnızca kök değerlendirmesi yapar; üretim verisi
> `depth 1–2` ile toplanacak ve hız belirgin biçimde düşecektir. Yukarıdaki sayılar
> **üst sınırdır**, üretim hızı değildir.

### 46.7 Testler

| # | Test | Tür | Durum |
|---|---|---|---|
| 60 | `SelfPlay_ThreadsAreDeterministic` | C# | ✅ |
| 61 | `SelfPlay_GpuBatching_IsFaster` | C# | ✅ ölçüldü: CPU 4,1× hızlı → CPU seçildi |
| 62 | `SelfPlay_OpeningDiversity` | C# | ✅ entropi 6,5479 bit |
| 63 | `ShardV1_IsStillReadable` | pytest | ✅ |
| 64 | `SelfPlay_LinuxPublish_Runs` | pytest | ⏭️ yayın ✅, çalıştırma atlandı |
| 65 | `Shard_NoOutcomeProbsField` | C# + pytest | ✅ |
| 66 | `DupCap_Works` | C# | ✅ |
| 67 | `SelfPlay_Throughput_IsMeasured` | pytest | ✅ |

**Doğrulama.** `ml/tests` **209/209** (2 yavaş test varsayılan atlanır),
`Backgammon.Tests` **256/256**, `Backgammon.Inference.Tests` **64/64**,
`Backgammon.UI.Tests` **85/85**. Aşama C testleri: 60, 61, 62, 63, 64, 65, 66, 67.

### 46.8 Yeniden üretim

```bash
dotnet build Backgammon.SelfPlay -c Release
python -m pytest ml/tests/test_stage_c.py -q
dotnet test TavlaAI_Project.slnx --filter "StageCDataEngineTests"

# Determinizm elle doğrulama (iki dizin birebir aynı olmalı)
Backgammon.SelfPlay --model ml/artifacts/model_stage_d_v10.onnx \
	--games 12 --seed 7 --threads 1 --depth 0 --out /tmp/t1 --prefix a --gzip false
Backgammon.SelfPlay --model ml/artifacts/model_stage_d_v10.onnx \
	--games 12 --seed 7 --threads 4 --depth 0 --out /tmp/t4 --prefix a --gzip false
```

---

## 47. Faz 6 — Aşama D: ölçekli eğitim (vektör TD(λ), kapasite, determinizm)

Aşama B modelin **kafasını**, Aşama C verinin **kendisini** düzeltti. Aşama D
**eğitimi** düzeltir: 6 çıktılı kafayla vektör TD(λ) döngüsü, kapasite/AMP
kararlarının ölçülmesi, determinizm ve devam-ettirme garantileri, ve L0/L1/L2/L3
eğitim merdiveni.

**Kabul (v3 §12.4, v3-DÜZELTME satır 802–804).** ER < 0,02 bir **kapı değil,
hedeftir**. Aşama D kabulü: "L1/L2/L3 hedefleri raporlanır; ulaşılan/ulaşılamayan
değerler `ml/artifacts/stage_f_train.md`'ye yazılır; sapma analizi yapılır."

### 47.1 Vektör TD(λ): işaret çevrimi yerine sınıf-yarısı takası (F6-17)

Faz 4'ün skaler zinciri `y[t] = -((1-λ)·V[t+1] + λ·y[t+1])` idi. Altı sınıflı
dağılımda "`-V`"nin karşılığı **işaret çevrimi değil**, sınıf yarılarının takasıdır:

```python
FLIP_INDEX = [3, 4, 5, 0, 1, 2]          # [W,GW,BW,L,GL,BL] -> [L,GL,BL,W,GW,BW]

y[n-1] = flip(z_terminal)
y[t]   = flip((1 - lam) * p_hat[t+1] + lam * y[t+1])
```

`flip` bir **involusyondur** (`flip(flip(p)) == p`). Bu yüzden `λ = 1,0`'da zincir
`flip^k(z)`'ye indirgenir ve `flip² = id` olduğu için sonuç **tam olarak** oyuncu
bakış açısından tek-sıcak Monte Carlo hedefidir. F6-07'deki işaret hatasının vektör
karşılığı böylece **yapısal olarak imkânsız** hâle gelir: `flip` uygulanmazsa
`λ = 1,0` hedefi rakip bakış açısından yazılır ve
`test_vector_td_lambda_one_equals_monte_carlo` kırmızı olur. Altı
`(winner, result_type)` kombinasyonunun tamamı doğrulanmıştır.

**Hız.** `λ ≥ 1,0` iken `build_exclusive_samples` ileri geçişi **tamamen atlar**
(zincir ağa bağlı değildir). L0/L1/L2'nin tamamı `λ = 1,0` ile koştu.

### 47.2 İki probe: TD probe ve ağdan bağımsız MC probe (F6-19)

| Probe | Hedefler | Ne ölçer | `--resume` |
|---|---|---|---|
| `probe_value` (TD) | 1. iterasyonun **zayıf** modelinden dondurulmuş | "ilk modelden ne kadar uzaklaştık" | `probe.npz` |
| `probe_mc` (MC) | `λ = 1,0`, **ağdan bağımsız** tek-sıcak | gerçek öğrenme eğrisi | `probe.npz` |

Dondurulmuş TD probe'un hedefleri modelden geldiği için model ilerledikçe **yanıltıcı
biçimde kötüleşir** (L0'da `probe_ce` 1,1991 → 1,0451 görünürken `probe_policy_loss`
2,2792 → 3,6167'ye çıkar). Faz 4 bu sorunu `probe_mc` ile çözmüştü; `train_v2.py`'nin
ilk sürümünde bu alan eksikti ve L0'un ilk koşusunda `probe_ce`'nin 1,66 → 1,76
kötüleşmesi yanlış yorumlanmaya açıktı.

**Neden `probe.npz` zorunlu.** Faz 4 probe'u **ilk iterasyonun buffer'ından** alıyordu.
`--resume` sonrası buffer shard'lardan yeniden kurulduğu için ilk iterasyonun buffer'ı
farklı olur, yani probe kümesi değişir ve `metrics.jsonl` **sapardı**. Çözüm: sabit
boyutlu probe (`--probe-size` 4096 değer örneği, `--probe-policy-size` 1024 politika
grubu) `np.random.default_rng(seed ^ 0x5EED / 0x5EEF / 0x5EEE)` ile alt örneklenir,
`probe.npz`'ye yazılır ve `--resume`'da aynen geri yüklenir. Test 72'nin bit düzeyinde
determinizmi buna bağlıdır.

> **Dürüst sınır.** MC probe'un **hedefleri** ağdan bağımsızdır ama **durum dağılımı**
> değildir: 1. iterasyonun buffer'ından örneklenir. L1'de `probe_mc_ce` 0,9726 → 1,0276
> kötüleşirken VAL-ER 0,0877 → 0,0658 iyileşti. İkisi çelişmez; farklı soruları
> yanıtlarlar. Gerçek kalite ölçüsü VAL-ER/TEST-ER'dir (gnubg, sabit korpus).

### 47.3 Isınma zorunlu: soğuk başlangıç %79 iptal oyun üretir (F6-20)

`medium` profiliyle **eğitilmemiş** ağdan 2 000 oyunluk self-play:

| Model | oyun | iptal | karar/oyun | shard (gzip) | tepe bellek |
|---|---|---|---|---|---|
| eğitilmemiş `medium` | 2 000 | **1 584 (%79,2)** | 454,8 | 251 MB | 8,5 GB |
| ısıtılmış `medium` | 2 000 | **0** | 65,7 | 26,9 MB | 1,1 GB |

Eğitilmemiş ağın politika logitleri neredeyse sabittir; `--sel-temp 0,05` ile ajan
neredeyse her zaman aynı adayı seçer ve oyun `--max-plies 500` sınırına kadar ilerler.
İptal oyunlar `is_usable_game` tarafından zaten atılır, yani verinin %79'u **boşa
harcanır**. Bu yüzden `--init-from <ckpt.pt>` (yalnızca ağırlıklar; optimizer/iterasyon
taşınmaz, profil aynı olmak zorunda) kural hâline getirildi.

**Yan bulgu.** `small` profiliyle sıfırdan başlangıç bu patolojiyi göstermedi
(171 karar/oyun, iptal 0). Yani patoloji profil/başlangıç ağırlıklarına bağlıdır ve
şansa bırakılamaz.

### 47.4 `ShardWriter` toplu float yazımı (F6-21)

`WriteFloats` float başına **4 × `WriteByte`** yerine tek bir `byte[]` doldurup **tek
`Stream.Write`** yapar; `WriteFile` çıktıyı 64 KB `BufferedStream` ile sarar.

| | önce | sonra |
|---|---|---|
| 2 000 oyunluk shard (duvar süresi) | >7 dk | **12,7 s** |
| tepe bellek | 8,5 GB | **1,1 GB** |
| hız | — | **440 oyun/sn** (4 iş parçacığı) |

Bayt çıktısı **değişmedi** (little-endian kodlama aynı), yani Test 60'ın bit düzeyinde
determinizm iddiası korunur. Bu, Faz 4'ten beri var olan bir yazma yolu kusurudur;
Aşama C'nin 100 oyunluk shard'larında görünmüyordu.

### 47.5 Ölçülen eğitim merdiveni

| Koşu | Profil | Oyun/iter | İter | Süre | Hedef ER | VAL-ER | TEST-ER | Durum |
|---|---|---|---|---|---|---|---|---|
| L0 | `small` | 500 | 20 | 34,4 dk | — (harness) | 0,1550 | **0,1429** | ✅ |
| L1 | `medium` | 2 000 | 30 | 61,0 dk | < 0,10 | 0,0658 | **0,0708** | ✅ |
| L2 | `medium` | 10 000 | 30 | 196,0 dk | < 0,05 | 0,0619 | **0,0490** | ⚠️ |
| L3 | `medium` | 100 000 | 50 | ~40 sa (tahmin) | < 0,02 | — | — | ⏭️ |
| Faz 5 taban | — | — | — | — | — | — | 0,1941 | — |

**Toplam iyileşme (L2 vs Faz 5):** 0,1941 → 0,0490 = **3,96×** (TEST-ER); VAL-ER
üzerinden 0,1941 → 0,0619 = **3,14×**.

L2'nin TEST-ER'i < 0,05 hedefinin altındadır, ancak **VAL-ER kazancı anlamsızdır**:
L1 0,0658 → L2 0,0619, fark 0,0039; 40 pozisyonun standart hatası 0,016–0,020.
Yani oyun/iterasyonu **5×** artırmak ER'de **ölçülebilir** bir kazanç üretmedi —
ER ~0,06–0,07 bandında **plato** yaptı. Bu, v3 §8.4'ün "daha çok oyun → daha iyi ER"
varsayımının ölçümle çürütüldüğü noktadır.

Darboğaz **kapasite değil**: Test 68 aynı veriyle `medium` (0,3535 ± 0,0712) ve
`large` (0,2651 ± 0,0594) profillerini karşılaştırdı, fark 0,0884 < eşik 0,0927 —
kazanç istatistiksel olarak anlamlı değil. Darboğaz **öğretmen kalitesi** (`depth 0`
self-play, `--sel-temp 0,05`) ve **ölçüm çözünürlüğü**dür. Bu yüzden L3, v3 §8.4'teki
gibi yalnızca 10⁵ oyun/iterasyon değil, aynı anda `depth 1` veri üretimi ve en az
200 pozisyonluk VAL/TEST kümeleri (SE ≈ 0,008) kullanmalıdır. Ek A (Evren/H200)
açıldığında ilk iş odur.

**Kalibrasyon.** L0'da eğim 0,99997 → 1,0076, L1'de 1,0205 → 1,0015, L2'de 0,9992 →
0,9851. Model **aşırı güvenli değil** — bu, Faz 5'in 2,78 std-oranıyla taban tabana
zıttır ve Aşama B'nin kalibrasyon teşhisinin (D1–D3) doğrudan sonucudur.

### 47.6 Kapasite ve AMP kararları (Test 68, 70)

| Karar | Ölçüm | Sonuç |
|---|---|---|
| Kapasite | `medium` ER 0,3535 ± 0,0712 vs `large` 0,2651 ± 0,0594; fark 0,0884 < eşik 0,0927 | **`medium`** |
| AMP | FP32 2,61 s vs AMP 16,19 s (0,16×); ΔCE 0,00085 | **FP32** |

AMP CPU'da **6,2× yavaş**: `torch.autocast` `bfloat16`'ya düşer ve i7-9750H (Coffee
Lake) AVX-512 BF16 desteklemez; her çarpma yazılım emülasyonuna gider. GPU'da
(SM ≥ 8.0) yeniden ölçülmelidir; `decide_amp` bunu otomatik yapar.

### 47.7 Testler

| # | Test | Tür | Durum |
|---|---|---|---|
| 68 | `Capacity_Gain_IsMeasured` | pytest | ✅ `medium` seçildi |
| 69 | `TrackH_H0_Parity` | pytest | ⏭️ Ek A kapısı açılmadı (F6-18) |
| 70 | `Amp_IsMeasured` | pytest | ✅ FP32 seçildi |
| 71a | `Training_IsReproducible_CPU` | pytest | ✅ bit düzeyinde aynı `metrics.jsonl` |
| 71b | `Training_IsReproducible_GPU` | pytest | ✅ tolerans içinde (CUDA varsa) |
| 72 | `Checkpoint_Resume_IsExact` | pytest | ✅ kesintisiz koşuyla aynı |
| 73 | `BestModel_SelectedByValEr` | pytest | ✅ `best.json` VAL-ER ile seçilir |
| 74 | `TestAccess_IsLogged` | pytest | ✅ 2. erişim `exploratory` |

**Doğrulama.** `ml/tests` **219/219** (3 yavaş/koşullu test atlanır),
`Backgammon.Tests` **264/264**, `Backgammon.Inference.Tests` **64/64**,
`Backgammon.UI.Tests` **85/85**. Aşama D testleri: 68, 69, 70, 71a, 71b, 72, 73, 74.

### 47.8 Yeniden üretim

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

## 48. Faz 6 — Aşama E: arama gücü (transposition table, bearoff kesmesi)

**Kaynak:** `Faz 6 v3.md` §9, §12.5 (Test 75–82), §13.4.
**Rapor:** `ml/artifacts/stage_e_search.md`. **Kararlar:** `ASSUMPTIONS.md` F6-22…F6-25.

### 48.1 Değişmez kural

Aşama E **hız** ekler, **güç** değil. v3 §9.5: *her optimizasyon `Reference(depth)` ile birebir
aynı sonucu vermelidir; fark varsa bu optimizasyon değil hatadır.* Bu yüzden hiçbir sezgisel
budama, hiçbir yaklaşık değer, hiçbir "iyileştirme" kabul edilmedi. Eklenen iki mekanizma da
**sonucu kanıtlanabilir biçimde değiştirmez** ve ikisi de **varsayılan olarak kapalıdır**.

### 48.2 `SearchSettings` — iki yeni alan

```csharp
public int  TranspositionCapacity;   // 0 = kapalı (varsayılan)
public bool UseBearoffCutoff;        // false (varsayılan)
```

`SearchSettings.Default` ve `SearchSettings.Reference(depth)` bu iki alanı **0 / false** olarak
açıkça yazar. Faz 3'ün 9 (Default) ve 11 (Reference) alanı birebir korunur — Test 75 ve Test 81
bunu kilitler.

### 48.3 Transposition table

**Depolama.** `SearchWorkspace` içinde dört paralel dizi: `_ttKey` (`ulong`), `_ttScore` (`float`),
`_ttDepth` (`byte`), `_ttFlag` (`byte`). Doğrudan eşleme: `slot = key & (capacity - 1)`.
Kapasite 2'nin kuvveti olmalı, en fazla 2²⁶. Çakışmada üzerine yazılır.

**Tembel ayırma.** `EnsureTransposition(capacity)` yalnızca kapasite **değiştiğinde** dizi ayırır.
Aynı kapasiteyle tekrar çağrıldığında hiçbir şey yapmaz → ısınma sonrası **0 bayt** allocation
(Test 80).

**Anahtar.**

```
key = s.hash ^ (depth · 0x9E3779B97F4A7C15) ^ (diceMask · 0xC2B2AE3D27D4EB4F)
diceMask = fold(remainingCount, remainingDice[0..remainingCount))
```

Zar maskesi **zorunludur**: `Zobrist` tabloları yalnızca tahta, toplanan taş, küp değeri, küp
sahibi ve sıra anahtarlarını içerir — **zar yoktur**. Aynı tahtaya farklı kalan zarlarla ulaşan
iki düğüm aynı `s.hash`'i üretir; maske olmadan TT yanlış değer döndürürdü.

**Boş yuva işareti.** `_ttDepth[i] == 0xFF` boş demektir (geçerli derinlik `0..MaxSupportedPly`).
`Array.Clear` derinliği 0 yapar ve 0 geçerli bir derinliktir; bu yüzden `ClearTransposition`
derinlik dizisini açıkça `0xFF` ile doldurur.

**Yalnızca EXACT — bilinçli sınırlama.** `LOWER`/`UPPER` bayrakları biçim olarak ayrılmıştır ama
bu motorda **kesme için kullanılmaz**. Gerekçe: `ChanceNode` 21 zar üzerinden **ağırlıklı ortalama**
alır. Bir sınır değerin ortalamaya girmesi ortalamayı da sınır yapar; sınırların yukarı
propagasyonu bu motorda güvenli değildir. Yalnızca **tam pencerede** (`alpha <= L && beta >= U`)
ve **kesme yapılmadan** hesaplanmış değerler saklanır → TT sonucu değiştirmez (Test 78, F6-24).

**Kökte kullanılmaz.** `isRoot` düğümünde TT okunmaz/yazılmaz; `RootCandidates` ve
`RootPolicyTarget` her çağrıda doldurulmalıdır.

**Temizleme.** `EnsureCacheConsistent` (değerlendirici `Version` veya `SettingsSignature` değişimi)
artık TT'yi de temizler. `SettingsSignature` = `MaxCandidatesInner · 2 | (UsePolicyOrdering ? 1 : 0)`
— yani **değeri etkileyen** ayarlar. `MaxCandidatesRoot`, `UseAlphaBeta`, `UseStar1` değeri
etkilemez, imzaya girmez.

**Sayaçlar.** `SearchResult.TranspositionHits` / `TranspositionStores`; `SearchWorkspace` içinde
`BeginSearch()` ile sıfırlanır.

### 48.4 Bearoff kesmesi

Yeni opsiyonel arayüz:

```csharp
public interface IExactValueEvaluator
{
	bool IsExactFor(ReadOnlySpan<sbyte> board);
}
```

`SearchNode` başında:

```csharp
if (d > 0 && exactEvaluator != null && exactEvaluator.IsExactFor(s.board))
{
	d = 0;
}
```

**Neden sonuç değişmez?** Saf yarışta (temas yok) optimal oyun DB'de çözülmüştür:

```
E(P) = max_m Σ_r w_r · (−E(P after m, then opponent rolls r))
```

Yani kesin değer, her derinlikteki aramanın **sabit noktasıdır**. `BearoffAwareEvaluator` yaprakta
kesin equity verdiği için depth 1, depth 2, … hepsi aynı değeri üretir; depth 0'a indirmek yalnızca
**düğüm sayısını** düşürür (Test 77: 3 939 → 12 düğüm, **328×**).

**Decorator kuralı.** `BearoffAwareEvaluator` `IExactValueEvaluator` uygular ve
`IsExactFor(board) = IsBearoffActive && IsSolvable(board)` döner. `MatchAwareEvaluator`
**uygulamaz**: `E → ME` dönüşümü tek skaler `E`'nin monoton fonksiyonu değildir, dolayısıyla
kesin bearoff equity'si dönüşümden geçirilemez.

### 48.5 Ölçümler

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

### 48.6 Ablasyon kararı — TT üretimde açılmaz

Test 82 gerçek kullanım biçimini ölçer: `SelfPlayAgent` workspace'i kararlar arasında **yaşatır**;
`Reset()` yalnızca model yeniden yüklenince çağrılır. (İlk denemede her kararda `Reset()`
çağrıldığı için TT hiç isabet üretmedi — ölçüm hatası düzeltildi.)

| Konfigürasyon | Değerlendirici | Düğüm | TT isabet | Süre |
|---|---|---|---|---|
| cache açık, TT kapalı | 91 203 | 92 392 | 0 | 3,546 s |
| ikisi de açık | 89 876 | 91 065 | 21 | 3,446 s |
| cache kapalı, TT açık | 93 501 | 94 753 | 84 | 3,534 s |

TT, eval cache'in üzerine yalnızca **%2,9** ekliyor; cache tek başına TT'den **%0,4** daha iyi.
Sebep: pahalı iş (yaprak değerlendirme + chance düğümü) zaten `UseEvalCache` tarafından
anahtarlanıyor ve tavla'da gerçek transpozisyon (aynı tahta + aynı zar + aynı derinlik) nadirdir.

v3 §9.5 "kazanç yoksa sadeleştirilir ve raporlanır" der. **Karar:** TT varsayılan olarak kapalı
kalır ve üretim yollarında (`SelfPlayAgent`, `GameOrchestrator`) **açılmaz**. Kod opt-in olarak
korunur — §9.3'ün zorunlu teslimatıdır ve Test 76/78/80 ona bağlıdır (F6-25).

### 48.7 Performans kapıları

| Metrik | Ölçülen | v3 §9.5 hedefi | Durum |
|---|---|---|---|
| p50 karar süresi (depth 2) | **0,1217 s** | ≤ 0,15 s | ✅ |
| p95 karar süresi (depth 2) | **0,7133 s** | ≤ 2 s | ✅ |
| Ortalama oyun (27 karar) | **5,24 s** | ≤ 5 s (kapı **değil**) | ⚠️ %5 aşım |
| Isınma sonrası allocation | **0 bayt** | 0 | ✅ |

Ortalama oyun süresi v3 §9.5'te açıkça **kapı değil** ilan edilir ("raporlanır"). 5,24 s,
5 s'lik raporlama hedefinin %5 üzerindedir; iki gerçek kapı (p50, p95) rahat geçilmiştir.

### 48.8 Alınmayan optimizasyonlar

| # | Öneri | Neden alınmadı |
|---|---|---|
| 1 | Sezgisel "E > 0,9 → kes" | v3 §9.5 [v3-DÜZELTME]: sonucu değiştirir, değişmez kuralı ihlal eder |
| 2 | TT `LOWER`/`UPPER` kesmesi | Chance katmanı ağırlıklı ortalaması sınır propagasyonunu güvensiz kılar (F6-24) |
| 3 | Depth 3 | v3 §9.6 kapsam dışı; vektör değerli expectiminimax gövde değişikliği gerektirir |
| 4 | Star2 / daha agresif aday kısıtı | Sonucu değiştirir; Aşama E kapsamı dışı |

### 48.9 Test tablosu

| # | Test | Tür | Durum |
|---|---|---|---|
| 75 | `Transposition_IsDisabledByDefault` | C# | ✅ |
| 76 | `Transposition_IsDeterministic` | C# | ✅ |
| 77 | `BearoffCutoff_ReducesNodes` | C# | ✅ |
| 78 | `Optimizations_MatchReference` | C# | ✅ |
| 79 | `Depth2_IsFastEnough` | C# | ✅ |
| 80 | `Search_ZeroAllocation_WithTT` | C# | ✅ |
| 81 | `Search_ExistingTestsUnchanged` | C# | ✅ |
| 82 | `EvalCache_TT_Ablation` | C# | ✅ |

**Doğrulama.** `ml/tests` **219/219** (3 yavaş/koşullu test atlanır),
`Backgammon.Tests` **268/268**, `Backgammon.Inference.Tests` **64/64**,
`Backgammon.UI.Tests` **85/85**. Aşama E testleri: 75, 76, 77, 78, 79, 80, 81, 82.
(268 sayısı Aşama F'nin `CubePowerTests` dosyasını — Test 83, 85, 86, 88 — da içerir.)

### 48.10 Yeniden üretim

```powershell
dotnet test Backgammon.Tests\Backgammon.Tests.csproj -c Release `
  --filter "FullyQualifiedName~SearchPowerTests" --logger "console;verbosity=detailed"
```

---

## 49. Faz 6 — Aşama F: küp ve maç ustalığı (perspektif sözleşmesi)

Bu bölüm Aşama F'de bulunan üç ölçüm/sözleşme hatasını ve bunların mimari sonucunu belgeler.
Ayrıntılı sayısal rapor `ml/artifacts/stage_f_cube.md`, karar kayıtları `ASSUMPTIONS.md`
F6-28/F6-29/F6-30, faz anlatımı `PHASES.md` §18'dir.

### 49.1 Perspektif sözleşmesi (tek doğru kaynak)

Ağın değer çıktısı **her zaman** şu anlama gelir:

```
V(vec(Q, p))  =  "p oyuncusunun, Q afterstate'inde (yani p hamlesini yaptıktan sonra) equity'si"
```

Bu sözleşme üç yerde aynı biçimde uygulanır ve **üçü de aynı olmak zorundadır**:

| Yer | Çağrı |
|---|---|
| Eğitim verisi | `SelfPlayRunner.VectorizeAfterMove(sequence, mover, dest)` |
| ER ölçümü | `ml/gnubg_er.py::score_afterstates` → `vectorize(..., perspective=turn)` |
| Arama | `BackgammonSearch.SearchNode` → `EvaluateBatch(list, 0, n, s.turn, ...)` |

`EquityCubeAdvisor` de bu sözleşmeye uymak zorundadır. F6-29 öncesi uymuyordu: afterstate'leri
`-perspective` ile değerlendirip işareti çeviriyordu. Ağ **antisimetrik olmadığı** için
(`mean |V(Q, p) + V(Q, −p)| = 0,65`) bu, ölçülebilir yanlılık üretiyordu.

**Kural.** Bir afterstate değerlendirilirken perspektif, **o afterstate'i üreten hamleyi yapan**
oyuncudur. Sıra değişimi yalnızca *sıra başı* (pre-roll) pozisyonlar için geçerlidir ve ağ bu
girdi dağılımını hiç görmediği için güvenilir değildir (bkz. 49.4).

### 49.2 `EquityCubeAdvisor.EvaluateDiceAveraged` — düzeltilmiş akış

```
for each of 21 dice pairs (weight 1 for doubles, 2 otherwise):
	scratch = state + dice
	GenerateAfterStates(scratch)            # yasal hamle yoksa AddPass
	partition in place: [0, m) non-terminal, [m, n) terminal
	EvaluateBatch(list, 0, m, perspective)  # ← F6-29: mover perspektifi, işaret çevirme YOK
	EvaluateDistributionBatch(list, 0, m, perspective)
	best = argmax over non-terminal of values[i]
		   ve terminal of ResultPoints[i] / cubeValue
	accumulate weight * bestValue, weight * dists[best] (kümülatif)
convert cumulative → exclusive via OutcomeDistribution.FromProbabilities
clamp equity to [-3, 3]
```

Terminal afterstate'ler değerlendiriciye **verilmez** (vektörleştirilemezler); yerinde bölümleme
bunu garanti eder. Terminal kayıt her zaman "sıra sahibi tüm taşlarını topladı" demektir, bu
yüzden `ResultType` doğrudan W/GW/BW olarak biriktirilir.

### 49.3 `ml/cube_bench.py::gnubg_view` — gnubg bakış açısı köprüsü

gnubg'nin Python API'si `cubeinfo['move']` alanını **yok sayar** ve her zaman `anBoard[1]`'i
sırada kabul eder (F6-28). Bu yüzden köprü, hamleyi yapan oyuncuyu fiziksel olarak `anBoard[1]`'e
taşır:

```python
def gnubg_view(case):
	board = to_gnubg_board(case)          # mapB: satır 0 = Beyaz, satır 1 = Siyah
	score = (case["whiteScore"], case["blackScore"])
	owner = gnubg_owner(case["cubeOwner"], case["cubeValue"])
	if case["turn"] == 1:                 # hamle yapan Siyah → satır 1'e taşı
		board = [board[1], board[0]]
		score = (score[1], score[0])
		if owner >= 0:
			owner = 1 - owner
	return board, score, owner
```

`cubeinfo` her zaman `move=1` alır. Metin protokolü (`ml/gnubg_er.py::GnubgSession`) bu köprüyü
**kullanmaz**; `set turn 0|1` sırayı doğru okur ve ER ölçümü etkilenmemiştir.

### 49.4 `singleRecord` neden üretimde kullanılmaz

`EvaluateSingleRecord` **sıra başı** pozisyonu tek kayıt gibi değerlendirir. Vektörleştirici
sıranın kimde olduğunu kodlamaz; ağ yalnızca afterstate gördüğü için sıra başı pozisyonu "rakip
sırada" gibi okur ve equity'yi sistematik olarak **düşük** tahmin eder (ölçüldü: ortalama −0,56,
medyan −0,52). Bu yol `CubeAdvisorOptions.DiceAveraged = false` ile Faz 5 davranışını birebir
korumak için durur; varsayılan `true`'dur.

### 49.5 `EquityCubeAdvisor.Decide` — rakip işbirliği yapmaz

Maç oyununda çiftleme kararı, çiftlemeden sonra gerçekleşecek değeri tahmin etmek zorundadır.
Rakip kendi equity'sini **maksimize** eder, yani bizimkini **minimize** eder:

```
doubleValue = Math.Min(doubleTake, doublePass)   // F6-30; öncesi Math.Max idi
```

`Math.Max`, rakibin bizim için iyi olanı seçeceğini varsayar; bu, danışmanı sistematik olarak
fazla iyimser yapıyordu (32 fazla çiftlemenin 19'u buradan geliyordu). `tooGood` da sıkılaştırıldı:
`doublePass > doubleTake && noDouble > doubleTake` — rakip pas verdiğinde biz yine 1 puan
kazanırız, bu yüzden "pas daha iyi" tek başına "çiftlemek anlamsız" demek değildir.

Bu düzeltme yalnızca **çiftleme** kararını etkiler; kabul kararı ve equity tahmini değişmez.
Ölçümde tam olarak bu görüldü: çiftleme uyumu 73,68 % → **84,96 %**, kabul uyumu ve equity
metrikleri **birebir aynı** kaldı.

### 49.6 Ölçüm sonucu

gnubg 0-ply, 133 geçerli pozisyon, `diceAveraged`:

| Metrik | Faz 5 taban | Aşama F sonu |
|---|---|---|
| Çiftleme uyumu | 52,27 % | **84,96 %** |
| Kabul/ret uyumu | 61,36 % | **88,72 %** |
| Her iki karar uyumu | 46,97 % | **81,20 %** |
| Equity korelasyonu | — | **0,8330** |
| Equity ortalama \|Δ\| | 1,2063 | **0,3738** |

v3 §13.3 kapıları: çiftleme uyumu ≥ %75 → **geçildi**; ortalama \|Δ\| < 1,2063 → **geçildi**.

### 49.7 Ders — ölçüm kurulumu sonucu belirler

Aşama F'de dört ayrı "model kötü" görünen bulgu, aslında **ölçüm hattı** hatasıydı:

1. F6-16: ısınmasız 6 oyunluk koşu CUDA'yı yanlışlıkla 1,47× kazanan gösterdi (gerçek: 0,24×).
2. F6-27: her kararda `ws.Reset()` transposition table isabetini sıfırladı; TT "işe yaramaz"
   göründü.
3. F6-28/F6-29: gnubg bakış açısı ve danışman perspektifi yanlıştı; küp korelasyonu 0,11
   göründü (gerçek: 0,83).
4. F6-30: çiftleme karşılaştırması rakibin işbirliğini varsayıyordu; çiftleme uyumu 73,68 %
   göründü (gerçek: 84,96 %).

**Kural.** Üçüncü taraf bir hakemle karşılaştırma yapılırken **bakış açısı sözleşmesi** ayrı bir
doğrulama adımı olarak ele alınır: hakemin API'si, bilinen bir pozisyonda satırları takas ederek
sınanır ve sonucun işaret değiştirdiği görülmeden ölçüme güvenilmez. Aynı şekilde, bir karar
kuralı yazılırken "karşı taraf ne yapar?" sorusu **açıkça** cevaplanır; `max`/`min` seçimi
varsayıma bırakılmaz.

### 49.8 Dogrulama

```
ml/tests                     550/550  (3 yavas/kosullu test atlanir)
Backgammon.Tests             285/285
Backgammon.Inference.Tests    64/64
Backgammon.UI.Tests           85/85
```

Asama F C# testleri: 83, 85, 86, 88 (`Backgammon.Tests/Cube/CubePowerTests.cs`).
Olcum testleri (84, 87, 89) `ml/tests/test_stage_f.py` icinde yasar.
## 50. Aşama H — Kapanış ve ölçüm hattının son dersi

Aşama H kod üretmez. Ürettiği şey **ölçüm** ve **kayıt**tır: `ml/artifacts/stage_f_faz6.md`
(Faz 6 kapanış raporu), PHASES.md §19, ASSUMPTIONS.md F6-31.

### 50.1 Yeni ölçüm yüzeyi

| Bileşen | Sözleşme |
|---|---|
| `ml/calibration_bench.py` | gnubg **metin protokolü** ile kalibrasyon; `measure_position` ile aynı perspektif |
| `Backgammon.MatchBench bench` | ONNX çıkarım throughput'u; kova 1…2048, `--cuda 0\|1`, JSON çıktı |
| `Backgammon.MatchBench dump-afterstates` | Kalibrasyon girdisi (afterstate + `ourValue` + `perspective`) |

`ml/calibration_bench.py` bilinçli olarak `ml/afterstate_bench.py`'den **ayrı** bir dosyadır.
Faz 5 betiği gnubg'nin Python API'sini kullanıyordu; o yol bu projede güvenilir değil
(F6-28). Yeni betik metin protokolünü kullanır, pip sayılarını doğrular ve perspektif
sözleşmesini `ml/gnubg_er.py::measure_position` ile birebir aynı uygular.

### 50.2 F6-31 — aynalı tahta

Faz 5'in kalibrasyon ölçümü tahtayı gnubg'ye aynalanmış veriyordu:

```python
# HATALI (Faz 5)
row0 = [max(board[i], 0) for i in range(1, 25)] + [max(board[0], 0)]
row1 = [max(-board[24 - i], 0) for i in range(24)] + [max(-board[25], 0)]

# DOGRU
row0 = [max(board[24 - i], 0) for i in range(24)] + [max(board[0], 0)]
row1 = [max(-board[1 + i], 0) for i in range(24)] + [max(-board[25], 0)]
```

Hatalı sürüm White'ın pullarını 24→1 sırasına diziyor, yani tahtayı ters çeviriyordu.
Simetrik olmayan her pozisyonda bu, **başka bir pozisyonu** değerlendirmek demektir.

| Metrik | Faz 5 (hatalı) | Faz 6 (doğru) |
|---|---|---|
| Eğim | 0,0874 | **0,6601** |
| Korelasyon | +0,2431 | **+0,8989** |
| MAE | 0,8014 | **0,2755** |
| Std oranı | 2,78 | **1,3617** |

Faz 5'in "korelasyon 0,24" rakamı modelin kalitesi değildi. Gerçek korelasyon 0,90.
Buna karşılık eğim 0,66 ve MAE 0,28 hâlâ kapı dışında: model gnubg'ye göre sistematik
olarak **düşük** (sapma −0,1547) ve **fazla yayılı** (std oranı 1,36). Bu, Faz 6'nın
kalan gerçek açığıdır.

### 50.3 Ders — §49.7'nin devamı

§49.7 "ölçüm kurulumu sonucu belirler" diyordu ve dört örneği vardı. F6-31 **beşinci**
örnektir ve en sinsi olanıdır: hata ne API sözleşmesinde ne karar kuralında, **tahta
dönüşümündeydi**. Ne parite testi ne de tip denetimi bunu yakalar; yalnızca **elle
doğrulanmış tek bir pozisyon** yakalar.

**Kural (yeni).** Üçüncü taraf bir hakeme tahta veren her dönüşüm fonksiyonu, en az bir
**simetrik** ve bir **asimetrik** pozisyonla, beklenen işareti ve büyüklüğü önceden
yazılarak sınanır. Simetrik pozisyon aynalamayı, asimetrik pozisyon işaret hatasını
yakalar. Bu iki prob, `ml/cube_bench.py::to_gnubg_board`'un doğru olduğunu kanıtlayan
probun aynısıdır.

### 50.4 Kapanış durumu

| Ölçüm | Değer | Kapı |
|---|---|---|
| gnubg ER 2-ply (200 poz.) | 0,0740 | hedef < 0,02 → tutmadı |
| gnubg ER 0-ply (200 poz.) | 0,0972 | — |
| gnubg ER 3-ply (200 poz.) | ölçülemez (F6-32) | hedef < 0,01 → ölçülmedi |
| Faz 5 `v5.onnx` karşısında (1 500 oyun) | %99,67 | > %50, p < 0,05 → geçti |
| Kalibrasyon eğimi | 0,6601 | 0,85–1,15 → **kaldı** |
| Kalibrasyon korelasyonu | +0,8989 | ≥ 0,75 → geçti |
| Kalibrasyon MAE | 0,2755 | ≤ 0,15 → **kaldı** |
| Kalibrasyon std oranı | 1,3617 | 0,7–1,4 → geçti |
| Küp çiftleme uyumu | %84,96 | ≥ %75 → geçti |
| Küp ortalama \|Δ\| | 0,3738 | < 1,2063 → geçti |
| Arama allocation | 0 bayt | 0 bayt → geçti |
| Depth 2 p95 (sentetik değerlendirici) | 0,7133 s | ≤ 2 s → geçti (F7-09: gerçek ONNX ile 4,50 s) |
| ONNX CPU kova 128 | 237 708 poz/sn | ≥ 700 000 → belgelenmiş sapma |
| ONNX CUDA kova 2048 | 875 580 poz/sn | ≥ 1 200 000 → belgelenmiş sapma |

Throughput kapıları `small` mimarisinde (221-128-64) ölçülmüştü; üretim modeli artık
`medium` (221-256-256-128), yani 4,5× daha ağır. Aynı donanımda `small` v1 671 335,
`small` v2 517 817 veriyor — kapılar mimariyle birlikte ölçeklenmemiş.

**F7-09 düzeltmesi.** Yukarıdaki "depth 2 p95 0,7133 s" satırı **sentetik**
`HashEvaluator` ile ölçülmüştü; gerçek ONNX modeliyle aynı yapı **4,4972 s** veriyor
(`medium`, 30 pozisyon, aday 4/4, TT 2²⁰). Yani "depth 2 p95'i 0,71 s'de tutmaya
fazlasıyla yetiyor" cümlesi **yanlıştır**. Gerçek şudur: maliyet ONNX **çağrı
sayısıyla** doğrusal büyür (~0,35 ms/çağrı, kova boyutundan bağımsız) ve depth 2
7 056 yaprak şans düğümü üretir. Üretimde kullanılabilir derinlik **depth 1**'dir
(p95 0,0902 s). Ayrıntı: ASSUMPTIONS.md F7-09.

**"3-ply" satırı neden ölçülemez (F6-32).** gnubg'nin `eval` komutu, `set evaluation
chequerplay evaluation plies N` ayarından **bağımsız** olarak yalnızca `static` (0-ply),
`1 ply` ve `2 ply` satırlarını basar. `ml/gnubg_er.py::_equity_at` istenen sütunu
bulamayınca sıralamanın son anahtarına düşüyordu; `(k == "static", k)` anahtarıyla bu
**`static`**'tir. Yani `--plies 3` çalıştırması farkında olmadan **0-ply** değerini okudu.
Kanıt: `--plies 0` ölçümü `--plies 3` ile 200/200 pozisyonda birebir aynı (0,097225).
Gerçek merdiven **0-ply 0,0972 → 2-ply 0,0740**, yani model hakem güçlendikçe iyileşiyor.
Sessiz geri düşüş kaldırıldı: `MAX_EVAL_PLIES = 2`, aksi halde `ValueError`; `er_harness
measure` desteklenmeyen derinlikte çalışmadan çıkış kodu 2 döner. Gerçek 3-ply hakem
`hint` protokolü + hamle→afterstate eşlemesi gerektirir (gnubg `hint` `plies` ayarına
uyar) ve Faz 7'nin ölçüm hattı işidir.

### 50.5 Dogrulama

```
ml/tests                     550/550  (3 yavas/kosullu test atlanir)
Backgammon.Tests             285/285
Backgammon.Inference.Tests    64/64
Backgammon.UI.Tests           85/85
```

Toplam **974**. Asama H kapanistan sonra F6-32 icin **2** regresyon testi ekledi
(`test_equity_at_rejects_unsupported_ply`, `test_max_eval_plies_matches_gnubg_contract`):
222 → **224**. Faz 7 Asama A alti yeni pytest dosyasi ve `EquityGoldenTests` ekledi:
224 → **550** (pytest), 268 → **275** (C# cekirdek). `ml/tests/test_docs_consistency.py`
bolum numaralarinin artan ve benzersiz olmasini, test sayilarinin tutarliligini ve atif
edilen yollarin varligini korumaya devam ediyor.

## 51. Faz 7 — ölçüm hattı ve kapasite kararı

Faz 7'nin mimari katkısı yeni bir ağ ya da arama değil, **ölçüm hattının
sözleşmeye bağlanması**dır. Bu bölüm, hattın bileşenlerini ve Aşama B'nin
kapasite kararını kaydeder.

### 51.1 Ölçüm hattı bileşenleri

| Bileşen | Sözleşme |
|---|---|
| `ml/er_power.py` | `required_n`, `sigma_ci`, `power_curve`; güç hesabı **üst güven sınırından** |
| `ml/gnubg_hint.py` | `hint` hakemi; hamle filtresi genişletme, perspektif çevirme, sansür tespiti |
| `ml/measure_integrity.py` | Dört bağımsız doğrulama probu; biri düşerse ölçüm hattı durur |
| `ml/proof_corpus.py` | 2 000 pozisyon, SHA-256 dondurulmuş |
| `ml/human_ladder.py` | 7 basamaklı merdiven; ölçülmeyen basamak `unmeasured` |
| `ml/critical.py` | Kritik karar maskesi + ağırlık; `degenerate` bayrağı |
| `ml/capacity_bench.py` | Profil paritesi, throughput, iki bacaklı karar kuralı |
| `ml/export_ckpt.py` | Checkpoint → ONNX (F7-10) |
| `Backgammon.MatchBench decision-latency` | Gerçek ONNX ile depth-N p50/p95 |

**Kural.** Hiçbir sayı kaynağı yazılmadan rapora girmez. Her ölçüm satırı
`measured` / `literature` / `unmeasured` etiketlerinden birini taşır.

### 51.2 Hakem sözleşmesi (F7-01…F7-04)

| Derinlik | Yöntem | Gerekçe |
|---|---|---|
| 0, 1, 2 | `eval` | `hint@2` ≠ `eval@2` (F7-04); `eval` %100 kapsama |
| 3, 4 | `hint` + hamle→afterstate eşlemesi | `eval` 2-ply'da tavan yapar (F6-32) |

`hint` kullanıldığında hamle filtresi **her** `level in range(plies)` için
`1000 0 0.0` yapılır (F7-01) ve hamle notasyonu hamleyi yapanın perspektifinden
mutlak koordinata çevrilir (F7-02). `hint` en fazla 10 hamle yazdırdığı için
3-ply ve üzeri **sansürlüdür** (F7-03): kapsama %80–92, alt sınır.

### 51.3 Kapasite kararı — `medium` kalır

Bölüm 5.2 iki bacak ister: (a) `large` VAL-ER kazancı ≥ %15, (b) `large` depth 2
p95 ≤ 2 s. Ölçüm (6 shard, 3 000 adım, tohum 11, CPU):

| Profil | Parametre | VAL-ER | SE | depth 2 p95 |
|---|---|---|---|---|
| `medium` | 156 423 | **0,0640** | 0,0119 | 4,4972 s |
| `large` | 642 567 | **0,0664** | 0,0120 | 13,6816 s |

(a) **tutmadı** — `large` %3,7 daha *kötü*, gürültü eşiğinin (0,0025) altında ve
işareti ters. (b) **tutmadı** — 6,8×. Karar: **`medium` kalır, bütçe büyümez.**

**Mimari sonuç.** Kapasite artışı gündemden çıkmıştır. Kalan kaldıraçlar:
üretim derinliği (depth 1), yaprak-cephe toplu değerlendirmesi (F7-09), kritik
karar ağırlığı (politika başlığı %26 kritik), açılış çeşitliliği (Test 97).

### 51.4 F7-10 — eğitim çıktısı sözleşmesi

`ml/train_v2.py` ONNX'i her iterasyonun **başında** aktarır (self-play N-1
modelini kullanmalıdır). Sonuç: koşu sonundaki model yalnızca
`checkpoints/ckpt_vN.pt` içindedir ve `--iterations 1` koşusunda `model_v1.onnx`
**rastgele başlangıçtır**. `ml/export_ckpt.py` bu boşluğu kapatır.

| Model | VAL-ER |
|---|---|
| `model_v1.onnx` (eğitim öncesi) | 0,2631 |
| `model_v1_trained.onnx` (eğitim sonrası) | **0,0640** |

**Kural (yeni).** Bir eğitim betiğinin çıktı sözleşmesi, **hangi dosyanın hangi
ana ait olduğunu** açıkça yazmalıdır. "Eğitim bitti" ile "eğitilmiş model diskte"
aynı şey değildir.

### 51.5 Doğrulama

```
ml/tests                     2354/2355  (1 bilinen önceden var olan hata; 3 yavaş/koşullu test atlanır)
Backgammon.Tests             349/349
Backgammon.Inference.Tests   135/135
Backgammon.UI.Tests           94/94
```

Toplam **2933**.
`test_capacity_bench.py` 48, `test_export_ckpt.py` 12) ve `StageBDataQualityTests` (9)
ekledi. B3 kararı dört dosya daha ekledi: `test_distill.py` (34), `test_calibrate.py` (32),
`test_critical.py` içindeki 20 marj testi ve `ProductionDepthTests` (10).
550 → **749** (pytest), 64 → **83** (inference).

## 52. Faz 7 — B3 kapsam daraltması: üretim derinliği 1, kalibrasyon önceliği

**Tarih:** 2026-11-17. Aşama B ölçümü `large`'ı eledi (`−%3,7` kazanç, depth 2
p95 13,68 s). Kullanıcı **B3** yolunu onayladı: `medium` kalır, bütçe 1,5 ay,
**ER hedefi ≤ 0,02**, şampiyon iddiası düşer.

### 52.1 Üretim derinliği sabitlendi

`SearchSettings.ProductionDepthPly = 1` (F7-09/F7-15). Gerçek ONNX modeliyle
ölçülen karar gecikmesi:

| Model | Derinlik | p50 | p95 | ONNX çağrısı/karar |
|---|---|---|---|---|
| `medium` | 1 | 0,0233 s | **0,0902 s** | 85 |
| `medium` | 2 | 2,0300 s | 4,4972 s | 6 028 |
| `large` | 1 | 0,0718 s | 0,2598 s | 85 |
| `large` | 2 | 6,5306 s | 13,6816 s | 5 948 |

Maliyet **çağrı sayısıyla** doğrusaldır (~0,35 ms/çağrı, kova boyutundan
bağımsız): depth 2, 84×84 = 7 056 yaprak şans düğümü üretir. Depth 1 bütçenin
**%4,5**'idir.

`SelfPlayConfig.Validate` artık `DepthPly > 1` için `ArgumentException` atar;
`Backgammon.MatchBench decision-latency` varsayılanı 1'dir. Depth 2 **silinmedi**:
çevrimdışı damıtma öğretmeni (depth 3) üretim kapısına tabi değildir.

### 52.2 Kritik karar maskesi onarıldı (Test 98)

Değer kafasının `|equity| >= 0,5` maskesi para oyununda **dejenere**ydi (hedef
equity her zaman ±1). Yeni ölçüt, shard kararının `q` alanından türetilen
**karar marjı** ve **arama değeri**dir:

| Ölçüt | Kritik oran | Etkin oran | Dejenere? |
|---|---|---|---|
| Eski: `\|equity(y)\| >= 0,5` | **%100,0** | %100,0 | **evet** |
| Yeni: `\|best_equity\| >= 0,5` **ve** `marj <= 0,05` | **%33,3** | %88,9 | hayır |

`ExclusiveSamples` artık `margin` ve `best_equity` taşır (probe `.npz`'ye de
yazılır). `build_report` `criterion` alanı döndürür; eski yola düşerse
`criterion = "equity"` + `degenerate = true` yazar.

### 52.3 Kalibrasyon önceliklendirildi

`ml/calibrate.py` CAL/VAL bölmesi yapar (Kural 10: onarım **yalnızca CAL**'da
öğrenilir) ve VAL'de öncesi/sonrası verir:

| Metrik | Öncesi | Sonrası | Kapı | Sonuç |
|---|---|---|---|---|
| Eğim | 0,6447 | **0,9584** | 0,85–1,15 | geçti |
| Korelasyon | +0,9022 | +0,9022 | ≥ 0,75 | geçti |
| MAE | 0,2641 | **0,1782** | ≤ 0,15 | **KALDI** |
| Std oranı | 1,3993 | **0,9414** | 0,7–1,4 | geçti |

Affine onarım `hedef ~ 0,6727 * tahmin + 0,1402`. **Korelasyon değişmez** —
doğrusal dönüşüm Pearson korelasyonunu değiştirmez. MAE kapı dışında kaldığı
için post-hoc onarım **yetmiyor**; `L_cal` yeniden eğitimi (Aşama D) zorunlu ve
**öncelikli**.

### 52.4 Damıtma hacmi tavana bağlandı

`ml/distill.py`: `volume = min(500 000, floor(72 saat × karar/sn))`. Varsayılan
modelde (4,07 s/karar, 8× paralel → 1,9656 karar/sn) 500 000 karar **70,7 saat**.
Tavan aşılırsa koşu **iptal edilmez**, hacim **tavana kadar** düşer. `DEC_DISTILLED = 16`
shard bayrağı v1 okuyucusunda **bilinmeyen** bayrak olarak yok sayılır; shard
biçimi değişmez.

### 52.5 Hedef yeniden tanımı

Hamle kalitesi hedefi **ER ≤ 0,02**'dir (gnubg 4-ply, tek taraflı %95 GA üst
sınırı). Bölüm 4.4'ün birinci koşulu (`GA üst ≤ 0,005`) **uygulanmaz**; Ek B'nin
1. satırı **yazılmaz**. Güç hesabı 0,02 için: σ̂ = 0,109072 → **n = 81** (iki
taraflı) / **115** (tek taraflı); σ̂_üst = 0,124178 → **n = 134**. Bu, 1 670
pozisyonluk kanıt ölçümünü gereksiz kılar.

## 53. Faz 7 — Aşama C: arama damıtma hattı

**Tarih:** 2026-11-17. **Durum:** hat tamam, Test 102 kapısı güçsüz (başarısız).

### 53.1 Sözleşme

`SearchSettings.DistillMode` açıkken arama, kök değeri `SearchResult.RootValue`
(`OutcomeDistribution?`) olarak döndürür. `SelfPlayConfig.DistillMode` derinlik
kuralını **tersine çevirir**: damıtma `DepthPly > 1` ister, damıtmasız koşu
`DepthPly > 1`'i yasaklar (F7-15). `ShardDecisionFlags.Distilled = 16` öğretmen
kararlarını işaretler; shard sürümü **1** kalır ve bilinmeyen bayraklar yok
sayılır.

### 53.2 Veri hedefi

| Hedef | Alan | Not |
|---|---|---|
| Politika | `q` | öğretmenin seçtiği aday dizini |
| Değer | `searchValue` | `SearchResult.EvaluationScore` (skaler equity) |

Shard 6 sınıflı dağılım **taşımaz**; bu yüzden damıtma kolunda değer kafası
çapraz entropi ile değil **equity regresyonu** ile eğitilir ve kalibrasyon
terimi kapatılır (F7-17). Sonuç: `buffer CE` / `equity MAE` sütunları kollar
arasında **karşılaştırılamaz**; tek ortak ölçüt VAL-ER'dir.

### 53.3 Ölçüm

| Kol | Oyun | Derinlik | Karar | Süre | VAL-ER | SE |
|---|---|---|---|---|---|---|
| Kontrol | 20 | 1 | 1 128 | 19,13 s | 0,0883 | 0,0153 |
| Damıtma | 20 | 2 | 1 048 | 1 034,26 s | 0,0602 | 0,0120 |

Kazanç 0,3182, GA [-0,0351; 0,6715] → **kapı başarısız** (güçsüz, reddedilmedi).
Gerekli n: %80 güç için 264, tam %25 kazanç için 427 pozisyon; koşu 70 kullandı.

### 53.4 Ders

`ml/train_v2.py` ONNX'i iterasyonun **başında** yazar (F7-10). Tek iterasyonluk
koşuda `model_v1.onnx` eğitilmemiş ağırlıktır; iki kol bu yüzden bayt bayt aynı
dosya üretti. Doğru yol `ml/export_ckpt.py` ile `ckpt_vN.pt` → ONNX'tir. Aynı
sınıf hata (F6-32, F7-04, F7-10, bu) **dördüncü** kez görüldü: ölçüm hattının
hangi dosyayı okuduğu açıkça yazılmadıkça sessizce yanlış sayı üretiliyor.

---

## 54. Pipeline sağlığı teşhisi (`ml/pipeline_health.py`)

### 54.1 Amaç

"Model kötü" tek bir sayı değildir. Bir model PipBot'u %99,5 yenip yine de
bozuk bir değer kafasına sahip olabilir. Bu ikisi aynı anda doğruysa, daha
büyük ağ **daha emin bir şekilde yanlış** olur. `ml/pipeline_health.py` bu
ayrımı ölçülebilir kılar: yedi bağımsız kapı, tek teşhis.

### 54.2 Yapı

| Öğe | Görev |
|---|---|
| `Gate` | Tek kapının değeri, geçti/düştü, notu |
| `TargetSpread` | TD hedefi vs terminal değer saçılımı (`G7`) |
| `HealthReport` | Kapı listesi + `verdict` + `strength_gap` |
| `gate_*` | Yedi saf fonksiyon (her biri `None` → `olculmedi`) |
| `target_spread` | İki diziden saçılım özeti |
| `spread_from_shards` | Shard → `V_hat` → TD(λ) hedefi → `TargetSpread` |
| `calibration_from_artifact` | Düz ve `before`/`after` biçimlerini okur |
| `pip_win_rate_from_artifact` | `--eval-json` çıktısından PipBot oranı |
| `er_from_artifact` | ER ölçüm JSON'undan ortalama |
| `diagnose` | Artifact'lar → `HealthReport` |
| `build_markdown` | İnsan-okur rapor |

### 54.3 Model yükleme (F7-20)

`ml/model.py::build_model` imzası `build_model(in_dim, h1, h2, *, seed,
output_version, profile)` şeklindedir — **profil adı tek başına geçilemez**.
`spread_from_shards` bu yüzden `CAPACITY_PROFILES[profile][:2]` ile `h1`/`h2`
türetir ve `output_version=2` verir. Ayrıca `BackgammonNetV2` **6 sınıflı
olasılık** döndürür; `replay._predict_values` ise **skaler** bekler. Bu yüzden
model `_EquityValueModel` ile sarılır: `probs @ EQUITY_WEIGHTS` (F7-17 ile aynı
kural). `--model` verilmezse `_ZeroValueModel` kullanılır (`V_hat = 0`).

### 54.4 Teşhis kuralı

`G1` düşerse `temel`; `G1` geçip `G2`/`G3`/`G4`/`G5`/`G7`'den biri düşerse
`pipeline`; hepsi ölçülmüş ve geçmişse `saglikli`; aksi halde `bilinmiyor`.
`G6` (ER) yalnızca `strength_gap` işaretini etkiler. CLI çıkış kodları:
0 `saglikli`, 1 `pipeline`, 2 `temel`, 3 `bilinmiyor`.

### 54.5 Ölçülen sonuç

`G1` 0,9950 **geçti**; `G2` 0,6743, `G3` 0,2683, `G5` 1,3371 **düştü**;
`G4` 0,9016 ve `G7` 3,0227 **geçti**; `G6` 0,0740 **düştü** → teşhis
**`pipeline`**. Ölçek büyütmek bu teşhis altında yanlış kaldıraçtır.

## 55. gnubg öğretmen hattı — politika damıtma

### 55.1 Neden değer kafası yetmez

ER **politika** başı argmax ile ölçülür:
`er_harness` → `gnubg_er.score_afterstates(criterion="policy")` →
`OnnxScorer.logits` → `argmax`. Değer kafası (`probs @ EQUITY_WEIGHTS`) bu
karar yolunda **hiç okunmaz**. Bu yüzden değer kafasını eğitmek ölçülen ER'yi
tanımı gereği değiştirmez. Ölçüm bunu doğruladı: değer kafası MAE 0,0072 /
korelasyon 0,9996 ile eğitildi, ER 0,0740 → 0,0708 (%4).

### 55.2 Hat

```
refgen.random_positions  ->  (board, turn, dice, wo, bo)
        |
        v
afterstate_case()        ->  yasal afterstate'ler, SIRALI (deterministik)
        |
        v
HintReferee.hint()       ->  gnubg 2-ply hamle listesi
        |
        v
gnubg_hint.map_hints()   ->  hamle -> afterstate indeksi
        |
        v
best_index = argmax(equity)  ->  POLITIKA HEDEFI
        |
        v
train_policy_head()      ->  CE(logits, best) + 0,5 * MSE(equity(best), y)
```

### 55.3 Determinizm sözleşmesi

`tools.reference_gen.legal_after_states` bir **küme** döndürür. Küme sırası
koşular arası değişebilir; sıralanmazsa `best_index` etiketleri kayar ve eğitim
**sessizce** bozulur. `afterstate_case` bu yüzden `sorted(keys)` kullanır ve
`test_127j_afterstate_case_sorted` bunu kilitler. Bu, F6-31/F6-32 sınıfındaki
sessiz hataların önlenmesidir.

### 55.4 Veri yapıları

| Tip | Alanlar | Not |
|---|---|---|
| `PolicyPosition` | `vectors`, `best_index`, `best_equity`, `turn`, `dice`, `best_move`, `candidates`, `mapping_failures` | Tek pozisyonun aday kümesi |
| `PolicyDataset` | `x` [M, 221], `offsets` [N+1], `best` [N], `y` [N], `meta` | Ragged; `candidates(i)` dilim döndürür |
| `_pad_policy` | `x` [N, L, 221], `mask` [N, L], `width` | Eğitim için doldurma |

`offsets` şeması seçildi çünkü aday sayısı pozisyondan pozisyona değişir
(ölçümde ortalama 22,4, en fazla 346). Sabit genişlikli doldurma bellek
israfı olurdu; `offsets` + `mask` hem kompakt hem geri alınabilir.

### 55.5 Kayıp

`L = CE(logits_masked, best) + value_weight * MSE(equity(best_probs), y)`

`logits` maske ile `-1e9`'a çekilir (yasal olmayan adaylar). `value_weight`
varsayılan **0,5**: politika ana hedeftir, değer yalnızca destek olur. Değer
terimi tamamen kaldırılsaydı `probs` kafası serbest kalır ve `equity` çıktısı
anlamsızlaşırdı; bu yüzden küçük ama sıfır olmayan bir ağırlık kullanılır.

### 55.6 Ölçülen sonuç

2 000 pozisyon / 4 000 adım / lr 3e-4 / batch 64 → eğitim top-1 1,0000
(**ezber**), VAL-ER **0,0740 → 0,0533** (%28,0 nokta tahmini, SE 0,0108).
Eşleştirilmiş test (§57) GA95'i [−0,0062; +0,0414] verir: sıfırı dışlamıyor.
Karar **`belirsiz`** — nokta tahmini kanıt değildir.

### 55.7 Lisans

gnubg **GPL**'dir. Etiketler yalnızca araştırma/ölçüm içindir; ürün dağıtımı
öncesi lisans netleştirilmelidir (`gnubg_distill.LICENSE_NOTE`).

## 56. Maç gücü analizi

### 56.1 Amaç

Her iddiayı **gerekli n** ve **saptanabilir en küçük fark** olarak yazmak.
Hiçbir sayı iddia değildir.

### 56.2 Formüller

| Ölçüm | Formül |
|---|---|
| Kazanma oranı yarım genişlik | `z * sqrt(p(1-p)/n)` |
| Gereken n (tek örnek) | `ceil(z^2 p(1-p) / hw^2)` |
| İki oran testi (kol başına) | `(z_a sqrt(2 p̄(1-p̄)) + z_b sqrt(p0(1-p0)+p1(1-p1)))^2 / Δ^2` |
| ppg yarım genişlik | `z σ / sqrt(n)` |
| Gereken n (ppg) | `ceil((z σ / hw)^2)` |
| İki ortalama testi (kol başına) | `2 (z_a + z_b)^2 σ^2 / Δ^2` |

### 56.3 Ölçülen sonuçlar (p = 0,55, σ = 2,4, n = 400)

| İddia | Gereken n |
|---|---|
| Kazanma oranı ±0,05 | 381 |
| ppg ±0,10 | 2 213 |
| ppg ±0,05 | 8 851 |
| Şampiyonu yenme (kol başına) | 1 565 |
| ppg farkı (kol başına) | 9 042 |

400 oyunda yarım genişlik **0,0488** (p = 0,55) / **0,0490** (p = 0,50).
İncelemenin örneği olan 0,005'lik fark bunun **1/10'u** → **ölçülemez**.

### 56.4 Karar kuralı

`hw > claimed_delta` ise rapor `notes` içinde `olculemez` ve oran `x` yazar.
Sessizce yazmak yasaktır. `CLAIMED_DELTA = 0,005` (incelemenin örneği).

### 56.5 Sınırlar

* σ_ppg = 2,4 **tahmindir**; `--sigma` ile gerçek değer verilmelidir.
* İki oran/ortalama testleri **bağımsız** örnek varsayar; seri korelasyon
  gerçek gerekli n'i büyütür → sayı bir **alt sınırdır**.
* MET (`mwc_from_met`) yalnızca **okunur**; küp stratejisi ölçülmez.

## 57. Eşleştirilmiş ER testi

### 57.1 Neden

`er_harness measure` iki farklı modeli **aynı** korpus üzerinde ölçer. Bu,
eşleştirilmiş (paired) test yapmayı mümkün kılar: pozisyon zorluğundan gelen
varyans farkta **sadeleşir**. Bağımsız iki örnek testi bu varyansı taşır ve
gereksiz yere güçsüzdür.

### 57.2 API

| Fonksiyon | İmza | Döndürdüğü |
|---|---|---|
| `load_er_losses` | `(path: Path) -> dict[str, float]` | pozisyon adı → `equityLoss` |
| `paired_loss_test` | `(before, after, *, z=1.96) -> dict` | `n`, `meanDiff`, `sd`, `se`, `t`, `ciLow`, `ciHigh`, `excludesZero` |
| `parse_arm` | `(text: str) -> (str, Path)` | `"etiket=yol"` ayrıştırma |
| `distill_verdict` | `(..., paired=None) -> str` | `paired` sıfırı dışlamıyorsa `belirsiz` |

`meanDiff = mean(before − after)`; **pozitif** değer iyileşme demektir.
`excludesZero` yalnızca %95 GA sıfırı dışlıyorsa `True` olur.

### 57.3 Karar kuralı

```
er_after <= target                      -> pipeline
paired verildi ve !excludesZero         -> belirsiz   (VERDICT_UNPROVEN, çıkış 4)
er_after <= er_before * (1 - min_gain)  -> kismi
aksi halde                              -> kapasite
```

`paired` verilmediğinde eski nokta-tahmini kuralı geçerlidir; bu geriye dönük
uyumluluk içindir, **tercih edilen yol `paired` vermektir**.

### 57.4 Rapor bölümleri

`build_markdown` iki yeni bölüm üretir:

* **§4.1 Eşleştirilmiş test** — n, ortalama fark, SE, t, GA95, sıfırı dışlıyor mu.
* **§4.2 Veri hacmi kolları** — `--arm ETIKET=YOL` ile verilen her kol için
  ER ve (varsa) `erBefore`'a göre eşleştirilmiş fark.

### 57.5 Ölçülen sonuç (n = 70)

| Karşılaştırma | Ortalama fark | GA95 | t | Sıfırı dışlıyor |
|---|---|---|---|---|
| değer kafası → politika 2 000 | +0,0176 | [−0,0062; +0,0414] | +1,45 | hayır |
| değer kafası → politika 10 000 | +0,0091 | [−0,0209; +0,0392] | +0,59 | hayır |
| politika 2 000 → politika 10 000 | −0,0084 | [−0,0318; +0,0149] | −0,71 | hayır |

Hiçbiri anlamlı değil. Ayrıca 5× veri ER'yi **kötüleştirdi** (0,0533 →
0,0617): monoton iyileşme yok, yani darboğaz kapasite değil.

### 57.6 Sınırlar

* Normal yaklaşım kullanılır (z = 1,96); n = 70 için t kritik değeri 2,00'dir.
  Sonuç değişmez (t = 1,45), ama n < 30 için bu yaklaşım zayıftır.
* Korpus sabittir (70 pozisyon). n artırmak korpusu büyütmek demektir.
* Eşleştirme yalnızca **aynı** korpus ve **aynı** hakem derinliği için
  geçerlidir; farklı derinliklerde ölçüm yapıldıysa eşleştirme anlamsızdır
  (F7-04).

## 58. Kod denetimi düzeltmeleri (F7-25 – F7-37)

`faz 7 v2.md`'nin on beş kusurundan **13'ü düzeltildi**, **1'i zaten doğruydu**,
**1'i yanlıştı**. Her iddia kaynak koda karşı doğrulandı.

### 58.1 Havuz ve kapasite

`StatePool` yeniden yazıldı: serbest liste artık bir **indeks yığını**
(`_free`, `_rented`, `_freeCount`). `Return()` önce `Array.IndexOf` ile
sahipliği doğrular (yabancı durum `InvalidOperationException`), sonra çift
iadeyi reddeder, sonra `s.Reset()` çağırır. Eski kod tek kontrol olarak
`_available >= _states.Length` kullanıyordu — bu bir **kapasite** kontrolüdür,
sahiplik değil. Havuz üretimde kullanılmıyor (yalnız testler), yani kazanç
sıfır; kusur yine de gerçekti.

`AfterStateList.DefaultCapacity` 2048 → **4096**. Gerekçe ölçüldü: parça
sayısını koruyan arama 1-1 zarda **2139** afterstate üreten bir tahta buldu.
`MeasuredMaxAfterStates = 2139` sabiti ve bu tahtayı kuran regresyon testi
eklendi. 2139 alt sınırdır; 4096 ~1,9× pay bırakır.

### 58.2 Sessiz hatalar

* `LegalMoveGenerator._gen` `int` idi. `int` taşması `int.MinValue`'ya gider,
  `0`'a asla; yani `if (_gen == 0)` koruması **hiç ateşlenmiyordu**. `uint`'e
  çevrildi (`_dedupGen` dahil).
* `AfterStateList.AddPass` hash'i doğrulamadan kopyalıyordu. `[Conditional("DEBUG")]
  VerifyHash` eklendi — Release'te sıfır maliyet, DEBUG'da yakalar.
* `StateFromJson` `phase` alanını yok sayıp her durumu `PreRoll` yapıyordu.
  Artık opsiyonel `phase` okunur (sayı 0-5 veya ad); aralık dışı `FormatException`.
* `DefaultModelPath` fixture'a düştüğünde sessizdi. İki `Console.Error` uyarısı
  eklendi; yol zinciri değişmedi.

### 58.3 Ölçüm yolu

`DiceAveragedEquity` her çağrıda `SearchWorkspace` ve `BackgammonState`
ayırıyordu; `[ThreadStatic]` alanlara taşındı ve her aramadan önce `Reset()`
çağrılır. `BuildBenchList` gereksiz yere 4096'lik liste ayırıyordu; varsayılana
döndü. `RunCrawford` sabit 0,9 equity kullanır — bu **ölçüm tercihidir**, kusur
değil: senaryoları modelden bağımsız ve deterministik yapar. `--model` opsiyonu
eklendi; verilirse aynı senaryolar gerçek `OnnxPolicyValueEvaluator` ile de
koşar ve JSON'a `modelScenarios` / `modelCorrect` yazar.

### 58.4 Düzeltilmeyenler

* **HATA 5** zaten doğruydu: `ResultPoints` küp değerini içermez, Jacoby
  uygulanmıştır. Bir testle sabitlendi.
* **HATA 8** yanlıştı: `SelfPlayAgent` hiç `BackgammonState` tutmaz;
  `SelfPlayRunner` durumu alan olarak taşır. Kod değişmedi.

### 58.5 Kapsam dışı

`crawford` 5/6: `normal-double-pass` senaryosu yanlış cevap veriyor ve bu
**HEAD'de de aynı**. Önceden var olan kusur; ayrı iş (F7-35).

## 59. Faz 8 — ölçüm dürüstlüğü: şans-düzeltmesi ve plan etiketli panel

Faz 7'nin iki yapısal ölçüm kusuru vardı: ppg güven aralıkları `m = 0,1115`
eşiğine göre çok genişti ve güç iddiaları **plan körü** tek bir ER sayısına
dayanıyordu. Faz 8 iki modülle bunu kapatır.

### 59.1 `ml/luck_adjust.py` — şans-düzeltmeli H2H

Her zarda, o zarı oynadıktan sonraki `afterState`'ler üzerinde bir **referans**
değerlendirici çalıştırılır; zardan önceki değerle farkı "şans" olarak
biriktirilir:

```
luck = Σ_rolls [ V_ref(after roll) − V_ref(before roll) ]
```

Düzeltilmiş skor `score − β·(luck_me − luck_opp)`; β = 1 teorik, `β*`
regresyonla kestirilir. Çift bazında kümeleme ve bootstrap GA birlikte
raporlanır. `ml/vs_gnubg.py`'ye eklenen `on_roll` kancası şans muhasebesini
oyun döngüsünün **dışında** tutar; mevcut davranış değişmez.

| Referans | GA faktörü | ρ | s/çift |
|---|---|---|---|
| `value` (kendi değer kafası) | **2,10×** | 0,8801 | 49,8 |
| `policy` (kendi politika kafası) | 0,85× | — | ~50 |
| `self` (kendine karşı) | dejenere (0,0000) | — | ~50 |
| `search1` (1-ply arama) | ölçülemedi | — | 1868 |

Kabul ölçütü 4×; elde edilen 2,10×. Fark referans gücünden gelir: 4× için
ρ ≈ 0,97 gerekir. Politika kafası referans olarak **zararlı**, kendine karşı
oyun **dejenere** (doğruluk testi olarak değerli), `search1` 37× maliyetle
pratikte koşulamıyor. A1 yine de faydalı: sonraki ppg ölçümleri **yarı GA**
ile yapılabilir.

### 59.2 `ml/benchmarks.py` — plan etiketli sabit panel

Dört parça:

1. **`classify_plan`** — bgsage taksonomisi pip/punto kurallarıyla yeniden
   kuruldu (kod kopyalanmadı, MPL-2.0 dosya alınmadı). Öncelik: `purerace` →
   `backgame` → `priming` → `attacking` → `anchoring` → `racing` → `attacking`.
2. **`build_sets`** — plan başına 40 pozisyon, tohum 20261127, seçim
   `_case_key` (board+turn+zar+off sha256) ile sıralanır ⇒ **bayt-özdeş**
   çıktı. Plan dolmazsa `shortfall` alanına yazılır, sessizce küçültülmez.
3. **`append_benchmark`** — yalnızca ekleme; aynı `recordId` ikinci kez
   yazılamaz. Kayıt model sha256'sı + set hash'i + ölçüm parametrelerini taşır.
4. **`build_inventory`** — her ONNX için yol, sha256, boyut, çıktı sözleşmesi,
   üreten `F7-xx`/`F8-xx` kaydı ve panel satırı. Panelde ölçülmüş ama diskte
   olmayan model **alarm** üretir (kırmızı çizgi G9).

**Sapma.** bgsage `contact.bm` / `race.bm` kullanıyor; bu dosyalar yerel
kurulumda yok ve üç GitHub ham URL'si 404 verdi. Panel depodaki iki korpustan
üretildi ⇒ **229 vaka**, `shortfall {"backgame": 11}`. Set hash'leri
`contact a3382435…`, `race 2cdc833a…`, `all 3bfbbae4…`.

**Panel sonucu (10 model, gnubg 2-ply).** En iyi: `capacity_rd/large/seed0`
(contact 0,0070 / race 0,0122). `vs_gnubg.py`'nin `DEFAULT_MODEL`'i
(`stage_d_l2/model_v30`) **5 kat daha kötü** (0,0348) ⇒ Faz 7 ppg sayıları
kötümser. `gnubg_distill/model_gnubg` panelin en kötüsü (0,0548) ⇒ gnubg
politikasından damıtma transfer olmuyor. Plan sıralaması bgsage ile aynı
(`purerace` iyi, `racing` kötü) ⇒ sınıflandırıcı taksonomiyi davranışsal
olarak yakalıyor.

**Doğrulama.** `ml/tests/test_luck_adjust.py` 27 test (409–435),
`ml/tests/test_benchmarks.py` 12 test (436–447), hepsi yeşil. Envanter:
243 dosya, 55'i `F` kaydına, 10'u panel satırına bağlı, alarm yok.
Gerekçe: `ASSUMPTIONS.md` F8-01 / F8-02, `PHASES.md` §51 / §52.

## 60. Faz 8 — gnubg korpustan SL ve serpiştirilmiş müfredat

Görev 3, bgsage'in süpervizyonlu öğrenme bacağını kurmayı istedi. bgsage
gnubg'nin kendi eğitim veritabanlarını (`contact.bm` / `race.bm`) kullanıyor;
bu dosyalar **kamuya açık değil** (gnubg.org reddediyor, GNU FTP'de yalnız
kurulum paketi var, GitHub'da eğitim dosyası yok). Yerine depodaki 100k
gnubg-2-ply etiketli korpus kullanıldı.

### 60.1 `corpus-sl` modu

`ml/gnubg_distill.py` içinde beş parça:

1. **`sl_schedule`** — epoch başına **doğrusal** alpha inişi (bgsage deseni;
   kosinüs değil, çünkü epoch sayısı küçük).
2. **`split_by_contact`** — `PolicyDataset`'i `IS_CONTACT` nöronuyla (indeks
   204) böler. `x` ragged `[M,221]` olduğu için nöron her pozisyonun **ilk
   aday satırından** (`x[offsets[i], 204]`) okunur.
3. **`load_sl_corpus`** — `manifest.json` (BOM'lu da olur) → otomatik
   `contact.npz`/`race.npz` → tek `all.npz` bölme sırasıyla dener.
4. **`train_corpus_sl`** — per-Net epoch/alpha takvimi; `mix` parametresi
   aşağıdaki düzeltmeyi taşır.
5. **`_cmd_corpus_sl`** — `--init-from` zorunlu; şekil uyuşmazlığı **rc 2**
   (G2: sessiz sıfırdan başlatma yok).

### 60.2 Serpiştirilmiş müfredat (`--mix`)

Korpusun **%98,2'si contact** (98.199), **%1,8'i race** (1.831). Sıralı
müfredat (`contact` bitince `race`) tek paylaşılan ağda **felaket unutmaya**
yol açıyor: contact ER 0,0072 → 0,0287, eşleşme %77,2 → %63,8. bgsage'de ayrı
Net'ler olduğu için orada bu sorun yok.

`--mix` her epoch içinde Net'leri **küçükten büyüğe** eğitir; epoch daima en
büyük Net ile kapanır, yani küçük Net'in gradyanı bir sonraki epoch'ta yeniden
çapalanır. Contact ER 0,0287 → **0,0077**, eşleşme %63,8 → %77,9.

### 60.3 Sonuç — negatif

| Model | contact ER | contact eşleşme | race ER | race eşleşme |
|---|---|---|---|---|
| **Taban** `capacity_rd/large/seed0` | **0,0070** | 77,2% | **0,0122** | 65,0% |
| SL sıralı (3 tohum ort.) | 0,02914 | 63,3% | 0,02700 | 62,9% |
| SL serpiştirilmiş (3 tohum ort.) | 0,009378 | 77,7% | 0,01315 | 63,0% |
| Teşhis A — yalnız contact, 2 epoch | 0,007248 | **80,5%** | 0,013962 | 63,8% |

Serpiştirilmiş SL tabanı **geçmiyor** (0,0094 vs 0,0070); eşleşmede eşit.
Teşhis A ilginç: ER'de eşit ama eşleşmede belirgin iyi (%80,5 vs %77,2) ⇒
korpus SL'i gnubg'nin *hamlesini* daha sık biliyor ama *equity* olarak daha
iyi hamle seçmiyor. Korpusun bilgi tavanı taban modelin seviyesinde.

**Karar:** Görev 3 / Adım B kabul edilmez; `DEFAULT_MODEL`
(`capacity_rd/large/seed0`) korunur, `--mix` düzeltmesi korunur. Elenen
kaldıraçlar: daha fazla SL epoch'u, daha yumuşak LR, farklı Net sırası. Kalan:
korpus çeşitliliği (yarış pozisyonları), etiket derinliği (3-ply), mimari.

**Doğrulama.** `ml/tests/test_gnubg_distill.py` — 28 F8-03 testi, hepsi yeşil;
damıtma paketi 241 test; tüm Python paketi 1659 test. Gerekçe:
`ASSUMPTIONS.md` F8-03, `PHASES.md` §53, `ml/artifacts/stage_sl_report.md`.


---

## 62. F8-06 — 3T rollout kancalari (cikarim + egitim hedefi)

F8-05'te yazilan 3T kesik rollout modulu baglanmamisti; bu adimda iki kanca
eklendi.

**Cikarim (`ml/er_paths.py`).** `PLAY_PATHS_EXTENDED = PLAY_PATHS + ("search3t",)`;
`search3t_values` / `choose_search3t`; `measure_paths(rollout_config=...)`;
rapora `rollout` blogu; CLI `--paths`, `--rollout-trials|plies|seed|workers`.
Varsayilan `PLAY_PATHS` degismedi (3T ~40x pahali). Bilinmeyen yol adi artik
`ValueError` atar. `build_markdown` `_report_paths(report)` uzerinde dolasir —
onceden `PLAY_PATHS` sabitine bagliydi ve `search3t` olculse bile raporda
gorunmuyordu.

**Egitim hedefi (`ml/gnubg_distill.py`).** `PolicyPosition.candidate_3t` ->
`PolicyDataset.cand_3t` -> npz `cand_3t` -> `train_policy_head(target_source=)`.
`target_column(source)` bilinmeyen kaynakta `ValueError` atar; `"3t"` istenirken
sutun yoksa da hata verir (sessizce gnubg hedefine dusmez). `subset`, `stats`,
`concat_policy_datasets` (tum dilimlerde varsa tasinir) ve
`select_policy_temperature` ayni sutunu tasir/secer. CLI: `label-policy
--rollout-3t-model ...`, `train-policy --target-source {gnubg,3t}`.

Politika top-1 etiketi degismez; 3T yalnizca deger sinyalini keskinlestirir
(F7-104: hamle kalitesi kube/degere transfer olmuyor).

**Dogrulama.** `test_er_paths_3t.py` 12, `test_gnubg_distill_3t.py` 27,
`test_stage_100k.py` 24 test. Toplam Python paketi 1739, genel 2224. Gerekce:
`ASSUMPTIONS.md` F8-06, `PHASES.md` §55.

## 63. F8-08 — Küp ağı: iki çıktılı antisimetrik baş ve panel ölçümü

Küp ağı (`ml/cube_net.py`) `SymmetricBackbone` + yanlılıksız çıktı katmanı
kullanır, yani `f(Tx) = -f(x)` **tam olarak**. Bu, sıfır olmayan bir sabiti
yapısal olarak dışlar (`c = -c` ⇒ `c = 0`).

`doublePass` hedefi 8000 etiketli vakanın tamamında tam olarak `cubeValue`
(= 1,0, std 0,0000). Ağ bu sabiti temsil edemez; F7-117 sürümü onu
öğrenmeye çalışıp paylaşılan gövdeye gradyan gürültüsü enjekte ediyordu
(sabit hedefte tahmin std 0,0730, MAE 0,0489).

**Tasarım.**

| katman | değer |
|---|---|
| giriş | 221 (kodlanmış tahta + bağlam) |
| gövde | `SymmetricBackbone` 256-256-128, yanlılıksız tek dal |
| çıktı | **2** — `NET_TARGET_ORDER = ("noDouble", "doubleTake")` |
| parametre | 131 136 |

`TARGET_ORDER` (3 sütun) **veri formatı** olarak korunur; `doublePass`
karar anında `cubeValue`'dan yeniden kurulur (etiketin sütunu zaten tam
olarak odur). `decide()` iki arite kabul eder: 2 = ağ çıktısı, 3 = etiket
formu; ikisi aynı kararı verir.

**Kayıp.** Ölçülen metrik karar kaybı, equity MSE'si değil:

```
margin = min(cubeValue, pred_doubleTake) - pred_noDouble
hinge  = relu(HINGE_MARGIN - margin * sign).mean()
loss   = mse + decision_weight * hinge
```

`sign` etiket eyleminden (+1 çiftle, −1 çiftlememe), `HINGE_MARGIN = 0.05`,
`DEFAULT_DECISION_WEIGHT = 4.0` (held-out uyumda 4,0'da doyum: 0 → 0,9064;
0,5 → 0,9615; 1 → 0,9704; 2 → 0,9718; 4 → 0,9726; 8 → 0,9725).

**Ölçüm yolu.** `decide_panel(model, corpus, *, limit)` ONNX ağını 400
vakalık `ml/artifacts/cube_corpus.json` panelinde koşturup
`cube_er.py measure` ile uyumlu kararlar yazar (`shouldDouble`,
`shouldTake`, `equityNoDouble`, `equityDoubleTake`, `equityDoublePass`).
CLI: `cube_net.py decide-panel --model ... --out ...`. Bu, ağ-vs-heuristik
karşılaştırmasını ilk kez mümkün kıldı.

| kaynak | küp ER'si | %95 GA | çiftleme uyumu |
|---|---|---|---|
| heuristik danışman | 0,0642 | [0,0469; 0,0837] | 300/400 (0,7500) |
| ağ, salt MSE | 0,0070 | [0,0040; 0,0104] | 0,9025 |
| **ağ, MSE + hinge (dw=4)** | **0,0026** | **[0,0009; 0,0046]** | **386/400 (0,9650)** |
| hedef | < 0,0200 | | |

**Kapsam.** Bu ölçüm küp kararını ölçer, hamle seçimini değil; ikisi
toplanmaz. Panel tek `cubeValue=1`, `matchLength in {0,5,9}`,
`cubeOwner in {centre,ours}` kapsar — `cubeValue=2,4` ve Crawford oyunları
için ayrı panel gerekir.

**Doğrulama.** `test_cube_net.py` 14 test. Toplam Python paketi 1763,
genel 2248. Gerekçe: `ASSUMPTIONS.md` F8-08, `PHASES.md` §58.

## 64. F8-09 — 3T rollout: kilitli adım, tek geçişli vektörleştirme ve negatif sonuç

3T rollout (F8-05/F8-06) kurulmuştu ama **hiçbir panelde ölçülmemişti**:
maliyet `aday × trials × plies` skorer çağrısıydı (128 dizi, 5 vaka = 77 s;
200 vaka ≈ 2 saat). Üç düzeltme yapıldı.

**1. Kilitli adımda oynanış.** `play_sequences_batched` bütün dizileri
kilitli adımda oynatır; her yarım hamlede bütün aktif denemelerin aday
vektörleri **tek** skorer çağrısında değerlendirilir. Çağrı sayısı
`aday × trials × plies` → `aday × plies`. Sonuç **bit-bazında aynıdır**
(ağ her vektörü bağımsız değerlendirir, argmax aynı aday kümesi üzerinde
alınır). `RolloutConfig.batched` (varsayılan `True`).

**2. Tek geçişli vektörleştirme.** Batchlemeden sonra toplam sürenin %73'ü
`gnubg_er.vectorize` içindeydi; eski sürüm `pip_count` / `escaped_count` /
`is_contact` yardımcılarını ayrı çağırıp 24 noktayı dört kez dolaşıyordu.
`_vectorize_fast` 24 noktayı **bir kez** dolaşır; pip, kaçak ve temas aynı
geçişte biriktirilir.

| | eski | yeni |
|---|---|---|
| vektör başına | 53,7 µs | **21,7 µs** (2,48×) |
| 3T profil toplam | 17,6 s | **8,2 s** (2,1×) |

500 altın kayıtla (`vector_golden.json`, `vectorHex`) bit-bazında
**0 uyumsuzluk**. Eski sürüm `_vectorize_slow` olarak referans kaldı.

**3. Eşleşmiş karşılaştırma.** `compare_reports` iki örnekli z kullanır ve
pozisyon başına kaybı görmez. `paired_path_test` + `er_paths.py paired`
eklendi: `--per-case` `caseLosses` üzerinden eşleşmiş bootstrap GA'sı
(`meanDiff`, `ciLowDiff`, `ciHighDiff`, `excludesZero`, tedavinin **mutlak**
GA'sı).

**Ölçüm — pilot yanılttı, panel reddetti.** 20 vakalık pilotta `search3t`
ER 0,00230 vs `search1` 0,02110 (fark 0,0188, GA [0,0028; 0,0418]) — 9,2×
avantaj izlenimi. Aynı protokolle 100 vakalık panelde:

| yol | ER | %95 GA | tam eşleşme |
|---|---|---|---|
| `policy` | 0,0502 | [0,0284; 0,0781] | 0,53 |
| `value` | 0,0556 | [0,0328; 0,0840] | 0,52 |
| `search1` | 0,0167 | [0,0094; 0,0252] | 0,65 |
| **`search3t`** | **0,0150** | [0,0089; 0,0219] | 0,67 |

Eşleşmiş bootstrap (20000, tohum 20261119): fark **0,0017**, %95 GA
**[-0,0071; 0,0111]**, **sıfırı dışlamıyor**.

**Kök neden: rollout'un kendi örnekleme gürültüsü.** `RolloutResult.std_error`
(6 vaka, 138 aday): 128 dizi → ortalama **0,03441**; 1296 dizi → 0,01062.
128 diziyle gürültü, ölçmeye çalışılan etkinin (0,0017) **20 katı** ve
ER'nin kendisinden (0,0150) büyük. Ölçüm farkı çözemez — fark sıfır olduğu
için değil, gürültü sinyali bastırdığı için. `std_error ∝ 1/√n`
tabanından: 0,005 için **6 062 dizi** (47×), 0,002 için 37 890 dizi (296×).

**Karar.** 3T, 128 diziyle search1'den anlamlı olarak iyi **değil**; anlamlı
kılacak dizi sayısı maliyeti search1'in ≈47 katı yapar. Bu, F7-104 ile
tutarlı: ince kalite farkları karar yoluna transfer olmuyor. 3T'yi **eğitim
hedefi** olarak kullanmak (`--target-source 3t`, F8-06) hâlâ geçerli — orada
gürültü tek karar yerine çok sayıda hedef üzerinde ortalanır — ama **çıkarım
yolu** olarak search1'in yerini almasının gerekçesi yok.

**Doğrulama.** `test_rollout_refine.py` 29, `test_gnubg_er.py` 46,
`test_er_paths_compare.py` +7 test. `gnubg_er`'e bağımlı 16 modül:
569 passed, 1 skipped. Toplam Python paketi 1776, genel 2261. Gerekçe:
`ASSUMPTIONS.md` F8-09, `PHASES.md` §59.

## 65. F8-11 — Küp ağı + TD döngüsü (`ml/cube_td.py`)

Küp kararlarını TD(λ) döngüsüne sokan modül. Değer ağı hamle seçimini
(1-ply argmax), küp ağı `decide` küp kararını verir; her küp kararı kaydedilir,
oyun sonundan geriye TD(λ) hedefleri hesaplanır ve küp ağı **alınan dalın**
çıktısı üzerinde ince ayar edilir.

```
play_cube_game(scorer, cube, rng, max_plies, max_cube)
        -> CubeGame(decisions=[CubeDecision...], result, plies)
cube_td_targets(game, lam)      -> G[t] = (1-lam)*V[t+1] + lam*G[t+1]
build_td_samples(games, lam)    -> [CubeTdSample]   (doublePass dislanir)
train_cube_td(samples, init, anchor_weight, ...) -> (net, report)
```

### Birim sözleşmesi (kritik)

gnubg'nin cubeful equity'leri **küp değerine göre normalize**dir: başlangıç
pozisyonunda `cubeValue` 1, 2, 4 için `noDouble=+0,0980`, `doublePass=+1,0000`,
`doubleTake=-0,1710` — birebir aynı, ve `doublePass` her zaman tam 1,0. Bu
yüzden `cube_net.NORMALIZED_CUBE = 1.0` tanımlıdır ve `decide`'in varsayılan
`cube_value` birimidir. Ham `cubeValue` ile karşılaştırma yapmak hatadır
(F8-11'de bulundu: küp 20 oyunda 162 kez çiftleniyordu).

### Sahiplik kuralı

Yalnızca küpe **sahip olmayan** oyuncu çiftleyebilir. `owner == 0` (merkez)
iki tarafa da açıktır. `owner == 0 or owner != cur_turn`.

### Ankraj terimi

`anchor_weight` (varsayılan 1,0) TD kaybına donmuş SL ağına L2 uzaklık ekler.
Ölçülen güvenlik eğrisi (200 oyun, 4863 örnek):

| `anchor_weight` | etiket uyumu | ortalama küp kaybı |
|---|---|---|
| 0,0 | 0,5098 | 0,3779 |
| 0,3 | 0,6113 | 0,2445 |
| 1,0 | 0,6489 | 0,1994 |
| 3,0 | 0,7180 | 0,1322 |
| 10,0 | 0,8618 | 0,0300 |
| SL (TD yok) | **0,9726** | **0,0018** |

Monoton ve hiçbir ağırlık SL'yi geçmiyor → **TD eğitimi kapalı**. Kapı: değer
ağının self-play ppg'si gnubg etiket kalitesini geçtiğinde etkinleştir.

### Testler

`ml/tests/test_cube_td.py` — 21 test: TD hedef matematiği (λ=1, λ=0,5 elle
hesap, tek karar, boş, iptal, geçersiz λ), örnek kurma (`doublePass` atlanır,
iptal atlanır, `doubleTake` korunur), oyun (max_cube, sahiplik, normalize
terminal, max_plies iptali, özet sayımları), eğitim (kayıp düşer, örnek
zorunlu, ankraj ağı başlangıca yakın tutar, `init` yoksa ankraj kurulmaz) ve
`decide` normalize birim testleri.

## 66. `export_onnx --checkpoint --profile` girdi boyutu (F8-10 hazırlık)

`BackgammonNetV2.__init__` imzası `(in_dim, *hidden)`. `CAPACITY_PROFILES`
yalnızca **gizli** genişlikleri verir, bu yüzden `--checkpoint` yolu
`BackgammonNetV2(VECTOR_SIZE, *CAPACITY_PROFILES[profile])` kurmalıdır. Eski
kod `in_dim` yerine ilk gizli genişliği geçiriyordu: ilk katman `512x512`
oluyor ve `221` girdili denetim noktası yüklenemiyordu
(`size mismatch for backbone.net.0.weight`). Ayrıca `rank_head.*` anahtarları
yüklemeden önce ayıklanır — ONNX sözleşmesi iki çıktı (`probs`,
`policy_logit`) ve `capacity_train.export_profile` zaten böyle davranıyordu.

Doğrulama: `test_export_onnx_checkpoint_uses_profile_hidden_widths`,
`test_export_onnx_checkpoint_drops_rank_head`. Gerekçe: `ASSUMPTIONS.md`
F8-10 (hazırlık), `PHASES.md` §61.

## 67. Hedef kaynağı çözümlemesi — `resolve_target_source` (F8-10)

`gnubg_distill` içinde liste bazlı politika kaybının hedefi artık üç değer
alır: `"auto"` (varsayılan), `"gnubg"`, `"3t"`. `resolve_target_source(dataset,
target_source)` şu sözleşmeyi uygular:

- `"auto"` → veri kümesinde `cand_3t` sütunu varsa `"3t"`, yoksa `"gnubg"`.
- `"gnubg"` / `"3t"` → olduğu gibi döner (açık istek).
- Başka bir değer → `ValueError`.

`train_policy_head` ve `select_policy_temperature` bu yardımcıyı **kendi
gövdelerinde** çağırır, böylece CLI (`--target-source`) ile kütüphane yolu
aynı çözümlemeyi kullanır ve `report["targetSource"]` çözümlenmiş değeri
raporlar. `"auto"` seçildi çünkü yalnızca gnubg etiketi taşıyan eski veri
kümeleri sessizce `"gnubg"` yoluna düşmeli; açık `"3t"` isteği ise `cand_3t`
yoksa hata vermeli.

Gerekçe: F8-10 ölçümü (n=1000, eşleşmiş bootstrap) 3T hedefinin `search1`
ER'ini 0.01991 → 0.01687'ye düşürdüğünü gösterdi (fark +0.00304, %95 GA
[+0.00088; +0.00522]); `policy` ve `value` anlamlı kötüleşmedi. Ayrıntı:
`ASSUMPTIONS.md` F8-10, `PHASES.md` §62,
`ml/artifacts/f810_3t_target_report.md`.

## 68. Deger hedefi çözümlemesi ve tempo düzeltmesi (F8-12)

`gnubg_distill` içinde değer kafasının hedefi artık dört değer alır:
`"auto"` (varsayılan), `"gnubg"`, `"3t"`, `"3t-cal"`.

- `resolve_value_target(dataset, value_target)` — `"auto"` **`"gnubg"`** çözer.
  Bu, `resolve_target_source`'un `"auto"` davranışından **bilinçli olarak
  farklıdır**: ham 3T değeri ply-parite yanlılığı taşıdığı için sessizce
  kullanılmamalıdır; `"3t-cal"` açık seçimle istenir.
- `calibrate_3t(dataset)` — `cand_equity ≈ alpha * cand_3t + beta` afin
  eşlemesini en küçük karelerle kestirir; eşleşmiş çift yoksa birim döner.
- `_value_targets(dataset, value_target)` — `yt` vektörünü üretir; `nan`
  hedefler `gnubg` sütunundan tamamlanır.

`rollout_refine` tarafında `_net_leaf(scorer, tempo)` yaprak değerine sabit
bir `tempo` ekler; `RolloutConfig.tempo` alanı `play_sequence`,
`play_sequences_batched`, `sequence_values`, `rollout_value` ve
`refine_candidates` boyunca taşınır. `estimate_tempo(scorer, cases, trials,
seed)` yaprak **sıra avantajı** sapmasını ölçer:
`tempo = (mean(T2) − mean(T3)) / 2`.

Gerekçe: değer ağı **afterstate** üzerinde eğitilir (vektörün oyuncusu sırada
değildir), rollout yaprağı ise değeri **sırada olan** oyuncu için sorar.
HigginsNet antisimetrik olduğu için bakış açısını çevirmek bunu düzeltmez;
sonuç `truncate_plies` ile salınan bir yanlılıktır (ölçülen tempo
0.3205). Düzeltme salınımı yaklaşık yarıya indirir, kalan sabit ofseti
`3t-cal` kaldırır (alpha 0.99782, beta 0.23588).

F8-12 ölçümü (n=1000, eşleşmiş bootstrap): karar **`3t-cal-accepted`** — value eslesmis fark GA sifiri disliyor ve 3t-cal lehine; policy/search1 koruma kosulu saglandi
Ayrıntı: `ASSUMPTIONS.md` F8-12, `PHASES.md` §63,
`ml/artifacts/f812_value_target_report.md`.

## 69. Küp ağı köprüsü — `ICubeDecisionEvaluator` / `OnnxCubeEvaluator` (F8-13)

F8-08'in denetimli küp ağı (`ml/cube_net.py`, `ml/runs/cube/model.onnx`) ürüne
bağlandı. F8-11 küp ağını TD döngüsüne sokmayı denedi ve **negatif** sonuç
verdi; bu yüzden ağ *denetimli* hâliyle, yani `cube_net.decide` kuralıyla
kullanılır.

**Arayüz.** `Backgammon.Core/Search/IEvaluators.cs` içine
`ICubeDecisionEvaluator : ICubeEvaluator` eklendi:

```csharp
CubeDecision Decide(BackgammonState state, int perspective);
```

`EquityCubeAdvisor` artık bu arayüzü uygular; kapalı-form davranışı
değişmediği için Faz 5 testleri aynen geçer.

**Neden ayrı tutamaç.** `CubeNetHandle`, `OnnxModelHandle`'dan ayrıdır çünkü
sözleşme farklı: küp ağında `model_version`, `policy_logit`, `probs` yoktur;
tek çıktı `cube_equity [B,2]` ve metadata `cube_net_version` ile
`target_order` taşır. `Load` şunları doğrular: `feature_version=1`,
`vector_size=221`, `cube_net_version<=1`, `target_order="noDouble,doubleTake"`,
giriş `[B,221]`, çıktı `[B,2]`.

**Değerlendirici.** `OnnxCubeEvaluator` tek sabit bucket, `OrtIoBinding` ve
çağrı başına sıfır allocation ile çalışır. F4-35'te bulunan CUDA tuzağı burada
da geçerli: `BindInput` CPU→device kopyasını bağlama anında yapar, bu yüzden
`UsesCuda` iken her `Run()` öncesi `ClearBoundInputs()` + `BindInput(...)`
tekrarlanır.

**Karar kuralı** (`cube_net.decide` ile birebir):

```
doublePass   = NormalizedCube = 1.0
doubleValue  = min(doublePass, doubleTake)
shouldDouble = doubleValue > noDouble + 1e-9
shouldTake   = doubleTake  < 1.0 - 1e-9
tooGood      = noDouble    > doubleValue + 1e-9
```

Kapılar `EquityCubeAdvisor` ile aynıdır: yalnızca `PreRoll` ve `CanOffer`;
Crawford oyunu veya ölü küp durumunda `(false, true, 0, 0, 0, false, dead)`
döner ve ağ hiç çalıştırılmaz.

**Birim kanıtı.** 400 etiketli vaka bağlam bazında gruplandığında
`doublePass` **her bağlamda tam 1.0000** (para n=100, 5-away n=200, 9-away
n=100; min = max = 1.0000); 8000 vakalık `labels.json` için de aynı (tümü para
oyunu). Normalize birim bu yüzden para oyununda da maç oyununda da geçerlidir ve
`doublePass` öğrenilmeden analitik olarak kurulabilir — ağ yalnızca iki hedef
tahmin eder.

**Enjeksiyon.** `GameOrchestratorOptions.CubeEvaluator` alanı eklendi;
`GameOrchestrator._cubeAdvisor` alanı `ICubeDecisionEvaluator`'a genişletildi
ve kurulumda `_options.CubeEvaluator ?? new EquityCubeAdvisor(...)` kullanılır.
Böylece enjeksiyon yoksa Faz 5 davranışı birebir korunur.

**Parite.** `ml/artifacts/cube/cube_parity.json` 24 vaka (her
`(matchLength, cubeOwner, turn)` bağlamından 2'şer) ve
`ml/artifacts/cube/model.onnx` depoya işlendi. Üretici `ml/cube_parity.py`
kalıcıdır (`--corpus --model --out --per-context`) ve
`ml/tests/test_cube_parity.py` (12 test) ile korunur. Testler üç katmanı
doğrular: vektörleştirici (<=1e-6), ağ çıktısı (<=1e-5), karar kuralı
(boolean birebir).

Ayrıntı: `ASSUMPTIONS.md` F8-13, `PHASES.md` §64.

## 70. Açılış ağı köprüsü — plan sınıflandırıcı, kitap, kapı (F8-14)

Açılış (ply < 10) oyunun en yüksek belirsizlikli bölgesi ve taban ağın en zayıf
olduğu yer. F8-14 bunun için ayrı bir ağ, bir kitap ve bir kapı kurar. Bu
bölüm **Python tarafını** anlatır; C# bağlaması F8-15'e kaldı.

### 70.1 Katmanlar

```
ml/opening_plan.py     bgsage plan sınıflandırıcısı (purerace/racing/attacking/priming/anchoring)
ml/opening_corpus.py   skor duyarlı etiketleyici + korpus üreteci
ml/train_opening_v2.py warm-start eğitim (CE + w_v*MSE + w_p*plan_CE)
ml/opening_book.py     kitap (ply < 5), 612 giriş
ml/opening_gate.py     route(ply): <5 kitap, 5-9 ağ, >=10 taban
ml/opening_report.py   held-out ölçüm + skor/plan/ply kırılımları
```

### 70.2 Plan sınıflandırıcı

`ml/opening_plan.py`, bgsage'in (MPL-2.0) `cpp/src/encoding.cpp` dosyasındaki
`classify_game_plan` / `classify_contact_game_plan` / `is_race` / `is_crashed`
fonksiyonlarının birebir çevirisidir. `PLANS` beş sınıf, `NUM_CONTACT_PAIRS = 16`,
`pair_index = (rank(p)-1)*4 + (rank(o)-1)`.

Tahta dönüşümü ayrı tutulur: bgsage barı **işaretsiz sayım** (`b[0]` = rakibin
barı, `b[25]` = oyuncunun barı), proje barı **işaretli** tutar. `to_plan_board`
/ `from_plan_board` / `flip_plan_board` bu farkı kapatır ve
`to_plan_board(refgen.START_BOARD, ±1)` bgsage'in `STARTING_BOARD`ine birebir
eşit olduğu test edilir.

### 70.3 Skor duyarlı korpus

`ml/opening_corpus.py` altı skor bağlamı tanımlar: `money`, `m5_0_0`,
`m5_2_2`, `m5_4_4` (DMP), `m5_crawford`, `m5_postcrawford`. Her pozisyon **her
bağlamda ayrı** etiketlenir; gnubg `hint` komut sırası `ml/cube_er.py:_preamble`
ile aynıdır ve `set turn 1` `set board simple`dan **önce** zorunludur (F7-90
ayna tuzağı).

Üretim: 300 pozisyon (plan başına tam 60), 1800 etiket. `purerace` ply < 10'da
yapısal olarak oluşamadığı için o dilim ply 10-40'tan toplanır ve
`opening = False` işaretlenir.

### 70.4 Eğitim ve dışa aktarma

`ml/train_opening_v2.py` her zaman 30K R-D `large` tabanından warm-start eder
(1800 örnek 642K parametreli ağı sıfırdan eğitmek için az). Kayıp
`CE + w_v*MSE + w_p*plan_CE`; plan kafası `nn.Linear(backbone.out_dim, 5)`
ayrı bir kafadır ve ONNX'e **üçüncü çıkış** (`plan_logits`) olarak eklenir.
Checkpoint biçimi `{"model": ..., "planHead": ...}`.

`HigginsNet.forward` 2-B `[B, 221]` giriş bekler (`flip_index` son eksende
indeksler); düzensiz aday partileri `_flatten` ile `[B*W, 221]`e açılır ve
maskeyle geri katlanır. ONNX dışa aktarımı CPU'da yapılır.

### 70.5 Ölçüm

`ml/opening_report.py` hakem olarak **korpustaki gnubg etiketlerini** kullanır
(yeniden gnubg çalıştırmaz; etiketler zaten skor duyarlıdır). `--holdout-seed N`
`train_opening`in doğrulama bölmesini birebir yeniden üretir, yani eğitimin
görmediği %20 ölçülür.

| Model | Held-out ER | Held-out top-1 |
|---|---|---|
| `base` (30K `large`) | 0.0083 | 0.7278 |
| `opening` (F8-14, tohum 3) | **0.0007** | **0.9583** |

Tüm korpusta `base` 0.0074 / 0.7106, `opening` 0.0003 / 0.9844. Plan kafası
doğrulama doğruluğu 5 tohumda 0.947-0.989.

**Yan bulgu.** `ml/artifacts/capacity/model_large.onnx` eğitimdeki
`policy_logit`i korumuyor (aynı vektörlerde torch top-1 0.7450, o dosya
0.2250). Taban karşılaştırması checkpoint'ten yeniden dışa aktarılan
`ml/artifacts/opening/base_large_30k.onnx` ile yapıldı;
`test_onnx_export_matches_torch_logits` bu regresyonu kilitler.

### 70.6 Kapı sözleşmesi

`route(ply, book_plies=5, opening_plies=10)`:

| ply | kaynak |
|---|---|
| < 5 | `book` |
| 5 - 9 | `net` |
| >= 10 | `base` |

`OpeningGate.decide` kitap isabetinde kitabı, ağ yolunda en yüksek logit'li
adayı, aksi halde taban ağı döndürür. `source_histogram` / `plan_histogram`
kaynak ve plan dağılımını verir. C# `OpeningAwareEvaluator` F8-15'te bağlanır.

Ayrıntı: `ASSUMPTIONS.md` F8-14, `PHASES.md` §65.

---

## 71. Faz bolumlemesi (F8-15)

`ml/phase_split.py` egitim korpusundaki pozisyonlari fazina gore ayirir.
Faz, korpusta saklanmayan tahtadan turetilir: `devectorize` 221'lik
ozellik vektorunu `(board, white_off, black_off)` ucluesune geri cozer.
Bu, `gnubg_er.vectorize` fonksiyonunun tam tersidir ve 1000 rastgele
pozisyonda bit-bazinda dogrulanmistir.

```
devectorize(vector, perspective) -> (board, white_off, black_off)
phase_of_vector(vector, perspective) -> "bar" | "bearoff" | "closed" | "race" | "contact"
group_of_phase(phase) -> "contact" | "race" | "other"
group_masks(phases) -> {grup: boolean maske}
split_dataset(dataset, phases) -> {grup: alt kume}
```

Uzman gruplar: `contact` (temas), `race` (yaris), `other` (bar + bearoff
+ closed). Bearoff zaten ayri bir tam cozum moduluyle karsilaniyor.

Olculen korpus dagilimi (100K): contact %64,8, bar %32,9, bearoff %1,4,
race %0,8. Yaris uzmani icin ayri korpus gerekir; bu F8-15'in acik
isidir.

Ayrinti: `ASSUMPTIONS.md` F8-15, `PHASES.md` §66.

### 71.1 Yaris korpusu

`ml/race_corpus.py` yaris pozisyonlarini dogrudan ornekler; rastgele
oyun oynatma yalnizca %1,4 yaris uretir. Bolme noktasi `k` ile Beyaz
`k..24`, Siyah `1..k-1` bolgesine dagitilir (ayrik), pip `[30, 150]`
araliginda tutulur, yalnizca `classify_phase == "race"` kabul edilir.

```
generate_race_positions(count, *, seed, phases=("race",)) -> [pozisyon]
is_race_board(board) -> bool
pip_count(board, side) -> int
check_corpus(corpus, *, min_count) -> [ihlal]
build_corpus(count, *, seed, label, plies, gnubg) -> korpus
```

Etiketleme `opening_corpus.ScoreAwareHintReferee` + `label_position` ile
yapilir; yaris fazinda skor etkisi olmadigi icin tek baglam (`money`)
kullanilir.

Korpus depoda gzip'li tutulur (5.000 pozisyon: ham JSON 44 MB,
`.json.gz` 2,3 MB). `read_corpus` / `write_corpus` `.gz` uzantisini
seffaf sekilde acar.

### 71.2 Uzman egiticisi

`ml/phase_experts.py` faz bolumlemesini egitime ve olcume baglar.

```
devectorize_batch(block, perspective, *, chunk) -> (boards, white, black)
phases_of_boards(boards) -> [faz]
phases_of_vectors(block, perspective) -> [faz]
candidate_masks(dataset, *, chunk) -> {grup: boolean maske}
subset_candidates(dataset, mask) -> PolicyDataset
split_candidates(dataset, *, chunk) -> {grup: PolicyDataset}
prepare_splits(dataset, *, val_fraction, seed, extra_race) -> {trainAll, valAll, train, val}
split_dataset(dataset, *, val_fraction, seed) -> (train, val)
train_expert(dataset, *, profile, warm_start, ...) -> (model, report)
evaluate_dataset(model, dataset, *, val_fraction, seed) -> {top1, valueMse, er}
validation_indices(count, *, val_fraction, seed) -> [indeks]
```

Faz **aday** duzeyinde belirlenir, cunku ag afterstate degerlendirir
(ASSUMPTIONS F8-15.7). `prepare` alt komutu global egitim/dogrulama
ayrimini bir kez yapar; kontrol ve uzman kosulari ayni egitim kumesini
gorur (F8-15.10). `evaluate` alt komutu `--val-fraction 0` ile tum
dogrulama dosyasini olcer.

`split_dataset` kucuk bir korpusu (yaris korpusu) tek komutta ikiye
boler; `prepare_splits` ile **ayni** permutasyon formulunu kullanir, yani
`race-npz --val-out` ile yazilan dosyalar `prepare`'in urettigi bolmeyle
birebir aynidir.

`prepare_splits` degismezi: `trainAll` grup egitim kumelerinin
**birlesimidir** (`len(trainAll) == sum(len(train[g]))`). Ek yaris verisi
hem `train["race"]`'e hem `trainAll`'a eklenir; aksi halde kontrol kosusu
ek veriyi gormez ve karsilastirma iki degiskenli olur (ASSUMPTIONS
F8-15.13).

CLI: `race-npz` (`--val-out`, `--val-fraction`, `--seed`), `stats`,
`prepare`, `train`, `evaluate`.

### 71.3 Faz uzmani raporu

`ml/phase_report.py` kosulari toplayip kontrolle karsilastirir.

```
collect(runs) -> {kosu: {grup: {er, erStd, top1, valueMse, seeds}}}
compare(control, expert) -> {grup: {deltaEr, erRatio, ...}}
verdict(rows, *, min_gain) -> {decisions, route}
build_report(runs, *, control, min_gain) -> rapor
render_markdown(report) -> metin
```

Metrikler **tohum ortalamasi** olarak raporlanir (ASSUMPTIONS F8-15.12);
tek tohum secmek karsilastirmayi sansa baglar. Karar kurali kosudan once
sabittir: ER'de en az `min_gain` (varsayilan %1) iyilesme yoksa taban ag
korunur.

`comparison` tablosu her grupta **ilk** uzmani gosterir; ayni grupta
birden fazla kosu varsa (ornegin 15K ve 40K kontrol, esit epok uzmani)
`_render_experts` ek bir "Kosu bazinda dokum" tablosu uretir -- her
kosu x grup satiri, tek tek. Boylece hicbir kosu raporda kaybolmaz.

CLI: `python ml/phase_report.py --runs ml/runs --control control`.
Cikti: `ml/artifacts/f815_phase_experts.json` + `.md`.
### 71.4 Sonuc: veri kazanir, uzmanlasma kazanmaz

Uc kol, ayni mimari (`large`, 642.567 parametre), ayni warm-start, uc
tohum, ayni dogrulama dosyalari:

| Kol | Veri | Adim | contact ER | other ER | race ER |
|---|---|---|---|---|---|
| `control` | taban 100K | 40.000 | 0,003434 | 0,002591 | 0,006747 |
| `raceall` | taban + 4.000 yaris | 40.000 | 0,003500 | 0,002673 | **0,003236** |
| `race` | yalniz yaris | 2.000 | - | - | 0,003603 |

Yaris verisi yaris ER'sini **2,08x** iyilestiriyor; uzmanlasma ise ayni
veriyi goren tek agin **%11,3 gerisinde** kaliyor. Contact/other
uzmanlari da esit epokta tabanin gerisinde (1,0529 / 1,0287).

Karar: **yonlendirme yok**. Tek ag korunur, yaris korpusu standart
egitim recetesine girer. Eksik olan sey mimari degil, faz kapsamasi:
100K'da yaris %0,8, bearoff %1,4.

Ayrinti: `ASSUMPTIONS.md` F8-15.13 - F8-15.16, `PHASES.md` §66 adim 5,
`ml/artifacts/f815_phase_experts.md`.

## 72. Yaris korpusu recete olcumu (F8-16)

`ml/race_recipe.py` iki kosuyu standart referans korpusunda karsilastirir
ve faz kirilimini eslesmis bootstrap ile raporlar.

```
load_corpus(path) -> korpus
select_cases(corpus, split) -> [vaka]
measure_model(model, cases, *, gnubg, plies, persistent, hint) -> olcum
compare(control, treatment, *, resamples, seed) -> {faz: {controlEr, treatmentEr, ratio, diff, ciLow, ciHigh, pTwoSided, significant}}
verdict(rows, *, min_gain, race_min_gain) -> {decision, reason, ...}
pip_window(case) -> (min_pip, max_pip)
window_buckets(cases, *, low, high) -> {in, below, above}
window_diagnosis(control, treatment, cases, *, low, high, phase) -> {low, high, phase, buckets}
build_report(control_dir, treatment_dir, *, corpus, split, resamples, seed) -> rapor
render_markdown(report) -> metin
```

Karar kurali kosudan once sabittir (`DECISION_RULE`): yaris korpusu
receteye girer ancak ve ancak toplam ER anlamli kotulesmiyorsa **ve**
yaris fazi ER'si en az %10 iyilerse. `verdict` bu iki dali uygular;
`window_diagnosis` karar vermez, yalnizca "neden" sorusunu cevaplar.

CLI: `python ml/race_recipe.py measure --model ... --out ... --split test`
ve `python ml/race_recipe.py report --control <dir> --treatment <dir>`.
Cikti: `ml/artifacts/f816_race_recipe.json` + `.md`.

### 72.1 Olcum hatti — kalici gnubg sureci

`gnubg_er.measure` / `measure_position` iki seçenek kazandi:

| Seçenek | Varsayilan | Etki |
|---|---|---|
| `persistent` | `False` | tek gnubg sureci; surec baslatma ~9,9 s -> ~0,5 s |
| `hint` | `True` | `False` ise yalnizca bilgi amacli 0-ply `hint` cagrisi atlanir |

350 pozisyonluk bir bolunme **69 dk -> 3 dk** (21,7x). Olculen ER
birebir ayni: `equity_loss` ve `model_afterstate_index` 5 pozisyonda
karsilastirildi. Varsayilanlar degismedi, yani mevcut cagiranlarin
davranisi korunur; hizli yolu `race_recipe.measure_model` kullanir.

### 72.2 Sonuc: kazanc pencerenin icinde, disinda tersine

| Pencere | Vaka | Kontrol ER | Tedavi ER | Oran |
|---|---|---|---|---|
| yaris, `[30, 150]` icinde | 11 | 0,006424 | 0,002182 | **0,3396** |
| yaris, altinda (oyun sonu) | 48 | 0,004986 | 0,007215 | 1,4471 |
| toplam (tum fazlar) | 350 | 0,006873 | 0,007822 | 1,1380 |

Yaris korpusu gercek oyun yaris pozisyonlarina **2,94x** kazanc
sagliyor -- ama yalnizca uretecin pip penceresinin icinde. Pencerenin
altindaki oyun sonu yarilarinda %44,7 kaybettiriyor, cunku o bolge
egitimde hic gorulmedi. Faz bazli regresyonun tamami tek bir vakadan
(`v2-1618`, Beyaz 4 pip, zar 4-4-4-4) geliyor.

Karar mevcut haliyle `receteye-girmez`; sonraki adim uretecin pip
penceresini gercek oyun dagilimina genisletmek.

Ayrinti: `ASSUMPTIONS.md` F8-16.1 - F8-16.7, `PHASES.md` §67,
`ml/artifacts/f816_race_recipe.md`.

## 73. Oyun sonu yaris korpusu (F8-17)

### 73.1 Tas toplama modeli

`ml/race_corpus.py` ureteci iki ornekleyici tasir:

| Fonksiyon | Taraf basina tas | Pip araligi | Faz |
|---|---|---|---|
| `sample_race_board` | 15 (toplama yok) | `[30, 150]` | `race` |
| `sample_endgame_board` | 1-15 (toplama var) | `[1, 150]` | `race` / `bearoff` |

`MIN_PIPS = 30` yapisal bir alt sinirdir: 15 tasla en dusuk pip
5x24 + 5x23 + 5x22 = 30. Pip'i 30'un altina indirmenin tek yolu tas
toplamayi modellemektir. `endgame_share` uretimin ne kadarini
`sample_endgame_board`'a ayirir (varsayilan `0.0` = F8-15 davranisi).

`mirror_board(board)` = `new[p] = -board[25-p]`. Involusyondur ve pip
sayilarini yer degistirir. `sample_endgame_board` tahtayi %50 olasilikla
aynalar; boylece uretim renk bakimindan simetrik olur.

### 73.2 Yapisal sinir — "hamle yapan daima geride"

`is_bear_off_mode(board, turn)` yalnizca **tum** taslari evinde olan
taraf icin dogrudur ve `classify_phase` o tarafi `bearoff` sayar. Tas
toplamis bir pozisyonda tas toplayan taraf zorunlu olarak evindedir.
Yani `race` fazinda kalan tek taraf tas toplamamis taraftir ve daima
geridedir.

Olculen: 1.188 `race` fazli oyun sonu pozisyonunda 1.163 geride, 22
onde, 3 esit. Referans korpusun 115 oyun sonu yaris vakasi da ayni
ozelligi tasir (0 onde / 115 geride) -- yanlilik yon bakimindan
gercekci, buyukluk bakimindan asiri.

Bu, ornekleyicinin degil **faz taniminin** sonucudur. Denenen
duzeltmeler (toplama sayilarini dengelemek, pip farkini sinirlamak)
buyuklugu dusurur ama isareti degistirmez ve kabul oranini kullanilamaz
hale getirir (fark <= 20 -> %0,34). "Hamle yapan onde" oyun sonu
pozisyonu uretmenin tek yolu `bearoff` fazini da kabul etmektir.

### 73.3 Etiketleme hatti

`build_corpus(..., workers=n)` **surec** havuzu kullanir: gnubg sureci tek
is parcacigi kullandigi icin is parcacigi paralelligi kazanc vermez.
Zarlar havuzdan once uretilir (`dice_list`), her isci kendi
`ScoreAwareHintReferee`'sini kurar ve yalnizca kendi dilimini etiketler;
`workers=1` ile `workers=4` ciktisi birebir aynidir. Etiketleme hatasi
korpusu dusurmez: pozisyon atlanir ve `labelFailures` sayilir.

`DEFAULT_OUT` mutlak yola baglandi (`ML_DIR / "artifacts" / ...`);
goreli yol `ml/` icinden calistirildiginda `ml/ml/artifacts/` yaziyordu.

### 73.4 Sonuc

| Faz | Vaka | Kontrol ER | Tedavi ER | Oran | Anlamli |
|---|---|---|---|---|---|
| **toplam** | 350 | 0,006873 | 0,013270 | 1,9306 | evet |
| contact | 208 | 0,007559 | 0,012125 | 1,6040 | evet |
| bar | 83 | 0,006305 | 0,014538 | 2,3057 | evet |
| race | 59 | 0,005254 | 0,015520 | 2,9538 | hayir |

30 pip alti 48 vaka: 0,004986 -> 0,017944 (3,60x kotu; F8-16'da 1,45x).
Karar: **`receteye-girmez`**.

Mekanizma: yaris satirlarinin politika CE'si 1,98, taban satirlarinin
0,51. Etiketli adaylarin equity yayilimi yaris satirlarinda 0,025,
taban satirlarinda 0,233 -- yani "en iyi hamle" etiketi ogrenilebilir
sinyal tasimiyor. %4,3'luk satir grubu gradyanin ~%31'ini kaplar ve
taban ogrenmesini yavaslatir (1.000 adimda taban CE'si 0,1099 -> 0,5516).
Deger agirligi sifirlandiginda sonuc degismez (0,5523).

Ayrinti: `ASSUMPTIONS.md` F8-17.1 - F8-17.8, `PHASES.md` §68,
`ml/artifacts/f817_race_recipe.md`, `ml/artifacts/f817_vs_f816.md`.

## 74. F8-18 -- Tek tarafli oyun sonu korpusu

### 74.1 Yapisal sinir ve cozumu

F8-17 (bolum 73) yaris fazindaki oyun sonu pozisyonlarinin her zaman
**geride olan tarafa** ait oldugunu gosterdi. Sebep `is_bear_off_mode`
semantigidir: fonksiyon yalnizca tum taslari evinde olan taraf icin
`True` doner ve `classify_phase` o tarafi `bearoff` fazina atar. Tas
toplamis bir pozisyonda taslari cikaran taraf zorunlu olarak evindedir,
dolayisiyla `race` fazinda kalan tek taraf geride olandir.

F8-18 bu iliskiyi tersine cevirir: tahta **evinde olan** taraf tas
toplamis olacak sekilde uretilir ve `turn` o tarafa sabitlenir. Faz
`bearoff` olur, deger hedefi pozitife kayar.

### 74.2 `race_corpus` degisiklikleri

`RACE_CORPUS_VERSION` 3 -> **4**, `DEFAULT_OUT` ->
`race_corpus_v4.json.gz`. Yeni sabitler: `BEAROFF_MAX_PIP_GAP = 40`,
`DEFAULT_BEAROFF_SHARE = 0.0`.

Yeni fonksiyonlar:

* `bearoff_turn(board)` -- bear-off modundaki tarafi (+1/-1) dondurur,
  yoksa `RaceCorpusError`. `refgen.is_bear_off_mode`'yi iki yon icin
  dener.
* `sample_bearoff_board(rng, *, max_pip_gap=BEAROFF_MAX_PIP_GAP)` --
  Beyaz 19..24'te `white_off` 1..13 tas toplamis; Siyah 1..`black_high`
  (`black_high` 7..18) araliginda, `black_off` 0..13, **ve en az bir
  tasi 7..`black_high` araliginda**. Son kisit zorunludur: `_distribute`
  tum taslari 1..6'ya koyabilir ve o zaman iki taraf da bear-off
  modunda olur; o pozisyonlar saf bearoff olup F7-105 tam cozucusunun
  alanidir. Ardindan `is_race_board`, pip farki siniri ve %50 aynalama.

`generate_race_positions` artik `bearoff_share` alir; cekilis tek bir
`rng.random()` ile uc dala ayrilir (bearoff / endgame / race) ve bearoff
dalinda `turn = bearoff_turn(board)` sabitlenir. `check_corpus` faz
kontrolunu `corpus["phases"]` listesine karsi yapar (varsayilan
`("race",)`), yani v1-v3 korpuslari degismeden dogrulanir. `build_corpus`
`bearoff_share` ve `phases` alir; metadata'ya `phases`, `bearoffShare`,
`bearoffMaxPipGap` eklenir. CLI: `--bearoff-share`, `--phases`.

### 74.3 Pip farki siniri

Sinirsiz uretimde pip farki medyani 77 cikar; o pozisyonlarda oyun karar
verilmis olur ve deger hedefi +-1'e doyar. Sinir taramasi (2.000 kabul):
20 -> %27,0; 30 -> %38,3; **40 -> %46,2**; 60 -> %63,0; sinirsiz ->
%84,3. 40 secildi; olculen fark dagilimi min -40, p10 -35, medyan -15,
p90 +9, max +40.

### 74.4 Korpus ve egitim

`ml/artifacts/race_corpus_v4.json.gz`: 5.000 pozisyon, tohum 7, gnubg
2-ply, 8 isci, 0 etiket hatasi, faz 5.000/5.000 `bearoff`. y ortalamasi
**+0,477** (v3: -1,224), y medyani +0,906, `abs(y) == 2` sayisi **0**
(v3: 1.515), hamle yapan onde %79,2 (v3: %0,02).

Egitim verisi: `runs/f815_split/all.npz` (90.027) +
`runs/f818/race_v4_train.npz` (4.000) = 94.027 pozisyon, 2.033.730 aday
-- F8-17 ile ayni pozisyon sayisi. Recete birebir ayni: `large`
221-512-512-512, 642.567 parametre, 40.000 adim tavani, batch 64, lr
0,001 kosinus (son oran 0,1), `valueWeight` 0,5, `distWeight` 0,5,
`valFraction` 0,1, patience 5 x 500, warm-start
`capacity30k_rd_sweep/large/seed{N}`.

| Tohum | bestValCe | valTop1 | valValueMse | Adim |
|---|---|---|---|---|
| 0 | 0,5101 | 0,8095 | 0,01970 | 3.000 |
| 1 | 0,5166 | 0,8127 | 0,01944 | 5.000 |
| 2 | 0,5039 | 0,8170 | 0,01263 | 4.000 |

F8-17 (seed 0) karsilastirmasi: bestValCe 0,5768 -> 0,5101, valTop1
0,7914 -> 0,8095, valValueMse 0,02212 -> 0,01970.

### 74.5 Sonuc

| Faz | Vaka | Kontrol ER | Tedavi ER | Oran | Anlamli |
|---|---|---|---|---|---|
| **toplam** | 350 | 0,006873 | 0,013133 | 1,9108 | evet |
| contact | 208 | 0,007559 | 0,011841 | 1,5665 | evet |
| bar | 83 | 0,006305 | 0,011703 | 1,8561 | evet |
| race | 59 | 0,005254 | 0,019701 | 3,7495 | evet |

30 pip alti 48 vaka: 0,004986 -> 0,021847 (4,38x kotu; F8-17'de 3,60x).
Karar: **`receteye-girmez`**.

### 74.6 Mekanizma: etiket gurultusu degil, ozellik kapsami

F8-17.8'in teshisi (etiket gurultusu) F8-18 tarafindan **curutuldu**.
v4 satirlarinin gradyan payi %31'den **%3,7'ye** dustu, satir CE/taban
CE orani 3,9x'ten **0,86x**'e indi, doymus hedef kalmadi -- ve ER yine
1,91 kat kotulesti.

Gercek ayirt edici degisken **tas disarida olmasi**:

| Korpus | Tas disarida > 0 | Toplam ER | Kontrole oran |
|---|---|---|---|
| v1 (saf yaris) | %0,0 | 0,007822 | 1,14x |
| v2 / v3 | %69,7 / %70,0 | 0,013270 | 1,93x |
| v4 | %100,0 | 0,013133 | 1,91x |

100K taban veri kumesinde (`runs/f815_split/all.npz`, 2.017.684 aday
satiri) `ACTIVE_OFF + OPP_OFF` ozelligi satirlarin **%98,91'inde
sifir**; sifirdan buyuk satir orani **%1,09**, en buyuk deger 1,8.
Modelin govdesi bu ozellikleri pratikte hic gormemis. 4.000 satir
(%4,25) ozelligin dagilimini tamamen degistiriyor ve paylasilan govde
bozuluyor -- kotulesme bu yuzden tum fazlarda goruluyor.

**Cikarim:** oyun sonu verisi bu taban korpusla receteye giremez.
Girmesinin iki yolu var: (1) taban korpusun kendisinde bearoff fazi
bulunmasi (F8-19), (2) faz uzmani aglar (F8-15 yonu) -- oyun sonu
satirlari paylasilan govdeye hic girmemeli.

Ayrinti: `ASSUMPTIONS.md` F8-18.1 - F8-18.9, `PHASES.md` §69,
`ml/artifacts/f818_race_recipe.md`.

## 75. Faz dengeli taban korpusu (F8-19)

### Neden

F8-18 (bolum 74) oyun sonu verisinin receteye girmesinin iki yolunu
birakmisti: (1) taban korpusun kendisinde `bearoff` fazi bulunmasi,
(2) faz uzmani aglar. F8-19 birinci yolu dener.

Once **olcum**: `runs/f815_split/all.npz` (90.027 pozisyon) faz dagilimi
`bar` %67,48, `contact` %30,28, `bearoff` %1,49, `race` %0,75. Hedef
(gnubg 2-ply ve model kendine karsi olcumlerinin ortalamasi) `contact`
%44,55, `bar` %35,95, `bearoff` %13,75, `race` %5,75.

Kok neden `refgen.random_positions(rng, count, max_plies=40)`: rastgele
oyun surekli vurur (`bar` sisirilir) ve 40 hamlede kesilir (oyunlar
`bearoff`'a ulasamaz). F8-18.9'un "%98,91 satirda `ACTIVE_OFF + OPP_OFF`
sifir" bulgusunun nedeni bu %1,49'luk paydir.

### Tasarim

`ml/phase_corpus.py` (yeni). Ilke: **kaynak degismez, yalnizca karisim
degisir**. `contact`/`bar`/`closed` yine `refgen.random_positions`'tan
gelir; `race` `race_corpus.sample_race_board` + `sample_endgame_board`,
`bearoff` `race_corpus.sample_bearoff_board` +
`sample_two_sided_bearoff_board`. `closed` disarida (gercek oyunda
<= %0,3, rastgele oyun 6.408 pozisyonda 0 uretti).

`sample_two_sided_bearoff_board` yenidir: F8-18'in ornekleyicisi tek
tarafliydi ve `OPP_OFF`'u kapsamiyordu; bu, iki taraf da tas toplama
modunda olacak sekilde uretir.

### Etiket yeniden kullanimi

100K korpusunun `contact` (30.300) ve `bar` (67.486) etiketleri **ayni
kaynaktan** geldigi icin gecerlidir. `phase_corpus.py plan` yalnizca
eksik fazlari listeler:

| Faz | Hedef | Mevcut | Yeniden kullan | Yeni etiket |
|---|---|---|---|---|
| `contact` | 44.563 | 30.300 | 30.300 | 14.263 |
| `bar` | 35.961 | 67.486 | 35.961 | 0 |
| `bearoff` | 13.754 | 1.499 | 1.499 | 12.255 |
| `race` | 5.752 | 744 | 744 | 5.008 |
| **toplam** | **100.030** | **100.030** | **68.504** | **31.526** |

Etiketleme 9,5 saatten ~3,1 saate iner. `combine` adimi yeniden
kullanilan alt kumeyi yeni etiketlerle birlestirir; kuru kosuda
(68.504 + 200 yapay) faz sayimlari planla **birebir** uyustu.

### Olcum boslugu kapatildi

`reference_corpus_v2.json` icinde **0 bearoff vakasi** var
(`corpus2.PHASE_SHARES` bearoff'u orneklemiyor). F8-19'un ana hipotezi
tam da bu faz hakkindaydi. `ml/bearoff_diag.py` ->
`artifacts/reference_bearoff_v1.json`: 80 vaka, hepsi `bearoff`, >= 2
afterstate, ornekleyici taban korpusunkiyle ayni, tohum 19, iki taraf da
temsil edilir. Ana 350 vakalik kumeye dokunulmadi.

`ml/bearoff_ref.py` ile karistirilmamalidir: o, Faz 5 tek tarafli
bearoff CDF tablosunun bagimsiz Python referansidir (Test 34).

### Recete

Kontrol kosusu `runs/f815_long` ile **birebir**: `phase_experts.py
train`, `large` 221-512-512-512 (642.567 parametre), warm-start
`capacity30k_rd_sweep/large/seed0/checkpoint.pt`, 40.000 adim, batch 64,
lr 1e-3 kosinus (son oran 0,1), `valueWeight` 0,5, `distWeight` 0,5,
`policyTemperature` **0,1**, `weightDecay` 1e-4, `valFraction` 0,1,
patience 5 x 500, tohumlar 0/1/2.

F8-17/F8-18 `policyTemperature` 0,0 ve sifirdan baslatma kullanmisti; bu
yuzden onlarin `bestValCe` degerleri (0,58 / 0,51) F8-16'nin 0,087'siyle
karsilastirilamaz. F8-19 recetesi 20 adimlik deneme kosusuyla dogrulandi:
rapor kontrolle tum alanlarda ayni.

### Karar

F8-16.6 kurali degismeden: (a) toplam ER eslesmis bootstrap'ta anlamli
kotulesmiyor VE (b) `race` ER'si >= %10 iyilesiyor. Ek (c) `bearoff`
ER'si >= %10 iyilesiyor -- 80 vaka oldugu icin **raporlama** kosulu,
saglanmazsa `kararsiz`.

Yanlislama: (1) toplam ER kotulesirse sorun kapsam degil **kapasite**dir
(F8-20 kapasite artisi); (2) `contact`/`bar` kotulesirse "kaynak
degismez" ilkesi yanlistir; (3) `bearoff`/`race` hic iyilesmezse geriye
yalnizca mimari (uzman aglar) kalir.

Ayrinti: `ASSUMPTIONS.md` F8-19.1 - F8-19.13, `PHASES.md` §70.

## 76. Kume bootstrap'i ve F8-19 korpus mimarisi

### Sorun

`capacity_train.paired_bootstrap` eslesmis farki su sekilde yeniden
ornekliyordu:

```python
picks = [rng.randrange(n_cases) for _ in range(n_cases)]
```

Bu, vakalarin **bagimsiz** oldugunu varsayar. Referans korpuslari ise
oyun basina onlarca pozisyon uretir:

| Korpus | Vaka | Oyun | Vaka/oyun |
|---|---|---|---|
| `reference_corpus_v2.json` (tum) | 1.000 | 43 | 23,3 |
| ayni, `test` bolunmesi | 350 | 15 | 23,3 |
| ayni, `contact` fazi | 208 | 8 | 26,0 |

Ayni oyunun ardisik pozisyonlari ayni tahtadan turedigi icin
korelasyonludur. Vaka duzeyi ornekleme bu korelasyonu yok sayar ve
guven araligini **oldugundan dar** gosterir -- standart "cluster-robust
inference" hatasi. F8-19'da bu hata karari tersine cevirdi.

### Cozum

`paired_bootstrap` kume parametresi kazandi:

```python
def paired_bootstrap(control, treatment, *, resamples=BOOTSTRAP_RESAMPLES,
                     alpha=BOOTSTRAP_ALPHA, seed=0, groups=None):
```

`groups` verildiginde:

1. `buckets[g].append(i)` ile vaka indeksleri kumelere ayrilir,
2. her yeniden orneklemede **kume** cekilir ve uyelerinin tamami alinir
   (`picks.extend(clusters[rng.randrange(len(clusters))])`),
3. ortalama `len(diffs) * len(picks)`'e bolunur (kume boyutlari
   degistigi icin agirlikli ortalama dogru olur),
4. sonuca `"clusters": <kume sayisi>` eklenir; kume yoksa `None`.

`len(groups) != n_cases` veya kume sayisi < 2 ise `ValueError`.

`groups=None` **eski davranisi birebir korur**; bu yuzden mevcut cagiran
kodlar etkilenmez.

### `race_recipe.py` zinciri

| Fonksiyon | Degisiklik |
|---|---|
| `_matrix(measurements, phase)` | artik `(rows, names)` dondurur; vaka adlari kume kimligiyle hizalanabilsin diye |
| `compare(control, treatment, *, resamples, seed, groups=None)` | `groups: dict[vakaAdi, kumeId]`; eksik esleme `RaceRecipeError`; her satira `"clusters"` |
| `build_report(..., cluster=True)` | korpustan `game_of = {name: gameId or name}` kurar; rapora `"clusterBootstrap"` |
| `render_markdown(report)` | "Bootstrap birimi: **oyun (kume)**." + "Kume sayisi: **N** oyun (vaka basina ortalama X)." |
| CLI `report` | `--no-cluster` (`dest="cluster", action="store_false"`) |

Kume kimligi `case["gameId"]`'dir; `gameId` yoksa vaka kendi kumesi
sayilir (tek elemanli kume), boylece sentetik korpuslar calismaya devam
eder.

### F8-19 korpus bilesimi

`phase_corpus.py` mevcut tabandan **yeniden kullanim** ile yeni uretim
birlestirir:

| Faz | Kota | Mevcut | Yeniden kullan | Yeni uret |
|---|---|---|---|---|
| contact | 44.563 | 30.300 | 30.300 | 14.263 |
| bar | 35.961 | 67.486 | 35.961 | 0 |
| bearoff | 13.754 | 1.499 | 1.499 | 12.255 |
| race | 5.752 | 744 | 744 | 5.008 |
| closed | 0 | 1 | 0 | 0 |
| **toplam** | **100.030** | | **68.504** | **31.526** |

Sonuc `runs/f819/policy_phase_balanced.npz`: 99.997 pozisyon,
2.245.072 aday (etiketlemede 33 pozisyon, %0,10 atlandi).

`bar` kotasi mevcut stogun **altinda** oldugu icin `bar` kesildi; F8-19
sonucu bunun `bar` ER'sini %23,9 kotulestirdigini gosterdi (bkz.
`PHASES.md` §71). F8-20 kotayi mevcut stogun ustune cikaracaktir.

### Eksen uyarisi

`phase_corpus.plan_reuse` ve `phase_experts.phase_stats` bir pozisyonun
fazini **en iyi afterstate'inin** vektoru uzerinden okur; uretim ise
**pozisyonun** fazina gore yapilir. Iki eksen farklidir:

- pozisyon ekseni: contact 44.563 / bar 35.961 / bearoff 13.754 / race 5.752
- afterstate ekseni (`phase_stats`): contact 35.161 / bar 45.239 / bearoff 14.156 / race 5.441

Bu bir hata degil; 14.263 yeni `contact` pozisyonunun 11.352'sinde
(%79,6) en az bir `bar` afterstate'i var. Hedef paylar **pozisyon**
ekseninde tanimli oldugu icin korpus dogru kurulmustur.

### Testler

`test_capacity_profiles.py` +3 (`test_317`-`test_319`): kume modu GA'yı
genisletir, hatali `groups` reddedilir, kume basina tek vaka varsa iki
mod ayni sonucu verir. `test_race_recipe.py` +4: `compare` kume sayisini
raporlar, eksik esleme reddedilir, `build_report` varsayilan olarak
kumeler, `render_markdown` birimi yazar. Python paketi 2127 -> **2134**,
genel toplam 2635 -> **2642**.


## 77. Faz yeniden dengeleme vs faz ekleme

§76 faz kapsami korpusunun nasil kuruldugunu ve kume bootstrap'ini
anlatti. Bu bolum F8-20'nin gosterdigi **yapisal** dersi anlatir:
faz paylarini hedefe cekmek icin korpusu yeniden dengelemek, kapsam
kazancini satin almak icin contact/bar kalitesini harcamaktir.

### `keep_all` mekanizmasi

`phase_corpus.plan_reuse(dataset, *, count, shares, seed, keep_all=False)`
mevcut stoktan ne kadarinin yeniden kullanilacagini belirler.

| Mod | Stok > kota | Stok < kota |
|---|---|---|
| `keep_all=False` (varsayilan) | kota kadar alt ornekleme | tamami kullanilir |
| `keep_all=True` | **tamami kullanilir** | tamami kullanilir |

`keep_all=True` iken kota yalnizca **alt sinir** olur: `new[phase] =
max(0, kota - len(stok))`. Donen sozluge `"keepAll"` alani eklenir ve
`plan` alt komutunda `--keep-all` bayragi vardir.

Bu, "kesme" degiskenini tek basina acip kapatmayi saglar: F8-19 ve
F8-20 ayni taban ve ayni yeni etiketleri kullanir, tek fark bar
stogunun kesilip kesilmemesidir.

### Neden yeniden dengeleme zararli

Uc korpusun faz paylari ve toplam ER'si:

| Korpus | contact | bar | bearoff | race | Toplam ER |
|---|---|---|---|---|---|
| f816 kontrol (dogal) | ~%46 | ~%40 | ~%9 | ~%5 | **0,006873** |
| f819 (hedef paylar) | %35,16 | %45,24 | %14,16 | %5,44 | 0,008632 |
| f820 (`keep_all`) | %26,73 | %58,37 | %10,76 | %4,14 | 0,008094 |

Iki gozlem:

1. **Hedef paylara hic ulasilamadi.** `DEFAULT_TARGET_SHARES` contact
   icin %44,55 istiyor; F8-19 %35,16, F8-20 %26,73 elde etti. Sebep
   yapisal: 100K taban korpusunda yalnizca 30.300 contact pozisyonu
   var. Kota 44.563 olsa da stok yetmedigi icin contact **buyutulemez**,
   yalnizca kucultulebilir. `keep_all` contact'i kesmedi ama bar'i
   sisirdigi icin contact'in *payi* yine dustu.
2. **Pay ile ER ters yonde hareket etti.** bar payi %45,24 -> %58,37
   artarken bar ER'si 0,007811 -> 0,007888 (oran 1,0098) **degismedi**.
   contact payi %35,16 -> %26,73 dusurken contact ER'si 0,010460 ->
   0,009412 **iyilesti**. Yani "pay = kalite" varsayimi yanlis.

Sonuc: pay hedefleme, korpusun *bilesimini* degistirir ama istenen
fazda istenen kazanci uretmez. Kazanci ureten sey **mutlak pozisyon
sayisi ve cesitliligi**, pay degil.

### Dogru alternatif: ekleme (augmentation)

Kontrol korpusunu oldugu gibi tutup uzerine faz pozisyonlarini eklemek:

```
taban = runs/f815_split/all.npz          (90.027, dogal dagilim)
      + bearoff pozisyonlari             (14.156)
      + race pozisyonlari                ( 5.441)
      = ~109.600 pozisyon
```

Bu yaklasimin iki yapisal avantaji var:

1. **Contact/bar paylari degismez** — hicbir sey kesilmedigi icin
   gozlenen regresyon *tanim geregi* olusamaz.
2. **Karsilastirma kontrolun tam ust kumesidir** — tek degisken
   "eklenen faz pozisyonlari" olur; korpus buyuklugu ve pay degisimi
   ayni anda degismez.

F8-19/F8-20'nin yaptigi sey bunun tersiydi: tabani **degistirip**
(100K -> faz dengeli) uzerine eklemek. Bu, iki degiskeni ayni anda
oynatir ve hangi degiskenin hangi etkiyi yaptigini ayirmayi zorlastirir.

### Olcum gucu uyarisi

`reference_corpus_v2.json` test bolunmesi **15 oyun** iceriyor
(vaka basina ortalama 23,3). `bar` fazinda 83 vaka var ve kume
bootstrap GA genisligi +-0,0037. Gozlenen farklar (+0,0016) bu
genisligin yarisindan kucuk. Bu korpusla `bar` hakkinda **karar
vermek mumkun degil**; F8-19'daki "anlamli" sonuc da bu yuzden
kirilgan.

Kural: bir fazda karar vermek icin o fazda **>=100 vaka ve >=30 kume**
gerekir. Referans korpusu F8-21'de >=100 oyuna cikarilmalidir.

### Testler

`test_phase_corpus.py` +3: `keep_all` stogu asla kesmez, tum indeksleri
korur, stok kisa oldugunda varsayilanla ayni sonucu verir. Python
paketi 2134 -> **2137**, genel toplam 2642 -> **2645**.
## 78. Erken durdurma artefakti ve sabit adim protokolu

§77 "hangi korpus" sorusunu tartisti. Bu bolum ondan daha temel bir
sorunu anlatir: F8-17 / F8-18 / F8-19 / F8-20'nin dort ardisik
"regresyon" hukmu, korpusun degil **erken durdurmanin** urunuydu.

### Belirti

Dokuz modelin (kontrol + F8-19 + F8-20) kosu uzunlugu ile ER'si
arasindaki korelasyon:

```
corr(stepsRun, ER) = -0.7050        (n = 9)
```

Yani **daha uzun egitilen model daha iyi ER veriyor**. Bu, korpus
degiskeninin etkisini tamamen maskeleyecek gucte bir karisikliktir.

| Kol | Tohum | stepsRun | bestStep | stoppedEarly | bestValCe | ER |
|---|---|---|---|---|---|---|
| kontrol | 0 | 40.000 | 37.000 | hayir | 0,08735 | 0,006994 |
| kontrol | 1 | 40.000 | 39.000 | hayir | 0,08803 | 0,006874 |
| kontrol | 2 | 40.000 | 38.000 | hayir | 0,08828 | 0,006751 |
| F8-19 | 0 | 19.500 | 17.000 | **evet** | 0,13101 | 0,007309 |
| F8-19 | 1 | 15.000 | 12.500 | **evet** | 0,12885 | 0,009903 |
| F8-19 | 2 | 40.000 | 40.000 | hayir | 0,11840 | 0,008686 |
| F8-20 | 0 | 21.500 | 19.000 | **evet** | 0,11262 | 0,008969 |
| F8-20 | 1 | 40.000 | 39.500 | hayir | 0,10864 | 0,006474 |
| F8-20 | 2 | 10.000 | 7.500 | **evet** | 0,12458 | 0,008840 |

Varyasyon katsayisi (CV) dagilimin ne kadar bozuk oldugunu gosterir:

| Kol | CV (toplam ER) |
|---|---|
| kontrol | **%1,8** |
| F8-19 | %15,0 |
| F8-20 | %17,4 |

Kontrolun uc tohumu neredeyse ayni (0,006751 - 0,006994). Tedavi
kollarinda ayni tohumlar arasinda %15-17 sapma var. Bu sapma korpustan
degil, **her tohumun farkli adimda durmasindan** geliyor.

### Kok neden

`gnubg_distill.py` egitim dongusu:

```python
if metrics["ce"] < best_val - 1e-6:
    best_val = metrics["ce"]; best_step = step; stale = 0
    best_state = {k: v.detach().clone() for k, v in model.state_dict().items()}
else:
    stale += 1
    if patience > 0 and stale >= patience:
        stopped_early = True
        break
```

`patience=5` + `eval-every=500` = **2.500 adim** sabir penceresi.
Dogrulama CE'si 2.500 adim boyunca 1e-6'dan fazla iyilesmezse kosu
kesiliyor. 40.000 adimlik cosine programinda ogrenme orani hala
yuksekken (adim 10.000'de LR ~%75) bu pencere kolayca doluyor.

Sorun `best_state`'in geri yuklenmesi degil — o dogru calisiyor.
Sorun, **kosunun erken bitmesi**: model LR programinin sonuna
(ve dolayisiyla en iyi oldugu bolgeye) hic ulasmiyor.

### Cozum: `--patience 0`

`patience=0` iken `if patience > 0` kosulu hic saglanmaz; dongu
`steps` kadar doner. `best_state` yine izlenir ve en iyi dogrulama
CE'sine sahip agirliklar geri yuklenir, yani **erken durdurmanin
faydali kismi korunur**, zararli kismi (erken cikis) kaldirilir.

F8-21 bu protokolle kosturuldu. Dogrudan kanit:

| Kosu | stepsRun | bestValCe |
|---|---|---|
| F8-20 tohum 0 | 21.500 (erken) | 0,11262 |
| **F8-21 tohum 0** | **40.000 (sabit)** | **0,10786** |

Ayni korpus, ayni tohum, ayni recete — tek fark sabit adim. Dogrulama
CE'si 0,11262 -> 0,10786 (**%4,2 iyilesme**). Erken durdurma modeli
sistematik olarak **eksik egitiyordu**.

Uc tohumun tamami sabit adimla kosturuldugunda ER etkisi de olculdu
(v3 korpusu, kume bootstrap, 36 oyun):

| Faz | Vaka | F8-20 ER | F8-21 ER | Oran | %95 GA | Anlamli |
|---|---|---|---|---|---|---|
| toplam | 350 | 0,007527 | 0,006351 | **0,8439** | [-0,002266; -0,000289] | **evet** |
| contact | 209 | 0,008845 | 0,007319 | **0,8274** | [-0,002791; -0,000472] | **evet** |
| bar | 87 | 0,006632 | 0,006360 | 0,9590 | [-0,003074; +0,001707] | hayir |
| race | 54 | 0,003864 | 0,002593 | 0,6709 | [-0,005203; +0,000842] | hayir |

**Sabit adim tek basina toplam ER'yi %15,6 anlamli bicimde
iyilestiriyor.** F8-20 kontrolden %7,2 kotuydu; F8-21 kontrolden %9,5
iyi. Isaret dondu — yani F8-19/F8-20'nin "faz ekleme baslik metrigini
kotulestiriyor" sonucu korpusun ozelligi degil, **recete
artefaktiydi**.

Tohum 1 her iki kosuda da 40.000 adim kosmustu ve **bit-bit ayni**
sonucu verdi (`bestValCe` 0,10864; toplam ER 0,006911). Bu, egitimin
deterministik oldugunu ve karsilastirmanin tek degiskenli oldugunu
kanitlar.

### Gorunurluk: `earlyStopRatio`

Sessiz kirpilma dort hukmu bozdugu icin artik raporlanip uyariliyor.

`gnubg_distill.py` rapor sozlugune eklendi:

```python
"earlyStopRatio": (len(history) / steps) if steps else 0.0,
```

`phase_experts.py` esigi ve uyarisi:

```python
EARLY_STOP_WARN_RATIO = 0.5
...
if report.get("stoppedEarly") and report.get("earlyStopRatio", 1.0) < EARLY_STOP_WARN_RATIO:
    print(f"UYARI: {name} erken durdu ...", file=sys.stderr)
```

Kural: `earlyStopRatio < 0.5` olan bir kosunun metrigi **rapor
edilemez**; once sabit adimla yeniden kosulmalidir.

### Ikinci karisiklik: F8-17 / F8-18 kayb fonksiyonu

F8-17 ve F8-18 yalnizca erken durmadi, **kayb fonksiyonunu da
degistirdi**. `train_report.json` yapilandirmalari:

| Alan | Kontrol `f815_long` | F8-17 `raceall_v2` | F8-18 `raceall_v4` |
|---|---|---|---|
| `policyTemperature` | **0,1** | **0,0** | **0,0** |
| `weightDecay` | **0,0001** | **0,0** | **0,0** |
| `warmStart` | var | var | **yok** |
| `stepsRun` | 40.000 | **5.500** | **5.500** |
| `bestValCe` | 0,0874 | 0,5768 | 0,5101 |

`policy_temperature > 0` iken kayb listeye dayali
`KL(softmax(equity/T) || softmax(logits))`; `= 0` iken sert top-1
capraz entropi. Yani 0,577 vs 0,087 karsilastirmasi **iki farkli kayb
fonksiyonu arasinda** yapilmis ve anlamsizdir.

Sonuc: **F8-17 ve F8-18 hukümleri gecersizdir.** Bu iki deney
"yaris sonu korpusu" ve "tek tarafli bearoff korpusu" hipotezlerini
**reddetmedi**; **karara baglamadi**. Bu korpuslar hala denenmemis
sayilir. F8-21 korpusu ikisini de icerdigi icin ayri bir kosu
zorunlu degil, ama belgelerde "reddedildi" diye yazilmamalidir.

### Ucuncu duzeltme: `shuffle_pool` kaynak onceligini bozuyordu

Referans korpusu buyutulurken havuz karistirildi. Ilk uygulama tum
havuzu karistiriyordu ve kaynak karisimini bozdu:

| Kaynak | Karistirmadan once | Tum havuz karisik | Grup icinde karisik |
|---|---|---|---|
| gnubg2 | 664 | **304** | 674 |
| self | 286 | **646** | 276 |
| random | 50 | 50 | 50 |

Sebep: havuzda 40 `self` oyunu, 10 `gnubg2` oyunu var. Tum havuz
karistirilinca `_select_headline` (kotalari **kayit sirasina** gore
doldurur) once gelen `self` kayitlarini seciyor.

Duzeltme: `shuffle_pool` **kaynak grubu icinde** karistirir, gruplarin
sirasini `SOURCES` sirasinda tutar. Boylece gnubg2 onceligi korunur
ama yeni oyunlar baslik kumesine girebilir.

### Olcum gucu: referans korpusu v3

§77'deki ">=30 kume" kurali v2'de saglanmiyordu. v3 korpusu:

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

Uc faz da artik >=30 kume kosulunu sagliyor. Kontrol kolu v3 uzerinde
yeniden olculdu:

| Kol | Toplam ER | contact | bar | race |
|---|---|---|---|---|
| v3 kontrol (3 tohum) | 0,007021 | 0,008785 | 0,006004 | 0,001833 |
| F8-20 (3 tohum) | 0,007527 | 0,008845 | 0,006632 | 0,003864 |
| F8-21 (3 tohum) | **0,006351** | **0,007319** | 0,006360 | 0,002593 |

**Olcum gucunun neden onemli oldugu somut olarak goruldu.** Ayni
kontrol modeli, ayni `race` fazinda:

| Korpus | Kontrol race ER | Kume |
|---|---|---|
| v2 | 0,005254 | 15 |
| v3 | **0,001833** | **30** |

2,87 kat fark. v2'nin 15 oyunluk yaris kumesi birkac zor vakaya
dayaniyordu; bu yuzden F8-16 / F8-19 / F8-20 "yaris fazi %28,8
iyilesiyor" gordu. v3'te ayni kol yaris fazinda **%41,4 kotu** cikiyor
(anlamsiz). Yani **yaris kazanci kanitlanmamis**; v2 uzerinde uretilen
`receteye-girer` hukmu geri cekilmistir.

Ders: bir faz hakkinda karar vermek icin o fazda >=30 kume sart. Daha
az kumeyle alinan "anlamli" sonuc, korpus degistiginde isaret
degistirebilir.

### Testler

`test_phase_experts.py` +3: `earlyStopRatio` raporlaniyor mu, esik
altinda uyari veriyor mu, esik ustunde sessiz kaliyor mu.
`test_corpus2.py` +1: `shuffle_pool` gnubg2 onceligini koruyor mu.
Python paketi 2137 -> **2145**, genel toplam 2645 -> **2653**.

## 79. F8-22 -- Adim butcesi mi kapasite mi? Yakinsama egrisi

F8-21'in ikincil bulgusu bir sonraki adimi belirsiz birakti: `large`
profilinin uc tohumunda da `bestStep` 37.000-39.500 cikti, yani dogrulama
CE'si 40.000 adimlik kosunun **sonuna kadar** dusmeye devam etti. Bu,
"kapasiteyi artiralim mi?" sorusunu sormadan once "adim butcesi yeterli
mi?" sorusunu kapatmayi zorunlu kilar: `xlarge` 40.000 adimda daha da az
yakinsamis olacagi icin karsilastirma "hangisi daha hizli ogreniyor"a
indirgenir ve kapasite hakkinda hicbir sey soylemez.

### Kosinus programi adim butcesine gore olceklenir

Bu, F8-22'nin en kolay gozden kacan tasarim tuzagi. `--lr-schedule cosine`
programi `lrFinalRatio`'ya **butce sonunda** iner:

| Adim | F8-21 (40.000 butce) | F8-22 (150.000 butce) |
|---|---|---|
| 10.000 | 0,000868 | 0,000990 |
| 20.000 | 0,000550 | 0,000961 |
| 40.000 | **0,000100** | 0,000851 |
| 150.000 | -- | **0,000100** |

Yani 40.000. adimda F8-21 ogrenmeyi bitirmisken F8-22 hala 8,5 kat
yuksek ogrenme oraninda. Iki kosunun **ara adimlardaki** val CE'si iki
farkli rejimde olculmustur ve kiyaslanamaz. Elmayla elma karsilastirma
yalnizca **son adimda** gecerlidir; bu yuzden ana olcut `bestValCe`'dir.

`f822_curve.cosine_lr` bu farki her kontrol noktasi icin sayisal olarak
raporlar, boylece tablo okunurken tuzak gorunur kalir.

### Diz noktasi tanimi

"Egri nerede duzlesti?" sorusunu sayisallastirmanin ilk denemesi
"son `window` olcumde dusus < `eps`" idi. Bu tanim **yanlisti**: CE'nin
yukseldigi bolgelerde de tetikleniyordu (F8-21 tohum 0 icin 12.000. adimda
yanlis pozitif, oysa CE orada 0,1176'dan 0,1209'a cikmisti).

Dogru tanim **kalan kazanc** uzerinden:

> Diz noktasi, kendisinden sonra `eps`'den fazla iyilesme bulunmayan ilk
> olcumdur. Son olcum aday degildir -- orada "sonrasinda iyilesme yok"
> bos bir ifadedir.

Bu tanim monotonluk varsaymaz ve yukselen bolgelerde tetiklenmez. Tek bir
`eps` secmek keyfi olacagi icin uc esik birlikte raporlanir (0,0005 /
0,0002 / 0,0001); esik kuculdukce diz noktasi geriye kayar.

### Arac

`ml/f822_curve.py` (`--run`, `--out`, `--md`) `train_report.json`'un
`valHistory`'sini okur, sabit kontrol noktalarinda (10k/20k/40k/60k/80k/
100k/120k/150k) CE ve LR'yi tablolar, uc esikte diz noktasi arar, F8-21'in
uc tohumunun `bestValCe` ortalamasiyla karsilastirir ve Turkce markdown
uretir. Kosu bir kontrol noktasina **ulasmadiysa** o satir tabloya
girmez -- deger uydurulmaz.

`ml/tests/test_f822_curve.py` (27 test) `cosine_lr`'nin iki ucunu ve
monotonlugunu, `at_step`'in kosu disi adimlar icin `None` donmesini,
`knee`'nin yukselen bolgede tetiklenmemesini ve son olcumu aday
saymamasini, `build_report`'un ER dosyasi yokken/varken davranisini ve
markdown bolumlerini dogrular. Python paketi 2145 -> **2173**, genel
toplam 2653 -> **2681**.

### Sonuclar

Tek degisken adim butcesi (40.000 -> 150.000), tek tohum, korpus ve
recete F8-21 ile birebir.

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

Diz noktasi 133.000 (esik 0,0005 ve 0,0002) / 145.000 (esik 0,0001).
`bestValCe` **0,10539**, `valTop1` 0,8459, `valValueMse` 0,01091,
`stoppedEarly` False. F8-21'in uc tohum ortalamasi 0,10901 idi: **%3,3
CE iyilesmesi**.

**Ama ER iyilesmedi.**

| Kol | Adim | bestValCe | v3 toplam ER | contact | bar | race |
|---|---|---|---|---|---|---|
| F8-21 tohum 0 | 40.000 | 0,10786 | **0,005934** | 0,006876 | 0,005782 | 0,002537 |
| F8-22 tohum 0 | 150.000 | **0,10539** | 0,006757 | 0,007828 | 0,007000 | 0,002222 |
| F8-21 uc tohum ort. | 40.000 | 0,10901 | 0,006351 | 0,007319 | 0,006360 | 0,002593 |

Eslesmis kume bootstrap (36 oyun): toplam oran 1,1387, fark +0,000823,
%95 GA [-0,000740; +0,002251], **anlamsiz**. contact 1,1385, bar 1,2107,
race 0,8759 -- hicbiri anlamli degil.

### CE -> ER gecis egimi

Ayni korpusta egitilmis yedi kol (f820 x3, f821 x3, f822 x1) uzerinde
`bestValCe` -> v3 ER regresyonu:

| Buyukluk | Deger |
|---|---|
| Pearson r | **+0,876** (n=6, f822 disinda) / +0,833 (n=7) |
| egim | **+0,12135** |
| kesisim | -0,00667 |
| F8-22 tahmin / gercek | 0,006119 / 0,006757 (sapma +0,000638) |

Egim 0,12 demek: CE'de 0,0025'lik dusus ER'de yalnizca ~0,0003 (**%5**)
iyilesme ongorur -- v3'un cozunurlugunun altinda. F8-22'nin sapmasi
f820/f821'in artiklarinin (+-0,0008) icinde, yani aykiri degil.

Korpular **arasi** korelasyon ise +0,269 (n=10): kontrol kolu en iyi
CE'ye (0,08735) ama en kotu v3 ER'ye (0,007021) sahip. **CE yalnizca ayni
korpus icinde karsilastirilabilir.**

### Neden: ER bir sadakat olcumudur

v3 ER'si **gnubg 2-ply'nin tercihine** gore olculur. Bu nedenle 2-ply'yi
daha iyi taklit eden ag daha dusuk ER alir; 2-ply'den **daha iyi oynayan**
ag daha **yuksek** ER alir. Ag v3 uzerinde 2-ply'ye 0,0063 ER ile
yakinsamis durumda -- yani tavana yakin. Bu tavani asmanin yolu daha fazla
adim veya parametre degil, **daha guclu etiket** (3T rollout / 3-ply+) ve
**cikarimda arama**dir.

`ppg_xlarge_100k.json` ayni agin 2-ply'ye karsi -0,1709 ppg kaybettigini
gosteriyor: kucuk ER farklari oyun boyunca birlesiyor. Uzun vadede karar
metrigi **ppg / mac puani** olmalidir; ER hizli eleme icin kalir.

### Yol haritasi sonucu

F8-23'un "once adim butcesini coz, sonra kapasite" gerekcesi ortadan
kalkti. `xlarge`'in tek argumani "`large` doymadi" idi; doyan sey CE,
doymayan sey ER. F8-23 yeniden tanimlanir: (a) **etiket gucu** testi
(3T rollout / 3-ply hedefler, ayni mimari) ve (b) **cikarim aramasi**
(1-ply -> 2-ply). Kapasite testi ancak etiket tavani yukseldikten sonra
anlamlidir.

## 80. F8-23 -- ppg dogrulamasi: CE kazanci oyun gucune gecmiyor

F8-22'nin yakinsama egrisi (bolum 79) su soruyu acik birakti: 3,75 kat
fazla adim ve %3,3 CE kazanci **gercek oyunda** gorunuyor mu? ER bir
sadakat olcumudur (bolum 79), bu yuzden cevap bagimsiz bir metrikle
verilmelidir.

### Tasarim

| Alan | Deger |
|---|---|
| arac | `ml/vs_gnubg.py` (kupsuz para oyunu, eslesmis zar + renk takasi) |
| cikarim | `search1` (1-ply) |
| rakip | gnubg 2-ply |
| oyun | 1.000 / kol (500 cift) |
| tohum | 2026 (iki kol ayni zar dizisi) |
| isci | 8 |

Kollar: **control** = F8-21 tohum 0 (40.000 adim), **treatment** = F8-22
tohum 0 (150.000 adim). Tek degisken adim butcesi.

### Sonuc

| Kol | ppg | %95 GA | Kazanma | Ort. hamle |
|---|---|---|---|---|
| control | **-0,223** | [-0,310; -0,136] | 0,433 | 55,70 |
| treatment | **-0,230** | [-0,317; -0,144] | 0,419 | 56,22 |

Eslesmis fark (treatment - control): **-0,014**, %95 GA
[-0,188; +0,160], SE 0,0891, ayni skorlu cift 177/500 (%35,4).
**Anlamli degil.**

### Neden bu bir "gucsuzluk" sonucudur

On-kayitli guc analizi (PHASES bolum 75) 1.000 oyunun cozunurlugunu
~0,15 ppg olarak sabitlemisti. Gozlenen yari-genislikler 0,154 (kol
basina) ve 0,174 (eslesmis) -- beklentiyle uyumlu. Yani bu kosu
**"felaket yok" kontroludur**: F8-22 belirgin sekilde daha kotu olsaydi
gorurduk, ama 0,05'lik bir farki bu orneklem goremez.

### Eslesmis tasarim neden yardimci olmadi

`ml/f823_ppg_compare.py` iki kontrol noktasini cift basina eslestirir
(`d_i = sum(treatment_i) - sum(control_i)`). Ayni skorlu cift orani
yalnizca %35,4: iki ag ayni zarda oyunlarin cogunu **farkli** oynuyor,
yani `d_i` gurultusu bagimsiz orneklemden kucuk degil. Sonuc: eslesmis
SE (0,0891) eslesmemis SE'den (0,062) **buyuk** cikti.

Ders: ppg olcumunde tek guc kaynagi **oyun sayisidir**. Eslesmis tasarim
zar gurultusunu kontrol ettigi icin korunur, ama "daha az oyunla karar
verir" varsayimi kullanilmaz.

### Sonuc

F8-22.8 (ogretmen tavani) deneysel olarak dogrulandi: ayni 2-ply
ogretmenden damitilan iki ag, ogretmenin seviyesinde bulusur. Uretim
modeli **F8-21 tohum 0** olarak kalir (en iyi v3 ER: 0,005934).

Bu, F8-23'un iki kolunu da gerekcelendirir: **Kol A** (etiket gucu) ve
**Kol B** (cikarim aramasi) ogretmeni degistirmez, yalnizca mevcut
ogretmeni daha iyi kullanir. Tavani asmak icin F8-24 **TD kendi kendine
oyun** olmalidir.

Ayrinti: `ml/artifacts/f823_ppg_compare.{json,md}`, `ASSUMPTIONS.md`
F8-23.1 - F8-23.2.

### Kol A sonucu -- 3T-cal deger hedefi oyun gucune gecmiyor

10.000 pozisyonluk 3T korpusu (221.814 aday, adayOrt 22,2) uzerinde
6 kol egitildi (ctl/t3cal x tohum 0,1,2; 6.000 adim, `large` profil,
isinma `capacity30k_rd_sweep/large/seed0`). v3 test bolunmesinde
eslesmis kume bootstrap (birim = oyun, 36 kume):

| Faz | Vaka | Kontrol ER | Tedavi ER | Oran | %95 GA | Anlamli |
|---|---|---|---|---|---|---|
| **toplam** | 350 | 0.011935 | 0.012220 | 1.0239 | [-0.000163; +0.000782] | hayir |
| contact | 209 | 0.009914 | 0.010000 | 1.0087 | [-0.000439; +0.000595] | hayir |
| bar | 87 | 0.009663 | 0.009893 | 1.0238 | [-0.000174; +0.000681] | hayir |
| race | 54 | 0.023420 | 0.024562 | 1.0488 | [-0.000483; +0.004014] | hayir |

Karar `receteye-girmez`: toplam ER anlamli kotulesmedi ama yaris fazi
kazanci **-4,9%** (kural en az +%10 istiyor).

**Kapsam siniri.** Bu kosu uretim seviyesinde degil. Isinma modelinin
kendisi v3'te 0,013760 veriyor; ince ayar 0,011935'e cikardi, ama
F8-21 uretim modelinin 0,005934 seviyesinin iki kati uzaginda kaldi.
Ezberleme teshisi: `trainCe 0,0733` vs `valCe 0,1053` (fark 0,0320;
F8-21'de 0,0043). 9.000 egitim pozisyonu uzerinde ~43 gecis deger
kafasini ezberletiyor. Bu yuzden negatif sonuc 3T-cal'in uretim
modelinde ise yaramadigini **kanitlamaz**; kontrollu tekrar (ayni
protokol, isinma = F8-21 uretim checkpoint'i) `a2_ctl` / `a2_t3cal`
olarak kosuldu.

**Arac dersi.** `gnubg_distill.py train-policy --out` bir torch
checkpoint yazar, ONNX degil. ONNX ayri bir adimdir
(`ml/export_onnx.py --checkpoint ... --out ... --profile large
--output-version 2`). Ilk kosuda `--out model.onnx` verildigi icin
olcum `INVALID_PROTOBUF : Protobuf parsing failed` ile dustu; akis
`train_kol_a.ps1` icinde iki adima bolundu.

Ayrinti: `ml/artifacts/f823_kol_a_v3_race_recipe.{json,md}`,
`PHASES.md` §75.

### Kontrollu tekrar (a2) -- uretim isinma noktasi

Ayni protokol, isinma noktasi F8-21 uretim checkpoint'i
(`ml/runs/f821/seed{0,1,2}/checkpoint.pt`, v3 ortalama 0,006351):

| Kol | v3 ER | contact | bar | race |
|---|---|---|---|---|
| kontrol (a2_ctl, 3 tohum) | 0.007302 | 0.007850 | 0.008011 | 0.004037 |
| tedavi (a2_t3cal, 3 tohum) | 0.007498 | 0.008174 | 0.008027 | 0.004031 |
| oran | 1.0269 | 1.0412 | 1.0019 | 0.9985 |
| %95 GA (toplam) | [-0.000167; +0.000795] | | | |

Karar yine `receteye-girmez` (yaris kazanci +0,2% < %10). Uretim
seviyesinde de 3T-cal oyun gucune gecmiyor; **F8-23 etiket-kalitesi
ekseni kapanmistir**.

**Asil bulgu: korpus bilesimi sinirlayici.** a2'nin kontrol kolu
basladigi modelden her tohumda kotulesiyor (0,005934 -> 0,007009;
0,006911 -> 0,007589; 0,006209 -> 0,007309; ortalama **+15,0%**), yaris
fazi ise **+55,7%** (0,002593 -> 0,004037). Sebep faz dagilimi: 10.000
pozisyonun %53,7'si contact, %45,1'i bar, yalnizca %0,76 bearoff ve
%0,46 yaris. Uretim korpusunda yaris payi %4,14, bearoff payi %10,76. Kucuk ve
faz-dengesiz bir set, uretim modelinin yaris/bearoff yetenegini
seyreltiyor. 3T-cal'in kendisi notr davrandi.

Ayrinti: `ml/artifacts/f823_kol_a2_v3_race_recipe.{json,md}`.

## 81. F8-24 -- TD kendi kendine oyun: olculmus altyapi ve kapi tasarimi

F8-23, damitmanin ogretmen tavanini asmadigini olctu. F8-24 ogretmensiz
hedefe gecer. Bu bolum **plani** ve planin dayandigi **olcumleri**
kaydeder; sonuclar ayri bir bolumde islenecektir.

### Olculen altyapi

| Bilesen | Olcum | Not |
|---|---|---|
| `Backgammon.SelfPlay`, depth 0 | 3,23 oyun/s, 532 KB/oyun | 1 is parcacigi, 12 etiketleme dilimi CPU'yu doldururken |
| `Backgammon.SelfPlay`, depth 1 | 0,02 oyun/s, 501 KB/oyun | 160x pahali |
| H2H kapi (`--eval-model`) | 5,6 oyun/s | 40 oyun 7,2 s |
| Shard alanlari | `ChosenVector`, `Q`, `PolicyTargetCs`, `CandidateVectors`, `Winner`, `ResultPoints`, `CubeValue`, `LearnerSide` | TD(lambda) ve Q politika hedefi icin yeterli |
| `ml/train_v2.py` | `--init-from`, `--resume`, `--lam`, `--iterations`, `--games`, `--steps` | her iterasyonda ONNX ihrac eder |

H2H duman testi (F8-21 tohum 0 vs F8-22 tohum 0, 40 oyun, depth 0): %60
galibiyet, ortalama +0,55 +/- 0,29, %95 GA [-0,02; +1,12]. Anlamsiz ve
F8-23'un ppg sonucuyla tutarli -- kapi dogru calisiyor.

### Tasarim kararlari

1. **Depth 0 oyun uretimi.** TD'de arama hedefi ureten surectir; pahali
   arama oyun sayisini dusurur ve varyansi patlatir. Klasik TD-Gammon
   aramasiz oynar. Arama iyilestirmesi cikarimda (`search1`) yapilir.
2. **H2H iterasyon kapisi.** ppg 1.000 oyunda ~0,15 ppg cozunurluk verir
   ve 45 dk surer; 20 iterasyon = 15 saat ve hala kor. H2H 500 oyun 90 s
   surer ve dogrudan mevcut sampiyona karsi gucu olcer.
3. **Hibrit veri.** Her iterasyonda kendi kendine oyunun yanina gnubg
   etiketli veri (F8-20 korpusu) karistirilir; damitma seviyesinden
   uzaklasmayi engeller.
4. **Warm start.** F8-21 tohum 0 checkpoint'inden baslanir. Sifirdan TD
   backgammon'da hesaplanamaz.
5. **Yedek.** F8-21 tohum 0 uretimde kalir; F8-24 kapiyi gecemezse
   reddedilir.

### On-kayitli karar kurali

Kabul: son ppg eslesmis tasarimda anlamli iyi VE v3 ER anlamli
kotulesmiyor. Aksi halde ret; sonraki adim daha guclu ogretmen
(gnubg 4-ply / rollout etiketleri).

Ayrinti: `PHASES.md` §76, `ASSUMPTIONS.md` F8-24.1 - F8-24.2.

### Sonuclar -- F8-24 reddedildi

Iki kosu yapildi. **F8-24a** (lr 1e-3, 2.000 oyun/iterasyon) 2. iterasyondan
sonra ayristi: v3 ve sonrasi sampiyondan anlamli kotu (v3 %44,75,
-0,1700 [-0,3313; -0,0087]; v4 depth 1'de %39,00, -0,3850
[-0,5852; -0,1848]). **F8-24b** (lr 1e-4, 4.000 oyun/iterasyon, 10
iterasyon) kararli kaldi ama ER'yi anlamli kotulestirdi.

| Denetim | v3 toplam ER | fark (eslesmis GA) | temas | bar | yaris |
|---|---|---|---|---|---|
| F8-21 s0 (sampiyon) | 0,005934 | -- | 0,006876 | 0,005782 | 0,002537 |
| F8-24b v5 | 0,009169 | +0,003234 [+0,001240; +0,005617] | 0,011474 | 0,006851 | 0,003981 |
| F8-24b v6 | 0,009614 | +0,003680 [+0,001549; +0,006114] | 0,012545 | 0,006471 | 0,003333 |
| F8-24b v10 | 0,012414 | +0,006480 [+0,003286; +0,010014] | 0,015660 | 0,011310 | **0,001630** |

On-kayitli kuralin (a) kosulu 1.000 oyunluk ppg ile de olculdu
(`ml/runs/f824b/v10_search1.json`, yol `search1`, gnubg 2-ply, tohum
2026, 500 cift): v10 **-0,1180** [-0,2040; -0,0320] vs sampiyon
**-0,2230** [-0,3100; -0,1360]. Eslesmis fark **+0,2100**
[-0,0080; +0,4280] -- **anlamli degil** (ayni skorlu cift 123/500).

Vaka duzeyi ER teshisi: 350 vakanin **266'si bit-bit ayni (%76,0)**,
61 kotulesen, 23 iyilesen; en kotu 20 vaka farkin **%94,4**'u. Yani
ER kaybi genel bir bozulma degil, ~20 temas/bar blunder'i.

**Iki kosul da ihlal edildi -> reddedildi**; F8-21 tohum 0 uretimde
kalir.

### Dort mimari ders

1. **H2H kapi tek basina karar verdirmez.** v10 depth 0'da iki tohumda
   da anlamli iyi (+0,2250 [+0,0691; +0,3809] ve +0,1663
   [+0,0555; +0,2770]), depth 1'de de anlamli iyi (%58,00, +0,2150
   [+0,0186; +0,4114]) -- ama ER'si 2,1 kat kotu ve ppg farki anlamli
   degil. Kazanc depth 1'e **tasiyor**, fakat gnubg'ye karsi olculebilir
   bir ustunluge donusmuyor. Depth-1 kazanci monoton degil (v5 %49,50
   notr, v6 %53,50 notr, v10 %58,00 anlamli). Kapi yalnizca "ayni
   rejimde daha iyi mi" sorusunu yanitlar; **ER veya ppg yerine
   gecmez**.
2. **Kendini-pekistirme kaymasi olculebilir.** `value_loss` (kendi TD
   hedeflerine uyum) monoton duserken (1,0121 -> 0,8943) gnubg ER monoton
   kotulesir. Agdan bagimsiz `probe_mc_ce` 6. iterasyonda dibi gorur
   (1,4237) -- gercek optimum it5-6, H2H kapi ise v10'u secer. Yani
   **egitim kaybi bir durma olcutu degildir**; dis referans sarttir.
3. **ER yalnizca politika sadakatini olcer.** v10 pozisyonlarin
   %76'sinda politikayi bit-bit ayni birakir; ayni egitim deger
   fonksiyonunu iyilestirir, ki bunu ER goremez, depth-1 H2H gorur.
   Iki olcut farkli seyleri olcer; on-kayitli kural bu yuzden ikisini
   birden ister.
4. **Faz asimetrisi.** Temas ER monoton ve anlamli kotulesir; bar notr;
   yaris monoton **iyilesir** (0,002537 -> 0,001630, %36; n=54, anlamsiz).
   Yaris pozisyonlarinin terminal sonucu temiz oldugu icin TD onlari
   ogrenebiliyor. Bu, faz uzmanlasmis aglar icin dogrudan bir ipucudur.

### Eksik kalan mimari parca

Plandaki **hibrit capalama** uygulanmadi: F8-20 korpusu bir politika
npz'sidir (`x/offsets/best/dist`), `ReplayBuffer` ise yalnizca `bgsp`
oyun kaydi alir; karistirma ayri bir mekanizma gerektirir. Capasiz TD
yalnizca kendi hedeflerine yakinsar. F8-25 bu parcayi ekler
(`--anchor-npz` + `--anchor-fraction`).

Ayrinti: `PHASES.md` §76, `ASSUMPTIONS.md` F8-24.3 - F8-24.5.
## 82. F8-25 -- Capalanmis TD: kayma durdu, guc kazanci yok

F8-24'un teshis ettigi ER kaymasi (0,005934 -> 0,012414) **denetimli capa**
ile durduruldu. Her yinelemede TD orneklerine F8-20 korpusundan sabit %30
oraninda gnubg etiketli ornek karistirildi.

### Yeni bilesenler

- **`ml/anchors.py`** -- npz yukleyici + ornek uretici. `load_anchor_npz`
  semayi dogrular (221 vektor, monoton `offsets`, `best` sinirlari);
  `build_anchor_samples` NaN `dist` satirlarini deger egitiminden cikarir
  ve NaN `cand_equity` adaylarini **dusurur** (maskelemez -- `critical.py`
  sonlu olmayan `q`'da hata verir). Politika hedefi
  `softmax(cand_equity / 0,05)`.
- **`train_v2.py` capa kablolamasi** -- `--anchor-npz`, `--anchor-fraction`,
  `--anchor-max`, `--anchor-temperature`, `--anchor-seed`; `_mix_anchors()`
  hedef payi **beyin basina ayri** uygular, TD havuzu hedefe yetmiyorsa
  capa sayisini kucultur (hedefi asla asmaz); 7 yeni metrik alani.
  Yan urun: `subsample_value` `equity_target`'i dusuruyordu, duzeltildi.
- **`ml/config_f825.yaml`** -- pay 0,3, lr 1e-4, 4.000 oyun/iterasyon,
  10 iterasyon, `large` profil.

### Olcumler

| Olcut | F8-24b v10 | F8-25 v10 | Karar |
|---|---|---|---|
| v3 ER | 0,012414 (+0,006480 **A**) | **0,006586 (+0,000651, GA sifiri iceriyor)** | kayma durdu |
| Ayni vaka | 266/350 (%76,0) | **290/350 (%82,9)** | daha sadik |
| ppg | -0,1180 (+0,2100, anlamsiz) | -0,2020 (+0,0420, anlamsiz) | kazanc yok |
| H2H depth 0 | %55,25 (+0,2250 **A**) | %53,75 (+0,2075 **A**) | korundu |
| H2H depth 1 | %58,00 (+0,2150 **A**) | %44,00 (-0,1200, notr) | kayboldu |

ER egrisi F8-24b'de **monoton kotulesiyordu** (0,009169 -> 0,009614 ->
0,012414); F8-25'te **monoton iyilesiyor** (0,008829 -> 0,007686 ->
0,006586). On-kayitli kuralin (b) kosulu saglandi, (a) saglanmadi ->
**notr**; F8-21 tohum 0 uretimde kalir.

### Mimari ders

**Capalama ER ile arama gucu arasinda gercek bir takastir.** Capa
politikayi referansa cektigi icin ER'yi kurtarir; ama ayni sekilde
**deger sinyalini de** referansa ceker, bu yuzden depth-1 arama kazanci
kaybolur (F8-24b'de +0,2150 anlamli, F8-25'te -0,1200 notr). Depth-0
kazanci korunur cunku depth-0 tam olarak politika dagilimini olcer.

Ikinci ders: **capa kalitesi bir tavandir.** F8-20 korpusu 2-ply gnubg
etiketidir -- zaten sahip oldugumuz ogretmen seviyesi. `probe_mc_ce` dibi
F8-24b'de 1,4237, F8-25'te 1,4428: capa agdan bagimsiz probe'a hafif bir
tavan koyuyor. Mekanizma dogru, ogretmen yetersiz.

Ayrinti: `PHASES.md` §77, `ASSUMPTIONS.md` F8-25.1 - F8-25.3.

## 83. F8-26 -- Cikarim aramasi: degerlendirici aramayi sinirliyor

F8-23 Kol B (cikarim aramasi) olculdu ve kapandi. Sonuc, arama
mimarisinin degil **deger kafasinin** darboaz oldugunu gosteriyor.

### Yeni bilesenler

- `ml/runs/f826/run_paths.ps1` -- ayni modeli `policy` ve `value`
  yollarinda ardisik olcen kosucu (gitignore'lu).
- `ml/runs/f826/f821s0_{policy,value}.jsonl` -- 500 ciftlik ppg
  kontrol noktalari; `search1` kolu `ml/runs/f823/f821s0_search1.jsonl`
  ile ayni zar dizisini (tohum 2026) paylasir, yani eslesmis test gecerli.
- `ml/runs/f826/er_pv_f821s0.json` -- `er_paths.py measure --paths
  policy,value` ciktisi; yol basina ER ve faz kirilimi.

### Olcum

| Yol | ppg | %95 GA | ER (v3) | bar | contact | race |
|---|---|---|---|---|---|---|
| `policy` | -0,2080 | [-0,2940; -0,1240] | 0,005934 | 0,005782 | 0,006876 | 0,002537 |
| `search1` | -0,2230 | [-0,3100; -0,1360] | -- | -- | -- | -- |
| `value` | -0,4260 | [-0,5250; -0,3270] | 0,017209 | 0,007264 | 0,009124 | 0,064519 |

Eslesmis: `policy` - `search1` = +0,0300 [-0,1900; +0,2480] anlamsiz;
`value` - `policy` = -0,4360 [-0,6440; -0,2280] anlamli.

### Iki mimari ders

1. **Arama, degerlendiricisinin ER'sini asamaz.** `search1` her aday
   icin 21 zar x rakip afterstate'i deger kafasiyla puanlar. Deger
   kafasi 0,0172 ER'deyken arama, politika kafasinin 0,0059 ER'lik
   bilgisini geri getiremez; sonuc politika seviyesine yapisir
   (-0,2230 vs -0,2080). Arama derinligini artirmak (2-ply, 3T) bu
   tavani yukseltmez -- once degerlendirici duzelmelidir. Bu, F8-23
   Kol A'nin (3T-cal) neden kazanc vermedigini de aciklar.

2. **Deger kafasi bakisa gore simetrik degil.** 200 vaka / 4880
   afterstate: `max |V(turn) + V(opp)| = 1,986`, argmax uyusmasi
   %58,5. Iki yol da mantiksal olarak dogru oldugu icin bu bir kod
   hatasi degil; F8-21 egitimi `--augment-perspectives` kullanmadi ve
   ag simetriyi veriden ogrenemedi. Simetri, arama icin onkosuldur:
   asimetrik bir degerlendiriciyle 1-ply arama sistematik olarak yanli
   aday secer.

### Faz kirilimi neden onemli

Deger kafasinin faz kirilimi cok dengesiz: bar 0,0073 ve contact
0,0091 politika kafasina yakin (0,0058 / 0,0069), ama **race 0,0645
vs 0,0025 -- 25,4 kat**. Yani deger kafasi butunde "biraz kotu"
degil, yarista neredeyse ise yaramaz. Faz-uzmanlastirma planinin ilk
hedefi yaris olmalidir.

### Secici teshisi: ag faza gore farkli bakis kurali ogrenmis

Ayni 350 vaka uzerinde bes secici olculdu (`ml/runs/f826/sym_diag.py`):

| Secici | ER | bar | contact | race |
|---|---|---|---|---|
| `policy` | 0,005934 | 0,005782 | 0,006876 | 0,002537 |
| `value` (pers=turn) | 0,017209 | 0,007264 | 0,009124 | 0,064519 |
| `oppvalue` (pers=opp) | 0,038194 | 0,029839 | 0,050278 | 0,004889 |
| `symvalue` (ortalama) | 0,013229 | 0,013943 | 0,015569 | 0,003019 |
| `racefix` | 0,007720 | 0,007264 | 0,009124 | 0,003019 |

Uc mimari sonuc:

1. **Bakis acisi hatasi yok.** `oppvalue` butunde en kotu (0,0382);
   egitim korpusu aday vektorlerini `perspective=turn` ile kuruyor
   (`gnubg_distill.py:688`), yani `choose_value` egitimle tutarli.
   `search1`'in rakip cevaplari icin `perspective=opponent` kullanmasi
   da tutarli: orada "hamleyi yapan" rakibin kendisidir.

2. **Ag faza gore farkli kural ogrenmis.** `value` contact/bar'da iyi,
   yarista cokuyor; `oppvalue` tam tersi. Bu, "ag simetrik degil"
   teshisinin mekanizmasidir: ag contact/bar'da "aktif = hamleyi yapan",
   yarista "aktif = sirada olan" kuralini ogrenmis. Iki kural ayni
   anda dogru olamaz, bu yuzden tek bir bakis butunde ise yaramaz.

3. **Faz kosullu duzeltme acigi neredeyse kapatiyor.** `racefix`
   (yarista `symvalue`, digerlerinde `value`) 0,007720 veriyor --
   `policy`'nin 0,005934'unun hemen ustunde. Yani deger kafasi
   yarista duzeltilirse kullanilabilir. Dogru cozum yamalamak degil,
   `--symmetry` (F7-116) ile **antisimetrik egitmek**: ag tek bir
   kural ogrenmek zorunda kalir.

Ayrinti: `PHASES.md` §78, `ASSUMPTIONS.md` F8-26.1 - F8-26.4.


## 84. F8-27 -- Antisimetrik egitim on-kaydi

**Amac.** F8-26'nin teshis ettigi "faza gore iki celiskili bakis kurali"
arizasinin mimari mi yoksa hedef mi oldugunu ayirmak. Tedavi F7-116
`--symmetry` (Higgins agirlik simetrisi).

**Neden bu mimari dogru arac.** `T = flip_perspective` bir involusyon
(`T^2 = I`), bu yuzden 221 boyutlu giris uzayi `V-` (109) ve `V+` (112)
olarak ikiye ayrilir. Tek kol `u = x @ Q_minus` uzerinde **yanlilik
(bias) icermeyen** dogrusal katmanlar + `tanh` ile `h(Tx) = -h(x)`
**tam** saglanir; cift kol `s = x @ Q_plus` uzerinde serbest GELU MLP
`e(Tx) = e(x)` verir. Kafalar yanliliksizdir ve
`probs = softmax(cat([a+b, a-b]))` ile `probs(Tx) = Pi probs(x)`,
equity `2b0+4b1+6b2` **tam tek** olur. Yani ag antisimetriyi ogrenmek
zorunda degil, **dogar**. F8-26'nin "iki celiskili kural" arizasi bu
mimaride yapisal olarak imkansizdir.

**Kurulum.** Iki kol, ikisi de sifirdan (mimari farkli, sicak baslangic
anlamsiz), ayni korpus ve F8-21 hiperparametreleri:

- **C** = kontrol, `--symmetry` yok
- **S** = tedavi, `--symmetry --symmetry-mode basis`

**On-kayitli karar kurali** (`PHASES.md` §79'da sonuclardan once
yazildi): (1) S'de `value` ER'si `policy` ER'sinin altinda olmali;
(2) S'de `max |V(turn) + V(opp)|` C'nin altina inmeli ve argmax uyumu
0,557'nin ustune cikmali; (3) S'de yaris ER'si 0,003'un altina inmeli;
(4) S'nin `search1` ppg'si -0,2230'u anlamli gecmeli.

**Yeni bilesenler.**

- `ml/value_diag.py` -- bes secicili teshis (`policy`, `value`,
  `oppvalue`, `symvalue`, `racefix`), gnubg referans onbellegi ve
  antisimetri ozeti (`max |V(turn)+V(opp)|`, ortalama, argmax uyumu).
  F8-26'nin `ml/runs/f826/sym_diag.py`'siydi; gitignore'lu oldugu icin
  `ml/`'ye tasindi ve 30 test eklendi. Sampiyon uzerinde F8-26
  sayilarini **birebir** uretir (0,005934 / 0,017209 / 0,038194 /
  0,013229 / 0,007720) ve antisimetri taban cizgisini verir:
  `max |V+V'| = 1,372`, argmax uyumu 0,557.
- `ml/runs/f827/eval_arm.ps1` -- bir kolun tam degerlendirmesi
  (teshis + yol ER + ppg).

**Mimari ders (on-kayit).** Antisimetri bir *kisit* olarak egitime
verilmezse ag onu ogrenmez; verilirse ag onu ogrenmek zorunda
kalmaz -- mimariden gelir. F8-26'nin "iki kural" arizasi, kisitsiz
egitimin en pahali sonucudur: ayni veri hem "aktif = hamleyi yapan"
hem "aktif = sirada olan" kuralini destekleyebildigi icin ag ikisini
de ogrenmis ve faz sinirinda celismis.

Ayrinti: `PHASES.md` §79, `ASSUMPTIONS.md` F8-27.1.

## 85. F8-27 sonuclari -- antisimetrinin mimari dersi

**Amac.** §84'un on-kaydini kapatmak: `--symmetry` bakis celiskisini
duzeltir mi, ve duzeltirse guc kazandirir mi?

**Uc kol, iki mod.** On-kayit iki kol tanimliyordu (C duz, S `basis`).
S bitti ve `basis` modunun **ifade gucu** yetersiz cikti; bu yuzden
ucuncu kol eklendi:

| kol | sinif | parametre | antisimetri | ifade gucu |
|---|---|---|---|---|
| C | `BackgammonNetV2` | 642567 | yok | tam |
| S | `BackgammonNetV3` (`basis`) | 614019 | tam | **kisitli** |
| H | `HigginsNet` (`higgins`) | 642567 | tam | tam |

`HigginsNet` duz `Backbone` + cikti izdusumu kullanir:
`g(x) = (f(x) - f(Tx))/2` (tek ciktilar), `L(x) = (l(x) + Pi l(Tx))/2`
(cift ciktilar). Parametre sayisi duz modelle **birebir ayni**, dolayisiyla
H vs C karsilastirmasi simetriyi kapasiteden **temiz** ayirir.

### 85.1 `basis` neden kaybetti

`BackgammonNetV3` 221 boyutlu girisi `Q_minus` (109) ve `Q_plus` (112)
uzerine izduser ve tek kolda `tanh` kullanir. Bu kurulum antisimetriyi
**tanim geregi** saglar ama duz modelin fonksiyon sinifini **temsil
edemez**: 109 boyutlu tek kol, 221 boyutlu uzayin tek (odd) bileseninin
tamamini tasimak zorunda, `tanh` ise doyuma girer. Sonuc: valTop1
0,8363 -> **0,7070**, valCe 0,10807 -> 0,23235. Deger kafasi artik
*tutarli* ama *kotu*: dort secicinin hepsi 0,051420.

**Ders.** Antisimetriyi **izdusumle** dayatmak kapasiteyi oldurur.
Antisimetriyi **cikti uzayinda** dayatmak (higgins) kapasiteyi korur.

### 85.2 `higgins` ne yapti, ne yapamadi

**Yaptigi (mekanizma, tam basari).** `max |V(turn) + V(opp)|`
1,537266 -> **0,000000**; ortalama 0,437597 -> 0,000000; argmax uyumu
0,549 -> **1,000**. Dort deger secici (`value`, `oppvalue`, `symvalue`,
`racefix`) sayisal olarak **ozdes**. F8-26'nin "faza gore iki celiskili
bakis kurali" arizasi yapisal olarak yok.

**Yaptigi (deger kalitesi, kismi basari).** `value` ER
0,013434 -> **0,010757** (%20 iyi). Faz bazinda en buyuk kazanc
**yarista**: 0,045963 -> **0,003593** (12,8x). Bu beklenen yerdi:
bakis celiskisi yaris terminolojisinde en buyuk equity farkini uretir.

**Yapamadigi.** `value`/`policy` orani 2,25 -> **1,47**'ye indi ama
1'in altina **inmedi**. Deger yolu hala politika yolundan kotu
(0,010757 vs 0,007331). Ayrica bar ve contact'ta H, C'nin gerisinde
kaldi (0,0120 vs 0,0062; 0,0121 vs 0,0080).

### 85.3 Higgins'in politika bedeli

`HigginsNet` politika logit'ini de tek (odd) izdusumle uretir:
`policy_logit = (f(x) - f(Tx))/2`. Deger icin dogru olan bu kosul
politika icin **bedavadir degildir**: politika sinyalinin cift bileseni
atilir. Olculen bedel valTop1 0,8359 -> 0,8136 (-0,022) ve valCe
0,11019 -> 0,12260.

Bu, mimarinin bir sonraki adimini isaret ediyor: **yalnizca deger
kafasina antisimetri uygulayan** bir mod (`higgins-value`). Deger
antisimetrik olmali (equity tanim geregi tek), politika logit'i ise
serbest kalmali. `HigginsNet` bunu destekleyecek sekilde genisletilebilir:
`policy_head` cikisini `(f(x) + f(Tx))/2` yerine ham `f(x)` olarak
birakmak yeterli.

### 85.4 Altyapi: 4 GB'lik kartta WDDM sayfalamasi

H'nin ilk kosusu 13000. adimda 5 s/adim'a dusup fiilen durdu, **hata
vermeden**. Nedeni:

- `cat([x, Tx])` aktivasyonu ikiye katlar.
- Aday genisligi `w` her partide degistigi icin PyTorch onbellegi ayri
  blok boyutlari biriktirir; `reserved` 4860 MB'a cikar.
- 4 GB'lik kartta **WDDM surucusu tasan bellegi sistem RAM'ine sayfalar**;
  adim 40x yavaslar ama surec yasamaya devam eder.

`expandable_segments` Windows'ta **desteklenmiyor**. Cozum batch 32
(`reserved` 1376 MB, 23 ms/adim). Batch etkisi olculdu ve ihmal
edilebilir (C64 valTop1 0,8363 vs C32 0,8359), bu yuzden C32 gecerli
kontroldur.

**Ders.** `torch.cuda.memory_reserved()` fiziksel bellegi asarsa kosu
sessizce olur; izlenmesi gerekir. `nvidia-smi` %100 GPU kullanimi
gostermeye devam eder, bu yaniltir.

### 85.5 Mimari hukum

1. `basis` modu **kullanilmamali**; `higgins` her zaman tercih edilir.
2. Antisimetri **gerekli ama yeterli degil**. Tam antisimetri + tam
   kapasite bile `value`/`policy` oranini 1,47'de birakiyor.
3. Kalan fark artik **hedef** sorunudur: deger kafasi tutarli oldugu
   icin hata etiket gurultusunden gelir. F8-25.3 (gnubg 4-ply /
   rollout etiketleri) siradadir.
4. Politika antisimetriden zarar goruyor; `higgins-value` (yalnizca
   deger kafasina kisit) bir sonraki mimari denemedir.

Ayrinti: `PHASES.md` §80, `ASSUMPTIONS.md` F8-27.2.

## 86. F8-28 -- `higgins-value`: kisit yalnizca deger kafasinda

F8-27'nin 4. dersi (`higgins-value` denenmeye deger) uygulandi.

### 86.1 Tasarim

`HigginsNet` bir `policy_mode` parametresi alir:

| mod | `policy_logit` | `arch` oneki |
|---|---|---|
| `"odd"` (varsayilan) | `0.5 * (a - b)` | `higgins-` |
| `"raw"` | `a` | `higgins-value-` |

`a` ve `b`, `cat([x, flip(x)])` uzerinden tek gecisde uretilen iki
bakis acisi politika cikisidir. Deger/probs kafalari iki modda
**birebir ayni**; yalnizca politika logit'inin nasil hesaplandigi
degisir. Dolayisiyla `gnubg_distill.train_policy_head` kaybi ve
`out[1]`'in anlami degismez -- yalnizca `out[1]`'in uretimi degisir.

`build_model("higgins-value")` -> `HigginsNet(policy_mode="raw")`.
`--symmetry-mode` secenekleri `capacity_train.py` (run + sweep) ve
`export_onnx.py` icinde genisletildi.

**ONNX.** 50 dugum / 4 Gemm / 1 Concat (duz model 21/4/0). Iki bakis
acisi gonderimi **tek toplu grafik** olarak ihrac edilir; iki ayri alt
grafik yoktur. Parite max |dval| 1,07e-06, max |dpol| 1,91e-05.

### 86.2 Olcum (v3 test, 350 vaka, gnubg 2-ply)

| kol | `policy` | `value` | oran | valTop1 | valValueMse |
|---|---|---|---|---|---|
| C32 | 0,005980 | 0,013434 | 2,25 | 0,8359 | **0,01247** |
| H32 | 0,007331 | 0,010757 | 1,47 | 0,8136 | 0,02156 |
| **HV32** | **0,006477** | **0,010877** | **1,68** | **0,8353** | 0,02102 |

Antisimetri: max |V+V'| 0,000000, argmax 1,000 -- H32 ile ozdes.

### 86.3 Mimari hukum (guncel)

1. **Antisimetri her zaman `higgins-value` ile uygulanir.** `higgins`
   politika kafasina valTop1 0,0223 kaybettiriyordu; `higgins-value`
   bunu tamamen geri aliyor (0,8136 -> 0,8353) ve deger kafasina
   hicbir sey kaybettirmiyor (0,010757 -> 0,010877, gurultu icinde).
2. **`basis` modu kullanilmamali** (F8-27'den degismedi).
3. **Mimari tarafi kapandi.** Tam antisimetri + tam ifade gucu +
   politika kafasi etkilenmiyor. `value`/`policy` orani 1,68'de
   kaliyor; mimarinin yapabilecegi baska bir sey yok.
4. **Kalan hata hedefte.** `valValueMse` 0,02102 vs C32 0,01247:
   antisimetrik kafa **egitim hedefi uzerinde** %68 daha kotu. Mimari
   tam antisimetrik olduguna gore tek aciklama hedefin antisimetrik
   olmamasidir -- gnubg 2-ply, x ve T(x) icin iki bagimsiz arama yapar.
5. **Sirada:** F8-29 (etiket antisimetrisini dogrudan olc) ve F8-25.3
   (gnubg 4-ply etiketleri).

Ayrinti: `PHASES.md` §81, `ASSUMPTIONS.md` F8-28.1.

## 87. F8-29 -- Etiket antisimetrisi: antisimetri hatti kapandi

F8-28'in 4. dersi ("bu olculebilir bir iddia") uygulandi. Arac
`ml/label_antisymmetry.py`. Sonuc, F8-26 -> F8-28 antisimetri hattini
**kapatir**.

### 87.1 Olculen nicelik

`flip_perspective` fiziksel tahtayi degistirmez, yalnizca **zar atan
tarafi** degistirir. Dolayisiyla:

- `eqPos[i] = -E(A_i, -turn)` -- egitim hedefi (hamleyi yapanin
  perspektifi)
- `eqFlip[i] = -E(A_i, turn)` -- ayni tahta, diger taraf zar atarken
- `gap = V(P) + V(flip(P))`; tam antisimetrik hedefte 0

Ayristirma: `even = (eqPos + eqFlip)/2` (tempo, antisimetrik olmayan),
`odd = (eqPos - eqFlip)/2` (antisimetrik). Antisimetrik bir model
`V(flip(P)) = -V(P)` yazmak zorunda oldugu icin P icin en kucuk
kareler cozumu `odd`'dur ve her iki tarafta kalan hata `even`'dir.

Iki ceza olculur:

1. `floorMse = mean(even(en iyi)^2)` -- MSE tabani.
2. `oddEr = mean(max(eqPos) - eqPos[argmax(odd)])` -- **ER tabani**.
   Hamle secimi afterstate'leri siraladigi icin asil olan budur ve
   gozlenen `value` ER'i ile dogrudan kiyaslanabilir.

**Yontemsel uyari:** `antisymmetry.mirror_board` bu is icin
**yanlistir**. Renkleri takas eder ve **renk simetrisini** olcer --
tanimi geregi saglanir, hicbir sey olcmez. Ilk surum bu hatayi yapti
ve duman testinde `vPos == vMirror` cikarak yakalandi.

### 87.2 Olcum (v3 test, 350 vaka, gnubg 2-ply)

| olcum | deger |
|---|---|
| `gap` mean / max / p99 | 0,220029 / 1,282000 / 0,949660 |
| `sameMoveGap` mean | 0,306503 |
| `|gap| < 1e-3` orani | **0,0257** |
| en iyi indeks uyumu | **0,0286** |
| `floorMse` / `valueMse` | 0,024310 / 0,805273 |
| **`oddEr` (ER tabani)** | **0,008866** |
| `evenEr` | 0,104463 |
| `evenSpread` / `oddSpread` | 0,226190 / 0,518897 |
| `evenShare` | **0,4359** |

Faza gore `oddEr`: bar 0,007678 (n=87), contact 0,011478 (n=209),
race **0,000667** (n=54). Faza gore `gap` mean: bar 0,228782,
contact 0,259450, race **0,053352**.

### 87.3 Mimari hukum

1. **Etiket antisimetrik degil ve bu bir kusur degil.** Vakalarin
   yalnizca %2,57'sinde `|gap| < 1e-3`; en iyi hamle iki bakista
   yalnizca %2,86 oraninda ayni. `gap` ortalamasi 0,220029 tam olarak
   **tempo etkisinin** buyuklugudur (tavlada zar atmak ~0,15-0,25
   equity). gnubg dogru olcuyor.
2. **Kusur antisimetrik mimari varsayimindadir.** Modelin girdisi 221
   boyutlu vektor ve **zar atan tarafi icerir**; yani tempo etkisi
   temsil **edilebilir**. Antisimetrik kisit bunu yapisal olarak
   yasaklar ve `oddEr` = 0,008866 tabanini getirir.
3. **HV32 kendi tabaninin yalnizca 0,002011 ustunde** (0,010877 vs
   0,008866). Gozlenen `value` ER'inin **%81,5'i antisimetri altinda
   indirgenemez**. Mimari sonuna kadar kullanilmis.
4. **Deger kafasi antisimetrik OLMAMALI.** F8-26 -> F8-28 hatti bu
   noktada durur. F8-28'in `higgins-value` kolu yine de degerliydi:
   politika kafasini tam geri kazandirdi ve "antisimetri politika
   kafasina zarar veriyor" endisesini kesin olarak kapatti.
5. **Antisimetri yarista dogru, contact/bar'da yanlis.** Yarista
   `oddEr` 0,000667 ve `gap` 0,053352 -- etiket orada neredeyse
   antisimetrik. Bu yuzden H32/HV32 yarista C32'den cok daha iyi
   (0,0036 vs 0,0460). Faz uzmanligi (F7 hatti) icin somut gerekce.
6. **Sirada:** F8-25.3 (gnubg 4-ply etiketleri), **serbest** deger
   kafasiyla. `oddEr` = 0,008866 gecilmesi gereken sayisal referans.

Ayrinti: `PHASES.md` §82, `ASSUMPTIONS.md` F8-29.1.

## 88. F8-30 -- Deger kafasi: agirliklandirma degil, okuma

F8-29 antisimetri hattini kapatti ama bir soru birakti: serbest deger
kafasi (C32, `value` ER 0,013434) antisimetrik olandan (HV32,
0,010877) neden kotu? Uc kollu `--value-weight` / `--dist-weight`
taramasi ve faz kirilimli okuma taramasi bu soruyu **uc** bulguyla
yanitlar.

### 88.1 Agirliklandirma hipotezi curudu

| kol | vw | dw | valTop1 | valValueMse | `value` ER | `racefix` ER |
|---|---|---|---|---|---|---|
| **C32** (taban) | 0,5 | 0,5 | 0,8359 | 0,012465 | **0,013434** | **0,006806** |
| A | 0,5 | 0,0 | 0,8383 | 0,004566 | 0,014323 | 0,013446 |
| B | 1,0 | 0,5 | 0,8360 | 0,006285 | 0,017466 | 0,010114 |
| C | 1,0 | 0,0 | 0,8348 | 0,003836 | 0,013943 | 0,013820 |

Hicbir kol kapidan (`value` ER < 0,010877) gecmedi; ucu de
varsayilandan kotu. **Varsayilan (0,5 / 0,5) dordun en iyisi.**
`--dist-weight` equity'yi ezmiyor.

### 88.2 `valValueMse` gecerli bir vekil degil

| kol | `valValueMse` | `value` ER |
|---|---|---|
| C | 0,003836 | 0,013943 |
| A | 0,004566 | 0,014323 |
| B | 0,006285 | 0,017466 |
| sampiyon | 0,010920 | 0,017209 |
| C32 | 0,012465 | 0,013434 |
| HV32 | 0,021020 | 0,010877 |
| H32 | 0,021560 | 0,010757 |

**Spearman rho = -0,6786 (n = 7).** Egitim zamani equity MSE'si ile
karar ER'i **ters** yonde hareket ediyor. MSE equity'nin
buyuklugunu, ER ise aday sirasini optimize eder. KL'yi kapatmak
MSE'yi 3,2x iyilestirip ER'i kotulestirir -- cunku KL equity'nin
rakibi degil, **siralama sinyalinin kaynagidir**.

**Kapi kurali:** deger kafasi her zaman `value_diag` ER'i ile
olculur. `valValueMse` raporlanabilir ama **karar kriteri olamaz**.

### 88.3 Gercek sebep: faz bagli okuma

| kol | secici | ER | bar | contact | race | yarisin payi |
|---|---|---|---|---|---|---|
| C32 | `value` | 0,013434 | 0,006207 | 0,008038 | 0,045963 | **%52,8** |
| C32 | `racefix` | **0,006806** | 0,006207 | 0,008038 | 0,003000 | %6,8 |
| sampiyon | `value` | 0,017209 | 0,007264 | 0,009124 | 0,064519 | **%57,8** |
| sampiyon | `racefix` | **0,007720** | 0,007264 | 0,009124 | 0,003019 | %6,0 |
| HV32 | `value` | 0,010877 | 0,007862 | 0,013971 | 0,003759 | %5,3 |

Vakalarin %15,4'u (yaris) serbest kafanin ER'inin %52,8-57,8'ini
uretiyor. `racefix` -- yalnizca yarista `(V(turn) - V(opp))/2`
kullanan bir cikarim kurali -- bunu siler (C32 15,3x, sampiyon
21,4x). 150 yaris vakalik **ayri** kumede de dogrulandi (C32
0,060700 -> 0,026160; sampiyon 0,066773 -> 0,026020).

**Sonuc:** C32 + `racefix` = 0,006806 < HV32 = 0,010877. Serbest
deger kafasi antisimetrik olandan **iyi**; F8-28'in premisi bir
okuma yanlisiydi.

### 88.4 Alfa profili ve mekanizma

`ml/value_diag.py --alpha-sweep` faz basina `alfa` tarar
(`alfa=1` saf `V(turn)`, `alfa=0,5` simetrik):

| kol | bar | contact | race |
|---|---|---|---|
| C32 | a=1,0 -> 0,006207 | a=0,9 -> 0,007632 | **a=0,4 -> 0,002741** |
| sampiyon | a=1,0 -> 0,007264 | a=1,0 -> 0,009124 | **a=0,5 -> 0,003019** |
| HV32 | duz | duz | duz |

**Profil: bar a=1,0, contact a~0,9, race a~0,3-0,5.** Tempo
contact/bar'da gercek, yarista yok. Sampiyonun yaris ugurumu keskin:
a=1,0 -> 0,064519, a=0,9 -> 0,006278 (%10 karisim, 10,3x).

Karistirma yalnizca KL acikken ise yariyor: `--dist-weight 0` olan
A ve C yarista 1,2x kazanc elde ediyor, C32/sampiyon 16,8x/21,4x.
**KL, iki bakisin yaris hatalarini ters iliskili yapan seydir.**

### 88.5 Mimari hukum

1. **Agirliklandirma degistirilmemeli** -- varsayilan (0,5 / 0,5)
   en iyi.
2. **`valValueMse` karar kriteri olamaz** (rho = -0,68). Kapi
   `value_diag` ER'i.
3. **Serbest deger kafasi + faz bagli okuma**, antisimetrik
   mimariden iyi. Antisimetri hatti ikinci ve bagimsiz bir nedenle
   kapali.
4. **KL korunmali** -- siralama sinyalinin kaynagi.
5. **Urun boslugu:** `racefix` yalnizca Python tarafinda. C#
   cikarim yolunda faz siniflandirici yok ve `value` dogrudan
   kullaniliyor. Faz siniflandirici + faz bagli okuma gerekli.
6. **Sirada:** F8-25.3 (gnubg 4-ply etiketleri), serbest deger
   kafasi + faz bagli okuma ile. `oddEr` = 0,008866 referans.

Ayrinti: `PHASES.md` §83, `ASSUMPTIONS.md` F8-30.1.

## 89. F8-31 -- Faz siniflandirici ve faz bagli okuma (C#)

F8-30'un urun boslugunu kapatir: `racefix` kurali artik C# cikarim
yolunda da uygulanabilir.

### 89.1 Yeni tipler

| tip | dosya | rol |
|---|---|---|
| `BoardPhase` | `Backgammon.Core/Search/BoardPhase.cs` | 3'lu tahta fazi (`Contact=0`, `Race=1`, `Bar=2`) |
| `BoardPhaseClassifier` | ayni dosya | `Classify(ReadOnlySpan<sbyte>)`, `IsRace(...)` |
| `PhaseAwareOptions` | `Backgammon.Core/Search/PhaseAwareOptions.cs` | alfa profili + `Validate()` |
| `PhaseAwareEvaluator` | `Backgammon.Core/Search/PhaseAwareEvaluator.cs` | dekorator |

`BoardPhase`, `Backgammon.Core/Enums.cs` icindeki `GamePhase` ile
**karistirilmamalidir**: `GamePhase` oyun akisidir
(`DetermineFirstPlayer`/`PreRoll`/`CubeOffered`/`WaitForRoll`/
`Moving`/`GameOver`), tahta fazi degildir.

### 89.2 Siniflandirma kurali

```
bar     : board[0] > 0 || board[25] < 0
race    : !BackgammonVectorizer.IsContact(board)
contact : aksi halde
```

`IsContact` (`BackgammonVectorizer.cs` ~satir 200) =
`ComputeActiveMaxJ(board, 1) > ComputeOpponentMinJ(board, 1)`.
`ComputeActiveMaxJ` (~393) bar tasi varsa 25, `ComputeOpponentMinJ`
(~420) rakip bar tasi varsa 0 dondurur. Bu, Python
`gnubg_er.is_contact` taniminin **birebir** aynisidir.

Python `er_harness.classify_phase` sirasi bar > bearoff > closed >
race > contact'tir. C# portu `bearoff` ve `closed` durumlarini
`IsContact` uzerinden contact/race'e **katlar**. Bu bilincli bir
basitlestirmedir: `value_diag`'in raporladigi etiket kumesi zaten
3'ludur. `phase_experts.phases_of_boards`'in 4. etiketi
(`bearoff`) 1000 vaka uzerinde 80 uyusmazlik urettigi icin
**reddedilmistir**.

### 89.3 Yaris kapali kume degismezi

Temas icermeyen bir tahtanin tum afterstate'leri de temastadir; yani
yaris fazi kapali bir kumedir. Bu yuzden siniflandirma **pozisyon**
uzerinde bir kez yapilir ve parti icin gecerlidir; afterstate basina
yeniden siniflandirma gerekmez.

### 89.4 Dekorator davranisi

`PhaseAwareEvaluator` su arayuzleri uygular:
`IPolicyValueEvaluator`, `ICombinedBatchEvaluator`,
`IExactValueEvaluator`.

`EvaluateBatch`:

1. `IsPhaseReadoutActive` = `!DisablePhaseReadout && AnyBlend`.
   Kapali ise **tek** ic cagri (F8-30 davranisi birebir).
2. Aksi halde parti icindeki satirlar taranir (`AnyBlended`). Hicbir
   satir karisim istemiyorsa (bar/contact, alfa = 1) yine **tek**
   ic cagri.
3. Karisim gerekiyorsa ic degerlendirici iki kez cagrilir:
   `+perspective` ve `-perspective`. Satir basina
   `alpha * V(turn) - (1 - alpha) * V(opp)`; `alpha >= 1` olan
   satirlar ikinci gecisten **atlanir**.

`EvaluateAndScoreBatch`: karisim gerekmiyorsa ic degerlendiricinin
birlesik yolu; gerekiyorsa `EvaluateBatch` + `_inner.ScoreBatch`.

`ScoreBatch`: **tam gecis**. Politika yalnizca siralama icindir;
karisim equity'sini logit olcegine karistirmak grup softmax'ini
bozar (bkz. `BearoffAwareEvaluator` ayni gerekce).

`IsExactFor`: ic degerlendirici `IExactValueEvaluator` ise
**iletilir**. Iletilmezse bearoff kesme noktasi sessizce devre disi
kalir.

`Version` = `inner.Version * 31 + 0x5048`.

### 89.5 Zincirdeki yeri

`GameOrchestrator.EnsureChain()`:

```
base -> PhaseAware -> BearoffAware -> (MatchAware)
```

**En icte** olmalidir: karisim ham, kupesiz equity uzerinde
yapilmalidir; mac equity'si donusumu (Met) ondan sonra gelir.
`_chainKey` faz ayarlarini (×13/×11/×5 + devre disi bayragi) icerir,
yani herhangi bir alfa degisikligi `SearchWorkspace.Reset()`
tetikler.

`GameOrchestratorOptions.PhaseReadout` **null** ise dekorator
zincire hic girmez.

### 89.6 Maliyet

bar/contact partileri **sifir ek maliyet** oder (tek ic cagri).
Yaris partileri ic degerlendiriciyi iki kez cagirir; yaris
pozisyonunda her parti yaris oldugu icin arama maliyeti kabaca
**iki katina** cikar. Bu henuz olculmedi; onemli olursa
`-perspective` gecisi onbelleklenebilir veya karisim yalnizca kokte
uygulanabilir.

### 89.7 Testler

`Backgammon.Tests/Search/PhaseAwareTests.cs` (39 vaka) ve
`Backgammon.UI.Tests/PhaseReadoutWiringTests.cs` (3 vaka).
Altin testler `ml/artifacts/reference_corpus_v3.json`'dan alinan
8 tahtayi Python'un kanonik etiketiyle sabitler.

Ayrinti: `PHASES.md` §84, `ASSUMPTIONS.md` F8-31.1.
## 90. F8-25.3 -- Etiket derinligi: 4-ply ogretmen 2-ply'den farkli degil

F8-25 (§77) "capak kalitesi sinir" teshisini birakti ve gerekce
olarak F8-20 korpusunun 2-ply etiketli olmasini gosterdi. F8-25.3 bu
gerekceyi dogrudan olctu: gnubg 4-ply, 2-ply'den anlamli olcude
farkli bir ogretmen mi? **Hayir.** Bu bolum olcumu ve mimari
sonucunu belgeler.

### 90.1 Protokol siniri: `eval` 2-ply'de durur

`gnubg_er._equity_at` 2-ply'den derine inemez (F6-32): gnubg `eval`
komutu yalnizca `static` / `1 ply` / `2 ply` basar. Derin hakem
`hint` protokolunu gerektirir ve `ml/gnubg_hint.py` bunu saglar:

| bilesen | rol |
|---|---|
| `HINT_MAX_PLIES = 4` | ust sinir |
| `referee_for_plies(2)` | `eval` (hizli yol) |
| `referee_for_plies(>=3)` | `hint` |
| `hint_checked` | `verify_uniform_depth` ile tekduze derinlik |
| `map_hints` | hint hamlelerini `afterStates` indekslerine esler |

`HintMove.probs` alti sinifli dagilimi (`w wg wb - l lg lb`) bedava
verir; **tek `hint` cagrisi hem politika hem deger hedefi uretir**.
Bu, 4-ply yeniden etiketlemenin tek maliyetle iki kafayi
besleyebilecegi anlamina gelir -- ama asagidaki sonuc bunu
gereksiz kilar.

### 90.2 Arac: `ml/label_depth.py`

Yeni teshis araci (405 satir, saf ASCII, LF). Vaka basina iki
ogretmen derinligini karsilastirir ve on-kayitli karar kuralini
uygular.

| olcum | tanim |
|---|---|
| `lossShallowVsDeep` | `eq4[best4] - eq4[best2]` |
| `lossDeepVsShallow` | `eq2[best2] - eq2[best4]` |
| `absDiffBest` | `abs(eq2[best2] - eq4[best2])` |
| `maxAbsDiff` | ortak adaylar uzerinde en buyuk equity farki |
| `distL1` | `best2` icin alti sinifli dagilimin L1 farki |
| `bestAgrees` | iki ogretmen ayni hamleyi mi seciyor |
| `spreadShallow/Deep` | aday araligi (her derinlikte) |

Kayiplar **negatif olmayan yonde** yazilir. Ilk kosuda isaret
tersti (`eq_d[best_s] - eq_d[best_d]` her zaman `<= 0`); duzeltildi
ve pilot yeniden kosuldu.

**Paralellik.** gnubg surec basina seridir, bu yuzden paralellik
surec duzeyindedir: her is parcacigi **iki** `HintReferee` oturumu
acar (sig + derin). `multiprocessing` spawn stdin betigini yeniden
import edemedigi icin arac gercek bir dosya olarak yazildi.

**Maliyet.** Tek vaka seri: 2-ply 1,0 s, 4-ply 9,6 s. Pilot
kosusunda 60 vaka / 8 surec ~18 dk surdu (etkin ~18 s/vaka/surec);
gnubg 4-ply bellek bant genisligine duyarli, bu yuzden 8 surecte
CPU %51'de kaliyor.

### 90.3 On-kayitli karar kurali

| olcut | esik | gerekce |
|---|---|---|
| `mean(loss2vs4)` | `0,5 * oddEr` = **0,00443** | kayma antisimetri gurultu tabaninin yarisindan kucukse kovalamaya degmez |
| `mean(distL1)` | **0,05** | deger hedefi icin ayri, daha gevsek kapi |

Politika gecerse **ACIK**, yalnizca deger gecerse **KISMI**, ikisi de
gecmezse **KAPALI**. `bestAgrees` kuralin parcasi **degildir**
(`loss == 0` iken `bestAgrees == 1` oldugu icin totolojik olurdu).
Referans taban: F8-29'un `oddEr` = 0,008866.

### 90.4 Sonuc: KAPALI

60 vaka (20 bar, 20 contact, 20 race), `--split val`, 2-ply vs 4-ply.

| olcut | esik | olculen | gecti |
|---|---|---|---|
| `mean(loss2vs4)` | >= 0,00443 | **0,00045** | hayir (9,8x altinda) |
| `mean(distL1)` | >= 0,050 | **0,01240** | hayir (4,0x altinda) |

| olcum | deger |
|---|---|
| `loss` ortalama / medyan / p90 / maks | 0,00045 / 0 / 0 / 0,01600 |
| `absDiffBest` ortalama | 0,01045 |
| `maxAbsDiff` ortalama | 0,01815 |
| `distL1` ortalama / p90 | 0,01240 / 0,02930 |
| en iyi hamle uyumu | 0,9167 (5/60 uyusmuyor) |
| eslesmeyen hamle (2-ply / 4-ply) | 0 / 0 |

| faz | vaka | `loss` ort | `absDiffBest` | `distL1` | uyum |
|---|---|---|---|---|---|
| bar | 20 | 0,00055 | 0,01660 | 0,01990 | 0,9000 |
| contact | 20 | 0,00080 | 0,01395 | 0,01650 | 0,9500 |
| race | 20 | 0,00000 | 0,00080 | 0,00080 | 0,9000 |

### 90.5 Mimari okuma

1. **Politika: 4-ply pratikte ayni ogretmen.** 60 vakanin 55'inde
   (`p90 = 0`) iki derinlik ayni hamleyi seciyor. Kalan 5 vakada
   kayip 0,002-0,016; ortalama 0,00045 = **0,045 millipuan**, yani
   `oddEr`'in yirmide biri.
2. **Deger: kayma kucuk.** `distL1` 0,0124 (p90 0,0293) --
   antisimetri tabaninin ~1,4 kati, 0,05 kapisinin cok altinda.
3. **Yaris fazinda derinlik tamamen gereksiz** (`loss` tam 0,
   `distL1` 0,0008). Yaris zaten neredeyse kesin degerlendiriliyor.
4. **En buyuk kayma bar'da** (0,0199), sonra contact (0,0165). Eger
   derinlik bir yerde onemli olsaydi orada olurdu; orada bile kapi
   altinda.
5. **F8-25'in teshisi curudu.** "Korpus 2-ply oldugu icin capak
   kalitesi sinir" hipotezi **yanlis**. 4-ply yeniden etiketleme
   (~118k pozisyon x ~10 s / 6 surec ~ 55 saat) bos yatirim olurdu.

### 90.6 Yol haritasina etkisi

| kaldiraclar | durum |
|---|---|
| 4-ply yeniden etiketleme | **kapandi** (bu bolum) |
| capak miktari / faz kapsami | acik -- kalite degil, miktar |
| deger kafasi okunusu (F8-30/F8-31) | aktif hat |
| arama (Kol B) | deger kafasi iyilesene kadar beklemede |
| daha buyuk ppg ornegi | gerekli (500 cift ~0,2 ppg yari-genislik) |

### 90.7 Mimari hukum

1. **gnubg `eval` 2-ply'de durur** (F6-32); derin hakem `hint` ister.
2. **4-ply, 2-ply'nin yerine gecmez.** Politika kaybi 0,00045,
   deger kaymasi 0,0124 -- ikisi de on-kayitli esiklerin altinda.
3. **Yaris fazinda derinlik gereksizdir** (`loss` 0).
4. **Karar kurali on-kayitlidir**; `bestAgrees` kuralin parcasi
   degildir.
5. **4-ply yeniden etiketleme yapilmayacak.** Sirada capak
   miktari/kapsami ve deger kafasi okunusu var.

Ayrinti: `PHASES.md` §85, `ASSUMPTIONS.md` F8-25.3.1.

## 91. F8-32 -- Deger kafasi darbogazi, aday denetimi ve siralama karisimi

F8-31 (§89) faz bagli okumayi urun yoluna tasidi, ama alfa taramasi
yarista duz cikti. Bu bolum nedenini, iki duzeltmeyi ve **olcum
gucunun** kendisini bir bulgu olarak belgeler.

### 91.1 Olculen sorun

`ml/value_diag.py` alti seciciyi ayni referans equity'ler uzerinde
olcuyor. Altı modelde de ayni sonuc: **deger kafasi politika
kafasindan her fazda kotu.**

| model | politika | deger | oran |
|---|---|---|---|
| HV32 / test (n=350) | 0,006477 | 0,010877 | 1,68x |
| HV32 / yaris-150 | 0,002647 | 0,051920 | **19,6x** |

Yaris-150'de guven araliklari kesisniyor -- gurultu degil. n=1000'de
esli test dort modelde de **anlamli** fark veriyor (§91.5).

### 91.2 Kok neden: denetim asimetrisi

`gnubg_distill.train_policy_head` iki kaybi ayni veriden uretir ama
farkli miktarda:

| kayip | ornek / pozisyon |
|---|---|
| politika (KL) | ~22 aday |
| deger (MSE) | **1** (`probs[best]`) |

Deger kafasi ~24 kat az denetim gorur ve siralama gorevini dogrudan
ogrenmez. `maskedCandidateRate = 0,6476` asimetriyi buyutur.

### 91.3 `--value-target cand`

Deger kaybini **her** adayin gnubg equity'si uzerinde egitir:

```
vloss = MSE(equity_of_probs(probs)[v_ok], veq[idx][:, :wb][v_ok])
```

Uygulama (`ml/gnubg_distill.py`):

- `VALUE_TARGETS`'a `"cand"` eklendi.
- `resolve_value_target` `dataset.has_cand_equity()` yoksa acik
  Turkce hata verir.
- `_value_targets` `cand` icin `base`'i **degistirmeden** dondurur
  (pozisyon basina tensor kullanilmaz).
- `_padded_candidates(column)` kapanisi `[N, width]` nan-dolgulu
  tensori kurar. `ceq` politika KL'i icin `target_source`'u kullanir;
  **`veq` kosulsuz `"gnubg"`** kullanir -- deger hedefi 3T olamaz.
- Egitim dongusu dallanir: `cand` modunda `mb & isfinite(v_tgt)`
  uzerinde aday bazinda MSE; aksi halde eski tek-ornek yolu.
- `ml/phase_experts.py`'ye `--value-target` eklendi ve
  `train_expert` -> `train_policy_head` arasinda gecirildi.

**Etki (D vs C32, ayni agirliklar, tek fark deger hedefi):**

| faz | C32 | D | degisim |
|---|---|---|---|
| bar | 0,006207 | 0,004667 | **-25%** |
| contact | 0,008038 | 0,007512 | -6,5% |
| race | 0,045963 | 0,032759 | **-29%** |
| toplam | 0,013434 | 0,010700 | **-20%** |

n=1000'de esli test bu farki **anlamli** buluyor (§91.5). Ama yaris
hala kirik: yaris-150'de D `policy` 0,003607 vs `value` 0,045480.

### 91.4 Siralama karisimi

Iki kafa **ayni ileri gecisten** gelir; ikinci cikti bedava. Olcekler
farkli oldugu icin once z-normalize edilir:

```
skor  = w * zscore(logits) + (1 - w) * zscore(value)
secim = argmax(skor)
```

`ml/value_diag.py`'ye eklenenler: `blend` secicisi, `zscore`,
`rank_blend`, `afterstate_logits`, `rank_blend_sweep`,
`build_rank_blend_markdown`, `--rank-blend`.

**n=1000:**

| model | politika | deger | blend | bar | contact | race |
|---|---|---|---|---|---|---|
| C32 | 0,006472 | 0,016514 | 0,006460 | 0,005280 | 0,007667 | 0,003600 |
| HV32 | 0,006487 | 0,014341 | **0,006121** | 0,004404 | 0,007642 | 0,002900 |
| D | 0,006668 | 0,013410 | 0,006738 | 0,005500 | 0,007905 | 0,004133 |
| E | 0,006674 | 0,015511 | 0,006440 | 0,004540 | 0,007787 | 0,004220 |

Blend, politika kafasina gore **yalnizca HV32'de anlamli**
(-0,000366, GA [-0,000774, -0,000026]). C32, D, E berabere. Yani
karisim bedava ama kucuk; C# tarafina tasinmasi icin kanit yetersiz.

Faz basina `w` taramasi n=1000'de **temiz**: `w = 0,9` uc fazda da
minimum (bar 0,004404, contact 0,007642, yaris 0,002900). n=350'de
gorunen "bar 0,2-0,3 / contact 0,9 / yaris 0,7" farki gurultuydu.
Yani **tek bir global `w = 0,9` yeterli**; faz basina ayar gereksiz.

### 91.5 Esli karsilastirma ve guc analizi

`value_diag.paired_difference` (bootstrap, 4000 ornek) ve `--per-case`
bayragi eklendi. Ayni vakalar kullanildigi icin esli fark, iki ayri
guven araligindan cok daha keskin.

**n=350 (pilot):**

| karsilastirma | delta | %95 GA | hukum |
|---|---|---|---|
| cand vs best-only (deger) | -0,002734 | [-0,010060, +0,001969] | berabere |
| cand+KL vs best-only (blend) | -0,000440 | [-0,001017, +0,000031] | berabere |
| KL acik/kapali (deger) | +0,004640 | [+0,000297, +0,012069] | kapali daha iyi |

**n=1000 (dogrulayici):**

| karsilastirma | delta | %95 GA | hukum |
|---|---|---|---|
| **cand vs best-only (deger)** | **-0,003104** | **[-0,006947, -0,000172]** | **cand daha iyi** |
| cand vs best-only (politika) | +0,000196 | [-0,000708, +0,001111] | berabere |
| cand+KL vs best-only (blend) | -0,000020 | [-0,000770, +0,000771] | berabere |
| cand+KL vs antisym (blend) | +0,000319 | [-0,000357, +0,000997] | berabere |
| KL acik/kapali (blend) | -0,000298 | [-0,001284, +0,000692] | berabere |
| KL acik/kapali (deger) | +0,002101 | [-0,000269, +0,005302] | berabere |
| antisym vs best-only (blend) | -0,000339 | [-0,001070, +0,000461] | berabere |

Politika kafasinin degismemesi (`+0,000196`, berabere) bir
**saglamlik kontrolu**: `cand` yalnizca deger kaybini degistirmeliydi.

Deger kafasi hala politika kafasindan **anlamli** kotu (dort modelde
de GA sifiri disliyor): C32 +0,010042, HV32 +0,007854, D +0,006742,
E +0,008837. `cand` farki 0,0100'den 0,0067'ye indiriyor -- daraltiyor
ama kapatmiyor.

Gereken ornek sayisi:

| karsilastirma | delta | sigma(fark) | gereken n |
|---|---|---|---|
| cand vs best-only (deger) | -0,003104 | 0,057338 | **1690** |
| antisym vs best-only (blend) | -0,000339 | 0,010117 | 3420 |

**Iki ders.** (1) `cand` gercek: n=350'de "berabere" cikan fark
n=1000'de anlamli. (2) **Blend kazanci n=350'de gurultuydu**: n=350'de
E'nin blend'i (0,005791) en iyi gorunuyordu, n=1000'de E (0,006440)
ile C32 (0,006460) arasinda fark yok. Kucuk ornekte secilen
"sampiyon" yanlisti.

### 91.6 Arac duzeltmesi: kalici gnubg sureci

`value_diag` referansi `persistent=False` ile olcuyordu (vaka basina
yeni gnubg sureci, ~0,45 s baslatma). Olculdu: **21 s/vaka**.
`persistent=True` ile **0,8 s/vaka** -- 26x. 1000 vakalik referans
5,8 saatten ~13 dakikaya indi. Bu, §91.5'teki guc acigini kapatmanin
onkosulu.

### 91.7 `cand` + `higgins-value` catismasi

F8-28'in antisimetrik deger kafasi yarisi duzeltiyordu ama contact'i
bozuyordu; `cand` ise contact/bar'i duzeltiyor, yarisi duzeltmiyordu.
Ikisi tamamlayici gorunuyordu. Kol F test etti: **birlesim ise
yaramiyor.**

| model | deger hedefi | simetri | politika | deger | blend |
|---|---|---|---|---|---|
| C32 | best-only | duz | 0,006472 | 0,016514 | 0,006460 |
| HV32 | best-only | higgins-value | 0,006487 | 0,014341 | **0,006121** |
| D | cand | duz | 0,006668 | 0,013410 | 0,006738 |
| E | cand + KL | duz | 0,006674 | 0,015511 | 0,006440 |
| **F** | **cand** | **higgins-value** | 0,006644 | **0,032594** | 0,006779 |
| G | cand + KL | higgins-value | 0,006745 | 0,017697 | 0,006669 |

F'nin deger kafasi her seyden anlamli kotu: vs HV32 +0,018253
[+0,012887, +0,024324], vs D +0,019184 [+0,014022, +0,024450],
vs C32 +0,016080 [+0,009704, +0,022157]. Antisimetri **korunuyor**
(max abs(V+V') = 0,000001, argmax uyumu 1,000), yani bozulma
simetride degil **kalitede**. Politika kafasi etkilenmiyor
(+0,000172, berabere).

**Yorum.** `higgins-value` deger kafasini tek bir pozisyon-basi
hedefe gore antisimetrik olmaya zorluyor. Aday bazinda denetim
eklendiginde ayni kafa ~22 farkli hedefi ayni anda antisimetrik
karsilamak zorunda kaliyor; bu kapasiteyi tuketiyor. Iki duzeltme
**ayni kaynagi** hedefliyor, bu yuzden ust uste binmiyor, catisiyor.

**Karar: `cand` ve `higgins-value` birlikte kullanilmayacak.**

**Kol G -- agirlik kontrolu.** Ayni cift, `vw = 0,5` / `dw = 0,5`.
Agirligi yarilamak hasarin yarisini geri aliyor (0,032594 ->
0,017697, F'ye gore -0,014897 anlamli), ama deger kafasi hala
HV32'den anlamli kotu (+0,003356) ve D/C32 ile berabere. Yani
catisma kismen agirlik, **kalan acik kapasite**.

### 91.8 Mimari hukum

1. **Deger kafasi darbogaz.** Politika kafasi her fazda anlamli daha
   iyi; yarista 19,6x.
2. **`cand` gonderilir.** Deger kafasini anlamli iyilestiriyor,
   politika kafasina dokunmuyor. Yarisi tek basina duzeltmiyor.
3. **Siralama karisimi tasinir.** Bedava, sampiyonda anlamli
   (-0,000366), `w = 0,9` uc fazda da optimal. C# tarafina tek
   global `w = 0,9` ile tasinacak.
4. **`dist_weight` deger kafasina zarar veriyor** (n=350'de anlamli,
   n=1000'de berabere) -- faydasi kanitlanmadi.
5. **n=350 kararlar icin yetersiz.** Bundan sonra esik **n >= 1000**
   ve **esli** test.
6. **`cand` ve `higgins-value` birlikte kullanilmayacak.** Ikisi de
   deger kafasinin ayni kapasitesini hedefliyor; birlesim anlamli
   kotu (0,032594). Agirligi yarilamak (Kol G) farki kapatmiyor --
   **kapasite siniri**.
7. **Sampiyon HV32** (blend 0,006121) -- ama D ve E ile farki
   anlamli degil. Yalnizca `cand`'in deger kafasina etkisi saglam.
8. **Sirada:** F8-33 -- kapasite mi agirlik mi? Kol H (`xlarge`,
   `cand`, vw 1,0) ve Kol I (`large`, `cand`, vw 2,0).

Ayrinti: `PHASES.md` §86, `ASSUMPTIONS.md` F8-32.1.

## 92. F8-33 -- Kapasite ve agirlik reddedildi; sorun kayip fonksiyonu

F8-32 Kol G, `cand` + `higgins-value` catismasinin kismen agirlik
kismen kapasite oldugunu gosterdi. F8-33 iki kolu ayirir: **Kol H**
(`xlarge` 1024-1024-512, `cand`, `vw = 1,0`) kapasiteyi, **Kol I**
(`large`, `cand`, `vw = 2,0`) agirligi test eder. Ikisi de 40000
adim, batch 32, seed 0, `--output-version 2`.

### 92.1 Olcum: ikisi de anlamli degil

| model | mimari | parametre | vw | politika | deger | blend |
|---|---|---|---|---|---|---|
| D | large | 642.567 | 1,0 | 0,006668 | 0,013410 | 0,006738 |
| **H** | **xlarge** | **1.805.319** | 1,0 | 0,006835 | **0,012392** | 0,006787 |
| I | large | 642.567 | 2,0 | 0,006727 | 0,013669 | 0,006767 |

| karsilastirma | delta | %95 GA | hukum |
|---|---|---|---|
| H vs D (deger) | -0,001018 | [-0,004180, +0,002045] | berabere |
| H vs D (politika) | +0,000167 | [-0,000788, +0,001151] | berabere |
| I vs D (deger) | +0,000259 | [-0,003085, +0,003638] | berabere |
| I vs D (politika) | +0,000059 | [-0,000732, +0,000867] | berabere |

Kapasite **2,81x** deger kafasini yalnizca -0,001018 iyilestiriyor
(anlamli degil); `vw = 2,0` hicbir sey yapmiyor. `valTop1` uc kolda
da ayni (0,8350 / 0,8347 / 0,8346) -- **iki kafa da doygun**.

### 92.2 Teshis: hata kuyrukta

D'nin n=1000 kayip dagilimi: deger kafasinin ilk %1'lik vakalari
toplam kaybin **%39,9**'unu uretiyor (politikada %24,9); 26 vaka
>0,1 (politikada 11) ve 4 vaka >0,5 (politikada 0). Tam-eslesme
0,725 vs 0,761. Yani ortalama dogruluk yakin, **siralama kuyrukta
bozuluyor**.

### 92.3 Kok neden: MSE olcege duyarli

Deger kafasi `MSE(equity_of_probs(probs), cand_equity)` ile
egitiliyor. Equity 2,0 ile 1,9 arasindaki 0,1'lik hata ile 0,05 ile
-0,05 arasindaki 0,1'lik hata **ayni** kaybi verir -- ama hamle
secimi ikincisinde belirlenir. Politika kafasi ise **listwise**
capraz-entropi kullanir: `softmax` adaylar arasinda oldugu icin
olcek **degismez**. Iki kafa arasindaki 2x fark buyuk olcude **kayip
fonksiyonu** farki.

### 92.4 Karisim hala bedava, hala kurtariyor

Yarista deger kafasi tek basina 0,038353 (H) / 0,044687 (I) --
neredeyse kullanilamaz; politika kafasi 0,003093 / 0,004513.
Karisim yarista **12x** kurtariyor. `w = 0,9` yine evrensel degil
(H bar 0,7; H contact 0,8; I contact/race 0,8; I bar 1,0) --
HV32'deki sonuc **HV32'ye ozgu**.

### 92.5 Mimari hukum

1. **Kapasite reddedildi.** 2,81x parametre anlamli fark yaratmiyor.
2. **Agirlik reddedildi.** `vw = 2,0` hicbir sey yapmiyor.
3. **Sorun kayip fonksiyonu.** MSE olcege duyarli; fazla hata bir
   avuc feci hatadan geliyor.
4. **Sirada F8-34:** deger kafasina **listwise siralama terimi** --
   `KL(softmax(cand_equity/T) || softmax(equity_of_probs/T))`. MSE
   kalibrasyon icin kalir (kup kararlari ve arama yapraklari mutlak
   equity ister), listwise terim siralamayi dogrudan optimize eder.
5. **Siralama karisimi C#'a tasindi:** `SearchSettings.
   RankBlendWeight` (0 = kapali, `Default`/`Reference` boyle kalir)
   ve `SearchSettings.Strength` = `Default` + 0,9. `w = 0` eski
   davranisla bit-bit ayni (`RankBlendTests.WeightZero_MatchesNoPolicyRun`).

Ayrinti: `PHASES.md` §87, `ASSUMPTIONS.md` F8-33.1.

## 93. F8-34 -- Deger kafasina listwise siralama terimi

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

### 93.1 Olcum: deger kafasi sampiyonu gecti ve acik kapandi

| model | listwise w | politika | deger | blend | bar | contact | race |
|---|---|---|---|---|---|---|---|
| D | 0,0 | 0,006668 | 0,013410 | 0,006738 | 0,005500 | 0,007905 | 0,004133 |
| **J** | **0,5** | **0,005787** | **0,007331** | **0,005834** | 0,005188 | 0,006520 | 0,004167 |
| K | 1,0 | 0,005970 | 0,007103 | 0,005928 | 0,004992 | 0,006843 | 0,003827 |

`bar`/`contact`/`race` sutunlari `blend` secicisinin faz ortalamalari.

### 93.2 Esli karsilastirma (bootstrap, 4000 ornek, n=1000)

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

### 93.3 Kuyruk da kapandi

| model | deger top1% pay | >0,1 | >0,5 |
|---|---|---|---|
| D | %39,9 | 26 | 4 |
| **J** | **%34,4** | **11** | **1** |
| K | %27,4 | 13 | 0 |

`>0,1` vaka sayisi 26 -> 11 (politika kafasiyla ayni: 11). `>0,5`
vaka 4 -> 1. Yani listwise terim yalnizca ortalamayi degil **kuyrugu
da** duzeltiyor -- F8-33'un "kuyruk veri kaynakli olabilir" hipotezi
**reddedildi**.

### 93.4 Doz: 0,5 ve 1,0 esdeger

J vs K her metrikte berabere. J politika kafasinda ve blend'de biraz
daha iyi (0,005787 / 0,005834 vs 0,005970 / 0,005928), K deger
kafasinda (0,007103 vs 0,007331) ve kuyrukta (>0,5 vaka 0 vs 1).
**Doz 0,5 secildi** -- politika kafasini koruyor ve blend daha iyi.

### 93.5 Karisim hala bedava, ama kazanci iyice kuculdu

J'nin karisim taramasi: bar min w=0,0 (0,004952), contact min w=0,7
(0,006292), yaris min w=0,5 (0,002693). K'de bar min w=0,0 (0,004200),
contact min w=1,0 (0,006810), yaris min w=0,7 (0,003553).

Yani **w = 0,9 evrensel degil** -- hatta deger kafasi duzeldikce
karisim bar'da **w = 0**'i (saf deger) tercih ediyor. Karisimin
kurtardigi miktar D'de 0,004133 -> J'de 0,004167 (yaris, degismedi)
ama bar'da 0,005500 -> 0,005188. Karisim hala bedava; sadece artik
daha az sey kurtariyor.

### 93.6 Mimari hukum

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

### 93.7 Dosyalar

- `value_diag_J.json` -- Kol J, n=1000, `--per-case` (62.597 B)
- `value_diag_K.json` -- Kol K, n=1000, `--per-case` (62.637 B)

Karsilastirma betigi: `ml/runs/f833/compare.py` (gitignore'lu).

Ayrinti: `PHASES.md` §88, `ASSUMPTIONS.md` F8-34.1.

## 94. F8-35 -- Antisimetri + listwise: Kol L ve arama yeniden olcumu

F8-34 deger kafasini duzeltip politika kafasiyla berabere getirdi
(Kol J: deger 0,007331, politika 0,005787, blend 0,005834) ama J
**duz simetri** (max abs(V+V') = 2,372, argmax uyumu 0,454).
Sampiyon HV32 kusursuz antisimetrik ama deger kafasi zayif (0,014341).

F8-32 Kol F `cand` + `higgins-value` catismasini gostermisti (deger
0,032594); o zaman kok neden kapasite sanildi. F8-33 kapasiteyi
reddetti, F8-34 sorunun **kayip fonksiyonu** oldugunu gosterdi. Kol L
bu yuzden ayni birlesimi listwise terimle tekrarlar.

### 94.1 Kol L: yapilandirma

| kol | mimari | simetri | deger hedefi | vw | listwise w | T |
|---|---|---|---|---|---|---|
| L | `large` 512-512-512 | `higgins-value` | `cand` | 1,0 | 0,5 | 0,05 |

40000 adim, batch 32, seed 0, `--output-version 2 --profile large`.
Olcum: `value_diag --split all --cache ml/runs/f832/ref_v3_all.json
--rank-blend --per-case`, n=1000, gnubg 2-ply.

### 94.2 Sonuc

| model | simetri | politika | deger | blend | bar | contact | race |
|---|---|---|---|---|---|---|---|
| C32 | duz | 0,006472 | 0,016514 | 0,006460 | 0,005280 | 0,007667 | 0,003600 |
| HV32 | higgins-value | 0,006487 | 0,014341 | 0,006121 | 0,004404 | 0,007642 | 0,002900 |
| D | duz | 0,006668 | 0,013410 | 0,006738 | 0,005500 | 0,007905 | 0,004133 |
| J | duz | 0,005787 | 0,007331 | 0,005834 | 0,005188 | 0,006520 | 0,004167 |
| K | duz | 0,005970 | 0,007103 | 0,005928 | 0,004992 | 0,006843 | 0,003827 |
| **L** | **higgins-value** | **0,006709** | **0,009913** | **0,006546** | 0,004424 | 0,007782 | 0,005140 |

`bar`/`contact`/`race` sutunlari `blend` secicisinin faz ortalamalari.

Esli farklar (bootstrap, 4000 ornek, n=1000):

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

**L, HV32'yi domine ediyor** -- deger kafasi anlamli daha iyi,
politika ve blend berabere, antisimetri ayni. L **yeni sampiyon**:
ilk kez hem antisimetrik hem rekabetci deger kafasina sahip model.
J hala en iyi ham ER modeli (deger kafasinda +0,002582 onde) ama
antisimetri garantisi yok.

### 94.3 Antisimetri korundu

| model | max abs(V+V') | ort abs(V+V') | argmax uyumu |
|---|---|---|---|
| HV32 | 0,000000 | 0,000000 | 1,000 |
| **L** | **0,000000** | **0,000000** | **1,000** |
| J | 2,372413 | 0,615873 | 0,454 |
| K | 2,348318 | 0,610160 | 0,436 |

Listwise terim `higgins-value` mimarisinde antisimetriyi bozmuyor.
F8-32 Kol F'nin cokusu kayip fonksiyonundandi, mimariden degil.

### 94.4 Deger vs politika acigi

| model | deger vs politika | %95 GA | hukum |
|---|---|---|---|
| C32 | +0,010042 | [+0,005604, +0,015479] | politika daha iyi |
| HV32 | +0,007854 | [+0,005662, +0,010345] | politika daha iyi |
| D | +0,006742 | [+0,003217, +0,011071] | politika daha iyi |
| **L** | **+0,003204** | [+0,000384, +0,006929] | **politika daha iyi** |
| J | +0,001544 | [-0,000263, +0,004059] | berabere |
| K | +0,001133 | [-0,000056, +0,002609] | berabere |

L acigi HV32'ye gore yaridan fazla kapatti ama tamamen kapatmadi:
antisimetri kisiti deger kafasina bir miktar ifade gucu
kaybettiriyor.

### 94.5 Arama yeniden olcumu: hedef uyusmazligi

F8-26 (Kol B) 1-ply aramanin politika kafasini gecemedigini gosterdi
(ppg -0,208 -> -0,223) ve nedeni deger kafasinin zayifligiydi. F8-34
o nedeni ortadan kaldirdi. `ml/runs/f835/search_er.py` ayni soruyu
`er_paths.search1_values` (saf ONNX + refgen, gnubg gerekmez) ve
onbellekli referansla yeniden sorar.

| model | politika | deger | search1 | search1 vs politika | hukum |
|---|---|---|---|---|---|
| HV32 | 0,006487 | 0,014341 | 0,009779 | +0,003292 [+0,001173, +0,005639] | arama daha kotu |
| J | 0,005787 | 0,007331 | 0,009542 | +0,003755 [+0,001869, +0,005741] | arama daha kotu |
| L | 0,006709 | 0,009913 | 0,012224 | +0,005515 [+0,003278, +0,008153] | arama daha kotu |

| model | search1 vs deger | %95 GA | hukum |
|---|---|---|---|
| HV32 | -0,004562 | [-0,006654, -0,002463] | arama daha iyi |
| J | +0,002211 | [-0,001692, +0,005869] | berabere |
| L | +0,002311 | [-0,001692, +0,005869] | berabere |

Arama hala anlamli sekilde zarar veriyor ve acik deger kafasi
duzeldikce **buyuyor** (HV32 +0,0033 -> J +0,0038 -> L +0,0055).
Yani F8-26'nin sonucu deger kafasinin kalitesiyle aciklanmiyor.
Arama yalnizca **kotu** deger kafasina gore kazaniyor (HV32'de
-0,004562).

**Kok neden: hedef uyusmazligi.** Deger kafasi `cand` hedefiyle,
yani **afterstate equity** ile egitiliyor; `V(a)` dogrudan `eq[a]`'yi
tahmin eder ve olculen buyukluk tam olarak budur. 1-ply arama ise
`V1(a) = -E[max_o V_o(o)]` hesaplar -- rakibin en iyi yanitindan
**sonraki** deger, baska bir buyukluk. Deger kafasi bu buyukluge
kalibre degil; ustelik ~20 yanitin **maksimumu** gurultulu
tahminlerde yukari yanli (winner's curse). 0-ply argmax zaten dogru
kestirici oldugu icin arama yalnizca yanli ekler.

Arama ancak deger kafasi **pozisyon** (pre-roll) equity'si ile
egitilirse kazandirir: o zaman arama, pozisyon degerini afterstate
degerine cevirmek icin **gerekli** olur. gnubg'nin 1-ply/2-ply
netlerini ayri egitmesinin nedeni budur.

### 94.6 Mimari hukum

1. **Kol L yeni sampiyon** (antisimetri + rekabetci deger kafasi).
2. **Listwise terim `higgins-value` ile uyumlu**; F8-32 Kol F'nin
   cokusu kayip fonksiyonundandi.
3. **J en iyi ham ER modeli** ama antisimetri garantisi yok; uretim
   icin L tercih edilir.
4. **1-ply arama gonderilmez.** `SearchSettings.Strength` artik
   `DepthPly = 0` + karisim kullanir (F8-35); `RankBlendTests.
   Strength_IsZeroPlyPlusBlend` bunu kilitler. Arama kazanci icin
   pozisyon equity'si ile egitilmis ayri bir deger kafasi gerekir.
5. **Sirada:** pozisyon-equity deger hedefi (`--value-target pos`),
   yaris fazina ozel etiketleme, `lw`/`T` taramasi.

### 94.7 Dosyalar

- `value_diag_L.json` -- Kol L, n=1000, `--per-case` (61.965 B)
- `search_er_J.json` / `search_er_L.json` / `search_er_HV32.json` --
  politika/deger/search1, n=1000

Betikler: `ml/runs/f835/run_sweep.ps1`, `ml/runs/f835/search_er.py`
(gitignore'lu).

Ayrinti: `PHASES.md` §89, `ASSUMPTIONS.md` F8-35.1.

## 95. F8-36 -- 1-ply arama varyantlari: max yanliligi mi, hedef uyusmazligi mi?

F8-35 (bkz. §94) 1-ply aramanin politika kafasini gecemedigini ve acigin
deger kafasi duzeldikce **buyudugunu** gosterdi. F8-36 iki rakip
aciklamayi ayirir: (A) `max_o V_o(o)` yukari yanli (winner's curse);
(B) deger kafasi afterstate equity'si ile egitildigi icin 1-ply baska bir
buyukluk hesapliyor.

### 95.1 Olcum iskeleti

`search_variants.py` ayni 1-ply iskeletini korur, yalnizca **yanit
secimini** degistirir. Hepsi `V1(a) = -E_zar[ ... ]`:

| varyant | yanit secimi | amac |
|---|---|---|
| `search1` | `max_o V_o(o)` | mevcut (F8-35) |
| `search1p` | `V_o(argmax_o logit_o)` | politika kafasi secer |
| `search1m` | `sum_o p_o V_o(o)` | politika agirlikli beklenti |
| `search1avg` | `mean_o V_o(o)` | duz ortalama (kontrol) |

Politika kafasi deger kafasindan daha iyi (L: 0,0067 vs 0,0099). A
dogruysa `search1p`/`search1m` `search1`'i gecmeli.

Olcum: n=1000, `--split all`, gnubg 2-ply referansi
(`ml/runs/f832/ref_v3_all.json`), esli bootstrap 4000.

### 95.2 Sonuclar

Kol L (sampiyon):

| yol | ER | %95 GA | tam | bar | contact | race |
|---|---|---|---|---|---|---|
| policy | 0,006709 | [0,005366, 0,008206] | 0,723 | 0,004688 | 0,007800 | 0,005713 |
| value | 0,009913 | [0,007212, 0,013422] | 0,705 | 0,004468 | 0,009388 | 0,021087 |
| search1 | 0,012224 | [0,010113, 0,014605] | 0,681 | 0,010236 | 0,014003 | 0,008420 |
| search1p | 0,012000 | [0,009907, 0,014372] | 0,687 | 0,010172 | 0,013658 | 0,008413 |
| search1m | 0,014186 | [0,011907, 0,016713] | 0,665 | 0,011472 | 0,016758 | 0,008420 |
| search1avg | 0,032870 | [0,028253, 0,037797] | 0,581 | 0,027064 | 0,041402 | 0,008420 |

Kol J (en iyi ham ER, duz simetri):

| yol | ER | %95 GA | tam | bar | contact | race |
|---|---|---|---|---|---|---|
| policy | 0,005787 | [0,004710, 0,006969] | 0,728 | 0,005048 | 0,006537 | 0,004020 |
| value | 0,007331 | [0,005384, 0,010034] | 0,725 | 0,004952 | 0,006803 | 0,013407 |
| search1 | 0,009542 | [0,007746, 0,011464] | 0,704 | 0,007384 | 0,008683 | 0,016573 |
| search1p | 0,009542 | [0,007746, 0,011464] | 0,704 | 0,007384 | 0,008683 | 0,016573 |
| search1m | 0,011285 | [0,009402, 0,013282] | 0,680 | 0,008536 | 0,011122 | 0,016520 |
| search1avg | 0,053400 | [0,047347, 0,059755] | 0,467 | 0,043568 | 0,066955 | 0,015567 |

Esli farklar:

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

### 95.3 Karar

**A reddedildi, B dogrulandi.**

- `search1p` `search1` ile ayni; J'de **birebir ayni** (fark tam
  0,000000). Politika kafasinin sectigi yanit, deger kafasinin
  maksimumunun sectigi yanitla ayni. Maksimum gurultulu bir aykiri deger
  secmiyor.
- `search1m` `search1`'den anlamli olcude **kotu**: maksimumu yumusatmak
  zarar veriyor.
- `search1avg` **felaket** (+0,021 L, +0,044 J): deger kafasi yanit
  dagilimi uzerinde kalibre degil.

Kayip bir tahmin gurultusu problemi degil, bir **buyukluk uyusmazligi**
problemi.

### 95.4 Neden 0-ply zaten dogru tahminci

Deger kafasi `cand` hedefiyle egitiliyor: her adayin gnubg 2-ply
equity'si. `V(a)` **dogrudan** `eq[a]`'yi tahmin ediyor -- ER'nin olctugu
buyuklugun ta kendisi. 0-ply argmax bu yuzden dogru tahminci.

1-ply arama `V1(a) = -E[max_o V_o(o)]` hesaplar: rakibin en iyi
yanitindan **sonraki** deger. Bu `eq[a]` degil. Ustelik derinlik olarak
gnubg **1-ply**'a karsilik gelir; olcum gnubg **2-ply** referansina
karsi yapiliyor.

Politika kafasi gnubg 2-ply'nin **secimini** dogrudan taklit ediyor
(listwise/classification). Hedefin taklidi, hedefin sig bir yeniden
insasindan iyi.

### 95.5 Uretim yansimasi

`SearchSettings.Strength` artik `DepthPly = 0` + `RankBlendWeight = 0,9`
kullanir (bkz. §94.6). 1-ply arama uretimde kapalidir; `Reference(1)` ve
`Default` degismedi, dolayisiyla Faz 3 sozlesmesi korunur.

### 95.6 Cikarim

Arama kazanci icin deger kafasinin **arama bileseni** olarak egitilmesi
gerekir: etiket, afterstate'in kendi equity'si degil, arama
derinligindeki degeri olmali. gnubg'nin 0/1/2-ply icin ayri aglar
tutmasi tesaduf degil. F8-35'in "--value-target pos" onerisi bu yuzden
**duzeltildi**: sorun pozisyon/afterstate ekseni degil, **arama
derinligi** ekseni.

Ayrinti: `PHASES.md` §90, `ASSUMPTIONS.md` F8-36.1,
`ml/artifacts/f836/README.md`.

---

## 96. F8-37 -- Faz basina karisim agirligi ve ply merdiveni

### 96.1 Amac

F8-32/F8-33 tek bir siralama karisimi agirligi (`w = 0,9`) kullaniyordu.
F8-33 optimal agirligin **modele ozgu** oldugunu gosterdi. F8-37 ayni
soruyu **faz** ekseninde sorar ve F8-36'nin "hedef uyusmazligi"
aciklamasini gnubg'nin kendisi uzerinde test eder.

### 96.2 `SearchSettings` yeni alanlari

| alan | tip | varsayilan | anlam |
|---|---|---|---|
| `UsePhaseBlendWeights` | `bool` | `false` | faz basina agirlik kullanilsin mi |
| `RankBlendWeightBar` | `float` | `0f` | bar fazi agirligi |
| `RankBlendWeightContact` | `float` | `0f` | temas fazi agirligi |
| `RankBlendWeightRace` | `float` | `0f` | yaris fazi agirligi |
| `RankBlendWeightFor(BoardPhase)` | `float` | -- | faz -> agirlik |

`UsePhaseBlendWeights == false` iken `RankBlendWeightFor` her faz icin
`RankBlendWeight` dondurur: **F8-33 davranisi birebir korunur** ve
yalnizca `RankBlendWeight` atayan mevcut cagiranlar etkilenmez.

`Default` ve `Reference(depthPly)` dort alani da `false` / `0f` tutar.
`Strength` ise `UsePhaseBlendWeights = true` ve bar `0,2` / temas `0,6`
/ yaris `0,9` kullanir.

### 96.3 `BackgammonSearch` degisikligi

Kok tahtanin fazi **bir kez** siniflandirilir:

```
float rootBlendWeight = ss.RankBlendWeightFor(BoardPhaseClassifier.Classify(state.board));
```

ve `SearchNode`'a yeni bir `float rootBlendWeight` parametresi olarak
gecirilir. Yinelemeli `SearchNode` cagrilari `0f` gecirir: karisim
**yalnizca kokte** uygulanir (F8-33 davranisi). Boylece faz
siniflandirmasi arama basina tek bir `O(26)` islemdir -- olculebilir
maliyet yok.

Faz agirliklari yalnizca `UsePhaseBlendWeights` acikken dogrulanir.
Kapaliyken varsayilan `0` degerleri gecerli olmak zorunda degildir;
bu, `Default`'un dogrulamadan gecmesi icin gereklidir.

### 96.4 Faz tanimi tutarliligi

C# `BoardPhaseClassifier.Classify` (bar > temas/yaris) ile korpusun
`phase` alani (`er_harness.classify_phase`) arasinda **1000/1000** ve
**650/650** uyusma olculdu. Iki tanim ayni; olcum ile uretim ayni fazi
goruyor.

### 96.5 Olcum sonucu

**Faz basina karisim:** disarida ornekleme (`cal` -> `test`/`all`)
kazanci 4/4 karsilastirmada negatif verdi ama **hepsi guven araliginda
sifiri iceriyor**. En buyugu Kol L `test` icin -0,000666
[-0,001997, +0,000460]. Dahasi faz basina optimum **kararsiz**: Kol J
icin `cal` fit 0,9/0,9/1,0 iken `all` optimumu 0,0/0,7/0,5.

Sonuc: mekanizma tutuldu (maliyeti sifir, varsayilan kapali, test
edilmis), kazanc **kanitlanmadi**.

**Ply merdiveni (belirleyici):** gnubg'nin kendi secimi 2-ply
referansina karsi:

| yol | ER | tam eslesme |
|---|---|---|
| gnubg0 | 0,006912 | 0,773 |
| gnubg1 | 0,007305 | 0,774 |
| gnubg2 | 0,000000 | 1,000 |

`gnubg1 - gnubg0` = +0,000393 [-0,001443, +0,002380] -- **berabere**.
gnubg'nin kendi 1-ply aramasi 2-ply hedefe karsi kendi 0-ply'ini
gecemiyor. F8-36'nin aciklamasi boylece **genellesiyor**: sorun bizim
uygulamamiz degil, 1-ply aramanin 2-ply hedefe karsi yapisal
yetersizligi.

**Biz neredeyiz:** politika kafamiz gnubg0 ve gnubg1 ile esli olarak
ayni seviyede (L -0,000203 / -0,000596; J -0,001125 / -0,001518 --
hepsi berabere). Faz basina: bar'da **daha iyiyiz** (L -0,003412,
GA sifiri disliyor), temas'ta berabere, yaris'ta **daha kotuyuz**
(L +0,004747, J +0,003053 -- ikisi de anlamli).

**F8-38 duzeltmesi:** bu faz karsilastirmasi **normalize edilmemis**.
Mutlak ER'ye gore yaris en **iyi** fazimiz (bar 0,004688 / temas
0,007800 / yaris 0,005713). Yaris kotu gorunuyor cunku 150 vakanin
149'unda |eq| >= 0,5; ayni mutlak hata daha buyuk goreli hata demek.
Gercek kusur baska yerde: deger kafasi mars ile backgammon'u ayirt
edemiyor (§97).

### 96.6 Mimari cikarim

1. `DepthPly = 0` kalir. Arama kazanci icin deger kafasinin **arama
   bileseni** olarak egitilmesi gerekir (etiket = arama derinligindeki
   deger), tipki gnubg'nin ayri 0/1/2-ply netleri gibi.
2. **Yaris fazi** en yuksek degerli is: 150 vaka (n=1000'in %15'i) ama
   kaybin neredeyse tamami orada. gnubg0 yarista 0,000967 ER yapiyor.
   **F8-38 duzeltmesi:** gerekce gecersiz -- yaris mutlak ER'de en iyi
   fazimiz. Gercek kusur deger kafasinin mars korlugu; F8-38 onu %59
   kapatti (§97).
3. Faz basina karisim bir **egilim** olarak kayitli; bagimsiz veri
   kumesinde (n >= 2000) dogrulanmali.

Ayrinti: `PHASES.md` §91, `ASSUMPTIONS.md` F8-37.1,
`ml/artifacts/f837/README.md`.


## 97. F8-38 -- Deger kafasinin mars/backgammon korlugu

### 97.1 Amac

F8-37 yaris fazini "en yuksek degerli is" ilan etmisti. F8-38 o
sonucu duzeltir (§96.5) ve gercek kusuru kapatir: deger kafasi mars
ile backgammon'u ayirt edemiyordu.

### 97.2 Kusurun yeri

ER'yi |en iyi equity| kovasina gore ayirdigimizda kusur tek kovada
toplaniyor (Kol L, n=1000):

| kova | n | politika ER | deger ER | blend ER | deger kayip payi |
|---|---|---|---|---|---|
| `|eq|<1` | 741 | 0,007170 | 0,007931 | 0,007043 | %59,3 |
| `1<=|eq|<2` | 222 | 0,006189 | 0,006122 | 0,005874 | %13,7 |
| `2<=|eq|<3` | 35 | 0,000629 | **0,076486** | 0,000657 | **%27,0** |
| `|eq|>=3` | 2 | 0,000000 | 0,000000 | 0,000000 | %0,0 |

Mars kovasinda deger kafasi politika kafasindan **120 kat** kotu.
35 vaka korpusun %3,5'i ama deger kaybinin %27'si.

Blend bu kovada zaten saglam cunku politika siralamasini kullaniyor.
Ama `SearchEquity` (`DepthPly = 0`, `UsePolicyOrdering = false`)
**yalnizca deger kafasini** kullaniyor; 1-ply aramada da yaprak
degerlendirmesi deger kafasi. Kusur uretim yolunu etkiliyordu.

### 97.3 Kok neden: siralama kaybi

Mars kovasinda deger kafasinin gercek equity ile **siralama
korelasyonu** (Spearman, aday bazinda):

| kova | ortalama rho | medyan rho | rho < 0,5 |
|---|---|---|---|
| `|eq|<1` | 0,8759 | 0,9286 | 31/727 |
| `1<=|eq|<2` | 0,7882 | 0,9140 | 24/205 |
| `2<=|eq|<3` | **0,3232** | 0,4088 | **15/22** |

Normal pozisyonlarda kafa neredeyse mukemmel siralıyor (0,876); mars
pozisyonlarinda **0,323**. Kusur kalibrasyon/olcek sapmasi degil,
**siralama kaybi**. Sapma da sistematik: 35 vakanin 6'sinda
|sapma| > 0,3, ortalama sapma +0,1142 (sd 0,2040).

**Mekanizma:** kayip skaler equity uzerinde MSE. Mars pozisyonunda
tum adaylar ~-2,0; MSE gradyani neredeyse sifir ve hangi adayin mars
oldugu hakkinda bilgi tasimiyor. Kafa "hepsi -2,0" demeyi ogreniyor
ve siralama icin hicbir tesvik almiyor.

### 97.4 Cozum: 6 sinifli dagilim terimi

`ml/gnubg_distill.py` icindeki `train_policy_head` zaten bir
`dist_weight` terimi tasiyor:

```
KL( log(best_probs) || target_dist )
```

`best_probs` = en iyi adayin model olasiligi (6 sinif), `target_dist`
= ayni adayin gnubg 6 sinifli dagilimi (`W, GW, BW, L, GL, BL`).
NaN satirlar `nan_to_num` ile sifirlanip yeniden normalize edilir ve
`dist_valid_mask` ile maskelenir.

Veri de hazirdi: `hasDist = True`, `dist` alani (N, 6), gecerli satir
**114652 / 118371** (%96,9), ortalama dagilim
`[0.366 W, 0.254 GW, 0.035 BW, 0.261 L, 0.080 GL, 0.004 BL]`, mars
agirlikli satir %18.

Ama **iki sampiyon da `distWeight = 0,0` ile egitildi** (L ve J
`train_report.json`). Sinyal veride ve kodda vardi, kullanilmadi.

### 97.5 Egri ve diz noktasi

Tek degisken `--dist-weight`; L'nin tarifi birebir korundu. Dort kol:
0,0 / 0,5 / 2,0 / 5,0.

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

Mars kovasi ER'si dw ile monoton iyilesiyor ama genel ER 2,0'dan
sonra bozuluyor: O'da bar deger 0,005140 -> 0,007308 (+0,002840,
CI [+0,000068, +0,005916] -- anlamli kotu). Mars Spearman'i da N'de
daha yuksek. **Diz noktasi dw = 2,0.**

### 97.6 Esli fark (N - L, 20000 bootstrap)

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
hicbir hucrede anlamli kotu degil.

M (0,5) yarista N'den daha iyi (esli fark -0,003327,
CI [-0,006553, -0,000853] -- anlamli) ama bari bozuyor (bar deger
+0,002204, CI [+0,000224, +0,004844] -- anlamli kotu). N daha
dengeli.

### 97.7 Mimari sonuc

1. **`dist_weight = 2,0` yeni varsayilan egitim tarifi.** Deger
   kafasinin mars korlugu %59 kapandi; siralama korelasyonu
   0,323 -> 0,599.
2. **ONNX sozlesmesi degismiyor.** `dist_weight` yalnizca egitim
   kaybi; cikislar ayni (`probs`, `policy_logit`, `rank`). C#
   tarafinda degisiklik gerekmiyor, `output_version` 2 kalir.
3. **Antisimetri korunuyor** (`higgins-value`): `maxAbsSum` = 1e-6,
   `argmaxAgreement` = 1,0.
4. **`SearchEquity` artik mars pozisyonlarinda guvenilir.** Bu,
   `DepthPly = 0` uretim yolunun on kosuluydu.
5. **Skaler MSE tek basina yetersiz.** Equity buyuklugu tek bir
   kovada toplandiginda (mars/backgammon) skaler hedef siralama
   bilgisi tasimiyor; siniflandirma hedefi (6 sinifli dagilim)
   tamamlayici sinyal sagliyor. Bu, F8-34'un "kayip fonksiyonu"
   bulgusunun devami.

### 97.8 Kalan risk

- Mars kovasi yalnizca **35 vaka**; %59'luk dusus buyuk bir etki ama
  kucuk bir ornek. Esli CI hala sifiri iceriyor. Kanit, sapmanin
  sistematik olmasindan ve Spearman'in 0,32 -> 0,60 cikmasindan
  geliyor.
- `dist` yalnizca **en iyi aday** icin var. Aday bazinda 6 sinifli
  hedef daha guclu olurdu ama yeniden etiketleme gerektirir
  (2,7M aday x gnubg).
- dw=2,0 tek bir nokta; 1,0 ve 3,0 denenmedi.

Ayrinti: `PHASES.md` §92, `ASSUMPTIONS.md` F8-38.1,
`ml/artifacts/f838/README.md`.

## 98. F8-39 -- Dagitim kaymasi: model kendi pozisyonlarinda dagitim disi

### 98.1 Soru

F8-38'den sonra elimizde iki sayi var ve bunlar celisiyor:

- Sampiyon N'nin gnubg korpusundaki ER'si **0,006207** -- gnubg 0-ply'nin
  0,006912'sinden iyi.
- N'nin gnubg 2-ply'a karsi oyun gucu **-0,21 ppg**.

Korpus ER'si dogru olsaydi oyun gucunun kabaca 0-ply seviyesinde
(veya biraz ustunde) olmasi gerekirdi. Degil. F8-39 bu celiskiyi
olcuyor.

### 98.2 Hipotez

Degerlendirme korpusu gnubg 2-ply kendi kendine oyundan geliyor
(`sourceCounts` = `{gnubg2: 950, self: 0, random: 50}`). Modelimiz
yaklasik 0-ply gucunde oynuyor. Dolayisiyla modelin kendi oyununda
ulastigi pozisyonlar, korpustaki pozisyonlardan sistematik olarak
farkli. Eger bu fark buyukse, korpus ER'si **ogretmenin dagitiminda**
olculmus bir en iyi durumdur ve gercek oyun ici hata oranini
oldugundan iyi gosterir.

### 98.3 Olcum tasarimi

Uc bagimsiz olcum, hepsi `ml/artifacts/f838/champion_N.onnx` uzerinde:

1. **Self-play uretimi** -- `corpus2._play_game` + `corpus2._model_chooser`
   (policy argmax). gnubg gerekmiyor, 60 oyun yaklasik 1 dakika.
2. **Dagitim siniflandiricisi** -- 221 boyutlu pozisyon tanimlayicisi
   uzerinde L2 lojistik regresyon, 5-kat CV AUC, hem havuzda hem faz
   icinde.
3. **ER olcumu** -- faz-dengeli 250 vaka, gnubg 2-ply referans, kalici
   oturum.
4. **Kontrol** -- ayni olcum gnubg korpusunun eslesmis orneginde, ve
   **gnubg 0-ply'nin kendi ER'si iki ornekte de ayni kod yoluyla**.

Kontrol tasarimin kalbi: self-play pozisyonlari yalnizca *daha zor*
olsaydi gnubg 0-ply de orada bozulurdu. gnubg 0-ply sabit kalip biz
cokersek, pozisyonlar zor degil -- biz dagitim disiyiz.

### 98.4 Bulgu 1 -- dagitimlar neredeyse tamamen ayrilabiliyor

| kapsam | n (ref / self) | AUC | sd |
|---|---|---|---|
| havuz | 1000 / 2589 | **0,9904** | 0,0030 |
| yalniz contact | 600 / 1267 | **0,9874** | 0,0033 |
| yalniz bar | 250 / 779 | **0,9967** | 0,0009 |
| yalniz race | 150 / 185 | **0,9840** | 0,0083 |

AUC 0,99, 221 boyutlu ozelliklerin dogrusal bir okumasinin iki seti
neredeyse kusursuz ayirdigi anlamina gelir. Ayrilma her fazin icinde
de korunuyor, yani bu bir faz karisimi artefakti degil.

En buyuk Cohen d farklari (self-play eksi korpus): ozellik 17 (+0,970,
0,101 -> 0,518), 173 (+0,951, 0,094 -> 0,565), 169 (+0,753), 21
(+0,690), 3 (-0,669, 0,493 -> 0,101), 177 (+0,667), 18 (+0,667), 13
(+0,661), 191 (-0,645), 52 (-0,643).

### 98.5 Bulgu 2 -- kendi pozisyonlarinda ER 1,9-2,4 kat kotu

| set | n | genel | contact | bar | race |
|---|---|---|---|---|---|
| korpus (N) | 1000 | 0,006207 | 0,007068 | 0,004964 | 0,003327 |
| self-play A | 250 | **0,011848** | **0,016493** | 0,005387 | 0,004053 |
| self-play B | 250 | **0,014880** | **0,020060** | 0,009452 | 0,003289 |
| oran A | | 1,91x | **2,33x** | 1,09x | 1,22x |
| oran B | | 2,40x | **2,84x** | 1,90x | 0,99x |

Hasar **contact** fazinda toplaniyor. Bar ve race kabaca degismemis.
Contact ER icin bootstrap CI'lar korpus degerini disliyor (A:
[0,009767, 0,024360], B: [0,011440, 0,031860]).

Fazla yogunlasmis: set A'da 150 contact vakasinin 44'u sifirdan farkli,
en kotu 5 vaka kaybin %44'unu tasiyor, en kotu 10 cikarilinca 0,005779
kaliyor (korpus degerinin altinda). Yani "150 pozisyonda yaklasik on
tanesinde modelin hic sinyali yok".

### 98.6 Bulgu 3 -- kontrol: pozisyonlar zor degil

| ornek | gnubg 0-ply ER | bizim policy ER | oran |
|---|---|---|---|
| gnubg korpusu | 0,005568 | **0,004776** | **0,86x** (biz iyiyiz) |
| N self-play | **0,002452** | 0,011848 | **4,83x** (biz kotuyuz) |

Esli farklar (policy - gnubg0): korpusta -0,000792
[-0,002888, +0,001236] (berabere), self-play'de **+0,009396**
[+0,005096, +0,014252] (daha-kotu).

Fark-farki: **+0,010188, %95 CI [+0,004908, +0,015928] -- anlamli.**

gnubg 0-ply bizim pozisyonlarimizda (0,002452) kendi korpus
pozisyonlarindakinden (0,005568) **daha iyi**. Yani pozisyonlar nesnel
olarak daha kolay. Buna ragmen modelimiz orada 4,8 kat kotu.

### 98.7 Mimari sonuc

**Korpus ER'si bir en iyi durum olcumudur, uretim kalitesi degildir.**
Model kendi oyununda 0,012-0,015 hata oranina sahip -- korpus
degerinin kabaca iki kati. Bu, ER ile ppg arasindaki celiskiyi
kaldiriyor.

Bu, taklit ogrenmede ders kitabi **birikimli hata / ortakdegisken
kaymasi**. Egitim kumesi gnubg 2-ply self-play; model ondan kotu
oynuyor; ziyaret ettigi durumlar kayiyor; oradaki hatasi buyuyor;
daha da kayiyor.

Uc onceki olumsuz sonucu tek bir mekanizma acikliyor:

1. **Kapasite ve veri olcegi yardim etmedi** (F7-129). Daha fazla
   gnubg-dagitimi verisi, modelin gercekte ziyaret ettigi durumlari
   kapsamiyor.
2. **1-ply arama yardim etmedi** (F8-36, F8-37). Arama ayni deger
   kafasini yeniden kullaniyor; yanlis olan tam da o kafanin dagitim
   disi davranisi.
3. **Oracle boslugu** (0,0021'e karsi 0,0062). Iki kafa da *ayni*
   dagitim disi pozisyonlarda basarisiz; aralarinda secim yapan bir
   mekanizma fazla sey kazandiramaz.

### 98.8 Duzeltme yolu: DAgger

`corpus2.SOURCES` icinde `self` slotu zaten tanimli ama kullanilmiyor
(`sourceCounts.self = 0`). Doldurulmasi gereken yer tam olarak orasi.

1. N - N ve N - gnubg 2-ply oynayip N'nin ulastigi durumlari topla.
2. gnubg 2-ply aday-bazli equity + 6 sinifli `dist` ile etiketle.
3. Egitim kumesine karistir (ornegin 118k + 30k) ve N'nin tarifiyle
   (`dist_weight = 2,0`) yeniden egit.
4. **Iki** korpusta olc: gnubg korpusu (gerilememeli) ve yeni self-play
   seti (iyilesmeli).

Basari olcutu: self-play contact ER 0,018 -> 0,010 alti, korpus ER'si
0,0065 veya altinda sabit.

### 98.9 Kalan risk

- **Self-play seti basina n = 250.** Yon iki bagimsiz sette tekrarlandi
  ve fark-farki anlamli, ama buyukluk belirsiz.
- **Bulgu N'nin kendi uslubu hakkinda.** Baska bir sampiyon baska bir
  dagitim uretir.
- **221 boyutlu tanimlayici afterstate ortalamasi** -- kaba bir ozet;
  0,99 ayrilabilirligin alt siniri.
- **Bearoff ve closed ER olcumunden cikarildi** ama self-play
  pozisyonlarinin %13'u.
- **DAgger tek turda mevcut modelin hatalarina asiri uyum saglayabilir.**

### 98.10 Ayirt edici ozelliklerin cozumu

`gnubg_er.py` vektor yerlesimi: `ACTIVE_OFFSET = 0`, `OPP_OFFSET = 96`,
her blok 24 nokta x 4 kova, `base = 4*(j-1)`, `j` aktif oyuncunun kendi
toplama bolgesinden uzaklik. Kovalar: 0 = blot (tam 1), 1 = made (>=2),
2 = >=3, 3 = yigin `(n-3)/2`.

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

Yapisal okuma: model 5-nokta ve 6-noktayi yapar, rakibin 19-21
noktalarini yapar; korpusta her iki tarafin ace-noktasi yigin, aktif
tarafin 14-noktasi blot. gnubg 2-ply muhafazakar priming/back-game
uslubu oynar (anchor tut, ace-noktasini yig, oyunu uzat); model prime
kurup checker kacirir, oyun erken biter.

Gercek surucu **oyun derinligi**:

| olcu | korpus | self-play |
|------|--------|-----------|
| ply medyan / p90 / max | 48 / 108 / 223 | 26 / 52 / 91 |
| pip medyan / p90 / max | 131 / 187 / 306 | 112 / 161 / 221 |
| pip >= 160 pay | %25,5 | %11,3 |
| pip < 60 pay | %9,0 | %18,8 |
| kacmis checker ort. | 6,04 | 4,91 |
| toplanmis checker ort. | 0,02 | 0,77 |

Korpus uzun oyunlari fazla, kisa oyunlari az temsil eder. Bu yuzden
korpus ER'si bir **iyimser sinir**dir: korpus, modelin seyrek ugradigi
bir bolgeden orneklenmistir. F8-40'in DAgger kumesi bu yuzden faz
dengesini korpustan miras alir ama derinlik dagilimini almaz.

Ayrinti: `PHASES.md` §93, `ASSUMPTIONS.md` F8-39.1,
`ml/artifacts/f839/README.md`.

## 99. F8-40 -- DAgger: kendi dagitimimizdan gelen pozisyonlarla yeniden egitim

F8-39 (§98) degerlendirme korpusunun modelimizin kendi oyunundan hic
pozisyon icermedigini gosterdi ve iki dagitim 0,9904 AUC ile
ayrilabiliyor. F8-40 standart cozumu uygular: DAgger. Tek degisken veri
kumesi; mimari, kayip, tarif ve tohum N ile ayni.

### 99.1 Veri hatti

`ml/runs/f840/dagger.py` `gen` alt komutu:

1. `corpus2._play_game` + `corpus2._model_chooser` ile N - N oynar
   (1200 oyun, tohum 20261211).
2. Karar kayitlarini `corpus2.board_hash` ile tekillestirir.
3. 1000 referans-korpus hash'ini dislar (sizinti filtresi).
4. `er_harness.classify_phase` ile faz etiketler.
5. Faz kotalarina gore dengeler: contact %60 / bar %25 / race %15.
6. `phase_corpus.write_positions_file` biciminde yazar:
   `[[board, turn, dice, whiteOff, blackOff], ...]`.

Sonuc: 60.009 kayit -> 56.405 tekil -> 20.000 yazildi (contact 12.000 /
bar 5.000 / race 3.000), eksik yok.

Etiketleme `gnubg_distill.py label-policy --positions-file ... --plies 2
--dists --shards 8 --shard-index i` ile 8 paralel dilimde yapilir.
Dilimler pozisyon dosyasindan **bitisik** kesilir, boylece ayrik
kalirlar. Olculen maliyet: 2,2 s/pozisyon (2-ply, `--dists`), 8 dilimde
298 dakika duvar saati.

Birlestirme `merge-policy` ile: 118.371 + 19.999 = 138.370 pozisyon,
3.185.741 aday, `dist` eksik 3.719 (hepsi mevcut korpustan).

### 99.2 Egitim

N'nin tarifi birebir korunur:

```
--profile large --symmetry --symmetry-mode higgins-value
--steps 40000 --lr 0.001 --batch 32
--value-weight 1.0 --dist-weight 2.0 --policy-temperature 0.1
--value-target cand --value-listwise-weight 0.5
--value-listwise-temperature 0.05
--val-fraction 0.1 --patience 0 --eval-every 500
--weight-decay 0.0001 --lr-schedule cosine --lr-final-ratio 0.1
--seed 0 --device cuda
```

642.567 parametre, en iyi adim 38.000, 34 dakika. Ihracat ONNX v2,
parite max |dval| 1,371e-06 / max |dpol| 3,815e-05.

### 99.3 Olcum sonuclari

gnubg korpusu (n = 1000):

| secici | N | P | eslesmis P - N |
|--------|---|----|----------------|
| `policy` | 0,006207 | 0,006494 | +0,000287 [-0,000906, +0,001446] |
| `value` | 0,008149 | 0,007072 | -0,001077 [-0,003108, +0,000526] |
| `blend` | 0,005981 | 0,006202 | -- |

Taze self-play seti (n = 1000, tohum 20261212):

| faz | N | P | P - N | %95 GA |
|-----|---|---|-------|--------|
| tumu | 0,009910 | 0,006702 | -0,003208 | [-0,005030, -0,001436] |
| bar | 0,006036 | 0,006448 | +0,000412 | [-0,001616, +0,002584] |
| contact | 0,012388 | 0,007595 | -0,004793 | [-0,007552, -0,002193] |
| race | 0,006453 | 0,003553 | -0,002900 | [-0,007287, +0,000633] |

gnubg 0-ply kontrolu (ayni set): gnubg0 0,003736, N 0,009825,
P 0,006810. Oran N 2,63x, P 1,82x.

### 99.4 Yorum

DAgger contact ER'sini %38 dusurdu ve korpusta esdeger kaldi. Ama
kendi pozisyonlarimizda hala gnubg 0-ply'nin 1,82 katiyiz. Iki tur
daha (veya daha buyuk self-play payi) gerekli. Faz dengesi korpustan
miras alindi; bearoff (%14) olcum disinda kaldi.

### 99.5 Kalan risk

- n = 1000; bar ve race berabere, isaretleri belirsiz.
- Kapi 1 esigi keyfi (0,006494 vs 0,0065); esdegerlik okumasi esas.
- Egitim/val kumesi degisti, valTop1/valCe/valValueMse
  karsilastirilamaz.
- Tek tur, tek tohum; egitim varyansi olculmedi.
- Sizinti filtresi yalnizca hash tabanli.
- gnubg 0-ply taban, hedef degil.

Ayrinti: `PHASES.md` §94, `ASSUMPTIONS.md` F8-40.1,
`ml/artifacts/f840/README.md`.

## 100. F8-41 -- DAgger ikinci tur: 1,29x'e inis ve doygunluk

F8-40 (§99) tek turun contact ER'sini yariya indirdigini ama orani
2,63x'ten 1,82x'e cektigini gosterdi. F8-41 ayni receteyi ikinci kez
uygular; tek degisken yine veri kumesi, ama pozisyonlar N'den degil
P'den toplanir.

### 100.1 Veri

`dagger.py gen` P'ye karsi 1200 oyun (tohum 20261213): 59.785 kayit ->
56.169 tekil -> 20.000 yazildi (contact 12.000 / bar 5.000 / race 3.000),
1 sizinti, eksik yok. Tur 1 / tur 2 kesisimi **82/20.000 = %0,4** --
dagitim gercekten kaydi, DAgger onkulu dogrulandi.

Etiketleme 8 shard, 446.018 aday (ortalama 22,3), 253 dk. Birlestirme
138.370 + 20.000 = **158.370 pozisyon**, 3.631.759 aday, ortalama 22,93,
`distMissing` 3.719, `maskedCandidateRate` 0,6451. Self-play payi
%14,5 -> **%25,3**.

### 100.2 Egitim

Recete P ile birebir ayni (bkz. §99.2). 40.000 adim, `bestStep` 40.000,
valTop1 0,8168, valCe 0,1269, valValueMse 0,0307, 642.567 parametre,
27,5 dk. Ihrac parity max |dV| 1,699e-06, max |dP| 2,235e-05.

valTop1 N 0,8389 / P 0,8254 / P2 0,8168 **karsilastirilamaz**: val kumesi
her turda degisiyor. Dusus bir veri etkisidir, model etkisi degil.

### 100.3 Kapi 1 -- korpus

| secici | N | P | P2 |
|---|---|---|---|
| policy | 0,006207 | 0,006494 | **0,006107** |
| value | 0,008149 | 0,007072 | **0,006838** |
| blend | 0,005981 | 0,006202 | **0,005884** |
| exact | 0,737 | 0,721 | **0,738** |

P2 uc secicide de nominal en iyi; eslesmis farklarin hepsi berabere
(P2-N: -0,000100 / -0,001311 / -0,000097; P2-P: -0,000387 / -0,000234 /
-0,000318). Korpusta gerileme yok, kazanc da yok -- korpus gnubg
dagitimindan ve orada doygunluga yakindik.

### 100.4 Kapi 2 -- self-play ve kontrol

| olcum | N | P | P2 |
|---|---|---|---|
| self-play genel | 0,009910 | 0,006702 | **0,005468** |
| self-play bar | 0,006036 | 0,006448 | **0,004444** |
| self-play contact | 0,012388 | 0,007595 | **0,006823** |
| self-play race | 0,006453 | 0,003553 | **0,001753** |
| self-play exact | 0,641 | 0,692 | **0,698** |
| gnubg 0-ply kontrol | 0,003736 | 0,003736 | 0,003736 |
| oran | 2,63x | 1,82x | **1,29x** |
| eslesmis fark | +0,006089 | +0,003074 | **+0,001087** |

Kontrol kolu kendi 1000 vakalik ornegini kullanir (tohum 20261210)
ve hem gnubg 0-ply'yi hem modeli ayni ornek uzerinde raporlar, yani
oran ve eslesmis fark gecerlidir. Yukaridaki self-play ER sayilari
farkli bir ornekten (tohum 4242) gelir.

P2-N genel -0,004442 [-0,006369, -0,002591] anlamli; contact -0,005565
[-0,008478, -0,002810] anlamli; race -0,004700 [-0,009273, -0,001207]
anlamli; bar berabere. P2-P genel -0,001234 [-0,002292, -0,000236]
anlamli; bar -0,002004 [-0,003752, -0,000456] anlamli; **contact
berabere** (-0,000772 [-0,002240, +0,000612]); race berabere.

Kontrol kolu: P2'nin gnubg 0-ply'a karsi eslesmis farki +0,001087
[+0,000090, +0,002144] -- alt sinir sifira 9e-05 mesafede. gnubg 0-ply
hala daha iyi, ama fark artik gurultunun hemen ustunde.

Faz kirilimi (P2): bar 0,003764, contact 0,006103, race 0,001467.
**P2'nin bar ER'si gnubg 0-ply'ninkinden (0,004016) iyi.** Contact
1,36x (0,006103 / 0,004478). Race 4,9x ama n = 150 ve 149/150 tek
tarafli -- goreli olcum.

### 100.5 Artik hata profili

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

F8-39'un derinlik yapisi kayboldu: N'de ply 90+ / ply 0-20 orani 2,7,
P2'de 1,9 ve aradaki kovalar duz. pip 60-100 -%79, pip 140-180 -%64.

Ama sifir olmayan vaka orani 0,314 -> 0,257 -> 0,252 ve **kayip
yogunlasiyor**: en kotu 25 vakanin payi 0,393 -> 0,401 -> 0,407. Kalan
hata genis bir eksiklik degil, kucuk bir zor vaka kumesi.

### 100.6 Yorum

Iki tur, iki farkli sonuc verdi. Birinci tur **dagitim kaymasini** kapatti
(contact -%39, ply 60-90 -%56, pip 140-180 -%62). Ikinci tur ayni
bolgelerde daha az kazanc getirdi ve contact'ta **berabereye** dustu.
Yani DAgger'in kapattigi sey gercekten dagitim kaymasiydi ve o kaynak
buyuk olcude tukendi.

Kalan 1,29x'in bilesimi: contact 1,36x (en buyuk pay), race 4,9x (kucuk
ve tek tarafli ornek), bar 0,94x (gnubg'den iyi). Contact'in kendi
zorlugu -- 15 checker, 24 point, temas -- veri kapsamiyla degil, hedef
tanimi ve kapasiteyle ilgili.

### 100.7 Sonraki adim

Oncelik sirasi:

1. **ppg olcumu** -- ER bir vekil; gercek para oyunu gucu lazim.
2. **Bearoff'u kapiya dahil et** -- `--bearoff-share 0.14` hazir; bearoff
   modelin gercek oyununun %14'u ve hicbir ER sayisinda yok.
3. **`dist_weight` taramasi** (1,0 / 2,0 / 3,0) -- `ml/runs/f842/` hazir.
4. **Arama-etiketli deger kafasi** -- F8-35/F8-36'nin duzeltilmis sonucu.
5. **Ucuncu DAgger turu** -- beklenen getiri ~0,0005; en son sirada.

### 100.8 Kalan risk

- n = 1000; contact P2-P berabere, isaret belirsiz.
- Tek tohum; P2-P farki (-0,001234) tohum varyansiyla karisabilir.
- Race ornegi kucuk (n = 150) ve tek tarafli; P2'nin 0,001753'u temkinli
  okunmali.
- Sizinti filtresi yalnizca hash tabanli.
- `dist` yalnizca en iyi aday icin var (F8-38 devami).
- Mars kovasi 35 vaka.
- gnubg 0-ply taban, hedef degil; dunya sampiyonu esigi 2-ply ve uzeri.

Ayrinti: `PHASES.md` §95, `ASSUMPTIONS.md` F8-41.1,
`ml/artifacts/f841/README.md`.


## 101. F8-42 -- Bearoff dahil kapi, ppg dogrulamasi ve dist_weight supurmesi

F8-41 (§100) P2'yi 1,29x gnubg 0-ply olarak kapatti, ama o sayi **bearoff
icermeyen** bir ornekte hesaplanmisti ve **ER** cinsindendi. F8-42 kapinin
orneklemini oyunun gercek faz dagilimina yaklastirir, ER'i **ppg** ile
dogrular ve `dist_weight`'i yeni korpusta yeniden test eder.

### 101.1 Kapinin ornekleme hatasi

`selfplay_shift.py` dengeli ornegini `PHASE_TARGET = {"contact": 0.60,
"bar": 0.25, "race": 0.15}` ile kuruyordu. Bu sabit bearoff'un kendi
oyunumuzda gercek bir faz oldugu bilinmeden once yazildi. F8-40
degerlendirme kumesinde bearoff **344/2495 = %13,8**; yani kapi oyunun
sekizde birini sessizce disliyordu.

`gnubg_control.py` artik `--bearoff-share` aliyor. `0.14` ile ornek
**contact 516 / bar 215 / race 129 / bearoff 140** oldu; tohum ve vaka
sayisi ayni kaldigi icin uc kol eslesmis kaliyor.

### 101.2 Bearoff'un gercek genisligi

344 bearoff vakasinda sirada olan oyuncunun pip medyani **31**, en buyugu
80; <=6 pip yalnizca **%4,1**. F7-105 tam cozucusu 6 nokta kapsadigi icin
gercekte karsilasilan bearoff pozisyonlarinin **%96'sina ulasmiyor**.
Bearoff bir "cozulmus" faz degil; ONNX politika kafasinin isidir.

### 101.3 Kapi 2c -- bearoff dahil kontrol

| kol | gnubg 0-ply | policy | oran | oran, bearoff haric |
|---|---|---|---|---|
| N | 0,003047 | 0,008461 | 2,78x | 2,77x |
| P | 0,003047 | 0,005760 | 1,89x | 1,85x |
| P2 | 0,003047 | 0,004768 | **1,56x** | **1,35x** |

Eslesmis fark (policy - gnubg0): N +0,005414 [+0,003800, +0,007145],
P +0,002713 [+0,001617, +0,003936], P2 +0,001721 [+0,000712, +0,002837].
Ucu de hala anlamli derecede kotu. P2'nin alt siniri bearoff'suz ornegin
alt sinirindan (+0,000090) **daha uzak**: bearoff eklemek P2'yi daha kotu
gosteriyor.

### 101.4 Bearoff regresyonu ve gammon korlugu

Faz bazinda P2 bar **1,15x**, contact **1,32x**, race 6,84x, bearoff
**10,10x**. Eslesmis faz testleri P2'nin bar/contact/race'te N'den ve
P'den anlamli derecede iyi, bearoff'ta anlamli derecede kotu oldugunu
soyluyor (P2-N +0,003800 [+0,000350, +0,008193]).

Regresyon **uc vakadan** ibaret: 140 bearoff vakasinin 0,5320'lik
fazlasinin 0,4830'u (%91) uc pozisyondan geliyor ve ucu de ayni sekilde:

| vaka | sirada pip | rakip pip | gnubg 2-ply en iyi | aday araligi |
|---|---|---|---|---|
| sp-01949 | 19 | 270 | +1,9740 | 0,111 |
| sp-01951 | 14 | 275 | +1,9970 | 0,044 |
| sp-01721 | 39 | 271 | +1,5830 | 0,154 |

Rakip acilistayken biz bearoff'tayiz; equity +1,58..+2,00, yani
gammon/backgammon bolgesi. P2 guvenli bearoff ugruna **gammon sansini feda
ediyor**. Bu, F8-38'in deger kafasinda duzelttigi gammon korlugunun
**politika tarafindaki** karsiligidir. Mimaride iki kafa ayri egitildigi
icin birinin duzeltilmesi digerini duzeltmiyor.

Korpuslarda bearoff payi DAgger ekledikce kuculuyor: `all.npz` %10,8 ->
`all_dagger.npz` %10,0 -> `all_dagger2.npz` %9,5. Paydaki %12'lik goreli
dusus 3,3x'lik ER artisini tek basina aciklamaz; asil neden bu tipten
(gammon-yarisi bearoff) ornegin korpusta neredeyse hic olmamasidir.

### 101.5 Kapi 3 -- ppg

Kupsuz para oyunu, eslestirilmis zar, gnubg 0-ply, 2000 oyun/kol:

| kol | kazanma | ppg | %95 GA |
|---|---|---|---|
| N | 0,452 | -0,1150 | [-0,1755, -0,0550] |
| P2 | 0,497 | **-0,0245** | **[-0,0860, +0,0365]** |

Eslesmis fark (P2 - N) **+0,1810 [+0,0560, +0,3080]**, anlamli; ayni
skorlu cift 345/1000. **P2 gnubg 0-ply ile basinbas**; N degil.

F7-104'un ER->ppg eslemesi (egim -14,30) ER 0,027-0,038'de uydurulmustu
ve N icin +0,104 ppg ongoruyor; olcum -0,1150. Zimni yerel egim
0,1810 / 0,003693 = **49,0 ppg/ER**. Esleme tum aralikta dogrusal degil;
ER 0,02'nin altinda kullanilmamalidir.

### 101.6 dist_weight hassas degil

Ayni recete, ayni veri (`all_dagger2.npz`), yalnizca `--dist-weight`:

| kol | dw | korpus policy | korpus value | korpus blend | self-play ER |
|---|---|---|---|---|---|
| dw10 | 1,0 | 0,006873 | 0,007454 | 0,006710 | 0,005454 |
| P2 | 2,0 | **0,006107** | **0,006838** | **0,005884** | 0,005468 |
| dw30 | 3,0 | 0,006789 | 0,007314 | 0,006519 | **0,005170** |

Iki olcum celisiyor (2,0 korpusta, 3,0 self-play'de kazaniyor) ve
eslesmis bootstrap **ucunu de berabere** buluyor: dw30-P2 korpus
+0,000682 [-0,000176, +0,001541], self-play -0,000298 [-0,001375,
+0,000805]; dw10-P2 korpus +0,000766 [-0,000194, +0,001781], self-play
-0,000014 [-0,001088, +0,000999]. `dist_weight` 1,0-3,0 araliginda
hassas degil; F8-38'in 2,0'si makul ama ozel degil.

### 101.7 Mimari sonuclar

1. **Degerlendirme ornegi oyunun faz dagilimini yansitmak zorunda.**
   `PHASE_TARGET` bearoff icermedigi icin F8-39..F8-41'in tum oranlari
   oyunun %14'unu disliyordu. Duzeltilmis ornek P2 icin 1,29x degil
   **1,56x** veriyor.
2. **Iki kafa ayri korluk tasiyor.** F8-38 deger kafasinin gammon
   korlugunu kapatti; politika kafasi hala gammon-yarisi bearoff'ta
   gammonu feda ediyor. Politika hedefi 2-ply equity oldugu icin bu bir
   etiket/kapsama sorunudur, mimari bir sinirlama degil.
3. **Kalan hata yogunlasiyor.** Contact kaybin %64'u, bearoff %16'si;
   ikisi de kucuk zor vaka kumeleri. Genis bir eksiklik yok.
4. **`dist_weight` kapatildi.** Bu eksende daha fazla arama yapilmayacak.

Ayrinti: `PHASES.md` §96, `ASSUMPTIONS.md` F8-42.1,
`ml/artifacts/f842/README.md`.


## 102. F8-43 -- Gammon-yarisi korpusu, cift-zar hatasi ve yakin bant

F8-42 (101. bolum) bearoff regresyonunu uc vakaya indirgedi. F8-43 o
pozisyonlari kapsayan bir korpus kurar, bu sirada etiketleme yolunda
**gercek bir hata** bulur ve F8-42'nin vaka tablosundaki bir olcum hatasini
duzeltir.

### 102.1 Cift-zar hatasi: `afterstate_case`

`tools.reference_gen.legal_after_states` cift zarda **dort** zar bekler
(`[d, d, d, d]`). Iki elemanli `[d, d]` listesi verilirse dort adim yerine
yalnizca iki adim oynanir. `gnubg_distill.afterstate_case` cift zari
acmiyordu; sonuc, gnubg'nin dort adimli `hint` hamlelerinin afterstate
kumesine eslesmemesi ve pozisyonun **sessizce atlanmasi**.

| verilen zar | azami adim | afterstate (baslangic, 6-6) |
|---|---|---|
| `[6, 6]` | 2 | 6 |
| `[6, 6, 6, 6]` | 4 | 11 |

`ml/luck_adjust.py::_dice_list`, `ml/corpus2.py::_random_dice` ve
`ml/vs_gnubg.py::_case` cift zari zaten dort elemana aciyordu; `afterstate_case`
tek istisnaydi. F8-43 korpusunda maliyet **661/4000 = %16,5**.

Duzeltme: zar cagridan once dort elemana acilir, vaka meta verisi verilen
zari aynen yansitir. Iki test kapsiyor:
`test_127j_afterstate_case_expands_doubles` ve
`test_127j_afterstate_case_doubles_matches_legal_after_states`.

**Sonuc:** F8-43 oncesi `label-policy` ile kurulmus her korpus cift-zar
pozisyonlarini eksik tasiyor. `all_dagger2.npz` (F8-41) bu korpulardan
biridir; eksik oran olculmedi.

### 102.2 F8-42'nin rakip-pip sutunu yanlisti

F8-42'nin uc vaka tablosu rakibi 270-275 pip olarak veriyordu ve F8-43'un
uzak bandi (150-300) bu sayidan secildi. Sayi yanlisti: `bo_detail.py`
rakip pipini `pip_count(board, 1 - turn)` ile hesapliyordu; `turn = -1` icin
bu `pip_count(board, 2)` olur ve `pip_count` `1` disindaki her oyuncunun
taslarini siyah sayip mesafesini de siyaha gore olctugu icin anlamsiz bir
deger dondurur.

| vaka | sirada pip | rakip pip (F8-42) | rakip pip (gercek) |
|---|---|---|---|
| sp-01721 | 39 | 271 | **104** |
| sp-01949 | 19 | 270 | **105** |
| sp-01951 | 14 | 275 | **100** |

`sirada pip` sutunu `pip_count(board, turn)` kullandigi icin **dogru**.
Yalnizca rakip sutunu bozuk. Rakip ~100 pip'te, yani bearoff'ta degil
**race**'te; uc vaka bir "gammon-yarisi bearoff" degil, **iki tarafli bir
race** vakasidir.

### 102.3 Bant sinyali

Aday equity sacilimi (pozisyon basina en iyi eksi en kotu aday equity):

| korpus | n | medyan | p90 | max | pay < 0,001 | pay >= 0,02 |
|---|---|---|---|---|---|---|
| uzak bant (150-300) | 4000 | 0,0000 | 0,0020 | 0,0820 | %86,0 | %2,3 |
| yakin bant (80-175) | 2000 | 0,0310 | 0,1550 | 0,4370 | %9,9 | %58,6 |

Uzak bandin %86'si zorunlu hamle. Yakin bant **20 kat sinyal** tasiyor.
Nedeni yapisal: rakip 200+ pip gerideyken sirada olan zarina karsi yarisiyor
ve neredeyse her hamle esdeger; rakip 80-175 pip gerideyken **zamanlama**
onemli ve hamle secimi yeniden onem kazaniyor.

### 102.4 Kollar ve sonuclar

Uc kol, F8-41 recetesiyle birebir:

| kol | korpus | pozisyon | korpus policy | self-play ER | bearoff orani | genel oran |
|---|---|---|---|---|---|---|
| P2 | `all_dagger2.npz` | 158370 | **0,006107** | 0,005468 | 10,10x | **1,56x** |
| P3 | `all_dagger3.npz` | 161709 | 0,006310 | 0,005368 | 5,08x | 1,69x |
| P3b | `all_dagger3b.npz` | 162370 | 0,006436 | 0,005595 | **3,20x** | 1,68x |
| P3c | `all_dagger3c.npz` | 164370 | 0,006351 | **0,004993** | 3,85x | 1,61x |

Faz ayrisimi (bearoff dahil kontrol, n=1000, seed 20261210):

| kol | bar | contact | race | bearoff |
|---|---|---|---|---|
| P2 | **1,15x** | **1,32x** | **6,84x** | 10,10x |
| P3 | 1,20x | 1,54x | 12,85x | 5,08x |
| P3b | 1,45x | 1,57x | 9,70x | **3,20x** |
| P3c | 1,23x | 1,53x | 8,38x | 3,85x |

Eslesmis faz testleri (P2'ye karsi, 10000 bootstrap, seed 20261211):

| faz | P3 - P2 | P3b - P2 | P3c - P2 |
|---|---|---|---|
| bar | +0,000158 berabere | +0,000851 berabere | +0,000219 berabere |
| contact | +0,001012 berabere | +0,001138 berabere | +0,000967 berabere |
| race | +0,001628 berabere | +0,000775 berabere | +0,000419 berabere |
| bearoff | **-0,002729 a** | **-0,003750 a** | **-0,003393 a** |

Her kol bar/contact/race'te P2'den ayirt edilemiyor, bearoff'ta anlamli
derecede daha iyi. Oran tablosundaki contact ve race bozulmasi n=1000'de
anlamli degil.

### 102.5 Izlenen uc vaka

| vaka | P2 | P3 | P3b | P3c |
|---|---|---|---|---|
| sp-01721 | 0,1320 | 0,0000 | 0,0000 | 0,1320 |
| sp-01949 | 0,1850 | 0,0000 | 0,0000 | 0,0000 |
| sp-01951 | 0,1660 | 0,1660 | 0,0000 | 0,0000 |

140 bearoff vakasi uzerinde sifir-disi vaka ve toplam kayip: P2 18/140
0,7680; P3 9/140 0,3860; P3b 10/140 **0,2430**; P3c **7/140** 0,2930.

P3b ucunu de duzeltiyor. P3c ikisini duzeltip sp-01721'i geri getiriyor.
Bu pozisyonlari gercekten kapsayan bant yakin bant oldugu icin ucunu de
P3c'nin duzeltmesi gerekirdi; duzeltmedi.

### 102.6 Yorum

1. **Cift-zar hatasi gercekti ve sessizdi.** `afterstate_case` gecerli bir
   vaka ve gecerli bir aday listesi donduruyordu, yalnizca iki adimli bir
   tane. Hata gorunmez oldugu icin aylarca fark edilmedi.
2. **Uzak bant yanlis bantti ve yanlis bir sayidan secilmisti.** 4000
   pozisyonun %86'si zorunlu hamle. Yakin bant 20 kat sinyal tasiyor.
3. **Bearoff regresyonu duzeldi ama onu duzeltmek icin kurulan bant
   tarafindan degil.** P3b (yalnizca uzak bant) 3,20x ve uc vaka temiz;
   P3c (uzak + yakin) 3,85x ve bir vaka geri. Nedensel hikaye kurulmus
   degil; farklar tek-seed varyansinin icinde.
4. **Duzeltmenin bedeli anlamli degil.** Contact ve race oranlari yukseliyor
   ama eslesmis testler her kolu bu fazlarda P2 ile berabere buluyor.
5. **P3c self-play ER'de, P3b bearoff'ta en iyi.** Ikisi de digerine
   ustunluk kurmuyor. P2 hala referans korpusta ve genel oranda en iyi.
6. **Sampiyon secimi ppg'ye birakildi.** ER ve kontrol orani celisiyor;
   karar sayisi P3c'nin gnubg 0-ply'e karsi ppg olcumu.

Ayrinti: `PHASES.md` 97. bolum, `ASSUMPTIONS.md` F8-43.1,
`ml/artifacts/f843/README.md`.


### 102.7 P3d: yakin bant ablasyonu

P3, P3b ve P3c hangi bandin bearoff regresyonunu duzelttigini ayiramiyordu.
P3d temiz ablasyon: `all_dagger2` + **yalnizca yakin bant** (2000
pozisyon, 80-175 pip), uzak bant tamamen cikarilmis. `all_dagger3d.npz` =
160370 pozisyon / 3648702 aday.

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


### 102.8 The ppg gate and the champion

Gate 3 (2000 games, paired dice, gnubg 0-ply, seed 2026):

| arm | ppg | 95% CI |
|---|---|---|
| N | -0.1150 | [-0.1755, -0.0550] |
| P2 | -0.0245 | [-0.0860, +0.0365] |
| **P3c** | **-0.0135** | **[-0.0735, +0.0465]** |
| P3d | -0.0765 | [-0.1350, -0.0170] |

P3d is significantly worse than gnubg 0-ply and is the worst arm on ppg while
being the best on every ER-based measure. P3c is the best on ppg and mid-pack
on the control gate. **The control ratio and ppg are inversely ordered across
these three arms**, which is the third independent confirmation that the
ER-to-ppg mapping is not valid below ER 0.02.

The mechanism, as a hypothesis: the control sample is 14% bearoff and 73%
contact/bar, and P3d's bearoff gain is concentrated in 3 of 140 cases worth
1.5-2.0 equity each, while its contact and bar ratios are worse than P2's.
Equal weighting per position therefore rewards the rare expensive fix over the
common cheap one.

**P3c is the champion**, at `ml/artifacts/f843/champion_P3c.onnx` with its
parity record. Selection is on ppg from here on; the control gate is a
diagnostic only.


## 103. F8-44 -- Egitim butcesi ve kontrol kapisinin gucu

### 103.1 Arm'lar yakinsamamis

F8-41 tarifi 40.000 adim. P3d'nin `bestStep` degeri 40000 -- yani en iyi
dogrulama kaybi **son** adimda. P3c'de 39000. Iki egri de donmemis
(P3c valCe 0.264052 -> 0.126874; P3d 0.248600 -> 0.123839). `trainCe` 0.1223
karsi `valCe` 0.1267: asiri ogrenme yok, model hem kapasite hem adim
sinirinda. 40.000 x 32 = 1.28M ornek, 164K konumluk korpusta ~7.8 epoch,
642K parametre icin cok kisa. **F8-41/42/43'teki butun arm karsilastirmalari
yakinsamamis modeller arasinda yapildi.**

### 103.2 Kontrol kapisi arm'lari ayiramiyor

Ayni 1000 vakalik ornek uzerinde vaka-bazli eslestirilmis bootstrap:

| karsilastirma | fark | %95 GA | karar |
|---|---|---|---|
| P2 vs P3c | -0.000125 | [-0.001055, +0.000812] | berabere |
| P2 vs P3d | +0.000155 | [-0.000710, +0.001044] | berabere |
| P3c vs P3d | +0.000280 | [-0.000478, +0.001080] | berabere |

F8-43'te okunan 1.51x / 1.56x / 1.61x siralamasi gurultu. Tablolardaki
"paired" sutunu arm'in **gnubg 0-ply'ye gore fazlasi**; anlamliligi "gnubg
0-ply'den kotu" demek, "diger armdan farkli" degil. Aciklanacak bir tersine
donme yok: kapi berabere, ppg tek ayirt eden kapi (P3c -0.0135 vs P3d -0.0765,
0.063 ppg, arm basina SE 0.030). Bearoff duzeltmesi bearoff fazinda hala
anlamli (-0.004157 [-0.008471, -0.000671]) ama 140/1000 vakaya sinirli.

### 103.3 Kontrol ornekleminin faz karisimi yanlis

Sampiyon gnubg 0-ply'ye karsi 40 oyun / 994 karar: temas 0.4326, bar 0.3229,
kosu 0.0724, bearoff 0.1710, kapali 0.0010. Kontrol orneklemi 0.516 / 0.215 /
0.129 / 0.140. Yani orneklem **bar'i 1.5x eksik, kosuyu 1.8x fazla**
agirliklandiriyor -- ve bar P2'nin en guclu, P3d'nin en zayif oldugu faz.
Gercek karisimla yeniden agirliklandirma siralamayi degistirmiyor
(P3d 0.004394, P3c 0.004634, P2 0.004695). **Faz agirliklandirmasi ppg
uyusmazligini aciklamiyor.**

### 103.4 Geriye kalan

Equity kaybi oyun sonucu degildir (kayip karar basina ortalanir, ppg birkac
yuksek-kaldirac karariyla belirlenir); ppg orneklemi kucuk (SE 0.030, P3c-P2
farki 0.011 ppg hic ayrilamiyor); ve arm'lar yakinsamamis. P4 (200.000 adim,
tek degisken) bu ucuncusunu test ediyor.


### 103.5 P4 -- 200.000 adim

| olcum | P3c (40k) | P4 (200k) |
|---|---|---|
| bestStep | 39000 | **197000** |
| bestValCe | 0.126677 | **0.121540** |
| valTop1 | 0.8211 | **0.8273** |
| self-play ER | **0.004993** | 0.005114 |
| kontrol orani | 1.606x | **1.517x** |
| bar | 1.226x | **1.073x** |
| temas | **1.531x** | 1.489x |
| kosu | **8.380x** | 9.325x |
| bearoff | 3.855x | **2.394x** |

Dogrulama egrisi 200.000 adimda da donmemis (bestStep 197000). 5x hesaplama
4.1% valCe aliyor; getiri hizla azaliyor ama sifir degil. **Daha iyi valCe
daha iyi self-play ER getirmedi** (0.005114 vs 0.004993): korpus uyumu ile
self-play ER ayrisiyor. P4 kontrol kapisinda en iyi arm (bar 1.073x, bearoff
2.394x, genel 1.517x) ama 103.2 geregi kapi arm'lari ayiramiyor. Karar ppg'de.


### 103.6 P4 ppg -- yeni sampiyon

| arm | ppg | %95 GA | kazanma |
|---|---|---|---|
| N | -0.1150 | [-0.1755, -0.0550] | -- |
| P2 | -0.0245 | [-0.0860, +0.0365] | -- |
| P3c | -0.0135 | [-0.0735, +0.0465] | 1001/2000 (0.5005) |
| P3d | -0.0765 | [-0.1350, -0.0170] | 941/2000 (0.4705) |
| **P4** | **-0.0040** | **[-0.0630, +0.0555]** | **1007/2000 (0.5035)** |

P4 butun arm'larin en iyi ppg'si ve %50'nin uzerine cikan ilk arm. P4 - P3c
= 0.0095 ppg, standart hatanin ucte biri: siralama, ayrisma degil. Ama P4
kontrol kapisinda da bar (1.073x) ve bearoff (2.394x) fazlarinda en iyi;
**uc bagimsiz olcum ayni yeri gosteriyor.** Sampiyon:
`ml/artifacts/f844/champion_P4.onnx`. Baslangic denge degeri 0.140847.


## 104. F8-45 -- gercek mesafe: P4 vs gnubg 2-ply

F8-44 P4'u gnubg 0-ply'ye karsi -0.0040 ppg ile sampiyon ilan etti. 0-ply bir
taban. Ayni model gnubg 2-ply'ye karsi olculdu.

| rakip | ppg | %95 GA | kazanma |
|---|---|---|---|
| gnubg 0-ply | -0.0040 | [-0.0630, +0.0555] | 1007/2000 (0.5035) |
| **gnubg 2-ply** | **-0.1335** | **[-0.1925, -0.0745]** | **906/2000 (0.4530)** |

0-ply -> 2-ply gecisi 0.1295 ppg. Eslestirilmis fark -0.2670
[-0.3730, -0.1610].

**Geciskenlik testi.** `ppg_levels.md`: gnubg 0-ply vs 2-ply @ money =
-0.2229 ppg. P4 tam 0-ply kadar guclu olsaydi 2-ply'ye karsi -0.2189 olurdu.
Olculen -0.1335, yani **0.085 ppg daha iyi** ve gecisken tahmin olculen
GA'nin disinda. P4 gnubg 2-ply etiketlerinden damitildigi icin 0-ply'de
olmayan 2-ply bilgisini tasiyor. **2-ply'ye kalan mesafe 0.22 degil 0.13
ppg.** 0-ply kapisi modeli kucumsuyor.

Sonuc: raporlanan sayi "-0.13 ppg vs gnubg 2-ply" olmali. 0-ply kapisi hizli
iterasyon icin kalir ama raporlanan sonuc olamaz. Siradaki hedef 2-ply.


### 104.1 Eslesmis kol-kol kapisi P4 ile P3c'yi ayiramiyor

Iki kol ayni tohum ve `--checkpoint` ile yeniden kosuldu; ikisi de ilk
sonucunu birebir uretti (kosum belirlenimci). Eslesmis test
(`ml/f823_ppg_compare.py`):

| alan | deger |
|---|---|
| ortak cift | 1000 |
| fark (P4 - P3c) | +0.0190 |
| %95 GA | [-0.0980, +0.1360] |
| SE | 0.0591 |
| ayni skorlu cift | 410 (0.410) |
| anlamli | hayir |

Eslesme farkin varyansini %40, SE'sini %22 dusuruyor (1.66x daha az cift).
Yetmiyor: 0.019 ppg'yi cozmek 37.000 cift = 74.000 oyun = ~110 saat ister.
Korelasyon yalnizca 0.40 cunku ciftlerin %41'i ayni oyunu oynuyor; kalaninda
ortak zar dizisi farkli tahtalara dusuyor.

**P4 ile P3c ppg'de ayirt edilemiyor.** Terfi uc olcumun (ppg, bar, bearoff)
uyusmasina dayaniyor, tek bir anlamli teste degil. Arm secimi bundan sonra
coklu-olcum uyusmasina dayanmali.

## 105. F8-46 -- Etiket derinligi ve egitim butcesi: bagimlilik sirasi

**Karar.** 3-ply etiketleri uzun egitimden **sonra** gelir. Once 400-600K adim
mevcut 2-ply korpusta kosulur, 2-ply'de olculur, ve ancak korpus ER'si ~0.001
seviyesine inerse etiket derinligi konusulur.

### 105.1 Neden: iki tavan, biri baglayici

Sistemin iki tavani var ve karistiriliyorlardi:

| tavan | nerede | buyukluk | baglayici mi |
|---|---|---|---|
| **Ogrenme tavani** | modelin kendi etiketine uzakligi | **0.1335 ppg** (2-ply'e karsi) | **evet** |
| **Etiket tavani** | 2-ply -> 3-ply bilgi farki | **<= 0.0625 ppg** (anlamsiz) | hayir |

Ogrenme tavani etiket tavaninin **en az 2.1 kati** ve etiket tavani olculmemis
(400 oyunda GA sifiri dislamiyor). Baglayici olani yukseltmek gerekir; digerini
yukseltmek olcumu degistirmez.

### 105.2 Neden: `dist` 3-ply uretilemez

Mimari bir kisit. `best_dist` alani gnubg `eval` protokolunden gelir ve `eval`
en fazla 2-ply sutun uretir (F6-32). `label-policy --plies 3` cagrisi
`--dist-plies 2` ile birlikte verilmezse dagilim etiketi **tum satirlarda bos
kalir** (`gnubg_distill.py:2441`). Sonuc: 3-ply korpus, `dist_weight 2.0` KL
terimini 2-ply olarak korur. Yalnizca top-1 ve aday equity'leri derinlesir.

Bu, 3-ply yukseltmesini **kismi** yapar: F8-38'in en guclu sinyali (aday basina
6 sinifli dagilim) yukseltilmez.

### 105.3 Neden: maliyet egitimde degil etiketlemede

Etiketleme egitimden ~15x pahali (olculmus, `ml/artifacts/f846/bench_hint.py` ve
`ml/artifacts/f846/bench_pipeline.json`; tam hat orani **2.89x**, 2-ply tabani 0.76 s/pozisyon):

| bilesen | 100K pozisyon | oran |
|---|---|---|
| 2-ply etiketleme (8 dilim) | 21 saat | 1x |
| 3-ply etiketleme (8 dilim) | 61 saat | **2.89x** |
| 400-600K adim egitim | 4.5-7 saat | 0.3x |

Bu yuzden "egitimi yariya indir" tasarrufu duvar saatinin **%7**'sidir, %50
degil. Egitim adimi butcenin kucuk kalemidir; onu optimize etmek yanlis
kalemi optimize etmektir.

**Duzeltme (F8-46.2).** Ilk yazimda oran 14.7x idi; iki farkli protokolun iki
farkli pozisyon kumesinden turetilmisti (0.73 s/poz `gnubg_er.measure` +
kalici oturum + `eval` vs 10.71 s/poz `hint`). Ayni kume, ayni protokol
4.94x (`hint` cagrisi) ve 2.89x (tam hat) veriyor. 3-ply'in mutlak maliyeti
17 gun degil **4.2 gun**; karar yine de degismiyor cunku birincil gerekce
maliyet degil, ogrenme acigi.

### 105.4 Bagimlilik grafigi

```
teshis (korpus ER)  ->  uzun egitim (2-ply)  ->  2-ply ppg olcumu
                                                        |
                                    ER ~0.001 mi?  -----+----- hayir -> 3-ply ERTELENIR
                                                        |
                                                       evet
                                                        |
                                              3-ply veya 3T rollout
```

Teshis adimi bedavadir (mevcut `value_diag` ciktisi) ve tum karari belirler.
P4 icin teshis **0.005994** verdi: kisit ogrenme.

### 105.5 Ucuz alternatif

3-ply `hint` yerine **3T kesik rollout** (F8-06/F8-10, `3t-accepted`):
5.67 s/pozisyon (8 dilim), yani 3-ply `hint`'in yarisi; `hint` kapsama sorunu
yok; ve F8-10'da eslesmis `search1` farki GA sifirini dislayarak kabul edildi.
Etiket derinligi gercekten baglayici hale gelirse ilk denenecek yol budur.

### 105.6 Uygulama

`ml/artifacts/f846/run_a.ps1` -- P4 tarifi, tek degisken: 200.000 -> 500.000 adim.
`ml/artifacts/f846/run_b.ps1` -- P5'in ppg'si, 2-ply (karar) ve 0-ply (tablo
devami) paralel, `--checkpoint` ile.
`ml/artifacts/f846/ladder.py` -- iki val egrisini ortak adimlarda karsilastirir,
ikiye katlama basina marjinal kazanci ve egri dondu mu sorusunu yanitlar.

## 106. F8-46.3 -- valCe bir teshis aracidir, bir karar mercii degil

F8-44 "her kol yetersiz egitildi" derken tek bir sayiya dayandi: valCe'nin
son adimda hala inmesi. Bu bolum o sayinin **ne kadar inebilecegini** ve
**hangi kosulda okunamaz hale geldigini** kayda gecirir.

### 106.1 valCe nedir

`capacity_train`/`gnubg_distill.train_policy_head` her `eval_every` adimda
dogrulama kumesinde dort sayi uretir: `ce` (politika capraz entropisi),
`top1` (en iyi adayi tutturma), `valueMse`, ve `ce`'nin `valHistory`'ye
yazilan hali. "valCe" = politika capraz entropisi. Bir **ogrenme** olcusudur:
etiketi taklit etme kalitesi. Bir **guc** olcusu degildir -- F8-44'un ikinci
bulgusu tam olarak buydu (P4 valCe'de daha iyi, self-play ER'de daha kotu).

### 106.2 Egri neden doyuma gider

P4'un 200 noktalik egrisi (`ml/artifacts/f846/slope_P4.json`):

| pencere | egim / 1K adim | t |
|---|---|---|
| 1K-20K | -0.0026511 | -6.17 |
| 20K-50K | -0.0001979 | -6.73 |
| 50K-100K | -0.0001380 | -13.06 |
| 100K-150K | -0.0000946 | -17.36 |
| 150K-200K | -0.0000465 | -15.00 |
| 180K-200K | -0.0000092 | -1.58 |

Egim her ~50K'da yariya iniyor. Iki neden birlikte:

1. **Kapasite/veri doygunlugu.** 164.370 pozisyon, 3.68M aday, `large`
   (512-512-512). Model etiketlerin ogrenilebilir kismini bitirdiginde
   egri duzlesir.
2. **Cosine programi.** `CosineAnnealingLR(T_max=steps, eta_min=lr*0.1)`.
   Programin sonunda ogrenme orani 0.0001'e iner; egri **mekanik olarak**
   duzlesir. Bu yuzden "doygunluk" ile "program siniri" ayni egri uzerinde
   ayirt edilemez.

### 106.3 Cozunurluk siniri

150K-200K penceresinde 51 olcumun standart sapmasi **0.000756**, araligi
**0.002864**. Yani:

- 0.0002'lik bir fark (F8-44'un kaniti) gurultunun %8'i -- **okunamaz**.
- 0.0023'luk bir fark (kalan toplam butce) 3 sd -- **sinirda okunur**.
- 0.0005'lik bir fark -- **okunamaz**.

Sonuc: valCe 200.000 adimdan sonra **karar mercii olmaktan cikar**. Bir kol
secimini valCe'ye dayandirmak, 0.0005'lik farklari 0.0008'lik gurultude
aramak demektir.

### 106.4 Program karistiricisi nicel

`lr(t) = eta_min + (lr - eta_min) * (1 + cos(pi * t / T_max)) / 2`,
`lr = 0.001`, `eta_min = 0.0001`:

| adim | 200K program | 500K program |
|---|---|---|
| 50K | 0.00078 | 0.00096 |
| 100K | 0.00055 | 0.00091 |
| 200K | 0.00010 | 0.00069 |
| 300K | -- | 0.00041 |
| 400K | -- | 0.00019 |
| 500K | -- | 0.00010 |

**Ayni adimdaki valCe'ler farkli programlarda karsilastirilamaz.** P5'in
200K'daki valCe'si P4'unkinden yuksek cikacak; bu gerileme degil, daha yuksek
ogrenme oranidir. Gecerli tek karsilastirma **son-vs-son**.

### 106.5 Tasarim kurali

Bir egitim butcesi deneyi kurarken:

1. **Tek degisken:** yalnizca `--steps` degisir; `--lr`, `--lr-final-ratio`,
   `--batch`, veri, tohum sabit kalir. Aksi halde program karistiricisi
   sonucu aciklar.
2. **Son-vs-son karsilastir:** ara adimlar farkli program noktalaridir.
3. **Cozunurluk on-kontrolu:** beklenen kazanc, son pencerenin sd'sinin
   en az 2-3 kati mi? Degilse deney **karar veremez**; ppg'ye gecin.
4. **valCe tek basina karar vermez.** F8-45.2'nin cok-olcum kurali gecerli:
   ppg, faz basina kontrol orani, self-play ER, valCe -- hepsi birlikte.

### 106.6 Dosyalar

- `ml/artifacts/f846/slope.py` -- pencere basina fark + gurultu bandi.
- `ml/artifacts/f846/slope2.py` -- pencere basina dogru-salim + t istatistigi.
- `ml/artifacts/f846/slope_P4.json` -- sayilar, asimptot tahmini, LR tablosu.
- `ml/artifacts/f844/train_report_P4.json` -- girdi.

## 107. F8-47 -- Degerlendirme kumesi bir tasarim kararidir

F8-47 iki sey gosterdi: (a) `evaluate_dataset` simetrik modelde cokuyordu,
(b) ayni model iki farkli degerlendirme kumesinde 1,95x farkli ER veriyor.
Ikincisi bir **mimari** bulgu: ER sayisi modelin ozelligi degil, model ile
kume ciftinin ozelligi.

### 107.1 Girdi sekli sozlesmesi

`HigginsNet.forward` renk takasini `x.index_select(1, self.flip_index)` ile
yapar. `flip_index` **221'lik ozellik eksenini** indeksler. Bu, `forward`'in
girdisinin **her zaman 2-B `[N, 221]`** oldugu anlamina gelir; aday ekseni
tasiyan 3-B `[N, L, 221]` girdi sessizce yanlis ekseni indeksler.

Kural: aday kumesi tasiyan her cagiran, ileri gecisten once duzlestirir.
`gnubg_distill._batch_tensors` bunu zaten yapiyordu; `phase_experts.evaluate_dataset`
yapmiyordu. Duzeltme:

    out = model(torch.from_numpy(xb).reshape(-1, flat.shape[1]).to(device))

Bu bir **sozlesme** olarak test edildi
(`test_evaluate_dataset_accepts_symmetric_model`), cunku hata yalnizca
`width < 221` olan partilerde ve yalnizca simetrik mimaride patliyor --
yani kolayca geri gelebilecek bir hata.

### 107.2 ER bir kume ozelligidir

Ayni model (P4), iki kume:

| kume | n | ER |
|---|---|---|
| `val.npz` (DAgger korpusunun dogrulama bolmesi) | 16.397 | 0,003079 |
| referans korpus v3 | 1.000 | 0,005994 |

Fark iki bilesene ayriliyor:

| bilesen | deger | pay |
|---|---|---|
| faz karisimi | 0,000680 | %23,3 |
| faz icinde zorluk | 0,002235 | %76,7 |

Faz icinde bile ayni yon yok:

| faz | val.npz ER | referans ER | oran |
|---|---|---|---|
| contact | 0,004267 | 0,006903 | 1,62x |
| bar | 0,003028 | 0,006392 | 2,11x |
| race | 0,002947 | 0,001693 | 0,57x |

Yani DAgger kumesi contact ve bar'da **kolay**, race'te **zor**. Tek bir
yeniden agirliklandirma bunu duzeltmez; iki kume farkli dagilimlardan geliyor.

### 107.3 Neden: DAgger kendi dagilimini uretir

DAgger korpusu modelin kendi oyunundan toplanir. Toplanan pozisyonlar
modelin **ulastigi** pozisyonlardir; modelin kotu oynadigi dallara hic
girilmez. Bu, korpusun sistematik olarak modelin iyi oynadigi alt kumeye
kaymasi demektir -- ve tam olarak gozlenen yon budur.

Referans korpus ise gercek oyunlardan orneklenir (`realGamePhaseWeights`,
`contactShareMin = 0.6`), yani modelin **karsilasacagi** dagilimdan.

### 107.4 Tasarim kurali

1. **Kol secimi temsili bir kumede yapilir.** Kendi korpusunun dogrulama
   bolmesi bir *egitim* olcusudur (asiri ogrenme tespiti), bir *guc*
   olcusu degil.
2. **Temsili kume bearoff icermeli.** Referans korpus v3'te hic bearoff yok;
   gercek oyunda %17,1. Bu bosluk F8-44'un bearoff oranlarini da etkiliyor.
3. **Faz-bazli raporlama zorunlu.** Tek bir ortalama ER iki kumeyi
   karsilastirmaz; faz kirilimi karsilastirir.
4. **ER'in mutlak degeri degil, ayni kumedeki kollar arasi fark anlamli.**
   F8-41..F8-44'un kol karsilastirmalari ayni (yanli) kumede yapildi, yani
   *siralama* hala gecerli olabilir; *mutlak seviye* degil.

### 107.5 Bearoff kapsamasi

Referans korpus v3 bearoff icermiyor (contact 600, bar 250, race 150);
gercek oyunda bearoff %17,1. Bir degerlendirme kumesi bu blogu atlarsa
olctugu ER gercek oyunun yalnizca %83'unu temsil eder -- ve en zayif
oldugu yeri hic gormez.

Bearoff blogu eklendiginde faz icinde zorluk farki daha da buyuyor:

| faz | korpus dogrulama ER | gercek oyun ER | oran |
|---|---|---|---|
| contact | 0,004267 | 0,006903 | 1,62x |
| bar | 0,003028 | 0,006392 | 2,11x |
| race | 0,002947 | 0,001693 | 0,57x |
| bearoff | 0,000323 | 0,001673 | 5,18x |

Gercek oyun paylariyla agirliklandirilmis ER 0,005467; korpusun dogrulama
bolmesi 0,003096. Oran 1,77x.

Tasarim sonucu: **degerlendirme kumesi gercek oyun faz paylarini tasimali**,
yoksa hem seviye hem de faz-bazli teshis yanli olur. Referans korpus v3'un
contact'i %60'a cikarmasi bilincli bir **teshis** tercihiydi (sinyal orada);
temsili bir kume icin bearoff blogu sart.

### 107.6 Temsili degerlendirme kumesi

Yanliligin iki bileseninin de cozumu ayni: gercek oyun faz paylariyla
orneklenmis bir kume. `ml/artifacts/f847/eval_v4.json` (1599 vaka, contact
0,433 / bar 0,323 / race 0,072 / bearoff 0,171, `self` kaynagi dislanmis).

P4'un olcumu:

| faz | n | ER | SE |
|---|---|---|---|
| contact | 693 | 0,006818 | 0,001013 |
| bar | 517 | 0,003598 | 0,000564 |
| race | 115 | 0,006078 | 0,003097 |
| bearoff | 274 | 0,001661 | 0,000592 |
| **toplam** | 1599 | **0,004840** | 0,000531 |

Uc tahmin birbirini tutuyor:

| yontem | ER |
|---|---|
| korpus dogrulama bolmesi | 0,003079 |
| v3 + bearoff, agirlikli | 0,005467 |
| temsili kume v4 | 0,004840 |

Tasarim sonucu: **degerlendirme kumesi bir sabit varlik olarak tutulur**
(`eval_v4.json`), her kol ayni kumede olculur ve `--per-case` ile esli
karsilastirmaya acik kalir. Kume degisirse sayilar karsilastirilamaz --
F8-46.3'un valCe icin soyledigi kuralin ER karsiligi.

### 107.8 Bar ER'sinin gurultusu

v4'un bar ER'si (0,003598) referans korpusunkinden (0,006392) 1,8x kucuk.
Tekduze bir 800'luk `diagnostic` bar ornegi 0,005246 [0,003964, 0,006670]
verdi -- uc tahmin de ortusuyor. Sebep agir kuyruk (medyan 0, maksimum
0,224): 517 vakada tek bir vaka ortalamayi 0,00043 kaydiriyor.

Havuz ortalamasi 0,005340; diger fazlarla birlestirilince toplam 0,005368,
yani agirlikli tahminin (0,005467) yaninda. Durust aralik **0,0048-0,0055**.

Sonuc: bar ER'si tek basina kol secme olcutu olamaz.

### 107.9 Dosyalar

- `ml/artifacts/f847/README.md` -- yazili ozet.
- `ml/artifacts/f847/phase_er.py`, `ml/artifacts/f847/ref_phase_er.py` --
  iki tarafin faz-bazli olcumu.
- `ml/artifacts/f847/phase_er.json`, `ml/artifacts/f847/ref_phase_er.json` --
  sayilar.
- `ml/artifacts/f847/bearoff_eval.py`, `ml/artifacts/f847/bearoff_eval.json` --
  508 vakalik bearoff blogu.
- `ml/artifacts/f847/realplay_er.py`, `ml/artifacts/f847/realplay_er.json` --
  gercek oyun paylariyla agirliklandirilmis ER.
- `ml/artifacts/f847/value_diag_P4_bearoff.json` -- P4'un bearoff blogu
  uzerindeki olcumu.
- `ml/artifacts/f847/eval_v4.py`, `ml/artifacts/f847/eval_v4.json` --
  temsili degerlendirme kumesi (1599 vaka).
- `ml/artifacts/f847/value_diag_P4_v4.json` -- P4'un v4 uzerindeki olcumu.
- `ml/artifacts/f847/diagbar.py`,
  `ml/artifacts/f847/value_diag_P4_diagbar.json` -- bar ER'sinin gurultu
  kontrolu (800 vaka).
- `ml/phase_experts.py` -- `evaluate_dataset` duzeltmesi.
- `ml/tests/test_phase_experts.py` -- `test_evaluate_dataset_accepts_symmetric_model`.

## 108. F8-48 -- Temsili kumede kol siralamasi

`eval_v4` (F8-47) uzerinde on kolun tamami olculdu. gnubg 2-ply referansi
onbellekte oldugu icin kol basina maliyet yalnizca model cikarimi.

| kol | ER | %95 GA | tam |
|---|---|---|---|
| **P4** | **0,004840** | [0,003867, 0,005950] | 0,754 |
| P3 | 0,005689 | [0,004482, 0,007113] | 0,754 |
| P | 0,005814 | [0,004604, 0,007253] | 0,741 |
| P3c | 0,005814 | [0,004608, 0,007249] | 0,744 |
| dw10 | 0,005817 | [0,004674, 0,007191] | 0,743 |
| P2 | 0,005853 | [0,004640, 0,007284] | 0,743 |
| dw30 | 0,005931 | [0,004715, 0,007383] | 0,740 |
| P3d | 0,006014 | [0,004815, 0,007459] | 0,742 |
| N | 0,006143 | [0,004919, 0,007593] | 0,741 |
| P3b | 0,006208 | [0,004944, 0,007704] | 0,730 |

Esli bootstrap: P4 dokuz kolun altisindan anlamli derecede iyi (N, P3b, P3d,
dw30, dw10, P3c), ucuyle (P, P2, P3) berabere. Eslesmemis GA'lar ortusuyor;
cozen sey eslesme.

**Siralama.** ppg'si olculmus bes kol icin Spearman rho = **-1,0000** -- ER
siralamasi ppg siralamasinin tam aynisi. Projede kollari dogru siralayan ilk
olcut.

**Seviye.** ER = 0,005373 - 0,007708 * ppg, R2 = 0,5003, ima edilen
-129,7 ppg/ER. rho = -1 ama R2 = 0,50: iliski monoton, dogrusal degil. Ilk
dort kol 0,10 ppg icin 0,00033 ER kapsiyor (303 ppg/ER); P4 tek basina
0,0095 ppg icin 0,00097 ER (10 ppg/ER). ER bir **siralama** olcutu, seviye
olcutu degil.

**Faz profili.** P4 bar'da en iyi (0,003598), contact'ta ikinci (0,006818),
**race'te en kotu** (0,006078; digerleri 0,0019-0,0057). Race gerilemesini
hattin hicbir yeri fark etmedi -- referans korpusun race ornegi 150
tek-yanli vaka.

**Karar.** `eval_v4` standart degerlendirme kumesi; her kol karsilastirmasi
onda ve `--per-case` ile. Bearoff'tan sonraki olcum boslugu race.


### 108.2 Kararlilik

`eval_v4` tek cekilis; `eval_v5` ayni tasarimin farkli tohumlu (20261215)
ikinci cekilisi. Bes kol iki kumede de olculdu.

| kol | v4 | v5 | birlestirilmis |
|---|---|---|---|
| **P4** | 0,004840 | 0,005488 | **0,005164** |
| P3d | 0,006014 | 0,006051 | 0,006032 |
| P2 | 0,005853 | 0,006217 | 0,006035 |
| P3c | 0,005814 | 0,006357 | 0,006085 |
| N | 0,006143 | 0,007187 | 0,006665 |

Kume duzeyi kayma ortalama +0,000527, sd 0,000370, **sigma_set ~ 0,000262**.
Mutlak ER seviyesi kume ici bootstrap'in goremedigi ~0,0003 belirsizlik
tasiyor. Esli farklar kararli (kayma 0,0001-0,0006), cunku kume duzeyi hata
ortak moddur.

Spearman rho: v4 -1,0000, v5 -0,6000, birlestirilmis -0,6000. Yer
degistiren P3d/P3c, gercek farklari 0,0006'nin altinda. Yani 108'daki
kusursuz -1,0000 kismen sans.

Ayakta kalan: P4 iki kumede de birinci (pakete farki 0,0009-0,0017), N iki
kumede de sonuncu, ortadaki uclu (P3d/P2/P3c) birlestirilmis degerlerde
0,00005 icinde -- ayirt edilemez.

**Durust ifade:** ER sampiyonu ve tabani paketten ayirir, paketi kendi
icinde ayirmaz. rho cekilise gore -0,6 ile -1,0 arasinda.


### 108.4 Race blogu

103.4'un "P4 race'te en kotu" okumasi 115 vakalik bir ornekti (SE 0,0031).
`race_block.py` butun self-disi race vakalarini 560'lik tek bloga toplar.

| kol | ER | %95 GA | tam |
|---|---|---|---|
| P3d | 0,002950 | [0,002034, 0,004055] | 0,463 |
| P2 | 0,003354 | [0,002166, 0,004830] | 0,482 |
| P3c | 0,003384 | [0,002204, 0,004834] | 0,479 |
| **P4** | **0,004091** | [0,002557, 0,006043] | 0,466 |
| N | 0,006916 | [0,003804, 0,011495] | 0,396 |

Esli: P4-N -0,002825, P4-P2 +0,000738, P4-P3c +0,000707, P4-P3d +0,001141
-- hicbiri anlamli. **P4 bes kolun ucuncusu, sonuncusu degil.** 115 vakalik
okuma gurultuydu.

Ayakta kalan: *olasi* kucuk bir race gerilemesi (P4 P3d/P2/P3c'den
0,0007-0,0011 kotu, isaret uc ornekte de ayni, hic anlamli degil).

Iki not: (1) blok %84 tek-yanli -- pip farki medyani +66, 681 vakanin
yalnizca 29'u +-10 pip icinde; yani *kazanilmis yarislarda teknik* olcuyor.
(2) Tam isabet 0,40-0,48 (eval_v4'te 0,75) -- race ER'si yumusak bir olcut.

Yani race bir orneklem buyuklugu sorunu degil, **korpus kurma** sorunu:
dengeli race pozisyonlari kurulmak zorunda.


### 108.6 Kume duzeyi belirsizligin kaynagi

`eval_v4` uzerinde P4'in kayip dagilimi: n=1599, ortalama 0,004840, medyan
0,000000, maks 0,475000, **tam sifir 1308 (%81,8)**.

Ortalamayi kucuk bir kuyruk tasiyor: ilk 1 vaka toplamin %6,1'i, ilk 10
%26,4'u, ilk 25 %40,6'si, ilk 100 %77,1'i. Esik ustu: >=0,01 olan 189 vaka
(%11,8) toplamin %95,1'i; >=0,10 olan **9 vaka (%0,6) toplamin %25,2'si**.

Yani ortalama agir kuyruklu bir istatistik -- ornege hangi dokuz vakanin
dustugu sayiyi belirliyor. ER gercekte *en kotu %10 kararin ne kadar kotu
oldugunu* olcuyor.

Kume buyutulemiyor: temsili tasarim %17,1 bearoff istiyor, korpusta 281
self-disi bearoff var. En buyuk temsili kume **N = 1643** (contact 712, bar
531, race 118, bearoff 281); `eval_v4` 1599 ile tavanin %97'sinde.

**Hassasiyet bearoff'a bagli.** sigma_set'i yariya indirmek icin bearoff
havuzu 4x buyumeli -- yani bearoff pozisyonlari uretilmeli.


### 108.8 Sizinti denetimi

v3'un `leakFilter` blogu `trainingHashes: 0` diyor -- filtre hic
uygulanmamis. Egitim npz'si vektor sakladigi icin tahta hash'i
karsilastirilamaz; `leakcheck.py` vektor parmak izi kullanir
(`x @ asallar mod 2^64`, 1e-6 yuvarlama) ve 3.681.651 egitim satirinin
tamamiyla karsilastirir.

| buyukluk | deger |
|---|---|
| egitim satiri | 3.681.651 |
| farkli parmak izi | 3.376.916 |
| eval_v4 vaka | 1599 |
| sizan vaka | **12 (%0,75)** |

Faza gore: contact 10/693, bar 2/517, race 0, bearoff 0.

12 vakayi cikarinca ER: P4 0,004840 -> 0,004876 (+0,000037), P3c
0,005814 -> 0,005858 (+0,000044), N 0,006143 -> 0,006169 (+0,000026).

Sizan 12 vakanin hepsi P4/P3c icin sifir kayip -- ezberlenmis. Sizinti
gercek ve yonlu ama 0,00004, sigma_set'ten alti kat kucuk; her kolu ayni
vurdugu icin esli karsilastirma etkilenmiyor.

**Sonuc: `eval_v4` pratikte sizintisiz.** v3'un `leakFilter` blogu
gelecekteki korpuslar icin duzeltilmeli.


### 108.10 Duyarlilik ve bearoff

Agirlikli ER'nin kume ici se'si `sum(w_p^2 * se_p^2)`:

| faz | agirlik | se | katki |
|---|---|---|---|
| contact | 0,433 | 0,001013 | 1,92e-07 (%67) |
| bar | 0,323 | 0,000564 | 3,32e-08 (%12) |
| race | 0,072 | 0,003097 | 4,97e-08 (%17) |
| bearoff | 0,171 | 0,000592 | 1,02e-08 (%4) |

Toplam se 0,000534 (bootstrap yari-genisligiyle uyusuyor). **Bearoff
varyansin yalnizca %4'u**; havuzu 4x buyutmek se'yi %3 indirir. Darbogaz
contact (%67) ve contact havuzunda zaten 4113 vaka var.

Yani degerlendirme kumesi yeniden orneklemeyle daha hassas yapilamiyor;
yeni pozisyon gerekiyor.

Bearoff blogu kaynaga dayanikli: `bearoff_pool.py` 344 selfplay vakasini
508 gercek vakaya ekler (852). Gercek 0,001673, selfplay 0,001753, birlesik
0,001705 -- fark 0,000080 (ER'nin %5'i). Bearoff icin selfplay yanliligi
ortaya cikmiyor. (Contact/bar'a genellenemez.)


### 108.12 Geciskenlik "acigi" kup artefakti

F8-45 geciskenlik hesabi: P4 vs 0-ply -0,0040, gnubg 0-ply vs 2-ply
-0,2229 -> geciskenlik P4'u 2-ply'ye karsi -0,2189'a koyar; olculen
-0,1335, yani 0,085 ppg daha iyi.

Ama kosullar ayni degil:

| olcum | betik | kosul |
|---|---|---|
| P4 vs 0-ply = -0,0040 | `ml/vs_gnubg.py` | **kupsuz** para |
| P4 vs 2-ply = -0,1335 | `ml/vs_gnubg.py` | **kupsuz** para |
| gnubg 0-ply vs 2-ply = -0,2229 | `ml/ppg_measure.py` | **kuplu** para + Jacoby |

`ppg_measure.py` `gnubg.command("new game")` kullaniyor; gnubg'de `new game`
kuplu para oturumu baslatir (sorgulandi: "The cube is at 1, and is
centred. This money session is played with the Jacoby rule.").

**Karsilastirma gecersiz.** 0,085'lik "acik" en azindan kismen kup
artefakti. Kup guclu oyuncuya daha fazla kazandirir, yani kupsuz 0-vs-2
farki ~0,13 ise geciskenlik P4'u -0,134'e koyar; olculen -0,1335. "P4
2-ply bilgisi tasiyor" varsayimina gerek kalmaz.

P4'un 2-ply'ye karsi 0-ply'den daha guclu oldugu (0,1295 ppg, 4,3 standart
hata) hala gecerli -- o iki olcum ayni betikle yapildi. Degisen sey bu
farkin nedeni.

Kanitlamak icin `ppg_measure.py`'ye kupsuz kosum eklenmeli (~2400 oyun,
SE ~0,03). O zamana kadar kuplu ve kupsuz ppg'ler yan yana konmaz.

### 108.13 Dosyalar

- `ml/artifacts/f848/README.md`, `ml/artifacts/f848/analyze_v4.py`
- `ml/artifacts/f848/value_diag_v4_<kol>.json` (on kosu)
- `ml/artifacts/f848/arms_v4.json`, `paired_v4.json`, `fit_v4.json`
- `ml/artifacts/f848/paired_arms.py` -- esli karsilastirma araci.
- `ml/artifacts/f848/eval_v5.py`, `value_diag_v5_<kol>.json` -- bagimsiz
  tekrar.
- `ml/artifacts/f848/stability.py`, `stability.json` -- kararlilik.
- `ml/artifacts/f848/race_block.py`, `race_block.json` -- 560 vakalik
  race blogu.
- `ml/artifacts/f848/value_diag_race_<kol>.json`, `race_analyze.py`,
  `race_analysis.json` -- race olcumleri ve esli testi.
- `ml/artifacts/f848/tail.py`, `tail.json` -- kayip kuyrugu ve havuz
  tavani.
- `ml/artifacts/f848/leakcheck.py`, `leakcheck.json` -- sizinti denetimi.
- `ml/artifacts/f848/bearoff_pool.py`, `bearoff_pool.json` -- birlesik
  bearoff havuzu.

### 108.14 Etiket derinligi baglayici kisit degil

F8-46 plani "once uzun egitim, sonra 3-ply yeniden etiketleme" diyordu.
F8-49 bu onculu olctu ve **reddetti**. Mekanizma uc olcumde duruyor.

**1. Etiket ile referans ayni sey.** ER metrigi `eval_afterstates(plies=2)`
uzerinden tanimli (`value_diag.DEFAULT_PLIES = 2`). Ayni 1000 pozisyonda
`hint --plies 2` etiketleri bu referansa karsi kusursuz sayilir:

| etiket kumesi | etiket tavani (ER) | pozisyon |
|---|---|---|
| `hint --plies 2` | 0,000026 | 1000 |
| `hint --plies 3` | 0,001488 | 863 |

`labelCeiling` = o etiket kumesini kusursuz taklit eden bir modelin 2-ply
referansina karsi alacagi ER. 2-ply icin 0,000026: `hint --plies 2` bir avuc
vaka disinda `eval`'in sectigi hamleyi seciyor. Duzeltilecek etiket hatasi
yok. 3-ply 57 kat kotu, cunku 3-ply ile 2-ply pozisyonlarin %8,8'inde
anlasmiyor (`bestMoveAgreement2v3 = 0,912`) ve referans 2-ply.

**2. Modelin hatasi etiketten bagimsiz.** Ayni 1000 pozisyonda uc etiket
kumesine karsi ER:

| kol | eval 2-ply | hint 2-ply | hint 3-ply |
|---|---|---|---|
| P4 | 0,005237 | 0,005238 | 0,005616 |
| P5 | 0,005143 | 0,005138 | 0,005517 |

`erVsEval2` ile `erVsHint2` dort ondaliga kadar ayni -- etiket ile referans
ayni oldugu icin beklenen. Kritik olan `erVsHint3`: model 3-ply etiketlere
2-ply etiketlere oldugu kadar uzak. Hedefi degistirmek hatayi oynatmiyor,
yani hata modelin kendi yaklasim hatasi. Model 2-ply tavaninin 200 kati
uzaginda.

**3. Sinir fit, veri degil.** Egitim korpusundan (`all_dagger3c.npz`) 2000
pozisyon, ayni dosyadaki etiketlere karsi:

| kol | ornek ici ER | ornek disi ER | fark |
|---|---|---|---|
| P4 | 0,003698 | 0,005114 | +%38 |
| P5 | 0,003554 | 0,004183 | +%18 |

Model kendi gordugu veride 0,0035'in altina inemiyor: tavanin 137 kati.
Daha derin etiket bu bosluga dokunmaz, cunku bosluk etiket kaynakli degil.
P5'in ornek ici kazanci %4, ornek disi kazanci %18 -- fazladan 300000 adim
**genelleme** aldi.

**ppg kapisi bunu goremiyor.** Ayni betik, ayni tohum, ayni rakip:

| kol | ppg | %95 GA | kazanma | ort. hamle |
|---|---|---|---|---|
| P4 | -0,1335 | [-0,1925; -0,0745] | 0,4530 | 56,28 |
| P5 | -0,1220 | [-0,1815; -0,0635] | 0,4575 | 56,73 |

2000 oyun, seed 2026, `--gnubg-plies 2 --workers 2`. Fark +0,0115 ppg,
eslesmemis fark SE'si 0,0427, yani 0,27 SE. Kapi SE'si ~0,03 oldugu icin
%95 guvenle ancak ~0,06 ppg'lik farklari goruyor. F8-46a'nin sonucu bu yuzden
ER ile okunmali, ppg ile degil.

**Etiketleyici secimi.** 3-ply `hint` pratikte de uygun degil:

| etiketleyici | sn/pozisyon | pozisyon | aday | maskeli |
|---|---|---|---|---|
| `hint --plies 2` | 0,59 | 1000/1000 | 21784/21784 | 0,343 |
| `hint --plies 3` | 4,34 | 878/1000 | 13973/21784 | 0,280 |
| `eval_afterstates(plies=2)` | 0,55 | 1000/1000 | 21784/21784 | 0,000 |

3-ply 7,4 kat yavas; 122 pozisyon 60 sn zaman asimina carptigi icin dustu ve
dusenler yuksek-adayli temas pozisyonlari, yani kalan kume race/bearoff'a
yanli. 164370 pozisyona olceklenince 198 saat (~8 gun). gnubg CPU'ya bagli
degil, shard artirmak yardim etmiyor.

`eval_afterstates(plies=2)` ayni hizda, tam kapsamli, maskesiz ve etiketleri
referansin ta kendisi. Egitim korpusunda adaylarin %64'u maskeli
(`maskedCandidateRate` 0,6404); bu etiketleyici o maskelemeyi kaldirir.

**Mimari sonuc.** Etiket derinligi bir kaldirac degil. Kalan pay uc yerde:
kapasite/takvim/amac islevi (fit), 221 boyutlu ozellik kumesinin yakin
adaylari ayirma gucu, ve veri miktari. Ucuncusu en ucuz: P5'in adim basina
kazanci hala pozitif.

### 108.15 Dosyalar

- `ml/artifacts/f849/README.md` -- faz yazimi.
- `ml/artifacts/f849/label_eval.py` -- `eval_afterstates` etiketleyici.
- `ml/artifacts/f849/diag_compare.py` -- tavan/anlasma/ER karsilastirmasi.
- `ml/artifacts/f849/insample_er.py` -- ornek ici ER.
- `ml/runs/f849/probe_eval.npz`, `diag_2ply.npz`, `diag_3ply.npz` -- uc
  etiket kumesi, ayni 1000 pozisyon.
- `ml/artifacts/f849/diag_compare.json`, `insample_er.json`,
  `probe_eval.json`, `diag_2ply_merge.json`, `diag_3ply_merge.json`.

### 108.16 Etiket perspektifi: afterstate'te sira kimde

Etiketleyicinin en kolay kacirilan kusuru perspektif. Bir *afterstate*
hamlenin uygulanmis hali oldugu icin sira **rakibe** gecmistir. gnubg'ye
`turn` gecmek, "sira hala hamleyi yapan oyuncuda" olan bir pozisyon
degerlendirtir; gnubg bunu reddetmez, sessizce degerlendirir ve **rakibin**
dagilimini dondurur.

Bu kusur iki ozelligi yuzunden zor yakalanir:

1. **Yuksek korelasyon.** Bozuk hedef dogruyla 0,9557 korelasyonda. KL terimi
   calisir, valCe duser, egri "saglikli" gorunur. Yalnizca buyukluk yanlistir
   (`mean abs` 0,2824).
2. **Dogrulama dongusu.** Etiketler korpusa yazildiktan sonra model onlari
   ogrenir; modelin etiketlere yakinligi etiketin dogrulugunu gostermez.

**Kural.** Afterstate etiketi iki adim ister: `-turn` ile okumak ve sonucu
`equity.flip_f32` ile oyuncu bakis acisina cevirmek. Cevirme equity isaretini
negatifler; `y` ve `equity_of_probs` ile ayni uzayda olmasi bunun testidir.

**Dogrulama yontemi.** 221 boyutlu ozellik vektoru (nokta basina tas sayilari
+ bar + toplanan + pip) tamamen tersinirdir. Vektorden tahtayi geri kurup
gnubg'ye sormak, depolanan etiketin hangi cagridan geldigini **birebir**
gosterir. `raw(+turn)` depolanan degerle eslesti, `raw(-turn)` eslesmedi; kusur
boylece mekanik olarak kanitlandi.

**Etki.** `dist` en agir tek kayip terimi (`--dist-weight 2.0`; value 1.0,
listwise 0.5). Bozuk hedefle egitilen P4 ve P5, kaybin buyuk kismini yanlis
bir hedefe karsi optimize etti.

**Yeniden etiketleme mimarisi.** `ml/artifacts/f850/relabel.py` pozisyonlari
yeniden uretmez; `x` vektorunden geri kurar. Boylece tek degisken etiketleyici
olur ve A/B karsilastirmasi temiz kalir. Ayni gecis `hint`'in adaylarin %64'unu
atayan maskesini de kaldirir (`maskedCandidateRate` 0,6404 -> 0,0000), yani
`cand_equity` hedefleri de tam kapsamli hale gelir.

**Sinir.** Iki kaldirac (perspektif ve maskeleme) ayni anda hareket eder.
Ikisini ayirmak icin yalnizca `dist` duzeltilmis bir kol gerekir.

### 108.17 Dosyalar

- `ml/gnubg_distill.py` -- `label_policy_positions` dagilim perspektifi.
- `ml/tests/test_gnubg_distill.py` -- perspektif testleri.
- `ml/artifacts/f850/relabel.py` -- vektorden geri kuran yeniden etiketleyici.
- `ml/artifacts/f850/merge.py` -- shard birlestirici ve tutarlilik kontrolleri.
- `ml/artifacts/f850/run_relabel.ps1`, `run_p6.ps1` -- surucu betikler.

### 108.18 Birlestirme birimleri: `offsets` aday, sayac pozisyon

`offsets` her pozisyonun `x` icindeki **aday** araligini tutar; `best`, `y`,
`dist` ise **pozisyon** basina bir satirdir. Shard birlestirirken iki sayac
birlikte yurutulmelidir: `total` (pozisyon) ve `cand_total` (aday). Ilk
`merge.py` surumu `offsets` tabanina `total`'i koydu ve iddia (`offsets[-1] ==
x.shape[0]`) ilk gercek kosuda yakaladi. Bu tur hatalar sessiz gecmez, cunku
`offsets` son elemani dogrudan `x` satir sayisina esit olmak zorundadir.

**Korpus butunlugu.** Birlestirme sonrasi `x` ve `offsets` eski korpusla
birebir ayni cikti (3681651 aday, 164370 pozisyon). Bu, yeniden etiketlemenin
pozisyonlari degistirmedigini, yalnizca etiketleri degistirdigini kanitlar --
A/B karsilastirmasinin gecerliligi buna dayanir.

**Etiket kaymasi nerede birikti.** En iyi hamle uyumu %93,73, `y` farki
ortalama mutlak 0,0040; buna karsilik `dist` satirlarinin %17,4'unde 0,15'ten
fazla degisti. Hata `y`'de degil dagilimda birikti, ki `--dist-weight 2.0`
bu terimi en agir kayip yapar.

**Dagilim tutarliligi.** `dist` satirlari 1,2e-07 icinde toplaniyor, negatif
yok, NaN yok (eskiden 3719 satir NaN'di) ve `dist @ [1,2,3,-1,-2,-3]` ile `y`
arasindaki ortalama mutlak fark 0,0006. Bu son esitlik, perspektif
duzeltmesinin dogrudan olcumudur: eski korpusta ayni fark 0,2830'du.

### 108.19 Dosyalar

- `ml/artifacts/f850/merge.py` -- `cand_total` tabani, tutarlilik iddialari.
- `ml/runs/f850/all_dagger3c_v2.npz` -- duzeltilmis korpus.
- `ml/runs/f850/all_dagger3c_v2_merge.json` -- birlestirme raporu.

### 108.20 valCe ile ER ayrismasi: agirlikli kayip terimleri

`--dist-weight 2.0` kaybin en agir terimidir (deger 1.0, listwise 0.5).
F8-50.1'de `dist` hedefi duzeltilince bu terim artik dogru bir hedefe
karsi olculuyor ve valCe 0,1206 -> 0,0240 dustu. Ama ayni kosuda
politika CE'si 1,0251 -> 1,1688 **kotulesti** ve oyun gucu her olcumde
geriledi.

Mekanizma: `loss = ce + 1.0*vloss + 0.5*vlist + 2.0*kl + rank*rloss`.
`kl` terimi `best_probs` (en iyi adayin 6 sinifli olasiligi) ile hedef
`dist` arasinda. Hedef dogru oldugunda bu terim cok daha keskin bir
kisit haline gelir; 2.0 agirligiyla kapasiteyi politika kafasindan
`dist` kafasina ceker. valCe bu yuzden duserken top1 ve ER duser.

Sonuc: valCe tek basina model secme kriteri degildir. Bir kosuda valCe
%80 iyilesirken ER %26 kotulesebilir. Kabul kriteri her zaman ER
(selfplay + in-sample + bearoff kontrol) olmalidir.

Ikinci karisiklik: F8-50.1 duzeltmesi maskelemeyi de kaldirdi. Eski
korpus adaylarin %64'unu maskeliyordu (NaN), yeni korpus hicbirini.
Yani listwise hedef 8 aday yerine ortalama 22,4 aday uzerinde. Politika
gerilemesinin hangi koldan geldigi tek kosuda ayrilamaz; F8-50.4
taramasi `--dist-weight` ile maskelemeyi ayri ayri degistirir.

### 108.21 Dosyalar

- `ml/artifacts/f850/run_sweep.ps1` -- F8-50.4 tarama surucusu.
- `ml/runs/f850/all_dagger3c_v2m.npz` -- v2 etiketler + v1 maske
  (gitignore'lu); maskeleme kolunu izole eder.

### 108.22 Maskeleme neden politika kafasini koruyor

`cand_equity` sutununda `nan` olan adaylar listwise hedeften dusuyor
(`_policy_loss`: `labelled = mb & ~torch.isnan(eq)`). Eski korpusta
adaylarin %64'u `nan` idi; F8-50.1 bunlari da 2-ply equity ile
etiketleyince maske orani 0'a indi ve listwise hedef 8 -> 22,4 adaya
cikti.

Olcum (60000 adim, ayni recete, tek degisken korpus):

| korpus | ceHard | valTop1 | valMSEBest |
|---|---|---|---|
| v2 (maskesiz) | 1,1779 | 0,7872 | 0,02565 |
| v2m (maskeli) | 1,0242 | 0,7933 | 0,02164 |

Mekanizma: gnubg `hint` **hareket filtresinden** gecmis bir aday listesi
dondurur. Listenin disindaki adaylar tam olarak filtrenin eledigi
adaylardir; 2-ply equity'leri gurultulu ve cogu zaman en iyi hamle
degildir. Siralama hedefine eklenince sinyali seyreltirler. Politika
kafasi icin dogru hedef **kuretilmis** aday kumesidir, tum yasal hamleler
degil.

`--dist-weight` bu resimde etkisiz: 2,0 / 0,5 / 0,0 icin valTop1 0,7872 /
0,7833 / 0,7866. Agirlik dusurmek yalnizca valCe ve valValueMse'yi
kotulestiriyor.

### 108.23 Dosyalar

- `ml/artifacts/f850/decompose.py` -- `ceHard` / `ceList` / `distKL` /
  `valMSEBest` / `valMSECand` / `listKL` / equity sapmasi / top1.
- `ml/artifacts/f850/run_p7.ps1` -- v2m korpusuyla P7.

### 108.24 P7: duzeltilmis `dist` perspektifinin olculen etkisi

`v2m` korpusu (duzeltilmis `dist` + korunmus maske) ile egitilen P7, P5
recetesinin birebir aynisi; tek degisken dist perspektifi. 500000 adim.

Terim ayristirmasi (1500 pozisyon, tohum 11, `v2m`):

| model | ceHard | distKL | valMSEBest | equity sapmasi |
|---|---|---|---|---|
| P5 | 1,0251 | 0,0225 | 0,03193 | +0,1358 |
| P6 | 1,1688 | 0,0127 | 0,02503 | +0,1075 |
| P7 | 1,0198 | 0,0114 | 0,02101 | +0,0925 |

Duzeltme tam olarak hedefledigi yerde kazandiriyor: `distKL` yariya
iniyor, equity sapmasi %32, `valMSEBest` %34 azaliyor. Politika kafasi P5
seviyesinde kaliyor (ceHard 1,0198 vs 1,0251) -- yani duzeltme politika
kafasina zarar vermiyor.

Oyun gucu ayni olcude hareket etmiyor. Selfplay ER (1000 vaka, 2-ply):
P4 0,005114 / P5 0,004183 / P6 0,005274 / P7 0,004593. Eslesmis
bootstrap: P7 - P5 = +0,000410, %95 GA [-0,000358, +0,001330]. P7, P6 ve
P4'ten anlamli iyi (P = 0,076 ve 0,048), P5'ten anlamli farkli degil.
Bearoff kontrolunde P7 en iyi: 0,001038 [0,000137, 0,002058] (P5 0,001442,
P6 0,001668).

**Mimari sonuc.** `dist` perspektifi hatasi gercek bir hataydi ve
duzeltildi; deger/dagilim kafalarinin dogrulugunu belirgin artiriyor.
Ama 0,13 ppg'lik oyun gucu aciginin kaynagi degil. Deger kafasi zaten
politika kafasindan kotu (`value` yolu 0,007839 vs `policy` 0,006224), yani
deger kafasini iyilestirmek oyun gucunu sinirlayan sey degil.

**Oturtma acigi.** In-sample ER 0,0035-0,0043, etiketler 2-ply. Etiketleri
tam taklit eden bir modelin in-sample ER'i ~0 olurdu. Model kendi
etiketlerini bile oturtamiyor; 2-ply tavanina 4 kat uzak. Bu, etiket
derinliginden once **kapasite/optimizasyon** sorununa isaret ediyor.

### 108.25 Dosyalar

- `ml/artifacts/f850/run_p7.ps1` -- P7 recetesi.
- `ml/artifacts/f850/decompose.py` -- terim ayristirmasi.
- `ml/artifacts/f849/insample_er.py` -- in-sample ER.

### 108.26 Hedef dagiliminin keskinligi ve politika sicakligi

F8-50.5'in "oturtma acigi" yorumu olcumle curutuldu. Bu bolum neden
curutuldugunu ve yerine gecen kaldiraci anlatir.

**Hedef yumusak, model degil.** `ml/artifacts/f850/sharpness.py` hedef
dagilimin kendi keskinligini olcuyor. `v2m` korpusunda 1500 pozisyon
(tohum 11), T=0,1: ortalama p(en iyi) 0,404, medyan 0,342, entropi 1,584,
en iyi - ikinci fark ortalamasi 0,0780 (medyan 0,0350). Modelin p(en iyi)
degeri P5 icin 0,4255, P7 icin 0,4264 -- hedefin **uzerinde**. Yani
in-sample ER'in sifira yakinsamamasi modelin kapasitesi degil, etiketlerin
kendi belirsizligi. "Oturtma acigi" diye bir sey yok.

**Sicaklik hedefi belirliyor.** `_policy_loss` hedef logitleri
`eq / policy_temperature` yapar. Tum P4-P7 kosulari 0,1 gecmisti; bu
deger hedefi oldugu gibi birakip yalnizca olcegi degistiriyordu. Ayni
receteyle T tarandi (60000 adim, `v2m`, `large`, higgins-value):

| T | top1 | ceHard | p(en iyi) | hedefe oran | selfplay ER |
|---|---|---|---|---|---|
| 0,10 | 0,8040 | 1,0242 | 0,4270 | 1,058 | 0,005297 |
| 0,05 | 0,8140 | 0,7776 | 0,5419 | 1,343 | **0,004410** |
| 0,03 | 0,8227 | 0,6306 | 0,6219 | 1,541 | 0,004810 |
| 0,02 | **0,8387** | **0,5359** | 0,6762 | 1,676 | 0,005363 |

`top1` monoton artiyor ama ER artmiyor. Eslesmis bootstrap: t05 - t10 =
-0,000887, %95 GA [-0,001887, -0,000024] -- **tek anlamli kazanc**.
t02 - t10 = +0,000066, GA sifiri kapsiyor.

**Neden T=0,02 ER'de geri dusuyor.** ER ortalamasi birkac buyuk vaka
tarafindan belirleniyor. Ust 10 aykiri vaka (|fark|'a gore) atilinca
t02 - t10 = -0,000814, GA [-0,001406, -0,000230] -- **anlamli iyi**.
Faz kirilimi: yaris -0,000473, bar -0,000080, temas **+0,000262**.
Keskinlestirme tipik vakayi duzeltiyor, temasta birkac felaket hatasi
uretiyor. Temas fazi en buyuk paya sahip (600/1000) oldugu icin ham ER'de
kazanc gorunmuyor.

**Mimari sonuc.** Politika kafasinin hedefi yumusak oldugu icin model
zaten hedefe doyuyordu; `top1`'i artirmanin yolu hedefi keskinlestirmek.
Ama keskinlestirmenin bir bedeli var: dagilim kuyrugu inceldikce tek bir
yanlis argmax daha pahaliya mal oluyor. T=0,05 bu dengeyi tutan nokta.

**Duzeltilen yanlis varsayim.** F8-50.5'te "model kendi etiketlerini bile
oturtamiyor, 2-ply tavanina 4 kat uzak" denmisti. Bu, in-sample ER'i
etiket tavaninin olcusu sanmaktan geliyordu. Etiketler 2-ply oldugu icin
tavan ER=0 degil, hedef dagilimin entropisidir. Ayni hata 3-ply
etiketlemeye gecisi de yanlis gerekceyle one aliyordu.

### 108.27 Dosyalar

- `ml/artifacts/f850/sharpness.py` -- hedef/model keskinlik teshisi.
- `ml/artifacts/f850/run_tsweep.ps1`, `run_tsweep2.ps1` -- sicaklik taramasi.
- `ml/artifacts/f850/run_tsweep_er.ps1`, `run_tsweep_er2.ps1` -- ER olcumu.
- `ml/artifacts/f850/paired_er.py`, `paired_er_trim.py` -- eslesmis bootstrap.
- `ml/artifacts/f850/er_trim.py`, `er_concentration.py`, `er_phase_diff.py`
  -- ER kaybinin yapisi.

### 108.28 F8-50.7 -- Aday kumesi tavani ve ER-ppg koprusu

Iki teshis araci, ikisi de GPU gerektirmez.

#### 108.28.1 `mask_recall.py` -- maske en iyi hamleyi atiyor mu

Egitim maskeli aday kumesi uzerinden, ER olcumu butun yasal afterstate'ler
uzerinden yapilir. Bu uyumsuzluk bir tavan yaratabilir. Arac, korpustaki
`best` alaninin (butun yasal adaylar uzerinde 2-ply argmax) maskeli olup
olmadigini ve maskesizlerin maksimumunun gercek en iyiye esit olup
olmadigini sayar.

```
python ml/artifacts/f850/mask_recall.py --corpus ml/runs/f850/all_dagger3c_v2m.npz
```

Cikti alanlari: `bestMasked`, `bestMaskedRate`, `bestNotEqualUnmaskedMax`,
`maskedBestSpread{Mean,Median,Max}`, `unmaskedPerPosition{Mean,Median}`,
`positionsWithOneUnmasked`, `verdict`.

`v2m` sonucu: `bestMasked` 1043 (%0,63), `bestNotEqualUnmaskedMax` 0,
`maskedBestSpreadMedian` 0,0. Maske en iyi hamleyi anlamli bicimde
atmiyor. `positionsWithOneUnmasked` 12040 (%7,32) -- bu pozisyonlar
politika kaybina sifir katki yapar.

#### 108.28.2 `er_ppg_bridge.py` -- ER ile ppg arasindaki muhasebe

`vs_gnubg.py` ciktisindaki `meanPlies` oyun basina toplam ply sayisidir;
oyuncu basina karar sayisi `meanPlies / 2`. ER bu kararlarin ortalamasi
oldugu icin beklenen ppg kaybi `ER * meanPlies / 2` olmalidir.

```
python ml/artifacts/f850/er_ppg_bridge.py --er er_P5_1000.json --ppg ppg_P5_2ply.json
```

Cikti: `erMean`, `meanPlies`, `decisionsPerPlayer`, `predictedPpgLoss`,
`observedPpgLoss`, `ratio`, `residualPpg`.

Sonuc: P5 oran 1,028 (0,1187 tahmin vs 0,1220 olcum), P4 oran 0,928
(0,1439 vs 0,1335). Iki modelde de %7-8 icinde. Yani ppg farki hamle
basina ER'in ta kendisidir; ayri bir mekanizma yoktur. Kalan sapma
beklenir: ER dengelenmis orneklemde olculur (`--bearoff-share 0,14`) ve
hatalarin birikmesini hesaba katmaz.

Turetilen hedef tablosu (2-ply'a karsi): -0,10 ppg icin ER 0,00356;
-0,05 icin 0,00178; -0,02 icin 0,00071; -0,01 icin 0,00036.

#### 108.28.3 Kapasite on kaniti

Eski taramalarda (`capacity30k_sweep`, `capacity100k_rd_sweep`) `xlarge`
(1024,1024,512) kollari zaten var. Farkli hakem (`eval`, 2-ply) ve farkli
korpus (`v2`, stride 3) ile olculdukleri icin dogrudan karsilastirilamaz,
ama yon bilgisi verirler: `xlarge` 100k'da ER 0,012500 vs `large` 0,012983
(exact 0,6700 vs 0,6533), 30k'da 0,017263 vs 0,018665 (exact 0,6500 vs
0,6367). Tutarli ama kucuk bir kazanc; tek basina 0,13 ppg'yi kapatmaz.

### 108.29 Dosyalar

- `ml/artifacts/f850/mask_recall.py` -- maske en iyi hamleyi atiyor mu.
- `ml/artifacts/f850/er_ppg_bridge.py` -- ER ile ppg arasindaki muhasebe.
- `ml/artifacts/f850/run_p8.ps1` -- P8 recetesi ve olcum zinciri.
- `ml/artifacts/f850/run_capacity.ps1` -- F8-50.8 `xlarge` vs `medium`.

### 108.30. Siralama kaybi -- hedef secimi (`rank_target`)

`train_policy_head` uc kayip terimi tasir: politika (yumusak KL), deger ve
ikili siralama. Siralama terimi en iyi adayin skorunu her diger adaydan
yuksek tutmayi hedefler:

```
rloss = mean_j softplus(-(rank[best] - rank[j]))     (j != best, j maskesiz)
```

#### 108.30.1 Iki skor, tek ihrac

Model iki ayri skaler uretir:

| Cikti | Kaynak | ONNX'te var mi | Kullanim |
|---|---|---|---|
| `policy_logit` | `model.policy_head` | **evet** | argmax / hamle secimi |
| `rank` | `model.rank_head` | **hayir** | yalnizca egitim |

`export_onnx.py` `rank_head.*` agirliklarini state dict'ten siler; sozlesme
`probs` + `policy_logit` ile sinirlidir. Bu yuzden siralama terimini
`rank_head` uzerine uygulamak, olculen metrigi (ER = `policy_logit` argmax
dogrulugu) **dogrudan** degistirmez.

#### 108.30.2 `rank_target` sozlesmesi

| Deger | Uygulanan tensor | `rank_head` kurulur mu |
|---|---|---|
| `policy` (varsayilan) | `out[1]` = `policy_logit` | hayir |
| `head` (eski) | `out[2]` = `rank_head` | evet |

`policy` hedefinde `logits` zaten `masked_fill(~mb, -1e9)` ile maskelenmis
oldugu icin maskeli adaylar siralama terimine **otomatik** girmez; ayrica
`neg_mask` ile `best` dislanir. Iki hedef de ayni `softplus` bicimini kullanir,
yani gecis kayipsizdir.

`rank_weight = 0` iken blok hic calismaz; mevcut butun receteler icin sayisal
davranis birebir korunur.

#### 108.30.3 Gradyan yonlendirmesi (dogrulama)

Sekiz pozisyon, alti aday, tek geri yayilim:

| `rank_target` | `rloss` | `policy_head` gradyani | `rank_head` gradyani |
|---|---|---|---|
| `policy` | 0,6919 | 0,567673 | yok (kafa kurulmadi) |
| `head` | 0,6959 | yok | 0,600686 |

Beklenen ayrim: her hedef yalnizca kendi kafasini egitir.

### 108.31 Dosyalar

- `ml/gnubg_distill.py` -- `rank_target` parametresi ve `--rank-target` bayragi.
- `ml/phase_experts.py` -- sarmalayici gecisi.
- `ml/export_onnx.py` -- `rank_head` atma davranisi (degismedi; gerekce).

### 108.32 Sicaklik, keskinlik ve ER iliskisi

P8 (T=0,05) ile P5 (T=0,1) ayni mimari, ayni veri, ayni adim sayisi; tek
degisken `policy_temperature`. Sonuc, sicakligin **ne yaptigini** netlestiriyor.

#### 108.32.1 Sicaklik etiket dagilimini yumusatir, argmax'i degistirmez

`policy_temperature` hedef dagilimi `softmax(equity / T)` ile uretir. T
kuculdukce hedef **keskinlesir**; T=0,05'te hedef dagilim T=0,1'e gore daha
fazla kutupsaldir. Ancak `best` aday (argmax) her iki T'de de aynidir, cunku
siralama degismez. Yani sicaklik **yalnizca** ogrenilen olasilik olcegini
etkiler, hedefin isaret ettigi adayi degil.

#### 108.32.2 Olculen etki

| Olcu | P5 (T=0,1) | P8 (T=0,05) | Yon |
|---|---|---|---|
| `trainCe` | 0,114892 | 0,089796 | P8 iyi |
| `bestValCe` | 0,120590 | 0,104442 | P8 iyi |
| `valValueMse` | 0,030144 | 0,019457 | P8 iyi |
| `valTop1` | 0,824846 | 0,810428 | P5 iyi |
| in-sample ER | 0,003509 | 0,003985 | P5 iyi |
| `selfplay_shift er` | 0,004183 | 0,003906 | P8 iyi |
| esli bootstrap | -- | -0,000277 [-0,000960, +0,000485] | anlamsiz |

Iki olcu ailesi **zit yon** gosteriyor: etikete uyum (top1, in-sample ER) P5'i
seciyor, gorulmemis vakada equity hatasi (ER) P8'i seciyor. Fark anlamli
olmadigi icin ikisi de "kazandi" sayilamaz.

#### 108.32.3 Keskinlik olcusu

`sharpness.py` modelin `p(best)` degerini hedefin `p(best)` degeriyle
karsilastiriyor (1500 pozisyon, seed 11):

| Model | p(best) | argmax | hedefe oran |
|---|---|---|---|
| P8 | 0,5472 | 0,8161 | 1,356 |
| P5 | 0,4255 | 0,7866 | 1,054 |
| hedef | 0,4035 | -- | 1,000 |

P8 hedefin keskinligini %36 asiyor. Yani T=0,05 hedefi keskinlestirdigi
halde model **daha da** keskinlesiyor -- sicaklik hedefi modelin onune
gecirmedi. Bu, F8-50.6'nin "model hedefin keskinligini asiyor" bulgusunun
sicaklik ekseninde bagimsiz teyidi.

#### 108.32.4 Olcum arac sozlesmeleri

Iki aracin girdi sozlesmesi recetelerde yanlis kullanildi ve sessizce
basarisiz oldu:

| Arac | Dogru girdi | Yanlis kullanim | Hata |
|---|---|---|---|
| `sharpness.py` | `--model AD=checkpoint.pt` | `model.onnx` | `UnpicklingError: invalid load key` |
| `insample_er.py` | `--models A.onnx B.onnx` | ciplak konumsal | `unrecognized arguments` |

`sharpness.py` `torch.load` kullandigi icin **checkpoint** ister; ONNX
yukleyicisi ayri bir yol. `insample_er.py` ise ONNX scorer kullanir ve
modelleri `--models` ile alir.

### 108.33 Dosyalar

- `ml/artifacts/f850/run_p8.ps1` -- iki arac cagrisi duzeltildi.
- `ml/artifacts/f850/sharpness.py` -- keskinlik olcusu (degismedi).
- `ml/artifacts/f849/insample_er.py` -- in-sample ER (degismedi).

### 108.34 Ezberleme testi -- kapasite mi, optimizasyon mu

In-sample ER'in etiket tavaninin 135 kati olmasi iki seyle aciklanabilir:
mimari hedefi temsil edemiyor (kapasite), ya da egitim hedefi bulamiyor
(optimizasyon). Ikisini ayiran tek temiz deney, modeli **kucuk** bir kumede
ezberletmektir: kapasite yetersizse kucuk kumede bile taban olur.

#### 108.34.1 Protokol

| Alan | P8 | mem |
|---|---|---|
| Pozisyon | 164370 | **5000** |
| Adim | 500000 | 40000 |
| Gecis (epoch) | 97 | **256** |
| `valFraction` | 0,1 | **0,0** |
| Diger her sey | ayni (T=0,05, `large`, ayni deger terimleri) | ayni |

`valFraction = 0,0` guvenli: `n_val = int(round(n * val_fraction)) if
val_fraction > 0 else 0`, ve `val_idx` `None` oluyor; `bestValCe`/`valTop1`
`None` donuyor.

#### 108.34.2 Sonuc

| Olcu | P8 | mem | Oran |
|---|---|---|---|
| `trainCe` | 0,089796 | 0,014637 | 6,1x |
| `top1` | 0,828368 | 0,967600 | -- |
| `trainValueMse` | 0,019126 | 0,007114 | 2,7x |
| in-sample ER | 0,003985 | **0,000296** | 13,5x |
| exact | 0,7975 | 0,9016 | -- |
| gorulmemis ER | 0,003906 | 0,027099 | -- |

#### 108.34.3 Yorum

`large` (642567 parametre) 5000 pozisyonu ER 0,000296'ya oturtuyor. Yani
**mimari ve kayip hedefi temsil edebiliyor**; kayip hedefle yapisal olarak
uyumsuz degil. "Kaybi yeniden tasarla" kaldirac elendi.

Kalan acik, ayni kapasiteye 33 kat daha fazla pozisyon sigdirilmasidir. Bu
**veri/optimizasyon** sorusudur. Iki somut alt-sonuc:

- **Kapasite** hala bir kaldirac olabilir, ama gerekce "mimari ifade edemiyor"
  degil, "pozisyon basina kapasite dusuk" olur. F8-50.8 (`xlarge`) bunu olcer.
- **Daha uzun egitim** dogrudan gerekceli: P8'in `valCe`'si 500000 adimda
  hala dusuyordu (son 100000 adimda %1,8). Butce tuketilmemis.

#### 108.34.4 Ezberleme testinin siniri

Test "kapasite 5000 pozisyona yeter" der, "164370 pozisyona yeter" demez.
Kesin cevap icin pozisyon sayisi merdiveni gerekir (5000 / 20000 / 50000 /
164370, ayni gecis sayisinda). Bu yapilmadi; asagidaki karar bu sinirla
verildi.

### 108.35 Dosyalar

- `ml/artifacts/f850/subset_corpus.py` -- `--corpus --limit --out`; `x` ve
  `cand_equity`'yi offset'lere gore dilimler, `offsets`'i yeniden kurar.
- `ml/artifacts/f850/run_memorize.ps1` -- recete.

### 108.36 gnubg-cli'nin derinlik sozlesmesi

Etiket derinligi (`plies`) tum egitim hedeflerinin bilgi tavanini belirler.
Aracin bu eksende ne verebildigini kesin olarak bilmek gerekiyor.

#### 108.36.1 `eval` protokolu: en fazla 2-ply

`GnubgSession.eval_position(board, turn)` `(table, raw)` doner; `table`
`{"static": ..., "1": ..., "2": ...}` seklindedir. `set evaluation
chequerplay evaluation plies N` ayari N = 2, 3, 4 icin **ayni** uc anahtari
veriyor:

| Istenen `plies` | Anahtarlar | Deger |
|---|---|---|
| 2 | `1`, `2`, `static` | 0,019 / 0,017 / 0,02 |
| 3 | `1`, `2`, `static` | 0,019 / 0,017 / 0,02 |
| 4 | `1`, `2`, `static` | 0,019 / 0,017 / 0,02 |

`_equity_at(table, plies)` istenen anahtar yoksa **artik sessizce dusmuyor**;
`ValueError` atiyor (F6-32'de duzeltildi). Bu yuzden `relabel.py --plies 3`
gurultulu bir yanlis etiket uretmek yerine acikca duruyor.

#### 108.36.2 `hint` protokolu: her zaman 0-ply

`gnubg-cli`'de `hint` komutu `set evaluation ... plies` ayarindan
**bagimsiz** olarak 0-ply calisiyor. Bu yuzden `hint` daha derin bir hakem
olarak kullanilamaz; yalnizca bilgi amacli `gnubgHintMove`/`gnubgHintEquity`
alanlarina yaziliyor.

#### 108.36.3 Sonuc

3-ply veya daha derin etiket **bu arac zinciriyle uretilemez**. Derinlik
ekseninde ilerlemek icin farkli bir hakem gerekir (gnubg'nin Python
API'si/`gnubg-nn` dogrudan cagrisi veya baska bir motor). Bu, Faz 8'in
kapsami disinda bir altyapi isi.

Pratik sonuc: egitim hedefleri 2-ply'da sabit. Iyilestirme **sadakat**
(modelin mevcut etiketlere ne kadar yaklastigi) ve **kapsama** (kac adayin
etiketi var) eksenlerinde aranmali.

### 108.37 Aday kapsama -- `cand_equity` maskesi

#### 108.37.1 Olcum

`all_dagger3c_v2m.npz`:

| Olcu | Deger |
|---|---|
| Toplam aday | 3681651 |
| NaN `cand_equity` | 2357833 |
| `maskedCandidateRate` | **0,6404** |
| Pozisyon basina aday | 22,40 |

#### 108.37.2 Etkisi

Deger kafasi ve listwise terim, hedefi NaN olan adaylar icin **gradyan
uretemez**. ER ise argmax'i **tum** adaylar uzerinden alir. Yani model,
vakalarin buyuk bolumunde siralanmasi gereken adaylarin cogu icin hicbir
sinyal gormuyor; onlari yalnizca deger kafasinin genellemesiyle
siralayabiliyor.

`distWeight = 2,0` ve `valueListwiseWeight = 0,5` ile bu, toplam kaybin
buyuk bir bolumunu kor birakiyor.

#### 108.37.3 Kaynagi

Maske etiketleyicinin dogal siniri **degil**. `relabel.py` ayni korpusu
`eval_afterstates(boards, -1, dists=False)` ile tum adaylar icin etiketliyor
ve 20 pozisyonluk duman testinde `maskedCandidateRate = 0,0` veriyor. Maske,
eski etiketleme yolunun artefakti; `v2m` korpusu bilerek "v2 etiket + v1
aday maskesi" olarak birlesitirilmis (`meta.note`).

#### 108.37.4 Cozum

`run_relabel.ps1 -Plies 2` ile korpusu maskesiz yeniden etiketle. Maliyet
~0,44 s/pozisyon; 12 shard ile ~1,7 saat. Yeni korpus `all_dagger3c_v3.npz`
olarak birlestirilecek.

### 108.38 Dosyalar

- `ml/gnubg_er.py` -- `_equity_at` derinlik dogrulamasi (F6-32).
- `ml/artifacts/f850/relabel.py` -- maskesiz etiketleyici.
- `ml/artifacts/f850/run_relabel.ps1` -- paralel shard surucusu.

### 108.39 Maskesiz korpus (v3) ve kontrollu deney

#### 108.39.1 Uretim

`run_relabel.ps1 -Shards 12 -Plies 2 -Corpus all_dagger3c_v2m.npz -OutDir
shards_v3` -> `merge.py --shards-dir shards_v3 --out all_dagger3c_v3.npz`.
12 shard x 13698 pozisyon (son shard 13692), toplam **164370 pozisyon**,
**0 atlanan**, **0 maskeli**.

#### 108.39.2 Aday sayisi degismedi

| Olcu | v2m | v3 |
|---|---|---|
| Aday | 3681651 | 3681651 |
| Pozisyon basina | 22,3986 | 22,3986 |
| `maskedCandidateRate` | 0,640428 | 0,0 |

Aday sayisinin birebir ayni olmasi, etiketleyicinin **her** adayi etiketledigini
ve hicbir sey elemedigini kanitliyor. `relabel.py` `eval_afterstates(boards,
-1, dists=False)` ile tum adaylari tek partide etiketliyor; `dists=True`
yalnizca `best` icin ikinci gecis.

#### 108.39.3 Kontrollu deney dogrulamasi

`verify_v3.py` iki korpusu karsilastirdi:

| Kontrol | Sonuc |
|---|---|
| `x` birebir ayni | evet |
| `y` farki (ort/max) | 0,0 / 0,0 |
| `best` uyusma | %100 (164370/164370) |
| Eski etiketlerin tekrar etiketi (1323818) | meanAbsDiff 0,0 |
| Yeni etiketlenen (2357833) | 0 NaN, ort -0,32891, [-3,0, 2,156] |
| `dist` perspektifi | `mover` |

Eski etiketlerin birebir ayni cikmasi etiketleyicinin **deterministik**
oldugunu gosteriyor; v2 ile v3 arasindaki tek fark maske. Yeni etiketlenen
adaylarin ortalamasinin **-0,32891** olmasi da beklenen: bunlar `best`'ten
daha kotu adaylar, yani maskenin sakladigi kaybeden sinyali.

#### 108.39.4 Gradyan etkisi

`_policy_loss` (`gnubg_distill.py:1271`):

```
labelled = mb & ~torch.isnan(eq)
target_logits = torch.where(labelled, eq / policy_temperature, -1e9)
```

NaN adaylar deger, listwise ve policy terimlerinin hepsinde **sifir gradyan**
uretiyordu. ER ise argmax'i tum adaylar uzerinden aliyor. Maske kalkinca
gradyan alan aday sayisi 1323818 -> 3681651 (**2,78x**).

`_batch_tensors` (`gnubg_distill.py:1248`) pozisyon basina dongu yapiyor,
aday basina degil; bu yuzden maske kaldirilinca egitim **yavaslamiyor**,
yalnizca ayni pozisyonda daha fazla aday tensore giriyor.

#### 108.39.5 Olcum zemini

`run_v3.ps1` icindeki `decompose.py`, `sharpness.py` ve `insample_er.py`
**v3** korpusunu kullaniyor, yani P9 ve P8 ayni zeminde olculuyor. P8'in
onceki `decompose_P8.json` / `sharpness_P8.json` degerleri `v2m` uzerindeydi;
bu yuzden yeni degerlerle **dogrudan karsilastirilmamali** -- P8'in v3
uzerindeki taze degerleri ayni kosuda uretiliyor.

### 108.40 Dosyalar

- `ml/artifacts/f850/verify_v3.py` -- korpus karsilastirma araci.
- `ml/artifacts/f850/run_v3.ps1` -- F8-50.13 zinciri.
- `ml/artifacts/f850/merge.py` -- shard birlestirici (aday birimi ofsetler).

### 108.41 Maske kaldirma: CE ile ER'nin ayrismasi

#### 108.41.1 Olcum

P9 (maskesiz, `maskedCandidateRate = 0,0`) recetesi P8 ile birebir ayni.
Sonuclar:

| Olcu | P8 | P9 |
|---|---|---|
| `trainCe` | 0,089796 | 0,037985 |
| `bestValCe` | 0,104442 | 0,048356 |
| `valTop1` | 0,810428 | 0,805013 |
| ER | 0,003906 | 0,004072 |
| `exactMatchRate` | 0,754 | 0,737 |
| `ceHard` | 0,759021 | 0,826417 |
| `ceList` | 0,290106 | 0,219624 |
| `valMSEBest` | 0,020768 | 0,024581 |
| `listKL` | 0,082171 | 0,075607 |
| `top1ProbMean` | 0,539024 | 0,522812 |
| in-sample ER | 0,004102 | 0,004015 |

Esli bootstrap: ortalama **+0,000166**, GA [-0,000662, +0,000926],
64/97/839, **anlamli degil**.

#### 108.41.2 Ayrisma

Iki metrik ailesi **ters yonde** hareket etti:

* **Dagilim ailesi** (`trainCe`, `bestValCe`, `ceList`, `listKL`) -- P9
  belirgin sekilde daha iyi. Model tum adaylar icin hedef gordugu icin
  olasilik dagilimini daha dogru kestiriyor.
* **Karar ailesi** (`valTop1`, `ceHard`, `valMSEBest`, ER, `exactMatchRate`)
  -- P9 hafifce **daha kotu**.

Yani maske kaldirma modelin **kalibrasyonunu** duzeltiyor, **kararini**
degil. Bu, "daha fazla etiket = daha iyi argmax" varsayimini curutuyor.

#### 108.41.3 Genelleme acigi yok

`insample_er.py` (v3, 2000 pozisyon): P9 in-sample ER **0,004015**, gercek ER
**0,004072**. Fark 0,000057 -- yani model **egitim verisinde de ayni hatayi
yapiyor**. Ezberlemiyor, yetersiz oturuyor. F8-50.10'un (kapasite duvari
degil) bulgusu bagimsiz olarak dogrulandi.

#### 108.41.4 Keskinlik aciklamiyor

`sharpness.py` (v3, 1392 pozisyon): P9 `ratioToTarget` **1,362498**, P8
**1,404749** (hedef 1,0). P9 hedefe daha yakin ama `argmaxMatch` daha dusuk
(0,814655 vs 0,816092). Keskinlik de ER'in aciklamasi degil.

#### 108.41.5 Kalan mekanizma: yakin esitlikler

Hedef dagilimin `gapMedian` degeri **0,035** -- vakalarin yarisinda en iyi iki
hamle arasindaki fark 0,035 ppg'den kucuk. Yumusak KL (T=0,05) bu esitlikte
yanlis siralamayi `exp(0,035/0,05) = 2,0` kat fark olarak gorur ve KL'de kucuk
bir terim olarak cezalandirir. ER ise **argmax dogrulugu**: tam olarak bu
esitliklerde karar verir.

Sonuc: egitim hedefi (yumusak KL) ile olculen metrik (argmax) arasinda
yapisal bir uyumsuzluk var. Ikili siralama terimi (`--rank-weight`,
`--rank-target policy`) bunu dogrudan hedefler.

### 108.42 Dosyalar

- `ml/artifacts/f850/run_rank2.ps1` -- F8-50.14: P9'dan isinma baslangici,
  `rw0` (kontrol) ve `rw1` (siralama) kollari, 100 bin adim, lr 0,0005.
- `ml/phase_experts.py` -- `--warm-start` agirliklari `strict=False` yukler;
  optimizer ve adim sayaci sifirdan baslar (fine-tune).

### 108.43 Dort kaldirac, ER'de kilitlenme

#### 108.43.1 F8-50.14 kollari

P9'dan `--warm-start` (agirliklar `strict=False`, optimizer ve adim sayaci
sifirdan), 100 bin adim, lr 0,0005, v3 korpusu.

| Olcu | P9 | rw0 | rw1 |
|---|---|---|---|
| `bestValCe` | 0,048356 | 0,047550 | 0,057033 |
| `valTop1` | 0,805013 | 0,805074 | 0,819675 |
| ER | 0,004072 | 0,004149 | 0,004281 |
| `exactMatchRate` | 0,737 | 0,736 | 0,755 |

Esli bootstrap uc karsilastirmada da **anlamli degil**.

#### 108.43.2 Siralama terimi ne yapti

`--rank-weight 1 --rank-target policy` terimi `policy_logit` uzerine ikili
siralama uyguluyor. Etkisi:

* `valTop1` +1,47 pp, `top1` +2,72 pp, `exactMatchRate` +1,8 pp -- **ilk kez**
  karar metrikleri belirgin oynadi.
* Ama ER **kottulasti** ve hata yapisi degisti:

| Model | Hata sayisi | Hata ortalamasi | max |
|---|---|---|---|
| rw0 | 225 | 0,018440 | 0,138 |
| rw1 | **203** | **0,021089** | **0,260** |

Terim modeli keskinlestiriyor: daha az hata, ama hata yaptiginda daha buyuk.
Net ER hafifce kotu. `valTop1`'in ER vekili olmadigi bir kez daha goruldu.

#### 108.43.3 Kilitlenme

Dort bagimsiz kaldirac denendi, dordu de ER'yi anlamli oynatmadi:

| Kaldirac | Deney | Oynattigi metrik |
|---|---|---|
| T=0,05 | F8-50.7 | CE, keskinlik |
| Aday maskesi | F8-50.13 | CE (2,16x), kalibrasyon |
| +100K adim | F8-50.14 rw0 | valCe |
| Ikili siralama | F8-50.14 rw1 | top1, exactMatch |

ER ~0,0040'da kilitli. Her kaldirac baska bir metrigi oynatiyor; ER
oynamyor.

#### 108.43.4 Underfitting tablosu

In-sample ER 0,004015 ~ gercek ER 0,004072 (F8-50.13). Model **egitim
verisini bile** 0,0040'in altina indiremiyor. Ezberleme testi (F8-50.10)
kapasitenin 5000 pozisyon icin yeterli oldugunu gosterdi, ama tam korpusta
oran:

    642567 parametre / 164370 pozisyon = 3,9 parametre/pozisyon

Ezberleme testinde bu oran 128 idi. Yani "kapasite duvari degil" sonucu
**kucuk kume icin** dogru; tam korpus icin kapasite hala sinanmadi.

`run_capacity.ps1` (F8-50.8) `xlarge` (1024,1024,512) vs `medium`
(256,256,128) kollarini v3 korpusunda kosacak sekilde guncellenecek.

### 108.44 Dosyalar

- `ml/artifacts/f850/run_rank2.ps1` -- F8-50.14 (isinma baslangici + iki kol).
- `ml/artifacts/f850/run_capacity.ps1` -- F8-50.8 (v3'e cevrilecek).

### 108.45 Kapasite sinamasi: `xlarge` vs `medium`

#### 108.45.1 Kurulum

`run_capacity.ps1` v3 korpusuna cevrildi, 120K adim, iki kol:

| Kol | Profil | Parametre | P9'a oran |
|---|---|---|---|
| `xl` | `xlarge` (1024,1024,512) | 1.805.319 | 2,8x |
| `md` | `medium` (256,256,128) | 156.423 | 0,24x |

#### 108.45.2 Sonuclar

| Olcu | P9 | `xl` | `md` |
|---|---|---|---|
| `trainCe` | 0,037985 | 0,040376 | 0,042668 |
| `bestValCe` | 0,048356 | 0,051161 | 0,053029 |
| `valTop1` | 0,805013 | 0,800937 | 0,801180 |
| ER | 0,004072 | 0,003961 | 0,004635 |
| in-sample ER | 0,004015 | 0,004342 | 0,004140 |

Esli bootstrap: `xl` vs P9 -0,000111 [-0,000718, +0,000486]; `md` vs P9
+0,000563 [-0,000113, +0,001265]. Ikisi de **anlamli degil**.

#### 108.45.3 Kapasite duvari yok

In-sample ER `xl` 0,004342 > `md` 0,004140. 11,5 kat daha buyuk model
**egitim verisini daha iyi oturtmuyor**. Underfitting bir kapasite eksigi
degil; F8-50.10'un ezberleme testi sonucu tam korpusa tasindi.

`xl`'in `trainCe`'si `md`'den dusuk (0,040376 vs 0,042668): buyuk model
**dagilimi** daha iyi oturtuyor, **argmax**'i degil. CE/ER ayrismasi
(108.41.3) burada da gecerli.

#### 108.45.4 Bes kaldirac, ER kilitli

| Kaldirac | Deney | ER |
|---|---|---|
| T=0,05 | F8-50.7 | anlamli degil |
| Aday maskesi | F8-50.13 | anlamli degil |
| +100K adim | F8-50.14 rw0 | anlamli degil |
| Ikili siralama | F8-50.14 rw1 | anlamli degil |
| Kapasite (2,8x) | F8-50.8 | anlamli degil |

En iyi ER hala P8'in 0,003906'si. Kalan tek yapisal fark: hedef
`gapMedian` = 0,035 -- yakin esitliklerde yumusak KL argmax'i optimize
etmiyor (108.41.4).

### 108.46 Dosyalar

- `ml/artifacts/f850/run_capacity.ps1` -- v3 korpusu, 120K adim, esli
  bootstrap + in-sample ER.


### 108.47 F8-50.17 -- Topluluk ER'yi ilk kez dusurdu

#### 108.47.1 Hata bagimsizligi

Bes modelin (P8, P9, rw1, xl, md) ayni 1000 vakadaki hata kumeleri
karsilastirildi. Hata sayilari 197/223/203/229/242; ikili ortusme ~%60-70.
Oracle (vaka basina en iyi model) ER = 0,001815 -- 0,0040'in yarisindan az.
Modeller farkli hatalar yapiyor.

#### 108.47.2 Topluluk kurali

`policy_logit` ortalamasi, aday basina, argmax. Softmax monoton oldugu icin
ortalama olasilik siralamasinin argmax'i ile ayni. Uygulanabilir kural.

#### 108.47.3 Sonuc

| Model | ER | exactMatch |
|---|---|---|
| P8 | 0,003906 | 0,754 |
| P9 | 0,004072 | 0,737 |
| rw1 | 0,004281 | 0,755 |
| xl | 0,003961 | 0,728 |
| md | 0,004635 | 0,718 |
| TOPLULUK | 0,003688 | 0,753 |
| oracle | 0,001815 | -- |

Esli bootstrap topluluk vs P8: -0,000218 [-0,000920, +0,000393], 50/52/898,
anlamli degil.

#### 108.47.4 ER bir kuyruk metrigi

P9'un 1000 vakasinda ilk 10 vaka toplam ER'nin %22,5'i, ilk 20 %36,1'i,
ilk 50 %62,7'si. ER ortalamayi degil kuyrugu olcer. Bes kaldirac da
ortalamayi (CE/top1/exactMatch) optimize etti.

### 108.48 Dosyalar

- `ml/artifacts/f850/ensemble_er.py`
- `ml/artifacts/f850/ensemble_to_er.py`


### 108.49 F8-50.18 -- Statik degerlendirme tavani ve olcum gucu

#### 108.49.1 gnubg 0-ply tavani

Ayni 1000 vaka, eslesmis, 2-ply referans:

| Secim | ER | tam isabet |
|---|---|---|
| gnubg 0-ply (statik) | 0,003251 | 0,7790 |
| gnubg 1-ply | 0,002046 | 0,8190 |
| gnubg 2-ply | 0,000000 | 1,0000 |
| P8 | 0,003906 | 0,7540 |

Esli bootstrap gnubg0 vs P8: -0,000655 [-0,001629, +0,000235], anlamli degil.

#### 108.49.2 Olcum gucu

Esli farklarin sd'si ~0,015; n=1000 icin MDE ~0,0013. 0,0002'lik bir etki
icin ~45 000 vaka gerekir. Bes kaldiracin urettigi 0,0001-0,0007'lik etkiler
esigin altinda -- "anlamli degil" etkisizlik kaniti degil.

#### 108.49.3 Yorum

Model, gnubg'nin statik (0-ply) degerlendirmesini bile gecmemis durumda.
0-ply -> 1-ply gecisi ER'yi -%37 dusuruyor; ayni kazanci statik bir modelden
beklemek yerine cikarimda ileri bakis (arama) gerekir.

### 108.50 Dosyalar

- `ml/artifacts/f850/ply_ceiling.py`
- `ml/artifacts/f850/er_power.py`


### 108.51 F8-50.19 -- 6811 vaka olcum gucu

`er_power.py` tek gnubg gecisinde gnubg0, gnubg1, bes model, topluluk ve
oracle'i ayni 6811 vaka uzerinde hesaplar. `er_power_report.py` esli
bootstrap tablosunu uretir (numpy varsa hizli).

#### 108.51.1 Sonuc

| Secim | ER | tam isabet |
|---|---|---|
| gnubg 1-ply | 0,001835 | 0,8300 |
| gnubg 0-ply | 0,002708 | 0,8093 |
| topluluk | 0,003639 | 0,7762 |
| rw1 | 0,003974 | 0,7701 |
| P8 | 0,004010 | 0,7683 |
| P9 | 0,004027 | 0,7508 |
| xl | 0,004429 | 0,7482 |
| md | 0,004634 | 0,7419 |
| oracle | 0,001778 | -- |

Anlamli esli farklar: gnubg0 - P8 = -0,001302; gnubg1 - P8 = -0,002176;
gnubg1 - gnubg0 = -0,000873; topluluk - P8 = -0,000372; xl - P8 = +0,000418;
md - P8 = +0,000623. Farksiz: rw1, P9.

#### 108.51.2 Yorum

Model gnubg'nin **statik** degerlendirmesinin altinda. Topluluk tek anlamli
kazanan kaldirac ama oracle aciginin yalnizca %16,6'sini kapatiyor ve
vakalarin %90,3'unde P8 ile ayni hamleyi seciyor.

Ply merdiveni faza bagli: temasta ve barda 1-ply kazaniyor, yarista
kaybediyor (gnubg1 0,000328 vs gnubg0 0,000312).

#### 108.51.3 Siradaki kaldirac

Arama derinligi etiketli deger kafasi (F8-36, PHASES 90.7): deger kafasi
`eq[a]`'yi tahmin ettigi icin 0-ply argmax dogru tahminci; 1-ply arama
`V1(a) = -E[max_o V_o(o)]` hesaplar ve bunun icin ayri bir hedef gerekir.

### 108.52 Dosyalar

- `ml/artifacts/f850/er_power_report.py`


### 108.53 F8-50.20 -- dagilim kirilganligi

Ayni P8, ayni 2-ply referansi, iki vaka kumesi:

| Vaka kumesi | n | P8 | gnubg0 | gnubg1 | P8 - gnubg0 | P8 - gnubg1 |
|---|---|---|---|---|---|---|
| `reference_corpus_v3` | 1000 | 0,005549 | 0,006912 | 0,007305 | -0,001363 berabere | -0,001756 anlamli |
| `selfplay_big` | 6811 | 0,004010 | 0,002708 | 0,001835 | +0,001302 anlamli | +0,002176 anlamli |

Isaret tersine donuyor. Referans korpusu egitim dagilimina yakin; `selfplay_big`
modelin kendi oyunundan. Model kendi dagiliminda gnubg 0-ply'ye kaybediyor.

Faz kirilimi (referans korpusu): P8 bar 0,004628 vs gnubg0 0,008100;
contact 0,006892 vs 0,007903; race 0,001713 vs 0,000967. Yaris tek
kaybedilen faz.

#### 108.53.1 Sonuc

Zayiflik kapsam (coverage), kapasite degil: xl ve md ayni veriyle daha
kotu. Cozum DAgger turu 4 -- P8 self-play ve P8-vs-gnubg konumlari,
gnubg 2-ply etiket, korpusa ekle, yeniden egit. Yaris payi da artirilmali.

Arama derinligi etiketli deger kafasi (108.51.3) geri cekildi: gnubg1'in
kazanci (0,000873) dagilim acigindan (0,001302) kucuk.

### 108.54 Dosyalar

- `ml/runs/f850/value_diag_P8_refv3_pc.json` (gitignore)

### 108.55 F8-50.21 -- onbellekli ER olcumu ve DAgger turu 4

#### 108.55.1 ER olcumunun ikiye ayrilmasi

`er_power.py` tek geciste hem gnubg 0/1-ply secimlerini hem modelleri hem
toplulugu hesapliyordu; gnubg 2-ply referansi her kosuda yeniden uretiliyor
(~2 saat / 6811 vaka). Modeller ise saniyeler suruyor. Bu yuzden referans
uretimi ile model olcumu ayrildi:

- `er_ref_cache.py` -- `_balanced_sample` + `split_cases` ile ayni vaka
  kumesini kurar, `GnubgSession.eval_afterstates` ile her vakanin 2-ply
  equity vektorunu `ref` alanina yazar. Cikti: `caseCount`, `cases[]`
  (`name`, `phase`, `ref`).
- `er_score.py` -- ayni vaka kumesini yeniden kurar (sayi uyusmazsa hata
  verir), `OnnxScorer.logits` ile modelleri ve toplulugu puanlar, ciktiyi
  `er_power.py` semasinda (`keys`, `summary`, `oracle`, `perCase`) yazar.
  `er_power_report.py` dogrudan uygulanabilir.

Onbellek `limit`/`seed`/`referencePlies` alanlarini tasir; `er_score.py`
bunlari okuyup ayni orneklemeyi tekrar uretir. Boylece vaka sirasi
degismez ve `perCase` eslesmis kalir.

#### 108.55.2 DAgger turu 4'un iki etiketleme gecisi

`label-policy` equity'yi gnubg `hint`'ten okur; `hint` yalnizca kendi
gordugu hamleler icin deger dondurur, bu yuzden adaylarin %63,5'i `nan`
kalir. `relabel.py` ise `eval_afterstates` ile **tum** adaylari etiketler
(`maskedCandidateRate = 0,0`) ve dagilimi `-turn` ile okuyup mover bakis
acisina cevirir (F8-50.1).

v3 korpusu `relabel.py` ile etiketlendigi icin P10 ile P8 arasindaki tek
degisken eklenen pozisyonlar olsun diye tur 4 de `relabel.py` ile yeniden
etiketlendi. Maliyet: `label-policy` 5 sa 05 dk, `relabel.py` 31 dk
(12 dilim, 20000 pozisyon). `relabel.py` pozisyonu 221 boyutlu vektorden
geri kurar (`unvectorize`), yani `x` degismeden kopyalanir.

#### 108.55.3 ppg olcumunun gucu

`vs_gnubg.py` 2000 oyun (1000 cift) ile ppg standart hatasi ~0,0305,
yani GA genisligi +-0,06. P4 (-0,1335), P5 (-0,1220) ve P8 (-0,1320)
araliklari tamamen cakisiyor. Eslesmis olcum icin `--checkpoint` JSONL
yazdirilip `f823_ppg_compare.py` ile ayni zar tohumu uzerinden fark
hesaplanmali; F8-41'de eslesmis farkin standart hatasi 0,065 ile
eslesmemis kollardan daha guclu sonuc verdi.

### 108.56 Dosyalar

- `ml/artifacts/f850/er_ref_cache.py`
- `ml/artifacts/f850/er_score.py`
- `ml/artifacts/f850/run_dagger4.ps1`
- `ml/artifacts/f850/run_dagger4_relabel.ps1`
- `ml/artifacts/f850/run_p10.ps1`

### 108.57 F8-50.22 -- P10 ve DAgger turu 4'un etkisi

#### 108.57.1 Tek degisken korpus

P10, P8/P9 ile birebir ayni recete ile `all_dagger4r.npz` uzerinde
egitildi. Tek fark korpus: 164370 -> 184369 konum (+20000 DAgger turu 4).
`bestValCe` 0,04777 (P9 0,04836), `valTop1` 0,8016 (P9 0,8050) -- val
kumesi farkli oldugu icin bu iki sayi karsilastirilamaz.

#### 108.57.2 Onbellekli ER olcumu calisti

`er_ref_8505.json` (6811 vaka, gnubg 2-ply) 15:24'te tamamlandi
(~2 sa 20 dk). `er_score.py` gnubg'ye hic dokunmadan P8/P9/P10 ve
toplulugu saniyeler icinde olctu; `er_power_report.py` esli bootstrap
tablosunu uretti. Onbellek, ER olcumunu 2 saatten ~10 saniyeye indirdi.

#### 108.57.3 Eslesmis ppg: iki kol ayni zar tohumuyla

`run_ppg_p10.ps1` P8 ve P10'u ayni tohumla (2026) 2000'er oyun oynatti
ve `--checkpoint` JSONL yazdirdi; `f823_ppg_compare.py` cift bazinda
eslesmis fark ve GA verdi. Sonuc: -0,0070 [-0,1270; +0,1140], SE 0,0619,
anlamsiz. Eslesmis testin gucu ayni skorlu cift oranina bagli: burada
405/1000 (iki ag ayni zarda ayni oyunu oynuyor).

#### 108.57.4 Uc olcumun ortak sonucu

ER -2,5% (anlamsiz), ppg -0,0070 (anlamsiz), valTop1 dusuk (farkli val).
DAgger turu 4 olculebilir kazanc vermedi. Buna karsilik topluluk
(P10+P8+P9) P8'e gore anlamli: -0,000468 [-0,000672, -0,000266].
Farkli tohumlarla egitilmis aglarin ortalamasi, tek agi buyutmekten
daha guvenilir kazanc veriyor.

### 108.58 Dosyalar

- `ml/artifacts/f850/run_ppg_p10.ps1`
- `ml/runs/f850/er_score_P10.json`, `er_report_P10.json` (gitignore)
- `ml/runs/f850/ppg_compare_P10.json`, `.md` (gitignore)

### 108.59 F8-50.23: secim kriteri -- politika basi vs deger basi

#### 108.59.1 Soru ve kurulum

Model iki cikis verir: aday basina `policy_logit` ve 6 sonuc olasiligi
(`probs` -> equity). `er_score.py` yalnizca politika argmax'ini kullanir.
Deger basi daha iyi secim yapar mi?

`er_criterion.py` ayni onbellekte (6811 vaka, gnubg 2-ply referans) her
model icin iki kriteri olcer: `policy` (`policy_logit` argmax) ve `value`
(equity argmax). Topluluk icin ortalama logit / ortalama equity.

#### 108.59.2 Sonuc

| Model | ER (policy) | ER (value) | value - policy (esli GA) |
| --- | --- | --- | --- |
| P8 | 0,004010 | 0,006854 | +0,002843 [+0,002308; +0,003389] |
| P9 | 0,004027 | 0,006059 | +0,002032 [+0,001567; +0,002523] |
| P10 | 0,003909 | 0,006175 | +0,002266 [+0,001783; +0,002761] |
| topluluk | 0,003542 | 0,005816 | +0,002274 [+0,001811; +0,002751] |

Dort kolda da fark anlamli; deger basi secimde %50-70 daha kotu.

#### 108.59.3 Yorum

Deger basi **degerlendirme** icin egitiliyor, **siralama** icin degil.
Politika basi secim icin dogru sinyaldir. "Deger basini argmax kriteri
olarak kullan" fikri kapandi.

Topluluk satiri F8-50.22'nin anlamli kazancini (`-0,000468`) bagimsiz bir
betikle tekrar uretiyor.

### 108.60 Dosyalar

- `ml/artifacts/f850/er_criterion.py`
- `ml/runs/f850/er_criterion.json` (gitignore)

### 108.61 F8-50.24: topluluk (ensemble) ppg yolu

F8-50.17/50.22'de ortalama logit toplulugu ER'de anlamli kazanc verdi
(-0,000468) ama bu kazanc hic ppg'ye cevrilmemisti: `vs_gnubg.py`
yalnizca tek model oynatabiliyordu.

Eklenenler:

* `er_paths.choose_ensemble(scorers, case)` -- aday basina ortalama
  `policy_logit`, argmax. Softmax monoton oldugu icin ortalama logit'in
  argmax'i ortalama olasiligin argmax'i ile aynidir.
* `vs_gnubg.OUR_PATHS` = `policy`, `value`, `search1`, `ensemble`.
  `er_paths.PLAY_PATHS` uc yolda kalir (topluluk ER'si ayri betiklerde).
* `_our_chooser(scorers, path)` scorer **listesi** alir; `scorers[0]`
  tek-agli yollarin modeli, `ensemble` hepsini kullanir.
* `run_match(..., ensemble=())`, CLI `--ensemble` (nargs="*").
  `--path ensemble` iki modelden az modelle `MatchError` atar.
* Denetim noktasi anahtarina `models` alani **yalnizca birden fazla
  model varsa** eklenir; tek modelli kosularda anahtar eski bicimiyle
  ayni kalir, boylece F8-50.24 oncesi denetim noktalari devam
  ettirilebilir. Rapor `models` alanini tasir.

Testler: `test_284`/`285`/`286` guncellendi, `test_287`
(`choose_ensemble` ortalama logit) eklendi. Bes dosyalik paket -> 34
gecti.

Olcum: `run_ppg_ens.ps1` (P8+P9+P10, gnubg 2-ply, 2000 oyun, tohum
2026, 6 isci) -> `ppg_ENS_2ply.jsonl`, ardindan `f823_ppg_compare.py`
ile P8'e karsi eslesmis fark. Sonuc F8-50.25'de.

### 108.62 Dosyalar

- `ml/er_paths.py`
- `ml/vs_gnubg.py`
- `ml/tests/test_vs_gnubg_paths.py`
- `ml/artifacts/f850/run_ppg_ens.ps1`
- `ml/artifacts/f850/run_dagger5.ps1`
- `ml/artifacts/f850/run_p11.ps1`

### 108.63 F8-50.25: etiketlemede kalici gnubg sureci

`label-policy` her pozisyon icin iki gnubg sureci aciyordu: `hint`
(`GnubgSession.run`, surec basina yeni `gnubg-cli -t`) ve `eval`
(`eval_afterstates`, `persistent=False`). Makinede surec olusturma
serilestigi icin (antivirus her yeni `gnubg-cli.exe`'yi tarar) isci
sayisi hiz kazanci getirmiyordu: 1 isci 0,53 poz/sn, 3 isci 0,87,
6 isci 1,12, 12 isci 1,09. Pozisyon basina maliyet isci sayisiyla
dogrusal buyuyordu (1,88 -> 10,99 sn), yani paylasilan ve
serilestirilmis bir kaynak vardi; CPU degildi (12 gnubg sureci toplam
0,15-3,4 cekirdek).

`HintReferee` artik `persistent=True` alir ve `hint` kalici surec
uzerinden calisir (`_hint_persistent`). Kalici surecte `hint` ve `eval`
ayni surece beslenir; senkron `show pipcount` sentinel'i iledir ve
`hint` ciktisi bu satiri icermedigi icin blok sayimi guvenlidir.
`_movefilter_commands()` ayri bir yardimciya cikarildi; kalici yol
`_settings()` + movefilter + `load_board` + `set dice` + `show pipcount`
+ `hint` + sentinel yazar ve iki blok okur. `HintReferee` baglam
yoneticisi oldu (`__exit__` -> `session.close()`).

`label-policy --persistent` bayragi eklendi; `dist_session` da kalici
olur. Olcum: tek surecte 20 pozisyon 42,0 -> 3,2 sn (13x); 12 isci
toplam 1,09 -> 6,62 poz/sn (6x); 200000 pozisyon 51 -> ~8,4 saat.
Etiketler birebir ayni: uc dilimde (race/contact/bar) `.npz` dizileri
esit, en buyuk mutlak fark 0,0.

### 108.64 Dosyalar

- `ml/gnubg_hint.py` -- `HintReferee(persistent=)`, `_hint_persistent`,
  `_movefilter_commands`, `__enter__`/`__exit__`
- `ml/gnubg_distill.py` -- `label-policy --persistent`, kalici `dist_session`
- `ml/tests/test_gnubg_hint.py` -- `test_92_persistent_hint_matches_batch`
- `ml/artifacts/f850/run_dagger5.ps1` -- `--persistent` eklendi

### 108.65 F8-50.26: topluluk ppg -- anlamli degil

Topluluk (P8+P9+P10 ortalama logit) ER'de P8'e karsi anlamli kazaniyor
(-0,000468) ama ppg'de kazanmiyor: gnubg 2-ply'a karsi 2000 oyun
(1000 cift, tohum 2026) sonucu ppg -0,1360 [-0,1955; -0,0770], P8
kontrolu -0,1320 [-0,1915; -0,0720]. Eslesmis fark -0,0080
[-0,1090; +0,0910], SE 0,0510, ayni skorlu cift 553/1000, anlamli
degil.

Eslesmis farkin SE'si 0,0510 oldugu icin test ancak 2,8 x SE = 0,143
ppg'lik bir farki %80 gucle cozer. ER'deki %11,7'lik iyilesmenin ppg
karsiligi bundan kucuk olmali; yani kosu "topluluk kazandirmiyor"
degil, "bu buyuklugu olcemez" diyor. Ayni skorlu cift orani 0,553
(P10-P8'de 0,405): topluluk P8'i icerdigi icin P8'e daha yakin oynuyor.

Denetim noktasinda satir bir cift (ayni zar iki renk = 2 oyun) oldugu
icin 2000 oyun = 1000 satir gerekir; ilk kosu 1000 oyunla (500 cift)
baslatildi ve ortak cift sayisi 500'de kaliyordu, kosu 2000 oyuna
tamamlandi.

### 108.66 Dosyalar

- `ml/artifacts/f850/run_ppg_ens.ps1` -- topluluk ppg kosusu (2000 oyun)
- `ml/runs/f850/ppg_ENS_2ply.jsonl`, `.json` -- topluluk kayitlari (gitignore)
- `ml/runs/f850/ppg_compare_ENS.json`, `.md` -- eslesmis fark (gitignore)

### 108.67 F8-50.27: P11 -- DAgger turu 5 sonrasi olcum

P11 (`all_dagger5.npz`, 380056 pozisyon, recete P8/P9/P10 ile ayni)
gnubg 2-ply onbelleginde ER **0,003044** (tam isabet 0,7890) verdi;
P8 0,004010, P9 0,004027, topluluk (P11+P8+P9) 0,003268, oracle
0,001741. Esli bootstrap: P11 - P8 = **-0,000966 [-0,001262;
-0,000676]** (anlamli), P11 - P10 = **-0,000864 [-0,001147;
-0,000582]** (anlamli). Egitim 10 sa 19 dk, `bestStep` 495000.

Olcekleme egimi (ER ~ N^-0,25) korpus 2,06 kat buyuyunce -%16,6
ongoruyordu; olculen -%22,1. Uc fazin hepsi dustu (bar -%25,8,
contact -%19,7, race -%33,0).

Maskeleme karisikligi: tur 5 `label-policy` ile etiketlendigi icin
`all_dagger5.npz`'de maskedCandidateRate 0,327 (P10'da 0,0). Ayni
korpus uzerinde P8 (0,6404) ile P9 (0,0) arasindaki fark +0,000017 ve
anlamsiz oldugu icin maskeleme orani ER'yi etkilemiyor; kazanc korpus
buyuklugune yazilabilir.

P11 ile P10 ayri `er_score` kosularinda oldugu icin yeni
`ml/artifacts/f850/er_compare.py` iki dosyayi vaka adina gore hizalar
ve `er_power_report.paired` ile esli bootstrap yapar.

### 108.68 Dosyalar

- `ml/artifacts/f850/er_compare.py` -- iki `er_score` dosyasini esli karsilastirir
- `ml/runs/f850/P11_gammon/` -- checkpoint, ONNX, parity, train_report (gitignore)
- `ml/runs/f850/er_score_P11.json`, `er_report_P11.json` -- olcum (gitignore)
- `ml/runs/f850/er_compare_P11_P10.json` -- P11 - P10 esli fark (gitignore)

### 108.69 F8-50.28: P11 ppg -- ER kazanci oyun sonucuna cevrildi

P11 (`all_dagger5.npz`, 380056 pozisyon) gnubg 2-ply'a karsi 2000
oyunda **-0,1060 ppg** [-0,1660; -0,0460] verdi; P8 -0,1320, P10
-0,1355, topluluk -0,1360. Eslesmis fark (P11 - P8) cift basina +0,0520
[-0,0710; +0,1770], ppg biriminde **+0,0260 [-0,0355; +0,0885]**,
anlamsiz (testin gucu 0,143 ppg). P11 bugune kadar olculen en iyi ppg.

ER -> ppg cevirisi: ER kazanci 0,000966 x 28,1 karar/oyun = 0,0271
beklenen; olculen +0,0260; oran 0,958. F8-50.26'nin "ER kazanci ppg'ye
cevrilmez" gozlemi, kazancin testin gucunun altinda kalmasiyla
aciklaniyor: toplulugun -0,000468 ER kazanci 0,0132 ppg bekletir, test
0,143 ppg cozer. Karar olcutu ER olarak kalir; ppg yon dogrulamasidir.

gnubg tavanina mesafe: P11 - gnubg0 = +0,000336 (P8'de +0,001302),
yani acigin %74,2'si kapandi; P11 - gnubg1 = +0,001209.

Sonraki adim DAgger tur 6 (`run_dagger6.ps1`): korpus 380056 -> ~580000,
egim ER 0,003044 -> ~0,00265 ongoruyor, yani gnubg 0-ply'in (0,002708)
alti.

### 108.70 Dosyalar

- `ml/artifacts/f850/run_ppg_p11.ps1` -- P11 ppg kosusu (2000 oyun)
- `ml/artifacts/f850/run_dagger6.ps1` -- DAgger tur 6 surucusu (hazir)
- `ml/runs/f850/ppg_P11_2ply.jsonl`, `.json`, `.md` -- P11 kayitlari (gitignore)
- `ml/runs/f850/ppg_compare_P11.json`, `.md` -- eslesmis fark (gitignore)

### 108.71 F8-50.30: oyun yollari -- arama politika kafasindan 2,5 kat daha kotu

`er_score.py` yalnizca politika kafasini olcuyordu. Yeni
`ml/artifacts/f850/er_score_path.py` ayni 6811 vakalik onbellek referansina
karsi `er_paths` secicilerini kullanarak `policy`/`value`/`search1`
yollarini olcer; cikti semasi `er_score.py` ile ayni oldugu icin
`er_power_report.py` ve `er_compare.py` dogrudan uygulanir.

P11 icin: `policy` 0,003044 (tam isabet 0,7890), `value` 0,005090 (0,7459),
`search1` 0,007581 (0,7202), oracle 0,001262. Esli bootstrap (taban
`policy`): `value` +0,002046 [+0,001624, +0,002490], `search1` +0,004536
[+0,003973, +0,005121] -- ikisi de anlamli derecede kotu. 1-ply arama ER'yi
2,5 katina cikariyor; yaprak degerleri `probs` kafasindan geliyor ve o kafa
siralama olarak politika kafasindan 1,67 kat daha kotu.

Hata yapisi: 76 vaka (%1,1) toplam kaybin %33,0'unu, 304 vaka (%4,5)
%66,3'unu uretiyor. Faz kirilimi: contact %65,2 (52 buyuk hata), bar %32,4
(24), race %2,4 (**0** buyuk hata). Yaris cozuldu.

Politika logit marji buyuk hatayi ongoruyor: marj >= 4 olan 587 vakada
kayip tam olarak sifir; 76 buyuk hatanin hepsi marj < 2,1. Ama secici
arama ise yaramiyor: "marj < T ise search1" kollarinda en iyi ER 0,003027
(T=0,05, 501 vaka) -- politika 0,003044'e gore 0,000017, gurultu. Arama
buyuk hatayi duzeltiyor (0,0900 -> 0,0389) ama marj dusuk olup hata
olmayan 3046 vakada 0,0039 -> 0,0078 kaybettiriyor.

Politika kafasini yaprak degeri olarak kullanmak (`search1logit`) buyuk
hatada daha iyi (0,0306) ama diger her yerde cok daha kotu (0,0215).
Logit -> equity dogrusal kalibrasyonu (korelasyon 0,901) sonucu
degistirmiyor: pozitif dogrusal donusum `-E[max_o V_o]`'nin argmax'ini
korur.

0-ply referansi da uretildi: P11 vs 0-ply ER 0,003354 (2-ply'a karsi
0,003044). 76 buyuk hatanin 29'u 0-ply'da da buyuk hata, 15'i 0-ply'da
en iyi hamle -- yani buyuk hatalarin ~%20'si 2-ply'a ozel, etiket
gurultusu.

Iki kafayi birlestirmek de kazanc vermiyor: "politikanin ilk k adayini
deger kafasiyla yeniden sirala" (`topk`) yolu `policy` 0,003044'e karsi
`topk2` 0,004117, `topk3` 0,004565, `topk5` 0,004769, `topk10` 0,005007
veriyor. Deger kafasi politikanin ilk 2 adayi arasinda bile daha kotu.
Vaka bazinda iki kafa farkli yerlerde yaniliyor: deger 377 vakada (%5,5)
politikadan iyi, 720 vakada (%10,6) kotu. Politikanin 76 buyuk hatasinda
deger 39'unda daha iyi, ama degerin kendi buyuk hatalari 155 tane ve
bunlarin 119'unda politika dogru (kesisim 38).

Deger kafasinin zayifliginin nedeni: politika ve deger kafalarinin listwise
hedefleri ayni (`softmax(equity/T)`, T=0,05) ama agirliklar farkli --
politika `dist_weight` 2,0, deger `value_listwise_weight` 0,5, ayrica deger
kafasi MSE ile mutlak equity olcegine cekiliyor. En iyi ile ikinci aday
arasindaki medyan equity farki 0,027 (T=0,05'te logit farki 0,54), yani
hedef cok yumusak. Hipotez (F8-50.31 adayi): `--value-listwise-weight 2.0`
deger kafasinin siralama ER'sini politika kafasina yaklastirir.

Sonuc: arama kaldiracı bu deger kafasiyla kapali; korpus buyuklugu ana kol
olmaya devam ediyor (P12 egitimde).

### 108.72 Dosyalar

- `ml/artifacts/f850/er_score_path.py` -- oyun yolu ER olcumu (	opk dahil)
- `ml/artifacts/f850/run_dagger.ps1` -- parametreli DAgger surucusu (tur 7+)
- `ml/artifacts/f850/run_train.ps1` -- parametreli egitim+olcum surucusu (P13+)
- `ml/er_paths.py` -- `search1_values`/`choose_search1` `value_fn` parametresi
- `ml/runs/f850/er_paths_P11_*.json`, `er_blunder76*.json`,
  `er_lowmargin400*.json`, `er_ref_8505_p0.json` (gitignore)

### 108.73 F8-50.29: P12 -- korpus %52 buyudu, ER degismedi

`run_p12.ps1` recetesi P8..P11 ile birebir ayni, tek degisken korpus:
`all_dagger6.npz` (578118 pozisyon). Egitim 10 sa 30 dk, `bestStep`
487000, `valTop1` 0,8036, `valCe` 0,10602, `valueMse` 0,01534.

P12 ER **0,002974** (tam isabet 0,7880); P8'e gore -0,001037
[-0,001346; -0,000736] anlamli. P11 - P12 = +0,000070
[-0,000148; +0,000296] **anlamsiz** (P12 402, P11 398 vakada daha iyi,
6011 esit). Topluluk (P12+P8+P9) 0,003158 -- P12'nin tek basina
0,002974'unden kotu, cunku P8/P9 artik cok uzak.

Olcekleme egimi (ER ~ N^-0,25) 1,521 kat buyume icin -%9,96
(0,002741) ongoruyordu; olculen -%2,30. Ongorulen kazanc 0,000303,
bootstrap araliginin ust siniri 0,000296 -- sinirda disarida. Egim
kirildi.

Mekanizma: P12, P11'in 76 buyuk hatasinin 28'ini duzelti (o 76 vakada
0,0900 -> 0,0586) ama 21 yeni buyuk hata uretti (0,0755). Buyuk hata
76 -> 69, kaybin payi %33,0 -> %29,2; 0,01-0,05 bandinda kayip biraz
artti. Toplam ER ayni.

gnubg 0-ply'a mesafe 0,000266 (P8 -> P12 acigin %79,6'si kapandi;
P11'de %74,2).

Sonuc: korpus buyuklugu kolu doydu, model 2-ply etiket tavanina dayandi.
Kalan aday: deger kafasini guclendirmek (`--value-listwise-weight`
0,5 -> 2,0) -- arama kaldiracini acmak icin.

### 108.74 Dosyalar

- `ml/artifacts/f850/run_p12.ps1` -- P12 egitim + ER + karsilastirma surucusu
- `ml/runs/f850/er_score_P12.json`, `er_report_P12.json`,
  `er_compare_P12_P11.json` (gitignore)
- `ml/runs/f850/P12_gammon/` -- P12 denetim noktasi ve ONNX (gitignore)

### 108.75 F8-50.31: deger kafasi kaldiraci curudu, politika 100K'da doydu

`--value-listwise-weight` 0,5 -> 2,0 (P13v pilot, 100000 adim, ayni
korpus/tohum/recete). Deger kafasi tek basina %11,6 iyilesti
(0,005090 -> 0,004501) ama `search1` %10,5 kotulesti
(0,007581 -> 0,008378). Sebep: listwise agirligi 2,0 kalibrasyonu
bozuyor (`valValueMse` 0,01534 -> 0,01854); `search1` `-E[max_o V_o]`
hesapladigi icin hem siralama hem kalibrasyon ister.

Arama yapisal olarak kapali: deger kafasi RMSE'si 0,124, adaylar arasi
medyan equity farki 0,027 -- hata sinyalin 4,6 kati. `cand_equity`
std'si 0,7712, R^2 = 0,974; hamle secimi kalan %2,6'da belirleniyor.
Hedef fonksiyonu degistirmek bunu asmaz.

Yan bulgu 1: politika kafasi 100000 adimda doyuyor. Pilot 100K policy ER
0,002963 = P12 500K 0,002974. `valCe` 0,11036 vs 0,10602 (hala dusuyor)
ama ER degismiyor. 500000 adimlik butce 5 kat israf; deneyler 100K
(1 sa 45 dk) ile kosulur.

Yan bulgu 2: esit gucte iki modelin toplulugu (P12 + P13v pilot ortalama
logiti) 0,002837 -- P12 tek basina 0,002974. Fark -0,000137
[-0,000297, +0,000028], anlamli degil ama yon dogru. `er_score_path.py`'ye
`ensemble` yolu eklendi (`--model A,B`).

Kalan tek somut kaldirac: esit gucte 3-4 modelin toplulugu.

### 108.76 Dosyalar

- `ml/artifacts/f850/run_p13v_pilot.ps1` -- P13v pilot surucusu
- `ml/artifacts/f850/er_score_path.py` -- `ensemble` yolu, `--model A,B`
- `ml/runs/f850/er_paths_P13v_pilot.json`, `er_paths_P13v_pilot_all.json`,
  `er_paths_ens_P12_P13v.json`, `er_compare_ens_P12_P13v.json` (gitignore)
- `ml/runs/f850/P13v_pilot/` -- pilot denetim noktasi ve ONNX (gitignore)

### 108.77 F8-50.32: esit gucte topluluk -- 3 model anlamli

P13s1 (tohum 1) ve P13s2 (tohum 2), P12/P13v ile ayni recete, 100000
adim. P13s1 13 sa 8 dk'da bitti (GPU paylasimli). valCe 0,11094, valTop1
0,80177, valValueMse 0,01547 -- P12 ile esit gucte.

Topluluk (ortalama logit, 6811 vaka):

| Model | ER | Fark vs policy | Anlamli |
| --- | --- | --- | --- |
| P12 (policy, tek) | 0,002974 | -- | -- |
| P12+P13v | 0,002837 | -0,000137 [-0,000297, +0,000028] | hayir |
| P12+P13s1 | 0,002857 | -0,000117 [-0,000264, +0,000028] | hayir |
| P12+P13v+P13s1 | 0,002677 | -0,000297 [-0,000454, -0,000143] | EVET |

oracle (3'lu) 0,002277; tam isabet 0,7880 -> 0,8009.

Kazanc model sayisiyla buyuyor. Iki farkli 2'li ayni buyuklukte: recete
cesitliligi (P13v) n=2'de olculebilir katki vermiyor, kazanc tohum
cesitliligindan geliyor. ppg karsiligi: 0,000297 x 28,1 = 0,0083 ppg.

Sonraki adim: P13s2 bitince 4'lu topluluk; anlamli kalirsa 6-8 model ya
da toplulugun tek modele damitilmasi.

### 108.78 Dosyalar

- `ml/artifacts/f850/run_p13_ens.ps1` -- F8-50.32 topluluk surucusu
- `ml/runs/f850/P13s1_gammon/`, `P13s2_gammon/` -- topluluk uyeleri
  (gitignore)
- `ml/runs/f850/er_paths_ens3.json`, `er_compare_ens3.json`,
  `er_paths_ens2s.json`, `er_compare_ens2s.json` (gitignore)

### 108.79 F8-50.32 tamamlandi: 4'lu topluluk ve recete cesitliligi

P13s2 (tohum 2) 4 sa 15 dk'da bitti: valCe 0,11018, valTop1 0,80392,
valValueMse 0,01538.

| Alt kume | ER |
| --- | --- |
| P12 | 0,002974 |
| P12+P13v | 0,002837 |
| P12+P13s1 | 0,002857 |
| P12+P13s1+P13s2 | 0,002885 |
| P12+P13v+P13s2 | 0,002757 |
| P13v+P13s1+P13s2 | 0,002781 |
| P12+P13v+P13s1 | 0,002677 |
| P12+P13v+P13s1+P13s2 | 0,002699 |

4'lu vs 3'lu: +0,000022 [-0,000090, +0,000127], anlamsiz -- topluluk 3
uyede doyuyor.

Recete cesitliligi tohum cesitliliginden onemli: P12+P13v+P13s1 (0,002677)
vs P12+P13s1+P13s2 (0,002885), fark -0,000208 [-0,000336, -0,000082],
anlamli. Ayni receteyle 3 tohum neredeyse hic kazanc vermiyor (-0,000089,
anlamsiz). Mekanizma: P13v'nin deger kafasi kaybi paylasilan govdeyi
farkli temsile zorluyor; politika logitleri cesitleniyor.

Sonraki adim (F8-50.33): uc yeni model, tek degiskenle farkli recete
(vlw 2,0 / politika sicakligi 0,03 / dist agirligi 1,0), 100000 adim.

### 108.80 Dosyalar

- `ml/runs/f850/P13s2_gammon/` -- topluluk uyesi (gitignore)
- `ml/runs/f850/er_paths_ens4.json`, `er_compare_ens4.json`,
  `er_paths_ens3s.json`, `er_paths_ens3v2.json`, `er_paths_ens3v12.json`,
  `er_compare_ens4_vs_ens3.json`, `er_compare_ens3s_vs_ens3.json`,
  `er_compare_ens3v2_vs_ens3s.json`, `er_compare_ens3v12_vs_ens3s.json`
  (gitignore)

### 108.81 F8-50.33 -- recete cesitliligi yone bagli

Uc yeni uye, her biri P12 recetesinden tek degiskenle ayrilir, 100000
adim: P14a (`--value-listwise-weight 2,0`, tohum 1), P14b
(`--policy-temperature 0,03`, tohum 0), P14c (`--dist-weight 1,0`,
tohum 0).

| Model | valCe | valTop1 | valValueMse |
| --- | --- | --- | --- |
| P12 (referans) | 0,10602 | 0,8036 | 0,01534 |
| P13v (pilot) | 0,11036 | 0,7987 | 0,01854 |
| P14a (vlw 2,0) | 0,10999 | 0,80134 | 0,01812 |
| P14b (T 0,03) | 0,12441 | 0,80201 | 0,01520 |
| P14c (dist 1,0) | 0,11210 | 0,79720 | 0,01691 |

Eslesmis bootstrap (6811 vaka), referans ens3 = P12+P13v+P13s1
(0,002677):

| Alt kume | ER | Fark vs ens3 | %95 GA | anlamli |
| --- | --- | --- | --- | --- |
| P12+P13v+P14a | 0,002687 | +0,000010 | [-0,000113; +0,000137] | hayir |
| P12+P13v+P14b | 0,002696 | +0,000020 | [-0,000096; +0,000135] | hayir |
| P12+P13v+P14c | 0,002843 | +0,000166 | [+0,000038; +0,000301] | EVET (kotu) |
| 5'li | 0,002662 | -0,000015 | [-0,000142; +0,000118] | hayir |
| P12+P13s1+P14a | 0,002779 | +0,000102 | [-0,000038; +0,000248] | hayir |
| P12+P13s1+P14b | 0,002826 | +0,000150 | [+0,000027; +0,000276] | EVET (kotu) |
| P12+P13s1+P14c | 0,002776 | +0,000099 | [-0,000015; +0,000216] | hayir |
| P11+P12+P13v+P13s1 | 0,002688 | +0,000011 | [-0,000083; +0,000111] | hayir |
| P10+P12+P13v+P13s1 | 0,002792 | +0,000116 | [-0,000012; +0,000253] | hayir |
| P12+P13v+P13s1+P14a | 0,002701 | +0,000024 | [-0,000078; +0,000134] | hayir |
| P12+P13v+P13s1+P14b | 0,002670 | -0,000007 | [-0,000107; +0,000096] | hayir |
| P12+P13v+P13s1+P14a+P14b | 0,002701 | +0,000024 | [-0,000095; +0,000150] | hayir |
| 6'li (P12+P13v+P13s1+P14a+P14b+P14c) | 0,002623 | -0,000054 | [-0,000177; +0,000073] | hayir |

F8-50.32'nin "recete cesitliligi tohum cesitliliginden onemli" bulgusu
genel bir kural degil, tek bir yonun (deger kafasi listwise kaybi)
etkisi. vlw 2,0 ekseninde ikinci uye (P14a) fayda etmiyor; T 0,03 notr;
dist 1,0 anlamli zarar. Topluluk 3-6 uyede doydu: 5'li 0,002662, 6'li 0,002623 vs ens3
0,002677; ikisi de anlamsiz. 6'li olculen en iyi ER ve tam isabet
(0,8050).

### 108.82 Dosyalar

- `ml/artifacts/f850/run_p14_div.ps1` -- F8-50.33 surucusu
- `ml/runs/f850/P14a_gammon/`, `P14b_gammon/`, `P14c_gammon/` (gitignore)
- `ml/runs/f850/er_paths_ens3_14a.json`, `er_paths_ens3_14b.json`,
  `er_paths_ens3_14c.json`, `er_paths_ens5.json`,
  `er_compare_ens3_14a_vs_ens3.json`, `er_compare_ens3_14b_vs_ens3.json`,
  `er_compare_ens3_14c_vs_ens3.json`, `er_compare_ens5_vs_ens3.json`
  (gitignore)
- `ml/artifacts/f850/run_ens_extra.ps1` -- ek alt kume olcum surucusu
- `ml/runs/f850/er_paths_ens4_11.json`, `er_paths_ens4_10.json`,
  `er_paths_ens4_14a.json`, `er_paths_ens4_14b.json`,
  `er_paths_ens5_ab.json`, `er_paths_ens6.json` ve karsilastirmalari
  (gitignore)


### 108.83 F8-50.34: topluluk damitma basarisiz

ens6'nin ortalama policy_logit'i korpusun tum adaylari icin hesaplandi
(578118 pozisyon, 12953584 aday) ve `cand_3t` sutununa yazildi; egitim
`--policy-temperature 1.0` ile yapildi (ogretmen entropisi 1,3218, gnubg
hedefi T=0,05'te 1,2470 -- kalibre). Iki kol: sifirdan (P15a) ve P12'den
warm-start (P15b), 100000 adim.

ER: P15a 0,003367, P15b 0,003338 vs P12 0,002974. Ikisi de P12'ye gore
**anlamli daha kotu** (+0,000393 / +0,000364). `valTop1` de dusuyor
(0,8036 -> 0,7943 / 0,7987) -- `trainCe` 20 kat dusmesine ragmen.

Mekanizma: ogretmenin top-1'i gnubg'nin en iyi hamlesiyle %82,4'unde
ayni. Ogretmeni taklit etmek ogrenciye %17,6 pozisyonda etiketten sapan
bir hedef verir. Topluluk kazanci **daha iyi bir hedef** degil,
**cikarimda varyans azaltma**dir; damitmayla aktarilamaz. Topluluk
maliyeti (3-6 model) odenmek zorunda.

P15b'de `export_onnx.py` parite kontrolu sinirda dustu (rastgele Gaussian
girdide |logit| ~1,0); gercek korpus vektorlerinde bagil hata 7,18e-07.

### 108.84 Dosyalar

- `ml/artifacts/f850/teacher_logits.py` -- topluluk ogretmen logitleri
- `ml/artifacts/f850/make_distill_corpus.py` -- damitma korpusu kurucusu
- `ml/artifacts/f850/run_p15_distill.ps1` -- F8-50.34 surucusu
- `ml/runs/f850/ens6_logits.npy`, `all_dagger6_ens6.npz`,
  `distill_calib.json`, `distill_calib2.json` (gitignore)
- `ml/runs/f850/P15a_gammon/`, `P15b_gammon/` (gitignore)
- `ml/runs/f850/er_paths_P15a.json`, `er_paths_P15b.json` ve
  karsilastirmalari (gitignore)
- `ml/runs/f850/parity_real.py`, `parity_write.py` (gitignore)

### 108.85 F8-50.35 -- DAgger 7 ve 100K adim yanilgisi

DAgger 7 turu 14000 oyunla toplandi (694563 kayit, 631952 tekil); 200000
pozisyon yazildi (contact 120000, race 30000, bar 50000), 195673'u
etiketlendi. `all_dagger7.npz` = 773791 pozisyon, 17343743 aday, ortalama
22,414 aday, maskedCandidateRate 0,4844.

P16 (100K adim, all_dagger7): self-play ER 0,003091 vs P12 0,002974
(+0,000117 [-0,000096; +0,000333], anlamli degil); refv3 ER 0,006484 vs
0,005945 (+0,000539, anlamli degil). `valCe` 100K'da hala dusuyordu.

Karistirici: P16 100K adimda korpusun 4,6 epoch'unu gordu; P12 500K
adimda 30,7 epoch. F8-50.31'in "100K doyuyor" bulgusu P13v pilotuna
dayaniyordu ve o pilot `--value-listwise-weight`'i de degistirmisti.

P16c kontrolu (100K, all_dagger6, P12 ile ayni recete/tohum): self-play ER
0,003268 vs P12 0,002974, fark +0,000294 [+0,000076; +0,000517],
**anlamli daha kotu**. 100K adim yetersizdir; adim butcesi hala
kaldiractir. P16 vs P16c: -0,000177 [-0,000405; +0,000046], yon DAgger 7
lehine ama anlamli degil.

`run_p16.ps1` artik self-play ER karsilastirmasina ek olarak
`reference_corpus_v3` olcumunu de calistirir (`value_diag.py --corpus
ml/artifacts/reference_corpus_v3.json --split all --plies 2 --paths policy
--per-case --cache ml/runs/f850/refv3_cache.json`).

### 108.86 Dosyalar

- `ml/artifacts/f850/run_p16.ps1` -- P16/P16c/P16f surucusu
- `ml/runs/f850/refv3_cmp2.py`, `refv3_meta.py` (gitignore)
- `ml/runs/f850/dagger7.npz`, `all_dagger7.npz` (gitignore)
- `ml/runs/f850/P16_gammon/`, `P16c_gammon/` (gitignore)
- `ml/runs/f850/er_paths_P16.json`, `er_paths_P16c.json` ve
  karsilastirmalari (gitignore)

### 108.87 F8-50.36 -- P16f: DAgger 7, 500K adim

P16f (500K adim, all_dagger7, P12 ile ayni recete/tohum): self-play ER
0,002936 vs P12 0,002974, fark -0,000038 [-0,000254; +0,000171], anlamli
degil; refv3 ER 0,006548 vs 0,005945, fark +0,000603 [-0,000389;
+0,001666], anlamli degil. Tam isabet 0,7918 (P12 0,7880). valTop1 0,8063
(P12 0,8036), valCe 0,11109 (P12 0,10602; farkli korpus).

DAgger 7 korpusu 500K butcede self-play ER'de anlamli kazanc vermedi;
korpus buyumesi kaldirac bu butcede kapali.

Altyapi: `phase_experts.py` train CLI'ya `--checkpoint-every` ve
`--resume` eklendi; `gnubg_distill.py` resume son-format checkpoint'e
toleransli; `run_p16.ps1` ve `run_p17.ps1` train_report.json yoksa
`--resume` ile devam eder. P16f 5000 adimda bir ara checkpoint aldi.

### 108.88 Dosyalar

- `ml/phase_experts.py` -- `--checkpoint-every`, `--resume`
- `ml/gnubg_distill.py` -- resume son-format checkpoint toleransi
- `ml/artifacts/f850/run_p16.ps1`, `run_p17.ps1` -- `--checkpoint-every 5000 --resume`
- `ml/runs/f850/P16f_gammon/` (gitignore)
- `ml/runs/f850/er_paths_P16f.json`, `er_compare_P16f_P12.json`,
  `value_diag_P16f_refv3.json` (gitignore)

### 108.89 F8-50.38 -- P17: value-listwise-weight 2,0

P17 (500K adim, all_dagger6, P12 ile ayni recete/tohum, tek degisken
`--value-listwise-weight` 0,5 -> 2,0): self-play ER 0,002859 vs P12
0,002974, fark -0,000115 [-0,000304; +0,000082], anlamli degil; refv3 ER
0,005830 vs 0,005945, fark -0,000115 [-0,000777; +0,000996], anlamli
degil. valValueMse 0,017725 (P12 0,015339): deger kalibrasyonu bozuldu.

P13v pilotunun "vlw 2,0 yakinsamayi 5 kat hizlandirir" iddiasi 500K'da
dogrulanmadi. Recete/adim butcesi ekseni kapandi (P16c, P16f, P17).

### 108.90 Dosyalar

- `ml/artifacts/f850/run_p17.ps1` -- P17 surucusu
- `ml/runs/f850/P17_gammon/` (gitignore)
- `ml/runs/f850/er_paths_P17.json`, `er_compare_P17_P12.json`,
  `value_diag_P17_refv3.json` (gitignore)

### 108.91 F8-50.39 -- Kup agi: acilis tahtasi + antisimetri hatasi

Kullanici raporu: 5-point 1-0 acilis tahtasinda `cube.onnx` "ciftle" diyordu;
gnubg 2-ply "No double, take" diyor. Iki yapisal kok neden bulundu.

1. **Kapsam.** Ag 4 baglamda egitilmisti (money 0-0, 5-point 0-0, 5-point
   2-1, 9-point 0-0) ve `reference_corpus_v2`'de acilis tahtasi yoktu.
2. **Antisimetri varsayimi.** `SymmetricBackbone` `f(Tx) = -f(x)` dayatiyordu;
   gnubg cubeful equity'leri perspektif degisiminde antisimetrik degil
   (v2-2464: turn=1 +0,4790/+0,4040 vs turn=-1 +0,0810/-0,2000). T-simetrik
   girdilerde (acilis tahtasi 0-0, 5-point 0-0, 5-point 3-3) antisimetrik ag
   zorla 0 verir.

Duzeltme: `ml/cube_er.py` `extended_contexts()` (29 baglam; vektor uzayina
gore tekillestirilmis, Crawford ve olu kup disarida), `OPENING_BOARD`,
`build_extended_cube_corpus()`, "Optional (re)double, take" ayristirma,
paralel `measure_cube` + `skipped`; `ml/cube_net.py` duz MLP
(`cube-mlp-221-256-256-128`, 155 778 parametre), `symmetry=none`,
`merge_datasets`, `--contexts/--include-opening`.

Panel 400 -> 2958 vaka; etiket 11 658 vaka (8000 adim, cuda, 41,1 s,
bestStep 7250, valMse 0,006348, valActionAgreement 0,9834).

| Olcum | F8-50.39 | F8-08 |
|---|---|---|
| Kup ER'si | **0,0001** | 0,0026 |
| %95 GA | [0,0000; 0,0002] | [0,0009; 0,0046] |
| Ciftleme uyumu | 2948/2958 (0,9966) | 386/400 (0,9650) |
| Kabul/red uyumu | 481/514 (0,9358) | 71/76 (0,9342) |

Acilis tahtasi: 5pt 0-0, 1-0, 2-0, 2-1, 9pt 5-2 -> no double; 5pt 3-3 ->
double. Hepsi gnubg 2-ply ile uyumlu.

Regresyon: `ml/tests/test_cube_net.py` (`test_377_opening_board_cube_decision_matches_gnubg`)
(6 parametre), `test_352_cube_net_is_not_antisymmetric`,
`test_352b_t_symmetric_input_can_be_non_zero`, `test_353_cube_net_is_a_free_mlp`;
C# `Backgammon.Inference.Tests/CubeNetTests.cs::Decide_OpeningBoard_MatchesGnubg`.

### 108.92 Dosyalar

- `ml/cube_er.py` -- `extended_contexts`, `OPENING_BOARD`, `build_extended_cube_corpus`,
  paralel `measure_cube`, `skipped`
- `ml/cube_net.py` -- duz MLP, `merge_datasets`, `--contexts/--include-opening`
- `ml/artifacts/cube/model.onnx` -- yeni ag
- `ml/artifacts/cube_corpus.json` -- 2958 vaka
- `ml/artifacts/cube/cube_parity.json` -- 24 vaka / 12 baglam
- `ml/artifacts/cube_er_net.json`, `ml/artifacts/cube_er_net.md` -- yeni olcum
- `ml/runs/cube/labels_ext.json`, `ml/runs/cube/cube_corpus_ext.json` (gitignore)


### 108.93 F8-50.40 -- Kup 4-ply/panel karari ve 3T etiketleme maliyeti

Kup agi 4-ply analiz **yapilmaz**: 4,4-9,8x maliyet, rastgele 20 vakada 0/20
karar farki, en dar marjli 12 vakada 2/12 fark; ER zaten 0,0001 (hedefin 200
kati iyi). Panel genisletme: Crawford C# `OnnxCubeEvaluator.Decide` icinde
kapili (ag hic calistirilmaz), `matchLength` 221 boyutlu vektorde yok
(5pt 4-4 = 9pt 8-8). Yalnizca `cubeValue=2,4` ve `cubeOwner=opponent`
temsil edilebilir; ER 0,0001 oldugu icin simdilik ertelendi.

3T etiketleme maliyeti olculdu: tek surec batched 4,7 s/pozisyon, 12 dilim
paralel 2,2 s/pozisyon. all_dagger6 (578 118) -> ~124 saat; 10 000 -> ~6,2
saat. F8-23 3T-cal'i uretim checkpoint'inde zaten kapatti (`receteye-girmez`).

### 108.93 Dosyalar

- `ROADMAP.md` -- 4-ply/panel karari, asama 1 madde 1 durumu
- `PHASES.md`, `ARCHITECTURE.md`, `ASSUMPTIONS.md` -- F8-50.40

### 108.94 F8-50.41 -- Topluluk (ens6) urun entegrasyonu

`OnnxEnsembleEvaluator` N adet `OnnxPolicyValueEvaluator`'u tek degerlendirici
gibi sunar. Deger = uye ortalamasi; politika = uye **logit** ortalamasi sonra
softmax (Python `er_paths.choose_ensemble` ile ayni); sonuc dagilimi = uye
dislayici olasiliklarinin ortalamasi. `Version` uye surumlerinden turetilir.
`EvaluateDistributionBatch` tum uyelerde `OutputVersion >= 2` ister.

`OnnxPolicyValueEvaluator.Execute` `rawLogits` parametresi alir;
`ScoreLogitsBatch` / `EvaluateAndScoreLogitsBatch` eklendi.
`Backgammon.MatchBench` `--ensemble a.onnx,b.onnx,...` bayragi (`search1`,
`decision-latency`) ve `EvaluatorBundle` yardimcisi.

Olcum (1000 vaka, depth 1): ens6 vs P12 `bestSequence` farki 100/1000
(%10,0). Farkli 100 kararda gnubg 2-ply hakemi: P12 toplam kayip 1,287,
ens6 1,168; 40/40/20; eslestirilmis bootstrap %95 GA [-0,00824; +0,01032]
-- anlamli degil. Karar gecikmesi (30 pozisyon): p50 0,1667 -> 1,4110 s
(8,5x), ortalama 0,2188 -> 1,7078 s (7,8x).

**Karar:** topluluk urun secenegi olarak kalir, varsayilan olmaz.

### 108.94 Dosyalar

- `Backgammon.Inference/OnnxEnsembleEvaluator.cs` -- topluluk degerlendiricisi
- `Backgammon.Inference/OnnxPolicyValueEvaluator.cs` -- `rawLogits`, `ScoreLogitsBatch`, `EvaluateAndScoreLogitsBatch`
- `Backgammon.Inference.Tests/EnsembleEvaluatorTests.cs` -- 9 test
- `Backgammon.MatchBench/Program.cs` -- `EvaluatorBundle`, `--ensemble`
- `PHASES.md`, `ARCHITECTURE.md`, `ASSUMPTIONS.md`, `ROADMAP.md` -- F8-50.41

### 108.95 F8-50.42 -- Kaggle egitim hatti

EVREN platformu kullanilmiyor; egitim Kaggle GPU'sunda kosar. Yeni bir
bilesen eklenmedi: mevcut `ml/phase_experts.py train` ve `ml/export_onnx.py`
Kaggle kernelinden cagrilir.

Akis:

1. `ml/artifacts/kaggle/build_dataset.ps1` yerelde veri seti paketi uretir
   (`ml/**/*.py`, `tools/reference_gen.py`, `data/<npz>`,
   `dataset-metadata.json`).
2. `kaggle datasets create -p ml/runs/kaggle/dataset` paketi yukler.
3. `ml/artifacts/kaggle/push_kernel.ps1` CONFIG blogunu doldurup
   `train_kernel.py` + `kernel-metadata.json` uretir ve `kaggle kernels push`
   yapar.
4. Kernel: `/kaggle/input` altinda `ml/phase_experts.py` ve npz'i bulur,
   `preflight.py --gpu` calistirir (FAIL ise egitim baslamaz), tohum basina
   `phase_experts.py train --device cuda --checkpoint-every 5000 --resume`
   kosar, `export_onnx.py --output-version 2` ile ONNX yazar.
5. Ciktilar `/kaggle/working/<out>/seed<k>/` altinda `model.onnx` +
   `train_report.json`; ozet `kaggle_summary.json`.

T4 x2 geldiginde `seeds` listesindeki iki tohum `CUDA_VISIBLE_DEVICES` ile
paralel kosar. Basarili kosuda `checkpoint.pt` silinir; kesilen kosuda kalir
ve sonraki oturumda `--resume` ile devam eder.

Internet kapali (`enable_internet: false`); torch/numpy/onnx Kaggle imajindan
gelir. Imajda **olmayan** iki paket veri setinin `wheels/` klasorunden gelir:
`onnxruntime` (parite kontrolu) ve `onnxscript` (torch 2.11 dynamo ONNX
ihracati). Kernel acilista `ensure_wheels()` ile `pip install --no-index
--find-links <klasor> --no-deps` calistirir; `onnxruntime` yaninda
`flatbuffers`+`protobuf`, `onnxscript` yaninda `onnx_ir`+`ml_dtypes`+
`typing_extensions` kurulur. `numpy`/`onnx`/`sympy` tekerlegi **pakette
yoktur** (imajdaki surumler ezilmesin). Kurulamazsa uyari verilir ve devam
edilir; `preflight.py` onnxruntime kontrolleri WARN'dir (fatal degil).

gnubg yoktur: etiketleme, ER ve ppg olcumu yerelde kalir.

### 108.95 Dosyalar

- `KAGGLE.md` -- Kaggle kilavuzu (komutlar, kota butcesi, ariza giderme)
- `ml/artifacts/kaggle/build_dataset.ps1` -- veri seti paketi
- `ml/artifacts/kaggle/push_kernel.ps1` -- kernel gonder/izle/indir
- `ml/artifacts/kaggle/train_kernel.py` -- kernel icindeki egitim betigi
- `EVREN.md`, `ml/artifacts/evren_basvuru.md` -- "KULLANILMIYOR" bandi
- `ROADMAP.md` -- Asama 2, 5.1, 6, 7, 8
- `PHASES.md`, `ARCHITECTURE.md`, `ASSUMPTIONS.md` -- F8-50.42
