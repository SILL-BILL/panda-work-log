@echo off
py -3 "%~dp0run.py"
if errorlevel 1 (
    echo Panda WorkLog could not start. Install Python 3.10+ with Tkinter.
    pause
)
