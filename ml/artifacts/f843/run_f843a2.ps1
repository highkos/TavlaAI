# F8-43 asama A2: cift-zar pozisyonlarini yeniden etiketle.
#
# Asama A'da 4000 pozisyonun 3339'u etiketlendi; atlanan 661 tam olarak
# cift-zar pozisyonlariydi (gen_gammon_race.py zari iki elemanli yaziyordu,
# legal_after_states cift zarda dort bekler). afterstate_case artik cift
# zari dort adima aciyor.
$ErrorActionPreference = "Continue"
$root = "F:\Projects\VijualStudioski\TavlaAI_Project"
Set-Location $root
$env:PYTHONIOENCODING = "utf-8"
$env:PYTHONPATH = "$root\ml"
$py = "C:\Program Files\Python310\python.exe"
$run = "ml/runs/f843"
$pos = "$run/gammon_race_positions_dbl.json"
$shards = 4

Write-Output "=== F8-43 asama A2 basladi $(Get-Date -Format o) ==="

$pids = @()
for ($i = 0; $i -lt $shards; $i++) {
    $out = "$run/dbl_shard_$i.npz"
    $log = "$run/dbl_$i.log"
    $err = "$run/dbl_$i.err"
    $p = Start-Process -FilePath $py -WindowStyle Hidden -PassThru `
        -RedirectStandardOutput "$root/$log" -RedirectStandardError "$root/$err" `
        -ArgumentList @("ml/gnubg_distill.py", "label-policy",
            "--positions-file", $pos, "--out", $out,
            "--plies", "2", "--dists", "--quiet",
            "--shard-index", "$i", "--shards", "$shards")
    $pids += $p.Id
}
Write-Output "etiketleme: $shards dilim, PID $($pids -join ',')"
foreach ($id in $pids) { Wait-Process -Id $id -ErrorAction SilentlyContinue }
Write-Output "etiketleme bitti $(Get-Date -Format o)"

$shardArgs = @()
for ($i = 0; $i -lt $shards; $i++) { $shardArgs += @("--shard", "$run/dbl_shard_$i.npz") }
& $py ml/gnubg_distill.py merge-policy @shardArgs --out "$run/gammon_race_dbl.npz" --json "$run/gammon_race_dbl_merge.json" --quiet
if ($LASTEXITCODE -ne 0) { Write-Output "DURDURULDU: birlestirme"; exit 1 }

& $py ml/gnubg_distill.py merge-policy --shard "$run/gammon_race.npz" --shard "$run/gammon_race_dbl.npz" --out "$run/gammon_race2.npz" --json "$run/gammon_race2_merge.json" --quiet
if ($LASTEXITCODE -ne 0) { Write-Output "DURDURULDU: birlestirme 2"; exit 1 }

& $py ml/gnubg_distill.py merge-policy --shard "ml/runs/f841/all_dagger2.npz" --shard "$run/gammon_race2.npz" --out "$run/all_dagger3b.npz" --json "$run/all_dagger3b_merge.json" --quiet
if ($LASTEXITCODE -ne 0) { Write-Output "DURDURULDU: birlestirme 3"; exit 1 }

Write-Output "=== F8-43 asama A2 TAMAM $(Get-Date -Format o) ==="