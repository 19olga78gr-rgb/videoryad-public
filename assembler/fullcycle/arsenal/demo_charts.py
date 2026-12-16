# -*- coding: utf-8 -*-
"""Демо четырёх новых диаграмм второго сборщика для витрины арсенала.

Содержание нейтральное (северный маршрут), как и у остальных демо:
витрина показывает инструмент, а не пересказывает чужой сюжет.

    python3 demo_charts.py [ключ ...]     без ключей — все
"""
import os
import subprocess
import sys

sys.path.insert(0, os.path.expanduser("~/.claude/skills/news-video/fullcycle"))
import charts as ch
import style_cards as sc

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "elements")
os.makedirs(OUT, exist_ok=True)
WM = "АРСЕНАЛ"


def p(name):
    return os.path.join(OUT, name)


def do(key, fn, kwargs, seconds, anim):
    if key not in (sys.argv[1:] or [key]):
        return
    mp4 = p(f"{key}.mp4")
    if os.path.exists(mp4) and not sys.argv[1:]:
        print(f"  {key} — уже есть", flush=True)
        return
    fn(p(f"{key}.jpg"), **kwargs)
    sc.render_anim(fn, kwargs, seconds, mp4, sfx_out=False, anim_seconds=anim)
    print(f"  {key} — готово", flush=True)


YEARS = [2016, 2017, 2018, 2019, 2020, 2021, 2022, 2023, 2024, 2025, 2026]

do("d_line", ch.line, dict(
    kick="окно навигации",
    title="Сколько дней в году маршрут проходим",
    x_labels=YEARS,
    series=[{"name": "восточный сектор",
             "values": [52, 55, 58, 61, 64, 70, 74, 79, 86, 91, 96]},
            {"name": "западный сектор", "color": "gold",
             "values": [88, 89, 92, 94, 97, 101, 104, 108, 112, 117, 121]}],
    marks=[{"at": 5, "text": "первый зимний тест"},
           {"at": 10, "text": "норма пересчитана"}],
    unit="дней", note="рост почти вдвое за десять лет",
    source="по судовым журналам и сводкам ледовой обстановки",
    watermark=WM), 9.5, 6.0)

do("d_line_log", ch.line, dict(
    scale="log", curve=False, fill=False,
    kick="кратный рост",
    title="Во сколько раз выросла перевалка",
    x_labels=["2016", "2018", "2020", "2022", "2024", "2026"],
    series=[{"name": "контейнеры", "values": [12, 38, 140, 520, 1900, 6400]},
            {"name": "генгрузы", "color": "gold",
             "values": [80, 120, 190, 300, 460, 700]}],
    marks=[{"at": 3, "text": "порог окупаемости"}],
    unit="тыс. т", note="на линейной шкале такой рост читается обрывом",
    source="реестр портовых операций", watermark=WM), 9.0, 5.6)

do("d_pie", ch.pie, dict(
    kick="из чего складывается ставка",
    title="Стоимость одного рейса",
    segments=[{"label": "ледовая проводка", "value": 41, "accent": True,
               "note": "услуга ледокола"},
              {"label": "страхование", "value": 24},
              {"label": "топливо", "value": 19},
              {"label": "портовые сборы", "value": 16}],
    center_value="100%", center_label="рейс целиком", unit="%",
    note="проводка дороже всех остальных статей вместе",
    source="по тарифам судоходных компаний", watermark=WM), 8.5, 4.6)

PARTS = [{"mark": "2021", "parts": [14, 6, 2]}, {"mark": "2022", "parts": [17, 9, 3]},
         {"mark": "2023", "parts": [19, 12, 5]}, {"mark": "2024", "parts": [22, 15, 8]},
         {"mark": "2025", "parts": [24, 19, 12]}, {"mark": "2026", "parts": [27, 23, 17]}]
CATS = [{"name": "сухогрузы"}, {"name": "танкеры"}, {"name": "контейнеровозы"}]

do("d_stack", ch.stack, dict(
    kick="состав каравана", title="Сколько судов проведено за сезон",
    cats=CATS, rows=PARTS, unit="судов",
    note="прирост идёт за счёт контейнеровозов",
    source="реестр проводок", watermark=WM), 9.0, 5.2)

