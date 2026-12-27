"""Nyla's time lapse: hundreds of different tries flying by in order, one locked wide camera, the real try number racing up.
Flying (12x, a split second each) > slowing (6x, more of each try) > a real turning point at normal speed, held for a second > back up.

  python timelapse.py --list 4      print the plan for one lesson (or journey) without filming

Turning points come from frank_log.json and from the recordings. The two franks are never mixed.
"""
import argparse, json, math, time, zlib
from pathlib import Path
import fails
from frank import tape
from frank.lessons import BY_ID

ROOT = Path(__file__).resolve().parent
RUNS = ROOT / "runs"
FPS, FLY, NEAR, LEAD, TAIL = 30, 12., 6., 6, 4       # tries it takes to slow down, and to take off again
LIMIT = {"journey": 120}                               # seconds, longest
FEW = 40                                               # with fewer tries than this it isn't a time lapse
NAMES = dict(stuck="ends upside down", flipped="tips over", out="goes off the kitchen", none="stays up but doesn't reach anything", some="gets part of the way", passed="gets enough to pass")


def passed_at(m, goal, spare=0):
    if "good" in m:                                                         # knife skills and later: he passes when the food is done, however many cuts that took
        h = [e["t"] for e in m["events"] if e["type"] == "reached"]; return h[-1] if m["good"] and h else None
    return in_a_row(m, goal, spare)


def in_a_row(m, goal, spare=0):
    """When he got enough in a row to pass, before tipping over or leaving (the same rule as his quizzes). spare = seconds he has to stay up after."""
    hit = [e["t"] for e in m["events"] if e["type"] == "reached"]; bad = next((e["t"] for e in m["events"] if e["type"] in ("flipped", "out", "stuck")), 1e9)
    return hit[goal - 1] if len(hit) >= goal and hit[goal - 1] + spare <= bad else None


def outcome(m, goal):
    got = sum(e["type"] == "reached" for e in m["events"])
    if got >= goal and passed_at(m, goal) is not None: return "passed"
    return m["end"] if m["end"] in ("stuck", "out", "flipped") else "some" if got else "none"


def practice(L, second):
    """Real practice tries, exactly as they happened (frank/tape.py). Leaves out the ones cut short when a lesson starts, and the ones that started close to the goal."""
    ms, keep, goal = [], set(), BY_ID[L].get("goal", 1); helped = any(m["eased"] for m in tape.index(L, second))
    begun = lambda m: L >= 7 and m["in_lesson"] > 300                       # from here on a try can end early for real, because the food is done or he threw it off the board
    ok = lambda m: not m["eased"] and not (not begun(m) and m["end"] == "time" and m["seconds"] < BY_ID[L].get("seconds", 10) - 1 and m["got"] < goal)
    every = [m for m in tape.index(L, second) if not m["eased"] and not (m["end"] == "time" and m["seconds"] < 1 and not (m["hits"] and m["hits"][0] > .2))]; rows = {m["try"]: m for m in tape.pick(L, second=second) if ok(m)}
    # pick() is only a sample, so a "first" has to come from everything that was saved
    for test in (lambda m: m["hits"] and m["hits"][0] > .2, lambda m: m["good"] if L >= 7 and "good" in m else m["got"] >= goal, lambda m: m["end"] == "out", lambda m: m["seconds"] >= 6):
        f = next((m for m in every if test(m)), None)
        if f: rows.setdefault(f["try"], f); keep.add(f["try"])
    for m in (rows[k] for k in sorted(rows)):
        ms.append(dict(**({"good": m["good"], "food": m["food"]} if L >= 7 and "good" in m else {}), keep=m["try"] in keep, helped=helped, id=f"lapse/P{2 if second else 1}_L{L:02d}_{m['try']:07d}", lesson=L, attempt=m["try"], every=m["in_lesson"] <= tape.FIRST, steps=m["steps"], end=m["end"], seconds=m["seconds"], tag="practice", frank="second" if second else "first", source="practice",
                       events=[dict(t=h, type="reached") for h in m["hits"]] + [dict(t=m["seconds"], type=m["end"])]))
    return ms


