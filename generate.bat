@echo off
setlocal enabledelayedexpansion
cd /d "%~dp0"

REM ============================================================
REM  MoM pipeline - single command
REM  - transcribes every recording in a meeting folder (GPU)
REM  - rebuilds minutes.docx / minutes.pdf from minutes.md
REM
REM  Usage:
REM    generate.bat                                   (newest meeting)
REM    generate.bat meetings\2026-01-15-board-meeting (specific meeting)
REM    generate.bat --export-only                     (skip transcription)
REM    generate.bat --force                           (re-transcribe)
REM ============================================================

set "ENV_NAME=mom-transcribe"

REM --- locate conda (works even if not on PATH) ---
set "CONDA_EXE_FOUND="
where conda >nul 2>&1 && set "CONDA_EXE_FOUND=conda"
if not defined CONDA_EXE_FOUND (
  for %%P in (
    "%USERPROFILE%\miniconda3\Scripts\conda.exe"
    "%USERPROFILE%\Anaconda3\Scripts\conda.exe"
    "%LOCALAPPDATA%\miniconda3\Scripts\conda.exe"
    "%LOCALAPPDATA%\Continuum\miniconda3\Scripts\conda.exe"
    "%ProgramData%\miniconda3\Scripts\conda.exe"
    "%ProgramData%\Anaconda3\Scripts\conda.exe"
  ) do (
    if exist %%~P set "CONDA_EXE_FOUND=%%~P"
  )
)
if not defined CONDA_EXE_FOUND (
  echo [ERROR] conda not found. Run setup.bat first / install Miniconda.
  pause
  exit /b 1
)

REM --no-capture-output streams progress live instead of buffering it.
call "%CONDA_EXE_FOUND%" run --no-capture-output -n %ENV_NAME% python scripts\pipeline.py %*

echo.
echo Finished. Artifacts are inside the meeting folder under meetings\.
pause
