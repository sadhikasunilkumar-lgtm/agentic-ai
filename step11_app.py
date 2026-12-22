import streamlit as st
from urllib.error import HTTPError

from gemini_key import read_key
from agent_tools import ask
from step9_tools import get_date, get_time


CHAT_PROMPT = """
Your name is Luttapi. Use that name when asked who you are.
Answer directly and briefly in plain English by default. Use Malayalam script
only when the current message explicitly requests Malayalam, including requests
in Manglish like 'malayalathil parayu'. If asked for Malayalam, use only
Malayalam unless both languages were requested. Include examples, sample code
or analogies only if requested. Do not add automatic headings or translations.
Use the previous turn to resolve follow-ups like 'example tharu' or requests
to translate. For an example request alone, give just the requested example.
Do not carry language or example requests over to unrelated questions.
"""


def get_answer(question, chat):
    q = question.lower().strip().rstrip("?!.").strip()
    clean = q
    for phrase in ("in malayalam", "malayalathil parayu", "malayalathil",
                   "മലയാളത്തിൽ പറയൂ", "മലയാളത്തിൽ", "malayalam"):
        clean = clean.replace(phrase, "")
    malayalam = clean != q
    q = clean.strip(" ,?!.")
    if q in ("today date", "today's date", "what is today's date", "date", "ഇന്നത്തെ തീയതി"):
        today = get_date()
        if malayalam:
            return f"ഇന്നത്തെ തീയതി {today['date']} ആണ്."
        return f"Today is {today['day']}, {today['date']}."
    if q in ("time", "current time", "what is the current time", "സമയം", "ഇപ്പോൾ സമയം"):
        current = get_time()["time"]
        if malayalam:
            return f"ഇപ്പോഴത്തെ സമയം {current} ആണ്."
        return f"The current time is {current}."

    key = read_key()
    if not key:
        st.error("Gemini key missing. Run python gemini_key.py in your terminal.")
        st.stop()
    history = [
        {"role": "model" if role == "assistant" else "user", "parts": [{"text": text}]}
        for role, text in chat[-2:]
    ]
    return ask(key, question, system_prompt=CHAT_PROMPT, history=history)


from pathlib import Path
from html import escape
from base64 import b64encode
from uuid import uuid4

LOGO = Path(__file__).with_name("flying-luttapi.png")
st.set_page_config(page_title="Luttapi", page_icon=str(LOGO), layout="wide")
st.html(Path(__file__).with_name("assistant_theme.css"))
logo_data = b64encode(LOGO.read_bytes()).decode("ascii")
st.html(f'<style>.mascot, .stMain::before {{background-image:url("data:image/png;base64,{logo_data}")}}</style>')


def mascot(size):
    return f'<span class="mascot" aria-hidden="true" style="width:{size}px;height:{size}px"></span>'


if st.context.ip_address not in ("127.0.0.1", "::1", "::ffff:127.0.0.1", None):
    st.error("Open this personal workspace on localhost.")
    st.stop()

import personal_store as store
import personal_ui
uid, username = personal_ui.login(mascot)

from LuttapiTravel import travel_ui
import resume_agent


def select_agent(name):
    st.session_state.page=name
    st.session_state.pop("pending",None)


state = st.session_state
if "next_view" in state:
    state.page=state.pop("next_view")
if state.get("page") not in ("Travel Luttapi","Job Luttapi","Analysis Luttapi","Notifications","Chat"):
    state.page="Chat"
# Page-specific light and active navigation, shared by desktop and mobile.
accent, active = {
    "Chat": ("255 170 117", "newchat"),
    "Travel Luttapi": ("77 195 181", "nav_flight_takeoff"),
    "Job Luttapi": ("255 181 70", "nav_business_center"),
    "Analysis Luttapi": ("168 152 242", "nav_bar_chart"),
    "Notifications": ("255 132 145", "nav_alerts"),
}[state.page]
st.html(f"""<style>
.stApp {{ --glow: {accent}; }}
.st-key-{active}:not(.st-key-newchat) button {{
    background: #ffe1d3 !important; color: #982813 !important;
    box-shadow: inset 3px 0 #d53b20;
}}
</style>""")
if "active_id" not in state:
    state.active_id=None


def switch_chat(index=None):
    state.page="Chat"
    state.active_id = index
    state.pop("pending", None)


def suggest(text):
    state.pending = text


@st.dialog("Clear this chat?")
def confirm_clear(key):
    st.write("This removes the selected conversation from this app’s saved history.")
    if st.button("Clear permanently", type="primary"):
        store.remove(uid,key)
        switch_chat()
        st.rerun()


