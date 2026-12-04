@echo off
title Floating To-Do Setup
cd /d "%~dp0"

echo.
echo  [1/3] Zaroori package install ho raha hai...
python -m pip install --quiet --upgrade pillow
if errorlevel 1 (
  echo.
  echo  Python nahi mila. python.org se Python install karein
  echo  aur install ke waqt "Add Python to PATH" tick karein.
  pause
  exit /b
)

set "DEST=%USERPROFILE%\FloatingTodo"
if not exist "%DEST%" mkdir "%DEST%"
copy /Y "FloatingTodo.pyw" "%DEST%\FloatingTodo.pyw" >nul

for /f "delims=" %%i in ('python -c "import sys,os;print(os.path.join(os.path.dirname(sys.executable),'pythonw.exe'))"') do set "PYW=%%i"

echo  [2/3] Desktop par "Floating To-Do" shortcut ban raha hai...
powershell -NoProfile -Command "$s=(New-Object -ComObject WScript.Shell).CreateShortcut([Environment]::GetFolderPath('Desktop')+'\Floating To-Do.lnk');$s.TargetPath='%PYW%';$s.Arguments='\"%DEST%\FloatingTodo.pyw\"';$s.WorkingDirectory='%DEST%';$s.Save()"

echo.
choice /M " [3/3] Kya Windows start hote hi app apne aap khule"
if errorlevel 2 goto done
powershell -NoProfile -Command "$s=(New-Object -ComObject WScript.Shell).CreateShortcut([Environment]::GetFolderPath('Startup')+'\Floating To-Do.lnk');$s.TargetPath='%PYW%';$s.Arguments='\"%DEST%\FloatingTodo.pyw\"';$s.WorkingDirectory='%DEST%';$s.Save()"

:done
echo.
echo  Ho gaya! Ab Desktop par "Floating To-Do" icon par double-click karke app kholein.
start "" "%PYW%" "%DEST%\FloatingTodo.pyw"
timeout /t 4 >nul
