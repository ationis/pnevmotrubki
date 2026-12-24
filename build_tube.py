# -*- coding: utf-8 -*-
"""Трубка по двум присоединительным точкам: два клика -> ось -> тело -> локальная деталь.

Запуск:  python build_tube.py           (клики по двум присоединительным точкам)
         python build_tube.py --auto    (без кликов: берёт первые две точки)
         python build_tube.py --auto --nosave   (только построить, деталь не создавать)
         python build_tube.py --diam 4.5   (из панели «Пневмотрубки»)

Строки, начинающиеся с "## ", панель показывает как подсказки.

Диаметр спрашивается в консоли, Enter = прошлый (хранится в tube_diam.txt);
--diam X задаёт диаметр сразу, --pause ждёт Enter в конце.

Как это устроено (всё проверено на живой сборке):
  * ось — ISpline3D в корне сборки, вершины привязаны к IConjunctivePoint,
    касательные по DirectionObject1 (у первого конца знак как у стрелки,
    у последнего — наоборот);
  * сечение — замкнутый 3D-сплайн (окружность радиуса D/2) в начале траектории;
  * плоскость — Planes3D.Add(21) (o3d_planePerpendicular), Edge = ось,
    Point = точка в начале оси;
  * эскиз на этой плоскости, окружность заводится в него через
    ISketch.AddProjectionOf(...) в режиме редактирования (рисовать 2D через
    IDrawingContainer/ksDocument2D в API7 нельзя — интерфейс не отдаётся);
  * тело — Evolutions.Add(46) (o3d_bossEvolution), Sketch + Edges = ось,
    OperationResult = 1 (новое тело, иначе пытается объединяться с готовым);
  * сечение ставится в ParamMax: именно там КОМПАС видит начало траектории;
  * упаковка — SaveAsDetail([ось, тело]), Local = True.
"""
import os
import sys
import time
import math
import atexit
import pythoncom
import win32com.client as wc
from win32com.client import CastTo, VARIANT

try:
    # В настоящей консоли Windows Python пишет через WriteConsoleW и кириллица
    # видна в любой кодировке; перекодировка нужна только при перенаправлении.
    if not sys.stdout.isatty():
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

def arg_value(name):
    """Значение аргумента вида --name value."""
    if name in sys.argv:
        i = sys.argv.index(name)
        if i + 1 < len(sys.argv):
            return sys.argv[i + 1]
    return None


AUTO = "--auto" in sys.argv
FORCE_ASSOC = "--assoc" in sys.argv     # проверка: вкладывать ось и в подсборке
NO_SAVE = "--nosave" in sys.argv
PAUSE = "--pause" in sys.argv
DIA_ARG = arg_value("--diam")
COLOR_ARG = arg_value("--color")     # RRGGBB; не задан — цвет не трогаем
POLL = 0.1
START = time.time()      # для замеров: p() печатает время от старта
LOGFILE_ARG = arg_value("--logfile")     # дублировать вывод в файл (для .exe)

# У windowed-.exe нет своей консоли: ошибки (в т.ч. SystemExit с текстом)
# писались в никуда. Направляем stderr в тот же файл, что читает панель.
if LOGFILE_ARG:
    try:
        sys.stderr = open(LOGFILE_ARG, "a", encoding="utf-8", buffering=1)
    except Exception:
        pass

HERE = os.environ.get("TUBE_HOME") or os.path.dirname(os.path.abspath(__file__))
DIAM_FILE = os.path.join(HERE, "tube_diam.txt")

PLANE_PERP = 21          # o3d_planePerpendicular
OBJ_EVOLUTION = 46       # o3d_bossEvolution
NEW_BODY = 1             # OperationResult: 1 = новое тело


def p(*a):
    text = "[%5.2f] %s" % (time.time() - START, " ".join(str(x) for x in a))
    try:
        if sys.stdout is not None:
            print(text, flush=True)
    except Exception:
        pass
    if LOGFILE_ARG:
        try:
            with open(LOGFILE_ARG, "a", encoding="utf-8") as f:
                f.write(text + "\n")
        except Exception:
            pass
    try:
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write("%s %s\n" % (time.strftime("%H:%M:%S"), text))
    except Exception:
        pass


LOG_FILE = os.path.join(HERE, "tube_build.log")


