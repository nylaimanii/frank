"""Decides what gets filmed and says why. Films what's missing into footage/, then writes footage/clips.json and video/story.md.

  python catalog.py           film what's missing, fails first, then write both files
  python catalog.py --write   only write the files
  python catalog.py --refilm intro   film those again, for when frank or the kitchen looks different. no name = everything

Every sentence comes from the run data. If a clip has no reason, it isn't listed.
"""
import argparse, fcntl, hashlib, json, shutil, subprocess, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import fails, montage, timelapse
from frank import tape
from frank.lessons import BY_ID, LESSONS

ROOT = Path(__file__).resolve().parent
FOOT = ROOT / "footage"
KEEP = FOOT / ".catalog.json"       # what we wrote about each clip when we filmed it
montage.WORKERS = 2
REDO = 1798347900                   # nyla asked for every time lapse again on dec 27, just after midnight. older ones get rebuilt once
TONGUE_FIX, TONGUE_TRY = 29736960, 195772   # last training step and try with the old tongue, which sank into things (runs/brain_before_new_tongue_switch.pt). brain_before_tongue_fix.pt is only a backup from before the testing
ANGLE = dict(
    wide="whole counter and all of frank, so you can see what he's trying to do", follow="moves with him, so the target and the edge stay in the picture", lock="the camera doesn't move, so all the movement is his",
    low="floor level, because that's where he falls", face="close, for his reaction", top="from above, so you can see the path he takes", orbit="slow arc, to see him from more sides",
    spot="same spot every time, so he's the only thing that changes", push="moves in slowly and ends on his face", crash="stays still for the fall, then goes in close", pov="from where his eyes are", counter="from the worktop, down at him", shoulder="from behind him, so you see what he's working on", tip="right beside the tip of his tongue, so you see what it touches", board="right behind the cutting board, so the food is in front and he's behind it", pan="right behind the stove, so the pan is in front and he's behind it")
ONE = dict(first_ever="the first try ever", day_one="first try at a new lesson", passed="the run where he passed")
STEPS = [(1, "get the food out of the fridge", 5), (2, "chop the lettuce, slice the tomato", 7), (3, "open the jar, get a whole pickle out, slice it", 7), (4, "turn on the stove", 6), (5, "salt and pepper on both sides of the patty", 8),
         (6, "cook the patty, flip it, melt the cheese", 8), (7, "toast both buns, cut side down", 9), (8, "ketchup on one bun, mustard on the other", 9), (9, "stack it", 10), (10, "put the burger on the plate", 10)]
# (shot, title, what, watch, fact, seconds)
INTRO = [
    ("wide", "this is frank, in his kitchen", "He stands still in the middle of the kitchen.", "the fridge on the left, the plate on the right", "Frank is a frog, so his front legs are weak and his back legs are strong.", 12),
    ("front", "frank, from the front", "He stands still and faces us.", "all of him: glasses, bow tie, tiny hat", "Frogs breathe partly through their skin, and it has to stay moist to work.", 10),
    ("orbit", "all the way around frank", "He stands still while the camera goes around him once.", "his back", "With eyes on top of the head, a frog can see almost all the way around itself without turning.", 15),
    ("side", "frank, from the side", "He stands still, seen from his left.", "how his head goes straight into his body", "Frogs have only one neck bone, so they can barely turn their head.", 10),
    ("glasses", "his glasses", "Close up of his round glasses.", "his eyes through the lenses", "Frogs pull their eyes down into their head to help push food down their throat.", 9),
    ("eyes", "his eyes", "Very close on one eye.", "the eyelid when he blinks", "Frogs are very good at noticing things that move and barely notice things that don't.", 9),
    ("tie", "his bow tie", "Close up of the red bow tie, right under his chin.", "the knot in the middle", "A frog breathes by pumping the floor of its mouth, right where the bow tie sits.", 8),
    ("hat", "his tiny hat", "Close up of the chef hat, from behind.", "how small it is next to one eye", "Frogs don't have outer ears. Their eardrum is a flat round patch behind the eye.", 8),
    ("hands", "his hands and fingers", "Close up of one front hand.", "the round pads on his fingertips", "Frogs have four fingers on each hand and no real thumb, which makes holding a knife hard.", 10),
    ("legs", "his back legs and feet", "Close up of one folded back leg and its foot.", "how much leg is folded up", "Some small frogs can jump more than 20 times their own body length.", 10),
    ("belly", "his belly", "Low and close on his pale belly.", "how close it is to the floor", "Frogs don't drink with their mouth. They soak up water through a patch of skin on the belly.", 9)]
tries = lambda r: max(1, r["attempt"])
cap = lambda s: s[:1].upper() + s[1:]


OPEN = dict(fridge_door="the fridge", jar_lid="the pickle jar", knob="the stove")


KNIFE = {}
REAL_CUTS = lambda run: "chop" in ((run.get("food") or [{}])[-1] or {})      # B's new cutting, where the blade has to go all the way through. older recordings don't have it


def knife(r):
    """Which food was on the board, did he finish it, and is it the new cutting. The recorder makes his face happy at the end only if he did."""
    if r["id"] not in KNIFE: run = fails.load(r["id"]); KNIFE[r["id"]] = next((k.rsplit("_", 1)[0] for k in run["props"] if k.endswith("_0")), "food"), r["end"] == "time" and run["feel"][-1] == "happy", REAL_CUTS(run)
    return KNIFE[r["id"]]


