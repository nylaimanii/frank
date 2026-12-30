"""compares a finished file with nyla's recording: every picture and the timing of her voice.  final_check.py video/final_preview.mp4"""
import sys, subprocess as sp, numpy as np
from concurrent.futures import ThreadPoolExecutor
from final_sound import *
W, H = 96, 54
def rd(p): b = sp.run(["ffmpeg", "-v", "error", "-i", str(p), "-map", "0:v:0", "-vf", f"scale={W}:{H}:flags=area,format=gray", "-f", "rawvideo", "-"], capture_output=True).stdout; return np.frombuffer(b, np.uint8).reshape(-1, H * W).astype(np.float32)
f = sys.argv[1]; R0 = ROOT / "video/nyla/recording.mov"
with ThreadPoolExecutor(3) as T: a, b, vo, re = T.submit(rd, f), T.submit(rd, R0), T.submit(dec, f, 1), T.submit(dec, R0, 1); A, B, vo, re = a.result(), b.result(), vo.result()[:, 0], re.result()[:, 0]
print("pictures", len(A), "seconds", len(A) / 30); m = np.arange(len(A)); r = np.where(m < 675, m, m - 660); ok = ((m < 675) | (m >= 1335)) & (r < len(B)); A2 = A - A.mean(); d = np.full(len(A), np.nan); d[ok] = np.abs(A[ok] - B[r[ok]]).mean(1); base = np.nanmedian(d); print("usual difference", round(float(base), 2))
bad = ok & (d > base + 1.2); i = 0; tot = 0
while i < len(A):
    if bad[i]:
        j = i
        while j < len(A) and bad[j:j + 6].any(): j += 1
        print(f"  different picture {i / 30:7.2f} to {j / 30:7.2f} (recording {r[i] / 30:7.2f}) {np.nanmax(d[i:j]):.0f}"); tot += j - i; i = j
    else: i += 1
print("same picture as the recording:", int((ok & ~bad).sum()), "of", int(ok.sum()))
def hp(x): return np.abs(sg.sosfilt(sg.butter(4, [300, 3000], "band", fs=SR, output="sos"), x))
talk = json.loads((F / "talk.json").read_text()); off = []; dn = 48
for t0, t1 in talk:
    if t1 - t0 < .5 or NEW(t1) + .2 > len(vo) / SR: continue
    p, q = hp(re[int(t0 * SR):int(t1 * SR)]), hp(vo[int((NEW(t0) - .1) * SR):int((NEW(t1) + .1) * SR)]); p, q = p[:len(p) // dn * dn].reshape(-1, dn).mean(1), q[:len(q) // dn * dn].reshape(-1, dn).mean(1); p = np.log(p + 1e-4); q = np.log(q + 1e-4); c = sg.correlate(q - q.mean(), p - p.mean(), "valid"); off.append(int(np.argmax(c)) - 100)
off = np.array(off); print(len(off), "phrases, moved by (ms): median", np.median(off), "worst", off[np.argmax(abs(off))], "over 40 ms:", int((abs(off) > 40).sum()))
