"""picks the real practice tries for the montages of the new cut and writes them out as runs.
the twin is the second frank, trained the same way from zero. the real one's tries weren't saved yet in lessons 1 to 4"""
import json, random
from pathlib import Path
from multiprocessing import Pool
from frank import tape
ROOT = Path(__file__).parent; OUT = ROOT / "runs/taped"
WANT = {1: (True, 32), 4: (True, 32), 5: (False, 26), 6: (False, 20), 8: (False, 32), 9: (False, 26), 10: (False, 14)}      # lesson: (the twin?, how many)
def one(L):
    twin, N = WANT[L]; rows = tape.index(L, twin); first = rows[0]["lesson_start"]; R = random.Random(L); out, used = [], set()
    if L == 8: rows = [m for m in rows if m["try"] < 4792763]
    a, z = rows[0]["try"], rows[-1]["try"]
    fall = lambda m: m["end"] in ("flipped", "out") and 1. < m["seconds"] < 12
    win = lambda m: m["hits"] and m["hits"][-1] > .7 and m["seconds"] < 21 and m["end"] == "time"
    for i in range(N):
        u = i / (N - 1); x = a + (z - a) * u ** 1.6; f = win if R.random() < (.05 + .95 * u if i > 3 else 0) else fall
        c = sorted((m for m in rows if m["try"] not in used and f(m)), key=lambda m: abs(m["try"] - x))[:1]
        if c: m = c[0]; used.add(m["try"]); out.append((m["try"], m["try"] - first, "win" if f is win else "fall", round(m["hits"][-1] if f is win else m["seconds"] - .3, 2)))
    out.sort(); tape.index = lambda *a, **k: rows; done = []
    for t, n, k, at in out:
        try:
            r = tape.expand(L, t, twin); (OUT / (r["meta"]["id"] + ".json")).write_text(json.dumps(r, separators=(",", ":"))); done.append(["taped/" + r["meta"]["id"], n, k, at])
        except Exception as e: print(L, t, "problem", str(e)[:120])
    return L, done
if __name__ == "__main__":
    with Pool(7) as p: got = dict(p.map(one, WANT, chunksize=1))
    (ROOT / "editor_tries.json").write_text(json.dumps(got)); print({k: (len(v), sum(x[2] == "win" for x in v), v[0][1], v[-1][1]) if v else 0 for k, v in got.items()})
