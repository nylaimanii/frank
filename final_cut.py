"""final_v1: nyla's recording exactly as she timed it, plus only what she asked for.   python final_cut.py [preview]
Every picture sits where it was in her recording (lesson_v1 and the recording match picture for picture). New: the opening, the attitude zoom, the list, the last 20 seconds, zooms, music (final_sound.py), and him back in the picture in 65 practice tries (final_jobs.py).
When video/nyla/list.m4a or end.m4a show up, run it again: they go into the two empty parts."""
import base64, json, subprocess as sp, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from final_jobs import F, ROOT, SEG, film
FPS, LISTF, ENDF, RECF, CUTF = 30, 660, 600, 25182, 675                     # pictures: the list, the last part, her recording, where the list goes in
X = ["-c:v", "libx264", "-preset", "veryfast", "-crf", "12", "-pix_fmt", "yuv420p", "-r", "30", "-an"]
FULL, TAG = "scale=out_range=pc:out_color_matrix=bt601,format=yuvj420p", ["-pix_fmt", "yuvj420p", "-color_range", "pc", "-colorspace", "bt470bg"]      # frank's pieces use the full range, so the black has to as well
STEPS = ["walking", "staying in the kitchen", "finding everything", "grabbing", "opening the fridge and jar", "the stove", "the knife", "the patty", "the buns", "the sauce", "the whole burger"]
def ff(*a): sp.run(["ffmpeg", "-y", "-v", "error", *map(str, a)], check=True, cwd=F)
def part(src, a, n, out, vf="null"):
    """pictures a to a+n of a piece"""
    ff("-i", src, "-vf", f"trim=start_frame={a}:end_frame={a + n},setpts=PTS-STARTPTS,{vf}", "-frames:v", n, *X, out); return out
def words():
    font = base64.b64encode((ROOT / "web/vendor/fonts/fraunces-latin-wght-normal.woff2").read_bytes()).decode()
    (F / "words.mjs").write_text("import { chromium } from 'playwright-core'; const b = await chromium.launch({ channel: 'chrome' }), p = await b.newPage({ viewport: { width: 1920, height: 1080 } });\nconst L = " + json.dumps(STEPS) + ";\nfor (let i = 0; i < L.length; i++) { await p.setContent(`<style>@font-face{font-family:F;src:url(data:font/woff2;base64," + font + ");font-weight:100 900}body{margin:0;background:transparent}div{position:absolute;left:0;width:1920px;text-align:center;font:650 40px/1.05 F;letter-spacing:-.02em;color:#f5efe4}</style><div style=\"top:${165 + i * 70}px\">${L[i]}</div>`); await p.evaluate(() => document.fonts.load('650 40px F')); await p.screenshot({ path: `word_${i}.png`, omitBackground: true }); }\nawait b.close();")
    sp.run(["node", "words.mjs"], check=True, cwd=F)
def listing():
    words(); ins = ["-f", "lavfi", "-i", f"color=black:s=1920x1080:r=30:d={LISTF / 30}"]; fc, last = [], "0"
    for i in range(len(STEPS)): ins += ["-loop", "1", "-r", "30", "-t", LISTF / 30, "-i", f"word_{i}.png"]; fc.append(f"[{i + 1}]format=rgba,fade=t=in:st={1 + 1.5 * i}:d=0.6:alpha=1[w{i}];[{last}][w{i}]overlay=0:0:format=auto[o{i}]"); last = f"o{i}"
    ff(*ins, "-filter_complex", ";".join(fc) + f";[{last}]fade=t=out:st={LISTF / 30 - .9}:d=0.8,{FULL}[v]", "-map", "[v]", "-frames:v", LISTF, *X, *TAG, "list.mp4"); return "list.mp4"
