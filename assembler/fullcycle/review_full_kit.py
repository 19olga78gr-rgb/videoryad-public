# -*- coding: utf-8 -*-
"""ДАШБОРД ПОЛНОГО КОМПЛЕКТА: 62 сцены, у каждой свой элемент арсенала.

Отличие от `review_fullcycle.py`: здесь НИЧЕГО не рисуется. Превью — это
готовые клипы, пришедшие из облака, а на машине пользователя не считается
ничего (его слово 22.10 и 23.10). Дашборд только показывает и запоминает
решения.

    python3 review_full_kit.py <scenes.json> <plan.json> [порт]

`plan.json` — раскладка: по строке на сцену, с номером элемента арсенала,
названием, пояснением и переходом к следующей сцене. Решения (✓/✕ и
заметка) дашборд пишет в тот же файл.
"""
import http.server
import json
import os
import socket
import sys
import urllib.parse

W_COLS = 2


def free_port(start):
    for p in range(start, start + 40):
        s = socket.socket()
        try:
            s.bind(("0.0.0.0", p))
            s.close()
            return p
        except OSError:
            s.close()
    return start


def load(path):
    return json.load(open(path, encoding="utf-8"))


def asset(sid):
    for e in ("mp4", "mov"):
        p = f"images/scene_{sid:03d}.{e}"
        if os.path.exists(p):
            return p, "video"
    for e in ("jpg", "jpeg", "png", "webp"):
        p = f"images/scene_{sid:03d}.{e}"
        if os.path.exists(p):
            return p, "photo"
    return None, None


CSS = """
*{box-sizing:border-box}
body{margin:0;background:#0d0d0f;color:#e8e8ea;
 font:15px/1.5 -apple-system,Segoe UI,Roboto,sans-serif}
header{position:sticky;top:0;z-index:5;background:#121216;border-bottom:1px solid #26262b;
 padding:14px 22px}
h1{margin:0;font-size:19px}
.sub{color:#8b8b94;font-size:13px;margin-top:4px}
.summary{max-width:1180px;margin:18px auto 26px;padding:0 18px}
.sum{width:100%;border-collapse:collapse;font-size:13px}
.sum th{text-align:left;padding:7px 10px;border-bottom:1px solid #2b2d31;
  color:#8c8c94;font-weight:400;font-size:11px;letter-spacing:.1em;text-transform:uppercase}
.sum td{padding:6px 10px;border-bottom:1px solid #1e2023;vertical-align:top}
.sum tr.ok .t-v{color:#5fcf8a}.sum tr.no .t-v{color:#e2615f}.sum tr.wait .t-v{color:#EABD23}
.sum tr.ok{background:rgba(47,125,79,.10)}
.sum tr.no{background:rgba(185,37,38,.12)}
.sum tr.wait{background:rgba(234,189,35,.08)}
.sum .t-no{color:#EABD23;font-weight:700;white-space:nowrap}
.sum .t-sid a{color:#cfcfd6;text-decoration:none;font-weight:600}
.sum .t-du,.sum .t-tr{color:#8c8c94;white-space:nowrap}
.kpi{display:flex;gap:22px;margin-top:10px;font-size:13px;color:#a9a9b2}
.kpi b{color:#EABD23;font-size:17px;margin-right:5px}
main{padding:20px 22px 80px;display:grid;gap:18px;
 grid-template-columns:repeat(2,minmax(0,1fr))}
@media(max-width:860px){main{grid-template-columns:1fr}}
.sc{content-visibility:auto;contain-intrinsic-size:360px 520px;
 background:#15151a;border:1px solid #26262b;border-radius:10px;overflow:hidden}
.sc.ok{border-color:#2f6b34}
.sc.no{border-color:#7a2a2a}
.sc video,.sc img{width:100%;display:block;aspect-ratio:16/9;background:#000;object-fit:cover}
.bar{display:flex;align-items:center;gap:9px;padding:10px 12px;border-bottom:1px solid #222228}
.no{min-width:32px;padding:3px 7px;border-radius:5px;background:#EABD23;color:#14141a;
 font:700 13px/1.2 ui-monospace,monospace;text-align:center}
.sid{color:#6f6f78;font:12px ui-monospace,monospace}
.nm{font-weight:600}
.body{padding:11px 13px 14px}
.txt{color:#9a9aa2;font-size:13px;max-height:66px;overflow:auto}
.why{margin-top:8px;color:#c8c8d0;font-size:13px}
.tr{margin-top:8px;color:#7fb6d6;font-size:12px}
.btns{display:flex;gap:8px;margin-top:11px}
button{background:#1e1e24;color:#d8d8de;border:1px solid #32323a;border-radius:7px;
 padding:7px 13px;font-size:13px;cursor:pointer}
button.y:hover{background:#1e3a20;border-color:#2f6b34}
button.n:hover{background:#3a1e1e;border-color:#7a2a2a}
input{flex:1;background:#101014;color:#e8e8ea;border:1px solid #2c2c33;border-radius:7px;
 padding:7px 10px;font-size:13px}
.stub{aspect-ratio:16/9;display:flex;align-items:center;justify-content:center;
 background:#1a1a1f;color:#7a2a2a;font-size:13px}
"""

