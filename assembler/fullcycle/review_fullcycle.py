#!/usr/bin/env python3
"""ДАШБОРД ПОЛНОГО ЦИКЛА — витрина наработок + утверждение элементов.

Сменил `elements_review.py` (2026-10-18): тот рисовал превью старым
ИГРОВЫМ языком (прыгающие буквы, кружки с каймой, цветные ушки), снятым
пользователем 17.10. Здесь всё превью идёт через `style_cards.py` — ту
самую принятую систему оформления, то есть что на карточке, то и в ролике.

  python3 review_fullcycle.py <scenes.json> [порт]      # из папки проекта

Две вкладки:
  ЧТО УМЕЕМ   — витрина всех типов: статика и движение, с замерами времени;
  ЭЛЕМЕНТЫ    — предложения по сценам, каждое с ✓/✕ (решает пользователь).

Файлы в папке проекта:
  elements.json  — элементы (правит дашборд)
  images/        — кадры сцен (фон превью)
  elements/      — отрисованные превью
"""
import base64
import html
import http.server
import json
import os
import socket
import subprocess
import sys
import tempfile
import urllib.parse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
# template — ради voice_note.py (локальный whisper), тот же, что у боевого дашборда
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "template"))
import style_cards as sc

# ВИТРИНА ЖИВЁТ В ОДНОМ МЕСТЕ, А НЕ В ПАПКЕ ПРОЕКТА (поймано 18.10 соседней
# вкладкой): превью «что умеем» и «предложения» рисуются один раз и лежат
# у витрины. Раньше они искались относительно папки ПРОЕКТА, и в чужом
# проекте обе вкладки открывались пустыми — выглядело как «превью вообще
# не нарисованы». Теперь берём их по абсолютному пути и отдаём через
# маршрут /vitrina/..., а если папки нет — вкладку просто не показываем.
VITRINA = os.path.expanduser(os.environ.get("VIDEORYAD_VITRINA",
                                            "~/projects/fullcycle-vitrina-1810"))

# ТРИ РАЗНЫХ ПУТИ, И ВИДИМАЯ ЧАСТЬ КАРТОЧКИ БЕРЁТ НЕ ТОТ, ЧТО КАЖЕТСЯ
# (26.10): плитка элемента → `elements/thumbs/<key>.jpg` 640x360 · плитка
# «вся сцена целиком» → `scene_previews/scene_NNN.mp4` + постер
# `scene_previews/mid/scene_NNN.jpg` · а `elements/<key>.jpg|.mp4` показывается
# ТОЛЬКО в скрытом блоке «разобрать по элементам». Кто кладёт превью (в том
# числе будущая облачная отрисовка) — кладёт во ВСЕ ТРИ, иначе прогон
# «успешный», а дашборд пустой.
ELEM_DIR = "elements"
IMG_DIR = "images"
ELEM_JSON = "elements.json"

# ---- типы новой системы: как называется, чем рисуется, во что ложится ----
TYPES = {
    "tag":      ("надпись на кадре", "накладка", "красная пульсирующая точка, фраза крупно и строка «дата · источник» под ней"),
    "lower":    ("подпись-реплика", "накладка", "имя говорящего своим цветом + слова, снизу по центру"),
    "reply":    ("чужая реплика", "накладка", "ответ второго участника, его закреплённым цветом"),
    "live":     ("ожившее фото", "кадр", "медленный зум в контейнере + мягкий блик"),
    "person":   ("карточка человека", "вставка", "фото в красной рамке, имя, факты моноширинным"),
    "quote":    ("цитата", "вставка", "крупная красная кавычка, одно слово акцентом"),
    "bullets":  ("пункты", "вставка", "эпиграф, красные квадраты, пункты, сноска"),
    "timeline": ("хронология", "вставка", "линия прочерчивается, горячие точки красным"),
    "forces":   ("расстановка сил", "вставка", "кто чего хочет — когда цифр в сюжете нет"),
    "scroll":   ("прокрутка страницы", "вставка", "полотно едет как страница сайта, с остановками на блоках"),
    "strip":    ("лента лиц", "вставка", "карточки в ряд, прокрутка вбок"),
    "tape":     ("лента-хронология вбок", "вставка", "ось времени едет справа налево: год, событие, фото; прошедшее уходит за край"),
}
PROPOSALS = [
    # (картинка, клип, заголовок, статус, описание)
    ("03-stop-kadr.jpg", None, "СТОП-КАДР С ВЫНОСКАМИ", "взято",
     "Кружок прямо на лице или предмете, от него тонкая красная линия к подписи: имя крупно, роль мелким. Кадр замирает и обесцвечивается."),
    ("04-naezd.jpg", None, "НАЕЗД НА ДЕТАЛЬ", "взято",
     "Рамка на фрагменте кадра и врезка с увеличением: предмет в руках, лицо в толпе, строка документа."),
    ("05-skan.jpg", None, "СКАН ПУБЛИКАЦИИ", "взято",
     "Цитата СМИ как вырезка из статьи. Маркер ЖИВОЙ: жёлтая полоса закрашивает строку слева направо, с неровным краем и перелётом за последнее слово."),
    ("06-shema-svyazey.jpg", None, "СХЕМА СВЯЗЕЙ", "взято",
     "Кто с кем: узлы с портретами, линии, красным — звено, о котором спорят."),
    ("07-delenie-ekrana.jpg", None, "ДЕЛЕНИЕ ЭКРАНА", "взято",
     "Два кадра встык через красную черту: кто против кого, что ответили."),
    ("08-udar.jpg", "08-udar.mp4", "УДАР НА КЛЮЧЕВОЙ ФРАЗЕ", "взято",
     "Кадр идёт, затем МГНОВЕННОЕ затемнение одним кадром и слово на весь экран, под ним прочерчивается красная черта."),
    ("09-begushchaya.jpg", "09-begushchaya.mp4", "БЕГУЩАЯ СТРОКА", "взято",
     "Лента заголовков едет справа налево непрерывно, слева красная плашка «СРОЧНО»."),
    ("10-itog.jpg", None, "ИТОГ ГЛАВЫ", "взято",
     "Три вывода с номерами перед следующей частью — будут приходить по очереди."),
    ("11a-chernaya.jpg", None, "ПЛАШКА «КТО ЕСТЬ КТО» · чёрная", "взято, цвет выбирается",
     "Справка в углу при первом появлении человека. Чёрная подложка — как сейчас."),
    ("11b-fioletovaya.jpg", None, "та же плашка · тёмно-фиолетовая", "вариант цвета", ""),
    ("11c-sinyaya.jpg", None, "та же плашка · тёмно-синяя", "вариант цвета", ""),
    ("11d-grafit.jpg", None, "та же плашка · графит с синим отливом", "вариант цвета", ""),
    ("01-glava.jpg", None, "КАРТОЧКА-РАЗДЕЛИТЕЛЬ ГЛАВЫ", "ждёт решения",
     "«ГЛАВА 1 · КТО СИДИТ РЯДОМ». Делалась для документального формата, в новую систему не перенесена."),
    ("02-fakt.jpg", None, "КАРТОЧКА-ФАКТ", "ждёт решения",
     "Одна формулировка на весь экран, под ней красная черта и пояснение."),
]

FULLSCREEN = {"person", "quote", "bullets", "timeline", "forces", "scroll", "strip", "tape"}


# ---------------- данные ----------------
def load_elems():
    if os.path.exists(ELEM_JSON):
        try:
            d = json.load(open(ELEM_JSON, encoding="utf-8"))
            if isinstance(d, dict) and "items" in d:
                return d
        except ValueError:
            pass
    return {"items": []}


