"""Writes video/nyla/transcript.md, video/edit_list.md and video/description.txt, from her words and the cut itself."""
import json, sys
from final_sound import *
CUT, P, SND = json.load(open(F / "cut.json")), json.load(open(F / "pieces.json")), json.load(open(F / "sound.json"))
c2 = lambda s: f"{int(s) // 60}:{s % 60:05.2f}"; c1 = lambda s: f"{int(s) // 60}:{int(s) % 60:02d}"
def words(p):
    """whisper's words, pulled onto the places where the sound really starts and stops"""
    O = json.load(open(p)); talk = json.load(open(F / "talk.json")); W = [dict(w={"Lattice.": "Lettuce."}.get(w["w"].strip(), w["w"].strip()), s=w["s"], e=max(w["e"], w["s"] + .04)) for o in O for w in o["words"] if not 171 < w["s"] < 174]; out = []; starts, ends = np.array([a for a, _ in talk]), np.array([b for _, b in talk])
    for i in range(len(W) - 1, 0, -1):                                      # "16" ",000" and "all" "-purpose" are one word
        if W[i]["w"][0] in ",-": W[i - 1]["w"] += W[i]["w"]; W[i - 1]["e"] = W[i]["e"]; del W[i]
    L, i = [], 0                                                            # lines = words without a pause between them
    for w in W:
        if L and w["s"] - L[-1][-1]["e"] < .12: L[-1].append(w)
        else: L.append([w])
    last = 0
    for l in L:
        a = starts[np.argmin(abs(starts - l[0]["s"] - .12))]; b = ends[np.argmin(abs(ends - l[-1]["e"] - .2))]; a = a if abs(a - l[0]["s"]) < .5 and a >= last - .02 else max(last, l[0]["s"]); b = b if abs(b - l[-1]["e"]) < .7 and b > a + .1 else max(a + .1, l[-1]["e"]); k = (b - a) / max(.05, l[-1]["e"] - l[0]["s"]); s0 = l[0]["s"]
        for w in l: w["s"], w["e"] = a + (w["s"] - s0) * k, a + (w["e"] - s0) * k
        last = b; out.append(l)
    return out
def transcript(L):
    o = ["# nyla's voiceover, every word\n", "From `recording.mov`, made with whisper large-v3 on this mac. Times are seconds in your recording. In the final video everything from 0:22.50 on is 22 seconds later, because of the list. Single words can be off by about a tenth of a second.\n", "Nothing was cut: you never say \"cut\", and no line is a messed up take. The small repeats (\"he, he\", \"to, to\") are how you talk, they stay.\n", "## the lines\n"]; S = []
    for l in L:
        if S and (l[0]["s"] - S[-1][-1]["e"] < .7 and not S[-1][-1]["w"][-1] in ".?!" ): S[-1].extend(l)
        else: S.append(list(l))
    o += [f"- **{c2(l[0]['s'])} to {c2(l[-1]['e'])}** {' '.join(w['w'] for w in l)}" for l in S]; o += ["\n## every word\n", "| start | end | word |", "|---|---|---|"] + [f"| {c2(w['s'])} | {c2(w['e'])} | {w['w']} |" for l in L for w in l]
    (ROOT / "video/nyla/transcript.md").write_text("\n".join(o) + "\n"); return S
