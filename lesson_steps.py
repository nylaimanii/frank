"""what is in the lesson video, step by step. see lesson_cut.py"""
from lesson_cut import *
import lesson_cut as C
P = "L05_0016220160_passed"; PAN, BUN, SAUCE, STOVE, JAR, KNIFE = dict(az=-170, el=38), dict(az=150, el=38), dict(az=170, el=55), dict(az=-100, el=38), dict(az=-60, el=17), dict(az=-140, el=38)
BEAUTY = dict(pos=[-.35, 1.45, .72], at=[.04, .72, .43], fov=24); LOW = dict(az=170, el=35)
def opening_shots():
    step("open", "meet frank")
    note("look", "his glasses"); shot(P, 0, 4.5, shot="pose_glasses", num=False, ring=False, speed=1)
    note("look", "his bow tie"); shot(P, 0, 4.5, shot="pose_tie", num=False, ring=False)
    note("look", "his tiny hat"); shot(P, 0, 4.5, shot="fixed", cam=dict(pos=[.32, -1.12, 1.02], at=[0, -.6, .28], fov=16), z=(1, 1.08), num=False, ring=False, still=True)
    note("look", "his tongue"); shot(P, 0, 4.5, shot="fixed", cam=dict(pos=[.62, -1.32, .42], at=[.0, -.74, .2], fov=26), z=(1, 1.06), num=False, ring=False, tongue=True)
    note("look", "his legs"); shot(P, 0, 4.5, shot="pose_legs", num=False, ring=False)
    note("look", "all of him"); shot(P, 0, 4, shot="pose_front", num=False, ring=False)
def walking():
    step("walking", "walking"); A, Z = "L01_0000000000_first_ever", "L01_0001966080_passed"
    note("first", "his very first try. a few steps the wrong way, then he tips over backward", bad="he starts with random numbers in his brain, so he just wiggles"); shot(A, .06, 5); shot(A, 4.9, 6.2, shot="face", rng=(2, 6.4))
    fly(1, 0, 6894, 13, True, "he falls over, again and again")
    note("fail", "he throws himself backward and lands on his head, looking straight at us", bad="he pushes off with all his strength and has no balance yet"); B = shot("L01_0000104448", .02, 3); shot(B, 3, 4.4, shot="face", rng=(1, 4.6))
    fly(1, 6894, 25686, 13, True, "he starts to get to the red circle")
    note("fail", "the first time we see him reach the red circle. half a second later he tips over", bad="he can get there now, but not stop"); B = shot("L01_0000503808", .04, 3.1); shot(B, 3.1, 4.3, shot="face", rng=(1, 4.5))
    fly(1, 25686, 36498, 11, True, "more and more of them stay on their feet")
    note("win", "the first time he really walks: from circle to circle, five in a row", good="this is the first one"); B = shot("L01_0000903168", .1, 6.6)
    note("fail", "same try, a moment later: he flips over and tumbles off the front of the kitchen", bad="he goes too fast to catch himself"); shot(B, 8.2, 13.1, cam=dict(az=-20, el=9), rng=(7.1, 13.2), at=11.5)
    fly(1, 36498, 40204, 8, True, "his twin's last tries")
    note("fail", "he reaches a circle and goes over headfirst", bad="walking is good, landing isn't"); shot("L01_0001505280", 6.6, 10, rng=(5.6, 11), at=8.4)
    note("best", "circle after circle, and he doesn't fall"); shot(Z, 1., 9.2, hold=2.4, rng=(.6, 9.4), z=(1, 1.06)); took(2.4, MADE[A], MADE[Z])
def staying():
    step("staying", "staying in the kitchen"); A, Z = "L02_0001966080_day_one", "L02_0005283840_passed"
    note("first", "his first try. he can walk, so he walks right off the edge", bad="nobody told him the kitchen ends"); shot(A, 7.2, 13.05, rng=(6.8, 13.1), at=11)
    fly(2, 0, 15880, 11, True, "off the edge, or flat on his back, but less and less")
    note("fail", "he gets to three circles and stays in, then he flips over", bad="now he brakes so hard that he tips over"); shot("lapse/P2_L02_0056084", 0, 3.96, hold=1.1)
    fly(2, 15880, 21003, 8, True, "he stays in most of the time")
    note("best", "circle after circle, close to the edge, and he never falls off"); shot(Z, 2.4, 10.6, hold=2.4, z=(1, 1.06)); took(2.4, MADE[A], MADE[Z])
