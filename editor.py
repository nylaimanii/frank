"""The new 13 minute cut, from scratch. For now only the test: the intro and the knife.
   python editor.py            films what's missing, makes the music, writes video/test.mp4
Everything sits on a 126 bpm grid: a beat is .476 s. The old cuts are never touched. Real tries only."""
import json, hashlib, subprocess as sp, sys, math
from pathlib import Path
import numpy as np
import editor_music
ROOT = Path(__file__).parent; W = ROOT / "footage/cut13"; W.mkdir(parents=True, exist_ok=True)
BEAT = 60 / 126; FPS = 30; fr = lambda b: round(b * BEAT * FPS)
INK, CREAM = "#231c16", "#f5efe4"; FIRST = {7: 117970}
SEG, TXT, NUM, SFX = [], [], [], []        # pictures, words, corner numbers, sounds. all in beats

def seg(b0, b1, id, shot, keys, cam=None, zoom=((0, 1),), n=None, rng=None, use=None, at=None, side=None, sfx=()):
    """keys = [(beats after b0, second in the run), ...]. the same second twice = a freeze"""
    ts = [k[1] for k in keys]; rng = rng or (max(0, min(ts) - .3), max(ts) + .3); w = 956 if side else 1920
    f = np.arange(fr(b1) - fr(b0)) / FPS / BEAT; f = f + (fr(b0) / FPS / BEAT - b0)
    t = np.interp(f, [k[0] for k in keys], ts); z = np.interp(f, [k[0] for k in zoom], [k[1] for k in zoom])
    job = dict(id=id, shot=shot, cam=cam, use=use, at=at, w=w, h=1080, frames=[[round(float(a), 4), round(float(c), 4)] for a, c in zip(t, z)], **{"from": rng[0], "to": rng[1]})
    job["out"] = str(W / (hashlib.md5(json.dumps(job, sort_keys=True).encode()).hexdigest()[:14] + ".mp4"))
    SEG.append(dict(b0=b0, b1=b1, side=side, job=job))
    if n is not None: NUM.append((b0, b1, n, side))
    for name, when in sfx: SFX.append((b0 + float(np.interp(when, ts, [k[0] for k in keys])), name))

def text(b0, b1, s, x=960, y=930, size=46, a="c", c=INK, fade=.5): TXT.append(dict(b0=b0, b1=b1, s=s, x=x, y=y, size=size, a=a, c=c, fade=fade))
run = lambda t0, beats: [(0, t0), (beats, t0 + beats * BEAT)]        # normal speed
k7 = lambda total: total - FIRST[7]

