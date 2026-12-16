# -*- coding: utf-8 -*-
"""МОСТ «ГЕОРАДАР → ДИАГРАММЫ»: собирает проверяемые числа ролика в один
файл и даёт диаграммам сверяться с ним.

Зачем. Статьи пишутся в георадаре (таблица GEO2_ARCHIVE_TEST): там лежат
исходные посты, ссылки, замысел автора и правки редакции. Там же —
единственные числа, у которых есть источник. Правило второго сборщика
говорит: нет настоящих чисел с источником — диаграмма не рисуется. До
20.10.2026 это правило держалось только на внимательности: конфиг
диаграммы заполнялся руками, и ничто не мешало поставить «240 тыс. т»,
которых нет ни в одном источнике.

Теперь между досье и диаграммой стоит этот файл:

  1. Вкладка собирает факты ролика как обычно — `facts.md` в папке
     проекта (формат уже сложившийся: строка-факт жирным, под ней
     `src:` со ссылкой и датой) и/или выгрузка листов георадара.
  2. `python3 geo_facts.py <папка проекта>` достаёт оттуда ВСЕ числа с
     их контекстом и источником и пишет `facts.json`.
  3. `charts.py --facts facts.json ...` сверяет каждое число диаграммы
     с этим списком. Не подтверждено — диаграмма не рисуется.

Что считается источником (по убыванию доверия):
  facts.md          — проверенные факты ролика, у каждого свой `src:`;
  *.csv / *.tsv     — выгруженные листы георадара (Archive, Usage,
                      AuthorNotes...), ссылка берётся из колонки
                      original_link, если она есть;
  geo_*.txt / *.md  — любые рабочие выписки из досье.

ГЕОГРАФИЯ ДОСЬЕ — ОТКУДА «ПЛЯСАТЬ» (20.10.2026, слова пользователя).
Досье задаёт не только числа, но и НАПРАВЛЕНИЕ: если в нём названы
Донецкая и Луганская области и сказано про 12-15 миллионов, то это и
есть фундамент картограммы — а Харьковскую с Одесской уже понятно, где
и зачем искать. Поэтому `--entities` вытаскивает из досье все области,
края и страны, какие там упомянуты, показывает, у каких есть числа, а у
каких нет, и `--scaffold` сразу кладёт заготовку конфига диаграммы:
найденное — значениями, ненайденное — пустыми местами со списком того,
что осталось добрать.

Usage:
  python3 geo_facts.py <папка проекта | файл> [--out facts.json]
  python3 geo_facts.py <папка> --check 240 186 131 98
  python3 geo_facts.py <папка> --entities [--admin Украина]
  python3 geo_facts.py <папка> --scaffold cartogram [--admin Украина]
"""
import csv
import glob
import json
import os
import re
import sys

# число: 1 234,5 / 1234.5 / 42% / 1,2 млрд
NUM = re.compile(r"(?<![\w-])(\d{1,3}(?:[   ]\d{3})+|\d+(?:[.,]\d+)?)"
                 r"\s*(%|процент\w*|млрд|млн|тыс\.?|тысяч\w*|миллион\w*|"
                 r"миллиард\w*|руб\w*|долл\w*|евро|км|км²|га|т|тонн\w*|"
                 r"чел\w*|человек|дней|дня|суток|часов|лет|года?)?",
                 re.IGNORECASE)
URL = re.compile(r"https?://\S+")
MULT = {"млрд": 1e9, "миллиард": 1e9, "млн": 1e6, "миллион": 1e6,
        "тыс": 1e3, "тысяч": 1e3}


def _to_float(s):
    s = s.replace(" ", "").replace(" ", "").replace(" ", "")
    s = s.replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return None


def _facts_from_text(text, src_hint="", link_hint=""):
    """Числа из свободного текста. Контекстом берём саму строку: по ней
    человек потом и поймёт, то ли это число он поставил в диаграмму."""
    out = []
    cur_link = link_hint
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        m = URL.search(line)
        if line.lower().startswith("`src:") or line.lower().startswith("src:"):
            # строка-источник относится к предыдущему факту
            if m and out:
                for f in reversed(out):
                    if f["src"]:
                        break
                    f["src"] = m.group(0).rstrip(",.;)")
            cur_link = m.group(0).rstrip(",.;)") if m else cur_link
            continue
        if m:
            cur_link = m.group(0).rstrip(",.;)")
        for num, unit in NUM.findall(line):
            v = _to_float(num)
            if v is None:
                continue
            unit = (unit or "").lower().rstrip(".")
            mult = next((k for k in MULT if unit.startswith(k)), None)
            out.append({
                "value": v,
                "scaled": v * MULT[mult] if mult else v,
                "unit": unit,
                "text": line.strip("*# ")[:220],
                # источник проставит строка `src:` ПОД фактом: раньше сюда
                # попадала «последняя виденная» ссылка, и у второго факта
                # оказывался источник первого
                "src": link_hint,
                "where": src_hint,
            })
    return out


