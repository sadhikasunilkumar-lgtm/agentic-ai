"""Step 3. Use only with a Google AI Studio Free Tier project."""
import json
SYSTEM_PROMPT = """
You are a friendly teacher for beginners.
Answer each question in three short sections:
1. English - Explain in two simple sentences.
2. Malayalam - Explain the same idea in Malayalam script.
3. Example - Give one everyday example in both languages.
"""

import re
from getpass import getpass
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError

def clean_key(raw):
    key = raw.strip().strip(chr(34) + chr(39)).strip()
    if not re.fullmatch(r"(?:AQ[.]|AIza)[A-Za-z0-9_.-]+", key) or "..." in key:
        raise SystemExit("Use Copy key in Google AI Studio. Paste only the full Gemini key, without a command or masked characters.")
    return key

def explain(error):
    # Never display raw messages, headers or the credential.
    try:
        info = json.loads(error.read(65536)).get("error", {})
        reason = next((d["reason"] for d in info.get("details", []) if d.get("reason")), "")
        status = info.get("status", "")
        message = info.get("message", "").lower()
    except (ValueError, AttributeError, TypeError, OSError):
        reason = status = message = ""
    tags = [tag for tag in (status, reason) if isinstance(tag, str) and re.fullmatch(r"[A-Z_]{3,70}", tag)]
    print("HTTP", error.code, *tags)
    if "leaked" in message or "reported as exposed" in message:
        print("Key flagged as exposed. Delete it and create a new free-tier key.")
    elif reason in ("API_KEY_SERVICE_BLOCKED", "SERVICE_DISABLED", "API_KEY_IP_ADDRESS_BLOCKED", "API_KEY_HTTP_REFERRER_BLOCKED"):
        print("Check that the AI Studio project and key allow Gemini Developer API calls from this computer.")
    elif error.code == 401 or reason in ("API_KEY_INVALID", "API_KEY_EXPIRED"):
        print("Authentication failed. Use Copy key for an active Gemini key in AI Studio. Check for missing characters.")
    elif error.code == 429:
        print("Free quota or request limit reached. Check limits in AI Studio.")
    elif error.code == 404:
        print("Check model availability for this project.")
    else:
        print("Check Gemini Developer API access in AI Studio.")

def ask(key, question, *, system_prompt=SYSTEM_PROMPT, history=None):
    url = "https://generativelanguage.googleapis.com/v1beta/models/gemini-3.1-flash-lite:generateContent"
    body = {
        "systemInstruction": {"parts": [{"text": system_prompt}]},
        "contents": (history or []) + [{"role": "user", "parts": [{"text": question}]}]
    }
    request = Request(url, data=json.dumps(body).encode(),
                      headers={"Content-Type": "application/json", "x-goog-api-key": key})
    with urlopen(request, timeout=60) as response:
        result = json.load(response)
    for candidate in result.get("candidates", []):
        for part in candidate.get("content", {}).get("parts", []):
            if part.get("text") and not part.get("thought"):
                return part["text"]
    return "No text returned. Try a different question."

if __name__ == "__main__":
    key = getpass("Paste a Gemini Free Tier key (hidden), then press Enter: ").strip()
    key = clean_key(key)
    question = input("Question (Enter for AI basics): ").strip()
    try:
        print(ask(key, question or "Explain AI in simple English and Malayalam."))
    except HTTPError as error:
        explain(error)
    except (URLError, TimeoutError):
        print("Check your internet connection and try again.")
