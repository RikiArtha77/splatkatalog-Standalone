; Inno Setup script untuk SplatKatalog
; Jalankan lewat build.py, atau manual:
;   pyinstaller main.spec --noconfirm --clean
;   ISCC.exe /DAppVersion=1.0.0 installer\SplatKatalog.iss
;
; Semua yang dibutuhkan aplikasi (runtime Python, PyTorch, Qt, katalog)
; ada di dist\SplatKatalog, jadi pengguna cukup menjalankan installer.

#ifndef AppVersion
  #error Jalankan lewat build.py, atau tambahkan /DAppVersion=x.y.z pada ISCC.
#endif

#define AppName "SplatKatalog"
#define AppExe "SplatKatalog.exe"
#define DistDir "..\dist\SplatKatalog"

[Setup]
; AppId tidak boleh diubah setelah rilis pertama, dan harus berbeda dari
; SplatForge3D agar keduanya bisa terpasang berdampingan.
AppId={{57117715-10BD-49BA-BA7C-65E59E92630B}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher={#AppName}
DefaultDirName={autopf}\{#AppName}
DefaultGroupName={#AppName}
UninstallDisplayIcon={app}\{#AppExe}
OutputDir=Output
OutputBaseFilename={#AppName}-Setup
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
WizardStyle=modern
; torch + CUDA berukuran beberapa GB: dipecah menjadi setup.exe + .bin
Compression=lzma2/fast
SolidCompression=no
DiskSpanning=yes
; GitHub Releases menolak file 2 GiB ke atas
DiskSliceSize=2000000000

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
Source: "{#DistDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\{#AppName}"; Filename: "{app}\{#AppExe}"
Name: "{group}\{cm:UninstallProgram,{#AppName}}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#AppExe}"; Description: "{cm:LaunchProgram,{#AppName}}"; Flags: nowait postinstall skipifsilent
