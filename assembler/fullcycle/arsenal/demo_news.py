# -*- coding: utf-8 -*-
"""Демо-примеры средств НОВОСТНОГО сборщика: движение кадра, эффекты,
всплывашки (фото и слово), бегущая строка, субтитры."""
import json
import os
import shutil
import subprocess
import sys

T = os.path.expanduser("~/.claude/skills/news-video/template")
ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "elements")
WRK = os.path.join(ROOT, "_news")
SRC = os.path.expanduser("~/projects/ds-full-1810/images")
POR = os.path.expanduser("~/projects/ds-full-1810/portraits")
IMG = os.path.join(WRK, "images")
CLP = os.path.join(WRK, "clips")
for d in (OUT, WRK, IMG, CLP):
    os.makedirs(d, exist_ok=True)


def p(n):
    return os.path.join(OUT, n)


def sh(*a, **k):
    return subprocess.run(["nice", "-n", "19"] + list(a), check=True, **k)


def poster(mp4, at=3.0):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(at), "-i", mp4,
                    "-frames:v", "1", "-vf", "scale=out_range=tv", "-frames:v", "1", "-q:v", "3", mp4[:-4] + ".jpg"], check=False)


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


SHOTS = [4, 12, 20, 28]
SCENES = {"scenes": []}
for i, n in enumerate(SHOTS, 1):
    SCENES["scenes"].append({
        "id": i, "duration_sec": 6.0, "start_sec": (i - 1) * 6.0,
        "text": "демонстрационная сцена", "source": "local_library"})
