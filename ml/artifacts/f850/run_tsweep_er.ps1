# F8-50.6c: sicaklik kazanci oyun gucune yansiyor mu?
#
# F8-50.6/6b taramasi top1'i monoton artirdi (T=0,10 -> 0,8040 ... T=0,02 -> 0,8387).
# Ama top1 bir vekil olcumdur. Asil soru: ER dusuyor mu?
# Ayni self-play korpusunda (ml/runs/f840/selfplay_eval.json), ayni 1000 vakada,
# ayni tohumla (4242) iki ucu karsilastir.
$ErrorActionPreference = "Continue"
$root = "F:\Projects\VijualStudioski\TavlaAI_Project"
Set-Location $root
$env:PYTHONIOENCODING = "utf-8"
$env:PYTHONPATH = "$root\ml"
$py = "C:\Program Files\Python310\python.exe"
$sp = "ml/runs/f840/selfplay_eval.json"

$arms = @(
    @{ name = "t10"; onnx = "ml/runs/f850/sweep/dw20m/model.onnx" },
    @{ name = "t02"; onnx = "ml/runs/f850/tsweep/t02/model.onnx" }
)

Write-Output "=== F8-50.6c ER basladi $(Get-Date -Format o) ==="
foreach ($a in $arms) {
    Write-Output "--- $($a.name) basladi $(Get-Date -Format o)"
    & $py ml/artifacts/f841/selfplay_shift.py er `
        --model $a.onnx --selfplay $sp --limit 1000 --plies 2 --criterion policy `
        --seed 4242 --out "ml/runs/f850/er_$($a.name)_1000.json"
    if ($LASTEXITCODE -ne 0) { Write-Output "DURDURULDU: $($a.name)"; exit 1 }
    Write-Output "--- $($a.name) bitti $(Get-Date -Format o)"
}
Write-Output "=== F8-50.6c TAMAM $(Get-Date -Format o) ==="