# F8-50.6d: sicaklik egrisinin ER uzerindeki seyri.
#
# F8-50.6c t02 vs t10: ham ER fark yok (+0,000066) ama ust %10 aykiri
# vaka atilinca t02 anlamli iyi (-0,000814). Faz kirilimi: t02 yarista
# -0,000473, barda -0,000080, temasta +0,000262. Yani keskinlestirme
# tipik vakayi duzeltiyor, birkac temasta felaket hatasi uretiyor.
# Tatli noktayi bulmak icin t05 ve t03'u de olcelim.
$ErrorActionPreference = "Continue"
$root = "F:\Projects\VijualStudioski\TavlaAI_Project"
Set-Location $root
$env:PYTHONIOENCODING = "utf-8"
$env:PYTHONPATH = "$root\ml"
$py = "C:\Program Files\Python310\python.exe"
$sp = "ml/runs/f840/selfplay_eval.json"

$arms = @(
    @{ name = "t05"; onnx = "ml/runs/f850/tsweep/t05/model.onnx" },
    @{ name = "t03"; onnx = "ml/runs/f850/tsweep/t03/model.onnx" }
)

Write-Output "=== F8-50.6d ER basladi $(Get-Date -Format o) ==="
foreach ($a in $arms) {
    Write-Output "--- $($a.name) basladi $(Get-Date -Format o)"
    & $py ml/artifacts/f841/selfplay_shift.py er `
        --model $a.onnx --selfplay $sp --limit 1000 --plies 2 --criterion policy `
        --seed 4242 --out "ml/runs/f850/er_$($a.name)_1000.json"
    if ($LASTEXITCODE -ne 0) { Write-Output "DURDURULDU: $($a.name)"; exit 1 }
    Write-Output "--- $($a.name) bitti $(Get-Date -Format o)"
}
Write-Output "=== F8-50.6d TAMAM $(Get-Date -Format o) ==="