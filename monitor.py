# Монітор YouTube: AI-мультики та AI-документалки. Потрібен лише Python.
import datetime as dt, json, os, pathlib, subprocess, sys, time, urllib.error, urllib.parse, urllib.request, webbrowser

DIR = pathlib.Path(__file__).parent
CATEGORIES = {   # можна додавати свої запити та категорії
    "AI-мультфільми": ["AI cartoon", "AI animation story", "ші мультфільм"],
    "AI-документалки": ["AI documentary", "AI generated documentary", "ші документальний фільм"],
    "AI-казки для дітей": ["AI kids story", "ші казки для дітей"],
    "AI-коти та тварини": ["AI cat story", "AI animals video"],
    "AI-історія": ["AI history video", "AI historical reconstruction"],
    "AI-музика та кліпи": ["AI music video", "AI song"],
}
WINDOWS = [7, 30]   # за які періоди шукати

if "auto" in sys.argv:   # py monitor.py auto : оновлення кожні 12 годин
    while True:
        subprocess.run([sys.executable, __file__])
        print("Наступне оновлення через 12 годин. Ctrl+C, щоб зупинити.")
        time.sleep(12 * 3600)

def key():
    if os.environ.get("YT_KEY"):          # на GitHub ключ береться з Secrets
        return os.environ["YT_KEY"].strip()
    f = DIR / "key.txt"
    if not f.exists() or not f.read_text("utf-8-sig").strip():
        sys.exit("Немає ключа: створіть поруч файл key.txt і вставте туди API-ключ.")
    return f.read_text("utf-8-sig").strip()

def api(method, **params):
    params["key"] = KEY
    url = f"https://www.googleapis.com/youtube/v3/{method}?" + urllib.parse.urlencode(params)
    try:
        with urllib.request.urlopen(url, timeout=30) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        msg = json.load(e)["error"]["message"]
        if method == "search" and "quota" in msg.lower():
            return None          # квота пошуку скінчилась
        sys.exit(f"Помилка YouTube {e.code}: {msg}")

KEY = key()
now = dt.datetime.now(dt.timezone.utc)

