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
| Pozisyon | 2958 |
| **Kup ER'si (ortalama)** | **0,0001** |
| sigma | 0,0028 |
| Standart hata | 0,0001 |
| %95 GA | [0,0000; 0,0002] |
| Ciftleme uyumu | 2948/2958 (0,9966) |
| Kabul/red uyumu | 481/514 (0,9358) |
| Hedef | < 0,0200 |

## Karisiklik matrisi (ciftleme)

| gnubg \ biz | Ciftleme yok | Ciftle |
|---|---|---|
| **Ciftleme yok** | 2440 | 4 |
| **Ciftle** | 6 | 508 |

## Mac baglamina gore

| Baglam | n | Kup ER'si | Uyum |
|---|---|---|---|
| `match5` | 1020 | 0,0002 | 0,9951 |
| `match9` | 1836 | 0,0001 | 0,9973 |
| `money` | 102 | 0,0000 | 1,0000 |

## Kup sahipligine gore

| Sahip | n | Kup ER'si | Uyum |
|---|---|---|---|
| `centre` | 1479 | 0,0000 | 0,9973 |
| `ours` | 1479 | 0,0002 | 0,9959 |

## Gereken n (sigma ust sinirindan)

| Fark | sigma (ust) | Gereken n | Mevcut n | Yeterli |
|---|---|---|---|---|
| 0,01 | 0,0035 | 1 | 2958 | evet |
| 0,02 | 0,0035 | 1 | 2958 | evet |

## Kapsam notu

Bu olcum **kup kararini** olcer, hamle secimini degil. Hamle ER'si
`ml/er_paths.py` ile ayri raporlanir. Ikisi toplanmaz; dunya
sampiyonu iddiasi **ikisini birden** gerektirir.
