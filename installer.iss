; يُبنى بـ Inno Setup 6 بعد pyinstaller
[Setup]
AppId={{7B0E2C3A-5D5B-4E0B-9C1E-FAC3C0472801}
AppName=Face Control
AppVersion=8.0.0
DefaultDirName={autopf}\FaceControl
DefaultGroupName=Face Control
PrivilegesRequired=lowest
OutputBaseFilename=FaceControl-Setup
SetupIconFile=assets\icon.ico
UninstallDisplayIcon={app}\FaceControl.exe
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible

[Files]
Source: "dist\FaceControl\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion

[Tasks]
Name: "desktopicon"; Description: "إنشاء اختصار على سطح المكتب"

[Icons]
Name: "{group}\Face Control"; Filename: "{app}\FaceControl.exe"
Name: "{autodesktop}\Face Control"; Filename: "{app}\FaceControl.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\FaceControl.exe"; Description: "تشغيل Face Control"; Flags: nowait postinstall skipifsilent

[Registry]
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueName: "FaceControl"; Flags: uninsdeletevalue dontcreatekey