# ---------------------------------------------------------------- the intro, 40 seconds
BEAUTY = dict(pos=[-.35, 1.45, .72], at=[.04, .72, .43], fov=24); P = "L05_0016220160_passed"
def intro():
    seg(0, 4, "L04_0011311104", "near", run(19.85, 4), rng=(19.4, 21.75), at=21.58, sfx=[("whoosh", 20.6), ("thud", 21.25)])
    seg(4, 12, P, "pose_front", run(0, 8), rng=(0, 4)); text(5, 11.5, "this is frank.", x=300, y=770, size=60)
    seg(12, 18, P, "pose_glasses", run(0, 6), rng=(0, 3)); text(12.5, 17.7, "his glasses", x=230, y=800)
    seg(18, 24, P, "pose_tie", run(0, 6), rng=(0, 3)); text(18.5, 23.7, "his bow tie", x=1775, y=640)
    seg(24, 30, P, "pose_front", run(0, 6), rng=(0, 3), use="fixed", cam=dict(pos=[.32, -1.12, 1.02], at=[.0, -.6, .28], fov=16)); text(24.5, 29.7, "his tiny hat", x=1420, y=120)
    seg(30, 42, "jobs/full_1191", "fixed", [(0, 181.05), (10.4, 186.0), (12, 186.0)], cam=BEAUTY, zoom=((0, 1), (12, 1.12)), sfx=[("plop", 184.75)]); text(30.2, 35.6, "today frank's goal is to make a burger.", x=1400, y=95, size=50)
    J = [("walk", "L01_0001966080_passed", "near", 3.5, None), ("grab", "L04_0011311104", "near", 8.2, None), ("open", "L05_0013344768", "near", 3.9, dict(az=-60, el=17)), ("stove", "L06_0016226304", "near", 1.9, dict(az=-100, el=38)),
         ("knife", "L07_0224870400", "near", 1.45, dict(az=-140, el=38)), ("patty", "jobs/flip_09", "near", 1.75, dict(az=-170, el=38)), ("buns", "jobs/bun_out_10", "near", .25, dict(az=-170, el=38)), ("sauce", "jobs/ketchup_11", "near", 1.25, dict(az=170, el=55))]
    for i, (name, id, shot, t, cam) in enumerate(J):
        b = 42 + 4 * i; seg(b, b + 4, id, shot, run(t, 4), cam=cam, rng=(max(0, t - 1), t + 3)); text(b, b + 4, name, x=dict(patty=1420, buns=1560).get(name, 960), y=930, size=54, fade=.25)
    seg(74, 84, "jobs/full_772", "fixed", run(234.25, 10), cam=BEAUTY, sfx=[("plop", 237.3)]); text(74, 83.6, "the whole burger", x=1655, y=95, size=54, fade=.25)