threads = store.chats(uid)
chat = threads.get(state.active_id, [])
with st.sidebar:
    st.html(f'<div class="brand">{mascot(44)} Luttapi</div>')
    st.button("New chat", icon=":material/add:", key="newchat", type="primary",
              width="stretch", on_click=switch_chat)
    with st.expander("Personal Luttapi", expanded=True, icon=":material/person:"):
        for name,icon in [("Travel Luttapi","flight_takeoff"),("Job Luttapi","business_center"),("Analysis Luttapi","bar_chart")]:
            st.button(name,icon=f":material/{icon}:",key="nav_"+icon,width="stretch",
                      on_click=select_agent,args=(name,))
    personal_ui.bell()
    search = st.text_input("Search chats", placeholder="Search chats", label_visibility="collapsed",
                           icon=":material/search:").strip().casefold()
    st.html('<div class="sectionlabel">Recent chats</div>')
    found = False
    for i, messages in threads.items():
        title = "Earlier conversations" if i == "previous" else " ".join(messages[0][1].split())
        if search and search not in title.casefold() and not any(search in t.casefold() for _, t in messages):
            continue
        found = True
        title = title[:32] + ("…" if len(title) > 32 else "")
        label = "".join(("\\" + ch if ch in "[]*_<>$" else ch) for ch in title)
        st.button(label, icon=":material/chat_bubble_outline:", width="stretch",
                  key=f"thread_{i}", on_click=switch_chat, args=(i,))
    if not found:
        st.html('<div class="hint">No matching chats</div>' if search else '<div class="hint">Your saved chats will appear here.</div>')
    with st.container(horizontal=True, vertical_alignment="center", key="account_footer"):
        st.html(f'<div class="profile"><span>{escape(username[0].upper())}</span><div class="account_name">{escape(username)}<small>Personal workspace</small></div></div>')
        with st.popover("⋮",key="account_menu",help="Account options",width="content"):
            edit_password=st.button("Change password",icon=":material/lock_reset:",width="stretch")
            setup_code=st.button("Recovery code",icon=":material/key:",width="stretch")
            st.button("Sign out",icon=":material/logout:",width="stretch",on_click=personal_ui.logout)

if state.pop("setup_tip",False):
    st.info("Set up password recovery from the ⋮ menu beside your name → Recovery code.")
if setup_code:
    personal_ui.recovery_dialog()
elif edit_password:
    personal_ui.password_dialog()
if state.pop("password_updated",False):
    st.toast("Password changed successfully.")

if state.page!="Chat":
    if state.page=="Travel Luttapi":
        travel_ui.render()
    elif state.page=="Job Luttapi":
        resume_agent.render(uid)
    elif state.page=="Notifications":
        personal_ui.inbox(uid)
    else:
        from work_pages import analysis
        st.header("Analysis Luttapi")
        analysis()
    st.stop()

st.html(f'<style>.st-key-thread_{state.active_id} button {{background:#ffdfd3!important;color:#a82518!important}}</style>')
with st.container(horizontal=True, vertical_alignment="center", key="topbar"):
    st.html('<div class="model"><i></i> Gemini 3.1 Flash-Lite</div>')
    if chat:
        if st.button("Clear chat", icon=":material/delete_outline:", key="clear"):
            confirm_clear(state.active_id)

typed = st.chat_input("Ask Luttapi anything…")
question = state.pop("pending", None) or typed
if not chat and not question:
    st.html(f"""<div class="welcome">{mascot(108)}
        <h1>Welcome to <em>Luttapi</em></h1>
        <p>What would you like to do today?</p></div>""")
    suggestions = [
        ("flight_takeoff", "Travel Luttapi"),
        ("business_center", "Job Luttapi"),
        ("bar_chart", "Analysis Luttapi")
    ]
    for i, (column, (icon, text)) in enumerate(zip(st.columns(3), suggestions)):
        column.button(text, icon=f":material/{icon}:", width="stretch",
                      key=f"prompt{i}", wrap=True, on_click=select_agent, args=(text,))


def show_message(role, text):
    if role == "user":
        st.html('<div class="userbubble">' + escape(text) + '</div>')
    else:
        st.html(f'<div class="author">{mascot(32)} Luttapi</div>')
        st.markdown(text)


for role, text in chat:
    show_message(role, text)

if question and question.strip():
    show_message("user", question)
    try:
        with st.spinner("Preparing your answer…"):
            answer = get_answer(question, chat)
    except HTTPError as error:
        if error.code == 429:
            st.error("Gemini usage limit reached. Try again later.")
        elif error.code in (401, 403):
            st.error("Check your Gemini key and project access.")
        else:
            st.error(f"Gemini request failed (HTTP {error.code}).")
        st.stop()
    except (OSError, ValueError):
        st.error("Could not get an answer. Check your connection and saved key.")
        st.stop()
    state.active_id = state.active_id or uuid4().hex
    store.save(uid,state.active_id, chat + [("user", question), ("assistant", answer)])
    st.rerun()
