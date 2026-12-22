$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $true
Set-Location (Split-Path $PSScriptRoot -Parent)
if (git status --porcelain) {throw 'Use a clean checkout'}
$work = Join-Path ([IO.Path]::GetTempPath()) ("statapilot-" + [guid]::NewGuid())
New-Item -ItemType Directory -Path $work | Out-Null
git archive -o "$work\source.zip" HEAD
Expand-Archive "$work\source.zip" "$work\source"
$env:UV_PYTHON_INSTALL_DIR = "$work\runtime"
python -m pip install --only-binary=:all: --no-deps --target "$work\build-tools" uv==0.14.0
$uv = (Get-ChildItem "$work\build-tools" -Filter uv.exe -File -Recurse | Select-Object -First 1).FullName
& $uv python install 3.11.18 --no-bin
$rt = "$work\runtime\cpython-3.11.18-windows-x86_64-none"
& $uv pip install --python "$rt\python.exe" --target "$work\bundled-deps" --only-binary :all: --no-deps -r "$work\source\requirements.txt"
& "$work\source\packaging\desktop.ps1" -OutputPath "$work\desktop"
$installer = "$work\inno.exe"
Invoke-WebRequest -Uri 'https://github.com/jrsoftware/issrc/releases/download/is-7_1_1/innosetup-7.1.1-x64.exe' -OutFile $installer
if ((Get-FileHash $installer).Hash -ne '8A5A6711C3766A6E5FB74F280BA0E3551E719CE94538D901FDBD1F8F9920B3F0') {throw 'Inno Setup checksum mismatch'}
$p = Start-Process -FilePath $installer -WindowStyle Hidden -ArgumentList @('/VERYSILENT','/SP-','/CURRENTUSER','/SUPPRESSMSGBOXES','/NORESTART','/NOICONS',('/DIR="' + $work + '\inno"')) -Wait -PassThru
if ($p.ExitCode) {throw 'Compiler setup failed'}
$out = (New-Item -ItemType Directory -Path ./dist).FullName
& "$work\inno\ISCC.exe" /Q "/O$out" "$work\source\packaging\setup.iss"
$files = @(Get-ChildItem $out -Filter '*.exe')
if ($files.Count -ne 1 -or $files[0].VersionInfo.ProductName.Trim() -cne 'StataPilot' -or $files[0].VersionInfo.ProductVersion.Trim() -cne '0.3.0-beta.6' -or $files[0].VersionInfo.FileVersion.Trim() -cne '0.3.0-beta.6') {throw 'Unexpected output'}
$files[0].VersionInfo | Format-List ProductName, ProductVersion, FileVersion
Get-FileHash $files[0].FullName | Format-List

