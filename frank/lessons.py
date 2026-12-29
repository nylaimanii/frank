"""Frank's school. Each lesson builds on the last one, and each is a chapter of the video.

ready=True  -> can be trained right now
ready=False -> spec only, an agent has to build it (see PLAN.md)
goal = how many in a row make a pass, seconds = how long he gets (10 if not said)
"""
LESSONS = [
    dict(id=1, key="walk", title="learning to walk", ready=True, pass_at=0.90, goal=2),
    dict(id=2, key="bounds", title="stay in the kitchen", ready=True, pass_at=0.90, goal=3),
    dict(id=3, key="places", title="where everything is", ready=True, pass_at=0.90, goal=3),
    dict(id=4, key="grab", title="the grabbing game", ready=True, pass_at=0.80, goal=3, seconds=20),
    dict(id=5, key="open", title="opening stuff", ready=True, pass_at=0.80, goal=2, seconds=20),       # fridge door, pickle jar lid
    dict(id=6, key="stove", title="turning on the stove", ready=True, pass_at=0.80, goal=1, seconds=12),
    dict(id=7, key="cut", title="knife skills", ready=True, pass_at=0.80, goal=2, seconds=30),         # chop lettuce, slice tomato, slice a whole pickle
    dict(id=8, key="grill", title="patty and cheese", ready=True, pass_at=0.80, goal=9, seconds=150),   # salt and pepper from one shaker on one side, cook on a low heat, flip, melt
    dict(id=9, key="buns", title="toasting the buns", ready=True, pass_at=0.80, goal=9, seconds=100),     # stove on, each half into the pan cut side down, and out again
    dict(id=10, key="sauce", title="the sauce", ready=True, pass_at=0.80, goal=9, seconds=60),     # ketchup on the bottom half, mustard on the top half. he shakes a bottle like the salt
    dict(id=11, key="stack", title="stack and plate", ready=False),     # not a lesson of its own anymore: he learns it inside the whole burger, with real starts
    dict(id=12, key="full", title="the whole burger", ready=True, pass_at=0.80, goal=9, seconds=240),         # only passes if every step is done and it ends up on the plate
    dict(id=13, key="full_all", title="the burger with everything", ready=True, pass_at=0.80, goal=9, seconds=330),         # lettuce, tomato and pickle too. the slices are already cut, he learned that in lesson 7
    dict(id=14, key="expert", title="chef frank", ready=False),       # full burger, calm score 90+
]
BY_ID = {l["id"]: l for l in LESSONS}