def find_all(runs):
    """fails.find for every run, but only once per run. Kept in footage/.moments.json."""
    f, rules = FOOT / ".moments.json", (ROOT / "fails.py").stat().st_mtime
    try: d = json.loads(f.read_text()); old = d["found"] if d["rules"] == rules else {}
    except (OSError, ValueError, KeyError): old = {}
    out = {r["id"]: old[k] if (k := f"{r['id']} {r['made']}") in old else fails.find(fails.load(r["id"])) for r in runs}
    f.write_text(json.dumps(dict(rules=rules, found={f"{r['id']} {r['made']}": out[r["id"]] for r in runs}), default=float)); return out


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


def sights(r, a, z, slow=1):
    """What to look for, and when, in seconds of the video."""
    out, n = [], 0; say = dict(flipped="he tips over", out="he goes off the kitchen")
    for e in r["events"]:
        n += e["type"] == "reached"
        if a <= e["t"] <= z and (e["type"] in say or (e["type"] == "reached" and n == 1)): out.append(dict(t=round((e["t"] - a) * slow, 1), see=say.get(e["type"], "he reaches his first target")))
    return out[:4] or [dict(t=0, see="where he heads first")]


def moment(r, key, type_, title, what, why, a=0, z=None, at=None, alts=(), watch=None, extra=False, best=False):
    """The wide first, always. Then alternates of exactly the same seconds: (shot, slow, why it adds something)."""
    z = round(min(z if z is not None else r["seconds"], r["seconds"] - .05), 2); a = round(max(0, a), 2); mid = f"{r['id']}_{key}"; out = []; see = watch or sights(r, a, z)
    for shot, slow, adds in [("wide", 1, ""), *alts]:
        job = dict(id=r["id"], shot=shot, to=z, slow=slow, **{"from": a}); at is not None and job.update(at=at); wide = shot == "wide"
        out.append(dict(file=f"L{r['lesson']:02d}/{mid}_{'slow' if slow > 1 else shot}.mp4", moment=mid, wide=None if wide else f"L{r['lesson']:02d}/{mid}_wide.mp4", group=BY_ID[r["lesson"]]["title"], type=type_,
                        title=title if wide else f"{title}, {'slow motion' if slow > 1 else 'his face' if shot == 'face' else 'from the floor' if shot == 'low' else 'over his shoulder' if shot == 'shoulder' else 'from the worktop' if shot == 'counter' else 'close on the food' if shot in ('board', 'pan') else 'from above'}", what=what if wide else what + " Same seconds as the wide.",
                        why=why if wide else adds, watch=[dict(w, t=round(w["t"] * slow, 1)) for w in see], lesson=r["lesson"], tries=tries(r), angle=shot, angle_why="slowed down 4 times, only as a replay after the wide" if slow > 1 else ANGLE[shot],
                        slow=slow, speed=None, posed=False, fact=None, step=None, extra=extra, best=best, secs=round((z - a) * slow, 1), run=r["id"], job=job))
    return out


FACE, LOW, TOP = ("face", 1, "His reaction."), ("low", 1, "The fall looks big from down here."), ("top", 1, "Shows the path he takes.")


# things he does with one prop. what -> (key, title, what happens, which burger step it belongs to, alternates)
DOES = dict(jar_lid=("jar", "opening the pickle jar", "He sticks his tongue to the lid and pulls it off the jar.", "The start of burger step 3. He can open the jar, but he can't get the pickle out yet.", [("low", 1, "You can see his tongue stick to the lid."), ("shoulder", 1, "What he sees while he does it.")]),
            fridge_door=("fridge", "opening the fridge", "He pulls the fridge door open.", "The start of burger step 1. He can open the fridge, but he can't take the food out yet.", [("shoulder", 1, "You can see the food inside when the door swings open."), ("face", 1, "His face right at the handle.")]),
            knife=("knife", "using the knife", "He pulls the knife down with his tongue and it cuts the food.", "Part of burger step 2 or 3, depending on the food.", [("board", 1, "Right behind the cutting board, so you see the blade, the food and his face.")]),
            knob=("stove", "turning on the stove", "He turns the knob and the burner comes on.", "This is burger step 4.", [("face", 1, "You can see his tongue on the knob, and the fire."), ("counter", 1, "From the worktop, looking down at him.")]))


def does(r):
    """A close up of each thing he opens, wide first, from the try where he passes."""
    out = []
    seen = set()
    for e in r["events"]:
        if e["type"] == "reached" and e.get("what") in DOES and e["what"] not in seen:
            seen.add(e["what"])
            key, title, what, why, alts = DOES[e["what"]]; out += moment(r, f"step_{key}", "win", title, what, why, e["t"] - 2.5, e["t"] + 1.5, None, alts, [dict(t=round(min(e["t"], 2.5), 1), see="the first cut" if e["what"] == "knife" else f"{OPEN[e['what']]} is {'on' if e['what'] == 'knob' else 'open'}")])
            if e["what"] == "knob": out[-len(alts) - 1]["step"] = 4
    for e in out:
        if e["wide"]: e["angle_why"] = e["why"][:1].lower() + e["why"][1:].rstrip(".")
    return out


def cuts(runs):
    """The best real cut of each food, wide first, then his face. Best = highest score of the first five tries where he finishes that food."""
    out = []
    for food in ("tomato", "lettuce", "pickle"):
        ok = [r for r in runs if knife(r)[0] == food and knife(r)[1] and knife(r)[2]][:5]
        if not ok: continue
        r = max(ok, key=lambda r: r["total"]); t = [e["t"] for e in r["events"] if e["type"] == "reached"][-1]
        out += moment(r, f"cut_{food}", "win", f"cutting the {food}", f"He pulls the blade down through the {food} with his tongue.", f"The best cut of the {food} so far.", t - 1.5, t + 2, None, [("board", 1, "Right behind the cutting board, so you can see the blade go through.")], [dict(t=round(min(t, 1.5), 1), see="the blade going through")])
    return out


