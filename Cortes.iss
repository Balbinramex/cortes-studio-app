[Setup]
AppId=Balbinramex.CortesStudio
AppName=Cortes Studio
AppVersion=0.9.10
DefaultDirName={localappdata}\Programs\Cortes Studio
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
SetupIconFile=pacote\Cortes-Studio.ico
UninstallDisplayIcon={app}\versao-0.9.10\Cortes-Studio.ico
OutputDir=dist
OutputBaseFilename=Cortes-Studio-Windows
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
DisableProgramGroupPage=yes
[Files]
Source: "pacote\*"; DestDir: "{app}\versao-0.9.10"; Flags: recursesubdirs createallsubdirs ignoreversion
[Icons]
Name: "{userprograms}\Cortes Studio"; Filename: "{app}\versao-0.9.10\Preparar.cmd"; IconFilename: "{app}\versao-0.9.10\Cortes-Studio.ico"; WorkingDir: "{app}\versao-0.9.10"
[Run]
Filename: "{app}\versao-0.9.10\Preparar.cmd"; Description: "Abrir Cortes Studio"; Flags: nowait postinstall skipifsilent shellexec
