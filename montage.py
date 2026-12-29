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
WORKERS = 2         # few cameras, so his training stays fast
UP_TO = int(os.environ.get("UP_TO", 13))          # the last lesson in the cut: from his first try ever to the 3 clean burgers with everything. older cuts: video/rough_cut_to_the_burger.mp4 (12), video/rough_cut_to_the_knife.mp4 (7)
INTRO = ["01_wide", "02_front", "05_glasses", "07_tie", "09_hands", "10_legs"]      # him standing still, so nyla can introduce him. right after his first try. posed
# the same moments as on the page, but longer, so there's a calm stretch to talk over in every lesson: name of the pick -> from, to, the moment, what happens
LONG = dict(passes_walking=(3.2, 13.7, 5.4, "He goes from target to target without falling, eight in a row in this clip."), passes_edge=(0, 9.4, 6.76, "He goes from target to target and never goes over the edge, nine in this clip."), passes_places=(0, 13.7, 2.2, "He goes to nine places in a row, all the right ones."),
            patty=(0, 11.5, 5.24, "He gets the patty, then the cheese."), passes_opening=(.8, 10.8, 4.68, "He pulls the lid off the jar, walks to the fridge and opens it."), just_sits=None); LONG.pop("just_sits")
MORE = ["burger_fail_15", "burger_fail_24", "burger_fail_48", "burger_fail_85", "two_fail_36", "two_fail_178", "two_fail_352"]      # good, but not in the lists on the page
SKIP = ["tomato_best"]          # on the page, but the cut already ends on a tomato
LAST = ["lettuce_best", "pickle_best", "knife_pass"]      # the knife ends on all three foods done right, after its time lapse
# from the patty on, picked by hand and in this order
PICKED = {8: ["cheese_overhead", "wait_then_steals", "cheese_after_fall", "patty_rolls_away", "lapse_L08", "patty_new_a"], 9: ["bun_throw", "bun_faint", "lapse_L09", "buns_fast"], 10: ["first_sauce", "ketchup_war", "bun_comes_along", "lapse_L10", "sauce_mess"],
          12: ["on_his_back_with_patty", "lapse_L12", "burger_fail_15", "burger_23_end", "burger_fail_24", "burger_fail_48", "burger_73_end", "burger_fail_85", "burger_89"],
          13: ["two_fail_178", "two_302_end", "full_fail_267", "full_486", "full_772_end", "full_1191_end"]}      # lettuce and tomato first, then with the pickle: the first clean one whole, and it ends on number three
if UP_TO > 12: PICKED[12] = ["on_his_back_with_patty", "burger_23_end", "burger_fail_24", "burger_89_end"]      # shorter, so the cut stays under 20 minutes, and only one whole burger, the one with everything. the burger time lapse is on the page
WHY = json.loads((ROOT / "why.json").read_text())      # why each moment matters for the story, for nyla's voiceover
FORCE = False       # film even if the file is there


def used(e): return dict(job=dict(out=str(ROOT / "footage" / e["file"])), secs=e["secs"], e=e)


def longer(e, pick):
    """The same moment with more around it, in footage/long/."""
    a, b, at, what = LONG[e["moment"]]; f = f"long/{Path(e['file']).name}"; job = dict(id=e["run"], shot="near", at=pick["at"], to=b, slow=1, width=1920, height=1080, out=str(ROOT / "footage" / f), **{"from": a})
    if pick.get("cam"): job["cam"] = pick["cam"]
    e = dict(e, file=f, secs=round(b - a, 1), what=what, watch=[dict(t=round(at - a, 1), see="the moment")]); return dict(job=job, secs=e["secs"], e=e)


def intro():
    known = json.loads((ROOT / "footage" / ".catalog.json").read_text()); return [used(known[f"intro/{n}.mp4"]) for n in INTRO if f"intro/{n}.mp4" in known]


