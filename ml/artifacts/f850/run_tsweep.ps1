# F8-50.6: politika sicakligi taramasi.
#
# F8-50.5'in bulgusu: model kendi etiketlerini "oturtamiyor" gorunuyordu
# (in-sample ER 0,0035-0,0043, tam eslesme %80,7). Ama hedef dagilim
# T=0,1'de zaten cok yumusak: en iyi hamlenin ortalama olasiligi 0,404
# (medyan 0,342), entropi 1,584. Modelin ceHard'i 1,0198 -> p = 0,361.
# Yani model hedefin kendi keskinliginin %89'unda; oturtma acigi yok,
# **hedefin kendi belirsizligi** var.
#
# Siralama (argmax) dogrulugunu sinirlayan sey bu yuzden politika
# sicakligi. Bu tarama T = 0,1 / 0,05 / 0,03 / 0,02 kollarini olcuyor.
# T=0,1 kolu F8-50.4'un dw20m koluyla ayni (yeniden egitilmiyor).
$ErrorActionPreference = "Continue"
$root = "F:\Projects\VijualStudioski\TavlaAI_Project"
Set-Location $root
$env:PYTHONIOENCODING = "utf-8"
$env:PYTHONPATH = "$root\ml"
$py = "C:\Program Files\Python310\python.exe"
$run = "ml/runs/f850/tsweep"
$v2m = "ml/runs/f850/all_dagger3c_v2m.npz"

$arms = @(
    @{ name = "t05"; t = "0.05" },
    @{ name = "t03"; t = "0.03" },
    @{ name = "t02"; t = "0.02" }
)

Write-Output "=== F8-50.6 tarama basladi $(Get-Date -Format o) ==="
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
Write-Output "=== F8-50.6 TAMAM $(Get-Date -Format o) ==="