"""The words in frank's log. Every change we make to him goes in CHANGES the moment we make it.
Numbers in {curly brackets} are filled in by logbook.py from saved records, never typed from memory."""

BEFORE_MAC = [
    dict(id="pre-calm", title="he wouldn't move", wrong="The first test frank never moved.",
         tell="0% passing and 95% calm for about 0.86M steps (9.5 frank hours).",
         did="We blamed the rewards, because standing still scored as calm. Calm now only pays while he's moving, and moving toward the target pays double.",
         kind="rewards", before="0% passing", after="still 0% after another 0.6M steps", worked="no. it wasn't the real problem, but we kept it"),
    dict(id="pre-knees", title="his knees were locked", wrong="His joint limits were read as degrees instead of radians, so his knees could only bend about 2 degrees.",
         tell="He still didn't move for another 0.6M steps, even with the new rewards.",
         did="Told the physics program the numbers are radians.", kind="body",
         before="0% passing", after="35% passing by 0.49M steps (5.5 frank hours)", worked="yes. this was the real problem"),
    dict(id="pre-bar", title="harder to pass", wrong="Nothing was broken. We wanted a pass to mean more.", tell="Not a problem, a choice.",
         did="Raised the passing bar from 80% to 90% and added a bonus for back to back wins.", kind="rewards",
         before="not known", after="not known", worked="not measured on its own"),
]

# lesson = where it belongs. frog = who it was tested on. at = (real time, or None if it isn't known)
CHANGES = [
    dict(id="L04-tongue", lesson=4, title="he got a tongue and a bigger brain", at="dec 26, about 5:00 pm", frog="a copy of the real frank",
         wrong="He had nothing to grab with, and his brain had no inputs for food or outputs for a tongue.", tell="Not a bug, the next lesson needed it.",
         did="Added a sticky tongue that pulls about 1.4 times his weight and loose food on the floor. Old brain weights were copied over and the new ones started at zero, so he'd act exactly like before.",
         kind="body and brain", before="lessons 1, 2, 3 passed {grow[before]}", after="{grow[after]} with the new body and brain", worked="yes. he forgot nothing"),
    dict(id="L04-practice", lesson=4, title="some tries start next to food", at="dec 26, about 5:00 pm", frog="built in from the start of lesson 4",
         wrong="Walking to the food takes most of a try, so he'd rarely get to practise the grab.", tell="We expected it, we didn't see it happen.",
         did="4 in 10 practice tries start with food in front of him. Quizzes and recordings never do.", kind="making it easier",
         before="not measured without it", after="not measured on its own", worked="not known"),
    dict(id="L04-aim", lesson=4, title="food blew apart, tongue wobbled", at="dec 26, about 5:05 pm", frog="a bench test, no learning involved",
         wrong="In the bench test all the food started in the same spot and got pushed apart, so the lettuce was already rolling away. His tongue also wobbled when it aimed.",
         tell="Tomato, patty and cheese could be grabbed, but the lettuce never, at any angle.", did="Spread the food out at the start and steadied the tongue.", kind="body",
         before="lettuce grabbed at 0% of the angles we tried", after="57% of the angles", worked="yes"),
    dict(id="L04-parking", lesson=4, title="he sat on the food", at="dec 26, about 5:09 pm", frog="a copy of the real frank",
         wrong="Lesson 3 taught him to stand exactly on the spot. So he walked onto the food and parked his belly on it, where his tongue can't reach.",
         tell="{grab_a[near]} of tries got close to the food, {grab_a[stuck]} ever got the tongue on it, and he passed 0% for {L04_a[hours]} frank hours.",
         did="Being one tongue away from the food now scores best, standing on it costs him, and facing it pays. We also pointed his resting tongue at the floor instead of straight ahead.",
         kind="rewards and body", before="best quiz {L04_a[best]} in {L04_a[hours]} frank hours", after="best quiz {L04_b[best]} in {L04_b[hours]} frank hours",
         worked="yes. we changed the rewards and the tongue angle together, so we can't say how much each one helped"),
    dict(id="L04-forgot", lesson=4, title="he forgot where everything was", at="dec 26, about 5:17 pm", frog="a copy of the real frank",
         wrong="Practising only the grabbing game wiped out older lessons.", tell="We retested the old lessons, 400 tries each. Lessons 1, 2, 3 went from {forget[before]} to {forget[after]}.",
         did="1 in 5 practice frogs now keep reviewing older lessons.", kind="practice", before="lesson 3 at {forget3}", after="lesson 3 back to {L04_c[kept]} while grabbing reached {L04_c[best]}", worked="yes"),
    dict(id="L04-lucky", lesson=5, title="he passed lesson 4 on a lucky quiz", at="dec 26, about 5:43 pm", frog="the real frank",
         wrong="A quiz is 48 tries, so luck matters. One good quiz was enough to pass.", tell="He passed with {pass4}, but the quiz right before was {prev4}. Retested on 400 tries he gets {true4}.",
         did="From lesson 5 on, a pass has to hold up on a second quiz of 200 different tries.", kind="the bar", before="1 quiz of 48", after="48, then 200 more", worked="too early to say. he keeps lesson 4, and keeps practising it as review"),
    dict(id="L05-first", lesson=5, title="first try at the fridge and the jar", at="dec 26, about 5:35 pm", frog="a copy of the real frank",
         wrong="New lesson. He had never opened anything.", tell="A pass means opening both in one try.", did="Paid him for getting his tongue on the thing and for every bit it opens.", kind="rewards",
         before="0%", after="opens the fridge in {open_a[door]} of tries, the jar in {open_a[lid]}, so 0% passes", worked="half. the fridge yes, the jar no"),
]

