#define AppName "Organizare Media — Varianta 08"
#define AppVersion "8.9.0"
#define AppExe "OrganizareMedia-Varianta08-v8.9.0.exe"

[Setup]
AppId={{F5B8F56E-4C10-4924-9BB4-9A60711A951E}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher=Organizare Media
DefaultDirName={localappdata}\Programs\Organizare Media Varianta 08
DefaultGroupName=Organizare Media Varianta 08
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesInstallIn64BitMode=x64compatible
WizardStyle=modern
SetupIconFile=assets\app.ico
UninstallDisplayIcon={app}\{#AppExe}
OutputDir=dist
OutputBaseFilename=OrganizareMedia-Varianta08-v8.9.0-Setup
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
Source: "transcriere_whisper.py"; DestDir: "{app}"; Flags: ignoreversion
Source: "analiza_miscare.py"; DestDir: "{app}"; Flags: ignoreversion
Source: "analiza_referinte.py"; DestDir: "{app}"; Flags: ignoreversion
Source: "THIRD_PARTY_NOTICES.txt"; DestDir: "{app}"; Flags: ignoreversion
Source: "licenses\GPL-3.0.txt"; DestDir: "{app}\licenses"; Flags: ignoreversion

[Icons]
Name: "{autoprograms}\Organizare Media Varianta 08"; Filename: "{app}\{#AppExe}"
Name: "{autodesktop}\Organizare Media Varianta 08"; Filename: "{app}\{#AppExe}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#AppExe}"; Description: "Pornește Organizare Media Varianta 08"; Flags: nowait postinstall skipifsilent
