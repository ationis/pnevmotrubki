# STATUS — «Пневмо трубка»

## План работ (23.12)
1. **[ГОТОВО] Фиксация рабочей версии + чистка папки.**
2. Панель не должна сворачиваться — `-topmost` и возврат фокуса после кликов (`pnevmotrubki_app.py`).
3. Выбор цвета трубки в панели (решить: цвет детали/тела через API КОМПАСа).
4. Трубки должны попадать в раздел СП «Прочие изделия» (30) при построении
   (сейчас свойство пишется в деталь, но объект СП «застывает» → нужен `SetSection(30)` сразу после `SaveAsDetail`).

## Этап 1 — выполнено 23.12
- Рабочая версия зафиксирована: `_archive\рабочая_v1\` (`build_tube.py` 29 666 Б, `pnevmotrubki_app.py`,
  `panel.bat`, `fix_sections.py`, `STATUS.md`).
- В `_archive\` убраны: `build_tube.py.bak`, `build_tube.py.bak2`, `mockup_panel.py`,
  `макет_Пневмотрубки.png`, `sel.log`, `tube_build.log`, `fix_sections.log`,
  `Пневмотрубки-Установка.exe`, `Построить трубку.bat`.
- В корне остались: `build_tube.py`, `pnevmotrubki_app.py`, `panel.bat`, `fix_sections.py`,
  `tube_diam.txt`, `STATUS.md`, `промт_следующая_сессия.md`, `S6440 14-1_2.m3d`,
  `Сборка.a3d`, `Сборка.spw`, `Сборка c подсборкой.a3d`, `тест пневмо шланга.a3d`, `Трубка  4мм.a3d`.

## Этап 2 — выполнено 23.12
- Панель держится поверх КОМПАСа: `-topmost` не снимается, сторож `_keep_on_top` каждые 0,8 с,
  Win32-поток `hold_on_top` (`SetWindowPos HWND_TOPMOST` + `ShowWindow SW_RESTORE`).

## Этап 3 — выполнено 23.12 (цвет) ✅ проверено визуально
- Цвет 3D задаётся через доп. интерфейс `IColorParam7` (у `IFeature7`/`IEvolution`, `IBody7`,
  `IModelObject`, `ILayer3D`, `IEmbodiment`; получать `CastTo(obj, "IColorParam7")`).
  `UseColor`: 0 = собственный, 1 = цвет сборки, 2 = цвет источника.
- **Грабли:** у тела `UseColor=0` НЕ сохраняется — после `Save`+переоткрытия снова 1 (цвет сборки).
  Сохраняется цвет **операции** (`IEvolution`), тело его наследует. После установки обязателен
  `feat.Update()`, иначе значение не применяется. Компонент в сборке тоже можно красить (сохраняется).
- Слои 3D (`ILayer3D` + `IBody7.LayerNumber` + `IDocument3DManager.Update`) на отображение НЕ влияют —
  тупик, не использовать.
- `build_tube.py`: аргумент `--color RRGGBB` (переводится в BGR = `0x00BBGGRR`), функция
  `set_tube_color()` красит операцию (с retry: сразу после `SaveAsDetail` дерево детали ещё пустое,
  до 12 попыток с `RebuildDocument` + 0,2 с) и компонент, затем `RebuildDocument()` + `Save()` сборки.
- `pnevmotrubki_app.py`: список цветов `COLORS` (Синий/Красный/Зелёный/Оранжевый/Серый/Без цвета),
  выбранный код уходит в `--color`. Проверено через панель: трубка красная.
- Старый API `KOMPAS.Application.5` в v23 пустышка (`GetPart` → `None`, `IPart`/`IColorParam` не
  поддерживаются). Справка API — офлайн: `KOMPAS-3D v23\SDK\Help\KOMPAS_SDK_ru-RU.zip` (читать через zipfile).
- Временные скрипты проверок убраны в `_archive\_проверки\`.

## Проверенный рецепт (кратко)
- Касательные — только `SetVector` (верш. 0 → +a0, верш. 1 → −a1); `InvertVector` не сохраняется.
- SPCSection ставится **в документе самой детали**, эталонный XML без `fromSource`, затем `Close(1)`.
- Старые объекты СП: `ISpecificationBaseObject.SetSection(30)` + `desc.NeedRebuild = True` (см. `fix_sections.py`).
- Полный рецепт API — `промт_следующая_сессия.md`.

## Грабли
- `YandexDisk2.exe` откатывает `build_tube.py` к 16 367 Б — перед правками остановить клиент.
- Файловая песочница DSH ломает COM (Dispatch поднимает невидимый КОМПАС) — нужен полный доступ.
