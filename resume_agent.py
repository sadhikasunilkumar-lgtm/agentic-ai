"""Resume matching. Never send resumes or extracted personal details to job providers."""
from io import BytesIO
from html import escape, unescape
from concurrent.futures import ThreadPoolExecutor
from datetime import date,datetime
from urllib.parse import urlsplit,quote_plus,quote
import zipfile,re
import requests
import streamlit as st
from bs4 import BeautifulSoup
from defusedxml import ElementTree
import luttapi_work as work

SKILLS="Python|Java|C++|C#|.NET|Django|Flask|FastAPI|Pandas|NumPy|SQL|Power BI|Tableau|Excel|Data analysis|Machine learning|Deep learning|Generative AI|LLM|TensorFlow|PyTorch|NLP|PostgreSQL|MySQL|MongoDB|JavaScript|TypeScript|React|Angular|Vue|Node.js|HTML|CSS|PHP|Laravel|WordPress|Flutter|Android|Kotlin|Swift|Git|Docker|AWS|Azure|GCP|Kubernetes|DevOps|Linux|API|QA|Selenium|Testing|Salesforce|SAP|Accounting|Tally|GST|Audit|Finance|Sales|Marketing|SEO|Social media|Content writing|Copywriting|Recruiting|Recruitment|HR|Customer service|Customer support|Operations|Project management|Product management|Business analysis|Figma|Photoshop|Illustrator|Canva|UI|UX|Graphic design|AutoCAD|Revit|Civil engineering|Mechanical engineering|Teaching|Nursing|Logistics|Supply chain|Hospitality|Retail|Procurement|B2B|CRM|Digital marketing|Communication|Leadership|Management|Networking|Cybersecurity|Administration|Design|Engineering|Spring Boot|Next.js|GoLang|Ruby|Rust|Data entry|Video editing|Animation|Jira|Agile|Data science|Cloud computing|Business development|Editing|Research".split("|")
RULES={k:re.compile(r"(?<![\w])"+re.escape(k).replace(r"\ ",r"[\s-]+")+r"(?:\.js|s)?(?!\w)",re.I) for k in SKILLS}
BOARDS={"Stripe":"stripe","Twilio":"twilio","Databricks":"databricks","GitLab":"gitlab","Rubrik":"rubrik","Zscaler":"zscaler"}
SOURCES=["Infopark Kerala","Remotive","Arbeitnow","Jobicy",*BOARDS]
def skills(text):
    lower=text.casefold()
    return {k for k,pattern in RULES.items() if k.split()[0].casefold() in lower and pattern.search(text)}


def read_resume(data,name):
    if len(data)>6_000_000: raise ValueError
    if name.lower().endswith(".pdf"):
        from pypdf import PdfReader
        reader=PdfReader(BytesIO(data))
        if reader.is_encrypted or len(reader.pages)>20: raise ValueError
        txt="\n".join(p.extract_text() or "" for p in reader.pages)
    elif name.lower().endswith(".docx"):
        with zipfile.ZipFile(BytesIO(data)) as z:
            if z.getinfo("word/document.xml").file_size>10000000: raise ValueError
            root=ElementTree.fromstring(z.read("word/document.xml"))
            txt=" ".join(n.text for n in root.iter() if n.tag.endswith("}t") and n.text)
    else:
        txt=data.decode("utf-8-sig")
    return txt[:100000]


def suggest(found):
    for hits,role in [(["Power BI","Tableau","Data analysis"],"Data Analyst"),(["Django","FastAPI","Python"],"Python Developer"),(["React","Vue","Angular"],"Frontend Developer"),(["Java"],"Java Developer"),(["Figma","UX"],"UI UX Designer"),(["SEO","Digital marketing"],"Digital Marketing"),(["Accounting","Tally"],"Accountant"),(["HR","Recruitment"],"HR"),(["Customer service","Customer support"],"Customer Support"),(["Sales"],"Sales"),(["QA","Testing"],"QA Engineer")]:
        if found.intersection(hits):return role
    return ""


