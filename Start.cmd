@echo off
cd /d "%~dp0"
set "RUNTIME=%USERPROFILE%\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe"
if exist "%RUNTIME%" (
  "%RUNTIME%" -c "import numpy,PIL,tkinter" 2>nul && goto bundled
)
if exist .venv\Scripts\python.exe goto deps
py -3 -m venv .venv || python -m venv .venv || goto fail
:deps
.venv\Scripts\python.exe -c "import numpy,PIL,tkinter" 2>nul || .venv\Scripts\python.exe -m pip install numpy Pillow || goto fail
.venv\Scripts\python.exe test_loop.py || goto fail
.venv\Scripts\python.exe loop.py
if not errorlevel 1 exit /b
:fail
echo Check Python 3.11+ with Tk and Internet connection.
pause

exit /b 1
:bundled
"%RUNTIME%" test_loop.py || goto fail
"%RUNTIME%" loop.py
if errorlevel 1 goto fail
exit /b
