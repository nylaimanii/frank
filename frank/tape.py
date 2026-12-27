"""Saves Frank's REAL practice tries while he trains, with their exact try numbers. For the time lapses.

Every one of the first 500 tries of a lesson, then 1 in 10. Only his joint angles are kept, about 3 KB a second, so nothing
has to be thrown away and there are always extra ones around a turning point, even though we only find those out later.

  runs/tries/L05.bin, L05.jsonl           the real frank
  runs/tries/second/L01.bin, L01.jsonl    the second frank. never mix the two in one time lapse

  python -m frank.tape pick 5             about 1,000 try numbers: first 500, an even sample, extra around turning points
  python -m frank.tape pick 1 --second
  python -m frank.tape open 1 349 --second --to some/folder      turns tries into normal run files the stage can play

From python: pick(5), index(5), expand(5, 349) and expand(1, 349, second=True).

A try ends the moment he flips over, leaves the floor, runs out of time or finishes. That's when practice starts him over,
so there's nothing after it. eased=True means that try started close to the goal, to practise the hard part.
"""
import argparse, json, os, shutil, threading, time, zlib
from pathlib import Path
import numpy as np

RUNS = Path(os.environ.get("FRANK_RUNS", Path(__file__).resolve().parent.parent / "runs"))
WHO = os.environ.get("FRANK_WHO", "frank")
FIRST, EVERY, UNIT, FPS = 500, 10, 2e-4, 50
KEEP_FREE = 15e9                       # stop saving tries when the disk has less than this left
PICK = (3, 7)                          # which of the 8 physics steps per decision. 50 pictures a second


def folder(second=False): return RUNS / "tries" / ("second" if second else "")


