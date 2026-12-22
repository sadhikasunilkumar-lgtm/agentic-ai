"""Windows Credential Manager storage for the study agent."""
import ctypes as c
from ctypes import wintypes as w
from getpass import getpass
import os
import re

TARGET = "Sadhika-AiAgent-Gemini"
GENERIC = 1
PERSIST_LOCAL = 2


class Credential(c.Structure):
    _fields_ = [
        ("Flags", w.DWORD), ("Type", w.DWORD), ("TargetName", w.LPWSTR),
        ("Comment", w.LPWSTR), ("LastWritten", w.FILETIME),
        ("Size", w.DWORD), ("Blob", c.c_void_p), ("Persist", w.DWORD),
        ("AttributeCount", w.DWORD), ("Attributes", c.c_void_p),
        ("TargetAlias", w.LPWSTR), ("UserName", w.LPWSTR)
    ]


api = c.WinDLL("Advapi32", use_last_error=True)
ptr = c.POINTER(Credential)
api.CredReadW.argtypes = [w.LPCWSTR, w.DWORD, w.DWORD, c.POINTER(ptr)]
api.CredWriteW.argtypes = [ptr, w.DWORD]
api.CredFree.argtypes = [c.c_void_p]
api.CredFree.restype = None


def read_key():
    item = ptr()
    if not api.CredReadW(TARGET, GENERIC, 0, c.byref(item)):
        if c.get_last_error() == 1168:
            return ""
        raise c.WinError(c.get_last_error())
    try:
        return c.string_at(item.contents.Blob, item.contents.Size).decode("utf-16-le")
    finally:
        api.CredFree(item)


def save_key(key):
    raw = key.encode("utf-16-le")
    data = c.create_string_buffer(raw)
    item = Credential(Type=GENERIC, TargetName=TARGET, UserName="Gemini",
                      Size=len(raw), Blob=c.addressof(data), Persist=PERSIST_LOCAL)
    if not api.CredWriteW(c.byref(item), 0):
        raise c.WinError(c.get_last_error())


def get_gemini_key(reset=False):
    if not reset:
        try:
            saved = read_key()
            if saved:
                return saved
        except OSError:
            print("Could not read Windows Credential Manager.")
        env_key = os.getenv("GEMINI_API_KEY", "").strip()
        if env_key:
            return env_key
    while True:
        key = getpass("Paste Gemini API key to save on this Windows account (hidden): ").strip()
        if not key:
            raise SystemExit("No key entered.")
        if re.fullmatch(r"(?:AQ[.]|AIza)[A-Za-z0-9_.-]+", key) and "..." not in key:
            break
        print("Paste only the complete Google AI Studio key, without quotes.")
    try:
        save_key(key)
        print("Saved in Windows Credential Manager.")
    except OSError:
        print("Could not save the key. Using it for this run only.")
    return key


if __name__ == "__main__":
    get_gemini_key(reset=True)
