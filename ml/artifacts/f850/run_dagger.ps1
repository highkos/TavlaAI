# Genel DAgger surucusu (tur 7+). Tur 6 surucusunun parametreli hali.
#
# Kullanim:
#   .\run_dagger.ps1 -Round 7 -Model ml/runs/f850/P12_gammon/model.onnx `
#       -Games 14000 -Positions 200000 -Seed 20261224 -Prev all_dagger6.npz
#
# Kota otomatik: contact %60 / bar %25 / race %15 (dagger.py PHASE_TARGET).
# SURDURULEBILIR: var olan dilim atlanir; kesinti olursa kaldigi yerden devam.
param(
	[int]$Round = 7,
	[string]$Model = "ml/runs/f850/P12_gammon/model.onnx",
	[int]$Games = 14000,
	[int]$Positions = 200000,
	[int]$Seed = 20261224,
	[int]$Shards = 96,
	[int]$Wave = 12,
	[string]$Prev = "all_dagger6.npz"
)
$ErrorActionPreference = "Continue"
$root = "F:\Projects\VijualStudioski\TavlaAI_Project"
Set-Location $root
$env:PYTHONIOENCODING = "utf-8"
$env:PYTHONPATH = "$root\ml"
$py = "C:\Program Files\Python310\python.exe"
$run = "ml/runs/f850"
$tag = "d$Round"
$pos = "$run/dagger${Round}_positions.json"
$prevPath = "$run/$Prev"
$allOut = "$run/all_dagger$Round.npz"

if (-not (Test-Path $Model)) { Write-Output "DURDURULDU: $Model yok"; exit 1 }
if (-not (Test-Path $prevPath)) { Write-Output "DURDURULDU: $prevPath yok"; exit 1 }

if (-not (Test-Path $pos)) {
	Write-Output "=== DAgger tur $Round pozisyon toplama basladi $(Get-Date -Format o) ==="
	& $py ml/artifacts/f840/dagger.py gen `
		--model $Model --games $Games --seed $Seed --positions $Positions `
		--out $pos --stats "$run/dagger${Round}_stats.json"
	if ($LASTEXITCODE -ne 0) { Write-Output "DURDURULDU: pozisyon toplama"; exit 1 }
	Write-Output "toplama bitti $(Get-Date -Format o)"
}

Write-Output "=== DAgger tur $Round etiketleme basladi $(Get-Date -Format o) ==="
$todo = @()
for ($i = 0; $i -lt $Shards; $i++) {
	if (-not (Test-Path "$run/${tag}_shard_$i.npz")) { $todo += $i }
}
Write-Output "etiketlenecek dilim: $($todo.Count)/$Shards"

for ($w = 0; $w -lt $todo.Count; $w += $Wave) {
	$batch = $todo[$w..([Math]::Min($w + $Wave - 1, $todo.Count - 1))]
	$procs = @()
	foreach ($i in $batch) {
		$a = @(
			"ml/gnubg_distill.py", "label-policy",
			"--positions-file", $pos,
			"--shards", "$Shards", "--shard-index", "$i",
			"--plies", "2", "--dists", "--persistent",
			"--out", "$run/${tag}_shard_$i.npz", "--quiet"
		)
		$procs += Start-Process -FilePath $py -ArgumentList $a -WindowStyle Hidden -PassThru `
			-RedirectStandardOutput "$root/$run/${tag}_label_$i.log" -RedirectStandardError "$root/$run/${tag}_label_$i.err"
	}
	Write-Output "dalga $($w / $Wave + 1): dilim $($batch -join ',') PID $($procs.Id -join ',')"
	$procs | Wait-Process
	$missing = @()
	foreach ($i in $batch) {
		if (-not (Test-Path "$run/${tag}_shard_$i.npz")) { $missing += $i }
	}
	if ($missing.Count -gt 0) {
		Write-Output "DURDURULDU: dalga eksik dilim $($missing -join ',')"
		foreach ($i in $missing) { Get-Content "$root/$run/${tag}_label_$i.err" -Tail 5 }
		exit 1
	}
	Write-Output "dalga bitti $(Get-Date -Format o)"
}
Write-Output "etiketleme bitti $(Get-Date -Format o)"

$missing = 0
for ($i = 0; $i -lt $Shards; $i++) {
	if (-not (Test-Path "$run/${tag}_shard_$i.npz")) { Write-Output "EKSIK dilim $i"; $missing++ }
}
if ($missing -gt 0) { Write-Output "DURDURULDU: $missing dilim yok"; exit 1 }

$shardArgs = @()
for ($i = 0; $i -lt $Shards; $i++) { $shardArgs += @("--shard", "$run/${tag}_shard_$i.npz") }
& $py ml/gnubg_distill.py merge-policy @shardArgs --out "$run/dagger$Round.npz" --json "$run/dagger${Round}_merge.json"
if ($LASTEXITCODE -ne 0) { Write-Output "DURDURULDU: birlestirme"; exit 1 }

& $py ml/gnubg_distill.py merge-policy --shard $prevPath --shard "$run/dagger$Round.npz" `
	--out $allOut --json "$run/all_dagger${Round}_merge.json"
if ($LASTEXITCODE -ne 0) { Write-Output "DURDURULDU: korpus birlestirme"; exit 1 }

Write-Output "=== DAgger tur $Round TAMAM $(Get-Date -Format o) ==="