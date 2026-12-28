"""Lesson 10, the sauce. Ketchup on the bottom half (step 10.1), mustard on the top half (step 10.2).
He uses a bottle exactly like the shaker: pick it up low, tip it over the bun, shake, put it down again. So he starts from the brains that already do that.
In what he sees and what pays, the bottle has the shaker's place and the bun has the patty's place. Sauce counts only where it really lands, see Food._sauce."""
import numpy as np
from . import cooking as C, objects
from .cooking import ITEMS
from .env import DT, turn, unturn
from .grill import GrillEnv, DROP, CALM, STALL, SEASONED, REACH_Y

BOTTLES, BUNS = ("ketchup", "mustard"), ("bottom", "top")
R, H = ITEMS["ketchup"]["size"][:2]
STAND = np.array([[-.80, .72], [-.28, .72]])     # where the bottles stand, between the cutting board and the stove
LIE = np.array([[-.48, .76], [.04, .76]])         # each half lies 32 cm right of its bottle, cut side up. from the right side only 40% of his tries worked, from the left 89%
HALF = np.array([ITEMS[b]["size"][1] for b in BUNS]); UP = np.array([[1., 0, 0, 0], [0., 1, 0, 0]])     # cut side up: the top half is turned over
KETCHUP, MUSTARD = 10.1, 10.2


