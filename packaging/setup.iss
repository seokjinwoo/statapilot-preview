[Setup]
AppId=StataPilot.seokjinwoo
AppName=StataPilot
AppVersion=0.3.0-beta.3
AppPublisher=seokjinwoo
AppPublisherURL=https://github.com/seokjinwoo/statapilot-preview
AppSupportURL=https://github.com/seokjinwoo/statapilot-preview/issues
VersionInfoVersion=0.3.0.3
VersionInfoProductName=StataPilot
VersionInfoProductVersion=0.3.0.3
VersionInfoTextVersion=0.3.0-beta.3
VersionInfoProductTextVersion=0.3.0-beta.3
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
OutputBaseFilename=StataPilot-v0.3.0-beta.3-Setup-x64
Compression=lzma2/fast
SolidCompression=yes
Uninstallable=not IsTestInstall
UninstallDisplayIcon={app}\runtime\python.exe
CloseApplications=no
[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"
Name: "korean"; MessagesFile: "compiler:Languages\Korean.isl"
[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; Flags: unchecked
[Files]
Source: "..\*.py"; Excludes: "test_*.py"; DestDir: "{app}"; Flags: ignoreversion
Source: "launch.py"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\*.js"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\index.html"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\style.css"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\*.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\LICENSE"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\markdown-it.LICENSE"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\requirements.txt"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\..\runtime\cpython-3.11.18-windows-x86_64-none\*"; Excludes: "\Lib\site-packages\*,\Scripts\*,\include\*,\libs\*,\Lib\test\*,__pycache__\*,*.pyc"; DestDir: "{app}\runtime"; Flags: ignoreversion recursesubdirs
Source: "..\..\bundled-deps\*"; Excludes: "\bin\*,.lock,__pycache__\*,*.pyc,tests\*,testing\data\*"; DestDir: "{app}\runtime\Lib\site-packages"; Flags: ignoreversion recursesubdirs
[Icons]
Name: "{group}\StataPilot"; Filename: "{app}\runtime\python.exe"; Parameters: "-I -B -X utf8 ""{app}\launch.py"""; WorkingDir: "{app}"; Check: not IsTestInstall
Name: "{userdesktop}\StataPilot"; Filename: "{app}\runtime\python.exe"; Parameters: "-I -B -X utf8 ""{app}\launch.py"""; WorkingDir: "{app}"; Tasks: desktopicon; Check: not IsTestInstall
[Run]
Filename: "{app}\runtime\python.exe"; Parameters: "-I -B -X utf8 ""{app}\launch.py"""; WorkingDir: "{app}"; Description: "{cm:LaunchProgram,StataPilot}"; Flags: nowait postinstall skipifsilent
[Code]
function IsTestInstall: Boolean;
begin
  Result := ExpandConstant('{param:CHECKBUILD|0}') = '1';
end;
