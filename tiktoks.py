"""Eight tall clips from final_v2 for tiktok: nyla's own voice in her own timing, frank filmed again in 1080x1920 (tall_film.mjs), her words as captions.
   python tiktoks.py film [draft] [names]     then with footage/final/venv:  python tiktoks.py cut [draft] [names]
All times are seconds in her first recording (+22 after 22.5 is the time in final_v2). Nothing is sped up, only quiet parts between two lines are left out."""
import base64, hashlib, json, subprocess as sp, sys
from pathlib import Path
ROOT = Path(__file__).parent; F = ROOT / "footage/final"; W = ROOT / "footage/tiktok"; W.mkdir(exist_ok=True); OUT = ROOT / "video/tiktoks"; OUT.mkdir(exist_ok=True)
SEG = json.load(open(F / "cut.json"))["seg"]; DRAFT = "draft" in sys.argv; NAMES = [a for a in sys.argv[2:] if a != "draft"]
def src(i): j = SEG[i]["job"]; return {k: j.get(k) for k in ("id", "shot", "cam", "from", "to", "at", "ring", "still", "tongue")}
def P(i, t0, dur, speed=1., **k): n = round(dur * 30); return [dict(n=n, src={**src(i), **k.pop("src", {})}, frames=[round(t0 + q / 30 * speed, 4) for q in range(n)], **k)]      # a piece of one try
def O(a, b, **k):                                                          # the same pictures as in final_v2
    o = []; f0, f1 = round(a * 30), round(b * 30)
    for s in SEG:
        x, y = max(f0, s["f0"]), min(f1, s["f1"])
        if x < y:
            j = s["job"]; r = slice(x - s["f0"], y - s["f0"])
            o.append(dict(n=y - x, src=dict(shot="fixed", cam=j["cam"], ring=j["ring"], **{"from": 0}), ids=j["ids"], picks=j["picks"][r], **k) if "picks" in j else dict(n=y - x, src=src(SEG.index(s)), frames=[q[0] for q in j["frames"]][r], **k))
    return o
END = lambda dur, **k: [dict(n=round(dur * 30), src=dict(id="jobs/full_1191", posed=187.8, cam=dict(pos=[-.35, 1.45, .72], at=[.04, .72, .43], fov=24)), frames=[q / 30 for q in range(round(dur * 30))], **k)]
def SPLIT(top, bottom): return [dict(n=sum(p["n"] for p in top), top=[{**p, "h": 960} for p in top], bottom=[{**p, "h": 960} for p in bottom])]
SLOW = (100, 20)                                                            # the slow replay in 7: from the side, so you see his face and the pulling
C = {
 "1_what_is_this_guy_doing": dict(voice=[(402.4, 409.4), (421.7, 426.7), (447.9, 457.8)], song=("hall", 97.9 - 14.4), pics=O(402.4, 409.4, dx=-.14, k=1.05) + O(421.7, 426.7, dx=-.06) + O(446.5, 449.3) + O(449.3, 456.4, dx=-.17, k=1.12)),
 "2_he_is_okay": dict(voice=[(489.3, 505.1)], song=("gym", 0), pics=P(9, 1.4, 1.9) + P(59, 5.0, 2.0) + P(42, 3.5, 1.9) + P(34, 2.9, 1.9) + P(16, 10.9, 1.9) + P(74, 4.9, 6.2, dx=-.13)),
 "3_never_been_a_frog": dict(voice=[(.55, 22.05)], song=("gym", 0), pics=P(42, 3.6, 1.9) + END(3.3, dx=-.08) + P(5, .5, 1.75) + P(1, .5, 1.6, fix=[960, 540, 1500]) + P(0, .5, 1.6, fix=[960, 540, 1500]) + P(2, .5, 1.65, fix=[960, 540, 1500], up=.56) + P(5, 2., 1.9, k=.66, up=.47) + P(4, .5, 2.4) + P(3, 1.1, 3.3) + P(16, 10.6, 2.1)),
 "4_try_again": dict(voice=[(719.5, 734.9), (747.5, 754.2)], song=("gym", 0), pics=P(102, 124.9, 5.5) + O(725.0, 734.9) + P(107, 123.17, 6.7)),
 "5_condiments": dict(voice=[(631.4, 646.0), (649.4, 655.0), (684.2, 690.6)], song=("gym", 0), pics=P(93, 13.2, 6.2) + P(91, 3.6, 8.4) + P(95, 2.3, 5.6) + P(98, 0., 3.8) + O(688.6, 691.2)),
 "6_first_try_last_try": dict(voice=[(28.3, 37.0), (44.9, 49.6), (826.8, 838.3)], song=("gym", 0), song2=("hall", 97.9 - 1.6, 13.4), pics=P(6, 1.9, 3.1) + P(9, .3, 4.1) + P(16, 10.9, 1.5) + P(12, 2., 2.2) + P(18, 7.4, 2.5) + SPLIT(P(6, 1.9, 3.1, k=.62) + P(9, .3, 4.1, k=.62) + P(16, 9.2, 3.8, k=.62) + P(6, 3.6, .5, k=.62), P(112, 183.4, 3.8, k=.62, dx=-.12, up=.5) + END(7.7, k=.62, dx=-.12, up=.5))),
 "7_no_words": dict(voice=[], secs=15.2, pics=P(109, 186.4, 5.4, src={"from": 186, "to": 195}, k=1.1, dx=.06) + P(109, 187.6, 7.6, .5, src={"from": 186, "to": 195, "cam": dict(az=SLOW[0], el=SLOW[1]), "at": 190}, k=1.15, dx=.16) + P(109, 191.4, 2.2, src={"from": 186, "to": 195})),
 "8_is_it_perfect": dict(voice=[(235.2, 244.9), (255.6, 265.1)], song=("gym", 0), pics=P(34, 2.6, 2.4) + O(228., 230.2) + O(237.3, 242.4) + O(255.6, 264.3) + P(37, 3.6, .8)),
}
def pieces(c): return [q for p in c["pics"] for q in (p["top"] + p["bottom"] if "top" in p else [p])]
def file(p): return W / (("draft_" if DRAFT else "") + hashlib.md5(json.dumps([p, 3], sort_keys=True).encode()).hexdigest()[:14] + ".mp4")
def film():
    J = {str(file(p)): dict(p, out=str(file(p))) for n, c in C.items() if not NAMES or n[0] in NAMES for p in pieces(c)}; J = sorted((j for f, j in J.items() if not Path(f).exists()), key=lambda j: -j["n"]); print(len(J), "to film")
    if J: (W / "list.json").write_text(json.dumps(J)); sp.run(["node", "tall_film.mjs", str(W / "list.json"), "6", "2" if DRAFT else "16"], cwd=ROOT, check=True)