def fail(r, m, rank=None):
    off = "goes off" in m["facts"]; T = BY_ID[r["lesson"]]["title"]
    title = {"flip": "he tips over", "fall": "off the edge", "slide": "slowly off the edge", "early": "off the edge right after a target" if off else "tips over right after a target", "stuck": "going nowhere", "wrong": "the wrong way", "launch": "the big jump", "saved": "almost off the edge", "miss": "just short"}[m["kind"]]
    if m["kind"] == "flip": title += next((" " + w for w in ("backward", "forward", "sideways") if w in m["facts"]), "")
    why = (f"Number {rank} of the 3 best fails in {T}. " if rank else f"A smaller moment in {T}. ") + ("It was going well right before, so nobody expects it." if m["kind"] == "early" else "The kitchen has a real edge, and staying on it is its own lesson." if off else "Shows what he can't do yet at this point.")
    alts = [TOP] if m["kind"] in ("wrong", "miss", "stuck", "saved") else [] if m["kind"] == "launch" else [LOW, FACE]
    if rank == 1: alts.append(("low", 4, "Shows how it happened."))
    a = m["from"]; return moment(r, f"{m['kind']}_{round(m['t'] * 10)}", "almost" if m["kind"] in ("miss", "saved") else "fail", title, f"He {m['facts']}.", why, a, m["to"], m["t"], alts, [dict(t=round(m["t"] - a, 1), see="the moment it goes wrong" if m["kind"] not in ("launch", "saved") else "the top of the jump" if m["kind"] == "launch" else "how close he is to the edge")], extra=rank is None, best=rank == 1)


