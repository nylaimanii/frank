"""The edit. Builds everything in video/ from the saved runs, by itself. film.mjs runs this after every passed lesson.

  python montage.py                    rebuild all of it (clips that haven't changed aren't filmed again)
  python montage.py --only fails       just one: a lesson key like walk, or fails, broll, shorts, final, rough
  python montage.py --list             print the edit without filming anything

No words, no music. Everything is real time except the time lapses and the slow motion replays, and the shotlist marks both.
The clips come from footage/clips.json (catalog.py), so every moment opens on its wide.
"""
import argparse, fcntl, hashlib, json, os, subprocess, sys
from pathlib import Path
import fails
from frank.lessons import BY_ID

ROOT = Path(__file__).resolve().parent
OUT, CLIPS = ROOT / "video", ROOT / "video" / ".clips"
WORKERS = 3
FORCE = False       # film even if the file is there
LOOK = hashlib.sha1(b"".join((ROOT / "web" / f).read_bytes() for f in ("camera.js", "stage.js", "frank.js", "acting.js", "kitchen.js", "film.html", "style.css"))).hexdigest()
SAY = dict(lock="still camera", spot="same frame every time", push="slow push in", crash="still, then a fast zoom", whip="whips over to him", follow="follows him", face="close on his face",
           low="floor level", wide="whole kitchen", top="from above", orbit="slow arc", pov="what he sees", shoulder="over his shoulder", counter="from the worktop", board="from behind the cutting board", pan="from behind the stove", tip="right at his tongue", plate="from behind the plate", fridge="from inside the fridge")


def clip(run, shot, a, z, facts, at=None, slow=1, tall=False, zoom=1):
    a, z = round(max(0, a), 2), round(min(z, run["seconds"] - .05), 2)
    j = dict(id=run["id"], shot=shot, to=z, slow=slow, zoom=zoom, width=1080 if tall else 1920, height=1920 if tall else 1080, **{"from": a})
    if at is not None: j["at"] = at
    name = lambda look: CLIPS / f"{hashlib.sha1((json.dumps(j, sort_keys=True) + look + str(run['made'])).encode()).hexdigest()[:16]}.mp4"
    out, old = name(""), name(LOOK)                                         # frank looking a bit different isn't a reason to film it again
    if old.exists() and not out.exists(): os.link(old, out)
    return dict(job=dict(j, out=str(out)), secs=(z - a) * slow, facts=facts, tries=max(1, run["attempt"]), run=run["id"])


def used(e):             # a clip the catalog already filmed
    cam = SAY.get(e["angle"], e["angle_why"]) + (", 4x slow motion" if e["slow"] > 1 else f", sped up {e['speed']}" if (e["speed"] or "1x") != "1x" else "") + (", posed" if e["posed"] else "")
    return dict(job=dict(out=str(ROOT / "footage" / e["file"])), secs=e["secs"], facts=e["what"], tries=e["tries"], cam=cam, whole=e["moment"].endswith("_whole") and e["angle"] == "wide")


def describe(r):
    import catalog; return catalog.result(r)                                # the same words as in clips.json


def angles(run, shots, a=0, z=None, each=5.5):
    """One run, uncut, from several angles. Time never skips."""
    z = z or run["seconds"]; n = max(1, round((z - a) / each)); w = (z - a) / n
    return [clip(run, shots[i % len(shots)], a + i * w, a + (i + 1) * w, describe(run) if i == 0 else "same run, no time skipped") for i in range(n)]


def clean(run):          # up to where the run is switched off
    return next((e["t"] for e in run["events"] if e["type"] == "time"), run["seconds"])


def both(clips, e, n=0):
    """The wide first. Then one alternate of the same seconds, never more, so it doesn't drag."""
    alts = [x for x in clips if x["wide"] == e["file"] and x["slow"] == 1]; return [used(e)] + ([used(alts[n % len(alts)])] if alts else [])