def ff(*a): sp.run(["ffmpeg", "-y", "-v", "error", *map(str, a)], check=True, cwd=W)
def captions(c, name):
    """her words, 1 to 4 at a time, each group there exactly while she says it"""
    all_ = json.load(open(W / "words.json")); o, at = [], 0.
    for a, b in c["voice"]:
        ws = [w for w in all_ if w["s"] >= a - .05 and w["e"] <= b + .3]; ph, g = [], []
        for w in ws:
            if ph and ph[-1][-1]["w"][-1] not in ".?!" and w["s"] - ph[-1][-1]["e"] < .4: ph[-1].append(w)
            else: ph.append([w])
        for q in ph:                                                       # the most even way to break a sentence, no lonely little words
            best = [(0, [])] + [None] * len(q)
            for i in range(1, len(q) + 1):
                for k in range(max(0, i - 5), i):
                    L = len(" ".join(w["w"] for w in q[k:i])); cost = best[k][0] + (L - 15) ** 2 + (0 if q[i - 1]["w"][-1] in ",.?!" else 25 if len(q[i - 1]["w"]) > 3 else 60) + (4000 if L > 23 else 0)
                    if best[i] is None or cost < best[i][0]: best[i] = (cost, best[k][1] + [q[k:i]])
            g += best[-1][1]
        for i, x in enumerate(g): nx = g[i + 1][0]["s"] if i + 1 < len(g) else b; o.append((at + x[0]["s"] - a, at + min(nx, x[-1]["e"] + .3) - a, " ".join(w["w"] for w in x).lower().rstrip(".,")))
        at += b - a
    return o
