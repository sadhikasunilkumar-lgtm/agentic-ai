"""Luttapi work pages. Only explicit AI actions send project text to Gemini."""
import io
import time
import zipfile
from datetime import datetime
from pathlib import Path
import pandas as pd
import streamlit as st
import luttapi_work as work


def launch(page):
    st.session_state.page = page


def open_project(data):
    st.session_state.project = work.put("projects",data)
    st.session_state.next_view = "Projects"
    st.rerun()


def download(title,sections,filename):
    st.download_button("Download report",work.report(title,sections),filename+".html",
                       mime="text/html",icon=":material/download:",key="dl_"+filename)
    st.caption("Open the downloaded report and choose Print / Save PDF to keep a PDF copy.")


def create_form(source,initial=""):
    import hashlib
    form_id="create_"+source+hashlib.sha256(initial.encode()).hexdigest()[:10]
    with st.form(form_id):
        title=st.text_input("Project name",max_chars=120)
        brief=st.text_area("Project brief",value=initial,key="brief"+form_id,height=140,max_chars=12000,
                           placeholder="Describe the work, inputs and expected output.")
        ai=st.checkbox("Ask Gemini to plan this project")
        st.caption("AI planning sends the brief to Gemini. Leave unchecked for a local checklist.")
        submit=st.form_submit_button("Create project",type="primary")
    if submit:
        if not brief.strip():
            st.warning("Enter the work you want to plan.")
            return
        try:
            steps=work.generate(brief) if ai else None
        except Exception:
            st.error("AI planning failed. Check Gemini access or use the local checklist.")
            return
        open_project(work.plan(title.strip() or brief.strip().splitlines()[0],brief,source,steps))


def projects():
    all_projects=work.items("projects")
    done=lambda p:sum(x["status"]=="Done" for x in p["steps"])
    with st.expander("New project", expanded=not all_projects):
        create_form("Manual")
    if not all_projects: return
    if "project" in st.session_state:
        st.session_state.pop("project_picker",None)
        st.session_state.pop("project")
    keys=list(all_projects)
    selected=st.session_state.get("project")
    key=st.selectbox("Open project",keys,
        format_func=lambda k:all_projects[k]["title"],key="project_picker")
    p=all_projects[key]
    n=done(p)
    st.progress(n/len(p["steps"]),text=f'{n} of {len(p["steps"])} tasks complete · {p["source"]}')
    with st.expander("Project brief"):
        st.text(p["brief"])
        st.download_button("Save brief to laptop",p["brief"],"brief.txt",key="brief_"+key)
    st.caption("Draft sends the brief and selected task to Gemini. Review the result before marking it done.")
    for i,step in enumerate(p["steps"]):
        uid=f"{key}_{i}"
        with st.container(border=True):
            st.text(f'{i+1}. {step["task"]}')
            left,right=st.columns([3,2])
            options=["To do","In progress","Blocked","Done"]
            status=left.selectbox("Status",options,index=options.index(step["status"]),key="state"+uid,label_visibility="collapsed")
            if status!=step["status"]:
                step["status"]=status
                work.put("projects",p,key)
                st.rerun()
            if right.button("Draft with Gemini",key="draft"+uid,width="stretch"):
                try:
                    with st.spinner("Preparing draft…"):
                        draft=work.generate(p["brief"],step["task"])
                except Exception:
                    st.warning("No draft returned. Check your key, connection or quota.")
                else:
                    step["result"]=(step["result"]+"\n\n"+draft).strip()
                    if status=="To do": step["status"]="In progress"
                    work.put("projects",p,key)
                    st.session_state.pop("state"+uid,None)
                    st.session_state.pop("notes"+uid,None)
                    st.rerun()
            with st.expander("Review draft & notes" if step["result"] else "Add a note"):
                note=st.text_area("Work product",value=step["result"],key="notes"+uid)
                if st.button("Save notes",key="save"+uid):
                    step["result"]=note
                    work.put("projects",p,key)
                    st.rerun()
    with st.form("task_"+key,clear_on_submit=True):
        task=st.text_input("Add a task",max_chars=350)
        if st.form_submit_button("Add task") and task.strip():
            p["steps"].append(dict(task=task,status="To do",result=""))
            work.put("projects",p,key)
            st.rerun()
    sections=[("Brief",p["brief"]),("Progress",f'{n} of {len(p["steps"])} complete')]
    sections += [(s["status"]+" · "+s["task"],s["result"]) for s in p["steps"]]
    download(p["title"],sections,"project-report")