def lesson_cut(clips, L):
    """Can't do it, gets weird, almost, does it, then all of it sped up."""
    mine = [e for e in clips if e["lesson"] == L and not e["extra"]]; main = [e for e in mine if e["wide"] is None]; out = []; n = 0
    for e in main:
        if e["type"] in ("fail", "almost"): out += both(mine, e, n); n += 1
        elif e["type"] == "progress" and "before_after" not in e["file"] or "_gets_it_" in e["file"]: out.append(used(e))
    return out + [used(e) for e in main if e["type"] == "time lapse"] + [c for e in main if e["type"] == "win" and "_gets_it_" not in e["file"] for c in (both(mine, e, 0) if "_step_" in e["file"] or "_cut_" in e["file"] else [used(e)])]


def words(L):
    """About how many words there are to say about a lesson, from frank's log: what went wrong, what we changed, 3 facts."""
    try: l = next(l for l in json.loads((ROOT / "runs" / "frank_log.json").read_text())["lessons"] if l["id"] == L)
    except (OSError, ValueError, StopIteration): return 0
    say = [p["text"] for p in l["points"] if any(k in p["kind"] for k in ("worse", "stuck", "passed"))][:4] + [(c.get("short") or c).get(k) for c in l.get("changes", []) for k in ("wrong", "did", "before", "after", "worked")] + (l.get("facts") or [])[:3]
    return sum(len(str(x or "").split()) for x in say)


calm = lambda c: c.get("whole") and c["secs"] >= 6                          # a whole try from the wide, nothing cut: good to talk over


def chapter(clips, L, runs):
    """One lesson of the rough cut: his first try, the fails, whole tries to talk over, the first time we caught him getting it, the time lapse, him doing it well."""
    mine = [e for e in clips if e["lesson"] == L]; main = [e for e in mine if not e["extra"] and e["wide"] is None and e["group"] == BY_ID[L]["title"]]; first = [used(e) for e in main if e["type"] == "progress" and e["moment"].endswith("_whole")][:1]
    bad = [e for e in main if e["type"] in ("fail", "almost")]; middle = [both([x for x in mine if not x["extra"]], e, n) for n, e in enumerate(bad)]; got = [e for e in main if "_gets_it_" in e["file"]]; wins = [e for e in main if e["type"] == "win" and e not in got]
    lapse = [used(next((x for x in clips if x.get("short") and x["file"] == e["file"].replace("_tries.", "_short.")), e)) for e in main if e["type"] == "time lapse"]
    end = [c for e in wins for c in (both(mine, e) if "_step_" in e["file"] or "_cut_" in e["file"] else [used(e)] + [used(x) for x in mine if x["wide"] == e["file"] and x["angle"] == "low"])]
    if not any(r["tag"] == "passed" and r["lesson"] == L for r in runs):     # still on it: end on the newest try where he does it
        new = [e for e in mine if e["moment"].endswith("_whole") and e["wide"] is None and e["what"].endswith("That's enough, so the try ends.")]; 
        if new:
            e = max(new, key=lambda e: e["tries"]); x = next(x for x in runs if x["id"] == e["run"]); t = [v["t"] for v in x["events"] if v["type"] == "reached"][-1]
            end += [used(e), clip(x, "board" if L == 7 else "face", t - 2, t + 1.5, "The last cut of that same try, close." if L == 7 else "The same try, close.")]
    glitch = [used(e) for e in clips if e["group"] == "the tongue glitch" and "/knife_" in e["file"]] if L == 7 else []
    # whole tries he hasn't been seen in yet, spread over the lesson, until there's room for about half of what there is to say
    seen = {c["job"]["out"] for c in first + end}; have = sum(c["secs"] for c in first + end if calm(c)); need = min(100, words(L) / 2.5 * .5); top = first[0]["tries"] if first else 0; stop = next((e["tries"] for e in reversed(wins) if e["moment"].endswith("_passed_whole")), 1e9)
    spare = sorted([e for e in mine if e["extra"] and e["wide"] is None and e["moment"].endswith("_whole") and e["secs"] >= 8 and top < e["tries"] < stop and str(ROOT / "footage" / e["file"]) not in seen], key=lambda e: e["tries"]); room = []
    for n in range(1, len(spare) + 1):
        if have + sum(e["secs"] for e in room) >= need: break
        room = [spare[round((i + .5) * len(spare) / n - .5)] for i in range(n)]
    middle = sorted(middle + [[used(e)] for e in room], key=lambda cs: cs[0]["tries"])       # the try number only climbs
    return first + [c for cs in middle for c in cs] + [c for e in got for c in both(mine, e)] + lapse + glitch + end


