# F8-50.14: P9'dan isinma baslangici -- iki soruyu tek kosuda yanitlar.
#
# F8-50.13 (maske kaldirma) sonucu: CE 2,4x iyilesti (trainCe 0,0898 -> 0,0380,
# bestValCe 0,1044 -> 0,0484) ama ER **degismedi** (0,004072 vs 0,003906,
# anlamli degil). Yani maske ER'in darbogazi degildi.
#
# Kritik gozlem: in-sample ER 0,004015 ~ gercek ER 0,004072. **Genelleme
# acigi yok.** Model ezberlesmiyor, *yetersiz oturuyor*. P9'un bestStep'i
# 493000/500000, yani butce de tuketilmemis.
#
# Bu kosu iki kolu ayni anda olcer:
#   rw0 : P9'dan isinma, 100 bin adim, rank-weight 0  -> "daha cok egitim
#         yardim ediyor mu?" (P9'a karsi)
#   rw1 : P9'dan isinma, 100 bin adim, rank-weight 1  -> "siralama terimi
#         yardim ediyor mu?" (rw0'a karsi)
#
# Siralama terimi neden: ER bir **argmax** olcusu; yumusak KL (T=0,05) yakin
# esitliklerde yanlis siralamayi neredeyse cezalandirmaz. Ikili siralama
# terimi dogrudan olculen metrigi hedefler. F8-50.9'da `--rank-target policy`
# ile ihrac edilen `policy_logit` uzerine uygulanir (olu `rank_head` degil).
#
# Isinma baslangici agirliklari yukler (strict=False), optimizer ve adim
# sayaci sifirdan baslar -- yani bu bir fine-tune.
$ErrorActionPreference = "Continue"
$root = "F:\Projects\VijualStudioski\TavlaAI_Project"
Set-Location $root
$env:PYTHONIOENCODING = "utf-8"
$env:PYTHONPATH = "$root\ml"
$py = "C:\Program Files\Python310\python.exe"
$run = "ml/runs/f850/rank2"
$v3 = "ml/runs/f850/all_dagger3c_v3.npz"
$eval = "ml/runs/f840/selfplay_eval.json"
$p9 = "ml/runs/f850/P9_gammon/checkpoint.pt"

if (-not (Test-Path $p9)) { Write-Output "DURDURULDU: $p9 yok"; exit 1 }
if (-not (Test-Path $v3)) { Write-Output "DURDURULDU: $v3 yok"; exit 1 }

$arms = @(
	@{ name = "rw0"; rw = 0.0 },
	@{ name = "rw1"; rw = 1.0 }
)

Write-Output "=== F8-50.14 basladi $(Get-Date -Format o) ==="
foreach ($a in $arms) {
	$dir = "$run/$($a.name)"
	New-Item -ItemType Directory -Force -Path $dir | Out-Null
	Write-Output "--- $($a.name) (rank_weight=$($a.rw)) basladi $(Get-Date -Format o)"
	& $py ml/phase_experts.py train `
		--data $v3 --out-dir $dir --warm-start $p9 `
		--profile large --symmetry --symmetry-mode higgins-value --steps 100000 --lr 0.0005 --batch 32 `
		--value-weight 1.0 --dist-weight 2.0 --policy-temperature 0.05 `
		--value-target cand --value-listwise-weight 0.5 `
		--value-listwise-temperature 0.05 `
		--rank-weight $a.rw --rank-target policy `
		--val-fraction 0.1 --patience 0 --eval-every 1000 `
		--weight-decay 0.0001 --lr-schedule cosine --lr-final-ratio 0.1 `
		--seed 0 --device cuda --quiet
	if ($LASTEXITCODE -ne 0) { Write-Output "DURDURULDU: $($a.name)"; exit 1 }
	& $py ml/export_onnx.py --checkpoint "$dir/checkpoint.pt" --out "$dir/model.onnx" `
		--output-version 2 --profile large
	if ($LASTEXITCODE -ne 0) { Write-Output "DURDURULDU: ihracat $($a.name)"; exit 1 }
	& $py ml/runs/f839/selfplay_shift.py er --model "$dir/model.onnx" --selfplay $eval `
		--limit 1000 --plies 2 --seed 4242 --out "$run/er_$($a.name)_1000.json"
	if ($LASTEXITCODE -ne 0) { Write-Output "DURDURULDU: ER $($a.name)"; exit 1 }
	& $py ml/artifacts/f850/paired_er.py "$run/er_$($a.name)_1000.json" "ml/runs/f850/er_P9_1000.json" `
		--out "$run/paired_$($a.name)_P9.json"
	if ($LASTEXITCODE -ne 0) { Write-Output "DURDURULDU: esli $($a.name)"; exit 1 }
	Write-Output "--- $($a.name) bitti $(Get-Date -Format o)"
}

& $py ml/artifacts/f850/paired_er.py "$run/er_rw1_1000.json" "$run/er_rw0_1000.json" `
	--out "$run/paired_rw1_rw0.json"
if ($LASTEXITCODE -ne 0) { Write-Output "DURDURULDU: esli rw1/rw0"; exit 1 }

Write-Output "=== F8-50.14 TAMAM $(Get-Date -Format o) ==="
