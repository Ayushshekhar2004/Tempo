[Setup]
AppId=TempoChessDesktopBeta
AppName=Tempo Chess
AppVersion=0.9.0
DefaultDirName={localappdata}\Programs\TempoChess
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
SetupIconFile=tempo.ico
UninstallDisplayIcon={app}\Tempo.exe
LicenseFile=..\LICENSE
OutputDir=..\.build
OutputBaseFilename=Tempo-Windows-x64-beta
Compression=lzma2
SolidCompression=yes
DisableProgramGroupPage=yes
[Files]
Source: "..\.build\release\Tempo\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
[Icons]
Name: "{autoprograms}\Tempo Chess"; Filename: "{app}\Tempo.exe"
[Run]
Filename: "{app}\Tempo.exe"; Description: "Launch Tempo"; Flags: postinstall nowait skipifsilent
