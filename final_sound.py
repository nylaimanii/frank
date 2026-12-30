"""The sound of final_v1: nyla's own voice, untouched in time, the same volume all the way, and the four songs under it. Recording time + the 22 empty seconds for the list."""
import json, os, subprocess as sp
from pathlib import Path
import numpy as np
from scipy import signal as sg
import soundfile as sf
ROOT = Path(__file__).parent; F = ROOT / "footage/final"; SR = 48000; REC, LIST0, LIST, END = 839.4, 22.5, 22., 20.; TOTAL = REC + LIST + END
VOICE, UNDER, UP, EMPTY = -13.8, -35.5, -19.8, -28.                          # LUFS: her voice, music under it, music when she's quiet, music in the two empty parts
SONGS = dict(morning="Grieg - Morning Mood (by Grieg)", gym="Kevin MacLeod - Gymnopedie No 1", hab="Bizet - Habanera (by Bizet)", hall="Kevin MacLeod - Hall of the Mountain King")
NEW = lambda t: t if t < LIST0 else t + LIST                             # recording time -> time in the final video
def dec(p, ch=1, af=None): return np.frombuffer(sp.run(["ffmpeg", "-v", "error", "-i", str(p), "-map", "0:a:0", *(["-af", af] if af else []), "-ac", str(ch), "-ar", str(SR), "-f", "f32le", "-"], capture_output=True, check=True).stdout, np.float32).reshape(-1, ch).astype(np.float64)
KA = sg.bilinear_zpk
def kw(x):
    b1, a1 = [1.53512485958697, -2.69169618940638, 1.19839281085285], [1, -1.69065929318241, .73248077421585]; b2, a2 = [1., -2., 1.], [1, -1.99004745483398, .99007225036621]; return sg.lfilter(b2, a2, sg.lfilter(b1, a1, x, axis=0), axis=0)
def lufs(x): y = kw(x); return -.691 + 10 * np.log10(np.mean(y ** 2) * (1 if x.ndim == 1 else x.shape[1]) + 1e-12)      # one channel or two, no gate
HOP = 480
def level(x, win): y = kw(x if x.ndim == 1 else x.mean(1)) ** 2; n = len(y) // HOP; p = y[:n * HOP].reshape(n, HOP).mean(1); k = np.hanning(int(win * 100) + 2)[1:-1]; return p, np.convolve(p, k / k.sum(), "same")
def spoken(x):
    """where she talks: [[start, end], ...], pauses under .15 s don't count"""
    p, _ = level(x, .1); on = np.convolve(p, np.ones(3) / 3, "same") > 10 ** -4.6; o = []; i = 0
    while i < len(on):
        if on[i]:
            j = i
            while j < len(on) and on[j]: j += 1
            if o and i - o[-1][1] < 15: o[-1][1] = j
            elif 1: o.append([i, j])
            i = j
        else: i += 1
    return [[a / 100, b / 100] for a, b in o if b - a > 8]
def even(x, target=VOICE):
    """the same volume all the way: a slow ride over whole phrases, a faster one inside them, then a soft compressor"""
    p, _ = level(x, .1); act = p > 10 ** -4.6
    def ride(p, w): k = np.hanning(int(w * 100) + 2)[1:-1]; a = np.convolve(act * p, k, "same") / np.maximum(np.convolve(act, k, "same"), 1e-3); return -.691 + 10 * np.log10(a + 1e-9)
    n = len(p); idx = np.arange(n); g = np.zeros(n)
    for w, lo, hi in ((3., -22, 20), (.9, -9, 9)):
        want = np.clip(target - ride(p * 10 ** (g / 10), w), lo, hi); want = np.interp(idx, idx[act], want[act]); g += np.convolve(np.pad(want, 15, "edge"), np.hanning(31) / np.hanning(31).sum(), "valid")
    y = x * 10 ** (np.interp(np.arange(len(x)), idx * HOP + HOP / 2, g) / 20)
    e = np.sqrt(sg.lfilter([.004], [1, -.996], y ** 2)); th = 10 ** (-13 / 20); c = np.minimum(1, (th / np.maximum(e, 1e-6)) ** .5); y = y * sg.filtfilt([.01], [1, -.99], c)
    p2, _ = level(y, .1); return y * 10 ** ((target - (-.691 + 10 * np.log10(p2[act[:len(p2)]].mean()))) / 20)
