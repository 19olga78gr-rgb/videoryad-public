# -*- coding: utf-8 -*-
"""ГЕЙТ КАДРА: ГОЛОЕ ФОТО В РОЛИК НЕ ПОПАДАЕТ.

user, 23.10.2026: «никаких голимых кадров просто. Вот слой атрибуции. Если
картинка — там обязательный слой атрибуции. Или плашка-кикер, у которой есть
динамика, красная кнопочка, которая мигает. Никаких пустых фотографий вообще».

Исключается это НЕ дисциплиной, а тем, что у фотографии нет дороги в сборку
мимо слоя. Три шага, и третий — запирающий:

    python3 frame_gate.py <scenes.json> --plan     # черновик подписей
    python3 frame_gate.py <scenes.json> --queue    # задания в cards/queue
    python3 frame_gate.py <scenes.json> --check    # ГЕЙТ: exit 1, если голо

`--plan` пишет `attrib.json` — по строке на каждую сцену-фотографию: что
стоит в кикере и что в серой строке под ним. Подписи выведены из полей
сцены (класс источника и запрос, по которому кадр искался) и правятся
глазами: гейт фактов не выдумывает, он лишь не даёт забыть.
`--queue` ставит на эти сцены задания вида `attrib` (кадр + плашка-кикер с
пульсирующей красной точкой) или `lower` (кадр + атрибуция и реплика снизу).
Рисует их ОБЛАКО — `cards_cloud.py`, на машине пользователя не считается
ничего (его слово 22.10).
`--check` вызывается перед сборкой и падает, если осталась хоть одна
фотография без слоя.

Видео-сцены гейт не закрывает: слой поверх видео — дело ffmpeg, не PIL.
Он их перечисляет отдельным списком, чтобы они были видны, а не забыты.
"""
import argparse
import glob
import json
import os
import sys

PHOTO_EXT = ("jpg", "jpeg", "png", "webp")
VIDEO_EXT = ("mp4", "mov", "webm", "mkv")

# класс источника — ровно теми словами, какими бейдж подписан в сборке
BADGE = {"press_photo": "пресс-фото", "press": "пресс-фото",
         "pexels_photo": "сток", "pexels_video": "сток", "stock": "сток",
         "library": "библиотека", "media_library": "библиотека",
         "source_video": "из источника", "youtube": "из источника",
         "telegram": "из источника", "own": "своё"}
STOP = {"реальное", "фото", "фотография", "кадр", "видео", "съёмка", "год",
        "года", "крупный", "план", "настоящее", "настоящая"}


def scenes_of(path):
    d = json.load(open(path, encoding="utf-8"))
    return (d["scenes"] if isinstance(d, dict) else d), d


def asset(images, sid):
    for e in PHOTO_EXT + VIDEO_EXT:
        p = os.path.join(images, f"scene_{sid:03d}.{e}")
        if os.path.exists(p):
            return p, ("video" if e in VIDEO_EXT else "photo")
    return None, None


def drawn(sid):
    """Клип нарисован нами: постер лежит в cards/ рядом со сценой."""
    return os.path.exists(os.path.join("cards", f"scene_{sid:03d}.jpg"))


def queued(sid):
    for f in glob.glob(os.path.join("cards", "queue", "*.json")):
        try:
            if int(json.load(open(f, encoding="utf-8"))["scene"]) == sid:
                return True
        except Exception:
            continue
    return False


def guess(scene):
    """Черновик подписи из того, что в сцене УЖЕ есть. Без выдумки фактов."""
    q = (scene.get("source_query") or scene.get("visual_prompt") or "").strip()
    words = [w for w in q.split() if w.lower().strip(".,") not in STOP]
    head = " ".join(words[:3]).strip(" ,.")
    sub = BADGE.get((scene.get("source") or "").lower(), "архив")
    return head or "кадр", sub


