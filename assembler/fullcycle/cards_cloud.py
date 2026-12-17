# -*- coding: utf-8 -*-
"""ОТРИСОВАТЬ КАРТОЧКИ РОЛИКА В ОБЛАКЕ И РАЗЛОЖИТЬ ПО СЦЕНАМ.

На машине пользователя не считается ничего (его прямое слово 22.10), поэтому
карточки, набранные через `card_put.py`, рисует раннер — одним прогоном на
весь ролик, а не по одной.

    python3 cards_cloud.py <scenes.json> [--target rezerv] [--keep]

Что делает: собирает задания из `cards/queue/`, кладёт их вместе с кодом и
шрифтами в публичный репозиторий свободной цели, ждёт прогон `cards-render`,
забирает клипы, раскладывает в `images/scene_NNN.mp4` (постер — в `cards/`),
сверяет длительность с duration_sec и убирает задание из репозитория.
"""
import argparse
import copy
import glob
import hashlib
import json
import os
import shutil
import subprocess as _sp
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(HERE)
CLOUD = os.path.join(SKILL, "cloud")
VA = os.path.join(CLOUD, "va.sh")
TARGETS = ["cptand-pub", "andiv-pub", "olga-pub", "rezerv", "pyat", "shest"]
# АВТОВЫБОР НЕ ЛЕЗЕТ В `rezerv` (23.10, находка `usuario-21`). Он закреплён за
# разработкой арсенала: её прогоны длинные, а матрица карточек выгребает квоту
# машин аккаунта пачкой. Боевая вкладка попадала туда сама, когда три публичные
# были заняты. Взять `rezerv` по-прежнему можно, но только НАЗВАВ его явно —
# ключом `--target rezerv` или через `va.sh rezerv`.
# ТРУБ ШЕСТЬ, А НЕ ТРИ (13.11, пункт 62 очереди). Пятая и шестая подняты
# 06-07.11, а автовыбор остался на трёх — и вкладка, у которой цель занята
# чужими карточками, перебирала трубы РУКАМИ, хотя две свободные стояли рядом.
# `rezerv` по-прежнему вне автовыбора (его слово 23.10: он за разработкой
# арсенала), берётся только явно.
AUTO_TARGETS = ["cptand-pub", "andiv-pub", "olga-pub", "pyat", "shest"]
REPO = {"cptand-pub": "cptand-bot/videoryad-public",
        "andiv-pub": "andiv1969cher-droid/videoryad-public",
        "olga-pub": "19olga78gr-rgb/videoryad-public",
        "rezerv": "andrey6908-lgtm/videoryad-public",
        # пятая труба, поднята 06.11
        "pyat": "romanovandrey1969g-cloud/videoryad-public",
        # ШЕСТАЯ ТРУБА (поднята 07.11). В `va.sh` и `config.sh` её вписали
        # сразу, а сюда забыли — и карточки на ней не рисовались вовсе.
        # Отказ при этом сработал правильно: скрипт назвал неизвестную цель
        # и встал, вместо того чтобы молча уехать на чужую трубу.
        "shest": "aaa0562425887-ops/videoryad-public"}
DIRS = {"cptand-pub": "videoryad-cloud-cptand-pub", "andiv-pub": "videoryad-cloud-andiv-pub",
        "olga-pub": "videoryad-cloud-olga-pub", "rezerv": "videoryad-cloud-rezerv",
        "pyat": "videoryad-cloud-pyat", "shest": "videoryad-cloud-shest"}
# ВСЕ шрифты скилла: модули арсенала зовут их по-разному (Montserrat в
# киноплёнке, Arimo в устройствах), а чего нет — падает OSError на раннере
# ArialBlack добавлен 11.11 вместе с видом `zal`: крупная надпись и наклейки
# белого зала набираются только им, без него раннер падает OSError.
FONTS = ["RobotoCondensed-Bold.ttf", "Oswald-Bold.ttf", "Tinos-Bold.ttf",
         "Montserrat-Bold.ttf", "Arimo-Bold.ttf", "ArialBlack.ttf",
         # CAVEAT-BOLD ДОБАВЛЕН 27.11.2026 вместе с карточками «Верицы»:
         # `verica_cards.pismo` набирает письмо почерком, без него раннер
         # падает OSError ровно как ArialBlack без зала 11.11.
         "Caveat-Bold.ttf",
         # OSWALD-VF ДОБАВЛЕН 27.11.2026 вместе с карточками «Ольги»:
         # `olga_core.font()` берёт все четыре начертания (head/head_r/
         # head_l/head_m) ИЗ ОДНОГО вариативного файла через
         # `set_variation_by_name` — статичный Oswald-Bold.ttf выше сюда не
         # годится, он только Bold.
         "Oswald-VF.ttf",
         # PTSERIF ДОБАВЛЕН 12.12.2026 вместе с карточками «Шаманов»:
         # `shamany_core.py` набирает заголовки/подписи во ВСЕХ трёх
         # начертаниях (Bold/Italic/Regular), без них раннер падает
         # OSError ровно как ArialBlack без зала 11.11.
         "PTSerif-Bold.ttf", "PTSerif-Italic.ttf", "PTSerif-Regular.ttf"]
# ВЕСЬ АРСЕНАЛ ЕДЕТ В ОБЛАКО (2026-10-23): полный комплект на ролик — это не
# только цитаты, но швы, кинолук, плёнка, устройства, досье, разлёт кусков.
# На машине пользователя не считается ничего (его слово 22.10 и 23.10).
CODE = ["style_cards.py", "quote_paper.py", "quote_variants.py", "render_cards.py",
        "cinematic.py", "film.py", "devices.py", "torn_split.py", "torn_photo.py",
        "photo_card.py", "poster.py", "transitions.py", "frontline.py",
        # ГРАФИКА И КАРТЫ (2026-10-26): без этих двух строк ступени «карты» и
        # «графика» в порядке выбора средств выполнить было НЕЧЕМ — файлы
        # лежали в скилле и в облако не отправлялись. `geo_facts.py` сюда НЕ
        # идёт сознательно: он собирает и сверяет числа ДО постановки задания,
        # на раннере ему делать нечего.
        "charts.py", "datamap.py",
        # ГАЗЕТНАЯ ВЫРЕЗКА (06.11, его прямое слово о раскатке на сборщики
        # новостей). Без этой строки вид есть в двери, а рисовать его в облаке
        # нечем — ровно тот класс «готовность есть, работы нет».
        "vyrezka.py",
        # КОЛЛАЖ ИЗ ВЫРЕЗАННЫХ ФИГУР (14.12.2026): без этой строки вид есть в
        # двери, а рисовать в облаке нечем — тот же класс, что у вырезки 06.11.
        "kollazh.py",
        "oskolki.py", "pritsel.py",      # осколки и прицел (14.12.2026)
        # ДЕСЯТЬ ДЛИННЫХ СЦЕН (13.11, он принял все десять по витрине 8830).
        # Рисуются своим кодом, найденных кадров не требуют. Без этой строки
        # вид есть в двери, а рисовать нечем — тот же класс «готовность есть,
        # работы нет», что был у вырезки 06.11.
        "sceny_kodom.py",
        # ДВЕНАДЦАТЬ КАРТОЧЕК ИЗ «ВЕРИЦЫ» (27.11.2026, принято 26.11). Без
        # этой строки вид есть в двери (`card_put.VIEWS`), а рисовать в
        # облаке нечем — тот же класс «готовность есть, работы нет».
        "verica_cards.py", "verica_core.py",
        # ВОСЕМЬ КАРТОЧЕК ИЗ «ОЛЬГИ» (27.11.2026, принято 26.11, план в
        # effects-library/OPEN-ITEMS.md). Тот же класс мины, что у «Верицы»
        # 24 строки выше.
        "olga_cards.py", "olga_core.py",
        # ВИДЕО-ОКНО (29.11.2026). Тот же класс мины: вид есть в двери
        # (`card_put.VIEWS`), а рисовать в облаке нечем без этой строки.
        "video_okno.py"]


def va(target, *cmd, capture=True, check=False):
    r = subprocess.run(["bash", VA, target, *cmd], capture_output=capture, text=True)
    if check and r.returncode != 0:
        print((r.stderr or r.stdout or "").strip()[:400], file=sys.stderr)
        sys.exit(f"команда не прошла на цели {target}: {' '.join(cmd)}")
    return (r.stdout or "").strip()


