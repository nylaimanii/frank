"""The rough cut. Only clips that are on the page (footage/clips.json: watched, 8 or more), in story order, from walking up to where he is now.

  python montage.py            rebuild video/rough_cut.mp4, voiceover.md and shotlist.md
  python montage.py --list     print the edit without building it
  python montage.py --tell     and text nyla once. the watcher does this after a passed lesson

No words on screen but the try number, no music. Everything is real time except the time lapses.
"""
import argparse, fcntl, json, os, subprocess, sys
from pathlib import Path
from frank.lessons import LESSONS

ROOT = Path(__file__).resolve().parent
OUT, CLIPS = ROOT / "video", ROOT / "video" / ".clips"
WORKERS = 3
UP_TO = 7           # the last lesson in the cut
FORCE = False       # film even if the file is there


def used(e): return dict(job=dict(out=str(ROOT / "footage" / e["file"])), secs=e["secs"], e=e)


def story():
    """Per lesson: what he does, in order of tries, then the time lapse, then the try where he passes. It ends on the pass of the last lesson."""
    E = [e for e in json.loads((ROOT / "footage" / "clips.json").read_text()) if not e["wide"] and (ROOT / "footage" / e["file"]).exists()]; laps = {e["moment"]: e for e in E if e["type"] == "time lapse"}; parts = []
    for l in LESSONS[:UP_TO]:
        mine = sorted([e for e in E if e["lesson"] == l["id"] and e["type"] != "time lapse" and not e.get("copy")], key=lambda e: (e["tries"], e.get("from") or 0)); lap = laps.get(f"lapse_L{l['id']:02d}")
        done = [e for e in mine if (e["run"] or "").endswith("_passed") or e["moment"] == "knife_pass"][-1:]; row = [e for e in mine if e not in done] + ([lap] if lap else []) + done
        if row: parts.append((l["title"], [used(e) for e in row]))
    return parts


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
    say("video", what=f"the cut through lesson {lesson}")


tc = lambda s: f"{int(s // 60):02d}:{s % 60:04.1f}"


def doc(parts):
    """video/voiceover.md: what is on screen when, and about how many words fit (150 a minute)."""
    t = 0; out = ["# what's on screen when", "", "For rough_cut.mp4. The time lapses are the long stretches to talk over. The clips are short, so let the moment happen first. Words are counted at 150 a minute.", ""]
    for name, cs in parts:
        a = t; out += [f"## {name}", "", f"{tc(a)} to {tc(a + sum(c['secs'] for c in cs))}, room for about {sum(c['secs'] for c in cs) * 2.5:.0f} words.", ""]
        for c in cs:
            e = c["e"]
            if e["type"] == "time lapse": out += [f"- {tc(t)}, {c['secs']:.0f} s, time lapse, {e['what']}"] + [f"  - {tc(t + x['from'])}, " + (f"try {x['first_try']:,}, normal speed" if x["moment"] else f"tries {x['first_try']:,} to {x['last_try']:,}") + f": {x['text']}" for x in e["timecodes"]]
            else: out.append(f"- {tc(t)}, {c['secs']:.0f} s, try {e['tries']:,}, {e['type']}: {e['what']} The moment is at {tc(t + e['watch'][0]['t'])}." + (" Old cutting." if e.get("before_real_cutting") and "cut" in e["what"] + e["title"] else ""))
            t += c["secs"]
        out.append("")
    return "\n".join(out)


def card(parts, cs):
    """Puts the rough cut on the page, after the time lapses. catalog.py lists it."""
    foot = ROOT / "footage"; new = foot / "rough_cut.part.mp4"; new.unlink(missing_ok=True); os.link(OUT / "rough_cut.mp4", new); new.replace(foot / "rough_cut.mp4"); t, watch = 0, []
    for name, c in parts: watch.append(dict(t=round(t, 1), see=name)); t += sum(x["secs"] for x in c)
    (foot / "rough_cut.json").write_text(json.dumps(dict(file="rough_cut.mp4", moment="rough_cut", run=None, lesson=None, wide=None, angle="wide", group="the rough cut", type="rough cut", title="the rough cut so far", what=f"{len(cs)} clips in story order, from walking to the knife. {tc(t)[:-2]} long.", why="Only clips from this page. No sound, so there's room for your voice.", watch=watch, tries=max(c["e"]["tries"] for c in cs), secs=round(t, 1), extra=False, posed=False, slow=1), indent=1))
    subprocess.run([sys.executable, "catalog.py", "--write"], cwd=ROOT, stdout=subprocess.DEVNULL)


def shotlist(parts):
    t = 0; rows = ["# shotlist", "", "Everything is real training, in real time. Only the time lapses are sped up. Tries are counted from the very first one, across all lessons.", "", "| time | part | try | what happens | file |", "|---|---|---|---|---|"]
    for name, cs in parts:
        for c in cs: e = c["e"]; rows.append(f"| {tc(t)} | {name} | {e['tries']:,} | {e['title']} | {e['file']} |"); t += c["secs"]
    return "\n".join(rows) + "\n"


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--list", action="store_true"); ap.add_argument("--tell", action="store_true"); a = ap.parse_args(); parts = story(); cs = [c for _, p in parts for c in p]
    if not cs: sys.exit("no good clips yet")
    if a.list: print(shotlist(parts)); print(doc(parts)); return
    CLIPS.mkdir(parents=True, exist_ok=True); lock = open(CLIPS / "lock", "w"); fcntl.flock(lock, fcntl.LOCK_EX); build("rough_cut", cs); (OUT / "voiceover.md").write_text(doc(parts)); (OUT / "shotlist.md").write_text(shotlist(parts)); card(parts, cs)
    if a.tell: tell_nyla("rough_cut", max(c["e"]["lesson"] for c in cs if not c["e"].get("unfinished")))
    print(f"rough cut built, {tc(sum(c['secs'] for c in cs))}, {len(cs)} clips", flush=True)


if __name__ == "__main__": main()
