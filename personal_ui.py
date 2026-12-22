import logging
import threading
import time
from datetime import datetime
from html import escape
import streamlit as st
import personal_store as store


def monitor():
    while True:
        try:
            for uid in store.due():
                store.check(uid)
        except Exception:
            logging.exception("Luttapi job monitor could not finish a check")
        time.sleep(60)


@st.cache_resource(show_spinner=False)
def start():
    store.init()  # includes recovery records
    thread=threading.Thread(target=monitor,name="LuttapiJobAlerts",daemon=True)
    thread.start()
    return thread


def logout():
    st.session_state.clear()


def login(mascot):
    start()
    if "account" in st.session_state:
        if valid_session():
            return st.session_state.account
        logout()
    st.html("""<style>
    .st-key-entry{max-width:455px;margin:3vh auto 0;background:#fffefa;border:1px solid #f1d9ca;border-radius:26px;padding:26px 30px;box-shadow:0 18px 58px #73371712}
    .entryhead{text-align:center;color:#342019}.entryhead .mascot{display:block;margin:auto}
    .entryhead strong{display:block;font-size:32px;letter-spacing:-1px}.entryhead p{color:#826153;font-size:14px}
    .st-key-entry button[kind=primaryFormSubmit]{background:#ce361e;color:white;border-radius:14px;min-height:44px}
    .st-key-entry button[kind=primaryFormSubmit] p{color:white!important}
    .st-key-entry [data-testid=stForm]{padding:0;border:none}
    </style>""")
    with st.container(key="entry"):
        st.html(f'<div class="entryhead">{mascot(100)}<strong>Welcome to Luttapi</strong><p>Travel plans, job alerts and data analysis</p></div>')
        if st.session_state.pop("reset_done",False):
            st.success("Password reset. Sign in with your new password, then create a fresh recovery code.")
        if st.session_state.get("recovering"):
            reset_form()
            st.stop()
        mode=st.radio("Account",["Sign in","Create account"],horizontal=True,label_visibility="collapsed")
        signup=mode=="Create account"
        form="create" if signup else "signin"
        attempt=st.session_state.get("login_attempt",0)
        message=st.session_state.pop("login_error",None)
        if message and message[0]==form:
            st.error(message[1])
        with st.form(form,clear_on_submit=False):
            name=st.text_input("Username",key=form+"_name",autocomplete="username",
                               placeholder="Your Luttapi username")
            st.caption("3–40 letters or numbers. Dots, hyphens and underscores are allowed." if signup else "Enter the username you created on this computer. Email sign-in is unavailable.")
            password=st.text_input("Password",type="password",max_chars=256,key=f"{form}_pw_{attempt}",autocomplete="new-password" if signup else "current-password")
            if signup:
                st.caption("Use at least 4 characters. This account is local to this computer.")
                confirm=st.text_input("Confirm password",type="password",key=f"confirm_{attempt}",autocomplete="new-password")
            submit=st.form_submit_button(mode,type="primary",width="stretch")
        if not signup:
            if st.button("Forgot password?",type="tertiary",key="forgot"):
                st.session_state.recovering=True
                st.rerun()
        if submit:
            try:
                if signup and password!=confirm:raise ValueError("The passwords do not match.")
                account=store.authenticate(name,password,signup)
            except ValueError as exc:
                st.session_state.login_attempt=attempt+1
                st.session_state.login_error=(form,str(exc))
                st.rerun()
            else:
                logout()
                st.session_state.account=account
                st.session_state.auth_stamp=store.session_stamp(account[0])
                if signup:st.session_state.setup_tip=True
                st.rerun()
    st.stop()


def stamp(value):
    return datetime.fromtimestamp(value).strftime("%d %b %Y, %I:%M %p")


@st.fragment(run_every=60)
def bell():
    if not valid_session():st.rerun()
    uid=st.session_state.account[0]
    unread=sum(r["unread"] for r in store.notifications(uid))
    if st.button(f"Notifications ({unread})",icon=":material/notifications:",width="stretch",key="nav_alerts"):
        st.session_state.page="Notifications"
        st.rerun()