def logline(msg):
    """Короткий журнал прогонов: по нему видно, что было с деталью."""
    try:
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write("%s %s\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), msg))
    except Exception:
        pass


def cast(o, i):
    try:
        return CastTo(o, i)
    except Exception:
        return None


def attr(o, *names):
    for n in names:
        try:
            return getattr(o, n)
        except Exception:
            continue
    return None


def nums(r):
    return tuple(float(v) for v in r if not isinstance(v, bool))


def xyz(r):
    return nums(r)[-3:]


def fmt(v):
    return "(" + ", ".join("%.2f" % x for x in v) + ")"


def dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def cross(a, b):
    return (a[1] * b[2] - a[2] * b[1],
            a[2] * b[0] - a[0] * b[2],
            a[0] * b[1] - a[1] * b[0])


def norm(v):
    l = math.sqrt(dot(v, v))
    return tuple(c / l for c in v) if l > 1e-12 else (1.0, 0.0, 0.0)


def part_frame(part):
    """Начало и оси локальной системы детали в сборке.

    GetOrigin/GetVector отдают (код возврата, X, Y, Z), а GetVector(0..2) -
    уже единичные направления осей (вычитать начало не нужно).
    """
    pl = attr(part, "Placement")
    if pl is None:
        return None
    origin = tuple(float(v) for v in nums(pl.GetOrigin())[-3:])
    axes = [tuple(float(v) for v in nums(pl.GetVector(i))[-3:]) for i in (0, 1, 2)]
    return origin, axes


_TOP = None


def part_path(part):
    """Путь от корня сборки до детали.

    У деталей внутри подсборок Parent не отдаётся, поэтому путь ищем
    обходом дерева Parts от корня: Placement каждого уровня надо накопить.
    """
    target = obj_ref(part)
    if target is None or _TOP is None:
        return [part]

    def rec(p, path):
        if obj_ref(p) == target:
            return path + [p]
        ps = attr(p, "Parts")
        if ps is None:
            return None
        for i in range(ps.Count):
            r = rec(ps.Part(i), path + [p])
            if r is not None:
                return r
        return None

    return rec(_TOP, []) or [part]


def _levels(part):
    """Самые внутренние звенья цепочки: от детали к подсборкам (без корня)."""
    path = part_path(part)
    return path[1:] if len(path) > 1 else path


def cp_axis_world(cp):
    """Ось присоединительной точки (стрелка) в мировых координатах."""
    d = tuple(nums(cp.GetVector(1))[-3:])
    for part in reversed(_levels(cp.Part)):
        fr = part_frame(part)
        if fr is None:
            continue
        ax = fr[1]
        d = tuple(sum(d[i] * ax[i][j] for i in range(3)) for j in range(3))
    return d


def cp_world_pos(cp):
    """Положение присоединительной точки в мировых координатах."""
    p = (float(cp.X), float(cp.Y), float(cp.Z))
    for part in reversed(_levels(cp.Part)):
        fr = part_frame(part)
        if fr is None:
            continue
        o, ax = fr
        p = tuple(o[j] + sum(p[i] * ax[i][j] for i in range(3)) for j in range(3))
    return p


def click_curve_start(obj):
    """Начало вектора-стрелки, по которому кликнули (в координатах детали)."""
    mo = attr(cast(obj, "IModelObject1"), "MathObject")
    cur = cast(mo, "IMathCurve3D")
    if cur is None:
        return None
    try:
        g = cur.GetPoint(cur.ParamMin)
    except Exception:
        return None
    if not isinstance(g, (tuple, list)) or len(g) < 4 or not g[0]:
        return None
    return (float(g[1]), float(g[2]), float(g[3]))


def cp_list(obj):
    """Присоединительные точки, относящиеся к выделенному объекту.

    Если кликнули по самой точке - вернётся ровно она (сверяем по Reference,
    потому что имя у точки может быть пустым, а CastTo на не-точке иногда
    отдаёт мусор). Если выделена деталь - все её точки.
    """
    mo = cast(obj, "IModelObject")
    part = attr(mo, "Part") if mo is not None else None
    if part is None:
        return []
    cps = part_cps(part, 0)
    cp = cast(obj, "IConjunctivePoint")
    if cp is not None:
        ref = obj_ref(obj)
        if ref is not None and any(obj_ref(x) == ref for x in cps):
            return [cp]
    return cps


def part_cps(part, depth=0):
    """Присоединительные точки детали; если их нет - искать во вложенных.

    Фитинг часто вставлен подсборкой, и его точки лежат в дочерних деталях.
    """
    out = []
    a = cast(part, "IAuxiliaryGeomContainer")
    if a is not None:
        for i in range(a.ConjunctivePoints.Count):
            x = cast(a.ConjunctivePoints.Item(i), "IConjunctivePoint")
            if x is not None:
                out.append(x)
    if out or depth >= 3:
        return out
    ps = attr(part, "Parts")
    if ps is None:
        return out
    for i in range(ps.Count):
        out.extend(part_cps(ps.Part(i), depth + 1))
    return out


def point_of(obj):
    """Присоединительная точка по выделенному вектору (или самой точке).

    Клик по стрелке даёт объект-вектор, поэтому ищем точку, у которой
    DirectionObject1/DirectionObject2 совпадает с выделенным объектом.
    """
    cps = cp_list(obj)
    ref = obj_ref(obj)
    if ref is None or not cps:
        return None
    for c in cps:
        if obj_ref(c) == ref:
            return c
    for c in cps:
        for name in ("DirectionObject1", "DirectionObject2"):
            d = attr(c, name)
            if d is not None and obj_ref(d) == ref:
                return c
    # У стрелки в сборке свой Reference, поэтому точку ищем по геометрии:
    # начало стрелки совпадает с координатами точки.
    st = click_curve_start(obj)
    if st is not None:
        near, nd = None, 0.2
        for c in cps:
            q = (float(c.X), float(c.Y), float(c.Z))
            dv = math.sqrt(sum((st[k] - q[k]) ** 2 for k in range(3)))
            if dv < nd:
                near, nd = c, dv
        if near is not None:
            r = obj_ref(near)
            if r not in _REPORTED:
                _REPORTED.add(r)
                p("  стрелка %s -> деталь %r, %r %s (ref=%r)" % (
                    fmt(st), attr(attr(near, "Part"), "Name"), attr(near, "Name"),
                    fmt((float(near.X), float(near.Y), float(near.Z))), r))
            return near
    if len(cps) == 1:
        return cps[0]
    return None


def as_list(sel):
    if sel is None:
        return []
    if isinstance(sel, (tuple, list)):
        return list(sel)
    return [sel]


def obj_ref(o):
    for name in ("IModelObject", "IKompasAPIObject"):
        x = cast(o, name)
        r = attr(x, "Reference")
        if isinstance(r, int):
            return r
    return None


def log_sel(sel):
    """Диагностика: что реально попадает в SelectedObjects при клике."""
    try:
        with open(os.path.join(HERE, "sel.log"), "a", encoding="utf-8") as f:
            f.write("%s selected=%d\n" % (time.strftime("%H:%M:%S"), len(sel)))
            for o in sel:
                mo = cast(o, "IModelObject")
                cps = cp_list(o)
                f.write("    name=%r ref=%r type=%r cps=%d part=%r\n" % (
                    attr(mo, "Name"), attr(mo, "Reference"), attr(mo, "ModelObjectType"),
                    len(cps), attr(attr(mo, "Part") or o, "Name")))
    except Exception:
        pass


def select(sel_mgr, objs):
    """Подсветить объекты (жёлтым), как будто их выделили мышью."""
    objs = [o for o in objs if o is not None]
    if not objs:
        return
    try:
        sel_mgr.Select(VARIANT(pythoncom.VT_ARRAY | pythoncom.VT_DISPATCH, objs))
    except Exception as e:
        p("  (подсветка не удалась: %s)" % e)


def wait_click(doc, hint, skip=()):
    """Ждём выбор вектора присоединительной точки. skip - Reference уже взятых."""
    p("## " + hint)
    warned = False
    last = None
    while True:
        sel = as_list(doc.SelectionManager.SelectedObjects)
        key = tuple(obj_ref(o) for o in sel)
        if key != last:
            log_sel(sel)
            last = key
        if len(sel) == 1:
            cp = point_of(sel[0])
            if cp is None:
                if not warned:
                    p("  выделите вектор присоединительной точки (стрелку)")
                    warned = True
            elif obj_ref(cp) in skip:
                if not warned:
                    p("  этот вектор уже выбран, укажите другой")
                    warned = True
            else:
                return cp, sel[0]
        elif len(sel) > 1 and not warned:
            p("  выделено несколько объектов, оставьте один")
            warned = True
        time.sleep(POLL)


def finish():
    global _PAUSED
    p("## Готово")
    _PAUSED = True
    if PAUSE:
        try:
            input("Нажмите Enter, чтобы закрыть окно…")
        except Exception:
            pass
    raise SystemExit(0)


_PAUSED = False

# уже показанные в консоли точки: point_of() вызывается на каждом опросе
# выделения, поэтому печатать распознанную стрелку нужно только один раз.
_REPORTED = set()


def mates_count(q):
    mcs = attr(q, "MateConstraints")
    try:
        return int(attr(mcs, "Count") or 0)
    except Exception:
        return 0


def drop_detail_mates(app, part, q):
    """Удалить сопряжения внутри локальной детали.

    Возвращает (сколько осталось, пояснение). Сопряжения лежат в документе самой
    детали, поэтому его надо открыть (OpenSourceDocument) - обычный Delete по
    сопряжениям компонента ничего не делает. Закрываем с Close(1) (с сохранением
    правки в сборке), иначе удаление откатывается.
    """
    n = mates_count(q)
    if not n:
        return 0, "сопряжений нет"
    try:
        src = cast(q.OpenSourceDocument(q.GetOpenDocumentParam()),
                   "IKompasDocument3D")
    except Exception as e:
        return n, "документ детали не открылся: %s" % e
    if src is None:
        return n, "документ детали не открылся"
    err = None
    try:
        imcs = attr(cast(attr(src, "TopPart"), "IPart7"), "MateConstraints")
        cnt = int(attr(imcs, "Count") or 0)
        dead = [imcs.Item(i) for i in range(cnt)]
        dead = [m for m in dead if m is not None]
        if dead:
            cast(src, "IKompasDocument1").Delete(
                VARIANT(pythoncom.VT_ARRAY | pythoncom.VT_DISPATCH, dead))
    except Exception as e:
        err = e
    try:
        cast(src, "IKompasDocument").Close(1)     # 1 = сохранить правку
    except Exception as e:
        err = err or e
    if err is not None:
        return mates_count(q), "не удалось: %s" % err
    left = mates_count(q)
    return left, ("удалено %d" % (n - left) if left < n
                  else "не удалились (%d)" % left)


def _pause_on_exit():
    # --pause: не даём окну закрыться, даже если скрипт упал с сообщением.
    if PAUSE and not _PAUSED:
        try:
            input("Нажмите Enter, чтобы закрыть окно…")
        except Exception:
            pass


atexit.register(_pause_on_exit)


SPC_BLOCK = (
    '<property id="SPCSection" format="{$sectionName}">\n'
    '    <property id="sectionName" value="\u041f\u0440\u043e\u0447\u0438\u0435 \u0438\u0437\u0434\u0435\u043b\u0438\u044f" type="string" />\n'
    '    <property id="sectionNumb" value="30" type="int" />\n'
    '    <property id="subSectionNumb" value="0" type="int" />\n'
    '    <property id="addSectionNumb" value="0" type="int" />\n'
    '    <property id="addSecBlockNumb" value="0" type="int" />\n'
    '    <property id="nesSectionNumb" value="0" type="int" />\n'
    '    <property id="nesSecBlockNumb" value="0" type="int" />\n'
    '  </property>\n')


def set_spc_section(part, number=30):
    """Раздел спецификации "Прочие изделия" (номер 30) через IPropertyKeeper.

    Ставить надо В ДОКУМЕНТЕ САМОЙ ДЕТАЛИ и сохранять его: в сборке свойство
    SPCSection - это ссылка (fromSource="true") на свойство документа-источника,
    запись в прокси-объект теряет дочерние узлы.
    """
    src = None
    try:
        src = cast(part.OpenSourceDocument(part.GetOpenDocumentParam()),
                   "IKompasDocument3D")
        if src is None:
            return "документ детали не открылся"
        pk = cast(src.TopPart, "IPropertyKeeper")
        xml = pk.Properties
        if not isinstance(xml, str) or "</infObject>" not in xml:
            return "нет XML свойств"
        # старый блок (в т.ч. пустая ссылка fromSource) вырезаем целиком
        k = xml.find('<property id="SPCSection"')
        if k >= 0:
            e = xml.find("</property>", k)
            if e < 0:
                return "не разобрал старый SPCSection"
            xml = xml[:k] + xml[e + len("</property>"):]
        block = SPC_BLOCK.replace('value="30"', 'value="%d"' % number)
        pk.Properties = xml.replace("</infObject>", block + "</infObject>", 1)
        got = cast(src.TopPart, "IPropertyKeeper").Properties
        if 'sectionNumb" value="%d"' % number not in got:
            return "не сохранилось в детали"
        return "ок (%d)" % number
    except Exception as e:
        return "ошибка: %s" % e
    finally:
        if src is not None:
            try:
                cast(src, "IKompasDocument").Close(1)   # 1 = сохранить правку
            except Exception as e:
                p("  (документ детали не закрылся: %s)" % e)


COLOR_LAYER = "Цвет трубки"
USE_COLOR_OUR = 0        # useColorOur: собственный цвет объекта
_BODY_COLLECTIONS = ("Evolutions", "Extrusions", "Lofts", "Rotateds",
                     "Booleans", "UnionsComponents", "Ribs", "Shells",
                     "Holes3D", "Fillets", "Chamfers")


def _bodies_of(mc):
    """Пары (операция, тело) документа детали (через ResultBodies фич)."""
    out = []
    for cname in _BODY_COLLECTIONS:
        coll = attr(mc, cname)
        if coll is None:
            continue
        try:
            n = coll.Count
        except Exception:
            continue
        for i in range(n):
            try:
                feat = coll.Item(i)
            except Exception:
                continue
            try:
                rb = cast(cast(feat, "IFeature7"), "IFeature7").ResultBodies
            except Exception:
                continue
            if rb is None:
                continue
            if isinstance(rb, (list, tuple)):
                items = list(rb)
            else:
                try:
                    items = [rb.Item(i) for i in range(rb.Count)]
                except Exception:
                    items = [rb]
            for it in items:
                b = cast(it, "IBody7")
                if b is not None:
                    out.append((feat, b))
    return out


def set_tube_color(part, rgb):
    """Цвет трубки: у IBody7 есть доп. интерфейс IColorParam7 (UseColor/Color)."""
    if not rgb:
        return "не задан"
    src = None
    try:
        done = 0
        # 1) тела в документе самой детали
        src = cast(part.OpenSourceDocument(part.GetOpenDocumentParam()),
                   "IKompasDocument3D")
        if src is None:
            return "документ детали не открылся"
        # сразу после SaveAsDetail дерево детали может быть ещё не построено
        pairs = []
        for _ in range(12):
            try:
                src.RebuildDocument()
            except Exception:
                pass
            pairs = _bodies_of(cast(src.TopPart, "IModelContainer"))
            if pairs:
                break
            time.sleep(0.2)
        for feat, b in pairs:
            for obj in (feat, b):
                cp = cast(obj, "IColorParam7")
                if cp is None:
                    continue
                cp.UseColor = USE_COLOR_OUR
                cp.Color = rgb
            try:
                feat.Update()          # без Update цвет не пишется в модель
            except Exception:
                pass
            done += 1
        # за собой убираем слой из прошлой версии (цвет шёл через слой)
        d31 = cast(src, "IKompasDocument3D1")
        if d31 is not None:
            try:
                layers = d31.Document3DManager.Layers3D
                for i in range(layers.Count, 0, -1):
                    l = layers.Layer3DByNumber(i)
                    if l is not None and attr(l, "Name") == COLOR_LAYER:
                        l.Delete()
            except Exception:
                pass
        cast(src, "IKompasDocument3D").RebuildDocument()
        src.Save()
        # 2) сам компонент в сборке
        try:
            cpc = cast(part, "IColorParam7")
            if cpc is not None:
                cpc.UseColor = USE_COLOR_OUR
                cpc.Color = rgb
        except Exception:
            pass
        return "тел: %d" % done
    except Exception as e:
        return "ошибка: %s" % e
    finally:
        if src is not None:
            try:
                cast(src, "IKompasDocument").Close(1)
            except Exception:
                pass


def ask_diameter():
    last = 6.0
    try:
        with open(DIAM_FILE, "r", encoding="utf-8") as f:
            last = float(f.read().strip())
    except Exception:
        pass
    if DIA_ARG is not None:
        try:
            d = float(DIA_ARG.replace(",", "."))
        except ValueError:
            raise SystemExit("--diam: не число: %r" % DIA_ARG)
        if d <= 0:
            raise SystemExit("диаметр должен быть больше нуля")
        try:
            with open(DIAM_FILE, "w", encoding="utf-8") as f:
                f.write("%.2f" % d)
        except Exception:
            pass
        p("диаметр: %.2f мм" % d)
        return d
    if AUTO:
        p("диаметр: %.2f мм (авто-режим)" % last)
        return last
    try:
        s = input("Наружный диаметр трубки, мм [%.2f]: " % last).strip().replace(",", ".")
    except EOFError:
        s = ""
    d = last
    if s:
        try:
            d = float(s)
        except ValueError:
            p("  не понял %r, беру %.2f" % (s, last))
    if d <= 0:
        raise SystemExit("диаметр должен быть больше нуля")
    try:
        with open(DIAM_FILE, "w", encoding="utf-8") as f:
            f.write("%.2f" % d)
    except Exception:
        pass
    return d


def connect_app():
    """Подключиться к УЖЕ запущенному КОМПАСу.

    Если живой КОМПАС не отвечает на COM, Dispatch поднимает невидимый пустой
    экземпляр: он висит в памяти, держит файлы и мешает закрыть КОМПАС. Такой
    экземпляр гасим и честно сообщаем об ошибке.
    """
    # В .exe (frozen) COM-квартира иногда не инициализируется сама —
    # без этого GetActiveObject падает и Dispatch поднимает пустой КОМПАС.
    try:
        pythoncom.CoInitialize()
    except Exception:
        pass

    app = None
    fresh = False
    err1 = None
    for attempt in (0, 1, 2):
        try:
            app = wc.GetActiveObject("Kompas.Application.7")
            break
        except Exception as e:
            app = None
            err1 = repr(e)
            time.sleep(0.7)
    if app is None:
        app = wc.Dispatch("Kompas.Application.7")
        fresh = True
    try:
        ndocs = app.Documents.Count
    except Exception:
        ndocs = 0
    if fresh and ndocs == 0:
        try:
            app.Quit()
        except Exception:
            pass
        raise SystemExit(
            "КОМПАС не отвечает на COM (запустился пустой невидимый экземпляр).\n"
            "Закройте окно КОМПАСа (если не закрывается - снимите процесс "
            "KOMPAS в диспетчере задач) и запустите заново.\n"
            "Детали: %s" % err1)
    return app


app = connect_app()

if "--ping" in sys.argv:
    p("OK: связь с КОМПАСом есть, документов: %d" % app.Documents.Count)
    sys.exit(0)

doc = cast(app.ActiveDocument, "IKompasDocument3D")
if doc is None:
    # окно могло потерять фокус: берём последний открытый 3D-документ
    for i in range(app.Documents.Count):
        d = app.Documents.Item(i)
        if d is not None and d.DocumentType in (4, 5):
            doc = cast(d, "IKompasDocument3D")
    if doc is None:
        raise SystemExit("Активный документ — не 3D-модель")
p("Документ: %r" % doc.Name)
top7 = doc.TopPart
_TOP = top7
aux = cast(top7, "IAuxiliaryGeomContainer")
mc = cast(top7, "IModelContainer")

diameter = ask_diameter()
radius = diameter / 2.0

if AUTO:
    cps = []
    for i in range(top7.Parts.Count):
        cps.extend(part_cps(top7.Parts.Part(i), 0))
    # точки без вектора (стрелки) для построения не годятся
    with_dir = [c for c in cps if attr(c, "DirectionObject1") is not None]
    if len(with_dir) >= 2:
        cps = with_dir
    if len(cps) < 2:
        raise SystemExit("не нашёл две присоединительные точки")
    pos = [cp_world_pos(c) for c in cps]
    best, pair = -1.0, None
    for i in range(len(cps)):
        for j in range(i + 1, len(cps)):
            d = math.sqrt(dot(tuple(pos[i][k] - pos[j][k] for k in range(3)),
                              tuple(pos[i][k] - pos[j][k] for k in range(3))))
            if d > best:
                best, pair = d, (i, j)
    cp0, cp1 = cps[pair[0]], cps[pair[1]]
    p("авто: точек %d, взяты самые далёкие (%.2f мм):" % (len(cps), best))
    p("  %r %s" % (attr(cp0, "Name"), fmt(pos[pair[0]])))
    p("  %r %s" % (attr(cp1, "Name"), fmt(pos[pair[1]])))
else:
    sel_mgr = doc.SelectionManager
    doc.SelectionManager.UnselectAll()
    for _ in range(50):
        if not as_list(doc.SelectionManager.SelectedObjects):
            break
        time.sleep(POLL)
    cp0, picked0 = wait_click(doc, "Укажите первую присоединительную точку")
    # подсветку первого не снимаем: так видно, что уже выбрано;
    # второй клик КОМПАС сам заменит выделение
    cp1, picked1 = wait_click(doc, "Укажите вторую присоединительную точку",
                              skip={obj_ref(cp0)})
    select(sel_mgr, [picked0, picked1])      # подсветить оба

p("  точка 1: %r %s деталь=%r" % (
    cp0.Name, fmt((float(cp0.X), float(cp0.Y), float(cp0.Z))), attr(cp0.Part, "Name")))
p("  точка 2: %r %s деталь=%r" % (
    cp1.Name, fmt((float(cp1.X), float(cp1.Y), float(cp1.Z))), attr(cp1.Part, "Name")))

pos0, pos1 = cp_world_pos(cp0), cp_world_pos(cp1)
span0 = math.sqrt(sum((pos0[k] - pos1[k]) ** 2 for k in range(3)))
p("  в мире: %s и %s, расстояние %.2f мм" % (fmt(pos0), fmt(pos1), span0))
logline("pair %s -> %s span=%.2f D=%.2f" % (fmt(pos0), fmt(pos1), span0, diameter))
if span0 < 0.5:
    raise SystemExit("обе стрелки дали одну и ту же точку (%s)" % fmt(pos0))

# --- ось
# КОМПАС считает началом траектории ParamMax, то есть вершину второго клика:
# там же ставим плоскость и сечение, иначе трубка уезжает с кривой.
order = [cp0, cp1]

# длина касательных - под расстояние между точками (иначе на коротком
# пролёте кривая раздувается на сотни мм)
p0, p1 = cp_world_pos(cp0), cp_world_pos(cp1)
span = math.sqrt(sum((p0[i] - p1[i]) ** 2 for i in range(3)))
TAN_LEN = max(diameter * 2.0, min(300.0, span * 2.0))
p("пролёт %.2f мм, длина касательных %.2f мм" % (span, TAN_LEN))

sp = cast(aux.Splines3D.Add(), "ISpline3D")
sp.Flush()
sp.BuildingType = 1
sp.Closed = False
for k in range(2):
    v = cast(sp.AddVertex(k), "ICurveVertexParam")
    v.SetParamVertex(0.0, 0.0, 0.0, 1.0)
    v.Update()
sp.Update()
for k, cp in enumerate(order):
    v = cast(sp.VertexParams(k), "ICurveVertexParam")
    v.AssociationVertex = cp
    v.Update()
    sp.SetSplineTransitionType(k, 1)
    # Касательные только через SetVector: SetVectorDirectionObject + InvertVector
    # не сохраняется в модели, после RebuildDocument знак сбрасывается.
    # Правило знаков (проверено замерами): вершина 0 -> +a0, вершина 1 -> -a1.
    aw = cp_axis_world(cp)
    sgn = 1.0 if k == 0 else -1.0
    sp.SetVector(k, 0, sgn * aw[0], sgn * aw[1], sgn * aw[2])
    sp.SetTangentVectorLenght(k, TAN_LEN)
    sp.Update()
sp.Update()

math_curve = cast(cast(sp, "IModelObject1").MathObject, "IMathCurve3D")
length = float(math_curve.GetMetricLength(math_curve.ParamMin, math_curve.ParamMax))
p("ось: %r длина=%.2f мм" % (sp.Name, length))

# --- плоскость в начале оси: опорные объекты - ось и присоединительная точка,
#     поэтому она (а с ней и эскиз) едет за присоединительной точкой
plane = cast(aux.Planes3D.Add(PLANE_PERP), "IPlane3DPerpendicularByEdge")
plane.Edge = sp
plane.Point = cast(cp1, "IModelObject")
plane.Update()
p("плоскость Valid=%r" % plane.Valid)
if not plane.Valid:
    raise SystemExit("плоскость не построилась")

# --- сечение: 3D-дуга, построенная В самой плоскости (значит ассоциативна ей)
arc = cast(aux.Arcs3D.Add(), "IArc3D")
arc.BuildingType = 1                     # ksArc3DByCentre
arc.BuildingObject = cast(plane, "IModelObject")
arc.SetAssociationObject(0, cast(cp1, "IModelObject"))   # центр - на присоединительной точке
arc.Radius = radius
arc.Angle1 = 0.0
arc.Angle2 = 2.0 * math.pi
arc.Closed = True
arc.Update()
p("сечение: %r Valid=%r радиус=%.2f" % (arc.Name, arc.Valid, arc.Radius))

sk = cast(mc.Sketchs.Add(), "ISketch")
sk.Plane = plane
sk.Update()
frag = sk.BeginEdit()
try:
    made = sk.AddProjectionOf(cast(arc, "IModelObject"))
    p("  проекция сечения в эскиз: %d объект(ов)" % (len(made) if made else 0))
finally:
    sk.EndEdit()
sk.Update()
p("эскиз %r Valid=%r" % (sk.Name, sk.Valid))

# --- тело по траектории
evo = cast(mc.Evolutions.Add(OBJ_EVOLUTION), "IEvolution")
evo.Sketch = sk
evo.Edges = VARIANT(pythoncom.VT_ARRAY | pythoncom.VT_DISPATCH, [sp])
evo.OperationResult = NEW_BODY
evo.Update()
body = cast(attr(cast(evo, "IFeature7"), "ResultBodies"), "IBody7")
p("тело: %r Valid=%r IsSolid=%r" % (
    evo.Name, evo.Valid, attr(body, "IsSolid")))
if not evo.Valid or body is None:
    raise SystemExit("тело не построилось: %.2f мм в этот гиб не пролезает?" % diameter)

if NO_SAVE:
    p("(--nosave: деталь не создаю)")
    finish()

# --- локальная деталь
doc.SelectionManager.UnselectAll()          # снимаем подсветку, чтобы не мешала
doc1 = cast(doc, "IKompasDocument1")
param = cast(doc1.GetInterface(13172), "ISaveAsDetailParam")
param.Local = True
param.Name = "Трубка D%.2f L%.2f" % (diameter, length)
param.Marking = ""
param.SaveInitialObjects = False
# Если точка лежит в детали внутри подсборки, КОМПАС не может вложить её
# привязку в локальную деталь: ось и дуга становятся невалидными (красные в
# дереве). В этом случае в деталь кладём только эскиз и тело - они валидны.
# Вложенность больше не мешает: проверено на «Сборка c подсборкой» - ось с
# привязками к точкам внутри подсборок кладётся в деталь нормально, и трубка
# перестраивается при сдвиге подсборки. Старое поведение - флаг --noassoc.
nested = False
if "--noassoc" in sys.argv:
    nested = len(part_path(cp0.Part)) > 2 or len(part_path(cp1.Part)) > 2
if nested:
    p("  точка в подсборке: ось/плоскость/дуга в деталь не кладём")
    payload = [sk, body]
else:
    payload = [sp, plane, arc, sk, body]
# SaveInitialObjects=False: после создания детали КОМПАС удаляет из сборки
# переданные объекты.
objects = VARIANT(pythoncom.VT_ARRAY | pythoncom.VT_DISPATCH, payload)
part = top7.Parts.SaveAsDetail(objects, param)
q = cast(part, "IPart7")
p("создана деталь: %r IsLocal=%r" % (q.Name, q.IsLocal))
p("  раздел спецификации: %s" % set_spc_section(q))
left, why = drop_detail_mates(app, part, q)
p("  сопряжения в детали: %s" % why)
if left:
    p("  ВНИМАНИЕ: в детали осталось сопряжений: %d" % left)
# То, что не передавалось в деталь, остаётся в сборке мусором - убираем.
# Удаляем ДО покраски и перестроения: иначе сборка перестраивается дважды.
try:
    rest = [sp, plane, arc] if nested else [sk]
    doc1.Delete(VARIANT(pythoncom.VT_ARRAY | pythoncom.VT_DISPATCH, rest))
    p("  лишнее убрано из сборки: %d" % len(rest))
except Exception as e:
    p("  убрать лишнее не удалось: %s" % e)

if COLOR_ARG:
    try:
        rgb = int(COLOR_ARG.lstrip("#"), 16)
        bgr = ((rgb & 0xFF) << 16) | (rgb & 0xFF00) | ((rgb >> 16) & 0xFF)
    except Exception:
        bgr = 0
    p("  цвет: %s" % (set_tube_color(q, bgr) if bgr else "не разобрал --color %r" % COLOR_ARG))
    try:
        doc.RebuildDocument()
        doc.Save()
        p("  сборка перестроена и сохранена")
    except Exception as e:
        p("  сборка не перестроилась: %s" % e)

# Ничего внутри детали не чистим: с "без истории" туда попадает только
# компонента в дереве сборки.
logline("detail %r ok" % q.Name)
finish()
