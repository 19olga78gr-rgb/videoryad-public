#!/usr/bin/env python3
"""ДАШБОРД ЭЛЕМЕНТОВ ИНФОГРАФИКИ — второй сборщик ("полный цикл").

Зачем отдельная страница: обычный дашборд (`template/review.py`) утверждает
КАДРЫ и всплывашки, его правит и раскатывает на восемь облачных целей
диспетчер. Этот файл ничего общего с ним не трогает — он про СЛОЙ ПОВЕРХ
кадра: подписи, акценты, цитаты, кружки-сравнение и полноэкранные вставки.
Пользователь, 2026-10-16: "просто так оставлять на твоё усмотрение я бы не
стал первое время" — поэтому каждый элемент приезжает сюда предложением и
ждёт ✓ или ✕.

Превью НЕ рисуется второй реализацией: элемент гонится через настоящий
`build_dynamics.py` в .ass и выжигается ffmpeg'ом на кадре сцены. Что видно
на карточке — то и будет в ролике, иначе дашборд врёт.

  python3 elements_review.py <scenes.json> [порт]     # из папки проекта

Файлы в папке проекта:
  elements.json   — элементы (этот файл правит дашборд)
  images/         — кадры сцен, если уже нафетчены (для фона превью)
  elements/       — превью, .ass, фото кружков
"""
import glob
import html
import http.server
import json
import os
import re
import shutil
import socketserver
import subprocess
import sys
import urllib.parse

SKILLS = os.path.expanduser("~/.claude/skills")
STV = os.path.join(SKILLS, "script-to-video", "template")
NV = os.path.join(SKILLS, "news-video", "template")
sys.path.insert(0, STV)
import build_dynamics as BD          # noqa: E402  — настоящий рендерер элементов

ELEM_FILE = "elements.json"
ELEM_DIR = "elements"
PREV_W, PREV_H = 640, 360

# ---------- типы элементов ----------
# "слой" = ложится поверх кадра субтитровой дорожкой, стоит почти ноль.
# "вставка" = ПОЛНОЭКРАННАЯ, прерывает видеоряд, утверждается отдельно.
TYPES = {
    "label":      {"n": "БОКОВАЯ ПОДПИСЬ", "ic": "🏷", "kind": "слой",
                   "hint": "называет то, что в кадре; выскакивает побуквенно"},
    "accent":     {"n": "АКЦЕНТНЫЙ ЗАГОЛОВОК", "ic": "✦", "kind": "слой",
                   "hint": "верх кадра, с подчёркиванием — для формулировки или даты"},
    "quote":      {"n": "ЦИТАТА", "ic": "❝", "kind": "слой",
                   "hint": "плашка с чужими словами и автором"},
    "comparison": {"n": "КРУЖКИ-СРАВНЕНИЕ", "ic": "◉", "kind": "слой",
                   "hint": "два фото по краям кадра, подбираются ОТДЕЛЬНО"},
    "profile":    {"n": "КАРТОЧКА ПЕРСОНАЖА", "ic": "🪪", "kind": "вставка",
                   "hint": "полный экран; только с настоящими данными"},
    "slider":     {"n": "ШКАЛА", "ic": "▭", "kind": "вставка",
                   "hint": "полный экран; только с настоящей цифрой из текста"},
    "bars":       {"n": "СТОЛБЧАТАЯ ДИАГРАММА", "ic": "▥", "kind": "вставка",
                   "hint": "полный экран; БЕЗ настоящих чисел не делать"},
}
# ВИТРИНА: что сборщик умеет сверх того, что уже предложено на эту минуту.
# Показывается образцами НА КАДРАХ ЭТОГО ЖЕ РОЛИКА — иначе по описанию не
# понять, о чём речь (user, 2026-10-17: "я только вижу надписи, дальше что?").
BOX_SAMPLES = [
    ("plate", "1 · ПЛАШКА (как сейчас)", "тёмная заливка с цветным ушком"),
    ("fade", "2 · ТАЮЩАЯ", "та же заливка, но растворяется к дальнему краю"),
    ("line", "3 · ТОЛЬКО ЧЕРТА", "заливки нет, цветная черта у края, текст на обводке"),
    ("solid", "4 · ЦВЕТНАЯ", "подкраска акцентным цветом вместо чёрного"),
    ("bare", "5 · БЕЗ ПЛАШКИ", "только текст на обводке и короткая черта под ним"),
]
SHOWCASE = [
    ("concept.png", "КАРТОЧКА-ФАКТ",
     "настоящий кадр размывается и темнеет, поверх по буквам печатается мысль. "
     "Для фраз, под которые подходящей картинки не существует в природе"),
    ("chapter.png", "КАРТОЧКА-РАЗДЕЛИТЕЛЬ",
     "между смысловыми главами ролика — как титул главы в книге"),
    ("xfade.png", "ПЕРЕХОД МЕЖДУ СЦЕНАМИ",
     "плавная склейка вместо встык; сейчас сцены стыкуются жёстко"),
    ("slider.png", "ШКАЛА",
     "полный экран. Только когда в тексте звучит НАСТОЯЩАЯ цифра или диапазон. "
     "На образце числа подставные — в этой минуте цифр нет"),
    ("bars.png", "СТОЛБЧАТАЯ ДИАГРАММА",
     "полный экран. Только при реальном сравнении 2-5 величин. "
     "На образце числа подставные — выдуманных пропорций не рисую"),
]
# Вид подложки. Чёрная полупрозрачная плашка с ушком (plate) была
# единственной и читалась как траурная рамка — user, 2026-10-17:
# "такое впечатление, что эпитафия". Теперь выбирается кнопкой.
BOXES = [("plate", "ПЛАШКА"), ("fade", "ТАЮЩАЯ"), ("line", "ЧЕРТА"),
         ("solid", "ЦВЕТНАЯ"), ("bare", "БЕЗ ПЛАШКИ")]
