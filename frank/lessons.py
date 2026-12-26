"""Frank's school. Each lesson builds on the last one, and each is a chapter of the video.

ready=True  -> can be trained right now
ready=False -> spec only, an agent has to build it (see PLAN.md)
"""
LESSONS = [
    dict(id=1, key="walk", title="learning to walk", ready=True, pass_at=0.90, goal=2),
    dict(id=2, key="bounds", title="stay in the kitchen", ready=True, pass_at=0.90, goal=3),
    dict(id=3, key="places", title="where everything is", ready=True, pass_at=0.90, goal=3),
    dict(id=4, key="grab", title="the grabbing game", ready=False),
    dict(id=5, key="open", title="opening stuff", ready=False),       # fridge door, pickle jar lid
    dict(id=6, key="stove", title="turning on the stove", ready=False),
    dict(id=7, key="cut", title="knife skills", ready=False),         # lettuce, tomato
    dict(id=8, key="grill", title="patty and cheese", ready=False),   # cook, flip, melt
    dict(id=9, key="buns", title="toast and sauce", ready=False),     # toast, ketchup, mustard
    dict(id=10, key="stack", title="stack and plate", ready=False),
    dict(id=11, key="full", title="the whole burger", ready=False),
    dict(id=12, key="expert", title="chef frank", ready=False),       # full burger, calm score 90+
]
BY_ID = {l["id"]: l for l in LESSONS}
