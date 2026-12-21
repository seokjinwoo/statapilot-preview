param([Parameter(Mandatory)][string]$OutputPath)
$ErrorActionPreference='Stop'
$out=(New-Item -ItemType Directory -Path $OutputPath -Force).FullName
$cache=Join-Path $out 'sdk.zip'
Invoke-WebRequest 'https://api.nuget.org/v3-flatcontainer/microsoft.web.webview2/1.0.3650.58/microsoft.web.webview2.1.0.3650.58.nupkg' -OutFile $cache
if ((Get-FileHash $cache).Hash -ne '911A472128C82AC8BAA0C486C23342CC9DD6E7DC50D754E676726642CA065C60') {throw 'WebView2 SDK checksum mismatch'}
Expand-Archive $cache "$out/sdk" -Force
Copy-Item "$out/sdk/lib/net462/Microsoft.Web.WebView2.Core.dll","$out/sdk/lib/net462/Microsoft.Web.WebView2.WinForms.dll","$out/sdk/build/native/x64/WebView2Loader.dll" $out
foreach ($n in 'LICENSE','NOTICE') {Copy-Item "$out/sdk/$n.txt" "$out/WebView2-$n.txt"}
& "$env:WINDIR/Microsoft.NET/Framework64/v4.0.30319/csc.exe" /nologo /codepage:65001 /target:winexe /reference:System.Web.Extensions.dll /platform:x64 /optimize+ "/win32icon:$PSScriptRoot\StataPilot.ico" "/win32manifest:$PSScriptRoot\desktop.manifest" "/out:$out/StataPilot.exe" "/reference:$out\Microsoft.Web.WebView2.Core.dll" "/reference:$out\Microsoft.Web.WebView2.WinForms.dll" "$PSScriptRoot\StataPilot.cs"
if ($LASTEXITCODE) { throw 'Desktop build failed' }
