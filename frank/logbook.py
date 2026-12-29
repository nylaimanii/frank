"""Writes video/frank_log.md for nyla, and video/frank_log.json with the same thing for the page.

  python -m frank.logbook

The trainer calls this after every quiz, and ready.py while he waits for a lesson. Numbers come from runs/progress.jsonl,
runs/index.jsonl and runs/practice/. Words come from logtext.py. If something isn't known it says so.
"""
import json, os, time
from pathlib import Path
from .env import DT
from .lessons import LESSONS, STEPS, about
from . import logtext as W

ROOT = Path(__file__).resolve().parent.parent
RUNS, OUT = ROOT / "runs", ROOT / "video"
QUIZ = 48
hrs = lambda steps: steps * DT / 3600
ASLEEP = [(1798345322, 1798347720)]       # the battery ran out and the mac slept, dec 26 11:22 pm to dec 27 12:02 am. nobody practised
awake = lambda a, b: b - a - sum(max(0, min(b, y) - max(a, x)) for x, y in ASLEEP)
pct = lambda v: f"{v:.0%}"


def rows(p):
    try: lines = p.read_text().splitlines()
    except OSError: return []
    out = []
    for l in lines:
        try: out.append(json.loads(l))
        except ValueError: pass
    return out


def practice_stats():
    """side runs on copies of him"""
    m = json.loads((RUNS / "practice" / "measured.json").read_text())
    for k in ("grow", "forget"): m[k] = {a: ", ".join(pct(x) for x in v) for a, v in m[k].items()} | {"raw": m[k]}
    m["forget3"], m["forget3b"] = pct(m["forget"]["raw"]["after"][2]), pct(m["forget"]["raw"]["before"][2])
    m["true4"] = pct(m["passed4"][3])
    m["true5"] = f"{m['true5'][0]:.1%}"
    m["true6"] = pct(m["true6"][0])
    m["k7"] = {k: v if k in ("mouth", "reach") else pct(v) for k, v in m["k7"].items()}
    m["switch"] = {k: v if k == "try" else pct(v) for k, v in m["switch"].items()}
    m["knife"] = {k: pct(v) if isinstance(v, float) else v for k, v in m["knife"].items()}
    m["grab_a"] = {k: pct(v) if k in ("near", "stuck") else v for k, v in m["grab_a"].items()}
    m["open_a"] = {k: pct(v) if k in ("door", "lid") else v for k, v in m["open_a"].items()}
    for o in [o for o in m if o.startswith("open_") and o != "open_a"]: m[o] = {k: pct(v) if k != "steps" else v for k, v in m[o].items()}
    for f in (RUNS / "practice").glob("L0*.jsonl"):
        r = rows(f)
        if not r: continue
        m["_".join(f.stem.split("_")[:2])] = dict(best=pct(max(d["rate"] for d in r)), hours=f"{hrs(r[-1]['steps'] - r[0]['steps']):.0f}",
                                                 kept=next((pct(d["kept"]) for d in reversed(r) if "kept" in d), "not known"))
    return m


def summary():
    """a short note for nyla at the top, written by hand in runs/morning.md"""
    try:
        s, d = (RUNS / "morning.md").read_text().strip(), json.loads((RUNS / "status.json").read_text())
        now = f"lesson {d['lesson']}, {d['title']}, try {d['attempts']:,}."
        if d.get("step"): now += f" He's on {d['step_name']}" + (f" and passes it {pct(d['step_rate'])} of the time." if d.get("step_rate") is not None else ", just started.")
        return s.replace("{now}", now + f" On the whole lesson he passes {pct(d.get('rate') or 0)}.")
    except (OSError, ValueError, KeyError): return ""


