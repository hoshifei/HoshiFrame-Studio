; Installer of HoshiFrame Studio. Built by tools/release.py from a finished portable folder.
;   ISCC /DVersion=0.2.1 /DSource=<portable folder> /O<output folder> packaging\HoshiFrame.iss
; Unattended: Setup.exe /VERYSILENT /SUPPRESSMSGBOXES /NORESTART [/DIR="..."] [/TASKS="fileassoc,desktopicon,addtopath"] [/LOG="..."]
; tests.upgrade builds a copy with a name and ID of its own, so that it never touches a real installation.
#ifndef Name
  #define Name "HoshiFrame Studio"
#endif
#ifndef Id
  #define Id "{7D0C6E0B-5C0E-4C39-9E63-3B2B0B9B7A51}"
#endif
#ifndef Pack
  #define Pack "lzma2/max"
#endif
#ifndef SetupName
  #define SetupName "HoshiFrame-Studio-" + Version + "-Windows-x64-Setup"
#endif
#define Exe "HoshiFrame Studio.exe"
[Setup]
AppId={{#Id}
AppName={#Name}
AppVersion={#Version}
AppVerName={#Name} {#Version} Public Alpha
AppPublisher=Hoshifei (Roberrydev)
AppPublisherURL=https://github.com/hoshifei/HoshiFrame-Studio
AppSupportURL=https://github.com/hoshifei/HoshiFrame-Studio/issues
AppUpdatesURL=https://github.com/hoshifei/HoshiFrame-Studio/releases
VersionInfoVersion={#Version}
VersionInfoDescription={#Name} Setup
DefaultDirName={autopf}\{#Name}
DefaultGroupName={#Name}
DisableProgramGroupPage=yes
DisableDirPage=no
UsePreviousAppDir=yes
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog commandline
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0.17763
LicenseFile=..\LICENSE
InfoBeforeFile=BEFORE.txt
SetupIconFile=..\HoshiFrame.ico
UninstallDisplayIcon={app}\{#Exe}
UninstallDisplayName={#Name}
OutputBaseFilename={#SetupName}
Compression={#Pack}
SolidCompression=yes
LZMANumBlockThreads=2
WizardStyle=modern dark
ChangesAssociations=yes
ChangesEnvironment=yes
; The program holds this name while it runs, so nothing is replaced under an open project.
AppMutex=HoshiFrameStudioRunning
CloseApplications=yes
RestartApplications=no
[Languages]
Name: "en"; MessagesFile: "compiler:Default.isl"
[Tasks]
Name: "fileassoc"; Description: "Open .hoshiproject files with {#Name}"
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; Flags: unchecked
Name: "addtopath"; Description: "Add the hoshiframe command to PATH (for terminals and AI agents)"; Flags: unchecked
[InstallDelete]
; Parts of an older version. Only in a folder that holds this program, and never settings or projects.
Type: filesandordirs; Name: "{app}\app"; Check: OlderCopy
Type: filesandordirs; Name: "{app}\runtime"; Check: OlderCopy
Type: filesandordirs; Name: "{app}\licenses"; Check: OlderCopy
[Files]
Source: "{#Source}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
[Icons]
Name: "{autoprograms}\{#Name}"; Filename: "{app}\{#Exe}"; WorkingDir: "{app}"
Name: "{autodesktop}\{#Name}"; Filename: "{app}\{#Exe}"; WorkingDir: "{app}"; Tasks: desktopicon
[Registry]
Root: HKA; Subkey: "Software\Classes\.hoshiproject\OpenWithProgids"; ValueType: string; ValueName: "HoshiFrame.Project"; ValueData: ""; Flags: uninsdeletevalue; Tasks: fileassoc
Root: HKA; Subkey: "Software\Classes\.hoshiproject"; ValueType: string; ValueName: ""; ValueData: "HoshiFrame.Project"; Flags: uninsdeletevalue; Tasks: fileassoc
Root: HKA; Subkey: "Software\Classes\HoshiFrame.Project"; ValueType: string; ValueName: ""; ValueData: "HoshiFrame project"; Flags: uninsdeletekey; Tasks: fileassoc
Root: HKA; Subkey: "Software\Classes\HoshiFrame.Project\DefaultIcon"; ValueType: string; ValueName: ""; ValueData: "{app}\{#Exe},0"; Tasks: fileassoc
Root: HKA; Subkey: "Software\Classes\HoshiFrame.Project\shell\open\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#Exe}"" ""%1"""; Tasks: fileassoc
[Run]
Filename: "{app}\{#Exe}"; Description: "{cm:LaunchProgram,{#Name}}"; Flags: nowait postinstall skipifsilent
[Code]
{ Codex and Claude keep the small connection program (agent.py) running, also while the editor is closed. It holds files of
  the old version, so replacing them would stop halfway. It keeps no work of its own. Only programs of this folder that run
  agent.py are closed. The client starts it again after its own restart. }
procedure CloseConnections;
var Locator, Service, List, Item: Variant; I: Integer; Exe, Path, Line: String;
begin
  Exe := Lowercase(ExpandConstant('{app}\runtime\python.exe'));
  if not FileExists(Exe) then Exit;
  try
    Locator := CreateOleObject('WbemScripting.SWbemLocator');
    Service := Locator.ConnectServer('.', 'root\cimv2');
    List := Service.ExecQuery('SELECT * FROM Win32_Process WHERE Name = ''python.exe''');
    for I := 0 to List.Count - 1 do begin
      Item := List.ItemIndex(I);
      if VarIsNull(Item.ExecutablePath) or VarIsNull(Item.CommandLine) then Continue;
      Path := Item.ExecutablePath; Line := Item.CommandLine;
      if (Lowercase(Path) = Exe) and (Pos('agent.py', Lowercase(Line)) > 0) then begin
        Log('Closing the connection program of ' + Path);
        Item.Terminate(0);
      end;
    end;
    Sleep(700);
  except
    Log('Connection programs could not be listed: ' + GetExceptionMessage);
  end;
end;
{ Stop before anything is deleted when another program still runs from the old version. }
function Busy: Boolean;
var Exe: String; F: TFileStream;
begin
  Exe := ExpandConstant('{app}\runtime\python.exe'); Result := False;
  if not FileExists(Exe) then Exit;
  try
    F := TFileStream.Create(Exe, fmOpenReadWrite or fmShareExclusive);
    F.Free;
  except
    Result := True;
  end;
end;
function PrepareToInstall(var NeedsRestart: Boolean): String;
begin
  Result := '';
  CloseConnections;
  if Busy then Result := 'A program still uses the old version of {#Name}. Close Codex, Claude and other programs that are connected to it, then start Setup again. Nothing was changed.';
end;
function InitializeUninstall: Boolean;
begin
  CloseConnections;
  Result := True;
end;
function OlderCopy: Boolean;
begin
  Result := FileExists(ExpandConstant('{app}\package.json')) and FileExists(ExpandConstant('{app}\{#Exe}'));
end;
function PathRoot: Integer;
begin
  if IsAdminInstallMode then Result := HKEY_LOCAL_MACHINE else Result := HKEY_CURRENT_USER;
end;
function PathKey: String;
begin
  if IsAdminInstallMode then Result := 'SYSTEM\CurrentControlSet\Control\Session Manager\Environment' else Result := 'Environment';
end;
procedure ChangePath(Add: Boolean);
var Old, Dir: String; At: Integer;
begin
  Dir := ExpandConstant('{app}');
  if not RegQueryStringValue(PathRoot, PathKey, 'Path', Old) then Old := '';
  At := Pos(';' + Lowercase(Dir) + ';', ';' + Lowercase(Old) + ';');
  if Add and (At = 0) then begin
    if (Old <> '') and (Old[Length(Old)] <> ';') then Old := Old + ';';
    RegWriteExpandStringValue(PathRoot, PathKey, 'Path', Old + Dir);
  end;
  if (not Add) and (At > 0) then begin
    Delete(Old, At, Length(Dir) + 1);
    if (Old <> '') and (Old[Length(Old)] = ';') then Delete(Old, Length(Old), 1);
    RegWriteExpandStringValue(PathRoot, PathKey, 'Path', Old);
  end;
end;
procedure CurStepChanged(CurStep: TSetupStep);
begin
  if (CurStep = ssPostInstall) and WizardIsTaskSelected('addtopath') then ChangePath(True);
end;
procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
begin
  if CurUninstallStep = usPostUninstall then ChangePath(False);
end;
