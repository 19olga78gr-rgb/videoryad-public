# -*- coding: utf-8 -*-
"""Демо-примеры ВСЕХ карточек второго сборщика для витрины арсенала.

Содержание нейтральное и однотипное: витрина должна показывать
возможности инструмента, а не пересказывать конкретный ролик.
"""
import os
import sys

sys.path.insert(0, os.path.expanduser("~/.claude/skills/news-video/fullcycle"))
import style_cards as sc

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "elements")
os.makedirs(OUT, exist_ok=True)
SRC = os.path.expanduser("~/projects/ds-full-1810")
PHOTO = os.path.join(SRC, "portraits", "scene_101.jpg")
SHOT = os.path.join(SRC, "images", "scene_004.jpg")
SHOT2 = os.path.join(SRC, "images", "scene_012.jpg")
WM = "АРСЕНАЛ"


def p(name):
    return os.path.join(OUT, name)


def do(key, fn, kwargs, seconds, anim=None):
    png, mp4 = p(f"{key}.jpg"), p(f"{key}.mp4")
    if os.path.exists(mp4):
        print(f"  {key} — уже есть", flush=True)
        return
    fn(png, **kwargs)
    sc.render_anim(fn, kwargs, seconds, mp4, sfx_out=False, anim_seconds=anim)
    print(f"  {key} — готово", flush=True)


print("карточки:", flush=True)

do("c_bullets", sc.bullets, dict(
    kick="чем держится маршрут",
    items=["ледовый класс судна", "окно навигации", "страховая ставка",
           "порт перевалки"],
    note="четыре условия, без любого маршрут не считается",
    source="по условиям судоходных компаний", watermark=WM), 9.0, 4.0)

do("c_quote", sc.quote, dict(
    text="Там, где лёд отступает на месяц, экономика меняется на годы",
    author="", source="", watermark=WM, accent="месяц"), 7.0, 4.0)

do("c_quote_author", sc.quote, dict(
    text="Проводка каравана стоит дороже самого груза",
    author="капитан ледокола, из интервью", source="интервью, 12.09.2026",
    watermark=WM), 7.0, 4.0)

do("c_person", sc.person, dict(
    name="Имя Фамилия", photo=PHOTO,
    facts=["должность · ведомство", "в должности с 2024 года",
           "курирует северное направление"],
    kick="кто принимает решение",
    source="официальная биография ведомства", watermark=WM), 8.0, 4.5)

do("c_lower", sc.lower_third, dict(
    base_photo=SHOT, speaker="ПЕРВЫЙ УЧАСТНИК",
    words="маршрут открыт на шесть недель дольше обычного",
    speaker_idx=0, kick="заявление", kick_sub="12.09.2026 · брифинг",
    watermark=WM), 7.0, 4.0)

do("c_timeline", sc.timeline, dict(
    kick="как менялось окно навигации",
    title="ШЕСТЬ ЛЕТ НАБЛЮДЕНИЙ",
    events=[{"date": "2020", "text": "навигация 74 дня"},
            {"date": "2022", "text": "первый зимний караван"},
            {"date": "2024", "text": "окно выросло до 96 дней", "hot": True},
            {"date": "2026", "text": "круглогодичный тест"}],
    note="по судовым журналам", source="сводки ледовой обстановки",
    watermark=WM), 11.0, 7.0)

do("c_forces", sc.forces, dict(
    kick="кто чего хочет",
    title="РАССТАНОВКА СИЛ",
    rows=[{"who": "перевозчик", "want": "сократить плечо и топливо"},
          {"who": "страховщик", "want": "снизить риск и поднять ставку"},
          {"who": "регулятор", "want": "удержать контроль над проводкой"}],
    note="цифр в открытом доступе нет — оперируем интересами",
    source="", watermark=WM), 10.0, 6.0)

