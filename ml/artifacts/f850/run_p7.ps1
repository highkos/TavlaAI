# F8-50.4 asama B: P7 -- v2m korpusu (duzeltilmis dist + v1 maskesi).
#
# F8-50.4 taramasi iki kolu ayirdi:
#   * --dist-weight (2.0 / 0.5 / 0.0): politika kafasina etkisi yok
#     (ceHard 1,178 / 1,180 / 1,163; valTop1 0,7872 / 0,7833 / 0,7866).
#   * maskeleme (v2 / v2m): belirleyici kol. v2m ceHard 1,0242, valTop1
#     0,7933, valMSEBest 0,02164 -- hepsinde en iyi.
#
# Yani P6'nin politika gerilemesinin sebebi dist agirligi degil, maskenin
# kaldirilmasi: gnubg'nin kendi `hint` listesinde olmayan ~14 aday 2-ply
# equity ile etiketlenince siralama hedefine gurultu ekliyor.
#
# P7 = P5 recetesi + duzeltilmis dist, maske korunmus. Tek degisken dist
# perspektifi. Amac: duzeltmenin oyun gucune yansiyip yansimadigini olcmek.
$ErrorActionPreference = "Continue"
$root = "F:\Projects\VijualStudioski\TavlaAI_Project"
Set-Location $root
$env:PYTHONIOENCODING = "utf-8"
$env:PYTHONPATH = "$root\ml"
$py = "C:\Program Files\Python310\python.exe"
$run = "ml/runs/f850"
$dir = "$run/P7_gammon"
$eval = "ml/runs/f840/selfplay_eval.json"
$corpus = "ml/runs/f850/all_dagger3c_v2m.npz"

Write-Output "=== F8-50.4b basladi $(Get-Date -Format o) ==="
New-Item -ItemType Directory -Force -Path $dir | Out-Null
& $py ml/phase_experts.py train `
    --data $corpus --out-dir $dir `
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
    --limit 1000 --plies 2 --seed 4242 --out "$run/er_P7_1000.json"
Write-Output "ER bitti $(Get-Date -Format o)"

& $py ml/runs/f839/gnubg_control.py --selfplay "$eval" --model "$dir/model.onnx" `
    --limit 1000 --seed 20261210 --bearoff-share 0.14 --out "$run/control_P7_bearoff.json"
Write-Output "bearoff kontrol bitti $(Get-Date -Format o)"

Write-Output "=== F8-50.4b TAMAM $(Get-Date -Format o) ==="