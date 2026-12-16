#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""НЕ ИСПОЛЬЗОВАТЬ ДЛЯ ФИНАЛЬНОЙ УПАКОВКИ ДВУХ КАНАЛОВ — ОШИБКА 22.11.

Первая попытка (этот файл) была буквальным клоном: тот же текст один в
один на оба канала. Его прямые слова по этому результату: «не ровно тот
же набор... это должен быть другой набор, но на ту же тему, другими
словами, как рерайт какой-то». Один к одному — запрещено (дубликат
описания/заголовков на двух каналах), не только дорого по агенту.

Верно: второй канал получает ПЕРЕСКАЗ (другие слова, та же тема) —
22.11 сделан вручную в основном потоке координатора (без похода к
дешёвому субагенту: именованных дешёвых агентов под эту задачу нет,
безымянный субагент запрещён — see СМЕНА.md "субагенты по имени").
Держать этот файл как заготовку/напоминание о мине, не как рабочий
инструмент, пока прямого похода к агенту за вторым вариантом (в
одном вызове с первым) не реализовано в `upakovka.py`.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import upakovka as U  # noqa: E402


def klon(donor_folder, klon_folder, klon_канал=""):
    src = os.path.join(donor_folder, "УПАКОВКА.json")
    if not os.path.isfile(src):
        print("  ✗ нет УПАКОВКА.json у донора: %s" % donor_folder)
        return False
    data = dict(json.load(open(src, encoding="utf-8")))
    ch = klon_канал or U.channel_of(klon_folder) or data.get("канал", "")
    title = os.path.basename(klon_folder.rstrip(os.sep))
    data["канал"], data["тема"], data["папка"] = ch, title, klon_folder

    os.makedirs(klon_folder, exist_ok=True)
    json.dump(data, open(os.path.join(klon_folder, "УПАКОВКА.json"), "w",
                         encoding="utf-8"), ensure_ascii=False, indent=1)
    L = ["КАНАЛ: %s" % ch, "ТЕМА: %s" % title, "", "ОПИСАНИЕ", "-" * 60,
         data["описание"], "", "ЗАГОЛОВКИ", "-" * 60]
    L += ["%2d. %s" % (i + 1, t) for i, t in enumerate(data.get("заголовки", []))]
    L += ["", "НАДПИСИ НА ПРЕВЬЮ", "-" * 60]
    L += ["%2d. %s" % (i + 1, t) for i, t in enumerate(data.get("надписи", []))]
    if data.get("паттерн"):
        L += ["", "ПАТТЕРН: " + data["паттерн"]]
    open(os.path.join(klon_folder, "УПАКОВКА.txt"), "w",
         encoding="utf-8").write("\n".join(L))
    U.write_zhurnal(klon_folder, data)
    print("  ✓ клон %s ← %s (описание %d знаков, заголовков %d, надписей %d)"
          % (ch, donor_folder, len(data["описание"]),
             len(data.get("заголовки", [])), len(data.get("надписи", []))))
    return True


def main():
    import argparse
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("донор")
    ap.add_argument("клон")
    ap.add_argument("--канал", default="", help="имя канала клона, иначе по пути")
    a = ap.parse_args()
    ok = klon(os.path.abspath(a.донор), os.path.abspath(a.клон), a.канал)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
