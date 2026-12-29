"""Lesson 11, stack and plate. Three jobs, always in this order: the bottom half onto the plate, the patty with its cheese onto that, the top half turned over and on top.
He starts where the sauce ends: both halves cut side up, ketchup on the bottom one, mustard on the top one, the patty done in the pan with the cheese on it.
In what he sees and what pays, the thing he carries has the cheese's place and the spot it has to go to has the patty's place, like with the buns. Nothing is glued: the cheese only lies on the patty."""
import numpy as np
from . import cooking as C, objects
from .cooking import ITEMS, PAN
from .env import DT, TIP, unturn, turn
from .grill import GrillEnv, DROP, CALM, STALL

LIE = np.array([[-.48, .76], [1.06, .72]])     # the bottom half only for its own job. the top half waits on the right until the patty is done
PARTS = (2, 0, 3)                               # what goes on, as places in LOOSE: bottom, patty, top
HALF = np.array([ITEMS[k]["size"][-1] for k in ("bottom", "patty", "top")]); CHEESE = ITEMS["cheese"]["size"][-1]
CLOSE = .03                                     # how far off the bottom half a layer may lie. the whole burger's own rule (read_stack) allows 6 cm, and 8 cm for the bottom half on the plate
NAMES = {11.1: 1, 11.2: 0, 11.3: 2, 11.15: 3}   # small steps: only one of them. 11.15: the cheese slid off, back onto the patty with it


def plate_at(x, y=.78):
    """puts the plate somewhere else on the counter"""
    z = C.TOP + .008 + (.005 if .12 < x < .98 else 0); C.PLATE = (x, y, z)
    C.FIXED["plate"] = [((x, y, z - .004), (.09, .09, .004))] + C._ring(x, y, z + .003, .118, .007)


plate_at(-.01)                                  # just left of the stove, 36 cm from the pan. B measured the ketchup there: 81%


