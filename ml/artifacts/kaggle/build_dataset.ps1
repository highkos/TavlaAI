# F8-50.42 -- Kaggle veri seti paketi (yerel).
#
# Kaggle kerneline depo kodu ve egitim korpusu tek bir ozel veri seti
# olarak gonderilir. Internet kapali oldugu icin `git clone` yapilamaz;
# bu yuzden kod da veri setinin icindedir.
#
# Kullanim:
#   powershell -NoProfile -ExecutionPolicy Bypass -File ml\artifacts\kaggle\build_dataset.ps1 `
#       -User KAGGLECI_KULLANICI_ADI -Data ml\runs\f850\all_dagger7.npz
#
# Sonra (bir kez):
#   kaggle datasets create -p ml\runs\kaggle\dataset
# Veri seti zaten varsa yeni surum:
#   kaggle datasets version -p ml\runs\kaggle\dataset -m "all_dagger7"
param(
	[Parameter(Mandatory = $true)][string]$User,
	[string]$Slug = "tavlaai-code",
	[string]$Data = "ml/runs/f850/all_dagger7.npz",
	[string]$Wheels = "ml/runs/kaggle/wheels",
	[string]$Out = "ml/runs/kaggle/dataset"
)
$ErrorActionPreference = "Continue"
$root = (Resolve-Path (Join-Path $PSScriptRoot "..\..\..")).Path
Set-Location $root

if (-not (Test-Path $Data)) { Write-Output "DURDURULDU: $Data yok"; exit 1 }

if (Test-Path $Out) { Remove-Item -Recurse -Force $Out }
New-Item -ItemType Directory -Force -Path "$Out/ml", "$Out/tools", "$Out/data" | Out-Null

# 1) ml/ altindaki tum .py dosyalari (runs, tests, onbellek haric)
$copied = 0
Get-ChildItem ml -Recurse -File -Filter *.py |
	Where-Object { $_.FullName -notmatch '\\runs\\|\\tests\\|\\__pycache__\\|\\\.pytest_cache\\' } |
	ForEach-Object {
		$rel = $_.FullName.Substring((Join-Path $root "ml").Length).TrimStart('\')
		$dest = Join-Path "$Out/ml" $rel
		New-Item -ItemType Directory -Force -Path (Split-Path $dest) | Out-Null
		Copy-Item $_.FullName $dest -Force
		$copied++
	}

# 2) tools/reference_gen.py -- race_corpus.py bunu ice aktarir
if (Test-Path "tools/reference_gen.py") {
	Copy-Item "tools/reference_gen.py" "$Out/tools/reference_gen.py" -Force
} else {
	Write-Output "UYARI: tools/reference_gen.py yok"
}

# 3) egitim korpusu
$dataName = Split-Path $Data -Leaf
Copy-Item $Data "$Out/data/$dataName" -Force

# 3b) cevrimdisi tekerlekler (Kaggle imajinda onnxruntime yok)
$wheelCount = 0
if (Test-Path $Wheels) {
	New-Item -ItemType Directory -Force -Path "$Out/wheels" | Out-Null
	Get-ChildItem $Wheels -File -Filter *.whl | ForEach-Object {
		Copy-Item $_.FullName "$Out/wheels/$($_.Name)" -Force
		$wheelCount++
	}
}
if ($wheelCount -eq 0) { Write-Output "UYARI: tekerlek yok ($Wheels) -- onnxruntime kurulamaz" }

# 4) veri seti ust verisi
$meta = [ordered]@{
	title    = "TavlaAI code"
	id       = "$User/$Slug"
	licenses = @(@{ name = "CC0-1.0" })
}
$json = $meta | ConvertTo-Json -Depth 5
[IO.File]::WriteAllText((Join-Path $root "$Out/dataset-metadata.json"), $json, (New-Object System.Text.UTF8Encoding($false)))

$size = (Get-ChildItem $Out -Recurse -File | Measure-Object Length -Sum).Sum
Write-Output ("paket: {0} ({1:N1} MB, {2} py dosyasi, {3} tekerlek, veri {4})" -f $Out, ($size / 1MB), $copied, $wheelCount, $dataName)
Write-Output "sonraki adim: kaggle datasets create -p $Out"