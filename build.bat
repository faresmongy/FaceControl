@echo off
setlocal
cd /d "%~dp0"
echo === 1/6 Python environment ===
py -3.12 -m venv .venv 2>nul || py -3.11 -m venv .venv 2>nul || (echo Install Python 3.11 or 3.12 from python.org & goto :fail)
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip || goto :fail
echo === 2/6 Libraries ===
pip install -r requirements-dev.txt || goto :fail
echo === 3/6 Face model ===
if not exist face_landmarker.task curl -f -L -o face_landmarker.task https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task || goto :fail
echo === 4/6 Tests ===
python -m pytest -q || goto :fail
echo === 5/6 Build ===
pyinstaller --noconfirm --clean FaceControl.spec || goto :fail
start /wait "" dist\FaceControl\FaceControl.exe --self-test
if errorlevel 1 (echo Self test of the built program FAILED & goto :fail)
echo === 6/6 Installer ===
set "ISCC=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
if exist "%ISCC%" (
  "%ISCC%" installer.iss || goto :fail
  echo Installer: Output\FaceControl-Setup.exe
) else (
  echo Inno Setup not found. The program is ready in dist\FaceControl
)
echo.
echo DONE
pause
exit /b 0
:fail
echo.
echo BUILD FAILED - read the messages above
pause
exit /b 1
