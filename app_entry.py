# -*- coding: utf-8 -*-
"""Точка входа для сборки в .exe.

Без аргументов — окно «Пневмотрубки». С `--build` — выполняет build_tube.py
(панель запускает этот же exe дочерним процессом).
"""
import os
import sys


def _base_dir():
    """Папка, где лежит exe (или исходники при запуске из Python)."""
    if getattr(sys, "frozen", False):
        return os.path.dirname(os.path.abspath(sys.executable))
    return os.path.dirname(os.path.abspath(__file__))


def run_build():
    base = getattr(sys, "_MEIPASS", _base_dir())
    script = os.path.join(base, "build_tube.py")
    with open(script, "r", encoding="utf-8") as f:
        code = f.read()
    sys.argv = [script] + [a for a in sys.argv[1:] if a != "--build"]
    os.environ.setdefault("TUBE_HOME", _base_dir())
    g = {"__name__": "__main__", "__file__": script, "__builtins__": __builtins__}
    exec(compile(code, script, "exec"), g)


def main():
    if "--build" in sys.argv:
        run_build()
        return
    sys.path.insert(0, _base_dir())
    import pnevmotrubki_app
    pnevmotrubki_app.main()


if __name__ == "__main__":
    main()
