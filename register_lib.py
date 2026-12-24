# -*- coding: utf-8 -*-
"""Регистрация прикладной библиотеки «Пневмотрубки» в КОМПАС-3D.

python register_lib.py          — установить (COM + ключ AddIns)
python register_lib.py remove   — удалить
После установки КОМПАС нужно перезапустить.
"""
import os
import sys
import winreg
import win32com.server.register

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import com_lib

KEY = r"Software\ASCON\KOMPAS-3D\AddIns\Пневмотрубки"


def install_com():
    cls = com_lib.PnevmoLib
    ok = win32com.server.register.RegisterServer(
        cls._reg_clsid_, cls._reg_progid_, cls._reg_desc_, "", "", 1, 0)
    print("COM зарегистрирован" if ok else "COM уже был зарегистрирован")


def install_addin():
    path = os.path.join(HERE, "com_lib.py")
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, KEY) as k:
        winreg.SetValueEx(k, "ProgID", 0, winreg.REG_SZ, com_lib.PROGID)
        winreg.SetValueEx(k, "Path", 0, winreg.REG_SZ, path)
        winreg.SetValueEx(k, "AutoConnect", 0, winreg.REG_DWORD, 1)
    print("AddIns:", KEY, "->", com_lib.PROGID)


def remove_all():
    try:
        win32com.server.register.UnregisterServer(
            com_lib.PnevmoLib._reg_clsid_, com_lib.PnevmoLib._reg_progid_)
        print("COM снят")
    except Exception as e:
        print("COM:", e)
    try:
        winreg.DeleteKey(winreg.HKEY_CURRENT_USER, KEY)
        print("AddIns удалён")
    except FileNotFoundError:
        print("AddIns: нет ключа")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "remove":
        remove_all()
    else:
        install_com()
        install_addin()