def finished(L, second):
    f = tape.folder(second) / "turning_points.json" if second else ROOT / "video" / "turning_points.json"
    try: return any(p["lesson"] == L and p.get("kind", p["id"].split("-")[1]) == "passed" for p in json.loads(f.read_text()))
    except (OSError, ValueError, IndexError): return False


def recorded(L, second):
    seen = {}
    for m in fails.index(lapse=second):
        if m["lesson"] == L: seen.setdefault(max(1, m["attempt"]), dict(m, frank="second" if second else "first", source="recording", every=False, attempt=max(1, m["attempt"])))
    return [seen[k] for k in sorted(seen)]


def tries(L):
    """The tries to use, in order, all from one frank. The real one if there's enough of him."""
    ls = sorted({m["lesson"] for m in fails.index()}); some = lambda ms, n: ms if len(ms) <= n else [ms[i] for i in sorted({round(j * (len(ms) - 1) / (n - 1)) for j in range(n)} | {i for i, m in enumerate(ms) if m.get("keep")})]
    if L == "journey":
        real = [m for l in ls if finished(l, False) for m in some(practice(l, False) or recorded(l, False), 250)]
        saved = sum(len(practice(l, False)) >= FEW for l in ls if finished(l, False)); other = [m for l in ls if finished(l, True) for m in some(practice(l, True), 250)]; two = len({m["lesson"] for m in other}) > 1
        # lessons 1 to 4 of the real frank only have a few recordings, so his journey has huge holes until there's more of him
        return real if len(real) >= FEW and (saved >= 2 or not two) else other if two else []
    for ms in (practice(L, False), recorded(L, False), practice(L, True) if finished(L, True) else [], recorded(L, True)):
        if len(ms) >= FEW: return ms
    return []


def back_up(m):
    """Tips over and gets back on his feet: (tips, up again) in seconds."""
    if m["source"] == "practice" or not any(e["type"] == "flipped" for e in m["events"]): return None
    s = fails.signals(fails.load(m["id"])); down = None
    for i, u in enumerate(s["up"][:s["stop"]]):
        if down is None and u < -.2: down = i
        elif down is not None and u > .8: return down / s["F"], i / s["F"]


