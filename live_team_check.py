"""Explicit live test. Uses three included Codex turns and two local generations."""
import json
from pathlib import Path
import tempfile
import threading
import time
from unittest.mock import patch

import providers as ai
from orchestrator import Team, orchestrate

base = Path(__file__).resolve().parent
team = Team("qwen2.5-coder:1.5b", "gpt-6.3-astra")
task = ("In inventory.py add Product.is_low_stock(self, threshold: int) -> bool returning self.quantity < threshold. "
        "In report.py change the low_stock list comprehension to use item.is_low_stock(LOW_STOCK). "
        "Keep all other behavior, names, sample data, imports and the main block unchanged. No new files.")
files = {p:(base/"inventory-app"/p).read_text() for p in ("inventory.py","report.py")}
log = []
lock = threading.Lock()
current = threading.local()
start = time.monotonic()


def event(item):
    kind,stage,path,payload = item
    if kind=="start":
        current.key = stage,path
    with lock:
        entry = (round(time.monotonic()-start,4),kind,stage,path,payload)
        log.append(entry)
        print(*entry,flush=True)


def check():
    with ai.Codex() as c:
        limits = c.limits()
        print("Quota used", [limits[k]["usedPercent"] for k in ("primary","secondary")], "credits",limits["credits"])
        if not ai.eligible(limits) or limits["credits"]["hasCredits"] is not False or team.cloud not in c.catalog():
            raise SystemExit("Quota or account unavailable")
        return limits


if __name__=="__main__":
    if team.local not in ai.models():
        raise SystemExit("Qwen unavailable")
    before = check()
    dest = Path(tempfile.mkdtemp(prefix="team-check-",dir=base))
    print(dest,flush=True)
    send = ai.Codex.send
    local = ai.local

    def trace_send(self,msg):
        send(self,msg)
        if msg.get("method")=="turn/start":
            event(("sent",*current.key,"Codex"))

    def trace_local(path,*args,**kwargs):
        if path=="chat":
            event(("sent",*current.key,"Ollama"))
        return local(path,*args,**kwargs)

    with patch.object(ai.Codex,"send",trace_send), patch.object(ai,"local",trace_local):
        proposed,reviews = orchestrate(team,task,files,threading.Event(),event)
    for name,text in proposed.items():
        (dest/name).write_text(text,encoding="utf-8")
    (dest/"test_report.py").write_bytes((base/"inventory-app/test_report.py").read_bytes())
    after = check()
    times = {(k,s,p):t for t,k,s,p,_ in log}
    stages = [("Review","inventory.py"),("Code","report.py")]
    overlap = max(0,min(times["usage",s,p] for s,p in stages)-max(times["sent",s,p] for s,p in stages))
    print("Overlapping requests (seconds)",round(overlap,3))
    (dest/"result.json").write_text(json.dumps(dict(task=task,events=log,overlap=overlap,
        quota_used=[[x[k]["usedPercent"] for k in ("primary","secondary")] for x in (before,after)]),indent=2))
