"""A job passed: 20 real tries with exactly the brain that passed it, so nyla can see it the same night.

  python jobpass.py flip            record 20 tries in a row into runs/jobs/ (flip_01.json to flip_20.json), and print how every one went
  python jobpass.py whole           the whole patty from the real beginning, all his brains taking turns: records until 3 good ones, however many tries that takes, and at least 20
  python jobpass.py whole --again   the recipe changed: the old tries get another name and stay on the page as the old recipe, then record new ones
  python jobpass.py buns            the same for both bun halves, toasted and out of the pan
  python jobpass.py burger          the whole burger, each one in one take: records until 3 are clean and then stops, every fail is kept and counted
  python jobpass.py burger --more   it got interrupted: go on after the last try that was counted, with the same brains
  python jobpass.py full            the burger with lettuce, tomato and pickle: the same, with its own count (full_tries.json), the first burgers stay as they are. the slices start already cut, he learned the cutting in its own lesson
  python jobpass.py full --no-pickle        only lettuce and tomato on it. every file and the count say so
  python jobpass.py --todo          jobs with a frozen brain that aren't on the page yet

That brain does its job by itself, from the same starts as its quiz. Nothing is thrown away: flip_tries.json has all 20, the bad ones too.
Then: pick the best 3 by eye, put them in footage/picks.json (run "jobs/flip_07"), film them with catalog.py, watch, score, text.
"""
import hashlib, json, os, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
RUNS = Path(os.environ.get("FRANK_RUNS", ROOT / "runs"))
TEAM, OUT = RUNS / "team", RUNS / "jobs"
STEP = {"season": (8, 3), "flip": (8, 5), "cheese": (8, 7), "putdown": (8, 8.2), "wait": (8, 8.3), "side": (8, 8.4), "season2": (8, 8.6), "stove": (8, 8.7), "first": (8, 8.8), "bun_in": (9, 9.1), "bun_out": (9, 9.2), "ketchup": (10, 10.1), "mustard": (10, 10.2), "stack_job": (11, 11.1), "plate": (12, 12.05), "patty_out": (12, 12.09), "top_in": (12, 12.10), "top_out": (12, 12.12), "mustard_on": (12, 12.14), "salt": (12, 12.5), "lettuce_on": (13, 13.15), "tomato_on": (13, 13.16), "pickle_on": (13, 13.17), "top_all": (13, 13.12)}      # the lesson and the step that is the whole job, like JOB_STEP in frank/train.py. new jobs go in here
WHOLES = {"whole": (8, "the whole patty"), "buns": (9, "both buns"), "sauce": (10, "the sauce"), "stack": (11, "stacking and the plate"), "burger": (12, "the whole burger"), "full": (13, "the burger with everything")}      # start to finish, all his brains taking turns
FILES = {"stack": "stack_job"}      # stack is a job and also a whole recipe. the job by itself gets its own files, stack_tries.json is the recipe
UNTIL = {"burger": 1, "full": 1}               # nyla's finish line: stop at the third clean one. the others go on to at least 20
N, SEED, ENV = 20, 5000, None
if "--no-pickle" in sys.argv: os.environ["FRANK_PICKLE"] = "0"      # before frank/burger.py is loaded, and the recording workers get it from here too
PICKLE = os.environ.get("FRANK_PICKLE") != "0"


def one(a):
    """One try, exactly like the quiz: no practice noise, the same kind of start. The real life rules watch every moment of it."""
    job, k, file = a; import torch, numpy as np; torch.set_num_threads(1)
    from frank import recorder; from frank.lessons import BY_ID, STEPS; from frank.rules import Watch; from frank.team import Team, load
    whole = job in WHOLES; lesson, step = (WHOLES[job][0], None) if whole else STEP[job]; recorder.STEP = None if whole else STEPS[lesson][step]; brain = Team.from_runs(Path(file), lesson=lesson) if whole else load(file); real, seen = ENV or recorder.Env, {}; globals()['ENV'] = real
    def watched(*x, **y):
        if not whole: y.setdefault("small", STEPS[lesson][step]["level"])      # the recorder only passes the step on for some lessons
        e = real(*x, **y)
        if whole: e.film = False; e.reset(np.arange(1))      # for films he always starts in the same spot, then every whole try is the same one. the quiz's own random starts, in the filmed kitchen
        w = Watch(e); go, over = e.step, [False]; seen["w"] = w; seen["good"] = False
        knob = Knob(e) if whole and "knob" in {e.m.body(b).name for b in range(e.m.nbody)} else None; seen["knob"] = knob
        def step_(act):
            r = go(act)
            if knob and not over[0]: knob.look()
            if not over[0]: w.step(); seen["good"] = bool(e.good()[0]); over[0] = bool(r[1][0] or r[2][0] or seen["good"])      # right when the try ends. the recorder goes on for 1.8 s and he can still flick the stove back on, that doesn't count
            return r
        e.step = step_; return e
    recorder.Env = watched
    run = recorder.play(brain, lesson, BY_ID[lesson].get("seconds", 10), SEED + k)
    m = recorder._meta(run, lesson, 0, 0, WHOLES[job][1] + (", lettuce and tomato, no pickle yet" if job == "full" and not PICKLE else "") + ", a different brain for every job" if whole else "the brain for this job, by itself", f"jobs/{job}_{k:02d}"); m.update({} if whole else dict(step=STEPS[lesson][step]["name"])); m.update(job=job, good=seen["good"], broken=seen["w"].found, brain=sha(file), seed=SEED + k)
    if whole: m["stove"] = seen["knob"].log if seen["knob"] else []
    if job == "wait": m["patty_up"], m["patty_moved"] = patty_moved(run, m["events"][-1]["t"])
    recorder._write(f"jobs/{job}_{k:02d}", m, run); return m


