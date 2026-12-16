# -*- coding: utf-8 -*-
"""Демо-примеры инструментов документального сборщика (script-to-video).

Каждый инструмент показывается на нейтральном содержании, чтобы витрина
читалась как арсенал, а не как кусок конкретного ролика.
"""
import json
import os
import shutil
import subprocess
import sys

T = os.path.expanduser("~/.claude/skills/script-to-video/template")
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "elements")
TMP = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_tmp")
SRC = os.path.expanduser("~/projects/ds-full-1810/images")
POR = os.path.expanduser("~/projects/ds-full-1810/portraits")
os.makedirs(OUT, exist_ok=True)
os.makedirs(TMP, exist_ok=True)


def p(n):
    return os.path.join(OUT, n)


def sh(*a, **k):
    return subprocess.run(["nice", "-n", "19"] + list(a), check=True, **k)


def cfg(name, data):
    f = os.path.join(TMP, name)
    json.dump(data, open(f, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return f


def shot(n):
    return os.path.join(SRC, f"scene_{n:03d}.jpg")


def por(n):
    return os.path.join(POR, f"scene_{n:03d}.jpg")


def poster(mp4, at=0.6):
    jpg = mp4[:-4] + ".jpg"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(at), "-i", mp4,
                    "-frames:v", "1", "-vf", "scale=out_range=tv", "-frames:v", "1", "-q:v", "3", jpg], check=False)


def step(key, fn):
    if os.path.exists(p(f"{key}.mp4")):
        print(f"  {key} — уже есть", flush=True)
        return
    try:
        fn()
        poster(p(f"{key}.mp4"))
        print(f"  {key} — готово", flush=True)
    except Exception as e:
        print(f"  {key} — ОШИБКА: {e}", flush=True)


print("графика документального сборщика:", flush=True)

step("s_bars", lambda: sh(
    sys.executable, os.path.join(T, "build_chart_bars.py"),
    cfg("bars.json", {
        "title": "СКОЛЬКО ДЕРЖИТСЯ ЛЁД",
        "caption": "по судовым журналам, 2020-2026",
        "seconds": 6.0,
        "bars": [
            {"label": "2020", "value": 0.42, "color": "5AD2D2", "photo": shot(4)},
            {"label": "2023", "value": 0.66, "color": "7FD9A8", "photo": shot(12)},
            {"label": "2026", "value": 0.94, "color": "C4A261", "photo": shot(20)},
        ]}),
    p("s_bars.mp4")))

step("s_slider", lambda: sh(
    sys.executable, os.path.join(T, "build_chart_slider.py"),
    cfg("slider.json", {
        "title": "ОКНО НАВИГАЦИИ",
        "min": 60, "max": 120, "low": 74, "high": 96,
        "range_label": "наблюдаемый разброс",
        "marker_value": 96, "marker_display": "96 дней",
        "caption": "сводки ледовой обстановки",
        "photo": {"path": shot(12), "label": "караван"},
        "seconds": 6.0}),
    p("s_slider.mp4")))

step("s_chapter", lambda: sh(
    sys.executable, os.path.join(T, "make_chapter_card.py"),
    "ГЛАВА ПЕРВАЯ", "Северный маршрут", "Арктика · 2026",
    p("s_chapter.mp4"), "4.5"))

step("s_concept", lambda: sh(
    sys.executable, os.path.join(T, "make_concept_card.py"),
    cfg("concept.json", {
        "background_photo": shot(20),
        "eyebrow": "ЧТО ЭТО ЗНАЧИТ",
        "text": "Месяц лишней навигации переписывает экономику целого плеча",
        "source": "по условиям судоходных компаний",
        "seconds": 6.0}),
    p("s_concept.mp4")))

step("s_profile", lambda: sh(
    sys.executable, os.path.join(T, "build_profile_card.py"),
    cfg("profile.json", {
        "title": "КАРТОЧКА УЧАСТНИКА",
        "subtitle": "СЕВЕРНОЕ НАПРАВЛЕНИЕ · 2026",
        "main_photo": por(101),
        "top_fields": [{"label": "РОЛЬ", "value": "ПЕРЕВОЗЧИК"},
                       {"label": "ЗОНА", "value": "ВОСТОЧНЫЙ СЕКТОР"}],
        "stats": [{"label": "СУДОВ В ПРОВОДКЕ", "value": "14"},
                  {"label": "ОКНО", "value": "96 ДНЕЙ"},
                  {"label": "СТАВКА", "value": "ПЕРЕСЧЁТ"},
                  {"label": "СТАТУС", "value": "ДЕЙСТВУЕТ"}],
        "insets": [{"photo": por(102), "label": "ПАРТНЁР"},
                   {"photo": por(103), "label": "РЕГУЛЯТОР"}],
        "seconds": 6.0}),
    p("s_profile.mp4")))

