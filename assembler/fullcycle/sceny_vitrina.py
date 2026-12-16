# -*- coding: utf-8 -*-
"""ВИТРИНА НОВЫХ СЦЕН: собирает страницу с ГОТОВЫМИ КЛИПАМИ.

Он смотрит КЛИПЫ, а не код и не описание (прямое правило задания). Страница
самодостаточна: кладётся на `D:` и открывается двойным щелчком без WSL.

    python3 sceny_vitrina.py            # собрать и положить на D:
"""
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

КЛИПЫ = os.path.join(HERE, "sceny_demo")
НА_ДИСК = "/mnt/d/YouTube/ПРОТОТИПЫ/НОВЫЕ-КАРТОЧКИ"

# вид → (номер, имя, что закрывает, что на входе, зачем, сколько сцен)
ОПИСАНИЕ = [
    ("tribuna", "1", "ТРИБУНА-СИЛУЭТ",
     "сцену про человека, чьего кадра нет",
     "фраза сцены + должность на момент события",
     "сегодня ненайденный портрет — круг правок на каждом ролике; "
     "силуэт в контровом свете портретного сходства не изображает. "
     "ПРИНЯТ 13.11, наезд ускорен по его правке",
     "2-3 сцены"),
    ("prohod", "2", "ДЛИННЫЙ ПРОХОД",
     "целый абзац: 3-5 сцен ОДНИМ клипом",
     "фраза сцены + 3-5 коротких тезисов",
     "главный вид по скорости: камера едет 32 секунды, тезисы "
     "проявляются по одному и гаснут до края кадра. ПРИНЯТ 13.11: "
     "скорость поднята, зал посветлел по его правке",
     "3-5 сцен"),
    ("relsy", "3", "ХРОНОЛЕНТА-РЕЛЬС",
     "абзац «как это развивалось»",
     "перечень событий СЛОВАМИ, без дат и чисел",
     "вехи встают из положения лёжа, пока камера едет вдоль ленты; "
     "цифр не требует вовсе",
     "3-5 сцен"),
    ("kreslo", "4", "ПУСТОЕ КРЕСЛО",
     "«его там не было», «решили без него», «место свободно»",
     "фраза сцены + должность на табличке",
     "такие сцены сейчас иллюстрируются чем попало — чаще чужим "
     "залом заседаний",
     "2-3 сцены"),
    ("mehanizm", "5", "СХЕМА-МЕХАНИЗМ",
     "кто на кого нажимает",
     "пары «кто → на кого», словами",
     "не граф связей, а механика: на кого давят — тот приседает, "
     "по стреле бежит сгусток усилия",
     "2-4 сцены"),
    ("prolog", "6", "ТИТР-ПРОЛОГ",
     "первые 3-6 секунд ролика",
     "заголовок темы",
     "снимает требование видео-лида на первой сцене — сейчас именно "
     "оно держит начало ролика",
     "1 сцена"),
    ("repliki", "7", "СТЕНА РЕПЛИК",
     "сцену «все отреагировали» вместо шести цитат подряд",
     "4-6 строк «КТО | что сказал»",
     "плитки выезжают мозаикой и подсвечиваются по очереди; лиц на них "
     "нет — портрета вид не требует, в этом и смысл",
     "2-3 сцены"),
    ("lenta", "8", "ЛЕНТА АГЕНТСТВ",
     "«сообщают агентства», «появились сообщения»",
     "4-5 коротких сообщений",
     "терминал: бегущая строка сверху, сообщения печатаются снизу вверх. "
     "ВРЕМЕНИ ЦИФРАМИ НЕТ — только «только что», «минуту назад»: числа в "
     "кадре это всегда повод соврать",
     "2-4 сцены"),
    ("globus", "9", "ГЛОБУС-КАРТА",
     "«решают в Берлине и Париже», «под ударом весь регион»",
     "название страны или региона СЛОВОМ, без координат",
     "ПЕРЕДЕЛАН по его правке 13.11: на шаре настоящая суша, названная "
     "страна подсвечивается цветом канала по имени по-русски; страны в "
     "названии нет — подсвечивается сектор поверх карты",
     "2-3 сцены"),
    ("pechat", "10", "ПЕЧАТЬ И ПОДПИСЬ КРУПНО",
     "«подписали», «утвердили», «отказались подписывать»",
     "фраза сцены + слово в оттиске",
     "не лоскут бумаги с цитатой: макро бланка, перо ведёт подпись, "
     "сверху ложится оттиск с неровной краской",
     "2-3 сцены"),
]