@st.fragment(run_every=60)
def inbox(uid):
    if not valid_session():st.rerun()
    st.header("Job notifications")
    w=store.watch(uid)
    if w:
        p=w["prefs"]
        with st.container(border=True):
            st.text((p["role"] or "Skill matches")+" · "+(p["loc"] or "All locations")+(" · Remote only" if p["remote"] else ""))
            st.caption("Skills · "+(", ".join(p["selected"]) or "Title only"))
            st.caption("Last check · "+stamp(w["checked"])+" · "+w["status"])
            st.caption("Hourly while Luttapi runs on this laptop. New listings are identified by their link.")
            if st.button("Check now",icon=":material/refresh:"):
                with st.spinner("Checking for new matches…"):
                    n=store.check(uid)
                st.session_state.check_message=f"{n} new matches" if n is not None else "Job sources unavailable. Try again later."
                st.rerun()
            if "check_message" in st.session_state:st.info(st.session_state.pop("check_message"))
            with st.expander("Manage alerts"):
                st.caption("Run a new search with alerts enabled to replace your saved preferences.")
                if st.button("Stop alerts and clear my saved search and inbox"):
                    store.stop(uid)
                    st.rerun()
    else:
        st.info("Upload your résumé in Job Luttapi and run a search with alerts enabled.")
    if st.button("Open Job Luttapi",icon=":material/business_center:"):
        st.session_state.page="Job Luttapi"
        st.rerun()
    jobs=store.notifications(uid)
    if not jobs and w:st.info("No new listings yet. Your first search sets the starting point.")
    if any(j["unread"] for j in jobs) and st.button("Mark all as read"):
        store.mark_read(uid)
        st.rerun()
    for j in jobs:
        with st.container(border=True):
            st.caption(("NEW · " if j["unread"] else "")+stamp(j["found"])+" · "+j["Source"])
            st.html("<b>"+escape(j["Role"])+"</b>")
            st.text(j["Company"]+" · "+j["Location"])
            st.text("Match · "+j["Skills"])
            if j["Apply by"]:st.caption("Apply by "+j["Apply by"])
            st.link_button("View opening & apply",j["Link"])


@st.dialog("Change password")
def password_dialog():
    uid, username = st.session_state.account
    st.caption(f"Signed in as {username} · Use at least 4 characters.")
    with st.form("change_password",clear_on_submit=True):
        current=st.text_input("Current password",type="password",autocomplete="current-password",max_chars=256)
        new=st.text_input("New password",type="password",autocomplete="new-password",max_chars=256)
        confirm=st.text_input("Confirm new password",type="password",autocomplete="new-password",max_chars=256)
        submit=st.form_submit_button("Save password",type="primary",width="stretch")
    if submit:
        try:
            store.change_password(uid,current,new,confirm)
        except ValueError as exc:
            st.error(str(exc))
        else:
            st.session_state.auth_stamp=store.session_stamp(uid)
            st.session_state.password_updated=True
            st.rerun()


def valid_session():
    state=st.session_state
    return "account" in state and state.get("auth_stamp")==store.session_stamp(state.account[0])


def reset_form():
    st.subheader("Reset password")
    st.caption("Use the one-time code saved from your account menu. If you have no code, sign in with your current password and select ⋮ → Recovery code.")
    with st.form("recover",clear_on_submit=True):
        name=st.text_input("Username",max_chars=40,autocomplete="username")
        code=st.text_input("Recovery code",type="password",max_chars=80,autocomplete="off")
        new=st.text_input("New password",type="password",max_chars=256,autocomplete="new-password")
        confirm=st.text_input("Confirm new password",type="password",max_chars=256,autocomplete="new-password")
        submit=st.form_submit_button("Reset password",type="primary",width="stretch")
    if submit:
        try:
            store.recover(name,code,new,confirm)
        except ValueError as exc:
            st.error(str(exc))
        else:
            logout()
            st.session_state.reset_done=True
            st.rerun()
    if st.button("Back to sign in",width="stretch"):
        logout()
        st.rerun()


@st.dialog("Recovery code")
def recovery_dialog():
    if not valid_session():st.rerun()
    st.write("Generate a single-use code for Forgot password. A new code replaces your previous one.")
    with st.form("issue_code",clear_on_submit=True):
        password=st.text_input("Current password",type="password",max_chars=256,autocomplete="current-password")
        submit=st.form_submit_button("Generate recovery code",type="primary")
    if submit:
        try:
            code=store.issue_code(st.session_state.account[0],password)
        except ValueError as exc:
            st.error(str(exc))
        else:
            st.success("Save this code privately before closing. It is displayed only once.")
            st.code(code,language=None)