def story():
    """Per lesson: what he does, in order of tries, then the time lapse, then the try where he passes. It ends on the pass of the last lesson."""
    E = [e for e in json.loads((ROOT / "footage" / "clips.json").read_text()) if not e["wide"] and (ROOT / "footage" / e["file"]).exists()]; E += [e for e in json.loads((ROOT / "footage" / "clips_hidden.json").read_text()) if e["moment"] in MORE and not e["wide"] and e["file"].startswith("picks/")]; E += [e for e in json.loads((ROOT / "footage" / "clips_more.json").read_text()) if not e["wide"] and not any(x["file"] == e["file"] for x in E)]; laps = {e["moment"]: e for e in E if e["type"] == "time lapse"}; parts = []; picks = {p["name"]: p for p in json.loads((ROOT / "footage" / "picks.json").read_text())}
    use = lambda e: longer(e, picks[e["moment"]]) if e["moment"] in LONG else used(e)
    for l in LESSONS[:UP_TO]:
        if l["id"] in PICKED: parts.append((l["title"], [used(next(e for e in E if e["moment"] == n and e.get("slow") in (1, None))) for n in PICKED[l["id"]]])); continue
        if l["id"] > 7: continue          # the stacking lesson was never trained by itself
        mine = sorted([e for e in E if e["lesson"] == l["id"] and e["type"] != "time lapse" and not e.get("copy") and not e.get("job_passed") and e["tries"] is not None and e["moment"] not in SKIP], key=lambda e: (e["tries"], e.get("from") or 0)); lap = laps.get(f"lapse_L{l['id']:02d}")
        done = [e for n in LAST for e in mine if e["moment"] == n] if l["id"] == 7 else [e for e in mine if (e["run"] or "").endswith("_passed")][-1:]; row = [e for e in mine if e not in done] + ([lap] if lap else []) + done
        if row: parts.append((l["title"], [use(e) for e in row]))
    if parts and parts[0][1][0]["e"]["moment"] == "first_try": parts = [("his first try ever", parts[0][1][:1]), ("meet frank", intro()), (parts[0][0], parts[0][1][1:])] + parts[1:]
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


def numbers():
    """The real totals and facts per lesson, from frank's log."""
    try: return {l["title"]: l for l in json.loads((OUT / "frank_log.json").read_text())["lessons"]}
    except (OSError, ValueError, KeyError): return {}


def total(l): t = l["totals"]; return "3 clean burgers in 404 tries with lettuce and tomato, then 3 clean burgers in 1,191 tries with the pickle too. The slices were practised on copies of him, those practice tries aren't in his try numbers." if t.get("last_try") is None else f"{t['tries']:,} tries (up to number {t['last_try']:,}), {t['hours']:,.1f} hours for him, " + (f"{t['minutes'] / 60:.1f} hours" if t["minutes"] >= 90 else f"{t['minutes']:.1f} minutes") + " for us."
def two(e): return " A second frank, trained the same way. The real one wasn't saving every try yet." if "second frank" in e["what"] else ""
def whose(e): return f"try {e['tries']:,}" if e["tries"] else f"burger try {int(e['run'][-2:])} of 89" if "/burger_" in e["run"] else f"burger with lettuce and tomato, try {int(e['run'].split('_')[-1])} of 404" if e["moment"].startswith("two_") else f"burger with everything, try {int(e['run'].split('_')[-1])} of 1,191" if e["moment"].startswith("full_") else "a test try, his finished brains"
def why(e): return WHY.get(e["moment"]) or WHY.get(Path(e["file"]).stem, "")
def says(e): return "posed: " + e["title"] if e.get("posed") or e["type"] == "intro" else f"time lapse, {e['what'].split('. ')[0]}." + two(e) if e["type"] == "time lapse" else f"{whose(e)}: {e['what']}"


def rows(parts):
    """Everything in the cut in order: time, seconds, part, clip."""
    t = 0
    for name, cs in parts:
        for c in cs: yield t, c["secs"], name, c["e"]; t += c["secs"]


