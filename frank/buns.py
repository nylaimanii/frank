"""Lesson 9, toasting the buns, before the patty goes in. In as few jobs as possible: stove on, then for each half: into the pan cut side down, wait, out again.
Only IN (step 9.1) and OUT (step 9.2) are new, the stove and the waiting he already knows from the patty. Both halves start next to the stove, right of the pan, cut side down, like the patty and the cheese do in lesson 8.
In what he sees and what pays, the bun has the cheese's place and the spot it has to go to has the patty's place. Everything in the kitchen is where it really is."""
import os
import numpy as np
from . import cooking as C, objects
from .cooking import ITEMS, PAN
from .env import DT, unturn, turn
from .grill import GrillEnv, DROP, CALM, STALL

BUNS = ("bottom", "top")                      # in this order. the bottom one is closer
SPOTS = np.array([[.60, .72], [.735, .72]])    # where they lie, and where they go back to
HALF = np.array([ITEMS[b]["size"][1] for b in BUNS])
DOWN = np.array([[0., 1, 0, 0], [1., 0, 0, 0]])     # cut side down: the bottom half is turned over
PLATE = .006                                  # the stove is 5 mm higher than the counter
GO = .6                                       # toasted enough, take it out. it goes on toasting until he has it, 1 is perfect and over 1.4 is burnt
IN, OUT = 9.1, 9.2


