#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ПРОВЕРКА НАДПИСЕЙ НА ЭЛЕМЕНТАХ АРСЕНАЛА — обязательная перед отрисовкой.

Повод (user, 26.10.2026, ловил сам, сцена за сценой): «слово "Киев" ушло за
экран», «одни обрубки слов», «где проверка?». Две РАЗНЫЕ болезни, и лечатся
они по-разному:

1. ПЕРЕПОЛНЕНИЕ. Часть элементов рисует текст ОДНОЙ СТРОКОЙ без переноса
   (`kicker_overlay` — x=160, F_HEAD 29; `trailer_title` — x=260, F_HEAD
   112 с разрядкой; `bullets` — MARGIN_L, без wrap). Ёмкость у них не в
   знаках, а в ПИКСЕЛЯХ: 110 знаков в кикере это 2275 px при доступных
   1700. Поэтому лимит считается шрифтом, а не длиной строки.
2. ОБРУБКИ. Если резать текст по числу знаков, получается «В КОТОРОМ
   МОСКВА И КИЕВ МОГУТ РАЗОЙТИСЬ, НЕ ПР». Фразу резать НЕЛЬЗЯ вообще:
   берём ЦЕЛОЕ предложение, которое влезает; не влезает ни одно — надписи
   на этом элементе не будет.

Использование:
    python3 fit_text.py <папка с заданиями>        # проверить, exit 1 при браке
    python3 fit_text.py <папка> --fix <scenes.json>  # подобрать целые фразы

Проверяет только то, что ЭЛЕМЕНТ РЕАЛЬНО РИСУЕТ: поля и их шрифты взяты из
кода элементов, а не из головы. Элемент, которого нет в таблице, пропускается
с предупреждением — лучше честно сказать «не знаю», чем молча пропустить.
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import style_cards as sc  # noqa: E402

W = 1920