TITLE = dict(morning="morning mood", gym="gymnopedie", hab="habanera", hall="hall of the mountain king")
def distorted():
    x = dec(ROOT / "video/nyla/recording.mov")[:, 0]; h = np.add.reduceat(abs(x) > .985, np.arange(0, len(x), SR // 10)); t = np.nonzero(h > 60)[0] / 10; o = []
    for v in t:
        if o and v - o[-1][1] < 1.5: o[-1][1] = v + .1; o[-1][2] += h[int(round(v * 10))]
        else: o.append([v, v + .1, h[int(round(v * 10))]])
    return sorted(sorted(o, key=lambda q: -q[2])[:6])
def edits(S):
    o = []; w = o.append; near = lambda t: next((" ".join(x["w"] for x in l) for l in S if l[0]["s"] - .3 <= t <= l[-1]["e"] + .3), "")
    w("# final_v1, every single change\n\nTimes are in `video/final_v1.mp4`. Up to 0:22.50 they're the same as in your recording. After that the final video is always exactly 22 seconds later, because of the list.\n")
    w("## the two empty parts for your new audio\n\n| part | start | end | length | file |\n|---|---|---|---|---|")
    w(f"| the list of steps | **{c2(LIST0)}** | **{c2(LIST0 + LIST)}** | 22 s | `video/nyla/list.m4a` |\n| frank with his burger | **{c2(NEW(REC))}** | **{c2(TOTAL)}** | 20 s | `video/nyla/end.m4a` |\n")
    w("In the list, walking shows up at 0:23.50, then one more every 1.5 seconds, the whole burger at 0:38.50. They all stay till 0:43.60. Stay under about 21 and 19 seconds, the end fades to black from 14:39.40.\n")
    w("## your voice\n\n- **cuts: none.** You never say \"cut\" and no line is a messed up take. No pause was trimmed, nothing was moved.\n- made the same volume the whole way, a little noise taken out, the distorted loud spots repaired as well as possible. Same words, same timing.\n")
    w("## the pictures\n\n| time | what changed | why |\n|---|---|---|")
    w("| 0:01.77 to 0:05.07 | black | you asked. it starts in the pause after \"this is frank\" |\n| 0:05.07 to 0:05.93 | a real photo of a burger | you asked. it lands on the word \"burger\" and ends when you say \"i equipped him\". .87 seconds, so the bow tie comes back right on your line |\n| 0:12.20 to 0:14.50 | slow zoom on his face, held from 0:13.55 for about 1 second | you asked, \"he has an attitude\". no time added: the hat shot stays 1 second longer and the tongue shot starts 1 second later, right on \"he's modeled\" |\n| 0:22.50 to 0:44.50 | the list of steps, 22 seconds of new time | you asked. it sits in your pause between \"never been a frog before\" and \"i think a good starting point\", so 4 seconds of him and your line come before the walking |")
    for z in sorted(P["zoom"], key=lambda z: z["t"]):
        if z["name"] != "attitude": w(f"| {c2(NEW(z['t']))} to {c2(NEW(z['f1'] / 30))} | zoom on his face: {z['name']} | after a fail, while you're quiet |")
    w(f"| {c2(NEW(837.8))} to {c2(NEW(REC))} | frank with his burger instead of black | your recording had 1.6 seconds of black at the end, under \"good job, bro\" |\n| {c2(NEW(REC))} to {c2(TOTAL)} | 20 seconds of the same shot, fade to black in the last 2 | you asked. he's posed here, like in the opening, and the spilled sauce is gone |\n")
    w("The whole burger has no zoom, because you talk over almost every fail there. The final clean burger has no new zoom and no new cut.\n\n## frank back in the picture\n\nSame tries, same numbers, same length. The camera just goes to where he is. \"Earlier\" means you see a slightly earlier moment of the same try. Each one is .33 seconds.\n\n| time | try number | what |\n|---|---|---|")
    N = sorted(CUT["num"])
    for b in P["laps"]:
        n = next(q[2] for q in N if round(q[0] * 30) <= b["f0"] < round(q[1] * 30)); h = b["how"]; back = float(h.split("back ")[1].split(" s")[0]); w(f"| {c2(NEW(b['f0'] / 30))} | {n:,} | camera {'to the other side of the fridge door' if 'right' in h else 'moved to him'}{f', {back:.2f} s earlier in the try' if back else ''} |")
    w("\n## the songs\n\nEvery change is a fade of about a second.\n\n| time | song |\n|---|---|"); [w(f"| {c1(a)} to {c1(b)} | {TITLE[s]} |") for a, b, s, p in SND["used"]]
    w(f"\n- mountain king gets loud at **{c2(NEW(KNIFE_HIT))}**, on the second cut of his first whole knife job, and at **{c2(NEW(BUN_HIT))}**, when the top bun lands. The second one stays low, because you're yelling \"my boy frank\" right there. It comes up for a second after that.\n- in the time lapses and wins without a rule from you, habanera keeps playing. The first tries count as failing.\n")
    w("## the music almost gone for a punchline\n\n| time | your line |\n|---|---|"); [w(f"| {c2(a)} to {c2(b)} | {q} |") for q, a, b in SND["dips"]]
    w("\n## measured\n\n- against your recording: all 136 longer phrases sit exactly where you said them (0 ms off). Every picture is the same, except the ones listed here.\n- length: your 13:59.40, plus 22 seconds for the list, plus 20 at the end, is 14:41.40.\n- whole video: -13.7 LUFS, highest peak -1.4 dB, nothing clips.\n- your voice: 90% of the phrases are between -16.3 and -13 LUFS.\n- music: about 20 to 25 dB under you while you talk (35 at \"what is this guy even doing\"), about -20 to -24 LUFS when you're quiet, about -29 in the two empty parts. Its loudest moment is still under your voice.\n\n## where you should listen\n\nI can't hear it. These are the spots I'm least sure about:\n"); [w(f"- **{c2(NEW(a))}**: your recording is distorted here, it was too loud for the mic. \"{near((a + b) / 2)[:70]}\"") for a, b, _ in distorted()]
    w(f"- **0:05**: does the photo land right on \"burger\"?\n- **0:14**: is the attitude hold long enough? A longer one needs extra time, so I didn't.\n- **{c1(NEW(428))} to {c1(NEW(458))}**: mountain king and the knife.\n- **{c1(NEW(824))} to {c1(NEW(836))}**: the last bun and \"my boy frank\".\n- **{c1(NEW(200))} to {c1(NEW(222))}**: one song into the next, is that too much back and forth?\n")
    w("## questions for you\n\n- the attitude hold: want it longer? That would make the pause before \"he's modeled after\" longer, so I didn't touch it.\n")
    (ROOT / "video/edit_list.md").write_text("\n".join(o))
DESC = """music:

"Gymnopedie No. 1" (Erik Satie), Kevin MacLeod (incompetech.com)
Licensed under Creative Commons: By Attribution 4.0 License
https://creativecommons.org/licenses/by/4.0/

"In the Hall of the Mountain King" (Edvard Grieg), Kevin MacLeod (incompetech.com)
Licensed under Creative Commons: By Attribution 4.0 License
https://creativecommons.org/licenses/by/4.0/

"Morning Mood" by Grieg, YouTube Audio Library
"Habanera" by Bizet, YouTube Audio Library

burger photo: Nick Clement, Unsplash, CC0
"""
if __name__ == "__main__":
    S = transcript(words(sys.argv[1])); print(len(S), "lines"); [print(c2(l[0]["s"]), c2(l[-1]["e"]), " ".join(w["w"] for w in l)) for l in S]
    edits(S); (ROOT / "video/description.txt").write_text(DESC)
