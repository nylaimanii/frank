"""the whole new cut, all the tasks around the test.  python editor_full.py  ->  video/full_v1.mp4, the one without words, and video/script.md"""
import json, subprocess as sp, hashlib, random
from pathlib import Path
import editor as E
from editor import row, seg, text, run, TXT, NUM, SFX, SEG, BOX, W, ROOT, BEAUTY, SIDE, TOP, FRONT, BEAT, fr
MUSIC = E.MUS; TRIES = json.load(open(ROOT / "editor_tries.json")); PAN, BUN, SAUCE, STOVE = dict(az=-170, el=38), dict(az=150, el=38), dict(az=170, el=55), dict(az=-100, el=38)
def music(o, *parts):
    for a, z, m in parts: MUSIC.append((o + a, o + z, m))
def S(b, L, id, t0, t1=None, n=None, cam=None, shot="near", z=(1, 1), rng=None, sfx=(), hold=0, side=None, at=None):
    """a piece: L beats, from second t0 at normal speed, or up to t1. hold = beats of freeze at the end"""
    t1 = t0 + (L - hold) * BEAT if t1 is None else t1; keys = [(0, t0), (L - hold, t1)] + ([(L, t1)] if hold else [])
    seg(b, b + L, id, shot, keys, cam=cam, zoom=((0, z[0]), (L, z[1])), n=n, rng=rng or (max(0, min(t0, t1) - .5), max(t0, t1) + .5), sfx=sfx, side=side, at=at); return b + L
def montage(b, L, lens, cam=None):
    """lens = [(how many, beats each), ...]"""
    M = TRIES[str(L)]; k = [x for c, x in lens for _ in range(c)]; pick = [M[round(i * (len(M) - 1) / (len(k) - 1))] for i in range(len(k))]; last = 1
    for i, (r, d) in enumerate(zip(pick, k)):
        at = r[3]; t0 = max(0, at - (.55 if d == 2 else .26 if d == 1 else .13)); seg(b, b + d, r[0], "near", run(t0, d), cam=cam, rng=(max(0, t0 - .5), at + 1), at=at, zoom=((0, 1.12), (d, 1.12)), sfx=[("coin" if r[2] == "win" else "bonk", at)] if d >= 1 or i % 2 else [])
        NUM.append((b, b + d, (last, r[1]), None)); last = r[1]; b += d
    return b

FLAG = {5, 140, 170, 180, 189, 400, 410, 570, 614, 974, 1073, 1143}
def tiles(b, L, items, cols, rows, crop=None):
    """many small films next to each other. items = [(id, shot, cam, keys, rng)]"""
    w, h = 1920 // cols, -(-1080 // rows); h += h % 2; keep = len(SEG); outs = []
    for id, shot, cam, keys, rng in items:
        seg(b, b + L, id, shot, keys, cam=cam, rng=rng); j = SEG.pop()["job"]; j.pop("out"); j["w"], j["h"] = w, h; j["out"] = str(W / (hashlib.md5(json.dumps(j, sort_keys=True).encode()).hexdigest()[:14] + ".mp4")); outs.append(j)
    todo = [j for j in outs if not Path(j["out"]).exists()]; g = W / (hashlib.md5("".join(j["out"] for j in outs).encode()).hexdigest()[:14] + "_grid.mp4")
    if todo: (W / "tiles.json").write_text(json.dumps(todo)); sp.run(["node", "editor_film.mjs", str(W / "tiles.json"), "6", "16" if len(items) < 20 else "2"], check=True, cwd=ROOT)
    if len(items) == 1: g = Path(outs[0]["out"])
    if not g.exists():
        R = []
        for r in range(rows):
            q = W / f"{g.stem}_r{r}.mp4"; R.append(q); a = [x for j in outs[r * cols:(r + 1) * cols] for x in ("-i", j["out"])]
            sp.run(["ffmpeg", "-y", "-loglevel", "error", *a, "-filter_complex", f"hstack={cols}", "-c:v", "libx264", "-preset", "veryfast", "-crf", "12", str(q)], check=True)
        sp.run(["ffmpeg", "-y", "-loglevel", "error", *[x for q in R for x in ("-i", str(q))], "-filter_complex", f"vstack={rows},crop=1920:1080:0:0", "-c:v", "libx264", "-preset", "veryfast", "-crf", "15", "-pix_fmt", "yuv420p", str(g)], check=True)
    SEG.append(dict(b0=b, b1=b + L, side=None, job=dict(out=str(g)))); return b + L
def split(c, L, top, l="before", r="after", x=(480, 1444), y=900):
    text(c + .5, c + L - .4, top, y=y); text(c + 1, c + L - .4, l, x=x[0], y=95, size=44); text(c + 1, c + L - .4, r, x=x[1], y=95, size=44)

