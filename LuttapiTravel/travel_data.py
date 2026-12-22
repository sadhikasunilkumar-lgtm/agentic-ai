"""Read public destination listings and keep their source links."""
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urljoin, urlsplit, quote, urlencode
import re
import unicodedata
import requests
from bs4 import BeautifulSoup
from datetime import date, timedelta

BASE="https://www.holidify.com"
SUFFIX={"Places":"sightseeing-and-things-to-do","Hotels":"hotels-where-to-stay","Packages":"packages"}
ALIASES={"dubai uae":"dubai","dubai united arab emirates":"dubai","cochin":"kochi","kochin":"kochi","kochi kerala":"kochi","bangalore":"bangalore","bengaluru":"bangalore","thiruvananthapuram":"trivandrum","alappuzha":"alleppey","ootacamund":"ooty","ദുബായ്":"dubai","ദുബൈ":"dubai","മൂന്നാർ":"munnar","വയനാട്":"wayanad","കൊച്ചി":"kochi","ഗോവ":"goa","munnar kerala":"munnar","wayanad kerala":"wayanad","goa india":"goa","new delhi":"delhi"}
HEADERS={"User-Agent":"LuttapiTravel/1.0 (personal destination guide)"}


def normalize(name):
    name=" ".join(name.lower().replace(","," ").split())
    name=ALIASES.get(name,name)
    name=unicodedata.normalize("NFKD",name).encode("ascii","ignore").decode()
    return re.sub("[^a-z0-9]+","-",name).strip("-")[:75]


def clean(node):
    return " ".join(node.get_text(" ",strip=True).split()) if node else ""


def url(value):
    if not value: return ""
    value=urljoin(BASE,value)
    try:
        u=urlsplit(value)
        host=u.hostname or ""
        if u.scheme=="https" and any(host==h or host.endswith("."+h) for h in
            ("holidify.com","booking.com","bstatic.com","cloudfront.net","wikimedia.org","wikipedia.org","wikivoyage.org")):
            return value.split("?")[0] if host.endswith("booking.com") else value
    except ValueError: pass
    return ""


def catalog(slug,kind):
    page=f"{BASE}/places/{slug}/{SUFFIX[kind]}.html"
    package=kind=="Packages"
    try:
        r=requests.get(page,headers=HEADERS,timeout=(4,9))
        r.raise_for_status()
        if "/places/"+slug+"/" not in r.url: return []
        soup=BeautifulSoup(r.content,"html.parser")
        listings=[]
        for title in soup.select("h3.name" if package else "h3.card-heading"):
            card=title.find_parent("div",class_="plp-package-card" if package else "content-card")
            anchor=title.find_parent("a")
            if not card or not anchor: continue
            name=re.sub(r"^\d+\.\s*","",clean(title))
            link=url(anchor.get("data-href") or anchor.get("href"))
            if not name or not link: continue
            img=card.select_one("img[data-original],img.card-img-top")
            photo=url(img.get("data-original") or img.get("src")) if img else ""
            tags=[clean(x) for x in card.select(".objective span")][:2]
            if package:
                tags=[clean(x) for x in card.select(".route-city")][:5]
                price=clean(card.select_one("p.price"))
            elif kind=="Hotels":
                rating=clean(card.select_one(".rating-badge"))
                facilities=next((clean(x) for x in card.select("p") if clean(x).startswith("Facilities:")),"")
                tags=([rating+" / 10"] if rating else [])+([facilities[11:70]] if facilities else [])
                price=clean(card.select_one(".hotel-price"))
            else:
                price=""
            listings.append(dict(name=name,photo=photo,link=link,tags=tags,price=price,source="Holidify"))
        return list({i["link"]:i for i in listings}.values())
    except requests.RequestException:
        return []


