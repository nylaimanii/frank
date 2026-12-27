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
    dict(id=8, key="grill", title="patty and cheese", ready=True, pass_at=0.80, goal=9, seconds=80),   # salt and pepper both sides (shake a shaker), cook, flip, melt
    dict(id=9, key="buns", title="toast and sauce", ready=False),     # toast both buns cut side down, ketchup on one, mustard on the other
    dict(id=10, key="stack", title="stack and plate", ready=False),
    dict(id=11, key="full", title="the whole burger", ready=False),         # only passes if every step is done and it ends up on the plate
    dict(id=12, key="expert", title="chef frank", ready=False),       # full burger, calm score 90+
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
        (5, "5", "grab and flip", "he grabs the patty himself and flips it"), (6.1, "6a", "let go of the cheese", "the cheese lies on the patty, he lets go"), (6.15, "6b", "let go, .2 s earlier", "his tongue still sticks a little"), (6.2, "6c", "let go, .3 s earlier", "his tongue still sticks"), (6.25, "6d", "let go, .4 s earlier", "he still holds it"), (6.3, "6e", "lay it down", "a bit earlier again"), (6.35, "6f", "lay it down, earlier", "he still holds it, nearly down"), (6.4, "6g", "come down with it", "it still has to come down"), (6.45, "6h", "come down with it, earlier", "a bit higher"), (6.5, "6i", "down from higher", "it is right above the patty"), (6.55, "6j", "down from higher, earlier", "above the patty"), (6.6, "6k", "over the patty", "he holds it over the patty"), (6.7, "6l", "lay it on", "any moment over the patty"), (6.8, "6m", "bring the cheese over", "he holds the cheese next to the pan"), (7, "7", "get the cheese", "he picks the cheese up and puts it on"),
        (8, "8", "any one job", "salt, pepper, stove, flip or cheese, whatever is next"), (9, "9", "finish it", "he starts in the middle and does everything that's left"),
        (10, "10", "the real thing", "salt and pepper, stove on, cook, flip, salt and pepper, cheese, melt")]}}
PASS_STEP = .80


OLD_STEPS = {7: {4.8: dict(name="knife step 3f, let go and cut", does="the food is in place but still on his tongue, he lets go of it, gets the knife and cuts. taken out later")}}      # not used anymore, but his records still have them
def about(lesson, step): return STEPS.get(lesson, {}).get(step) or OLD_STEPS.get(lesson, {}).get(step) or dict(name=f"step {step}", does="")


def next_step(lesson, step): return min(s for s in STEPS[lesson] if s > step)
