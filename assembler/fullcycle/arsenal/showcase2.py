#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ВИТРИНА АРСЕНАЛА: всё, что умеют три сборщика, а не срез по одному ролику.

Читает catalog.json (описания) и папку elements/ (демо-примеры),
собирает одну страницу и поднимает её на первом свободном порту.

    python3 showcase2.py [порт]
"""
import html
import http.server
import json
import os
import re
import socketserver
import sys

# витрина живёт в скилле, а примеры — в рабочей папке, откуда её запустили
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.getcwd()
CATALOG = (os.path.join(ROOT, "catalog.json") if os.path.exists(
    os.path.join(ROOT, "catalog.json")) else os.path.join(HERE, "catalog.json"))

CSS = """
*{box-sizing:border-box}
body{margin:0;background:#0b0b0c;color:#e8e8e8;
 font:15px/1.55 'Roboto Condensed',system-ui,sans-serif}
a{color:#EABD23}
header{padding:40px 40px 24px;border-bottom:1px solid #222}
h1{margin:0 0 6px;font-size:36px;letter-spacing:.5px}
.sub{color:#8d8d92}
.kpi{margin-top:18px;display:flex;gap:30px;flex-wrap:wrap}
.kpi div{font-size:13px;color:#8d8d92}
.kpi b{display:block;font-size:27px;color:#EABD23}
nav{position:sticky;top:0;z-index:9;background:#0f0f10ee;backdrop-filter:blur(6px);
 padding:12px 40px;border-bottom:1px solid #222;display:flex;gap:8px;flex-wrap:wrap}
nav a{color:#9a9aa0;text-decoration:none;font-size:13px;border:1px solid #2a2a2d;
 padding:4px 11px;border-radius:14px}
nav a:hover{color:#EABD23;border-color:#4a4a4e}
section{padding:34px 40px;border-bottom:1px solid #1a1a1b}
h2{margin:0 0 6px;font-size:24px}
h2 i{font-style:normal;color:#B92526;margin-right:10px}
.lead{color:#9a9aa0;max-width:880px;margin:0 0 22px}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(340px,1fr));gap:20px}
.card{content-visibility:auto;contain-intrinsic-size:320px 430px;background:#141415;border:1px solid #242426;border-radius:8px;overflow:hidden;
 display:flex;flex-direction:column}
.play{display:flex;align-items:center;gap:10px;padding:10px 12px;background:#15151a;
 border-top:1px solid #26262c}
.pbtn{background:#b92526;color:#fff;border:0;border-radius:7px;padding:9px 16px;
 font:600 14px/1 inherit;cursor:pointer}
.pbtn:hover{background:#d32b2c}
.pname{color:#8b8b94;font:12px/1 ui-monospace,monospace}
.no{display:inline-block;min-width:30px;margin-right:9px;padding:2px 6px;border-radius:5px;background:#EABD23;color:#14141a;font:700 13px/1.2 ui-monospace,monospace;text-align:center;vertical-align:2px}
.card img,.card video{width:100%;display:block;background:#000;aspect-ratio:16/9;
 object-fit:cover}
.card.tall img{aspect-ratio:2/3;object-fit:contain;background:#0b0b0c}
.body{padding:12px 14px;flex:1;display:flex;flex-direction:column;gap:7px}
.body h3{margin:0;font-size:16px;color:#e8e8e8}
.body p{margin:0;font-size:13px;color:#9a9aa0}
.vars{display:flex;flex-wrap:wrap;gap:5px;margin-top:2px}
.vars span{font-size:11px;color:#c9c9cf;background:#1e1e20;border:1px solid #2c2c2f;
 padding:2px 7px;border-radius:10px}
.cmd{font:12px/1.4 ui-monospace,monospace;color:#6f7a86;background:#101011;
 border:1px solid #1e1e20;border-radius:5px;padding:7px 9px;overflow-x:auto;
 white-space:pre}
.tabs{display:flex;gap:6px;padding:9px 14px 0}
.tabs button{flex:1;background:#1c1c1e;border:1px solid #2a2a2d;color:#9a9aa0;
 padding:5px;font:inherit;font-size:12px;border-radius:4px;cursor:pointer}
.tabs button.on{background:#2a2a2d;color:#EABD23;border-color:#3a3a3e}
.tabs button.full{flex:0 0 42px;font-size:15px;line-height:1}
.lb{position:fixed;inset:0;background:#000000ee;z-index:99;display:none;
 align-items:center;justify-content:center;flex-direction:column;gap:10px}
.lb.on{display:flex}
.lb video,.lb img{max-width:96vw;max-height:88vh;background:#000}
.lb .bar{display:flex;gap:14px;align-items:center;color:#9a9aa0;font-size:13px}
.lb .bar b{color:#e8e8e8;font-weight:600}
.lb .bar a,.lb .bar button{color:#EABD23;background:none;border:1px solid #4a4a4e;
 border-radius:13px;padding:3px 12px;font:inherit;font-size:12px;cursor:pointer;
 text-decoration:none}
.tool{background:#121213;border:1px solid #202022;border-radius:7px;padding:13px 15px}
.tool b{color:#d8d8dc;font-size:15px}
.tool p{margin:5px 0 0;font-size:13px;color:#90909a}
.tag{font-size:11px;padding:2px 7px;border-radius:9px;margin-left:8px}
.new{font-size:10px;letter-spacing:.8px;padding:2px 7px;border-radius:9px;
 background:#3a2a0c;color:#EABD23;border:1px solid #6a4f12;margin-left:8px;
 vertical-align:2px}
.card.isnew{border-color:#4a3a14}
.screen{background:#2a1f12;color:#EABD23;border:1px solid #4a3a1c}
.work{background:#16202a;color:#7fb6d6;border:1px solid #244056}
footer{padding:30px 40px 70px;color:#6d6d72;font-size:13px}
@media(max-width:560px){header,section,footer,nav{padding-left:16px;padding-right:16px}}
"""

JS = r"""
function lb(src,name){
 const box=document.getElementById('lb');
 const base=String(src).split('?')[0];
 const isv=/\.(mp4|webm)$/i.test(base);
 box.querySelector('.media').innerHTML = isv
  ? `<video src="${src}" autoplay loop controls playsinline></video>`
  : `<img src="${src}">`;
 box.querySelector('.nm').textContent=name;
 box.querySelector('.open').href=src;
 box.classList.add('on');
}
function lbx(){const b=document.getElementById('lb');
 b.classList.remove('on');b.querySelector('.media').innerHTML='';}
document.addEventListener('keydown',e=>{if(e.key==='Escape')lbx();});
function sw(b,m){const c=b.closest('.card');
 c.querySelectorAll('.tabs button').forEach(x=>x.classList.remove('on'));b.classList.add('on');
 const i=c.querySelector('img'),v=c.querySelector('video');if(!v)return;
 if(m==='v'){if(i)i.style.display='none';v.style.display='block';load(v);v.play()}
 else{v.pause();v.style.display='none';if(i)i.style.display='block'}}
window.__curA=null;window.__curB=null;
window.pl=function(id,b){var a=document.getElementById(id);if(!a){return}
 if(window.__curA&&window.__curA!==a){window.__curA.pause();window.__curA.currentTime=0;
  if(window.__curB){window.__curB.textContent='\u25B6 послушать'}}
 if(a.paused){var p=a.play();if(p&&p.catch){p.catch(function(e){b.textContent='нет звука: '+e.name})}
  b.textContent='\u25A0 стоп';window.__curA=a;window.__curB=b;
  a.onended=function(){b.textContent='\u25B6 послушать';window.__curA=null;window.__curB=null}}
 else{a.pause();a.currentTime=0;b.textContent='\u25B6 послушать';window.__curA=null;window.__curB=null}};
function load(el){if(el&&!el.getAttribute('src')&&el.dataset.src){
 el.setAttribute('src',el.dataset.src);if(el.tagName==='VIDEO'){el.load()}}}
function unload(el){if(el&&el.getAttribute('src')){
 if(el.tagName==='VIDEO'){el.pause()}el.removeAttribute('src');
 if(el.tagName==='VIDEO'){el.load()}}}
document.addEventListener('DOMContentLoaded',()=>{
 // ближняя зона: карточка на подходе — грузим; уехала далеко — выгружаем
 const near=new IntersectionObserver(es=>es.forEach(e=>{
  const i=e.target.querySelector('img'),v=e.target.querySelector('video');
  if(e.isIntersecting){load(i);if(v&&v.style.display==='block'){load(v)}}
  else{unload(i);unload(v)}}),{rootMargin:'600px 0px',threshold:0});
 const play=new IntersectionObserver(es=>es.forEach(e=>{
  const v=e.target.querySelector('video');
  if(v&&v.style.display==='block'){if(e.isIntersecting){load(v);v.play()}else{v.pause()}}}),
  {threshold:.25});
 document.querySelectorAll('.card').forEach(c=>{near.observe(c);play.observe(c)});});
"""


def _ver(rel):
    """?v=<время файла> — иначе браузер показывает СТАРУЮ картинку из кэша:
    имена демо не меняются, и обновлённый пример просто не виден
    (поймано 20.10: пользователь видел прежнее вертикальное фото)."""
    try:
        return f"{rel}?v={int(os.path.getmtime(os.path.join(ROOT, rel)))}"
    except OSError:
        return rel


def card(it):
    key = it.get("demo")
    jpg = f"elements/{key}.jpg" if key else None
    mp4 = f"elements/{key}.mp4" if key else None
    has_j = jpg and os.path.exists(os.path.join(ROOT, jpg))
    has_v = mp4 and os.path.exists(os.path.join(ROOT, mp4))
    if has_j:
        jpg = _ver(jpg)
    if has_v:
        mp4 = _ver(mp4)
    cls = "card tall" if it.get("tall") else "card"
    if it.get("new"):
        cls += " isnew"
    o = [f"<div class='{cls}'>"]
    # ПАМЯТЬ БРАУЗЕРА (user, 23.10: «дашборд арсенала держит очень много
    # оперативки»). 91 превью по 1920×1080 — это 0,75 ГБ распакованных
    # пикселей, если держать их все. Поэтому src подставляется при входе в
    # видимую область и СНИМАЕТСЯ, когда карточка уехала: в памяти живут
    # только те, что на экране.
    if has_j:
        o.append(f"<img data-src='{jpg}' loading='lazy' decoding='async'>")
    if has_v:
        o.append(f"<video data-src='{mp4}' muted loop playsinline preload='none' "
                 f"style='display:{'none' if has_j else 'block'}'></video>")
    if has_j and has_v:
        o.append("<div class='tabs'><button class='on' onclick='sw(this,\"i\")'>кадр"
                 "</button><button onclick='sw(this,\"v\")'>в движении</button>"
                 f"<button class='full' title='во весь экран' "
                 f"onclick='lb(\"{mp4}\",\"{html.escape(it['name'])}\")'>⛶</button></div>")
    elif has_v:
        o.append("<div class='tabs'>"
                 f"<button class='full' style='flex:1' "
                 f"onclick='lb(\"{mp4}\",\"{html.escape(it['name'])}\")'>⛶ во весь экран"
                 "</button></div>")
    elif has_j:
        o.append("<div class='tabs'>"
                 f"<button class='full' style='flex:1' "
                 f"onclick='lb(\"{jpg}\",\"{html.escape(it['name'])}\")'>⛶ во весь экран"
                 "</button></div>")
    # ЗВУК СЛУШАЕТСЯ ПРЯМО ЗДЕСЬ (user, 21.10: «сделай кнопочку, чтобы я мог
    # их прослушивать»). Видео-превью для этого не годится: его надо ждать,
    # а звуков дюжина и их нужно быстро перебрать и отбраковать.
    au = it.get("audio")
    if au and os.path.exists(os.path.join(ROOT, "sfx", au)):
        aid = "au_" + re.sub(r"[^a-z0-9]+", "", au.lower())
        o.append(f"<div class='play'><audio id='{aid}' src='sfx/{au}' preload='none'></audio>"
                 f"<button class='pbtn' onclick='pl(\"{aid}\",this)'>▶ послушать</button>"
                 f"<span class='pname'>{html.escape(au)}</span></div>")
    o.append("<div class='body'>")
    badge = "<span class='new'>НОВОЕ</span>" if it.get("new") else ""
    # НОМЕР ПЕРЕД ЭЛЕМЕНТОМ (user, 23.10): он называет номера вслух —
    # «беру такой-то и такой-то», — поэтому номер стоит первым и крупно.
    no = f"<span class='no'>{it['no']}</span>" if it.get("no") else ""
    o.append(f"<h3>{no}{html.escape(it['name'])}{badge}</h3>")
    o.append(f"<p>{html.escape(it['what'])}</p>")
    if it.get("vars"):
        o.append("<div class='vars'>" +
                 "".join(f"<span>{html.escape(v)}</span>" for v in it["vars"]) +
                 "</div>")
    if it.get("cmd"):
        o.append(f"<div class='cmd'>{html.escape(it['cmd'])}</div>")
    o.append("</div></div>")
    return "".join(o)


def tool(it):
    # «в работе» читалось как «в разработке» (user, 20.10). Бейдж говорит
    # ровно одно: видит ли это зритель в кадре или оно работает за кадром.
    tag = ("<span class='tag screen'>видно в кадре</span>" if it.get("screen")
           else "<span class='tag work'>за кадром</span>")
    no = f"<span class='no'>{it['no']}</span>" if it.get("no") else ""
    o = [f"<div class='tool'>{no}<b>{html.escape(it['name'])}</b>{tag}",
         f"<p>{html.escape(it['what'])}</p>"]
    if it.get("vars"):
        o.append("<div class='vars' style='margin-top:7px'>" +
                 "".join(f"<span>{html.escape(v)}</span>" for v in it["vars"]) +
                 "</div>")
    o.append("</div>")
    return "".join(o)


def build():
    cat = json.load(open(CATALOG, encoding="utf-8"))
    secs = cat["sections"]
    n_visual = sum(len(s["items"]) for s in secs if s.get("kind") == "visual")
    n_tools = sum(len(s["items"]) for s in secs if s.get("kind") not in ("visual", "base"))
    n_new = sum(1 for s in secs for x in s["items"] if x.get("new"))
    n_demo = len([f for f in os.listdir(os.path.join(ROOT, "elements"))
                  if f.endswith(".mp4")]) if os.path.isdir(os.path.join(ROOT, "elements")) else 0

    o = ["<!doctype html><meta charset='utf-8'>",
         "<meta name='viewport' content='width=device-width,initial-scale=1'>",
         f"<title>{html.escape(cat['title'])}</title>", f"<style>{CSS}</style>",
         f"<header><h1>{html.escape(cat['title'])}</h1>",
         f"<div class='sub'>{html.escape(cat['sub'])}</div>",
         f"<div class='sub' style='margin-top:6px;color:#6d6d72'>"
         f"страница собрана {__import__('time').strftime('%d.%m.%Y %H:%M')}</div>",
         f"<div class='kpi'><div><b>{n_visual}</b>выразительных средств</div>"
         f"<div><b>{n_tools}</b>рабочих инструментов</div>"
         f"<div><b>{n_demo}</b>живых примеров</div>"
         f"<div><b>{len(secs)}</b>разделов</div>"
         + (f"<div><b>{n_new}</b>добавлено сегодня</div>" if n_new else "")
         + "</div></header>"]
    o.append("<nav>" + "".join(
        f"<a href='#s{i}'>{html.escape(s['title'])}</a>" for i, s in enumerate(secs))
        + "</nav>")
    for i, s in enumerate(secs):
        o.append(f"<section id='s{i}'><h2><i>&#9632;</i>{html.escape(s['title'])}</h2>")
        o.append(f"<p class='lead'>{html.escape(s['lead'])}</p>")
        if s.get("kind") in ("visual", "base"):
            o.append("<div class='grid'>" + "".join(card(x) for x in s["items"]) + "</div>")
        else:
            o.append("<div class='grid'>" + "".join(tool(x) for x in s["items"]) + "</div>")
        o.append("</section>")
    o.append("<div class='lb' id='lb' onclick='if(event.target.id===\"lb\")lbx()'>"
             "<div class='media'></div>"
             "<div class='bar'><b class='nm'></b>"
             "<a class='open' target='_blank'>открыть в новой вкладке</a>"
             "<button onclick='lbx()'>закрыть · Esc</button></div></div>")
    o.append(f"<footer>{html.escape(cat.get('footer', ''))}</footer>")
    o.append(f"<script>{JS}</script>")
    return "\n".join(o)


def serve(port=8760):
    page = build()
    open(os.path.join(ROOT, "arsenal.html"), "w", encoding="utf-8").write(page)

    class H(http.server.SimpleHTTPRequestHandler):
        # HTTP/1.1 + отдельный поток на соединение. ОДИНОЧНЫЙ TCPServer
        # держит одно соединение за раз: страница тянет сотню превью,
        # браузер открывает шесть соединений — и витрина перестаёт
        # отвечать совсем, при живом процессе и занятом порту (поймано
        # 06.11 на библиотеке эффектов, здесь мина была та же).
        protocol_version = "HTTP/1.1"

        def __init__(self, *a, **kw):
            super().__init__(*a, directory=ROOT, **kw)

        def end_headers(self):
            # страница и демо обновляются каждый прогон: кэш браузера
            # показывал вчерашнюю витрину как сегодняшнюю
            self.send_header("Cache-Control", "no-store, must-revalidate")
            self.send_header("Pragma", "no-cache")
            self.send_header("Accept-Ranges", "bytes")
            super().end_headers()

        def log_message(self, *a):
            pass

    class Srv(http.server.ThreadingHTTPServer):
        daemon_threads = True
        allow_reuse_address = True

    for pt in range(port, port + 40):
        try:
            srv = Srv(("127.0.0.1", pt), H)
        except OSError:
            continue
        print(f"арсенал: http://localhost:{pt}/arsenal.html", flush=True)
        srv.serve_forever()
        return
    raise SystemExit("нет свободного порта")


if __name__ == "__main__":
    serve(int(sys.argv[1]) if len(sys.argv) > 1 else 8760)