def fallback(slug):
    result={"Places":[],"Hotels":[],"Activities":[]}
    title=slug.title().replace("-","_")
    wiki="https://en.wikivoyage.org/wiki/"+quote(title)
    try:
        r=requests.get(wiki,headers=HEADERS,timeout=7)
        r.raise_for_status()
        soup=BeautifulSoup(r.content,"html.parser")
        for section in soup.select("section"):
            h=section.find(["h2","h3"],recursive=False)
            if not h: continue
            kind={"see":"Places","do":"Activities","sleep":"Hotels"}.get(h.get("id","").lower())
            if not kind: continue
            for x in section.select(".listing-name")[:16]:
                name=clean(x)
                if not name: continue
                result[kind].append(dict(name=name,link=wiki+"#"+h.get("id",""),photo="",tags=[],price="",source="Wikivoyage"))
    except requests.RequestException: pass
    if not result["Places"]:
        try:
            r=requests.get("https://en.wikipedia.org/api/rest_v1/page/summary/"+quote(title),headers=HEADERS,timeout=7)
            r.raise_for_status()
            data=r.json()
            if data.get("type")=="disambiguation":return result
            lat,lon=data["coordinates"]["lat"],data["coordinates"]["lon"]
            params=dict(action="query",generator="geosearch",ggscoord=f"{lat}|{lon}",ggsradius=10000,
                        ggslimit=20,prop="pageimages",pithumbsize=640,format="json")
            pages=requests.get("https://en.wikipedia.org/w/api.php",params=params,headers=HEADERS,timeout=8).json()["query"]["pages"]
            for p in pages.values():
                if "thumbnail" not in p:continue
                result["Places"].append(dict(name=p["title"],link="https://en.wikipedia.org/wiki/"+quote(p["title"].replace(" ","_")),photo=url(p["thumbnail"]["source"]),tags=["Nearby"],price="",source="Wikipedia"))
        except (requests.RequestException,KeyError,ValueError,TypeError): pass
    return result


def lookup(slug):
    with ThreadPoolExecutor(3) as worker:
        jobs={k:worker.submit(catalog,slug,k) for k in SUFFIX}
        data={k:j.result() for k,j in jobs.items()}
    backup={"Places":[],"Hotels":[],"Activities":[]}
    if not data["Places"] or not data["Hotels"]:
        backup=fallback(slug)
        for key in ("Places","Hotels"):
            if not data[key]:data[key]=backup[key]
    activities=r"adventure|diving|cruise|ride|safari|trek|hik(e|ing)|surf|snorkel|boat|waterpark|watersport|ski |tour\b|balloon|flight|swim|biking|climbing|kayak|spa\b|cycling|camping|rafting|zip lin|ziplin|shopping|paraglid|sport|day trip|sightseeing|sailing|dinner|experience|wildlife|park|market|museum|street food"
    programs=r"fountain|show\b|dance|opera|theatre|theater|festival|cultur|live music|concert|performance|global village|garden glow|kalari|kathakali|carnival|parade|art gallery|art centre|arts centre|traditional village|exhibition"
    for name,pattern in [("Activities",activities),("Programmes",programs)]:
        data[name]=[p for p in data["Places"] if re.search(pattern," ".join([p["name"]]+p["tags"]),re.I)]
    if not data["Activities"]: data["Activities"]=backup["Activities"]
    return data


def stops(data,style):
    pool=data["Places"]+data["Activities"]+data["Programmes"]
    unique=list({a["name"]:a for a in pool}.values())
    rules={"Adventure":"safari|diving|zip|trek|ride|water|ski|flight","Family":"aquarium|zoo|garden|park|beach|museum","Culture":"museum|heritage|art |mosque|temple|village|souk|church","Relaxed":"lake|beach|garden|cruise|spa|viewpoint"}
    if style in rules:
        unique.sort(key=lambda p: not re.search(rules[style],p["name"],re.I))
    return unique


def itinerary(data,slug,days,style):
    pool=stops(data,style)
    if slug=="dubai" and style=="Highlights":
        groups=[["Burj Khalifa","The Dubai Mall","Dubai Fountain"],
                ["Al Fahidi Neighbourhood","Dubai Gold Souk","Dhow Cruise with Dinner"],
                ["The Museum of the Future","Dubai Frame","Desert Safari with BBQ Dinner"],
                ["The View at the Palm","The Walk at JBR","Dubai Marina Yacht Cruise"],
                ["Dubai Miracle Garden","Dubai Outlet Village","Global Village"]]
        names={x["name"]:x for x in pool}
        preferred=[names[n] for g in groups for n in g if n in names]
        pool=preferred+[p for p in pool if p not in preferred]
    count=2 if style=="Relaxed" else 3
    return [pool[i*count:(i+1)*count] for i in range(days)]
