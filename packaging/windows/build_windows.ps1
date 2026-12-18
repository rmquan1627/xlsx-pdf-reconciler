param(
    [string]$TesseractRoot = "",
    [switch]$SkipTesseractDownload
)
$ErrorActionPreference = "Stop"
$ProjectRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
Set-Location $ProjectRoot

if ($env:OS -ne "Windows_NT") {
    throw "Closed Beta 0.2.0 chỉ được build trên Windows x64. Không build từ Linux/macOS."
}
$osArchitecture = [System.Runtime.InteropServices.RuntimeInformation]::OSArchitecture.ToString()
if ($osArchitecture -ne "X64") {
    throw "Closed Beta 0.2.0 chỉ hỗ trợ Windows x64. Phát hiện OS architecture: $osArchitecture"
}

function Write-Step([string]$Message) {
    Write-Host "`n=== $Message ===" -ForegroundColor Cyan
}

$python = Get-Command python -ErrorAction SilentlyContinue
if (-not $python) { throw "Build máy phát hành cần Python 3.12 x64. End-user sẽ không cần Python." }
$buildInfo = & python -c "import platform, struct, sys; print(f'{sys.version_info.major}.{sys.version_info.minor}|{struct.calcsize(chr(80))*8}|{platform.machine()}')"
if ($LASTEXITCODE -ne 0) { throw "Không chạy được Python dùng để build." }
$buildParts = $buildInfo -split "\|"
$version = $buildParts[0]
$bits = $buildParts[1]
if ($version -ne "3.12" -or $bits -ne "64" -or $buildParts[2] -notin @("AMD64", "x86_64")) {
    throw "Build Closed Beta yêu cầu Python 3.12 x64. Phát hiện Python $version ($bits-bit, $($buildParts[2]))."
}

if (-not $SkipTesseractDownload) {
    Write-Step "Download and verify the official Tesseract Windows build"
    $installer = Join-Path $env:TEMP "tesseract-ocr-w64-setup-5.5.3.20260724.exe"
    $url = "https://github.com/tesseract-ocr/tesseract/releases/download/5.5.3/tesseract-ocr-w64-setup-5.5.3.20260724.exe"
    Invoke-WebRequest -Uri $url -OutFile $installer
    $expected = "BEE9E3434BD94FD65387D9BE28CD467A41F61B1275383B55B0F59A1331270AE4"
    $actual = (Get-FileHash -Algorithm SHA256 $installer).Hash
    if ($actual -ne $expected) { throw "SHA256 Tesseract không hợp lệ. Không tiếp tục build." }
    Start-Process -FilePath $installer -ArgumentList "/S" -Wait
    if (-not $TesseractRoot) { $TesseractRoot = Join-Path $env:ProgramFiles "Tesseract-OCR" }
}

if (-not $TesseractRoot -or -not (Test-Path (Join-Path $TesseractRoot "tesseract.exe"))) {
    throw "Không tìm thấy tesseract.exe. Truyền -TesseractRoot tới thư mục chứa tesseract.exe."
}
$vendor = Join-Path $ProjectRoot "vendor\tesseract"
if (Test-Path $vendor) { Remove-Item $vendor -Recurse -Force }
New-Item -ItemType Directory -Path $vendor -Force | Out-Null
Copy-Item (Join-Path $TesseractRoot "*") $vendor -Recurse -Force
$tessdata = Join-Path $vendor "tessdata"
New-Item -ItemType Directory -Path $tessdata -Force | Out-Null
foreach ($lang in @("vie", "eng", "osd")) {
    $model = Join-Path $tessdata "$lang.traineddata"
    if (-not (Test-Path $model)) {
        $modelUrl = "https://raw.githubusercontent.com/tesseract-ocr/tessdata_fast/main/$lang.traineddata"
        Invoke-WebRequest -Uri $modelUrl -OutFile $model
    }
    if (-not (Test-Path $model) -or (Get-Item $model).Length -lt 100000) {
        throw "Language model $lang.traineddata missing or invalid."
    }
}
Invoke-WebRequest -Uri "https://raw.githubusercontent.com/tesseract-ocr/tesseract/5.5.3/LICENSE" -OutFile (Join-Path $vendor "LICENSE-TESSERACT.txt")
Invoke-WebRequest -Uri "https://raw.githubusercontent.com/tesseract-ocr/tessdata_fast/main/LICENSE" -OutFile (Join-Path $vendor "LICENSE-TESSDATA.txt")

