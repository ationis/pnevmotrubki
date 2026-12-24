@echo off
rem Пересборка панели в один exe (PyInstaller)
cd /d "%~dp0"
python -m PyInstaller --noconfirm --clean --onefile --noconsole --name "Пневмотрубки" ^
  --runtime-tmpdir "%LOCALAPPDATA%\Pnevmotrubki" --add-data "build_tube.py;." ^
  --hidden-import win32com.client --hidden-import pythoncom app_entry.py || goto :eof
copy /y "dist\Пневмотрубки.exe" "Пневмотрубки.exe" >nul
echo Готово: Пневмотрубки.exe
