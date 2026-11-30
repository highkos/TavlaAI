# Kup karari ER'si

**Tanim.** gnubg `eval` uc *cubeful* equity verir (ciftleme /
ciftle+red / ciftle+kabul). Bizim danisman iki eylemden birini secer:
ciftleme -> `noDouble`; ciftle -> `min(doublePass, doubleTake)`
(rakip bizim equity'mizi minimize eder). **Kup ER'si** =
`max(noDouble, min(doublePass, doubleTake)) - secilen`.

**Referans sozlesmesi.** gnubg `eval`, 2-ply, cubeful on,
kup acik; `Cubeful equities` blogu ve `Proper cube action` satiri.

## Ozet

| Olcum | Deger |
|---|---|
| Pozisyon | 400 |
| **Kup ER'si (ortalama)** | **0,0026** |
| sigma | 0,0189 |
| Standart hata | 0,0009 |
| %95 GA | [0,0009; 0,0046] |
| Ciftleme uyumu | 386/400 (0,9650) |
| Kabul/red uyumu | 71/76 (0,9342) |
| Hedef | < 0,0200 |

## Karisiklik matrisi (ciftleme)

| gnubg \ biz | Ciftleme yok | Ciftle |
|---|---|---|
| **Ciftleme yok** | 318 | 6 |
| **Ciftle** | 8 | 68 |

## Mac baglamina gore

| Baglam | n | Kup ER'si | Uyum |
|---|---|---|---|
| `match5` | 200 | 0,0027 | 0,9700 |
| `match9` | 100 | 0,0017 | 0,9800 |
| `money` | 100 | 0,0031 | 0,9400 |

## Kup sahipligine gore

| Sahip | n | Kup ER'si | Uyum |
|---|---|---|---|
| `centre` | 200 | 0,0048 | 0,9400 |
| `ours` | 200 | 0,0003 | 0,9900 |

## Gereken n (sigma ust sinirindan)

| Fark | sigma (ust) | Gereken n | Mevcut n | Yeterli |
|---|---|---|---|---|
| 0,01 | 0,0236 | 16 | 400 | evet |
| 0,02 | 0,0236 | 4 | 400 | evet |

## Kapsam notu

Bu olcum **kup kararini** olcer, hamle secimini degil. Hamle ER'si
`ml/er_paths.py` ile ayri raporlanir. Ikisi toplanmaz; dunya
sampiyonu iddiasi **ikisini birden** gerektirir.