# When a lesson is too hard in one go he learns it in smaller steps. He moves on when he passes a step PASS_STEP of the time on two 200 try quizzes.
# The last step is always the whole lesson, and only that one can pass it. runs/step.json says where he is, no file = the whole lesson.
# level: see put_food in env.py. foods: what he practises, and how much of each. asks: what the quiz is about.
_all = dict(tomato=1, lettuce=1, pickle=1)
STEPS = {7: {
    1: dict(name="knife step 1, pickle", does="blade up, food in place, he only pushes it all the way through", level=1, foods=dict(pickle=1), asks=["pickle"]),
    2: dict(name="knife step 1, tomato", does="blade up, food in place, he only pushes it all the way through", level=1, foods=dict(tomato=3, pickle=1), asks=["tomato"]),
    3: dict(name="knife step 1, lettuce", does="blade up, food in place, he only pushes it all the way through", level=1, foods=dict(lettuce=3, tomato=1, pickle=1), asks=["lettuce"]),
    3.5: dict(name="knife step 1b, lift and cut again", does="he already holds the knife, he cuts, lifts the blade over the food, moves it and cuts again", level=8, foods=_all, asks=list(_all)),
    4: dict(name="knife step 2", does="food in place, he grabs the knife himself, cuts, lets the blade come up, cuts again", level=2, foods=_all, asks=list(_all)),
    4.3: dict(name="knife step 3a, 3 cm off", does="the food starts up to 3 cm away from the blade, he grabs the knife, slides it there and cuts", level=3, near=.03, foods=_all, asks=list(_all)),
    4.6: dict(name="knife step 3b, 5 cm off", does="the same, but up to 5 cm away", level=3, near=.05, foods=_all, asks=list(_all)),
    4.7: dict(name="knife step 3c, slide it in place", does="the food is too far for the knife and already on his tongue, he slides it into place", level=5, foods=_all, asks=list(_all)),
    4.75: dict(name="knife step 3d, let go", does="the food is in place and still on his tongue, he lets go and it stays there", level=9, foods=_all, asks=list(_all)),
    4.78: dict(name="knife step 3e, fetch it", does="the food is too far for the knife, he gets it himself and puts it in place", level=7, foods=_all, asks=list(_all)),
    # "let go and cut" (level 6) was a step here. its made-up starts were harder than the full step 3, so now it is only part of the practice of the steps after this one
    5: dict(name="knife step 3", does="he puts the food in place, then grabs the knife and cuts", level=3, foods=_all, asks=list(_all)),
    6: dict(name="knife step 4, the real thing", does="the full real cut from anywhere in the kitchen", level=4, foods=dict(lettuce=1.8, pickle=1.2, tomato=1), asks=list(_all))},
    8: {k: dict(name=f"patty step {t}, {n}", does=d, level=k if k < 10 else None) for k, t, n, d in [
        (1, "1", "shake", "the shaker is already over the patty, he only seasons it"), (2, "2", "carry and shake", "he holds the shaker, brings it over and seasons"),
        (3, "3", "pick up and shake", "he picks the shaker up himself"),
        (4.1, "4a", "let it lie", "the patty is turned over and nearly down, he lets go of it"), (4.2, "4b", "lay it down", "a bit earlier, it still has to come down"),
        (4.3, "4c", "lay it over", "the patty is mostly over"), (4.4, "4d", "over from hanging", "the patty hangs from his tongue, he lays it down on its other side"),
        (4.5, "4e", "lift and lay over", "the patty is still right side up"), (4.6, "4f", "the whole flip", "he just got hold of the patty"),
        (5, "5", "grab and flip", "he grabs the patty himself and flips it"), (6, "6a", "lay it down and let go", "he holds the cheese right above the patty. in practice he starts nearly done and then further and further back"), (6.7, "6l", "lay it on", "any moment over the patty"), (6.8, "6m", "bring the cheese over", "he holds the cheese next to the pan"), (7, "7", "get the cheese", "he picks the cheese up and puts it on"),
        (8, "8", "any one job", "salt, pepper, stove, flip or cheese, whatever is next"), (8.2, "8a", "put the shaker down", "enough salt is on it, now it goes back on the counter and he lets go"), (8.3, "8c", "wait while it cooks", "the stove is on, he stays close and calm until the patty is done, and leaves the knob and the pan alone"), (8.4, "8d", "cheese from the side", "he just put the pepper down on the left, he turns to the cheese on his right and lays it on"), (8.6, "8e", "season the second side", "the patty is flipped, he turns to the shakers where he put them down, and seasons the new top"), (8.7, "8f", "the stove, on and off", "he turns the knob on or off, whatever is asked, lets go, and it stays there for a second"), (8.8, "8g", "season the first side", "he just walked up to the counter, or just put the salt down, he gets the shaker and seasons the raw patty"), (8.5, "8b", "the next job", "he starts where his last job ended, often with the shaker still on his tongue"), (9, "9", "finish it", "he starts in the middle and does everything that's left"),
        (10, "10", "the real thing", "salt and pepper on one side, stove on, cook, flip, cheese, melt. he may try a job again")]},
    9: {k: dict(name=n, does=d, level=k if k < 10 else None) for k, n, d in [
        (9.1, "bun into the pan", "he picks up a bun half and lays it in the pan, cut side down"), (9.2, "bun out of the pan", "it's toasted, he takes it out before it burns"),
        (10, "both buns toasted", "stove on, both halves in, toasted and out again. he may try a job again")]},
    10: {k: dict(name=n, does=d, level=k if k < 11 else None) for k, n, d in [
        (10.1, "ketchup on the bottom bun", "he picks up the ketchup, shakes it over the bun and puts it down again"), (10.2, "mustard on the top bun", "the same with the mustard"),
        (11, "sauce on both", "ketchup, then mustard. he may try a job again")]},
    12: {k: dict(name=n, does=d, level=k if k < 13 else None) for k, n, d in [          # from where the job before really ended, in the one big kitchen. see burger.py
        (12.05, "bottom bun onto the plate", "toasted and turned over, he lifts it out of the pan and lays it on the plate"), (12.5, "salt on the patty", "he gets the shaker, shakes enough on and puts it down, all with one brain"), (12.14, "mustard on the cheese", "the finished pile stands on the plate, and he shakes mustard on the cheese"), (12.09, "patty onto the bun", "he lifts the patty with the melted cheese on it onto the bottom bun"),
        (12.10, "top bun into the pan", "he gets the top bun while the rest of the burger is on the plate"), (12.12, "top bun onto the burger", "toasted, he lays it on top of everything"),
        (13, "the whole burger", "all of it in one take")]},
    13: {k: dict(name=n, does=d, level=k if k < 14 else None) for k, n, d in [
        (13.12, "top bun on the tall pile", "he lays the top bun on the burger with lettuce, tomato and pickle"), (13.15, "lettuce on", "he lays a real slice of lettuce on the cheese"),
        (13.16, "tomato on", "a real slice of tomato on the lettuce"), (13.17, "pickle on", "a real slice of pickle next to the tomato"), (14, "the burger with everything", "all of it in one take")]}}
PASS_STEP = .80


OLD_STEPS = {7: {4.8: dict(name="knife step 3f, let go and cut", does="the food is in place but still on his tongue, he lets go of it, gets the knife and cuts. taken out later")}}      # not used anymore, but his records still have them
def about(lesson, step): return STEPS.get(lesson, {}).get(step) or OLD_STEPS.get(lesson, {}).get(step) or dict(name=f"step {step}", does="")


def next_step(lesson, step): return min(s for s in STEPS[lesson] if s > step)