do("d_area", ch.stack, dict(
    mode="area", kick="состав каравана", title="Как менялся состав проводок",
    cats=CATS, rows=PARTS, unit="судов",
    note="доля контейнеровозов выросла с девятой части до четверти",
    source="реестр проводок", watermark=WM), 9.0, 5.2)

do("d_carto", ch.cartogram, dict(
    kick="где перевалка", title="Доля северного грузопотока по странам",
    data={"Россия": 58, "Норвегия": 21, "Финляндия": 9, "Швеция": 7, "Польша": 5},
    accent=["Россия"], unit="%", scale_title="доля потока",
    note="почти три пятых потока держит одна сторона",
    source="по данным портовых администраций", watermark=WM), 9.0, 5.0)

do("d_bubble", ch.cartogram, dict(
    mode="bubble", kick="где перевалка", title="Сколько судов приняли порты",
    data={"Норвегия": 74, "Германия": 44, "Финляндия": 31, "Швеция": 26,
          "Польша": 18, "Эстония": 12},
    accent=["Норвегия"], unit="судов",
    note="площадь круга — число судов за сезон; страна большая, а порт один",
    source="по данным портовых администраций", watermark=WM), 9.0, 5.0)


do("d_scatter", ch.scatter, dict(
    kick="обещано и поставлено",
    title="Кто сколько обещал и сколько довёз",
    points=[{"name": "северный порт", "x": 120, "y": 96, "size": 3, "note": "96 из 120"},
            {"name": "западный порт", "x": 210, "y": 74, "size": 4, "accent": True,
             "note": "74 из 210"},
            {"name": "южный терминал", "x": 64, "y": 58, "size": 2, "note": "58 из 64"},
            {"name": "речной узел", "x": 150, "y": 41, "size": 2, "note": "41 из 150"},
            {"name": "малый причал", "x": 38, "y": 35, "size": 1, "note": "35 из 38"}],
    x_title="обещано", y_title="поставлено", x_unit="тыс. т", y_unit="тыс. т",
    quadrants={"x": 120, "y": 60,
               "labels": ["много обещал, много довёз", "много обещал, мало довёз",
                          "мало обещал, мало довёз", "мало обещал, много довёз"]},
    note="сюжет здесь — разрыв по горизонтали, а не сами точки",
    source="реестр портовых контрактов", watermark=WM), 9.0, 5.0)

do("d_multiples", ch.multiples, dict(
    kick="по участкам", title="Окно навигации на шести участках",
    x_labels=[2016, 2026], unit="дн.",
    cells=[{"name": "восточный", "values": [52, 55, 58, 64, 74, 86, 96]},
           {"name": "западный", "values": [88, 89, 92, 97, 104, 112, 121]},
           {"name": "северный", "values": [31, 33, 36, 38, 44, 52, 61], "accent": True},
           {"name": "речной", "values": [120, 118, 117, 119, 121, 124, 126]},
           {"name": "южный", "values": [160, 162, 163, 166, 168, 171, 174]},
           {"name": "приморский", "values": [74, 76, 79, 83, 88, 94, 101]}],
    note="шкала общая на всех — иначе рост на 3% и рост вдвое выглядят одинаково",
    source="сводки ледовой обстановки", watermark=WM), 9.0, 5.0)

do("d_funnel", ch.funnel, dict(
    kick="путь одной партии", title="От заявки до разгрузки",
    steps=[{"label": "заявлено", "value": 240},
           {"label": "законтрактовано", "value": 186},
           {"label": "отгружено", "value": 131, "accent": True},
           {"label": "разгружено", "value": 98, "note": "41% от заявленного"}],
    unit="тыс. т", note="главная потеря — на отгрузке, а не в порту назначения",
    source="реестр проводок", watermark=WM), 9.0, 5.0)

do("d_regions", ch.cartogram, dict(
    level="region", admin="Россия",
    kick="по регионам", title="Где проходит северный завоз",
    data={"Мурманская область": 42, "Архангельская область": 31,
          "Ямало-Ненецкий автономный округ": 27, "Красноярский край": 23,
          "Якутия": 19, "Чукотский автономный округ": 11},
    accent=["Мурманская область"], unit="%", scale_title="доля завоза",
    note="шесть регионов держат четыре пятых потока",
    source="по данным региональных администраций", watermark=WM), 9.0, 5.0)


