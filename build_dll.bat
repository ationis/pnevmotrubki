@echo off
rem Build tube_lib.dll - the KOMPAS application library (menu "Pnevmotrubki").
rem Needs the pip package ziglang: python -m pip install ziglang
cd /d "%~dp0"
python -m ziglang rc /fo tube_lib.res tube_lib.rc || goto :fail
python -m ziglang cc -shared -o tube_lib.dll tube_lib.c tube_lib.res tube_lib.def -lshell32 -luser32 || goto :fail
echo ready: tube_lib.dll
exit /b 0
:fail
echo DLL build FAILED
exit /b 1