def picture():
    P = film(); Z = {z["f0"]: z for z in P["zoom"]}; jobs, out = [], []
    def lap(i, s):
        fix = [b for b in P["laps"] if s["f0"] <= b["f0"] < s["f1"]]; o = f"seg_{i:03d}.mp4"
        if not fix: return s["job"]["out"]
        fc, last = [], "0"
        for k, b in enumerate(fix): a = b["f0"] - s["f0"]; fc.append(f"[{k + 1}]setpts=PTS-STARTPTS+{a}/30/TB[p{k}];[{last}][p{k}]overlay=0:0:eof_action=pass:enable='between(n,{a},{b['f1'] - s['f0'] - 1})'[o{k}]"); last = f"o{k}"
        ff("-i", s["job"]["out"], *sum((["-i", b["job"]["out"]] for b in fix), []), "-filter_complex", ";".join(fc), "-map", f"[{last}]", "-frames:v", s["f1"] - s["f0"], *X, o); return o
    with ThreadPoolExecutor(4) as T:
        body = {i: T.submit(lap, i, s) for i, s in enumerate(SEG) if i >= 4 and "picks" in s["job"]}
        g, tie, tongue = SEG[0]["job"]["out"], SEG[1]["job"]["out"], SEG[3]["job"]["out"]; at = Z[270]["job"]
        A = [T.submit(part, g, 0, 53, "a0.mp4"), T.submit(ff, "-f", "lavfi", "-i", "color=black:s=1920x1080:r=30", "-vf", FULL, "-frames:v", 99, *X, *TAG, "a1.mp4"),      # "this is frank." black until "burger"
             T.submit(ff, "-loop", 1, "-r", 30, "-i", "burger_photo.jpg", "-vf", "crop=2134:1200:1790:700,scale=1920:1080:flags=lanczos", "-frames:v", 26, *X, "a2.mp4"),
             T.submit(part, tie, 43, 92, "a3.mp4"), T.submit(part, tongue, 30, 105, "a5.mp4"), T.submit(listing), T.submit(part, P["end"][0]["job"]["out"], 0, RECF - 25134 + ENDF, "end.mp4", f"fade=t=out:st={(RECF - 25134 + ENDF) / 30 - 2}:d=1.95")]
        for a in A: a.result()
        files = ["a0.mp4", "a1.mp4", "a2.mp4", "a3.mp4", at["out"], "a5.mp4", SEG[4]["job"]["out"], "list.mp4"]
        for i, s in enumerate(SEG):
            if i >= 5: files.append(body[i].result() if i in body else Z[s["f0"]]["job"]["out"] if s["f0"] in Z else s["job"]["out"])
        files.append("end.mp4")
    (F / "cut.txt").write_text("".join(f"file '{F / f if not str(f).startswith('/') else f}'\n" for f in files))
    L = (ROOT / "footage/lesson/text.txt").read_text().strip().split("\n"); fr = [L[i] for i in range(0, len(L), 2)][:25134]; assert len(fr) == 25134                # the numbers, exactly like in her recording
    none = fr[0]; W = ROOT / "footage/lesson"; fr = fr[:CUTF] + [none] * LISTF + fr[CUTF:] + [none] * (RECF - 25134 + ENDF); (F / "text.txt").write_text("".join(f"file '{W / l.split(chr(39))[1]}'\nduration 0.033333\n" for l in fr)); return len(fr)
def main():
    pre = "preview" in sys.argv; n = 26442 if "sound" in sys.argv else picture()
    with ThreadPoolExecutor(2) as T: T.submit(sp.run, [str(F / "venv/bin/python"), "final_sound.py"], cwd=ROOT, check=True).result()
    if "sound" in sys.argv:                                                 # only the sound changed: the finished picture stays
        for out, k in (("final_preview.mp4", 3600), ("final_v1.mp4", n)): o = ROOT / "video" / out; t = o.with_suffix(".part.mp4"); ff("-i", o, "-i", "sound.wav", "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-t", k / 30, "-c:a", "aac", "-b:a", "320k", "-ar", 48000, "-movflags", "+faststart", t); t.replace(o); print("done", o, k / 30, flush=True)
        return
    for out, k in (("final_preview.mp4", 3600), ("final_v1.mp4", n))[:1 if pre else 2]:
        o = ROOT / "video" / out; t = o.with_suffix(".part.mp4")
        ff("-f", "concat", "-safe", 0, "-i", "cut.txt", "-f", "concat", "-safe", 0, "-i", "text.txt", "-i", "sound.wav", "-filter_complex", "[1]fps=30,format=rgba[t];[0][t]overlay=0:0:format=auto:eof_action=repeat,scale=in_range=pc:out_range=tv:in_color_matrix=bt601:out_color_matrix=bt709,format=yuv420p[v]", "-map", "[v]", "-map", "2:a", "-r", 30, "-frames:v", k, "-t", k / 30, "-c:v", "libx264", "-preset", "fast", "-crf", 17, "-color_range", "tv", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-c:a", "aac", "-b:a", "320k", "-ar", 48000, "-movflags", "+faststart", t); t.replace(o); print("done", o, k / 30, flush=True)
if __name__ == "__main__": main()
