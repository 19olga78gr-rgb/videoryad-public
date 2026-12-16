#!/usr/bin/env python3
"""ВЫРЕЗКА ОТРЕЗКА из официального видео — «вариант A» хвоста 17.10
(видео вместо фото во втором сборщике).

Сосед `template/grab_stream_frame.py` достаёт ОДИН кадр; здесь — живой
кусок на 3-8 секунд, нарезанный под кадр ролика (1920x1080, 25 fps, без
звука), чтобы сцена была не ожившим фото, а настоящей съёмкой.

Источник называется ВРУЧНУЮ (ссылка на видео официального канала: Рада ТВ,
пресс-служба, Кремль, Белый дом, канал парламента). Автоматического поиска
здесь нет СОЗНАТЕЛЬНО: ролик с перезалива или с чужими титрами — именно то,
от чего сборщик и существует.

  python3 grab_stream_clip.py <url> <таймкод> <сек> <out.mp4> [--keep-audio]

  таймкод: секунды, mm:ss или hh:mm:ss

Если вырезка не удалась (ошибка сети, PoToken, видео недоступно) — скрипт
возвращает код 1 и НИЧЕГО не пишет: сцена остаётся на фото, сборка не
падает.
"""
import glob
import os
import subprocess
import sys
import tempfile

W, H, FPS = 1920, 1080, 25

# ---------- КОМУ МОЖНО, А КОМУ НЕЛЬЗЯ (user, 2026-10-18) ----------
# «Официальные источники — это те, за которые нас не будут нагибать:
#  Белый дом, Рада, Зеленский, Кремль, Дума, Евросоюз. За CNN и BBC —
#  сразу пиздюлина». Поэтому вырезка работает ТОЛЬКО с каналов первоисточника,
#  сверка идёт по channel_id, а не по названию: название подделывается
#  перезаливщиком за минуту, идентификатор канала — нет.
OFFICIAL = {
    "UCYxRlFDqcWM4y7FfpiAN3KQ": "The White House",
    "UC6ZhpmNnLxlOYipqh8wbM3A": "U.S. Department of State",
    "UC5V8mErVFOpcQXEb3y9IMZw": "Телеканал Рада (парламент Украины)",
    "UCZkiUDyOBtkaTWGRfGnKaHw": "Кремль / пресс-служба президента РФ",
}
# Разовое исключение (пресс-служба, которой ещё нет в списке) — только
# осознанно: --allow=<channel_id>, ровно тот идентификатор, что печатает
# сам скрипт при отказе. Названия каналов тут не принимаются намеренно.



def to_seconds(ts):
    parts = [float(p) for p in str(ts).split(":")]
    while len(parts) < 3:
        parts.insert(0, 0)
    h, m, s = parts
    return h * 3600 + m * 60 + s