def va_s_chasami(target, *cmd, timeout=None):
    """То же, что `va`, но с ЧАСАМИ и без выхода из программы.

    Возвращает (rc, out, err); rc=None означает «не ответило за timeout».
    Нужен для `gh run download`: 09.11 прогон `cards-render` закончился
    success за 3 м 48 с, а локальное скачивание артефактов простояло
    23 МИНУТЫ и встало так же при повторе, хотя артефакты были целы
    (лечилось `kill` и ручным `gh run download <id> -D cards/_down`).
    Без часов это неотличимо от «качается, потерпи», и вкладка теряет
    полчаса на готовой работе — ровно класс «успех значит ничего не
    сделано», только наоборот: работа есть, а забрать её нечем.
    """
    try:
        r = subprocess.run(["bash", VA, target, *cmd], capture_output=True,
                           text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return None, "", ""
    return r.returncode, (r.stdout or ""), (r.stderr or "")


def ensure_clone(target):
    """ЛОКАЛЬНОЙ КОПИИ НЕТ — КЛОНИРУЕМ, А НЕ ОТКАЗЫВАЕМ (2026-10-29).

    Улов вкладки `planeta-stubb-3010`: `olga-pub` и `rezerv` отвечали «нет
    локальной копии репозитория», то есть публичных целей для карточек на
    деле было ДВЕ из четырёх — ровно половина пропускной способности,
    купленной четырьмя аккаунтами. Повод исторический: клоны делал только
    `ship.sh`, а 28.10 пять тяжёлых клонов с историей удалили как мусор
    (по 2,5-6 ГБ). С тех же пор `ship.sh` клонирует `--depth 1`, то есть
    копия весит мегабайты и создаётся за секунды — отказываться не из-за
    чего. Клон делаем ТЕМ ЖЕ аккаунтом через `va.sh`, иначе приватность и
    права уедут не в ту учётку.
    """
    # У РИСОВКИ СВОЙ КЛОН, А НЕ ОБЩИЙ С ФЕТЧЕМ (14.11.2026).
    # С этого дня рисовка карточек уходит ПАРАЛЛЕЛЬНО фетчу (пункт 4 плана
    # по времени сборки) — а `ship.sh` работает в том же каталоге
    # `~/projects/videoryad-cloud-<труба>`. Два git-процесса в одной
    # рабочей копии дают `index.lock`, оборванный rebase и отклонённый
    # push, причём в логе это выглядит как случайный сбой сети. Поэтому
    # каталог свой: `…-cards`. Он лёгкий (`--depth 1`, мегабайты) и
    # создаётся за секунды.
    repo_dir = os.path.expanduser(os.path.join("~/projects",
                                               DIRS[target] + "-cards"))
    if os.path.isdir(os.path.join(repo_dir, ".git")):
        return repo_dir
    url = "https://github.com/%s.git" % REPO[target]
    print("локальной копии нет — клонирую %s (--depth 1, это секунды)" % REPO[target])
    r = subprocess.run(["bash", VA, target, "git", "clone", "--depth", "1",
                        "--single-branch", url, repo_dir],
                       capture_output=True, text=True)
    if not os.path.isdir(os.path.join(repo_dir, ".git")):
        print((r.stderr or r.stdout or "").strip()[:400], file=sys.stderr)
        return None
    return repo_dir


def dirty_queue(target):
    """Клон держит неотправленную очередь — `git pull --rebase` об неё упадёт.

    Поймано 23.10 на `planeta-zapad-front-2410`: вкладка сделала на цели
    `ship.sh --fetch-only`, в клоне остались untracked `queue/<ролик>/*`, и
    пуш карточек лёг с «untracked working tree files would be overwritten».
    Цель в таком состоянии для карточек непригодна — выбираем другую, а не
    падаем на полпути. Чистить queue/ сами НЕ имеем права: там может лежать
    ещё не отправленная очередь ролика.
    """
    repo_dir = ensure_clone(target)
    if repo_dir is None:
        return "локальную копию создать не удалось (нет доступа к репозиторию?)"
    def _q_state():
        r = subprocess.run(["git", "-C", repo_dir, "status", "--porcelain", "--", "queue"],
                           capture_output=True, text=True)
        return [l for l in (r.stdout or "").splitlines() if l.strip()]

    paths = _q_state()
    if paths:
        # ЧУЖИЕ ОЧЕРЕДИ В КЛОНЕ ЧАЩЕ ВСЕГО — ПРОСТО УСТАРЕВШИЙ КЛОН (23.10,
        # находка `usuario-7b`). Облако, закончив сборку, САМО вычищает слот и
        # коммитит это; локальная копия о том не знает, и папки чужих роликов
        # лежат как «неотправленная очередь». Тогда цель кажется занятой, хотя
        # на GitHub всё давно завершено. Лечение — подтянуть, а НЕ удалять
        # чужие папки: `pull --ff-only` безопасен, чужой работы не трогает.
        subprocess.run(["git", "-C", repo_dir, "pull", "--ff-only", "--quiet"],
                       capture_output=True, text=True)
        after = _q_state()
        if not after:
            print(f"  {target}: клон отставал — подтянул, слот чист")
        # ОСТАВШИЕСЯ UNTRACKED-ПАПКИ ЧАЩЕ ВСЕГО ЛОКАЛЬНЫЙ МУСОР (23.10).
        # `pull` их не трогает, потому что в git их нет вовсе: облако вычистило
        # слот на сервере, а локальная копия сохранила папку. Пушу такая папка
        # не мешает — конфликт бывает ТОЛЬКО когда тот же путь приходит с
        # сервера. Поэтому сверяем с origin: чего там нет, то помехой не
        # считаем, иначе цель кажется занятой на ровном месте.
        if after:
            subprocess.run(["git", "-C", repo_dir, "fetch", "--quiet"],
                           capture_output=True, text=True)
            real = []
            for line in after:
                rel = line[3:].strip().strip('"').rstrip("/")
                on_remote = subprocess.run(
                    ["git", "-C", repo_dir, "cat-file", "-e", f"origin/HEAD:{rel}"],
                    capture_output=True, text=True).returncode == 0
                if on_remote:
                    real.append(line)
            if not real:
                print(f"  {target}: в клоне остатки чужих папок ({len(after)}), "
                      "но на сервере их нет — это локальный мусор, пушу не мешает")
            after = real
        paths = after
    if paths:
        return (f"в клоне лежит своя очередь (записей в queue/: {len(paths)}) — "
                "пуш карточек об неё упадёт")
    return ""


def busy(target):
    """Занята ли цель ДЛЯ КАРТОЧЕК — считаем только прогоны `cards-render`.

    23.10, находка `usuario-a7`: вкладка блокировала САМА СЕБЯ. Проверка
    считала занятой любую цель с незавершённым прогоном, а значит и ту, где
    идёт СОБСТВЕННЫЙ фетч вкладки — отправить карточки становилось некуда
    вообще, при трёх рабочих вкладках все три цели «заняты».

    На деле `cards-render` — отдельный workflow со своей группой
    `concurrency`, он с `videoryad-cloud` не конфликтует: они делят только
    лимит машин аккаунта, и карточки (не больше четырёх машин, `max-parallel`)
    просто подождут своей очереди у GitHub. Это ожидание дешевле, чем стоящая
    вкладка.
    """
    out = va(target, "gh", "run", "list", "-R", REPO[target], "--workflow",
             "cards-render.yml", "-L", "3",
             "--json", "status", "-q", '[.[] | select(.status != "completed")] | length')
    if out.strip() not in ("0", ""):
        return f"занята карточками ({out.strip()} прогонов в работе)"
    # сборка на цели карточкам не помеха, но сказать о ней стоит
    other = va(target, "gh", "run", "list", "-R", REPO[target], "--workflow",
               "videoryad-cloud.yml", "-L", "3",
               "--json", "status", "-q", '[.[] | select(.status != "completed")] | length')
    if other.strip() not in ("0", ""):
        print(f"  {target}: идёт сборка ({other.strip()}) — карточки берём сюда же, "
              "они встанут в очередь только за машинами")
    return ""



def zamok_zanyat(target, свой):
    """`base/truby/<target>/kto` занят ДРУГИМ проектом, замку меньше 4 часов.

    15.12.2026, его слово «делай всё» (П.78 из передачи 14.12: «pick_pipe
    путает identity для gh с реальным назначением трубы — чуть не улетело
    на занятую трубу»). Выбор цели (`free_target`) до сих пор СМОТРЕЛ
    только на свои же прогоны карточек (`busy`) и грязную очередь
    (`dirty_queue`) — замок `base/truby`, которым держится вся ТЕМА целиком
    (не только карточки), не считался причиной уйти на другую цель вообще,
    только печатался предупреждением ПОСТФАКТУМ, уже после выбора. Теперь
    это третья причина «занято» наравне с первыми двумя — выбор обходит
    такую трубу, а не садится на неё молча и не говорит об этом только
    задним числом."""
    try:
        lock = os.path.join(SKILL, "base", "truby", target, "kto")
        if not os.path.isfile(lock):
            return ""
        кто_занял = open(lock, encoding="utf-8").read().strip()
        age_min = (time.time() - os.path.getmtime(lock)) / 60
        if os.path.basename(кто_занял.rstrip("/")) != свой and age_min < 240:
            return ("труба занята по замку pick_pipe проектом «%s» (%.0f мин)"
                     % (кто_занял, age_min))
    except OSError:
        pass
    return ""


def _заглушка(path):
    """Кадр из облака, которого на самом деле нет (08.11, улов `usuario-cd`).

    Облако кладёт на неудавшуюся сцену ТЁМНЫЙ файл примерно на 33-36 КБ. По
    размеру он выглядит как настоящая картинка, поэтому проверка «файл есть»
    пропускала его — и карточка рисовалась поверх пустоты. Ловим ЯРКОСТЬЮ:
    у заглушки средняя меньше 45 из 255 при маленьком весе (правило из
    памяти `feedback_cloud_placeholder_size_varies`).
    """
    try:
        if os.path.getsize(path) > 60000:
            return False
        from PIL import Image, ImageStat
        return ImageStat.Stat(Image.open(path).convert("L")).mean[0] < 45
    except Exception:
        return False


def free_target(prefer=None, strict=False, свой=""):
    """strict — цель названа явно (--target): не уходим с неё молча.

    Молчаливый уход и был бедой 23.10: вкладка запустила через `va.sh
    andiv-pub`, а рендер уехал на `cptand-pub`, где лежала её же очередь.

    `свой` — имя СВОЕГО проекта (папка сценария), нужно `zamok_zanyat()`
    отличить «труба держится под мой же проект» от «труба держится под
    чужой» (П.78, 15.12.2026).
    """
    if prefer and strict:
        why = busy(prefer) or dirty_queue(prefer) or zamok_zanyat(prefer, свой)
        if not why:
            return prefer
        # ЗАНЯТАЯ ЦЕЛЬ — НЕ ПОВОД СТОЯТЬ (13.11, пункт 62 очереди; его правило
        # «никто никого не ждёт», сказанное трижды за неделю). Раньше здесь был
        # `sys.exit`, и вкладка перебирала шесть труб руками по одной.
        # Урок 23.10 остаётся в силе: уходить МОЛЧА нельзя — скажем вслух, с
        # какой цели и почему ушли, чтобы пуш не уехал туда, где своя очередь.
        print(f"!! цель {prefer} сейчас не годится: {why}")
        for t in [x for x in AUTO_TARGETS if x != prefer]:
            why2 = busy(t) or dirty_queue(t) or zamok_zanyat(t, свой)
            if why2:
                print(f"  {t}: {why2}")
                continue
            print(f"!! УХОЖУ С {prefer} НА {t} — карточки рисуются там "
                  f"(труб шесть, ждать нечего)")
            return t
        sys.exit(f"цель {prefer} занята ({why}), и свободной среди "
                 f"{', '.join(AUTO_TARGETS)} тоже нет.\n"
                 "  `rezerv` автовыбором НЕ берётся (он за разработкой "
                 "арсенала) — если он точно свободен, назови его явно: "
                 "--target rezerv")
    for t in ([prefer] if prefer else []) + [x for x in AUTO_TARGETS if x != prefer]:
        why = busy(t) or dirty_queue(t) or zamok_zanyat(t, свой)
        if not why:
            return t
        print(f"  {t}: {why}")
    sys.exit("ни одна рабочая цель сейчас не годится. `rezerv` автовыбором НЕ "
             "берётся (он за разработкой арсенала) — если он точно свободен и "
             "нужен, назови его явно: --target rezerv")




def убрать_исходники(a, scenes):
    """ИСХОДНОЕ ФОТО КАРТОЧКИ НЕ ЛЕЖИТ В `images/` РЯДОМ С ГОТОВЫМ КЛИПОМ.

    Живой случай 09.11: в `images/` оказывались и `scene_NNN.jpg`, и
    `scene_NNN.mp4` — сборщик берёт по алфавиту `jpg`, то есть вместо
    нарисованной карточки в ролик уезжает ФОТОГРАФИЯ. Ловил это `selfcheck`
    («в images ДВА файла»), и вкладка тратила круг на уборку руками — то
    есть лечился симптом.
    Откуда второй файл: отправка сама кладёт фото карточки в
    `images/scene_NNN.jpg`, потому что в облако уезжает ТОЛЬКО содержимое
    `images/`. Перенос в сторону стоял ВНУТРИ цикла раскладки, после всех её
    `continue`, — значит на сцене, где клип не приняли по длительности или
    не нашли в артефакте, фото оставалось лежать рядом с ПРЕЖНИМ клипом.
    Поэтому уборка вынесена из цикла и идёт по ВСЕМ рисованным сценам: есть
    готовый клип — исходник переезжает в `cards/replaced/`, откуда его и
    берёт повторная отправка (ветка `_прежний` в `main`). Не удаляем:
    вернуть кадр и перерисовать карточку можно без нового фетча.
    `--keep-frames` оставлен как был — это осознанный обход.
    """
    if getattr(a, "keep_frames", False):
        return
    убрано = []
    for s in scenes:
        if not isinstance(s, dict):
            continue
        if not str(s.get("source") or "").startswith("card:"):
            continue
        try:
            sid = int(s.get("id", -1))
        except (TypeError, ValueError):
            continue
        if not os.path.isfile(os.path.join(a.images, "scene_%03d.mp4" % sid)):
            continue
        for ext in ("jpg", "jpeg", "png", "webp", "mov"):
            p = os.path.join(a.images, "scene_%03d.%s" % (sid, ext))
            if not os.path.isfile(p):
                continue
            os.makedirs(os.path.join("cards", "replaced"), exist_ok=True)
            shutil.move(p, os.path.join("cards", "replaced",
                                        os.path.basename(p)))
            убрано.append(os.path.basename(p))
    if убрано:
        print("исходные кадры карточек убраны из images/ в cards/replaced/ "
              "(иначе сборщик возьмёт jpg вместо клипа): %s"
              % ", ".join(убрано))


def _svericha_proekt(a, tmp):
    """Артефакт из облака ДОЛЖЕН быть от этого ролика (14.11).

    Метку `PROEKT.txt` кладёт отправка рядом с заданиями; в скачанном
    артефакте она приезжает обратно. Не совпала — раскладку не делаем:
    чужие карточки в ролике видно только глазами и только на готовом файле,
    а на листе чужая карта выглядит нормальной картинкой.
    """
    свой = os.path.basename(os.path.dirname(os.path.abspath(a.scenes))) or "?"
    метки = []
    for корень, _, файлы in os.walk(tmp):
        if "PROEKT.txt" in файлы:
            try:
                метки.append(open(os.path.join(корень, "PROEKT.txt"),
                                  encoding="utf-8").read().strip())
            except OSError:
                pass
    чужие = [м for м in метки if м and м != свой]
    if чужие:
        sys.exit("СТОП: в скачанном артефакте карточки ЧУЖОГО ролика — «%s», "
                 "а мы собираем «%s».\n"
                 "  Так в ролик попадают кадры другого канала (чужая гамма и "
                 "подпись в углу) — молча, без единой ошибки.\n"
                 "  Причина: две вкладки на одной цели. Вычисти cards/_down, "
                 "возьми другую цель (--target) и повтори прогон."
                 % (", ".join(sorted(set(чужие))), свой))


def _svericha_sostav(a, jobs):
    """Вид каждой карточки обязан совпасть с нашим `scenes.json` (14.11).

    Улов `usuario-70`: прогон на общей цели отдал КАРТОЧКИ ЧУЖОГО РОЛИКА —
    из 59 видов совпало три. Воркфлоу рисует всю папку `cards/queue`
    репозитория, а туда пишет не одна вкладка: если две оказались на одной
    цели, забор приносит чужое. Метка `PROEKT.txt` ловит это, только когда
    она приехала чужая; состав — надёжнее, он сверяет КАЖДУЮ сцену.
    """
    try:
        d = json.load(open(a.scenes, encoding="utf-8"))
        sc = d.get("scenes", d) if isinstance(d, dict) else d
        наши = {}
        for s_ in sc:
            src = str(s_.get("source", ""))
            if src.startswith("card:"):
                наши[int(s_.get("id"))] = src[5:].strip()
    except (OSError, ValueError, TypeError):
        return
    if not наши:
        return
    чужие, совпало = [], 0
    for j in jobs:
        try:
            sid = int(j.get("scene"))
        except (TypeError, ValueError):
            continue
        вид = str(j.get("view", "")).split(".")[-1]
        # СВЕРЯЕМ НОМЕР СЦЕНЫ, А НЕ ИМЯ ВИДА (14.11, предупреждение
        # `usuario-1f`). Имя двери и имя рисовальщика РАЗНЫЕ: `device →
        # device_scene`, `film → film_strip`, `wall → evidence_wall`,
        # `vyrezka → gazeta`, `torn → torn_split`, `film_frame →
        # film_single`, `dof → depth_of_field`, а `map`, `map_regions` и
        # `bubbles` все трое приходят как `cartogram`. Сравнение имён дало
        # бы 11 ложных расхождений из 63 на ЗДОРОВОМ ролике — и вкладки
        # просто отключили бы проверку. Чужой ролик видно иначе: в нём
        # рисуются сцены, которые у нас карточками НЕ являются.
        наш = наши.get(sid)
        if наш is None:
            чужие.append((sid, вид, "у нас эта сцена не карточка"))
        else:
            совпало += 1
    if чужие and len(чужие) > max(2, 0.2 * len(jobs)):
        print("СТОП: в задании прогона КАРТОЧКИ ЧУЖОГО РОЛИКА — совпало %d "
              "видов из %d." % (совпало, len(jobs)), file=sys.stderr)
        for sid, вид, чего in чужие[:12]:
            print("   сцена %-3d прогон рисует «%s», %s" % (sid, вид, чего),
                  file=sys.stderr)
        sys.exit("   Так в ролик ложатся чужие кадры. Причина: на одной цели "
                 "работают две вкладки — воркфлоу рисует ВСЮ папку "
                 "`cards/queue` репозитория.\n"
                 "   Возьми другую цель (`--target`) и повтори прогон.")


def разложить(jobs, a, tmp):
    _svericha_proekt(a, tmp)
    _svericha_sostav(a, jobs)
    """Разложить скачанные клипы по сценам. Вынесено из `main` 08.11,
    чтобы режим «--разложить» использовал ТОТ ЖЕ код, а не копию: правка
    в одном месте — правило про два файла рисованных кадров.
    Возвращает число разложенных."""
    ok = 0
    os.makedirs(a.images, exist_ok=True)
    os.makedirs("cards", exist_ok=True)
    data = json.load(open(a.scenes, encoding="utf-8"))
    scenes = data["scenes"] if isinstance(data, dict) else data
    ok = 0
    пропало = []
    for j in jobs:
        sid = int(j["scene"])
        mp4 = os.path.join(tmp, f"scene_{sid:03d}.mp4")
        if not os.path.exists(mp4):
            # НЕ ПРОСТО «КЛИПА НЕТ», А ЧЕЙ И ПОЧЕМУ (13.11, третий улов подряд
            # по `vyrezka.figura`; его слово: «раз ловите — фиксите»). Прогон
            # отчитывается успехом, клипов меньше, и вкладка узнавала об этом
            # из строки «53 из 54» без имени сцены.
            _вид = j.get("view", "?")
            _под = ""
            if "figura" in str(_вид) or "split" in str(_вид):
                _под = (" — у этого вида маска режет СИЛУЭТ ЧЕЛОВЕКА; если в "
                        "--photo дано фото без фигуры (здание, зал, карта), "
                        "маска выходит пустой и облако МОЛЧА ничего не "
                        "рисует. Поставь портрет в рост")
            print(f"  сцена {sid} ({_вид}): КЛИПА НЕТ В АРТЕФАКТЕ{_под}",
                  file=sys.stderr)
            пропало.append((sid, _вид))
            continue
        dur = float(j["dur"])
        r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                            "-of", "csv=p=0", mp4], capture_output=True, text=True)
        # 27.10: на битом клипе ffprobe отдаёт 'N/A', float() ронял ВЕСЬ цикл
        # раскладки — уже скачанные клипы оставались в cards/_down и погибали
        # на следующем прогоне (rmtree в начале). Теперь битый клип — пропуск.
        try:
            got = float((r.stdout or "").strip())
        except ValueError:
            print(f"  сцена {sid}: клип битый, ffprobe не дал длительности "
                  f"({(r.stdout or '').strip() or 'пусто'!r}) — перерисуй эту сцену",
                  file=sys.stderr)
            continue
        if abs(got - dur) > 0.2:
            _почему = ("сборщик начнёт клип не с начала, перерисуй")
            if j.get("mode") == "cli":
                # ПОДСКАЗКА ПО ДЕЛУ (08.11): у cli-видов рисовалка слушает
                # `cfg["seconds"]`, а не `dur`. Расхождение почти всегда
                # значит, что правили `dur`, а `cfg` остался старым.
                _почему = ("у этого вида длительность берётся из "
                           "`cfg.seconds` — он разошёлся с `dur`. Прогон "
                           "теперь чинит это сам, перезапусти отправку")
            print(f"  сцена {sid}: длительность разошлась ({got:.2f} против "
                  f"{dur:.2f}) — {_почему}", file=sys.stderr)
            continue
        # старый кадр сцены — в сторону, иначе в images/ окажутся и jpg, и mp4.
        # НО: в сборке с арсеналом тот же кадр нужен как ИСХОДНИК для элемента
        # (плакат, досье, швы берут его на вход). 23.10: из-за этого переноса
        # у шестнадцати сцен кадр исчез, и плакат нарисовался с пустым центром.
        os.makedirs(os.path.join("cards", "replaced"), exist_ok=True)
        for ext in ([] if a.keep_frames else ("jpg", "jpeg", "png", "webp", "mov")):
            old = os.path.join(a.images, f"scene_{sid:03d}.{ext}")
            if os.path.exists(old):
                shutil.move(old, os.path.join("cards", "replaced", os.path.basename(old)))
        shutil.move(mp4, os.path.join(a.images, f"scene_{sid:03d}.mp4"))
        for extra in (f"scene_{sid:03d}.jpg", f"scene_{sid:03d}.sfx.json"):
            p = os.path.join(tmp, extra)
            if os.path.exists(p):
                shutil.move(p, os.path.join("cards", extra))
        ok += 1
        print(f"  сцена {sid} ({j['view']}): клип на месте, {got:.2f} с")

    # УБОРКА ИДЁТ ЗА ЦИКЛОМ И ПО ВСЕМ РИСОВАННЫМ СЦЕНАМ (09.11): внутри цикла
    # она пропускалась на каждой сцене, ушедшей в `continue`, — отсюда и брались
    # два файла на одну сцену при готовом клипе.
    убрать_исходники(a, scenes)

    # Остатки сносим ТОЛЬКО когда разложено всё: иначе уцелевшие клипы нужны
    # для повторной раскладки без нового прогона в облаке (27.10).
    if ok == len(jobs):
        shutil.rmtree(tmp, ignore_errors=True)
    else:
        print(f"  скачанное оставлено в {tmp} — перерисовывать в облаке заново не нужно,"
              " поправь сцены и запусти раскладку повторно", file=sys.stderr)
    if пропало:
        print("!! НЕ ДОЕХАЛО КАРТОЧЕК: %d — %s" % (
            len(пропало), ", ".join("сцена %d (%s)" % t for t in пропало)),
            file=sys.stderr)
        print("   Прогон облака при этом отчитался успехом: смотри строки",
              "выше и лог джоба по этим сценам.", file=sys.stderr)
    return ok