@st.cache_data(ttl=1800,show_spinner=False,max_entries=48)
def fetch(source,keyword=""):
    if source=="Infopark Kerala":
        response=requests.get("https://infopark.in/companies-job",params={"search":keyword},timeout=10)
        response.raise_for_status()
        rows=[]
        for card in BeautifulSoup(response.content,"html.parser").select(".job-area"):
            a=card.select_one('a.job-apply[href^="https://infopark.in/jobs/"]')
            if not a:continue
            text=card.get_text(" ",strip=True)
            dates=re.findall(r"(?:Created|End) Date:\s*(\d{1,2}-[A-Za-z]{3}-\d{4})",text)
            if len(dates)!=2:continue
            start,end=[datetime.strptime(d,"%d-%b-%Y").date() for d in dates]
            if end<date.today():continue
            location=next((x.get_text(" ",strip=True) for x in card.select("li") if "Infopark" in x.text),"Kerala")
            fields=[li.get_text(" ",strip=True) for li in card.select("li")]
            desc=card.select_one(".job-desc-clamp")
            mode=fields[2] if len(fields)>2 else ""
            details={"Experience":fields[1] if len(fields)>1 else "", "Work arrangement":mode,
                     "Apply by":end.isoformat(),"Description":desc.get_text(" ",strip=True) if desc else ""}
            if "kerala" not in location.lower(): location+=", Kerala"
            rows.append((card.select_one(".comp-name").get_text(strip=True),card.select_one(".job-comp-name").get_text(strip=True),location,a["href"],text,str(start),bool(re.search(r"remote|work from home|\bwfh\b",mode+" "+text,re.I)),details))
        return rows
    if source in ["Remotive","Arbeitnow"]:
        return [(x["Role"],x["Company"],x["Location"],x["Link"],x["tags"],x["Posted"],x["Remote"],{"Description":plain(x.get("description","")),"Salary":x.get("salary"),"Type":x.get("type")}) for x in work.feed(source)]
    if source in BOARDS:
        url=f"https://boards-api.greenhouse.io/v1/boards/{BOARDS[source]}/jobs"
        r=requests.get(url,params={"content":"true"},timeout=(4,18))
        r.raise_for_status()
        results=[]
        for x in r.json()["jobs"]:
            area=x["location"]["name"]
            if source!="Stripe" and not local(area,"India"):continue
            body=plain(unescape(x.get("content") or ""))
            results.append((x["title"],source,area,x["absolute_url"],"",x["updated_at"][:10],
                            "remote" in area.lower(),{"Description":body}))
        return results
    r=requests.get("https://jobicy.com/api/v2/remote-jobs?count=50",timeout=11)
    r.raise_for_status()
    return [(x["jobTitle"],x["companyName"],x["jobGeo"],x["url"],BeautifulSoup(x.get("jobDescription") or "","html.parser").get_text(" ",strip=True)[:8000],x["pubDate"][:10],True,{"Experience":x.get("jobLevel"),"Type":", ".join(x.get("jobType") or [])}) for x in r.json()["jobs"] if not x.get("expiryDate") or x["expiryDate"][:10]>=date.today().isoformat()]


def plain(html):
    return BeautifulSoup(html[:60000],"html.parser").get_text(" ",strip=True)[:12000] if html else ""


AI=re.compile(r"\b(?:ai|ml|genai|llms?|artificial intelligence|machine[- ]learning|deep learning|generative ai|nlp|computer vision)\b",re.I)
KERALA=re.compile(r"\b(?:kerala|kochi|cochin|ernakulam|kakkanad|trivandrum|thiruvananthapuram|thrissur|kozhikode|calicut|kollam|kottayam|kannur|malappuram|palakkad|alappuzha|wayanad|idukki|kasaragod|pathanamthitta)\b",re.I)

INDIA=re.compile(r"\b(?:india|bengaluru|bangalore|hyderabad|chennai|mumbai|pune|delhi|gurugram|gurgaon|noida|kolkata|ahmedabad|coimbatore|karnataka|tamil nadu|telangana|maharashtra|gujarat|andhra pradesh|uttar pradesh|west bengal|jaipur|odisha|chandigarh|indore)\b",re.I)