class BunEnv(GrillEnv):
    LOOSE = ["salt", "pepper", "bottom", "top"]
    ONE = OUT                                  # on 9.1 and 9.2 he only has to finish the one thing he started on

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        if self.small in (IN, OUT): self.T = int(15 / DT)

    def make_model(self, film):
        GrillEnv.make_model(self, film); self.w = np.zeros(self.n0, int); self.way_ = np.zeros(self.n0, int)
        return objects.build(["stove"] + self.LOOSE, edge=film, gone=["pepper"], places={b: ((*SPOTS[k], C.TOP + PLATE + HALF[k]), tuple(DOWN[k])) for k, b in enumerate(BUNS)})

    # ---- where things are
    def real(self, k): return GrillEnv.loose(self, k)
    def bun(self): return np.where((self.w == 1)[:, None], self.real(3), self.real(2))
    def speed(self): return np.where((self.w == 1)[:, None], self.qvel[:, 39:45], self.qvel[:, 33:39])
    def loose(self, k):
        if k < 2: return self.real(k)
        if k == 3: return self.bun()
        p = np.zeros((self.n, 7)); p[:, 3] = 1; h = HALF[self.w]          # where this bun has to go
        p[:, :2] = np.where((self.way_ == 1)[:, None], SPOTS[self.w], PAN[:2]); p[:, 2] = np.where(self.way_ == 1, C.TOP + PLATE, PAN[2]) + h - .021; return p
    def thing_pos(self):
        t = super().thing_pos(); t[:, 3], t[:, 4] = self.real(2), self.real(3); return t
    def pose(self): return {n: (self.real(k)[:, :3], self.real(k)[:, 3:]) for k, n in enumerate(self.LOOSE) if n != "pepper"}
    def down_(self, k): return C._up(self.real(2 + k)[:, 3:]) * (-1, 1)[k]          # 1 = cut side down
    def pan_(self, k): return self.fd._in_pan(self.real(2 + k)[:, :3], HALF[k]) & (self.down_(k) > .8)          # the same rule the toasting uses
    def out_(self, k):
        """it lies flat on the counter, beside the pan and in reach. either way up, and not on top of something"""
        p = self.real(2 + k); return (np.linalg.norm(p[:, :2] - PAN[:2], axis=1) > .21) & (np.abs(p[:, 2] - C.TOP - .003 - HALF[k]) < .008) & (np.abs(self.down_(k)) > .95) & (p[:, 1] > .66) & (p[:, 1] < .86) & (np.abs(p[:, 0] - PAN[0]) < .55)
    def mine(self, f): return np.where(self.w == 1, f(1), f(0))
    def in_pan(self): return self.mine(self.pan_)
    def on_patty(self): return np.where(self.way_ == 1, self.mine(self.out_), self.mine(self.pan_))
    def toast(self): return self.fd.toast[np.arange(self.n), self.w]

    def through(self):
        """his tongue is inside a bun, more than 8 mm deep. can't happen in real life, so it doesn't count and ends the try"""
        _, mouth, tip, _, _ = self.chase(); bad = np.zeros(self.n, bool)
        for k in (0, 1):
            p = self.real(2 + k)
            for f in np.linspace(0, 1, 24):
                z = unturn(p[:, 3:7], mouth + (tip - mouth) * f - p[:, :3]); bad |= (np.hypot(z[:, 0], z[:, 1]) < ITEMS[BUNS[k]]["size"][0] - .008) & (np.abs(z[:, 2]) < HALF[k] - .008)
        return bad

    # ---- the planner
    def next(self):
        """(job, which bun, in or out) from what's in front of him, not from what he did before. so a job that failed just comes again"""
        t = self.fd.toast; pan, out = (np.stack([f(0), f(1)], 1) for f in (self.pan_, self.out_)); self.fin = (t >= .6) & (t <= 1.4) & out
        w = np.where(pan[:, 1] & ~pan[:, 0] | self.fin[:, 0], 1, 0); i = np.arange(self.n); go = t[i, w] >= GO
        return np.where(self.fin.all(1), 5, np.where(go, 4, np.where(~self.fd.stove, 0, np.where(pan[i, w], 5, 4)))), w, go.astype(int)

    def plan(self):
        job, w, way = self.next(); b = self.busy_with; self.good_ = self.fin.all(1) & (b != 4)
        job = np.where(b == 4, np.where(self.on_patty() & (self.lies >= CALM), 5, 4), job)          # one bun job at a time, until it lies there: let go of, and still for a moment
        return np.where((b == 0) & self.fd.stove & (self.qpos[:, 21] < 1.2) & (self.burning < 12), 0, job)

    def finished(self, job): return np.select([job == 0, job == 4, job == 5], [self.fd.stove, self.on_patty() & (self.lies >= CALM), self.toast() >= GO], False).astype(bool)
    def which(self, job): return np.select([job == 4, job == 5], [6 + 2 * self.w + self.way_, 4 + self.w], 0)          # in and out of each bun pay once a try

    def new_target(self, i):
        i = np.asarray(i); _, w, way = self.next(); self.w[i], self.way_[i] = w[i], way[i]
        super().new_target(i); b = np.isin(self.job[i], (4, 5)); k = i[b]; self.item[k] = 3 + self.w[k]; self.target[k] = self.thing_pos()[k, self.item[k], :2]
        self.stuck_once[k] = self.chase()[3][k] < .012; self.away0[k] = self.going()[k]; self.best_open[k] = np.maximum(self.open_now()[k], self.furthest[k, self.key[k]])

    def settle(self):
        v = self.speed(); self.there = self.on_patty() & (self.job == 4); free = (self.chase()[3] > .008) | (self.sticky < .3)
        self.lies = np.where(self.there & free & (np.linalg.norm(v[:, :3], axis=1) < .08) & (np.linalg.norm(v[:, 3:], axis=1) < 1.5), self.lies + 1, 0)

    def open_now(self): return np.where(self.job == 5, np.clip(self.toast() / GO, 0, 1), super().open_now())

    # ---- what he sees
    def see_board(self):
        o = super().see_board(); on = self.job == 4; o[on, 10:13] = np.clip(unturn(self.qpos[:, 3:7], self.speed()[:, :3]), -1, 1)[on]; return o
    def see_more(self):
        o = super().see_more(); o[:, 6] = 0; o[:, 7] = self.toast(); return o          # how toasted this bun is, where the patty's lower side was

    def after(self, hit, r):
        """follow the plan, and end the try when it's done or can't be saved: something on the floor, or burnt"""
        bad = self.through(); self.good_ &= ~bad; self.did |= hit & (self.level <= self.ONE) & ~bad
        change = np.flatnonzero((self.plan() != self.job) & ~hit)
        if len(change): idle = self.idle[change].copy(); self.new_target(change); self.idle[change] = idle
        self.target[:] = self.thing_pos()[np.arange(self.n), self.item, :2]; self.carry0 = np.linalg.norm(self.carry(), axis=1); self.idle += 1; self.sat = np.zeros(self.n, bool)
        lost = np.any([self.real(k)[:, 2] < C.TOP - .1 for k in (0, 2, 3)], 0); burnt = (self.fd.toast > 1.4).any(1)
        r -= DROP * (lost | burnt | bad); r += 40 * self.good_
        return self.good_ | self.did | lost | burnt | bad | ((self.idle > STALL / DT) & (self.practice > 0))

    # ---- how a try starts
    KEEP = ("pan", "stove", "toast", "lit")
    starts_ = None
    def put_food(self, i):
        i = np.asarray(i); k = len(i); f = self.fd; f.reset(i); self.good_[i] = False; self.did[i] = False; self.counted[i] = False; self.furthest[i] = 0; self.touched[i] = False; self.mid[i] = 0; self.level[i] = float(self.small or 10); f.pose = self.pose(); self.s[i, 1 + 21] = 0
        for q in ('off', 'turned', 'kept'): v = np.resize(getattr(self, q), self.n0).copy(); v[i] = 0; setattr(self, q, v)
        if self.small in (IN, OUT):
            if self.starts_ is None: BunEnv.starts_ = dict(np.load(os.path.join(os.path.dirname(__file__), "starts_buns.npz")))
            z = self.starts_; n = ("" if self.practice else "quiz_") + ("in" if self.small == IN else "out"); b = z[n + "_bun"]          # where his own job before it really ended. half of them each bun. quizzes: starts he never practises from
            j = np.array([self.rng.choice(np.flatnonzero(b == q)) for q in self.rng.integers(0, 2, k)]); self.s[i] = z[n][j]; self.mid[i] = 4
            for q in self.KEEP: getattr(f, q)[i] = z[n + "|" + q][j]
        f.stove[i] = self.qpos[i, 21] > .8; f.lit[i] |= f.stove[i]