def grab(url, timestamp, seconds, out_path, ffmpeg="ffmpeg", keep_audio=False,
         max_minutes=40, height=720, allow=()):
    """Качает нужный формат ЦЕЛИКОМ нативным загрузчиком и режет локально.

    ИСТОРИЯ ГОЧИ. 2026-10-18 было записано, что вырезать по сети нельзя:
    `--download-sections` делается силами ffmpeg, а статический ffmpeg
    7.0.2 на этой машине на сетевом вводе ПАДАЕТ (`ffmpeg exited with code
    -11`, тот же сегфолт, что описан в template/grab_stream_frame.py).
    20.10.2026: причина найдена и устранена — падал не YouTube и не
    PoToken, а САМА СБОРКА ffmpeg (7.0.2-static от 2024 года). Свежая
    сборка вырезает кусок прямо из потока. Поэтому теперь сначала
    пробуем БЫСТРЫЙ путь: взять у yt-dlp прямую ссылку (`-g`) и дать её
    ffmpeg с `-ss/-t` — качаются только нужные секунды, а не весь файл,
    и двухчасовая трансляция больше не проблема. Если быстрый путь
    сорвался (старый ffmpeg, протухшая ссылка, HLS) — работает прежний
    запасной: скачиваем локально (нативный загрузчик, без ffmpeg) и режем
    уже локальный файл. Отсюда же ограничение по длине ролика — качать
    двухчасовую трансляцию ради четырёх секунд нельзя.
    """
    t0 = to_seconds(timestamp)
    info = subprocess.run(["yt-dlp", "--no-warnings", "--print", "%(duration)s|%(channel)s|%(title)s",
                           "--skip-download", url], capture_output=True, text=True)
    dur, channel, title = 0.0, "", ""
    if info.returncode == 0 and info.stdout.strip():
        parts = info.stdout.strip().splitlines()[-1].split("|")
        try:
            dur = float(parts[0])
        except (ValueError, IndexError):
            dur = 0.0
        channel = parts[1] if len(parts) > 1 else ""
        title = parts[2] if len(parts) > 2 else ""
    # таймкод за пределами ролика — самая частая причина «пустого» файла:
    # раньше ffmpeg молча писал 262 байта и сборка шла дальше с пустышкой
    if dur and t0 >= dur:
        print(f"таймкод {timestamp} ({t0:.0f} с) за пределами ролика "
              f"({dur:.0f} с) — вырезать нечего")
        return None
    if dur and t0 + seconds > dur:
        seconds = max(1.0, dur - t0 - 0.2)
        print(f"до конца ролика меньше запрошенного — беру {seconds:.1f} с")
    # Предел длины остаётся только для ЗАПАСНОГО пути (полная загрузка).
    # Быстрый путь режет прямо из потока, и длина ролика ему не важна —
    # поэтому запрет сместился: сначала пробуем, предупреждаем потом.
    if dur and dur > max_minutes * 60:
        print(f"ролик длиной {dur/60:.0f} мин: если быстрый путь не сработает, "
              f"качать его целиком не буду (предел {max_minutes} мин)")
    cid = ""
    idres = subprocess.run(["yt-dlp", "--no-warnings", "--skip-download",
                            "--print", "%(channel_id)s", url], capture_output=True, text=True)
    if idres.returncode == 0:
        cid = idres.stdout.strip().splitlines()[-1].strip() if idres.stdout.strip() else ""
    if cid not in OFFICIAL and cid not in allow:
        print(f"ОТКАЗ: «{channel or '?'}» ({cid or 'id не определён'}) — не официальный первоисточник.\n"
              f"Берём только каналы ведомств и пресс-служб: {', '.join(sorted(OFFICIAL.values()))}.\n"
              f"Чужое СМИ (CNN, BBC и прочие) в ролик не идёт — это прямой путь к претензии.\n"
              f"Если это всё-таки пресс-служба, добавь её осознанно: --allow={cid}")
        return None
    print(f"источник: {OFFICIAL.get(cid, channel)} · {title[:70]}")

    vf = (f"scale={W}:{H}:force_original_aspect_ratio=increase,"
          f"crop={W}:{H},fps={FPS},format=yuv420p")

    # ---- быстрый путь: режем прямо из потока ----
    gfmt = (f"bv*[height<={height}][protocol^=http]+ba/b[height<={height}]"
            if keep_audio else f"bv*[height<={height}][protocol^=http]/b[height<={height}]")
    g = subprocess.run(["yt-dlp", "--no-warnings", "-f", gfmt, "-g", url],
                       capture_output=True, text=True)
    links = [x for x in (g.stdout or "").splitlines() if x.startswith("http")]
    if links:
        cmd = ["nice", "-n", "19", ffmpeg, "-v", "error", "-y", "-ss", str(t0)]
        if keep_audio and len(links) > 1:
            cmd += ["-i", links[0], "-ss", str(t0), "-i", links[1]]
        else:
            cmd += ["-i", links[0]]
        cmd += ["-t", str(seconds), "-vf", vf, "-c:v", "libx264",
                "-preset", "veryfast", "-crf", "19", "-threads", "4"]
        cmd += (["-c:a", "aac", "-b:a", "128k"] if keep_audio and len(links) > 1
                else ["-an"])
        cmd += [out_path]
        res = subprocess.run(cmd, capture_output=True, text=True)
        if res.returncode == 0 and os.path.exists(out_path) and os.path.getsize(out_path) > 20000:
            print("вырезано прямо из потока (без полной загрузки)")
            return out_path
        print("быстрый путь не сработал, качаю целиком:",
              (res.stderr or "")[-200:].strip())

    # ---- запасной путь: полная загрузка и локальная нарезка ----
    if dur and dur > max_minutes * 60:
        print("быстрый путь не вышел, а ролик слишком длинный для полной "
              "загрузки — дай ссылку на короткий клип или подними --max-minutes")
        return None
    with tempfile.TemporaryDirectory() as tmp:
        tmpl = os.path.join(tmp, "src.%(ext)s")
        fmt = (f"bv*[height<={height}]+ba/b[height<={height}]/b" if keep_audio
               else f"bv*[height<={height}]/b[height<={height}]/b")
        res = subprocess.run(
            ["yt-dlp", "-f", fmt, "--downloader", "native", "-o", tmpl, url],
            capture_output=True, text=True)
        if res.returncode != 0:
            print("yt-dlp не скачал видео:", res.stderr[-600:])
            return None
        src = next(iter(glob.glob(os.path.join(tmp, "src.*"))), None)
        if not src:
            print("yt-dlp отчитался успехом, но файла нет")
            return None
        cmd = ["nice", "-n", "19", ffmpeg, "-v", "error", "-y",
               "-ss", str(t0), "-t", str(seconds), "-i", src,
               "-vf", vf, "-c:v", "libx264", "-preset", "veryfast", "-crf", "19",
               "-threads", "4"]
        cmd += ["-c:a", "aac", "-b:a", "128k"] if keep_audio else ["-an"]
        cmd += [out_path]
        res = subprocess.run(cmd, capture_output=True, text=True)
        if res.returncode != 0:
            print("ffmpeg не нарезал:", res.stderr[-500:])
            return None
    return out_path


def main():
    a = [x for x in sys.argv[1:] if not x.startswith("--")]
    if len(a) < 4:
        print(__doc__)
        sys.exit(1)
    url, ts, sec, out = a[0], a[1], float(a[2]), a[3]
    allow = [x.split("=", 1)[1] for x in sys.argv[1:] if x.startswith("--allow=")]
    r = grab(url, ts, sec, out, keep_audio="--keep-audio" in sys.argv, allow=allow)
    if not r:
        sys.exit(1)
    print(f"отрезок {ts} +{sec}s -> {out}")


if __name__ == "__main__":
    main()
