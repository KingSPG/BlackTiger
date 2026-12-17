; BLACK TIGER v4.0.0 Inno Setup Script
[Setup]
AppName=BLACK TIGER
AppVersion=4.0.0
AppPublisher=Delowar Hossen Pathan
AppPublisherURL=https://github.com/biswakosh/BlackTiger
DefaultDirName={localappdata}\BLACK-TIGER
DefaultGroupName=BLACK TIGER
OutputDir=.
OutputBaseFilename=BLACK-TIGER-Setup-4.0.0-x64
Compression=lzma2
SolidCompression=yes
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
PrivilegesRequired=lowest

[Files]
Source: "*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\BLACK TIGER"; Filename: "{app}\BLACK-TIGER.exe"
Name: "{autodesktop}\BLACK TIGER"; Filename: "{app}\BLACK-TIGER.exe"

[Run]
Filename: "{app}\BLACK-TIGER.exe"; Description: "Launch BLACK TIGER"; Flags: nowait postinstall skipifsilent
