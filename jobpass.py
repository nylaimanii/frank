"""A job passed: 20 real tries with exactly the brain that passed it, so nyla can see it the same night.

  python jobpass.py flip            record 20 tries in a row into runs/jobs/ (flip_01.json to flip_20.json), and print how every one went
  python jobpass.py --todo          jobs with a frozen brain that aren't on the page yet

That brain does its job by itself, from the same starts as its quiz. Nothing is thrown away: flip_tries.json has all 20, the bad ones too.
Then: pick the best 3 by eye, put them in footage/picks.json (run "jobs/flip_07"), film them with catalog.py, watch, score, text.
"""
import hashlib, json, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
TEAM, OUT = ROOT / "runs" / "team", ROOT / "runs" / "jobs"
STEP = {"season": (8, 3), "flip": (8, 5), "cheese": (8, 7), "putdown": (8, 8.2), "wait": (8, 8.3), "side": (8, 8.4), "season2": (8, 8.6), "stove": (8, 8.7), "first": (8, 8.8)}      # the lesson and the step that is the whole job, like JOB_STEP in frank/train.py. new jobs go in here
N, SEED, ENV = 20, 5000, None


def one(a):
    """One try, exactly like the quiz: no practice noise, the same kind of start. The real life rules watch every moment of it."""
    job, k, file = a; import torch; torch.set_num_threads(1)
    from frank import recorder; from frank.lessons import BY_ID, STEPS; from frank.rules import Watch; from frank.team import load
    lesson, step = STEP[job]; recorder.STEP = STEPS[lesson][step]; real, seen = ENV or recorder.Env, {}; globals()['ENV'] = real
    def watched(*x, **y):
        e = real(*x, **y); w = Watch(e); go, over = e.step, [False]; seen["w"] = w; seen["good"] = False
        def step_(act):
            r = go(act)
            if not over[0]: w.step(); seen["good"] = bool(e.good()[0]); over[0] = bool(r[1][0] or r[2][0] or seen["good"])      # right when the try ends. the recorder goes on for 1.8 s and he can still flick the stove back on, that doesn't count
            return r
        e.step = step_; return e
    recorder.Env = watched
    run = recorder.play(load(file), lesson, BY_ID[lesson].get("seconds", 10), SEED + k)
    m = recorder._meta(run, lesson, 0, 0, "the brain for this job, by itself", f"jobs/{job}_{k:02d}"); m.update(job=job, good=seen["good"], broken=seen["w"].found, brain=hashlib.sha256(Path(file).read_bytes()).hexdigest()[:12], seed=SEED + k)
    if job == "wait": m["patty_up"], m["patty_moved"] = patty_moved(run, m["events"][-1]["t"])
    recorder._write(f"jobs/{job}_{k:02d}", m, run); return m


def patty_moved(run, end):
    """How far the patty went up and sideways before the try was over, in cm. A wait where he plays with the patty is not a wait, whatever the quiz says (from B)."""
    p = run["props"]["patty"]["pos"][:max(1, int(end * run.get("fps", 50)))]; a = p[0]
    return round(max(float(x[2] - a[2]) for x in p) * 100, 1), round(max(((x[0] - a[0]) ** 2 + (x[1] - a[1]) ** 2) ** .5 for x in p) * 100, 1)


def same(a, b):
    """The same try twice. Some starts are in the bank more than once and he has no noise here, so he does exactly the same thing again. That's one try, not two."""
    import numpy as np; A, B = [json.loads((ROOT / "runs" / f"{x}.json").read_text())["props"] for x in (a, b)]
    return all(len(A[n]["pos"]) == len(B[n]["pos"]) and np.abs(np.array(A[n]["pos"]) - np.array(B[n]["pos"])).max() < .002 for n in A)


def keep_old(job):
    """The pass was taken back and now he passed again: the old 20 tries get another name, nothing is deleted, and the picks keep pointing at them."""
    n = next(i for i in range(1, 99) if not (OUT / f"{job}_old{i}_tries.json").exists()); new = f"{job}_old{n}_"
    for f in sorted(OUT.glob(f"{job}_*")):
        if not f.name.startswith(f"{job}_old"): f.rename(OUT / (new + f.name[len(job) + 1:]))
    p = OUT.parent.parent / "footage" / "picks.json"; P = json.loads(p.read_text())
    for x in P:
        if x["run"].startswith(f"jobs/{job}_") and not x["run"].startswith(f"jobs/{job}_old"): x["run"] = "jobs/" + new + x["run"][len(f"jobs/{job}_"):]
    t = p.with_suffix(".tmp"); t.write_text(json.dumps(P, indent=1)); t.replace(p)


def main():
    team = json.loads((TEAM / "team.json").read_text())
    for j, x in team.items():      # a pass can be taken back when a rule gets harder. then he isn't on the page as passed, and the next pass gets 20 new tries
        if not x.get("frozen") and (OUT / f"{j}_on_the_page.txt").exists(): (OUT / f"{j}_on_the_page.txt").rename(OUT / f"{j}_taken_back.txt")
    if "--todo" in sys.argv: print(*[j for j, x in team.items() if x.get("frozen") and not (OUT / f"{j}_on_the_page.txt").exists()]); return
    job = sys.argv[1]; x = team[job]; assert x.get("frozen"), f"{job} hasn't passed"
    if (OUT / f"{job}_taken_back.txt").exists(): keep_old(job)
    d = OUT; log = d / f"{job}_tries.json"; assert not log.exists(), "already recorded. never record again until it looks good, 20 tries are 20 tries"
    d.mkdir(parents=True, exist_ok=True); mine = d / f"{job}_brain.pt"; mine.write_bytes((TEAM / x["file"]).read_bytes()); t = time.time()
    ms, again, k = [], [], 0
    while len(ms) < N and k < 3 * N:      # until there are 20 different ones. a repeat never counts, good or bad
        k += 1; m = one((job, k, str(mine))); (again if any(same(m["id"], x["id"]) for x in ms) else ms).append(m)
    log.write_text(json.dumps(dict(job=job, team=x, tries=ms, repeats=again), indent=1))
    for m in ms: print(m["id"], "did it" if m["good"] else "didn't", "end", m["end"], [(e["type"], e["t"]) for e in m["events"]], "BROKEN " + str(m["broken"][:2]) if m["broken"] else "", f"PATTY up {m['patty_up']} cm, moved {m['patty_moved']} cm" if "patty_up" in m else "", flush=True)
    print(f"{sum(m['good'] for m in ms)} of {len(ms)} different tries, {len(again)} repeats left out, {sum(m['good'] and not m['broken'] for m in ms)} with nothing broken, {time.time() - t:.0f} s")


if __name__ == "__main__": main()
