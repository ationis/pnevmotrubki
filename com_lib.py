# -*- coding: utf-8 -*-
"""Эксперимент: прикладная библиотека КОМПАС-3D типа ActiveX на чистом Python.

Регистрация: python register_lib.py
Проверка:    пункт «Пневмотрубки» в меню/панели «Библиотеки» КОМПАСа.
"""
import os
import sys
import pythoncom
import win32com.server.register
import win32gui
import win32con

HERE = os.path.dirname(os.path.abspath(__file__))
LOG = os.path.join(HERE, "com_lib.log")

CLSID = "{7D3C1A54-2C1E-4B7A-9E51-0A5C6D2F8B31}"
PROGID = "Pnevmotrubki.Library"


def log(msg):
    try:
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(msg + "\n")
    except Exception:
        pass


class PnevmoLib:
    _reg_progid_ = PROGID
    _reg_clsid_ = CLSID
    _reg_clsctx_ = pythoncom.CLSCTX_LOCAL_SERVER
    _reg_desc_ = "Пневмотрубки (трубка между присоединительными точками)"
    _public_methods_ = [
        "ExternalRunCommand", "ExternalGetMenu", "ExternalMenuItem",
        "IsOnApplication7", "ExternalGetToolBarId", "ExternalGetName",
    ]
    _public_attrs_ = []
    _com_interfaces_ = [pythoncom.IID_IDispatch]

    def __init__(self):
        log("init")

    def IsOnApplication7(self):
        log("IsOnApplication7")
        return True

    def ExternalGetName(self):
        return "Пневмотрубки"

    def ExternalGetMenu(self, enableDelete):
        log("ExternalGetMenu")
        menu = win32gui.CreatePopupMenu()
        win32gui.AppendMenu(menu, win32con.MF_STRING, 1, "Построить трубку")
        win32gui.AppendMenu(menu, win32con.MF_SEPARATOR, 0, "")
        win32gui.AppendMenu(menu, win32con.MF_STRING, 2, "О библиотеке")
        return int(menu)

    def ExternalMenuItem(self, number, itemType, command):
        return ""

    def ExternalGetToolBarId(self, barType, index):
        return -1

    def ExternalRunCommand(self, command, mode, kompas):
        log("ExternalRunCommand command=%r mode=%r kompas=%r" % (command, mode, kompas))
        if int(command) == 2:
            import win32api
            win32api.MessageBox(0, "Пневмотрубки: COM-сервер на Python работает.",
                                "Пневмотрубки", 0x40)
        return 0


if __name__ == "__main__":
    win32com.server.register.UseCommandLine(PnevmoLib)
