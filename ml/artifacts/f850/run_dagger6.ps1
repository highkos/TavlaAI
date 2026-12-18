# F8-50.28: DAgger tur 6 -- P11'in kendi dagilimindan 200k pozisyon.
#
# F8-50.27: tur 5 (+195687 pozisyon, korpus 184369 -> 380056) ER'yi
# 0,003909 -> 0,003044 dusurdu (-%22,1; P8'e karsi -0,000966, anlamli).
# Olculen egim (ER ~ N^-0,33) korpusu 1,53 kat buyutmenin ER'yi ~%13
# dusurecegini ongoruyor: 0,003044 -> ~0,00265, yani gnubg'nin statik
# (0-ply) degerlendirmesinin (0,002708) altina iner.
#
# Kota tur 4/5 ile ayni (contact %60 / bar %25 / race %15); tek degisken
# korpus buyuklugu. Uretici P11'dur (tur 5'te P10 idi).
#
# SURDURULEBILIR: 96 dilim x ~2083 pozisyon, dilim basi ~63 dk; var olan
# dilim atlanir, kesinti olursa kaldigi yerden devam eder.
# KALICI SUREC: --persistent (F8-50.25) -- 12 isci 6,62 poz/sn, 200k ~8,4 sa.
$ErrorActionPreference = "Continue"
$root = "F:\Projects\VijualStudioski\TavlaAI_Project"
Set-Location $root
$env:PYTHONIOENCODING = "utf-8"
$env:PYTHONPATH = "$root\ml"
$py = "C:\Program Files\Python310\python.exe"
$run = "ml/runs/f850"
$shards = 96
$wave = 12
$pos = "$run/dagger6_positions.json"
$model = "$run/P11_gammon/model.onnx"

if (-not (Test-Path $model)) { Write-Output "DURDURULDU: $model yok"; exit 1 }
if (-not (Test-Path "$run/all_dagger5.npz")) { Write-Output "DURDURULDU: all_dagger5.npz yok"; exit 1 }

if (-not (Test-Path $pos)) {
	Write-Output "=== F8-50.28 pozisyon toplama basladi $(Get-Date -Format o) ==="
	& $py ml/artifacts/f840/dagger.py gen `
		--model $model --games 14000 --seed 20261223 --positions 200000 `
		--out $pos --stats "$run/dagger6_stats.json"
	if ($LASTEXITCODE -ne 0) { Write-Output "DURDURULDU: pozisyon toplama"; exit 1 }
	Write-Output "toplama bitti $(Get-Date -Format o)"
}

Write-Output "=== F8-50.28 etiketleme basladi $(Get-Date -Format o) ==="
$todo = @()
for ($i = 0; $i -lt $shards; $i++) {
	if (-not (Test-Path "$run/d6_shard_$i.npz")) { $todo += $i }
}
Write-Output "etiketlenecek dilim: $($todo.Count)/$shards"

for ($w = 0; $w -lt $todo.Count; $w += $wave) {
	$batch = $todo[$w..([Math]::Min($w + $wave - 1, $todo.Count - 1))]
	$procs = @()
	foreach ($i in $batch) {
		$a = @(
			"ml/gnubg_distill.py", "label-policy",
			"--positions-file", $pos,
			"--shards", "$shards", "--shard-index", "$i",
			"--plies", "2", "--dists", "--persistent",
			"--out", "$run/d6_shard_$i.npz", "--quiet"
		)
		$procs += Start-Process -FilePath $py -ArgumentList $a -WindowStyle Hidden -PassThru `
			-RedirectStandardOutput "$root/$run/d6_label_$i.log" -RedirectStandardError "$root/$run/d6_label_$i.err"
	}
	Write-Output "dalga $($w / $wave + 1): dilim $($batch -join ',') PID $($procs.Id -join ',')"
	$procs | Wait-Process
	$missing = @()
	foreach ($i in $batch) {
		if (-not (Test-Path "$run/d6_shard_$i.npz")) { $missing += $i }
	}
	if ($missing.Count -gt 0) {
		Write-Output "DURDURULDU: dalga eksik dilim $($missing -join ',')"
		foreach ($i in $missing) { Get-Content "$root/$run/d6_label_$i.err" -Tail 5 }
		exit 1
	}
	Write-Output "dalga bitti $(Get-Date -Format o)"
}
Write-Output "etiketleme bitti $(Get-Date -Format o)"

$missing = 0
for ($i = 0; $i -lt $shards; $i++) {
	if (-not (Test-Path "$run/d6_shard_$i.npz")) { Write-Output "EKSIK dilim $i"; $missing++ }
}
if ($missing -gt 0) { Write-Output "DURDURULDU: $missing dilim yok"; exit 1 }

$shardArgs = @()
for ($i = 0; $i -lt $shards; $i++) { $shardArgs += @("--shard", "$run/d6_shard_$i.npz") }
& $py ml/gnubg_distill.py merge-policy @shardArgs --out "$run/dagger6.npz" --json "$run/dagger6_merge.json"
if ($LASTEXITCODE -ne 0) { Write-Output "DURDURULDU: birlestirme"; exit 1 }

& $py ml/gnubg_distill.py merge-policy --shard "$run/all_dagger5.npz" --shard "$run/dagger6.npz" `
	--out "$run/all_dagger6.npz" --json "$run/all_dagger6_merge.json"
if ($LASTEXITCODE -ne 0) { Write-Output "DURDURULDU: korpus birlestirme"; exit 1 }

Write-Output "=== F8-50.28 TAMAM $(Get-Date -Format o) ==="