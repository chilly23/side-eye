@echo off
cd /d "%~dp0"
".release-env\Scripts\python.exe" build.py
exit /b %errorlevel%