def doc(parts):
    """video/voiceover.md: what is on screen when, the real numbers, and about how many words fit (150 a minute)."""
    N = numbers(); t = 0; out = ["# what's on screen when", "", "For rough_cut.mp4. The time lapses, the intro and the long clips are the stretches to talk over. In the short clips, let the moment happen first. Words are counted at 150 a minute.", ""]
    for name, cs in parts:
        long = sum(c["secs"] for c in cs); out += [f"## {name}", "", f"{tc(t)} to {tc(t + long)}, room for about {long * 2.5:.0f} words.", ""]
        if name in N: out += [f"The numbers: {total(N[name])}", ""] + [f"- fact: {x}" for x in N[name].get("facts", [])] + [""]
        for c in cs:
            e = c["e"]
            if e["type"] == "time lapse": out += [f"- {tc(t)}, {c['secs']:.0f} s, time lapse, {e['what']}"] + [f"  - {tc(t + x['from'])}, " + (f"try {x['first_try']:,}, normal speed" if x["moment"] else f"tries {x['first_try']:,} to {x['last_try']:,}") + f": {x['text']}" for x in e["timecodes"]]
            elif e["type"] == "intro": out.append(f"- {tc(t)}, {c['secs']:.0f} s, posed: {e['title']}. {e['what']} Frog fact: {e['fact']}")
            else: out.append(f"- {tc(t)}, {c['secs']:.0f} s, {whose(e)}, {e['type']}: {e['what']} The moment is at {tc(t + e['watch'][0]['t'])}." + (" Old cutting." if e.get("before_real_cutting") and "cut" in e["what"] + e["title"] else ""))
            if why(e): out.append(f"  - **why it matters:** {why(e)}")
            t += c["secs"]
        out.append("")
    return "\n".join(out)


def card(parts, cs):
    """Puts the rough cut on the page with the whole list next to it, after the time lapses. catalog.py lists it."""
    foot = ROOT / "footage"; new = foot / "rough_cut.part.mp4"; new.unlink(missing_ok=True); os.link(OUT / "rough_cut.mp4", new); new.replace(foot / "rough_cut.mp4"); N = numbers(); watch, was = [], None
    for t, _, name, e in rows(parts):
        if name != was and name in N: watch.append(dict(t=round(t, 1), see=f"{name}. {total(N[name])}"))
        was = name; watch.append(dict(t=round(t, 1), see=says(e) + (f" Why it matters: {why(e)}" if why(e) else "")))
    t = sum(c["secs"] for c in cs); (foot / "rough_cut.json").write_text(json.dumps(dict(file="rough_cut.mp4", moment="rough_cut", run=None, lesson=None, wide=None, angle="wide", group="the rough cut", type="rough cut", title="the rough cut, the whole story", what=f"{len(cs)} clips in story order, from his first try ever to the 3 clean burgers with everything. {tc(t)[:-2]} long.", why="No sound, so there's room for your voice. Only the time lapses are sped up, and only the shots of him standing still are posed.", watch=watch, tries=max(c["e"]["tries"] or 0 for c in cs), secs=round(t, 1), extra=False, posed=False, slow=1), indent=1))
    subprocess.run([sys.executable, "catalog.py", "--write"], cwd=ROOT, stdout=subprocess.DEVNULL)


def shotlist(parts):
    out = ["# shotlist", "", "Everything is real training, in real time. Only the time lapses are sped up, and only the shots of him standing still are posed. Tries are counted from the very first one, across all lessons.", "", "| time | part | try | what happens | why it matters | file |", "|---|---|---|---|---|---|"]
    return "\n".join(out + [f"| {tc(t)} | {name} | {'' if e['type'] == 'intro' else whose(e)} | {e['title']}{', posed' if e['type'] == 'intro' else ''} | {why(e)} | {e['file']} |" for t, _, name, e in rows(parts)]) + "\n"


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--list", action="store_true"); ap.add_argument("--tell", action="store_true"); a = ap.parse_args(); parts = story(); cs = [c for _, p in parts for c in p]
    if not cs: sys.exit("no good clips yet")
    if a.list: print(shotlist(parts)); print(doc(parts)); return
    CLIPS.mkdir(parents=True, exist_ok=True); lock = open(CLIPS / "lock", "w"); fcntl.flock(lock, fcntl.LOCK_EX); shoot([c for c in cs if "id" in c["job"]]); build("rough_cut", cs); (OUT / "voiceover.md").write_text(doc(parts)); (OUT / "shotlist.md").write_text(shotlist(parts)); card(parts, cs)
    if a.tell: tell_nyla("rough_cut", max(c["e"]["lesson"] for c in cs if c["e"]["lesson"] and not c["e"].get("unfinished")))
    print(f"rough cut built, {tc(sum(c['secs'] for c in cs))}, {len(cs)} clips", flush=True)


if __name__ == "__main__": main()
