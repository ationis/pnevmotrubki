@echo off
rem Обновляет папку для переноса на другой ПК: _перенос
cd /d "%~dp0"
if not exist "tube_lib.dll" (
  echo Сначала соберите: build_exe.bat, затем build_dll.bat
  exit /b 1
)
if not exist "_перенос" mkdir "_перенос"
copy /y "tube_lib.dll" "_перенос\tube_lib.dll" >nul
copy /y "install_simple.bat" "_перенос\install_simple.bat" >nul
copy /y "install_simple.ps1" "_перенос\install_simple.ps1" >nul
copy /y "INSTALL.md" "_перенос\INSTALL.md" >nul
echo Готово: _перенос (запускайте install_simple.bat на новом ПК)