TECH = {
    1: ["He starts with a brain full of random numbers and wiggles. When something works, the numbers that caused it get turned up a little (reinforcement learning, the method is called PPO).",
        "256 copies of him practise at the same time and share one brain, which is why his hours go by so fast (parallel simulation).",
        "He's paid points for moving toward the target, staying upright and arriving (a reward function). Nobody shows him how to walk."],
    2: ["The targets move close to the edges, so he has to stop in time and not just run (a harder task distribution).",
        "Leaving the floor costs him points and ends the try (a penalty and a terminal state).",
        "His score jumps around between quizzes. Each quiz is only 48 tries, so a few points up or down is luck (sampling noise)."],
    3: ["The targets are now the real spots: fridge, board, jar, stove, sauce and plate.",
        "He mostly reuses what he learned in lessons 1 and 2, so it goes fast (transfer learning)."],
    4: ["The brain got new inputs for the food and new outputs for the tongue. They start at zero so nothing he knew changed (growing a network).",
        "He got stuck in a habit that used to be right, standing on the target, because every small change away from it scored worse (a local optimum). Changing what pays got him out (reward shaping).",
        "Learning a new thing can overwrite an old one, since it's all stored in the same numbers (catastrophic forgetting). Mixing in old lessons fixes it (rehearsal)."],
    5: ["The fridge door is a real hinge with friction and the jar lid is a loose object. He has to pull hard enough with his tongue to move them (contact physics).",
        "The jar lid is high up, so he has to stretch or hop to reach it. That's a frog problem and we're leaving it."],
}

FACTS = {
    1: ["He tried {tries} times to learn to walk. That was {hours} hours for him and {minutes} minutes for us.",
        "In his first ever try he was on his back after 2.4 seconds.",
        "His calmest quiz of the whole lesson, {calmest}, was the one where he passed {calmest_rate} of the time."],
    2: ["The first quiz after he learned to walk was {first}. Walking and stopping are different things.",
        "It took {hours} frank hours to go from {first} to {last}.",
        "He used {tries} tries, but only {minutes} real minutes."],
    3: ["This was his fastest lesson: {tries} tries.", "He scored {first} on the very first quiz, because he already knew how to walk and stop.",
        "It took {hours} hours for him and {minutes} minutes for us."],
    4: ["He passed nothing for the first {zero_hours} frank hours of this lesson. Then it clicked.",
        "A practice copy learned to grab and forgot where the kitchen is: {forget3b} down to {forget3}.",
        "He passed on a lucky quiz. The score was {pass4}, but over 400 tries he really gets {true4}."],
}