print("динамика (субтитры + накладки одним ASS):", flush=True)


def _dynamics():
    srt = os.path.join(TMP, "demo.srt")
    open(srt, "w", encoding="utf-8").write(
        "1\n00:00:00,300 --> 00:00:04,500\n"
        "Окно навигации выросло почти на месяц.\n\n"
        "2\n00:00:04,800 --> 00:00:09,500\n"
        "Это переписало экономику всего плеча.\n\n"
        "3\n00:00:09,800 --> 00:00:15,000\n"
        "Но ледовая проводка по-прежнему обязательна.\n\n"
        "4\n00:00:15,300 --> 00:00:20,000\n"
        "Зимний тест покажет, можно ли считать маршрут круглогодичным.\n\n")
    ass = os.path.join(TMP, "demo.ass")
    sh(sys.executable, os.path.join(T, "build_dynamics.py"),
       cfg("dyn.json", {
           "srt": srt, "width": 1920, "height": 1080,
           "blocks": {
               "captions": True,
               "accents": [{"start": 0.4, "end": 4.4, "text": "2026 · АРКТИКА"}],
               "labels": [{"start": 4.9, "end": 9.4, "text": "ЛЕДОВЫЙ КЛАСС",
                           "side": "left"},
                          {"start": 9.9, "end": 14.8, "text": "ПРОВОДКА",
                           "side": "right", "color": "yellow"}],
               "quotes": [{"start": 15.4, "end": 19.8,
                           "text": "Проводка стоит дороже самого груза",
                           "author": "капитан ледокола"}],
               "thermometer": {"start": 5.2, "end": 11.0, "label": "ЛЁД"},
               "comparison": {
                   "start": 11.4, "end": 15.0,
                   "left": {"photo": shot(4), "label": "2020",
                            "detail": "74 дня\nтолько лето", "color": "FF5A5A"},
                   "right": {"photo": shot(20), "label": "2026",
                             "detail": "96 дней\nтест зимой", "color": "FFD250"}}}}),
       ass)
    base = os.path.join(TMP, "dyn_base.mp4")
    sh("ffmpeg", "-v", "error", "-y", "-loop", "1", "-i", shot(12), "-t", "20",
       "-vf", "scale=2200:-1,zoompan=z='min(1.0+0.00035*on,1.14)':d=600:"
              "s=1920x1080:fps=30,format=yuv420p",
       "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", base)
    sh("ffmpeg", "-v", "error", "-y", "-i", base,
       "-vf", f"ass={ass}", "-c:v", "libx264", "-preset", "veryfast",
       "-crf", "19", "-pix_fmt", "yuv420p", p("s_dynamics.mp4"))


step("s_dynamics", _dynamics)

print("рамка на фоне и переходы:", flush=True)


def _framed():
    bg = os.path.join(TMP, "bg")
    os.makedirs(bg, exist_ok=True)
    if not os.listdir(bg):
        sh(sys.executable, os.path.join(T, "make_bg_texture.py"), bg)
    clips = os.path.join(TMP, "clips")
    os.makedirs(clips, exist_ok=True)
    for i, n in enumerate((4, 12, 20), 1):
        c = os.path.join(clips, f"clip_{i:03d}.mp4")
        if not os.path.exists(c):
            sh("ffmpeg", "-v", "error", "-y", "-loop", "1", "-i", shot(n), "-t", "4",
               "-vf", "scale=2200:-1,zoompan=z='min(1.0+0.0006*on,1.16)':d=120:"
                      "s=1920x1080:fps=30,format=yuv420p",
               "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", c)
    framed = os.path.join(TMP, "framed")
    os.makedirs(framed, exist_ok=True)
    sh(sys.executable, os.path.join(T, "frame_clips.py"), clips, bg, framed,
       "1480", "832")
    shutil.copy(os.path.join(framed, "clip_001.mp4"), p("s_frame.mp4"))
    sh(sys.executable, os.path.join(T, "xfade_assemble.py"), framed, "3",
       p("s_xfade.mp4"), "0.5")


step("s_frame", _framed)
if os.path.exists(p("s_xfade.mp4")) and not os.path.exists(p("s_xfade.jpg")):
    poster(p("s_xfade.mp4"), 4.2)
    print("  s_xfade — готово", flush=True)

print("всё", flush=True)