def hourly():
    """nyla's hourly line: which job, percent an hour ago, percent now, what changed. all from saved quizzes and our own notes"""
    from . import logtext
    q = [r for r in rows(RUNS / "steps.jsonl") if r.get("job") and r["what"] in ("step quiz", "passed the job")]
    if not q: return []
    notes = []
    for k in [e for v in vars(logtext).values() if isinstance(v, list) for e in v if isinstance(e, dict) and e.get("at") and e.get("title")]:
        try: notes.append((time.mktime(time.strptime(f"{time.localtime(q[-1]['t']).tm_year} " + k["at"], "%Y %b %d, %I:%M %p")), k["title"]))
        except ValueError: pass
    name = lambda r: r["job"]; out, t = [], q[0]["t"] - q[0]["t"] % 3600
    while t < q[-1]["t"]:
        now = [r for r in q if t <= r["t"] < t + 3600]; bits = []
        for j in dict.fromkeys(map(name, now)):
            mine = [r for r in now if name(r) == j]; before = [r for r in q if name(r) == j and r["t"] < t]
            old = f"{pct(before[-1]['rate'])} an hour ago" if before else f"new this hour, started at {pct(mine[0]['rate'])}"
            bits.append(f"**{j}**: {old}, {pct(mine[-1]['rate'])} now" + (", passed and frozen" if any(r["what"] == "passed the job" for r in mine) else ""))
        did = [n for s, n in notes if t <= s < t + 3600]
        if bits: out.append(f"- {time.strftime('%b %d, %I %p', time.localtime(t)).lower().replace(' 0', ' ')} to {time.strftime('%I %p', time.localtime(t + 3600)).lower().lstrip('0')}: " + ". ".join(bits) + ". What changed: " + ("; ".join(did) if did else "nothing") + ".")
        t += 3600
    return out[::-1]


def small_steps(where, lesson):
    """how he did on the smaller steps of a hard lesson, one row per step, and every time he went back to his best"""
    out, back = {}, []
    for r in rows(where / "steps.jsonl"):
        if r["lesson"] != lesson: continue
        if r["what"].startswith("went back"): back.append(f"{time.strftime('%b %d, %I:%M %p', time.localtime(r['t'])).lower()}, try {r['attempts']:,}: he had dropped to {pct(r['rate'])}, so he went back to his best version ({pct(r['best'])})")
        if not r["step"]: continue
        d = out.setdefault(r["step"], dict(step=r["step"], name=about(lesson, r["step"])["name"], does=about(lesson, r["step"])["does"], rates=[], t0=r["t"], passed=False, best=None))
        if r["what"] == "step quiz": d["rates"].append(r["rate"])
        if r["what"] == "new best": d["best"] = r["rate"]
        if r["what"] == "passed the step": d["passed"] = True
        d |= dict(t1=r["t"], tries=r["attempts"])
    return dict(rows=[dict(name=d["name"], does=d["does"], first=pct(d["rates"][0]), best=pct(d["best"] or max(d["rates"])), last=pct(d["rates"][-1]), quizzes=len(d["rates"]), minutes=round(awake(d["t0"], d["t1"]) / 60), tries=f"{d['tries']:,}", passed=d["passed"])
                      for d in sorted(out.values(), key=lambda d: d["step"]) if d["rates"]], back=back)


def clean3(name):
    """3 clean ones on camera, that's how a recipe passes"""
    try: d = json.loads((RUNS / "jobs" / name).read_text()); return d.get("pickle", True) and sum(bool(t.get("good")) and not t.get("broken") for t in d["tries"]) >= 3
    except (OSError, ValueError, KeyError): return False