def walking(o):                                             # the plain one: fail, fail, twin, click
    A = "L01_0000000000_first_ever"; B = "L01_0000104448"; P = "L01_0001966080_passed"; F = "L01_0000903168"; D = "L02_0001966080_day_one"
    row(o, "*walking*. his very first try. he's on his back after 2.4 seconds, then his face", "first try. ... 2.4 seconds.", o + 14)
    b = S(o, 9, A, .06, n=1, rng=(0, 5), sfx=[("thud", 2.4)]); text(o + .3, o + 5, "walking", x=960, y=110, size=84); b = S(b, 5, A, 3.9, 4.9, 1, shot="face", z=(1, 1.15), rng=(2, 5))
    row(b, "the backflip, try 6,894, then his face upside down", "i said WALK.", b + 14)
    b = S(b, 8, B, .02, n=6894, rng=(0, 4.2), sfx=[("whoosh", .4), ("thud", .95)]); b = S(b, 6, B, 3.0, 4.15, 6894, shot="face", z=(1, 1.2), rng=(1, 4.2))
    row(b, "headfirst, try 45,910"); b = S(b, 8, "L01_0001505280", 6.8, n=45910, rng=(5.6, 11), at=8.42, sfx=[("thud", 8.6)])
    row(b, "too happy about the target, falls over, try 25,686"); b = S(b, 8, "L01_0000503808", .04, n=25686, rng=(0, 4.4), at=1.04, sfx=[("bonk", 1.7)])
    c = b; row(c, "before and after. *points for getting closer.*", "he starts with random numbers. closer to the target means points. that's all we tell him.", c + 17)
    S(b, 17, A, .06, n=1, side="l", rng=(0, 5), hold=6.7); b = S(b, 17, P, .9, n=50604, side="r", rng=(0, 9.5)); split(c, 17, "points for getting closer.")
    c = b; row(c, "his twin's tries, falling over. *his twin. same training, from zero.*", "we didn't save this part, so this is his twin. we don't talk about his twin.", c + 17)
    M = [r for r in TRIES["1"]]; last = 1; k = [2.125] * 8 + [1] * 12 + [.5] * 16; pick = [M[round(i * (len(M) - 1) / (len(k) - 1))] for i in range(len(k))]
    for i, (r, d) in enumerate(zip(pick, k)):
        t0 = max(0, r[3] - (.62 if d > 1 else .26 if d == 1 else .13)); seg(b, b + d, r[0], "near", run(t0, d), rng=(max(0, t0 - .5), r[3] + 1), at=r[3], zoom=((0, 1.12), (d, 1.12)), sfx=[("coin" if r[2] == "win" else "bonk", r[3])] if d >= 1 or i % 2 else []); NUM.append((b, b + d, (last, r[1]), None)); last = r[1]; b += d
        if i == 7: row(b, "the montage, the number flies up")
    b = round(b); text(c + .5, c + 16.5, "his twin. same training, from zero.", y=950); m = b
    row(b, "the music stops. try 36,498, slow: he gets to one target, then the next"); b = S(b, 14, F, 2.3, 5.04, 36498, z=(1.1, 1.3), rng=(1.5, 7)); SFX.append((b, "bigchop"))
    row(b, "he goes from target to target. *walking: 50,604 tries*", "50 thousand tries. 22 hours for him. 1.3 minutes for me.", b + 14); b = S(b, 14, P, 1.56, n=50604, rng=(1, 9)); text(b - 12, b - .4, "walking: 50,604 tries", y=110, size=66)
    q = b; row(b, "falling off the kitchen, three times, really quick", "small issue. nobody taught him how to stop.", b + 13); b = S(b, 4, D, 10.0, n=1, rng=(8.3, 13.05), at=11.26, sfx=[("whoosh", 11.3)]); b = S(b, 4, F, 10.9, cam=dict(az=-20, el=9), rng=(7.1, 13.2), at=11.52, sfx=[("whoosh", 11.6)]); b = S(b, 5, "L05_0015740928", 8.6, cam=dict(az=20, el=17), rng=(7, 11.25), at=9.58, sfx=[("whoosh", 9.8)])
    row(b, "he stays in. *staying in the kitchen: 21,003 tries*"); b = S(b, 9, "L02_0005283840_passed", 4.6, n=21003, rng=(3, 9.9)); text(b - 8, b - .4, "staying in the kitchen: 21,003 tries", y=110, size=60)
    music(o, (0, 9, "low"), (14, 22, "low"), (28, 44, "low"), (44, 61, "low"), (61, 78, "mid"), (78, m - o, "build"), (m - o, m - o + 14, "out"), (m - o + 14, q - o, "full"), (q - o, b - o, "mid")); return b
