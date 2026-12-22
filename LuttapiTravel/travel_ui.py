from datetime import date,timedelta
from html import escape as e
from urllib.parse import quote_plus
import streamlit as st
from . import travel_data as td

@st.cache_data(ttl=14400,show_spinner=False,max_entries=60)
def get_guide(slug):
    return td.lookup(slug)


def maps(name):
    return "https://www.google.com/maps/search/?api=1&query="+quote_plus(name)


def page_style():
    st.html("""<style>
    .tripgrid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:18px}
    .tripcard{border-radius:18px;background:#fffefa;border:1px solid #eddfcd;overflow:hidden;box-shadow:0 5px 14px #92634209}
    .tripcard img{width:100%;height:170px;object-fit:cover;display:block}
    .triptext{padding:15px 17px;color:#34211b;font-size:16px;font-weight:650;line-height:1.4}
    .triptext small{display:block;color:#765542;font-size:13px;font-weight:400;margin:6px 0}
    .triptext a,.spot a{color:#b4361b!important;font-size:13px;text-decoration:none!important}
    .triptext strong{display:block;margin:7px 0;color:#196350}
    .spot{border-left:3px solid #e03d26;padding:3px 16px;margin:8px 0 20px;background:#fffaf4;color:#372721}
    .spot p{margin:8px 0}
    .triphero{border-radius:20px;padding:25px;color:#fff;background-size:cover;background-position:50% 46%;min-height:205px;display:flex;flex-direction:column;justify-content:end}
    .triphero b{font:52px/1.1 Georgia,serif;letter-spacing:-1px}.triphero small{font-size:14px;margin:6px 0}
    @media(max-width:620px){.tripgrid{grid-template-columns:1fr}.triphero b{font-size:38px}.triphero{min-height:165px}}
    </style>""")


def cards(rows,kind,dest):
    html='<div class="tripgrid">'
    for row in rows:
        name=e(row["name"])
        link=e(row['link'])
        image=f'<a href="{link}" target="_blank" rel="noopener noreferrer"><img loading="lazy" referrerpolicy="no-referrer" alt="{name}" src="{e(row["photo"])}"></a>' if row['photo'] else ''
        tags=e(" · ".join(row["tags"]))
        price=e(row['price'])
        source=e(row["source"])
        extra=f'<a target="_blank" rel="noopener noreferrer" href="{maps(row["name"]+" "+dest)}">Map ↗</a>' if kind!="Packages" else ""
        html+=f"""<div class="tripcard">{image}<div class="triptext">{name}
        <small>{tags}</small><strong>{price}</strong>
        <a href="{link}" target="_blank" rel="noopener noreferrer">{'View hotel' if kind=='Hotels' else 'Details'} ↗</a>
        &nbsp; {extra}<small>Listed by {source}</small></div></div>"""
    st.html(html+'</div>')


