# -*- coding: utf-8 -*-
"""Проверка: перестраивается ли трубка (ось в детали) при сдвиге подсборки."""
import os
import sys

import win32com.client as w

HERE = os.path.dirname(os.path.abspath(__file__))
ASM = os.path.join(HERE, "Сборка c подсборкой.a3d")
SHIFT = 60.0


def cast(o, n):
    return w.CastTo(o, n)


def tube_len(comp):
    """Длина оси трубки: сплайн в документе детали."""
    p7 = cast(comp, "IPart7")
    src = cast(p7.OpenSourceDocument(p7.GetOpenDocumentParam()), "IKompasDocument3D")
    aux = cast(src.TopPart, "IAuxiliaryGeomContainer")
    n = aux.Splines3D.Count
    out = None
    if n:
        sp = cast(aux.Splines3D.Item(0), "ISpline3D")
        mc = cast(cast(sp, "IModelObject1").MathObject, "IMathCurve3D")
        out = float(mc.GetMetricLength(mc.ParamMin, mc.ParamMax))
    cast(src, "IKompasDocument").Close(0)
    return n, out


def main():
    app = w.GetActiveObject("Kompas.Application.7")
    doc = app.Documents.Open(ASM, False, False)
    d3 = cast(doc, "IKompasDocument3D")
    top = d3.TopPart
    tube = None
    subs = []
    for c in top.Parts:
        if "Трубка" in c.Name:
            tube = c
        else:
            subs.append(c)
    print("трубка:", tube.Name if tube else None, "| подсборок:", len(subs))
    if tube is None or not subs:
        print("нечего проверять")
        return
    n, before = tube_len(tube)
    print("осей в детали: %d, длина до: %r" % (n, before))
    sub = subs[0]
    print("сдвигаю:", sub.Name)
    part = cast(sub, "IPart7")
    part.Fixed = False
    pl = part.Placement
    code, x, y, z = pl.GetOrigin()
    pl.SetOrigin(x + SHIFT, y, z)
    part.UpdatePlacement(True)
    d3.RebuildDocument()
    doc.Save()
    n2, after = tube_len(tube)
    print("длина после сдвига на %.1f мм: %r" % (SHIFT, after))
    if before and after:
        print("изменение: %.2f мм" % (after - before))
    # вернуть на место
    pl.SetOrigin(x, y, z)
    part.UpdatePlacement(True)
    part.Fixed = True
    d3.RebuildDocument()
    doc.Save()
    n3, back = tube_len(tube)
    print("после возврата: %r" % (back,))


if __name__ == "__main__":
    main()
