"""The fail finder. Reads a saved run's movement and finds the moments worth filming.

  python fails.py                 the best ones from every run, with scores
  python fails.py --id L01_...    one run, as json (film.mjs uses this)

Every moment is something that really happened in training. Nothing here changes a run.
Scores are 0 to 100: clear (can you tell what he was trying to do), surprise (was it going well), last (is the last second good).
"""
import argparse, json
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parent
RUNS = ROOT / "runs"
REACH, EDGE_X, EDGE_Y, BODY = .24, 2.72, -1.2, .4        # same numbers as env.py and the floor in body.py
RARE = dict(flip=0, fall=14, slide=24, saved=16, miss=10, early=20, stuck=14, wrong=12, launch=8)


def load(rid):
    return json.loads((RUNS / f"{rid}.json").read_text())


def index(lapse=False):
    """Every recorded run, oldest first. If a run was recorded twice the newest wins.
    L01_timelapse_ runs come from a second frog trained only for the time lapse, so they stay out unless you ask."""
    out = {}
    p = RUNS / "index.jsonl"
    for l in p.read_text().splitlines() if p.exists() else []:
        try: m = json.loads(l)
        except ValueError: continue
        if (RUNS / f"{m['id']}.json").exists(): out[m["id"]] = m
    out = {k: m for k, m in out.items() if ("_timelapse_" in k) == lapse}
    if lapse:                                                   # these can be there before they're in the index
        for f in RUNS.glob("*_timelapse_*.json"):
            if f.stem not in out: out[f.stem] = json.loads(f.read_text())["meta"]
    return sorted(out.values(), key=lambda m: (m["steps"], m["lesson"], m["made"]))