def places():
    step("places", "finding where everything is"); A, Z = "L03_0005283840_day_one", "L03_0005775360_passed"
    note("first", "the red circles are now the real places: fridge, board, jar, stove, sauce, plate. he gets to the first ones right away, because he can already walk", bad="nothing yet, it's an easy start"); shot(A, 0, 3.6)
    note("fail", "he runs past the place he's sent to and flips onto his head", bad="he's too fast to stop at a place"); shot("lapse/P2_L03_0061636", 0, 1.62, hold=1.2)
    fly(3, 60, 1713, 9, True, "from place to place")
    note("fail", "he finds six places in a row, then goes headfirst", bad="he knows the way, he just trips on it"); shot("lapse/P2_L03_0063290", 5.2, 9.4, hold=1.1)
    fly(3, 1713, 2437, 6, True, "the last tries")
    note("best", "straight from one place to the next"); shot(Z, 0, 7.4, hold=2.4, z=(1, 1.06)); took(2.4, MADE[A], MADE[Z])
def grabbing():
    step("grabbing", "grabbing"); A, Z = "L04_0005775360_day_one", "L04_0012410880_passed"
    note("first", "his first try. he walks to the patty and sits on it", bad="the step before taught him to stand exactly on the spot. his tongue can't reach what's under his own belly"); shot(A, 0, 5.6)
    note("change", "what he was doing wrong: he stands on the patty, turns around, and leaves off the front of the kitchen", bad="standing on the food paid the most points", change="the best spot is now one tongue away from the food, standing on it costs points, and looking at it pays. we found this on a practice copy, so the real frank had it from try 0. this clip is from after the change: it took him a long time to unlearn it")
    shot("L04_0005793792", 3., 9.1, rng=(2.5, 9.2), at=6)
    fly(4, 122, 4501, 16, True, "he gets close, he falls, no food")
    note("fail", "flat on his back, tongue straight up in the air. the lettuce rolls away", bad="he sticks his tongue out while he's falling"); B = shot("L04_0007206912", 1.5, 5, rng=(1.3, 6.2), at=3.58); shot(B, 4.9, 6.2, shot="face", rng=(3, 6.3))
    fly(4, 4501, 15694, 16, True, "now some of them get food")
    note("fail", "he gets his tongue on the patty and goes into a headstand on top of it", bad="he found the food, but he's still too close and too fast"); shot("L04_0009363456", .5, 5.6)
    fly(4, 15694, 18016, 11, True, "his twin's last tries")
    note("win", "the first time we have on film where the real frank gets food: the lettuce", good="for his first 38 hours (his own time) he passed 0 to 2%"); shot("L04_0010414080", 1., 5)
    note("best", "he stops one tongue away, sticks his tongue to the patty and lifts it up"); shot(Z, 2.5, 8.6, hold=2.4, rng=(2.1, 9)); took(2.4, MADE[A], MADE[Z])