class SauceEnv(GrillEnv):
    LOOSE = [*BOTTLES, *BUNS]
    ONE = MUSTARD                                  # on 10.1 and 10.2 he only has to finish the one thing he started on

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        if self.small in (KETCHUP, MUSTARD): self.T = int(20 / DT)

    def make_model(self, film):
        GrillEnv.make_model(self, film); self.w = np.zeros(self.n0, int)
        at = {b: ((*STAND[k], C.TOP + H), (1, 0, 0, 0)) for k, b in enumerate(BOTTLES)} | {b: ((*LIE[k], C.TOP + HALF[k]), tuple(UP[k])) for k, b in enumerate(BUNS)}
        return objects.build(["stove", "closed_jar"] + self.LOOSE, edge=film, places=at)

    # ---- where things are
    def real(self, k): return GrillEnv.loose(self, k)
    def pick(self, a, b): return np.where((self.w == 1)[:, None], b, a)
    def loose(self, k):
        """0 his bottle, 1 the other one, 2 his bun, 3 the other one"""
        if k == 0: return self.pick(self.real(0), self.real(1))
        if k == 1: return self.pick(self.real(1), self.real(0))
        p = self.pick(self.real(2), self.real(3)) if k == 2 else self.pick(self.real(3), self.real(2))
        if k == 2: t = self.w == 1; a, b, c, d = p[t, 3:].T; p[t, 3:] = np.stack([-b, a, d, -c], 1)          # the top half lies upside down: turned half round, so 'up' is the cut side for both
        return p
    def speed(self): return self.pick(self.qvel[:, 21:27], self.qvel[:, 27:33])
    def pose(self): return {n: (self.real(k)[:, :3], self.real(k)[:, 3:]) for k, n in enumerate(self.LOOSE)}
    def tip(self, k): s = self.loose(k); return s[:, :3] + turn(s[:, 3:], np.tile([0, 0, H], (self.n, 1)))
    def aim_at(self, f):
        s = self.loose(0); low = s[:, :3] - turn(s[:, 3:], np.tile([0, 0, .6 * H], (self.n, 1))); return np.where(((self.job == 1) & (self.held == 0))[:, None], low, f[:, :3])

    # ---- the sauce, in the seasoning's place
    def mix(self): self.fd.season[:] = self.fd.sauce[np.arange(self.n), self.w][:, None, None]

    def put_away(self, k):
        """bottle k is down on the counter again and in reach, standing or on its side, and not against anything"""
        p = self.real(k); up = p[:, 2] - C.TOP
        return (p[:, 1] > .66) & (p[:, 1] < REACH_Y) & (up > 0) & (up < H + .012) & (np.abs(p[:, 0] - STAND[k, 0]) < .30) & (np.linalg.norm((p - self.real(1 - k))[:, :2], axis=1) > .07) & np.all([np.linalg.norm((p - self.real(2 + j))[:, :2], axis=1) > .10 for j in (0, 1)], 0)
    def standing(self, k): return C._up(self.real(k)[:, 3:]) > .9
    def spots(self): return np.c_[STAND[self.w], np.full(self.n, C.TOP + H)]
    def shaker_down(self):
        p = self.loose(0); go = self.spots() - p[:, :3]; up = p[:, 2] - C.TOP; gap = self.chase()[3]; there = np.where(self.w == 1, self.put_away(1), self.put_away(0))
        side = np.where(there, 1, np.clip(1 - np.linalg.norm(go[:, :2], axis=1) / .4, 0, 1)); low = side ** 2 * (1 - np.clip((up - H) / .2, 0, 1))
        return there, 40 * side + 15 * low + (there & (gap > .008)) * (10 + 80 * np.clip(gap, 0, .1))

    # ---- the planner
    def fin(self): s = self.fd.sauce; return np.stack([(s[:, k] >= SEASONED) & self.put_away(k) for k in (0, 1)], 1)
    def plan(self):
        """his bottle until there's enough sauce on and it's down again: let go of, and still for a moment. then the next one"""
        done = (self.fd.sauce[np.arange(self.n), self.w] >= SEASONED) & (self.lies >= CALM); f = self.fin(); self.good_ = f[:, 0] & f[:, 1] & done & (self.w == 1)
        return np.where(done, 5, 1)
    def finished(self, job): return (job == 1) & (self.fd.sauce[np.arange(self.n), self.w] >= SEASONED) & (self.lies >= CALM)
    def which(self, job): return job + 6 * self.w          # each half pays once a try

    def new_target(self, i):
        i = np.asarray(i)
        if not self.small: self.w[i] = np.where(self.fin()[i, 0], 1, 0)
        self.lies[i] = 0; self.mid[i] = 1; self.mix(); super().new_target(i)

    def settle(self):
        dn = self.down(); v = self.speed(); self.there = dn & self.shaker_down()[0]; free = (self.chase()[3] > .008) | (self.sticky < .3)
        self.lies = np.where(self.there & free & (np.linalg.norm(v[:, :3], axis=1) < .08) & (np.linalg.norm(v[:, 3:], axis=1) < 1.5), self.lies + 1, 0)

    # ---- what he sees
    def see_spot(self): o = super().see_spot(); o[:, 10:13] = np.clip(unturn(self.qpos[:, 3:7], self.speed()[:, :3]), -1, 1); return o

    def after(self, hit, r):
        """follow the plan, and end the try when it's done or can't be saved: a bottle or a bun on the floor"""
        self.did |= hit & (self.level <= self.ONE); change = np.flatnonzero((self.plan() != self.job) & ~hit & ~self.good_)
        if len(change): idle = self.idle[change].copy(); self.new_target(change); self.idle[change] = idle
        self.target[:] = self.thing_pos()[np.arange(self.n), self.item, :2]; self.look_there(); self.carry0 = np.linalg.norm(self.carry(), axis=1); self.idle += 1; self.sat = np.zeros(self.n, bool)
        lost = np.any([self.real(k)[:, 2] < C.TOP - .1 for k in range(4)], 0); r -= DROP * lost; r += 40 * self.good_
        return self.good_ | self.did | lost | ((self.idle > STALL / DT) & (self.practice > 0))

    # ---- how a try starts
    KEEP = ("sauced",)
    def put_food(self, i):
        i = np.asarray(i); k = len(i); f = self.fd; r = self.rng; f.reset(i); self.good_[i] = False; self.did[i] = False; self.counted[i] = False; self.furthest[i] = 0; self.touched[i] = False; self.mid[i] = 0; self.lies[i] = 0; self.level[i] = float(self.small or 11); self.s[i, 1 + 21] = 0
        for q in ('off', 'turned', 'kept'): v = np.resize(getattr(self, q), self.n0).copy(); v[i] = 0; setattr(self, q, v)
        self.w[i] = 1 if self.small == MUSTARD else 0; s = self.s
        for b in range(4):
            at = STAND[b] if b < 2 else LIE[b - 2]; q = UP[b - 2] if b > 1 else UP[0]; a = 1 + 22 + 7 * b
            s[i, a:a + 2] = at + r.uniform(-.015, .015, (k, 2)); s[i, a + 2] = C.TOP + (H if b < 2 else HALF[b - 2]) + .0005; s[i, a + 3:a + 7] = q
        if self.small == MUSTARD:          # the ketchup is done: it's on the bun, and the bottle lies on its side somewhere at its place, like he leaves it
            z = r.uniform(0, np.pi, k) / 2; t = np.sqrt(.5); a = 1 + 22; s[i, a] = STAND[0, 0] + r.uniform(-.05, .1, k); s[i, a + 1] = r.uniform(.70, .76, k); s[i, a + 2] = C.TOP + R + .0005; s[i, a + 3:a + 7] = np.stack([t * np.cos(z), t * np.cos(z), t * np.sin(z), t * np.sin(z)], 1); f.sauced[i, 0] = True
        s[i, 1] = STAND[self.w[i], 0] + r.uniform(-.2, .45, k); f.pose = self.pose()
