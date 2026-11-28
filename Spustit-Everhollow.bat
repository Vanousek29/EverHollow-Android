@echo off
setlocal
cd /d "%~dp0source" || goto error
if exist ".venv\Scripts\python.exe" goto deps
where py >nul 2>nul
if errorlevel 1 goto python
py -3 -m venv .venv || goto error
goto deps
:python
python -m venv .venv || goto error
:deps
".venv\Scripts\python.exe" -c "import pygame, av" >nul 2>nul
if not errorlevel 1 goto play
".venv\Scripts\python.exe" -m pip install -r requirements.txt || goto error
:play
".venv\Scripts\python.exe" main.py || goto error
exit /b 0
:error
echo Spusteni selhalo. Zkontroluj vypsanou chybu vyse.
pause
exit /b 1
