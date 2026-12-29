"""Lesson 12, the whole burger in one take. One real kitchen with everything loose in it, and he sees every job the way he learned it.

Everything on the burger goes through the pan and then the same 36 cm to the plate: the bottom half first, ketchup on it there, then the patty with its cheese, then the top half.
Each job has a view: one of the rooms he learned in, with the four things that job is about in its four places. A view never runs its own physics, only the one kitchen does (see Roll).

    e.part     which part of the burger, a number, see PARTS
    e.who()    the name of the brain whose moment it is, for every frog. the planner knows what's next, the brains only get their 121 senses"""
import os
import numpy as np
from . import cooking as C, objects, buns as B, sauce as Q, stack as K
from .cooking import ITEMS, PAN
from .env import DT, ACT, OBS
from .grill import GrillEnv, CALM, SEASONED

PLATE = (-.01, .78)                               # just left of the stove, 36 cm from the pan
THINGS = ["salt", "ketchup", "mustard", "bottom", "patty", "cheese", "top"]
SLICES = ["lettuce_1", "tomato_2", "pickle_2"]          # lesson 13: one real slice of each, the middle ones he cuts in lesson 7. they come last, so everything before them keeps its place in the state
for _n in SLICES: _k, _i = C.PIECES[_n]; ITEMS[_n] = C._i("cylinder", C.CUTS[_k][_i][:2], C.CUTS[_k][_i][2], (0., 0, 1))
HALF = {n: ITEMS[n]["size"][-1] - (.0007 if n in SLICES else 0) for n in THINGS + SLICES}          # a slice is a hair thinner, see items_xml
START = dict(salt=(-.20, .72), ketchup=(-.34, .72), mustard=(-.46, .72), bottom=(.60, .72), patty=(.735, .72), cheese=(.87, .72), top=(1.06, .72), tomato_2=(-.275, .82), pickle_2=(-.355, .83), lettuce_1=(-.45, .84))       # right of the pan: what he needs first lies closest, or it's in his way
FULL_START = dict(ketchup=(-.36, .70), mustard=(-.47, .70))          # lesson 13: the slices lie in a second row behind the bottles, 27 to 44 cm from the plate. in front of or between the bottles the ketchup swung through them in 81 of 150 tries, behind them something gets pushed in 20 of 120. the used bottles in front may fall over
SALT_BACK = .14                                  # he takes the shaker from the left, where it isn't in the way of the buns, and puts it down right beside the pan. taking it 55 cm back worked in 15%, this in 45%, and the patty burnt meanwhile
DOWN, UP = (0., 1, 0, 0), (1., 0, 0, 0)          # turned over, or not
HOW = dict(bottom=DOWN)                           # both halves start cut side down
PARTS = ["stove", "bottom in", "wait bottom", "turn bottom", "bottom out", "ketchup", "patty in", "patty", "patty out", "top in", "wait top", "top out", "over", "mustard", "lettuce", "tomato", "pickle"]          # mustard: after the patty, before the top half. it came last, so the other numbers stay the same
STOP = "over"                                # as far as this room goes for now
HOLD = {"bottom in", "turn bottom", "bottom out", "ketchup", "patty in", "patty out", "mustard", "top in", "top out", "lettuce", "tomato", "pickle"}      # he finishes these before the plan is looked at again
SMALL = {round(12 + (k + 1) / 100, 2): p for k, p in enumerate(PARTS)}          # one part only, from where the part before it really ended: 12.01 stove, 12.02 bottom in, ... 12.05 bottom out, 12.06 ketchup, 12.07 patty in
SMALL.update({round(k + 1, 2): p for k, p in SMALL.items()})          # lesson 13, everything on it: the same parts in the bigger kitchen. 13.15 lettuce, 13.16 tomato, 13.17 pickle, 13.10 and 13.12 the top half
SALT = 12.5; SMALL[SALT] = SMALL[13.5] = "patty"             # only the seasoning: get the shaker, enough on it, put it down
AGAIN = 20 / DT                                   # after this long on one of them the plan is looked at again


def plate_at(x, y):
    z = C.TOP + .008; C.PLATE = (x, y, z); C.FIXED["plate"] = [((x, y, z - .004), (.09, .09, .004))] + C._ring(x, y, z + .003, .118, .007)


def on_stove(x): return .006 if .10 < x < .99 else .0005


class Roll:
    """stands in for the physics of a view: moves the one real kitchen, and only for the frogs that are on this job"""
    def __init__(self, room, view): self.room, self.view = room, view
    def rollout(self, m, ds, s, ctrl):
        r, v = self.room, self.view; i = np.flatnonzero(r.on == v.name); out = np.repeat(s[:, None], ctrl.shape[1], 1)
        if len(i):
            st, _ = r.ro.rollout(r.m, r.ds, r.s[i], ctrl[i]); r.frames[i] = st; r.s[i] = st[:, -1]
            out[i] = v.see(st.reshape(-1, st.shape[-1])).reshape(len(i), ctrl.shape[1], -1)
        return out, None


