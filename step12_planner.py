"""Convert a goal into a short, structured plan. Importing never prompts."""
import json
import re
from gemini_key import read_key
from gemini_step3 import ask

PROMPT = """Plan a read-only research workflow for Luttapi. Return one JSON object only.
{"destination":"","days":3,"style":"Highlights","role":"","location":"","remote":false,
"tasks":[{"action":"places","task":"Find attractions"}]}
Use only applicable actions. For trips include places, activities, hotels, packages,
itinerary in order unless a narrower search was requested. Styles: Highlights,
Adventure, Culture, Relaxed, Family. Use English destination names.
For job search use jobs with role and location, remote true only for remote-only searches.
Use analysis ONLY when the user supplies a separate spreadsheet. Job ranking, resume matching and reporting never need analysis. For anything unsupported, including booking,
payments, applications, flights, sending messages, use manual. Never claim execution.
Never include file paths or credentials. Use at most 8 tasks. For job search with report return exactly one task {"action":"jobs","task":"Find and rank vacancies"}. This includes checking descriptions, matching skills and preparing the report. Never add manual tasks for these operations. Report is automatic."""


def plan(goal):
    key = read_key()
    if not key:
        raise ValueError("Missing Gemini key")
    answer = ask(key, goal, system_prompt=PROMPT)
    result = json.loads(answer[answer.index("{"):answer.rindex("}")+1])
    if not isinstance(result, dict) or not isinstance(result.get("tasks"), list) or not result["tasks"]:
        raise ValueError("Invalid plan")
    if any(isinstance(t,dict) and t.get("action")=="jobs" for t in result["tasks"]):
        if not re.search(r"csv|xlsx|excel|spreadsheet|workbook|sheet|സ്പ്രെഡ്",goal,re.I):
            result["tasks"]=[t for t in result["tasks"] if isinstance(t,dict) and t.get("action")!="analysis"]
    return result


def fallback(goal):
    if re.search(r"\b(trip|travel|tour|hotel|itinerary|vacation)\b", goal, re.I):
        actions = ["places", "activities", "hotels", "packages", "itinerary"]
    elif re.search(r"\b(job|jobs|vacancies|resume|résumé)\b", goal, re.I):
        actions = ["jobs"]
    elif re.search(r"\b(csv|xlsx|excel|spreadsheet)\b", goal, re.I):
        actions = ["analysis"]
    else:
        actions = ["manual"]
    if "manual" not in actions and re.search(r"\b(book|reserve|pay|apply|send)\b", goal, re.I):
        actions.append("manual")
    return {"tasks":[{"action":a} for a in actions]}


def get_plan(goal, offline=False):
    if not offline:
        try:
            return plan(goal), "Gemini"
        except (OSError, ValueError, KeyError, TypeError, IndexError):
            print("Gemini unavailable or invalid plan. Using local planning.")
    return fallback(goal), "Local"


if __name__ == "__main__":
    data, mode = get_plan(input("Enter your goal: ").strip())
    print(mode, "plan")
    for n, task in enumerate(data["tasks"], 1):
        print(n, task)
