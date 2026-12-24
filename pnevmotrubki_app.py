# -*- coding: utf-8 -*-
"""Панель «Пневмотрубки» для КОМПАС-3D.

Окно запускает `build_tube.py` (клики по двум присоединительным точкам) и
показывает его подсказки: строки, начинающиеся с "## ", идут в строку-подсказку,
остальное — в журнал.

Запуск: python pnevmotrubki_app.py   (или двойным кликом по .pyw)
"""
import os
import queue
import subprocess
import sys
import tempfile
import threading
import time
import tkinter as tk
from tkinter import ttk

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "build_tube.py")
DIAM_FILE = os.path.join(HERE, "tube_diam.txt")

BG = "#F5F6F8"
TITLE_BG = "#FAFAFB"
BORDER = "#CDD0D5"
TEXT = "#202124"
SUB = "#5F6368"
ACCENT = "#0B5CAB"
ACCENT_HOVER = "#0A4E90"
FIELD_BG = "#FFFFFF"
FIELD_BORDER = "#C6CAD0"
LOG_BG = "#FFFFFF"
OK = "#1E7B34"
ERR = "#B3261E"

FONT = ("Segoe UI", 10)
FONT_SB = ("Segoe UI Semibold", 13)
FONT_B = ("Segoe UI Semibold", 10)

CREATE_NO_WINDOW = 0x08000000

# цвет -> (подпись, RRGGBB); пустой код = не трогать цвет
COLORS = [
    ("Синий", "1E6FD9"),
    ("Красный", "D93025"),
    ("Зелёный", "1E8E3E"),
    ("Оранжевый", "F29900"),
    ("Серый", "5F6368"),
    ("Без цвета", ""),
]

# --- Win32: жёсткое удержание окна поверх КОМПАСа ---
HWND_TOPMOST = -1
SWP_NOSIZE = 0x0001
SWP_NOMOVE = 0x0002
SWP_NOACTIVATE = 0x0010
SW_RESTORE = 9

# Ширина как у панели «Дерево построения» КОМПАСа, старт — нижний левый угол
PANEL_W = 300
PANEL_H = 340
PANEL_MARGIN = 8
PANEL_BOTTOM = 80


def _log(text):
    try:
        with open(os.path.join(HERE, "panel_error.log"), "a",
                  encoding="utf-8") as f:
            f.write("%s %s\n" % (time.strftime("%H:%M:%S"), text))
    except Exception:
        pass


def hold_on_top(hwnd, stop_flag):
    """Держим окно развёрнутым и поверх всех, пока панель жива."""
    try:
        import ctypes
        u = ctypes.windll.user32
    except Exception:
        return
    last = None
    while not stop_flag.is_set():
        try:
            if u.IsIconic(hwnd):
                u.ShowWindow(hwnd, SW_RESTORE)
            u.SetWindowPos(hwnd, HWND_TOPMOST, 0, 0, 0, 0,
                           SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE)
            st = ("iconic" if u.IsIconic(hwnd) else
                  ("visible" if u.IsWindowVisible(hwnd) else "hidden"))
            if st != last:
                _log("window state: %s" % st)
                last = st
        except Exception:
            pass
        time.sleep(0.3)


