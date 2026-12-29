"""Texts Nyla on Telegram, only when it matters. Always logs to runs/alerts.jsonl too.

  say("passed", lesson=4, total=81200)      he passed a lesson
  say("job", job="season")                  he passed one job of the burger
  say("patty", good=3, n=40)                     3 clean whole patties, and out of how many
  say("recipe", job="sauce", good=5, n=20)  a whole recipe worked 3 times on camera
  say("kitchen", job="ketchup")             a job of the whole burger, lesson 12
  done()                                    3 clean whole burgers, he's finished. python -m frank.notify done
  done_full()                               3 clean ones with the slices on, says which. python -m frank.notify done_full
  say("flat", job="season", rate=.81)       no better for 2 hours. jobs.py decides that
  say("ask")                                box A stopped on a question and waits for her
  say("trainer") say("camera") say("crash") something stopped
  say("video", what="the walking time lapse")   a big video is ready. `what` is 5 words max

Those are the only things that text her. Anything else goes through tell() and just shows on the page.
The rules for the lines are at the bottom of ORDERS.md: fact first, 15 words, dry, roast frank and never nyla.

Never says the same thing twice: every alert has a key, remembered in runs/told.json.
clear(key) lets it speak again, for things that get fixed and can break again later.

Put these in a file called .env (never commit it):
  TELEGRAM_BOT_TOKEN=...
  TELEGRAM_CHAT_ID=...
"""
import contextlib, fcntl, json, os, random, re, sys, time, urllib.parse, urllib.request
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
RUNS = Path(os.environ.get("FRANK_RUNS", ROOT / "runs"))      # a test writes in its own folder, never on the page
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


# lesson: (frank can ___, he's stuck on ___)
WORDS = {1: ("walk", "walking"), 2: ("stay in the kitchen", "staying in the kitchen"), 3: ("find everything", "finding things"),
         4: ("grab things", "grabbing things"), 5: ("open things", "opening things"), 6: ("turn on the stove", "the stove"),
         7: ("use a knife", "the knife"), 8: ("cook a patty", "the patty"), 9: ("toast buns", "the buns"),
         10: ("do the sauce", "the sauce"), 11: ("stack a burger", "stacking the burger"), 12: ("make a whole burger", "the whole burger"), 13: ("make a burger with everything", "the burger with everything")}
LINES = {
    "passed": [
        "frank can {can} now. took him {n} tries. proud, i guess.",
        "frank can {can} now. {n} tries. nobody clapped.",
        "frank can {can} now. {n} tries. please don't encourage him.",
        "frank can {can} now. {n} tries. he's already smug.",
        "frank can {can}. it took {n} tries. he's calling it talent.",
        "frank can finally {can}. {n} tries. i need a nap.",
        "frank learned to {can}. {n} tries. i aged.",
        "frank can {can} now. {n} tries. he'd like a day off.",
        "frank can {can} now. {n} tries. let's not count them.",
        "frank can {can} now. {n} tries. he wants a raise.",
        "frank passed. he can {can} now. {n} tries. anyway.",
        "frank can {can} now. {n} tries. he's telling everyone.",
        "frank can {can} now. i'm as surprised as you.",
        "frank can {can} now. he's already bored of it."],
    "job": [
        "frank passed {job}. {left} left till the burger. he's already smug.",
        "frank passed {job}. {left} to go till the burger. nobody clapped.",
        "frank passed {job}. {left} left. he's calling it talent.",
        "frank passed {job}. {left} left. please don't encourage him.",
        "frank passed {job}. {left} left. he'd like a day off."],
    "kitchen": [
        "frank passed {job} in the burger kitchen. he's already smug.",
        "frank passed {job} in the burger kitchen. nobody clapped."],
    "patty": [
        "frank made {good} clean patties in {n} tries. {left} left till the burger.",
        "{good} clean patties in {n} tries. {left} left. frank only remembers the {good}."],
    "recipe": [
        "frank passed {job}, {good} clean out of {n}. {left} left. nobody clapped.",
        "frank passed {job}, {good} clean out of {n}. {left} left. he made a mess."],
    "done": [
        "frank's done. {good} clean whole burgers in {n} tries. he wants a tip.",
        "{good} clean whole burgers in {n} tries. frank's done. he already forgot how."],
    "done_full": [
        "{good} clean burgers with everything on them, {n} tries. frank's done. again.",
        "frank's done. {good} clean burgers with everything, {n} tries. he wants two tips."],
    "done_two": [
        "{good} clean burgers with {what}, {n} tries. no {missing} yet. frank blames it."],
    "ask": [
        "box A has a question for you. frank's stuck until you answer. he's no help."],
    "flat": [
        "no progress on {job} for 2 hours. best is {pct}. frank's not worried.",
        "2 hours on {job}, no better. best is {pct}. frank's thrilled anyway.",
        "frank's been flat on {job} for 2 hours. best is {pct}. bless him.",
        "frank's no better at {job} than 2 hours ago. best is {pct}."],
    "stuck": [
        "frank's stuck on {on}. he thinks it's going great. tell box A.",
        "frank's stuck on {on}. his best is {pct}. tell box A.",
        "frank's stuck on {on}. i can't watch this alone. tell box A.",
        "frank's stuck on {on}. staring at him didn't help. tell box A.",
        "frank's stuck on {on}. he's made peace with it. tell box A.",
        "frank's stuck on {on}. best so far, {pct}. bless him. tell box A.",
        "frank's stuck on {on}. confidence is not the problem. tell box A.",
        "frank's stuck on {on}. no thoughts in there today. tell box A."],
    "crash": [
        "training crashed twice in a row. tell box A. frank says it wasn't him.",
        "training crashed twice in a row. tell box A. frank saw nothing.",
        "training keeps crashing. tell box A. frank's enjoying the break.",
        "training keeps crashing. tell box A. frank's no help.",
        "training crashed, then crashed again. tell box A. frank's napping.",
        "training crashed twice in a row. tell box A. i'm blaming frank."],
    "trainer": [
        "training stopped. tell box A. frank's thrilled.",
        "training stopped. tell box A. frank has not noticed.",
        "training stopped. tell box A. frank's calling it a holiday.",
        "training stopped. tell box A. frank's learning nothing. more than usual.",
        "training stopped. tell box A. frank says take your time.",
        "training stopped. tell box A. frank's just sitting there."],
    "camera": [
        "filming stopped. tell box E. frank's still posing.",
        "filming stopped. tell box E. frank's falling over for nobody.",
        "filming stopped. tell box E. frank wants to speak to someone.",
        "filming stopped. tell box E. frank hasn't noticed.",
        "filming stopped. tell box E. frank's best work, unseen.",
        "filming stopped. tell box E. frank's taking it personally."],
    "video": [
        "{what} is ready. it's on the page. frank thinks he's the star.",
        "{what} is ready. it's on the page. frank falls a lot.",
        "{what} is ready. it's on the page. frank's asking for reviews.",
        "{what} is ready. it's on the page. frank's watched it twice.",
        "{what} is ready. it's on the page. frank wants royalties.",
        "{what} is ready. it's on the page. i've seen enough of him."],
    "test": [
        "this is a test. texts work. frank contributed nothing.",
        "this is a test. texts work. unlike frank.",
        "this is a test. texts work. frank's not involved."],
}
NEEDS = {"ask", "stuck", "flat", "crash", "trainer", "camera"}