def split(quiz, runs):
    """one dict per lesson he has started"""
    out, done = [], set()          # recipes pass with 3 clean ones on camera, not with a quiz, so there is no "passed" run of them
    try: done |= set(json.loads((RUNS / "status.json").read_text()).get("passed", []))
    except (OSError, ValueError): pass
    try: done |= {12} if sum(bool(t.get("good")) and not t.get("broken") for t in json.loads((RUNS / "jobs" / "burger_tries.json").read_text())["tries"]) >= 3 else set()
    except (OSError, ValueError, KeyError): pass
    start = dict(steps=0, attempts=0, t=min((m["made"] for m in runs), default=quiz[0]["t"] if quiz else 0))
    for L in LESSONS:
        q = [d for d in quiz if d["lesson"] == L["id"]]
        day = next((m for m in runs if m["lesson"] == L["id"] and m["tag"] == "day_one"), None)
        if not q and not day: continue          # lesson 11 was never trained, he learned the stacking inside the whole burger
        s = dict(start)
        if day: s = dict(steps=day["steps"], attempts=day["attempt"], t=day["made"])
        waited = max(0, awake(start["t"], s["t"])) if out else 0
        new = max((m for m in runs if m["lesson"] == L["id"]), key=lambda m: m["made"], default=None)
        end = q[-1] if q else dict(steps=new["steps"], attempts=new["attempt"], t=new["made"]) if new else s          # the whole burger has no quiz of its own, so his newest run says how far he is
        out.append(dict(L=L, q=q, s=s, end=end, waited=waited, runs=[m for m in runs if m["lesson"] == L["id"]],
                        passed=any(m["lesson"] == L["id"] and m["tag"] == "passed" for m in runs) or L["id"] in done))
        start = end
    return out


def points(x):
    """turning points, found the same way for every lesson"""
    q, s, out = x["q"], x["s"], []
    def add(kind, d, text):
        near = min(x["runs"], key=lambda m: abs(m["steps"] - d["steps"]), default=None)
        out.append(dict(id=f"L{x['L']['id']:02d}-{kind.split()[-1]}-{d['steps']}", kind=kind, hour=round(hrs(d["steps"] - s["steps"]), 1),
                        tries=d["attempts"], steps=d["steps"], rate=d["rate"], text=text, run=near and near["id"], clip=None))
    if not q: return out
    hit = next((d for d in q if d["rate"] > 0), None)
    if hit: add("first progress", hit, f"First quiz where he passed anything: {pct(hit['rate'])}.")
    big = next((d for d in q if d["rate"] >= .5), None)
    if big and big is not hit: add("clicked", big, f"First quiz where he passed at least half: {pct(big['rate'])}.")
    best, best_d, stuck = -1, dict(steps=s["steps"]), None
    for i, d in enumerate(q):
        if d["rate"] > best:
            if stuck: stuck = None
            best, best_d = d["rate"], d
        elif d["steps"] - best_d["steps"] >= 1_000_000 and not stuck:
            stuck = True
            nxt = next((e for e in q[i:] if e["rate"] > best), None)
            how = f"for {hrs((nxt or q[-1])['steps'] - best_d['steps']):.0f} frank hours" + ("" if nxt else (" so far" if not x["passed"] else ""))
            add("got stuck", best_d, f"No better than {pct(best)} {how}.")
    # every slide of 10 points or more from a high, whether it was one bad quiz or slow
    top, low = q[0], None
    def slid(back):
        end = f"Back up by frank hour {hrs(back['steps'] - s['steps']):.1f}." if back else "He hadn't recovered by the newest quiz." if not x["passed"] else ""
        n = 1 + q.index(low) - q.index(top)
        luck = " Small and short, so it may just be luck." if back and n == 2 and top["rate"] - low["rate"] < .18 else ""
        add("got worse", low, f"Slid from {pct(top['rate'])} to {pct(low['rate'])} in {hrs(low['steps'] - top['steps']):.1f} frank hours. {end}{luck}".strip())
    for d in q[1:]:
        if low and d["rate"] >= top["rate"] - .04: slid(d); top, low = d, None
        elif d["rate"] >= top["rate"]: top = d
        elif d["rate"] <= top["rate"] - .10 and (not low or d["rate"] < low["rate"]): low = d
    if low: slid(None)
    if x["passed"]: add("passed", q[-1], f"Passed the lesson with {pct(q[-1]['rate'])}.")
    return sorted(out, key=lambda p: (p["steps"], p["kind"] == "passed"))


