# how to film frank

## nyla's rule, beats everything below
- **Every moment gets a wide first**: whole counter, all of frank, camera locked. That's the main clip.
- **Face, low and top are alternates** of exactly the same seconds, and only when they add something. Never one without its wide.
- Low = a fall. Face = his reaction. Top = his path, or a gap to a target. Slow motion = a replay, only for the best fail of a lesson.
- **The time lapse** is the same locked wide, hundreds of different tries in order. More about it at the bottom.
- Posed is for the intro only, and it has no try number because it isn't a try.
- `catalog.py` does all of this and writes down why each clip exists. If there's no reason, it doesn't get listed.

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

## the time lapse
`timelapse.py` plans it from the data, `catalog.py` films it.

- hundreds of different tries flying by in order. never one try sped up. the try number is always the real one
- three speeds: 12x with a split second of each try, easing to 6x and then 2x near a turning point, and normal speed for the whole moment plus a second after. then it speeds up again
- 4 to 8 moments, all found in the data: firsts, a weird phase, getting worse, a breakthrough. "first time" is only said when every try before it was saved (the first 500 of a lesson). after that it says "first saved try"
- it ends on a good try at normal speed
- one frank per time lapse, never both. the timecode list says which one
- practice stops the instant he tips over, so the second after a fall is the last frame, held. the list says so
- the timecodes are next to the video in a .md and in video/story.md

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
