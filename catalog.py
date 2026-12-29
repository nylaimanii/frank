"""What goes on the page. Only clips that were picked by hand, filmed, watched all the way through and scored 8 or more.

  python catalog.py            film picks that aren't filmed yet, then write the lists
  python catalog.py --best     only the 10 best of the whole project
  python catalog.py --write    only write the lists
  python catalog.py --refilm NAME   film the picks with NAME in them again

footage/picks.json     the picks: which run, which seconds, the point of it, the angle, the score. `score` is empty until somebody has watched it
footage/clips.json     what the page shows, at most 10 per lesson
footage/clips_hidden.json   everything else we ever filmed. nothing is deleted
"""
import argparse, fcntl, json
from pathlib import Path
import fails, montage
from frank.jobs import NAMES
from frank.lessons import BY_ID, LESSONS

ROOT = Path(__file__).resolve().parent
JOB_NAMES = {"patty_out": "putting the patty on the bun", "top_in": "putting the top bun in the pan", "top_out": "putting the top bun on the burger", "plate": "putting the bottom bun on the plate", "mustard_on": "putting the mustard on the cheese", "salt": "salting the patty, with one brain", **{k: v for k, v in NAMES.items() if k != "plate"}}
FOOT = ROOT / "footage"
KEEP, PICKS = FOOT / ".catalog.json", FOOT / "picks.json"
GOOD, MOST = 8, 10                  # lowest score that goes up, most clips per lesson
TOP = "the 10 best moments"
AGAIN = "he has to do this again: {}"      # the rule got harder and the pass was taken back
NOT_YET = "almost, he hasn't passed it yet: {}"; UNSURE = set()      # frozen, but it got under 80% on starts it had never seen. take a job out of UNSURE when it passes on those
PASSED = "he passed it: {}"             # these go above everything, nyla wants to see a job the night it passes
WHOLE = "he passed it: a whole patty, start to finish"      # every job in one try, a different brain for each job. jobpass.py whole
RECIPES = dict(buns="he passed it: toasting both buns, start to finish", sauce="he passed it: the sauce, start to finish", stack="he passed it: stacking and the plate, start to finish", early_burger="HIS FIRST WHOLE BURGERS: 6 of 440 tries on a practice copy. no mustard and no slices, so they don't count for the finish line", burger="THE WHOLE BURGER, start to finish: 3 clean ones in 89 real tries. ketchup, patty, melted cheese, mustard, toasted buns, no slices, one brain per job")      # whole recipes, all his brains taking turns. the last one here comes first on the page
TWO = "THE BURGER WITH LETTUCE AND TOMATO, start to finish: 3 clean ones in 404 real tries. no pickle yet. the slices start already cut, one brain per job"      # jobs/full_old1_*. the 3 good ones are in clips_more.json, the fails here are for the rough cut
def full():
    """The name of the burger with the pickle, with the real count from the recordings."""
    try: d = json.loads((ROOT / "runs" / "jobs" / "full_tries.json").read_text()); assert d.get("pickle", True); return f"THE BURGER WITH EVERYTHING, start to finish: {sum(m['good'] and not m['broken'] for m in d['tries'])} clean ones in {len(d['tries']):,} real tries. one slice each of lettuce, tomato and pickle. the slices start already cut, he learned the cutting in its own lesson. one brain per job"
    except (OSError, ValueError, AssertionError): return "THE BURGER WITH EVERYTHING: lettuce, tomato and pickle. he is still going for 3 clean ones"
RECIPES["full"] = full()
WHOLE_OLD = "a whole patty, the old recipe: two shakers, both sides (not passed)"      # nyla made the recipe simpler on dec 28. the clips stay up, under their own name
BIG = "lapse_L07"                   # nyla wants this one above everything
TONGUE_FIX, TONGUE_TRY = 29736960, 195772   # last training step and try with the old tongue, which sank into things (runs/brain_before_new_tongue_switch.pt)
CUT_TRY = 235297                    # last try with the old cutting, where the food came apart before the blade was all the way through