def grabbing(o):                                            # starts in the middle of a fail. the montage is all fails, that's the joke
    A = "L04_0005793792"; T = "L04_0007206912"; C = "L04_0011311104"
    row(o, "no title yet: his tongue straight up in the air, try 4,501. then *grabbing*", "no thumbs. just a tongue. i hate this already.", o + 13)
    b = S(o, 8, T, 1.6, n=4501, rng=(1.3, 6.2), at=3.58, sfx=[("thud", 3.6)]); b = S(b, 6, T, 5.0, 6.15, 4501, shot="face", z=(1, 1.2), rng=(3, 6.2)); text(b - 6, b - .4, "grabbing", x=1450, y=960, size=84)
    row(b, "try 122: a cartwheel right off the kitchen"); b = S(b, 8, "L04_0005812224_b", 4.3, n=122, rng=(4, 8.2), at=6.46, sfx=[("whoosh", 6.5)])
    c = b; row(b, "try 61: he stands on the patty, turns around, leaves. *standing on it. his tongue can't reach it there.*", "we told him to stand on the target. so he's sitting on his lunch.", b + 15)
    b = S(b, 15, A, 3.0, 8.9, 61, z=(1.15, 1.2), rng=(2.5, 9.2), at=6, sfx=[("whoosh", 7.7)]); text(c + 1, c + 14.5, "standing on it. his tongue can't reach it there.", y=950)
    c = b; row(b, "*now the best spot is one tongue away.* before and after", "so now the best spot is one tongue away.", b + 11)
    S(b, 11, A, 3.0, n=61, side="l", rng=(2, 9.2), at=5.5); b = S(b, 11, "L04_0012410880_passed", 3.3, n=25438, side="r", rng=(2.5, 10), at=5.24, sfx=[("plop", 4.9)]); split(c, 11, "now the best spot is one tongue away.")
    m = b; row(b, "his twin's fails, faster and faster, and nothing ever works"); F = [r for r in TRIES["4"] if r[2] == "fall"]; last = 1; k = [2] * 2 + [1] * 8 + [.5] * 12; b0 = b
    for i, d in enumerate(k): r = F[round(i * (len(F) - 1) / (len(k) - 1))]; t0 = max(0, r[3] - (.5 if d > .5 else .13)); seg(b, b + d, r[0], "near", run(t0, d), rng=(max(0, t0 - .5), r[3] + 1), at=r[3], zoom=((0, 1.12), (d, 1.12)), sfx=[("bonk", r[3])]); NUM.append((b, b + d, (last, r[1]), None)); last = r[1]; b += d
    b = round(b); text(b0 + .3, b0 + 6, "his twin", y=950)
    row(b, "the music stops. try 22,283, slow: the first cheese that really comes up", "38 hours of nothing. and then... cheese.", b + 14); u = b; b = S(b, 14, C, 7.7, 9.44, 22283, z=(1.1, 1.35), rng=(7, 12), at=9.44); SFX.append((b, "bigchop")); b = S(b, 5, C, 9.44, n=22283, rng=(8, 12.5), at=9.44)
    row(b, "gets the patty. *grabbing: 25,438 tries*"); b = S(b, 9, "L04_0012410880_passed", 3.3, n=25438, rng=(2.5, 8.2), at=5.24); text(b - 8, b - .4, "grabbing: 25,438 tries", x=1350, y=960, size=66)
    music(o, (0, 8, "low"), (14, m - o, "low"), (m - o, u - o, "build"), (u - o, u - o + 14, "out"), (u - o + 14, b - o, "full")); return b
def opening(o):                                             # a boxing match
    J, F, Q = "L05_0012490752", "L05_0013344768", "L05_0014745600"; f = lambda t: t - 99482
    row(o, "*frank vs. the jar*. try 410: he lands on his head, then his face", "frank versus a pickle jar. ... jar wins.", o + 13)
    b = S(o, 8, J, 2.04, n=410, rng=(1.5, 7), at=4.24, sfx=[("thud", 4.4)]); text(o + .3, o + 6, "frank vs. the jar", y=110, size=72); b = S(b, 5, J, 5.7, 6.75, 410, shot="face", z=(1, 1.15), rng=(4, 7))
    c = b; row(b, "*aiming at the lid pays a little now.* the jar: 4%, later 70%", "he learned to look at the floor. so now looking up pays, too.", b + 13)
    S(b, 13, J, 2.0, 6.8, 410, side="l", rng=(1.5, 7), at=4.24, hold=3); b = S(b, 13, F, 2.2, n=f(103240), side="r", cam=dict(az=-60, el=17), rng=(1.5, 8.6), at=4.54, sfx=[("plop", 3.96)]); split(c, 13, "aiming at the lid pays a little now.", "the jar: 4%", "later: 70%")
    m = b; row(b, "the montage"); b = montage(b, 5, [(2, 2), (8, 1), (16, .5)]); u = b
    row(b, "the music stops. the lid comes off, slow, try 3,758"); b = S(b, 10, F, 3.1, 3.96, f(103240), cam=dict(az=-140, el=30), z=(1.1, 1.3), rng=(2.3, 7), at=4.54); SFX.append((b, "bigchop")); b = S(b, 3, F, 3.96, n=f(103240), cam=dict(az=-140, el=30), rng=(2.3, 7), at=4.54)
    row(b, "the jar again, try 16,746. this time he knows"); b = S(b, 9, "L05_0016220160_passed", 2.6, n=16746, rng=(2.2, 7.4), at=4.78)
    row(b, "opens the fridge and looks at us. *opening: 16,746 tries*"); b = S(b, 9, Q, 4.9, 7.8, f(109182), rng=(3.8, 7.9), at=6.04, hold=2.5); text(b - 8, b - .4, "opening: 16,746 tries", x=1400, y=110, size=66)
    music(o, (0, 8, "low"), (13, m - o, "low"), (m - o, u - o, "build"), (u - o, u - o + 10, "out"), (u - o + 10, b - o, "full")); return b
