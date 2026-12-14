# F8-50.6b: sicaklik egrisinin alt ucu.
#
# F8-50.6 taramasi monoton bir egri gosterdi (top1, 1500 pozisyon, tohum 11):
#   T=0,10 -> 0,8040   T=0,05 -> 0,8140   T=0,03 -> 0,8227   T=0,02 -> 0,8387
# Ayni sekilde argmax uyumu 0,7902 / 0,7996 / 0,8096 / 0,8261.
# Egrinin nerede doydugunu ve sert CE'nin (T=0) ise yarayip yaramadigini
# olcmek icin alt ucu tarayalim.
$ErrorActionPreference = "Continue"
$root = "F:\Projects\VijualStudioski\TavlaAI_Project"
Set-Location $root
$env:PYTHONIOENCODING = "utf-8"
$env:PYTHONPATH = "$root\ml"
$py = "C:\Program Files\Python310\python.exe"
$run = "ml/runs/f850/tsweep"
$v2m = "ml/runs/f850/all_dagger3c_v2m.npz"

$arms = @(
    @{ name = "t01"; t = "0.01" },
    @{ name = "t00"; t = "0.0" }
)

Write-Output "=== F8-50.6b tarama basladi $(Get-Date -Format o) ==="
foreach ($a in $arms) {
    $dir = "$run/$($a.name)"
    New-Item -ItemType Directory -Force -Path $dir | Out-Null
    Write-Output "--- $($a.name) basladi $(Get-Date -Format o)"
    & $py ml/phase_experts.py train `
        --data $v2m --out-dir $dir `
        --profile large --symmetry --symmetry-mode higgins-value --steps 60000 --lr 0.001 --batch 32 `
        --value-weight 1.0 --dist-weight 2.0 --policy-temperature $a.t `
        --value-target cand --value-listwise-weight 0.5 `
        --value-listwise-temperature 0.05 `
        --val-fraction 0.1 --patience 0 --eval-every 1000 `
        --weight-decay 0.0001 --lr-schedule cosine --lr-final-ratio 0.1 `
        --seed 0 --device cuda --quiet
    if ($LASTEXITCODE -ne 0) { Write-Output "DURDURULDU: $($a.name)"; exit 1 }
    & $py ml/export_onnx.py --checkpoint "$dir/checkpoint.pt" --out "$dir/model.onnx" `
        --output-version 2 --profile large
    if ($LASTEXITCODE -ne 0) { Write-Output "DURDURULDU: ihracat $($a.name)"; exit 1 }
    Write-Output "--- $($a.name) bitti $(Get-Date -Format o)"
}
Write-Output "=== F8-50.6b TAMAM $(Get-Date -Format o) ==="