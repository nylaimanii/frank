"""The new 13 minute cut, from scratch. For now only the test: the intro and the knife.
   python editor.py            films what's missing, makes the music, writes video/test.mp4
Everything sits on a 126 bpm grid: a beat is .476 s. The old cuts are never touched. Real tries only."""
import json, hashlib, subprocess as sp, sys, math
from pathlib import Path
import numpy as np
import editor_music
ROOT = Path(__file__).parent; W = ROOT / "footage/cut13"; W.mkdir(parents=True, exist_ok=True)
BEAT = 60 / 126; FPS = 30; fr = lambda b: round(b * BEAT * FPS)
INK, CREAM, HALO = "#231c16", "#f5efe4", False; FIRST = {7: 117970}
SEG, TXT, NUM, SFX, BOX, MUS, CLOCK = [], [], [], [], [], [], []        # pictures, words, corner numbers, sounds. all in beats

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
ROWS = []; RIGHT = [1e9]                        # from this beat on the number sits in the right corner: the dark stove is on the left
def row(b0, what, line="", b1=None):
    """one line of the script. checks that nyla's line fits, with room to spare: 2.6 words a second, .9 s for every ..., 1.2 s extra"""
    ROWS.append((b0, what, line, b1))
    if line and b1: need = len(line.replace("...", "").split()) / 2.6 + .9 * line.count("...") + 1.2; have = (b1 - b0) * BEAT; have + .05 < need and print(f"  tight: {have:.1f} s for {need:.1f}: {line[:60]}", flush=True)
k7 = lambda total: total - FIRST[7]

# ---------------------------------------------------------------- the intro, 40 seconds
BEAUTY = dict(pos=[-.35, 1.45, .72], at=[.04, .72, .43], fov=24); P = "L05_0016220160_passed"
def intro():
    row(0, "the nose dive: he leans over for the cheese and lands on his head, looking at us")
    seg(0, 4, "L04_0011311104", "near", run(19.85, 4), rng=(19.4, 21.75), at=21.58, sfx=[("whoosh", 20.6), ("thud", 21.25)])
    row(4, "frank from the front. *this is frank.*", "this is frank. he's a frog. he lives in my computer and he doesn't pay rent.", 20)
    seg(4, 20, P, "pose_front", run(0, 16), rng=(0, 8)); text(5, 19.5, "this is frank.", x=300, y=770, size=60)
    row(20, "*his glasses*, *his bow tie*, *his tiny hat*", "glasses. bow tie. tiny hat. zero qualifications.", 36)
    seg(20, 24, P, "pose_glasses", run(0, 4), rng=(0, 3)); text(20.3, 23.8, "his glasses", x=230, y=800)
    seg(24, 28, P, "pose_tie", run(0, 4), rng=(0, 3)); text(24.3, 27.8, "his bow tie", x=1775, y=640)
    seg(28, 36, P, "pose_front", run(0, 8), rng=(0, 4), use="fixed", cam=dict(pos=[.32, -1.12, 1.02], at=[.0, -.6, .28], fov=16)); text(28.3, 35.7, "his tiny hat", x=1420, y=120)
    row(36, "the top bun goes on, try 1,191. *today frank's goal is to make a burger.*", "today he's gonna make a burger. and nobody's gonna help him.", 50)
    seg(36, 50, "jobs/full_1191", "fixed", [(0, 180.7), (11.13, 186.0), (14, 187.3)], cam=BEAUTY, zoom=((0, 1), (14, 1.12)), sfx=[("plop", 185.2)]); text(36.3, 42.5, "today frank's goal is to make a burger.", x=1400, y=95, size=50)
    row(50, "walk, grab, open, stove, knife, patty, buns, sauce, one and a half seconds each, then *the whole burger*")
    J = [("walk", "L01_0001966080_passed", 3.5, None), ("grab", "L04_0011311104", 8.45, None), ("open", "L05_0013344768", 3.75, dict(az=-60, el=17)), ("stove", "L06_0016226304", 2.0, dict(az=-100, el=38)),
         ("knife", "L07_0224870400", 1.6, dict(az=-140, el=38)), ("patty", "jobs/flip_09", 2.0, dict(az=-170, el=38)), ("buns", "jobs/bun_out_10", .25, dict(az=-170, el=38)), ("sauce", "jobs/ketchup_11", 1.35, dict(az=170, el=55))]
    for i, (name, id, t, cam) in enumerate(J):
        b = 50 + 3 * i; seg(b, b + 3, id, "near", run(t, 3), cam=cam, rng=(max(0, t - 1), t + 3)); text(b, b + 3, name, x=dict(patty=1420, buns=1560).get(name, 960), y=930, size=54, fade=.2)
    seg(74, 84, "jobs/full_772", "fixed", run(234.25, 10), cam=BEAUTY, sfx=[("plop", 237.3)]); text(74, 83.6, "the whole burger", x=1655, y=95, size=54, fade=.25)

