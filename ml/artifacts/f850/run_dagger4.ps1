# F8-50.21: DAgger tur 4 -- P8'in kendi dagitimindan 20k pozisyon.
#
# F8-50.20 bulgusu: P8 referans korpusunda gnubg 1-ply'yi anlamli geciyor
# ama kendi self-play dagiliminda gnubg 0-ply'ye anlamli kaybediyor.
# Korpustaki self-play pozisyonlari F8-40/F8-41 modellerinden; P8'in
# dagilimi korpusta yok. Bu tur onu ekler.
$ErrorActionPreference = "Continue"
$root = "F:\Projects\VijualStudioski\TavlaAI_Project"
Set-Location $root
$env:PYTHONIOENCODING = "utf-8"
$env:PYTHONPATH = "$root\ml"
$py = "C:\Program Files\Python310\python.exe"
$run = "ml/runs/f850"
$shards = 12
$pos = "$run/dagger4_positions.json"

if (-not (Test-Path $pos)) { Write-Output "DURDURULDU: $pos yok"; exit 1 }

Write-Output "=== F8-50.21 etiketleme basladi $(Get-Date -Format o) ==="
$procs = @()
for ($i = 0; $i -lt $shards; $i++) {
    $a = @(
        "ml/gnubg_distill.py", "label-policy",
        "--positions-file", $pos,
        "--shards", $shards, "--shard-index", "$i",
        "--plies", "2", "--dists",
        "--out", "$run/d4_shard_$i.npz", "--quiet"
    )
    $procs += Start-Process -FilePath $py -ArgumentList $a -WindowStyle Hidden -PassThru `
        -RedirectStandardOutput "$root/$run/d4_label_$i.log" -RedirectStandardError "$root/$run/d4_label_$i.err"
}
Write-Output "etiketleme: $shards dilim, PID $($procs.Id -join ',')"
$procs | Wait-Process
Write-Output "etiketleme bitti $(Get-Date -Format o)"

$missing = 0
for ($i = 0; $i -lt $shards; $i++) {
    if (-not (Test-Path "$run/d4_shard_$i.npz")) { Write-Output "EKSIK dilim $i"; $missing++ }
}
if ($missing -gt 0) { Write-Output "DURDURULDU: $missing dilim yok"; exit 1 }

$shardArgs = @()
for ($i = 0; $i -lt $shards; $i++) { $shardArgs += @("--shard", "$run/d4_shard_$i.npz") }
& $py ml/gnubg_distill.py merge-policy @shardArgs --out "$run/dagger4.npz" --json "$run/dagger4_merge.json"
if ($LASTEXITCODE -ne 0) { Write-Output "DURDURULDU: birlestirme"; exit 1 }

& $py ml/gnubg_distill.py merge-policy --shard "$run/all_dagger3c_v3.npz" --shard "$run/dagger4.npz" `
    --out "$run/all_dagger4.npz" --json "$run/all_dagger4_merge.json"
if ($LASTEXITCODE -ne 0) { Write-Output "DURDURULDU: korpus birlestirme"; exit 1 }

Write-Output "=== F8-50.21 TAMAM $(Get-Date -Format o) ==="
