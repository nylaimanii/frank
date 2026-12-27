"""Frank goes to school. Saves itself, records itself, moves up a lesson by itself.

  python -m frank.train                 keep going from where he left off
  python -m frank.train --fresh         new frog, knows nothing (old runs get moved, not deleted)
  python -m frank.train --minutes 10    stop after 10 minutes
"""
import argparse, json, os, time, traceback
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np
import torch
from .brain import Brain, grow, ppo
from .env import Classroom, FrankEnv, CHOP, OBS, ACT
from .lessons import BY_ID
from . import logbook, recorder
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


def test(brain, lesson, n=48, seed=12345):
    """Pop quiz with no practice noise. Pass = hit the goal without falling out or flipping."""
    if lesson == 7: 
        with ThreadPoolExecutor(3) as pool: return tuple(np.mean(list(pool.map(lambda f: quiz(brain, lesson, n // 3, seed, f), CHOP)), 0))
    return quiz(brain, lesson, n, seed)


def quiz(brain, lesson, n, seed, food=None):
    env = FrankEnv(n, lesson, BY_ID[lesson].get("seconds", 10), seed=seed, food=food)
    ok, done, calm = np.zeros(n, bool), np.zeros(n, bool), []
    for _ in range(env.T):
        with torch.no_grad():
            a = brain.dist(torch.from_numpy(env.obs())).mean.numpy()
        _, fail, _, info = env.step(a)
        calm.append(info["calm"][~done].mean() if (~done).any() else np.nan)
        ok |= env.good() & ~done
        done |= fail | ok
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
        tmp.write_text(json.dumps(dict(lesson=lesson, title=BY_ID[lesson]["title"], steps=steps, attempts=attempts,
                                       passed=passed, updated=time.time(), **kw)))
        tmp.rename(RUNS / "status.json")

    def classroom():
        try: extra = json.loads((RUNS / "extra.json").read_text())      # {"5": .25} = a quarter of the frogs practise lesson 5 again
        except (OSError, ValueError): extra = None
        return Classroom(args.envs, lesson, BY_ID[lesson].get("seconds", 10), seed=lesson, practice=.4, threads=args.threads or None, extra=extra,
                         tape=None if args.no_tape else lambda env, n: Tape(env, n, attempts))

    def day_one():
        """first time in this lesson: loosen up a bit so he tries things, and film how bad he is at it"""
        nonlocal began, since
        with torch.no_grad(): brain.logstd.clamp_(min=-1.0)
        recorder.save(brain, lesson, steps, attempts, "day_one", noise=.1)
        began, since = lesson, attempts; save()

    if steps and began != lesson: day_one()
    env = classroom()
    H, G, LAM = 24, .98, .95
    if steps == 0:
        recorder.save(brain, lesson, 0, 0, "first_ever", noise=.55)
    t0 = last_rec = time.time()
    stop_at = steps + args.more
    again_please = RUNS / "restart"            # `touch runs/restart` = please start over with the new code after the next save
    again_please.unlink(missing_ok=True)
    it, best, best_at, warned = 0, 0., steps, False
    last_live = 0.
    early = [k for k in EARLY if k > attempts - since]
    while True:
        O, A, L, R, D, V = [], [], [], [], [], []
        for _ in range(H):
            o = torch.from_numpy(env.obs())
            with torch.no_grad():
                dist = brain.dist(o); a = dist.sample()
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
        ppo(brain, opt, O, A, L, adv, adv + V)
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
            rate, calm = test(brain, lesson)
            kept = {}
            if lesson > 3 and it % 100 == 0:      # does he still know where everything is?
                kept = dict(kept=round(test(brain, 3)[0], 3)); print(f"  still knows lesson 3: {kept['kept']:.0%}", flush=True)
            with open(RUNS / "progress.jsonl", "a") as f:
                f.write(json.dumps(dict(steps=steps, lesson=lesson, rate=round(rate, 3), calm=round(calm, 3),
                                        attempts=attempts, t=time.time(), **kept)) + "\n")
            print(f"lesson {lesson}  {steps/1e6:5.2f}M  passes {rate:4.0%}  calm {calm:4.0%}  {(time.time()-t0)/60:.1f} min", flush=True)
            save(); status(rate=rate, calm=calm)
            if "FRANK_RUNS" not in os.environ: logbook.write()
            if args.more and steps >= stop_at: print("practised enough, saved", flush=True); return
            if again_please.exists():       # new code is ready. he's just been saved, school.sh starts him right back up
                again_please.unlink(); print("restarting with the newest code", flush=True); return
            if rate > best + .03: best, best_at, warned = rate, steps, False
            passing = rate >= BY_ID[lesson]["pass_at"]
            if passing and lesson > 4:            # 48 tries can be luck (that's how he passed lesson 4), so check on 200 new ones
                again = test(brain, lesson, 200, seed=777)[0]
                passing = again >= BY_ID[lesson]["pass_at"]
                print(f"  second quiz, 200 new tries: {again:.0%}", flush=True)
            if passing:
                recorder.save(brain, lesson, steps, attempts, "passed")
                if args.lapse: save(); print('passed, time lapse done', flush=True); return
                passed.append(lesson)
                tell(f"frank passed lesson {lesson}, {BY_ID[lesson]['title']}. took {attempts:,} tries.", key=f"passed-{lesson}")
                lesson += 1; best, best_at, warned = 0., steps, False
                save(); status(rate=0, calm=calm)
                if not BY_ID[lesson]["ready"]:
                    print(f"lesson {lesson} ({BY_ID[lesson]['title']}) isn't built yet", flush=True)
                    return
                day_one(); last_rec = time.time(); early = list(EARLY)
                env = classroom()
            elif steps - best_at > 8_000_000 and not warned:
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
