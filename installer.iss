#define AppName "Organizare Media — Varianta 07.5"
#define AppVersion "7.5.0"
#define AppExe "OrganizareMedia-Varianta07.5-v7.5.0.exe"

[Setup]
AppId={{6C1E2B7A-5D84-4F3B-9A61-7E0F75B2C075}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher=Organizare Media
DefaultDirName={localappdata}\Programs\Organizare Media Varianta 07.5
DefaultGroupName=Organizare Media Varianta 07.5
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesInstallIn64BitMode=x64compatible
WizardStyle=modern
SetupIconFile=assets\app.ico
UninstallDisplayIcon={app}\{#AppExe}
OutputDir=dist
OutputBaseFilename=OrganizareMedia-Varianta07.5-v7.5.0-Setup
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
Source: "THIRD_PARTY_NOTICES.txt"; DestDir: "{app}"; Flags: ignoreversion
Source: "licenses\GPL-3.0.txt"; DestDir: "{app}\licenses"; Flags: ignoreversion

[Icons]
Name: "{autoprograms}\Organizare Media Varianta 07.5"; Filename: "{app}\{#AppExe}"
Name: "{autodesktop}\Organizare Media Varianta 07.5"; Filename: "{app}\{#AppExe}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#AppExe}"; Description: "Pornește Organizare Media Varianta 07.5"; Flags: nowait postinstall skipifsilent