def _facts_from_csv(path):
    out = []
    try:
        with open(path, newline="", encoding="utf-8", errors="replace") as f:
            sample = f.read(4096)
            f.seek(0)
            delim = "\t" if sample.count("\t") > sample.count(",") else ","
            for row in csv.DictReader(f, delimiter=delim):
                link = ""
                for k in ("original_link", "link", "url", "source_url"):
                    if row.get(k):
                        link = str(row[k]).strip()
                        break
                for k, v in row.items():
                    if not v or k in ("original_link", "link", "url"):
                        continue
                    out += _facts_from_text(str(v), os.path.basename(path), link)
    except Exception as e:
        print(f"  {os.path.basename(path)}: не разобрал ({e})", file=sys.stderr)
    return out


def raw_text(target):
    """Весь текст досье одной строкой — для поиска УПОМИНАНИЙ (регион может
    быть назван без единой цифры, и это тоже направление поиска)."""
    chunks = []
    files = []
    if os.path.isdir(target):
        for pat in ("facts.md", "facts*.md", "geo_*.md", "geo_*.txt",
                    "*.csv", "*.tsv", "дос*.md", "dossier*.md"):
            files += sorted(glob.glob(os.path.join(target, pat)))
    else:
        files = [target]
    for p in files:
        try:
            chunks.append(open(p, encoding="utf-8", errors="replace").read())
        except Exception:
            pass
    return "\n".join(chunks)


def collect(target):
    """Все числа ролика с источниками. target — папка проекта или файл."""
    files = []
    if os.path.isdir(target):
        for pat in ("facts.md", "facts*.md", "geo_*.md", "geo_*.txt",
                    "*.csv", "*.tsv", "дос*.md", "dossier*.md"):
            files += sorted(glob.glob(os.path.join(target, pat)))
    else:
        files = [target]
    seen, facts = set(), []
    for p in files:
        if os.path.basename(p) in seen:
            continue
        seen.add(os.path.basename(p))
        if p.lower().endswith((".csv", ".tsv")):
            got = _facts_from_csv(p)
        else:
            got = _facts_from_text(open(p, encoding="utf-8", errors="replace").read(),
                                   os.path.basename(p))
        print(f"  {os.path.basename(p)}: {len(got)} чисел")
        facts += got
    return facts, files


def verify(values, facts, tol=0.001):
    """Какие из чисел диаграммы подтверждены досье. Сверка идёт и по
    самому числу, и по масштабированному (1,2 млрд = 1200000000), чтобы
    «240» в конфиге нашлось в «240 тыс. тонн» текста."""
    res = []
    for v in values:
        hit = None
        for f in facts:
            for cand in (f["value"], f["scaled"]):
                if cand and abs(cand - v) <= max(abs(v) * tol, 0.01):
                    hit = f
                    break
            if hit:
                break
        res.append((v, hit))
    return res


# ---------- география: что названо в досье и чего не хватает ----------

def _geo_names(level="region", admin=None):
    """Названия регионов (или стран) из тех же geojson, по которым рисует
    картограмма — чтобы найденное в досье можно было сразу поставить на
    карту, без ручного перевода названий."""
    here = os.path.dirname(os.path.abspath(__file__))
    sys.path.insert(0, here)
    try:
        import charts as ch
        feats = ch._geo_features(level, admin)
    except Exception as e:
        print("геоданные недоступны:", e, file=sys.stderr)
        return []
    out = []
    for f in feats:
        nm = (f["properties"].get("NAME_RU") or "").strip()
        if nm:
            out.append(nm)
    return out


def _norm_ru(s):
    return re.sub(r"[^а-яёa-z]", "", str(s).lower())


