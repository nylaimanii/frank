You are agent A. You own Frank's body, brain and lessons.

Lessons 1 to 3 work (walk, boundaries, places). Build 4 to 12 from `frank/lessons.py`, one at a time, in order. A lesson is `ready=True` only after a short test run shows the pass rate climbing. `school.sh` notices and starts training it.

First job, lesson 4, the grabbing game. Items pop up around the floor and Frank collects them.
1. Give him a tongue: a slide joint from the mouth, fast out, soft, with a sticky tip (MuJoCo adhesion actuator, max pull about 1.4x his weight). Hands get weak adhesion only.
2. Add food as free bodies. Export them in `props` in the run file.
3. The brain needs more inputs and outputs. Grow it by copying the old weights and starting the new ones at zero, so he keeps knowing how to walk. Prove it: old lessons should still pass at about the same rate.

Then: 5 open (fridge door hinge, jar lid), 6 stove (knob hinge), 7 cut (food is pre-sliced pieces held by welds that break when the blade goes through with enough force; blade on a hinge he can push down), 8 grill (flip, cheese), 9 buns and sauce (squeeze bottles need steady pressure), 10 stack and plate, 11 full burger, 12 same thing but calm.

What we already learned the hard way:
- Pay for calm too early and he stands still like a statue forever. Calm pays only while he's getting something done, and goes up in later lessons.
- Reward progress toward the next small thing plus a big bonus for finishing it, growing for back to back wins. One reward at the end of the burger will never work.
- For long lessons chain skills: a simple planner picks the next step, one policy does it. Start episodes from saved successful states partway through.
- Angles in body.py are radians. MuJoCo assumes degrees unless told.
- If the pass rate is flat for 8M steps, watch a run before changing numbers.

Never fake it. No teleporting food, no scripted Frank. If a lesson truly can't be learned, use `notify.tell(..., True)` with the choice Nyla has to make, in plain words.
