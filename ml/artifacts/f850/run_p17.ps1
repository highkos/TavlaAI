# F8-50.36: P17 -- value-listwise-weight 2.0, tam 500K butce.
#
# F8-50.21 (103.61): model kendi self-play dagiliminda gnubg 0-ply'a
# kaybediyor, referans korpusunda ise gnubg 1-ply'yi geciyor. DAgger turu 6
# P11'in oyunundan uretildi; P12'nin kendi dagilimi korpusta yok. Tur 7
# P12'yi uretici olarak kullanir.
#
# F8-50.35 (103.94.5): 100K adim YETERSIZ -- P16c (100K, all_dagger6,
# P12 ile ayni recete/tohum) 0,003268 vs P12 0,002974, anlamli daha kotu.
# F8-50.31'in "100K doyuyor" bulgusu P13v pilotuna dayaniyordu; o pilot
# --value-listwise-weight degerini de 2,0'a cikarmisti.
#
# P13v pilot (vlw 2,0, 100K) 0,002963 verdi -- P12'nin 500K'daki 0,002974
# degerine esit. Yani vlw 2,0 yakinsamayi ~5 kat hizlandiriyor olabilir ve
# hic tam butcede denenmedi. Bu kosu tek degiskeni (vlw 0,5 -> 2,0) tam
# 500K butcede test eder; korpus P12 ile ayni (all_dagger6.npz).
param(
	[string]$Tag = "P17",
	[string]$Data = "ml/runs/f850/all_dagger6.npz",
	[string]$Compare = "P12",
	[string]$CompareFile = "ml/runs/f850/er_score_P12.json",
	[string]$CompareKey = "P12_gammon",
	[int]$Steps = 500000
)
$ErrorActionPreference = "Continue"
$root = "F:\Projects\VijualStudioski\TavlaAI_Project"
Set-Location $root
$env:PYTHONIOENCODING = "utf-8"
$env:PYTHONPATH = "$root\ml"
$py = "C:\Program Files\Python310\python.exe"
$run = "ml/runs/f850"
$cache = "$run/er_ref_8505.json"
$dir = "$run/${Tag}_gammon"

if (-not (Test-Path $Data)) { Write-Output "DURDURULDU: $Data yok"; exit 1 }
if (-not (Test-Path $cache)) { Write-Output "DURDURULDU: $cache yok"; exit 1 }

Write-Output "=== $Tag basladi $(Get-Date -Format o) ==="
New-Item -ItemType Directory -Force -Path $dir | Out-Null

if (-not (Test-Path "$dir/train_report.json")) {
	& $py ml/phase_experts.py train `
		--data $Data --out-dir $dir `
		--profile large --symmetry --symmetry-mode higgins-value --steps $Steps --lr 0.001 --batch 32 `
		--value-weight 1.0 --dist-weight 2.0 --policy-temperature 0.05 `
		--value-target cand --value-listwise-weight 2.0 `
		--value-listwise-temperature 0.05 `
		--val-fraction 0.1 --patience 0 --eval-every 1000 `
		--weight-decay 0.0001 --lr-schedule cosine --lr-final-ratio 0.1 `
		--seed 0 --device cuda --quiet `
		--checkpoint-every 5000 --resume
	if ($LASTEXITCODE -ne 0) { Write-Output "DURDURULDU: egitim"; exit 1 }
	Write-Output "egitim bitti $(Get-Date -Format o)"
} else {
	Write-Output "egitim atlandi (train_report var)"
}

if (-not (Test-Path "$dir/model.onnx")) {
	& $py ml/export_onnx.py --checkpoint "$dir/checkpoint.pt" --out "$dir/model.onnx" `
		--output-version 2 --profile large
	if ($LASTEXITCODE -ne 0) { Write-Output "DURDURULDU: ihracat"; exit 1 }
	Write-Output "ihracat bitti $(Get-Date -Format o)"
}

& $py ml/artifacts/f850/er_score_path.py --cache $cache `
	--selfplay "$run/selfplay_big.json" --model "$dir/model.onnx" `
	--paths policy --out "$run/er_paths_$Tag.json" --quiet
if ($LASTEXITCODE -ne 0) { Write-Output "DURDURULDU: ER"; exit 1 }
Write-Output "ER bitti $(Get-Date -Format o)"

& $py ml/artifacts/f850/er_compare.py "$run/er_paths_$Tag.json" policy `
	$CompareFile $CompareKey --out "$run/er_compare_${Tag}_$Compare.json"
if ($LASTEXITCODE -ne 0) { Write-Output "DURDURULDU: $Tag - $Compare"; exit 1 }

# Ikinci kiyas: gnubg 2-ply oyunu dagilimi (reference_corpus_v3, 1000 vaka).
# F8-50.35 oncesi olcum: P12'nin P8'e gore kazanci yalnizca self-play
# dagiliminda (0,004010 -> 0,002974); referans korpusunda fark yok
# (+0,000396 [-0,000619; +0,001422]). Iki kiyas birlikte raporlanir.
$refCache = "$run/refv3_cache.json"
if (Test-Path $refCache) {
	& $py ml/value_diag.py --model "$dir/model.onnx" `
		--corpus ml/artifacts/reference_corpus_v3.json --split all --plies 2 `
		--paths policy --per-case --cache $refCache `
		--out "$run/value_diag_${Tag}_refv3.json"
	if ($LASTEXITCODE -ne 0) { Write-Output "DURDURULDU: refv3"; exit 1 }
} else {
	Write-Output "refv3 atlandi ($refCache yok)"
}

Write-Output "=== $Tag TAMAM $(Get-Date -Format o) ==="