Write-Step "Prepare the offline administrative crosswalk"
$crosswalkDir = Join-Path $ProjectRoot "data\admin_crosswalk"
New-Item -ItemType Directory -Path $crosswalkDir -Force | Out-Null
$crosswalkPath = Join-Path $crosswalkDir "xa-cu-moi.csv"
$crosswalkUrl = "https://raw.githubusercontent.com/HuyChuong/vietnam-administrative-units/main/data/xa-cu-moi.csv"
Invoke-WebRequest -Uri $crosswalkUrl -OutFile $crosswalkPath
if ((Get-Item $crosswalkPath).Length -gt 16MB -or (Get-Item $crosswalkPath).Length -lt 100KB) {
    throw "Administrative crosswalk size is outside the expected range."
}

Write-Step "Prepare build environment"
if (Test-Path ".build-venv") { Remove-Item ".build-venv" -Recurse -Force }
& python -m venv .build-venv
if ($LASTEXITCODE -ne 0) { throw "Không tạo được build venv." }
$buildPython = Join-Path $ProjectRoot ".build-venv\Scripts\python.exe"
& $buildPython -m pip install --upgrade pip
if ($LASTEXITCODE -ne 0) { throw "Không nâng cấp được pip." }
& $buildPython -m pip install -r packaging\windows\requirements-build.txt
if ($LASTEXITCODE -ne 0) { throw "Không cài được dependency build." }
& $buildPython -c "from src.admin_address import AdminAddressResolver; r=AdminAddressResolver.from_csv_path(r'data/admin_crosswalk/xa-cu-moi.csv'); print(f'Crosswalk validated: {len(r.crosswalk_rows)} rows')"
if ($LASTEXITCODE -ne 0) { throw "Administrative crosswalk validation failed." }

Write-Step "Build the one-folder Windows application"
& $buildPython -m PyInstaller --noconfirm --clean packaging\windows\XLSXPDFReconciler.spec
if ($LASTEXITCODE -ne 0) { throw "PyInstaller build failed." }
$bundleDir = Join-Path $ProjectRoot "dist\XLSXPDFReconciler"
Copy-Item "packaging\windows\THIRD_PARTY_NOTICES.txt" (Join-Path $bundleDir "THIRD-PARTY-NOTICES.txt") -Force
$licenseTool = Join-Path $ProjectRoot ".build-venv\Scripts\pip-licenses.exe"
& $licenseTool --format=markdown --output-file (Join-Path $bundleDir "THIRD-PARTY-LICENSES.md")
if ($LASTEXITCODE -ne 0) { throw "Could not generate Python third-party license report." }

Write-Step "Compile the single-file installer"
$isccCandidates = @(
    (Join-Path ${env:ProgramFiles(x86)} "Inno Setup 6\ISCC.exe"),
    (Join-Path $env:ProgramFiles "Inno Setup 6\ISCC.exe")
)
$iscc = $isccCandidates | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $iscc) { throw "Thiếu Inno Setup 6. Cài Inno Setup 6 trên máy build rồi chạy lại." }
$versionText = (Get-Content VERSION -Raw).Trim()
& $iscc "/DAppVersion=$versionText" "packaging\windows\installer.iss"
if ($LASTEXITCODE -ne 0) { throw "Inno Setup compile failed." }

Write-Step "Build completed"
Write-Host "Installer: $ProjectRoot\dist\installer\XLSX-PDF-Reconciler-Closed-Beta-Setup-$versionText.exe" -ForegroundColor Green
