@echo off
rem Сборка tube_lib.dll (панель Пневмотрубки.exe вкладывается внутрь как ресурс).
rem Нужен pip-пакет ziglang: python -m pip install ziglang
cd /d "%~dp0"
if not exist "Пневмотрубки.exe" (
  echo Сначала соберите панель: build_exe.bat
  exit /b 1
)
python -m ziglang rc /fo tube_lib.res tube_lib.rc || goto :fail
python -m ziglang cc -shared -o tube_lib.dll tube_lib.c tube_lib.res tube_lib.def -lshell32 -luser32 || goto :fail
echo Готово: tube_lib.dll
exit /b 0
:fail
echo ОШИБКА сборки DLL
exit /b 1