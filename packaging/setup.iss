[Setup]
AppId=StataPilot.seokjinwoo
AppName=StataPilot
AppVersion=0.3.0-beta.6
AppPublisher=seokjinwoo
AppPublisherURL=https://github.com/seokjinwoo/statapilot-preview
AppSupportURL=https://github.com/seokjinwoo/statapilot-preview/issues
VersionInfoVersion=0.3.0.6
VersionInfoProductName=StataPilot
VersionInfoProductVersion=0.3.0.6
VersionInfoTextVersion=0.3.0-beta.6
VersionInfoProductTextVersion=0.3.0-beta.6
DefaultDirName={localappdata}\Programs\StataPilot
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
DefaultGroupName=StataPilot
DisableProgramGroupPage=yes
DisableWelcomePage=no
WizardStyle=modern dynamic
InfoBeforeFile=..\DISCLAIMER.md
OutputDir=..\..\..\outputs
OutputBaseFilename=StataPilot-v0.3.0-beta.6-Setup-x64
Compression=lzma2/fast
SolidCompression=yes
Uninstallable=not IsTestInstall
SetupIconFile=StataPilot.ico
UninstallDisplayIcon={app}\StataPilot.exe
CloseApplications=no
[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"
Name: "korean"; MessagesFile: "compiler:Languages\Korean.isl"
[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; Flags: unchecked
[Files]
Source: "..\..\desktop\StataPilot.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\..\desktop\Microsoft.Web.WebView2.Core.dll"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\..\desktop\Microsoft.Web.WebView2.WinForms.dll"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\..\desktop\WebView2Loader.dll"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\..\desktop\WebView2-LICENSE.txt"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\..\desktop\WebView2-NOTICE.txt"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\*.py"; Excludes: "test_*.py"; DestDir: "{app}"; Flags: ignoreversion
Source: "launch.py"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\*.js"; Excludes: "test_*.js"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\index.html"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\style.css"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\*.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\LICENSE"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\katex.LICENSE"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\markdown-it.LICENSE"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\requirements.txt"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\..\runtime\cpython-3.11.18-windows-x86_64-none\*"; Excludes: "\Lib\site-packages\*,\Scripts\*,\include\*,\libs\*,\Lib\test\*,__pycache__\*,*.pyc"; DestDir: "{app}\runtime"; Flags: ignoreversion recursesubdirs
Source: "..\..\bundled-deps\*"; Excludes: "\bin\*,.lock,__pycache__\*,*.pyc,tests\*,testing\data\*"; DestDir: "{app}\runtime\Lib\site-packages"; Flags: ignoreversion recursesubdirs
[Icons]
Name: "{group}\StataPilot"; Filename: "{app}\StataPilot.exe"; WorkingDir: "{app}"; Check: not IsTestInstall
Name: "{userdesktop}\StataPilot"; Filename: "{app}\StataPilot.exe"; WorkingDir: "{app}"; Tasks: desktopicon; Check: not IsTestInstall
[Run]
Filename: "{app}\StataPilot.exe"; WorkingDir: "{app}"; Description: "{cm:LaunchProgram,StataPilot}"; Flags: nowait postinstall skipifsilent
[Code]
function IsTestInstall: Boolean;
begin
  Result := ExpandConstant('{param:CHECKBUILD|0}') = '1';
end;
