#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ЧЕГО У НАС ЕЩЁ НЕТ: витрина кандидатов для новостного сборщика (07.11.2026).

    python3 kandidaty_dash.py [--port 8820]

Его прямое слово: «я хочу видеть это всё наглядно, в одном месте. Я не
понимаю текст, я не понимаю описание — мне важно ПОКАЗАТЬ».

Поэтому здесь не список названий, а КАРТИНКИ: каждое средство нарисовано
на живом кадре из его же ролика. Ничего не внедряет и не правит —
только показывает, что лежит готовым и чего стоит взять.
"""
import argparse
import html
import http.server
import os
import shutil
import socketserver
import sys

SRC = os.environ.get("KANDIDATY_DIR",
                     "/tmp/claude-1000/-mnt-c-Users-Usuario/"
                     "2dea26ff-30d9-4749-b4c5-121f321bf4c1/scratchpad/kandidaty")

# (файл, код, название, что это, где в новостях пригодится, откуда)
ITEMS = [
    # ЕГО ОТБОР 07.11: из девятнадцати кандидатов принят ОДИН приём, в двух
    # видах. Дословно: «тут тоже оставил бы, было бы два варианта — с
    # заливкой и без. Всё остальное не надо уже, всё остальное мне не
    # подходит, не нравится». Остальные восемнадцать сняты с витрины;
    # код их никуда не делся, витрина — это его стол выбора, а не склад.
    ("t_plashka.jpg", "N-текст", "Надпись из-под маски — БЕЗ ЗАЛИВКИ",
     "Надпись выезжает из-под маски слева направо, по краю маски едет "
     "полоса цветом канала. Заголовок белый засечный, подзаголовок — "
     "цветом канала, под текстом мягкая тень.",
     "Заголовок блока внутри ролика, смена темы — там, где кадр и так "
     "насыщенный и плашка его закрыла бы.",
     "ПРИНЯТ 07.11 — fullcycle/text_fx.py, в сборщик ещё не вызывается"),
    ("t_plashka_plate.jpg", "N-текст", "Надпись из-под маски — С ЗАЛИВКОЙ",
     "То же самое, но текст едет на цветной плашке: заливка градиентом в "
     "гамме канала, текст на ней тёмный, по краю маски белая полоса.",
     "Тот же заголовок блока — там, где нужен жёсткий акцент и кадр под "
     "надписью спокойный.",
     "ПРИНЯТ 07.11 — тот же файл, ключ --plate"),
]

CSS = """
body{margin:0;background:#0e0e10;color:#e8e8e8;
     font:15px/1.55 -apple-system,Segoe UI,Roboto,sans-serif}
header{padding:22px 30px;border-bottom:1px solid #26262b;position:sticky;
       top:0;background:#0e0e10f2;backdrop-filter:blur(6px);z-index:9}
h1{margin:0;font-size:20px;letter-spacing:.3px}
.sub{color:#9a9aa2;font-size:13px;margin-top:6px;max-width:980px}
.wrap{padding:22px 30px;display:grid;gap:26px;
      grid-template-columns:repeat(auto-fit,minmax(560px,1fr))}
.card{background:#17171a;border:1px solid #26262b;border-radius:10px;
      overflow:hidden}
.card img{width:100%;display:block;cursor:zoom-in}
.body{padding:14px 18px 18px}
.code{display:inline-block;font-size:11px;letter-spacing:.6px;padding:3px 8px;
      border-radius:4px;background:#2a2a30;color:#e0b33a;margin-right:8px}
.name{font-size:18px;font-weight:600;margin:10px 0 8px}
.what{color:#c8c8ce;margin-bottom:10px}
.use{color:#7fc08f;font-size:14px}
.from{color:#6c6c70;font-size:12px;margin-top:10px}
"""


def page():
    P = ['<!doctype html><meta charset="utf-8">',
         '<title>Чего у нас ещё нет</title>',
         '<style>%s</style>' % CSS,
         '<header><h1>ЧЕГО У НАС ЕЩЁ НЕТ — КАНДИДАТЫ ДЛЯ НОВОСТНОГО СБОРЩИКА</h1>',
         '<div class="sub">Каждое средство нарисовано на живом кадре из '
         'вчерашнего ролика. Зелёным — где это пригодится в новостях. '
         'Ничего не внедрено: это показ, а не правка. '
         'Всего показано: %d.</div></header><div class="wrap">' % len(ITEMS)]
    for f, code, name, what, use, src in ITEMS:
        if not os.path.isfile(os.path.join(SRC, f)):
            continue
        # ЕСЛИ ЕСТЬ КЛИП — ПОКАЗЫВАЕМ ЕГО, А НЕ КАДР (07.11, его слово:
        # «оно мне не проигрывается, печатная машинка — я не знаю, как это
        # действует, надо сделать это анимированным»). По статичному кадру
        # эффект движения понять нельзя в принципе.
        mp4 = os.path.splitext(f)[0] + ".mp4"
        if os.path.isfile(os.path.join(SRC, mp4)):
            media = ('<video src="%s" autoplay loop muted playsinline '
                     'style="width:100%%;display:block"></video>'
                     % html.escape(mp4))
        else:
            media = ('<img src="%s" onclick="window.open(this.src)">'
                     % html.escape(f))
        P.append('<div class="card">%s'
                 '<div class="body"><span class="code">%s</span>'
                 '<span class="from">%s</span>'
                 '<div class="name">%s</div>'
                 '<div class="what">%s</div>'
                 '<div class="use">ГДЕ ПРИГОДИТСЯ: %s</div>'
                 '</div></div>'
                 % (media, html.escape(code), html.escape(src),
                    html.escape(name), html.escape(what), html.escape(use)))
    P.append('</div>')
    return "\n".join(P)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8820)
    a = ap.parse_args()
    d = "/tmp/kandidaty-dash"
    os.makedirs(d, exist_ok=True)
    for f, *_ in ITEMS:
        for name in (f, os.path.splitext(f)[0] + ".mp4"):
            s = os.path.join(SRC, name)
            if os.path.isfile(s):
                shutil.copy2(s, os.path.join(d, name))
    open(os.path.join(d, "index.html"), "w", encoding="utf-8").write(page())
    os.chdir(d)
    port = a.port
    while port < a.port + 30:
        try:
            class _S(socketserver.ThreadingTCPServer):
                daemon_threads = True
                allow_reuse_address = True
            srv = _S(("", port), http.server.SimpleHTTPRequestHandler)
            break
        except OSError:
            port += 1
    else:
        sys.exit("нет свободного порта")
    print("КАНДИДАТЫ: показано %d средств" % len(ITEMS))
    print("http://localhost:%d/index.html" % port)
    srv.serve_forever()


if __name__ == "__main__":
    main()
