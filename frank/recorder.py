"""Saves Frank's MOVEMENT, not video. Because we keep the movement, the camera
crew can film any run later from any angle, zoomed in, or in slow motion."""
import json, os, time
from pathlib import Path
import numpy as np
import mujoco
import torch
from .cooking import Food
from .env import CHOP, Env, FULL, SKIP
from .lessons import BY_ID

ROOT = Path(__file__).resolve().parent.parent
RUNS = Path(os.environ.get("FRANK_RUNS", ROOT / "runs"))   # FRANK_RUNS = somewhere else, for test runs
BODIES = ["frank", "l_thigh", "l_shin", "l_foot", "l_arm", "l_hand",
          "r_thigh", "r_shin", "r_foot", "r_arm", "r_hand"]
FPS = 50


def feelings(now, last_hit, up, calm, got, over):
    if up < .3: return "dizzy"
    if over: return "sad"
    if now - last_hit < 1.3: return "happy"
    if calm < .30: return "panic"
    if calm > .62 and got >= 2: return "smug"
    return "focus"


def cook(props, cuts=None, start=None):
    """what the stove and the food were doing in every picture, worked out from where things really were"""
    if "knob" not in props and not cuts: return []
    f, out = Food(1), []
    for k, v in (start or {}).items(): getattr(f, k)[0] = v
    pose = {k: (np.array(p["pos"]), np.array(p["quat"])) for k, p in props.items() if k != "knob"}
    q = np.array(props["knob"]["quat"]) if "knob" in props else np.tile([1., 0, 0, 0], (len(next(iter(pose.values()))[0]), 1))
    for i, a in enumerate(2 * np.arctan2(q[:, 2], q[:, 0])):
        f.step(1 / FPS, {k: (p[i:i + 1], w[i:i + 1]) for k, (p, w) in pose.items()}, knob=np.array([a]),
               cuts={k: np.array(c[i:i + 1], bool) for k, c in (cuts or {}).items()})
        out.append(f.frame())
    return out


STEP = None             # the smaller step he is on, from lessons.py. the trainer sets it, so recordings show what he is really practising


def play(brain, lesson, seconds=12, seed=0, noise=0.0):
    env = Env(1, lesson, seconds, seed=seed + 1000 * lesson, threads=1, film=True, **(dict(food=STEP["asks"][seed % len(STEP["asks"])], small=STEP["level"], near=STEP.get("near")) if STEP and lesson == 7 else dict(small=STEP["level"]) if STEP and lesson in (8, 9, 10, 11, 12, 13) else dict(food=CHOP[seed % 3]) if lesson == 7 else {}))
    if hasattr(brain, "enter"): brain.enter(env)
    d = mujoco.MjData(env.m)
    ids = [env.m.body(b).id for b in BODIES]
    foods = {f: env.m.body(f).id for f in env.food + env.hinges if any(env.m.geom_contype[g] or env.m.geom_conaffinity[g] for g in range(env.m.ngeom) if env.m.geom_bodyid[g] == env.m.body(f).id)}      # not the ones that left the kitchen
    props = {f: dict(pos=[], quat=[]) for f in foods}
    tip, tongue = env.m.body("tongue_tip").id, dict(tip=[], out=[], stuck=[])
    every = max(1, round(1 / FPS / .005))
    g = torch.Generator().manual_seed(seed)
    cuts, food = [], []
    pos, quat, feel, targets, calm, got, events = [], [], [], [], [], [], []
    over, over_at, down, last_hit, k = None, 0, 0, -9., 0
    tail = 45
    while True:
        now = env.t[0] * SKIP * .005
        o = torch.from_numpy(env.obs())
        with torch.no_grad():
            a = brain.dist(o).mean
            if noise: a = a + noise * torch.randn(a.shape, generator=g)
        a = a.numpy()
        if over in ("out", "stuck"): a = a * 0       # after a finished try his brain stays on. switched off he went limp and tipped over backwards in about half of the videos, though he had done it right
        tgt = env.target[0].copy()
        what = env.things[env.item[0]] if env.things else "spot"
        _, _, timeout, info = env.step(a)
        if not over:
            if info["hit"][0]:
                last_hit = now
                events.append(dict(t=round(now, 2), type="reached", reward=int(env.bonus[0]), what=what, x=round(float(tgt[0]), 3), y=round(float(tgt[1]), 3)))
            down = down + 1 if info["up"][0] < .3 else 0
            if down == 1: events.append(dict(t=round(now, 2), type="flipped"))
            if info["out"][0]: over = "out"
            elif down > 60: over = "stuck"
            elif timeout[0]: over = "time"
            if over:
                over_at = k
                events.append(dict(t=round(now, 2), type=over))
        for j in range(every - 1, SKIP, every):
            mujoco.mj_setState(env.m, d, env.frames[0, j], FULL)
            mujoco.mj_kinematics(env.m, d)
            if env.long: food.append(env.fd.frame())
            if env.cutting: cuts.append(env.broken()[0].tolist())
            pos.append(d.xpos[ids].round(4).tolist())
            quat.append(d.xquat[ids].round(4).tolist())
            for f, b in foods.items():
                props[f]["pos"].append(d.xpos[b].round(4).tolist()); props[f]["quat"].append(d.xquat[b].round(4).tolist())
            tongue["tip"].append(d.xpos[tip].round(4).tolist()); tongue["out"].append(round(float(d.qpos[20]), 3))
            tongue["stuck"].append(int(env.held[0] > 0))
            bad_end = over and not (over == "time" and env.good()[0])
            feel.append("happy" if over and not bad_end else
                        feelings(now, last_hit, float(info["up"][0]), float(env.calm[0]), int(env.got[0]), bad_end))
            targets.append(tgt.round(3).tolist()); calm.append(round(float(env.calm[0]) * 100)); got.append(int(env.got[0]))
        k += 1
        if over and k > over_at + tail: break
    z = np.array([p[0][2] for p in pos])
    return dict(pos=pos, quat=quat, feel=feel, target=targets, calm=calm, got=got, events=events, props=props, tongue=tongue,
                cuts={env.cutting: cuts} if cuts else None, food=food, good=bool(env.good()[0]), end=over, air=round(float(z.max()), 2))


