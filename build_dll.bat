@echo off
rem Сборка прикладной библиотеки КОМПАС (zig cc через pip-пакет ziglang)
cd /d "%~dp0"
python -m ziglang rc /fo tube_lib.res tube_lib.rc || goto :eof
python -m ziglang cc -shared -o tube_lib.dll tube_lib.c tube_lib.res tube_lib.def -lshell32 -luser32 || goto :eof
echo Готово: tube_lib.dll
