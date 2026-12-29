"""The progress watcher. Which job he's on, his percent, an hour ago, and what's left till the burger.

A job is one of nyla's: season, flip, cheese, buns, sauce, stack, plate, and the ones A added in between: putdown (the shaker back on the counter), stove (the knob, on and off), wait (while the patty cooks), season2 (the other side), first (seasoning from how he really walks up), side (the cheese when it's off to his side). Each quiz in runs/steps.jsonl belongs to one.
If a line there says which `job` it is, that counts. Otherwise it follows from the lesson and the step.
He's flat while no quiz is 5 points better than the last time he went up. Only time he's really training counts."""
import json, os, re, time
from pathlib import Path
RUNS = Path(os.environ.get("FRANK_RUNS", Path(__file__).resolve().parent.parent / "runs"))
JOBS = ["patty", "bun_in", "bun_out", "ketchup", "mustard", "stack", "plate"]      # what's left till the burger, nyla's plan of dec 28
PARTS = {"season", "first", "putdown", "stove", "wait", "flip", "season2", "cheese", "side"}      # the patty's own small jobs. they don't have to pass one by one anymore, the whole patty has to work 3 times
CLEAN, PLAN = 3, 1798484700      # clean whole patties he needs. tries from before the new kitchen (dec 28, 2:05 pm) were the old recipe with two shakers
NAMES = dict(season="seasoning the patty", first="walking up and seasoning", putdown="putting the shaker down", wait="waiting while the patty cooks", side="getting the cheese from the side", season2="seasoning the other side", stove="turning the stove on and off", flip="flipping the patty", cheese="putting the cheese on", buns="toasting the buns", bun_in="putting the buns in the pan", bun_out="taking the buns out", sauce="the sauce", ketchup="putting the ketchup on", mustard="putting the mustard on",
             stack="stacking the burger", plate="plating the burger", patty="the whole patty, start to finish", burger="the whole burger",
             lettuce_on="lettuce on the burger", tomato_on="tomato on the burger", pickle_on="pickle on the burger", top_all="top bun on the tall pile")
WITHIN = {8: ["patty"], 9: ["bun_in", "bun_out"], 10: ["ketchup", "mustard"], 11: ["stack", "plate"]}      # which lesson needs which jobs
NEXT = dict(ketchup="the sauce", mustard="the sauce", stack="stacking", plate="the plate")      # what he's waiting for while he keeps practising something he passed
UP, GAP = .05, 600      # points that count as going up, the longest wait between quizzes that still counts as training
NOTE, TEXT = 40 * 60, 2 * 3600
STRICTER = dict(mustard_on=1798526518)      # when a job's rule got harder. scores from before that were too high and don't count, not for his best and not for the flat clock


def rows(p):
    out = []
    try: text = p.read_text()
    except OSError: return out
    for l in text.splitlines():
        try: out.append(json.loads(l))
        except ValueError: pass
    return out


def nice(job, recs):
    """What to call it. A job A adds later gets the name of its step."""
    step = next((r["name"] for r in reversed(recs) if r.get("job") == job and r.get("name")), None)
    return NAMES.get(job) or (re.sub(r"^\w+ step \w+, ", "", step) if step else job.replace("_", " "))


def job_of(r):
    if r.get("job"): return r["job"]
    l, s = r.get("lesson"), r.get("step") or 99
    if l == 8: return "putdown" if s == 8.2 else "season" if s < 4 else "flip" if s < 6 else "cheese" if s < 8 else "patty"
    return {9: "bun_in", 10: "ketchup", 11: "stack"}.get(l) if l < 12 else "burger"


def team():
    try: d = json.loads((RUNS / "team" / "team.json").read_text()); return {j: x for j, x in d.items() if isinstance(x, dict)}
    except (OSError, ValueError, AttributeError): return {}


def patties(name="whole"):
    """The whole recipes in front of the camera (name: whole = the patty, buns = both buns, sauce, burger = the whole burger), counted by jobpass.py: how many were clean, out of how many. None when there are none with the new recipe yet."""
    for n in (f"{name}_tries.part", f"{name}_tries.json"):
        try: d = json.loads((RUNS / "jobs" / n).read_text()); ts = [x for x in d["tries"] if x.get("made", 0) > PLAN]
        except (OSError, ValueError, KeyError): continue
        good = [x["made"] for x in ts if x.get("good") and not x.get("broken")]
        if ts: return dict(clean=len(good), tries=len(ts), need=CLEAN, t=sorted(good)[CLEAN - 1] if len(good) >= CLEAN else None, pickle=d.get("pickle", True))      # pickle: False when jobpass.py made them with lettuce and tomato only