class View:
    """goes in front of a room he learned in"""
    SLOTS = ()                                    # which real things are in its four places. None: that one isn't there
    def see(self, s):
        """the real kitchen, as this room knows it"""
        NQ, THINGS = self.room.nq, self.room.all
        o = np.zeros((len(s), 1 + 50 + 45 + 1)); o[:, :23] = s[:, :23]; o[:, 51:72] = s[:, 1 + NQ:1 + NQ + 21]; o[:, -1] = s[:, -1]
        for k, n in enumerate(self.SLOTS):
            if n is None: o[:, 23 + 7 * k:30 + 7 * k] = GrillEnv.GONE; continue
            j = THINGS.index(n); o[:, 23 + 7 * k:30 + 7 * k] = s[:, 23 + 7 * j:30 + 7 * j]; o[:, 72 + 6 * k:78 + 6 * k] = s[:, 1 + NQ + 21 + 6 * j:1 + NQ + 27 + 6 * j]
        return o
    def pose(self): return self.room.pose()      # the food rules always look at the whole kitchen
    def put_food(self, i):
        """he goes on from where he is. only the bookkeeping of this job starts new"""
        i = np.asarray(i); f, now = self.fd, self.room.fd
        for q in ("good_", "did", "counted", "touched"): getattr(self, q)[i] = False
        self.furthest[i] = 0; self.lies[i] = 0; self.dry[i] = 0; self.level[i] = self.LEVEL; self.mid[i] = self.MID
        for q in ("off", "turned", "kept"): v = np.resize(getattr(self, q), self.n0).copy(); v[i] = 0; setattr(self, q, v)
        self.s[i] = self.see(self.room.s[i]); self.burning = np.resize(self.burning, self.n0).copy(); self.burning[i] = self.room.lit_for[i]
        f._last = f._bottle = None; self.enter(i)
    def enter(self, i): pass
    MID, LEVEL = 0, 11.


NQ, NV = 22 + 7 * len(THINGS), 21 + 6 * len(THINGS)


class Move(View, B.BunEnv):
    """one thing from here to there, with the brains that move the buns. also the stove and the waiting"""
    X, WAY, JOB = "bottom", 0, 4
    def __init__(self, n, x, way, job, **k): self.X, self.WAY, self.JOB = x, way, job; self.SLOTS = ("salt", None, x, "cheese"); self.LOOSE = ["salt", "pepper", x, "top"]; self.MID = 4 if job == 4 else 0; self.LEVEL = 9.2; self.h = HALF[x]; super().__init__(n, 9, 60, **k)
    def make_model(self, film): GrillEnv.make_model(self, film); self.w = np.zeros(self.n0, int); self.way_ = np.full(self.n0, self.WAY); return self.room.m4
    def loose(self, k):
        if k < 2: return self.real(k)
        if k == 3: return self.real(2)
        p = np.zeros((self.n, 7)); p[:, 3] = 1; p[:, :2] = PLATE if self.WAY else PAN[:2]; p[:, 2] = (C.PLATE[2] if self.WAY else PAN[2]) + self.h - .021; return p
    def thing_pos(self): t = GrillEnv.thing_pos(self); t[:, 3] = self.real(2); return t
    def bun(self): return self.real(2)
    def speed(self): return self.qvel[:, 33:39]
    def toast(self): return self.fd.toast[:, dict(bottom=0, top=1).get(self.X, 0)] * (self.X != "patty")
    def on_patty(self): return self.room.there(self.X) if self.WAY else self.room.panned(self.X)
    def in_pan(self): return self.room.panned(self.X)
    def next(self): z = np.zeros(self.n, int); return z + self.JOB, z, z + self.WAY
    def plan(self): self.good_[:] = False; return np.full(self.n, self.JOB)
    def finished(self, job): return np.zeros(self.n, bool)
    def after(self, hit, r): self.target[:] = self.thing_pos()[np.arange(self.n), self.item, :2]; self.carry0 = np.linalg.norm(self.carry(), axis=1); self.idle += 1; self.sat = np.zeros(self.n, bool); return np.zeros(self.n, bool)
    def done(self):
        if self.JOB == 0: return self.fd.stove.copy()
        return self.in_pan() & (self.toast() >= .6) if self.JOB == 5 else self.on_patty() & (self.lies >= CALM)


class Turn(View, GrillEnv):
    """a half lies in the pan, toasted, and he turns it over like the patty. it's the same both ways up, so he sees it like a patty that isn't flipped yet"""
    MID = 3
    def __init__(self, n, x, **k): self.X = x; self.SLOTS = ("salt", None, x, "cheese"); self.LOOSE = ["salt", "pepper", x, "cheese"]; super().__init__(n, 8, 60, **k)
    def make_model(self, film): GrillEnv.make_model(self, film); return self.room.m4
    def loose(self, k):
        p = GrillEnv.loose(self, k)
        if k == 2 and self.X == "bottom": p = p.copy(); a, b, c, d = p[:, 3:].copy().T; p[:, 3:] = np.stack([-b, a, d, -c], 1)
        return p
    def in_pan(self): return self.fd._in_pan(GrillEnv.loose(self, 2)[:, :3], HALF[self.X])
    def plan(self): self.good_[:] = False; return np.full(self.n, 3)
    def after(self, hit, r): return Move.after(self, hit, r)
    def done(self): return self.in_pan() & (self.patty()[2] < -.8) & (self.lies >= CALM)


class OwnSeason:
    """the sauce room keeps the sauce in the seasoning's place. that's only for what he sees there: the real seasoning of the kitchen, his and everybody else's, stays untouched"""
    def __init__(self, fd): self.__dict__.update(fd=fd, season=np.zeros_like(fd.season))
    def __getattr__(self, k): return getattr(self.fd, k)
    def __setattr__(self, k, v): self.__dict__.update(season=v) if k == "season" else setattr(self.fd, k, v)


