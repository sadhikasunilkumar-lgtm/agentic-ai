"""Local account records, private conversations and per-user job inboxes."""
import hashlib, hmac, json, os, re, sqlite3, time
from contextlib import contextmanager
from pathlib import Path
from uuid import uuid4

DB = Path(os.environ.get("LOCALAPPDATA",Path.home())) / "SadhikaAI" / "personal.sqlite3"


@contextmanager
def db():
    DB.parent.mkdir(exist_ok=True,parents=True)
    conn=sqlite3.connect(DB, timeout=15)
    conn.row_factory=sqlite3.Row
    try:
        with conn:
            yield conn
    finally:
        conn.close()


def init():
    with db() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS users(id TEXT PRIMARY KEY,name TEXT UNIQUE COLLATE NOCASE,salt BLOB,digest BLOB);
        CREATE TABLE IF NOT EXISTS recovery(uid TEXT PRIMARY KEY, digest BLOB NOT NULL);
        CREATE TABLE IF NOT EXISTS attempts(name TEXT PRIMARY KEY,failures INTEGER,until_at REAL);
        CREATE TABLE IF NOT EXISTS chats(uid TEXT,id TEXT,updated INTEGER,body TEXT,PRIMARY KEY(uid,id));
        CREATE TABLE IF NOT EXISTS watches(uid TEXT PRIMARY KEY,version TEXT,prefs TEXT,checked REAL,status TEXT);
        CREATE TABLE IF NOT EXISTS seen(uid TEXT,url TEXT,PRIMARY KEY(uid,url));
        CREATE TABLE IF NOT EXISTS inbox(uid TEXT,url TEXT,job TEXT,created REAL,unread INTEGER,PRIMARY KEY(uid,url));
        """)


def derive(password,salt):
    return hashlib.scrypt(password.encode(),salt=salt,n=32768,r=8,p=3,maxmem=67108864)


def authenticate(name,password,signup=False):
    name=name.strip()
    if not name:
        raise ValueError("Enter your username.")
    if "@" in name:
        raise ValueError("Use your local Luttapi username, not an email address.")
    if any(ch.isspace() for ch in name):
        raise ValueError("Usernames cannot contain spaces. Enter the username you registered.")
    if not re.fullmatch(r"[A-Za-z0-9_.-]{3,40}",name):
        raise ValueError("Use 3–40 letters, numbers, dots, hyphens or underscores.")
    if not password:
        raise ValueError("Enter your password.")
    if len(password)>256 or (signup and len(password.strip())<4):
        raise ValueError("Choose a password with 4–256 characters.")
    with db() as c:
        if signup:
            uid,salt=uuid4().hex,os.urandom(16)
            try:
                c.execute("INSERT INTO users VALUES(?,?,?,?)",(uid,name,salt,derive(password,salt)))
            except sqlite3.IntegrityError:
                raise ValueError("This username is taken. Try another or sign in.") from None
            return uid,name
        attempt=c.execute("SELECT * FROM attempts WHERE name=?",(name.lower(),)).fetchone()
        if attempt and attempt["until_at"]>time.time():
            raise ValueError("Too many attempts. Try again in a minute.")
        user=c.execute("SELECT * FROM users WHERE name=?",(name,)).fetchone()
        digest=derive(password,user["salt"] if user else os.urandom(16))
        if user and hmac.compare_digest(user["digest"],digest):
            c.execute("DELETE FROM attempts WHERE name=?",(name.lower(),))
            return user["id"],user["name"]
        fails=attempt["failures"]+1 if attempt else 1
        c.execute("INSERT OR REPLACE INTO attempts VALUES(?,?,?)",(name.lower(),fails%5,time.time()+60 if fails>=5 else 0))
    raise ValueError("Incorrect username or password.")


def chats(uid):
    with db() as c:
        return {r["id"]:json.loads(r["body"]) for r in c.execute("SELECT * FROM chats WHERE uid=? ORDER BY updated DESC",(uid,))}


def save(uid,key,messages):
    with db() as c:
        c.execute("INSERT OR REPLACE INTO chats VALUES(?,?,?,?)",(uid,key,time.time_ns(),json.dumps(messages)))


def remove(uid,key):
    with db() as c:
        c.execute("DELETE FROM chats WHERE uid=? AND id=?",(uid,key))


def watch(uid):
    with db() as c:
        w=c.execute("SELECT * FROM watches WHERE uid=?",(uid,)).fetchone()
        return dict(w, prefs=json.loads(w["prefs"])) if w else None


def stop(uid):
    with db() as c:
        for table in ("watches","seen","inbox"):
            c.execute("DELETE FROM "+table+" WHERE uid=?",(uid,))


def record(uid,prefs,result,version=None):
    rows,counts,errors=result
    data=json.dumps(prefs,sort_keys=True)
    now=time.time()
    added=0
    with db() as c:
        c.execute("BEGIN IMMEDIATE")
        old=c.execute("SELECT * FROM watches WHERE uid=?",(uid,)).fetchone()
        if version and (not old or old["version"]!=version):
            return 0
        first=not old or old["prefs"]!=data
        if not counts:
            if old and not first:
                c.execute("UPDATE watches SET checked=?,status=? WHERE uid=?",(now,"Sources unavailable. Will retry.",uid))
            return None
        if first:
            c.execute("DELETE FROM seen WHERE uid=?",(uid,))
        for job in rows:
            url=job["Link"]
            fresh=c.execute("INSERT OR IGNORE INTO seen VALUES(?,?)",(uid,url)).rowcount
            if fresh and not first:
                summary={k:job.get(k,"") for k in ("Role","Company","Location","Skills","Link","Apply by","Source","Date")}
                added+=c.execute("INSERT OR IGNORE INTO inbox VALUES(?,?,?,?,1)",(uid,url,json.dumps(summary),now)).rowcount
        status=f"{len(rows)} potential matches"
        if errors:status+=" · Incomplete: "+", ".join(errors)
        c.execute("INSERT OR REPLACE INTO watches VALUES(?,?,?,?,?)",(uid,uuid4().hex,data,now,status))
    return added


def due():
    with db() as c:
        return [r[0] for r in c.execute("SELECT uid FROM watches WHERE checked<?",(time.time()-3600,))]


def check(uid):
    import resume_agent
    w=watch(uid)
    if not w:return 0
    try:
        result=resume_agent.search(**w["prefs"])
    except Exception:
        result=([],{},[])
    return record(uid,w["prefs"],result,w["version"])


def notifications(uid):
    with db() as c:
        return [dict(json.loads(r["job"]),unread=r["unread"],found=r["created"]) for r in
                c.execute("SELECT * FROM inbox WHERE uid=? ORDER BY created DESC",(uid,))]


def mark_read(uid):
    with db() as c:
        c.execute("UPDATE inbox SET unread=0 WHERE uid=?",(uid,))


def change_password(uid, current, new, confirm):
    if new != confirm:
        raise ValueError("The new passwords do not match.")
    if len(new.strip()) < 4 or len(new) > 256:
        raise ValueError("Choose a password with 4–256 characters.")
    if current == new:
        raise ValueError("Choose a different new password.")
    with db() as c:
        user = c.execute("SELECT name,salt FROM users WHERE id=?", (uid,)).fetchone()
    if not user:
        raise ValueError("Please sign in again.")
    try:
        verified, _ = authenticate(user["name"], current)
    except ValueError as exc:
        if str(exc).startswith("Too many"):
            raise
        raise ValueError("The current password is incorrect.") from None
    if verified != uid:
        raise ValueError("Please sign in again.")
    salt = os.urandom(16)
    digest = derive(new, salt)
    with db() as c:
        changed = c.execute("UPDATE users SET salt=?, digest=? WHERE id=? AND salt=?",
                            (salt, digest, uid, user["salt"]))
        if changed.rowcount != 1:
            raise ValueError("Your account changed. Please sign in again.")


def session_stamp(uid):
    with db() as c:
        return c.execute("SELECT salt FROM users WHERE id=?", (uid,)).fetchone()[0]


def issue_code(uid, password):
    with db() as c:
        row=c.execute("SELECT name,salt FROM users WHERE id=?", (uid,)).fetchone()
    if not row or authenticate(row["name"],password)[0]!=uid:
        raise ValueError("Check your current password.")
    raw=os.urandom(16).hex().upper()
    with db() as c:
        changed=c.execute("INSERT OR REPLACE INTO recovery(uid,digest) SELECT id,? FROM users WHERE id=? AND salt=?",
                          (hashlib.sha256(raw.encode()).digest(),uid,row["salt"]))
        if not changed.rowcount:
            raise ValueError("Sign in again to create a code.")
    return "-".join(raw[i:i+4] for i in range(0,len(raw),4))


def recover(name,code,new,confirm):
    name=name.strip().lower()
    code=code.strip().replace("-","").replace(" ","").upper()
    if not name or not code:
        raise ValueError("Enter your username and recovery code.")
    if not 4 <= len(new.strip()) or len(new)>256:
        raise ValueError("Choose a password with 4–256 characters.")
    if new!=confirm:
        raise ValueError("The new passwords do not match.")
    token=hashlib.sha256(code.encode()).digest()
    attempt_key="reset:"+name
    with db() as c:
        c.execute("BEGIN IMMEDIATE")
        attempt=c.execute("SELECT * FROM attempts WHERE name=?", (attempt_key,)).fetchone()
        if attempt and attempt["until_at"]>time.time():
            raise ValueError("Too many attempts. Try again in a minute.")
        row=c.execute("SELECT u.id,r.digest FROM users u JOIN recovery r ON u.id=r.uid WHERE u.name=?", (name,)).fetchone()
        if row and hmac.compare_digest(row["digest"],token):
            salt=os.urandom(16)
            c.execute("UPDATE users SET salt=?,digest=? WHERE id=?", (salt,derive(new,salt),row["id"]))
            c.execute("DELETE FROM recovery WHERE uid=?", (row["id"],))
            c.execute("DELETE FROM attempts WHERE name IN (?,?)", (attempt_key,name))
            return
        fails=(attempt["failures"] if attempt else 0)+1
        c.execute("INSERT OR REPLACE INTO attempts VALUES(?,?,?)",(attempt_key,fails%5,time.time()+60 if fails>=5 else 0))
    raise ValueError("Invalid username or recovery code. Check that the code has not already been used.")
