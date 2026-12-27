; LibreGED NG x64, per-user. Compile only via build_windows.py.
#ifndef AppVersion
  #error "AppVersion required"
#endif
#ifndef BundleDir
  #error "BundleDir required"
#endif
#ifndef PackageOutput
  #error "PackageOutput required"
#endif
[Setup]
AppId={{827F4AD1-FA04-4D14-82E5-2316A0FEF2AA}
AppName=LibreGED NG
AppVersion={#AppVersion}
AppPublisher=LibreGED NG Project
DefaultDirName={localappdata}\Programs\LibreGED NG
DefaultGroupName=LibreGED NG
DisableProgramGroupPage=yes
DisableDirPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64os
ArchitecturesInstallIn64BitMode=x64os
MinVersion=10.0
WizardStyle=modern
SetupIconFile=libreged.ico
UninstallDisplayIcon={app}\LibreGED.exe
AppMutex=Local\LibreGED.NG.Running.v1
CloseApplications=no
RestartApplications=no
OutputDir={#PackageOutput}
OutputBaseFilename=LibreGED-NG-{#AppVersion}-windows-x64-setup
Compression=lzma2
SolidCompression=yes

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"
Name: "french"; MessagesFile: "compiler:Languages\French.isl"

[CustomMessages]
english.RecoveryName=LibreGED NG (Recovery)
french.RecoveryName=LibreGED NG (Récupération)
english.DesktopShortcut=Create a desktop shortcut
french.DesktopShortcut=Créer un raccourci sur le bureau
english.RunLibreGED=Open LibreGED NG
french.RunLibreGED=Ouvrir LibreGED NG

[Tasks]
Name: "desktopicon"; Description: "{cm:DesktopShortcut}"; Flags: unchecked

[Files]
Source: "{#BundleDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\LibreGED NG"; Filename: "{app}\LibreGED.exe"; WorkingDir: "{app}"
Name: "{group}\{cm:RecoveryName}"; Filename: "{app}\LibreGED.exe"; Parameters: "--recovery"; WorkingDir: "{app}"
Name: "{userdesktop}\LibreGED NG"; Filename: "{app}\LibreGED.exe"; WorkingDir: "{app}"; Tasks: desktopicon

[Run]
Filename: "{app}\LibreGED.exe"; Description: "{cm:RunLibreGED}"; Flags: postinstall nowait skipifsilent

; No UninstallDelete, document paths, user profile paths or forced shutdown.
