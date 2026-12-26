# frank

Frank is a frog who learns to make a burger. Nyla is making a 10 to 20 minute YouTube video about it with her own voiceover. This repo trains him, records him and films him with nobody watching.

The joke is real: a frog body is terrible for cooking. Never make a task easier by giving him human hands. If he struggles, he should struggle for frog reasons.

## taste rules (from nyla, these win over everything)
- One frog. Cute and calm-looking, never creepy or uncanny.
- NOT CRINGE. Minimalist and chill. She's the funny one, the screen is not. No emoji, points, hearts or stars either.
- NO WORDS ON THE FOOTAGE. The only thing on screen is the number of tries, small, in the bottom left corner. Just the number, no label. No captions, titles, scores or pop-ups, in the 3D view or any video. The words around the player on the live page are fine.
- Open concept kitchen. No walls, windows, shelves or hanging lamps. 2026 look: cream, oak, sage, butter yellow, one red accent.
- Round glasses, red bow tie (not a bow), ridiculously tiny chef hat. Always.
- Feelings show on his face and body only.
- Fails are the best part. Never hide them, never stage them. All footage is from real training.
- She's hands off. Alert her only for something she has to decide or do.

## the story
walk > stay in the kitchen > learn where stuff is > grabbing game > open things > stove > cut lettuce and tomato > cook patty, flip, melt cheese > toast buns, ketchup, mustard > stack and plate > whole burger > whole burger, calm like an expert.

He starts frazzled and ends calm. That arc is the video.

The burger, bottom to top: toasted bun, ketchup, patty, melted cheese, tomato, pickles, lettuce, mustard, toasted bun. Food starts in the fridge, pickles start in the jar, it ends on the plate.

## frog facts the physics should respect
4 fingers per hand, no real thumb, weak short front legs, huge back legs. The tongue is the best grabber: fast, soft, sticky, can pull a bit more than his own weight, and letting go neatly is hard. Skin must stay moist, so standing at the stove dries him out. He barely notices things that aren't moving.

## how it fits together
- `frank/` physics (MuJoCo) and training (PPO, PyTorch). `python -m frank.train` resumes by itself.
- `runs/*.json` one file per recorded run. Movement, not video. `runs/index.jsonl` lists them, `status.json`, `progress.jsonl` and `alerts.jsonl` feed the page.
- `web/` three.js. `stage.js` plays a run file. The page and the camera both use it.
- `film.mjs` re-films any run from any angle into `footage/`.
- Page: http://localhost:4600

### run file
`{meta, fps:50, bodies:[names], pos:[frame][body][x,y,z], quat:[frame][body][w,x,y,z], feel:[frame], target:[frame][x,y], calm:[frame], got:[frame]}`
Coming with lesson 4 (A writes, B and C read): `props: {name: {pos:[frame][3], quat:[frame][4]}}` and `food: [frame]{patty:0..2, flipped, toast:0..2, melt:0..1, stove:bool, cut:{lettuce,tomato}, sauce:{ketchup,mustard}, stack:[names]}`. 0 raw, 1 perfect, 2 burnt. Old files without these must still play.

Axes: x along the counter, y toward the back, z up. Stations are in `frank/body.py`.

## who owns what
| agent | files |
|---|---|
| A body and lessons | frank/body.py env.py brain.py lessons.py train.py recorder.py ready.py, school.sh |
| B kitchen and cooking | frank/cooking.py (new), web/kitchen.js, tests/ |
| C looks | web/frank.js, web/style.css, lights and materials in web/stage.js |
| D page and alerts | frank/server.py notify.py, web/index.html, web/index.js |
| E camera crew | film.mjs, web/film.html, cameras in web/stage.js, montage.py (new), CAMERA.md, footage/, video/ |

Only edit your own files. Need a change in someone else's? Add a line to `NOTES.md` starting with their letter. Read NOTES.md before each new task.

All 5 share this folder. Commit only your own files by name (`git add file file`, never `-A`), small commits, `git push origin main`. The repo is PUBLIC: no tokens, no .env, no personal info. Never use --force. Don't delete runs/ or footage/, that's her video.

The live trainer is running while you work. Test on separate short runs, never on runs/brain.pt.

"Done" means you ran it and looked at it. Take a picture with film.mjs and actually open it before saying something looks good.