def location_name(value):
    name=" ".join(value.split())
    return {"indian":"India","india":"India","bharat":"India","ഇന്ത്യ":"India",
            "keralam":"Kerala","kerala":"Kerala","കേരളം":"Kerala","കേരള":"Kerala",
            "kochin":"Kochi","കൊച്ചി":"Kochi"}.get(name.casefold(),name)

def local(area,loc):
    loc=location_name(loc).casefold()
    if loc in ("bangalore","bengaluru"):return bool(re.search(r"\b(bangalore|bengaluru)\b",area,re.I))
    if loc=="india":return bool(INDIA.search(area) or KERALA.search(area))
    if loc=="kerala":return bool(KERALA.search(area))
    if loc in ("kochi","cochin","kochin"):return bool(re.search(r"\b(kochi|cochin|ernakulam|kakkanad)\b",area,re.I))
    return loc in area.casefold()


@st.cache_data(ttl=3600,max_entries=150,show_spinner=False)
def description(link):
    r=requests.get(link,timeout=(3,6))
    r.raise_for_status()
    section=BeautifulSoup(r.content,"html.parser").select_one(".apply-box .job-description:not(.d-none)")
    return section.get_text("\n",strip=True)[:12000] if section else ""


def enrich(rows,selected):
    targets=[r for r in rows if r["Source"]==SOURCES[0] and r["Link"].startswith("https://infopark.in/jobs/") and not r.get("Full listing")]
    if not targets:return
    with ThreadPoolExecutor(4) as pool:
        futures=[(r,pool.submit(description,r["Link"])) for r in targets]
        for r,f in futures:
            try:body=f.result()
            except requests.RequestException:continue
            if body:
                r["Description"]=body
                r["Full listing"]="Yes"
                overlap=skills(r["Role"]+" "+body).intersection(selected)
                r["Skills"]=", ".join(sorted(overlap)) or "No selected skills listed"


def rank(rows,selected,role,location,remote):
    matches={}
    words=lambda s:set(re.findall(r"[a-z0-9+#]+",s.casefold()))
    wanted=words(role)
    selected=set(selected)
    for src,batch in rows.items():
        for title,company,area,link,info,dt,online,*extra in batch:
            meta=extra[0] if extra else {}
            u=urlsplit(link)
            if u.scheme!="https" or not u.hostname:continue
            if remote and not online: continue
            if not local(area,location):continue
            title_words=words(title)
            evidence=skills(title+" "+(meta.get("Description") or info))
            common=evidence & selected
            shared=wanted & title_words
            support="support" in wanted and bool(wanted & {"product","engineer","technical","application","software"})
            if support:
                if "support" not in title_words or not title_words & {"engineer","engineers","product","technical","application","software"}:continue
            elif AI.search(role):
                if not AI.search(title):continue
                if wanted & {"developer","engineer"} and not title_words.intersection({"developer","engineer","developers","engineers","intern","interns","scientist","architect","programmer","lead"}):continue
                shared.add("ai")
            elif not common and not (wanted and wanted<=title_words): continue
            if wanted and not shared and len(common)<2:continue
            if not support and not AI.search(role) and wanted and not wanted<=title_words and len(common)<2 and not (common & skills(role)):continue
            score=(len(common)*5+len(shared)*3+int(bool(wanted and wanted<=title_words))*12)
            matches[link]=(score+100*int(wanted<=title_words),dict(Related=bool(wanted and not wanted<=title_words),Role=title,Company=company,Location=area,Source=src,
              Skills=", ".join(sorted(common)) or "Title match only",Date=dt,Link=link,**({"Description":info if src=="Jobicy" else "",**meta})))
    ranked=[x[1] for x in sorted(matches.values(),key=lambda x:(x[0],x[1]["Date"]),reverse=True)]
    if location_name(location)=="India":
        # Keep exact titles first, then surface different employers before repeats.
        seen=set()
        def priority(row):
            key=(row["Related"],row["Company"].casefold())
            repeat=key in seen
            seen.add(key)
            return row["Related"],repeat
        ranked.sort(key=priority)
    return ranked