def io_open_read(path):
    """Прочитать метку прогона: одна строка, без исключений наружу."""
    with open(path, encoding="utf-8") as f:
        return f.read().strip()


# ---------------------------------------------------------------------------
# В ПРОГОН ИДУТ ТОЛЬКО ИЗМЕНЁННЫЕ ЗАДАНИЯ (16.11, пункт 199 очереди; его
# вопрос того дня: «почему мы опять замедлились, почему опять встали»).
# Замер по облаку, а не по докладам: `andiv-pub` рисовал «карточки ролика:
# 59 шт» 12м53с и СРАЗУ ЖЕ второй такой же прогон «59 шт» ради ТРЁХ
# исправленных карточек; `pyat` — «62 шт» 9м10с и второй ради ПЯТИ. То есть
# круг правок стоил 9-13 минут ПОЛНОСТЬЮ независимо от числа правок.
# Теперь рядом с клипами лежит `cards/.sdelano.json`: сцена → отпечаток
# задания, по которому клип нарисован, и имя самого клипа. Сошлось всё —
# сцена в прогон не идёт; изменённых нет вовсе — прогона нет вовсе.
SDELANO = os.path.join("cards", ".sdelano.json")


def _klip_na_meste(a, sid):
    """Клип карточки сцены ЛЕЖИТ (а не «прогон отчитался»).

    Пустой файл считается отсутствующим: облако кладёт на неудавшуюся сцену
    обрезок на сотни байт, и «файл есть» на нём врёт (класс 24.10 «успех
    значит ничего не сделано»).
    """
    клип = os.path.join(a.images, "scene_%03d.mp4" % int(sid))
    try:
        return os.path.isfile(клип) and os.path.getsize(клип) > 1000
    except OSError:
        return False


def _klip_svezhee_zadaniya(a, sid):
    """Клип НАРИСОВАН ПО ЭТОМУ заданию, а не лежит с прошлого раза.

    Правило 14.11 (улов `usuario-70`): время файла старше времени задания —
    значит перерисовка не доехала, сколько бы бодро прогон ни отчитался.
    Здесь оно работает в обе стороны: такой клип не получает отпечатка, и
    следующий прогон берёт сцену обратно САМ. Иначе экономия пункта 199
    превратилась бы в молчаливую подмену: пин свежего задания на старый клип.
    Задания нет на диске (поставлено вручную, уже вычищено) — верим клипу.
    """
    if not _klip_na_meste(a, sid):
        return False
    зад = os.path.join("cards", "queue", "scene_%03d.json" % int(sid))
    try:
        if not os.path.exists(зад):
            return True
        return (os.path.getmtime(os.path.join(a.images,
                                              "scene_%03d.mp4" % int(sid)))
                >= os.path.getmtime(зад) - 1)
    except OSError:
        return False


def _otpechatok(job):
    """md5 задания в КАНОНИЧЕСКОМ виде — иначе отпечаток врёт.

    Два места, где задание меняется само, а смысл остаётся тем же: порядок
    ключей (его не держит ни `json.dump`, ни правка руками) и `cfg.seconds`
    у видов `mode: cli` — его правит под `dur` сама отправка (правка 08.11).
    Поэтому хешируем КОПИЮ, приведённую к тому виду, что уедет в облако: без
    этого любой cli-вид считался бы изменённым на каждом прогоне, и вся
    экономия пункта 199 сошла бы на нет молча.
    """
    j = copy.deepcopy(job)
    if j.get("mode") == "cli" and isinstance(j.get("cfg"), dict):
        try:
            _dur = float(j.get("dur") or 0)
        except (TypeError, ValueError):
            _dur = 0
        if _dur:
            j["cfg"]["seconds"] = round(_dur, 2)
    # ОТПЕЧАТОК ПО ТЕКСТУ ЗАДАНИЯ НЕ ВИДИТ ПОДМЕНУ ФОТО ПОД ТЕМ ЖЕ ПУТЁМ
    # (28.11.2026, пункт 205, улов usuario-01) — `--photo` ссылается на файл
    # по пути (cards/photo/card_NNN.jpg), а не везёт его байты в самом
    # задании; если файл по тому же пути подменили, а остальные поля
    # задания не тронули, текст JSON не меняется, и облако решает «не
    # изменилось» — не перерисовывает. Добавляем хеш САМОГО ФАЙЛА, если он
    # указан и существует.
    _ph = (j.get("kwargs") or {}).get("photo")
    if _ph and os.path.isfile(_ph):
        try:
            j["_photo_md5"] = hashlib.md5(open(_ph, "rb").read()).hexdigest()
        except OSError:
            pass
    тело = json.dumps(j, ensure_ascii=False, sort_keys=True)
    return hashlib.md5(тело.encode("utf-8")).hexdigest()


def _otpechatki_zadaniy(jobs):
    """Отпечатки СНИМАЮТСЯ СРАЗУ ПОСЛЕ ЧТЕНИЯ ОЧЕРЕДИ, до любых починок.

    Дальше по ходу отправки задание правится на месте: подменяется пропавшее
    фото, равняется `cfg.seconds`. Снимешь отпечаток в конце — он будет от
    ПОЧИНЕННОГО задания, а следующий прогон прочитает с диска прежнее, не
    совпадёт и перерисует всё заново. Поэтому отпечаток один на весь запуск.
    """
    отп = {}
    for j in jobs:
        try:
            отп[int(j.get("scene"))] = _otpechatok(j)
        except (TypeError, ValueError):
            continue
    return отп


