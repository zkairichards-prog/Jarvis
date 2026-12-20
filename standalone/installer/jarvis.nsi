Unicode True
!include "MUI2.nsh"
!include "LogicLib.nsh"
Name "JARVIS 1.6.2"
OutFile "JARVIS-Standalone-Setup.exe"
InstallDir "$LOCALAPPDATA\Programs\JARVIS"
RequestExecutionLevel user
!define MUI_ABORTWARNING
!define MUI_FINISHPAGE_RUN "$INSTDIR\JARVIS.exe"
!define MUI_FINISHPAGE_RUN_TEXT "Open JARVIS"
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_COMPONENTS
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "English"

Function .onInit
  System::Call 'kernel32::OpenMutexW(i 0x100000, i 0, w "Local\JARVIS.Standalone.Desktop") p .r0'
  ${If} $0 != 0
    System::Call 'kernel32::CloseHandle(p r0)'
    MessageBox MB_OK|MB_ICONEXCLAMATION "Please quit JARVIS from its tray menu or Settings before installing." /SD IDOK
    Abort
  ${EndIf}
FunctionEnd

Function un.onInit
  System::Call 'kernel32::OpenMutexW(i 0x100000, i 0, w "Local\JARVIS.Standalone.Desktop") p .r0'
  ${If} $0 != 0
    System::Call 'kernel32::CloseHandle(p r0)'
    MessageBox MB_OK|MB_ICONEXCLAMATION "Please quit JARVIS before uninstalling." /SD IDOK
    Abort
  ${EndIf}
FunctionEnd

Section "JARVIS desktop app (required)"
  SectionIn RO
  SetOutPath "$INSTDIR"
  File /r "..\dist\JARVIS\*"
  WriteUninstaller "$INSTDIR\Uninstall.exe"
  CreateDirectory "$SMPROGRAMS\JARVIS"
  CreateShortcut "$SMPROGRAMS\JARVIS\JARVIS.lnk" "$INSTDIR\JARVIS.exe"
  CreateShortcut "$SMPROGRAMS\JARVIS\JARVIS Safe Mode.lnk" "$INSTDIR\JARVIS.exe" "--safe-mode"
  CreateShortcut "$SMPROGRAMS\JARVIS\JARVIS Diagnostics.lnk" "$INSTDIR\JARVIS.exe" "--diagnostics"
  CreateShortcut "$SMPROGRAMS\JARVIS\Uninstall.lnk" "$INSTDIR\Uninstall.exe"
  CreateShortcut "$DESKTOP\JARVIS.lnk" "$INSTDIR\JARVIS.exe"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\JARVIS.Standalone" "DisplayName" "JARVIS"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\JARVIS.Standalone" "DisplayVersion" "1.6.2"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\JARVIS.Standalone" "InstallLocation" "$INSTDIR"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\JARVIS.Standalone" "DisplayIcon" "$INSTDIR\JARVIS.exe"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\JARVIS.Standalone" "UninstallString" '"$INSTDIR\Uninstall.exe"'
SectionEnd
Section /o "Start JARVIS when I sign into Windows"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Run" "JARVIS.Standalone" '"$INSTDIR\JARVIS.exe" --startup'
SectionEnd

Section "Uninstall"
  Delete "$DESKTOP\JARVIS.lnk"
  Delete "$SMPROGRAMS\JARVIS\JARVIS.lnk"
  Delete "$SMPROGRAMS\JARVIS\JARVIS Safe Mode.lnk"
  Delete "$SMPROGRAMS\JARVIS\JARVIS Diagnostics.lnk"
  Delete "$SMPROGRAMS\JARVIS\Uninstall.lnk"
  RMDir "$SMPROGRAMS\JARVIS"
  DeleteRegValue HKCU "Software\Microsoft\Windows\CurrentVersion\Run" "JARVIS.Standalone"
  DeleteRegKey HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\JARVIS.Standalone"
  RMDir /r "$INSTDIR"
  ; LocalAppData\JARVIS is deliberately retained.
SectionEnd
