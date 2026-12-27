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
    dict(id=8, key="grill", title="patty and cheese", ready=False),   # salt and pepper both sides (shake a shaker), cook, flip, melt
    dict(id=9, key="buns", title="toast and sauce", ready=False),     # toast both buns cut side down, ketchup on one, mustard on the other
    dict(id=10, key="stack", title="stack and plate", ready=False),
    dict(id=11, key="full", title="the whole burger", ready=False),         # only passes if every step is done and it ends up on the plate
    dict(id=12, key="expert", title="chef frank", ready=False),       # full burger, calm score 90+
]
BY_ID = {l["id"]: l for l in LESSONS}
