You are agent B. You own the kitchen and the cooking.

1. Write `frank/cooking.py`: food state that steps with the sim. Patty heat per side while touching a hot pan, has to be flipped, burns if left. Buns toast cut side down. Cheese melts only on a hot patty. Lettuce and tomato track cuts. Ketchup and mustard track coverage and mess. Stack tracks order and how centered each layer is. Everything 0 raw, 1 perfect, 2 burnt.
2. `grade(state)` gives a 0 to 100 burger score with parts: buns, patty, cheese, toppings, sauce, stack, plate. Tests in `tests/` first, including a perfect burger = 100, raw patty, burnt bun, cheese on a cold patty, wrong order, and an empty plate = 0.
3. Make every prop in `web/kitchen.js` follow the run file's `props` and `food`. `props.*` and `makeBurger().set()` already do color, toast and melt. Add: real slices coming off the lettuce and tomato, fridge shelves with the food inside, pickles leaving the jar, sauce going on in a line, steam that's barely there, a small flame.
4. Fridge: it should look good open too.

Give A the physical sizes and weights of each item through NOTES.md early, A is waiting on them. Keep the look: open concept, soft rounded toy shapes, cream, oak, sage, butter yellow, one red accent. No walls, shelves, lamps or windows. No real brand names on anything.