do("d_heat", ch.heatmap, dict(
    kick="ритм проводок", title="Когда идут караваны",
    rows=["январь", "март", "май", "июль", "сентябрь", "ноябрь"],
    cols=["1-5", "6-10", "11-15", "16-20", "21-25", "26-31"],
    values=[[2, 1, 0, None, 1, 2], [3, 4, 2, 1, 2, 3], [6, 8, 9, 7, 6, 5],
            [12, 14, 16, 15, 13, 11], [9, 11, 12, 10, 8, 7], [4, 3, 2, 2, 1, 1]],
    unit="судов", scale_title="проводок за декаду",
    note="пик приходится на вторую декаду июля",
    source="реестр проводок", watermark=WM), 9.0, 5.4)

do("d_tree", ch.treemap, dict(
    kick="из чего состоит поток", title="Структура северного завоза",
    items=[{"label": "топливо", "value": 34, "accent": True, "note": "треть объёма"},
           {"label": "стройматериалы", "value": 21},
           {"label": "продовольствие", "value": 16}, {"label": "техника", "value": 11},
           {"label": "медикаменты", "value": 7}, {"label": "запчасти", "value": 6},
           {"label": "прочее", "value": 5}],
    unit="%", note="семь позиций — для круговой много, для дерева в самый раз",
    source="реестр грузов", watermark=WM), 9.0, 4.6)

do("d_gantt", ch.gantt, dict(
    kick="сроки", title="График северного завоза",
    tasks=[{"label": "заявки", "from": 1, "to": 4, "note": "сбор и проверка"},
           {"label": "контракты", "from": 3, "to": 6},
           {"label": "погрузка", "from": 5, "to": 8, "accent": True, "note": "узкое место"},
           {"label": "проводка", "from": 7, "to": 10},
           {"label": "разгрузка", "from": 9, "to": 12}],
    marks=[{"at": 1, "text": "март"}, {"at": 4, "text": "июнь"},
           {"at": 7, "text": "сентябрь"}, {"at": 10, "text": "декабрь"}],
    today=6.5, note="погрузка и контракты идут внахлёст",
    source="план-график навигации", watermark=WM), 9.0, 4.6)

do("d_slope", ch.slope, dict(
    kick="было и стало", title="Окно навигации по участкам",
    items=[{"label": "восточный", "from": 52, "to": 96, "accent": True},
           {"label": "западный", "from": 88, "to": 121},
           {"label": "северный", "from": 31, "to": 61},
           {"label": "речной", "from": 120, "to": 126}],
    left_label="2016", right_label="2026", unit="дн.",
    note="восточный участок вырос почти вдвое",
    source="сводки ледовой обстановки", watermark=WM), 9.0, 4.6)


def _torn():
    import torn_photo as tp
    P = os.path.expanduser("~/projects/ds-full-1810/images")
    tp.torn_clip(p("d_torn.mp4"), seconds=7.0,
                 old_path=f"{P}/scene_004.jpg", new_path=f"{P}/scene_012.jpg",
                 title="одно и то же место", subtitle="архив и сегодня",
                 year_old="2016", year_new="2026", make_old_archival=True,
                 watermark=WM)


if "d_torn" in (sys.argv[1:] or ["d_torn"]) and (
        sys.argv[1:] or not os.path.exists(p("d_torn.mp4"))):
    _torn()
    print("  d_torn — готово", flush=True)


