#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Витрина арсенала второго сборщика: что у нас вообще есть.

Собирает одну страницу со всеми типами элементов: название, назначение,
статичное превью и живой клип. Запускается в папке проекта — примеры
берутся из его `elements/`, то есть показывается не абстрактный каталог,
а то, что реально стоит в этом ролике.

    python3 ~/.claude/skills/news-video/fullcycle/showcase.py [порт]

Порт занимается первый свободный начиная с заданного; фактический номер
печатается в консоль.
"""
import html
import http.server
import json
import os
import socket
import socketserver
import sys

TYPES = {
    "tag": ("Плашка-кикер",
            "Короткая формулировка поверх кадра: эпиграф и подзаголовок. "
            "Держит сцену, когда сказать нужно одно предложение."),
    "lower": ("Слой атрибуции",
              "Кто говорит и что именно. Цвет имени закреплён за говорящим "
              "на весь ролик — по нему зритель узнаёт персонажа без подписи."),
    "reply": ("Реплика-ответ",
              "Вторая сторона диалога: та же вёрстка, другой цвет имени."),
    "quote": ("Цитата",
              "Прямая речь крупно. Автор ставится, только когда цитируется "
              "конкретный человек; у фразы из закадрового текста автора нет."),
    "bullets": ("Перечень",
                "Три-пять пунктов с красными маркерами. Рабочая лошадь "
                "разбора: интересы, условия, логика сторон."),
    "person": ("Карточка персоны",
               "Портрет, имя, должность и факты с источниками. Портрет "
               "отдельный — не тот же кадр, что стоит фоном сцены."),
    "timeline": ("Хронология",
                 "События с датами по вертикали, значимые точки красным. "
                 "Там, где нет чисел, время — главный аргумент."),
    "forces": ("Расстановка сил",
               "Кто чего хочет: стороны, их цели и чем они друг другу мешают. "
               "Применяется вместо диаграммы, когда настоящих чисел нет."),
    "page": ("Полоса-страница",
             "Длинная вёрстка с заголовком и блоками — основа для прокрутки."),
    "scroll": ("Прокрутка полосы",
               "Та же страница в движении: камера едет по материалу, "
               "который не помещается в один экран."),
    "strip": ("Лента карточек",
              "Несколько карточек в ряд — сравнение однотипных объектов."),
    "tape": ("Лента событий",
             "Горизонтальная хронология с проездом по датам."),
    "live": ("Ожившее фото",
             "Статичный кадр с наездом и микросдвигом. Не элемент сам по "
             "себе — база, на которой живут все накладки."),
    "datamap": ("Дата-карта",
                "Анимированная карта по данным: траектории копятся и не "
                "стираются, счётчик тикает поразрядно, внизу график, "
                "новое вспыхивает белым. Снято с чужого ролика 19.10.2026."),
    "torn": ("Тогда / сейчас",
             "Архивный и современный снимок одного места, разорванные по "
             "процедурному краю бумаги с белой кромкой и тенью."),
}
ORDER = ["datamap", "torn", "forces", "timeline", "person", "quote",
         "bullets", "lower", "reply", "tag", "scroll", "page", "strip",
         "tape", "live"]

CSS = """
*{box-sizing:border-box}
body{margin:0;background:#0b0b0c;color:#e8e8e8;
 font:15px/1.5 'Roboto Condensed',system-ui,sans-serif}