def fits(x): return len(x.split()) <= 15 and x.count("\n") < 3 and "!" not in x and x.isascii()


def line(kind, facts, used):
    """A line that hasn't been used lately. Lines missing a fact are skipped, numbers never get made up."""
    ok = []
    for i, t in enumerate(LINES[kind]):
        try: x = t.format(**facts)
        except KeyError: continue
        if kind == "video" and re.search(r"[^s]s$| and ", w := facts.get("what", "")) and not w.split()[0].endswith("ing"): x = x.replace(" is ready. it's on", " are ready. they're on")      # time lapses are, toasting both buns is
        if fits(x): ok.append((i, x))
    if not ok: return None
    fresh = [o for o in ok if o[0] not in used] or [o for o in ok if o[0] != used[-1]] or ok
    i, x = random.choice(fresh)
    if i in used: used.clear()
    used.append(i); return x


def lesson_tries(lesson, total):
    """Tries for this lesson alone: the count now minus the count when he passed the one before."""
    if lesson == 1: return total
    for l in reversed((RUNS / "index.jsonl").read_text().splitlines() if (RUNS / "index.jsonl").exists() else []):
        try: m = json.loads(l)
        except ValueError: continue
        if m.get("lesson") == lesson - 1 and m.get("tag") == "passed" and m["attempt"] < total: return total - m["attempt"]


def send(text):
    if "FRANK_RUNS" in os.environ: return False        # a test run. never text her about those
    e = _env(); tok, chat = e.get("TELEGRAM_BOT_TOKEN"), e.get("TELEGRAM_CHAT_ID")
    if not (tok and chat): return False
    data = urllib.parse.urlencode(dict(chat_id=chat, text=text)).encode()
    for again in (True, False):
        try: urllib.request.urlopen(f"https://api.telegram.org/bot{tok}/sendMessage", data, timeout=10).read(); return True
        except Exception as x: print("telegram didn't send:", type(x).__name__, flush=True)   # never print the token
        if again: time.sleep(3)
    return False


def _log(text, needs_you, key):
    with open(RUNS / "alerts.jsonl", "a") as f:
        f.write(json.dumps(dict(t=time.time(), text=text, needs_you=needs_you, key=key)) + "\n")
    print(("NEEDS YOU: " if needs_you else "") + text, flush=True)