tries = lambda r: max(1, r["attempt"])
OPEN = dict(fridge_door="the fridge", jar_lid="the pickle jar", knob="the stove")
KNIFE = {}
REAL_CUTS = lambda run: "chop" in ((run.get("food") or [{}])[-1] or {})      # the new cutting, where the blade has to go all the way through


def knife(r):
    """Which food was on the board, did he finish it, and is it the new cutting. The recorder makes his face happy at the end only if he did."""
    if r["id"] not in KNIFE: run = fails.load(r["id"]); KNIFE[r["id"]] = next((k.rsplit("_", 1)[0] for k in run["props"] if k.endswith("_0")), "food"), r["end"] == "time" and run["feel"][-1] == "happy", REAL_CUTS(run)
    return KNIFE[r["id"]]


def result(r):
    if r["lesson"] == 5:                                                    # the try is over as soon as both are open
        did = [OPEN.get(e.get("what"), "something") for e in r["events"] if e["type"] == "reached"]
        return f"He opens {', then '.join(did) or 'nothing'}. " + ("That ends the try." if len(did) > 1 else dict(time="He's still going when the time runs out.", out="It ends with him going off the kitchen.", stuck="It ends with him upside down.").get(r["end"], ""))
    if r["lesson"] == 7:
        food, good, _ = knife(r); n = sum(e["type"] == "reached" for e in r["events"]); end = r["events"][-1]["t"]
        did = f"He makes {n} cut{'s' * (n != 1)} in the {food}. " if n else f"He doesn't cut the {food}. "
        return did + ("That's enough, so the try ends." if good else "It ends with him upside down." if r["end"] == "stuck" else "It ends with him going off the kitchen." if r["end"] == "out" else f"The {food} goes off the board, so the try ends." if end < 29 else "He's still going when the time runs out.")
    if r["lesson"] == 6:
        if any(e["type"] == "reached" for e in r["events"]): return "He turns the stove on. That ends the try."
        return "He doesn't turn the stove on. " + dict(time="He's still going when the time runs out.", out="It ends with him going off the kitchen.", stuck="It ends with him upside down.").get(r["end"], "")
    got = sum(e["type"] == "reached" for e in r["events"]); g = ("doesn't grab anything" if not got else f"grabs {got} thing{'s' * (got != 1)}") if r["lesson"] == 4 else "doesn't reach a target" if not got else "reaches 1 target" if got == 1 else f"reaches {got} targets"
    return f"He {g}. " + dict(time="He's still going when the time runs out.", out="It ends with him going off the kitchen.", stuck="It ends with him upside down.").get(r["end"], "")


def log_links(runs, listed):
    """Frank's log: the clip that goes with each turning point and each fix. A writes video/turning_points.json, this answers in runs/log_clips.json (all the details) and video/frank_log_clips.json (one clip each, for the log).
    Always a real recording. If the closest one is from a different moment, it says how far off."""
    try: points = json.loads((ROOT / "video" / "turning_points.json").read_text())
    except (OSError, ValueError): return
    def near(L, steps, after=None):
        rs = [r for r in runs if r["lesson"] == L and (after is None or (r["steps"] >= steps if after else r["steps"] <= steps)) and f"L{L:02d}/{r['id']}_whole_wide.mp4" in listed]
        if not rs: return None
        r = min(rs, key=lambda r: (abs(r["steps"] - steps), r["id"])); d = r["steps"] - steps; h = abs(d) * .04 / 3600; how = f"{h:.1f} frank hours" if h >= 1 else f"{h * 60:.0f} frank minutes"
        fails_ = [e for e in listed.values() if e["run"] == r["id"] and e["type"] == "fail" and e["wide"] is None and "_whole" not in e["file"]]
        return dict(near=h <= 2, file=f"L{L:02d}/{r['id']}_whole_wide.mp4", tries=tries(r), what=result(r), fail=fails_[0]["file"] if fails_ else None, off="right then" if h * 60 < 1 else f"closest recording, {how} {'later' if d > 0 else 'earlier'}")
    out = {}
    for p in points:
        if p.get("test_frank"): out[p["id"]] = dict(clips=[], note="No clip. That was a test frank before this mac, and he wasn't recorded."); continue
        got = [near(p["lesson"], p["steps"], False), near(p["lesson"], p["steps"], True)] if p.get("fix") else [near(p["lesson"], p["steps"])]
        out[p["id"]] = dict(clips=[dict(c, when=w) for c, w in zip(got, ("before", "after") if p.get("fix") else ("then",)) if c], note="" if any(got) else "No recording of this lesson yet.")
    for f, d in ((ROOT / "runs" / "log_clips.json", out), (ROOT / "video" / "frank_log_clips.json", {k: v["clips"][0]["file"] for k, v in out.items() if v["clips"] and v["clips"][0]["near"] and v["clips"][0]["when"] == "then"})):
        t = f.with_suffix(".tmp"); t.write_text(json.dumps(d, indent=1)); t.replace(f)      # the log page wants one clip each, and only if it's really from around then. fixes were tested on copies, so they have no clip there


