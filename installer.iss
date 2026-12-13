[Setup]
AppId=TFTQueue.Desktop
AppName=TFT Queue
AppVersion=1.0
VersionInfoVersion=1.0.0.0
VersionInfoProductVersion=1.0.0.0
DefaultDirName={localappdata}\Programs\TFT Queue
DefaultGroupName=TFT Queue
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
DisableProgramGroupPage=yes
OutputDir=dist
OutputBaseFilename=TFTQueue-1.0-Setup-x64
SetupIconFile=queue.ico
UninstallDisplayIcon={app}\TFTQueue.exe
Compression=lzma2/fast
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes
RestartApplications=no
[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; Flags: unchecked
[Files]
Source: "dist\v1.0\TFTQueue\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
[Icons]
Name: "{autoprograms}\TFT Queue"; Filename: "{app}\TFTQueue.exe"
Name: "{autodesktop}\TFT Queue"; Filename: "{app}\TFTQueue.exe"; Tasks: desktopicon
[Run]
Filename: "{app}\TFTQueue.exe"; Description: "Launch TFT Queue"; Flags: nowait postinstall skipifsilent
