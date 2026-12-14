#define ProductName "Shine Screen Recorder v2"
#define AppVersion "2.0.1"
#define AppExe "ShineScreenRecorder-v2.exe"

[Setup]
#ifdef InstallerTest
AppId={{72A939F1-582D-42BA-9456-917D409A5AE2}
#else
AppId={{5C927AD5-0EFB-4F7A-8DCE-B9FCFF5A294C}
#endif
AppName={#ProductName}
AppVersion={#AppVersion}
AppPublisher=Shine
SetupIconFile=assets\shine-recorder.ico
VersionInfoVersion={#AppVersion}
VersionInfoDescription=Instalador do {#ProductName}
DefaultDirName={localappdata}\Programs\ShineScreenRecorder-v2
#ifdef InstallerTest
DefaultGroupName={#ProductName} - teste
#else
DefaultGroupName={#ProductName}
#endif
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
MinVersion=10.0.22000
SetupArchitecture=x64
ArchitecturesAllowed=x64os
ArchitecturesInstallIn64BitMode=x64os
UninstallDisplayIcon={app}\{#AppExe}
OutputDir=dist
#ifdef InstallerTest
OutputBaseFilename=ShineScreenRecorder-v2-Setup-teste
#else
#ifdef ExternalFfmpeg
OutputBaseFilename=ShineScreenRecorder-v2-Setup-FFmpeg-externo
#else
OutputBaseFilename=ShineScreenRecorder-v2-Setup
#endif
#endif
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
#ifdef ExternalFfmpeg
Source: "build\release-payload\ShineScreenRecorder-v2\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs; Excludes: "ffmpeg.exe,Qt6VirtualKeyboard.dll,qtvirtualkeyboardplugin.dll,qtvirtualkeyboard_*.qm,Qt6Pdf.dll,qpdf.dll"
Source: "build\release-notices\*"; DestDir: "{app}\Licencas"; Flags: ignoreversion
#else
Source: "dist\{#AppExe}"; DestDir: "{app}"; Flags: ignoreversion
#endif

[Icons]
Name: "{group}\{#ProductName}"; Filename: "{app}\{#AppExe}"; WorkingDir: "{app}"
Name: "{userdesktop}\{#ProductName}"; Filename: "{app}\{#AppExe}"; WorkingDir: "{app}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#AppExe}"; Description: "Abrir {#ProductName}"; Flags: postinstall nowait skipifsilent unchecked