def copies():
    """Runs from a practice copy, not the real frank. They live in runs/copies, have no try number, and never go in the rough cut."""
    out = {}
    for f in sorted((ROOT / "runs" / "copies").glob("*.json")): m = json.loads(f.read_text())["meta"]; out[f"copies/{f.stem}"] = dict(m, id=f"copies/{f.stem}", attempt=0, steps=TONGUE_FIX + 1, copy=True)
    return out


def jobs():
    """Tries by the one brain that passed a job, by itself. jobpass.py records them. No try number: it isn't practice."""
    out = {}
    used = {p["run"] for p in json.loads(PICKS.read_text())}      # only the ones with a clip. there are thousands and they're big
    for f in sorted(f for f in (ROOT / "runs" / "jobs").glob("*_[0-9][0-9]*.json") if f"jobs/{f.stem}" in used): m = json.loads(f.read_text())["meta"]; out[f"jobs/{f.stem}"] = dict(m, id=f"jobs/{f.stem}", attempt=0, steps=TONGUE_FIX + 1)
    return out


def taped():
    """Real practice tries that weren't filmed at the time, opened from the tape with python -m frank.tape open LESSON TRY --to runs/taped (then named TRY.json). They keep their real try number."""
    out = {}
    for f in sorted((ROOT / "runs" / "taped").glob("*.json")): m = json.loads(f.read_text())["meta"]; out[f"taped/{f.stem}"] = dict(m, id=f"taped/{f.stem}", steps=m.get("steps") or TONGUE_FIX + 1)
    return out


def frozen(job): return bool(json.loads((ROOT / "runs" / "team" / "team.json").read_text()).get(job, {}).get("frozen"))