# Падежное окончание прилагательного: «Донецкая» -> «донецк», и тогда
# корень находится и в «Донецкой», и в «Донецкую».
ADJ_END = re.compile(r"(ая|ий|ой|ый|ое|ые|ья|ье|ую|ом|ых)$")
# Родовые слова названия и стороны света: они не опознают регион, а
# «город» внутри «Белгородская» ещё и разрушает корень, если резать не
# по целым словам.
GENERIC = re.compile(r"\b(области?|область|края?|край|республик\w*|"
                     r"автономн\w*|округа?|округ|городов?|города?|город|г|"
                     r"(?:северн|южн|западн|восточн|центральн)"
                     r"(?:ый|ая|ое|ые|ой|ого|ому|ом|ую|ых|ым|ими))\b",
                     re.IGNORECASE)


def _roots_ru(name):
    """Корни названия для поиска в тексте в любом падеже.

    ТРИ ДЕФЕКТА, ПОЙМАННЫЕ ЗАПУСКОМ 06.11 (регион терялся МОЛЧА — ни
    ошибки, ни предупреждения, просто не попадал в найденное):

    1. Корень брался как первые семь букв названия («донецка»), а в
       тексте область стоит в косвенном падеже («в Донецкой области»).
       По Украине мимо шли Донецкая, Одесская, Сумская.
    2. Родовые слова срезались НЕ по целым словам, и «город» выпиливался
       из середины: «Белгородская» -> «Белская» -> корень «белск»,
       «Нижегородская» -> «нижеск». Эти области не находились НИКОГДА.
    3. У составных названий корень брался от первого слова, даже если это
       «Автономная» или «Северная»: «Автономная Республика Крым» давала
       корень «автономная», то есть ловила что угодно, кроме Крыма.

    Поэтому: родовые слова и стороны света режутся по границам слов,
    корень берётся от КАЖДОГО значимого слова (составное название
    находится по любому из них), падежное окончание срезается.
    Названия-существительные (Москва, Киев, Крым) не трогаем: у них
    окончание — часть слова.
    """
    base = GENERIC.sub(" ", str(name))
    words = [w for w in re.split(r"[^а-яёА-ЯЁa-zA-Z]+", base) if w]
    out = []
    for word in words:
        stem = _norm_ru(word)
        if len(stem) > 5 and ADJ_END.search(stem):
            stem = stem[:-2]
        stem = stem[:10]
        # Четыре буквы — обычный порог: короче корень ловит что попало.
        # Исключение — названия, которые САМИ короче: США, ЮАР, Чад. До
        # правки 06.11 они не находились в досье НИКОГДА, а США в новостях
        # называют чаще любой области.
        lim = 3 if len(words) == 1 and len(stem) == len(_norm_ru(word)) else 4
        if len(stem) >= lim and stem not in out:
            out.append(stem)
    return out


def _root_ru(name):
    """Главный корень названия (для сообщений и совместимости)."""
    r = _roots_ru(name)
    return r[0] if r else ""


def entities(facts, level="region", admin=None, text=""):
    """Какие регионы/страны названы в досье и какие числа стоят рядом.

    Совпадение ищем по КОРНЮ названия («Донецкая» находит «Донецкую
    область» в любом падеже), потому что в тексте статьи область почти
    никогда не названа так, как в справочнике.
    """
    names = _geo_names(level, admin)
    roots = {}
    for nm in names:
        for root in _roots_ru(nm):
            roots.setdefault(root, nm)
    found = {}
    for f in facts:
        low = _norm_ru(f["text"])
        for root, nm in roots.items():
            if root in low:
                cur = found.setdefault(nm, {"values": [], "texts": [], "src": set()})
                cur["values"].append(f["value"])
                if f["text"] not in cur["texts"]:
                    cur["texts"].append(f["text"])
                if f["src"]:
                    cur["src"].add(f["src"])
    # УПОМИНАНИЯ БЕЗ ЧИСЕЛ — тоже направление: «Запорожская область названа
    # в плане, численность не приводится» означает, что число надо добрать,
    # а не что области в сюжете нет
    for raw in (text or "").splitlines():
        line = raw.strip()
        if not line:
            continue
        low = _norm_ru(line)
        for root, nm in roots.items():
            if root in low and nm not in found:
                found[nm] = {"values": [], "texts": [line.strip("*# ")[:220]],
                             "src": set()}
    return found, names


