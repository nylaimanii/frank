"""The music and the sounds for the new cut. All made here from plain math (sine waves and noise), nothing sampled or downloaded, so it's Nyla's own and fine on youtube."""
import numpy as np, wave
SR = 48000; rng = np.random.default_rng(7); hz = lambda m: 440 * 2 ** ((m - 69) / 12)
t_ = lambda s: np.arange(int(s * SR)) / SR
def lp(x, f):                                   # soft lowpass
    n = len(x); m = 2 * n; F = np.fft.rfftfreq(m, 1 / SR); return np.fft.irfft(np.fft.rfft(x, m) / (1 + (F / f) ** 4) ** .5, m)[:n]
hp = lambda x, f: x - lp(x, f)
noise = lambda s: rng.standard_normal(int(s * SR))
def kick(): t = t_(.32); return np.sin(2 * np.pi * (48 * t + 110 * .035 * (1 - np.exp(-t / .035)))) * np.exp(-t / .11) + .25 * lp(noise(.32), 5000) * np.exp(-t / .004)
def clap(): t = t_(.22); e = sum(np.exp(-np.clip(t - d, 0, 1) / .008) * (t >= d) for d in (0, .011, .022)) * .35 + np.exp(-t / .07) * .5; return hp(lp(noise(.22), 8000), 900) * e
def hat(d=.03, s=.1): t = t_(s); return hp(noise(s), 7500) * np.exp(-t / d)
def bass(m, s): t = t_(s); f = hz(m); return np.tanh(1.6 * (np.sin(2 * np.pi * f * t) + .35 * np.sin(4 * np.pi * f * t))) * np.minimum(1, t / .005) * np.exp(-t / .25) * np.minimum(1, (s - t) / .02)
def piano(ms, s, bright=1.):                    # short house chord
    t = t_(s); x = np.zeros(len(t))
    for m in ms:
        for h, a in ((1, 1), (2, .5), (3, .3), (4, .17), (5, .1), (6, .06)): x += a * (bright if h > 2 else 1) * np.sin(2 * np.pi * hz(m) * h * (1 + .0004 * h * h) * t + m) * np.exp(-t * (2.2 + 1.3 * h))
    return x * np.minimum(1, t / .003) * np.minimum(1, (s - t) / .03) / len(ms)
def pad(ms, s): t = t_(s); return sum(np.sin(2 * np.pi * hz(m) * t + m) + .3 * np.sin(2 * np.pi * hz(m) * 2.002 * t) for m in ms) / len(ms) * np.minimum(1, t / .15) * np.minimum(1, (s - t) / .2)
def pluck(m, s=.3): t = t_(s); return (np.sin(2 * np.pi * hz(m) * t) + .3 * np.sin(6 * np.pi * hz(m) * t) * np.exp(-t / .03)) * np.exp(-t / .09) * np.minimum(1, t / .002)
CH = [([57, 60, 64, 67, 71], 33), ([53, 57, 60, 64, 67], 29), ([55, 60, 64, 67, 71], 36), ([55, 59, 62, 64, 69], 31)]
TUNE = {0: 76, 3: 79, 6: 76, 10: 74, 12: 72, 16: 76, 19: 79, 22: 81, 26: 79, 32: 76, 35: 79, 38: 83, 42: 81, 44: 79, 48: 74, 51: 76, 54: 79, 58: 74}
def sounds():
    t = t_(.35); S = {}
    S["thud"] = np.sin(2 * np.pi * (55 * t + 2.2 * (1 - np.exp(-t / .03)))) * np.exp(-t / .09) * 1.1 + lp(noise(.35), 700) * np.exp(-t / .05) * .9
    S["bonk"] = np.sin(2 * np.pi * (170 * t + 3 * (1 - np.exp(-t / .02)))) * np.exp(-t / .05) * .55
    S["chop"] = hp(noise(.35), 2500) * np.exp(-t / .012) * .5 + np.sin(2 * np.pi * (140 * t + 2 * (1 - np.exp(-t / .01)))) * np.exp(-t / .045) * .8
    S["bigchop"] = np.concatenate([S["chop"] * 1.4, np.zeros(SR)]); u = t_(1.2); S["bigchop"][:len(u)] += hp(noise(1.2), 3000) * np.exp(-u / .35) * .3 + np.sin(2 * np.pi * 45 * u) * np.exp(-u / .25) * .9
    S["splat"] = lp(noise(.35), 1800) * np.exp(-t / .06) * (1 + .6 * np.sin(2 * np.pi * 31 * t)) * 1.3
    S["plop"] = np.sin(2 * np.pi * (260 * t + 500 * t * t)) * np.exp(-t / .04) * .7
    S["coin"] = (np.sin(2 * np.pi * 1318 * t) * (t < .05) + np.sin(2 * np.pi * 1760 * t) * (t >= .05)) * np.exp(-t / .07) * .16
    u = t_(.4); S["whoosh"] = hp(lp(noise(.4), 2600), 300) * np.sin(np.pi * u / .4) ** 2 * .35
    u = t_(.5); S["rewind"] = np.sin(2 * np.pi * (300 * u + 1500 * u * u)) * .18 * np.sign(np.sin(2 * np.pi * 34 * u)) * np.minimum(1, (.5 - u) / .05) + hp(noise(.5), 3000) * .06
    return S