def recipes():
    """{lesson: its clean ones on camera}, for the lessons that pass with 3 of them."""
    return {8: patties(), 9: patties("buns"), 10: patties("sauce"), 11: patties("stack"), 12: patties("burger"), 13: patties("full")}


def only_two():
    """The burgers with lettuce and tomato only, no pickle: from the running count, or from the one jobpass.py put away (full_old1 ...) when he went on with the pickle."""
    names = ["full"] + sorted((p.name[:-len("_tries.json")] for p in (RUNS / "jobs").glob("full_old*_tries.json")), reverse=True)
    return next((p for p in map(patties, names) if p and not p["pickle"]), None)


SLICES = ["lettuce", "tomato", "pickle"]


def slices(name="full"):
    """Which slices are really on every one of the clean burgers, looked up in the saved runs, not in what they were meant to be. None when a run can't be read."""
    for n in (f"{name}_tries.part", f"{name}_tries.json"):
        try: good = [x for x in json.loads((RUNS / "jobs" / n).read_text())["tries"] if x.get("good") and not x.get("broken")]
        except (OSError, ValueError, KeyError): continue
        try: on = [json.loads((RUNS / f"{x['id']}.json").read_text())["food"][-1]["stack"] for x in good]
        except (OSError, ValueError, KeyError, IndexError): return None
        return [s for s in SLICES if on and all(s in o or s + "s" in o for o in on)]      # the kitchen says pickles


def over(st):
    """Is he finished with what he's on? Then the trainer is stopped on purpose. Lesson 13 is nyla's second finish line, the burger with everything on it."""
    p = patties("full" if (st or {}).get("lesson") == 13 else "burger") or {}
    return p.get("t") if p.get("pickle", True) else None      # with only lettuce and tomato on them he isn't finished, the pickle is still to come


def doubted():
    """Jobs with a frozen brain that got under 80% on starts it had never seen. E marks their clips, see UNSURE in catalog.py."""
    try: d = json.loads((RUNS.parent / "footage" / "clips.json").read_text()); d = d if isinstance(d, list) else d.get("clips", [])
    except (OSError, ValueError, AttributeError): return set()
    return {c["job_passed"] for c in d if isinstance(c, dict) and c.get("job_passed") and "hasn't passed it yet" in (c.get("group") or "")}


def passed(recs, st):
    """{job: when he passed it}. A job only counts while its brain is frozen: two quizzes over 80% and no broken rules, see train.py.
    When a rule gets harder A unfreezes it, and then he has to pass it again."""
    out, now = {}, team()
    for r in recs:
        if r.get("what") == "passed the job" and job_of(r) not in ("patty", "burger") and job_of(r) not in now: out[job_of(r)] = r["t"]
    out |= {j: x.get("t", 0.) for j, x in now.items() if x.get("frozen")}
    for j in doubted(): out.pop(j, None)
    if (p := patties()) and p["t"]: out["patty"] = p["t"]
    for l, p in recipes().items():      # 3 clean whole ones on camera: then its jobs are good enough, even under 80%
        if p and p["t"]:
            for j in WITHIN.get(l, []): out.setdefault(j, 0.)
    for l in st.get("passed", []):
        for j in WITHIN.get(l, []): out.setdefault(j, 0.)
    return out