# how a text says each job
JOB_WORDS = dict(season="seasoning", first="walking up and seasoning", putdown="putting the shaker down", wait="waiting", side="the side cheese", season2="the other side", stove="the stove", flip="the flip", cheese="the cheese", buns="the buns", bun_in="putting the buns in", bun_out="taking the buns out", sauce="the sauce", ketchup="the ketchup", mustard="the mustard", lettuce_on="the lettuce", tomato_on="the tomato", pickle_on="the pickle", top_all="the tall top bun", stack="stacking", plate="plating", patty="the whole patty", burger="the whole burger")


def say(kind, lesson=None, total=None, rate=None, what=None, detail="", job=None, left=None, since=None, called=None, n=None, good=None, on=None, missing=None):
    """Texts her, once per thing. Returns True if it went out."""
    f = {}
    if lesson in WORDS: f["can"], f["on"] = WORDS[lesson]
    if total and kind == "passed" and (n := lesson_tries(lesson, total)): f["n"] = f"{n:,}"
    if rate is not None: f["pct"] = f"{rate:.0%}"
    if what: f["what"] = what
    if on: f["what"], f["missing"] = on, missing
    if n: f["n"], f["good"] = f"{n:,}", good
    if job: f["job"] = JOB_WORDS.get(job) or (called if called and len(called.split()) < (7 if kind == "kitchen" else 5) else job.replace("_", " "))      # long names don't fit in 15 words
    if left is not None: f["left"] = f"{left} job" + "s" * (left != 1)
    key = " ".join(str(x) for x in (kind, lesson, what, job, since and int(since)) if x is not None)
    with _told() as d:
        if kind == "crash":                        # the first one restarts itself, no need to bother her
            prev, d["_crash"] = d.get("_crash", 0), time.time()
            if time.time() - prev > CRASH_GAP: d.pop("crash", None); return False
        if key in d: return False
        text = line(kind, f, d.setdefault("_used", {}).setdefault(kind, []))
        if not text: print("no line fits", kind, f, flush=True); return False
        d[key] = time.time(); quiet = False
        if kind == "stuck": quiet = True      # only on the page. the 2 hour rule texts her now
        if kind == "passed": d.pop(f"stuck {lesson}", None)
    if detail: print(detail, flush=True)
    _log(text, kind in NEEDS, key)
    return False if quiet else send(text)


def tell(text, needs_you=False, key=None):
    """The old way in. Things she wants texts about get turned into say(), the rest only shows on the page."""
    if m := re.match(r"frank passed lesson (\d+).*?took ([\d,]+) tries", text):
        return say("passed", lesson=int(m[1]), total=int(m[2].replace(",", "")))
    if m := re.match(r"frank's (?:been )?stuck on (.+?)(?: at|,) (\d+)%", text):
        from .lessons import LESSONS
        n = next((l["id"] for l in LESSONS if l["title"] == m[1]), None)
        if n: return say("stuck", lesson=n, rate=int(m[2]) / 100)
    if text.startswith("training crashed"): print(text, flush=True); return say("crash")
    key = key or re.sub(r"\d[\d,.]*", "#", text)       # same words with a different number is still the same alert
    with _told() as d:
        if key in d: return False
        d[key] = time.time()
    _log(text, needs_you, key); return False


def done():
    """The last text: he's finished. Only goes out once there really are 3 clean whole burgers on camera, with the real count.
    If telegram doesn't answer it can be run again."""
    from .jobs import patties
    b = patties("burger")
    if not b or not b["t"]: print(f"not yet: {b['clean'] if b else 0} clean whole burgers, he needs 3"); return False
    if say("done", good=b["clean"], n=b["tries"]): return True
    if "done" in told() and time.time() - told()["done"] < 5: clear("done")      # it didn't get through
    return False


def done_full():
    """The second finish line: 3 clean burgers with the slices on. Looks in the saved runs what's really on all of them. If something is missing the text says so."""
    from .jobs import patties, slices, SLICES
    b, on = patties("full"), slices()
    if not b or not b["t"]: print(f"not yet: {b['clean'] if b else 0} clean ones, he needs 3"); return False
    if not on: print("not sent: no slice is on all of the clean ones, or a saved run is missing"); return False
    kind = "done_full" if on == SLICES else "done_two"; missing = " or ".join(s for s in SLICES if s not in on)
    if say(kind, good=b["clean"], n=b["tries"], on=None if kind == "done_full" else " and ".join(on), missing=missing): return True
    if kind in told() and time.time() - told()[kind] < 5: clear(kind)      # it didn't get through
    return False


def test():
    with _told() as d: text = line("test", {}, d.setdefault("_used", {}).setdefault("test", []))
    return send(text)


if __name__ == "__main__":
    words = " ".join(a for a in sys.argv[1:] if a != "--needs-you")
    ok = done() if words == "done" else done_full() if words == "done_full" else tell(words, "--needs-you" in sys.argv) if words else test()
    print("sent to telegram" if ok else "not sent" if ready() else "telegram not set up")
