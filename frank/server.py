"""The live page. python -m frank.server  ->  http://localhost:4600"""
import argparse, json, re, functools
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from .lessons import LESSONS
ROOT = Path(__file__).resolve().parent.parent
SHOTS = {"follow", "wide", "face", "low", "top", "orbit", "pov"}


def lines(p, n=None):
    if not p.exists(): return []
    out = []
    for l in p.read_text().splitlines()[-n if n else 0:]:
        try: out.append(json.loads(l))
        except ValueError: pass
    return out


class H(SimpleHTTPRequestHandler):
    def log_message(self, *a): pass

    def end_headers(self):
        self.send_header("Cache-Control", "no-cache"); super().end_headers()

    def translate_path(self, path):       # only web/, runs/*.json and footage/*.mp4 are ever served
        path = path.split("?")[0]
        for pre, ext in (("/runs/", ".json"), ("/footage/", ".mp4")):
            if path.startswith(pre):
                f = path[len(pre):]
                ok = re.fullmatch(r"[\w\-]+(/[\w\-]+)?" + re.escape(ext), f)
                return str(ROOT / pre.strip("/") / f) if ok else str(ROOT / "nope")
        return super().translate_path(path)

    def send(self, code, obj):
        b = json.dumps(obj).encode()
        self.send_response(code); self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)

    def do_GET(self):
        if self.path.split("?")[0] == "/api/state":
            R = ROOT / "runs"
            try: st = json.loads((R / "status.json").read_text())
            except (OSError, ValueError): st = None
            pr = lines(R / "progress.jsonl"); step = max(1, len(pr) // 400)
            return self.send(200, dict(status=st, lessons=LESSONS, alerts=lines(R / "alerts.jsonl", 30),
                             progress=pr[::step], runs=lines(R / "index.jsonl", 600),
                             footage=[str(p.relative_to(ROOT / "footage")) for p in
                                      sorted((ROOT / "footage").rglob("*.mp4"), key=lambda p: p.stat().st_mtime)]))
        return super().do_GET()

    def do_POST(self):
        if self.path != "/api/film" or self.headers.get("Content-Type") != "application/json": return self.send(404, {})
        try:
            q = json.loads(self.rfile.read(min(2000, int(self.headers.get("Content-Length", 0)))))
            assert re.fullmatch(r"[\w\-]+", q["id"]) and q["shot"] in SHOTS
        except (ValueError, KeyError, AssertionError, TypeError): return self.send(400, {})
        with open(ROOT / "runs" / "film_queue.jsonl", "a") as f:
            f.write(json.dumps(dict(id=q["id"], shot=q["shot"], slow=bool(q.get("slow")))) + "\n")
        self.send(200, dict(ok=True))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--port", type=int, default=4600)
    ap.add_argument("--wifi", action="store_true", help="also let your phone on the same wifi see it")
    a = ap.parse_args()
    (ROOT / "footage").mkdir(exist_ok=True)
    print(f"watch frank: http://localhost:{a.port}", flush=True)
    ThreadingHTTPServer(("0.0.0.0" if a.wifi else "127.0.0.1", a.port), functools.partial(H, directory=str(ROOT / "web"))).serve_forever()