def make(path, beats, beat, sections, sfx, voice=()):
    n = int((beats * beat + .1) * SR); M, D, X = np.zeros(n), np.zeros(n), np.zeros(n); duck = np.ones(n)     # music, drums, sounds
    def put(buf, b, x, g=1.):
        i = int(b * beat * SR); x = x[:max(0, n - i)]; buf[i:i + len(x)] += g * x
    K, C, H, O = kick(), clap(), hat(), hat(.09, .25); dip = t_(.26); dip = 1 - .6 * np.exp(-dip / .09)
    K4, K1 = lp(K, 400), lp(K, 160)
    for a, z, mode in sections:
        build = mode == "build"; mode = "full" if build else mode
        for q in range(int(a * 4), int(z * 4)):
            b = q / 4; q -= int(a * 4); k = q % 16; ms, root = CH[(q // 16) % 4]; first = q == 0; bar = 4 - (b - a) % 4; late = build and b >= z - 8
            if mode in ("low", "mid"):
                if k == 0 or first: put(M, b, pad(ms, min(bar, z - b) * beat), .11)
                if k in (3, 6, 10) : put(M, b, piano(ms, .3, .4), .10 if mode == "low" else .16)
                if k % 4 == 2: put(D, b, H, .035)
                if k % 4 == 0: put(D, b, K4, .20 if mode == "low" else .34)
                if mode == "mid" and k in (2, 5, 8, 11, 14): put(M, b, bass(root + 12, .18), .13)
            elif mode == "full":
                if k in (0, 3, 6, 10, 13): put(M, b, piano(ms, .34), .42)
                if k == 0 or first: put(M, b, pad(ms, min(bar, z - b) * beat), .12)
                if k % 4 == 0 and not (late and b >= z - 1): put(D, b, K, .85); i = int(b * beat * SR); m = min(len(dip), n - i); duck[i:i + m] = np.minimum(duck[i:i + m], dip[:m])
                if k % 8 == 4: put(D, b, C, .42)
                if k % 4 == 2: put(D, b, O, .20)
                put(D, b, H, .07 if q % 2 else .10)
                if k % 4 != 0 and k != 9: put(M, b, bass(root + (12 if k % 4 == 3 else 0), .2), .34)
                if q % 64 in TUNE: put(M, b, pluck(TUNE[q % 64]), .24); put(M, b + .75, pluck(TUNE[q % 64]), .08)
                if late and (b >= z - 4 or k % 2 == 0): put(D, b, C, .08 + .3 * (b - z + 8) / 8)
            elif mode == "out":                 # only his heart, then a rise into the last cut
                if q % 8 == 0: put(D, b, K1, .5); put(D, b + .3, K1, .32)
        if mode == "out":
            s = 8 * beat; u = t_(s); put(X, z - 8, hp(lp(noise(s), 9000), 1200) * (u / s) ** 3, .22); put(X, z - 8, np.sin(2 * np.pi * (180 * u + 420 * u * u * u / s / s / 3)) * (u / s) ** 2.5, .10)
    v = np.ones(n)                       # quieter while nyla talks
    for a, z in voice: i, j, r = int(a * beat * SR), int(z * beat * SR), int(.12 * SR); v[i:j] = .32; w0 = v[max(0, i - r):i]; w0[:] = np.minimum(w0, np.linspace(1, .32, len(w0))); w1 = v[j:j + r]; w1[:] = np.linspace(.32, 1, len(w1))
    loud = np.zeros(n, bool)
    for a, z, m in sections:
        if m in ("full", "build", "mid"): loud[int(a * beat * SR):int(z * beat * SR)] = True
    v[~loud] = 1; M *= v; D *= v
    S = sounds(); full = lambda b: any(a <= b < z and m in ("full", "build") for a, z, m in sections)
    for b, name in sfx: put(X, b, S[name], .5 if full(b) and name != "bigchop" else .7)
    end = np.ones(n); f = int(2.2 * SR); end[-f:] = np.linspace(1, 0, f) ** 1.5; m = M * duck * end; d = D * end
    w = int(.012 * SR); L = m + d + X; R = np.concatenate([np.zeros(w), .92 * m[:-w]]) * .5 + m * .5 + d + X
    y = np.tanh(np.stack([L, R], 1) * .95) * .86
    with wave.open(str(path), "wb") as f: f.setnchannels(2); f.setsampwidth(2); f.setframerate(SR); f.writeframes((y * 32767).astype("<i2").tobytes())
