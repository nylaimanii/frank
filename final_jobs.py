"""The new pieces for final_v1: which tries get a camera that finds him, where his face gets a zoom, the last shot.  python final_jobs.py [zoom|laps|end ...]"""
import json, hashlib, subprocess as sp, sys
from pathlib import Path
import numpy as np, lapse
ROOT = Path(__file__).parent; F = ROOT / "footage/final"; CUT = json.load(open(F / "cut.json")); SEG = CUT["seg"]
BEAUTY = dict(pos=[-.35, 1.45, .72], at=[.04, .72, .43], fov=24)
def out(j): j["out"] = str(F / (hashlib.md5(json.dumps(j, sort_keys=True).encode()).hexdigest()[:14] + ".mp4")); return j
def ease(u): u = np.clip(u, 0, 1); return u * u * (3 - 2 * u)
# (start of the zoom, how long it takes, end of the zoom) in recording seconds. always inside one shot, after the fail, while she's quiet
ZOOMS = [("walking, try 45,910", 99.6, .5, None, .6), ("staying, try 15,880", 131.8, .5, None, .6), ("finding, try 1,713", 171.2, .5, None, .6), ("grabbing, try 4,501", 220.2, .4, None, .85), ("the jar, try 824", 278.35, .35, None, .6),
         ("the stove, try 616", 341.6, .5, None, .6), ("the knife, try 166,177", 387.4, .5, None, .6), ("the patty, try 1,425,638", 514.9, .5, None, .6), ("the buns, try 227", 582.0, .5, None, .6), ("the sauce, try 3,034", 653.8, .5, None, .6)]
def zooms():
    o = []
    for name, t, d, _, fill in ZOOMS:
        s = next(s for s in SEG if s["f0"] <= round(t * 30) < s["f1"]); j = s["job"]; assert "picks" not in j, name; n = len(j["frames"]); i = np.arange(n)
        job = dict(id=j["id"], shot=j["shot"], cam=j["cam"], at=j["at"], ring=j["ring"], frames=[f[0] for f in j["frames"]], slow=[f[1] for f in j["frames"]], zoom=[round(float(v), 4) for v in ease((i - (round(t * 30) - s["f0"])) / (d * 30))], fill=fill, v=2, **{"from": j["from"], "to": j["to"]})
        o.append(dict(f0=s["f0"], f1=s["f1"], name=name, t=t, job=out(job)))
    s = SEG[2]; j = s["job"]; n = round(14.5 * 30) - s["f0"]; i = np.arange(n) / 30 + s["f0"] / 30                             # "he has an attitude": from the hat shot slowly onto his face, there when she says it, held till her next line
    o.append(dict(f0=s["f0"], f1=s["f0"] + n, name="attitude", t=12.2, job=out(dict(id=j["id"], still=True, cam=j["cam"], frames=[round(k / 30, 4) for k in range(n)], slow=[float(np.interp(k, [0, 135], [1, 1.08])) for k in range(n)], zoom=[round(float(v), 4) for v in ease((i - 12.2) / 1.35)], fill=1.05, v=2))))
    return o
FRONT = dict(pos=[-.4, -.35, .8], at=[-2.0, .4, .22], fov=38)          # the fridge from the front, the door is in the way from behind the counter
def laps():
    from lesson_cut import raw
    o = []
    for b in json.load(open(F / "bad.json")):
        j = SEG[b["seg"]]["job"]; r = raw(b["id"]); fps = r["fps"]; P = np.array(r["pos"], float); P = P[:, 0] if P.ndim == 3 else P; T = np.array([p[1] for p in j["picks"] if p[0] == b["k"]]); cam = j["cam"]
        if b["out"] == 0:
            c = FRONT; miss = lambda x: max(.75, np.abs(lapse.project(c, P[np.clip(np.round((T - x) * fps).astype(int), 0, len(P) - 1)])).max()) + .02 * x; t = T - min(np.arange(0, T[0] + .01, .25), key=miss); how = f"from the right, back {T[0] - t[0]:.2f} s"
        else:
            best = None
            for back in np.arange(0, T[0] + .01, .25):                         # the same try, if need be a little earlier in it, while he's still in the kitchen
                t = T - back; X = P[np.clip(np.round(t * fps).astype(int), 0, len(P) - 1)]
                box = np.concatenate([X + d for d in ([.17, 0, .1], [-.17, 0, .1], [0, 0, .24], [0, 0, -.1])]); off = np.maximum(0, np.maximum(-2.65 - X, X - [2.65, 9, 9])[:, 0]).max() + max(0, (-1.25 - X[:, 1]).max())
                fit = None
                for k in np.arange(1, 2.01, .1):
                    base, at = np.array(cam["pos"], float), np.array(cam["at"], float); mid = (box.min(0) + box.max(0)) / 2
                    if b["seg"] < 45: sh = np.array([mid[0] - at[0], 0, 0]); near = max(0, 1.35 - (X[:, 1].min() - base[1])); e = dict(pos=[*(base + sh + (base - at) * (k - 1) + [0, -near, 0])], at=[*(at + sh)], fov=cam["fov"])
                    else: w = min(1, .5 * k); e = dict(pos=[*base], at=[*(at + (mid - at) * w)], fov=min(62, cam["fov"] * (1 + .35 * (k - 1))))
                    s = np.abs(lapse.project(e, box))
                    if s.max() < .9: fit = (k, e); break
                if fit is None: continue
                sc = fit[0] + back * .12 + off * 4
                if best is None or sc < best[0]: best = (sc, fit[1], t, back, fit[0])
            assert best, b["id"]; c = {k: ([round(float(x), 3) for x in v] if k != "fov" else round(float(v), 1)) for k, v in best[1].items()}; t = best[2]; how = f"back {best[3]:.2f} s, {best[4]:.1f}x away"
        o.append(dict(f0=b["f0"], f1=b["f0"] + b["n"], name=b["id"], how=how, job=out(dict(id=b["id"], shot="fixed", cam=c, ring=j["ring"], frames=[round(float(x), 3) for x in t], **{"from": 0, "to": float(max(T))}))))
    return o
def end(): return [dict(f0=0, f1=0, name="end", job=out(dict(id="jobs/full_1191", posed=187.8, cam=BEAUTY, frames=[round(k / 30, 4) for k in range(660)], slow=[round(1 + .1 * k / 660, 5) for k in range(660)])))]
ALL = dict(zoom=zooms, laps=laps, end=end)
def film(which=("zoom", "laps", "end"), lanes=6):
    P = {k: ALL[k]() for k in which}; todo = [p["job"] for v in P.values() for p in v if not Path(p["job"]["out"]).exists()]; todo.sort(key=lambda j: -len(j["frames"])); (F / "pieces.json").write_text(json.dumps(P))
    print({k: len(v) for k, v in P.items()}, "to film", len(todo), flush=True)
    if todo: (F / "list.json").write_text(json.dumps(todo)); sp.run(["node", "final_film.mjs", str(F / "list.json"), str(lanes)], check=True, cwd=ROOT)
    return P
if __name__ == "__main__":
    for k, v in film(tuple(sys.argv[1:]) or tuple(ALL)).items():
        for p in v: print(k, p["name"], p["f0"], p["f1"], p.get("how", ""))