# ---------------------------------------------------------------- the knife, 2:13
SIDE, TOP, FRONT = dict(az=-90, el=27), dict(az=-140, el=38), dict(az=-130, el=45)
BOLT = dict(pos=[-1.62, 1.62, 1.2], at=[-.99, .6, .44], fov=27)       # one bolted camera for the whole montage
WIG, LOSE = "L07_0143671296", "L07_0157956096"
def knife(o):
    n = lambda t: k7(t)
    seg(o, o + 6, "L07_0016465920_day_one", "board", run(.3, 6), n=1, rng=(0, 8)); text(o + .3, o + 5.6, "knife", x=480, y=110, size=84)
    # the fails, each with a hold on his face
    seg(o + 6, o + 13, "L07_0016478208", "near", run(1.75, 7), cam=dict(az=-70, el=27), n=n(118046), rng=(1.2, 5.45), at=3.44, sfx=[("whoosh", 3.0), ("thud", 3.75)])
    seg(o + 13, o + 18, "L07_0016478208", "face", [(0, 4.75), (5, 5.35)], n=n(118046), rng=(4.2, 5.4), zoom=((0, 1), (5, 1.18)))
    seg(o + 18, o + 28, "L07_0045225984", "near", [(0, 4.35), (4, 6.25), (10, 6.25)], cam=dict(az=-90, el=20), n=n(284147), rng=(0, 8.2), at=5.2, zoom=((0, 1), (4, 1), (10, 1.7)), sfx=[("whoosh", 5.7), ("splat", 6.24)])
    seg(o + 28, o + 31, "L07_0045225984", "near", run(6.25, 3), cam=dict(az=-90, el=20), n=n(284147), rng=(0, 8.2), at=5.2, sfx=[("thud", 6.75)])
    seg(o + 31, o + 35, "L07_0089088000", "board", run(3.1, 4), n=n(624424), rng=(2.6, 7.6))
    seg(o + 35, o + 40, "L07_0089088000", "near", run(4.95, 5), cam=TOP, n=n(624424), rng=(2.6, 7.6), at=5.36, sfx=[("whoosh", 5.3), ("thud", 6.0)])
    seg(o + 40, o + 45, "L07_0089088000", "face", run(6.0, 3)[:1] + [(5, 7.5)], n=n(624424), rng=(5.2, 7.5), zoom=((0, 1), (5, 1.15)))
    # problem one: the wiggle
    tug = (2.5, 2.84, 3.16, 3.48, 3.96, 4.28, 4.58, 4.92, 5.32, 5.86, 6.36, 6.84, 7.48, 7.72, 8.02, 8.28, 8.6, 9.08)        # every time the knife is pulled down, read from his tongue in the recording
    seg(o + 45, o + 55, WIG, "near", run(2.4, 10), cam=SIDE, n=n(1085106), rng=(0, 11.8), at=8.5, zoom=((0, 1), (10, 1.1)), sfx=[("coin", t) for t in tug if t < 7.1])
    seg(o + 55, o + 70, WIG, "board", [(0, 4.0), (15, 6.9)], n=n(1085106), rng=(0, 11.8), at=8.5, zoom=((0, 1.05), (15, 1.25)), sfx=[("coin", t) for t in tug if 4 < t < 6.9])
    text(o + 56, o + 62, "pull the knife closer: points.", x=640, y=950); text(o + 62.5, o + 69.6, "let it jump back: costs almost nothing.", x=700, y=950)
    b = o + 70
    seg(b, b + 14, WIG, "near", run(3.0, 14), cam=TOP, side="l", n=n(1085106), rng=(0, 11.8), at=8.5)
    seg(b, b + 14, "taped/P1_L07_1008331", "near", [(0, 0), (6, 1.4), (14, 1.4)], cam=TOP, side="r", n=n(1008331), rng=(0, 1.44), at=1.0, sfx=[("chop", 1.38)])
    text(b + 1, b + 13.5, "wiggling: about 335 points", x=620, y=905, size=44); text(b + 5, b + 13.5, "a perfect cut: 18 points", x=1560, y=905, size=44)
    seg(b + 14, b + 18, WIG, "near", run(10.0, 4), cam=SIDE, n=n(1085106), rng=(0, 11.8), at=8.5, zoom=((0, 1.15), (4, 1.4)))
    # what we changed
    b = o + 88
    seg(b, b + 18, "L07_0144525312", "near", run(1.0, 18), cam=TOP, side="l", n=n(1089901), rng=(0, 10), at=5)
    seg(b, b + 18, "taped/P1_L07_1099648", "near", [(0, 0), (6.3, 2.98), (9, 2.98), (9.01, 0), (15.3, 2.98), (18, 2.98)], cam=TOP, side="r", n=n(1099648), rng=(0, 3), at=1.6)
    text(b + .5, b + 8, "now jumping back costs what pulling paid.", y=900, size=46)
    text(b + 8.5, b + 17.6, "before: 12%", x=480, y=95, size=44); text(b + 8.5, b + 17.6, "five minutes later: 94%", x=1444, y=95, size=44)
    # problem two: losing the food on purpose
    b = o + 106
    seg(b, b + 14, LOSE, "near", run(6.0, 14), cam=TOP, n=n(1174540), rng=(0, 31.8), at=8.1, zoom=((0, 1.25), (14, 1.45)))
    seg(b + 14, b + 28, LOSE, "board", [(0, 2), (14, 30)], n=n(1174540), rng=(0, 31.8), at=8.1); text(b + 15, b + 27.5, "lose it. save it. get paid. again.", x=640, y=950)
    b = o + 134
    seg(b, b + 14, LOSE, "near", run(12.0, 14), cam=TOP, side="l", n=n(1174540), rng=(0, 31.8), at=14)
    seg(b, b + 14, "taped/P1_L07_1167981", "near", [(0, 0), (8, 3.36), (14, 3.38)], cam=TOP, side="r", n=n(1167981), rng=(0, 3.4), at=2.0, sfx=[("chop", 2.8), ("chop", 3.34)])
    text(b + 1, b + 13.5, "losing it: about 43 points", x=480, y=95, size=44); text(b + 3, b + 13.5, "finishing: 21 points", x=1444, y=95, size=44)
    b = o + 148
    seg(b, b + 15, LOSE, "board", run(20.0, 15), side="l", n=n(1174540), rng=(0, 31.8), at=24)
    seg(b, b + 15, "taped/P1_L07_1202995", "board", [(0, 0), (8, 3.84), (15, 3.86)], side="r", n=n(1202995), rng=(0, 3.88), at=2.0, sfx=[("chop", .62), ("chop", 3.82)])
    text(b + .5, b + 14.6, "now losing it costs what saving it pays.", y=905, size=46); text(b + 1, b + 14.6, "before", x=190, y=95, size=44); text(b + 1, b + 14.6, "after", x=1130, y=95, size=44)
    b = o + 163                                                          # spin back to the first try
    seg(b, b + 1, LOSE, "near", [(0, 14), (1, 6)], cam=TOP, rng=(0, 31.8), at=8.1); NUM.append((b, b + 1, (n(1202995), 1), None)); SFX.append((b, "rewind"))
    # the montage: 59 real tries in order, one bolted camera
    b = o + 164; M = json.load(open(ROOT / "editor_montage.json")); last = 1
    for i, (num, kind, at) in enumerate(M):
        L = 2 if i < 5 else 1 if i < 27 else .5; lead = {2: .55, 1: .24, .5: .12}[L]
        t0 = max(0, at - lead); seg(b, b + L, f"taped/P1_L07_{num:07d}", "fixed", run(t0, L), cam=BOLT, rng=(0, at + 1), sfx=[("chop" if kind == "win" else "bonk", at)] if L >= 1 or i % 2 else [])
        NUM.append((b, b + L, (last, n(num)), None)); last = n(num); b += L
    # the turning point: the first go at the whole job after both fixes. the second cut lands exactly when the music comes back
    b = o + 212; T = "L07_0169211904"
    seg(b, b + 20, T, "board", [(0, .92), (5, 1.36), (11, 1.62), (20, 2.24)], n=n(1227677), rng=(0, 4), at=1.6, zoom=((0, 1), (20, 1.1)), sfx=[("chop", 1.56)]); SFX.append((b + 20, "bigchop"))
    text(b + 1.5, b + 11, "both tricks gone. the whole job, alone.", x=700, y=950)
    b = o + 232
    seg(b, b + 4, T, "near", run(2.24, 4), cam=dict(az=-130, el=40), n=n(1227677), rng=(0, 4), at=2.6, zoom=((0, 1.2), (4, 1.3)))
    for j, (id, t, cam, num, hits) in enumerate((("L07_0221245440", 1.53, FRONT, 1429529, (2.48, 2.96)), ("L07_0222652416", .49, FRONT, 1436390, (1.44, 1.8, 2.2, 2.56)), ("L07_0224870400", .93, TOP, 1446617, (1.88, 2.32)))):
        seg(b + 4 + 5 * j, b + 9 + 5 * j, id, "near", run(t, 5), cam=cam, n=n(num), rng=(0, t + 3), zoom=((0, 1.15), (5, 1.25)), sfx=[("chop", h) for h in hits])
    seg(b + 19, b + 32, "L07_0236052480", "board", [(0, 3.3), (6, 6.0), (13, 6.0)], rng=(1.3, 6), at=3.6, zoom=((0, 1), (13, 1.15)), sfx=[("chop", 3.56), ("chop", 4.12)])
    text(b + 21, b + 31.5, "knife: 1,383,549 tries", x=500, y=110, size=66)
    return o + 264