def _chitat_sdelano():
    """Что уже нарисовано: сцена (строкой) → {md5, klip, vid, kogda}."""
    try:
        d = json.load(open(SDELANO, encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _zapisat_sdelano(jobs, a, отп):
    """Запомнить отпечатки тех заданий, чей клип ЛЁГ НА МЕСТО.

    Пишем по факту файла на диске, а не по рапорту прогона — иначе запись
    сама станет врать и сцена больше никогда не перерисуется. Записи прошлых
    прогонов не трогаем: в прогон идут не все сцены ролика. Клипа нет —
    запись СНИМАЕМ, чтобы следующий прогон взял сцену обратно (пункт 204).
    """
    было = _chitat_sdelano()
    стало = 0
    for j in jobs:
        try:
            sid = int(j.get("scene"))
        except (TypeError, ValueError):
            continue
        _md5 = отп.get(sid) or _otpechatok(j)
        _прежняя = было.get(str(sid))
        _та_же = (isinstance(_прежняя, dict)
                  and _прежняя.get("md5") == _md5)
        # НОВЫЙ ОТПЕЧАТОК ПИШЕТСЯ ТОЛЬКО НА КЛИП СВЕЖЕЕ ЗАДАНИЯ (16.11).
        # Клип на месте, но старше задания — это как раз недоехавшая
        # перерисовка (правило 14.11): записав его, мы бы РАЗ И НАВСЕГДА
        # закрыли сцене путь к повтору, и пустая карточка уехала бы в ролик.
        # А вот УЖЕ ЗАПИСАННЫЙ и тот же самый отпечаток время не пересматривает:
        # mtime задания сдвигает любая перезапись тем же содержимым и любой
        # переезд папки, а отпечаток от этого не меняется. Иначе сцена
        # моталась бы «готова → рисуем → готова» на пустом месте.
        if not (_та_же and _klip_na_meste(a, sid)) \
                and not _klip_svezhee_zadaniya(a, sid):
            было.pop(str(sid), None)
            continue
        было[str(sid)] = {
            "md5": _md5,
            "klip": os.path.join(a.images, "scene_%03d.mp4" % sid),
            "vid": j.get("view", ""),
            "kogda": time.strftime("%Y-%m-%d %H:%M"),
        }
        стало += 1
    try:
        os.makedirs("cards", exist_ok=True)
        json.dump(было, open(SDELANO, "w", encoding="utf-8"),
                  ensure_ascii=False, indent=1, sort_keys=True)
    except OSError as e:
        print("отпечатки заданий не записались (%s) — следующий прогон "
              "пойдёт полным комплектом" % e, file=sys.stderr)
    return стало


def _tolko_izmenennye(jobs, a, отп):
    """Отобрать задания, которые действительно надо рисовать.

    Сцена НЕ идёт в прогон, только когда сошлось всё трое: отпечаток задания
    тот же, клип лежит в `images/` и он не пустой. Любое расхождение — рисуем:
    правленое задание, пропавший клип (пункт 204), потерянная запись об
    отпечатке. Отказывать осторожнее нельзя: лучше лишний клип в прогоне, чем
    пустая сцена в ролике.
    Возвращает (что рисовать, номера готовых, причины по номерам).
    """
    сделано = _chitat_sdelano()
    нужны, готовы, причины = [], [], {}
    for j in jobs:
        try:
            sid = int(j.get("scene"))
        except (TypeError, ValueError):
            # без номера сцены сверять нечем — рисуем
            нужны.append(j)
            continue
        зап = сделано.get(str(sid))
        if not isinstance(зап, dict) or not зап.get("md5"):
            # ЗАПИСИ ЕЩЁ НЕТ — ВЕРИМ ВРЕМЕНИ ФАЙЛА, ОДИН РАЗ НА ПРОЕКТ
            # (16.11). Без этого правка пункта 199 начинала экономить только
            # со ВТОРОГО прогона, а шесть роликов, уже стоящих в работе,
            # заплатили бы каждый по лишнему полному кругу 9-13 минут.
            # Правило то же, которым 14.11 ловится недоехавшая перерисовка:
            # клип СВЕЖЕЕ своего задания — значит нарисован по нему. Дальше
            # сверка идёт отпечатком, время больше не спрашивается.
            if not _klip_svezhee_zadaniya(a, sid):
                причины[sid] = "отпечатка нет"
        elif зап.get("md5") != (отп.get(sid) or _otpechatok(j)):
            причины[sid] = "задание изменилось"
        elif not _klip_na_meste(a, sid):
            причины[sid] = "клипа нет на месте"
        if sid in причины:
            нужны.append(j)
        else:
            готовы.append(sid)
    return нужны, готовы, причины



def _chitaemost_do_otpravki(jobs, scenes_path=None):
    """ПУСТУЮ КАРТОЧКУ ЛОВИМ ДО ОБЛАКА, А НЕ ПОСЛЕ (15.11, улов `usuario-09`).

    Гейт читаемости по готовым клипам работает ПОСЛЕ раскладки, то есть
    найденная им пустая карточка стоит ещё одного прогона: у темы 1 вышло
    три прогона вместо одного (56 + дельта 4 + добор 1). Постеры тех же
    заданий рисуются локально за секунды — 55 карточек ролика 15.11 заняли
    25 с, против девяти минут облачного прогона. Поэтому меряем здесь и
    называем пустые сцены ДО пуша; это предупреждение, а не отказ —
    решение за вкладкой.

    ОТКЛЮЧЕНО 10.12.2026, его прямое слово (жёстко и навсегда): никакие
    операции не трогают ресурсы его машины, даже секундные. Раньше здесь
    автоматически запускался локальный render_cards.py --postery на
    КАЖДУЮ отправку карточек в облако — вкладки сами его не звали, но
    это не защищало: он срабатывал скрыто внутри общего кода. Проверку
    пустых карточек теперь делает только облачный гейт читаемости ПОСЛЕ
    раскладки (дороже на один лишний прогон при находке, но без нагрузки
    на его ПК) — цена принята сознательно, дешевле локальной работы не
    бывает, если локальной работы не должно быть вообще.
    """
    return
    import subprocess as _sp, tempfile as _tf, shutil as _sh
    здесь = os.path.dirname(os.path.abspath(__file__))
    стенд = os.path.join(здесь, "render_cards.py")
    гейт = os.path.join(os.path.dirname(здесь), "template", "chitaemost.py")
    if not (os.path.exists(стенд) and os.path.exists(гейт)):
        return
    врем = _tf.mkdtemp(prefix="chit-")
    try:
        _зад = os.path.join(врем, "jobs.json")
        json.dump(jobs, open(_зад, "w", encoding="utf-8"), ensure_ascii=False)
        os.makedirs(os.path.join(врем, "cards"), exist_ok=True)
        if scenes_path and os.path.exists(scenes_path):
            _sh.copy(scenes_path,
                     os.path.join(врем, os.path.basename(врем) + ".scenes.json"))
        окр = dict(os.environ, VIDEORYAD_JOBS=_зад)
        _sp.run([sys.executable, стенд, os.path.join(врем, "cards"), "--postery"],
                env=окр, capture_output=True, text=True, timeout=600)
        r = _sp.run([sys.executable, гейт, врем, "--tiho"],
                    capture_output=True, text=True, timeout=300)
        if r.returncode == 1 and r.stdout.strip():
            print("ЧИТАЕМОСТЬ ДО ОТПРАВКИ — поправь СЕЙЧАС, пока прогон один:",
                  file=sys.stderr)
            print(r.stdout.strip(), file=sys.stderr)
    except Exception as e:
        print("проверка читаемости до отправки не прошла: %s" % e, file=sys.stderr)
    finally:
        _sh.rmtree(врем, ignore_errors=True)


def _polnota_pered_otpravkoy(jobs, scenes_path=None):
    """ПРОГОН УХОДИТ ОДИН РАЗ — КОГДА КОМПЛЕКТ ЗАКРЫТ (14.11.2026).

    Его вопрос того же дня: «каким образом нам кратно сократить время
    сборки дашборда». Замер: на двух роликах подряд рисовка шла ТРИ-ЧЕТЫРЕ
    прогона вместо одного, по девять минут каждый, — то есть около получаса
    чистого ожидания на ролик. Причина всегда одна и та же: отправили рано.
    Вкладка шлёт прогон на часть карточек, продолжает править остальные, и
    поправленное уезжает следующим прогоном; живой случай 14.11 — «снимки
    сцен 39, 43, 52, 59 я правила ПОСЛЕ пуша, значит отрисуются со старыми».

    Поэтому перед отправкой сверяем ОДНУ вещь, которую видно без облака:
    на каждую сцену-карточку в раскадровке есть задание в очереди. Нет —
    называем недостающие сцены и НЕ отправляем: дешевле доставить их сейчас,
    чем ждать второй прогон.

    Снятые координатором виды берутся из `obyazatelno-spisok.json`
    (там же записано, кто снял и чем заменил), сцены с уже готовым клипом
    пропускаются. Обход на крайний случай — `VIDEORYAD_CARDS_CHASTYAMI=1`:
    он печатает, сколько сцен уедет позже.
    """
    import glob as _g
    # ЧИТАЕМ ИМЕННО ТОТ ФАЙЛ, КОТОРЫЙ НАЗВАЛИ (15.11, улов `usuario-10`).
    # Было: первый `*.scenes.json` по алфавиту. В папке забора рядом лежит
    # сырой `codex.scenes.json` агента — в нём сцена 1 ещё карточка, хотя в
    # рабочем файле она давно переведена в `local_library`. Гейт отбивал
    # отправку «1 сцена без задания» при закрытом комплекте 56 из 56, и
    # лечилось это только переименованием чужого файла.
    сцены_файл = [scenes_path] if scenes_path and os.path.exists(scenes_path) \
        else sorted(_g.glob("*.scenes.json"))
    if not сцены_файл:
        return
    try:
        _d = json.load(open(сцены_файл[0], encoding="utf-8"))
    except (OSError, ValueError):
        return
    сц = _d.get("scenes", _d) if isinstance(_d, dict) else _d
    есть = {int(j.get("scene") or 0) for j in jobs}
    готовые = set()
    for ф in _g.glob(os.path.join("cards", "scene_*.jpg")) + \
             _g.glob(os.path.join("cards", "scene_*.mp4")):
        try:
            готовые.add(int(os.path.basename(ф)[6:9]))
        except ValueError:
            pass
    нет = []
    for i, s_ in enumerate(сц, 1):
        if not str(s_.get("source", "")).startswith("card:"):
            continue
        try:
            ном = int(str(s_.get("id") or i))
        except ValueError:
            ном = i
        if ном in есть or ном in готовые:
            continue
        нет.append((ном, str(s_.get("source", ""))[5:]))
    if not нет:
        print("комплект закрыт: задание есть на каждую карточку — "
              "прогон уходит ОДИН раз")
        return
    спис = ", ".join("%d (%s)" % (н, в) for н, в in нет[:12])
    if os.environ.get("VIDEORYAD_CARDS_CHASTYAMI") == "1":
        print("ВНИМАНИЕ: комплект НЕ закрыт, но стоит "
              "VIDEORYAD_CARDS_CHASTYAMI=1 — отправляю частями.")
        print("  поедут следующим прогоном (%d): %s" % (len(нет), спис))
        return
    print("ОШИБКА: комплект не закрыт — %d сцен-карточек БЕЗ задания: %s"
          % (len(нет), спис), file=sys.stderr)
    print("  Прогон рисовки стоит девять минут. Отправив сейчас, ты "
          "потратишь их дважды: эти сцены поедут вторым прогоном, а всё,\n"
          "  что поправишь по ходу первого, — третьим. Замер 14.11: "
          "три-четыре прогона на ролик вместо одного.", file=sys.stderr)
    print("  Доставь карточки (`kartochki_batch.py`, `card_put.py`) и "
          "повтори. Снятый вид запиши в `obyazatelno-spisok.json`.",
          file=sys.stderr)
    print("  Крайний случай — `VIDEORYAD_CARDS_CHASTYAMI=1`.", file=sys.stderr)
    sys.exit(4)


def main():
    ap = argparse.ArgumentParser(description="облачный рендер карточек ролика")
    ap.add_argument("scenes")
    ap.add_argument("--target", default=None, choices=TARGETS)
    ap.add_argument("--images", default="images")
    ap.add_argument("--keep", action="store_true", help="не убирать задание из репозитория")
    ap.add_argument("--разложить", "--place-only", action="store_true", dest="place_only",
                    help="не ходить в облако: разложить то, что уже скачано в cards/_down")
    ap.add_argument("--keep-frames", action="store_true",
                    help="не уносить исходные кадры: они нужны элементам арсенала")
    # ПРЕЖНЕЕ ПОВЕДЕНИЕ — ПО КЛЮЧУ, А НЕ ПО УМОЛЧАНИЮ (16.11, пункт 199):
    # полный комплект гонится, когда его просят словом, а не каждый раз.
    # ГДЕ ОТПЕЧАТОК СЛЕП, И ЭТО НАДО ЗНАТЬ: он считается по СОДЕРЖИМОМУ
    # ЗАДАНИЯ. Правка самого рисовальщика (новый приём зала, другая гамма,
    # починка вида в `render_cards`/`zal_*`/`charts`) задание не меняет —
    # значит сцены считаются готовыми и НОВЫЙ КОД ДО НИХ НЕ ДОЕДЕТ. После
    # раскатки правки движка прогон по ролику звать с `--заново`.
    ap.add_argument("--заново", "--vse", "--all", action="store_true",
                    dest="zanovo",
                    help="рисовать ВЕСЬ комплект, не глядя на отпечатки "
                         "заданий (как было до 16.11)")
    a = ap.parse_args()

    # СТАРТОВЫЙ ПИК НЕ СКЛАДЫВАЕМ: ЖДЁМ ПАМЯТЬ И СТАРТУЕМ ПО ОДНОМУ (14.11,
    # улов `usuario-ac`, третий снятый прогон за смену). На машине 7,9 ГБ, а
    # вкладок шесть, и у каждой свой `cards_cloud` плюс заход агента. Сама
    # рисовка лёгкая — она ждёт облако, — но СТАРТ (клон репозитория,
    # упаковка заданий, пуш) у шестерых совпадает, и харнесс снимает прогон
    # «running low on memory». Снаружи это выглядит как «прогон был», а
    # правка не уехала: лог пуст, клип прежний — класс «успех без
    # результата», самый дорогой.
    # Поэтому замок ТОЛЬКО на фазу старта (не на всё ожидание облака) плюс
    # ворота по свободной памяти. Очереди из этого не выходит: держим замок
    # секунды, а не минуты.
    _mem_min = int(os.environ.get("CARDS_MIN_MB", "1200"))

    def _mem_av():
        try:
            for line in open("/proc/meminfo", encoding="utf-8"):
                if line.startswith("MemAvailable:"):
                    return int(line.split()[1]) // 1024
        except OSError:
            pass
        return _mem_min

    # ЗАМКА ЗДЕСЬ НЕТ СОЗНАТЕЛЬНО: эксклюзивный замок на всю работу поставил
    # бы шесть вкладок в очередь на всё время облака — прямо против его
    # правила «никто никого не ждёт». Хватает ворот по памяти: ждут только
    # те, кто стартует в пик, и ровно столько, сколько нужно.
    #
    # ПОТОЛОК ОЖИДАНИЯ БЫЛ 300 С, ПОТОМ ШЁЛ КАК ЕСТЬ — РОВНО ТА ЖЕ МИНА,
    # ЧТО В `codex_ask.sh` (27.11.2026, улов `usuario-ce`: три прогона
    # подряд сняты харнессом по памяти на старте). При шести вкладках разом
    # доминирующий держатель памяти — не другой `cards_cloud` (он сам лёгкий
    # и быстрый), а живой `codex exec`: после правки `codex_ask.sh` того же
    # дня он может держать ~3 ГБ до CODEX_TIMEOUT+300 с (до 20 мин). 300 с
    # ожидания здесь этого не покрывали, и ворота пропускали прогон на
    # верную смерть. Потолок поднят до того же порядка, и после него —
    # НЕ «иду как есть», а честный отказ: сгоревший прогон (клон+пуш уехали
    # вникуда, лог пуст) дороже, чем ответ «подожди и повтори».
    if not a.place_only:
        _ж2 = 0
        _ждать_до = int(os.environ.get("CARDS_MEM_WAIT_MAX", "1200"))
        while _mem_av() < _mem_min and _ж2 < _ждать_до:
            if _ж2 == 0:
                print("свободной памяти %d МБ из нужных %d — жду до %d мин, "
                      "иначе харнесс снимет прогон и правка не уедет (лог "
                      "пуст, клип прежний — улов 27.11)"
                      % (_mem_av(), _mem_min, _ждать_до // 60), file=sys.stderr)
            time.sleep(10)
            _ж2 += 10
        if _mem_av() < _mem_min:
            sys.exit("!! свободной памяти так и не хватило (%d из %d МБ за "
                      "%d мин) — не запускаю клон/пуш, задание цело. "
                      "Повтори тем же вызовом." % (_mem_av(), _mem_min,
                                                    _ждать_до // 60))
        if _ж2:
            print("память освободилась через %d с, иду" % _ж2, file=sys.stderr)

    # ОЧЕРЕДЬ ЖИВЁТ РЯДОМ СО СЦЕНАМИ, А НЕ В ТЕКУЩЕЙ ПАПКЕ (13.11, пункт 47
    # очереди; улов `usuario-65`). Инструмент искал `cards/queue` от того
    # места, откуда его позвали: первый заход печатал «в cards/queue нет
    # заданий», а позванный из каталога скилла — СОЗДАВАЛ `template/cards/`
    # и этим останавливал раскатку целиком («в боевых папках файлы, которых
    # нет в манифесте»). Живой случай того же дня: мусор в `template/cards`
    # и отбитая раскатка по десяти целям.
    _база = os.path.dirname(os.path.abspath(a.scenes))
    if os.path.isdir(_база) and os.path.abspath(os.getcwd()) != _база:
        os.chdir(_база)
        a.scenes = os.path.basename(a.scenes)
        print("рабочая папка: %s" % _база)

    # СИНХРОНИЗАЦИЯ С «-cloud»-ЗЕРКАЛОМ, АВТОМАТИЧЕСКИ (30.11.2026, разбор
    # долгого затора на теме «Европа к войне»: правки scenes.json руками
    # (card_put.py, смена source на press_photo и т.п.) уезжали только в
    # папку проекта, а `<имя>-cloud/<имя>.scenes.json` оставался старым.
    # Фетч потом читал ИМЕННО cloud-копию, тихо подсовывал старое фото или
    # считал убранную карточку «пропавшим клипом» (podmena.cards_lost) —
    # и то, и другое уходило в ОТКАЗ фазы, не объясняя причину. То же самое
    # нашла независимо `usuario-70` на другой теме в ту же смену — значит
    # это не разовая невнимательность одной вкладки, а дыра устройства.
    # Лечим в ОДНОМ месте, вызываемом и из faza.sh, и напрямую: локальный
    # scenes.json — источник правды, зеркало просто подгоняется под него
    # перед КАЖДЫМ прогоном карточек.
    _scenes_abs = os.path.abspath(a.scenes)
    _proj_dir = os.path.dirname(_scenes_abs) or "."
    _cloud_dir = (_proj_dir[:-6] if _proj_dir.endswith("-cloud")
                  else _proj_dir + "-cloud")
    if os.path.isdir(_cloud_dir) and os.path.abspath(_cloud_dir) != os.path.abspath(_proj_dir):
        _cloud_scenes = os.path.join(_cloud_dir, os.path.basename(_scenes_abs))
        try:
            if (not os.path.isfile(_cloud_scenes)
                    or open(_cloud_scenes, "rb").read() != open(_scenes_abs, "rb").read()):
                shutil.copy2(_scenes_abs, _cloud_scenes)
                print("  зеркало -cloud подогнано под локальный scenes.json: %s"
                      % _cloud_scenes)
        except OSError as _e:
            print("  !! не удалось сверить/скопировать зеркало -cloud (%s) — "
                  "продолжаю, но это тот самый рассинхрон" % _e, file=sys.stderr)

    # ОСИРОТЕВШИЕ ЗАДАНИЯ КАРТОЧЕК — ЧИСТКА САМА, А НЕ РУКАМИ (30.11.2026,
    # тот же разбор). Сцена сменила source с «card:<вид>» на press_photo/
    # local_library/direct_url ПОСЛЕ того, как для неё уже лежало задание
    # в cards/queue/ (или готовый клип/постер в cards/) — тогда
    # podmena.cards_lost() всё равно находит её в card_ids() СТАРОГО
    # прогона через сравнение «постер есть — клипа нет» и валит фетч
    # «ПРОПАЛИ КЛИПЫ», хотя сцена давно не карточка. Снимаем queue/.sdelano
    # /постер для каждой сцены, которой сейчас НЕТ среди card:* — до того,
    # как они попадут в задание на прогон.
    try:
        _d_scenes = json.load(open(_scenes_abs, encoding="utf-8"))
        _sc_list = _d_scenes.get("scenes", _d_scenes) if isinstance(_d_scenes, dict) else _d_scenes
        _card_now = {int(_s["id"]): str(_s.get("source") or "") for _s in _sc_list
                     if str(_s.get("source") or "").startswith("card")}
    except (OSError, ValueError, KeyError, TypeError):
        _card_now = None
    if _card_now is not None:
        _sirot = []
        for _qf in glob.glob(os.path.join("cards", "queue", "*.json")):
            try:
                _sid = int(os.path.splitext(os.path.basename(_qf))[0].split("_")[-1])
            except ValueError:
                continue
            # НЕ ТОЛЬКО «УШЛА С КАРТОЧЕК СОВСЕМ», НО И «СМЕНИЛА ВИД
            # КАРТОЧКИ» (10.12.2026, П-0793, улов usuario-49): если сцену
            # переставили на ДРУГОЙ вид мимо card_put.py (напр. правка
            # scenes.json напрямую), старое задание в очереди иначе
            # пережило бы чистку и нарисовалось поверх нового вида.
            _tek_src = _card_now.get(_sid)
            _osirotela = _tek_src is None
            if not _osirotela:
                try:
                    _job = json.load(open(_qf, encoding="utf-8"))
                except (OSError, ValueError):
                    _job = {}
                _ozhid_view = _job.get("card_view")
                _osirotela = bool(_ozhid_view) and _tek_src != "card:%s" % _ozhid_view
            if not _osirotela:
                continue
            _sirot.append(_sid)
            os.remove(_qf)
            for _pat in (os.path.join("cards", "scene_%03d.*" % _sid),
                         os.path.join("cards", "scene_%03d.sfx.json" % _sid),
                         os.path.join("cards", "replaced", "scene_%03d.*" % _sid)):
                for _f in glob.glob(_pat):
                    try:
                        os.remove(_f)
                    except OSError:
                        pass
        if _sirot:
            _sd_path = os.path.join("cards", ".sdelano.json")
            if os.path.isfile(_sd_path):
                try:
                    _sd = json.load(open(_sd_path, encoding="utf-8"))
                    _changed = False
                    for _sid in _sirot:
                        if str(_sid) in _sd:
                            del _sd[str(_sid)]
                            _changed = True
                    if _changed:
                        json.dump(_sd, open(_sd_path, "w", encoding="utf-8"),
                                   ensure_ascii=False, indent=1)
                except (OSError, ValueError):
                    pass
            print("  осиротевшие задания карточек убраны (сцена сменила "
                  "источник): %s" % ", ".join(str(x) for x in sorted(_sirot)))

    jobs_files = sorted(glob.glob(os.path.join("cards", "queue", "*.json")))
    if not jobs_files:
        sys.exit("в cards/queue/ нет заданий — сначала card_put.py")
    jobs = [json.load(open(f, encoding="utf-8")) for f in jobs_files]
    print(f"заданий: {len(jobs)} — " + ", ".join(f"сцена {j['scene']} ({j['view']})" for j in jobs))
    # ОТПЕЧАТКИ СНИМАЕМ ЗДЕСЬ — ДО ПЕРВОЙ ПОЧИНКИ ЗАДАНИЯ (16.11, пункт 199).
    _отп = _otpechatki_zadaniy(jobs)
    # ОБЯЗАТЕЛЬНЫЙ КОМПЛЕКТ И ЧИТАЕМОСТЬ СВЕРЯЮТСЯ ПО ВСЕМУ РОЛИКУ, А НЕ ПО
    # ТОМУ, ЧТО ПОЙДЁТ В ПРОГОН: отбор изменённых стоит НИЖЕ этих двух гейтов
    # сознательно, иначе на втором прогоне из трёх карточек состав ролика
    # выглядел бы недобранным и гейт отбивал бы правку.
    _polnota_pered_otpravkoy(jobs, a.scenes)
    _chitaemost_do_otpravki(jobs, a.scenes)
    # РЕЖИМ «ТОЛЬКО РАЗЛОЖИТЬ» (08.11): облако уже посчитало, клипы лежат в
    # `cards/_down` — ходить туда снова незачем. Нужен, когда раскладка
    # отбила клипы по длительности и мы починили задания.
    if getattr(a, "place_only", False):
        _tmp = os.path.join("cards", "_down")
        if not os.path.isdir(_tmp) or not os.listdir(_tmp):
            sys.exit("нечего раскладывать: папка cards/_down пуста")
        print("режим «только разложить»: беру %d файлов из %s, в облако не иду"
              % (len(os.listdir(_tmp)), _tmp))
        # СНАЧАЛА РАСПЛЮЩИВАЕМ: `gh run download` кладёт каждую часть
        # матрицы в свою папку (`cards-1`, `cards-5`…), а раскладка ищет
        # плоские `scene_NNN.mp4`. Без этого шага режим честно отвечал
        # «клипа нет в артефакте» на полной папке (поймано сразу же).
        for _root, _dirs, _files in os.walk(_tmp):
            if os.path.abspath(_root) == os.path.abspath(_tmp):
                continue
            for _f in _files:
                _dst = os.path.join(_tmp, _f)
                if not os.path.exists(_dst):
                    shutil.move(os.path.join(_root, _f), _dst)
        _ok = разложить(jobs, a, _tmp)
        print("готово: %d из %d карточек разложены по сценам" % (_ok, len(jobs)))
        # ОТПЕЧАТКИ ПИШЕМ И ЗДЕСЬ (16.11, пункт 199): раскладка из кэша — это
        # тот же нарисованный клип, и следующий прогон не должен рисовать его
        # второй раз. А вот ПАДАТЬ при недостаче здесь нельзя: `--разложить`
        # и есть обход для случая 204 («добирать раскладку из кэша»), и отказ
        # закрыл бы сам путь починки. Поэтому — список недостающих словами.
        _zapisat_sdelano(jobs, a, _отп)
        _нет = [(int(j.get("scene") or 0), j.get("view", "?")) for j in jobs
                if not _klip_na_meste(a, int(j.get("scene") or 0))]
        if _нет:
            print("!! КЛИПА ТАК И НЕТ У %d КАРТОЧЕК: %s"
                  % (len(_нет), ", ".join("сцена %d (%s)" % x for x in _нет[:12])),
                  file=sys.stderr)
            print("   Эти сцены возьмёт следующий прогон сам — отпечаток по "
                  "ним не записан.", file=sys.stderr)
        return 0 if _ok else 1


    # В ПРОГОН ИДУТ ТОЛЬКО ИЗМЕНЁННЫЕ ЗАДАНИЯ (16.11, пункт 199 очереди).
    # Отбор стоит ЗДЕСЬ, до выбора цели и клонирования репозитория: когда
    # менять нечего, мы не трогаем ни трубу, ни облако вовсе. И до проверки
    # фото — чтобы пропавший кадр УЖЕ НАРИСОВАННОЙ карточки не отбивал
    # прогон, в котором эта сцена не участвует (его же кадр уносит штатная
    # чистка `убрать_исходники`).
    if a.zanovo:
        print("ключ --заново: гоню ВЕСЬ комплект (%d), отпечатки не смотрю"
              % len(jobs))
    else:
        _все_задания = list(jobs)
        jobs, _готовы, _почему = _tolko_izmenennye(jobs, a, _отп)
        if _готовы:
            print("уже нарисовано и не менялось: %d сцен (%s%s) — в прогон не "
                  "беру" % (len(_готовы),
                            ", ".join(str(x) for x in _готовы[:14]),
                            "…" if len(_готовы) > 14 else ""))
            # ГОТОВОЕ ЗАКРЕПЛЯЕМ ОТПЕЧАТКОМ СРАЗУ (16.11). Сцены, принятые
            # разовым переносом «по времени файла», иначе так и висели бы на
            # mtime — а его сдвигает любая чистка, переезд папки забора и
            # копирование проекта. Отпечаток от этого не зависит.
            _сет = set(_готовы)
            _zapisat_sdelano([j for j in _все_задания
                              if int(j.get("scene") or -1) in _сет], a, _отп)
        if not jobs:
            print("ИЗМЕНЁННЫХ ЗАДАНИЙ НЕТ, ПРОГОН НЕ НУЖЕН: все %d карточек "
                  "ролика нарисованы по текущим заданиям и лежат в %s/."
                  % (len(_готовы), a.images))
            print("  Это не отказ: правку, которой нет, рисовать нечем. "
                  "Нужно перерисовать всё заново — ключ `--заново`.")
            # УБОРКУ ИСХОДНИКОВ ДЕЛАЕМ И НА ЭТОМ ПУТИ (16.11). Раньше она
            # шла побочным делом раскладки, а раскладки здесь нет. Если в
            # `images/` рядом с клипом остался `scene_NNN.jpg`, сборщик
            # возьмёт по алфавиту ФОТО вместо нарисованной карточки
            # (разбор 09.11) — и пропуск прогона обернулся бы потерей
            # карточки в ролике, то есть ценой куда дороже сэкономленной.
            try:
                _d = json.load(open(a.scenes, encoding="utf-8"))
                убрать_исходники(a, _d["scenes"] if isinstance(_d, dict) else _d)
            except (OSError, ValueError, KeyError, TypeError) as _e:
                print("  исходники не убирал (%s)" % _e, file=sys.stderr)
            return 0
        print("В ПРОГОН ИДУТ ТОЛЬКО ИЗМЕНЁННЫЕ: %d из %d — %s"
              % (len(jobs), len(jobs) + len(_готовы),
                 ", ".join("сцена %s (%s, %s)"
                           % (j.get("scene"), j.get("view", "?"),
                              _почему.get(int(j.get("scene") or 0), "?"))
                           for j in jobs[:14])))

    # ФОТО КАРТОЧКИ ПРОВЕРЯЕМ ДО ОТПРАВКИ (08.11). Два живых случая за день:
    # у вкладки `usuario-45` `--photo dossier/hegset.jpg` уехал в облако, где
    # папки `dossier/` нет вовсе — прогон отчитался `success`, «15 из 17», и
    # НИ СЛОВА про две пропавшие; у ролика «Украина катастрофа» задание
    # ссылалось на `images/scene_019.jpg`, которого уже не было (круг правок
    # заменил кадр видеофайлом), и цитата-сплит Писториуса уехала в ролик с
    # ПУСТОЙ левой половиной — пользователь увидел это на дашборде раньше нас.
    # Класс известный: «успех может значить ничего не сделано».
    # Теперь: нет файла — пробуем вынуть кадр из клипа той же сцены (80%
    # длительности, как у плиток), не вышло — останавливаемся и называем
    # сцены. (Строка «в облако уезжает только то, что лежит в images/»
    # убрана 09.11 как неверная: `_files` ниже кладёт рядом с заданием ЛЮБОЙ
    # упомянутый файл. Из этого заблуждения и выросла подмена фото.)
    _беда = []
    for j in jobs:
        _ph = (j.get("kwargs") or {}).get("photo")
        if not _ph:
            continue
        # ФОТО, НАЗВАННОЕ В ЗАДАНИИ, НИЧЕМ НЕ ПОДМЕНЯЕТСЯ (09.11, улов
        # `usuario-e6`). Условие читало не только файл, но и ПАПКУ: годным
        # считался лишь кадр из `images/`. А карточки персон держат портрет в
        # `cards/photo/` — и ЖИВОЙ файл проваливался ниже, где ветка «кадр уже
        # лежит в images/» молча подменяла его СОБСТВЕННЫМ кадром сцены.
        # У сцены 58 ролика «Орешник» так вместо портрета Кличко уехал жёлтый
        # автобус: маска человека на нём пустая (0,67% кадра против 42,9% у
        # портрета), и вырезка по контуру нарисовалась ПУСТОЙ — ободок и
        # подпись есть, силуэта нет. Классика «успех значит ничего не сделано».
        # Папка роли не играет вовсе: в облако едет ЛЮБОЙ файл, упомянутый в
        # задании (`_files` ниже кладёт его рядом с `jobs.json`, а раннер
        # ищет по имени, `render_cards._local`). Поэтому проверяем сам файл, а
        # копию в `images/` не делаем: именно она потом создавала пару
        # «jpg рядом с mp4», которую вычищает `убрать_исходники`.
        if os.path.isfile(_ph) and not _заглушка(_ph):
            continue
        _sid = int(j.get("scene") or 0)
        _цель = os.path.join("images", "scene_%03d.jpg" % _sid)
        _клип = os.path.join("images", "scene_%03d.mp4" % _sid)
        # СНАЧАЛА — СВОЯ КОПИЯ В `cards/photo/` (09.11, улов `usuario-2c`).
        # С этого дня все четыре инструмента рисованных кадров забирают снимок
        # себе под именем `card_NNN.<ext>` (`cards_queue.keep_all_photos`). Если
        # задание всё-таки показывает на пропавший файл — задание старое или
        # кто-то правил его руками, — копия лежит на месте и это ТОТ САМЫЙ
        # снимок, а не кадр сцены и не прежний рендер. Берём её ПЕРВОЙ,
        # раньше всех догадок ниже.
        _своя = sorted(glob.glob(os.path.join("cards", "photo",
                                              "card_%03d.*" % _sid)))
        _своя = [x for x in _своя if os.path.isfile(x) and not _заглушка(x)]
        if _своя:
            j["kwargs"]["photo"] = _своя[0]
            print("  сцена %d: фото %s не нашлось, беру свою копию %s"
                  % (_sid, _ph, _своя[0]))
            continue
        # СНАЧАЛА СМОТРИМ В `cards/replaced/` (08.11, уточнение `usuario-45`).
        # Ставя карточку, `card_put` убирает ПРЕЖНИЙ кадр сцены именно туда —
        # это и есть исходный портрет. А `images/scene_NNN.mp4` на перевыпуске
        # уже САМА отрисованная карточка: вынь из неё кадр, и карточка съест
        # сама себя (у сцены 19 это была бы пустая половина внутри пустой).
        # КАДР УЖЕ ЛЕЖИТ ПО ЦЕЛЕВОМУ ПУТИ — ЭТО НОРМА, А НЕ ОТКАЗ (08.11,
        # улов `usuario-cd`, вторая ветка того же места). Условие копирования
        # читалось как «фото есть И цели ещё нет»; а цель есть почти всегда,
        # когда уникализация положила кадр донора прямо на сцену. Ветка
        # копирования пропускалась, дальше шёл поиск клипа, клипа нет —
        # и прогон отбивался «у карточек нет фото» при живом годном кадре.
        if os.path.isfile(_цель) and not _заглушка(_цель):
            j["kwargs"]["photo"] = _цель
            if os.path.abspath(_ph) != os.path.abspath(_цель):
                print("  сцена %d: беру кадр, который уже лежит в images/ (%s)"
                      % (_sid, os.path.basename(_цель)))
            continue
        _прежний = os.path.join("cards", "replaced", "scene_%03d.jpg" % _sid)
        if os.path.isfile(_прежний):
            try:
                shutil.copy2(_прежний, _цель)
                j["kwargs"]["photo"] = _цель
                print("  сцена %d: фото взято из cards/replaced — это исходный "
                      "кадр сцены, убранный при постановке карточки" % _sid)
                continue
            except OSError:
                pass
        # КЛИП РИСОВАННОЙ СЦЕНЫ — ЭТО САМА КАРТОЧКА, А НЕ ФОТОГРАФИЯ
        # (08.11, второй заход; предупреждала вкладка, он увидел на 09 и 04).
        # Если у сцены источник `card:*`, то `images/scene_NNN.mp4` — это
        # ПРЕДЫДУЩИЙ рендер этой же карточки. Вынуть из него кадр и подать
        # обратно — получить сплит с удвоенной цитатой и плёнку внутри
        # плёнки. Такой клип не трогаем вовсе.
        _рисованная = False
        try:
            _сц = json.load(open(a.scenes, encoding="utf-8"))
            _сц = _сц.get("scenes", _сц) if isinstance(_сц, dict) else _сц
            for _s in _сц:
                if int(_s.get("id", -1)) == _sid:
                    _рисованная = str(_s.get("source") or "").startswith("card:")
                    break
        except Exception:
            pass
        if _рисованная and os.path.isfile(_клип):
            _беда.append((_sid, "%s — клип этой сцены это УЖЕ нарисованная "
                                "карточка, из него кадр брать нельзя" % _ph))
            continue
        if os.path.isfile(_клип):
            try:
                _d = _sp.run(["ffprobe", "-v", "error", "-show_entries",
                              "format=duration", "-of", "csv=p=0", _клип],
                             capture_output=True, text=True, timeout=20)
                _dur = float((_d.stdout or "").strip() or 0)
                _ss = "%.2f" % (min(_dur - 0.5, max(1.0, _dur * 0.8)) if _dur > 1.5 else 1.0)
                _sp.run(["ffmpeg", "-y", "-v", "error", "-ss", _ss, "-i", _клип,
                         "-frames:v", "1", _цель], capture_output=True, timeout=60)
            except Exception as _e:
                print("  сцена %d: кадр из клипа не вынулся (%s)" % (_sid, _e))
            if os.path.isfile(_цель):
                j["kwargs"]["photo"] = _цель
                print("  сцена %d: фото %s не было, вынул кадр из клипа сцены"
                      % (_sid, _ph))
                continue
        _беда.append((_sid, _ph))
    if _беда:
        sys.exit("!! У КАРТОЧЕК НЕТ ФОТО, ПРОГОН НЕ ЗАПУСКАЮ:\n" +
                 "\n".join("   сцена %d → %s" % x for x in _беда) +
                 "\n   Положи файл в `cards/photo/` этого проекта и повтори "
                 "(в `images/` посторонние файлы не живут — их сносит чистка "
                 "папки забора, на этом 09.11 сгорели сцены 70 и 100 ролика "
                 "`planeta-ukraina-forma-1011`).\n   Иначе карточка уедет в "
                 "ролик пустой, а прогон отчитается успехом.")

    # ПРЕДПОЛЁТНАЯ ПО ВСЕМ ФАЙЛАМ ЗАДАНИЯ, А НЕ ПО ОДНОМУ `photo` (09.11,
    # вечер, улов вкладки ДИПЛОМАТИЯ СИЛЫ). Проверка выше смотрит только
    # одиночный кадр; а виды с НЕСКОЛЬКИМИ кадрами (стена улик `--shot`,
    # лента плёнки `--images`) клали в задание сырой путь `kadry/d029.jpg`.
    # `_files` такой путь молча пропускал (условие `os.path.exists`), файл
    # рядом с заданием не ложился — и на раннере вид падал
    # `FileNotFoundError: cards_render/d029.jpg`, унося ВЕСЬ шард вместе с
    # чужими готовыми карточками: прогон `failure` при 14 готовых из 17.
    # Теперь пропажа — отказ ЗДЕСЬ, до пуша, с номерами сцен.
    # КОМБИНИРОВАННАЯ СТРОКА «путь=подпись»/«подпись=путь» (13.12.2026,
    # живой случай chain_cards сцены 67 — две белые рамки без фото, его
    # прямое слово «что это за хрень»). `--kadr`/`--item` у нескольких
    # видов (chain_cards, tezisy_kartinka, dok_mosaic) кладут путь и
    # подпись ОДНОЙ строкой через «=»: «cards/photo/card_067_1.jpg=Транзит
    # зерна через Беларусь» либо «текст=путь.jpg» (порядок разный у разных
    # видов). Старая проверка смотрела конец ВСЕЙ строки на расширение —
    # для такой строки конец это подпись, не путь, проверка молча
    # пропускала её мимо и `_files()` ниже НИКОГДА не бралa файл в посылку:
    # на раннере `_page_card(photo=<вся строка целиком>)` не находил файл
    # по такому пути и тихо рисовал пустую рамку с одной подписью — успех
    # без результата, прогон отчитывался «готово».
    def _kadr_put(s):
        for часть in str(s).split("="):
            if часть.lower().endswith((".jpg", ".jpeg", ".png", ".webp", ".mp4", ".mov")):
                return часть
        return None
    _пропажи, _имена = [], {}
    def _сверить(obj, sid):
        if isinstance(obj, str):
            _путь = obj if obj.lower().endswith(
                (".jpg", ".jpeg", ".png", ".webp", ".mp4", ".mov")) else _kadr_put(obj)
            if _путь is not None:
                obj = _путь
                if not os.path.exists(obj):
                    _пропажи.append((sid, obj))
                else:
                    # на раннере каталог отбрасывается: два РАЗНЫХ файла с
                    # одним именем затрут друг друга в одной папке
                    _им = os.path.basename(obj)
                    _был = _имена.get(_им)
                    if _был and os.path.abspath(_был) != os.path.abspath(obj):
                        _пропажи.append((sid, "%s и %s — ОДНО имя файла на "
                                              "двоих, на раннере останется "
                                              "один" % (_был, obj)))
                    _имена[_им] = obj
        elif isinstance(obj, dict):
            for v in obj.values():
                _сверить(v, sid)
        elif isinstance(obj, (list, tuple)):
            for v in obj:
                _сверить(v, sid)
    for j in jobs:
        _сверить(j, j.get("scene"))
    if _пропажи:
        sys.exit("!! ЗАДАНИЯ ССЫЛАЮТСЯ НА ФАЙЛЫ, КОТОРЫХ ОБЛАКО НЕ УВИДИТ, "
                 "ПРОГОН НЕ ЗАПУСКАЮ:\n" +
                 "\n".join("   сцена %s → %s" % x for x in _пропажи) +
                 "\n   Положи кадры в `cards/photo/` и переставь карточку тем "
                 "же инструментом — он копирует себе ВСЕ кадры задания, не "
                 "только одиночный --photo.\n   Иначе на раннере упадёт не "
                 "одна карточка, а весь её шард.")

    # ЦЕЛЬ ОТ `va.sh` УВАЖАЕМ (23.10). Раньше скрипт смотрел только --target и
    # сам выбирал свободную, поэтому `va.sh andiv-pub cards_cloud.py` уезжал
    # на совсем другую цель — и это ничем не печаталось.
    # ЦЕЛЬ ОТ `va.sh` УВАЖАЕМ БЕЗУСЛОВНО (06.11, БЛОКЕР вкладки `usuario-80`).
    # Пятой трубы не было в `TARGETS`, поэтому `VIDEORYAD_ACCOUNT=pyat`
    # обнулялся, и скрипт ВЫБИРАЛ ЦЕЛЬ САМ: объявил «цель: cptand-pub» и
    # пошёл пушить в ЧУЖОЙ репозиторий, где работала соседняя вкладка.
    # Спасла осечка пуша, а не защита. Любая новая труба обязана попадать и
    # в `TARGETS`, и в `REPO`, и в `DIRS` одновременно.
    env_t = os.environ.get("VIDEORYAD_ACCOUNT")
    if env_t and env_t not in TARGETS:
        sys.exit("цель «%s» из VIDEORYAD_ACCOUNT скрипту не известна. "
                 "Впиши её в TARGETS/REPO/DIRS — иначе карточки уедут на "
                 "ЧУЖУЮ трубу. Известные: %s" % (env_t, ", ".join(TARGETS)))
    env_t = env_t if env_t in TARGETS else None
    # ЦЕЛЬ НЕ УГАДЫВАЕТСЯ — БЕЗ `va.sh` ПРОСТО ОТКАЗ (09.11, улов `usuario-e6`).
    # Живой случай: агент рисовал карточки своего ролика, запустил скрипт
    # напрямую, и автовыбор увёл прогон на `cptand-pub` — трубу СОСЕДНЕЙ
    # вкладки, которая вела донора той же темы. Прогон прошёл, но до порчи
    # чужой очереди оставался один шаг. Автовыбор здесь вообще не нужен:
    # вкладка свою трубу знает, а узнать ЧУЖУЮ занятость он не может — он
    # смотрит только `busy()` на момент запуска.
    if not a.target and not env_t:
        sys.exit("цель не задана, а угадывать её я не буду — рядом работают "
                 "другие вкладки.\n"
                 "  Зови через обёртку: bash %s <цель> python3 %s <scenes.json>\n"
                 "  Публичные цели: %s (их же имена понимает --target)."
                 % (os.path.relpath(VA, SKILL), os.path.basename(__file__),
                    ", ".join(AUTO_TARGETS)))
    if a.target:
        print(f"цель задана ключом --target: {a.target}")
    elif env_t:
        print(f"цель от va.sh (VIDEORYAD_ACCOUNT): {env_t}")
    # ИМЯ СВОЕГО ПРОЕКТА — ДО ВЫБОРА ЦЕЛИ, НЕ ПОСЛЕ (15.12.2026, П.78).
    # `zamok_zanyat()` нужно отличить «труба держится под мой же проект» от
    # «труба держится под чужой» ДО того, как цель уже выбрана — иначе
    # выбор по-прежнему мог молча сесть на чужую трубу, а предупреждение
    # приходило только постфактум (так и был пойман живой случай 14.12).
    _свой = os.path.basename(os.path.abspath(os.path.dirname(a.scenes) or "."))
    target = free_target(a.target or env_t, strict=bool(a.target or env_t),
                          свой=_свой)
    # ВЫБРАННАЯ ЦЕЛЬ ПЕЧАТАЕТСЯ ДО ПЕРВОГО ДЕЙСТВИЯ (09.11): прежняя строка
    # «цель: …» стояла ПОСЛЕ клонирования, и в логе уход на чужую трубу был
    # виден уже вместе с её именем в клоне — то есть поздно.
    print("ЦЕЛЬ ЭТОГО ПРОГОНА: %s (%s)" % (target, REPO[target]))
    repo_dir = ensure_clone(target)
    if repo_dir is None:
        sys.exit("ОШИБКА: локальную копию %s создать не удалось — проверь "
                 "доступ аккаунта к репозиторию." % REPO[target])
    dst = os.path.join(repo_dir, "cards_render")
    os.makedirs(os.path.join(dst, "fonts"), exist_ok=True)
    print(f"цель: {target} ({REPO[target]})")

    # ИМЯ ПРОЕКТА ЕДЕТ ВМЕСТЕ С ЗАДАНИЕМ (14.11, авария `usuario-1f`).
    # Две вкладки одной темы (донор и клон) встали на ОДНУ цель, и забор
    # принёс в ролик 5 МИНУТ карточки ПЛАНЕТЫ — карту со стальной гаммой и
    # подписью чужого канала в углу. Молча: раскладка отчиталась «5 из 63
    # разложены». Артефакт берётся ПО ПРОГОНУ и ничего не знает о том, чей
    # это ролик. Поэтому кладём метку рядом с заданиями и сверяем её при
    # раскладке: чужой артефакт дальше метки не пройдёт.
    _proekt = os.path.basename(os.path.dirname(os.path.abspath(a.scenes))) or "?"
    try:
        with open(os.path.join(dst, "PROEKT.txt"), "w", encoding="utf-8") as _f:
            _f.write(_proekt + "\n")
    except OSError:
        pass

    for f in CODE:
        shutil.copy2(os.path.join(HERE, f), dst)
    # ПАЛИТРА КАНАЛОВ ЕДЕТ ИЗ `template/` (09.11): цвета каналов лежат одной
    # таблицей в `template/palitra.py`, и `style_cards` берёт фон, акцент и
    # цвета данных оттуда. Без этого файла раннер падает на импорте — так и
    # задумано: лучше упавший джоб, чем карточки в цвете ЧУЖОГО канала.
    shutil.copy2(os.path.join(SKILL, "template", "palitra.py"), dst)
    # БЕЛЫЙ ЗАЛ (11.11) ЕДЕТ ОТТУДА ЖЕ. Движок сцены и сама сцена лежат в
    # `template/` (боевой код, раскатывается по трубам), а не в `fullcycle/`,
    # поэтому в список CODE они не попадают — копируем явно, как палитру.
    # Прототипа `skills/belyy-zal` на раннере нет и быть не должно.
    # ВОСЕМЬ ПРИЁМОВ ЗАЛА ЖИВУТ В ОДНОМ `zal_scenes2.py` — новый вид сюда
    # дописывать не надо, он уезжает той же строкой. Отдельный файл завести
    # можно, но тогда ОБЯЗАТЕЛЬНО вписать его сюда: без строки он молча не
    # доедет, а прогон отчитается успехом (класс 24.10).
    # `zal_fable3.py` — четыре приёма, утверждённые 13.11 (пункты 70-73).
    for _зал in ("zal_core.py", "zal_scene.py", "zal_scenes2.py",
                 "zal_fable3.py"):
        shutil.copy2(os.path.join(SKILL, "template", _зал), dst)
    # РОЛЕВЫЕ ИКОНКИ (18.11, принято из прототипа P7) — тоже из `template/`:
    # `sceny_kodom.py` импортирует их безусловно (`import role_icons as ри`),
    # без файла раннер упадёт на импорте ЛЮБОЙ из четырёх длинных сцен, даже
    # если иконка не заказана ни в одной из них.
    shutil.copy2(os.path.join(SKILL, "template", "role_icons.py"), dst)
    # ПРОВЕРКА БЕЗОПАСНОЙ ЗОНЫ ЕДЕТ ТУДА ЖЕ (13.11, пункт 0-В): считает её
    # РАННЕР, а не его машина — OCR сорока карточек это полторы минуты счёта,
    # которых на его компьютере быть не должно. Прогон она не валит: печатает
    # находки в лог и кладёт разбор в артефакт.
    shutil.copy2(os.path.join(SKILL, "template", "safe_area.py"), dst)
    # КАРТА-БРИФИНГ УКРАИНА/ЧЁРНОЕ МОРЕ (24.11.2026, его слово «раскатай на
    # все трубы, завтра применим») — тоже из `template/`, та же причина, что
    # у зала: движок живёт рядом с палитрой, в `fullcycle/` не входит.
    # Тяжёлая часть (рельеф 89 МБ) сюда НЕ едет — только запечённая ОДИН РАЗ
    # подложка (160 КБ, `karta_brifing_data/`) и чистый PIL-рендер поверх неё.
    for f in ("karta_brifing_news.py", "karta_brifing_atoms.py", "place_lookup.py"):
        shutil.copy2(os.path.join(SKILL, "template", f), dst)
    os.makedirs(os.path.join(dst, "karta_brifing_data"), exist_ok=True)
    for f in ("base_map.jpg", "meta.json"):
        shutil.copy2(os.path.join(SKILL, "template", "karta_brifing_data", f),
                     os.path.join(dst, "karta_brifing_data", f))
    os.makedirs(os.path.join(dst, "data"), exist_ok=True)
    shutil.copy2(os.path.join(SKILL, "template", "data", "places_ua_theater.json"),
                 os.path.join(dst, "data", "places_ua_theater.json"))
    # D9/D13 ИЗ KINO-DOK (24.11.2026) — тоже из `template/`. Шрифт свой не
    # тащим: оба приёма используют только "head" (Oswald жирный), а он уже
    # едет общей раздачей шрифтов (FONTS) под именем Oswald-Bold.ttf.
    shutil.copy2(os.path.join(SKILL, "template", "kino_dok_text.py"), dst)
    # D3/D6 ИЗ KINO-DOK (24.11.2026, его слово «желательные, не
    # обязательные») — тоже из `template/`, та же причина и тот же шрифт
    # (Oswald-Bold, уже едет общей раздачей). Мозаике дополнительно нужен
    # ffmpeg на раннере — он там уже стоит (build_clips_1080 им же пользуется).
    for f in ("kino_dok_wall.py", "kino_dok_mosaic.py"):
        shutil.copy2(os.path.join(SKILL, "template", f), dst)
    # D1/D16 ИЗ KINO-DOK (03.12.2026, его вопрос — «привести в
    # работоспособный механизм» весь список кандидатов) — тоже из
    # `template/`, тот же шрифт (Oswald), ничего нового не требуют.
    for f in ("kino_dok_tv.py", "kino_dok_timeline.py"):
        shutil.copy2(os.path.join(SKILL, "template", f), dst)
    # ДВАДЦАТЬ КАРТОЧЕК ИЗ «ШАМАНОВ» (12.12.2026, его прямой отбор на
    # дашборде библиотеки эффектов) — тоже из `template/`, та же причина,
    # что у зала/карты-брифинга: движок рядом с палитрой, в `fullcycle/`
    # не входит. Шрифт свой — PTSerif, едет отдельной строкой в FONTS ниже.
    for f in ("shamany_cards.py", "shamany_core.py", "shamany_vfx.py",
              "shamany_fx.py"):
        shutil.copy2(os.path.join(SKILL, "template", f), dst)
    # ШРИФТ С ПРАВАМИ `r-xr-xr-x` РОНЯЛ ВЕСЬ ЗАБОР (12.11, улов `usuario-bc`:
    # облачный прогон прошёл, 37 карточек отрисованы, а забрать их было
    # нечем — `copy2` падал PermissionError на `ArialBlack.ttf` в клоне).
    # Права возвращаются при каждом обновлении клона, поэтому снимать их
    # руками — не лечение. Копируем ТОЛЬКО когда файл отличается, и снимаем
    # защиту перед записью; не вышло — идём дальше со старым шрифтом, он
    # там тот же самый.
    for f in FONTS:
        src = os.path.join(SKILL, "template", "fonts", f)
        if not os.path.exists(src):
            continue
        цель = os.path.join(dst, "fonts", f)
        try:
            if (os.path.exists(цель)
                    and os.path.getsize(цель) == os.path.getsize(src)):
                continue
            if os.path.exists(цель):
                os.chmod(цель, 0o644)
            shutil.copy2(src, цель)
        except OSError as e:
            print("   шрифт %s оставлен прежним (%s)" % (f, e))
    # ПАПКА `geo` (13 МБ) ЕДЕТ ТОЛЬКО ПОД КАРТЫ (2026-10-26). `datamap` берёт
    # контуры стран, города и рельеф из файлов рядом с собой; без них вид
    # падает уже на раннере. Отправлять их на каждом ролике незачем —
    # смотрим, есть ли в задании хоть одна карта.
    # ГЕО НУЖНА НЕ ТОЛЬКО `datamap` (26.10, улов `usuario-e8`): `charts.cartogram`
    # тоже читает контуры — `regions.geojson` при `level="region"` и
    # `countries.geojson` при `level="country"`. Условие было написано по имени
    # модуля, и две картограммы в прогоне `40356156226` вернулись пустыми
    # («клипа нет в артефакте»), пока остальные четыре вида рисовались штатно.
    # ТРЕТИЙ РАЗ НА ОДНИ ГРАБЛИ (02.11, улов `usuario-04`): список имён
    # устаревает с КАЖДЫМ новым видом, читающим контуры. 26.10 забыли
    # `charts.cartogram` — две картограммы вернулись пустыми; 02.11 забыли
    # новый `charts.map_dist` — прогон упал целиком с `FileNotFoundError:
    # .../cards_render/geo/countries.geojson`, и из-за одной сцены сборщик не
    # уложил НИ ОДНОГО кадра («файлов кадров уложено: 0»), хотя четыре
    # остальные карточки отрисовались. Поэтому к перечню добавлен ловец по
    # смыслу имени: всё, где есть `map`, считается картой. Лишние 13 МБ на
    # ролик дешевле упавшего прогона; новый вид с «map» в имени поедет сам.
    def _needs_geo(j):
        v = str(j.get("view", "")).lower()
        # «karta_koltso» (O21 «Ольги», 27.11.2026) дописан явно: слово
        # «карта» в его имени транслитерировано как «karta», не «map» —
        # ловец по подстроке «map» его не берёт, а без папки `geo` вид
        # падает `FileNotFoundError` тем же классом, что 02.11 (см. выше).
        # ЖИВОЙ БРАК В ТОТ ЖЕ ДЕНЬ: `j["view"]` здесь — КОРОТКОЕ имя из
        # очереди («karta_koltso»), а не «olga_cards.karta_koltso» из
        # `render_cards.ALIAS` — проверка на полное имя никогда не
        # срабатывала, карта уехала в облако БЕЗ контуров и легла пустым
        # прямоугольником (гейт читаемости предупреждал «пусто» с самого
        # первого прогона, это было не ложное срабатывание). Сверяем оба
        # написания — короткое и резолвленное — чтобы больше не зависеть
        # от того, в какой момент конвейера читается это имя.
        # «karta_region_krupno»/«zona_svechenie» (D17/D18, 12.12.2026, улов
        # трёх независимых вкладок за один день) — ТА ЖЕ МИНА, что
        # `karta_koltso` выше: обе зовут `_geo()`/`_map_base()` внутри
        # `olga_cards.py`, а в имени нет ни «map», ни «карта»-как-«karta»
        # у `zona_svechenie` вовсе. Без папки `geo` основа карты рисуется
        # вообще без суши (плоский океан) — читается как «почти пустая
        # карта», да ещё с подписью-заглушкой по умолчанию поверх (это
        # отдельно, не чинится здесь).
        return (v.startswith("datamap.") or v in ("oskolki.oskolki", "pritsel.pritsel",
                                                  "charts.cartogram",
                                                  "charts.map_dist",
                                                  "olga_cards.karta_koltso",
                                                  "karta_koltso",
                                                  "olga_cards.karta_region_krupno",
                                                  "karta_region_krupno",
                                                  "olga_cards.zona_svechenie",
                                                  "zona_svechenie")
                or "map" in v.rsplit(".", 1)[-1])

    if any(_needs_geo(j) for j in jobs):
        geo_src = os.path.join(HERE, "geo")
        geo_dst = os.path.join(dst, "geo")
        if os.path.isdir(geo_src):
            os.makedirs(geo_dst, exist_ok=True)
            n = 0
            for f in sorted(os.listdir(geo_src)):
                src = os.path.join(geo_src, f)
                if os.path.isfile(src):
                    shutil.copy2(src, os.path.join(geo_dst, f)); n += 1
            print(f"карты: папка geo уложена ({n} файлов)")
        else:
            print("ВНИМАНИЕ: в задании есть карта, а папки geo нет — "
                  "вид упадёт на раннере", file=sys.stderr)

    # ПОЛКА РЕКВИЗИТА (15.12.2026, находка по его вопросу «почему N106/N107/
    # N108 не работали»): `kollazh.py`/`pritsel.py` зовут `--rekvizit
    # tank|jet|ship|missile|howitzer|soldiers` (сами, по словам текста сцены,
    # без ключа — значит само решение даже не в руках вкладки) и грузят PNG
    # из `fullcycle/rekvizit/`, но эта папка никогда не ехала в облако — туда
    # копировался только код (CODE выше) и geo/. На военных темах (сегодняшние
    # ДС/5-МИНУТ — почти всегда они) слово-триггер почти наверняка есть в
    # тексте, и раннер падал `FileNotFoundError` на самом предмете. Та же мина,
    # что у geo/ двумя строками выше — просто про другой вид.
    def _needs_rekvizit(j):
        v = str(j.get("view", "")).lower()
        return "kollazh" in v or "pritsel" in v

    if any(_needs_rekvizit(j) for j in jobs):
        rek_src = os.path.join(HERE, "rekvizit")
        rek_dst = os.path.join(dst, "rekvizit")
        if os.path.isdir(rek_src):
            os.makedirs(rek_dst, exist_ok=True)
            n = 0
            for f in sorted(os.listdir(rek_src)):
                src = os.path.join(rek_src, f)
                if os.path.isfile(src):
                    shutil.copy2(src, os.path.join(rek_dst, f)); n += 1
            print(f"реквизит: полка rekvizit уложена ({n} файлов)")
        else:
            print("ВНИМАНИЕ: в задании есть kollazh/pritsel, а папки "
                  "rekvizit нет — предмет упадёт на раннере", file=sys.stderr)

    # ДЛИТЕЛЬНОСТЬ У CLI-ВИДОВ ЛЕЖИТ В ДВУХ МЕСТАХ — СВЕРЯЕМ ПЕРЕД ОТПРАВКОЙ
    # (08.11, улов вкладки `usuario-47`). У `mode: cli` рисует отдельный
    # скрипт, и он читает `cfg["seconds"]`, а `dur` в корне задания не
    # смотрит вообще. Стоит пересобрать тайминг или поправить `dur` руками —
    # и поля расходятся: сцена 48 была 14,0 с, а клип нарисовался на 9,2 с
    # по старому `cfg`. Дальше раскладка честно отбивает клип «длительность
    # разошлась» и пишет «готово: 16 из 18», а сцены остаются пустыми.
    # Чиним молча и говорим об этом: правда в `dur`, он берётся из сцены.
    _рассинхрон = []
    for _j in jobs:
        if (_j.get("mode") == "cli") and isinstance(_j.get("cfg"), dict):
            _was = float(_j["cfg"].get("seconds") or 0)
            _dur = float(_j.get("dur") or 0)
            if _dur and abs(_was - _dur) > 0.05:
                _j["cfg"]["seconds"] = round(_dur, 2)
                _рассинхрон.append("%s: %.1f→%.1f с"
                                   % (_j.get("scene"), _was, _dur))
    if _рассинхрон:
        print("длительность в cfg не совпадала с длительностью сцены, "
              "исправлено (%d): %s" % (len(_рассинхрон), ", ".join(_рассинхрон)))


    # карточки второго скилла (глава / факт / досье) едут своей папкой
    if any((j.get("mode") == "cli") for j in jobs):
        stv_src = os.path.join(SKILL, "..", "script-to-video", "template")
        stv_dst = os.path.join(dst, "stv")
        os.makedirs(os.path.join(stv_dst, "fonts"), exist_ok=True)
        # ДИАГРАММЫ A4/A5 — ТОЖЕ ЭТОЙ ПАПКОЙ (06.11). Он назвал их
        # обязательными, а скрипты лежали во втором скилле и в облако не
        # уезжали: задание ушло бы с `mode: cli` и упало на раннере «нет
        # файла» — то есть молча, одной пустой сценой.
        for f in ("make_chapter_card.py", "make_concept_card.py",
                  "build_profile_card.py", "chart_common.py",
                  "build_chart_bars.py", "build_chart_slider.py"):
            src = os.path.abspath(os.path.join(stv_src, f))
            if os.path.exists(src):
                shutil.copy2(src, stv_dst)
        for f in ("PlayfairDisplay-Italic.ttf", "PlayfairDisplay-Regular.ttf"):
            src = os.path.abspath(os.path.join(stv_src, "fonts", f))
            if os.path.exists(src):
                shutil.copy2(src, os.path.join(stv_dst, "fonts", f))
        # ДЕСЯТЬ ДЛИННЫХ СЦЕН (13.11): задание зовёт `sceny_cli.py` из папки
        # `stv`, значит рисовалка обязана лежать ИМЕННО там. Сам движок зала
        # (`sceny_kodom.py`) едет в `CODE` рядом с заданием.
        _sc = os.path.join(HERE, "sceny_cli.py")
        if os.path.exists(_sc):
            shutil.copy2(_sc, stv_dst)
            print("длинные сцены: sceny_cli.py уложен в stv")
        else:
            print("ВНИМАНИЕ: sceny_cli.py не найден — задания `sceny.*` "
                  "упадут на раннере «нет файла», и МОЛЧА")
        print("карточки второго скилла: код и шрифты уложены")

    hand = os.path.join(HERE, "fonts", "Caveat-Bold.ttf")
    if os.path.exists(hand):
        shutil.copy2(hand, os.path.join(dst, "fonts", "Caveat-Bold.ttf"))
    # ВСЕ файлы, упомянутые в задании, едут рядом с ним. Перебирать имена
    # ключей бессмысленно: фото сидят и в `shots`, и в `cards[].photo`, и в
    # `screen.path`, и в блоках полотна — поэтому обход рекурсивный.
    def _files(obj, found):
        if isinstance(obj, str):
            if obj.lower().endswith((".jpg", ".jpeg", ".png", ".webp", ".mp4", ".mov")) and os.path.exists(obj):
                found.append(obj)
            else:
                _путь = _kadr_put(obj)
                if _путь is not None and os.path.exists(_путь):
                    found.append(_путь)
        elif isinstance(obj, dict):
            for v in obj.values():
                _files(v, found)
        elif isinstance(obj, (list, tuple)):
            for v in obj:
                _files(v, found)
        return found

    assets = []
    for j in jobs:
        _files(j, assets)
    _asset_set = set(dict.fromkeys(assets))   # НЕ `a`: затирает namespace аргументов
    for asset_path in _asset_set:
        shutil.copy2(asset_path, os.path.join(dst, os.path.basename(asset_path)))
    print(f"файлов кадров уложено: {len(_asset_set)}")
    # jobs.json ДОЛЖЕН ССЫЛАТЬСЯ НА ПЛОСКИЕ ИМЕНА, НЕ НА ИСХОДНЫЙ ПУТЬ
    # (17.12.2026, живой случай usuario-47): файлы выше кладутся в `dst`
    # ПЛОСКО (`os.path.basename`), теряя подпапку (`cards/photo/card_006.mp4`
    # → `card_006.mp4`), а `jobs.json` раньше уезжал НЕИЗМЕНЁННЫМ — раннер
    # искал видео по старому пути с подпапкой, не находил и тихо подменял
    # video_okno плейсхолдером с именем файла (не падал, поэтому незаметно).
    # Для `photo` где-то раньше уже стояла ручная починка этого же класса
    # (см. блок `j["kwargs"]["photo"] = ...` выше) — для `video` её не было
    # нигде. Правим ОБЩО: любая строка в задании, которая и есть один из
    # уже скопированных asset_path, переписывается на basename — тогда
    # подправленным окажется и video, и photo, и всё, что найдётся так же
    # в будущем, без очередного ручного частного случая.
    def _flatten_paths(obj):
        if isinstance(obj, str):
            return os.path.basename(obj) if obj in _asset_set else obj
        if isinstance(obj, dict):
            return {k: _flatten_paths(v) for k, v in obj.items()}
        if isinstance(obj, list):
            return [_flatten_paths(v) for v in obj]
        if isinstance(obj, tuple):
            return tuple(_flatten_paths(v) for v in obj)
        return obj
    jobs = [_flatten_paths(j) for j in jobs]
    json.dump(jobs, open(os.path.join(dst, "jobs.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)

    before = va(target, "gh", "run", "list", "-R", REPO[target], "--workflow",
                "cards-render.yml", "-L", "1", "--json", "databaseId",
                "-q", ".[0].databaseId")
    # КОММИТ ОДИН РАЗ, ПУШ — С ПОВТОРАМИ (04.11, улов `usuario-eb`).
    # Было: `add && commit && pull && push` одной цепочкой через `&&`.
    # Публичный GitHub отдал `Internal Server Error` на пуше — и при
    # ПОВТОРНОМ запуске цепочка падала уже на `commit` («nothing to commit»,
    # коммит-то создан первой попыткой) и до `push` не доходила НИКОГДА.
    # Три повтора подряд дали один и тот же обрыв, репозиторий остался
    # «ahead 1», вылечилось ручным `git push`. Поэтому: коммит отдельно и
    # без `check` (нечего коммитить — это норма при повторе), пуш отдельно и
    # трижды.
    # `-f`, НЕ ГОЛЫЙ `add` (17.12.2026, живой случай usuario-47): `.gitignore`
    # держит блок `*.mp4`/`*.mov`/`*.webm`/`*.mkv` (ПРОТИВ рендер-результатов
    # и сырого фетча), и голый `git add cards_render` молча пропускал ЛЮБОЕ
    # видео внутри неё под этот же блок — video_okno/video_card/tv_v_komnate
    # с --video уезжали БЕЗ самого файла, раннер не находил его (хотя
    # cards_cloud.py/render_cards.py путь резолвят верно) и тихо рисовал
    # плейсхолдер с именем файла, прогон при этом «успешный». Фото (.jpg)
    # эта же дыра не ловила — для них в .gitignore исключения нет. `cards_render/`
    # — наша заготовленная мелкая очередь карточек, не рендер-выход и не сырой
    # фетч, ей форс-добавление ничем не грозит.
    va(target, "bash", "-c",
       f'cd {repo_dir} && git add -f cards_render && '
       f'git -c user.email=cptand@gmail.com -c user.name=videoryad commit -q '
       f'-m "карточки ролика: {len(jobs)} шт" || true')
    _pushed = False
    for _try in (1, 2, 3):
        # ПРИЧЁСАТЬ ДЕРЕВО ПЕРЕД ПОДТЯГИВАНИЕМ (08.11, улов `usuario-45`).
        # `git pull --rebase` отказывается работать, когда в клоне остались
        # неотслеженные или изменённые файлы (мусор прошлых прогонов:
        # `cards_out`, чужая чистка очереди). Цепочка обрывалась ДО `push`,
        # а ошибка в глаза бросалась уже от `push` — «non-fast-forward»,
        # и совет «повтори git push» в сообщении не лечил ничего: клон так
        # и оставался позади. `rebase.autoStash` прячет лишнее само и
        # возвращает обратно после перемотки — вручную ничего сташить не надо.
        _r = va(target, "bash", "-c",
                f'cd {repo_dir} && git -c rebase.autoStash=true pull --rebase -q '
                f'&& git push -q && echo OK')
        if "OK" in str(_r):
            _pushed = True
            break
        print(f"  пуш не прошёл (попытка {_try} из 3), повторяю через 10 с")
        time.sleep(10)
    if not _pushed:
        raise SystemExit(
            "!! ПУШ ЗАДАНИЯ НЕ ПРОШЁЛ ТРИЖДЫ. Прогона не будет.\n"
            f"   Репозиторий остался с готовым коммитом: {repo_dir}\n"
            "   Повтори вручную — СНАЧАЛА подтянуть, потом пушить:\n"
            f"     bash ~/.claude/skills/news-video/cloud/va.sh {target} "
            f"bash -c 'cd {repo_dir} && git -c rebase.autoStash=true pull "
            f"--rebase && git push'\n"
            "   Один голый `git push` не поможет: клон позади цели.\n"
            "   Карточки заново НЕ готовь — задание уже в коммите.")
    print("задание отправлено, жду прогон…")

    # НАШ КОММИТ — ВТОРОЙ ПРИЗНАК ПРОГОНА (12.11, улов 46 `НА-РАСКАТКУ`).
    # Повторный вызов на той же очереди НЕ создаёт нового коммита (`commit
    # || true`) и пуш уходит в пустоту — нового номера прогона не появится
    # НИКОГДА, а `parts[0] != before` ждал именно его. Вкладка стояла 30
    # минут и получала «прогон так и не появился» при ГОТОВЫХ артефактах.
    # Теперь прогон опознаётся ещё и по SHA нашей головы: если последний
    # прогон сделан из нашего коммита, он наш — неважно, новый он или тот
    # самый, что мы видели до пуша.
    _head_sha = str(va(target, "bash", "-c",
                       f'cd {repo_dir} && git rev-parse HEAD') or "").split()
    _head_sha = _head_sha[0] if _head_sha else ""

    import datetime as _dt
    run_id, t0, _failed = None, time.time(), False
    _t0_wall = _dt.datetime.now(_dt.timezone.utc)
    while time.time() - t0 < 1800:
        cur = va(target, "gh", "run", "list", "-R", REPO[target], "--workflow",
                 "cards-render.yml", "-L", "1", "--json",
                 "databaseId,status,conclusion,headSha,createdAt",
                 "-q", '.[0] | "\\(.databaseId) \\(.status) \\(.conclusion) '
                       '\\(.headSha) \\(.createdAt)"')
        parts = cur.split()
        _nash = len(parts) >= 4 and _head_sha and parts[3] == _head_sha
        if len(parts) >= 2 and (parts[0] != before or _nash):
            run_id = parts[0]
            if _nash and parts[0] == before:
                print(f"  прогон {run_id} сделан из НАШЕГО коммита "
                      f"{_head_sha[:7]} — беру его, нового не жду")
            if parts[1] == "completed":
                # ОТМЕНЁННЫЙ ПРОГОН — НЕ ПРОГОН (14.11, улов `usuario-48`,
                # два захода). Прогон 43603226930 умер как `cancelled` (его
                # снесла следующая сборка того же репозитория по
                # `concurrency`), а инструмент написал «сделан из НАШЕГО
                # коммита — беру его», «готов за 1 с, забираю клипы» и вышел
                # с кодом 0. Артефактов у отменённого прогона НЕТ вовсе
                # («no valid artifacts found»), и из проекта пропали все 59
                # карточек при бодром рапорте. У `failure` нарисованное
                # обычно есть (правка 06.11), у `cancelled` — никогда.
                if len(parts) > 2 and parts[2] == "cancelled":
                    print(f"!! прогон {run_id} ОТМЕНЁН (`cancelled`) — "
                          f"артефактов у него нет вовсе, забирать нечего.",
                          file=sys.stderr)
                    print("   Обычно его снесла следующая сборка того же "
                          "репозитория (`concurrency`). Запускаю заново: "
                          "жду нового прогона.", file=sys.stderr)
                    before = parts[0]
                    _head_sha = ""        # к мёртвому коммиту не возвращаемся
                    time.sleep(10)
                    continue
                if len(parts) > 2 and parts[2] != "success":
                    # УПАВШИЙ ПРОГОН — НЕ ПОВОД ТЕРЯТЬ НАРИСОВАННОЕ (06.11,
                    # улов `usuario-84`). Одна карточка `cli` упала на чужом
                    # имени поля, и выход здесь уносил ДЕСЯТЬ готовых клипов
                    # из одиннадцати: артефакт не скачивался вовсе, очередь
                    # оставалась, вкладка теряла прогон и круг. Теперь
                    # забираем что есть и называем, чего не хватило.
                    _failed = True
                    print(f"!! прогон {run_id} завершился как {parts[2]} — "
                          f"но забираю то, что НАРИСОВАЛОСЬ. Журнал упавших "
                          f"частей: gh run view {run_id} -R {REPO[target]} "
                          f"--log-failed", file=sys.stderr)
                break
        # ПУСТОЙ ПУШ — НЕ ПОВОД ЖДАТЬ ПОЛЧАСА (12.11, улов `usuario-bc`:
        # 9 минут тишины, клипов 0 при ЦЕЛЫХ артефактах). Если очередь
        # вычистил предыдущий УСПЕШНЫЙ прогон, наш коммит не даёт раннеру
        # никакой работы: нового прогона не будет никогда, а SHA головы ни
        # с одним прогоном не совпадёт — голова уехала на коммит чистки.
        # Через три минуты берём последний УСПЕШНЫЙ прогон и забираем его
        # артефакты: раскладка всё равно сверяет клипы по заданиям.
        #
        # ПРОГОН ОБЯЗАН БЫТЬ СОЗДАН ПОСЛЕ НАШЕГО ПУША (20.11, п.139/142,
        # МЕЖПРОЕКТНОЕ ЗАГРЯЗНЕНИЕ — живой случай usuario-d9). Без этой
        # сверки «последний успешный» мог оказаться прогоном СОВСЕМ ДРУГОГО
        # проекта/вкладки на этой же трубе — тот тоже «успешен», просто не
        # наш. Прогон, начатый ДО нашего пуша, нашим быть не может никогда.
        if (time.time() - t0 > 180 and len(parts) >= 5
                and parts[1] == "completed" and parts[2] == "success"):
            try:
                _created = _dt.datetime.fromisoformat(
                    parts[4].replace("Z", "+00:00"))
            except ValueError:
                _created = None
            if _created is not None and _created < _t0_wall - _dt.timedelta(seconds=30):
                print(f"  последний успешный прогон {parts[0]} старше нашего пуша "
                      f"({parts[4]} < {_t0_wall.isoformat()}) — это ЧУЖОЙ прогон, "
                      "не беру, жду дальше", file=sys.stderr)
            else:
                run_id = parts[0]
                print("  нового прогона нет три минуты, а последний (%s, создан "
                      "после нашего пуша) успешен — беру его артефакты: "
                      "очередь вычистил он же" % run_id)
                break
        time.sleep(20)
    if not run_id:
        sys.exit("прогон так и не появился — проверь, что workflow "
                 "cards-render.yml в репозитории.\n"
                 "   Если артефакты уже скачаны, разложить без облака: "
                 "cards_cloud.py ... --разложить")
    print(f"прогон {run_id} готов за {time.time() - t0:.0f} с, забираю клипы")
    print("  (скачивание артефактов идёт без прогресса — это минуты, не зависание)")

    tmp = os.path.join("cards", "_down")
    # УЖЕ СКАЧАННОЕ НЕ ВЫБРАСЫВАЕМ (08.11, улов вкладки `usuario-47`).
    # Было: каждый запуск начинался с `rmtree`, и если прошлая раскладка
    # не доехала (например, из-за расхождения длительности), клипы, за
    # которые облако уже посчитало, уничтожались и качались заново — у неё
    # так ушло три захода по десять минут. Теперь остатки сохраняем и
    # говорим о них; `--разложить` вообще не ходит в облако.
    # ОСТАТКИ БЕРЁМ ТОЛЬКО ОТ СВОЕГО ПРОГОНА И ТОЛЬКО КЛИПАМИ (12.11, улов
    # `usuario-0d` и `usuario-e5`, три прогона впустую). Считали ЧИСЛО
    # ФАЙЛОВ: `report.json` и пустые каталоги частей читались как «клипы на
    # месте», и раскладка печатала «0 из 33» на успешном прогоне, сколько ни
    # перезапускай. Теперь рядом лежит метка с номером прогона: совпала и
    # есть mp4 — берём остатки (ради прерванной раскладки, ради чего правило
    # 08.11 и заводили); не совпала — папку чистим и качаем заново.
    _метка = os.path.join(tmp, ".run_id")
    _чей = ""
    if os.path.exists(_метка):
        try:
            _чей = io_open_read(_метка)
        except Exception:
            _чей = ""
    _mp4 = len(glob.glob(os.path.join(tmp, "**", "*.mp4"), recursive=True)) \
        if os.path.isdir(tmp) else 0
    _было = _mp4
    if _mp4 and _чей == str(run_id):
        print("в cards/_down уже лежит %d клипов ЭТОГО прогона — беру их, "
              "заново не качаю" % _mp4)
    elif os.path.isdir(tmp) and os.listdir(tmp):
        print("в cards/_down остатки чужого прогона (%s, клипов %d) — чищу"
              % (_чей or "без метки", _mp4))
        shutil.rmtree(tmp, ignore_errors=True)
        _было = 0
    os.makedirs(tmp, exist_ok=True)
    try:
        open(_метка, "w", encoding="utf-8").write(str(run_id))
    except OSError:
        pass
    # артефактов столько, сколько частей в матрице — забираем все и
    # складываем в один слой, имена клипов по сценам и так уникальны
    def _rasployshchit():
        """Сложить всё, что доехало, в один слой: `gh run download` кладёт
        каждую часть матрицы в свою подпапку, а имена клипов по сценам и так
        уникальны."""
        for root, _dirs, files in os.walk(tmp):
            if os.path.abspath(root) == os.path.abspath(tmp):
                continue
            for f in files:
                dst_f = os.path.join(tmp, f)
                if not os.path.exists(dst_f):
                    shutil.move(os.path.join(root, f), dst_f)

    # СКАЧИВАНИЕ ПОД ЧАСАМИ, ОДИН ПОВТОР, ПОТОМ ВНЯТНЫЙ ОТКАЗ (09.11).
    # Норма — 3-4 минуты, поэтому порог 6: он не режет медленную сеть, но и
    # не даёт стоять полчаса. Было: `gh run download` без часов простоял
    # 23 минуты при ГОТОВЫХ артефактах и повторный запуск встал так же.
    _срок = int(os.environ.get("CARDS_DOWNLOAD_TIMEOUT", "360"))
    _скачано = False
    for _заход in (1, 2):
        rc, _out, _err = va_s_chasami(target, "gh", "run", "download", run_id,
                                      "-R", REPO[target], "-D", tmp,
                                      timeout=_срок)
        if rc == 0:
            _скачано = True
            break
        _rasployshchit()
        _есть = len([f for f in os.listdir(tmp)
                     if f.endswith(".mp4")]) if os.path.isdir(tmp) else 0
        if rc is None:
            print(f"!! скачивание артефактов НЕ ОТВЕТИЛО за {_срок // 60} мин "
                  f"(заход {_заход} из 2). Это не сеть и не сборка: прогон "
                  f"{run_id} уже success, артефакты целы — виснет само "
                  f"скачивание.", file=sys.stderr)
        else:
            print(f"!! скачивание отбилось (код {rc}, заход {_заход} из 2): "
                  f"{(_err or _out).strip()[:300]}", file=sys.stderr)
        print(f"   в {tmp} уже лежит клипов: {_есть}", file=sys.stderr)
        if _заход == 1:
            print("   повторяю один раз — уже скачанное не выбрасываю",
                  file=sys.stderr)
            continue
        if _есть:
            print("   второй заход тоже не прошёл, но часть клипов доехала —"
                  " раскладываю их и говорю, каких не хватило.",
                  file=sys.stderr)
            break
        print("", file=sys.stderr)
        print("   РУЧНОЙ ПУТЬ (работает, проверено 09.11):", file=sys.stderr)
        print(f"     bash {VA} {target} gh run download {run_id} "
              f"-R {REPO[target]} -D {tmp}", file=sys.stderr)
        print(f"     python3 {os.path.abspath(__file__)} {a.scenes} "
              f"--разложить        # в облако не идёт, берёт готовое из {tmp}",
              file=sys.stderr)
        print("   Задание из репозитория НЕ убираю: клипы ещё не у нас.",
              file=sys.stderr)
        sys.exit(2)
    if _скачано:
        _rasployshchit()

    ok = разложить(jobs, a, tmp)
    print(f"готово: {ok} из {len(jobs)} карточек разложены по сценам")
    # ПРОГОН НЕ СЧИТАЕТСЯ УСПЕШНЫМ, ПОКА НЕ ЛЁГ КАЖДЫЙ КЛИП (14.11.2026).
    # Второй повод лишних прогонов: вид молча не рисуется, а итог печатает
    # «56 из 56». Живой случай того же дня — `bars` (`mode: cli`) не дал
    # клипа НИ РАЗУ за три прогона, в логе ни строки «упал», и вкладка
    # узнала об этом только по красному NO ASSET на контактном листе, то
    # есть ценой ещё одного захода. Теперь недостача называется здесь:
    # сцена, вид и то, что клипа нет в артефакте.
    # СЧИТАЕМ ОЖИДАЕМЫЕ ПРОТИВ ПОЛОЖЕННЫХ, И СМОТРИМ ТУДА, КУДА КЛИП ЛОЖИТСЯ
    # (16.11, пункт 204 очереди; улов `usuario-ee`, сцена 79, вид N39).
    # Было: наличие искали в `cards/` и среди них `.jpg`/`.png` — а клип
    # раскладка кладёт в `images/`, в `cards/` остаются только постер и
    # `scene_NNN.sfx.json`. Поэтому сцена, у которой в `cards/` лежал один
    # `scene_079.sfx.json`, проходила как готовая, прогон рапортовал success,
    # и пустую сцену он увидел в готовом ролике. Теперь недостача — ОТКАЗ
    # (в самом конце, после раскладки и уборки: нарисованное не теряем,
    # правило 06.11), а список недостающих печатается здесь.
    _nedochet = [(int(_j.get("scene") or 0), _j.get("view", "?")) for _j in jobs
                 if not _klip_na_meste(a, int(_j.get("scene") or 0))]
    if ok < len(jobs) or _nedochet:
        _нет = ["%d (%s)" % x for x in _nedochet]
        if _нет:
            print("!! КЛИПА НЕТ У %d КАРТОЧЕК из %d ожидавшихся: %s"
                  % (len(_нет), len(jobs), ", ".join(_нет[:12])),
                  file=sys.stderr)
            print("   Прогон отчитался успехом, но этих сцен в артефакте нет — "
                  "смотреть `gh run view <id> --log-failed` по их частям, "
                  "а не перезапускать вслепую.", file=sys.stderr)
            print("   Чаще всего это вид, которому нечем рисовать "
                  "(`mode: cli` без своего скрипта) или кадр, которого нет "
                  "на раннере.", file=sys.stderr)
    # ЧИТАЕМОСТЬ — СРАЗУ ПОСЛЕ РАСКЛАДКИ, ДО ДАШБОРДА (15.11, улов 100).
    # Его слово 14.11: «там половина все карточки наши бракованные». Клип
    # приезжает, прогон отчитывается успехом, а на экране пустой кадр —
    # поймать это можно только мерой по готовому кадру. Здесь это
    # ПРЕДУПРЕЖДЕНИЕ со списком сцен: вид меняется одной командой до
    # дашборда, а не круг правок после него.
    try:
        import subprocess as _sp
        _ch = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                           "template", "chitaemost.py")
        if os.path.exists(_ch):
            _r = _sp.run([sys.executable, _ch, os.getcwd(), "--tiho"],
                         capture_output=True, text=True, timeout=300)
            if _r.returncode == 1 and _r.stdout.strip():
                print(_r.stdout.strip(), file=sys.stderr)
    except Exception as _e:
        print("проверка читаемости не прошла: %s" % _e, file=sys.stderr)

    if not a.keep:
        va(target, "bash", "-c",
           f'cd {repo_dir} && git rm -r -q --cached cards_render && '
           f'rm -rf cards_render && '
           f'git -c user.email=cptand@gmail.com -c user.name=videoryad commit -q '
           f'-m "карточки: убрано после скачивания" && git -c rebase.autoStash=true pull --rebase -q && git push -q')
        print("задание из репозитория убрано")
    # ЧЕГО НЕ ХВАТИЛО — СПИСКОМ, А НЕ ЧИСЛОМ: вкладке нужны номера сцен и
    # виды, чтобы поправить задание и прогнать ТОЛЬКО их (06.11).
    # СЧЁТ ОДИН НА ВСЁ (16.11, пункт 204): прежде здесь считалось ВТОРОЙ раз
    # и по другому правилу (`os.path.exists` без веса файла), поэтому обрезок
    # на сотню байт в одном месте считался клипом, а в другом — нет. Теперь
    # недостача ровно одна, посчитана выше.
    if _nedochet:
        print("НЕ НАРИСОВАЛИСЬ: "
              + ", ".join("сцена %d (%s)" % x for x in _nedochet),
              file=sys.stderr)
        print("  поправь их задания в cards/queue/ и повтори cards_cloud.py — "
              "остальные карточки уже на месте и заново не рисуются "
              "(с 16.11 это держит отпечаток задания, а не твоя память)",
              file=sys.stderr)
    # КЛИП ДОЛЖЕН БЫТЬ СВЕЖЕЕ СВОЕГО ЗАДАНИЯ (14.11, улов `usuario-70`).
    # Прогон отрапортовал «готово 3 из 56», а клипы 21, 26 и 60 остались
    # СТАРЫМИ: время файла старше времени задания, то есть перерисовка не
    # доехала, а рапорт был бодрый. Класс «успех без результата» — самый
    # дорогой, потому что виден только на готовом ролике. Проверяем не
    # рапортом, а временем файла, как вкладка и стала делать руками.
    _stale = []
    for j in jobs:
        sid = int(j["scene"])
        _clip = os.path.join(a.images, "scene_%03d.mp4" % sid)
        _task = os.path.join(os.path.dirname(os.path.abspath(a.scenes)),
                             "cards", "queue", "scene_%03d.json" % sid)
        try:
            if os.path.exists(_clip) and os.path.exists(_task):
                if os.path.getmtime(_clip) < os.path.getmtime(_task) - 1:
                    _stale.append((sid, j.get("view", "")))
        except OSError:
            continue
    if _stale:
        print("КЛИП СТАРШЕ ЗАДАНИЯ — ПЕРЕРИСОВКА НЕ ДОЕХАЛА (%d): %s"
              % (len(_stale), ", ".join("сцена %d (%s)" % x for x in _stale)),
              file=sys.stderr)
        print("  рапорт о готовности тут не показатель: файл на диске остался "
              "прежним. Повтори прогон по этим сценам и проверь временем "
              "файла, а не выводом.", file=sys.stderr)

    if _failed and ok:
        print("прогон числился упавшим, но %d карточек забрано — это не "
              "потеря круга" % ok, file=sys.stderr)
    # ОТПЕЧАТКИ ПИШЕМ ПОСЛЕ ВСЕГО И ТОЛЬКО ПО ФАКТУ КЛИПА НА ДИСКЕ (16.11,
    # пункт 199). Отсюда следующий прогон и узнаёт, что рисовать не надо;
    # сцены без клипа в запись не попадают, поэтому он возьмёт их сам.
    _запомнено = _zapisat_sdelano(jobs, a, _отп)
    print("отпечатки заданий записаны: %d сцен в %s — следующий прогон "
          "возьмёт только изменённые" % (_запомнено, SDELANO))
    # НЕДОСТАЧА — ОТКАЗ, А НЕ ПРИМЕЧАНИЕ (16.11, пункт 204). Раньше тут всё
    # заканчивалось кодом 0 при любом числе положенных клипов, и «прогон
    # вернул success» значило только «раннер не упал». Падаем В САМОМ КОНЦЕ:
    # нарисованное уже разложено, задание из репозитория убрано, отпечатки
    # записаны — то есть повтор подхватит ровно недостающие сцены.
    if _nedochet:
        sys.exit("!! ОЖИДАЛОСЬ %d КЛИПОВ, ЛЕГЛО %d. Нет у сцен: %s\n"
                 "   Это НЕ успех: в ролике на их месте останется пустота, "
                 "а на контактном листе — красный NO ASSET.\n"
                 "   Смотри части прогона по этим сценам "
                 "(`gh run view %s -R %s --log-failed`), поправь задание и "
                 "повтори — заново пойдут ТОЛЬКО они."
                 % (len(jobs), len(jobs) - len(_nedochet),
                    ", ".join("%d (%s)" % x for x in _nedochet),
                    run_id, REPO[target]))
    # ПОСЛЕДНЯЯ СЕТЬ: раскладка не положила НИЧЕГО, а недостачи нет — значит
    # у всех сцен лежат ПРЕЖНИЕ клипы (см. проверку «клип старше задания»).
    # Тоже не успех, но сцены уже названы выше.
    if not ok:
        sys.exit("ни одной карточки не разложено — смотри журнал прогона")


if __name__ == "__main__":
    main()