header{padding:38px 40px 26px;border-bottom:1px solid #222}
h1{margin:0 0 8px;font-size:34px;letter-spacing:.5px;font-weight:700}
.sub{color:#8d8d92;font-size:15px}
.kpi{margin-top:16px;display:flex;gap:28px;flex-wrap:wrap}
.kpi div{font-size:13px;color:#8d8d92}
.kpi b{display:block;font-size:26px;color:#EABD23;font-weight:700}
section{padding:30px 40px;border-bottom:1px solid #1a1a1b}
h2{margin:0 0 4px;font-size:22px;letter-spacing:.4px}
h2 i{font-style:normal;color:#B92526;margin-right:10px}
.desc{color:#9a9aa0;max-width:760px;margin:0 0 18px;font-size:14px}
.count{color:#6d6d72;font-size:13px;margin-left:8px}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(330px,1fr));gap:18px}
.card{background:#141415;border:1px solid #242426;border-radius:7px;overflow:hidden}
.card img,.card video{width:100%;display:block;background:#000}
.card .cap{padding:9px 12px;font-size:12px;color:#8d8d92;
 display:flex;justify-content:space-between;gap:10px}
.card .cap b{color:#d4d4d8;font-weight:600}
.tabs{display:flex;gap:6px;padding:8px 12px 0}
.tabs button{flex:1;background:#1c1c1e;border:1px solid #2a2a2d;color:#9a9aa0;
 padding:5px;font:inherit;font-size:12px;border-radius:4px;cursor:pointer}
.tabs button.on{background:#2a2a2d;color:#EABD23;border-color:#3a3a3e}
.miss{color:#6d6d72;font-size:13px}
footer{padding:28px 40px 60px;color:#6d6d72;font-size:13px}
@media(max-width:560px){header,section,footer{padding-left:16px;padding-right:16px}}
"""

JS = """
function sw(b,mode){
  const c=b.closest('.card');
  c.querySelectorAll('.tabs button').forEach(x=>x.classList.remove('on'));
  b.classList.add('on');
  const img=c.querySelector('img'), vid=c.querySelector('video');
  if(!vid) return;
  if(mode==='v'){img.style.display='none';vid.style.display='block';vid.play()}
  else{vid.pause();vid.style.display='none';img.style.display='block'}
}
document.addEventListener('DOMContentLoaded',()=>{
  const io=new IntersectionObserver(es=>es.forEach(e=>{
    const v=e.target.querySelector('video');
    if(v&&v.style.display==='block'){e.isIntersecting?v.play():v.pause()}
  }),{threshold:.25});
  document.querySelectorAll('.card').forEach(c=>io.observe(c));
});
"""


def build(root="."):
    items = json.load(open(os.path.join(root, "elements.json"),
                           encoding="utf-8"))["items"]
    by = {}
    for e in items:
        by.setdefault(e.get("type"), []).append(e)
    extra = []
    for name in sorted(os.listdir(os.path.join(root, "elements"))) \
            if os.path.isdir(os.path.join(root, "elements")) else []:
        if name.startswith("torn_") and name.endswith(".jpg"):
            extra.append(name)

    n_types = sum(1 for t in by if t in TYPES) + (1 if extra else 0)
    n_clips = sum(1 for e in items
                  if os.path.exists(os.path.join(root, "elements", f"{e['key']}.mp4")))
    out = ["<!doctype html><meta charset='utf-8'>",
           "<meta name='viewport' content='width=device-width,initial-scale=1'>",
           "<title>Арсенал сборщика</title>", f"<style>{CSS}</style>",
           "<header><h1>АРСЕНАЛ ВТОРОГО СБОРЩИКА</h1>",
           "<div class='sub'>Что умеет полный цикл — на материале ролика "
           "ДИПЛОМАТИЯ СИЛЫ «Зеленского хотят свергнуть»</div>",
           f"<div class='kpi'><div><b>{n_types}</b>типов элементов</div>"
           f"<div><b>{len(items)}</b>элементов в ролике</div>"
           f"<div><b>{n_clips}</b>готовых клипов</div></div></header>"]

    # ВИТРИНА ПОКАЗЫВАЕТ ВСЁ, ЧТО ЕСТЬ В КАТАЛОГЕ (28.10). Было: секции
    # строились только по списку `ORDER`/`TYPES` с английскими ключами видов
    # (`quote`, `tape`, `forces`), а `elements.json` с какого-то момента пишет
    # в `type` ЧЕЛОВЕЧЕСКОЕ название («Перечень», «Телефон», «Стена улик»).
    # Ключи не совпадали ни с одним типом — страница выходила на 5 КБ: счётчик
    # «62 элемента» верный, а ни одного превью и клипа на ней НЕТ. Теперь
    # порядок из `ORDER` сохраняется, а всё остальное дописывается следом, как
    # есть: описание берётся из `TYPES`, если оно там найдено.
    _rest = [t for t in by if t not in ORDER and t]
    for tp in list(ORDER) + sorted(_rest):
        if tp == "torn":
            if not extra:
                continue
            title, desc = TYPES[tp]
            out.append(f"<section><h2><i>&#9632;</i>{html.escape(title)}"
                       f"<span class='count'>новое · 19.10</span></h2>"
                       f"<p class='desc'>{html.escape(desc)}</p><div class='grid'>")
            for nm in extra[:6]:
                out.append(f"<div class='card'><img src='elements/{nm}'>"
                           f"<div class='cap'><b>{html.escape(nm[5:-4])}</b>"
                           f"<span>статичный постер</span></div></div>")
            out.append("</div></section>")
            continue
        els = by.get(tp) or []
        if not els:
            continue
        title, desc = TYPES.get(tp, (tp, ""))
        mark = " <span class='count'>новое · 19.10</span>" if tp == "datamap" else \
               f" <span class='count'>{len(els)} в ролике</span>"
        out.append(f"<section><h2><i>&#9632;</i>{html.escape(title)}</h2>{mark}"
                   f"<p class='desc'>{html.escape(desc)}</p><div class='grid'>")
        for e in els[:3]:
            k = e["key"]
            jpg, mp4 = f"elements/{k}.jpg", f"elements/{k}.mp4"
            has_v = os.path.exists(os.path.join(root, mp4))
            txt = e.get("title") or e.get("text") or e.get("kick") or k
            if isinstance(txt, list):
                txt = txt[0] if txt else k
            txt = str(txt)[:70]
            out.append("<div class='card'>")
            if os.path.exists(os.path.join(root, jpg)):
                out.append(f"<img src='{jpg}'>")
            else:
                out.append("<div class='miss' style='padding:40px;text-align:center'>"
                           "превью не отрисовано</div>")
            if has_v:
                out.append(f"<video src='{mp4}' muted loop playsinline "
                           "style='display:none'></video>"
                           "<div class='tabs'>"
                           "<button class='on' onclick='sw(this,\"i\")'>кадр</button>"
                           "<button onclick='sw(this,\"v\")'>в движении</button></div>")
            dur = e.get("dur")
            out.append(f"<div class='cap'><b>{html.escape(txt)}</b>"
                       f"<span>{k}{' · ' + str(dur) + ' с' if dur else ''}</span>"
                       "</div></div>")
        out.append("</div></section>")

    # сцены целиком — главный продукт: именно это увидит зритель
    prev = os.path.join(root, "scene_previews")
    if os.path.isdir(prev):
        picks = []
        for e in items:
            if e.get("type") == "datamap":
                picks.append(e.get("scene"))
        for sid in (1, 5, 17, 25, 37):
            if sid not in picks:
                picks.append(sid)
        seen, shots = set(), []
        for sid in picks:
            if sid in seen or sid is None:
                continue
            seen.add(sid)
            mp4 = f"scene_previews/scene_{sid:03d}.mp4"
            if os.path.exists(os.path.join(root, mp4)):
                shots.append((sid, mp4))
        if shots:
            out.append("<section><h2><i>&#9632;</i>Сцена целиком</h2>"
                       "<span class='count'>так это видит зритель</span>"
                       "<p class='desc'>Кадр с наездом, накладки и вставки на своих "
                       "местах, всё сведено так же, как в финальной склейке. "
                       "Решение принимается по сцене, а не по отдельному слою.</p>"
                       "<div class='grid'>")
            for sid, mp4 in shots[:6]:
                out.append(f"<div class='card'><video src='{mp4}' muted loop "
                           "playsinline controls preload='metadata' "
                           "style='display:block'></video>"
                           f"<div class='cap'><b>сцена {sid}</b>"
                           "<span>полный композит</span></div></div>")
            out.append("</div></section>")

    out.append("<footer>Каждый элемент нарисован тем же кодом, который пойдёт "
               "в финальную сборку: превью и ролик разъехаться не могут.<br>"
               "Правила оформления — одни на весь ролик: цвет имени закреплён "
               "за говорящим, три шрифтовые роли, одна сетка, подвал с "
               "источником там, где есть что написать.</footer>")
    out.append(f"<script>{JS}</script>")
    return "\n".join(out)


def serve(root=".", port=8750):
    page = build(root)
    open(os.path.join(root, "showcase.html"), "w", encoding="utf-8").write(page)

    class H(http.server.SimpleHTTPRequestHandler):
        def __init__(self, *a, **kw):
            super().__init__(*a, directory=os.path.abspath(root), **kw)

        def log_message(self, *a):
            pass

    for p in range(port, port + 40):
        try:
            socketserver.TCPServer.allow_reuse_address = True
            srv = socketserver.TCPServer(("127.0.0.1", p), H)
        except OSError:
            continue
        print(f"витрина: http://localhost:{p}/showcase.html", flush=True)
        srv.serve_forever()
        return
    raise SystemExit("нет свободного порта")


if __name__ == "__main__":
    serve(".", int(sys.argv[1]) if len(sys.argv) > 1 else 8750)
