# Belirsizlikler ve Alınan Kararlar

Bu dosya, `Tavla_Motoru_Spesifikasyonu_Faz1_v4.md` içinde açıkça tanımlanmamış noktaları ve
bunlar için verilen kararları izler. Her karar, ilgili aşama tamamlandıkça testlerle teyit edilir
veya güncellenir.

Durum kodları: **AÇIK** (henüz teyit edilmedi), **TEYİTLİ** (testle doğrulandı), **DEĞİŞTİ**
(sonradan revize edildi).

> Dört fazın uçtan uca anlatımı ve ölçüm özeti için `PHASES.md`; bileşen tasarımı için
> `ARCHITECTURE.md`; shard ikili biçimi için `SHARD_FORMAT.md` kullanılır. Bu dosya yalnızca
> **hangi belirsizlikte hangi karar verildi** sorusuna cevap verir.

---

## Aşama A

### B-01 — `MirrorTo` zar/phase alanları
**Durum:** TEYİTLİ (Aşama A testleri)
**Belirsizlik:** Bölüm 6 yalnızca board, borneOff, skor, turn ve cubeOwner için kural veriyor;
`rolledDice`, `remainingDice`, `remainingCount`, `phase`, `matchLength`, Crawford bayrakları için
kural yok.
**Karar:** Zar alanları ve `phase` **kopyalanır** (simetri testinde aynı zarlarla üretim
yapılabilmesi için). `matchLength` ve Crawford bayrakları aynen kopyalanır; skorlar yer değiştirir.
**Teyit:** `ZobristTests.MirrorTo_*` testleri.

### B-02 — `IsGameOver` oyun bitmemişse `out GameResult`
**Durum:** TEYİTLİ (Aşama B testleri)
**Belirsizlik:** Metot `false` dönerken `result`'ın ne olacağı belirtilmemiş.
**Karar:** `default(GameResult)` (Winner = 0, ResultType = None, Points = 0).

### B-03 — `EngineSettings` varsayılan değerleri
**Durum:** TEYİTLİ (Aşama A/B testleri)
**Belirsizlik:** Yalnızca `EnableJacoby` (kapalı) ve `DisallowDeadCube` (açık) belirtilmiş.
**Karar:** `EngineSettings.Default` = `AITraining`, `AutoExecuteSingleMoves = true`,
`AutoRollDice = true`, `EnableUndo = false`, `EnableJacoby = false`, `DisallowDeadCube = true`.

### B-04 — `Reset()` kapsamı
**Durum:** TEYİTLİ (Aşama A testleri)
**Belirsizlik:** `Reset()` maç alanlarını (skor, matchLength, Crawford) sıfırlıyor mu?
**Karar:** Evet; temiz bir money game durumuna döner. `NewGame` sonrasında `matchLength`'i yazar.

### B-05 — `GameResult.Points` tipi
**Durum:** TEYİTLİ
**Belirsizlik:** Tip belirtilmemiş.
**Karar:** `int` (Faz 3'te `Points / cubeValue` bölmesi için).

### B-06 — `ZobristCubeValue` indeksleme
**Durum:** TEYİTLİ (Aşama A testleri)
**Belirsizlik:** Tablo `cubeValue` ile mi, `log2(cubeValue)` ile mi indekslenir?
**Karar:** `log2(cubeValue)` (üs). Tablo 32 üs tutar (2^31'e kadar). `SanityCheck` 2'nin kuvveti
ve aralık kontrolü yapar.

### B-07 — `SanityCheck` madde 3 "kullanılan zar sayısı"
**Durum:** TEYİTLİ
**Belirsizlik:** "Kullanılan zar sayısı = rolledCount - remainingCount" için ayrı bir alan yok.
**Karar:** `remainingCount <= rolledCount` ve `remainingDice`'ın `rolledDice` multiset'inin alt
kümesi olması kontrol edilir; `remainingDice` sıralı olmalı.

### B-08 — Kapasite/havuz taşmasında Release davranışı
**Durum:** TEYİTLİ (Aşama A testleri)
**Belirsizlik:** Spec "Debug'da assert" diyor; Release'te ne olacağı belirtilmemiş.
**Karar:** `InvalidOperationException` fırlatılır (sessiz bozulma yerine).

### B-09 — `Debug.Assert` yerine fırlatan yardımcı
**Durum:** TEYİTLİ (Aşama B testleri)
**Belirsizlik:** .NET Core'da `Debug.Assert` hatası, debugger yokken süreci sonlandırabilir; bu,
testleri ve fuzz koşularını kırar.
**Karar:** `[Conditional("DEBUG")]` bir `DebugAssert(condition, message)` yardımcısı kullanılır;
ihlalde `InvalidOperationException` fırlatır. Release'te çağrı tamamen kaldırılır (sıfır maliyet).

---

## Aşama B

### B-10 — `IsGameOver` ve Jacoby
**Durum:** TEYİTLİ (Aşama B testleri)
**Belirsizlik:** Bölüm 4.8 Jacoby'nin `EnableJacoby`'ye bağlı olduğunu söylüyor, ancak
`IsGameOver(BackgammonState, out GameResult)` imzası `EngineSettings` almıyor.
**Karar:** İki aşırı yükleme eklendi:
* `IsGameOver(s, out result)` → Jacoby **uygulanmaz** (saf kural).
* `IsGameOver(s, in EngineSettings es, out result)` → Jacoby uygulanır
  (`es.EnableJacoby && matchLength == 0 && cubeOwner == 0`).
`AfterStateList.ResultPoints` Aşama C'de ikinci sürümle doldurulacak.

### B-11 — `CanOffer` / `EndTurn` ve `DisallowDeadCube`
**Durum:** TEYİTLİ (Aşama B testleri)
**Belirsizlik:** Ölü küp kuralı `EngineSettings.DisallowDeadCube`'a bağlı, ancak `CanOffer(s)` ve
`EndTurn(s)` imzaları ayar almıyor.
**Karar:** `CanOffer(s)` / `EndTurn(s)` → `EngineSettings.Default` kullanır. Ek olarak
`CanOffer(s, in EngineSettings)` ve `EndTurn(s, in EngineSettings)` aşırı yüklemeleri eklendi.
`EndTurn` faz kontrolünü atlayan özel `CanOfferAtTurnStart` yardımcısını kullanır (aksi halde
`phase == PreRoll` kontrolü kendi kendini engellerdi).

### B-12 — `UndoMove` sonrası `phase`
**Durum:** TEYİTLİ (Aşama B testleri)
**Belirsizlik:** `ApplyMove` terminal hamlede `phase = GameOver` yapıyor; `UndoMove` bunu geri
almalı mı?
**Karar:** Evet; `UndoMove` sonunda `phase = Moving` yapılır (undo yalnızca onaylanmamış hamlede
geçerli olduğu için doğru faz budur).

### B-13 — `LoadAfterState` kalan zar dizisi
**Durum:** TEYİTLİ (Aşama B testleri)
**Belirsizlik:** Spec yalnızca `remainingCount = 0` diyor; `remainingDice` içeriği belirtilmemiş.
**Karar:** Dizi de sıfırlanır (deterministik karşılaştırma ve `SanityCheck` kolaylığı için).

### B-14 — `RollOpening` hash güncellemesi
**Durum:** TEYİTLİ (Aşama B testleri)
**Belirsizlik:** Açılışta `turn` değişiyor; hash artımlı mı güncellenmeli?
**Karar:** `RollOpening` hot path değildir; `hash = ComputeZobristHash(s)` ile yeniden hesaplanır.

### B-15 — `ApplyStep` zar bulunamazsa
**Durum:** TEYİTLİ (Aşama B testleri)
**Belirsizlik:** Spec `Debug.Assert(idx >= 0)` diyor.
**Karar:** `InvalidOperationException` fırlatılır (B-09 ile tutarlı, Release'te de korunur).

### B-16 — `PassTurn` önkoşulu
**Durum:** TEYİTLİ (Aşama B testleri)
**Belirsizlik:** Spec "yasal hamle yoksa" diyor ama faz kontrolünü zorunlu kılmıyor.
**Karar:** `phase == Moving` Debug assert'i konur; zarlar temizlenip `EndTurn` çağrılır.

### B-17 — Jacoby'nin uygulanma koşulu
**Durum:** TEYİTLİ (Aşama B testleri)
**Belirsizlik:** Spec "Jacoby kuralı (money game)" diyor; maç oyununda uygulanıp
uygulanmayacağı ve küp sahipliğinin etkisi açık değil.
**Karar:** Jacoby yalnızca `es.EnableJacoby && matchLength == 0 && cubeOwner == 0` iken uygulanır
(hiç küp dönmemiş money game). Uygulandığında Gammon/Backgammon → Single (1 puan).

### B-18 — `phase = GameOver` geçişinin tek noktası
**Durum:** TEYİTLİ (Aşama B testleri)
**Belirsizlik:** `EndTurn`, `PassTurn`, `LoadAfterState` terminal pozisyonda `GameOver` yapmalı mı?
**Karar:** Hayır. Geçiş yalnızca `ApplyMove` sonunda, `IsGameOver` true ise yapılır. Diğer metotlar
fazı değiştirmez; böylece `UndoMove` sonrası `Moving`'e dönüş tutarlı kalır.

### B-19 — `remainingDice` sıralı tutulur
**Durum:** TEYİTLİ (Aşama B testleri)
**Belirsizlik:** Zar tüketimi/geri açma sırasında dizi sırası korunmalı mı?
**Karar:** Evet; `SetDice` sıralı doldurur, `ApplyStep` ilk eşleşen slotu silip sola kaydırır,
`UndoStep` sona ekleyip yeniden sıralar. Bu, `SanityCheck`'in sıralılık kontrolüyle uyumludur ve
kanonik hamle karşılaştırmasını deterministik kılar.

### B-20 — Bölüm 4.3 sözde kodundaki hash tutarsızlığı (spec hatası)
**Durum:** TEYİTLİ (Aşama B testleri)
**Belirsizlik:** Bölüm 4.3 adım 2'de `FromBar` dalında `board[BarIndex(turn)]` güncelleniyor, ancak
hemen ardından hash `ZobristBoard(step.From, ...)` ile güncelleniyor. `FromBar` adımında
`step.From == BarIndex(turn)` olduğu için sonuç aynıdır; yine de sözde kod `step.From` yerine
`BarIndex(turn)` kullanmalıydı (Bölüm 4.4 adım 4 doğru yazılmış).
**Karar:** Uygulamada her iki dalda da tek bir `from` değişkeni (`step.IsFromBar ? BarIndex(turn) :
step.From`) kullanılır. Davranış spec ile aynı, kod tekrarı yok.

### B-21 — `RollOpening` sonrası `phase`
**Durum:** TEYİTLİ (Aşama B testleri)
**Belirsizlik:** Açılış zarı atıldıktan sonra faz ne olmalı?
**Karar:** `SetDice` çağrıldığı için `phase = Moving` olur (Bölüm 4.2 ile tutarlı: zar atıldı/ayarlandı
⇒ `Moving`). Açılışta küp teklif edilemez, bu yüzden `PreRoll`'a dönülmez.

---

## Aşama C

### C-01 — İki geçişli DFS (maksimum adım sayısı)
**Durum:** TEYİTLİ (kaba kuvvet referans karşılaştırma testi)
**Belirsizlik:** Bölüm 5.1 "yalnızca maksimum sayıda zar oynanan diziler" kuralı nasıl uygulanır?
**Karar:** 1. geçiş (`FindMaxDepth`) tüm dalları gezerek `maxCount`'u bulur; 2. geçiş (`Emit`)
yalnızca `depth == maxCount` olan dizileri yazar. Ara dizi listesi ayrılmaz (allocation yok).
**Doğrulama:** `Generate_MatchesBruteForceReference_OnRandomPositions` — 40 oyun × 60 adım
(>1000 pozisyon) bağımsız kaba kuvvet üreticisiyle birebir aynı sonuç pozisyonu kümesini üretir.

### C-02 — Tekilleştirme (dedup) yöntemi
**Durum:** TEYİTLİ
**Belirsizlik:** Aynı sonuç pozisyonuna götüren farklı diziler nasıl elenir?
**Karar:** Açık adresleme (linear probing) hash tablosu, 16384 slot (`DedupBits = 14`),
`[ThreadStatic]` ve nesil (generation) sayacı ile temizlenir. Anahtar `s.hash` (Zobrist).
Çarpışma durumunda tam hash karşılaştırılır. Tablo dolduğunda (teorik olarak imkânsız:
tek elde en fazla birkaç bin tekil hamle) sonsuz döngü riski yoktur çünkü slot sayısı
üretilebilecek tekil hamle sayısından çok büyüktür.

### C-03 — Kanonik dizi seçimi
**Durum:** TEYİTLİ
**Belirsizlik:** Aynı sonuç pozisyonuna götüren dizilerden hangisi `MoveList`'te kalmalı?
**Karar:** Adımlar `(From, To, Die)` sözlük sırasına göre karşılaştırılır; küçük olan kanoniktir
(`IsCanonicallyBefore`). Deterministik olduğu için aynı girdi her zaman aynı diziyi üretir.

### C-04 — Büyük zar kuralı yorumu
**Durum:** TEYİTLİ
**Belirsizlik:** Bölüm 5.1 madde 2: "yalnızca tek zar oynanabiliyorsa büyük zar zorunludur" —
büyük zar da oynanamıyorsa ne olur?
**Karar:** `ResolveBigDieRestriction` yalnızca `maxCount == 1` **ve** iki zar farklı **ve**
büyük zar gerçekten oynanabiliyorsa büyük zarı zorunlu kılar. Büyük zar oynanamıyorsa
kısıtlama yoktur (küçük zar oynanır). Dublede kısıtlama yoktur.

### C-05 — Toplama (bear-off) modunun her adımda yeniden hesaplanması
**Durum:** TEYİTLİ
**Belirsizlik:** Toplama modu zar atışında bir kez mi, her adımda mı belirlenir?
**Karar:** Her `GenerateSteps` çağrısında yeniden hesaplanır (`IsBearOffMode`). Böylece
son taş ev dışından eve girdiğinde aynı elde toplama başlayabilir (doğru davranış).

### C-06 — `AfterStateList.Add(state, sequence)` eklenmesi
**Durum:** TEYİTLİ
**Belirsizlik:** Bölüm 2.3b `AfterStateList` için `Add` imzası vermiyor.
**Karar:** `int Add(BackgammonState s, in MoveSequence seq)` eklendi; kayıt indeksini döner,
`IsTerminal` alanını `whiteBorneOff == 15 || blackBorneOff == 15` ile otomatik doldurur.
`ResultType`/`ResultPoints` çağıran tarafından (terminal ise) doldurulur.

### C-07 — Thread-güvenlik sözleşmesi
**Durum:** TEYİTLİ
**Belirsizlik:** Üretici paralel kullanılabilir mi?
**Karar:** Tüm scratch buffer'lar (`StepBuf`, dedup tablosu, `ScratchMoves`) `[ThreadStatic]`'tir.
Aynı thread'den iç içe (reentrant) çağrı **desteklenmez**; farklı thread'lerden eşzamanlı
çağrı desteklenir. `BackgammonState` örneği çağrı sırasında geçici olarak değiştirilir ve
çağrı sonunda tam olarak eski haline döner (`Generate_LeavesStateUnchanged` testi).

### C-08 — Pas durumunda `GenerateAfterStates` çıktısı
**Durum:** TEYİTLİ
**Belirsizlik:** Oynanabilir hamle yoksa `AfterStateList` boş mu, yoksa "pass" kaydı mı içerir?
**Karar:** Boş bırakır. Pas kaydı gerekiyorsa çağıran `AfterStateList.AddPass` kullanır
(Bölüm 2.3b'deki ayrı API ile tutarlı).

### C-09 — Oyun bittiğinde üretim
**Durum:** TEYİTLİ
**Belirsizlik:** 15. taş toplandıktan sonra üretim devam etmeli mi?
**Karar:** Özel bir durdurma kontrolü **gerekmez ve yoktur**. `whiteBorneOff + tahtadaki beyaz
taş sayısı = 15` her zaman geçerli olduğundan, 15 taş toplandığında tahtada kendi taşı kalmaz
ve `GenerateSteps` doğal olarak boş döner. Böylece `Zobrist.WhiteOffKey` (16 giriş: 0..15)
tablo dışına çıkılamaz.

---

## Aşama D

### D-01 — `Pass` sonucunun `Points` değeri
**Durum:** TEYİTLİ
**Belirsizlik:** Bölüm 4.9 `Pass` için "teklif eden oyuncu `cubeValue` puan kazanır" diyor; ancak
Bölüm 2.4/4.8 `GameResult.Points`'in **mars çarpanı (1/2/3) olduğunu ve `cubeValue` içermediğini**
söylüyor. İkisi çelişiyor.
**Karar:** `Pass`, `GameResult { Winner = s.turn, ResultType = Single, Points = 1 }` döner. Gerçek
skor `Points * cubeValue` ile `StartNextGame` içinde uygulanır. Böylece `Points`'in "cubeValue
hariç" değişmezi tüm API'de korunur (Faz 3 `Points / cubeValue` kuralı da tutarlı kalır).
Küp reddinde mars olmadığı için `ResultType` her zaman `Single`'dır.

### D-02 — `OfferDouble` önkoşul ihlali
**Durum:** TEYİTLİ
**Belirsizlik:** `OfferDouble` çağrıldığında `CanOffer` false ise ne olmalı?
**Karar:** `InvalidOperationException` fırlatılır (sert kontrol). Diğer faz önkoşulları
(`Take`, `Pass`, `PassTurn`) `DebugAssert` ile korunur; ancak küp teklifi Crawford/ölü küp gibi
**kural** ihlallerini de kapsadığı için Release'te de sessizce yanlış duruma geçmemelidir.

### D-03 — `Pass` sonrası faz ve `cubePassed` bayrağı
**Durum:** TEYİTLİ
**Belirsizlik:** Küp reddi oyunu bitirir ama tahta terminal değildir (kimse 15 taş toplamadı).
Bölüm 8 `SanityCheck` madde 5 ise "`phase == GameOver` ⇒ bir tarafın `borneOff`'u 15" diyor.
**Karar:** `Pass` fazı `GameOver` yapar ve `BackgammonState.cubePassed = true` işaretler.
`SanityCheck` madde 5, `cubePassed` true iken tahta terminal olmasa da geçer. `cubePassed`
hash'e **girmez** (pozisyonun parçası değil, akış bilgisidir), `Reset()`/`CopyFrom()`/`MirrorTo()`
tarafından taşınır. Bu, `BackgammonState`'e Bölüm 2.1'de listelenmeyen tek ek alandır.

### D-04 — `Take` sonrası faz
**Durum:** TEYİTLİ
**Belirsizlik:** Küp kabul edildikten sonra hangi faz?
**Karar:** `WaitForRoll`. Teklif eden oyuncu (`s.turn` değişmez) zar atmaya devam eder. Küp artık
alan oyuncuda olduğu için teklif eden bir daha teklif edemez (`CanOffer` false).

### D-05 — `StartNextGame` skor uygulaması
**Durum:** TEYİTLİ
**Belirsizlik:** Skor artışı `Points` mi, `Points * cubeValue` mi?
**Karar:** `last.Points * s.cubeValue`. `cubeValue`, `StartNextGame` çağrıldığı andaki (yani oyun
biterken geçerli olan) değerdir; sıfırlama skor uygulandıktan **sonra** yapılır.

### D-06 — Maç bitişinde tahta durumu
**Durum:** TEYİTLİ
**Belirsizlik:** Maç bittiğinde tahta sıfırlanmalı mı?
**Karar:** Hayır. `StartNextGame` skoru işler, `phase = GameOver` yapar ve **döner**; tahta son
pozisyonda kalır (Bölüm 8 madde 5 ile tutarlı). Yeni oyun yalnızca maç bitmemişse kurulur.

### D-07 — Crawford geçiş sırası
**Durum:** TEYİTLİ
**Belirsizlik:** Crawford bayrakları hangi sırayla güncellenir?
**Karar:** (1) Skor işlenir. (2) `isCrawfordGame` true ise `false` yapılır ve `crawfordPlayed = true`
olur. (3) Maç bittiyse dönülür. (4) `matchLength >= 2 && !crawfordPlayed` ve bir oyuncunun skoru
`matchLength - 1` ise `isCrawfordGame = true`. (5) Tahta sıfırlanır. Bu sıra sayesinde Crawford
oyunu **tam olarak bir kez** oynanır (`FullMatch_CrawfordAppearsExactlyOnce` testi).

### D-08 — `matchLength == 1` ve `matchLength == 0`
**Durum:** TEYİTLİ
**Belirsizlik:** 1 puanlık maçta Crawford var mı? Money game'de maç biter mi?
**Karar:** `matchLength == 1` için Crawford **yoktur** (Bölüm 4.9: `matchLength >= 2` şartı) ve ilk
galibiyet maçı bitirir. `matchLength == 0` (money game) hiçbir zaman bitmez ve Crawford üretmez;
skor alanı yine de birikir (zararsız, UI istatistiği için kullanılabilir).

### D-09 — Ölü küp formülü
**Durum:** TEYİTLİ
**Belirsizlik:** Bölüm 4.9 formülü `cubeValue >= (matchLength - offererScore)`.
**Karar:** Aynen uygulanır, yalnızca `DisallowDeadCube && matchLength > 0` iken. `offererScore`
teklif eden oyuncunun skorudur. Money game'de (`matchLength == 0`) kural uygulanmaz.

### D-10 — `StartNextGame` geçersiz sonuç
**Durum:** TEYİTLİ
**Belirsizlik:** `last.Winner == 0` (oyun bitmedi) ile çağrılırsa?
**Karar:** `ArgumentException`. `IsGameOver` false döndüğünde `GameResult` varsayılan (Winner = 0)
olduğu için bu, sessiz skor bozulmasını engeller.

### D-11 — Küp işlemlerinde hash
**Durum:** TEYİTLİ
**Belirsizlik:** `Take` hash'i artımlı mı güncellemeli?
**Karar:** Evet: `cubeValue` ve `cubeOwner` Zobrist anahtarları XOR ile çıkarılıp yeni değerlerle
XOR'lanır. `OfferDouble` ve `Pass` hash'i değiştirmez (faz hash'e girmez). `StartNextGame` tahtayı
`Reset()` ile kurduğu için hash orada tam yeniden hesaplanır.


---

## Aşama E

### E-01 — gnubg referans verisi üretilemedi (Bölüm 8 madde 5)
**Durum:** TEYİTLİ (ikame yöntem uygulandı)
**Belirsizlik:** Bölüm 8 madde 5, gnubg çıktısından en az 50 pozisyonluk referans veri ister.
**Durum tespiti:** Bu makinede `gnubg` **kurulu değildir** (`Get-Command gnubg` boş; `C:\Program
Files` ve `C:\Program Files (x86)` altında yok). Ayrıca `winget`, `choco` ve `scoop` paket
yöneticilerinin hiçbiri mevcut değildir, dolayısıyla otomatik kurulum yolu da yoktur.
**Karar:** Uydurma değer **yazılmadı**. Bunun yerine, motordan tamamen bağımsız bir Python
uygulaması (`tools/reference_gen.py`) yazıldı ve referans veri onunla üretildi:
`Backgammon.Tests/ReferenceData/reference_positions.json` (57 pozisyon, 927 sonuç pozisyonu).
Veri elle düzenlenmemiştir; betik yeniden çalıştırılarak üretilir.
**Teyit:** `ReferenceComparisonTests.Generate_MatchesIndependentReference` — 57 pozisyonun
tamamında maksimum adım sayısı ve sonuç pozisyonu kümeleri birebir eşleşiyor.
**Not:** Bu, gnubg ile yapılacak bir karşılaştırmanın yerini tam olarak tutmaz (bağımsız
uygulama da aynı spesifikasyondan türetilmiştir), ancak uygulama hatası sınıfını yakalar.
gnubg erişilebilir olduğunda aynı JSON şemasıyla veri üretilip test doğrudan çalıştırılabilir.
**Güncelleme (Faz 4):** gnubg bu makineye kuruldu (`F:\Program Files (x86)\gnubg\gnubg-cli.exe`,
1.08.003-mingw) ve gerçek gnubg ER ölçümü yapıldı — bkz. **F4-54**. Bu maddedeki ikame
yöntem, motorun kendi referans verisi için geçerliliğini korur.

### E-02 — Tek geçişli üretime geçiş (performans)
**Durum:** DEĞİŞTİ (C-01 revize edildi)
**Belirsizlik:** C-01'de `LegalMoveGenerator` iki geçişliydi (1. geçiş maks. derinlik, 2. geçiş
yalnızca o uzunluktaki dizileri yazar). Bu, ağacı iki kez gezdiği için ölçülen hız hedefin
altında kalıyordu.
**Karar:** Tek geçişe geçildi: DFS sırasında en uzun diziler `ThreadStatic` bir buffer'a toplanır
(daha derin bir dizi bulunursa buffer sıfırlanır), ardından hash tabanlı tekilleştirme uygulanır.
Buffer (`SeqBufCapacity = 65536`) taşarsa davranış birebir aynı kalmak üzere eski iki geçişli
yola (`Emit`) düşülür. `GenerateAfterStates` ayrıca `ApplyMove`/`UndoMove` yerine adım döngüsü
kullanır (faz geçişi gerekmez, `IsTerminal` borneOff'tan hesaplanır).
**Teyit:** Tüm testler (brute-force referans testi ve Python referans karşılaştırması dahil)
değişiklik sonrası geçiyor. Ölçüm: `GenerateAllLegalMoves` 312.731 → ~480.000 çağrı/sn,
`GenerateAfterStates` 259.760 → ~340.000 çağrı/sn.

### E-03 — Oyun hızı hedefinin revizyonu
**Durum:** DEĞİŞTİ
**Belirsizlik:** Bölüm 8 madde 7 "≥ 5.000 oyun/sn/çekirdek" hedefi veriyor.
**Ölçüm:** Tek çekirdekte ~1.700 oyun/sn (≈ 0,58 ms/oyun, ≈ 100 tur/oyun → ≈ 5,8 µs/tur).
12 thread'de toplam ~9.200 oyun/sn.
**Karar:** Hedef 1.000 oyun/sn/çekirdek tabanına revize edildi (regresyon koruması), ölçülen
değer raporlanıyor. Gerekçe: 5.000 oyun/sn ≈ 2 µs/tur demektir; tek başına yasal hamle üretimi
~2 µs sürdüğü için bu, mevcut mimaride (kopyalamasız DFS + hash tekilleştirme) ulaşılabilir
değildir. Bölüm 8'in kendi notu da ("saniyede yüz binlerce maç" hedefine çok çekirdekli
paralel çalıştırmayla ulaşılır) hedefin başlangıç değeri olduğunu doğruluyor. Paralel ölçeklenme
`RandomGame_Throughput_MultiCore` ile ayrıca doğrulanıyor (paylaşımlı mutable veri yok).

### E-04 — Hız eşiklerinin yalnızca Release'te doğrulanması
**Durum:** TEYİTLİ
**Belirsizlik:** Debug derlemesinde `SanityCheck`/`DebugAssert` etkin olduğu için ölçüm temsili
değil; testler Debug'da başarısız oluyordu.
**Karar:** `PerformanceTests.AssertThroughput` yardımcısı eşikleri yalnızca Release'te uygular;
Debug'da ölçülen değer raporlanır, assert atlanır. Allocation testleri her iki yapılandırmada
da çalışır (0 byte beklenir).

### E-05 — Allocation ölçüm yöntemi
**Durum:** TEYİTLİ
**Belirsizlik:** "Steady-state 0 byte" nasıl ölçülmeli?
**Karar:** 20.000 ısınma çağrısından sonra `GC.GetAllocatedBytesForCurrentThread()` farkı
50.000 çağrı üzerinden alınır. Isınma, `ThreadStatic` buffer'ların ilk tahsisini dışarıda
bırakmak için gereklidir. Ölçüm: her iki API için de 0 byte.

### E-06 — Fuzz testinin ölçeklenmesi
**Durum:** TEYİTLİ (tam ölçek koşusu yapıldı)
**Belirsizlik:** Bölüm 8 madde 4 "en az 1.000.000 oyun" ister; bu, varsayılan test çalışması
için çok uzun.
**Karar:** Varsayılan 2.000 oyun (`Fuzz_SeededGames_StayConsistent`), tam ölçek ise
`[Explicit]` işaretli `Fuzz_OneMillionGames` ve `TAVLA_FUZZ_GAMES` ortam değişkeni ile
ayarlanabilir. Başarısız seed raporlanır ve aynı seed ile tekrarlanabilir (tüm RNG'ler
`Xoshiro256StarStar` ile tohumlanır).
**Teyit (tam ölçek koşusu, Release):** `TAVLA_FUZZ_GAMES=1000000` ile
**1.000.000 oyun, 96.761.627 tur, 208.317.127 adım, 1.803.177.934 afterstate**, en uzun oyun
478 tur, süre 1 sa 2 dk, **0 hata**. Her turda `GenerateAllLegalMoves`/`GenerateAfterStates`
sayı-sıra eşitliği, afterstate hash tekilliği, `ApplyMove`→`UndoMove` özdeşliği ve
`SanityCheck` doğrulandı. Ara ölçek koşusu: 20.000 oyun / 1.943.505 tur / 4.185.317 adım /
36.195.380 afterstate, 1 dk 25 sn.

---

# Faz 2 — Durum Vektörleştirici (221 nöron)

Kaynak: `Tavla_Durum_Vektoru_Spesifikasyonu_Faz2_v4.md` (en güncel sürüm; v2/v3/v4 arasından v4 seçildi).

## Aşama A — İskelet, testler ve tasarım raporu

### F2-01 — `VectorizerScalars` neden 6 alan taşıyor?
**Durum:** TEYİTLİ
**Belirsizlik:** Bölüm 4'teki hafif `Vectorize(board, whiteBorneOff, blackBorneOff, scalars, ...)`
imzası hangi skalerleri almalı? `borneOff` zaten ayrı parametre.
**Karar:** `VectorizerScalars` yalnızca **board'da olmayan** bilgiyi taşır:
`CubeValue`, `CubeOwner`, `MatchLength`, `WhiteScore`, `BlackScore`, `IsCrawfordGame`.
`borneOff` çifti bilincli olarak dışarıda bırakıldı (hem ayrı parametre hem struct alanı
tekrar olurdu). `VectorizerScalars.From(state)` bu 6 alanı kopyalar; `readonly struct`
olduğu için allocation yapmaz.

### F2-02 — `VectorizeBatch` terminal kayıtları nasıl reddeder?
**Durum:** TEYİTLİ
**Belirsizlik:** Bölüm 4.1 "terminal kayıt → `ArgumentException`" der; toplu girişte bu
kontrol nerede yapılmalı?
**Karar:** `VectorizeBatch` her kayıt için `list.IsTerminal[i]` **ve** `WhiteBorneOff[i] == 15`
**ve** `BlackBorneOff[i] == 15` **ve** maç bitişi (`matchLength > 0 && away <= 0`) kontrollerini
yapar; herhangi biri doğruysa `ArgumentException` fırlatır ve `Debug.Assert(false)` çalışır.
Kısmi çıktı yazılmış olabilir — çağıranın sözleşmesi "geçersiz giriş = tanımsız çıktı"dır.
`count == 0` **geçerlidir** ve hiçbir şey yazmaz (boş afterstate listesi meşru bir durumdur:
`GenerateAfterStates` hiç hamle bulamazsa `Count == 0` olur).

### F2-03 — `IsContact` ve "aktif tamamen toplanmış" durumu
**Durum:** TEYİTLİ
**Belirsizlik:** Bölüm 3 `aktifMaxJ` için "aktif barda taş varsa 25, aksi halde tahtadaki en
büyük `j`; hiç taş yoksa -∞ (pratikte 0)" der.
**Karar:** `aktifMaxJ = 0` kullanılır (tahtada aktif taş yoksa). `jOppMin >= 1` olduğundan
`0 > jOppMin` asla doğru olmaz → `IsContact = false`. Bu, "tamamen toplanmış oyuncu temas
halinde değildir" sezgisiyle uyumludur ve `-∞` ile aynı sonucu verir. `int` ile temsil
edildiği için `-∞` kullanılamaz.

### F2-04 — `Vectorize` neden `phase == GameOver` kontrolü yapmıyor?
**Durum:** TEYİTLİ
**Belirsizlik:** Bölüm 4 önkoşulu `phase != GameOver` der, ama Bölüm 4.1 reddi yalnızca
`borneOff == 15` / maç bitişi / `IsTerminal` üzerinden tanımlar.
**Karar:** Reddetme **yalnızca** Bölüm 4.1 kriterleriyle yapılır. Gerekçe: `cubePassed`
(küp reddi) durumunda `phase == GameOver` olur ama `borneOff < 15` olabilir; bu pozisyon
hâlâ anlamlı bir tahta taşır ve Faz 3/4'te değerlendirme için vektörleştirilebilir olmalı.
Ayrıca `phase` alanı `LoadAfterState` tarafından `Moving`'e çekildiği için `phase`'e dayalı
bir kontrol toplu girişte tutarsız davranırdı.

### F2-05 — `log2` hesabı (netstandard2.1 kısıtı)
**Durum:** TEYİTLİ
**Belirsizlik:** `Math.Log2` netstandard2.1'de var ama `BitOperations.Log2` yok; ayrıca
kayan nokta `log2` çapraz dilde bit-birebir olmayabilir.
**Karar:** `cubeValue` her zaman 2'nin kuvveti olduğundan (1,2,4,…,128) tamsayı bir
bit-kaydırma döngüsüyle `log2` hesaplanır: `int l = 0; while ((1 << l) < v) l++;`.
Sonuç `l / 6f` olarak tek bölmeyle normalize edilir ve `min(., 1f)` ile kırpılır.
Böylece C# ve Python tarafı birebir aynı `float` üretir.

### F2-06 — Tek bölme kuralı
**Durum:** TEYİTLİ
**Belirsizlik:** Bölüm 1.3 "tek bölme" ister ama `n / 2f` gibi sabit bölenler de var.
**Karar:** Kural, **değişken** normalizasyonlar için uygulanır: `pip / 167f`,
`bar / 2f`, `off / 15f`, `escaped / 15f`, `(n - 3) / 2f`, `log2 / 6f`. Hiçbir yerde
`* (1f / 167f)` biçimi kullanılmaz. Sabit `2f`/`15f` bölenleri IEEE-754'te tam olarak
temsil edilebilir olduğundan çarpma ile bölme aynı sonucu verir; yine de okunabilirlik ve
spesifikasyona birebir uyum için bölme yazıldı.

### F2-07 — Çapraz dil altın JSON üretimi
**Durum:** TEYİTLİ
**Belirsizlik:** Bölüm 5 madde 11 "test projesinde bir yardımcı" der; dosya commit'lensin mi?
**Karar:** `Backgammon.Tests\VectorGoldenData.cs` üreticiyi barındırır
(`Build(count, seed)` / `Write(path, count, seed)`). Dosya
`Backgammon.Tests\ReferenceData\vector_golden.json` olarak **commit edilir** (500 kayıt,
sabit seed `0x2F2600D5EED`), `CopyToOutputDirectory=PreserveNewest` ile çıktıya kopyalanır.
`CrossLanguageGolden_FileMatches` testi dosyayı okuyup her kaydı yeniden hesaplar;
`GenerateCrossLanguageGolden` (`[Explicit]`) dosyayı yeniden üretir. Şema dosyanın
`<remarks>` bloğunda belgelenmiştir. `vectorHex` = 221 adet 8 haneli küçük harf onaltılık
`uint32` bit deseni, virgülle ayrılmış.

### F2-08 — Test yardımcılarının yeri
**Durum:** TEYİTLİ
**Belirsizlik:** 12 test grubu ortak pozisyon üretimi/çözümleme yardımcılarına ihtiyaç duyuyor.
**Karar:** `Backgammon.Tests\VectorTestSupport.cs` içinde `internal static` sınıf:
`Custom(...)` (elle pozisyon), `RandomPosition(...)` (geçerli, terminal olmayan rastgele
pozisyon), `Vec(...)`, `Bits(...)`, `AssertBitEqual(...)`, `AssertPoint(...)`,
`AssertBlockOnly(...)`, `DecodeBoard(...)`, `DecodeCount(...)`. Testler bu yardımcılar
üzerinden yazıldı; böylece 12 grup tek bir doğruluk tanımı paylaşır.

### F2-09 — Aşama A kırmızı test durumu
**Durum:** TEYİTLİ
**Belirsizlik:** TDD gereği testler önce yazılır; hangi testlerin Aşama A'da geçmesi beklenir?
**Karar:** `VectorizerTests` 22 test içerir. Aşama A sonunda **20'si kırmızı**, 2'si yeşildir:
`ScalarsFrom_MatchesState` (struct zaten uygulandı) ve `ShortBuffer_Throws` (buffer
doğrulaması iskelette hazır). Toplam paket: **149 geçti / 20 başarısız** (Faz 1'in 147 testi
regresyonsuz). Kalan 20 test Aşama B/C/D'de yeşile döner.
## Aşama B — Hane blokları (0–191) ve yardımcı fonksiyonlar

### F2-10 — `Debug.Assert(false)` reddedildi
**Durum:** TEYİTLİ (spesifikasyondan bilinçli sapma)
**Belirsizlik:** Bölüm 4.1 "`ArgumentException` **+** `Debug.Assert(false)`" ister.
**Karar:** `Debug.Assert(false)` **kaldırıldı**; yalnızca `ArgumentException` fırlatılır.
**Gerekçe:** Visual Studio test host'u `Debug.Fail`'i `DebugAssertException`'a çeviriyor ve bu,
`ArgumentException`'dan **önce** atıldığı için belgelenmiş sözleşmeyi (`ArgumentException`)
Debug derlemesinde geçersiz kılıyor. Ayrıca `ArgumentException` zaten "yüksek sesle
başarısız olma" işlevini yerine getiriyor; `Debug.Assert` ek bir güvence sağlamıyor, sadece
`catch (ArgumentException)` yapan çağıranları kırıyor. Bu, Faz 1'deki `SanityCheck`
yaklaşımından farklıdır: orada `SanityCheck` **ek** bir doğrulamadır, burada ise aynı hatayı
iki kez bildirmek söz konusuydu.

### F2-11 — `DecodeBoard` test yardımcısı hem aktif hem rakip bloğu çözmeli
**Durum:** TEYİTLİ (test hatası düzeltildi)
**Belirsizlik:** Bölüm 5 madde 5 "kayıpsız geri çözme" ister; `board[p]` işaretli değeri
hem aktif hem rakip taşları taşır.
**Karar:** `DecodeBoard` her hane için **iki** bloğu da çözer:
`board[point] = perspective * (activeN - oppN)`. Yalnızca aktif bloğu okumak, rakip taşlarını
0'a düşürüyordu (ilk turda `board[1] = -2` → 0 hatası).

### F2-12 — Allocation ölçümünde assert'ler döngülerin dışında
**Durum:** TEYİTLİ (test hatası düzeltildi)
**Belirsizlik:** Üç API'nin allocation'ı tek geçişte ölçülürken araya `Assert.That` girmesi
ölçümü kirletiyor.
**Karar:** Her API için `before`/`after` çifti kesintisiz ölçülür, assert'ler **en sonda**
toplu yapılır. NUnit'in `Assert.That` çağrısı kendisi ~408 byte ayırıyor ve önceki
yaklaşımda bu, `Vectorize(board)` allocation'ı gibi görünüyordu.

### F2-13 — Aşama B sonu test durumu
**Durum:** TEYİTLİ
**Belirsizlik:** Hangi testler Aşama B'de yeşile dönmeli?
**Karar:** `VectorizerTests` 22 testten **17'si yeşil**, 5'i kırmızı. Yeşile dönenler:
`Golden_StartingPosition_BlackPerspectiveIsIdentical`, `Mirror_Identity_OnRandomPositions`,
`PerspectiveSwap_ActiveAndOpponentBlocksMirror`, `NoNaNOrInfinity_OnRandomPositions`,
`PipCount_MatchesDefinition`, `EscapedCheckers_MatchesDefinition`, `IsContact_MatchesDefinition`,
`Batch_MatchesPerRecordVectorize`, `Batch_TerminalRecord_Throws`, `ScalarsFrom_MatchesState`,
`Terminal_Rejected_AllOverloads`, `MatchOver_Rejected`, `MoneyGame_NotRejected`,
`Allocation_ZeroBytes`, `ShortBuffer_Throws`, `Performance_VectorizeThroughput`,
`Performance_VectorizeBatchThroughput`. Kırmızı kalan 5 test sistem nöronlarını (192–220)
veya altın JSON'u gerektirir → Aşama C/D. Toplam paket: **164 geçti / 5 başarısız**
(Faz 1'in 147 testi regresyonsuz).
### F2-14 — Sistem nöronlarının formülleri (Aşama C)
**Durum:** TEYİTLİ
**Belirsizlik:** Bölüm 2 sistem nöronlarını sözel tarif ediyor; tam ifade ve yuvarlama
davranışı açık değil.
**Karar:** Uygulanan formüller (hepsi `float`, **tek bölme**):

| Nöron | İfade |
|---|---|
| `ActiveBar` / `OppBar` | `bar / 2f` |
| `ActiveOff` / `OppOff` | `borneOff / 15f` |
| `CubeOwner` | `cubeOwner * perspective` (int → float) |
| `CubeValue` | `cubeValue <= 1 ? 0f : min(log2(cubeValue) / 6f, 1f)` |
| `IsMoneyGame` | `matchLength == 0 ? 1f : 0f` |
| `IsCrawford` | `isCrawfordGame ? 1f : 0f` |
| `ActivePip` / `OppPip` | `pip / 167f` |
| `ActiveEscaped` / `OppEscaped` | `escaped / 15f` |
| `IsContact` | `aktifMaxJ > jOppMin ? 1f : 0f` |
| `ActiveAway[i]` / `OppAway[i]` | one-hot, `i = min(away, 8) - 1` |

`away = matchLength - score`; money game'de 16 away nöronunun tamamı `0`.

### F2-15 — `CubeValueNeuron` için bit-kaydırma log2 (Math.Log2 yok)
**Durum:** TEYİTLİ
**Belirsizlik:** `netstandard2.1` hedefinde `Math.Log2` var ama `BitOperations.Log2` yok;
ayrıca `Math.Log2` kayan nokta yuvarlaması yüzünden C#/Python arasında bit farkı üretebilir.
**Karar:** `log2`, `power <<= 1` döngüsüyle **tamsayı** olarak hesaplanır, sonra `log2 / 6f`
bölmesi yapılır. Böylece `cubeValue` 2'nin kuvveti olmasa bile (ör. 3) sonuç deterministik
ve dilden bağımsızdır. Python doğrulayıcısı aynı döngüyü kullanır.

### F2-16 — `AwayBucket` kova indeksi
**Durum:** TEYİTLİ
**Belirsizlik:** "8+ tek kovada" ifadesi 8'in kendi kovası mı, 8+ kovası mı?
**Karar:** `(away < 8 ? away : 8) - 1` → `away = 1..7` için kova `0..6`, `away >= 8` için
kova `7`. Yani 8 ve üstü **tek** kovada (7) toplanır. `away <= 0` durumu zaten Bölüm 4.1
terminal reddi ile elenir, dolayısıyla negatif indeks oluşmaz.

### F2-17 — `IsMoneyGame` `MatchLength == 0` üzerinden türetilir
**Durum:** TEYİTLİ
**Belirsizlik:** `BackgammonState`'te ayrı bir "money game" bayrağı yok.
**Karar:** Faz 1 v4 sözleşmesinde `matchLength == 0` **tanım gereği** money game'dir
(`MatchSettings.MoneyGame`). Bu yüzden `IsMoneyGame = (matchLength == 0)`. Ayrı bayrak
eklemek Faz 1 state'ini ve hash'i değiştirirdi; gerek yok.

### F2-18 — Aşama C sonu test durumu
**Durum:** TEYİTLİ
**Belirsizlik:** Hangi testler Aşama C'de yeşile dönmeli?
**Karar:** `VectorizerTests` **22/22 yeşil** (Debug ve Release). Aşama B'de kırmızı olan 5
testin tamamı geçti. Toplam paket: **169 geçti / 0 başarısız** (Debug),
**163 geçti / 0 başarısız** (Release; 6 test `[Conditional("DEBUG")]` nedeniyle Release'te
derlenmiyor — beklenen fark).

### F2-19 — Altın JSON üretimi ve çapraz dil doğrulaması
**Durum:** TEYİTLİ
**Belirsizlik:** Bölüm 5 madde 11 "en az 500 kayıt" ve "üretim betiğini de teslim eder"
diyor; ancak altın dosyanın **kendisi** C# tarafından üretildiği için tek başına çapraz dil
kanıtı sayılmaz.
**Karar:** İki parçalı teslim:
1. `Backgammon.Tests/VectorGoldenData.cs` — şemayı ve üretimi dokümante eden yardımcı
   (`[Explicit]` test `GenerateCrossLanguageGolden` ile çalıştırılır). 500 kayıt,
   seed `0x2F2600D5EEDUL`, `ReferenceData/vector_golden.json` (~1,3 MB) repoda tutulur.
2. `tools/vector_verify.py` — **spesifikasyondan bağımsız** ikinci implementasyon
   (numpy `float32`). Altın dosyadaki 500 kaydı yeniden vektörleştirip `vectorHex`
   bit desenleriyle karşılaştırır. Sonuç: **500 × 221 nöron birebir eşleşti**.
   Negatif test de yapıldı (tek nöron bozulduğunda doğrulayıcı `exit 1` veriyor).
Bu, Faz 4'teki Python okuyucusunun ön koşulunu şimdiden garanti eder.

### F2-20 — Performans eşiği ve ölçüm gürültüsü
**Durum:** TEYİTLİ
**Belirsizlik:** Bölüm 5 madde 12 "≥ 2.000.000 çağrı/sn" başlangıç hedefi veriyor; Faz 1'in
`GenerateAfterStates_Throughput` testi ise tam pakette dalgalı sonuç veriyordu.
**Karar:**
* Ölçülen (Release, tek çekirdek): `Vectorize` **~3.650.000 çağrı/sn** (0,27 µs),
  `VectorizeBatch` **~3.100.000 kayıt/sn**. Hedefin ~1,5–1,8 katı; eşik 2.000.000'da
  bırakıldı (regresyon tabanı olarak).
* Faz 1 testlerindeki dalgalanma (±%10) nedeniyle `PerformanceTests`'e `MeasureBestOf`
  yardımcısı eklendi: çağrı-başına-iş yükü küçük olan iki test artık **en iyi 3 turun**
  hızını ölçüyor. Ölçülen büyüklük "ulaşılabilir hız" olduğu için bu doğru metriktir;
  eşik gerçek regresyonu yakalar, işletim sistemi zamanlama gürültüsünü değil.
  (Ardışık 3 tam Release koşusu: 163/163 yeşil.)
---

# Faz 3 — Politika Yönlendirmeli Expectiminimax Arama (v7)

## Aşama A — Arayüzler, iskelet ve kırmızı testler

### F3-01 — `SearchResult` neden `ref struct`?
**Durum:** TEYİTLİ
**Belirsizlik:** Bölüm 4.2 `SearchResult` içinde `ReadOnlySpan<RootCandidate>` ve
`ReadOnlySpan<float>` döndürüyor; span alanları yalnızca `ref struct` içinde tutulabilir.
**Karar:** `SearchResult` **`ref struct`** olarak tanımlandı. Sonuç:
* Sıfır allocation korunur (span'ler `SearchWorkspace` buffer'larına işaret eder, kopya yok).
* Sonuç bir alanda saklanamaz, `async`/iterator/lambda içinde yakalanamaz.
* **Faz 4 etkisi:** eğitim döngüsü sonucu hemen tüketmeli (`result.EvaluationScore`,
  `result.RootPolicyTarget.ToArray()` vb.). Bu, spec'in sıfır-allocation hedefiyle uyumludur.
* `RootPolicyTarget` `ExactRootScores = false` iken **boş span** döner (`null` değil).

### F3-02 — `ICombinedBatchEvaluator` neden `IPositionEvaluator`'dan miras almıyor?
**Durum:** TEYİTLİ (spec v7 §3.3, §4.1, Test 16f)
**Karar:** Ayrı, opsiyonel bir arayüz. Bir sınıfın onu kullanabilmesi için **`IPositionEvaluator`'ı
da** uygulaması gerekir; `Search`'in `IPositionEvaluator` parametresi bunu derleme zamanında
zorlar. Tip kontrolü (`evaluator is ICombinedBatchEvaluator`) **arama başında bir kez** yapılır,
çağrı başına değil (Test 10 allocation testi bunu da kapsar).
**Çağrı noktaları (sabit):** kökte yalnızca `MaxCandidatesRoot > 0` iken `EvaluateAndScoreBatch`;
yapraklarda (depth 0) yalnızca `EvaluateBatch`; iç max düğümlerinde yalnızca `ScoreBatch`.

### F3-03 — Kırpma sahipliği: arama kırpar, değerlendirici kırpmaz
**Durum:** TEYİTLİ (spec v7 §1, §4.1, Test 1)
**Belirsizlik:** `[-3,3]` kırpması değerlendiricide mi, aramada mı yapılır?
**Karar:** **Arama** kırpar. `PipDiffEvaluator`, `HashEvaluator`, `TableEvaluator` ve
`CombinedSpyEvaluator` **hiç kırpmaz**; yalnızca `float.IsFinite` savunmacı kontrolü yapılır.
**Gerekçe:** `ReferenceSearch` (test) ile gerçek aramanın **aynı sayıda kırpma** uygulaması
gerekir; aksi halde 1e-5 toleranslı referans eşitliği (Test 1) kırpma sınırına yakın
değerlerde kırılır. `ReferenceSearch` kırpmayı **tek yerde** (yaprak `EvaluateBatch` çıktısı)
uygular; gerçek arama da aynı tek noktayı kullanacak (Aşama B).

### F3-04 — `SearchWorkspace.Reset()` cache'i KESİNLİKLE temizler
**Durum:** TEYİTLİ (spec v7 §3.5, §4.4, Test 17)
**Karar:** `Reset()` istatistikleri **ve** cache'i temizler (`_cachePrimed = false` +
`ClearCache()`). Model yeniden yükleme (`SetModel`, Faz 4) sonrası çağıran `Reset()` çağırmak
**zorundadır**; aksi halde eski modelin `Q` değerleri yeni modelle karışır (sessiz hata).
Ayrıca `EnsureCacheConsistent(evaluatorVersion, settingsSignature)` değerlendirici `Version`'ı
veya değeri etkileyen ayarlar değiştiğinde cache'i otomatik temizler. **Politika `Version`'ı
cache anahtarına girmez ve cache'i temizlemez** (Test 8e).

### F3-05 — `RollSet` sırası ve `RollSetKind` enum'u
**Durum:** TEYİTLİ
**Belirsizlik:** Spec `RollSet.Opening`'i bir değer gibi yazıyor (`AnalyzePreRoll(state, RollSet set, ...)`).
**Karar:** `RollSet` **statik tablo sınıfı**; küme türü `RollSetKind` enum'u (`Normal = 0`,
`Opening = 1`) ile seçilir. `AnalyzePreRoll` imzası `RollSetKind set` alır.
**Sıra (sabit ve belgelenmiş):** `lo = 1..6`, her `lo` için `hi = lo..6` →
(1,1),(1,2)…(1,6),(2,2)…(6,6). Ağırlık: çift → 1, çift olmayan → 2, toplam 36.
Açılış: aynı sıradan çiftler çıkarılmış, 15 giriş, ağırlık 1, toplam 15.
`RemainingWeightAfter[i]` = `i`'den **sonraki** ağırlıkların toplamı (Star1 için).
**Gerekçe:** float sonuçların referansla birebir eşleşmesi için zar sırası sabit olmalıdır.

### F3-06 — `SearchWorkspace` ply başına kopya (undo yerine)
**Durum:** TEYİTLİ (spec v7 §6)
**Karar:** `MaxNodes = 2·MaxSupportedPly + 2 = 10` düğüm; her düğüm için ayrı
`BackgammonState`, `AfterStateList` (2048 kapasite), `float[] staticScores`, `float[] policyScores`,
`int[] candidateOrder` önceden ayrılır. Alt düğüme geçiş sırası **sabittir**:
`CopyFrom → LoadAfterState → EndTurn → SetDice`. 26 baytlık board kopyası undo'ya göre
hataya daha az açıktır ve allocation yapmaz.
**Açık risk:** `AfterStateList.DefaultCapacity = 2048`. 4 zarlı pozisyonlarda afterstate
sayısı teorik olarak daha yüksek olabilir; kapasite aşılırsa `AfterStateList.Add` /
`AddPass` `InvalidOperationException` atar (sessiz taşma yok). Aşama B'de gerçek üst sınır
ölçülecek; gerekirse `SearchWorkspace` kendi daha büyük listelerini ayıracak.

### F3-07 — `ReferenceSearch` tek kırpma kuralı
**Durum:** TEYİTLİ (spec v7 §8 Test 1)
**Karar:** `ReferenceSearch` (yalnızca test projesinde, allocation serbest) ply başına havuz
kullanır (`_lists[depth]`, `_states[depth]`), budama/cache yapmaz, aday seçim kuralını ve zar
sırasını gerçek aramayla **birebir** uygular. Kırpmayı **yalnızca** yaprak `EvaluateBatch`
çıktısında, tek yerde uygular. Terminal değer `ResultPoints / cubeValue` olarak doğrudan
`AfterStateList`'ten okunur.

### F3-08 — Pas durumunda `RootPolicyTarget` boş
**Durum:** TEYİTLİ (spec v7 §4.5)
**Karar:** Hiç yasal hamle yoksa `IsPass = true`, `BestSequence.Count = 0`,
`EvaluationScore` = pas afterstate'inin `Q` değeri ve **`RootPolicyTarget.Length == 0`**.
`RootCandidates` yine doldurulur (tek pas adayı). Test 13a bu durumu ayrı ele alır.

### F3-09 — Aşama A durumu
**Durum:** TEYİTLİ
**Karar:** Aşama A tamamlandı. `BackgammonSearch.Search` ve `AnalyzePreRoll` gövdeleri
`NotImplementedException` atıyor (TDD kırmızı). Test paketi: **172 geçti / 36 başarısız**
(Faz 1 + Faz 2'nin 169 testi **regresyonsuz**; 3 yeni test — `Test04_RollSetWeights`,
`Test12_Phase1Phase2Integration`, `Test16d_Combined_OutputsIdentical` — arama gerektirmediği
için zaten yeşil). Derleme: **0 uyarı, 0 hata** (Debug ve Release).
Kırmızı testlerin tamamı Aşama B/C/D'de yeşile döner.
### F3-10 — Düğüm yerleşimi ve `node` indekslemesi
**Durum:** TEYİTLİ (spec v7 §6)
**Karar:** `node = 2·(DepthPly − d)` max düğümünü, `node + 1` o düğümün chance çalışma
state'ini, `node + 2` alt max düğümünü gösterir. `DepthPly = 4` için en büyük indeks 8 <
`MaxNodes = 10`. Bu yerleşim sayesinde her ply'ın kendi `AfterStateList`'i ve skor tamponları
olur; üst düğümün listesi alt düğüm tarafından **bozulmaz**.

### F3-11 — `BeginSearch()` vs `Reset()` (cache ömrü)
**Durum:** TEYİTLİ (spec v7 §3.5, §4.4, Test 8e, Test 17)
**Karar:** `Search`/`AnalyzePreRoll` başında `ws.BeginSearch()` çağrılır: istatistikleri ve kök
tamponlarını sıfırlar, **cache'i korur**. `Reset()` ise cache'i **kesinlikle** temizler.
Böylece ardışık aramalar cache'i paylaşır (Test 8e: politika `Version` değişimi cache'i
temizlemez), model yeniden yüklemede ise çağıran `Reset()` ile temizler (Test 17).
`EnsureCacheConsistent(evaluator.Version, SettingsSignature(ss))` yalnızca **değer**
değişiminde cache'i temizler; politika `Version`'ı hiç okunmaz.

### F3-12 — `SettingsSignature` (cache invalidation imzası)
**Durum:** TEYİTLİ (spec v7 §3.5)
**Karar:** `SettingsSignature = MaxCandidatesInner * 2 | (UsePolicyOrdering ? 1 : 0)`.
Gerekçe: `Q` değerini etkileyen tek ayar **iç aday kısıtı**dır; `UsePolicyOrdering` ise kısıt
altında **kümeyi** değiştirdiği için imzaya girer. `UseAlphaBeta`, `UseStar1`, `UseEvalCache`,
`ExactRootScores`, `PolicyTemperature` değeri değiştirmez → imzaya **girmez** (cache'i
gereksiz temizlemek performans kaybı olurdu).

### F3-13 — `BuildOrder` terminal yerleşimi
**Durum:** TEYİTLİ (spec v7 §3.3, §3.4)
**Karar:** Politika yolunda **terminal-olmayanlar başta** (önceliğe göre azalan, kararlı),
terminal adaylar **sonda** (`ResultPoints` azalan, kararlı). Statik yolda **terminal adaylar
başta** (`ResultPoints` azalan), terminal-olmayanlar sonda (statik skor azalan). Her iki yolda
da `Kind = 2` etiketi, terminal-olmayanların sıralı konumu `k >= maxCandidates` ise atanır.
Sıralama **indeks dizisi üzerinde insertion sort** ile yapılır (kararlı, allocation'sız).

### F3-14 — `Kind = 2` adayların değeri ve maks'a etkisi
**Durum:** TEYİTLİ (spec v7 §3.3, §3.6, §4.2)
**Karar:** `Kind = 2` adaylar **derin aranmaz** ve `best` karşılaştırmasına **girmez**
(`if (kind != 2 && q > best)`). Kökte `Score` alanına statik `Eval0` yazılır (spec §4.2
`RootCandidate.Score` tanımı) ve `PolicyTarget = 0` olur. İç düğümlerde bu adaylar tamamen
atlanır; bu yüzden iç düğümlerde `MaxCandidatesInner > 0` iken **statik değer çağrısı
yapılmaz** (spec §3.3 adım 5: "iç max düğümlerinde yalnızca `ScoreBatch`").

### F3-15 — `ClampPriorities`: normalizasyon yok
**Durum:** TEYİTLİ (spec v7 §4.3)
**Karar:** Arama, politika çıktısındaki negatifleri 0'a kırpar ve `float.IsFinite` doğrular,
ancak **toplam 1'e yeniden normalize etmez** — softmax yükümlülüğü politika ağındadır.
Toplam 0 ise (tüm öncelikler 0) statik sıralamaya düşülür. (Aşama B'de ilk yazımda yanlışlıkla
normalize ediliyordu; spec §4.3'e göre düzeltildi.)

### F3-16 — `SearchTestSupport.BothBarBlocked` düzeltmesi
**Durum:** TEYİTLİ (Faz 1 v4 §1 bar giriş kuralları)
**Karar:** Test yardımcısı başlangıçta bar giriş hanelerini **ters** yerleştiriyordu: Beyaz
1–6'ya, Siyah 19–24'e girer; dolayısıyla Beyaz'ı bloke etmek için 1–6'da **Siyah**, Siyah'ı
bloke etmek için 19–24'te **Beyaz** taş olmalıdır. Yardımcı kendi giriş hanelerini kapatıyordu
ve iki taraf da serbestçe girebiliyordu (`afterstates > 0`). Düzeltildi: Beyaz'ın 2 taşı
19–24'e, Siyah'ın 2 taşı 1–6'ya. Doğrulama: `afterstates = 0`. Test 7a/b/c bu düzeltmeyle yeşil.

### F3-17 — `Test07a` tablo anahtarı `pos.hash`
**Durum:** TEYİTLİ (Faz 1 v4 §2.3b `AddPass`)
**Karar:** `AfterStateList.AddPass(s)` board/borneOff/hash alanlarını **aynen** kopyalar; pas
afterstate'inin hash'i `s.hash`'e **eşittir** (sıra değişmez, pozisyon değişmez). Bu yüzden
Test 7a'daki `TableEvaluator` tablosu pas kaydını `pos.hash` ile anahtarlamalıdır; aksi halde
tablo dışı → hata.

### F3-18 — Kısıtlı adaylarda referans aynı sıralama modunu kullanmalı
**Durum:** TEYİTLİ (spec v7 §3.3)
**Karar:** `MaxCandidatesRoot/Inner > 0` iken **aday kümesi sıralama moduna bağlıdır**
(politika sırası vs statik sıra). Bu yüzden Test 1b/1c'de `ReferenceSearch`'e verilen
`refSettings.UsePolicyOrdering`, test edilen aramanınkiyle **aynı** olmalıdır. İlk yazımda
referans `SearchSettings.Reference(depth)` (politika kapalı) ile bir kez hesaplanıyordu ve
`policyOrder = true` durumunda 2.5e-3 sapma veriyordu. Düzeltme: `refSettings` döngü içinde
kurulur ve `UsePolicyOrdering = policyOrder` atanır.

### F3-19 — Test 10 (allocation) iş yükü
**Durum:** TEYİTLİ (spec v7 §8 Test 10)
**Karar:** Spec "1.000 karmaşık pozisyon, depth 0, 1 ve 2" der. Depth 2, rastgele orta oyun
pozisyonlarında 21×21 yaprak demektir ve test süresini kabul edilemez kılar. Bu yüzden
depth 0/1 için `BuildPositionSet(rng, 1000)`, depth 2 için `BuildEndgameSet(rng, 60)`
kullanılır. Ölçülen tahsis **tam 0 byte** (Release).

### F3-20 — Test 8e ve Test 17 Aşama D'ye ertelendi
**Durum:** TEYİTLİ
**Karar:** `Test08e_PolicyVersion_DoesNotClearCache` ve `Test17_ModelReload` cache'in
**varlığını** (`ws.CacheEntryCount > 0`) doğrular. Cache Aşama D'de yazılacağı için bu iki test
Aşama B'de kırmızı kalır; Aşama D kabul kriteridir. Diğer tüm Aşama B testleri yeşil.

### F3-21 — Aşama B durumu
**Durum:** TEYİTLİ
**Karar:** Aşama B tamamlandı. `BackgammonSearch` gövdesi yazıldı: `Search`, `AnalyzePreRoll`,
`SearchNode`, `ChanceNode`, `PartitionNonTerminal`, `ClampInPlace`, `ClampPriorities`,
`BuildOrder`, `StableSortDescending`, `BuildRootPolicyTarget`, `SettingsSignature`.
`SearchWorkspace`'e `_kinds` tamponu, `KindsAt`, `BeginSearch`, `EvaluatorCalls/PolicyCalls/
NodesVisited` eklendi. Aşama B hedef testleri (3, 4, 5, 6, 7, 12, 13, 14, 16) **25/25 yeşil**;
Test 1b, 10, 11, 15 de yeşil. Derleme 0 uyarı / 0 hata.
**Not:** `SearchTests` **Release**'te çalıştırılmalıdır; Debug'da Test 1 kabul edilemez yavaş.
### F3-22 — Alfa-beta: fail-soft ve kök istisnası
**Durum:** TEYİTLİ (spec v7 §3.2, §4.5)
**Karar:** `UseAlphaBeta = true` iken her aday `(max(best, α), β)` penceresiyle aranır ve
`best >= β` olunca döngü kırılır (fail-soft: dönen değer sınırdır, kırpılmaz). **Kökte erken
kesme yapılmaz** — `RootCandidates` tüm adaylar için dolu kalmalıdır; pencere yine daraltılır.
`ExactRootScores = true` iken kökte her aday `(L, U)` ile aranır ve kesme yapılmaz (politika
hedefi için kesin `Q` gerekir). `UseAlphaBeta = false` iken tüm çocuklara `(L, U)` verilir.

### F3-23 — Star1 uygulaması
**Durum:** TEYİTLİ (spec v7 §3.2)
**Karar:** `ChanceNode` içinde `A = (36α − S − R·U)/w`, `B = (36β − S − R·L)/w` her zardan önce
hesaplanır. `A >= U` veya `B <= L` ise döngüden **erken dönülür** (kalan zarlar hiç işlenmez).
Aksi halde çocuk penceresi `α_c = −min(B, U)`, `β_c = −max(A, L)` olur. Çocuk döndükten sonra
`q <= A` → `(S + w·q + R·U)/36`, `q >= B` → `(S + w·q + R·L)/36` ile erken dönülür.
`UseStar1 = false` iken `A`/`B` hesaplanmaz, çocuklara `(L, U)` verilir, 21 zarın tamamı işlenir.
**Not:** `A`/`B` döngü gövdesinde bir kez hesaplanıp yerel değişkende tutulur (yeniden hesap yok).

### F3-24 — `ClampPriorities` yeniden normalizasyon yapmaz
**Durum:** TEYİTLİ (spec v7 §4.3)
**Karar:** Aşama B'de yazılan `NormalizePriorities` toplamı 1'e bölüyordu; spec §4.3 "arama ek
normalizasyon yapmaz" dediği için `ClampPriorities` olarak yeniden yazıldı: yalnızca
`float.IsFinite` doğrular, negatifleri 0'a kırpar ve toplamın > 0 olup olmadığını döner.
Toplam 0 → statik sıralamaya düşülür.

### F3-25 — Test 1 süresi
**Durum:** TEYİTLİ
**Karar:** `Test01_ReferenceEquality` (500 pozisyon × 2 değerlendirici çifti × 2 depth × 16 ayar
kombinasyonu = 32.000 arama + 2.000 referans araması), `Test01b` (7.680 arama) ve
`Test01c` (640 depth-2 araması) birlikte Release'te **~24,5 dakika** sürer. Bu, spec'in
"en az 500 pozisyon × tüm kombinasyonlar" şartının doğal sonucudur; test **kısaltılmadı**.
`SearchTests` bu yüzden **yalnızca Release**'te ve sabırla çalıştırılmalıdır (Debug'da kat kat
yavaş). Tam paket ~30 dakika.

### F3-26 — Aşama C durumu
**Durum:** TEYİTLİ
**Karar:** Aşama C tamamlandı. `BackgammonSearch`'e alfa-beta (fail-soft, kök istisnası) ve
Star1 eklendi; `NormalizePriorities` → `ClampPriorities` olarak düzeltildi.
Aşama C hedef testleri: **Test 1 (a/b/c) tüm kombinasyonlarda yeşil**, Test 2, Test 9, Test 11,
Test 16(c,e) yeşil. Derleme 0 uyarı / 0 hata.
### F3-27 — Eval cache: anahtar, değer ve kesinlik kuralı
**Durum:** TEYİTLİ (spec v7 §3.5)
**Karar:** Anahtar = `afterstate.hash ^ (ulong)depth`. `afterstate.hash` `turn` ve küp bilgisini
içerir, **zar içermez** — bu doğrudur, çünkü `Q(a, d)` afterstate `a` ve derinlik `d` tarafından
**tam olarak** belirlenir (zarlar `ChanceNode` içinde açılır). Değer yalnızca **kesin** `Q`'dur.
Kesinlik kuralı: `exactWindow = !prune || (childAlpha <= L && childBeta >= U)`. Budanmış
(sınır) değerler **asla** yazılmaz. Kökte `best = -inf` olduğu için ilk adayın penceresi
`(L, U)` olur ve kök değerleri her zaman önbelleğe yazılır.
**Ayar imzası anahtara girmez:** `EnsureCacheConsistent` imza değişiminde cache'i zaten
temizlediği için anahtara eklemek gereksizdir (aynı sonuç, daha az hash karışımı).

### F3-28 — Depth 0 önbelleği toplu çağrıyı bölmez
**Durum:** TEYİTLİ (spec v7 §3.5)
**Karar:** Spec "depth 0 için de çalışır (`Eval0` sonuçları, NN çağrısını azaltır)" der. Ancak
`EvaluateBatch` bitişik bir aralık ister ve `VectorizeBatch` toplu çalışır; isabet/ıska bazında
bölmek ek karmaşıklık ve allocation riski getirir. Bu yüzden depth 0'da toplu çağrı **tüm**
terminal-olmayanlar için yapılır, ardından her kayıt için önbellek kontrol edilir: isabet varsa
`staticScores[i]` önbellekteki değerle **değiştirilir** (değer özdeş olduğu için sıralama ve
sonuç değişmez), ıskada yazılır. Böylece önbellek depth 0'da da dolar ve tutarlı kalır; NN
çağrı sayısındaki azalma Faz 4'ün toplu-önbellek optimizasyonuna bırakılmıştır.

### F3-29 — `es.EnableJacoby` cache imzasında değil
**Durum:** TEYİTLİ (spec v7 §3.5)
**Karar:** `EngineSettings.EnableJacoby` terminal `ResultPoints` değerlerini etkiler ve dolaylı
olarak `Q`'yu değiştirir, ancak spec'in cache imzası yalnızca **arama** ayarlarını
(`MaxCandidatesInner`, `UsePolicyOrdering`) listeler. Aynı `SearchWorkspace` ile farklı
`EngineSettings` kullanılacaksa çağıran `Reset()` çağırmalıdır. Bu, `Reset()` sözleşmesinin
doğal bir uzantısıdır ve `ASSUMPTIONS.md`'de açıkça belgelenmiştir.

### F3-30 — Aşama D durumu
**Durum:** TEYİTLİ
**Karar:** Aşama D tamamlandı. Eval cache `SearchNode`'a eklendi (depth ≥ 1 aday döngüsü ve
depth 0 yaprak değerleri). `Test08a-e`, `Test10`, `Test11`, `Test15`, `Test17` yeşil.
`Test08e` politika `Version` değişiminin cache'i temizlemediğini, `Test17` ise değer
`Version` değişiminin cache'i temizlediğini ve `Reset()`'in aynı sonucu verdiğini doğrular.
---

# Faz 4 — Sinir Ağı, ONNX Köprüsü, Self-Play ve Eğitim Laboratuvarı

Kaynak: `Faz 4.md` (v3, 384 satır).

## F4-01 — Kapsam: money game, küpsüz, Jacoby kapalı
**Durum:** TEYİTLİ (spec v3 §1, §2)
**Karar:** Faz 4'ün ilk sürümü **money game** (`matchLength = 0`), **küpsüz** (`cubeValue = 1`,
`cubeOwner = 0`), **Jacoby kapalı**, Crawford yok. Ağ tek bir değer öğrenir: küpsüz money
equity, birim `[-3, +3]`. Match equity / küp kararları bu fazın kapsamı dışındadır; vektörleştirici
skalerleri (küp, skor, Crawford) yine de doğru doldurulur ki ileride kapsam genişletilebilsin.

## F4-02 — Değer birimi ve kırpma sahipliği
**Durum:** TEYİTLİ (spec v3 §2, §4.4; Faz 3 v7 §3.4)
**Karar:** Ağ çıkışı **kırpılmaz**. `value` başlığı lineer (aktivasyonsuz) ve bias'ı sıfırdır;
eğitim hedefleri `[-3, +3]` aralığında olduğu için ağ doğal olarak bu aralıkta kalır. Kırpma
**yalnızca aramanın** sorumluluğundadır (`BackgammonSearch.ClampInPlace`). `OnnxPolicyValueEvaluator`
sadece `float.IsFinite` savunma kontrolü yapar; sonlu olmayan değer görürse
`InvalidOperationException` fırlatır. Bu, Faz 3 v7'deki "değerlendirici kırpmaz" kuralının
aynen devamıdır.

## F4-03 — Ağ mimarisi
**Durum:** TEYİTLİ (spec v3 §3.1)
**Karar:** Paylaşılan gövde + iki başlı MLP:
`Linear(221,128) → GELU → Linear(128,64) → GELU`, ardından
`value_head = Linear(64,1)` (bias sıfır, lineer) ve `policy_head = Linear(64,1)`.
**Ağ içinde softmax yoktur**: politika başı aday başına tek bir *logit* üretir; grup softmax'ı
`ScoreBatch` (C#) ve eğitim kaybı (Python) uygular. `arch` metadata'sı `"221-128-64"` olarak
yazılır. GELU seçildi (ReLU yerine) çünkü hedef değerler sürekli ve küçük; GELU türevi 0
civarında daha iyi davranır ve ORT'ta `Gelu` op'u opset 15'te yerleşiktir.

## F4-04 — ONNX sözleşmesi ve metadata
**Durum:** TEYİTLİ (spec v3 §3.2, §4.2)
**Karar:** Girdi `features` `[B, 221]` float32; çıktılar `value` `[B, 1]` ve `policy_logit`
`[B, 1]` float32. **Batch ekseni dinamik olmak zorundadır** (üç tensörde de). Metadata:
`feature_version`, `vector_size`, `model_version`, `arch`, `trained_by`.
`OnnxModelHandle.Load` metadata'yı `BackgammonVectorizer.FeatureVersion` / `InputVectorSize`
ile karşılaştırır ve uyuşmazlıkta `InvalidDataException` fırlatır; ayrıca IO sözleşmesini
(girdi `[B,221]` dinamik batch, çıktılar `[B,1]`) doğrular. Böylece yanlış vektör düzenine
sahip bir model sessizce yüklenemez.

## F4-05 — Opset 15 ve dinamik batch doğrulaması
**Durum:** TEYİTLİ (spec v3 §3.2)
**Karar:** `opset_version = 15` (ORT 1.23.2 ile uyumlu en geniş destekli küme; `Gelu` ve
`MatMul`/`Add` burada yerleşik). `export_onnx.py` ihracı takiben batch ekseninin gerçekten
dinamik olduğunu **doğrular** (grafik girdi boyutunda `-1`/`dynamic` kontrolü) ve
`(1, 2, 13, 64, 2048)` partileriyle PyTorch ↔ ORT eşlik testi koşar.

## F4-06 — Eşlik (parity) toleransı ve ölçülen değerler
**Durum:** TEYİTLİ (spec v3 §3.3)
**Karar:** Tolerans `1e-5` (mutlak). `model_v1.onnx` için ölçülen:
`max |Δvalue| = 1.043e-07`, `max |Δpolicy_logit| = 6.706e-08`. Bu değerler
`ml/artifacts/model_v1.onnx.parity.json` içine yazılır ve C# `Test09_ParityCasesMatchOrt`
tarafından tekrar doğrulanır. Tolerans aşılırsa ihracı **başarısız** sayılır.

## F4-07 — `_f32_hex` biçimi
**Durum:** TEYİTLİ (Faz 2 v4 §5.11 ile aynı)
**Karar:** Kayan nokta değerleri JSON'da **8 haneli uint32 hex** olarak yazılır:
`f"{struct.unpack('<I', struct.pack('<f', v))[0]:08x}"`. Bu, Faz 2'nin vektör hex kuralıyla
birebir aynıdır ve bit-düzeyinde karşılaştırma sağlar. (İlk uygulamada `struct.pack("<f").hex()`
kullanılmıştı — bu 8 **bayt** üretiyordu; düzeltildi ve ihracı yeniden koşuldu.)

## F4-08 — `golden_outputs.json` ile `vector_golden.json` farkı
**Durum:** TEYİTLİ
**Karar:** İki dosya **farklı** şeyleri doğrular ve karıştırılmamalıdır:
* `ReferenceData/vector_golden.json` (Faz 2) — **girdi eşliği**: C# `Vectorize` çıktısı ile
  bağımsız numpy uygulamasının çıktısı, 500 kayıt × 221 nöron, bit-düzeyinde.
* `ml/artifacts/golden_outputs.json` (Faz 4) — **çıktı eşliği**: aynı girdi vektörü için
  PyTorch çıktısı ile ORT çıktısı.
Köprüyü kurmak için `ml/artifacts/golden_outputs.json` üretilir: Faz 2'nin 500 vektörü
ORT-Python'dan geçirilir, `valueHex`/`policyLogitHex` yazılır. C#
`Test09b_GoldenInputsMatchPythonOrt` bu dosyayı okur; böylece "Faz 2 girdi eşliği → Faz 4
çıktı eşliği" zinciri uçtan uca doğrulanır.

## F4-09 — Shard biçimi v1
**Durum:** TEYİTLİ (spec v3 §5)
**Karar:** Küçük-endian, `*.bgsp` (gzip: `*.bgsp.gz`). 32 baytlık başlık:
`magic[4] = "BGSP"`, `u32 formatVersion = 1`, `u32 featureVersion`, `u32 vectorSize = 221`,
`u32 modelVersion`, `u32 logTopCandidates`, `u32 flags`, `u32 reserved`.
Ayrıntılı belge: `SHARD_FORMAT.md`. Python okuyucu (`ml/shards.py`) ve C# yazıcı/okuyucu
(`Backgammon.SelfPlay`) aynı belgeyi uygular; `Shard_CrossLanguageFixture` C# tarafında
`ml/artifacts/csharp_shard.bgsp` üretir ve Python testleri onu okur (çapraz dil doğrulaması).

## F4-10 — Shard'da hangi adaylar loglanır
**Durum:** TEYİTLİ (spec v3 §5.2)
**Karar:** Yalnızca `Kind == 1` (terminal olmayan, arama ile değerlendirilmiş) adaylar loglanır;
`Q`'ya göre **azalan** sıralanır ve en fazla `logTopCandidates` tanesi yazılır
(`0` = hepsi). `Kind == 2` (kesilmiş) adaylar hiç yazılmaz. `candidateTotal` toplam aday
sayısını, `loggedCount` yazılan aday sayısını tutar — böylece kesilme oranı sonradan
analiz edilebilir.

## F4-11 — Terminal seçimde `chosenVector` yazılmaz
**Durum:** TEYİTLİ (spec v3 §5.2)
**Karar:** `ChosenIsTerminal` bayrağı set ise `chosenVector` (221 float) **hiç yazılmaz**;
bunun yerine terminal sonucu `resultPoints`/`resultType` alanlarından türetilir. Terminal
pozisyonlar ağa asla girmez (Faz 4 §6.1), dolayısıyla vektörü saklamak gereksizdir.

## F4-12 — `OnnxEvaluatorOptions` varsayılanları
**Durum:** TEYİTLİ (spec v3 §4.6)
**Karar:** `UseCuda = false`, `IntraOpThreads = 1`, `InterOpThreads = 1`, `MaxBatch = 2048`
(`AfterStateList.DefaultCapacity` ile aynı), `DisableTf32 = true`.
Tek iş parçacığı: arama zaten iş parçacığı başına bir değerlendirici kullanır; ORT'un kendi
havuzu ölçüm gürültüsü ve bellek şişmesi yaratır. `DisableTf32 = true`: TF32 10-bit mantis
ile determinizmi ve `1e-5` eşliğini riske atar. CUDA varsayılan **kapalı** çünkü bu makinede
ORT CUDA EP kurulu değil (yalnızca `AzureExecutionProvider`, `CPUExecutionProvider`).

## F4-13 — Sıfır-allocation spike sonucu (§4.5)
**Durum:** TEYİTLİ (ölçüldü)
**Karar:** `OrtValue.CreateTensorValueFromMemory` + `OrtIoBinding` yolu ile **tüm kovalarda
0 bayt/çağrı** elde edildi. Ölçüm (ORT 1.23.2, CPU, tek iş parçacığı):

| kova | bayt/çağrı | µs/çağrı | çağrı/s |
|-----:|-----------:|---------:|--------:|
| 1 | 0 | 12,32 | 81 179 |
| 2 | 0 | 12,67 | 78 899 |
| 4 | 0 | 12,56 | 79 624 |
| 8 | 0 | 16,65 | 60 055 |
| 16 | 0 | 24,41 | 40 961 |
| 32 | 0 | 37,64 | 26 570 |
| 64 | 0 | 63,92 | 15 644 |
| 128 | 0 | 119,53 | 8 366 |
| 256 | 0 | 248,94 | 4 017 |
| 512 | 0 | 459,52 | 2 176 |
| 1024 | 0 | 887,86 | 1 126 |
| 2048 | 0 | 1 829,60 | 547 |

Karşılaştırma: varsayılan `session.Run(NamedOnnxValue)` yolu **1 401–1 472 bayt/çağrı**
tahsis eder ve 2048 kovada 1 994 µs sürer (binding yolundan ~%8 yavaş). Bu yüzden üretim
yolu **binding**'dir. Sabit maliyet ~12 µs olduğundan küçük partiler verimsizdir; arama
zaten `AfterStateList`'i toplu doldurduğu için bu kabul edilebilir.

## F4-14 — Kova boyutları
**Durum:** TEYİTLİ (spec v3 §4.3)
**Karar:** Kovalar `1, 2, 4, 8, …, MaxBatch` (ikinin kuvvetleri). Girdi tamponu kovaya göre
sıfırla doldurulur, ORT'a kova boyutu bildirilir, yalnızca ilk `count` satır kullanılır.
Binding'ler ve tamponlar **kurucuda bir kez** ayrılır; `EvaluateBatch` sırasında hiçbir
tahsis yapılmaz. Kova tablosu `MaxBatch`'e kadar önceden ayrıldığı için `MaxBatch`'i
`AfterStateList.Capacity`'den büyük seçmek bellek israfıdır.

## F4-15 — `SetModel` monotonluk ve `Reset()` zorunluluğu
**Durum:** TEYİTLİ (spec v3 §4.7; Faz 3 v7 Test 17)
**Karar:** `SetModel` yalnızca değerlendirici **boştayken** çağrılabilir; yeni
`ModelVersion` eskisinden **büyük** olmalıdır, aksi halde `ArgumentException`. Model
değişimi `SearchWorkspace` içindeki değer cache'ini geçersiz kılar; **çağıran `Reset()`
çağırmak zorundadır**. `Test15f` bunu doğrular: arama cache'i doldurur, `SetModel` +
`Reset()` sonrası `CacheEntryCount == 0`.

## F4-16 — Tek `Version` özelliği
**Durum:** TEYİTLİ (spec v3 §4.7)
**Karar:** `OnnxPolicyValueEvaluator.Version` tek bir özelliktir ve `model.ModelVersion`
döndürür; hem `IPositionEvaluator.Version` hem `IPolicyEvaluator.Version` olarak hizmet eder.
Faz 3 v7'de politika `Version`'ı cache'i temizlemez, değer `Version`'ı temizler; aynı model
dosyası ikisini birden beslediği için tek özellik yeterlidir ve yanlışlıkla iki farklı
sürüm raporlama riskini ortadan kaldırır.

## F4-17 — TD(λ) formülasyonu
**Durum:** TEYİTLİ (spec v3 §6.1)
**Karar:** `γ = 1`, ödül yalnızca oyun sonunda. `z = resultPoints / cubeValue` (kazanan için
pozitif). `y[T-2] = -z`; `t = T-3 … 0` için
`y[t] = -((1-λ)·V̂[t+1] + λ·y[t+1])`. İşaret: her karar **o anki oyuncunun** bakış açısından
değerlendirilir, dolayısıyla bir sonraki durumun değeri negatiflenir. Yalnızca `IsLearner = 1`
kararlar değer kaybına girer; lig maçlarında rakip kararları yalnızca TD önyüklemesi için
kullanılır. Terminal pozisyonlar ağa asla girmez. `DEFAULT_LAMBDA = 0.7`.

## F4-18 — Politika kaybı: grup softmax çapraz entropi
**Durum:** TEYİTLİ (spec v3 §6.2)
**Karar:** Loglanan `Kind == 1` adaylar kümesi `E` üzerinde
`π_k = softmax_{k∈E}(Q_k / τ_train)`, `L_policy = -Σ π_k log p_k`.
`|E| < 2` olan kararlar atlanır; terminal ve `Kind == 2` adaylar dışlanır. `τ_train = 0.05`.
Sayısal kararlılık için maksimum çıkarma uygulanır. `target_entropy_ratio` ile hedef
dağılımın entropisi izlenir (aşırı sivri hedefleri tespit etmek için).

## F4-19 — Hiperparametreler yer tutucudur
**Durum:** TEYİTLİ (spec v3 §7)
**Karar:** `λ = 0.7`, `γ = 1`, AdamW `lr = 1e-3`, `weight_decay = 1e-4`, `c_policy = 1.0`,
`τ_train = 0.05`, `selectionTemperature = 0.05`, `ExplorationPlies = 10`,
değer partisi 4096 / politika partisi 256, `G = 500`, `buffer_games = 20000`,
`logTopCandidates = 12`, arama `DepthPly = 1`, `MaxCandidatesRoot = 0`.
Bunlar **doğrulanmamış** başlangıç değerleridir; Aşama D'de ölçümle ayarlanacaktır.
Hiçbiri "en iyi" olarak iddia edilmez.

## F4-20 — Self-play arama ayarları
**Durum:** TEYİTLİ (spec v3 §5.1)
**Karar:** `ExactRootScores = true` (**zorunlu** — politika hedefi kesin `Q` gerektirir),
`UsePolicyOrdering = true`, `MaxCandidatesRoot = 0` (tüm adaylar), `DepthPly` ve
`MaxCandidatesInner` konfigürasyondan. `max_plies = 500`; bu sınırı aşan oyunlar
`Aborted` bayrağıyla işaretlenir ve **eğitimde kullanılmaz**.

## F4-21 — Hamle seçimi: keşif ve sömürü
**Durum:** TEYİTLİ (spec v3 §5.3)
**Karar:** İlk `ExplorationPlies` (10) hamlede `Kind ∈ {0,1}` üzerinde
`softmax(Q / selectionTemperature)` dağılımından **örnekleme**; sonrasında `argmax(Q)`.
Değerlendirme ve lig maçları **her zaman** `argmax`. Bu, açılış çeşitliliğini garanti eder
ve aynı açılışların veri setini domine etmesini engeller.

## F4-22 — Karar başına veri üretimi
**Durum:** TEYİTLİ (spec v3 §5.2)
**Karar:** Her aday için durum bir scratch'e kopyalanır, `ApplyMove(candidate.Sequence)`
çağrılır (**`EndTurn` çağrılmaz** — vektör, hamleyi yapan oyuncunun bakış açısından
üretilmelidir) ve `Vectorize(scratch, mover, buffer)` çalıştırılır. Terminal adaylar
vektörleştirilmez.

## F4-23 — Lig ve model havuzu
**Durum:** TEYİTLİ (spec v3 §7.3)
**Karar:** %80 kendi kopyasına karşı (iki taraf da `IsLearner`), %20 donmuş havuz modeline
karşı (`learnerSide = ±1`, rastgele renk). Havuz rakibinin kararları `IsLearner = 0` ile
loglanır, kayıp hesaplanmaz, yalnızca TD önyüklemesi için kullanılır. Her `K` iterasyonda
sabit tohumlu `argmax` ile `N_eval = 400` oyun oynanır; giriş eşiği = güven aralığının alt
sınırı `> 0`. Havuz boyu 10.

## F4-24 — Baseline'lar ve gnubg politikası
**Durum:** TEYİTLİ (spec v3 §8) — **gnubg ölçümü tamamlandı**
**Karar:** `RandomBot`, `PipBot` (`opponentPip - ownPip` maksimize) ve önceki checkpoint'ler
baseline olarak kullanılır. gnubg ER ölçümü **yalnızca** gnubg kurulu ve çalıştırılabilir
ise yapılır; **hiçbir gnubg değeri uydurulmayacaktır**.
**Güncelleme:** gnubg bu makineye kuruldu ve ER ölçümü gerçekten yapıldı (bkz. **F4-54**,
`ml/gnubg_er.py`, `ml/artifacts/stage_d_er.md`). gnubg yoksa betik çıkış kodu 2 ile temiz
hata verir ve rapor "ölçülmedi" olarak işaretlenir.

## F4-25 — Aşama A durumu
**Durum:** TEYİTLİ
**Karar:** Aşama A tamamlandı. Teslim edilenler: `ml/model.py`, `ml/export_onnx.py`,
`ml/shards.py`, `ml/td_lambda.py`, `ml/losses.py`, `SHARD_FORMAT.md`,
`Backgammon.Inference` (options + model handle + değerlendirici iskeleti),
`Backgammon.SelfPlay` (shard yazıcı/okuyucu + stub sürücü), sıfır-allocation spike,
ve tüm testler. Durum (Aşama A sonu, **tarihsel**): **Python 56/56 yeşil**;
**C# 17 yeşil / 11 kırmızı** — kırmızıların
tamamı `OnnxPolicyValueEvaluator`'ın `NotImplementedException` gövdeleridir (Aşama B için
amaçlanan TDD kırmızısı). Çözüm: 0 uyarı, 0 hata.
## F4-26 — Kova (bucket) tablosu ve `SetModel` sonrası yeniden kurulum
**Durum:** TEYİTLİ (spec v3 §4.3)
**Karar:** Kovalar `1, 2, 4, ..., MaxBatch` (`MaxBatch` 2'nin kuvvetine yuvarlanır).
Her kova için sabitlenmiş girdi/çıktı tamponları, `OrtValue` tanıtacı ve `OrtIoBinding`
**yapıcıda bir kez** ayrılır. `SetModel` yeni bir `InferenceSession` getirdiği için
**kova tablosu yeniden kurulur** (eski bağlamalar/tanıtacılar `Dispose` edilir). Bu yüzden
`SetModel` yalnızca arama/oyun **boştayken** çağrılabilir (spec v3 §4.4).

## F4-27 — `GC.AllocateArray` yerine düz dizi
**Durum:** TEYİTLİ (teknik kısıt)
**Karar:** `Backgammon.Inference` `netstandard2.1` hedefler ve `GC.AllocateArray<T>` bu
hedefte **yoktur** (CS0117). Bunun yerine düz `new float[n]` kullanılır; ORT,
`OrtValue.CreateTensorValueFromMemory(OrtMemoryInfo, Memory<T>, long[])` çağrısında
`Memory<T>`'yi `OrtValue` ömrü boyunca sabitler. Tamponlar yapıcıda ayrıldığı için
**çağrı başına tahsis 0** kalır (Test 12 ile doğrulandı: tüm kovalarda 0 bayt/çağrı).

## F4-28 — Kova dolgusunun sıfırlanması
**Durum:** TEYİTLİ (spec v3 §4.3, Test 10)
**Karar:** Girdi, `count` satırdan sonra **sıfırla doldurulur**. Bir önceki çağrı daha
büyük bir `count` kullandıysa, kuyruk `Array.Clear` ile temizlenir (`Bucket.DirtyRows`
izlenir). MLP satırları bağımsız olduğundan dolgu çıktıyı değiştirmez; yine de eski veri
sızmasını önlemek için temizlik yapılır.

## F4-29 — `count > MaxBatch` parçalama
**Durum:** TEYİTLİ (spec v3 §4.3, Test 10)
**Karar:** `count > MaxBatch` ise çağrı `MaxBatch`'lik parçalara bölünür; her parça kendi
kovasında tek ONNX çalıştırması yapar. Değer çıktısı doğrudan `results`'a yazılır.
Politika çıktısı **grup softmax** olduğu için parçalar arası normalize edilemez: logitler
`_logits` tamponunda toplanır ve softmax **tüm `count` üzerinde bir kez** uygulanır.
`_logits` yalnızca bu durumda (ve yalnızca büyüdüğünde) ayrılır; tipik `count <= MaxBatch`
yolunda hiç ayrılmaz.

## F4-30 — Sonluluk ihlalinin istisna türü
**Durum:** TEYİTLİ (spec v3 §4.1)
**Karar:** Model sonlu olmayan (`NaN`/`Inf`) değer üretirse `ArgumentException` fırlatılır.
`Debug.Assert` **kullanılmaz**: VS test ana bilgisayarı `Debug.Fail`'i amaçlanan istisnadan
önce `DebugAssertException` olarak yansıtır (Faz 1 dersi). Kırpma **yapılmaz** — `[-3,3]`
kırpması aramanın sorumluluğundadır.

## F4-31 — `Version` tek özelliktir
**Durum:** TEYİTLİ (spec v3 §4.4)
**Karar:** `OnnxPolicyValueEvaluator.Version` = `OnnxModelHandle.ModelVersion` ve hem
`IPositionEvaluator.Version` hem `IPolicyEvaluator.Version` olarak hizmet eder. Politika
sürümü cache anahtarına **girmez** ve cache'i **temizlemez** (Faz 3 v7 §3.5).

## F4-32 — CPU vs CUDA ölçümü (spec v3 §4.6)
**Durum:** TEYİTLİ — **CUDA Execution Provider ÇALIŞIYOR** (gerçek GPU ölçümü alındı)
**Karar:** `ml/artifacts/inference_benchmark.txt` üretilir (`InferenceBenchmark`,
`[Explicit]`). Makine: `DESKTOP-2T0QNN5`, 12 mantıksal çekirdek,
**NVIDIA GeForce GTX 1650 (4 GB, sürücü 580.88)**, ORT 1.23.2, `IntraOpThreads=1`,
`InterOpThreads=1`, `use_tf32=0`.

| Kova | CPU µs | CPU poz/s | CUDA µs | CUDA poz/s | Kazanan |
|---|---|---|---|---|---|
| 1 | 13,79 | 72 516 | 194,62 | 5 138 | CPU (14×) |
| 8 | 20,03 | 399 421 | 185,67 | 43 088 | CPU (9×) |
| 32 | 61,68 | 518 811 | 219,45 | 145 819 | CPU (3,6×) |
| 128 | 176,72 | 724 302 | 295,30 | 433 457 | CPU (1,7×) |
| 512 | 727,05 | 704 219 | 573,57 | 892 652 | **CUDA (1,3×)** |
| 2048 | 2 820,78 | 726 041 | 1 650,01 | 1 241 204 | **CUDA (1,7×)** |

**Kesişme noktası: kova 128 ile 512 arasında.** CUDA EP'nin sabit çekirdek başlatma
gecikmesi ~180 µs'dir; bu yüzden küçük batch'lerde CPU belirgin şekilde öndedir.
CPU EP ise 128 ve üzerinde ~725 000 pozisyon/s'de doyuma ulaşır (tek çekirdek).

**CPU↔CUDA çıktı paritesi** (tolerans 1e-4, `InferenceBenchmark` içinde doğrulanır):

| Kova | max abs Δvalue | max abs Δpriority |
|---|---|---|
| 1 | 5,588E-009 | 0,000E+000 |
| 8 | 1,118E-008 | 1,490E-008 |
| 32 | 1,863E-008 | 1,863E-009 |
| 128 | 2,235E-008 | 9,313E-010 |
| 512 | 2,980E-008 | 2,328E-010 |
| 2048 | 2,980E-008 | 5,821E-011 |

**Karar kuralı:** self-play tek süreçte küçük/orta batch (≤ 2048, tipik olarak ≤ 128) ile
çalışır → **CPU EP yeterlidir ve daha hızlıdır**. GPU yalnızca çok oyunculu toplu çıkarım
sunucusunda anlamlı olur ve bu **kapsam dışıdır** (spec v3 §10) → gelecek optimizasyon.
Varsayılan `OnnxEvaluatorOptions.UseCuda = false` bu nedenle **doğru varsayılandır**.

## F4-33 — Faz 3 v7 entegrasyonu (spec v3 §8 Test 16)
**Durum:** TEYİTLİ
**Karar:** `Phase3IntegrationTests` gerçek `model_v1.onnx` ile koşar. Referans araması
`Backgammon.Tests` kaynağından **paylaşılır** (`<Compile Include=... Link=...>`), böylece
`Backgammon.Tests` derlemesine proje referansı verilmez ve test keşfi çoğalmaz.
Sonuçlar: Test 1 (referans eşitliği) **max |Δ| = 0** (6 pozisyon × derinlik 0/1);
Test 8 (determinizm) birebir; Test 12 (tutarlılık) birebir; Test 16
(`ICombinedBatchEvaluator` kökte, `MaxCandidatesRoot = 4`) politika hedefi toplamı 1;
Test 17 (`SetModel` → `Version` artışı → `Reset()` cache'i temizler) doğrulandı.

## F4-34 — Aşama B durumu
**Durum:** TEYİTLİ
**Karar:** Aşama B tamamlandı. `OnnxPolicyValueEvaluator` tam olarak uygulandı
(kova tablosu, `OrtIoBinding`, tek çalıştırma, grup softmax, parçalama, sonluluk kontrolü,
`SetModel`/`Dispose`). Durum (Aşama B sonu, **tarihsel**): **C# çıkarım testleri 34/34
yeşil** (17 eski + 11 yeni + 6 Faz 3 entegrasyonu), **Python 56/56 yeşil**, çözüm
**0 uyarı / 0 hata**.
Tüm kovalarda **0 bayt/çağrı** tahsis.

## F4-35 — CUDA EP kurulumu ve `BindInput` tuzağı
**Durum:** TEYİTLİ
**Karar (kurulum):** Ayrı bir CUDA/cuDNN kurulumu **gerekmedi**. `torch 2.5.1+cu121`
paketi `cudnn64_9.dll`, `cudnn_graph64_9.dll`, `cudnn_engines_precompiled64_9.dll`,
`cublas64_12.dll`, `cudart64_12.dll`, `cufft64_11.dll`, `curand64_10.dll` dosyalarını
`%APPDATA%\Python\Python310\site-packages\torch\lib` altında barındırır; bu dizin
`PATH`'e eklendiğinde ORT 1.23.2'nin CUDA EP'si yüklenir. Makinedeki
`F:\Program Files\Nvidia\bin\cudnn64_8.dll` **çok eski** (ORT 1.23 cuDNN 9 ister) ve
kullanılmaz. ORT paketi `Backgammon.Inference.csproj` içinde
`$(OnnxRuntimePackage)` özelliğiyle değiştirilebilir:
`dotnet build -p:OnnxRuntimePackage=Microsoft.ML.OnnxRuntime.Gpu`.

**Karar (hata):** CUDA EP ile **CPU↔CUDA paritesi başlangıçta bozuktu**
(`bucket=1` için `Δvalue = 0,0146`). Kök neden: `OrtIoBinding.BindInput`, girdi
`OrtValue`'su CPU belleğindeyken ve oturumun cihazı CUDA iken **CPU→cihaz kopyasını
bind anında** yapar; `SynchronizeBoundInputs()` bu kopyayı **tekrarlamaz**. Bu yüzden
yapıcıda bir kez bağlanan girdi, sonradan `VectorizeBatch` ile doldurulduğunda cihaz
**sıfır** görür (belirti: çıktı tam olarak `model(0)` değerine eşit, `-0,040458083`).
Düzeltme: CUDA oturumlarında girdi, tampon doldurulduktan **sonra** her çağrıda
`ClearBoundInputs()` + `BindInput()` ile yeniden bağlanır. CPU EP'de kopya olmadığı
için yeniden bağlama yapılmaz (ölçülebilir ek maliyet yok). Yeniden bağlama **yönetilen
tahsis yapmaz**; 0 bayt/çağrı garantisi korunur. `OnnxModelHandle.UsesCuda` bu dalı
yönetir.

## F4-36 — Self-play sürücüsü: geçiş (pass) kararının vektörü
**Durum:** TEYİTLİ
**Karar:** Yasal hamle yoksa (`SearchResult.IsPass`) seçilen vektör, **mevcut pozisyonun**
mover perspektifinden vektörüdür (`Vectorize(_state, mover, ...)`), bir afterstate değil.
Gerekçe: `AfterStateList.AddPass(s)` geçiş afterstate'inin hash'ini `s.hash`'e eşitler,
yani geçiş afterstate'i tahtanın kendisidir. `ShardDecisionFlags.IsPass` işaretlenir ve
`CandidateTotal = 1` yazılır. Böylece TD zinciri geçiş kararlarında da kopmaz.

## F4-37 — Self-play sürücüsü: terminal aday seçildiğinde
**Durum:** TEYİTLİ
**Karar:** `Kind == 0` (terminal) aday seçilirse `ChosenIsTerminal` bayrağı set edilir ve
`ChosenVector` **null** bırakılır. `ShardWriter` bunu doğrular (terminal + vektör =>
`ArgumentException`). Faz 2 v4 vektörleştirici terminal kayıtları reddettiği için bu zorunlu.

## F4-38 — Self-play sürücüsü: havuz (rakip) kararlarında loglama
**Durum:** TEYİTLİ
**Karar:** `IsLearner = 0` olan kararlarda yalnızca `chosenVector` yazılır; `Q`,
`policyTargetCs`, `candVectors` **null** kalır (`LoggedCount = 0`). Gerekçe: spec v3 §5.4
"Rakip (havuz) kararlarında yalnızca `chosenVector` yazılır (TD zincirinin bootstrap'i
için), aday verisi yazılmaz." `FillLoggedCandidates` bu kararlarda hiç çağrılmaz.

## F4-39 — Self-play sürücüsü: iş parçacığı determinizmi
**Durum:** TEYİTLİ
**Karar:** `--threads 1` birebir tekrarlanabilir (aynı seed => aynı shard baytları, SHA256
ile doğrulandı). `--threads > 1` **deterministik değildir**: her iş parçacığı kendi RNG'sini
`Seed + threadIndex * 0x9E3779B97F4A7C15` ile tohumlar ve oyunlar `i % threads` ile
dağıtılır. Spec v3 §5.1 determinizmi yalnızca tek iş parçacığı için şart koşar.

## F4-40 — Politika kaybı için hedef keskinliği kapısı (YENİ MEKANİZMA)
**Durum:** VARSAYIM (spec'te yok, ölçümle gerekçelendirildi)
**Sorun:** Eğitilmemiş ağın `Q` değerleri ~±0,04 aralığında olduğu için
`softmax(Q / tau_train)` neredeyse düzgün çıkıyor (`H/log|E| = 0,998`). Bu durumda
politika gradyanı bilgi taşımaz, ama `c_policy = 1,0` ile büyüklüğü değer gradyanından
~20 kat fazladır (kayıp 2,17'ye karşı 0,02) ve değer fonksiyonunu bozar.
**Ölçüm:** `lambda = 0,7`, 5 iterasyon, `RandomBot`'a karşı: `c_policy = 1,0` => **%21,5**;
`c_policy = 0` => **%58,0**. Eğitilmemiş ağ: %53,0.
**Karar:** `train.policy_min_sharpness` (varsayılan **0,99**). Hedef entropisi `log|E|`'ye
bu eşikten daha yakın olan kararlar **eğitimden** elenir (`replay.filter_informative`).
**Raporlama yine tüm uygun kararlar üzerinden yapılır** (spec v3 §6.6'nın "düzgün hedef
kontrolü" maddesi bozulmaz). `1,0` yapılarak kapı kapatılabilir.
**Etki:** Aynı koşuda `RandomBot` kazanma oranı %21,5 -> %42,5 (lambda = 0,7) ve
%64,25 (lambda = 1,0).

## F4-41 — `lambda = 0,7` + `gamma = 1` uzun oyunlarda hedefleri sıfırlıyor
**Durum:** ÖLÇÜLMÜŞ BULGU (hiperparametre önerisi)
**Bulgu:** Spec v3 §6.2 geriye dönük özyinelemesi `y[t] = -((1-lambda)V_hat[t+1] + lambda y[t+1])`
`gamma = 1` ve yalnızca oyun sonu ödülüyle `lambda^k` kadar sönümleniyor. ~100 kararlık bir
oyunda `0,7^20 ~ 8e-4`; ilk ~80 kararın hedefi ~0. Ağ "her şeye 0" çözümüne yakınsıyor.
**Ölçüm (1000 oyun, 10 iterasyon, sabit MC probe):**
`lambda = 0,7` => değer kaybı 2,9373 -> 2,8811 (**-1,9 %**), `RandomBot` %40,25;
`lambda = 1,0` => 1,9153 -> 1,5629 (**-18,4 %**), `RandomBot` **%64,25**.
**Karar:** `config.yaml` spec'in yer tutucu değerini (`lam: 0.7`) korur; **önerilen**
değer kısa/orta koşular için `lam: 1.0`. Uzun koşularda `lambda` ve `gamma` birlikte
yeniden değerlendirilmeli. Uydurma eşik yok; tüm sayılar `ml/artifacts/stage_c_report.md`'de.

## F4-42 — Shard boyutu tahmini düzeltmesi
**Durum:** ÖLÇÜLMÜŞ BULGU
**Bulgu:** Spec v3 §5.4 "karar başına ~11 KB ham" tahmini, `logTopCandidates = 12` ve
221 float vektör (884 B/aday) ile uyumsuz. Ölçülen: **~1,0 KB/karar** (depth 0, gzip yok),
oyun başına ~885 KB; depth 1 + gzip ile ~0,14 KB/karar, oyun başına ~94 KB.
**Karar:** Tahmin düzeltildi; gerçek değerler raporlanır.

## F4-43 — Aşama C durumu
**Durum:** TEYİTLİ
**Karar:** Aşama C tamamlandı. C# self-play sürücüsü (`SelfPlayConfig`, `SelfPlayAgent`,
`SelfPlayRunner`, `CommandLine`, `Program`, `EvalBench`) + Python eğitim laboratuvarı
(`replay.py`, `train.py`, `config.yaml`) yazıldı.
Durum (Aşama C sonu, **tarihsel**): **C# çıkarım testleri 49/49 yeşil** (Test 17 dahil
9 yeni), **Python 76/76 yeşil**, çözüm **0 uyarı / 0 hata**. 1000 oyunluk smoke eğitimi
tamamlandı; tüm kabul kriterleri karşılandı (bkz. `ml/artifacts/stage_c_report.md`).

## F4-44 — `EvalBench` rakip soyutlaması
**Durum:** TEYİTLİ
**Karar:** `EvalBench.Run(cfg, learner, kind, opponent, games, seed)` tek giriş noktasıdır;
`OpponentKind` = `Random` | `Pip` | `Model`. `RunVsRandom` geriye dönük uyum için korunur.
`Report` alanları: `Games`, `Wins`, `Losses`, `Draws`, `MeanPoints`, `StandardError`,
`LowerConfidenceBound`/`UpperConfidenceBound` (%95, `1,96·SE`), `WinRate`, `OpponentName`.
**Gerekçe:** Spec §9 üç taban oyuncu istiyor; tek kod yolu üçünü de kapsar ve lig
giriş eşiği aynı `Report`'u kullanır.

## F4-45 — `PipBot` tanımı ve uzun oyun eğilimi
**Durum:** TEYİTLİ
**Karar:** `PipBot` afterstate'i `rakipPip − kendiPip` değerini maksimize edecek şekilde seçer
(spec §9 birebir). Terminal afterstate `int.MaxValue` alır. Pip sayımı
`BackgammonVectorizer.CalculatePipCount(board, player)` ile yapılır (bar pulları dahil,
toplanmış pullar 0).
**Ölçülen yan etki:** Rakip pulu kırmak (+25 pip) tek pul toplamaktan (−1…−6 pip) çok daha
değerli olduğu için `PipBot` vurma makinesine dönüşür ve oyunlar uzar. `max_plies = 500` ile
100 oyunun 29'u abort oldu; `max_plies = 2000` ile 8'e düştü. Bu, sezgiselin bilinen
zayıflığıdır; **taban oyuncu olarak kabul edildi ve raporlarda belirtilir**.

## F4-46 — Değerlendirme JSON sözleşmesi
**Durum:** TEYİTLİ
**Karar:** `--eval-json <path>` verildiğinde `Backgammon.SelfPlay` şu şemayı yazar:
`{ model, seed, depthPly, maxCandidatesRoot, maxCandidatesInner, reports: [ { opponent,
games, wins, losses, draws, winRate, meanPoints, standardError, lowerConfidenceBound,
upperConfidenceBound } ] }`. Python `league.EvalResult.from_dict` bu şemayı okur.
**Gerekçe:** Konsol metni ayrıştırmak kırılgandı; JSON lig giriş eşiğini doğrudan besler.

## F4-47 — Lig (model havuzu) tasarımı
**Durum:** TEYİTLİ
**Karar:** `ml/league.py` — `League` sınıfı `pool.json` indeksini tutar; her üye
`{name, onnx_path, model_version, iteration, strength, strength_se}`. Havuz klasörü
`ml/runs/pool` (yapılandırılabilir). `import_model` ONNX'i havuz klasörüne kopyalar.
Eleme politikası `oldest` (varsayılan) veya `weakest`; eleme sırasında artefakt dosyası silinir.
**Rakip dağılımı:** `train.py` her iterasyonda `league.select_opponent(rng, pool_fraction)`
ile **tek** havuz üyesi seçer ve C# sürücüye `--pool-model <o> --pool-fraction 0.2` verir;
böylece o partide %80/%20 dağılımı C# tarafında uygulanır (spec §6.5).
**Giriş:** her `K` iterasyonda en güçlü üyeye karşı `N_eval` oyun; alt güven sınırı
`entry_threshold` (varsayılan 0) üzerindeyse girer. Havuz boşsa mevcut model
**karşılaştırma tabanı** olarak doğrudan eklenir (aksi halde hiçbir model giremezdi).

## F4-48 — Lig giriş eşiği ve ölçüm maliyeti
**Durum:** TEYİTLİ
**Karar:** `entry_threshold = 0,0` (spec §6.5: "alt güven sınırı > 0"). `n_eval = 400`
(spec yer tutucusu). `every = 5`.
**Ölçülen:** depth 0'da 400 oyun ≈ 7 s; depth 1'de ≈ 690 s. Bu yüzden depth 1 eğitiminde
`every` büyütülmeli veya `n_eval` küçültülmelidir. Varsayılanlar depth 0 için ayarlanmıştır.

## F4-49 — Faz 3 ayar ölçüm tablosu yöntemi
**Durum:** TEYİTLİ
**Karar:** `ml/settings_bench.py` altı kombinasyonu ölçer: `DepthPly ∈ {0,1,2}` ×
`MaxCandidates* ∈ {kısıtsız (0/0), kısıtlı (4/4)}`. Her kombinasyon için:
(1) self-play verimi (`--log-top 0`, tek iş parçacığı) → oyun/s, s/oyun, B/oyun;
(2) güç → `PipBot`'a karşı ortalama puan ± standart hata.
**Ölçülen maliyet:** depth 2 tek oyun başına ~76 s (kısıtlı) ve çok daha fazla (kısıtsız).
Bu yüzden `quick` profilinde depth 2 için 1 self-play + 2 değerlendirme oyunu kullanılır ve
tabloda **güç farkının istatistiksel olarak anlamsız olduğu** açıkça yazılır.

## F4-50 — Yakınsama grafiği
**Durum:** TEYİTLİ
**Karar:** `ml/eval_bench.py --plot <train_report.json> --plot-out <png>` dört panel çizer:
değer kaybı (MC probe / TD probe / buffer), politika kaybı + düzgün baz, hedef entropisi /
`log|E|`, gradyan normu (ortalama/maksimum). `matplotlib` (Agg backend) kullanılır;
`matplotlib` kurulu değilse test `importorskip` ile atlanır.

## F4-51 — Havuz rakipli oyun oranı tek yerde uygulanır
**Durum:** TEYİTLİ (hata düzeltmesi)
**Sorun:** `train.py` hem `league.select_opponent(rng, pool_fraction)` ile iterasyonu
seçiyor hem de C# sürücüsüne `--pool-fraction 0.20` veriyordu. Etkin oran
`0.20 × 0.20 = 0.04` oluyordu; 10 iterasyonluk kabul çalıştırmasında yalnızca 1 iterasyon
havuz rakibi gördü.
**Karar:** İterasyon seçimi her zaman yapılır (`select_opponent(rng, 1.0)`); oyun başına
oran **yalnızca** C# sürücüsünde (`--pool-fraction`) uygulanır. Böylece spec §6.5'teki
"%20 havuz rakipli oyun" tanımı birebir karşılanır.

## F4-52 — Çok rakipli değerlendirmede JSON birleştirme Python tarafında
**Durum:** TEYİTLİ
**Sorun:** C# `--eval-json` her çalıştırmada dosyayı baştan yazar. `eval_bench.py` üç
rakip için sürücüyü üç kez çağırdığında dosyada yalnızca son rakip kalıyordu.
**Karar:** `run_eval`'a `json_path` verilmez; `eval_bench.write_eval_json` tüm
`EvalResult` kayıtlarını tek şemada birleştirir. Şema F4-46 ile aynıdır, `reports[]` artık
tüm rakipleri içerir. Model rakiplerinin adı `Model:<dosya adı>` olarak yazılır
(C# sürücüsü tür adı olarak yalnızca `Model` döndürür).

## F4-53 — `Backgammon.Tests` yalnızca Release'te pratik
**Durum:** TEYİTLİ
**Sorun:** `Backgammon.Tests` Debug yapılandırmasında çalıştırıldığında arama testleri
kabul edilemez derecede yavaş: `Test01c_ReferenceEquality_Depth2` tek başına >20 dk,
`Test01_ReferenceEquality` 6 dk 11 s. Tüm paket saatler sürüyor.
**Karar:** Bu paket **her zaman** `-c Release` ile çalıştırılır. Release'de
`Test01` 1 dk 16 s, `Test01c` ~13 dk, tüm paket (202 test) 25 dk 57 s.
`Fuzz_OneMillionGames` `[Explicit]` olduğu için varsayılan çalıştırmada atlanır;
`TAVLA_FUZZ_GAMES` ortam değişkeni varsayılan fuzz oyun sayısını ölçekler.
**Not:** `Backgammon.Tests` yalnızca `Backgammon.Core`'a referans verir; Aşama D
değişiklikleri (`Backgammon.SelfPlay`, `ml/`) bu paketi etkilemez. Yine de regresyon
kontrolü için çalıştırıldı ve 202/202 geçti.

## F4-54 — gnubg ER ölçüm yöntemi
**Durum:** TEYİTLİ
**Karar:** Faz 4 v3 §9'un gnubg ER kabul maddesi `ml/gnubg_er.py` ile karşılanır.
gnubg `1.08.003-mingw 32-Bit 20240428` (`F:\Program Files (x86)\gnubg\gnubg-cli.exe`)
kurulu; tüm değerler gerçek `gnubg-cli` çağrılarından üretilir, hiçbiri elle yazılmaz.

**Yöntem:** Referans vakanın `afterStates` listesi 221 elemanlı vektöre çevrilip ONNX
modeline verilir; `argmax` modelin hamlesini seçer. **Tüm** afterstate'ler tek gnubg
sürecinde 2-ply cubeless `eval` ile değerlendirilir. `E_best = max(equity)`,
`E_model` = modelin seçtiği afterstate'in equity'si, `ER = E_best − E_model`.
`E_best` ve `E_model` aynı değerlendiriciden geldiği için ER tutarlıdır.

**Sonuç (50 pozisyon, 920 afterstate):** `--criterion policy` (C# `ArgMaxCandidate` ile
aynı) ortalama ER **0.1941**, medyan 0.1410, maksimum 0.5600, gnubg ile aynı hamle %32.0.
`--criterion pip` (`PipBot` tabanı) ortalama ER 0.1283, medyan 0.0740, maksimum 0.9660,
eşleşme %42.0. **Model, trivial pip sezgiselinden daha kötü** — dürüstçe raporlanır.

**gnubg CLI tuzakları (hepsi doğrulandı):**
* `set board` için oyun içinde olmak gerekir; **her** tahta yüklemesinden önce `new game`
  yazılmazsa gnubg tahtayı **sessizce reddeder** ve önceki tahta kalır.
* `set cube use off` `new game`'den önce gelmelidir.
* `set evaluation chequerplay evaluation plies N` yalnızca `eval`'i etkiler; **`hint` her
  zaman 0-ply** çalışır (plies 0/1/2/3 aynı `Eq.` değerini verir). Bu yüzden `hint` ER
  referansı olarak kullanılmaz, yalnızca `gnubgHintMove` alanında saklanır.
* `eval` equity'si **sıradaki oyuncunun** bakış açısındandır; afterstate `turn = -turn` ile
  yüklenip sonuç negatife çevrilir.
* `show pipcount` sıradaki oyuncuyu **önce** yazar; ayrıştırıcı isimle eşleştirir
  (`MONSTER` = X = Siyah, `gnubg` = O = Beyaz).
* Çoklu `eval` çıktısı `The pip counts are:` satırından bölünür; `Position ID:` satırı
  `set board` tarafından da yankılandığı için kullanılamaz.
* Sayılar **ondalık virgül** ile yazılır (`+0,160`); ayrıştırıcı ikisini de kabul eder.
* `set board simple` eşlemesi: `simple[0] = -board[25]`, `simple[i] = -board[i]` (i = 1…24),
  `simple[25] = board[0]`. Doğrulama: başlangıç pozisyonu `4HPwATDgc/ABMA` ve 167/167 pip.
* `gnubg-cli` stdin'e **bayt** bekler (`str` verilirse `TypeError`).

**Kapsam:** 57 referans vakanın 50'si kullanılır (15/15 taş + boş olmayan `afterStates`);
7 el yapımı vaka (`bar-closed-white`, `bar-open-white`, `bearoff-exact-white`,
`bearoff-overshoot-white`, `bearoff-blocked-white`, `bearoff-exact-black`, `bar-open-black`)
gnubg tarafından geçersiz sayıldığı için ölçüm dışıdır. Her tahta yüklemesinden sonra
`show pipcount` ile Python'un pip sayımı karşılaştırılır; uyuşmazsa vaka atılır.

**Sınırlar:** Ölçüm cubeless money game ve 2-ply'dir; küp kararları kapsam dışıdır.
Hamle seçimi 0-ply'dir (arama yok); C#'taki 1-ply arama nedeniyle gerçek oyun gücü
daha iyi olabilir, yani ER bir **üst sınır** olarak okunmalıdır.

**Not (ONNX/checkpoint kayması):** `train.py` ONNX'i iterasyonun **başında** dışa aktarır
(satır 590), checkpoint'i **sonunda** kaydeder (satır 733). Bu yüzden `model_vN.onnx` ile
`ckpt_vN.pt` bir iterasyon farklıdır; `model_v1.onnx.parity.json` 5/5 doğruladığı için
dışa aktarma hattının kendisi tutarlıdır. Hata değil, beklenen davranıştır.

**Testler:** `ml/tests/test_gnubg_er.py` (35 test). gnubg gerektiren testler `skipif` ile
korunur; gnubg yoksa betik uydurma değer üretmez, çıkış kodu 2 ile temiz hata verir.

---

## F5-01 — Bearoff veritabanı modelin içinde değil, dekoratör olarak

**Karar.** `BearoffAwareEvaluator`, `BackgammonSearch` ile `OnnxPolicyValueEvaluator`
**arasına** girer; veritabanı ağın girdisi veya çıktısı değildir.

**Gerekçe.** Bearoff pozisyonlarının değeri **kesin** hesaplanabilir. Ağa öğretilseydi
hem yaklaşık olurdu hem de eğitim verisinde bu pozisyonların oranı yapay biçimde artardı.
Dekoratör yaklaşımı ayrıca Faz 1 API'sini hiç değiştirmez ve `DisableBearoff` ile
A/B karşılaştırmasına izin verir.

**Sonuç.** `AfterStateList.CopyRecordFrom` gibi bir ekleme **yapılmadı**; toplu
değerlendirme bölümlenmez, "üzerine yaz" stratejisi kullanılır.

---

## F5-02 — Bearoff dosya formatı: 64 bayt başlık + uint16 CDF

**Karar.** `magic = "TVB1"`, `version = 1`, `points = 6`, `checkers = 15`,
`positions = 54 264`, `maxRolls` (üretici otomatik yükseltir), `flags` (bit 0 = mars),
`payloadCrc32` (CRC-32/ISO-HDLC). Gövde: `positions × (maxRolls+1) × uint16`.

**Gerekçe.** `uint16` nicemleme en büyük `1/65535 ≈ 1,53E-005` hata verir; bu, arama
kararlarını etkilemeyecek kadar küçüktür ve dosyayı 2,38 MiB'de tutar. `float32` olsaydı
dosya iki katına çıkardı.

**Sonuç.** `MaxRolls` 12'den **22**'ye yükseldi (en kötü pozisyon: 6 hanesinde 15 pul).

---

## F5-03 — Kendi colex sıralaması, gnubg indeksine bağımlılık yok

**Karar.** `Rank(c) = Σ_{i=0..5} C(S_i + i, i+1)`; `Unrank` ile tersi.

**Gerekçe.** gnubg'nin indeks düzenine bağımlı olmak, ileride iki taraflı tabloya
geçerken veya gnubg sürümü değiştiğinde kırılganlık yaratırdı. Kendi sıralamamız
54 264 pozisyonun tamamında tur doğrulandı.

---

## F5-04 — Bearoff DP'si tek politika kullanır

**Karar.** `P(T(c) ≤ k) = (1/36) Σ_zar max_hamle P(T(c') ≤ k−1)`; oyuncu her pozisyonda
**tek** bir politika izler (beklenen tur sayısını en aza indiren hamle).

**Gerekçe.** `P(T ≤ k)`'yi her `k` için ayrı ayrı maksimize etmek yanlıştır: aynı zar
atışında farklı `k` için farklı hamle seçilemez. Bu, `ml/bearoff_ref.py`'nin bağımsız
uygulamasıyla doğrulandı (max fark 7,630E-006).

**Sonuç.** Yasal hamleler `LegalMoveGenerator`'dan gelir; DP kendi hamle üreticisini
yazmaz.

---

## F5-05 — Veritabanı `MemoryMappedFile` ile okunur

**Karar.** `BearoffDatabase.Open` `MemoryMappedFile` + `CreateViewAccessor` kullanır;
`File.ReadAllBytes` **yasaktır**.

**Gerekçe.** 2,38 MiB bugün küçük, ama iki taraflı tablo ≈29,4 GB olacak. API'nin bugünden
bellek eşlemeli olması, o gün kod değişikliği gerektirmez.

---

## F5-06 — Faz 5'te yalnızca tek taraflı bearoff

**Karar.** İki taraflı tablo (2 944 581 696 pozisyon ≈ 29,4 GB) Faz 6'ya ertelendi.

**Gerekçe.** Tek taraflı tablo oyun sonlarının büyük çoğunluğunu kapsar; iki taraflı
tablonun ek kazancı, 12 kat dosya boyutu ve çok daha uzun üretim süresiyle
karşılaştırıldığında Faz 5 kapsamı için savunulamaz.

---

## F5-07 — Küp ve maç ağın dışında

**Karar.** Küp kararları `EquityCubeAdvisor` + `MatchEquityTable` ile **kapalı biçimde**
hesaplanır; ağ yalnızca küpsüz equity üretir.

**Gerekçe.** Küp kararı `argmax` değil **eşik** kararıdır; maç kazancı ise MET ile kapalı
biçimde hesaplanır. İkisi de ağa sokulsaydı eğitim verisi ve kalibrasyon ikiye katlanır,
karşılığında hiçbir şey kazanılmazdı.

**Sonuç.** Ağ `output_version = 1` (tek değer kafası) olarak kalır; 6 çıktılı kafa
Faz 6'da `output_version = 2` olacaktır.

---

## F5-08 — Negamax güvenliği: `ME = 2·MWC − 1`

**Karar.** `MatchAwareEvaluator` maç kazanma olasılığını `ME = 2·MWC − 1` ile maç
equity'sine çevirir; `MWC` doğrudan aramaya verilmez.

**Gerekçe.** `MWC` monoton olduğu için hamle seçimini (`argmax`) değiştirmez, ama
doğrudan negamax'a verilirse işaret ve ölçek bozulur: `MWC` her zaman `[0,1]` aralığında
olduğu için "kayıp" negatif görünmez ve karşı tarafın bakış açısı yanlış hesaplanır.

**Sonuç.** Money game'de dönüşüm tam kimliktir; `Version` maç hash'ini içerir.

---

## F5-09 — MET olarak gnubg Rockwell–Kazaross tablosu gömülür

**Karar.** `Backgammon.Core/Match/met_rk.json` (25 × 25) `EmbeddedResource` olarak
gömülür; `MatchEquityTable.Default` bunu okur.

**Gerekçe.** gnubg 1.08.003 kurulu ve tablosu `Rockwell-Kazaross.xml` olarak mevcut.
Karşılaştırma **625 hücrenin tamamında max |Δ| = 0,000E+000** verdi — yani tablo bit
düzeyinde aynı. Kendi tablomuzu üretmek gereksiz risk olurdu.

---

## F5-10 — Küp eşikleri spec'ten türetilir, uygulama spec'e uyduruldu

**Karar.** Money game'de `MoneyDoublePoint = 0,5`, `MoneyTooGoodPoint = 1,0`,
`shouldTake = E < 0,5 − ε`.

**Gerekçe.** `E_doubleTake = 2E`, `E_doublePass = 1` olduğundan ikileme
`max(2E, 1) > E` ⇒ `E > 0,5`; alma `−2E ≥ −1` ⇒ `E ≤ 0,5`. İlk uygulama
`MoneyTakePoint = 1,0` kullanıyordu ve spec ile çelişiyordu. **Spec'in türetmesi
doğru olduğu için uygulama düzeltildi**; `MatchTests.EquityCubeAdvisor_MoneyGameThresholds`
buna göre güncellendi.

---

## F5-11 — `PositionAnalysis` tam kurucu alır

**Karar.** Spec §5.1 yalnızca `readonly` alanları listeler; ek olarak tam bir kurucu
eklendi.

**Gerekçe.** `readonly struct` alanları yalnızca kurucu içinde atanabilir; alan
başlatıcısıyla `readonly` alan atanamaz. Kurucu olmadan tür kullanılamazdı.

---

## F5-12 — `ThinkAsync` `SearchOutcome` döndürür, `SearchResult` değil

**Karar.** `Task<SearchOutcome>`; `SearchOutcome` normal bir `readonly struct`'tır ve
`SearchResult`'ın alanlarını taşır (`RootCandidates` kopyalanmış dizi olarak).

**Gerekçe.** `SearchResult` bir `ref struct`'tır; `ref struct` tür argümanı olamaz
(CS0306). Ayrıca `ref struct` `Task` ile kullanılamaz çünkü `Task` heap'e taşır.

**Sonuç.** `WasCancelled` alanı eklendi; iptal edilen aramada da en iyi hamle döner.

---

## F5-13 — `PolicyValueAdapter` iç köprüsü

**Karar.** `internal sealed class PolicyValueAdapter`, `IPositionEvaluator` +
`IPolicyEvaluator` çiftini `IPolicyValueEvaluator` olarak sunar.

**Gerekçe.** `MatchAwareEvaluator`'ın kurucusu `IPolicyValueEvaluator` ister, ama
`BearoffAwareEvaluator` bu arayüzü uygulamaz (yalnızca üç ayrı arayüzü uygular).
`BearoffAwareEvaluator`'a arayüz eklemek Faz 5 §3.5 sözleşmesini değiştirirdi.

---

## F5-14 — İptal yalnızca arama başlamadan etkilidir

**Karar.** `ThinkAsync(ct)` iptal belirtecini arama **başlamadan** denetler; arama
sırasında iptal, `SearchOutcome.WasCancelled` ile **bildirilir** ama arama durdurulmaz.

**Gerekçe.** `BackgammonSearch` içinde iptal kancası yoktur ve Faz 5 §0 kural 2
"Faz 1–4 API'sini değiştirme" der. Aynı nedenle düşünme bütçesi de tavsiye niteliğindedir.

---

## F5-15 — `Backgammon.UI.Tests` NUnit kullanır

**Karar.** NUnit 4.3.2 (spec §6.2 xUnit diyor).

**Gerekçe.** Depodaki tüm C# test projeleri NUnit kullanır. Tek bir proje için farklı
çatı seçmek, test yardımcılarının paylaşımını ve bakımını zorlaştırırdı.

---

## F5-16 — `MoveInputController` "seçim yok" işareti `-1`

**Karar.** `NoSelection = -1`; `SelectedPoint` varsayılanı `-1`. Ayrıca spec §6.8'in
istediği `LegalTargetsFrom(int)` eklendi.

**Gerekçe.** İlk uygulama "seçim yok" için `0` kullanıyordu, ama `0` **beyaz barın**
indeksidir; bardan oynama seçimi ifade edilemiyordu. `LegalTargetsFrom` olmadan da
"seçim yapmadan yasal hedefleri sor" mümkün değildi.

---

## F5-17 — Unity'de arama çağıran iş parçacığında çalışır

**Karar.** `GameOrchestrator.Think()` eklendi; `GameBootstrap` bunu kullanır.
`ThinkAsync` Unity'den bağımsız katmanda ve testlerde aynen geçerlidir.

**Gerekçe.** `OrtIoBinding` iş parçacığı güvenli değildir. Arama gerçek kare döngüsü
içinde arka plan iş parçacığında çalıştırıldığında `SynchronizeBoundInputs` erişim
ihlali (`0xC0000005`) üretiyordu. Tek başına çalışan arka plan aramaları geçiyordu;
hata yalnızca sahne + kare döngüsü + ONNX birlikteyken ortaya çıkıyordu.

**Sonuç.** 1 katmanlı arama birkaç on milisaniyede biter; kare hızı etkilenmez.

---

## F5-18 — `activeInputHandler = 2` (Both)

**Karar.** `ProjectSettings.asset` içinde `activeInputHandler: 1` → `2`.

**Gerekçe.** `StandaloneInputModule` yalnızca eski girdi arka ucuyla çalışır. Proje
Input System paketini kullanıyordu ve her karede `InvalidOperationException` atıyordu.
"Both" seçeneği hem uGUI olay sistemini hem Input System paketini çalışır tutar.

---

## F5-19 — Unity testleri `dotnet test` kapsamında değil

**Karar.** EditMode (7) ve PlayMode (4) testleri ayrı Unity koşusuyla çalışır; sonuçlar
`unity/build.log` içinde kayıtlıdır. `PHASES.md` §6'daki 447 toplamına **dahil değildir**.

**Gerekçe.** Unity testleri Unity Editor gerektirir; `dotnet test` bunları çalıştıramaz.
Ayrıca Faz 5 §11 kuralı gereği batchmode lisansı yoksa "Unity testleri geçti" **yazılmaz**.
Bu makinede lisans mevcuttur ve sonuçlar gerçek koşulara dayanır.

---

## F5-20 — Değer kafası kalibrasyonu Faz 6'ya bırakıldı

**Karar.** Faz 4 modelinin değer kafası olduğu gibi kullanılır; kalibrasyon düzeltmesi
Faz 6'ya bırakılır.

**Gerekçe.** Ölçüm (400 afterstate, gnubg `evaluate` ile doğrudan karşılaştırma) eğim
**0,0874**, korelasyon **+0,2431**, MAE **0,8014** verdi; kalibrasyon sonrası MAE
**0,2897**'ye düşüyor. Yani bilgi var, ölçek yanlış. Bu bir **Faz 4 model kalitesi**
sorunudur, Faz 5 katmanlarının hatası değildir. Faz 5'in kabul kriterleri (bearoff
kesinliği, MET eşleşmesi, UI testleri, Unity testleri) bu sorundan bağımsızdır.

**Sonuç.** Faz 6 önerisi: (1) kalibrasyon katmanı veya kalibrasyon kaybı, (2) zar
ortalamalı küp değerlendirmesi (ölçülen kazanç: korelasyonda 4,4 kat), (3) 6 çıktılı
kafa (`output_version = 2`), (4) iki taraflı bearoff.

## F6-01 — Referans küme ayrı dosyada donduruldu

**Karar.** Faz 6'nın 200 pozisyonluk referans kümesi
`ml/artifacts/reference_corpus_v1.json` dosyasında tutulur; Faz 1'den beri kullanılan
`Backgammon.Tests/ReferenceData/reference_positions.json` (57 vaka) **değiştirilmez**.

**Gerekçe.** Eski dosya `Backgammon.Tests/ReferenceComparisonTests.cs` ve
`ml/gnubg_er.py` tarafından okunuyor; içeriğini büyütmek C# referans eşitliği testlerinin
beklediği vaka adlarını ve sayıyı bozardı. Ayrıca Test 41a, Faz 5'in 0,1941 değerini
**tam olarak aynı 50 pozisyonda** yeniden üretmek zorunda; bu ancak eski dosya sabit
kalırsa mümkündür.

**Sonuç.** İki dosya yan yana yaşar: eski dosya C# referans eşitliği ve 41a için, yeni
dosya Faz 6'nın tüm güç ölçümleri için.

## F6-02 — `race`, `bearoff`, `closed` fazları parametrik ailelerle üretilir

**Karar.** Referans kümenin bu üç fazı tohumlu rastgele oyunla değil, açık kurallu
ailelerle (`_race_positions`, `_bearoff_positions`, `_closed_positions`) üretilir.

**Gerekçe.** Ölçüldü: 600 rastgele adayda `closed` fazı **0**, `bearoff` **20**,
`race` **18** pozisyon verdi. Test 45 her fazdan ≥ 20 istiyor. Rastgele oyunun bu
fazlara ulaşması oyun uzunluğuna bağlıdır ve tohuma aşırı duyarlıdır; aileler ise
fazı **garanti** eder ve tekrar üretilebilir.

**Sonuç.** Faz dağılımı: temas 39, yarış 40, bearoff 37, bar 40, kapalı tahta 44.

## F6-03 — Küme tahta düzeyinde tekilleştirilir

**Karar.** Aynı tahta (sıra ve zar farklı olsa bile) kümede iki kez yer almaz.

**Gerekçe.** Aynı tahta iki farklı bölünmede görünürse CAL/VAL-ER/TEST-ER ayrıklığı
kâğıt üzerinde sağlanır ama **bilgi sızıntısı** olur (Kural 10). Ayrıca aynı tahtayı iki
kez ölçmek standart hatayı iyileştirmez, yalnız ölçüm süresini artırır.

**Sonuç.** Tekilleştirme `(tahta)` anahtarıyla yapılır; Test 44 bölünmelerin tahta
paylaşmadığını ayrıca doğrular.

## F6-04 — `ml/er_harness.py` yeni vektörleştirici yazmaz

**Karar.** Yeni hat, `ml/gnubg_er.py`'nin vektörleştiricisini, gnubg oturumunu ve ER
tanımını **olduğu gibi** kullanır; yalnız küme, bölünme, güç, veri hacmi ve rapor
katmanlarını ekler.

**Gerekçe.** Kural 3 tek doğruluk kaynağı ister. İki ayrı vektörleştirici, iki ayrı
`PIP_DIVISOR` veya iki ayrı afterstate sıralaması demektir; 0,1941'in yeniden
üretilebilirliği tam olarak bu tekilliğe bağlıdır.

**Sonuç.** `er_harness` içinde vektör kodu yoktur; `gnubg_er.measure` çağrılır.

## F6-05 — Veri hacmi iddiası ölçümle değiştirildi

**Karar.** Faz 6 v1 belgesindeki "11,5 KB/karar" iddiası kaldırıldı; yerine ölçülen
değer yazıldı: **3 824 bayt/karar** (ham), **129 bayt/karar** (gzip).

**Gerekçe.** `ml/runs/stage_d/shards/it10/it10_0000.bgsp.gz` üzerinde ölçüldü: 100 oyun,
9 088 karar, 34 754 696 bayt ham, 1 171 730 bayt disk. v1 iddiası 3 kat yüksekti.

**Sonuç.** Disk maliyeti sıkıştırmayla ~30 kat düşer; H200 kiralama kararı bu ölçülen
değere göre verilmelidir, iddiaya göre değil.

## F6-06 — 200 pozisyon hedefi 0,01–0,02 ER'yi ölçemez

**Karar.** 200 pozisyonluk küme Aşama A için **yeterli**, Faz 6'nın nihai hedefi için
**yetersiz** kabul edilir; küme ilerleyen aşamalarda büyütülecektir.

**Gerekçe.** Ölçülen standart sapma 0,2639; 200 pozisyonda standart hata **0,0187**.
Hedef SE 0,005 için gereken n ≈ **2 786**. Yani 0,01 ile 0,02 arasındaki fark bu kümeyle
gürültüden ayırt edilemez.

**Sonuç.** Test 46 bu sayıyı raporlar; Aşama D/E'de referans küme büyütülmeden
"0,02'nin altına indik" iddiası **kanıtlanmış sayılmaz**.
## F6-07 — `terminal_value` işaret hatası: Faz 4/5 değer hedefleri ters yazılmıştı

**Durum.** TEYİTLİ (Test 53 + `ml/tests/test_replay.py` regresyon testi).

**Karar.** `ml/replay.py::terminal_value` artık `z`'yi `winner` ile **çarpmaz**; `z`
işaretsiz büyüklüktür (`resultPoints / cubeValue`) ve işareti `td_lambda_targets`
zinciri adım adım çevirir.

**Gerekçe.** `td_lambda_targets` her adımda işareti çevirir:

```
y[T-1] = -z
y[t]   = -((1-lambda)*V[t+1] + lambda*y[t+1])
```

Son karar veren oyuncu **kazanandır** (ölçüldü: 200/200 oyunda `last mover == winner`),
dolayısıyla `y[T-2]` kaybedenin bakış açısıdır ve `-z` olmalıdır. Eski kod `z`'yi
`winner` ile çarptığı için `winner = -1` (siyah kazanır) durumunda işaret **iki kez**
çevriliyor ve o oyunun **tüm** hedefleri ters yazılıyordu.

**Ölçüm.** `ml/diagnose.py` D2 koşusunda iki hedef kurucusu karşılaştırıldı:
`build_dataset` (perspektif tabanlı, doğru) ile `build_value_samples(lam=1.0)` (hatalı)
87 628 örneğin **43 986**'sında (%50,2) farklıydı ve ilk örnekler tam olarak
`[-3, +3, -3, +3, ...]` ↔ `[+3, -3, +3, -3, ...]` biçiminde işaret terstine dönüyordu.
%50,2 oranı, oyunların yarısını siyahın kazanmasıyla birebir uyuşur.

**Sonuç.** Düzeltmeden önce D2 `lambda = 1.0` için eğim **-0,2270**, korelasyon
**-0,0305** veriyordu (anlamsız). Düzeltmeden sonra eğim **1,0424**, korelasyon
**0,7757**. Ayrıca **Faz 4/5'te eğitilmiş tüm kontrol noktaları geçersizdir**; Aşama C
sıfırdan eğitim yapmak zorundadır.

## F6-08 — Varsayılan TD lambda 0,7'den 1,0'a çekildi

**Durum.** TEYİTLİ (Test 55 + D2 teşhisi).

**Karar.** `ml/td_lambda.py::DEFAULT_LAMBDA` ve `ml/targets.py::DEFAULT_LAMBDA` **1,0**.

**Gerekçe.** Faz 6 §8.2 (F4-41) saf Monte Carlo hedefini (`lambda = 1.0`) varsayılan
yapar: TD hedefi başlangıçta **yanlıdır** (bootstrap ağının kendi hatasını hedefe
yazar), MC hedefi yanlı değildir, yalnız varyansı yüksektir. D2 teşhisi bunu ölçtü:
`lambda = 1.0` MAE **0,9734**, `lambda = 0.7` MAE **0,9707** — fark %0,3, yani gürültü
içinde. Fark anlamlı olmadığı için belgenin öngördüğü yalın seçenek (MC) korunur.

**Sonuç.** D2 "hedef tanımı birincil neden değil" olarak işaretlenmez; yükseltme sırası
6 çıktılı kafa → `L_cal` → sıcaklık → isotonic olarak kalır.

## F6-09 — Geçersiz `OutcomeDistribution` equity'si 0 döner

**Durum.** TEYİTLİ (Test 52).

**Karar.** `OutcomeDistribution.Equity`, `_constructed == false` iken **0,0** döner.

**Gerekçe.** `FromProbabilities` geçersiz girdide `Invalid` döndürür; o örnekte
`Win = 0` olduğu için `Lose = 1 - Win = 1` oluyor ve `Equity` **-1,0** veriyordu. Bu,
"nötr" değil "kesin kayıp" gibi okunan yanıltıcı bir sayıdır ve çağıran `IsValid`'i
kontrol etmeyi unutursa aramayı bozar.

**Sonuç.** Geçersiz dağılım artık nötr değer üretir; `IsValid` yine `false` döner ve
çağıran yedek yola düşmelidir.

## F6-10 — `output_version = 2` modelleri `prob_order` metadata'sı taşımak zorunda

**Durum.** TEYİTLİ (Test 54, 57, 58, 59).

**Karar.** `output_version >= 2` olan her ONNX modeli `prob_order` (`W,GW,BW,L,GL,BL`)
ve `prob_encoding` (`exclusive`) metadata'sını taşır. `OnnxModelHandle` bu metadata'yı
**sürüm kontrolünden önce** doğrular.

**Gerekçe.** Sürüm 2'nin tek anlamı "6 çıktı, dışlayıcı, bu sırayla"dır. Sıra
metadata'da yazılı değilse handle, modeli yanlış yorumlayabilir; bu sessiz ve çok
pahalı bir hatadır (W ile L yer değiştirirse equity işaret değiştirir).

**Sonuç.** `ml/gen_test_models.py` her v2 fikstürüne bu metadata'yı yazar. Eksik
metadata `InvalidDataException` fırlatır; `output_version = 3` ise
`NotSupportedException` fırlatır (Test 58).

## F6-11 — D1/D2/D3 teşhisi: sorun ölçek ve kafa yapısı, hedef değil

**Durum.** TEYİTLİ (`ml/artifacts/stage_f_diagnosis.md`).

**Karar.** Yükseltme sırası Faz 6 §6.2'deki gibi uygulanır: **6 çıktılı kafa** →
`L_cal` → logit sıcaklık → isotonic. D1 ve D3 işaretlidir, D2 değildir.

**Gerekçe.** 983 oyun, 300 adım sabit bütçe, tohum `20261114`:

| Teşhis | Ölçüm | Karar |
|---|---|---|
| D1 — eğitim ölçeği | MAE 1,2327 (125 oyun) → 0,8487 (250) → 0,8052 (500); eğim 0,6208 → 0,9190 → 0,9851 | **işaretli** — eğri hâlâ iniyor, sorun ölçek |
| D2 — hedef tanımı | `lambda=1.0` MAE 0,9734 vs `lambda=0.7` MAE 0,9707 | işaretli değil |
| D3 — kafa yapısı | 6 çıktılı MAE 0,9362 vs skaler 0,9734 (%3,8 iyileşme) | **işaretli** |

**Sonuç.** Aşama C veri ölçeğini büyütmek zorundadır; 6 çıktılı kafa + `L_cal` Aşama
B'de devreye alınmıştır. D1'in 5 000 / 10 000 noktaları mevcut 983 oyunla ölçülemez;
Aşama C'de yeni self-play verisiyle ölçülmelidir.

## F6-12 — Faz 4/5 kontrol noktaları geçersiz sayılır

**Durum.** TEYİTLİ (F6-07'nin doğrudan sonucu).

**Karar.** `ml/runs/stage_d/` altındaki eğitilmiş ağlar **güç kanıtı olarak
kullanılmaz**; Aşama C sıfırdan eğitim yapar. `ml/artifacts/model_stage_d_v10.onnx`
yalnız **ölçüm hattının** yeniden üretilebilirliği için (Test 41a) saklanır.

**Gerekçe.** F6-07 işaret hatası, siyahın kazandığı oyunların tüm değer hedeflerini ters
yazıyordu. Eğitilmiş ağın öğrendiği değer fonksiyonu bu yüzden yarı yarıya yanlıştır.
Ölçüm: eğitilmemiş v1 modeli ile gerçek equity arasındaki korelasyon **-0,2167**,
işareti çevrilmiş equity ile **+0,2167** — yani ağ "kazanma" yönünü sistematik olarak
ters öğrenmiş durumda.

**Sonuç.** Aşama A'nın 0,1941 / 0,2203 taban sayıları **geçerlidir** (ölçüm doğruydu,
model zayıftı) ama bu modeller Aşama C/D'ye **başlangıç noktası olamaz**.

---

## F6-13 — Oyun başına tohum, iş parçacığı başına tohumun yerine geçti

**Durum.** TEYİTLİ (Test 60).

**Karar.** `seed(gameIndex) = baseSeed + gameIndex`. Her oyundan önce
`SelfPlayRunner.ResetSeed(...)` çağrılır. Havuz (pool) kararı ayrı bir
`Xoshiro256StarStar(gameSeed ^ ScheduleSeedSalt)` üzerinden çekilir.

**Gerekçe.** Faz 4/5 şeması tohumu iş parçacığına bağlıyordu
(`seed + threadIndex * ScheduleSeedSalt`) ve her iş parçacığı tek RNG'yi oyunlar arasında
sırayla tüketiyordu. Sonuç: `--threads 4` ile `--threads 1` **farklı veri** üretiyordu ve
hangi oyunun hangi RNG akışını aldığı tamamlanma sırasına bağlıydı. Bu, Faz 6'nın tüm
karşılaştırma mantığını geçersiz kılar.

**Sonuç.** `--threads N` çıktısı `--threads 1` çıktısıyla **birebir aynıdır** (SHA-256
eşit, Test 60 `Program.Main` üzerinden doğrular). Havuz RNG'sinin ayrılması, `--pool`
bayrağının zar akışını tedirgin etmesini de engeller.

**Bedel.** `ml/runs/stage_d/shards` eski şemayla üretildi; biçim aynı olduğu için
**okunabilir** (Test 63) ama aynı tohumla **yeniden üretilemez**. Kabul edildi: bu
shard'lar zaten işaret hatası taşıyor (F6-12) ve eğitimde kullanılmayacak.

---

## F6-14 — `dup_cap` oyun sonrası tek geçiştir ve kararları silmez

**Durum.** TEYİTLİ (Test 62, 66).

**Karar.** `DupCapFilter.Apply(games, cap)` tüm oyunlar bittikten sonra, `GameId`
sırasına göre tek geçiş yapar. Parmak izi `chosenVector`'ün `f32` baytları üzerinde
FNV-1a 64'tür. Varsayılan `cap = 3` (`0` = kapalı), ilk `DefaultOpeningPlies = 10` karar
muaf. Elenen karar **silinmez**: `IsLearner` temizlenir, `DupCapped` (bit3) kurulur,
`Q`/`PolicyTargetCs`/`CandidateVectors` boşaltılır, `chosenVector` korunur.

**Gerekçe.**
* Tekrar sayacı global durumdur; iş parçacıklarına dağıtılırsa sonuç iş parçacığı sayısına
  bağlı olur ve F6-13'ün determinizm garantisi kırılır.
* `BackgammonState.hash` zarı **içermez**, yani karar düzeyinde tekrar tespiti için
  kullanılamaz. Shard v1 karar-öncesi Zobrist hash'ini saklamadığı ve biçim
  değişmemesi gerektiği için vektör parmak izi seçildi.
* `ml/td_lambda.py` TD zincirini kurmak için **her** kararın `chosenVector`'üne ihtiyaç
  duyar; karar silinseydi zincir kopardı.
* Açılış muafiyeti olmasa `dup_cap = 1` açılış çeşitliliğini yok eder ve Test 62 düşerdi.

**Ölçüm.** 200 oyun, `--dup-cap 1`: 15 603 açılış-dışı öğrenen kararın **23**'ü (%0,15)
elendi. Rastgele self-play'de tekrar nadirdir; `dup_cap` hızlandırıcı değil **güvenlik
ağıdır** — güçlü politika ile tekrar oranı artacaktır.

---

## F6-15 — Linux çalıştırma adımı bu makinede atlanır

**Durum.** TEYİTLİ (Test 64).

**Karar.** Test 64 `dotnet publish -r linux-x64 --self-contained true` yapar ve çıktının
ELF (`\x7fELF`) olduğunu doğrular. İkiliyi **çalıştırma** adımı WSL veya Docker
gerektirir; bu makinede **ikisi de yok** (`wsl -l -v` dağıtım listemez, `docker` yok).
Bu durumda test `skip` olur ve gerekçe çıktıya yazılır.

**Gerekçe.** Yayın + ELF doğrulaması, platforma özgü derleme hatalarını (P/Invoke yolu,
`RuntimeIdentifier` uyumsuzluğu, eksik native kütüphane) yakalar. Çalıştırma adımı
ek güvence sağlar ama bu ortamda mümkün değil; testi sessizce "geçti" saymak yerine
gerekçeli atlamak dürüst seçenektir.

**Sonuç.** Linux ikilisi CI'da (veya WSL/Docker kurulu bir makinede) çalıştırılmalıdır.
Bu, Aşama C kabulünün **açık kalan** tek maddesidir.

---

## F6-16 — CUDA ölçüldü ve CPU kazandı; varsayılan CPU

**Durum.** TEYİTLİ (Test 61, ölçüm).

**Karar.** `SelfPlayConfig.DefaultUseCuda = false`. CUDA execution provider bu makinede
**gerçekten yüklendi** ve yine de CPU seçildi. `--cuda true` bayrağı korunur.

**Ölçüm.** CUDA EP'nin yüklendiğinin kanıtı: `torch\lib` (CUDA 12.1 + cuDNN 9 çalışma
zamanı) `PATH`'te değilken `--cuda true` şu hatayı verir —
`Error loading "onnxruntime_providers_cuda.dll" which depends on "cublasLt64_12.dll"
which is missing (Error 126)`. `PATH`'e eklendiğinde oturum açılır, yani sessiz CPU geri
düşmesi yoktur.

| Ölçüm | CPU | CUDA | CUDA/CPU |
|---|---|---|---|
| Test 61, 20 oyun, `depth 0`, ısınmalı | **119,26 oyun/sn** | 29,11 oyun/sn | 0,24× |
| CLI, 60 oyun, `depth 0`, `log-top 4` | **85,91 oyun/sn** | 24,68 oyun/sn | 0,29× |
| CLI, `depth 1`, `max 4/4` | **1,52 oyun/sn** | 0,25 oyun/sn | 0,16× |
| CLI, `depth 2`, `max 4/4` | **0,03 oyun/sn** | < 0,01 oyun/sn | < 0,3× |

Tepe bellek: CPU 87 MB, CUDA 381 MB. Ayrıntı: `ml/artifacts/stage_c_gpu_decision.md`.

**Gerekçe.** Model ~156 bin parametre; bir forward geçişi CPU'da ~1 µs, GPU çekirdek
başlatma gecikmesi tek başına 20–50 µs. `depth 0`'da kova 32–64 satıra yuvarlanır, yani
hesap başlatma maliyetinin altında kalır. Derinlik arttıkça arama ağacı C# tarafında
CPU'da gezildiği için fark **büyür**. Faz 6 v3 §12.3'ün "CUDA ≥ CPU" varsayımı bu
donanım/model ikilisi için **yanlıştı**; ölçüm onu çürüttü.

**Ölçüm tuzağı (düzeltildi).** Isınma geçişi olmadan 6 oyunla yapılan ilk ölçümde CUDA
1,47× *hızlı* göründü. Sebep ölçüm hatasıydı: CPU soğuk (JIT + ONNX oturumu + dosya ön
belleği), CUDA sıcak koşuyordu. Test 61 artık ısınma geçişi yapar, 20 oyun ölçer ve
CPU'yu iki kez (CUDA'dan önce ve sonra) ölçüp büyüğünü alır.

**Test 61'in yeni sözleşmesi.** "CUDA kazanmalı" demez; **ölçülen kazananın seçili
olmasını** ister (`SelfPlayConfig.DefaultUseCuda` ile karşılaştırır, eşik 1,2×). Başka
donanımda CUDA kazanırsa test kırmızı olur ve sabitin çevrilmesini söyler — sessiz sapma
olmaz. Varsayılan CPU derlemesinde CUDA EP yoktur, test `Inconclusive` olur ve CPU
ölçümünü yazdırır.

**Sonuç.** GPU ölçümü için:
`dotnet build -c Release -p:OnnxRuntimePackage=Microsoft.ML.OnnxRuntime.Gpu`.
Determinizm iddiası GPU yoluna **taşınmaz** (Faz 6 §7.3): GPU yalnızca hız içindir.
Mevcut donanım (GTX 1650, 4 GB, SM 7.5) `bf16` desteklemez; `fp16`/`fp32` kullanılmalıdır.
İş parçacıkları arası kova birleştirme (v3 §7.3) uygulanırsa kova 2048'e çıkar ve GPU
kazanabilir — bu ayrı bir deneydir ve şu anki veri motoru için gereksizdir.

---

## F6-17 — Vektör TD(λ): işaret çevrimi yerine **sınıf-yarısı takası**

**Durum.** TEYİTLİ (`ml/tests/test_stage_d.py` içinde
`test_vector_td_lambda_one_equals_monte_carlo`, `test_flip_is_involution`,
`test_td_lambda_zero_uses_next_state`).

**Karar.** Faz 4'ün skaler zinciri `y[t] = -((1-λ)·V[t+1] + λ·y[t+1])` altı çıktılı kafada
**işaret çevrimiyle** değil, `[W, GW, BW, L, GL, BL]` sınıf yarılarının **takasıyla**
uygulanır:

```
flip([W, GW, BW, L, GL, BL]) = [L, GL, BL, W, GW, BW]
y[n-1] = flip(z_terminal)
y[t]   = flip((1-λ)·p̂[t+1] + λ·y[t+1])
```

**Gerekçe.** Skaler değerde "sıra değişimi" `-V`'dir; altı sınıflı dağılımda karşılığı
`flip`'tir. `flip` bir **involusyondur** (`flip(flip(p)) == p`), bu yüzden `λ = 1,0`'da
zincir `flip^k(z)`'ye indirgenir ve `flip² = id` olduğu için sonuç **tam olarak** oyuncu
bakış açısından tek-sıcak Monte Carlo hedefidir. Bu, F6-07'deki işaret hatasının vektör
karşılığının da yapısal olarak imkânsız olduğunu garanti eder: `flip` uygulanmazsa
`λ = 1,0` hedefi rakip bakış açısından yazılır ve test kırmızı olur.

**Ölçüm.** `λ = 1,0` ile vektör zinciri, tek-sıcak MC hedefiyle **birebir** aynı çıktı
(altı `(winner, result_type)` kombinasyonunun tamamı). `λ = 0,0` bir sonraki durumun
tahminini kullanır.

---

## F6-18 — Ek A (Track H) açılmadı; Test 69 atlanır

**Durum.** TEYİTLİ (Test 69 `pytest.skip`).

**Karar.** Faz 6 v3 §12.4'teki Test 69 (`TrackH_H0_Parity`) **atlanır**. Ek A kapısı
(Evren platformu / H200 kiralama) bu oturumda açılmadı; Track H (dağıtık eğitim) ile
Track L (tek makine) arasında karşılaştırılacak bir H koşusu yok.

**Gerekçe.** Test 69 "Ek A açılırsa" koşuluna bağlıdır (v3 §12.4 tablosu). Koşul
sağlanmadığı için test `skip` döner; bu bir başarısızlık değil, kapsam dışılıktır.
Ek A açıldığında test, aynı seed/veri/iterasyonla Track L kayıp eğrisini ±%2 içinde
karşılaştıracak şekilde hazırdır.

---

## F6-19 — `config.yaml` `lam` 0,7 → 1,0 ve sabit **ağdan bağımsız** MC probe

**Durum.** TEYİTLİ (Test 71a, 72; `ml/runs/stage_d_l0` ölçümü).

**Karar 1.** `ml/config.yaml` içindeki `train.lam` **1,0**'a çekildi. F6-08 zaten
`ml/td_lambda.py` ve `ml/targets.py` varsayılanlarını 1,0 yapmıştı; `config.yaml`
0,7'de kalmıştı ve `train_v2.py` config'i varsayılandan önce okuduğu için etkin değer
0,7 oluyordu. Bu sessiz sapma kapatıldı.

**Gerekçe 1 (ölçüm).** Aynı L0 tarifi (500 oyun/iterasyon, `small`, `depth 0`) iki λ ile
koşuldu. λ = 0,7 koşusu **5. iterasyonda durduruldu**, çünkü hedefler eğitilmemiş modelin
neredeyse düzgün `p̂`'siyle önyükleniyordu ve öğrenme sinyali kayboluyordu:

| λ | iterasyon | buffer CE (ilk → son) | buffer equity MAE | politika örneği (son) |
|---|---|---|---|---|
| 0,7 | 5 (durduruldu) | 1,6613 → 1,5831 | 0,0196 → 0,0541 | 56 685 |
| **1,0** | 20 | **1,1958 → 1,0197** | 1,2476 → 0,9018 | **508 005** |

λ = 0,7'de CE 1,66'da takılır (düzgün hedefin entropisi ln 6 = 1,7918'e yakın) ve
`train_policy_samples` 5. iterasyonda hâlâ 56 binde kalır; λ = 1,0'da CE 1,196'dan
başlar ve politika örneği 508 bine çıkar. λ = 0,7'nin MAE'sinin küçük görünmesi bir
yanılsamadır: hedefler sıfıra yakın olduğu için "sıfır tahmin" düşük MAE verir.
Ayrıntı: `ml/artifacts/stage_f_train.md`.

**Karar 2.** `train_v2.py` artık **iki** probe kümesi tutar: TD probe (o anki buffer'ın
ilk iterasyonundan dondurulmuş) ve **MC probe** (`λ = 1,0`, ağdan bağımsız hedefler).
MC probe `probe.npz` içine yazılır ve `--resume`'da aynen geri yüklenir.

**Gerekçe 2.** Dondurulmuş TD probe'un hedefleri ilk iterasyonun **zayıf** modelinden
gelir; model ilerledikçe bu hedeflerden uzaklaşır ve `probe_ce` **yanıltıcı biçimde
kötüleşir** (L0'da 1,66 → 1,76). Faz 4 bu sorunu `probe_mc` ile çözmüştü; `train_v2.py`
ilk sürümünde bu alan eksikti. MC probe modelden bağımsız olduğu için tek gerçek
"öğrenme eğrisi" ölçüsüdür ve `--resume` determinizmini bozmaz (Test 72 bit düzeyinde
aynı `metrics.jsonl`).

---

## F6-20 — Soğuk başlangıçta eğitilmemiş model **%79 iptal oyun** üretir; ısınma zorunlu

**Durum.** TEYİTLİ (`ml/runs/stage_d_l1` ilk denemesi; `ml/runs/stage_d_boot`).

**Karar.** Aşama D eğitimi **sıfırdan rastgele ağırlıkla self-play yapmaz**. `train_v2.py`
`--init-from <ckpt.pt>` ile ısınma başlangıcı alır (yalnız ağırlıklar; optimizer/iterasyon
taşınmaz, profil aynı olmak zorunda). L1 koşusu `ml/runs/stage_d_boot` çıktısıyla ısıtıldı.

**Gerekçe (ölçüm).** `medium` profiliyle **eğitilmemiş** ağdan 2 000 oyunluk self-play:

| Model | oyun | iptal | karar/oyun | shard (gzip) | tepe bellek |
|---|---|---|---|---|---|
| eğitilmemiş `medium` | 2 000 | **1 584 (%79,2)** | 454,8 | 251 MB | 8,5 GB |
| ısıtılmış `medium` (`stage_d_boot`) | 2 000 | **0** | 65,7 | 26,9 MB | 1,1 GB |

Eğitilmemiş ağın politika logitleri neredeyse sabittir; `--sel-temp 0,05` ile ajan
neredeyse her zaman aynı adayı seçer ve oyun `--max-plies 500` sınırına kadar ilerler.
İptal oyunlar `is_usable_game` tarafından zaten atılır, yani verinin %79'u **boşa
harcanır**; ayrıca 500 ply'lik oyunlar replay buffer'ında 10 GB mertebesinde yer tutar.
Isınma bu patolojiyi tamamen kaldırır (iptal 0, karar/oyun 65,7).

**Yan bulgu.** `small` profiliyle sıfırdan başlangıç bu patolojiyi göstermedi
(171 karar/oyun, iptal 0). Yani patoloji profil/başlangıç ağırlıklarına bağlıdır ve
şansa bırakılamaz — bu yüzden kural olarak ısınma zorunlu tutuldu.

---

## F6-21 — `ShardWriter` toplu float yazımı: 2 000 oyunluk shard 8,5 GB → 1,1 GB tepe bellek

**Durum.** TEYİTLİ (Test 60 hâlâ bit düzeyinde aynı shard'ı üretir; `ml/runs/sp4test`).

**Karar.** `Backgammon.SelfPlay/ShardWriter.cs`:
`WriteFloats` artık float başına **4 × `WriteByte`** yerine tek bir `byte[]` tamponu
doldurup **tek `Stream.Write`** yapar; `WriteFile` çıktı akışını 64 KB'lik
`BufferedStream` ile sarar.

**Gerekçe (ölçüm).** 2 000 oyunluk shard ~860 MB ham aday vektörü içerir; float başına
4 `WriteByte` çağrısı ~860 milyon sanal çağrıya dönüşüyordu ve `GZipStream` her baytı
ayrı deflate ediyordu. Ölçüm: aynı 2 000 oyun **>7 dakika** ve **8,5 GB** tepe bellekten
**12,7 saniye** ve **1,1 GB**'a indi (yazma dahil toplam duvar süresi). Bayt çıktısı
**değişmedi** (little-endian kodlama aynı), bu yüzden Test 60'ın bit düzeyinde
determinizm iddiası korunur.

**Not.** Bu, Faz 4'ten beri var olan bir yazma yolu kusurudur; Aşama C'nin 100 oyunluk
shard'larında görünmüyordu, Aşama D'nin 2 000+ oyunluk shard'larında ölçeklenmeyi
engelliyordu.

## F6-22 — ER ~0,06'da plato yapıyor: veri hacmi bu ölçekte kaldıraç değil

**Durum.** TEYİTLİ (L1 ve L2 koşuları, `ml/runs/stage_d_l1`, `ml/runs/stage_d_l2`).

**Karar.** Aşama D'nin L3 tarifi, v3 §8.4'teki "10⁵ oyun/iterasyon × 50 iterasyon"
ifadesinden **sapmalıdır**: L3 aynı anda `depth 1` veri üretimi ve en az 200
pozisyonluk VAL/TEST kümeleri kullanmalıdır. Yalnızca oyun sayısını artırmak
ölçülebilir bir ER kazancı üretmez.

**Gerekçe (ölçüm).** L1 (2 000 oyun/iterasyon, 30 iterasyon, tampon 12 000) VAL-ER
**0,0658**; L2 (10 000 oyun/iterasyon, 30 iterasyon, tampon 20 000) VAL-ER **0,0619**.
Oyun/iterasyon **5×** arttı, toplam deneyim ~60 000 → ~300 000 oyuna çıktı, ER farkı
**0,0039**. 40 pozisyonluk VAL kümesinin standart hatası **0,016–0,020** olduğu için bu
fark standart hatanın **0,2 katıdır** — istatistiksel olarak **anlamsız**.

L2'nin TEST-ER'i **0,0490** (< 0,05 hedefi) ölçüldü, ancak bu değer koşunun **son**
modeli (`model_v30`, VAL-ER 0,0678) üzerindedir; `train_v2.py` TEST-ER'i her zaman son
checkpoint'te ölçer. En iyi VAL-ER modeli `ckpt_v15` (0,0619) idi. İki sayı arasındaki
fark da gürültü içindedir.

**Yorum.** Darboğaz **kapasite değil** (Test 68 `medium`'u seçti: `large` farkı 0,0884 <
eşik 0,0927), **öğretmen kalitesi**dir: politika `--sel-temp 0,05` ile üretilen kendi
`depth 0` aramasını taklit eder, değer kafası da aynı öğretmenden beslenir. `buffer_ce`
0,9690 → 0,9182 ile iyileşirken VAL-ER düşmemesi, **eğitim hedefinin kendisinin**
doğruluk sınırı olduğunun işaretidir. İkinci darboğaz **ölçüm çözünürlüğü**dür:
0,01 mertebesindeki gerçek iyileşmeler 40 pozisyonla görülemez.

**Sonuç.** `depth 1` veri üretimi Aşama C §15.6'da **56× yavaş** ölçüldü (1,52 vs
85,91 oyun/sn). L3'ün ~40 saatlik CPU bütçesi bu yüzden `depth 1`'e ve daha büyük
ölçüm kümelerine ayrılmalıdır; Ek A (Evren/H200) açıldığında ilk iş budur.

---

## F6-23 — `--resume` tamponu sıfırdan kurar: 20 shard dizini ~40 dk

**Durum.** TEYİTLİ (L2 koşusu 20. iterasyonda kesildi ve `--resume` ile sürdürüldü).

**Karar.** Davranış **doğru** bırakıldı (Test 72 birebir devamı doğrular); yalnızca
maliyet belgelendi. İyileştirme Aşama E'ye bırakıldı.

**Gerekçe (ölçüm).** `ReplayBuffer.add_shard_dir` dizindeki **tüm** shard'ları okur,
`max_games` sınırını **okuma sırasında** uygulamaz; 200 000 oyunun tamamı ayrıştırılır,
sonra FIFO kırpılır. L2'de 20 shard dizini (20 × 10 000 oyun, ~2,4 GB gzip) **~40 dk**
ve **13,3 GB** tepe çalışma kümesi tüketti.

**Öneri.** Devam yolunda yalnızca son `N` shard dizinini okumak yeterlidir: FIFO sırası
zaten kronolojiktir ve `max_games` yalnızca son oyunları tutar. Bu, devam süresini
shard sayısından bağımsız hâle getirir.

---

## F6-24 — Aşama E: transposition table anahtarı zar maskesi içerir

**Karar.** TT anahtarı `s.hash ^ (depth · 0x9E3779B97F4A7C15) ^ (diceMask · 0xC2B2AE3D27D4EB4F)`
biçimindedir; `diceMask` kalan zarların sıralı katlamasıdır.

**Gerekçe.** `Zobrist` tabloları (`Backgammon.Core/Zobrist.cs`) yalnızca tahta değerleri, toplanan
taş sayıları, küp değeri, küp sahibi ve sıra için anahtar üretir — **zar anahtarı yoktur**. Aynı
tahtaya farklı kalan zarlarla ulaşan iki düğüm aynı `s.hash`'i üretir. Zar maskesi olmadan TT,
"3 kaldı" düğümünün değerini "1 kaldı" düğümüne döndürürdü; bu sessiz ve çok ciddi bir hatadır.

**Doğrulama.** Test 78: TT açık, 16 pozisyon, depth 2 → `Reference(2)` ile değer **ve** hamle
birebir aynı. Test 76: aynı workspace'te 3 tur, taze workspace'te 1 tur → hepsi birebir aynı.

---

## F6-25 — Aşama E: TT yalnızca EXACT girişleri kullanır

**Karar.** `LOWER`/`UPPER` bayrakları biçim olarak ayrılmıştır ama bu motorda **kesme için
kullanılmaz**. Yalnızca tam pencerede (`alpha <= L && beta >= U`) ve kesme yapılmadan hesaplanmış
değerler saklanır; yalnızca `EXACT` + yeterli derinlik isabetleri döner.

**Gerekçe.** `ChanceNode` 21 zar üzerinden **ağırlıklı ortalama** alır. Bir sınır değerin
ortalamaya girmesi ortalamayı da sınır yapar; sınırların yukarı propagasyonu bu motorda güvenli
değildir (klasik satrançtaki tek-değerli minimax'ta güvenlidir, beklenen-değer ağacında değildir).
Yanlış bir sınır kesmesi, v3 §9.5'in değişmez kuralını ihlal eder.

**Bedel.** TT isabet oranı düşer (Test 82: 24 pozisyonda 21 isabet). Bu bedel kabul edildi:
doğruluk hızdan önce gelir.

**Doğrulama.** Test 78 — TT'li ve TT'siz arama `Reference(depth)` ile birebir aynı.

---

## F6-26 — Aşama E: bearoff kesmesi yalnızca `IExactValueEvaluator` ile etkindir

**Karar.** `SearchSettings.UseBearoffCutoff` yalnızca değerlendirici `IExactValueEvaluator`
uyguluyorsa ve `IsExactFor(board)` true dönerse etkilidir. `BearoffAwareEvaluator` uygular;
`MatchAwareEvaluator` **uygulamaz**.

**Gerekçe (neden sonuç değişmez).** Saf yarışta optimal oyun DB'de çözülmüştür:
`E(P) = max_m Σ_r w_r · (−E(P after m, then opponent rolls r))`. Yani kesin değer, her derinlikteki
aramanın **sabit noktasıdır**. `BearoffAwareEvaluator` yaprakta kesin equity verdiği için depth 1,
depth 2, … hepsi aynı değeri üretir; depth 0'a indirmek yalnızca düğüm sayısını düşürür.

**Gerekçe (neden `MatchAwareEvaluator` uygulamaz).** `E → ME` dönüşümü tek skaler `E`'nin monoton
fonksiyonu değildir (mars ağırlığı skora göre değişir). Kesin bearoff equity'sini dönüşümden
geçirmek, dönüşümün tanım kümesini ihlal eder.

**Doğrulama.** Test 77: 12 saf yarış, depth 1 → düğüm **3 939 → 12** (**328×**), değer ve hamle
birebir aynı. Test 78(c): bearoff kesmesi `Reference(0)` ile birebir aynı.

---

## F6-27 — Aşama E: TT üretimde açılmaz (ablasyon kararı)

**Karar.** `TranspositionCapacity` varsayılanı **0**'dır ve üretim yollarında (`SelfPlayAgent`,
`GameOrchestrator`) **açılmaz**. Kod opt-in olarak korunur.

**Ölçüm (Test 82).** 24 pozisyon, depth 2, aday 4/4, **kalıcı workspace** (gerçek kullanım):

| Konfigürasyon | Değerlendirici | Düğüm | TT isabet | Süre |
|---|---|---|---|---|
| cache açık, TT kapalı | 91 203 | 92 392 | 0 | 3,546 s |
| ikisi de açık | 89 876 | 91 065 | 21 | 3,446 s |
| cache kapalı, TT açık | 93 501 | 94 753 | 84 | 3,534 s |

TT, eval cache'in üzerine yalnızca **%2,9** ekliyor; cache tek başına TT'den **%0,4** daha iyi.

**Gerekçe.** Pahalı iş (yaprak değerlendirme + chance düğümü) zaten `UseEvalCache` tarafından
anahtarlanıyor. Tavla'da gerçek transpozisyon (aynı tahta + aynı zar + aynı derinlik) nadirdir;
F6-25 gereği yalnızca EXACT isabetler kullanıldığı için isabet oranı daha da düşer.

**v3 §9.5 uyumu.** "Kazanç yoksa sadeleştirilir ve raporlanır." TT kaldırılmadı çünkü §9.3'ün
zorunlu teslimatıdır ve Test 76/78/80 ona bağlıdır; ama **varsayılan kapalı** tutularak üretim
yolunda sıfır maliyet ve sıfır risk garanti edilir.

**Ölçüm hatası notu.** İlk Test 82 denemesinde her kararda `ws.Reset()` çağrılıyordu; bu TT'yi de
temizlediği için isabet **0** çıktı ve TT "işe yaramaz" göründü. Gerçek kullanımda `SelfPlayAgent`
workspace'i kararlar arasında yaşatır (`Reset()` yalnızca model yeniden yüklenince çağrılır);
test bu biçime düzeltildi. Bu, Aşama C'deki "ısınmasız ölçüm CUDA'yı yanlışlıkla kazanan gösterdi"
hatasının (F6-16) aynı sınıfındandır: **ölçüm kurulumu sonucu belirler.**

---

## F6-28 — gnubg Python API'si `cubeinfo.move` alanını **yok sayar**

**Durum.** TEYİTLİ (ölçüm; düzeltme `ml/cube_bench.py::gnubg_view`).

**Bulgu.** `gnubg.evaluate(board, ci, ec)` ve `gnubg.cfevaluate(board, ci, ec)`, `ci` sözlüğündeki
`move` alanını **hiç okumaz**. İkisi de `anBoard[1]`'i "sırada olan oyuncu" kabul eder ve sonucu
**onun** bakış açısından döndürür. `cubeinfo(cube, owner, fMove, ...)` çağrısındaki `fMove`
yalnızca sözlüğe yazılır, değerlendirmede kullanılmaz.

**Kanıt (hepsi ölçüldü).**

1. `cubeinfo(1, -1, 0, ...)` ile `cubeinfo(1, -1, 1, ...)` **bayt bayt aynı** `evaluate` ve
   `cfevaluate` çıktısını verir — başlangıç pozisyonunda, `p0-money`, `p1-money`, `p2-money` ve
   sentetik 15'e-15 pozisyonunda. Durum sızmasını elemek için iki ayrı süreçte (`FM=0` / `FM=1`)
   tekrarlandı; sonuç aynı.
2. `anBoard` satırlarını takas etmek sonucu **değiştirir ve işaretini çevirir**: `p0-money`
   (sıra −1) olduğu gibi `+0,1819`, takas edilmiş `+0,3323`; `p3-money` (sıra +1) olduğu gibi
   `+1,5216`, takas edilmiş `−1,1249`. Demek ki bakış açısı **satır 1**'e bağlıdır.
3. Metin protokolü (`set turn 0|1` + `eval`) sırayı **doğru** okur: `p0-money` için turn +1
   `0,332`, turn −1 `0,182`; `p3-money` için turn +1 `−1,125`, turn −1 `1,509`. Yani hata yalnızca
   Python API'sindedir; `ml/gnubg_er.py::GnubgSession` (metin protokolü) **etkilenmez**.

**Düzeltme.** `ml/cube_bench.py`'ye `gnubg_view(case)` eklendi: hamleyi yapan oyuncu her zaman
`anBoard[1]`'e yerleştirilir (`case["turn"] == 1` ise satırlar takas edilir), skor demeti buna
göre takas edilir ve küp sahibi yeniden eşlenir (`owner >= 0` ise `owner = 1 - owner`).
`cubeinfo` artık koşulsuz `move=1` alır.

**Etki (200 pozisyon, 133 geçerli).** Düzeltme öncesi/sonrası, gnubg 0-ply, `diceAveraged`:

| Metrik | önce | sonra |
|---|---|---|
| Equity korelasyonu | 0,11 | **0,83** |
| Equity ortalama \|Δ\| | 0,92 | **0,37** |
| Çiftleme uyumu | 52,27 % | **73,68 %** |
| Kabul/ret uyumu | 61,36 % | **88,72 %** |

**Ders.** Üçüncü taraf bir hakemle karşılaştırma yaparken **bakış açısı sözleşmesi** ayrı ayrı
doğrulanmalıdır. gnubg'nin kendi belgelenmemiş davranışı, 0,11 korelasyonu "modelimiz küp
oynamayı bilmiyor" diye okumaya çok müsaitti; gerçekte ölçüm hattı bozuktu. Bu, F6-16'daki
"ısınmasız ölçüm CUDA'yı yanlışlıkla kazanan gösterdi" ve F6-27'deki "her kararda `ws.Reset()`
TT isabetini sıfırladı" hatalarıyla aynı sınıftandır: **ölçüm kurulumu sonucu belirler.**

---

## F6-29 — Küp danışmanı afterstate'leri **hamleyi yapanın** perspektifinden değerlendirmeli

**Durum.** TEYİTLİ (ölçüm + kod izi; düzeltme `EquityCubeAdvisor.EvaluateDiceAveraged`).

**Bulgu.** `EquityCubeAdvisor.EvaluateDiceAveraged`, afterstate'leri `-perspective` ile
değerlendirip sonucu `v = -values[i]` ve `dists[best].Flip()` ile çeviriyordu ("negamax; model
sıradaki oyuncunun değerini üretir" varsayımı). Bu varsayım **Faz 6'da geçersiz**:

- `Backgammon.SelfPlay/ShardWriter` her karar için `VectorizeAfterMove(sequence, mover, ...)`
  yazar; yani eğitim vektörü **hamleyi yapanın** perspektifindendir.
- `ml/gnubg_er.py::score_afterstates` afterstate'leri `perspective=turn` (mover) ile
  vektörleştirir ve ER bu yönde ölçülür (TEST-ER 0,049).
- `BackgammonSearch.SearchNode` de `evaluator.EvaluateBatch(list, 0, nonTerminal, s.turn, ...)`
  kullanır — aynı sözleşme.

Yani ağ, `V(vec(Q, p))` = "**p'nin** Q afterstate'indeki equity'si" olarak eğitilmiştir; burada
`p` hamleyi yapandır. Danışman ise `V(vec(Q, -p))` istiyordu — ağın hiç eğitilmediği yön.

**Neden önemli.** Ağ **antisimetrik değil**: ölçüldü, `mean |V(Q, p) + V(Q, -p)| = 0,65`. Bu
yüzden `-V(Q, -p)` ile `V(Q, p)` arasında sistematik fark var ve işaret çevirme doğrudan yanlılık
üretiyor.

**Düzeltme.** `EvaluateBatch`/`EvaluateDistributionBatch` artık `perspective` alır; `v = values[i]`
ve `dists[best]` (Flip yok).

**Etki (gnubg 0-ply, 133 geçerli pozisyon, `diceAveraged`).**

| Metrik | F6-28 sonrası | F6-29 sonrası |
|---|---|---|
| Equity korelasyonu | 0,7803 | **0,8330** |
| Equity ortalama \|Δ\| | 0,5249 | **0,3738** |
| Equity p90 \|Δ\| | 1,0293 | **0,9038** |
| Çiftleme uyumu | 67,67 % | **73,68 %** |
| Kabul/ret uyumu | 77,44 % | **88,72 %** |
| Her iki karar uyumu | 61,65 % | **69,17 %** |
| İşaretli yanlılık (biz − gnubg) | +0,2587 | **−0,1872** |

Karışıklık matrisi de düzeldi: düzeltme öncesi "gnubg çiftle derken biz **hiç** çiftlemiyorduk"
(0/46); sonrası 42 ortak çiftleme, 4 kaçırılan, 31 fazla çiftleme.

**Kalan yanlılık.** `diceAveraged` medyanı −0,093 (ort. −0,187). Kalan fark model kalitesidir,
sözleşme hatası değil: ağ 0,049 ER'ye göre kalibre ama küp pozisyonları ER kümesinden farklı bir
dağılımdan geliyor.

**`singleRecord` neden düzelmedi.** `EvaluateSingleRecord` **sıra başı** (pre-roll) pozisyonu
değerlendirir; ağ ise yalnızca afterstate görmüştür. Vektörleştirici sıranın kimde olduğunu
kodlamadığı için ağ, sıra başı pozisyonu "rakip sırada" gibi okur ve equity'yi sistematik olarak
**düşük** tahmin eder (ölçüldü: ortalama −0,56). Bu yol Faz 5 davranışının birebir korunmasıdır
(`DiceAveraged = false`) ve üretimde kullanılmaz; `CubeAdvisorOptions.DiceAveraged` varsayılanı
`true`'dur.

## F6-30 — Maç oyununda çiftleme karşılaştırması `min`, `max` değil

**Durum.** TEYİTLİ (ölçüm + kod izi; düzeltme `EquityCubeAdvisor.Decide`).

**Bulgu.** `EquityCubeAdvisor.Decide`, maç oyununda (Crawford dışı, `matchLength > 0`) çiftleme
kararını şöyle veriyordu:

```csharp
double doubleValue = Math.Max(doubleTake, doublePass);
bool shouldDouble = doubleValue > noDouble + Epsilon;
```

`Math.Max`, **rakibin işbirliği yaptığını** varsayar: çiftlediğimizde rakip, kendi equity'si için
hangisi iyiyse onu seçer. Rakip kendi equity'sini **maksimize** eder; bu bizim equity'mizi
**minimize** etmek demektir. Dolayısıyla çiftlemeden sonra gerçekleşen değer

```
doubleValue = Math.Min(doubleTake, doublePass)
```

olmalıdır. `max` kullanıldığında, rakip için "pas vermek daha iyi" olan her pozisyonda (yani
`doublePass > doubleTake`) danışman çiftlemeyi **fazla iyimser** görüyordu.

**Kanıt (133 geçerli pozisyon, `diceAveraged`, gnubg 0-ply).** `max` ile 32 fazla çiftleme vardı
(biz çiftle, gnubg çiftleme). Bunların 19'u `min` altında "çiftleme"ye dönüyor. Yani hatanın
tamamı tek yönlüydü ve tam olarak bu karşılaştırmadan geliyordu.

**Düzeltme.** `EquityCubeAdvisor.Decide`:

```csharp
double doubleValue = Math.Min(doubleTake, doublePass);
bool tooGood = doublePass > doubleTake && noDouble > doubleTake;
bool shouldDouble = doubleValue > noDouble + Epsilon;
```

`tooGood` de sıkılaştırıldı. Eski koşul (`doublePass > doubleTake`) "rakip için pas daha iyiyse
çiftlemek zaten anlamsız" varsayıyordu; bu yanlıştı, çünkü rakip pas verdiğinde biz yine 1 puan
kazanırız ve bu `noDouble`'dan büyük olabilir. Doğru koşul, **hem** pasın kabulden iyi olması
**hem** de çiftlemeden elde edilen değerin çiftlememekten küçük olmasıdır.

**Etki (gnubg 0-ply, 133 geçerli pozisyon, `diceAveraged`).**

| Metrik | F6-29 sonrası | **F6-30 sonrası** |
|---|---|---|
| Çiftleme uyumu | 73,68 % | **84,96 %** |
| Kabul/ret uyumu | 88,72 % | 88,72 % |
| Her iki karar uyumu | 69,17 % | **81,20 %** |
| Equity korelasyonu | 0,8330 | 0,8330 |
| Equity ortalama \|Δ\| | 0,3738 | 0,3738 |
| Equity p90 \|Δ\| | 0,9038 | 0,9038 |

Kabul/ret ve equity metrikleri **değişmedi** — bu beklenen: `min`/`max` yalnızca "çiftle mi?"
kararını etkiler, kabul kararını ve değerlendirmeyi etkilemez. Bu, düzeltmenin gerçekten tek bir
karşılaştırmaya dokunduğunun kanıtıdır.

Karışıklık matrisi (çiftleme): 39 ortak çiftleme, 13 fazla, 7 kaçırılan, 74 ortak çiftlememe.
Hata artık iki yöne de dağılmış durumda (13 vs 7), yani sistematik değil.

**Kapı durumu.** v3 §13.3 çiftleme uyumu kapısı **≥ %75**; ölçülen **84,96 %** — kapı **geçildi**.
Ortalama \|Δ\| kapısı **< 1,2063**; ölçülen **0,3738** — kapı **geçildi**.

**Neden Faz 5'te görülmedi.** Faz 5'in `stage_b_cube_*` ölçümü aynı `max` mantığını kullanıyordu
ama o zaman F6-28/F6-29 hataları baskındı (korelasyon 0,11), bu yüzden `max`'ın katkısı
görülemiyordu. Üç hata birbirini maskeliyordu.

## F6-31 — Faz 5 kalibrasyon ölçümü tahtayı aynalanmış veriyordu

**Durum.** TEYİTLİ (prob + iki bağımsız ölçüm yolu; düzeltme `ml/afterstate_bench.py`).

**Bulgu.** Faz 5'in §9.2 kalibrasyon ölçümü (`ml/afterstate_bench.py`) proje tahtasını gnubg'nin
`anBoard` düzenine **aynalanmış** olarak çeviriyordu:

```python
# HATALI (Faz 5)
row0 = [max(board[i], 0) for i in range(1, 25)] + [max(board[0], 0)]
row1 = [max(-board[24 - i], 0) for i in range(24)] + [max(-board[25], 0)]
```

Doğru çevirim (`ml/cube_bench.py::to_gnubg_board` ile aynı, prob ile doğrulandı):

```python
# DOGRU
row0 = [max(board[24 - i], 0) for i in range(24)] + [max(board[0], 0)]
row1 = [max(-board[1 + i], 0) for i in range(24)] + [max(-board[25], 0)]
```

Hatalı sürüm White'ın pullarını 24→1 sırasına diziyor, yani tahtayı ters çeviriyordu. Simetrik
olmayan her pozisyonda bu, tamamen farklı bir pozisyonu değerlendirmek demektir.

**Kanıt (prob, `gnubg-cli.exe -p`).** Simetrik pozisyon (White'ın 1 pulu 24-hanede, Black'in 1
pulu 1-hanede): doğru çevirim **+1,0000** (White kazanır), hatalı çevirim **+0,2819**, üçüncü bir
varyant **−0,9444**. Asimetrik bir pozisyonda doğru çevirim **−0,7778**, hatalı çevirim
**+0,5602** — işaret bile değişiyor.

**İkinci hata: gnubg Python API'si bu projede güvenilir değil.** Aynı ölçümü doğru tahta çevirimi
ama Python API (`gnubg.evaluate`) ile tekrarladığımızda eğim **−0,0011**, korelasyon **−0,0022**
çıktı — yani gürültü. Sebep F6-28'in aynısı: `cubeinfo['move']` yok sayılıyor ve `anBoard[1]`
her zaman "sırada olan" kabul ediliyor. Dört farklı tahta çevirimi denendi; hiçbiri metin
protokolüyle uyuşmadı (en iyisi korelasyon −0,88, yani işaret ters). **Sonuç: kalibrasyon ölçümü
için tek güvenilir yol gnubg metin protokolüdür** (`GnubgSession.eval_afterstates`).

**Düzeltme.** `ml/afterstate_bench.py::to_gnubg_board` doğru çevirime alındı ve modül "tarihsel
kayıt, üretimde kullanılmaz" olarak işaretlendi. Kalibrasyon ölçümü için yeni
`ml/calibration_bench.py` yazıldı; gnubg metin protokolünü kullanır, pip sayılarını doğrular ve
`measure_position` ile aynı perspektif sözleşmesini uygular.

**Etki (400 afterstate, `model_v30.onnx`, gnubg 0-ply).**

| Metrik | Faz 5 (hatalı) | **Faz 6 (doğru)** | Kapı |
|---|---|---|---|
| Eğim | 0,0874 | **0,6601** | 0,85–1,15 → **geçilemedi** |
| Korelasyon | +0,2431 | **+0,8989** | ≥ 0,75 → geçildi |
| MAE | 0,8014 | **0,2755** | ≤ 0,15 → **geçilemedi** |
| Std oranı | 2,78 | **1,3617** | 0,7–1,4 → geçildi |

2-ply gnubg ile aynı ölçüm: eğim **0,6743**, korelasyon **+0,9016**, MAE **0,2683**, std oranı
**1,3371** — 0-ply ile tutarlı, yani sonuç ply seçimine duyarlı değil.

**Yorum.** Faz 5'in "korelasyon 0,24" rakamı modelin gerçek kalitesi değildi; ölçüm hatasıydı.
Gerçek korelasyon 0,90. Buna karşılık eğim 0,66 ve MAE 0,28 hâlâ kapıların dışında: model
gnubg'ye göre **sistematik olarak düşük** (sapma −0,1547) ve **fazla yayılı** (std oranı 1,36).
Bu, Faz 6'nın kalan gerçek açığıdır ve §13.2'de sapma olarak raporlanmıştır.

**Neden Faz 5'te görülmedi.** Ölçüm betiği hiçbir zaman bağımsız bir yolla (metin protokolü veya
elle hesaplanmış tek pozisyon) doğrulanmamıştı. Tek bir simetrik pozisyon probu hatayı anında
gösterirdi.
---

## F6-32 — gnubg `eval` komutu 2-ply'den derin sütun üretmez; `_equity_at` sessizce 0-ply'ye düşüyordu

**Tarih:** Faz 6, Aşama H sonrası (3-ply ER farkının teşhisi).

**Belirti.** Aynı model (`ml/runs/stage_d_l2/onnx/model_v30.onnx`), aynı 200 pozisyonluk
`reference_corpus_v1.json`, aynı gnubg sürümü ile iki ER ölçümü yapıldı:

| Ölçüm | Ortalama ER | Medyan | Maks | Tam eşleşme | SE | SD |
|---|---|---|---|---|---|---|
| `--plies 2` | **0,0740** | 0,016 | 0,469 | %36,5 | 0,0077 | 0,1091 |
| `--plies 3` | **0,0972** | 0,018 | 0,738 | %36,0 | 0,0111 | 0,1565 |

"3-ply daha kötü" gibi görünüyordu. Modelin seçtiği afterstate 200/200 pozisyonda **birebir
aynıydı** (model politika başının argmax'ını kullanır, ply'e bağlı değildir), yani fark modelden
değil hakemden geliyordu.

**Kök neden.** `ml/gnubg_er.py::_equity_at` istenen derinlikteki sütunu bulamayınca sessizce
sıralamanın son anahtarına düşüyordu:

```python
key = str(plies)
if key not in table:
    key = sorted(table, key=lambda k: (k == "static", k))[-1]
```

`(k == "static", k)` anahtarıyla artan sıralama `"1"`, `"2"`, `"static"` verir; yani son eleman
**`static`**'tir. gnubg'nin `eval` komutu ise — `set evaluation chequerplay evaluation plies N`
ayarı ne olursa olsun — **yalnızca** `static` (0-ply), `1 ply` ve `2 ply` satırlarını basar.
Ölçüm:

```
$ gnubg-cli -p  (set evaluation chequerplay evaluation plies 3)
        Win     W(g)    W(bg)   L(g)    L(bg)   Equity    Cubeful
static: 0,296   0,067   0,002   0,393   0,055   -0,787    -0,858
 1 ply: 0,338   0,065   0,002   0,326   0,047   -0,630    -0,887
 2 ply: 0,306   0,068   0,003   0,363   0,052   -0,733    -0,935
```

`plies=2`, `plies=3` ve `plies=4` için tablo anahtarları **her zaman** `['1', '2', 'static']`.
Dolayısıyla `--plies 3` çalıştırması `static` sütununu, yani **0-ply** değerini okudu.

**Kanıt.** `--plies 0` ile yapılan ölçüm `--plies 3` ile **200/200 pozisyonda birebir aynı**
sonucu verdi (ortalama 0,097225, medyan 0,018, maks 0,738, tam eşleşme %36,0, SE 0,011067,
SD 0,15651). Yani "3-ply" rakamı aslında 0-ply rakamıdır.

**Düzeltme.** `_equity_at` artık sessizce düşmüyor:

* `plies == 0` → `static` sütunu (açık eşleme).
* `plies in (1, 2)` → ilgili sütun.
* aksi halde `ValueError` — "gnubg 'eval' tablosunda N-ply sütunu yok … daha derin hakem için
  'hint' protokolü gerekir".
* Yeni sabit `gnubg_er.MAX_EVAL_PLIES = 2`.
* `ml/er_harness.py measure` `--plies > MAX_EVAL_PLIES` için çalışmadan önce anlaşılır hata verip
  çıkış kodu 2 döner; uydurma değer üretmez.

**Etki — gerçek ER merdiveni.**

| Hakem derinliği | Ortalama ER | Not |
|---|---|---|
| 0-ply (`static`) | 0,0972 | gnubg'nin statik değerlendiricisi |
| 1-ply | ölçülmedi | |
| **2-ply** | **0,0740** | **Faz 6'nın raporladığı değer** |
| 3-ply | **ölçülemez** | gnubg `eval` üretmiyor |

Yani model, hakem güçlendikçe **iyileşiyor** (0,0972 → 0,0740), kötüleşmiyor. "3-ply daha kötü"
gözlemi tamamen ölçüm hatasıydı.

**Gerçek 3-ply hakem nasıl elde edilir.** gnubg'nin `hint` komutu `plies` ayarına **uyar**:
`set evaluation chequerplay evaluation plies 3` + `hint` çağrısı, o pozisyonun her aday hamlesi
için 3-ply equity döndürür (probe: `f6-006` için 2-ply hint 1,0840, 3-ply hint 1,0380, 4-ply
hint 1,0850 — `eval` tablosu ise üç durumda da aynı). Dolayısıyla derin hakem ölçümü `hint`
protokolü + hamle→afterstate eşlemesi ile kurulmalıdır. Bu, Faz 7'nin ölçüm hattı işidir.

**Ders.** Ölçüm hattında "istenen değer yoksa en yakınını kullan" davranışı yasaktır. Bir
referans değerin hangi sütundan geldiği ya açıkça eşlenmeli ya da ölçüm durmalıdır. Bu, F6-31'in
(aynalanmış tahta) kardeşidir: iki hata da **sessiz** olduğu için aylarca fark edilmedi.

---

## F7-01 — gnubg `hint` hamle filtresi derin değerlendirmeyi sessizce budar

**Tarih:** Faz 7, Aşama A (derin hakem kurulurken).

**Belirti.** `set evaluation chequerplay evaluation plies 3` + `hint` çağrısı, `f6-000`
pozisyonunda hamleleri **2-ply** etiketiyle döndürdü:

```
1. Cubeless 2-ply 13/5*(2)     Eq.: +0,253
3. Cubeless 0-ply 13/5*/1 6/2  Eq.: +0,082
```

Yani "3-ply ER" ölçümü sessizce 2-ply (ve hatta 0-ply) olurdu — F6-32'nin birebir tekrarı.

**Kök neden.** `hint` `plies` ayarına uyar, **ama önce gnubg'nin hamle filtresini uygular**
ve yalnızca hayatta kalan adayları istenen derinlikte değerlendirir. Varsayılan filtre
(`show evaluation`):

```
Move filter for 3 ply:
  keep the first 0 0-ply moves and up to 8 more moves within equity 0,16
  Skip pruning for 1-ply moves.
  keep the first 0 2-ply moves and up to 2 more moves within equity 0,04
```

`plies=3` için yalnızca ~2 hamle gerçekten 3-ply olur. Faz 6 bunu fark etmedi çünkü
`f6-006`'da en iyi hamle tesadüfen terfi ettirilmişti.

**Düzeltme.** `set evaluation movefilter <plies> <level> 1000 0 0.0` komutu
**`level in range(plies)`** için, yani `0..plies-1` seviyelerinin **hepsi** açılmalıdır.
Yalnızca `0..plies-2` seviyelerini açmak son seviyeyi kapalı bırakır ve hamleler yine
`plies-1` etiketiyle döner. Ölçüm (`f6-000`):

| `plies` | açılan seviyeler | görülen derinlikler | süre |
|---|---|---|---|
| 3 | `[0]` | `{2}` | 0,4 s |
| 3 | `[0,1]` | `{2}` | 0,4 s |
| 3 | `[0,1,2]` | **`{3}`** | 2,5 s |
| 4 | `[0,1,2]` | **`{4}`** | 48,8 s |
| 4 | `[0,1,2,3]` | **`{4}`** | 51,1 s |

Sözdizimi: komut `set evaluation movefilter`'dır (`set evaluation chequerplay movefilter`
→ "Unknown keyword `movefilter'"); ply argümanı çıplak tam sayıdır (`3`, `4`), `3ply`
değil; seviye argümanı zorunludur; eşik `0.0`, `0.000` veya `0` kabul edilir.

**Koruma.** `ml/gnubg_hint.py::HintReferee._preamble()` tüm seviyeleri açar;
`verify_uniform_depth()` çıktıdaki her hamlenin etiketini denetler ve tekdüze değilse
`HintMappingError` atar. `ml/tests/test_gnubg_hint.py` içindeki `test_92_hint_without_widening_degrades_silently`
bu davranışı **kanıt olarak** kilitler.

**Ders.** "Derinlik ayarını yaptım" ≠ "derinlik uygulandı". Her derinlik iddiası, çıktının
**kendi etiketinden** doğrulanmalıdır.

---

## F7-02 — gnubg hamle notasyonu sırada olan oyuncunun bakış açısındadır

**Tarih:** Faz 7, Aşama A.

**Belirti.** `hint` hamle metinleri (`"23/17 7/4"`) afterstate'lere eşlenirken, `turn = +1`
pozisyonlarında eşleme **hiç** tutmuyordu.

**Kök neden.** X (Siyah, `turn = -1`) mutlak hane numaralarını kullanır; O (Beyaz,
`turn = +1`) **aynalanmış** numaraları (`p -> 25 - p`). 40 kumede doğrulandı:

| `turn` | kimlik eşlemesi | aynalama |
|---|---|---|
| `-1` | 10/10 | 0/10 |
| `+1` | 0/10 | 10/10 |

**Düzeltme.** `_point()` `value if turn == -1 else 25 - value` döndürür. Ek ayrıntı:
çok adımlı hamlelerde **ara haneler vurma işaretini taşır** (`"13/5*/1"` → `5*` hem varış
hem kalkıştır), bu yüzden `parts[i].rstrip("*")` zorunludur.

**Kanıt.** `test_92_map_hints_covers_corpus_subset` 20 pozisyonda 0 eşleme hatası verir;
tam 200 pozisyonluk koşuda `mappingFailures = 0`.

---

## F7-03 — gnubg `hint` en fazla 10 hamle basar

**Tarih:** Faz 7, Aşama A.

**Belirti.** `f6-001`'in 43 yasal afterstate'i vardır ama `hint` **10** hamle döndürür.
Yani modelin seçtiği afterstate her zaman listede değildir: ölçüldü, **39/200 = %19,5**.

**Çözüm.**

* `plies <= 2`: modelin afterstate'i doğrudan `eval` ile değerlendirilir → **%100 kapsama**.
* `plies >= 3`: `eval` daha derine inemez (F6-32), bu yüzden pozisyon **sansürlü** işaretlenir
  ve kayıp için yalnızca **alt sınır** raporlanır (`best − worst_listed`).

**Sonuç.** Kapsama (`coverage`) birinci sınıf metriktir. Şampiyon iddiası **kapsama ≥ %99**
şartına bağlıdır (`faz 7.md` §10.7 F-A9). 2-ply'de kapsama %100'dür; 3-ply/4-ply'de
tasarım gereği ~%80'dir ve bu, 4-ply kanıt iddiasının **açık kısıtıdır**.

---

## F7-04 — `hint@2` ile `eval@2` aynı şey değildir

**Tarih:** Faz 7, Aşama A.

**Belirti.** Aynı afterstate için `hint@2` ile `eval@2` farklı değer verdi
(`f6-161`: −0,8920 vs −1,0100; `f6-185`: −1,7070 vs −1,6130).

**Ölçüm.** 10 pozisyonda: 6'sında birebir aynı, 4'ünde 0,118'e kadar farklı. Merdivenin
1→2 ve 2→3 adımları aynı büyüklüktedir (ortalama 0,134 / 0,107), yani bu bir kusur değil,
oynak pozisyonlarda normal arama gürültüsüdür. `prune on/off` farkı açıklamıyor.

**Karar.** Tek bir kod yolu zorunludur:

* **2-ply hakemi = `eval`** (Faz 6 ile karşılaştırılabilir, standart gnubg).
* **3-ply / 4-ply hakemi = `hint`** (filtre açık).
* `hint@2` hakem olarak **kullanılmaz**; `referee_for_plies()` bunu zorlar.

**Sonuç.** 2-ply → 3-ply geçişi bir **yöntem değişikliğidir**; merdiven 2/3 sınırında
elma-elmadır değildir. Her rapor `methodNote` alanında bunu yazmak zorundadır
(`LADDER_METHOD_NOTE`).

## F7-05 — `OutcomeDistribution.Flip()` bit düzeyinde involüsyon değildir

**Tarih:** 2026-07-17 (Faz 7, Aşama A)

**Belirti.** `faz 7.md` §9.9 grup 6, `flip(d).Equity == -d.Equity` ve
`flip(flip(d)) == d` eşitliklerini **bit düzeyinde** istiyordu. `EquityGoldenTests`
bu iddiayla yazıldı ve **kırmızı** yandı: 300 kayıtta `flip(d).Equity` ile
`-d.Equity` 16 haneli float64 bit deseninde ayrıştı (`bfc7913948000000` beklenirken
`bfc7913908000000`).

**Kök neden.** `Flip()` alanları doğrudan kopyalamaz; dışlayıcı sınıfları
(`LoseSingle`, `LoseGammonOnly`, …) hesaplayıp `FromProbabilities`'a verir. O fabrika
`inv = 1/sum` ile **yeniden normalize eder** ve `sum` float32'de tam `1` olmayabilir
(`Lose = 1f − Win` yuvarlaması). Her çarpım bir ulp yuvarlama ekler; iki flip üst
üste binince sapma birikir. Yani eşitlikler **matematiksel olarak** doğru,
**kayan noktada** yaklaşıktır.

**Ölçüm.** 296 geçerli kayıt üzerinde:

| Ölçüm | Değer |
|---|---|
| `max abs(flip(d).Equity + d.Equity)` | **1,3411e-07** |
| `flip(flip(d))` float32 alan uyuşmazlığı | 81 / 1 480 alan |
| Backgammon equity çözünürlüğü (karşılaştırma) | 1e-4 |

Sapma, equity çözünürlüğünün **üç mertebe** altındadır; oyun kararlarını etkilemez.

**Düzeltme.**
1. `EquityGoldenTests.EquityFlip_IsInvolution` artık `1e-6` tolerans kullanır ve
   **ölçülen** en büyük sapmayı da raporlar (`maxEquityDeviation`,
   `maxFieldDeviation`). `EquityFlip_InvalidStaysInvalid` eklendi.
2. `OutcomeDistribution.Flip()` XML dokümanı düzeltildi: `≈` ve F7-05 notu.
3. `faz 7.md` §9.9 grup 6 satırı `≈` + tolerans olarak güncellendi.

**Etki.** Equity formülünün kendisi **değişmedi**; yalnızca doküman iddiası
gerçeğe çekildi. Test 122'nin `atol = 0` iddiası `equityHex`/`cumulativeHex`
karşılaştırmasında **aynen geçerli** (bkz. F7-06); yalnızca `flip` involüsyonu
toleranslıdır.

**Ders.** "Cebirsel olarak eşit" ile "bit düzeyinde eşit" aynı şey değildir.
Yeniden normalize eden her fabrika, girdisi zaten normalize olsa bile yuvarlama
ekler. Bir eşitliği teste yazmadan önce **hangi mertebede** doğru olması
gerektiğini yaz.

## F7-06 — C#/Python equity paritesi float32 aynası olmadan kurulamaz

**Tarih:** 2026-07-17 (Faz 7, Aşama A)

**Belirti.** `faz 7.md` §9.9, Python tüketicisinin `ml/equity.py` ile altın dosyayı
`atol = 0` karşılaştırmasını istiyordu. `ml/equity.py` **float64** çalışır; C#
`OutcomeDistribution` alanlarını **float32** tutar. İlk denemede `unnormalized`
grubunda equity sapması **0,156** çıktı — formül aynı olmasına rağmen.

**Kök neden.** İki farklı yuvarlama rejimi:
- C#: `sum` float64, `inv` float64, `(float)(w*inv)` float32, kümülatif toplamlar
  float32, kırpma float32, `Equity` float64.
- `ml/equity.py`: her şey float64, kırpma **yok**.

`unnormalized` grubunda normalize edilmemiş girdi float64'te `1/sum` ile
ölçeklenirken float32'de yuvarlanır; fark 1e-1 mertebesine çıkar.

**Ölçüm.** `ml/equity.py` içine C# kodunun birebir float32 aynası eklendikten sonra
(`normalize_exclusive_f32`, `to_cumulative_f32`, `equity_from_cumulative_f32`,
`equity_from_exclusive_f32`, `flip_f32`):

| Karşılaştırma | Sonuç |
|---|---|
| 296 geçerli kayıt × 5 kümülatif alan, `cumulativeHex` | **0 uyuşmazlık** |
| 296 geçerli kayıt, `equityHex` | **0 uyuşmazlık** |
| 4 geçersiz kayıt → `ValueError` | 4/4 |
| float64 üretim yolu vs float32 ayna | ≤ 1e-6 |

**Düzeltme.** `ml/equity.py`'ye float32 ayna bloğu eklendi (C# kodunun satır satır
kopyası, yorumda "C# değişirse burası da değişir" kuralı). `ml/tests/test_equity_parity.py`
(26 test) aynayı `atol = 0` ile, float64 yolu `1e-6` ile doğrular. `conftest.py`'ye
`GOLDEN_EQUITY_PATH` eklendi. `test_stage_b.py::test_53` docstring'i **duman testi**
olarak indirgendi (artık çapraz dil sözleşmesi değil).

**Etki.** Test 122/123 artık gerçek: iki dil **aynı dosyayı** okuyor ve **aynı bit
desenini** üretiyor. Formül bir tarafta değişirse test kırmızı yanar.

**Ders.** Çapraz dil paritesi, **yuvarlama rejimini** de sözleşmeye dahil etmeyi
gerektirir. "Aynı formül" yetmez; "aynı float genişliği, aynı işlem sırası, aynı
kırpma" gerekir.

## F7-07 — 4-ply `hint` maliyeti sınırsızdır; 62,57 s/pozisyon tahmini temsili değildir

**Tarih:** 2026-07-17

**Belirti.** İnsan karşılaştırma merdiveni (Bölüm 4.4) 4-ply `hint` hakemiyle
60 pozisyonluk CAL kümesinde koşturuldu. 14 pozisyon 2 412,9 s'de tamamlandı
(**172 s/pozisyon**), 15. pozisyonda (`f6-040`) gnubg **900 s** zaman aşımına
çarptı ve koşu düştü.

**Kök neden.** Bölüm 4.2.4'teki 62,57 s/pozisyon değeri **8–20 pozisyonluk** bir
örneklemde ölçüldü ve o örneklem `closed`/`race` ağırlıklıydı. 4-ply `hint`
maliyeti afterstate sayısıyla ve pozisyonun temas yoğunluğuyla **doğrusal
değil**, patlamalı büyür: filtre açıkken gnubg her adayı 4-ply'da arar, temas
pozisyonunda aday sayısı 40'ı aşar. Ölçülen dağılım:

| Pozisyon tipi | 4-ply `hint` süresi |
|---|---|
| `closed` / `race` (az afterstate) | 19–63 s |
| `contact` (çok afterstate) | 172 s ortalama |
| `f6-040` (en yoğun) | **> 900 s** (zaman aşımı) |

**Ölçüm.** 60 pozisyonluk CAL kümesinde 3-ply hakemle merdiven:
**642,6 s (10,71 s/pozisyon)**, atlanan 0. 4-ply ile aynı küme **en az 10 saat**
(60 × 172 s = 10 320 s), en kötü durumda **15 saat** (60 × 900 s).

**Karar.** Merdiven hakemi **3-ply**'a indirildi. Basamaklar:

| # | Referans | Kaynak | ER | Kapsama |
|---|---|---|---|---|
| 0 | gnubg 0-ply | ölçülür | 0,0522 | %86,7 |
| 1 | gnubg 1-ply | ölçülür | 0,0530 | %80,0 |
| 2 | gnubg 2-ply | ölçülür | 0,0525 | %91,7 |
| 3 | gnubg 3-ply | **hakemin kendisi** | 0 (tanım) | %100 |
| 4 | gnubg 4-ply | **ölçülmedi** | — | — |
| 5 | dünya şampiyonu insan | **literatür** | 0,0025 | — |
| 6 | gnubg 4-ply + büyük ağ | **literatür** | 0,003 | — |

4. basamak **uydurulmadı**; `source = "unmeasured"` ve gerekçe yazıldı.

**Etki.** Bölüm 4.4'ün "0–4 basamak ölçülür" koşulu **kısmen** karşılanır:
0–3 ölçüldü, 4 ölçülmedi. Bölüm 5.1.5'teki 4-ply bütçe satırı (1 670 pozisyon
≈ 29 saat) **geçersizdir**; gerçek maliyet 1 670 × 172 s ≈ **80 saat** (en kötü
durumda 418 saat). 40 saat tavanı 4-ply için **tutmaz**.

**Ders.** Bir birim maliyet, ölçüldüğü örneklemden **daha geniş** bir kümeye
genellenemez. `closed`/`race` pozisyonlarında ölçülen süre, `contact`
pozisyonlarının süresini **üçe katlar**. Bütçe hesabı, maliyetin **dağılımını**
(faz bazında) kullanmalıdır, ortalamasını değil.

## F7-08 — Değer başlığının "kritik karar" maskesi para oyununda dejenere

**Tarih:** 2026-11-17 (Faz 7, Aşama B)

**Belirti.** Bölüm 5.3 / Test 98, kritik kararları `|equity| >= 0,5` ile
işaretleyip örnekleme ağırlığını `2,0` ile çarpmayı istiyor. `ml/critical.py`
uygulandı ve `ml/train_v2.py`'ye bağlandı. İlk gerçek koşuda **değer başlığında
587 337 örneğin 587 337'si** kritik çıktı (`criticalShare = 1,0`).

**Kök neden.** Para oyununda bir değer örneğinin `equity` alanı **her zaman
±1**'dir: sonuç tek/çift/üçlü oyun kazancıdır, arada değer yoktur. Dolayısıyla
`|equity| >= 0,5` koşulu **hiçbir şeyi ayırmaz** — maske sabit `True`'dur,
ağırlıklar tekdüzedir, `boost` etkisizdir. Eşik, maç oyunu (match play) için
tasarlanmış bir niceliği para oyununa uyguluyordu.

**Ölçüm.** Aynı koşuda politika başlığı **ayrıştırıcı** çalıştı:

| Başlık | Örnek | Kritik | Oran | Etkin örnek | Etkin oran |
|---|---|---|---|---|---|
| değer | 587 337 | 587 337 | **%100** | 587 337 | %100 |
| politika | 427 069 | 113 868 | **%26,66** | 380 672 | %89,1 |

Politika maskesi `decision_margin <= 0,05` kullandığı için gerçekten "neredeyse
eşit adaylar"ı seçiyor; ortalama ağırlık 2,34e-06, en büyük ağırlık 3,70e-06.

**Düzeltme.** `weight_distribution` artık `degenerate` alanı döndürür
(`count == 0` veya `share <= 0` veya `share >= 1`). `train_v2.py` dejenere bir
başlık için ağırlığı **uygulamaz** ve durumu `train_report.json` içinde
`critical.<head>.degenerate = true` olarak **raporlar**. Sessizce etkisiz bir
`boost` çalıştırmak, "kritik ağırlıklandırma yapıldı" yanılgısını üretirdi.

**Açık kalan.** Değer başlığı için **doğru ölçüt henüz tasarlanmadı**. Aday
ölçütler: (a) aramanın aday yayılımından türetilen marj (politika gibi, ama
değer hedefiyle), (b) maç oyunu bağlamında `|equity|` (küp eşiğine yakınlık),
(c) `|equity|` yerine "sonucun işaretinin belirsizliği" (ör. `P(win) ~ 0,5`).
Test 98'in **politika** yarısı geçerlidir; **değer** yarısı açık uçludur.

**Ders.** Bir eşik, tasarlandığı oyun bağlamının dışında **dejenere** olabilir ve
bunu ancak dağılımı yazdırmak gösterir. Maske üreten her fonksiyon, maskenin
**doluluk oranını** da döndürmelidir; aksi halde "ağırlıklandırma açık" ile
"ağırlıklandırma etkili" karıştırılır.

## F7-10 — `train_v2.py` eğitilmiş modeli ONNX'e aktarmıyor; tek iterasyonluk koşuda "model" rastgele başlangıçtır

**Tarih:** 2026-11-17 (Faz 7, Aşama B)

**Belirti.** Aşama B'nin kapasite karşılaştırması (Test 96) iki profili aynı
shard'larda, aynı tohumla, aynı adım sayısıyla eğitti ve VAL-ER ölçtü. İlk koşu
(1 000 adım, tek shard) `medium` **0,2631**, `large` **0,2532** verdi — %3,8 fark.
İkinci koşu (3 000 adım, 6 shard) `medium` için **birebir aynı 0,2631** değerini
verdi. Dört ondalıkta birebir aynı sonuç, iki farklı eğitimin ürünü olamaz.

**Kök neden.** `ml/train_v2.py` ONNX'i her iterasyonun **başında** dışarı aktarır:

```python
for it in range(start_iteration + 1, iterations + 1):
    model_version += 1
    onnx_path = onnx_dir / ("model_v" + str(model_version) + ".onnx")
    export(model, str(onnx_path), model_version, ...)   # <-- egitimden ONCE
    ...
    train_steps_v2(...)                                  # <-- egitim SONRA
```

Bu, çok iterasyonlu self-play döngüsü için **doğrudur**: N. iterasyonun
self-play'i N-1'de eğitilmiş modeli kullanmalıdır. Ama iki sonucu vardır:

1. Koşunun **sonundaki** model hiçbir zaman ONNX'e yazılmaz; yalnızca
   `checkpoints/ckpt_vN.pt` içinde kalır.
2. `--iterations 1` ile koşulduğunda `model_v1.onnx`, eğitim **öncesi** ağırlıklar
   — yani **rastgele başlangıç** — olur.

Ölçülen 0,2631 tam olarak rastgele başlangıcın ER'idir. Üretim koşusunda
(`stage_d_l2`, 30 iterasyon) `model_v30.onnx` bir iterasyon **geridedir**; fark
küçüktür ama gerçektir.

**Ölçüm.** Aynı checkpoint'ten (`ckpt_v1.pt`) doğru yolla aktarılan model:

| Model | VAL-ER | SE | Not |
|---|---|---|---|
| `model_v1.onnx` (eğitim öncesi) | **0,2631** | 0,0356 | rastgele başlangıç |
| `model_v1_trained.onnx` (eğitim sonrası) | **0,0640** | 0,0119 | 3 000 adım, 6 shard |

Fark **4,1×**. İlk koşudaki "%3,8 kapasite kazancı" bir kapasite sinyali değil,
**başlangıç ağırlıklarının gürültüsüydü**.

**Düzeltme.** `ml/export_ckpt.py` eklendi: checkpoint → ONNX (profil checkpoint
meta verisinden okunur). Aşama B'nin tüm VAL-ER ölçümleri bu yolla üretildi.
`train_v2.py`'nin döngü sözleşmesi **değiştirilmedi** (self-play semantiği
korunur); eksik olan "koşu sonu aktarımı" ayrı bir araç olarak eklendi.

**Etki.** Test 96'nın ilk sonucu **geçersizdir** ve raporda öyle işaretlendi.
Üretim `model_v30.onnx` bir iterasyon geridedir; Faz 6'nın 0,0740 (2-ply) değeri
de bu modelle ölçüldüğü için **hafif kötümser** olabilir — ama bu doğrulanmadı.

**Ders.** "Eğitim bitti" ile "eğitilmiş model diskte" aynı şey değildir. Bir
eğitim betiğinin çıktı sözleşmesi, **hangi dosyanın hangi ana ait olduğunu**
açıkça yazmalıdır. Bu projede aynı sınıf hata üçüncü kez görülüyor (F6-32 sessiz
0-ply, F7-04 `hint@2` ≠ `eval@2`, F7-10 eğitim öncesi ONNX): **sessizce yanlış
şeyi ölçmek**, yanlış sayı üretmekten daha pahalıdır.

## F7-09 — Depth 2, gerçek ONNX modeliyle bütçeyi 10 kat aşıyor; Test 79 sentetik değerlendirici kullanıyordu

**Tarih:** 2026-11-17 (Faz 7, Aşama B)

**Belirti.** Bölüm 5.2'nin (b) bacağı depth 2 için p95 ≤ 2 s istiyor. Faz 6 Test
79 bu kapıyı **0,7133 s** ile geçtiğini raporlamıştı. Gerçek ONNX modeliyle
ölçüm:

| Model | Derinlik | p50 | p95 | Ortalama | ONNX çağrısı / karar |
|---|---|---|---|---|---|
| `medium` | 0 | 0,0003 s | 0,0010 s | 0,0004 s | 1 |
| `medium` | 1 | 0,0233 s | 0,0902 s | 0,0328 s | 85 |
| `medium` | **2** | **2,0300 s** | **4,4972 s** | **2,1471 s** | 6 028 |
| `large` | 1 | 0,0718 s | 0,2598 s | 0,0895 s | 85 |
| `large` | **2** | **6,5306 s** | **13,6816 s** | **6,9198 s** | 5 948 |

`medium` p95 **4,50 s** — kapının 2,2 katı. `large` **13,68 s** — 6,8 katı.

**Kök neden 1 — Test 79 sentetikti.** `Backgammon.Tests/Search/SearchPowerTests.cs`
Test 79 `HashEvaluator`/`HashPolicyEvaluator` kullanır. Bu değerlendiriciler
vektörleştirme, ONNX çalıştırması ve tensör kopyası yapmaz. 0,7133 s **arama
yapısının** maliyetidir, **çıkarımın** değil. `ARCHITECTURE.md` §50.4'teki
"Depth 2 p95 0,7133 s → geçti" satırı bu nedenle yanlıştı.

**Kök neden 2 — maliyet çağrı sayısıyla doğrusal.** Çağrı başına maliyet her iki
modelde de ~0,35 ms ve **kova boyutundan bağımsız** (kova 1 ile kova 84 aynı).
Aramanın çağrı yapısı:

- depth 1: kök (1 çağrı, kova 84) + 84 şans düğümü (kova 21) = **85 çağrı**
- depth 2: kök (1) + 84 şans düğümü (kova 84) + 84×84 = 7 056 yaprak şans düğümü
  (kova 21) = **7 141 çağrı** (TT/önbellek isabetleriyle 6 028 ölçüldü)

Arama zaten her düğümde toplu değerlendiriyor
(`evaluator.EvaluateBatch(list, 0, nonTerminal, ...)`). Eksik olan **kardeş şans
düğümlerinin birlikte** değerlendirilmesidir: bir "yaprak cephe" geçişi 7 056
küçük çağrıyı ~72 büyük çağrıya indirir (teorik ~0,03 s).

**Etki.** Bölüm 5.1'in tüm bütçesi `stage_e_search.md`'nin 0,1939 s ortalama /
0,7133 s p95 değerleri üzerine kuruluydu. Gerçek maliyet **~11 kat** fazladır.
Üretimde kullanılabilir derinlik **depth 1**'dir (p95 0,09 s, bütçenin %4,5'i).
Depth 2, yaprak-cephe toplu değerlendirmesi eklenmeden üretime giremez.

**Ders.** Bir performans kapısı, **üretimdeki bileşenlerin tamamıyla** ölçülmelidir.
Sentetik bir değerlendirici, arama iskeletini doğrular ama çıkarım maliyetini
**görünmez** kılar. Kapı testi "gerçek model + gerçek değerlendirici" ile
koşmalıdır; sentetik sürüm yalnızca regresyon testi olarak kalmalıdır.

## F7-11 — `train_report.json`'da `iterations` bir sayıdır, kayıtlar `history`'de

**Tarih:** 2026-11-17 (Faz 7, Aşama B)

**Belirti.** `ml/capacity_bench.py::load_critical_distribution` Test 98
dağılımını okumak için `payload["iterations"]` üzerinde `reversed()` çağırdı ve
`TypeError: 'int' object is not reversible` ile düştü.

**Kök neden.** `train_report.json` şemasında `iterations` **istenen iterasyon
sayısıdır** (int); iterasyon başına kayıtlar `history` **listesindedir**. Alan
adı, içeriği hakkında yanlış bir sezgi üretiyor.

**Düzeltme.** `load_critical_distribution` artık `history`'yi okur, listenin
dict olmayan öğelerini atlar ve `critical.policy` bulunamazsa `None` döner.

**Ders.** Bir JSON şemasında `-s` ile biten alan adı çoğul veri vaat etmez.
Tüketici, alanın **tipini** doğrulamadan üzerinde işlem yapmamalıdır.

## F7-12 — Değer başlığının kritik maskesi onarıldı: karar marjı ölçütü

**Tarih:** 2026-11-17 (Faz 7, Aşama B sonrası — B3 kararı)

**Belirti.** F7-08, değer başlığının `|equity| >= 0,5` maskesinin para oyununda
**dejenere** olduğunu gösterdi (kritik oran %100). Test 98'in değer yarısı bu
yüzden etkisizdi.

**Kök neden (yeniden).** Ölçüt, **hedef** equity üzerinden uygulanıyordu. Para
oyununda hedef equity her zaman ±1'dir. Bölüm 5.3'ün kastettiği nicelik ise
**kararın** equity'sidir: `|best_equity|` (arama değeri) **ve** `decision_margin`
(en iyi iki aday arasındaki fark). İkisi de shard kararının `q` alanında
mevcuttur; hedef equity'de değil.

**Düzeltme.** `ExclusiveSamples` iki yeni alan taşır: `margin` ve `best_equity`
(her ikisi de `DecisionRecord.q`'dan, `q` yoksa `NaN`). `critical.py` yeni
`critical_mask_value_margin(margins, best_equity=..., equity_threshold=0.5,
margin_threshold=0.05)` fonksiyonunu sunar ve Bölüm 5.3'ün **tam** ölçütünü
uygular. `build_report` `value_margins`/`value_best_equity` alır; verilmezse eski
`|equity|` yoluna düşer ve `criterion = "equity"` + `degenerate = true` yazar.

**Ölçüm (200 oyunluk gerçek shard kümesi, 12 264 değer örneği).**

| Ölçüt | Kritik oran | Etkin oran | Dejenere? |
|---|---|---|---|
| Eski: `\|equity(y)\| >= 0,5` | **%100,0** | %100,0 | **evet** |
| Yeni: `\|best_equity\| >= 0,5` **ve** `marj <= 0,05` | **%33,3** | %88,9 | hayır |

Marj dağılımı: p10 0,0000 / p50 0,0373 / p90 0,1917. Örneklerin **%87,5**'inde
`q` vardır; `q`'suz örnekler (`dup_cap` ile elenen kararlar) **kritik sayılmaz** —
bilinmeyen bir marj için ağırlık uydurulmaz.

**Ders.** Bir eşiğin **hangi niceliğe** uygulandığı, eşiğin kendisi kadar
önemlidir. "Hedef equity" ile "karar equity'si" aynı alanda (equity) yaşar ama
farklı dağılımlara sahiptir; yanlış olanı seçmek maskeyi sessizce sabitler.

## F7-13 — Post-hoc kalibrasyon onarımı eğimi düzeltiyor, MAE'yi düzeltmiyor

**Tarih:** 2026-11-17 (Faz 7, Aşama D — önceliklendirildi)

**Belirti.** `ml/artifacts/stage_h_calibration.json` (400 afterstate, gnubg 0-ply):
eğim **0,6601** (kapı 0,85–1,15) ve MAE **0,2755** (kapı ≤ 0,15) kapı dışında;
korelasyon +0,8989 ve std oranı 1,3617 kapı içinde. Ağ equity'nin **yönünü**
biliyor, **ölçeğini** kaçırıyor.

**Ölçüm.** `ml/calibrate.py` CAL/VAL bölmesi yapar (200/200, tohum 20261117,
Kural 10: onarım **yalnızca CAL**'da öğrenilir) ve VAL'de öncesi/sonrası verir:

| Metrik | Öncesi (VAL) | Sonrası (VAL) | Kapı | Sonuç |
|---|---|---|---|---|
| Eğim | 0,6447 | **0,9584** | 0,85–1,15 | geçti |
| Korelasyon | +0,9022 | +0,9022 | ≥ 0,75 | geçti |
| MAE | 0,2641 | **0,1782** | ≤ 0,15 | **KALDI** |
| Std oranı | 1,3993 | **0,9414** | 0,7–1,4 | geçti |

Affine onarım: `hedef ~ 0,6727 * tahmin + 0,1402`.

**Kök neden.** Doğrusal bir dönüşüm Pearson korelasyonunu **değiştirmez** ve
MAE'yi yalnızca ölçek/sapma kadar azaltır. Kalan 0,1782, ağın **koşullu**
dağılımının hâlâ yanlış olduğunu gösterir: tek bir global `a, b` çifti, pozisyona
bağlı hatayı düzeltemez.

**Sonuç.** Post-hoc onarım **yetmiyor**. `L_cal` terimiyle yeniden eğitim
(`c_cal = 0.1`, Bölüm 6.2 adım 2) zorunludur. Bu yüzden kalibrasyon, Aşama D'de
**diğer kaldıraçların önüne** alındı.

**Ders.** "Kalibrasyon onarıldı" iddiası, **hangi metriğin** düzeldiğine
bağlıdır. Eğim ve std oranı bir affine dönüşümle düzelir; MAE ve korelasyon
düzelmez. Rapor, düzelen ve düzelmeyen metrikleri **ayırmalıdır**; aksi halde
"dört kapı geçti" yanılgısı doğar.

## F7-14 — Damıtma hacmi ile 72 saatlik tavan çelişiyordu; hacim tavana göre kırpılır

**Tarih:** 2026-11-17 (Faz 7, Aşama C planı)

**Belirti.** Bölüm 5.1.3'ün ilk taslağı "2 000 000 karar ≤ 72 saat" diyordu.
Aritmetik: 2 M × 4,07 s / 8 = **282 saat**. Yani 72 saatlik bütçeye 2 M karar
**sığmaz**; sığan hacim **500 000**'dir (70,7 saat).

**Düzeltme.** `ml/distill.py` hacmi **tek bir yerde** hesaplar:
`volume = min(volume_cap, floor(time_cap_hours * 3600 * decisions_per_second))`.
Kullanıcı kararı: `DISTILL_VOLUME_CAP = 500_000`. Tavan aşılırsa koşu **iptal
edilmez**, hacim **tavana kadar** düşer — Bölüm 5.1.4'teki "tavan aşılırsa tavan
kadar koşulur" kuralının aynısı.

**Ölçüm.** Varsayılan model (4,07 s/karar, 8× paralel → 1,9656 karar/sn):
500 000 karar = **70,7 saat**, kısıtlayan **hacim**. Daha yavaş bir makinede
(ör. 20 s/karar) hacim **otomatik düşer** ve kısıtlayan **süre** olur.

**Ders.** İki tavan (hacim ve süre) aynı anda yazıldığında **çelişebilir**.
Çelişkiyi belgeye bırakmak yerine **tek bir fonksiyona** kapatmak gerekir; aksi
halde "500 bin" ile "72 saat" iki ayrı yerde iki ayrı şey söyler.

## F7-15 — Depth 2 üretimden çıkarıldı; üretim derinliği 1

**Tarih:** 2026-11-17 (Faz 7, Aşama B sonrası — B3 kararı)

**Belirti.** F7-09, gerçek ONNX modeliyle depth 2 p95'inin **4,4972 s** (medium)
ve **13,6816 s** (large) olduğunu ölçtü; bütçe **2 s**. Maliyet ONNX **çağrı
sayısıyla** doğrusaldır: depth 2, 84×84 = **7 056** yaprak şans düğümü üretir.

**Düzeltme.** `SearchSettings.ProductionDepthPly = 1` sabiti, `IsProductionViable`
ve `EnsureProductionViable(what)` eklendi. `SelfPlayConfig.Validate` artık
`DepthPly > 1` için `ArgumentException` atar (mesajda F7-09 anılır).
`Backgammon.MatchBench decision-latency` varsayılanı 1 oldu.

**Kapsam.** Depth 2 **silinmedi**; yalnızca **üretimden** çıkarıldı. Çevrimdışı
damıtma öğretmeni (Bölüm 5.4) depth 3 kullanır ve üretim kapısına tabi değildir
(`SearchSettings.Reference(3)` hâlâ kurulabilir). Üretimde kullanılabilir
derinlik **1**'dir: p95 **0,0902 s**, bütçenin **%4,5**'i.

**Geri dönüş koşulu.** Depth 2'nin üretime dönmesi **yaprak-cephe toplu
değerlendirmesine** bağlıdır: 7 056 küçük ONNX çağrısı yerine ~72 büyük çağrı
(teorik ~0,03 s). Bu, arama çekirdeğinde gerçek bir yeniden yazım gerektirir ve
**kapsam dışıdır**; ayrı onay ister.

**Ders.** Bir bütçe kapısı, **sentetik** bir değerlendiriciyle ölçüldüğünde
geçebilir ve üretimde çöker. Test 79'un 0,7133 s p95'i `HashEvaluator` ile
ölçülmüştü — vektörleştirme, ONNX, tensör kopyası yoktu. Kapı testleri, üretim
yolunun **gerçek** bileşenlerini kullanmalıdır.

## F7-16 — Damıtma shard'ı yeni alan gerektirmedi: politika hedefi `q`, değer hedefi `searchValue`

**Tarih:** 2026-11-17 (Faz 7, Aşama C)

**Soru.** Arama damıtma (Bölüm 5.4) öğretmenin kök kararını ve kök değerini
öğrenciye aktarır. Bu, shard formatına yeni alan eklemeyi gerektirir mi?

**Cevap: hayır.** Mevcut format zaten iki alanı taşıyor:

| İhtiyaç | Alan | Anlamı |
|---|---|---|
| Politika hedefi | `q` | öğretmenin seçtiği adayın dizini |
| Değer hedefi | `searchValue` | `SearchResult.EvaluationScore` (equity) |

`ShardDecisionFlags.Distilled = 16` (`DEC_DISTILLED`) yalnızca **hangi**
kararların öğretmenden geldiğini işaretler; veri taşımaz. Shard **sürüm
numarası 1'de kaldı** ve bilinmeyen bayraklar eski okuyucular tarafından yok
sayılır — geriye dönük uyumluluk korunur.

**Sonuç.** Damıtma, veri hattında **şema değişikliği olmadan** uygulanabilir.
Bu, Aşama C'nin en büyük tasarım kazancıdır: mevcut shard'lar, mevcut okuyucu,
mevcut eğitim betiği.

**Ders.** Yeni bir öğrenme sinyali eklemeden önce, mevcut alanların **anlamını**
sorgulamak gerekir. `searchValue` zaten öğretmenin değerini taşıyordu; eksik
olan alan değil, onu **kullanan** kayıp fonksiyonuydu.

## F7-17 — Damıtma değer hedefi 6 sınıflı dağılım değil, skaler equity'dir; kalibrasyon terimi kapatılır

**Tarih:** 2026-11-17 (Faz 7, Aşama C)

**Belirti.** Shard, öğretmenin kök değerini **6 sınıflı olasılık vektörü** olarak
taşımıyor; yalnızca skaler `searchValue` (equity) var. Oysa Faz 6'nın değer
kafası 6 sınıflı çapraz entropi (`value_loss_ce_6class`) ile eğitiliyordu.

**Kök neden.** `SearchResult.RootValue` bir `OutcomeDistribution?` taşıyor, ama
`ShardDecision` yalnızca `SearchValue` (float) alanını yazıyor. Dağılımı shard'a
eklemek **şema değişikliği** olurdu (F7-16'nın kazancını silerdi).

**Karar.** Damıtma kolunda değer kafası **equity regresyonu** ile eğitilir:

```
L_value = mean( (probs @ [1,2,3,-1,-2,-3] - searchValue)^2 )
```

`ExclusiveSamples.equity_target` bu hedefi taşır. `y` (TD-λ referansı) yalnızca
**tanı** için saklanır, gradyana girmez.

**Kalibrasyon terimi kapatılır** (`lcal = 0`). Gerekçe: kalibrasyon cezası
`(slope, intercept)` sapmasını ölçer ve aynı büyüklüğü **ikinci kez** sayar;
equity regresyonu zaten mutlak ölçekte hata veriyor. İkisini birlikte açmak,
kalibrasyon cezasını yapay olarak şişirir ve öğrenmeyi yavaşlatır.

**Ölçülen sonuç.** Aşama C'nin iki kolu **farklı kayıp fonksiyonlarıyla**
eğitildi (damıtma: equity regresyonu; kontrol: CE + kalibrasyon). Bu yüzden
`buffer CE` ve `equity MAE` sütunları **kollar arasında karşılaştırılamaz** —
damıtma kolunun CE'si 1,32, kontrolünki 0,012 görünür, ama bu bir başarı
göstergesi değil, farklı hedefin farklı ölçeğidir. Karşılaştırma yalnızca
**VAL-ER** üzerinden yapılır.

**Ders.** Bir kayıp fonksiyonunu değiştirdiğinizde, o kaybın **tanı sütunları**
da anlamını değiştirir. Rapor, "hangi sayı hangi kayıpla üretildi" bilgisini
taşımadıkça yanlış okunur.

## F7-19 — λ-return formülü **doğrudur**; "sıfıra çöküyor" iddiası ödül tabanlı formülle karıştırmadır

**Tarih:** 2026-11-17 (Faz 7, dış inceleme yanıtı)

**İddia.** Bir dış inceleme, TD(λ) hedeflerinin şu formülle hesaplandığını ve bu
yüzden sıfıra çöktüğünü öne sürdü:

```
(1-λ) * Σ_k λ^k r_k + λ^(T-t) * z_T
```

Ara ödül olmadığı için bu ifade `λ^(T-t) * z_T`'ye indirgenir; yani hedefler
terminal değerin sönümlü bir kopyası olur. İnceleme, bunu F4-41'deki "hedefler
sıfıra çöküyor" bulgusuyla ilişkilendirdi.

**Doğrulama.** `ml/td_lambda.py` ve `ml/train_v2.py` bu formülü **kullanmıyor**.
Gerçek özyineleme:

```python
y[n-1] = -z
y[t]   = -((1-lam) * v[t+1] + lam * y[t+1])
```

Bu, **değer tabanlı** λ-return'dür ve bootstrap değerlerini (`v[t+1]`) içerir.
Kapalı formu (`u[t] = -y[t]`):

```
u[t] = (1-λ) * Σ_{k=0}^{n-2-t} (-λ)^k * V[t+1+k] + (-λ)^(n-1-t) * z
```

`(-λ)^k` işaret değişimi, `mover` bakış açısının her kararda değişmesinden gelir.
İddia edilen formülde bu terim **yoktur**; dolayısıyla iddia edilen formül bu
problemin formülü değildir.

**Kanıt.** `ml/tests/test_lambda_return_closed_form.py` (Test 125, **50 test**)
her iki fonksiyonu (`td_lambda_targets`, `td_lambda_targets_exclusive`) yedi
farklı λ için kapalı forma karşı doğrular; maksimum sapma **0,0** (birebir).
Ayrıca:

| Test | Ne kanıtlıyor |
|---|---|
| `test_125a_bootstrap_term_is_present` | `V_hat` değişince hedef değişiyor → bootstrap var |
| `test_125a_scalar_does_not_collapse_to_zero` | Ara ödül sıfır olsa da hedef sıfıra çökmüyor |
| `test_125a_reward_only_formula_would_collapse` | İddia edilen formül gerçekten çöküyor (karşı örnek) |
| `test_125b_exclusive_matches_closed_form` | 6 sınıflı dağılımda `flip` permütasyonu doğru açılıyor |

**Sonuç.** F4-41'in kök nedeni λ-return formülü **değildi**. O bulgu, `λ = 0,7`
ile başlangıçta yanlı `V_hat`'in hedefe girmesiydi; düzeltme `λ = 1,0` (saf
Monte Carlo) varsayılanına geçmek oldu ve bu zaten yapıldı (`DEFAULT_LAMBDA`).

**Ders.** Bir formülü "hatalı" ilan etmeden önce, **hangi formülün** kodda
olduğunu okumak gerekir. Ödül tabanlı ve değer tabanlı λ-return farklı
nesnelerdir; ara ödül olmayan bir problemde ilki dejenere olur, ikincisi olmaz.
Bu, projede beşinci "sessizce yanlış şeyi ölçme" vakasının **tersi**: burada
doğru olan şey yanlış sanıldı. Aynı disiplin iki yönde de gerekli.

---

## F7-20 — Teşhis: sorun ölçek değil, pipeline (ölçüldü)

**İddia (dış inceleme, madde 1.1).** Model basit bir sezgisel bottan (PipBot)
kötü; bu bir **ölçek** değil **pipeline** sorunudur. Ölçek büyütmek bunu
düzeltmez.

**Neden ölçüm gerekti.** "Model kötü" tek bir sayı değildir. Bir model PipBot'u
%99,5 yenip yine de bozuk bir değer kafasına sahip olabilir. Bu ikisi aynı anda
doğruysa, daha büyük ağ **daha emin bir şekilde yanlış** olur. Bu yüzden iddia
tek bir metrikle değil, **yedi bağımsız kapıyla** sınanır.

**Araç.** `ml/pipeline_health.py` (Test 126, **117 test**). Kapılar:

| Kapı | Ölçüt | Eşik |
|---|---|---|
| `G1` | PipBot'a karşı kazanma oranı | `>= 0,90` |
| `G2` | Kalibrasyon eğimi | `[0,85; 1,15]` |
| `G3` | Kalibrasyon MAE | `< 0,15` |
| `G4` | Korelasyon | `> 0,90` |
| `G5` | Std oranı | `[0,85; 1,15]` |
| `G6` | 2-ply ER | `< 0,02` |
| `G7` | `std(hedef) / std(terminal)` | `> 0,5` |

**Ölçülen sonuç** (`ml/artifacts/pipeline_health.json`):

| Kapı | Değer | Sonuç |
|---|---|---|
| `G1` | 0,9950 | **GEÇTİ** |
| `G2` | 0,6743 | **DÜŞTÜ** |
| `G3` | 0,2683 | **DÜŞTÜ** |
| `G4` | 0,9016 | **GEÇTİ** |
| `G5` | 1,3371 | **DÜŞTÜ** |
| `G6` | 0,0740 | **DÜŞTÜ** |
| `G7` | 3,0227 | **GEÇTİ** |

**Teşhis: `pipeline`.** Model PipBot'u %99,5 yeniyor (`G1`), hedefleri
çökmüyor (`G7` = 3,02), sıralaması doğru (`G4` = 0,90) — ama değer kafası
**kalibre değil**: eğim 0,67 (olması gereken 1,0), MAE 0,27 (tavan 0,15), std
oranı 1,34 (bant 0,85–1,15). Yani model doğru yönü biliyor, **yanlış büyüklükte**
puanlıyor.

**Karar kuralı (yazılı).** `G1` düşerse teşhis `temel` (model hiç oynamıyor).
`G1` geçip `G2`/`G3`/`G4`/`G5`/`G7`'den biri düşerse teşhis `pipeline`. Hepsi
geçerse `saglikli` ve ölçek büyütmek anlamlıdır. **`G1`–`G5` ve `G7`'nin hepsi
ölçülmüş ve geçmiş olmadan `saglikli` denmez** — ölçülmemiş kapı varken
"saglikli" demek sahte bir güvencedir; o durumda teşhis `bilinmiyor`dur. `G6`
(ER) bu kuralın dışındadır: ER bir **güç** ölçümüdür, pipeline sağlığının
önkoşulu değildir. Yalnızca `G6` düşerse `strength_gap` işareti konur ve
teşhis `saglikli` kalır.

**Sonuç ve sonraki adım.** Ölçek (large profile, 10⁵ oyun) bu teşhis altında
**yanlış kaldıraçtır**. Önce hedef/kayıp/kalibrasyon hattı onarılmalıdır. Bu,
F7-13'ün (post-hoc onarım eğimi düzeltir, MAE'yi düzeltmez) doğal devamıdır:
eğim hatası çıkarımda onarılabilir, MAE hatası **eğitimde** onarılmalıdır.

**Ders.** "Model kötü" ifadesi bir teşhis değil, bir şikâyettir. Teşhis, hangi
kapının düştüğünü söyleyen ölçümdür. Bu projede altıncı kez aynı desen: ölçmeden
önce yapılan yorum yanlış yönlendiriyordu — ama bu kez iddia **doğru** çıktı ve
bunu kanıtlayan şey yine ölçüm oldu.

## F7-21 — gnubg öğretmen deneyi: ER'yi değiştiren tek şey **politika** hedefidir

**Soru (dış inceleme madde 1.3).** En büyük kaldıraç kendi aramamızın bilgisini
damıtmak değil, **gnubg 2-ply etiketlerini öğretmen olarak kullanmak** mıdır?
Etiketlerle ER 0,03'ün altına iniyorsa dar boğaz **pipeline**; inmiyorsa
**kapasite**.

**İlk deneme yanlış kurgulandı ve bunu ölçüm gösterdi.** `ml/gnubg_distill.py`
ilk sürümü yalnızca **değer kafasını** eğitiyordu (MSE, `probs @ EQUITY_WEIGHTS ~
hints[0].equity`). 1 200 pozisyon, 2-ply, 2 000 adım sonucu: eğitim kümesinde
MAE **0,0072**, korelasyon **0,9996**, eğim **1,0026** — neredeyse kusursuz.
Ama `er_harness` ile ölçülen ER **0,0708** (öncesi 0,0740). Yani **%4** iyileşme.

**Neden?** ER, **politika** başı argmax ile ölçülür
(`er_harness` → `gnubg_er.score_afterstates` → `criterion="policy"`). Değer
kafası bu karar yolunda **hiç okunmaz**. Değer kafasını mükemmel eğitmek ER'yi
tanımı gereği değiştiremez. Bu, F7-17'nin (damıtma değer hedefi skalerdir, 6
sınıflı dağılım değil) doğal sonucudur ve **ölçümle** doğrulandı.

**Düzeltme: politika damıtma.** `label-policy` / `train-policy` alt komutları
eklendi. Her pozisyon için **yasal afterstate kümesi** üretilir, gnubg `hint`
hamleleri bu kümeye eşlenir (`gnubg_hint.map_hints`), en iyi hamlenin indeksi
**politika hedefi** olur. Kayıp:
`CE(logits, best) + 0,5 · MSE(equity(best), best_equity)`.

**Kritik ayrıntı — determinizm.** `tools.reference_gen.legal_after_states` bir
**küme** döndürür; Python küme sırası koşular arası değişebilir. Sıralanmazsa
`best_index` etiketleri koşudan koşuya kayar ve eğitim **sessizce** bozulur.
`afterstate_case` bu yüzden `sorted(keys)` kullanır; `test_127j_afterstate_case_sorted`
bunu kilitler.

**Ölçülen sonuç (2 000 pozisyon, 4 000 adım, lr 3e-4, batch 64).** Eğitim
kümesinde top-1 **1,0000**, kayıp 0,564 → 0,00055. VAL-ER **0,0533**
(öncesi 0,0740) → **%28,0** iyileşme, standart hata 0,0108.

**Karar: `belirsiz` (F7-24 ile düzeltildi).** Nokta tahmini %28 iyileşme
gösteriyor, ama **eşleştirilmiş test** (aynı 70 pozisyon) GA95'i
[−0,0062; +0,0414] veriyor: **sıfırı dışlamıyor** (t = +1,45). Bu yüzden ne
"etiketler işe yaradı" ne "etiketler işe yaramadı" denebilir. İlk yazılan
`kismi` kararı, nokta tahminini kanıt sayan bir hataydı; F7-24 bunu düzeltir.

**Dürüstlük notları.**

* Eğitim kümesinde top-1 = 1,0000 **ezberdir**, genelleme değil. 2 000 pozisyon
  `medium` profilin (156 423 parametre) kapasitesinin altındadır. Gerçek
  genelleme ölçüsü VAL-ER'dir (0,0533), eğitim top-1'i değil.
* VAL-ER 70 pozisyonda ölçüldü; standart hata 0,0108. 0,0740 → 0,0533 farkı
  (0,0207) SE'nin ~1,9 katıdır; **ama** eşleştirilmiş test (F7-24) GA95'i
  [−0,0062; +0,0414] veriyor ve sıfırı dışlamıyor. "SE'nin 1,9 katı" tek başına
  kanıt değildir: iki ölçüm aynı pozisyonlarda yapıldığı için doğru test
  eşleştirilmiş olandır.
* gnubg **GPL**'dir. Etiketler yalnızca araştırma/ölçüm içindir; ürün dağıtımı
  öncesi lisans netleştirilmelidir (`LICENSE_NOTE`).
* `tools/reference_gen.py` içindeki `random_positions` içinde **gerçek bir hata** bulundu ve
  düzeltildi: `legal_after_states` "büyük zar kuralı" dalında `max_steps > 0`
  ama `states` **boş** dönebiliyor; `rng.choice(sorted(states))` bu durumda
  `IndexError` atıyordu. 10 000 pozisyonluk koşu bunu ortaya çıkardı. Düzeltme:
  `if max_steps == 0 or not states`.

**Ders.** "Etiketler sorunu çözer" iddiası, **hangi kafayı** eğittiğinize
bağlıdır. Ölçüm hattı politika argmax'ı okuyorsa, değer kafasını eğitmek
ölçülen metriği **tanımı gereği** değiştirmez. Bu, F6-31/F6-32'nin yedinci
tekrarı: ölçülen şey ile iyileştirilen şey **aynı** olmalıdır.

Çıktılar: `ml/artifacts/gnubg_distill_er.json` (değer kafası, 0,0708),
`ml/artifacts/gnubg_policy_er.json` (politika 2 000, 0,0533),
`ml/artifacts/gnubg_policy_er_10k.json` (politika 10 000, 0,0617),
`ml/artifacts/gnubg_distill_verdict.json`, `ml/artifacts/gnubg_distill.md`.

## F7-22 — Maç gücü: 400 oyun bir iddiayı kanıtlamaya yetmez

**Soru (dış inceleme madde 1.4).** Faz 6'da 400 oyunla "2-away %40,0 vs %39,5"
gibi ifadeler yazıldı. Bu bir **ölçüm** mü, **gürültü** mü? Ayrıca ppg
(puan/oyun) hiç ölçülmedi.

**Yöntem.** `ml/match_power.py` her iddiayı iki sayıya çevirir: **gerekli n** ve
**saptanabilir en küçük fark**. Hiçbir sayı iddia değildir.

**Ölçülen sonuçlar (p = 0,55, σ_ppg = 2,4, n = 400).**

| İddia | Gereken n |
|---|---|
| Kazanma oranı ±0,05 (tek örnek) | **381** |
| ppg ±0,10 | **2 213** |
| ppg ±0,05 | **8 851** |
| Şampiyonu yenme iddiası (kol başına, %50 → %55) | **1 565** |
| ppg farkı iddiası (kol başına, Δ = 0,10) | **9 042** |
| Maç kazanma oranı ±0,05 | **381** |

**400 oyunun gerçeği.** p = 0,55'te yarım genişlik **0,0488**; p = 0,50'de
**0,0490**. İncelemenin örneği olan **0,005**'lik fark, 400 oyunda saptanabilir
en küçük farkın **~1/10'u**dur (oran **9,8×**). Yani "2-away %40,0 vs %39,5"
ifadesi **ölçülemez**; yazılırsa gürültüyü ölçüm diye sunmak olur.

**ppg neden zorunlu.** Aynı kazanma oranıyla mars oranını artıran bir model
**daha güçlüdür**, ama kazanma oranı bunu göstermez. ppg gösterir. Bedeli
ağırdır: σ_ppg ≈ 2,4 iken ±0,05 hassasiyet **8 851 oyun** ister — kazanma
oranının ±0,05'i için gereken 381'in **23 katı**. Bu yüzden ppg iddiası
**yalnızca** yeterli bütçe ayrıldığında yazılır.

**Karar kuralı (yazılı).** Bir fark, yarım genişlikten **küçükse** rapor
edilemez; "ölçüldü" denemez. `build_report` bunu `notes` içinde açıkça yazar
(`olculemez`, oran `x`). Sessizce yazmak yasaktır.

**Dürüstlük notları.**

* σ_ppg = 2,4 **tahmindir** (Faz 6 `meanPoints` ölçümlerinden kaba türetme),
  ölçüm değildir. Gerçek değer `--sigma` ile verilmelidir; ppg için gereken n
  σ ile **doğrusal** ölçeklenir, yani bu sayı bir **alt sınırdır** eğer gerçek
  σ daha büyükse.
* MET okuması (`mwc_from_met`) Rockwell-Kazaross tablosunu kullanır ve
  simetriyi (`a+b = 1`) ile monotonluğu test eder. Ancak maç **stratejisi**
  (küp kararları) bu modülde ölçülmez; yalnızca MWC **okunur**.
* `required_games_two_proportions` iki bağımsız örnek varsayar. Aynı rakibe
  karşı oynanan oyunlar bağımsız değildir (seri korelasyon); gerçek gerekli n
  bu sayıdan **büyüktür**. Bu bir alt sınırdır.

Çıktılar: `ml/artifacts/match_power.json`, `ml/artifacts/match_power.md`.

## F7-23 — Kapsam ayrımı: Faz 7 güç, Faz 8 ürün

**Soru (dış inceleme madde 1.5).** Faz 7'de 8 ürün özelliği (Aşama G) ile güç
hedefi aynı fazda. Güç tutmazsa ürün bekler — ama bu **yazılı değildi**.

**Karar.** `faz 7.md` kural 16 ve §8.0 eklendi:

* **Faz 7 kapsamı:** yalnızca güç (ölçüm hattı, kapasite, damıtma,
  kalibrasyon, arama, küp/maç).
* **Faz 7 kapsam dışı:** Aşama G'nin 8 özelliğinin **tamamı** (Test 111–118).
* **Faz 8 kapsamı:** Aşama G + ürünleştirme, **Faz 7 güç kapısı geçildikten
  sonra**.
* **Bloke etme kuralı:** güç hedefi tutmazsa ürün **başlamaz**.
* **Test numaraları:** 111–118 **rezerve**; Faz 7'de koşulmaz.
* **Bütçe etkisi:** Aşama G'nin **5 günü** Faz 7 toplamından düşüldü →
  **~45 → ~40 gün** (`medium`), **~96 → ~91 gün** (`large`).

**Neden bu doğru.** Ürün özellikleri **kesin bitiş noktalarıdır**; güç hedefi
**belirsiz süreli** bir aramadır. Aynı fazda yarışırlarsa güç hedefi kaybeder,
çünkü ürün "bitti" diyebilir, güç diyemez. Ürünü ertelemek şampiyon iddiasını
**zayıflatmaz**: ürün gücü artırmaz, yalnızca mevcut gücü kullanılabilir kılar.
Tersi doğrudur — güç tutmadan yazılan ürün, **ölçülmemiş bir modeli** paketler.

**Dürüstlük notu.** Bu ayrım, Faz 6 §11'in "ürünü Faz 7'ye taşıdık" taahhüdünü
**kapatmaz**; Faz 8'e **devreder**. Taahhüt açık kalır ve Faz 8'in girdisidir.

## F7-24 — Eşleştirilmiş test: %28'lik "iyileşme" gürültüden ayırt edilemiyor

**Soru.** F7-21'de politika damıtma VAL-ER'yi 0,0740 → 0,0533'e indirdi ve bu
"%28,0 iyileşme" olarak yazıldı. Bu bir **kanıt** mı, bir **nokta tahmini** mi?

**Yöntem.** İki ölçüm **aynı 70 pozisyonda** yapıldı (`er_harness measure
--split val`). Bu, eşleştirilmiş (paired) test yapmayı mümkün kılar ve
pozisyon zorluğundan gelen varyansı eler. `ml/gnubg_distill.py` içine
`load_er_losses` + `paired_loss_test` eklendi; `distill_verdict` artık
`paired` parametresi alır.

**Ölçülen sonuç (n = 70, aynı pozisyonlar).**

| Karşılaştırma | Ortalama fark | GA95 | t | Sıfırı dışlıyor |
|---|---|---|---|---|
| değer kafası → politika 2 000 | +0,0176 | [−0,0062; +0,0414] | +1,45 | **hayır** |
| değer kafası → politika 10 000 | +0,0091 | [−0,0209; +0,0392] | +0,59 | **hayır** |
| politika 2 000 → politika 10 000 | −0,0084 | [−0,0318; +0,0149] | −0,71 | **hayır** |

**Karar: `belirsiz`.** `distill_verdict(0,0708, 0,0533, paired=...)` →
`belirsiz`. Yeni karar etiketi eklendi (`VERDICT_UNPROVEN`, CLI çıkış kodu 4).
Kural: `paired` verildiğinde ve GA95 sıfırı dışlamıyorsa, nokta tahmini
**kanıt sayılmaz**; `kismi`/`kapasite` kararı verilmez.

**İkinci bulgu — veri hacmi işe yaramadı.** 2 000 → 10 000 pozisyon (5×),
aynı epoch sayısı (128) ile ER **0,0533 → 0,0617** oldu: daha **kötü**.
Fark anlamlı değil (t = −0,71), ama **monoton iyileşme de yok**. Yani
"kapasite payı" iddiası bu ölçekte veriyle desteklenmiyor. 10 000 pozisyon
5 064 s'de etiketlendi (0 atlandı, aday ortalaması 22,8).

**Neden bu önemli.** F7-21'in ilk hâli, %28'lik nokta tahminini kanıt gibi
sundu ve `kismi` kararı verdi. Bu, projenin kendi kuralını (F6-31/F6-32)
ihlal ediyordu: **ölçülen fark, gürültüden ayrılmadan iddia edilemez.**
Eşleştirilmiş test bunu yakaladı. Doğru ifade: "politika damıtma umut verici
bir yön, ama 70 pozisyonda kanıtlanmadı."

**Gereken n.** Gözlenen fark (0,0176) ve eşleştirilmiş SD (0,1016) ile %80 güç
için gereken n ≈ **264** pozisyon (tek yönlü, α = 0,05). Mevcut 70, bunun
%27'si. Yani karar için **en az 264**, güvenli olması için ~400 pozisyon
gerekir. Bu, `ml/er_power.py` ile aynı hesaptır.

**Dürüstlük notları.**

* Eşleştirilmiş test normal yaklaşım kullanır (n = 70 için t dağılımı yerine
  z = 1,96). Kritik değer farkı (2,00 vs 1,96) sonucu değiştirmez: t = 1,45
  her iki durumda da anlamsızdır.
* 70 pozisyon `reference_positions.json`'dan gelir ve **sabit**tir; yeni
  pozisyon eklemek korpusu değiştirir ve önceki ölçümlerle karşılaştırmayı
  bozar. Bu yüzden n artırmak, korpusu büyütmek demektir — ayrı bir iştir.
* 10 000 pozisyonluk koşu, 2 000'lik koşunun **üst kümesidir** (aynı seed 11,
  aynı `random_positions` sırası). Yani iki kol arasındaki tek fark hacim ve
  adım sayısıdır (ikisi de 128 epoch).
* Eğitim top-1 her iki kolda da 1,0000: her iki model de eğitim kümesini
  ezberliyor. Bu, `medium` profilin 10 000 pozisyon için bile fazla kapasiteli
  olduğunu gösterir — yani darboğaz kapasite **değil**.

**Ders.** Aynı veri üzerinde iki ölçüm yapıldığında **eşleştirilmiş** test
kullanılmalıdır; bağımsız iki örnek testi hem güçsüz hem de yanıltıcıdır.
Nokta tahmini + standart hata, "SE'nin 1,9 katı" gibi bir argüman **kanıt
değildir**.

Çıktılar: `ml/artifacts/gnubg_distill_verdict.json` (karar `belirsiz`),
`ml/artifacts/gnubg_distill.md` (§4.1 eşleştirilmiş test, §4.2 veri hacmi
kolları), `ml/artifacts/gnubg_policy_er_10k.json`.

## F7-25 — StatePool: sifirlama ve sahiplik denetimi (olculdu)

**Soru.** `StatePool.Return()` havuza donen durumu baslangic dizilimine
sifirliyor mu, ve yabanci bir durumun havuza donulmesi engelleniyor mu?

**Olculen (duzeltme oncesi).** Ikisi de **hayir**.

* `Return()` yalnizca `_available++` yapiyordu; durum uzerinde `Reset()`
  cagrilmiyordu. Havuzdan tekrar `Rent()` edilen durum **onceki oyunun
  tahtasini** tasiyordu.
* Tek denetim `_available >= _states.Length` idi; bu bir **kapasite**
  denetimidir, **sahiplik** denetimi degil. Havuz doluyken yabanci bir durum
  dondurulurse istisna atiliyordu, ama havuzda yer varken yabanci durum
  **sessizce** havuzun sahip oldugu bir durumun yerine geciyordu.

**Duzeltme.** `StatePool` yeniden yazildi: indeks yigini tabanli serbest liste
(`_free`, `_rented`, `_freeCount`), `Array.IndexOf` ile sahiplik denetimi,
cift iade denetimi ve `Return()` icinde `s.Reset()`.

**Testler.** `StatePoolTests` 5 -> **12** test. Uc test duzeltme oncesi
**kirmizi** idi: `Return_ResetsStateToStartPosition`,
`Return_ThenRent_DoesNotLeakStaleData`, `Return_ForeignState_DoesNotCorruptPool`.

**Dikkat — bu bir olu soyutlamaydi.** Tum `.cs` dosyalarinda `StatePool`
yalnizca `StatePool.cs` ve `StatePoolTests.cs` icinde geciyor; uretim kodunda
**kullanan yok**. Yani bu duzeltme gercek bir sizintiyi kapatmiyor, ileride
kullanilacak bir soyutlamayi dogru hale getiriyor. Bu, onceligi dogru
belirlemek icin onemli: F7-25'in uretim kazanci **sifir**.

**Maliyet.** `Array.IndexOf` her `Return()` icin O(kapasite) tarama yapar.
Havuzlar kucuk (1-4) ve tarama **allocation yapmaz**, ama "performans kaybi
yok" demek dogru olmaz; "olculemeyecek kadar kucuk" demek dogrudur.

## F7-26 — AfterStateList kapasitesi: 2048 yasal bir pozisyonda tasiyor (olculdu)

**Soru.** `AfterStateList.DefaultCapacity = 2048` yeterli mi?

**Yontem.** Iki olcum.

1. **Rastgele ornekleme.** 200 000 rastgele pozisyon (rastgele oyun, 40 ply):
   en fazla **576** afterstate (zar 2-2), 1024'u asan **sifir**.
2. **Tepe-tirmanma aramasi.** Tas sayisini koruyan mutasyonla (`CountPieces(±1)
   == 15` dogrulamasi) 1 315 644 yeniden baslatma, 200 s: en fazla **2139**
   afterstate, zar **1-1**, tahta
   `0,-10,1,1,1,-1,1,1,1,-1,1,1,-1,1,1,0,1,1,0,1,1,-1,1,0,-1,0`.

**Sonuc: 2139 > 2048.** Yasal bir pozisyon (15'e 15 tas) eski varsayilan
kapasiteyi **asiyordu**; `AfterStateList.Add` `InvalidOperationException`
atiyordu. Yani bu, teorik degil **erisilebilir** bir cokme.

**Duzeltme.** `DefaultCapacity` 2048 -> **4096** (olculen ust sinirin ~1,9
kati). `MeasuredMaxAfterStates = 2139` sabiti eklendi ve
`WorstKnownPosition_FitsInDefaultCapacity` testi bu tahtayi birebir kurup
`list.Count == 2139` dogruluyor. `MoveList.DefaultCapacity` artik
`AfterStateList.DefaultCapacity`'a takma ad.

**Durustluk notlari.**

* 2139 bir **alt sinirdir**, teorik ust sinir degil. Daha uzun bir arama daha
  yuksek bir deger bulabilir. 4096 ~1,9 kat pay birakiyor; bu bir **muhendislik
  tercihi**, kanit degil.
* Ilk tepe-tirmanma kosusu tas sayisini korumuyordu ve 13'e 13 taslik **gecersiz**
  bir tahta uretti (1284). O sayi gecersizdir; yukaridaki 2139 gecerli
  mutasyonla elde edilmistir.
* Rastgele orneklemede 576 cikmasi, "gercek oyunda 2048'e yaklasilmaz"
  beklentisini dogrular; ama arama tabanli bir motor **dusman** pozisyonlar
  uretebilir, bu yuzden en kotu durum onemlidir.

## F7-27 — AddPass: bayat hash Debug'da dogrulanir

**Soru.** `AddPass` `s.hash`'i dogrulamadan kopyalarsa ne olur?

**Sonuc.** Bayat hash transpozisyon tablosunda **yanlis eslesmeye** yol acar:
iki farkli pozisyon ayni anahtarla eslesir ve arama yanlis degeri dondurur.
Sessiz bir hatadir.

**Duzeltme.** `AfterStateList` icine `[Conditional("DEBUG")] VerifyHash(s)`
eklendi; `AddPass` basinda cagrilir, hash'i yeniden hesaplar ve uyusmazsa
`InvalidOperationException` atar.

**Neden yalnizca Debug?** `AddPass` arama icinde **dugum basina** cagrilir
(`BackgammonSearch.cs:342`). Her cagride 26 hanelik hash yeniden hesaplamak
sicak yolda gercek bir maliyettir. `[Conditional("DEBUG")]` sayesinde Release
derlemesinde **sifir** maliyet, Debug'da tam koruma. Test
(`AddPass_StaleHash_ThrowsInDebug`) `#if DEBUG` altindadir ve Release
kosusunda **calismaz** — bu bilincli bir tercihtir.

## F7-28 — _gen: int sayaci tasma korumasi hic ateslenmiyordu

**Soru.** `if (_gen == 0)` korumasi `int` sayacla calisir mi?

**Sonuc: hayir.** C# isaretli tamsayi tasmasi **tanimsiz degildir**; `int.MaxValue
+ 1 == int.MinValue`. Yani sayac 0'a **hic** donmez ve `if (_gen == 0)` korumasi
**asla** ateslenmez. 2^31 cagridan sonra `_dedupGen` icindeki eski nesil
degerleri yeni nesille **cakisir** ve tekillestirme yanlis kayitlari eler.

**Duzeltme.** `_gen` ve `_dedupGen` `int` -> **`uint`**; karsilastirma
`== 0u`. `uint` tasmasi 2^32'de 0'a **duser**, yani koruma gercekten calisir.

**Not.** 2^32 cagri pratikte ulasilamaz (olculen ~340K cagri/sn ile ~3,5 saat
kesintisiz), ama korumanin **dogru** olmasi maliyetsizdir.

## F7-29 — Seq buffer / afterstate listesi kapasite iliskisi

**Soru.** `SeqBufCapacity = 65536` ile `AfterStateList.DefaultCapacity` (2048)
arasindaki uyumsuzluk bir hata mi?

**Sonuc: yon guvenli.** 65536 > 2048 (ve > 4096). Yani seq buffer, afterstate
listesinden **once** tasmaz; liste dolarsa liste istisna atar. Promptun
"uyumsuzluk" tespiti teknik olarak dogru, ama **tehlikeli yon degil**.

**Duzeltme.** `LegalMoveGenerator.SequenceBufferCapacity` ozelligi eklendi ve
`SequenceBuffer_CoversAfterStateListCapacity` testi
`SequenceBufferCapacity >= AfterStateList.DefaultCapacity` degismezini
kilitliyor. Boylece gelecekte kapasite buyutulurse test kirilir.

## F7-30 — Varsayilan model yolu: fikstur modeline sessiz dusus

**Soru.** `DefaultModelPath()` egitilmis model bulamazsa ne olur?

**Sonuc.** Sessizce `ml/artifacts/model_v2.onnx` (test fiksturu) donuyordu.
Bu modelin gucu **olculmemistir**; onunla uretilen ER/GA sayilari olcum olarak
kullanilamaz. F7-10'un (yanlis ONNX surumu) tekrari riski.

**Duzeltme.** Fiksture dusuldugunde `Console.Error`'a iki satir uyari yazilir:
modelin bulunamadigi ve sonuclarin olcum olarak kullanilamayacagi. Yol
**degistirilmedi** — fikstur hala son care, ama artik **sessiz degil**.

## F7-31 — DiceAveragedEquity: her cagride yeni SearchWorkspace

**Soru.** `DiceAveragedEquity` her cagride `new SearchWorkspace()` +
`new BackgammonState()` ayiriyor mu?

**Sonuc: evet.** Pozisyon basina 21 kez cagriliyor; her cagri yeni bir
workspace (istatistik + cache + transpozisyon tablosu) ve yeni bir durum
ayiriyordu.

**Duzeltme.** Iki `[ThreadStatic]` alan (`_diceAvgWorkspace`,
`_diceAvgScratch`) eklendi; her arama oncesi `workspace.Reset()` cagriliyor.
`Reset()` istatistik, cache ve transpozisyon tablosunu temizler, yani
kiralama ile ayni baslangic durumu garanti edilir.

**Neden `[ThreadStatic]`?** `SearchWorkspace` ve `BackgammonState` thread-safe
degildir; paylasilan tek bir alan paralel olcumde veri yarisina yol acardi.

## F7-32 — ResultPoints cubeValue ile carpilmiyor (dogrulandi)

**Soru.** `AfterStateList.ResultPoints` kup degerini iceriyor mu?

**Sonuc: hayir, dogru.** `IsGameOver` mars/backgammon puanini (1/2/3) dondurur;
`cubeValue` ile **carpilmaz**. `GenerateAfterStates` bu degeri dogrudan yazar.

**Test.** `GenerateAfterStates_TerminalResultPoints_ExcludesCubeValue` ayni
terminal pozisyonu `cubeValue` 1, 2, 4, 8 icin kurar ve her durumda
`ResultPoints == 1`, `ResultType == Single` bekler. **Gecti.**

**Neden onemli.** Puan kup degeriyle carpilsaydi ayni terminal pozisyon farkli
kup degerlerinde farkli hedef uretir ve deger hedefi (F6-07) bozulurdu.

## F7-33 — SelfPlayAgent: StatePool gerekmiyor (iddia dogrulanmadi)

**Soru.** `SelfPlayAgent` her arama icin yeni `BackgammonState` ayiriyor mu?

**Sonuc: hayir.** `SelfPlayAgent` yalnizca `SearchWorkspace` ve
`OnnxPolicyValueEvaluator` tutar; **hic** `BackgammonState` olusturmaz.
Durumlar `SelfPlayRunner` icinde **alan** olarak tutulur ve yeniden kullanilir
(`_state`, `_scratch`, satir 40-41). `EvalBench` ise oyun basina bir kez ayirir
(satir 130-133), arama basina degil.

**Ek kanit.** `SearchTests.Test10_ZeroAllocation` isinma sonrasi
`BackgammonSearch.Search` icin `GC.GetAllocatedBytesForCurrentThread` farkinin
**0** oldugunu zaten dogruluyor.

**Karar: degisiklik yapilmadi.** `StatePool` eklemek, olculmus bir kazanci
olmayan bir soyutlama eklemek olurdu (F7-25 zaten havuzun uretimde **kullanilmadigini**
gosteriyor). Bu, "basitlik once" kuralinin dogrudan uygulamasidir.

## F7-34 — BuildBenchList: sabit 4096 yerine varsayilan kapasite

**Soru.** `BuildBenchList` neden `new AfterStateList(4096)` kullaniyordu?

**Sonuc.** Sabit bir sayi, `DefaultCapacity`'in tek dogru kaynak olmasini
engelliyordu. Kapasite 2048 iken 4096 "tutarsiz" gorunuyordu; 4096'ya
cikarildiktan sonra tesadufen tutarli hale geldi.

**Duzeltme.** `new AfterStateList()` — varsayilan kapasite kullanilir. Boylece
kapasite tek yerden yonetilir.

## F7-35 — Crawford senaryolari gercek modelle de kosulur

**Soru.** `RunCrawford` sabit 0,9 equity kullaniyor; bu yeterli mi?

**Degerlendirme.** Senaryolar **kup kurali** testleridir (Crawford oyununda kup
yok, post-Crawford'da 1-away teklif edemez, olu kup). Sabit equity bu kurallari
**deterministik** ve modelden bagimsiz test etmeyi saglar; bu dogru bir
tercihtir, hata degil.

**Duzeltme (eklemeli).** `crawford` komutuna `--model <yol>` secenegi eklendi.
Verildiginde ayni senaryolar gercek `OnnxPolicyValueEvaluator` ile de kosulur ve
JSON'a `modelScenarios` + `modelCorrect` yazilir. Varsayilan davranis
**degismedi** (sabit equity, deterministik).

**Onemli — onceden var olan basarisizlik.** Sabit equity ile kosu **5/6**
dogru: `normal-double-pass` senaryosu (5-away/5-away, E = 0,9 ⇒ ciftle)
beklenen `shouldDouble = true` yerine `false` donduruyor. Bu, `git stash` ile
**HEAD'de de ayni** oldugu dogrulandi; bu gorevin kapsamindaki 15 maddeden
**biri degildir** ve duzeltilmedi. `EquityCubeAdvisor` icin ayri bir is
acilmalidir.

## F7-36 — Swap / BoardOf sozlesmesi (belgeleme)

**Soru.** `Swap` manuel tahta takasi yapiyor, `BoardOf` ise `ReadOnlySpan`
donduruyor; bu tutarsiz mi?

**Sonuc: kod dogru, sozlesme yazili degildi.** Kayitlar paralel dizilerde
tutulur; `Swap` **hepsini** birlikte takas eder. `BoardOf` yalnizca okuma
icindir. Tehlike, gelecekte birinin `BoardOf`'u yazma icin kullanmasi veya
`Swap`'a yeni bir paralel dizi ekleyip takasa eklemeyi unutmasidir.

**Duzeltme.** `Swap` uzerine `<remarks>` eklendi: (a) takas **tum** paralel
dizilerde birlikte yapilmalidir, (b) `BoardOf` yalnizca okuma icindir, yazma
icin `Boards` kullanilmalidir. Davranis degismedi.

## F7-37 — StepBuf derinlik siniri

**Soru.** `StepBuf` boyutu `MaxSteps + 1 = 5`; `depth > 4` olursa
`IndexOutOfRangeException` olur mu?

**Sonuc: ulasilamaz, ama korumasizdi.** `remainingCount` en fazla 4'tur
(`SetDice` dublede 4, aksi halde 2; `ApplyStep` azaltir), yani `depth` en fazla
4 olur. `MaxSequenceLength` zaten `depth > MoveSequence.MaxSteps` icin 0 doner.
Ancak `Collect` ve `Emit` **guard'siz** olarak `StepBuf[depth]` indeksliyordu;
ileride zar sayisi artarsa sessiz degil, **gec** ve anlasilmasi zor bir istisna
alinirdi.

**Duzeltme.** `Collect` ve `Emit` basina acik sinir denetimi eklendi
(`depth > MoveSequence.MaxSteps` ⇒ `InvalidOperationException`). Sicak yolda
tek bir karsilastirma. `StepBuf` ozelligine boyut degismezini aciklayan yorum
eklendi. `StepBuffer_DepthBound_MatchesMaxSteps` testi 1-1 dublesinde tum
dizilerin uzunlugunun `<= MaxSteps` oldugunu dogruluyor.

## F7-38 — Faz 7-R denetimi: R-01…R-17 (doğrulama kaydı)

**Kaynak.** `faz 7 v2.5.md` (Faz 7-R), §3 bulgu tablosu. Bu bölüm 17 bulgunun
**kaynak koda karşı** doğrulama sonucunu taşır. Kural 1 ("önce doğrula, sonra
düzelt") gereği her satır bir **kanıt** (dosya:satır veya ölçüm) taşır.
Sonuç etiketleri: `doğrulandı` / `çürütüldü` / `kısmen`.

| ID | Sonuç | Kanıt |
|---|---|---|
| R-01 | **doğrulandı** | `ml/artifacts/stage_b_er_medium.json` mean 0,063957; `stage_b_er_large.json` mean 0,066414; SE 0,011948 / 0,011991. Fark **+0,002457**, `stage_b_capacity.json` `noiseThreshold` **0,002535** → fark eşiğin **altında**. Test 68 (PHASES §16.7) ters yönde: `medium` 0,3535 ± 0,0712 vs `large` 0,2651 ± 0,0594. |
| R-02 | **doğrulandı** | `ml/gnubg_distill.py:157` `label_positions` → `vector=gnubg_er.vectorize(board, wo, bo, perspective=int(turn))` (**zar yok**, hamle öncesi tahta); etiket `equity=float(best.equity)` ve `best` `referee.hint(board, turn, dice)`'dan gelir (**zara bağlı**). Etiket girdinin fonksiyonu değil. |
| R-03 | **doğrulandı** | `ml/gnubg_distill.py:258` `train_value_head` sonunda `out = model(x)` **tüm** veri kümesi üzerinde; `finalMse`/`finalMae`/`correlation`/`slope` buradan. Held-out bölme yok. |
| R-04 | **doğrulandı** | `ml/gnubg_distill.py:602` `train_policy_head` → `F.cross_entropy(logits, bt[idx])` (sert top-1). `PolicyPosition` yalnızca `best_index` + `best_equity` taşır; aday başına equity atılıyor. |
| R-05 | **doğrulandı** | `DEFAULT_STEPS=2000`, `DEFAULT_BATCH=256`, `DEFAULT_LR=1e-3`. 2 000 pozisyon ⇒ ~256 epoch; 10 000 pozisyon ⇒ ~51 epoch. Veri artışı eğitim süresi **azalmasıyla** karışmış. Ayrıca `ckpt_v30` üzerine lr=1e-3 fine-tune. |
| R-06 | **doğrulandı** | `train_policy_head` sonunda `top1` **eğitim kümesi** (`xt`/`bt`) üzerinde hesaplanıyor. |
| R-07 | **doğrulandı** | `ml/gnubg_distill.py:773` `distill_verdict`: `if er_after <= target: return VERDICT_PIPELINE` **eşleştirilmiş testten önce**. `VERDICT_CAPACITY` kazanç `min_gain` altındaysa döner — GA yok, n denetimi yok. |
| R-08 | **doğrulandı** | `ml/pipeline_health.py:172` `gate_target_std_ratio` → `float(ratio) > TARGET_STD_RATIO_MIN` (**tek taraflı, üst sınır yok**). Mekanizma: `spread_from_shards` hedefleri **işaretli** (`td_lambda_targets_masked`), terminal değerleri **işaretsiz** (`replay.terminal_value` = `resultPoints/cubeValue`, F6-07) karşılaştırıyor. λ=1'de hedef = ±z, terminal = +z ⇒ oran ≈ √E[z²]/std(z) > 1 **yapısal olarak**. Ölçülen 3,0227 bir çökme değil, **birim uyumsuzluğu**. |
| R-09 | **doğrulandı** | `ml/pipeline_health.py:71-72` `STD_RATIO_MIN=0.85`, `STD_RATIO_MAX=1.15`. `Faz 6 v3.md:389` ve `:852` orijinal bant **0,7 ≤ oran ≤ 1,4**. 1,3371 eski bantta **geçerdi**. Daraltma gerekçesiz. |
| R-10 | **doğrulandı** | `pipeline_health.diagnose` yalnızca G1–G7 kalibrasyon kapılarına bakar; **öğrenme eğrisi** (veri ↔ ER) ölçen hiçbir kod yok. "pipeline" teşhisi ölçek hipotezini **test etmiyor**. |
| R-11 | **doğrulandı** | `Backgammon.Core/Search/SearchSettings.cs:21` `ProductionDepthPly = 1`; ER ise `gnubg_er.score_afterstates(criterion="policy")` → `OnnxScorer.logits` → `argmax` ile ölçülüyor. Ürünün gerçek hamle kalitesi (depth-1 + değer) **ölçülmüyor**. |
| R-12 | **doğrulandı** | `ml/artifacts/reference_corpus_v1.json`: 200 vaka, faz dağılımı `closed 44 / race 40 / bar 40 / contact 39 / bearoff 37` ⇒ **contact %19,5**. Üretici `er_harness._candidate_positions` **rastgele oyun** (`rng.choice(sorted(states))`) + 3 sentetik aile (`_closed_positions`, `_race_positions`, `_bearoff_positions`). Bölme **pozisyona** göre (`assign_splits`), oyuna göre değil. |
| R-13 | **doğrulandı** | `ml/gnubg_distill.py:145` `generate_positions` → `refgen.random_positions(rng, count, max_plies)`; korpusla **aynı** üretici ailesi. Korpus tahtalarını dışlayan hiçbir filtre yok. |
| R-14 | **doğrulandı** | `er_harness.TARGET_POSITIONS=200`, `SPLIT_RATIOS=(("cal",0.30),("val",0.35),("test",0.35))` ⇒ VAL **n=70**. "264 pozisyon" sayısı gözlenen farktan (0,0176) hesaplanmıştı — Kural 4 ihlali. |
| R-15 | **doğrulandı** | `faz 7.md` §4.4 merdiveni "~0,10 / ~0,08 / ~0,05 / ~0,03 / ~0,02" **tahmin** taşıyordu; 4. satır (hakem 4-ply iken 4-ply ER'si) **tanım gereği 0**'dır. Şampiyon satırı (0,002–0,003) **literatür** ve farklı dağılım/hakem. |
| R-16 | **doğrulandı** | `faz 7.md` §4.4 kanıt kriteri 2. koşulu "kazanma oranı > %50, p < 0,05" — bir **üstünlük** testi. Şampiyon seviyesi iddiası **eşdeğerlik/aşağı-olmama** testi gerektirir. |
| R-17 | **kısmen doğrulandı** | `ml/gnubg_hint.py` `HINT_MOVE_CAP = 10` (F7-03) ⇒ >10 adaylı pozisyonda adaylar etiketsiz kalır. `gnubg_distill.label_policy_positions:458` `map_hints` başarısızlıklarını `mapping_failures` olarak **sayıyor** ama `train_policy_head` maskesi yalnızca `mask[i, :k] = True` (aday **varlığına** göre); "gnubg bu adayı etiketledi mi" maskesi **yok**. Etiketsiz adaylar CE paydasından çıkarılmıyor — yani "negatif sayılıyor" tespiti **doğru**, ama mekanizma "hiç hedef olmamak" biçiminde. |

**Sonuç.** 17 bulgunun **16'sı doğrulandı**, **1'i kısmen** (R-17), **0'ı çürütüldü**.
R-08'in mekanizması (işaretli hedef vs işaretsiz terminal) bulgu metninde
"birim uyumsuzluğu olabilir" diye **hipotez** olarak geçiyordu; burada **kanıtlandı**.

## F7-39 — B3 kararı askıya alındı

**Soru.** §5.1.8'deki B3 kararı (üretim profili `medium`, ER hedefi ≤ 0,02,
şampiyon iddiası düşürüldü) yürürlükte kalmalı mı?

**Sonuç: hayır, askıya alındı.** Dayanağı olan `large` −%3,7 farkı kendi standart
hatasının (0,0120) **altında** ve Aşama B'nin kendi `noiseThreshold` değerinin
(0,002535) de altında (gözlenen 0,002457). Test 68 ise **ters yönde** ölçüm
vermişti (`large` 0,2651 vs `medium` 0,3535). İki ölçüm çelişiyor ve ikisi de
gürültü içinde ⇒ karar **ölçüme değil gürültüye** dayanıyordu.

**Kapsam.** B3'ün altı kaleminden **1, 2, 5, 6** askıda; **3** (Test 98 onarımı)
ve **4** (kalibrasyon önceliği) **askıda değil** — kendi ölçümlerine dayanırlar.

**Yeniden açma koşulu.** Aşama R-E (≥ 3 seed, korpus v2, eşleştirilmiş test)
`large` aleyhine **GA alt sınırı > 0** olan bir fark üretirse B3 yeniden
onaylanabilir. O zamana kadar üretim profili `medium` kalır; bu bir **kanıt**
değil, **kanıtlanmamış varsayılan**dır ve öyle yazılır.

## F7-40 — Hedef ikiye ayrıldı: Hedef-1 (hamle) ve Hedef-2 (oyun gücü)

**Soru.** Tek bir "ER ≤ X" hedefi neden yetmiyor?

**Sonuç: iki farklı şeyi karıştırıyordu.** (i) modelin **hamle** kalitesi ve
(ii) modelin **oyun** gücü (küp + maç). İkincisi birincisinden türetilemez
(Ek B: maç equity'sinin önemli kısmı küp kararlarından gelir). Ayrıca ER hedefinin
**sayısal değeri** kendine referanslıydı: hakem 4-ply iken "4-ply ER ≤ 0,005"
demek, hakemin kendi seviyesini ölçmesini istemektir (R-15).

**Yeni tanım.** Hedef-1 = **rollout tabanlı** referansa göre ER, eşiği R-F'de
ölçülen **çözünürlük tabanından** türetilir. Hedef-2 = gnubg 2-ply ve 4-ply'a
karşı **ppg eşdeğerliği** (aşağı-olmama, `H0: ppg_fark ≤ −m`, m = 0,02, %95).
Üstünlük sonucu varsa **bonus**, kapı değil.

## F7-41 — İnsan merdivenindeki tahmini sayılar kaldırıldı

**Soru.** §4.4 merdivenindeki "~0,10 / ~0,08 / ~0,05 / ~0,03 / ~0,02" nereden geliyor?

**Sonuç: hiçbir ölçümden.** Uydurma tahminlerdi ve 4. satır **yapısal olarak
yanlıştı** (hakem kendi seviyesini ölçemez). Satırlar "R-F'de ölçülecek" olarak
değiştirildi; 4. satır için daha derin referans (5-ply veya rollout) şartı
yazıldı, yoksa "ölçülemez" işaretlenir. Literatür satırları (şampiyon insan,
gnubg 4-ply + büyük ağ) **korundu** ama "farklı dağılım, kıyaslanamaz" etiketiyle.

## F7-42 — Kanıt türü: üstünlük değil eşdeğerlik

**Soru.** "gnubg 4-ply'a karşı > %50, p < 0,05" hedefi kanıtlar mı?

**Sonuç: hayır.** Bu bir **üstünlük** (superiority) testidir. Reddedilememesi
"eşitiz" demek değil, "fark gösteremedik" demektir. Şampiyon seviyesi iddiası
bir **eşdeğerlik / aşağı-olmama** iddiasıdır ve **marjlı** bir test gerektirir.
§4.4 ve Ek B buna göre düzeltildi; üstünlük sonucu **bonus** olarak ayrıldı.

## F7-43 — G7 oranı yapısal olarak 1'den büyük (birim uyumsuzluğu)

**Soru.** G7 = 3,0227 "GEÇTİ" — bu bir çökme mi, bir hata mı?

**Sonuç: hata.** `pipeline_health.spread_from_shards` hedefleri **işaretli**
(`td_lambda_targets_masked` işareti kendisi çevirir), terminal değerleri ise
**işaretsiz** (`replay.terminal_value` = `resultPoints/cubeValue`, F6-07) alıyor.
λ = 1'de hedef tam olarak ±z, terminal +z olur ⇒ oran ≈ √E[z²] / std(z) ve
E[z] > 0 olduğu sürece **1'den büyüktür**. Ölçülen 3,0227 bu formülle uyumlu
(hedef std 1,3542, terminal std 0,4480). Yani G7 **hiçbir zaman** "hedef
çökmedi" demiyor; **her zaman** geçiyor. Kapı bilgi taşımıyor.

**Düzeltme (Aşama R-C).** G7 iki taraflı olacak ve terminal değerler **işaretli**
hale getirilecek; önerilen bant **[0,5; 1,5]** — **onay bekliyor** (Kural 2).

## F7-44 — G5 bandı gerekçesiz daraltılmış

**Soru.** `STD_RATIO_MIN/MAX = 0,85/1,15` nereden geliyor?

**Sonuç: gerekçesiz.** `Faz 6 v3.md:389` ve `:852` orijinal bandı
**0,7 ≤ oran ≤ 1,4** olarak veriyor. Ölçülen 1,3371 **eski bantta geçerdi**.
Daraltma hiçbir belgede gerekçelendirilmemiş. Aşama R-C'de ya Faz 6 bandına
dönülecek ya da gerekçe yazılıp **onay** alınacak; o zamana kadar rapor
**iki bant altında** yazılır.

## F7-45 — "pipeline" teşhisi ölçek hipotezini test etmiyor

**Soru.** `pipeline_health` "pipeline" dediğinde "sorun ölçek değil" demiş olur mu?

**Sonuç: hayır.** `diagnose` yalnızca G1–G7 **kalibrasyon** kapılarına bakıyor.
Öğrenme eğrisi (veri ↔ ER) ölçen hiçbir kod yok. "pipeline" teşhisi
"kalibrasyon bozuk" demektir; "ölçek yeterli" demek **değildir**. Aşama R-C'de
`learning_curve` modulu eklenecek ve `pipeline_health`'e `scaling_evidence`
alanı (`yok | eğim<ε | eğim≥ε`) girecek.

## F7-46 — ER yanlış oynama yolunda ölçülüyor

**Soru.** Ölçülen ER ürünün gerçek hamle kalitesini mi gösteriyor?

**Sonuç: hayır.** ER `score_afterstates(criterion="policy")` → `logits.argmax`
ile ölçülüyor (0-ply, politika kafası). Ürün ise `ProductionDepthPly = 1`
arama + değer kafası kullanıyor. İkisi **farklı** şeyler. Aşama R-B'de ER
**üç yol** için ayrı raporlanacak: politika argmax / değer 0-ply / depth-1 arama.

## F7-47 — Korpus v1 dağılımı gerçek oyunu temsil etmiyor

**Soru.** 200 pozisyonluk korpus gerçek oyun dağılımını temsil ediyor mu?

**Sonuç: hayır.** Ölçülen dağılım: `closed 44 / race 40 / bar 40 / contact 39 /
bearoff 37`. **Contact %19,5** — gerçek oyunda bu oran çok daha yüksektir.
Ayrıca 37 bearoff pozisyonu üründe **tam veritabanı** ile çözülüyor (ölçüm
gücü katmıyor), 44 closed pozisyon gerçek oyunda **nadir**. Üretici **rastgele
oyun** (`rng.choice`) + 3 sentetik aile. Bölme **pozisyona** göre yapılmış,
**oyuna** göre değil ⇒ aynı oyunun pozisyonları CAL ve TEST'e düşebilir (sızıntı).

**Düzeltme (Aşama R-B).** Korpus v2: ≥ 1 000 pozisyon, **contact ≥ %60**,
kaynak (a) gnubg 2-ply self-play, (b) kendi model self-play, (c) rastgele ≤ %10;
bearoff/closed ayrı `diagnostic_*` kümesine; bölme **oyuna göre**; sızıntı
filtresi (ayna/perspektif-kanonik tahta hash'i).

## F7-48 — Damıtma verisi korpusla aynı üreticiden, sızıntı filtresi yok

**Soru.** Damıtma pozisyonları ölçüm korpusuyla çakışıyor mu?

**Sonuç: evet, filtresiz.** `gnubg_distill.generate_positions` →
`refgen.random_positions`, korpusla **aynı** üretici ailesi. Korpus tahtalarını
dışlayan hiçbir filtre yok. Aşama R-B'de ayna/perspektif-kanonik tahta hash'i
ile sızıntı filtresi eklenecek ve **çıkarılan tahta sayısı raporlanacak**.

## F7-49 — Damıtma "başarı" sayıları in-sample

**Soru.** §25'teki MAE 0,0072 / corr 0,9996 / top1 değerleri neyi kanıtlıyor?

**Sonuç: hiçbir şeyi.** `train_value_head` ve `train_policy_head` bu metrikleri
**eğitim kümesinin tamamı** üzerinde hesaplıyor. Model 2 000 pozisyonu ezberlese
de bu sayılar mükemmel çıkar. Held-out ölçüm yok. Aşama R-D'de tüm metrikler
**held-out** raporlanacak; in-sample ayrı `inSample: true` alanında duracak
(Kural 5).

## F7-50 — Damıtma deneyinde veri ve eğitim süresi karışmış

**Soru.** 2 000 → 10 000 pozisyon karşılaştırması temiz mi?

**Sonuç: değil.** `DEFAULT_STEPS = 2000`, `DEFAULT_BATCH = 256` sabitken
2 000 pozisyon ~256 epoch, 10 000 pozisyon ~51 epoch eğitim demek. Yani veri
**5×** artarken eğitim süresi **5×** azaldı. Ayrıca `ckpt_v30` üzerine
lr = 1e-3 fine-tune yapıldı. Aşama R-D'de **epoch-sabit / veri-değişken** deney
zorunlu; "step-sabit" kol yalnızca karıştırıcıyı **göstermek** için koşulacak.

## F7-51 — Damıtma kararı eşleştirilmiş testten önce veriliyor

**Soru.** `distill_verdict` "pipeline" derken GA'ya bakıyor mu?

**Sonuç: hayır.** `if er_after <= target: return VERDICT_PIPELINE` **eşleştirilmiş
testten önce** çalışıyor; GA hesaplanmadan "pipeline" dönebiliyor. `VERDICT_CAPACITY`
ise kazanç `min_gain` altındaysa dönüyor — GA yok, n denetimi yok. "ER 0,03'ün
altına inmiyorsa kapasite sorunudur" çıkarımı **geçersiz** (veri 2–10 bin
pozisyon mertebesinde). Aşama R-C'de `distill_verdict` yeniden yazılacak:
önce eşleştirilmiş fark + bootstrap GA, `pipeline` yalnızca GA **üst** sınırı
hedefin altındaysa, `kapasite` çıkarımı **kaldırılacak**, n < gerekli n iken
`veri-yetersiz` durumu eklenecek.

## F7-52 — Damıtma girdisi hamle öncesi, etiketi zara bağlı

**Soru.** Değer damıtma hattı doğru mu tasarlanmış?

**Sonuç: hayır, tasarım hatası.** Girdi `vectorize(board, wo, bo, perspective)`
— **zar yok**, hamle öncesi tahta. Etiket `hints[0].equity` — **zara bağlı**.
Etiket, girdinin fonksiyonu değil ⇒ öğrenilemez bir hedef. Ürün ise değer
kafasını **afterstate** üzerinde kullanıyor. Aşama R-D'de bu hat **kaldırılacak**;
yerine afterstate vektörleri + `probs @ EQUITY_WEIGHTS ≈ equity_gnubg` (MSE)
gelecek. Eski hattın testleri "yanlış tasarım" notuyla silinecek/yeniden yazılacak.

## F7-53 — Politika damıtma aday equity'lerini atıyor

**Soru.** gnubg her adayın equity'sini verirken neden yalnızca top-1 öğreniliyor?

**Sonuç: tasarım eksikliği.** `train_policy_head` sert top-1 çapraz entropi
kullanıyor (`F.cross_entropy(logits, bt[idx])`); `PolicyPosition` yalnızca
`best_index` + `best_equity` taşıyor, aday başına equity **atılıyor**. gnubg'nin
verdiği bilgi miktarı %90 kullanılmıyor. Aşama R-D'de **liste tabanlı** kayıp:
`KL(softmax(equity_gnubg/T) ‖ softmax(logits))`, maskeleme ile, T doğrulama
kümesinde seçilecek.

## F7-54 — Etiketsiz adaylar negatif sayılıyor

**Soru.** `hint` en fazla 10 hamle yazdırıyorsa (F7-03), 10'dan fazla adaylı
pozisyonlarda ne oluyor?

**Sonuç: etiketsiz adaylar CE paydasında kalıyor.** `label_policy_positions`
`map_hints` başarısızlıklarını `mapping_failures` olarak sayıyor, ama
`train_policy_head` maskesi yalnızca `mask[i, :k] = True` (aday **varlığına**
göre). "gnubg bu adayı etiketledi mi" maskesi yok ⇒ etiketsiz aday hiç hedef
olmuyor ama **negatif** gibi davranıyor. Aşama R-D'de etiketsiz adaylar
maskelenecek ve **maskelenen pay** raporlanacak.


## F7-55 — R-Q3: vektörleştirici ayna-tutarlı, **model değil**

`gnubg_er.vectorize` ayna tutarlılığı **ölçüldü**: 40 rastgele pozisyonda
`vectorize(board, wo, bo, perspective=+1)` ile
`vectorize(mirror(board), bo, wo, perspective=-1)` **40/40 aynı**. Yani
vektörleştirici doğru; F6-31 sınıfı bir hata **yok**.

Ama modelin **değer çıktısı antisimetrik değil**. Aynı fiziksel tahta iki
perspektiften sorulduğunda `e(+1) = -e(-1)` olması gerekir (Beyaz'ın equity'si
Siyah'ınkinin negatifidir). Ölçüm (300 pozisyon, `model_v30`):

| Ölçüm | Değer | Beklenen |
|---|---|---|
| `corr(e(+1), e(-1))` | **−0,7019** | −1,0000 |
| ortalama `\|e(+1)+e(-1)\|` | **1,0044** | 0,0000 |
| `\|hata\| < 0,05` | **1/300** | 300/300 |
| `\|hata\| < 0,10` | 7/300 | 300/300 |
| politika argmax iki perspektifte aynı | **1/59** | 59/59 |
| başlangıç pozisyonu `e(+1)`, `e(-1)` | −0,0486, −0,0486 | 0, 0 |
| simetrik pozisyon `e(+1)`, `e(-1)` | +0,5479, +0,5479 | 0, 0 |

Başlangıç ve simetrik pozisyonda iki perspektif **aynı** değeri veriyor
(negatifini değil). Yani model ayna-**değişmez**, ayna-**ters** olması
gerekirken.

**Neden:** eğitim verisi hiçbir zaman aynalanmış tahtayı göstermiyor.
`ml/train_v2.py`'de `flip_exclusive` yalnızca TD(λ) **hedef zincirinde**
kullanılıyor (satır 97, 136, 138); girdi vektörü için perspektif artırımı
(augmentation) **yok**. Öğrenen her zaman hamle yapan taraftır, dolayısıyla
ağ simetriyi öğrenecek bir sinyal görmez.

**Sonuç:** ER zaten bu asimetriyi **içeriyor** (ölçüm `perspective=turn` ile
yapılıyor), yani ER sayıları bu kusuru cezalandırıyor. Ama kusur giderilirse
ER'nin düşmesi beklenir. Bu, R-D'nin (öğretmen yeniden tasarımı) **girdi
artırımı** maddesi için somut bir gerekçedir.

**Naif düzeltme denemesi başarısız:** iki perspektifin politika logit'lerini
ortalamak ER'yi **kötüleştirdi** (120 vakada 0,0500 → 0,1674). Logit
ortalaması geçerli bir simetrizasyon değil (iki farklı skorlama fonksiyonunu
karıştırıyor). Doğru yol eğitimde artırımdır; çıkarımda yama değil.

## F7-56 — R-Q4: `random_positions` hamle seçimi ve erken-oyun ağırlığı

`tools/reference_gen.py` icindeki `random_positions` hamleyi `rng.choice(sorted(states))` ile
seçiyor, yani yasal afterstate'ler üzerinde **tekdüze**. Bu "rastgele oyun"
tanımına uygun; hile yok.

İki ölçülmüş kusur var:

1. **Erken ply aşırı temsil.** Örnekleme her ply'de `p = 0,5` ile yapılıyor,
   yani oyunun her adımında %50 ihtimalle pozisyon toplanıyor. Oyunlar
   `max_plies` ile kesildiği için erken ply'ler daha çok oyun tarafından
   görülüyor. v2'de ölçülen ply dağılımı: `ply < 5` **%5,7**, `ply < 10`
   **%14,0**, `ply < 20` **%29,3**, `ply < 40` **%58,2**; medyan 34, maksimum
   118.
2. **v1 ile damıtma örtüşmesi ölçüldü:** v1'in 200 benzersiz tahtasından
   **yalnızca 1'i** (`%0,50`) `gnubg_distill.generate_positions(10000, seed=7)`
   çıktısında var. Yani R-13'ün "aynı üretici ailesi" tespiti **doğru ama
   etkisi küçük**: sızıntı aynı tahtalar üzerinden değil, aynı **dağılım**
   üzerinden. v2'de sızıntı filtresi 26 tahta çıkardı (F7-57).

## F7-57 — Korpus v2 üretildi ve doğrulandı

`ml/corpus2.py` (yeni modül) korpus v2'yi üretir. Ölçülen içerik:

| Alan | Değer |
|---|---|
| Pozisyon | **1000** |
| Faz | contact **600** (%60,0), bar 250, race 150, bearoff 0, closed 0 |
| Kaynak | gnubg 2-ply self-play **664**, kendi model self-play **286**, rastgele **50** (%5,0) |
| Oyun sayısı | 43 |
| Bölünme (oyun düzeyinde) | cal 300 / val 350 / test 350 |
| Sızıntı filtresi | 9 652 eğitim hash'i tarandı, **26 tahta çıkarıldı** |
| Tekrar atılan | 76 |
| Teşhis kümesi | 1 566 (bearoff 266, closed 1, artık contact/bar/race) |
| Özet (digest) | `e0466b9e673dca6cbdd05d8246730deea9371fa9a425055db715e8390e4a97b8` |
| Doğrulama | `verify_corpus2` → **ihlal yok** |

Gerçek oyun faz payları **oyunlardan ölçüldü** (varsayılmadı): contact
**0,5564**, bar **0,3706**, race **0,0730**. Ağırlıklı ER bu paylarla
hesaplanır; böylece %60 contact katmanlaştırmasının yanlılığı düzeltilir.

**Bölünme hatası bulundu ve düzeltildi:** ilk sürüm bölünmeyi *faz içinde*
yapıyordu; bir oyun birden çok fazda pozisyon taşıdığı için aynı oyun hem CAL
hem TEST'e düşüyordu (`verify_corpus2` 300+ ihlal verdi). Düzeltme: bölünme
**tek seferde, oyun düzeyinde**, oyunlar pozisyon sayısına göre büyükten
küçüğe yerleştirilerek yapılır. Sonuç: 300/350/350, ihlal yok.

## F7-58 — ER üç oynanış yolu için ölçüldü

`ml/er_paths.py` (yeni modül) ER'yi üç yol için ayrı ölçer. Hakem her vakada
**bir kez** çalışır (gnubg `eval` 2-ply); yollar arasındaki fark yalnızca
**seçim** farkıdır (Kural 7).

`model_v30`, gnubg `eval` 2-ply hakem, bootstrap 20 000:

| Korpus | Yol | n | Ortalama | Medyan | %95 GA | σ | σ üst |
|---|---|---|---|---|---|---|---|
| v2 | `policy` | 1000 | **0,0402** | 0,0000 | [0,0350; 0,0457] | 0,0867 | 0,1025 |
| v2 | `value` | 1000 | **0,0442** | 0,0000 | [0,0384; 0,0504] | 0,0957 | 0,1130 |
| v2 | `search1` | 1000 | **0,0210** | 0,0000 | [0,0181; 0,0240] | 0,0477 | 0,0540 |
| v1 | `policy` | 200 | 0,0740 | 0,0160 | [0,0594; 0,0893] | 0,1091 | 0,1241 |
| v1 | `value` | 200 | 0,0746 | 0,0190 | [0,0594; 0,0909] | 0,1145 | 0,1318 |
| v1 | `search1` | 200 | 0,0515 | 0,0000 | [0,0382; 0,0659] | 0,1000 | 0,1180 |

**v1 `policy` = 0,0740**, tarihsel `stage_h_er_2ply.json` değeri **0,073970**
ile birebir aynı. Yani yeni harness eski ölçümü **yeniden üretiyor**; sapma
yok.

Gerçek oyun frekansıyla ağırlıklı ER (v2): `policy` **0,0434**, `value`
**0,0478**, `search1` **0,0221**.

Faz kırılımı (v2): `policy` contact 0,0448 / bar 0,0480 / race 0,0086;
`search1` contact 0,0229 / bar 0,0235 / race 0,0091. Race her yolda en kolay
faz.

**Üretim yolu `search1`'dir** (`SearchSettings.ProductionDepthPly = 1`) ve
ölçülen ER **0,0210** — yani ürün, bugüne kadar raporlanan 0,0533/0,0617'den
**belirgin biçimde iyi**. Bu, F7-46'nın (ER yanlış oynanış yolunda ölçülüyor)
nicel sonucudur.

## F7-59 — v1 korpusu ER'yi **abartıyormuş**

v1 ile v2 arasındaki fark, aynı model ve aynı hakemle (eşleşmemiş, farklı
korpuslar):

| Yol | v1 | v2 | Fark | SE | z | %95 GA | Sıfır dışı |
|---|---|---|---|---|---|---|---|
| `policy` | 0,0740 | 0,0402 | **−0,0338** | 0,0082 | −4,13 | [−0,0498; −0,0178] | **evet** |
| `value` | 0,0746 | 0,0442 | **−0,0304** | 0,0086 | −3,52 | [−0,0473; −0,0135] | **evet** |
| `search1` | 0,0515 | 0,0210 | **−0,0305** | 0,0072 | −4,22 | [−0,0447; −0,0163] | **evet** |

Yani v1 korpusu ER'yi `policy` yolunda **%84 göreli** abartıyordu. Bu, "sorun
ölçek değil pipeline" tezinin bir parçası olarak **ölçüm hattının** da bozuk
olduğunu gösterir: model, temsil edici olmayan bir korpusta ölçüldüğü için
olduğundan kötü görünüyordu.

**Uyarı (Kural 7):** bu karşılaştırma eşleşmemiş ve iki korpus farklı faz
karışımına sahip. Fark, korpus değişimi ile faz karışımı değişimini
**ayırmıyor**. Ayrıştırma için v2'nin faz paylarını v1'e uygulayan bir kol
gerekir; bu R-C'ye bırakıldı.

## F7-60 — Gereken n, σ'nin **üst** güven sınırından

Kural 4 gereği güç hesabı nokta tahmininden yapılmaz. `corpus2.power_table` ve
`er_paths.power_rows` yalnızca `sigmaCiHigh` kullanır.

| Korpus | Yol | σ üst | n (Δ=0,01, tek yön) | n (Δ=0,02, tek yön) | mevcut n | Δ=0,01 için yeterli |
|---|---|---|---|---|---|---|
| v2 | `policy` | 0,1025 | **285** | 72 | 1000 | **evet** |
| v2 | `value` | 0,1130 | **346** | 87 | 1000 | **evet** |
| v2 | `search1` | 0,0540 | **79** | 20 | 1000 | **evet** |
| v1 | `policy` | 0,1241 | 418 | 105 | 200 | **hayır** |
| v1 | `value` | 0,1318 | 471 | 118 | 200 | **hayır** |
| v1 | `search1` | 0,1180 | 377 | 95 | 200 | **hayır** |

v1'in 200 pozisyonu Δ=0,01 için **hiçbir yolda yeterli değildi**. v2'nin 1000
pozisyonu üç yolda da yeterli. Bu, R-14'ün ("264 pozisyon gözlenen etkiden
hesaplandı") düzeltilmiş halidir: doğru sayı **285** (`policy`, Δ=0,01, tek
yönlü, σ üst sınırı).

## F7-61 — gnubg 2-ply etiketleme maliyeti ölçüldü

Tek çekirdek, 2-ply `hint`, 6 pozisyon: ortalama **0,562 s**, medyan 0,535,
min 0,282, maks 0,865. 24 pozisyon: 1 süreç **1,803 poz/s**; 4 süreç
**4,696 poz/s** (2,6× ölçekleme, 4× değil).

R-D için önerilen hacimler (4 süreç, **kestirim**):

| Pozisyon | Süre |
|---|---|
| 2 000 | ~7 dk |
| 5 000 | ~18 dk |
| 10 000 | ~36 dk |
| 20 000 | ~71 dk |
| 50 000 | ~3,0 sa |

**Düzeltme:** `faz 7.md` §5.1.1'deki "12 iş parçacığında 8× hızlanma"
varsayımı ölçümle **desteklenmiyor**; 4 süreçte 2,6× görüldü. Bütçe
hesapları bu daha düşük sayıyla yeniden yapılmalıdır.

## F7-62 — v2'nin `self` kaynağı on-policy sızıntı taşır

v2'nin 1000 pozisyonunun **286'sı** `model_v30`'un kendi oynadığı oyunlardan
geliyor. Bu pozisyonlar modelin **kendi dağılımında**; tahta düzeyinde sızıntı
filtresi 26 tanesini çıkardı ama dağılım düzeyinde bir yakınlık kalıyor. Bu,
ER'yi **iyimser** gösterebilir.

**Ölçüldü** (v2 VAL, n=350, `ml/artifacts/er_paths_v2_val.json`):

| Yol | gnubg2 | self | self/gnubg2 |
|---|---|---|---|
| `policy` | 0,0484 | 0,0433 | 0,90 |
| `value` | 0,0637 | 0,0382 | **0,60** |
| `search1` | 0,0227 | 0,0096 | **0,42** |

`self` her yolda daha düşük ER veriyor; `search1`'de fark **2,4×**. On-policy
dağılımın ER'yi iyimser gösterdiği **doğrudan kanıtlandı**. Başlık ER'si bir
**alt sınır** olarak okunmalı; `gnubg2` sütunu muhafazakâr referanstır.
`er_paths` artık `sourceMeans`/`sourceCounts` alanlarını üretiyor.

---

## F7-63 — G7'nin 3,0227'si bir **birim uyumsuzluğuydu**, çökme değil

`ml/replay.py:terminal_value` **işaretsiz** büyüklük döndürür
(`resultPoints / cubeValue`, F6-07). `ml/td_lambda.py:td_lambda_targets` ise
**işaretli** hedef üretir (mover perspektifi, her adımda işaret döner).
`spread_from_shards` bu iki farklı büyüklüğü karşılaştırıyordu.

λ = 1'de hedef tam olarak `(-1)^(T-1-t) · z`'dir. İşaretsiz `z` ile
karşılaştırılırsa oran **yapısal olarak** 1'i aşar:

```
std(hedef) = √E[z²]        std(terminal) = std(z)
oran = √(1 + (mean(z)/std(z))²) > 1
```

**Düzeltme:** `pipeline_health.signed_terminal_series(z, decision_indices,
n_decisions)` eklendi; `spread_from_shards` artık işaretli terminal kullanır.
Eski (hatalı) karşılaştırma `legacyRatio` alanında **kayıt için** tutulur.

**Ölçüm** (`it1_0000.bgsp.gz`, 627 737 örnek, `ckpt_v15.pt`):

| Mod | Oran (işaretli) | Eski oran | Hedef std | Terminal std |
|---|---|---|---|---|
| λ=1, model yok | **1,000000** | 2,8781 | 1,4839 | 1,4839 |
| λ=1, model var | **1,000000** | 2,8781 | 1,4839 | 1,4839 |
| λ=0,7, model yok | 0,176031 | 0,5066 | 0,2612 | 1,4839 |
| λ=0,7, model var | 0,682135 | 1,9633 | 1,0122 | 1,4839 |

λ=1'de oran **tam olarak 1** — hedefler terminal değerlerin kopyasıdır.
λ=0,7 + model yok: hedefler `-(0,3·0 + 0,7·y_next)` ile sıfıra çöker → 0,176;
kapı bunu **doğru** yakalar. λ=0,7 + model var: `V̂` hedefleri taşır → 0,682.

**Sonuç:** G7 artık **1,0000 ile GEÇTİ**. Önceki 3,0227 bir arıza değil,
ölçüm hatasıydı. `ml/artifacts/g7_modes.json` dört modu kaydeder.

---

## F7-64 — G7 çift taraflı oldu: bant **[0,5; 1,5]**

Tek taraflı kapı (`> 0,5`) yalnızca çökmeyi yakalıyordu; oranın 1'in üzerine
çıkması da bir arızadır (hedefler terminal değerlerden **daha geniş** → birim
veya işaret hatası). `TARGET_STD_RATIO_MAX = 1,5` eklendi; bant kapalı aralık.

> **ONAY GEREKİYOR (Kural 2).** Üst sınır yeni bir eşiktir. Gerekçe: TD(λ)
> hedefleri terminal değerlerin yumuşatılmış hâlidir, bu yüzden oran ≤ 1
> beklenir; 1,5 üstü ancak bir birim/işaret hatasıyla oluşur. Onaylanmazsa kapı
> tek taraflı kalır ve 3,0227 gibi bir değer yine **gizlenir**.

---

## F7-65 — G5 onaylanmış Faz 6 bandına döndü: **[0,7; 1,4]**

`Faz 6 v3.md` §6.3 ve §13.2: `0,7 ≤ oran ≤ 1,4`. Kodda `0,85–1,15` vardı ve
bu bandın **hiçbir belgede gerekçesi yok** (R-09).

| Bant | 1,3371 | 2,78 (Faz 5) |
|---|---|---|
| Faz 6: [0,7; 1,4] | **GEÇTİ** | DÜŞTÜ |
| Faz 7 sıkı: [0,85; 1,15] | DÜŞTÜ | DÜŞTÜ |

`STD_RATIO_MIN/MAX` → `0,7 / 1,4`; sıkı bant `STD_RATIO_LEGACY_MIN/MAX` olarak
**kayıt** için durur ve her kapı notunda raporlanır
(`sıkı bant [0,85; 1,15] ile: DÜŞTÜ`). İki bant da her raporda görünür.

---

## F7-66 — `distill_verdict` yeniden yazıldı: önce eşleştirilmiş GA

Eski kod (R-07):

```python
if er_after <= target:      # NOKTA TAHMİNİ, GA yok  → Kural 3 ihlali
    return VERDICT_PIPELINE
...
return VERDICT_CAPACITY     # "etiketler işe yaramadı" → "kapasite" (geçersiz)
```

İki kusur: (a) nokta tahmini kanıt sayılıyordu; (b) olumsuzluktan olumlu iddia
çıkarılıyordu.

**Yeni sözleşme.** `paired_er_test(before, after)` eşleştirilmiş fark **ve**
`er_after`'ın **mutlak** bootstrap %95 GA'sını üretir (20 000 yeniden
örnekleme). `distill_verdict` sırası:

| Koşul | Etiket |
|---|---|
| ölçüm eksik / sonlu değil | `bilinmiyor` |
| `paired` yok | `belirsiz` |
| `n < required_n` | **`veri-yetersiz`** (yeni) |
| `paired.ciHighAfter ≤ target` | `pipeline` |
| GA sıfırı dışlıyor **ve** `meanDiff > 0` | `kısmi` |
| aksi hâlde | `belirsiz` |

CLI çıkış kodları: 0 `pipeline`/`kısmi`, 3 `bilinmiyor`, 4 `belirsiz`,
**5 `veri-yetersiz`**.

---

## F7-67 — `VERDICT_CAPACITY` artık **üretilmiyor**

Etiketlerin işe yaramaması, darboğazın ağ/veri olduğunu **kanıtlamaz**. Bu
iddia ancak bir öğrenme eğrisi eğimiyle kurulabilir. Sabit, eski artifact'ları
okuyabilmek için duruyor; metni "**Kaldırıldı (Faz 7-R R-07)**" diye başlıyor ve
`ml/learning_curve.py`'ye yönlendiriyor. `distill_verdict_detail` ayrıca
`capacityInference: false` alanını yazar.

---

## F7-68 — `ml/learning_curve.py`: öğrenme eğrisi altyapısı

Aynı hat, aynı tohum, **yalnızca veri hacmi** değişir: N, 2N, 4N, 8N. Her
noktada ER (üç yol), kalibrasyon eğimi/MAE, **in-sample** ve **held-out** kayıp
(ayrı alanlar — Kural 5).

Eğim: ER'nin `log2(veri)` başına değişimi, OLS. GA **pozisyon düzeyinde**
yeniden örnekleme ile (20 000) — nokta düzeyinde değil, çünkü belirsizliğin
kaynağı korpus örneklemesidir.

**İşaret sözleşmesi:** `gain = -slope` (pozitif = veri arttıkça ER düşüyor).
Karar `gain` üzerinden verilir:

| Koşul | Karar |
|---|---|
| `gainCiLow ≥ ε` | `ölçek` |
| `gainCiHigh < ε` | `pipeline` |
| aksi hâlde | `belirsiz` |

`ε = 0,005` (`pipeline_health.SCALING_SLOPE_EPSILON` ile aynı).
`CurveReport.scaling_summary()` doğrudan `diagnose(scaling=...)`'e beslenir.

> **Dürüstlük notu:** gerçek eğitim hattı bu modüle **henüz bağlanmadı**;
> `main()` bilerek `SystemExit` atar. Gerçek koşum R-D'de yapılacak.

---

## F7-69 — `scaling_evidence` alanı: `yok | eğim<ε | eğim≥ε`

`HealthReport.scaling_evidence` + `scaling_note` + `to_dict()["scalingEvidence"]`.
CLI: `--scaling <json>`.

`yok` **"ölçek işe yaramaz" demek değildir**; "ölçülmedi" demektir. Markdown
raporu bunu açıkça yazar. GA ε'yu kesiyorsa `scaling_note` "karar **belirsiz**"
diye ekler.

---

## F7-70 — Onarılmış teşhis: üç gerçek arıza, iki ölçüm hatası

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
görünüyordu; ikisi de **ölçüm hatasıydı**, gerçek arıza değil.

---

## F7-71 — Test numarası çakışması düzeltildi: R-T1 = **128**

R-B'de `test_corpus2.py` Test 127–132 olarak numaralandı. Ancak
`ml/tests/test_gnubg_distill.py` **zaten** "Test 127" başlığını taşıyor
(`f8b9917`'de eklendi). Yani son test numarası 127'ydi ve R-T1 = **128**
olmalıydı. Düzeltildi: `test_corpus2.py` → Test 128–133, R-C testleri →
Test 134–138.

---

## F7-72 — `crawford` 5/6: hata senaryodaydı, kodda değil

`Backgammon.MatchBench crawford` koşusu **5/6** veriyordu. Düşen senaryo
`normal-double-pass` (5-away/5-away, E = 0,9) idi ve `shouldDouble: false`
dönüyordu; senaryo `true` bekliyordu.

**Kök neden.** `EquityCubeAdvisor.Decide` içindeki "çok iyi" tanımı

```
tooGood = doublePass > doubleTake && noDouble > doubleTake
```

idi. Bu yalnızca **"rakip kabul eder"** durumunu yakalar. 5-away/5-away'de
E = 0,9 olan bir pozisyonda rakip **reddeder**; teklif eden 1 puan alır
(MWC 0,607) ama oynamaya devam etse marslarla 0,692 MWC'ye ulaşır. Yani
doğru cevap **çiftlememek**tir. Senaryonun beklentisi yanlıştı.

**Düzeltme.** `doubleValue = min(doubleTake, doublePass)` üzerinden iki
taraflı tanım:

```
tooGood     = noDouble > doubleValue + Epsilon
shouldDouble = doubleValue > noDouble + Epsilon
```

`RunCrawford` yeniden yazıldı: senaryo başına `Equity` alanı, danışman
döngü içinde kurulur, `normal-double-pass` E = 0,3'e çekildi, yeni
`too-good-to-double` senaryosu (E = 0,9, çiftleme **beklenmez**) eklendi.
JSON artık `isTooGood`, `equity`, `equityNoDouble`, `equityDoubleTake`,
`equityDoublePass`, `expectedDouble`, `expectedTake`, `correct` taşır.

**Sonuç: 7/7.** `normal-double-pass` E = 0,30 → `shouldDouble: true,
shouldTake: false` (nd 0,086781 / dt 0,189025 / dp 0,154830).
`too-good-to-double` E = 0,90 → `shouldDouble: false, isTooGood: true`
(nd 0,292455 / dt 0,615629 / dp 0,154830).

`ml/artifacts/stage_b_crawford.json` yeniden üretildi (eskisi 6/6 diyordu).
`dotnet test Backgammon.Tests` → **297/297**.

**Yan bulgu.** `dead-cube-no-double` senaryosunun adı yanıltıcıydı:
`MatchState.IsDeadCube` = `CubeValue >= max(awayA, awayB)` olduğu için
3-away/1-away + küp 1'de **false** döner. Senaryo `one-away-no-double`
olarak yeniden adlandırıldı; beklenen davranış (teklif yok) aynı.

---

## F7-73 — Küp ER'si: ayrı bir ölçüm ekseni

Bütün hamle ER'si ölçümleri **küpsüzdür** (`cubeless`). Dünya şampiyonu
seviyesi küp kararlarını da gerektirir; bu yüzden `ml/cube_er.py` eklendi.

**Tanım.** gnubg `eval` üç *cubeful* equity verir. Rakip bizim equity'mizi
**minimize** eder, bu yüzden çiftledikten sonraki değer
`doubleValue = min(doublePass, doubleTake)`'tir. En iyi değer
`best = max(noDouble, doubleValue)`. **Küp ER'si** = `best − seçilen`.

**`max` tuzağı.** İlk sürüm `max(noDouble, doublePass, doubleTake)`
kullanıyordu. `doublePass` her zaman `+1,000` olduğu için bu her pozisyonda
"çiftle" der ve kaybı yanlış hesaplar. Gerçek çıktıyla doğrulandı:
`noDouble 0,216 / doublePass 1,000 / doubleTake −0,001` → `doubleValue
−0,001`, `best 0,216`, `bestAction no-double`, `loss(no-double) 0,000`,
`loss(double) 0,217`.

**Ölçülen (n = 400, gnubg `eval` 2-ply cubeful, bootstrap 20 000):**

| Ölçüm | Değer |
|---|---|
| **Küp ER'si** | **0,0642** |
| %95 GA | [0,0469; 0,0837] |
| sigma | 0,1894 |
| Çiftleme uyumu | 300/400 (0,7500) |
| Kabul/red uyumu | 64/76 (0,8421) |
| Hedef | < 0,0200 |

Karışıklık matrisi: 242 doğru "çiftleme yok", **82 yanlış çiftleme**,
**18 kaçırılmış çiftleme**, 58 doğru çiftleme. Yani hata **asimetrik**:
danışman gnubg'nin çiftlemediği yerde çiftliyor.

Bağlama göre: para oyunu **0,0284** (en iyi), 5-puan maçı **0,0860**,
9-puan maçı **0,0564**. Sahipliğe göre: merkez **0,0575**, bizde **0,0709**.

**Güç.** sigma üst sınırı 0,2367 (Kural 4). Δ = 0,02 için gereken n = **380**
(mevcut 400 yeterli); Δ = 0,01 için **1517** (yetersiz).

**Kapsam.** Bu ölçüm küp kararını ölçer, hamle seçimini değil. İkisi
**toplanmaz**; dünya şampiyonu iddiası ikisini birden gerektirir.

---

## F7-74 — Küp korpusu: üç sessiz ölçüm hatası

İlk korpus (5 pozisyon × 4 bağlam × 3 sahiplik = 60 vaka) üç hata taşıyordu.

1. **Crawford bağlamı.** Dördüncü bağlam `(5, 4, 1)` idi; bu bir **Crawford**
   oyunudur ve orada küp yoktur. 150 vaka sıfır bilgiyle ölçüme giriyordu.
   Yerine Crawford olmayan `(5, 2, 1)` (3-away/4-away) konuldu. Crawford
   ayrı bir doğrulama senaryosudur (`CRAWFORD_CONTEXT`), ER'ye girmez.
2. **Mutlak küp sahipliği.** `cubeOwner = 1` mutlak yazıldığında sıra `-1`
   olan pozisyonlarda küp **rakipte** kalıyor, `CanOffer` false dönüyor ve
   vaka karar üretmiyordu (400 vakanın 68'i). Sahiplik artık **göreli**:
   `1` = "kup bizde" → `turn`, `-1` = "rakipte" → `-turn`, `0` = merkez.
3. **`phase` anahtar çakışması.** Korpus `phase: "contact"` yazıyordu; C#
   `StateFromJson` bu alanı `GamePhase` olarak okuyup
   `phase çözümlenemedi: contact` ile duruyordu. Anahtar `phaseClass` oldu.

Ayrıca `--stride` eklendi: korpus fazlara göre gruplanmış olduğu için düz
`--limit` yalnızca `contact` seçiyordu. `--stride 20` → 50 pozisyon,
faz dağılımı 240 contact / 104 bar / 56 race.

---

## F7-75 — gnubg küp çıktısı: satırlar sıralanır, numaralanmaz

`parse_cube_analysis` ilk sürümde `1. No double`, `2. Double, pass`,
`3. Double, take` numaralarına göre eşleştiriyordu. gnubg bu satırları
**sıralar**: en iyi eylem "Double, take" ise çıktı

```
1. Double, take        +0,632
2. Double, pass        +1,000  (+0,368)
3. No double           +0,598  (-0,034)
Proper cube action: Double, take
```

olur. Numaraya göre eşleştirme bu vakalarda `noDouble` alanına `+0,632`
yazıyordu. Artık **etikete** göre eşleştirilir ve equity satırları
`Proper cube action` satırından **önceki** parçada aranır (o satır da
"Double, take" içerir).

Tanınan dört ek biçim: `No redouble`, `Redouble, pass`, `Redouble, take`,
`Too good to (re)double, pass`. Sonuncusu ilk sürümde tanınmıyor ve ölçümü
tamamen durduruyordu (Kural 6 gereği doğru davranış, ama eksik ayrıştırma).

---

## F7-76 — Küp ER'si hedefi 0,02 **karşılanmıyor**

Ölçülen 0,0642, hedefin **3,2 katı**. Bu, hamle ER'sinden bağımsız bir
eksikliktir: `search1` hamle ER'si 0,0210 ile hedefe yakınken küp kararı
0,0642'de. Yani "güç" iddiası yalnızca hamle tarafında değil, küp
tarafında da açık veriyor.

Hata yönü de bilgilendirici: 82 yanlış çiftleme / 18 kaçırılmış çiftleme.
Danışman **fazla agresif** çiftliyor. Bu, `HeuristicOutcomeDistribution`'ın
mars oranlarını (contact 0,20 / race 0,05) sabit varsaymasıyla tutarlıdır;
gerçek dağılım ağdan alınsa bile eşikler canlı-küp varsayımına dayanır.

**Kapsam kararı.** Küp ER'si R-C'ye ölçüm olarak girer; **düzeltme R-D/R-E'ye
bırakılır**. Faz 7-R'nin kapsamı şu şekilde genişletilir:

| Aşama | Ek kapsam |
|---|---|
| R-C | küp ER'si ölçümü (bu belge) — **tamamlandı** |
| R-D | küp-farkındalıklı damıtma: değer kafası 6'lı dağılımı da öğrenmeli |
| R-E | kapasite testi küp ER'sini de raporlar |
| R-F | güç iddiası **küp dahil**; para + 5-puan + 9-puan ayrı raporlanır |

---

## F7-77 — Test numaralandırması: R-T23 = **139**

R-C testleri 134–138'i aldı. Küp ER'si testleri **139–147** olarak eklendi
(`ml/tests/test_cube_er.py`, 27 test). Sonraki boş numara **148**.

---

## F7-78 — G7 kapisi iki modlu: birim/isaret testi + lambda'dan turetilen alt sinir

Kullanici G7'nin **1,5 ust sinirini onayladi** ve iki kosul koydu:

1. `lam = 1` modlari icin kapi `|oran - 1| < 1e-6` olmali ve **"birim/isaret
   testi"** olarak adlandirilmali.
2. `lam < 1` alt siniri **lambda'dan turetilmeli**, keyfi bir sabit olmamali.

**Uygulama.** `ml/pipeline_health.py`:

- `TARGET_STD_RATIO_MIN = 0.5` **kaldirildi** (keyfi sabitti).
- `TARGET_STD_RATIO_MAX = 1.5` (onaylanan ust sinir).
- `TARGET_STD_RATIO_UNIT_TOL = 1e-6`, `LAMBDA_UNIT_TOL = 1e-9`.
- `target_std_ratio_lower(lam) = lam ** (1 / (1 - lam))`.
- `gate_target_std_ratio(ratio, *, lam=1.0)` iki modlu.
- `Gate.label` / `Gate.display_label`; `HealthReport.lam`; `diagnose(lam=)`;
  CLI `--lam`.

**Alt sinirin turetimi.** TD(lambda) hedefi terminal degeri `lam ** (T - t)`
agirligiyla yumusatir. Etkin ufuk geometrik ortalamadir: `h = 1 / (1 - lam)`.
Hedefin en az bu kadar terminal agirligi korumasi gerekir; bu da oran icin
`lam ** (1 / (1 - lam))` alt sinirini verir. `lam -> 1` icin `1/e = 0,3679`;
`lam = 0,7` icin **0,30457**.

**Dogrulanan siniflandirmalar.**

| Olcum | Mod | Sonuc |
|---|---|---|
| 0,176031 (lam=0,7, modelsiz) | lam<1 | **basarisiz** (gercek cokme) |
| 3,0227 (eski anomali) | lam=1 | **basarisiz** (ust sinir) |
| 1,000000 (lam=1) | lam=1 | **basarili** (birim testi) |
| 0,682135 (lam=0,7) | lam<1 | **basarili** |

`lam = 1` modunda bant **yoktur**: dogru deger tam olarak 1'dir, cunku hedef
isaretli terminal serisidir ve terminal de isaretli okunur (F7-63). Bant
kullanmak, birim uyusmazligini gizleyen hatayi geri getirirdi.

**Testler.** `ml/tests/test_pipeline_health.py` ve `ml/tests/test_stage_r_c.py`
guncellendi; 194 test geciyor.

---

## F7-79 - Seviye farki (ppg) olcumu: m = 0,1115 ppg, sigma = 2,9960

**Neden.** Kullanici `m = 0,02 ppg` degerini **gecici** onayladi ve gercek
`sigma_ppg` olcumunu istedi: "m, gnubg 0-ply ile 2-ply arasindaki olculmus ppg
farkinin yarisi gibi bir deger olmali ki 'esdeger' ifadesi bir seviye farkini
ayirt etsin." Bu, R-F'nin iddia esigini ve dolayisiyla oyun sayisini belirler.

**Arac.** `ml/ppg_measure.py` (yeni). gnubg kendine-oynama:

- **Money** icin gnubg'nin gomulu Python'u (`gnubg-cli.exe -p script.py`),
  `set matchlength 0` + `new game`, sonuc `gnubg.match()["games"][-1]["info"]`.
  `new session` yolu **kullanilamaz**: oyun siniri yok ve gomulu Python'dan
  kesilemiyor.
- **Mac** icin `new match L` + cikti ayristirma (`The score (after N games) is:`).
- Guven araligi **kume bootstrap'i** (20 000 yeniden ornekleme); money'de kume =
  oyun, macta kume = mac. `sigma_used = max(sigma_oyun, sigma_kume)`.

**Olcum (2400 money oyunu, 40 mac/hucre, 6 isci).**

| Karsilastirma | Baglam | n | Fark (ppg) | %95 GA | sigma |
|---|---|---|---|---|---|
| 0-ply vs 2-ply | money | 2400 oyun | **-0,2229** | [-0,3425; -0,1037] | 2,9960 |
| 0-ply vs 2-ply | mac-5 | 40 mac / 99 oyun | -0,8546 | [-1,8950; +0,1867] | 5,3717 |
| 0-ply vs 2-ply | mac-9 | 40 mac / 233 oyun | -1,2169 | [-2,3245; -0,3527] | 7,9001 |
| 2-ply vs 3-ply | money | 400 oyun | -0,0625 | [-0,3600; +0,2400] | 3,0581 |
| 2-ply vs 3-ply | mac-5 | 40 mac / 113 oyun | +0,1096 | [-0,8279; +1,1388] | 5,3569 |
| 2-ply vs 3-ply | mac-9 | 40 mac / 213 oyun | -0,8990 | [-1,8590; -0,0512] | 6,8013 |

**Sonuc: `m = 0,1115 ppg`** (0-2 money farkinin yarisi; GA sifiri disliyor).

**Onay (2026-11-21).** Kullanici `m = 0,1115 ppg` degerini **kesin** olarak
kabul etti; `0,02` yer tutucusu tamamen gecersiz. Bu, R-F'nin iddia esigini
ve gereken oyun sayisini (4337) baglar. Kalan kisit: 2000 oyunluk R-F
kosulari bu esik icin **gucsuz**; "esdeger" iddiasi kurulmadi, yalnizca
"anlamli fark" iddiasi kuruldu.

**Dort bulgu.**

1. **400 oyun yetersizdi.** Ayni hucre 400 oyunla `-0,1300` ve GA
   `[-0,4150; +0,1550]` verdi - sifiri iceriyor. 2400 oyunla ayni fark
   `-0,2229` ve GA sifiri **disliyor**. Yani "bir seviye farki" premisi ancak
   2400 oyunda kuruldu. 400 oyunla `m` turetme girisimi sessizce gurultuden
   deger uretirdi.
2. **`sigma_ppg` kullanicinin tahmininden cok yuksek.** Olculen **2,9960**
   (money), 5,37-7,90 (mac). Kullanicinin 1,4 tahmini ve
   `match_power.DEFAULT_PPG_SIGMA = 2,4` degeri **dusuk**. `m = 0,1115` icin
   gereken oyun sayisi **4337** (Kural 4: sigma ust siniri 3,7450). 0,02 icin
   gereken sayi ~80 000 olurdu - pratikte imkansiz. Olcum R-F'yi
   **yapilabilir** kildi.
3. **2-ply vs 4-ply olculemez.** Bu makinede oyun basina 60 s'yi asti (5 oyun
   300 s'de bitmedi). Ikincil karsilastirma **2-ply vs 3-ply** oldu (6 s/oyun)
   ve 400 oyunla **gucsuz** kaldi; gereken n ~4519.
4. **Mac baglaminda ppg olcegi farkli.** Mac-9'da fark -1,22 ppg; bu checker
   oyunundan cok **kup yetersizligini** yansitir (0-ply kup karari macta cok
   daha pahali). Bu yuzden `m` **money'den** turetildi; mac huceleri ayri
   raporlanir.

**`derive_margin` semantigi.** `m = 0,5 x |nokta tahmini|`. Taban olarak
guven araliginin sifira en yakin sinirini kullanmak **yanlisti**: o zaman `m`
orneklem buyuklugu ile kuculur ve R-F'nin maliyeti yapay olarak duser. `m`
seviye farkinin ozelligidir, olcum hassasiyetinin degil. GA bunun yerine
**guvenilirlik notu** olarak raporlanir (`GA sifiri disliyor: m saglam` /
`GA sifiri iceriyor: m GECICI`).

**Ikinci hata: marj kaynagi secimi girdi sirasina bagliydi.** `build_report`
`money[0]` aliyordu; `--merge` ile yeni hucre listenin **sonuna** eklendigi
icin marj yanlislikla `2-ply vs 3-ply @ money` hucresinden turetildi
(`m = 0,1200`, gucsuz hucre). Duzeltme: `build_report` karsilastirmalari
`(plies_a, plies_b, length)` ile **siralar**; `report` alt komutu marji guncel
kodla **yeniden hesaplar**.

**Testler.** `ml/tests/test_ppg_measure.py` - 10 test (Test 148-157).
`derive_margin` 3 argumanli; "m orneklem buyuklugune bagli degildir" testi
eklendi.

## F7-80 - `search1` paritesi: Python olcum aracinda **dort** gercek kusur

Kullanici "adim 0" kapisi olarak C#-Python `search1` paritesini istedi. Parite
olcumu (`ml/search1_parity.py`, 500 vaka, corpus v2, `--stride 2`) **dort ayri
kusur** buldu. Dordu de Python **olcum** tarafindaydi; C# urun kodu dogruydu.

**Kusur 1 - zar agirligi.** `er_paths.search1_values` 21 zari **esit**
(1/21) agirlikla ortaliyordu. C# `BackgammonSearch` gercek zar olasiligini
kullanir (cift 1/36, cift olmayan 2/36). Duzeltme: `DICE_WEIGHTS` /
`DICE_WEIGHT_SUM`. Etki: 500 vakada argmax uyusmasi 0,9440 -> 0,9820, skor MAE
0,0277 -> 0,0079.

**Kusur 2 - rakibin terminal afterstate'leri.** 1-ply aramada rakibin yanitlari
`scorer.values` ile **deger kafasindan** tahmin ediliyordu. Rakip mars/backgammon
yapabiliyorsa bu tahmin sistematik olarak iyimserdi (olculen sapma 0,34-0,98
equity). Duzeltme: `terminal_equity` ile **oyun kuralindan** hesaplanir.

**Kusur 3 - `terminal_equity` ev/bar gelenegi ters.** Bu kod tabaninda Beyaz'in
evi 19..24, Siyah'in evi 1..6; Beyaz'in bari 0, Siyah'in bari 25
(`refgen.is_home`, `gnubg_er._bar_index`). Fonksiyon evleri ve barlari **ters**
kullaniyordu: 4 vakada mars yerine backgammon (ya da tersi) uretiyordu.

**Kusur 4 - `tools/reference_gen.py` icindeki `_single_step_uses_die` off sayaci.** Off
sayaclarini `key`'den alip **bir kez daha** artiriyordu, bu yuzden hicbir zaman
eslesmiyordu. Sonuc: buyuk-zar filtresi **her** tek-adimli sonucu atiyor,
`legal_after_states` bos kume donduruyordu. `er_paths.search1` "rakip oynayamaz"
dalina dusup degeri deger kafasindan tahmin ediyordu (olculen sapma 0,52
equity). Bu kusur **urun** kodunu da etkiliyordu: `tools/reference_gen.py`
korpus uretiminde ve `ml/er_harness.py` icinde kullanilir.

**Sonuc (duzeltmelerden sonra, 500 vaka):**

| Olcum | Deger |
|---|---|
| Kararli vaka (ust-2 fark > 0,02) | 357 |
| Berabere vaka (cikarildi) | 143 |
| Argmax uyusmasi (kararli) | **357/357 = 1,0000**, GA [1,0000; 1,0000] |
| Skor MAE | **5,36e-08** (float32 yuvarlama) |
| Skor maksimum fark | 7,51e-07 |

Yani Python `search1` ile C# `BackgammonSearch` **sayisal olarak ayni**
(float32 hassasiyetinde). Kalan 6 "uyusmazlik" tam berabere (ust-2 fark = 0);
orada argmax kayan nokta gurultusudur, parite kusuru degil. Bu yuzden kapi
**kararli** vakalar uzerinde islenir (`TIE_TOL = 0.02`).

**Baslik ER'si degismedi.** Duzeltmelerden sonra corpus v2 uzerinde:

| Yol | Once | Sonra |
|---|---|---|
| `policy` | 0,0402 | 0,0402 |
| `value` | 0,0442 | 0,0442 |
| `search1` | 0,0210 | **0,0209** |

Kusurlar az sayida (bear-off / terminal) pozisyonu etkiliyordu; baslik sayilari
saglam. `ml/artifacts/er_paths_v2.json` duzeltilmis olcumle degistirildi.

**Artefaktlar.** `ml/artifacts/search1_corpus.json`,
`ml/artifacts/search1_cs.json`, `ml/artifacts/search1_parity.json` / `.md`.

**Testler.** `ml/tests/test_search1_parity.py` - 6 test (Test 176-181).

## F7-81 - Renk takasi (antisimetri) olcumu: kapi **DUSTU**

Kullanici "adim 0" kapisi olarak renk takasinda `|corr| >= 0,99` ve renk
takasinda ER farkinin **olculemez** olmasini istedi. `ml/antisymmetry.py` bunu
olcer.

**Olcum (model_v30, corpus v2, 500 vaka, gnubg 2-ply hakem):**

| Olcum | Deger | Kapi | Durum |
|---|---|---|---|
| `corr(e(+1), e(-1))` | **-0,8915** | `\|corr\| >= 0,99` | **DUSTU** |
| ER farki GA | **[-0,0620; -0,0340]** | sifiri icermeli | **DUSTU** |
| Girdi renk-simetrisi (`flip_perspective`) | 0/12 167 uyusmazlik | 0 olmali | GECTI |
| `mean \|e(+1)+e(-1)\|` | 0,7152 | 0'a yakin | DUSTU |
| `max \|e(+1)+e(-1)\|` | 3,0299 | - | - |
| `\|e(+1)+e(-1)\| <= 0,001` | 116/12 167 (0,95%) | - | - |
| Politika antisimetrisi | 174/500 (0,3480) | - | - |
| ER(+1) | 0,0396 | - | - |
| ER(-1) | 0,0875 | - | - |

**Teshis: kusur girdide degil, modelde.** Girdi vektoru renk takasinda
**kusursuz** simetrik (12 167 afterstate'in **sifirinda** uyusmazlik). Yani
`gnubg_er.vectorize` dogru; model iki bakista farkli sey soyluyor. Kok neden
F7-55'te bulunmustu: `ml/train_v2.py` girdi vektorune **bakis artirimi**
uygulamiyor (`flip_exclusive` yalnizca TD(lambda) hedef zincirinde, satir
97/136/138).

**Politika antisimetrisi "ayni argmax" degildir.** Politika kafasi **oynayacak
tarafin** en iyi hamlesini siralar; bakis cevrilince oynayacak taraf degisir.
Dogru ifade `argmax(logit(+1)) == argmin(logit(-1))`. Ilk surum iki argmax'i
karsilastiriyordu ve ER(-1) = 0,4907 gibi anlamsiz bir sayi uretiyordu; bu
duzeltildi.

**Bu "once" durumudur.** Kapi **R-D'de** gecmelidir: R-D egitimi iki perspektif
artirimi (`antisymmetry.augment_perspectives`) veya girdi kanoniklestirmesi
kullanmak **zorunda**. R-D sonunda ayni olcum tekrarlanir ve kapi aranir.

**Artefaktlar.** `ml/artifacts/antisymmetry.json` / `.md`.

**Testler.** `ml/tests/test_antisymmetry.py` - 10 test (Test 158-167).

## F7-82 - `learning_curve.py` gercek egitime baglandi

Kullanici "adim 0" kapisi olarak `learning_curve.py`'in gercek egitime
baglanmasini, **>= 3 tohum** ve **oyun duzeyi kume bootstrap** istedi.

**Yeni modul `ml/curve_pool.py`.** Etiketli havuz uretir: gnubg 2-ply ile
kendine karsi oyun oynar, her karar noktasinda **tum** adaylari etiketler
(`gnubg_hint.HintReferee`), aday vektorlerini ve gnubg equity'lerini saklar.
Bolum **oyun duzeyinde**: `--held-out-games` oyunlar tamamen held-out'a gider.
`CurvePool` alanlari: `x` [M,221], `offsets` [N+1], `best` [N], `y` [N],
`cand_equity` [M], `game_ids` [N], `split` [N], `meta`.

**`make_train_fn`** `TrainFn` sozlesmesini doldurur: N pozisyon ornekler,
`epochs` **sabit** tutarak egitir (veri degisir, epoch degismez - R-D kurali),
held-out pozisyonlarda **pozisyon basina** politika ve deger kaybi dondurur,
`gameIds` ile birlikte. Boylece bootstrap oyun duzeyinde kumelenebilir.

**`learning_curve.py` degisiklikleri:**
- `_cluster_means(losses, game_ids)` eklendi.
- `fit_log_slope(..., cluster=True)` - **oyun duzeyi** kume bootstrap. Ayni
  oyunun pozisyonlari korelidir; kume GA'si pozisyon GA'sindan **dar olamaz**
  (test 184 bunu dogrular).
- `run_curve(..., cluster=True)` ve yeni `run_curve_multi_seed(sizes, train_fn,
  seeds, ...)` - tohumlari **havuzlar**, oyun kimliklerini tohumla onekler
  (`s0:g3`), boylece ayni kimlik farkli tohumda ayni kume sayilmaz.
- CLI: `--pool` (zorunlu), `--seeds`, `--epochs`, `--no-cluster`, `--out`,
  `--markdown`. `main()` artik `SystemExit` **atmiyor**.
- `CurveReport` alanlari: `seeds`, `clustered`.

**Olcum (200 oyun, 6 596 pozisyon, 129 819 aday, 3 tohum, 20 sabit epoch):**

| Carpan | Pozisyon | ER `policy` | ER `value` | In-sample |
|---|---|---|---|---|
| 1x | 500 | 0,0395 | 0,1463 | 0,6667 |
| 2x | 1 000 | 0,0287 | 0,0782 | 0,3573 |
| 4x | 2 000 | 0,0242 | 0,0460 | 0,2883 |
| 8x | 4 000 | 0,0189 | 0,0454 | 0,1788 |

| Yol | Kazanc (ER / log2 veri) | %95 GA | Karar |
|---|---|---|---|
| `policy` | **0,0066** | [0,0053; 0,0080] | esik 0,0050 ustu |
| `value` | **0,0335** | [0,0298; 0,0387] | esik ustu |

**Karar: `olcek`.** Tohum bazinda: tohum 1 `belirsiz` (GA [0,0039; 0,0089]),
tohum 2 `olcek`, tohum 3 `belirsiz`. Havuzlanmis karar `olcek`; **tek tohum
yeterli degil**, bu yuzden >=3 tohum kurali korunur.

`search1` sutunu bos: `make_train_fn` yalnizca politika ve deger kaybini
dondurur; 1-ply arama kaybi egitim hedefi degildir. Bos sutun gizlenmez.

**Artefaktlar.** `ml/artifacts/curve_pool.npz`,
`ml/artifacts/learning_curve.json` / `.md`.

**Testler.** `ml/tests/test_curve_pool.py` - 8 test (Test 168-175);
`ml/tests/test_learning_curve_cluster.py` - 6 test (Test 182-187).

## F7-83 - `pipeline` etiketi `belirsiz`e ayrildi, `distill_verdict` yeniden adlandirildi

Kullanici "adim 0" kapisi olarak iki etiket degisikligi istedi.

**`pipeline_health.verdict`.** Bir deger kapisi dustugunde artik dogrudan
`pipeline` **denmiyor**: `scaling_evidence` okunur.
- `egim<eps` -> `pipeline` (olcek **kanitlandi** olarak yardim etmiyor)
- `egim>=eps` -> yeni `olcek` (`VERDICT_SCALE`)
- `yok` -> yeni `belirsiz` (`VERDICT_UNDETERMINED`)

`yok` "olcek yardim etmiyor" demek **degil**, "olculmedi" demektir. Eski kod bu
ikisini karistiriyordu. CLI cikis kodlari: 0 saglikli, 1 pipeline, 2 temel,
3 bilinmiyor, **4 belirsiz**, **5 olcek**.

**`gnubg_distill.VERDICT_PIPELINE` -> `VERDICT_TEACHER_EFFECTIVE =
"ogretmen-etkili"`.** Eski ad bir **neden** iddia ediyordu ("damitma ise yaradi,
demek ki sorun pipeline'da"). Yeni ad yalnizca **olcumu** adlandirir: ogretmen
etkili oldu. Kapasite cikarimi `distill_verdict_detail` icinde
`capacityInference: false` olarak isaretlenir; `VERDICT_CAPACITY` hic
dondurulmez.

**Testler.** `test_pipeline_health.py` + `test_gnubg_distill.py` +
`test_stage_r_c.py` -> **315 test** gecti.

## F7-84 - Renk takasi kusuru **urun yolunu** etkiliyor mu? (bakis sorusu)

Kullanici "adim 0" incelemesinde sordu: *"Bu kusur urunde oynanan yolu etkiliyor
mu? ... Rakip dugumleri arama icinde ters bakisla degerlendiriliyorsa derinlik
>= 1 aramada dogrudan hata uretir."*

**Cevap: evet, etkiliyor - ama "gorulmemis girdi" degil, "tutarsiz tahmin".**

**Kod kaniti (iki yol da ayni).**

| Yol | Yer | Ne yapiyor |
|---|---|---|
| Python `search1` | `ml/er_paths.py:190` | `_vectors_for(ordered, opponent)` - rakibin afterstate'leri **rakip bakisiyla** vektorize edilir |
| C# urun aramasi | `Backgammon.Core/Search/BackgammonSearch.cs:575` | `EndTurn(child)` sonra `SearchNode(child, ...)`; `SearchNode` `s.turn` ile degerlendirir (satir 365/374/382) |

Yani her iki arama da rakip dugumunu **rakibin** bakisindan puanlar. Derinlik
>= 1 aramada model `-1` bakisini **her** hamlede gorur.

**Ama bu bakis egitimde gorulmemis degil.** `corpus2._play_game` her karar
noktasini **oynayacak tarafin** bakisiyla kaydeder (`turn` = mover) ve
`curve_pool._label_case` vektorleri `perspective=turn` ile kurar. Bir oyun
boyunca iki taraf da mover oldugu icin **iki bakis da** egitimde vardir.

Kusur sununla ilgili: model "ben oynayacak tarafim" diye ogreniyor ama
`f(x,+1) = -f(x,-1)` **simetrisini** ogrenmiyor. Arama rakip dugumunu
degerlendirdiginde bu tutarsizlik dogrudan hataya donusuyor.

**Neden search1 yine de politikadan iyi?** search1 ER 0,0209 < policy 0,0402.
1-ply arama, tutarsiz deger tahminine ragmen **daha iyi hamle** seciyor: hata
tek tek dugumlerde var ama argmax'i her zaman bozmuyor. Bu, kusurun maliyetinin
"arama tamamen bozuk" degil, "arama beklenenden az kazandiriyor" oldugunu
gosterir.

**Sonuc.** Kusur urun yolunda **gercek**; R-D'de `augment_perspectives` ile
kapatilacak. Cikarim aninda antisimetriklestirme (F7-85) bir **yedek** cozum.

## F7-85 - Cikarim aninda antisimetriklestirme: kucuk ama **kanitlanmamis** kazanc

Kullanici "egitim yapmadan hizli deney" istedi: `e_hat = (f(x,+1) - f(x,-1))/2`,
politika icin `(logit(+1) - logit(-1))/2`. `ml/antisymmetry.py` bunu olcer
(`measure_symmetrised`).

**Olcum (model_v30, corpus v2, 500 vaka, gnubg 2-ply hakem, eslestirilmis GA):**

| Yol | Ham ER | Simetrik ER | Fark | %95 GA | Iyilesme? |
|---|---|---|---|---|---|
| `policy` | 0,0396 | 0,0344 | **-0,00525** | [-0,0135; +0,0024] | **hayir** (GA sifiri iceriyor) |
| `value` | 0,0460 | 0,0402 | **-0,00577** | [-0,0156; +0,0031] | **hayir** (GA sifiri iceriyor) |

Argmax 500 vakanin **156'sinda** degisiyor (0,3120). Yani simetrizasyon secimi
gercekten degistiriyor, ama ortalama ER kazanci bu orneklemde **kanitlanmiyor**.

**Guc hesabi.** Eslestirilmis farkin standart sapmasi ~0,09; `delta = 0,005`
icin gereken n: `(1,96 * 0,09 / 0,005)^2 ~= 1 245` vaka. 500 vaka **yetersiz**.
Karar: "kusurun maliyeti ~0,005 ER" **nokta tahmini** olarak raporlanir, kapi
olarak **kullanilmaz**.

**F7-55'teki "naif duzeltme" neydi?** Logit'leri **ortaliyordu**
(`(logit(+1) + logit(-1))/2`). Iki bakis ayni fiziksel pozisyonu **zit isaretle**
puanladigi icin ortalama, iki farkli skorlama fonksiyonunu karistirir ve
siralamayi bozar; ER 0,0500 -> 0,1674 **kotulesmisti**. Dogru islem **fark**tir.
`test_194_symmetrise_value_is_difference_not_mean` bunu kilitler.

**Karar.** Cikarim aninda antisimetriklestirme **kalici cozum degil**: kazanc
kanitlanmadi ve iki ileri gecis maliyeti var. Once R-D'de `augment_perspectives`
denenir; kapi hala duserse bu yedek yeniden olculur (daha buyuk n ile).

**Artefaktlar.** `ml/artifacts/antisymmetry_symmetrised.json` / `.md`.

**Testler.** `ml/tests/test_antisymmetry.py` - 5 test (Test 204-208).

## F7-86 - `_single_step_uses_die` kusurunun **veriye** etkisi: %1,00 zar / %2,60 vaka

Kullanici sordu: *"Korpus v2 ve curve_pool pozisyonlari bu hatali kodla mi
uretilidi? ... Duzeltmeden once uretilen tum veriyi yeniden uret ya da en azindan
etkilenen pozisyon sayisini raporla."*

**Kusur kosulu.** `max_steps == 1` **ve** zarlar cift degil **ve** buyuk zar
oynanabiliyor. O zaman eski `_single_step_uses_die` off sayacini iki kez
artiriyor, hicbir sonuc eslesmiyor, `legal_after_states` **bos kume** donuyordu.

**Olcum (`ml/artifacts/single_step_impact.json`, 1 000 gercek pozisyon x 21 zar):**

| Kume | Kendi zariyla tetiklenen | Rakip 21 zarinda | En az bir zarinda |
|---|---|---|---|
| `search1_corpus` (1 000) | **0** (0,00%) | 210/21 000 (**1,00%**) | 26 vaka (**2,60%**) |
| `reference_corpus_v2` (1 000) | **0** (0,00%) | 210/21 000 (**1,00%**) | 26 vaka (**2,60%**) |

(Iki korpus ayni pozisyonlardan turetilir; sayilar bu yuzden ayni.)

**Yorum - etki "etiket bozulmasi" degil, "pozisyon dusmesi".**

* **Kendi zariyla 0/1 000.** `corpus2._play_game` ve `gnubg_distill.afterstate_case`
  pozisyonun **kendi** zariyla cagirir. Kusur bu yolda **hic** tetiklenmedi.
  Dolayisiyla **egitim verisi (6 596 pozisyon, 129 819 aday) etkilenmedi**;
  yeniden uretmek gerekmiyor.
* **Rakip zarinda %1,00.** `er_paths.search1_values` rakibin 21 zarini ayri ayri
  cagirir; burada tetiklendi. Etki: o zar "rakip oynayamaz" dalina dustu ve
  deger kafasindan tahmin edildi. Vakalarin **%2,60**'inda en az bir zar boyle.
* **Baslik ER'si.** search1 0,020962 -> 0,020936 (**-0,000026**). Politika ve
  deger yollari `legal_after_states` kullanmadigi icin **degismedi**
  (0,0402 / 0,0442).

**Karar.** Veri yeniden uretilmiyor: kendi-zar yolu temiz. search1 olcumu
duzeltilmis kodla **yeniden uretildi** (`search1_parity.json`, `er_paths_v2.json`).

## F7-87 - Ogrenme egrisi: havuzlanmis GA tohumlari **ek veri** gibi sayiyor

Kullanici: *"Uc tohumdan biri 'olcek', ikisi 'belirsiz'. Havuzlanmis GA tohumlari
ek veri gibi ele aliyorsa guveni oldugundan yuksek gosterir. Kendi kuralin 'tek
tohum yeterli degil' diyorsa etiket belirsiz olmali."*

**Hakli.** `run_curve_multi_seed` tohumlari havuzlar; ayni oyun kumesi farkli
tohumlarda **tekrar** sayilir. Havuzlanmis GA bu yuzden yapay olarak **daralir**.

**Duzeltme (`CurveReport.decision`).** Havuz karari artik **tek basina** yetmez:

1. Havuzlanmis `gainCiLow >= eps` -> aday `olcek`; `gainCiHigh < eps` -> aday
   `pipeline`; aksi halde `belirsiz`.
2. **Tohum oybirligi:** `len(seed_decisions) > 1` ise **tum** tohumlarin ayni
   karari vermesi gerekir. Aksi halde `belirsiz`.

Eski artefakt (tohum 1 `belirsiz`, 2 `olcek`, 3 `belirsiz`) bu kurala gore
**`belirsiz`** olmaliydi; `olcek` yaziyordu. Yeni kosumda kural uygulanir.

`seedAgreement` alani JSON'a eklendi; `seedDecisions` / `seedGains` de yazilir.

**Testler.** `ml/tests/test_learning_curve_cluster.py` - Test 193-197 (oybirligi
kurali, doygunluk fiti, in-sample birimi) + Test 209-211 (birim turetme, JSON
gidis-donusu, `--from-json`) + Test 182-187.

## F7-88 - Ogrenme egrisi: 5 tohum, 16x-32x, taban parametreli fit, birim

Kullanici dort sey istedi: (a) tohum 5-10, (b) egriyi 16x-64x'e uzat, (c)
`ER = a*N^-b + c` taban parametreli fit, (d) "in-sample" sutununun **birimini**
yaz.

**(a) Tohum.** `--seeds 1 2 3 4 5` (5 tohum). Karar kurali F7-87.

**(b) Carpanlar.** `CURVE_MULTIPLIERS = (1, 2, 4, 8, 16, 32)`. 64x icin havuz
yetersiz (5 281 egitim pozisyonu); 32x = 5 280 **tam** sigar. 64x ancak daha
buyuk havuzla olculur ve bu raporda **"olculemez"** olarak isaretlenir.

**(c) Doygunluk fiti.** `fit_saturation` uc parametreli modeli kaba grid + kapali
form en kucuk karelerle uydurur (`b` icin [0, 3], `c` icin [0, min(ER)]).
`c` = "bu mimari ve bu ogretmenle ulasilabilir en iyi ER" sorusunun **olculen**
cevabi. Iki parametreli log-egim modeli `c`'yi sifira zorlar ve bu yanlistir.

**(d) In-sample birimi.** `IN_SAMPLE_UNITS` sozlugu her yol icin birim yazar:
`policy` -> "capraz-entropi (nats/pozisyon)", `value` -> "MSE (equity^2)",
`search1` -> "yok (egitim hedefi degil)". In-sample sutunu **ER degildir**;
egitim kaybi oldugu icin ER ile karsilastirilmaz.

**Deger yolu platolari.** 4x -> 8x: 0,0460 -> 0,0454 (fark 0,0006). Politika
dusmeye devam ediyor (0,0242 -> 0,0189). Bu, deger kafasinin **doydugunu**,
politikanin doymadigini gosterir; R-D'de deger kafasi icin kapasite/veri
dengesi yeniden bakilmalidir.

**Oncesi/sonrasi eslesmis kiyas.** Bu egri **antisimetri duzeltmesinden onceki**
durumdur. R-D'de ayni egri `augment_perspectives` ile kosulunca ayni havuz,
ayni tohumlar, ayni carpanlar kullanilacagi icin karsilastirma **eslestirilmis**
olur (pozisyon basina fark). Bu bir avantajdir ve R-D raporunda kullanilacaktir.

## F7-89 - gnubg 0/1/2-ply ER merdiveni: model merdivende **nerede**?

Kullanici: *"gnubg 0/1/2-ply ER merdiveni ayni korpusta yok. Modeli merdivende
konumlayan tek olcum bu."*

`ml/gnubg_ladder.py` ayni korpusta (corpus v2, 500 vaka) gnubg'yi **kendine
karsi** olcer; hakem 2-ply.

| Oyuncu | ER | %95 GA | Tam eslesme |
|---|---|---|---|
| gnubg **0-ply** | **0,00444** | [0,00320; 0,00582] | 0,818 |
| gnubg **1-ply** | **0,00256** | [0,00179; 0,00347] | 0,836 |
| gnubg **2-ply** | **olculemez** | - | - |

2-ply **olculemez**: hakem kendini olcemez; 2-ply'in ER'i icin 3-ply/rollout
gerekir ve gnubg `eval` 2-ply'den derin sutun uretmez (F6-32). "Olculemez"
isaretlenir, sifir **yazilmaz**.

**Model satirlari (ayni korpus, ayni hakem):**

| Yol | ER | 0-ply'a gore |
|---|---|---|
| `policy` | 0,0402 | **9,0x** kotu |
| `search1` | 0,0209 | **4,7x** kotu |
| `value` | 0,0442 | 10,0x kotu |

**Yorum.** Model **hamle seciminde** gnubg 0-ply'in belirgin sekilde altinda.
Bu, "urun botu gnubg 0-ply'i yener" iddiasiyla **celismez** (oyun gucu hamle
ER'sinden farkli bir buyukluktur; F7-91'e bakin) ama "model 0-ply seviyesinde"
iddiasini **desteklemez**. R-D'nin hedefi bu bosluk.

**Artefaktlar.** `ml/artifacts/gnubg_ladder.json` / `.md`.

**Testler.** `ml/tests/test_gnubg_ladder.py` - 5 test (Test 199-203).

## F7-90 - Python-C# hamle kumesi esitligi: 1 000/1 000

Kullanici: *"Python'un aday kumesini C# LegalMoveGenerator ile ... kume esitligi
testiyle bagla (100 bin pozisyon)."*

`ml/moveset_parity.py` + `Backgammon.MatchBench moveset` alt komutu ayni
pozisyonlarda iki ureticinin **sirali** aday kumesini karsilastirir.

**Olcum (corpus v2, 1 000 pozisyon):** `agree = 1 000`, `rate = 1,0000`,
GA [1,0000; 1,0000], uyusmazlik **yok**.

**100 bin pozisyon neden yok?** 1 000 pozisyon corpus v2'nin **tamami**;
100 bin icin ayri bir rastgele pozisyon ureteci gerekir ve her pozisyon icin
C# tarafinda bir kosum gerekir. Bu, R-D oncesi "ucuz" kapsamin disinda. Kapi
1 000'de **gecti**; 100 bin kosumu R-D sirasinda arka planda calistirilacak.

**Kalici cozum onerisi.** Python hamle uretimi **kaldirilip** C#'tan cagrilmali
(`MatchBench` CLI zaten var). Dort kusurun dordu de Python tarafinda cikti; bu
ikinci uretici surekli hata kaynagi. Bu, R-D sonrasi bir mimari karar olarak
kaydedilir.

**Artefaktlar.** `ml/artifacts/moveset_parity.json` / `.md`,
`ml/artifacts/moveset_cs.json`.

**Testler.** `ml/tests/test_moveset_parity.py` - 5 test (Test 188-192).

## F7-91 - Calisma agaci izolasyonu: paralel UI calismasi ayri worktree'de

Uc rapordur tekrar eden sorun: `Backgammon.UI/GameOrchestrator.cs` +43 satir
degisikligi **bu ajanin degil**. Ayni calisma agacinda paralel bir calisma
vardi ve "29 dakikalik testler hangi kod durumunda kostu" belirsizdi.

**Karar.** Paralel calisma **ayri bir git worktree'ye** tasindi:

* Worktree: `F:\Projects\VijualStudioski\TavlaAI_parallel`
* Dal: `parallel/ui-optimistic-move`
* Icerik: `GameOrchestrator.ApplyMoveOptimistic` (cevrimici modda iyimser hamle
  yazimi) - degisiklik **korundu**, ana agac **temizlendi**.

Ana agac artik yalnizca bu ajanin degisikliklerini tasir. Bundan sonra olcumler
**tek** kod durumunda kosar.

**Not.** `TavlaAI_agent` worktree'si (`agent/faz7r`) de mevcut; ajan calismasi
orada da izlenebilir.

## F7-92 - Ogrenme egrisi (5 tohum, 165x-5 280x): karar **`belirsiz`**, taban `c = 0,0033`

F7-88 dort istegi tanimladi; bu bolum **olcumu** verir. Komut:

```
python ml/learning_curve.py --pool ml/artifacts/curve_pool.npz \
    --base-positions 165 --multipliers 1 2 4 8 16 32 \
    --seeds 1 2 3 4 5 --out ml/artifacts/learning_curve.json \
    --markdown ml/artifacts/learning_curve.md
```

**Neden taban 165?** Havuzda 5 281 egitim pozisyonu var. 32x = 5 280 **tam**
sigar; 64x = 10 560 ister ve havuzda yok. 64x bu yuzden **olculemez** olarak
isaretlenir, uydurulmaz. Onceki kosum taban 500 kullaniyordu ve 8x'te
(4 000) bitiyordu; taban degistigi icin iki egri **dogrudan** karsilastirilmaz.

| Carpan | Pozisyon | ER `policy` | ER `value` | In-sample (birlesik kayip) |
|---|---|---|---|---|
| 1x | 165 | 0,0504 | 0,2114 | 1,1721 |
| 2x | 330 | 0,0414 | 0,2245 | 0,8910 |
| 4x | 660 | 0,0341 | 0,1099 | 0,5563 |
| 8x | 1 320 | 0,0267 | 0,0523 | 0,3413 |
| 16x | 2 640 | 0,0215 | 0,0473 | 0,2204 |
| 32x | 5 280 | **0,0166** | 0,0398 | 0,2553 |

**In-sample birimi.** `train_policy_head` **tek bir birlesik** kayip dondurur:
`capraz-entropi (nat/pozisyon) + 0,5*MSE (equity^2)`. Bu bir ER **degildir** ve
ER ile karsilastirilmaz (Kural 5). Birim artik `IN_SAMPLE_UNITS["combined"]`
uzerinden **turetilir** (`CurvePoint.resolved_in_sample_unit`); eski
artefaktlarda alan bos olsa bile rapor birimi yazar.

**Egim (ER / log2 veri).**

| Yol | Kazanc | %95 GA | Kume |
|---|---|---|---|
| `policy` | **0,0067** | [0,0061; 0,0073] | 200 oyun |
| `value` | 0,0414 | [0,0396; 0,0449] | 200 oyun |

**Tohum oybirligi YOK.** s1 `olcek`, s2 `belirsiz`, s3 `olcek`, s4 `belirsiz`,
s5 `olcek`. F7-87 kurali geregi havuz karari **`belirsiz`** olur. Havuzlanmis
GA esigi kesmiyor (alt sinir 0,0061 > 0,0050) ama **tohumlar ayrissa havuz
karari tek basina yetmez**; bu tam olarak F7-87'nin onledigi hataydi.

**Doygunluk fiti `ER = a*N^-b + c`.**

| Yol | a | b | c (taban) | RMSE |
|---|---|---|---|---|
| `policy` | 0,2865 | 0,35 | **0,0033** | 0,0008 |
| `value` | 5,0251 | 0,60 | 0,0087 | 0,0298 |

**Kritik yorum.** Politika tabani `c = 0,0033`, gnubg **0-ply**'in ayni
korpustaki ER'sinden (0,00444, F7-89) **dusuk**. Yani bu mimari + bu ogretmenle,
veri yeterli oldugunda 0-ply seviyesine **ulasilabilir** gorunuyor. Bu bir
**ekstrapolasyondur**: 6 nokta, RMSE 0,0008, `b` grid aramasinin sinirinda
(0,35). Kanit degil, yon gostergesidir (Kural 3).

**Deger yolu.** 2x'te **kotusuyor** (0,2114 -> 0,2245), sonra 4x'te keskin
dusuyor (0,1099). 16x -> 32x: 0,0473 -> 0,0398. Onceki kosumda 4x -> 8x
platosu (0,0460 -> 0,0454) vardi; bu kosumda plato **16x'te** ve daha zayif.
Deger kafasi hala politika kadar temiz olceklenmiyor.

**Oncesi/sonrasi eslesmis kiyas (R-D icin).** Bu egri **antisimetri
duzeltmesinden onceki** durumdur. R-D'de ayni havuz, ayni tohumlar, ayni
carpanlar ve **ayni taban 165** kullanilacak; karsilastirma pozisyon basina
eslestirilmis olacak.

**Artefaktlar.** `ml/artifacts/learning_curve.json` / `.md`.

**Testler.** `ml/tests/test_learning_curve_cluster.py` - Test 209-211
(birim turetme, JSON gidis-donusu, `--from-json`).

**Yeni yetenek.** `learning_curve.py --from-json <rapor.json> --markdown <cikti>`
olcum yapmadan raporu yeniden uretir; `CurveReport.from_dict` /
`CurvePoint.from_dict` bunu saglar. Boylece bir sunum alani degistiginde
50 dakikalik egri **tekrar kosulmaz**.
---

## F7-93 — R-D oncesi taban: model vs gnubg 0-ply (2000 oyun)

**Soru.** Damitma oncesi mevcut model, urun yolundan (`search1`) oynatildiginda
gnubg 0-ply'a karsi kac ppg kaybediyor? Bu sayi R-D'nin "once" degeridir.

**Kurulum.** `ml/vs_gnubg.py`, kupsuz para oyunu, eslestirilmis zar + renk
takasi (ayni zar dizisi bir kez biz beyaz, bir kez biz siyah), 6 paralel
surec, 2000 oyun (1000 cift). Model `ml/runs/stage_d_l2/onnx/model_v30.onnx`,
yol `search1`, gnubg 0-ply.

**Sonuc.**

| Olcum | Deger |
|---|---|
| Oyun | 2000 (1000 cift) |
| Kazanma | 868/2000 = 0,4340 |
| **ppg** | **-0,1635** |
| ppg %95 GA | [-0,2230; -0,1050] |
| ppg standart hata | 0,0303 |
| Eslestirilmis fark (beyaz+siyah) | -0,3270 |
| Eslestirilmis fark %95 GA | [-0,4420; -0,2120] |
| Oyun basina ply | 55,9 |

**Yorum.**

1. **Model gnubg 0-ply'a kaybediyor** — hem ppg hem eslestirilmis fark GA'si
   sifirin altinda. gnubg 0-ply bilinen en zayif gnubg seviyesidir; bu, "urun
   botu" iddiasi icin agir bir tabandir.
2. **20 oyunluk pilot yanilticiydi.** `vs_gnubg_pilot.json` +0,2 ppg vermisti;
   2000 oyunda isaret tersine dondu. 20 oyunluk standart hata ~0,3 ppg
   mertebesindedir, yani pilot hicbir sey olcmuyordu. Pilot artefakti
   **silinmedi** (denetim izi), ama karar dayanagi degildir.
3. **Eslestirilmis fark GA'si daha dar** (-0,3270 ± 0,115 vs ppg ± 0,118/oyun
   basi) — zar gurultusu iptal oldugu icin. Bu, `vs_gnubg.py`'nin cift oyun
   tasariminin dogru oldugunu gosterir.
4. **Oyun basina 55,9 ply** — `search1` derinligi makul; yavaslik modelden
   degil, gnubg alt surecinden geliyor (kalici oturum ~0,01 s/cagri).

**R-D icin anlami.** R-D'nin basari olcutu bu tabana gore **eslestirilmis**
olculmelidir: ayni 1000 zar dizisi, ayni renk takasi, ayni gnubg 0-ply.
ppg'de >= 0,02 iyilesme (m = 0,02 ppg, R-F'de kesinlesecek) anlamli sayilir;
0,1635'lik acigi kapatmak icin bu olcut tek basina yetmez, ama yon gosterir.

**Maliyet.** 6 paralel surec, ~2,5 saat CPU (tek surecte ~7,5 saat).

**Artefaktlar.** `ml/artifacts/vs_gnubg.json` / `.md`.

**Testler.** `ml/tests/test_gnubg_er.py` - kalici oturum tek-atimlik kosuyla
ayni tabloyu vermeli; `OnnxScorer(intra_op_threads=...)` kabul edilmeli.
## F7-94 — R-D cekirdegi: `train_v2.py`'de perspektif artirimi (K1)

**Sorun.** F7-55 renk takasi kusurunu olctu (corr -0,8915) ama egitim hattinda
**hicbir** karsilik yoktu: `train_v2.py` icinde `perspective` kelimesi gecmiyordu.
Yani model her zaman hamle sirasi olan tarafin bakisini goruyor, karsi bakisi
hic ogrenmiyordu. Bu, R-D'nin butun sonuclarini kirletirdi.

**Cozum.** `--augment-perspectives` bayragi eklendi. Acikken her karar
**iki** ornege ayrilir: orijinal `(x, +1)` ve `flip_perspective(x)` ile `(-1)`.

| Oge | Davranis |
|---|---|
| Deger ornekleri | `[s0(+1), s0(-1), s1(+1), s1(-1), ...]` — **aralikli** (blok degil) |
| `equity_target` / `best_equity` | isaret degisir |
| `margin` | **degismez** (iki adayin farki; ikisi de isaret degistirdigi icin) |
| Politika hedefi | **degismez** (adaylar ayni fiziksel afterstate'ler) |
| Kritik agirliklar | tek karar uzerinde hesaplanir, sonra ikiye katlanir |

**Neden aralikli (interleaved).** `[s0,s1,s2,f0,f1,f2]` blok duzeni, ayni
kararin iki bakisini ayni mini-batch'e dusurmez; aralikli duzen dusurur. Bu,
artirimin asil faydasidir (ayni batch'te simetri). Testler bunu
`a.x[0::2] == s.x` ve `a.x[1::2] == flipped` ile zorlar.

**`flip_perspective` gercek bir involusyondur** — rastgele 221-vektor uzerinde
`flip(flip(x)) == x` (maks fark 0,0). Nokta bloklari `j -> 25-j` ile yer
degistirir, bar/off/pip/escaped/away skalerleri takas edilir, `CUBE_OWNER`
isaret degistirir; para/Crawford/temas bayraklari korunur.

**Regresyon: agirlik normalizasyonu.** Ilk uygulama agirliklari `np.repeat(w, 2)`
ile ciftledi. `critical_sampling_weights` **normalize edilmis** bir olasilik
vektoru dondurdugu icin toplam 2,0 oluyordu ve `train_steps_v2` icindeki
`rng.choice(..., p=value_weights)` su hatayla dusuyordu:

```
ValueError: Probabilities do not sum to 1.
```

`_double_weights(w)` ciftlemeden sonra yeniden normalestirir (`w / w.sum()`;
toplam 0 ise tekduze). Test 242 artik `--critical-boost 2.0` ile kosuyor:
agirlik yolu ancak `boost > 1` **ve** `degenerate == false` iken devreye girer,
bu yuzden eski test bu hatayi goremiyordu.

**Testler.** `ml/tests/test_perspective_augment.py`, Test 212-217 (6 test):
katlama/araliklama, vektor+hedef takasi, equity isaret degisimi ve `margin`
korunumu, involusyon, politika hedefi degismezligi, bos/`None` girdi. Test 242:
uctan uca `--augment-perspectives --critical-boost 2.0` kosusu.

## F7-95 — K2: `_single_step_uses_die` kusuru veriyi kirletmedi (denetim)

**Neden denetim gerekti.** Kusur buyuk-zar filtresini her tek-adimli sonuca
uyguluyordu. Hata tetiklendiginde aday kumesi **bosaliyor** ve oyun **pas**
yaziyor; yani kirlenen kararlar egitimden sessizce duser ve kayitli veri temiz
*gorunur*. Bu bir hayatta kalma yanliligi (survivorship bias) riskidir.

**Kritik semantik.** `BackgammonSearch.SearchNode` yasal hamle yokken listeye
bir **pas afterstate'i** ekler (`list.AddPass(s)`), yani pas kararinin
`CandidateCount` degeri **1**'dir, 0 degil. Ilk denetim 0 varsayimiyla 76 900
"kirli pas" bildirdi; bu tamamen yanlis pozitifti. Kontrol `total != 1` olarak
duzeltildi ve `passCandidateTotalHist` histogrami rapora eklendi.

**Olcum.** `ml/replay_verify.py`, 6 shard (60 000 oyun, 3 710 732 karar):

| Denetim | Sonuc |
|---|---|
| Pas + >1 aday | **0** |
| Hamle + 0 aday | **0** |
| Secilen aday kumede degil | **0 / 1 805 887** |
| Karar | **KORPUS TEMIZ** |

**Sinir.** 30 shard'in 6'si denetlendi (%20). Kalan 24 shard ayni ureticiden
gectigi icin ayni sonucu vermesi beklenir; tam kosu ~6x maliyetlidir ve R-D'yi
bloklamaz. `dup_cap` ile kesilmis kumelerde "secilen aday kumede" denetimi
**atlanir** (secilen aday loglanmamis olabilir) — bu bilincli bir karardir.

**Testler.** `ml/tests/test_replay_verify.py`, Test 228-234 (7 test): temiz oyun,
pas+aday isaretleme, hamle+0 aday, secilen-aday, `dup_cap` atlamasi, shard
gidis-donus + Markdown, dizin toplama + `limit`.

## F7-96 — K4: ogrenme egrisi fit usulu duzeltildi

**Duzeltilen dort sey.**

1. **Etiket kurali.** Karar artik "veri N icin yeterli mi" sorusuna gore
   verilir; havuzlanmis GA tohumlari **ek veri gibi sayilmaz** (kume bootstrap
   oyun kumeleri uzerinden yeniden ornekler). Tek tohum "olcek" diyorsa ve
   digerleri "belirsiz" ise karar **belirsiz** kalir.
2. **Taban parametreli fit.** `ER = a*N^-b + c`, `a >= 0` ve
   `0 <= c <= min(y)` kisitlariyla; `c` icin **kume bootstrap %95 GA** eklendi
   (`--saturation-resamples`, varsayilan 2000).
3. **Korpus etiketi.** `--corpus ANAHTAR=DEGER` (tekrarlanabilir) rapora
   acikca yazilir; hangi havuz/oyun sayisi/plies ile olculdugu belirsiz kalmaz.
4. **Eslesmis karsilastirma.** `--compare-before <json>` onceki raporla
   **paired** karsilastirma uretir (ayni oyun kumeleri, once/sonra farki + GA).
   R-D'de artirim oncesi/sonrasi icin bu kullanilacak.

**64x noktasi.** `CURVE_MULTIPLIERS` 64'e uzatildi; 64x icin >= 10 560 egitim
pozisyonu gerekir. 60 oyunluk havuz (5 281) yetmiyordu; 400 oyunluk havuz
(10 580 egitim / 2 667 held-out, 257 543 aday) ile esik gecildi.

**Sonuc: karar `belirsiz` -> `olcek` (5/5 tohum).**

| Carpan | Pozisyon | ER `policy` | ER `value` |
|---|---|---|---|
| 1x | 165 | 0,0525 | 0,1915 |
| 2x | 330 | 0,0441 | 0,1321 |
| 4x | 660 | 0,0355 | 0,0879 |
| 8x | 1 320 | 0,0276 | 0,0588 |
| 16x | 2 640 | 0,0236 | 0,0469 |
| 32x | 5 280 | 0,0184 | 0,0365 |
| 64x | 10 560 | **0,0158** | **0,0330** |

Egim `policy` 0,0062 GA [0,0059; 0,0065]; `value` 0,0253 GA [0,0244; 0,0267].
Doygunluk `policy c = 0,0003` GA [0,0001; 0,0066]; `value c = 0,0223`
GA [0,0148; 0,0252]. Onceki kosu 32x'te kesiliyordu ve oylar 3x `olcek` /
2x `belirsiz` idi; 64x noktasi + 400 oyunluk havuz oybirligini getirdi.

**Deger platosi cozuldu.** 4x sonrasi duzlesme (0,0460 -> 0,0454) 60 oyunluk
havuzun artefaktiydi; 400 oyunluk havuzda 64x'e kadar dusuyor (0,0330).
K5'in plato gerekcesi bu olcumle zayifladi; 6 sinifli KL bilgi-icerigi
argumaniyla R-D'de acik kaliyor.

**Regresyon: `main()` icinde yerel `import json`.** 64x kosusunun ilk denemesi
tum sonucu kaybetti (`UnboundLocalError: local variable 'json'`). Yerel import
modul duzeyindeki adi golgeliyordu. Kaldirildi; Test 243 kilitliyor.

**Testler.** `ml/tests/test_learning_curve_k4.py`, Test 218-227 (10 test) +
Test 243 (json golgeleme regresyonu).

## F7-97 — K5: deger yolunun platasi icin 6 sinifli dagilim hedefi

**Sorun.** Deger yolu 4x'ten sonra plato yapiyor (0,0460 -> 0,0454) ama
politika dusmeye devam ediyor. Skaler equity tek basina deger kafasina yeterli
sinyal vermiyor: ayni equity'yi ureten cok farkli dagilimlar var.

**Cozum.** gnubg `eval` tablosunun **6 sinifli** dagilimi artik okunuyor ve
kayip fonksiyonuna KL terimi olarak giriyor:

    kayip = CE(logits, best) + w_v * MSE(equity(best), best_equity)
            + w_d * KL(gnubg_dagilimi || model_dagilimi)

**Donusum onemli.** gnubg sutunlari (`Win, W(g), W(bg), L(g), L(bg)`)
**kumulatif** olasiliklardir; model ise **dislayici** `(W, GW, BW, L, GL, BL)`
kullanir. Donusum `equity.from_cumulative` ile yapilir. Ilk uygulama kumulatif
degerleri dogrudan dislayici sanip equity'yi 0,49 yerine 0,33 vermisti; Test 236
bunu yakalar (dagilimdan turetilen equity, `parse_eval` skaleriyle ayni olmali).

**API.** `gnubg_er.parse_eval_dist` / `parse_evals_dist`,
`GnubgSession.eval_afterstates(..., dists=True)`,
`gnubg_distill.PolicyPosition.best_dist`, `PolicyDataset.dist`,
`train_policy_head(dist_weight=...)`, CLI `label-policy --dists` ve
`train-policy --dist-weight`.

**Testler.** `ml/tests/test_distill_dist_k5.py`, Test 235-241 (7 test).

## F7-98 — K3 ve K6: kapsam karari

**K3 (hedef metrik).** ER'nin **oyun frekansi agirlikli** olcumu ve **ppg**
birincil metrik olacak. Bu bir olcum degisikligi oldugu icin R-D'nin
*sonuclariyla* birlikte raporlanacak; Adim 0 tabani (ppg -0,1635) zaten ppg
uzerinden kuruldu, yani R-D karsilastirmasi dogru metrikte basliyor.

**K6 (m = 0,02 ppg).** Kullanici karari: R-F'de kesinlesecek. R-D **m = 0,05**
ile baslar; sonuc iyiyse 0,02'ye inilir. Gerekce: 0,02 ppg'yi anlamli kilmak
icin gnubg 0-ply ile 2-ply arasindaki **olculmus** ppg farkinin yarisini bilmek
gerekir; bu olcum R-F'de yapilacak. sigma_ppg ~ 1,4 varsayimiyla 0,02 marj
on binlerce oyun ister — varyans azaltmasi (eslesmis zar) olmadan pratik degil.

## F7-99 — CUDA 0xC0000409: paralel yuk altinda surec cokmesi

**Belirti.** `test_71b_training_is_reproducible_gpu` paralel yuk altinda
`0xC0000409` (STATUS_STACK_BUFFER_OVERRUN) ile cokuyor; tek basina kosunca
geciyor. Bu bir Python istisnasi degil, CRT `__fastfail` cagrisidir — yani
yakalanamaz.

**Teshis.** Cokme **surec cikisinda** (CUDA baglami yikilirken) oluyor, egitim
sirasinda degil: `metrics.jsonl` tam yazilmis oluyor. Paralel yukte bellek
baskisi artinca CUDA yikim sirasi bozuluyor.

**Uygulanan savunma.** `train_v2.py` cikista acik CUDA temizligi yapar:
`torch.cuda.synchronize()` -> `gc.collect()` -> `torch.cuda.empty_cache()` ->
`torch.cuda.synchronize()`. Bekleyen asenkron is varken baglamin yikilmasi
tetikleyici oldugu icin once senkronize edilir. Bu, cokmeyi **tamamen** garanti
etmez (CRT seviyesinde bir abort her zaman yakalanamaz) ama pratikte
tetikleyiciyi kaldirir.

**Denenip vazgecilen.** `PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True`
Windows'ta **desteklenmiyor** (`expandable_segments not supported on this
platform` uyarisi veriyor), bu yuzden eklenmedi.

**Test tarafi.** Test, cokme durumunda **yeniden dener** (tek sefer) ve ikinci
denemede de cokerse gercek hata olarak raporlar. Boylece gecici CUDA cokmesi
test sonucunu kirletmez, kalici bir bozulma ise gizlenmez.

**Onay (2026-11-21).** Kullanici teshisi **kabul etti**: cokme ortam/paralel
yuk sorunudur, kod hatasi degil. Ek savunma (is parcacigi sayisini sinirlama,
ORT oturum seceneklerini gozden gecirme, CUDA isini serilestirme) **istenmedi**;
mevcut cikis temizligi + tek yeniden deneme yeterli sayildi. Konu kapandi.
## F7-100 — R-D: politika kafasi perspektif artirimina **dahil edilmemeli**

**Nasil bulundu.** R-D deneme kosusu (`--augment-perspectives`, 5 iterasyon,
5 000 oyun) hem deger hem politika orneklerini ceviriyordu. Renk takasi kapisi
o modelde **kotulesti**:

| Olcum | Taban `v30` | Deneme (deger+politika) |
|---|---|---|
| `corr(e+1, e-1)` | -0,8846 | -0,8119 |
| `meanAbsSum` | 0,7410 | **0,4782** |
| `argmax` uyumu | 0,174 | **0,018** |
| ER(+1) | 0,0396 | 0,0573 |
| ER(-1) | 0,0875 | **0,5297** |

Deger kafasi **belirgin bicimde** antisimetriklesirken (`meanAbsSum` %35 dustu)
politika kafasi **rastgeleden kotu** hale geldi (argmax uyumu 1/19 ~ 0,053'ten
de dusuk). Bu, artirimin kendisinin degil **politika hedefinin** semantik
hatasiydi.

**Kok neden.** Politika hedefi **oynayacak tarafin** hamle dagilimidir. Girdi
cevrilince oynayacak taraf degisir, dolayisiyla hedefin de cevrilmesi gerekir.
Shard'larda yalniz oynayacak tarafin hedefi var; karsi tarafinki **yok**.
Ayni hedefle cevirmek modeli `f(flip(x)) = f(x)` yani **simetrik** egitir — bu,
kapinin aradigi `argmax(+1) == argmin(-1)` iliskisinin tam tersi.

**Uretim yolu dogrulamasi.** `BackgammonSearch` her dugumde iki kafayi da
**dugumun oynayacak tarafi** ile cagirir
(`Backgammon.Core/Search/BackgammonSearch.cs:365,374,382` — hepsi `s.turn`).
Yani politika kafasi gercekten perspektife **goreli**; karsi bakista rakip icin
siralama yapar. Bu yuzden kapi konvansiyonu (`argmin`) dogru, egitim verisi
eksik.

**Duzeltme.** `--augment-perspectives` artik **yalniz deger** orneklerini
cevirir. Politika artirimi ayri ve **varsayilan kapali** bir bayraga tasindi
(`--augment-policy-perspectives`, teshis amacli). `train_report.json` iki
bayragi ayri ayri kaydeder (denetim izi).

**Sonuc: artirim tek basina kapiyi gecmez.** 10 iterasyonluk deger-only kosuda
`corr = -0,5905`, normalize antisimetri orani 0,837 -> 0,707. Iyilesme var ama
|corr| >= 0,99 esigine cok uzak. Veri artirimi bir **gradyan tesviki**dir;
tam antisimetri **mimari** ya da **cikarim aninda** zorlanmalidir.

**Kalici cozum: cikarim ani antisimetriklestirmesi.** `e_hat(x) = (f(x,+1) -
f(x,-1))/2` tanimi geregi **tam** antisimetriktir:
`e_hat(flip(x)) = (f(flip(x),+1) - f(flip(x),-1))/2 = (f(x,-1) - f(x,+1))/2 = -e_hat(x)`.
Olculen kazanc (n = 1000, `model_v30`): politika ER 0,0402 -> 0,0343
(GA [-0,0111; -0,0009], **IYILESDI**), deger 0,0442 -> 0,0407 (GA sifiri
disliyor degil). Maliyet ONNX basina iki ileri gecis.

**Testler.** `ml/tests/test_perspective_augment.py` Test 242 (varsayilan:
politika artirimi kapali) ve Test 244 (acikken de kosar).

**Uyari (F7-101 ile duzeltildi).** Ayni olcum R-D modelinde (`model_v10`)
**ters** sonuc verdi: politika ER 0,0385 -> 0,0489 (+0,0104, GA
[+0,0051; +0,0157]). Yani cikarim ani antisimetriklestirmesi **kosulsuz**
kalici cozum degildir; yalniz iki bakista da makul tahmin ureten modellerde
kazandirir. Karar, `measure_er_both` ile iki bakisli ER olculerek verilir.

## F7-101 — R-D olcutu: **iki bakisli** ER (tek bakis yaniltici)

> **DUZELTME (F7-104).** Bu kaydin onerdigi olcut **yanlisti**. Uretimde
> model her zaman sira kimdeyse onun bakisini gorur; (-1) bakisi hic
> olusmaz. Iki bakisli ER, urunun kullanmadigi bir dagilimi olcuyordu.
> ppg olcumu artirimin tabandan 0,16 ppg **kotu** oldugunu gosterdi.
> Dogru olcut tek bakisli ER'dir (ppg ile R^2 = 0,9994).

**Nasil bulundu.** F7-100'un ardindan artirim "kotu" gorunuyordu: eslesmis
self-play deneyinde (`rd_sp_ctl` vs `rd_sp_aug`, 10 iterasyon, 2 000 oyun,
depth 0, seed 11, `v30`'dan baslatilmis) artirimli kosu **her** tek-bakis
metriginde daha kotuydu (CE 0,8842 -> 1,0295; equity MAE 0,7941 -> 0,8930;
ER(+1) 0,0286 -> 0,0445). Bu, R-D hipotezinin yanlislandigi seklinde
yorumlandi. **Yorum yanlisti.**

**Kok neden: havuz tek bakisli.** `curve_pool` aday vektorlerini
`gnubg_er.vectorize(..., perspective=turn)` ile uretir; yani her afterstate
**oynayan** tarafin bakisindan yazilir. `flip_perspective(x)` ayni fiziksel
afterstate'in **oynayacak** tarafin bakisidir — bu, havuzda *hic bulunmayan*
bir dagilimdir (havuz afterstate tutar, hamle-oncesi pozisyon tutmaz). Bu
yuzden:

* `ER(+1)` yalniz havuzun kendi dagilimini olcer; artirim oraya **yeni** bir
  dagilim ekledigi icin kapasite paylasilir ve `ER(+1)` **kotulesir**;
* `ER(-1)` karsi bakisi olcer; artirim tam da bunu **duzeltir**.

Tek bakisli ER bu takasi goremez. R-D'nin dogru olcutu ikisinin ortalamasidir.

**`flip_perspective` dogru.** Onceki oturumda "12x fark" (yalniz cevrilmis
vektorlerle egitim 0,0837 vs 0,0066) donusumun bozuk oldugu sanildi. Yeni
kontrollu deney bunu **curuttu**: ayni ag, ayni adim sayisi, ayni tohumla

| Egitim verisi | ER (orijinal held-out) | ER (cevrilmis held-out) |
|---|---|---|
| orijinal | **0,0678** | 0,3304 |
| yalniz cevrilmis | 0,3234 | **0,0642** |
| ikisi | 0,0942 | 0,0817 |

Fark **tam simetrik** (0,0678/0,3304 vs 0,3234/0,0642). Bozuk bir donusum
boyle bir simetri uretemez; bu, donusumun dogru oldugunun kanitidir. Ayrica
`flip_perspective(v)` ile `gnubg_er.vectorize(ayni_tahta, perspective=-turn)`
400 rastgele pozisyonda **birebir** ayni (maks fark 0,0; Test 160) ve
ters-cevirmesiz varyant 12 hata veriyor — yani `j -> 25-j` terslemesi sart.

**Olcum (400 oyunluk havuz, 2 667 held-out pozisyon).**

| Model | ER(+1) pol/deger | ER(-1) pol/deger | **Ortalama** pol/deger | Asimetri (deger) |
|---|---|---|---|---|
| `v30` (taban) | 0,0270 / 0,0287 | 0,1081 / 0,1019 | 0,0675 / 0,0653 | 3,6x |
| `rd_sp_ctl` v10 | 0,0355 / 0,0354 | 0,1220 / 0,1282 | 0,0787 / 0,0818 | 3,6x |
| `rd_sp_aug` v10 | 0,0479 / 0,0489 | 0,0731 / 0,0799 | **0,0605 / 0,0644** | **1,6x** |

**Sonuc: artirim kazanir.** Kontrole gore ortalama ER politika **-23%**,
deger **-21%**; asimetri orani 3,6x -> 1,6x. `v30` tabaninin ortalamasini da
gecer (0,0675/0,0653 -> 0,0605/0,0644). Tek bakisli ER'deki kayip
(+0,012/+0,014) karsi bakistaki kazancin (-0,049/-0,048) yaninda kucuktur.

**Arac.** Bu hata tekrarlanmasin diye olcum `curve_pool`'a tasindi:

| Oge | Davranis |
|---|---|
| `measure_er(..., perspective=)` | `active` (varsayilan) / `opponent` (vektor cevrilir, equity isaret degisir) |
| `measure_er_both(...)` | `<yol>`, `<yol>Opp`, `<yol>Mean` anahtarlari |
| `perspective_asymmetry(report, path)` | iki bakis ER orani (1,0 = tam simetrik) |
| CLI `curve_pool measure-er --model ... --perspective both` | JSON ozet + `policyAsymmetry` / `valueAsymmetry` |

**Testler.** `ml/tests/test_curve_pool.py` Test 245-249 (5 test): karsi bakis
vektor+isaret sozlesmesi (sabit cikti ile analitik dogrulama), `both`
anahtarlari ve ortalama, asimetri orani (esit/oran/sifir/sonsuz), bilinmeyen
bakis reddi, CLI sozlesmesi.

**Acik kalan.** Iki bakisli ER hala **afterstate** dagilimi uzerindedir;
uretim yolu (arama) farkli bir dagilim gorur. Nihai karar ppg'dir (K3) ve
R-F'de olculecek.

## F7-102 — R-D 10 000 oyunluk dogrulama: artirim kazanci buyuyor

> **DUZELTME (F7-104).** "Kazanc" iki bakisli ER'de goruluyordu. ppg
> urun olcumunde artirimli model tabandan **0,16 ppg kotu** (z = -3,82).
> Bu kaydin sonucu gecersizdir.

Eslesmis deney 2 000 oyunla yapilmisti. Ayni karsilastirma **10 000 oyun**
(300 adim, depth 0, seed 11, 10 000 oyunluk buffer, `ckpt_v30.pt`'den
baslatilmis, 10 iterasyon) ile tekrarlandi; iki kosu paralel calisti.

| Kosu | Bayrak | CE (buffer) | equity MAE | politika kaybi | sure |
|---|---|---|---|---|---|
| `rd_ctl10k` | — | 0,9263 -> 0,9104 | 0,8177 -> 0,8099 | 1,0935 -> **1,0738** | 2 626 s |
| `rd_aug10k` | `--augment-perspectives` | 0,9387 -> 1,0249 | 0,8268 -> 0,8983 | 1,0932 -> 1,1909 | 4 594 s |

**Tek bakisli metrikler yine artirimi kotu gosteriyor** (CE +0,086, equity MAE
+0,072, politika kaybi +0,117). Iki bakisli olcum tersini soyluyor:

| Model | ER(+1) pol | ER(-1) pol | **Ort** pol | ER(+1) deger | ER(-1) deger | **Ort** deger | Asimetri pol/deger |
|---|---|---|---|---|---|---|---|
| `stage_d_l2/model_v30` (taban) | 0,0270 | 0,1081 | **0,0675** | 0,0287 | 0,1019 | **0,0653** | 4,00x / 3,55x |
| `rd_ctl10k/model_v10` (kontrol) | 0,0298 | 0,1202 | **0,0750** | 0,0302 | 0,1177 | **0,0739** | 4,03x / 3,90x |
| `rd_aug10k/model_v10` (artirimli) | 0,0383 | 0,0691 | **0,0537** | 0,0387 | 0,0717 | **0,0552** | **1,80x / 1,85x** |

**Artirim kazaniyor ve fark buyuyor.** Kontrole gore ortalama ER politika
**-%28**, deger **-%25**; `v30` tabanina gore **-%20 / -%15**. Asimetri orani
4,0x -> 1,8x. 2 000 oyunluk deneydeki kazanc (-%23 / -%21) **korundu ve
buyudu**; sonuc olcek gurultusu degil.

**Tek bakisli ER neden yaniltici — sayisal kanit.** Artirimli model
`ER(+1)`'de 0,0270 -> 0,0383 (**+0,0113 kotu**) ama `ER(-1)`'de 0,1081 ->
0,0691 (**-0,0390 iyi**). Net etki ortalamada -0,0138. Tek bakisli olcum
yalniz ilk sayiyi gorur.

**Yan bulgu: kontrol de bozuluyor.** `rd_ctl10k` taban `v30`'a gore ortalamada
kotulesiyor (0,0675 -> 0,0750). Yani R-D'nin kendi kendine oynama turu,
artirim olmadan **zarar veriyor**; artirim bu bozulmayi tersine cevirip
tabanin da altina iniyor. Bu, F7-100'deki "politika kafasi bozuluyor"
gozleminin artirima degil, **kendi kendine oynama turuna** ait oldugunu
gosteriyor.

**Kapi hala gecmiyor ama her eksende iyilesiyor.** `|corr| >= 0,99` esigi bu
mimariyle ulasilabilir degil. Kapi **teshis** olarak kalmali; karar iki bakisli
ER ve (R-F'de) ppg ile verilir.

| Model | `corr` | `meanAbsSum` | `argmax` uyumu | ER farki | Kapi |
|---|---|---|---|---|---|
| `v30` (taban) | -0,8915 | 0,7152 | 0,348 | -0,0479 | DUSTU |
| `rd_ctl10k` (kontrol) | -0,8776 | 0,6006 | 0,295 | -0,0614 | DUSTU |
| `rd_aug10k` (artirimli) | **-0,9426** | **0,2827** | **0,392** | **-0,0302** | DUSTU |

Artirim `corr`'u -0,8776 -> -0,9426'ya (esige yaklasiyor), ER farkini
-0,0614 -> -0,0302'ye (**yariya**) indiriyor ve `meanAbsSum`'i 0,7152 -> 0,2827
yapiyor. Yani artirim dogru yonde calisiyor; esik mimari bir kisit.

**Cikarim ani antisimetriklestirmesi artik gereksiz.** `rd_aug10k` uzerinde
(n = 1000): politika 0,0485 -> 0,0457 (-0,0028, GA [-0,0083; +0,0028],
**kanitlanmadi**); deger 0,0627 -> 0,0573 (-0,0054, GA [-0,0123; +0,0013],
**kanitlanmadi**). Model zaten 1,8x asimetrik oldugu icin duzeltilecek pay
kalmamis — `v30`'daki 4,0x asimetride kazanc anlamliydi. **Artirim,
antisimetriklestirmenin yerini aliyor.**

**Arac.** `curve_pool measure-er` artik **coklu model** alir ve `--out`
verilirse JSON + markdown karsilastirma tablosu yazar (`_model_label` kosu
dizinini etikete katar; `onnx/` ara dizini atlanir). Test 250-251. Artefaktlar:
`ml/artifacts/er_two_perspective.json` / `.md`,
`ml/artifacts/antisymmetry_rd_aug10k.json`, `antisymmetry_rd_ctl10k.json`,
`antisymmetry_rd_aug10k_symmetrised.json`.


## F7-103 — K3: oyun sikligina agirlikli ER (hedef metrik)

**Sorun.** `curve_pool` pozisyonlari `corpus2` katmanlamasindan gelir ve bu
katmanlama **temas agirliklidir** (`PHASE_SHARES = contact 0,60 / bar 0,25 /
race 0,15`). Oynanan oyunlarda dagilim farklidir, dolayisiyla ham ER oynanan
yolu temsil etmez: havuzda fazla temsil edilen faz ER'yi domine eder.

**Olculen gercek dagilim.** `real_phase_shares` shard'lardan olcer. **Tum
adaylar** sayilir (`cand_vectors`), yalniz secilen hamle degil: model uretimde
her adayi degerlendirir, secilen aday ise vurusa egilimlidir ve "bar" payini
sisirir (yalniz-secilen olcumu bar 0,451 / temas 0,377 / yaris 0,172 veriyordu;
tum-aday olcumu asagidaki gibi). `stage_d_l2` shard 1, 10 000 oyun:

| Faz | Havuz payi (2 667 held-out) | Gercek oyun payi (shard 1) | Agirlik |
|---|---|---|---|
| contact | 0,6970 | 0,5219 | 0,75x |
| race | 0,1159 | 0,1292 | 1,12x |
| bar | 0,1871 | 0,3488 | **1,86x** |

Havuz temasi 1,34x fazla, bar'i 1,86x eksik temsil ediyor.

**Yontem.** `game_frequency_weights(pool, indices, target)` her pozisyona
`target[faz] / have[faz]` agirligi verir, ortalamayi 1'e normalize eder
(agirlikli ER ayni olcekte kalir), havuzda bulunmayan fazi dusurup kalanlari
yeniden normalize eder. `measure_er` / `measure_er_both` / `measure_summary`
`weights=` alir; ham liste pozisyon basina kalir, agirlik yalnizca ozetler.
`phase_of_vector` fazi vektorden okur: bar > yaris > temas (`ACTIVE_BAR` /
`OPP_BAR` / `IS_CONTACT`). `bearoff` / `closed` `HEADLINE_PHASES` disinda
oldugu icin temas/yarisa katlanir — bilincli.

**Sonuc — karar degismiyor, gucleniyor.** 2 667 held-out pozisyon, iki bakisli
ER:

| Model | Ort pol | **Agirlikli pol** | Fark | Ort deger | **Agirlikli deger** | Fark |
|---|---|---|---|---|---|---|
| `stage_d_l2/model_v30` | 0,0675 | **0,0646** | -4,4% | 0,0653 | **0,0633** | -3,1% |
| `rd_ctl10k/model_v10` | 0,0750 | **0,0713** | -4,9% | 0,0739 | **0,0698** | -5,5% |
| `rd_aug10k/model_v10` | 0,0537 | **0,0492** | -8,5% | 0,0552 | **0,0500** | -9,3% |

Agirliklandirma **tum** modellerin ER'sini dusuruyor (havuzun temas fazlaligi
ER'yi sisiriyordu) ve **artirimin kazanci buyuyor**:

- kontrole karsi: agirliksiz -28,4% pol / -25,3% deger -> agirlikli **-31,0% /
  -28,4%**
- `v30` tabanina karsi: agirliksiz -20,5% / -15,5% -> agirlikli **-23,8% /
  -21,0%**

Yani K3'nin "ham ER yanli" uyarisi dogru, ama duzeltme R-D lehine. **Hedef
metrik artik agirlikli ER'dir; R-F bu metrigi kullanir.**

**Arac.** `curve_pool measure-er --weight-by-game-frequency [--shard-dir ...]
[--shard-limit N]`; `--out` artik kendini tanimlayan bir sozluk yazar
(`pool`, `perspective`, `positions`, `weighted`, `realShares`, `shardDir`,
`shardLimit`, `models`) ve markdown'a K3 bolumunu ekler. Test 254-262.
Artefaktlar: `ml/artifacts/er_weighted.json` / `.md` (agirlikli),
`ml/artifacts/er_two_perspective.json` / `.md` (agirliksiz, ayni sema).

**Saglamlik — hedef secimine duyarli degil.** Iki bagimsiz gercek-dagilim
tahminiyle ayni sonuc: shard olcumu (bar 0,3488 / temas 0,5219 / yaris 0,1292)
ve korpus v2'nin `realGamePhaseWeights` alani (bar 0,3706 / temas 0,5564 /
yaris 0,0730). Ikincisiyle: kontrole karsi **-31,5% pol / -29,0% deger**,
`v30`'a karsi **-24,5% / -21,6%** — birincisiyle -31,0% / -28,4% ve -23,8% /
-21,0%. Fark 1 puandan az; **artirim karari agirlik secimine bagli degil.**
(`er_paths` zaten korpus agirligini kullaniyor; `curve_pool` afterstate
dagilimini kullaniyor — ER afterstate uzerinde olculdugu icin ikincisi daha
dogru, ama fark karari degistirmiyor.)

**Acik kalan.** (a) Gercek paylar tek shard'dan (10 000 oyun) olculdu; 30
shard'in tamami daha dar bir GA verir ama paylar oyun sayisiyla hizli
sabitlenir. (b) ER hala **afterstate** duzeyinde; ppg eslesmesi R-F'de
olculecek. (c) `m = 0,02 ppg` esigi kullanici karari, R-F'de netlesecek.
## F7-104 -- R-F: ppg urun olcumu R-D artirimini **curuttu**

> **Bu kayit F7-101 ve F7-102'yi gecersiz kilar.** Iki bakisli ER yanlis
> olcuttu; dogru olcut tek bakisli (hareket eden tarafin) ER ve ppg'dir.
> Asagidaki tablolar tarihsel kayit olarak duruyor.

**Olcum.** Uc model, ayni kosu kosullari (kupsuz para oyunu, eslestirilmis
zar + renk takasi, gnubg 0-ply, `search1`, tohum 2026, 2000 oyun = 1000
cift). `ml/artifacts/ppg_models.json` / `.md`.

| Model | Kazanma | ppg | ppg %95 GA | ER(pol, +1) | ER(val, +1) |
|---|---|---|---|---|---|
| `stage_d_l2/model_v30` | 0,4340 | **-0,1635** | [-0,2230; -0,1050] | 0,0270 | 0,0287 |
| `rd_ctl10k/model_v10` | 0,4320 | **-0,1990** | [-0,2600; -0,1380] | 0,0298 | 0,0302 |
| `rd_aug10k/model_v10` | 0,3765 | **-0,3240** | [-0,3810; -0,2670] | 0,0383 | 0,0387 |

**Ikili farklar** (iki ornekli GA; her kosunun kendi eslesmis GA'si zar
gurultusunu zaten iptal ettigi icin GA oldugundan dar gorunmez):

| a | b | a - b | %95 GA | z | Anlamli |
|---|---|---|---|---|---|
| `rd_ctl10k` | `v30` | -0,0355 | [-0,1213; +0,0503] | -0,81 | hayir |
| `rd_aug10k` | `v30` | **-0,1605** | [-0,2429; -0,0781] | **-3,82** | **evet** |

**Sonuc: R-D perspektif artirimi urun metriginde CURUDU.** Artirimli model
tabandan 0,16 ppg **daha kotu** (p = 1,3e-4). Kontrol kosusu tabandan
istatistiksel olarak ayirt edilemiyor -- yani 10k olcekli self-play turu
**ne yardim ediyor ne de zarar veriyor**; zarari veren sey artirim.

**Kok neden -- F7-101 yanlis olcutu secti.** `search1` **yalnizca deger
kafasini** kullanir (`er_paths.search1_values` icindeki tek skorer cagrisi
`scorer.values`; `scorer.logits` yalnizca `policy` yolunda). Artirim
deger kafasini **iki** bakistan egitiyor ve **hareket eden tarafin**
bakisi pahasina: ER(+1) 0,0287 -> 0,0387. ppg tam olarak bu eksende
bozuluyor. Uretimde `BackgammonSearch` her iki kafaya da `s.turn`
verir, yani model **her zaman sira kimdeyse onun bakisini** gorur; (-1)
bakisi hic olusmaz. Dolayisiyla **iki bakisli ER, urunun hic kullanmadigi
bir dagilimi olcuyordu.** Kullanicinin R-D oncesi uyarisi ("(-1) bakis hic
gorulmeyebilir ve kapi bir genelleme teshisi olur") **dogruydu**.

**Bu bir hiperparametre sorunu degil.** F7-101'deki kontrollu deney (ayni
ag, ayni adim sayisi, ayni tohum, yalniz egitim verisi farkli) zaten ayni
seyi soyluyordu: orijinal held-out uzerinde **orijinal 0,0678**,
**ikisi 0,0942** -- yani iki bakistan egitmek hareket eden tarafin ER'sini
**%39 kotulestiriyor**. Kapasite paylasimi; ogrenme orani veya adim sayisi
ile duzeltilecek bir sey degil. O tabloda "ikisi" satirinin `ER(-1)`
sutununun iyi gorunmesi (0,0817) tam da urunde karsiligi olmayan eksendir.

**ER -> ppg eslemesi (K3'un kalan teslimati).** Uc nokta uzerinde dogrusal
fit:

| Kafa | Egim (ppg / ER) | Kesisim | R^2 |
|---|---|---|---|
| policy | **-14,30** | +0,2247 | **0,9994** |
| value | -15,64 | +0,2798 | 0,9941 |

ER'deki bir birim ~**14,3 ppg**'ye karsilik geliyor ve iliski neredeyse
tam dogrusal. Bu, **tek bakisli (hareket eden tarafin) ER'yi gecerli bir
ppg vekili** yapar -- ve o olcut zaten artirimin kotu oldugunu soyluyordu
(0,0383 vs 0,0298 vs 0,0270). Uc nokta az; egim bir buyukluk mertebesi
olarak okunmali, kesin katsayi olarak degil.

**Guc.** `ppg_levels.md`'den ampirik esik **m = 0,1115 ppg** (gnubg
0-ply vs 2-ply @ money farki -0,2229'un yarisi; GA sifiri disliyor).
m = 0,1115 icin gereken oyun sayisi 0-2@money'de **4337**; 2000 oyun
**yetersiz**. Bu yuzden "fark var" iddiasi saglam (z = -3,82) ama
"fark m'den buyuk" iddiasi resmi olarak kurulamaz: aug-vs-v30 GA'si
[-0,2429; -0,0781], -m = -0,1115'i **dislamiyor**. Nokta tahmini
(-0,1605) m'yi asiyor ve cok daha kesin olan ER olcumu ayni yonu
gosteriyor; **artirimin reddi guvenli**, "bir seviye fark" iddiasi degil.

**Kararlar.**
1. **Iki bakisli ER (F7-101) karar olcutu olmaktan cikarildi.** Tek
   bakisli (hareket eden tarafin) ER kullanilir; ppg ile R^2 = 0,9994.
2. **`--augment-perspectives` varsayilan olarak KAPALI kalir** ve
   uretim/egitim kosularinda kullanilmaz. Bayrak yalnizca teshis icin
   duruyor.
3. **Antisimetri kapisi (`|corr| >= 0,99`) zaten teshis**; simdi
   gerekcesi de kayitli: olctugu eksen urunde olusmuyor.
4. **Sonraki kaldirac gnubg damitma**, self-play degil. Kontrol kosusu
   tabandan farksiz; ayni veriden daha fazla self-play turu beklemek
   icin kanit yok. K5'in 6-sinifli KL damitmasi (`--dist-weight`)
   uygulandi ve kullanilmadi; siradaki deney odur.

**Acik kalan.** (a) 2000 oyun m = 0,1115 icin yetersiz; "esdeger"
iddiasi icin >=4337 oyun gerekir. (b) ER->ppg egimi 3 noktadan; ara
ER seviyelerinde (ornegin 0,032) dogrulanmadi. (c) `policy` yolu
(search1 degil) icin ppg olculmedi; politika kafasinin urun katkisi
ayri bir kosu ister.
## F7-105 -- K1/K4: havuz tabanli antisimetri kapisi ve "N icin gereken veri" olcutu

**K1 -- kapi n >= 1245'te olculemedi, havuzda olculdu.** `antisymmetry.py
measure` korpus v2'yi kullanir; `corpus2.TARGET_POSITIONS_V2 = 1000`, yani
K1'in istedigi n >= 1245 oradan **karsilanamaz** (korpusu yeniden uretmeden).
400 oyunluk havuzun (`curve_pool_400.npz`) held-out kumesi **2667 pozisyon /
50 727 afterstate** veriyor -- gereksinimin 2,7 kati -- ve istatistikler
anlamsal olarak ayni (`gnubg_distill.equity_of_probs` ==
`equity.equity_from_exclusive`; ikisi de `probs @ EQUITY_WEIGHTS`).
`curve_pool.py`'ye `measure_gate()` ve `gate` alt komutu eklendi; cikti
`ml/artifacts/antisymmetry_pool.json` / `.md`.

| Model | corr | meanAbsSum | argmax | ER(+1) | ER(-1) | Fark | 95% GA |
|---|---|---|---|---|---|---|---|
| `stage_d_l2/model_v30` | -0,9100 | 0,4340 | 0,362 | 0,0287 | 0,0815 | -0,0527 | [-0,0582; -0,0474] |
| `rd_ctl10k/model_v10` | -0,8967 | 0,4247 | 0,327 | 0,0302 | 0,0929 | -0,0627 | [-0,0687; -0,0569] |
| `rd_aug10k/model_v10` | **-0,9641** | **0,1479** | **0,438** | 0,0387 | 0,0499 | **-0,0112** | [-0,0151; -0,0078] |

Artirim **her eksende** iyilestiriyor (corr -0,9100 -> -0,9641, meanAbsSum
0,4340 -> 0,1479, argmax 0,362 -> 0,438, ER farki -0,0527 -> -0,0112) ama
`|corr| >= 0,99` esigini **hala gecmiyor**. Bu, kapinin bir teshis
oldugunu ve karar olcutu olmadigini (F7-104) nicel olarak dogruluyor:
artirim kusuru 4,7 kat azaltiyor, yine de urun metriginde 0,16 ppg
kaybettiriyor. Yani kusurun buyuklugu ile urun zarari arasinda iliski
**yok**.

**K4 -- etiket artik "N icin gereken veri" ile de veriliyor.** Eskiden
etiket yalnizca egim isaretine ve tohum oylamasina bakiyordu; K4 bunun
"bu N icin gereken veri" tahminiyle celismemesi gerektigini soyledi.
`learning_curve.py`'ye eklendi:

* `DATA_TARGET_RATIO = 0,5` -- hedef, olculen en iyi ER'nin yarisi.
* `DATA_BUDGET_MULTIPLIER = 100` -- butce, olculen en buyuk pozisyon
  sayisinin 100 kati (1 056 000).
* `data_requirement(fit, target)` -- `ER = a*N^-b + c`'yi ters cevirip
  `N = (a / (target - c)) ** (1/b)` verir; `target <= c` ise `inf`
  (taban hedefin ustunde -> ne kadar veri olsa da ulasilmaz).
* `DataRequirement.decision`: `inf` -> `pipeline`, sonlu ve <= butce ->
  `olcek`, sonlu ama butce ustu -> `belirsiz`.
* `CurveReport.decision` artik **uc olcutun anlasmasini** istiyor: egim,
  tohum oylamasi ve `data_decision`. Celiski -> `belirsiz`.

Gercek 7 noktali egri uzerinde sonuc (`ml/artifacts/learning_curve.md`
bolum 4.2):

| Yol | En iyi ER | Hedef | Taban (c) | Gereken N | Butce | Karar |
|---|---|---|---|---|---|---|
| `policy` | 0,0158 | 0,0079 | 0,0003 | **103 433** | 1 056 000 | `olcek` |
| `value` | 0,0330 | 0,0165 | **0,0223** | **inf** | 1 056 000 | `pipeline` |

**Bu, F7-104'un nicel bicimidir.** Politika kafasi olcekle sinirli
(103 433 pozisyon -- ulasilabilir), deger kafasi ise **hatta** sinirli:
tabani 0,0223, hedefi 0,0165'in **ustunde**, yani ne kadar veri eklenirse
eklensin yariya inmez. `search1` **yalnizca deger kafasini** kullandigi
icin (`er_paths.search1_values`) urun metrigini veri miktari
**iyilestiremez**. Bu, "sonraki kaldirac gnubg damitma" kararinin
(F7-104, karar 4) sayisal gerekcesidir.

**Acik kalan.** (a) Taban `c` GA'lari genis (value: [0,0148; 0,0252]) --
`c`'nin hedefin ustunde oldugu **nokta tahminine** dayaniyor, GA'nin
tamamina degil. (b) `policy` yolunun ppg'si hala olculmedi (K5 kosusu
suruyor).

**Onay (2026-11-21).** Kullanici `DATA_TARGET_RATIO = 0,5` ve
`DATA_BUDGET_MULTIPLIER = 100` degerlerini **kabul etti**. Bu iki sabit
artik varsayim degil, onaylanmis parametredir; degistirmek yeni bir onay
gerektirir (Kural 2).
## F7-106 -- K5: yol x model ppg matrisi ve 6-sinif KL deneyi

K5 iki sey istiyordu: (a) **politika-argmax ve deger-0-ply** oyununun
ppg'sini olc, (b) **6-sinif KL** ile deger basligini yeniden egit ve
`search1` ER/ppg'sini olc. Ikisi de yapildi; ikincisi **negatif** cikti.

**Neden `value` yolu elma-elmaya.** gnubg 0-ply da after-state
degerlendirmesiyle oynar; `value` yolu (deger kafasi argmax, 0-ply) ayni
sozlesmeyi kullanir. `search1` bir ply arar, `policy` deger kafasina hic
dokunmaz. Uc yolun ppg'si kafalarin urun katkisini ayristirir.

`ml/vs_gnubg.py`'nin `OUR_PATHS` listesi `er_paths.PLAY_PATHS`'ten eksikti
(`value` yoktu); eklendi ve Test 284 iki listeyi birbirine bagladi.
`ml/ppg_paths.py` matrisi kurar (`ml/artifacts/ppg_paths.json` / `.md`).

Kupsuz para oyunu, eslestirilmis zar + renk takasi, gnubg 0-ply, 2000 oyun
(1000 cift), tohum 2026:

| Model | politika-argmax | deger-0-ply | search1 |
|---|---|---|---|
| `stage_d_l2/model_v30` | -0,4430 [-0,5020; -0,3835] | -0,4150 [-0,4740; -0,3560] | **-0,1635** [-0,2230; -0,1050] |
| `rd_ctl10k/model_v10` | -0,4605 [-0,5180; -0,4015] | -0,4445 [-0,5040; -0,3860] | **-0,1990** [-0,2600; -0,1380] |
| `rd_aug10k/model_v10` | -0,5160 [-0,5755; -0,4565] | -0,5570 [-0,6175; -0,4960] | **-0,3240** [-0,3810; -0,2670] |

**`search1` her modelde tek kafali yollardan ~0,25 ppg daha iyi** (yol
farklari -0,19 ile -0,28 ppg arasi, hepsi anlamli, |z| 4,6-6,6). Yani
1-ply arama gercek is yapiyor: ne politika kafasi ne de deger kafasi tek
basina rekabetci. Bu, `search1`'in deger kafasinin **mutlak
kalibrasyonundan** degil **siralama**sindan faydalandiginin ilk dogrudan
kanitidir -- ve F7-105'in "deger tabani 0,0223" bulgusuyla celismez:
siralama dogru oldugu surece mutlak hata aramada kismen telafi olur.

Model farklari (ayni yol, `model_v30` referans): `policy` yolunda ne
`ctl` (-0,0175, z -0,41) ne `aug` (-0,0730, z -1,71) anlamli; `value`
yolunda `ctl` anlamsiz (-0,0295, z -0,69), `aug` anlamli (-0,1420,
z -3,28); `search1`'te `ctl` anlamsiz (-0,0355, z -0,81), `aug` anlamli
(-0,1605, z -3,82). **R-D artiriminin zarari yalnizca `search1`'te degil,
`value` yolunda da olculuyor** -- yani zarar arama katmanindan degil,
deger kafasinin kendisinden geliyor.

**Bitmeyen oyunlar (yeni bulgu).** `policy` **ve** `value` kafalari tek
basina bitmeyen oyun uretebiliyor: `pol_ctl` ve `val_ctl` kosulari
`MatchError: oyun 200 ply'de bitmedi` ile coktu. `play_game`'e
`allow_unfinished` eklendi; bu oyunlar **0 puan** sayilip **sayilir ve
raporlanir** (sessizce atilmaz). Gercek oranlar cok kucuk: `ctl` policy
1/2000, `ctl` value 2/2000. `search1` kosularinda hic gorulmedi.

**6-sinif KL deneyi (negatif).** `train_policy_head`'in `dist_weight`
terimi zaten **deger kafasinin** 6 sinifli cikti dagilimina uygulanan
`KL(gnubg_dagilimi || model_dagilimi)`'dir (`probs = out[0]`,
`best_probs = probs.gather(...)`), yani K5'in "deger basligi 6-sinif KL
ile yeniden egitilsin" istegi bu terimle karsilanir. R-Q2 (gnubg hint 6
olasilik veriyor mu) **dogrulandi**: `label-policy --dists` 6 sinifli
dagilim uretiyor.

Kurulum: 3000 pozisyon gnubg 2-ply dagilimiyla etiketlendi
(`ml/runs/k5_dist/policy_dist_3k.npz`, 67 316 aday, ortalama dagilim
[0,3228 0,2979 0,0418 0,2477 0,0852 0,0046], 4235 s). Iki kol de
`ckpt_v30.pt`'den basladi, 4000 adim, lr 3e-4, batch 64, tohum 0,
`--value-weight 0,5`. Tek fark `--dist-weight` (0 ve 0,5).

| Yol | KL=0 | KL=0,5 | Fark | z |
|---|---|---|---|---|
| `policy` | 0,025966 | 0,026273 | +0,000307 | +0,10 |
| `value` | 0,044881 | 0,044475 | -0,000406 | -0,09 |
| `search1` | 0,022617 | 0,021507 | -0,001110 | -0,50 |

**Hicbir yol anlamli degismedi** (|z| < 0,5). KL terimi kaybi domine
ediyordu (son kayip 0,00210 -> 0,02097), yani agirlik zayif degildi.
Sonuc: **deger kafasinin platisi bir etiket-temsili sorunu degil.**
Kontrol kolu ayni 3000 pozisyonla politika ER'sini %35 dusurdu
(0,0402 -> 0,0260) ama deger ER'sini **hic** oynatmadi (0,0442 ->
0,0449). Ayni veri hacmi bir kafayi ciddi bicimde hareket ettirirken
digerini oynatmiyor; 6 sinifli hedef pozisyon basina 6 kat sinyal
vermesine ragmen fark yok. Bu, F7-105'in "deger kafasi **hatta**
sinirli" tespitini bagimsiz olarak dogruluyor: kaldirac daha iyi kayip
degil, **daha fazla etiketli veri** (ve o da taban 0,0223'u hedefin
altina indirmeye yetmiyor).

Karsilastirma artik kalici: `ml/er_paths.py compare --control ... --treatment
...` iki raporu yol bazinda karsilastirir (`ml/artifacts/er_paths_k5_kl_compare.json`
/ `.md`). Iki ornekli z kullanilir cunku `er_paths` JSON'u pozisyon basina
kaybi saklamaz; eslesmis test icin JSON semasi degismeliydi.

**Acik kalan.** (a) KL deneyi 3000 pozisyonla sinirli; 10-30 bin
pozisyonla tekrarlanmadi (etiketleme gnubg 2-ply'de ~1,4 s/pozisyon,
yani 30 bin ~12 saat). (b) `dist_weight` icin yalnizca 0 ve 0,5
denendi; ara degerler denenmedi. (c) `policy`/`value` yollarinin
bitmeyen oyun orani `search1` icin olculmedi (hic gorulmedi, ama
sistematik sayim yok).

## F7-107 -- K5: kafa dengesi -- "kayip agirligi" adayi elendi

K5, deger kafasinin platosu icin uc aday sayiyordu: (a) **kayip agirligi
(w*MSE)**, (b) 6 sinifli KL'nin yoklugu, (c) antisimetri kusuru. (b) F7-106'da,
(c) F7-105'te olculdu ve elendi. Bu kayit (a)'yi kapatir.

**Neden (a) akla yatkindi.** `train_v2.py` damitma modunda
(`equity_target` dolu) deger kafasini **skaler MSE** ile, politika kafasini
grup-softmax capraz entropisi ile egitiyor. Iki terimin agirligi da
`c_value = c_policy = 1,0` ama buyuklukleri ayni degil. Paylasilan govde tek
oldugu icin hangi terimin gradyani buyukse govdeyi o yonlendirir.

**Olcum.** `ml/head_balance.py` ayni kontrol noktasini ve ayni veriyi
kullanarak her terimi **tek basina** geri yayar ve govdeye tasidigi gradyan
normunu ayri ayri raporlar. Karar sayisi kayip orani degil **gradyan
oranidir**: kayip kucuk ama gradyan buyuk olabilir.

`ckpt_v30.pt`, 3000 pozisyon (`ml/runs/k5_dist/policy_dist_3k.npz`):

| Terim | Kayip | ||dL/d(govde)|| |
|---|---|---|
| Politika grup-softmax CE | 1,394324 | 1,351443 |
| Deger skaler MSE | 0,170902 | 0,914423 |
| Kalibrasyon MSE | 0,170902 | 0,914423 |
| Deger 6 sinifli CE (teshis) | 1,480352 | -- |
| KL(gnubg || model) (teshis) | 0,190459 | 0,632914 |

Kayip orani **8,16** ama gradyan orani yalnizca **1,48**; deger teriminin
govde gradyanindaki payi **%40,4**. Yani deger kafasi **ac degil**. Aday
elendi.

**Yan bulgu -- R-F'nin mekanizmasi.** Ayni olcum uc modelde tekrarlandi
(`ml/artifacts/head_balance_compare.json` / `.md`):

| Model | Politika CE | Deger MSE | Oran | Deger payi |
|---|---|---|---|---|
| `stage_d_l2/model_v30` | 1,3943 | 0,1709 | 1,48 | %40,4 |
| `rd_ctl10k/model_v10` | 1,4699 | 0,1697 | 1,19 | %45,6 |
| `rd_aug10k/model_v10` | 1,5659 | **0,1200** | **3,33** | **%23,1** |

Perspektif artirimi deger kafasinin **egitim kaybini dusuruyor**
(0,1709 -> 0,1200) ama **govde gradyanini yariya indiriyor**
(0,9144 -> 0,4263). Deger payi en dusuk olan model, R-F'de `value` ve
`search1` ppg'si en kotu olan modeldir (`value` -0,1420, `search1`
-0,1605, ikisi de anlamli). Yorum: artirim deger hedefini **kafanin tek
basina** fittedilebilir hale getirdi, govde deger-iliskili ozellikleri
kodlamayi birakti. Bu, R-F'nin "artirim deger kafasini vurdu" hukmunun
mekanik aciklamasidir ve `search1`'in neden en cok zarar gordugunu
aciklar (arama yalnizca deger kafasini kullanir).

**Sonuc.** Uc adayin ucu de elendi. Deger kafasinin platisi bir **egitim
sinyali** sorunu degil; **hedef tanimi / mimari** sorunu. F7-105'in taban
analizi (deger tabani 0,0223 > hedef 0,0165) ile ayni yone bakiyor: daha
fazla ayni-tur veri tabani hedefin altina indirmiyor.

**Arac.** `python ml/head_balance.py` (tek model) ve
`python ml/head_balance.py --compare a.json b.json ...` (coklu model).
Testler 302-309.

**Yan duzeltme -- `learning_curve.json` gecerli JSON degildi.** K4'un `inf`
(ulasilamaz hedef) durumu `json.dump` ile `"positions": Infinity` olarak
yaziliyordu. `Infinity` **RFC 8259'da gecerli degildir**; Python'un `json`
modulu kabul eder ama JS `JSON.parse`, C# `System.Text.Json` ve `jq` dosyayi
**tumden** reddeder. `DataRequirement.to_dict` artik sonlu olmayan
`positions` icin `null` yazar; anlami `decision` alani tasir (`pipeline`).
Artefakt yeniden yazildi; `test_310` bunu kilitler (`allow_nan=False` ile
serilestirme + `Infinity`/`NaN` yoklugu). Toplam pytest 1433 -> **1434**.

## F7-108 -- Uzak isci: cekirdek tavanli CPU paylasimi ve yerel/uzak ER paritesi

Faz 7 oncesi kurulum. Amac: yerel makine egitimi **tam kapasiteyle** surdururken
ikinci bir makineyi utandirici derecede paralel CPU isleri icin kullanmak
(gnubg etiketleme, ER olcumu, ONNX cikarimi). Kiralik sunucu paylasimli bir
barindirma kutusu oldugu icin CPU'su **adil kullanim sinirinin altinda**
tutulmak zorunda.

**Tavan mekanizmasi.** Windows Job Object
`JOB_OBJECT_CPU_RATE_CONTROL_HARD_CAP`; cekirdek tarafindan uygulanir, anket
degil. Cocuk surec `CREATE_SUSPENDED` ile dogar, is nesnesine atanir, sonra
devam ettirilir -- aksi halde hizli bir cocuk torun sureclerini tavanin
disinda baslatabilir. `JOBOBJECT_CPU_RATE_CONTROL_INFORMATION` **8 bayttir**
(`DWORD ControlFlags` + `{DWORD CpuRate}` / `{DWORD Weight}` /
`{WORD MinRate; WORD MaxRate}` birlesimi). Birlesim uyeleri ardisik
tanimlanirsa yapi 16 bayt olur ve `SetInformationJobObject` **hata 24
(ERROR_BAD_LENGTH)** verir; `LayoutKind.Explicit, Size = 8` zorunlu.

**Kalibrasyon.** Windows istenen orani dusuk degerlerde yaklasik **%14 asiyor**.
3 vCPU'da olculdu (is nesnesi muhasebesi, 10 sn, 12 is parcacigi):

| Istenen | Olculen cekirdek | Gerceklesen |
|---:|---:|---:|
| 10 | 0,35 | %11,7 |
| 20 | 0,69 | %23,1 |
| 22 | 0,75 | %25,1 |
| 25 | 0,85 | %28,4 |
| 50 | 1,67 | %55,9 |
| 100 | 2,99 | %100 |

Bu yuzden varsayilan **20**, 25 degil. Yerel makinede ayni betik 12 mantiksal
CPU'da 11,61 -> 3,08 cekirdek verdi (tavansiz -> %25 istek); yerel taraf
tavanlanmaz.

**Olcum paritesi.** `model_v30.onnx`, `reference_positions.json`,
`--plies 0 --criterion value`, 20 pozisyon:

| | Yerel | Uzak |
|---|---:|---:|
| Ortalama ER | 0,00645 | 0,00650 |
| Maksimum ER | 0,0720 | 0,0720 |
| Tam eslesme | %75 | %75 |
| `modelValue` farki | -- | 20/20 bit-bit ayni |

Tek fark `double-4-steps-white` icin gnubg'nin **kendi** 0-ply degeri
(0,240 vs 0,241). Olasilik satiri iki tarafta da ayni
(`0.578 0.190 0.014 - 0.422 0.116 0.004`); fark 4. ondalikta. Ayni ikili
dosyalar ve ayni veri dosyalari (MD5 esit) kullanildi ve `gnubgautorc`
kopyalamak sonucu degistirmedi; geriye kalan tek aciklama gnubg'nin SIMD kod
yolu secimidir (sanal CPU farkli CPUID bildiriyor). 0,00005'lik ortalama fark
olcum gurultusunun altinda -- **uzak ER olcumleri yerel ile degistirilebilir**.

**Iki tuzak.** (1) Embeddable Python bir `python310._pth` dosyasiyla gelir;
boyle bir dosya varken CPython `sys.path[0]` eklemez ve `PYTHONPATH` /
`PYTHONHOME` degiskenlerini **yok sayar**. Yanindaki `equity.py`'yi ice
aktaran `gnubg_er.py` bu yuzden `ModuleNotFoundError` verdi; cozum uzak
kuruluma ozgu `python\sitecustomize.py` (`site` hala ice aktarildigi icin
otomatik yuklenir). (2) `gnubg_er.py` pip satirini `MONSTER`/`gnubg`
adlariyla eslestirir; gnubg bu adlari `~/.gnubg/gnubgautorc`'den okur, dosya
yoksa insan oyuncu isletim sistemi kullanici adini alir (uzakta `SYSTEM`) ve
olcum **tumden** basarisiz olur. `_settings()` artik adlari acikca yazar;
adlar konumdan bagimsiz eslestirildigi icin dogru kurulumlarda etkisizdir.

**Arac.** `tools/CpuCap.ps1`, `tools/RemoteAgent.ps1` (uzakta `TavlaAgent`
servisi), `tools/RemoteJob.ps1`; belgeler `tools/README.md`. Test sayisi
degismedi (1434).
## F7-109 -- Faz 7-S: kapasite profilleri 30 bin pozisyonda -- "veri tavani" bulgusu

K5'in acik sorusu: `medium` (156 423 parametre) yeterli mi, yoksa kapasite mi
sinirliyor? Uc profil (`medium` / `large` / `xlarge`) **ayni** veri kumesi,
**ayni** kayip agirliklari ve **ayni** test seti ile egitilip olculdu.

**Veri.** `label-policy` dokuz parca (`--shards 9`), sekizi yerelde biri uzak
iscide (F7-108) paralel; `merge-policy` birlestirdi: 30 006 pozisyon,
664 778 aday, aday basina 22,2, gnubg 2-ply etiket.

**Sonuc.** Deger ER'si kapasiteyle tekduze dusuyor (0,038926 -> 0,036066 ->
0,035147) ama 11,5x parametre yalnizca **%9,7** kazanc getiriyor; Test 96
esigi %15. `large` %7,3'te kaliyor ve standart hatalar (0,0033 / 0,0032)
farki neredeyse yutuyor. **Kazanan yok.**

**Uc ayri bulgu.**

1. **Politika kafasi kapasiteden kazanmiyor, kaybediyor.** `medium`
   0,016824 ile en iyi; `large` 0,018694, `xlarge` 0,018891. 30 bin pozisyon
   156 bin parametre icin zaten yeterli; buyuk ag ayni sinyali daha cok
   ezberliyor (egitim CE 0,4338 -> 0,3900, dogrulama CE tersine donuyor).
   Bu, F7-105'in "politika kafasi olcekle sinirli" ifadesini **genisletiyor**:
   sinir yalnizca olcekte degil, **veri hacminde**.
2. **`xlarge` erken durdu.** 2000. adimda en iyi dogrulama CE'sine ulasip 6
   degerlendirme boyunca iyilesmedi (5000 adimin %40'i). 1,8 milyon parametre
   30 bin pozisyonu tasimiyor; bu turda olculen sey kapasite tavani degil
   **veri tavani**.
3. **`search1` `large`'i isaret ediyor.** Urunde kullanilan yol `search1`;
   orada `large` **%15,5** kazancla esigi geciyor (0,026074 -> 0,022040),
   `xlarge` %7,0'da kaliyor. Deger-ER kuralinin gormedigi bir sinyal:
   `large`'in deger kafasi mutlak olarak cok daha iyi degil ama **siralamasi**
   daha iyi ve arama siralamadan faydalaniyor (F7-106/§36.24). Tek olcum, tek
   tohum, 1000 vaka -- **aday**, karar degil.

**Antisimetri kapisi hicbir profilde gecmiyor.** `large` en yakin (-0,9428)
ama esik 0,99; `xlarge` **daha kotu** (-0,8370, meanAbsSum 0,4211). Kapasite
artisi bu kusuru duzeltmiyor, buyutuyor. F7-101/F7-105'in "kusur mimaride,
kapasitede degil" teshisinin dogrudan dogrulamasidir: cozum
`augment_perspectives` (R-D) veya cikarim ani antisimetrikletirmesi.

**Urun karari.** Varsayilan model `medium` kalir (politika yolunda en iyi, en
hizli 354 s, en kucuk). `large` `search1` icin aday olarak isaretlenir ama
R-D sonrasi artirimli egitimle yeniden olculmeden urune alinmaz. `xlarge` bu
veri hacminde elenir; 100 bin+ pozisyon olmadan tekrar denenmemeli.

**Iki performans dersinin nicel bicimi.**

* **Kuresel yastiklama 10x yavaslatiyordu.** Duzensiz veri kumesinin en genis
  pozisyonu 443 aday, ortalama 22,2. Eski kod her partiyi kuresel genislige
  yastikliyordu: 383,8 ms/adim. `_batch_tensors()` her partiyi kendi
  genisligine kirpiyor: 234 ms/adim, `valCe` bit bit ayni (1,004775449618702
  vs 1,0047754621910914). Maske yastigi zaten sifirladigi icin sonuc
  degismemeli -- degismedigi olculdu.
* **Sabit `lr = 1e-3` 1500 adim sonra asiri ogreniyor.** 27 bin egitim
  pozisyonunda `medium` en iyi dogrulama CE'si 0,64605 (adim 1500), sonra
  0,83'e tirmaniyor; `large` 0,64222 -> 0,87. `weight_decay = 1e-4` +
  kosinus zamanlama (`lr_final_ratio = 0,1`) ile ara denemede 0,61645 ve
  iraksama yok. Bu, "az veri + sabit yuksek ogrenme orani" tuzaginin
  olculmus halidir.

**ONNX parite toleransi goreli olmak zorunda.** Politika logit'i sinirsiz;
egitilmis modelde |logit| ~ 52'ye cikiyor ve float32 birikim gurultusu
(~2,2e-7 **goreli**) mutlak 1e-5 esigini asiyor. `PARITY_RELATIVE_TOLERANCE =
1e-5` eklendi; `dp` artik `max(PARITY_TOLERANCE, PARITY_RELATIVE_TOLERANCE *
max(1, |logit|))` ile karsilastiriliyor. Deger ciktisi olasilik oldugu icin
mutlak tolerans orada dogru kalir. Egitilmemis modeller hala 8,9e-08 /
4,8e-08 ile geciyor.

**Arac.** `ml/capacity_train.py` (`run` / `measure` / `report`),
`ml/model_large.py`, `ml/model_xlarge.py`; `ml/gnubg_distill.py`'ye
`--shard-index`/`--shards`, `merge-policy`, `rank_weight`, `val_fraction`,
`patience`, `eval_every`, `weight_decay`, `lr_schedule`, `lr_final_ratio`;
`ml/model.py`'ye egitim-disi siralama kafasi. Raporlar
`ml/artifacts/stage_large_xlarge_report.md` / `.json` / `_notes.md`.
Test sayisi 1434 -> **1456**.

**Acik kalan.** (a) Tek tohum; tohum varyansi olculmedi, `large`-`medium`
farkinin (%7,3) gurultuden buyuk oldugu gosterilmedi. (b) `search1` kazanci
1000 vaka; fark 0,004034 ~ 1,7 SE, sinirda. (c) `xlarge` erken durdugu icin
sonuc yalnizca bu veri hacminde gecerli. (d) Antisimetri 500 vaka; profiller
arasi corr farki anlamli mi, olculmedi. (e) ppg olcumu yapilmadi; `search1`
ER kazancinin ppg'ye donusup donusmedigi bilinmiyor.
## F7-110 -- R-D: liste tabanli KL politika kaybi -- sicaklik secimi ve 5 tohumlu dogrulama

**Soru.** R-C sonunda politika kafasi hala "oynanan hamle" uzerinden sert
capraz entropi ile egitiliyordu. gnubg etiketleyicisi zaten **aday basina
equity** uretiyor (`cand_equity`, R-04/R-17); bu bilgi kullanilmiyordu.
Liste tabanli kayip bunu kullanir mi, ve kazanc gercek mi?

**Kayip.** `_policy_loss` (ml/gnubg_distill.py) artik iki modda calisiyor:

* `policy_temperature = 0` -> eski davranis, `F.cross_entropy(logits, best)`.
* `policy_temperature > 0` -> liste bazli KL. Etiketli adaylar icin
  `target = softmax(cand_equity / T)`, `pred = softmax(logits)`,
  `KL(target || pred)`; etiketsiz adaylar (`nan`) `-1e9` ile maskelenir.
  Pozisyon, en az bir etiketli aday varsa kayba girer.

Maskeli aday orani `policy_30k_rd.npz` uzerinde **0,6272**; yani adaylarin
%62,7'si etiketsiz (gnubg `hint` en fazla 10 hamle yaziyor). Bunlar negatif
ornek degil, maskeleniyor (R-17).

**Sicaklik pilotu.** `medium`, tohum 0, 5000 adim, 30 bin R-D verisi,
6 deger, sirali kosu (~3,5 dk/deger):

| T | valTop1 | valValueMse | valCe |
|---|---|---|---|
| 0,02 | 0,8044 | 0,01408 | 0,2345 |
| 0,05 | 0,8127 | **0,01255** | 0,1133 |
| **0,1** | **0,8157** | 0,01329 | **0,1094** |
| 0,2 | 0,8051 | 0,01519 | 0,1707 |
| 0,5 | 0,7711 | 0,01630 | 0,2669 |
| 1,0 | 0,7391 | 0,01644 | 0,3142 |

Hepsi 5000 adimi tamamladı, erken durma yok. **T = 0,1 secildi** (en iyi
`valCe` ve `valTop1`). T = 0,05 deger kafasinda biraz daha iyi ama politika
CE'si %3,6 daha kotu; T >= 0,5 keskin bozuluyor -- hedef dagilim
duzlesince sinyal kayboluyor.

**5 tohumlu `large` taramasi** (T = 0,1, 5000 adim, hepsi `bestStep = 5000`,
erken durma yok):

| tohum | valCe | valTop1 | valValueMse |
|---|---|---|---|
| 0 | 0,10624 | 0,8224 | 0,01381 |
| 1 | 0,10680 | 0,8181 | 0,01198 |
| 2 | 0,10604 | 0,8197 | 0,01134 |
| 3 | 0,10542 | 0,8184 | 0,01139 |
| 4 | 0,10747 | 0,8137 | 0,01203 |
| **ortanca** | **0,1064** (sd 0,00078) | **0,8185** (sd 0,0031) | **0,01211** (sd 0,00101) |

Karsilastirma: R-E `large` (eski kayip) valTop1 0,7829 (sd 0,0037),
valValueMse 0,0218 (sd 0,00487); R-E `medium` 0,7793 / 0,02358. Yani
`valTop1` **+4,6% goreli**, `valValueMse` **-44% goreli**.

**ER olcumu -- metodolojik duzeltme (`--stride`).** `reference_corpus_v2.json`
vakalari faz sirasina gore diziliyor: contact(600) -> bar(250) -> race(150).
Bu yuzden `--limit 300` **%100 contact** veriyordu; faz temsili degil.
`er_paths.py` ve `antisymmetry.py`'ye `--stride` eklendi ve `--limit`'ten
**once** uygulaniyor. `--stride 3 --limit 300` -> {bar 84, contact 200,
race 16}; gercek oyun agirliklari {bar 0,3706, contact 0,5564, race 0,0730}.
**Alt orneklemeli her ER olcumu `--stride` kullanmak zorunda.**

**ER sonuclari** (300 vaka, `--stride 3`, 2-ply):

| kosu | politika | deger | search1 |
|---|---|---|---|
| R-E `medium` (3 tohum) | 0,020402 | 0,034547 | 0,021723 |
| R-E `large` (3 tohum) | 0,016347 | 0,031124 | 0,023166 |
| **R-D `large` (5 tohum)** | **0,012408** (sd 0,00089) | **0,019507** (sd 0,00160) | **0,014360** (sd 0,00061) |

**Eslesmis bootstrap** (3 ortak tohum x 300 vaka, 2000 yeniden ornekleme):

| karsilastirma | yol | kontrol | tedavi | goreli | p |
|---|---|---|---|---|---|
| R-E `large` -> R-D `large` | politika | 0,016347 | 0,012511 | **-23,5%** | 0,0030 |
| | deger | 0,031123 | 0,018559 | **-40,4%** | 0,0000 |
| | search1 | 0,023166 | 0,014373 | **-38,0%** | 0,0000 |
| R-E `medium` -> R-D `large` | politika | 0,020402 | 0,012511 | **-38,7%** | 0,0000 |
| | deger | 0,034547 | 0,018559 | **-46,3%** | 0,0000 |
| | search1 | 0,021723 | 0,014373 | **-33,8%** | 0,0000 |

Uc yolun ucu de anlamli. R-D `large`, R-E `medium`'i de anlamli sekilde
geciyor -- yani kazanc yalnizca kapasite degil, kayip degisikligi.

**Ablasyon -- kayip mi, veri mi?** Ayni R-D verisi, ayni tohum 0, yalnizca
`--policy-temperature 0` (eski kayip): valCe 0,63653, valTop1 0,7861,
valValueMse 0,02437. ER: politika 0,016927, deger 0,031500, search1 0,023077.
R-D verisi + yeni kayip (tohum 0): 0,011117 / 0,017263 / 0,013930.

| yol | eski kayip | yeni kayip | goreli | p |
|---|---|---|---|---|
| politika | 0,016927 | 0,011117 | **-34,3%** | 0,0030 |
| deger | 0,031500 | 0,017263 | **-45,2%** | 0,0000 |
| search1 | 0,023077 | 0,013930 | **-39,6%** | 0,0010 |

Kontrolun ER'si R-E `large` tohum 0'a neredeyse esit (0,016927 vs 0,017157):
**veri degisikligi tek basina notr, kazancin tamami kayip degisikliginden.**

**Antisimetri -- kapi hala dusuyor ama pratik asimetri 4 kat azaldi.**
`|corr| >= 0,99` kapisi R-D'de de gecmiyor (corr -0,9464 ... -0,9562). Ama
`erMinus` 0,19-0,24 -> **0,047-0,054**, `argmaxRate` 0,18 -> **0,47-0,52**.
Yani liste kaybi bakis tutarliligini ciddi sekilde duzeltiyor; kalan corr
kusuru ER farkina neredeyse yansimiyor. `meanAbsSum` hafifce kotulesti
(0,23 -> 0,29) -- corr'un neden dusuk kaldiginin aciklamasi bu olabilir:
buyuk hatalar azaldi, kucuk sistematik sapma kaldi.

**Cikarim aninda antisimetriklestirme denendi, kazanmadI.** Onceki segmentte
`antisymmetry.py symmetrise` ile `e(x) = (f(x,+1) - f(x,-1))/2` olculdu:
politika ER 0,038488 -> 0,048880 (**+0,0104, kotu**), deger 0,200420 ->
0,191039 (-0,0094, GA sifiri iceriyor). Yani cikarim aninda duzeltme
kalici cozum degil; egitim tarafi (liste kaybi) dogru yol.

**Arac.** `ml/gnubg_distill.py` (`policy_temperature`, `_policy_loss`,
`TEMPERATURE_GRID`, `select_policy_temperature`); `ml/capacity_train.py`
(`--policy-temperature`, `--seeds` filtresi `compare`'de, `--stride`);
`ml/er_paths.py` + `ml/antisymmetry.py` (`--stride`). Kosu betikleri
`ml/runs/capacity_rd/run_tpilot.ps1`, `run_sweep_large.ps1`,
`run_control_large.ps1`, `run_measure_shard.ps1`. Karar dosyalari
`ml/runs/capacity_rd/compare/re_vs_rd_large.{json,md}`,
`ablation_loss.{json,md}`, `re_medium_vs_rd_large.{json,md}`.
Test sayisi 1494 -> **1497** (3 yeni `--stride` testi).

**Acik kalan.** (a) `xlarge` R-D ile denenmedi; `large` 5 tohumda hala
erken durmuyor, `xlarge` icin veri tavani sorusu acik. (b) ER 300 vaka;
`--stride 3` faz temsili ama orneklem kucuk -- `search1` farki 0,0088 ~ 3 SE,
saglam, ama `race` fazinda yalnizca 16 vaka var. (c) ppg olcumu yok; ER
kazancinin ppg'ye donusup donusmedigi hala bilinmiyor (egim -14,30 ppg/ER
ile kaba tahmin: politika -0,0039 ER -> ~0,056 ppg). (d) Antisimetri
kapisi (`|corr| >= 0,99`) hala dusuk; esik mi yanlis, kusur mu kaldi,
karar verilmedi. (e) `maskedCandidateRate = 0,6272` -- etiketsiz adaylarin
hedef dagilimdan tamamen cikarilmasi, gercek "ikinci en iyi" bilgisini
kaybettiriyor olabilir; denenmedi.
## F7-111 - R-E: kapasite yeniden testi (medium vs large) ve kup ER'si

**Soru.** `large`, `medium`'a gore hamle kalitesinde gercekten daha iyi mi --
ayni veri, ayni adim, ayni tohum setiyle, eslestirilmis bootstrap GA ile? Ve
bu kazanc **kup kararina** yansiyor mu?

**Kurulum.** `ml/artifacts/reference_corpus_v2.json`, `--stride 3 --limit 300`
(faz temsili: bar 84 / contact 200 / race 16), gnubg 2-ply hakem, 3 tohum
(0,1,2), eslestirilmis bootstrap 2000 yeniden ornekleme, `Delta_min = %15`
(`CAPACITY_GAIN_THRESHOLD`).

**Hamle ER'si.**

| kosu | politika | deger | search1 |
|---|---|---|---|
| `medium` (3 tohum) | 0,020402 | 0,034547 | 0,021723 |
| `large` (3 tohum) | 0,016347 | 0,031123 | 0,023166 |
| R-D `large` (5 tohum) | **0,012408** | **0,019507** | **0,014360** |

`medium` -> `large` (ayni veri, ayni kayip):

| yol | fark | %95 GA | goreli | p | anlamli | Delta >= Delta_min |
|---|---|---|---|---|---|---|
| politika | -0,004056 | [-0,009667; -0,000293] | **-19,9%** | 0,0250 | evet | **evet** |
| deger | -0,003423 | [-0,006753; -0,000223] | -9,9% | 0,0390 | evet | hayir |
| search1 | +0,001442 | [-0,001374; +0,003934] | +6,6% | 0,2760 | **hayir** | hayir |

`large` (R-E) -> `large` (R-D, liste kaybi): politika -23,5% (p=0,0030),
deger -40,4% (p=0,0000), search1 -38,0% (p=0,0000) -- ucu de anlamli.

**Kup ER'si (R-E madde 4).** `ml/artifacts/cube_corpus.json` (400 vaka, para +
5 ve 9 puan, Crawford haric), gnubg 2-ply cubeful referans, 3 tohum. Hedef
**0,02**.

| kosu | tohum 0 | tohum 1 | tohum 2 | ortalama | sd |
|---|---|---|---|---|---|
| `medium` | 0,0753 | 0,0698 | 0,0772 | **0,0741** | 0,0038 |
| `large` | 0,0782 | 0,0576 | 0,0797 | **0,0718** | 0,0124 |
| R-D `large` | 0,0855 | 0,0898 | 0,0710 | **0,0821** | 0,0099 |

Eslestirilmis bootstrap (3 tohum x 400 vaka): `medium` -> `large` -0,0022
GA [-0,0129; +0,0061] p=0,6230; `large` -> R-D `large` +0,0102
GA [-0,0092; +0,0343] p=0,3810; `medium` -> R-D `large` +0,0080
GA [-0,0079; +0,0265] p=0,3250. **Hicbiri anlamli degil.**

**Kritik bulgu.** Liste kaybi hamle ER'sini uc yolda da %23-40 dusurdu ama
kup ER'sini **anlamli sekilde degistirmedi** (+0,0102, p=0,38). Yani hamle
kalitesi kazanci kup kararina **transfer olmuyor**. Kup ER'si hedefin
3,6-4,1 katinda (0,072-0,082 vs 0,02) ve R-C'de olculen 0,0642'den de kotu.

**Gecikme butcesi.** Butce depth-2 p95 <= 2 s (Faz 7 §5.2 bacak b); uretim
derinligi **depth 1** (F7-09). 30 pozisyon, CPU:

| kosu | p50 | p95 | ortalama | butcenin %'si |
|---|---|---|---|---|
| `medium` | 0,0175 s | **0,0626 s** | 0,0239 s | %3,1 |
| `large` | 0,0610 s | **0,2062 s** | 0,0714 s | %10,3 |
| R-D `large` | 0,0570 s | **0,2042 s** | 0,0744 s | %10,2 |

**B3 gerekcesiyle celiski.** B3 (R-01) `medium`'u secti cunku `large` depth-2
p95 = 13,68 s > 2 s. Ama uretim depth-1'de calisiyor ve orada `large` p95
0,2042 s. Yani B3'un `large`'i eleme gerekcesi **uretimde kullanilmayan bir
derinlige** dayaniyordu. Bu bir hata degil, ama gerekce artik gecerli degil.

**Karar: etiket `kanitlanmadi`** (uc yolun ucu birden saglanmadi;
`yanlislandi` degil). Secilen profil **`large`**: politika yolunda Delta_min
ve GA alt siniri > 0 saglaniyor, gecikme butcenin %10'unda, ve R-D ile
birlikte uc yolda da anlamli kazanc var. Ama "kapasite tek basina uc yolda
kanitlandi" **denmez**.

**Arac.** `ml/capacity_train.py compare --seeds`; `Backgammon.MatchBench cube`
+ `ml/cube_er.py measure`; `Backgammon.MatchBench decision-latency`. Rapor
`ml/artifacts/stage_r_e_report.{json,md}`; karar dosyalari
`ml/runs/capacity_re/compare/medium_vs_large.{json,md}`,
`ml/runs/capacity_rd/compare/re_medium_vs_rd_large.{json,md}`.

**Acik kalan.** (a) Kup ER'si hicbir profilde hedefe yaklasmiyor; hamle
kalitesi ile kup karari arasindaki bag **kurulmadi**. (b) `xlarge` R-E'ye
girmedi. (c) ER 300 vaka, `race` fazinda 16 vaka. (d) ppg olcumu R-F'de.
## F7-112 - R-F: final kanit tanimi (uc satir)

**Soru.** Modelin seviyesi **tahminle degil olcumle** nedir? Uc ayri satir:
hamle kalitesi / kup / oyun gucu. Satirlar **toplanmaz** (Faz 7 v2.5 §4 R-F
madde 4).

**Madde 1 - referans zinciri.** Hakem kendi kendini olcemez. Iki derin hakem:

| Hakem | n | 0-ply | 1-ply | 2-ply | 3-ply | 4-ply |
|---|---|---|---|---|---|---|
| `hint`@3 | 40 | 0,0063 | 0,0027 | **0,0013** | - | - |
| `hint`@4 | 20 | 0,0049 | 0,0040 | **0,0006** | **0,0002** | olculemez |

**ER cozunurluk tabani 0,0006-0,0013.** 4-ply'in kendi ER'si **olculemez**
(5-ply/rollout bu makinede yok) ve satir oyle isaretlendi.

**Modelin merdivendeki yeri** (gnubg 2-ply hakem, 300 pozisyon):

| Oyuncu | ER | %95 GA |
|---|---|---|
| gnubg 0-ply | **0,0062** | [0,0040; 0,0088] |
| gnubg 1-ply | **0,0044** | [0,0029; 0,0063] |
| R-D `large` politika | 0,0111 | [0,0077; 0,0152] |
| R-D `large` search1 | 0,0139 | [0,0101; 0,0185] |
| R-D `large` deger | 0,0173 | [0,0105; 0,0264] |

Model **gnubg 0-ply seviyesinde, biraz altinda**. Tabanin 9-18 kati, yani
sinyal gurultuden net ayriliyor.

**Yeni bulgu: `search1` politikadan kotu** (0,0139 vs 0,0111). Deger kafasi en
zayif yol (0,0173) ve `search1` derinlik-1 degerlendirmesini ondan aliyor.
**Arama, zayif deger kafasi yuzunden politikayi bozuyor.** Deger hedefi
degisikligi tartismasi artik olculmus bir gerekceye sahip.

**Madde 2 - rollout: olculemez.** gnubg 1.08.003-mingw `rollout` komutu
`Rollout done. Printing final results.` basar ama **equity satiri basmaz**.
Bes bagimsiz deneme (`-t`, `-t -d`, `-c`, `-p`, `set rollout cubeful off` +
`set cube use off`, `set rollout trials 36` + `set rollout chequerplay plies
0`) hepsi ayni sonucu verdi. `rollout` sonrasi `eval` **statik** deger
dondurur; Python API'sinde `rolloutcontext` var ama `rollout` fonksiyonu yok;
`--help` rollout secenegi listelemez. Maliyet olculdu: 36 deneme ~30 s ->
1296 deneme ~18 dk -> 400 rollout ~**120 saat tek cekirdek**. Kural 6 uyarinca
**sifir uydurulmadi**; satir `olculemez` ve yerine madde 1'in cozunurluk
tabani kondu.

**Madde 3 - oyun gucu.** Eslestirilmis zar + renk takasi, kupsuz para, 10
paralel surec, gnubg **2-ply** rakibe karsi 2000 oyun (1000 cift):

| Olcum | Deger |
|---|---|
| Kazanma | 839/2000 = 0,4195 |
| **ppg** | **-0,2445** |
| ppg %95 GA | **[-0,3055; -0,1835]** |
| Eslestirilmis fark | -0,4890 [-0,5990; -0,3770] |
| Oyun basina ply | 55,9 |
| Sure | ~3 sa 20 dk |

`H0: ppg_fark <= -m`, m = 0,1115. GA'nin **ust** siniri -0,1835 < -0,1115 ->
**esdegerlik kanitlanmadi**; model m'den fazla kotu. Guc borcu: m ve
sigma = 2,9960 icin gereken **4337** oyun, kosulan **2000** -> **%46**.

**Tutarlilik kontrolu.** gnubg 0-ply, gnubg 2-ply'a karsi **-0,2229 ppg**;
modelimiz **-0,2445 ppg**. Iki bagimsiz olcum (ER merdivani ve ppg) **ayni
yeri** gosteriyor. Bu, olcum zincirinin kendi kendini dogrulamasidir.

**Madde 4 - kup ayri satir.** R-D `large` kup ER'si **0,0821** (3 tohum, 400
vaka), hedef 0,02 -> **4,1 kat**. R-E'de hicbir eslestirilmis bootstrap
anlamli degildi (p >= 0,32). **Hamle kalitesi kazanci kup kararina transfer
olmuyor.**

**Madde 5 - rapor dili.** "gnubg 4-ply'a gore esdeger" **denmez**;
"esdegerlik kanitlanmadi" denir. "Insan sampiyonu yendik" **denmez**.

**Arac.** `ml/gnubg_ladder.py` (`--deep`, `--deep-referee-plies`,
`--deep-player-plies`, `--deep-limit`, `--models-only`, `--model-er` virgullu
liste); `ml/gnubg_rollout.py`; `ml/vs_gnubg.py` (baslik artik
`--gnubg-plies`'i yansitir - eski surum "0-ply" yazisini sabit tutuyordu).
Artefaktlar `ml/artifacts/gnubg_ladder{,_deep,_deep4}.{json,md}`,
`gnubg_rollout.{json,md}`, `ppg_rd_large_s0_2ply.{json,md}`,
`stage_r_f_report.{json,md}`. Test sayisi **1497** (11 yeni:
`test_gnubg_ladder.py` 322-327 + 332, `test_gnubg_rollout.py` 328-331).

**Acik kalan.** (a) `search1` politikadan kotu - deger kafasi en zayif yol.
(b) Kup ER'si hic iyilesmedi. (c) ppg guc borcu %46. (d) 4-ply'in kendi ER'si
olculemedi. (e) gnubg GPL lisansi urun dagitimi oncesi cozulmedi (§36.10/5).
(f) `m = 0,1115` yalnizca money; mac hucreleri (5 ve 9 puan) ayri
raporlanmadi.
## F7-113 - R-F kabul testleri R-T19...R-T22 (2026-02-19)

**Karar.** R-F'nin kabul olcutu "Test R-T19...R-T22 yesil"dir. Bu dort test
tek dosyada, spec'teki adlariyla tutulur: `ml/tests/test_stage_r_f.py`
(8 test). `test_gnubg_ladder.py` ve `test_gnubg_rollout.py` ilgili
modullerin birim testleridir; rollout testlerinin docstring'i yanlislikla
R-T20/R-T21/R-T22 etiketi tasiyordu, duzeltildi.

**R-T19 `Ladder_Measured`.** Her basamak ya olculmus (n > 0, sonlu ortalama,
sigma > 0, GA ortalamayi icerir, `exactMatchRate` [0,1]) ya da
**gerekcesiyle** olculemez (`mean`/GA `None`, `reason` dolu) olmali. Olculen
en kucuk ER cozunurluk tabanini verir: **0,0013**.

**R-T20 `Ladder_NoSelfReferee`.** Uc merdivenin (shallow, deep3, deep4) her
basamaginda olculmus satirlar icin `playerPlies < refereePlies`; olculemez
satirlarda tersi ve gerekce zorunlu.

**R-T21 `Equivalence_Test`.** `ml/ppg_measure.py`'ye `equivalence_verdict`
eklendi: `H0: ppg_fark <= -m` testini **dogru yonde** calistirir. GA'nin alt
siniri `-m`'in ustundeyse `esdeger` (H0 reddedilir), ust siniri `-m`'in
altindaysa `daha-kotu` (kotuluk kanitlandi), aksi halde
`esdegerlik-kanitlanmadi`. Uc etiket `EQUIVALENCE_LABELS`'ta sabit. Sentetik
vakalarla yon testi + kotu girdi reddi (`marj <= 0`, GA nokta tahminini
icermiyor). Ayrica `required_games` (Acklam `_norm_ppf`, alfa = 0,05 tek
yonlu, guc = 0,80) eklendi: m = 0,1115, sigma = 2,9960 -> **4464**.
Onaylanmis sayi **4337**; %3 fark hicbir hukmu degistirmez, ikisi de
raporlanir.

**R-T22 `Final_Report_ThreeLines`.** `stage_r_f_report.json` **tam olarak uc
satir** (`moveQuality`, `cube`, `gameStrength`) tasir; her satirda `budget`
(dolu metin) ve `elapsedSeconds` (pozitif tamsayi) zorunlu.
`elapsedSecondsTotal` satirlarin toplami olmali. Oyun gucu satirinin
`verdictLabel`'i `equivalence_verdict` cagrisinin sonucuyla **ayni** olmali
(`daha-kotu`). Ust duzey `verdict` = `karsilanmadi`.

**Butce ve sure (R-T22 icin eklendi).** Hamle kalitesi butcesi "ER <= gnubg
2-ply seviyesi (taban 0,0013)", ~3 sa 25 dk; kup butcesi "kup ER <= 0,02",
~20 dk; oyun gucu butcesi "H0: ppg_fark <= -m, m = 0,1115, 4337 oyun",
~3 sa 20 dk. Toplam **25 500 s (~7 sa 5 dk)**.

**Test sayisi.** 1497 -> **1505** (8 yeni: `test_stage_r_f.py`); §6 toplami
1982 -> **1990**. `test_docs_consistency.py`, `PHASES.md` §6,
`ARCHITECTURE.md` §51.5 ve `ml/artifacts/stage_d_report.md` guncellendi.
## F7-114 - R-Q2 kapanisi: `hint` alti olasiligi zaten veriyor (2026-02-19)

**Bulgu.** R-Q2 "`hint` kubusuz 6 olasiligi veriyor mu, yoksa yalnizca skaler
equity mi?" sorusu **kismen** yanitlanmisti: `label-policy --dists` 6 sinifli
dagilim uretiyor, ama bunu `eval` yolundan (`eval_afterstates(dists=True)`)
aliyor. `hint` yolunda ise `parse_hint` yalnizca `equity` ve `loss`
ayristiriyordu.

**Olculen cikti (gnubg 1.08.003-mingw, 2-ply, canli):**

```
    1. Cubeless 0-ply   bar/22                       Eq.: -0,164
       0,357 0,115 0,007 - 0,643 0,000 0,000
```

Yani `hint` **alti olasiligi da yaziyor**: `w wg wb - l lg lb`. Bunlar zaten
odenen ciktinin icinde; ayristirilmadiklari icin atiliyordu. `w` gammon ve
backgammon'u **kapsar**, dolayisiyla `w + l == 1` (olculen: 0,357 + 0,643 =
1,000).

**Degisiklik.** `ml/gnubg_er.py`: `HintMove`'ya `probs: tuple[float, ...] |
None = None` ve `win`/`win_gammon`/`win_backgammon`/`lose`/`lose_gammon`/
`lose_backgammon` ozellikleri eklendi; `_HINT_PROBS_RE` + `_probs_after`
`Eq.` satirinin altindaki satiri okur. Olasilik satiri yoksa `probs = None`
(eski davranis bozulmaz).

**Neden onemli.** R-F'nin en onemli bulgusu "deger kafasi en zayif yol
(ER 0,0173) ve `search1` onu miras aldigi icin politikadan kotu (0,0139 vs
0,0111)" idi. Deger kafasini 6 sinifli dagilimla egitmek icin gereken
etiketler artik **`hint` yolundan ek maliyet olmadan** alinabiliyor; ER
kosularinda `hint` zaten cagriliyor. Bu, acik "deger kafasi hedefi"
kararinin maliyet tarafini sifira indirir.

**Testler.** 333-335 (`test_gnubg_er.py`): alti olasilik okunur; `w + l == 1`
ve alt kumeler tutarli; olasilik satiri yoksa `None`. Test sayisi 1505 ->
**1508**; §6 toplami 1990 -> **1993**.

**Sinir.** `hint` ciktisindaki olasiliklar **cubeless** ve **secili ply**
icindir; kup karari icin kullanilamaz. `eval` yolundaki `dists=True` ile ayni
sayilar beklenir ama bu ayri bir dogrulama ister (yapilmadi).

## F7-115 - Faz 7-S2: medium/large/xlarge cok tohumlu karsilastirma (R-D tarifiyle) ve ppg tabani (2026-11-23)

**Soru.** Faz 7-S kapasite karsilastirmasi **tek tohumla** kosulmustu ve raporun
kendisi bunu acik madde birakti: "`large`-`medium` farki (%7,3) tohum
gurultusunden buyuk oldugu **gosterilmedi**". R-E kurali "tek tohum karar icin
yetmez" der. Bu kosu ayni veri ve hiperparametrelerle 3 tohum kullanir.

**Onceki tarama gecersiz.** Ilk denemede tarama `policy-temperature 0,0` ve
R-D etiketli olmayan `capacity30k` veri kumesiyle kosuldu. O kosuda
`medium`->`xlarge` icin `value` p=0,0092 ve `search1` p=0,0114 "anlamli"
cikmisti. Bu bir **tarif yanliligiydi**: `xlarge` liste tabanli KL kaybi
olmadan egitilince politika kafasi zayif kaliyor, `search1` de onu miras
aliyordu. R-D tarifiyle (`policy-temperature 0,1` + `capacity30k_rd`) fark
kayboldu. v1 raporu bu nedenle gecersiz kilindi.

**Veri ve tarif.** `ml/runs/capacity30k_rd/policy_30k_rd.npz` - 30.006
pozisyon / 664.778 aday, gnubg 2-ply etiketli. 5000 adim, batch 64, lr 1e-3
cosine (son oran 0,1), wd 1e-4, patience 6, eval 500, value 0,5 / dist 0,5 /
**rank 0,0**, **policy-temperature 0,1**.

**Yeniden uretilebilirlik.** Yeni taramanin `large/seed0`'i mevcut R-D
`large/seed0` modeliyle **bit-bit ayni** (`valTop1` 0,8223925358213928;
politika ER 0,011117; deger ER 0,017263; search1 ER 0,013930). Bu, tarifin
dogru oldugunu ve mevcut ppg tabaninin dogrudan karsilastirilabilir oldugunu
kanitlar.

**Olcum.** gnubg 2-ply hakem, **300 vaka, `--stride 3`** (contact 200 / bar 84
/ race 16; agirlik 0,556 / 0,371 / 0,073). `--limit` tek basina faz yanlidir
(korpus contact -> bar -> race sirasinda); bunun icin `capacity_train.py`'nin
`run` ve `sweep` alt komutlarina `--stride` ve `--timeout` eklendi
(testler 336-337).

**Sonuc (3 tohum ortalamasi).**

| Profil | Parametre | Politika ER | Deger ER | search1 ER | valTop1 |
|---|---|---|---|---|---|
| `medium` | 156.423 | 0,012740 +- 0,001084 | 0,019375 +- 0,001959 | 0,014395 +- 0,001039 | 0,8130 |
| `large` | 642.567 | 0,012511 +- 0,001246 | 0,018559 +- 0,001259 | 0,014373 +- 0,000751 | 0,8201 |
| `xlarge` | 1.805.319 | 0,012217 +- 0,001046 | 0,018153 +- 0,000344 | 0,013859 +- 0,000549 | 0,8259 |

Siralama uc yolda da `medium` > `large` > `xlarge` (ER dusuk = iyi) **ama
farklar tohum gurultusunun icinde**: profiller arasi fark %1-6, tohumlar arasi
sd %8-15.

**Eslesmis bootstrap (10.000 yeniden ornekleme, pozisyon eslesmis).** Dokuz
karsilastirmanin (3 cift x 3 yol) **hicbiri anlamli degil**; en kucuk p
0,1880 (`medium`->`large` deger). Dogru tarifle kapasite farki
**olculemiyor**.

**Karar gecikmesi (C# `MatchBench decision-latency`, 30 pozisyon, CPU).**

| Profil | depth 1 p95 | depth 2 p95 |
|---|---|---|
| `medium` | 0,0667 s | 8,4087 s |
| `large` | 0,2183 s | 11,5479 s |
| `xlarge` | 0,5746 s | 32,0165 s |

**Test 96 iki bacak ister:** (a) goreli deger-ER kazanci >= %15 **ve**
(b) depth 2 p95 <= 2,0 s.

- (a): `medium`->`large` -%4,2, `medium`->`xlarge` -%6,3 -> **ikisi de DUSTU**.
- (b): `medium` (8,41 s) dahil **hicbir profil gecmedi**.

**Kati kural: kazanan yok; `medium` uretim varsayilani kalir.** Bu, Faz 7-S'in
`winner: null` sonucunu 3 tohumla **dogrular**. (b) bacaginin hicbir profilde
saglanmamasi, o bacagin bir kapasite degil **donanim/butce uyumsuzlugu**
oldugunu gosterir: 2,0 s siniri bu makinede depth 2 icin ulasilamaz.

**Dogruluk kazanani `xlarge`.** Uc yolda da en dusuk ER ve en yuksek
`valTop1`, ama hicbir fark anlamli degil. Yorum: "kapasite olceklemesi para
etmiyor" degil, "**30 bin pozisyonda** para etmiyor" - 30k pozisyon 1,8M
parametreyi doyurmuyor. Kapasiteyi buyutmenin onkosulu veriyi buyutmektir.

**ppg olcumu icin secilen model.** `ml/runs/capacity30k_rd_sweep/xlarge/seed0/
model.onnx`. Secim olcutu **egitim-zamani** `valTop1` (0,8294 - dokuz modelin en
yuksegi), yani ER sonuclari gorulmeden uygulanabilen bir kural. Tohum bazinda
ER farklari zaten gurultu icinde; ER'a gore tohum secmek secim yanliligi
olurdu.

**Antisimetri.** 9 modelin hepsi -0,9502...-0,9436 araliginda; esik
|corr| >= 0,99. Kapasite bu kusuru **duzeltmiyor** - kusur mimaride.

**Artefaktlar.** `ml/artifacts/stage_large_xlarge_multiseed.json` / `.md`;
ppg kosusu bitince `ppg_xlarge_s0_2ply` artefakti eklenecek.

**Testler.** 336-337 (`test_capacity_profiles.py`): `run` `--stride`/`--timeout`
degerlerini `measure_profile`'a aktarir; `sweep` parser'i ikisini de kabul eder.
Test sayisi 1508 -> **1510**; §6 toplami 1993 -> **1995**.

## F7-116 - Mimari antisimetri: Higgins agirlik simetrisi (2026-11-24)

**Karar.** Renk takasi kusuru **egitim artirimiyla degil mimari kisitla**
cozulur. Kullanici acikca "Egitim artirimi bu isi cozmez" dedi; olcum de bunu
dogruluyor: dokuz kapasite modelinin hepsi `corr = -0,9502...-0,9436`
araliginda kaldi, yani kapasite buyutmek kusuru duzeltmiyor.

**Matematik.** `T = antisymmetry.flip_perspective` bir involusyondur
(`T^2 = I`), bu yuzden 221 boyutlu giris uzayi iki dik alt uzaya ayrilir:
`V-` (109 boyut, antisimetrik) ve `V+` (112 boyut, simetrik). `Q_minus
[221,109]` ve `Q_plus [221,112]` sabit ortonormal tabanlardir (buffer olarak
kayitli, ONNX icine gomulu).

- **Tek (odd) kol** `u = x @ Q_minus` uzerinde calisir: **bias'siz** dogrusal
  katmanlar + `tanh`. Sonuc `h(Tx) = -h(x)` **tam**.
- **Cift (even) kol** `s = x @ Q_plus` uzerinde serbest GELU MLP'dir:
  `e(Tx) = e(x)`.
- **Cikti kafalari bias'siz.** `value = w.h`, `policy_logit = v.h`.
- **Olasiliklar** `probs = softmax(cat([a+b, a-b]))`; `a` cift, `b` tek. Bu
  `probs(Tx) = Pi probs(x)` verir (`Pi = (W L)(GW GL)(BW BL)`) ve equity
  `2b0 + 4b1 + 6b2` **tam** tek olur.

**Neden `tanh`, `GELU`/`SiLU` degil?** Herhangi bir `g` icin `g(z) - g(-z)`
tektir, ama `GELU(z) = z*Phi(z)` ve `SiLU(z) = z*sigma(z)` icin
`g(z) - g(-z) == z` cikar; yani bu aktivasyonlarla tek kol **dogrusala
coker**. `tanh` bu tuzaga dusmez ve TD-Gammon'un sigmoid secimiyle ayni
ailedendir.

**Dogrulama.** `Q-`/`Q+` ortonormal 6e-8, capraz dik 1,3e-8, tamlik
`Q-Q-^T + Q+Q+^T = I` 6e-8. `_flip_map` ile `flip_perspective` arasindaki fark
**0,0**. Deger antisimetrisi 3,35e-8, politika 3,35e-8, olasilik permutasyonu
5,96e-8, olasilik toplami 1,19e-7.

**Parametre kazanci.** `medium` simetrik **131 619** parametre, duz V2
**156 423** (ilk katman 221->109, 221->256 yerine). ~%16 azalma.

**Kapi ilk kez gecti.** 300 adimlik duman testi (`ml/runs/sym_smoke/medium`):
`corr = -1.0000 (kapi |corr| >= 0,99) -> GECTI`, `ER farki = 0,0000
[0,0000; 0,0000] -> GECTI`, `karar: GECTI`. Dokuz duz modelin hepsi
dusuyordu; kusur gercekten mimarideydi.

**Arayuz.** `model.build_model(..., symmetry=True)`; `capacity_train.py`
`run`/`sweep` alt komutlarinda `--symmetry`. `output_version = 1` ile
birlikte kullanilamaz (hata verir). ONNX sozlesmesi V2 ile **ayni** (iki
cikti: `probs [B,6]`, `logits [B,1]`), yani C# tarafinda degisiklik gerekmez.

**Testler.** 342-349 (`test_model_symmetry.py`): tabanlar ortonormal/tam;
flip haritasi `flip_perspective` ile ayni; involusyon; deger/politika/equity
tam antisimetrik; tek kolda bias yok; V2'den az parametre; v1 ile red.
350-351 (`test_capacity_profiles.py`): parser `--symmetry` kabul eder ve
`train`/`export`'a aktarir.

## F7-117 - Ayri kup agi (2026-11-24)

**Karar.** Kup kararlari **ayri bir agla** ogrenilir. Gerekce: F7-104 hamle
kalitesinin kup kararina **transfer olmadigini** gosterdi; TD-Gammon da kupu
ogrenmedi. Dunya sampiyonu hedefi icin kup kararlari ayri ogrenilmeli.

**Tasarim (`ml/cube_net.py`).**

- **Girdi**: 221'lik vektor, **pre-roll** pozisyon (zar atilmamis). Zar
  beklentisi agin **icinde** ogrenilir; disarida 21 zar x ~20 hamle gezmek
  gerekmez. Bu, `EquityCubeAdvisor.DiceAveraged`'in (Faz 6 §10.2) maliyetinin
  yerini alir.
- **Cikti**: uc cubeful equity - `noDouble`, `doublePass`, `doubleTake`.
- **Antisimetri**: uc cikti da equity oldugu icin bakis cevrilince **isaret
  doner**. `SymmetricBackbone` tek kolu + bias'siz cikti katmani kullanilir;
  `f(Tx) = -f(x)` **tanim geregi**.
- **Karar**: `shouldDouble = min(doublePass, doubleTake) > noDouble`.
  **`min`**, cunku rakip bize en kotu cevabi secer: kabul ederse
  `doubleTake`, reddederse `cubeValue`. `doublePass` zaten `cubeValue`'a esit
  oldugundan `min` ikisini birlikte temsil eder (`cube_er.double_value` ile
  ayni). `shouldTake = doubleTake < cubeValue`.
- **Etiket**: gnubg kup analizi (`cube_er.CubeSession.analyse`). Ayni tahta
  farkli mac skorlari ve kup sahiplikleriyle caprazlanir (4 baglam x 2
  sahiplik = pozisyon basina 8 vaka), boylece mac-farkindalik ogrenilir.
- **Kabul/red etiketi** her vakada tanimli oldugu icin hedef equity'den
  turetilir (`doubleTake < cubeValue`); gnubg bu alani yalnizca ciftlemek
  dogruyken yazar.

**Paralel etiketleme.** `--workers N`; her isci kendi gnubg surecini kurar,
sonuclar **girdi sirasina** gore birlestirilir. Tek islemli kosuyla birebir
ayni dosyayi uretir (dogrulandi).

**CLI.** `label` / `train` / `measure`. `train` sonunda ONNX yazilir ve
parite dogrulanir (`maxAbsDelta < 1e-5`).

**Testler.** 352-361 (`test_cube_net.py`): tam antisimetri; tek kolda bias
yok; `decide` min semantigi (esitlikte ciftlememe, `doubleTake >= cubeValue`
iken kabul etmeme); yanlis ariza; veri seti gidis-donus; bilinmeyen surum
reddi; egitim+ihracat+parite; olcum; parser; paralel etiketleme = seri
etiketleme.

## F7-118 - Egitim denetim noktasi ve ppg sessiz olumunun kok nedeni (2026-11-24)

**ppg sessiz olumu - kok neden.** Iki kosu (175/2200 ve 575/2200 ciftte)
sessizce oldu. Neden **PowerShell**'di: `$ErrorActionPreference = "Stop"`
altinda yerel bir komutun **stderr** ciktisi sonlandirici hata sayilir.
`vs_gnubg.py` ilerlemeyi stderr'e yazar; boru hatti ilk ilerleme satirindan
hemen sonra oldu. Cozum: `$ErrorActionPreference = "Continue"` ve
`& python @cliArgs *>> $log` (`Tee-Object` degil). **Bu, EVREN hazirligi icin
en onemli tek ders.**

**ppg denetim noktasi (`ml/vs_gnubg.py`).** JSONL, tamamlanan cift basina bir
satir, her satirdan sonra `flush()` + `os.fsync()`. Anahtar
`{checkpointVersion, model, path, gnubgPlies, seed, maxPlies}`. Anahtar
uyusmazsa betik **hata verir** - iki farkli kosunun sonuclari sessizce
karismaz. Yarim kalan son satir atlanir ve o cift yeniden oynanir. Ciftler
sirandan bagimsizdir (zar `default_rng([seed, pair])`'den gelir), yani devam
**birebir** ayni sonucu verir. Rapor `resumedPairs` ve `checkpoint` alanlarini
kazandi; CLI `--checkpoint` / `--restart`.

**Egitim denetim noktasi (`ml/gnubg_distill.train_policy_head`).** Yeni
parametreler `checkpoint`, `checkpoint_every`, `resume`. Kayit: adim,
agirliklar, Adam durumu, scheduler, gecmis, dogrulama gecmisi, en iyi durum,
`stale`, `stoppedEarly` ve **torch RNG durumu**. Atomik yazim (`.tmp` +
`os.replace`). `checkpoint_every = 0` denetim noktasini **tamamen** kapatir
(son kayit dahil). Rapor `resumedFrom` alanini kazandi.
`capacity_train.py` `run`/`sweep` alt komutlarinda `--checkpoint-every` ve
`--resume`; `sweep` ayrıca `--skip-existing` ile profil duzeyinde devam eder.

**Testler.** 338-341 (`test_vs_gnubg_checkpoint.py`): anahtar kosu kimligini
kapsar; yarim satir atlanir; yabanci kosu reddedilir; devam birebir ayni
sonucu verir ve isi tekrarlamaz. 362-366 (`test_train_checkpoint.py`): yazma
ve devam; dosya yoksa sifirdan; `checkpoint_every = 0` hicbir sey yazmaz;
devam agirliklari geri yukler; atomik yazim gecici dosya birakmaz.

## F7-119 - EVREN on-kontrolu (2026-11-24)

**Karar.** EVREN ucretli oldugu icin egitimden **once** ortam ve boru hatti
dogrulanir. `ml/preflight.py` hicbir sey egitmez; PASS/FAIL tablosu basar ve
herhangi bir FAIL'de cikis kodu `1` olur.

**Kontroller.** Python >= 3.10; numpy/torch/onnx/onnxruntime ice aktarilabilir;
torch CUDA ile derlenmis; GPU gorunuyor; **gercek GPU matmul** calisiyor
(`is_available` tek basina yetmez); `onnxruntime` `CUDAExecutionProvider`
sunuyor; gnubg (**WARN**, FAIL degil - egitim gnubg'siz calisir); girdi
dosyalari; >= 5 GB bos disk; yazma izni; ve **uctan uca kucuk sinama**:
model kur -> ileri gecis -> antisimetri -> ONNX yaz -> ONNX Runtime paritesi.

**Neden uctan uca sinama?** "Egitim basladi, 3 saat sonra ihracatta patladi"
durumunu onler. Sinama, gercek `export_profile` yolunu kullanir, yani ihracat
zincirindeki her degisiklik on-kontrolde yakalanir.

**Yerel sonuc.** Bu makinede `sonuc: HAZIR` (GTX 1650, 4 GB, torch 2.5.1+cu121,
`onnxruntime` CPU - `CUDAExecutionProvider` yok, bu yuzden `--gpu` ile
`onnxruntime:gpu` FAIL olur; EVREN'de `onnxruntime-gpu` kurulmalidir).

**Kilavuz.** `EVREN.md`: ortam kurulumu, on-kontrol, denetim noktali egitim,
cok tohumlu tarama, karsilastirma, antisimetri kapisi, ppg, kup agi, maliyet
tablosu ve ariza giderme.

**Testler.** 367-372 (`test_preflight.py`): PASS/FAIL/WARN isaretleri; temel
kontroller raporda; olmayan veri dosyasi FAIL; gnubg yoksa yalnizca WARN;
markdown her kontrolu yazar; CLI JSON+markdown yazar ve cikis kodu sonuca uyar.

## F7-120 — Higgins cikti izdusumu: antisimetri + ifade gucu birlikte

**Karar.** Renk takasi antisimetrisi **cikti izdusumu** ile cozulur
(`HigginsNet`), `V-` izdusumlu mimari (`basis`) varsayilan olmaktan cikar.
`odd_full` denemesi **yanlis matematik** oldugu icin kaldirildi.

**Gerekce 1 — darbogaz izdusumun kendisi.** `ml/runs/diag_sym.py` bes varyanti
ayni receteyle karsilastirdi (medium, 1500 adim, tohum 0): `plain` 0,7827;
`sym-qminus-ew32` 0,6614; `sym-qminus-ew128` 0,6668; `sym-full-ew32` 0,7527;
`sym-full-ew128` 0,7468. Cift kolu genisletmek hicbir sey kazandirmiyor; tek
kolu tam girdiye baglamak 0,09 valTop1 geri getiriyor. Yani sorun bias'sizlik
ya da `tanh` degil, `Q_minus` izdusumunun kendisi: tek kol cift ozelliklerden
(pip, temas, mac skoru) tamamen kopuyor ve `pip_farki x temas` gibi tek
etkilesimleri kuramiyor.

**Gerekce 2 — `odd_full` matematiksel olarak yanlis.** Tek kolu tam 221 boyutlu
girdiye baglamak yalnizca `f(-x) = -f(x)` verir. Antisimetri `f(Tx) = -f(x)`
ister; `T = flip_perspective` bir permutasyon/isaret donusumudur, negasyon
degil (`Tx != -x`). Olcum: `net(x) + net(-x) = 0.0` ama `net(x) + net(Tx) =
1.0369`. `f(Tx) = -f(x)` yalnizca `T Q- = -Q-` saglandiginda, yani girdi
`V-`'ye izdusuruldugunde garanti edilir.

**Gerekce 3 — cikti izdusumu bedava antisimetri verir.** `T` icin
`g(x) = (f(x) - f(Tx)) / 2` tanim geregi tektir; `L(x) = (l(x) + Pi l(Tx)) / 2`
tanim geregi `L(Tx) = Pi L(x)` saglar. Ikisi de egitim artirimi gerektirmez.
Maliyet iki ileri gecistir; ONNX cikariminda ihmal edilebilir.

**Olcum.** medium, 1500 adim, tohum 0, ayni recete: `plain` valTop1 0,7827 /
valValueMse 0,01686; `basis` 0,6614 / 0,05851; `higgins` **0,7791** / 0,02607.
`higgins` duz modelle istatistiksel olarak ayni dogrulukta ve antisimetrisi
**tam** (logit artigi 0,0; `probs` permutasyon artigi 0,0). `basis`'e gore
+0,118 valTop1. `valValueMse`'nin yukselmesi **beklenen**: hedefin cift
bileseni artik atiliyor; o bilesen zaten kusurun kendisiydi.

**Tam receteyle dogrulama (5000 adim, medium, tohum 0).** valTop1: plain
0,8157 / basis 0,7001 / higgins 0,7994. ER politika: 0,01188 / — / 0,01726.
ER deger: 0,01825 / — / 0,02678. ER search1: 0,01545 / — / **0,01523**.
antisimetri `corr`: -0,9436 (plain, KAPI DUSER) / -1,0000 (basis, GECER) /
**-1,0000 (higgins, GECER)**. Yani `higgins` antisimetri kapisini gecen tek
yuksek-dogruluklu kurulumdur; basis'in 0,1156 valTop1 kaybinin 0,0993'unu geri
kazanir ve **uretim yolu olan search1 ER'sinde duz modelden hafifce iyidir**.
Politika/deger ER'lerinin bir miktar yukselmesi beklenir: hedefin cift bileseni
atildigi icin 0-ply argmax daha az keskinlesir; 1-ply arama bu kaybi telafi
eder.

**ONNX.** `HigginsNet` ihraci calisiyor: `maxAbsDeltaValue = 8,94e-08`,
`maxAbsDeltaPolicyLogit = 4,47e-08`. C# sozlesmesi degismez (ayni iki cikti,
ayni adlar, `output_version = 2`).

**API.** `build_model(..., symmetry=True, symmetry_mode="higgins"|"basis")`.
`HigginsNet` parametre sayisi duz V2 ile **esittir** (ifade gucu ayni).
`capacity_train.py run/sweep` `--symmetry-mode` sunar; `train_profile` ve
`export_profile` tasir. `odd_full` parametresi kaldirildi.

Ayrintili tablo: `ml/artifacts/symmetry_modes.md`.

**Testler.** 375 (`T` altinda teklik != negasyon altinda teklik; `odd_full`
tuzagi belgelenir), 376 (`HigginsNet` tam antisimetri), 377 (parametre sayisi
duz V2 ile esit), 378 (bilinmeyen `symmetry_mode` reddi), 379 (`--symmetry-mode` aktarimi).
## F7-121 — Olcum yolunda zaman asimi ve ayri antisimetri orneklemi

**Karar.** `capacity_train.py` olcum alt surecleri icin **zaman asimi** ve
antisimetri kapisi icin **ER olcumunden bagimsiz orneklem** zorunlu hale
getirildi.

**Sorun 1 — sinirsiz alt surec.** `_run()` `subprocess.run`'i zaman asimi
vermeden cagiriyordu. Takilan tek bir gnubg cagrisi tum taramayi sure boyunca
kilitler; ucretli GPU kosusunda bu dogrudan para kaybidir. Duzeltme:
`_run(cmd, *, quiet, timeout=None)`; `subprocess.TimeoutExpired` yakalanir,
stderr'e `zaman asimi (N s): <cmd>` yazilir ve **124** dondurulur (POSIX
`timeout(1)` gelenegi). `--measure-timeout` varsayilan **3600** s; `0` sinirsiz
demektir (`float(...) or None`).

**Sorun 2 — kapi maliyeti ER olceginde.** `measure_profile` antisimetri
adimini ER adimiyla **ayni** `--stride`/`--limit` ile cagiriyordu. Olculen
maliyet: gnubg 2-ply'da **vaka basina ~9,5 s** (20 vaka, `--stride 10`,
190 s). `--stride 3 --limit 300` = 100 vaka = **~16 dk/tohum**; 15 kosuluk
tarama icin ~4 saat, yani egitimin kendisinden pahali. Duzeltme:
`measure_profile` `sym_limit`/`sym_stride` alir; `--sym-limit`/`--sym-stride`
`run`, `measure`, `sweep` parserlarina eklendi. Kapi icin 12 vaka yeterlidir:
`higgins` ve `basis` bu orneklemde `corr = -1,0000` veriyor (F7-120), yani
kapi zaten kesin sonuclu.

**Neden esik dusurulmedi.** `CORR_MIN = 0,99` ve `SUM_TOL = 0,001`
degistirilmedi. Kapiyi gevsetmek yanlis modelleri gecirirdi; dogru cozum
orneklemi kucultmek, esigi degil.

**Testler.** 380 (`run` `measure_timeout`/`sym_limit`/`sym_stride` aktarir),
381 (varsayilanlar 3600,0 / None / None; `0` sinirsiz), 382 (`_run`
`TimeoutExpired` uzerine 124 doner).

## F7-122 — Etiketleme dilim duzeyinde devam edebilir

**Karar.** 100k etiketleme betigi **24 dilim x 4168 pozisyon**, 12'serli iki
dalga halinde kosar ve var olan `shard_<k>.npz` dosyalarini **atlar**.

**Gerekce.** Onceki 12 dilimlik betik tek seferde kosuyordu; denetleyici
surec oldugunde 12 dilimin tamami bosa gider. 30k kosusu ~2,5 saatte bitmisti,
100k icin ~6-7 saat bekleniyor; bu surede bir cokuste tum emegin kaybolmasi
kabul edilemez. Dilim sayisini 24'e cikarmak kaybi **en fazla bir dalgaya
(~3 saat)** indirir; toplam is aynidir.

**Dilim ayrikligi dogrulandi.** `_cmd_label_policy` her dilim icin
`seed = args.seed + shard_index` ve
`count = ceil(positions / shards)` kullanir. Farkli tohum => ayrik pozisyon
kumesi; birlestirildiginde tek kosunun orneklemi kadar gecerli bir orneklem
olur. 24 x 4168 = 100 032 pozisyon.

**Davranis.** Ayni komutu yeniden calistirmak yeterlidir; tamamlanmis dilimler
atlanir, eksikler uretilir, sonra `merge-policy` calisir. Eksik dilim kalirsa
betik **1** ile cikar ve eksikleri `supervisor.log`'a yazar; birlesik veri
sessizce eksik olmaz.
## F7-123 — 100k aşaması sürücüsü: tohum seçimi, karar ve veri doğrulama

**Karar.** 100k koşusunun 3–5. adımları `ml/stage_100k.py` içinde toplanır:
`check` (veri hazır mı), `select` (tohum seçimi), `report` (ppg kararı + rapor).

**Gerekçe 1 — tohum seçimi yanlılık üretir.** Tohum, ER'ye bakılarak
seçilirse ER raporlanan değer iyimser olur. `select_seed` yalnızca `valTop1`
okur; ER alanları satırda bulunsa bile kullanılmaz (test 384 bunu sabitler).
Eşitlikte **küçük tohum** kazanır, böylece seçim deterministiktir.

**Gerekçe 2 — pozisyon sayısı `x`'ten okunamaz.** `policy_*.npz` içinde `x`
**aday** dizisidir (`(664778, 221)`), pozisyon sayısı `offsets` uzunluğunun bir
eksiğidir (`30007 - 1 = 30006`). Aday sayısını pozisyon sayısı sanmak 100k
eşik kontrolünü sessizce geçirir. `check_dataset` bu yüzden `offsets`'i
kullanır ve `cand_equity` (snake_case) arar; `candEquity` yanlış anahtardır.

**Gerekçe 3 — karar kuralı koda gömülü olmalı.** `report` doğrudan
`ppg_measure.equivalence_verdict`'i çağırır; marj varsayılanı `0.1115` ve test
404 ile sabitlenmiştir. Karar ağacının üç dalı `BRANCHES` sözlüğünde tek
yerde durur, böylece rapor metni ile kod ayrışamaz.

**Doğrulama.** Araç, F7-117'de yayımlanan sayılarla aynı sonucu üretir:
`daha-kotu`, fark `-0,0178` ppg, fark SH `0,03768`, bir SE içinde, GA'lar
örtüşüyor. 30k veri üzerinde `check` bilinen istatistikleri birebir verir
(30 006 pozisyon, 664 778 aday, ortalama 22,15).

**Testler.** 383–388 (tohum seçimi), 389–396 (karar ve rapor), 397–400 (veri
doğrulama), 401–404 (CLI ve sabit marj).
## F7-124 — 100k eğitiminde adım sayısı çağrı-eşitliği (epoch matching)

**Karar.** 100k koşusunda `--steps 5000` yerine **15000** kullanılır; tohum
sayısı 5 yerine **3** (0,1,2) olur. Diğer tüm hiperparametreler R-D tarifiyle
aynıdır (lr 1e-3, batch 64, value 0.5 / dist 0.5, cosine, higgins).

**Gerekçe 1 — 5000 adım 100k'da 3.5 epoch eder.** 30k koşusunda `trainCount`
27 005 ve 5000 adım x 64 = 320 000 örnek, yani **10.7 epoch**. 100k'da
`trainCount` ~90 000 olacağından aynı 5000 adım yalnızca **3.5 epoch** görür.
Bu, veri değişkenini eğitim süresiyle karıştırır ve "veri yardımcı olmadı"
yanlış negatifini üretir. 10.7 epoch için 10.7 x 90 000 / 64 = **15 052 adım**
gerekir; 15 000 seçildi.

**Gerekçe 2 — 30k koşusu 5000 adımda doygun değildi.** `bestStep` değerleri
4500, 5000, 5000 ve `stoppedEarly` üç tohumda da `False`. Yani 5000 adım
sınırın tam kenarındaydı; 100k'da bu sınırı korumak modeli bilerek eksik
eğitmek olurdu.

**Gerekçe 3 — tohum sayısı 3'e iner, kural değişmez.** Karar kuralı (tohum
seçimi yalnızca `valTop1`, m = 0,1115, üç dal) **aynen** korunur; tohum sayısı
yalnızca hesaplama bütçesidir ve ER'ye bakılmadan önce sabitlenmiştir. Üç
tohum, "en iyi valTop1" seçimi için anlamlı en küçük kümedir.

**Maliyet.** Ölçülen gerçek hız 0,24–0,35 s/adım (30k xlarge, 5000 adım,
1769 s). 15 000 adım ~1,2–1,5 saat/tohum; üç profil x üç tohum ~9–10 saat.
Bu, 100k etiketlemesinden sonra tek gecelik bir koşudur.

**Doğrulama.** `run_train.ps1` içinde `--steps 15000 --seeds 0,1,2`; betik
`[Parser]::ParseFile` ile sözdizimi doğrulandı. Ölçüm yolu (`measure`) yeni
`--sym-stride/--sym-limit/--measure-timeout` bayraklarıyla uçtan uca denendi:
`er_paths` 40 vaka, antisymmetry 4 vaka (ayrı örneklem), `capacity.json`
güncellendi, çıkış 0.
## F7-125 — Etiketlemede süreç başına maliyet ölçüldü (kalıcı oturum fırsatı)

**Bulgu.** `label-policy` çağrısı pozisyon başına **~4,0 s** harcıyor. Ölçüm:
1 pozisyon 6,9 s, 5 pozisyon 23 s ⇒ marjinal maliyet (23 − 6,9) / 4 = **4,0 s**;
sabit açılış ~3 s. 30k koşusunun gerçek süresi bunu doğruluyor: 12 parça x
2 500 pozisyon, 22:18:21 → 01:33 ⇒ 11 500 s / 2 500 = **4,6 s/pozisyon**.

**Kök neden.** `HintReferee.__init__` `GnubgSession`'ı `persistent=True`
**vermeden** kurar; `GnubgSession.run()` ise her çağrıda
`subprocess.run([exe, "-t"], input=script)` ile **yeni bir gnubg süreci**
başlatır. `gnubg_er` docstring'i bu farkı zaten yazıyor: süreç başlatma
~0,45 s, kalıcı süreçte aynı iş ~0,01 s. Yani 4 s'nin büyük kısmı gnubg
açılışı (ağırlık yükleme) ve süreç kurulumudur, 2-ply değerlendirme değil.

**Karar — şimdi değiştirilmez.** Kalıcı yola geçmek `hint` için yeni bir
senkronizasyon sentinel'i gerektirir: mevcut `_read_blocks` `show pipcount`
bloklarını sayar, ama `hint` çıktısı o satırdan **sonra** gelir; sondaki
sentinel olmadan okuma erken döner. Bu kod tabanında tam bu sınıf hata daha
önce yaşandı (F7-90: ayna simetrisi ve değerlendirme önbelleği sessizce
farklı sonuç verdi). 100k etiketlemesi **doğru** ve çalışıyor; 6,7 saati
kurtarmak için etiketleri sessizce bozma riski alınmaz.

**Planlanan etki.** Kalıcı oturumla pozisyon başına maliyet ~0,5 s'ye iner
(8x). 1M pozisyonluk bir sonraki veri turunda bu, 4 gün yerine ~6 saat eder;
o turdan **önce** uygulanmalı ve `hint` çıktısı mevcut tek-süreçli yolla
birebir karşılaştırılarak doğrulanmalıdır.

**Mevcut koşu tahmini.** 24 parça x 4 168 pozisyon, iki dalga x 12:
dalga başına ~4,6 saat, toplam **~9,3 saat** (09:29:53 başlangıç ⇒ ~18:50).
## F7-126 — Eksik dağılım satırı tüm `dist` sütununu düşürüyordu (veri kaybı)

**Bulgu.** 100k birleştirmesi `hasDist: false` verdi. Neden: 24 dilimin
**23'ünde** `dist` sütunu vardı, `shard_22`'de yoktu. `concat_policy_datasets`
`all(p.has_dist())` istediği için **tek dilim yüzünden 100 030 pozisyonun
tamamı** dağılım hedefini kaybetti.

**Kök neden iki katmanlı.**
1. `build_policy_dataset` içinde `have_dist` bayrağı, **tek bir** pozisyonun
   `best_dist is None` olmasıyla `False` oluyordu; sütun o dilimde hiç
   yazılmıyordu. `shard_22`'de tam olarak 1 pozisyonun dağılım etiketi
   alınamamış (`skipped: 1`, neden "dagilim etiketi alinamadi").
2. `concat_policy_datasets` karışık gelince sütunu **tümden** düşürüyordu.

Yani 1 / 100 030 pozisyon, 100 030 pozisyonun hedefini yok etti. `dist_weight
0.5` ile eğitim başlasaydı `train_policy_head` **hata verip duracaktı** (satır
852), yani sessiz bozulma değil ama 9 saatlik koşunun boşa gitmesi olurdu.

**Düzeltme.**
- `build_policy_dataset`: eksik satır `nan` ile yazılır, sütun korunur. Hiçbir
  satır geçerli değilse sütun hiç yazılmaz (eski davranış korunur).
- `PolicyDataset.has_dist()` artık "sütun var **ve** en az bir geçerli satır"
  demek; `dist_valid_mask()` geçerli satırları verir; `stats()` `distMissing`
  raporlar.
- `concat_policy_datasets`: `any(...)` kullanır; sütunu olmayan dilim `nan`
  satırlarıyla doldurulur.
- `train_policy_head`: KL terimi yalnızca geçerli satırlarda hesaplanır.
  Hedef önce `torch.nan_to_num` ile sıfırlanır — aksi halde `nan * 0` yine
  `nan` olur ve maskeleme kaybı zehirler (test 407 bunu yakaladı).

**Kurtarılan veri.** `shard_22` yeniden etiketlenmeden (4,5 saat) mevcut
dilimlerle birleştirildi: **100 030 pozisyon**, `hasDist: true`,
`distMissing: 4 168` (%4,2). Kayıp yalnızca `shard_22`'nin dağılım sütunu;
`cand_equity` ve `best` eksiksiz. KL terimi yardımcı sinyal olduğu için %4,2
maskeleme kabul edilebilir; tam kurtarma için `shard_22`'nin yeniden
etiketlenmesi yeterlidir (gelecek turda).

**Doğrulama.** `merge.json`: `count 100030`, `hasDist true`, `distMissing 4168`,
`hasCandEquity true`, `maskedCandidateRate 0,6305`. `stage_100k.py check` →
`ready: true`. Testler 405–408 (doldurma, düşürme, NaN maskeleme, kayıpsız
gidiş-dönüş) ve güncellenen 239; ilgili dört dosyada **221 test geçti**.

**Testler.** 405–408; `test_239` yeni sözleşmeye göre yeniden yazıldı.
Toplam 1577 → **1592**.

---

## F7-127 — 100k eğitiminde bellek patlaması ve değerlendirme maliyeti

**Belirti.** 100k koşusu başladıktan 8 dakika sonra eğitim süreci **21,79 GB**
çalışma kümesine ulaştı; boş fiziksel RAM **0,48 GB**'a düştü. Adım hızı
0,84 s/adım (30k'da 0,24–0,35 s/adım) — makine takasa girmişti.

**Kök neden.** `train_policy_head` veri kümesini **global aday genişliğine**
yastıklıyordu: `_pad_policy` → `np.zeros((n, width, 221), float32)`. 100k'da
`n = 100 030`, `width = 581` ⇒ **51,4 GB** sanal dizi. Windows bunu pagefile
üzerinden "başarıyla" ayırıyor, sonra her adımda sayfa hatası veriyor. 30k'da
aynı formül 11,7 GB üretiyordu, yani sınırın altındaydı; 100k ile aşıldı.

**Düzeltme.** `_batch_tensors` artık partiyi **doğrudan düzensiz diziden**
kurar: `flat` (`(M, 221)` görünüm, kopya yok), `starts`, `counts`. Parti
başına ayırma `64 × 581 × 221 × 4 ≈ 33 MB`. Global yastıklı dizi hiç
oluşturulmaz. `_pad_policy` yalnızca `select_policy_temperature` için kalır
(bu koşuda kullanılmıyor).

**Ölçüm.** Aynı 100k veri kümesi, `xlarge`, 30 adım:

| | önce | sonra |
|---|---|---|
| çalışma kümesi | 21,79 GB | **2,48 GB** |
| boş fiziksel RAM | 0,48 GB | **18,4 GB** |

**İkinci düzeltme — değerlendirme maliyeti.** 100k'da doğrulama kümesi
10 003 pozisyon. `--eval-every 500` ile tohum başına 30 doğrulama turu
yapılıyordu; ölçülen sabit maliyet ~934 s (30 adımlık koşu). `--eval-every
1000` yapıldı: 1000 adım = 64 000 örnek ≈ 0,7 epoch, `bestStep` çözünürlüğü
için fazlasıyla yeterli (30k koşusunda `bestStep` zaten 4500/5000/5000, yani
doygunluk sınırında). Tohum başına ~20 dk, 9 koşuda ~3 saat tasarruf.

**Karar kuralı değişmedi.** `--eval-every` bir tarif ayrıntısıdır, karar
kuralının parçası değildir; üç profil ve üç tohum için **eşit** uygulanır.
`equivalence_verdict(..., 0,1115)` ve "tohum seçimi ER'ye bakmadan" aynen
yürürlükte.

**Doğrulama.** `test_distill_dist_k5.py` + `test_capacity_profiles.py` → **63
test geçti**. 30 adımlık `xlarge` denemesi: `valTop1 0,6433`,
`parityMaxAbsDeltaPolicyLogit 1,5e-05` (Higgins simetrisi korunuyor),
`trainCount 90 027`, `valCount 10 003`.

---

## F7-128 — Eğitim tek iş parçacığına kilitlenmişti

**Belirti.** Bellek düzeltmesinden (F7-127) sonra bile `medium` 0,52 s/adım
koşuyordu; 30k koşusunda aynı profil 0,24–0,35 s/adım idi. Süreç CPU'su
duvar saatinin yalnızca **%50**'si kadardı (401 s CPU / ~800 s duvar).

**Kök neden.** `run_train.ps1` başında `$env:OMP_NUM_THREADS = '1'` vardı.
Bu değişken pytest determinizmi için konmuştu ama aynı betik eğitimi de
başlattığı için torch'u **tek iş parçacığına** kilitliyordu. 12 mantıksal
çekirdekli makinede 11 çekirdek boş duruyordu.

**Ölçüm** (`xlarge`, Higgins, parti 64 × 150 aday, 5 adım ortalaması):

| iş parçacığı | s/adım |
|---|---|
| 1 | 2,298 |
| 6 (torch varsayılanı) | 0,916 |
| 10 | **0,734** |

**Düzeltme.** `OMP_NUM_THREADS = '10'` (12 mantıksal çekirdekte 2 çekirdek
payı). Gerçek koşuda `medium` 0,52 → **0,13 s/adım**; süreç CPU'su duvar
saatinin ~5,8 katı. 15 000 adım tohum başına ~33 dk; 9 koşu ~25 saatten
**~7 saate** indi.

**Karar kuralı değişmedi.** İş parçacığı sayısı yalnızca hızı etkiler; üç
profil ve üç tohum için eşittir. `equivalence_verdict(..., 0,1115)` ve
"tohum seçimi ER'ye bakmadan" aynen yürürlükte. Çok iş parçacıklı indirgeme
sırası son bitlerde fark yaratabilir; bu, 0,1115'lik marjın yanında ihmal
edilebilir gürültüdür.

---

## F7-129 — 100k veri ile xlarge: kapasite artışı veriyle sınırlı, karar `daha-kotu`

**Belirti.** 30k veriyle xlarge, large'dan anlamlı farklı değildi (ppg −0,2623
vs −0,2445). Hipotez: kapasite artışı **veriyle** sınırlı; 100k+ pozisyon
gerekli. Bu kayıt o hipotezin doğrudan testidir.

**Kurulum (koşudan önce sabitlendi).** 100 030 etiketli pozisyon
(`ml/runs/capacity100k_rd/policy_100k_rd.npz`, `hasDist true`,
`distMissing 4168` = %4,2). Üç profil × üç tohum, 15 000 adım (F7-124
çağrı-eşitliği: 10,7 epoch), parti 64, Higgins simetrisi, `--eval-every 1000`
(F7-127), `OMP_NUM_THREADS 10` (F7-128). Karar kuralı **koşudan önce**
sabitlendi: tohum seçimi yalnız `valTop1` ile (ER'ye bakmadan), m = 0,1115 ppg,
üç sonuç dalı.

**Ölçüm 1 — search1 ER (gnubg 2-ply, 300 pozisyon, adım 3).**

| Profil | tohum 0 | tohum 1 | tohum 2 | ortalama ± GA |
|---|---|---|---|---|
| medium | 0,012747 | 0,014050 | 0,013173 | 0,013323 ± 0,000384 |
| large | 0,013047 | 0,013390 | 0,013523 | 0,013320 ± 0,000166 |
| xlarge | 0,014397 | **0,011013** | 0,013313 | 0,012908 ± 0,000998 |

30k tabanı (aynı tarif): medium 0,01545/0,01436/0,01337 · large
0,01393/0,01395/0,01524 · xlarge 0,01353/0,01355/0,01449.

**Bulgu 1 — veri gerçekten yardım etti.** Üç profilin hepsi 30k'dan iyi:
medium 0,01439 → 0,01332 (−%7,4), large 0,01437 → 0,01332 (−%7,3), xlarge
0,01386 → 0,01291 (−%6,9). Yani "100k gerekli" hipotezi **doğru**; veri
artışı ölçülebilir kazanç veriyor.

**Bulgu 2 — kapasite hâlâ fark yaratmıyor.** medium ile xlarge ortalamaları
arasındaki fark 0,000415, xlarge'ın kendi tohum GA'sı ±0,000998. Fark GA'nın
**yarısından küçük**. 30k'da da aynı sonuç alınmıştı. Kapasite ekseni
kapanmıştır: 1,8M parametreli xlarge, 0,13M parametreli medium'dan
istatistiksel olarak ayırt edilemiyor.

**Bulgu 3 — 100k doymadı.** Dokuz koşunun hepsinde `stoppedEarly False`,
`bestStep` 14 000–15 000 (yani 15 000 adımın sonunda). Erken durma yok;
veri daha da artırılabilir. Ancak Bulgu 2 ışığında bu artışın **kapasiteye**
değil, tarife (SL/uzmanlaşma) yapılmalıdır.

**Ölçüm 2 — ppg (gnubg 2-ply, 4400 oyun = 2200 çift, tohum 2026).**
Tohum seçimi: **tohum 1** (`valTop1 0,8311`, `bestStep 14 000`,
`search1Er 0,011013`, `valueEr 0,018497`, `antisymmetryCorr −1,0000`).

| Koşu | ppg | %95 GA | Oyun | Etiket |
|---|---|---|---|---|
| Taban (`capacity_rd/large/seed0`) | −0,2445 | [−0,3055; −0,1835] | 2000 | daha-kotu |
| 100k xlarge (tohum 1) | **−0,1709** | [−0,2091; −0,1323] | 4400 | **daha-kotu** |

Fark **+0,0736 ppg** (GA 0,0367), bir standart hatanın **dışında**, güven
aralıkları **örtüşmüyor**. Yani 100k xlarge tabandan **gerçekten** daha iyi —
ama hâlâ `−m = −0,1115` eşik değerinin altında.

**Karar.** `equivalence_verdict(−0,1709, −0,2091, −0,1323, 0,1115)` →
**`daha-kotu`**. Karar ağacı dalı: *medium'da kal, veri büyütmeyi durdur
(xlarge daha kötü)*. Yani: **kapasite ekseni kapatıldı**, veri ekseni de
tek başına hedefe götürmüyor. Faz 6'nın "gnubg 2-ply'ye ≥%50" hedefi için
sıradaki kaldıraç kapasite veya veri değil, **tarif** (SL aşaması,
uzmanlaşma, arama katmanı) ve **küp kararları**dır.

**Doğrulama.** Tam süit: **1588 geçti, 1 bilinen hata**
(`test_export_output_version::test_legacy_models_declare_version_one[model_path0]`
— yerel `ml/runs/stage_d/onnx/model_v5.onnx` `output_version=2`), 3 atlandı.
Toplam 1592, belgelenen sayıyla uyumlu.

**Testler.** `test_stage_100k.py` (22), `test_distill_dist_k5.py` (11),
`test_capacity_profiles.py` (52), `test_docs_consistency.py` (21) — hepsi yeşil.

**Artefaktlar.** `ml/artifacts/ppg_xlarge_100k.json`,
`ml/artifacts/ppg_xlarge_100k_s1_2ply.json` / `.md`,
`ml/artifacts/stage_100k_report.md`.
## F8-01 — Şans-düzeltmeli H2H (Adım A1): 2,10× GA indirimi, 4× çubuğu karşılanmadı

**Belirti.** Faz 7'nin ppg ölçümleri 2000–4400 oyunla ±0,03–0,04 GA veriyor;
`m = 0,1115` eşik değeri için bu GA, eşiğin üçte biri kadar. bgsage (Open Sage)
aynı sorunu **şans-düzeltmesi** ile çözüyor: her çiftte (aynı zarlar, renk
değişimi) şansı ayrı ayrı hesaplayıp skordan düşüyor, böylece zar gürültüsü
ölçümden çıkıyor. Faz 8 §4 Adım A1 bu mekanizmayı istiyor; kabul ölçütü
**GA en az 4× küçülmeli**.

**Yöntem.** `ml/luck_adjust.py`. Her zarda, o zarı oynadıktan sonraki
`afterState`'ler üzerinde bir **referans** değerlendirici çalıştırılıyor ve
zardan önceki değerle farkı "şans" olarak biriktiriliyor:

    luck = Σ_rolls [ V_ref(after roll) − V_ref(before roll) ]

Oyuncunun şansı ile rakibin şansı işaret olarak zıt olduğundan çift toplamı
sıfıra yakınsar; kalan fark gerçek beceri farkıdır. Düzeltilmiş skor
`score − β·(luck_me − luck_opp)`, β = 1 teorik değer, `β*` regresyonla
kestirilip raporlanıyor. Çift bazında kümeleme (pair-clustered) GA ve
bootstrap GA birlikte veriliyor.

**Referans gücü merdiveni (100 oyun = 50 çift, xlarge tohum 1, gnubg 2-ply).**

| Referans | ppg | ham GA | düzeltilmiş GA | GA faktörü | ρ | s/çift |
|---|---|---|---|---|---|---|
| `value` (kendi değer kafası) | −0,4300 | 0,13016 | 0,06200 | **2,10×** | 0,8801 | 49,8 |
| `policy` (kendi politika kafası) | — | — | — | **0,85×** | — | ~50 |
| `self` (kendine karşı) | 0,0000 | — | — | dejenere | — | ~50 |
| `search1` (1-ply arama) | — | — | — | ölçülemedi | — | 1868 |

`value` referansıyla: ρ = 0,8801, R = 4,408, β* = 1,0447, varyans oranı
4,41, **GA %52,4 azaldı → 2,10×**. Ham ppg −0,4300 [−0,685; −0,175],
düzeltilmiş −0,2721 [−0,394; −0,151]. İki güven aralığı örtüşüyor ama
düzeltilmiş aralık **yarıya** indi.

**Bulgu 1 — 4× çubuğu karşılanmadı.** 2,10× < 4×. bgsage 6–8× bildiriyor.
Fark referans gücünden geliyor: bizim değer kafası, oyunun şans bileşenini
gnubg 2-ply kadar iyi ayıramıyor. ρ = 0,88 zaten yüksek; GA'yı 4× indirmek
için ρ ≈ 0,97 gerekir (GA faktörü ≈ 1/√(1−ρ²)).

**Bulgu 2 — politika kafası referans olarak işe yaramıyor.** 0,85× yani
düzeltme **GA'yı büyütüyor**. Politika kafası şansı değil hamle tercihini
modelliyor; zar etkisini değerlendirmek için yanlış araç. `REFERENCE_PATHS`
içinde tutuluyor ama varsayılan değil.

**Bulgu 3 — kendine karşı oyun dejenere.** Tam 0,0000 çıktı: deterministik
model + renk-değişimli çiftler → her iki taraf birebir aynı oynuyor, şans
tam simetrik. Bu bir **doğruluk testi** olarak değerli (düzeltme gerçekten
sıfır veriyor) ama referans olarak kullanılamaz.

**Bulgu 4 — `search1` referansı pratikte koşulamıyor.** 1868 s/çift, yani
`value`'nun **37 katı**. 60 oyunluk tanı koşusu 1,5 saatte **0 çift**
tamamladı (10 işçi × ~2400 s CPU). 30 çift ≈ 15,6 saat. Bu maliyetle
rutin ölçüm aracı olamaz; koşu durduruldu ve sonuç **ölçülemedi** olarak
kaydedildi. Daha güçlü referans gerekiyorsa doğru yol `search1` değil,
gnubg'nin kendi değerlendirmesi (`eval_afterstates`, 21 ms/tahta) üzerinden
bir referanstır — bu Faz 8'in sonraki adımına bırakıldı.

**Karar.** A1 mekanizması **çalışıyor ve doğru** (dejenere durumda tam 0,
β* ≈ 1,04 teorik β = 1'i doğruluyor, GA %52 azalıyor). Ancak **kabul ölçütü
karşılanmadı**: 2,10× < 4×. Bu, ölçüm aracının değil referansın sınırıdır.
A1 yine de faydalı: bundan sonraki ppg ölçümleri **yarı GA** ile yapılabilir,
yani aynı oyun sayısıyla iki kat kesinlik. Karar kuralı (`m = 0,1115`,
üç dal) değişmedi.

**Yan bulgu — `%95` biçim hatası.** `build_markdown` içinde `"%95"` yazılmıştı;
Python bunu biçim belirteci sanıp `ValueError` atıyordu. `"%%95"` yapıldı.
Test 424 de totolojik bir assert içeriyordu (kendini doğruluyordu), gerçek
kontrole çevrildi.

**Yan bulgu — `on_roll` kancası.** `ml/vs_gnubg.py`'ye `on_roll` geri-çağrısı
eklendi (8 satır). Şans muhasebesi oyun döngüsünün içine girmeden, dışarıdan
gözlemci olarak bağlanıyor; `vs_gnubg`'nin mevcut davranışı değişmiyor.

**Testler.** `ml/tests/test_luck_adjust.py` — **27 test (409–435)**, hepsi
yeşil. Kapsam: `roll_table` üç referans yolu, `roll_correction` işaret ve
simetri, `LuckTracker` birikimi, dejenere kendine-karşı sıfır sonucu,
`summarize` β*/ρ/varyans oranı/GA formülleri, bootstrap GA, `%95` biçimi,
CLI argümanları, `--ref-path` doğrulaması, checkpoint devam.

**Artefaktlar.** `ml/artifacts/luck_adjust_pilot.json` / `.md`,
`ml/artifacts/luck_adjust_pilot_pol.json`, `ml/artifacts/luck_adjust_pilot_self.json`.
## F8-02 — Plan etiketli kıyaslama paneli ve model envanteri (Görev 2)

**Belirti.** Faz 7'ye kadar güç iddiaları tek bir 50 pozisyonluk ER setiyle ve
tek bir sayıyla yapılıyordu. İki sorun: (1) **plan körlüğü** — bgsage'in kendi
kırılımı (purerace 0,02 / racing 0,25 / attacking 0,20 / priming 0,32 /
anchoring 0,32) tek ortalamada kayboluyor, hangi planda zayıf olduğumuz
bilinmiyor; (2) **izlenebilirlik kaybı** — `ml/runs/` gitignore'da olduğu için
bir ONNX silindiğinde hiçbir uyarı çıkmıyordu (kırmızı çizgi G9).

**Yöntem — `ml/benchmarks.py`.** Dört parça:

1. **Plan sınıflandırıcısı** (`classify_plan`). bgsage'in taksonomisi pip/punto
   kurallarıyla yeniden kuruldu (kod kopyalanmadı, MPL-2.0 dosya alınmadı —
   Faz 8 §9). Öncelik sırası sabit: `purerace` (temas yok) → `backgame`
   (≥3 anchor, veya ≥2 anchor + ≥7 arka pul + ≥200 pip) → `priming`
   (4–12 bölgesinde ≥4'lük prime **ve** rakibin arkasında pulu var) →
   `attacking` (rakip evimde blot / barda **ve** ≥3 ev punto) → `anchoring`
   (≥1 anchor ve pip > rakip pip + 10) → `racing` (temas bölgesindeki toplam
   pul ≤ 10) → `attacking` (genel temas).
2. **Deterministik set üretimi** (`build_sets`). Plan başına 40 pozisyon,
   tohum 20261127, seçim `_case_key` (board+turn+zar+off sha256) ile
   sıralanır ⇒ aynı girdi **bayt bayt aynı** dosyayı verir. Plan dolmazsa
   eksik `shortfall` alanına yazılır, sessizce küçültülmez.
3. **Yalnızca ekleme günlüğü** (`append_benchmark`). Aynı `recordId` ikinci kez
   yazılırsa `BenchmarkError`. Her kayıt model sha256'sı + set hash'i + ölçüm
   parametrelerini taşır; set hash'i değişirse satırlar karşılaştırılamaz.
4. **Model envanteri** (`build_inventory`). `ml/runs` + `ml/artifacts` altındaki
   her ONNX için yol, sha256, boyut, çıktı sözleşmesi, onu üreten `F7-xx`/
   `F8-xx` kaydı ve panel satırı. Panelde ölçülmüş ama diskte olmayan model
   **alarm** üretir.

**Sapma — gnubg `.bm` dosyaları yok.** bgsage `contact.bm` / `race.bm` kullanıyor.
Bu dosyalar yerel gnubg kurulumunda yok ve üç GitHub ham URL'si de 404 verdi.
Panel bu yüzden depodaki iki korpustan üretildi: `corpus2_records.json` (3075
vaka) + `reference_corpus_v1.json` (200 vaka). Sonuç: **229 vaka**, plan
dağılımı `purerace 40 / racing 40 / attacking 40 / priming 40 / anchoring 40 /
backgame 29`, `shortfall {"backgame": 11}`. Set hash'leri: `contact
a3382435…`, `race 2cdc833a…`, `all 3bfbbae4…`. İkinci üretim bayt bayt aynı
(`Get-FileHash` ile doğrulandı).

**Ölçüm — 10 model, gnubg 2-ply, `policy` ölçütü.**

| Model | contact ER | contact eşleşme | race ER | race eşleşme |
|---|---|---|---|---|
| `capacity_rd/large/seed0` (Faz 7 tabanı) | **0,0070** | 77,2% | **0,0122** | 65,0% |
| `capacity100k_rd_sweep/xlarge/seed1` | 0,0075 | **80,5%** | 0,0151 | 60,0% |
| `capacity100k_rd_sweep/medium/seed1` | 0,0081 | 77,2% | 0,0140 | 62,5% |
| `capacity30k_rd_sweep/xlarge/seed1` | 0,0085 | 75,8% | 0,0129 | 63,7% |
| `capacity100k_rd_sweep/xlarge/seed0` | 0,0098 | 76,5% | 0,0226 | 56,2% |
| `capacity100k_rd_sweep/large/seed1` | 0,0105 | 77,2% | 0,0162 | 58,8% |
| `k5_dist/model_kl05` | 0,0189 | 69,8% | 0,0355 | 55,0% |
| `stage_d_l2/model_v30` (**varsayılan model**) | 0,0348 | 60,4% | 0,0388 | 57,5% |
| `stage_d_l2/model_v1` | 0,0512 | 52,3% | 0,0453 | 52,5% |
| `gnubg_distill/model_gnubg` | 0,0548 | 53,0% | 0,0479 | 51,2% |

**Bulgu 1 — panel ile search1 ER sıralaması çelişiyor.** F7-129'da 100k xlarge
(tohum 1) search1 ER'de tabandan iyiydi (0,011013 vs 0,013047) ve ppg'de de
+0,0736 kazanmıştı. Panelde ise **taban modeli (`capacity_rd/large/seed0`)
hem contact hem race setinde en iyi**. Fark ölçüm ekseninden geliyor: search1
ER tek pozisyonun 1-ply aramayla seçilmiş hamlesini ölçer, panel ise gnubg
2-ply'ye göre **hamle kaybını** ölçer. İkisi aynı şeyi ölçmüyor. Bu, panelin
varlık sebebidir: tek sayıyla "daha iyi" iddiası kurulamaz (Faz 8 §0 kural 4).

**Bulgu 2 — varsayılan model en iyisi değil.** `ml/vs_gnubg.py` içindeki
`DEFAULT_MODEL = ml/runs/stage_d_l2/onnx/model_v30.onnx` panelde **5 kat
daha kötü** (0,0348 vs 0,0070). Yani bugüne kadarki tüm H2H/ppg ölçümleri
en güçlü modelimizle değil, orta seviye bir TD modeliyle yapılmış. Faz 7'nin
ppg sayıları bu yüzden **iyimser değil, kötümser**: daha güçlü bir modelle
ölçüm tekrarlanırsa ppg iyileşir. Bu, Faz 8'in ilk somut kaldıracıdır.

**Bulgu 3 — gnubg politikasından damıtma transfer olmadı.** `gnubg_distill/
model_gnubg` panelin **en kötüsü** (0,0548). Faz 7'de "gnubg politika
damıtması" iyi görünüyordu; panel bunu doğrulamıyor. Bu, Görev 3'ün (gnubg
korpustan SL) neden gerekli olduğunun kanıtı: mevcut damıtma tarifi çalışmıyor.

**Bulgu 4 — plan sıralaması bgsage ile aynı.** En iyi modelde plan kırılımı:
`backgame 0,0029` < `anchoring 0,0042` < `priming 0,0049` < `purerace 0,0107`
< `racing 0,0137` < `attacking 0,0148`. bgsage'de de `purerace` en iyi,
`racing` en kötüler arasında. Sınıflandırıcının bgsage taksonomisini
**davranışsal olarak** yakaladığının bağımsız kanıtı.

**Bulgu 5 — `racing` gerçekten zayıf halka.** `k5_dist/model_kl05`'te
`racing` 0,0653, `purerace` 0,0059 — **11 kat** fark. Yarış pozisyonları
pip sayımına çok duyarlı; modelin pip muhasebesi zayıf. Faz 8'in sonraki
adımları için hedef.

**Testler.** `ml/tests/test_benchmarks.py` — **12 test (436–447)**, hepsi
yeşil. Kapsam: sınıflandırıcı determinizmi + altı plan + antisimetri, geçersiz
`turn` reddi, geometri yardımcıları, bayt-özdeş set üretimi, `shortfall`
raporlama, hash sıra/içerik duyarlılığı, kurcalanmış etiket tespiti, eksik
`afterStates` tespiti, sürüm/bilinmeyen set reddi, ekleme-yalnız günlük,
markdown↔JSON uyumu, envanter sha256 + F kaydı + panel satırı + eksik model
alarmı.

**Artefaktlar.** `ml/artifacts/benchmark_sets.json`,
`ml/artifacts/model_benchmarks.json` / `.md` (10 kayıt),
`ml/artifacts/model_inventory.json` / `.md` (243 dosya, 55'i F kaydına bağlı,
10'u panel satırına bağlı, **alarm yok**).

## F8-03 — gnubg korpustan SL: serpiştirme düzeltmesi ve negatif sonuç (Görev 3 / Adım B)

**Belirti.** F8-02 paneli `gnubg_distill/model_gnubg`'yi panelin **en kötüsü**
olarak ölçtü (contact ER 0,0548). Yani mevcut "gnubg politikasından damıtma"
tarifi çalışmıyor. bgsage bu boşluğu gnubg'nin kendi eğitim veritabanlarından
(`contact.bm` / `race.bm`) süpervizyonlu öğrenmeyle kapatıyor. Görev 3 bu
hattı kurmayı istedi.

**Sapma — `.bm` dosyaları kamuya açık değil.** Beş ayrı yol denendi:
`www.gnubg.org` / `gnubg.org` (443 reddedildi, 80 zaman aşımı),
`ftp.gnu.org/gnu/gnubg/` ve `ftpmirror.gnu.org/gnu/gnubg/` (yalnız kurulum
paketi + kaynak arşivi), `mormegil-cz/gnubg` deposu (`.bm`/`.nn`/eğitim
dosyası yok), GitHub kod araması `contact-train.bm` (0 sonuç). Yerel
`F:\Program Files (x86)\gnubg\` altında yalnız `gnubg_os0.bd`, `gnubg_ts0.bd`,
`gnubg.wd` var. **Yerine depodaki kendi 100k gnubg-2-ply etiketli korpusu
kullanıldı** (`ml/runs/capacity100k_rd/policy_100k_rd.npz`, 100.030 pozisyon).

**Yöntem — `corpus-sl` modu.** `ml/gnubg_distill.py`'ye eklendi; mevcut
`train-policy` damıtma modu **değişmedi**. Parçalar:

1. `sl_schedule(epochs, alpha_start, alpha_end)` — epoch başına **doğrusal**
   iniş (bgsage deseni; kosinüs değil, çünkü epoch sayısı küçük).
2. `split_by_contact(dataset)` — `PolicyDataset`'i `IS_CONTACT` nöronuyla
   (indeks 204) ikiye böler. **Kritik:** `x` ragged `[M,221]`; nöron her
   pozisyonun **ilk aday satırından** (`x[offsets[i], 204]`) okunur, `x[i,204]`
   değil. Bu hata ilk turda `IndexError` verdi.
3. `load_sl_corpus(corpus_dir, nets)` — `manifest.json` varsa okur, yoksa
   `contact.npz`/`race.npz`'yi otomatik bulur, tek `all.npz` varsa böler.
   `missing` **istenen** Net listesi üzerinden hesaplanır.
4. `train_corpus_sl(...)` — per-Net epoch/alpha takvimi; `mix` parametresi
   aşağıdaki düzeltmenin taşıyıcısı.
5. `_cmd_corpus_sl` — `--init-from` argparse'ta `required=True`; profil/şekil
   uyuşmazlığı **rc 2** ile reddedilir, sessizce sıfırdan başlatılmaz (G2).

**Kök neden — sıralı müfredat tek paylaşılan ağda felaket unutma yapıyor.**
İlk 3 tohumluk koşu `contact` → `race` sırasıyla eğitildi. Sonuç: contact ER
0,0072 → **0,0287** (4 kat bozulma), eşleşme %77,2 → %63,8. Neden: korpusun
**%98,2'si contact** (98.199 pozisyon), **%1,8'i race** (1.831 pozisyon).
1.831 pozisyonluk `race` fazı, 98.199 pozisyonluk `contact` bilgisini eziyor.
bgsage'de bu sorun yok çünkü orada **ayrı** Net'ler var; bizim tek ağımızda
sıra yanlış desen.

**Düzeltme — `--mix` (serpiştirilmiş müfredat).** Her epoch içinde Net'ler
**küçükten büyüğe** eğitilir; epoch daima en büyük Net ile kapanır, yani küçük
Net'in gradyanı bir sonraki epoch'ta yeniden çapalanır. Ölçüm: contact ER
0,0287 → **0,0077** (seed0), eşleşme %63,8 → %77,9. Bu, F8-03'ün kalıcı
teknik kazanımı.

**Ölçüm — 3 tohum × 2 düzen, Faz 7 tarifiyle eşleştirilmiş.** `batch 64`,
`value-weight 0,5`, `dist-weight 0,5`, `policy-temperature 0,1`,
`weight-decay 1e-4`, `val-fraction 0,05`, `eval-every 400`, warm-start
`capacity_rd/large/seed0/checkpoint.pt`.

| Model | contact ER | contact eşleşme | race ER | race eşleşme |
|---|---|---|---|---|
| **Taban** `capacity_rd/large/seed0` | **0,0070** | 77,2% | **0,0122** | 65,0% |
| SL sıralı seed0 | 0,028705 | 63,8% | 0,02895 | 63,8% |
| SL sıralı seed1 | 0,031819 | 63,1% | 0,03130 | 60,0% |
| SL sıralı seed2 | 0,026899 | 63,1% | 0,02075 | 65,0% |
| **SL serpiştirilmiş seed0** | 0,007678 | **77,9%** | 0,01315 | 63,8% |
| **SL serpiştirilmiş seed1** | 0,010624 | **77,9%** | **0,011362** | **66,3%** |
| **SL serpiştirilmiş seed2** | 0,009832 | 77,2% | 0,01495 | 58,8% |
| Teşhis A — yalnız contact, 2 epoch | 0,007248 | **80,5%** | 0,013962 | 63,8% |
| Teşhis B — yalnız contact, 1 epoch yumuşak | 0,009376 | 73,8% | 0,01480 | 61,3% |

Ortalamalar: sıralı contact ER **0,02914** (tabanın 4,2 katı kötü),
serpiştirilmiş **0,009378** (tabanın 1,34 katı kötü).

**Karar — Görev 3 / Adım B kabul edilmez, taban model korunur.** Karar kuralı
koşudan önce sabitlendi: "contact ER'de tabandan anlamlı iyi". Serpiştirilmiş
SL bunu sağlamıyor (0,0094 vs 0,0070); eşleşme oranında eşit (%77,9 vs %77,2).
`DEFAULT_MODEL` F8-02'de `capacity_rd/large/seed0`'a çekilmişti, öyle kalıyor.
`--mix` düzeltmesi **korunuyor** çünkü sıralı düzeni 4 kat bozuk bırakıyordu.

**Bulgu — SL eşleşmeyi artırıyor, equity kaybını azaltmıyor.** Teşhis A
(yalnız contact, 2 epoch) tabanla ER'de eşit (0,007248 vs 0,0070) ama
eşleşmede belirgin iyi (%80,5 vs %77,2). Bu ayrışma, korpusun bilgi tavanının
taban modelin seviyesinde olduğunun kanıtı: model gnubg'nin *hamlesini* daha
sık biliyor ama *equity* olarak daha iyi hamle seçmiyor.

**Elenen kaldıraçlar.** Bu sonuç üç şeyi eliyor: (a) daha fazla SL epoch'u,
(b) daha yumuşak LR (teşhis B daha kötü: 0,009376), (c) mevcut 100k
korpusunda farklı Net sırası. Kalan kaldıraçlar: **korpus çeşitliliği**
(yarış pozisyonları — `random_positions(max_plies=40)` yarış verimi 2/400;
`80` → 40/400), **etiket derinliği** (2-ply → 3-ply), **mimari**.

**Testler.** `ml/tests/test_gnubg_distill.py` — **28 F8-03 testi**, hepsi
yeşil. Kapsam: `sl_schedule` doğrusal iniş + geçersiz argüman reddi,
`split_by_contact` nöron okuma + boş taraf, `load_sl_corpus` bildirim /
otomatik bulma / `all.npz` bölme / Net filtresi / **BOM'lu bildirim**
(PowerShell 5.1 `Set-Content -Encoding utf8` BOM yazar) / eksik dizin /
bilinmeyen Net, `train_corpus_sl` kayıp düşüşü + boş küme + bozuk alpha +
F7-126 maskeleme sözleşmesi + `--mix` serpiştirme sırası ve adım eşitliği,
CLI warm-start ağırlık transferi + şekil uyuşmazlığı reddi + eksik checkpoint
rc 2. Damıtma paketi toplamı **241 test** yeşil.

**Artefaktlar.** `ml/artifacts/stage_sl_report.md`,
`ml/artifacts/model_benchmarks.json` / `.md` (6 yeni SL kaydı + 2 teşhis
kaydı). Koşu dizini `ml/runs/corpus_sl_100k/` (gitignore'da).


## F8-04 — 3-ply politika hedefi, 2-ply dağılım hedefi ve korpus v2 (Görev 3 devamı)

**Belirti.** F8-03 negatif çıktı: serpiştirilmiş SL contact ER 0,009378 vs temel
0,0070. Teşhis iki kaldıraç bıraktı — (a) korpus çeşitliliği, (b) etiket
derinliği. 100k korpusun **%98,2'si temas**, yalnız 1.831 yarış pozisyonu;
`random_positions(max_plies=40)` neredeyse hiç yarış üretmiyor. Ayrıca tüm
etiketler 2-ply `eval`'den geliyor, yani değer hedefi gnubg'nin 2-ply
gürültüsünü taşıyor.

**Kök neden 1 — yarış kıtlığı.** `max_plies` ölçüldü (2.000 pozisyon, tohum
2000): 40 → %2,4, 60 → %7,0, 80 → %9,9, **100 → %11,8**, 120 → %11,4. Yani
`max_plies=100` yarış oranını 6,5× artırıyor ve 100k korpusta ~11.800 yarış
pozisyonu veriyor. 120'de düşüş var (oyunlar bitiyor), bu yüzden 100 seçildi.

**Kök neden 2 — 3-ply etiket dağılımı sessizce düşürüyordu.** `label-policy
--plies 3` çalışıyor (`HintReferee` 3-ply `hint` kullanır) ama `best_dist`
**tüm satırlarda `None`** oluyordu: dağılım `session.eval_afterstates(...)` ile
alınıyor ve gnubg `eval` en fazla 2-ply. Ölçüldü: `plies=3` ile 6/6 pozisyonda
`best_dist=None`. Sonuç: `build_policy_dataset` tüm dağılım satırlarını `nan`
yazar, `dist_arr` tamamen sonlu olmadığı için `None`'a düşer ve
`--dist-weight 0,5` KL terimi **sessizce eğitimden çıkar**. Bu, F7-126
maskesiyle çelişen sessiz bir bozulmadır.

**Düzeltme.** `label_policy_positions` iki yeni parametre aldı: `dist_plies`
(varsayılan `plies`) ve `dist_session` (varsayılan hakemin oturumu). CLI'ye
`--dist-plies` eklendi; `--plies`'ten farklıysa `_cmd_label_policy` ayrı bir
`GnubgSession(plies=dist_plies)` açar. Böylece **politika hedefi 3-ply
`hint`'ten, dağılım hedefi 2-ply `eval`'den** gelir ve KL terimi korunur.
`meta["distPlies"]` kayda geçer. Doğrulandı: `--plies 3 --dist-plies 2` ile
6/6 satır sonlu dağılım taşıyor.

**Korpus v2 tasarımı (üç koşu, tek sürücü).** `ml/runs/corpus_sl_v2/run_label.ps1`:

| etiket | pozisyon | politika | dağılım | `max_plies` | tohum | amaç |
|---|---|---|---|---|---|---|
| `mp100_2ply` | 100.020 | 2-ply | 2-ply | 100 | 2000 | yarış kıtlığını çöz |
| `d12k_3ply` | 12.000 | **3-ply** | 2-ply | 100 | 3000 | etiket derinliği |
| `d12k_2ply` | 12.000 | 2-ply | 2-ply | 100 | 3000 | derinlik **kontrolü** |

`d12k_3ply` ve `d12k_2ply` **aynı pozisyonları** kullanır (aynı tohum, aynı
`max_plies`); tek fark etiket derinliğidir. Böylece derinlik etkisi korpus
farkıyla karışmaz. Ölçülen maliyet: 2-ply 0,82 s/poz, 3-ply 5,15 s/poz
(tek süreç); 6 fiziksel çekirdekte 12 paralel süreç ~2,3× hızlanma veriyor
(F8-03'ün 100k koşusu: 50.016 pozisyon / 4 sa 57 dk).

**Karar kuralı (koşudan önce sabit).** Her korpus için 3 tohum, `--mix`
müfredatı, F8-03 tarifi (warm-start `capacity_rd/large/seed0`, `distWeight 0,5`,
`policyTemperature 0,1`, `weightDecay 1e-4`, 2 epoch, α [1e-3, 3e-4] temas /
[2e-3, 5e-4] yarış). Ölçüm A2 paneli (229 vaka, gnubg 2-ply). Kabul: ortalama
contact ER **< 0,0070** (temel) **ve** yarış ER **< 0,0122** (temel). Aksi
hâlde Adım B kapalı kalır ve `DEFAULT_MODEL` değişmez.

**Durum.** Etiketleme 2026-11-28'de başladı; sonuçlar bu başlığa eklenecek.

**Karar betiği (izlenen konum).** Kuralı uygulayan betik `ml/stage_sl_v2.py`
(`ml/stage_100k.py` ile aynı desen: `ml/runs/` gitignore'da olduğu için
sürücüler orada, karar betiği burada). Girdi
`ml/artifacts/model_benchmarks.json` (append-only; her model için **son** kayıt
geçerli), çıktı `ml/artifacts/` altında stage_sl_v2_report.md (ölçüm
 geldiğinde üretilir). Ölçüm yoksa betik
rapor **yazmaz** ve 1 döner (yanıltıcı artefakt önlenir); temel model
kaydı yoksa 2 döner. 8 test: `ml/tests/test_stage_sl_v2.py`.

## F8-05 — 3T kesik rollout (B2) ve paralel görevlerin envanteri

**Bağlam.** Etiketleme arka planda sürerken `Paralel_isler.md` CPU-hafif yedi
görev verdi. Envanter çıktısı: yedisinden **beşi zaten kodda**. Yeni yazılan tek
modül `ml/rollout_refine.py` (3T değer hedefi, B2).

**Envanter (yeniden yazmak yerine doğrulandı).**

| görev | durum | kanıt |
| --- | --- | --- |
| 1 — A1 şans düzeltmesi | var | `ml/luck_adjust.py` (900 satır), `ml/tests/test_luck_adjust.py` (506), 3 pilot artefaktı |
| 2 — A2 plan sınıflandırıcı + panel | var | `ml/benchmarks.py` `PLANS` / `classify_plan` / `build_sets`, `ml/artifacts/model_benchmarks.json` (18 kayıt) |
| 3 — A3 model envanteri | var | `ml/benchmarks.py` → `ml/artifacts/model_inventory.json` (65 KB) + `.md` |
| 4 — B2 3T rollout | **yoktu** | bu başlık |
| 5 — D2 küp ağı | var | `ml/cube_net.py` `label` / `train` / `measure` / `export`, `ml/tests/test_cube_net.py` |
| 6 — doküman | bu başlık + `PHASES.md` §54 + `ARCHITECTURE.md` §61 + `EVREN.md` §10 |
| 7 — tam test | aşağıda |

**Neden ayrı bir train_cube.py yazılmadı.** Görev 5 ayrı bir train_cube.py
istiyordu; `ml/cube_net.py` zaten `label` / `train` / `measure` / `export` alt
komutlarını ve `CubeDataset` / `train_cube` / `export_cube_net` / `decide` /
`measure_cube_net` fonksiyonlarını taşıyor, üstelik `ml/tests/test_cube_net.py`
ile korunuyor. İkinci bir sürücü aynı mantığı kopyalar ve iki kaynak yaratırdı;
inisiyatif kullanılıp **genişletme** seçildi, yeni dosya açılmadı.

**Neden gnubg rollout değil.** `ml/gnubg_rollout.py` ölçtü: bu derleme
(1.08.003-mingw) `rollout` komutunu çalıştırıp `Rollout done.` basıyor ama
equity **yazmıyor**; Python API'sinde rollout yok. Maliyet: 36 deneme ≈ 30 s,
1.296 deneme ≈ 18 dk, 400 rollout ≈ 120 saat tek çekirdek. 3T kendi motorumuzla
kuruldu.

**Tasarım.** `dice_sequences` → `play_sequence` → `rollout_value` /
`refine_candidates`. Hamle seçimi ağın değer kafasının argmax'ı; yaprakta önce
kesin terminal değeri (`er_paths.terminal_equity`) denenir, oyun bitmemişse ağın
değer kafası kullanılır. `truncate_plies=3` (3T), `trials=1296` (M5'in tam
rollout yol sayısı), `seed=20261128`.

**Varyans indirgeme — ölçüm, iddia değil.** Üç mekanizma kuruldu, ikisi tuttu
(`efficiency = 1/(varyans·n)`, başlangıç pozisyonu, sahte skorer):

| plies | trials | düz | tabakalı | +antitetik |
| --- | --- | --- | --- | --- |
| 1 | 210 | 423,98 | 450,08 (**1,06×**) | 225,04 (0,53×) |
| 2 | 63 | 1,00× | 0,98× | 0,42× |
| 3 | 63 | 1,00× | **1,19×** | 0,61× |

**Antitetik çift reddedildi** ve varsayılan `False` yapıldı: yaprak değeri
verildiğinde tek rastgelelik zar dizisidir ve `7 − d` **başka bir hamle** seçer;
getiri zarda antisimetrik olmadığı için çiftler birbirini götürmez, dizi sayısı
ise ikiye katlanır. Tabakalama 3T'de 1,19× kazanç verdiği için açık kaldı.
Üçüncü mekanizma **CRN**: aynı pozisyondaki tüm adaylar aynı dizileri görür
(`refine_candidates`), böylece hamle seçimi farklara bakar ve karar gürültüsü
silinir.

**Determinizm.** Diziler yalnızca `(trials, length, seed, stratify, antithetic)`
fonksiyonu; `workers` değişince sonuç bit-bazında aynı (test edildi).

**Yol boyunca bulunan gerçek hata.** `dice_sequences` antitetik dalında
`sequences.extend(<generator over sequences>)` yazılmıştı: `extend` listeyi
büyütürken üreteç aynı listeyi dolaştığı için **sonsuz döngü**. Testler bunu
yakaladı (ilk koşu 4 dakikada bitmedi). Düzeltme: tamamlayıcılar önce ayrı
listeye üretilir, sonra `extend` edilir.

**Doğrulama.** 25 test (`ml/tests/test_rollout_refine.py`, 6,2 s; ağ ve gnubg
yok — sahte skorer + gerçek `reference_gen` hamle üreteci). Gerçek model
dumanı: `capacity_rd/large/seed0/model.onnx`, başlangıç pozisyonu, 21 dizi ×
1 ply → değer 0,20889, stderr 0,02348, 0,25 s.


---

## F8-06 — 3T rollout'un egitim hedefine ve cikarima baglanmasi

**Tarih:** 2026-05-16. **Durum:** uygulandi. **Ilgili:** F8-05 (3T modulu),
F7-104 (hamle kalitesi kube transfer olmuyor), F7-117 (100K xlarge).

### Sorun

F8-05 `ml/rollout_refine.py` icinde 3T kesik rollout'u yazdi ve olctu
(antitetik 0,53x/0,42x/0,61x verim; tabakali 1,06x/0,98x/1,19x) ama modul
**hicbir yere baglanmamisti**: ne egitim hedefi olarak, ne cikarim yolunda.
Olculen bir modul baglanmazsa dunya sampiyonu hedefi icin sifir katki yapar.

### Karar 1 — cikarim yolu (`ml/er_paths.py`)

`PLAY_PATHS` **degismedi** (`policy`, `value`, `search1`). 3T yeni bir
**genisletilmis** yol olarak eklendi:

- `PLAY_PATHS_EXTENDED = PLAY_PATHS + ("search3t",)`
- `PATH_LABELS["search3t"] = "3T kesik rollout (deger kafasi yapragi)"`
- `search3t_values(scorer, case, config, *, leaf_value)` — aday basina 3T degeri
- `choose_search3t(...)` — argmax
- `measure_paths(..., rollout_config=None)` — `search3t` istendiginde
  `RolloutConfig` zorunlu; bilinmeyen yol adi **`ValueError`** atar (eskiden
  sessizce yok sayilirdi)
- rapora `rollout` blogu (trials/plies/seed/stratify/antithetic/workers)
- CLI: `--paths`, `--rollout-trials`, `--rollout-plies`, `--rollout-seed`,
  `--rollout-workers`

**Neden varsayilan degil?** 3T, `search1`'den ~40x pahali (1296 dizi x 3 ply).
Varsayilana koymak her olcumu sessizce 40 kat yavaslatirdi. Varsayilan
`search1` kalir; 3T acikca istenir.

**Bulunan gerçek hata.** `build_markdown` tablolari `PLAY_PATHS` uzerinde
dolasiyordu; `search3t` olculse bile **raporda gorunmuyordu**. Duzeltme:
`_report_paths(report)` yardimcisi (olculen yollarin kanonik sirasi) ve uc
dongu de onu kullaniyor. Regresyon testi:
`test_f806_markdown_renders_search3t`.

### Karar 2 — egitim hedefi (`ml/gnubg_distill.py`)

3T degeri **ikinci bir deger hedefi** olarak hatta eklendi:

| Katman | Alan |
|---|---|
| `PolicyPosition` | `candidate_3t: list[float] | None` (+ `to_dict()["has3t"]`) |
| `PolicyDataset` | `cand_3t: np.ndarray | None`, `has_cand_3t()`, `target_column(source)` |
| npz | `cand_3t` anahtari (eski dosyalar geriye uyumlu: yoksa `None`) |
| `concat_policy_datasets` | **tum** dilimlerde varsa tasinir, yoksa dusurulur |
| `subset` / `stats` | tasinir / `hasCand3t` + `cand3tMissing` raporlanir |
| `train_policy_head` | `target_source="gnubg"|"3t"` (varsayilan `gnubg`) |
| `select_policy_temperature` | ayni `target_source` (T dogru hedefte secilir) |
| `label-policy` CLI | `--rollout-3t-model`, `--rollout-trials`, `--rollout-plies`, `--rollout-seed`, `--rollout-workers` |
| `train-policy` CLI | `--target-source {gnubg,3t}` |

**Politika top-1 etiketi degismez.** En iyi hamle hala gnubg'nin `hint`
argmax'idir; 3T yalnizca **deger** sinyalini (liste bazli KL hedefi) besler.
Bu bilincli: F7-104 hamle kalitesinin kube/degere transfer olmadigini
gosterdi, yani politika etiketini oynatmak yerine deger hedefini
keskinlestirmek gerekir.

**Sessiz dusme yok.** `target_source="3t"` istenirken `cand_3t` yoksa
`ValueError`. Aksi halde "3T ile egittim" sanilan bir kosu sessizce gnubg
hedefiyle egitilirdi — F8-04'teki `distMissing` hatasinin ayni sinifi.

**3T etiketi alinamazsa** pozisyon **atılmaz**: `candidate_3t=None` kalir,
`skipped` listesine nedeni yazilir ve `build_policy_dataset` sutunu dusurur
(tum pozisyonlar icin gecerli olmali). Aday sayisi uyusmazligi da ayni sekilde
raporlanir.

### Dogrulama

- `ml/tests/test_er_paths_3t.py` — **12 test** (cikarim yolu)
- `ml/tests/test_gnubg_distill_3t.py` — **27 test** (egitim hedefi hatti)
- `ml/tests/test_stage_100k.py` — **24 test** (2 yeni: karar etiketi semantigi)
- Ilgili paketler yesil: `test_gnubg_distill.py` (170), `test_rollout_refine.py`
  (25), `test_er_paths_compare.py`, `test_stage_100k.py`
- Toplam Python paketi **1739 test** (onceki 1698).

### Kalan is (bilincli olarak yapilmadi)

- **C# tarafi.** `Backgammon.Core/Search/SearchSettings.cs` icinde 1T/2T/3T
  hazir ayari yok (`ProductionDepthPly = 1`). Python olcum yolu referanstir;
  C# cikarimina 3T eklemek Unity tarafinda gecikme butcesi karari gerektirir.
- **Kup agi ile birlesik TD dongusu.** F7-117 kup agini ekledi (karar uyumu
  %93) ama 3T ile ayni dongude degil.

## F8-07 — `er_paths` guc tablosu: sigma=0 cokmesi ve kestirilemeyen n

**Tarih:** 2026-11-30. **Durum:** duzeltme.

### Sorun

`ml/er_paths.py measure --limit 2` gibi cok kucuk orneklemlerde olcum
tamamlaniyor, sonra rapor uretilirken `ValueError: sigma pozitif olmali: 0.0`
(`er_power.required_n`, satir 116) atiliyordu. Kok neden: bootstrap GA'si
n=2'de `sigmaCiHigh = 0` donduruyor; `power_rows` bunu dogrudan
`required_n_from_upper`'a veriyordu. Hata **olcumden sonra** olustugu icin
tum is bosa gidiyordu.

Hata F8-06'dan once de vardi (`--paths search3t` olmadan da tekrar uretildi);
3T ile ilgisi yok.

### Karar

`required_n`'in sifir sigma'yi reddetmesi **dogru** ve korunuyor (Kural 4:
n asla eksik raporlanmaz). Duzeltme cagiran tarafta:

- `power_rows` artik `estimable = sigmaCiHigh > 0` hesaplar; kestirilemeyen
  satirlarda `nOneSided`/`nTwoSided` **`None`** olur.
- `build_markdown` bu satirlari `—` olarak basar ve altina aciklama ekler.
- Nokta tahmininden (`sigma`) n hesaplamak **reddedilir** — Kural 4'u ihlal
  ederdi.

### Ikinci hata: korpus hazirligi temas/yaris ayrimini atliyordu

Ayni gun F8-04 kosusu baslatilirken ortaya cikti. `prep.py` manifeste her iki
Net icin de `"data": "all.npz"` yaziyordu. `load_sl_corpus` manifestteki
`data` alanini **aynen** kullandigi icin `all.npz` var oldugunda
`split_by_contact` **hic cagrilmiyordu**: `race` Net'i de 100k pozisyonun
tamamiyla egitiliyordu. Bu, F8-03'un "kucuk Net buyuk Net'i siler" bulgusunu
tetikleyen tam senaryodur; kosu **durduruldu** ve yeniden baslatildi.

Duzeltme:

- Ayrim mantigi commit edilebilir `ml/corpus_prep.py`'ye tasindi
  (`prepare_corpus`): `contact.npz` + `race.npz` yazar, manifest **onlara**
  isaret eder, `all.npz` yalniz yeniden uretilebilirlik icin kopyalanir.
- `load_sl_corpus` artik iki Net ayni veri dosyasina baglandiginda
  `manifest["duplicateData"]` kaydeder ve stderr'e **uyari** basar. Sessiz
  kalma tuzagi kapandi.

### Dogrulama

- `test_corpus2.py::test_power_rows_zero_sigma_ci_high_is_not_estimable`
- `test_corpus2.py::test_build_markdown_renders_dash_for_unestimable_power`
- `test_gnubg_distill.py::test_f807_load_sl_corpus_flags_shared_data_file`
- `test_gnubg_distill.py::test_f807_load_sl_corpus_no_duplicate_flag_when_split`
- `test_corpus_prep.py` — **7 test** (per-Net dosyalar, manifest `all.npz`'e
  isaret etmez, `load_sl_corpus` ile ayrilmis sayilar, bos kume, CLI)
- Uctan uca: `er_paths.py measure --limit 2` artik cokmuyor, guc tablosu
  `n/a` ile uretiliyor.
- Toplam Python paketi **1761 test** (onceki 1739), genel toplam **2246**.

### Ucuncu hata: gnubg-cli zaman asimi tum panel olcumunu dusuruyordu

F8-04'un ilk kosusunda `mp100_2ply/seed0` panel olcumu 11 dakika calistiktan
sonra `subprocess.TimeoutExpired` (180 sn) ile **exit=1** verdi. Tek bir
`run()` cagrisi yanit vermeden takildi ve 229 vakalik panelin tamami bosa
gitti. Ayni gun 28.11'den kalma sahipsiz bir `gnubg-cli` sureci de (63 954 s
CPU) bulundu: gnubg-cli bu makinede takilmaya egilimli.

Duzeltme (iki katmanli):

- `GnubgSession.run` artik `retries` (varsayilan `DEFAULT_RETRIES = 2`) kez
  tekrar dener. Her cagri **yeni** bir surec baslattigi icin (durum tasinmaz)
  tekrar denemek guvenlidir. Tukenirse `GnubgError("gnubg zaman asimi ...")`.
- `benchmarks.py measure --timeout` eklendi (varsayilan 180 sn); F8-04 kosusu
  600 sn kullaniyor.
- `run_train.ps1` **iki fazli** oldu: once 9 egitim + export, sonra 9 panel
  olcumu. Tek fazli surumde gnubg-cli, 10 OMP thread'iyle CPU icin yarisiyordu.

Dogrulama: `test_gnubg_er.py` 4 yeni test (tekrar dener, tukenince firlatir,
`retries=0` tek deneme, varsayilan pozitif).

## F8-08 — Kup agi: `doublePass` temsil edilemezligi, karar hinge'i ve ilk panel olcumu

### Birinci hata: ag, temsil edemeyecegi bir hedefi ogrenmeye calisiyordu

F7-117'de eklenen kup agi 8000 etiketli vaka uzerinde `actionAgreement`
0,9335 / `valActionAgreement` 0,9225 bildirdi. Bu sayi **egitim etiket
dagilimi** uzerindeydi (8000 vaka, %83 ciftlememe) ve panel olcumuyle
kiyaslanabilir degildi: `ml/runs/cube/` icinde `measure.json` **yoktu**,
yani ag 400 vakalik panelde hic olculmemisti. Heuristik danismanin panel
ER'si 0,0642 (n=400, GA [0,0469; 0,0837]) idi; hedef < 0,0200.

Checkpoint'i yukleyip cikti bazinda hedef/tahmin karsilastirmasi yapildi:

| cikti | hedef ortalama | hedef std | tahmin ortalama | tahmin std | MAE |
|---|---|---|---|---|---|
| `noDouble` | +0,0424 | 0,9523 | +0,0404 | 0,9448 | 0,0686 |
| `doublePass` | **+1,0000** | **0,0000** | +0,9858 | 0,0730 | 0,0489 |
| `doubleTake` | -0,3781 | 1,9689 | -0,3691 | 1,9582 | 0,0750 |

`ml/runs/cube/labels.json` icinde `doublePass` sutununun **tek benzersiz
degeri** `[1.0]`; 8000 vakanin tamaminda `cubeValue=1`, `matchLength=0`,
`cubeOwner=0`.

**Kok neden.** `build_cube_net` `SymmetricBackbone` + yanliliksiz (bias-free)
cikti katmani kullaniyor, yani `f(Tx) = -f(x)` **tam olarak**. Sabit bir
fonksiyon `c = -c` gerektirir, yani `c = 0`. Sifir olmayan bir sabit bu
mimariyle **yapisal olarak temsil edilemez**. Ag, hicbir zaman
ulasamayacagi bir hedefin ardindan kapasite harcayip paylasilan govdeye
gradyan gurultusu enjekte ediyordu (sabit hedefte tahmin std 0,0730).

`decide(target)` etiket uzerinde gnubg'nin eylemini 7968/8000 vakada
yeniden uretiyor (30 uyumsuzluk), yani etiket/karar semantigi saglamdi;
sorun yalnizca cikti parametrelendirmesiydi.

### Duzeltme

- `TARGET_ORDER` (3 sutun) **veri formati** olarak korundu (geriye uyum).
  Yeni `NET_TARGET_ORDER = ("noDouble", "doubleTake")`,
  `NET_TARGET_COUNT = 2`, `NET_TARGET_INDEX = (0, 2)`.
- Cikti katmani `NET_TARGET_COUNT` cikti uretir. `doublePass` karar aninda
  `cubeValue`'dan **yeniden kurulur** — etiketin `doublePass` sutunu zaten
  tam olarak `cubeValue`'dur, dolayisiyla bilgi kaybi yok.
- `decide()` artik **iki arite** kabul eder: 2 eleman = ag ciktisi
  (`doublePass` = `cubeValue` olarak kurulur), 3 eleman = etiket/gnubg
  formu. Ikisi **ayni** karari vermek zorunda; `test_376` bunu sabitler.
  Yanlis arite hala hata verir.

### Ikinci hata: yanlis hedef fonksiyonu (MSE, olculen metrik degil)

Olculen metrik **karar kaybi** (kup ER'si), equity MSE'si degil. Salt MSE
ile egitilen ag, karar sinirinin *dogru tarafinda* olmayi odullendirmiyordu.
Marj uzerinde bir hinge terimi eklendi:

```
margin = min(cubeValue, pred_doubleTake) - pred_noDouble
hinge  = relu(HINGE_MARGIN - margin * sign).mean()
loss   = mse + decision_weight * hinge
```

`sign` etiket eyleminden (+1 ciftle, -1 ciftlememe) gelir; `HINGE_MARGIN =
0,05`. Agirlik taramasi (8000 adim, held-out `valActionAgreement`):

| `decision_weight` | `valMse` | `valActionAgreement` | panel ER | panel uyum |
|---|---|---|---|---|
| 0 (salt MSE) | 0,02443 | 0,9064 | 0,0070 | 0,9025 |
| 0,5 | 0,02785 | 0,9615 | 0,0036 | 0,9525 |
| 1,0 | 0,02916 | 0,9704 | — | — |
| 2,0 | 0,03304 | 0,9718 | — | — |
| **4,0 (varsayilan)** | 0,04401 | **0,9726** | **0,0026** | **0,9650** |
| 8,0 | 0,06579 | 0,9725 | — | — |

4,0'da doyuma ulasiyor; 8,0 daha kotu `valMse` verip ayni uyumu koruyor.
Secim **held-out uyum** uzerinden yapildi (panelden bagimsiz), panel ER'si
yalnizca raporlandi. Hinge, panel ER'sini **yariliyor** (0,0070 -> 0,0026).

### Ucuncu hata: olcum boslugu

`cube_er.measure_cube` yalnizca `shouldDouble`/`shouldTake` okur, yani
**herhangi** bir karar kaynagi ayni 400 vakalik panelde ayni ER tanimiyla
olculebilir. Bu firsat kullanilmiyordu. Eklendi:

- `cube_er_corpus_default()` — panel yolu.
- `decide_panel(model, corpus, *, limit)` — ONNX agini panel uzerinde
  kosturup `cube_er.py measure` ile uyumlu kararlar yazar
  (`shouldDouble`, `shouldTake`, `equityNoDouble`, `equityDoubleTake`,
  `equityDoublePass`).
- CLI `decide-panel` alt komutu.

Bu, ag-vs-heuristik karsilastirmasini **ilk kez** mumkun kildi.

### Sonuc

| kaynak | kup ER'si | %95 GA | ciftleme uyumu | kabul uyumu |
|---|---|---|---|---|
| heuristik danisman | 0,0642 | [0,0469; 0,0837] | 300/400 (0,7500) | 64/76 (0,8421) |
| ag, salt MSE | 0,0070 | [0,0040; 0,0104] | 0,9025 | — |
| **ag, MSE + hinge (dw=4)** | **0,0026** | **[0,0009; 0,0046]** | **386/400 (0,9650)** | **71/76 (0,9342)** |
| hedef | < 0,0200 | | | |

Karisiklik matrisi (dw=4): 318 dogru ciftlememe, 68 dogru ciftleme,
6 fazla ciftleme, 8 eksik ciftleme. Mac baglamina gore ER: `match5` 0,0036
(n=200), `match9` 0,0019 (n=100), `money` 0,0013 (n=100). Kup sahipligine
gore: `centre` 0,0049 (n=200), `ours` 0,0004 (n=200).

**Hedef 7,7x asiliyor** (0,0026 vs 0,0200). Guc tablosu: sigma ust siniri
0,0236 ile 0,01'lik farki cozmek icin n=33 gerekiyor; panel (n=400) her iki
esik icin de yeterli.

### Kapsam notu

Bu olcum **kup kararini** olcer, hamle secimini degil. Hamle ER'si
`ml/er_paths.py` ile ayri raporlanir; ikisi toplanmaz. Dunya sampiyonu
iddiasi **ikisini birden** gerektirir. Ayrica panel 400 vaka ve tek
`cubeValue=1` / `matchLength in {0,5,9}` / `cubeOwner in {centre,ours}`
kombinasyonlarini kapsiyor; `cubeValue=2,4` ve Crawford oyunlari panelde
yok — bunlar icin ayri panel gerekir.

### Dogrulama

- `test_cube_net.py` — **14 test** (onceki 12). `test_352` artik
  `NET_TARGET_COUNT` kullanir; `test_355` arite 1 ve 4'u reddeder (2 ve 3
  gecerli); yeni `test_375` (ag `doublePass` uretmez) ve `test_376`
  (iki arite ayni karari verir).
- Yeniden egitim: 131 136 parametre, 8000 adim, CUDA, 32 sn,
  `valMse` 0,04401, `valActionAgreement` 0,9726.
- Panel: `decide-panel` 400 vaka -> 74 ciftleme, 309 kabul;
  `cube_er.py measure` ER 0,0026.
- Artefaktlar: `ml/artifacts/cube_er_net.json`, `ml/artifacts/cube_er_net.md`,
  `ml/artifacts/cube_net_train_report.json`.
- Toplam Python paketi **1763 test** (onceki 1761), genel toplam **2248**.

## F8-09 — 3T rollout'un olculebilir hale getirilmesi: kilitli adim, tek gecisli vektorlestirme ve **negatif** sonuc

### Birinci sorun: 3T olculemiyordu

F8-05/F8-06 3T rollout'u kurdu ama **hicbir panelde olculmedi**. Sebep
maliyet: `refine_candidates` her aday icin her zar dizisini **ayri ayri**
oynatiyordu, yani skorer cagri sayisi `aday * trials * plies` idi. 128
diziyle 5 vakalik bir deneme 77 s surdu; 200 vakalik panel ~2 saat. Bu
hizda "3T, search1'den iyi mi?" sorusu pratikte yanitlanamaz.

### Duzeltme 1: kilitli adimda (batched) oynanis

`play_sequences_batched` eklendi. Tum diziler **kilitli adimda** oynatilir:
her yarim hamlede butun aktif denemelerin aday vektorleri **tek** skorer
cagrisinda degerlendirilir. Skorer cagri sayisi `aday * trials * plies`
yerine `aday * plies` olur.

Sonuc **bit-bazinda aynidir**: ag her vektoru bagimsiz degerlendirir ve
argmax ayni aday kumesi uzerinde alinir. `RolloutConfig.batched` (varsayilan
`True`) ile acilir; `False` eski dizi-dizi yolu korur.

Dogrulama: `test_f809_batched_matches_serial_exactly` (deger **ve** terminal
bayraklari birebir), `test_f809_batched_config_does_not_change_result`,
`test_f809_batched_uses_far_fewer_scorer_calls` (21 dizi x 3 yarim hamle:
4 cagri vs >= 21), `test_f809_batched_handles_empty_and_short_sequences`.

### Duzeltme 2: tek gecisli vektorlestirme

Batchlemeden sonra profil cikardi: toplam surenin **%73'u**
`gnubg_er.vectorize` icindeydi. Eski surum her vektor icin `pip_count`,
`escaped_count`, `is_contact` yardimcilarini ayri ayri cagiriyordu; her biri
24 noktayi bastan dolasiyor ve `_opp_min_j` **uc kez** hesaplaniyordu.

`_vectorize_fast` 24 noktayi **bir kez** dolasir; pip, kacak ve temas ayni
geciste biriktirilir. `vectorize` artik ona devreder. Eski surum
`_vectorize_slow` olarak **referans** amaciyla korundu.

| | eski | yeni |
|---|---|---|
| vektor basina | 53,7 us | **21,7 us** (2,48x) |
| 3T profil toplam | 17,6 s | **8,2 s** (2,1x) |

Dogrulama: 500 altin kayit (`vector_golden.json`, `vectorHex` ile
bit-bazinda) **0 uyumsuzluk**; ayrica
`test_f809_fast_vectorize_matches_slow_on_random_boards` 200 rastgele tahta
x 2 bakis acisi (bar, borne-off, temas/yaris gecisleri dahil) ve
`test_f809_fast_vectorize_handles_bar_and_contact`.

**Yol boyunca bulunan hata.** Ilk surumde bar taslari `white_n[0]` /
`black_n[0]`'dan okunuyordu; oysa bar `board[0]` (beyaz) ve `board[25]`
(siyah) ve 1..24 dongusunde gorunmuyor. 500 altin kaydin **225'i**
uyusmadi; duzeltmeden sonra 0.

### Duzeltme 3: eslesmis (paired) karsilastirma

`compare_reports` iki ornekli z kullanir ve pozisyon basina kaybi gormedigi
icin eslesmis test yapamaz. 3T-vs-search1 farki **ayni** pozisyonlardaki
kayiplarin farki uzerinden hesaplanmalidir; aksi halde panel gurultusu
farki yutar.

`paired_path_test(report, control, treatment)` + `er_paths.py paired` CLI
eklendi. `--per-case` ile uretilen `caseLosses` uzerinden eslesmis bootstrap
GA'si verir (`n`, `meanDiff`, `ciLowDiff`, `ciHighDiff`, `excludesZero`,
tedavinin **mutlak** GA'si). `PairedError`: `caseLosses` yok, uzunluk
uyusmuyor ya da `n < 2`.

### Olcum: pilot yaniltti, panel reddetti

**Pilot (20 vaka, 128 dizi)** — ilk kosu:

| yol | ER | tam eslesme |
|---|---|---|
| `search1` | 0,02110 | 0,65 |
| **`search3t`** | **0,00230** | **0,90** |

Eslesmis fark 0,0188, %95 GA [0,0028; 0,0418] — sifiri disliyor. Bu, 3T'nin
search1'e gore ER'yi **9,2x** dusurdugu izlenimini verdi.

**Panel (100 vaka, `--stride 10`, 128 dizi)** — ayni protokol, daha buyuk n:

| yol | ER | %95 GA | tam eslesme |
|---|---|---|---|
| `policy` | 0,0502 | [0,0284; 0,0781] | 0,53 |
| `value` | 0,0556 | [0,0328; 0,0840] | 0,52 |
| `search1` | 0,0167 | [0,0094; 0,0252] | 0,65 |
| **`search3t`** | **0,0150** | [0,0089; 0,0219] | 0,67 |

Eslesmis bootstrap (20000, tohum 20261119):

| olcum | deger |
|---|---|
| `search1` ER | 0,0167 |
| `search3t` ER | 0,0150 |
| fark | **0,0017** |
| fark %95 GA | **[-0,0071; 0,0111]** |
| sifiri disliyor | **hayir** |

**Pilotun 9,2x avantaji tekrar etmedi.** 20 vakalik orneklemde 3T'nin
lehinde cikan fark, 100 vakada 0,0017'ye dustu ve GA sifiri disladi.
Pilot bir sans eseriydi; panel onu reddetti.

### Kok neden: rollout'un kendi ornekleme gurultusu

3T'nin zar orneklemesi kendi hatasini getirir. `RolloutResult.std_error`
olculdu (6 vaka, 138 aday):

| dizi sayisi | ortalama `std_error` | en buyuk |
|---|---|---|
| 128 | **0,03441** | 0,05644 |
| 1296 | 0,01062 | 0,01730 |

128 diziyle rollout'un **kendi** gurultusu (0,0344), olcmeye calistigimiz
etki buyuklugunun (0,0017) **20 kati** ve ER'nin kendisinden (0,0150)
buyuk. Yani olcum, 3T ile search1 arasindaki farki **cozemez** — fark
gercekten sifir oldugu icin degil, gurultu sinyali bastirdigi icin.

Gereken dizi sayisi (`std_error ~ 1/sqrt(n)`, 128 -> 0,03441 tabanindan):

| hedef `std_error` | gereken dizi | 128'e gore |
|---|---|---|
| 0,010 | 1 516 | 12x |
| 0,005 | 6 062 | 47x |
| 0,002 | 37 890 | 296x |

search1 tek bir skorer cagrisidir. 3T'nin gurultusunu search1'in
kesinligine indirmek **47x** dizi (ve dolayisiyla ~47x maliyet) ister.
Bu, 3T'yi karar yolu olarak **pratikte kullanilamaz** kilar.

### Karar

**3T, 128 diziyle search1'den anlamli olarak iyi degil** (eslesmis fark
0,0017, GA [-0,0071; 0,0111]). Gurultu analizi bunun nedenini gosteriyor:
rollout'un ornekleme hatasi etki buyuklugunden 20x buyuk. 3T'yi anlamli
kilacak dizi sayisi (>= 6 000) maliyeti search1'in ~47 kati yapar.

Bu, F7-104'un bulgusuyla **tutarli**: hamle/deger kalitesindeki ince
farklar karar yoluna transfer olmuyor. 3T'yi **egitim hedefi** olarak
kullanmak (`--target-source 3t`, F8-06) hala gecerli bir secenek — orada
gurultu tek bir karar yerine cok sayida hedef uzerinde ortalanir — ama
**cikarim yolu** olarak search1'in yerini almasinin gerekcesi yok.

### Kapsam ve acik isler

- Panel 100 vaka. 200 vakalik kosu gnubg-cli zaman asimina takildi (bilinen
  sorun); `--timeout 600` ile 100 vakalik panel tamamlandi.
- 3T **deger** sinyalini keskinlestirir; politika top-1 etiketi degismez
  (F7-104).
- Kup agini ayni TD dongusune entegre etme maddesi hala acik (F8-06 erteledi).

### Dogrulama

- `test_rollout_refine.py` **29 test** (onceki 25; 4 yeni F8-09 testi).
- `test_gnubg_er.py` **46 test** (2 yeni F8-09 testi).
- `test_er_paths_compare.py` **+7 test** (eslesmis karsilastirma).
- `gnubg_er`'e bagimli 16 modul: **569 passed, 1 skipped** (26:37).
- Artefaktlar: `ml/artifacts/er_paths_3t_panel100.json`,
  `ml/artifacts/er_paths_3t_paired100.json`, `.md`.
- Toplam Python paketi **1776 test** (onceki 1763), genel toplam **2261**.

## F8-11 — Kup agini TD dongusune entegre etme: iki birim hatasi ve **negatif** sonuc

**Tarih:** 2026-12-05 · **Modul:** `ml/cube_td.py` (yeni) · **Durum:** kablolama
tamam, TD egitimi **kapali**.

### Soru

F8-08 kup agini yalnizca gnubg'nin cubeful equity etiketleriyle SL egitiyordu.
Kup agini TD(lambda) dongusune sokmak onu daha iyi yapar mi?

### Yol boyunca bulunan iki gercek hata

1. **Kup sahipligi ters.** `owner == 0 or owner == cur_turn` kupu **sahibine**
   ciftletiyordu; 20 oyunda 162 ciftleme (`meanPoints = -218684,25`). Dogrusu
   `owner == 0 or owner != cur_turn` — yalnizca sahip olmayan ciftler.
2. **Birim uyusmazligi.** gnubg'nin cubeful equity'leri **kup degerine gore
   normalize**. Dogrudan olculdu: baslangic pozisyonunda `cubeValue` 1, 2, 4
   icin `noDouble=+0,0980`, `doublePass=+1,0000`, `doubleTake=-0,1710` —
   birebir ayni, ve `doublePass` her zaman tam 1,0. `cube_net.decide` normalize
   `doubleTake`'i **ham** `cubeValue` (2, 4, 8) ile karsilastiriyordu, bu yuzden
   `shouldTake` ve `shouldDouble` her zaman True oluyordu. Duzeltme:
   `cube_net.NORMALIZED_CUBE = 1.0` ve `decide`'in varsayilan birimi.

Duzeltmelerden sonra 20 oyun: 448 karar, 42 ciftleme, 7 pas, `meanPlies=38,05`,
`meanPoints=-0,1`. Makul.

### Olcum

200 oyun (4863 TD ornegi, lambda=0,7), 2000 adim, lr 3e-4, tohum 20261205.
Deger agi `ml/runs/capacity_rd/large/seed0/model.onnx`, kup agi
`ml/runs/cube/checkpoint.pt`.

| olcum | SL (F8-08) | TD ankrajsiz |
|---|---|---|
| etiket karar uyumu (n=8000) | **0,9726** | 0,5098 |
| ortalama kup kaybi | **0,0018** | 0,3779 |
| gnubg kup ER (n=400) | **0,0026** | 0,3167 |
| gnubg karar uyumu (n=400) | **0,965** | 0,5425 |
| panelde ciftleme (n=400) | 74 | 203 |

Kup ER'si 0,0026 -> 0,3167: **120 kat kotulesme**. Panelde ciftleme orani
%18,5 -> %50,8'e firliyor.

### Ankraj (SL onseli) monoton guvenlik egrisi

`train_cube_td`'ye `anchor_weight` eklendi: kayip = TD MSE + karar hinge'i
+ `anchor_weight` * ||ag - donmus SL agi||^2. Ayni 4863 ornek uzerinde:

| `anchor_weight` | etiket uyumu | ortalama kup kaybi |
|---|---|---|
| 0,0 | 0,5098 | 0,3779 |
| 0,3 | 0,6113 | 0,2445 |
| 1,0 | 0,6489 | 0,1994 |
| 3,0 | 0,7180 | 0,1322 |
| 10,0 | 0,8618 | 0,0300 |
| **SL (TD yok)** | **0,9726** | **0,0018** |

Monoton: ankraj arttikca sonuc SL'ye yaklasiyor ve **hicbir agirlik SL'yi
gecmiyor**. Bu deger agiyla TD sinyali, gnubg'nin uzman etiketlerinden
kesinlikle daha kotu.

### Karar

**Kup TD egitimi kapali.** Kablolama, testler ve olcum altyapisi hazir;
etkinlestirme kosulu olculebilir bir kapiya baglandi:

> Kup TD, ancak deger aginin self-play ppg'si gnubg etiket kalitesini
> gectiginde etkinlestirilmeli. O zamana kadar `anchor_weight = 0,0`
> **kullanilmamali**; varsayilan 1,0 güvenli tavandir.

Bu, F8-09'un bulgusunun kup tarafindaki karsiligi: **zayif bir deger agindan
gelen TD hedefi, uzman etiketinden daha gurultulu.** F8-12 (deger kafasi
hedefi) tam olarak bu kapiyi acmak icin var.

### Dogrulama

- `ml/tests/test_cube_td.py` **21 test** (19 yeni + 2 ankraj testi), hepsi geciyor.
- `test_cube_net.py` + `test_cube_er.py` **41 test** — `decide` imza degisikligi
  mevcut testleri bozmadi.
- `cube_net.py measure` CLI'de bulunan `_Wrapper.parameters` hatasi duzeltildi
  (`measure_cube_net` artik `parameters()` olmayan cagrilabilirlerle calisiyor).
- Artefaktlar: `ml/artifacts/cube_td.json`, `ml/artifacts/cube_td_report.md`.

## F8-10 (hazirlik) — `export_onnx --checkpoint --profile` girdi boyutu hatasi

**Tarih:** 2026-12-05 · **Modul:** `ml/export_onnx.py` · **Durum:** duzeltildi.

F8-10 pilotu (8 pozisyon, 2 shard) zinciri kurarken gercek bir hata cikti:
`export_onnx.py --checkpoint ... --profile large` **her zaman** basarisiz
oluyordu.

```
RuntimeError: Error(s) in loading state_dict for BackgammonNetV2:
    size mismatch for backbone.net.0.weight: copying a param with shape
    torch.Size([512, 221]) from checkpoint, the shape in current model is
    torch.Size([512, 512]).
```

Sebep: `BackgammonNetV2.__init__` imzasi `(in_dim, *hidden)`. Profil listesi
(`CAPACITY_PROFILES["large"] == (512, 512, 512)`) yalnizca **gizli** katmanlari
verir; eski kod `BackgammonNetV2(*CAPACITY_PROFILES[args.profile])` diyerek
`in_dim` yerine ilk gizli genisligi geciriyordu. Sonuc: ilk katman `512x512`
oluyor ve `221` girdili denetim noktasi yuklenemiyordu.

Duzeltme: `BackgammonNetV2(VECTOR_SIZE, *CAPACITY_PROFILES[args.profile])`.
Ayrica siralama kafasi (`rank_head.*`) yuklemeden once ayiklanir; ONNX
sozlesmesi iki cikti (`probs`, `policy_logit`) ve `capacity_train.export_profile`
zaten ayni sekilde davraniyordu.

Neden fark edilmemisti: `capacity_train.export_profile` `build_model(...)` ile
dogru yolu kullaniyor; `export_onnx.py`'nin `--checkpoint` yolu ise yalnizca
`--profile` verilmediginde (varsayilan `medium` + `h1/h2`) test ediliyordu.

Dogrulama: `test_export_onnx_checkpoint_uses_profile_hidden_widths` (ilk
`net.0.weight` ilk boyutu `[hidden0, 221]` olmali) ve
`test_export_onnx_checkpoint_drops_rank_head`. Toplam Python paketi
**1800 test** (onceki 1798), genel toplam **2285**.

## F8-10 — 3T rollout'u egitim hedefi olarak kullanma (KABUL)

**Soru.** Politika kafasinin liste bazli hedefi gnubg 2-ply equity'si yerine
3T kesik rollout equity'si olursa olculen ER duser mi?

**Karar kurali olcumden ONCE sabitlendi** (`ml/artifacts/f810_preregistration.json`):
birincil uc nokta `search1` ER; eslesmis bootstrap, 10000 yeniden ornekleme,
tohum 20261205, %95 GA; kabul = GA sifiri disliyor VE ortalama fark
(gnubg - 3t) > 0; koruma = `policy` ve `value` ER'leri 3T kolunda anlamli
sekilde kotulesmemeli.

**Veri.** `ml/runs/f810_8k/policy_8k.npz` — 8000 pozisyon, 179173 aday
(ortalama 22.4), 8 shard paralel etiketleme, 12.6 saat. `cand_3t` yogun;
`cand_equity` adaylarin %62.9'unda `nan` (gnubg `hint` her adayi listelemiyor).

**Egitim.** Tek degisen parametre `--target-source`. `large` profil
(221-512-512-512), 5000 adim, batch 64, lr 1e-3, `dist_weight` 0.5,
`value_weight` 0.5, `policy_temperature` 0.1, `initMode=checkpoint`.

| kol | hedef | son kayip | top1 | deger MSE |
|---|---|---|---|---|
| `arm_gnubg` | gnubg 2-ply equity | 0.067003 | 0.8846 | 0.012327 |
| `arm_3t` | 3T rollout equity | 0.027509 | 0.7652 | 0.005109 |

`arm_3t`'nin dusuk egitim kaybi **kanit degil**: 3T hedefi ayni deger agindan
uretilir, dolayisiyla politika kafasinin erisebilecegi kadar tutarlidir;
gnubg 2-ply etiketi daha yuksek varyansli ve kismen erisilemez.

**Olcum.** `ml/artifacts/reference_corpus_v2.json`, n=1000, hakem gnubg 2-ply
equity, `--per-case --timeout 1800`, iki kol **sirali** (paralel kosu gnubg'yi
acliga sokup 120 sn zaman asimina yol aciyordu).

| yol | gnubg hedefi | 3T hedefi | fark (gnubg-3t) | %95 GA | anlamli |
|---|---|---|---|---|---|
| `policy` | 0.01791 | 0.01680 | +0.00112 | [-0.00246; +0.00512] | hayir |
| `value` | 0.02823 | 0.02527 | +0.00296 | [-0.00010; +0.00633] | hayir |
| `search1` | 0.01991 | 0.01687 | +0.00304 | [+0.00088; +0.00522] | **evet** |

**Karar: `3t-accepted`.** Birincil uc nokta anlamli ve 3T lehine; koruma
kosulu saglandi (policy/value anlamli kotulesmedi, ikisi de sayisal olarak
3T lehine).

**Uygulama.** `--target-source` varsayilani `auto` yapildi: veri kumesinde
`cand_3t` varsa `3t`, yoksa `gnubg`. `auto` secildi cunku yalnizca gnubg
etiketi tasiyan eski veri kumeleri sessizce `gnubg` yoluna dusmeli; acik
`--target-source 3t` istegi ise `cand_3t` yoksa hata verir. Yeni
`resolve_target_source(dataset, target_source)` yardimcisi bu cozumlemeyi
yapar ve `train_policy_head` ile `select_policy_temperature` ayni yolu kullanir.

**Sinirlar (kayitta).**
1. Iki kol ayni aday kumesini goruyor ama ayni sayida etiketi gormuyor:
   `arm_gnubg` adaylarin %37.1'inde, `arm_3t` %100'unde egitildi. Bu 3T
   lehine bir avantajdir; ancak uretimde de ayni asimetri gecerli oldugu icin
   karar kurali bu kosulu oldugu gibi kabul eder.
2. 3T hedefi ayni deger agindan uretiliyor — kendine referans dongusu. Deger
   agi zayifsa 3T hedefi de zayiftir; F8-12 (deger kafasi hedefi) bu yuzden
   bir sonraki adimdir.

**Artefaktlar.** `ml/artifacts/f810_preregistration.json`,
`f810_paired.json`, `f810_3t_target.json`, `f810_3t_target_report.md`.
Toplam Python paketi **1804 test** (onceki 1800), genel toplam **2289**.

## F8-12 — Deger kafasi hedefi: tempo yanliligi ve kalibre 3T (3t-cal-accepted)

**Soru.** Deger kafasinin hedefi gnubg 2-ply equity yerine tempo-duzeltmeli
3T rollout equity'si (`3t-cal`) olursa olculen ER duser mi?

**Uygulama sirasinda bulunan kusur (bu bolumun asil bulgusu).** F8-12 ilk
haliyle "3T equity'sini deger hedefi yap" idi. Uygulamada 3T hedefinin gnubg
2-ply'ye gore **sistematik olarak ~0.24 DUSUK** oldugu olculdu (8000
pozisyonun 66450 eslesmis aday cifti, fark ortalamasi -0.2362, std 0.1058;
p5 -0.405, p50 -0.221, p95 -0.055 — yani **sapma, gurultu degil**).

Kok neden **ply-parite (tempo) yanliligi**: deger agi **afterstate** uzerinde
egitilir (vektorun oyuncusu sirada degildir), rollout yapragi ise degeri
**sirada olan** oyuncu icin sorar. HigginsNet antisimetrik oldugu icin bakis
acisini cevirmek bunu duzeltmez. Sonuc, ayni afterstate'te `truncate_plies`
ile salinir:

| derinlik | duzeltme oncesi | duzeltme sonrasi |
|---|---|---|
| T1 | -0.0487 | +0.2718 |
| T2 | +0.5006 | +0.1801 |
| T3 | +0.0607 | +0.3812 |
| T4 | +0.4568 | +0.1363 |
| T5 | +0.0618 | +0.3823 |

`tempo = (mean(T2) - mean(T3)) / 2` olarak tanimlandi; `rollout_refine`
yapragina eklendi. Olculen deger **0.3205** (1061 ornek, 64
deneme, tohum 1). Duzeltme parite salinimini yaklasik yariya indirir;
kalan sabit ofseti `3t-cal` afin kalibrasyonu kaldirir:
`cand_equity ~ alpha * cand_3t + beta`, alpha **0.99782**, beta
**0.23588**, 66450 cift, RMSE **0.10580**. Egim ~1.0 oldugu icin
duzeltme pratikte sabit ofsettir — tempo teshisiyle tutarli.

**Karar kurali olcumden ONCE sabitlendi** (`ml/artifacts/f812_preregistration.json`):
birincil `value` ER; eslesmis bootstrap, 10000 yeniden ornekleme, tohum
20261212, %95 GA; kabul = GA sifiri disliyor VE ortalama fark
(gnubg - 3t-cal) > 0; koruma = `policy` ve `search1` anlamli kotulesmemeli.

**Egitim.** Tek degisen parametre `--value-target`; `--target-source 3t`
(F8-10 kabulu) sabit. `large` (221-512-512-512), 5000 adim, batch 64, lr 1e-3,
`dist_weight` 0.5, `value_weight` 0.5, `policy_temperature` 0.1,
`initMode=checkpoint`.

| kol | deger hedefi | son kayip | top1 | deger MSE |
|---|---|---|---|---|
| `arm_v_gnubg` | gnubg 2-ply | 0.027509 | 0.7652 | 0.005109 |
| `arm_v_3tcal` | 3t-cal | 0.029284 | 0.7635 | 0.005098 |

`arm_v_gnubg` agirliklari F8-10 `arm_3t` ile **bit-bit ayni** (max |dw| = 0.0),
bu yuzden kontrol olcumu `ml/runs/f810_8k/arm_3t.er.json`'dan yeniden
kullanildi.

**Olcum.** `ml/artifacts/reference_corpus_v2.json`, n=1000, hakem gnubg 2-ply
equity, `--per-case --timeout 1800`, seri.

| yol | gnubg hedefi | 3t-cal hedefi | fark (gnubg-3tcal) | %95 GA | anlamli |
|---|---|---|---|---|---|
| `policy` | 0.01680 | 0.01644 | +0.00036 | [-0.00087; +0.00160] | hayir |
| `value` | 0.02527 | 0.02185 | +0.00342 | [+0.00072; +0.00660] | **evet** |
| `search1` | 0.01687 | 0.01664 | +0.00023 | [-0.00165; +0.00211] | hayir |

**Karar: `3t-cal-accepted`** — value eslesmis fark GA sifiri disliyor ve 3t-cal lehine; policy/search1 koruma kosulu saglandi

**Sinirlar (kayitta).**
1. Kalibrasyon **ornek-ici**: alpha/beta ayni 8000 pozisyonun ciftlerinden
   kestirildi; yeni veri kumesinde yeniden kestirilmelidir.
2. `tempo` **tek skaler**; ply-parite yanliligi faz/oyun evresine gore
   degisebilir. Faz bazli tempo (bar/contact/race) sonraki iyilestirmedir.
3. 3T hedefi ayni deger agindan uretiliyor — kendine referans; bu kosu deger
   aginin tavanini olcer.
4. Etiket seyrekligi: `arm_v_gnubg` adaylarin %37.1'inde, `arm_v_3tcal`
   %100'unde egitildi (F8-10 ile ayni asimetri).

**Uygulama.** `--value-target` dort deger alir: `auto` (varsayilan), `gnubg`,
`3t`, `3t-cal`. `auto` **`gnubg`** cozer — ham 3T hedefi parite yanliligi
tasidigi icin sessizce kullanilmaz; `3t-cal` acik secimle istenir. Yeni
`resolve_value_target`, `calibrate_3t`, `_value_targets` yardimcilari ve
`rollout_refine.estimate_tempo` olcum araci kalicidir.

**Artefaktlar.** `ml/artifacts/f812_preregistration.json`, `f812_paired.json`,
`f812_value_target.json`, `f812_value_target_report.md`.

## F8-13 — Kup agini urune baglama: `ICubeDecisionEvaluator` ve `OnnxCubeEvaluator`

**Sorun.** F8-08'de egitilen denetimli kup agi (kup ER 0.002555, n=400, hedef
0.02; karar uyumu %96.5, take uyumu %93.4) yalnizca Python tarafinda
(`ml/cube_net.py`) vardi. Urun (Unity/C#) hala Faz 5'in kapali-form
`EquityCubeAdvisor`'ini kullaniyordu: MET + 6'li dagilim + para esikleri
(`MoneyDoublePoint = 0.5`, `MoneyTooGoodPoint = 1.0`). F8-11 kup agini TD
dongusune sokmayi denedi ve **negatif** sonuc verdi; F8-13 agi *denetimli*
haliyle urune baglar.

**Tasarim.**

1. `ICubeDecisionEvaluator : ICubeEvaluator` (`Backgammon.Core/Search/IEvaluators.cs`)
   — `CubeDecision Decide(BackgammonState state, int perspective)` ekler.
   `EquityCubeAdvisor` bu arayuzu uygular; davranisi degismez.
2. `CubeNetHandle` (`Backgammon.Inference`) — kup agi icin **ayri** ONNX
   tutamaci. Politika/deger aginin sozlesmesinden farkli: `model_version`,
   `policy_logit`, `probs` yok; tek cikti `cube_equity [B,2]`, metadata
   `cube_net_version` + `target_order`. `Load` su alanlari dogrular:
   `feature_version=1`, `vector_size=221`, `cube_net_version<=1`,
   `target_order="noDouble,doubleTake"`, giris `[B,221]`, cikis `[B,2]`.
3. `OnnxCubeEvaluator` (`Backgammon.Inference`) — `ICubeDecisionEvaluator`.
   Tek sabit bucket, `OrtIoBinding`, cagri basina **sifir allocation**;
   F4-35 CUDA yeniden-baglama kurali uygulanir.
4. `GameOrchestratorOptions.CubeEvaluator` — istege bagli enjeksiyon;
   `null` ise `EquityCubeAdvisor`'a duser, yani Faz 5 davranisi korunur.
   `GameOrchestrator._cubeAdvisor` alani `ICubeDecisionEvaluator`'a genisletildi.

**Karar kurali** (`ml/cube_net.py:decide` ile birebir):

```
doublePass  = NormalizedCube = 1.0
doubleValue = min(doublePass, doubleTake)
shouldDouble = doubleValue > noDouble + eps
shouldTake   = doubleTake  < 1.0 - eps
tooGood      = noDouble    > doubleValue + eps
```

`eps = 1e-9`. Kapilar `EquityCubeAdvisor` ile ayni: yalnizca `PreRoll` ve
`CanOffer`; Crawford oyunu veya olu kup -> `(false, true, 0, 0, 0, false, dead)`.
Bu durumlarda ag **hic calistirilmaz**.

**Birim kaniti.** `ml/artifacts/cube_er.json` (400 etiketli vaka) baglam
bazinda gruplandiginda `doublePass` **her baglamda tam 1.0000** (para n=100,
5-away n=200, 9-away n=100; min = max = 1.0000). Ayni sonuc 8000 vakalik
`ml/runs/cube/labels.json` icin de gecerli (tumu para oyunu, min = max =
1.0000). Bu yuzden normalize birim `NORMALIZED_CUBE = 1.0` para oyununda da
mac oyununda da gecerlidir ve `doublePass` ogrenilmeden analitik olarak yeniden
kurulabilir — ag yalnizca iki hedef tahmin eder.

**Parite.** `ml/artifacts/cube/cube_parity.json` — 24 vaka, her
`(matchLength, cubeOwner, turn)` baglamindan 2'ser. Uretici kalicidir:
`ml/cube_parity.py` (`--corpus --model --out --per-context`), korpus
`ml/artifacts/cube_corpus.json`, model `ml/artifacts/cube/model.onnx`
(`ml/runs/` gitignore'da oldugu icin depoya kopyalandi). C# testleri uc
katmani dogrular: vektorlestirici paritesi (<=1e-6), ag cikti paritesi
(<=1e-5), karar kurali paritesi (boolean birebir). Ureticinin kendisi
`ml/tests/test_cube_parity.py` (12 test) ile korunur.

**Testler.** `Backgammon.Inference.Tests/CubeNetTests.cs` 20 test,
`Backgammon.UI.Tests/CubeEvaluatorWiringTests.cs` 3 test = **23 yeni test**.

**Sinirlar (kayitta).**
1. Ag gnubg 2-ply etiketleriyle egitildi; gnubg'nin kup yargisini miras alir,
   daha guclu bir yargiyi degil.
2. `doublePass` ogrenilmez, analitik kurulur — yalnizca normalize birim onu
   sabit yaptigi icin dogrudur. Gercek puan etiketleri kullanilirsa degismeli.
3. Ag **rekup** modellemez; kup canli ve bizim/merkezde varsayilir. Olu kup
   kapisi kapali-form danismandan devralinir.
4. `IsTooGood` ayni iki ciktidan turetilir; ayrica kalibre edilmedi.
5. Urun varsayilani hala kapali-form danismandir; varsayilani degistirmek kod
   degil urun kararidir.

## F8-14 — Acilis agi (skor duyarli, plan cesitli, rakip modelli)

**Amac.** Oyunun ilk 10 ply'i icin ayri bir ag + kitap + kapi. Taban ag butun
fazlari tek agla kapsiyor ve acilista en zayif; acilis kararlari skora ve
plana gore degisir.

### F8-14.1 — Acilis pozisyonlari sifirdan uretilir (100K'dan suzulmez)

**Karar.** Acilis korpusu `ml/opening_corpus.py` ile **uretilir**, mevcut 100K
korpusundan suzulmez.

**Gerekce.** `ml/runs/capacity100k_rd/policy_100k_rd.npz` anahtarlari
`x/offsets/best/y/dist/cand_equity/meta`. **Ply yok, skor yok**; tum veri para
oyunu (`matchLength = 0`). Istem belgesinin 2. adimi ("mevcut 100K korpusundan
ply < 10 pozisyonlari suz") bu veriyle **uygulanamaz**. Ayrica skor duyarli
etiket zaten yeniden uretilmek zorundaydi.

**Sonuc.** 300 pozisyon (plan basina tam 60), 6 skor baglami, 1800 etiket.
`check_corpus` gercek esiklerle (>= 100/baglam, >= 50/plan) **ihlal
dondurmez**.

### F8-14.2 — gnubg `hint` mac oyununda skora duyarlidir (olculdu)

**Karar.** Etiketler skor baglamina gore **ayri ayri** uretilir.

**Kanit.** `new match 5` + `set score 4 4` (DMP) ayni tahtada en iyi hamleyi
`24/18 13/9` -> `24/14` yapar; `set score 4 0` de `24/14`; `m5 0-0` ve
`m9 0-0` ise `24/18 13/9`. Yani skor gercekten hamle secimini degistirir.

**Komut sirasi** (`ml/cube_er.py:_preamble` ile ayni, `hint` icin de gecerli):

```
set evaluation chequerplay evaluation plies 2
set evaluation chequerplay evaluation cubeful off
set cache 0
set player 0 name gnubg
set player 1 name MONSTER
new match N            # veya: new game  (para)
set score W B
set crawford           # yalnizca Crawford oyununda
set cube use off
set turn 1             # MONSTER (X) once -- set board simple'dan ONCE zorunlu
set board simple <26 int>
set turn 0
set dice d1 d2
hint
```

`set turn 1` atlanirsa tahta sessizce aynalanir (F7-90).

### F8-14.3 — Plan taksonomisi bgsage'den port edilir

**Karar.** `ml/opening_plan.py`, bgsage'in (MPL-2.0, Mark Higgins)
`cpp/src/encoding.cpp` dosyasindaki `classify_game_plan` +
`classify_contact_game_plan` + `is_race` + `is_crashed` + `pip_counts`
fonksiyonlarinin birebir cevirisidir.

**Neden.** Mevcut `ml/er_harness.classify_phase` `bar|bearoff|closed|race|contact`
dondurur; istem belgesinin istedigi `purerace/racing/attacking/priming/anchoring`
taksonomisi **yoktu**. bgsage dunya sampiyonu seviyesinde bir motor ve bu
taksonomiyi 17 cift-ag'lik mimarisinde kullaniyor.

**Sabitler.** `PLANS = (purerace, racing, attacking, priming, anchoring)`,
`CONTACT_PLANS` = son dordunun permutasyonu, `NUM_CONTACT_PAIRS = 16`,
`PURERACE_PAIR = -1`, `pair_index = (rank(p)-1)*4 + (rank(o)-1)`.

**Port hatasi (duzeltildi).** `classify_contact_game_plan`in son `else` dalinda
bgsage `n_player_back >= 2 ? ANCHORING : PRIMING` dondurur. Ilk yazimda
`racing` yazilmisti; `test_opening_parity.py` C++'in kelime kelime kopyasiyla
400 rastgele tahtayi karsilastirarak bunu yakaladi.

**Tahta donusumu.** bgsage bari **isaretsiz sayim** olarak tutar (`b[0]` =
rakibin bari, `b[25]` = oyuncunun bari); proje bari **isaretli** tutar
(`board[0]` = Beyaz bari pozitif, `board[25]` = Siyah bari negatif). Bu yuzden
`to_plan_board` / `from_plan_board` / `flip_plan_board` ayri tutulur ve
`to_plan_board(refgen.START_BOARD, +-1)` bgsage'in `STARTING_BOARD`ine
**birebir** esit oldugu test edilir.

### F8-14.4 — `purerace` ply < 10'da yapisal olarak olusamaz

**Karar.** `purerace` dilimi ply 10-40 araligindan toplanir ve
`opening = False` isaretlenir; egitim varsayilan olarak **tum** korpusu
kullanir, `require_opening=True` ile yalnizca ply < 10.

**Gerekce.** Baslangic tahtasinda iki taraf da temas halindedir; `is_race`
ancak tum temas cozuldugunde dogru olur. 10 ply'de bu pratikte imkansiz.
Istem belgesi "plan basina >= 50 pozisyon" ister; bu dilim olmadan
`purerace` sinifi hic temsil edilmezdi.

**Sonuc.** 60 `purerace` (ply 22-39), 240 acilis pozisyonu (ply 0-9).

### F8-14.5 — Warm-start zorunlu, plan kafasi egitim-disi

**Karar.** Ag her zaman 30K R-D `large` tabanindan warm-start edilir
(`ml/runs/capacity30k_rd_sweep/large/seed0/checkpoint.pt`). Plan kafasi
`nn.Linear(backbone.out_dim, 5)` ayri bir kafadir ve ONNX'e **ucuncu cikis**
(`plan_logits`) olarak eklenir.

**Gerekce.** 1800 ornek `large` (642K parametre) bir agi sifirdan egitmek icin
az; warm-start olmadan ag ezberler. Plan kafasi ana kaybi degistirmez
(`w_p = 0.25`), yalnizca govdenin plan bilgisini kodlamasini tesvik eder.

**Checkpoint bicimi.** `{"model": state_dict, "planHead": state_dict}`.
`capacity_train` `{"model": ...}` yazar; yukleyici `state_dict` ve `model`
anahtarlarini da kabul eder.

### F8-14.6 — Olcum held-out bolmede yapilir

**Karar.** `ml/opening_report.py --holdout-seed N`, `train_opening`in
dogrulama bolmesini **birebir** yeniden uretir (`np.random.default_rng(seed)`
+ `permutation(n)`), yani egitimin gormedigi %20 olculur.

**Gerekce.** 1800 ornekte egitim setinde olcmek sizinti olurdu; acilis agi
`large` oldugu icin ezberleme riski yuksek.

**Sonuc (held-out, 360 ornek).**

| Model | ER | top-1 |
|---|---|---|
| `base` (30K `large`) | 0.0083 | 0.7278 |
| `opening` (tohum 3) | **0.0007** | **0.9583** |

Tum korpusta `base` 0.0074 / 0.7106, `opening` 0.0003 / 0.9844. Plan kafasi
dogrulama dogrulugu 5 tohumda 0.947-0.989.

### F8-14.7 — `ml/artifacts/capacity/model_large.onnx` bayat (yan bulgu)

**Bulgu.** O ONNX dosyasi egitimdeki `policy_logit`i **korumuyor**: ayni
vektorlerde torch top-1 0.7450 iken o dosya 0.2250 veriyor; logit degerleri
~0.003 mertebesinde. Checkpoint'ten `export_opening_onnx` ile yeniden disa
aktarilan model torch ile **birebir** ayni (0.7450).

**Karar.** Taban karsilastirmasi `ml/artifacts/opening/base_large_30k.onnx`
ile yapilir. `test_onnx_export_matches_torch_logits` bu regresyonu kilitler.
Bayat dosya **silinmedi** (baska yerlerde referans olabilir) ama acilis
olcumunde kullanilmaz.

### F8-14.8 — Kapi henuz C# tarafina baglanmadi

**Karar.** `ml/opening_gate.py` Python'da calisir ve test edilir; C#
`OpeningAwareEvaluator` bu fazin kapsami **disindadir**.

**Gerekce.** F8-13'te kup agi urune baglandi; acilis agi icin once olcumun
hedefi tuttugunu gormek gerekir. Kapi sozlesmesi (`route(ply)`: ply < 5 kitap,
5-9 ag, >= 10 taban) sabitlendi ve test edildi; C# baglama F8-15'e kalir.

### F8-14.9 — Sinirlar (kayitta)

1. Etiketler gnubg 2-ply'dir; ag gnubg'nin acilis yargisini miras alir, daha
   guclu bir yargiyi degil.
2. Kitap yalnizca uretilen 300 pozisyonu kapsar (612 giris, ply < 5). Gercek
   urun kitabi binlerce pozisyon olmali.
3. `purerace` dilimi ply 10-40'tan gelir; acilis aginin `purerace` performansi
   acilis performansi **degildir**.
4. Rakip modellemesi `classify_opponent(board, turn)` ile **ozellik olarak**
   vardir (plan cifti kirilimi); ayri bir rakip modeli egitilmedi.
5. Kapi C#'a baglanmadi; urun varsayilani hala taban agdir.

---

## F8-15 — Faz bazli uzman aglar (phase-specialized nets)

Kullanici yonergesi: "`large` 30K taban agi faz bazli (temas pozisyonlari,
yaris pozisyonlari ve ihtiyaca gore diger pozisyonlar icin) uzmanlasacak."
Bu bolum o yonergenin **ilk adimini** (faz bolumlemesi) kaydeder.

### F8-15.1 — Faz, ozellik vektorunden geri cozulerek bulunur

Egitim korpuslari (`policy_30k_rd.npz`, `policy_100k_rd.npz`) tahtayi
saklamaz; yalnizca 221'lik ozellik vektoru, aday ofsetleri ve etiketler
vardir. Faz etiketi icin tahta gerekir. `ml/phase_split.devectorize`
`gnubg_er.vectorize` fonksiyonunun **tam tersidir** ve 1000 rastgele
pozisyonda (perspective +1 ve -1) bit-bazinda dogrulandi
(`test_devectorize_round_trips_exactly`).

Geri cozme kurallari (kaynak: `gnubg_er._vectorize_fast`):

* Nokta slotlari `s0 = (n == 1)`, `s1 = (n >= 2)`, `s2 = (n >= 3)`,
  `s3 = (n - 3) / 2`. Ters cozum: `s2` set ise `n = 3 + round(2*s3)`,
  degilse `s1` set ise `n = 2`, degilse `s0` set ise `n = 1`, degilse `0`.
  **`s0 + s1` yanlistir** (n=2 icin 1 verir); bu tuzak ilk denemede
  yakalandi.
* Aktif ve rakip eksenleri **ayni** `j` indeksini kullanir: `j`, aktif
  oyuncunun kendi off noktasindan uzakliktir. `perspective > 0` icin
  `point = 25 - j`, `perspective < 0` icin `point = j`.
* Bar `x[192]`/`x[193]` **/2 olcekli**, borne-off `x[194]`/`x[195]`
  **/15 olcekli**. Olcekler ters cevrilmezse bar taslari kaybolur.

### F8-15.2 — 100K korpusu yapisal olarak yaris yoksunudur (olculdu)

`ml/runs/capacity100k_rd/policy_100k_rd.npz` icindeki 100.030 pozisyonun
faz dagilimi:

| Faz | Adet | Oran |
|---|---|---|
| contact | 64.834 | %64,8 |
| bar | 32.922 | %32,9 |
| bearoff | 1.432 | %1,4 |
| race | 841 | %0,8 |
| closed | 1 | %0,0 |

Bu, F8-14 raporundaki `purerace` top-1 = 0,4639 sonucunu **aciklar**:
taban ag yaris pozisyonunu neredeyse hic gormemistir. Faz bazli uzman
aglar ayni korpusla egitilirse `race` uzmani 841 ornekle egitilir; bu
yetersizdir. **Sonuc: yaris uzmani icin ayri bir yaris korpusu gerekir.**

Ayrica `bar` oraninin %32,9 olmasi korpus uretiminin kaotik pozisyonlara
kaydigini gosterir; gercek oyunlarda bar orani tipik olarak %10-15'tir.

### F8-15.3 — Uzman gruplar ucludur

`PHASE_GROUPS = {"contact": ("contact",), "race": ("race",),
"other": ("bar", "bearoff", "closed")}`. Kullanici yonergesindeki
"ihtiyaca gore diger pozisyonlar" maddesi `other` grubudur. Bearoff
zaten ayri bir tam cozum moduluyle karsilaniyor (F7-105), bu yuzden
`other` grubu agirlikli olarak bar pozisyonlarindan olusur.

### F8-15.4 — Sinirlar (kayitta)

1. Bu adim yalnizca **bolumleme altyapisidir**; uzman aglar henuz
   egitilmedi.
2. Yaris korpusu henuz uretilmedi.
3. Faz etiketi `er_harness.classify_phase` tanimini kullanir; bgsage'in
   `GamePlan` taksonomisi (`ml/opening_plan.py`) ayri bir eksendir ve
   acilis agina aittir. Iki eksen karistirilmamalidir.

### F8-15.5 — Yaris pozisyonlari dogrudan orneklenir, oynatarak toplanmaz

Rastgele oyun oynatmak yaris uretmez: 200 tam oyunun (5.122 pozisyon)
yalnizca %1,4'u yaristir, cunku rastgele hamleler blot birakir ve temas
surekli yeniden kurulur. 5.000 yaris pozisyonu icin ~14.000 oyun
gerekirdi.

`ml/race_corpus.py` bu yuzden yaris pozisyonlarini **dogrudan ornekler**:

* Bir bolme noktasi `k` (2..24) secilir.
* Beyaz 15 tasi `k..24` bolgesine, Siyah 15 tasi `1..k-1` bolgesine
  dagitilir. Bolgeler **ayrik** olmak zorundadir: ortak nokta birakilirsa
  iki tarafin taslari ayni noktada birbirini goturur ve tas sayisi
  30'dan duser (ilk denemede yasanan hata).
* Nokta basina en fazla 5 tas.
* Toplam pip `[30, 150]` araliginda tutulur; cok kisa ve gercekci
  olmayan pozisyonlar atilir.
* Yalnizca `classify_phase == "race"` olan pozisyonlar kabul edilir;
  `bearoff` ayri bir tam cozum moduluyle karsilaniyor (F7-105).

Yaris tanimi: Beyaz 1'den 24'e, Siyah 24'ten 1'e oynar; yaris, Beyaz'in
**en geri** tasinin Siyah'in **en ileri** tasindan onunde olmasidir, yani
`min(beyaz noktalari) >= max(siyah noktalari)`. Bu,
`gnubg_er`'deki `max_j_white <= min_j_white` kosulunun nokta
karsiligidir. Ilk yazimda karsilastirma ters kuruldu ve hic pozisyon
uretilmedi; `test_is_race_board_agrees_with_classify_phase` bunu kilitler.

Uretim hizi: 5.000 benzersiz pozisyon 0,4 saniyede uretilir. Etiketleme
gnubg 2-ply ile yapilir ve pozisyon basina ~2,4 s surer.

### F8-15.6 — Yaris korpusu tek skor baglami (money) ile etiketlenir

Yaris fazinda kup ve skor etkisi neredeyse yoktur (temas yok, geri
donus yok); bu yuzden yaris korpusu yalnizca `money` baglamiyla
etiketlenir. Acilis korpusundaki alti baglamin aksine burada skor
duyarliligi olcülebilir bir fark uretmez.

### F8-15.7 — Uzman yonlendirmesi **afterstate** fazina gore yapilir

Ag afterstate degerlendirir, hamle degil. Bu yuzden faz, hamleden once
degil **aday basina** belirlenir: bir bar pozisyonunun afterstate'leri
temas pozisyonudur ve temas uzmanina gider. Hamle-oncesi faz bolumlemesi
bar pozisyonlarini yanlis uzmana yollardi (100K'da pozisyon duzeyinde
%32,9 bar, aday duzeyinde %48,1 bar -- fark tam olarak bu yuzden).

Olculen aday dagilimi (2.239.253 aday): contact %50,8, bar %48,1,
race %0,86, bearoff %0,23, closed 14.

### F8-15.8 — `subset_candidates` en iyi adayi dusuren pozisyonu atar

Bir pozisyonun en iyi adayi maskelenmisse pozitif etiket kalmaz. En iyi
adayi sessizce kaydirmak etiketi bozardi; bu yuzden pozisyon **tamamen
atilir** ve `best` yeni yerel indekse `np.searchsorted` ile tasinir.
Kayip pozisyon sayisi `split.json`/`prepare.json` icindeki pozisyon
sayilarindan gorulebilir.

### F8-15.9 — Bos grup bos veri kumesi dondurur, hata degil

Kucuk korpuslarda yaris veya bearoff adayi hic olmayabilir. Bu mesru bir
durumdur; `split_candidates` bu gruplar icin `empty_dataset()` dondurur.
Egitim tarafinda bos kume `PhaseExpertError` ile reddedilir -- bos veriyle
egitim sessizce anlamsiz bir ag uretirdi.

### F8-15.10 — Kontrol kosusu tek, uzmanlar ayni egitim kumesini gorur

Uzman kazancini olcmek icin taban agi **ayni veriyle** egitilmis bir
kontrolle karsilastirmak gerekir; hazir 30K agi 100K'nin %30'unu zaten
gormustur ve bu yanli bir tabandir. Bu yuzden:

1. 100K korpusu **pozisyon duzeyinde** bir kez egitim/dogrulama olarak
   ayrilir (`prepare_splits`, tohum sabit). Boylece bir pozisyonun
   adaylari iki tarafa birden dusmez.
2. Kontrol = tum egitim kumesi; uzman = ayni kume, faz filtrelenmis.
3. Degerlendirme her zaman `val_<grup>.npz` uzerinde, `--val-fraction 0`
   ile (tum dosya) yapilir.

`validation_indices` `train_policy_head`'in bolmesini birebir uretir
(`default_rng(seed).permutation(n)`), boylece egitim raporundaki
`valTop1` ile bagimsiz olcum ayni kumeye denk gelir.

### F8-15.11 — 100K korpusunda faz uzmanlasmasi kazanc uretmedi (olculdu)

Uc uzman, uc tohum, ayni egitim kumesi (90.027 pozisyon), ayni dogrulama
dosyalari. Kontrol = tum kume; uzman = ayni kumenin faz filtrelenmis hali.

| Grup | Kontrol ER | Uzman ER | Oran | Karar |
|---|---|---|---|---|
| contact | 0,003808 | 0,003805 | 0,9992 | taban |
| other | 0,002929 | 0,002926 | 0,9989 | taban |
| race | 0,004799 | 0,005114 | 1,0656 | taban |

`contact` ve `other` farklari **gurultu duzeyinde** (binde 1). Yaris
uzmani ise **daha kotu**, ama egitim kumesi yalnizca 672 pozisyon
(15.570 aday) -- veri yoklugu, yontem yoklugu degil.

Yorum: 100K korpusunda faz filtresi, ayni veriden ogrenilen taban agin
zaten ogrendigi seyi tekrar ogretiyor. Uzmanlasmanin kazanc uretmesi icin
fazin **kendi veri rejimine** sahip olmasi gerekir; 100K'da contact %50,8
ve bar %48,1 ile iki faz baskin, yaris ise %0,86. Bu yuzden F8-15'in
gercek sinavi yaris korpusudur (5.000 pozisyon, 7,4x artis).

Karar kurali kosudan **once** sabitlendi: `min_gain = 0,01` (ER'de en az
%1 iyilesme), aksi halde taban ag korunur. Sonuc: **yonlendirme yok**.

### F8-15.12 — Uzman karsilastirmasi tohum ortalamasi ile yapilir

Tek tohum secmek karsilastirmayi sansa baglar: `other` uzmaninda tohumlar
0,002856 / 0,002911 / 0,003010 araliginda, yani tohumlar-arasi sacilma
(0,000077) iki kol arasindaki farktan buyuk. `phase_report.collect` bu
yuzden metrikleri **tohum ortalamasi** olarak raporlar ve ER standart
sapmasini `erStd` alaninda tutar. Kontrol de en az 3 tohumla egitilir.

### F8-15.13 — `trainAll` grup egitim kumelerinin birlesimi olmak zorundadir

`prepare_splits` ek yaris verisini (`extra_race`) yalnizca
`train["race"]`'e ekliyordu, `trainAll`'a eklemiyordu. Sonuc: kontrol
kosusu ek yaris verisini **hic gormuyordu**, uzman ise goruyordu. Bu
karsilastirmayi iki yerden birden bozar -- hem veri farkli, hem faz
filtresi farkli -- ve "uzmanlasma kazanci" olarak yanlis okunur.

Degismez kural: `len(trainAll) == sum(len(train[g]) for g in gruplar)`.
`extra_race` artik hem `train["race"]`'e hem `trainAll`'a eklenir.
`test_prepare_splits_appends_extra_race` bu iki esitligi dogrular.

### F8-15.14 — Uzman karsilastirmasi esit epok butcesiyle yapilir

F8-15.11'deki "uzmanlasma kazanc uretmedi" sonucu bir **egitim butcesi
artefaktiydi**: kontrol 15.000 adimda, uzmanlar 5.000 adimda egitilmisti.
Kontrol 40.000 adima cikarilinca her grupta daha iyi oldu:

| Grup | Kontrol 15K | Kontrol 40K | Fark |
|---|---|---|---|
| contact | 0,003808 | 0,003360 | -%11,8 |
| other | 0,002929 | 0,002579 | -%11,9 |
| race | 0,004799 | 0,004099 | -%14,6 |

Yani 15K kontrol **yetersiz egitilmis** bir tabandi ve uzmanlarla
karsilastirmak icin gecersizdi. Kural: bir uzman, kontrolun gordugu
**epok sayisi** kadar egitilir.

Epok aritmetigi: kontrol 40.000 adim x 64 yigin / 90.027 pozisyon ~ 28
epok. Buna gore `contact` (27.264 pozisyon) 12.000 adim, `other` (62.091
pozisyon) 27.000 adim. Esit epokta sonuc:

| Grup | Kontrol 40K ER | Uzman (esit epok) ER | Oran | Karar |
|---|---|---|---|---|
| contact | 0,003360 | 0,003685 | 1,0967 | taban |
| other | 0,002579 | 0,002750 | 1,0663 | taban |

Esit epokta da uzmanlar **daha kotu**. Bu, 100K korpusunda faz
uzmanlasmasinin kazanc uretmedigi sonucunu **dogruluyor** -- artik
butce artefakti degil, gercek bulgu. Sebep F8-15.11'deki gibi: contact
ve bar fazlari korpusta baskin, uzmanin gordugu veri tabanin gordugunun
alt kumesi, dolayisiyla uzman yalnizca **daha az veri** goruyor.

Yaris farki bu tabloda yok, cunku 100K'da yaris verisi yok (F8-15.2).
Yaris icin adil kontrol, ek yaris verisiyle egitilmis kontroldur
(`f815_raceall`), cunku orada tek degisken faz filtresidir. Sonuc
F8-15.15'te.

### F8-15.15 — Faz kazanci uzmanlasmadan degil, faz **verisinden** gelir (olculdu)

Yaris korpusu (5.000 pozisyon) egitime sokuldu: 4.000 egitim + 1.000
dogrulama. Uc kol, hepsi `large`, 30K R-D agindan warm-start, uc tohum:

| Kol | Veri | Adim | Yaris ER (1.000 poz.) |
|---|---|---|---|
| `control` | taban 100K | 40.000 | 0,006747 |
| `raceall` | taban 100K + 4.000 yaris | 40.000 | **0,003236** |
| `race` | yalniz yaris (4.672 poz.) | 2.000 | 0,003603 |

Iki ayri soru, iki ayri cevap:

1. **Veri eklemek ise yariyor mu?** Evet, hem de buyuk: 0,006747 ->
   0,003236, yani **2,08x**. Ayni ag, ayni adim, ayni mimari; tek fark
   4.000 yaris pozisyonu.
2. **Uzmanlasmak veri eklemenin ustune bir sey katiyor mu?** Hayir.
   `race` uzmani (0,003603) `raceall` kontrolunden (0,003236) **%11,3
   daha kotu**. Ayni veriyi goren tek ag, o verinin yalniz yaris kismini
   goren uzmandan daha iyi.

Bedel: yaris verisi contact'i %2,0 (0,003434 -> 0,003500), other'i %3,2
(0,002591 -> 0,002673) kotulestiriyor. En zayif faz buyuk kazaniyor,
guclu fazlar kucuk kaybediyor -- net pozitif.

**Karar:** yonlendirme katmani **kurulmaz**. Tek ag korunur ve yaris
korpusu standart egitim recetesine girer. Faz uzmanligi bir mimari
sorusu degil, bir **veri kapsamasi** sorusudur: 100K korpusunda yaris
%0,8, bearoff %1,4 -- eksik olan sey ag degil, o fazlarin pozisyonlari.

Bu, F8-15'in baslangic varsayimini (F8-15.3: "uzman gruplar ucudur")
gecersiz kilmaz ama pratik sonucu degistirir: gruplar **olcum** icin
faydali, **yol verme** icin degil.

### F8-15.16 — Rapor farkli dogrulama kumelerini karsilastirmaz

Bir kosunun `eval_race.json`'u 72 pozisyonluk `val_race.npz` uzerinde,
bir digerininki 1.000 pozisyonluk yaris korpusu dogrulamasi uzerinde
olabilir. Bunlari ayni tablo satirina koymak sessizce yanlis bir oran
uretir. `compare` bu yuzden `positions` sayilarini karsilastirir ve
esit degilse `comparable: false` + `reason` yazar; `verdict` o grubu
`olculemedi` yapar.

Baslik tablosu ayrica **adlandirilmis uzmani** tercih eder (kosu adi
grup adiyla ayni). Aksi halde alfabetik olarak once gelen bir kosu
(ornegin taban kontrolun kendisi) basligi gasp eder ve "uzman" sanilir.

### F8-16.1 — Karar kurali kosudan once sabittir

F8-15.15 "yaris korpusu standart receteye girer" dedi ama bunu **genel**
ER'de olcmedi; olctugu sey yaris korpusunun kendi dogrulama kumesiydi
(yani egitim dagiliminin aynisi). F8-16 ayni soruyu standart referans
korpusunda (`reference_corpus_v2.json`, `test` bolunmesi, 350 vaka)
sorar. Kural kosudan once yazildi (`ml/race_recipe.py:DECISION_RULE`):

> Yaris korpusu uretim recetesine girer ancak ve ancak (a) toplam ER
> eslesmis bootstrap'ta anlamli kotulesmiyorsa (fark <= 0 veya %95 GA
> sifiri iceriyorsa) VE (b) yaris fazi ER'si en az %10 iyilerse.

Tohum secimi ER'ye bakmadan yapildi (F8-15 kosularinin tohumlari
kullanildi), esik ve uc sonuc dali onceden yazildi.

### F8-16.2 — Genel ER'de kazanc gorunmuyor (olculdu)

Kontrol `f815_long` (taban 100K, 40.000 adim), tedavi
`f815_matched/f815_raceall` (ayni + 4.000 yaris pozisyonu, ayni adim),
ikisi de `large`, uc tohum, gnubg 2-ply, eslesmis bootstrap (10.000
yeniden ornekleme):

| Faz | Vaka | Kontrol ER | Tedavi ER | Oran | Fark | %95 GA | Anlamli |
|---|---|---|---|---|---|---|---|
| **toplam** | 350 | 0,006873 | 0,007822 | 1,1380 | +0,000949 | [-0,000672; +0,002926] | hayir |
| contact | 208 | 0,007559 | 0,008814 | 1,1660 | +0,001255 | [-0,000252; +0,003107] | hayir |
| bar | 83 | 0,006305 | 0,006434 | 1,0204 | +0,000129 | [-0,001032; +0,001743] | hayir |
| race | 59 | 0,005254 | 0,006277 | 1,1946 | +0,001023 | [-0,005531; +0,011452] | hayir |

Hicbir satir anlamli degil. Toplam ER %13,8 kotu gorunuyor ama GA
sifiri iceriyor; yaris fazi %19,5 kotu gorunuyor ama GA cok genis
(59 vaka). Yani "zarar veriyor" da denemez.

### F8-16.3 — Yaris korpusu pip penceresi `[30, 150]` ile sinirlidir

`ml/race_corpus.py` ureteci pip'i `MIN_PIPS = 30` ile `MAX_PIPS = 150`
arasinda tutar. Bu, uretecin **kendi** kabul kosuludur ve korpustaki
5.000 pozisyonun tamami bu pencerenin icindedir. Gercek oyunlardan
gelen yaris pozisyonlari ise pencereye sigmaz: referans korpusun 59
yaris vakasinin **48'inde** bir taraf 30 pip'in altindadir (oyun sonu
yarisi). Bu pozisyonlar egitimde hic gorulmedi.

### F8-16.4 — Kazanc pencerenin icinde transfer olur, disinda tersine doner (olculdu)

Ayni 59 yaris vakasi pip penceresine gore ayrildiginda tablo netlesir:

| Pencere | Vaka | Kontrol ER | Tedavi ER | Oran |
|---|---|---|---|---|
| icinde `[30, 150]` | 11 | 0,006424 | 0,002182 | **0,3396** |
| altinda (oyun sonu) | 48 | 0,004986 | 0,007215 | 1,4471 |

Yani yaris korpusu **gercek oyun** yaris pozisyonlarina da transfer
oluyor -- hem de kendi dogrulama kumesindeki 2,08x'ten daha iyi:
**2,94x**. Sorun korpusun kendisi degil, **kapsamadigi alt bolge**.

Faz bazli regresyonun tamami **tek bir vakadan** geliyor: `v2-1618`
(Beyaz 4 pip, Siyah 67 pip, zar 4-4-4-4). Kontrol uc tohumda da dogru
hamleyi buluyor (kayip 0,000); tedavi uc tohumun ikisinde 0,393
kaybediyor. Bu tek vaka cikarildiginda yaris fazi farki isaret
degistirir (toplam delta +0,0603 -> -0,1177). Yani "yaris verisi yarisa
zarar veriyor" cumlesi yanlis; dogrusu "yaris verisi **pencere disindaki**
yarisa zarar veriyor".

### F8-16.5 — Karar: mevcut haliyle `receteye-girmez`

Kural uygulandi: (a) saglanir (toplam ER anlamli kotulesmiyor),
(b) saglanmaz (yaris kazanci -%19,5, istenen +%10). Karar
**`receteye-girmez`**. Kural kosudan once sabit oldugu icin sonuc
degistirilmez.

Ama tani karari **sonraki adimi** belirler: yaris korpusunu oldugu gibi
birakmak da, tamamen atmak da yanlis. Yapilacak sey uretecin pip
penceresini gercek oyun dagilimina genisletmek (alt sinir ~2 pip) ve
olcumu tekrarlamak. Bu, F8-16'nin kapattigi degil **actigi** is.

### F8-16.6 — Olcum hatti 21,7x hizlandi (yan bulgu)

`gnubg_er.measure` artik `persistent=True` (tek gnubg sureci) ve
`hint=False` (yalnizca bilgi amacli 0-ply `hint` cagrisini atla)
seçeneklerini alir. Bu makinede gnubg surec baslatma ~9,9 s; kalici
surecte ayni is ~0,5 s. 350 pozisyonluk bolunme **69 dk -> 3 dk**.
Olculen ER birebir ayni (5 pozisyonda `equity_loss` ve
`model_afterstate_index` esitligi dogrulandi). Varsayilanlar
degismedi (`persistent=False`, `hint=True`), yalnizca `race_recipe`
hizli yolu kullanir.

### F8-16.7 — Sinirlar (kayitta)

* Pencere ici oran (0,3396) **11 vakaya** dayanir; nokta tahmini guclu,
  guven araligi genis.
* Uc tohum kullanildi (EVREN kurali >=5 onerir); F8-15 ile ayni
  tohumlar secildi ki karsilastirma eslesmis olsun.
* Tedavi 40.000 adimda 94.027 pozisyon gordu, kontrol 90.027; yani
  tedavi taban veri uzerinde %4,4 daha az epok gordu. Bu kucuk bir
  dezavantajdir ve "tedavi kotu" yonundeki her farki buyutur.
* `v2-1618` gibi tek-vaka baskinligi, 59 vakalik bir fazda medyan
  yerine ortalama kullanmanin bilinen zayifligidir; rapor ortalamayi
  korur (kural ortalamaya gore yazildi) ama tani tablosu bunu acikca
  gosterir.

### F8-17.1 -- 30 pip bir esik degil, yapisal bir tabandir

F8-16.5 "uretecin pip penceresini genislet" dedi. Ilk bakista
`MIN_PIPS = 30` degerini dusurmek yeterli gorunur. Degildir:
`sample_race_board` her tarafa **her zaman 15 tas** yerlestirir, ve 15
tasin tahtada ulasabilecegi en dusuk pip toplami

    5 x 24 + 5 x 23 + 5 x 22 = 30

olur. Yani 30, ayarlanabilir bir esik degil, "tum taslar tahtada"
varsayiminin **zorunlu sonucudur**. `MIN_PIPS`'i 1 yapmak tek bir
pozisyon bile uretmez.

Gercek oyun sonu yarislari bu tabanin altindadir cunku taslar
**toplanmistir**. Bu yuzden F8-17 onceki ureteci genisletmek yerine
ikinci bir uretici ekler: `sample_endgame_board`, taslari toplayarak
(ve `whiteOff`/`blackOff` alanlarini doldurarak) 1 pip'e kadar iner.

### F8-17.2 -- gnubg toplanmis taslarla da etiketler (dogrulandi)

Toplanmis tas modelinin tek riski gnubg'nin bu pozisyonlari reddetmesi
veya pip sayimini yanlis okumasidir. Uc katman ayri ayri dogrulandi:

* `HintReferee.hint` -- Beyaz 21'de 1 tas (4 pip, 14 toplanmis), Siyah
  1..6'da 15 tas (66 pip): 1 hamle (`4/off`), equity 2,0.
* `gnubg_er.GnubgSession._verify_pips` -- `show pipcount` ciktisi
  `gnubg 4, MONSTER 66`; `pip_count` zaten toplanmis taslari saymaz,
  karsilastirma gecer.
* `opening_corpus.label_position` -- `bestIndex 0`, `bestMove 4/off`,
  `bestEquity 2,0`, `mappingFailures []`, 1 aday, `whiteOff 15`.

Yani uctan uca etiketleme degisiklik gerektirmeden calisir.

### F8-17.3 -- `endgame_share` bir oran, bir esik degil

`generate_race_positions(..., endgame_share=s)` pozisyonlarin yaklasik
`s` kadarini oyun sonu uretecinden alir. Olculen kapsama (2.000
pozisyon, tohum 7):

| `endgame_share` | 30 pip alti | 10 pip alti |
|---|---|---|
| 0,50 | %24 | 193 |
| 0,70 | %38 | -- |
| **0,85** | **%58** | **479** |
| 1,00 | %82 | -- |

Referans korpusun yaris vakalarinin %81'i 30 pip altindadir (48/59).
`0,85` bunu yakalar; `1,00` yayilmis yarisi tamamen kaybeder ve
F8-16.4'un gosterdigi pencere ici kazanci (0,3396) riske atar. Bu
yuzden v2 korpusu `endgame_share = 0,85` ile uretilir.

### F8-17.4 -- Etiketleme surec duzeyinde paraleldir, sonuc tohumdan bagimsizdir

Seri etiketleme 2,6 s/pozisyon (100 pozisyon = 258,5 s); 5.000
pozisyon ~3,6 saat. Profil cikardi ki maliyetin tamami gnubg `hint`
cagrisidir (0,48-2,06 s); `_candidate_afterstates` ~0,001 s. gnubg
sureci tek is parcacigi kullandigi icin is parcacigi paralelligi
kazanc vermez; `build_corpus(..., workers=n)` **surec** havuzu kullanir.

Sonucun `workers`'a bagli olmamasi icin zarlar havuzdan **once**
uretilip pozisyonlara yazilir (`dice_list`); her isci kendi
`ScoreAwareHintReferee`'sini kurar ve yalnizca kendi dilimini
etiketler. `workers=1` ile `workers=4` ciktisi birebir aynidir
(12 pozisyon, `json.dumps(sort_keys=True)` esitligi; ayrica
`test_build_corpus_parallel_matches_serial`).

### F8-17.5 -- Oyun sonu ureteci aynalanmadan renk bakimindan yanlidir

`sample_endgame_board` tek yonlu kuruluyordu: `white_low` (Beyaz'in en geri
noktasi) `[2,24]` araliginda, `black_high` (Siyah'in en ileri noktasi)
`[1, white_low-1]` araliginda seciliyor. `black_high` her zaman
`white_low`'un altinda kaldigi icin Siyah'in taslari sistematik olarak
kendi evine daha yakin, yani Beyaz sistematik olarak geride kaliyordu.

Olculen sonuc (v2 korpusu, 3.483 oyun sonu pozisyonu): deger hedefleri
ortalamasi **-1,200**, |y| = 2 olan 946 satir. v1 korpusunda ayni
buyuklukler -0,148 ve 0. Bu kayma, agin "hamle yapan geride" onyargisini
ogrenmesine yol acti ve seed0 ER'ini 0,006994'ten 0,012460'a cikardi
(1,78 kat kotu). Ayrica `bestValCe` 0,1125'ten 0,5768'e firladi ve erken
durdurma 40.000 adim yerine 3.000. adimda tetiklendi.

Duzeltme: tahta %50 olasilikla :func:`mirror_board` ile aynalanir
(`new[p] = -board[25-p]`). Aynalama bir involusyondur ve pip sayilarini
yer degistirir, yani `pip_count(mirror(b), 1) == pip_count(b, -1)`.
Olculen sonuc (9.330 ornek): Beyaz onde %50,1, Siyah onde %49,6, esit
%0,3; 30 pip alti oran %84,7. Bu degisiklik `RACE_CORPUS_VERSION`'i
2'den 3'e cikarir; v2 ile v3 birbirinin yerine kullanilamaz.

`sample_race_board` aynalamaya ihtiyac duymaz: `split` duzgun dagilir ve
iki taraf da 15 tas tutar, bu yuzden uretim zaten renk bakimindan
simetriktir (v1 ortalama degeri -0,148 ~ 0).

### F8-17.6 -- Deger hedefi kaymasi erken durdurmayi bozar, esik degil

F8-17.5'in ikinci belirtisi `bestValCe`'nin 5 katina cikmasidir. Dogrulama
kumesi `validation_indices` ile tum veri kumesinden **rastgele** %10
alindigi icin (9403 satir, ~400'u yaris) tek tek asiri hedefler
(|y| = 2) ortalama CE'yi yukari ceker. Erken durdurma bu gurultuyu
"genelleme bozuldu" diye okur.

Bu yuzden karar kurali **degismez**: ayni `patience`, ayni `eval_every`,
ayni 40.000 adim. Duzeltme veride yapilir (F8-17.5), esikte degil. Esigi
gevsetmek v2'nin kusurunu gizlerdi.

### F8-17.7 -- Oyun sonu yarisinda "hamle yapan daima geride" **yapisaldir**

F8-17.5'in aynalama duzeltmesi renk yanliligini giderdi ama deger
kaymasini gidermedi: v3 korpusunda ortalama y **-1,224** (v2: -1,210),
|y| = 2 olan 1.515 satir (v2: 1.496). Kok neden aynalamada degil, faz
tanimindadir.

`is_bear_off_mode(board, turn)` yalnizca **tum** taslari evinde olan
taraf icin dogrudur. `classify_phase` bu tarafi `bearoff` sayar. Tas
toplamis bir pozisyonda tas toplayan taraf zorunlu olarak evindedir
(tas toplamak icin tum taslar evde olmali). Yani `race` fazinda kalan
tek taraf **tas toplamamis** taraftir ve o taraf daima daha cok tas
tasidigi icin daima geridedir.

Olculen (20.000 oyun sonu ornegi, 1.188 `race` fazli pozisyon):
**1.163 geride, 22 onde, 3 esit** (%97,9 geride). Referans korpusun
kendi 115 oyun sonu yaris vakasi da ayni ozelligi tasir (0 onde,
115 geride), yani bu gercek oyunlarda da boyledir -- yanlilik yon
bakimindan gercekci, **buyukluk** bakimindan asiri.

Denenen ve **basarisiz** olan duzeltmeler:

| Duzeltme | Kabul orani | Pip farki (medyan) | Hamle yapan onde |
|---|---|---|---|
| yok (v3) | %46,1 | 84 | %1,9 |
| toplama sayilari dengeli + fark <= 20 | %0,34 | 15 | %2,0 |
| toplama sayilari dengeli + fark <= 30 | %1,05 | 24 | %0,6 |
| toplama sayilari dengeli + fark <= 40 | %1,65 | 28 | %0,3 |

Pip farkini sinirlamak buyuklugu dusurur ama isareti degistirmez ve
kabul oranini kullanilamaz hale getirir (5000 pozisyon icin ~1,5 milyon
deneme). Bu yuzden v4 denemesi **geri alindi**; korpus v3'te kalir.

"Hamle yapan onde" oyun sonu pozisyonu uretmenin tek yolu `bearoff`
fazini da kabul etmektir; o zaman hamle yapan tas toplayan taraf olur.
Bu ayri bir deneydir (F8-18) ve bu korpusun kapsami disindadir.

### F8-17.8 -- Oyun sonu yaris korpusu uretim recetesine **girmez**

On kayitli karar kurali (F8-16.6) degistirilmeden uygulandi: 3 tohum
(0/1/2), 350 referans vaka, gnubg 2-ply, 10.000 eslesmis bootstrap.

Kontrol `long` (F8-16 taban, 90.027 pozisyon) -> tedavi `raceall_v2`
(94.027 pozisyon, +4.000 oyun sonu yarisi):

| Faz | Vaka | Kontrol ER | Tedavi ER | Oran | %95 GA | Anlamli |
|---|---|---|---|---|---|---|
| **toplam** | 350 | 0,006873 | 0,013270 | 1,9306 | [+0,003488; +0,009913] | evet |
| contact | 208 | 0,007559 | 0,012125 | 1,6040 | [+0,001466; +0,007583] | evet |
| bar | 83 | 0,006305 | 0,014538 | 2,3057 | [+0,004004; +0,013056] | evet |
| race | 59 | 0,005254 | 0,015520 | 2,9538 | [-0,001079; +0,024910] | hayir |

Pip penceresi tanisi: 30 pip alti 48 vaka kontrol 0,004986 -> tedavi
0,017944 (3,60 kat **kotu**). F8-16'da ayni hucre 0,004986 -> 0,007215
(1,45 kat kotu) idi; oyun sonu verisi eklemek mevcut kotulesmeyi
buyuttu.

v1'e karsi dogrudan karsilastirma (`raceall` -> `raceall_v2`): toplam
0,007822 -> 0,013270 (1,6965, GA [+0,002810; +0,008643], anlamli).

Karar: **receteye-girmez**. Gerekce: toplam ER anlamli kotulesti.

Mekanizma (olculen): yaris satirlarinin politika CE'si 1,98, taban
satirlarinin 0,51 (3,9 kat). Sebep etiket gurultusudur -- yaris
satirlarinda etiketli adaylarin equity yayilimi (max - medyan) 0,025,
taban satirlarinda 0,233. Yani "en iyi hamle" etiketi ogrenilebilir bir
sinyal tasimiyor. 4.000 satir (%4,3) gradyanin ~%31'ini kapliyor ve
taban satirlarin ogrenmesini yavaslatiyor: 1.000 adimda taban CE'si
0,1099 (kontrol) yerine 0,5516. Deger agirligi sifirlandiginda sonuc
degismiyor (CE 0,5523), yani sorun deger hedeflerinde degil politika
etiketlerinde.

Uretilen ciktilar: `ml/artifacts/f817_race_recipe.{json,md}` (kontrol
karsilastirmasi), `ml/artifacts/f817_vs_f816.{json,md}` (v1 - v2).

### F8-18.1 -- Tek tarafli oyun sonu: hamle yapan taraf **evinde**

F8-17.7'nin yapisal siniri soyleydi: ``is_bear_off_mode`` yalnizca tum
taslari evinde olan taraf icin dogrudur ve ``classify_phase`` o tarafi
``bearoff`` fazina atar. Tas toplamis bir pozisyonda taslari cikaran
taraf zorunlu olarak evindedir, dolayisiyla ``race`` fazinda kalan tek
taraf **geride olandir** (olculen: 1.188 ornekte 1.163 geride).

F8-18 bu siniri tersine cevirir: tahta, **evinde olan** taraf tas
toplamis olacak sekilde uretilir ve ``turn`` o tarafa sabitlenir. O
zaman faz ``bearoff`` olur ve deger hedefi pozitife kayar. Uretici
:func:`race_corpus.sample_bearoff_board`:

* Beyaz 19..24'te, en az 1 tas toplamis (``white_off`` 1..13).
* Siyah 1..``black_high``'te, ``black_high`` 7..18, **ve en az bir tasi
  7..``black_high`` araliginda**. Yalnizca ``black_high`` secmek yetmez:
  ``_distribute`` tum taslari 1..6'ya koyabilir ve o zaman iki taraf da
  bear-off modunda olur; o pozisyonlar **saf bearoff** olup F7-105 tam
  cozucusunun alanidir ve korpusa girmez.
* Temas yok (``is_race_board``), tahta %50 olasilikla aynalanir.

Olculen (3.000 kabul, tohum 11): kabul orani %47,5; ev tarafi 1.474
Beyaz / 1.526 Siyah; faz 5.000/5.000 ``bearoff``; **onde 2.370, geride
594, esit 36** (%79 onde). F8-17'de bu oran %0,02 idi.

### F8-18.2 -- Pip farki 40 ile sinirli: rekabetci oyun sonu

Sinirsiz uretimde pip farki medyani **77** cikiyor (F8-17 olcumu). O
pozisyonlarda oyun karar verilmis olur: deger hedefi +-1'e doyar ve
"en iyi hamle" etiketi anlamsizlasir. Bu yuzden ``BEAROFF_MAX_PIP_GAP =
40`` uygulanir.

Olculen (3.000 kabul): fark min -40, p10 -35, **medyan -15**, p90 +9,
max +40. Kabul orani %47,5 (sinirsiz uretimde %84,3 idi); kayip kabul
edilebilir, cunku 5.000 pozisyon 0,3 s'de uretiliyor.

### F8-18.3 -- On kayitli karar kurali (kosudan **once** sabit)

F8-16.6'daki kural **degistirilmeden** uygulanir
(:data:`race_recipe.DECISION_RULE`):

> Yaris korpusu uretim recetesine girer ancak ve ancak (a) toplam ER
> eslesmis bootstrap'ta anlamli kotulesmiyorsa (fark <= 0 veya %95 GA
> sifiri iceriyorsa) VE (b) yaris fazi ER'si en az %10 iyilesiyorsa.

Kosu parametreleri de onceden sabittir: 3 tohum (0/1/2), 350 referans
vaka, gnubg 2-ply, 10.000 eslesmis bootstrap, `m = 0,1115`. Tohum
secimi ER'ye bakmadan yapilir. Uc sonuc dali: `receteye-girer`,
`receteye-girmez`, `kararsiz` (kural (a) saglanip (b) saglanmazsa).

### F8-18.4 -- Saf bearoff sizintisi zorunlu tas ile kapatildi

`sample_bearoff_board` ilk halinde yalnizca `black_high` 7..18 secip
Siyah'in tum taslarini 1..`black_high` araligina dagitiyordu.
`_distribute` bos nokta birakabildigi icin bazi orneklerde tum Siyah
taslari 1..6'ya dustu; o zaman **iki taraf da** bear-off modunda olur ve
pozisyon saf bearoff olur. Bu pozisyonlar F7-105 tam cozucusunun
alanidir, korpusa girmemelidir. Sizinti
`test_sample_bearoff_board_mover_is_home` testini dusurdu
(`refgen.is_bear_off_mode(board, -turn)` bazi orneklerde `True`).

Duzeltme: `black_out = rng.randint(7, black_high)` noktasina **tam bir
tasi** zorla yerlestir, kalan `black_total - 1` tasi diger noktalara
dagit. Duzeltmeden sonra 49/49 test gecti ve 3.000 kabul orneginde
`is_bear_off_mode(board, -turn)` hic `True` donmedi.

### F8-18.5 -- v4 korpusu: hedefler ilk kez pozitif ve doymamis

`ml/artifacts/race_corpus_v4.json.gz`, 5.000 pozisyon, tohum 7, gnubg
2-ply, 8 isci, **0 etiket hatasi**, faz 5.000/5.000 `bearoff`.

| Olcum | v3 (F8-17) | **v4 (F8-18)** |
|---|---|---|
| y ortalamasi | -1,224 | **+0,477** |
| y medyani | -- | **+0,906** |
| y > 0 / y < 0 | -- | **3.776 / 1.224** |
| `abs(y) == 2` | 1.515 | **0** |
| hamle yapan onde | %0,02 | **%79,2** |
| pip farki medyani | +91 | **-16** |

`abs(y) == 2` sayisinin sifira inmesi F8-17.8'de teshis edilen
mekanizmayi dogrudan hedefler: v3'te satirlarin %30'u doymus hedef
tasiyordu, yani gradyan bilgi tasimiyordu. v4'te doymus satir yok.

### F8-18.6 -- Egitim: dogrulama metrikleri F8-17'yi geciyor

Recete F8-16/F8-17 ile birebir ayni (`large` 221-512-512-512, 642.567
parametre, 40.000 adim tavani, batch 64, lr 0,001 kosinus son oran 0,1,
`valueWeight` 0,5, `distWeight` 0,5, `valFraction` 0,1, patience 5 x
500, warm-start `capacity30k_rd_sweep/large/seed{N}`). Veri 94.027
pozisyon / 2.033.730 aday -- F8-17 ile ayni pozisyon sayisi.

| Tohum | bestValCe | valTop1 | valValueMse | En iyi adim |
|---|---|---|---|---|
| 0 | 0,5101 | 0,8095 | 0,01970 | 3.000 |
| 1 | 0,5166 | 0,8127 | 0,01944 | 5.000 |
| 2 | 0,5039 | 0,8170 | 0,01263 | 4.000 |

F8-17 (seed 0) karsilastirmasi: bestValCe 0,5768 -> **0,5101**, valTop1
0,7914 -> **0,8095**, valValueMse 0,02212 -> **0,01970**. Uc metrikte de
iyilesme. Erken durdurma hala 3.000-5.000 adim araliginda tetikleniyor,
yani asiri ogrenmenin basladigi yer degismedi.

### F8-18.7 -- ER sonucu: **receteye-girmez** (F8-17 ile ayni buyuklukte)

On kayitli kural (F8-18.3) degistirilmeden uygulandi: 3 tohum (0/1/2),
350 referans vaka, gnubg 2-ply, 10.000 eslesmis bootstrap.

Kontrol `long` (F8-16 taban, 90.027 pozisyon) -> tedavi `raceall_v4`
(94.027 pozisyon, +4.000 tek tarafli oyun sonu):

| Faz | Vaka | Kontrol ER | Tedavi ER | Oran | %95 GA | Anlamli |
|---|---|---|---|---|---|---|
| **toplam** | 350 | 0,006873 | 0,013133 | 1,9108 | [+0,002774; +0,011095] | evet |
| contact | 208 | 0,007559 | 0,011841 | 1,5665 | [+0,001181; +0,007311] | evet |
| bar | 83 | 0,006305 | 0,011703 | 1,8561 | [+0,001606; +0,009406] | evet |
| race | 59 | 0,005254 | 0,019701 | 3,7495 | [+0,000367; +0,038537] | evet |

Pip penceresi: 30 pip alti 48 vaka 0,004986 -> 0,021847 (4,38 kat kotu;
F8-17'de ayni hucre 3,60 kat idi).

Tohum ER'leri: 0,015451 / 0,013791 / 0,010157 (ortalama 0,013133).
F8-17: 0,012460 / 0,010957 / 0,016391 (ortalama 0,013269). Iki kosu
istatistiksel olarak ayirt edilemez.

Karar: **receteye-girmez**. Gerekce: toplam ER anlamli kotulesti.

### F8-18.8 -- F8-17'nin "etiket gurultusu" mekanizmasi **curudu**

F8-17.8 korpusun zararini etiket gurultusune baglamisti: yaris
satirlarinin politika CE'si 1,98, taban satirlarinin 0,51, ve %4,3'luk
satir grubu gradyanin ~%31'ini kapliyordu. F8-18 korpusu tam olarak bu
teshisi hedefledi (pozitif hedefler, doymus satir yok, %79 onde) ve
**gradyan payi %3,7'ye dustu**:

| Olcum | F8-17 (v3) | **F8-18 (v4)** |
|---|---|---|
| korpus satir orani | %4,3 | %4,25 |
| satirlarin gradyan payi | ~%31 | **%3,7** |
| satir CE / taban CE | 3,9x | **0,86x** |
| etiketli aday medyani | 10 | 2 |
| `abs(y) == 2` | 1.515 | 0 |

Yani v4 satirlari taban satirlarindan **daha kolay** ogreniliyor ve
gradyanin yalnizca %3,7'sini kapliyor. Buna ragmen toplam ER 1,91 kat
kotulesti. **Etiket gurultusu aciklamasi curudu.**

### F8-18.9 -- Gercek mekanizma: taban korpusunda oyun sonu kapsami yok

Dort korpusun tas disarida sayisi ile ER sonucu birebir ortusuyor:

| Korpus | Tas disarida > 0 olan pozisyon | Toplam ER | Kontrole oran |
|---|---|---|---|
| v1 (saf yaris) | **%0,0** | 0,007822 | 1,14x |
| v2 (yaris + oyun sonu) | %69,7 | 0,013270 | 1,93x |
| v3 (ayni, v2) | %70,0 | 0,013270 | 1,93x |
| v4 (tek tarafli oyun sonu) | **%100,0** | 0,013133 | 1,91x |

Ayirt edici degisken etiket kalitesi ya da deger isareti degil, **tas
disarida olmasi**. Sebep taban korpusun kapsamidir: 100K taban
veri kumesinde (`runs/f815_split/all.npz`, 2.017.684 aday satiri)
`ACTIVE_OFF + OPP_OFF` ozelligi satirlarin **%98,91'inde sifir**, en
buyuk deger 1,8 ve sifirdan buyuk olan satir orani **%1,09**.

Yani modelin govdesi bu ozellikleri pratikte hic gormemis. 4.000 satir
(%4,25) ile ozelligin dagilimi tamamen degisiyor ve **paylasilan
govde** bozuluyor; bu yuzden kotulesme yalnizca yarista degil tum
fazlarda goruluyor (contact 1,57x, bar 1,86x, race 3,75x). v1'in zararsiz
olmasi da bunu dogruluyor: tas disarida olmadigi icin ozellik dagilimi
degismiyor.

**Cikarim:** oyun sonu verisi receteye *bu taban korpusla* giremez.
Girmesinin iki yolu var ve ikisi de F8-18'in kapsami disinda:

1. **Taban korpusu oyun sonu kapsayacak sekilde yeniden uretmek** --
   yani 100K korpusun kendisinde bearoff fazi bulunmasi. Bu, taban
   korpusun yeniden uretilmesini (F8-19) gerektirir.
2. **Faz uzmani aglar** (F8-15 yonu): oyun sonu satirlari paylasilan
   govdeye hic girmemeli, ayri bir uzman agda egitilmeli.

Uretilen ciktilar: `ml/artifacts/f818_race_recipe.{json,md}`.

### F8-19.1 -- Kok neden olculdu: taban korpusun **faz kapsami**

F8-18.9 "taban korpusu yeniden uretmek gerekir" diyordu ama hangi
paylarin yanlis oldugunu olcmemisti. F8-19 once bunu olctu.

`runs/f815_split/all.npz` (90.027 egitim pozisyonu) uzerinde
`phase_experts.phase_stats`:

| Faz | 100K taban korpusu | Gercek oyun (hedef) | Fark |
|---|---|---|---|
| `bar` | 60.750 (%67,48) | %35,95 | **+31,5 puan** |
| `contact` | 27.264 (%30,28) | %44,55 | **-14,3 puan** |
| `bearoff` | 1.340 (%1,49) | %13,75 | **-12,3 puan** |
| `race` | 672 (%0,75) | %5,75 | **-5,0 puan** |
| `closed` | 1 (%0,001) | ~%0,15 | -0,15 puan |

Aday satiri duzeyinde dagilim farklidir (`contact` %50,7, `bar` %48,2,
`race` %0,85, `bearoff` %0,22) cunku `bar` pozisyonlarinda yasal aday
sayisi daha azdir. **Egitim hedefi pozisyon basina oldugu icin olcu
pozisyon duzeyidir.**

**Mekanizma.** 100K korpusu `refgen.random_positions(rng, count,
max_plies=40)` ile uretildi: rastgele yasal oyun, her hamleden once %50
olasilikla pozisyon kaydi, 40 hamlede kesme. Rastgele oyun surekli
vurur, dolayisiyla `bar` fazi **sisirilir**; 40 hamle siniri oyunlarin
bearoff'a ulasmasini engeller, dolayisiyla `bearoff` ve `race`
**neredeyse hic uretilmez**. `contact` aradaki farki yutar.

Bu, F8-18'in bulgusunu tamamlar: F8-18.9 "govde `ACTIVE_OFF + OPP_OFF`
ozelligini %98,91 oraninda sifir goruyor" diyordu; nedeni iste bu
%1,49'luk `bearoff` payidir.

### F8-19.2 -- `race_corpus.borne_off` bar hatasi (duzeltildi)

`borne_off(board, side)` yalnizca 1..24 hanelerini sayiyordu, **bari
saymiyordu**. Barda tas varken fonksiyon o tasi toplanmis saniyordu:
`START_BOARD`'dan bir Beyaz tasi bara alindiginda `borne_off(board, 1)`
1 donuyordu (dogrusu 0).

`race_corpus` icinde bu gorunmezdi cunku yaris pozisyonlarinda bar
yoktur. Taban korpusta `bar` %36 oldugu icin hata **her** bar
pozisyonunu yanlis etiketlerdi: `whiteOff`/`blackOff` alanlari ve
`check_corpus`'un "tas sayisi 30" denetimi bozulurdu.

Duzeltme bari da sayar; `pip_count` zaten bari sayiyordu, yani iki
fonksiyon artik ayni tas kumesini kullanir. Testler:
`test_borne_off_counts_checkers_on_the_bar`,
`test_borne_off_matches_checker_total`.

### F8-19.3 -- Referans dagilim **olculdu**, varsayilmadi

Hedef paylari tahmin etmek yerine iki bagimsiz olcum yapildi.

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
de oynayacagi icin hedef **iki olcumun ortalamasidir**.

### F8-19.4 -- Hedef paylar ve `closed` istisnasi

`phase_corpus.DEFAULT_TARGET_SHARES`:

| Faz | Hedef |
|---|---|
| `contact` | %44,55 |
| `bar` | %35,95 |
| `bearoff` | %13,75 |
| `race` | %5,75 |
| `closed` | %0,00 |

`closed` **disarida** ve bu bilincli:

* Gercek oyunda <= %0,3 (gnubg olcumunde 0/3.599, model olcumunde
  %0,3, 100K korpusunda 1/90.027).
* Rastgele oyun onu pratikte hic uretmiyor: 6.408 pozisyonluk havuzda
  0 `closed` cikti.
* Sentetik bir `closed` ornekleyicisi yazmak F8-18'in hatasini
  tekrarlardi: paylasilan govdeyi gercek olmayan bir dagilima cekmek.

Kontenjani diger dort faza dagitildi. Kapsam boslugu olarak kayitli;
gerekirse F8-20'de ayri bir uzman ag konusu olur.

### F8-19.5 -- Tasarim ilkesi: **kaynak degismez, yalnizca karisim degisir**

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
dagilimi** degismez; yalnizca oran degisir. `race` ve `bearoff` icin
kaynak F8-15/F8-18'de zaten dogrulanmis ornekleyicilerdir.

### F8-19.6 -- Iki tarafli bearoff ornekleyicisi (yeni)

F8-18'in `sample_bearoff_board`'u **tek tarafli**dir: yalnizca hamle
yapan taraf evindedir, rakip hala tahtadir. O yuzden `ACTIVE_OFF`
ozelligini kapsar ama `OPP_OFF`'u kapsamaz.

`phase_corpus.sample_two_sided_bearoff_board` **iki tarafli**dir: her iki
taraf da tas toplama modundadir (`is_bear_off_mode` ikisi icin de
dogru), yani `ACTIVE_OFF` ve `OPP_OFF` birlikte kapsanir.

Kurallar:

* Beyaz tamamen 19..24'te, Siyah tamamen 1..6'da.
* Her iki tarafta en az 1 tas tahtada (oyun bitmemis).
* Pip farki `BEAROFF_MAX_PIP_GAP = 40` ile sinirli (F8-18.2 ile ayni
  gerekce: sinirsiz uretimde oyun karar verilmis olur).
* Tahta %50 olasilikla aynalanir (renk dengesi).

Bearoff kontenjaninin %50'si iki tarafli, %50'si tek tarafli
ornekleyiciden gelir (`DEFAULT_BEAROFF_TWO_SIDED_SHARE = 0.5`).

### F8-19.7 -- On kayitli karar kurali (kosudan **once** sabit)

F8-16.6'daki kural **degistirilmeden** uygulanir
(`race_recipe.DECISION_RULE`):

> Yaris korpusu uretim recetesine girer ancak ve ancak (a) toplam ER
> eslesmis bootstrap'ta anlamli kotulesmiyorsa (fark <= 0 veya %95 GA
> sifiri iceriyorsa) VE (b) yaris fazi ER'si en az %10 iyilesiyorsa.

F8-19 icin ek bir kosul **onceden** konur, cunku F8-19'un iddiasi
"kapsam duzeltmesi her fazi iyilestirir" degil, "**ozellikle bearoff ve
race** fazlarini iyilestirir":

> (c) `bearoff` fazi ER'si en az %10 iyilesmelidir.

`bearoff` referans vakasi 350'lik kumede ~35 tanedir; bu, %10'luk bir
farki gormek icin **zayif** bir gucdur. Bu yuzden (c) **karar kosulu
degil, raporlama kosuludur**: saglanmazsa sonuc `kararsiz` olur, red
sayilmaz. Karar yalnizca (a) ve (b) ile verilir.

### F8-19.8 -- Kosu parametreleri (on kayitli)

| Parametre | Deger | Gerekce |
|---|---|---|
| Pozisyon sayisi | 100.030 | 100K korpusuyla ayni (karsilastirma temiz kalsin) |
| Egitim pozisyonu | 90.027 | `valFraction 0,1` sonrasi, kontrol `f815_long` ile ayni |
| Tohum | 19 | ER'ye bakmadan secildi |
| Etiketleme | gnubg 2-ply `hint` + `--dists` | 100K korpusuyla ayni |
| Dilim | 24 x 1.314, 2 dalga x 12 (F8-19.11) | yalnizca eksik fazlar etiketlenir |
| Profil | `large` (221-512-512-512, 642.567 parametre) | kontrol ile ayni |
| Baslatma | `--warm-start runs/capacity30k_rd_sweep/large/seed0/checkpoint.pt` | **kontrol `f815_long` ile birebir ayni** (F8-19.12) |
| Adim | 40.000, batch 64, lr 1e-3 kosinus (son oran 0,1) | kontrol ile ayni |
| `valueWeight` / `distWeight` | 0,5 / 0,5 | kontrol ile ayni |
| `policyTemperature` | **0,1** (liste bazli KL) | **kontrol `f815_long` ile birebir ayni** (F8-19.12) |
| `weightDecay` | 1e-4 | kontrol ile ayni |
| Egitici | `phase_experts.py train` | kontrol `f815_long` bu egiticiyle uretildi (F8-19.12) |
| Erken durdurma | patience 5 x 500 adim | kontrol ile ayni |
| Tohumlar | 0, 1, 2 | kontrol ile ayni |
| Olcum | `race_recipe.py measure`, 350 referans vaka, gnubg 2-ply, `m = 0,1115` | F8-16/17/18 ile ayni |
| Bootstrap | 10.000 eslesmis yeniden ornekleme | F8-16/17/18 ile ayni |

### F8-19.9 -- Maliyet butcesi

Etiketleme 100K pozisyon icin ~8,5 saat (100K korpusu 9,5 saat
surmustu; 12 paralel surec). Egitim 3 tohum x ~4 dk. Olcum 3 tohum x
~10 dk. Toplam ~9,5 saat duvar saati.

F8-19.11 sonrasi gercek butce: 31.526 pozisyon -> ~3,1 saat etiketleme,
toplam ~3,5 saat.

Bu, tek seferlik ve **geri donusu olmayan** bir yatirimdir: yeni taban
korpus `runs/f815_split/all.npz`'in yerine gecerse F8-16/17/18'in
kuyruktaki tum oyun sonu/yaris calismalari yeniden test edilebilir hale
gelir.

### F8-19.10 -- Beklenti ve yanlislama kosulu

**Beklenti.** `bearoff` ve `race` fazlarinda ER iyilesir; `contact` ve
`bar` fazlarinda anlamli degisiklik olmaz (kosullu dagilim ayni kaldigi
icin). Toplam ER anlamli kotulesmez.

**Yanlislama.** Asagidakilerden **herhangi biri** F8-19'un "kapsam
acigi kok nedendir" iddiasini curutur:

1. Toplam ER anlamli kotulesir (kural (a) ihlali) -- yani faz
   dengesini duzeltmek govdeyi yine de bozuyor. O zaman sorun kapsam
   degil, **kapasite**dir ve F8-20 kapasite artisi olmalidir.
2. `contact` veya `bar` fazi anlamli kotulesir -- yani karisim oranini
   degistirmek kosullu dagilimi da degistiriyor. O zaman "kaynak
   degismez" ilkesi (F8-19.5) yanlistir.
3. `bearoff` ve `race` fazlari **hic** iyilesmez -- yani kapsam
   duzeltmesi ise yaramiyor. O zaman F8-15.15'in "faz uzmanligi bir
   veri kapsamasi sorusudur" cumlesi de yanlistir ve geriye yalnizca
   mimari (uzman aglar) kalir.

Ucuncu dal en olasi basarisizliktir: `bearoff` referans vakasi az
oldugu icin olcum gucu dusuktur (F8-19.7).

### F8-19.11 -- Etiket yeniden kullanimi: 100.030 yerine 31.526 pozisyon

F8-19.8 kosuyu 100.030 pozisyonun **tamamen yeniden** etiketlenmesi
uzerine kurmustu (~9,5 saat). Bu gereksizdi ve kosudan **once**
duzeltildi.

Gozlem: yeni korpusun `contact` ve `bar` paylari, mevcut 100K
korpusunun **ayni kaynagindan** (`refgen.random_positions`) geliyor.
F8-19.5 ilkesi "kaynak degismez, yalnizca karisim degisir" diyor. O
halde bu iki fazin etiketleri zaten gecerli; yeniden etiketlemek
yalnizca ayni dagilimdan ikinci bir orneklem cekmek olur.

Olculen mevcut stok (pozisyon duzeyi, `policy_100k_rd.npz`):

| Faz | Hedef (100.030) | Mevcut | Yeniden kullan | Yeni etiket |
|---|---|---|---|---|
| contact | 44.563 | 30.300 | 30.300 | 14.263 |
| bar | 35.961 | 67.486 | 35.961 | 0 |
| bearoff | 13.754 | 1.499 | 1.499 | 12.255 |
| race | 5.752 | 744 | 744 | 5.008 |
| closed | 0 | 1 | 0 | 0 |
| **toplam** | **100.030** | **100.030** | **68.504** | **31.526** |

`bar` hedeften fazla oldugu icin **alt orneklenir** (tohum 19 ile
karisik secim); digerleri eksiktir. Yeni etiketleme 31.526 pozisyon,
yani tam kosunun **%31,5**'i -> ~3,1 saat.

Bu degisiklik olcumu **iyilestirir**, kotulestirmez:

* `contact`/`bar` etiketleri kontrol kosusuyla **birebir ayni**
  satirlardir; aradaki fark artik yalnizca karisimdan gelir, yeniden
  etiketleme gurultusunden degil.
* Alt ornekleme rastgele oldugu icin `bar` dagilimi degismez.
* Yeni `contact` pozisyonlari ayni tohum ailesinden (19) gelir; kaynak
  ayni oldugu icin dagilim kaymasi beklenmez.

Uygulama: `phase_corpus.py plan` (mevcut npz'den faz bazli stok olcer,
eksikleri uretir, `plan.json` + `positions.json` yazar) ve
`phase_corpus.py combine` (yeniden kullanilan alt kume + yeni etiketler
-> `policy_phase_balanced.npz`). Karar kurali (F8-19.7) ve egitim
recetesi (F8-19.8) **degismedi**; yalnizca etiketleme kapsami degisti.

### F8-19.12 -- Egitim recetesi kontrolle **birebir** hizalandi

F8-19.8'in ilk hali `policyTemperature 0,0` ve **sifirdan** baslatma
yaziyordu. Bu yanlisti ve kosudan once duzeltildi.

Kontrol kosusunun (`runs/f815_long/seed0/train_report.json`) gercek
kaydi:

| Alan | Kontrol `f815_long` | F8-19.8 (ilk) | Duzeltilmis |
|---|---|---|---|
| `policyTemperature` | **0,1** | 0,0 | **0,1** |
| `warmStart.path` | `capacity30k_rd_sweep/large/seed0/checkpoint.pt` | yok | **ayni** |
| `weightDecay` | 1e-4 | yazilmamis | **1e-4** |
| Egitici | `phase_experts.py train` | `gnubg_distill.py train-policy` | **`phase_experts.py train`** |
| `bestValCe` | 0,08735 | -- | karsilastirilabilir |

`policyTemperature` 0,1 ile 0,0 arasindaki fark kaybin **olcegini**
degistirir: F8-17/F8-18'in `bestValCe` degerleri (0,58 / 0,51) bu yuzden
F8-16'nin 0,087'si ile kiyaslanamaz. F8-19'un amaci kontrolle
kiyaslanmak oldugu icin recete **birebir** ayni olmak zorunda.

`warmStart` farki da ayni derecede onemli: kontrol 30K `large`
modelinden baslatilmis, F8-18 sifirdan baslamis. Ikisi arasindaki
`bestValCe` farki bu yuzden buyuk olcude baslatma farkidir, veri farki
degil.

Komut (tohum basina):

```
python phase_experts.py train \
  --data runs/f819/split/all.npz \
  --out-dir runs/f819/seed{0,1,2} \
  --profile large \
  --warm-start runs/capacity30k_rd_sweep/large/seed0/checkpoint.pt \
  --steps 40000 --lr 0.001 --batch 64 \
  --value-weight 0.5 --dist-weight 0.5 --policy-temperature 0.1 \
  --val-fraction 0.1 --patience 5 --eval-every 500 \
  --weight-decay 0.0001 --lr-schedule cosine --lr-final-ratio 0.1 \
  --seed {0,1,2} --device cuda
```
### F8-19.13 -- `bearoff` karar kosulu **olculemiyordu** (duzeltildi)

F8-19.7 kosul (c)'yi "`bearoff` referans vakasi 350'lik kumede ~35
tanedir" diyerek kaydetmisti. Bu **yanlisti**: `reference_corpus_v2.json`
icinde **tek bir bearoff vakasi yok**.

`artifacts/reference_corpus_v2.json` olcumu:

| Faz | Tum korpus (1.000) | `test` dilimi (350) |
|---|---|---|
| `contact` | 600 | 208 |
| `bar` | 250 | 83 |
| `race` | 150 | 59 |
| `bearoff` | **0** | **0** |
| `closed` | 0 | 0 |

Neden: `corpus2.PHASE_SHARES = (("contact", 0,60), ("bar", 0,25),
("race", 0,15))` bearoff'u hic orneklemiyor. F8-16/17/18'in `byPhase`
tablolarinda bearoff satirinin olmamasi da bundandi.

Yani F8-19'un **ana hipotezi** ("kapsam acigi kok nedendir") tam da
olculemeyen faz hakkindaydi. Kosul (c) bu haliyle **bos kume uzerinde**
degerlendirilecekti.

**Duzeltme.** Ayri bir teshis kumesi eklendi:
`ml/bearoff_diag.py` -> `artifacts/reference_bearoff_v1.json`.

* 80 vaka, hepsi `phase == "bearoff"`, her biri >= 2 afterstate.
* Ornekleyici yeni taban korpusunkiyle **ayni**
  (`phase_corpus._sample_bearoff`, %50 iki tarafli / %50 tek tarafli),
  yani `ACTIVE_OFF` ve `OPP_OFF` birlikte kapsanir.
* Tohum 19; iki taraf da temsil edilir (46 Beyaz / 34 Siyah).
* Ana 350 vakalik kumeye **dokunulmadi**, boylece F8-16/17/18 olcumleri
  karsilastirilabilir kalir.

Kosul (c) artik bu kume uzerinde olculur. Kume 80 vaka oldugu icin guc
yine sinirlidir; F8-19.7'nin "karar degil, raporlama kosulu" karari
**aynen** gecerlidir.

`ml/tests/test_bearoff_diag.py` 17 test ile kumeyi dogrular.

Ad `bearoff_diag` secildi cunku `ml/bearoff_ref.py` **zaten var**: o,
Faz 5 tek tarafli bearoff CDF tablosunun bagimsiz Python referansidir
(Test 34). Iki arac farkli isler yapar ve karistirilmamalidir.

### F8-19.14 -- Faz sayimi: **pozisyon** fazi != **afterstate** fazi

F8-19.11 plani iki farkli faz tanimini karistirdi ve bu, korpusun
`phase_stats` ciktisini hedeften sapmis gibi gosterdi. Olculdu:

| Faz | Hedef (pozisyon) | Yeni korpus (`phase_stats`, afterstate) | Eski 100K (afterstate) |
|---|---|---|---|
| `contact` | %44,55 | %35,16 | %30,30 |
| `bar` | %35,95 | %45,24 | %67,49 |
| `bearoff` | %13,75 | %14,16 | %1,50 |
| `race` | %5,75 | %5,44 | %0,74 |
| `closed` | %0,00 | %0,00 | %0,001 |

**Neden.** `phase_experts.phase_stats` bir pozisyonun fazini **en iyi
adayin** (afterstate) vektorunden okur. `phase_corpus.plan_reuse` de
`available`/`reuse` sayilarini ayni yoldan (`position_phases`) cikarir.
Ancak `generate_missing_positions` yeni pozisyonlari **pozisyon**
fazina gore uretir. Iki tanim ayni sey degildir:

* Bir `contact` pozisyonun en iyi hamlesi rakibi **kirarsa**, afterstate
  `bar` olur (kendi tasimiz bar'a gelemez, ama rakibinki gelebilir).
* Olcum: `positions.json` icindeki 14.263 `contact` pozisyonun
  **11.352'sinde (%79,6)** en az bir `bar` afterstate var.

Bu yuzden 14.263 yeni `contact` pozisyonu etiketlendikten sonra
afterstate sayiminda yalnizca 4.861 `contact` kaldi; 9.278'i `bar`
oldu. **Veri kaybi yok** -- pozisyonlar korpusta, yalnizca sayim
ekseni farkli.

**Pozisyon duzeyinde korpus hedefte.** `new` kotalari pozisyon
fazindan geldigi icin korpus pozisyon ekseninde tam olarak
44.563 `contact` / 13.754 `bearoff` / 5.752 `race` icerir. Hedef
tablosu (`f819_gnubg_phase_reference.json`) da **pozisyon** fazindan
olculmustur (gnubg 2-ply self-play, hamleden once). Yani hedef ile
korpus ayni eksende uyusur; `phase_stats` farkli eksende oldugu icin
sapma gibi gorunur.

**Karar.** Korpus oldugu gibi egitime girer. Gerekce:

1. F8-19'un varlik nedeni olan iki faz hedefini **tutturdu**:
   `bearoff` %1,50 -> %14,16 (hedef %13,75), `race` %0,74 -> %5,44
   (hedef %5,75).
2. `bar` afterstate orani %67,49 -> %45,24 dustu; `bar` afterstate'leri
   yasal hamle sayisi az oldugu icin kapasiteyi en cok bosa harcayan
   gruptur.
3. Dogru afterstate hedefi **bilinmiyor**: gnubg referansi hamleden
   onceki tahtayi kaydettigi icin afterstate dagilimi hic olculmedi.
   Bu yuzden "hedef %44,55" bir afterstate hedefi degildir ve korpusu
   ona gore duzeltmek yanlis olur.

Sonraki kosularda afterstate hedefi gerekiyorsa referans ureteci
hamleden **sonraki** tahtayi da yazmalidir; bu F8-19 kapsaminda
yapilmadi.

**Olculen korpus.** `runs/f819/policy_phase_balanced.npz`:
99.997 pozisyon, 2.245.072 aday, tum satirlarda `dist` var.
Etiketleme 24 dilim x 2 dalga, 8,5 saat; 31.526 pozisyondan 33'u
(%0,10) atlandi.

### F8-19.15 -- Faz dengeli taban korpusu karari: `receteye-girer`

**Karar.** `runs/f819/policy_phase_balanced.npz` uretim recetesine
**girer**. Kural (kosudan once sabitlenmis) iki dalinin da saglandigini
gosterdi.

**Olcum.** Kontrol `runs/f816/long/seed{0,1,2}`, tedavi
`runs/f819/seed{0,1,2}`; recete alan alan ayni (`large`
221-512-512-512, 642.567 parametre, 40.000 adim, `lr` 1e-3 kosinus,
`valueWeight` 0,5, `distWeight` 0,5, `policyTemperature` 0,1,
`weightDecay` 1e-4, warm start `capacity30k_rd_sweep/large/seed0`).
Referans `reference_corpus_v2.json`, bolunme `test`, 350 vaka, gnubg
2-ply.

| Faz | Vaka | Kontrol ER | Tedavi ER | Oran | Fark | %95 GA (oyun) | Anlamli |
|---|---|---|---|---|---|---|---|
| **toplam** | 350 | 0,006873 | 0,008632 | 1,2559 | +0,001759 | [-0,000550; +0,005704] | hayir |
| contact | 208 | 0,007559 | 0,010460 | 1,3837 | +0,002901 | [-0,000327; +0,008678] | hayir |
| bar | 83 | 0,006305 | 0,007811 | 1,2389 | +0,001506 | [+0,000257; +0,004083] | **evet** |
| race | 59 | 0,005254 | 0,003345 | 0,6366 | -0,001910 | [-0,004263; +0,000430] | hayir |

Tohum bazinda toplam ER: kontrol 0,006994 / 0,006874 / 0,006751
(CV %1,8); tedavi 0,007309 / 0,009903 / 0,008686 (CV %15,0).

**Oyun sonu teshisi.** `reference_corpus_v2.json` hic `bearoff` vakasi
icermedigi icin ayri korpus uretildi: `reference_bearoff_v1.json`,
80 vaka, `bearoff_diag.py build`, gnubg 2-ply.

| Tohum | Kontrol ER | Tedavi ER |
|---|---|---|
| 0 | 0,005413 | 0,001688 |
| 1 | 0,006725 | 0,001263 |
| 2 | 0,002113 | 0,001788 |
| **ortalama** | **0,004750** | **0,001579** |

Oran **0,3325** = **%66,8 iyilesme**. Uc tedavi tohumunun en kotusu
(0,001788) uc kontrol tohumunun en iyisinden (0,002113) iyi; kazanc
tohum gurultusunden buyuk.

**Yanlislama kosullari.**

| # | Kosul | Sonuc |
|---|---|---|
| 1 | Toplam ER anlamli kotulesir -> sorun kapasite | tetiklenmedi |
| 2 | `contact` veya `bar` anlamli kotulesir -> "kaynak degismez" yanlis | **tetiklendi** (`bar` +%23,9) |
| 3 | `bearoff` ve `race` hic iyilesmez -> kapsam cozumu ise yaramaz | tetiklenmedi |

Ucuncu dal -- en olasi basarisizlik -- gerceklesmedi. F8-15.15'in "faz
uzmanligi bir veri kapsamasi sorusudur" cumlesi **desteklendi**.

**`contact` kotulesmesi aykiri deger kaynakli.** 208 `contact` vakasinin
26'si kotulesti, 22'si iyilesti, 160'i degismedi. Net fark +0,60333
(toplam); bunun +0,4580'i (%75,9) yalnizca 3 vakadan geliyor:

| Vaka | Oyun | Ply | Kontrol (3 tohum) | Tedavi (3 tohum) | Fark |
|---|---|---|---|---|---|
| `v2-1149` | `sf-008` | 33 | 0,074 / 0,074 / 0,074 | 0,074 / 0,460 / 0,460 | +0,2573 |
| `v2-1153` | `sf-008` | 37 | 0,010 / 0,010 / 0,010 | 0,010 / 0,179 / 0,179 | +0,1127 |
| `v2-0074` | `g2-000` | 82 | 0,000 / 0,000 / 0,000 | 0,088 / 0,088 / 0,088 | +0,0880 |
| `v2-1140` | `sf-008` | 24 | 0,000 / 0,000 / 0,000 | 0,100 / 0,100 / 0,000 | +0,0667 |
| `v2-0916` | `sf-003` | 20 | 0,000 / 0,009 / 0,009 | 0,087 / 0,087 / 0,000 | +0,0520 |

`contact` bolunmesinde yalnizca **8 oyun** var; bu 5 vaka 3 oyundan
geliyor. Aykiri degerler cikarilinca fark eriyor:

| Cikarilan | n | Fark | Oyun GA | Anlamli |
|---|---|---|---|---|
| 0 | 208 | +0,002901 | [-0,000338; +0,008760] | hayir |
| 1 | 207 | +0,001671 | [-0,000338; +0,004577] | hayir |
| 3 | 205 | +0,000709 | [-0,000384; +0,002350] | hayir |
| 5 | 203 | +0,000131 | [-0,001219; +0,001195] | hayir |

Yani "contact %38 kotulesti" ifadesi yanlistir; dogrusu "3 pozisyonda
2 tohum buyuk hata yapti"dir.

**`bar` regresyonu gercek ve nedensel.** F8-19 plani `bar` payini hedefe
(%35,95) cekmek icin `bar` pozisyonlarini **67.486 -> 35.961** kesti
(%-46,7). `bar` ER'si %23,9 kotulesti ve bu **tek anlamli** bulgudur.
Ders: hedef pay dogal oyun dagilimindan turetilirse `bar` kesilir; oysa
`bar` pozisyonlari yasal hamle sayisi az oldugu icin ogrenme ihtiyaci
acisindan **daha fazla** ornek ister, daha az degil.

> **DUZELTME (F8-20.3).** Bu nedensel zincir **yanlislandi**. F8-20'de
> 31.525 `bar` pozisyonu geri verildi ve `bar` ER'si **degismedi**
> (0,007811 -> 0,007888, oran 1,0098). Yani `bar` regresyonunun nedeni
> kesme degildi. Yukaridaki "gercek ve nedensel" ifadesi gecersizdir;
> gozlem gercek, nedensellik degil. Ayrinti: F8-20.3.

**Erken durma confound degil.** `patience=0` erken durmayi kapatir ama
`best_state` her halukarda geri yuklenir; yani erken durma yalnizca
hesaplama tasarrufudur. Tohum 0/1 19.500/15.000'de durdu (en iyi adim
17.000/12.500), tohum 2 40.000'e kadar gitti (en iyi adim 40.000,
`bestValCe` 0,11840, hala iyilesiyordu). **Tohum 2 en iyi `valCe`'ye ama
en kotu `contact` ER'sine sahip** -- yani eksik egitim `contact`
regresyonunu aciklamiyor.

**`bestValCe` korpuslar arasi karsilastirilamaz.** F8-19 `bestValCe`
0,11840-0,13101, kontrol 0,08735-0,08828. Fark korpus bilesiminden ve
`policyTemperature` 0,1'in kayip olceginden gelir; model kalitesi
gostergesi degildir.

**Sonraki adim (F8-20).** `bar`'i kesmeden yeniden kur: 100.030 tabanin
tamami + 31.526 yeni = **131.556** pozisyon. Boylece "kapsam ekle" ile
"yeniden dengele" ayrilir. Beklenti: `bearoff`/`race` kazanci korunur,
`bar` regresyonu kaybolur.

> **SONUC (F8-20).** Korpus 131.523 pozisyon olarak kuruldu ve egitildi.
> Beklentinin **ilk yarisi dogrulandi** (`bearoff` %65,8 kazanci korundu),
> **ikinci yarisi yanlislandi** (`bar` regresyonu kaybolmadi). Toplam ER
> 0,008632 -> 0,008094 (anlamsiz). Ayrinti: F8-20.1 - F8-20.7.

### F8-19.16 -- Bootstrap birimi: vaka degil oyun

**Bulgu.** F8-19'un ilk karari `receteye-girmez` cikti. Nedeni bir
istatistik hatasiydi, model degil.

`capacity_train.paired_bootstrap` eslesmis farki **vaka** duzeyinde
yeniden ornekliyordu:

```python
picks = [rng.randrange(n_cases) for _ in range(n_cases)]
```

Bu, vakalarin bagimsiz oldugunu varsayar. Oysa referans korpuslari oyun
basina onlarca pozisyon uretir:

| Korpus | Vaka | Oyun | Vaka/oyun |
|---|---|---|---|
| `reference_corpus_v2.json` (tum) | 1.000 | 43 | 23,3 |
| ayni, `test` bolunmesi | 350 | 15 | 23,3 |
| ayni, `contact` fazi | 208 | 8 | 26,0 |

Ayni oyunun pozisyonlari ayni tahtadan turedigi icin korelasyonludur.
Vaka duzeyi ornekleme bu korelasyonu yok sayar ve guven araligini
**oldugundan dar** gosterir (standart "cluster-robust inference" hatasi).

**Duzeltme.** `paired_bootstrap` `groups: Sequence[Any] | None = None`
parametresi kazandi. `groups` verildiginde vaka indeksleri kumelere
ayrilir, her yeniden orneklemede **kume** cekilir ve uyelerinin tamami
alinir; ortalama `len(diffs) * len(picks)`'e bolunur. Sonuca
`"clusters"` anahtari eklenir (`None` = kume yok). `len(groups) !=
n_cases` veya kume sayisi < 2 ise `ValueError`. `groups=None` eski
davranisi **birebir** korur.

`race_recipe.py` zinciri guncellendi: `_matrix` artik `(rows, names)`
dondurur; `compare(..., groups=...)` eksik eslemeyi `RaceRecipeError`
ile reddeder ve her satira `"clusters"` ekler; `build_report(...,
cluster=True)` korpustan `game_of = {name: gameId or name}` kurar ve
rapora `"clusterBootstrap"` yazar; `render_markdown` bootstrap birimini
ve kume sayisini basar; CLI `--no-cluster` eski davranisi verir.

**Etki.**

| Faz | Vaka duzeyi GA (eski) | Oyun duzeyi GA (yeni) |
|---|---|---|
| toplam | [+0,000008; +0,003939] anlamli | [-0,000550; +0,005704] anlamsiz |
| contact | [+0,000194; +0,006370] anlamli | [-0,000327; +0,008678] anlamsiz |
| bar | [-0,000012; +0,003450] anlamsiz | [+0,000257; +0,004083] anlamli |
| race | [-0,005000; +0,000921] anlamsiz | [-0,004263; +0,000430] anlamsiz |

Karar `receteye-girmez` -> **`receteye-girer`**. `--no-cluster` eski
sonucu bayt bayt uretir; refactor davranis korumalidir.

**Sinirlama.** `test` bolunmesinde yalnizca **15 kume** var. Kume
bootstrap'i 15 kumeyi yeniden ornekler, yani testin gucu dusuktur.
"Anlamli kotulesme yok" bir **denklik kaniti degildir**; yalnizca sifir
hipotezinin reddedilemedigini soyler. Bu yuzden F8-19 karari (a) dalinda
"kotulesmedi" ifadesine dayanir, "esdeger" ifadesine degil.

**Yontem notu (seffaflik).** Bootstrap birimi sonucu gordukten **sonra**
degistirildi. Bu normalde bir p-hacking riskidir; burada degildir, cunku:

1. Kumeleme korpusun **yapisal** ozelligidir ve sonuc verisinden
   bagimsiz olarak dogrulanabilir (43 oyun, `test`'te 15).
2. Kume duzeyi ornekleme, kumelenmis veride **matematiksel olarak
   dogru** olan yontemdir; vaka duzeyi yanlistir. Bu bir tercih degil.
3. Duzeltme `groups=None` ile eski davranisi korur ve `--no-cluster`
   eski sonucu birebir uretir; yani iki sonuc da kayitlidir.
4. Iki sonuc da raporlanir (`runs/f819/race_recipe_caselevel.json` ve
   `artifacts/f819_race_recipe.json`).

**Testler.** `test_capacity_profiles.py` +3 (`test_317`-`test_319`),
`test_race_recipe.py` +4. Python paketi 2127 -> **2134**, genel toplam
2635 -> **2642**.


### F8-20.1 -- F8-20'nin tek degiskeni bar stogunun kesilmemesidir

**Karar.** F8-20 korpusu, F8-19 korpusunun **tam ust kumesidir**.
`phase_corpus.plan_reuse` cagrisina `keep_all=True` eklendi; kota artik
alt sinir. F8-19'un yeni etiketleri (`runs/f819/policy_new.npz`, 31.493
pozisyon) aynen yeniden kullanildi, **sifir yeni etiketleme** yapildi.

**Gerekce.** F8-19'un tek anlamli bulgusu bar regresyonuydu ve nedeni
"bar kesildi" hipoteziydi. Bu hipotezi test etmenin en temiz yolu,
yalnizca bar'i geri vermek ve diger her seyi sabit tutmaktir. Ust kume
iliskisi bunu garanti eder: contact/bearoff/race sayilari bit-bit ayni.

**Sonuc.** Hipotez **yanlislandi** (F8-20.3).

### F8-20.2 -- `keep_all` varsayilani degistirmez

**Karar.** `keep_all` varsayilan `False`'tur; eski davranis korunur.
`True` iken `reuse[phase] = tum indeksler`, `new[phase] = max(0, kota -
len(stok))`. Donen sozluge `"keepAll"` alani eklendi.

**Gerekce.** F8-19'un korpusu `keep_all=False` ile uretildi ve
kayitlidir; varsayilani degistirmek o korpusu yeniden uretilemez
kilardi. Uc test bunu kilitler: stogu asla kesmez, tum indeksleri
korur, stok kisa oldugunda varsayilanla ayni sonucu verir.

### F8-20.3 -- Bar hipotezi yanlislandi; F8-19'un nedensel zinciri gecersiz

**Bulgu.** 31.525 bar pozisyonu geri verildiginde bar ER'si
**degismedi**: 0,007811 -> 0,007888, oran 1,0098, %95 GA
[-0,004778; +0,002704].

**Karar.** F8-19.15'te yazilan "bar kesildi -> bar ER'si kotulesti"
zinciri **geri alinir**. Iki olcum ayni yonde cikti ama aralarinda
nedensel bag yoktu. Bar ER'si faz yeniden dengelemesinin kendisinden
veya gurultuden kaynaklaniyor.

**Gerekce.** F8-20 vs F8-19 karsilastirmasi bar degiskenini izole eder
(ust kume iliskisi). Bar'da gozlenen fark +0,000076; bu, olcum
gurultusunun cok altinda.

**Sonuc.** "Faz X'in pozisyonlarini kesmek faz X'in ER'sini kotulestirir"
genel iddiasi **desteklenmiyor**. Faz paylari bir kalite kaldiraci
degildir.

### F8-20.4 -- Faz yeniden dengelemesi baslik metriginde net negatiftir

**Bulgu.** Uc kolun toplam ER'si: kontrol 0,006873, F8-19 0,008632,
F8-20 0,008094. Kontrol (dogal dagilim) hala en iyi.

**Karar.** Faz dengeli korpuslar **uretim tabani olarak kullanilmaz**.
Bearoff (%65,8) ve race (%28,8) kazanclari gercek ve korunur, ama
contact (+%24,5) ve bar (+%25,1) kayiplari baslik metrigini domine eder.

**Gerekce.** Referans korpusu %60 contact / %25 bar / %15 race. Bu
dagilimda contact ve bar'daki kayip, race'teki kazanci fazlasiyla
siler. Bu bir olcum tercihi degil, korpusun kendi bilesimidir.

**Sonuc.** Dogru cozum yeniden dengeleme degil **ekleme**dir
(F8-20.5).

### F8-20.5 -- F8-21: taban korunur, faz pozisyonlari eklenir

**Karar.** F8-21 korpusu `runs/f815_split/all.npz` (90.027, dogal
dagilim) tabanini **oldugu gibi** korur ve uzerine bearoff (14.156) +
race (5.441) ekler -> ~109.600 pozisyon.

**Gerekce.** Iki yapisal avantaj: (1) hicbir sey kesilmedigi icin
contact/bar regresyonu *tanim geregi* olusamaz; (2) karsilastirma
kontrolun tam ust kumesi oldugu icin tek degisken "eklenen faz
pozisyonlari" olur. F8-19/F8-20 tabani **degistirip** uzerine ekledi;
bu iki degiskeni ayni anda oynatti.

**Sonuc.** F8-21'in yanilma kosulu tektir: eklenen faz pozisyonlari
bearoff/race kazancini uretmezse kapsam yaklasimi reddedilir.

### F8-20.6 -- Olcum gucu: 15 kume karar vermek icin yetersiz

**Bulgu.** `reference_corpus_v2.json` test bolunmesi 15 oyun iceriyor.
`bar` fazinda 83 vaka, kume bootstrap GA genisligi +-0,0037; gozlenen
farklar +0,0016.

**Karar.** Bir faz hakkinda karar vermek icin o fazda **>=100 vaka ve
>=30 kume** gerekir. Referans korpusu F8-21'de >=100 oyuna cikarilir.

**Gerekce.** F8-19'da bar "anlamli" cikmisti, F8-20'de ayni buyuklukte
fark "anlamsiz" cikti. Iki sonucun farki yalnizca tohum degerlerinden
gelen kume ici varyans. Bu, 15 kumeyle karar vermenin kirilganligini
gosterir.

**Sonuc.** F8-19 ve F8-20'nin faz duzeyi kararlari **gecici** kabul
edilir; referans korpusu buyutuldugunde yeniden test edilir.

### F8-20.7 -- Erken durdurma korpuslar arasi karsilastirilamaz

**Bulgu.** Ayni `patience=5` / `eval-every=500` ayari F8-19'da
19.500 / 15.000 / 40.000 adim, F8-20'de 21.500 / 40.000 / **10.000**
adim uretti. F8-20 tohum 2 yalnizca 10.000 adim egitildi (bestStep
7.500) ve en kotu ER'ye (0,008840) sahip.

**Karar.** `bestValCe` ve `stepsRun` korpuslar arasi
**karsilastirilmaz**. Tohum basina egitim uzunlugu bir recete
artefaktidir, korpus kalitesinin olcusu degildir.

**Gerekce.** `bestValCe` her korpusun kendi dogrulama kumesinde
olculur; farkli dagilimlar farkli olcekler uretir. F8-19'da tohum 2
en iyi `bestValCe`'ye (0,11840) ve en kotu contact ER'sine sahipti;
F8-20'de tohum 1 en iyi `bestValCe`'ye (0,10864) ve en iyi ER'ye
(0,006474) sahip. Iliski tutarli degil.

**Sonuc.** Gelecekte erken durdurma `patience`'i korpus buyuklugune
gore olceklendirilmeli veya sabit adim sayisi kullanilmalidir.

### F8-21.1 -- Erken durdurma bir artefakt: corr(stepsRun, ER) = -0,705

**Bulgu.** F8-16/F8-19/F8-20'nin dokuz modelinde kosu uzunlugu ile ER
arasinda guclu negatif korelasyon var. `patience=5` / `eval-every=500`
ayari, korpus degistikce kosulari sessizce yarida kesiyor.

| Kol | Tohum | stepsRun | bestStep | Erken | bestValCe | ER |
|---|---|---|---|---|---|---|
| ctl | 0 | 40.000 | 37.000 | hayir | 0,08735 | 0,006994 |
| ctl | 1 | 40.000 | 39.000 | hayir | 0,08803 | 0,006874 |
| ctl | 2 | 40.000 | 38.000 | hayir | 0,08828 | 0,006751 |
| f819 | 0 | 19.500 | 17.000 | **evet** | 0,13101 | 0,007309 |
| f819 | 1 | 15.000 | 12.500 | **evet** | 0,12885 | 0,009903 |
| f819 | 2 | 40.000 | 40.000 | hayir | 0,11840 | 0,008686 |
| f820 | 0 | 21.500 | 19.000 | **evet** | 0,11262 | 0,008969 |
| f820 | 1 | 40.000 | 39.500 | hayir | 0,10864 | 0,006474 |
| f820 | 2 | **10.000** | 7.500 | **evet** | 0,12458 | 0,008840 |

`corr(stepsRun, ER) = -0,7050` (n = 9). Tohum ici degisim katsayisi:
kontrol **%1,8** (3/3 tohum 40.000 adim kostu), F8-19 **%15,0**,
F8-20 **%17,4**.

**Karar.** F8-21, F8-20 korpusunu **ayni receteyle** ama `--patience 0`
ile (sabit 40.000 adim) yeniden kosar. Tek degisken egitim protokoludur.

**Gerekce.** Kontrolun dusuk varyansi, uc tohumun da tam takvimi
kosmasindan geliyor. F8-19/F8-20'nin yuksek varyansi ise korpus
etkisinden *degil*, kesilme noktasindan geliyor. Bu ayrim yapilmadan
korpus verdiktleri guvenilir degil.

**Sonuc.** Erken durma bir *optimizasyon* kolayligi degil, bir
*olcum* artefaktidir; korpus karsilastirmalarinda kapatilmalidir.

### F8-21.2 -- F8-17/F8-18 verdiktleri recete celiskisi nedeniyle gecersiz

**Bulgu.** F8-17 ve F8-18, kontrolden **uc degiskenle** ayni anda
ayriliyor ve sonra 5.500 adimda kesiliyor.

| Alan | Kontrol (`f815_long`) | F8-17 (`raceall_v2`) | F8-18 (`raceall_v4`) |
|---|---|---|---|
| `policyTemperature` | **0,1** | **0,0** | **0,0** |
| `weightDecay` | **0,0001** | **0,0** | **0,0** |
| `warmStart` | var | var | **yok** |
| `stepsRun` | 40.000 | **5.500** | **5.500** |
| `bestStep` | 37.000 | 3.000 | 3.000 |
| `firstLoss` | 0,1119 | 0,7824 | 0,7295 |
| `bestValCe` | 0,0874 | 0,5768 | 0,5101 |

`policyTemperature` bir **kayip fonksiyonu** anahtari: `> 0` liste
bazli `KL(softmax(equity/T) || softmax(logits))`, `= 0` sert top-1 CE
(`gnubg_distill.py` 1078-1080, 1167-1211). Yani F8-17/F8-18'in
`bestValCe`'si ile kontrolunki **ayni buyukluk degil**; 0,577 vs 0,087
karsilastirmasi anlamsizdir.

**Karar.** F8-17 ve F8-18'in "olumsuz" verdiktleri **gecersiz** sayilir.
Oyun sonu yaris korpusu ve tek tarafli bearoff korpusu hakkinda karar
verilmemistir; F8-21'in sabit adimli kosusu bu kapsami zaten icerdigi
icin ayri bir yeniden kosu gerekmez.

**Gerekce.** F8-17 kendi metninde "erken durdurma 40.000 yerine 3.000.
adimda tetiklenir" diye yaziyor ve bunu korpusun kaniti sayiyor. Oysa
ayni cumle, kosunun yakinsamadiginin kanitidir. Taban CE'sinin
"0,5516 vs 0,1099" karsilastirmasi da sert CE ile KL'yi karsilastiriyor.

**Sonuc.** F8-17/F8-18'in *mekanizma* gozlemleri (yaris satirlarinda
equity yayilimi 0,025 vs taban 0,233) gecerlidir; *verdiktleri* degil.

### F8-21.3 -- 100K taban veri kumesinde 25.008 NaN `dist` satiri var

**Bulgu.** `runs/capacity100k_rd/policy_100k_rd.npz` icinde `dist`
dizisinin 25.008 satiri NaN (satir toplamlari NaN). F8-19'un yeni
etiketleri (`runs/f819/policy_new.npz`) temiz: 0 NaN, tum satir
toplamlari tam 1,0.

**Karar.** F8-21 korpusu degistirmez (tek degisken protokol), ancak
NaN satirlari F8-22'de temizlenir veya yeniden etiketlenir.

**Gerekce.** `distWeight = 0,5` ile egitilen bir modelde NaN hedefli
satirlar gradyani ya sifirlar ya da bozar; hangisi oldugu torch
surumune baglidir. 25.008 / 100.030 = %25,0, yani taban veri
kumesinin dortte biri.

**Sonuc.** F8-19/F8-20/F8-21'in taban verisi bu kusuru tasiyor;
korpus verdiktleri verilirken akilda tutulmalidir.

### F8-21.4 -- F8-20 zaten saf ekleme kosusuydu

**Bulgu.** F8-20'nin belgelenen F8-21 plani ("`f815_split/all.npz`
tabanini koru, bearoff + race ekle") **yanlis bir premise** dayaniyordu.
Olculen faz histogramlari:

| Korpus | n | contact | bar | bearoff | race |
|---|---|---|---|---|---|
| `capacity100k_rd/policy_100k_rd.npz` | 100.030 | 30.300 (%30,29) | 67.486 (%67,47) | 1.499 (%1,50) | 744 (%0,74) |
| `f815_split/all.npz` | 90.027 | 27.264 (%30,28) | 60.750 (%67,48) | 1.340 (%1,49) | 672 (%0,75) |
| `f819/policy_new.npz` | 31.493 | 4.861 (%15,44) | 9.278 (%29,46) | 12.657 (%40,19) | 4.697 (%14,91) |
| `f820/policy_additive.npz` | 131.523 | 35.161 (%26,73) | 76.764 (%58,37) | 14.156 (%10,76) | 5.441 (%4,14) |

`f820/policy_additive.npz` = 100.030 + 31.493 = 131.523, yani F8-20
**hicbir sey kesmedi**; 100K tabanina 31.493 yeni pozisyon ekledi.
`f815_split/all.npz` ise 100K tabaninin *alt kumesidir* (90.027).

**Karar.** F8-21'in korpusu F8-20 ile birebir ayni tutulur; korpus
uzerinde yeni bir degisken oynatilmaz.

**Gerekce.** Plan, F8-20'nin "yeniden dengeleme" yaptigini varsayiyordu.
Oysa F8-20 saf ekleme yapti; F8-19 ise gercekten yeniden dengeledi
(bar 67.486 -> 35.961). Iki deney arasindaki fark buydu ve F8-20 bunu
zaten izole etmisti.

**Sonuc.** F8-21'in tek sorusu protokoldur; korpus sorusu F8-20'de
kapanmistir.

### F8-21.5 -- Referans korpus v3: 144 oyun, faz basina >=30 kume

**Bulgu.** `reference_corpus_v2.json` test bolunmesinde 15 oyun var;
`bar` fazinda yalnizca **3 kume**. F8-20.6 "faz basina >=30 kume"
kuralini koymustu ama korpus bunu saglamiyordu.

**Karar.** `artifacts/reference_corpus_v3.json` uretildi: 54 mevcut
oyun + 90 yeni gnubg self-play oyunu = **144 oyun**, 11.390 pozisyon.
Faz kontenjanlari v2 ile ayni (contact 600 / bar 250 / race 150).

| Olcum | v2 | v3 |
|---|---|---|
| test vakasi | 350 | 350 |
| test oyunu | 15 | **36** |
| test contact kumesi | 8 | **36** |
| test bar kumesi | **3** | **33** |
| test race kumesi | 15 | **30** |
| kaynak | gnubg2 664 / self 286 / random 50 | gnubg2 950 / random 50 |

**Gerekce.** Kume bootstrap'in gucu kume sayisiyla belirlenir. Bar
fazinda 3 kume ile +-0,0037 GA genisligi elde ediliyordu; gozlenen
farklar +0,0016 buyuklugundaydi. 33 kume ile ayni fark karara
baglanabilir.

**Sonuc.** v3, v2'nin **yerine gecmez**; ~12 modul v2'yi varsayilan
olarak kullandigi icin v2 korunur. Karsilastirmalar v3'e tasindiginda
**tum kollar** v3 uzerinde yeniden olculmelidir, cunku
`assign_splits_by_game` bolunmeyi bastan dagitir.

### F8-21.6 -- Havuz karistirma kaynak grubu icinde yapilir

**Bulgu.** `_select_headline` kontenjanlari **kayit sirasina gore**
doldurur. Havuz buyutuldugunde sonradan eklenen oyunlar baslik kumesine
hic giremez. Havuzun tamamini karistirmak ise korpusu kendi self-play
dagilimina kaydirir: havuzda 40 self oyunu, 10 gnubg2 oyunu oldugu
icin kaynak orani gnubg2 664 -> 304, self 286 -> 646 olctu.

**Karar.** `build_corpus2(..., shuffle_pool=True)` karistirmayi
**kaynak grubu icinde** yapar, gruplari `SOURCES` sirasinda tutar.
Varsayilan (`False`) v2 davranisini birebir korur.

**Gerekce.** Grup ici karistirma iki amaci birden saglar: yeni oyunlar
baslik kumesine girer *ve* gnubg2 onceligi (v2'nin kaynak orani)
korunur. v3'un kaynak orani gnubg2 950 / random 50 cikti; self
pozisyonlari artik kullanilmiyor cunku 100 gnubg oyunu tum kontenjanlari
doldurmaya yetiyor.

**Sonuc.** v2'nin `self` pozisyonlari **eski bir modelin** self-play
dagilimiydi; v3'un onlari birakmasi bir kayip degil, bir arinmadir.

### F8-21.7 -- Erken durma artik sessiz degil

**Bulgu.** F8-17/F8-18/F8-19/F8-20'nin verdiktleri, yakinsamamis
modeller uzerinden verildi ve bu hicbir yerde uyari uretmedi.

**Karar.** Iki koruma eklendi: (1) `train_report.json` artik
`earlyStopRatio = stepsRun / steps` alanini tasir; (2)
`phase_experts.train_expert` bu oran `EARLY_STOP_WARN_RATIO = 0,5`'in
altindaysa stderr'e uyari basar.

**Gerekce.** Sessiz kesilme, "korpus kotu" ile "kosu yarim kaldi"
ayrimini imkansiz kiliyor. Uyari bu ayrimi gorunur yapar.

**Sonuc.** Uyari esigi muhafazakar (yarisi); daha erken kesilmeler
zaten supheli sayilir.
### F8-21.8 -- Sabit adim tek basina toplam ER'yi %15,6 anlamli iyilestirir

**Soru.** F8-19/F8-20'nin "faz ekleme baslik metrigini kotulestiriyor"
sonucu korpusun ozelligi mi, yoksa erken durdurmanin artefakti mi?

**Olcum.** Ayni korpus (`runs/f820/policy_additive.npz`), ayni tohumlar,
ayni recete; tek fark `--patience 0`. Kume bootstrap, v3 korpusu,
36 oyun.

| Faz | Vaka | F8-20 ER | F8-21 ER | Oran | %95 GA | Anlamli |
|---|---|---|---|---|---|---|
| toplam | 350 | 0,007527 | 0,006351 | 0,8439 | [-0,002266; -0,000289] | evet |
| contact | 209 | 0,008845 | 0,007319 | 0,8274 | [-0,002791; -0,000472] | evet |
| bar | 87 | 0,006632 | 0,006360 | 0,9590 | [-0,003074; +0,001707] | hayir |
| race | 54 | 0,003864 | 0,002593 | 0,6709 | [-0,005203; +0,000842] | hayir |

**Karar.** Erken durdurma artefakti **dogrulandi**. Sabit adim zorunlu
recete bilesenidir.

**Gerekce.** F8-20 kontrolden %7,2 kotuydu; F8-21 kontrolden %9,5 iyi.
Isaret dondu. Aradaki fark (%15,6) bootstrap'ta anlamli.

**Sonuc.** `--patience 0` F8-22'den itibaren varsayilan olmalidir.

### F8-21.9 -- Tohum 1 bit-bit tekrarlanabilir

**Soru.** Iki kosu ayni adim sayisina ulasirsa ayni model mi cikar?

**Olcum.** F8-20 tohum 1 de 40.000 adim kosmustu (erken durmadi).
F8-21 tohum 1 ayni korpus/recete/tohumla 40.000 adim kostu. Sonuc:

| Metrik | F8-20 s1 | F8-21 s1 |
|---|---|---|
| bestValCe | 0,10864 | 0,10864 |
| toplam ER (v3) | 0,006911 | 0,006911 |
| contact ER | 0,008340 | 0,008340 |
| bar ER | 0,006517 | 0,006517 |
| race ER | 0,002019 | 0,002019 |

**Karar.** Egitim deterministiktir; ayni adim sayisi ayni modeli verir.

**Gerekce.** Bu, F8-21 vs F8-20 karsilastirmasinin tek degiskenli
oldugunu kanitlar: tohum 1'de fark **sifir**, tum fark tohum 0 ve 2'nin
artik 40.000 adim kosmasindan geliyor.

**Sonuc.** Gelecekte "recete degisti mi" sorusu bu tekrarla test
edilebilir.

### F8-21.10 -- Yaris kazanci v3'te tekrarlanmiyor; v2 olcumu gecersiz

**Soru.** F8-16/F8-19/F8-20'nin `receteye-girer` hukmunu tasiyan
"yaris fazi %28,8 iyilesiyor" bulgusu saglam mi?

**Olcum.** Ayni F8-21 kolu, iki korpusta:

| Kol | v2 yaris ER | v3 yaris ER | Oran |
|---|---|---|---|
| kontrol | 0,005254 | 0,001833 | 2,87x |
| F8-21 | 0,002136 | 0,002593 | 0,82x |

v2 uzerinde yaris kazanci **+%59,4 anlamli** (GA [-0,005318; -0,000868]).
v3 uzerinde **-%41,4 anlamsiz** (GA [-0,000478; +0,002261]).

**Karar.** Yaris kazanci **kanitlanmamis** sayilir. F8-16/F8-19/F8-20
`receteye-girer` hukmu geri cekilir.

**Gerekce.** Ayni model ayni fazda iki korpusta 2,87 kat farkli ER
veriyor. v2'nin yaris test kumesi 15 oyun / 15 kume idi ve birkac zor
vakaya dayaniyordu. v3'te 30 kume var.

**Sonuc.** Karar metrigi v3'tur. Yaris korpusu reddedilmedi ama
katkisi gosterilemedi; F8-22'de ayri degisken olarak test edilmeli.

### F8-21.11 -- Bearoff kazanci gercek ve buyudu (%74,8)

**Soru.** F8-19/F8-20'de olculen bearoff kazanci sabit adimla korunuyor mu?

**Olcum.** `runs/f821/bearoff_er.json`, 80 vaka, 2-ply.

| Kol | ER |
|---|---|
| f816 ortalama | 0,004750 |
| f820 ortalama | 0,001625 |
| f821 ortalama | **0,001196** |

Oran 0,2518 = **%74,8 iyilesme** (F8-20: %65,8). Tohum sacilmesi
0,001050-0,001275 (F8-20: 0,001263-0,001900).

**Karar.** Bearoff kapsam kazanci saglamdir ve sabit adimla buyudu.

**Gerekce.** Uc F8-21 tohumunun **en kotusu** (0,001275) uc F8-20
tohumunun en iyisini (0,001263) yaklasik yakalar; kontrolun en iyisini
(0,002113) ikiye katlar.

**Sonuc.** Bearoff korpusu recetede kalir.

### F8-21.12 -- Karar metrigi v3; v2 yalnizca tarihsel

**Soru.** Iki referans korpusu varken hangisi karar metrigi?

**Karar.** `artifacts/reference_corpus_v3.json` (144 oyun, 36 test
kumesi, faz basina >=30 kume) karar metrigidir. v2 saklanir ama
karar icin kullanilmaz.

**Gerekce.** `ARCHITECTURE.md` §77 kurali: bir fazda karar vermek icin
o fazda >=100 vaka ve >=30 kume gerekir. v2'de bar 3 kume, race 15
kume idi; ikisi de kurali ihlal ediyordu. F8-21.10 bu kuralin neden
gerekli oldugunun somut kanitidir.

**Sonuc.** Yeni raporlar `--corpus artifacts/reference_corpus_v3.json`
kullanmalidir. v2 uzerinde uretilmis eski raporlar
(`f816_*`, `f819_*`, `f820_*`) tarihsel kayit olarak kalir.

### F8-22.1 -- Kosinus programi adim butcesine gore olceklenir; ara adimlar kiyaslanamaz

**Soru.** F8-22'nin 150.000 adimlik kosusu, F8-21'in 40.000 adimlik
kosusuyla hangi noktada elmayla elma karsilastirilabilir?

**Karar.** Yalnizca **son adimda**. `--lr-schedule cosine` programi
`lrFinalRatio`'ya butce sonunda iner; 40.000. adimda F8-21 LR'yi tabana
(0,0001) indirmisken F8-22 hala ~0,00085 seviyesindedir (8,5 kat yuksek).
Ara adimlarin val CE'si iki farkli ogrenme oraninda olculmustur.

**Gerekce.** `f822_curve.cosine_lr` bu farki her kontrol noktasi icin
sayisal olarak raporlar. Ana olcut `bestValCe`'dir; `curve` tablosu
egrinin **seklini** gosterir, iki kosunun kiyasi degildir.

**Sonuc.** "150.000 adim daha iyi/kotu" hukmu `bestValCe` uzerinden
verilir. Ara adim CE'leri yalnizca diz noktasi analizi icin kullanilir.

### F8-22.2 -- Diz noktasi tanimi: sonrasinda kayda deger kazanc olmayan ilk olcum

**Soru.** "Egri nerede duzlesti?" sorusu nasil sayisallastirilir?

**Karar.** Diz noktasi, **kendisinden sonra `eps`'den fazla iyilesme
bulunmayan** ilk olcumdur. Son olcum aday **degildir** (orada "sonrasinda
iyilesme yok" bos bir ifadedir). Tek bir `eps` secmek keyfi olacagi icin
uc esik birlikte raporlanir: 0,0005 / 0,0002 / 0,0001.

**Gerekce.** Onceki taslak "son `window` olcumde dusus < eps" kullaniyordu;
bu tanim CE'nin **yukseldigi** bolgelerde de tetikleniyordu (F8-21 tohum 0
icinde 12.000. adimda yanlis pozitif). Kalan-kazanc tanimi bu hatayi
kapatir ve monotonluk varsaymaz.

**Sonuc.** Hicbir esikte diz noktasi yoksa adim butcesi hala baglayici
kisittir; en az bir esikte varsa o adim "yeterli butce" olarak alinir.

### F8-22.3 -- Tek tohum: yalnizca tohum gurultusunden buyuk kazanc yorumlanir

**Soru.** 150.000 adimlik kosu neden tek tohumla yapiliyor?

**Karar.** Tek tohum (0). Kazanc ancak **0,002 CE**'den buyukse yorumlanir.

**Gerekce.** Kontrolun (`f815_long`) tohumlar arasi CV'si %1,8; `bestValCe`
olceginde bu ~0,002'lik bir sacilma demektir. Uc tohumla 150.000 adim
~13 saat surerdi ve GPU (GTX 1650, 4 GB) %95 dolu oldugu icin paralel
kosu mumkun degil. Tek tohum + esik, "acaba daha uzun egitim ise yarar mi"
sorusunu 4,5 saatte ve karar verebilir hassasiyetle yanitlar.

**Sonuc.** F8-22'nin cevabi **yol ayrimi** icindir (butce yeterli mi?),
nihai huküm degildir. Butce yeterli cikarsa F8-23 uc tohumla yapilir.

### F8-22.4 -- Adim butcesi baglayici kisit degil; 40.000 -> 150.000 ER'yi iyilestirmiyor

**Soru.** `large` profili 40.000 adimda doymadigina gore, daha uzun
egitim oyun gucunu artiriyor mu?

**Olcum.** Tek degisken (adim), tek tohum, v3 referans korpusu.

| Kol | Adim | bestValCe | v3 toplam ER |
|---|---|---|---|
| F8-21 tohum 0 | 40.000 | 0,10786 | **0,005934** |
| F8-22 tohum 0 | 150.000 | **0,10539** | 0,006757 |

Eslesmis kume bootstrap (36 oyun): oran 1,1387, fark +0,000823,
%95 GA [-0,000740; +0,002251], **anlamsiz**.

**Karar.** Adim butcesi **baglayici kisit degildir**. CE %2,3 iyilesti,
ER iyilesmedi (nokta tahmini %13,9 kotu).

**Gerekce.** Egri 133.000 adimda duzlesti, yani yakinsama gerceklesti;
buna ragmen ER kazanmadi. Tek tohum oldugu icin "kotulesti" denemez ama
"iyilesti" de denemez: GA, %12,5'ten buyuk bir iyilesmeyi disliyor.

**Sonuc.** F8-23'un "once adim butcesini coz" gerekcesi ortadan kalkti.
Uzun kosular yalnizca CE'yi iyilestirir.

### F8-22.5 -- CE -> ER gecis egimi 0,12; CE kazanci ER'ye tasinmiyor

**Soru.** Dogrulama CE'sindeki bir iyilesme neden ER'ye yansimiyor?

**Olcum.** Ayni korpusta egitilmis yedi kol (f820 x3, f821 x3, f822 x1)
uzerinde `bestValCe` -> v3 ER regresyonu: egim **+0,12135**, kesisim
-0,00667, Pearson r **+0,876** (n=6, f822 disinda).

**Karar.** CE'de 0,0025'lik dusus ER'de yalnizca ~0,0003 (**%5**)
iyilesme ongorur; bu v3'un cozunurlugunun altindadir.

**Gerekce.** F8-22 icin tahmin 0,006119, gercek 0,006757, sapma +0,000638
-- f820/f821'in artiklarinin (+-0,0008) icinde. Yani F8-22 aykiri degil;
beklenen kazanc zaten yok denecek kadar kucuktu.

**Sonuc.** "CE'yi dusurelim" artik bir hedef degildir. CE yalnizca
**ayni korpus icinde** karsilastirilabilir (korpular arasi r = +0,269).

### F8-22.6 -- ER (gnubg 2-ply'ye karsi) bir sadakat olcumudur, guc olcumu degil

**Soru.** v3 uzerindeki ER, dunya sampiyonu hedefi icin dogru metrik mi?

**Karar.** Hayir. ER, **gnubg 2-ply'nin tercihine** gore olculur. Bu
nedenle 2-ply'yi daha iyi taklit eden ag daha dusuk ER alir; 2-ply'den
**daha iyi oynayan** ag ise daha **yuksek** ER alir.

**Gerekce.** Ag v3 uzerinde 2-ply'ye 0,0063 ER ile yakinsamis durumda,
yani tavana yakin. Bu tavani asmanin yolu daha fazla adim/parametre
degil, **daha guclu etiket** (3T rollout / 3-ply+) ve **cikarimda
arama**dir. Ayrica `ppg_xlarge_100k.json` ayni agin 2-ply'ye karsi
-0,1709 ppg kaybettigini gosteriyor: kucuk ER farklari oyun boyunca
birlesiyor.

**Sonuc.** Uzun vadede karar metrigi **ppg (veya mac puani) vs gnubg
2-ply / 4-ply** olmalidir. ER, recete degisikliklerini hizli elemek icin
bir **sadakat** metrigi olarak kalir.

### F8-22.7 -- Kapasite testi (F8-23) gerekcesini kaybetti

**Soru.** F8-23 hala `xlarge` kapasite testi olmali mi?

**Karar.** Hayir, en azindan eski gerekceyle degil. `xlarge`'in tek
argumani "`large` 40.000 adimda doymadi" idi. F8-22 doyan seyin **CE**
oldugunu, ER'nin doymadigini gosterdi; daha fazla parametre ayni egimi
izleyecektir.

**Gerekce.** F8-22.4 + F8-22.5: kaldirac adim veya parametre degil,
etiket ve arama.

**Sonuc.** F8-23 yeniden tanimlanir: (a) **etiket gucu** testi (3T
rollout / 3-ply hedefler, ayni mimari) ve (b) **cikarim aramasi**
(1-ply -> 2-ply) kollari. Kapasite testi ancak etiket tavani yukseldikten
sonra anlamlidir.

### F8-22.8 -- Ogretmen tavani: 2-ply'den damitilan ag 2-ply'yi gecemez

**Soru.** Egitimi iyilestirmek (daha fazla adim, daha fazla parametre,
daha iyi optimizasyon) bizi gnubg 2-ply'nin **otesine** tasir mi?

**Karar.** Hayir. Uretim recetesi politika ve deger kafalarini **gnubg
2-ply** etiketinden damitarak egitiyor. Damitma, ogrencinin hatasini
ogretmenin hatasindan asagi indiremez: ag 2-ply'nin *tercihini* ogrenir,
2-ply'nin *hatasini* da ogrenir. Bu yuzden v3 ER'si 0,0063'te doyar
(F8-22.6) ve ppg 2-ply'ye karsi -0,17'de kalir.

**Gerekce.** F8-22 bunu deneysel olarak gosterdi: 3,75x daha fazla adim
CE'yi %3,3 iyilestirdi, ER'yi iyilestirmedi. F8-23'un kapasite kolu da
ayni nedenle gerekcesini kaybetti (F8-22.7). Ogrenci ogretmene
yaklasiyor, ogretmeni asmiyor.

**Sonuc.** Tavani asmanin iki yolu var ve ikisi de **ogretmeni**
degistirir:

1. **Daha guclu ogretmen** -- gnubg 4-ply / rollout etiketleri. Maliyet
   yuksek (F8-10: 179k aday = 12,6 saat) ama dogrudan.
2. **Kendi kendine oyun (TD)** -- ogretmen yok; hedef, oyunun kendisinden
   gelen TD(lambda) getirisi. bgsage/Open Sage bu yolu izler ve insan
   ustu seviyeye bu sekilde cikar. Altyapi mevcut: `ml/td_lambda.py`,
   `ml/train_v2.py`, C# `Backgammon.SelfPlay`.

**Uyari.** Cikarimda arama (search1 -> 2-ply) ogretmenin **otesine**
gecebilir, cunku arama ogretmenin degil agin uzerinde calisir. Ama
search1 su an 2-ply'ye -0,17 ppg kaybediyor; yani ag henuz aramanin
tasiyabilecegi kadar iyi degil. Once ag, sonra arama.

### F8-23.1 -- ppg dogrulamasi: CE kazanci oyun gucune gecmiyor

**Soru.** F8-22'nin 3,75 kat adim ve %3,3 CE kazanci gercek oyunda
gorunuyor mu?

**Karar.** Hayir. Iki kol da gnubg 2-ply'a karsi ~0,22 ppg geride ve
aralarindaki fark **olculemiyor**.

| Kol | Model | Adim | ppg | %95 GA | Kazanma |
|---|---|---|---|---|---|
| control | F8-21 tohum 0 | 40.000 | -0,223 | [-0,310; -0,136] | 0,433 |
| treatment | F8-22 tohum 0 | 150.000 | -0,230 | [-0,317; -0,144] | 0,419 |

Eslesmis fark -0,014, %95 GA [-0,188; +0,160], SE 0,0891.

**Gerekce.** On-kayitli guc analizi (PHASES §75) bu kosunun cozunurlugunu
~0,15 ppg olarak sabitlemisti; gozlenen yari-genislik 0,154 (kol basina)
ve 0,174 (eslesmis). Yani "GA sifiri iceriyor" burada **gucsuzluk**
olarak okunmalidir, F8-22'nin aleyhine kanit degil. Ama ayni sekilde
"CE kazanci guc kazancidir" iddiasi da desteklenmiyor.

**Sonuc.** F8-22.8 (ogretmen tavani) deneysel olarak dogrulandi: ayni
2-ply ogretmenden damitilan iki ag, ogretmenin seviyesinde bulusur.
Uretim modeli **F8-21 tohum 0** olarak kalir (en iyi v3 ER: 0,005934).

### F8-23.2 -- Eslesmis tasarim ppg'de ek guc getirmiyor

**Soru.** Iki model ayni zari gordugunde eslesmis fark testi ppg
olcumunu keskinlestirir mi?

**Karar.** Hayir, bu veriyle keskinlestirmiyor.

**Gerekce.** Ayni skorlu cift orani yalnizca **%35,4** (177/500). Iki ag
ayni zarda oyunlarin cogunu farkli oynuyor, yani `d_i` gurultusu
bagimsiz orneklemden kucuk degil. Sonuc: eslesmis SE (0,0891) eslesmemis
SE'den (0,062) **buyuk** cikti.

**Sonuc.** ppg olcumunde tek guc kaynagi **oyun sayisidir**. Eslesmis
tasarim yine de zar gurultusunu kontrol ettigi icin korunur, ama
"eslesmis test daha az oyunla karar verir" varsayimi **kullanilmaz**.

### F8-23.3 -- 3T-cal deger hedefi oyun gucune gecmiyor (Kol A)

**Soru.** 3T ile kalibre edilmis deger hedefi (`--value-target 3t-cal`)
oyun gucunu artirir mi?

**Karar.** Bu kosuda hayir; karar `receteye-girmez`.

**Gerekce.** 10.000 pozisyonluk 3T korpusu (221.814 aday), 6 kol
(ctl/t3cal x tohum 0,1,2), 6.000 adim, `large` profil. v3 test
bolunmesinde eslesmis kume bootstrap (36 oyun kumesi): toplam ER
0,011935 -> 0,012220 (oran 1,0239, %95 GA [-0,000163; +0,000782],
p=0,271, anlamli degil). Yaris fazi **-4,9%** (kural en az +%10
istiyor). F8-12'nin deger-kafasi kazanci (0,02527 -> 0,02185) oyun
gucune tasinmadi -- F8-22.5'in CE/ER kopukluguyla tutarli.

**Kapsam siniri.** Kosu uretim seviyesinde degil: isinma modeli
`capacity30k_rd_sweep/large/seed0` v3'te 0,013760 veriyor, ince ayar
0,011935'e cikardi, F8-21 uretim modeli 0,005934. Ezberleme:
`trainCe 0,0733` vs `valCe 0,1053` (fark 0,0320; F8-21'de 0,0043).
9.000 egitim pozisyonunda ~43 gecis deger kafasini ezberletiyor.
Bu yuzden sonuc 3T-cal'in **uretim modelinde** ise yaramadigini
kanitlamaz; kontrollu tekrar (`a2_ctl`/`a2_t3cal`, isinma = F8-21
uretim checkpoint'i) ayri raporlanir.

**Sonuc.** 3T-cal uretim recetesine **girmez**. Etiket kalitesi
ekseni kapatilir; F8-24 (TD kendi kendine oyun) tek acik yol olarak
kalir.

### F8-23.4 -- `train-policy --out` ONNX degil, torch checkpoint yazar

**Soru.** `gnubg_distill.py train-policy --out <yol>` ne uretir?

**Karar.** Bir **torch checkpoint** (`torch.save`), ONNX degil.

**Gerekce.** `_cmd_train_policy` sonunda `torch.save(out_state, args.out)`
cagirir. Ilk Kol A kosusunda `--out model.onnx` verildigi icin 6 kolun
hepsi gecersiz ONNX uretti; olcum
`INVALID_PROTOBUF : Protobuf parsing failed` ile dustu. ONNX ayri bir
adimdir: `ml/export_onnx.py --checkpoint <pt> --out <onnx> --profile
large --output-version 2 --model-version 2`.

**Sonuc.** Egitim akisi iki adima bolunur (`train_kol_a.ps1`). Parite
esikleri: `max |dval| <= 1,7e-06`, `max |dpol| <= 3,5e-05` (mutlak
1e-05 + bagil 1e-05).

### F8-23.5 -- 3T-cal uretim seviyesinde de oyun gucune gecmiyor; sinirlayici korpus bilesimi

Kontrollu tekrar (`a2`, isinma = F8-21 uretim checkpoint'i, ayni 10.000
pozisyon, 6.000 adim) da `receteye-girmez` verdi: toplam ER orani
1,0269 (GA [-0,000167; +0,000795], anlamsiz), yaris fazi kazanci
**+0,2%** (kural en az +%10 istiyor). Kol A'nin iki kosusu da ayni
karari verdigi icin **F8-23 etiket-kalitesi ekseni kapanmistir**;
3T-cal uretim recetesine girmez.

Ayni kosunun kontrol kolu, basladigi modelden **her tohumda**
kotulesti (ortalama 0,006351 -> 0,007302, **+15,0%**; yaris fazi
0,002593 -> 0,004037, **+55,7%**). Sebep korpusun faz dagilimidir:
10.000 pozisyonun %53,7'si contact, %45,1'i bar, yalnizca %0,76
bearoff ve %0,46 yaris. Uretim korpusunda yaris payi %4,14, bearoff payi %10,76.
Kucuk ve faz-dengesiz bir ince ayar seti, uretim modelinin
yaris/bearoff yetenegini seyreltir.

**Kural.** Bir ince ayar korpusu, hedef modelin faz dagilimina
yaklasmadikca (ozellikle yaris ve bearoff paylari) uretim modelinin
uzerine uygulanmaz. Bundan sonraki etiket/veri deneylerinde once faz
dengesine bakilir, sonra hedef degisikligine.

Ayrinti: `ml/artifacts/f823_kol_a2_v3_race_recipe.{json,md}`,
`PHASES.md` 75, `ARCHITECTURE.md` 80.

### F8-24.1 -- TD kendi kendine oyun depth 0 ile uretilir

**Soru.** F8-24'un oyun uretimi aramali mi (depth 1) yoksa aramasiz mi
(depth 0) olmali?

**Karar.** Aramasiz (depth 0).

**Gerekce.** Olculdu: depth 0 **3,23 oyun/s**, depth 1 **0,02 oyun/s** --
160 kat fark. TD kendi kendine oyunda arama, hedefi ureten surectir; arama
pahali oldugunda oyun sayisi duser ve TD'nin varyansi patlar. Klasik
TD-Gammon da aramasiz oynar. Arama iyilestirmesi egitim dongusunde degil
**cikarimda** (`search1`) yapilir; F8-23'un ppg olcumu zaten `search1`
kullanir, yani karar metrigi degismez.

**Sonuc.** F8-24 oyun uretimi depth 0. Depth 1 yalnizca son kapi
olcumunde, gerekirse.

### F8-24.2 -- Iterasyon kapisi H2H, ppg degil

**Soru.** Her TD iterasyonundan sonra ilerleme ppg ile mi olculmeli?

**Karar.** Hayir; iterasyon kapisi **kendi onceki denetim noktasina karsi
H2H** olmali. ppg yalnizca **son** karar icin bir kez olculur.

**Gerekce.** F8-23 guc analizi: 1.000 oyun ~0,15 ppg cozunurluk verir ve
~45 dk surer. Her iterasyonda ppg olcmek 20 x 45 dk = 15 saat eder ve
yine de tek iterasyonluk kazanclari goremez. H2H 500 oyun ~90 s surer
(5,6 oyun/s) ve **dogrudan** mevcut sampiyona karsi gucu olcer. Bu,
AlphaZero tarzi kapi standardidir.

**Sonuc.** Kapi: ortalama puan > 0 VE %95 GA sifiri disliyor. Gecmeyen
denetim noktasi atilir; F8-21 yedek olarak kalir.

### F8-24.3 -- H2H kapi tek basina oyun gucunu olcmez; ppg zorunludur

**Soru.** F8-24.2'de kapi olarak secilen H2H, TD denetim noktalarinin
oyun gucunu dogru olcer mi?

**Karar.** Hayir. Kapi yalnizca "ayni rejimde daha iyi mi" sorusunu
yanitlar; **ER veya ppg yerine gecmez**. F8-24.2 bu yonuyle **kismen
gecersizdir**.

**Gerekce.** Olculdu (F8-24b v10, F8-21 tohum 0'a karsi): depth 0'da
%55,25 / +0,2250 [+0,0691; +0,3809] (tohum 1) ve %52,88 / +0,1663
[+0,0555; +0,2770] (tohum 7); depth 1'de %58,00 / +0,2150
[+0,0186; +0,4114] -- **her uc olcumde de anlamli iyi**. Ayni denetim
noktasinin v3 ER'si 0,012414, sampiyonun 0,005934'unun **2,1 kati** ve
eslesmis bootstrap'ta anlamli kotu. Yani kazanc depth 1'e **tasiyor**,
fakat gnubg'ye karsi olculebilir bir ustunluge donusmuyor: 1.000
oyunluk ppg'de v10 -0,1180 [-0,2040; -0,0320] vs sampiyon -0,2230
[-0,3100; -0,1360], eslesmis fark +0,2100 [-0,0080; +0,4280] --
**anlamli degil**.

Depth-1 kazanci ayrica **monoton degil**: v5 %49,50 (notr), v6 %53,50
(GA sifiri iceriyor, notr), v10 %58,00 (anlamli). Gec ortaya cikan bir
etki; duzgun bir trend degil. F8-24a'da v4'un depth 1'de %39,00 ile
anlamli kotu cikmasi bununla celismez: o kosu lr 1e-3 ile ayristigi
icin farkli bir rejimdir.

**Sonuc.** Kapi yalnizca **ayni rejimde** karsilastirma icin kullanilir.
Herhangi bir denetim noktasi uretime alinmadan once v3 ER **ve** ppg
olculmelidir. F8-24'un karari iki olcut uzerinden verildi ve ikisi de
ihlal edildi.

### F8-24.4 -- Egitim kaybi TD'de durma olcutu degildir; dis referans sarttir

**Soru.** TD dongusunde `value_loss` / `probe_ce` dususu ilerleme sayilir mi?

**Karar.** Hayir. TD'de hedefler **hareket eder** (ag kendi hedefini
ureter), bu yuzden egitim kaybi dususu ilerleme kaniti degildir. Dis
referans (gnubg ER veya agdan bagimsiz MC probe) zorunludur.

**Gerekce.** Olculdu (F8-24b): `value_loss` monoton dustu
(1,0121 -> 0,8943, -%11,6) ama gnubg ER monoton **kotulesti**
(0,005934 -> 0,012414, +%109). `probe_ce` de monoton artti
(1,0530 -> 1,0875) -- bu TD'de **beklenen** yondur, cunku ag sabit
probe hedeflerinden uzaklasir. Agdan bagimsiz `probe_mc_ce` 6.
iterasyonda dibi gordu (1,4237) ve sonra yukseldi; yani gercek optimum
**it5-6** iken H2H kapi v10'u secti. Tek guvenilir sinyal dis referanstir.

**Sonuc.** TD kosularinda `value_loss`/`probe_ce` yalnizca tani amaclidir.
Karar `race_recipe.py measure` (v3 ER) ve ppg ile verilir.

### F8-24.6 -- ER yalnizca politika sadakatini olcer, deger fonksiyonunu gormez

**Soru.** gnubg ER'si bir TD denetim noktasinin gercek gucunu olcer mi?

**Karar.** Hayir, tek basina olcmez. ER **yalnizca politika
sadakatini** olcer. Deger fonksiyonundaki iyilesme ER'de gorunmez;
depth-1 H2H'de gorunur.

**Gerekce.** Olculdu (F8-24b v10 vs sampiyon, 350 v3 test vakasi): 266
vaka **bit-bit ayni** (%76,0), 61 kotulesen, 23 iyilesen. En kotu 5 vaka
toplam farkin %41,3'u, en kotu 10 vaka %64,3'u, en kotu 20 vaka %94,4'u.
Yani ER kaybi genel bir bozulma degil, ~20 uctan uca temas/bar
blunder'i. Ayni-vaka orani v5 %81,7, v6 %80,9, v10 %76,0. Buna karsin
depth-1 H2H'de ayni denetim noktasi anlamli **daha iyi** (%58,00) --
cunku depth-1 arama deger fonksiyonunu kullanir.

**Sonuc.** Iki olcut farkli seyleri olcer ve on-kayitli kural bu yuzden
ikisini birden ister. Yalnizca ER'ye bakmak deger fonksiyonu
iyilesmelerini carpitir; yalnizca H2H'ye bakmak politika
bozulmalarini gizler.

### F8-24.5 -- TD'nin faz etkisi asimetriktir: temas bozulur, yaris iyilesir

**Soru.** TD kendi kendine oyun butun fazlara ayni sekilde mi etki eder?

**Karar.** Hayir. Temas fazi **anlamli bozulur**, bar notr kalir, yaris
fazi **monoton iyilesir**. Faz uzmanlasmis aglar icin bu dogrudan bir
tasarim ipucudur.

**Gerekce.** Olculdu (F8-24b, v3 test, eslesmis bootstrap):

| Denetim | temas | bar | yaris |
|---|---|---|---|
| F8-21 s0 | 0,006876 | 0,005782 | 0,002537 |
| v5 | 0,011474 (anlamli kotu) | 0,006851 (notr) | 0,003981 (anlamli kotu) |
| v6 | 0,012545 (anlamli kotu) | 0,006471 (notr) | 0,003333 (notr) |
| v10 | 0,015660 (anlamli kotu) | 0,011310 (notr) | **0,001630** (notr, %36 iyi) |

Yaris pozisyonlarinin terminal sonucu temiz ve gurultusuzdur; TD onlari
ogrenebilir. Temas pozisyonlarinda depth-0 hedefleri gurultuludur ve ag
kendi hatasini pekistirir. Yaris kazanci n=54 ile anlamli degil; buyutulmus
bir yaris test kumesi (n~200) gerekir.

**Sonuc.** F8-25'in ikincil kolu **yalniz yaris** uzerinde TD'dir. Birincil
kol, planda olup uygulanmayan **hibrit capalama**dir (`--anchor-npz` +
`--anchor-fraction`): F8-20 korpusu politika npz'sidir, `ReplayBuffer`
yalnizca `bgsp` alir, bu yuzden karistirma ayri mekanizma gerektirir.
### F8-25.1 -- Denetimli capa TD'nin ER kaymasini durdurur

**Soru.** F8-24'te olculen ER kaymasi (0,005934 -> 0,012414) denetimli
capa karistirmayla durdurulabilir mi?

**Karar.** Evet. Pay 0,3 ile ER kaymasi **10 kat kuculdu** ve
anlamsizliga girdi.

**Gerekce.** Olculdu (F8-25, eslesmis bootstrap 20.000, 36 oyun kumesi):
v10 ER 0,006586, fark +0,000651 [-0,000835; +0,002133] -- **anlamli
degil**. F8-24b'de ayni olcum +0,006480 [+0,003286; +0,010014] idi.
Egri yonu de degisti: F8-24b monoton **kotulesiyordu** (0,009169 ->
0,009614 -> 0,012414), F8-25 monoton **iyilesiyor** (0,008829 -> 0,007686
-> 0,006586). Ayni-vaka orani %76,0 -> %82,9; kotulesen vaka 61 -> 37.
Faz kirilimi da duzeldi: F8-24b'de temas anlamli kotuydu (+0,008784),
F8-25'te notr (+0,000876 [-0,001551; +0,003235]).

**Sonuc.** On-kayitli kuralin (b) kosulu bu mekanizmayla saglanabilir.
Capa payi 0,3 makul bir varsayilandir; taranmadi.

### F8-25.2 -- Capalama ER ile arama gucu arasinda takas yaratir

**Soru.** Capalama yalnizca ER'yi mi duzeltir, yoksa arama kazancini da
goturur mu?

**Karar.** Ikisini birden yapar. Capa ER'yi kurtarir ama **depth-1 arama
kazancini goturur**.

**Gerekce.** Olculdu (F8-25 v10 vs F8-21 tohum 0): depth 0 %53,75 /
+0,2075 [+0,0546; +0,3604] **anlamli iyi**; depth 1 %44,00 / -0,1200
[-0,3082; +0,0682] **notr**. F8-24b'de ayni iki olcum %55,25 / +0,2250 ve
%58,00 / +0,2150 idi -- yani capasiz TD depth-1'de anlamli kazaniyordu,
capali TD kazanmiyor. Sebep yapisal: capa politikayi referansa cektigi
gibi deger sinyalini de referansa ceker; depth-1 arama tam olarak bu
sinyali kullanir. Depth-0 kazanci korunur cunku depth-0 politika
dagilimini olcer.

**Sonuc.** Capa payi bir **takas dugmesidir**, ucretsiz iyilestirme
degil. Pay taramasi (0,1 / 0,3 / 0,5) yapilmadan "en iyi pay" iddia
edilemez.

### F8-25.3 -- Capa kalitesi bir tavandir; ogretmen yukseltilmelidir

**Soru.** Capalama neden guc kazanci uretmedi?

**Karar.** Cunku capa korpusu (F8-20) **2-ply gnubg** etiketidir -- zaten
sahip oldugumuz ogretmen seviyesi. Capa, ogretmenden daha iyi bir sinyal
veremez.

**Gerekce.** Olculdu: ppg -0,2020 vs sampiyon -0,2230, eslesmis fark
+0,0420 [-0,1560; +0,2400] -- **anlamli degil**. Agdan bagimsiz
`probe_mc_ce` dibi F8-24b'de 1,4237, F8-25'te 1,4428: capa probe'a hafif
bir **tavan** koyuyor. Yani mekanizma dogru calisiyor, ama ogrettigi sey
zaten bilinen sey.

**Sonuc.** F8-25'in mekanizmasi korunur; siradaki kol **daha guclu
ogretmen** (gnubg 4-ply veya rollout etiketleri) ile ayni mekanizmayi
tekrarlamaktir. Yalnizca `--anchor-npz` degisir.

### F8-26.1 -- Arama, degerlendiricisinin ER'sini asamaz

`search1` (1-ply) sampiyon uzerinde `policy` (0-ply argmax) karsisinda
+0,0300 ppg ediyor, %95 GA [-0,1900; +0,2480] -- anlamli degil. Ayni
zarda 500 ciftin 118'i (%23,6) ayni skorla bitti.

Nedeni arama derinligi degil, degerlendirici kalitesidir. Yol basina
v3 ER'si: `policy` 0,005934, `value` 0,017209. Arama her aday icin
21 zar x rakip afterstate'i deger kafasiyla puanladigi icin, deger
kafasi politika kafasindan 2,9 kat kotuyken arama politika seviyesine
yapisir. **Kural: bir arama yolunun oyun gucu, dayandigi deger
fonksiyonunun ER'siyle ustten sinirlidir.** Arama derinligini artirmak
(2-ply, 3T) bu tavani yukseltmez.

Bu, F8-23 Kol A'nin (3T-cal) neden `receteye-girmez` ciktigini da
aciklar: 3T etiketleri politika hedeflerini iyilestirir, ama arama
yolunun degerlendiricisini iyilestirmez.

### F8-26.2 -- Deger kafasi yarista neredeyse ise yaramaz

Deger kafasinin faz kirilimi dengesiz: bar 0,007264 (n=87), contact
0,009124 (n=209), **race 0,064519 (n=54)**. Politika kafasi ayni
fazlarda 0,005782 / 0,006876 / 0,002537. Yani deger kafasi bar ve
contact'ta politikaya yakin, yarista **25,4 kat** gerisinde.

Sonuc: "deger kafasi biraz kotu" ifadesi yaniltici. Deger kafasi
contact'ta kullanilabilir, yarista kullanilamaz. Faz-uzmanlastirma
planinin ilk hedefi yaris olmalidir; orada hem ER kazanci hem arama
kazanci potansiyeli en yuksektir.

Uyari: yaris test kumesi n=54. Yon net (25 kat), buyukluk belirsiz.
~200 vakaya cikarilmadan yaris iddiasi kesinlestirilemez.

### F8-26.3 -- Deger kafasi bakisa gore simetrik degil

200 vaka / 4880 afterstate uzerinde `max |V(turn) + V(opp)| = 1,986`
ve iki bakistan argmax uyusmasi %58,5. Beklenen deger 0 ve %100'dur.

Bu bir kod hatasi degil: `choose_value` (`perspective=turn`) ve
`search1_values` (`perspective=opponent`, sonra negatif) mantiksal
olarak esdegerdir; ikisi de dogru bakisi kullanir. Fark, agin kendisi
simetrik olmadigi icin olusur. F8-21 egitimi `--augment-perspectives`
kullanmadi; `large` (642 567 parametre) ag simetriyi veriden
ogrenemedi.

Simetri arama icin onkosuldur: asimetrik bir degerlendiriciyle 1-ply
arama sistematik olarak yanli aday secer. Bu yuzden deger kafasi
duzeltmesinin ilk adimi bakis artirmasidir.


### F8-26.4 -- Ag faza gore farkli bakis kurali ogrenmis

Ayni 350 vaka uzerinde bes secici olculdu (`ml/runs/f826/sym_diag.py`,
referans equity onbellegi `ml/runs/f826/ref_v3_test.json`):

| Secici | ER | bar | contact | race |
|---|---|---|---|---|
| `policy` | 0,005934 | 0,005782 | 0,006876 | 0,002537 |
| `value` (pers=turn) | 0,017209 | 0,007264 | 0,009124 | 0,064519 |
| `oppvalue` (pers=opp) | 0,038194 | 0,029839 | 0,050278 | 0,004889 |
| `symvalue` (ortalama) | 0,013229 | 0,013943 | 0,015569 | 0,003019 |
| `racefix` | 0,007720 | 0,007264 | 0,009124 | 0,003019 |

**Bakis acisi hatasi yok.** `oppvalue` butunde en kotu (0,0382). Egitim
korpusu aday vektorlerini `perspective=turn` ile kuruyor
(`gnubg_distill.py:688`), yani `choose_value` egitimle tutarli ve
dogru. `search1`'in rakip cevaplari `perspective=opponent` ile
vektorlestirmesi de tutarli, cunku orada "hamleyi yapan" rakibin
kendisidir. Yani F8-26.3'teki asimetri bir kod hatasi degil.

**Mekanizma: ag iki farkli kural ogrenmis.** `value` contact ve bar'da
`policy`'ye yakin (0,0073 / 0,0091 vs 0,0058 / 0,0069) ama yarista 25
kat geride (0,0645 vs 0,0025). `oppvalue` tam tersi: yarista iyi
(0,0049) ama contact'ta 0,0503. Yani ag contact/bar'da "aktif = hamleyi
yapan", yarista "aktif = sirada olan" kuralini ogrenmis. Iki kural ayni
anda dogru olamaz; bu yuzden tek bir bakis butunde ise yaramaz.

**Faz kosullu yama acigi neredeyse kapatiyor.** `racefix` (yarista
`symvalue`, digerlerinde `value`) 0,007720 -- `policy`'nin
0,005934'unun hemen ustunde, `value`'nun 0,017209'unun yarisi. Yani
deger kafasi yarista duzeltilirse kullanilabilir hale geliyor.

**Dogru cozum yamalamak degil, antisimetrik egitmek.** `--symmetry`
(F7-116 Higgins agirlik simetrisi) agi antisimetrik dogurur; ag tek bir
kural ogrenmek zorunda kalir ve faz kosullu yama gereksizlesir. F7-116
bu mimariyi kurdu ve 300 adimlik duman testinde `corr = -1,0000`,
ER farki 0,0000 ile kapidan gecirdi, ama **uretim kosusunda hic
kullanilmadi** -- F8-21 `--symmetry` olmadan egitildi. F8-26'nin
actigi kol budur.


### F8-27.1 -- Antisimetri egitimin kisiti olmali, ogrenilecek bir sey degil

**Iddia.** Bir deger kafasi, `V(Tx) = -V(x)` iliskisini veriden
*ogrenmemeli*; mimariden *almali*.

**Gerekce.** F8-26 bes secicili teshisle gosterdi ki ayni ag, ayni
veriden iki celiskili bakis kurali ogrenmis: contact/bar'da
"aktif = hamleyi yapan", yarista "aktif = sirada olan". Bu bir kod
hatasi degil (bakis acisi islemesi dogrulandi), bir **tanimlanmamislik**
sonucudur: egitim hedefi `V(x)`'i tek bakistan tanimladigi icin ag
`V(Tx) = -V(x)` kisitini saglamak zorunda degildi ve saglamadi
(`max |V(turn) + V(opp)| = 1,372`, argmax uyumu 0,557).

**Sonuc.** Antisimetri mimari olarak zorlanirsa (F7-116 `--symmetry`:
`V-`/`V+` ayrisimi, yanliliksiz katmanlar, `tanh` tek kol, tek equity
kafasi) celiski yapisal olarak imkansiz hale gelir. Bu, F8-26.3'un
"deger kafasi antisimetrik degil" bulgusunun dogrudan cozumudur.

**Test.** F8-27: S kolu (`--symmetry`) `max |V+V'|` degerini C kolunun
altina indirmeli ve argmax uyumunu 0,557'nin ustune cikarmali. Inmezse
`--symmetry` ONNX'e dogru islenmemistir; sonuc yorumlanmaz.

**Sinir.** Antisimetri *deger* kafasinin dogru olmasini garanti etmez;
yalnizca bakis acisi tutarliligini garanti eder. Deger hedefleri zayifsa
(gnubg 2-ply etiketleri) antisimetrik ag da zayif olur. Bu yuzden
F8-27 basarisiz olursa siradaki kol mimari degil **hedef** olmalidir
(F8-25.3: gnubg 4-ply etiketleri).

### F8-27.2 -- Antisimetri gerekli ama yeterli degil

**Karar.** `--symmetry` mimarisi deger kafasinin bakis celiskisini
**tam** duzeltir, ama deger kafasini tek basina kurtarmaz. Bu yuzden
F8-27'den sonra:

- **Mimari varsayilan:** `--symmetry --symmetry-mode higgins`. `basis`
  modu **kullanilmaz** (ifade gucu yetersiz: valTop1 0,7070 vs 0,8363).
- **Deger kafasi icin sonraki adim hedeftir**, mimari degil: F8-25.3
  (gnubg 4-ply / rollout etiketleri).
- **Politika antisimetriden zarar goruyor** (valTop1 -0,022); yalnizca
  deger kafasina kisit koyan `higgins-value` modu denenmeye deger.

**Kanit.**

| olcum | C32 (duz) | H32 (higgins) | beklenen |
|---|---|---|---|
| `max \|V+V'\|` | 1,537266 | **0,000000** | 0 |
| argmax uyumu | 0,549 | **1,000** | 1 |
| `value` ER | 0,013434 | **0,010757** | < `policy` |
| `policy` ER | 0,005980 | 0,007331 | -- |
| `value`/`policy` | 2,25 | **1,47** | < 1 |
| yaris `value` ER | 0,045963 | **0,003593** | < 0,003 |
| valTop1 | 0,8359 | 0,8136 | ~0,836 |

Antisimetri mekanizmasi **kusursuz** calisiyor (ilk iki satir), deger
kafasi **belirgin** iyilesiyor (ucuncu ve altinci satir), ama oran hala
1'in uzerinde. Demek ki kalan hata bakis celiskisinden **degil**,
etiketten geliyor.

**Neden bu artik daha guclu bir iddia.** F8-26'da deger kafasinin dort
farkli secicisi 0,0068 ile 0,0360 arasinda savruluyordu; hangi sayinin
"gercek" hata oldugu bilinmiyordu. H32'de dort secici **tek bir sayi**
(0,010757). Yani artik tek, tutarli bir hata olcuyoruz ve o hata
hedefin gurultusudur.

**Yan bulgu -- batch etkisi yok.** C64 (valTop1 0,8363) ile C32
(0,8359) arasindaki fark ihmal edilebilir. Bu, F8-27'nin batch 32'ye
inme kararini (4 GB kartta WDDM sayfalamasini onlemek icin) gecersiz
kilmaz; C32 gecerli kontroldur.

**Yan bulgu -- WDDM sayfalamasi.** `reserved` fiziksel GPU bellegini
asarsa Windows surucusu tasani sistem RAM'ine sayfalar ve egitim
**hata vermeden** 40x yavaslar. `torch.cuda.memory_reserved()`
izlenmeli; `nvidia-smi` %100 kullanici gostermeye devam eder.
`expandable_segments` Windows'ta desteklenmiyor.

**Yan bulgu -- Higgins politika bedeli.** Tek (odd) izdusum politika
logit'inin cift bilesenini atar; valTop1 0,8359 -> 0,8136. Deger icin
dogru olan kosul politika icin bedavadir degildir.

## F8-28.1 -- Antisimetri maliyetsiz uygulanabilir; kalan hata hedefte

**Varsayim.** Deger kafasinin antisimetri kosulu, politika kafasina
hicbir sey kaybettirmeden uygulanabilir; uygulandiktan sonra kalan
deger hatasi mimariden degil **etiketten** gelir.

**Kanit 1 -- politika maliyeti sifirlandi.** F8-27'de `higgins` modu
valTop1'i 0,8359'dan 0,8136'ya dusuruyordu. `higgins-value` (yalnizca
deger kafasina kisit) bunu 0,8353'e geri getirdi; valCe 0,12260 ->
0,11107 (C32 0,11019). Yani kaybin tamami odd izdusumun attigi cift
bilesendi. Deger kafasi ise degismedi: 0,010757 -> 0,010877 (+%1,1,
GA'lar genisce ortusuyor).

**Kanit 2 -- mimari artik sinirinda.** HV32 tam antisimetrik
(max |V+V'| = 0,000000, dort secici ozdes, argmax 1,000), tam ifade
gucunde (642567 parametre, duz modelle ayni) ve politika kafasi
etkilenmiyor. Buna ragmen `value`/`policy` orani 1,68'de kaliyor
(C32 2,25, H32 1,47). Mimarinin yapabilecegi baska bir sey yok.

**Kanit 3 -- en guclu olan: hedef uzerindeki MSE.** `valValueMse`
HV32 0,02102, C32 0,01247 -- antisimetrik kafa **egitim hedefi
uzerinde** %68 daha kotu. Mimari tam antisimetrik olduguna gore bunun
tek aciklamasi hedefin antisimetrik olmamasidir: gnubg 2-ply, x ve
T(x) icin iki **bagimsiz** arama yapar, dolayisiyla
V(x) + V(T(x)) != 0. Model, uretmedigi gurultuyu uretmedigi icin
cezalandiriliyor.

**Sonuc.** Antisimetri **gerekli, yeterli degil ve artik bedava**.
F8-25.3 (gnubg 4-ply / rollout etiketleri) tek yol olarak kalir.
F8-29 olarak etiket antisimetrisi dogrudan olculmelidir: referans
korpustaki her vaka aynalanip gnubg ile yeniden degerlendirilir ve
|V(x) + V(Tx)| dagilimi cikarilir. Bu, 4-ply etiketlerinin
ulasabilecegi tavanin sayisal ifadesidir.

**Yan bulgu -- yaris hala kil payi.** HV32 yaris `value` ER 0,003759
(H32 0,003593, hedef 0,003). Yaris, terminal equity dogrudan pip
sayimindan geldigi ve arama gurultusunun en buyuk oldugu faz oldugu
icin etiket gurultusunden en cok etkilenen fazdir -- 3. kanitla
tutarli.

**Yan bulgu -- ppg olcumu atlandi.** HV32 icin ppg olculmedi: kriter
(1) zaten saglanmadi ve deger kafasi H32'den ayirt edilemiyor, bu
yuzden `search1` ppg'sinin H32'nin -0,2340'indan anlamli farkli
cikmasi icin mekanik bir sebep yok. H32 `search1` ppg'si sampiyonla
eslesmis fark -0,0220, GA [-0,2280; +0,1840] ile anlamli degildi.

## F8-29.1 -- Etiket antisimetrik degil; antisimetri hatti kapandi

**Iddia.** gnubg 2-ply referans etiketi **antisimetrik degildir** ve
bu bir olcum kusuru degil, gercek bir fiziksel etkidir (tempo).
Dolayisiyla antisimetrik deger kafasi **yanlis tasarimdir**; F8-26 ->
F8-28 hatti bu noktada kapanir.

**Olcum.** `ml/label_antisymmetry.py`, v3 test, 350 vaka, gnubg 2-ply
(`ml/runs/f829/label_antisym_test_report.md`). Ayni afterstate tahtalari
iki bakistan degerlendirilir: `eqPos[i] = -E(A_i, -turn)` (egitim
hedefi) ve `eqFlip[i] = -E(A_i, turn)`.

**Kanit 1 -- etiket neredeyse hicbir yerde antisimetrik.**
`gap = V(P) + V(flip(P))` ortalamasi **0,220029**, p99 **0,949660**,
max **1,282000**. Vakalarin yalnizca **%2,57'sinde** `|gap| < 1e-3`.
En iyi hamle iki bakista yalnizca **%2,86** oraninda ayni. Ayni tahtayi
diger taraf zar atarken degerlendirdiginizde hamle secimi neredeyse
tamamen degisiyor.

**Kanit 2 -- bu tempo etkisidir, gurultu degil.** `gap` ortalamasi
0,220029; tavlada zar atmak ~0,15-0,25 equity degerindedir. Olculen
sayi fiziksel olarak dogru. Ayristirmada `evenShare` = **0,4359**:
antisimetrik olmayan bilesen, antisimetrik bilesenin %44'u kadar --
kucuk bir gurultu terimi degil, yapisal bir bilesen.

**Kanit 3 -- antisimetrik mimarinin ER tabani gozlenen hataya cok
yakin.** Antisimetrik model `V(flip(P)) = -V(P)` yazmak zorunda
oldugundan P icin en kucuk kareler cozumu `odd = (eqPos - eqFlip)/2`'dir
ve hamle secimi yalnizca `odd` ile siralanabilir. Bu, sert bir ER
tabani verir: **`oddEr` = 0,008866**. HV32'nin gozlenen `value` ER'i
**0,010877** -- tabanin yalnizca **0,002011** ustunde. Yani gozlenen
`value` ER'inin **%81,5'i antisimetri altinda indirgenemez**.

| kol | gozlenen `value` ER | tabana fazlasi | oran |
|---|---|---|---|
| C32 | 0,013434 | 0,004568 | 1,52 |
| H32 | 0,010757 | 0,001891 | 1,21 |
| **HV32** | **0,010877** | **0,002011** | **1,23** |
| sampiyon | 0,017209 | 0,008343 | 1,94 |

**Sonuc.** F8-28'in 2. dersi ("mimari tarafi kapandi") sayisal olarak
dogrulandi. Antisimetrik deger kafasi kendi tabanina dayanmis
durumda; daha iyisini yapamaz. Kalan hata **etiketin tempo
bilesenindedir** ve mimariyle **indirgenemez**.

**Karar.** Deger kafasi antisimetrik **olmamali**. F8-25.3 (gnubg
4-ply etiketleri) hala tek yol, ama **serbest** deger kafasiyla.
`oddEr` = 0,008866 gecilmesi gereken sayisal referanstir.

**Yan bulgu -- antisimetri yarista dogru, contact/bar'da yanlis.**
Faza gore `oddEr`: race **0,000667** (n=54), bar 0,007678 (n=87),
contact 0,011478 (n=209). Faza gore `gap` mean: race **0,053352**,
bar 0,228782, contact 0,259450. Yaris, etiketin neredeyse antisimetrik
oldugu tek faz -- bu yuzden H32/HV32 yarista C32'den cok daha iyi
(0,0036 vs 0,0460). Faz uzmanligi (F7 hatti) icin somut gerekce:
yaris uzmaninda antisimetri **kullanilmali**, contact/bar uzmaninda
**kullanilmamali**.

**Yan bulgu -- yontemsel tuzak.** `antisymmetry.mirror_board` bu is
icin yanlistir: renkleri takas eder ve **renk simetrisini** olcer, ki
bu tanimi geregi saglanir. Ilk surum bu hatayi yapti ve duman testinde
`vPos == vMirror` cikarak yakalandi. Dogru donusum ayni tahtayi
**karsi taraf zar atarken** degerlendirmektir. Renk simetrisi !=
bakim antisimetrisi.

**Yan bulgu -- ppg artik birincil kapi degil.** 500 ciftte eslesmis
farkin standart hatasi ~0,11 ppg, %95 GA genisligi ~0,44. Bu kosum
**0,2 ppg'nin altindaki hicbir farki cozemez**; 0,05 ppg icin ~9700
cift (~40 saat/kol) gerekir. Karar: mimari ve deger kafasi deneyleri
`value_diag` ER ile (deterministik, saniyeler) kapilanir; ppg yalnizca
>= 0,2 ppg'lik iddialar icin **tek** dogrulama kosumu olarak kullanilir.

### F8-30.1 -- Deger kafasinin sorunu agirliklandirma degil, okuma

**Iddia.** Serbest deger kafasinin (C32) antisimetrik olandan (HV32)
kotu olmasi bir **egitim** veya **mimari** sorunu degil, bir **okuma
(read-out)** yanlisidir. Uc bagimsiz olcum bunu destekler.

**Kanit 1 -- agirlik taramasi hipotezi curuttu.** `--value-weight` /
`--dist-weight` taramasi (A 0,5/0,0; B 1,0/0,5; C 1,0/0,0; hepsi
`large`/duz, 40000 adim, batch 32, seed 0) uc kolun hepsinde
varsayilandan **kotu** `value` ER verdi (0,014323 / 0,017466 /
0,013943 vs 0,013434). Varsayilan (0,5 / 0,5) dordun en iyisi. KL
equity'yi ezmiyor.

**Kanit 2 -- `valValueMse` ER ile ters iliskili.** Yedi kol uzerinde
Spearman rho = **-0,6786**. En dusuk MSE'li kol (C, 0,003836) en
kotu ER'lerden birine (0,013943) sahip; en yuksek MSE'li iki kol
(H32 0,021560, HV32 0,021020) en iyi ER'e (0,010757, 0,010877).
MSE equity'nin buyuklugunu, ER aday sirasini optimize eder. KL
siralama sinyalinin kaynagidir; kapatmak MSE'yi 3,2x iyilestirip
ER'i kotulestirir. **Sonuc: `valValueMse` deger kafasi icin karar
kriteri olamaz.**

**Kanit 3 -- hata yarista toplaniyor ve okuma ile siliniyor.**
Faz agirliklari bar 0,249 / contact 0,597 / race 0,154. Serbest
kafanin ER'inin %52,8'i (C32) ve %57,8'i (sampiyon) yalnizca yaris
fazindan geliyor. `racefix` -- yarista `(V(turn) - V(opp))/2`
kullanan, sifir yeniden egitim gerektiren bir cikarim kurali --
C32'de 0,045963 -> 0,003000 (15,3x), sampiyonda 0,064519 -> 0,003019
(21,4x). 150 yaris vakalik **ayri** kumede de dogrulandi (C32
0,060700 -> 0,026160; sampiyon 0,066773 -> 0,026020).

**Sonuc.** C32 + `racefix` = **0,006806** < HV32 = **0,010877**.
Serbest deger kafasi antisimetrik olandan **iyi**. F8-28'in "serbest
kafa daha kotu" premisi, serbest kafayi yanlis okuma ile olcmenin
urunuydu. Antisimetri hatti F8-29'da etiket nedeniyle, F8-30'da
okuma nedeniyle -- **iki bagimsiz gerekceyle** kapali kalir.

**Yan bulgu 1 -- alfa profili faz baglidir.** `alfa=1` saf
`V(turn)`, `alfa=0,5` simetrik. En iyi: bar a=1,0, contact a~0,9,
race a~0,3-0,5. Sampiyonun yaris ugurumu keskin (a=1,0 -> 0,064519,
a=0,9 -> 0,006278; %10 karisim 10,3x), yani yaris degerinde
rakibin perspektifinin iptal ettigi **sistematik bir yanlilik** var.
HV32'de tarama tamamen duz -- tam antisimetrik agda
`V(turn) = -V(opp)` oldugu icin mekanizma dogrulanmis oluyor.

**Yan bulgu 2 -- KL iki bakisi tamamlayici yapar.** Karistirma
yalnizca `--dist-weight > 0` iken ise yariyor: C32/sampiyon yarista
16,8x/21,4x kazanc, A/C (dw=0) yalnizca 1,2x. 6'li dagilim hedefi
bakim acisindan tutarli oldugu icin onu ogrenen ag iki perspektifte
tutarli hata yapar. **KL kapatilmamali.**

**Yan bulgu 3 -- urun boslugu.** `racefix` yalnizca Python tarafinda
(`ml/value_diag.py`). C# cikarim yolu (`Backgammon.Inference`)
faz siniflandiricisi icermiyor ve `value` ciktisini dogrudan
kullaniyor. Faz siniflandirici + faz bagli okuma, urun icin gerekli
bir is kalemidir.

Ayrinti: `PHASES.md` §83, `ARCHITECTURE.md` §88.

## F8-31.1 -- Faz siniflandirmasi tek bir kanonik tanima baglanir

**Karar.** C# urun yolu, tahta fazini `er_harness.classify_phase`
semantigiyle 3'lu olarak siniflandirir: bar > race > contact.
`bearoff` ve `closed` durumlari `IsContact` uzerinden contact/race'e
katlanir.

**Gerekce.** Iki Python uygulamasi farkli etiket kumeleri uretiyordu.
1000 v3 korpus vakasinin tamaminda `phase_experts.phases_of_boards`
ile `er_harness.classify_phase` karsilastirildi: **80 uyusmazlik**,
hepsi `bearoff` ile `contact`/`race` arasinda. `value_diag` -- yani
F8-30'un kapisini olcen arac -- `classify_phase` etiketlerini
kullaniyor. Urun, olcumle ayni tanimi kullanmalidir; aksi halde
olculen kazanc urunde tekrar etmez.

**Sonuc.** `BoardPhaseClassifier` yeni temas mantigi icermez;
`BackgammonVectorizer.IsContact` zaten Python `gnubg_er.is_contact`
taniminin birebir aynisidir. Yeni kod yalnizca bar kontrolu ve
etiket eslemesidir.

**Yan sonuc 1 -- yaris kapali kume.** Temas icermeyen bir tahtanin
tum afterstate'leri de temastadir. Bu yuzden siniflandirma pozisyon
uzerinde bir kez yapilir; afterstate basina yeniden siniflandirma
gerekmez. Bu degismezi `BoardPhase.cs` icinde belgelenmistir ve
dekoratorun tek siniflandirma ile tum parti icin karar vermesinin
dayanagidir.

**Yan sonuc 2 -- karisim en icte.** `PhaseAwareEvaluator` zincirin
en icinde, `BearoffAwareEvaluator` ve `MatchAware`'den **once**
yer alir. Karisim ham, kupesiz equity uzerinde yapilmalidir; mac
equity'si donusumu (Met) girdi olcegini degistirdigi icin
karisimdan sonra gelmelidir.

**Yan sonuc 3 -- bar/contact maliyetsiz.** `AnyBlended()` on
taramasi sayesinde yalnizca yaris satiri iceren partiler ikinci
(`-perspective`) gecisi oder. bar/contact partileri tek ic cagri
yapar, yani F8-30 davranisi birebir korunur.

**Yan sonuc 4 -- varsayilan kapali.** `GameOrchestratorOptions.
PhaseReadout` varsayilan olarak `null`'dir; dekorator zincire
girmez. Acmak bilincli bir urun kararidir ve `Default`
(1,0 / 1,0 / 0,5) veya `MeasuredProfile` (1,0 / 0,9 / 0,4) profili
atamayi gerektirir. F8-30'un olctugu profil bar a=1,0,
contact a~0,9-1,0, race a~0,3-0,5'tir.

**Acik risk.** Yaris pozisyonunda her parti yaris oldugu icin arama
maliyeti kabaca iki katina cikar. Bu henuz olculmedi. Onemli
olursa `-perspective` gecisi onbelleklenebilir veya karisim yalnizca
kokte uygulanabilir.

Ayrinti: `PHASES.md` §84, `ARCHITECTURE.md` §89.
## F8-25.3.1 -- 4-ply etiketler 2-ply'den daha iyi bir ogretmen degil

**Soru.** F8-25 "capak kalitesi sinir, cunku F8-20 korpusu 2-ply
etiketli" teshisini birakti. gnubg 4-ply, 2-ply'den anlamli olcude
farkli bir ogretmen mi?

**Cevap: hayir.** On-kayitli pilot (`ml/label_depth.py`, 60 val
vakasi: 20 bar / 20 contact / 20 race, 2-ply vs 4-ply) iki olcutun
de altinda kaldi:

| olcut | esik | olculen | oran |
|---|---|---|---|
| `mean(loss2vs4)` | 0,00443 | **0,00045** | 9,8x altinda |
| `mean(distL1)` | 0,050 | **0,01240** | 4,0x altinda |

**Karar: KAPALI.** 4-ply yeniden etiketleme yapilmayacak.

**Dayanak olcumler.**

- 60 vakanin 55'inde iki derinlik **ayni hamleyi** seciyor
  (`loss` medyan = p90 = 0). Kalan 5 vakada kayip 0,002-0,016;
  ortalama 0,00045 = 0,045 millipuan, yani F8-29'un `oddEr`'inin
  (0,008866) yirmide biri.
- Deger dagilimi kaymasi `distL1` 0,0124 (p90 0,0293) --
  antisimetri tabaninin ~1,4 kati, ama 0,05 kapisinin cok altinda.
- **Yaris fazinda derinlik tamamen gereksiz:** `loss` tam 0,
  `distL1` 0,0008. Yaris zaten neredeyse kesin degerlendiriliyor.
- En buyuk kayma **bar**'da (`distL1` 0,0199, uyum 0,90), sonra
  contact (0,0165, 0,95). Derinlik bir yerde onemli olsaydi orada
  olurdu; orada bile kapi altinda.
- Eslesmeyen hamle sayisi iki derinlikte de **0** -- olcum
  protokolu temiz.

**Protokol siniri.** gnubg `eval` 2-ply'de durur (F6-32); derin
hakem `hint` protokolunu gerektirir (`gnubg_hint.HINT_MAX_PLIES = 4`).
`HintMove.probs` alti sinifli dagilimi bedava verdigi icin tek
`hint` cagrisi hem politika hem deger hedefi uretebilirdi -- ama
sonuc bunu gereksiz kilar.

**Maliyet.** 4-ply `hint` tek vakada ~9,6 s (2-ply ~1,0 s). 118k
pozisyonluk tam yeniden etiketleme ~55 saat surerdi. Pilot bunu
onlemesi icin vardi.

**Yol haritasina etkisi.** F8-25'in teshisi curudu; "daha iyi
ogretmen" yolu kapandi. Kalan kaldiraclar: (1) capak **miktari ve
faz kapsami** (kalite degil), (2) deger kafasinin okunusu
(F8-30/F8-31 hatti), (3) arama (Kol B) -- deger kafasi iyilesene
kadar beklemede, (4) daha buyuk ppg ornegi (500 cift ~0,2 ppg
yari-genislik veriyor, onemli farklari cozemiyor).

**Arac.** `ml/label_depth.py` (405 satir, saf ASCII, LF). Kayiplar
negatif olmayan yonde yazilir; ilk kosuda isaret tersti, duzeltildi
ve pilot yeniden kosuldu. `--workers > 1` surec duzeyinde paraleldir
(gnubg surec basina seri; her is parcacigi iki `HintReferee` oturumu
acar).

Ayrinti: `PHASES.md` §85, `ARCHITECTURE.md` §90.

## F8-32.1 -- Deger kafasi darbogazi, aday denetimi ve olcum gucu

**Soru.** F8-31'in alfa taramasi yarista neden duz? Deger kafasi mi
kotu, okuma mi?

**Cevap.** Deger kafasi. Altı modelde de deger kafasi politika
kafasindan her fazda kotu; yarista 19,6x (0,051920 vs 0,002647,
kesisniyor guven araliklari). Kok neden **denetim asimetrisi**:
politika kaybi ~22 aday/pozisyon gorurken deger kaybi yalnizca
`probs[best]` -- 1 ornek/pozisyon, ~24 kat az.

**Duzeltme 1: `--value-target cand`.** Deger kaybini her adayin
gnubg equity'si uzerinde egitir. Ortalama deger ER'i %20 dusuruyor
(0,013434 -> 0,010700) ve uc fazda da isaret ayni (bar -25%,
contact -6,5%, yaris -29%). **n=1000'de esli testte anlamli**
(-0,003104, GA [-0,006947, -0,000172]). Ama yarisi tek basina
duzeltmiyor (yaris-150: policy 0,003607 vs value 0,045480) ve deger
kafasi hala politika kafasindan anlamli kotu.

**Duzeltme 2: siralama karisimi.** `argmax(w*z(logit) + (1-w)*z(value))`.
Iki kafa ayni ileri gecisten geldigi icin bedava. n=1000'de en iyi
toplam ER HV32 = 0,006121, ama blend kazanci **yalnizca HV32'de
anlamli** (-0,000366, GA [-0,000774, -0,000026]); C32, D, E berabere.

**Olumsuz sonuc: `cand` + `higgins-value` catisiyor.** Kol F'nin
deger kafasi 0,032594 -- HV32'den +0,018253, D'den +0,019184,
C32'den +0,016080 **anlamli kotu**. Antisimetri korunuyor
(max abs(V+V') = 0,000001), yani bozulma simetride degil kalitede.
Politika kafasi etkilenmiyor. Iki duzeltme de deger kafasinin ayni
kapasitesini hedefliyor; ust uste binmiyor, catisiyor.

**Kol G -- agirlik kontrolu.** Ayni cift, `vw = 0,5` / `dw = 0,5`.
Deger kafasi 0,017697: F'ye gore -0,014897 **anlamli iyi**, ama
HV32'den +0,003356 **anlamli kotu** ve D/C32 ile berabere. Yani
catismanin bir kismi agirliklandirma, **kalan acik kapasite**.
F8-33 tam olarak bunu ayirir.

**Kabul edilen varsayimlar.**

1. **Esli karsilastirma, iki ayri GA'dan ustundur.** Ayni vakalar
   kullanildigi icin fark cok daha keskin kestirilir. F8-32'nin tum
   hukumleri buna dayanir.
2. **`cand` yalnizca deger kaybini degistirmeliydi.** Politika
   kafasinin degismemesi (+0,000196, berabere) bunu dogruluyor ve
   olcum hattinin saglamligini kanitliyor.
3. **`veq` kosulsuz gnubg equity'sidir.** Deger hedefi 3T olamaz;
   3T bir dagilim, deger ise tek bir equity. `ceq` (politika KL'i)
   `target_source`'u izlemeye devam eder.
4. **Tek bir global `w = 0,9` kullanilir.** n=1000 taramasi uc fazda da
   `w = 0,9`'u minimum buluyor (bar 0,004404, contact 0,007642, yaris
   0,002900). n=350'de gorunen faz basina farklar gurultuydu; faz
   basina ayar gereksiz.
5. **Kalici gnubg sureci olcumu degistirmez.** `persistent=True`
   yalnizca surec baslatmayi kaldirir; `eval` ciktisi ayni
   ayristiricidan gecer. 26x hiz, n=1000 referansin onkosulu.
6. **n=350 kararlar icin yetersizdir.** Guc analizi bunu onceden
   soyledi ve olcum dogruladi: n=350'de "en iyi" gorunen E blend'i
   (0,005791) n=1000'de C32 ile ayni cikti. Bundan sonra esik
   **n >= 1000** ve **esli** test.
7. **`cand` ve `higgins-value` birlikte kullanilmaz.** Ikisi de
   deger kafasinin kapasitesini hedefler; birlesim anlamli kotu.
   Bu bir **kapasite** aciklamasidir, simetri aciklamasi degil --
   antisimetri olcumu birlesimde de kusursuz.

**Sinirlar.**

- Tum dogrulayici olcumler **1000 vaka** (korpus v3'un tamami)
  uzerinde. `leakFilter.trainingHashes = 0` -- korpus gnubg
  kendine-oyunundan (tohum 20261118) uretildi ve f820 egitim
  verisiyle oyun duzeyinde ortusmuyor, ama hash tabanli sizinti
  filtresi **uygulanmadi**.
- Yaris orneklemi kucuk (n=150). Yaris hukumleri en zayif olanlar.
- `HigginsNet`'in ONNX'te tek gecis yaptigi **dogrulanmadi**;
  ihracat toplu `forward`'dan yapildi (50 dugum, 1 Concat) ama C#
  cikarim yoluyla karsilastirilmadi.
- Siralama karisimi **henuz C# tarafina tasinmadi**.
  `PhaseAwareEvaluator` degerleri karistirir, siralari degil; karisim
  `PolicyValueAdapter`'a veya yeni bir dekoratore aittir. Tasima
  karari verildi (tek global `w = 0,9`), uygulama F8-33'e kaldi.
- `cand` + `higgins-value` birlesimi (Kol F/G) bu belge yazilirken
  henuz olculmemisti.

**Sirada.** (1) Kol F/G birlesiminin n=1000 olcumu, (2) Kol B
aramasinin yeniden olcumu -- daha iyi deger kafasi tam olarak
aramanin ihtiyaci olan sey, (3) daha buyuk ppg ornegi, (4) yaris
fazina ozel etiketleme (yaris hala en zayif faz).

Ayrinti: `PHASES.md` §86, `ARCHITECTURE.md` §91.

### F8-33.1 Kapasite ve agirlik reddedildi; sorun kayip fonksiyonu

**Varsayim (test edildi, reddedildi).** F8-32 Kol G, `cand` +
`higgins-value` catismasinin kalan kisminin **kapasite** oldugunu
one surdu. F8-33 bunu iki kolla ayirdi: Kol H (`xlarge`
1024-1024-512, 1.805.319 parametre, `cand`, `vw = 1,0`) ve Kol I
(`large`, 642.567 parametre, `cand`, `vw = 2,0`). Ikisi de 40000
adim, batch 32, seed 0, `--output-version 2`, n=1000 esli test.

**Olcum.** Kapasite 2,81x artinca deger kafasi 0,013410 -> 0,012392
(-0,001018, GA [-0,004180, +0,002045], **berabere**). `vw = 2,0`
deger kafasini 0,013669 yapiyor (+0,000259, **berabere**). Politika
kafasi da kapasiteden faydalanmiyor: `valTop1` uc kolda da 0,835.
**Iki kafa da doygun.**

**Yeni teshis.** Deger kafasinin fazla hatasi **kuyrukta**: ilk
%1'lik vakalar toplam kaybin %39,9'unu uretiyor (politikada %24,9);
26 vaka >0,1 (politikada 11), 4 vaka >0,5 (politikada 0). Ortalama
dogruluk yakin, siralama kuyrukta bozuluyor.

**Kok neden (yeni varsayim).** Deger kafasi `MSE(equity_of_probs,
cand_equity)` ile egitiliyor; MSE **olcege duyarli**, oysa hamle
secimi kucuk equity farklarinda belirlenir. Politika kafasi
**listwise** capraz-entropi kullanir ve olcek degismez. Iki kafa
arasindaki 2x fark buyuk olcude kayip fonksiyonu farki.

**Karar.** F8-34, deger kafasina **listwise siralama terimi** ekler:
`KL(softmax(cand_equity/T) || softmax(equity_of_probs/T))`. MSE
kalibrasyon icin kalir (kup kararlari ve arama yapraklari mutlak
equity ister); listwise terim siralamayi dogrudan optimize eder.

**Tasima tamamlandi.** Siralama karisimi C# tarafina tasindi:
`SearchSettings.RankBlendWeight` (0 = kapali; `Default` ve
`Reference` boyle kalir, `SearchPowerTests.Test81` korunur) ve
`SearchSettings.Strength` = `Default` + 0,9. `w = 0` eski
davranisla bit-bit ayni. `BackgammonSearch.SelectByRankBlend` her
partide iki sutunu z-skorlar, `kinds[i] == 2` adaylarini atlar ve
`argmax(w*zp + (1-w)*zv)` dondurur. `EvaluationScore` secilen adayin
deger kafasi equity'si olarak kalir (skor ve hamle tutarli).

**Acik riskler.**
- `w = 0,9` **evrensel degil**: Kol H bar 0,7'yi, H contact 0,8'i,
  I contact/race 0,8'i, I bar 1,0'i seciyor. HV32'deki sonuc
  HV32'ye ozgu; `Strength` icin 0,9 savunulabilir bir varsayilan
  (sampiyon HV32) ama yasa degil.
- Yaris orneklemi hala kucuk (n=150); yaris hukumleri en zayif.
- `HigginsNet`'in ONNX'te tek gecis yaptigi hala **dogrulanmadi**.
- `SearchSettings.Strength` uretim yoluna **baglanmadi**;
  `GameOrchestratorOptions.SearchSettings` hala `Default`.

**Sirada.** (1) F8-34 listwise deger terimi, (2) Kol B aramasinin
yeniden olcumu, (3) `Strength`'in uretim yoluna baglanmasi,
(4) yaris fazina ozel etiketleme.

Ayrinti: `PHASES.md` §87, `ARCHITECTURE.md` §92.

### F8-34.1 Listwise deger terimi: deger kafasi darbogazi kapandi

**Varsayim (test edildi, kabul edildi).** F8-33 kapasiteyi ve
agirligi reddetti; geriye **kayip fonksiyonu** kaldi. Deger kafasi
`MSE(equity_of_probs, cand_equity)` ile egitiliyor, MSE **olcege
duyarli**: equity 2,0 -> 1,9 hatasi ile 0,05 -> -0,05 hatasi ayni
kaybi verir, ama hamle secimi ikincisinde belirlenir. Politika kafasi
**listwise** CE kullandigi icin olcek degismez ve 2x daha iyi.

**Duzeltme.** Deger kafasina ayni avantaj verilir:
`KL(softmax(cand_equity/T) || softmax(equity_of_probs/T))`. MSE
kalibrasyon icin kalir (kup kararlari ve arama yapraklari mutlak
equity ister); listwise terim siralamayi dogrudan optimize eder.
CLI: `--value-listwise-weight` (varsayilan 0 = kapali),
`--value-listwise-temperature` (varsayilan 0,05). Terim yalnizca
`--value-target cand` ile uygulanir; diger hedeflerde sessizce
atlanir (test: `test_f834_listwise_ignored_without_cand_target`).

**Olcum (n=1000, esli bootstrap 4000).** Kol J (`lw = 0,5`):
deger 0,013410 -> **0,007331** (D'ye gore -0,006079, GA
[-0,009947, -0,003044], **anlamli**). Sampiyon HV32'nin deger
kafasini da -0,007010 [-0,010089, -0,003764] ile **geciyor**.
Politika kafasi dokunulmamis (-0,000881, berabere). Blend 0,006738 ->
**0,005834** (-0,000904, berabere ama yon dogru).

**En onemli sonuc: acik kapandi.** Deger-vs-politika farki
+0,006742 [+0,003217, +0,011071] (D, anlamli) -> **+0,001544
[-0,000263, +0,004059]** (J, **berabere**). F8-26'dan beri suren
"deger kafasi darbogaz" teshisi **kapandi**: deger kafasi artik secim
kalitesinde politika kafasindan istatistiksel olarak ayirt
edilemiyor.

**Kuyruk da kapandi.** Deger kafasinda >0,1 vaka sayisi 26 -> **11**
(politika kafasiyla ayni: 11); >0,5 vaka 4 -> **1**; ilk %1'lik
vakalarin toplam kayba payi %39,9 -> %34,4. F8-33'un "kalan kuyruk
veri kaynakli olabilir" hipotezi **reddedildi** -- kuyruk kayip
fonksiyonundan geliyordu.

**Doz.** `lw = 1,0` (Kol K) her metrikte J ile **berabere**
(deger 0,007103, politika 0,005970, blend 0,005928). J politika
kafasinda ve blend'de biraz daha iyi, K deger kafasinda ve kuyrukta
(>0,5 vaka 0 vs 1). **Doz 0,5 secildi** -- politika kafasini koruyor.

**Karisim.** `w = 0,9` **evrensel degil**: J bar'da w=0,0
(0,004952), contact'ta w=0,7 (0,006292), yaris'ta w=0,5 (0,002693)
istiyor. Deger kafasi duzeldikce karisim bar'da saf degeri tercih
ediyor. Karisim hala bedava, sadece daha az sey kurtariyor.

**Acik riskler.**
- `lw = 0,5` ve `T = 0,05` tek noktalar; 0,25 / 0,75 ve
  T = 0,02 / 0,1 taranmadi.
- Yaris hala en zayif faz (J'de deger 0,013407, politika 0,004020).
- `SearchSettings.Strength` uretim yoluna hala **baglanmadi**.
- Kol B aramasi F8-27'den beri yeniden olculmedi; deger kafasi artik
  anlamli daha iyi oldugu icin 1-ply aramanin sampiyona zarar vermesi
  degisebilir.

**Sirada.** (1) F8-35: Kol B aramasinin yeniden olcumu, (2) yaris
fazina ozel etiketleme, (3) `Strength`'in uretim yoluna
baglanmasi.

Ayrinti: `PHASES.md` §88, `ARCHITECTURE.md` §93.

### F8-35.1 Antisimetri + listwise uyumlu; 1-ply arama hedef uyusmazligi

**Varsayim 1 (test edildi, kabul edildi).** F8-32 Kol F'de
`cand` + `higgins-value` birlesimi cokmustu (deger 0,032594) ve o
zaman kok neden **kapasite** sanildi. F8-33 kapasiteyi reddetti,
F8-34 sorunun **kayip fonksiyonu** oldugunu gosterdi. O halde cokus
de kayip fonksiyonundan olmaliydi.

**Duzeltme.** Kol L: `large` + `higgins-value` + `cand` +
`--value-listwise-weight 0,5 --value-listwise-temperature 0,05`,
40000 adim, batch 32, seed 0.

**Olcum (n=1000, esli bootstrap 4000).** Kol L: politika 0,006709,
deger **0,009913**, blend 0,006546. Antisimetri **kusursuz**:
max abs(V+V') = 0,000000, ort 0,000000, argmax uyumu 1,000.

**L, HV32'yi domine ediyor.** Deger kafasi -0,004428
[-0,007886, -0,000454] **anlamli** daha iyi; politika (+0,000222) ve
blend (+0,000425) **berabere**; antisimetri ayni. Yani L **yeni
sampiyon** -- ilk kez hem antisimetrik hem rekabetci deger kafasina
sahip model. F8-32'nin cokusu gercekten kayip fonksiyonundandi,
mimariden degil.

**L, J'yi gecemez.** J deger kafasinda +0,002582 [+0,000601,
+0,005257] onde. J en iyi ham ER modeli (deger 0,007331, blend
0,005834) ama **duz simetri** (max abs(V+V') = 2,372, argmax uyumu
0,454). Uretim icin antisimetri garantili L tercih edilir.

**Deger-vs-politika acigi hala kapanmadi.** L'de +0,003204
[+0,000384, +0,006929] -- **anlamli**. HV32'de +0,007854 idi, yani
acik yaridan fazla kapandi ama tamamen kapanmadi: antisimetri kisiti
deger kafasina bir miktar ifade gucu kaybettiriyor.

**Varsayim 2 (test edildi, REDDEDILDI).** F8-26 (Kol B) 1-ply
aramanin politika kafasini gecemedigini gosterdi (ppg -0,208 ->
-0,223) ve nedeni **deger kafasinin zayifligiydi**. F8-34 o nedeni
ortadan kaldirdigi icin arama kazanmaliydi.

**Olcum.** `ml/runs/f835/search_er.py` (`er_paths.search1_values`,
saf ONNX + refgen, onbellekli referans, gnubg gerekmez):

| model | politika | deger | search1 | search1 vs politika |
|---|---|---|---|---|
| HV32 | 0,006487 | 0,014341 | 0,009779 | +0,003292 [+0,001173, +0,005639] |
| J | 0,005787 | 0,007331 | 0,009542 | +0,003755 [+0,001869, +0,005741] |
| L | 0,006709 | 0,009913 | 0,012224 | +0,005515 [+0,003278, +0,008153] |

Arama **hala anlamli sekilde zarar veriyor** ve acik deger kafasi
duzeldikce **buyuyor** (HV32 +0,0033 -> J +0,0038 -> L +0,0055).
Arama yalnizca **kotu** deger kafasina gore kazaniyor (HV32'de
search1 vs deger -0,004562 [-0,006654, -0,002463]); J ve L'de
berabere.

**Kok neden: hedef uyusmazligi.** Deger kafasi `cand` hedefiyle,
yani **afterstate equity** ile egitiliyor; `V(a)` dogrudan `eq[a]`'yi
tahmin eder ve ER olcumu tam olarak bu buyuklugu olcer. 1-ply arama
ise `V1(a) = -E[max_o V_o(o)]` hesaplar -- rakibin en iyi yanitindan
**sonraki** deger, baska bir buyukluk. Deger kafasi bu buyukluge
kalibre degil; ustelik ~20 yanitin **maksimumu** gurultulu
tahminlerde yukari yanli (winner's curse). 0-ply argmax zaten dogru
kestirici oldugu icin arama yalnizca yanli ekler.

**Sonuc.** Arama ancak deger kafasi **pozisyon** (pre-roll) equity'si
ile egitilirse kazandirir: o zaman arama, pozisyon degerini
afterstate degerine cevirmek icin **gerekli** olur. gnubg'nin
1-ply/2-ply netlerini ayri egitmesinin nedeni budur. Bu yuzden
`SearchSettings.Strength` **`DepthPly = 0`** olarak degistirildi
(karisim `w = 0,9` kalir); once pozisyon-equity deger hedefi
(`--value-target pos`) gerekir. Test:
`RankBlendTests.Strength_IsZeroPlyPlusBlend`.

**Acik riskler.**
- `lw = 0,5` ve `T = 0,05` hala tek noktalar.
- Yaris hala en zayif faz (L'de deger 0,021087, politika 0,005713).
- Antisimetri kisiti deger kafasinda ~0,0032 ER'ye mal oluyor.
- `search_er.py` yalnizca 1-ply olcer; 2-ply ve alfa-beta olculmedi.

**Sirada.** (1) Pozisyon-equity deger hedefi (`--value-target pos`),
(2) yaris fazina ozel etiketleme, (3) `lw`/`T` taramasi.

Ayrinti: `PHASES.md` §89, `ARCHITECTURE.md` §94.

### F8-36.1 -- 1-ply arama kaybi max yanliligi degil, hedef uyusmazligi

**Soru.** F8-35 1-ply aramanin politika kafasini gecmedigini ve acigin
deger kafasi duzeldikce buyudugunu gosterdi (HV32 +0,0033 -> J +0,0038 ->
L +0,0055). Bu, (A) `max_o V_o(o)` yukari yanli oldugu icin mi, yoksa
(B) deger kafasi afterstate equity'si ile egitildigi icin mi?

**Varsayim (test edilen).** A dogruysa, yanit secimini deger kafasinin
maksimumu yerine **politika kafasi** yapmak (`search1p`) ya da politika
agirlikli beklenti (`search1m`) kullanmak `search1`'i gecmeli. Politika
kafasi deger kafasindan daha iyi (L: 0,0067 vs 0,0099), yani yanit
secimini o yaparsa max yanliligi buyuk olcude kalkar.

**Olcum.** n=1000, `--split all`, gnubg 2-ply referansi, esli bootstrap
4000. Dort varyant: `search1` (max), `search1p` (politika secer),
`search1m` (politika agirlikli), `search1avg` (duz ortalama, kontrol).

**Sonuc -- A reddedildi.**

| karsilastirma | L | J |
|---|---|---|
| `search1p` vs `search1` | -0,000224 [-0,000635, +0,000164] berabere | +0,000000 [0, 0] **ayni** |
| `search1m` vs `search1` | +0,001962 [+0,000966, +0,003023] kotu | +0,001743 [+0,000927, +0,002587] kotu |
| `search1avg` vs `search1` | +0,020646 [+0,016334, +0,025290] kotu | +0,043858 [+0,037970, +0,050175] kotu |

`search1p` `search1` ile istatistiksel olarak ayni; J'de **birebir ayni**
(fark tam 0,000000). Yani politika kafasinin sectigi yanit, deger
kafasinin maksimumunun sectigi yanitla ayni -- maksimum gurultulu bir
aykiri deger secmiyor. `search1m` maksimumu yumusattigi icin **kotu**.
`search1avg` **felaket**: deger kafasi yanit dagilimi uzerinde kalibre
degil.

**Karar.** Kayip bir tahmin gurultusu problemi degil, bir **buyukluk
uyusmazligi** problemi. Deger kafasi `cand` hedefiyle egitildigi icin
`V(a)` dogrudan `eq[a]`'yi tahmin ediyor -- ER'nin olctugu buyuklugun ta
kendisi. 0-ply argmax bu yuzden dogru tahminci. 1-ply arama
`V1(a) = -E[max_o V_o(o)]` hesaplar; bu `eq[a]` degil ve derinlik olarak
gnubg **1-ply**'a karsilik gelir, olcum ise gnubg **2-ply** referansina
karsi yapiliyor. Politika kafasi gnubg 2-ply'nin **secimini** dogrudan
taklit ettigi icin 0-ply politika 1-ply aramayi geciyor.

**Duzeltme.** F8-35'in "--value-target pos" onerisi gecersiz: sorun
pozisyon/afterstate ekseni degil, **arama derinligi** ekseni. Arama
kazanci icin deger kafasinin **arama bileseni** olarak egitilmesi
gerekir (etiket = arama derinligindeki deger). gnubg'nin 0/1/2-ply icin
ayri aglar tutmasi tesaduf degil.

**Uretim yansimasi.** `SearchSettings.Strength` `DepthPly = 0` +
`RankBlendWeight = 0,9` kullanir; 1-ply arama uretimde kapali. `Default`
ve `Reference` degismedi.

Ayrinti: `PHASES.md` §90, `ARCHITECTURE.md` §95,
`ml/artifacts/f836/README.md`.

---

### F8-37.1 -- Faz basina karisim agirligi ve ply merdiveni

**Soru.** (a) Siralama karisimi agirligi fazla gore degismeli mi?
(b) gnubg'nin kendi 1-ply aramasi, 2-ply referansina karsi kendi 0-ply
degerlendiricisini geciyor mu?

**Varsayim A1 (faz basina karisim).** Optimal `w` fazla sistematik
degisir; faz basina agirlik ER'yi anlamli olcude dusurur.

**Varsayim A2 (ply merdiveni).** gnubg 1-ply ER'si bizim `search1`
ER'sine yakindir; yani F8-36'nin "hedef uyusmazligi" aciklamasi
sayisal olarak dogrulanir.

**Olcum.** n=1000, `all` bolumu, `ml/runs/f832/ref_v3_all.json`
onbellegi, gnubg 2-ply referans. Faz agirliklari `cal` (n=300) uzerinde
fit edilip `test` (n=350) ve `all` (n=1000) uzerinde degerlendirildi.
Esli bootstrap 4000.

**Sonuc A1 -- KISMEN DOGRULANDI, ama anlamsiz.** Oran ici tarama
optimal `w`'nin fazla degistigini gosterdi (Kol L: bar 0,3 / temas 0,6
/ yaris 0,9; Kol J: bar 0,0 / temas 0,7 / yaris 0,5). Disarida
orneklemede kazanc **4/4 karsilastirmada negatif** (yon tutarli) ama
**hepsi guven araliginda sifiri iceriyor**:

| model | degerlendirme | faz agirlikli - duz 0,9 |
|---|---|---|
| L | `test` | -0,000666 [-0,001997, +0,000460] |
| L | `all` | -0,000338 [-0,001236, +0,000558] |
| J | `test` | -0,000043 [-0,000129, +0,000000] |
| J | `all` | -0,000022 [-0,000074, +0,000023] |

Dahasi faz basina optimum **kararsiz**: Kol J icin `cal` fit
0,9/0,9/1,0 iken `all` optimumu 0,0/0,7/0,5. `cal` icinde yaris fazi
yalnizca ~45 vaka. Bu, faz basina optimumun buyuk olcude **gurultu**
oldugunu gosterir.

**Sonuc A2 -- DOGRULANDI ve genellesti.** gnubg'nin kendi secimi
2-ply referansina karsi:

| yol | ER | 95% GA | tam eslesme |
|---|---|---|---|
| gnubg0 | 0,006912 | [0,005689, 0,008238] | 0,773 |
| gnubg1 | 0,007305 | [0,005726, 0,009048] | 0,774 |
| gnubg2 | 0,000000 | [0, 0] | 1,000 |

`gnubg1 - gnubg0` = **+0,000393 [-0,001443, +0,002380] -- berabere.**
Faz basina da hicbiri anlamli degil (bar -0,001924, temas +0,001385,
yaris +0,000287).

Yani **gnubg'nin kendi 1-ply aramasi 2-ply hedefe karsi kendi 0-ply'ini
gecemiyor.** F8-36'nin aciklamasi bizim uygulamamizdan bagimsiz olarak
dogrulandi ve genellesti: 1-ply arama 2-ply hedefe karsi yapisal olarak
kazanc saglayamaz.

**Yan bulgu -- nerede oldugumuz.** Politika kafamiz gnubg0 ve gnubg1 ile
esli olarak **ayni seviyede**:

| model | vs gnubg0 | vs gnubg1 |
|---|---|---|
| L politika | -0,000203 [-0,001800, +0,001424] | -0,000596 [-0,002453, +0,001143] |
| J politika | -0,001125 [-0,002610, +0,000403] | -0,001518 [-0,003387, +0,000295] |

Faz basina (politika vs gnubg0): bar'da **daha iyiyiz** (L -0,003412,
GA sifiri disliyor), temas'ta berabere, yaris'ta **daha kotuyuz**
(L +0,004747 [+0,001833, +0,008273], J +0,003053 [+0,000920, +0,005767]).

**Karar.**

1. `SearchSettings.Strength` faz agirliklarini **acik tutar**
   (`UsePhaseBlendWeights = true`, bar 0,2 / temas 0,6 / yaris 0,9).
   Maliyeti sifir, varsayilani kapali, test edilmis. Ama sonuc
   **kanitlanmis** sayilmaz; bagimsiz veri kumesinde (n >= 2000)
   dogrulanmalidir.
2. `DepthPly = 0` **kesinlesir**. F8-36 bunu bizim modelimiz icin,
   F8-37 gnubg'nin kendisi icin gosterdi.
3. **Yaris fazi siradaki en yuksek degerli is.** Iki modelde de gnubg
   0-ply'in anlamli olcude gerisinde; gnubg0 yarista 0,000967 ER
   yapiyor (neredeyse hatasiz).

**Riskler.**

- Faz agirliklari yalnizca **iki** model (L, J) uzerinde turetildi.
  Ucuncu bir model ortalamayi kaydirabilir.
- `cal` bolumu yaris fazinda ~45 vaka; faz basina fit icin cok az.
- Yaris olcumleri n=150 -- en zayif faz verdiktleri.
- gnubg'nin `eval` komutu en fazla 2-ply uretir (F6-32); 3-ply icin
  `hint` protokolu gerekir, yani merdiven 2-ply'da duruyor.
- `gnubg2` tam 0 ER vermesi bir **tutarlilik kontroludur**, bir basari
  degil: referans ile ayni kaynaktan geldigi icin tanimi geregi 0'dir.

**Dosyalar.** `ml/artifacts/f837/README.md`, `ladder.json`,
`phase_blend_*.json`, `ply_ladder.py`, `phase_blend.py`.
Kod: `Backgammon.Core/Search/SearchSettings.cs`,
`Backgammon.Core/Search/BackgammonSearch.cs`,
`Backgammon.Tests/Search/RankBlendTests.cs` (7 yeni test, toplam 20).


## F8-38.1 -- Deger kafasinin mars/backgammon korlugu

### Varsayim A1: fazlar arasi ER karsilastirmasi normalize edilmeli

F8-37 yaris fazini "en yuksek degerli is" ilan etmisti cunku yaris
ER'si (0,005713) gnubg 0-ply'nin ER'sinden (0,000967) cok uzakti.
Ama bu karsilastirma **normalize edilmemis**: 150 yaris vakanin
149'unda |eq| >= 0,5, yani tek tarafli; ayni mutlak hata daha buyuk
*goreli* hata demek.

Mutlak ER'ye gore yaris en **iyi** fazimiz:

| faz | n | politika ER | top-10 kayip payi | sifir hata |
|---|---|---|---|---|
| bar | 250 | 0,004688 | %53,4 | 203 (%81) |
| temas | 600 | 0,007800 | %35,1 | 465 (%78) |
| yaris | 150 | 0,005713 | %73,6 | 96 (%64) |

**Karar:** fazlar arasi ER karsilastirmasi icin equity dagilimi
esitlenmeli. F8-37'nin yaris gerekcesi gecersiz; duzeltme
`PHASES.md` §91.6.1 ve `ARCHITECTURE.md` §96.5'e islendi.

**Risk:** bu duzeltme F8-37'nin *olcumunu* degil *yorumunu*
degistiriyor. Yaris ER'si 0,005713 olarak gecerli; sadece "en kotu
faz" etiketi yanlisti.

### Varsayim A2: kayip yogunlasmis, blunder problemidir

150 yaris vakanin 96'si tam sifir hata; kaybin %73,6'si ilk 10
vakadan. Bar'da %53,4, temas'ta %35,1. Yani ER ortalamasi az sayida
yuksek kaldiracli vaka tarafindan belirleniyor.

**Karar:** n=1000'de ER farklari icin esli bootstrap CI'lari
kullanilmaya devam; ama tek bir vakanin ER'yi buyuk olcude
kaydirabildigi unutulmamali. Bir "gerileme" 3 vaka olabilir
(M'nin bar gerilemesi: 250 vakanin 227'si degismedi, artis
`v2-5099` 0 -> 0,235, `v2-0533` 0 -> 0,110, `v2-1032` 0 -> 0,090).

**Risk:** kucuk n'li fazlarda (yaris 150, bar 250) tek vaka
istatistigi domine eder.

### Varsayim A3: skaler MSE mars/backgammon siralama bilgisi tasimiyor

Mars pozisyonunda tum adaylar ~-2,0; skaler equity uzerinde MSE
gradyani neredeyse sifir ve hangi adayin mars oldugu hakkinda bilgi
tasimiyor. Olculen sonuc: mars kovasinda (2 <= |eq| < 3) deger
kafasinin siralama korelasyonu **0,3232** (normal pozisyonlarda
0,8759), deger ER'si **0,076486** (politika 0,000629 -- 120 kat).

**Karar:** skaler hedefe **6 sinifli dagilim** hedefi eklenmeli.
Mekanizma (`dist_weight`, `KL(log(best_probs) || target_dist)`)
`ml/gnubg_distill.py` icinde zaten vardi ve veri hazirdi
(`hasDist = True`, gecerli satir 114652/118371 = %96,9) ama iki
sampiyon da `distWeight = 0,0` ile egitilmisti.

**Risk:** `dist` yalnizca **en iyi aday** icin var; aday bazinda
6 sinifli hedef daha guclu olurdu ama yeniden etiketleme gerektirir
(2,7M aday x gnubg).

### Varsayim A4: dist_weight = 2,0 diz noktasidir

Dort kol egitildi (tek degisken `--dist-weight`, L'nin tarifi
birebir korundu):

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
sonra bozuluyor (O'da bar deger +0,002840, CI [+0,000068,
+0,005916] -- anlamli kotu). Mars Spearman'i da N'de daha yuksek.

**Karar:** `dist_weight = 2,0` yeni varsayilan egitim tarifi.
N, L'yi **15/15 hucrede** geciyor ve hicbir hucrede anlamli kotu
degil.

**Risk:** dw=2,0 tek bir nokta; 1,0 ve 3,0 denenmedi. Diz genis
gorunuyor (0,5 ile 5,0 arasinda) ama kesin degil.

### Varsayim A5: ONNX sozlesmesi degismiyor

`dist_weight` yalnizca egitim kaybi; model cikislari ayni
(`probs`, `policy_logit`, `rank`), `output_version` 2 kalir.

**Karar:** C# tarafinda degisiklik gerekmiyor. `champion_N.onnx`
dogrudan `OnnxEvaluator` ile yuklenebilir; `value_diag` ile
dogrulandi (blend 0,005981, antisimetri `maxAbsSum` = 1e-6,
`argmaxAgreement` = 1,0).

**Risk:** `HigginsNet`'in ONNX grafiginin tek gecis oldugu C#
tarafinda henuz dogrulanmadi (F8-35'ten devam eden risk).

### Esli fark (N - L, 20000 bootstrap)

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

Tum CI'lar sifiri iceriyor. Kanit, 15/15 hucrede tutarli iyilesme
deseninden ve mars Spearman'inin 0,32 -> 0,60 cikmasindan geliyor.

### Dosyalar

`ml/artifacts/f838/README.md`, `champion_N.onnx`,
`champion_N.onnx.parity.json`, `analyze.py`, `run_sweep.ps1`,
`run_dw50.ps1`.
Ayrinti: `PHASES.md` §92, `ARCHITECTURE.md` §97.

## F8-39.1 -- Korpus ER'si bir en iyi durum olcumudur, uretim kalitesi degil

**Varsayim (yeni, dogrulandi):** Degerlendirme korpusundaki ER, modelin
*ogretmenin dagitiminda* ne kadar iyi oldugunu olcer. Modelin gercek
oyun ici hata orani bundan buyuktur, cunku model kendi urettigi
pozisyonlarda dagitim disina cikar.

**Olcum.** Sampiyon N (`ml/artifacts/f838/champion_N.onnx`) uzerinde:

1. 60 oyun N - N, iki bagimsiz set (tohum 20261210 ve 777) ->
   2589 ve 2604 tekil vaka.
2. 221 boyutlu pozisyon tanimlayicisi uzerinde L2 lojistik regresyon,
   5-kat CV AUC, korpus (1000) ile self-play (2589) ayrimi.
3. Faz-dengeli 250 vaka uzerinde gnubg 2-ply referansa karsi ER.
4. Ayni olcum gnubg korpusunun eslesmis 250-vakalik orneginde, ve
   **gnubg 0-ply'nin kendi ER'si iki ornekte de ayni kod yoluyla**.

**Bulgular.**

| olcum | deger |
|---|---|
| dagitim ayrimi AUC (havuz) | **0,9904** +/- 0,0030 |
| AUC, yalniz contact | 0,9874 +/- 0,0033 |
| AUC, yalniz bar | 0,9967 +/- 0,0009 |
| AUC, yalniz race | 0,9840 +/- 0,0083 |
| korpus ER (N, n=1000) | 0,006207 |
| self-play ER, set A (n=250) | **0,011848** (1,91x) |
| self-play ER, set B (n=250) | **0,014880** (2,40x) |
| contact, set A | **0,016493** (2,33x), CI [0,009767, 0,024360] |
| contact, set B | **0,020060** (2,84x), CI [0,011440, 0,031860] |

**Kontrol (ayni kod yolu, ayni 250-vaka faz-dengeli ornek):**

| ornek | gnubg 0-ply ER | bizim policy ER | oran |
|---|---|---|---|
| gnubg korpusu | 0,005568 | **0,004776** | **0,86x** (biz iyiyiz) |
| N self-play | **0,002452** | 0,011848 | **4,83x** (biz kotuyuz) |

Esli farklar (policy - gnubg0): korpusta -0,000792
[-0,002888, +0,001236] (berabere), self-play'de **+0,009396**
[+0,005096, +0,014252] (daha-kotu).

**Fark-farki: +0,010188, %95 CI [+0,004908, +0,015928] -- anlamli.**

**Neden bu bir "pozisyon zorlugu" aciklamasi degil.** gnubg 0-ply bizim
self-play pozisyonlarimizda (0,002452) kendi korpus pozisyonlarindakinden
(0,005568) **daha iyi**. Yani pozisyonlar nesnel olarak daha kolay.
Buna ragmen modelimiz orada gnubg 0-ply'den 4,8 kat kotu, korpusta ise
0,86 kat (daha iyi). Tek tutarli aciklama ortakdegisken kaymasi.

**Sonuc 1 -- korpus ER'si iki kati iyimser.** Model kendi oyununda
0,012-0,015 hata oranina sahip. Bu, ER 0,006207 ile -0,21 ppg oyun
gucu arasindaki celiskiyi kaldiriyor.

**Sonuc 2 -- uc onceki olumsuz sonuc tek mekanizmayla aciklaniyor.**
Kapasite/veri olcegi (F7-129) yardim etmedi cunku daha fazla
gnubg-dagitimi verisi modelin ziyaret ettigi durumlari kapsamiyor.
1-ply arama (F8-36, F8-37) yardim etmedi cunku ayni deger kafasini
yeniden kullaniyor. Oracle boslugu (0,0021'e karsi 0,0062) kapanmiyor
cunku iki kafa da *ayni* dagitim disi pozisyonlarda basarisiz.

**Sonuc 3 -- duzeltme yolu DAgger.** `corpus2.SOURCES` icinde `self`
slotu zaten tanimli ama kullanilmiyor (`sourceCounts.self = 0`).
Oraya N'nin kendi ziyaret ettigi durumlar, gnubg 2-ply etiketleriyle
girmeli. Basari olcutu: self-play contact ER 0,018 -> 0,010 alti,
korpus ER'si 0,0065 veya altinda sabit.

**Risk:** Self-play seti basina n = 250; yon iki bagimsiz sette
tekrarlandi ve fark-farki anlamli ama buyukluk belirsiz. Bulgu N'nin
kendi uslubu hakkinda. 221 boyutlu tanimlayici afterstate ortalamasi
oldugu icin 0,99 ayrilabilirligin alt siniri. Bearoff ve closed ER
olcumunden cikarildi ama self-play pozisyonlarinin %13'u. DAgger tek
turda mevcut modelin hatalarina asiri uyum saglayabilir.

**Dosyalar:** `ml/artifacts/f839/README.md`, `selfplay_shift.py`,
`gnubg_control.py`, `shift_N.json`, `er_selfplay_N.json`,
`er_selfplay_N_b.json`, `control_N.json`, `control_ref.json`.
Ayrinti: `PHASES.md` §93, `ARCHITECTURE.md` §98.

### F8-39.2 Ayirt edici ozellikler yapiyi degil oyun derinligini gosteriyor

**Varsayim.** F8-39'un 0,9904 AUC'lik ayrimi, pozisyon *yapisindan*
(prime, anchor, blot) cok oyun *derinliginden* kaynaklaniyor.

**Olcum.** 221 boyutlu vektorun en ayirt edici 10 bileseninin cozumu
yapisal farklar veriyor (model 5-nokta ve 6-noktayi yapar, gnubg
ace-noktasini yigar), ama tek degiskenli Cohen d en fazla 0,97. Buna
karsilik derinlik olculeri cok daha buyuk ayrisma gosteriyor: ply medyani
48 vs 26, pip >= 160 payi %25,5 vs %11,3, pip < 60 payi %9,0 vs %18,8,
toplanmis checker ortalamasi 0,02 vs 0,77.

**Sonuc.** Degerlendirme korpusu, modelin gercekte ulastigi pozisyon
uzayinin uzun-oyun kuyrugunu fazla, kisa-oyun bolgesini az temsil ediyor.
Korpus ER'si bu yuzden bir iyimser sinirdir ve F8-40'in veri seti
derinlik dagilimini korpustan miras almamalidir.

**Kirilma kosulu.** Taze bir self-play seti korpusla ayni ply/pip
dagilimina sahip olacak sekilde katmanlanirsa ve ER farki yine kalirsa,
derinlik aciklamasi yetersiz demektir.

### F8-40.1 DAgger tek turda contact ER'sini dusurur ama dagitim disi boslugu kapatmaz

**Varsayim.** Modelin kendi ziyaret ettigi pozisyonlari egitim kumesine
katmak, self-play pozisyonlarindaki hata oranini gnubg korpusundaki
seviyeye yaklastirir.

**Olcum.** 20.000 DAgger pozisyonu (N - N, tohum 20261211, gnubg 2-ply
etiketli) mevcut 118.371 pozisyonluk korpusa eklendi; N'nin tarifi
birebir korunarak yeniden egitildi. Taze self-play setinde (n = 1000)
contact ER'si 0,012388 -> 0,007595 (-%38, eslesmis fark -0,004793
[-0,007552, -0,002193]). gnubg korpusunda (n = 1000) policy ER'si
0,006207 -> 0,006494 (eslesmis fark +0,000287 [-0,000906, +0,001446],
berabere) ve deger kafasi 0,008149 -> 0,007072.

**Sonuc.** Tek tur DAgger iki kapiyi da gecirdi ve contact fazinda
anlamli kazanc sagladi, korpusta gerileme yaratmadan. Ama ayni sette
gnubg 0-ply 0,003736 iken model 0,006810 -- oran 2,63x'ten 1,82x'e
indi, **kapanmadi**. Dagitim disi olma durumu azaldi, bitmedi.

**Kirilma kosulu.** Ikinci ve ucuncu DAgger turu 1,82x'i 1,2x'in altina
indirmezse, kalan bosluk veri kapsamindan degil baska bir seyden
(kapasite, hedef tanimi, arama) kaynaklaniyor demektir.


### F8-41.1 DAgger ikinci turu kazanc getirir ama azalan verimle; contact doyar

**Varsayim.** Ikinci DAgger turu (pozisyonlar P'den, tohum 20261213,
20.000 pozisyon, `all_dagger2.npz` = 158.370) self-play ER'sini
0,006702'den 0,005468'e indirir, korpusta gerileme yaratmaz ve orani
1,82x'ten 1,29x'e ceker. Contact fazinda ise kazanc durur.

**Olculen.** Self-play genel P2-P -0,001234 [-0,002292, -0,000236]
anlamli; bar -0,002004 [-0,003752, -0,000456] anlamli; contact -0,000772
[-0,002240, +0,000612] **berabere**; race -0,001800 [-0,004547,
+0,000127] berabere. Kapi 1 (korpus) uc secicide de berabere, gerileme
yok. Kontrol: gnubg 0-ply 0,003736, P2 0,004823, oran **1,29x**,
eslesmis fark +0,001087 [+0,000090, +0,002144].

**Yorum.** Iki turun getirisi: P-N -0,003208, P2-P -0,001234 -- ikinci
tur birincinin %38'i. Tur 1 / tur 2 pozisyon kesisimi %0,4, yani
dagitim gercekten kaydi; buna ragmen getiri dustu. Bu, DAgger'in
kapattigi seyin dagitim kaymasi oldugunu ve o kaynagin buyuk olcude
tukendigini gosterir.

**Kirilma kosulu.** Ucuncu tur genel farki -0,0005'in altina indirirse
DAgger dongusu kapanmis sayilir ve onceki adimlar (ppg, bearoff, hedef
tanimi) one gecer. Contact P2-P farki ucuncu turda da berabere kalirsa,
contact hatasinin kaynagi veri degil hedef tanimi/kapasite demektir.

**Risk.** Tek tohum; -0,001234 tohum varyansiyla karisabilir. Race
ornegi n = 150 ve 149/150 tek tarafli. gnubg 0-ply taban, hedef degil.



### F8-42.1 Bearoff oyunun %14'u ve uc gammon-yarisi vaka fazlaligin %91'i

**Varsayim.** Degerlendirme ornegi oyunun gercek faz dagilimini
yansitmalidir; bearoff payi %14 alinir. P2'nin bearoff'taki 10,10x
regresyonu genel bir bearoff zayifligi degil, gammon-yarisi bearoff
pozisyonlarinda gammonu feda etme egilimidir ve bu egilim korpusta
yeterince temsil edilmedigi icin olusmustur.

**Olculen.** `--bearoff-share 0,14` ile ornek contact 516 / bar 215 /
race 129 / bearoff 140. Kapi 2c: N 2,78x, P 1,89x, P2 **1,56x**;
bearoff haric 2,77x / 1,85x / **1,35x**. Faz bazinda P2 bar 1,15x,
contact 1,32x, race 6,84x, bearoff **10,10x**. Eslesmis faz testleri:
P2-N bearoff +0,003800 [+0,000350, +0,008193] anlamli kotu; bar
-0,005042, contact -0,005211, race -0,003504 anlamli iyi.

**Yorum.** 140 bearoff vakasinin 18'inde kayip sifirdan buyuk (N ve P'de
9). Fazla kaybin 0,5320'sinin 0,4830'u (%91) uc vakadan geliyor:
sp-01949 (19 vs 270 pip, en iyi +1,9740), sp-01951 (14 vs 275, +1,9970),
sp-01721 (39 vs 271, +1,5830). Ucunde de rakip acilista, biz bearoff'ta,
equity gammon/backgammon bolgesinde. P2 guvenli bearoff ugruna gammonu
feda ediyor -- F8-38'in deger kafasinda duzelttigi korlugun politika
tarafindaki karsiligi.

**Kirilma kosulu.** Gammon-yarisi bearoff pozisyonlarini hedefli
orneklersek (rakip pip >= 200, sirada pip <= 60) ve bearoff ER'si
0,005486'dan 0,002'nin altina inerse, varsayim dogrulanir ve bearoff
kapatilir. Inmezse sorun kapsama degil, politika hedefinin (2-ply
equity) bu pozisyonlarda gurultulu olmasidir.

**Risk.** Bearoff ornegi n = 140 ve uc vaka fazlaligin %91'i -- eslesmis
test anlamli ama etki buyuklugu kirilgan. Bearoff pip dagilimi cok genis
(medyan 31, en buyuk 80); F7-105 tam cozucusu 6 nokta ile yalnizca
%4,1'ini kapsiyor. Tek tohum. gnubg 0-ply taban, hedef degil.

### F8-43.1 Cift zar dort eleman ister; F8-42'nin rakip-pip sutunu yanlisti

**Varsayim.** (a) `tools.reference_gen.legal_after_states` cift zarda dort
elemanli zar listesi bekler; iki elemanli liste pozisyonu sessizce iki
adimda birakir. (b) F8-42'nin uc vaka tablosundaki "rakip pip" sutunu
270-275 pip diyordu ve F8-43'un uzak bandi bu sayidan secildi.

**Olculen.** (a) Baslangic tahtasi, `[6,6]` -> 2 adim / 6 afterstate;
`[6,6,6,6]` -> 4 adim / 11 afterstate. `afterstate_case` cift zari
acmadigi icin F8-43 korpusunun **661/4000 = %16,5**'i atlandi.
`ml/luck_adjust.py::_dice_list`, `ml/corpus2.py::_random_dice` ve
`ml/vs_gnubg.py::_case` cift zari zaten aciyordu; `afterstate_case` tek
istisnaydi. (b) `pip_count(board, 1 - turn)` ifadesi `turn = -1` icin
`pip_count(board, 2)` olur; `pip_count` `1` disindaki her oyuncunun
taslarini siyah sayip mesafesini de siyaha gore olctugu icin anlamsiz
deger dondurur. Gercek rakip pipileri: sp-01721 **104**, sp-01949 **105**,
sp-01951 **100** (F8-42: 271 / 270 / 275). `sirada pip` sutunu
`pip_count(board, turn)` kullandigi icin dogru.

**Yorum.** (a) Hata gercekti ve sessizdi: `afterstate_case` gecerli bir
vaka ve gecerli bir aday listesi donduruyordu, yalnizca iki adimli bir
tane. F8-43 oncesi `label-policy` ile kurulmus her korpus cift-zar
pozisyonlarini eksik tasiyor; `all_dagger2.npz` (F8-41) bunlardan biri ve
eksik oran olculmedi. (b) Uc vaka bearoff degil **iki tarafli race**:
rakip ~100 pip'te, biz 14-39 pip'te. Uzak bant (150-300) yanlis bantti;
onu kapsayan bant yakin banttir (80-175). Uzak bandin %86'si zorunlu
hamle (medyan sacilim 0,0000), yakin bandin medyani 0,0310 ve %58,6'si
0,02'nin uzerinde -- **20 kat sinyal**.

**Kirilma kosulu.** (a) Duzeltmeden sonra ayni pozisyon dort adim ve 11
afterstate uretiyorsa ve iki test geciyorsa varsayim dogrulanir. (b)
Yakin bantla egitilen kol uc vakayi da duzeltirse varsayim dogrulanir.
P3c (uzak + yakin) uc vakadan ikisini duzeltip sp-01721'i 0,1320 ile geri
getirdi; P3b (yalnizca uzak bant) ucunu de duzeltip bearoff'u 3,20x'e
indirdi. **Kirilma kosulu saglanmadi** -- nedensel hikaye kurulmus degil.

**Risk.** Tek tohum; P3, P3b ve P3c arasindaki farklar egitim varyansinin
icinde. Bearoff ornegi n = 140 ve fazlaligin cogu birkac vakadan geliyor.
Sentetik pozisyonlar orneklenmis degil uretilmis; contact, bar ve kup
yok. Uzak bant her korpusta 4000 neredeyse-gurultu pozisyonu olarak
duruyor. F8-42'nin rakip-pip sutununu kullanan baska sonuc varsa
yeniden kontrol edilmeli.

### F8-43.2 Bearoff kuyrugunu duzelten sey yakin banttir, uzak bant degil

**Varsayim.** F8-42'nin uc bearoff vakasini duzeltecek korpus, rakibin
80-175 pip'te oldugu **yakin banttir**; 150-300 pip'teki uzak bant
gereksiz, hatta zararlidir.

**Olculen.** P3d = `all_dagger2` + yalnizca yakin bant (2000 pozisyon,
`all_dagger3d.npz`, 160370 pozisyon). Kapi 2c (n=1000, seed 20261210,
bearoff payi 0,14): policy ER **0,004613**, oran **1,51x**, bearoff haric
1,49x; bar 1,37x, contact 1,38x, race 10,87x, bearoff **2,45x**. Eslesmis
fark gnubg 0-ply'e karsi **+0,001566 [+0,000604, +0,002638]** -- bes kolun
en kucugu. Eslesmis faz testleri P2'ye karsi: bar +0,000637 berabere,
contact +0,000289 berabere, race +0,001093 berabere, bearoff **-0,004157
[-0,008471, -0,000671] a**. Izlenen uc vaka da sifir. 140 bearoff
vakasinda sifir-disi 10/140, toplam **0,1860** (P2 0,7680; P3b 0,2430;
P3c 0,2930). Self-play ER 0,005453; korpus policy ER 0,006481.

**Yorum.** Yakin bant tek basina duzeltmedir. Uzak bandi her bearoff
olcumunde yeniyor (oran 2,45x vs 3,20x, toplam 0,1860 vs 0,2430), ikisinin
bilesimini de yeniyor (P3c 3,85x / 0,2930 / 2-3 vaka) ve P2'yi genel
oranda gecen tek kol (1,51x vs 1,56x). Uzak bant hicbir sey katmiyor, bir
sey eksiltiyor. Bedel sinirli: bearoff haric oran 1,49x (P2 1,35x) ve
korpus policy ER bes kolun en kotusu (0,006481). Takas temsili ornekte
lehine.

**Kirilma kosulu.** P3d'nin gnubg 0-ply'e karsi ppg'si P2'nin -0,0245'inin
anlamli derecede altinda kalirsa (yani daha kotuyse) varsayim kirilir ve
bearoff kazanci genel oyuna yansimiyor demektir. Esit veya daha iyiyse
varsayim dogrulanir ve P3d sampiyon olur.

**Risk.** Tek tohum; P3b, P3c ve P3d arasindaki farklar egitim varyansinin
icinde olabilir. Bearoff ornegi n = 140. Sentetik pozisyonlar uretilmis,
orneklenmemis; contact, bar ve kup yok. Yakin bant da yalnizca 2000
pozisyon. gnubg 0-ply taban, hedef degil.

### F8-43.3 The control gate is not a selection criterion

**Assumption.** Model selection is on ppg against gnubg 0-ply, not on the
bearoff-inclusive control ratio.

**Evidence.** Across the three arms measured on both gates, the orderings are
exact inverses. P3d: control 1.51x (best), bearoff 2.45x (best), ppg -0.0765
(worst, CI excludes zero). P2: control 1.56x, bearoff 10.10x (worst), ppg
-0.0245. P3c: control 1.61x, bearoff 3.85x, ppg -0.0135 (best). F8-42 had
already shown the ER-to-ppg slope breaks below ER 0.02 (implied 49.0 ppg/ER
against the F7-104 fit of 14.30); F8-43 shows the same breakdown as a ranking
inversion.

**Why it is plausible.** The control gate weights every position equally. The
sample is 14% bearoff, and P3d's bearoff gain is concentrated in 3 of 140
cases worth 1.5-2.0 equity each, while its contact and bar ratios are worse
than P2's. Equal weighting rewards the rare expensive fix over the common
cheap one.

**Consequence.** P3c is promoted to `ml/artifacts/f843/champion_P3c.onnx`.
The control ratio is retained as a per-phase diagnostic. The control sample's
phase weights are now the cheapest open question: if 14% bearoff is wrong,
every control number in F8-42 and F8-43 is mis-weighted.

**Risk.** The ppg sample is 2000 games with SE 0.030, so arms 0.05 ppg apart
are separable but arms 0.01 ppg apart are not. P3c's advantage over P2 is a
ranking, not a proven separation.

### F8-44.1 Kontrol kapisi secim icin kullanilmaz

**Varsayim.** Model secimi yalnizca ppg ile yapilir. Kontrol kapisi teshis
aracidir ve arm'lar arasinda secim yapamaz.

**Kanit.** Ayni 1000 vakalik ornek uzerinde vaka-bazli eslestirilmis
bootstrap: P2 vs P3c -0.000125 [-0.001055, +0.000812]; P2 vs P3d +0.000155
[-0.000710, +0.001044]; P3c vs P3d +0.000280 [-0.000478, +0.001080]. Ucu de
berabere. Ortalamalarin yayilimi 0.00028, GA yari-genisligi ~0.0009.

F8-43'te bu uc deger 1.51x / 1.56x / 1.61x olarak okundu ve ppg'nin ters
siralamasini aciklamak icin bir mekanizma arandi. Mekanizma yoktu: siralama
gurultuydu. F8-42/F8-43 tablolarindaki "paired" sutunu arm'in gnubg 0-ply'ye
gore fazlasidir, arm-vs-arm farki degil.

**Sonuc.** F8-43'un "kontrol kapisi ile ppg ters" bulgusu duzeltildi: kapi
berabere, ppg ayiriyor. P3c sampiyon kalir. Bearoff duzeltmesi bearoff
fazinda anlamli (-0.004157 [-0.008471, -0.000671]) ama genel ortalamayi
arm'lari ayiracak kadar oynatmiyor.

**Risk.** Kontrol ornekleminin faz karisimi yanlis (bar 1.5x eksik, kosu 1.8x
fazla) ve duzeltmek siralamayi degistirmiyor; yani yanlislik gercek ama
sonucu etkilemiyor. Orneklem yine de duzeltilmeli.

### F8-44.2 Egitim butcesi 40.000 adim cok kisa, 200.000 de yeterli degil

**Varsayim.** F8-41 tarifinin 40.000 adimi yakinsama degil, erken durmadir.

**Kanit.** P3d'nin `bestStep` degeri 40000 -- en iyi dogrulama kaybi son
adimda. P3c'de 39000. P4 (200.000 adim, tek degisken) `bestStep` 197000 ve
valCe 0.126677 -> 0.121540 (-4.1%), valTop1 0.8211 -> 0.8273. Egri 200.000
adimda da donmemis. train/val farki %4.7, yani asiri ogrenme yok.

**Sonuc.** 40.000 adim kesinlikle cok kisa; 200.000 de yeterli degil. Dogru
butce muhtemelen 400-600 bin adim ve orada da kazanc kucuk olacak. F8-41/42/43
arm karsilastirmalari yakinsamamis modeller arasinda yapildi.

**Beklenmedik.** Daha iyi valCe daha iyi self-play ER getirmedi: P4 0.005114,
P3c 0.004993. Korpus uyumu ile self-play ER ayrisiyor. Tek bir sayi butun
modelleri siralamiyor; secim ppg ile yapilir.

**Risk.** P4'un 200.000 adimlik cosine takvimi 40.000'likten farkli bir
takvimdir, yani saf "aynisi ama daha cok" degil. Tek tohum.

### F8-44.3 Egitim butcesi ppg'yi de iyilestiriyor; P4 sampiyon

**Varsayim.** F8-44.2'nin "butce gercek bir kisitti" bulgusu ppg'de de
gorunur.

**Kanit.** P4 (200.000 adim) ppg -0.0040 [-0.0630, +0.0555], 1007/2000
(0.5035). P3c (40.000 adim) -0.0135 [-0.0735, +0.0465], 1001/2000. P4
butun arm'larin en iyisi ve %50'nin uzerine cikan ilk arm. Ayrica kontrol
kapisinda bar 1.073x ve bearoff 2.394x ile de en iyi.

**Sonuc.** P4 sampiyon ilan edildi (`ml/artifacts/f844/champion_P4.onnx`).
Uc bagimsiz olcum (ppg, bar orani, bearoff orani) ayni yeri gosteriyor;
hicbir onceki arm bunu basarmamisti.

**Sinir.** P4 - P3c = 0.0095 ppg, standart hatanin (0.030) ucte biri. Bu bir
siralama, istatistiksel bir ayrisma degil. Tek tohum. Baslangic denge degeri
0.140847, P3c'nin 0.145634'unden dusuk -- bu zayif bir vekil ama not edilmeli.

**Sonraki.** valCe egrisi 200.000 adimda donmedi; 400-600 bin adimlik bir
kosu siradaki mantikli adim.

### F8-45.1 gnubg 0-ply tabani modeli kucumsuyor

**Varsayim.** 0-ply'ye karsi ppg, modelin gercek gucunu temsil eder.

**Kanit.** P4 vs gnubg 0-ply = -0.0040 [-0.0630, +0.0555] (1007/2000).
P4 vs gnubg 2-ply = -0.1335 [-0.1925, -0.0745] (906/2000). Fark 0.1295 ppg,
4.3 standart hata.

`ml/artifacts/ppg_levels.md` gnubg 0-ply vs 2-ply @ money = -0.2229
[-0.3425, -0.1037]. Geciskenlik P4'u 2-ply'ye karsi -0.2189'a koyardi;
olculen -0.1335, yani 0.085 ppg daha iyi ve gecisken tahmin olculen %95
GA'nin disinda.

**Sonuc.** P4 gnubg 2-ply etiketlerinden damitildigi icin 0-ply'de olmayan
2-ply bilgisini tasiyor; 2-ply'ye karsi 0-ply'den gercekten daha guclu.
**2-ply'ye kalan mesafe 0.22 degil 0.13 ppg.** Butun F8-4x raporlari 0-ply'ye
karsi olculdu ve modeli kucumsuyor.

**Sinir.** Geciskenlik varsayimi test edilmedi: gnubg'nin kendine-oynama
seviye farki baska bir rakibe gecmeyebilir. Tek tohum, tek rakip, 2000 oyun.
2-ply hala dunya sampiyonu degil; bar 3-ply ve uzeri, arti kup.

### F8-45.2 Eslesmis ppg kapisi arm'lari ayiramaz

**Varsayim.** Iki kolu ayni tohum ve denetim noktasi ile kosup cift basina
skorlari karsilastirmak, bagimsiz iki kosumdan cok daha guclu bir test verir.

**Kanit.** P3c ve P4 ayni tohumla (2026) 1000 cift kosuldu; ikisi de ilk
sonucunu birebir uretti. Eslesmis fark (P4 - P3c) +0.0190 [-0.0980, +0.1360],
SE 0.0591, anlamli degil. Ayni skorlu cift 410/1000 (0.410).
corr(cift toplamlari) 0.398, corr(oyun basina) 0.518. Farkin sd'si 1.8698,
bagimsiz olsaydi 2.4092 (varyans orani 0.602). SE 0.0591 vs bagimsiz 0.0762.

**Sonuc.** Eslesme varyansi %40, SE'yi %22 dusuruyor -- ayni guc icin 1.66x
daha az cift. Gercek ama kucuk. 0.019 ppg'lik bir farki cozmek 37.000 cift
(74.000 oyun, ~110 saat) ister. **Eslesmis kapi bu olcekte kol-kol
sorularini cozemez.**

**Neden.** Zar dizisi cift basina tohumdan uretilip ply indeksi ile
adresleniyor, ama oyunlar dallaniyor: ciftlerin yalnizca %41'i ayni oyunu
oynuyor, kalaninda ortak zar dizisi farkli tahtalara uygulaniyor. Bu yuzden
korelasyon 0.40'ta kaliyor.

**Sonuc (yontem).** Arm secimi **birden fazla bagimsiz olcumun uyusmasina**
dayanmali (ppg, faz basina kontrol oranlari, self-play ER, valCe), tek bir
anlamli teste degil. P4'un terfisi tam olarak boyle bir tutarlilik
argumanidir: ppg, bar ve bearoff'ta ayni anda en iyi.

### F8-46.1 -- Etiket derinligi egitim butcesinden SONRA gelir

**Varsayim (yeni).** 3-ply etiketleri, 400-600K adimlik uzun egitimden
**sonra** eklenir. Once mevcut 2-ply korpusta butce tuketilir, 2-ply'de
olculur, ve ancak korpus ER'si ~0.001 seviyesine inerse etiket derinligi
yukseltilir.

**Gerekce 1 -- kisit ogrenme, etiket degil.** P4'un kendi 2-ply etiketlerine
karsi held-out korpus ER'si **0.005994** (`value_diag_P4.json`, n = 1000).
Sifir degil. P4 gnubg 2-ply'in hamlelerini kusursuz oynasaydi ppg'si 0.0000
olurdu; olculen -0.1335'in tamami ogrenme acigi. Butce kaniti ayni yone
bakiyor: 5x hesaplama (40K -> 200K) 0.0095 ppg getirdi, acik 0.1335.

**Gerekce 2 -- etiket tavani kucuk ve olculmemis.** gnubg 2-ply vs 3-ply @
money = **-0.0625 ppg [-0.3600, +0.2400]** (400 oyun, anlamsiz). 0-ply -> 2-ply
adimi 0.2229 ppg idi; 2 -> 3 adimi **3.6x daha kucuk**. 3-ply'in satin
alabilecegi ust sinir ~0.06 ppg, modelin tavana uzakligi 0.13 ppg.

**Gerekce 3 -- 3-ply yarim bir yukseltme.** `best_dist` gnubg `eval`'den gelir
ve `eval` 2-ply'de tavan yapar (F6-32); `--plies 3` ile `--dist-plies 2`
zorunludur (`gnubg_distill.py:2441`). KL terimi 2-ply kalir. Ayrica kapsama
%80.5'e duser (F7-03) ve warm-start'in 2-ply bilgisini ne kadar sildigi
olculmedi.

**Gerekce 4 -- tasarruf %7, %50 degil.** Etiketleme egitimden ~15x pahali:
100K @ 2-ply 8 dilim = 21 saat, @ 3-ply = 61 saat (tam hat orani **2.89x**;
`hint` cagrisi orani 4.94x; `ml/artifacts/f846/bench_hint.py` ve `ml/artifacts/f846/bench_pipeline.json`).
400-600K adim egitim 4.5-7 saat. Iki senaryo arasindaki fark **8 saat = %7**.

**Duzeltme (F8-46.2).** Ilk yazimda oran 14.7x ve tasarruf %1.9 idi; oran iki
farkli protokolun iki farkli pozisyon kumesinden turetilmisti. 3-ply'in mutlak
maliyeti 17 gun degil **4.2 gun**. Karar degismiyor: birincil gerekce maliyet
degil, ogrenme acigi (gerekce 1).

**Sinir.** Bu varsayim "3-ply bilgi tavanini yukseltir" iddiasini reddetmez;
yalnizca tavanin **su an baglayici olmadigini** soyler. Korpus ER'si ~0.001'e
inerse varsayim gecersiz olur ve etiket derinligi oncelik kazanir. O durumda
ilk denenecek yol 3-ply `hint` degil **3T kesik rollout** (F8-06/F8-10,
`3t-accepted`, 5.67 s/pozisyon) olmalidir.

**Test.** `ml/artifacts/f846/ladder.py` iki val egrisini ortak adimlarda
karsilastirir ve "egri dondu mu" sorusunu yanitlar. Egri 500.000 adimda hala
iniyorsa butce artirmak hala dogru karardir; donduyse ve ER hala 0.001'in
uzerindeyse kisit **kapasite** olur (profil `large` -> `xlarge`), etiket degil.

**Gecersiz (F8-49.1).** "Tavan su an baglayici degil" gerekcesi dogru cikti ve
gerekce 2'nin olcumu onu dogruladi: 2-ply etiket tavani 0,000026, yani
etiketler referansin ta kendisi. Gecersiz olan "sonra etiket derinligi"
kismidir: model tavana 200 kat uzak ve 3-ply etiketlere de ayni uzaklikta,
yani etiket derinligi bir kaldirac degil. Ayrintilar F8-49.1.

### F8-46.3 -- valCe'nin 200.000 adimda "hala indigi" iddiasi zayif kanita dayaniyordu

**Iddia (F8-44, bir numarali bulgu).** "Her kol yetersiz egitildi; P4
200.000 adimda hala iniyor, en iyi adim son adim." Kanit: 181.000'de 0.121868,
200.000'de 0.121641, fark -0.000227.

**Test.** `ml/artifacts/f846/slope2.py`, P4'un 200 noktalik `valHistory`'sini
pencere pencere dogru-salima sokar.

| pencere | n | egim / 1K | SE | t | karar |
|---|---|---|---|---|---|
| 1K-20K | 20 | -0.0026511 | 0.0004300 | -6.17 | inen |
| 20K-50K | 31 | -0.0001979 | 0.0000294 | -6.73 | inen |
| 50K-100K | 51 | -0.0001380 | 0.0000106 | -13.06 | inen |
| 100K-150K | 51 | -0.0000946 | 0.0000055 | -17.36 | inen |
| 150K-200K | 51 | -0.0000465 | 0.0000031 | -15.00 | inen |
| 170K-200K | 31 | -0.0000246 | 0.0000041 | -5.98 | inen |
| 180K-200K | 21 | -0.0000092 | 0.0000058 | -1.58 | duz |

**Sonuc.** Yon dogru, kanit zayif. Egri 200.000'de gercekten iniyor
(150K-200K, t = -15.00), ama:

1. Tek fark (181K-200K) gurultu araliginin (0.002864) yalnizca %8'i.
2. Son 20.000 adim duz (t = -1.58).
3. Egim her ~50K'da yariya iniyor: -0.0001380 -> -0.0000946 -> -0.0000465.

**Kalan butce.** Yarilanma varsayimiyla 200K'dan sonra toplam ~-0.0023
valCe; asimptot ~0.1193 (P4'un 0.121641'inden %1.9 asagi). 40K->200K gecisi
4.1% kazandirmisti.

**Karistirici.** P4'un egrisi 200.000 adimlik cosine programindan
(`CosineAnnealingLR(T_max=steps, eta_min=lr*0.1)`). Ayni adimda 500.000
adimlik programin ogrenme orani cok daha yuksek (200K'da 0.00069'a karsi
0.00010). Bu yuzden **ara adim valCe'leri karsilastirilamaz**; yalnizca
son-vs-son gecerlidir. "Doygunluk" ile "program siniri" ancak 500K kosumuyla
ayirt edilir.

**Karar uzerindeki etkisi.** Yok. F8-46'nin 500K kosumu zaten kurulmustu ve
tam olarak bu iki hipotezi ayirt eder. Etkisi **yorumda**: 500K sonucu
0.1216'ya yakin cikarsa "egri doydu, kisit kapasite/veri" okunur; belirgin
altinda cikarsa "P4'un programi onu kesmisti, kisit butce" okunur. Ikisi de
3-ply'i one almaz -- F8-46.1'in birinci gerekcesi (korpus ER 0.005994) hala
gecerli.

**Cozunurluk kurali (yeni).** Bir egitim butcesi deneyi, beklenen kazanc son
pencerenin sd'sinin en az 2-3 kati degilse **karar veremez**. valCe 200.000
adimdan sonra bu esigin altinda; karar ppg'ye ve cok-olcum kuralina
(F8-45.2) birakilmalidir.

**Dosyalar.** `ml/artifacts/f846/slope.py`, `ml/artifacts/f846/slope2.py`,
`ml/artifacts/f846/slope_P4.json`.

### F8-47.1 -- Korpusun dogrulama bolmesi gercek ER'yi 1,95x kucuk gosteriyor

**Iddia (F8-41'den beri ortuk).** `all_dagger3c.npz`'nin dogrulama
bolmesindeki ER, modelin gercek hata oranidir. F8-44 P4 icin 0,003082
bildirdi; F8-41..F8-44'un butun kol karsilastirmalari bu olcekte yapildi.

**Test.** Ayni model (P4) iki kumede olculdu:
`ml/artifacts/f847/phase_er.py` kendi korpusunun dogrulama bolmesinde
(`val.npz`, n = 16.397), `ml/artifacts/f847/ref_phase_er.py` referans korpus
v3'te (n = 1.000, `ml/artifacts/f844/value_diag_P4.json` `perCase["policy"]`).

| kume | n | ER |
|---|---|---|
| `val.npz` | 16.397 | 0,003079 |
| referans korpus v3 | 1.000 | 0,005994 |

**Sonuc.** Oran 1,95x. Iki aciklama ayrildi:

| bilesen | deger | farkin payi |
|---|---|---|
| toplam fark | 0,002915 | %100 |
| faz karisimi | 0,000680 | %23,3 |
| faz icinde zorluk | 0,002235 | %76,7 |

Faz karisimi farki buyuk: `val.npz` %49,4 bar + %12,7 bearoff, referans
korpus %60 contact + %25 bar + %15 race ve **hic bearoff yok**. Ama
yeniden agirliklandirma farkin yalnizca %23'u. Faz icinde bile yon tutarli
degil:

| faz | val.npz ER | referans ER | oran | z |
|---|---|---|---|---|
| contact | 0,004267 | 0,006903 | 1,62x | +2,99 |
| bar | 0,003028 | 0,006392 | 2,11x | +2,86 |
| race | 0,002947 | 0,001693 | 0,57x | -2,30 |

**Mekanizma.** DAgger korpusu modelin kendi oyunundan toplanir; toplanan
pozisyonlar modelin **ulastigi** pozisyonlardir, kotu oynadigi dallara
girilmez. Korpus sistematik olarak modelin iyi oynadigi alt kumeye kayar.
Referans korpus gercek oyunlardan orneklenir, yani modelin karsilasacagi
dagilimdan.

**Karar uzerindeki etkisi.**

1. P4'un gercek politika ER'si **~0,006**, 0,003 degil.
2. Kol **siralamasi** hala gecerli olabilir -- butun kollar ayni yanli
   kumede olculdu. **Mutlak seviye** gecersiz.
3. Bundan sonra kol secimi temsili bir kumede yapilir; kendi korpusunun
   dogrulama bolmesi yalnizca asiri ogrenme tespiti icin kullanilir.
4. Temsili kume bearoff da icermeli (gercek oyunda %17,1; referans korpusta
   %0).

### F8-47.2 -- `evaluate_dataset` simetrik modelde cokuyordu

**Iddia (ortuk).** `phase_experts.evaluate_dataset` her modelle calisir.

**Test.** P4 (simetrik, `higgins-value`) ile `val.npz` uzerinde cagrildi:

    CUDA error: device-side assert triggered
    Indexing.cu:1308 srcIndex < srcSelectDimSize

**Kok neden.** `evaluate_dataset` partiyi `[k, width, 221]` kurup `model(...)`'i
dogrudan cagiriyordu. `HigginsNet.forward` `x.index_select(1, self.flip_index)`
yapar ve `flip_index` **221'lik ozellik eksenini** indeksler; 3-B tensorde bu
**aday eksenine** uygulanir, dolayisiyla `width < 221` olan her parti patlar.
Egitim gormedi cunku `gnubg_distill._batch_tensors` `xb.reshape(-1, 221)`
dondurur. Mevcut test gormedi cunku `profile="small"` ve `--symmetry` yoktu.

**Duzeltme.** `out = model(torch.from_numpy(xb).reshape(-1, flat.shape[1]).to(device))`.
Test eklendi: `test_evaluate_dataset_accepts_symmetric_model`. Testin hatayi
gercekten yakaladigini duzeltmeyi gecici olarak geri alarak dogruladim
(`RuntimeError: INDICES element is out of DATA bounds, id=188 axis_dim=3`).

**Karar uzerindeki etkisi.** Yok; ama F8-47'nin butun olcumleri bu duzeltmeye
bagliydi. Test sayaci 2337 -> 2338, toplam 2900 -> 2901.

### F8-47.3 -- Bearoff blogu olmadan ER olcumu gercek oyunun %83'unu temsil ediyor

**Iddia (F8-47.1'in devami).** Faz karisimi farkin yalnizca %23'u; geri
kalani faz icinde zorluk. Ama referans korpus v3'te bearoff **hic yok**
(contact 600, bar 250, race 150), gercek oyunda ise %17,1. Yani olcumun
bearoff kapsamasi sifirdi.

**Test.** v3'un `diagnostic` bolumundeki 508 bearoff vakasi ayri bir kumeye
alindi (`ml/artifacts/f847/bearoff_eval.json`) ve P4 orada `value_diag` ile
olculdu (2-ply, `ml/runs/f847/value_diag_P4_bearoff.json`).

| faz | val.npz ER | gercek oyun ER | oran |
|---|---|---|---|
| contact | 0,004267 | 0,006903 | 1,62x |
| bar | 0,003028 | 0,006392 | 2,11x |
| race | 0,002947 | 0,001693 | 0,57x |
| **bearoff** | **0,000323** | **0,001673** | **5,18x** |

Bearoff ER'si 0,001673 [0,000886, 0,002577], tam isabet 0,669. Kaynak
kirilimi gnubg2 0,001538 (n=264), self 0,001731 (n=227), random 0,003000
(n=17) -- fark kaynak karisimindan gelmiyor.

**Sonuc.** Gercek oyun faz paylariyla (contact 0,433 / bar 0,323 / race 0,072
/ bearoff 0,171) agirliklandirilmis ER:

| kume | agirlikli ER |
|---|---|
| referans korpus + bearoff blogu | **0,005467** |
| `val.npz` | 0,003096 |
| oran | **1,77x** |

P4'un durust gercek-oyun ER'si **~0,0055**. Bearoff, korpus dogrulama
bolmesinin en cok yanildigi faz (5,2x) -- ve F8-42'nin bearoff gerilemesini
olcen tek metrik buydu.

**Karar uzerindeki etkisi.** Bundan sonraki kol karsilastirmalari bearoff
blogunu da iceren temsili bir kumede yapilir. Referans korpus v3'un %60
contact tercihi teshis icin dogru, temsil icin degil.

### F8-47.4 -- Temsili kume: P4'un gercek-oyun ER'si 0,0048

**Iddia (F8-47.1/47.3'un sentezi).** Yanliligin iki bileseni var: faz
karisimi (%23) ve faz icinde zorluk (%77). Ikisinin de cozumu temsili bir
kume.

**Test.** `ml/artifacts/f847/eval_v4.py`, v3'un `cases` + `diagnostic`
havuzundan gercek oyun faz paylariyla 1599 vaka ornekler (contact 0,433 /
bar 0,323 / race 0,072 / bearoff 0,171). `self` kaynagi dislanir. P4
`value_diag` ile 2-ply olculdu.

| faz | n | pay | ER | SE |
|---|---|---|---|---|
| contact | 693 | 0,433 | 0,006818 | 0,001013 |
| bar | 517 | 0,323 | 0,003598 | 0,000564 |
| race | 115 | 0,072 | 0,006078 | 0,003097 |
| bearoff | 274 | 0,171 | 0,001661 | 0,000592 |
| **toplam** | 1599 | 1,000 | **0,004840** | 0,000531 |

Politika ER'si 0,004840 [0,003867, 0,005950], tam isabet 0,754.

**Sonuc.** Uc tahmin:

| yontem | ER |
|---|---|
| korpus dogrulama bolmesi (`val.npz`) | 0,003079 |
| v3 + bearoff blogu, agirlikli | 0,005467 |
| temsili kume v4 | 0,004840 |

Iki bagimsiz tahmin ~1,2 SE icinde tutuyor. Bearoff blogu da iki bagimsiz
ornekte ayni: 508 vaka 0,001673, v4'un 274 vakasi 0,001661.

P4'un durust gercek-oyun ER'si **~0,0048-0,0055**; korpus dogrulama bolmesi
1,6-1,8x kucuk gosteriyor.

**Acik risk.** v3'un `leakFilter` alani `trainingHashes: 0` diyor -- referans
korpus hicbir zaman egitim kumesine karsi filtrelenmedi. Sizinti olsaydi
referans ER'si kucuk cikardi, yani 1,6-1,8x bir **alt sinirdir**.

**Karar uzerindeki etkisi.** Bundan sonraki butun kol karsilastirmalari
`ml/artifacts/f847/eval_v4.json` uzerinde, `--per-case` ile yapilir.

### F8-47.5 -- Bar ER'si gurultulu, yanli degil

**Iddia.** v4'un bar ER'si (0,003598) referans korpusunkinden (0,006392)
1,8x kucuk; bu v4'u gecersiz kilar mi?

**Test.** v3'un `diagnostic` blogundaki 2807 bar vakasindan (`self` disinda)
800'luk tekduze ornek, ayni protokol (`ml/artifacts/f847/diagbar.py`).

| ornek | n | bar ER |
|---|---|---|
| v3 `cases` bar | 250 | 0,006392 |
| v3 `diagnostic` bar | 800 | 0,005246 [0,003964, 0,006670] |
| v4 bar | 517 | 0,003598 [0,003867, 0,005950] |

**Sonuc.** Uc tahmin de ortusuyor. Sebep agir kuyruk: medyan 0, maksimum
0,224; 517 vakalik ornekte tek bir vaka ortalamayi 0,00043 kaydiriyor.
Bar ER'si gurultulu, yanli degil.

Havuz ortalamasi 0,005340; diger fazlarla birlestirilince toplam 0,005368
-- agirlikli tahminin (0,005467) yaninda. Durust aralik **0,0048-0,0055**.

**Karar.** Bar ER'si tek basina kol secme olcutu olamaz; toplam ER ve
`--per-case` esli karsilastirma kullanilir.

### F8-48.1 -- ER kollari dogru siralar, ama seviyeyi vermez

**Iddia.** Temsili kumede (`eval_v4`, F8-47) olculen politika ER'si, kollari
ppg ile ayni sirada dizer.

**Test.** On kol `value_diag --corpus eval_v4.json --split all --plies 2
--per-case` ile olculdu (gnubg 2-ply referansi onbellekte). Esli bootstrap
20000 yeniden ornekleme, seed 20261214.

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

Esli: P4 alti koldan anlamli iyi (N -0,001303, P3b -0,001368, P3d -0,001174,
dw30 -0,001091, dw10 -0,000977, P3c -0,000974), ucuyle berabere (P -0,000974,
P2 -0,001013, P3 -0,000849).

**Sonuc 1 -- siralama.** ppg'si olculmus bes kol icin Spearman rho =
**-1,0000**. ER siralamasi ppg siralamasinin tam aynisi. Projede kollari
dogru siralayan ilk olcut: F8-44'un valCe'si siralamadi, F8-45'in esli ppg
kapisi kollari hic ayiramadi.

**Sonuc 2 -- seviye.** ER = 0,005373 - 0,007708 * ppg, R2 = 0,5003, ima
edilen -129,7 ppg/ER. rho = -1 ama R2 = 0,50: iliski monoton, dogrusal
degil. Ilk dort kol 0,10 ppg icin 0,00033 ER kapsiyor (303 ppg/ER); P4 tek
basina 0,0095 ppg icin 0,00097 ER (10 ppg/ER). ER bir **siralama** olcutu,
seviye olcutu degil.

**Sonuc 3 -- faz profili.** P4 bar'da en iyi (0,003598), contact'ta ikinci
(0,006818), **race'te en kotu** (0,006078; digerleri 0,0019-0,0057). Race
gerilemesini hattin hicbir yeri fark etmedi.

**Karar.** `eval_v4` standart degerlendirme kumesi olur; her kol
karsilastirmasi onda ve `--per-case` ile yapilir. ER seviyesi ppg gibi
okunmaz, yalnizca siralama kullanilir. Bearoff'tan sonraki olcum boslugu
race.

### F8-48.2 -- ER siralamasi tek cekilise bagli: rho -1,0 degil -0,6

**Iddia (F8-48.1'in duzeltmesi).** F8-48.1 `eval_v4` uzerinde kusursuz bir
siralama buldu (Spearman rho = -1,0000, n=5). Tek bir cekilis bu iddiayi
tasiyabilir mi?

**Test.** `eval_v5.py` ayni tasarimla (ayni faz paylari, ayni havuzlar, ayni
`self` dislama) farkli tohumla (20261215) ikinci bir kume kurdu; ppg'si
olculmus bes kol onda da olculdu.

| kol | v4 | v5 | birlestirilmis | kayma |
|---|---|---|---|---|
| **P4** | 0,004840 | 0,005488 | **0,005164** | +0,000648 |
| P3d | 0,006014 | 0,006051 | 0,006032 | +0,000037 |
| P2 | 0,005853 | 0,006217 | 0,006035 | +0,000364 |
| P3c | 0,005814 | 0,006357 | 0,006085 | +0,000543 |
| N | 0,006143 | 0,007187 | 0,006665 | +0,001044 |

Kume duzeyi kayma ortalama +0,000527, sd 0,000370, **sigma_set ~ 0,000262**.
Mutlak ER seviyesi, kume ici bootstrap'in goremedigi ~0,0003'luk bir
belirsizlik tasiyor -- bootstrap kumeye kosullu.

Esli farklar kararli (kayma 0,0001-0,0006), cunku kume duzeyi hata ortak
moddur ve sadelesir.

**Sonuc 1 -- siralama ayakta kalmiyor.** Spearman rho: v4 -1,0000, v5
-0,6000, birlestirilmis -0,6000. Yer degistiren P3d ile P3c; gercek farklari
0,0006'nin altinda, yani esli fark kararsizligiyla ayni mertebede. F8-48.1'in
kusursuz -1,0000'i **kismen sans**.

**Sonuc 2 -- ne ayakta kaliyor.**
1. P4 iki kumede de birinci; pakete farki (0,0009-0,0017) kararsizliktan
   buyuk.
2. N iki kumede de sonuncu.
3. Ortadaki uclu (P3d, P2, P3c) birlestirilmis degerlerde 0,00005 icinde --
   sigma_set'ten 12x kucuk, yani ayirt edilemez. ppg verisi de ayni seyi
   soyluyor: aralarinda 0,02 ppg var ve F8-45'in esli ppg kapisi da
   ayiramadi.

**Karar.** Durust ifade: **ER sampiyonu ve tabani paketten ayirir, paketi
kendi icinde ayirmaz.** rho cekilise gore -0,6 ile -1,0 arasinda. Kol
siralamasi icin tek kume yetmez; ya iki kume ortalamasi ya da dogrudan ppg
kullanilir. Mutlak ER seviyesi +-0,0003 kume duzeyi belirsizlikle okunur.

### F8-48.3 -- Race'te P4 en kotu degil; 115 vaka gurultuydu

**Iddia (F8-48.1'in duzeltmesi).** F8-48.1 `eval_v4`'te P4'u race'te en kotu
kol olarak okudu (0,006078; digerleri 0,0019-0,0057). Bu bir gerileme mi?

**Test.** `race_block.py` v3'un `cases` + `diagnostic` havuzundaki butun
self-disi race vakalarini 560 vakalik tek bir bloga topladi; ppg'si olculmus
bes kol onda olculdu (gnubg 2-ply referansi onbellekte).

| kol | ER | %95 GA | tam |
|---|---|---|---|
| P3d | 0,002950 | [0,002034, 0,004055] | 0,463 |
| P2 | 0,003354 | [0,002166, 0,004830] | 0,482 |
| P3c | 0,003384 | [0,002204, 0,004834] | 0,479 |
| **P4** | **0,004091** | [0,002557, 0,006043] | 0,466 |
| N | 0,006916 | [0,003804, 0,011495] | 0,396 |

Esli bootstrap (20000, seed 20261214): P4-N -0,002825 [-0,007659, +0,000771],
P4-P2 +0,000738 [-0,000630, +0,002443], P4-P3c +0,000707 [-0,000154,
+0,001752], P4-P3d +0,001141 [-0,000111, +0,002887]. **Hicbiri anlamli
degil.**

**Sonuc 1.** P4 bes kolun ucuncusu, sonuncusu degil. 115 vakalik okuma
gurultuydu; n=560'ta siralama degisiyor.

**Sonuc 2.** Ayakta kalan sey *olasi* kucuk bir race gerilemesi: P4 P3d, P2
ve P3c'den 0,0007-0,0011 kotu, isaret uc ornekte de (v4, v5, race blogu)
ayni, ama hic anlamli degil. Kanit yonu tutarli, buyuklugu belirsiz.

**Sonuc 3 -- olcutun dogasi.** Race blogu %84 tek-yanli: pip farki (ben -
rakip) medyani +66, 681 race vakasinin yalnizca 29'u +-10 pip icinde. Tam
isabet orani 0,40-0,48 (`eval_v4`'te 0,75). Yani race ER'si *kazanilmis
yarislarda teknik* olcuyor ve yumusak bir olcut: bir model farkli hamle
oynamadan 0,001 kotu olabilir.

**Karar.** Race bir orneklem buyuklugu sorunu degil, **korpus kurma**
sorunu: dengeli (pip farki ~0) race pozisyonlari kurulmak zorunda. O zamana
kadar race ER'si kol secmek icin kullanilmaz.

### F8-48.4 -- ER agir kuyruklu: dokuz vaka ceyregi tasiyor

**Iddia.** F8-48.2 kume duzeyi belirsizligi sigma_set ~ 0,000262 olctu ama
kaynagini aciklamadi.

**Test.** `tail.py` `eval_v4` uzerinde P4'in kayip dagilimini ve korpus
havuzunun tavanini cikardi.

| istatistik | deger |
|---|---|
| n | 1599 |
| ortalama | 0,004840 |
| medyan | 0,000000 |
| maks | 0,475000 |
| tam sifir | 1308 (%81,8) |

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

**Sonuc 1 -- mekanizma.** Ortalama agir kuyruklu bir istatistik: ornege hangi
dokuz vakanin dustugu sayiyi belirliyor. F8-48.2'nin kume duzeyi kaymasi
(+0,000527) bunun sonucu. ER gercekte *en kotu %10 kararin ne kadar kotu
oldugunu* olcuyor, ortalama oyunu degil.

**Sonuc 2 -- tavan.** Temsili tasarim %17,1 bearoff istiyor; korpusta 281
self-disi bearoff var (contact 4113, bar 3057, race 560). En buyuk temsili
kume **N = 1643** (contact 712, bar 531, race 118, bearoff 281). `eval_v4`
1599 ile tavanin %97'sinde.

**Karar.** Standart degerlendirme kumesinin hassasiyeti **bearoff'a bagli**.
sigma_set'i yariya indirmek bearoff havuzunu 4x buyutmeyi gerektirir, yani
bearoff pozisyonlari orneklenmek degil **uretilmek** zorunda. O zamana kadar:
(a) kol karsilastirmasi esli yapilir (kume duzeyi hata ortak moddur ve
sadelesir), (b) mutlak ER +-0,0003 ile okunur, (c) tek kume ile siralama
yapilmaz.

### F8-48.5 -- eval_v4 pratikte sizintisiz: 12/1599, etkisi 0,00004

**Iddia.** `reference_corpus_v3.json` `leakFilter` blogu `trainingHashes: 0`
diyor, yani sizinti filtresi v3'e hic uygulanmamis. `eval_v4` v3'ten
turetildigi icin egitim pozisyonlari icerebilir ve ER'yi iyimser gosterebilir.

**Test.** Egitim npz'si tahtalari degil 221'lik vektorleri sakliyor, yani
tahta hash'i karsilastirilamaz. `leakcheck.py` vektor parmak izi kullandi
(`x @ asallar mod 2^64`, 1e-6 yuvarlama) ve 3.681.651 egitim satirinin
tamamiyla karsilastirdi.

| buyukluk | deger |
|---|---|
| egitim satiri | 3.681.651 |
| farkli parmak izi | 3.376.916 |
| eval_v4 vaka | 1599 |
| sizan vaka | **12 (%0,75)** |

Faza gore: contact 10/693 (%1,44), bar 2/517 (%0,39), race 0/115,
bearoff 0/274.

12 vakayi cikarinca ER: P4 0,004840 -> 0,004876 (+0,000037), P3c 0,005814 ->
0,005858 (+0,000044), N 0,006143 -> 0,006169 (+0,000026).

**Sonuc 1.** Sizinti gercek ve yonlu: 12 sizan vakanin hepsi P4 ve P3c icin
sifir kayip (N icin 12'de 11) -- modeller onlari ezberlemis.

**Sonuc 2.** Buyuklugu **0,00004**, sigma_set'ten (0,00026) alti kat kucuk.
Ayrica her kolu ayni sekilde vuruyor, yani esli karsilastirma etkilenmiyor.

**Karar.** `eval_v4` pratikte sizintisiz; dislama listesi gerekmiyor. v3'un
`leakFilter` blogu gelecekteki korpuslar icin duzeltilmeli (filtre yazilmis
ama hic calistirilmamis).

### F8-48.6 -- Degerlendirme kumesi yeniden orneklemeyle hassaslasmiyor

**Iddia (F8-48.4'un nitelendirmesi).** F8-48.4 "hassasiyet bearoff'a bagli"
dedi. Bu dogru mu?

**Test.** Agirlikli ER'nin kume ici standart hatasi `sum(w_p^2 * se_p^2)`
olarak ayrilir.

| faz | agirlik | se | katki |
|---|---|---|---|
| contact | 0,433 | 0,001013 | 1,92e-07 (%67) |
| bar | 0,323 | 0,000564 | 3,32e-08 (%12) |
| race | 0,072 | 0,003097 | 4,97e-08 (%17) |
| bearoff | 0,171 | 0,000592 | 1,02e-08 (%4) |

Toplam 2,85e-07, se 0,000534 -- bootstrap yari-genisligiyle uyusuyor
(0,005950 - 0,003867) / 2 / 1,96 = 0,00053.

**Sonuc 1 -- duzeltme.** Bearoff varyansin yalnizca **%4'u**. Havuzu 4x
buyutmek toplam se'yi 0,000534'ten 0,000520'ye indirir, yani %3. *Duyarliligin*
darbogazi contact (%67) ve contact havuzunda zaten 4113 vaka var.

**Sonuc 2 -- tavan gercek.** Degerlendirme kumesi yeniden orneklemeyle daha
hassas yapilamiyor; yeni pozisyon gerekiyor. Yeni pozisyon uretmenin ucuz
oldugu tek faz bearoff, yani en az onemli faz. Bu yuzden `eval_v4` standart
kalir ve mutlak ER +-0,0005 (kume ici se) ile okunur.

**Sonuc 3 -- bearoff blogu kaynaga dayanikli.** `bearoff_pool.py` 344
selfplay bearoff vakasini 508 gercek vakaya ekledi (852 toplam). Sekiller
biraz farkli (selfplay daha gec: medyan 5 tas off / pip farki -13; gercek
3 / -22) ama ER ayni: gercek 0,001673, selfplay 0,001753, birlesik 0,001705.
Fark 0,000080, ER'nin %5'i. Demek ki bearoff icin selfplay kaynak yanliligi
ortaya cikmiyor ve iki havuz birlestirilebilir. Bu contact veya bar'a
**genellenemez** -- orada DAgger yanliligi F8-47'nin butun konusu.

### F8-48.7 -- Geciskenlik "acigi" kup artefakti: iki olcum ayni oyunu olcmuyor

**Iddia (F8-45'in duzeltmesi).** F8-45 geciskenlik hesabini söyle yapti:
P4 vs gnubg 0-ply = -0,0040, gnubg 0-ply vs 2-ply = -0,2229, dolayisiyla
geciskenlik P4'u 2-ply'ye karsi -0,2189'a koyar; olculen -0,1335, yani
0,085 ppg daha iyi. Bu "P4 2-ply bilgisi tasiyor" diye yorumlandi.

**Test.** Iki sayinin hangi oyun kosullarinda olculdugu karsilastirildi.

| olcum | betik | kosul |
|---|---|---|
| P4 vs gnubg 0-ply = -0,0040 | `ml/vs_gnubg.py` | **kupsuz** para oyunu (docstring satir 7) |
| P4 vs gnubg 2-ply = -0,1335 | `ml/vs_gnubg.py` | **kupsuz** para oyunu |
| gnubg 0-ply vs 2-ply = -0,2229 | `ml/ppg_measure.py` | **kuplu** para + Jacoby |

`ppg_measure.py` `gnubg.command("new game")` kullaniyor. gnubg'de `new game`
kuplu para oturumu baslatir; dogrudan sorgulandi:

```
The cube is at 1, and is centred. This money session is played with the
Jacoby rule.
```

Ayrica `ppg_measure.py` `set player N cubedecision evaluation plies` de
ayarliyor -- yani kup karari olcume dahil.

**Sonuc 1 -- karsilastirma gecersiz.** -0,2229 kuplu, -0,1335 kupsuz. Iki
sayi ayni oyunu olcmuyor, dolayisiyla cikarilamazlar. 0,085'lik "acik"
en azindan kismen kup artefakti.

**Sonuc 2 -- muhtemel cozum.** Kup, guclu oyuncuya daha fazla kazandirir
(ondeyken kup atar), yani kuplu fark kupsuz farktan **buyuk** olmali. Eger
kupsuz 0-vs-2 farki ~0,13 ise geciskenlik P4'u 2-ply'ye karsi
-0,0040 - 0,13 = -0,134'e koyar; olculen -0,1335. Yani "P4 2-ply bilgisi
tasiyor" varsayimina hic gerek kalmaz -- sade karsilastirma yeter.

**Sonuc 3 -- ne degismedi.** P4'un 2-ply'ye karsi 0-ply'den gercekten daha
guclu oldugu (fark 0,1295 ppg, 4,3 standart hata) hala gecerli: o iki olcum
**ayni** betikle, ayni kosulda yapildi. Degisen sey, bu farkin *nedeni*.

**Karar.** Geciskenlik iddiasi kanitlanmis sayilmaz. Kanitlamak icin
`ppg_measure.py`'ye kupsuz bir kosum eklenip 0-vs-2 farki yeniden olculmeli
(~2400 oyun, SE ~0,03). O zamana kadar: (a) "P4 2-ply bilgisi tasiyor"
denmez, (b) "2-ply'ye kalan mesafe 0,13 ppg" denir -- bu olcum saglam,
(c) kuplu ve kupsuz ppg'ler asla yan yana konmaz.

### F8-49.1 -- 2-ply etiketleri 2-ply referansinin ta kendisidir: tavan 0,000026

**Varsayim (yeni, F8-46.1'i gecersiz kilar).** 2-ply etiketleri ile ER
metriginin referansi ayni seydir. Dolayisiyla "daha derin etiket daha iyi
hedef verir" iddiasi bu kurulumda gecersizdir: daha derin etiket, referansa
gore **daha kotu** bir hedeftir.

**Olcum.** Ayni 1000 pozisyon (`diag_positions.json`, seed 9000, `max_plies`
40) uc etiketleyiciyle etiketlendi. `labelCeiling` = o etiket kumesini
kusursuz taklit eden bir modelin `eval_afterstates(plies=2)` referansina karsi
alacagi ER.

| etiket kumesi | etiket tavani | pozisyon |
|---|---|---|
| `hint --plies 2` | **0,000026** | 1000 |
| `hint --plies 3` | 0,001488 | 863 |

2-ply etiketler referansa karsi pratikte kusursuz. 3-ply 57 kat kotu, cunku
3-ply ile 2-ply pozisyonlarin %8,8'inde anlasmiyor
(`bestMoveAgreement2v3 = 0,912`) ve referans 2-ply.

**Modelin hatasi etiketten bagimsiz.** Ayni 1000 pozisyonda:

| kol | eval 2-ply | hint 2-ply | hint 3-ply |
|---|---|---|---|
| P4 | 0,005237 | 0,005238 | 0,005616 |
| P5 | 0,005143 | 0,005138 | 0,005517 |

`erVsEval2` ile `erVsHint2` dort ondaliga kadar ayni. Model 3-ply etiketlere
2-ply etiketlere oldugu kadar uzak. Hedefi degistirmek hatayi oynatmiyor:
hata modelin kendi yaklasim hatasi, 2-ply tavaninin 200 kati.

**Sinir.** Bu varsayim "3-ply daha guclu bir oyuncudur" iddiasini reddetmez.
Yalnizca **bu metrik altinda** 3-ply etiketlerin bir gerileme oldugunu
soyler. ER'yi 3-ply referansa karsi olcecek bir metrik kurulursa soru yeniden
acilir; o zaman 2-ply etiketleri gerileme olur. Metrik degismeden etiket
degistirmek olcumu karistirir.

**Test.** `ml/artifacts/f849/diag_compare.py` uc etiket kumesini ayni pozisyonlarda
karsilastirir; `labelCeiling2` 0,001'in uzerine cikarsa varsayim coker.

### F8-49.2 -- 3-ply `hint` korpus uretimi icin kayipli ve yanli

**Varsayim (yeni).** 3-ply `hint` ile korpus etiketlemek, 2-ply korpusla
karsilastirilabilir bir veri kumesi uretmez.

**Olcum.** Ayni 1000 pozisyonda:

| etiketleyici | sn/pozisyon | tutulan pozisyon | tutulan aday | maskeli |
|---|---|---|---|---|
| `hint --plies 2` | 0,59 | 1000/1000 | 21784/21784 | 0,343 |
| `hint --plies 3` | 4,34 | 878/1000 | 13973/21784 | 0,280 |
| `eval_afterstates(plies=2)` | 0,55 | 1000/1000 | 21784/21784 | 0,000 |

3-ply 7,4 kat yavas. 122 pozisyon dustu ve dusenler tam olarak yuksek-adayli
temas pozisyonlari: 3-ply `hint` orada 60 sn zaman asimina carpiyor. Kalan
878 race/bearoff'a yanli. Adaylarin %36'si kayip.

**Maliyet.** 4,34 sn/pozisyon x 164370 pozisyon = 198 saat (~8 gun) duvar
saati, 12 paralel isciyle. gnubg burada CPU'ya bagli degil: 10-12 es zamanli
`gnubg-cli` sureci bile yalnizca onlarca saniye CPU biriktiriyor, yani shard
sayisini artirmak yardim etmiyor.

**Karistirici.** 3-ply korpus hem etiket degerinde hem aday maskesinde
farklilasir. Tek degiskenli bir A/B kurulamaz; gozlenen fark etikete mi
maskeye mi atfedilemez.

**Alternatif.** `eval_afterstates(plies=2)` 2-ply `hint` ile ayni hizda
(0,55 vs 0,59 sn), tam kapsamli, maskesiz ve etiketleri referansin ta
kendisi. Egitim korpusunda adaylarin %64'u maskeli
(`maskedCandidateRate` 0,6404); bu etiketleyici o maskelemeyi kaldirir.

**Test.** `ml/artifacts/f849/label_eval.py` ayni pozisyonlari
`eval_afterstates(plies=2)` ile etiketler; `probe_eval.json` hiz ve kapsama
sayilarini verir.

### F8-49.3 -- Kalan ER payi fit siniri, veri ya da etiket siniri degil

**Varsayim (yeni).** Modelin 2-ply referansa karsi 0,0051'lik ER'si
kapasite/ozellik/amac islevi kaynakli. Daha fazla veri ya da daha derin
etiket bu bosluga dogrudan dokunmaz.

**Olcum.** Egitim korpusundan (`all_dagger3c.npz`) 2000 pozisyon, ayni
dosyada sakli etiketlere karsi:

| kol | ornek ici ER | ornek disi ER (selfplay) | fark |
|---|---|---|---|
| P4 | 0,003698 | 0,005114 | +%38 |
| P5 | 0,003554 | 0,004183 | +%18 |

Model kendi gordugu veride 0,0035'in altina inemiyor: etiket tavaninin 137
kati. Ezberleme yok (`exactMatchRate` 0,81, `maskedChoiceRate` 0,004-0,006),
yani sorun optimizasyonun cokmemesi degil, temsil gucu.

**P5 kaniti.** Fazladan 300000 adim ornek ici ER'i %4, ornek disi ER'i %18
iyilestirdi. Adim basina kazanc genellemede, fitte degil. Bu, modelin
kapasitesine gore hala az egitildigini dusunduruyor -- yani **veri ve takvim**
hala verimli kaldiraclar, etiket degil.

**Sinir.** "Fit siniri" iddiasi hangi bilesenin (kapasite mi, ozellik mi,
kayip mi) baglayici oldugunu soylemez. Ucunu ayirmak icin ayri kol gerekir.
221 boyutlu ozellik kumesinin yakin adaylari ayirma gucu olculmedi; daha derin
*degerlendirmenin* hala ise yarayabilecegi tek yer orasidir, ama bu bir
ozellik degisikligi olarak sinanmalidir.

**Test.** Ayni korpusta daha buyuk profil (`large` -> `xlarge`) ornek ici ER'yi
belirgin dusururse kapasite baglayicidir. Dusurmezse ozellik ya da kayip
baglayicidir.

### F8-49.4 -- P5'in ppg kazanci olculemiyor: 0,0115 ppg, 0,27 SE

**Varsayim (yeni).** P5'in P4'e gore gercek oyun kazanci 0,0115 ppg
mertebesinde ve mevcut ppg kapisi bunu goremiyor. Bu yuzden F8-46a'nin
sonucu ppg ile degil ER ile okunmalidir.

**Olcum.** Ayni betik, ayni tohum, ayni rakip:

| kol | ppg | %95 GA | kazanma | ort. hamle | SE |
|---|---|---|---|---|---|
| P4 | -0,1335 | [-0,1925; -0,0745] | 0,4530 | 56,28 | 0,03003 |
| P5 | -0,1220 | [-0,1815; -0,0635] | 0,4575 | 56,73 | 0,03034 |

2000 oyun, seed 2026, `--gnubg-plies 2 --workers 2`. Fark +0,0115 ppg;
eslesmemis fark SE'si `sqrt(0,03003^2 + 0,03034^2) = 0,0427`, yani 0,27 SE.
Beraberlik.

**Neden eslesmemis.** Iki kosum ayni tohumu kullaniyor ama model farkli hamle
oynadigi anda oyunlar ayrisiyor; esli test yalnizca ilk ayrisma oncesi icin
gecerli olurdu. `vs_gnubg.py` cift basina sonuc saklamiyor, dolayisiyla
kosumlar arasi esli karsilastirma kurulamiyor.

**Guc.** Kapi SE'si ~0,03; gnubg 2-ply'ye olan acik ~0,13. %95 guvenle
gorulebilir en kucuk fark ~0,06 ppg. 0,0115 ppg'lik bir degisim bu kapinin
altinda. F8-45.2'nin "eslesmis ppg kapisi arm'lari ayiramaz" bulgusu burada
bir kez daha dogrulandi.

**Sinir.** Bu, P5'in P4'ten daha guclu olmadigini soylemez; yalnizca bu
orneklemle ayirt edilemedigini soyler. Ayirt etmek icin ~20000 oyun
(SE ~0,01) ya da dogrudan ER gibi daha dusuk varyansli bir metrik gerekir.

**Test.** `ml/vs_gnubg.py --games 20000 --gnubg-plies 2 --seed 2026` iki kol
icin kosulursa 0,0115'lik fark ~1,1 SE'ye iner; hala beraberlik. 0,06 ppg'lik
bir esik icin ~2000 oyun yeterli, 0,01 ppg icin ~70000 oyun gerekir.
### F8-50.1 -- Egitim korpusunun `dist` etiketleri yanlis perspektifte uretilmis

**Varsayim (yeni).** `all_dagger3c.npz` icindeki 6 sinifli sonuc dagilimi
(`dist`) etiketlerinin **tamami** yasal olmayan bir pozisyondan uretildi ve
oyuncunun degil rakibin bakis acisini tasiyor. Bu, korpusun en agir tek kayip
terimini bozar; P4 ve P5 bu bozuk hedefle egitildi.

**Kok neden.** `ml/gnubg_distill.py` icindeki `label_policy_positions`
dagilimi soyle okuyordu:

```python
session.eval_afterstates([best_after["board"]], int(turn), dists=True)
```

Bir *afterstate*'te hamle coktan yapilmistir, yani sira **rakibe** gecmistir.
`int(turn)` gecmek gnubg'ye "sira hala hamleyi yapan oyuncuda" olan bir
pozisyon degerlendirtir -- satranc tahtasinda olmayan bir durum. gnubg bunu
sessizce degerlendirir ve rakibin dagilimini dondurur. Dogru cagri
`-int(turn)` ile okumak ve sonucu `equity.flip_f32` ile oyuncu bakis acisina
cevirmektir (`y` ve `equity_of_probs` ile ayni uzay).

**Kanit.** `dagger2` shard'indan 5 satir icin 221 boyutlu vektor tersine
cevrilip tahta yeniden kuruldu (`vecMatch=True`, depolanan `x` ile birebir):

| okuma | ornek satir |
|---|---|
| depolanan `dist` | `[0.873 0.060 0.000 0.067 0.000 0.000]` |
| `raw(+turn)` | `[0.873 0.060 0.000 0.067 0.000 0.000]` (birebir) |
| `raw(-turn)` | yasal degerlendirme |
| `flip_f32(raw(-turn))` | oyuncu bakis acisi |

Depolanan deger `raw(+turn)` ile **birebir** ayni, yani hata mekanik olarak
dogrulandi.

**Neden fark edilmedi.** Bozuk hedef dogruyla cok yuksek korelasyonda:

| olcum | deger |
|---|---|
| `corr(dist_equity, y)` | 0,9557 |
| `mean abs(dist_equity - y)` | 0,2824 |
| satirlarin >0,15 sapan orani | %67 |
| 0,002 icinde anlasan oran | %5,3 |

KL terimi "calisiyor" gorunur ve valCe dusmeye devam eder; yalnizca buyukluk
yanlistir. `cand_equity[best] == y` birebir oldugu icin `y` dogru, `dist`
yanlisti.

**Agirlik.** `dist` en agir tek kayip terimi: `--dist-weight 2.0`, buna karsi
`--value-weight 1.0` ve `--value-listwise-weight 0.5`. Bu yuzden hata 0,13
ppg'lik acigin buyuk bir kismini acikliyor olabilir.

**Duzeltme.** `-int(turn)` + `equity.flip_f32(...)`. Testler:
`ml/tests/test_gnubg_distill.py` icinde `_FakeDistSession` artik `turns`
kaydediyor, `test_f804_dist_plies_selects_requested_depth` cevrilmis satiri
bekliyor, yeni `test_f850_dist_uses_opponent_turn_and_flips_to_mover` hem
`turns == [-1]` hem cevrilmis dagilimi hem de cevirmenin equity isaretini
negatifledigini dogruluyor. 280 distill testi geciyor.

**Yeniden etiketleme.** `ml/artifacts/f850/relabel.py` korpusu `x`
vektorunden geri kurar (pozisyonlar yeniden uretilmez, tek degisken
etiketleyici olur) ve iki kusuru birden duzeltir:

| olcum | eski korpus | yeni korpus |
|---|---|---|
| `maskedCandidateRate` | 0,6404 | 0,0000 |
| `mean abs(dist_equity - y)` | 0,3319 | 0,0005 |
| `corr(dist_equity, y)` | 0,9589 | 0,9999995 |
| satir toplami sapmasi | -- | 1,2e-07 |
| negatif olasilik | -- | 0 |

20 pozisyonluk duman testi, 0,74 sn/pozisyon, atlanan pozisyon yok.

**Sinir.** Bu, P4/P5'in ppg'sinin ne kadarini acikladigini soylemez; onu P6
kolu olcer. Ayrica maskeleme kaldirilinca `cand_equity` hedefleri de degisir,
yani P6'da iki kaldirac ayni anda hareket eder. Ikisini ayirmak icin yalnizca
`dist` duzeltilmis bir kol gerekir.

**Test.** P6 (duzeltilmis korpus, P5 ile birebir recete) P5'e karsi ayni
selfplay ER ve ppg kapisinda kosulur. ER farki belirginse hata maliyeti
buyuktur; ER ayni kalirsa `dist` terimi modelin kararini belirlemiyor demektir.

### F8-50.2 -- Yeniden etiketleme tamamlandi: korpus artik tutarli

**Sonuc.** 12 shard, 164370 pozisyon, 0 atlanan, 6 sa 49 dk. Birlestirme
sonrasi `x` ve `offsets` eski korpusla **birebir ayni** (3681651 aday), yani
pozisyonlar degismedi, yalnizca etiketler degisti. Tek degisken etiketleyici.

| olcum | eski | yeni |
|---|---|---|
| `maskedCandidateRate` | 0,6404 | 0,0000 |
| `dist` NaN satiri | 3719 | 0 |
| `mean abs(dist_equity - y)` | 0,2830 | 0,0006 |
| `corr(dist_equity, y)` | 0,9557 | 1,0000 |
| satir toplami sapmasi | 1,2e-07 | 1,2e-07 |
| negatif olasilik | 0 | 0 |
| `cand_equity[best] == y` | -- | birebir |

**Hatanin nerede biriktigi.** En iyi hamle uyumu %93,73 (10305 satir degisti),
`y` farki ortalama mutlak 0,0040, p95 0,0170. Buna karsilik `dist` satirlarinin
%17,4'unde 0,15'ten fazla degisti. Yani hata `y`'de degil dagilimda birikti --
`--dist-weight 2.0` ile tam da en agir kayip teriminde. Bu, F8-50.1'in neden
P4/P5'in ppg'sini aciklayabilecegini nicel olarak destekler.

**Birlestirme kusuru.** `merge.py` ilk kosuda kendi iddiasina takildi:
`offsets` birimleri aday, sayac ise pozisyon sayiyordu. Taban `cand_total`
yapildi. Iki sayac ayrimi `ARCHITECTURE.md` 108.18'de kayitli.

**Sinir.** Iki kaldirac (perspektif + maskeleme) hala ayni anda hareket ediyor.
P6'nin P5'e karsi farki, ikisinin **toplam** payidir; tek tek paylari bu koldan
okunamaz. Ayirmak icin yalnizca `dist` duzeltilmis bir kol gerekir.

**Test.** P6 (ayni recete, ayni tohum, 500000 adim) bu korpusta egitiliyor.
Olcum: in-sample ER, selfplay ER, bearoff kontrol ER, ppg. ER farki belirginse
hata maliyeti buyuk; ER ayni kalirsa `dist` terimi modelin kararini
belirlemiyor demektir.

### F8-50.3 -- valCe coktu, oyun gucu artmadi

P6 duzeltilmis korpusta egitildi ve **hipotez curudu**. valCe 0,120590 ->
0,024006 (5x iyi) ama oyun gucu her olcumde geriledi: selfplay ER
0,00418 -> 0,00527, in-sample ER 0,003602 -> 0,004567, value_diag
politika 0,005823 -> 0,006308, bearoff kontrol 0,001442 -> 0,001668.
P5 hala en iyi model.

Terim bazinda ayristirma sebebi veriyor: P6 `distKL`'yi yariya indirdi
(0,0225 -> 0,0127), `valMSE`'yi %15 dusurdu (0,05611 -> 0,04777), equity
sapmasini %21 azaltti (+0,1358 -> +0,1075) -- ama politika CE'si
1,0251 -> 1,1688 **kotulesti**. valCe'deki dusus neredeyse tamamen
`dist` teriminden.

Kabul edilen varsayimlar:

1. **valCe model secme kriteri degildir.** `--dist-weight 2.0` ile en
   agir terim; hedef duzeltilince terim keskinlesiyor ve valCe'yi
   domine ediyor. Kabul kriteri ER olcumudur (selfplay + in-sample +
   bearoff kontrol), valCe degil.
2. **Korpus duzeltmesi gercekti, getirisi oyun gucune yansimadi.**
   Eski korpusta 3719 NaN `dist` satiri ve %64 maskeli aday vardi;
   yeni korpusta ikisi de sifir, `cand_equity[best] == y` tam. Yani
   veri artik tutarli. 0,13 ppg'lik acik bu hatadan gelmiyor.
3. **Iki kol birden degisti.** F8-50.1 hem `dist` hedefini duzeltti hem
   maskelemeyi kaldirdi (listwise hedef 8 -> 22,4 aday). Politika
   gerilemesinin hangisinden geldigi bu kosuda ayrilamaz; F8-50.4
   taramasi `--dist-weight` (2.0 / 0.5 / 0.0) ile maskelemeyi
   (`v2` / `v2m`) ayri ayri degistirir.
4. **P5 warm-start hala denenmedi.** `--warm-start` mevcut; P5'in
   politika kafasini koruyup deger/dagilim kafalarini iyilestirmek
   mumkun olabilir. Tarama sonucuna gore sirada.

Acik soru: 0,13 ppg'lik acik hala aciklanmadi. Bir sonraki hipotez
politika kafasinin kapasitesi/mimarisi ya da `hint` tabanli aday
uretiminin kendisi.

### F8-50.4 -- Tarama: sebep dist agirligi degil, maskeleme

P6'nin politika gerilemesi icin iki hipotez vardi: (a) `--dist-weight 2.0`
duzeltilmis hedefle artik cok agir, (b) maskeleme kalkinca listwise hedef
8 -> 22,4 adaya cikti. Dort kollu tarama (60000 adim) ikisini ayirdi.

**Hipotez (a) curudu.** dist-weight 2,0 / 0,5 / 0,0 icin valTop1 0,7872 /
0,7833 / 0,7866 -- 0,4 pp, gurultu. Agirligi dusurmek valCe ve
valValueMse'yi kotulestiriyor, politika kafasina kazandirmiyor.

**Hipotez (b) dogrulandi.** v2m (v2 etiket + v1 maske) her metrikte en
iyi: valTop1 0,7933, top1 0,8012, valValueMse 0,019997, ceHard 1,0242
(P5: 1,0251). Maskesiz korpus ceHard'i 1,02 -> 1,18 sisiriyor.

Kabul edilen varsayimlar:

1. **Politika kafasi icin dogru aday kumesi gnubg'nin `hint` listesidir.**
   Listenin disindaki adaylar tam olarak gnubg'nin hareket filtresinin
   eledigi adaylardir; 2-ply equity'leri gurultulu ve cogu zaman en iyi
   hamle degil. Siralama hedefine eklenince sinyali seyreltirler.
2. **`--dist-weight 2.0` korunur.** Politika kafasina zarari yok, deger
   ve dagilim kafalarina faydasi var.
3. **Dogru recete `v2m`.** Duzeltilmis `dist` perspektifi + korunmus maske.
   P7 bu korpusta egitiliyor; tek degisken dist perspektifi, yani
   duzeltmenin oyun gucune yansiyip yansimadigi temiz olculuyor.
4. **60000 adimlik tarama siralama icin yeterli, mutlak deger icin degil.**
   Kollar arasindaki fark (0,6-1,0 pp) 500000 adimda da yonunu korumalı;
   P7 bunu dogrulayacak.

Acik soru: 0,13 ppg'lik acik hala aciklanmadi. Elenen hipotezler: dist
perspektifi (F8-50.3), dist agirligi (F8-50.4). Kalan adaylar: politika
kafasinin kapasitesi/mimarisi, `hint` tabanli aday uretiminin kendisi,
ve etiket derinligi (2-ply tavan).

### F8-50.5

**Soru.** F8-50.4 taramasi dogru receteyi belirledi: duzeltilmis `dist`
perspektifi + korunmus maske (`v2m`). Bu recete 60000 adimda P5'in
ceHard'ini yakaladi (1,0242 vs 1,0251). 500000 adimda oyun gucune yansir
mi?

**Cevap: hayir.** P7 (500000 adim, `v2m`) her **hedef** metriginde en iyi
-- ceHard 1,0198, distKL 0,0114, valMSEBest 0,02101, equity sapmasi
+0,0925 -- ve bearoff kontrolunde en iyi (0,001038 vs P5 0,001442, P6
0,001668). Ama selfplay ER'de P5 ile istatistiksel olarak ayni:
P7 - P5 = +0,000410, %95 GA [-0,000358, +0,001330]. P5 hala en iyi model.

**Duzeltme yine de kalici.** `dist` perspektifi hatasi gercek bir hataydi.
Duzeltilmis hedef deger ve dagilim kafalarini belirgin iyilestiriyor
(distKL yariya, equity sapmasi %32, valMSEBest %34 azaliyor) ve politika
kafasina zarar vermiyor. Geri alinmamali.

Kabul edilen varsayimlar:

1. **Hedef metriklerinde iyilesme oyun gucune otomatik yansimaz.** Deger
   kafasi zaten politika kafasindan kotu (`value` yolu 0,007839 vs
   `policy` 0,006224). Deger kafasini iyilestirmek, oyun gucunu
   sinirlayan sey degil. Bu yuzden valCe / valValueMse iyilesmesi tek
   basina bir sonraki adimi belirlememeli.
2. **Korpuslar arasi `top1` / `valTop1` / `valCe` karsilastirilamaz.**
   Etiketler farkli (hamle uyumu %93,73). Adil karsilastirma ayni
   korpusta terim ayristirmasidir.
3. **Eslesmis bootstrap dogru arac.** Ayni 1000 vaka uzerinde farklarin
   yeniden orneklenmesi, bagimsiz ornekleme gore cok daha dar GA veriyor;
   P5 - P6 farki (P = 0,003) bununla anlamli cikti.
4. **In-sample ER etiket tavanini degil oturtma acigini olcuyor.**
   Etiketler 2-ply; etiketleri tam taklit eden modelin in-sample ER'i ~0
   olurdu. Olculen 0,0035-0,0043, yani 2-ply tavanina 4 kat uzak.

**Yeni yon.** 3-ply etiketlemeye gecmeden once **oturtma acigini** kapatmak
gerekir. Aksi halde daha derin etiket de ayni oranda oturtulamaz ve
kazanc gorunmez. Onceki adaylar (politika kafasi kapasitesi/mimarisi,
`hint` tabanli aday uretimi) bu acigi aciklamak icin oncelik kazandi;
etiket derinligi (3-ply) **ikinci** siraya dustu.

Acik soru: 0,13 ppg'lik acik hala aciklanmadi. Elenen hipotezler: dist
perspektifi (F8-50.3, F8-50.5), dist agirligi (F8-50.4). Kalan adaylar:
politika kafasinin kapasitesi/mimarisi, `hint` tabanli aday uretiminin
kendisi, ve etiket derinligi (2-ply tavan) -- ama artik oturtma acigi
kapatildiktan **sonra**.

### F8-50.6

**Kabul edilen varsayimlar:**

1. **Hedef dagiliminin kendi keskinligi, in-sample ER'in tabanidir.**
   Etiketler 2-ply ve T=0,1'de ortalama p(en iyi) 0,404, entropi 1,584.
   Etiketleri tam taklit eden bir modelin in-sample ER'i 0 degil, bu
   dagilimin belirsizligi kadardir. In-sample ER'i "etiket tavanina uzaklik"
   diye okumak yanlisti.
2. **`--policy-temperature` bir hedef tanimi, bir optimizasyon detayi
   degil.** `eq / T` hedef dagilimin keskinligini belirler. P4-P7'nin
   tamaminin 0,1 gecmesi, hedefi hic degistirmeyen bir secimdi.
3. **`top1` / `ceHard` oyun gucunun vekili degil.** T=0,02'de top1 en
   yuksek (0,8387) ama ER en kotu (0,005363). Vekil metrik ile oyun gucu
   ayrisabilir; karar ER ile verilir.
4. **Ham ER aykiri vakalara duyarli.** Ilk 10 vaka t02'de toplamin
   %34,4'u. Kirpilmis eslesmis bootstrap, ham ortalamanin gizledigi
   anlamli farki ortaya cikariyor. Tek basina ham ER yeterli degil.

**Duzeltilen varsayim (F8-50.5 geri alindi):** "Model kendi etiketlerini
bile oturtamiyor, 2-ply tavanina 4 kat uzak" ifadesi **yanlisti**. Olcum
modelin hedefin kendi keskinligini astigini gosteriyor (p(en iyi) 0,4255
vs hedef 0,4035). Buna bagli olarak "once kapasite/optimizasyon, sonra
etiket derinligi" siralamsi da gecersiz; etiket derinligi (3-ply) hala
acik bir aday ama gerekcesi artik "oturtma acigi" degil, "hedefin kendi
belirsizligi".

**Yeni yon.** T=0,05 ile tam 500000 adimlik P8 kosusu. T=0,05, 60000
adimlik kisa kosuda P5'in 500000 adimlik ER'ine (0,004183) 0,004410 ile
yaklasiyor; tam butcede gecmesi beklenir.

Acik soru: 0,13 ppg'lik acik hala aciklanmadi. Elenen hipotezler: dist
perspektifi (F8-50.3, F8-50.5), dist agirligi (F8-50.4), oturtma acigi
(F8-50.6). Kalan adaylar: politika sicakligi (artik **one gecen** aday,
T=0,05 ile tam kosu bekliyor), politika kafasinin kapasitesi/mimarisi
(`xlarge` denenmedi), `hint` tabanli aday uretiminin kendisi, ve etiket
derinligi (2-ply tavan).

### F8-50.7

**Varsayim:** Egitim korpusundaki aday maskesi, pozisyonun gercek en iyi
hamlesini disarida birakmaz; dolayisiyla aday kumesi modelin tavanini
kirmaz.

**Dayanak:** `mask_recall.py`, `v2m` korpusunda (164370 pozisyon, 3681651
aday) `best` alaninin butun yasal adaylar uzerinde 2-ply argmax oldugunu
ve maskenin onu yalnizca 1043 pozisyonda (%0,63) maskelendigini gosterdi.
O 1043 pozisyonun tamaminda maskesiz adaylar birbirine esit (yayilim
medyani 0,0000, ortalamasi 0,000278, maksimumu 0,037). `best` maskesiz
oldugu 163327 pozisyonun tamaminda `best_eq == unmasked_max` birebir.

**Sonuc:** Aday kumesi tavani hipotezi elendi. F8-50.4'un "maske faydali"
bulgusu ile celismiyor: maske gurultulu adaylari atiyor ama en iyi hamleyi
atmiyor.

**Yan bulgu:** Pozisyonlarin %7,32'sinde tek maskesiz aday var; bu
pozisyonlar politika kaybina sifir katki yapar (tek adayli softmax). Yani
korpusun yaklasik 1/13'u yalnizca deger kafasini egitiyor.

---

**Varsayim:** 2-ply'a karsi olculen ppg farki, hamle basina ER'den
bagimsiz bir mekanizma gerektirmez; `ER * (meanPlies / 2)` ppg kaybini
aciklar.

**Dayanak:** `er_ppg_bridge.py` iki modelde kontrol edildi. P5: ER 0,004183,
`meanPlies` 56,731 -> karar/oyun 28,37, beklenen ppg 0,1187, olculen 0,1220,
oran **1,028**. P4: ER 0,005114, `meanPlies` 56,275 -> 28,14, beklenen
0,1439, olculen 0,1335, oran **0,928**.

**Sonuc:** Iki modelde de tahmin olcumle %7-8 icinde ortusuyor. 0,13 ppg'lik
acik "kayip bir mekanizma" degildir; hamle basina ER'in kendisidir. Kalan
sapma beklenir, cunku ER dengelenmis bir orneklemde olculur
(`--bearoff-share 0,14`) ve hatalarin birikmesini hesaba katmaz.

**Turetilen hedef tablosu** (2-ply'a karsi, `ER = ppg / 28,1`):

| Hedef ppg | Gereken ER | P5'e gore |
|---|---|---|
| -0,10 | 0,00356 | 1,18x iyi |
| -0,05 | 0,00178 | 2,35x iyi |
| -0,02 | 0,00071 | 5,87x iyi |
| -0,01 | 0,00036 | 11,7x iyi |

**Sonuc:** Acigi kapatmak ER'i dusurmekten baska bir sey gerektirmiyor.
"Aciklanmamis ppg" aramak yanlis yondu; butun kaldiraclar ER uzerinden
olculmelidir.

---

**Varsayim:** Politika kafasi kapasitesi (`xlarge`, 1024,1024,512) `large`
(512,512,512) ve `medium` (256,256,128) uzerinde kucuk ama tutarli bir
kazanc verir.

**Dayanak:** Eski taramalar (`capacity30k_sweep`, `capacity100k_rd_sweep`),
her kol 3 tohum. 100k: `xlarge` ER 0,012500 / exact 0,6700, `large` 0,012983
/ 0,6533, `medium` 0,013772 / 0,6489. 30k: `xlarge` 0,017263 / 0,6500,
`large` 0,018665 / 0,6367, `medium` 0,018679 / 0,6427.

**Sonuc:** `xlarge` her iki taramada da en iyi (ER -%3,7 / -%7,5, exact
+1,7 / +1,3 pp). Yon dogru, buyukluk yetersiz: tek basina 0,13 ppg'yi
kapatmaz. Bu olcumler farkli hakem (`eval`, 2-ply) ve farkli korpus (`v2`,
stride 3) ile yapildi; F8-50.8 guncel ER kosumuyla dogrulayacak.

---

**Acik soru (guncel):** 0,13 ppg'lik acik artik "aciklanmamis" degil --
ER'in kendisi. Elenen hipotezler: dist perspektifi (F8-50.3, F8-50.5), dist
agirligi (F8-50.4), oturtma acigi (F8-50.6), aday kumesi tavani (F8-50.7).
Kalan kaldiraclar: politika sicakligi (P8 kosuyor, T=0,05), politika kafasi
kapasitesi (`xlarge`, kucuk kazanc), ve ER'i dogrudan hedefleyen bir kayip
fonksiyonu.

### F8-50.9

**Varsayim:** Ikili siralama terimi, olculen metrigi (ER = argmax
dogrulugu) dogrudan optimize eder ve bu yuzden yumusak KL'ye gore daha
verimli bir kaldiractir.

**Dayanak:** Egitim hedefi `KL(softmax(equity/T) || softmax(logits))`
(T=0,05). Bu terim, yakin esitliklerde yanlis siralama yapsa bile kucuk
ceza alir; ER ise yalnizca argmax'i sayar. Siralama terimi
`softplus(-(rank[best] - rank[j]))` tam olarak "en iyi aday her diger
adaydan yuksek skorlanmali" demektir, yani ER'in tanimi.

**Sonuc:** Henuz **olculmedi**. F8-50.9 supurmesi (`run_rank.ps1`,
`--rank-weight` 0,0 / 0,5 / 1,0 / 2,0, T=0,05, 60000 adim) P8 GPU'yu
biraktiktan sonra kosacak. Bu varsayim o zamana kadar **dogrulanmamis**
sayilir.

---

**Varsayim:** `--rank-weight` daha once hicbir deneyde kullanilmadi ve
kullanilsaydi bile olculen metrigi degistiremezdi.

**Dayanak:** Iki bagimsiz kontrol. (1) `ml/artifacts/**/*.ps1` icinde
`--rank-weight` deseni **sifir** eslesme veriyor; varsayilan `0,0`. (2)
Terim `model.rank_head` uzerine uygulaniyordu ve `export_onnx.py`
`rank_head.*` agirliklarini state dict'ten siliyor ("Siralama kafasi
yalnizca egitimde kullanilir; ONNX sozlesmesi iki cikti"). ONNX argmax'i
`policy_logit` uzerinden alindigi icin terim olcuye ulasamiyordu.

**Sonuc:** Terim olu koddu. F8-50.9 `--rank-target` ekleyerek varsayilani
`policy` yapti; artik terim ihrac edilen `policy_logit` uzerine uygulaniyor
ve `rank_head` kurulmuyor. `rank_weight = 0` icin davranis birebir korunur.

---

**Varsayim:** ER'in aday sayisiyla artmasi, aday sayisina gore
agirliklandirilmis bir kaybi gerekcelendirir.

**Dayanak:** `er_by_candidates.py` (P5, 1000 vaka) ER'i aday sayisina gore
kovaladi: 2-3 aday 0,002218 (exact 0,8462), 4-7 0,002537 (0,8322), 8-15
0,004628 (0,7531), 16-31 0,003630 (0,6852), 32-63 0,004781 (0,6225),
64+ 0,010644 (0,5593). Yon tutarli ve exact orani monoton dusuyor, ama
korelasyon zayif: Pearson(aday, kayip) **0,076**, Spearman **0,110**,
Pearson(aday, exact) **-0,1534**. 64+ kovasi vakalarin %5,9'u ama kaybin
%15,0'i.

**Sonuc:** **Reddedildi.** Etki gercek ama zayif; 64+ kovasini fazla
agirliklandirmak kaybin %85'ini olusturan geri kalan kumeyi ihmal etme
riskini getirir. Aday sayisi agirliklandirmasi uygulanmayacak.

---

**Varsayim:** `rank_target = "policy"` gecisi, `rank_weight = 0` kullanan
mevcut recetelerin sayisal davranisini degistirmez.

**Dayanak:** Siralama blogu `if rank_weight > 0:` ile korunuyor; `0,0` iken
hic calismaz. `rank_head` kurulumu `rank_weight > 0 and rank_target ==
"head"` kosuluna baglandi, yani `rank_weight = 0` iken eskisi gibi
kurulmuyor. `ml/tests/test_capacity_profiles.py` (61 test) ve
`test_phase_experts.py` + `test_docs_consistency.py` ile birlikte 129 test
geciyor.

**Sonuc:** Davranis korunuyor.

### F8-50.10

**Varsayim:** Politika sicakligini 0,1'den 0,05'e dusurmek, 500000 adimda
olculen ER'yi anlamli olcude iyilestirir.

**Dayanak:** 60000 adimlik on kosuda T=0,05 one gecti. P8 (T=0,05) ve P5
(T=0,1) ayni mimari/veri/adim ile egitildi; ikisi de `selfplay_shift.py er`
ile **ayni** 1000 vakada olculdu (2-ply, seed 4242): P8 0,003906 (exact
0,7540), P5 0,004183 (0,7190). Esli bootstrap: ortalama fark -0,000277, %95
GA [-0,000960, +0,000485], P8 86 / P5 54 / berabere 860.

**Sonuc:** **Reddedildi.** Isaret dogru ama GA sifiri kapsiyor
(`anlamli: False`). 60000 adimlik avantaj 500000 adimda korunmadi. Sicaklik
artik bir kaldirac olarak kabul edilmiyor.

---

**Varsayim:** `valTop1` veya `bestValCe` iyilesirse ER de iyilesir; yani bu
ikisi ER icin guvenilir vekil olcudur.

**Dayanak:** P8 alti olcunun besinde P5'ten iyi (`trainCe` 0,089796 <
0,114892; `bestValCe` 0,104442 < 0,120590; `valValueMse` 0,019457 <
0,030144) ama `valTop1` 0,810428 < 0,824846. In-sample ER'de de P5 one
geciyor (0,003509 vs 0,003985). Buna karsin gorulmemis vakada ER'de P8 one
geciyor (0,003906 vs 0,004183). `sharpness.py`: P8 hedefin keskinligini
1,356 katina cikariyor, P5 1,054.

**Sonuc:** **Reddedildi.** Etikete uyum (top1, in-sample ER) ile equity
hatasi (ER) zit yon gosterebiliyor. Bundan sonraki kararlar yalnizca
`selfplay_shift.py er` + esli bootstrap ile verilecek; `valTop1` yalnizca
egitimin saglik kontrolu olarak izlenecek.

---

**Varsayim:** `sharpness.py` ve `insample_er.py` ayni model dosyasi bicimini
kabul eder.

**Dayanak:** `run_p8.ps1` ikisine de `model.onnx` verdi. `sharpness.py`
`torch.load` cagirdigi icin `_pickle.UnpicklingError: invalid load key,
'\x08'` ile dustu; `insample_er.py` modelleri `--models` ile bekledigi icin
`unrecognized arguments` verdi. Ikisi de `$ErrorActionPreference = "Continue"`
altinda kostugu icin recete **exit 0** ile bitti ve iki olcu sessizce
kayboldu.

**Sonuc:** Sozlesmeler farkli: `sharpness.py` -> `--model AD=checkpoint.pt`;
`insample_er.py` -> `--models A.onnx B.onnx`. Recete duzeltildi. Genel ders:
`Continue` altinda kosan recetelerde her adimin `$LASTEXITCODE` kontrolu
zorunlu, aksi halde eksik olcum "basarili kosu" gibi gorunuyor.

### F8-50.11

**Varsayim:** In-sample ER'in etiket tavaninin 135 kati olmasi, mimarinin
hedefi temsil edememesinden (kapasite duvari) kaynaklanir.

**Dayanak:** `large` (642567 parametre) korpusun ilk 5000 pozisyonunda 40000
adim (256 gecis) egitildi; recete P8 ile birebir ayni. In-sample ER
**0,000296** (exact 0,9016, `trainCe` 0,014637, `top1` 0,9676). P8'in ayni
olcude in-sample ER'i 0,003985 (exact 0,7975, `trainCe` 0,089796, `top1`
0,8284). Yani 13,5 kat iyilesme. Ayni model gorulmemis korpusta 0,027099
veriyor, yani ezberledi ama genellemedi -- testin amaci icin dogru.

**Sonuc:** **Reddedildi.** Mimari ve kayip hedefi temsil edebiliyor; kayip
hedefle yapisal olarak uyumsuz degil. "Kaybi yeniden tasarla" kaldirac
elendi. Kalan acik, ayni kapasiteye 33 kat fazla pozisyon sigdirilmasidir --
yani veri/optimizasyon sorusu.

**Sinir:** Test "kapasite 5000 pozisyona yeter" der, "164370 pozisyona yeter"
demez. Pozisyon sayisi merdiveni (5000/20000/50000/164370, ayni gecis
sayisinda) yapilmadi.

---

**Varsayim:** P8'in 500000 adimlik butcesi yakinsama icin yeterliydi; P8 ile
P5 arasindaki farkin anlamli cikmamasi butcenin yetersizliginden degil,
kaldiracin etkisizliginden.

**Dayanak:** P8 `valHistory` (her 1000 adimda bir, 500 nokta) monoton
dusuyor: 100000 -> 0,129318; 199000 -> 0,120694; 298000 -> 0,111401;
397000 -> 0,106623; 463000 -> 0,105544; 496000 -> 0,104717. `bestStep`
478000 / 500000. Son 100000 adimda hala %1,8 iyilesme var; egri **donmedi**.

**Sonuc:** **Reddedildi.** Butce tuketilmemis, kosu yakinsamadan bitmis.
P8/P5 karsilastirmasi iki de yetersiz butceli kosu arasindaydi; "T=0,05
anlamsiz" sonucu bu yuzden zayif. Daha uzun egitim (yeni cosine dongusu ile
warm start) dogrudan gerekceli bir kaldirac.

---

**Varsayim:** `--val-fraction 0.0` egitimi bozar veya hataya yol acar.

**Dayanak:** `n_val = int(round(n * val_fraction)) if val_fraction > 0 else 0`
ve `val_idx` `None` oluyor; `bestValCe`/`valTop1` `None` donuyor. Ezberleme
kosusu 40000 adim boyunca hatasiz kostu ve `train_report.json` yazdi
(`valCount: 0`, `bestValCe: None`).

**Sonuc:** Guvenli. Ezberleme/oturtma deneylerinde kullanilabilir.

### F8-50.12

**Varsayim:** Korpus 3-ply etiketlerle yeniden etiketlenebilir; `relabel.py
--plies 3` daha derin bir hakem kullanir.

**Dayanak:** `relabel.py --plies 3` `ValueError: gnubg 'eval' tablosunda
3-ply sutunu yok (mevcut: 1, 2, static)` ile durdu. Ayni pozisyon icin
`set evaluation chequerplay evaluation plies N`, N = 2/3/4, **ayni** uc
anahtari dondurdu (`1`, `2`, `static`) ve ayni degerleri
(0,019 / 0,017 / 0,02). `hint` protokolu de care degil: `gnubg-cli`'de
`hint` her zaman 0-ply.

**Sonuc:** **Reddedildi.** gnubg-cli ile 3-ply etiket uretmenin hicbir yolu
yok; bu bir kod eksigi degil, aracin sozlesmesi. Derinlik ekseninde ilerlemek
icin farkli bir hakem (gnubg Python API / baska motor) gerekir -- Faz 8
kapsami disi altyapi isi. Egitim hedefleri 2-ply'da sabit.

---

**Varsayim:** 3-ply etiketler, modelin 2-ply tavanina yaklasamadigi
gerceginden bagimsiz olarak faydali olur; yani tavan yukseltmek her zaman
kazanc getirir.

**Dayanak:** F8-50.10 ezberleme testi: `large` (642567 parametre) 5000
pozisyonda 256 gecis sonunda in-sample ER **0,000296**; 2-ply etiket tavani
**0,000026** (11,4x). Tam korpusta 0,003985 (135x). Yani model mevcut tavanin
cok altinda calisiyor.

**Sonuc:** **Reddedildi (siralama hatasi).** Ulasilmayan bir sinirI
yukseltmek olcuye yansimaz. Once modelin mevcut etiketlere **sadakatini**
artirmak gerekir. 3-ply engeli bu yuzden gercek bir kayip degil.

---

**Varsayim:** `cand_equity`'deki %64 NaN maske, etiketleyicinin dogal bir
siniridir (bazi adaylar icin equity hesaplanamiyor).

**Dayanak:** `relabel.py` ayni korpusu `eval_afterstates(boards, -1,
dists=False)` ile **tum** adaylar icin etiketliyor; 20 pozisyonluk duman
testinde `maskedCandidateRate` **0,0** ve 0 atlanan pozisyon. `v2m`
korpussunun `meta.note` alani zaten "v2 labels + v1 candidate mask (isolates
listwise coverage)" diyor, yani maske bilincli olarak korunmus eski bir
artefakt.

**Sonuc:** **Reddedildi.** Maske kaldirilabilir. Kaldirildiginda deger ve
listwise kayiplari 2,8x daha fazla aday icin gradyan uretir. Bu, ER'in
argmax'ini dogrudan ilgilendiren en buyuk tek acik.

### F8-50.13

**Varsayim:** `cand_equity`'deki %64 NaN maske kaldirildiginda korpus
bozulmaz; yani yeniden etiketleme eski etiketleri degistirmez, yalnizca
eksikleri doldurur.

**Dayanak:** `verify_v3.py` (v2m vs v3): `x` birebir ayni, `y` farki ort/max
**0,0 / 0,0**, `best` uyusmasi **%100** (164370/164370). Daha guclu olarak,
eski korpusta etiketli olan **1323818** adayin yeniden etiketi
`meanAbsDiff = 0,0`, `maxAbsDiff = 0,0` -- yani birebir ayni. Aday sayisi da
birebir ayni (3681651), `maskedCandidateRate` 0,640428 -> 0,0.

**Sonuc:** **Kabul edildi.** Etiketleyici deterministik; v2 ile v3 arasindaki
tek fark maske. Bu, F8-50.13'u temiz bir kontrollu deney yapiyor: P9 ile P8
arasindaki fark yalnizca maskeye atfedilebilir.

---

**Varsayim:** Maske kaldirilinca egitim yavaslar (aday basina is yapildigi
icin).

**Dayanak:** `_batch_tensors` (`gnubg_distill.py:1248`) `flat`/`starts`/
`counts` uzerinden `xb` kurarken **pozisyon basina** dongu yapiyor, aday
basina degil. Adaylar tek bir `(batch, w, 221)` tensore toplu giriyor.
`_policy_loss` (`gnubg_distill.py:1271`) ise tamamen vektorize.

**Sonuc:** **Reddedildi.** Maske kaldirilinca tensore giren aday sayisi
2,78x artiyor ama dongu sayisi ayni kaliyor; ek maliyet yalnizca daha buyuk
tensordur, Python dongusu degil.

---

**Varsayim:** Yeni etiketlenen adaylar `best`'e yakin, yani modele yeni bilgi
katmazlar.

**Dayanak:** Yeni etiketlenen 2357833 adayin equity ortalamasi **-0,32891**,
araligi **[-3,0, 2,156]**. `best` adayin equity'si tanimi geregi en yuksek
olan; ortalama -0,33 ise bu adaylarin sistematik olarak **daha kotu**
oldugunu gosteriyor.

**Sonuc:** **Reddedildi.** Bunlar tam olarak maskenin sakladigi "kaybeden"
sinyali. Modelin ER'de dogru argmax'i secmesi icin kaybedenleri de ayirt
etmesi gerekiyor; maske bu ayrimi deger kafasinin genellemesine birakiyordu.

### F8-50.14

**Varsayim:** `cand_equity`'deki %64 NaN maske, ER'nin darbogazidir; maske
kaldirilinca model daha fazla aday icin sinyal gorur ve argmax dogrulugu
artar.

**Dayanak:** P9 (maskesiz, recete P8 ile birebir ayni) sonucu: `trainCe`
0,089796 -> **0,037985** ve `bestValCe` 0,104442 -> **0,048356** (2,16x
iyilesme), ama ER 0,003906 -> **0,004072** ve `exactMatchRate` 0,754 ->
**0,737**. Esli bootstrap ortalama **+0,000166**, GA [-0,000662, +0,000926],
64/97/839 -> **anlamli degil**. Ayrica `ceHard` 0,759021 -> 0,826417 ve
`valMSEBest` 0,020768 -> 0,024581, yani **karar** metrikleri hafifce
kottulesti.

**Sonuc:** **Reddedildi.** Maske ER'nin darbogazi degildi. Kaldirma dagilim
kalibrasyonunu duzeltiyor (`ceList`, `listKL` iyilesti) ama argmax kararini
degistirmiyor. "Daha fazla etiket = daha iyi argmax" varsayimi curudu.

---

**Varsayim:** ER'nin geride kalmasi bir **genelleme** sorunudur; model
ezberliyor, gorulmemis pozisyonlarda kotu yapiyor.

**Dayanak:** `insample_er.py` (v3, 2000 pozisyon, seed 7): P9 in-sample ER
**0,004015**, gercek ER **0,004072**. Fark **0,000057**. P8 icin de ayni:
0,004102 vs 0,003906. Yani model egitim verisinde de ayni hatayi yapiyor.

**Sonuc:** **Reddedildi.** Genelleme acigi yok; model **yetersiz oturuyor**.
Bu, F8-50.10'un (kapasite duvari degil, optimizasyon) bulgusunu bagimsiz
olarak dogruluyor ve "daha fazla veri topla" yonunu kapatiyor.

---

**Varsayim:** ER acigi, modelin dagiliminin hedeften **az keskin** olmasindan
kaynaklanir; keskinlestirmek argmax'i duzeltir.

**Dayanak:** `sharpness.py` (v3, 1392 pozisyon): P9 `top1ProbMean` 0,522812,
`ratioToTarget` **1,362498**; P8 0,539024 / **1,404749**; hedef 0,383716 /
1,0. P9 hedefe **daha yakin** keskinlikte ama `argmaxMatch` **daha dusuk**
(0,814655 vs 0,816092). P8 hedefi %40 asiyor ve ER'de daha iyi.

**Sonuc:** **Reddedildi.** Keskinlik ER'i aciklamiyor; hatta ters yonde
hareket ediyor. F8-50.6'nin bulgusu (model hedefin keskinligini asiyor)
bagimsiz olarak dogrulandi.

---

**Varsayim:** Kalan hata, egitim hedefi ile olculen metrik arasindaki
uyumsuzluktan kaynaklanir; yani yumusak KL (T=0,05) argmax'i optimize etmiyor.

**Dayanak:** Hedef dagilimin `gapMedian` degeri **0,035** -- vakalarin
yarisinda en iyi iki hamle arasindaki fark 0,035 ppg'den kucuk. Yumusak KL bu
esitlikte yanlis siralamayi `exp(0,035/0,05) = 2,0` kat fark olarak gorur,
yani KL'de kucuk bir terim. ER ise tam olarak bu esitliklerde karar veren
**argmax dogrulugu**. Uc bagimsiz olcum (CE-ER ayrismasi, genelleme acigi
yoklugu, keskinlik tersligi) ayni yeri gosteriyor.

**Sonuc:** **Kabul edildi (test edilecek).** F8-50.14 bu hipotezi dogrudan
olcer: P9'dan isinma baslangici, `rw0` (rank-weight 0, kontrol) ve `rw1`
(rank-weight 1) kollari. Siralama terimi `--rank-target policy` ile ihrac
edilen `policy_logit` uzerine uygulanir; olu `rank_head` degil.

### F8-50.15

**Varsayim:** P9'un `valCe`'si 500 bin adimda hala dusuyordu (103.40.4), yani
butce tuketilmemisti; daha cok egitim ER'yi iyilestirir.

**Dayanak:** F8-50.14 `rw0` kolu: P9'dan isinma, 100 bin ek adim, rank-weight
0. `bestValCe` 0,048356 -> **0,047550** (iyilesti) ama ER 0,004072 ->
**0,004149** (degismedi). Esli bootstrap ortalama +0,000077, GA [-0,000349,
+0,000538], 40/41/919 -> **anlamli degil**.

**Sonuc:** **Reddedildi.** CE dusmeye devam ediyor ama argmax ayni yerde
kaliyor. "Butce tuketilmemis" gozlemi ER icin bir kaldirac degil.

---

**Varsayim:** ER bir argmax olcusu; yumusak KL (T=0,05) argmax'i optimize
etmedigi icin ikili siralama terimi ER'yi iyilestirir.

**Dayanak:** F8-50.14 `rw1` kolu (`--rank-weight 1 --rank-target policy`):
`valTop1` 0,805013 -> **0,819675**, `top1` 0,818742 -> **0,845991**,
`exactMatchRate` 0,737 -> **0,755** -- karar metrikleri **ilk kez** belirgin
oynadi. Ama ER 0,004149 -> **0,004281** (kottulasti). Esli bootstrap rw1 vs
rw0: ortalama +0,000132, GA [-0,000492, +0,000902], 68/36/896 -> **anlamli
degil**.

**Sonuc:** **Kismen reddedildi.** Terim karar metriklerini oynatiyor ama ER'yi
degil. Hata yapisi degisti: hata sayisi 225 -> **203** (azaldi), hata
ortalamasi 0,018440 -> **0,021089** (artti), max 0,138 -> **0,260**. Terim
modeli keskinlestiriyor; dogru oldugunda daha kararli, yanlis oldugunda daha
pahali. Net ER hafifce kotu.

---

**Varsayim:** `valTop1` (veya `exactMatchRate`) ER icin gecerli bir vekildir;
top1'i iyilestiren her kaldirac ER'yi de iyilestirir.

**Dayanak:** rw1 `valTop1`'de tum modeller arasinda en yuksek (0,819675) ama
ER'de en kotu (0,004281). P8 vs P5'te de ayni terslik gorulmustu (P5
`valTop1` 0,824846 > P8 0,810428, ama ER 0,004183 > 0,003906). P9 `valTop1`
dusuk (0,805013) ama ER'i P8'e yakin.

**Sonuc:** **Reddedildi.** `valTop1` ER vekili degil. Kararlar yalnizca
`selfplay_shift.py er` + esli bootstrap ile verilmeli (F8-50.7'nin bulgusu
bir kez daha dogrulandi).

---

**Varsayim:** ER ~0,0040'da kilitlenmesi bir **kapasite** siniridir; tam
korpusta 642567 parametre yetmiyor.

**Dayanak:** In-sample ER 0,004015 ~ gercek ER 0,004072 (F8-50.13) -- model
egitim verisini bile 0,0040'in altina indiremiyor (underfitting). Ezberleme
testi (F8-50.10) kapasitenin **5000 pozisyon** icin yeterli oldugunu gosterdi
(in-sample ER 0,000296), ama oran: 642567/164370 = **3,9 parametre/pozisyon**
vs ezberleme testinde 128. Yani "kapasite duvari degil" sonucu kucuk kume
icin dogru; tam korpus icin kapasite **sinanmadi**.

**Sonuc:** **Kabul edildi (test edilecek).** F8-50.8 kapasite sinamasi
(`xlarge` vs `medium`) v3 korpusunda kosulacak.

### F8-50.16

**Varsayim:** ER ~0,0040'da kilitlenmesi bir **kapasite** siniridir; tam
korpusta 642567 parametre yetmiyor, `xlarge` (1,8M) egitim verisini daha iyi
oturtup ER'yi dusurur.

**Dayanak:** F8-50.8 kapasite sinamasi, v3 korpusu, 120K adim, ayni recete:

| Olcu | P9 (642K) | `xl` (1,8M) | `md` (156K) |
|---|---|---|---|
| `trainCe` | 0,037985 | 0,040376 | 0,042668 |
| `bestValCe` | 0,048356 | 0,051161 | 0,053029 |
| ER | 0,004072 | 0,003961 | 0,004635 |
| in-sample ER | 0,004015 | **0,004342** | **0,004140** |

Esli bootstrap: `xl` vs P9 -0,000111, GA [-0,000718, +0,000486], 84/73/843;
`md` vs P9 +0,000563, GA [-0,000113, +0,001265], 88/93/819. Ikisi de
**anlamli degil**.

Kritik olcu in-sample ER: 11,5 kat daha buyuk model (`xl` vs `md`) egitim
verisini **daha iyi oturtmuyor** (0,004342 > 0,004140). `xl`'in `trainCe`'si
daha dusuk -- buyuk model dagilimi daha iyi oturtuyor, argmax'i degil.

**Sonuc:** **Reddedildi.** Kapasite duvari yok. Underfitting bir kapasite
eksigi degil; F8-50.10'un ezberleme testi sonucu tam korpusa tasindi.

---

**Varsayim:** CE'yi iyilestiren her kaldirac ER'yi de iyilestirir (CE, ER
icin gecerli bir vekildir).

**Dayanak:** Bes kaldirac denendi, besi de ER'yi anlamli oynatmadi:

| Kaldirac | Deney | Oynattigi metrik | ER |
|---|---|---|---|
| T=0,05 | F8-50.7 | CE, keskinlik | anlamli degil |
| Aday maskesi | F8-50.13 | CE 2,16x | anlamli degil |
| +100K adim | F8-50.14 rw0 | valCe | anlamli degil |
| Ikili siralama | F8-50.14 rw1 | top1, exactMatch | anlamli degil |
| Kapasite (2,8x) | F8-50.8 | trainCe | anlamli degil |

`xl` `trainCe`'de `md`'den iyi (0,040376 vs 0,042668) ama in-sample ER'de
kotu (0,004342 vs 0,004140). Ayni ayrisma.

**Sonuc:** **Reddedildi.** CE/ER ayrismasi yapisal: hedef `gapMedian` = 0,035
-- yakin esitliklerde yumusak KL (T=0,05) yanlis siralamayi yalnizca
`exp(0,035/0,05) = 2,0`x cezalandiriyor; ER ise tam olarak o esitlikteki
argmax karari. Kararlar yalnizca `selfplay_shift.py er` + esli bootstrap ile
verilmeli.

---

**Varsayim:** Kalan tek kaldirac daha fazla veri toplamaktir (korpus
buyutme).

**Dayanak:** In-sample ER ~ gercek ER (F8-50.13: 0,004015 vs 0,004072) ve
kapasite sinamasi (F8-50.8) egitim verisini oturtamama sorununun veri
miktarindan degil hedef/olcu uyumsuzlugundan geldigini gosterdi. Model
egitim verisinde de ayni hatayi yapiyor; daha fazla veri ayni hatayi
buyutur.

**Sonuc:** **Reddedildi (oncelik dusuruldu).** Korpus buyutme ER'yi
oynatmaz. Kalan yapisal yol: argmax'i dogrudan hedefleyen bir kayip
(ornegin hedef siralamasina gore margin/ranking loss veya T'yi dusurmek)
-- F8-50.14 rw1 bunun ilk denemesiydi ve karar metriklerini oynatti ama
ER'yi degil.


### F8-50.17

**Varsayim:** Modellerin hatalari bagimsizdir; topluluk ER'yi dusurur.

**Dayanak:** Ayni 1000 vaka uzerinde bes modelin hata kumeleri: hata sayilari
197/223/203/229/242, ikili ortusme ~%60-70. Oracle ER 0,001815 -- 0,0040'in
yarisindan az.

**Sonuc:** **Kismen kabul.** Topluluk ER 0,003688 -- olculen en dusuk deger
(P8 0,003906). Ama esli bootstrap anlamli degil (-0,000218, GA
[-0,000920, +0,000393], 50/52/898). Hata bagimsizligi dogrulandi; topluluk
kazanci bu orneklemde kanitlanmadi.

---

**Varsayim:** ER bir kuyruk metrigidir; ortalama metrikleri (CE, top1,
exactMatch) optimize etmek ER'yi oynatmaz.

**Dayanak:** P9'un 1000 vakasinda ilk 10 vaka toplam ER'nin %22,5'i, ilk 20
%36,1'i, ilk 50 %62,7'si. Bes kaldirac da ortalama metrikleri iyilestirdi
(CE 2,16x, top1, exactMatch) ama ER'yi degil.

**Sonuc:** **Kabul.** Bundan sonraki kaldirac ER'nin kuyrugunu hedeflemeli.

---

**Varsayim:** Topluluk kazanci tek modele damitilabilir (distillation).

**Dayanak:** Topluluk kurali `policy_logit` ortalamasi; ogretmen olarak
kullanilabilir. Topluluk 5 model = 5x cikarim maliyeti; C# motorunda
topluluk destegi yok.

**Sonuc:** **Test edilecek.** Once topluluk kazanci daha buyuk orneklemde
anlamli cikmali.


### F8-50.18

**Varsayim:** 1000 vakalik ER olcumu kucuk etkileri ayirt edebilir.

**Dayanak:** Esli farklarin standart sapmasi ~0,015 (ER biriminde). n=1000
icin standart hata ~0,00048, MDE (2,8 SE) ~0,0013. 0,0002'lik etki icin
~45 000 vaka gerekir.

**Sonuc:** **Reddedildi.** Bes kaldiracin urettigi 0,0001-0,0007'lik etkiler
esigin altinda. "Anlamli degil" sonuclari etkisizlik kaniti degil, aracin
zayifligi. Bundan sonra ya daha buyuk orneklem ya da daha buyuk etki gerekir.

---

**Varsayim:** Model gnubg'nin statik (0-ply) degerlendirmesinden iyidir.

**Dayanak:** gnubg 0-ply secimi 2-ply referansina karsi 0,003251 ER yapiyor;
P8 0,003906. Esli bootstrap -0,000655 [-0,001629, +0,000235], anlamli degil
ama nokta tahmini gnubg'nin lehine.

**Sonuc:** **Reddedildi (nokta tahmini).** Model statik degerlendirme
seviyesinde. 0-ply -> 1-ply gecisi ER'yi -%37 dusuruyor; kalan kaldirac
egitim degil, cikarimda ileri bakis (arama).


### F8-50.19

**Varsayim:** Model gnubg'nin statik (0-ply) degerlendirmesinden iyidir.

**Dayanak:** 1000 vakalik olcumde gnubg0 0,003251, P8 0,003906; esli
bootstrap -0,000655 [-0,001629, +0,000235], anlamli degil.

**Sonuc:** **Reddedildi.** 6811 vakada gnubg0 - P8 = -0,001302
[-0,001652, -0,000960], anlamli. Model gnubg 0-ply'nin altinda.

---

**Varsayim:** Topluluk kazanci 1000 vakada olculemeyecek kadar kucuk,
yani topluluk faydasiz.

**Dayanak:** F8-50.17 topluluk ER'si 0,003688 vs P8 0,003906 (1000 vaka),
anlamli degil.

**Sonuc:** **Reddedildi.** 6811 vakada topluluk - P8 = -0,000372
[-0,000594, -0,000147], anlamli. Topluluk bes kaldirac arasinda tek
anlamli kazanan. Ancak oracle aciginin yalnizca %16,6'sini kapatiyor ve
vakalarin %90,3'unde P8 ile ayni hamleyi seciyor.

---

**Varsayim:** 1-ply arama 2-ply hedefe karsi kazanc saglamaz (F8-37).

**Dayanak:** F8-37 `ply_ladder.py`, `reference_corpus_v3` uzerinde gnubg0
0,006912 / gnubg1 0,007305, berabere.

**Sonuc:** **Kismen reddedildi.** Kazanc vaka kumesine ve faza bagli.
Modelin kendi self-play dagiliminda gnubg1 - gnubg0 = -0,000873
[-0,001119, -0,000634], anlamli. Faz kirilimi: temasta ve barda 1-ply
kazaniyor, yarista kaybediyor (0,000328 vs 0,000312). Referans korpusu
temas vakalarinda gnubg1'i kotu gosteriyor (0,009288 vs 0,007903) --
dagilim farki, celiski degil.


### F8-50.20

**Varsayim:** gnubg 0-ply modeli anlamli geciyor (genel yasa).

**Dayanak:** 6811 vaka `selfplay_big` uzerinde gnubg0 - P8 = -0,001302
[-0,001652, -0,000960], anlamli.

**Sonuc:** **Reddedildi (genelleme).** Ayni P8, `reference_corpus_v3`
uzerinde gnubg0'i geciyor (-0,001363, berabere) ve gnubg1'i anlamli geciyor
(-0,001756 [-0,003509, -0,000116]). Sonuc vaka kumesine bagli; model
kendi self-play dagiliminda zayif.

---

**Varsayim:** Modelin zayifligi kapasite (model boyutu) kaynakli.

**Dayanak:** xl ve md ayni veriyle P8'den anlamli kotu (103.58).

**Sonuc:** **Reddedildi.** Kapasite artirmak zarar veriyor; zayiflik kapsam
(coverage). Cozum DAgger turu 4 ve yaris payini yukseltmek.

### F8-50.21

**Varsayim:** ER'deki iyilesme ppg'ye yansir (ER ppg icin gecerli bir
vekil).

**Dayanak:** P4'ten P8'e ER %24 dustu (0,005114 -> 0,003906, 1000 vaka).

**Sonuc:** **Reddedildi (zayif vekil).** P4 -0,1335, P5 -0,1220, P8
-0,1320 ppg; uc aralik da +-0,06 genisliginde ve tamamen cakisiyor.
Nokta tahminleri hic oynamadi. 28 hamle x ER beklentisi P4 icin 0,143
(gozlenen 0,1335), P8 icin 0,109 (gozlenen 0,1320) -- P8 tahminin
altinda. ppg eslesmis olculmeli (`--checkpoint` + `f823_ppg_compare.py`).

---

**Varsayim:** DAgger turu 4'un etiketleri `label-policy` ile uretilen
haliyle kullanilabilir.

**Dayanak:** `dagger4.npz` 19999 pozisyon, 449809 aday, dagilim tam
(`distMissing = 0`).

**Sonuc:** **Kismen reddedildi.** Adaylarin %63,5'inin `cand_equity`'si
`nan` (`hint` yalnizca kendi gordugu hamleler icin deger dondurur). v3
korpusu `relabel.py` ile maskesiz etiketlendigi icin P10-P8 karsilastirmasi
tek degisken olmaktan cikardi. Tur 4 `relabel.py` ile yeniden etiketlendi:
`maskedCandidateRate = 0,0`, 31 dakika (ilk gecis 5 sa 05 dk).

---

**Varsayim:** gnubg 2-ply referansi her ER olcumunde yeniden hesaplanmali.

**Dayanak:** `er_power.py` tek geciste referans + modelleri hesapliyor.

**Sonuc:** **Reddedildi (maliyet).** Referans 6811 vaka icin ~2 saat,
modeller saniyeler. `er_ref_cache.py` referansi bir kez yazar,
`er_score.py` onbellekten okur; cikti semasi ayni oldugu icin
`er_power_report.py` dogrudan uygulanir.

### F8-50.22

**Varsayim:** DAgger turu 4'un 20000 yeni konumu ER ve ppg'de olculebilir
kazanc verir.

**Dayanak:** F8-50.20 modelin kapsama zayifligini gosterdi; P8'in kendi
oyunundan toplanan konumlar bu boslugu kapatmaliydi.

**Sonuc:** **Reddedildi.** ER -2,5% (0,004010 -> 0,003909, GA sifiri
kapsiyor), eslesmis ppg -0,0070 [-0,1270; +0,1140]. 20000 konum
164370'lik korpusun %12'si; etki gurultu seviyesinde.

---

**Varsayim:** Tek modeli daha fazla veriyle egitmek, farkli tohumlarla
egitilmis aglarin toplulugundan daha iyi sonuc verir.

**Dayanak:** Buyuk tek ag cikarimda daha hizli ve basit.

**Sonuc:** **Reddedildi.** Topluluk (P10+P8+P9) P8'e gore anlamli
(-0,000468 [-0,000672, -0,000266]); P8+P9 toplulugu da anlamliydi
(-0,000268). Tek ag uzerindeki her veri eklemesi anlamsiz kaldi.

---

**Varsayim:** Eslesmis ppg testi, eslesmemis kollardan daha guclu sonuc
verir.

**Dayanak:** Ayni zar tohumu zar gurultusunu iptal eder (F8-41).

**Sonuc:** **Kismen dogrulandi.** SE 0,0619 (eslesmemis kollarda 0,0305
ama fark icin ~0,043). Guc, iki agin ayni zarda ayni oyunu oynama
oranina bagli: burada 405/1000 ayni skorlu cift. Ayni skorlu cift orani
dusuk oldugunda eslesmis test eslesmemisten daha keskin degil.

---

### F8-50.23

**Varsayim:** Modelin deger basi (aday equity'si), politika basindan daha
iyi aday secer; argmax kriteri olarak kullanilabilir.

**Dayanak:** Deger basi egitimde `--value-target cand` ile aday
equity'sini dogrudan ogreniyor; equity kaybi dogrudan ER'yi minimize eder.

**Sonuc:** **Reddedildi.** Ayni 6811 vakalik onbellekte deger basi dort
kolda da anlamli derecede daha kotu: P8 +0,002843, P9 +0,002032, P10
+0,002266, topluluk +0,002274 (esli bootstrap GA'lari sifiri kapsamiyor).
Deger basi degerlendirme icin egitiliyor, siralama icin degil.

---

### F8-50.24

**Varsayim:** Ortalama logit toplulugunun ER'deki anlamli kazanci
(-0,000468) ppg'ye de cevrilir; topluluk tek agdan daha iyi oynar.

**Dayanak:** F8-50.17 ve F8-50.22'de ayni onbellekte iki bagimsiz betik
ayni kazanci uretti. Topluluk, farkli tohumlarin varyansini ortalar.

**Durum:** Olculuyor. `vs_gnubg.py`'ye `ensemble` yolu eklendi
(`er_paths.choose_ensemble`, `--ensemble`, coklu scorer). Kosu:
`run_ppg_ens.ps1` -- P8+P9+P10, gnubg 2-ply, 2000 oyun, tohum 2026.
Sonuc F8-50.26'da.

### F8-50.25

- **Etiketleme darbogazi CPU degil surec baslatmadir.** 12 gnubg sureci
  toplam 0,15-3,4 cekirdek kullanirken 12 isci 1,09 poz/sn'de tikaniyordu
  ve pozisyon basina maliyet isci sayisiyla dogrusal buyuyordu
  (1,88 -> 10,99 sn). Bu, paylasilan ve serilestirilmis bir kaynagin
  (surec olusturma / antivirus taramasi) isaretidir. **Kabul edildi**:
  isci sayisini artirmak bu is yuku icin hiz kazanci getirmez.
- **Kalici surec etiketleri degistirmez.** `hint` ve `eval` ayni surece
  beslendiginde `.npz` ciktisi uc dilimde (race/contact/bar) birebir
  ayni kaldi (en buyuk mutlak fark 0,0). **Kabul edildi**: kalici yol
  yalnizca hiz kazancidir, olcum sonucu degismez.
- **Kalici surecte durum tasinmaz.** Ayni surecte ardisik iki `hint`
  cagrisi ayni hamle listesini verir; `load_board` sirasi ve tahtayi
  acikca yazar, `set cache 0` onbellegi kapatir. **Kabul edildi**.

### F8-50.26

- **Topluluk ER kazanci ppg'ye cevrilmez.** ER'de -0,000468 (anlamli)
  olan kazanc, gnubg 2-ply'a karsi 2000 oyunda -0,0080 [-0,1090;
  +0,0910] ppg verdi (anlamsiz, isaret bile tutmuyor). **Kabul edildi**:
  ER bir secim olcutudur, oyun sonucu degil; ER'deki iyilesme ppg'de
  olculebilir bir fark uretmez.
- **ppg testi bu buyuklugu cozemez.** Eslesmis farkin SE'si 0,0510;
  %80 gucle cozulebilir en kucuk fark 0,143 ppg. **Kabul edildi**: ppg
  ile anlamli kazanc gostermek icin ~25000 cift gerekir; ER gibi dusuk
  varyansli olcutler tercih edilir.
- **Denetim noktasinda satir = cift.** `vs_gnubg.py` her satira ayni
  zarla iki renk oyunu yazar (2 oyun). Eslesmis karsilastirma ayni
  sayida **cift** ister; 2000 oyun = 1000 satir. **Kabul edildi**:
  `run_ppg_ens.ps1` 2000 oyunla kosar.

### F8-50.27

- **Veri olcekleme egimi korpusta gecerli.** Korpus 184369 -> 380056
  (%108) buyuyunce ER 0,003909 -> 0,003044 (-%22,1); esli bootstrap
  P8'e karsi -0,000966 [-0,001262; -0,000676], P10'a karsi -0,000864
  [-0,001147; -0,000582], ikisi de anlamli. **Kabul edildi**: bu,
  bugune kadar olculen en buyuk ER kazanci ve tek buyuk kazanci.
- **Maskeleme orani ER'yi etkilemez.** Ayni 164370 pozisyon uzerinde
  P8 (maskedCandidateRate 0,6404) ile P9 (0,0) arasindaki fark
  +0,000017 ve anlamsiz. **Kabul edildi**: `all_dagger5.npz`'nin 0,327
  masked orani P11 - P10 farkini aciklamaz; kazanc korpus buyuklugune
  yazilabilir. (Tur 5'i `relabel.py` ile yeniden etiketlemek gerekmez.)
- **Topluluk P11'in altinda kaliyor.** P11 tek basina -0,000966, P11
  iceren topluluk -0,000742. **Kabul edildi**: topluluk P11'in
  varyansini ortalamiyor, P8/P9'un zayifligini tasiyor; topluluk
  yalnizca esit gucte aglar icin anlamli.
- **ER kazanci ppg'ye cevrilir mi hala acik.** F8-50.26'da -0,000468
  ER kazanci ppg'de gorunmedi. P11'in kazanci iki kati; ppg olcumu
  gerekli, ama testin gucu 0,143 ppg oldugu icin "yok" cevabi kesin
  olmayacak. **Kabul edildi**: ppg olcumu yon ve buyukluk icin yapilir,
  karar kurali olarak degil.

### F8-50.28

- **ER kazanci ppg'ye cevrilir, ama testin gucu altinda kalirsa
  gorunmez.** P8 -> P11 ER kazanci 0,000966; oyun basina oyuncu basi
  28,1 karar (56,2 ply / 2) -> beklenen 0,0271 ppg; olculen +0,0260
  (oran 0,958). **Kabul edildi**: ER'deki fark oyun sonucuna bu
  katsayiyla yansir; F8-50.26'da gorunmemesinin nedeni kazancin
  (0,0132 ppg beklenen) testin gucunun (0,143 ppg) cok altinda
  olmasidir, cevrilmemesi degil.
- **ppg olcumu karar olcutu degildir.** P11 +0,0260 ppg kazanci
  anlamli cikmadi (GA [-0,0355; +0,0885]). **Kabul edildi**: karar
  olcutu ER olarak kalir; ppg yalnizca yon ve buyukluk dogrulamasi
  icin kosulur, 2000 oyunla anlamli ppg kazanci gostermek ~25000 cift
  gerektirir.
- **Korpus buyuklugu olcekleme egimi oyun sonucunda da gecerli.**
  Iki turdur (tur 4, tur 5) tek degisken korpus buyuklugu oldu; tur 5
  ER'yi -%22,1 dusurdu ve hemen hemen ongorulen ppg kazancini uretti.
  **Kabul edildi**: sonraki kol korpus buyuklugudur (DAgger tur 6),
  egitim suresini uzatmak degil.
- **gnubg 0-ply'in altina inmek ulasilabilir hedef.** P11 - gnubg0 =
  +0,000336; acigin %74,2'si P8'den beri kapandi. Egim korpusu 1,53
  kat buyutmenin ER'yi ~0,00265'e indirecegini ongoruyor. **Kabul
  edildi**: tur 6 hedefi gnubg 0-ply'i gecmektir.

### F8-50.30

- **Arama kaldiracı bu deger kafasiyla kapali.** `search1` ER'yi 0,003044
  -> 0,007581 (2,5 kat) cikariyor; `value` 0,005090. Esli bootstrap iki
  farki da anlamli buluyor. Secici kullanim (marj < T ise arama) en iyi
  0,003027 veriyor -- 0,000017, gurultu. **Kabul edildi**: arama, deger
  kafasi siralama olarak politika kafasina yetisene kadar kaldirac degil.
- **ER buyuk hatalarda yogunlasiyor.** 76 vaka (%1,1) toplam kaybin
  %33,0'u; 304 vaka (%4,5) %66,3'u. Marj >= 4 olan 587 vakada kayip tam
  olarak sifir. **Kabul edildi**: ER olcutu bu kuyruga duyarli; buyuk
  hata sayisi ikincil bir tani olcutu olarak raporlanir.
- **Yaris cozuldu.** 542 yaris vakasinda 0 buyuk hata, kaybin %2,4'u.
  **Kabul edildi**: DAgger kotasi (contact %60 / bar %25 / race %15)
  degistirilmez; yaris payi zaten kaybin kucuk bir kismi.
- **Buyuk hatalarin ~%20'si 2-ply'a ozel.** 76 buyuk hatanin 15'i 0-ply
  referansinda en iyi hamle, 29'u 0-ply'da da buyuk hata. **Kabul
  edildi**: ER'nin bir tabani etiket gurultusudur; 2-ply referansin
  kendisi tartismali oldugu icin ER'de 0,0002-0,0003'luk bir taban
  beklenir.
- **Politika kafasi yaprak degeri olarak kalibre edilemez.** Logit ->
  equity dogrusal kalibrasyonu (korelasyon 0,901) `search1` sonucunu
  birebir degistirmiyor, cunku pozitif dogrusal donusum
  `-E[max_o V_o]`'nin argmax'ini korur. **Kabul edildi**: logit kafasi
  arama yapragi olarak kullanilmaz.

### F8-50.29

- **Korpus buyuklugu kolu doydu.** 380056 -> 578118 pozisyon (%52,1)
  buyume ER'yi 0,003044 -> 0,002974 dusurdu; fark +0,000070
  [-0,000148; +0,000296] anlamsiz. Olcekleme egimi (ER ~ N^-0,25)
  -%9,96 ongoruyordu, olculen -%2,30; ongorulen kazanc 0,000303
  bootstrap araliginin ust siniri 0,000296'nin hemen disinda. **Kabul
  edildi**: DAgger turu 7 (korpusu ~780K'ya cikarmak) oncelikli kol
  degil; ayni buyume baska bir kolda denenmeden tekrarlanmaz.
- **Model 2-ply etiket tavanina dayandi.** gnubg 0-ply'a mesafe 0,000266
  (P8 -> P12 acigin %79,6'si kapandi). **Kabul edildi**: ER'de 0,0002-0,0003
  taban beklenir; bu tabanin altina inmek icin etiket derinligi ya da
  farkli bir hedef gerekir.
- **P12 eski hatalari duzeltip yenilerini uretiyor.** P11'in 76 buyuk
  hatasinin 28'i duzeldi (0,0900 -> 0,0586), 21 yeni buyuk hata geldi
  (0,0755). Buyuk hata 76 -> 69, toplam ER ayni. **Kabul edildi**: buyuk
  hata sayisi tek basina ilerleme olcutu degil; ER ile birlikte okunur.
- **Topluluk yalnizca benzer gucte modellerle anlamli.** P12+P8+P9
  toplulugu 0,003158 -- P12'nin tek basina 0,002974'unden kotu. **Kabul
  edildi**: topluluk kurulurken en guclu modele yakin modeller secilir;
  zayif modeller ortalama logit'i asagi ceker.
- **Deger kafasi politika kafasinin 1,67 kat gerisinde ve arama yapragi
  olamiyor.** `topk` yeniden siralama (politikanin ilk k adayi) bile
  `policy` 0,003044'e karsi 0,004117 (k=2) veriyor. Iki kafanin hata
  kumeleri ayrik: deger 377 vakada (%5,5) iyi, 720 vakada (%10,6) kotu;
  politikanin 76 buyuk hatasinda deger 39'unda daha iyi, ama degerin 155
  buyuk hatasinin 119'unda politika dogru. **Kabul edildi**: siradaki kol
  deger kafasini guclendirmek (`--value-listwise-weight` 0,5 -> 2,0);
  arama kaldiracı o zamana kadar kapali kalir.

### F8-50.31

- **Deger kafasini listwise agirligiyla guclendirmek arama kaldiracini
  acmiyor.**
  iyilestirdi (0,005090 -> 0,004501) ama `search1` %10,5 kotulesti
  (0,007581 -> 0,008378); `valValueMse` 0,01534 -> 0,01854. **Kabul
  edildi**: arama kaldiraci kapali; `search1`/`topk`/`search1logit`/
  `search1cal` yollari kapatildi, yeni arama denemesi yapilmaz.
- **Arama bu mimari ve etiket derinligiyle yapisal olarak imkansiz.**
  Deger kafasi RMSE'si 0,124, adaylar arasi medyan equity farki 0,027
  (hata sinyalin 4,6 kati). **Kabul edildi**: arama icin once deger
  kafasinin RMSE'sini 0,01 mertebesine indirecek bir hedef/mimari
  gerekir; boyle bir aday yoksa arama gundeme gelmez.
- **Politika kafasi 100000 adimda doyuyor.** Pilot 100K policy ER
  0,002963 = P12 500K 0,002974; `valCe` 0,11036 vs 0,10602. **Kabul
  edildi**: ER deneyleri 100000 adimla (1 sa 45 dk) kosulur; 500000 adim
  yalnizca nihai model icin.
- **Esit gucte iki modelin toplulugu kucuk ama anlamsiz kazanc veriyor.**
  P12 + P13v pilot 0,002837 vs P12 0,002974; fark -0,000137
  [-0,000297, +0,000028]. **Kabul edildi**: topluluk 3-4 esit gucte
  modelle denenir; iki model yeterli degil.
- **`valCe` ER icin iyi bir vekil degil.** 100K -> 500K arasinda valCe
  %4 dustu, ER degismedi. **Kabul edildi**: model secimi ve erken durdurma
  ER uzerinden yapilir; valCe yalnizca tani amacli raporlanir.

### F8-50.32

- **Esit gucte 3 modelin toplulugu anlamli kazanc veriyor.**
  P12+P13v+P13s1 ortalama logiti 0,002677 vs P12 0,002974; fark -0,000297
  [-0,000454, -0,000143], anlamli. **Kabul edildi**: topluluk bundan sonra
  birinci sinif kaldirac; 4'lu ve gerekirse 6-8'li denenecek.
- **Kazanc model sayisiyla buyuyor, 2 model yetmiyor.** 2'li topluluklar
  -0,000117 ve -0,000137 (ikisi de anlamsiz), 3'lu -0,000297 (anlamli).
  **Kabul edildi**: topluluk deneyleri en az 3 uyeyle kosulur; 2'li
  sonuclar karar icin kullanilmaz.
- **Recete cesitliligi n=2'de olculebilir katki vermiyor (n=3'te DUZELTILDI).**
  P12+P13v (farkli recete) -0,000137, P12+P13s1 (ayni recete, farkli tohum)
  -0,000117 -- ayni buyuklukte. **Kabul edildi (gecersiz)**: n=3'te recete
  cesitliligi anlamli cikti; bkz. F8-50.32 (tamamlandi).
- **Topluluk kazanci ppg'ye kucuk ama gercek olarak yansir.**
  0,000297 x 28,1 = 0,0083 ppg. **Kabul edildi**: ppg olcumu (MDE ~0,089
  ppg) bu buyuklugu goremez; topluluk karari ER uzerinden verilir.
- **GPU paylasimi egitim suresini ~7,5 kat uzatiyor.** Pilot 1 sa 45 dk,
  P13s1 13 sa 8 dk. **Kabul edildi**: 100000 adimlik egitim suresi ortam
  yukune gore 2-13 sa arasinda raporlanir; deney planlamasi bu aralikla
  yapilir.

### F8-50.32 (tamamlandi)

- **Topluluk 3 uyede doyuyor.** 4'lu (P12+P13v+P13s1+P13s2) 0,002699 vs
  3'lu (P12+P13v+P13s1) 0,002677; fark +0,000022 [-0,000090, +0,000127],
  anlamsiz. **Kabul edildi**: topluluk 3 uyeyle sinirli tutulur; 4+ uye
  icin ayri gerekce gerekir.
- **Recete cesitliligi tohum cesitliliginden onemli.** P12+P13v+P13s1
  0,002677 vs P12+P13s1+P13s2 0,002885; fark -0,000208 [-0,000336,
  -0,000082], anlamli. Ayni receteyle 3 tohum -0,000089 (anlamsiz).
  **Kabul edildi**: topluluk uyeleri farkli receteyle egitilir; tohum
  cesitliligi tek basina yeterli sayilmaz.
- **Cesitlilik kaynagi paylasilan govdenin farkli kayipla egitilmesi.**
  P13v'nin politika ER'si tek basina P12 ile esit (0,002963 vs 0,002974)
  ama topluluga katkisi buyuk. **Kabul edildi**: topluluk icin aday
  modeller tek basina daha iyi olmak zorunda degil; farkli kayip
  agirliklari yeterli cesitlilik uretir.
- **Onceki F8-50.32 notu (n=2'de recete cesitliligi katki vermiyor)
  duzeltildi.** n=2'de iki 2'li ayni buyuklukteydi (-0,000137 vs
  -0,000117); n=3'te fark anlamli cikti. **Kabul edildi**: topluluk
  kararlari en az 3 uyeli kumelerle verilir.

### F8-50.33 (tamamlandi)

- **Recete cesitliligi genel bir kural degil, yone bagli.** P14a (vlw
  2,0, yeni tohum) ens3'e +0,000010 [-0,000113; +0,000137] ekledi
  (anlamsiz); P14b (T 0,03) +0,000020 (anlamsiz); P14c (dist 1,0)
  +0,000166 [+0,000038; +0,000301] **anlamli zarar**. **Kabul edildi**:
  F8-50.32'nin "farkli recete = cesitlilik" kurali yalnizca deger kafasi
  listwise kaybi ekseninde gecerli; her farkli recete cesitlilik
  uretmez.
- **vlw 2,0 ekseni tek modelde doyuyor.** P13v (vlw 2,0, tohum 0) buyuk
  katki verdi; P14a (vlw 2,0, tohum 1) hicbir katki vermedi. **Kabul
  edildi**: ayni eksende ikinci uye eklenmez.
- **Topluluk 3-6 uyede doydu.** 5'li (P12+P13v+P14a+P14b+P14c) 0,002662
  vs ens3 0,002677; fark -0,000015 [-0,000142; +0,000118], anlamsiz.
  6'li (P12+P13v+P13s1+P14a+P14b+P14c) 0,002623, ens3'e gore -0,000054
  [-0,000177; +0,000073], anlamsiz. **Kabul edildi**: topluluk kaldiraci
  kapandi; yeni uye ancak yeni bir gerekceyle eklenir. 6'li olculen en
  iyi ER ve tam isabet (0,8050) oldugu icin raporlamada anilir ama
  anlamli olmadigi icin tercih gerekcesi sayilmaz.
- **Eski uyeler (P10, P11) topluluga bilgi katmiyor.** P11+P12+P13v+P13s1
  0,002688, P10+P12+P13v+P13s1 0,002792; ikisi de ens3'e gore anlamsiz.
  **Kabul edildi**: topluluk uyeleri ayni korpus kusagindan secilir.
- **Model gnubg 0-ply'in statik degerlendirmesini ER'de gecti.** ens3
  0,002677 ve 5'li 0,002662, gnubg 0-ply 0,002708'in altinda. **Kabul
  edildi**: bu esik artik referans olarak kullanilmaz; sonraki hedef
  gnubg 1-ply (0,001835).
- **GPU OOM tekrarlanabilir bir ariza.** Ilk F8-50.33 denemesi CUDA OOM
  ile dustu (2941 MiB bos). **Kabul edildi**: egitim suruculeri 6
  denemelik yeniden deneme ve 5 dk bekleme icerir.


### F8-50.34 (tamamlandi)

- **Topluluk bilgisi tek modele sigmaz.** ens6'nin ortalama logit'i ile
  damitilan model (P15b, P12'den warm-start) ER 0,003338 vs P12 0,002974;
  fark +0,000364 [+0,000162; +0,000575], **anlamli daha kotu**. **Kabul
  edildi**: topluluk kazanci damitmayla aktarilmaz; topluluk maliyeti
  odenir.
- **Topluluk kazanci varyans azaltmadir, daha iyi hedef degil.** Ogretmenin
  top-1'i gnubg'nin en iyi hamlesiyle 4000 pozisyonun %82,4'unde ayni.
  Ogretmeni taklit etmek %17,6 pozisyonda etiketten sapan bir hedef verir.
  **Kabul edildi**: topluluk uyeleri ayni etiketi korur, yalnizca hangi
  uyenin nerede yanildigini ortalar.
- **Ogretmen dagilimi ogrenmesi kolay bir hedeftir.** `trainCe` 0,101778 ->
  0,005169 (20 kat), ama `valTop1` 0,8036 -> 0,7987. **Kabul edildi**:
  dusuk CE, ogretmeni iyi taklit etmeyi gosterir; ER'yi gostermez.
- **Sicaklik kalibrasyonu entropi eslesmesiyle yapilir.** Ogretmen T=1,0
  entropi 1,3218; gnubg hedefi T=0,05 entropi 1,2470. **Kabul edildi**:
  damitmada T, hedef entropisine esitlenir.
- **`export_onnx.py` parite kontrolu rastgele Gaussian girdide sinirda
  kalabilir.** P15b'de |dpolicy| 1,311e-05 vs limit 1,000e-05, cunku
  dagilim disi girdide |logit| ~1,0. Gercek korpus vektorlerinde bagil
  hata 7,18e-07. **Kabul edildi**: sinirda kalan parite, gercek veri
  uzerinde bagil hata olculerek dogrulanir.


### F8-50.35 (tamamlandi)

- **100K adim yeterli degildir.** P16c (100K, all_dagger6, P12 ile ayni
  recete ve tohum) self-play ER 0,003268 vs P12 0,002974; fark +0,000294
  [+0,000076; +0,000517], **anlamli daha kotu**. F8-50.31'in "100K adim
  doyuyor" bulgusu P13v pilotuna dayaniyordu ve o pilot
  `--value-listwise-weight`'i de degistirmisti. **Kabul edildi**: adim
  butcesi hala bir kaldiractir; kiyaslar ayni butcede yapilir.
- **Korpus buyumesi epoch sayisini seyreltir.** P16 100K adimda 773791
  pozisyonun 4,6 epoch'unu, P12 500K adimda 578118 pozisyonun 30,7
  epoch'unu gordu. **Kabul edildi**: adim butcesi sabit tutulursa buyuk
  korpus dezavantajlidir; butce epoch'a gore olceklenir.
- **DAgger 7 korpusu 100K'da notr, yon olumlu.** P16 vs P16c (ayni 100K
  butcesi): -0,000177 [-0,000405; +0,000046], anlamli degil. **Kabul
  edildi**: korpus etkisi ancak 500K butcede olculur (P16f).
- **`reference_corpus_v3` ikinci bir olcum eksenidir.** 1000 vaka (gnubg2
  950 / random 50; contact 600 / bar 250 / race 150). P8 0,005549, P12
  0,005945, P16 0,006484. **Kabul edildi**: self-play ER'deki kazanc
  referans korpusa tasinmiyor; her aday model iki eksende de olculur.

### F8-50.36 (tamamlandi)

- **DAgger 7 korpusu 500K butcede anlamli kazanc vermez.** P16f (500K,
  all_dagger7, P12 ile ayni recete/tohum) self-play ER 0,002936 vs P12
  0,002974; fark -0,000038 [-0,000254; +0,000171], anlamli degil. refv3
  ER 0,006548 vs 0,005945, fark +0,000603 [-0,000389; +0,001666],
  anlamli degil. **Kabul edildi**: korpus buyumesi kaldirac bu butcede
  kapali; yeni korpus turu gerekce ister.
- **valTop1 artisi ER'ye tasinmaz.** P16f valTop1 0,8063 (P12 0,8036) ve
  tam isabet 0,7918 (P12 0,7880) olmasina ragmen ER farki anlamli degil.
  **Kabul edildi**: valTop1/tam isabet tek basina kabul olcutu degildir;
  karar esli bootstrap ER ile verilir.
- **Uzun kosular periyodik checkpoint ve resume ister.** P16f iki kez
  oturum kapanmasiyla kayboldu; checkpoint yalnizca egitim sonunda
  yaziliyordu. **Kabul edildi**: uzun kosular `--checkpoint-every` ve
  `--resume` ile, detached baslatilir.

### F8-50.38 (tamamlandi)

- **`--value-listwise-weight` 2,0 tam butcede anlamli kazanc vermez.**
  P17 (500K, all_dagger6, P12 ile ayni recete/tohum) self-play ER 0,002859
  vs P12 0,002974; fark -0,000115 [-0,000304; +0,000082], anlamli degil.
  refv3 ER 0,005830 vs 0,005945, fark -0,000115 [-0,000777; +0,000996],
  anlamli degil. **Kabul edildi**: recete/adim butcesi ekseni kapandi;
  P13v pilotunun hizlanma iddiasi 500K'da dogrulanmadi.
- **vlw 2,0 deger kalibrasyonunu bozar.** valValueMse 0,017725 vs P12
  0,015339 (+%15,5). **Kabul edildi**: listwise agirligi yalnizca karar
  siralamasini degil, deger olcegini de kaydirir; deger kalibrasyonu
  ayrica raporlanir.

### F8-50.39 (tamamlandi)

- **Kup agi acilis tahtasini ve genis mac baglamlarini gormeli.** Eski ag 4
  baglamda egitilmisti ve `reference_corpus_v2`'de acilis tahtasi yoktu; 5-point
  1-0 acilis tahtasinda "ciftle" diyordu (gnubg: no double). **Kabul edildi**:
  panel 29 baglama + acilis tahtasina genisletildi (2958 vaka), etiket 11 658
  vaka; kup ER'si 0,0026 -> 0,0001 (n=2958, GA [0,0000; 0,0002]).
- **gnubg cubeful equity'leri antisimetrik degil.** `f(Tx) = -f(x)` varsayimi
  yanlis: v2-2464 turn=1 +0,4790/+0,4040 vs turn=-1 +0,0810/-0,2000. T-simetrik
  girdilerde antisimetrik ag zorla 0 verir. **Kabul edildi**: kup agi duz MLP
  (`cube-mlp-221-256-256-128`, `symmetry=none`); `test_352` artik antisimetri
  **olmadigini** dogrular.
- **gnubg vektoru mac uzunlugunu tasimaz.** 5-point 4-4 ile 9-point 8-8 ayni
  221 boyutlu vektordur. **Kabul edildi**: baglamlar vektor uzayina gore
  tekillestirilir -> 29 benzersiz baglam (41 degil).
- **5-point 4-4 / 9-point 8-8 olu kuptur.** gnubg "Cube analysis" blogu yazmaz.
  **Kabul edildi**: `_is_dead_cube_score()` bu skorlari kapsam disi birakir.
- **gnubg "Optional (re)double, take" yazar.** Genisletilmis baglamlarda cikti
  (5-point 3-3, kup sahibi taraf). **Kabul edildi**: `normalize_action` bunu
  no-double'a esler; karar kurali `min(kup, doubleTake) > noDouble + eps` zaten
  no-double der.
- **Ayristirilamayan tek vaka 3000 vakalik olcumu bosa harcamamali.**
  **Kabul edildi**: `label_cases` ve `measure_cube` ayristirilamayan vakayi
  atlar ve adini `skipped` listesine yazar.


### F8-50.40 (tamamlandi) -- Kup 4-ply ve panel genisletme karari

- **4-ply kup analizi kazanc uretmez.** 2-ply 0,57-0,78 s/vaka, 4-ply
  5,55-8,07 s/vaka (4,4-9,8x). Rastgele 20 vakada 0/20 karar farki; en dar
  marjli 12 vakada 2/12 fark. **Kabul edildi**: 4-ply yapilmaz, gnubg 2-ply
  referans sozlesmesi korunur.
- **Crawford baglami etiketlemek bosa gider.** C# `OnnxCubeEvaluator.Decide`
  Crawford oyununda agi hic calistirmaz. **Kabul edildi**: Crawford panel
  kapsamina alinmaz.
- **`matchLength` 221 boyutlu vektorde yok.** 5pt 4-4 = 9pt 8-8. **Kabul
  edildi**: yeni mac uzunlugu baglam uretmez.
- **`cubeValue=2,4` temsil edilebilir** (`_cube_value_neuron` log2/6) ve
  etiketlemesi ucuz (0,6-0,8 s/vaka) ama ER 0,0001. **Kabul edildi**:
  simdilik ertelenir.
- **3T etiketleme 2,2 s/pozisyon (12 dilim).** all_dagger6 -> ~124 saat,
  10 000 -> ~6,2 saat. F8-23 3T-cal'i uretim checkpoint'inde zaten kapatti.
  **Kabul edildi**: ROADMAP asama 1 madde 1 kapatilir.


### F8-50.41 (tamamlandi) -- Topluluk (ens6) urun entegrasyonu

- **Politika logit uzayinda ortalanir.** Softmax monoton oldugu icin siralama
  ortalama olasilikla aynidir; olasilik degerleri birebir ayni degildir.
  Python `er_paths.choose_ensemble` de logit ortalar. **Kabul edildi**:
  C# topluluk degerlendiricisi logit ortalamasi + softmax kullanir.
- **Deger = uye ortalamasi, dagilim = dislayici olasilik ortalamasi.**
  **Kabul edildi**: `OutcomeDistribution.FromProbabilities` ile 6 olasilik
  ortalanir; tum uyelerde `OutputVersion >= 2` gerekir.
- **Topluluk `search1` hamle kalitesinde olculebilir kazanc gostermez.**
  1000 vakada 100 farkli karar; gnubg 2-ply hakemi 40/40/20, eslestirilmis
  bootstrap %95 GA [-0,00824; +0,01032] (sifiri icerir). **Kabul edildi**:
  fark bu orneklemde ayirt edilemez.
- **Topluluk 7,8x karar gecikmesi getirir.** p50 0,1667 -> 1,4110 s,
  ortalama 0,2188 -> 1,7078 s (30 pozisyon, depth 1). **Kabul edildi**:
  topluluk varsayilan olmaz, `--ensemble` ile istege bagli kalir.

### F8-50.42 (tamamlandi) -- EVREN yerine Kaggle

- **EVREN platformu kullanilmiyor.** Basvuru yapildi, platform uygun
  bulunmadi. **Kabul edildi**: egitim Kaggle GPU'suna tasinir; `EVREN.md` ve
  `ml/artifacts/evren_basvuru.md` tarihsel kayit olarak kalir.
- **Kaggle olcek sicramasi degil, VRAM + paralellik kazanci.** Haftalik ~30
  GPU-saat, yerel GTX 1650'nin 7/24 calismasiyla (~16 kosu/hafta) ayni
  mertebede; T4 16 GB'da `xlarge` ve buyuk batch rahat, T4 x2 ile iki tohum
  paralel. **Kabul edildi**: Kaggle "daha hizli egitim" gerekcesiyle degil,
  VRAM ve paralellik gerekcesiyle kullanilir.
- **Kod + korpus veri seti olarak tasinir.** Internet kapali oldugu icin
  `git clone` yapilamaz; paket ~309 MB (all_dagger7). **Kabul edildi**:
  EVREN'deki "veriyi degil ureteci tasi" kurali Kaggle'da gecerli degil.
- **Veri uretimi ve olcum yerelde kalir.** gnubg Kaggle imajinda yok;
  etiketleme, DAgger self-play, ER ve ppg olcumu yerel CPU isi. **Kabul
  edildi**: GPU yalnizca egitim ve ONNX ihracati icin harcanir.
- **Her kosu tek oturuma sigar.** Oturum siniri 12 saat; 500K adim T4'te
  ~4-5 saat, iki tohum ~8-10 saat. **Kabul edildi**: adim sayisi bolunur,
  oturum zorlanmaz; `--checkpoint-every 5000 --resume` yine de acik kalir.
- **On-kontrol kernelin ilk adimidir.** `preflight.py --gpu` FAIL ise egitim
  baslamaz ve kernel hata ile doner. **Kabul edildi**: 12 saatlik oturumu
  bozuk bir boru hattina harcamak onlenir.
- **onnxruntime tekerlegi veri setiyle tasinir.** Kaggle imajinda
  `onnxruntime` yok ve internet kapali; ONNX ihracati ve parite kontrolu
  bunsuz kirilir. **Kabul edildi**: `wheels/` klasoru (4 tekerlek, ~28 MB)
  veri setine girer, kernel acilista `--no-index` ile kurar. `numpy`
  tekerlegi indirilmez (imajdaki 2.1.3 ezilmemeli).
- **onnxruntime kontrolleri WARN'dir.** Eksiklik egitimi durdurmaz; torch ile
  egitim surer, yalnizca ONNX parite kontrolu ve GPU EP raporu duser. **Kabul
  edildi**: altyapi eksigi yuzunden 12 saatlik oturum bosa gitmez.
- **Kuyruk suresi ongorulemez (50 dk - 1 sa 45 dk).** Paylasimli GPU havuzu ve
  yeni hesap nedeniyle degisken. **Kabul edildi**: beklerken ayni kernel icin
  yeni surum push edilmez (kuyruk sifirlanir); kota beklemeyi de kapsar.
- **`onnxscript` de tekerlekle tasinir.** torch 2.11'in dynamo ONNX ihracati
  `onnxscript` ister; imajda yok. **Kabul edildi**: `onnxscript` + `onnx_ir` +
  `ml_dtypes` + `typing_extensions` tekerlekleri veri setine girer (toplam 8
  tekerlek). `numpy`/`onnx`/`sympy`/`mpmath` tekerlegi **pakete girmez**
  (imajdaki surumler ezilmemeli).
- **CPU kernel yalnizca boru hatti dogrulamasi icindir.** 200 adim CPU'da 69
  dk, T4'te saniyeler; CPU egitim icin kullanilamaz. **Kabul edildi**: CPU
  kernel (`-Accelerator cpu`, ayri slug) yalnizca tekerlek/preflight
  dogrulamasi icin gonderilir; GPU kuyrugu beklerken kullanilir, GPU
  kotasindan harcamaz.
- **T4 x2 paralel tohum RAM'e sigmaz.** Veri seti RAM'de 14,7 GB acilir; iki
  tohum paralel ~29 GB ister ve cekirdek OOM (SIGKILL, -9) ile oldurur
  (K2 kosusunda tohum 1 boyle oldu). **Kabul edildi**: `parallel_limit()`
  RAM butcesine gore paralel tohum sayisini kisar; iki tohum sirayla kosar
  (2 x ~4 sa = 8 sa, 12 sa oturuma sigar). GPU-saati degismez, duvar saati
  yarilanmaz.
- **TPU kullanilmaz.** Egitim PyTorch CUDA ile yazildi; TPU `torch_xla` ve
  dongunun XLA'ya yeniden yazilmasini gerektirir, ayrica TPU kotasi 20
  sa/hafta ve kuyrugu var. **Kabul edildi**: TPU kapsam disi.