def stove(o):                                               # no montage at all. he just gets it
    F = "L06_0016226304"; row(o, "*the stove*. his first try: legs in the air. then headfirst, misses, try 134"); b = S(o, 8, "L06_0016220160_day_one", 1.6, n=1, rng=(1, 5.7), at=3.2, sfx=[("thud", 3.4)]); text(o + .3, o + 5.6, "the stove", y=960, size=84)
    b = S(b, 7, "L06_0016238592_b", 0, n=134, rng=(0, 4.8), at=2.06, sfx=[("whoosh", 1.5), ("thud", 2.3)]); u = b
    row(b, "no montage. the music stops, slow, try 31"); b = S(b, 9, F, 1.75, 2.72, 31, cam=STOVE, z=(1.15, 1.4), rng=(.6, 7.55), at=2.8); SFX.append((b, "bigchop"))
    row(b, "fire. the music hits, then goes low", "frank has discovered fire. that's gonna be a problem.", b + 13); q = b; b = S(b, 13, F, 2.72, 7.4, 31, cam=STOVE, rng=(.6, 7.55), at=2.8, hold=3)
    row(b, "*the stove: 1,742 tries*", "1,700 tries. easy. remember that number, cause it's about to get bad.", b + 15); b = S(b, 15, "L06_0016465920_passed", 1.2, 7.3, 1742, cam=dict(az=-110, el=38), rng=(1, 7.4), at=5.4, hold=2); text(b - 13, b - .4, "the stove: 1,742 tries", x=1500, y=980, size=60)
    music(o, (0, u - o, "low"), (u - o, q - o, "out"), (q - o, b - o, "full")); return b
def patty(o):
    f = lambda t: t - 1501519; WS, WW, J = "L08_0302407680", "taped/2084199", "jobs/whole_16"
    row(o, "*the patty*. he throws the cheese over his own head, then again, slow")
    b = S(o, 5, "L08_0272670720", 0, 1.46, f(1659607), PAN, rng=(0, 1.48), at=.5, hold=1.9, sfx=[("whoosh", .3)]); text(o + .2, o + 9.6, "the patty", x=430, y=100, size=84); b = S(b, 5, "L08_0272670720", 0, 1.3, f(1659607), PAN, z=(1.1, 1.35), rng=(0, 1.48), at=.5)
    row(b, "he waits next to the pan. at the very end of the gap he steals the patty and the music stops", "look how patient he is. i'm so proud of", b + 11); g = b; b = S(b, 11, WS, 1.4, n=f(2276706), cam=PAN, rng=(1, 11.3), at=7)
    SFX.append((b, "bonk")); b = S(b, 7, WS, 6.64, n=f(2276706), cam=PAN, rng=(1, 11.3), at=7, sfx=[("whoosh", 7.2)])
    c = b; row(b, "he waves the raw patty around, try 582,680. *it's raw.*", "frank, that's RAW.", b + 11); b = S(b, 11, WW, 0, 2.42, f(2084199), PAN, z=(1.1, 1.4), rng=(0, 2.44), at=1, hold=4); text(c + 5, c + 10.6, "it's raw.", x=430, y=95)
    row(b, "waits again, and picks it up again"); b = S(b, 6, "L08_0291471360", 0, n=f(json.load(open(ROOT / "runs/L08_0291471360.json"))["meta"]["attempt"]), cam=PAN, rng=(0, 2.9), hold=.2, sfx=[("bonk", 2.0)])
    m = b; row(b, "the montage"); b = montage(b, 8, [(4, 2), (12, 1), (16, .5)], PAN); e = b
    c = b; row(b, "the music dies. frank stares at nothing. *the knife: 84%*, then *after ten minutes of patty: 39%*", "he learns to cook for ten minutes and forgets how to use a knife. me after every final.", b + 21)
    b = S(b, 21, "L07_0227082240", 29.98, 31.78, z=(1.1, 1.6), rng=(25.4, 31.8), at=28.4); text(c + 1.5, c + 9.5, "the knife: 84%", x=330, y=90, size=60); text(c + 10, c + 20.6, "after ten minutes of patty: 39%", x=560, y=90, size=60)
    c = b; row(b, "season, flip, cheese, knife. *one small brain for every job.*", "so now every job gets its own little brain. when one is good, we lock it.", b + 17)
    for nm, id, t, cam, L in (("season", "jobs/season_01", .1, PAN, 4), ("flip", "jobs/flip_16", 0, PAN, 4), ("cheese", "jobs/cheese_12", 0, PAN, 4), ("knife", "L07_0224870400", 1.0, TOP, 5)): b = S(b, L, id, t, cam=cam, rng=(max(0, t - .5), t + 3)); text(b - L, b, nm, x=1750, y=300 if nm == "cheese" else 930, size=54, fade=.25)
    text(c + .5, c + 16.6, "one small brain for every job.", x=430, y=95); K = "L08_0494966784"; u = b
    row(b, "the music stops. try 2,237,844: he falls on his head, gets back up, and puts the cheese on, slow", "he landed on his head. ... and still did it. employee of the month.", b + 20)
    b = S(b, 7, K, 0, n=f(3739363), cam=PAN, rng=(0, 5.9), at=.9, sfx=[("thud", .8)]); b = S(b, 13, K, 3.6, 4.96, f(3739363), PAN, z=(1.1, 1.4), rng=(0, 5.9), at=.9); SFX.append((b, "bigchop"))
    q = b; c = b; row(b, "a whole patty in one take, sped up while it cooks"); seg(b, b + 34, J, "near", [(0, 0), (11, 8.8), (15, 34.5), (22, 38.6), (25, 52), (34, 56.2)], cam=PAN, rng=(0, 59)); text(c + 1, c + 12, "one take, faster while it cooks", x=430, y=95); b += 34
    row(b, "*the patty: 3,291,244 tries*", "3.3 million tries. for one patty.", b + 11); b = S(b, 11, J, 56.2, 59.2, cam=PAN, z=(1.1, 1.3), rng=(54, 59.3), hold=4.7); text(b - 10, b - .4, "the patty: 3,291,244 tries", x=370, y=85, size=50)
    row(b, "one more: the patty rolls away, try 2,943,404"); h = b; b = S(b, 8, "L08_0590438400", 11.45, n=f(4444923), cam=PAN, rng=(11.4, 15.3), at=13.3, sfx=[("whoosh", 12.6), ("bonk", 13.6)])
    music(o, (0, 5, "low"), (10, 21, "low"), (m - o, e - o, "build"), (e - o + 21, u - o, "mid"), (u - o, q - o, "out"), (q - o, h - o, "full")); return b