class Sauce(View, Q.SauceEnv):
    """the ketchup on the bottom half on the plate. or, W = 1, the mustard on the cheese of the finished pile: he sees the pile's top like the bun he learned the mustard on"""
    SLOTS, MID, LEVEL = ("ketchup", "mustard", "bottom", "cheese"), 1, 11.
    def __init__(self, n, which, *a, **k): self.W = which; super().__init__(n, *a, **k)
    def make_model(self, film): GrillEnv.make_model(self, film); self.w = np.full(self.n0, self.W); return self.room.m4
    def enter(self, i): self.w[i] = self.W; self.mix()
    def loose(self, k):
        p = super().loose(k)
        if k == 2 and self.W: p = self.real(3).copy(); t = C._up(p[:, 3:]) < 0; a, b, c, d = p[t, 3:].T; p[t, 3:] = np.stack([-b, a, d, -c], 1); p[:, 2] += HALF["cheese"] - HALF["top"]          # the cheese is the same on both sides, and its top is where the bun's top was
        return p
    def spots(self): return np.tile([*self.room.START[Q.BOTTLES[self.W]], C.TOP + Q.H], (self.n, 1))
    flat_ = False
    def see_more(self): self.flat_ = True; o = super().see_more(); self.flat_ = False; return o
    def carry(self):
        """only for what pays, not for what he sees: near the pile the lowest point of the mustard bottle has to be 1.5 cm above the cheese, lower counts as further away. upright its bottom hangs 6 cm below its middle and caught the cheese in 50 of 90 failed tries (agent C)"""
        c = super().carry()
        if self.flat_ or not self.W: return c
        b = self.loose(0); u = np.clip(C._up(b[:, 3:]), -1, 1); low = b[:, 2] - Q.H * np.abs(u) - Q.R * np.sqrt(1 - u ** 2)
        return np.c_[c, np.maximum(self.real(3)[:, 2] + HALF["cheese"] + .015 - low, 0) * np.clip((.30 - np.linalg.norm(c, axis=1)) / .1, 0, 1) * (self.held > 0)]
    def put_away(self, k):
        p = self.real(k); up = p[:, 2] - C.TOP
        return (p[:, 1] > .66) & (p[:, 1] < Q.REACH_Y) & (up > 0) & (up < Q.H + .012) & (np.linalg.norm(p[:, :2] - PLATE, axis=1) > .14) & (np.abs(p[:, 0] - self.room.START[Q.BOTTLES[k]][0]) < .30) & (np.linalg.norm((p - self.real(1 - k))[:, :2], axis=1) > .07)
    def new_target(self, i): self.small, keep = 10.1, self.small; super().new_target(i); self.small = keep
    def after(self, hit, r): end = Move.after(self, hit, r); self.look_there(); return end          # enough on it: he looks at where the bottle goes
    def done(self): return (self.fd.sauce[:, self.W] >= SEASONED) & (self.lies >= CALM) & (self.room.piled() if self.W else self.room.there("bottom"))          # and what it's for is still in one piece. without that, mustard on a cheese he had knocked off counted in 39 of 110 (agent C found it)


class Patty(View, GrillEnv):
    """the whole patty lesson, exactly as he passed it. only the shaker has another place"""
    SLOTS = ("salt", None, "patty", "cheese")
    def make_model(self, film): GrillEnv.make_model(self, film); return self.room.m4
    def shaker_down(self):
        """down on the counter again, in reach, beside the pan and not on the plate"""
        p = self.shaker(); go = self.spots()[np.arange(self.n)] - p[:, :3]; up = p[:, 2] - C.TOP; gap = self.chase()[3]
        there = (np.linalg.norm(p[:, :2] - PAN[:2], axis=1) > .175) & (np.linalg.norm(p[:, :2] - PLATE, axis=1) > .14) & (p[:, 1] > .66) & (p[:, 1] < Q.REACH_Y) & (up > 0) & (up < .05) & (np.abs(p[:, 0] - PAN[0]) < .7)
        side = np.where(there, 1, np.clip(1 - np.linalg.norm(go[:, :2], axis=1) / .4, 0, 1)); low = side ** 2 * (1 - np.clip((up - .04) / .2, 0, 1))
        return there, 40 * side + 15 * low + (there & (gap > .008)) * (10 + 80 * np.clip(gap, 0, .1))
    def spots(self): return np.tile([SALT_BACK, .74, C.TOP + .044], (self.n, 1))
    def done(self): return self.good_.copy()


class Pile(View, K.StackEnv):
    """the patty with its cheese onto the bottom half, or the top half onto all of it. agent C's room and rules. nothing is glued, the cheese only lies on it"""
    SLOTS, MID, LEVEL = ("patty", "cheese", "bottom", "top"), 4, 11.1
    def __init__(self, n, which, **k): self.W = which; super().__init__(n, 11, 20, small={1: 11.1, 2: 11.3}[which], **k)
    def make_model(self, film): GrillEnv.make_model(self, film); self.w = np.full(self.n0, self.W); self.like_out = np.ones(self.n0, bool); return self.room.m4
    def after(self, hit, r): return Move.after(self, hit, r)
    def done(self): return self.on_(self.W) & (self.lies >= CALM)


class Layer(Pile):
    """lesson 13: a slice onto the pile, or the top half onto the taller pile. he sees it as the top half's job, the same places, the same rule that it comes in from above"""
    def __init__(self, n, x, **k): self.X = x; self.LOOSE = self.SLOTS = ["patty", "cheese", "bottom", x]; super().__init__(n, 2, **k)
    def flat(self, k): u = super().flat(k); return np.abs(u) if k == 3 and self.X in SLICES else u          # a slice is the same on both sides
    def part(self):
        p = self.real(3)
        if self.X in SLICES: p = p.copy(); t = C._up(p[:, 3:]) < 0; a, b, c, d = p[t, 3:].T; p[t, 3:] = np.stack([-b, a, d, -c], 1)
        return p
    def goal_z(self): return self.room.spot(self.X)
    def carry(self):
        """come in from above, and the lowest edge counts, not the middle (agent C found it, top half 54 to 71%). held at an angle the edge hangs centimeters lower and pushes the pickle off the taller pile, 90 of 100 tries"""
        keep = self.flat_; self.flat_ = True; c = super().carry(); self.flat_ = keep
        if keep: return c
        R = C.CUTS[C.PIECES[self.X][0]][C.PIECES[self.X][1]][0] if self.X in SLICES else .064; u = np.clip(self.flat(3), -1, 1); d = np.linalg.norm(c, axis=1)
        hang = HALF[self.X] * (np.abs(u) - 1) + R * np.sqrt(1 - u ** 2)
        return np.c_[c, np.maximum(self.goal_z()[:, 2] + .015 - self.part()[:, 2] + hang, 0) * np.clip((.30 - d) / .1, 0, 1) * np.clip((d - .015) / .02, 0, 1)]
    def on_(self, w): return self.room.laid(self.X) if w == 2 else self.room.piled()
    def done(self): return self.room.laid(self.X) & self.room.piled() & (self.lies >= CALM)


