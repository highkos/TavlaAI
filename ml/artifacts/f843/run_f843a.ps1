# F8-43: gammon-yarisi bearoff korpusu -- etiketleme + birlestirme
#
# F8-42, uc korpusta da (all.npz / all_dagger.npz / all_dagger2.npz) rakip
# pip'i 200'un uzerinde olan **tek bir** bearoff pozisyonu bulamadi. Bearoff
# pozisyonlarinda rakibin pip medyani 31, p99'u 97, en buyugu 193; basarisiz
# uc vaka ise 270-275. Model o bolgeyi hic gormedi.
#
# Bu asama 4000 sentetik gammon-yarisi bearoff pozisyonunu gnubg 2-ply ile
# etiketler ve all_dagger2.npz'e ekler.
$ErrorActionPreference = "Continue"
$root = "F:\Projects\VijualStudioski\TavlaAI_Project"
Set-Location $root
$env:PYTHONIOENCODING = "utf-8"
$env:PYTHONPATH = "$root\ml"
$py = "C:\Program Files\Python310\python.exe"
$run = "ml/runs/f843"
$shards = 8
New-Item -ItemType Directory -Force -Path $run | Out-Null

Write-Output "=== F8-43 asama A basladi $(Get-Date -Format o) ==="

if (-not (Test-Path "$run/gammon_race_positions.json")) {
    & $py ml/runs/f843/gen_gammon_race.py --count 4000 --out "$run/gammon_race_positions.json"
    if ($LASTEXITCODE -ne 0) { Write-Output "DURDURULDU: uretim"; exit 1 }
}

$procs = @()
for ($i = 0; $i -lt $shards; $i++) {
    $a = @(
        "ml/gnubg_distill.py", "label-policy",
        "--positions-file", "$run/gammon_race_positions.json",
        "--shards", $shards, "--shard-index", "$i",
        "--plies", "2", "--dists",
        "--out", "$run/gr_shard_$i.npz", "--quiet"
    )
    $procs += Start-Process -FilePath $py -ArgumentList $a -WindowStyle Hidden -PassThru `
        -RedirectStandardOutput "$root/$run/label_$i.log" -RedirectStandardError "$root/$run/label_$i.err"
}
Write-Output "etiketleme: $shards dilim, PID $($procs.Id -join ',')"
$procs | Wait-Process
Write-Output "etiketleme bitti $(Get-Date -Format o)"

$missing = 0
for ($i = 0; $i -lt $shards; $i++) {
    if (-not (Test-Path "$run/gr_shard_$i.npz")) { Write-Output "EKSIK dilim $i"; $missing++ }
}
if ($missing -gt 0) { Write-Output "DURDURULDU: $missing dilim yok"; exit 1 }

$shardArgs = @()
for ($i = 0; $i -lt $shards; $i++) { $shardArgs += @("--shard", "$run/gr_shard_$i.npz") }
& $py ml/gnubg_distill.py merge-policy @shardArgs --out "$run/gammon_race.npz" --json "$run/gammon_race_merge.json"
if ($LASTEXITCODE -ne 0) { Write-Output "DURDURULDU: birlestirme"; exit 1 }

& $py ml/gnubg_distill.py merge-policy --shard "ml/runs/f841/all_dagger2.npz" --shard "$run/gammon_race.npz" `
    --out "$run/all_dagger3.npz" --json "$run/all_dagger3_merge.json"
if ($LASTEXITCODE -ne 0) { Write-Output "DURDURULDU: korpus birlestirme"; exit 1 }

Write-Output "=== F8-43 asama A TAMAM $(Get-Date -Format o) ==="