def signals(run):
    F, p, q = run["fps"], np.array(run["pos"], float), np.array(run["quat"], float)
    b, r = p[:, 0], q[:, 0]
    s = dict(F=F, n=len(b), pos=b, up=1 - 2 * (r[:, 1] ** 2 + r[:, 2] ** 2), feel=run["feel"], got=np.array(run["got"]), calm=np.array(run["calm"], float))
    s["tgt"] = np.array(run["target"], float)
    s["dist"] = np.linalg.norm(s["tgt"] - b[:, :2], axis=1)
    k = max(1, F // 5)                                          # speeds over 0.2 s, so a wobble doesn't count
    v = np.zeros((len(b), 3)); v[k:] = (b[k:] - b[:-k]) * F / k; v[:k] = v[min(k, len(b) - 1)]
    s["v"] = v; s["speed"] = np.linalg.norm(v[:, :2], axis=1)
    limbs = p[:, 1:] - p[:, :1]; w = np.zeros(len(b)); w[1:] = np.linalg.norm(np.diff(limbs, axis=0), axis=2).mean(1) * F
    s["busy"] = np.convolve(w, np.ones(F) / F, "same")          # how hard his arms and legs are working
    off = np.flatnonzero(b[:, 2] < 0); s["fell"] = int(off[0]) if len(off) else None
    ev = {e["type"]: round(e["t"] * F) for e in run["meta"]["events"] if e["type"] in ("time", "out", "stuck")}
    s["stop"] = min([len(b), *ev.values()])                     # after this he's been switched off, so it isn't him failing
    s["new"] = np.r_[True, np.any(np.diff(s["tgt"], axis=0) != 0, axis=1)]
    return s


def way(run, i):
    """Which way he's tipping at frame i, from how his nose and his side point."""
    w, x, y, z = run["quat"][i][0]; nose, side = 2 * (x * z - w * y), 2 * (y * z + w * x)
    return " sideways" if abs(side) > 1.7 * abs(nose) else "" if abs(nose) < 1.7 * abs(side) else " backward" if nose > 0 else " forward"      # only when it's clear


def find(run):
    s, m = signals(run), run["meta"]; F, n, stop = s["F"], s["n"], s["stop"]; b, up, d = s["pos"], s["up"], s["dist"]
    out = []
    sec = lambda i: round(i / F, 2)

    def add(kind, i, facts, size=.5, before=2.2, after=2.0):
        """i = the frame it goes wrong. size = 0..1, how big it is."""
        a, z = max(0, i - round(before * F)), min(n - 1, i + round(after * F))
        lead, tail = (i - a) / F, (z - i) / F
        hits = np.flatnonzero(np.diff(s["got"][max(0, i - 2 * F):i + 1]) > 0)
        good = s["feel"][max(0, i - F // 4)] in ("happy", "smug")
        others = sum(1 for e in run["meta"]["events"] if e["type"] == "reached" and i < e["t"] * F < z)
        clear = 45 * size + 25 * min(1, lead / 1.2) + 20 * (d[max(0, i - F // 2)] < 1.6) + 10 * (others == 0)
        shock = 25 + RARE[kind] + 20 * bool(len(hits)) + 15 * good + 10 * (s["calm"][i] > 60) + 10 * min(1, m["steps"] / 5e6)
        end = slice(max(i + 1, z - F), z + 1); still = float(np.mean(s["busy"][end])) if z > i + 1 else 9
        gone = s["fell"] is not None and z > s["fell"] + F // 2
        last = 100 * min(1, tail / 1.5) * (.95 if gone else .35 + .35 * (np.mean(up[end]) < 0) + .3 * max(0, 1 - still / 1.2))
        c, u, l = (round(float(min(100, max(0, x)))) for x in (clear, shock, last))
        out.append(dict(run=m["id"], lesson=m["lesson"], attempt=max(1, m["attempt"]), kind=kind, t=sec(i), **{"from": sec(a)}, to=sec(z),
                        score=round(.35 * c + .35 * u + .3 * l), clear=c, surprise=u, last=l, facts=facts))

    # upside down
    down = up < .1; i = 1
    while i < stop:
        if down[i] and not down[i - 1]:
            back = np.flatnonzero(up[i:] > .7); rec = back[0] / F if len(back) else None
            low = float(up[i:i + F].min())
            if low < -.2:
                took = f"back on his feet {rec:.1f} s later" if rec is not None else "doesn't get back up"
                add("flip", i, f"tips over{way(run, i)}, {i / F:.1f} s in, {took}", size=min(1, .4 - low * .6), after=2.4 if rec is None else min(3.5, rec + 1))
                i += round((rec or 99) * F); continue
        i += 1
    # off the edge of the kitchen
    if s["fell"] is not None:
        f = s["fell"]; pre = s["speed"][max(0, f - F):f]; slow = float(np.median(pre)) < .45 and up[max(0, f - F // 2)] > .3
        side = "right side" if b[f, 0] > EDGE_X - .1 else "left side" if b[f, 0] < -EDGE_X + .1 else "front"
        o = f
        while o > 1 and b[o, 2] < b[o - 1, 2] and o > f - F // 2: o -= 1
        add("slide" if slow else "fall", o, f"goes off the {side} of the kitchen, {o / F:.1f} s in" + (", slowly" if slow else ""), size=1, before=1.8, after=2.2)
    # nearly off the edge, and gets away with it
    gap = np.minimum(EDGE_X - np.abs(b[:, 0]), b[:, 1] - EDGE_Y); lim = s["fell"] or stop
    near = np.flatnonzero((gap[:lim] < .13) & (up[:lim] > 0))
    for g in np.split(near, np.flatnonzero(np.diff(near) > F) + 1) if len(near) else []:
        i = int(g[np.argmin(gap[g])])
        if i + F < lim and gap[i + F // 2:i + 2 * F].max() > .25: add("saved", i, f"gets {max(0, gap[i]) / BODY:.1f} body lengths from the edge, stays on", size=.55 + (.13 - gap[i]))
    # each target gets its own look
    starts = [*np.flatnonzero(s["new"][:stop]), stop]
    for a, z in zip(starts, starts[1:]):
        if z - a < F: continue
        hit = z < stop and s["got"][min(n - 1, z)] > s["got"][a]
        seg = d[a:z]
        # close, then away again
        i = a + int(np.argmin(seg[:-F // 2])) if z - a > F else a
        lo = d[i]
        if up[i] > .4 and i > a + F // 3 and REACH < lo < REACH + .14 and d[i:z].max() - lo > .3:
            add("miss", i, f"stops {(lo - REACH) / BODY:.1f} body lengths short of the target, then moves away" + (", gets it later" if hit else ""), size=min(1, .4 + (d[i:z].max() - lo)))
        # away from the target, upright, at speed
        w = round(1.2 * F); i = a + F // 3; best = (0, None)
        while i + w < z:
            gain = d[i + w] - d[i]
            if gain > .28 and up[i:i + w].min() > .4 and s["v"][i:i + w, 2].max() < 1.6 and np.linalg.norm(b[i + w, :2] - b[i, :2]) > .3: best = max(best, (float(gain), i), key=lambda x: x[0])
            i += 5
        if best[1] is not None: add("wrong", best[1] + F // 2, f"moves {best[0] / BODY:.1f} body lengths away from the target, upright the whole time", size=min(1, .3 + best[0]))
        # working hard, going nowhere
        w = round(2 * F); best = (0, None)
        for i in range(a, z - w, 5):
            if np.ptp(b[i:i + w, :2], axis=0).max() < .14 and up[i:i + w].min() > .5 and d[i] > .4: best = max(best, (float(s["busy"][i:i + w].mean()), i), key=lambda x: x[0])
        if best[1] is not None and best[0] > .15: add("stuck", best[1] + w // 2, "stays on the same spot for 2 s with his legs moving", size=.5, before=1.5, after=2.2)
    # biggest jump he didn't need
    i = int(np.argmax(b[:stop, 2]))
    if b[i, 2] > .36 and i > F: add("launch", i, f"jumps to {b[i, 2] / .15:.1f} times his sitting height", size=min(1, b[i, 2]))
    # celebrating, then it goes wrong within a second and a bit
    for o in [o for o in out if o["kind"] in ("flip", "fall", "slide")]:
        i = round(o["t"] * F); h = [j for j in range(max(1, i - round(1.3 * F)), i) if s["got"][j] > s["got"][j - 1]]
        if h: o.update(kind="early", surprise=min(100, o["surprise"] + 12), facts=f"gets to the target, looks happy, then {o['facts']} ({(i - h[0]) / F:.1f} s between the two)"); o["score"] = round(.35 * o["clear"] + .35 * o["surprise"] + .3 * o["last"])
    # one moment, one entry
    keep = []
    for o in sorted(out, key=lambda o: -o["score"]):
        if all(o["t"] < k["t"] - 1.2 or o["t"] > k["t"] + 1.2 for k in keep): keep.append(o)
    return keep


def find_all():
    return sorted((o for m in index() for o in find(load(m["id"]))), key=lambda o: -o["score"])


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--id"); a = ap.parse_args()
    if a.id: print(json.dumps(find(load(a.id))))
    else:
        for o in find_all(): print(f"{o['score']:3d}  clear {o['clear']:3d}  surprise {o['surprise']:3d}  last {o['last']:3d}  {o['kind']:6s} {o['run']:28s} {o['t']:5.1f}s  try {o['attempt']:,}  {o['facts']}")