def voice(parts):
    """Where she can talk. Every stretch of whole, uncut tries, with how long it is and about how many words fit (150 a minute)."""
    out = ["# where to talk", "", "For rough_cut.mp4. A calm stretch is one or more whole tries from the wide, where nothing jumps around. You can talk over the rest too, these are just the easy spots. Words are counted at a normal speed, 150 a minute.", ""]; t = 0
    for name, clips in parts:
        a = t; out += [f"## {name}", ""]; run = None; rows = []
        for c in clips + [None]:
            if c and (calm(c) or c.get("cam", "").endswith("posed")): run = run or [t, 0, []]; run[1] += c["secs"]; run[2].append(c)
            elif run: rows.append(run); run = None
            if c: t += c["secs"]
        out += [f"{tc(a)} to {tc(t)}.", ""] + [f"- {tc(r[0])}, {r[1]:.0f} s, about {r[1] * 2.5:.0f} words. " + ("Frank standing still, posed." if r[2][0]["tries"] is None else " Then ".join(f"Try {c['tries']:,}: {c['facts']}" for c in r[2])) for r in rows] + ([] if rows else ["No calm stretch here."]) + [""]
    return "\n".join(out)


def fail_reel(clips, moments):
    """Small to huge, best one last, and only that one gets a slow motion replay."""
    top = sorted([m for m in moments if m["score"] >= 60], key=lambda m: m["score"])[-20:]; by = {e["moment"]: e for e in clips if e["wide"] is None}; out = []
    for n, m in enumerate(top):
        e = by.get(f"{m['run']}_{m['kind']}_{round(m['t'] * 10)}")
        if e: out += both(clips, e, n) + ([used(x) for x in clips if x["wide"] == e["file"] and x["slow"] > 1] if m is top[-1] else [])
    return out


def final(runs):
    done = [r for r in runs if r["lesson"] in (11, 12) and r["tag"] == "passed"]
    return angles(done[-1], ["wide", "shoulder", "wide", "counter", "face", "wide", "orbit"], each=8) if done else []


def broll(runs):
    out = {}
    for r in runs:
        if r["tag"] != "passed": continue
        for s in ("wide", "low", "orbit"): out[f"L{r['lesson']:02d}_{r['tag']}_{s}"] = [clip(r, s, 0, clean(r), describe(r))]
    return out


def build(name, clips):
    OUT.mkdir(exist_ok=True); f = OUT / f"{name}.mp4"; f.parent.mkdir(parents=True, exist_ok=True); lst = CLIPS / (name.replace("/", "_") + ".txt")
    lst.write_text("".join(f"file '{c['job']['out']}'\n" for c in clips)); tmp = f.with_suffix(".part.mp4")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", "-movflags", "+faststart", str(tmp)], check=True); tmp.replace(f)


def shoot(clips):
    todo = list({c["job"]["out"]: c for c in clips if FORCE or not Path(c["job"]["out"]).exists()}.values()); todo.sort(key=lambda c: -c["secs"])
    if not todo: return
    print(f"filming {len(todo)} clips, {sum(c['secs'] for c in todo):.0f} s", flush=True); piles = [[] for _ in range(min(WORKERS, len(todo)))]
    for c in todo: min(piles, key=lambda p: sum(x["secs"] for x in p)).append(c)
    ps = []
    for i, p in enumerate(piles):
        f = CLIPS / f"jobs{os.getpid()}_{i}.json"; f.write_text(json.dumps([c["job"] for c in p])); ps.append(subprocess.Popen(["node", "film.mjs", "--jobs", str(f)], cwd=ROOT, stdout=subprocess.DEVNULL))
    if any([p.wait() for p in ps]): sys.exit("some clips didn't film, so nothing was put together. run it again to pick up where it stopped")


def tell_nyla(name, lesson):
    """Once per passed lesson, never for a plain rebuild. notify.py picks the words and remembers what it already said."""
    from frank.notify import say
    say("video", what="the whole burger video" if name == "final_burger" else f"the cut through lesson {lesson}")