def buns(o):
    row(o, "*the buns*. he picks one up. at the very end of the gap he throws it and the music stops", "okay just toast the bun. gently. gen", o + 10); b = S(o, 10, "L09_0613797888", 34.94, n=54, cam=BUN, rng=(34.5, 42.2), at=39.8); text(o + .3, o + 5, "the buns", x=430, y=100, size=84)
    SFX.append((b, "whoosh")); b = S(b, 6, "L09_0613797888", 39.7, n=54, cam=BUN, rng=(34.5, 42.4), at=39.8, sfx=[("thud", 40.4)])
    row(b, "try 442: one is in the pan. he looks at it, and falls over", "he got one in and passed out. valid.", b + 13); b = S(b, 13, "L09_0613847040", 8.4, n=442, cam=BUN, rng=(7.6, 14.7), at=10.8, sfx=[("thud", 11.4)])
    m = b; row(b, "the montage"); b = montage(b, 9, [(2, 2), (8, 1), (16, .5)], PAN); O = "jobs/bun_out_10"; u = b
    row(b, "the music stops. he swings the top bun out of the pan, slow"); b = S(b, 11, O, .2, 2.28, cam=PAN, z=(1.1, 1.3), rng=(0, 4)); SFX.append((b, "bigchop")); b = S(b, 3, O, 2.28, cam=PAN, z=(1.3, 1.3), rng=(0, 4.1))
    row(b, "both buns done. *the buns: 406,475 tries*"); b = S(b, 10, "jobs/buns_06", 27.2, cam=BUN, rng=(26, 32.1)); text(b - 9, b - .4, "the buns: 406,475 tries", x=470, y=95, size=60)
    music(o, (0, 10, "low"), (16, m - o, "low"), (m - o, u - o, "build"), (u - o, u - o + 11, "out"), (u - o + 11, b - o, "full")); return b
def sauce(o):                                               # he's good right away. then the joke: six hours of mustard
    row(o, "*the sauce*. his very first try, number 1. it works", "he's never done this before in his life. ... oh. he's good.", o + 21); b = S(o, 21, "L10_0651632640_day_one", 1.2, 16.4, 1, SAUCE, rng=(.5, 16.9), sfx=[("plop", 6.76), ("plop", 14.96)]); text(o + .3, o + 6, "the sauce", x=430, y=100, size=84)
    q = b; row(b, "ketchup everywhere, try 3,034. then the bun comes along with the bottle, try 10,022", "never mind. that's a crime scene.", b + 11); b = S(b, 11, "L10_0652283904_b", 14.1, n=3034, cam=SAUCE, rng=(9, 19.4), at=17.9); b = S(b, 8, "L10_0653697024", 2.6, n=10022, cam=SAUCE, rng=(2.4, 8), at=4.2, sfx=[("bonk", 4.4)])
    M = json.load(open(ROOT / "editor_mustard.json")); m = b; C = dict(pos=[.38, 1.5, 1.02], at=[-.06, .6, .47], fov=32); last = 10022
    row(b, "mustard, over and over, same angle. the number flies to 1.5 million, a small clock spins from 5:25 to 11:45 pm", "1.5 million tries on sauce. he had it already. my ai asked me a question, i didn't answer for 6 hours, so he just kept doing mustard.", b + 32)
    for i, r in enumerate(M[round(j * (len(M) - 1) / 35)] for j in range(36)): d = 2 if i < 4 else 1 if i < 20 else .5; t0 = max(0, r[2] - (1.1 if d == 2 else .75 if d == 1 else .5)); seg(b, b + d, f"taped/P1_L10_{r[0]:07d}", "fixed", run(t0, d), cam=C, rng=(0, r[2] + 1), sfx=[("plop", t0 + .2)] if d >= 1 or i % 2 else []); NUM.append((b, b + d, (last, r[1]), None)); last = r[1]; b += d
    b = round(b); E.CLOCK.append((m, b, 5 + 25 / 60, 11.75)); row(b, "he sits there with his mess. *the sauce: 1,545,877 tries*"); u = b; b = S(b, 10, "jobs/sauce_07", 7.6, cam=SAUCE, rng=(5.5, 12.4)); text(b - 9, b - .4, "the sauce: 1,545,877 tries", x=470, y=95, size=60)
    music(o, (0, 21, "low"), (21, m - o, "mid"), (m - o, u - o, "full"), (u - o, b - o, "mid")); return b
def again(i, beats=16):
    """a very short try, over and over: he falls, the next go starts at once"""
    r = json.load(open(ROOT / f"runs/{i}.json")); T = min(3, len(r["pos"]) / r["fps"] - .02); k, b = [], 0
    while b < beats: k += [(b, 0), (b + T / BEAT - .01, T)]; b += T / BEAT
    return k
