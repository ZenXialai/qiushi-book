; 求是精排 · Windows 安装器（Inno Setup 6）
; 由 packaging/build_windows.py 在组装好 dist\qiushi-reader 后调用。
#define MyAppName "求是精排"
#ifndef MyAppVersion
  #define MyAppVersion "0.3.0"
#endif
#define MyAppPublisher "求是精排 contributors"
#define MyAppExeName "qiushi.exe"
#ifndef StageDir
  #define StageDir "..\..\dist\qiushi-reader"
#endif

[Setup]
AppId={{D49671E0-A54A-4575-B2BC-BDA8F42FA6C2}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppVerName={#MyAppName} {#MyAppVersion}
AppPublisher={#MyAppPublisher}
VersionInfoVersion={#MyAppVersion}.0
VersionInfoProductVersion={#MyAppVersion}
VersionInfoCompany={#MyAppPublisher}
VersionInfoDescription=求是精排安装程序
DefaultDirName={localappdata}\Programs\QiushiReader
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
; 全程当前用户安装，不需要管理员，也不弹 UAC。
PrivilegesRequired=lowest
OutputDir=..\..\dist\release
OutputBaseFilename=QiushiReader-Setup-{#MyAppVersion}
SetupIconFile=..\assets\qiushi.ico
UninstallDisplayIcon={app}\{#MyAppExeName}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
LicenseFile=..\..\LICENSE
InfoBeforeFile=..\README-USER.txt
CloseApplications=yes
RestartApplications=no
SetupLogging=yes

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
Source: "{#StageDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; WorkingDir: "{app}"; IconFilename: "{app}\{#MyAppExeName}"; Comment: "求是精排 · 离线排书"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; WorkingDir: "{app}"; IconFilename: "{app}\{#MyAppExeName}"; Tasks: desktopicon; Comment: "求是精排 · 离线排书"

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "{cm:LaunchProgram,{#MyAppName}}"; WorkingDir: "{app}"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
Type: filesandordirs; Name: "{app}"
Type: filesandordirs; Name: "{localappdata}\qiushi-reader"
