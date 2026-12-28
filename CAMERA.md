# how to film frank

## nyla's rule, beats everything below
- **Only clips worth putting in the video.** 10 per lesson at most, and the 10 best of everything at the top. The rest is hidden, never deleted.
- **Every clip has a point:** a funny fail, a first time, a close call or a real win. Nothing happens, it's out.
- **Setup, the moment, his reaction.** 2 seconds before, 2 seconds after, 5 to 12 seconds in total. Practice stops soon after he falls or finishes, so some are shorter.
- **The main clip is the closer wide:** him and the thing he's using fill about half the picture, his whole body in it, his face and tongue on our side. One full wide of the whole kitchen is kept for every moment.
- Low for falls, face for reactions, only when it's better that way. Smooth, no random moving.
- **Watch every clip all the way, score it 1 to 10.** Under 8, film it again or drop it.

How: the picks are in `footage/picks.json`. `catalog.py` films them, `--refilm NAME` films one again, and only a pick with a score of 8 or more gets on the page. A new pick has no score, so nothing goes up unseen.

You're shooting a physical comedy with a straight face. The camera takes Frank completely seriously. That's why it's funny.

## why fails are funny
- **Setup, then break.** Show what he's trying to do before it goes wrong. The target has to be visible first. No setup, no laugh.
- **Confidence before the fall.** A fail right after a success, or while he looks smug, beats a random fall.
- **Hold.** After a fail stay on him 1 to 2 extra seconds. The stillness is the punchline. Cutting early kills it.
- **Wide for the fall, close for the face.** Whole body in frame during the fall. Then cut to his face.
- **Real time first, slow mo second.** Slow mo is a replay, never the first time we see it. Only for falls with a good shape.
- **Threes.** Same fail twice, third time different. After three, change something.
- **Escalate.** Order fails small to huge. Best one last, never first.
- **Late in, early out.** Start as close to the moment as you can. The hold is the exception.

## framing
- Get low. Frog eye level makes him a hero and makes the counter look huge.
- Leave space in the direction he's going, so he can surprise us by not getting there.
- Feet in frame when he moves. Hands and food in frame when he cooks.
- One idea per shot. If you can't say what the shot is about in five words, reframe.
- Stay on one side of him in a sequence so left stays left.

## moves
- Default is still, or barely drifting. Movement has to mean something.
- Slow push in: he's thinking, or about to do something dumb.
- Crash zoom: once every few minutes at most.
- Whip: only to follow something real, like a flying patty.
- Pull back: to show how far he fell or what a mess it is.
- Orbit: wins and the final burger only.
- POV: short. One or two seconds.

## pace, for 10 to 20 minutes
- First 15 seconds: his first try next to a glimpse of the finished burger. Then start.
- Change something every 3 to 6 seconds in montages. Let good moments run 8 to 15.
- Each lesson is a tiny story: can't do it, gets weird, almost, does it.
- Calm after chaos. After a fast part, give one long quiet shot.
- Leave 5 to 20 second stretches of simple footage for Nyla to talk over.
- Go back to an early fail near the end. The callback is the payoff.
- The final burger is mostly long, smooth shots. Slow, steady, quiet. He's an expert now and the camera knows it.

## the patty
Film it from behind the pan (`az` -170, `el` 38 to 42). Face, tongue, shaker and patty are all in the frame. From the kitchen side you only see his back.

## the jar
Film the lid from behind the counter on the fridge side (`az` -110, `el` 30). His face, tongue, lid and pickles are all in the frame. From the stove side (`az` 70) you only see his back until he falls.

## before re-filming
`--refilm` writes over the old file. Copy it to `footage/older_angles/` first.

## tall clips for Shorts
`shorts.py` films the 10 best moments again at 1080x1920 into `video/shorts/top10/`. A tall picture makes him small and lets the fridge in, so it goes closer, and the knife ones film from behind the counter. When the top 10 changes, run it again and look at them.

## practice copies
Cheats found on a test copy of him go in `runs/copies/`, with the tag "practice copy". No try number in the corner, "practice copy" in the title, never in the rough cut or a time lapse.

## the time lapse
`timelapse.py` makes it. The big moments are picked by hand in `moments.json`, the tries in between are picked so each one starts where the last one ended.

- one per lesson and one for the whole way, 45 to 90 seconds
- hundreds of different tries in order, never one try sped up. same locked camera, the try number is the only thing on screen
- it flies through the tries where nothing changes, slows down before a big moment, plays it at normal speed, holds, and speeds up again
- 4 to 6 big moments, each one looks different. it ends on him doing it right, at normal speed
- how often he falls or gets it while it flies by is drawn at the true rate for that part. the true numbers are in the timecodes
- no glitchy tries, none where he's off screen, blocked or far away
- not passed yet means `unfinished`, and it goes at the bottom
- lesson 7 films from behind the counter on the fridge side, so his face, tongue, the knife and the food all show. tries where he faces away are left out, about 10 tries of the same food come in a row so it doesn't flicker, and steps where the food starts on his tongue (3c, 3d, 3e) are left out
- the whole way films from behind the knife, looking at the stove. he starts far away and comes closer as he gets better. the knife took most of his tries, so it gets at most a third of the flying
- one frank per time lapse, never both. the timecodes say which one
- `timelapse.py 5 --draft`, watch it, `--film`, watch it again, `--score 8`. don't make the journey at the same time as 5 or 6
- none for lesson 3: he got it in about 600 tries, so there's nothing to see change

