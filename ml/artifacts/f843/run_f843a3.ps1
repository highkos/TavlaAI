# F8-43 asama A3: yakin bant (rakip 80-175 pip) pozisyonlarini etiketle.
$ErrorActionPreference = "Continue"
$root = "F:\Projects\VijualStudioski\TavlaAI_Project"
Set-Location $root
$env:PYTHONIOENCODING = "utf-8"
$env:PYTHONPATH = "$root\ml"
$py = "C:\Program Files\Python310\python.exe"
$run = "ml/runs/f843"
$pos = "$run/gammon_race_near.json"
$shards = 6

Write-Output "=== F8-43 asama A3 basladi $(Get-Date -Format o) ==="
$pids = @()
for ($i = 0; $i -lt $shards; $i++) {
    $p = Start-Process -FilePath $py -WindowStyle Hidden -PassThru `
        -RedirectStandardOutput "$root/$run/near_$i.log" -RedirectStandardError "$root/$run/near_$i.err" `
        -ArgumentList @("ml/gnubg_distill.py", "label-policy",
            "--positions-file", $pos, "--out", "$run/near_shard_$i.npz",
            "--plies", "2", "--dists", "--quiet",
            "--shard-index", "$i", "--shards", "$shards")
    $pids += $p.Id
}
Write-Output "etiketleme: $shards dilim, PID $($pids -join ',')"
foreach ($id in $pids) { Wait-Process -Id $id -ErrorAction SilentlyContinue }
Write-Output "etiketleme bitti $(Get-Date -Format o)"

$shardArgs = @()
for ($i = 0; $i -lt $shards; $i++) { $shardArgs += @("--shard", "$run/near_shard_$i.npz") }
& $py ml/gnubg_distill.py merge-policy @shardArgs --out "$run/gammon_race_near.npz" --json "$run/gammon_race_near_merge.json" --quiet
if ($LASTEXITCODE -ne 0) { Write-Output "DURDURULDU: birlestirme"; exit 1 }

& $py ml/gnubg_distill.py merge-policy --shard "$run/gammon_race2.npz" --shard "$run/gammon_race_near.npz" --out "$run/gammon_race3.npz" --json "$run/gammon_race3_merge.json" --quiet
if ($LASTEXITCODE -ne 0) { Write-Output "DURDURULDU: birlestirme 2"; exit 1 }

& $py ml/gnubg_distill.py merge-policy --shard "ml/runs/f841/all_dagger2.npz" --shard "$run/gammon_race3.npz" --out "$run/all_dagger3c.npz" --json "$run/all_dagger3c_merge.json" --quiet
if ($LASTEXITCODE -ne 0) { Write-Output "DURDURULDU: birlestirme 3"; exit 1 }

Write-Output "=== F8-43 asama A3 TAMAM $(Get-Date -Format o) ==="