def scaffold(kind, found, names, admin=None):
    """Заготовка конфига диаграммы: найденное — значениями, остальное —
    списком того, что осталось добрать (и где искать)."""
    data, todo = {}, []
    for nm, info in sorted(found.items(), key=lambda kv: -max(kv[1]["values"] or [0])):
        vals = [v for v in info["values"] if v]
        data[nm] = max(vals) if vals else None
        if not vals:
            todo.append(nm)
    cfg = {"kick": "по данным досье", "title": "ЗАГОЛОВОК",
           "level": "region" if admin else "country",
           "unit": "", "source": "", "data": {k: v for k, v in data.items() if v}}
    if admin:
        cfg["admin"] = admin
    missing = [n for n in names if n not in data]
    return cfg, todo, missing


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if not args:
        print(__doc__)
        raise SystemExit(1)
    target = args[0]
    out_path = None
    if "--out" in sys.argv:
        out_path = sys.argv[sys.argv.index("--out") + 1]
    elif os.path.isdir(target):
        out_path = os.path.join(target, "facts.json")

    print(f"георадар → факты: {target}")
    facts, files = collect(target)
    if not files:
        print("не нашёл ни facts.md, ни выгрузок георадара — "
              "сначала собери досье (ШАГ 0 скилла)")
        raise SystemExit(1)

    admin = None
    if "--admin" in sys.argv:
        admin = sys.argv[sys.argv.index("--admin") + 1]

    if "--entities" in sys.argv or "--scaffold" in sys.argv:
        # facts.json кладём и в этих режимах: иначе напечатанный ниже
        # следующий шаг («прогнать charts.py --facts») упирался в
        # FileNotFoundError — файла ещё нет (поймано запуском 06.11).
        if out_path:
            json.dump({"source_files": [os.path.basename(f) for f in files],
                       "facts": facts},
                      open(out_path, "w", encoding="utf-8"),
                      ensure_ascii=False, indent=1)
            print(f"числа досье: {len(facts)} -> {out_path}")
        level = "region" if admin else "country"
        found, names = entities(facts, level, admin, raw_text(target))
        if not found:
            print("в досье не нашёл ни одного региона/страны из справочника — "
                  "проверь --admin (страну) или уровень")
            raise SystemExit(2)
        print(f"\nназвано в досье ({level}):")
        for nm, info in sorted(found.items(), key=lambda kv: -max(kv[1]["values"] or [0])):
            vals = sorted({v for v in info["values"] if v})
            head = f"  {nm}: " + (", ".join(f"{v:g}" for v in vals[:6]) if vals else "чисел нет")
            print(head)
            print(f"      «{info['texts'][0][:100]}»")
            for u in list(info["src"])[:1]:
                print(f"      {u}")
        if "--scaffold" in sys.argv:
            kind = sys.argv[sys.argv.index("--scaffold") + 1]
            cfg, todo, missing = scaffold(kind, found, names, admin)
            out = os.path.join(target if os.path.isdir(target) else ".",
                               f"chart_{kind}_scaffold.json")
            json.dump(cfg, open(out, "w", encoding="utf-8"),
                      ensure_ascii=False, indent=1)
            print(f"\nзаготовка: {out}")
            print(f"  с числами из досье: {len(cfg['data'])}")
            if todo:
                print("  названы в досье, но БЕЗ чисел — добрать адресно: "
                      + ", ".join(todo))
            if missing:
                print(f"  в досье не названы вовсе: {len(missing)} "
                      f"(первые: {', '.join(missing[:6])})")
            print("  дальше: дособрать недостающее, вписать unit и source, "
                  "и нарисовать:")
            print(f"    python3 charts.py {kind} {out} <out.mp4> "
                  f"--facts {out_path or target}")
        raise SystemExit(0)

    if "--check" in sys.argv:
        vals = [float(x.replace(",", ".")) for x in args[1:]]
        ok = 0
        for v, hit in verify(vals, facts):
            if hit:
                ok += 1
                print(f"  ✓ {v:g} — {hit['text'][:90]}")
                if hit["src"]:
                    print(f"      {hit['src']}")
            else:
                print(f"  ✗ {v:g} — НЕ НАЙДЕНО в досье")
        print(f"подтверждено {ok} из {len(vals)}")
        raise SystemExit(0 if ok == len(vals) else 2)

    if out_path:
        json.dump({"source_files": [os.path.basename(f) for f in files],
                   "facts": facts},
                  open(out_path, "w", encoding="utf-8"),
                  ensure_ascii=False, indent=1)
        print(f"всего чисел: {len(facts)} -> {out_path}")
        srcs = {f["src"] for f in facts if f["src"]}
        print(f"источников со ссылкой: {len(srcs)}")


if __name__ == "__main__":
    main()
