"""Lesson 8, patty and cheese. A long job, so a small planner looks at the food and picks the next step. Frank's one brain does all of them.

salt and pepper the top, stove on, wait, flip, salt and pepper the new top, cheese on, let it melt.
The planner never moves anything. It only decides what he's after, and he can see that.
Practice tries can start partway, from poses his own body got into (starts_grill.npz). Quizzes and recordings start from raw.
"""
import os
import numpy as np
from . import cooking as C, objects
from .cooking import ITEMS, HINGES, PAN
from .env import FrankEnv, DT, KNOB_GRIP, KNOB_ON, BOUNDS, LEGS, TONGUE_OUT, turn, unturn, quat_axes

STEPS = ["knob", "salt", "pepper", "flip", "cheese", "wait"]
SEES = STEPS + ["season", "cooked under", "cooked on top", "pan heat", "melt", "patty up", "carry x", "carry y", "tilt", "patty faces x", "patty faces y", "patty faces z"]
SEASONED, COOKED, MELTED = .7, .85, .7       # when the planner moves on. passing needs cooking.steps(), .6 to 1.4
CHEESE_AT = (.60, .72, C.TOP + .027 + .007)
DROP = 25                                    # losing the food or a shaker has to cost more than flinging it around can earn
CALM = 8                                     # looks (.04 s) it has to lie still before it counts
DRY = 4
REACH_Y = .80                                 # the shaker has to stay in the front of the counter. he tossed it to the back, and from y .86 on he never gets hold of it again (up to .78: 7 to 10 of 10 times)
STALL = 18                                   # seconds without finishing a step before a practice try starts over


