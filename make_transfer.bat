@echo off
rem Обновляет папку tube_lib для переноса на другой ПК
cd /d "%~dp0"
if not exist "tube_lib.dll" (
  echo Сначала соберите: build_exe.bat, затем build_dll.bat
  exit /b 1
)
if not exist "tube_lib" mkdir "tube_lib"
copy /y "tube_lib.dll" "tube_lib\tube_lib.dll" >nul
copy /y "install_simple.bat" "tube_lib\install_simple.bat" >nul
copy /y "install_simple.ps1" "tube_lib\install_simple.ps1" >nul
copy /y "INSTALL.md" "tube_lib\INSTALL.md" >nul
copy /y "ПРОЧТИ_МЕНЯ.txt" "tube_lib\ПРОЧТИ_МЕНЯ.txt" >nul
echo Готово: tube_lib (запускайте install_simple.bat на новом ПК)