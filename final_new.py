"""recording2.mov is final_v1 playing with nyla's new voice on top. This takes final_v1's sound out again, so only the new voice is left: footage/final/new_raw.npy"""
from final_sound import *
def main(rec=ROOT / "video/nyla/recording2.mov", old=ROOT / "video/final_v1.mp4"):
    r, v = dec(rec, 2), dec(old, 2); n = max(len(r), len(v)); r, v = [np.pad(x, ((0, n - len(x)), (0, 0))) for x in (r, v)]
    out = sum((r[:, c] - G(r[:, c], v[:, c]) * v[:, c]) / 2 for c in (0, 1)); np.save(F / "new_raw.npy", out); return out, r, v
def G(r, v): i = slice(50 * SR, 850 * SR); return float(r[i] @ v[i] / (v[i] @ v[i]))
if __name__ == "__main__":
    o, r, v = main(); p, _ = level(o, .1); q = 10 * np.log10(level(o, .2)[1] + 1e-12); old = 10 * np.log10(level(v.mean(1), .2)[1] + 1e-12); on = q > -38; i = 0; R = []
    while i < len(on):
        if on[i]:
            j = i
            while j < len(on) and on[j:j + 60].any(): j += 1
            R.append((round(i / 100, 2), round(j / 100, 2), round(float(q[i:j].max()), 1))); i = j
        else: i += 1
    print("new sound:", R); print("left over between, dB: 40-44:", q[4000:4400].max().round(1), "rest of the video:", np.percentile(q[4600:85900], [50, 95, 100]).round(1), "against", np.percentile(old[4600:85900], [50]).round(1)); w = 4600 + np.argsort(-q[4600:85900])[:1]; print("loudest leftover at", w / 100)