## never
Fake camera shake, zoom on every beat, meme sounds or pictures, any words at all, emoji, spinning transitions, cutting away before the reaction. If it feels like it's begging for a laugh, cut it.

## what the footage taught us
These are about alternates and Shorts. The main clip is always the wide.
- **In the wide, an edge fall drops right past the try number.** Leave that empty space under the floor.
From the first five fails (tries 1, 25,686, 36,498, 45,910 and 50,604).
- **Best so far: try 50,604.** He gets to the target, smiles, and backs off the front of the kitchen 0.7 s later. The empty kitchen afterwards is the joke. Hold on it.
- **Edge falls want `follow`, low and close.** The edge sits across the bottom of the picture, so you see it before he does. A locked camera has to be too wide and he ends up tiny. Works even better tall, for Shorts.
- **Never `whip` or `crash` on an edge fall.** By the time the camera gets there he's gone.
- **`push` is best when he tips over early.** It starts wide with the target in frame and lands on his upside down face.
- **`crash` works on a flip he doesn't get up from.** Wait 0.7 s after the fall, then zoom. Any sooner and you miss the landing.
- **`lock` is best for try 1.** He walks away from the target, and that only reads if the camera and target both stay still.
- **Target in the first frame.** The old follow shot cut it in half. Follow now leans toward it and backs up when it's far.
- **`counter` and `shoulder` are for hands and food.** For walking they just show his back.
- **`fridge` only works while he's right in front of it.** One or two seconds.
- `python fails.py` ranks every fail. Trust it for finding them, then look at the frames before calling one great.
- **When he works at the counter, `face` is the best alternate.** His tongue, the knob and the fire are all in one picture.
- **`low` for the jar.** You see his tongue stick to the lid and pull it off.
- **`shoulder` for the fridge.** The food shows up as the door swings open. It's bad for the stove, his head covers the knob.
- **Don't use `fridge` for him opening the door.** That camera hides the door, so it looks open before he's opened it.
- The rough cut uses the 30 second time lapses (`_short`), the lesson videos use the full ones (`_tries`).
- **`board` for anything he cuts, `pan` for anything he cooks.** They sit still behind the counter: the food is in front and his face is behind it. He's allowed to duck out of the picture, the food is what matters.
- **`tip` for his tongue.** Right beside the tip, side on, at half speed. Best one for seeing what he sticks to.

## The solid blade
The trainer restarted at 5:20 am on Dec 27 with the blade fix (`e628d6a`). The first saved try after that is 704,198. Before it, the knife could slide sideways through food. When he makes good cuts again, use wins from after 704,198 and let them replace 437,807. The first good one is 712,746, it took the place of 278,998.

**Where a clip may end.** Recordings made before the recorder fix (commit 8032305, and the trainer restart after it) go on for 1.8 s after a finished try with his brain switched off. In those, end the clip at the `time` event, and never show a fall or a drop that comes after it.

**When a job passes (nyla's rule, dec 27): the same night, every time.**

Waiting has one more check: `jobpass.py wait` prints how far the patty went up and sideways. Only film tries where it stays down. If he plays with the patty in many of the good ones, tell A before anything goes on the page.

1. `python jobpass.py --todo` says which frozen jobs aren't on the page. `python jobpass.py JOB` records 20 tries in a row with exactly that brain, by itself. Once only, never again until it looks good.
2. Pick the best 3 by eye with `peek.mjs`: right, nothing broken, he does all of it himself, and you see his face, his tongue and the food. Behind the pan is `az -170 el 38`. The stove job is different: the knob is on the front of the counter, so from behind the pan he's hidden. Film that one from the side, `az 90 el 20`: face, tongue, knob, patty and fire. Some angles jump to a camera behind his back (-95 to -120, 95 to 120 when `el` is under 41), always look first.
3. In `picks.json`: `run: "jobs/JOB_07"`, `from`, `to` (the end of the try), `slowmo: [from, to]` around the moment. The `why` says it's that job's brain by itself, how many of the 20 it got, and how the try starts.
4. `catalog.py` films a wide, the whole kitchen and a slow mo. Watch them, score them, `catalog.py --write`, look at the page, then `say("video", what="flipping the patty")` texts her. Then write `runs/jobs/JOB_on_the_page.txt`.
No try number on these, they aren't practice.
If a pass is taken back because a rule got harder, the clips move under "he has to do this again" by themselves. Say in the `why` which clips would still count. When he passes again, `jobpass.py JOB` keeps the old 20 tries as `JOB_old1_NN` and records 20 new ones. Give the new picks new names.