def jar():
    step("jar", "the fridge and the jar"); A, Z = "L05_0012410880_day_one", "L05_0016220160_passed"
    note("first", "his first try. he walks up to the counter and has no idea what to do", bad="he has never opened anything"); shot(A, 0, 4.6, ring=False)
    note("fail", "frank against the jar: tongue out, flip, he lands on his head", bad="the grabbing taught him to aim at the floor, and the jar is above him"); B = shot("L05_0012490752", 2.04, 5.6, cam=JAR, ring=False, rng=(1.5, 7), at=4.24); shot(B, 5.6, 6.9, shot="face", ring=False, rng=(4, 7))
    note("change", "what he was doing wrong: he stands right under the jar with his tongue pointing down", bad="close enough, but aimed at the floor", change="pointing his tongue at the thing he wants to open now pays a little, and some practice starts stretched up. on a practice copy the jar went from 4% to 70%. the real frank had it from try 0 of this step, so this clip is from after the change too, he still had to learn it")
    shot("L05_0012589056", 5.6, 9.6, ring=False)
    fly(5, 824, 3010, 11, what="the first lids come off")
    note("win", "the lid comes off, the first one we have on film from a try with no help", good="tongue up, stick, pull"); shot("L05_0013142016", 5.4, 10, cam=JAR, ring=False, rng=(5, 11))
    fly(5, 3010, 14392, 11, what="jar and fridge, more and more")
    note("fail", "he opens the fridge, takes one step back, and he's gone", bad="he did everything right and forgot the edge"); shot("L05_0015740928", 7.3, 11.1, cam=dict(az=20, el=17), ring=False)
    note("best", "lid off, then he goes over and opens the fridge"); shot(Z, 2.3, 9.4, cam=JAR, ring=False, hold=2.4); took(2.4, MADE[A], MADE[Z])
def stove():
    step("stove", "the stove"); A, Z = "L06_0016220160_day_one", "L06_0016465920_passed"
    note("first", "his first try. he gets to the knob, flips over and rolls around with his legs in the air", bad="the knob is new, but pulling with his tongue isn't"); shot(A, 1.3, 6.4, ring=False, rng=(1, 6.6))
    note("win", "the first time he turns it on", good="the fridge taught him to pull, so it works almost right away"); shot("L06_0016226304", .8, 6.2, cam=STOVE, ring=False, rng=(.6, 7.55), at=2.8)
    fly(6, 31, 616, 9, what="knob, fire, again")
    note("fail", "he leans in for the knob, goes over it and lies there, tongue still out", bad="he leans too far"); shot("L06_0016318464", 4.7, 9.4, ring=False)
    fly(6, 616, 1737, 9, what="he gets it 9 out of 10 times now")
    note("best", "tongue on the knob, fire, done"); shot(Z, 2., 7.3, cam=dict(az=-110, el=38), ring=False, hold=2.4); took(2.4, MADE[A], MADE[Z])
def knife():
    step("knife", "the knife"); A, Z = "L07_0016465920_day_one", "L07_0236421120_passed"
    note("first", "his very first try. he licks the tomato and looks at the knife", bad="he has to grab the handle, pull it down with his whole body, let it up and cut again"); shot(A, 1.8, 8, ring=False, rng=(.3, 8.2))
    note("fail", "he pulls the tomato off the counter and onto himself", bad="he pulls the food instead of the knife"); shot("L07_0016478208", 1.7, 5.4, cam=dict(az=-70, el=27), ring=False, rng=(1.2, 5.45), at=3.44)
    fly(7, 76, 166177, 13, what="hundreds of ways to not cut a tomato")
    note("fail", "he cuts the lettuce once, stands up, and the rest of it lands on his face", bad="he keeps his tongue on the food after the cut"); shot("L07_0045225984", 1.4, 6.6, cam=dict(az=-90, el=20), ring=False, rng=(0, 8.2), at=5.2, hold=1.2)
    fly(7, 166177, 967136, 13, what="he practices in small steps now")
    note("change", "what he was doing wrong: he wiggles the knife, over and over, and never cuts", bad="pulling the knife closer paid points, letting it jump back cost almost nothing. wiggling paid about 335 points, a perfect cut 18", change="at try 971,568: going back costs exactly what going there paid"); shot("L07_0143671296", 3., 10.4, cam=dict(az=-90, el=27), ring=False, rng=(0, 11.8), at=8.5)
    note("after", "after the change: he pulls the food into place and leaves the knife alone. from 12% to 94% in five minutes"); shot("taped/P1_L07_1099648", 0, 2.96, cam=KNIFE, ring=False, hold=.8)
    fly(7, 981678, 1056570, 8, what="right after the change")
    note("change", "what he was doing wrong: he loses the lettuce on purpose, saves it, and loses it again", bad="saving the food paid more than losing it cost. losing it paid about 43 points, finishing 21", change="at try 1,074,459: losing it costs exactly what saving it pays"); shot("L07_0157956096", 6., 13, cam=KNIFE, ring=False, rng=(5, 14), at=8.1)
    note("after", "after the change: two clean cuts"); shot("taped/P1_L07_1202995", 0, 3.84, cam=KNIFE, ring=False, hold=.6)
    note("win", "his first recorded go at the whole job after both changes: he walks up and cuts the lettuce twice, all by himself", good="the first whole one"); shot("L07_0169211904", .2, 4.05, cam=KNIFE, ring=False, hold=1.5)
    fly(7, 1109707, 1381652, 11, what="cut, cut, cut")
    note("best", "he pulls the tomato into place and cuts it twice"); shot("L07_0236052480", 1.4, 6, cam=KNIFE, ring=False, hold=2.6); took(2.6, MADE[A], MADE[Z], "his pass came 1,897 tries after this one, at 1,383,549. the time is till the pass")
