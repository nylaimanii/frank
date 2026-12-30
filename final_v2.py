"""final_v2: final_v1 with nyla's new voice from recording2 in the list and at the end, "*toe pads." and three dead stops of the music. final_v1 is only read, never written.
   python final_v2.py sound     (with footage/final/venv)      python final_v2.py picture"""
import json, subprocess as sp, sys
from pathlib import Path
ROOT = Path(__file__).parent; F = ROOT / "footage/final"
STOPS = [(409.55, 411.2, "the knife, try 166,177: the lettuce lands on his face"), (533.3, 534.9, "the patty, try 1,425,638: he lands on his head and stays there"), (788.35, 789.65, "the whole burger, try 1,250: he jumps after the patty, the kitchen is empty")]
TOE = (349.7, 351.7333)                                                      # "*toe pads.", from the word "frog" to the end of that shot
def sound():
    import numpy as np, soundfile as sf, final_new, final_sound as S; from scipy import signal as sg; SR = S.SR
    raw, r, v = final_new.main(); n = int(round(S.TOTAL * SR)); parts = [(22.6, 40.5), (860.35, 879.)]; new = np.zeros(n); extra = []
    old = np.load(F / "voice.npy")[:int(S.REC * SR)]; talk = json.loads((F / "talk.json").read_text())
    def tone(x): f, p = sg.welch(x, SR, nperseg=4096); return f, p
    f, po = tone(np.concatenate([old[int(a * SR):int(b * SR)] for a, b in talk])); tmp = []
    for a, b in parts:
        w = F / f"new_{int(a)}.wav"; sf.write(w, np.concatenate([raw[int(a * SR):int(b * SR)], np.zeros(4800)]), SR, subtype="FLOAT"); y = S.clean(w); tmp.append((a, y, S.spoken(y)))
        print("clipped in the recording:", int((abs(r[int(a * SR):int(b * SR)]) > .985).sum()), "| first word", round(a + tmp[-1][2][0][0], 2), "last", round(a + tmp[-1][2][-1][1], 2))
    ys = np.concatenate([S.even(y)[int(p * SR):int(q * SR)] for _, y, t in tmp for p, q in t]); pn = tone(ys)[1]; g = 10 * np.log10(po / pn); bands = np.geomspace(90, 12000, 22); gb = np.array([g[(f > c / 1.15) & (f < c * 1.15)].mean() for c in bands]); gb = np.clip(np.convolve(np.pad(gb, 1, "edge"), [.25, .5, .25], "valid"), -7, 7); print("tone, dB per band:", gb.round(1))
    fir = sg.firwin2(2049, np.r_[0, bands, SR / 2], 10 ** (np.r_[gb[0], gb, gb[-1]] / 20), fs=SR)
    for a, y, tk in tmp:
        y = S.even(sg.fftconvolve(y, fir, "same")); gate = np.zeros(len(y))                         # silent between the sentences, like the first recording, with small fades
        for p, q in tk: gate[int(max(0, p - .1) * SR):int((q + .16) * SR)] = 1
        k = np.hanning(int(.06 * SR)); gate = sg.fftconvolve(gate, k / k.sum(), "same"); i = int(a * SR); y = (y * gate)[:n - i]; new[i:i + len(y)] += y; extra += [[a + p, a + q] for p, q in tk]
    c = int(S.LIST0 * SR); L = int(S.LIST * SR); base = np.zeros(n); base[:c] = old[:c]; base[c + L:c + L + len(old) - c] = old[c:]
    both = (S.level(base, .05)[1] > 1e-6) & (S.level(new, .05)[1] > 1e-6); print("old and new voice at the same time:", both.sum() / 100, "s")
    rows = json.load(open(F / "cut.json"))["rows"]; m, used, B, ups, _ = S.music(rows, talk, n, extra); st = np.ones(n)
    for a, b, _ in STOPS: assert not any(p < b + .1 and q > a - .1 for p, q in B), ("she's talking", a); t = np.arange(n) / SR; st *= np.interp(t, [a, a + .015, b, b + .35], [1, 0, 0, 1])
    m *= st[:, None]; mix = S.limit((base + new)[:, None] + m); sf.write(F / "sound2.wav", mix, SR, subtype="PCM_24"); sf.write(F / "v2_voice.wav", base + new, SR, subtype="PCM_24"); sf.write(F / "v2_music.wav", m, SR, subtype="PCM_24")
    (F / "sound2.json").write_text(json.dumps(dict(used=used, talk=B, new=extra)))
    one = sf.read(F / "sound.wav")[0]; d = np.abs(mix - one).max(1); h = d[:len(d) // 4800 * 4800].reshape(-1, 4800).max(1) > 1e-4; i = 0; out = []
    while i < len(h):
        if h[i]:
            j = i
            while j < len(h) and h[j:j + 5].any(): j += 1
            out.append((i / 10, j / 10)); i = j
        else: i += 1
    print("sound different from final_v1 only at:", out)
def picture():
    from final_cut import ff, base64; font = base64.b64encode((ROOT / "web/vendor/fonts/fraunces-latin-wght-normal.woff2").read_bytes()).decode()
    (F / "toe.mjs").write_text("import { chromium } from 'playwright-core'; const b = await chromium.launch({ channel: 'chrome' }), p = await b.newPage({ viewport: { width: 1920, height: 1080 } }); await p.setContent(`<style>@font-face{font-family:F;src:url(data:font/woff2;base64," + font + ");font-weight:100 900}body{margin:0;background:transparent}div{position:absolute;left:1090px;top:835px;font:650 46px/1.05 F;letter-spacing:-.02em;color:#f5efe4;paint-order:stroke;-webkit-text-stroke:7px #231c16;stroke-linejoin:round}</style><div>*toe pads.</div>`); await p.evaluate(() => document.fonts.load('650 46px F')); await p.screenshot({ path: 'toe.png', omitBackground: true }); await b.close();")
    sp.run(["node", "toe.mjs"], check=True, cwd=F); a, b = TOE; o = ROOT / "video/final_v2.mp4"; t = o.with_suffix(".part.mp4")
    one = ROOT / "video/final_v1.mp4"; pk = sp.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "packet=pts_time,flags", "-of", "csv=p=0", str(one)], capture_output=True, text=True, check=True).stdout.split()
    keys = [round(float(l.split(",")[0]) * 30) for l in pk if ",K" in l]; k0 = max(k for k in keys if k <= round(a * 30)); k1 = min(k for k in keys if k >= round(b * 30)); print("only these pictures are made new:", k0, "to", k1)
    copy = ["-map", "0:v:0", "-c", "copy", "-an", "-f", "mpegts"]                  # everything else is final_v1's own picture, copied
    ff("-i", one, "-frames:v", k0, *copy, "p0.ts"); ff("-ss", (k1 + .1) / 30, "-i", one, *copy, "p2.ts")
    ff("-i", one, "-loop", 1, "-framerate", 30, "-t", b - a, "-i", "toe.png", "-filter_complex", f"[0:v]trim=start_frame={k0}:end_frame={k1},setpts=PTS-STARTPTS[v0];[1]format=rgba,fade=t=in:st=0:d=0.25:alpha=1,fade=t=out:st={b - a - .27}:d=0.24:alpha=1,setpts=PTS-STARTPTS+{a - k0 / 30}/TB[toe];[v0][toe]overlay=0:0:eof_action=pass,format=yuv420p[v]", "-map", "[v]", "-frames:v", k1 - k0, "-c:v", "libx264", "-preset", "fast", "-crf", 13, "-color_range", "tv", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-f", "mpegts", "p1.ts")
    (F / "v2_parts.txt").write_text("".join(f"file 'p{i}.ts'\nduration {n / 30:.6f}\n" for i, n in enumerate((k0, k1 - k0, 26442 - k1))))
    ff("-f", "concat", "-safe", 0, "-i", "v2_parts.txt", "-i", "sound2.wav", "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-video_track_timescale", 15360, "-bsf:v", "setts=pts=round(PTS*TB*30)/30/TB:dts=round(DTS*TB*30)/30/TB", "-c:a", "aac", "-b:a", "320k", "-ar", 48000, "-t", 881.4, "-movflags", "+faststart", t); t.replace(o); print("done", o)
if __name__ == "__main__": dict(sound=sound, picture=picture)[sys.argv[1]]()
