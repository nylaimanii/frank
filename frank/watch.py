"""Keeps an eye on the machine. Runs inside the page server, looks once a minute."""
import json, shutil, time
from pathlib import Path
from .notify import tell, clear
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


def to_film():
    """When each clip the camera crew hasn't filmed yet was asked for."""
    done = set(load(RUNS / "filmed.json") or [])
    q = [(f"q{i}_{j['id']}", j.get("t")) for i, j in enumerate(rows(RUNS / "film_queue.jsonl"))]
    return [t or time.time() for k, t in q + [(m["id"], m["made"]) for m in rows(RUNS / "index.jsonl") if "timelapse" not in m["id"]] if k not in done]


class Watch:
    """Counts looks, not clock time, so a laptop that slept doesn't set off alarms."""
    def __init__(self): self.seen = {}

    def quiet(self, name, sign, busy):
        """True once `sign` hasn't changed for 10 looks in a row while there was work to do."""
        old, n = self.seen.get(name, (None, 0))
        n = n + 1 if busy and sign == old else 0
        self.seen[name] = (sign, n); return n >= QUIET

    def alert(self, key, bad, text):
        tell(text, True, key) if bad else clear(key)

    def look(self, lesson_ready):
        st = load(RUNS / "status.json")
        # waiting for the next lesson to be built is not stopped
        busy = bool(st) and lesson_ready(st["lesson"])
        self.alert("trainer", self.quiet("trainer", st and st["updated"], busy),
                   "training stopped 10 minutes ago. run bash start.sh stop, then bash start.sh")
        waiting = to_film()
        sign = max([mtime(RUNS / "filmed.json")] + [mtime(p) for p in FOOTAGE.rglob("*.mp4")])
        dead = self.quiet("camera", sign, bool(waiting))
        self.alert("camera", dead, "the camera crew stopped 10 minutes ago. run bash start.sh stop, then bash start.sh")
        late = bool(waiting) and time.time() - min(waiting) > BEHIND
        if not dead: self.alert("behind", late, "the camera crew is over an hour behind.")
        free = shutil.disk_usage(ROOT).free / 1e9
        # a little slack so it doesn't flip back and forth around 10
        if free < DISK or free > DISK + 2: self.alert("disk", free < DISK, "under 10 GB left on this mac. make some room or filming stops.")

    def forever(self, lesson_ready):
        while True:
            try: self.look(lesson_ready)
            except Exception as x: print("watch:", type(x).__name__, x, flush=True)
            time.sleep(60)