def patty():
    step("patty", "the patty"); A, Z = "L08_0236421120_day_one", "jobs/whole_16"; f = raw("L08_0236421120_day_one")
    note("first", "his first try. he walks up, sits down and looks at the raw patty", bad="salt, pepper, wait, flip, cheese, and he knows none of it"); shot(A, .2, 3.6, cam=PAN, ring=False, hold=1.2)
    note("fail", "he salts the patty, flips it by accident, and falls on his back", bad="the shaker hits the patty when he pulls his tongue back"); shot("L08_0245145600", .3, 4.15, cam=PAN, ring=False, hold=1)
    fly(8, 57226, 158088, 10, what="salt, pepper, salt, pepper")
    note("fail", "he throws the cheese over his own head", bad="he pulls as hard as he pulled the knife"); shot("L08_0272670720", 0, 1.46, cam=PAN, ring=False, hold=1.5)
    fly(8, 158088, 775187, 10, what="cheese, shakers, waiting")
    note("change", "what he was doing wrong: he waits so nicely, then he steals the patty", bad="the quiz only looked if the patty was cooked at the end, so in 88% of his good tries he had picked it up in between", change="at try 866,065: if the patty is out of the pan for more than .3 seconds, the try is over"); shot("L08_0302407680", 3.8, 11.2, cam=PAN, ring=False, rng=(1, 11.3), at=7)
    note("after", "after the change: he sits still and lets it cook"); shot("jobs/wait_04", 2, 5.6, cam=PAN, ring=False)
    fly(8, 1044500, 1425638, 9, what="putting the shakers down")
    note("fail", "he lets go of the shakers, falls over, gets up, and falls over again", bad="he leans out too far over the counter"); shot("L08_0385609728", .8, 8.7, cam=PAN, ring=False, rng=(.5, 8.7), at=4)
    fly(8, 1425638, 1986020, 9, what="he practices from real situations now")
    note("win", "the flip, for real this time", good="tongue on, up, over, let go"); shot("jobs/flip_05", 0, 3.7, cam=PAN, ring=False, hold=1)
    fly(8, 1986800, 2943404, 9, what="the second side, the cheese")
    note("fail", "one more: the patty comes up with the shaker, flies past his head and rolls away", bad="the shaker touched the patty"); shot("L08_0590438400", 11.8, 15.25, cam=PAN, ring=False, hold=1)
    note("best", "a whole patty in one go: salt and pepper, stove on, wait, flip, cheese. faster while it cooks"); t = raw(Z)["meta"]
    shot(Z, 3.6, 59.2, cam=PAN, ring=False, hold=2.4, keys=[(0, 3.6), (4.6, 8.2), (7.6, 35.2), (11.6, 39.2), (13.2, 51.4), (19.6, 57.8), (20.6, 59.2)]); took(2.4, MADE[A], t["made"])