def save_elems(d):
    json.dump(d, open(ELEM_JSON, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


SCENE_JSON = "scenes_review.json"
PREV_DIR = "scene_previews"


def load_scene_review():
    if os.path.exists(SCENE_JSON):
        try:
            d = json.load(open(SCENE_JSON, encoding="utf-8"))
            if isinstance(d, dict):
                return d
        except ValueError:
            pass
    return {}


def save_scene_review(d):
    json.dump(d, open(SCENE_JSON, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


def scene_preview(sid):
    """Композит сцены: видео и постер. Их кладёт рабочая вкладка по мере
    готовности, поэтому отсутствие файла — не ошибка, а «ещё считается»."""
    mp4 = os.path.join(PREV_DIR, f"scene_{int(sid):03d}.mp4")
    jpg = os.path.join(PREV_DIR, f"scene_{int(sid):03d}.jpg")
    return (mp4 if os.path.exists(mp4) else None,
            jpg if os.path.exists(jpg) else None)


MID_DIR = os.path.join(PREV_DIR, "mid")


def scene_mid(sid):
    """Кадр из СЕРЕДИНЫ композита — постер ячейки «вся сцена целиком».

    18.10: ячейка рисовалась чёрным прямоугольником и читалась как «ничего
    нет», хотя композит есть: просто первые кадры клипа тёмные. Кадры
    нарезаются один раз фоновым прогревом при старте сервера и кешируются.
    """
    f = os.path.join(MID_DIR, f"scene_{int(sid):03d}.jpg")
    return f if os.path.exists(f) else None


def warm_mid_posters():
    """Нарезает недостающие кадры-середины. Зовётся в фоне при старте."""
    if not os.path.isdir(PREV_DIR):
        return
    os.makedirs(MID_DIR, exist_ok=True)
    made = 0
    for name in sorted(os.listdir(PREV_DIR)):
        if not name.endswith(".mp4"):
            continue
        out = os.path.join(MID_DIR, name[:-4] + ".jpg")
        src = os.path.join(PREV_DIR, name)
        if os.path.exists(out) and os.path.getmtime(out) >= os.path.getmtime(src):
            continue
        try:
            r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                "-of", "csv=p=0", src], capture_output=True, text=True)
            dur = float(r.stdout.strip() or 0)
            subprocess.run(["nice", "-n", "19", "ffmpeg", "-v", "error", "-y",
                            "-ss", str(max(dur / 2, 0.1)), "-i", src, "-frames:v", "1",
                            "-vf", "scale=640:-1", out], capture_output=True)
            made += 1
        except Exception:
            pass
    if made:
        print(f"кадры-середины для ячеек: {made}", flush=True)


def find_item(d, key):
    for it in d.get("items", []):
        if it.get("key") == key:
            return it
    return None


def scene_frame(sid):
    for name in (f"scene_{int(sid):03d}.jpg", f"scene_{int(sid):03d}.png"):
        p = os.path.join(IMG_DIR, name)
        if os.path.exists(p):
            return p
    return None


# ---------------- превью ----------------
def render_preview(it):
    """Рисует превью элемента ТЕМИ ЖЕ функциями, что пойдут в ролик."""
    os.makedirs(ELEM_DIR, exist_ok=True)
    key, tp = it.get("key", "x"), it.get("type")
    wm = it.get("watermark", "ДО ПРИГОВОРА")
    base = scene_frame(it.get("scene", 1))
    out_png = os.path.join(ELEM_DIR, f"{key}.jpg")
    out_mp4 = os.path.join(ELEM_DIR, f"{key}.mp4")

    # 1) УЖЕ ОТРИСОВАНО — НЕ ПЕРЕРИСОВЫВАТЬ (26.10, улов `usuario-e8`).
    #    Проверка стояла ТОЛЬКО у `datamap`, у остальных видов рендер был
    #    безусловный: дашборд на 12 элементах вис на первом, папка `elements/`
    #    оставалась пустой, процесс приходилось убивать.
    if os.path.exists(out_mp4) or os.path.exists(out_png):
        return (out_png if os.path.exists(out_png) else None,
                out_mp4 if os.path.exists(out_mp4) else None)

    # 2) СЧИТАТЬ НА МАШИНЕ ПОЛЬЗОВАТЕЛЯ НЕЛЬЗЯ (его прямое слово 23.10:
    #    «ни в коем случае не использовать ресурсы компьютера»). Рисовалка
    #    элемента — это тот же `render_anim`, что в ролике, секунды-минуты
    #    счёта на кадр. Поэтому по умолчанию НЕ РИСУЕМ, а говорим, чем
    #    отрисовать в облаке. Снимается переменной, как и у карточек.
    if os.environ.get("VIDEORYAD_LOCAL_OK") != "1":
        print(f"  элемент «{key}»: превью не отрисовано — счёт на машине "
              f"пользователя запрещён. Отрисуй в облаке "
              f"(fullcycle/cards_cloud.py) или поставь VIDEORYAD_LOCAL_OK=1, "
              f"если это крайний случай.", flush=True)
        return (None, None)

    if tp == "datamap":
        # анимированная дата-карта (fullcycle/datamap.py, описание — DATAMAP.md)
        import subprocess as _sp
        import datamap as dm
        if not os.path.exists(out_mp4):
            dm.datamap(out_mp4,
                       kick=it.get("kick", ""), title=it.get("title", ""),
                       title2=it.get("title2", ""),
                       period=tuple(it.get("period", ("", ""))),
                       target=it["target"], sources=it["sources"],
                       series=it.get("series"), counters=it.get("counters", ()),
                       chronicle=it.get("chronicle", ()),
                       events_list=it.get("events_list", ()),
                       anchor_labels=tuple(it.get("anchor_labels", ())),
                       region=tuple(it["region"]) if it.get("region") else None,
                       city_labels=tuple(it.get("city_labels", ())),
                       source=it.get("source", ""), watermark=wm,
                       seconds=float(it.get("dur", 14.0)),
                       n_tracks=int(it.get("n_tracks", 700)))
        # кадр для дашборда вынимаем из готового клипа: вторая отрисовка
        # стоила бы столько же, сколько весь рендер
        _sp.run(["ffmpeg", "-v", "error", "-y", "-ss",
                 f"{float(it.get('dur', 14.0)) * 0.72:.1f}", "-i", out_mp4,
                 "-frames:v", "1", "-vf", "scale=out_range=tv", "-frames:v", "1", "-q:v", "3", out_png], check=False)
        return out_png, out_mp4

    if tp == "tag":
        if not base:
            return None, None
        ov = sc.kicker_overlay(None, text=it.get("text", ""), sub=it.get("sub"), watermark=wm, t=None)
        from PIL import Image
        im = Image.open(base).convert("RGBA").resize((sc.W, sc.H))
        Image.alpha_composite(im, ov).convert("RGB").save(out_png, quality=88)
        dur = float(it.get("dur", 4.0))

        def frame(t=None, **k):
            b = sc.live_photo(base, sc.W, sc.H, t=t)
            o = sc.kicker_overlay(None, text=it.get("text", ""), sub=it.get("sub"),
                                  watermark=wm, t=t)
            return Image.alpha_composite(b.convert("RGBA"), o).convert("RGB")
        sc.render_anim(frame, {}, dur, out_mp4, sfx_out=False)
        return out_png, out_mp4

    if tp == "lower" and base:
        kw = dict(base_photo=base, speaker=it.get("speaker", ""), words=it.get("text", ""),
                  speaker_idx=int(it.get("speaker_idx", 0)), kick=it.get("kick"),
                  kick_sub=it.get("kick_sub"), watermark=wm)
        sc.lower_third(out_png, **kw)
        sc.render_anim(sc.lower_third, kw, float(it.get("dur", 6.0)), out_mp4, sfx_out=False)
        return out_png, out_mp4

    if tp == "reply" and base:
        from PIL import Image
        png = os.path.join(ELEM_DIR, f"{key}_ov.png")
        sc.reply_overlay(png, it.get("speaker", ""), it.get("text", ""),
                         int(it.get("speaker_idx", 1)))
        im = Image.open(base).convert("RGBA").resize((sc.W, sc.H))
        Image.alpha_composite(im, Image.open(png)).convert("RGB").save(out_png, quality=88)
        return out_png, None

    if tp == "live" and base:
        sc.live_photo(base, sc.W, sc.H, t=None).save(out_png, quality=88)
        sc.render_anim(lambda t=None, **k: sc.live_photo(base, sc.W, sc.H, t=t), {},
                       float(it.get("dur", 6.0)), out_mp4, sfx_out=False)
        return out_png, out_mp4

    if tp == "person":
        sc.person(out_png, name=it.get("name", ""), photo=it.get("photo") or base or "",
                  facts=it.get("facts", []), kick=it.get("kick", ""),
                  source=it.get("source", ""), watermark=wm)
        sc.render_anim(sc.person, dict(name=it.get("name", ""), photo=it.get("photo") or base or "",
                                       facts=it.get("facts", []), kick=it.get("kick", ""),
                                       source=it.get("source", ""), watermark=wm),
                       float(it.get("dur", 5.0)), out_mp4, anim_seconds=2.0, sfx_out=False)
        return out_png, out_mp4

    if tp == "quote":
        kw = dict(text=it.get("text", ""), author=it.get("author", ""),
                  source=it.get("source", ""), watermark=wm, accent=it.get("accent"))
        sc.quote(out_png, **kw)
        sc.render_anim(sc.quote, kw, float(it.get("dur", 6.0)), out_mp4,
                       anim_seconds=2.6, sfx_out=False)
        return out_png, out_mp4

    if tp == "bullets":
        sc.bullets(out_png, kick=it.get("kick", ""), items=it.get("items", []),
                   note=it.get("note"), source=it.get("source", ""), watermark=wm)
        sc.render_anim(sc.bullets, dict(kick=it.get("kick", ""), items=it.get("items", []),
                                        note=it.get("note"), source=it.get("source", ""),
                                        watermark=wm),
                       float(it.get("dur", 5.0)), out_mp4, anim_seconds=2.2, sfx_out=False)
        return out_png, out_mp4

    if tp == "timeline":
        kw = dict(kick=it.get("kick", ""), title=it.get("title", ""),
                  events=it.get("events", []), note=it.get("note"),
                  source=it.get("source", ""), watermark=wm)
        sc.timeline(out_png, **kw)
        sc.render_anim(sc.timeline, kw, float(it.get("dur", 10.0)), out_mp4,
                       anim_seconds=float(it.get("anim", 7.0)), sfx_out=False)
        return out_png, out_mp4

    if tp == "forces":
        kw = dict(kick=it.get("kick", ""), title=it.get("title", ""),
                  rows=it.get("rows", []), note=it.get("note"),
                  source=it.get("source", ""), watermark=wm)
        sc.forces(out_png, **kw)
        sc.render_anim(sc.forces, kw, float(it.get("dur", 7.0)), out_mp4,
                       anim_seconds=float(it.get("anim", 4.0)), sfx_out=False)
        return out_png, out_mp4

    if tp == "scroll":
        page = sc.page_canvas(it.get("blocks", []), kick=it.get("kick", ""),
                              title=it.get("title", ""), meta=it.get("meta", ""), watermark=wm)
        page["im"].resize((sc.W // 2, page["im"].height // 2)).save(out_png, quality=86)
        sc.scroll_clip(page, out_mp4, seconds=float(it.get("dur", 14.0)),
                       direction=it.get("dir", "up"), hold=float(it.get("hold", 1.0)),
                       sfx_out=False)
        return out_png, out_mp4

    if tp == "tape":
        tape = sc.tape_canvas(it.get("events", []), kick=it.get("kick", ""),
                              title=it.get("title", ""), watermark=wm,
                              kind=it.get("kind", "chrono"))
        tape["im"].resize((tape["im"].width // 3, sc.H // 3)).save(out_png, quality=86)
        sc.scroll_clip(tape, out_mp4, seconds=float(it.get("dur", 14.0)),
                       direction=it.get("dir", "left"), hold=float(it.get("hold", 1.3)),
                       sfx_out=False)
        return out_png, out_mp4

    if tp in ("line", "pie", "stack", "cartogram", "scatter", "multiples",
              "funnel", "heatmap", "treemap", "gantt", "slope"):
        # диаграммы (fullcycle/charts.py): линейная, круговая,
        # накопительная, картограмма. Поля элемента совпадают с
        # аргументами функции, служебные ключи дашборда отбрасываем.
        import charts as ch
        fn = {"line": ch.line, "pie": ch.pie, "stack": ch.stack,
              "cartogram": ch.cartogram, "scatter": ch.scatter,
              "multiples": ch.multiples, "funnel": ch.funnel,
              "heatmap": ch.heatmap, "treemap": ch.treemap,
              "gantt": ch.gantt, "slope": ch.slope}[tp]
        skip = {"type", "key", "dur", "anim", "scene", "at", "after",
                "status", "comment", "photo", "approved"}
        kw = {k: v for k, v in it.items() if k not in skip}
        kw["watermark"] = wm
        fn(out_png, **kw)
        sc.render_anim(fn, kw, float(it.get("dur", 9.0)), out_mp4,
                       anim_seconds=float(it.get("anim", 5.5)), sfx_out=False)
        return out_png, out_mp4

    if tp == "poster":
        # плакат-инфографика: один кадр со всем сюжетом (fullcycle/poster.py)
        import poster as po
        skip = {"type", "key", "dur", "anim", "scene", "at", "after",
                "status_", "comment", "approved"}
        kw = {k: v for k, v in it.items() if k not in skip}
        kw["watermark"] = wm
        po.poster(out_png, **kw)
        sc.render_anim(po.poster, kw, float(it.get("dur", 8.0)), out_mp4,
                       anim_seconds=0.2, sfx_out=False)
        return out_png, out_mp4

    if tp == "strip":
        strip = sc.strip_canvas(it.get("cards", []), kick=it.get("kick", ""), watermark=wm)
        strip["im"].resize((strip["im"].width // 3, sc.H // 3)).save(out_png, quality=86)
        sc.scroll_clip(strip, out_mp4, seconds=float(it.get("dur", 11.0)),
                       direction=it.get("dir", "left"), hold=float(it.get("hold", 1.0)),
                       sfx_out=False)
        return out_png, out_mp4
    return None, None


# ---------------- страница ----------------
CSS = """
body{background:#0c0c0d;color:#e8e8e8;font:14px/1.5 system-ui,Segoe UI,Arial;margin:0}
a{color:#eabd23}
header{position:sticky;top:0;background:#111;border-bottom:1px solid #26262a;padding:14px 26px;z-index:9}
h1{font:600 19px/1.2 system-ui;margin:0 0 4px}
.sub{color:#8d8d92;font-size:12px}
.tabs{margin-top:10px}
.tabs button{background:#1a1a1d;color:#cfcfcf;border:1px solid #2e2e33;padding:7px 16px;
 border-radius:3px;cursor:pointer;margin-right:8px;font-size:13px}
.tabs button.on{background:#b92526;border-color:#b92526;color:#fff}
main{padding:22px 26px 80px}
.card{background:#141416;border:1px solid #232327;border-radius:4px;margin:0 0 22px;overflow:hidden}
.card.ok{border-color:#2f7d4f}.card.no{border-color:#5a2222;opacity:.55}
.head{display:flex;align-items:center;gap:12px;padding:12px 16px;border-bottom:1px solid #232327}
.tag{background:#b92526;color:#fff;font-size:11px;letter-spacing:.08em;padding:3px 9px;border-radius:2px}
.kind{color:#eabd23;font-size:11px;letter-spacing:.1em;text-transform:uppercase}
.desc{color:#9a9aa0;font-size:12px}
.body{padding:14px 16px}
.row{display:flex;gap:16px;flex-wrap:wrap}
.row>div{flex:1 1 440px;min-width:300px}
img,video{width:100%;border-radius:3px;background:#000;display:block}
.cap{color:#7f7f86;font-size:11px;margin:6px 0 0;letter-spacing:.04em}
.btns{display:flex;gap:10px;padding:0 16px 14px}
.btns button{flex:0 0 auto;padding:8px 20px;border-radius:3px;border:1px solid #2e2e33;
 background:#1a1a1d;color:#ddd;cursor:pointer}
.btns .y{border-color:#2f7d4f}.btns .n{border-color:#5a2222}
.txt{color:#cfcfd4;font-size:13px;margin:0 0 10px}
.meta{color:#76767c;font-size:12px}
.sec{color:#eabd23;letter-spacing:.14em;font-size:12px;margin:30px 0 12px;text-transform:uppercase}
.note{background:#17171a;border-left:3px solid #b92526;padding:10px 14px;margin:0 0 18px;color:#b9b9bf;font-size:13px}
.mic{padding:8px 14px;border:1px solid #3a3d48;background:#2a2c33;color:#ddd;border-radius:3px;cursor:pointer}
.mic:active{background:#5a1e1e;border-color:#8a2b2b}
.mic.rec{background:#b92526;border-color:#b92526;color:#fff;font-weight:600}
.cmt{padding:0 16px 14px}
.cmt .said{background:#15171c;border-left:3px solid #eabd23;padding:9px 12px;margin:8px 0 0;
 color:#dcdce2;font-size:13px;white-space:pre-wrap}
.cmt .hint{color:#76767c;font-size:12px;margin-left:10px}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(230px,1fr));gap:12px;margin:0 0 26px}
.tile{background:#121216;border:1px solid #2f7d4f;border-radius:4px;overflow:hidden}
.tile img{width:100%;display:block}
.tnum{padding:7px 10px;color:#9fd3b4;font-size:12px;letter-spacing:.08em;text-transform:uppercase}
.trow{display:flex;align-items:center;gap:10px;padding:8px 10px}
.trow button{padding:4px 10px;font-size:12px;background:#1a1a1d;color:#ddd;
 border:1px solid #5a2222;border-radius:3px;cursor:pointer}
.det{border-top:1px solid #232327;background:#101013}
.sub{border-bottom:1px solid #1e1e22}
@media(max-width:760px){.grid{grid-template-columns:repeat(2,1fr)}}
.cards{display:grid;grid-template-columns:repeat(2,1fr);gap:20px;align-items:start}
.scard{background:#0e0e11;border:1px solid #2b2b33;border-radius:7px;overflow:hidden}
.scard.no{border-color:#5a2222}
.scard.open{grid-column:1/-1}
.scard .cells{display:grid;grid-template-columns:repeat(4,1fr);gap:8px;padding:12px 14px 2px}
.cell{background:#000;border:1px solid #26262c;border-radius:4px;overflow:hidden;position:relative}
.cell img{width:100%;display:block;aspect-ratio:16/9;object-fit:cover}
.cell video{width:100%;display:block}
.cell .cnum{color:#e8c46a;font-weight:700;font-size:11px}
.cell .cname{display:block;padding:5px 6px;color:#9a9aa2;font-size:10px;line-height:1.25;
 letter-spacing:.03em;background:#141418;text-align:center}
.cell .stub{aspect-ratio:16/9;display:flex;align-items:center;justify-content:center;
 color:#6f6f78;font-size:11px;background:#0b0b0e}
.vcell{cursor:pointer}
.vcell .stub.play{color:#fff;font-size:30px;background:#141418;border:1px solid #b92526}
.pbadge{position:absolute;left:50%;top:calc(50% - 10px);transform:translate(-50%,-50%);
 width:46px;height:46px;line-height:44px;text-align:center;border-radius:50%;
 background:rgba(8,8,10,.62);border:2px solid #fff;color:#fff;font-size:18px;pointer-events:none}
.vcell:hover .pbadge{background:rgba(185,37,38,.85)}
.vcell:hover .stub.play{background:#b92526}
@media(max-width:1400px){.scard .cells{grid-template-columns:repeat(3,1fr)}}
.scard .sostav{padding:9px 14px 0;color:#eabd23;font-size:12px;letter-spacing:.04em}
.scard .stext{padding:6px 14px 0;color:#9c9ca4;font-size:12px;margin:0}
.scard .btns{padding:12px 14px}
.scard .btns button{padding:7px 14px;font-size:13px}
.scard .det{border-top:1px solid #232327;background:#101013;padding:12px 14px 2px}
.scard .det .card{margin:0 0 14px}
@media(max-width:1100px){.cards{grid-template-columns:1fr}}
.scene{background:#0e0e11;border:1px solid #2b2b33;border-radius:7px;margin:0 0 46px;overflow:hidden}
.scard .stitle{background:#191920;border-bottom:2px solid #b92526;padding:11px 14px}
.scard .sname{font:600 17px/1.2 system-ui;letter-spacing:.05em;color:#fff}
.scard .smeta{font:400 12px/1.2 system-ui;color:#9a9aa2;letter-spacing:.02em}
.scene .stitle{position:sticky;top:0;z-index:6;background:#191920;border-bottom:2px solid #b92526;
 padding:13px 18px;display:flex;align-items:center;gap:18px;flex-wrap:wrap}
.scene .sname{font:600 20px/1.2 system-ui;letter-spacing:.06em;color:#fff}
.scene .smeta{font:400 13px/1.2 system-ui;color:#9a9aa2;letter-spacing:.02em}
.scene .sbody{padding:14px 18px 20px;background:#0e0e11}
.scene .card{margin:0 0 16px;background:#141418;border-color:#2a2a31}
.scene .cmt{padding-left:0}
.card{position:relative}
.enum{position:absolute;top:10px;right:14px;color:#6f6f78;font-size:11px;letter-spacing:.1em}
"""

JS = """
function tab(n){document.querySelectorAll('[data-pane]').forEach(e=>e.style.display=(e.dataset.pane==n?'block':'none'));
document.querySelectorAll('.tabs button').forEach(b=>b.classList.toggle('on',b.dataset.t==n));}
async function reopenScene(sid){
  await fetch("/scene?sid="+sid,{method:"POST",headers:{"Content-Type":"application/json"},
                                 body:JSON.stringify({reopen:true})});
  location.reload();
}
async function markScene(sid,v){
  await fetch("/scene?sid="+sid,{method:"POST",headers:{"Content-Type":"application/json"},
                                 body:JSON.stringify({approved:v})});
  location.reload();
}
function toggleDet(sid){
  const d=document.getElementById("det"+sid), b=document.getElementById("detb"+sid);
  const card=document.getElementById("sc"+sid);
  const on=d.style.display==="none";
  d.style.display=on?"block":"none";
  if(card)card.classList.toggle("open",on);   /* раскрытая сцена занимает всю ширину */
  if(b)b.textContent=on?"свернуть разбор":"разобрать по элементам";
  if(on&&card)card.scrollIntoView({block:"nearest"});
}
/* Видео сцены НЕ грузится, пока он сам не ткнёт в постер: сорок пять
   композитов разом превратили бы страницу в кирпич. */
function playScene(sid){
  const card=document.getElementById("sc"+sid);
  const src=card&&card.dataset.mp4;
  const h=document.getElementById("cmsg_s"+sid);
  if(!src){if(h)h.textContent="композит сцены ещё считается";return;}
  const box=document.getElementById("vcell"+sid);
  if(!box)return;
  box.innerHTML='<video src="/'+src+'" controls autoplay playsinline></video>'+
                '<span class="cname">вся сцена целиком</span>';
  box.onclick=null;
}
function fullScene(sid){
  const card=document.getElementById("sc"+sid);
  const src=card&&card.dataset.mp4;
  const h=document.getElementById("cmsg_s"+sid);
  if(!src){if(h)h.textContent="композит сцены ещё считается";return;}
  /* ПОЛНЫЙ ЭКРАН НАД СТРАНИЦЕЙ, А НЕ ВМЕСТО НЕЁ (user, 20.10: «открывается
     в этом же окне, закрываешь — весь дашборд пропадает»). Никаких
     window.open: заблокированное окно браузер открывает в текущей вкладке
     и дашборд теряется. Только оверлей + запрос настоящего фуллскрина на
     САМ оверлей, чтобы кнопка закрытия оставалась видна. */
  let ov=document.getElementById("fsov");
  if(ov)ov.remove();
  ov=document.createElement("div"); ov.id="fsov";
  ov.style.cssText="position:fixed;inset:0;background:#000;z-index:99999;display:flex;"+
    "align-items:center;justify-content:center";
  const v=document.createElement("video");
  v.src="/"+src; v.controls=true; v.autoplay=true; v.playsInline=true;
  v.style.cssText="max-width:100%;max-height:100%;position:relative;z-index:1";
  const cl=document.createElement("button");
  cl.textContent="\u2715 закрыть";
  /* 23.10: в полноэкранном кнопка не срабатывала — она лежала под видео и
     клик до неё не доходил. Теперь свой слой поверх, крупная зона нажатия
     и pointerdown: он срабатывает раньше, чем контролы видео перехватят
     событие. */
  cl.style.cssText="position:fixed;top:16px;right:20px;z-index:100001;padding:14px 22px;"+
    "font-size:17px;font-weight:600;background:#b92526;color:#fff;border:0;"+
    "border-radius:8px;cursor:pointer;box-shadow:0 2px 14px rgba(0,0,0,.6)";
  function close(){
    const o=document.getElementById("fsov");
    if(o){const vv=o.querySelector("video"); if(vv){try{vv.pause();}catch(e){}} o.remove();}
    if(document.fullscreenElement){
      try{const r=document.exitFullscreen(); if(r&&r.catch)r.catch(function(){});}catch(e){}
    }
    document.removeEventListener("keydown",onkey);
  }
  function onkey(e){if(e.key==="Escape")close();}
  cl.onpointerdown=function(e){e.preventDefault();e.stopPropagation();close();};
  cl.onclick=function(e){e.preventDefault();e.stopPropagation();close();};
  ov.onclick=function(e){if(e.target===ov)close();};
  v.ondblclick=close;                       /* двойной клик по видео — тоже закрыть */
  document.addEventListener("keydown",onkey);
  ov.appendChild(v); ov.appendChild(cl);
  document.body.appendChild(ov);
  /* НАСТОЯЩИЙ ФУЛЛСКРИН НЕ ЗАПРАШИВАЕМ (user, 26.10: «нажал во весь экран —
     замер экран, закрыть не могу; нажал Escape — что-то свернулось
     непонятно»). Escape в режиме requestFullscreen перехватывает САМ
     браузер: он выходит из полного экрана и НЕ доставляет keydown странице,
     поэтому обработчик закрытия не срабатывал, а чёрный слой оставался —
     и выглядело это как зависший экран. Оверлей `position:fixed;inset:0`
     и так занимает весь экран, фуллскрин ему не нужен. */
  v.addEventListener("error",function(){
    cl.textContent="✕ закрыть (видео не открылось)";});
}
async function mark(k,v){await fetch('/elem?key='+encodeURIComponent(k),{method:'POST',
 body:JSON.stringify({approved:v})});location.reload();}
async function render(k,btn){btn.textContent='рисую…';await fetch('/render?key='+encodeURIComponent(k),{method:'POST'});location.reload();}

/* ГОЛОСОВОЙ КОММЕНТАРИЙ К ЭЛЕМЕНТУ (user, 18.10).
   ПЕРЕКЛЮЧАТЕЛЬ, А НЕ УДЕРЖАНИЕ (его правка в тот же день): «нажимаешь её,
   и просто говоришь, и появляется надпись, что я говорю». Порог удержания
   из боевого review.py здесь только мешал — он нажимал и отпускал, запись
   обрывалась на полуслове. Поэтому: нажал — пошла запись с таймером, руки
   свободны; нажал второй раз — стоп и расшифровка. Удержания нет вовсе.
   Текст появляется на карточке сам, без перезагрузки страницы. */
let _rec=null,_chunks=[],_recKey=null,_tick=null,_t0=0;
function micEnvBad(){return (!window.isSecureContext||!navigator.mediaDevices||!window.MediaRecorder);}
window.addEventListener("load",function(){
  if(micEnvBad()){
    const b=document.createElement("div");
    b.style.cssText="position:sticky;top:0;z-index:9999;background:#b00;color:#fff;padding:10px 14px;font:bold 15px system-ui;text-align:center";
    b.textContent="⚠ браузер запретил микрофон: страница открыта как "+location.origin+
      ". Открой http://localhost:"+(location.port||"")+"/review.html — по IP микрофон не работает нигде.";
    document.body.insertBefore(b,document.body.firstChild);
  }
});
function micBtn(k){return document.querySelector('[data-mic="'+k+'"]');}
function micSay(k,t){const m=document.getElementById("cmsg_"+k); if(m) m.textContent=t;}
function micFace(k,t,on){const b=micBtn(k); if(!b)return; b.textContent=t; b.classList.toggle("rec",!!on);}
function micTimer(k){
  clearInterval(_tick); _t0=Date.now();
  _tick=setInterval(function(){
    const s=Math.floor((Date.now()-_t0)/1000);
    micFace(k,"⏺ идёт запись "+Math.floor(s/60)+":"+String(s%60).padStart(2,"0")+" — нажми, чтобы закончить",true);
  },250);
}
function micShowText(k,txt){
  const box=document.getElementById("csaid_"+k);
  if(!box)return;
  box.style.display="block";
  box.firstChild ? (box.childNodes[0].textContent=txt) : (box.textContent=txt);
}
async function micToggle(k){
  if(_rec){                                  /* второе нажатие — стоп */
    if(_recKey!==k){micSay(k,"идёт запись по другому элементу — закончи её");return;}
    clearInterval(_tick);
    micFace(k,"… расшифровываю, несколько секунд",false);
    try{_rec.stop();}catch(e){}
    return;
  }
  if(micEnvBad()){micSay(k,"⚠ микрофон недоступен по этому адресу");return;}
  try{
    const stream=await navigator.mediaDevices.getUserMedia({audio:true});
    const rec=new MediaRecorder(stream);_rec=rec;_recKey=k;_chunks=[];
    rec.ondataavailable=function(e){if(e.data.size)_chunks.push(e.data);};
    rec.onstop=async function(){
      stream.getTracks().forEach(function(t){t.stop();});
      _rec=null;_recKey=null;clearInterval(_tick);
      micFace(k,"… расшифровываю, несколько секунд",false);
      micSay(k,"… расшифровываю на этой машине");
      const fr=new FileReader();
      fr.onloadend=async function(){
        const b64=String(fr.result).split(",")[1]||"";
        try{
          const r=await fetch("/voice",{method:"POST",headers:{"Content-Type":"application/json"},
                                        body:JSON.stringify({audio:b64})});
          const j=await r.json();const txt=(j.text||"").trim();
          micFace(k,"🎤 сказать, что не так",false);
          if(!txt){micSay(k,"не разобрал — попробуй ещё раз, говори чуть ближе к микрофону");return;}
          const url=(k[0]==="s"&&/^s[0-9]+$/.test(k)) ? ("/scene?sid="+k.slice(1))
                                                     : ("/elem?key="+encodeURIComponent(k));
          const rr=await fetch(url,{method:"POST",
            headers:{"Content-Type":"application/json"},body:JSON.stringify({comment:txt})});
          const jj=await rr.json();
          micShowText(k,(jj.comment||txt));
          micSay(k,"записано");
        }catch(e){micFace(k,"🎤 сказать, что не так",false);micSay(k,"расшифровка не ответила — напиши текстом");}
      };
      fr.readAsDataURL(new Blob(_chunks,{type:"audio/webm"}));
    };
    rec.start();
    micTimer(k);
    micSay(k,"говори — руки свободны, нажми кнопку ещё раз, когда закончишь");
  }catch(e){micSay(k,"⚠ микрофон не дали: "+(e&&e.name||""));}
}
async function clearComment(k){
  const url=(k[0]==="s"&&/^s[0-9]+$/.test(k)) ? ("/scene?sid="+k.slice(1))
                                            : ("/elem?key="+encodeURIComponent(k));
  await fetch(url,{method:"POST",headers:{"Content-Type":"application/json"},
                   body:JSON.stringify({comment_clear:true})});
  location.reload();
}
"""


def _vit(rel):
    """Путь к файлу витрины: на диске — абсолютный, в HTML — /vitrina/<rel>."""
    full = os.path.join(VITRINA, rel)
    return (full, "/vitrina/" + rel.replace(os.sep, "/"))


def _media_vit(png_rel, mp4_rel, cap):
    out = []
    if mp4_rel:
        full, url = _vit(mp4_rel)
        if os.path.exists(full):
            out.append(f'<div><video src="{url}" controls loop playsinline preload="none"></video>'
                       f'<p class="cap">{html.escape(cap)} · в движении</p></div>')
    if png_rel:
        full, url = _vit(png_rel)
        if os.path.exists(full):
            out.append(f'<div><img src="{url}" loading="lazy"><p class="cap">{html.escape(cap)} · кадр</p></div>')
    return "".join(out)


def _media(png, mp4, cap, lazy=False):
    """lazy=True — для разбора по элементам: он скрыт по умолчанию, и без
    этого браузер тянул бы метаданные двух-трёх десятков видео сразу при
    открытии страницы (18.10)."""
    out = []
    if mp4 and os.path.exists(mp4):
        pl = "none" if lazy else "metadata"
        out.append(f'<div><video src="/{mp4}" controls loop playsinline preload="{pl}"></video>'
                   f'<p class="cap">{html.escape(cap)} · в движении</p></div>')
    if png and os.path.exists(png):
        # В РАЗБОРЕ — МИНИАТЮРА, НЕ ПОЛНЫЙ КАДР (18.10): сорок шесть
        # полноразмерных весят 12 МБ, и браузер тянет их при открытии
        # страницы, даже пока разбор свёрнут (display:none картинки всё
        # равно грузятся). Крупнее 640 в разборе не нужно, полный размер —
        # по клику.
        thumb = os.path.join(os.path.dirname(png), "thumbs", os.path.basename(png))
        if lazy and os.path.exists(thumb):
            out.append(f'<div><img src="/{thumb}" loading="lazy" style="cursor:zoom-in" '
                       f'onclick="this.src=\'/{png}\'" title="нажми — полный размер">'
                       f'<p class="cap">{html.escape(cap)} · кадр</p></div>')
        else:
            lz = ' loading="lazy"' if lazy else ''
            out.append(f'<div><img src="/{png}"{lz}><p class="cap">{html.escape(cap)} · кадр</p></div>')
    return "".join(out) or '<div class="meta">превью ещё не нарисовано</div>'


def has_vitrina(sub):
    return os.path.isdir(os.path.join(VITRINA, sub))


def showcase_html(show_dir, times):
    """Витрина: что сборщик умеет прямо сейчас."""
    rows = [
        ("ЛЕНТА-ХРОНОЛОГИЯ ВБОК · новое 18.10", "tape_left.mp4", "tape.jpg",
         "Ось времени едет справа налево: год крупно, событие под осью, фото над ним, "
         "горячая точка красная. Прошедшее уходит за край — столько событий, сколько нужно, "
         "каждое приезжает крупно. Годится и под рейтинг: вместо года — место."),
        ("ПРОКРУТКА СТРАНИЦЫ · новое 18.10", "scroll_down.mp4", "page.jpg",
         "Полотно собирается один раз по правилам системы, камера едет сверху вниз "
         "с остановками на блоках. Что попадёт внутрь — дело сценария, форма одна."),
        ("ПРОКРУТКА СНИЗУ ВВЕРХ", "scroll_up.mp4", None,
         "То же полотно, обратный ход — для финала или для возврата к началу темы."),
        ("ЛЕНТА ЛИЦ ВБОК", "scroll_left.mp4", "strip.jpg",
         "Горизонтальная прокрутка портретов: кто есть кто в сюжете."),
        ("ХРОНОЛОГИЯ В ОДНОМ КАДРЕ · как вчера, со звуком", "timeline_yesterday.mp4", None,
         "Та самая вчерашняя: линия прочерчивается, засечки зажигаются по приходу линии, "
         "горячая вспыхивает красным. Здесь со звуковой дорожкой."),
        ("ХРОНОЛОГИЯ · сегодняшняя сборка", "card_timeline.mp4", "card_timeline.jpg",
         "Она же на материале ролика: даты из публикаций, 17.10 горячая."),
        ("ПУЛЬСИРУЮЩАЯ КРАСНАЯ ТОЧКА · хвост 17.10 закрыт", "dot_pulse.mp4", None,
         "Слой атрибуции поверх живого кадра. Точка дышит (косинус, 1,7 с), "
         "в тусклой фазе не гаснет — это пульсация, а не моргание."),
        ("КАРТОЧКА ЧЕЛОВЕКА", "person_tail.mp4", "card_person.jpg",
         "Фото в красной рамке, имя в разрядку, факты моноширинным, строка-источник."),
        ("ЦИТАТА В ДВИЖЕНИИ", "card_quote.mp4", "card_quote.jpg",
         "Кавычка, строки по очереди, акцентное слово приходит красным и коротко вспыхивает."),
        ("ПУНКТЫ В ДВИЖЕНИИ", "card_bullets.mp4", "card_bullets.jpg",
         "Эпиграф, красные квадраты, пункты один за другим, золотая сноска."),
        ("РАССТАНОВКА СИЛ В ДВИЖЕНИИ", "card_forces.mp4", "card_forces.jpg",
         "Строки приходят по очереди, черта под каждой прочерчивается слева направо."),
        ("ПОДПИСЬ-РЕПЛИКА НА ЖИВОМ КАДРЕ", "card_lower.mp4", "card_lower.jpg",
         "Кадр медленно зумится, плашка с пульсирующей точкой приходит первой, "
         "имя говорящего своим цветом, слова следом."),
        ("ВЫРЕЗКА ВИДЕО ИЗ ОФИЦИАЛЬНОГО ИСТОЧНИКА · хвост 17.10, вариант A", "grab_demo.mp4", None,
         "Четыре секунды настоящей съёмки с канала Белого дома вместо ожившего фото. "
         "Чужие СМИ технически заблокированы: сверка идёт по идентификатору канала, "
         "CNN/BBC и перезаливы скрипт отклоняет."),
    ]
    out = ['<div class="note">Всё ниже нарисовано теми же функциями, что пойдут в ролик '
           '— дашборд не рисует «вторую версию» элемента, иначе он врёт.</div>']
    for title, mp4, png, desc in rows:
        m = _media_vit(("out/" + png) if png else None,
                       ("out/" + mp4) if mp4 else None, title)
        out.append(f'<div class="card"><div class="head"><span class="kind">{html.escape(title)}</span></div>'
                   f'<div class="body"><p class="txt">{html.escape(desc)}</p><div class="row">{m}</div></div></div>')
    if times:
        tl = "".join(f"<li>{html.escape(t['name'])} — {t['sec']} с</li>" for t in times)
        out.append(f'<div class="sec">сколько считается</div><ul class="meta">{tl}</ul>')
    return "".join(out)


def _elem_card(it, pos=None, total=None):
    """Карточка элемента — РОВНО КАК БЫЛА до 18.10: слева клип в движении,
    справа кадр, под ними ✓/✕, перерисовать и микрофон.

    ОТКАТ правки «одна сцена — одна карточка» (его прямое слово в тот же
    день): «я должен видеть, ЧТО ТАМ БУДЕТ… не нужно, чтобы я обязательно
    просматривал каждый ролик — я же замахаюсь это делать». Состав сцены
    читается с одного взгляда, просмотр композита — дело добровольное."""
    k = it.get("key")
    tp = it.get("type")
    name, kind, desc = TYPES.get(tp, (tp, "?", ""))
    cls = "ok" if it.get("approved") else ("no" if it.get("rejected") else "")
    png = os.path.join(ELEM_DIR, f"{k}.jpg")
    mp4 = os.path.join(ELEM_DIR, f"{k}.mp4")
    body = _media(png, mp4, name, lazy=True)
    txt = html.escape(str(it.get("text") or it.get("title") or it.get("name") or ""))
    said = str(it.get("comment") or "").strip()
    said_html = (f'<div class="said" id="csaid_{k}" '
                 f'style="display:{"block" if said else "none"}">{html.escape(said)}'
                 f'<button class="mic" style="float:right;padding:3px 8px;font-size:11px" '
                 f'onclick="clearComment(\'{k}\')">стереть</button></div>')
    num = (f'<span class="enum">{pos} из {total}</span>' if pos and total else "")
    return (f'<div class="card {cls}">{num}<div class="head"><span class="tag">{html.escape(kind)}</span>'
            f'<span class="kind">{html.escape(name)}</span>'
            f'<span class="desc">{html.escape(desc)}</span></div>'
            f'<div class="body"><p class="txt">{txt}</p><div class="row">{body}</div></div>'
            f'<div class="btns"><button class="y" onclick="mark(\'{k}\',true)">✓ беру</button>'
            f'<button class="n" onclick="mark(\'{k}\',false)">✕ убрать</button>'
            f'<button onclick="render(\'{k}\',this)">перерисовать</button></div>'
            f'<div class="cmt"><button class="mic" data-mic="{k}" type="button" '
            f'title="нажми и говори, второе нажатие закончит" '
            f'onclick="micToggle(\'{k}\')">🎤 сказать, что не так</button>'
            f'<span class="hint" id="cmsg_{k}">поправить, подвинуть, переделать целиком — скажи словами</span>'
            f'{said_html}</div></div>')


def scene_tile(s, rev):
    """Свёрнутая сцена: маленький четырёхугольник наверху страницы."""
    sid = int(s.get("id", 0))
    _mp4, jpg = scene_preview(sid)
    said = str(rev.get(str(sid), {}).get("comment") or "").strip()
    poster = (f'<img src="/{jpg}">' if jpg
              else '<div class="meta" style="padding:30px 8px;text-align:center">сцена ' f'{sid}</div>')
    return (f'<div class="tile"><div class="tnum">сцена {sid}</div>{poster}'
            f'<div class="trow"><button onclick="reopenScene({sid})">вернуть</button>'
            f'{"<span class=\"meta\">замечание</span>" if said else ""}</div></div>')


def scene_block(s, d, rev):
    """КОМПАКТНАЯ КАРТОЧКА СЦЕНЫ — основной вид (user, 18.10).

    «Я должен ТРИ экрана браузера просмотреть на одну сцену… хочу видеть
    всё на одном». Поэтому сцена показывается сеткой мелких ячеек: по
    ячейке на КАЖДЫЙ элемент своей картинкой («если сцена состоит из
    четырёх элементов — выводи четыре элемента отдельно»), последней —
    видео всей сцены целиком. Коллаж-склейка с карточки убрана совсем
    («что ты налепил»), она осталась только постером маленькой плитки
    утверждённой сцены. Подробный разбор — по кнопке.
    """
    sid = int(s.get("id", 0))
    its = [it for it in d.get("items", []) if int(it.get("scene", 0)) == sid]
    st = rev.get(str(sid), {})
    mp4, _jpg = scene_preview(sid)
    said = str(st.get("comment") or "").strip()
    cls = "no" if st.get("rejected") else ""

    def cell(it):
        # картинки лёгкие, 640x360, из elements/thumbs — полноразмерные
        # по 300 КБ на карточке не нужны
        k = it.get("key")
        nm = TYPES.get(it.get("type"), (it.get("type"), "", ""))[0]
        th = os.path.join(ELEM_DIR, "thumbs", f"{k}.jpg")
        # ЗАГЛУШКА НАЗЫВАЕТ ОЖИДАЕМЫЙ ПУТЬ (26.10, улов `usuario-e8`: дашборд
        # стоял пустым полтора часа, потому что файлы лежали в `elements/`, а
        # плитка берёт `elements/thumbs/`. По сети оба отдавались кодом 200,
        # и проверка curl говорила «работает», пока у пользователя было пусто).
        pic = (f'<img src="/{th}" loading="lazy">' if os.path.exists(th)
               else f'<div class="stub">нет {html.escape(th)}</div>')
        # НОМЕР ЭЛЕМЕНТА НА ПЛИТКЕ (28.10, прямое слово пользователя: «там
        # номера были, там каждая карточка, каждый эффект пронумерован»).
        # Номер лежит в `elements.json` полем `no` и раньше на экран не
        # выводился — а именно по номерам он и называет элементы, когда
        # выбирает, что внедрять. Без номера плитку не на что сослаться.
        _no = it.get("no")
        _num = (f'<b class="cnum">№{_no}</b> ' if _no not in (None, "") else "")
        return (f'<div class="cell">{pic}'
                f'<span class="cname">{_num}{html.escape(nm)}</span></div>')

    cells = "".join(cell(it) for it in its)
    mid = scene_mid(sid)
    face = (f'<img src="/{mid}" loading="lazy"><span class="pbadge">▶</span>' if mid
            else '<div class="stub play">▶</div>')
    whole_cell = ((f'<div class="cell vcell" id="vcell{sid}" onclick="playScene({sid})">'
                   f'{face}'
                   f'<span class="cname">вся сцена целиком</span></div>') if mp4 else
                  (f'<div class="cell"><div class="stub">нет '
                   f'{html.escape(os.path.join(PREV_DIR, "scene_%03d.mp4" % int(sid)))}'
                   f'</div><span class="cname">вся сцена целиком</span></div>'))

    decided = sum(1 for it in its if it.get("approved") or it.get("rejected"))
    # ГОЧА 18.10: в шапке показывалась start_sec — МОМЕНТ НАЧАЛА сцены в
    # ролике, а читалось как длительность («СЦЕНА 4 · 73.8 с» при реальных
    # 23.9 с). Теперь обе цифры и обе подписаны.
    dur = float(s.get("duration_sec") or 0)
    st_sec = float(s.get("start_sec") or 0)
    mmss = f"{int(st_sec // 60)}:{int(st_sec % 60):02d}"
    n = len(its)
    word = ("элемент" if n % 10 == 1 and n % 100 != 11 else
            "элемента" if n % 10 in (2, 3, 4) and n % 100 not in (12, 13, 14) else "элементов")
    said_html = (f'<div class="said" id="csaid_s{sid}" '
                 f'style="display:{"block" if said else "none"}">{html.escape(said)}'
                 f'<button class="mic" style="float:right;padding:3px 8px;font-size:11px" '
                 f'onclick="clearComment(\'s{sid}\')">стереть</button></div>')
    details = "".join(_elem_card(it, i + 1, len(its)) for i, it in enumerate(its))
    return (f'<section class="scard {cls}" id="sc{sid}" data-mp4="{mp4 or ""}">'
            f'<div class="stitle"><div class="sname">СЦЕНА {sid}'
            f'<span class="smeta"> · {dur:.1f} с · начало {mmss} · '
            f'{len(its)} {word} · решено {decided}</span></div></div>'
            f'<div class="cells">{cells}{whole_cell}</div>'
            f'<p class="stext">{html.escape(str(s.get("text", ""))[:200])}</p>'
            f'<div class="btns">'
            f'<button class="y" onclick="markScene({sid},true)">✓ сцена</button>'
            f'<button class="n" onclick="markScene({sid},false)">✕ переделать</button>'
            f'<button class="mic" data-mic="s{sid}" type="button" '
            f'onclick="micToggle(\'s{sid}\')" title="нажми и говори, второе нажатие закончит">🎤</button>'
            f'<button onclick="playScene({sid})">▶ сцена целиком</button><button onclick="fullScene({sid})" title="во весь экран, в отдельном окне">⛶ во весь экран</button>'
            f'<button onclick="toggleDet({sid})" id="detb{sid}">разобрать по элементам</button></div>'
            f'<div class="cmt" style="padding:0 14px 12px"><span class="hint" id="cmsg_s{sid}"></span>'
            f'{said_html}</div>'
            f'<div class="det" id="det{sid}" style="display:none">{details}</div></section>')


def scene_resolved(d, sid):
    """Сцена закрыта, когда по КАЖДОМУ её элементу есть решение — ✓ или ✕.

    user, 18.10: «а сцена 2, нажал на беру — не ушла, не работает». Он
    утвердил все элементы и ждал, что сцена свернётся сама: для него ✓ есть
    ✓, разницы между «взял элемент» и «закрыл сцену» он держать в голове не
    должен. Поэтому сворачивает САМ факт решённости, а кнопка в карточке —
    только ускоритель."""
    its = [it for it in d.get("items", []) if int(it.get("scene", 0)) == int(sid)]
    if not its:
        return False
    return all(it.get("approved") or it.get("rejected") for it in its)


def elements_html(scenes, d):
    rev = load_scene_review()
    if not d.get("items"):
        return ('<div class="note">Элементов пока нет. Они появятся, когда сборщик '
                'разметит сценарий — каждый со своим ✓/✕.</div>')
    have = {int(it.get("scene", 0)) for it in d.get("items", [])}
    live = [s for s in scenes if int(s.get("id", 0)) in have]
    def closed(sc):
        sid = str(int(sc.get("id", 0)))
        st = rev.get(sid, {})
        if st.get("reopen"):          # открыл обратно — держим развёрнутой,
            return False              # пока сам не закроет кнопкой в шапке
        return bool(st.get("approved")) or scene_resolved(d, sid)

    done = [s for s in live if closed(s)]
    todo = [s for s in live if not closed(s)]
    out = [f'<div class="note">Утверждено {len(done)} из {len(live)}. '
           f'Готовая сцена сворачивается в плитку и уезжает наверх — ниже остаётся только то, '
           f'что ещё ждёт решения.</div>']
    if done:
        out.append('<div class="grid">')
        out += [scene_tile(s, rev) for s in done]
        out.append("</div>")
    out.append('<div class="cards">')
    out += [scene_block(s, d, rev) for s in todo]
    out.append("</div>")
    return "".join(out)


def proposals_html(pdir="proposals"):
    out = ['<div class="note">Взятое идёт в общий комплект системы — разработка движения '
           'по ним начата. «На просмотре» и «ждёт решения» ещё не трогаю. Те же файлы лежат '
           'на D: в папке ролика, подпапка ПРЕДЛОЖЕНИЯ-ВИЗУАЛ, решения — в РЕШЕНИЯ.md.</div>']
    for fn, mp4, title, kind, desc in PROPOSALS:
        body = _media_vit("proposals/" + fn, ("proposals/" + mp4) if mp4 else None, title)
        d = f'<p class="txt">{html.escape(desc)}</p>' if desc else ""
        out.append(f'<div class="card"><div class="head"><span class="tag">{html.escape(kind)}</span>'
                   f'<span class="kind">{html.escape(title)}</span></div>'
                   f'<div class="body">{d}<div class="row">{body}</div></div></div>')
    out.append('<div class="sec">не нарисовано</div><p class="meta">'
               'Шкала-ползунок и столбчатая диаграмма — обе были в документальном формате, '
               'но рисовать их можно только при настоящих числах в сценарии. '
               'Переход между сценами виден лишь в движении.</p>')
    return "".join(out)


def build_page(scenes, d, project, show_dir, times):
    approved = sum(1 for i in d.get("items", []) if i.get("approved"))
    return f"""<!doctype html><html lang="ru"><head><meta charset="utf-8">
<title>{html.escape(project)} — полный цикл</title><style>{CSS}</style></head><body>
<header><h1>{html.escape(project)} — второй сборщик, полный цикл</h1>
<div class="sub">система оформления от 17.10 · элементов: {len(d.get('items', []))} · утверждено: {approved}</div>
<div class="tabs"><button class="on" data-t="el" onclick="tab('el')">элементы ролика</button>
{'<button data-t="show" onclick="tab(\'show\')">что умеем</button>' if has_vitrina("out") else ''}
{'<button data-t="pr" onclick="tab(\'pr\')">предложения</button>' if has_vitrina("proposals") else ''}</div></header>
<main><div data-pane="el">{elements_html(scenes, d)}</div>
<div data-pane="show" style="display:none">{showcase_html(show_dir, times) if has_vitrina("out") else ""}</div>
<div data-pane="pr" style="display:none">{proposals_html() if has_vitrina("proposals") else ""}</div></main>
<script>{JS}</script></body></html>"""


# ---------------- сервер ----------------
def free_port(start):
    """Первый реально свободный порт начиная с запрошенного.

    ГОЧА (поймана 18.10): проверочный сокет создавался БЕЗ SO_REUSEADDR, а
    сам сервер его ставит. Убитый сервер оставляет порт в TIME_WAIT на
    минуту-две: `ss` показывает его свободным, сервер бы на нём поднялся,
    а проверка падала с «Address already in use» — и дашборд молча уезжал
    на следующий номер. Отсюда «адрес скачет» после каждого перезапуска.
    Теперь проверяем ровно теми же флагами, с какими будем слушать."""
    for p in range(start, start + 60):
        s = socket.socket()
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            s.bind(("127.0.0.1", p)); s.close(); return p
        except OSError:
            s.close()
    return start


def run(scenes_path, port, show_dir):
    scenes = []
    if scenes_path and os.path.exists(scenes_path):
        d0 = json.load(open(scenes_path, encoding="utf-8"))
        scenes = d0["scenes"] if isinstance(d0, dict) else d0
    project = os.path.basename(os.path.abspath("."))
    times = []
    tp = os.path.join(VITRINA, "out", "times.json")
    if os.path.exists(tp):
        try:
            times = json.load(open(tp, encoding="utf-8"))
        except ValueError:
            pass
    os.makedirs(ELEM_DIR, exist_ok=True)

    class H(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _json(self, obj, code=200):
            b = json.dumps(obj, ensure_ascii=False).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(b)))
            self.end_headers()
            self.wfile.write(b)

        def send_head(self):
            """ЧАСТИЧНАЯ ОТДАЧА ФАЙЛА (Range) — без неё браузер не играет
            видео на карточке вообще (поймано 20.10: «не работает ни одна
            кнопка предпросмотра»). SimpleHTTPRequestHandler отвечает на
            Range обычным 200, и Chrome/Edge такой ответ для <video>
            молча отбрасывают."""
            rng = self.headers.get("Range")
            if not rng or not rng.startswith("bytes="):
                return http.server.SimpleHTTPRequestHandler.send_head(self)
            path = self.translate_path(self.path)
            if not os.path.isfile(path):
                return http.server.SimpleHTTPRequestHandler.send_head(self)
            size = os.path.getsize(path)
            try:
                first, _, last = rng[6:].partition("-")
                start = int(first) if first else 0
                end = int(last) if last else size - 1
            except ValueError:
                return http.server.SimpleHTTPRequestHandler.send_head(self)
            start = max(0, min(start, size - 1))
            end = max(start, min(end, size - 1))
            f = open(path, "rb")
            f.seek(start)
            self.send_response(206)
            self.send_header("Content-Type", self.guess_type(path))
            self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
            self.send_header("Content-Length", str(end - start + 1))
            self.send_header("Accept-Ranges", "bytes")
            self.end_headers()
            self._range_left = end - start + 1
            return f

        def copyfile(self, src, dst):
            left = getattr(self, "_range_left", None)
            if left is None:
                return http.server.SimpleHTTPRequestHandler.copyfile(self, src, dst)
            self._range_left = None
            while left > 0:
                chunk = src.read(min(64 * 1024, left))
                if not chunk:
                    break
                dst.write(chunk)
                left -= len(chunk)

        def do_GET(self):
            p = self.path.split("?")[0].rstrip("/")
            if p.startswith("/vitrina/"):
                rel = urllib.parse.unquote(p[len("/vitrina/"):])
                full = os.path.normpath(os.path.join(VITRINA, rel))
                if not full.startswith(os.path.normpath(VITRINA)) or not os.path.isfile(full):
                    self.send_error(404); return
                ctype = ("video/mp4" if full.endswith(".mp4") else
                         "image/jpeg" if full.endswith((".jpg", ".jpeg")) else
                         "image/png" if full.endswith(".png") else "application/octet-stream")
                self.send_response(200)
                self.send_header("Content-Type", ctype)
                self.send_header("Content-Length", str(os.path.getsize(full)))
                self.send_header("Accept-Ranges", "none")
                self.end_headers()
                with open(full, "rb") as fh:
                    self.wfile.write(fh.read())
                return
            if p in ("", "/review.html", "/index.html"):
                body = build_page(scenes, load_elems(), project, show_dir, times).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Cache-Control", "no-store")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
            return super().do_GET()

        def do_POST(self):
            base = self.path.split("?", 1)
            route = base[0].strip("/")
            qs = urllib.parse.parse_qs(base[1] if len(base) > 1 else "")
            key = (qs.get("key") or [""])[0]
            n = int(self.headers.get("Content-Length", 0) or 0)
            try:
                spec = json.loads(self.rfile.read(n) or b"{}") if n else {}
            except ValueError:
                spec = {}
            if route == "voice":
                # Синхронная расшифровка тем же локальным whisper, что у
                # боевого дашборда (template/voice_note.py, модель small).
                # Ждёт только тот, кто сам решил диктовать.
                text, tmp = "", None
                try:
                    raw = base64.b64decode(spec.get("audio") or "")
                    if raw:
                        fd, tmp = tempfile.mkstemp(suffix=".webm")
                        with os.fdopen(fd, "wb") as fh:
                            fh.write(raw)
                        from voice_note import transcribe
                        text = transcribe(tmp)
                        if not text:
                            print("[voice] пустая расшифровка (%d байт) — слишком короткая запись"
                                  % len(raw), flush=True)
                    else:
                        print("[voice] пришла ПУСТАЯ запись", flush=True)
                except Exception as exc:
                    import traceback
                    print("[voice] ОШИБКА расшифровки: %r" % (exc,), flush=True)
                    traceback.print_exc()
                finally:
                    if tmp and os.path.exists(tmp):
                        try:
                            os.remove(tmp)
                        except OSError:
                            pass
                return self._json({"text": text})

            if route == "scene":
                sid = (qs.get("sid") or [""])[0]
                if not sid.isdigit():
                    return self._json({"ok": False}, 400)
                rev = load_scene_review()
                st = rev.setdefault(sid, {})
                if spec.get("comment_clear"):
                    st.pop("comment", None)
                    save_scene_review(rev)
                    return self._json({"ok": True, "comment": ""})
                c = str(spec.get("comment", "") or "").strip()
                if c:
                    prev = str(st.get("comment") or "").strip()
                    st["comment"] = (prev + "\n" + c) if prev else c
                if spec.get("reopen"):
                    # «вернуть» на плитке: разворачиваем сцену, решения по
                    # элементам НЕ трогаем — иначе он потеряет работу
                    st["reopen"] = True
                    st.pop("approved", None)
                    save_scene_review(rev)
                    return self._json({"ok": True})
                if "approved" in spec:
                    st["approved"] = bool(spec["approved"])
                    if spec["approved"]:
                        # ускоритель: добираем всё, по чему решения ещё нет
                        st.pop("reopen", None)
                        st.pop("rejected", None)
                        el = load_elems()
                        touched = False
                        for it in el.get("items", []):
                            if int(it.get("scene", 0)) == int(sid) and not (
                                    it.get("approved") or it.get("rejected")):
                                it["approved"] = True
                                it["rejected"] = False
                                touched = True
                        if touched:
                            save_elems(el)
                    else:
                        # «✕ переделать»: сцена остаётся на виду, помечена
                        # красным — он скажет голосом, что именно не так
                        st["reopen"] = True
                        st["rejected"] = True
                save_scene_review(rev)
                return self._json({"ok": True, "comment": st.get("comment", "")})

            d = load_elems()
            it = find_item(d, key)
            if not it:
                return self._json({"ok": False}, 404)
            if route == "elem":
                if spec.get("comment_clear"):
                    it.pop("comment", None)
                    save_elems(d)
                    return self._json({"ok": True})
                c = str(spec.get("comment", "") or "").strip()
                if c:
                    # копим реплики, а не затираем: пользователь диктует
                    # поправки по одной и возвращается к элементу не раз
                    prev = str(it.get("comment") or "").strip()
                    it["comment"] = (prev + "\n" + c) if prev else c
                if "approved" in spec:
                    it["approved"] = bool(spec["approved"])
                    it["rejected"] = not bool(spec["approved"])
                for f in ("text", "title", "name", "kick", "source", "author"):
                    if f in spec:
                        it[f] = str(spec[f])
                save_elems(d)
                # возвращаем ВЕСЬ накопленный комментарий: карточка дописывает
                # его на месте, без перезагрузки страницы
                return self._json({"ok": True, "comment": it.get("comment", "")})
            if route == "voice":
                return self._json({"ok": True})      # разбирается выше, до поиска элемента

            if route == "render":
                try:
                    render_preview(it)
                except Exception as e:
                    return self._json({"ok": False, "err": str(e)}, 500)
                return self._json({"ok": True})
            return self._json({"ok": False}, 404)

    # ГРЕЕМ РАСПОЗНАВАТЕЛЬ ЗАРАНЕЕ (18.10): первая расшифровка иначе ждёт
    # ~16 секунд на загрузку модели, и это читается как «микрофон не работает».
    def _warm():
        try:
            from voice_note import _load
            _load()
            print("распознаватель речи прогрет", flush=True)
        except Exception as exc:
            print("распознаватель речи не прогрелся: %r" % (exc,), flush=True)
    import threading
    threading.Thread(target=_warm, daemon=True).start()
    threading.Thread(target=warm_mid_posters, daemon=True).start()

    port = free_port(port)
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", port), H)
    print(f"дашборд полного цикла: http://localhost:{port}/review.html  ({project})", flush=True)
    srv.serve_forever()


if __name__ == "__main__":
    a = [x for x in sys.argv[1:]]
    scenes_path = a[0] if a and not a[0].isdigit() else None
    port = next((int(x) for x in a if x.isdigit()), 8710)
    show = next((x.split("=", 1)[1] for x in a if x.startswith("--showcase=")), "out")
    run(scenes_path, port, show)
