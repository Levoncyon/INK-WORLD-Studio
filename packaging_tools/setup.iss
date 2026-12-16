[Setup]
AppId={{F765AC55-4D5C-48F1-A6A2-814F74C82F50}
AppName=INK WORLD Studio
AppVersion=1.0
VersionInfoVersion=1.0.0.0
VersionInfoProductName=INK WORLD Studio
DefaultDirName={localappdata}\Programs\INK WORLD Studio
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
DisableProgramGroupPage=yes
DisableWelcomePage=no
OutputDir=..\release
OutputBaseFilename=INK-WORLD-Studio-1.0-Windows-x64-Setup
SetupIconFile=..\assets\studio.ico
UninstallDisplayIcon={app}\INK WORLD Studio.exe
Compression=lzma2/fast
SolidCompression=yes
WizardStyle=modern

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; Flags: unchecked

[Files]
Source: "..\dist\INK WORLD Studio\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{userprograms}\INK WORLD Studio"; Filename: "{app}\INK WORLD Studio.exe"
Name: "{userdesktop}\INK WORLD Studio"; Filename: "{app}\INK WORLD Studio.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\INK WORLD Studio.exe"; Description: "{cm:LaunchProgram,INK WORLD Studio}"; Flags: nowait postinstall skipifsilent
