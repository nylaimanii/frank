"""Texts Nyla on Telegram, only when it matters. Always logs to runs/alerts.jsonl too.

Never says the same thing twice: every alert has a key, remembered in runs/told.json.
clear(key) lets it speak again, for things that get fixed and can break again later.

Put these in a file called .env (never commit it):
  TELEGRAM_BOT_TOKEN=...
  TELEGRAM_CHAT_ID=...
"""
import contextlib, fcntl, json, os, re, sys, time, urllib.parse, urllib.request
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
RUNS = ROOT / "runs"
CRASH_GAP = 600      # two crashes closer than this are "in a row"


def _env():
    e, f = dict(os.environ), ROOT / ".env"
    if f.exists():
        for line in f.read_text().splitlines():
            if "=" in line and not line.strip().startswith("#"):
                k, v = line.split("=", 1); e.setdefault(k.strip(), v.strip().strip("\"'"))
    return e


def ready():
    e = _env(); return bool(e.get("TELEGRAM_BOT_TOKEN") and e.get("TELEGRAM_CHAT_ID"))


@contextlib.contextmanager
def _told():
    """What's been said already. Locked, because the trainer and the page both use it."""
    RUNS.mkdir(exist_ok=True)
    with open(RUNS / "told.json", "a+") as f:
        fcntl.flock(f, fcntl.LOCK_EX); f.seek(0)
        try: d = json.loads(f.read() or "{}")
        except ValueError: d = {}
        old = json.dumps(d); yield d
        if json.dumps(d) != old: f.seek(0); f.truncate(); f.write(json.dumps(d))


def told():
    with _told() as d: return dict(d)


def clear(*keys):
    with _told() as d:
        for k in keys: d.pop(k, None)


def send(text):
    e = _env(); tok, chat = e.get("TELEGRAM_BOT_TOKEN"), e.get("TELEGRAM_CHAT_ID")
    if not (tok and chat): return False
    try:
        data = urllib.parse.urlencode(dict(chat_id=chat, text=text)).encode()
        urllib.request.urlopen(f"https://api.telegram.org/bot{tok}/sendMessage", data, timeout=10).read()
        return True
    except Exception as x:
        print("telegram didn't send:", type(x).__name__, flush=True)   # never print the token
        return False


def tell(text, needs_you=False, key=None):
    now, crash = time.time(), text.startswith("training crashed")
    # same words with a different number is still the same alert
    key = key or ("crash" if crash else re.sub(r"\d[\d,.]*", "#", text))
    with _told() as d:
        if crash:
            prev, d["_crash"] = d.get("_crash", 0), now
            if now - prev > CRASH_GAP:             # first one. it restarts itself, no need to bother her
                d.pop("crash", None); print(text, flush=True); return False
            text = "training crashed twice in a row. " + text.split("(", 1)[-1].rsplit(")", 1)[0]
        if key in d: print("(already said)", text, flush=True); return False
        d[key] = now
    with open(RUNS / "alerts.jsonl", "a") as f:
        f.write(json.dumps(dict(t=now, text=text, needs_you=needs_you, key=key)) + "\n")
    print(("NEEDS YOU: " if needs_you else "") + text, flush=True)
    return send(("needs you: " if needs_you else "") + text)


if __name__ == "__main__":
    words = " ".join(a for a in sys.argv[1:] if a != "--needs-you")
    ok = tell(words, "--needs-you" in sys.argv) if words else send("test, frank says hi")
    print("sent to telegram" if ok else "not sent" if ready() else "telegram not set up")
