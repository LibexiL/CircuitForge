; Inno Setup script for CircuitForge. Built by .github/workflows/build.yml:
;   ISCC /DMyAppVersion=0.1.0 installer\circuitforge.iss
; Installs per user (no admin prompt) to %LOCALAPPDATA%\Programs\CircuitForge.

#ifndef MyAppVersion
  #define MyAppVersion "0.0.0"
#endif

[Setup]
AppId={{8E3C2A51-7D4B-4C2E-9A61-2F5C0B8D41C7}
AppName=CircuitForge
AppVersion={#MyAppVersion}
AppVerName=CircuitForge {#MyAppVersion}
AppPublisher=Bex (LibexiL)
AppPublisherURL=https://github.com/LibexiL/CircuitForge
AppSupportURL=https://github.com/LibexiL/CircuitForge/issues
AppUpdatesURL=https://github.com/LibexiL/CircuitForge/releases
UninstallDisplayName=CircuitForge
UninstallDisplayIcon={app}\CircuitForge.exe
DefaultDirName={autopf}\CircuitForge
DisableProgramGroupPage=yes
DisableDirPage=auto
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
ArchitecturesAllowed=x64
ArchitecturesInstallIn64BitMode=x64
OutputDir=..\dist
OutputBaseFilename=CircuitForge-Setup-v{#MyAppVersion}
SetupIconFile=..\assets\circuitforge.ico
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
ChangesAssociations=yes
CloseApplications=yes
RestartApplications=no

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
Source: "..\dist\CircuitForge\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\CircuitForge"; Filename: "{app}\CircuitForge.exe"
Name: "{autodesktop}\CircuitForge"; Filename: "{app}\CircuitForge.exe"; Tasks: desktopicon

[Registry]
; Open .cfb build files with CircuitForge
Root: HKA; Subkey: "Software\Classes\.cfb\OpenWithProgids"; ValueType: string; ValueName: "CircuitForge.Build"; ValueData: ""; Flags: uninsdeletevalue
Root: HKA; Subkey: "Software\Classes\.cfb"; ValueType: string; ValueName: ""; ValueData: "CircuitForge.Build"; Flags: uninsdeletevalue
Root: HKA; Subkey: "Software\Classes\CircuitForge.Build"; ValueType: string; ValueName: ""; ValueData: "CircuitForge build"; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\CircuitForge.Build\DefaultIcon"; ValueType: string; ValueName: ""; ValueData: "{app}\CircuitForge.exe,0"
Root: HKA; Subkey: "Software\Classes\CircuitForge.Build\shell\open\command"; ValueType: string; ValueName: ""; ValueData: """{app}\CircuitForge.exe"" ""%1"""

[Run]
Filename: "{app}\CircuitForge.exe"; Description: "{cm:LaunchProgram,CircuitForge}"; Flags: nowait postinstall skipifsilent