CLEAN = "adeclip=w=55:o=75:t=2,highpass=f=75,afftdn=nr=8:nf=-52,equalizer=f=250:t=q:w=1:g=-1.5"
LATE = 1199                                                                 # the noise cleaner delays the sound by this many samples (25 ms), measured. cut off again so every word stays exactly where she said it
def clean(p): x = dec(p, 1, CLEAN + ",apad=pad_len=2400")[:, 0]; return x[LATE:LATE + len(x) - 2400]
def limit(x, top=.80):
    """no clipping: looks ahead 5 ms. top is below 0 dB so the peaks between samples stay under too"""
    pk = np.abs(sg.resample_poly(x, 4, 1, axis=0)).reshape(len(x), 4, -1).max((1, 2)); need = np.minimum(1, top / np.maximum(pk, 1e-9)); from scipy.ndimage import minimum_filter1d
    g = minimum_filter1d(need, 481); k = np.hanning(481); g = np.convolve(np.pad(g, 240, "edge"), k / k.sum(), "valid"); return x * np.minimum(g, 1)[:, None]
def song(name):
    x = dec(ROOT / f"video/music/{SONGS[name]}.mp3", 2); p, s = level(x, 6.); s = -.691 + 10 * np.log10(s + 1e-9); k = .45 if name == "hall" else .85; loud = np.percentile(s, 95) if name == "hall" else np.median(s)
    s = np.maximum(s, loud - 26); g = (loud - s) * k - loud - 3.0; x = x * 10 ** (np.interp(np.arange(len(x)), np.arange(len(g)) * HOP, g) / 20)[:, None]                    # about 0 LUFS now
    from scipy.ndimage import minimum_filter1d
    for _ in range(2): q = -.691 + 10 * np.log10(level(x, .3)[1] * 2 + 1e-9); c = minimum_filter1d(-np.maximum(0, q - 2.), 41); k = np.hanning(41); c = np.convolve(np.pad(c, 20, "edge"), k / k.sum(), "valid"); x = x * 10 ** (np.interp(np.arange(len(x)), np.arange(len(c)) * HOP, c) / 20)[:, None]      # no sudden bursts, her voice stays the loudest
    return x
def ramp(points, n):
    """[(time, dB), ...] with soft bends"""
    t = np.arange(n) / 100; P = sorted(points); a = np.interp(t, [q[0] for q in P], [q[1] for q in P]); k = np.hanning(25); return np.convolve(np.pad(a, 12, "edge"), k / k.sum(), "valid")

DIPS = json.loads((F / "dips.json").read_text())                            # (her line, start, end): the music almost goes away for these. not on github, they're her words
def plan(rows):
    """which song plays when, in recording time. fails: gymnopedie. time lapses, cheating and wins: habanera. the knife works and the last burger: mountain king"""
    o = [(0., "morning")]
    cheat = {("grabbing", "change"), ("knife", "change"), ("patty", "change")}
    for r in rows:
        t, k = r["f"] / 30, (r["step"], r["kind"])
        if r["step"] in ("open", "end"): s = "morning"
        elif k == ("knife", "after") and t > 425 or r["step"] == "knife" and t > 430 or k == ("burger", "best"): s = "hall"
        elif k in cheat or r["kind"] in ("lapse", "win", "best", "after") or k == ("sauce", "first"): s = "hab"
        else: s = "gym"
        if s != o[-1][1]: o.append((t, s))
    return o
