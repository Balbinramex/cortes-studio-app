[Setup]
AppId=Balbinramex.CortesStudio
AppName=Cortes Studio
AppVersion=0.9.0
DefaultDirName={localappdata}\Programs\Cortes Studio
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
OutputDir=dist
OutputBaseFilename=Cortes-Studio-Windows
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
DisableProgramGroupPage=yes
[Files]
Source: "pacote\*"; DestDir: "{app}\versao-0.9.0"; Flags: recursesubdirs createallsubdirs ignoreversion
[Icons]
Name: "{userprograms}\Cortes Studio"; Filename: "{app}\versao-0.9.0\Preparar.cmd"; WorkingDir: "{app}\versao-0.9.0"
[Run]
Filename: "{app}\versao-0.9.0\Preparar.cmd"; Description: "Abrir Cortes Studio"; Flags: nowait postinstall skipifsilent shellexec