JS = """
function load(el){if(el&&!el.getAttribute('src')&&el.dataset.src){
 el.setAttribute('src',el.dataset.src);if(el.tagName==='VIDEO'){el.load()}}}
function unload(el){if(el&&el.getAttribute('src')){
 if(el.tagName==='VIDEO'){el.pause()}el.removeAttribute('src');
 if(el.tagName==='VIDEO'){el.load()}}}
document.addEventListener('DOMContentLoaded',()=>{
 const io=new IntersectionObserver(es=>es.forEach(e=>{
  const v=e.target.querySelector('video,img');
  if(e.isIntersecting){load(v)}else{unload(v)}}),{rootMargin:'700px 0px'});
 document.querySelectorAll('.sc').forEach(c=>io.observe(c));});
async function mark(sid,v){
 const n=document.getElementById('n'+sid);
 await fetch('/mark?scene='+sid+'&v='+v+'&note='+encodeURIComponent(n?n.value:''),
  {method:'POST'});
 const c=document.getElementById('s'+sid);
 c.classList.remove('ok','no');if(v==='ok'){c.classList.add('ok')}
 else if(v==='no'){c.classList.add('no')}}
"""


def page(scenes, plan):
    by = {int(p["scene"]): p for p in plan["items"]}
    txt = {int(s["id"]): s.get("text", "") for s in scenes}
    dur = {int(s["id"]): s.get("duration_sec", 0) for s in scenes}
    ok = sum(1 for p in plan["items"] if p.get("mark") == "ok")
    no = sum(1 for p in plan["items"] if p.get("mark") == "no")
    used = len({p.get("no") for p in plan["items"] if p.get("no")})
    o = ["<!doctype html><meta charset='utf-8'>",
         "<meta name='viewport' content='width=device-width,initial-scale=1'>",
         f"<title>{html_esc(plan.get('title','полный комплект'))}</title>",
         f"<style>{CSS}</style><script>{JS}</script>",
         "<header>",
         f"<h1>{html_esc(plan.get('title','ПОЛНЫЙ КОМПЛЕКТ АРСЕНАЛА'))}</h1>",
         f"<div class='sub'>{html_esc(plan.get('sub',''))}</div>",
         f"<div class='kpi'><div><b>{len(scenes)}</b>сцен</div>"
         f"<div><b>{used}</b>элементов арсенала</div>"
         f"<div><b>{ok}</b>принято</div><div><b>{no}</b>на переделку</div></div>",
         # СВОДНАЯ ТАБЛИЦА ПО СЦЕНАМ — ВВЕРХУ, ДО КАРТОЧЕК (28.10, прямое
         # слово пользователя: «там таблица была, там таблицу потом выводили,
         # какие зелёные, какие красные, мы утверждали; сцена номер один,
         # сцена номер два, каждой карточке номер жёлтым цветиком»). Карточки
         # ниже остаются как были — таблица это оглавление и сводка решений
         # сразу, без прокрутки шестидесяти сцен.
         "</header>",
         "<section class='summary'><table class='sum'>",
         "<thead><tr><th>сцена</th><th>№</th><th>элемент</th>"
         "<th>длит.</th><th>переход</th><th>решение</th></tr></thead><tbody>",
         *[(lambda _s, _p: (
             "<tr class='{cls}'><td class='t-sid'><a href='#s{sid}'>{sid}</a></td>"
             "<td class='t-no'>{no}</td><td class='t-nm'>{nm}</td>"
             "<td class='t-du'>{du}</td><td class='t-tr'>{tr}</td>"
             "<td class='t-v'>{v}</td></tr>").format(
                 cls=("ok" if _p.get("mark") == "ok" else
                      ("no" if _p.get("mark") == "no" else "wait")),
                 sid=int(_s["id"]),
                 no=html_esc(str(_p.get("no", "—"))),
                 nm=html_esc(str(_p.get("name", "—"))),
                 du=("%.1f с" % float(_s.get("duration_sec") or 0)),
                 tr=html_esc(str(_p.get("transition", "—"))),
                 v=("принято" if _p.get("mark") == "ok" else
                    ("НА ПЕРЕДЕЛКУ" if _p.get("mark") == "no" else "ждёт")),
             ))(s_, by.get(int(s_["id"]), {})) for s_ in scenes],
         "</tbody></table></section>",
         "<main>"]
    for s in scenes:
        sid = int(s["id"])
        p = by.get(sid, {})
        src, kind = asset(sid)
        cls = "sc" + (" ok" if p.get("mark") == "ok" else " no" if p.get("mark") == "no" else "")
        o.append(f"<div class='{cls}' id='s{sid}'>")
        o.append(f"<div class='bar'><span class='no'>{p.get('no','—')}</span>"
                 f"<span class='nm'>{html_esc(p.get('name','без элемента'))}</span>"
                 f"<span class='sid'>сцена {sid} · {dur.get(sid,0):.1f}с</span></div>")
        if kind == "video":
            o.append(f"<video data-src='{src}' muted loop playsinline preload='none' "
                     "controls></video>")
        elif kind == "photo":
            o.append(f"<img data-src='{src}' loading='lazy' decoding='async'>")
        else:
            o.append("<div class='stub'>клипа нет — элемент не отрисован</div>")
        o.append("<div class='body'>")
        o.append(f"<div class='txt'>{html_esc(txt.get(sid,''))}</div>")
        if p.get("why"):
            o.append(f"<div class='why'>{html_esc(p['why'])}</div>")
        if p.get("transition"):
            o.append(f"<div class='tr'>переход к следующей: {html_esc(p['transition'])}</div>")
        o.append(f"<div class='btns'><button class='y' onclick=\"mark({sid},'ok')\">✓ беру"
                 f"</button><button class='n' onclick=\"mark({sid},'no')\">✕ переделать</button>"
                 f"<input id='n{sid}' placeholder='что поправить' "
                 f"value='{html_esc(p.get('note',''))}'></div>")
        o.append("</div></div>")
    o.append("</main>")
    return "".join(o)


