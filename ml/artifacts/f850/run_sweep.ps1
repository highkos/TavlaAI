# F8-50c: dist agirligi ve maskeleme kaldirmanin politika kafasina etkisi.
#
# P6 (duzeltilmis korpus, dist-weight 2.0) deger/dagilim kafalarini iyilestirdi
# ama politika CE'sini 1.025 -> 1.169 kotulestirdi. Iki supheli var:
#   (a) duzeltilmis dist hedefi artik cok guclu bir kisit (agirlik cok yuksek),
#   (b) maskeleme kaldirilinca listwise hedef 8 -> 22,4 adaya cikti.
# Bu tarama ikisini ayirir. 60K adim, P5/P6 ile ayni diger her sey.
$ErrorActionPreference = "Continue"
$root = "F:\Projects\VijualStudioski\TavlaAI_Project"
Set-Location $root
$env:PYTHONIOENCODING = "utf-8"
$env:PYTHONPATH = "$root\ml"
$py = "C:\Program Files\Python310\python.exe"
$run = "ml/runs/f850/sweep"
$v2 = "ml/runs/f850/all_dagger3c_v2.npz"
$v2m = "ml/runs/f850/all_dagger3c_v2m.npz"

$arms = @(
    @{ name = "dw20";  data = $v2;  dw = "2.0" },
    @{ name = "dw05";  data = $v2;  dw = "0.5" },
    @{ name = "dw00";  data = $v2;  dw = "0.0" },
    @{ name = "dw20m"; data = $v2m; dw = "2.0" }
)

Write-Output "=== F8-50c tarama basladi $(Get-Date -Format o) ==="
foreach ($a in $arms) {
    $dir = "$run/$($a.name)"
    New-Item -ItemType Directory -Force -Path $dir | Out-Null
    Write-Output "--- $($a.name) basladi $(Get-Date -Format o)"
    & $py ml/phase_experts.py train `
        --data $a.data --out-dir $dir `
        --profile large --symmetry --symmetry-mode higgins-value --steps 60000 --lr 0.001 --batch 32 `
        --value-weight 1.0 --dist-weight $a.dw --policy-temperature 0.1 `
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
Write-Output "=== F8-50c TAMAM $(Get-Date -Format o) ==="