def search(role,loc,selected,remote):
    batch={}; errors=[]
    term=next((k for k in SKILLS if k in selected and k.lower() in role.lower()),"")
    terms=["AI","ML","Machine Learning"] if AI.search(role) else [term or next((k for k in SKILLS if k.casefold() in role.casefold()),"")]
    if re.search(r"\bsupport\b",role,re.I) and re.search(r"\b(product|technical|application|engineer|software)\b",role,re.I):
        terms=["Product Support","Support Engineer","Technical Support"]
    sources=[s for s in SOURCES if s not in BOARDS or s=="Stripe" or not local(loc,"Kerala")]
    with ThreadPoolExecutor(8) as pool:
        tasks=[(s,pool.submit(fetch,s,q)) for s in sources for q in (terms if s==SOURCES[0] else [""])]
        for s,f in tasks:
            try:
                result=f.result()
                batch.setdefault(s,{}).update({r[3]:r for r in result})
            except Exception:
                if s not in errors:errors.append(s)
    batch={s:list(items.values()) for s,items in batch.items()}
    return rank(batch,selected,role,loc,remote),{s:len(b) for s,b in batch.items()},errors


def render(uid=None):
    st.html('<div class="sectionlabel">Personal Luttapi &nbsp; / &nbsp; Careers</div>')
    st.header("Job Luttapi")
    st.write("Find openings that match your résumé.")
    st.caption("Your file is read on this laptop. No résumé, phone number or email is sent to a job site or Gemini. Infopark receives role or skill keywords only.")
    if uid:
        import personal_store as store
        watch=store.watch(uid)
        if watch:
            saved=watch["prefs"]
            st.caption("Alerts on · "+(saved["role"] or "Skills only")+" · "+(saved["loc"] or "All locations")+" · Manage in Notifications")
    file=st.file_uploader("Upload résumé · up to 6 MB",type=["pdf","docx","txt"],max_upload_size=6,key="resume_"+str(uid))
    if not file:
        st.session_state.pop("job_results",None)
        return
    try:
        found=skills(read_resume(file.getvalue(),file.name))
    except Exception:
        st.warning("Could not extract text. Try an unlocked text PDF, DOCX or UTF-8 TXT. You can also enter the skills below.")
        found=set()
    if not found:st.info("No skills recognised. Choose skills manually or use a text-based résumé.")
    key=file.file_id
    selected=st.multiselect("Check your skills",SKILLS,default=sorted(found),key="skills"+key)
    left,right=st.columns(2)
    role=left.text_input("Target role",value=suggest(found),key="role"+key,placeholder="Optional")
    loc=right.text_input("Location",placeholder="Any location",key="loc"+key)
    remote=st.checkbox("Remote only",key="remote"+key)
    loc=location_name(loc)
    signature=("details-v4",key,tuple(selected),role,loc,remote)
    alerts=False
    if uid:
        alerts=st.checkbox("Notify me about new matches",value=True,key="alerts_"+key)
        st.caption("When enabled, this search replaces your hourly in-app alert. Only the selected skills and filters are saved, not the file. Manage existing alerts in Notifications.")
    previous=st.session_state.get("job_results")
    retry=bool(previous and previous[0][1:4]==signature[1:4] and previous[0]!=signature)
    if st.button("Match my résumé",type="primary",icon=":material/search:",disabled=not(selected or role.strip())) or retry:
        with st.spinner("Comparing roles and skills across job boards and company careers pages…"):
            result=search(role,loc,selected,remote)
            st.session_state.job_results=(signature,result)
            st.session_state.pop("alert_note",None)
            if alerts:
                prefs=dict(role=role.strip(),loc=loc,remote=remote,selected=sorted(selected))
                n=store.record(uid,prefs,result)
                st.session_state.alert_note="Hourly alerts enabled. New matches will appear in Notifications." if n is not None else "No sources available. Search was not saved."

    last=st.session_state.get("job_results")
    if not last or last[0]!=signature:return
    if st.session_state.get("alert_note") and alerts:st.caption(st.session_state.alert_note)
    rows,counts,errors=last[1]
    st.subheader(f"{len(rows)} potential matches" if rows else "No matching openings found")
    if loc:st.caption("Showing results for "+role+" · "+loc)
    if errors:st.warning("Unavailable or incomplete: "+", ".join(errors))
    if not rows:st.info("No listing matched these filters in the available feeds. Try another role or location.")
    if rows:
        if loc=="India":
            outside=[r for r in rows if not local(r["Location"],"Kerala")]
            inside=[r for r in rows if local(r["Location"],"Kerala")]
            if outside and inside:
                labels={"All India":f"All India ({len(rows)})","Other India listings":f"Other cities & India remote ({len(outside)})","Kerala":f"Kerala ({len(inside)})"}
                choice=st.radio("India results",["All India", "Other India listings", "Kerala"],horizontal=True,
                    format_func=lambda v: labels[v])
                if choice=="Other India listings":rows=outside
                elif choice=="Kerala":rows=inside
        page=st.selectbox("Results",range(0,len(rows),8),format_func=lambda j:f"{j+1}–{min(j+8,len(rows))}") if len(rows)>8 else 0
        visible=rows[page:page+8]
        with st.spinner("Loading job descriptions and requirements…"):
            enrich(visible,selected)
        for r in visible:
            with st.container(border=True):
                st.html(f'<h3 style="padding:0;color:#37221c">{escape(r["Role"])}</h3><div style="color:#924222;font-weight:600">{escape(r["Company"])} · {escape(r["Location"])}</div>')
                if r["Related"]:st.caption("Related role · Different job title")
                st.caption(f'{r["Source"]} · {"Updated" if r["Source"] in BOARDS else "Posted"} {r["Date"]}')
                for field in ("Experience","Work arrangement","Type","Salary","Apply by"):
                    if r.get(field) and r[field].lower()!="not specified":
                        st.write(f"**{field}** · "+escape(r[field]))
                st.write("**Matching skills** · "+r["Skills"])
                body=r.get("Description") or ""
                if body:
                    snippet=body[:360].rsplit(" ",1)[0]+"…" if len(body)>360 else body
                    st.html('<div style="line-height:1.6;white-space:pre-line">'+escape(snippet)+'</div>')
                    if len(body)>360:
                        with st.expander("Job description & requirements"):
                            st.html('<div style="white-space:pre-wrap;overflow-wrap:anywhere">'+escape(body)+'</div>')
                else:st.caption("Description unavailable. Check the original listing for requirements.")
                st.link_button("View opening & apply ↗",r["Link"],type="primary")
                st.html(f'<a href="{escape(r["Link"])}" target="_blank" rel="noopener noreferrer" style="font-size:13px;overflow-wrap:anywhere">{escape(r["Link"])}</a>')
        columns=("Role","Company","Location","Skills","Experience","Work arrangement","Type","Salary","Apply by","Source","Date","Link")
        shortlist=[{col:row.get(col) or "" for col in columns} for row in rows]
        st.download_button("Download shortlist",work.report("Job Luttapi",[(role+" · "+(loc or "All locations"),shortlist)]),"job-matches.html","text/html")
    with st.expander("Sources & additional searches"):
        st.caption("Listings checked · "+" · ".join(f"{s} ({n})" for s,n in counts.items()))
        st.caption("Ranked by title and skill overlap, with different employers highlighted in India searches. Check eligibility and deadlines on the original listing. Remotive listings are delayed by 24 hours.")
        if not role.strip():return
        st.caption("These links open a separate search with the role and location. Those results are not included in the matches above.")
        q=quote_plus(role); city=quote_plus(loc)
        for label,link in [("LinkedIn",f"https://www.linkedin.com/jobs/search/?keywords={q}&location={city}"),("Indeed",f"https://in.indeed.com/jobs?q={q}&l={city}"),("Naukri","https://www.naukri.com/"+quote(role.strip().lower().replace(" ","-"))+"-jobs"+("-in-"+quote(loc.strip().lower().replace(" ","-")) if loc.strip() else "")),("Google Jobs","https://www.google.com/search?q="+quote_plus(role+" jobs "+loc))]:
            st.link_button(label,link,width="stretch")
