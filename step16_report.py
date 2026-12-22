"""Self-contained HTML for the terminal agent. No website dependencies."""
from base64 import b64encode
from datetime import datetime
from html import escape
from pathlib import Path
import re
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent


def esc(value):
    return escape(str(value))


def artwork(kind, dubai):
    if kind=="travel":
        scene = '<circle cx="330" cy="149" r="104" fill="#fff5c8"/><path fill="#ef9964" d="M0 280Q145 158 300 242T560 185V320H0"/>'
        if dubai:
            for x,h in [(70,62),(101,87),(142,125),(177,72),(209,110),(248,70),(364,124),(410,78),(445,159),(484,131),(518,170)]:
                scene+=f'<path fill="#bb6249" d="M{x} 285v-{h}l28 -10V285Z"/><path fill="#89453b" d="M{x+19} 285v-{h+7}l9 -3V285Z"/>'
            scene+='<path fill="#533438" d="M266 285V192H274V154H283V119H290V86H296L301 15L305 93H310V137H318V173H327V206H337V285Z"/><path stroke="#ffc689" stroke-width="3" d="M301 97V278M290 151V278M312 163V278"/>'
        else:
            scene+='<path fill="#bd694c" d="M45 277L220 112L295 180L399 69L560 222V300Z"/><path fill="#fff3d8" d="M344 128L399 69L461 128L404 107L390 126L377 110Z"/>'
        scene+='<path fill="#613738" d="M0 320Q110 252 235 276T560 241V320Z"/><path fill="#e77845" d="M102 320Q220 266 360 291T560 271V320Z"/><path fill="none" stroke="#733c32" stroke-width="3" d="M108 104q12 -3 19 8q4 -13 18 -16M168 69q10 -2 17 8q6 -13 17 -13"/>'
    else:
        ink,accent=("#235156","#58a697") if kind=="jobs" else ("#493670","#9582d2")
        scene=f'<circle cx="330" cy="165" r="135" fill="white" opacity=".38"/><g transform="rotate(8 320 180)"><rect x="175" y="66" width="275" height="250" rx="18" fill="{ink}"/><rect x="156" y="48" width="275" height="250" rx="18" fill="#fffdf6"/><rect x="188" y="80" width="115" height="14" rx="7" fill="{ink}"/>'
        if kind=="jobs":
            scene+=f'<path stroke="{accent}" stroke-width="11" d="M190 130h202M190 165h140M190 200h177M190 235h95"/></g><circle cx="380" cy="163" r="67" fill="#fffefa" fill-opacity=".6" stroke="{ink}" stroke-width="16"/><path stroke="{ink}" stroke-linecap="round" stroke-width="25" d="M427 214l62 65"/>'
        else:
            scene+=''.join(f'<rect x="{190+i*54}" y="{262-h}" width="37" height="{h}" rx="6" fill="{accent if i%2==0 else ink}"/>' for i,h in enumerate([49,92,75,138]))+'</g>'
    return '<svg class="art" aria-hidden="true" viewBox="0 0 560 320">'+scene+'</svg>'


def link(row, label, cls=""):
    url=str(row.get("Link",""))
    if not url.startswith("https://") or not urlsplit(url).hostname:
        return f'<span>{esc(label)}</span>'
    return f'<a class="{cls}" href="{esc(url)}" target="_blank" rel="noopener noreferrer">{esc(label)} ↗</a>'