class Knob:
    """Every time the stove goes on or off in a try, and what touched the knob right before. Looked up in the physics, so nobody has to guess if it was his tongue or a bump."""
    def __init__(self, env):
        import mujoco; self.e, self.d, self.mj = env, mujoco.MjData(env.m), mujoco; self.on = bool(env.fd.stove[0]); self.log, self.last = [], []

    def look(self):
        e, m, d, mj = self.e, self.e.m, self.d, self.mj; kb = m.body("knob").id
        for s in e.frames[0]:
            mj.mj_setState(m, d, s, mj.mjtState.mjSTATE_FULLPHYSICS); mj.mj_forward(m, d); t = set()
            for c in range(d.ncon):
                a, b = m.geom_bodyid[d.contact[c].geom1], m.geom_bodyid[d.contact[c].geom2]
                if kb in (a, b): t.add(m.body(b if a == kb else a).name)
            self.last = (self.last + [t])[-40:]          # the last .2 to .4 s
        if bool(e.fd.stove[0]) != self.on: self.on = not self.on; self.log.append(dict(t=round(float(e.t[0]) * .04, 1), on=self.on, by=sorted(set().union(*self.last))))


def sha(file):
    """which brain it was. for the whole patty: all of them together"""
    f = Path(file); return hashlib.sha256(b"".join(x.read_bytes() for x in (sorted(x for x in f.iterdir() if x.is_file()) if f.is_dir() else [f]))).hexdigest()[:12]


def whole(job="whole", good=3, least=N, most=1000, again=False, more=False):
    """The whole patty hasn't passed, so tries one after another until 3 are good, and always at least 20, so the rate next to them means something. The number of tries it took is part of the clip, so every one is kept and counted."""
    import multiprocessing as mp
    log = OUT / f"{job}_tries.json"
    if again and log.exists(): keep_old(job)
    import subprocess; part, mine, t = log.with_suffix(".part"), OUT / f"{job}_team", time.time(); code = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()      # the same brains do something else when his senses change, so a try can only be done over with this code
    assert not log.exists(), "already recorded"; ms, again = [], []
    if more:
        old = json.loads(part.read_text()); assert old.get("pickle", True) == PICKLE, "those tries were recorded " + ("with" if old.get("pickle", True) else "without") + " a pickle, the same again please"
        ms, again, team = old["tries"], old["repeats"], old["team"]; codes = old.get("codes", [old["code"]]) + ([code] if code != old["code"] else [])
    else:
        assert not part.exists(), "it was interrupted. go on with --more, the tries so far count"
        mine.mkdir(parents=True); team = json.loads((TEAM / "team.json").read_text()); codes = [code]
        for f in {x["file"] for x in team.values()} | {"knife.pt"}: (mine / f).write_bytes((TEAM / f).read_bytes())
        (mine / "team.json").write_text(json.dumps(team, indent=1))
        import shutil; shutil.copytree(ROOT / "frank", mine / "code" / "frank", ignore=shutil.ignore_patterns("__pycache__")); dirty = subprocess.run(["git", "status", "--porcelain", "frank"], cwd=ROOT, capture_output=True, text=True).stdout.strip(); (mine / "code" / "commit.txt").write_text(code + (" and these weren't committed yet:\n" + dirty if dirty else "") + "\n")
    if (mine / "code").exists(): sys.path.insert(0, str(mine / "code")); os.environ["FRANK_RUNS"] = str(RUNS); codes = [(mine / "code" / "commit.txt").read_text().strip()]; code = codes[0]      # his own copy of the code too: he can go on training and changing, and all these tries are still the same frank. --more uses the same copy
    first = len(ms) + len(again) + 1
    with mp.get_context("spawn").Pool(8 if job == "full" else 3 if job == "burger" else 2) as pool:          # not more, he's practising
        for m in pool.imap(one, [(job, k, str(mine)) for k in range(first, most + 1)]):          # in order, so the count is honest
            (again if any(m["events"] == x["events"] and same(m["id"], x["id"]) for x in ms) else ms).append(m); tmp = log.with_suffix(".tmp"); tmp.write_text(json.dumps(dict(job=job, code=code, codes=codes, team=team, tries=ms, repeats=again, **({} if PICKLE else dict(pickle=False))), indent=1)); tmp.replace(part)
            print(m["id"], "DID IT" if m["good"] else "didn't", m["end"], m["events"][-1]["t"], [(e.get("what"), e["t"]) for e in m["events"] if e["type"] == "reached"], "BROKEN " + str(m["broken"][:2]) if m["broken"] else "", "stove on by", [(x["t"], x["by"]) for x in m["stove"] if x["on"]], flush=True)
            if sum(x["good"] and not x["broken"] for x in ms) >= good and len(ms) >= UNTIL.get(job, least): break
        pool.terminate()
    part.rename(log)
    print(f"{sum(m['good'] for m in ms)} of {len(ms)} different tries, {sum(m['good'] and not m['broken'] for m in ms)} with nothing broken, {len(again)} repeats, {time.time() - t:.0f} s")