START = dict(morning=0., gym=0., hab=8., hall=0.); LAST = dict(morning=205., gym=178., hab=117., hall=143.)
HIT = 97.9                                                                  # the second in the song where mountain king is all the way loud
KNIFE_HIT, BUN_HIT = 435., 828.4                                            # his first whole job, second cut. the top bun lands
def music(rows, talk, n, extra):
    P = plan(rows); lib = {s: song(s) for s in SONGS}; at = dict(START); out = np.zeros((n, 2)); used = []; X = .45
    for i, (t, s) in enumerate(P):
        e = P[i + 1][0] if i + 1 < len(P) else REC; a, b = NEW(t) if t != LIST0 else t, (NEW(e) if i + 1 < len(P) else TOTAL); L = b - a
        if s == "hall": p = HIT - ((KNIFE_HIT if t < 600 else BUN_HIT) - t)
        elif s == "morning" and t > 1: p = 116.
        else: p = at[s] if at[s] + L < LAST[s] else START[s]
        at[s] = p + L; a0, b0 = max(0, a - X), min(TOTAL, b + X); k0 = int((p - (a - a0)) * SR); m = int(round((b0 - a0) * SR)); idx = np.arange(m) + k0; w = np.where((idx >= 0) & (idx < len(lib[s])), 1., 0.); y = lib[s][np.clip(idx, 0, len(lib[s]) - 1)] * w[:, None]
        f = int(2 * X * SR); u = np.sin(np.linspace(0, np.pi / 2, f)); 
        if a > 0: y[:f] *= u[:, None]
        if b < TOTAL: y[-f:] *= u[::-1, None]
        i0 = int(round(a0 * SR)); y = y[:n - i0]; out[i0:i0 + len(y)] += y; used.append((a, b, s, p))
    B = []                                                                  # she's talking: pauses up to 1.5 s count as talking
    for a, b in sorted([[NEW(a), NEW(b)] for a, b in talk] + extra):
        if B and a - B[-1][1] <= 1.5: B[-1][1] = b
        else: B.append([a, b])
    pts, ups = [(0, UNDER + 7), (max(.05, B[0][0] - .25), UNDER)], []
    for i, (a, b) in enumerate(B):
        nx = B[i + 1][0] if i + 1 < len(B) else TOTAL + 9
        quiet = lambda t: EMPTY if (LIST0 - .3 <= t < LIST0 + LIST) or t >= NEW(REC) - 1.5 else UP - (6 if nx - b < 3 else 0)
        pts += [(b + .25, UNDER)]; lv = quiet(b + .6)
        if nx - b > 1.5: r = min(1.3, (nx - b) / 2.5); pts += [(b + .25 + r, lv), (max(b + .25 + r + .01, nx - .95), lv)]; ups.append((b, nx, lv))
        if nx < TOTAL: pts += [(nx - .25, UNDER)]
    g = ramp(pts, int(TOTAL * 100) + 1); t = np.arange(len(g)) / 100; tk = lambda x: np.interp(x, t, np.arange(len(t)))
    talking = np.zeros(len(t), bool)
    for a, b in B: talking |= (t > a - .3) & (t < b + .3)
    k0, k1 = NEW(KNIFE_HIT), NEW(448.0); w = (t > NEW(428.3)) & (t < k0) & ~talking; g[w] = np.minimum(g[w], np.interp(t[w], [NEW(428.3), k0 - .12, k0], [-24.3, -22.3, -17.3])); w = (t >= k0) & (t < k1) & ~talking; g[w] = np.maximum(g[w], -17.3)
    b0 = NEW(831.95); w = (t > b0) & (t < b0 + 1.2); g[w] = np.maximum(g[w], np.interp(t[w], [b0, b0 + .35, b0 + .8, b0 + 1.2], [UNDER, -22, -22, UNDER]))
    for _, a, b in DIPS: a, b = NEW(a), NEW(b); g = np.minimum(g, np.interp(t, [a - .75, a - .15, b, b + 1.4], [0, -50, -50, 0]))
    g = np.minimum(g, np.interp(t, [TOTAL - 2.5, TOTAL - .15], [0, -70])); k = np.hanning(15); g = np.convolve(np.pad(g, 7, "edge"), k / k.sum(), "valid")
    out *= 10 ** (np.interp(np.arange(n) / SR, t, g) / 20)[:, None]; return out, used, B, ups, g
def build(rows, out):
    global LIST, END, TOTAL
    n = int(round(TOTAL * SR)); V = F / "voice.npy"
    if not V.exists():
        x = clean(ROOT / "video/nyla/recording.mov"); talk = spoken(x); np.save(V, np.concatenate([even(x), np.zeros(SR)])); (F / "talk.json").write_text(json.dumps(talk))
    x, talk = np.load(V), json.loads((F / "talk.json").read_text()); x = x[:int(REC * SR)]; v = np.zeros(n); c = int(LIST0 * SR); v[:c] = x[:c]; v[c + int(LIST * SR):c + int(LIST * SR) + len(x) - c] = x[c:]; extra = []
    for name, t0, room in (("list", LIST0, LIST), ("end", NEW(REC), END)):
        p = Path(os.environ.get("NEW_AUDIO", ROOT / "video/nyla")) / f"{name}.m4a"
        if p.exists(): y = clean(p); tk = spoken(y); y = even(y); assert tk[-1][1] < room, f"{name}.m4a is {tk[-1][1]:.1f} s, there is room for {room}"; y = y[:int(room * SR)]; i = int(t0 * SR); v[i:i + len(y)] += y; extra += [[t0 + a, t0 + b] for a, b in tk]
    m, used, B, ups, g = music(rows, talk, n, extra); mix = v[:, None] + m; s = limit(mix); sf.write(out, s, SR, subtype="PCM_24"); sf.write(F / "only_voice.wav", v, SR, subtype="PCM_24"); sf.write(F / "only_music.wav", m, SR, subtype="PCM_24")
    (F / "sound.json").write_text(json.dumps(dict(used=used, talk=B, ups=ups, dips=[(q, NEW(a), NEW(b)) for q, a, b in DIPS]))); return s
if __name__ == "__main__":
    build(json.load(open(F / "cut.json"))["rows"], F / "sound.wav")