COLORS = [("white", "БЕЛ"), ("yellow", "ЖЁЛТ"), ("red", "КРАСН"),
          ("green", "ЗЕЛ"), ("orange", "ОРАНЖ")]
FONTS = [("default", "ОБЫЧНЫЙ"), ("arial", "ARIAL"), ("times", "TIMES"),
         ("oswald", "OSWALD"), ("montserrat", "MONTSERRAT"), ("roboto", "ROBOTO")]


# ---------- хранение ----------

def load_elems():
    try:
        with open(ELEM_FILE, encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError):
        d = {}
    d.setdefault("items", [])
    d.setdefault("principle", "")
    return d


def save_elems(d):
    """Атомарная запись + бэкап: дашборд правится на живую, терять
    утверждённое нельзя (на обычном дашборде это уже стоило сессии)."""
    os.makedirs(os.path.join(ELEM_DIR, ".bak"), exist_ok=True)
    if os.path.exists(ELEM_FILE):
        shutil.copyfile(ELEM_FILE, os.path.join(ELEM_DIR, ".bak", "elements.%d.json"
                                                % int(os.path.getmtime(ELEM_FILE))))
        old = sorted(glob.glob(os.path.join(ELEM_DIR, ".bak", "elements.*.json")))
        for p in old[:-20]:
            os.remove(p)
    tmp = ELEM_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=1)
    os.replace(tmp, ELEM_FILE)


def find_item(d, key):
    for it in d["items"]:
        if it.get("key") == key:
            return it
    return None


# ---------- превью: настоящий рендер, не вторая реализация ----------

def _fonts_dir():
    """Один каталог со всеми шрифтами: libass берёт fontsdir строго один,
    а шрифты лежат в двух скиллах."""
    fd = os.path.join(ELEM_DIR, "fonts")
    os.makedirs(fd, exist_ok=True)
    for src in glob.glob(os.path.join(NV, "fonts", "*.ttf")) + \
               glob.glob(os.path.join(STV, "fonts", "*.ttf")):
        dst = os.path.join(fd, os.path.basename(src))
        if not os.path.exists(dst):
            shutil.copyfile(src, dst)
    return fd


