; Inno Setup script for the si-toolkit desktop installer (Windows).
;
; Produces a single Setup.exe that installs the frozen PyInstaller bundle
; (dist/si-toolkit/ -- no Python required on the target machine) into
; Program Files, with Start-menu and optional desktop shortcuts.
;
; Build (from the repository root):
;     python -m PyInstaller packaging/si_toolkit_desktop.spec
;     "C:\Program Files\Inno Setup 7\ISCC.exe" packaging/setup.iss
;
; The output lands in dist/ next to the wheel, so one directory holds every
; release artefact.

#define MyAppName "si-toolkit"
#define MyAppNameLong "Smoothed SI model"
#define MyAppVersion "1.0.0"
#define MyAppPublisher "Junwei Zhou"
#define MyAppExeName "si-toolkit.exe"

; Repository root = parent of the directory holding this script.
#define RepoRoot "..\"
; PyInstaller output (one-file bundle directory).
#define BundleDir RepoRoot + "dist\si-toolkit\"
; Where the finished installer is written.
#define OutDir RepoRoot + "dist\"

[Setup]
AppId={{7A2E5C4D-9B1F-4E3A-8D6C-2F1A5B8E7C93}
AppName={#MyAppNameLong}
AppVersion={#MyAppVersion}
VersionInfoVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={autopf}\{#MyAppName}
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
DisableDirPage=auto
OutputDir={#OutDir}
OutputBaseFilename=si-toolkit-{#MyAppVersion}-setup
SetupIconFile={#RepoRoot}packaging\si_toolkit.ico
UninstallDisplayIcon={app}\{#MyAppExeName}
UninstallDisplayName={#MyAppName} {#MyAppVersion}
Compression=lzma2/ultra64
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
; The bundle already contains its own Python runtime; ~200 MB installed.
PrivilegesRequired=admin
LicenseFile={#RepoRoot}LICENSE

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
; Recursively copy the whole frozen bundle (exe + _internal data and web
; assets). createallsubdirs + recursesubdirs keep the internal layout.
Source: "{#BundleDir}*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; WorkingDir: "{app}"
Name: "{group}\{cm:UninstallProgram,{#MyAppName}}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; WorkingDir: "{app}"; Tasks: desktopicon

[Run]
; Offer to start the app right after installation.
Filename: "{app}\{#MyAppExeName}"; Description: "{cm:LaunchProgram,{#MyAppName}}"; Flags: nowait postinstall skipifsilent