if not os.path.exists(p("c_tape.mp4")):
    tape = sc.tape_canvas(
        events=[{"date": "2020", "text": "74 дня"}, {"date": "2021", "text": "81 день"},
                {"date": "2022", "text": "88 дней"},
                {"date": "2024", "text": "96 дней", "hot": True},
                {"date": "2026", "text": "тест зимой"}],
        kick="лента событий", title="ОКНО НАВИГАЦИИ", watermark=WM)
    tim = tape["im"] if isinstance(tape, dict) else tape
    tim.crop((0, 0, sc.W, sc.H)).save(p("c_tape.jpg"), quality=90)
    sc.scroll_clip({"im": tim, "anchors": []}, p("c_tape.mp4"),
                   seconds=10.0, direction="left", sfx_out=False)
    print("  c_tape — готово", flush=True)

print("наложения поверх кадра:", flush=True)

from PIL import Image


def over_tag(out=None, t=None, **k):
    b = sc.live_photo(SHOT2, sc.W, sc.H, t=t)
    o = sc.kicker_overlay(None, text="северный маршрут",
                          sub="12.09.2026 · сводка", watermark=WM, t=t)
    im = Image.alpha_composite(b.convert("RGBA"), o).convert("RGB")
    if out:
        im.save(out, quality=90)
    return im


def over_reply(out=None, t=None, **k):
    png = p("_reply_ov.png")
    sc.reply_overlay(png, "ВТОРОЙ УЧАСТНИК",
                     "ставку пересчитают только после зимнего теста", 2)
    b = sc.live_photo(SHOT, sc.W, sc.H, t=t)
    im = Image.alpha_composite(b.convert("RGBA"),
                               Image.open(png)).convert("RGB")
    if out:
        im.save(out, quality=90)
    return im


def over_live(out=None, t=None, **k):
    im = sc.live_photo(SHOT2, sc.W, sc.H, t=t).convert("RGB")
    if out:
        im.save(out, quality=90)
    return im


do("c_tag", over_tag, {}, 7.0, 7.0)
do("c_reply", over_reply, {}, 6.0, 6.0)
do("c_live", over_live, {}, 8.0, 8.0)

print("прокрутки:", flush=True)
if not os.path.exists(p("c_scroll.mp4")):
    page = sc.page_canvas(
        blocks=[{"type": "head", "text": "ЧТО ИЗМЕНИЛОСЬ"},
                {"type": "para", "text": "Окно навигации выросло почти на месяц, "
                 "и это переписало всю экономику плеча."},
                {"type": "quote", "text": "Проводка стоит дороже груза",
                 "author": "капитан ледокола"},
                {"type": "head", "text": "ЧТО ОСТАЛОСЬ"},
                {"type": "bullets", "items": ["ледовая проводка обязательна",
                                              "её цена не входит в тариф",
                                              "страховая ставка пересчитывается"]},
                {"type": "rule"},
                {"type": "card", "label": "вывод", "text": "Маршрут станет "
                 "круглогодичным только после зимнего теста."}],
        kick="разбор", title="СЕВЕРНЫЙ МАРШРУТ",
        meta="12.09.2026 · по сводкам ледовой обстановки", watermark=WM)
    page["im"].crop((0, 0, sc.W, sc.H)).save(p("c_scroll.jpg"), quality=90)
    sc.scroll_clip(page, p("c_scroll.mp4"), seconds=11.0, sfx_out=False)
    print("  c_scroll — готово", flush=True)

if not os.path.exists(p("c_strip.mp4")):
    strip = sc.strip_canvas(
        cards=[{"photo": os.path.join(SRC, "portraits", f"scene_10{i}.jpg"),
                "name": f"УЧАСТНИК {i}", "note": "роль в маршруте"} for i in (1, 2, 3)],
        kick="лента карточек", watermark=WM)
    sim = strip["im"] if isinstance(strip, dict) else strip
    sim.crop((0, 0, sc.W, sc.H)).save(p("c_strip.jpg"), quality=90)
    sc.scroll_clip({"im": sim, "anchors": []}, p("c_strip.mp4"),
                   seconds=9.0, direction="left", sfx_out=False)
    print("  c_strip — готово", flush=True)

print("всё", flush=True)
