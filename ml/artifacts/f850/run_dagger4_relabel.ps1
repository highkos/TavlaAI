# F8-50.21: DAgger tur 4 korpusunu aday maskesinden arindirir.
#
# ``label-policy`` yalnizca gnubg ``hint``'in gordugu hamleler icin equity
# dondurur; ``dagger4.npz``'de adaylarin %6,9'u ``nan``. v3 korpusu
# ``relabel.py`` ile (``eval_afterstates``, tum adaylar) etiketlendigi icin
# maskedCandidateRate = 0,0. P10 ile P8 arasindaki tek degisken **eklenen
# pozisyonlar** olsun diye tur 4 de ayni etiketleyiciyle yeniden etiketlenir.
$ErrorActionPreference = "Continue"
$root = "F:\Projects\VijualStudioski\TavlaAI_Project"
Set-Location $root
$env:PYTHONIOENCODING = "utf-8"
$env:PYTHONPATH = "$root\ml"
$py = "C:\Program Files\Python310\python.exe"
$run = "ml/runs/f850"
$shards = 12

Write-Output "=== F8-50.21 yeniden etiketleme basladi $(Get-Date -Format o) ==="
$procs = @()
for ($i = 0; $i -lt $shards; $i++) {
    $a = @(
        "ml/artifacts/f850/relabel.py",
        "--corpus", "$run/dagger4.npz",
        "--shards", $shards, "--shard-index", "$i",
        "--plies", "2",
        "--out", "$run/d4r_shard_$i.npz",
        "--json", "$run/d4r_shard_$i.json", "--quiet"
    )
    $procs += Start-Process -FilePath $py -ArgumentList $a -WindowStyle Hidden -PassThru `
        -RedirectStandardOutput "$root/$run/d4r_$i.log" -RedirectStandardError "$root/$run/d4r_$i.err"
}
Write-Output "yeniden etiketleme: $shards dilim, PID $($procs.Id -join ',')"
$procs | Wait-Process
Write-Output "bitti $(Get-Date -Format o)"

$missing = 0
for ($i = 0; $i -lt $shards; $i++) {
    if (-not (Test-Path "$run/d4r_shard_$i.npz")) { Write-Output "EKSIK dilim $i"; $missing++ }
}
if ($missing -gt 0) { Write-Output "DURDURULDU: $missing dilim yok"; exit 1 }

$shardArgs = @()
for ($i = 0; $i -lt $shards; $i++) { $shardArgs += @("--shard", "$run/d4r_shard_$i.npz") }
& $py ml/gnubg_distill.py merge-policy @shardArgs --out "$run/dagger4r.npz" --json "$run/dagger4r_merge.json"
if ($LASTEXITCODE -ne 0) { Write-Output "DURDURULDU: birlestirme"; exit 1 }

& $py ml/gnubg_distill.py merge-policy --shard "$run/all_dagger3c_v3.npz" --shard "$run/dagger4r.npz" `
    --out "$run/all_dagger4r.npz" --json "$run/all_dagger4r_merge.json"
if ($LASTEXITCODE -ne 0) { Write-Output "DURDURULDU: korpus birlestirme"; exit 1 }

Write-Output "=== F8-50.21 yeniden etiketleme TAMAM $(Get-Date -Format o) ==="