json.dump(SCENES, open(os.path.join(WRK, "scenes.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)

# базы: две сцены видео (нужны для всплывашек), две фото
for i, n in enumerate(SHOTS, 1):
    src = os.path.join(SRC, f"scene_{n:03d}.jpg")
    if i <= 2:
        dst = os.path.join(IMG, f"scene_{i:03d}.mp4")
        if not os.path.exists(dst):
            sh("ffmpeg", "-v", "error", "-y", "-loop", "1", "-i", src, "-t", "6",
               "-vf", "scale=2300:-1,zoompan=z='min(1.0+0.0004*on,1.12)':d=180:"
                      "s=1920x1080:fps=30,format=yuv420p",
               "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", dst)
    else:
        dst = os.path.join(IMG, f"scene_{i:03d}.jpg")
        if not os.path.exists(dst):
            shutil.copy(src, dst)

print("движение кадра:", flush=True)


def _clips(fx=None, tag=""):
    fxp = os.path.join(WRK, "fx.json")
    if fx:
        json.dump(fx, open(fxp, "w", encoding="utf-8"))
    elif os.path.exists(fxp):
        os.remove(fxp)
    for f in os.listdir(CLP):
        os.remove(os.path.join(CLP, f))
    sh(sys.executable, os.path.join(T, "build_clips_1080.py"),
       os.path.join(WRK, "scenes.json"), IMG, CLP)


def _kenburns():
    _clips()
    shutil.copy(os.path.join(CLP, "clip_003.mp4"), p("n_kenburns.mp4"))


step("n_kenburns", _kenburns)


def _blurfill():
    por = os.path.join(IMG, "scene_004.jpg")
    shutil.copy(os.path.join(POR, "scene_101.jpg"), por)
    _clips()
    shutil.copy(os.path.join(CLP, "clip_004.mp4"), p("n_blurfill.mp4"))


step("n_blurfill", _blurfill)


def _fx():
    fxdir = os.path.join(T, "fx")
    _clips({"vignette": True, "grain": 7, "breath": True,
            "flare_every": 1, "flare_opacity": 0.5,
            "layers": ["particles"], "layers_every": 1, "layer_opacity": 0.35,
            "fx_dir": fxdir})
    shutil.copy(os.path.join(CLP, "clip_003.mp4"), p("n_fx.mp4"))


step("n_fx", _fx)

print("всплывашки:", flush=True)


def _ov(key, ov):
    _clips()
    json.dump(ov, open(os.path.join(WRK, "overlays.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    sh(sys.executable, os.path.join(T, "build_overlays.py"), "overlay",
       os.path.join(WRK, "scenes.json"), IMG, CLP,
       os.path.join(WRK, "overlays.json"))
    lst = os.path.join(WRK, "list.txt")
    with open(lst, "w") as f:
        for i in (1, 2):
            f.write(f"file '{os.path.join(CLP, f'clip_{i:03d}.mp4')}'\n")
    sh("ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst,
       "-c", "copy", p(f"{key}.mp4"))


step("n_ov_photo", lambda: _ov("n_ov_photo", {
    "1": {"photo": os.path.join(SRC, "scene_031.jpg"), "style": "right",
          "shape": "circle", "size": "m", "at": 0.6, "sound": "whoosh"},
    "2": {"photo": os.path.join(SRC, "scene_035.jpg"), "style": "up-left",
          "shape": "rounded", "size": "l", "at": 0.6, "sound": "pop"}}))

# всплывашка-слово в новом виде (20.10): пластина с цветной чертой,
# белый узкий гротеск, появление мгновенное
step("n_ov_text", lambda: _ov("n_ov_text", {
    "1": {"text": {"words": "96 дней", "color": "yellow", "pos": "bc",
                   "scale": 0.85, "at": 0.6}},
    "2": {"text": {"words": "проводка обязательна", "color": "red",
                   "pos": "bc", "scale": 0.85, "at": 0.6}}}))

step("n_ov_both", lambda: _ov("n_ov_both", {
    "1": {"photo": os.path.join(SRC, "scene_031.jpg"), "style": "left",
          "shape": "square", "size": "s", "at": 0.5,
          "text": {"words": "ключевой участник", "color": "white", "pos": "br",
                   "scale": 0.75, "at": 1.2}},
    "2": {"photo": os.path.join(SRC, "scene_035.jpg"), "style": "right",
          "shape": "rect", "size": "m", "at": 0.5,
          "text": {"words": "зимний тест", "color": "yellow", "pos": "tl",
                   "font": "times", "scale": 0.9, "at": 1.2}}}))

print("бегущая строка и субтитры:", flush=True)


def _ticker():
    base = p("n_kenburns.mp4")
    tj = os.path.join(WRK, "ticker.json")
    json.dump({"1": {"text": "окно навигации выросло до 96 дней",
                     "approved": True}},
              open(tj, "w", encoding="utf-8"), ensure_ascii=False)
    sh(sys.executable, os.path.join(T, "build_ticker.py"), "one", base,
       "окно навигации выросло до девяноста шести дней", p("n_ticker.mp4"))


step("n_ticker", _ticker)


def _caps():
    """Субтитры ровно тем же путём, что в ролике: build_dynamics собирает
    общий .ass, captions_shard режет его по сценам и подменяет стиль,
    клип вжигает свой кусок. Раньше демо рисовалось отдельной командой с
    жёлтым force_style — и показывало то, чего в сборке давно нет."""
    srt = os.path.join(WRK, "c.srt")
    open(srt, "w", encoding="utf-8").write(
        "1\n00:00:00,300 --> 00:00:03,000\n"
        "Окно навигации выросло почти на месяц\n\n"
        "2\n00:00:03,200 --> 00:00:05,600\n"
        "но проводка по-прежнему обязательна\n\n")
    cfg = os.path.join(WRK, "caps.json")
    json.dump({"srt": srt, "width": 1920, "height": 1080,
               "blocks": {"captions": True}},
              open(cfg, "w", encoding="utf-8"), ensure_ascii=False)
    STV = os.path.expanduser("~/.claude/skills/script-to-video/template")
    ass_all = os.path.join(WRK, "captions.ass")
    sh(sys.executable, os.path.join(STV, "build_dynamics.py"), cfg, ass_all)

    scenes = os.path.join(WRK, "caps_scenes.json")
    json.dump({"scenes": [{"id": 1, "duration_sec": 6.0}]},
              open(scenes, "w", encoding="utf-8"), ensure_ascii=False)
    shard_dir = os.path.join(WRK, "caps_shards")
    sh(sys.executable, os.path.join(T, "captions_shard.py"), scenes, ass_all,
       shard_dir)

    shard = os.path.join(shard_dir, "scene_001.ass")
    fonts = os.path.join(T, "fonts")
    sh("ffmpeg", "-v", "error", "-y", "-i", p("n_kenburns.mp4"),
       "-vf", f"ass='{shard}':fontsdir='{fonts}'",
       "-c:v", "libx264", "-preset", "veryfast", "-crf", "19",
       "-pix_fmt", "yuv420p", p("n_caps.mp4"))


step("n_caps", _caps)
print("всё", flush=True)
