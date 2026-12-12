# F8-46 asama A: egitim butcesi merdiveni, 200000 -> 500000 adim (P5).
#
# F8-44 P4'u 200.000 adimda egitti ve valCe hala dusuyordu (bestStep 197000/200000,
# valCe 0.121641). F8-45 gercek mesafeyi olctu: P4 vs gnubg 2-ply -0.1335 ppg.
#
# Bu asama TEK degiskeni degistirir: adim sayisi 200000 -> 500000. Korpus,
# profil, simetri, agirliklar, tohum, cosine programi -- hepsi P4 ile birebir.
# Amac: valCe egrisinin nerede dondugunu ve ppg'nin nereye oturdugunu olcmek.
#
# 3-ply etiketleri BILEREK yok. Gerekce (F8-46.1): P4'un kendi 2-ply
# etiketlerine karsi korpus ER'si 0.005994, yani sifir degil; kisit etiket
# tavani degil ogrenme. Etiket tavanini yukseltmek 0.13 ppg'lik acigi kapatmaz.
$ErrorActionPreference = "Continue"
$root = "F:\Projects\VijualStudioski\TavlaAI_Project"
Set-Location $root
$env:PYTHONIOENCODING = "utf-8"
$env:PYTHONPATH = "$root\ml"
$py = "C:\Program Files\Python310\python.exe"
$run = "ml/runs/f846"
$dir = "$run/P5_gammon"
$eval = "ml/runs/f840/selfplay_eval.json"

Write-Output "=== F8-46a basladi $(Get-Date -Format o) ==="
New-Item -ItemType Directory -Force -Path $dir | Out-Null
& $py ml/phase_experts.py train `
    --data "ml/runs/f843/all_dagger3c.npz" --out-dir $dir `
    --profile large --symmetry --symmetry-mode higgins-value --steps 500000 --lr 0.001 --batch 32 `
    --value-weight 1.0 --dist-weight 2.0 --policy-temperature 0.1 `
    --value-target cand --value-listwise-weight 0.5 `
    --value-listwise-temperature 0.05 `
    --val-fraction 0.1 --patience 0 --eval-every 1000 `
    --weight-decay 0.0001 --lr-schedule cosine --lr-final-ratio 0.1 `
    --seed 0 --device cuda
if ($LASTEXITCODE -ne 0) { Write-Output "DURDURULDU: egitim"; exit 1 }
Write-Output "egitim bitti $(Get-Date -Format o)"

& $py ml/export_onnx.py --checkpoint "$dir/checkpoint.pt" --out "$dir/model.onnx" `
    --output-version 2 --profile large
if ($LASTEXITCODE -ne 0) { Write-Output "DURDURULDU: ihracat"; exit 1 }
Write-Output "ihracat bitti $(Get-Date -Format o)"

& $py ml/value_diag.py --model "$dir/model.onnx" `
    --corpus ml/artifacts/reference_corpus_v3.json --split all `
    --cache ml/runs/f832/ref_v3_all.json --rank-blend --per-case `
    --out "$dir/value_diag.json" --md "$dir/value_diag.md"
Write-Output "value_diag bitti $(Get-Date -Format o)"

& $py ml/runs/f839/selfplay_shift.py er --model "$dir/model.onnx" --selfplay "$eval" `
    --limit 1000 --plies 2 --seed 4242 --out "$run/er_P5_1000.json"
Write-Output "ER bitti $(Get-Date -Format o)"

& $py ml/runs/f839/gnubg_control.py --selfplay "$eval" --model "$dir/model.onnx" `
    --limit 1000 --seed 20261210 --bearoff-share 0.14 --out "$run/control_P5_bearoff.json"
Write-Output "bearoff kontrol bitti $(Get-Date -Format o)"

Write-Output "=== F8-46a TAMAM $(Get-Date -Format o) ==="