def main():
    ap = argparse.ArgumentParser(description="гейт кадра: ни одной пустой фотографии")
    ap.add_argument("scenes")
    ap.add_argument("--images", default="images")
    ap.add_argument("--plan", action="store_true")
    ap.add_argument("--queue", action="store_true")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--watermark", default=None, help="вотермарка канала")
    a = ap.parse_args()
    if not (a.plan or a.queue or a.check):
        ap.error("укажи --plan, --queue или --check")

    scenes, head = scenes_of(a.scenes)
    wm = a.watermark or (head.get("channel") if isinstance(head, dict) else None) or ""
    photos, videos, covered, missing = [], [], [], []
    for s in scenes:
        sid = int(s["id"])
        path, kind = asset(a.images, sid)
        if drawn(sid):
            covered.append(sid)
            continue
        if kind == "video":
            videos.append(sid)
        elif kind == "photo":
            photos.append(sid)
        else:
            missing.append(sid)

    if a.plan:
        plan = {}
        old = {}
        if os.path.exists("attrib.json"):
            old = json.load(open("attrib.json", encoding="utf-8"))
        for s in scenes:
            sid = str(int(s["id"]))
            if int(sid) not in photos:
                continue
            if sid in old:                      # правленое руками не трогаем
                plan[sid] = old[sid]
                continue
            text, sub = guess(s)
            plan[sid] = {"view": "attrib", "text": text, "sub": sub}
        json.dump(plan, open("attrib.json", "w", encoding="utf-8"),
                  ensure_ascii=False, indent=1)
        print(f"attrib.json: {len(plan)} подписей "
              f"(правь текст глазами, потом --queue)")
        for sid, v in list(plan.items())[:8]:
            print(f"  {sid}: [{v['view']}] {v['text']} · {v['sub']}")
        if len(plan) > 8:
            print(f"  … и ещё {len(plan) - 8}")

    if a.queue:
        if not os.path.exists("attrib.json"):
            sys.exit("нет attrib.json — сначала --plan")
        plan = json.load(open("attrib.json", encoding="utf-8"))
        by_id = {int(s["id"]): s for s in scenes}
        os.makedirs(os.path.join("cards", "queue"), exist_ok=True)
        n = 0
        for sid_s, v in plan.items():
            sid = int(sid_s)
            if sid not in photos or queued(sid):
                continue
            s = by_id[sid]
            path, _ = asset(a.images, sid)
            view = v.get("view", "attrib")
            if view == "lower":
                kw = {"base_photo": os.path.abspath(path), "speaker": v.get("speaker", ""),
                      "words": v.get("words", ""), "speaker_idx": int(v.get("speaker_idx", 0)),
                      "kick": v.get("text", ""), "kick_sub": v.get("sub", ""),
                      "watermark": wm}
            else:
                kw = {"photo": os.path.abspath(path), "text": v.get("text", ""),
                      "sub": v.get("sub", ""), "watermark": wm}
            job = {"scene": sid, "view": view, "kwargs": kw,
                   "dur": round(float(s["duration_sec"]), 2),
                   "anim": min(3.0, float(s["duration_sec"])), "tail_zoom": 0.03}
            json.dump(job, open(os.path.join("cards", "queue", f"scene_{sid:03d}.json"),
                                "w", encoding="utf-8"), ensure_ascii=False, indent=1)
            n += 1
        print(f"заданий поставлено: {n} → дальше cards_cloud.py {a.scenes}")

    if a.check:
        bare = [s for s in photos if not queued(s)]
        print(f"сцен: {len(scenes)} | со слоем: {len(covered)} | "
              f"в очереди на слой: {len([s for s in photos if queued(s)])} | "
              f"видео без слоя: {len(videos)} | без кадра вообще: {len(missing)}")
        if videos:
            print("  видео (слой поверх видео — отдельный путь): " +
                  ", ".join(map(str, videos)))
        if missing:
            print("  БЕЗ КАДРА: " + ", ".join(map(str, missing)), file=sys.stderr)
        if bare:
            print("ГОЛЫЕ ФОТОГРАФИИ БЕЗ СЛОЯ: " + ", ".join(map(str, bare)),
                  file=sys.stderr)
            print("лечение: frame_gate.py --plan → правка attrib.json → "
                  "--queue → cards_cloud.py", file=sys.stderr)
            sys.exit(1)
        if missing:
            sys.exit(1)
        print("ГЕЙТ ПРОЙДЕН: пустых фотографий нет")


if __name__ == "__main__":
    main()
