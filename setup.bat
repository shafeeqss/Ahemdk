@echo off
setlocal enabledelayedexpansion
cd /d "%~dp0"

echo === OTP Flooder setup (Windows 10/11) ===
echo.

echo Checking for CMake...
where cmake >nul 2>nul
if errorlevel 1 (
  echo CMake not found. Install it from https://cmake.org or "choco install cmake".
  echo Then re-run this script.
  exit /b 1
)

echo Checking for Python...
where py >nul 2>nul
if errorlevel 1 (
  echo Python not found. Install it from https://www.python.org (provides the py launcher).
  echo Then re-run this script.
  exit /b 1
)

echo Installing Playwright...
py -3 -m pip install --quiet playwright
py -3 -m playwright install --with-deps chromium
if errorlevel 1 echo Note: "playwright install --with-deps" may need admin.

echo Building project...
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release
if errorlevel 1 (
  echo CMake configure failed.
  exit /b 1
)
cmake --build build -j
if errorlevel 1 (
  echo Build failed.
  exit /b 1
)

echo Running tests...
build\test-suite
if errorlevel 1 echo Note: test-suite reported failures.

echo Setup complete. Opening the GUI...
start "" py -3 app/otp_app.py --working-only

echo Done.