found, limit = {}, False
for cat, queries in CATEGORIES.items():
    for q in queries:
        print("Шукаю:", q)
        for days in WINDOWS:
            if limit:
                break
            after = (now - dt.timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%SZ")
            res = api("search", part="id", q=q, type="video", order="viewCount",
                      publishedAfter=after, maxResults=50)
            if res is None:
                limit = True
                print("Квота на сьогодні скінчилась, показую те, що встиг зібрати.")
                break
            for item in res["items"]:
                found.setdefault(item["id"]["videoId"], cat)

if not found:
    sys.exit("Нічого не зібрано: квота пошуку скінчилась. Спробуйте завтра.")
videos, ids = [], list(found)
for i in range(0, len(ids), 50):
    res = api("videos", part="snippet,statistics", id=",".join(ids[i:i + 50]))
    videos += res["items"]

# історія переглядів (зберігаємо не довше 30 днів)
hist_file = DIR / "history.json"
history = json.loads(hist_file.read_text("utf-8")) if hist_file.exists() else []
history = [h for h in history if now.timestamp() - h["time"] < 30 * 86400]
# для порівняння беремо знімок, найближчий до «добу тому» (щонайменше 6 годин)
old = [h for h in history if now.timestamp() - h["time"] >= 6 * 3600]
prev = min(old, key=lambda h: abs(now.timestamp() - h["time"] - 86400)) if old else None

history.append({"time": now.timestamp(),
                "views": {v["id"]: int(v["statistics"].get("viewCount", 0)) for v in videos}})
hist_file.write_text(json.dumps(history), "utf-8")

# країна каналу (як її вказав автор)
country, cids = {}, list({v["snippet"]["channelId"] for v in videos})
for i in range(0, len(cids), 50):
    res = api("channels", part="snippet", id=",".join(cids[i:i + 50]), maxResults=50)
    for c in res.get("items", []):
        country[c["id"]] = c["snippet"].get("country", "")

rows = []
for v in videos:
    vid, s, st = v["id"], v["snippet"], v["statistics"]
    views, likes = int(st.get("viewCount", 0)), int(st.get("likeCount", 0))
    age = (now - dt.datetime.fromisoformat(s["publishedAt"].replace("Z", "+00:00"))).total_seconds() / 86400
    real = bool(prev and vid in prev["views"])
    if real:
        rate = (views - prev["views"][vid]) / ((now.timestamp() - prev["time"]) / 86400)
    else:
        rate = views / max(age, 1)
    rows.append({"lang": (s.get("defaultAudioLanguage") or s.get("defaultLanguage") or "").split("-")[0],
                 "geo": country.get(s["channelId"], ""), "id": vid, "cat": found[vid], "title": s["title"], "ch": s["channelTitle"],
                 "views": views, "likes": likes, "age": round(age, 1), "rate": round(rate), "real": real,
                 "hist": [[h["time"], h["views"][vid]] for h in history if vid in h["views"]]})

PAGE = """<!doctype html><html lang="uk"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Монітор AI-відео</title><style>
:root{color-scheme:dark;--bg:#0c0b14;--card:#171524;--text:#e8e6f5;--a:#7c5cff;--b:#ff5c93}
body{margin:0;background:var(--bg);color:var(--text);font:15px Segoe UI,sans-serif}
aside{position:fixed;top:0;bottom:0;left:0;width:230px;box-sizing:border-box;padding:18px 14px;background:#11101c;overflow:auto}h1{font-size:21px;margin:0 0 6px}
#tabs{display:flex;flex-direction:column;gap:8px;margin-top:18px}#tabs button{text-align:left}main{margin-left:230px;padding:20px}[hidden]{display:none!important}
@media(max-width:700px){aside{position:static;width:auto}main{margin-left:0}}
button,input,select{font:inherit;padding:8px 14px;border-radius:8px;border:2px solid var(--a);background:var(--card);color:var(--text)}
button{cursor:pointer}button.on{background:var(--a);color:#fff}.bar{display:flex;flex-wrap:wrap;gap:8px;margin:10px 0}
.stats,.grid{display:grid;gap:14px;grid-template-columns:repeat(auto-fill,minmax(250px,1fr))}
.box{background:var(--card);border-radius:12px;padding:14px}.stats b{display:block;font-size:28px;color:var(--b)}
.row{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr) 90px;gap:10px;margin:6px 0;align-items:center}
.row a{white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.line{height:14px;border-radius:7px;background:linear-gradient(90deg,var(--a),var(--b))}
a{color:var(--text)}img{width:100%;border-radius:8px}svg{width:100%;height:50px}
</style><aside><h1>Монітор AI-відео</h1><small id="upd"></small><nav id="tabs"></nav></aside><main>
<div id="start"><h2>Оберіть розділ у меню</h2><p>Тоді тут з’являться відео цієї категорії, що набирають перегляди.</p></div>
<div id="content" hidden><h2 id="name"></h2><div class="bar"><input id="q" placeholder="Пошук за назвою чи каналом">
<select id="days"><option value="7">За 7 днів</option><option value="10">За 10 днів</option><option value="15">За 15 днів</option><option value="30" selected>За 30 днів</option></select><select id="lang"></select><select id="geo"></select><select id="sort"><option value="rate">Найшвидше ростуть</option><option value="views">Найбільше переглядів</option>
<option value="likes">Найбільше лайків</option><option value="age">Найновіші</option></select></div>
<div class="stats" id="stats"></div><h2>Топ-10 за переглядами на добу</h2><div class="box" id="chart"></div>
<h2>Відео</h2><div class="grid" id="list"></div></div></main><script>
const DATA=__DATA__, $=id=>document.getElementById(id), n=x=>x.toLocaleString("uk");
const esc=s=>s.replace(/[&<>"]/g,c=>"&#"+c.charCodeAt(0)+";");
let fav=[];try{fav=JSON.parse(localStorage.getItem("fav"))||[]}catch(e){}
let tab=null;
const tabs=[...DATA.cats,"Обране"];
function spark(h){if(h.length<2)return "<small>Графік з’явиться після наступного запуску</small>";
 const v=h.map(p=>p[1]),lo=Math.min(...v),d=Math.max(...v)-lo||1,t0=h[0][0],td=h[h.length-1][0]-t0||1;
 const pts=h.map(p=>(p[0]-t0)/td*200+","+(46-(p[1]-lo)/d*42)).join(" ");
 return `<svg viewBox="0 0 200 50" preserveAspectRatio="none"><polyline points="${pts}" fill="none" stroke="var(--b)" stroke-width="3"/></svg>`}
function fill(id,key,label,type){const names=new Intl.DisplayNames(["uk"],{type});
 const name=c=>{try{return names.of(c)}catch(e){return c}};
 const codes=[...new Set(DATA.rows.map(r=>r[key]).filter(c=>c&&c!="zxx"&&c!="und"))].sort((a,b)=>name(a).localeCompare(name(b),"uk"));
 $(id).innerHTML=`<option value="">${label}: усі</option>`+codes.map(c=>`<option value="${esc(c)}">${esc(name(c))}</option>`).join("")+`<option value="?">${label}: не вказано</option>`}
const match=(v,sel)=>!sel||(sel=="?"?!v||v=="zxx"||v=="und":v==sel);
fill("lang","lang","Мова","language");fill("geo","geo","Країна каналу","region");
function draw(){
 const q=$("q").value.toLowerCase(),k=$("sort").value;
 const list=DATA.rows.filter(r=>(tab=="Обране"?fav.includes(r.id):r.cat==tab)&&(r.title+" "+r.ch).toLowerCase().includes(q)&&(tab=="Обране"||r.age<=+$("days").value)&&match(r.lang,$("lang").value)&&match(r.geo,$("geo").value))
  .sort((a,b)=>k=="age"?a.age-b.age:b[k]-a[k]);
 $("tabs").innerHTML=tabs.map((t,i)=>`<button data-t="${i}" class="${t==tab?"on":""}">${esc(t)}</button>`).join("");
 $("start").hidden=!!tab;$("content").hidden=!tab;$("name").textContent=tab||"";
 const sum=list.reduce((s,r)=>s+r.views,0);
 $("stats").innerHTML=[["Відео",list.length],["Переглядів разом",sum],["У середньому на відео",list.length?Math.round(sum/list.length):0]]
  .map(x=>`<div class="box">${x[0]}<b>${n(x[1])}</b></div>`).join("");
 const top=[...list].sort((a,b)=>b.rate-a.rate).slice(0,10),max=top.length&&top[0].rate||1;
 $("chart").innerHTML=top.map(r=>`<div class="row"><a href="https://youtu.be/${r.id}" target="_blank">${esc(r.title)}</a><div><div class="line" style="width:${Math.max(0,r.rate/max*100)}%"></div></div><span>${n(r.rate)}</span></div>`).join("")||"Нічого не знайдено";
 $("list").innerHTML=list.slice(0,60).map(r=>`<div class="box"><a href="https://youtu.be/${r.id}" target="_blank"><img loading="lazy" src="https://i.ytimg.com/vi/${r.id}/mqdefault.jpg" alt=""><br>${esc(r.title)}</a>
 <p>${esc(r.ch)}<br><b>${n(r.rate)}</b> за добу (${r.real?"приріст":"у середньому"})<br>${n(r.views)} переглядів, ${n(r.likes)} лайків, ${r.age} дн.</p>${spark(r.hist)}
 <button data-f="${r.id}" class="${fav.includes(r.id)?"on":""}">${fav.includes(r.id)?"★ В обраному":"☆ В обране"}</button></div>`).join("")}
document.addEventListener("click",e=>{const d=e.target.dataset;
 if(d.t)tab=tabs[d.t];
 else if(d.f){fav=fav.includes(d.f)?fav.filter(x=>x!=d.f):[...fav,d.f];try{localStorage.setItem("fav",JSON.stringify(fav))}catch(e){}}
 else return;draw()});
$("q").oninput=$("sort").onchange=$("days").onchange=$("lang").onchange=$("geo").onchange=draw;
$("upd").textContent="Оновлено: "+DATA.updated;draw();
</script></html>"""

data = {"rows": rows, "cats": list(CATEGORIES), "updated": dt.datetime.now().strftime("%d.%m.%Y %H:%M")}
online = bool(os.environ.get("GITHUB_ACTIONS"))
report = DIR / ("site/index.html" if online else "report.html")
report.parent.mkdir(exist_ok=True)
report.write_text(PAGE.replace("__DATA__", json.dumps(data).replace("<", "\\u003c")), "utf-8")
print("Готово, відео знайдено:", len(rows))
if not online:
    webbrowser.open(report.as_uri())
