# F8-38: deger kafasina 6 sinifli dagilim terimi (mars/backgammon korlugu)
#
# F8-37 sonrasi tani: yaris fazinda deger kafasinin siralama korelasyonu
# 0,323 (normal pozisyonlarda 0,876). En kotu vakalarda gercek equity
# araligi -3,00..-2,00 (backgammon vs mars) ama kafamiz sikistiriyor.
# Mars kovasi (2<=|eq|<3) ER 0,076486 -- normal pozisyonlarin 10 kati;
# 35 vaka (korpusun %3,5'i) deger kaybinin %27'sini tasiyor.
#
# Kok neden: kayip skaler equity uzerinde MSE. Mars pozisyonunda tum
# adaylar ~-2,0 oldugu icin MSE gradyani neredeyse sifir; kafa mars ve
# backgammon olasiliklarini ayirmayi ogrenmeye tesvik edilmiyor.
#
# Cozum: `dist` (en iyi adayin gnubg 6 sinifli dagilimi) zaten veri
# kumesinde var (hasDist=True, 114652/118371 satir gecerli) ve
# `train_policy_head` icinde KL terimi hazir -- ama `dist_weight = 0,0`.
# Tek degisken: dist_weight.
#
# Kontrol: Kol L (ayni tarif, dist_weight 0,0).
# Kapi: mars kovasi deger ER < 0,076486 **ve** genel deger ER kotulesmesin.
$ErrorActionPreference = "Continue"
$root = "F:\Projects\VijualStudioski\TavlaAI_Project"
Set-Location $root
$env:PYTHONIOENCODING = "utf-8"
$py = "C:\Program Files\Python310\python.exe"

$arms = @(
    @{ name = "M_dw05"; dw = "0.5" },
    @{ name = "N_dw20"; dw = "2.0" }
)

foreach ($a in $arms) {
    $dir = "ml/runs/f838/$($a.name)"
    New-Item -ItemType Directory -Force -Path $dir | Out-Null
    Write-Output "=== $($a.name) egitim (large, higgins-value, cand, lw=0.5, dw=$($a.dw)) ==="
    & $py ml/phase_experts.py train `
        --data ml/runs/f820/split/all.npz --out-dir $dir `
        --profile large --symmetry --symmetry-mode higgins-value --steps 40000 --lr 0.001 --batch 32 `
        --value-weight 1.0 --dist-weight $a.dw --policy-temperature 0.1 `
        --value-target cand --value-listwise-weight 0.5 `
        --value-listwise-temperature 0.05 `
        --val-fraction 0.1 --patience 0 --eval-every 500 `
        --weight-decay 0.0001 --lr-schedule cosine --lr-final-ratio 0.1 `
        --seed 0 --device cuda
    if ($LASTEXITCODE -ne 0) { Write-Output "EGITIM BASARISIZ: $($a.name)"; continue }

    Write-Output "=== $($a.name) ONNX ==="
    & $py ml/export_onnx.py --checkpoint "$dir/checkpoint.pt" --out "$dir/model.onnx" `
        --output-version 2 --profile large
    if ($LASTEXITCODE -ne 0) { Write-Output "IHRACAT BASARISIZ: $($a.name)"; continue }

    Write-Output "=== $($a.name) value_diag (n=1000) ==="
    & $py ml/value_diag.py --model "$dir/model.onnx" `
        --corpus ml/artifacts/reference_corpus_v3.json --split all `
        --cache ml/runs/f832/ref_v3_all.json --rank-blend --per-case `
        --out "$dir/value_diag.json" --md "$dir/value_diag.md"
    Write-Output "=== $($a.name) bitti ==="
}
Write-Output "=== F8-38 TAMAM ==="