# вид → поле → (шрифт, кегль, разрядка, доступная ширина в px, переносит ли)
# ширина = W минус левый отступ минус правое поле, по коду самих элементов
SPECS = {
    "style_cards.attrib_frame": {"text": ("F_HEAD", 29, 4, W - 160 - 60, False),
                                 "sub": ("MONO", 23, 0, W - 160 - 60, False)},
    "style_cards.lower_third":  {"words": ("F_HEAD", 29, 4, W - 160 - 60, False)},
    "cinematic.trailer_title":  {"title": ("F_HEAD", 112, 16, W - 260 - 60, False),
                                 "sub": ("MONO", 34, 10, W - 266 - 60, False)},
    "cinematic.depth_of_field": {"title": ("F_HEAD", 52, 0, W - 150 - 60, False),
                                 "sub": ("F_HEAD", 30, 0, W - 150 - 60, False)},
    "cinematic.battle_flashback": {"title": ("F_HEAD", 52, 0, W - 150 - 60, False),
                                   "subtitle": ("F_HEAD", 30, 0, W - 150 - 60, False)},
    "film.film_single":   {"title": ("F_HEAD", 52, 0, W - 150 - 60, False),
                           "sub": ("F_HEAD", 30, 0, W - 150 - 60, False)},
    "film.film_newsreel": {"title": ("F_HEAD", 52, 0, W - 150 - 60, False),
                           "sub": ("F_HEAD", 30, 0, W - 150 - 60, False)},
    "film.film_strip":    {"title": ("F_HEAD", 52, 0, W - 150 - 60, False)},
    # КЕГЛЬ БЫЛ ЗАНИЖЕН ВДВОЕ (найдено 27.10 кропом): в таблице стояло 34, а
    # `bullets` рисует пункты F_HEAD 72 от MARGIN_L=264 и БЕЗ переноса. Из-за
    # этого проверка пропускала строки вдвое длиннее ёмкости — и это корень
    # жалобы 26.10 «одни обрубки слов»: сам элемент обрезал их по краю кадра.
    "style_cards.bullets": {"items*": ("F_HEAD", 72, 0, W - 264 - 60, False),
                            "kick": ("F_HEAD", 26, 5, W - 300 - 60, False),
                            "note": ("MONO", 30, 0, W - 264 - 60, False)},
    # ТОЖЕ БЫЛО ЗАНИЖЕНО (27.10): имя рисуется F_ALT 76 в разрядку 4, а не
    # F_HEAD 54; факты — MONO 31, не 28. Текст начинается при tx = 236+468+96
    # = 800, значит ёмкость 1920-800-60 = 1060 px, а не 1220.
    "style_cards.person": {"name": ("F_ALT", 76, 4, W - 800 - 60, False),
                           "facts*": ("MONO", 31, 0, W - 800 - 60, False)},
    # ДОБАВЛЕНО 27.10 (вкладка «Арсенал»): до этого дня ни один графический
    # вид в таблице не стоял, и проверка на них печатала «проверить нечем»,
    # а итог — «БРАК В НАДПИСЯХ: 0». То есть правило «ширину меряем шрифтом»
    # на картах, хронологии, расстановке сил, досье, полосе и ленте
    # не выполнялось ничем. Ёмкости сняты с кода элементов:
    #   charts._head/_foot — title F_HEAD 64 от MARGIN_L, note MONO 29;
    #   timeline/forces — title F_HEAD 64 от MARGIN_L до W-300;
    #   forces — who F_ALT 44 и want MONO 28 (кегль падает при 5+ строках);
    #   dossier — бумага 1180 px от x=70, case MONO 34, строки MONO 28;
    #   tape_canvas — шапка от x=180, mark F_HEAD 72, текст переносится по step-90;
    #   page_canvas и poster переносят сами (_wrap) — проверяем целостность фразы.
    "charts.cartogram": {"title": ("F_HEAD", 64, 0, W - 264 - 60, False),
                         "kick": ("F_HEAD", 26, 5, W - 264 - 60, False),
                         "note": ("MONO", 29, 0, W - 264 - 60, False)},
    "charts.gantt":     {"title": ("F_HEAD", 64, 0, W - 264 - 60, False),
                         "kick": ("F_HEAD", 26, 5, W - 264 - 60, False),
                         "note": ("MONO", 29, 0, W - 264 - 60, False)},
    "style_cards.timeline": {"title": ("F_HEAD", 64, 0, W - 264 - 300, False),
                             "kick": ("F_HEAD", 26, 5, W - 264 - 60, False),
                             "note": ("MONO", 29, 0, W - 264 - 60, False),
                             "events[].mark": ("MONO", 27, 0, 300, False)},
    "style_cards.forces": {"title": ("F_HEAD", 64, 0, W - 264 - 300, False),
                           "kick": ("F_HEAD", 26, 5, W - 264 - 60, False),
                           "note": ("MONO", 27, 0, W - 264 - 60, False),
                           # кегль у forces ПЛАВАЮЩИЙ (50/44/38/32 по числу
                           # строк). Берём САМЫЙ КРУПНЫЙ случай — 3 строки:
                           # иначе карточка на три стороны проходит проверку
                           # и обрезается в кадре.
                           "rows[].who": ("F_ALT", 50, 3, W - 264 - 300, False),
                           "rows[].want": ("MONO", 31, 0, W - 264 - 300, False)},
    "cinematic.dossier": {"case": ("MONO", 34, 0, 1070, False),
                          "rows*": ("MONO", 28, 0, 1070, False),
                          "title": ("F_HEAD", 29, 4, W - 160 - 60, False),
                          "sub": ("MONO", 23, 0, W - 160 - 60, False)},
    "style_cards.tape_canvas": {"title": ("F_HEAD", 64, 0, W - 180 - 60, False),
                                "kick": ("F_HEAD", 27, 5, W - 180 - 60, False),
                                "events[].mark": ("F_HEAD", 72, 0, 630, False),
                                "events[].text": (None, 0, 0, 0, True)},
    "style_cards.page_canvas": {"title": (None, 0, 0, 0, True),
                                "kick": ("F_HEAD", 27, 5, W - 264 - 60, False),
                                "meta": ("MONO", 26, 2, W - 264 - 60, False),
                                "blocks[].text": (None, 0, 0, 0, True)},
    "poster.poster": {"title": (None, 0, 0, 0, True),
                      "subtitle": (None, 0, 0, 0, True),
                      "lead": (None, 0, 0, 0, True),
                      "kick": ("F_HEAD", 26, 5, W - 264 - 60, False),
                      "bottom": ("F_HEAD", 34, 3, W - 264 - 300, False),
                      "facts[].value": ("F_HEAD", 25, 3, 520, False),
                      "features[].text": (None, 0, 0, 0, True)},
    "datamap.datamap": {"title": ("F_HEAD", 64, 0, W - 264 - 60, False),
                        "title2": ("MONO", 29, 0, W - 264 - 60, False),
                        "kick": ("F_HEAD", 26, 5, W - 264 - 60, False)},
    # переносит сам — проверяем только целостность фразы, не ширину
    "photo_card.photo_card": {"title": (None, 0, 0, 0, True),
                              "lines*": (None, 0, 0, 0, True)},
}