class Tape:
    def __init__(self, env, lesson, count):
        """env: today's lesson. count: tries finished so far, over all lessons"""
        self.env, self.lesson, self.tally, self.first, self.lock = env, lesson, [count], None, threading.Lock()
        self.dir = folder(); self.dir.mkdir(parents=True, exist_ok=True)
        self.bin, self.idx = self.dir / f"L{lesson:02d}.bin", self.dir / f"L{lesson:02d}.jsonl"
        if self.idx.exists():          # picked up from a save: tries after that save get redone, so forget them
            old = [l for l in self.idx.read_text().splitlines() if l.endswith("}")]
            keep = [l for l in old if json.loads(l)["try"] <= count]
            if keep: self.first = json.loads(keep[0])["lesson_start"]
            if len(keep) < len(old): self.idx.write_text("".join(l + "\n" for l in keep))
        self.first = count if self.first is None else self.first
        n, self.steps, self.started = env.n, 0, 0
        self.q = np.zeros((n, env.T + 2, 2, env.nq), np.int16)
        self.a = np.zeros((n, env.T + 2, 8), np.float32)
        self.food0 = {}
        self.k, self.on, self.ok = np.zeros(n, int), np.zeros(n, bool), True
        self.begin(np.arange(n))

    @property
    def count(self): return self.tally[0]

    def share(self, other): self.tally, self.lock = other.tally, other.lock        # lesson 7 has one room per food, but one count of tries

    def begin(self, i):
        self.k[i] = 0
        if self.env.long:
            for x in i: self.food0[int(x)] = self.env.food_now(x)
        early = self.count - self.first < FIRST
        num = self.started + np.arange(len(i)); self.started += len(i)
        self.on[i] = self.ok & (early | (num % EVERY == 0))

    def step(self, act):
        e = self.env; tgt, item, hits = e.target.copy(), e.item.copy(), e.got.copy()
        out = e.step(act); _, fail, timeout, info = out
        i = np.flatnonzero(self.on)
        if len(i):
            k = self.k[i]
            self.q[i, k] = np.clip(np.nan_to_num(e.frames[i][:, PICK, 1:1 + e.nq]) / UNIT, -32767, 32767).round()
            hot = e.broken() @ (2. ** np.arange(len(e.half) - 1)) if e.cutting else e.job if e.long else e.open_now() if getattr(e, "opening", False) else np.zeros(e.n)
            self.a[i, k] = np.stack([tgt[:, 0], tgt[:, 1], e.calm, e.got, info["up"], item, e.held, hot], 1)[i]
            self.k[i] += 1
        done = np.flatnonzero(fail | timeout)
        with self.lock:                      # one try number each, also when the rooms run side by side
            for j, x in enumerate(done):
                if self.on[x]: self.save(x, self.count + j + 1, "out" if info["out"][x] else "flipped" if fail[x] else "time")
            self.tally[0] += len(done)
        if len(done) and self.ok and shutil.disk_usage(self.dir).free < KEEP_FREE:
            self.ok = False; print("disk is getting full, not saving practice tries for now", flush=True)
        return out

    def save(self, x, number, end):
        e, k = self.env, int(self.k[x])
        if k < 1: return
        a = self.a[x, :k]; got = a[:, 3]; up = np.flatnonzero(np.diff(got, prepend=0) > 0)
        blob = zlib.compress(np.diff(self.q[x, :k].reshape(2 * k, -1), axis=0, prepend=0).astype(np.int16).tobytes() + a.astype(np.float16).tobytes(), 4)
        with open(self.bin, "ab") as f: at = f.tell(); f.write(blob)
        touch = np.flatnonzero(a[:, 6] > 0)
        m = {"try": int(number), "in_lesson": int(number - self.first), "lesson": self.lesson, "who": WHO, "end": end, "got": int(got[-1]),
             "seconds": round(2 * k / FPS, 2), "hits": [round(2 * h / FPS, 2) for h in up.tolist()],
             "touch": round(2 * int(touch[0]) / FPS, 2) if len(touch) else None, "open": round(float(a[:, 7].max()), 2), "calm": round(float(a[:, 2].mean()), 2),
             "eased": bool(e.eased[x]), "steps": int(self.steps), "t": round(time.time(), 1), "lesson_start": int(self.first),
             **({"food": e.cutting, "cuts": bin(int(a[-1, 7])).count("1"), "level": int(e.level[x]), "good": bool(e.slices()[x] >= e.need), "open": None} if e.cutting else {"level": int(e.level[x]), "good": bool(e.good_[x]), "open": None, "food0": self.food0[int(x)], "end_food": e.food_now(x)} if e.long else {}), "at": at, "size": len(blob), "k": k, "nq": int(e.nq)}
        with open(self.idx, "a") as f: f.write(json.dumps(m) + "\n")


# ---- reading them back
def index(lesson, second=False):
    try: return [json.loads(l) for l in (folder(second) / f"L{lesson:02d}.jsonl").read_text().splitlines()]
    except OSError: return []


def pick(lesson, second=False, even=500, around=25):
    """the tries for a time lapse, in order. adds `why`: first 500, even sample or near a turning point"""
    r = index(lesson, second)
    if not r: return []
    from . import logbook
    doc = logbook.build(folder(True) if second else logbook.RUNS)
    turns = [p["tries"] for l in doc["lessons"] if l["id"] == lesson for p in l["points"]]
    late = [m for m in r if m["in_lesson"] > FIRST]
    take = {m["try"]: "first 500" for m in r if m["in_lesson"] <= FIRST}
    if late:
        num = np.array([m["try"] for m in late])
        for w in np.linspace(num[0], num[-1], min(even, len(late))): take.setdefault(late[int(np.abs(num - w).argmin())]["try"], "even sample")
        for t in turns:
            for j in np.argsort(np.abs(num - t))[:around]: take.setdefault(late[int(j)]["try"], "near a turning point")
    return [dict(m, why=take[m["try"]]) for m in r if m["try"] in take]


