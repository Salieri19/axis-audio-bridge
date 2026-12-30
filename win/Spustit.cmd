@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  py -3.12 -m venv .venv || goto fail
)
".venv\Scripts\python.exe" -m pip install --only-binary=:all: requests PyAudioWPatch lameenc || goto fail
".venv\Scripts\python.exe" windows_app.py || goto fail
exit /b
:fail
echo Vyžaduje sa Python 3.12 x64 s py launcherom a internet na prvu instalaciu.
pause