# ---------------------------------------------------------------- the knife, 2:13
SIDE, TOP, FRONT = dict(az=-90, el=27), dict(az=-140, el=38), dict(az=-130, el=45)
BOLT = dict(pos=[-1.62, 1.62, 1.2], at=[-.99, .6, .44], fov=27)       # one bolted camera for the whole montage
WIG, LOSE = "L07_0143671296", "L07_0157956096"
def knife(o):
    n = lambda t: k7(t); b = o; mus = []
    row(b, "*knife*. his very first try, number 1", "so anyway, we gave him a knife.", b + 9)
    seg(b, b + 9, "L07_0016465920_day_one", "board", run(.3, 9), n=1, rng=(0, 8)); text(b + .3, b + 6, "knife", x=480, y=110, size=84); mus.append((b, b + 16, "low")); b += 9
    row(b, "try 76: he pulls the tomato onto himself. then his face")
    seg(b, b + 7, "L07_0016478208", "near", run(1.75, 7), cam=dict(az=-70, el=27), n=n(118046), rng=(1.2, 5.45), at=3.44, sfx=[("whoosh", 3.0), ("thud", 3.75)]); b += 7
    seg(b, b + 5, "L07_0016478208", "face", [(0, 4.75), (5, 5.35)], n=n(118046), rng=(4.2, 5.4), zoom=((0, 1), (5, 1.18))); b += 5
    row(b, "try 166,177: the lettuce lands on his face. it freezes, the music stops"); mus.append((b, b + 4, "low"))
    seg(b, b + 10, "L07_0045225984", "near", [(0, 4.35), (4, 6.25), (10, 6.25)], cam=dict(az=-90, el=20), n=n(284147), rng=(0, 8.2), at=5.2, zoom=((0, 1), (4, 1), (10, 1.7)), sfx=[("whoosh", 5.7), ("splat", 6.24)])
    seg(b + 10, b + 13, "L07_0045225984", "near", run(6.25, 3), cam=dict(az=-90, el=20), n=n(284147), rng=(0, 8.2), at=5.2, sfx=[("thud", 6.75)]); b += 13
    row(b, "try 506,454: he takes the tomato and goes over backwards. then his face", "that's half a million tries, by the way.", b + 16); mus.append((b, b + 9, "low"))
    seg(b, b + 4, "L07_0089088000", "board", run(3.1, 4), n=n(624424), rng=(2.6, 7.6)); seg(b + 4, b + 9, "L07_0089088000", "near", run(4.95, 5), cam=TOP, n=n(624424), rng=(2.6, 7.6), at=5.36, sfx=[("whoosh", 5.3), ("thud", 6.0)])
    seg(b + 9, b + 16, "L07_0089088000", "face", [(0, 6.0), (7, 7.5)], n=n(624424), rng=(5.2, 7.5), zoom=((0, 1), (7, 1.2))); b += 16
    tug = (2.5, 2.84, 3.16, 3.48, 3.96, 4.28, 4.58, 4.92, 5.32, 5.86, 6.36, 6.84, 7.48, 7.72, 8.02, 8.28, 8.6, 9.08)        # every time the knife is pulled down, read from his tongue in the recording
    m = b; row(b, "try 967,136: he wiggles the knife. a coin sound every time he pulls", "then he just started doing... this. for hours.", b + 11)
    seg(b, b + 11, WIG, "near", run(2.4, 11), cam=SIDE, n=n(1085106), rng=(0, 11.8), at=8.5, zoom=((0, 1), (11, 1.1)), sfx=[("coin", t) for t in tug if t < 7.6]); b += 11
    row(b, "slow, from the board. *pull the knife closer: points. let it jump back: costs almost nothing.*", "pulling it closer paid him. letting go cost almost nothing.", b + 13)
    seg(b, b + 13, WIG, "board", [(0, 4.0), (13, 6.6)], n=n(1085106), rng=(0, 11.8), at=8.5, zoom=((0, 1.05), (13, 1.25)), sfx=[("coin", t) for t in tug if 4 < t < 6.6])
    text(b + .5, b + 6, "pull the knife closer: points.", x=640, y=950); text(b + 6.5, b + 12.7, "let it jump back: costs almost nothing.", x=700, y=950); b += 13
    row(b, "next to each other: *wiggling: about 335 points*, *a perfect cut: 18 points*", "a perfect cut is 18 points. wiggling is 335. he's not broken. he found a side hustle.", b + 17)
    seg(b, b + 17, WIG, "near", run(2.6, 14.5) + [(17, 9.7)], cam=TOP, side="l", n=n(1085106), rng=(0, 11.8), at=8.5)
    seg(b, b + 17, "taped/P1_L07_1008331", "near", [(0, 0), (6, 1.4), (17, 1.4)], cam=TOP, side="r", n=n(1008331), rng=(0, 1.44), at=1.0, sfx=[("chop", 1.38)])
    text(b + 6, b + 16.6, "wiggling: about 335 points", x=620, y=905, size=44); text(b + 1, b + 16.6, "a perfect cut: 18 points", x=1560, y=905, size=44); b += 17
    row(b, "he looks at us", "don't look at me like that.", b + 8)
    seg(b, b + 8, WIG, "near", run(9.98, 3.8) + [(8, 11.78)], cam=SIDE, n=n(1085106), rng=(0, 11.8), at=8.5, zoom=((0, 1.15), (8, 1.55))); b += 8; mus.append((m, b - 8, "low"))
    row(b, "*now jumping back costs what pulling paid.* before 12%, five minutes later 94%", "so we made going back cost the same. 12 percent, to 94. in five minutes.", b + 16); mus.append((b, b + 16, "mid"))
    seg(b, b + 16, "L07_0144525312", "near", run(1.0, 16), cam=TOP, side="l", n=n(1089901), rng=(0, 10), at=5)
    seg(b, b + 16, "taped/P1_L07_1099648", "near", [(0, 0), (6.3, 2.98), (8, 2.98), (8.01, 0), (14.3, 2.98), (16, 2.98)], cam=TOP, side="r", n=n(1099648), rng=(0, 3), at=1.6)
    text(b + .5, b + 7, "now jumping back costs what pulling paid.", y=900, size=46); text(b + 7.5, b + 15.6, "before: 12%", x=480, y=95, size=44); text(b + 7.5, b + 15.6, "five minutes later: 94%", x=1444, y=95, size=44); b += 16
    m = b; row(b, "try 1,056,570: he pushes the lettuce away and gets it back", "so he's fixed. ... he's not fixed.", b + 11)
    seg(b, b + 11, LOSE, "near", run(6.0, 11), cam=TOP, n=n(1174540), rng=(0, 31.8), at=8.1, zoom=((0, 1.25), (11, 1.45))); b += 11
    row(b, "the whole try, 4 times as fast. *lose it. save it. get paid. again.*", "he drops his food on purpose, saves it, and gets paid. that's insurance fraud.", b + 15)
    seg(b, b + 15, LOSE, "board", [(0, 2), (15, 30)], n=n(1174540), rng=(0, 31.8), at=8.1); text(b + 1, b + 14.5, "lose it. save it. get paid. again.", x=640, y=950); b += 15
    row(b, "next to each other: *losing it: about 43 points*, *finishing: 21 points*", "43 points for fraud. 21 for doing his job.", b + 12)
    seg(b, b + 12, LOSE, "near", run(12.0, 12), cam=TOP, side="l", n=n(1174540), rng=(0, 31.8), at=14); seg(b, b + 12, "taped/P1_L07_1167981", "near", [(0, 0), (8, 3.36), (12, 3.38)], cam=TOP, side="r", n=n(1167981), rng=(0, 3.4), at=2.0, sfx=[("chop", 2.8), ("chop", 3.34)])
    text(b + 1, b + 11.5, "losing it: about 43 points", x=480, y=95, size=44); text(b + 3, b + 11.5, "finishing: 21 points", x=1444, y=95, size=44); b += 12; mus.append((m, b, "low"))
    row(b, "*now losing it costs what saving it pays.* before and after", "same fix. losing it costs what saving it pays.", b + 11); mus.append((b, b + 11, "mid"))
    seg(b, b + 11, LOSE, "board", run(20.0, 11), side="l", n=n(1174540), rng=(0, 31.8), at=24); seg(b, b + 11, "taped/P1_L07_1202995", "board", [(0, 0), (8, 3.84), (11, 3.86)], side="r", n=n(1202995), rng=(0, 3.88), at=2.0, sfx=[("chop", .62), ("chop", 3.82)])
    text(b + .5, b + 10.6, "now losing it costs what saving it pays.", y=905, size=46); text(b + 1, b + 10.6, "before", x=190, y=95, size=44); text(b + 1, b + 10.6, "after", x=1130, y=95, size=44); b += 11
    seg(b, b + 1, LOSE, "near", [(0, 14), (1, 6)], cam=TOP, rng=(0, 31.8), at=8.1); NUM.append((b, b + 1, (n(1202995), 1), None)); SFX.append((b, "rewind")); b += 1
    row(b, "the number spins back, then the montage: 59 real tries in order, one camera"); mus.append((b, b + 48, "build"))
    M = json.load(open(ROOT / "editor_montage.json")); last = 1
    for i, (num, kind, at) in enumerate(M):
        L = 2 if i < 5 else 1 if i < 27 else .5; lead = {2: .55, 1: .24, .5: .12}[L]
        t0 = max(0, at - lead); seg(b, b + L, f"taped/P1_L07_{num:07d}", "fixed", run(t0, L), cam=BOLT, rng=(0, at + 1), sfx=[("chop" if kind == "win" else "bonk", at)] if L >= 1 or i % 2 else [])
        NUM.append((b, b + L, (last, n(num)), None)); last = n(num); b += L
    b = round(b); T = "L07_0169211904"; row(b, "the music stops. try 1,109,707, slow: his first recorded go at the whole job after both fixes. *both tricks gone. the whole job, alone.*"); mus.append((b, b + 20, "out"))
    seg(b, b + 20, T, "board", [(0, .92), (5, 1.36), (11, 1.62), (20, 2.24)], n=n(1227677), rng=(0, 4), at=1.6, zoom=((0, 1), (20, 1.1)), sfx=[("chop", 1.56)]); SFX.append((b + 20, "bigchop")); text(b + 1.5, b + 11, "both tricks gone. the whole job, alone.", x=700, y=950); b += 20
    row(b, "the second cut goes through and the music hits. then lettuce, pickle, tomato"); mus.append((b, b + 19, "full"))
    seg(b, b + 4, T, "near", run(2.24, 4), cam=dict(az=-130, el=40), n=n(1227677), rng=(0, 4), at=2.6, zoom=((0, 1.2), (4, 1.3))); b += 4
    for id, t, cam, num, hits in (("L07_0221245440", 1.53, FRONT, 1429529, (2.48, 2.96)), ("L07_0222652416", .49, FRONT, 1436390, (1.44, 1.8, 2.2, 2.56)), ("L07_0224870400", .93, TOP, 1446617, (1.88, 2.32))):
        seg(b, b + 5, id, "near", run(t, 5), cam=cam, n=n(num), rng=(0, t + 3), zoom=((0, 1.15), (5, 1.25)), sfx=[("chop", h) for h in hits]); b += 5
    row(b, "he hides behind his slices. *knife: 1,383,549 tries*", "1.4 million tries. to cut a salad.", b + 13); mus.append((b, b + 13, "mid"))
    seg(b, b + 13, "L07_0236052480", "board", [(0, 3.3), (6, 6.0), (13, 6.0)], rng=(1.3, 6), at=3.6, zoom=((0, 1), (13, 1.15)), sfx=[("chop", 3.56), ("chop", 4.12)]); text(b + 2, b + 12.5, "knife: 1,383,549 tries", x=500, y=110, size=66)
    MUS.extend(mus); return b + 13

