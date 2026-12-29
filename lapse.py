"""The saved tries as numbers, fast: where he is, how he's tilted, and what happens when. timelapse.py picks from these."""
import json, zlib
import numpy as np
import fails
from frank import tape
from frank.env import quat_axes

HZ = 50
PAD = 20                                     # a practice try stops the instant he turns the stove on. hold that instant so the flame has time to come up
pad = lambda L, m: L == 6 and m["end"] == "time" and any(h > .2 for h in m["hits"])


def project(cam, p):
    """Where a point lands on the screen. x and y go from -1 to 1 inside the picture."""
    e, a = np.array(cam["pos"], float), np.array(cam["at"], float); f = a - e; f /= np.linalg.norm(f); r = np.cross(f, [0, 0, 1]); r /= np.linalg.norm(r); u = np.cross(r, f)
    d = np.asarray(p, float) - e; z = np.maximum(d @ f, .05); k = 1 / np.tan(np.radians(cam["fov"] / 2)); return np.stack([d @ r / z * k * 9 / 16, d @ u / z * k], -1)


def shape(pos, quat, cam):
    ax = np.asarray(quat_axes(np.asarray(quat, float))); return pos, ax


def one(m, raw):
    k, nq = m["k"], m["nq"]; cut = 2 * k * nq * 2; q = np.cumsum(np.frombuffer(raw[:cut], np.int16).reshape(2 * k, nq), axis=0, dtype=np.int16) * tape.UNIT
    a = np.frombuffer(raw[cut:], np.float16).reshape(k, 8).astype(float); return q[:, :3], q[:, 3:7] / np.maximum(np.linalg.norm(q[:, 3:7], axis=1, keepdims=True), 1e-6), a


KNIFE_FULL = 1227638                          # from here on he practises the whole knife test, starting from the floor
MUSTARD_ON = 6882700                         # the burger: from about here on he practises the mustard, before that the patty onto the bun
HELD = (5, 6, 9)                             # knife steps where the food is already on his tongue when it starts
def got_it(m):
    """The patty and bun steps: a practice try ends the moment he has done the step."""
    return bool(m.get("good")) or m["end"] == "time" and bool(m["hits"]) and m["hits"][-1] >= m["seconds"] - .09


def look_of(m):
    """What is in the pan when it starts, so the ones that look alike can go together."""
    f = m.get("food0") or {}
    if m["lesson"] == 8: return "cooked" if max(f.get("patty", [0])) > .55 else "raw"
    if m["lesson"] == 10: return "mustard" if any(f.get("sauced", [[0]])[0]) else "ketchup"
    if m["lesson"] == 12: return "mustard" if m["try"] >= MUSTARD_ON else "patty"
    if m["lesson"] == 9: return "one done" if f.get("toast", [0])[0] >= .6 else "new"
    return m.get("food")


MANY = 12000                                 # more than this don't fit in memory, so every few of them, evenly


def knife_rows():
    """The knife tries that can go in: from the floor at first and at the end, next to the knife in the small steps between."""
    rows = [m for m in tape.index(7) if m["seconds"] >= .3 and m.get("level") not in HELD]; full = max((m["try"] for m in rows if not m["eased"] and not m.get("level")), default=0)
    return [m for m in rows if not m["eased"] or full <= m["try"] <= KNIFE_FULL]


def practice(L, second, keep=()):
    """Every saved practice try of a lesson. keep = tries that must be in there."""
    out = []
    with open(tape.folder(second) / f"L{L:02d}.bin", "rb") as f:
        rows = knife_rows() if L == 7 else tape.index(L, second); full = max((m["try"] for m in rows if not m["eased"] and not m.get("level")), default=0)
        if len(rows) > MANY: n = len(rows) / MANY; pick = {int(i * n) for i in range(MANY)}; rows = [m for i, m in enumerate(rows) if i in pick or m["try"] in keep]
        for m in rows:                                                       # tries with an easier start stay out, unless every try from then on has one
            if L != 7 and m["eased"] and m["try"] < full or m["seconds"] < .3: continue
            f.seek(m["at"])
            try: p, q, a = one(m, zlib.decompress(f.read(m["size"])))
            except (zlib.error, ValueError): continue
            if pad(L, m): p, q = np.concatenate([p, np.repeat(p[-1:], PAD, 0)]), np.concatenate([q, np.repeat(q[-1:], PAD, 0)])
            out.append(dict(id=f"lapse/P{2 if second else 1}_L{L:02d}_{m['try']:07d}", lesson=L, attempt=m["try"], pos=p, quat=q, seconds=len(p) / HZ, end=m["end"], hits=[h for h in m["hits"] if h > .2], got=m["got"], good=got_it(m) if L >= 8 else m.get("good"), food=look_of(m), tape=True))
    return out


