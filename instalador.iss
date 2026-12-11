#define ProductName "Shine Screen Recorder v2"
#define AppVersion "2.0.0"
#define AppExe "ShineScreenRecorder-v2.exe"

[Setup]
AppId={{5C927AD5-0EFB-4F7A-8DCE-B9FCFF5A294C}
AppName={#ProductName}
AppVersion={#AppVersion}
AppPublisher=Shine
VersionInfoVersion={#AppVersion}
VersionInfoDescription=Instalador do {#ProductName}
DefaultDirName={localappdata}\Programs\ShineScreenRecorder-v2
DefaultGroupName={#ProductName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
MinVersion=10.0.22000
SetupArchitecture=x64
ArchitecturesAllowed=x64os
ArchitecturesInstallIn64BitMode=x64os
UninstallDisplayIcon={app}\{#AppExe}
OutputDir=dist
OutputBaseFilename=ShineScreenRecorder-v2-Setup
Compression=lzma2/fast
SolidCompression=yes
WizardStyle=modern
CloseApplications=no
RestartApplications=no

[Languages]
Name: "brazilianportuguese"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"

[Tasks]
Name: "desktopicon"; Description: "Criar atalho na área de trabalho"; Flags: unchecked

[Files]
Source: "dist\{#AppExe}"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\{#ProductName}"; Filename: "{app}\{#AppExe}"; WorkingDir: "{app}"
Name: "{userdesktop}\{#ProductName}"; Filename: "{app}\{#AppExe}"; WorkingDir: "{app}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#AppExe}"; Description: "Abrir {#ProductName}"; Flags: postinstall nowait skipifsilent unchecked