def doing(x, a, b, first):
    """one plain sentence, only from what was recorded between steps a and b"""
    r = [m for m in x["runs"] if (a < m["steps"] <= b or (first and m["steps"] == a)) and m["tag"] != "passed"]
    if not r: return "No recordings from this stretch."
    n, one = len(r), len(r) == 1
    back = sum(m["end"] == "stuck" for m in r); out = sum(m["end"] == "out" for m in r)
    got = sum(any(e["type"] == "reached" for e in m["events"]) for m in r)
    word = {4: "grabbed food", 5: "opened something", 6: "turned on the stove", 7: "cut something"}.get(x["L"]["id"], "reached a target")
    bits = [f"{word} in {got}" if got else f"never {word}"]
    if back: bits.append(f"ended stuck on his back in {back}")
    if out: bits.append(f"left the floor in {out}")
    if one: bits = [f"he {word}" if got else f"he never {word}"] + (["ended stuck on his back"] if back else []) + (["left the floor"] if out else [])
    return f"In the {'one recording' if one else f'{n} recordings'} we have, " + ("" if one else "he ") + (", ".join(bits[:-1]) + " and " if len(bits) > 1 else "") + bits[-1] + "."


def by_hour(x):
    """quizzes come about every 1.4 frank hours. neighbours within 5 points are one line"""
    groups, s = [], x["s"]["steps"]
    for d in x["q"]:
        if groups and abs(d["rate"] - groups[-1][0]["rate"]) <= .05: groups[-1].append(d)
        else: groups.append([d])
    out, a = [], s
    for i, g in enumerate(groups):
        b = g[-1]["steps"]; r = [d["rate"] for d in g]; c = [d["calm"] for d in g]
        span = lambda v: pct(v[0]) if pct(min(v)) == pct(max(v)) else f"{pct(min(v))} to {pct(max(v))}"
        out.append(dict(hours=f"{hrs(a - s):.1f} to {hrs(b - s):.1f}", rate=span(r), calm=span(c), doing=doing(x, a, b, i == 0)))
        a = b
    return out


def build(where=RUNS):
    """where: the folder with progress.jsonl and index.jsonl. the second frank has his own"""
    second = where != RUNS
    quiz, runs = rows(where / "progress.jsonl"), [m for m in rows(where / "index.jsonl") if "timelapse" not in m["id"]]
    P = practice_stats(); les = split(quiz, runs)
    clips = {}
    try: clips = json.loads((OUT / "frank_log_clips.json").read_text())
    except (OSError, ValueError): pass
    four = next((x for x in les if x["L"]["id"] == 4), None)
    P["pass4"], P["prev4"] = (pct(four["q"][-1]["rate"]), pct(four["q"][-2]["rate"])) if four and len(four["q"]) > 1 else ("not known",) * 2
    fill = lambda c: {k: v.format(**P) if isinstance(v, str) else v for k, v in c.items()} | dict(clip=clips.get(c["id"]))
    doc = dict(made=time.time(), summary=summary() if not second else "", seconds_per_step=DT, before_mac=[] if second else [fill(c) for c in W.BEFORE_MAC], lessons=[])
    for x in les:
        L, q, s, e = x["L"], x["q"], x["s"], x["end"]
        t = dict(hours=round(hrs(e["steps"] - s["steps"]), 1), minutes=round(awake(s["t"], e["t"]) / 60, 1), tries=e["attempts"] - s["attempts"],
                 waited=round(x["waited"] / 60, 1), first_try=s["attempts"], last_try=e["attempts"])
        P2 = {**P, "tries": f"{t['tries']:,}", "hours": t["hours"], "minutes": t["minutes"]}
        if q:
            top = max(q, key=lambda d: d["calm"]); z = next((d for d in q if d["rate"] > 0), q[-1])
            P2 |= dict(first=pct(q[0]["rate"]), last=pct(q[-1]["rate"]), calmest=pct(top["calm"]), calmest_rate=pct(top["rate"]), zero_hours=f"{hrs(z['steps'] - s['steps']):.0f}")
        pts = points(x)
        for p in pts: p["clip"] = clips.get(p["id"])
        doc["lessons"].append(dict(id=L["id"], start_steps=s["steps"], title=L["title"], passed=x["passed"], pass_at=L.get("pass_at"), totals=t, points=pts, by_hour=by_hour(x),
                                   small=small_steps(where, L["id"]) if L["id"] in STEPS else None,
                                   line=[[round(hrs(d["steps"] - s["steps"]), 2), d["rate"], d["calm"]] for d in q],
                                   changes=[] if second else [fill(c) for c in W.CHANGES if c["lesson"] == L["id"]], tech=W.TECH.get(L["id"], []),
                                   no_changes=bool(x["passed"]) and not second and not any(c["lesson"] == L["id"] for c in W.CHANGES),
                                   facts=[f.format(**P2) for f in W.FACTS.get(L["id"], [])] if x["passed"] else []))
    done = {l["id"] for l in doc["lessons"]}
    # lesson 13 (lettuce, tomato and pickle) was only practised on copies next to it, so it has no quizzes and no hours of its own here. lesson 11 became part of the whole burger
    full = next(L for L in LESSONS if L["id"] == 13)
    if not second and doc["lessons"] and doc["lessons"][-1]["id"] == 12 and any(c["lesson"] == 13 for c in W.CHANGES):
        doc["lessons"].append(dict(id=13, start_steps=les[-1]["end"]["steps"], title=full["title"], passed=clean3("full_tries.json"), pass_at=full["pass_at"], totals=dict(hours=None, minutes=None, tries=None), points=[], by_hour=[], small=None, line=[],
                                   changes=[fill(c) for c in W.CHANGES if c["lesson"] == 13], tech=W.TECH.get(13, []), no_changes=False, facts=W.FACTS.get(13, []) if clean3("full_tries.json") else []))
    nxt = next((L for L in LESSONS if L["id"] not in done and not (12 in done and L["id"] in (11, 13))), None); nxt = nxt if nxt and nxt["ready"] else None
    doc["next"] = nxt and dict(id=nxt["id"], title=nxt["title"], changes=[fill(c) for c in W.CHANGES if c["lesson"] == nxt["id"]], tech=W.TECH.get(nxt["id"], []))
    return doc