def buns():
    step("buns", "the buns"); A, Z = "L09_0613785600_day_one", "jobs/buns_06"
    note("first", "his first try. he turns the stove on and gets the bottom half in the pan, then he has no idea what comes next", bad="getting it in works, getting it out before it burns doesn't"); shot(A, .8, 7, cam=BUN, ring=False)
    note("fail", "he gets the bun out, throws it in the air and tips over backwards", bad="he pulls much too hard for something so light"); shot("L09_0613797888", 37.4, 42.3, cam=BUN, ring=False, rng=(36.8, 42.4), at=39.8)
    note("change", "what went wrong here was us: his tongue goes right through the bun, and it hangs there like a lollipop", bad="a mistake in our physics, the tongue already pulled from 2 mm away", change="at try 29,970: the tongue can't go through a bun anymore"); shot("L09_0613816320", 3.4, 8.2, cam=PAN, ring=False)
    note("fail", "the bun is in the pan. he leans over it, and drops onto his back", bad="he leans in too far"); shot("L09_0613847040", 8.6, 13.6, cam=BUN, ring=False, rng=(7.6, 14.7), at=10.8)
    fly(9, 442, 41746, 11, what="in, out, in, out")
    note("after", "after the change: he takes the top half out of the pan", good="the bun stays on the tip of his tongue"); shot("L09_0620777472", 0, 2.42, cam=PAN, ring=False, hold=1.2)
    fly(9, 41746, 87000, 9, what="both halves")
    note("best", "both halves toasted and out of the pan, one after the other. faster while they toast"); shot(Z, 1, 31.8, cam=BUN, ring=False, hold=2.4, keys=[(0, 1), (3.8, 4.8), (4.8, 12), (8.8, 16), (11, 18.2), (12.2, 26.8), (16.8, 31.6)]); took(2.4, MADE[A], raw(Z)["meta"]["made"], "he kept practicing till 406,475 while we built the sauce")
def sauce():
    step("sauce", "the sauce"); A, Z = "L10_0651632640_day_one", "L10_0780177408"
    note("first", "his very first try, and it works. there is mustard everywhere", bad="nothing, he learned it from the salt. a bottle is just a shaker with a mess in it"); shot(A, 2.6, 16.4, cam=SAUCE, ring=False, keys=[(0, 2.6), (4.6, 7.2), (5.4, 11), (10.4, 16)])
    fly(10, 0, 3034, 8, what="ketchup")
    note("fail", "ketchup all over the counter, and he keeps going. then he drags the bun away and it falls on the floor", bad="he doesn't know when it's enough"); shot("L10_0652283904_b", 13.2, 19.4, cam=SAUCE, ring=False, rng=(9, 19.4), at=17.9)
    fly(10, 3034, 10022, 8, what="more ketchup")
    note("fail", "the mustard works, but the bun comes along and ends up on the stove", bad="the bottle touches the bun and it sticks"); shot("L10_0653697024", 2.6, 7.8, cam=SAUCE, ring=False)
    note("win", "ketchup on the bun in about 3 seconds, bottle back down", good="short and clean, next to the ketchup war from before"); shot("jobs/ketchup_07", .4, 4.9, cam=SAUCE, ring=False, hold=1)
    fly(10, 10324, 1538000, 11, what="mustard, for six hours. he already had it, but our ai asked nyla a question and waited, so he just kept going")
    note("best", "mustard in under 3 seconds"); shot(Z, 0, len(raw(Z)["pos"]) / raw(Z)["fps"] - .04, cam=SAUCE, ring=False, hold=2.6); took(2.6, MADE[A], MADE[Z], "he already had clean mustard on film at about try 25,643, after 24 minutes. the rest is the six hours we left him alone")