def layer(total):
    """the words and the corner number, one picture for every different moment"""
    names, states = [], {}; ease = lambda u: u * u * (3 - 2 * u)
    for i in range(fr(total)):
        b = i / FPS / BEAT; T = []
        for t in TXT:
            if t["b0"] <= b < t["b1"]:
                o = ease(min(1, (b - t["b0"]) / t["fade"] + .05, (t["b1"] - b) / t["fade"])); T.append(dict(s=t["s"], x=t["x"], y=t["y"], size=t["size"], a=t["a"], c=t["c"], o=round(o * 12) / 12))
        for b0, b1, v, side in NUM:
            if fr(b0) <= i < fr(b1):
                if isinstance(v, tuple): u = min(1, (i - fr(b0) + 1) / max(1, min(5, fr(b1) - fr(b0) - 1)) if b1 - b0 <= 2 and v[0] < v[1] else (i - fr(b0) + 1) / (fr(b1) - fr(b0))); v = round(v[0] + (v[1] - v[0]) * u)
                T.append(dict(s=f"{v:,}", x=1014 if side == "r" else 50, y=1000, size=46, a="l", c=INK, o=1))
        key = hashlib.md5(json.dumps(T).encode()).hexdigest()[:14]; states[key] = T; names.append(key)
    D = W / "text"; D.mkdir(exist_ok=True); (W / "states.json").write_text(json.dumps([dict(name=k, texts=v) for k, v in states.items()]))
    sp.run(["node", "editor_text.mjs", str(W / "states.json"), str(D)], check=True, cwd=ROOT)
    (W / "text.txt").write_text("".join(f"file 'text/{k}.png'\nduration {1 / FPS:.6f}\n" for k in names)); return names

