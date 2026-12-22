"""Execute approved tool types. File paths come only from the terminal."""
from pathlib import Path
import logging

for name in ("streamlit.runtime.caching.cache_data_api",
             "streamlit.runtime.scriptrunner_utils.script_run_context"):
    logging.getLogger(name).setLevel(logging.ERROR)


def file_input(label, extensions, limit, optional=False):
    value = input(label).strip().strip('"')
    if not value and optional:
        return None
    p = Path(value)
    if p.suffix.lower() not in extensions or not p.is_file() or p.stat().st_size > limit:
        raise ValueError("Invalid file or size")
    return p


def analyse():
    from work_pages import read_data
    p = file_input("CSV or XLSX path: ", {".csv", ".xlsx"}, 10_000_000)
    df = read_data(p.read_bytes(), p.name)
    rows = [{"Column":str(c), "Missing":int(df[c].isna().sum()),
             "Mean":"", "Min":"", "Max":"", "Sum":""} for c in df.columns]
    numbers = df.select_dtypes(include="number")
    for row in rows:
        col = row["Column"]
        if col in numbers and numbers[col].count():
            for stat in ("Mean","Min","Max","Sum"):
                row[stat] = str(round(getattr(numbers[col],stat.lower())(), 3))
    return (f"{len(df)} rows, {len(rows)} columns, {df.isna().sum().sum()} missing cells, "
            f"{df.duplicated().sum()} duplicate rows. First sheet for Excel.", rows)


def jobs(config):
    import streamlit
    logging.getLogger("streamlit.runtime.caching.cache_data_api").setLevel(logging.ERROR)
    import resume_agent as agent
    role = config["role"]
    p = file_input("Resume PDF/DOCX/TXT path (Enter for title search): ",
                   {".pdf",".docx",".txt"}, 6_000_000, optional=True)
    selected = sorted(agent.skills(agent.read_resume(p.read_bytes(), p.name))) if p else []
    if not role and not selected:
        raise ValueError("Role or resume skills required")
    matches, counts, errors = agent.search(role, config["location"], selected, config["remote"])
    if not counts:
        raise ConnectionError("No feeds")
    top = matches[:10]
    agent.enrich(top, selected)
    fields = ["Role","Company","Location","Skills","Experience","Apply by","Link"]
    rows = [{k:r.get(k) or "-" for k in fields} for r in top]
    for row, r in zip(rows,top):
        row["Summary"] = (r.get("Description") or "")[:350]
    note = f"{len(matches)} possible matches. Showing up to 10, including related titles. "
    note += "Verify eligibility and deadlines. No applications submitted."
    if errors:
        note += " Unavailable or incomplete: " + ", ".join(errors)
    return note, rows


def execute(action, config, cache):
    if action == "analysis":
        return analyse()
    if action == "jobs":
        return jobs(config)
    from LuttapiTravel import travel_data as travel
    slug = travel.normalize(config["destination"])
    if not slug:
        raise ValueError("Missing city")
    if slug not in cache:
        cache[slug] = travel.lookup(slug)
    data = cache[slug]
    def listing(r):
        return {"Name":r["name"],"Listed price":r.get("price") or "Check provider","Link":r["link"]}
    if action == "itinerary":
        days = travel.itinerary(data, slug, config["days"], config["style"])
        rows = [{"Day":n, **listing(place)} for n,day in enumerate(days,1) for place in day]
        return f"{sum(bool(day) for day in days)} of {len(days)} days have suggested stops. Check travel times and opening hours.", rows
    if action == "activities":
        rows = [{"Category":k, **listing(r)} for k in ("Activities","Programmes") for r in data[k][:5]]
        return "Suggestions only. Confirm event dates with the provider.", rows
    group = {"places":"Places","hotels":"Hotels","packages":"Packages"}[action]
    return f"{len(data[group])} listings found. Showing up to 6.", [listing(r) for r in data[group][:6]]
