#define AppName "Organizare Media — Varianta 07"
#define AppVersion "7.1.0"
#define AppExe "OrganizareMedia-Varianta07-v7.1.0.exe"

[Setup]
AppId={{413A6BF0-DCA4-442F-8D42-6318D6D0053F}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher=Organizare Media
DefaultDirName={localappdata}\Programs\Organizare Media Varianta 07
DefaultGroupName=Organizare Media Varianta 07
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesInstallIn64BitMode=x64compatible
WizardStyle=modern
SetupIconFile=assets\app.ico
UninstallDisplayIcon={app}\{#AppExe}
OutputDir=dist
OutputBaseFilename=OrganizareMedia-Varianta07-v7.1.0-Setup
Compression=lzma2/ultra64
SolidCompression=yes
CloseApplications=yes
RestartApplications=no
Uninstallable=yes

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Creează o scurtătură pe desktop"; GroupDescription: "Scurtături:"; Flags: unchecked

[InstallDelete]
Type: files; Name: "{app}\OrganizareMedia-Varianta07-v7.0.0.exe"
Type: files; Name: "{app}\OrganizareMedia-Varianta07-v7.0.1.exe"
Type: files; Name: "{app}\OrganizareMedia-Varianta07-v7.0.2.exe"

[Files]
Source: "dist\{#AppExe}"; DestDir: "{app}"; Flags: ignoreversion
Source: "THIRD_PARTY_NOTICES.txt"; DestDir: "{app}"; Flags: ignoreversion
Source: "licenses\GPL-3.0.txt"; DestDir: "{app}\licenses"; Flags: ignoreversion

[Icons]
Name: "{autoprograms}\Organizare Media Varianta 07"; Filename: "{app}\{#AppExe}"
Name: "{autodesktop}\Organizare Media Varianta 07"; Filename: "{app}\{#AppExe}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#AppExe}"; Description: "Pornește Organizare Media Varianta 07"; Flags: nowait postinstall skipifsilent