def almost(runs, moments):
    """Gets close to a target, then moves away from it again."""
    best = None
    for r in runs:
        s = fails.signals(fails.load(r["id"])); F, d = s["F"], s["dist"]; ends = [*(i for i in range(s["stop"]) if s["new"][i]), s["stop"]]
        for a, z in zip(ends, ends[1:]):
            for i in range(a + F // 2, z - F // 3):
                if fails.REACH < d[i] < fails.REACH + .22 and d[i] == d[max(a, i - F // 2):i + F // 2].min() and d[i:z].max() - d[i] > .12 and s["up"][i] > .4 and (best is None or d[i] < best[1]): best = (r, float(d[i]), i / F)
    if best:
        r, d, t = best; gap = (d - fails.REACH) / fails.BODY; gap = "less than a tenth of a body length" if gap < .1 else f"about {gap:.1f} body lengths"
        return moment(r, f"almost_{round(t * 10)}", "almost", "so close", f"He gets within {gap} of reaching the target, then moves away from it.", "He knows where to go but can't stop there yet.", t - 2.2, t + 1.8, t, [("top", 1, "The gap to the target is easiest to see from above.")], [dict(t=round(min(t, 2.2), 1), see="the gap between him and the target")])


def earlier(L, goal, r):
    """Recordings are only made now and then, so he can have done it in practice before this one. Say so, or it sounds like his first time ever."""
    saved = tape.index(L)
    if not saved: return "He may have done it before this in practice that wasn't saved."
    f = next((m for m in saved if not m["eased"] and (m["good"] if L >= 7 and "good" in m else m["got"] >= goal)), None)
    return f"This isn't his first time ever. In practice he first did it on try {f['try']:,}." if f and f["try"] < r["attempt"] else "None of the saved practice tries before this got it."


def lesson_set(L, runs, moments):
    T, goal = BY_ID[L]["title"], BY_ID[L].get("goal", 1); out, missing = [], []; first = runs[0]; by = {r["id"]: r for r in runs}; done = [r for r in runs if r["tag"] == "passed"]
    out += moment(first, "whole", "progress", "the first try ever" if L == 1 else f"first try at {T}", result(first), "Where this lesson starts. Everything after gets compared to it.", alts=[FACE])
    ranked = sorted(moments, key=lambda m: -m["score"]); top = [m for m in ranked if m["kind"] not in ("saved", "miss", "launch")][:3]
    for n, m in reversed(list(enumerate(top))): out += fail(by[m["run"]], m, n + 1)
    if len(top) < 3: missing.append(f"{3 - len(top)} of the 3 best fails. There are only {len(top)} in the {len(runs)} recordings of this lesson")
    a = almost(runs, moments); out += a or []; a or missing.append("an almost. None in the recordings")
    for r in runs:
        hit = [e["t"] for e in r["events"] if e["type"] == "reached"]; bad = [e["t"] for e in r["events"] if e["type"] in ("flipped", "out", "stuck")]
        if (len(hit) > 0 and knife(r)[1]) if L == 7 else (len(hit) >= goal and not any(b < hit[goal - 1] for b in bad)):
            t = hit[-1] if L == 7 else hit[goal - 1]; z = min([t + 1.5, *(b - .1 for b in bad if b > t)]); a = max(0, hit[0] - 2)
            out += moment(r, "gets_it", "win", "the first recording of him getting it", f"He {'opens the fridge and the pickle jar' if L == 5 else 'turns the stove on' if L == 6 else f'finishes cutting the {knife(r)[0]}' if L == 7 else ('grabs ' if L == 4 else 'reaches ') + str(goal) + (' things' if L == 4 else ' targets') + ' in a row'}{'' if L == 7 else ' without falling'}, which is what this lesson asks for. {earlier(L, goal, r)}", "The first recording where he does what the lesson asks.", a, z, None, [("face", 1, "You can see his tongue on what he's using.")] if L >= 7 else [], [dict(t=round(t - a, 1), see="both are open" if L == 5 else "the burner comes on" if L == 6 else "the last cut" if L == 7 else f"target number {goal}")]); break
    else: missing.append("a recording of him getting it")
    if L == 7: out += cuts(runs)
    if done:
        p = done[-1]; out += does(p); out += moment(p, "whole", "win", f"good at {T}", f"He passes the lesson. {result(p)}", "Shows he learned it. Long and simple, so it's good to talk over.", alts=[("low", 1, "Closer, to see how he moves now.")] + ([TOP] if L in (2, 3) else []))
        e = base(p, f"L{L:02d}/L{L:02d}_before_after", "progress", "before and after", f"Try {tries(first):,}, then try {tries(p):,}, from the same spot.", "The whole lesson in a few seconds."); x = min(5, first["seconds"])
        e.update(parts=[(first, x, 1), (p, 5, 1)], secs=round(x + 5, 1), watch=[dict(t=0, see=f"try {tries(first):,}"), dict(t=round(x, 1), see=f"try {tries(p):,}")]); out.append(e)
    else: missing += ["him doing it well", "before and after"]
    have = {e["moment"] for e in out}                                       # every other run, and every other fail, still gets its wide
    for m in ranked: out += [e for e in fail(by[m["run"]], m) if e["moment"] not in have]
    for r in runs: out += [e for e in moment(r, "whole", "win" if r["tag"] == "passed" else "fail" if r["end"] in ("out", "stuck") else "progress", f"try {tries(r):,}, whole thing", result(r), "One step on the way. Good for picking your own moment.", extra=True) if e["moment"] not in have]
    return out, missing


def base(r, name, type_, title, what, why):
    return dict(file=name + ".mp4", moment=name.split("/")[1], wide=None, group=BY_ID[r["lesson"]]["title"], type=type_, title=title, what=what, why=why, watch=[], lesson=r["lesson"], tries=tries(r), angle="wide", angle_why="the camera is locked in one spot, so he's the only thing that changes", slow=1, speed=None, posed=False, fact=None, step=None, extra=False, secs=0, run=r["id"])


def pick(runs, n): return runs if len(runs) <= n else [runs[round(i * (len(runs) - 1) / (n - 1))] for i in range(n)]


def pace(runs, lo, hi):
    """First try at normal speed, each one faster than the last, then the newest at normal speed. Returns [(run, seconds used, speed)]."""
    full = lambda r: r["seconds"] - .1
    def plan(rs, top):
        n = len(rs) - 1; return [(r, full(r), top ** (i / max(1, n - 1)) if n > 1 else 1) for i, r in enumerate(rs[:-1])] + [(rs[-1], full(rs[-1]), 1)]
    length = lambda p: sum(s / v for _, s, v in p)
    if length(plan(runs, 8)) > hi:                                          # lots of tries: later ones also get shorter, down to a quarter second
        rs = pick(runs, 100); n = len(rs) - 1; room = hi - 3 - full(rs[-1]); speeds = [12 ** (i / (n - 1)) for i in range(n)]
        cut = lambda q: [(r, round(min(full(r), max(.25, 6 * q ** i) * v), 2), v) for i, (r, v) in enumerate(zip(rs, speeds))]
        a, b = .3, 1.0
        for _ in range(30): m = (a + b) / 2; a, b = (m, b) if length(cut(m)) < room else (a, m)
        return cut(a) + [(rs[-1], full(rs[-1]), 1)]
    for n in range(len(runs), 1, -1):
        rs = runs if n == len(runs) else [runs[round(i * (len(runs) - 1) / (n - 1))] for i in range(n)]
        if length(plan(rs, 16)) <= hi: break
    best = plan(rs, 3 if len(rs) > 3 else 1)                                # never slower than this, even when there's little to show
    for k in range(12, 65):
        p = plan(rs, k / 4)
        if lo <= length(p) <= hi: return p if length(best) > hi else best if length(best) >= lo else p
    return best


def lapse(name, runs, title, group, L, lo, hi):
    if len(runs) < 2: return []
    p = pace(runs, lo, hi); a, z = tries(p[0][0]), tries(p[-1][0]); top = max(v for *_, v in p); e = base(p[-1][0], "timelapse/" + name, "time lapse", title, f"{len(p)} tries, from try {a:,} to try {z:,}. " + ("Starts at normal speed, gets faster and faster, and the last try is at normal speed." if top > 1 else "Both at normal speed, because there's nothing in between to speed up yet."), "Shows him getting better without anyone explaining it.")
    end = sum(s / v for _, s, v in p[:-1]); e.update(group=group, lesson=L, parts=p, secs=round(end + p[-1][1], 1), speed=f"1x to {top:.0f}x, last try 1x" if top > 1 else "1x", watch=[dict(t=0, see=f"try {a:,}"), dict(t=round(end, 1), see=f"try {z:,}, normal speed")]); return [e]


def intro(p):
    out = []
    for shot, title, what, see, fact, secs in INTRO:
        out.append(dict(file=f"intro/{len(out) + 1:02d}_{shot}.mp4", moment="intro", wide="intro/01_wide.mp4" if out else None, group="meet frank", type="intro", title=title, what=what, why="For introducing him before the story starts. Posed, not training.", watch=[dict(t=7.0 if shot == "orbit" else 2.0, see=see)], lesson=None, tries=None, angle=shot,
                        angle_why="shows all of him" if shot in ("wide", "front", "side", "orbit") else "shows the one thing it's about", slow=1, speed=None, posed=True, fact=fact, step=None, extra=False, secs=secs, run=None, job=dict(id=p["id"], shot="pose_" + shot, to=secs, slow=1, **{"from": 0})))
    return out


# C filmed these. (file, run, from, title, what you can see)
CHEF = [("1_confident", "L07_0024066048", 0, "sets off confident", "He sets off for the knife with his chin up. This try fails."),
        ("2_freeze_look_never_happened", "L07_0024066048", 8.8, "drops the lettuce and freezes", "The lettuce comes off the board and lands on the floor by his feet. He stops moving."),
        ("3_sad_after_7_fails", "L07_0020404224", 4.4, "sad about the pickle", "He pulls the pickle off the board and it lands on the floor. He sits there looking down, with his mouth turned down. It's his 7th recorded fail in a row."),
        ("4_smug", "L07_0022118400", 1, "one cut and he looks at us", "He makes one cut and turns his head to us with his tongue still out."),
        ("5_checks_hat", "L05_0015286272", .8, "checks his hat", "He ends up flat on his back by the fridge and looks up toward his hat."),
        ("5_checks_bow_tie", "L07_0018358272", .4, "gets up, looks down at his bow tie", "He tips over, gets back up and looks down for a moment before he goes to the knife."),
        ("7_side_eyes_stove", "L06_0016441344", 1.4, "side eyes the stove", "He looks at the stove from the side while he goes for the knob."),
        ("8_loves_pickles", "L07_0017061888", .6, "a tomato in front of him", "The tomato is right in front of him and he keeps reaching past it."),
        ("fail_no_reaction", None, 0, "a fail with no reaction", "The food goes off the board and he just sits there.")]


# A filmed these. (food, run, second of the clip where it's deepest, what it is). measured: the tip of his tongue is under the surface at that moment. the _tip ones are mine: 1.7 s that start .7 s later
GLITCH = [("cheese", "L04_0010414080", 1.5, "the cheese"), ("jar_lid", "L05_0013344768", 1.8, "the lid of the pickle jar"), ("lettuce", "L04_0011311104", 1.5, "the lettuce"), ("patty", "L04_0009363456", 1.7, "the patty")]


def glitch(by):
    out = []
    for key, rid, at, thing in GLITCH:
        for shot in ("wide", "face", "tip"):
            f = f"glitch_tongue/{key}_{shot}.mp4"; slow = 1 if shot == "wide" else 2; w = shot == "wide"
            if rid not in by or not (FOOT / f).exists(): continue
            e = base(by[rid], f[:-4], "progress", f"the tongue glitch, {thing}" + dict(wide="", face=", close", tip=", right at his tongue")[shot], f"The tip of his tongue goes inside {thing} instead of staying on the outside." + ("" if w else " Same moment as the wide, at half speed."), "This was a mistake in how we built his tongue, not something he did on purpose. It was fixed after try 195,772.")
            e.update(group="the tongue glitch", moment="glitch_" + key, wide=None if w else f"glitch_tongue/{key}_wide.mp4", angle=shot, angle_why=ANGLE[shot], slow=slow, extra=True, secs=round((1.7 if shot == "tip" else 2.6) * slow, 1), watch=[dict(t=round((at - .7 * (shot == "tip")) * slow, 1), see=f"his tongue going into {thing}")]); out.append(e)
    for when, rid, title, what, why in (("before", "L07_0025350144", "pulling the knife, old tongue", "He pulls the knife down. The tip of his tongue sinks up to 2.8 cm into the handle.", "The before. Put it next to the same thing with the fixed tongue."),
                                        ("after", "L07_0030474240", "pulling the knife, fixed tongue", "He pulls the knife down. The tip of his tongue stays on the outside of the handle, 0.3 cm in at most.", "The after. Same knife, same food, solid tongue.")):
        for shot in ("wide", "tip"):
            f = f"glitch_tongue/knife_{when}_{shot}.mp4"; w = shot == "wide"
            if rid not in by or not (FOOT / f).exists(): continue
            e = base(by[rid], f[:-4], "progress", title + ("" if w else ", right at his tongue"), what + ("" if w else " Same seconds as the wide, at half speed."), why)
            e.update(group="the tongue glitch", moment="glitch_knife_" + when, wide=None if w else f"glitch_tongue/knife_{when}_wide.mp4", angle=shot, angle_why=ANGLE[shot], slow=1 if w else 2, extra=True, secs=1.9 if w else 3.8, watch=[dict(t=1.0 if w else 2.0, see="the tip of his tongue on the handle")]); out.append(e)
    return out


def chef(by):
    out = []
    for name, rid, a, title, what in CHEF:
        rid = rid or next((r["id"] for r in by.values() if r["attempt"] == 153186), None)
        if rid not in by: continue
        for shot in ("wide", "face"):
            f = f"personality/{name}_{shot}.mp4"
            if not (FOOT / f).exists(): continue
            e = base(by[rid], f[:-4], "progress", title if shot == "wide" else title + ", his face", what if shot == "wide" else what + " Same seconds as the wide.", "A real try. The way he moves around is real, his face and where he looks are acting on top of it.")
            e.update(group="frank the chef", moment=name, wide=None if shot == "wide" else f"personality/{name}_wide.mp4", angle=shot, angle_why=ANGLE[shot], extra=True, secs=round(float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(FOOT / f)], capture_output=True, text=True).stdout or 0), 1)); out.append(e)
    return out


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


