"""Save a separate progress history for every run."""
import json
import time
from pathlib import Path
from datetime import datetime


def start_run(goal, mode, tasks, settings):
    now = datetime.now()
    folder = Path(__file__).resolve().parent / "LuttapiReports" / now.strftime("%Y%m%d-%H%M%S-%f")
    folder.mkdir(parents=True)
    run = dict(goal=goal, planner=mode, created=now.isoformat(timespec="seconds"),
               settings=settings, tasks=tasks, history=[])
    save(folder, run)
    return folder, run


def save(folder, run):
    temp = folder / "progress.tmp"
    temp.write_text(json.dumps(run, indent=2, ensure_ascii=False), encoding="utf8")
    for delay in (0, .05, .1, .25, .5, 1, 2):
        time.sleep(delay)
        try:
            temp.replace(folder / "progress.json")
            return
        except PermissionError:
            continue
    print("Progress file locked. Latest snapshot saved to progress.tmp")


def update(folder, run, index, status, note=""):
    task = run["tasks"][index]
    task.update(status=status, note=note)
    run["history"].append(dict(time=datetime.now().isoformat(timespec="seconds"),
                               step=index+1, status=status))
    save(folder, run)
    print(f"[{index+1}/{len(run['tasks'])}] {task['task']} | {status} {note}", flush=True)
