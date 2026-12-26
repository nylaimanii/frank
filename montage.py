"""The edit. Builds everything in video/ from the saved runs, by itself. film.mjs runs this after every passed lesson.

  python montage.py                    rebuild all of it (clips that haven't changed aren't filmed again)
  python montage.py --only fails       just one: a lesson key like walk, or fails, broll, shorts, final, rough
  python montage.py --list             print the edit without filming anything

No words, no music, no speeding up. Slow motion is the only thing that isn't real time, and the shotlist marks it.
"""
import argparse, fcntl, hashlib, json, subprocess, sys
from pathlib import Path
import fails
from frank.lessons import BY_ID

ROOT = Path(__file__).resolve().parent
OUT, CLIPS = ROOT / "video", ROOT / "video" / ".clips"
WORKERS = 3
LOOK = hashlib.sha1(b"".join((ROOT / "web" / f).read_bytes() for f in ("camera.js", "stage.js", "frank.js", "kitchen.js", "film.html", "style.css"))).hexdigest()
SAY = dict(lock="still camera", spot="same frame every time", push="slow push in", crash="still, then a fast zoom", whip="whips over to him", follow="follows him", face="close on his face",
           low="floor level", wide="whole kitchen", top="from above", orbit="slow arc", pov="what he sees", shoulder="over his shoulder", counter="from the worktop", plate="from behind the plate", fridge="from inside the fridge")


def clip(run, shot, a, z, facts, at=None, slow=1, tall=False, zoom=1):
    a, z = round(max(0, a), 2), round(min(z, run["seconds"] - .05), 2)
    j = dict(id=run["id"], shot=shot, to=z, slow=slow, zoom=zoom, width=1080 if tall else 1920, height=1920 if tall else 1080, **{"from": a})
    if at is not None: j["at"] = at
    key = hashlib.sha1((json.dumps(j, sort_keys=True) + LOOK + str(run["made"])).encode()).hexdigest()[:16]
    return dict(job=dict(j, out=str(CLIPS / f"{key}.mp4")), secs=(z - a) * slow, facts=facts, tries=max(1, run["attempt"]), run=run["id"])


def show(run, m, n=0, tall=False):
    """The real time view of a fail. Off the edge: ride along. Anything else: still, push or crash, so they don't all look alike."""
    shot = "follow" if "goes off" in m["facts"] else "push" if m["from"] == 0 and m["t"] < 1.2 else ("lock", "crash", "lock")[n % 3]
    return clip(run, shot, m["from"], m["to"], m["facts"], at=m["t"], tall=tall)


def face(run, m): return clip(run, "face", m["t"] - .5, min(m["to"], m["t"] + 2.4) if "goes off" not in m["facts"] else m["t"] + .6, "same moment again, close up", at=m["t"])
def slowmo(run, m): return clip(run, "low", m["t"] - .5, m["t"] + .8, "same moment again, slow motion", at=m["t"], slow=4)


def describe(r):
    e = [e["type"] for e in r["events"]]; got = e.count("reached")
    end = dict(time="still going when time runs out", out="ends off the kitchen", stuck="ends upside down").get(r["end"], r["end"])
    return f"reaches {got} target{'s' * (got != 1)}, {end}"


def angles(run, shots, a=0, z=None, each=5.5):
    """One run, uncut, from several angles. Time never skips."""
    z = z or run["seconds"]; n = max(1, round((z - a) / each)); w = (z - a) / n
    return [clip(run, shots[i % len(shots)], a + i * w, a + (i + 1) * w, describe(run) if i == 0 else "same run, no time skipped") for i in range(n)]


def clean(run):          # up to where the run is switched off
    return next((e["t"] for e in run["events"] if e["type"] == "time"), run["seconds"])