def html_esc(s):
    return (str(s).replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace("'", "&#39;"))


def main():
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    scenes_path, plan_path = sys.argv[1], sys.argv[2]
    port = free_port(int(sys.argv[3]) if len(sys.argv) > 3 else 8793)
    data = load(scenes_path)
    scenes = data["scenes"] if isinstance(data, dict) else data

    class H(http.server.SimpleHTTPRequestHandler):
        def do_GET(self):
            if self.path.split("?")[0] in ("/", "/review.html"):
                body = page(scenes, load(plan_path)).encode()
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
            super().do_GET()

        def do_POST(self):
            q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            if self.path.startswith("/mark"):
                plan = load(plan_path)
                sid = int(q.get("scene", ["0"])[0])
                for it in plan["items"]:
                    if int(it["scene"]) == sid:
                        it["mark"] = q.get("v", [""])[0]
                        it["note"] = q.get("note", [""])[0]
                json.dump(plan, open(plan_path, "w", encoding="utf-8"),
                          ensure_ascii=False, indent=1)
                self.send_response(204)
                self.end_headers()
                return
            self.send_response(404)
            self.end_headers()

        def log_message(self, *a):
            pass

    print(f"дашборд полного комплекта: http://localhost:{port}/review.html  "
          f"({os.path.basename(os.getcwd())})", flush=True)
    http.server.ThreadingHTTPServer(("0.0.0.0", port), H).serve_forever()


if __name__ == "__main__":
    main()
