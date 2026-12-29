"""The live page. python -m frank.server  ->  http://localhost:4600   (--wifi for your phone too)"""
import argparse, functools, hashlib, importlib, json, re, socket, threading, time
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from . import jobs, lessons, notify
from .watch import Watch, load, mtime, rows
ROOT = Path(__file__).resolve().parent.parent
RUNS, FOOTAGE = ROOT / "runs", ROOT / "footage"
SHOTS = {"follow", "wide", "face", "low", "top", "orbit", "pov"}
FAILS = ("flipped", "out", "stuck")
ID = r"[\w\-]+"
lock, memo, lives, last_test = threading.Lock(), {}, {}, [0.]


def cached(p, make):
    """Only re-read a file when it changed."""
    try: s = p.stat()
    except OSError: return make()
    sig = (s.st_mtime_ns, s.st_size)
    if memo.get(p, (None,))[0] != sig: memo[p] = (sig, make())
    return memo[p][1]


def school():
    """Lessons get built while the page is up, so pick up changes. If the file is half edited, keep the old one."""
    def again():
        try: importlib.reload(lessons)
        except Exception: pass
        return lessons.LESSONS
    return cached(ROOT / "frank" / "lessons.py", again)


def small(m):
    r = {k: m.get(k) for k in ("id", "lesson", "title", "attempt", "tag", "total", "silly", "made")}
    r["fail"] = next((dict(t=e["t"], type=e["type"]) for e in m.get("events", []) if e["type"] in FAILS), None)
    return r