def lesson_cut(runs, moments):
    """First try to pass, in order. A matched frame for each stage, and the best fails whole."""
    out = []; best = {id(m) for m in sorted(moments, key=lambda m: -m["score"])[:max(3, len(runs) // 4)]}
    step = max(1, len(runs) // 24)
    for i, r in enumerate(runs):
        if r["tag"] == "passed": continue
        mine = sorted((m for m in moments if m["run"] == r["id"] and id(m) in best), key=lambda m: m["t"])
        if i % step == 0 or mine:
            if not mine or mine[0]["from"] > 2.2: out.append(clip(r, "spot", 0, 2.2, describe(r)))
        for n, m in enumerate(mine):
            out.append(show(r, m, i + n))
            if m["score"] >= 80 and "goes off" not in m["facts"]: out.append(face(r, m))
    for r in runs:
        if r["tag"] == "passed": out += [clip(r, "spot", 0, 2.2, describe(r)), clip(r, "follow", 2.2, clean(r), "same run, no time skipped. this is the pass")]
    return out


def fail_reel(by, moments):
    top = sorted([m for m in moments if m["score"] >= 60], key=lambda m: -m["score"])[:20][::-1]; out = []     # small to huge, best one last
    for n, m in enumerate(top):
        r = by[m["run"]]; out.append(show(r, m, n))
        if n >= len(top) - 3: out.append(slowmo(r, m))
        elif n % 2: out.append(face(r, m))
    return out


def final(runs):
    done = [r for r in runs if r["lesson"] in (11, 12) and r["tag"] == "passed"]
    return angles(done[-1], ["wide", "shoulder", "low", "counter", "face", "orbit", "plate"], each=8) if done else []


def broll(runs):
    out = {}
    for r in runs:
        if r["tag"] not in ("passed", "day_one"): continue
        for s in ("wide", "low", "orbit", "top"): out[f"L{r['lesson']:02d}_{r['tag']}_{s}"] = [clip(r, s, 0, clean(r), describe(r))]
    return out


def build(name, clips):
    OUT.mkdir(exist_ok=True); f = OUT / f"{name}.mp4"; f.parent.mkdir(parents=True, exist_ok=True); lst = CLIPS / (name.replace("/", "_") + ".txt")
    lst.write_text("".join(f"file '{c['job']['out']}'\n" for c in clips)); tmp = f.with_suffix(".part.mp4")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", "-movflags", "+faststart", str(tmp)], check=True); tmp.replace(f)


def shoot(clips):
    todo = list({c["job"]["out"]: c for c in clips if not Path(c["job"]["out"]).exists()}.values()); todo.sort(key=lambda c: -c["secs"])
    if not todo: return
    print(f"filming {len(todo)} clips, {sum(c['secs'] for c in todo):.0f} s", flush=True); piles = [[] for _ in range(min(WORKERS, len(todo)))]
    for c in todo: min(piles, key=lambda p: sum(x["secs"] for x in p)).append(c)
    ps = []
    for i, p in enumerate(piles):
        f = CLIPS / f"jobs{i}.json"; f.write_text(json.dumps([c["job"] for c in p])); ps.append(subprocess.Popen(["node", "film.mjs", "--jobs", str(f)], cwd=ROOT, stdout=subprocess.DEVNULL))
    if any([p.wait() for p in ps]): sys.exit("some clips didn't film, so nothing was put together. run it again to pick up where it stopped")


tc = lambda s: f"{int(s // 60):02d}:{s % 60:04.1f}"


def table(name, clips):
    t, rows = 0, [f"## {name}.mp4, {tc(sum(c['secs'] for c in clips))}", "", "| time | tries in | what happens | camera |", "|---|---|---|---|"]
    for c in clips:
        j = c["job"]; cam = SAY[j["shot"]] + (f", {j['slow']}x slow motion" if j["slow"] > 1 else "")
        rows.append(f"| {tc(t)} | {c['tries']:,} | {c['facts']} | {cam} |"); t += c["secs"]
    return "\n".join(rows) + "\n"


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--only"); ap.add_argument("--list", action="store_true"); a = ap.parse_args()
    runs = fails.index(); by = {r["id"]: r for r in runs}; moments = [m for r in runs for m in fails.find(fails.load(r["id"]))]
    if not runs: sys.exit("no runs yet")
    cuts = {}; story = []; first = runs[0]; opening = [m for m in moments if m["run"] == first["id"]]
    for L in sorted({r["lesson"] for r in runs}):
        rs = [r for r in runs if r["lesson"] == L]
        if any(r["tag"] == "passed" for r in rs): cuts[f"{L:02d}_{BY_ID[L]['key']}"] = lesson_cut(rs, [m for m in moments if m["lesson"] == L])
    lessons = dict(cuts); cuts["fails"] = fail_reel(by, moments); fb = final(runs)
    if fb: cuts["final_burger"] = fb
    # the story: his first try, each lesson then one quiet shot to talk over, his first try again, the burger
    story.append(clip(first, "wide", 0, first["seconds"], "the very first try, whole thing. " + describe(first)))
    for k, c in lessons.items():
        story += c; p = [r for r in runs if r["lesson"] == int(k[:2]) and r["tag"] == "passed"][-1]
        story += [clip(p, "low", 0, clean(p), "quiet shot to talk over. " + describe(p)), clip(p, "wide", 0, clean(p), "quiet shot to talk over, same run")]
    if cuts["fails"]: story += cuts["fails"]
    if opening: story.append(clip(first, "lock", opening[0]["from"], opening[0]["to"], "the very first try again", at=opening[0]["t"]))
    last = [r for r in runs if r["tag"] == "passed"]
    story += fb or (angles(last[-1], ["low", "follow", "orbit"], z=clean(last[-1])) if last else []); cuts["rough_cut"] = story
    for k, c in broll(runs).items(): cuts[f"broll/{k}"] = c
    top = sorted(moments, key=lambda m: -m["score"])[:10]
    for i, m in enumerate(top): cuts[f"shorts/{i + 1:02d}_{m['run']}_{round(m['t'] * 10)}"] = [show(by[m["run"]], m, i, tall=True)]
    if a.only: cuts = {k: c for k, c in cuts.items() if a.only in k}
    if not cuts: sys.exit("nothing called " + a.only)
    doc = ["# shotlist", "", "Everything is real training, in real time unless it says slow motion. Tries are counted from the very first one, across all lessons.", ""]
    if not fb: doc += [f"Not finished: he hasn't made the whole burger yet, so there's no final_burger.mp4, and rough_cut.mp4 is only as long as what he's done so far ({tc(sum(c['secs'] for c in story))}).", ""]
    doc += [table(k, c) for k, c in cuts.items()]
    if a.list: print("\n".join(doc)); return
    CLIPS.mkdir(parents=True, exist_ok=True); lock = open(CLIPS / "lock", "w"); fcntl.flock(lock, fcntl.LOCK_EX)
    shoot([c for cs in cuts.values() for c in cs])
    for k, c in cuts.items(): build(k, c)
    if not a.only: (OUT / "shotlist.md").write_text("\n".join(doc))
    print("built", ", ".join(cuts), flush=True)


if __name__ == "__main__": main()
