#define MyAppName "Timer TV"
#define MyAppVersion "1.4"
[Setup]
AppId={{69120D34-8B41-4D94-9B64-E1F3CDE20403}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
DefaultDirName={localappdata}\Programs\Timer TV
DefaultGroupName=Timer TV
PrivilegesRequired=lowest
OutputDir=..\ENTREGA-TimerTV
OutputBaseFilename=Instalar-TimerTV-Windows
Compression=lzma2/fast
SolidCompression=yes
WizardStyle=modern
[Languages]
Name: "spanish"; MessagesFile: "compiler:Languages\Spanish.isl"
[Tasks]
Name: "desktopicon"; Description: "Crear un acceso directo en el escritorio"; Flags: unchecked
[Files]
Source: "dist\TimerTV.exe"; DestDir: "{app}"; Flags: ignoreversion
[Icons]
Name: "{autoprograms}\Timer TV"; Filename: "{app}\TimerTV.exe"
Name: "{autodesktop}\Timer TV"; Filename: "{app}\TimerTV.exe"; Tasks: desktopicon
[Run]
Filename: "{app}\TimerTV.exe"; Description: "Abrir Timer TV"; Flags: nowait postinstall skipifsilent