def md(d):
    o = ["# frank's log", "", f"Updated by itself, last on {time.strftime('%b %d at %I:%M %p', time.localtime(d['made'])).lower()}. Numbers come from his saved training records.", "",
         *([d["summary"], ""] if d.get("summary") else []),
         *(["**Hour by hour**", "", *hourly(), "", "Rules got stricter on the way, so a number can also drop because the test got harder. What changed says when.", ""] if d.get("summary") else []),
         "**How to read it**", "",
         f"- A frank hour is practice time added up over all the copies of him that practise at once: steps x {d['seconds_per_step']} seconds. Real minutes are ours.",
         f"- A quiz is {QUIZ} tries with nobody helping, and 201 since dec 27, 12:26 am. The pass rate is how many he passed. A few points up or down is luck.",
         "- Calm goes from 0% (losing it) to 100% (not a twitch). Standing still is very calm, so high calm early on isn't a good sign.",
         "- From lesson 4 on, 1 in 5 of the copies review old lessons. Their time counts in frank hours, their tries don't count as tries.", ""]
    def change(c):
        where = " · ".join(v for v in (c.get("at"), c.get("frog") and f"tested on: {c['frog']}", c["kind"]) if v)
        o.extend([f"**{c['title']}** ({where})", "", f"- What was wrong: {c['wrong']}", f"- How we could tell: {c['tell']}", f"- What we changed: {c['did']}",
                  f"- Before: {c['before']}", f"- After: {c['after']}", f"- Did it work: {c['worked']}"] + ([f"- Clip: {c['clip']}"] if c["clip"] else []) + [""])
    o += ["## before this mac: test franks, not this one", ""]
    for c in d["before_mac"]: change(c)
    for l in d["lessons"]:
        t = l["totals"]
        o += [f"## lesson {l['id']}: {l['title']}" + ("" if l["passed"] else " (still learning)"), "", "### totals", "",
              *(["- He practised this only on copies, next to the main training, so there are no hours and tries of his own to count here.", ""] if t["tries"] is None else [
              f"- {t['hours']} frank hours", f"- {t['minutes']} real minutes" + (f", after waiting {t['waited']} minutes for the lesson to be built" if t["waited"] > 1 else ""),
              f"- {t['tries']:,} tries (number {t['first_try']:,} to {t['last_try']:,})", f"- passing bar: {pct(l['pass_at'])}", ""])]
        o += ["### hour by hour", "", "| frank hours | pass rate | calm | what he was doing |", "|---|---|---|---|"] + [f"| {h['hours']} | {h['rate']} | {h['calm']} | {h['doing']} |" for h in l["by_hour"]] + [""]
        if l.get("small") and l["small"]["rows"]:
            o += ["### in smaller steps", "", "A step quiz is 201 tries. He moves up at 80% on two of them in a row. None of these count as passing the lesson, only the full real cut does.", "",
                  "| step | what he does | first quiz | best | last | quizzes | minutes between first and last | at try | passed |", "|---|---|---|---|---|---|---|---|---|"]
            o += [f"| {r['name']} | {r['does']} | {r['first']} | {r['best']} | {r['last']} | {r['quizzes']} | {r['minutes']} | {r['tries']} | {'yes' if r['passed'] else 'not yet'} |" for r in l["small"]["rows"]] + [""]
            o += [f"- {b}" for b in l["small"]["back"]] + ([""] if l["small"]["back"] else [])
        o += ["### turning points", ""] + [f"- **{p['kind']}**, frank hour {p['hour']}, try {p['tries']:,}. {p['text']}" + (f" Clip: {p['clip']}" if p["clip"] else "") for p in l["points"]] + [""]
        o += ["### what we changed", ""]
        if l["changes"]:
            for c in l["changes"]: change(c)
        else: o += ["Nothing. He learned this one with the setup he already had.", ""]
        o += ["### the technical part", ""] + [f"- {x}" for x in l["tech"]] + [""]
        o += ["### worth saying out loud", ""] + ([f"{i}. {f}" for i, f in enumerate(l["facts"], 1)] if l["facts"] else ["Comes when he passes."]) + [""]
    if d["next"]:
        o += [f"## next, lesson {d['next']['id']}: {d['next']['title']}", "", "He hasn't started this one. It's being tested on copies of him first.", ""]
        for c in d["next"]["changes"]: change(c)
    return "\n".join(o)


