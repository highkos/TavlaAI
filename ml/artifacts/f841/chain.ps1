# F8-41 zincir: asama A bitince asama B'yi baslat.
# Asama A coktu ise all_dagger2.npz yoktur; o zaman durur.
$root = "F:\Projects\VijualStudioski\TavlaAI_Project"
Set-Location $root
$run = "ml/runs/f841"

Write-Output "zincir: asama A bekleniyor $(Get-Date -Format o)"
while (Get-Process -Id 27120 -ErrorAction SilentlyContinue) { Start-Sleep -Seconds 30 }
Write-Output "zincir: asama A bitti $(Get-Date -Format o)"

if (-not (Test-Path "$run/all_dagger2.npz")) {
    Write-Output "zincir: DURDURULDU -- all_dagger2.npz yok"
    exit 1
}
$size = (Get-Item "$run/all_dagger2.npz").Length
Write-Output "zincir: all_dagger2.npz $size bayt"

& powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$root\ml\runs\f841\run_f841b.ps1"
Write-Output "zincir: asama B cikti kodu $LASTEXITCODE $(Get-Date -Format o)"