if "d_poster" in (sys.argv[1:] or ["d_poster"]) and (
        sys.argv[1:] or not os.path.exists(p("d_poster.mp4"))):
    import poster as po
    P = os.path.expanduser("~/projects/ds-full-1810/images")
    po.poster(p("d_poster.jpg"),
              kick="северный маршрут", title="Окно навигации",
              subtitle="Арктика · сезон 2026",
              lead="Маршрут считается проходимым, пока лёд отступает. За десять "
                   "лет окно выросло почти вдвое, и это переписало экономику "
                   "целого плеча.",
              status={"label": "сезон продлён", "color": "red"},
              hero_photo=f"{P}/scene_012.jpg",
              facts=[{"icon": "часы", "label": "окно навигации", "value": "96 дней"},
                     {"icon": "корабль", "label": "проводок за сезон", "value": "67"},
                     {"icon": "груз", "label": "перевалка", "value": "6 400 тыс. т"},
                     {"icon": "снежинка", "label": "ледовый класс", "value": "Arc7"}],
              features=[{"icon": "якорь", "text": "Проводка ледоколом обязательна "
                                                  "на всём восточном плече"},
                        {"icon": "внимание", "text": "Страховая ставка "
                                                     "пересчитывается каждый сезон"},
                        {"icon": "стрелка", "text": "Контейнеровозы дают весь "
                                                    "прирост последних трёх лет"}],
              map_block={"title": "где проходит", "admin": "Россия", "level": "region",
                         "data": {"Мурманская область": 42,
                                  "Архангельская область": 31, "Якутия": 19},
                         "accent": ["Мурманская область"],
                         "note": "три региона держат четыре пятых"},
              chart_block={"title": "динамика", "values": [52, 55, 58, 64, 74, 86, 96],
                           "labels": [2016, 2026], "unit": "дн."},
              bottom="маршрут проходим дольше — ставка меняется быстрее",
              source="по судовым журналам и сводкам ледовой обстановки",
              watermark=WM)
    # плакат теперь ещё и оживает: блоки выезжают, цифры набегают,
    # по карте проходит свет, кривая прочерчивается
    kw = dict(kick="северный маршрут", title="Окно навигации",
              subtitle="Арктика · сезон 2026",
              lead="Маршрут считается проходимым, пока лёд отступает. За десять "
                   "лет окно выросло почти вдвое, и это переписало экономику "
                   "целого плеча.",
              status={"label": "сезон продлён", "color": "red"},
              hero_photo=f"{P}/scene_012.jpg",
              facts=[{"icon": "часы", "label": "окно навигации", "value": "96 дней"},
                     {"icon": "корабль", "label": "проводок за сезон", "value": "67"},
                     {"icon": "груз", "label": "перевалка", "value": "6 400 тыс. т"},
                     {"icon": "снежинка", "label": "ледовый класс", "value": "Arc7"}],
              features=[{"icon": "якорь", "text": "Проводка ледоколом обязательна "
                                                  "на всём восточном плече"},
                        {"icon": "внимание", "text": "Страховая ставка "
                                                     "пересчитывается каждый сезон"},
                        {"icon": "стрелка", "text": "Контейнеровозы дают весь "
                                                    "прирост последних трёх лет"}],
              map_block={"title": "где проходит", "admin": "Россия", "level": "region",
                         "data": {"Мурманская область": 42,
                                  "Архангельская область": 31, "Якутия": 19},
                         "accent": ["Мурманская область"],
                         "note": "три региона держат четыре пятых"},
              chart_block={"title": "динамика", "values": [52, 55, 58, 64, 74, 86, 96],
                           "labels": [2016, 2026], "unit": "дн."},
              bottom="маршрут проходим дольше — ставка меняется быстрее",
              source="по судовым журналам и сводкам ледовой обстановки",
              watermark=WM)
    sc.render_anim(po.poster, kw, 9.0, p("d_poster.mp4"), sfx_out=False,
                   anim_seconds=6.6)
    print("  d_poster — готово", flush=True)


# ЧЕТЫРЕ ДИАГРАММЫ, ДОПИСАННЫЕ 06.11 (потоки, водопад, граф, радар).
# ИХ ДЕМО НАРИСОВАНО В ОБЛАКЕ, а не здесь: на машине пользователя не
# считается ничего (его слово 22.10 и 23.10). Путь — задание в
# `cards/queue/` с видом `charts.<тип>` и `cards_cloud.py --target pyat`,
# один прогон на все четыре, 129 с. Определения ниже оставлены, чтобы
# содержание демо лежало рядом с остальными и его можно было повторить.
do("d_sankey", ch.sankey, dict(
    kick="северный маршрут", title="Куда уходит груз из порта", unit="тыс. т",
    flows=[{"from": "ПОРТ", "to": "МОРЕМ", "value": 420},
           {"from": "ПОРТ", "to": "ЖЕЛЕЗНОЙ ДОРОГОЙ", "value": 160},
           {"from": "ПОРТ", "to": "РЕЧНЫМИ БАРЖАМИ", "value": 90},
           {"from": "МОРЕМ", "to": "ЗАПАДНОЕ НАПРАВЛЕНИЕ", "value": 260},
           {"from": "МОРЕМ", "to": "ВОСТОЧНОЕ НАПРАВЛЕНИЕ", "value": 160,
            "accent": True}],
    note="две трети перевалки уходит морем",
    source="по сводкам портовых операций", watermark=WM), 9.5, 6.0)