# ПОЛЯ-ЯРЛЫКИ: это не фразы, а подписи, и рисуются они капсом (`kicker` сам
# зовёт .upper()). Проверять их на «начинается с середины фразы» или
# «кончается предлогом» нельзя — 27.10 такая проверка выдала 25 ложных мин на
# «города», «потом», «вывод». У ярлыка проверяем ТОЛЬКО ширину, и мерим её по
# верхнему регистру, иначе потолок занижен: капс шире строчных.
# ЦЕЛОСТНОСТЬ ФРАЗЫ ПРОВЕРЯЕМ НЕ ВЕЗДЕ. Обрубок — болезнь полей, которые
# рисуют ПРЕДЛОЖЕНИЕ: пункты перечня, строки досье, абзацы полосы, лид
# плаката, сноска. А подзаголовки (`sub`, `subtitle`, `title2`) и реплики
# расстановки сил (`rows[].want`) по образцу витрины идут СТРОЧНЫМИ — для них
# «начинается с середины фразы» ложь (27.10: 20 ложных мин подряд). Им —
# только ширина.
SENTENCE_KEYS = {"items*", "rows*", "lead", "note", "words", "text",
                 "blocks[].text", "events[].text", "facts*", "lines*"}

LABEL_KEYS = {"kick", "meta", "case", "stamp", "bottom",
              "events[].mark", "rows[].who"}

STOP = ("в", "и", "а", "но", "на", "по", "не", "с", "к", "из", "за", "до", "от",
        "что", "как", "это", "же", "бы", "ли", "то", "он", "она", "они", "у", "о")

# ЖЁСТКИЕ ПОТОЛКИ НА РОЛИК (user, 26.10.2026, прямым словом).
# «Трейлерная титра — один раз на весь ролик. Жёсткий запрет.» Повод: вкладка
# поставила её на девять сцен подряд, потому что элемент дешёвый и всегда
# рисуется. Правило общее: элемент, который НЕ НЕСЁТ СОДЕРЖАНИЯ СЦЕНЫ, а
# задаёт тон, повторять нельзя — он мгновенно читается как презентация.
CAPS = {"cinematic.trailer_title": 1,   # его прямое слово 26.10
        "cinematic.depth_of_field": 1,  # «глубина резкости — только там один»
        "film.film_single": 4,          # «кадр в плёнке, кадр в плёнке — одно и то же»
        "film.film_newsreel": 2,
        "film.film_strip": 3,
        "style_cards.person": 2}

# НАДПИСЬ ПИШЕТСЯ, А НЕ ВЫРЕЗАЕТСЯ ИЗ ЗАКАДРОВОГО ТЕКСТА (26.10, четвёртый
# заход). Закадровый текст — непрерывная речь; любой автоматический кусок из
# неё даёт «Особенно если перестать смотреть» или «У ЭТОЙ ПЕРЕГОВОРНОЙ».
# Поэтому `--fix` подбирает целую фразу только как АВАРИЙНЫЙ вариант, а
# нормальный путь — надпись, написанная руками под смысл сцены.


def width(text, fontname, size, spacing):
    f = sc._f(getattr(sc, fontname), size)
    return sc.track_w(text, f, spacing)


def phrases(text):
    """Целые фразы сцены, от длинной к короткой. Ничего не режем."""
    t = re.sub(r"\s+", " ", text).strip()
    out = []
    for s in re.split(r"(?<=[.!?])\s+", t):
        s = s.strip(" ,;:—-")
        if len(s) > 6:
            out.append(s)
    for s in list(out):
        for part in re.split(r"[,;]", s):
            part = part.strip(" ,;:—-")
            if len(part) > 10 and part not in out:
                out.append(part)
    out.sort(key=len, reverse=True)
    return out


def fits(text, spec):
    fontname, size, spacing, maxpx, wraps = spec
    if wraps:
        return True
    return width(text.upper() if size >= 100 else text, fontname, size, spacing) <= maxpx


def best_phrase(scene_text, spec):
    """Самая длинная ЦЕЛАЯ фраза, которая влезает. Нет такой — None."""
    for p in phrases(scene_text):
        if fits(p, spec):
            return p
    return None