def scene_frame(sid, images_dir="images"):
    """Кадр сцены для фона превью. Нет нафетченного — нейтральный фон:
    элемент оценивается сам по себе, а не вместе с чужой картинкой."""
    for p in sorted(glob.glob(os.path.join(images_dir, f"scene_{sid:03d}.*"))):
        if p.lower().endswith((".jpg", ".jpeg", ".png", ".webp")):
            return p, False
    for p in sorted(glob.glob(os.path.join(images_dir, f"scene_{sid:03d}.*"))):
        if p.lower().endswith((".mp4", ".mov", ".webm", ".mkv")):
            return p, True
    bg = os.path.join(ELEM_DIR, "_bg.png")
    if not os.path.exists(bg):
        from PIL import Image, ImageDraw
        im = Image.new("RGB", (1920, 1080), (22, 25, 31))
        dr = ImageDraw.Draw(im)
        for y in range(1080):                      # мягкий градиент, не плашка
            dr.line([(0, y), (1920, y)], fill=(22 + y // 40, 25 + y // 38, 31 + y // 30))
        im.save(bg)
    return bg, False


def _ass_for(item, dur):
    """ASS с ОДНИМ элементом, время сдвинуто к нулю: превью смотрит на
    элемент, а не ищет его на минутной шкале."""
    t0 = 0.5
    el = dict(item)
    el["start"], el["end"] = t0, t0 + max(dur, 1.2)
    body = [BD.HEADER.format(w=1920, h=1080)]
    png = None
    t = item["type"]
    if t == "label":
        body += BD.build_labels([el])
    elif t == "accent":
        body += BD.build_accents([el])
    elif t == "quote":
        body += BD.build_quotes([el])
    elif t == "comparison":
        cfg = {"start": el["start"], "end": el["end"], "max_seconds": 0,
               "left": dict(el.get("left", {})), "right": dict(el.get("right", {}))}
        for side in ("left", "right"):
            ph = cfg[side].get("photo")
            if not (ph and os.path.exists(ph)):
                cfg[side]["photo"] = _stub_photo(side)
            cfg[side].setdefault("label", "")
        png = os.path.join(ELEM_DIR, f"cmp_{item['key']}.png")
        lines, _ = BD.build_comparison(cfg, 1920, png)
        body += lines
    ap = os.path.join(ELEM_DIR, f"{item['key']}.ass")
    open(ap, "w", encoding="utf-8").write("\n".join(body) + "\n")
    return ap, png, t0 + max(dur, 1.2) * 0.75


def _stub_photo(side):
    """Заглушка кружка — ЯВНАЯ: фото для кружков подбирается отдельным
    запросом, подсовывать соседний кадр ролика запрещено (дважды попала
    карикатура с пингвином, user 2026-10-16)."""
    p = os.path.join(ELEM_DIR, f"_stub_{side}.png")
    if not os.path.exists(p):
        from PIL import Image, ImageDraw, ImageFont
        im = Image.new("RGB", (600, 600), (54, 58, 68))
        d = ImageDraw.Draw(im)
        f = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 44)
        for i, ln in enumerate(["НЕТ", "ФОТО"]):
            w = d.textlength(ln, font=f)
            d.text((300 - w / 2, 240 + i * 56), ln, font=f, fill=(150, 156, 170))
        im.save(p)
    return p


def render_preview(item, scenes):
    """Выжигаем элемент ffmpeg'ом на кадре его сцены."""
    os.makedirs(ELEM_DIR, exist_ok=True)
    if TYPES.get(item["type"], {}).get("kind") == "вставка":
        return render_insert(item, scenes)
    sc = next((s for s in scenes if int(s["id"]) == int(item.get("scene", 0))), None)
    dur = float(item.get("end", 0)) - float(item.get("start", 0))
    if dur <= 0:
        dur = 4.0
    try:
        ap, png, at = _ass_for(item, dur)
    except Exception as e:                        # превью не должно ронять дашборд
        return None, f"{type(e).__name__}: {e}"
    bgp, is_vid = scene_frame(int(item.get("scene", 0)) if sc else 0)
    out = os.path.join(ELEM_DIR, f"prev_{item['key']}.png")
    fd = _fonts_dir()
    base = ["ffmpeg", "-v", "error", "-y"]
    if is_vid:
        base += ["-i", bgp]
    else:
        base += ["-loop", "1", "-t", f"{at + 1:.2f}", "-i", bgp]
    vf = f"scale=1920:1080,setsar=1,ass={ap}:fontsdir={fd},scale={PREV_W}:{PREV_H}"
    if png:
        base += ["-i", png]
        vf = (f"[0:v]scale=1920:1080,setsar=1[b];[b][1:v]overlay=0:0[c];"
              f"[c]ass={ap}:fontsdir={fd},scale={PREV_W}:{PREV_H}[o]")
        cmd = base + ["-filter_complex", vf, "-map", "[o]",
                      "-ss", f"{at:.2f}", "-frames:v", "1", out]
    else:
        cmd = base + ["-vf", vf, "-ss", f"{at:.2f}", "-frames:v", "1", out]
    r = subprocess.run(cmd, capture_output=True, timeout=120)
    if r.returncode != 0 or not os.path.exists(out):
        return None, (r.stderr or b"").decode()[-300:]
    return out, ""


def render_insert(item, scenes):
    """Полноэкранная вставка показывается ПОЛОСОЙ: кадр до — сама вставка —
    кадр после. Иначе по отдельной картинке не видно главного: что она
    прерывает и в каком месте. Решение по вставке принимает пользователь,
    моё дело — показать это наглядно (его слова, 2026-10-17: "я хотел бы
    сам принимать решение… я должен увидеть это")."""
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import style_cards as SC
    os.makedirs(ELEM_DIR, exist_ok=True)
    card = os.path.join(ELEM_DIR, f"card_{item['key']}.png")
    f = item.get("fields") or {}
    try:
        if item["type"] == "profile":
            if not (f.get("photo") and os.path.exists(f["photo"])):
                return None, "нет фото для карточки — подбери его отдельным запросом"
            SC.person(card, f.get("name", ""), f["photo"], f.get("facts", []),
                      kick=f.get("kick", ""), source=f.get("source", ""),
                      watermark=f.get("watermark", ""))
        elif item["type"] == "timeline":
            if not f.get("events"):
                return None, "нет событий — схема по событиям без них не рисуется"
            SC.timeline(card, f.get("kick", ""), f.get("title", ""), f["events"],
                        note=f.get("note"), source=f.get("source", ""),
                        watermark=f.get("watermark", ""))
        elif item["type"] == "forces":
            if not f.get("rows"):
                return None, "нет сторон — расстановка сил без них не рисуется"
            SC.forces(card, f.get("kick", ""), f.get("title", ""), f["rows"],
                      note=f.get("note"), source=f.get("source", ""),
                      watermark=f.get("watermark", ""))
        else:
            return None, "этот тип вставки ещё не нарисован"
    except Exception as e:
        return None, f"{type(e).__name__}: {e}"

    # полоса: кадр до -> вставка -> кадр после
    sid = int(item.get("scene", 0))
    before, _ = scene_frame(sid)
    nxt = [s for s in scenes if int(s["id"]) == sid + 1]
    after, _ = scene_frame(int(nxt[0]["id"])) if nxt else (before, False)
    out = os.path.join(ELEM_DIR, f"prev_{item['key']}.png")
    from PIL import Image, ImageOps, ImageDraw, ImageFont
    cw, ch = 560, 315
    strip = Image.new("RGB", (cw * 3 + 24, ch + 30), (14, 14, 16))
    d = ImageDraw.Draw(strip)
    ft = ImageFont.truetype(SC.F_HEAD, 19)
    for i, (p, cap) in enumerate(((before, "кадр до"), (card, "ВСТАВКА — кадр прерывается"),
                                  (after, "кадр после"))):
        im = ImageOps.fit(Image.open(p).convert("RGB"), (cw, ch), Image.LANCZOS)
        x = i * (cw + 12)
        strip.paste(im, (x, 30))
        d.text((x + 2, 6), cap, font=ft, fill=(234, 189, 35) if i == 1 else (140, 140, 146))
        if i == 1:
            d.rectangle((x, 30, x + cw - 1, 30 + ch - 1), outline=(185, 37, 38), width=3)
    strip.save(out)
    return out, ""


# ---------- поиск фото для кружков: ОТДЕЛЬНЫМ запросом ----------

def search_circle_photo(key, side, query):
    """Своё фото на каждый кружок, своим запросом, через настоящий фетчер.
    Никогда не берёт кадр соседней сцены."""
    os.makedirs(ELEM_DIR, exist_ok=True)
    tag = f"cmpph_{key}_{side}"
    for old in glob.glob(os.path.join(ELEM_DIR, f"scene_{abs(hash(tag)) % 900 + 1:03d}.*")):
        os.remove(old)
    sid = abs(hash(tag)) % 900 + 1
    for src in ("press_photo", "pexels_photo"):
        mini = {"scenes": [{"id": sid, "text": query, "duration_sec": 3,
                            "visual_prompt": query, "source": src,
                            "source_query": query}]}
        tmpf = os.path.join(ELEM_DIR, f"_s_{sid}.json")
        json.dump(mini, open(tmpf, "w", encoding="utf-8"), ensure_ascii=False)
        env = os.path.join(NV, ".env")
        try:
            subprocess.run(["python3", os.path.join(NV, "fetch_assets_news.py"),
                            tmpf, ELEM_DIR, env], capture_output=True, timeout=180)
        except Exception:
            pass
        try:
            os.remove(tmpf)
        except OSError:
            pass
        hits = [p for p in glob.glob(os.path.join(ELEM_DIR, f"scene_{sid:03d}.*"))
                if not p.endswith(".json") and os.path.getsize(p) > 0]
        if hits:
            dst = os.path.join(ELEM_DIR, f"{tag}{os.path.splitext(hits[0])[1]}")
            shutil.move(hits[0], dst)
            return dst
    return None


# ---------- страница ----------

CSS = """
:root{color-scheme:dark}
*{box-sizing:border-box}
body{margin:0;background:#0e0f12;color:#e7e7ea;font:14px/1.5 -apple-system,Segoe UI,Roboto,system-ui,sans-serif}
header{position:sticky;top:0;z-index:10;background:#15161ae0;backdrop-filter:blur(8px);
  border-bottom:1px solid #2a2c33;padding:11px 20px;display:flex;gap:14px;align-items:center;flex-wrap:wrap}
header h1{font-size:15px;margin:0;font-weight:600}
header .sub{color:#9a9aa2;font-size:13px}
header .spacer{flex:1}
button{background:#2b2d36;color:#e7e7ea;border:1px solid #3a3d48;border-radius:7px;padding:7px 13px;font:inherit;cursor:pointer}
button:hover{background:#343742}
.wrap{max-width:1640px;margin:0 auto;padding:18px 20px 60px}
.princ{background:#14181f;border:1px solid #2a3340;border-left:3px solid #3a86ff;
  border-radius:10px;padding:14px 16px;margin-bottom:18px}
.princ h2{margin:0 0 8px;font-size:13px;letter-spacing:.06em;color:#8fbaff;text-transform:uppercase}
.princ ol{margin:6px 0 0;padding-left:22px;color:#c3c7cf}
.princ li{margin:3px 0}
.princ .q{color:#8b8b93;font-size:13px;margin-top:9px}
.showbox{background:#101820;border:1px solid #27394a;border-radius:10px;padding:13px 15px;margin-bottom:18px}
.showbox h2{margin:0 0 4px;font-size:13px;letter-spacing:.05em;color:#8fd4ff;text-transform:uppercase}
.showbox .warn{color:#7f9bb0;font-size:12.5px;margin-bottom:11px}
.showgrid{display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:12px}
.showcard{background:#0c1116;border:1px solid #22303c;border-radius:9px;overflow:hidden}
.showcard img{display:block;width:100%}
.shn{font-size:12px;font-weight:700;color:#cfe7f7;padding:7px 10px 2px;letter-spacing:.03em}
.shh{font-size:12px;color:#8b9bab;padding:0 10px 9px}
.fsbox{background:#1b1520;border:1px solid #4a2f52;border-radius:10px;padding:13px 15px;margin-bottom:18px}
.fsbox h2{margin:0 0 4px;font-size:13px;letter-spacing:.05em;color:#dfa8ff;text-transform:uppercase}
.fsbox .warn{color:#b58cc4;font-size:12.5px;margin-bottom:10px}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(430px,1fr));gap:16px}
.card{margin:0;background:#17181d;border:1px solid #262830;border-radius:12px;overflow:hidden}
.scnum{display:flex;align-items:baseline;gap:10px;padding:11px 14px 0}
.scnum b{font-size:17px}
.meta{color:#8b8b93;font-size:12px;letter-spacing:.02em}
.base{margin:7px 14px 0;padding:7px 9px;background:#101319;border:1px solid #232a34;
  border-radius:7px;font-size:12px;color:#8fa6bd}
.base b{color:#c6d6e6;font-weight:600}
.txt{margin:9px 14px 2px;font-size:13.5px;color:#d7d7db}
.txt mark{background:#3a3000;color:#ffe27a;padding:0 2px;border-radius:3px}
.cardbody{padding:4px 14px 14px}
.elwrap{margin-top:11px;border:1px solid #8a7300;border-radius:9px;background:#201b06;padding:10px}
.elwrap.ok{border-color:#1f6b4f;background:#0e1a15}
.elwrap.ins{border-color:#6a4d8c;background:#1e1830}
.elhead{font-size:12px;font-weight:700;color:#ffe27a;margin-bottom:3px}
.elwrap.ok .elhead{color:#8ef0c8}
.elwrap.ins .elhead{color:#d8c2f5}
.elwhy{font-size:12px;color:#9aa4b2;margin-bottom:8px}
.elwhy i{color:#cfd6e0;font-style:normal}
.elprev{display:block;width:100%;border-radius:7px;border:1px solid #2e3139;background:#0b0b0d;margin-bottom:9px}
.elpanel{display:flex;flex-direction:column;gap:7px}
.elpanel[hidden]{display:none}
.eltxt{width:100%;text-transform:uppercase;font-weight:800;letter-spacing:.5px;
  background:#0e0f12;color:#fff;border:1px solid #3a3d48;border-radius:6px;padding:7px}
.eltxt.lc{text-transform:none;font-weight:500;letter-spacing:0}
.colrow{display:flex;gap:5px}
.colrow button{flex:1;border-radius:5px;padding:4px 2px;font-weight:800;font-size:11px;border:2px solid #555;color:#111}
.colrow button.on{border-color:#fff;box-shadow:0 0 0 2px #7b4dd6}
.c-white{background:#fff}.c-yellow{background:#ffe800}.c-red{background:#ff2620;color:#fff}
.c-green{background:#2ed65e}.c-orange{background:#ff920a}
.fontrow{display:flex;gap:5px;flex-wrap:wrap}
.fontrow button{flex:1 1 62px;border-radius:5px;padding:5px 2px;font-size:11.5px;
  border:2px solid #555;background:#2a2f3a;color:#dfe4ee;line-height:1.1}
.fontrow button.on{background:#7b4dd6;border-color:#a583e8;color:#fff}
.row{display:flex;align-items:center;gap:8px;font-size:12px;color:#a9c9bd;flex-wrap:wrap}
.row input,.row select{background:#0e0f12;color:#e7e7ea;border:1px solid #3a3d48;border-radius:6px;padding:5px 7px;font:inherit}
.row input[type=number]{width:74px}
.row input[type=text]{flex:1;min-width:130px}
.sidebtn{padding:4px 10px;font-size:12px;border-radius:5px;background:#2a2f3a;border:1px solid #444a58;color:#c9cedb}
.sidebtn.on{background:#7b4dd6;border-color:#a583e8;color:#fff}
.slot{border:1px solid #2b3340;border-radius:7px;padding:7px;background:#101319}
.slot h4{margin:0 0 5px;font-size:11.5px;color:#9fd0ff;letter-spacing:.04em}
.slot .warn{font-size:11px;color:#c99a4a;margin-bottom:5px}
.btns{display:flex;gap:8px;margin-top:3px}
.ok-btn{flex:1;padding:8px 10px;font-size:12.5px;font-weight:700;border-radius:6px;
  background:#1f6b4f;border:1px solid #2f8f6a;color:#dffff0}
.ok-btn:hover{background:#268160}
.no-btn{padding:8px 11px;font-size:12px;border-radius:6px;background:#3a1a1a;border:1px solid #6b2b2b;color:#f0b8b8}
.done{font-size:12.5px;color:#8ef0c8;font-weight:600}
.done button{margin-left:8px;padding:3px 9px;font-size:11px;background:#0e0f12;border:1px solid #3a3d48;color:#a9c9bd}
.msg{font-size:11.5px;color:#8ef0c8;min-height:15px}
.addbtn{margin-top:11px;background:#123;border-color:#2b5c96;color:#9fd0ff;font-size:12px;padding:6px 11px}
.tag{font-size:10.5px;padding:1px 6px;border-radius:5px;background:#2b2d36;color:#a9b2c0;border:1px solid #3a3d48}
.tag.layer{background:#0e2a1f;color:#7fd6aa;border-color:#2f6b4f}
.tag.ins{background:#2a1430;color:#dfa8ff;border-color:#5a2f6a}
"""


def _col_row(key, cur):
    return ('<div class="colrow">' + "".join(
        f'<button class="c-{c}{" on" if cur == c else ""}" data-c="{c}" '
        f'onclick="pick(\'{key}\',\'col\',\'{c}\')">{lbl}</button>'
        for c, lbl in COLORS) + "</div>")


def _box_row(key, cur):
    return ('<div class="row"><span>подложка</span>' + "".join(
        f'<button class="sidebtn{" on" if (cur or "plate") == b else ""}" data-b="{b}" '
        f'onclick="pick(\'{key}\',\'box\',\'{b}\')">{lbl}</button>'
        for b, lbl in BOXES) + "</div>")


def _font_row(key, cur):
    return ('<div class="fontrow">' + "".join(
        f'<button class="{"on" if cur == f else ""}" data-f="{f}" '
        f'onclick="pick(\'{key}\',\'fnt\',\'{f}\')">{lbl}</button>'
        for f, lbl in FONTS) + "</div>")


def el_html(it, scenes):
    key = it["key"]
    T = TYPES.get(it["type"], TYPES["label"])
    ok = bool(it.get("approved"))
    ins = T["kind"] == "вставка"
    prev = os.path.join(ELEM_DIR, f"prev_{key}.png")
    p = []
    p.append(f'<div class="elwrap{" ok" if ok else ""}{" ins" if ins else ""}" id="w_{key}">')
    p.append(f'<div class="elhead">{T["ic"]} {T["n"]} '
             f'<span class="tag {"ins" if ins else "layer"}">{T["kind"]}</span></div>')
    if it.get("anchor"):
        p.append(f'<div class="elwhy">ставится на фразе: <i>«{html.escape(it["anchor"])}»</i></div>')
    if os.path.exists(prev):
        p.append(f'<img class="elprev" id="p_{key}" src="{prev}?v={int(os.path.getmtime(prev))}">')
    elif ins:
        p.append('<div class="elprev" style="padding:14px;color:#c99a4a;font-size:12.5px;'
                 'text-align:center">полный экран · превью собирается только по настоящим данным</div>')
        p.append(f'<img class="elprev" id="p_{key}" src="" hidden>')
    else:
        p.append(f'<div class="elprev" id="ph_{key}" style="padding:22px;color:#8b8b93;'
                 'font-size:12.5px;text-align:center">превью ещё не собрано — нажми «обновить превью»</div>')
        p.append(f'<img class="elprev" id="p_{key}" src="" hidden>')
    p.append(f'<div class="elpanel" id="pan_{key}"{" hidden" if ok else ""}>')

    if it["type"] in ("label", "accent", "quote"):
        lc = ' lc' if it["type"] == "quote" else ''
        p.append(f'<input class="eltxt{lc}" id="t_{key}" value="{html.escape(it.get("text",""))}" '
                 f'placeholder="текст элемента" '
                 f'{"" if it["type"]=="quote" else "oninput=\'this.value=this.value.toUpperCase()\'"}>')
        if it["type"] == "quote":
            p.append(f'<div class="row"><span>автор</span><input type="text" id="a_{key}" '
                     f'value="{html.escape(it.get("author",""))}" placeholder="кто сказал"></div>')
    if it["type"] == "comparison":
        for side, ttl in (("left", "ЛЕВЫЙ КРУЖОК"), ("right", "ПРАВЫЙ КРУЖОК")):
            sd = it.get(side, {})
            has = bool(sd.get("photo") and os.path.exists(sd["photo"]))
            p.append(f'<div class="slot"><h4>{ttl}</h4>')
            if not has:
                p.append('<div class="warn">фото нет. Подбирается СВОИМ запросом — '
                         'кадр соседней сцены брать нельзя.</div>')
            p.append(f'<input class="eltxt" id="l_{key}_{side}" value="{html.escape(sd.get("label",""))}" '
                     f'placeholder="подпись под кружком" oninput="this.value=this.value.toUpperCase()">')
            p.append(f'<div class="row" style="margin-top:5px"><input type="text" id="q_{key}_{side}" '
                     f'value="{html.escape(sd.get("query",""))}" placeholder="запрос на фото этого кружка">'
                     f'<button onclick="findPh(\'{key}\',\'{side}\')">найти фото</button></div>')
            if has:
                p.append(f'<div class="row" style="color:#7fd6aa">фото: {html.escape(os.path.basename(sd["photo"]))}</div>')
            p.append("</div>")
    if it["type"] in ("profile", "slider", "bars"):
        p.append(f'<div class="row" style="color:#c99a4a">{T["hint"]}</div>')
        p.append(f'<textarea class="eltxt lc" id="t_{key}" rows="3" '
                 f'style="resize:vertical">{html.escape(it.get("text",""))}</textarea>')

    if it["type"] in ("label", "accent", "quote", "comparison"):
        p.append(_col_row(key, it.get("color", "")))
        p.append(_font_row(key, it.get("font", "")))
    if it["type"] in ("label", "quote"):
        p.append(_box_row(key, it.get("box", "")))
    if it["type"] == "label":
        p.append('<div class="row"><span>сторона</span>'
                 + "".join(f'<button class="sidebtn{" on" if it.get("side","left")==s else ""}" '
                           f'data-s="{s}" onclick="pick(\'{key}\',\'side\',\'{s}\')">{n}</button>'
                           for s, n in (("left", "слева"), ("right", "справа")))
                 + f'<span>высота</span><input type="number" id="y_{key}" min="120" max="960" '
                   f'step="20" value="{it.get("y",760)}"></div>')
    p.append(f'<div class="row"><span>с</span><input type="number" id="s_{key}" step="0.2" '
             f'value="{it.get("start",0)}"><span>по</span><input type="number" id="e_{key}" '
             f'step="0.2" value="{it.get("end",0)}"><span>сек</span></div>')
    p.append(f'<div class="btns"><button class="ok-btn" onclick="appr(\'{key}\')">✓ Утвердить</button>'
             f'<button class="no-btn" onclick="drop(\'{key}\')">✕ Убрать</button>'
             f'<button onclick="save(\'{key}\')">обновить превью</button></div>')
    p.append(f'<span class="msg" id="m_{key}"></span>')
    p.append("</div>")
    p.append(f'<div class="done" id="d_{key}"{"" if ok else " hidden"}>✓ утверждён'
             f'<button onclick="edit(\'{key}\')">изменить</button>'
             f'<button onclick="drop(\'{key}\')">убрать</button></div>')
    p.append("</div>")
    return "".join(p)


def build_page(scenes, d, project):
    items = d["items"]
    tot = len(items)
    ok = sum(1 for i in items if i.get("approved"))
    ins = [i for i in items if TYPES.get(i["type"], {}).get("kind") == "вставка"]
    out = ['<!doctype html><meta charset="utf-8"><title>Элементы · '
           + html.escape(project) + '</title><style>' + CSS + '</style>']
    out.append(f'<header><h1>Элементы инфографики — прототип</h1>'
               f'<span class="sub">{html.escape(project)} · {len(scenes)} сцен · '
               f'утверждено {ok} из {tot}</span><span class="spacer"></span>'
               f'<button onclick="location.reload()">обновить</button></header>')
    out.append('<div class="wrap">')
    if d.get("principle"):
        out.append('<div class="princ"><h2>Принцип этого видеоряда — другой</h2>'
                   + d["principle"] + '</div>')
    bs = [(k, n, h) for k, n, h in BOX_SAMPLES
          if os.path.exists(os.path.join(ELEM_DIR, "show", "lab_%s.png" % k))]
    if bs:
        out.append('<div class="showbox"><h2>Вид подложки — выбери один</h2>'
                   '<div class="warn">Слева подпись, справа цитата, оба куска в натуральном '
                   'масштабе. Кнопки «подложка» стоят на каждом элементе ниже.</div>'
                   '<div class="showgrid">')
        for k, n, h in bs:
            out.append(f'<div class="showcard"><img src="{ELEM_DIR}/show/lab_{k}.png">'
                       f'<img src="{ELEM_DIR}/show/quo_{k}.png">'
                       f'<div class="shn">{n}</div><div class="shh">{html.escape(h)}</div></div>')
        out.append('</div></div>')
    shown = [(f, n, h) for f, n, h in SHOWCASE
             if os.path.exists(os.path.join(ELEM_DIR, "show", f))]
    if shown:
        out.append('<div class="showbox"><h2>Что ещё умеет — образцы на кадрах этого ролика</h2>'
                   '<div class="warn">Это не предложения на минуту, а каталог: скажи, что берём, '
                   'и я поставлю по смыслу. Ниже, в карточках сцен, — то, что я уже предлагаю.</div>'
                   '<div class="showgrid">')
        for f, n, h in shown:
            out.append(f'<div class="showcard"><img src="{ELEM_DIR}/show/{f}">'
                       f'<div class="shn">{n}</div><div class="shh">{html.escape(h)}</div></div>')
        out.append('</div></div>')
    if ins:
        out.append('<div class="fsbox"><h2>Полноэкранные вставки</h2>'
                   '<div class="warn">Прерывают кадр: видеоряд останавливается и '
                   'на весь экран выезжает графика. Поэтому утверждаются отдельно от '
                   'слоёв, которые просто ложатся поверх картинки.</div>')
        for it in ins:
            sc = next((s for s in scenes if int(s["id"]) == int(it.get("scene", 0))), None)
            out.append(f'<div class="meta">после сцены {it.get("scene")} · '
                       f'{it.get("start",0):.1f} с</div>' if sc else "")
            out.append(el_html(it, scenes))
        out.append("</div>")
    out.append('<div class="grid">')
    for s in scenes:
        sid = int(s["id"])
        mine = [i for i in items
                if int(i.get("scene", 0)) == sid
                and TYPES.get(i["type"], {}).get("kind") != "вставка"]
        st = float(s.get("start_sec", 0))
        out.append('<figure class="card">')
        out.append(f'<div class="scnum"><b>{sid}</b><span class="meta">'
                   f'{st:.1f}–{st + float(s["duration_sec"]):.1f} с · '
                   f'{float(s["duration_sec"]):.1f} с</span></div>')
        if s.get("source") or s.get("source_query"):
            out.append(f'<div class="base">база кадра: <b>{html.escape(str(s.get("source","")))}</b>'
                       f' — {html.escape(str(s.get("source_query","")))}</div>')
        out.append('<p class="txt">' + _multi_hl(s["text"], [i.get("anchor") for i in mine]) + '</p>')
        out.append('<div class="cardbody">')
        for it in mine:
            out.append(el_html(it, scenes))
        if not mine:
            out.append('<div class="elwhy" style="margin-top:10px">элементов не предложено — '
                       'в этой фразе их смысл ничего не требует</div>')
        out.append(f'<button class="addbtn" onclick="addEl({sid})">➕ добавить элемент</button>')
        out.append("</div></figure>")
    out.append("</div></div>")
    out.append(JS)
    return "".join(out)


def _multi_hl(text, anchors):
    t = html.escape(text)
    for a in sorted([x for x in anchors if x], key=len, reverse=True):
        a = html.escape(a)
        i = t.lower().find(a.lower())
        if i >= 0 and "<mark>" not in t[max(0, i - 7):i]:
            t = t[:i] + "<mark>" + t[i:i + len(a)] + "</mark>" + t[i + len(a):]
    return t


JS = """
<script>
function val(id,dflt){const e=document.getElementById(id);return e?e.value:dflt}
function onbtn(key,grp){const w=document.getElementById("w_"+key);
  const sel={col:"[data-c].on",fnt:"[data-f].on",side:"[data-s].on",box:"[data-b].on"}[grp];
  const b=w?w.querySelector(sel):null;
  return b?(b.dataset.c||b.dataset.f||b.dataset.s||b.dataset.b):""}
function pick(key,grp,v){const w=document.getElementById("w_"+key);
  const at={col:"data-c",fnt:"data-f",side:"data-s",box:"data-b"}[grp];
  w.querySelectorAll("["+at+"]").forEach(b=>b.classList.remove("on"));
  const b=w.querySelector("["+at+"='"+v+"']"); if(b)b.classList.add("on");
  save(key)}
function body(key){
  const w=document.getElementById("w_"+key);
  const o={text:val("t_"+key,""),author:val("a_"+key,""),
    color:onbtn(key,"col"),font:onbtn(key,"fnt"),side:onbtn(key,"side")||"left",
    box:onbtn(key,"box")||"plate",
    y:parseFloat(val("y_"+key,"760")),
    start:parseFloat(val("s_"+key,"0")),end:parseFloat(val("e_"+key,"0"))};
  ["left","right"].forEach(s=>{
    const l=document.getElementById("l_"+key+"_"+s);
    if(l) o[s]={label:l.value,query:val("q_"+key+"_"+s,"")}});
  return o}
async function save(key,approved){
  const m=document.getElementById("m_"+key); if(m)m.textContent="…";
  const b=body(key); if(approved!==undefined)b.approved=approved;
  try{
    const r=await fetch("elem?key="+key,{method:"POST",
      headers:{"Content-Type":"application/json"},body:JSON.stringify(b)});
    const j=await r.json();
    if(j.prev){const im=document.getElementById("p_"+key);im.src=j.prev+"?v="+Date.now()}
    if(m)m.textContent=j.ok?(j.err?("превью: "+j.err):"сохранено ✓"):"ошибка";
  }catch(e){if(m)m.textContent="ошибка"}
  setTimeout(()=>{const mm=document.getElementById("m_"+key);if(mm)mm.textContent=""},2500)}
async function appr(key){await save(key,true);
  document.getElementById("w_"+key).classList.add("ok");
  document.getElementById("pan_"+key).hidden=true;
  document.getElementById("d_"+key).hidden=false}
function edit(key){document.getElementById("w_"+key).classList.remove("ok");
  document.getElementById("pan_"+key).hidden=false;
  document.getElementById("d_"+key).hidden=true; save(key,false)}
async function drop(key){
  await fetch("elem_drop?key="+key,{method:"POST"});
  const w=document.getElementById("w_"+key); if(w)w.remove()}
async function findPh(key,side){
  const m=document.getElementById("m_"+key); if(m)m.textContent="ищу фото…";
  const q=val("q_"+key+"_"+side,"");
  if(!q){if(m)m.textContent="сначала впиши запрос";return}
  try{
    const r=await fetch("elem_photo?key="+key+"&side="+side,{method:"POST",
      headers:{"Content-Type":"application/json"},body:JSON.stringify({q:q})});
    const j=await r.json();
    if(j.photo){if(m)m.textContent="нашёл ✓";
      if(j.prev){document.getElementById("p_"+key).src=j.prev+"?v="+Date.now()}}
    else if(m)m.textContent="не нашёл — поменяй запрос";
  }catch(e){if(m)m.textContent="ошибка"}}
async function addEl(scene){
  const t=prompt("тип элемента: label / accent / quote / comparison");
  if(!t)return;
  await fetch("elem_add?scene="+scene+"&type="+t,{method:"POST"});
  location.reload()}
</script>
"""


# ---------- сервер ----------

def run(scenes_path, port):
    d0 = json.load(open(scenes_path, encoding="utf-8"))
    scenes = d0["scenes"] if isinstance(d0, dict) else d0
    project = os.path.basename(os.path.abspath("."))
    os.makedirs(ELEM_DIR, exist_ok=True)

    class H(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def end_headers(self):
            self.send_header("Access-Control-Allow-Origin", "*")
            super().end_headers()

        def _json(self, obj, code=200):
            b = json.dumps(obj, ensure_ascii=False).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(b)))
            self.end_headers()
            self.wfile.write(b)

        def do_GET(self):
            p = self.path.split("?")[0].rstrip("/")
            if p in ("", "/elements.html", "elements.html"):
                body = build_page(scenes, load_elems(), project).encode("utf-8")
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

            if route == "elem":
                d = load_elems()
                it = find_item(d, key)
                if not it:
                    return self._json({"ok": False}, 404)
                for f in ("text", "author", "color", "font", "side", "box"):
                    if f in spec:
                        it[f] = str(spec[f])
                for f in ("start", "end", "y"):
                    if f in spec and spec[f] is not None:
                        try:
                            it[f] = round(float(spec[f]), 2)
                        except (TypeError, ValueError):
                            pass
                for side in ("left", "right"):
                    if isinstance(spec.get(side), dict):
                        it.setdefault(side, {})
                        for f in ("label", "query"):
                            if f in spec[side]:
                                it[side][f] = str(spec[side][f])
                if "approved" in spec:
                    it["approved"] = bool(spec["approved"])
                save_elems(d)
                prev, err = render_preview(it, scenes)
                return self._json({"ok": True, "prev": prev, "err": err})

            if route == "elem_drop":
                d = load_elems()
                d["items"] = [i for i in d["items"] if i.get("key") != key]
                save_elems(d)
                return self._json({"ok": True})

            if route == "elem_add":
                d = load_elems()
                sid = int((qs.get("scene") or ["0"])[0])
                typ = (qs.get("type") or ["label"])[0]
                if typ not in TYPES:
                    return self._json({"ok": False}, 400)
                sc = next((s for s in scenes if int(s["id"]) == sid), None)
                st = float(sc.get("start_sec", 0)) if sc else 0.0
                k = "e%d" % (max([int(re.sub(r"\D", "", i["key"]) or 0)
                                  for i in d["items"]] or [0]) + 1)
                it = {"key": k, "scene": sid, "type": typ, "approved": False,
                      "text": "", "start": round(st + 1.0, 2),
                      "end": round(st + 5.0, 2)}
                if typ == "comparison":
                    it["left"] = {"label": "", "query": ""}
                    it["right"] = {"label": "", "query": ""}
                d["items"].append(it)
                save_elems(d)
                return self._json({"ok": True, "key": k})

            if route == "elem_photo":
                d = load_elems()
                it = find_item(d, key)
                side = (qs.get("side") or ["left"])[0]
                q = str(spec.get("q", "")).strip()
                if not (it and q and side in ("left", "right")):
                    return self._json({"ok": False}, 400)
                it.setdefault(side, {})["query"] = q
                ph = search_circle_photo(key, side, q)
                if ph:
                    it[side]["photo"] = ph
                save_elems(d)
                prev, err = render_preview(it, scenes) if ph else (None, "")
                return self._json({"ok": bool(ph), "photo": ph, "prev": prev},
                                  200 if ph else 404)

            return self._json({"ok": False}, 404)

    socketserver.TCPServer.allow_reuse_address = True
    srv = None
    for cand in range(port, port + 60):
        try:
            srv = socketserver.ThreadingTCPServer(("0.0.0.0", cand), H)
            break
        except OSError:
            continue
    if srv is None:
        raise SystemExit("нет свободного порта")
    real = srv.server_address[1]
    print(f"дашборд элементов: http://localhost:{real}/   проект: {project}", flush=True)
    if real != port:
        print(f"  !! порт {port} был занят, поднялся на {real}", flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        srv.shutdown()


if __name__ == "__main__":
    a = [x for x in sys.argv[1:]]
    if not a:
        print(__doc__)
        raise SystemExit(1)
    run(a[0], int(a[1]) if len(a) > 1 else 8790)