def look(now=None, recs=None, st=None):
    """Everything the line on the page and the watcher need, or None when he isn't on a burger job."""
    now = now or time.time(); recs = rows(RUNS / "steps.jsonl") if recs is None else recs
    if st is None:
        try: st = json.loads((RUNS / "status.json").read_text())
        except (OSError, ValueError): return None
    qs = [r for r in recs if r.get("what") == "step quiz" and r.get("rate") is not None and r["t"] <= now]
    have = {(r["lesson"], r.get("step")) for r in qs}
    # a lesson without steps only has its own quizzes
    qs += [r for r in rows(RUNS / "progress.jsonl") if r.get("lesson", 0) > 8 and r.get("t") and r["t"] <= now and not any(l == r["lesson"] for l, _ in have)]
    job = job_of(st) if st.get("lesson") else None
    if not job: return None
    qs = [dict(r, job=job_of(r)) for r in qs]
    qs = [r for r in qs if r["t"] >= STRICTER.get(r["job"], 0)]
    # every other quiz is the whole patty, start to finish. those only matter once that's what he's on
    if job == "patty" and not st.get("step"): qs = [r for r in qs if r["job"] != "patty"] + [dict(r, job="patty", step=None, name=None) for r in rows(RUNS / "progress.jsonl") if r.get("lesson") == 8 and r.get("t") and r["t"] <= now and (r["t"] >= max(passed(recs, st).values(), default=now))]
    qs = sorted(qs, key=lambda r: r["t"]); mine = [r for r in qs if r["job"] == job]
    # he did another job in between: he starts again from another brain, often with a harder rule, so his old scores don't compare. start counting when he came back to it
    back = max((r["t"] for r in qs if r["job"] != job), default=0)
    final = st.get("lesson") in (12, 13)      # the burger kitchen. every job there is a new one for him, also the ones he passed before, and what counts is the whole burger
    if final: mine = [r for r in mine if r.get("lesson") == st["lesson"]]
    if (final or job not in passed(recs, st)) and job != "patty": mine = [r for r in mine if r["t"] > back]
    done = {job_of(r): r["t"] for r in recs if r.get("what") == "passed the job" and r.get("lesson") == st["lesson"]} if final else passed(recs, st); now_on = recs + [dict(job=job, name=st.get("step_name"))]
    out = dict(job=job, name=nice(job, now_on), final=final, left=0 if final else sum(j not in done for j in JOBS), whole=patties(), recipes=recipes(), burger=patties("burger"), full=(p := patties("full")) and (p if p["pickle"] else None), two=only_two(), lesson=st["lesson"], over=bool(over(st)), next=None if final else next((NEXT[j] for j in JOBS if j not in done and j in NEXT), None), part=job in PARTS and not final, passed=done, undone=[] if final else [j for j in team() if j not in done], now=None, ago=None, flat=0, step_name=st.get("step_name"), done=job in done)
    if not mine: return out
    last = mine[-1]; out.update(now=last["rate"], step=last.get("step"), step_name=last.get("name"))
    if st.get("step") != last.get("step"): out.update(now=None, step=st.get("step"), step_name=st.get("step_name"))      # a new step with no quiz yet
    old = next((r for r in reversed(qs) if r["t"] <= now - 3600), None)
    if old: out["ago"] = dict(rate=old["rate"], job=nice(old["job"], recs) if old["job"] != job else None, same=old["job"] == job and old.get("step") == out["step"])
    best, since, flat, before = {}, None, 0, None
    for r in mine:
        if before: flat += min(r["t"] - before, GAP)
        before, s = r["t"], r.get("step")
        if s not in best or r["rate"] >= best[s] + UP: best[s] = r["rate"]; flat, since = 0, r["t"]      # a step he's never been on is also progress
    out.update(flat=0 if job in done else flat + min(now - before, GAP), since=since, best=max(r["rate"] for r in mine if r.get("step") == last.get("step")))
    return out


def tell_a(j, notes=None):
    """One line in NOTES.md for agent A."""
    p = notes or RUNS.parent / "NOTES.md"; t = time.strftime("%-I:%M %p", time.localtime()).lower(); up = time.strftime("%-I:%M %p", time.localtime(j["since"])).lower()
    pct = "no quiz yet" if j["now"] is None else f"{j['now']:.0%} now"
    line = f"- A (from D's progress watcher, {t}): **he's flat on {j['name']}** ({j['step_name'] or "start to finish"}): {pct}, best {j['best']:.0%}, not 5 points up since {up}, {j['flat'] / 60:.0f} minutes of training. Nyla's rule 6: stop, watch 20 failed tries, fix the biggest reason.\n"
    if p.exists() and not p.read_text().endswith("\n"): line = "\n" + line
    with open(p, "a") as f: f.write(line)
