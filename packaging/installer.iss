; Instalator SmallTV Dashboard (Inno Setup 6). Budowany automatycznie w GitHub Actions.
#define AppName "SmallTV Dashboard"
#define AppExe "SmallTVDashboard.exe"
#ifndef AppVersion
  #define AppVersion "1.0.0"
#endif

[Setup]
AppId={{8C3F2A51-6E4B-4D7E-9B1A-2F5C7D9E0A11}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher=mmilewiczz
AppPublisherURL=https://github.com/mmilewiczz
AppSupportURL=https://github.com/mmilewiczz/smalltv-dashboard/issues
AppUpdatesURL=https://github.com/mmilewiczz/smalltv-dashboard/releases
AppCopyright=Copyright (c) 2026 mmilewiczz - MIT License
VersionInfoVersion={#AppVersion}
DefaultDirName={localappdata}\Programs\SmallTV Dashboard
DefaultGroupName=SmallTV Dashboard
DisableProgramGroupPage=yes
DisableDirPage=yes
PrivilegesRequired=lowest
OutputDir=..\dist
OutputBaseFilename=SmallTV-Dashboard-Setup-{#AppVersion}
SetupIconFile=icon.ico
UninstallDisplayIcon={app}\{#AppExe}
UninstallDisplayName={#AppName}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
CloseApplications=force
RestartApplications=no
ShowLanguageDialog=auto

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"
Name: "polish"; MessagesFile: "compiler:Languages\Polish.isl"
#if FileExists(AddBackslash(CompilerPath) + "Languages\ChineseSimplified.isl")
Name: "chinesesimplified"; MessagesFile: "compiler:Languages\ChineseSimplified.isl"
#endif

[CustomMessages]
english.TaskAutostart=Start automatically with Windows (recommended)
english.TaskDesktop=Create a desktop shortcut
english.RunNow=Start %1 now
polish.TaskAutostart=Uruchamiaj automatycznie przy starcie Windows (zalecane)
polish.TaskDesktop=Utwórz skrót na pulpicie
polish.RunNow=Uruchom %1 teraz
#if FileExists(AddBackslash(CompilerPath) + "Languages\ChineseSimplified.isl")
chinesesimplified.TaskAutostart=随 Windows 自动启动（推荐）
chinesesimplified.TaskDesktop=创建桌面快捷方式
chinesesimplified.RunNow=立即启动 %1
#endif

[Tasks]
Name: "autostart"; Description: "{cm:TaskAutostart}"
Name: "desktopicon"; Description: "{cm:TaskDesktop}"; Flags: unchecked

[Files]
Source: "..\dist\SmallTVDashboard\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\{#AppName}"; Filename: "{app}\{#AppExe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; Tasks: desktopicon

[Registry]
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: string; ValueName: "SmallTVDashboard"; ValueData: """{app}\{#AppExe}"" --background"; Flags: uninsdeletevalue; Tasks: autostart

[Run]
Filename: "{app}\{#AppExe}"; Description: "{cm:RunNow,{#AppName}}"; Flags: nowait postinstall skipifsilent

[UninstallRun]
Filename: "{app}\SmallTVDashboard.exe"; Parameters: "--uninstall-cleanup"; Flags: runhidden waituntilterminated; RunOnceId: "SensorCleanup"
Filename: "{sys}\taskkill.exe"; Parameters: "/F /IM {#AppExe}"; Flags: runhidden; RunOnceId: "StopApp"