def main():
    intro(); end = knife(84); A = {}
    todo = [s["job"] for s in SEG if not Path(s["job"]["out"]).exists()]; print(len(SEG), "pieces,", len(todo), "to film,", round(end * BEAT, 1), "s", flush=True)
    if todo: (W / "list.json").write_text(json.dumps(todo)); sp.run(["node", "editor_film.mjs", str(W / "list.json"), "5"], check=True, cwd=ROOT)
    names = layer(end); files, pos = [], 0
    for s in sorted((s for s in SEG if s["side"] != "r"), key=lambda s: s["b0"]):
        assert abs(s["b0"] - pos) < 1e-6, ("hole in the cut at beat", pos, s["b0"]); pos = s["b1"]; f = Path(s["job"]["out"])
        if s["side"]:
            r = next(x for x in SEG if x["side"] == "r" and x["b0"] == s["b0"]); g = W / (f.stem + "_" + Path(r["job"]["out"]).stem + "_2.mp4")
            if not g.exists(): sp.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(f), "-i", r["job"]["out"], "-filter_complex", f"[0]pad=964:1080:0:0:color=0x{CREAM[1:]}[l];[l][1]hstack", "-c:v", "libx264", "-preset", "veryfast", "-crf", "15", "-pix_fmt", "yuv420p", str(g)], check=True)
            f = g
        files.append(f)
    (W / "cut.txt").write_text("".join(f"file '{f}'\n" for f in files))
    editor_music.make(W / "test.wav", end, BEAT, SECTIONS, SFX)
    out = ROOT / "video/test.mp4"; tmp = W / "test.part.mp4"
    sp.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(W / "cut.txt"), "-f", "concat", "-safe", "0", "-i", str(W / "text.txt"), "-i", str(W / "test.wav"), "-filter_complex", "[1]fps=30,format=rgba[t];[0][t]overlay=0:0:format=auto:eof_action=repeat,format=yuv420p[v]", "-map", "[v]", "-map", "2:a", "-r", "30", "-frames:v", str(len(names)), "-c:v", "libx264", "-preset", "fast", "-crf", "18", "-c:a", "aac", "-b:a", "256k", "-movflags", "+faststart", str(tmp)], check=True, cwd=W)
    tmp.replace(out); print("done", out)

#   (first beat, last beat, what the music does)
SECTIONS = [(4, 42, "low"), (42, 84, "full"), (90, 97, "low"), (102, 106, "low"), (112, 124, "low"), (129, 172, "low"), (172, 190, "mid"), (190, 232, "low"), (232, 247, "mid"), (248, 296, "full"), (296, 316, "out"), (316, 335, "full"), (335, 348, "mid")]
if __name__ == "__main__": main()
