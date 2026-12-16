# -*- coding: utf-8 -*-
"""ОБКАТКА ДЛИННЫХ СЦЕН В ОБЛАКЕ — БЕЗ ЕДИНОЙ ПРАВКИ БОЕВОГО КОДА.

На машине пользователя не считается ничего (его слово 22.10 и 23.10), а
боевые `template/` и `cloud/` во время съёмки не трогаются вовсе (13.11:
файл, положенный в `template/`, остановил фетч шестого ролика). Поэтому
разработка едет так: задания с `mode: cli` + свой скрипт рисовалки в папке
`stv/`. Боевой `render_cards.py` исполняет их как есть.

ЦЕЛЬ ВСЕГДА `rezerv` И ТОЛЬКО ОН — правило 23.10: разработка арсенала
рисуется на резервной трубе, ДАЖЕ ЕСЛИ ОНА ЗАНЯТА. Очередь внутри своей
цели никому не мешает, а занятая боевая цель ОСТАНАВЛИВАЕТ чужой ролик.

    python3 dev_sceny_cloud.py            # отправить и забрать
    python3 dev_sceny_cloud.py --только-забрать
"""
import argparse
import glob
import json
import os
import shutil
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(HERE)
sys.path.insert(0, HERE)

import cards_cloud as cc                                  # noqa: E402

ЦЕЛЬ = "rezerv"
ВЫХОД = os.path.join(SKILL, "fullcycle", "sceny_demo")
# СВОЙ КЛОН И СВОЯ ВЕТКА — ЧТОБЫ НЕ ЗАДЕТЬ РАБОЧУЮ ВКЛАДКУ (13.11).
# Две причины, обе проверены в этот же час:
#  1. `~/projects/videoryad-cloud-rezerv` — ОБЩИЙ каталог всех вкладок
#     машины; переключи в нём ветку, и у соседа посреди отправки уедет
#     дерево. Поэтому клонируем свой, отдельный.
#  2. В `main` всех труб ЛЕЖИТ ЧУЖОЙ `cards_render/jobs.json` (проверено:
#     rezerv 16 754 б, pyat 16 754 б, shest 19 956 б). Запись своего задания
#     в `main` стёрла бы чужую очередь — то есть ровно тот класс, за который
#     этот файл уже один раз остановил фетч. Задание едет в ВЕТКУ:
#     workflow `cards-render` триггерится по `paths`, без ограничения по
#     ветке, а группа `concurrency` уникальна на sha — очередь чужого
#     прогона моя ветка не трогает вовсе.
КЛОН = os.path.expanduser("~/projects/dev-sceny-rezerv")
ВЕТКА = "dev-sceny"

# ДЕМО-СОДЕРЖАНИЕ НЕЙТРАЛЬНОЕ И ОДНОТИПНОЕ: витрина показывает возможности
# средства, а не пересказывает конкретный ролик (правило витрины арсенала).
ЗАДАНИЯ = [
    (901, "tribuna", "ПЛАНЕТА", 18.0, dict(
        text="Решение приняли без него",
        role="глава ведомства на момент заявления",
        place="брифинг, 12 ноября", source="заявление ведомства")),
    (902, "prohod", "ПЛАНЕТА", 32.0, dict(
        text="Что стоит за решением",
        tezisy=["сроки сдвинули", "деньги не пришли",
                "подрядчика сменили", "гарантии переписали"],
        source="по материалам заявлений сторон")),
    (903, "relsy", "ПЛАНЕТА", 30.0, dict(
        text="Как это шло к развязке",
        sobytiya=["сначала отложили", "потом переписали",
                  "затем отозвали", "в итоге закрыли"],
        source="хроника события")),
    (904, "kreslo", "ПЛАНЕТА", 16.0, dict(
        text="Решили без него",
        role="кресло главы делегации", place="заседание, 12 ноября",
        source="состав делегации")),
    (905, "mehanizm", "ПЛАНЕТА", 20.0, dict(
        text="Кто на кого давит",
        pary=["БРЮССЕЛЬ>БАНКИ", "БАНКИ>ПОДРЯДЧИК"],
        source="по заявлениям сторон")),
    (906, "prolog", "ПЛАНЕТА", 5.0, dict(
        text="Лондон меняет правила", kick="тема выпуска")),
    # ВТОРАЯ ЧЕТВЁРКА (13.11, по приоритету координатора)
    (909, "repliki", "ПЛАНЕТА", 20.0, dict(
        text="Как отреагировали",
        repliki_=["БРЮССЕЛЬ|решение придётся пересмотреть",
                  "БЕРЛИН|мы этого не поддержим",
                  "ПАРИЖ|вопрос не закрыт",
                  "ВАРШАВА|нужны гарантии"],
        source="заявления сторон")),
    (910, "lenta", "ПЛАНЕТА", 18.0, dict(
        text="Сообщают агентства",
        soobshcheniya=["переговоры прерваны", "делегация улетела",
                       "стороны молчат", "заявление готовится",
                       "подробностей нет"],
        source="сообщения агентств")),
    (911, "globus", "ПЛАНЕТА", 18.0, dict(
        text="Решают в Берлине и Париже", region="Германия Франция",
        source="по заявлениям сторон")),
    (915, "globus", "5 МИНУТ", 18.0, dict(
        text="Под ударом весь регион", region="Ближний Восток",
        source="оценка по заявлениям")),
    (912, "pechat", "ПЛАНЕТА", 14.0, dict(
        text="Документ подписали", stamp="утверждено",
        role="решение вступило в силу", source="текст документа")),
    (913, "repliki", "5 МИНУТ", 20.0, dict(
        text="Как отреагировали",
        repliki_=["БРЮССЕЛЬ|решение придётся пересмотреть",
                  "БЕРЛИН|мы этого не поддержим",
                  "ПАРИЖ|вопрос не закрыт",
                  "ВАРШАВА|нужны гарантии",
                  "РИМ|подождём решения", "МАДРИД|нас не спросили"],
        source="заявления сторон")),
    (914, "pechat", "5 МИНУТ", 14.0, dict(
        text="Подписать отказались", stamp="отказано",
        role="документ вернули", source="текст документа")),
    # ТЕ ЖЕ ДВА ВИДА В ГАММЕ ДРУГОГО КАНАЛА: гамма приходит из `palitra.py`
    # сама, и проверять это надо КАДРОМ, а не доверять коду.
    (907, "prohod", "5 МИНУТ", 32.0, dict(
        text="Что стоит за решением",
        tezisy=["сроки сдвинули", "деньги не пришли",
                "подрядчика сменили", "гарантии переписали"],
        source="по материалам заявлений сторон")),
    (908, "tribuna", "5 МИНУТ", 18.0, dict(
        text="Решение приняли без него",
        role="глава ведомства на момент заявления",
        place="брифинг, 12 ноября", source="заявление ведомства")),
]


