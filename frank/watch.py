"""Keeps an eye on the machine. Runs inside the page server, looks once a minute."""
import json, shutil, subprocess, time
from pathlib import Path
from . import jobs
from .notify import say, tell, clear, told, _told
ROOT = Path(__file__).resolve().parent.parent
RUNS, FOOTAGE = ROOT / "runs", ROOT / "footage"
QUIET, BEHIND, DISK = 10, 3600, 10      # looks with no change, seconds, GB


def rows(p):
    out = []
    try: text = p.read_text()
    except OSError: return out
    for l in text.splitlines():
        try: out.append(json.loads(l))
        except ValueError: pass
    return out


def load(p):
    try: return json.loads(p.read_text())
    except (OSError, ValueError): return None


def mtime(p):
    try: return p.stat().st_mtime
    except OSError: return 0


def asking():
    """Is A's window stopped on a question for Nyla? Then nobody moves frank on to his next job. Only looks at the screen, never presses anything."""
    try: t = subprocess.run(["tmux", "capture-pane", "-p", "-t", "frank-agents:.0"], capture_output=True, text=True, timeout=5).stdout
    except (OSError, subprocess.TimeoutExpired): return False
    end = "\n".join(t.rstrip().splitlines()[-4:]).lower()
    return "enter to select" in end or "esc to cancel" in end


def to_film():
    """When each clip the camera crew hasn't filmed yet was asked for."""
    done = set(load(RUNS / "filmed.json") or [])
    q = [(f"q{i}_{j['id']}", j.get("t")) for i, j in enumerate(rows(RUNS / "film_queue.jsonl"))]
    return [t or time.time() for k, t in q + [(m["id"], m["made"]) for m in rows(RUNS / "index.jsonl") if "timelapse" not in m["id"]] if k not in done]


def moved_on(lesson, since):
    """He was stuck, but since then he passed the lesson or a smaller step, or his score went up."""
    st = load(RUNS / "status.json") or {}
    if lesson in st.get("passed", []): return True
    if any(r.get("what") == "passed the step" and r.get("lesson") == lesson and r["t"] > since for r in rows(RUNS / "steps.jsonl")): return True
    p = [r for r in rows(RUNS / "progress.jsonl") if r.get("lesson") == lesson and r.get("t")]
    was = [r for r in p if r["t"] <= since]; was = [r["rate"] for r in was if r["steps"] > was[-1]["steps"] - 8_000_000]
    return bool(was) and any(r["rate"] > max(was) + .03 for r in p if r["t"] > since)


class Watch:
    """Counts looks, not clock time, so a laptop that slept doesn't set off alarms."""
    def __init__(self): self.seen = {}

    def quiet(self, name, sign, busy):
        """True once `sign` hasn't changed for 10 looks in a row while there was work to do."""
        old, n = self.seen.get(name, (None, 0))
        n = n + 1 if busy and sign == old else 0
        self.seen[name] = (sign, n); return n >= QUIET

    def alert(self, key, bad, text=None):
        """No text means she gets a text about it. With text it only shows on the page."""
        if not bad: clear(key)
        elif text: tell(text, True, key)
        else: say(key)

    def look(self, lesson_ready):
        st = load(RUNS / "status.json")
        # waiting for the next lesson to be built is not stopped
        over = jobs.over(st)      # 3 clean whole burgers: he's done, and the trainer is stopped on purpose. from lesson 13 on the ones with everything count
        busy = bool(st) and lesson_ready(st["lesson"]) and not over
        self.alert("trainer", self.quiet("trainer", st and max(st["updated"], mtime(RUNS / "live.json")), busy))
        ask = asking() and not over
        if self.quiet("ask", True, ask): say("ask")
        elif not ask: clear("ask")
        for k, t in told().items():
            if k[:6] in ("stuck ", "stuck-") and k[6:].isdigit() and moved_on(int(k[6:]), t): clear(k)
        waiting = [] if over else to_film()      # frank is done and so is the camera crew. nobody stopped by accident
        sign = max([mtime(RUNS / "filmed.json")] + [mtime(p) for p in FOOTAGE.rglob("*.mp4")])
        dead = self.quiet("camera", sign, bool(waiting))
        self.alert("camera", dead)
        late = bool(waiting) and time.time() - min(waiting) > BEHIND
        if not dead: self.alert("behind", late, "filming is over an hour behind. tell box E.")
        free = shutil.disk_usage(ROOT).free / 1e9
        # a little slack so it doesn't flip back and forth around 10
        if free < DISK or free > DISK + 2: self.alert("disk", free < DISK, "under 10 GB left on this mac. delete something big.")

    def progress(self, j=None):
        """Nyla's rule: no 5 points in 40 minutes goes to A in NOTES.md. She only gets a text after 2 hours, or when he passes a job.
        The patty's small jobs are not polished one by one anymore (her plan of dec 28), so no notes and no pass texts for those. The whole patty counts."""
        j = j or jobs.look()
        if not j or j["over"]: return
        clear(*[f"job {x}" for x in j["undone"]])      # a pass A took back. when he passes it again she hears it again
        whole = {l: p for l, p in j["recipes"].items() if p and p["t"]}
        for l, name in ((10, "sauce"), (11, "stack")):      # a whole recipe is one text, with the real count, once all its tries are in
            if l in whole and whole[l]["tries"] >= 20 and time.time() - whole[l]["t"] < 3600: say("recipe", job=name, good=whole[l]["clean"], n=whole[l]["tries"], left=j["left"])
        for job, t in j["passed"].items():
            if j["final"]:
                if time.time() - t < 3600: say("kitchen", job=job, called=jobs.nice(job, rows(RUNS / "steps.jsonl")))
                continue
            if any(job in jobs.WITHIN.get(l, []) for l in whole if l > 9): continue
            if job == "patty" and j["whole"] and time.time() - t < 3600: say("patty", good=j["whole"]["clean"], n=j["whole"]["tries"], left=j["left"]); continue
            if job not in jobs.PARTS and time.time() - t < 3600: say("job", job=job, left=j["left"], called=jobs.nice(job, rows(RUNS / "steps.jsonl")))
        key = f"flat {j['job']} {int(j.get('since') or 0)}"
        clear(*[k for k in told() if k.startswith("flat ") and k != key])
        if not j["part"] and (n := int(j["flat"] // jobs.NOTE)):
            with _told() as d: new = d.get("_flat note") != [key, n]; d["_flat note"] = [key, n]
            if new: jobs.tell_a(j)
        if j["flat"] >= jobs.TEXT: say("flat", job=j["job"], rate=j["best"], since=j["since"], called=j["name"])

    def forever(self, lesson_ready):
        while True:
            try: self.look(lesson_ready)
            except Exception as x: print("watch:", type(x).__name__, x, flush=True)
            try: self.progress()
            except Exception as x: print("progress:", type(x).__name__, x, flush=True)
            time.sleep(60)
