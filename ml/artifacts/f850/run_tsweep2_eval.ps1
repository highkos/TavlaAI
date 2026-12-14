# F8-50.6b olcumleri: t01 ve t00.
$ErrorActionPreference = "Continue"
$root = "F:\Projects\VijualStudioski\TavlaAI_Project"
Set-Location $root
$env:PYTHONIOENCODING = "utf-8"
$env:PYTHONPATH = "$root\ml"
$py = "C:\Program Files\Python310\python.exe"
$v2m = "ml/runs/f850/all_dagger3c_v2m.npz"
$run = "ml/runs/f850/tsweep"

Write-Output "=== F8-50.6b olcum basladi $(Get-Date -Format o) ==="

# 1) per-term decomposition (checkpoint.pt)
$models = @()
foreach ($n in @("t01", "t00")) {
    $models += "--model"
    $models += "$n=$run/$n/checkpoint.pt"
}
& $py ml/artifacts/f850/decompose.py --corpus $v2m @models --limit 1500 --seed 11 `
    --out ml/runs/f850/decompose_tsweep2.json
if ($LASTEXITCODE -ne 0) { Write-Output "DURDURULDU: decompose"; exit 1 }
Write-Output "--- decompose bitti $(Get-Date -Format o)"

# 2) sharpness
$sm = @()
foreach ($n in @("t01", "t00")) {
    $sm += "--model"
    $sm += "$n=$run/$n/model.onnx"
}
& $py ml/artifacts/f850/sharpness.py --corpus $v2m @sm --limit 1500 --seed 11 `
    --out ml/runs/f850/sharpness_tsweep2.json
if ($LASTEXITCODE -ne 0) { Write-Output "DURDURULDU: sharpness"; exit 1 }
Write-Output "--- sharpness bitti $(Get-Date -Format o)"

# 3) in-sample ER
& $py ml/artifacts/f849/insample_er.py --corpus $v2m --limit 2000 --seed 7 `
    "$run/t01/model.onnx" "$run/t00/model.onnx" `
    --out ml/runs/f850/insample_er_tsweep2.json
if ($LASTEXITCODE -ne 0) { Write-Output "DURDURULDU: insample"; exit 1 }
Write-Output "--- insample bitti $(Get-Date -Format o)"

Write-Output "=== F8-50.6b olcum TAMAM $(Get-Date -Format o) ==="