def rows(p, r):
    """The main clip and the full wide of one pick."""
    name = f"picks/L{p['lesson']:02d}_{"copy" if r.get("copy") else r["job"] if r.get("job") else format(r["attempt"], "06d")}_{p['name']}"; at = p["at"]; secs = round(p["to"] - p["from"], 1); out = []
    for shot, file, wide, slow in [("near", f"{name}.mp4", None, 1), ("wide", f"{name}_full.mp4", f"{name}.mp4", 1)] + ([("near", f"{name}_slow.mp4", f"{name}.mp4", 4)] if p.get("slowmo") else []):
        a, b = p["slowmo"] if slow > 1 else (p["from"], p["to"]); secs = round((b - a) * slow, 1)
        job = dict(id=r["id"], shot=shot, at=at, to=b, slow=slow, width=1920, height=1080, out=str(FOOT / file), **{"from": a})
        if shot == "near" and p.get("cam"): job["cam"] = p["cam"]; job["shot"] = "fixed" if "pos" in p["cam"] else shot      # {pos, at, fov} is a camera that stands still
        out.append(dict(file=file, moment=p["name"], wide=wide, group=(WHOLE_OLD if "_old" in r["id"] else WHOLE) if r.get("job") == "whole" else TWO if r["id"].startswith("jobs/full_old1_") else RECIPES[r["job"]] if r.get("job") in RECIPES else ((NOT_YET if r["job"] in UNSURE else PASSED) if frozen(r["job"]) else AGAIN).format(JOB_NAMES.get(r["job"], r["job"])) if r.get("job") else TOP if p.get("best") and (p.get("score") or 0) >= GOOD else BY_ID[p["lesson"]]["title"], type=p["kind"], title=p["title"] + ("" if not wide else ", slow mo" if slow > 1 else ", whole kitchen"), what=p["what"], why=p["why"],
                        watch=[dict(t=round((at - a) * slow, 1), see="the moment")], lesson=p["lesson"], tries=None if r.get("copy") or r.get("job") else tries(r), copy=bool(r.get("copy")), angle="wide" if not wide or slow > 1 else "whole kitchen", angle_why="close enough to see his face and what he's using" if not wide else "the whole kitchen, so you can see where he is",
                        slow=slow, job_passed=r.get("job") if r.get("job") not in ("whole", *RECIPES) else None, speed=None, posed=False, fact=None, step=None, extra=False, secs=secs, run=r["id"], score=p.get("score"), best=p.get("best"), off=p.get("off"), before_tongue_fix=r["steps"] <= TONGUE_FIX, before_real_cutting=tries(r) <= CUT_TRY if p["lesson"] == 7 and not r.get("copy") else None, job=job))
    return out


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--write", action="store_true"); ap.add_argument("--best", action="store_true"); ap.add_argument("--refilm", metavar="NAME"); a = ap.parse_args()
    lock = open(FOOT / ".lock", "w"); fcntl.flock(lock, fcntl.LOCK_EX); runs = fails.index(); by = {r["id"]: r for r in runs} | copies() | jobs() | taped(); montage.CLIPS.mkdir(parents=True, exist_ok=True)
    picks = [p for p in json.loads(PICKS.read_text()) if p["run"] in by]; picks.sort(key=lambda p: (not p.get("best"), p.get("best") or 0, -p["lesson"])); every = [e for p in picks for e in rows(p, by[p["run"]])]
    todo = [e for e in every if (not a.best or e["best"]) and (not (FOOT / e["file"]).exists() or a.refilm and a.refilm in e["file"])]
    if todo and not a.write:
        (FOOT / "picks").mkdir(exist_ok=True); montage.FORCE = True; montage.shoot([dict(job=e["job"], secs=e["secs"]) for e in todo])
    # the page
    there = lambda e: (FOOT / e["file"]).exists(); clean = lambda e: {k: v for k, v in e.items() if k != "job"}; count = {}; show = []
    for p in sorted(picks, key=lambda p: (not p.get("best"), p.get("best") or 0, p["lesson"], p["kind"] != "first", -(p.get("score") or 0))):
        if by[p["run"]].get("job"): continue
        if p.get("off") or (p.get("score") or 0) < GOOD or count.get(p["lesson"], 0) >= MOST: continue
        mine = [clean(e) for e in rows(p, by[p["run"]]) if there(e)]
        if mine and not mine[0]["wide"]: show += mine; count[p["lesson"]] = count.get(p["lesson"], 0) + 1
    try: laps = [e for e in json.loads((FOOT / "timelapse" / "laps.json").read_text()) if there(e) and (e.get("score") or 0) >= GOOD]       # timelapse.py writes this
    except (OSError, ValueError): laps = []
    try: cut = [e for e in [json.loads((FOOT / "rough_cut.json").read_text())] if there(e)]       # montage.py writes this
    except (OSError, ValueError): cut = []
    done = {j: json.loads((ROOT / "runs" / "jobs" / f"{j}_tries.json").read_text())["team"].get("t", (ROOT / "runs" / "jobs" / f"{j}_tries.json").stat().st_mtime) for j in {r["job"] for r in by.values() if r.get("job")} - {"whole", *RECIPES}}; done |= {"whole": 0, "whole_old": 0} if any(r.get("job") == "whole" for r in by.values()) else {}; done |= {j: 0 for j in RECIPES if any(r.get("job") == j for r in by.values())}      # the jobs he passed go above everything, the newest pass first, 3 clips each
    new = [clean(e) for j in sorted(done, key=lambda j: (j != "whole_old", [*RECIPES].index(j) + 1 if j in RECIPES else 0, j.startswith("bun"), j == "whole", frozen(j) and j not in UNSURE, done[j]), reverse=True) for p in sorted([p for p in picks if by[p["run"]].get("job") == j.removesuffix("_old") and ("_old" not in p["run"]) == (j != "whole_old") and not p.get("off") and (p.get("score") or 0) >= GOOD], key=lambda p: -p["score"])[:8 if j == "early_burger" else 12 if j == "full" else 6 if j == "burger" else 3] for e in rows(p, by[p["run"]]) if there(e)]
    best = [e for e in show if e["group"] == TOP]; order = [l["title"] for l in LESSONS]; rest = sorted([e for e in show if e["group"] != TOP], key=lambda e: order.index(e["group"])); big = [dict(e, group="the big one") for e in laps if e["moment"] == BIG]; show = new + big + best + [e for e in laps if e["moment"] != BIG] + cut + rest
    try: more = [e for e in json.loads((FOOT / "clips_more.json").read_text()) if there(e) and all(e["file"] != x["file"] for x in show)]      # the 3 with lettuce and tomato, filmed by agent D. they go right under the ones with everything
    except (OSError, ValueError): more = []
    n = sum(e["group"] == RECIPES["full"] for e in show); show = show[:n] + more + show[n:]
    try: known = json.loads(KEEP.read_text())
    except (OSError, ValueError): known = {}
    shown = {e["file"] for e in show}; old = [e for f, e in known.items() if f not in shown and (FOOT / f).exists()] + [dict(clean(e), hidden="not watched yet" if e["score"] is None else e["off"] if e.get("off") else f"scored {e['score']}") for e in every if there(e) and e["file"] not in shown]
    for f, d in ((FOOT / "clips.json", show), (FOOT / "clips_hidden.json", old)): t = f.with_suffix(".tmp"); t.write_text(json.dumps(d, indent=1)); t.replace(f)
    log_links(runs, {e["file"]: e for e in old + show}); story(best, laps, new + rest); print(f"{sum(not e.get('wide') for e in show)} clips on the page, {len(old)} files hidden, {sum(p.get('score') is None for p in picks)} picks waiting to be watched", flush=True)


