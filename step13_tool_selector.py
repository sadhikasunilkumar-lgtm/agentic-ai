"""Only named, read-only operations can run."""
from step12_planner import get_plan

TOOLS = {
    "places": ("travel_guide", "Find attractions"),
    "activities": ("travel_guide", "Find activities and programme suggestions"),
    "hotels": ("hotel_search", "Compare hotel listings"),
    "packages": ("travel_guide", "Find tour packages"),
    "itinerary": ("travel_guide", "Prepare daily itinerary"),
    "jobs": ("job_search", "Rank openings and gather application links"),
    "analysis": ("data_analysis", "Summarise spreadsheet and check data quality"),
    "manual": ("manual_review", "Review unsupported request manually"),
}


def select_tasks(plan):
    tasks = []
    seen = set()
    for item in plan["tasks"][:8]:
        item = item if isinstance(item, dict) else {}
        action = str(item.get("action", "manual"))
        if action not in TOOLS:
            action = "manual"
        if action in seen and action != "manual":
            continue
        seen.add(action)
        tool, label = TOOLS[action]
        if action == "manual":
            label = str(item.get("task") or label)[:240]
        tasks.append(dict(action=action, tool=tool, task=label, status="Pending"))
    tasks.append(dict(action="report", tool="generate_report", task="Save final report", status="Pending"))
    return tasks


if __name__ == "__main__":
    plan, _ = get_plan(input("Enter your task: "))
    for task in select_tasks(plan):
        print(task["task"], "->", task["tool"])
