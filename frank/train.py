"""Frank goes to school. Saves itself, records itself, moves up a lesson by itself.

  python -m frank.train                 keep going from where he left off
  python -m frank.train --fresh         new frog, knows nothing (old runs get moved, not deleted)
  python -m frank.train --minutes 10    stop after 10 minutes
"""
import argparse, json, os, shutil, subprocess, sys, time, traceback
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np
import torch
from .brain import Brain, grow, ppo, REMEMBER
from .env import Classroom, Env, CHOP, OBS, ACT
from .lessons import BY_ID, STEPS, PASS_STEP, next_step
from . import recorder
from .tape import Tape
from .notify import tell

if "FRANK_RUNS" in os.environ:      # a test run. never text nyla about those
    def tell(text, needs_you=False, key=None): print("(test)", text, flush=True)

ROOT = Path(__file__).resolve().parent.parent
RUNS = recorder.RUNS
SAVE = RUNS / "brain.pt"


# tries into a lesson that always get recorded, so the time lapse has no holes. most of the change is early
EARLY = [10, 30, 60, 100, 150, 200, 300, 400, 600, 800, 1000, 1500, 2000, 3000, 4500, 6500, 10000]
TWICE = (10, 100, 1000, 3000)       # two different tries of these


QUIZ = 201                   # tries in a quiz. it was 48 until dec 27, and then 10 points up or down could just be luck


QUIET = float(os.environ.get("FRANK_QUIET", .66))
HOLD = int(os.environ.get("FRANK_HOLD", 10))

# one brain per job (dec 27): {job: the step that is the whole job}. see team.py. runs/team/team.json says which are frozen
JOB_STEP = {"season": 3, "flip": 5, "cheese": 7, "putdown": 8.2, "wait": 8.3, "stove": 8.7, "first": 8.8, "side": 8.4}
JOBS_IN = {8: JOB_STEP, 9: {"bun_in": 9.1, "bun_out": 9.2}, 10: {"ketchup": 10.1, "mustard": 10.2}, 12: {"mustard_on": 12.14, "salt": 12.5, "patty_out": 12.09, "top_in": 12.10, "top_out": 12.12, "plate": 12.05}, 13: {"top_all": 13.12, "lettuce_on": 13.15, "tomato_on": 13.16, "pickle_on": 13.17}}; JOB_STEP = {**JOB_STEP, **JOBS_IN[9], **JOBS_IN[10], **JOBS_IN[12], **JOBS_IN[13]}      # which jobs are new in which lesson. the buns also use his stove, waiting and walking brains      # first: seasoning when he has just walked up. the biggest hole in the whole lesson, so it goes before the last one. dec 28: the second side is gone, he seasons one side
def job_of(step): return {v: k for l in (12, 13) for k, v in JOBS_IN[l].items()}.get(step) if step and step > 12 else "ketchup" if step == 10.1 else "mustard" if step == 10.2 else "bun_in" if step == 9.1 else "bun_out" if step == 9.2 else "putdown" if step == 8.2 else "wait" if step == 8.3 else "side" if step == 8.4 else "season2" if step == 8.6 else "stove" if step == 8.7 else "first" if step == 8.8 else None if step is None or step > 7 else "season" if step <= 3 else "flip" if step <= 5 else "cheese"
def team():
    try: return json.loads((RUNS / "team" / "team.json").read_text())
    except (OSError, ValueError): return {}