def asked(by):
    """Angles Nyla asked for on the page."""
    q = ROOT / "runs" / "film_queue.jsonl"
    for l in q.read_text().splitlines() if q.exists() else []:
        j = json.loads(l); r = by.get(j["id"]); slow = 4 if j.get("slow") else 1
        if not r or (j["shot"] == "wide" and slow == 1): continue
        e = moment(r, "whole", "progress", f"try {tries(r):,}", result(r), "", alts=[(j["shot"], slow, "You asked for this angle.")] if j["shot"] != "wide" else [("wide", slow, "You asked for this angle.")])[-1]
        e.update(file=f"L{r['lesson']:02d}/{r['id']}_{j['shot']}{'_slow' if slow > 1 else ''}.mp4", wide=f"L{r['lesson']:02d}/{r['id']}_whole_wide.mp4", extra=True, title=f"try {tries(r):,}, {j['shot']}{', slow motion' if slow > 1 else ''}"); e.pop("job"); yield e


def tries_lapse(name, title, group, L, key, short=False):
    """The real time lapse (timelapse.py), or nothing if there aren't enough tries yet."""
    p = timelapse.best(key, short)
    if not p: return None
    n = len(p["ids"]); e = dict(file=f"timelapse/{name}_tries.mp4", moment=f"{name}_tries", wide=None, group=group, type="time lapse", title=title, lesson=L, tries=p["last"], angle="wide", angle_why="the camera is locked in one spot, so he's the only thing that changes", slow=1, speed="12x, slows to 6x, normal speed for the turning points", posed=False, fact=None, step=None, extra=False, run=None,
                    what=f"{n} different tries flying by, from try {p['first']:,} to try {p['last']:,}. It slows down for {p['moments']} turning points and plays those at normal speed." + ("" if p["frank"] == "first" else " This is a second frank who learned from zero the same way, not the real one."),
                    why="Shows him getting better without anyone explaining it.", watch=[dict(t=c["from"], see=c["text"]) for c in p["codes"] if c["moment"]], secs=round(len(p["frames"]) / 30, 1), frank=p["frank"], timecodes=p["codes"], had=p["had"], source=p["source"], passed=key != "journey" and timelapse.finished(key, p["frank"] == "second"))
    if short: e.update(file=f"timelapse/{name}_short.mp4", moment=f"{name}_short", title=title + ", short", why="The short one, for the rough cut. The full one has every turning point.", extra=True, short=True)
    e["plan"] = p; return e