def story(best, laps, rest):
    out = ["# the story, in order", "", "Everything is real training, at real speed. Only the time lapses are sped up. Tries are counted from his very first one, across all lessons. Files are in footage/, and every clip has a whole kitchen version with _full in its name.", ""]
    def line(e): return [f"- **{e['title']}** ({e['type']}, {'a practice copy, not the real frank' if e.get('copy') else 'the brain for this job, by itself' if e.get('job_passed') else 'different brains for different jobs, same frog' if e['group'] in (WHOLE, WHOLE_OLD, *RECIPES.values()) else 'try ' + format(e['tries'], ',')}, {e['secs']:.0f} s) `{e['file']}`", f"  - what: {e['what']}", f"  - why it's here: {e['why']}", f"  - the moment is at {e['watch'][0]['t']:.1f} s"]
    out += [f"## {TOP}", ""] + [l for e in best if not e["wide"] for l in line(e)] + [""]
    if laps:
        import timelapse; out += ["## time lapses", ""] + [l for e in laps for l in [f"- **{e['title']}** ({e['secs']:.0f} s) `{e['file']}`", *(f"  - {x}" for x in timelapse.lines(e["timecodes"]))]] + [""]
    for g in dict.fromkeys(e["group"] for e in rest): out += [f"## {g}", ""] + [l for e in rest if e["group"] == g and not e["wide"] for l in line(e)] + [""]
    f = ROOT / "video" / "story.md"; f.parent.mkdir(exist_ok=True); f.write_text("\n".join(out) + "\n")


if __name__ == "__main__": main()
