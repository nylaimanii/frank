"""Silent tall clips of real tries for nyla to put a viral audio over: a setup, one clear moment, 2 seconds on his face. No words, no sound.
   python audio_clips.py [draft] [names]     -> video/tiktoks/audio_clips/NN_name_at_X.Xs.mp4  (draft: footage/tiktok/draft_NN.mp4 + a picture sheet)"""
import hashlib, json, subprocess as sp, sys
from pathlib import Path
ROOT = Path(__file__).parent; W = ROOT / "footage/tiktok"; OUT = ROOT / "video/tiktoks/audio_clips"; OUT.mkdir(parents=True, exist_ok=True)
DRAFT = "draft" in sys.argv; NAMES = [a for a in sys.argv[1:] if a != "draft"]
A = lambda az, el: dict(az=az, el=el)
X = lambda pos, at, fov: dict(pos=pos, at=at, fov=fov)
ease = lambda x: (lambda x: x * x * (3 - 2 * x))(max(0., min(1., x)))
def T(id, cam, parts, hold=2., push=.5, start=None, z=None, **k):
    """one try. parts: (from, to, speed). hold: how long his last picture stays while it goes in on his face. start: seconds before the end of the moving part when it goes in"""
    fr = [round(a + q / 30 * s, 4) for a, b, s in parts for q in range(round((b - a) / s * 30))]; m = len(fr); fr += [fr[-1]] * round(hold * 30); i0 = m - round((start or 0) * 30)
    zz = z(len(fr)) if z else [.92 * ease((q - i0) / 30 / push) + .08 * ease((q - i0) / max(1, len(fr) - i0)) if push else 0 for q in range(len(fr))]
    lo, hi = k.pop("span", (min(p[0] for p in parts), max(p[1] for p in parts))); fixed = cam and "pos" in cam
    return dict(n=len(fr), src=dict(id=id, shot="fixed" if fixed else "near", cam=cam, at=k.pop("at", (lo + hi) / 2), **{"from": max(0, lo - .2), "to": hi + .2}), frames=fr, z=[round(v, 4) for v in zz], **k)
