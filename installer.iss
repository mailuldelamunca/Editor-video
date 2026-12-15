#define AppName "Organizare Media — Varianta 07.7"
#define AppVersion "7.7.0"
#define AppExe "OrganizareMedia-Varianta07.7-v7.7.0.exe"

[Setup]
AppId={{8D2F3C9B-6E95-4A5C-8B72-9F1A86C3D871}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher=Organizare Media
DefaultDirName={localappdata}\Programs\Organizare Media Varianta 07.7
DefaultGroupName=Organizare Media Varianta 07.7
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesInstallIn64BitMode=x64compatible
WizardStyle=modern
SetupIconFile=assets\app.ico
UninstallDisplayIcon={app}\{#AppExe}
OutputDir=dist
OutputBaseFilename=OrganizareMedia-Varianta07.7-v7.7.0-Setup
Compression=lzma2/ultra64
SolidCompression=yes
CloseApplications=yes
RestartApplications=no
Uninstallable=yes

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Creează o scurtătură pe desktop"; GroupDescription: "Scurtături:"; Flags: unchecked

[Files]
Source: "dist\{#AppExe}"; DestDir: "{app}"; Flags: ignoreversion
Source: "Descriere_Simpla_Program.txt"; DestDir: "{app}"; Flags: ignoreversion
Source: "THIRD_PARTY_NOTICES.txt"; DestDir: "{app}"; Flags: ignoreversion
Source: "licenses\GPL-3.0.txt"; DestDir: "{app}\licenses"; Flags: ignoreversion

[Icons]
Name: "{autoprograms}\Organizare Media Varianta 07.7"; Filename: "{app}\{#AppExe}"
Name: "{autodesktop}\Organizare Media Varianta 07.7"; Filename: "{app}\{#AppExe}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#AppExe}"; Description: "Pornește Organizare Media Varianta 07.7"; Flags: nowait postinstall skipifsilent