HTML = """<!doctype html>
<html lang="ru"><head><meta charset="utf-8">
<title>НОВЫЕ СЦЕНЫ · десять видов без единого найденного кадра</title>
<style>
 :root{--acc:#4a90e2;--zol:#e0b33a}
 *{box-sizing:border-box}
 body{margin:0;background:#0b0b0d;color:#e8e9ec;
      font:16px/1.55 "Segoe UI",system-ui,sans-serif}
 .wrap{max-width:1180px;margin:0 auto;padding:34px 20px 80px}
 h1{font-size:30px;margin:0 0 6px;letter-spacing:.2px}
 .sub{color:#9aa0a8;margin:0 0 26px}
 .zachem{background:#141418;border-left:4px solid var(--acc);
         padding:16px 20px;margin:0 0 30px;border-radius:3px}
 .zachem b{color:#fff}
 .zachem ul{margin:8px 0 0;padding-left:20px;color:#c3c7cd}
 .card{background:#121216;border:1px solid #1e1f25;border-radius:5px;
       margin:0 0 30px;overflow:hidden}
 .card h2{font-size:21px;margin:0;padding:16px 20px 12px;
          border-bottom:1px solid #1e1f25}
 .card h2 span.n{display:inline-block;min-width:30px;height:30px;
          line-height:30px;text-align:center;background:var(--zol);
          color:#141414;font-weight:800;border-radius:3px;margin-right:12px}
 .card h2 small{color:#8e949c;font-weight:400;font-size:14px;margin-left:10px}
 video{display:block;width:100%;background:#000}
 .fakty{display:grid;grid-template-columns:1fr 1fr;gap:0}
 .fakty div{padding:14px 20px;border-top:1px solid #1e1f25}
 .fakty div:nth-child(odd){border-right:1px solid #1e1f25}
 .fakty b{display:block;color:#8e949c;font-size:12px;letter-spacing:1px;
          text-transform:uppercase;margin-bottom:4px;font-weight:600}
 .gamma{padding:14px 20px;border-top:1px solid #1e1f25;color:#c3c7cd}
 .gamma b{color:var(--zol)}
 code{background:#1b1c21;padding:2px 7px;border-radius:3px;
      font:13px/1.5 Consolas,monospace;color:#cfd3d9}
 .net{padding:40px 20px;text-align:center;color:#6f757d}
 footer{color:#6f757d;font-size:13px;margin-top:40px;
         border-top:1px solid #1e1f25;padding-top:18px}
</style></head><body><div class="wrap">
<h1>НОВЫЕ СЦЕНЫ — десять видов без единого найденного кадра</h1>
<p class="sub">Разработка 13.11.2026. Каждый клип ниже нарисован кодом
целиком: ни фотографий, ни стока, ни поиска.</p>
<div class="zachem">
 <b>Зачем это заведено.</b> Дашборд собирается два часа, а карточка сегодня
 закрывает ОДНУ сцену из 60-77 — и почти всегда просит найденный кадр,
 который ищется тем же поиском, что и базовые сцены.
 <ul>
  <li><b>ни одного найденного кадра</b> — рисуется целиком кодом;</li>
  <li><b>один клип на 2-5 сцен подряд</b> — 16-32 секунды непрерывного
      движения камеры, а не одна сцена;</li>
  <li><b>никакой точности</b> — ни чисел, ни областей, ни портретного
      сходства. Вход — слова сценария.</li>
 </ul>
</div>
__КАРТОЧКИ__
<footer>Гамма приходит по каналу из <code>palitra.py</code> сама: ПЛАНЕТА —
сталь, «5 МИНУТ» — золото. Цена кадра 0,14-0,27 с; клип на 32 с считается в
облаке на одной машине около двух с половиной минут, на машине пользователя
не считается ничего.<br>
Это КАНДИДАТЫ. В обязательный набор заводится только то, что одобрено по
клипу.</footer>
</div></body></html>
"""


def собрать():
    куски = []
    for ключ, n, имя, закрывает, вход, зачем, сцен in ОПИСАНИЕ:
        mp4 = "%s.mp4" % ключ
        есть = os.path.exists(os.path.join(КЛИПЫ, mp4))
        видео = ('<video src="%s" poster="%s.jpg" autoplay loop muted '
                 'playsinline></video>' % (mp4, ключ)) if есть else \
                '<div class="net">клип ещё не приехал из облака</div>'
        гамма = ""
        if os.path.exists(os.path.join(КЛИПЫ, "%s-5min.mp4" % ключ)):
            гамма = ('<div class="gamma"><b>тот же вид в гамме «5 МИНУТ»</b>'
                     ' — гамма приходит по каналу сама, проверено кадром:'
                     '<video src="%s-5min.mp4" autoplay loop muted '
                     'playsinline poster="%s-5min.jpg" '
                     'style="margin-top:10px"></video></div>' % (ключ, ключ))
        куски.append(
            '<div class="card"><h2><span class="n">%s</span>%s'
            '<small>card:%s · %s</small></h2>%s'
            '<div class="fakty">'
            '<div><b>что закрывает</b>%s</div>'
            '<div><b>что на входе</b>%s</div>'
            '<div><b>найденных кадров нужно</b>ни одного</div>'
            '<div><b>зачем</b>%s</div>'
            '</div>%s</div>'
            % (n, имя, ключ, сцен, видео, закрывает, вход, зачем, гамма))
    return HTML.replace("__КАРТОЧКИ__", "\n".join(куски))


def main():
    страница = собрать()
    открыть = os.path.join(КЛИПЫ, "index.html")
    os.makedirs(КЛИПЫ, exist_ok=True)
    open(открыть, "w", encoding="utf-8").write(страница)
    print("страница собрана: %s" % открыть)
    if os.path.isdir(os.path.dirname(НА_ДИСК)) or True:
        try:
            os.makedirs(НА_ДИСК, exist_ok=True)
            n = 0
            for f in sorted(os.listdir(КЛИПЫ)):
                if f.endswith((".mp4", ".jpg", ".html")):
                    shutil.copy2(os.path.join(КЛИПЫ, f),
                                 os.path.join(НА_ДИСК, f))
                    n += 1
            print("на диск уложено файлов: %d → %s\\index.html"
                  % (n, НА_ДИСК.replace("/mnt/d", "D:").replace("/", "\\")))
        except OSError as e:
            print("на диск не уложилось: %s" % e, file=sys.stderr)


if __name__ == "__main__":
    main()
