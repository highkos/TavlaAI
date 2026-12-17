# F8-50.23: DAgger tur 5 -- P10'un kendi dagilimindan 200k pozisyon.
#
# F8-50.22 bulgusu: tur 4 (+20000 pozisyon, +%12,2 korpus) ER'yi %2,9
# iyilestirdi ama anlamli degil; ppg farki da anlamli degil. Olculen veri
# olcekleme egimi (ER ~ N^-0,25) bu kadarcik artisi zaten ongoruyordu.
# Bu tur ayni eksende 10 kat buyuk adim atar: +200000 pozisyon, korpusu
# 184369 -> 384369 (%108) buyutur. Egim tutarsa ER ~ %17 duser ve fark
# esli bootstrap'in +-0,00027'lik araliginin disina cikar.
#
# Kota tur 4 ile ayni (contact %60 / bar %25 / race %15); tek degisken
# korpus buyuklugu. Uretici P10'dur (tur 4'te P8 idi).
#
# SURDURULEBILIR (F8-50.24): 200k pozisyon 12 cekirdekte ~9 saat suruyor ve
# etiketleme dilim basina tek seferde yaziliyor. Onceki kosu oturum
# kesintisinde 13 saati bosa harcadi. Bu yuzden dilimler kucultuldu
# (96 dilim x ~2083 pozisyon, dilim basi ~70 dk) ve var olan dilim
# atlanir: kesinti olursa betik kaldigi yerden devam eder.
#
# KALICI SUREC (F8-50.25): --persistent eklendi. Eskiden her pozisyon iki
# gnubg sureci aciyordu (hint + eval) ve surec baslatma makinede serilestigi
# icin 12 isci 1,09 poz/sn'de tikaniyordu (200k = 51 saat). Kalici surecte
# ayni 12 isci 6,62 poz/sn veriyor (200k = ~8,4 saat). Etiketler birebir
# ayni: 3 dilimde (race/contact/bar) karsilastirildi, tum diziler esit.
$ErrorActionPreference = "Continue"
$root = "F:\Projects\VijualStudioski\TavlaAI_Project"
Set-Location $root
$env:PYTHONIOENCODING = "utf-8"
$env:PYTHONPATH = "$root\ml"
$py = "C:\Program Files\Python310\python.exe"
$run = "ml/runs/f850"
$shards = 96
$wave = 12
$pos = "$run/dagger5_positions.json"
$model = "$run/P10_gammon/model.onnx"

if (-not (Test-Path $model)) { Write-Output "DURDURULDU: $model yok"; exit 1 }

if (-not (Test-Path $pos)) {
	Write-Output "=== F8-50.23 pozisyon toplama basladi $(Get-Date -Format o) ==="
	& $py ml/artifacts/f840/dagger.py gen `
		--model $model --games 14000 --seed 20261222 --positions 200000 `
		--out $pos --stats "$run/dagger5_stats.json"
	if ($LASTEXITCODE -ne 0) { Write-Output "DURDURULDU: pozisyon toplama"; exit 1 }
	Write-Output "toplama bitti $(Get-Date -Format o)"
}

Write-Output "=== F8-50.23 etiketleme basladi $(Get-Date -Format o) ==="
$todo = @()
for ($i = 0; $i -lt $shards; $i++) {
	if (-not (Test-Path "$run/d5_shard_$i.npz")) { $todo += $i }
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
			"--out", "$run/d5_shard_$i.npz", "--quiet"
		)
		$procs += Start-Process -FilePath $py -ArgumentList $a -WindowStyle Hidden -PassThru `
			-RedirectStandardOutput "$root/$run/d5_label_$i.log" -RedirectStandardError "$root/$run/d5_label_$i.err"
	}
	Write-Output "dalga $($w / $wave + 1): dilim $($batch -join ',') PID $($procs.Id -join ',')"
	$procs | Wait-Process
	$missing = @()
	foreach ($i in $batch) {
		if (-not (Test-Path "$run/d5_shard_$i.npz")) { $missing += $i }
	}
	if ($missing.Count -gt 0) {
		Write-Output "DURDURULDU: dalga eksik dilim $($missing -join ',')"
		foreach ($i in $missing) { Get-Content "$root/$run/d5_label_$i.err" -Tail 5 }
		exit 1
	}
	Write-Output "dalga bitti $(Get-Date -Format o)"
}
Write-Output "etiketleme bitti $(Get-Date -Format o)"

$missing = 0
for ($i = 0; $i -lt $shards; $i++) {
	if (-not (Test-Path "$run/d5_shard_$i.npz")) { Write-Output "EKSIK dilim $i"; $missing++ }
}
if ($missing -gt 0) { Write-Output "DURDURULDU: $missing dilim yok"; exit 1 }

$shardArgs = @()
for ($i = 0; $i -lt $shards; $i++) { $shardArgs += @("--shard", "$run/d5_shard_$i.npz") }
& $py ml/gnubg_distill.py merge-policy @shardArgs --out "$run/dagger5.npz" --json "$run/dagger5_merge.json"
if ($LASTEXITCODE -ne 0) { Write-Output "DURDURULDU: birlestirme"; exit 1 }

& $py ml/gnubg_distill.py merge-policy --shard "$run/all_dagger4r.npz" --shard "$run/dagger5.npz" `
	--out "$run/all_dagger5.npz" --json "$run/all_dagger5_merge.json"
if ($LASTEXITCODE -ne 0) { Write-Output "DURDURULDU: korpus birlestirme"; exit 1 }

Write-Output "=== F8-50.23 TAMAM $(Get-Date -Format o) ==="