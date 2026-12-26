"""Texts you on Telegram, only when it matters. Always logs to runs/alerts.jsonl too.

Put these in a file called .env (never commit it):
  TELEGRAM_BOT_TOKEN=...
  TELEGRAM_CHAT_ID=...
"""
import json, os, sys, time, urllib.parse, urllib.request
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent


def _env():
    e, f = dict(os.environ), ROOT / ".env"
    if f.exists():
        for line in f.read_text().splitlines():
            if "=" in line and not line.strip().startswith("#"):
                k, v = line.split("=", 1); e.setdefault(k.strip(), v.strip().strip("\"'"))
    return e


def tell(text, needs_you=False):
    (ROOT / "runs").mkdir(exist_ok=True)
    with open(ROOT / "runs" / "alerts.jsonl", "a") as f:
        f.write(json.dumps(dict(t=time.time(), text=text, needs_you=needs_you)) + "\n")
    print(("NEEDS YOU: " if needs_you else "") + text, flush=True)
    e = _env()
    tok, chat = e.get("TELEGRAM_BOT_TOKEN"), e.get("TELEGRAM_CHAT_ID")
    if not (tok and chat):
        return False
    try:
        data = urllib.parse.urlencode(dict(chat_id=chat, text=("🐸 needs you: " if needs_you else "🐸 ") + text)).encode()
        urllib.request.urlopen(f"https://api.telegram.org/bot{tok}/sendMessage", data, timeout=10).read()
        return True
    except Exception as x:
        print("telegram didn't send:", type(x).__name__, flush=True)   # never print the token
        return False


if __name__ == "__main__":
    ok = tell(" ".join(a for a in sys.argv[1:] if a != "--needs-you") or "test, frank says hi", "--needs-you" in sys.argv)
    print("sent to telegram" if ok else "saved to the page only (telegram not set up)")