def jobs():
    saved=work.items("preferences").get("search",{})
    st.caption("Python roles from Infopark Kerala plus listings from Remotive and Arbeitnow. Remotive listings are delayed by 24 hours. Check each posting for eligibility.")
    with st.form("filters"):
        terms=st.text_input("Job keywords · match any, separated by commas",saved.get("terms","Python"))
        location=st.text_input("Location contains",saved.get("location","Kochi"),placeholder="Leave blank for all locations")
        remote=st.checkbox("Remote only",saved.get("remote",False))
        auto=st.checkbox("Automatically refresh this search every 12 hours",saved.get("auto",True))
        st.caption("Automatic updates run while Luttapi is running. Only public listings are fetched. Your filters stay local.")
        submitted=st.form_submit_button("Save & search",type="primary")
    if submitted:
        work.put("preferences",dict(terms=terms,location=location,remote=remote,auto=auto),"search")
        work.refresh()
    cache=work.items("feeds")
    for src,f in cache.items():
        if f.get("error"): st.warning(src[5:]+" unavailable. Any existing results are from the last successful search.")
    if not cache:
        st.info("Save a search to load listings.")
        return
    result=work.matches(terms,location,remote)
    stamp=max((x.get("fetched",0) for x in cache.values()),default=0)
    if stamp: st.caption("Last fetch · "+datetime.fromtimestamp(stamp).strftime("%d %b %Y, %I:%M %p"))
    st.subheader(f"{len(result)} matches")
    if terms.lower().strip()=="python" and location.strip().lower()=="kochi":
        st.caption("Includes related Python engineering and lead roles. Check the role and required experience before applying.")
    if not result:
        st.info("Try fewer filters or clear the keywords to see all listings.")
        return
    if len(result)<=10:
        for row in result:
            with st.container(border=True):
                st.write(row["Role"])
                st.caption(row["Company"]+" · "+row["Location"]+(" · Apply by "+row["Deadline"] if row["Deadline"] else ""))
                st.link_button("View on "+row["Source"],row["Link"])
    st.dataframe(pd.DataFrame(result),hide_index=True,column_config={"Link":st.column_config.LinkColumn(display_text="Open job")})
    download("Job search",[("Search",terms+" · "+(location or "All locations")),("Listings",result)],"job-report")
    role=st.selectbox("Track a job",range(len(result)),format_func=lambda i:result[i]["Role"]+" · "+result[i]["Company"])
    if st.button("Create application checklist"):
        job=result[role]
        open_project(work.plan(job["Role"]+" · "+job["Company"],job["Role"]+"\n"+job["Company"]+"\n"+job["Link"],"Jobs",
            ["Review the listing and eligibility","Tailor the CV","Draft a cover letter","Review and submit the application manually","Record the response"]))


def read_data(data,name):
    if len(data)>10_000_000: raise ValueError
    file=io.BytesIO(data)
    if name.lower().endswith(".xlsx"):
        with zipfile.ZipFile(file) as book:
            if sum(f.file_size for f in book.infolist())>40000000: raise ValueError
        file.seek(0)
        df=pd.read_excel(file,engine="openpyxl",nrows=50001)
    else: df=pd.read_csv(file,nrows=50001)
    if df.empty or len(df)>50000 or len(df.columns)>150: raise ValueError
    df.columns=[str(c) for c in df.columns]
    return df


def analysis():
    st.caption("Local processing · CSV or first Excel sheet · up to 10 MB, 50,000 rows and 150 columns.")
    upload=st.file_uploader("Choose a spreadsheet",type=["csv","xlsx"],max_upload_size=10)
    if upload is None: return
    try:
        df=read_data(upload.getvalue(),upload.name)
    except Exception:
        st.error("Could not read this file. Check the size, sheet, and UTF-8 encoding for CSV.")
        return
    stats={"Rows":len(df),"Columns":len(df.columns),"Missing cells":int(df.isna().sum().sum()),"Duplicate rows":int(df.duplicated().sum())}
    for col,(name,val) in zip(st.columns(4),stats.items()): col.metric(name,val)
    st.dataframe(df.head(25),hide_index=True)
    numeric=df.select_dtypes(include="number")
    summary=df.isna().sum().to_frame("Missing")
    if len(numeric.columns):
        summary=summary.join(numeric.agg(["min","mean","max","sum"]).T.round(3))
    summary=summary.rename_axis("Column").reset_index()
    st.subheader("Column summary")
    st.dataframe(summary,hide_index=True)
    summary=summary.astype(object).where(summary.notna(),"")
    sections=[("Overview",[stats]),("Column summary",summary.to_dict("records"))]
    if len(numeric.columns):
        col=st.selectbox("Measure",numeric.columns.tolist())
        group=st.selectbox("Group by",["Row order"]+[s for s in df.columns if s!=col])
        if group=="Row order":
            st.line_chart(df[col].head(300),color="#db321f")
            st.caption("First 300 rows at most")
        else:
            totals=df.groupby(group,dropna=False)[col].sum().nlargest(20)
            st.bar_chart(totals,color="#db321f")
            sections.append(("Top 20 totals · "+col+" by "+group,totals.reset_index().to_dict("records")))
    download(upload.name,sections,"analysis-report")


def whatsapp():
    st.info("Manual import · Live WhatsApp is not connected. Only use messages you are allowed to process.")
    folder=work.poll_inbox()
    with st.expander("Laptop inbox · import selected .txt briefs"):
        st.write("Save one UTF-8 text file per project here. Luttapi lists it for review when you open this page. Nothing runs automatically from a message.")
        st.code(str(folder), language=None)
        st.button("Check inbox")
    inbox=work.items("inbox")
    choice=st.selectbox("Saved message",[""]+list(inbox),format_func=lambda i:inbox[i]["name"] if i else "Paste a new brief") if inbox else ""
    f=st.file_uploader("Optional WhatsApp chat export (.txt)",type=["txt"])
    text=inbox[choice]["message"] if choice else ""
    if f:
        lines=[x for x in f.getvalue()[:2000000].decode("utf-8-sig",errors="replace").splitlines() if x.strip()]
        if lines:
            chosen=st.selectbox("Select one message",list(reversed(lines)),format_func=lambda s:s[:110])
            text=chosen[:12000]
    st.caption("Paste or edit the project message below. Remove private details before using AI. No messages are sent back.")
    create_form("WhatsApp",text)


def render(page):
    st.html('<div class="sectionlabel">Luttapi &nbsp; / &nbsp; Workspace</div>')
    st.header(page)
    {"Projects":projects,"Jobs":jobs,"Data analysis":analysis,"WhatsApp":whatsapp}[page]()
