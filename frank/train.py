"""Frank goes to school. Saves itself, records itself, moves up a lesson by itself.

  python -m frank.train                 keep going from where he left off
  python -m frank.train --fresh         new frog, knows nothing (old runs get moved, not deleted)
  python -m frank.train --minutes 10    stop after 10 minutes
"""
import argparse, json, os, time, traceback
from pathlib import Path
import numpy as np
import torch
from .brain import Brain, ppo
from .env import FrankEnv, OBS, ACT
from .lessons import BY_ID
from . import recorder
from .notify import tell

ROOT = Path(__file__).resolve().parent.parent
RUNS = ROOT / "runs"
SAVE = RUNS / "brain.pt"


def test(brain, lesson, n=48):
    """Pop quiz with no practice noise. Pass = hit the goal without falling out or flipping."""
    env = FrankEnv(n, lesson, 10, seed=12345)
    ok, done, calm = np.zeros(n, bool), np.zeros(n, bool), []
    for _ in range(env.T):
        with torch.no_grad():
            a = brain.dist(torch.from_numpy(env.obs())).mean.numpy()
        _, fail, _, info = env.step(a)
        calm.append(info["calm"][~done].mean() if (~done).any() else np.nan)
        ok |= (env.got >= BY_ID[lesson]["goal"]) & ~done
        done |= fail | ok
        if done.all(): break
    return float(ok.mean()), float(np.nanmean(calm))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fresh", action="store_true")
    ap.add_argument("--minutes", type=float, default=0)
    ap.add_argument("--envs", type=int, default=256)
    ap.add_argument("--record-every", type=float, default=4, help="minutes between recordings")
    ap.add_argument("--threads", type=int, default=0)
    args = ap.parse_args()
    if args.fresh and RUNS.exists() and any(RUNS.iterdir()):
        RUNS.rename(ROOT / f"runs_old_{time.strftime('%m%d_%H%M%S')}")
    RUNS.mkdir(exist_ok=True)
    torch.set_num_threads(args.threads or max(1, (os.cpu_count() or 2) - 1))
    brain = Brain(OBS, ACT)
    opt = torch.optim.Adam(brain.parameters(), lr=1e-3)
    lesson, steps, attempts, passed = 1, 0, 0, []
    if SAVE.exists():
        ck = torch.load(SAVE, weights_only=True)
        brain.load_state_dict(ck["brain"]); opt.load_state_dict(ck["opt"])
        lesson, steps, attempts, passed = ck["lesson"], ck["steps"], ck["attempts"], ck["passed"]
        print(f"welcome back, lesson {lesson}, {steps:,} steps", flush=True)
    if not BY_ID[lesson]["ready"]:
        tell(f"lesson {lesson} ({BY_ID[lesson]['title']}) isn't built yet, so frank is waiting.", True); return

    def save():
        tmp = SAVE.with_suffix(".tmp")
        torch.save(dict(brain=brain.state_dict(), opt=opt.state_dict(), lesson=lesson, steps=steps,
                        attempts=attempts, passed=passed), tmp)
        tmp.rename(SAVE)

    def status(**kw):
        tmp = RUNS / "status.tmp"
        tmp.write_text(json.dumps(dict(lesson=lesson, title=BY_ID[lesson]["title"], steps=steps, attempts=attempts,
                                       passed=passed, updated=time.time(), **kw)))
        tmp.rename(RUNS / "status.json")

    env = FrankEnv(args.envs, lesson)
    env.t[:] = env.rng.integers(0, env.T, args.envs)
    H, G, LAM = 24, .98, .95
    if steps == 0:
        recorder.save(brain, lesson, 0, 0, "first_ever", noise=.55)
    t0 = last_rec = time.time()
    it, best, best_at, warned = 0, 0., steps, False
    early = [s for s in (100_000, 250_000, 500_000, 900_000, 1_500_000) if s > steps]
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
            attempts += int(done.sum())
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

        if early and steps >= early[0]:
            early.pop(0)
            recorder.save(brain, lesson, steps, attempts, noise=.15); last_rec = time.time()
        if it % 20 == 0:
            rate, calm = test(brain, lesson)
            with open(RUNS / "progress.jsonl", "a") as f:
                f.write(json.dumps(dict(steps=steps, lesson=lesson, rate=round(rate, 3), calm=round(calm, 3),
                                        attempts=attempts, t=time.time())) + "\n")
            print(f"lesson {lesson}  {steps/1e6:5.2f}M  passes {rate:4.0%}  calm {calm:4.0%}  {(time.time()-t0)/60:.1f} min", flush=True)
            save(); status(rate=rate, calm=calm)
            if rate > best + .03: best, best_at, warned = rate, steps, False
            if rate >= BY_ID[lesson]["pass_at"]:
                m = recorder.save(brain, lesson, steps, attempts, "passed")
                passed.append(lesson)
                tell(f"frank passed lesson {lesson}, {BY_ID[lesson]['title']}! took {attempts:,} tries. score {m['total']}/100")
                lesson += 1; best, best_at, warned = 0., steps, False
                save(); status(rate=0, calm=calm)
                if not BY_ID[lesson]["ready"]:
                    tell(f"lesson {lesson} ({BY_ID[lesson]['title']}) isn't built yet. tell the training agent to build it.", True)
                    return
                env = FrankEnv(args.envs, lesson, seed=lesson)
                with torch.no_grad(): brain.logstd.clamp_(min=-1.0)
                recorder.save(brain, lesson, steps, attempts, "day_one", noise=.1); last_rec = time.time()
            elif steps - best_at > 8_000_000 and not warned:
                warned = True
                tell(f"frank's been stuck on {BY_ID[lesson]['title']} at {best:.0%} for a while. ask the training agent to look.", True)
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