def render():
    page_style()
    st.html('<div class="sectionlabel">Luttapi &nbsp; / &nbsp; Travel agent</div>')
    st.header("Plan a trip")
    saved=st.session_state.get("travel_selection",("Dubai",date.today()+timedelta(days=7),3,"Highlights"))
    styles=["Highlights","Adventure","Family","Culture","Relaxed"]
    with st.form("trip"):
        name=st.text_input("Destination",value=saved[0],max_chars=70,placeholder="Enter a city or holiday destination")
        c1,c2,c3=st.columns([2,1,2])
        start=c1.date_input("Start",value=max(saved[1],date.today()),min_value=date.today())
        days=c2.number_input("Days",1,10,saved[2])
        style=c3.selectbox("Interests",styles,index=styles.index(saved[3]))
        submit=st.form_submit_button("Explore destination",type="primary",icon=":material/explore:")
    if submit:
        if not td.normalize(name):
            st.warning("Try the English spelling of your destination.")
            return
        saved=(name.strip(),start,days,style)
        st.session_state.travel_selection=saved
    dest,start,days,style=saved
    slug=td.normalize(dest)
    with st.spinner("Looking for sights, stays and tour packages…"):
        data=get_guide(slug)
    places=data["Places"]
    photo=next((r['photo'] for r in places if r["photo"]),"")
    if slug=="dubai":
        photo=next((r['photo'] for r in places if r['name']=="Dubai Marina Waterfront" and r["photo"]),photo)
    end=start+timedelta(days=days-1)
    st.html(f"""<div class="triphero" style="background-color:#4c3129;background-image:linear-gradient(0deg,rgba(22,16,14,.85),rgba(18,18,25,.08)),url('{e(photo)}')">
        <b>{e(dest.title())}</b><small>{start:%d %b} – {end:%d %b %Y} &nbsp; · &nbsp; {days} day{'s' if days>1 else ''} &nbsp; · &nbsp; {style}</small></div>""")
    st.caption("Dates shape the suggested plan. Prices are indicative listings, not quotes for your dates. Check schedules, availability and fees with the providers.")
    choice=st.radio("Explore",["Places","Activities","Programmes","Packages","Hotels","Itinerary"],horizontal=True,label_visibility="collapsed",key="category_"+slug)
    if choice=="Itinerary":
        if not places and not data["Activities"]:
            st.warning("No stops found. Try a nearby city or a different spelling.")
            return
        plan=td.itinerary(data,slug,days,style)
        st.caption("Suggested stops only. Check routes and opening hours before travelling.")
        report=[dest+" · "+style]
        for i,group in enumerate(plan):
            day=start+timedelta(days=i)
            heading=f"Day {i+1} · {day:%a, %d %b}"
            report.append(heading)
            html=""
            for row in group:
                html+=f'<p>{e(row["name"])} &nbsp; <a href="{maps(row["name"]+" "+dest)}" target="_blank" rel="noopener noreferrer">Map ↗</a></p>'
                report.append(row['name']+" — "+row["link"])
            if not html:
                html="Free day"
                report.append(html)
            st.html(f'<div class="spot"><b>{heading}</b>{html}</div>')
        st.download_button("Download itinerary","\n".join(report),slug+"-itinerary.txt")
        with st.expander("Ask Luttapi to tailor the itinerary"):
            needs=st.text_input("Preferences",placeholder="Easy walks, vegetarian food, travelling with parents")
            st.caption("Only your trip details, preferences and available stops are sent to Gemini when you click below.")
            if st.button("Personalise with Gemini",type="primary"):
                from gemini_key import read_key
                from gemini_step3 import ask
                key=read_key()
                if not key:
                    st.warning("Gemini key is missing. You can still use the suggested plan.")
                else:
                    try:
                        query="\n".join(report)+"\nPreferences: "+needs+"\nAvailable stops: "+", ".join(p["name"] for p in places)
                        answer=ask(key,query,system_prompt="You are Luttapi, a travel planner. Tailor this day-by-day plan to the user. Only use listed stops. Group nearby sights. Do not claim confirmed tickets, event times, transfers, prices or openings. Respect the requested language. No unrelated examples.")
                        st.write(answer)
                        st.download_button("Save personalised plan",answer,slug+"-custom.txt",on_click="ignore")
                    except (OSError,ValueError):
                        st.warning("Could not personalise the trip. The suggested plan remains available.")
        return
    rows=data[choice]
    if choice=="Programmes":
        st.caption("Venues and programme ideas. Use the calendar to check actual dates.")
        cal="https://www.visitdubai.com/en/festivals-and-events/dubai-events-calendar" if slug=="dubai" else "https://www.google.com/search?q="+quote_plus(dest+" official events calendar "+start.strftime("%B %Y"))
        st.link_button("Check event calendar",cal)
    if choice=="Packages":
        st.link_button("Compare guided tours","https://www.getyourguide.com/s/?q="+quote_plus(dest))
    if choice=="Hotels":
        st.link_button("Search stays by date","https://www.booking.com/searchresults.html?ss="+quote_plus(dest)+"&checkin="+str(start)+"&checkout="+str(start+timedelta(days=max(1,days-1))))
    if not rows:
        st.info("No verified listings in this category. Try the nearest city or check the destination directly.")
        st.link_button("Search this area",maps(dest+" "+choice))
        return
    st.caption(f"{len(rows)} listings · Select an image for details.")
    page=st.selectbox("Show results",list(range(0,len(rows),8)),format_func=lambda j:f"{j+1}–{min(j+8,len(rows))}",key=slug+choice) if len(rows)>8 else 0
    cards(rows[page:page+8],choice,dest)
    st.caption("Images and listing details from the linked travel providers. Some locations have limited coverage.")
