# -*- coding: utf-8 -*-
"""СКВОЗНАЯ НУМЕРАЦИЯ ЭЛЕМЕНТОВ АРСЕНАЛА (просьба пользователя 23.10.2026).

Он называет номера: «в этом ролике беру такой-то и такой-то». Поэтому номер
обязан быть УСТОЙЧИВЫМ: один раз присвоили — он закреплён за элементом
навсегда, а новая позиция получает следующий свободный, даже если встала в
середину каталога. Переназначать номера нельзя: его записи сразу станут
ложными.

    python3 number_catalog.py            # проставить недостающие, показать карту
    python3 number_catalog.py --map      # только показать карту
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
CATALOG = os.path.join(HERE, "catalog.json")


def main():
    only_map = "--map" in sys.argv
    cat = json.load(open(CATALOG, encoding="utf-8"))
    secs = cat["sections"]
    used = {x["no"] for s in secs for x in s["items"] if isinstance(x.get("no"), int)}
    # номера снятых позиций НИКОМУ не достаются: он называет их вслух, и
    # «77» не должно в один день значить Ken Burns, а в другой — что-то ещё
    used |= set(cat.get("retired_numbers") or [])
    # раздел-норма («база») номеров не имеет: отдельными элементами не считается
    secs = [s for s in secs if s.get("kind") != "base"]
    nxt = 1
    added = 0
    for s in secs:
        for x in s["items"]:
            if isinstance(x.get("no"), int):
                continue
            if only_map:
                continue
            while nxt in used:
                nxt += 1
            x["no"] = nxt
            used.add(nxt)
            added += 1
    if added:
        json.dump(cat, open(CATALOG, "w", encoding="utf-8"),
                  ensure_ascii=False, indent=1)
    for s in secs:
        print(f"\n== {s.get('title','?')}")
        for x in s["items"]:
            print(f"  {x.get('no','--'):>3}  {x['name']}")
    print(f"\nвсего позиций: {sum(len(s['items']) for s in secs)}; "
          f"присвоено сейчас: {added}")


if __name__ == "__main__":
    main()