def last_diameter():
    try:
        with open(DIAM_FILE, "r", encoding="utf-8") as f:
            return float(f.read().strip())
    except Exception:
        return 6.0


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Пневмотрубки")
        self.configure(bg=BG)
        self.resizable(False, False)
        self._place_bottom_left()
        self.protocol("WM_DELETE_WINDOW", self.on_close)
        try:
            self.iconbitmap(default="")
        except Exception:
            pass

        self.proc = None
        self.q = queue.Queue()
        self.running = False

        self._build_ui()
        self.after(100, self._poll)
        self.after(800, self._keep_on_top)
        self._stop_flag = threading.Event()
        self.after(250, self._start_hold)

    def _place_bottom_left(self):
        """По умолчанию — в нижнем левом углу, шириной с дерево построения."""
        sw = self.winfo_screenwidth()
        sh = self.winfo_screenheight()
        x = PANEL_MARGIN
        y = max(PANEL_MARGIN, sh - PANEL_H - PANEL_BOTTOM)
        self.geometry("%dx%d+%d+%d" % (PANEL_W, PANEL_H, x, y))

    def _start_hold(self):
        try:
            self.update_idletasks()
            self.hwnd = int(self.wm_frame(), 16)
            _log("hwnd=0x%X" % self.hwnd)
            threading.Thread(target=hold_on_top,
                             args=(self.hwnd, self._stop_flag),
                             daemon=True).start()
        except Exception as e:
            _log("hold_on_top start failed: %r" % (e,))

    # ---------- интерфейс ----------
    def _keep_on_top(self):
        """Панель должна оставаться поверх окна КОМПАСа и не сворачиваться."""
        try:
            if self.state() == "iconic":
                self.deiconify()
            if not self.attributes("-topmost"):
                self.attributes("-topmost", True)
        except Exception:
            pass
        self.after(800, self._keep_on_top)

    def _build_ui(self):
        head = tk.Frame(self, bg=TITLE_BG, height=42,
                        highlightthickness=1, highlightbackground=BORDER)
        head.pack(fill="x")
        head.pack_propagate(False)
        tk.Label(head, text="Пневмотрубки", font=FONT_SB, bg=TITLE_BG,
                 fg=TEXT).pack(side="left", padx=14)
        close = tk.Label(head, text="\u2715", font=("Segoe UI", 13), bg=TITLE_BG,
                         fg=SUB, cursor="hand2")
        close.pack(side="right", padx=14)
        close.bind("<Button-1>", lambda e: self.on_close())

        body = tk.Frame(self, bg=BG)
        body.pack(fill="both", expand=True, padx=12, pady=(12, 10))
        body.columnconfigure(1, weight=1)

        # диаметр
        tk.Label(body, text="Диаметр трубки, мм", font=FONT, bg=BG,
                 fg=TEXT).grid(row=0, column=0, sticky="w", pady=6)
        self.diam = tk.StringVar(value=("%.2f" % last_diameter()).rstrip("0").rstrip("."))
        self.diam_box = tk.Entry(body, textvariable=self.diam, font=("Segoe UI", 11),
                                 bg=FIELD_BG, fg=TEXT, justify="left",
                                 relief="flat", highlightthickness=1,
                                 highlightbackground=FIELD_BORDER,
                                 highlightcolor=ACCENT, width=12)
        self.diam_box.grid(row=0, column=1, sticky="w", padx=(0, 0), pady=6, ipady=4)

        # цвет трубки — палитра квадратиков
        tk.Label(body, text="Цвет трубки", font=FONT, bg=BG,
                 fg=TEXT).grid(row=1, column=0, sticky="w", pady=6)
        color_cell = tk.Frame(body, bg=BG)
        color_cell.grid(row=1, column=1, sticky="w", pady=6)
        self._color = COLORS[0][1]
        self._swatches = []
        for idx, (name, code) in enumerate(COLORS):
            sq = tk.Frame(color_cell, width=22, height=22,
                          bg="#" + code if code else "#FFFFFF",
                          highlightthickness=2,
                          highlightbackground=BORDER, cursor="hand2")
            sq.pack(side="left", padx=(0, 3))
            sq.pack_propagate(False)
            sq.bind("<Button-1>", lambda e, i=idx: self._pick(i))
            self._swatches.append(sq)
        self.color_name = tk.Label(color_cell, text=COLORS[0][0], font=FONT,
                                   bg=BG, fg=SUB)
        self.color_name.pack(side="left", padx=(6, 0))
        self._pick(0)

        # подсказка и статус
        self.hint = tk.Label(body, text="Укажите первую присоединительную точку",
                             font=FONT, bg=BG, fg=ACCENT, anchor="w",
                             justify="left", wraplength=260)
        self.hint.grid(row=2, column=0, columnspan=2, sticky="w", pady=(12, 2))

        self.status = tk.Label(body, text="", font=FONT, bg=BG, fg=SUB,
                               anchor="w", justify="left", wraplength=260)
        self.status.grid(row=3, column=0, columnspan=2, sticky="w")

        # кнопка
        self.button = tk.Button(body, text="Построить трубку", font=FONT_B,
                                bg=ACCENT, fg="#FFFFFF", activebackground=ACCENT_HOVER,
                                activeforeground="#FFFFFF", relief="flat",
                                cursor="hand2", command=self.build)
        self.button.grid(row=4, column=0, columnspan=2, sticky="ew", pady=(10, 8),
                         ipady=8)

        # журнал
        log_frame = tk.Frame(body, bg=LOG_BG, highlightthickness=1,
                             highlightbackground=BORDER)
        log_frame.grid(row=5, column=0, columnspan=2, sticky="nsew")
        body.rowconfigure(5, weight=1)
        self.log = tk.Text(log_frame, height=6, font=("Consolas", 9), bg=LOG_BG,
                           fg=SUB, relief="flat", wrap="word", state="disabled")
        sb = ttk.Scrollbar(log_frame, command=self.log.yview)
        self.log.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.log.pack(side="left", fill="both", expand=True)

    # ---------- цвет ----------
    def color_code(self):
        return self._color

    def _pick(self, idx):
        self._color = COLORS[idx][1]
        for i, sq in enumerate(self._swatches):
            sq.configure(highlightbackground=ACCENT if i == idx else BORDER,
                         highlightthickness=2)
        self.color_name.configure(text=COLORS[idx][0])

    # ---------- построение ----------
    def build(self):
        if self.running:
            return
        try:
            d = float(self.diam.get().replace(",", "."))
            if d <= 0:
                raise ValueError
        except ValueError:
            self.status.configure(text="Диаметр должен быть числом больше нуля.",
                                  fg=ERR)
            self.diam_box.focus_set()
            return

        self.clear_log()
        self.running = True
        self.button.configure(state="disabled", bg="#9AB6D3")
        self.hint.configure(text="Укажите первую присоединительную точку", fg=ACCENT)
        self.status.configure(text="Запуск…", fg=SUB)
        try:
            self.deiconify()
            self.attributes("-topmost", True)
            self.lift()
        except Exception:
            pass

        extra = ["--diam", "%.2f" % d]
        if self.color_code():
            extra += ["--color", self.color_code()]
        env = None
        self._logfile = None
        if getattr(sys, "frozen", False):
            # .exe: дочерний процесс — этот же файл с --build, вывод идёт в файл
            self._logfile = os.path.join(tempfile.gettempdir(),
                                         "pnevmotrubki_%d.log" % os.getpid())
            try:
                os.remove(self._logfile)
            except Exception:
                pass
            cmd = [sys.executable, "--build"] + extra + ["--logfile", self._logfile]
            env = dict(os.environ)
            env["TUBE_HOME"] = HERE
        else:
            cmd = [sys.executable, "-X", "utf8", SCRIPT] + extra
        flags = CREATE_NO_WINDOW if os.name == "nt" else 0
        try:
            self.proc = subprocess.Popen(
                cmd, cwd=HERE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                stdin=subprocess.DEVNULL, text=True, encoding="utf-8",
                errors="replace", bufsize=1, creationflags=flags, env=env)
        except Exception as e:
            self.finish("Не удалось запустить скрипт: %s" % e, err=True)
            return
        threading.Thread(target=self._reader, daemon=True).start()

    def _reader(self):
        if self._logfile:
            # читаем файл, пока процесс жив (у .exe нет stdout)
            pos = 0
            while True:
                alive = self.proc.poll() is None
                try:
                    with open(self._logfile, "r", encoding="utf-8",
                              errors="replace") as f:
                        f.seek(pos)
                        chunk = f.read()
                        pos = f.tell()
                except Exception:
                    chunk = ""
                for line in chunk.splitlines():
                    self.q.put(("line", line))
                if not alive:
                    break
                time.sleep(0.15)
        else:
            for line in self.proc.stdout:
                self.q.put(("line", line.rstrip("\r\n")))
        code = self.proc.wait()
        self.q.put(("done", code))

    def _poll(self):
        try:
            while True:
                kind, payload = self.q.get_nowait()
                if kind == "line":
                    self.on_line(payload)
                else:
                    self.on_done(payload)
        except queue.Empty:
            pass
        self.after(100, self._poll)

    def on_line(self, line):
        text = line.strip()
        if not text:
            return
        self.write_log(text)
        if text.startswith("## "):
            self.hint.configure(text=text[3:], fg=ACCENT)
        elif "создана деталь:" in text or "уже есть" in text:
            self.status.configure(text=text, fg=OK)
        elif "ошибка" in text.lower() or "не удалось" in text.lower() \
                or "не построилось" in text or "не нашёл" in text:
            self.status.configure(text=text, fg=ERR)

    def on_done(self, code):
        if code == 0:
            self.finish("Готово. Можно указывать следующую пару точек.", err=False)
        else:
            self.finish("Скрипт завершился с ошибкой (код %s). Подробности в журнале."
                        % code, err=True)

    def finish(self, text, err):
        self.running = False
        self.proc = None
        self.button.configure(state="normal", bg=ACCENT)
        self.hint.configure(text="Укажите первую присоединительную точку", fg=ACCENT)
        self.status.configure(text=text, fg=ERR if err else OK)

    # ---------- журнал ----------
    def write_log(self, text):
        self.log.configure(state="normal")
        self.log.insert("end", text + "\n")
        self.log.see("end")
        self.log.configure(state="disabled")

    def clear_log(self):
        self.log.configure(state="normal")
        self.log.delete("1.0", "end")
        self.log.configure(state="disabled")

    def on_close(self):
        try:
            self._stop_flag.set()
        except Exception:
            pass
        if self.proc is not None:
            try:
                self.proc.kill()
            except Exception:
                pass
        self.destroy()


def main():
    try:
        app = App()
        app.lift()
        app.attributes("-topmost", True)
        app.focus_force()
        app.mainloop()
    except Exception:
        import traceback
        with open(os.path.join(HERE, "panel_error.log"), "a", encoding="utf-8") as f:
            f.write("---- %s\n%s\n" % (__import__("time").strftime("%Y-%m-%d %H:%M:%S"),
                                       traceback.format_exc()))
        raise


if __name__ == "__main__":
    main()