_models = {}
def expand(lesson, number, second=False):
    """one practice try as a normal run file (same keys as runs/*.json)"""
    import mujoco
    from .env import Env, quat_axes
    from .recorder import BODIES, cook, feelings
    m = next((m for m in index(lesson, second) if m["try"] == number), None)
    if m is None: raise KeyError(f"try {number} of lesson {lesson} wasn't saved")
    with open(folder(second) / f"L{lesson:02d}.bin", "rb") as f: f.seek(m["at"]); raw = zlib.decompress(f.read(m["size"]))
    k, nq = m["k"], m["nq"]; cut = 2 * k * nq * 2
    q = np.cumsum(np.frombuffer(raw[:cut], np.int16).reshape(2 * k, nq), axis=0, dtype=np.int16) * UNIT
    a = np.frombuffer(raw[cut:], np.float16).reshape(k, 8).astype(float)
    key = lesson, m.get("food")
    if key not in _models: e = Env(1, lesson, threads=1, food=key[1]); _models[key] = e, mujoco.MjData(e.m)
    e, d = _models[key]; M = e.m
    assert M.nq == nq, "his body changed since this was saved"
    ids = [M.body(b).id for b in BODIES]; loose = {f: M.body(f).id for f in e.food + getattr(e, "hinges", [])}; tip = M.body("tongue_tip").id
    R = {n: [] for n in ("pos", "quat", "feel", "target", "calm", "got")}; props = {f: dict(pos=[], quat=[]) for f in loose}; T = dict(tip=[], out=[], stuck=[])
    last, was = -9., 0
    for j in range(2 * k):
        x, now = a[j // 2], j / FPS
        if x[3] > was: last, was = now, x[3]
        d.qpos[:] = q[j]; mujoco.mj_kinematics(M, d)
        R["pos"].append(d.xpos[ids].round(4).tolist()); R["quat"].append(d.xquat[ids].round(4).tolist())
        R["feel"].append(feelings(now, last, x[4], x[2], x[3], False)); R["target"].append([round(x[0], 3), round(x[1], 3)])
        R["calm"].append(round(100 * x[2])); R["got"].append(int(x[3]))
        for f, b in loose.items(): props[f]["pos"].append(d.xpos[b].round(4).tolist()); props[f]["quat"].append(d.xquat[b].round(4).tolist())
        T["tip"].append(d.xpos[tip].round(4).tolist()); T["out"].append(round(float(q[j, 20]), 3)); T["stuck"].append(int(x[6] > 0))
    food = cook(props, {key[1]: (a[np.arange(2 * k) // 2, 7].astype(int)[:, None] >> np.arange(len(e.half) - 1)) & 1} if e.cutting else None, m.get("food0"))
    name = f"P{'2' if second else '1'}_L{lesson:02d}_{number:07d}"
    meta = dict(id=name, lesson=lesson, attempt=number, tag="practice", who=m["who"], end=m["end"], seconds=m["seconds"], eased=m["eased"], steps=m["steps"],
                events=[dict(t=h, type="reached") for h in m["hits"]] + ([dict(t=m["seconds"], type=m["end"])]))
    return dict(meta=meta, fps=FPS, bodies=BODIES, **R, tongue=T, **({"props": props} if props else {}), **({"food": food} if food else {}))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("do", choices=["pick", "open"]); ap.add_argument("lesson", type=int); ap.add_argument("tries", type=int, nargs="*")
    ap.add_argument("--second", action="store_true"); ap.add_argument("--to", default=".")
    o = ap.parse_args()
    if o.do == "pick":
        for m in pick(o.lesson, o.second): print(json.dumps({k: m[k] for k in ("try", "in_lesson", "why", "who", "end", "got", "seconds", "hits", "touch", "open", "eased")}))
    for t in o.tries if o.do == "open" else []:
        r = expand(o.lesson, t, o.second); p = Path(o.to); p.mkdir(parents=True, exist_ok=True)
        (p / f"{r['meta']['id']}.json").write_text(json.dumps(r, separators=(",", ":"))); print(p / f"{r['meta']['id']}.json")
