"""The 10 best moments again, tall (1080x1920), for Shorts. Same try, same seconds, closer camera. No words, just the try number.
  python shorts.py            film the ones that are missing into video/shorts/top10/
  python shorts.py wiggle     film that one again
  python shorts.py --funny    the 5 funniest of video 1, closer, into video/shorts/funny5/. add names to film those again
"""
import json, subprocess, sys
import catalog, fails

OUT = catalog.ROOT / "video" / "shorts" / "top10"
# how much closer than the wide video, and another side when the fridge or the knife is in the way
CLOSER = 1.3
SIDE = dict(knife_pass=dict(az=-170, el=42), tomato_backwards=dict(az=170, el=42), wiggle=dict(az=-170, el=38))
ZOOM = dict(knife_pass=1.2, wiggle=1.15, leaves_the_patty=1.2, fire=1.15, tomato_backwards=1.2)

# the 5 funniest up to the knife, best one last. zoom, and what's different from the wide video
FUNNY = [("leaves_the_patty", dict(zoom=1.8)), ("misses_the_counter", dict(zoom=1.9)), ("lettuce_falls", dict(zoom=2.0, start=2.0)), ("wiggle", dict(zoom=1.5, cam=dict(az=-150, el=34))), ("just_sits", dict(zoom=2.2))]


def funny(again):
    out = OUT.parent / "funny5"; out.mkdir(parents=True, exist_ok=True); by = {r["id"]: r for r in fails.index()}; picks = {p["name"]: p for p in json.loads(catalog.PICKS.read_text())}; jobs = []
    for i, (n, o) in enumerate(FUNNY, 1):
        p = picks[n]; f = out / f"{i}_{n}.mp4"
        if f.exists() and n not in again: continue
        j = catalog.rows(p, by[p["run"]])[0]["job"]; j.update(width=1080, height=1920, zoom=o["zoom"], out=str(f)); j["from"] = o.get("start", j["from"])
        if "cam" in o: j["cam"] = o["cam"]
        jobs.append(j)
    if jobs: f = catalog.montage.CLIPS / "funny.json"; f.write_text(json.dumps(jobs)); subprocess.run(["nice", "node", "film.mjs", "--jobs", str(f)], cwd=catalog.ROOT, check=True)
    print(len(jobs), "filmed")


def main():
    if "--funny" in sys.argv: return funny(sys.argv[2:])
    OUT.mkdir(parents=True, exist_ok=True); by = {r["id"]: r for r in fails.index()}; again = sys.argv[1:]; jobs = []
    top = sorted((p for p in json.loads(catalog.PICKS.read_text()) if p.get("best") and (p.get("score") or 0) >= catalog.GOOD and not p.get("off")), key=lambda p: p["best"])
    for p in top:
        out = OUT / f"{p['best']:02d}_{p['name']}.mp4"
        if out.exists() and p["name"] not in again: continue
        j = catalog.rows(p, by[p["run"]])[0]["job"]; j.update(width=1080, height=1920, zoom=ZOOM.get(p["name"], CLOSER), out=str(out)); j.update(cam=SIDE[p["name"]]) if p["name"] in SIDE else None; jobs.append(j)
    run = []
    for i in range(2):
        if jobs[i::2]: f = catalog.montage.CLIPS / f"shorts{i}.json"; f.write_text(json.dumps(jobs[i::2])); run.append(subprocess.Popen(["nice", "node", "film.mjs", "--jobs", str(f)], cwd=catalog.ROOT))
    if any([r.wait() for r in run]): raise SystemExit("filming failed")
    print(len(jobs), "filmed,", len(top), "in all")


if __name__ == "__main__": main()