tc = lambda s: f"{int(s // 60):02d}:{s % 60:04.1f}"


def table(name, clips):
    t, rows = 0, [f"## {name}.mp4, {tc(sum(c['secs'] for c in clips))}", "", "| time | tries in | what happens | camera |", "|---|---|---|---|"]
    for c in clips:
        cam = c.get("cam") or SAY[c["job"]["shot"]]
        rows.append(f"| {tc(t)} | {'posed' if c['tries'] is None else format(c['tries'], ',')} | {c['facts']} | {cam} |"); t += c["secs"]
    return "\n".join(rows) + "\n"


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--only"); ap.add_argument("--list", action="store_true"); ap.add_argument("--tell", action="store_true", help="text nyla when it's done. the watcher does this"); a = ap.parse_args()
    runs = fails.index(); by = {r["id"]: r for r in runs}; moments = [m for r in runs for m in fails.find(fails.load(r["id"]))]
    if not runs: sys.exit("no runs yet")
    passed = [r["lesson"] for r in runs if r["tag"] == "passed"]
    clips = [e for e in json.loads((ROOT / "footage" / "clips.json").read_text()) if (ROOT / "footage" / e["file"]).exists()]; get = lambda f: [used(e) for e in clips if f(e)]
    cuts = {}; first = runs[0]; opening = [e for e in clips if e["moment"] == first["id"] + "_whole" and e["wide"] is None]
    for L in sorted({r["lesson"] for r in runs if r["tag"] == "passed"}): cuts[f"{L:02d}_{BY_ID[L]['key']}"] = lesson_cut(clips, L)
    cuts["fails"] = fail_reel(clips, moments); fb = final(runs)
    if fb: cuts["final_burger"] = fb
    # the story: his first try, meet him, every lesson in order, and the lesson he's on now. the whole journey and the burger come last, once there's a burger
    parts = [("his first try ever", [used(e) for e in opening]), ("meet frank", get(lambda e: e["posed"]))]
    for L in sorted({r["lesson"] for r in runs}):
        c = chapter(clips, L, runs); parts.append((BY_ID[L]["title"], c[1:] if L == 1 else c))
    if fb: parts += [("the whole journey", get(lambda e: e["group"] == "the whole journey" and not e["extra"])), ("the burger", [used(e) for e in opening] + fb)]
    cuts["rough_cut"] = story = [c for _, cs in parts for c in cs]
    for k, c in broll(runs).items(): cuts[f"broll/{k}"] = c
    for i, m in enumerate(sorted(moments, key=lambda m: -m["score"])[:10]):
        r = by[m["run"]]; cuts[f"shorts/{i + 1:02d}_{m['run']}_{round(m['t'] * 10)}"] = [clip(r, "follow" if "goes off" in m["facts"] else "push" if m["from"] == 0 and m["t"] < 1.2 else "lock", m["from"], m["to"], m["facts"], at=m["t"], tall=True)]
    if a.only: cuts = {k: c for k, c in cuts.items() if a.only in k}
    if not cuts: sys.exit("nothing called " + a.only)
    doc = ["# shotlist", "", "Everything is real training, in real time unless it says slow motion or sped up. The clips marked posed are him standing still for the intro. Tries are counted from the very first one, across all lessons.", ""]
    if not fb: doc += [f"Not finished: he hasn't made the whole burger yet, so there's no final_burger.mp4, and rough_cut.mp4 is only as long as what he's done so far ({tc(sum(c['secs'] for c in story))}).", ""]
    doc += [table(k, c) for k, c in cuts.items()]
    if a.list: print("\n".join(doc)); return
    CLIPS.mkdir(parents=True, exist_ok=True); lock = open(CLIPS / "lock", "w"); fcntl.flock(lock, fcntl.LOCK_EX)
    shoot([c for cs in cuts.values() for c in cs])
    for k, c in cuts.items(): build(k, c)
    if not a.only: (OUT / "shotlist.md").write_text("\n".join(doc)); (OUT / "voiceover.md").write_text(voice(parts))
    if a.tell and not a.only and passed: tell_nyla("final_burger" if fb else "rough_cut", max(passed))
    print("built", ", ".join(cuts), flush=True)


if __name__ == "__main__": main()