def cards(action,rows,note):
    if not rows:
        return ""
    if action=="analysis":
        stats=re.findall(r"(\d+) (rows|columns|missing cells|duplicate rows)",note)
        metrics=''.join(f'<article><strong>{int(v):,}</strong>{k.title()}</article>' for v,k in stats)
        heads=''.join(f'<th>{esc(k)}</th>' for k in rows[0])
        body=''.join('<tr>'+''.join(f'<td>{esc(v) if v!="" else "—"}</td>' for v in row.values())+'</tr>' for row in rows)
        return f'<div class="metrics">{metrics}</div><div class="table"><table><thead><tr>{heads}</tr></thead><tbody>{body}</tbody></table></div>'
    if action=="itinerary":
        days={}
        for row in rows:
            days.setdefault(row["Day"],[]).append(link(row,row["Name"],"stop"))
        return '<div class="grid days">'+''.join(f'<article><div class="day">Day {esc(day)}</div>{"".join(items)}</article>' for day,items in days.items())+'</div>'
    blocks=[]
    for row in rows:
        if action=="jobs":
            tags=[row.get("Experience"),row.get("Skills")]
            if row.get("Apply by") not in (None,"","-"):
                tags.append("Apply by "+str(row["Apply by"]))
            pills=''.join(f'<span>{esc(x)}</span>' for x in tags if x and x!="-")
            block=f'<div class="label">{esc(row["Company"])}</div><h3>{esc(row["Role"])}</h3><div class="muted">{esc(row["Location"])}</div><div class="tags">{pills}</div><p>{esc(row.get("Summary",""))}</p>'+link(row,"View opening & apply")
        else:
            price=row.get("Listed price","")
            tag=price if price and price!="Check provider" else row.get("Category","")
            block=f'<h3>{esc(row["Name"])}</h3>'+ (f'<b>{esc(tag)}</b>' if tag else "")+link(row,"View details")
        blocks.append('<article>'+block+'</article>')
    return '<div class="grid">'+''.join(blocks)+'</div>'


def write_report(folder,run,outputs):
    config=run["settings"]
    tasks=run["tasks"][:-1]
    kind="travel" if config.get("destination") else "jobs" if "role" in config else "analysis"
    titles={"itinerary":"Daily itinerary","places":"Places to visit","activities":"Activities & programmes","hotels":"Where to stay","packages":"Tour packages","jobs":"Job shortlist","analysis":"Data overview"}
    title=run["goal"]
    if kind=="travel":
        title=config["destination"].title()
    elif kind=="jobs" and config["role"]:
        title=config["role"]
    elif any(t["action"]=="analysis" for t in tasks):
        title="Data analysis"
    subtitle=" · ".join(f"{v} days" if k=="days" else "Remote only" if k=="remote" else str(v) for k,v in config.items() if v and k not in ("destination","role"))
    date=datetime.fromisoformat(run["created"]).strftime("%d %b %Y")
    logo=ROOT/"flying-luttapi.png"
    mark='<img alt="" src="data:image/png;base64,'+b64encode(logo.read_bytes()).decode()+'">' if logo.exists() else ""
    style=(ROOT/"report_style.css").read_text(encoding="utf-8-sig")
    html=[f"""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(title)} | Luttapi</title><style>{style}</style><body class="{kind}"><main>
<nav id="top"><div class="brand">{mark}Luttapi <span>Personal reports</span></div><button onclick="window.print()">Print / Save PDF</button></nav>
<header><div class="copy"><div class="label">{kind} report &nbsp; / &nbsp; {date}</div><h1>{esc(title)}</h1><p>{esc(subtitle)}</p></div>{artwork(kind,title.casefold()=="dubai")}</header>"""]
    done=sum(t["status"]=="Completed" for t in tasks)
    html.append(f'<p class="meta">{esc(run["goal"])} · {done}/{len(tasks)} tasks completed · {esc(run["planner"])} planner</p>')
    order=sorted(range(len(tasks)),key=lambda i:tasks[i]["action"]!="itinerary")
    html.append('<div class="jump">'+''.join(f'<a href="#s{i}">{esc(titles.get(tasks[i]["action"],"Review"))}</a>' for i in order)+'</div>')
    for n,i in enumerate(order,1):
        t=tasks[i]
        label=titles.get(t["action"],t["task"])
        html.append(f'<section id="s{i}"><div class="row"><h2><span class="index">{n:02}</span>{esc(label)}</h2><span class="badge">{esc(t["status"])}</span></div><p class="muted">{esc(t["note"])}</p>')
        html.append(cards(t["action"],outputs.get(i,[]),t["note"])+"</section>")
    if kind=="travel":
        html.append('<p class="notice">Prices are indicative. Confirm dates, availability and costs before booking. No reservations made.</p>')
    html.append('<footer>Luttapi · Personal report<a href="#top">Back to top ↑</a></footer></main></body></html>')
    temp=folder/"report.tmp"
    temp.write_text("".join(html),encoding="utf8")
    temp.replace(folder/"final_report.html")