def grade(run, lesson):
    """The scorecard shown on the side of the video, 0-100 each."""
    L = BY_ID[lesson]
    flips = sum(e["type"] == "flipped" for e in run["events"])
    card = {
        "found it": min(100, 100 if run["good"] else round(100 * run["got"][-1] / L["goal"])),
        "stayed in": 0 if run["end"] == "out" else 100,
        "on his feet": max(0, 100 - 50 * flips),
        "calm": round(float(np.mean(run["calm"]))),
    }
    card_total = round(.4 * card["found it"] + .2 * card["stayed in"] + .15 * card["on his feet"] + .25 * card["calm"])
    return card, card_total


def silly(run):
    """How funny is this clip? Used to find the best fails for you."""
    s = 0
    s += 30 * sum(e["type"] == "flipped" for e in run["events"])
    s += 25 * (run["end"] == "out") + 20 * (run["end"] == "stuck")
    s += max(0, run["air"] - .35) * 120
    s += max(0, 45 - np.mean(run["calm"])) * .8
    return round(float(min(100, s)))


def _write(name, meta, run):
    tmp, food = RUNS / f"{name}.tmp", run["food"] or cook(run["props"], run["cuts"])
    tmp.write_text(json.dumps(dict(meta=meta, fps=FPS, bodies=BODIES, **{k: run[k] for k in
                   ("pos", "quat", "feel", "target", "calm", "got", "tongue")}, **({"props": run["props"]} if run["props"] else {}), **({"food": food} if food else {})), separators=(",", ":")))
    tmp.rename(RUNS / f"{name}.json")


def _meta(run, lesson, steps, attempt, tag, rid):
    card, total = grade(run, lesson)
    return dict(id=rid, lesson=lesson, title=BY_ID[lesson]["title"], **({"step": STEP["name"]} if STEP and lesson in (7, 8, 9, 10, 11, 12, 13) else {}), steps=steps, attempt=attempt, tag=tag,
                card=card, total=total, silly=silly(run), end=run["end"], seconds=round(len(run["pos"]) / FPS, 1),
                made=time.time(), events=run["events"])


def live(brain, lesson, steps, attempt, seed=0):
    """what he's like right now, for the page. overwritten all the time, not in the index"""
    run = play(brain, lesson, 6, seed, .05)
    _write("live", _meta(run, lesson, steps, attempt, "live", f"L{lesson:02d}_{steps:010d}_live"), run)


def save(brain, lesson, steps, attempt, tag="", seed=0, noise=0.0, seconds=0):
    RUNS.mkdir(exist_ok=True)
    seconds = seconds or max(12, BY_ID[lesson].get("seconds", 10))
    # the "passed" clip shows a run where he really passed. every other clip is just whatever happened
    tries = [play(brain, lesson, seconds, seed + k, noise) for k in range(6 if tag == "passed" else 1)]
    run = max(tries, key=lambda r: grade(r, lesson)[1])
    rid = f"L{lesson:02d}_{steps:010d}" + (f"_{tag}" if tag else "")
    meta = _meta(run, lesson, steps, attempt, tag, rid)
    _write(rid, meta, run)
    with open(RUNS / "index.jsonl", "a") as f:
        f.write(json.dumps(meta) + "\n")
    return meta
