# F8-11 — Küp ağını TD döngüsüne entegre etme

**Tarih:** 2026-12-05 · **Modül:** `ml/cube_td.py` · **Durum:** kablolama tamam,
**TD eğitimi kapalı** (ölçülmüş negatif sonuç).

## Amaç

F7-104 ve F8-09, hamle/değer kalitesindeki ince farkların karar yoluna
transfer olmadığını gösterdi. Küp kararları ayrı bir ağ ile öğreniliyor
(F8-08, `ml/cube_net.py`), ama o ağ yalnızca gnubg'nin cubeful equity
etiketleriyle SL eğitimi alıyordu. F8-11'in sorusu: **küp ağını TD(λ)
döngüsüne sokmak onu daha iyi yapar mı?**

## Yapılan

`ml/cube_td.py` (yeni, ~560 satır) para oyunlarını değer ağı (1-ply argmax)
+ küp ağı (`decide`) ile oynar, her küp kararını kaydeder, gerçekleşen
sonuçtan geriye TD(λ) hedefleri hesaplar ve küp ağını **alınan dalın**
çıktısı üzerinde ince ayar eder.

- `CubeDecision` / `CubeGame` / `CubeTdSample`
- `play_cube_game`, `generate_games`, `summarize_games`
- `cube_td_targets`, `build_td_samples`, `train_cube_td`
- CLI: `play`, `train`

### Yol boyunca bulunan iki gerçek hata

1. **Küp sahipliği ters.** `owner == 0 or owner == cur_turn` küpü **sahibine**
   çiftletiyordu. 20 oyunda 162 çiftleme üretti (`meanPoints = -218684,25`).
   Doğrusu `owner == 0 or owner != cur_turn` — yalnızca sahip olmayan çiftler.
2. **Birim uyuşmazlığı.** gnubg'nin cubeful equity'leri **küp değerine göre
   normalize**. Doğrudan ölçüldü: başlangıç pozisyonunda `cubeValue` 1, 2, 4
   için `noDouble=+0,0980`, `doublePass=+1,0000`, `doubleTake=-0,1710` —
   **birebir aynı**, ve `doublePass` her zaman tam 1,0. `cube_net.decide`
   normalize `doubleTake`'i **ham** `cubeValue` (2, 4, 8) ile karşılaştırıyordu,
   bu yüzden `shouldTake` ve `shouldDouble` her zaman True oluyordu.
   Düzeltme: `cube_net.NORMALIZED_CUBE = 1.0` ve `decide`'in varsayılan birimi.

Düzeltmelerden sonra 20 oyun: 448 karar, 42 çiftleme, 7 pas,
`meanPlies=38,05`, `meanPoints=-0,1`. Makul.

## Ölçüm

200 oyun (4863 TD örneği, λ=0,7), 2000 adım, lr 3e-4, tohum 20261205.
Değer ağı `ml/runs/capacity_rd/large/seed0/model.onnx`, küp ağı
`ml/runs/cube/checkpoint.pt`.

### Ankrajsız ince ayar ağı bozuyor

| ölçüm | SL (F8-08) | TD ankrajsız |
|---|---|---|
| etiket karar uyumu (n=8000) | **0,9726** | 0,5098 |
| ortalama küp kaybı | **0,0018** | 0,3779 |
| gnubg küp ER (n=400) | **0,0026** | 0,3167 |
| gnubg karar uyumu (n=400) | **0,965** | 0,5425 |
| panelde çiftleme (n=400) | 74 | 203 |

Küp ER'si 0,0026 → 0,3167: **120 kat kötüleşme**. Panelde çiftleme oranı
%18,5 → %50,8'e fırlıyor.

### Ankraj (SL önseli) monoton güvenlik eğrisi

`train_cube_td`'ye `anchor_weight` eklendi: kayıp = TD MSE + karar hinge'i
+ `anchor_weight` · ‖ağ − donmuş SL ağı‖². Aynı 4863 örnek üzerinde:

| `anchor_weight` | etiket uyumu | ortalama küp kaybı |
|---|---|---|
| 0,0 | 0,5098 | 0,3779 |
| 0,3 | 0,6113 | 0,2445 |
| 1,0 | 0,6489 | 0,1994 |
| 3,0 | 0,7180 | 0,1322 |
| 10,0 | 0,8618 | 0,0300 |
| **SL (ankraj yok, TD yok)** | **0,9726** | **0,0018** |

Monoton: ankraj arttıkça sonuç SL'ye yaklaşıyor ve **hiçbir ağırlık SL'yi
geçmiyor**. Yani bu değer ağıyla TD sinyali, gnubg'nin uzman etiketlerinden
**kesinlikle daha kötü**.

## Karar

**Küp TD eğitimi kapalı.** Kablolama, testler ve ölçüm altyapısı hazır;
etkinleştirme koşulu ölçülebilir bir kapıya bağlandı:

> Küp TD, ancak değer ağının self-play ppg'si gnubg etiket kalitesini
> geçtiğinde etkinleştirilmeli. O zamana kadar `anchor_weight = 0,0`
> **kullanılmamalı**; varsayılan 1,0 güvenli tavandır.

Bu, F8-09'un bulgusunun küp tarafındaki karşılığı: **zayıf bir değer ağından
gelen TD hedefi, uzman etiketinden daha gürültülüdür.** F8-12 (değer kafası
hedefi) tam olarak bu kapıyı açmak için var.

## Doğrulama

- `ml/tests/test_cube_td.py` **21 test** (19 yeni + 2 ankraj testi), hepsi geçiyor.
- `test_cube_net.py` + `test_cube_er.py` **41 test** — `decide` imza değişikliği
  mevcut testleri bozmadı.
- `cube_net.py measure` CLI'de bulunan `_Wrapper.parameters` hatası düzeltildi
  (`measure_cube_net` artık `parameters()` olmayan çağrılabilirlerle çalışıyor).
- Artefaktlar: `ml/artifacts/cube_td.json`, `ml/artifacts/cube_td_report.md`.