def is_chopped(text):
    """Признаки обрубка: кончается предлогом или огрызком слова."""
    w = text.strip().split()
    if not w:
        return "пусто"
    last = w[-1].lower().strip(".,;:—-")
    if last in STOP:
        return "кончается предлогом"
    if len(last) <= 2 and last.isalpha():
        return "огрызок слова"
    if text[:1].islower():
        return "начинается с середины фразы"
    return None


def check(jobs_dir, verbose=True):
    bad = []
    unknown = set()
    import glob
    for f in sorted(glob.glob(os.path.join(jobs_dir, "*.json"))):
        j = json.load(open(f, encoding="utf-8"))
        view, kw = j.get("view"), j.get("kwargs", {})
        spec_map = SPECS.get(view)
        if spec_map is None:
            unknown.add(view)
            continue
        for key, spec in spec_map.items():
            base = key[:-1] if key.endswith("*") else key
            if "[]." in base:                      # поле ВНУТРИ списка словарей
                lst, sub = base.split("[].", 1)    # rows[].who, events[].mark
                vals = [x.get(sub) for x in (kw.get(lst) or [])
                        if isinstance(x, dict)]
            else:
                vals = kw.get(base, [])
                vals = vals if key.endswith("*") else [vals]
            for v in vals or []:
                if not isinstance(v, str) or not v.strip():
                    continue
                label = key in LABEL_KEYS
                why = is_chopped(v) if key in SENTENCE_KEYS else None
                vv = v.upper() if label else v
                if why:
                    bad.append((j.get("scene"), view, key, why, v[:60]))
                elif not fits(vv, spec):
                    px = width(vv, spec[0], spec[1], spec[2]) if spec[0] else 0
                    bad.append((j.get("scene"), view, key,
                                f"не влезает: {int(px)} px при {spec[3]}", v[:60]))
    from collections import Counter
    cnt = Counter()
    for f in sorted(glob.glob(os.path.join(jobs_dir, "*.json"))):
        cnt[json.load(open(f, encoding="utf-8")).get("view")] += 1
    for view, cap in CAPS.items():
        if cnt.get(view, 0) > cap:
            bad.append(("-", view, "ПОТОЛОК",
                        f"поставлен {cnt[view]} раз при потолке {cap}", ""))
    if verbose:
        for v in sorted(unknown):
            print(f"  ВИД НЕ ОПИСАН В ТАБЛИЦЕ, проверить нечем: {v}")
        print(f"БРАК В НАДПИСЯХ: {len(bad)}")
        for b in bad:
            print(f"  сцена {b[0]:>3} {b[1].split('.')[-1]:<16} {b[2]:<8} {b[3]:<34} «{b[4]}»")
    return bad


def fix(jobs_dir, scenes_path):
    """Подбирает целые фразы из текста сцены. Не влезает ничего — поле убирается."""
    import glob
    data = json.load(open(scenes_path, encoding="utf-8"))
    txt = {s["id"]: s.get("text", "") for s in data["scenes"]}
    changed = dropped = 0
    for f in sorted(glob.glob(os.path.join(jobs_dir, "*.json"))):
        j = json.load(open(f, encoding="utf-8"))
        view, kw = j.get("view"), j.get("kwargs", {})
        spec_map = SPECS.get(view)
        if not spec_map:
            continue
        src = txt.get(j.get("scene"), "")
        touched = False
        for key, spec in spec_map.items():
            k = key[:-1] if key.endswith("*") else key
            if "[]." in k:          # вложенные поля правим только руками
                continue
            if k not in kw:
                continue
            if key.endswith("*"):
                new = []
                for v in kw.get(k) or []:
                    p = v if (isinstance(v, str) and not is_chopped(v) and fits(v, spec)) \
                        else best_phrase(v if isinstance(v, str) else src, spec)
                    if p:
                        new.append(p)
                if new != kw.get(k):
                    kw[k] = new
                    touched = True
            else:
                v = kw.get(k) or ""
                if not isinstance(v, str) or not v.strip():
                    continue
                if is_chopped(v) or not fits(v, spec):
                    p = best_phrase(src, spec)
                    if p:
                        kw[k] = p.upper() if spec[1] >= 100 else p
                    else:
                        kw.pop(k)
                        dropped += 1
                    touched = True
        if touched:
            json.dump(j, open(f, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
            changed += 1
    print(f"заданий поправлено: {changed}, надписей убрано (не влезала ни одна фраза): {dropped}")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    d = sys.argv[1]
    if "--fix" in sys.argv:
        fix(d, sys.argv[sys.argv.index("--fix") + 1])
    sys.exit(1 if check(d) else 0)