def burger():
    step("burger", "the whole burger"); Z = "jobs/full_1191"
    note("first", "the first whole try. bun, plate, patty, and he falls over backward", bad="every job works alone, but nobody has ever done all of them in a row"); shot("jobs/burger_01", 27.6, 34.8, cam=SAUCE, ring=False)
    fly(12, 0, 22, 7, what="21 more tries, none of them works")
    note("win", "the first clean burger: bun, ketchup, patty, cheese, mustard, bun", good="117 seconds, one take"); shot("jobs/burger_23", 110.6, 118.9, cam=dict(az=-170, el=35), ring=False, hold=1.4)
    note("fail", "the very next try: everything is on it. then he knocks it all down and falls over", bad="he can't let go of it"); shot("jobs/burger_24", 122.4, 130.4, cam=SAUCE, ring=False)
    fly(12, 23, 124, 6, what="then lettuce and tomato come on top, and it starts all over")
    note("fail", "he walks along the edge with the cheese on his tongue, and falls off, cheese and all", bad="he looks at the cheese and not at the floor"); shot("jobs/full_old1_36", 221.4, 227.3, cam=LOW, ring=False)
    fly(12, 124, 306, 6, what="lettuce, tomato, lettuce, tomato")
    note("win", "the first clean one with lettuce and tomato", good="he comes in from above now, so he doesn't knock the pile over"); shot("jobs/full_old1_218", 248.2, 255.3, cam=dict(az=-170, el=35), ring=False)
    note("change", "what he was doing wrong: with the pickle on top, his tongue swings to the side and takes everything along. the tomato lands on his glasses", bad="he got the pickle to the right spot and then didn't let go", change="one brain picks the pickle up, another one only practices letting go. falling over costs points in practice. laying it down went from 0 to 32%. we changed that in practice, before try 493, so this clip is from after the change: the pickle still goes wrong a lot"); shot("jobs/full_267", 123.8, 130.6, cam=dict(pos=[.05, 1.45, 1.0], at=[.03, .62, .46], fov=25), shot="fixed", ring=False, rng=(123, 131.3))
    fly(12, 759, 1250, 7, what="everything on it, over and over")
    note("fail", "the patty rolls off the edge, and he jumps after it", bad="he never lets go of a patty"); shot("jobs/full_758", 188.4, 194.2, cam=LOW, ring=False)
    fly(12, 1250, 1683, 7, what="the last tries")
    note("best", "one clean burger, start to finish: stove, buns, salt, ketchup, patty, flip, cheese, mustard, lettuce, tomato, pickle, bun. normal speed when something happens, faster in between")
    ev = [2.68, 35.4, 50.24, 52.2, 66.56, 124.4, 129.08, 132.72, 139.88, 145.08, 169.84]; k, v, t = [(0, .3)], 0, .3
    for a, b in ((.3, 3.6), (34., 36.2), (49., 53), (65., 67.4), (122.8, 125.2), (127.9, 130), (131.4, 133.6), (138.6, 140.8), (143.8, 146), (168.2, 170.8), (173, 179.9)):
        if a > t: v += max(.8, (a - t) / 11); k.append((v, a))
        v += b - a; k.append((v, b)); t = b
    shot(Z, .3, 179.9, cam=SAUCE, ring=False, keys=k)
    shot(Z, 179.9, 187.2, cam=BEAUTY, shot="fixed", ring=False, z=(1, 1.1), hold=2.2, rng=(178, 187.9)); took(2.2, MADE["L12_0780779520_day_one"], raw(Z)["meta"]["made"], "the number counts every whole burger he tried on camera: 89, then 404 with lettuce and tomato, then 1,191 with the pickle too. the small steps he practiced for it in between aren't in there. the time is from his first burger practice to this one")
def ending():
    step("end", "frank"); note("look", "he looks at the camera"); shot(P, 0, 5, shot="pose_front", num=False, ring=False, z=(1, 1.12))
def build():
    for f in (opening_shots, walking, staying, places, grabbing, jar, stove, knife, patty, buns, sauce, burger, ending): f()