def how(o):
    row(o, "*trial and error, for points.* he tries for the cheese and falls, then he gets it. *reinforcement learning (PPO)*", "so how does this work? trial and error, for points. it's called reinforcement learning.", o + 16)
    b = S(o, 7, "L04_0011311104", 3.6, rng=(2.5, 12.4), at=5.24, sfx=[("bonk", 5.24)]); b = S(b, 9, "L04_0011311104", 7.4, rng=(7, 12.4), at=9.44, sfx=[("coin", 9.12), ("coin", 9.44)]); text(o + 1, b - .4, "trial and error, for points.", y=960); text(o + 7.5, b - .4, "reinforcement learning (PPO)", y=1020, size=36)
    row(b, "1 frank, then 4, 16, 256, all real tries. *256 franks, one brain*", "256 franks practice at once, and they share one brain.", b + 14)
    for k, L in ((1, 2), (2, 2), (4, 2), (16, 8)): b = tiles(b, L, [(i, "near", None, again(i), (0, 3)) for i in GRID[:k * k]], k, k)
    BOX.append((b - 7, b, [560, 480, 800, 120], E.CREAM, .92)); text(b - 7, b, "256 franks, one brain", y=505, size=64, fade=.25)
    c = b; row(b, "the wiggle, one more time. *he does what you pay him for.*", "he does exactly what you pay him for. even when it's dumb.", b + 13); b = S(b, 13, E.WIG, 4.5, cam=TOP, rng=(0, 11.8), at=8.5, z=(1.1, 1.3), sfx=[("coin", t) for t in (4.58, 4.92, 5.32, 5.86, 6.36, 6.84, 7.48, 7.72, 8.02, 8.28, 8.6, 9.08)]); text(c + .5, b - .4, "he does what you pay him for.", x=1450, y=960)
    c = b; row(b, "season, stove, flip, cheese, ketchup, top bun. *the planner picks whose turn it is*", "every job has its own brain, and a planner picks whose turn it is.", b + 15)
    for nm, id, t, cam in (("season", "jobs/season_01", .3, PAN), ("stove", "L06_0016226304", 2.0, STOVE), ("flip", "jobs/flip_16", .2, PAN), ("cheese", "jobs/cheese_12", .1, PAN), ("ketchup", "jobs/ketchup_11", 1.3, SAUCE), ("top bun", "jobs/bun_out_10", .8, PAN)): b = S(b, 2.5, id, t, cam=cam, rng=(max(0, t - .5), t + 2)); text(b - 2.5, b, nm, x=1750, y=300 if nm == "cheese" else 930, size=54, fade=.2)
    b = round(b); text(c + .3, b - .2, "the planner picks whose turn it is", x=1490, y=85, size=44); U = "jobs/full_486"; ev = [e["t"] for e in json.load(open(ROOT / f"runs/{U}.json"))["meta"]["events"] if e["type"] == "reached"]; ev = [ev[round(i * (len(ev) - 1) / 11)] for i in range(12)]
    c = b; row(b, "twelve jobs from one burger light up one after the other. *if every job works 8 out of 10 times, all twelve in a row work 7 out of 100 times.*", "a dozen jobs in a row. even if each one works 8 times out of 10, all of them together almost never do.", b + 24)
    b = tiles(b, 24, [(U, "near", SAUCE, [(0, max(0, e - 1.9)), (k * .9, max(0, e - 1.9)), (k * .9 + 5, e + .4)], (max(0, e - 2.5), e + 1)) for k, e in enumerate(ev)], 4, 3)
    for k in range(12): BOX.append((c, c + k * .9, [480 * (k % 4), 360 * (k // 4), 480, 360], E.CREAM, .8))
    BOX.append((c + 13, b, [0, 0, 1920, 1080], E.CREAM, .82)); text(c + 13.3, b - .3, "if every job works 8 out of 10 times,", y=460, size=60); text(c + 16, b - .3, "all twelve in a row work 7 out of 100 times.", y=550, size=60)
    music(o, (0, b - o, "low")); return b
def burger(o):
    U, X = "jobs/full_1191", "jobs/full_old1_178"; row(o, "*the whole burger*", "okay. everything in a row, in one take.", o + 10); b = S(o, 10, U, .3, cam=SAUCE, rng=(0, 10)); text(o + .3, o + 9, "the whole burger", x=470, y=100, size=84); row(b, "six fails, fast")
    for id, t, L, cam in (("jobs/burger_15", 40.0, 5, SAUCE), ("jobs/burger_48", 76.6, 5, SAUCE), ("jobs/burger_85", 2.8, 5, SAUCE), ("jobs/burger_24", 126.4, 5, SAUCE), ("jobs/full_old1_352", 119.2, 5, dict(az=170, el=35))): b = S(b, L, id, t, cam=cam, rng=(max(0, t - 1), t + 4), at=t + 1.4, sfx=[("bonk", t + 1.5)])
    b = S(b, 9, "L12_0780785664", 15.6, cam=SAUCE, rng=(13.6, 20.2), sfx=[("thud", 18.6)])
    f = b; row(b, "try 267, slow: the tomato lands on his glasses", "there's a tomato on his glasses. he's working through it.", b + 15); G = "jobs/full_267"; seg(b, b + 18, G, "fixed", [(0, 125.9), (2, 126.75), (12, 127.3), (13.5, 127.9), (18, 130.0)], cam=dict(pos=[.05, 1.45, 1.0], at=[.03, .62, .46], fov=25), n=267, rng=(123, 131.3), sfx=[("splat", 126.8)]); b += 18
    row(b, "everything is on the burger. he can't leave it alone, and takes it all apart (try 178 of the round before the pickle)", "everything's on. it's perfect. frank, walk away. frank. ... FRANK.", b + 21); w = b; b = S(b, 30, X, 118.9, cam=dict(az=170, el=35), rng=(118.5, 134), at=130.6, sfx=[("plop", 120.6), ("bonk", 127.2), ("whoosh", 130.5)])
    m = b; row(b, "the montage, the number flies to 1,191"); R = random.Random(3); N = sorted(R.sample([k for k in range(20, 1180) if k not in FLAG and k not in (486, 772)], 60)); got = []; lens = [2] * 3 + [1] * 14 + [.5] * 16
    for k in N:
        p = ROOT / f"runs/jobs/full_{k}.json"
        if not p.exists(): continue
        q = json.loads(p.read_text())["meta"]; ev = [e["t"] for e in q["events"] if e["type"] in ("flipped", "reached")]
        if not q.get("good") and ev and ev[-1] > 8: got.append((k, ev[-1]))
    got = [got[round(i * (len(got) - 1) / (len(lens) - 1))] for i in range(len(lens))]; last = 1
    for (k, t), d in zip(got, lens): seg(b, b + d, f"jobs/full_{k}", "near", run(t - (.5 if d > 1 else .2), d), cam=SAUCE, rng=(t - 1.5, t + 1.5), at=t, zoom=((0, 1.1), (d, 1.1))); NUM.append((b, b + d, (last, k), None)); last = k; b += d
    b = round(b); c = b; u = b; row(b, "one clean try from start to end, sped up. *one take. the slices were already cut, he learned cutting on its own.*", "one take. the slices were already cut for this one. everything else is him.", b + 18)
    seg(b, b + 44, U, "near", [(0, .3), (10, 5), (39, 173), (44, 181.4)], cam=SAUCE, n=1191, rng=(0, 187.9)); text(c + 2, c + 14, "one take. the slices were already cut,", x=1470, y=95); text(c + 2, c + 14, "he learned cutting on its own.", x=1470, y=150); b += 44
    e = b; row(b, "the music stops. the top bun goes on, slow, try 1,191"); b = S(b, 14, U, 182.9, 185.1, 1191, BEAUTY, "fixed", z=(1, 1.08)); SFX.append((b, "bigchop")); v = b
    row(b, "the music hits. he blinks. *3 clean ones in 1,191 tries*", "three. out of 1,191. he'd be fired by lunch.", b + 17); b = S(b, 17, U, 185.1, 187.0, 1191, BEAUTY, "fixed", z=(1.08, 1.2)); text(b - 14, b - .4, "3 clean ones in 1,191 tries", x=400, y=95, size=56)
    row(b, "the other two clean ones, try 486 and try 772")
    for k in (486, 772): e2 = [e["t"] for e in json.load(open(ROOT / f"runs/jobs/full_{k}.json"))["meta"]["events"] if e["type"] == "reached"][-1]; b = S(b, 7, f"jobs/full_{k}", e2 - 1.9, n=k, cam=BEAUTY, shot="fixed", rng=(e2 - 3, e2 + 1.6), sfx=[("plop", e2)])
    music(o, (0, 10, "low"), (10, f - o, "mid"), (f - o, w - o + 18, "low"), (m - o, u - o, "build"), (u - o, e - o, "mid"), (e - o, v - o, "out"), (v - o, b - o, "full")); return b
def ending(o):
    b = o; row(b, "the way here: real clips from his very first try to the burger"); P = [("L01_0000000000_first_ever", 1.2, None), ("L01_0000104448", .3, None), ("L01_0001505280", 7.4, None), ("L01_0001966080_passed", 4.2, None), ("L04_0005812224_b", 5.8, None), ("L04_0011311104", 8.9, None), ("L05_0012490752", 3.8, None), ("L05_0013344768", 3.6, dict(az=-60, el=17)), ("L06_0016226304", 2.3, STOVE),
         ("L07_0016478208", 2.8, dict(az=-70, el=27)), (E.WIG, 5, TOP), ("L07_0224870400", 1.6, TOP), ("L08_0272670720", .1, PAN), ("jobs/flip_16", .1, PAN), ("L09_0613797888", 39.2, BUN), ("jobs/bun_out_10", .8, PAN), ("L10_0652283904_b", 17.2, SAUCE), ("jobs/full_267", 126.4, SAUCE)]
    for id, t, cam in P: b = S(b, 2, id, t, cam=cam, rng=(max(0, t - 1), t + 2), at=t + .5)
    b = S(b, 8, "jobs/full_772", 235.2, cam=BEAUTY, shot="fixed", rng=(230, 239.4)); g = b
    row(b, "frank looks at us", "he did almost 7 million tries for this. you can do one click. like, comment, subscribe.", b + 20); b = S(b, 20, E.P, 0, shot="pose_front", rng=(0, 10))
    row(b, "one last dumb fail: he falls over twice and lies there"); d = next(p for p in json.load(open(ROOT / "footage/picks.json")) if p["name"] == "double_tumble"); b = S(b, 19, d["run"], d["from"], cam=d["cam"], rng=(d["from"], d["to"]), at=d["at"], sfx=[("thud", 2.4), ("thud", 5.9)], hold=2)
    music(o, (0, g - o, "full"), (g - o, g - o + 20, "low")); return b
def script(T, end):
    """video/script.md, straight from the cut"""
    c = lambda b: f"{int(b * BEAT) // 60}:{int(b * BEAT) % 60:02d}"; N = dict(intro="intro", walking="walking", grabbing="grabbing", opening="the jar and the fridge", stove="the stove", knife="the knife", patty="the patty", buns="the buns", sauce="the sauce", how="how it works", burger="the whole burger", ending="the end")
    keys = list(T); out = ["# the script for full_v1.mp4", "", f"{c(end)} long. The times are read straight from the cut. \"how long\" is your gap, the music is low there, and every gap has at least a second more than the line needs. \"...\" means wait. Your lines are ideas, say them your way.", ""]
    for i, k in enumerate(keys):
        z = T[keys[i + 1]] if i + 1 < len(keys) else end; out += [f"## {N[k]} ({c(T[k])} to {c(z)})", "", "| time | on screen | what i could say | how long |", "|---|---|---|---|"]
        for b0, what, line, b1 in E.ROWS:
            if T[k] <= b0 < z: q = f"\"{line}\"" + (" (cut off)" if line.endswith((" of", "gen")) else ""); out.append(f"| {c(b0)} | {what} | {q if line else '-'} | {f'{(b1 - b0) * BEAT:.0f} s' if line else '-'} |")
        out.append("")
    (ROOT / "video/script.md").write_text("\n".join(out) + "\n" + (ROOT / "editor_notes.md").read_text())
LATER = []
def later(*a, **k): LATER.append((a, k))
def room(T, end, beats=2):
    """more air in every gap: the last shot of a gap runs on, or plays a little slower if the recording is over. everything after it moves along"""
    cuts, D = {}, {}
    for b0, what, line, b1 in E.ROWS:
        last = [a for a, k in LATER if abs(a[1] - (b1 or 0)) < 1e-6]
        if line and b1 > 84 and not line.endswith((" of", "gen")) and last and all(a[1] - a[0] >= 3 for a in last): cuts[b1] = beats
    at = lambda t: t + sum(x for c, x in cuts.items() if t >= c - 1e-6)
    to = lambda t, e=1e-6: t + sum(x for c, x in cuts.items() if t > c + 1e-6 or (e > .1 and t >= c - e)) + (cuts.get(t, 0) if e < .1 else 0)
    for l in (E.NUM, E.MUS, E.BOX, E.CLOCK): l[:] = [(at(q[0]), to(q[1]), *q[2:]) for q in l]
    for q in TXT: q["b0"], q["b1"] = at(q["b0"]), to(q["b1"], .75)
    SFX[:] = [(at(q[0]), *q[1:]) for q in SFX]; E.ROWS[:] = [(at(q[0]), q[1], q[2], q[3] and to(q[3])) for q in E.ROWS]
    for a, k in LATER:
        b0, b1 = at(a[0]), to(a[1]); L, N = a[1] - a[0], b1 - b0
        if k.get("tiles"): tiles(b0, N, *a[2:]); continue
        keys = a[4]; id = a[2]
        if N > L + 1e-6:
            if id not in D: q = json.load(open(ROOT / f"runs/{id}.json")); D[id] = len(q["pos"]) / q["fps"]
            (x0, t0), (x1, t1) = keys[-2:]; v = (t1 - t0) / max(1e-6, x1 - x0); new = t1 + v * (N - L)
            if t1 == t0: keys = [*keys, (N, t1)]
            elif abs(v / BEAT - 1) < .05 and new < D[id] - .05: keys = [*keys, (N, new)]; k = dict(k, rng=(k["rng"][0], max(k["rng"][1], new + .1))) if k.get("rng") else k
            else: keys = [(x * N / L, t) for x, t in keys]
            if k.get("zoom"): k = dict(k, zoom=[(x * N / L, z) for x, z in k["zoom"]])
        E.seg(b0, b1, id, a[3], keys, **k)
    return {k: at(v) for k, v in T.items()}, to(end)
def build():
    global GRID, seg, tiles
    real, film = E.seg, tiles; E.seg = seg = later
    tiles = lambda b, L, *a: (LATER.append(((b, b + L, *a), dict(tiles=True))), b + L)[1]
    try: return cut(real, film)
    finally: E.seg = seg = real; tiles = film
def cut(real, film):
    global GRID, tiles, seg
    rows = [json.loads(l) for l in (ROOT / "runs/tries/second/L01.jsonl").read_text().splitlines()[:256]]; GRID = [f"taped/P2_L01_{m['try']:07d}" for m in rows]
    E.intro(); MUSIC.extend([(4, 50, "low"), (50, 84, "full")]); b = 84; T = {"intro": 0}
    for f in (walking, grabbing, opening, stove, E.knife, patty, buns, sauce, how, burger, ending): T[f.__name__] = b; b = f(b)
    E.seg = seg = real; tiles = film; T, b = room(T, b); E.RIGHT[0] = T["patty"]
    print({k: round(v * BEAT, 1) for k, v in T.items()}, "end", round(b * BEAT, 1), flush=True); script(T, b); return b
if __name__ == "__main__": E.main(build, "full_v1", free=True)
