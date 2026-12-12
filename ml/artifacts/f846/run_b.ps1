# F8-46 asama B: P5'in ppg olcumu -- 2-ply (karar sayisi) ve 0-ply (tablo devami).
#
# F8-45 iki sey gosterdi:
#   1. Karar sayisi 2-ply'dir. 0-ply kapisi modeli 0.085 ppg kucumsuyor
#      (geciskenlik testi: tahmin -0.2189, olcum -0.1335, tahmin GA disinda).
#   2. 0-ply -> 2-ply adimi P4 icin 0.1295 ppg (4.3 SE).
#
# 0-ply yine de olculuyor: (a) P5'i mevcut arm tablosuna yerlestirmek icin,
# (b) 0-ply -> 2-ply adiminin ikinci bir arm'da da ~0.13 cikip cikmadigini
# gormek icin -- bu, geciskenlik bulgusunun bagimsiz tekrari olur.
#
# Iki kosum PARALEL, 3'er isci (6 gnubg sureci, 12 mantiksal cekirdek).
# Isci sayisi belirlenimi etkilemez: zar dizisi cift basina [seed, pair]'dan
# turetilir (vs_gnubg._play_pair).
#
# --checkpoint eklendi: maliyeti sifir, eslesmis kapi icin ham veriyi saklar.
$ErrorActionPreference = "Continue"
$root = "F:\Projects\VijualStudioski\TavlaAI_Project"
Set-Location $root
$env:PYTHONIOENCODING = "utf-8"
$env:PYTHONPATH = "$root\ml"
$py = "C:\Program Files\Python310\python.exe"
$run = "ml/runs/f846"
$model = "$run/P5_gammon/model.onnx"

Write-Output "=== F8-46b basladi $(Get-Date -Format o) ==="

$a = Start-Process -FilePath $py -ArgumentList @(
    "ml/vs_gnubg.py", "--model", $model, "--games", "2000", "--path", "policy",
    "--gnubg-plies", "2", "--seed", "2026", "--workers", "3",
    "--checkpoint", "$run/ck_P5_2ply.jsonl",
    "--out", "$run/ppg_P5_2ply.json", "--markdown", "$run/ppg_P5_2ply.md"
) -WindowStyle Hidden -PassThru -RedirectStandardOutput "$root/$run/b2.out" -RedirectStandardError "$root/$run/b2.err"

$b = Start-Process -FilePath $py -ArgumentList @(
    "ml/vs_gnubg.py", "--model", $model, "--games", "2000", "--path", "policy",
    "--gnubg-plies", "0", "--seed", "2026", "--workers", "3",
    "--checkpoint", "$run/ck_P5_0ply.jsonl",
    "--out", "$run/ppg_P5_0ply.json", "--markdown", "$run/ppg_P5_0ply.md"
) -WindowStyle Hidden -PassThru -RedirectStandardOutput "$root/$run/b0.out" -RedirectStandardError "$root/$run/b0.err"

Write-Output "2-ply PID $($a.Id), 0-ply PID $($b.Id)"
$a | Wait-Process
$b | Wait-Process
Write-Output "ppg bitti $(Get-Date -Format o)"

Write-Output "=== F8-46b TAMAM $(Get-Date -Format o) ==="