ABOUT = {
 "walking": "Nothing was changed in this step, he just kept practicing. An earlier test frank had knees that locked, but there's no clip of that.",
 "staying": "Nothing was changed in this step.",
 "places": "Nothing was changed in this step. Honest note: his first try already works pretty well, because he could walk. The fails are from his twin.",
 "grabbing": "The change was made on a practice copy before the real frank started, so it has no try number of its own.",
 "jar": "Both changes were made on a practice copy before the real frank started this step, so they have no try number of their own.",
 "stove": "Nothing was changed halfway. The fridge had already taught him to pull with his tongue.",
 "knife": "The longest one by far. There were dozens of fixes and tests, these are two of the biggest: both times he had found a way to get points without cutting. The others with a number: a new knife at 38,997, a firmer tongue at 77,802, food that really gets cut at 117,327, practice in small steps at 136,031.",
 "patty": "Many small jobs: salt, pepper, wait, flip, cheese. From try 139,155 every job has its own brain, so learning one doesn't ruin another. The brains for the patty come from a practice copy, those tries aren't in the number.",
 "buns": "One change, and the mistake was ours, not his.",
 "sauce": "He did it on his very first try, so there's no big change to show. Ketchup and mustard each got their own practice.",
 "burger": "The number counts whole burgers on camera: 0 to 88 the simple burger, 89 to 492 with lettuce and tomato, 493 to 1,683 with the pickle too. He made 3 clean ones in each round. In between he practiced the small jobs on copies, those tries aren't in the number."}
KIND = dict(first="first try", fail="FAIL", win="WIN", best="BEST ONE", change="WHAT WAS WRONG", after="AFTER THE CHANGE", lapse="time lapse", look="shot")
def script():
    """writes video/lesson_script.md from the cut itself, so the times always match the video"""
    nums, end, o = sorted(E.NUM), T[0], []; at = lambda f: next((q[2] for q in nums if round(q[0] * FPS) <= f < round(q[1] * FPS)), None)
    ids = {round(x["b0"] * FPS): x["job"].get("id", "") for x in E.SEG}; w = o.append
    w(f"# lesson video, for talking over\n\n`video/lesson_v1.mp4`, {clock(sec(end))} long. No music, no sound, no words. The number in the corner is the try number of that step, it starts at 0 and only goes up. When he gets it, the number above it is how long it really took us (hours:minutes:seconds).\n")
    w("**His twin:** the real frank's practice tries weren't saved in the first four steps, only single recordings. So the time lapses there are his twin: the same frog learning the same steps again. The twin has his tongue out from the start, the real one got his later. It's marked everywhere below.\n")
    w("**In the time lapses** every try is real and in order, and fails and wins come as often as they really did. Most of it runs 10 to 20 times as fast, and it slows down before and after the big moments. In the knife and the patty most practice tries are small steps that start halfway through the job, that's how he really practiced. The time next to each step is real time on the clock, from his first try to the one he gets it on, breaks included.\n")
    for i, s in enumerate(STEPS):
        z = STEPS[i + 1]["f0"] if i + 1 < len(STEPS) else end; w(f"\n## {s['title']} ({clock(sec(s['f0']))} to {clock(sec(z))})\n")
        if s.get("time"):
            t = s["time"]; h, m, ss = t // 3600, t // 60 % 60, t % 60; w(f"**{s['n']:,} tries, " + " ".join(x for x in (f"{h} h" if h else "", f"{m} min" if h or m else "", f"{ss} s") if x) + f" in real life.**{' ' + s['extra'][0].upper() + s['extra'][1:] + '.' if s['extra'] else ''}\n")
        if s["name"] in ABOUT: w(ABOUT[s["name"]] + "\n")
        R = [r for r in ROWS if r["step"] == s["name"]]
        for j, r in enumerate(R):
            e = R[j + 1]["f"] if j + 1 < len(R) else z; n = at(r["f"]); twin = r.get("twin") or "/P2_" in ids.get(r["f"], "")
            no = f", try {r['a']:,} to {r['b']:,}" if r["kind"] == "lapse" else f", try {n:,}" if n is not None else ""
            w(f"- **{clock(sec(r['f']))} to {clock(sec(e))} · {KIND[r['kind']]}{no}{' · his twin' if twin else ''}:** {r['what']}.")
            for k, l in (("bad", "what went wrong"), ("change", "what we changed"), ("good", "why it's good")):
                if r.get(k): w(f"  - {l}: {r[k]}")
    (ROOT / "video/lesson_script.md").write_text("\n".join(o) + "\n")