def cut(name):
    import numpy as np, soundfile as sf, final_sound as S; SR = S.SR; c = C[name]; n = sum(p["n"] for p in c["pics"]); secs = n / 30; want = sum(b - a for a, b in c["voice"]) or c["secs"]; assert abs(secs - want) < .05, (name, secs, want)
    V = sf.read(F / "v2_voice.wav")[0]; m = int(secs * SR); v = np.zeros(m); at = 0.; joins = []; fade = int(.012 * SR)
    for a, b in c["voice"]:
        x = V[int(S.NEW(a) * SR):int(S.NEW(b) * SR)].copy(); x[:fade] *= np.linspace(0, 1, fade); x[-fade:] *= np.linspace(1, 0, fade); i = int(at * SR); x = x[:m - i]; v[i:i + len(x)] += x; at += b - a; joins.append(at)
    mus = np.zeros((m, 2)); cap = captions(c, name)
    if c["voice"]:
        t = np.arange(m) / SR; X = .4
        for k, (s, p, a, b) in enumerate([(*c["song"], 0, c["song2"][2] if "song2" in c else secs)] + ([(*c["song2"], secs)] if "song2" in c else [])):
            lib = S.song(s); idx = np.arange(m) + int((p - a) * SR); ok = (idx >= 0) & (idx < len(lib)); mus += lib[np.clip(idx, 0, len(lib) - 1)] * (ok * np.interp(t, [a - X, a + (X if a else 0) + 1e-6 - (0 if a else X), b - X, b + X] if a or b < secs else [-1, 0, secs, secs + 1], [0, 1, 1, 0] if b < secs or a else [1, 1, 1, 1]))[:, None]
        talk = S.spoken(v); B = []
        for a, b in talk:
            if B and a - B[-1][1] <= 1.: B[-1][1] = b
            else: B.append([a, b])
        g = np.full(int(secs * 100) + 2, -20.); q = np.arange(len(g)) / 100
        for a, b in B: g = np.minimum(g, np.interp(q, [a - .5, a - .15, b + .2, b + .9], [-20, -35.5, -35.5, -20]))
        h = np.hanning(21); g = np.convolve(np.pad(g, 10, "edge"), h / h.sum(), "valid"); mus *= 10 ** (np.interp(t, q, g) / 20)[:, None]
    e = int(.02 * SR); mix = S.limit(v[:, None] + mus) if c["voice"] else mus; mix = mix * (10 ** ((-14 - S.lufs(mix)) / 20) if c["voice"] else 1); mix[-e:] *= np.linspace(1, 0, e)[:, None]; sf.write(W / f"{name}.wav", mix, SR, subtype="PCM_24")
    font = base64.b64encode((ROOT / "web/vendor/fonts/fraunces-latin-wght-normal.woff2").read_bytes()).decode(); y = lambda s: 960 if "top" in c["pics"][-1] and s >= secs - c["pics"][-1]["n"] / 30 - .05 else 1255
    items = [(f"{name}_{i}.png", s, y(a)) for i, (a, b, s) in enumerate(cap)]
    (W / f"{name}.mjs").write_text("import { chromium } from 'playwright-core'; const L = " + json.dumps(items) + ", b = await chromium.launch({ channel: 'chrome' }), p = await b.newPage({ viewport: { width: 1080, height: 1920 } }); await p.setContent(`<style>@font-face{font-family:F;src:url(data:font/woff2;base64," + font + ");font-weight:100 900}body{margin:0;background:transparent}div{position:absolute;left:110px;width:800px;text-align:center;transform:translateY(-50%);font:700 112px/1.0 F;letter-spacing:-.02em;color:#f5efe4;paint-order:stroke;-webkit-text-stroke:16px #231c16;stroke-linejoin:round}</style><div></div>`); await p.evaluate(() => document.fonts.load('700 112px F')); await p.screenshot({ path: '" + f"{name}_none.png" + "', omitBackground: true }); for (const [f, s, y] of L) { await p.evaluate(([s, y]) => { const d = document.querySelector('div'); d.textContent = s; d.style.top = y + 'px'; }, [s, y]); await p.screenshot({ path: f, omitBackground: true }); } await b.close();")
    (W / "node_modules").exists() or (W / "node_modules").symlink_to(ROOT / "node_modules"); sp.run(["node", f"{name}.mjs"], cwd=W, check=True)
    fr = [f"{name}_none.png"] * n
    for (f, _, _), (a, b, _) in zip(items, cap): fr[round(a * 30):round(b * 30)] = [f] * (min(n, round(b * 30)) - round(a * 30))
    (W / f"{name}.txt").write_text("".join(f"file '{f}'\nduration 0.033333\n" for f in fr[:n])); ins, fc, lab = [], [], ""; k = 0
    def one(p, h=1920):
        nonlocal k; ins.extend(["-i", str(file(p))]); fc.append(f"[{k}:v]trim=end_frame={p['n']},setpts=PTS-STARTPTS,setsar=1[p{k}]"); k += 1; return f"[p{k - 1}]"
    for p in c["pics"]:
        if "top" in p: a = [one(q) for q in p["top"]]; b = [one(q) for q in p["bottom"]]; fc += [f"{''.join(a)}concat=n={len(a)}:v=1[top]", f"{''.join(b)}concat=n={len(b)}:v=1[bot]", "[top][bot]vstack,setsar=1[spl]"]; lab += "[spl]"
        else: lab += one(p)
    o = OUT / f"{name}.mp4" if not DRAFT else W / f"draft_{name}.mp4"
    ff(*ins, "-f", "concat", "-safe", 0, "-i", f"{name}.txt", "-i", f"{name}.wav", "-filter_complex", ";".join(fc) + f";{lab}concat=n={len(c['pics'])}:v=1,fps=30[v0];[{k}]fps=30,format=rgba[t];[v0][t]overlay=0:0:format=auto:eof_action=repeat,format=yuv420p[v]", "-map", "[v]", "-map", f"{k + 1}:a", "-frames:v", n, "-t", secs, "-r", 30, "-c:v", "libx264", "-preset", "fast", "-crf", 17, "-color_range", "tv", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-c:a", "aac", "-b:a", "256k", "-ar", 48000, "-movflags", "+faststart", o)
    print(name, round(secs, 2), "s, joins", [round(float(x), 1) for x in joins], "| " + " / ".join(s for _, _, s in cap), flush=True)
if __name__ == "__main__":
    if sys.argv[1] == "film": film()
    else:
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(3) as T: list(T.map(cut, [n for n in C if not NAMES or n[0] in NAMES]))
