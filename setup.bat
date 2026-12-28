@echo off
setlocal enabledelayedexpansion
cd /d "%~dp0"

set "ENV_NAME=mom-transcribe"
set "PY_VER=3.11"

echo ============================================================
echo  MoM pipeline - one-time setup (Miniconda)
echo  Conda env: %ENV_NAME%   Python: %PY_VER%
echo  Installs: faster-whisper + CUDA 12 runtime, python-docx, reportlab
echo ============================================================
echo.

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
  echo [ERROR] Could not find conda.
  echo         Install Miniconda from https://docs.conda.io/projects/miniconda/
  echo         then either re-run this from an "Anaconda Prompt", or make sure
  echo         conda is installed in a standard location.
  pause
  exit /b 1
)
echo [conda] using: %CONDA_EXE_FOUND%

echo [1/4] Creating conda environment "%ENV_NAME%" (python=%PY_VER%)...
call "%CONDA_EXE_FOUND%" create -y -n %ENV_NAME% --override-channels -c conda-forge python=%PY_VER%
if errorlevel 1 ( echo [ERROR] conda env creation failed. & pause & exit /b 1 )

echo [2/4] Upgrading pip...
call "%CONDA_EXE_FOUND%" run -n %ENV_NAME% python -m pip install --upgrade pip

echo [3/4] Installing faster-whisper + CUDA 12 runtime libraries...
REM nvidia-cuda-runtime-cu12 provides cudart64_12.dll, which cuBLAS depends on.
call "%CONDA_EXE_FOUND%" run -n %ENV_NAME% pip install faster-whisper nvidia-cublas-cu12 nvidia-cudnn-cu12 nvidia-cuda-runtime-cu12
if errorlevel 1 ( echo [ERROR] pip install (transcription) failed. & pause & exit /b 1 )

echo [4/4] Installing document export libraries (python-docx, reportlab)...
call "%CONDA_EXE_FOUND%" run -n %ENV_NAME% pip install python-docx reportlab
if errorlevel 1 ( echo [ERROR] pip install (export) failed. & pause & exit /b 1 )

echo.
echo ============================================================
echo  Setup complete.
echo  1) Create a meeting folder:  meetings\YYYY-MM-DD-name\
echo  2) Drop the recording (.m4a) into it
echo  3) Double-click generate.bat
echo ============================================================
pause