def END(dur): n = round(dur * 30); return dict(n=n, src=dict(id="jobs/full_1191", posed=187.8, cam=X([-.35, 1.45, .72], [.04, .72, .43], 24)), frames=[q / 30 for q in range(n)], dx=-.12, k=.78, up=.5, z=[0] * n)
cut = lambda id, cam, t, d=.8, s=1., **k: T(id, cam, [(t, t + d * s, s)], hold=0, push=0, **k)
FALLS = [("L04_0005824512", 4.68), ("L04_0005928960", 6.12), ("L04_0006150144_b", 16.44), ("L04_0006488064", 5.52), ("L04_0006807552_b", 13.16), ("L04_0007673856", 7.52), ("L04_0005885952", 13.4), ("L04_0009363456", 3.88)]
# name: (pieces, (which piece, second in the try) of the big moment)
C = {
 "01_calm_while_the_stove_burns": ([T("jobs/burger_65", X([1.2, -.75, .85], [.6, .6, .27], 30), [(105.5, 109.8, 1)], z=lambda n: [1 - ease((q / 30 - 1.9) / .5) + .95 * ease((q / 30 - 4.3) / .6) for q in range(n)], dx=-.1, k=1.08, up=.52)], (0, 107.6)),
 "02_so_confident_then_flat_on_his_face": ([T("L05_0014032896", A(170, 35), [(.5, 2.9, 1)], hold=0, push=0, dx=.06, k=.85), T("L05_0014032896", None, [(2.9, 7, 1)], at=5, span=(0, 7))], (1, 4.7)),
 "03_kung_fu_knife": ([cut("L07_0023255040", A(-90, 20), 2.2, 1.2), cut("L07_0059553792", A(-90, 24), 4.3, .8), cut("L07_0048666624", A(-90, 24), 27.4, 1.0), cut("L07_0143671296", A(-90, 27), 3.0, .8), cut("L07_0016607232", A(-90, 20), 17.4, 1.2), cut("L07_0069058560", A(-140, 38), 11.2, .7), cut("L07_0052592640", A(-90, 22), 7.6, 1.0), cut("L07_0144525312", A(-90, 22), 2.1, .8), cut("L07_0058030080", A(-90, 24), 3.6, .9), T("L07_0095397888", A(-90, 35), [(29.0, 30.3, 1)], hold=2.3)], (9, 30.0)),
 "04_burger_falls": ([T("jobs/full_old1_178", A(170, 35), [(125.2, 129.6, 1), (129.6, 131.0, .35), (131.0, 131.5, 1)], dx=.2)], (0, 130.2)),
 "05_steals_the_patty": ([T("L08_0302407680", A(-170, 38), [(3.6, 10.2, 1)], hold=2.2, dx=-.13)], (0, 7.5)),
 "06_tongue_twerk_loop": ([T("jobs/full_758", X([.62, .42, .62], [1.75, -.5, .15], 30), [(189.72, 190.92, 1)], hold=0, push=0, k=1.12, dx=-.09) | {"hold": 18}] * 6, (0, 189.9)),
 "07_so_locked_in_so_bad": ([cut(i, None, t - .45, .95) for i, t in FALLS] + [T("L04_0007206912", None, [(2.6, 5.4, 1)])], (8, 3.6)),
 "08_the_slice_slides_off": ([T("jobs/full_770", A(170, 35), [(117.6, 124.5, 1)], k=.98)], (0, 121.0)),
 "09_upside_down_and_stays_there": ([T("L01_0000503808", None, [(0, 4.1, 1)], hold=2.6, up=.45, at=2.5)], (0, 1.4)),
 "10_ketchup_everywhere_but_the_bun": ([T("L10_0652283904_b", A(170, 50), [(1.4, 6.9, 1)], hold=2.2)], (0, 2.3)),
 "11_first_try_vs_perfect_burger": ([T("L01_0000000000_first_ever", None, [(0, 4.6, 1)], hold=0, push=0), END(4.4)], (1, 0)),
 "12a_stare_lettuce": ([T("L07_0060708864", A(-90, 20), [(1.4, 5.9, 1)], start=1.)], (0, 4.4)),
 "12b_stare_nothing_happened": ([T("L07_0057391104", A(-90, 20), [(27.3, 31.1, 1)], hold=2.4)], (0, 30.0)),
 "12c_stare_over_the_pan": ([T("L08_0236427264", A(-170, 38), [(.0, 4.95, 1)], start=.6)], (0, 4.3)),
}
def file(p): return W / (("draft_" if DRAFT else "") + hashlib.md5(json.dumps([p, 4], sort_keys=True).encode()).hexdigest()[:14] + ".mp4")
def moment(ps, w): i, t = w; f = ps[i]["frames"]; return (sum(p["n"] for p in ps[:i]) + min(range(len(f)), key=lambda q: (abs(f[q] - t), q))) / 30
ff = lambda *a: sp.run(["ffmpeg", "-y", "-v", "error", *map(str, a)], check=True, cwd=W)
if __name__ == "__main__":
    todo = {n: c for n, c in C.items() if not NAMES or n.split("_")[0] in NAMES}
    J = {str(file(p)): dict(p, out=str(file(p))) for c in todo.values() for p in c[0]}; J = sorted((j for f, j in J.items() if not Path(f).exists()), key=lambda j: -j["n"]); print(len(J), "to film")
    if J: (W / "list2.json").write_text(json.dumps(J)); sp.run(["node", "tall_film.mjs", str(W / "list2.json"), "6", "1" if DRAFT else "16"], cwd=ROOT, check=True)
    for name, (ps, w) in todo.items():
        t = moment(ps, w); secs = sum(p["n"] for p in ps) / 30; nr = name.split("_")[0]; (W / "clip.txt").write_text("".join(f"file '{file(p)}'\n" for p in ps)); out = W / f"draft_{nr}.mp4" if DRAFT else OUT / f"{name}_at_{t:.1f}s.mp4"
        if not DRAFT: [f.unlink() for f in OUT.glob(f"{nr}_*_at_*.mp4") if f != out]
        ff("-f", "concat", "-safe", 0, "-i", "clip.txt", "-an", "-c:v", "libx264", "-preset", "ultrafast" if DRAFT else "slow", "-crf", 23 if DRAFT else 16, "-pix_fmt", "yuv420p", "-r", 30, "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", "-movflags", "+faststart", out)
        ff("-i", out, "-vf", f"fps=2,scale=150:-1,tile={int(secs * 2 + .5)}x1", "-frames:v", 1, W / f"sheet_{nr}.png"); print(name, f"{secs:.1f}s, moment {t:.2f}")
