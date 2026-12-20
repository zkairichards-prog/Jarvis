@echo off
setlocal EnableExtensions DisableDelayedExpansion

rem Prefer a copy placed beside roamies.exe, which also supports custom install locations.
set "JARVIS_EXE="
if exist "%~dp0roamies.exe" set "JARVIS_EXE=%~dp0roamies.exe"

rem Standard per-user and all-users install locations used by the JARVIS installer.
if not defined JARVIS_EXE if defined LOCALAPPDATA if exist "%LOCALAPPDATA%\JARVIS\roamies.exe" set "JARVIS_EXE=%LOCALAPPDATA%\JARVIS\roamies.exe"
if not defined JARVIS_EXE if defined LOCALAPPDATA if exist "%LOCALAPPDATA%\Programs\JARVIS\roamies.exe" set "JARVIS_EXE=%LOCALAPPDATA%\Programs\JARVIS\roamies.exe"
if not defined JARVIS_EXE if defined ProgramFiles if exist "%ProgramFiles%\JARVIS\roamies.exe" set "JARVIS_EXE=%ProgramFiles%\JARVIS\roamies.exe"
if not defined JARVIS_EXE if defined ProgramFiles(x86) if exist "%ProgramFiles(x86)%\JARVIS\roamies.exe" set "JARVIS_EXE=%ProgramFiles(x86)%\JARVIS\roamies.exe"

if not defined JARVIS_EXE (
  echo JARVIS is not installed in a standard location.
  echo Install JARVIS first, or place this launcher beside roamies.exe.
  exit /b 1
)

if /i "%~1"=="--check" (
  echo "%JARVIS_EXE%"
  exit /b 0
)

start "JARVIS" "%JARVIS_EXE%"
exit /b 0
