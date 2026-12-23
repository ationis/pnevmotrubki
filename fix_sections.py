# -*- coding: utf-8 -*-
"""Переставить объекты спецификации «Трубка …» в раздел «Прочие изделия» (30).

Свойство SPCSection у детали действует только в момент появления объекта в СП;
уже созданные объекты раздел сами не меняют — правим через
ISpecificationDescription.GetSpecificationObjectsForGeom + SetSection.

Запуск: python fix_sections.py   (на открытой сборке; сборку потом сохранить)
"""
import io
import win32com.client as wc
from win32com.client import CastTo

SECTION = 30
PREFIX = "Трубка"

log = io.open("fix_sections.log", "w", encoding="utf-8")

app = wc.Dispatch("Kompas.Application.7")
doc = None
for i in range(app.Documents.Count):
    d = app.Documents.Item(i)
    if d is not None and d.DocumentType == 5:
        doc = CastTo(d, "IKompasDocument3D")
log.write("сборка: %r\n" % doc.Name)

desc = doc.SpecificationDescriptions.Item(0)
moved = 0
for i in range(doc.TopPart.Parts.Count):
    p = doc.TopPart.Parts.Part(i)
    if p is None or not p.Name.startswith(PREFIX):
        continue
    try:
        objs = desc.GetSpecificationObjectsForGeom(p, 0, 0)
    except Exception as e:
        log.write("%r: ошибка поиска в СП: %s\n" % (p.Name, e))
        continue
    if objs is None:
        log.write("%r: в СП не найдена (обновите спецификацию)\n" % p.Name)
        continue
    if not isinstance(objs, (tuple, list)):
        objs = [objs]
    for o in objs:
        if o is None:
            continue
        if o.Section == SECTION:
            log.write("%r: уже в %d\n" % (p.Name, SECTION))
            continue
        CastTo(o, "ISpecificationBaseObject").SetSection(SECTION)
        CastTo(o, "ISpecificationBaseObject").Update()
        log.write("%r: раздел -> %s\n" % (p.Name, o.Section))
        moved += 1

desc.NeedRebuild = True
desc.Update()
log.write("переставлено: %d (не забудьте сохранить сборку)\n" % moved)
log.close()
print("переставлено:", moved)