def light(total):
    """how bright the film is behind the words: every frame, very small and gray"""
    out = sp.run(["ffmpeg", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(W / "cut.txt"), "-vf", "scale=96:54:flags=area,format=gray", "-r", "30", "-frames:v", str(fr(total)), "-f", "rawvideo", "-"], capture_output=True, check=True, cwd=W).stdout
    return np.frombuffer(out, np.uint8).reshape(-1, 54, 96)
def layer(total):
    """the words and the corner number, one picture for every different moment"""
    names, states = [], {}; ease = lambda u: u * u * (3 - 2 * u)
    L = light(total); starts = sorted({fr(s["b0"]) for s in SEG}); memo = {}
    def ink(i, x, y, w, a):                 # cream words on dark things, brown on light ones. one colour for each shot
        k = starts[max(0, int(np.searchsorted(starts, i, "right")) - 1)]; q = (k, x, y, int(w))
        if q not in memo:
            z = next((s for s in starts if s > k), len(L)); x0 = x if a == "l" else x - w if a == "r" else x - w / 2; box = L[k:z, max(0, int(y / 20) - 1):int(y / 20) + 2, max(0, int(x0 / 20)):max(1, int((x0 + w) / 20))]
            g = box.astype(float); memo[q] = CREAM if np.percentile(abs(g - 240), 20) > np.percentile(abs(g - 35), 20) else INK
        return memo[q]
    for i in range(fr(total)):
        b = i / FPS / BEAT; T = []
        for b0, b1, xywh, c, o in BOX:
            if b0 <= b < b1: T.append(dict(box=xywh, c=c, o=o))
        for t in TXT:
            if t["b0"] <= b < t["b1"]:
                o = ease(min(1, (b - t["b0"]) / t["fade"] + .05, (t["b1"] - b) / t["fade"])); T.append(dict(s=t["s"], x=t["x"], y=t["y"], size=t["size"], a=t["a"], c=ink(i, t["x"], t["y"], len(t["s"]) * t["size"] * .5, t["a"]) if not any(q[0] <= b < q[1] for q in BOX) else t["c"], o=round(o * 12) / 12))
        for b0, b1, h0, h1 in CLOCK:
            if b0 <= b < b1: h = h0 + (h1 - h0) * (b - b0) / (b1 - b0); T.append(dict(clock=[1740, 190, 105, round(h, 2)], c=INK, o=1)); T.append(dict(s=f"{int(h)}:{int(h % 1 * 60):02d} pm", x=1740, y=312, size=44, a="c", c=INK, o=1))
        for b0, b1, v, side in NUM:
            if fr(b0) <= i < fr(b1):
                if isinstance(v, tuple): u = min(1, (i - fr(b0) + 1) / max(1, min(5, fr(b1) - fr(b0) - 1)) if b1 - b0 <= 2 and v[0] < v[1] else (i - fr(b0) + 1) / (fr(b1) - fr(b0))); v = round(v[0] + (v[1] - v[0]) * u)
                x, a = (1868, "r") if b0 >= RIGHT[0] else (1014 if side == "r" else 50, "l"); T.append(dict(s=f"{v:,}", x=x, y=1000, size=46, a=a, c=ink(i, x, 1000, 200, a), o=1))
        if HALO: [t.update(halo=INK if t["c"] == CREAM else CREAM) for t in T if "s" in t]       # the lesson video: a thin edge around the numbers
        key = hashlib.md5(json.dumps(T).encode()).hexdigest()[:14]; states[key] = T; names.append(key)
    D = W / "text"; D.mkdir(exist_ok=True); (W / "states.json").write_text(json.dumps([dict(name=k, texts=v) for k, v in states.items()]))
    sp.run(["node", "editor_text.mjs", str(W / "states.json"), str(D)], check=True, cwd=ROOT)
    (W / "text.txt").write_text("".join(f"file 'text/{k}.png'\nduration {1 / FPS:.6f}\n" for k in names)); return names