def progress():
    """Up to 200 points a lesson, always with its first and last, so long lessons don't blur the short ones."""
    by = {}
    for r in rows(RUNS / "progress.jsonl"): by.setdefault(r["lesson"], []).append(r)
    out = []
    for rs in by.values():
        step = max(1, len(rs) // 200); out += rs[::step] + (rs[-1:] if (len(rs) - 1) % step else [])
    return sorted(out, key=lambda r: r["steps"])


def steps():
    """His scores on the smaller steps inside a lesson."""
    return [{k: r.get(k) for k in ("what", "lesson", "step", "name", "rate", "steps", "attempts")} for r in rows(RUNS / "steps.jsonl")
            if r.get("what") in ("step quiz", "passed the step")]


def need(st):
    """The newest thing that needs her and isn't sorted yet."""
    told = notify.told()
    a = next((a for a in reversed(rows(RUNS / "alerts.jsonl")) if a.get("needs_you")), None)
    if not a or a["t"] <= told.get("_ok", 0) or ("key" in a and a["key"] not in told): return None
    if m := re.match(r"stuck[ -](\d+)$", a.get("key") or ""):      # the trainer only sees the old 80% rule. a recipe with 3 clean ones is passed, and so is a job he only keeps practising
        p = (jobs.recipes()).get(int(m[1])); j = job()
        if p and p["t"] or j and j["done"]: return None
    # he moved on by himself
    if st and (a.get("key") == "crash" or "isn't built yet" in a["text"]) and st["updated"] > a["t"] + 60: return None
    return a


def clips():
    """What each video is, written by the camera crew. If it's half written, keep the last good one."""
    c = load(FOOTAGE / "clips.json")
    if isinstance(c, dict): c = c.get("clips")
    if not isinstance(c, list): return memo.get(FOOTAGE / "clips.json", (0, []))[1]
    return [x for x in c if isinstance(x, dict) and isinstance(x.get("file"), str)]


def all_clips():
    """The camera crew's list, with the clips filmed after they stopped on top (footage/clips_more.json, same format). The same list as long as neither changed. One that's also in clips.json shows from there."""
    a, b = cached(FOOTAGE / "clips.json", clips), cached(FOOTAGE / "clips_more.json", lambda: load(FOOTAGE / "clips_more.json") or [])
    if memo.get("all", (None,))[0] != (id(a), id(b)): have = {x["file"] for x in a}; memo["all"] = ((id(a), id(b)), [x for x in b if x["file"] not in have] + a)
    return memo["all"][1]


big = dict(t=0., sig=None, v="", b=b"{}")


def heavy():
    """The long lists. Looked at every 3 seconds at most, and only written out again when something changed."""
    with lock:
        if time.time() - big["t"] < 3: return big["v"], big["b"]
        vids = []
        for p in FOOTAGE.rglob("*.mp4"):
            if ".part" not in p.name and (m := mtime(p)): vids.append((m, str(p.relative_to(FOOTAGE))))
        d = dict(lessons=school(), step_info={str(l): {str(k): dict(name=v["name"], does=v.get("does")) for k, v in s.items()} for l, s in getattr(lessons, "STEPS", {}).items()},
                 step_line=cached(RUNS / "steps.jsonl", steps), progress=cached(RUNS / "progress.jsonl", progress),
                 runs=cached(RUNS / "index.jsonl", lambda: [small(m) for m in rows(RUNS / "index.jsonl") if "timelapse" not in m["id"]]),
                 clips=all_clips(), footage=[f for _, f in sorted(vids)],
                 made={f: int(m) for m, f in vids})      # a clip filmed again keeps its name, so the page needs to know it's a new one
        sig = [id(d[k]) for k in ("lessons", "step_line", "progress", "runs", "clips")] + d["footage"] + sorted(d["made"].items())
        if sig != big["sig"] or not big["v"]:
            b = json.dumps(d).encode(); big.update(sig=sig, b=b, v=hashlib.md5(b).hexdigest()[:12], keep=d)
        big["t"] = time.time(); return big["v"], big["b"]


def job():
    """The line at the top: his job, percent now and an hour ago, jobs left."""
    try: return jobs.look()
    except Exception as x: print("job line:", type(x).__name__, x, flush=True)


def state(have=""):
    """have = the version of the long lists the page already has. Then they're left out."""
    st = load(RUNS / "status.json"); v, b = heavy()
    with lock: out = dict(now=time.time(), status=st, need=need(st), telegram=notify.ready(), live=mtime(RUNS / "live.json"), v=v, job=job())
    top = json.dumps(out).encode()
    return top if have == v else top[:-1] + b"," + b[1:]


class H(SimpleHTTPRequestHandler):
    def log_message(self, *a): pass

    def end_headers(self):
        self.send_header("Cache-Control", "no-cache"); super().end_headers()

    def translate_path(self, path):       # only web/, runs/*.json and footage/*.mp4 are ever served
        path = path.split("?")[0]
        for pre, ext in (("/runs/", ".json"), ("/footage/", ".mp4")):
            if path.startswith(pre):
                f = path[len(pre):]
                ok = re.fullmatch(ID + "(/" + ID + ")?" + re.escape(ext), f)
                return str(ROOT / pre.strip("/") / f) if ok else str(ROOT / "nope")
        return super().translate_path(path)

    def send(self, code, obj):
        b = obj if isinstance(obj, bytes) else json.dumps(obj).encode()
        self.send_response(code); self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)

    def live(self):
        """What he's doing right now. Keeps the last few, so one she wants filmed isn't gone already."""
        r = load(RUNS / "live.json")
        if not r: return self.send(404, {})
        with lock:
            lives[r["meta"]["made"]] = r
            for k in sorted(lives)[:-8]: del lives[k]
        self.send(200, r)

    def clip(self):
        """iPhones only play video from a server that can send part of a file."""
        p = Path(self.translate_path(self.path)); m = re.fullmatch(r"bytes=(\d*)-(\d*)", self.headers["Range"])
        if not p.is_file() or not m or not any(m.groups()): return super().do_GET()
        n = p.stat().st_size; a, b = m.groups()
        lo, hi = (int(a), min(int(b or n), n - 1)) if a else (max(0, n - int(b)), n - 1)
        # a browser only opens 6 downloads at once and a paused video keeps its own, so hand out small pieces. it asks for the next one itself
        if a and not b: hi = min(hi, lo + (1 << 20) - 1)
        if lo > hi: self.send_response(416); self.send_header("Content-Range", f"bytes */{n}"); self.send_header("Content-Length", "0"); return self.end_headers()
        self.send_response(206); self.send_header("Content-Type", "video/mp4"); self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Range", f"bytes {lo}-{hi}/{n}"); self.send_header("Content-Length", str(hi - lo + 1)); self.end_headers()
        with open(p, "rb") as f:
            f.seek(lo); left = hi - lo + 1
            while left and (d := f.read(min(left, 1 << 18))): self.wfile.write(d); left -= len(d)

    def do_GET(self):
        path = self.path.split("?")[0]
        try:
            if path == "/api/state": return self.send(200, state(self.path.partition("?v=")[2]))
            if path == "/api/live": return self.live()
            if path.startswith("/footage/") and self.headers.get("Range"): return self.clip()
            return super().do_GET()
        except (BrokenPipeError, ConnectionResetError): pass      # she scrubbed past it

    def do_POST(self):
        # json only, so other websites can't press these buttons
        if self.headers.get("Content-Type") != "application/json": return self.send(404, {})
        try: q = json.loads(self.rfile.read(min(2000, int(self.headers.get("Content-Length", 0))))); assert isinstance(q, dict)
        except (ValueError, AssertionError): return self.send(400, {})
        if self.path == "/api/film": return self.film(q)
        if self.path == "/api/ok":
            with notify._told() as d: d["_ok"] = time.time()
            return self.send(200, dict(ok=True))
        if self.path == "/api/test":
            with lock:
                if time.time() - last_test[0] < 5: return self.send(429, {})
                last_test[0] = time.time()
            return self.send(200, dict(ok=notify.test()))
        self.send(404, {})

    def film(self, q):
        try: assert re.fullmatch(ID, q["id"]) and q["shot"] in SHOTS
        except (KeyError, AssertionError, TypeError): return self.send(400, {})
        rid = q["id"]
        with lock:
            r = lives.get(q.get("live"))
            if r:                         # a live moment only gets kept if she films it
                rid = f"L{r['meta']['lesson']:02d}_{r['meta']['steps']:010d}_live"
                r = dict(r, meta=dict(r["meta"], id=rid)); f = RUNS / f"{rid}.json"
                if not f.exists():
                    tmp = f.with_suffix(".tmp"); tmp.write_text(json.dumps(r, separators=(",", ":"))); tmp.rename(f)
            if not (RUNS / f"{rid}.json").is_file(): return self.send(404, {})
            with open(RUNS / "film_queue.jsonl", "a") as f:
                f.write(json.dumps(dict(id=rid, shot=q["shot"], slow=bool(q.get("slow")), t=time.time())) + "\n")
        self.send(200, dict(ok=True))


def lesson_ready(n):
    with lock: return any(l["id"] == n and l["ready"] for l in school())


def my_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try: s.connect(("192.0.2.1", 9)); return s.getsockname()[0]      # sends nothing, just asks which way is out
    except OSError: return None
    finally: s.close()


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--port", type=int, default=4600)
    ap.add_argument("--wifi", action="store_true", help="also let your phone on the same wifi see it")
    a = ap.parse_args()
    FOOTAGE.mkdir(exist_ok=True)
    srv = ThreadingHTTPServer(("0.0.0.0" if a.wifi else "127.0.0.1", a.port), functools.partial(H, directory=str(ROOT / "web")))
    threading.Thread(target=Watch().forever, args=(lesson_ready,), daemon=True).start()
    print(f"watch frank: http://localhost:{a.port}", flush=True)
    if a.wifi and my_ip(): print(f"on your phone: http://{my_ip()}:{a.port}", flush=True)
    srv.serve_forever()