def recorded(L, second):
    out = []
    for m in fails.index(lapse=second):
        if m["lesson"] != L: continue
        r = fails.load(m["id"]); ev = m["events"]; bad = next((e["type"] for e in ev if e["type"] in ("flipped", "out")), "time")
        out.append(dict(id=m["id"], lesson=L, attempt=max(1, m["attempt"]), pos=np.array(r["pos"])[:, 0], quat=np.array(r["quat"])[:, 0], seconds=len(r["pos"]) / HZ, end=bad, hits=[e["t"] for e in ev if e["type"] == "reached"], got=sum(e["type"] == "reached" for e in ev), tape=False,
                        bad=next((e["t"] for e in ev if e["type"] in ("flipped", "out")), None)))
    return out


MOUTH = np.array([.205, 0, .035])           # where his mouth is, seen from his body
SIZE = dict(bottom=(.064, .012), top=(.064, .023), patty=(.062, .014))      # how wide and how thick, half


def through(r):
    """How long his tongue goes through a bun or the patty in a run, in seconds. That was a bug, so those tries stay out."""
    T, O, P, Q = np.array(r["tongue"]["tip"]), np.array(r["tongue"]["out"]), np.array(r["pos"])[:, 0], np.array(r["quat"])[:, 0]; n = min(len(T), len(P)); T, O, P, Q = T[:n], O[:n], P[:n], Q[:n]
    turn = lambda q, v, s=1: v + 2 * np.cross(s * q[:, 1:], np.cross(s * q[:, 1:], v) + q[:, :1] * v)
    M = P + turn(Q, np.tile(MOUTH, (n, 1))); worst = 0.
    for k, (wide, thick) in SIZE.items():
        if k not in r["props"]: continue
        p, q = np.array(r["props"][k]["pos"])[:n], np.array(r["props"][k]["quat"])[:n]; a, b = turn(q, M - p, -1), turn(q, T - p, -1); d = b[:, 2] - a[:, 2]; t = -a[:, 2] / np.where(np.abs(d) < 1e-6, 1e-6, d); x = a + (b - a) * t[:, None]
        worst = max(worst, float(((t > 0) & (t < 1) & (np.hypot(x[:, 0], x[:, 1]) < wide - .01) & (O > .01) & (np.abs(b[:, 2]) - thick > .004)).sum() / HZ))
    return worst


CAMS = {1: dict(pos=[.3, -2.3, .6], at=[.3, 0, .12], fov=33), 2: dict(pos=[-.8, -2.9, .8], at=[-.6, -.4, .1], fov=31), 3: dict(pos=[.1, -2.8, .75], at=[.1, .1, .15], fov=27), 4: dict(pos=[0, -2.5, .8], at=[0, -.15, .1], fov=31),
        5: dict(pos=[.6, 1.25, 1.2], at=[-.95, .2, .2], fov=48, far=2.4), 6: dict(pos=[-.8, .45, 1.22], at=[.35, .3, .3], fov=42), 7: dict(pos=[-1.65, 1.14, 1.29], at=[-0.91, 0.4, 0.35], fov=31, face=.25), 8: dict(pos=[.12, 2.0, 1.42], at=[.25, .62, .43], fov=22, face=.1), 9: dict(pos=[.98, 1.85, 1.42], at=[.53, .56, .45], fov=28, face=.1), 10: dict(pos=[-.22, 1.75, 1.95], at=[-.27, .65, .42], fov=32, face=.1), 12: dict(pos=[-.04, 1.9, 1.7], at=[-.05, .6, .47], fov=25, face=.1), "journey": dict(pos=[-1.35, 1.35, 1.5], at=[-.36, .22, .1], fov=46, far=2.65)}


def look(m, cam):
    """Adds, for every instant of a try: where he is on the screen, which way he faces, how upright he is."""
    if m.get("cam") is cam: return m
    fwd, _, up = quat_axes(m["quat"]); s = project(cam, m["pos"]); to = np.array(cam["pos"]) - m["pos"]; to[:, 2] = 0; to /= np.maximum(np.linalg.norm(to, axis=1, keepdims=True), 1e-6)
    dist = np.linalg.norm(np.array(cam["pos"]) - m["pos"], axis=1)
    m.update(cam=cam, s=s, fwd=fwd, up=up[:, 2], face=(fwd * to).sum(1), seen=(np.abs(s[:, 0]) < .86) & (np.abs(s[:, 1]) < .8) & (dist > .9) & (dist < cam.get("far", 99))); return m
