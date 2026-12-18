#ifndef AppVersion
  #define AppVersion "0.2.0"
#endif
#define AppName "XLSX-PDF Reconciler Closed Beta"
#define AppExe "XLSXPDFReconciler.exe"

[Setup]
AppId={{A8B3D8D4-8E0A-4B65-9E36-8C1B9B1E4D27}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher=XLSX-PDF Reconciler
DefaultDirName={localappdata}\Programs\XLSX-PDF Reconciler
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir=dist\installer
OutputBaseFilename=XLSX-PDF-Reconciler-Closed-Beta-Setup-{#AppVersion}
Compression=lzma2/ultra64
SolidCompression=yes
WizardStyle=modern
SetupIconFile=packaging\windows\reconciler.ico
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
CloseApplications=yes
RestartApplications=no
AppMutex=Local\XLSXPDFReconcilerAppMutex-v1
UninstallDisplayName={#AppName}
Uninstallable=yes
SetupLogging=yes

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[CustomMessages]
english.LaunchProgram=Launch XLSX-PDF Reconciler

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Additional shortcuts:"

[Files]
Source: "dist\XLSXPDFReconciler\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\{#AppName}"; Filename: "{app}\{#AppExe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#AppExe}"; Description: "{cm:LaunchProgram}"; Flags: postinstall nowait skipifsilent