def test(brain, lesson, n=48, seed=12345, step=None, nudge=0.):
    """Pop quiz with no practice noise. Pass = hit the goal without falling out or flipping. step = a smaller step of the lesson, None = all of it"""
    if lesson == 7:                      # three rooms side by side, one per food. if the step is about one food, all three have that one
        p = STEPS[7][step] if step else dict(asks=CHOP, level=None); a = p["asks"]
        with ThreadPoolExecutor(3) as pool: return tuple(np.mean(list(pool.map(lambda k: quiz(brain, lesson, n // 3, seed + (31 * k if len(a) == 1 else 0), a[k % len(a)], p["level"], p.get("near")), range(3))), 0))
    if lesson >= 12 and step: nudge = nudge or .1          # only 28 to 130 different starts there. without a push 200 tries were really 38, each played out five times the same (agent C found it)
    return quiz(brain, lesson, n, seed, small=STEPS[lesson][step]["level"] if step else None, nudge=nudge)


def quiz(brain, lesson, n, seed, food=None, small=None, near=None, nudge=0.):
    """nudge: a little random push on his own muscles in the first .2 s, so no two tries are the same. a big quiz repeats the same starts many times, and without it he does exactly the same thing again"""
    push = np.random.default_rng(seed)
    env = Env(n, lesson, BY_ID[lesson].get("seconds", 10), seed=seed, food=food, small=small, near=near, **(dict(threads=4) if lesson >= 12 else {}))
    if hasattr(brain, "enter"): brain.enter(env)
    ok, done, calm = np.zeros(n, bool), np.zeros(n, bool), []
    for k in range(env.T):
        with torch.no_grad():
            a = brain.dist(torch.from_numpy(env.obs())).mean.numpy()
        if nudge and k < 5: a = a + push.normal(0, nudge, a.shape).astype(a.dtype)
        _, fail, over, info = env.step(a)
        calm.append(info["calm"][~done].mean() if (~done).any() else np.nan)
        ok |= env.good() & ~done
        done |= fail | over | ok       # a try that's over is over. it used to go on, and a patty he knocked away could still finish cooking and count
        if done.all(): break
    return float(ok.mean()), float(np.nanmean(calm))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fresh", action="store_true")
    ap.add_argument("--minutes", type=float, default=0)
    ap.add_argument("--envs", type=int, default=256)
    ap.add_argument("--record-every", type=float, default=2, help="minutes between recordings")
    ap.add_argument("--threads", type=int, default=0)
    ap.add_argument("--lesson", type=int, default=0, help="test runs only: practise this lesson even if it isn't ready")
    ap.add_argument("--no-tape", action="store_true", help="don't save the practice tries. for quick tests")
    ap.add_argument("--more", type=int, default=0, help="test runs only: stop after this many more steps")
    ap.add_argument("--lapse", action="store_true", help="test runs only: record constantly, for a time lapse")
    args = ap.parse_args()
    if args.lapse and "FRANK_RUNS" not in os.environ:
        ap.error("--lapse is for a separate folder, set FRANK_RUNS first")
    if args.lesson and "FRANK_RUNS" not in os.environ:
        ap.error("--lesson is for test runs, set FRANK_RUNS to another folder first")
    if args.fresh and RUNS.exists() and any(RUNS.iterdir()):
        RUNS.rename(ROOT / f"runs_old_{time.strftime('%m%d_%H%M%S')}")
    RUNS.mkdir(exist_ok=True)
    torch.set_num_threads(args.threads or max(1, (os.cpu_count() or 2) - 1))
    brain = Brain(OBS, ACT)
    opt = torch.optim.Adam(brain.parameters(), lr=1e-3)
    lesson, steps, attempts, passed, began, since = 1, 0, 0, [], 1, 0
    if SAVE.exists():
        ck = torch.load(SAVE, weights_only=True)
        if grow(ck, brain): print("frank's brain grew", flush=True)
        brain.load_state_dict(ck["brain"]); opt.load_state_dict(ck["opt"])
        began, since = ck.get("began", 0), ck.get("since", 0)     # lesson he started, tries he had by then
        lesson, steps, attempts, passed = ck["lesson"], ck["steps"], ck["attempts"], ck["passed"]
        print(f"welcome back, lesson {lesson}, {steps:,} steps", flush=True)
        if (RUNS / "go_back.pt").exists():         # put an older brain here to go back to it once. the counts of steps and tries go on, he really did those
            ck = torch.load(RUNS / "go_back.pt", weights_only=True); grow(ck, brain); brain.load_state_dict(ck["brain"]); opt.load_state_dict(ck["opt"])
            (RUNS / "go_back.pt").rename(RUNS / "went_back.pt"); print(f"went back to his brain from {ck['steps']:,} steps", flush=True)
    if (RUNS / "passed_lesson.json").exists():          # nyla, dec 28: a whole recipe passes with 3 clean ones on camera, not with a quiz of 200. {"lesson": 8, "why": "10 clean of 20"}
        d = json.loads((RUNS / "passed_lesson.json").read_text())
        if d["lesson"] == lesson: passed.append(lesson); shutil.copy(SAVE, RUNS / f"brain_L{lesson}_passed.pt"); lesson = d.get("next", lesson + 1); print(f"passed lesson {d['lesson']}: {d['why']}", flush=True)
        (RUNS / "passed_lesson.json").rename(RUNS / f"passed_lesson_{d['lesson']}.json")
    if args.lesson: lesson = args.lesson
    if not BY_ID[lesson]["ready"] and not args.lesson:
        print(f"lesson {lesson} ({BY_ID[lesson]['title']}) isn't built yet, so frank is waiting", flush=True); return

    def save():
        tmp = SAVE.with_suffix(".tmp")
        torch.save(dict(brain=brain.state_dict(), opt=opt.state_dict(), lesson=lesson, steps=steps,
                        attempts=attempts, passed=passed, began=began, since=since), tmp)
        tmp.rename(SAVE)

    def status(**kw):
        tmp = RUNS / "status.tmp"
        tmp.write_text(json.dumps(dict(lesson=lesson, title=BY_ID[lesson]["title"], **({"job": job_of(step) or "patty"} if lesson in JOBS_IN else {}), steps=steps, attempts=attempts,
                                       passed=passed, updated=time.time(), **kw)))
        tmp.rename(RUNS / "status.json")

    def read_step():
        """which smaller step he's on. None = the whole lesson"""
        try: d = json.loads((RUNS / "step.json").read_text())
        except (OSError, ValueError): return None
        return d["step"] if d["lesson"] == lesson and d["step"] < max(STEPS.get(lesson, {0: 0})) else None      # the last step is the whole lesson

    def note(what, **kw):
        """everything about steps, best versions and going back, for the log"""
        with open(RUNS / "steps.jsonl", "a") as f: f.write(json.dumps(dict(what=what, lesson=lesson, **({"job": job_of(step) or "patty"} if lesson in JOBS_IN else {}), step=step, steps=steps, attempts=attempts, t=time.time(), **kw)) + "\n")
        print(f"  {what} {kw}", flush=True)

    def scores():
        try: return json.loads((RUNS / "best.json").read_text())
        except (OSError, ValueError): return {}

    last4 = []

    def keep_best(rate):
        """a new best has to win twice, on two different sets of tries, so luck doesn't count"""
        nonlocal low
        key, b = f"L{lesson}_step{step}" if step else f"L{lesson}", scores(); old = b.get(key, {}).get("rate", 0)
        if rate > old:
            two = (rate + test(brain, lesson, QUIZ, 777, step)[0]) / 2
            if two > old:
                shutil.copy(SAVE, RUNS / "best.tmp"); (RUNS / "best.tmp").rename(RUNS / f"brain_best_{key}.pt")
                last4.clear(); low = 0       # the lower scores on the way up don't count as getting worse
                b[key] = dict(rate=round(float(two), 3), steps=steps, attempts=attempts, t=time.time()); (RUNS / "best.json").write_text(json.dumps(b, indent=1)); note("new best", rate=round(float(two), 3), before=old)
        last4[:] = [key] + (last4[1:] + [rate])[-4:] if last4 and last4[0] == key else [key, rate]
        low = low + 1 if old and rate < old - .10 else 0; four = last4[1:]
        if low >= 3 or old and len(four) == 4 and np.mean(four) < old - .09:              # clearly worse three quizzes in a row, or on average of the last four: back to the best one, never build on a worse frank
            last4.clear()
            ck = torch.load(RUNS / f"brain_best_{key}.pt", weights_only=True); grow(ck, brain); brain.load_state_dict(ck["brain"]); opt.load_state_dict(ck["opt"])
            low = 0; note("went back to his best", rate=round(float(rate), 3), best=old); save()

    def classroom():
        try: extra = json.loads((RUNS / "extra.json").read_text())      # {"5": .25} = a quarter of the frogs practise lesson 5 again
        except (OSError, ValueError): extra = None
        if lesson in JOBS_IN and team(): extra = {"3": 0}      # his other brains are frozen, so there's nothing to review: all of them practise this one job
        elif extra and lesson > 7: extra.setdefault(str(lesson - 1), .1)      # the lesson he just passed is the one he'd forget first
        plan = {}; recorder.STEP = None
        from .grill import GrillEnv; GrillEnv.alone = lesson in JOBS_IN and bool(team())
        if lesson in STEPS and (RUNS / "step.json").exists():
            p = STEPS[lesson][step or max(STEPS[lesson])]; recorder.STEP = p if step else None; plan = dict(small=p["level"], near=p.get("near"), foods=p.get("foods"))
        return Classroom(args.envs, lesson, BY_ID[lesson].get("seconds", 10), seed=lesson, practice=.4, threads=args.threads or (6 if lesson >= 12 else None), extra=extra, **plan,
                         tape=None if args.no_tape else lambda env, n: Tape(env, n, attempts))

    def day_one():
        """first time in this lesson: loosen up a bit so he tries things, and film how bad he is at it"""
        nonlocal began, since, step
        if lesson < 12:
          with torch.no_grad(): brain.logstd.clamp_(min=-1.8 if lesson > 7 else -1.0)       # after the knife only a little. with -1.0 he went from 84 to 39% on the knife in ten minutes
        if lesson in STEPS and not args.lesson:       # a lesson in smaller steps starts at the first one
            (RUNS / "step.json").write_text(json.dumps(dict(lesson=lesson, step=next((JOB_STEP[j] for j in JOBS_IN.get(lesson, {}) if not team().get(j, {}).get("frozen")), min(STEPS[lesson]))))); step = read_step()
        recorder.save(brain, lesson, steps, attempts, "day_one", noise=.1)
        began, since = lesson, attempts; save()

    step, low, whole, last = read_step(), 0, 0., None
    try: whole = json.loads((RUNS / "progress.jsonl").read_text().splitlines()[-1])["rate"]        # his last score on the whole lesson
    except (OSError, ValueError, IndexError, KeyError): pass
    if steps and began != lesson: day_one()
    env = classroom()
    H, G, LAM = 24, .98, .95
    if lesson >= 12:          # agent C found this: small wobbles and small learning steps, bigger ones made the stacking worse
        with torch.no_grad(): brain.logstd.clamp_(max=-2.1); brain.logstd[14] = -1.2
        for g_ in opt.param_groups: g_["lr"] = float(os.environ.get("FRANK_LR", 1e-4))
    if steps == 0:
        recorder.save(brain, lesson, 0, 0, "first_ever", noise=.55)
    t0 = last_rec = time.time()
    stop_at = steps + args.more
    again_please = RUNS / "restart"            # `touch runs/restart` = please start over with the new code after the next save
    again_please.unlink(missing_ok=True)
    it, best, best_at, warned = 0, 0., steps, False
    last_live = 0.; wob = None
    early = [k for k in EARLY if k > attempts - since]
    loose = None; elder = None
    if REMEMBER and (RUNS / "remember.pt").exists() and not team():       # his own brain from when he passed the last lesson
        ck = torch.load(RUNS / "remember.pt", weights_only=True); elder = Brain(OBS, ACT); grow(ck, elder); elder.load_state_dict(ck["brain"]); print("he remembers how he did it when he passed", flush=True)
    while True:
        if (lesson, step) == (8, 8.3) and loose != step: brain.logstd.data[:12].clamp_(min=-1.4)        # waiting: his legs had so little variety that he never found out that quiet legs work
        if (lesson, step) in ((7, 4.75), (8, 4.1), (8, 6), (8, 8.2)) and loose != step: brain.logstd.data[14].clamp_(min=-.1)      # he held on so firmly that he never tried anything else. more variety in that one thing, once
        loose = step
        O, A, L, R, D, V = [], [], [], [], [], []
        for _ in range(H):
            o = torch.from_numpy(env.obs())
            with torch.no_grad():
                dist = brain.dist(o)
                if QUIET and lesson > 7 and step != 8.3:       # some of them practise with a quarter of the random wobble. with all of it the wobble does the shaking for him. with 6% he stood still and never found out that shaking is better
                    calm = torch.ones(len(o), 1); calm[:int(env.main * QUIET)] = .25; dist = torch.distributions.Normal(dist.mean, dist.stddev * calm)
                a = dist.sample()
                if HOLD > 1 and (lesson > 7 or lesson == 7 and (step or 9) >= 4.75):          # the variety in how sticky his tongue is lasts HOLD moments, not one. letting go takes about ten loose moments in a row, he never got there by luck
                    new = torch.rand(len(o)) < 1 / HOLD; wob = torch.where(new, torch.randn(len(o)), wob) if wob is not None and len(wob) == len(o) else torch.randn(len(o))
                    a[:, 14] = dist.mean[:, 14] + dist.stddev[:, 14] * wob
                L.append(dist.log_prob(a).sum(-1)); V.append(brain.value(o))
            r, fail, timeout, _ = env.step(a.numpy())
            r = torch.from_numpy(r.astype(np.float32))
            done = fail | timeout
            if (timeout & ~fail).any():      # running out of time isn't Frank's fault
                with torch.no_grad():
                    r = r + G * brain.value(torch.from_numpy(env.obs())) * torch.from_numpy(timeout & ~fail)
            env.reset(np.flatnonzero(done))
            attempts += int(done[:env.main].sum())
            O.append(o); A.append(a); R.append(r); D.append(torch.from_numpy(done).float())
        with torch.no_grad():
            nv = brain.value(torch.from_numpy(env.obs()))
        adv, g = [None] * H, torch.zeros(env.n)
        for k in reversed(range(H)):
            nxt = nv if k == H - 1 else V[k + 1]
            g = R[k] + G * nxt * (1 - D[k]) - V[k] + G * LAM * (1 - D[k]) * g
            adv[k] = g
        O, A, L, V, adv = map(torch.cat, (O, A, L, V, adv))
        was = None
        if elder is not None and lesson > 7:
            with torch.no_grad(): was = (torch.arange(env.n) >= env.main).float().repeat(H), elder.dist(O).mean
        ppo(brain, opt, O, A, L, adv, adv + V, was=was, calm=calm.repeat(H, 1) if QUIET and lesson > 7 and step != 8.3 else None)
        brain.norm.update(O)
        steps += H * env.n; it += 1
        for t in env.tapes: t.steps = steps

        if args.lapse:
            if it <= 60 or it % 3 == 0: recorder.save(brain, lesson, steps, attempts, noise=.05)
        elif early and attempts - since >= early[0]:
            due = [k for k in early if attempts - since >= k]
            early = early[len(due):]
            recorder.save(brain, lesson, steps, attempts, noise=.15); last_rec = time.time()
            if set(due) & set(TWICE): recorder.save(brain, lesson, steps, attempts, "b", seed=it, noise=.15)
        if time.time() - last_live > 15 and not args.lapse:
            recorder.live(brain, lesson, steps, attempts, seed=it); last_live = time.time()
        if it % 20 == 0:
            save()
            if args.more and steps >= stop_at: print("practised enough, saved", flush=True); return
            if again_please.exists():       # new code is ready. he's just been saved, school.sh starts him right back up
                again_please.unlink(); print("restarting with the newest code", flush=True); return
        if it % 60 == 0:
            if step:              # the smaller step gets its own quiz. it never counts as passing the lesson
                r, c = test(brain, lesson, QUIZ, step=step); note("step quiz", rate=round(float(r), 3), calm=round(float(c), 3), name=STEPS[lesson][step]["name"]); last = round(float(r), 3); status(rate=whole, calm=c, step=step, step_name=STEPS[lesson][step]["name"], step_rate=last); keep_best(r)
                job = job_of(step) if lesson in JOBS_IN and team() else None
                if job and step == JOB_STEP[job] and not team().get(job, {}).get("frozen"):       # one brain per job. this one only counts with two quizzes, the second one 1,000 more tries, every start nudged a little, and no broken rules, then it's frozen and the next job starts from the best brain for it
                    if r >= PASS_STEP and test(brain, lesson, 1000, 1000 + int(time.time()) % 100000, step, nudge=.1)[0] >= PASS_STEP:
                        from .rules import honest
                        w, clean, bad = honest(brain, lesson, 120, seed=int(time.time()) % 100000, small=STEPS[lesson][step]["level"])
                        with open(RUNS / "rules.jsonl", "a") as f: f.write(json.dumps(dict(t=time.time(), steps=steps, attempts=attempts, lesson=lesson, job=job, passed=round(float(w), 3), clean=round(float(clean), 3), ok=bool(clean >= PASS_STEP), broken=bad)) + "\n")
                        print(f"  {job}: real life rules, 120 tries: {w:.0%} right, {clean:.0%} with nothing broken", flush=True)
                        if clean >= PASS_STEP:
                            t = team(); shutil.copy(SAVE, RUNS / "team" / f"{job}.pt"); t[job] = dict(file=f"{job}.pt", rate=round(float(r), 3), clean=round(float(clean), 3), steps=steps, attempts=attempts, t=time.time(), frozen=True)
                            (RUNS / "team" / "team.tmp").write_text(json.dumps(t, indent=1)); (RUNS / "team" / "team.tmp").rename(RUNS / "team" / "team.json")
                            note("passed the job", rate=round(float(r), 3), clean=round(float(clean), 3)); tell(f"frank passed a job: {job}. {r:.0%} of 200 tries, {clean:.0%} with no broken rules. that brain is frozen now.", key=f"job-{job}")
                            nxt = next((j for j in JOBS_IN[lesson] if not t.get(j, {}).get("frozen")), None)
                            if nxt:
                                (RUNS / "step.json").write_text(json.dumps(dict(lesson=lesson, step=JOB_STEP[nxt]))); shutil.copy(RUNS / "team" / t[nxt].get("start", t[nxt]["file"]), RUNS / "go_back.pt"); print(f"next job: {nxt}", flush=True); return
                            print("every job passed. next: all of them one after another", flush=True)
                elif not job and r >= PASS_STEP and test(brain, lesson, QUIZ, 777, step)[0] >= PASS_STEP:
                    shutil.copy(SAVE, RUNS / f"brain_L{lesson}_step{step}_passed.pt"); note("passed the step", rate=round(float(r), 3), name=STEPS[lesson][step]["name"]); low = 0; status(rate=whole, calm=c, step=next_step(lesson, step), step_name=STEPS[lesson][next_step(lesson, step)]["name"], step_rate=None)
                    (RUNS / "step.json").write_text(json.dumps(dict(lesson=lesson, step=next_step(lesson, step)))); step, last = read_step(), None; env = classroom()
                if it % 180 or lesson >= 12: continue          # whole burgers take four minutes each. those get counted next to the training, not in it
            who = brain
            if lesson in JOBS_IN and team():       # the whole lesson is done by all his brains together, the one he's training included
                from .team import Team
                who = Team.from_runs(lesson=lesson)
                if job_of(step): who.brains[{"side": "cheese", "first": "season"}.get(job_of(step), job_of(step))] = brain
            rate, calm = test(who, lesson, QUIZ); whole = rate
            kept = {}
            if lesson > 3 and it % 180 == 0 and not (lesson in JOBS_IN and team()):      # does he still know the old lessons?
                with ThreadPoolExecutor(4) as pool: old = dict(zip(range(3, lesson), pool.map(lambda l: round(test(brain, l, 100, 4321)[0], 3), range(3, lesson))))
                kept = dict(kept=old[3], old=old); print("  still knows " + ", ".join(f"lesson {l}: {v:.0%}" for l, v in old.items()), flush=True)
            with open(RUNS / "progress.jsonl", "a") as f:
                f.write(json.dumps(dict(steps=steps, lesson=lesson, rate=round(rate, 3), calm=round(calm, 3),
                                        attempts=attempts, t=time.time(), quiz=QUIZ, **({"step": step} if step else {}), **kept)) + "\n")
            print(f"lesson {lesson}  {steps/1e6:5.2f}M  passes {rate:4.0%}  calm {calm:4.0%}  {(time.time()-t0)/60:.1f} min", flush=True)
            save(); status(rate=rate, calm=calm, **(dict(step=step, step_name=STEPS[lesson][step]["name"], step_rate=last) if step else {}))
            if not step: keep_best(rate)
            if "FRANK_RUNS" not in os.environ: subprocess.Popen([sys.executable, "-m", "frank.logbook"], cwd=ROOT, stdout=subprocess.DEVNULL)      # its own process, so the log always uses the newest code
            if rate > best + .03: best, best_at, warned = rate, steps, False
            passing = rate >= BY_ID[lesson]["pass_at"] and not step and not (RUNS / f"hold_{lesson}").exists()      # runs/hold_7 = something about lesson 7 isn't real yet, so he can't pass it
            if passing:            # even 200 tries can be luck, so check on 200 new ones
                again = test(who, lesson, QUIZ, seed=777)[0]
                passing = again >= BY_ID[lesson]["pass_at"]
                print(f"  second quiz, 200 new tries: {again:.0%}", flush=True)
            if passing and lesson >= 7:      # and a third one where a try only counts if nothing in it broke a real life rule, see rules.py
                from .rules import honest
                w, clean, bad = honest(who, lesson, 120, seed=int(time.time()) % 100000); passing = clean >= BY_ID[lesson]["pass_at"]
                with open(RUNS / "rules.jsonl", "a") as f: f.write(json.dumps(dict(t=time.time(), steps=steps, attempts=attempts, lesson=lesson, passed=round(float(w), 3), clean=round(float(clean), 3), ok=bool(passing), broken=bad)) + "\n")
                print(f"  real life rules, 120 tries: {w:.0%} right, {clean:.0%} right with nothing broken", flush=True)
            if passing:
                recorder.save(brain, lesson, steps, attempts, "passed")
                if args.lapse: save(); print('passed, time lapse done', flush=True); return
                passed.append(lesson); save(); shutil.copy(SAVE, RUNS / f"brain_L{lesson}_passed.pt")
                if lesson >= 7: shutil.copy(SAVE, RUNS / "remember.pt")        # this is how he does it now, see REMEMBER in brain.py
                tell(f"frank passed lesson {lesson}, {BY_ID[lesson]['title']}. took {attempts:,} tries.", key=f"passed-{lesson}")
                lesson += 1; best, best_at, warned = 0., steps, False; step, low, whole = read_step(), 0, 0.
                save(); status(rate=0, calm=calm)
                if not BY_ID[lesson]["ready"]:
                    print(f"lesson {lesson} ({BY_ID[lesson]['title']}) isn't built yet", flush=True)
                    return
                day_one(); last_rec = time.time(); early = list(EARLY)
                env = classroom()
            elif steps - best_at > 8_000_000 and not warned and lesson not in JOBS_IN:          # with one brain per job the whole recipe passes with 3 clean ones on camera, and this number says nothing about being stuck: it told nyla he was stuck on the buns after he had passed them
                warned = True
                tell(f"frank's stuck on {BY_ID[lesson]['title']}, {best:.0%} right. check box A.", True, key=f"stuck-{lesson}")
        if time.time() - last_rec > args.record_every * 60:
            recorder.save(brain, lesson, steps, attempts, seed=it, noise=.05); last_rec = time.time()
        if args.minutes and time.time() - t0 > args.minutes * 60:
            save(); print("time's up, saved", flush=True); return


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("stopped. he'll pick up from the last save.")
    except Exception as x:
        traceback.print_exc()
        tell(f"training crashed ({type(x).__name__}: {str(x)[:120]}). it'll try to restart itself.", True)
        raise SystemExit(1)