def patty_moved(run, end):
    """How far the patty went up and sideways before the try was over, in cm. A wait where he plays with the patty is not a wait, whatever the quiz says (from B)."""
    p = run["props"]["patty"]["pos"][:max(1, int(end * run.get("fps", 50)))]; a = p[0]
    return round(max(float(x[2] - a[2]) for x in p) * 100, 1), round(max(((x[0] - a[0]) ** 2 + (x[1] - a[1]) ** 2) ** .5 for x in p) * 100, 1)


def same(a, b):
    """The same try twice. Some starts are in the bank more than once and he has no noise here, so he does exactly the same thing again. That's one try, not two."""
    import numpy as np; A, B = [json.loads((RUNS / f"{x}.json").read_text())["props"] for x in (a, b)]
    return all(len(A[n]["pos"]) == len(B[n]["pos"]) and np.abs(np.array(A[n]["pos"]) - np.array(B[n]["pos"])).max() < .002 for n in A)


def keep_old(job):
    """The pass was taken back and now he passed again: the old 20 tries get another name, nothing is deleted, and the picks keep pointing at them."""
    n = next(i for i in range(1, 99) if not (OUT / f"{job}_old{i}_tries.json").exists()); new = f"{job}_old{n}_"
    for f in sorted(OUT.glob(f"{job}_*")):
        if not f.name.startswith((f"{job}_old", *(f"{x}_" for x in [*STEP, *WHOLES] if x != job and x.startswith(f"{job}_")))): f.rename(OUT / (new + f.name[len(job) + 1:]))
    p = ROOT / "footage" / "picks.json"; P = json.loads(p.read_text())
    for x in P:
        if x["run"].startswith(f"jobs/{job}_") and not x["run"].startswith("jobs/stack_job_" if job == "stack" else "-") and not x["run"].startswith(f"jobs/{job}_old"): x["run"] = "jobs/" + new + x["run"][len(f"jobs/{job}_"):]
    t = p.with_suffix(".tmp"); t.write_text(json.dumps(P, indent=1)); t.replace(p)


def main():
    team = json.loads((TEAM / "team.json").read_text())
    for j, x in team.items():
        j = FILES.get(j, j)      # a pass can be taken back when a rule gets harder. then he isn't on the page as passed, and the next pass gets 20 new tries
        if not x.get("frozen") and (OUT / f"{j}_on_the_page.txt").exists(): (OUT / f"{j}_on_the_page.txt").rename(OUT / f"{j}_taken_back.txt")
    if "--todo" in sys.argv: print(*[FILES.get(j, j) for j, x in team.items() if x.get("frozen") and not (OUT / f"{FILES.get(j, j)}_on_the_page.txt").exists()]); return
    if sys.argv[1] in WHOLES: return whole(sys.argv[1], again="--again" in sys.argv, more="--more" in sys.argv)
    job = sys.argv[1]; x = team[next((k for k, v in FILES.items() if v == job), job)]; assert x.get("frozen"), f"{job} hasn't passed"
    if (OUT / f"{job}_taken_back.txt").exists(): keep_old(job)
    d = OUT; log = d / f"{job}_tries.json"; assert not log.exists(), "already recorded. never record again until it looks good, 20 tries are 20 tries"
    d.mkdir(parents=True, exist_ok=True); mine = d / f"{job}_brain.pt"; mine.write_bytes((TEAM / x["file"]).read_bytes()); t = time.time()
    ms, again, k = [], [], 0
    while len(ms) < N and k < 3 * N:      # until there are 20 different ones. a repeat never counts, good or bad
        k += 1; m = one((job, k, str(mine))); (again if any(same(m["id"], x["id"]) for x in ms) else ms).append(m)
    log.write_text(json.dumps(dict(job=job, team=x, tries=ms, repeats=again, **({} if PICKLE else dict(pickle=False))), indent=1))
    for m in ms: print(m["id"], "did it" if m["good"] else "didn't", "end", m["end"], [(e["type"], e["t"]) for e in m["events"]], "BROKEN " + str(m["broken"][:2]) if m["broken"] else "", f"PATTY up {m['patty_up']} cm, moved {m['patty_moved']} cm" if "patty_up" in m else "", flush=True)
    print(f"{sum(m['good'] for m in ms)} of {len(ms)} different tries, {len(again)} repeats left out, {sum(m['good'] and not m['broken'] for m in ms)} with nothing broken, {time.time() - t:.0f} s")


if __name__ == "__main__": main()
