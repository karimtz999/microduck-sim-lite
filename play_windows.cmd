@echo off
setlocal
cd /d "%~dp0"
title Microduck MuJoCo Playback
echo Starting Microduck in MuJoCo CPU playback...
echo.
echo Keys work in the MuJoCo window itself (or in THIS black window):
echo   UP / DOWN arrows : walk faster / slower
echo   LEFT / RIGHT     : strafe        A / E : turn left / right
echo   SPACE            : coast (stop)  T     : pause/resume policy
echo   R                : roulade (forward roll)
echo   Q                : quit
echo.
.venv-play\Scripts\python.exe scripts\infer_policy_win.py --walking policies\velstand.onnx --standing policies\velstand.onnx --roulade policies\roulade.onnx --new-cmd-obs --lin-vel-x 0.3
if errorlevel 1 pause
endlocal
