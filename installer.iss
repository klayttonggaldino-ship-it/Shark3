; Inno Setup 6.3+  —  compile com: ISCC.exe installer.iss  (o build.bat faz isso se o Inno estiver instalado)
#define MyAppName "Shark3"
#define MyAppVersion "1.1.0"
#define MyAppPublisher "Shark3"

[Setup]
AppId={{15FF2474-59E1-4AF1-B18A-E513610002D1}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={autopf}\{#MyAppName}
DefaultGroupName={#MyAppName}
OutputDir=installer
OutputBaseFilename={#MyAppName}_Setup_{#MyAppVersion}
SetupIconFile=assets\icon.ico
UninstallDisplayIcon={app}\{#MyAppName}.exe
Compression=lzma2
SolidCompression=yes
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
WizardStyle=modern

[Languages]
Name: "brazilianportuguese"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"

[Tasks]
Name: "desktopicon"; Description: "Criar atalho na área de trabalho"; GroupDescription: "Atalhos:"

[Files]
Source: "dist\{#MyAppName}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppName}.exe"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppName}.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppName}.exe"; Description: "Abrir {#MyAppName}"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
; Remove tudo do Shark3 na desinstalação, incluindo a pasta "data" com
; configurações, EQ, biblioteca, logs e cache. As músicas baixadas
; (~\Music\Shark3) NÃO são tocadas.
Type: filesandordirs; Name: "{app}"
; Fallback usado quando a pasta de instalação não permite escrita (ex.: Program Files).
Type: filesandordirs; Name: "{localappdata}\Shark3"