class GrillEnv(FrankEnv):
    LOOSE = ["salt", "pepper", "patty", "cheese"]

    def make_model(self, film):
        self.things = ["knob"] + self.LOOSE; self.food, self.hinges = list(self.LOOSE), ["knob"]
        self.fd = C.Food(self.n0); self.job = np.zeros(self.n0, int); self.idle = np.zeros(self.n0, int); self.good_ = np.zeros(self.n0, bool); self.did = np.zeros(self.n0, bool); self.level = np.full(self.n0, 10.)
        self.lies = np.zeros(self.n0, int); self.away0 = np.zeros(self.n0); self.counted = np.zeros((self.n0, 12), bool); self.dry = np.zeros(self.n0); self.salt0 = np.zeros(self.n0); self.sat = np.zeros(self.n0, bool); self.furthest = np.zeros((self.n0, 12)); self.key = np.zeros(self.n0, int); self.dn0 = np.zeros(self.n0, bool); self.touched = np.zeros((self.n0, 6), bool); self.way = None; self.says = 0; self.mid = np.zeros(self.n0, int); self.busy_with = np.full(self.n0, -1); self.side = np.ones(self.n0); self.hole0 = np.zeros((self.n0, 3)); self.carry0 = np.zeros(self.n0)
        m = objects.build(["stove"] + self.LOOSE, edge=film, places={"patty": ((PAN[0], PAN[1], PAN[2] + .015), (1, 0, 0, 0)), "cheese": (CHEESE_AT, (1, 0, 0, 0))}, gone=["pepper"] if self.simple else [])          # one shaker, salt and pepper mixed. the second one isn't in the kitchen. only its numbers stay in the state, so everything he learned from still fits
        return m

    simple = True               # nyla, dec 28: one shaker with salt and pepper mixed, one side, and he may try a job again as long as it can still be fixed
    GONE = np.array([0, -5., -3, 1, 0, 0, 0])
    def one_shaker(self, i):
        """practice and quiz starts with the pepper in his job: the shakers have the same shape and weight, so it's simply the mixed one now"""
        q = self.s[:, 1:1 + self.nq]; v = self.s[:, 1 + self.nq:1 + self.nq + self.nv]; e = i[self.mid[i] == 2]; f = self.fd
        q[e, 22:29] = q[e, 29:36]; v[e, 21:27] = v[e, 27:33]; self.mid[e] = 1
        f.season[e, :, 0] = f.season[e, :, 1]; f.season[i, :, 1] = f.season[i, :, 0]; q[i, 29:36] = self.GONE; v[i, 27:33] = 0

    # ---- where things are
    def loose(self, k): a = 22 + 7 * k; return self.qpos[:, a:a + 7]

    def thing_pos(self):
        a, h, g = self.qpos[:, 21], HINGES["knob"]["at"], KNOB_GRIP[0]
        knob = np.stack([h[0] + g[0] * np.cos(a), h[1] + g[1] + 0 * a, h[2] - g[0] * np.sin(a), np.cos(a / 2), 0 * a, np.sin(a / 2), 0 * a], 1)
        return np.stack([knob] + [self.loose(k) for k in range(4)], 1)

    def pose(self): return {n: (self.loose(k)[:, :3], self.loose(k)[:, 3:]) for k, n in enumerate(self.LOOSE)}

    def patty(self):
        """(which face is up, middle, how much its own top points up). face 0 = its bottom, 1 = its top"""
        p = self.loose(2); up = C._up(p[:, 3:]); return np.where(up > 0, 1, 0), p[:, :3], up

    def in_pan(self):
        """the patty lies in the pan, not in the air and not on the rim"""
        p = self.loose(2); return self.fd._in_pan(p[:, :3], ITEMS["patty"]["size"][1])      # the same rule the cooking uses: flat on the bottom of the pan

    def on_patty(self):
        c, p = self.loose(3), self.loose(2); d = c[:, 2] - p[:, 2]
        return (np.linalg.norm(c[:, :2] - p[:, :2], axis=1) < .045) & (d > .01) & (d < .035)

    # ---- the planner
    def plan(self):
        i, f = np.arange(self.n), self.fd; top, _, up = self.patty(); under = 1 - top
        s, low, high = f.season[i, top], f.patty[i, under], f.patty[i, top]; cheese = self.on_patty()
        late = high >= .6                                      # the top is cooked, so he already flipped it
        pepper = (self.level >= 8.8) & ~late          # on the first side the pepper comes first: it stands on the outside, so nothing is in the way of his tongue. he gets to the flip in 443 of 1,200 tries instead of 256
        job = np.select([pepper & (s[:, 1] < SEASONED), s[:, 0] < SEASONED, s[:, 1] < SEASONED, ~f.stove & ((low < COOKED) | (f.melt < MELTED)), late & (low >= .4) & ~cheese,
                         low < COOKED, ~late, f.melt < MELTED], [2, 1, 2, 0, 4, 5, 3, 5], 5)
        ok = lambda v: ((v >= .6) & (v <= 1.4)).reshape(self.n, -1).all(1)
        if self.simple: job = np.select([f.season[:, :, 0].max(1) < SEASONED, ~f.stove & ((low < COOKED) | (f.melt < MELTED)), late & (low >= .4) & ~cheese, low < COOKED, ~late, f.melt < MELTED], [1, 0, 4, 5, 3, 5], 5)
        self.good_ = ok(f.patty) & (ok(f.season) if not self.simple else ok(f.season.max(1)) & (f.season <= 1.4).all((1, 2))) & (f.melt >= .6)
        # a flip is only over when the patty lies there upside down, and the cheese when it lies on the patty: let go of, and still for a moment. In the air doesn't count
        b = self.busy_with; b = np.where((b == 3) | (b == 4) | self.down() & (b == self.job), b, -1); job = np.where((b >= 0) & (self.lies < CALM), b, job)
        # the stove is only done when the knob is well past the click, or has stayed on for half a second. right at the click his tongue was still on it and pulled it off again. only when he does several jobs in a row
        job = np.where((self.busy_with == 0) & (self.level > 8) & f.stove & (self.qpos[:, 21] < 1.2) & (self.burning < 12), 0, job)
        return np.where(self.level == 8.7, np.where(self.kept >= self.STAY, 5, 0), job)          # only the knob, until it has stayed where it should be for a second

    def settle(self):
        """how long the patty or the cheese has been lying where it belongs, not held and not moving"""
        dn = self.down(); k = np.where(dn, self.job - 1, np.where(self.job == 4, 3, 2)); v = np.stack([self.qvel[:, 21 + 6 * j:27 + 6 * j] for j in range(4)], 1)[np.arange(self.n), k]
        there = np.where(self.job == 4, self.on_patty(), (self.patty()[2] * self.side < -.8) & self.in_pan()); there = np.where(dn, self.shaker_down()[0], there)
        free = (self.chase()[3] > .008) | (self.sticky < .3)
        self.there = there; self.lies = np.where(there & free & (np.linalg.norm(v[:, :3], axis=1) < .08) & (np.linalg.norm(v[:, 3:], axis=1) < 1.5) & (np.isin(self.job, (3, 4)) | dn), self.lies + 1, 0)

    ITEM = np.array([0, 1, 2, 3, 4, 3])

    def which(self, job): return job + 6 * (self.patty()[0] * np.isin(job, (1, 2)))        # salt and pepper are a job of their own on each side

    # the knob as its own job, on and off (step 8.7). he feels how far it is turned and which way it should go, and it only counts when it stays there after he let go
    off, turned, kept, see_knob, STAY = np.zeros(1, bool), np.zeros(1, bool), 0, False, 25          # see_knob: his older brains never had these senses for the knob, so they only come on for a brain that learned with them
    def knob_there(self):
        a = self.qpos[:, 21]; return np.where(self.off, (a < .6) & ~self.fd.stove, (a > 1.0) & self.fd.stove)
    def knob_let_go(self):
        """the knob is where it should be and he let go of it: more the further his tongue is away"""
        gap = self.chase()[3]; return self.knob_there() * (30 + (gap > .008) * (10 + 80 * np.clip(gap, 0, .1)))          # turning it back costs exactly what turning it paid

    def new_target(self, i):
        self.busy_with[i] = -1; self.lies[i] = 0; mid = self.mid[i].copy(); self.mid[i] = 0      # practice that starts with the patty half turned: it's still the flip he's doing
        self.job[i] = np.where(mid > 0, mid, self.plan()[i]); self.busy_with[i] = self.job[i]; self.item[i] = self.ITEM[self.job[i]]
        self.target[i] = self.thing_pos()[i, self.item[i], :2]
        self.held[i] = 0; self.stuck_once[i] = self.chase()[3][i] < .012; self.idle[i] = 0       # no points for touching what he already holds
        self.key[i] = self.which(self.job)[i]; self.away0[i] = self.going()[i]; self.dn0[i] = self.down()[i]; self.look_there(); self.side[i] = np.where(mid == 3, 1, np.sign(self.patty()[2][i])); self.key[i] = self.which(self.job)[i]; self.best_open[i] = np.maximum(self.open_now()[i], self.furthest[i, self.key[i]])      # only new progress pays, also when he comes back to a job

    def tip(self, k):
        """the hole in the top of a shaker"""
        s = self.loose(k); return s[:, :3] + turn(s[:, 3:], np.tile([0, 0, ITEMS["salt"]["size"][1]], (self.n, 1)))

    @property
    def hole(self): return np.where((self.job == 2)[:, None], self.tip(1), self.tip(0))

    def carry(self):
        """how far what he's holding is from being over the patty (x, y)"""
        p = self.loose(2)[:, :2]
        at = np.select([(self.job == 1)[:, None], (self.job == 2)[:, None], (self.job == 4)[:, None]], [self.tip(0)[:, :2], self.tip(1)[:, :2], self.loose(3)[:, :2]], p)
        return np.where((self.job == 3)[:, None], p - PAN[:2], at - p)      # flipping: the patty has to stay over the pan

    def open_now(self):
        """how far along this step is, 0 to 1"""
        i, f = np.arange(self.n), self.fd; top, _, up = self.patty(); s = f.season[i, top]
        near = 1 - np.minimum(np.linalg.norm(self.carry(), axis=1) / .4, 1)
        tip = lambda k: np.clip((1 - C._up(self.loose(k)[:, 3:])) / .75, 0, 1)        # nothing comes out until it's tipped over
        return np.select([self.job == 0, self.job == 1, self.job == 2, self.job == 3, self.job == 4],
                         [np.where((self.level == 8.7) & self.off, np.clip((1.57 - self.qpos[:, 21]) / (1.57 - .5), 0, 1), np.where(self.level == 8.7, np.clip(self.qpos[:, 21] / 1.1, 0, 1), np.clip(self.qpos[:, 21] / KNOB_ON, 0, 1))), .3 * near + .15 * near * tip(0) + .55 * np.minimum(s[:, 0] / SEASONED, 1), .3 * near + .15 * near * tip(1) + .55 * np.minimum(s[:, 1] / SEASONED, 1),
                          self.over(up), .7 * near + .3 * self.low()], np.clip(f.patty[i, 1 - top] / COOKED, 0, 1))

    def down(self):
        """enough salt (or pepper) is on this side, now the shaker has to go back on the counter. only when he does several jobs in a row"""
        i = np.arange(self.n); a = np.isin(self.job, (1, 2)) & (self.level > 8) & ~np.isin(self.level, (8.6, 8.8))
        return a & (self.fd.season[i, self.key // 6, np.clip(self.job - 1, 0, 1)] >= SEASONED)

    SPOT = np.array([[-.02, .74, 0], [.155, .74, 0]]) + [0, 0, C.TOP + .038]          # where the salt and the pepper go back: left of the pan. in front of the pan there is no counter, only the floor
    FREE = np.linspace(-.07, .165, 24); APART = .12          # places in the front of the counter, left of the pan. and how far apart the two shakers have to stand: 8 cm apart he seasons the second side in 47%, 14 cm apart in 62%, because he knocks the other one over when he reaches for his
    def other(self): return np.where((self.job == 2)[:, None], self.loose(0), self.loose(1))
    def spots(self):
        """where this shaker goes back: his usual place, unless the other one is too close to it. then the free place furthest from it"""
        me = np.where(self.job == 2, 1, 0); o = self.other(); g = self.SPOT[me].copy()
        near = np.linalg.norm(o[:, :2] - g[:, :2], axis=1) < self.APART + .02; far = self.FREE[np.abs(self.FREE[None] - o[:, :1]).argmax(1)]; g[:, 0] = np.where(near, far, g[:, 0]); return g

    def look_there(self):
        """the shaker is done: he turns to where it goes back, like he turns to anything else he goes to"""
        d = self.down(); self.target[d] = self.spots()[np.arange(self.n), :2][d]

    def other_safe(self):
        """the other shaker is still on the counter or in the pan, and not falling. twice it was already on its way down when the put-down counted"""
        if self.simple: return np.ones(self.n, bool)          # there is no other one
        o = np.where((self.job == 2)[:, None], self.loose(0), self.loose(1)); v = np.where((self.job == 2)[:, None], self.qvel[:, 21:24], self.qvel[:, 27:30])
        return (o[:, 2] > C.TOP) & (o[:, 1] > .65) & (np.linalg.norm(v, axis=1) < .3)

    front0, grip_ = np.ones(1, bool), (np.zeros(1),) * 3
    def other_stays(self):
        """seasoning only counts when he leaves the other shaker where he can reach it. in 16% of his good salt tries he had pushed the pepper to the back, and from there he never gets it. if it already was at the back, that's not his fault"""
        if self.simple: return np.ones(self.n, bool)
        o = np.where(self.job == 2, self.qpos[:, 23], self.qpos[:, 30]); return self.other_safe() & ((o < REACH_Y) | ~self.front0)

    def shaker_down(self):
        """the shaker he used: is it back on the counter, beside the pan? and how much putting it down pays so far"""
        p = self.shaker(); go = self.spots()[np.arange(self.n)] - p[:, :3]; out = np.linalg.norm(p[:, :2] - PAN[:2], axis=1); up = p[:, 2] - C.TOP; gap = self.chase()[3]
        there = (out > .175) & (p[:, 1] > .66) & (up > 0) & (up < .05) & (p[:, 1] < REACH_Y) & (p[:, 0] > -.1) & (np.linalg.norm((p - self.other())[:, :2], axis=1) > self.APART) & self.other_safe(); side = np.clip(1 - np.linalg.norm(go[:, :2], axis=1) / .4, 0, 1)
        side = np.where(there, 1, side); low = side ** 2 * (1 - np.clip((up - .04) / .2, 0, 1))          # anywhere in the front of the counter is fine, it does not have to be exactly that spot
        return there, 40 * side + 15 * low + (there & (gap > .008)) * (10 + 80 * np.clip(gap, 0, .1))

    def let_go(self):
        """the cheese lies on the patty and he let go of it: more the further his tongue is away"""
        gap = self.chase()[3]; return ((self.job == 4) & self.on_patty() & (gap > .008)) * (10 + 80 * np.clip(gap, 0, .1))

    def going(self): return np.where(self.level == 8.7, self.knob_let_go(), np.where(self.down(), self.shaker_down()[1], self.let_go()))

    def low(self):
        """the cheese is over the patty: how close it is to lying on it"""
        c, p = self.loose(3), self.loose(2); return (np.linalg.norm(c[:, :2] - p[:, :2], axis=1) < .05) * np.clip(1 - (c[:, 2] - p[:, 2] - .025) / .08, 0, 1)

    def over(self, up):
        """how far along the flip is: turned over, and flat on the bottom of the pan. leaning on the rim isn't finished"""
        t = up * self.side; p = self.loose(2); far = np.linalg.norm(p[:, :2] - PAN[:2], axis=1)
        return .5 * (1 - t) / 2 + .5 * np.clip(-t, 0, 1) * np.clip(1 - (far - .05) / .09, 0, 1) * np.clip(1 - (p[:, 2] - PAN[2] - .014) / .05, 0, 1)

    def good(self): return np.where(self.level <= self.ONE, self.did, self.good_)

    def stand(self): return np.where(self.item == 0, .42, .36)

    # ---- starting a try
    # smaller steps, see STEPS in lessons.py. each one: which moments he starts from, all of them poses his own body got into
    KINDS = {8.8: ["first_side"], 8.7: ["knob_ends"], 8.6: ["season_side"], 8.4: ["cheese_side"], 8.3: ["wait_stove", "wait_stove", "wait_stove", "wait_cheese"], 8.2: ["next_salt>pepper", "next_pepper>stove", "next_pepper>cheese"], 8.5: ["next_salt>pepper", "next_flip>salt", "next_pepper>cheese", "next_pepper>stove"], 1: ["salt_over"], 2: ["salt_held", "salt_over"], 3: ["salt_near", "salt_held"], **{4 + k / 10: [f"flip_{k}"] for k in range(1, 7)}, 5: ["flip_near", "flip_held"], 6: ["cheese_way"], 6.7: ["cheese_over"], 6.8: ["cheese_over", "cheese_held"], 7: ["cheese_near", "cheese_held"],
             8: ["salt_near", "flip_near", "cheese_near", "knob"], 9: ["salt_near", "flip_near", "cheese_near", "knob"]}
    ONE = 8.8                                    # up to here he only has to finish the one thing he started on. from 9 on, everything that's left

    BACK = 76                                    # the cheese's way down: that many moments (.04 s) before letting go is the very start of it
    alone, burning = False, 0          # burning: how long the stove has been on, in moments of .04 s
    def in_the_pan(self):
        """practice only: the shaker he should put back landed in the pan. that moment is kept, so he can practise getting it out again, and after 5 s of it just lying there the try is over"""
        if self.oops is None: self.oops = [], np.zeros(self.n0, int)
        if self.again is None: self.again = np.zeros(self.n0, bool)
        bank, lay = self.oops; p = self.shaker(); lay[:] = np.where(self.down() & (np.linalg.norm(p[:, :2] - PAN[:2], axis=1) < .175) & (self.chase()[3] > .008) & (self.t > 1), lay + 1, 0)
        for e in np.flatnonzero((lay == 12) & (self.fd.patty.max(1) < 1) & ~self.again & (np.linalg.norm(self.loose(2)[:, :2] - PAN[:2], axis=1) < .05)):          # only real mistakes with the patty still in the middle of the pan, and none from a try that began in one: those piled up until 9 in 10 had the patty next to the pan
            bank.append((self.s[e].copy(), int(self.job[e]), {q: np.array(getattr(self.fd, q)[e], copy=True) for q in self.KEEP}))
        del bank[:-400]; self.sat |= lay > 5 / DT; lay[self.sat] = 0
    oops, again, out = None, None, 0
    WAIT = 370                                   # the whole wait in moments (.04 s), from the click of the stove until the first side is done
    def how_long(self, i):
        """waiting, learned backwards: first only the last 2 seconds of cooking. when more than 60% of his longest waits work, they get half a second longer"""
        side = self.small in (8.4, 8.6, 8.7, 8.8)          # the cheese from the side: the same way, but counted back from the moment he grabs it
        if self.way is None: self.way = [], 10 if side else 50, np.full(self.n0, -1)
        won, back, k0 = self.way; got = [bool(self.did[e]) for e in i if k0[e] >= .6 * back and self.level[e] == self.small]; won += got; k0[i] = -1
        if len(won) >= 60 and got:
            rate = np.mean(won[-120:]); self.says = self.says + 1
            if self.says % 25 == 0 or rate > .6: print(f"    {'the knob, both ways' if self.small == 8.7 else ('shaker' if self.small in (8.6, 8.8) else 'cheese') + ' from the side, before the grab' if side else 'waiting'}: up to {back * DT:.1f} s, the longest ones work {rate:.0%}", flush=True)
            if rate > .6 and back < (60 if self.small == 8.7 else 120 if side else self.WAIT): back = min(back + (4 if side else 12), 60 if self.small == 8.7 else 120 if side else self.WAIT); won = []
            self.way = won[-120:], back, k0

    def how_far(self, i):
        if self.small in (8.3, 8.4, 8.6, 8.7, 8.8): return self.how_long(i)
        """laying the cheese on, learned backwards: when more than 60% of his furthest starts work, they move two moments further back"""
        if self.way is None: self.way = [], 10 if self.small == 8.2 else 2, np.full(self.n0, -1)
        won, back, k0 = self.way; got = [bool(self.did[e]) for e in i if k0[e] >= .6 * back and self.level[e] == (8.2 if self.small == 8.2 else 6)]; won += got; k0[i] = -1
        if len(won) >= 60 and got:
            rate = np.mean(won[-120:]); self.says = self.says + 1
            if self.says % 25 == 0 or rate > .6: print(f"    {'shaker down' if self.small == 8.2 else 'cheese'}: starts up to {back} moments back, the furthest ones work {rate:.0%}", flush=True)
            if rate > .6 and back < (100 if self.small == 8.2 else self.BACK): back += 2; won = []
            self.way = won[-120:], back, k0

    def put_food(self, i):
        self.how_far(i); k = len(i); f = self.fd; f.reset(i); self.good_[i] = False; self.did[i] = False; self.off = np.resize(self.off, self.n0).copy(); self.off[i] = False; self.turned = np.resize(self.turned, self.n0).copy(); self.turned[i] = False; self.kept = np.resize(self.kept, self.n0).copy(); self.kept[i] = 0; self.counted[i] = False; self.furthest[i] = 0; self.touched[i] = False; f.pose = self.pose()
        self.s[i, 1 + 21] = 0; lv = np.full(k, float(self.small or 10))
        if self.practice and self.alone:             # one brain per job: his other jobs have their own frozen brains, so every try is about this one. a quarter of them on its own smaller steps
            mine = {3: [1, 2], 5: [4.4, 4.5, 4.6], 7: [6, 6.7, 6.8], 8.4: [7], 8.6: [3], 8.8: [3]}.get(self.small)
            if mine: lv = np.where(self.rng.random(k) < .25, self.rng.choice(mine, k), lv)
        elif self.practice and self.small and self.small > 1:
            # with 30% spread over all of them he forgot the salt while he learned the flip, 79 to 23%. half of it now, and as much of each job he knows
            # and mostly the whole jobs, grabbing it himself included: spread over all their small steps, the flip still fell from 86 to 27% while he learned the cheese
            old = [s for s in self.KINDS if s < self.small]; jobs = [[s for s in j if s in old] for j in ([3, 3, 3, 3, 2, 1], [5, 5, 5, 5, 4.6, 4.4] if self.small > 5 else [s for s in old if 4 < s < 5], [7, 7, 6.8, 6.7, 6] if self.small > 6.8 else [s for s in old if 6 < s < 7])]; jobs = [j for j in jobs if j]
            part = np.array([2., 2., 1.])[:len(jobs)] if self.small < 7 else np.ones(len(jobs)); pick = self.rng.choice(len(jobs), k, p=part / part.sum())
            lv = np.where(self.rng.random(k) < (.5 if self.small > 4 else .3), [self.rng.choice(jobs[j]) for j in pick], lv)       # some tries from the earlier steps, so he doesn't forget them
        self.level[i] = lv
        for e, l in zip(i, lv):
            if l < 10: self.partway(e, self.KINDS[l][self.rng.integers(len(self.KINDS[l]))])
            elif self.rng.random() < self.practice: self.partway(e)
        w = i[self.level[i] == 8.2]; self.front0 = np.resize(self.front0, self.n0).copy(); self.front0[w] = np.where(self.mid[w] == 2, self.s[w, 1 + 23], self.s[w, 1 + 30]) < REACH_Y          # putting down: was the other shaker in reach when he started?
        if self.simple: self.one_shaker(i)
        f.stove[i] = self.qpos[i, 21] > .8; f.lit[i] |= f.stove[i]

    fine_ = None
    def put_fine(self):
        """practice starts where he just let go: only the ones where the shaker lies in a good place, the others can't be won anymore. from further back all of them"""
        if self.fine_ is None:
            z = self.poses; q = z["put"][:, 1:]; d = np.linalg.norm(q[:, 22:24] - q[:, 29:31], axis=1); y = np.where(z["put_job"] == 2, q[:, 30], q[:, 23]); self.fine_ = (z["put_k"] > 6) | (d > self.APART) & (y < REACH_Y)
        return self.fine_

    def partway(self, e, kind=None):
        """one try that starts in the middle. the food gets the values it would have had by then"""
        r, f, z = self.rng, self.fd, self.poses; self.eased[e] = True
        if self.again is not None: self.again[e] = False
        kind = kind or r.choice(["salt_near", "salt_held", "salt_over", "flip_near", "flip_held", "cheese_near", "cheese_held", "knob"], p=[.17, .12, .14, .14, .15, .1, .1, .08])
        if self.level[e] == 8.2 and self.practice and self.small == 8.2 and r.random() < .8:       # practice: he starts just after a calm letting go, then further and further back. quizzes: always right where his own job ended
            if self.oops and len(self.oops[0]) > 20 and r.random() < .1:       # his own mistake: the shaker lies in the pan, now get it out
                s, job, food = self.oops[0][r.integers(len(self.oops[0]))]; self.s[e] = s; self.mid[e] = job; self.way[2][e] = -1; self.again[e] = True
                for q in self.KEEP: getattr(f, q)[e] = food[q]
                return
            K = z["put_k"]; j = r.choice(np.flatnonzero((K <= self.way[1]) & self.put_fine())); self.way[2][e] = K[j]; self.s[e] = z["put"][j]; self.mid[e] = z["put_job"][j]
            for q in self.KEEP: getattr(f, q)[e] = z["put|" + q][j]
            return
        real = {5: "flip_real", 8.2: "put_real"}.get(self.small) if self.level[e] == self.small else None
        if real and real in z and (not self.practice or self.small == 8.2 or r.random() < .5):       # right where his own job before it ended in the real lesson, with the food as it was. quizzes: starts he never practises from
            n = real if self.practice else "quiz_" + real; J = z[n + "_job"]; j = r.choice(np.flatnonzero(J == r.choice(np.unique(J)))); self.s[e] = z[n][j]; self.mid[e] = J[j]
            for q in self.KEEP: getattr(f, q)[e] = z[n + "|" + q][j]
            return
        if kind == "knob_ends":                      # right where his other jobs ended, half on, half off. practice: first with his tongue still close to the knob, then further from the turning
            self.off[e] = r.random() < .5; w = "off" if self.off[e] else "on"; way = self.practice and self.small == 8.7 and r.random() < .7; n = f"knob_{w}" + ("_way" if way else ""); n = "quiz_" + n if not self.practice and "quiz_" + n in z else n
            j = r.choice(np.flatnonzero(z[n + "_k"] <= self.way[1])) if way else r.integers(len(z[n])); self.s[e] = z[n][j]; self.mid[e] = 0
            for q in self.KEEP: getattr(f, q)[e] = z[n + "|" + q][j]
            if way: self.way[2][e] = z[n + "_k"][j]
            return
        if kind in ("season_side", "first_side"):                    # he just flipped the patty and the shakers stand or lie where he put them, on his left. practice: first just before the grab, then further back
            pre = kind[:-5]          # season = the second side, first = the first side, right after he walked up to the counter or put the salt down
            way = self.practice and self.small in (8.6, 8.8) and r.random() < .7; n = pre + "_way" if way else "quiz_" + kind if not self.practice and "quiz_" + kind in z else kind          # quizzes: starts he never practises from
            fair = (np.where(z[n + "_job"] == 1, z[n][:, 24], z[n][:, 31]) < .84) & (z[n + "|patty"].max(1) < 1.15) if self.practice else True          # practice only: no tries that can't work, the shaker out of reach or the patty nearly burnt. the quiz keeps them
            j = r.choice(np.flatnonzero((z[pre + "_way_k"] <= self.way[1]) & fair)) if way else r.choice(np.flatnonzero((z[n + "_job"] == 1 + (r.random() < .5)) & fair)); self.s[e] = z[n][j]; self.mid[e] = z[n + "_job"][j]          # half salt, half pepper: the pepper is harder
            for q in self.KEEP: getattr(f, q)[e] = z[n + "|" + q][j]
            if way: self.way[2][e] = z[pre + "_way_k"][j]
            self.front0 = np.resize(self.front0, self.n0).copy(); self.front0[e] = self.s[e, 1 + (23 if self.mid[e] == 2 else 30)] < REACH_Y
            return
        if kind == "cheese_side":                    # he just put the pepper down on the left, the cheese is on his right. practice: moments from his own good tries, first just before the grab, then further back
            way = self.practice and self.small == 8.4 and r.random() < .7; n = "side_way" if way else "quiz_cheese_side" if not self.practice and "quiz_cheese_side" in z else kind
            j = r.choice(np.flatnonzero(z["side_way_k"] <= self.way[1])) if way else r.integers(len(z[n])); self.s[e] = z[n][j]; self.mid[e] = 4
            for q in self.KEEP: getattr(f, q)[e] = z[n + "|" + q][j]
            if way: self.way[2][e] = z["side_way_k"][j]
            return
        if kind.startswith("wait_"):                 # right where he turned the stove on, or let go of the cheese. all of them ends of his own tries
            if not self.practice: kind = "quiz_wait_stove" if "quiz_wait_stove" in z else "wait_stove"         # the quiz is only the long one. after the cheese it takes 2 s and nearly always works, that would only make the number look better
            j = r.integers(len(z[kind])); self.s[e] = z[kind][j]; self.mid[e] = 0
            for q in self.KEEP: getattr(f, q)[e] = z[kind + "|" + q][j]
            if self.practice and self.small == 8.3 and kind == "wait_stove" and r.random() < .8:       # practice: the patty is already partly cooked, so the wait is shorter. quizzes: always the whole wait
                k = r.integers(20, self.way[1] + 1); under = 1 - (C._up(self.s[e, None, 1 + 39:1 + 43])[0] > 0); f.patty[e] = 0; f.patty[e, 1 - (1 - under)] = max(COOKED - k * DT / C.COOK, 0); f.pan[e] = f.hot[e] = 1; f.lit[e] = True; self.way[2][e] = k
            return
        self.mid[e] = 4 if kind.startswith("cheese") else 3 if kind[-1].isdigit() else 0
        src = z[{"knob": "flip_near"}.get(kind, kind)]; j = r.integers(len(src))
        if kind.startswith("next_"):                 # right where one of his own jobs ended, with the food as it was then. he often still has the last thing on his tongue
            self.mid[e] = {"next_salt>pepper": 1, "next_pepper>stove": 2, "next_pepper>cheese": 2}.get(kind, 0) if self.level[e] == 8.2 else 0; self.s[e] = src[j]
            for q in self.KEEP: getattr(f, q)[e] = z[kind + "|" + q][j]
            return
        if kind == "cheese_way":                     # practice: from as far back as he can already do it. quizzes: always the whole way
            K = z["cheese_way_k"]; j = r.choice(np.flatnonzero(K <= self.way[1] if self.practice and self.small == 6 else K >= self.BACK - 6)); self.way[2][e] = K[j]
        self.s[e] = src[j]
        q = self.s[e, 1:1 + self.nq]; v = self.s[e, 1 + self.nq:1 + self.nq + self.nv]
        some = lambda lo=.75, hi=1.05: r.uniform(lo, hi)
        def on(): q[21] = 1.0; v[20] = 0; f.pan[e] = 1; f.lit[e] = True
        def turn_over(): w, x, y, zz = q[39:43].copy(); q[39:43] = -x, w, zz, -y                           # half a turn around its own x
        if kind.startswith("salt"):
            pepper = r.random() < .5
            if pepper:                                         # same shape and weight, so the same pose works for the pepper
                q[22:29], q[29:36] = q[29:36].copy(), q[22:29].copy(); v[21:27], v[27:33] = v[27:33].copy(), v[21:27].copy()
            top = 1 if C._up(q[None, 39:43])[0] > 0 else 0
            if top == 0:                                       # already flipped once
                on(); f.season[e, 1] = some(), some(); f.patty[e, 0] = some(.85, 1.1); f.patty[e, 1] = r.uniform(0, .3); f.hot[e] = 1
            if pepper: f.season[e, top, 0] = some()
            if self.practice and self.level[e] < 10 and r.random() < .6: f.season[e, top, int(pepper)] = r.uniform(0, .65)      # practice only: partly seasoned already, so he finds out what finishing it feels like
        elif kind.startswith("flip"):
            on(); f.season[e, 1] = some(), some(); f.patty[e, 0] = some(.85, 1.0); f.hot[e] = 1
        elif kind.startswith("cheese"):
            on(); turn_over(); f.season[e] = r.uniform(.75, 1.05, (2, 2)); f.patty[e, 0] = some(.85, 1.1); f.patty[e, 1] = r.uniform(.4, .7); f.hot[e] = 1
        else:
            q[21] = 0; f.season[e, 1] = some(), some(); q[1] = r.uniform(.1, .3); q[0] += r.uniform(-.1, .1)

    KEEP = ("pan", "patty", "hot", "toast", "melt", "season", "lit")
    def food_now(self, x):
        """so a saved practice try that started partway can be played back right"""
        return {k: np.round(np.asarray(getattr(self.fd, k)[x], float), 3).tolist() for k in self.KEEP}

    # ---- what he sees
    def see_board(self):
        """the cheese: where exactly it has to go, how it lies, if it's moving, and whether he already let go of it. before, he couldn't see how high it was over the patty"""
        o = np.zeros((self.n, 15)); on = self.job == 4; dn = self.down()
        if dn.any(): o += self.see_spot() * dn[:, None]
        if self.see_knob or self.small == 8.7:
            k = self.job == 0; a = self.qpos[:, 21]; o[k, 0] = (a[k] - .8) * 2; o[k, 1] = np.where(self.off, -1, 1)[k]; o[k, 2] = np.clip(self.qvel[k, 20], -3, 3) / 3; o[k, 3] = self.knob_there()[k]; o[k, 4] = np.clip(self.chase()[3][k], -.02, .2) * 5; o[k, 5] = np.minimum(self.kept, self.STAY)[k] / self.STAY
        sh = np.isin(self.job, (1, 2)) & ~dn
        if (self.see_other and (self.small or 9) > 8.8 or self.small in (8.6, 8.8)) and sh.any(): o += self.see_neighbour() * sh[:, None]
        if not on.any(): return o
        o0 = o.copy(); c, p, q = self.loose(3), self.loose(2), self.qpos[:, 3:7]; go = p[:, :3] - c[:, :3]; go[:, 2] += .021; gap = self.chase()[3]
        o[:, 0:3] = np.clip(unturn(q, go), -.2, .2) * 10; o[:, 3] = np.clip(-go[:, 2], -.05, .15) * 15; o[:, 4] = np.clip(gap, -.02, .2) * 5; o[:, 5] = self.on_patty(); o[:, 6] = gap > .008
        o[:, 7:10] = unturn(q, C._turn(c[:, 3:], np.tile([0., 0, 1], (self.n, 1)))); o[:, 10:13] = np.clip(unturn(q, self.qvel[:, 39:42]), -1, 1); o[:, 13] = np.minimum(self.lies, CALM) / CALM
        return np.where(on[:, None], np.nan_to_num(o), o0)

    see_other = False          # team.py turns it on when the seasoning brains in the team know these senses
    def see_neighbour(self):
        """while he seasons: where the OTHER shaker is. he has to leave it standing, and he never saw it: moving only that one changed none of his senses (agent B). the last place stays 0, team.py reads it as 'put it down'"""
        o = np.zeros((self.n, 15)); q = self.qpos[:, 3:7]; p, me = self.other(), self.shaker(); tip = self.chase()[2]; v = np.where((self.job == 2)[:, None], self.qvel[:, 21:24], self.qvel[:, 27:30])
        o[:, 0:3] = np.clip(unturn(q, p[:, :3] - self.qpos[:, :3]), -.8, .8) * 1.5; o[:, 3:6] = np.clip(unturn(q, p[:, :3] - tip), -.3, .3) * 4; o[:, 6:9] = unturn(q, C._turn(me[:, 3:], np.tile([0., 0, -1], (self.n, 1))))      # which way the bottom of HIS shaker points, seen from him. he only felt how far it tilts, so with a lying one he couldn't tell the two ends apart and took the closest
        o[:, 9] = np.clip(REACH_Y - p[:, 1], -.1, .15) * 8; o[:, 10:13] = np.clip(unturn(q, v), -1, 1); o[:, 13] = C._up(p[:, 3:])
        o[:, 12] = np.clip(unturn(me[:, 3:], tip - me[:, :3])[:, 2] / ITEMS['salt']['size'][1], -1.5, 1.5)      # and how high on it his tongue is: below 0 it pours
        if self.simple: o[:, 0:6] = o[:, 9:12] = 0; o[:, 13] = 0          # there is no other shaker to feel
        return np.nan_to_num(o)

    def see_spot(self):
        """the shaker is done: the same places in what he sees, now for where it goes back. all zero until then"""
        o = np.zeros((self.n, 15)); p, q = self.shaker(), self.qpos[:, 3:7]; go = self.spots()[np.arange(self.n)] - p[:, :3]; gap = self.chase()[3]; there = self.shaker_down()[0]
        v = np.where((self.job == 2)[:, None], self.qvel[:, 27:30], self.qvel[:, 21:24])
        o[:, 0:3] = np.clip(unturn(q, go), -.4, .4) * 5; o[:, 3] = np.clip(-go[:, 2], -.05, .2) * 10; o[:, 4] = np.clip(gap, -.02, .2) * 5; o[:, 5] = there; o[:, 6] = gap > .008
        o[:, 7:10] = unturn(q, C._turn(p[:, 3:], np.tile([0., 0, 1], (self.n, 1)))); o[:, 10:13] = np.clip(unturn(q, v), -1, 1); o[:, 13] = np.minimum(self.lies, CALM) / CALM; o[:, 14] = 1
        return o

    def see_more(self):
        i, f = np.arange(self.n), self.fd; top, _, up = self.patty(); o = np.zeros((self.n, len(SEES)))
        o[i, self.job] = 1; k = np.where(self.job == 2, 1, 0); c = self.carry()
        o[:, 6] = f.season[i, top, k]; o[:, 7] = f.patty[i, 1 - top]; o[:, 8] = f.patty[i, top]; o[:, 9] = f.pan; o[:, 10] = f.melt; o[:, 11] = up
        fr, l, _ = quat_axes(self.qpos[:, 3:7]); o[:, 12] = np.clip((c * fr[:, :2]).sum(1), -.6, .6) * 3; o[:, 13] = np.clip((c * l[:, :2]).sum(1), -.6, .6) * 3
        o[:, 15:18] = unturn(self.qpos[:, 3:7], C._turn(self.loose(2)[:, 3:], np.tile([0, 0, 1.], (self.n, 1))))      # which way the patty's top faces, seen from him
        o[:, 14] = np.where(k == 1, C._up(self.loose(1)[:, 3:]), C._up(self.loose(0)[:, 3:]))
        return o

    # ---- what pays
    def cook(self):
        self.was = self.fd.season.copy(); h = self.hole; self.moved = np.linalg.norm(h - self.hole0, axis=1) / DT; self.hole0 = h; self.fd.step(DT, self.pose(), knob=self.qpos[:, 21]); self.mix(); self.burning = np.where(self.fd.stove, self.burning + 1, 0)

    def mix(self):
        if self.simple: self.fd.season[:, :, 1] = self.fd.season[:, :, 0]          # both come out of the one shaker

    def work(self, act, prev, d0, d1, phi0, c):
        i, wait, f = np.arange(self.n), self.job == 5, self.fd; hold = self.held > 0
        r = -4.0 * np.clip((d0 - d1) / DT, -1.2, 1.2) - .15
        same = self.which(self.job) == self.key          # the patty can tip onto its other side while he salts it. that side is another job, it isn't progress on this one
        busy = self.open_now(); carrying = np.isin(self.job, (1, 2, 4)); turning = self.job == 3
        _, _, _, gap, _ = self.chase()
        dn = self.down(); kn = self.level == 8.7; self.turned |= kn & self.knob_there(); laid = dn | (self.job == 4) & self.on_patty() | self.turned          # the knob: once it was turned, coming close to it and sticking to it never pays again in this try. he could go back and forth for more
        # the cheese is where it belongs: from here on, being close to it or sticking to it pays nothing
        r += np.where(wait | hold | laid | (busy > .5) & (self.job == 3), 0, np.clip(self.closeness() - phi0, -15, 15))
        far = np.linalg.norm(self.carry(), axis=1)       # keeping hold of it pays near the patty, parking with it somewhere else doesn't
        r += np.where(wait, -.15, np.where(carrying & hold & (self.job != 4) & ~dn, .15 * np.exp(-(far / .06) ** 2), np.where((turning | (self.job == 4)) & hold | laid, 0, .15))) * self.sticky * (gap < .02)
        self.held = np.where((gap < .008) & (self.sticky > .4) & ~wait, self.held + 1, 0)
        first = (self.held >= 2) & ~self.stuck_once; self.stuck_once |= first; first &= ~self.touched[i, self.job] & self.low_grip(); self.stuck_once &= ~np.isin(self.job, (1, 2)) | self.low_grip(); self.touched[i, self.job] |= first; r += 6 * first
        near = np.linalg.norm(self.carry(), axis=1); grip = np.isin(self.job, (1, 2)) & ~dn & np.isin(self.level, (8.6, 8.8))
        if grip.any():          # carrying a shaker only pays in a grip it can pour from. it paid the same with the near, wrong end in his mouth, and then nothing comes out (agent C: low 79% good, high 35%). taking it again lower pays it right away, losing the good grip costs the same
            z = np.zeros(self.n); lg, ph0, hi = (x if len(x) == self.n else z for x in self.grip_); lg = np.where(self.t <= 1, 0, np.where(self.held > 0, self.low_grip(), lg)); ph = 250 * np.clip(.4 - near, 0, .4) * lg
            r += np.where(grip & (self.t > 1), ph - ph0, 0); hi = np.where(grip & (self.held > 0) & ~self.low_grip() & (near < .08) & (self.t > 1), hi + 1, np.where((lg > 0) | (self.t <= 1), 0, hi)); self.grip_ = lg, ph, hi
        r += np.where(grip, 0, 1) * np.where(carrying & ~dn, 250, np.where(turning, 100, 0)) * np.clip(self.carry0 - near, -.3, .3); self.carry0 = near      # no small cap: going back has to cost what going there paid
        r += np.where((self.job == 1) | (self.job == 2), 60, 40) * np.maximum(busy - self.best_open, 0) * ~wait * same; self.best_open = np.where(same, np.maximum(self.best_open, busy), self.best_open); self.furthest[i, self.key] = self.best_open
        # shaking over the patty pays right away. it can't be milked: the same shaking fills it up, and then the step is over
        p = self.loose(2)[:, :3]; hole = self.hole; ups = np.where(self.job == 2, C._up(self.loose(1)[:, 3:]), C._up(self.loose(0)[:, 3:]))
        over = np.isin(self.job, (1, 2)) & ~dn & hold & (np.linalg.norm((hole - p)[:, :2], axis=1) < .062) & (hole[:, 2] > p[:, 2])
        grew = np.maximum(f.season - self.was, 0).sum((1, 2)); shake = np.clip(self.moved / .3, 0, 1) * (self.t > 1)
        r += over * np.clip((.6 - ups) / .3, 0, 1) * .5 * shake + 40 * np.minimum(grew, .05) * over       # holding it there without shaking pays next to nothing
        r -= 30 * np.maximum(f.season - np.maximum(self.was, 1.15), 0).sum((1, 2))            # way too much salt
        cooks = f.stove & self.in_pan() & (np.abs(self.patty()[2]) > .8)          # waiting only pays while the patty is really cooking, so he can't make it last. calm, and the tongue in and not sticky, pays the most
        still = np.exp(-2 * (act[:, :LEGS] ** 2).mean(1))          # legs too: his tongue already behaves, but his legs keep stepping, and that costs him the stove. held still by a script he passes 88%, by himself 0
        r += np.where(wait, 1.5 * c * cooks * (.1 + .9 * still) * (1 - .4 * np.clip(self.qpos[:, 20] / TONGUE_OUT, 0, 1)) * (1 - .4 * self.sticky) - .3 * np.maximum(d1 - .6, 0), 0)                             # nothing to do but stay close and keep calm
        r -= .01 * ((act - prev)[:, LEGS:] ** 2).mean(1) + .3 * (d1 > .9) * self.qpos[:, 20]
        self.settle(); r += np.where((np.isin(self.job, (3, 4)) | dn & self.down()) & self.there, .3 * (self.lies > 0) - (.5 * self.sticky) * (gap < .01), 0)      # it's where it belongs: let go of it
        away = self.going(); r += np.where((self.job == 4) | kn | dn & self.dn0, np.clip(away - self.away0, -20, 20), 0); self.away0 = away; self.dn0 = dn          # letting go of it there pays, and so does pulling his tongue back. grabbing it again costs the same
        self.kept = np.where(kn & self.knob_there() & (gap > .008) & (np.abs(self.qvel[:, 20]) < .3), self.kept + 1, 0); old = self.job.copy(); job = self.plan(); hit = (job != old) & self.finished(old) & same
        # every job counts once a try, salt and pepper once a side. he flicked the stove off and on 45 times in one try and got paid every time
        i, k = np.arange(self.n), self.key; again = hit & self.counted[i, k]; self.counted[i, k] |= hit; hit &= ~again
        r += np.where((old == 3) | kn, 60, 30) * hit                                             # finishing has to be worth more than hanging around
        return hit, r

    def shaker(self): return np.where((self.job == 2)[:, None], self.loose(1), self.loose(0))
    def low_grip(self):
        """a shaker only pours if he holds it below the middle, then it hangs upside down by itself. true for everything that isn't a shaker"""
        s = self.shaker(); tip = self.chase()[2]; return ~np.isin(self.job, (1, 2)) | (unturn(s[:, 3:], tip - s[:, :3])[:, 2] < 0)
    def aim_at(self, f):
        """the low end of a shaker, the middle of everything else. it was always the middle, and 16 of 20 failed tries had it too high (agent C)"""
        s = self.shaker(); low = s[:, :3] - turn(s[:, 3:], np.tile([0, 0, .6 * ITEMS["salt"]["size"][1]], (self.n, 1)))
        return np.where((np.isin(self.job, (1, 2)) & (self.held == 0))[:, None], low, f[:, :3])

    def finished(self, job):
        """was that step really done? the planner also changes its mind when he knocks something over, that isn't a win"""
        i, f = np.arange(self.n), self.fd; top, _, up = self.patty(); s = f.season[i, top]; put = (self.level <= 8) | np.isin(self.level, (8.6, 8.8)) | (self.lies >= CALM); keeps = ~np.isin(self.level, (8.2, 8.6, 8.8)) | self.other_stays()
        return np.select([job == 0, job == 1, job == 2, job == 3, job == 4, job == 5],
                         [np.where(self.level == 8.7, self.kept >= self.STAY, f.stove), (s[:, 0] >= SEASONED) & put & keeps, (s[:, 1] >= SEASONED) & put & keeps, (up * self.side < -.8) & self.in_pan() & (self.lies >= CALM), self.on_patty() & (self.lies >= CALM), f.patty[i, 1 - top] >= COOKED]).astype(bool)

    def after(self, hit, r):
        """follow the plan, and end the try when it's done or can't be saved"""
        self.did |= hit & (self.level <= self.ONE) | self.good_ & (self.level == 8.3)
        self.out = np.where((self.level == 8.3) & (self.t > 1) & ~self.in_pan(), self.out + 1, 0)          # waiting is leaving the patty alone. picking it up to play with it isn't waiting, also when it goes on cooking after
        off = (self.level == 8.3) & ((self.plan() != 5) | (self.out > .3 / DT)) & ~self.did          # he only had to wait, and now there's something to do again: he hit the knob or moved the patty. in quizzes too
        off |= np.isin(self.level, (8.6, 8.8)) & np.isin(self.job, (1, 2)) & (self.fd.season[np.arange(self.n), self.patty()[0], np.clip(self.job - 1, 0, 1)] >= SEASONED) & ~hit & ~self.did          # enough on it, but the other shaker is gone: over, without the points for finishing. nothing is taken away
        off |= (self.level == 8.2) & np.isin(self.job, (1, 2)) & (self.lies >= CALM) & ~hit & ~self.did & ~self.other_stays()          # put down fine, but he pushed the other shaker out of reach: the same, over without the points for finishing. in 1 of 10 good salt put-downs the pepper was gone after
        change = np.flatnonzero((self.plan() != self.job) & ~hit)
        if len(change): idle = self.idle[change].copy(); self.new_target(change); self.idle[change] = idle      # changing the plan isn't progress: the clock goes on
        self.target[:] = self.thing_pos()[np.arange(self.n), self.item, :2]; self.look_there()
        self.carry0 = np.linalg.norm(self.carry(), axis=1); self.idle += 1
        p, ch = self.loose(2), self.loose(3)
        lost = (np.linalg.norm(p[:, :2] - PAN[:2], axis=1) > np.where(self.job == 3, .2, .3)) | (p[:, 2] < C.TOP - .1) | (ch[:, 2] < C.TOP - .1) | (self.loose(0)[:, 2] < C.TOP - .1) | (self.loose(1)[:, 2] < C.TOP - .1)
        if self.simple:          # the whole patty: only food on the floor or burnt ends it, anything else he can try again. without the shaker he can't season anymore
            food = (p[:, 2] < C.TOP - .1) | (ch[:, 2] < C.TOP - .1); shaker = self.loose(0)[:, 2] < C.TOP - .1
            lost = np.where(self.level > self.ONE, food | shaker & (self.fd.season[:, :, 0].max(1) < SEASONED), lost & ~(self.loose(1)[:, 2] < C.TOP - .1) | food | shaker | (np.linalg.norm(p[:, :2] - PAN[:2], axis=1) > np.where(self.job == 3, .2, .3)))
        ruined = (self.fd.patty > 1.4).any(1) | (self.fd.season > 1.4).any((1, 2))
        s = np.where(self.job == 2, self.fd.season[np.arange(self.n), self.patty()[0], 1], self.fd.season[np.arange(self.n), self.patty()[0], 0]); pour = np.isin(self.job, (1, 2)) & (self.held > 0) & (s <= self.salt0 + 1e-4)
        self.dry = np.where(pour, self.dry + 1, 0); self.salt0 = s; self.sat = ((self.dry > DRY / DT) | (len(self.grip_[2]) == self.n) & (np.resize(self.grip_[2], self.n) > 1.5 / DT)) & (self.practice > 0); self.dry[self.sat | (self.t <= 1)] = 0
        if self.practice and self.small == 8.2: self.in_the_pan()       # practice only: holding the shaker for 4 s and nothing comes out
        self.sat |= off          # over, and nothing more is coming. as 'time is up' it got topped up with what he expected next, and turning the stove on again looked great to him
        r -= DROP * (lost | ruined); r += 40 * self.good_
        return self.good_ | self.did | off | lost | ruined | ((self.idle > STALL / DT) & (self.practice > 0))
