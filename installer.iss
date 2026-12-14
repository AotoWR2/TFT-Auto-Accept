[Setup]
AppId=TFTQueue.Desktop
AppName=TFT Queue
AppVersion=1.1
VersionInfoVersion=1.1.0.0
VersionInfoProductVersion=1.1.0.0
VersionInfoProductName=TFT Queue
VersionInfoOriginalFileName=TFTQueue-Setup-x64.exe
DefaultDirName={localappdata}\Programs\TFT Queue
DefaultGroupName=TFT Queue
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
DisableProgramGroupPage=yes
OutputDir=dist
OutputBaseFilename=TFTQueue-1.1-Setup-x64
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
#include "dist\payload.iss"
[Icons]
Name: "{autoprograms}\TFT Queue"; Filename: "{app}\TFTQueue.exe"
Name: "{autodesktop}\TFT Queue"; Filename: "{app}\TFTQueue.exe"; Tasks: desktopicon
[Run]
Filename: "{app}\TFTQueue.exe"; Description: "Launch TFT Queue"; Flags: nowait postinstall skipifsilent

[Code]
procedure CheckPayload(Expected: String);
begin
  if CompareText(GetSHA256OfFile(CurrentFileName), Expected) <> 0 then
    RaiseException('Installation stopped because a file failed its integrity check.');
end;