def turning(ms, L):
    """4 to 8 moments: {i, a, z, text}. a to z is the part played at normal speed, with a second after it."""
    goal = lambda m: BY_ID[m["lesson"]].get("goal", 1); thing = lambda m: {4: "grabs something", 5: "opens something", 6: "turns the stove on", 7: "cuts something"}.get(m["lesson"], "gets to a target"); passes = lambda m: {5: "opens both, the fridge and the pickle jar", 6: "turns the stove on", 7: "finishes cutting the " + m.get("food", "food")}.get(m["lesson"])
    first = lambda i: ("first time" if ms[i]["every"] else "first saved try") + (" this lesson" if ms[i]["every"] and ms[i]["lesson"] > 1 and L != "journey" else " this lesson where" if ms[i]["lesson"] > 1 and L != "journey" else "" if ms[i]["every"] else " where") + (", starting from the normal spot," if ms[i].get("helped") else ""); hit = lambda m: [e["t"] for e in m["events"] if e["type"] == "reached"]; bad = lambda m: next((e["t"] for e in m["events"] if e["type"] in ("flipped", "out", "stuck")), None)
    out = []; cut = lambda m, a, z: (max(0., a), min(z + 1, m["seconds"] - .05))
    def add(rank, i, a, z, text): a, z = cut(ms[i], a, z); z = min(max(z, a + 3.5), a + 9, ms[i]["seconds"] - .05); a = max(0, min(a, z - 3.5)); out.append(dict(rank=rank, i=i, a=a, z=z, text=text))
    lessons = sorted({m["lesson"] for m in ms}); of = {l: [i for i, m in enumerate(ms) if m["lesson"] == l] for l in lessons}
    for l in lessons:
        name = f" in {BY_ID[l]['title']}" if L == "journey" else ""
        p = next((i for i in of[l] if passed_at(ms[i], goal(ms[i])) is not None), None)
        if p is not None: h = hit(ms[p]); add(0, p, h[0] - 1.5 if passed_at(ms[p], goal(ms[p])) - h[0] < 6.5 else passed_at(ms[p], goal(ms[p])) - 6, passed_at(ms[p], goal(ms[p])), f"{first(p)} he {passes(ms[p]) or f'passes{name}, {goal(ms[p])} in a row'}" + (f", then he {'tips over' if ms[p]['end'] != 'out' else 'is off the floor'} {bad(ms[p]) - passed_at(ms[p], goal(ms[p])):.1f} seconds later" if bad(ms[p]) is not None and bad(ms[p]) - passed_at(ms[p], goal(ms[p])) < 2 else ""))
        if L == "journey": continue
        g = next((i for i in of[l] if hit(ms[i]) and hit(ms[i])[0] > .2), None)      # before that the target was already under him when he started
        if g is not None and g != p and l not in (2, 3): add(1, g, hit(ms[g])[0] - 2, hit(ms[g])[0], f"{first(g)} he {thing(ms[g])}")
        up = next(((i, b) for i in of[l] for b in [back_up(ms[i])] if b and b[1] - b[0] < 5), None)
        if up: add(2, up[0], up[1][0] - 1, up[1][1], f"{first(up[0])} he tips over and gets back up")
        kinds = [outcome(ms[i], goal(ms[i])) for i in of[l]]; best = (0, 0, ""); n = 0                # weird phase: the longest run of the same thing
        for j, k in enumerate(kinds):
            n = n + 1 if j and kinds[j - 1] == k else 1
            if k != "passed" and n > best[0]: best = (n, j, k)
        if best[0] >= 5 and best[2] != max(set(kinds), key=kinds.count):
            i = of[l][best[1] - best[0] // 2]; t = bad(ms[i]) or min(4, ms[i]["seconds"]); add(4, i, t - 1.8, t + .5, f"in the middle of {best[0]} in a row where he {NAMES[best[2]]}")
        # after he can do it: the first streak, the worst slide, and the first time he goes off the edge
        if p is not None:
            j0 = of[l].index(p); run = slide = 0; streak = None; worst = (0, 0)
            for j in range(j0, len(kinds)):
                run = run + 1 if kinds[j] == "passed" else 0; slide = 0 if kinds[j] == "passed" else slide + 1
                if run >= 5 and streak is None and passed_at(ms[of[l][j]], goal(ms[p]), 1.5) is not None: streak = j
                if slide > worst[0]: worst = (slide, j)
            if streak is not None and ms[0]["source"] != "practice": h = hit(ms[of[l][streak]]); add(3, of[l][streak], h[0] - 1.5, passed_at(ms[p], goal(ms[p])), "passes 5 tries in a row for the first time")
            if worst[0] >= 3 and ms[0]["source"] != "practice": i = of[l][worst[1] - worst[0] // 2]; t = bad(ms[i]) or min(4, ms[i]["seconds"]); add(3, i, t - 2.5, t + .5, f"gets worse again, {worst[0]} in a row without passing")
        long = next((i for i in of[l] if ms[i]["seconds"] >= 6 and bad(ms[i]) is None or (bad(ms[i]) or 0) >= 6), None)
        if ms[0]["source"] == "practice" and long is not None and l == 1: add(2, long, 3, 6, f"{first(long)} he stays on his feet for 6 seconds")
        off = next((i for i in of[l] if ms[i]["end"] == "out"), None)
        if off is not None: t = next(e["t"] for e in ms[off]["events"] if e["type"] == "out"); add(5, off, t - 2.5, t + .3, f"{first(off)} he goes off the edge" + (". practice stops right there, so you don't see him drop" if ms[off]["source"] == "practice" else ""))
    # the log knows the pass rate. those points belong to the first frank only
    # and the second one has his own log
    try: log = {l.get("lesson", l.get("id")): l["points"] for l in json.loads((ROOT / "video" / ("frank_log.json" if ms[0]["frank"] == "first" else "second_frank_log.json")).read_text())["lessons"]} if ms[0]["source"] == "practice" or ms[0]["frank"] == "first" else {}
    except (OSError, ValueError, KeyError): log = {}
    for l in lessons:
        for q in log.get(l, []):
            if q["kind"] not in ("got worse", "clicked", "first progress") or (L == "journey" and q["kind"] != "clicked") or "may just be luck" in q["text"]: continue
            worse = q["kind"] == "got worse"; near = [i for i in of[l] if abs(ms[i]["steps"] - q["steps"]) < 700_000 and (outcome(ms[i], goal(ms[i])) == "passed") != worse]
            if not near: continue
            i = min(near, key=lambda i: (ms[i]["seconds"] < 2, abs(ms[i]["steps"] - q["steps"]))); m = ms[i]; h = hit(m); t = bad(m) if worse else passed_at(m, goal(m))
            if t is None: continue
            add(3 if q["kind"] == "clicked" else 5, i, t - (2 if worse else 4), t + (.5 if worse else 0), "a try from around this quiz: " * (ms[i]["source"] == "practice") + q["text"].rstrip("."))
    end = next((i for i in range(len(ms) - 1, -1, -1) if outcome(ms[i], goal(ms[i])) == "passed" and ms[i]["end"] == "time" and ms[i]["seconds"] > (4 if ms[i]["lesson"] < 6 else 2)), None)
    if end is not None: a = max(0, hit(ms[end])[0] - 2); last = dict(rank=-1, i=end, a=a, z=min(ms[end]["seconds"] - .05, a + 10), text=("a good try, start to finish" if a == 0 else "a good try") + f". he {passes(ms[end]) or {4: 'grabs', 5: 'opens'}.get(ms[end]['lesson'], 'gets to') + ' ' + str(len(hit(ms[end])))} in {ms[end]['seconds']:.0f} seconds")
    keep = [last] if end is not None else []
    for m in sorted(out, key=lambda m: m["rank"]):
        if len(keep) < 8 and all(abs(m["i"] - k["i"]) >= (3 if L == "journey" else 4) for k in keep) and (end is None or m["i"] < end): keep.append(m)
    return sorted(keep, key=lambda m: m["i"]), (end if end is not None else len(ms) - 1)


def brief(marks, n, ms):
    """The short version for the rough cut: the biggest n moments and the last good try, a few seconds of each."""
    pick = sorted([m for m in marks if m["rank"] >= 0], key=lambda m: m["rank"]); pick = pick[:n] if n < 4 or len(pick) <= n else [pick[0], *[m for m in pick if m["rank"] == pick[0]["rank"]][1:][-(n - 1):]]; out = []
    for m in marks:
        if m["rank"] < 0: z = ms[m["i"]]["seconds"] - .05; out.append(dict(m, a=max(0, z - 5), z=z, text="the last 5 seconds of " * (z > 5) + m["text"].replace(", start to finish", "")))
        elif any(m is x for x in pick): out.append(dict(m, a=max(m["a"], m["z"] - 5)))
    return out


def timeline(ms, L, short=False):
    """Every frame of the video as [which try, second in that try], plus the timecodes."""
    marks, end = turning(ms, L); LEAD, TAIL = (4, 2) if short else (globals()["LEAD"], globals()["TAIL"])
    if short: marks = brief(marks, 4 if L == "journey" else 2, ms)
    ms = ms[:end + 1]; at = {m["i"]: m for m in marks}; order = sorted(at); hold = sum(m["z"] - m["a"] for m in marks)
    def closeness(i):                                                       # 0 = flying, 1 = right next to a moment
        ahead = min((j - i for j in order if j > i), default=99); behind = min((i - j for j in order if j < i), default=99); k = max(0, 1 - (ahead - 1) / LEAD, 1 - (behind - 1) / TAIL); return k * k * (3 - 2 * k)
    near = {i: closeness(i) for i in range(len(ms)) if i not in at}; slow = [i for i, k in near.items() if k > 0]; fly = [i for i, k in near.items() if k == 0]
    longest = (45 if L == "journey" else 31) if short else LIMIT.get(L, 112); quick = .1                                  # a split second: 3 frames, up to 8 when there aren't many tries to show
    shown = lambda k: quick + (.55 - quick) * k; left = lambda: longest - hold - 1.2 * len(marks) - sum(shown(near[i]) for i in slow)
    while not short and quick < .27 and hold + 1.2 * len(marks) + sum(shown(k) for k in near.values()) < 75: quick += 1 / FPS
    budget = left(); room = max(12, int(budget / shown(0)))
    if len(fly) > room: fly = [fly[round(j * (len(fly) - 1) / (room - 1))] for j in range(room)]
    use = sorted([*fly, *slow, *order]); frames, codes, ids = [], [], []; speed = lambda k: math.exp(math.log(FLY) + (math.log(NEAR) - math.log(FLY)) * k); v = speed(near.get(use[0], 1)); group = None
    def flush():
        nonlocal group
        if group:
            a, js = group; got = [outcome(ms[j], BY_ID[ms[j]["lesson"]].get("goal", 1)) for j in js]; k = max(set(got), key=lambda x: (got.count(x), x)); n = got.count(k)
            top = sorted(set(got), key=lambda x: -got.count(x))[:2]; text = f"{NAMES[k]} every time" if n == len(got) and n > 1 else NAMES[k] if len(got) == 1 else f"{len(js)} tries shown, " + ", ".join(f"{NAMES[x]} in {got.count(x)}" for x in top); text = text.replace("doesn't reach anything", {4: "doesn't grab anything", 5: "doesn't open anything", 6: "doesn't turn it on", 7: "doesn't cut anything"}.get(ms[js[0]]["lesson"], "doesn't reach anything")) if len({ms[j]["lesson"] for j in js}) == 1 else text; codes.append(dict(start=a, stop=len(frames), first_try=ms[js[0]]["attempt"], last_try=ms[js[-1]]["attempt"], text=text, moment=False)); group = None
    for i in use:
        m = ms[i]; ids.append(m["id"]); k = len(ids) - 1; dur = m["seconds"] - .05
        if i in at:
            flush(); q = at[i]; start = len(frames); ramp = 21; ramps = lambda r: [math.exp(math.log(v) * (1 - (lambda x: x * x * (3 - 2 * x))((j + 1) / r))) for j in range(r)]
            while ramp and sum(ramps(ramp)) / FPS > q["a"] + .15: ramp -= 1                          # never rush through the part that matters. the try before has already slowed to 2x
            vs = ramps(ramp); t = max(0, q["a"] - sum(vs) / FPS)      # ease down to 1x, arriving right at the part that matters
            for w in vs: t += w / FPS; frames.append([k, round(min(t, dur), 3)])
            while t < q["z"]: t += 1 / FPS; frames.append([k, round(min(t, dur), 3)])
            b = next((e["t"] for e in m["events"] if e["type"] in ("flipped", "out")), 1e9)
            if m["source"] == "practice" and b < q["z"] + .2 or dur - q["z"] < .1: frames += [[k, round(dur, 3)]] * FPS            # practice stops the instant he falls, so the second after is the last frame, held
            codes.append(dict(start=start, stop=len(frames), first_try=m["attempt"], last_try=m["attempt"], text=q["text"], moment=True)); v = 1.
        else:
            c = near[i]; n = max(3, round(shown(c) * FPS)); goal_v = 2. if i + 1 in at else speed(c); vs = [math.exp(math.log(v) + (math.log(goal_v) - math.log(v)) * ((j + 1) / n)) for j in range(n)]; span = sum(vs) / FPS
            if span > dur: vs = [w * dur / span for w in vs]; span = dur            # shorter than a split second at this speed: show all of it
            e = [e["t"] for e in m["events"] if e["type"] in ("flipped", "out", "reached")]; stop = min(dur, max(span, (e[0] if e else span) + .5)); t = max(0, stop - span)     # the split second where something happens
            group = group or (len(frames), []); group[1].append(i)
            for w in vs: t += w / FPS; frames.append([k, round(min(t, dur), 3)])
            v = goal_v
    flush(); sec = lambda f: round(f / FPS, 1)
    names = lambda k: ", ".join(BY_ID[l]["title"] for l in sorted({m["lesson"] for m in ms if m["source"] == k})); mixed = None
    if names("recording") and names("practice"): mixed = f"for {names('recording')}: recordings made between practice, not every try. For {names('practice')}: real practice tries, which stop the instant he falls"
    return dict(mixed=mixed, ids=ids, frames=frames, codes=[dict({"from": sec(c.pop("start")), "to": sec(c.pop("stop"))}, **c) for c in codes], frank=ms[0]["frank"], source=ms[0]["source"], first=ms[0]["attempt"], last=ms[-1]["attempt"], had=len(ms), moments=len(marks))


clock = lambda s: f"{int(s // 60)}:{int(s % 60):02d}"


def lines(codes):
    n = lambda c: f"try {c['first_try']:,}" if c["first_try"] == c["last_try"] else f"tries {c['first_try']:,} to {c['last_try']:,}"
    return [f"{clock(c['from'])}, {n(c)}, normal speed: {c['text']}" if c["moment"] else f"{clock(c['from'])} to {clock(c['to'])}, {n(c)}: {c['text']}" for c in codes]


def write_codes(f, title, p):
    who = "the real frank" if p["frank"] == "first" else "a second frank, trained from zero the same way. never mixed with the real one"
    what = "real practice tries, as they happened" if p["source"] == "practice" else "recordings made between practice, not every try"
    if p.get("mixed"): what = p["mixed"]
    elif p["source"] == "practice": what += ". Every one of the first 500, then an even sample. Practice stops the instant he falls, so the pause after a fall is the last frame held for a second"
    f.write_text("\n".join([f"# {title}", "", f"Who: {who}. What: {what}. {len(p['ids'])} different tries.", "", *(f"- {l}" for l in lines(p["codes"]))]) + "\n")


def best(L, short=False):
    for go in range(6):
        try: s = tries(L); return timeline(s, L, short) if s else None
        except (ValueError, EOFError):                                      # same thing, caught a file halfway
            if go == 5: raise
            time.sleep(3)


def _open(i):
    f = RUNS / f"{i}.json"
    if f.exists(): return
    m = i.split("/")[1].split("_"); f.parent.mkdir(exist_ok=True); t = f.with_suffix(".tmp")
    for go in range(6):                                                     # the second frank's files get copied over themselves every minute, so a read can land halfway
        try: run = tape.expand(int(m[1][1:]), int(m[2]), second=m[0] == "P2"); break
        except (OSError, ValueError, KeyError, zlib.error):
            if go == 5: raise
            time.sleep(3)
    t.write_text(json.dumps(run, separators=(",", ":"))); t.replace(f)


def unpack(ids):
    """Practice tries are packed small. Turn the ones we need into run files the stage can play, and tidy up after."""
    from concurrent.futures import ProcessPoolExecutor
    with ProcessPoolExecutor(3) as x: list(x.map(_open, [i for i in ids if i.startswith("lapse/")], chunksize=20))


def tidy(ids):
    for i in ids: i.startswith("lapse/") and (RUNS / f"{i}.json").unlink(missing_ok=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--list", required=True); ap.add_argument("--short", action="store_true"); a = ap.parse_args(); L = a.list if a.list == "journey" else int(a.list); p = best(L, a.short)
    if not p: print("not enough tries yet")
    else: print(f"{len(p['frames']) / FPS:.0f} s, {len(p['ids'])} tries, {p['frank']} frank, {p['source']}, {p['moments']} moments"); print("\n".join(lines(p["codes"])))