def film_tries(e, news=lambda: False):
    """Filmed in pieces, two at a time, then joined. A piece always starts on a new try. Stops between pieces if a new recording came in, and picks up there next time."""
    p, fr = e["plan"], e["plan"]["frames"]; n = montage.WORKERS * 4; cuts = [0]
    for k in range(1, n):
        i = next((i for i in range(len(fr) * k // n, len(fr)) if fr[i][0] != fr[i - 1][0]), len(fr))
        if i > cuts[-1] and i < len(fr): cuts.append(i)
    key = hashlib.sha1((json.dumps([p["ids"], fr]) + montage.LOOK).encode()).hexdigest()[:12]; parts = [dict(job=dict(id="tries", shot="wide", ids=p["ids"], frames=fr[a:b], out=str(montage.CLIPS / f"t{key}_{a}.mp4")), secs=(b - a) / 30) for a, b in zip(cuts, [*cuts[1:], len(fr)])]
    left = [x for x in parts if not Path(x["job"]["out"]).exists()]; timelapse.unpack(p["ids"])
    while left:
        montage.shoot(left[:montage.WORKERS]); left = left[montage.WORKERS:]
        if left and news(): timelapse.tidy(p["ids"]); return False
    timelapse.tidy(p["ids"]); n = "tmp_" + Path(e["file"]).stem; montage.build(n, parts); f = FOOT / e["file"]; f.parent.mkdir(exist_ok=True); shutil.move(montage.OUT / f"{n}.mp4", f); timelapse.write_codes(f.with_suffix(".md"), e["title"], p); return True


def assemble(e, lapse_ids):
    """Cut a film together from the wides we already have. Same picture, just sped up. The second frank's runs get filmed at speed straight away."""
    direct = [dict(job=dict(id=r["id"], shot="wide", to=s, slow=1 / v, width=1920, height=1080, out=str(piece(r, s, v)), **{"from": 0}), secs=s / v) for r, s, v in e["parts"] if r["id"] in lapse_ids]
    montage.shoot(direct)
    def cut(p):
        r, s, v = p; out = piece(r, s, v)
        if out.exists(): return
        tmp = out.with_suffix(".part.mp4"); subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-t", str(s), "-i", str(FOOT / f"L{r['lesson']:02d}" / f"{r['id']}_whole_wide.mp4"), "-vf", f"setpts=PTS/{v:.4f},fps=30", "-c:v", "libx264", "-preset", "veryfast", "-crf", "16", "-pix_fmt", "yuv420p", "-video_track_timescale", "15360", str(tmp)], check=True); tmp.replace(out)
    with ThreadPoolExecutor(3) as x: list(x.map(cut, e["parts"]))
    n = "tmp_" + Path(e["file"]).stem; montage.build(n, [dict(job=dict(out=str(piece(*p)))) for p in e["parts"]]); f = FOOT / e["file"]; f.parent.mkdir(exist_ok=True); shutil.move(montage.OUT / f"{n}.mp4", f)


def piece(r, s, v):
    src = FOOT / f"L{r['lesson']:02d}" / f"{r['id']}_whole_wide.mp4"; k = hashlib.sha1(f"{r['id']} {s:.2f} {v:.4f} {src.stat().st_mtime if src.exists() else montage.LOOK}".encode()).hexdigest()[:16]; return montage.CLIPS / f"s{k}.mp4"


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--write", action="store_true"); ap.add_argument("--refilm", nargs="?", const="", metavar="PART"); a = ap.parse_args()
    runs = fails.index(); FOOT.mkdir(exist_ok=True); montage.CLIPS.mkdir(parents=True, exist_ok=True)
    if not runs: return
    lock = open(FOOT / ".lock", "w"); fcntl.flock(lock, fcntl.LOCK_EX); by = {r["id"]: r for r in runs}; moments = find_all(runs)
    missing, sets, laps = {}, [], []; second = fails.index(lapse=True); lapse_ids = {r["id"] for r in second}
    firsts = lambda x: [(c["first_try"], c["text"]) for c in x.get("timecodes", []) if c["moment"] and c["text"].startswith("first")]
    def same(e, was):                                                       # one per lesson, again when he passes, then never again. the journey grows with each passed lesson
        return was and (FOOT / e["file"]).exists() and was.get("filmed", 0) >= REDO and (firsts(was) == firsts(e) if e["lesson"] is None else was["passed"] or not e["passed"]) and not (a.refilm is not None and a.refilm in e["file"])
    def lap(name, title, group, L, key):
        """(what's on disk, how to plan a newer one). Planning takes a while, so it waits until everything else is filmed."""
        files = [f"timelapse/{name}_{k}.mp4" for k in ("tries", "short")]; old = [dict(known[f]) for f in files if f in known and (FOOT / f).exists()]
        done = sum(r["tag"] == "passed" for r in runs) if L is None else any(r["tag"] == "passed" and r["lesson"] == L for r in runs)
        settled = len(old) == 2 and all(e.get("filmed", 0) >= REDO for e in old) and all(e["passed"] or e.get("done", 6 if L is None else False) == done for e in old) and not (a.refilm is not None and any(a.refilm in f for f in files))
        return old, None if settled or a.write else lambda: [e for e in (tries_lapse(name, title, group, L, key, s) for s in (False, True)) if e and not same(e, known.get(e["file"])) and not e.update(done=done, filmed=time.time())]
    try: known = json.loads(KEEP.read_text())
    except (OSError, ValueError): known = {}
    later = []
    def add(got): laps.extend(got[0]); got[1] and later.append(got[1])      # passed lessons in order, the journey, then the lesson he is still on
    for L in sorted({r["lesson"] for r in runs}):
        rs = [r for r in runs if r["lesson"] == L]; s, missing[L] = lesson_set(L, rs, [m for r in rs for m in moments[r["id"]]]); sets += s
        name = f"L{L:02d}_{BY_ID[L]['key']}"; title = f"{BY_ID[L]['title']}, first try to newest"
        now_on = lap(name, title, BY_ID[L]["title"], L, L)
        if any(r["tag"] == "passed" for r in rs): add(now_on)
    add(lap("journey", "the whole journey so far", "the whole journey", None, "journey"))
    if L not in {r["lesson"] for r in runs if r["tag"] == "passed"}: add(now_on)
    want = laps + intro(next((r for r in reversed(runs) if r["end"] == "time"), runs[0])) + sets + chef(by) + glitch(by)
    for e in want:
        if e["lesson"] in (5, 6, 7) and e["type"] != "time lapse" and e["group"] not in ("frank the chef", "the tongue glitch"):             # no targets in these, just things to open or turn
            did, goal, after = {5: ("He gets one open", "what he has to open", "right after opening something"), 6: ("He turns the stove on", "the stove knob", "right after turning on the stove"), 7: ("He makes a cut", "the knife", "right after making a cut")}[e["lesson"]]
            for k in ("title", "what", "why"): e[k] = e[k] and e[k].replace("He gets to the target, looks happy", did + ", looks happy").replace("right after a target", after).replace("reaching the target", goal).replace("the target", goal)
    keep = worth_it(runs, moments); want = [e for e in want if (FOOT / e["file"]).exists() or e["posed"] or "job" not in e or (e["moment"] in keep or any(k in e["moment"] for k in ("_gets_it", "_step_", "_almost_", "_cut_"))) and (e["wide"] is None or good(e))]
    fresh = set(); seen = sum(1 for _ in open(ROOT / "runs" / "index.jsonl"))
    there = lambda e: (FOOT / e["file"]).exists() and (a.refilm is None or a.refilm not in e["file"] or e["file"] in fresh)
    sig = lambda e: [piece(*p).name for p in e["parts"]]; strip = lambda e: {k: v for k, v in e.items() if k not in ("job", "parts", "sig", "plan", "best")}
    def write():
        now = [known[e["file"]] if "plan" in e and e["file"] not in fresh and e["file"] in known else e for e in want]
        have = {str(p.relative_to(FOOT)) for p in FOOT.rglob("*.mp4") if not p.name.endswith(".part.mp4")}; listed = {e["file"]: strip(e) for e in now if e["file"] in have}
        for e in now:
            if e["file"] in have: known[e["file"]] = dict(strip(e), sig=known.get(e["file"], {}).get("sig"))
        for e in [dict(e, extra=True) for e in known.values() if e["type"] != "time lapse"] + list(asked(by)): e["file"] in have and listed.setdefault(e["file"], strip(e))
        listed = {f: e for f, e in listed.items() if not e.get("wide") or e["wide"] in listed}          # never an alternate without its wide
        for e in listed.values():                                           # fine to keep, nyla just wants them marked
            r = by.get(e["run"]); lap_ = e.get("timecodes"); e["before_tongue_fix"] = r["steps"] <= TONGUE_FIX if r and not e["posed"] else None if not lap_ else True if e["tries"] <= TONGUE_TRY else "partly" if lap_[0]["first_try"] <= TONGUE_TRY else False
        rank = lambda e: (order.index(e["group"]), e["extra"]); rows = sorted(listed.values(), key=rank); tmp = FOOT / "clips.json.tmp"; tmp.write_text(json.dumps(rows, indent=1)); tmp.rename(FOOT / "clips.json")
        if not a.write: KEEP.write_text(json.dumps(known))
        log_links(runs, listed); story(rows, missing, order); print(f"{len(rows)} clips listed, {sum(not e['extra'] for e in rows)} in the story", flush=True)
    order = ["the whole journey", "meet frank", "frank the chef", "the tongue glitch", *(l["title"] for l in LESSONS)]
    if a.write: return write()
    if a.refilm is not None: montage.FORCE = True
    news = lambda: a.refilm is None and sum(1 for _ in open(ROOT / "runs" / "index.jsonl")) > seen       # a new try just came in, so film that first. the watcher starts this again right away
    todo = sorted([e for e in want if "job" in e and not there(e)], key=lambda e: order_of(e, by, runs))
    while todo:                                                             # a few at a time, so the page always has the newest
        now, todo = todo[:4], todo[4:]
        montage.shoot([dict(job=dict(e["job"], width=1920, height=1080, out=str(FOOT / e["file"])), secs=e["secs"]) for e in now]); fresh.update(e["file"] for e in now); write()
        if news(): return
    for e in (e for e in want if "parts" in e):
        if there(e) and (known.get(e["file"], {}).get("sig") == sig(e) or a.refilm is None): continue
        assemble(e, lapse_ids); fresh.add(e["file"]); known[e["file"]] = dict(strip(e), sig=sig(e)); write()
    for plan in later:                                                      # time lapses last. they're the slowest thing to film
        for e in plan():
            if news(): return
            if not film_tries(e, news if e["passed"] or e["lesson"] is None else lambda: False): return      # the lesson he is on has new tries every minute, so that one is filmed in one go
            want[:] = [x for x in want if x["file"] != e["file"]] + [e]; fresh.add(e["file"]); write()
    write()


def worth_it(runs, moments):
    """Which moments are worth filming. Skips tries that look like one we just filmed, and small fails."""
    keep = set()
    for L in {r["lesson"] for r in runs}:
        rs = [r for r in runs if r["lesson"] == L]; last = []
        for r in rs:
            look = result(r), r["steps"] > TONGUE_FIX; big = max([m["score"] for m in moments[r["id"]]], default=0) >= 75
            if r["tag"] or big or look not in last: keep.add(f"{r['id']}_whole"); last = (last + [look])[-5:]
        for m in sorted([m for r in rs for m in moments[r["id"]]], key=lambda m: -m["score"])[:8]: keep.add(f"{m['run']}_{m['kind']}_{round(m['t'] * 10)}")
    return keep


def good(e):
    """The really good moments, the only ones that get another angle: the best fail of a lesson, his close ups, and the try where he passes."""
    if e["extra"]: return False
    return e["best"] or "_step_" in e["moment"] and e["angle"] in ("face", "board") or e["moment"].endswith("_passed_whole") and e["angle"] == "low" or "_gets_it" in e["moment"] or "_cut_" in e["moment"]


def order_of(e, by, runs):
    """Nyla's order: newest tries, best fails, first time he does something new, then the other angles, then everything else."""
    r = by.get(e["run"]); now = runs[-1]["lesson"]; new = r and r["id"] in {x["id"] for x in runs[-12:]}
    stage = 6 if e["posed"] else 0 if new and e["wide"] is None and e["moment"].endswith("_whole") else 5 if e["extra"] else 4 if e["wide"] else 1 if e["type"] == "fail" else 2 if any(k in e["moment"] for k in ("_gets_it", "_step_", "_cut_")) else 3
    return stage, e["lesson"] != now, -(r["steps"] if r else 0)


def story(rows, missing, order):
    out = ["# the story, in order", "", "Everything is real training except the clips marked posed. Tries are counted from his very first one, across all lessons. Files are in footage/. The wide is always the main clip. Only the time lapses are sped up, and only the replays are slowed down.", ""]; n = 0
    for g in order:
        mine = [e for e in rows if e["group"] == g and not e["extra"] and (e["wide"] is None or e["posed"])]
        if not mine: continue
        out += [f"## {g}", ""]
        for e in mine:
            n += 1; t = "posed" if e["posed"] else f"{e['tries']:,} {'try' if e['tries'] == 1 else 'tries'} in"; w = e["watch"][0]
            out += [f"{n}. **{e['title']}** ({e['type']}, {t}, {e['secs']:.0f} s) `{e['file']}`", f"   - what: {e['what']}", f"   - why it's here: {e['why']}", f"   - camera: {e['angle_why']}", "   - watch for: " + ", ".join(f"{w['see']} at {w['t']:.1f} s" for w in e["watch"])] + ([f"   - frog fact: {e['fact']}"] if e["fact"] else []) + [f"   - alternate, same seconds: `{x['file']}`. {x['why']}" for x in rows if x["wide"] == e["file"] and not x["posed"]] + ([f"   - speed: {e['speed']}"] if e["speed"] else []) + (["   - timecodes:"] + [f"     - {l}" for l in timelapse.lines(e["timecodes"])] if e.get("timecodes") else [])
        miss = [m for L, ms in missing.items() if BY_ID[L]["title"] == g for m in ms]
        out += ["", *(["Don't have yet: " + ". ".join(miss) + ".", ""] if miss else [])]
    out += ["## still to come", "", "Each burger step gets its own close up once he can do it for real.", ""] + [f"- step {i}, {s}: lesson {L}, {BY_ID[L]['title']}" for i, s, L in STEPS if not any(e["step"] == i for e in rows)]
    f = ROOT / "video" / "story.md"; f.parent.mkdir(exist_ok=True); f.write_text("\n".join(out) + "\n")


if __name__ == "__main__": main()