do("d_waterfall", ch.waterfall, dict(
    kick="из чего сложилась разница", title="Почему окно навигации выросло",
    unit="дн.",
    start={"label": "БЫЛО В 2016", "value": 52},
    steps=[{"label": "ПОТЕПЛЕНИЕ", "value": 21},
           {"label": "НОВЫЕ ЛЕДОКОЛЫ", "value": 18},
           {"label": "РЕМОНТ ПРОВОДКИ", "value": -9},
           {"label": "ПЕРЕСЧЁТ НОРМЫ", "value": 14, "accent": True}],
    end={"label": "СТАЛО В 2026"},
    note="половину прибавки дали ледоколы",
    source="судовые журналы и сводки ледовой обстановки", watermark=WM), 9.0, 5.6)

do("d_network", ch.network, dict(
    kick="схема перевозки", title="Кто с кем связан на маршруте",
    nodes=[{"id": "op", "label": "ОПЕРАТОР МАРШРУТА", "weight": 10},
           {"id": "port", "label": "ПОРТ ОТПРАВЛЕНИЯ", "weight": 7},
           {"id": "ice", "label": "ЛЕДОКОЛЬНАЯ СЛУЖБА", "weight": 8},
           {"id": "ins", "label": "СТРАХОВЩИК", "weight": 5, "accent": True},
           {"id": "rw", "label": "ЖЕЛЕЗНАЯ ДОРОГА", "weight": 6},
           {"id": "term", "label": "ТЕРМИНАЛ НАЗНАЧЕНИЯ", "weight": 6}],
    links=[{"from": "op", "to": "port", "weight": 6, "label": "фрахт"},
           {"from": "op", "to": "ice", "weight": 9, "label": "проводка"},
           {"from": "op", "to": "ins", "weight": 7, "accent": True, "label": "полис"},
           {"from": "op", "to": "rw", "weight": 4},
           {"from": "port", "to": "rw", "weight": 3},
           {"from": "ice", "to": "term", "weight": 5}],
    note="без ледокольной службы схема не работает",
    source="по договорам перевозки", watermark=WM), 9.0, 5.8)

do("d_radar", ch.radar, dict(
    kick="профиль маршрута", title="Чем северный путь отличается от южного",
    axes=["СРОК ДОСТАВКИ", "СТОИМОСТЬ", "ОКНО НАВИГАЦИИ", "ГЛУБИНЫ",
          "ПОРТОВАЯ БАЗА", "СТРАХОВКА"],
    series=[{"label": "ЮЖНЫЙ ПУТЬ", "values": [55, 70, 95, 80, 90, 75],
             "color": "серый"},
            {"label": "СЕВЕРНЫЙ ПУТЬ", "values": [90, 45, 40, 60, 35, 30],
             "accent": True}],
    note="север быстрее и дешевле, но короче по окну",
    source="сравнение по тарифам и судовым журналам", watermark=WM), 9.0, 5.4)


def poster(key, at=None):
    """Кадр для витрины — из готового клипа, второй отрисовки не нужно."""
    mp4, jpg = p(f"{key}.mp4"), p(f"{key}.jpg")
    if os.path.exists(mp4):
        # scale=out_range=tv: свежий ffmpeg (поставлен 20.10) отказывается
        # писать jpeg из full-range кадра — «Non full-range YUV is non-standard»
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(at or 7.2),
                        "-i", mp4, "-frames:v", "1", "-vf", "scale=out_range=tv",
                        "-q:v", "3", jpg], check=False)


for k in ("d_line", "d_line_log", "d_pie", "d_stack", "d_area", "d_carto",
          "d_bubble", "d_scatter", "d_multiples", "d_funnel", "d_regions",
          "d_heat", "d_tree", "d_gantt", "d_slope", "d_torn",
          "d_sankey", "d_waterfall", "d_network", "d_radar"):
    if not sys.argv[1:] or k in sys.argv[1:]:
        poster(k)
print("всё", flush=True)
