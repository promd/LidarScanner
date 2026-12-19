; LidarScanner - Installer (Inno Setup 6)
; Installation pro Benutzer, ohne Administratorrechte.
; Bauen: tools\build_installer.ps1

#ifndef AppVersion
  #define AppVersion "1.0.0"
#endif
#define AppName "LidarScanner"
#define AppExe "LidarScanner.exe"
#include "howto\frames.iss"

[Setup]
AppId={{6C1E2B57-3F0A-4D7B-9A41-2E8F5C0B7D13}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher=wikischwemler-ops
AppPublisherURL=https://github.com/wikischwemler-ops/LidarScanner
AppUpdatesURL=https://github.com/wikischwemler-ops/LidarScanner/releases
VersionInfoVersion={#AppVersion}
VersionInfoDescription=LidarScanner Setup
DefaultDirName={localappdata}\Programs\LidarScanner
DefaultGroupName={#AppName}
UsePreviousTasks=yes
; Alle Seiten zeigen, auch beim Update
DisableWelcomePage=no
DisableDirPage=no
DisableProgramGroupPage=no
DisableReadyPage=no
DisableFinishedPage=no
AlwaysShowDirOnReadyPage=yes
AlwaysShowGroupOnReadyPage=yes
UsePreviousAppDir=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=..\artifacts\installer
OutputBaseFilename=LidarScanner-Setup-{#AppVersion}
SetupIconFile=lidar.ico
UninstallDisplayIcon={app}\{#AppExe}
UninstallDisplayName={#AppName}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
WizardSizePercent=110
WizardImageFile=wizard-large-100.bmp,wizard-large-200.bmp
WizardSmallImageFile=wizard-small-100.bmp,wizard-small-200.bmp
WizardImageStretch=no
CloseApplications=yes
RestartApplications=no
LicenseFile=..\LICENSE
InfoBeforeFile=info.txt

[Languages]
Name: "de"; MessagesFile: "compiler:Languages\German.isl"

[Messages]
WelcomeLabel2=Dieser Assistent installiert [name/ver] auf Ihrem Computer.%n%nLidarScanner zeigt die 360°-Messung des LDS-007-Lidars live als Radar: Scan-Strahl, leuchtende Punktwolke, Drehzahl, Kennzahlen und Rohdaten.%n%nEs werden keine Administratorrechte benötigt.

[CustomMessages]
HowTitle=So funktioniert's
HowSub=In drei Schritten vom Lidar zum Radarbild – hier eine echte Messung.
DemoIcon=LidarScanner Demo (ohne Hardware)
AutostartTask=LidarScanner beim Anmelden an Windows starten

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"
Name: "autostart"; Description: "{cm:AutostartTask}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
Source: "howto\frame-*.bmp"; Flags: dontcopy
Source: "..\artifacts\publish\LidarScanner\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "..\LICENSE"; DestDir: "{app}"; Flags: ignoreversion

[InstallDelete]
; Alte Programmdateien entfernen
Type: filesandordirs; Name: "{app}\_internal"

[Icons]
Name: "{group}\{#AppName}"; Filename: "{app}\{#AppExe}"
Name: "{group}\{cm:DemoIcon}"; Filename: "{app}\{#AppExe}"; Parameters: "--demo"
Name: "{group}\{cm:UninstallProgram,{#AppName}}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; Tasks: desktopicon
Name: "{userstartup}\{#AppName}"; Filename: "{app}\{#AppExe}"; Tasks: autostart

[Run]
Filename: "{app}\{#AppExe}"; Description: "{cm:LaunchProgram,{#AppName}}"; Flags: nowait postinstall skipifsilent

[Code]
const
  FrameCount = {#FrameCount};
  StepEnds = ',{#StepEnds},';
  FrameMs = 90;        { ruhige, gleichmäßige Bewegung }
  HoldTicks = 22;      { letztes Bild jedes Schritts bleibt ~2 s stehen }

var
  HowPage: TWizardPage;
  HowImage: TBitmapImage;
  Frame: Integer;
  Hold: Integer;
  TimerId: LongWord;

const
  GWL_EXSTYLE = -20;
  WS_EX_COMPOSITED = $02000000;

function GetWindowLong(hWnd: HWND; nIndex: Integer): LongInt;
  external 'GetWindowLongW@user32.dll stdcall';
function SetWindowLong(hWnd: HWND; nIndex: Integer; dwNewLong: LongInt): LongInt;
  external 'SetWindowLongW@user32.dll stdcall';
function SetTimer(hWnd, nIDEvent, uElapse, lpTimerFunc: LongWord): LongWord;
  external 'SetTimer@user32.dll stdcall';
function KillTimer(hWnd, nIDEvent: LongWord): BOOL;
  external 'KillTimer@user32.dll stdcall';

function FrameFile(N: Integer): String;
begin
  Result := Format('frame-%.3d.bmp', [N]);
end;

procedure ShowFrame;
begin
  HowImage.Bitmap.LoadFromFile(ExpandConstant('{tmp}\') + FrameFile(Frame));
end;

function IsStepEnd(N: Integer): Boolean;
begin
  Result := Pos(',' + IntToStr(N) + ',', StepEnds) > 0;
end;

procedure OnTick(Wnd, Msg, IdEvent, Time: LongWord);
begin
  if IsStepEnd(Frame) and (Hold < HoldTicks) then
  begin
    Hold := Hold + 1;
    Exit;
  end;
  Hold := 0;
  Frame := (Frame + 1) mod FrameCount;
  ShowFrame;
end;

procedure StopAnimation;
begin
  if TimerId <> 0 then
  begin
    KillTimer(0, TimerId);
    TimerId := 0;
  end;
end;

procedure InitializeWizard;
var
  I, W, H: Integer;
begin
  for I := 0 to FrameCount - 1 do
    ExtractTemporaryFile(FrameFile(I));
  HowPage := CreateCustomPage(wpWelcome, CustomMessage('HowTitle'), CustomMessage('HowSub'));
  { erst unsichtbar zeichnen: der Bildwechsel darf nicht flackern }
  SetWindowLong(HowPage.Surface.Handle, GWL_EXSTYLE,
    GetWindowLong(HowPage.Surface.Handle, GWL_EXSTYLE) or WS_EX_COMPOSITED);
  HowImage := TBitmapImage.Create(HowPage);
  HowImage.Parent := HowPage.Surface;
  { Seitenverhältnis 480 x 250 behalten und in die Seite einpassen }
  W := HowPage.SurfaceWidth;
  H := W * 250 div 480;
  if H > HowPage.SurfaceHeight then
  begin
    H := HowPage.SurfaceHeight;
    W := H * 480 div 250;
  end;
  HowImage.SetBounds((HowPage.SurfaceWidth - W) div 2, 0, W, H);
  HowImage.Stretch := True;
  Frame := 0;
  ShowFrame;
end;

procedure CurPageChanged(CurPageID: Integer);
begin
  if CurPageID = HowPage.ID then
  begin
    Frame := 0;
    Hold := 0;
    ShowFrame;
    if TimerId = 0 then
      TimerId := SetTimer(0, 0, FrameMs, CreateCallback(@OnTick));
  end
  else
    StopAnimation;
end;

procedure DeinitializeSetup;
begin
  StopAnimation;
end;
