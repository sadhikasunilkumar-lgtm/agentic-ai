"""Run Luttapi in the terminal. No website or background server needed."""
import argparse
from step12_planner import get_plan
from step13_tool_selector import select_tasks
from step14_executor import execute
from step15_progress import start_run, update
from step16_report import write_report


def settings(plan, tasks):
    actions = {t["action"] for t in tasks}
    config = {}
    if actions & {"places","hotels","activities","packages","itinerary"}:
        destination = str(plan.get("destination") or "").strip() or input("Destination: ").strip()
        days = plan.get("days")
        while not str(days).isdigit() or not 1 <= int(days) <= 30:
            days = input("Days (1-30, Enter for 3): ").strip() or "3"
        style = plan.get("style")
        if style not in ("Highlights","Adventure","Family","Culture","Relaxed"):
            style = "Highlights"
        config.update(destination=destination, days=int(days), style=style)
    if "jobs" in actions:
        role = str(plan.get("role") or "").strip() or input("Job title: ").strip()
        loc = str(plan.get("location") or "").strip() or input("Location (Enter for any): ").strip()
        config.update(role=role, location=loc, remote=plan.get("remote") is True)
    return config


def run_agent(goal, local=False):
    plan, mode = get_plan(goal, local)
    tasks = select_tasks(plan)
    config = settings(plan, tasks)
    print("Planner:", mode, config)
    for i,t in enumerate(tasks,1):
        print(f"{i}. {t['task']} -> {t['tool']}")
    folder, run = start_run(goal, mode, tasks, config)
    cache, outputs = {}, {}
    for i,t in enumerate(tasks):
        update(folder,run,i,"Running")
        action = t["action"]
        try:
            if action=="report":
                write_report(folder,run,outputs)
                update(folder,run,i,"Completed","final_report.html")
            elif action=="manual":
                update(folder,run,i,"Needs review","No external action taken.")
            else:
                note, rows = execute(action,config,cache)
                outputs[i] = rows
                status = "Completed" if rows else "No results"
                if action=="itinerary" and len({r["Day"] for r in rows})<config["days"] and rows:
                    status = "Partial"
                update(folder,run,i,status,note)
        except Exception as exc:
            hint = "Check the file format, size and path." if action=="analysis" else "Check inputs and connection."
            update(folder,run,i,"Failed",type(exc).__name__+". "+hint)
            if action=="report":
                raise
    print("Report:",folder / "final_report.html")
    print("Progress:",folder / "progress.json")
    return folder


if __name__ == "__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--local",action="store_true",help="Skip Gemini. Travel and jobs still need internet.")
    parser.add_argument("--goal")
    args=parser.parse_args()
    goal=(args.goal or input("Enter your goal: ")).strip()
    if not goal:
        parser.error("Please enter a goal.")
    run_agent(goal,args.local)
