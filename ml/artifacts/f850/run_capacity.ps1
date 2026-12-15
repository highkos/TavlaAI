# F8-50.8: politika kafasi kapasitesi -- `xlarge` denenmedi.
#
# F8-50.6 oturtma acigini curuttu: model hedefin kendi keskinligini asiyor
# (p(en iyi) 0,4255 vs hedef 0,4035). Yani kapasite eksigi yok.
# Ama bu *mevcut* kapasiteyle olculdu. `large` (512,512,512) ile
# `xlarge` (1024,1024,512) arasindaki fark hic olculmedi.
#
# F8-50.14 sonrasi gerekce guclendi: in-sample ER 0,004015 ~ gercek ER
# 0,004072, yani model egitim verisini bile 0,0040'in altina indiremiyor
# (underfitting). Tam korpusta oran 642567/164370 = 3,9 parametre/pozisyon;
# ezberleme testinde (F8-50.10) bu oran 128 idi ve orada ER 0,000296'ya indi.
#
# Ayni recete, ayni T=0,05, tek degisken --profile. Korpus v3 (maskesiz).
$ErrorActionPreference = "Continue"
$root = "F:\Projects\VijualStudioski\TavlaAI_Project"
Set-Location $root
$env:PYTHONIOENCODING = "utf-8"
$env:PYTHONPATH = "$root\ml"
$py = "C:\Program Files\Python310\python.exe"
$run = "ml/runs/f850/cap"
$v3 = "ml/runs/f850/all_dagger3c_v3.npz"
$eval = "ml/runs/f840/selfplay_eval.json"

if (-not (Test-Path $v3)) { Write-Output "DURDURULDU: $v3 yok"; exit 1 }

$arms = @(
    @{ name = "xl"; profile = "xlarge" },
    @{ name = "md"; profile = "medium" }
)

Write-Output "=== F8-50.8 basladi $(Get-Date -Format o) ==="
foreach ($a in $arms) {
    $dir = "$run/$($a.name)"
    New-Item -ItemType Directory -Force -Path $dir | Out-Null
    Write-Output "--- $($a.name) ($($a.profile)) basladi $(Get-Date -Format o)"
    & $py ml/phase_experts.py train `
        --data $v3 --out-dir $dir `
        --profile $a.profile --symmetry --symmetry-mode higgins-value --steps 120000 --lr 0.001 --batch 32 `
        --value-weight 1.0 --dist-weight 2.0 --policy-temperature 0.05 `
        --value-target cand --value-listwise-weight 0.5 `
        --value-listwise-temperature 0.05 `
        --val-fraction 0.1 --patience 0 --eval-every 1000 `
        --weight-decay 0.0001 --lr-schedule cosine --lr-final-ratio 0.1 `
        --seed 0 --device cuda --quiet
    if ($LASTEXITCODE -ne 0) { Write-Output "DURDURULDU: $($a.name)"; exit 1 }
    & $py ml/export_onnx.py --checkpoint "$dir/checkpoint.pt" --out "$dir/model.onnx" `
        --output-version 2 --profile $a.profile
    if ($LASTEXITCODE -ne 0) { Write-Output "DURDURULDU: ihracat $($a.name)"; exit 1 }
    & $py ml/runs/f839/selfplay_shift.py er --model "$dir/model.onnx" --selfplay $eval `
        --limit 1000 --plies 2 --seed 4242 --out "$run/er_$($a.name)_1000.json"
    if ($LASTEXITCODE -ne 0) { Write-Output "DURDURULDU: ER $($a.name)"; exit 1 }
    & $py ml/artifacts/f850/paired_er.py "$run/er_$($a.name)_1000.json" "ml/runs/f850/er_P9_1000.json" `
        --out "$run/paired_$($a.name)_P9.json"
    if ($LASTEXITCODE -ne 0) { Write-Output "DURDURULDU: esli $($a.name)"; exit 1 }
    Write-Output "--- $($a.name) bitti $(Get-Date -Format o)"
}

# Kapasite sinyalinin dogrudan olcusu: buyuk model egitim verisini daha iyi
# oturtabiliyor mu? (F8-50.13: in-sample ER ~ gercek ER -> underfitting)
& $py ml/artifacts/f849/insample_er.py --corpus $v3 --limit 2000 --seed 7 `
    --models "$run/xl/model.onnx" "$run/md/model.onnx" --out "$run/insample_er.json"
if ($LASTEXITCODE -ne 0) { Write-Output "DURDURULDU: in-sample ER"; exit 1 }
Write-Output "=== F8-50.8 TAMAM $(Get-Date -Format o) ==="