def test(): intro(); MUS.extend([(4, 50, "low"), (50, 84, "full")]); return knife(84)
def main(build=test, name="test_v2", free=False):
    end = build(); sections = sorted(MUS)
    todo = [s["job"] for s in SEG if not Path(s["job"]["out"]).exists()]; print(len(SEG), "pieces,", len(todo), "to film,", round(end * BEAT, 1), "s", flush=True)
    if todo: (W / "list.json").write_text(json.dumps(todo)); sp.run(["node", "editor_film.mjs", str(W / "list.json"), "5"], check=True, cwd=ROOT)
    files, pos = [], 0
    for s in sorted((s for s in SEG if s["side"] != "r"), key=lambda s: s["b0"]):
        assert abs(s["b0"] - pos) < 1e-6, ("hole in the cut at beat", pos, s["b0"]); pos = s["b1"]; f = Path(s["job"]["out"])
        if s["side"]:
            r = next(x for x in SEG if x["side"] == "r" and x["b0"] == s["b0"]); g = W / (f.stem + "_" + Path(r["job"]["out"]).stem + "_2.mp4")
            if not g.exists(): sp.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(f), "-i", r["job"]["out"], "-filter_complex", f"[0]pad=964:1080:0:0:color=0x{CREAM[1:]}[l];[l][1]hstack", "-c:v", "libx264", "-preset", "veryfast", "-crf", "15", "-pix_fmt", "yuv420p", str(g)], check=True)
            f = g
        files.append(f)
    (W / "cut.txt").write_text("".join(f"file '{f}'\n" for f in files)); names = layer(end)
    editor_music.make(W / f"{name}.wav", end, BEAT, sections, SFX, [(r[0], r[3]) for r in ROWS if r[2] and r[3]])
    out = ROOT / f"video/{name}.mp4"; tmp = W / f"{name}.part.mp4"
    sp.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(W / "cut.txt"), "-f", "concat", "-safe", "0", "-i", str(W / "text.txt"), "-i", str(W / f"{name}.wav"), "-filter_complex", "[1]fps=30,format=rgba[t];[0][t]overlay=0:0:format=auto:eof_action=repeat,format=yuv420p[v]", "-map", "[v]", "-map", "2:a", "-r", "30", "-frames:v", str(len(names)), "-c:v", "libx264", "-preset", "fast", "-crf", "18", "-c:a", "aac", "-b:a", "256k", "-movflags", "+faststart", str(tmp)], check=True, cwd=W)
    tmp.replace(out); print("done", out, flush=True)
    if free:                                 # the same cut without any words, numbers or clock
        o2 = ROOT / f"video/{name}_captions_free.mp4"; t2 = W / f"{name}_free.part.mp4"
        sp.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(W / "cut.txt"), "-i", str(W / f"{name}.wav"), "-map", "0:v", "-map", "1:a", "-r", "30", "-frames:v", str(len(names)), "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-c:a", "aac", "-b:a", "256k", "-movflags", "+faststart", str(t2)], check=True, cwd=W); t2.replace(o2); print("done", o2)

if __name__ == "__main__": main()