class BurgerEnv:
    """steps like every other room: obs(), step(), reset(), good(). fd is the food of the kitchen"""
    def __init__(self, n=1, lesson=12, seconds=240, seed=0, threads=None, film=False, practice=0., small=None, pickle=None, **k):
        from mujoco import rollout; import mujoco
        plate_at(*PLATE); self.n, self.lesson, self.film, self.small, self.practice = n, lesson, film, small, practice; self.only = SMALL[round(small, 2)] if small else None; self.full = lesson == 13; START = self.START = {**globals()["START"], **FULL_START} if self.full else globals()["START"]; THINGS = self.all = globals()["THINGS"] + SLICES * self.full; self.pickle = self.PICKLE if pickle is None else pickle; self.slices = SLICES if self.pickle else SLICES[:2]
        self.T = int((seconds if not self.only else 90 if self.only == "patty" and small not in (SALT, 13.5) else 30) / DT)          # one part alone has its own time
        self.rng = np.random.default_rng(seed)
        self.m = objects.build(["stove", "plate"] + THINGS, edge=film, places={t: ((*START[t], C.TOP + HALF[t] + on_stove(START[t][0])), HOW.get(t, UP)) for t in THINGS}, gone=[] if self.pickle or not self.full else ["pickle_2"])
        self.m4 = objects.build(["stove", "salt", "pepper", "patty", "cheese"], gone=["pepper"]); self.nq, self.nv = self.m.nq, self.m.nv; assert (self.nq, self.nv) == (22 + 7 * len(THINGS), 21 + 6 * len(THINGS))
        nt = threads or 1; self.ds = [mujoco.MjData(self.m) for _ in range(nt)]; self.ro = rollout.Rollout(nthread=nt); ns = mujoco.mj_stateSize(self.m, mujoco.mjtState.mjSTATE_FULLPHYSICS)
        self.s = np.zeros((n, ns)); self.frames = np.zeros((n, 8, ns)); self.fd = C.Food(n); self.fd.sauce_on = ["bottom", "cheese"]; self.on = np.full(n, "", object); self.t = np.zeros(n, int); self.since = np.zeros(n, int); self.lit_for = np.zeros(n, int); self.tries = np.zeros(n, int); self.why = np.full(n, "", object); self.a = np.zeros((n, ACT))
        def view(cls, name, *a, **k): v = cls.__new__(cls); v.room, v.name = self, name; v.__init__(n, *a, seed=seed, threads=1, **k); v.ro = Roll(self, v); v.fd = OwnSeason(self.fd) if cls is Sauce else self.fd; return v
        make = {"stove": (Move, "bottom", 0, 0), "bottom in": (Move, "bottom", 0, 4), "wait bottom": (Move, "bottom", 0, 5), "turn bottom": (Turn, "bottom"), "bottom out": (Move, "bottom", 1, 4),
                "ketchup": (Sauce, 0, 10, 60), "mustard": (Sauce, 1, 10, 60), "patty in": (Move, "patty", 0, 4), "patty": (Patty, 8, 60), "patty out": (Pile, 1), "top in": (Move, "top", 0, 4), "wait top": (Move, "top", 0, 5), "top out": (Pile, 2)}
        if self.full: make.update({"lettuce": (Layer, "lettuce_1"), "tomato": (Layer, "tomato_2"), "pickle": (Layer, "pickle_2"), "top out": (Layer, "top")}); [make.pop("pickle") for _ in range(not self.pickle)]
        self.views = {p: view(c, p, *a) for p, (c, *a) in make.items() if self.only in (None, p)}
        self.food, self.hinges, self.things, self.long, self.cutting = list(THINGS), ["knob"], ["knob"] + THINGS, True, None; self.target = np.zeros((n, 2)); self.item = np.zeros(n, int); self.bonus = np.full(n, 25.); self.got = np.zeros(n, int); self.calm = np.ones(n); self.held = np.zeros(n); self.win = np.zeros(n, bool); self.right = np.zeros(n, int); self.level = np.full(n, float(small or 13))
        self.reset(np.arange(n))

    # ---- where things are
    @property
    def qpos(self): return self.s[:, 1:1 + self.nq]
    @property
    def qvel(self): return self.s[:, 1 + self.nq:1 + self.nq + self.nv]
    @property
    def part(self): return np.array([PARTS.index(p) for p in self.on])
    def real(self, n): a = 22 + 7 * self.all.index(n); return self.qpos[:, a:a + 7]
    def pose(self): return {n: (self.real(n)[:, :3], self.real(n)[:, 3:]) for n in self.all}
    def up(self, n): return C._up(self.real(n)[:, 3:])
    def cut_down(self, n): return self.up(n) * (-1 if n == "bottom" else 1)
    def panned(self, n):
        a = self.fd._in_pan(self.real(n)[:, :3], HALF[n]); return a & ((np.abs(self.up(n)) > .9) if n == "patty" else self.cut_down(n) > .8)
    def there(self, n):
        """it lies flat on the plate"""
        p = self.real(n); return (np.linalg.norm(p[:, :2] - PLATE, axis=1) < .05) & (np.abs(p[:, 2] - C.PLATE[2] - HALF[n]) < .008) & (np.abs(self.up(n)) > .95)

    # ---- lesson 13, what lies on the cheese
    import os; PICKLE = os.environ.get("FRANK_PICKLE") != "0"                                # False: the burger with lettuce and tomato only, "no pickle". the pickle isn't in the kitchen then, only its numbers stay in the state. set it for all rooms with BurgerEnv.PICKLE = False, or for one with pickle=False
    BACK, FRONT = .030, .042                      # the tomato a bit to the back, the pickle beside it, toward him. they're almost equally thick, so the top half lies on both. on top of the tomato the pickle made it tip over: 45% held when everything was put down up to 1 cm off, beside it 97%
    def spot(self, x):
        """where the middle of this one has to go on the pile"""
        b = self.real("bottom"); g = b[:, :3].copy(); g[:, 2] += HALF["bottom"] + 2 * HALF["patty"] + 2 * HALF["cheese"] + HALF[x]
        if x != "lettuce_1": g[:, 2] += 2 * HALF["lettuce_1"]
        if x == "tomato_2": g[:, 1] += self.BACK * self.pickle          # without the pickle it goes in the middle, or the top half would only lie on the back
        if x == "pickle_2": g[:, 1] -= self.FRONT
        if x == "top": g[:, 2] += 2 * HALF["tomato_2"]
        return g
    NEXT_TO = dict(lettuce_1=K.CLOSE, tomato_2=K.CLOSE, pickle_2=.03, top=K.CLOSE)
    def laid(self, x):
        """it lies flat in its place on the pile, and so does everything under it"""
        p, g = self.real(x), self.spot(x); ok = (np.linalg.norm((p[:, :3] - g)[:, :2], axis=1) < self.NEXT_TO[x]) & (np.abs(p[:, 2] - g[:, 2]) < (.007 if x in ("tomato_2", "pickle_2") else .010)) & ((np.abs(self.up(x)) if x in SLICES else self.up(x)) > .95)
        if x == "pickle_2": ok &= np.linalg.norm((p - self.real("bottom"))[:, :2], axis=1) < .06          # further out it doesn't count as in the burger, see read_stack
        k = [*self.slices, "top"].index(x); return ok & self.laid(self.slices[k - 1]) if k else ok

    # ---- the planner. only from what's in front of him
    def next(self):
        f = self.fd; pan = self.fd._in_pan(self.real("bottom")[:, :3], HALF["bottom"]); down = self.cut_down("bottom"); t = f.toast[:, 0]; on = f.stove
        p = self.real("patty"); inn = self.panned("patty"); c = self.real("cheese"); cheesed = (np.linalg.norm((c - p)[:, :2], axis=1) < .045) & (np.abs(c[:, 2] - p[:, 2] - .021) < .015)
        ready = (f.patty >= .6).all(1) & (f.season[:, :, 0].max(1) >= .6) & (f.melt >= .6) & inn & cheesed; placed = self.there("bottom") & (down < 0) & (t >= .6); k = self.real("ketchup")[:, 2] - C.TOP; sauced = (f.sauce[:, 0] >= SEASONED) & (k < Q.H + .012)
        cook = placed & sauced; piled = self.piled(); no = np.zeros(self.n, bool); l_, t_, p_ = (piled & ~self.laid(x) if self.full and x in self.slices else no for x in SLICES)          # lesson 13: the slices come after the mustard, before the top half
        t2 = f.toast[:, 1]; top = self.panned("top"); busy = inn | (self.on == "patty")
        dip = placed & ~sauced & ((not self.SALT_FIRST) | (f.season[:, :, 0].max(1) >= SEASONED) & busy)          # the ketchup comes while the first side cooks. before, he knocked the shaker over with the bottle in 197 of 223 tries and then seasoned the patty in 55% instead of 75%
        return np.select([self.burger(), piled & (f.sauce[:, 1] < SEASONED), l_, t_, p_, piled & top & (t2 >= .6), piled & ~on, piled & top, piled, cook & ready, dip, placed & busy, placed, (t >= .6) & (down < -.8), pan & (t >= .6), ~on, pan & (down > .8)],
                         [STOP, "mustard", "lettuce", "tomato", "pickle", "top out", "stove", "wait top", "top in", "patty out", "ketchup", "patty", "patty in", "bottom out", "turn bottom", "stove", "wait bottom"], "bottom in").astype(object)

    def burger(self):
        """the whole thing: mustard on the cheese and the top half flat on it, dome up, both halves toasted"""
        if self.full: return self.piled() & (self.fd.sauce[:, 1] >= SEASONED) & self.laid("top") & (self.fd.toast >= .6).all(1) & (np.linalg.norm((self.real("cheese") - self.real("bottom"))[:, :2], axis=1) < .06)
        b, t = self.real("bottom"), self.real("top"); h = HALF["bottom"] + 2 * HALF["patty"] + 2 * HALF["cheese"] + HALF["top"]
        return self.piled() & (self.fd.sauce[:, 1] >= SEASONED) & (np.linalg.norm((t - b)[:, :2], axis=1) < K.CLOSE) & (np.abs(t[:, 2] - b[:, 2] - h) < .010) & (self.up("top") > .95) & (self.fd.toast >= .6).all(1) & (np.linalg.norm((self.real("cheese") - b)[:, :2], axis=1) < .06)          # the cheese inside too, like read_stack in cooking.py says

    def piled(self):
        """bottom half on the plate, the patty on it and the cheese on that. the same rule as in the stacking lesson"""
        b, p, c = (self.real(n) for n in ("bottom", "patty", "cheese")); d = lambda u, v: np.linalg.norm((u - v)[:, :2], axis=1); h = HALF["bottom"] + HALF["patty"]
        return (d(b[:, :3], np.array([*PLATE, 0.])) < .08) & (np.abs(b[:, 2] - C.PLATE[2] - HALF["bottom"]) < .008) & (self.up("bottom") > .95) & (d(p, b) < K.CLOSE) & (np.abs(p[:, 2] - b[:, 2] - h) < .010) & (np.abs(self.up("patty")) > .95) & (d(c, p) < .045) & (c[:, 2] > p[:, 2]) & (c[:, 2] - p[:, 2] < .035)

    def lost(self):
        """the only things that end it: something on the floor, or burnt, or his tongue inside a bun"""
        w = np.full(self.n, "", object)
        f = self.fd; used = dict(salt=f.season[:, :, 0].max(1) >= SEASONED, ketchup=f.sauce[:, 0] >= SEASONED, mustard=f.sauce[:, 1] >= SEASONED)          # nyla: only food on the floor ends it. a shaker or a bottle only while he still needs it
        for n in self.all if self.pickle else [x for x in self.all if x != "pickle_2"]: w[(self.real(n)[:, 2] < C.TOP - .1) & ~used.get(n, np.zeros(self.n, bool))] = n + " on the floor"
        w[(self.fd.toast > 1.4).any(1)] = "bun burnt"; w[(self.fd.patty > 1.4).any(1)] = "patty burnt"; return w

    def go(self, i, part):
        i = np.asarray(i)
        for p in set(part):
            j = i[part == p]; self.on[j] = p; self.since[j] = 0; self.tries[j] += 1
            if p in self.views: self.views[p].reset(j)

    # ---- like every room
    def obs(self):
        o = np.zeros((self.n, OBS), np.float32)
        for p, v in self.views.items():
            m = self.on == p
            if m.any(): o[m] = v.obs()[m]
        self.o = o; return o

    def who(self):
        """whose moment it is. the same rules the switcher has: too far away or not facing it, he walks there first, and enough on it means putting it down"""
        o = self.o; w = np.full(self.n, "wait", object); far, turned, held = o[:, 48], o[:, 46], o[:, 70] != 0
        for p, v in self.views.items():
            m = self.on == p
            if not m.any(): continue
            if isinstance(v, Move): b = {0: "stove", 5: "wait"}.get(v.JOB, "bun_out" if v.WAY else "bun_in"); w[m] = np.where((b != "wait") & ((far > .55) | (turned < .7) & (far > .4)) & ~held, "walk", b)[m]
            elif isinstance(v, Turn): w[m] = "flip"
            elif isinstance(v, Layer): w[m] = np.where(((far > .55) | (turned < .7) & (far > .4)) & ~held & (self.since >= .6 / DT), "walk", "top_out")[m]          # the first moment he pulls his tongue in with the same brain, it's often still out beside the pile
            elif isinstance(v, Pile): w[m] = {1: "patty_out", 2: "top_out"}[v.W]
            elif isinstance(v, Sauce): w[m] = Q.BOTTLES[v.W]          # he pours and puts it down with one brain. 74% of 300, the two brains before that 63%
            else:
                j = v.job; late = o[:, OBS - 15 - 18 + 8] >= .6; put = o[:, -1] > .5; go = ((far > .45) | (turned < .866) & (far > .35)) & ~held
                if self.salt_brain: w[m & (j == 1)] = "salt"; m = m & (j != 1)
                w[m] = np.select([put, np.isin(j, (1, 2)) & go, np.isin(j, (1, 2)) & late, np.isin(j, (1, 2)), j == 0, j == 3, j == 4], ["putdown", "walk", "season2", "season", "stove", "flip", "cheese"], "wait")[m]
        near = (w == "walk") & np.isin(self.on, ("lettuce", "tomato", "pickle")) & (far < .70) & (turned >= .7) & (self.s[:, 2] > .25); w[near] = "top_out"          # agent C: he knocked the slice back a bit and already stands at the counter. he can't walk any closer and stood there until the time was up, now he tries with his tongue
        if self.pick_brain and self.full:          # agent C: the lettuce's brain picks the tomato up, the tomato's brain lays it down. 214 of 400 instead of 113. only while the slice still lies on the counter and isn't on his tongue
            x, g = self.real("tomato_2"), self.spot("tomato_2"); lies = (np.linalg.norm((x[:, :3] - g)[:, :2], axis=1) > .12) & (x[:, 2] < C.TOP + .03) & (self.held == 0) & (self.since >= .6 / DT); w[(self.on == "tomato") & (w == "top_out") & lies] = "lettuce_on"
        if self.pick_pickle and self.full and self.pickle:          # agent C: the same for the pickle, one brain picks it up and carries it off the counter, "pickle_on" lays it down. his own pickle brain never let go of it, or wiped it off with his tongue right after
            x, g = self.real("pickle_2"), self.spot("pickle_2"); lies = (np.linalg.norm((x[:, :3] - g)[:, :2], axis=1) > .12) & (x[:, 2] < C.TOP + .03) & (self.held == 0); w[(self.on == "pickle") & (w == "top_out") & lies] = "pickle_pick"
        if self.PULL_IN: far = (self.since < .6 / DT) & (self.s[:, 21] > .05); w[(self.on == "top in") & far] = "wait" if self.full else "bun_in"; w[(self.on == "mustard") & far] = "wait"          # he just finished the pile and his tongue is still out beside it. walking off right away swung it through the cheese in 57 of 144 starts. with slices on the pile calmly standing there is better: 170 instead of 139 of 212 real moments got to the top half with everything still on, 69 instead of 50 burgers
        return w

    def step(self, a):
        r = np.zeros(self.n); fail = np.zeros(self.n, bool); was = self.on.copy(); keep = self.fd; info = dict(hit=np.zeros(self.n, bool), flipped=np.zeros(self.n, bool), out=np.zeros(self.n, bool), calm=np.ones(self.n), up=np.ones(self.n), speed=np.zeros(self.n), bad=np.zeros(self.n, bool)); self.a = np.clip(a, -1, 1)
        for p, v in self.views.items():
            m = was == p
            if not m.any(): continue
            hold = {q: getattr(keep, q).copy() for q in FOOD if q != "drips"}; dr = keep.drips
            q_, X, _, i_ = v.step(a); r[m] = q_[m]; fail |= m & X; self.target[m] = v.target[m]; self.calm[m] = v.calm[m]; self.held[m] = v.held[m]; self.item[m] = [self.things.index(z) if z else 0 for z in np.array(["knob", *v.SLOTS], object)[np.minimum(v.item[m], 4)]] if not isinstance(v, Move) else 0 if v.JOB == 0 else self.things.index(v.X)
            for z in info: info[z][m] = i_[z][m]
            for q in hold: x = getattr(keep, q); x[~m] = hold[q][~m]          # the food rules ran for all of them: only the ones on this job really had that moment
            keep.drips = [keep.drips[i] if m[i] else dr[i] for i in range(self.n)]
        self.t += 1; self.since += 1; self.lit_for = np.where(keep.stove, self.lit_for + 1, 0); self.why = self.lost(); lost = self.why != ""; fail |= lost; r -= 2.5 * lost
        end = np.zeros(self.n, bool)
        for p, v in self.views.items(): m = self.on == p; end[m] = v.done()[m]
        if self.small in (SALT, 13.5): end = (self.fd.season[:, :, 0].max(1) >= SEASONED) & (self.views["patty"].job != 1)
        new_end = end & ~getattr(self, "was_end", np.zeros(self.n, bool)); self.was_end = end if not self.only else np.zeros(self.n, bool)          # finishing a part pays once, not every moment he stays there (agent E)
        info["hit"] = new_end & np.isin(self.on, list(HOLD | {"patty"})) & ~fail & ~self.win; r += 6 * info["hit"]; self.got += info["hit"]          # a part is done, that's what counts
        if self.only:
            self.win |= end & ~fail
            if self.practice: r += 34 * self.win - 22.5 * lost          # finishing pays 40 and losing the food costs 25, like in the rooms his brains come from. with 6 and 2.5 he went from 42 to 23% on the patty in ten minutes
            if self.practice and isinstance(self.views[self.only], Pile): fail |= self.lifts() & ~self.win
            if self.practice and self.only in ("mustard", "lettuce", "tomato", "pickle"):          # practice only: he knocked the pile apart, so that try is over
                c, p = self.real("cheese"), self.real("patty"); self.apart = np.where((self.t > 2) & ((np.linalg.norm((c - p)[:, :2], axis=1) > .06) | (c[:, 2] < p[:, 2])), getattr(self, "apart", 0) + np.ones(self.n), 0); off = (self.apart > .4 / DT) & ~self.win; fail |= off; r -= 25 * off
            if self.practice and self.full and self.only == "top out":          # practice only, the same for the top half: a slice he pushed off the pile can't get back on its own, so that try is over
                gone = np.any([np.linalg.norm((self.real(x)[:, :3] - self.spot(x))[:, :2], axis=1) > .05 for x in SLICES if self.pickle or x != "pickle_2"], 0); self.slid = np.where((self.t > 2) & gone, getattr(self, "slid", 0) + np.ones(self.n), 0); off = (self.slid > .4 / DT) & ~self.win; fail |= off; r -= 25 * off
            again = np.flatnonzero(~fail & ~self.win & (self.since > AGAIN) & (self.on != "patty"))
            if len(again) and not self.practice: self.go(again, self.on[again])          # in a quiz he gets a second go at it, like in the whole recipe
            return r, fail, (self.t >= self.T) | self.win, info
        new = self.next()
        if self.full: self.right = np.where((new == STOP) & ~fail & (end | (self.right > 0)), self.right + 1, 0); self.win |= (self.right > .5 / DT) & end          # everything on it: it still has to be a burger half a second after he let go. the top half slid off its place right after in 3 of 24
        else: self.win |= (new == STOP) & end & ~fail          # end: he has let go of it and it lies still
        hold = np.isin(self.on, list(HOLD))
        rest = (self.on == "patty") & ~np.isin(self.views["patty"].job, (1, 2, 6)) & (self.held == 0)          # seasoned, the shaker is down again and nothing is on his tongue: time for the ketchup
        ch = np.flatnonzero(~fail & ~self.win & (new != STOP) & ((new != self.on) & (end | ~hold & (self.on != "patty") | (new == "ketchup") & rest | hold & (self.since > AGAIN)) | (new == self.on) & hold & (self.since > AGAIN)))
        if len(ch): self.go(ch, new[ch])
        return r, fail, (self.t >= self.T) | self.win, info

    # ---- what the tape of his practice tries asks for, see tape.py
    @property
    def job(self): return self.part
    @property
    def good_(self): return self.win
    @property
    def eased(self): return np.zeros(self.n, bool)
    def food_now(self, x): return {k: np.round(np.asarray(getattr(self.fd, k)[x], float), 3).tolist() for k in KEEP}

    # ---- practice only
    BANK = .35
    def lifts(self):
        """agent C: what taught him the stacking. moments he really got into by himself, the thing on his tongue and out of the pan, are kept, and a third of his practice tries start from one. the quizzes never do.
        and when the cheese is really off, that practice try is over"""
        v = self.views[self.only]; one = self.only == "patty out"; z = v.real(0 if one else 3)[:, 2]; c, p = self.real("cheese"), self.real("patty"); on = (np.linalg.norm((c - p)[:, :2], axis=1) < .045) & (c[:, 2] > p[:, 2]) if one else np.ones(self.n, bool)
        up = (v.held > 3) & on & (z > C.PAN[2] + .045); self.high = np.where(up, self.high + 1, 0) if self.high is not None else up.astype(int)
        for i in np.flatnonzero(np.isin(self.high, (2, 8)) & ~self.banked): self.bank.append((self.s[i].copy(), v.a[i].copy(), {q: np.array(getattr(self.fd, q)[i]).copy() for q in KEEP}))
        del self.bank[:-3000]
        gone = one & ((c[:, 2] < p[:, 2]) | (np.linalg.norm((c - p)[:, :2], axis=1) > .10)); self.gone = np.where(gone & (self.t > 2), (self.gone if self.high is not None and hasattr(self, "gone") else 0) + 1, 0); return self.gone > .4 / DT          # it may slide a bit, it often comes back

    pick_pickle = False                         # and this one when there is a brain that picks up the pickle
    pick_brain = False                          # the switcher turns it on when there is a lettuce brain
    salt_brain = False                          # one brain for the whole bottle, like the ketchup. the switcher turns it on when there is one
    starts_, high = None, None; PULL_IN = True; SALT_FIRST = True          # his tongue in first, and the salt before the ketchup
    def good(self): return self.win.copy()
    def sliced(self, i):
        """the slices are real ones: he cut them in his own lesson"""
        if self.full:
            for x in self.slices: self.fd.cuts[C.PIECES[x][0]][i] = True

    def reset(self, idx):
        import mujoco; idx = np.asarray(idx, int)
        if not len(idx): return
        self.win[idx] = False; self.right[idx] = 0; self.got[idx] = 0; self.calm[idx] = 1; self.t[idx] = 0; self.tries[idx] = 0; self.lit_for[idx] = 0
        if self.only and self.only != "stove":          # one part: where the part before it really ended in his own whole tries. a fifth of those tries is only for the quizzes
            if BurgerEnv.starts_ is None: BurgerEnv.starts_ = {}
            if self.lesson not in BurgerEnv.starts_: import os; BurgerEnv.starts_[self.lesson] = dict(np.load(os.path.join(os.path.dirname(__file__), "starts_full.npz" if self.full else "starts_burger.npz")))
            z = self.starts_[self.lesson]; n = ("" if self.practice else "quiz_") + self.only; n = "no pickle, " + n if self.full and not self.pickle and "no pickle, " + n in z else n; j = self.rng.integers(0, len(z[n]), len(idx)); self.s[idx] = z[n][j]; self.fd.reset(idx); self.sliced(idx)
            for q in KEEP: getattr(self.fd, q)[idx] = z[n + "|" + q][j]
            self.lit_for[idx] = np.where(self.fd.stove[idx], 25, 0); self.fd.pose = self.pose(); self.go(idx, np.full(len(idx), self.only, object))
            if self.practice and isinstance(self.views[self.only], Pile):
                if not hasattr(self, "bank"): self.bank, self.banked = [], np.zeros(self.n, bool)
                self.banked[idx] = False; p = idx[self.rng.random(len(idx)) < self.BANK] if len(self.bank) > 20 else idx[:0]
                if len(p):
                    v = self.views[self.only]; b = [self.bank[self.rng.integers(len(self.bank))] for _ in p]; self.s[p] = np.array([x[0] for x in b])
                    for q in KEEP: getattr(self.fd, q)[p] = np.array([x[2][q] for x in b])
                    self.fd.pose = self.pose(); self.go(p, np.full(len(p), self.only, object)); v.a[p] = np.array([x[1] for x in b]); v.held[p] = 4; self.banked[p] = True
                    if hasattr(v, "stuck_once"): v.stuck_once[p] = True
            return
        r = self.rng; z = next(iter(self.views.values())).s0; f = self.fd
        self.s[idx] = 0; self.s[idx, 1:23] = z[1:23]; self.s[idx, 1] = r.uniform(.1, .8, len(idx)); self.s[idx, 2] = r.uniform(-.55, .05, len(idx)); y = np.pi / 2 + r.uniform(-.5, .5, len(idx)); self.s[idx, 4] = np.cos(y / 2); self.s[idx, 5:7] = 0; self.s[idx, 7] = np.sin(y / 2); self.s[idx, 22] = 0
        START = self.START
        for k, n in enumerate(self.all):
            a = 23 + 7 * k; self.s[idx, a] = START[n][0] + r.uniform(-.01, .01, len(idx)); self.s[idx, a + 1] = START[n][1] + r.uniform(-.01, .01, len(idx)); self.s[idx, a + 2] = C.TOP + HALF[n] + on_stove(START[n][0]); self.s[idx, a + 3:a + 7] = HOW.get(n, UP)
        f.reset(idx); self.sliced(idx); f.pose = self.pose(); self.go(idx, np.full(len(idx), "stove", object))


KEEP = ("pan", "stove", "patty", "hot", "toast", "melt", "season", "sauced", "mess", "lit")
FOOD = ("pan", "stove", "patty", "hot", "toast", "melt", "season", "sauced", "mess", "lit", "drips")