class StackEnv(GrillEnv):
    LOOSE = ["patty", "cheese", "bottom", "top"]
    ONE = 11.3
    sticks = False                              # melted cheese sticks to the patty, only when it really is melted
    lie = LIE                                   # tests can start the halves somewhere else

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        if self.small: self.T = int(20 / DT)

    def make_model(self, film):
        GrillEnv.make_model(self, film); self.w = np.zeros(self.n0, int); self.like_out = np.zeros(self.n0, bool)
        at = {"patty": ((PAN[0], PAN[1], PAN[2] + .015), (1, 0, 0, 0)), "cheese": ((PAN[0], PAN[1], PAN[2] + .037), (1, 0, 0, 0)),
              "bottom": ((*self.lie[0], C.TOP + HALF[0]), (1, 0, 0, 0)), "top": ((*self.lie[1], C.TOP + HALF[2]), (0, 1, 0, 0))}
        return objects.build(["stove", "plate"] + self.LOOSE, edge=film, places=at, **(dict(melts=True) if self.sticks else {}))

    # ---- where things are
    def real(self, k): return GrillEnv.loose(self, k)
    def part(self):
        p = np.select([(self.w == k)[:, None] for k in (0, 1, 3)], [self.real(2), self.real(0), self.real(1)], self.real(3))
        t = (self.w == 1) & (self.flat(0) < 0); a, b, c, d = p[t, 3:].T; p[t, 3:] = np.stack([-b, a, d, -c], 1); return p          # he flipped the patty, so it lies upside down. it's the same on both sides, so 'up' is the side that's up now
    def speed(self):
        v = lambda k: self.qvel[:, 21 + 6 * k:27 + 6 * k]; return np.select([(self.w == k)[:, None] for k in (0, 1, 3)], [v(2), v(0), v(1)], v(3))
    def goal_z(self):
        """(where the middle of this part has to go)"""
        b = self.real(2); g = b[:, :3].copy(); g[:, 2] += np.select([self.w == 1], [HALF[0] + HALF[1]], HALF[0] + 2 * HALF[1] + 2 * CHEESE + HALF[2])
        g[self.w == 0] = [C.PLATE[0], C.PLATE[1], C.PLATE[2] + HALF[0]]; t = self.w == 3; g[t] = self.real(0)[t, :3] + [0, 0, HALF[1] + CHEESE]; return g
    def loose(self, k):
        if k < 2: return self.real(k)
        if k == 3: return self.part()
        p = np.zeros((self.n, 7)); p[:, 3] = 1; p[:, :3] = self.goal_z(); p[:, 2] -= .021; return p
    def thing_pos(self):
        t = super().thing_pos(); t[:, 3], t[:, 4] = self.real(2), self.real(3); return t
    def pose(self): return {n: (self.real(k)[:, :3], self.real(k)[:, 3:]) for k, n in enumerate(self.LOOSE)}

    # ---- what lies right
    def flat(self, k): return C._up(self.real(k)[:, 3:])
    def cheese_on(self):
        c, p = self.real(1)[:, :3], self.real(0)[:, :3]; dz = np.abs(c[:, 2] - p[:, 2]); return (np.linalg.norm((c - p)[:, :2], axis=1) < .045) & (c[:, 2] > p[:, 2]) & (dz < .035)
    def on_(self, w):
        """layer w lies right on the one under it"""
        b = self.real(2)[:, :3]
        if w == 0: return (np.linalg.norm(b[:, :2] - np.array(C.PLATE[:2]), axis=1) < .08) & (np.abs(b[:, 2] - C.PLATE[2] - HALF[0]) < .008) & (self.flat(2) > .95)
        p = self.real(PARTS[w])[:, :3]; z = HALF[0] + HALF[1] if w == 1 else HALF[0] + 2 * HALF[1] + 2 * CHEESE + HALF[2]
        ok = (np.linalg.norm((p - b)[:, :2], axis=1) < CLOSE) & (np.abs(p[:, 2] - b[:, 2] - z) < .010) & self.on_(w - 1)
        return ok & (np.abs(self.flat(0)) > .95) & self.cheese_on() if w == 1 else ok & (self.flat(3) > .95)
    def on_patty(self): return np.select([self.w == 0, self.w == 1, self.w == 3], [self.on_(0), self.on_(1), self.cheese_on() & (np.abs(self.flat(1)) > .95)], self.on_(2))
    def in_pan(self): return self.on_patty()

    def melted(self): return (self.fd.melt >= .6).astype(float)
    def chase(self):
        """melted, the patty and its cheese are one thing: his tongue may hold it by the cheese"""
        f, mouth, tip, gap, far = super().chase()
        if not self.sticks: return f, mouth, tip, gap, far
        c = self.real(1); e = np.abs(unturn(c[:, 3:], tip - c[:, :3])) - np.array(ITEMS["cheese"]["size"]); g = np.linalg.norm(np.maximum(e, 0), axis=1) + np.minimum(e.max(1), 0) - TIP
        return f, mouth, tip, np.where((self.item == 1) & self.cheese_on(), np.minimum(gap, g), gap), far
    def aim_at(self, f):
        """the patty: its side, the part that looks at him. straight down there's only the cheese, and that came off in 93 of 100 tries"""
        m = self.tongue()[0]; way = m[:, :2] - f[:, :2]; way /= np.linalg.norm(way, axis=1, keepdims=True) + 1e-6; g = f[:, :3].copy(); g[:, :2] += way * ITEMS["patty"]["size"][0]
        return np.where(((self.w == 1) & (self.held == 0) & (not self.sticks))[:, None], g, f[:, :3])

    flat_ = False; slide = 0.
    def carry(self):
        """how far it is from its place. the top half also has to come in ABOVE the burger: too low counts as further away, from 30 cm on until it's over the middle. before, only sideways counted and he pushed the burger apart in 69 of 100 tries"""
        c = super().carry()
        if self.flat_: return c
        d = np.linalg.norm(c, axis=1); miss = np.maximum(self.goal_z()[:, 2] + .012 - self.part()[:, 2], 0) * np.clip((.30 - d) / .1, 0, 1) * np.clip((d - .015) / .02, 0, 1)
        o = np.clip(np.linalg.norm((self.real(1) - self.real(0))[:, :2], axis=1) - .01, 0, .06) * self.slide         # the cheese sliding off the middle of the patty counts as further away, sliding back gives the same back
        return np.c_[c, np.where(self.w == 2, miss, np.where(self.w == 1, np.sqrt((d + o) ** 2 - d ** 2), 0))]

    # ---- the planner
    def plan(self):
        done = self.on_patty() & (self.lies >= CALM); self.good_ = self.on_(2) & done & (self.w == 2); return np.where(done, 5, 4)
    def finished(self, job): return (job == 4) & self.on_patty() & (self.lies >= CALM)
    def which(self, job): return 4 + self.w          # every layer pays once a try
    def new_target(self, i):
        i = np.asarray(i)
        if not self.small: self.w[i] = np.where(~self.on_(0), 0, np.where(~self.on_(1), 1, 2))[i]
        self.lies[i] = 0; super().new_target(i); self.job[i] = self.busy_with[i] = 4; self.item[i] = np.array([3, 1, 4, 2])[self.w[i]]; self.target[i] = self.thing_pos()[i, self.item[i], :2]
        self.stuck_once[i] = self.chase()[3][i] < .012; self.key[i] = self.which(self.job)[i]; self.away0[i] = self.going()[i]; self.best_open[i] = np.maximum(self.open_now()[i], self.furthest[i, self.key[i]])

    def settle(self):
        v = self.speed(); self.there = self.on_patty() & (self.job == 4); free = (self.chase()[3] > .008) | (self.sticky < .3)
        self.lies = np.where(self.there & free & (np.linalg.norm(v[:, :3], axis=1) < .08) & (np.linalg.norm(v[:, 3:], axis=1) < 1.5), self.lies + 1, 0)

    # ---- what he sees
    def see_board(self):
        o = super().see_board(); on = self.job == 4; o[on, 10:13] = np.clip(unturn(self.qpos[:, 3:7], self.speed()[:, :3]), -1, 1)[on]; return o
    def see_more(self):
        self.flat_ = True; o = super().see_more(); self.flat_ = False; o[:, 6] = 0; o[:, 7] = np.where(self.like_out, .8, 0); o[:, 8] = 0; return o

    def after(self, hit, r):
        """follow the plan, and end the try when it's done or can't be saved: food on the floor"""
        self.did |= hit & (self.level <= self.ONE); change = np.flatnonzero((self.plan() != self.job) & ~hit & ~self.good_)
        if len(change): idle = self.idle[change].copy(); self.new_target(change); self.idle[change] = idle
        self.target[:] = self.thing_pos()[np.arange(self.n), self.item, :2]; self.carry0 = np.linalg.norm(self.carry(), axis=1); self.idle += 1; self.sat = np.zeros(self.n, bool)
        lost = np.any([self.real(k)[:, 2] < C.TOP - .1 for k in range(4)], 0)
        if self.practice: lost |= (self.w == 2) & (self.t > 2) & ~self.on_(1)          # practice only: he pushed the burger apart
        if self.practice:          # practice only: without the cheese it can't become a burger anymore. it may slide: in 69 of his 78 good tries it was too far off for a moment and came back, and ending those tries kept him at 50%
            c, p = self.real(1), self.real(0); gone = (c[:, 2] < p[:, 2]) | (np.linalg.norm((c - p)[:, :2], axis=1) > .10); self.gone = np.where((self.w == 1) & (self.t > 2) & gone, np.resize(getattr(self, "gone", 0), self.n) + 1, 0); lost |= self.gone > .4 / DT
        r -= DROP * lost; r += 40 * self.good_
        return self.good_ | self.did | lost | ((self.idle > STALL / DT) & (self.practice > 0))

    # ---- how a try starts
    KEEP = ("pan", "patty", "hot", "toast", "melt", "season", "lit", "sauced")
    def put_food(self, i):
        i = np.asarray(i); k = len(i); f = self.fd; r = self.rng; s = self.s; f.reset(i); f.pose = self.pose()
        for q in ("good_", "did", "counted", "furthest", "touched", "mid", "lies"): getattr(self, q)[i] = 0
        self.level[i] = float(self.small or 12); s[i, 1 + 21] = 0
        for q in ('off', 'turned', 'kept'): v = np.resize(getattr(self, q), self.n0).copy(); v[i] = 0; setattr(self, q, v)
        w = self.w[i] = NAMES.get(self.small, 0); a = lambda b: 1 + 22 + 7 * b
        def put(b, x, y, z, q=(1, 0, 0, 0)): s[i, a(b)] = x; s[i, a(b) + 1] = y; s[i, a(b) + 2] = z + .0005; s[i, a(b) + 3:a(b) + 7] = q
        j = lambda d: r.uniform(-d, d, k)
        px, py = PAN[0] + j(.045), PAN[1] + j(.045); put(0, px, py, PAN[2] + HALF[1], (0, 1, 0, 0)); put(1, px + j(.027), py + j(.027), PAN[2] + 2 * HALF[1] + CHEESE)          # like in the real tries: the patty is flipped, the cheese up to 4 cm off its middle
        put(2, self.lie[0][0] + j(.03), self.lie[0][1] + j(.02), C.TOP + HALF[0]); put(3, self.lie[1][0] + j(.012), self.lie[1][1] + j(.02), C.TOP + HALF[2], (0, 1, 0, 0))
        if w == 2: put(3, PAN[0] + j(.02), PAN[1] + j(.02), PAN[2] + HALF[2], (0, 1, 0, 0))          # it's last: turned over in the pan, with the mustard on it
        z = C.PLATE[2]
        if self.small and w > 0: bx, by = C.PLATE[0] + j(.03), C.PLATE[1] + j(.03); put(2, bx, by, z + HALF[0])
        if self.small and w > 1: mx, my = bx + j(.02), by + j(.02); put(0, mx, my, z + 2 * HALF[0] + HALF[1], (0, 1, 0, 0)); put(1, mx + j(.02), my + j(.02), z + 2 * HALF[0] + 2 * HALF[1] + CHEESE)
        f.patty[i] = 1; f.toast[i] = 1; f.melt[i] = 1; f.sauced[i] = True
        s[i, 1] = np.array([self.lie[0][0], PAN[0], PAN[0], PAN[0]])[w] + r.uniform(-.25, .25, k)