def turns(d):
    """every turning point and fix, for the camera crew"""
    out = [dict(id=c["id"], lesson=1, steps=0, title=c["title"], fix=True, test_frank=True) for c in d["before_mac"]]
    for l in d["lessons"]:
        out += [dict(id=c["id"], lesson=l["id"], steps=l["start_steps"], title=c["title"], fix=True) for c in l["changes"]]
        out += [dict(id=p["id"], lesson=l["id"], steps=p["steps"], tries=p["tries"], kind=p["kind"], text=p["text"]) for p in l["points"]]
    return out


def write():
    """never lets a log problem stop his training"""
    try:
        d = build(); OUT.mkdir(exist_ok=True)
        files = {OUT / "frank_log.md": md(d), OUT / "frank_log.json": json.dumps(d, indent=1), RUNS / "frank_log.json": json.dumps(d),
                 OUT / "turning_points.json": json.dumps(turns(d), indent=1)}
        two = RUNS / "tries" / "second"          # the second frank redid lessons 1 to 4 so there's film of every try. his numbers are his own
        if (two / "progress.jsonl").exists():
            d2 = dict(build(two), frank="second frank")
            files[OUT / "second_frank_log.json"] = json.dumps(d2, indent=1)
            files[two / "turning_points.json"] = json.dumps(turns(d2), indent=1)
        for f, text in files.items():
            tmp = f.with_name(f".{f.name}.{os.getpid()}.tmp"); tmp.write_text(text); tmp.rename(f)
        return d
    except Exception as x:
        print("the log didn't update:", type(x).__name__, x, flush=True)


if __name__ == "__main__":
    d = write()
    if d: print("wrote video/frank_log.md,", len(d["lessons"]), "lessons,", sum(len(l["points"]) for l in d["lessons"]), "turning points")
    else: raise SystemExit(1)
