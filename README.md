# Пневмотрубки — построение трубок в КОМПАС-3D v23

Панель и скрипт для быстрого построения пневмотрубок между двумя
присоединительными точками фитингов в сборке КОМПАС-3D v23.

Трубка строится как **локальная деталь** `Трубка D<диаметр> L<длина>`:
сплайн по двум точкам → плоскость → сечение → эскиз → элемент по траектории,
деталь ассоциативна (перестраивается при переносе фитингов), ставится
в раздел спецификации «Прочие изделия» (30) и получает цвет.

## Файлы

| Файл | Что делает |
| --- | --- |
| `build_tube.py` | движок: клики по двум точкам, `--auto`, `--diam`, `--color`, `--nosave`, `--noassoc`, `--pause`, `--logfile` |
| `pnevmotrubki_app.py` | окно «Пневмотрубки» (tkinter): диаметр, палитра цветов, подсказка, журнал, кнопка «Построить трубку» |
| `panel.bat` | запуск панели без консоли |
| `app_entry.py` | точка входа для сборки в `.exe` (PyInstaller) |
| `fix_sections.py` | переносит уже созданные объекты СП в раздел 30 |
| `tube_lib.c/.rc/.def` | прикладная библиотека КОМПАСа: пункт «Пневмотрубки» в «Приложениях» |
| `build_dll.bat` | сборка `tube_lib.dll` (zig cc из pip-пакета `ziglang`) |
| `build_exe.bat` | пересборка `Пневмотрубки.exe` |
| `install.ps1` | установка на новом ПК: пакеты, сборка, регистрация в КОМПАСе |

## Установка на другом ПК

**Быстро (Python не нужен):** нужен только КОМПАС-3D v23.
Берём **один файл** `tube_lib.dll` (12,4 МБ — панель лежит внутри него) и рядом
`install_simple.bat` + `install_simple.ps1`, запускаем `install_simple.bat`:
он скопирует DLL в `%LOCALAPPDATA%\Pnevmotrubki` и пропишет её в КОМПАС
(бэкап `KOMPAS.kit.config.bak`). Дальше — перезапуск КОМПАСа:
«Приложения → Пневмотрубки → Построить трубку»; панель распакуется сама при первом клике.

Вместо скрипта можно один раз добавить DLL вручную:
«Приложения → Добавить приложения…» → `tube_lib.dll`.

**Сборка из исходников** (нужны Python 3.13 x64, `pywin32`, `ziglang`, `pyinstaller`):

```bat
git clone https://github.com/ationis/pnevmotrubki C:\Users\<user>\pnevmotrubki
cd C:\Users\<user>\pnevmotrubki
powershell -ExecutionPolicy Bypass -File install.ps1
```

`install.ps1` соберёт `Пневмотрубки.exe` и `tube_lib.dll` (панель внутри DLL)
и зарегистрирует библиотеку. Вручную: `build_exe.bat` → `build_dll.bat`.

## Запуск

```bat
python build_tube.py            :: клики по двум точкам
python build_tube.py --auto     :: две самые далёкие точки
python build_tube.py --diam 6 --color 1E6FD9
panel.bat                       :: окно панели
```

Сборка exe (одним файлом, без консоли):

```bat
python -m PyInstaller --noconfirm --clean --onefile --noconsole ^
  --name "Пневмотрубки" --runtime-tmpdir "%LOCALAPPDATA%\Pnevmotrubki" ^
  --add-data "build_tube.py;." --hidden-import win32com.client ^
  --hidden-import pythoncom app_entry.py
```

## Требования

- Windows x64, КОМПАС-3D v23 (`Kompas.Application.7`);
- Python 3.13 + `pywin32` (для запуска из исходников);
- только `win32com.client.Dispatch`/`GetActiveObject`, `gencache.EnsureDispatch` запрещён.

## Грабли (проверено на практике)

- **Касательные** сплайна — только `SetVector`; `InvertVector` не сохраняется.
- **Раздел СП** пишется в XML свойств (`IPropertyKeeper.Properties`) **в документе детали**,
  затем `Close(1)`; в сборке это ссылка `fromSource`.
- **Цвет 3D**: у тел своего цвета нет — красится *операция* (`IEvolution` → `IColorParam7`,
  `UseColor=0`), после установки обязателен `feat.Update()`. Слои 3D на цвет не влияют.
- **Вложенные подсборки**: ось с привязками кладётся в деталь нормально (v23), трубка
  перестраивается при сдвиге подсборки. Старое поведение — флаг `--noassoc`.
- **Песочница/песочные COM-проблемы**: если живой КОМПАС не отвечает на COM, `Dispatch`
  поднимает невидимый экземпляр — скрипт его гасит и просит перезапустить КОМПАС.
- **Яндекс.Диск** может откатывать файлы к облачной версии — перед правками останавливать клиент.
