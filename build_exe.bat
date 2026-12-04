@echo off
echo Installing requirements...
pip install pillow pyinstaller pytesseract
echo Building FloatingTodo.exe ...
pyinstaller --onefile --noconsole --name FloatingTodo floating_todo.py
echo.
echo Done! EXE yahan mili: dist\FloatingTodo.exe
pause
