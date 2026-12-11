# F8-43: P3c icin gnubg 0-ply'e karsi ppg olcumu (F8-42 ile ayni ayarlar).
$ErrorActionPreference = "Continue"
$root = "F:\Projects\VijualStudioski\TavlaAI_Project"
Set-Location $root
$env:PYTHONIOENCODING = "utf-8"
$env:PYTHONPATH = "$root\ml"
$py = "C:\Program Files\Python310\python.exe"
$run = "ml/runs/f843"
Write-Output "=== F8-43e ppg basladi $(Get-Date -Format o) ==="
& $py ml/vs_gnubg.py --model "$run/P3c_gammon/model.onnx" --games 2000 --path policy `
    --gnubg-plies 0 --seed 2026 --workers 2 `
    --out "$run/ppg_P3c.json" --markdown "$run/ppg_P3c.md"
Write-Output "ppg bitti $(Get-Date -Format o)"
Write-Output "=== F8-43e TAMAM $(Get-Date -Format o) ==="