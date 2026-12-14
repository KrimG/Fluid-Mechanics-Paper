@echo off
cd /d "%~dp0"
set "VPY=.venv\Scripts\python.exe"
set "CHECK=import numpy, scipy, pandas, tkinter, matplotlib.figure, matplotlib.backends.backend_tkagg"
"%VPY%" -c "%CHECK%" >nul 2>&1 && goto launch
echo [1/3] Building a clean Python environment in .venv ...
py -3 -m venv --clear .venv || python -m venv --clear .venv || goto failed
echo [2/3] Installing libraries. Needs internet, may take several minutes. Do not close this window.
"%VPY%" -m pip install --no-cache-dir -r pipeflow_sim\requirements.txt || goto failed
:launch
echo [3/3] Starting the GUI. Keep this window open while you use it.
"%VPY%" Phase5_GUI\app.py || goto failed
exit /b 0
:failed
echo Something went wrong. Close other copies of this program, then send the messages above for help.
pause
exit /b 1
