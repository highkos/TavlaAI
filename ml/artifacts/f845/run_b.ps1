# F8-45 asama B: eslesmis kol-kol kapisi icin denetim noktalari (ayni tohum).
$ErrorActionPreference = "Continue"
$root = "F:\Projects\VijualStudioski\TavlaAI_Project"
Set-Location $root
$env:PYTHONIOENCODING = "utf-8"
$env:PYTHONPATH = "$root\ml"
$py = "C:\Program Files\Python310\python.exe"
$run = "ml/runs/f845"

Write-Output "=== F8-45b basladi $(Get-Date -Format o) ==="
foreach ($arm in @(@("P3c","ml/artifacts/f843/champion_P3c.onnx"), @("P4","ml/artifacts/f844/champion_P4.onnx"))) {
    $tag = $arm[0]; $mdl = $arm[1]
    Write-Output "--- $tag $(Get-Date -Format o) ---"
    & $py ml/vs_gnubg.py --model $mdl --games 2000 --path policy `
        --gnubg-plies 0 --seed 2026 --workers 2 `
        --checkpoint "$run/ck_$tag.jsonl" --restart `
        --out "$run/ppg_ck_$tag.json" --markdown "$run/ppg_ck_$tag.md"
    if ($LASTEXITCODE -ne 0) { Write-Output "DURDURULDU: $tag"; exit 1 }
}
Write-Output "=== F8-45b TAMAM $(Get-Date -Format o) ==="