def собрать_задания(только=None):
    jobs = []
    for sid, view, channel, сек, kw in ЗАДАНИЯ:
        if только and view not in только:
            continue
        kwargs = dict(kw)
        kwargs["channel"] = channel
        kwargs["watermark"] = channel
        kwargs["dur"] = сек
        # ИМЯ ЗАДАНИЯ У ГЛОБУСА СОДЕРЖИТ «map» СПЕЦИАЛЬНО: по этому слову
        # `cards_cloud._needs_geo` кладёт в посылку папку `geo` с контурами
        # стран. Без неё вид нарисует голый шар без суши — и молча.
        имя_вида = "sceny." + ("globus_map" if view == "globus" else view)
        jobs.append({
            "scene": sid, "view": имя_вида, "mode": "cli",
            "script": "sceny_cli.py", "dur": round(сек, 2),
            "channel": channel,
            "cfg": {"view": view, "seconds": round(сек, 2), "fps": 30,
                    "kwargs": kwargs},
        })
    return jobs


def уложить(repo_dir, jobs):
    dst = os.path.join(repo_dir, "cards_render")
    # в ветке лежит слепок `main` с ЧУЖИМ заданием — чистим, иначе раннер
    # нарисует чужие карточки за наш счёт и перемешает артефакты
    shutil.rmtree(dst, ignore_errors=True)
    os.makedirs(os.path.join(dst, "fonts"), exist_ok=True)
    os.makedirs(os.path.join(dst, "stv"), exist_ok=True)
    for f in cc.CODE:
        shutil.copy2(os.path.join(HERE, f), dst)
    # движок зала и палитра лежат в боевой `template/` — копируем ОТТУДА,
    # как это делает `cards_cloud.py`; сами файлы не трогаем
    for f in ("palitra.py", "zal_core.py", "role_icons.py"):
        shutil.copy2(os.path.join(SKILL, "template", f), dst)
    shutil.copy2(os.path.join(HERE, "sceny_kodom.py"), dst)
    shutil.copy2(os.path.join(HERE, "sceny_cli.py"), os.path.join(dst, "stv"))
    for f in cc.FONTS:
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
    # КОНТУРЫ СТРАН — ТОЛЬКО ПОД ГЛОБУС (3 МБ). Боевой `cards_cloud.py`
    # везёт всю папку `geo` по тому же признаку («map» в имени вида).
    if any("globus" in str(j.get("view", "")) for j in jobs):
        гео = os.path.join(HERE, "geo", "countries.geojson")
        if os.path.exists(гео):
            os.makedirs(os.path.join(dst, "geo"), exist_ok=True)
            shutil.copy2(гео, os.path.join(dst, "geo", "countries.geojson"))
            print("глобус: контуры стран уложены (3 МБ)")
        else:
            print("ВНИМАНИЕ: geo/countries.geojson нет — глобус будет без суши",
                  file=sys.stderr)
    json.dump(jobs, open(os.path.join(dst, "jobs.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    return dst


def свой_клон():
    """Отдельная копия репозитория под разработку, на своей ветке."""
    if not os.path.isdir(os.path.join(КЛОН, ".git")):
        print("поднимаю свой клон %s (--depth 1)" % cc.REPO[ЦЕЛЬ])
        cc.va(ЦЕЛЬ, "git", "clone", "--depth", "1",
              "https://github.com/%s.git" % cc.REPO[ЦЕЛЬ], КЛОН,
              capture=False)
    if not os.path.isdir(os.path.join(КЛОН, ".git")):
        sys.exit("клон не поднялся: %s" % КЛОН)
    cc.va(ЦЕЛЬ, "bash", "-c",
          'cd %s && git checkout -q -B %s' % (КЛОН, ВЕТКА))
    return КЛОН


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--только-забрать", action="store_true", dest="only_get")
    ap.add_argument("--только", default="", dest="only",
                    help="через запятую: какие виды отправлять (остальные "
                         "уже отрисованы и переделывать их незачем)")
    a = ap.parse_args()
    только = [x.strip() for x in a.only.split(",") if x.strip()] or None
    jobs = собрать_задания(только)
    if не_все := bool(только):
        print("отправляю только: %s" % ", ".join(только))
    os.makedirs(ВЫХОД, exist_ok=True)
    repo_dir = свой_клон()
    before = ""
    if not a.only_get:
        уложить(repo_dir, jobs)
        before = (cc.va(ЦЕЛЬ, "gh", "run", "list", "-R", cc.REPO[ЦЕЛЬ],
                        "--workflow", "cards-render.yml", "-L", "1", "--json",
                        "databaseId", "-q", ".[0].databaseId") or "").strip()
        cc.va(ЦЕЛЬ, "bash", "-c",
              'cd %s && git add -A cards_render && '
              'git -c user.email=cptand@gmail.com -c user.name=videoryad '
              'commit -q -m "обкатка длинных сцен: %d" || true'
              % (repo_dir, len(jobs)))
        ok = False
        for _ in (1, 2, 3):
            # своя ветка, поэтому `--force`: история разработки не нужна
            r = cc.va(ЦЕЛЬ, "bash", "-c",
                      'cd %s && git push -q --force -u origin %s && echo OK'
                      % (repo_dir, ВЕТКА))
            if "OK" in str(r):
                ok = True
                break
            time.sleep(10)
        if not ok:
            sys.exit("пуш не прошёл трижды")
        print("задание отправлено (%d сцен), жду прогон…" % len(jobs))

    head = (cc.va(ЦЕЛЬ, "bash", "-c", 'cd %s && git rev-parse HEAD' % repo_dir)
            or "").split()
    head = head[0] if head else ""
    run_id, t0 = None, time.time()
    while time.time() - t0 < 2400:
        cur = cc.va(ЦЕЛЬ, "gh", "run", "list", "-R", cc.REPO[ЦЕЛЬ],
                    "--workflow", "cards-render.yml", "-L", "1", "--json",
                    "databaseId,status,conclusion,headSha", "-q",
                    '.[0] | "\\(.databaseId) \\(.status) \\(.conclusion) \\(.headSha)"')
        p = cur.split()
        наш = len(p) >= 4 and head and p[3] == head
        if len(p) >= 2 and (p[0] != before or наш):
            run_id = p[0]
            if p[1] == "completed":
                if len(p) > 2 and p[2] != "success":
                    print("!! прогон %s завершился как %s — забираю, что есть"
                          % (run_id, p[2]), file=sys.stderr)
                break
        time.sleep(20)
    if not run_id:
        sys.exit("прогон не появился")
    print("прогон %s готов за %.0f с, забираю клипы" % (run_id, time.time() - t0))
    tmp = os.path.join(ВЫХОД, "_down")
    shutil.rmtree(tmp, ignore_errors=True)
    os.makedirs(tmp, exist_ok=True)
    cc.va(ЦЕЛЬ, "gh", "run", "download", run_id, "-R", cc.REPO[ЦЕЛЬ], "-D", tmp)
    взято = 0
    for путь in glob.glob(os.path.join(tmp, "**", "*"), recursive=True):
        if not os.path.isfile(путь):
            continue
        имя = os.path.basename(путь)
        if not имя.startswith("scene_"):
            continue
        sid = имя.split("_")[1].split(".")[0]
        вид = {str(s): v for s, v, _c, _d, _k in ЗАДАНИЯ}.get(sid)
        кан = {str(s): c for s, v, c, _d, _k in ЗАДАНИЯ}.get(sid, "")
        if not вид:
            continue
        хвост = имя.split(".", 1)[1]
        ключ = вид + ("" if кан == "ПЛАНЕТА" else "-5min")
        shutil.copy2(путь, os.path.join(ВЫХОД, "%s.%s" % (ключ, хвост)))
        if хвост == "mp4":
            взято += 1
    print("клипов забрано: %d из %d → %s" % (взято, len(jobs), ВЫХОД))
    for f in sorted(os.listdir(ВЫХОД)):
        if f.endswith(".mp4"):
            print("   %-18s %.1f МБ" % (f, os.path.getsize(
                os.path.join(ВЫХОД, f)) / 1e6))


if __name__ == "__main__":
    main()
