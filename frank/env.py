"""Many Franks practising at once. Vectorised, runs on normal CPU cores."""
import os
from concurrent.futures import ThreadPoolExecutor
import numpy as np
import mujoco
from mujoco import rollout
from .body import build_model, BOUNDS, STATIONS, JOINTS, FOOD, GAME, MOUTH, TIP, TONGUE_OUT
from .cooking import HINGES, ITEMS
from . import cooking, objects
from .lessons import BY_ID

FULL = mujoco.mjtState.mjSTATE_FULLPHYSICS
SKIP = 8            # physics steps per decision (0.005 * 8 = 25 decisions a second)
DT = 0.005 * SKIP
LEGS = len(JOINTS)
ACT = LEGS + 5      # + tongue aim, tongue out, tongue sticky, left hand sticky, right hand sticky
OBS = 53 + 24 + 11 + 18 + 15      # the first 53 never move, so an old brain can be grown (see brain.grow)
REACH = 0.24
# the half of the fridge door away from the hinge, where pulling actually works: (middle, half sizes) on the door
DOOR_GRIP = ((.45, 0, .345), (.17, .035, .31))
DOOR_OPEN, LID_OFF = 1.1, .10       # radians, metres
KNOB_GRIP = ((.045, -.022, 0), (.045, .010, .011))      # the lever on the stove knob
KNOB_ON = .801                      # radians. the flame comes on past .8, see cooking.Food
THINGS = {4: GAME, 5: ["fridge_door", "jar_lid"], 6: ["knob"], 7: ["knife", "food"]}      # what he's after in each lesson
# what he's told about the job. add new ones at the END
JOBS = ["how far", "fridge_door", "jar_lid", "knob", "knife", "food", "blade height", "blade ready", "food off by", "cuts to go", "knife slid"]
RAM = float(os.environ.get("FRANK_RAM", 0))      # what slamming the blade sideways into food costs
IDLE = float(os.environ.get("FRANK_IDLE", 8)); IDLE_COST = float(os.environ.get("FRANK_IDLE_COST", 30))
CROOKED = float(os.environ.get('FRANK_CROOKED', .6)); REACHES = float(os.environ.get('FRANK_REACHES', .8))      # food tipped or turned more than this isn't in place: the blade never gets in
LIFT = float(os.environ.get("FRANK_LIFT", 0)); LOST, BACK = float(os.environ.get("FRANK_LOST", 30)), 10.; PUT = 10.; FETCH = .4
CHOP = ["tomato", "lettuce", "pickle"]                              # lesson 7: one of these is on the board
KNIFE_GRIP = ((0, -.43, -.07), (.012, .012, .06))       # the pull that hangs from the handle
BLADE_UP = .55


def quat_axes(q):
    w, x, y, z = q.T
    fwd = np.stack([1 - 2 * (y * y + z * z), 2 * (x * y + w * z), 2 * (x * z - w * y)], 1)
    left = np.stack([2 * (x * y - w * z), 1 - 2 * (x * x + z * z), 2 * (y * z + w * x)], 1)
    up = np.stack([2 * (x * z + w * y), 2 * (y * z - w * x), 1 - 2 * (x * x + y * y)], 1)
    return fwd, left, up


def cross(a, b):
    """np.cross, but quick"""
    x, y, z = a[:, 0], a[:, 1], a[:, 2]; u, v, w = b[:, 0], b[:, 1], b[:, 2]
    return np.stack([y * w - z * v, z * u - x * w, x * v - y * u], 1)


def turn(q, p):
    """rotate vectors p by quaternions q"""
    t = 2 * cross(q[:, 1:], p)
    return p + q[:, :1] * t + cross(q[:, 1:], t)


def unturn(q, p):
    return turn(q * np.array([1, -1, -1, -1]), p)


class FrankEnv:
    """practice = share of tries that start with food right in front of him. Only the trainer uses it:
    tests and recordings always start from scratch."""
    def __init__(self, n=256, lesson=1, seconds=10, seed=0, threads=None, film=False, practice=0., food=None, small=None, near=None):
        self.seen, self.long = None, lesson >= 8        # long jobs have a planner, see grill.py
        self.game, self.opening = lesson == 4, lesson in (5, 6)
        self.things = THINGS.get(lesson, [])
        self.cutting = (food or CHOP[0]) if lesson == 7 else None
        self.food = [t for t in self.things if t not in HINGES]      # loose
        self.hinges = [t for t in self.things if t in HINGES]        # swings
        self.placed, self.rest = np.zeros(n, bool), np.zeros(n, int)
        self.near = near                                   # lesson 7: how far (m) the knife has to slide to the cut at most, None = anywhere. only for the smaller steps
        self.practice, self.small = practice, small        # small = a smaller step of a hard lesson, None = the whole thing
        if self.cutting:
            ps = cooking.CUTS[self.cutting]; self.food = [f"{self.cutting}_{k}" for k in range(len(ps))]
            self.m = objects.build(["board", self.cutting], cut=[self.cutting], edge=film,
                                   places={self.cutting: ((-1.0, cooking.LANE, cooking.BOARD_Z + max(p[0] for p in ps) + .003), cooking.SIDEWAYS)})
            self.blade = objects.Blade(self.m, n)
            self.half, self.fat = np.array([p[1] for p in ps]), max(p[0] for p in ps)
            self.close = self.half[1:-1].min() + .001                # how near the seam has to be, same as in Blade
            self.need = cooking.NEED[{"pickle": "pickles"}.get(self.cutting, self.cutting)]      # real slices, loose on both sides
        elif self.long: self.n0 = n; self.m = self.make_model(film)
        elif lesson == 6: self.m = objects.build(["stove"], edge=film)
        else: self.m = build_model(film, self.food, self.hinges, ("counter", "fridge", "jar") if self.opening else ())
        self.nq, self.nv = self.m.nq, self.m.nv
        self.n, self.lesson, self.film = n, lesson, film
        self.T = int((min(seconds, 10) if small in (1, 5, 7, 9) and lesson == 7 else min(seconds, 20 if small == 8.3 else 15) if small and small < 9 and lesson == 8 else seconds) / DT)
        self.rng = np.random.default_rng(seed)
        nt = threads or max(1, (os.cpu_count() or 2) - 1)
        self.ds = [mujoco.MjData(self.m) for _ in range(nt)]
        self.ro = rollout.Rollout(nthread=nt)
        self.ns = mujoco.mj_stateSize(self.m, FULL)
        d = mujoco.MjData(self.m)
        for _ in range(300):
            mujoco.mj_step(self.m, d)
        d.time = 0
        s = np.zeros(self.ns)
        mujoco.mj_getState(self.m, d, s, FULL)
        self.s0 = s
        rng = self.m.jnt_range[1:1 + LEGS]
        self.lo, self.hi = rng[:, 0] * .85, rng[:, 1] * .85
        self.s = np.repeat(s[None], n, 0)
        self.a = np.zeros((n, ACT))
        self.t = np.zeros(n, int)
        self.target = np.zeros((n, 2))
        self.got = np.zeros(n, int)
        self.calm = np.zeros(n)
        self.last_station = np.full(n, -1)
        k = len(self.things)
        self.item = np.zeros(n, int)                 # which food he's after
        self.held = np.zeros(n)                      # how many decisions in a row it's been stuck to his tongue
        self.safe = np.zeros(n)                      # ...and pulled all the way in
        self.stuck_once = np.zeros(n, bool)
        self.best_in = np.zeros(n)                   # closest he's pulled it to his mouth so far
        self.bonus = np.zeros(n)
        self.eased = np.zeros(n, bool)               # did this try start close to the goal, for practice
        self.opened = np.zeros((n, k), bool)
        self.lost_for = np.zeros(n, int); self.paid = np.zeros((n, 3)); self.waited = np.zeros(n); self.food0 = np.zeros((n, 3)); self.near_ref = np.zeros(n); self.off_ref = np.zeros(n)
        if not self.long: self.level = np.full(n, 4)           # lesson 7: how much of it he has to do himself, see put_food
        self.best_open = np.zeros(n)
        shape = {**ITEMS, **FOOD, "fridge_door": dict(type="box", size=DOOR_GRIP[1]), "knob": dict(type="box", size=KNOB_GRIP[1]),
                 **{x: dict(ITEMS[x], size=ITEMS[x]["size"]) for x in ("salt", "pepper", "patty", "cheese")},
                 "knife": dict(type="box", size=KNIFE_GRIP[1]), "food": dict(type="cylinder", size=(.04, .04))}
        self.kind = np.array([["sphere", "cylinder", "box"].index(shape[f]["type"]) for f in self.things], int)
        self.size = np.array([(shape[f]["size"] + (0, 0))[:3] for f in self.things]).reshape(k, 3)
        self.tall = np.array([shape[f]["size"][-1] for f in self.things])
        self.high = np.load(os.path.join(os.path.dirname(__file__), "starts_jar.npy")) if ("jar_lid" in self.things or self.cutting) and practice else None
        if self.cutting and practice: self.high = self.high[self.clear()]
        if self.cutting:                      # moments he really got into with food on his tongue. [food] too far for the knife, [food_in] he just got it in place
            z = np.load(os.path.join(os.path.dirname(__file__), "starts_food.npz")); self.grips, self.puts, self.lets = z[self.cutting], z[self.cutting + "_in"], z[self.cutting + "_let"]
        if self.cutting and small:           # the blade has to start above the food
            h = np.load(os.path.join(os.path.dirname(__file__), "starts_knife.npy")).astype(float); hz = HINGES["knife"]["at"][2]; far = HINGES["knife"]["at"][1] - self.s0[25]
            self.holds = h[hz + far * np.tan(h[:, 22]) - .015 > self.s0[24 + 2] + max(c[0] for c in cooking.CUTS[self.cutting])]
        self.jobs = np.array([JOBS.index(t) if t in JOBS else -1 for t in self.things], int)
        if self.long: self.poses = dict(np.load(os.path.join(os.path.dirname(__file__), "starts_grill.npz")))
        self.goal = BY_ID[lesson].get("goal", 1)
        self.reset(np.arange(n))

    # state layout: time, qpos(nq), qvel(nv), act. Frank: qpos 0-20 (root 7, legs 12, tongue aim, tongue out), qvel 0-19
    @property
    def qpos(self): return self.s[:, 1:1 + self.nq]
    @property
    def qvel(self): return self.s[:, 1 + self.nq:1 + self.nq + self.nv]
    @property
    def sticky(self): return self.s[:, 1 + self.nq + self.nv]

    def food_pos(self):
        return self.qpos[:, 21:21 + 7 * len(self.food)].reshape(self.n, len(self.food), 7)

    def thing_pos(self):
        """where everything he can be after is, (n, things, x y z + quat)"""
        if self.cutting:
            a, h, g = self.qpos[:, 22], HINGES["knife"]["at"], KNIFE_GRIP[0]
            knife = np.stack([h[0] + self.qpos[:, 21], h[1] + g[1] * np.cos(a) + g[2] * np.sin(a), h[2] - g[1] * np.sin(a) + g[2] * np.cos(a),
                              np.cos(a / 2), -np.sin(a / 2), 0 * a, 0 * a], 1)
            return np.stack([knife, self.look()["chunk"]], 1)
        f = self.food_pos()
        if not self.opening: return f
        if self.things == ["knob"]:
            a, h, g = self.qpos[:, 21], HINGES["knob"]["at"], KNOB_GRIP[0]
            return np.stack([h[0] + g[0] * np.cos(a), h[1] + g[1] + 0 * a, h[2] - g[0] * np.sin(a),
                             np.cos(a / 2), 0 * a, np.sin(a / 2), 0 * a], 1)[:, None]
        a, h, g = self.qpos[:, 28], HINGES["fridge_door"]["at"], DOOR_GRIP[0]
        door = np.stack([h[0] + g[0] * np.cos(a) - g[1] * np.sin(a), h[1] + g[0] * np.sin(a) + g[1] * np.cos(a), h[2] + g[2] + 0 * a,
                         np.cos(a / 2), 0 * a, 0 * a, np.sin(a / 2)], 1)
        return np.concatenate([door[:, None], f], 1)

    def clear(self):
        """which of his jar poses don't start inside the knife"""
        d, k, ok = mujoco.MjData(self.m), self.m.body("knife").id, []
        for h in self.high:
            d.qpos[:] = self.s0[1:1 + self.nq]; d.qpos[:21] = h[1:22]; d.qpos[0] += -1.0 - ITEMS["jar_lid"]["pos"][0]; mujoco.mj_forward(self.m, d)
            ok.append(not any(c.dist < -.004 and k in self.m.geom_bodyid[[c.geom1, c.geom2]] for c in (d.contact[j] for j in range(d.ncon))))
        return np.array(ok)

    def broken(self): return self.blade.broken()[self.cutting]

    def slices(self):
        """real slices: loose on both sides"""
        b = self.broken(); return (b[:, 1:] & b[:, :-1]).sum(1)

    def look(self):
        """worked out once per moment. anything that moves the food or cuts it sets self.seen = None"""
        if self.seen is None: self.seen = self._look()
        return self.seen

    def _look(self):
        """lesson 7: which cut comes next, how far it is from the blade (x, metres), and the chunk he can still drag"""
        n, i, K = self.n, np.arange(self.n), len(self.half)
        p = self.qpos[:, 23:23 + 7 * K].reshape(n, K, 7)
        ax = turn(p.reshape(-1, 7)[:, 3:], np.tile([0., 0, 1], (n * K, 1))).reshape(n, K, 3)
        seam = (p[:, :-1, :3] + ax[:, :-1] * self.half[:-1, None] + p[:, 1:, :3] - ax[:, 1:] * self.half[1:, None]) / 2
        cut = self.broken(); beside = np.zeros_like(cut); beside[:, 1:] |= cut[:, :-1]; beside[:, :-1] |= cut[:, 1:]
        off = seam[..., 0] - HINGES["knife"]["at"][0] - self.qpos[:, 21:22]      # from where the knife is now, it slides
        slid = self.qpos[:, 21:22]; reach = np.maximum(objects.SLIDE, np.abs(slid)) + REACHES * self.blade.near(self.cutting)
        far = np.abs(off + slid) - reach          # > 0: the knife can't get there. A cut this close to the blade still works, the food shifts under it while he presses
        lean = np.sqrt(np.clip(1 - ax[..., 0] ** 2, 0, 1)); lean = np.maximum(lean[:, 1:], lean[:, :-1]) * bool(CROOKED)
        k = np.where(~cut & (beside | ~cut.any(1)[:, None]), np.abs(off) + 5 * np.maximum(far, 0) + (lean > CROOKED) * .3, 9).argmin(1)       # next to an old cut, so it makes a slice. one he can reach first
        lo, hi = k.copy(), k + 1
        for _ in range(K):
            lo = np.where((lo > 0) & ~cut[i, np.maximum(lo - 1, 0)], lo - 1, lo)
            hi = np.where((hi < K - 1) & ~cut[i, np.minimum(hi, K - 2)], hi + 1, hi)
        a, b = p[i, lo], p[i, hi]
        long = np.linalg.norm(b[:, :3] - a[:, :3], axis=1) / 2 + (self.half[lo] + self.half[hi]) / 2
        chunk = np.concatenate([(a[:, :3] + b[:, :3]) / 2, a[:, 3:]], 1)
        # in place means lying there, not hanging from his tongue in front of the board
        astray = np.abs(chunk[:, 1] - cooking.LANE) + np.maximum(chunk[:, 2] - cooking.BOARD_Z - self.fat - .01, 0)
        # tipped on its end or turned sideways the blade can't get in, so then it isn't in place either
        lean = lean[i, k]; far = np.where(astray > .025, np.maximum(far[i, k], astray - .02), far[i, k]); far = np.where(lean > CROOKED, np.maximum(far, .03 * lean), far) if CROOKED else far
        return dict(off=off[i, k], far=far, lean=lean, chunk=chunk, long=long, astray=astray)

    def spot(self):
        """what to stand in front of. For the knife that's the next cut, not the handle: he pulls it toward himself, so then it lines up"""
        p = self.thing_pos()[np.arange(self.n), self.item, :2]
        if self.cutting: p[:, 0] = np.where(self.item == 0, p[:, 0] + np.clip(self.look()["off"], -.1, .1), p[:, 0])
        return p

    def good(self):
        """did he do what the lesson asks"""
        if self.cutting: return np.where(self.level == 1, self.broken().any(1), np.where(np.isin(self.level, (5, 7, 9)), self.rest >= np.where(self.level == 9, 6, 4), self.slices() >= self.need))      # level 1 is only one cut, all the way through. 5 and 7: he got the food in place and it lies there calmly
        return self.got >= self.goal

    def open_now(self):
        """how open the thing he's after is. 0 shut or off, 1 open or on"""
        if self.things == ["knob"]: return np.clip(self.qpos[:, 21] / KNOB_ON, 0, 1)
        if self.cutting:          # the blade has to come up over the food before it can come down through it
            up, there = np.clip(self.qpos[:, 22] / BLADE_UP, 0, 1), np.abs(self.look()["off"]) < self.close
            return np.where(self.item == 0, np.where(self.blade.over[:, 0], np.where(there, 1 - .5 * up, .5), .5 * up), 1 - np.minimum(np.abs(self.look()["off"]) / .1, 1))
        lid = np.linalg.norm(self.food_pos()[:, 0, :2] - np.array(ITEMS["jar_lid"]["pos"][:2]), axis=1)
        return np.clip(np.where(self.item == 0, -self.qpos[:, 28] / DOOR_OPEN, lid / LID_OFF), 0, 1)

    def tongue(self):
        """mouth and tongue tip, in the room"""
        q = self.qpos
        mouth = q[:, :3] + turn(q[:, 3:7], np.repeat(np.array([MOUTH]), self.n, 0))
        way = np.stack([np.cos(q[:, 19]), 0 * q[:, 19], -np.sin(q[:, 19])], 1)
        return mouth, mouth + turn(q[:, 3:7], way) * q[:, 20:21]

    def chase(self):
        """everything about the food he's after: position, gap from tongue tip to its surface, distance to mouth"""
        i = np.arange(self.n)
        f = self.thing_pos()[i, self.item]
        mouth, tip = self.tongue()
        p = unturn(f[:, 3:7], tip - f[:, :3])
        s, kind = self.size[self.item], self.kind[self.item]
        if self.cutting: s = np.where((self.item == 1)[:, None], np.stack([np.full(self.n, self.fat), self.look()["long"], np.zeros(self.n)], 1), s)
        ball = np.linalg.norm(p, axis=1) - s[:, 0]
        e = np.stack([np.hypot(p[:, 0], p[:, 1]) - s[:, 0], np.abs(p[:, 2]) - s[:, 1]], 1)
        disc = np.linalg.norm(np.maximum(e, 0), axis=1) + np.minimum(e.max(1), 0)
        e = np.abs(p) - s
        box = np.linalg.norm(np.maximum(e, 0), axis=1) + np.minimum(e.max(1), 0)
        gap = np.choose(kind, [ball, disc, box]) - TIP
        return f, mouth, tip, gap, np.linalg.norm(f[:, :3] - mouth, axis=1)

    def start_over(self, i):
        """lesson 7: a new try or a new cut, so getting close and lining up count from here"""
        if len(i): self.near_ref[i] = self.closeness()[i]; self.off_ref[i] = np.abs(self.look()["off"][i])

    def new_target(self, i):
        k = len(i)
        if self.cutting:
            self.item[i] = np.where((self.look()["far"][i] < 0) & ~np.isin(self.level[i], (5, 7, 9)) & ~((self.level[i] == 6) & (self.t[i] == 0) & (self.sticky[i] > .4)), 0, 1)      # the knife, unless the food is out of its reach
            self.target[i] = self.spot()[i]
            self.held[i] = 0; new = self.t[i] == 0; self.placed[i[new]] = False; self.rest[i[new]] = 0
            self.stuck_once[i] = (self.item[i] == 1) & np.isin(self.level[i], (5, 6, 9)) & (self.chase()[3][i] < .008)      # no points for touching food that's already on his tongue
            # each thing pays once per cut. losing the food and getting it back used to pay for touching and lifting the knife all over again
            self.start_over(i[new]); self.waited[i[new]] = 0; self.paid[i[new]] = 0; self.stuck_once[i] |= self.paid[i, 1 + self.item[i]] > 0
            self.best_open[i] = np.maximum(self.open_now()[i], np.where(self.item[i] == 0, self.paid[i, 0], 0))
            return
        if self.opening:
            w = self.rng.random((k, len(self.things))) - 5 * self.opened[i]
            self.item[i] = w.argmax(1)
            self.target[i] = self.thing_pos()[i, self.item[i], :2]
            self.held[i] = 0
            self.stuck_once[i] = False
            self.best_open[i] = self.open_now()[i]
            return
        if self.game:
            # something else on the floor. never moves the food, only changes which one he's after
            p = self.food_pos()[i, :, :3]
            on = ((np.abs(p[:, :, 0]) < BOUNDS["x"][1] - .1) & (p[:, :, 1] > BOUNDS["y"][0] + .1) &
                  (p[:, :, 1] < BOUNDS["y"][1] + .05) & (p[:, :, 2] > 0))
            w = self.rng.random((k, len(self.food))) + 10 * on
            w[np.arange(k), self.item[i]] -= 5
            self.item[i] = w.argmax(1)
            self.target[i] = p[np.arange(k), self.item[i], :2]
            self.held[i] = self.safe[i] = 0
            self.stuck_once[i] = False
            self.best_in[i] = np.inf
            return
        (x0, x1), (y0, y1) = BOUNDS["x"], BOUNDS["y"]
        pos = self.s[i, 1:3]
        if self.lesson == 1:
            ang = self.rng.uniform(-np.pi, np.pi, k)
            r = self.rng.uniform(.5, 1.0, k)
            t = pos + np.stack([np.cos(ang), np.sin(ang)], 1) * r[:, None]
        elif self.lesson == 2:   # targets hug the edges so he has to stop in time
            t = np.stack([self.rng.uniform(x0, x1, k), self.rng.uniform(y0, y1, k)], 1)
            edge = self.rng.random(k) < .6
            t[edge, 1] = np.where(self.rng.random(edge.sum()) < .5, y0 + .15, y1 - .15)
            t[:, 0] = np.clip(t[:, 0], pos[:, 0] - 1.3, pos[:, 0] + 1.3)
        else:
            st = np.array(list(STATIONS.values()))
            c = self.rng.integers(0, len(st), k)
            same = c == self.last_station[i]
            c[same] = (c[same] + 1) % len(st)
            self.last_station[i] = c
            t = st[c].copy()
        self.target[i] = np.clip(t, [x0 + .15, y0 + .15], [x1 - .15, y1 - .15])

    def reset(self, i):
        if len(i) == 0:
            return
        k = len(i)
        self.s[i] = self.s0; self.seen = None
        yaw = self.rng.uniform(-np.pi, np.pi, k) if not self.film else np.full(k, -.9)
        self.s[i, 1] = self.rng.uniform(-1.8, 1.8, k) if not self.film else 0
        self.s[i, 2] = self.rng.uniform(-.8, .3, k) if not self.film else -.3
        self.s[i, 4:8] = np.stack([np.cos(yaw / 2), 0 * yaw, 0 * yaw, np.sin(yaw / 2)], 1)
        self.a[i] = 0
        self.t[i] = 0
        self.got[i] = 0
        self.calm[i] = 1
        self.last_station[i] = -1
        self.eased[i] = False
        if self.game:
            self.scatter(i, yaw)
        self.opened[i] = False
        if self.cutting or self.long: self.put_food(i)
        self.new_target(i)
        if self.opening:       # practice: start in front of what he's after, looking at it
            e = i[self.rng.random(k) < self.practice]
            self.eased[e] = True
            yaw = np.pi / 2 + self.rng.uniform(-.4, .4, len(e))
            self.s[e, 1] = np.clip(self.target[e, 0] + self.rng.uniform(-.12, .12, len(e)), -2.4, 2.4)
            self.s[e, 2] = self.rng.uniform(.1, .35, len(e))
            self.s[e, 4:8] = np.stack([np.cos(yaw / 2), 0 * yaw, 0 * yaw, np.sin(yaw / 2)], 1)
            # and sometimes already stretched up at the jar. Poses his own body really got into, see starts_jar.npy
            up = e[(self.item[e] == 1) & (self.rng.random(len(e)) < .6)]      # only the jar is second in its list
            if len(up): self.s[up] = self.high[self.rng.integers(0, len(self.high), len(up))]

    def put_food(self, i):
        """lesson 7: the food lies somewhere along the groove, the blade is up"""
        k = len(i); self.blade.reset(i)
        easy = self.rng.random(k) < self.practice; self.eased[i[easy]] = True
        dx = self.rng.uniform(-.12, .06, k)
        # a hard lesson in smaller steps, see STEPS in lessons.py. level 1: he already holds the knife, blade up, food lined up, he only pushes it through.
        # 2: food in place, he grabs the knife himself. 3: he puts the food in place too. 4: everything
        lv = np.full(k, self.small or 4)
        if self.practice and self.small and self.small > 1:      # some tries from the earlier steps, so he doesn't forget them
            # the later steps are about getting the food in place. half of the practice stays on cutting: with a quarter he forgot it, step 2 fell from 90 to 65% while he learned to let go
            late = self.small in (5, 6, 7, 9); old = [2, 2, 2, 3, 3, 1, 8, 5] + [9, 9] * (self.small in (6, 7)) + [7, 7] * (self.small == 6) if late else [1] if self.small == 8 else [1, 8] + list(range(2, self.small))
            lv = np.where(self.rng.random(k) < (.5 if late else .25), self.rng.choice(old, k), lv)
        if self.practice and self.small in (None, 3) and not self.near:      # and some tries where only one of the hard parts counts: 5 slide the food in place, 6 let go of it and cut, 7 fetch it
            lv = np.where(self.rng.random(k) < FETCH, self.rng.choice([5, 6, 7, 9, 2, 2], k), lv)
        low = (lv < 4) | (lv == 7) | (lv == 8); easy &= lv == 4; self.eased[i] = low | easy; self.level[i] = lv
        if self.practice:       # practice only: the knife can mostly reach the food as it is. Dragging food without knocking it off the board is hard, that comes a bit at a time
            dx = np.where(~low & (self.rng.random(k) < .75), self.rng.uniform(-.05, .05, k), dx)
        seams = -self.half.sum() + 2 * np.cumsum(self.half)[:-1]; edge = -(seams.max() + objects.SLIDE + .8 * self.blade.near(self.cutting))
        dx = np.where(lv == 7, self.rng.uniform(edge - .03, edge - .002, k), dx)       # just too far for the knife
        if low.any():
            seam = self.rng.integers(0, len(self.half) - 1, k); at = -self.half.sum() + 2 * np.cumsum(self.half)[seam]
            dx = np.where((lv < 3) | (lv == 8), -at + self.rng.uniform(-.008, .008, k), dx)
            if self.near: dx = np.where(lv == 3, -at + self.rng.uniform(-self.near, self.near, k), dx)
            j = i[(lv == 2) | (lv == 3) | (lv == 7)]; yaw = np.pi / 2 + self.rng.uniform(-.4, .4, len(j))
            self.s[j, 1] = -1.0 + self.rng.uniform(-.15, .15, len(j)); self.s[j, 2] = self.rng.uniform(.1, .35, len(j))
            self.s[j, 4:8] = np.stack([np.cos(yaw / 2), 0 * yaw, 0 * yaw, np.sin(yaw / 2)], 1)
            one = np.flatnonzero((lv == 1) | (lv == 8)); j = i[one]        # moments when he really got hold of it himself, see starts_knife.npy
            if len(j):
                h = self.holds[self.rng.integers(0, len(self.holds), len(j))]
                self.s[j, 1:24] = h[:, :23]; self.s[j, 1 + self.nq:23 + self.nq] = h[:, 23:45]; self.s[j, 1 + self.nq + self.nv] = h[:, 45]; dx[one] += h[:, 21]
        if easy.any():          # practice: the next cut is nearly under the blade, and he's stretched up in front of it
            seam = self.rng.integers(0, len(self.half) - 1, k); at = -self.half.sum() + 2 * np.cumsum(self.half)[seam]
            dx = np.where(easy, -at + self.rng.normal(0, np.where(self.rng.random(k) < .7, .003, .02)), dx)      # mostly lined up, so he gets to pull the knife
            for z in np.flatnonzero(easy & (self.rng.random(k) < .4)):       # and sometimes that cut is already done, to practise the next one
                self.blade.on[i[z], self.blade.at.welds[f"{self.cutting}_w{seam[z]}"]] = 0
            up = np.flatnonzero(easy & (self.rng.random(k) < .7)); j = i[up]
            h = self.high[self.rng.integers(0, len(self.high), len(up))]                     # his own jar poses, moved over to the knife
            self.s[j, 1:22] = h[:, 1:22]; self.s[j, 1 + self.nq:1 + self.nq + 20] = h[:, 30:50]
            self.s[j, 1] += -1.0 - ITEMS["jar_lid"]["pos"][0]
            low = i[np.flatnonzero(easy & ~np.isin(i, j))]; yaw = np.pi / 2 + self.rng.uniform(-.4, .4, len(low))
            self.s[low, 1] = -1.0 + self.rng.uniform(-.15, .15, len(low)); self.s[low, 2] = self.rng.uniform(.1, .35, len(low))
            self.s[low, 4:8] = np.stack([np.cos(yaw / 2), 0 * yaw, 0 * yaw, np.sin(yaw / 2)], 1)
        self.s[np.ix_(i, 24 + 7 * np.arange(len(self.half)))] += dx[:, None]
        if self.practice:       # practice only: half of the fetching is with a slice or two already cut off. after a cut the rest often lands out of reach, and he had only ever fetched whole food
            for z in np.flatnonzero((lv == 7) & (self.rng.random(k) < .5)):
                left = self.rng.random() < .5
                for c in range(self.rng.integers(1, max(2, len(self.half) - 2))): self.blade.on[i[z], self.blade.at.welds[f"{self.cutting}_w{c if left else len(self.half) - 2 - c}"]] = 0
        j = i[lv == 5]; self.eased[j] = True       # the food is out of reach and already on his tongue. moments he really got into, held still for a second, see starts_food.npz
        if len(j): self.s[j, 1:] = self.grips[self.rng.integers(0, len(self.grips), len(j)), 1:]
        j = i[(lv == 6) | (lv == 9)]; self.eased[j] = True       # the same, but he just got it in place
        if len(j): self.s[j, 1:] = self.puts[self.rng.integers(0, len(self.puts), len(j)), 1:]
        if self.practice:       # practice only: half of them start just after a calm letting go (moments made by hand, not his own), so he finds out that's a good place to be. he held on forever before
            j = j[self.rng.random(len(j)) < .5]
            if len(j): self.s[j, 1:] = self.lets[self.rng.integers(0, len(self.lets), len(j)), 1:]
        self.seen = None

    def scatter(self, i, yaw):
        """food lands around the floor, not on top of frank or other food"""
        k, nf = len(i), len(self.food)
        me = self.s[i, 1:3]
        spots = np.zeros((k, nf, 2))
        for j in range(nf):
            todo = np.arange(k)
            for _ in range(30):
                spots[todo, j] = np.stack([self.rng.uniform(-2.2, 2.2, len(todo)), self.rng.uniform(-.85, .35, len(todo))], 1)
                near = np.linalg.norm(spots[todo, j] - me[todo], axis=1) < .5
                for h in range(j):
                    near |= np.linalg.norm(spots[todo, j] - spots[todo, h], axis=1) < .3
                todo = todo[near]
                if len(todo) == 0: break
        easy = np.flatnonzero(self.rng.random(k) < self.practice)
        if len(easy):
            j = self.rng.integers(0, nf, len(easy))
            a = yaw[easy] + self.rng.uniform(-.5, .5, len(easy)); r = self.rng.uniform(.36, .6, len(easy))
            p = me[easy] + np.stack([np.cos(a), np.sin(a)], 1) * r[:, None]
            ok = (np.abs(p[:, 0]) < 2.3) & (p[:, 1] > -.95) & (p[:, 1] < .4)
            spots[easy[ok], j[ok]] = p[ok]
            self.eased[i[easy[ok]]] = True
        turnz = self.rng.uniform(-np.pi, np.pi, (k, nf))
        f = np.stack([spots[:, :, 0], spots[:, :, 1], np.repeat(self.tall[None] + .001, k, 0),
                      np.cos(turnz / 2), 0 * turnz, 0 * turnz, np.sin(turnz / 2)], 2)
        self.s[i, 22:22 + 7 * nf] = f.reshape(k, -1)
        self.s[i, 1 + self.nq + 18:1 + self.nq + self.nv] = 0

    def obs(self):
        q, v = self.qpos, self.qvel
        f, l, u = quat_axes(q[:, 3:7])
        h = np.stack([f[:, 0], f[:, 1]], 1)
        h /= np.linalg.norm(h, axis=1, keepdims=True) + 1e-6
        d = self.target - q[:, :2]
        dist = np.linalg.norm(d, axis=1, keepdims=True)
        u_ = d / (dist + 1e-6)
        tf = (u_ * h).sum(1); tl = h[:, 0] * u_[:, 1] - h[:, 1] * u_[:, 0]
        lin = np.stack([(v[:, :3] * a).sum(1) for a in (f, l, u)], 1)
        return np.concatenate([
            q[:, 2:3] * 5, np.stack([f[:, 2], l[:, 2], u[:, 2]], 1), lin, v[:, 3:6] * .2,
            q[:, 7:19], v[:, 6:18] * .08, self.a[:, :LEGS],
            np.stack([tf, tl, np.minimum(dist[:, 0], 1.5)], 1),
            q[:, 0:1] / 2.6, q[:, 1:2], h,
            q[:, 19:20], q[:, 20:21] * 3, v[:, 18:19] * .1, v[:, 19:20] * .3, self.sticky[:, None], self.a[:, LEGS:],
            self.see_food(), self.see_job(), self.see_more(), self.see_board(),
        ], 1).astype(np.float32)

    def see_board(self):
        """lesson 7: the food on the board. he only saw the thing he was after, so with the knife in hand he didn't see the food at all, and he never saw that it lay off its line or was moving"""
        o = np.zeros((self.n, 15))
        if not self.cutting: return o
        L, q = self.look(), self.qpos[:, 3:7]; c = L["chunk"]; mouth = self.tongue()[0]; x = L["off"] + self.qpos[:, 21]
        lane = c[:, 1] - cooking.LANE; high = c[:, 2] - cooking.BOARD_Z - self.fat; ax = turn(c[:, 3:], np.tile([0., 0, 1], (self.n, 1)))
        go = np.stack([-np.sign(x) * np.maximum(L["far"], 0), -lane, -np.maximum(high, 0)], 1)                                  # which way it has to go to lie right
        v = np.where((self.t == 0)[:, None], 0, np.clip((c[:, :3] - self.food0) / DT, -2, 2)); v[np.abs(v).max(1) >= 2] = 0      # after a cut it looks at another piece, that isn't moving
        o[:, 0] = np.clip(L["far"] * 50, -2, 2); o[:, 1] = np.clip(lane * 40, -2, 2); o[:, 2] = np.clip(high * 20, -2, 2)
        o[:, 3:6] = np.clip(unturn(q, c[:, :3] - mouth), -.6, .6) * 3; o[:, 6:9] = unturn(q, v); o[:, 9:12] = np.clip(unturn(q, go), -.05, .05) * 40
        o[:, 12] = np.minimum(self.rest, 5) / 5; o[:, 13] = ax[:, 1] * 2; o[:, 14] = ax[:, 2] * 2
        return o

    def see_more(self): return np.zeros((self.n, 18))          # only for the long jobs, see grill.py

    def see_job(self):
        """how far along it is, and what kind of job, see JOBS"""
        o = np.zeros((self.n, len(JOBS)))
        if self.opening or self.cutting:
            o[:, 0] = self.open_now(); o[np.arange(self.n), self.jobs[self.item]] = 1
        if self.cutting:
            o[:, 10] = self.qpos[:, 21] * 20; o[:, 6] = self.qpos[:, 22] / BLADE_UP; o[:, 7] = self.blade.over[:, 0]
            o[:, 8] = np.clip(self.look()["off"] * 30, -2, 2); o[:, 9] = (self.need - self.slices()) / 3
        return o

    def see_food(self):
        o = np.zeros((self.n, 14))
        if self.things:
            f, mouth, tip, gap, _ = self.chase()
            q = self.qpos[:, 3:7]
            fv = self.qvel[:, 20:20 + 6 * len(self.food)].reshape(self.n, len(self.food), 6)[:, :, :3]
            fv = (fv[np.arange(self.n), self.item] if self.game else fv[:, 0] * (self.item == 1)[:, None] if self.food and not self.cutting and not self.long
                  else np.zeros((self.n, 3)))
            o[:, 0:3] = np.clip(unturn(q, f[:, :3] - mouth), -1, 1) * 2
            o[:, 3:6] = np.clip(unturn(q, f[:, :3] - tip), -.5, .5) * 4
            o[:, 6] = np.clip(gap, -.1, .5) * 4
            o[:, 7] = np.minimum(self.held, 5) / 5
            o[:, 8:11] = np.clip(unturn(q, fv - self.qvel[:, :3]), -2, 2) * .5
            o[:, 11:14] = np.minimum(self.size[self.item] * 10, 1)
        return o

    def step(self, act):
        act = np.clip(act, -1, 1)
        prev = self.a
        legs = act[:, :LEGS]
        ctrl = np.concatenate([np.where(legs >= 0, legs * self.hi, -legs * self.lo),
                               .75 + np.where(act[:, 12:13] >= 0, act[:, 12:13] * .55, act[:, 12:13] * 1.25),
                               np.maximum(act[:, 13:14], 0) * TONGUE_OUT, np.maximum(act[:, 14:], 0)], 1)
        if self.things:
            phi0 = self.closeness()
        d0 = np.linalg.norm(self.target - self.qpos[:, :2], axis=1)
        made = 0
        if self.cutting:
            self.off0 = self.look()["off"]; self.far0 = self.look()["far"]; self.line0 = self.look()["astray"]; self.slid0 = self.qpos[:, 21].copy(); self.over0 = self.blade.over[:, 0].copy(); self.food0 = self.look()["chunk"][:, :3].copy(); self.side0 = np.abs(self.spot()[:, 0] - self.qpos[:, 0])
            st = self.blade.roll(self.ro, self.ds, self.s, ctrl, SKIP)
        else: st, _ = self.ro.rollout(self.m, self.ds, self.s, np.repeat(ctrl[:, None], SKIP, 1))
        self.frames = st
        self.s = st[:, -1].copy()
        if self.cutting: made = self.blade.step(self.qpos, self.qvel); self.seen = None
        self.a = act
        self.t += 1
        bad = ~np.isfinite(self.s).all(1)
        if bad.any():
            self.s[bad] = self.s0; self.seen = None
        if self.long: self.cook()
        q, v = self.qpos, self.qvel
        f, _, u = quat_axes(q[:, 3:7])
        d = self.target - q[:, :2]
        d1 = np.linalg.norm(d, axis=1)
        face = (f[:, :2] * d).sum(1) / (d1 + 1e-6)
        jerk = ((act - prev)[:, :LEGS] ** 2).mean(1)
        # calm: 1 = expert chef, 0 = losing it
        c = np.exp(-(1.6 * jerk + .035 * (v[:, 3:6] ** 2).sum(1) + 1.2 * np.maximum(0, .9 - u[:, 2])))
        self.calm = .97 * self.calm + .03 * c
        speed = np.clip((d0 - d1) / DT, -1.2, 1.2)
        lr = ((act[:, [0, 2, 3]] - act[:, [6, 8, 9]]) ** 2).mean(1)
        # Calm only pays once he's really moving. Pay for it too early and he learns
        # that standing still like a statue is the calmest thing a frog can do.
        w = {1: .0, 2: .25}.get(self.lesson, .5)
        r = 4.0 * speed + .3 * face * (speed > .05) + .1 * u[:, 2] - .15 + w * c * np.clip(speed * 4, 0, 1)
        r -= (.02 + .08 * w) * jerk + .02 * lr + .0006 * (v[:, 6:18] ** 2).mean(1)
        if self.things:
            if self.long: hit, extra = self.work(act, prev, d0, d1, phi0, c)
            elif self.cutting: hit, extra = self.chop(act, prev, d0, d1, phi0, made)
            else: hit, extra = (self.grab if self.game else self.pull)(act, prev, d0, d1, phi0, u)
            r += extra
            self.bonus = 25 + 5 * np.minimum(self.got, 4)
        else:
            hit = (d1 < REACH) & (u[:, 2] > .5)
            self.bonus = 12 + 4 * np.minimum(self.got, 4)
        # right thing = big reward, and it grows when he does it back to back
        r += hit * self.bonus
        flipped = u[:, 2] < .1
        out = ((q[:, 0] < BOUNDS["x"][0]) | (q[:, 0] > BOUNDS["x"][1]) |
               (q[:, 1] < BOUNDS["y"][0]) | (q[:, 1] > BOUNDS["y"][1]))
        r -= 6 * flipped + (4 if self.lesson == 1 else 10) * out
        self.got += hit
        if self.opening:
            self.opened[np.flatnonzero(hit), self.item[hit]] = True
        if hit.any():
            self.new_target(np.flatnonzero(hit))
            if self.cutting: self.start_over(np.flatnonzero(hit))
        finished = np.zeros(self.n, bool)
        if self.opening:
            self.target[:] = self.thing_pos()[np.arange(self.n), self.item, :2]
            finished = self.opened.all(1)
        if self.cutting:
            see = self.look(); want = np.where(see["far"] < -.005, 0, np.where(see["far"] > 0, 1, self.item))
            fetch = np.isin(self.level, (5, 7, 9)); let = ~np.isin(self.level, (5, 7)); lies = want == 0; want = np.where(fetch | (self.item == 1) & lies & (self.rest < 3), 1, want)      # and the knife only comes once he has let go of the food and it stays there.       # when only getting the food in place counts, it stays the target until it really lies there
            swap = np.flatnonzero((want != self.item) & ~hit)
            # it was out of reach, and now it's lying in place, not just swinging past it
            slow = np.exp(-(np.linalg.norm(see["chunk"][:, :3] - self.food0, axis=1) / DT / .2) ** 2)
            new = lies & (slow > .37) & ~self.placed; self.placed |= new
            free = ~let | (self.sticky < .3) | (self.chase()[3] > .008); self.rest = np.where(self.placed & lies & (slow > .37) & free, self.rest + 1, 0)      # 9: he has to let go of it too, and it stays there
            r += fetch * (PUT * new * ~let + .3 * lies * slow * np.where(let, 1 - self.sticky, 1) + 30 * (self.rest == np.where(let, 6, 4))) - np.where(fetch, 2., 1.) * let * (self.item == 1) * lies * self.sticky * (self.chase()[3] < .02)       # finishing has to be worth more than holding it there
            stuck = np.linalg.norm(self.tongue()[1] - see["chunk"][:, :3], axis=1) < self.fat + .035
            r -= .4 * self.sticky * ((self.level == 6) & (self.item == 0) & stuck & (self.held == 0))            # it's in place: let go of it, the knife is next
            # knocking the food out of the knife's reach costs more than he can earn by getting it back, or he'd do it on purpose
            lost = np.zeros(self.n, bool); lost[swap] = want[swap] == 1; back = np.zeros(self.n, bool); back[swap] = want[swap] == 0
            r += np.where(fetch, 0, BACK * back - LOST * lost)
            if len(swap): self.new_target(swap); self.item[swap] = want[swap]
            self.target[:] = self.spot()
            gone = (see["chunk"][:, 2] < cooking.TOP - .05) | (np.abs(see["chunk"][:, 0] + 1.1) > .5)      # he threw it off the board
            if self.practice:       # practice only: on the small steps where the food starts in place, a try is over a second after he lost it. He used to spend 80% of his practice dragging it around
                self.lost_for = np.where((self.item == 1) & (np.isin(self.level, (2, 6, 8)) | (self.level == 3) & bool(self.near)), self.lost_for + 1, 0); gone |= self.lost_for > 25; self.lost_for[gone] = 0
            if self.practice and self.small in (None, 3) and not self.near:      # practice only: 8 seconds without a new cut and the try is over. good ones take 3 to 5 in all, but he often just sat there
                self.waited = np.where(made > 0, 0, self.waited + 1); slow_ = (self.waited > IDLE / DT) & ~self.good(); r -= IDLE_COST * slow_; gone |= slow_; self.waited[gone] = 0
            r -= 5 * gone; finished = self.good() | gone; r += 20 * self.good()
        if self.long: finished = self.after(hit, r)
        if self.game:
            # food rolls. follow it, and give up on it if it leaves the kitchen
            self.target[:] = self.food_pos()[np.arange(self.n), self.item, :2]
            lost = ((np.abs(self.target[:, 0]) > 2.7) | (self.target[:, 1] < BOUNDS["y"][0] - .1)) & ~hit
            if lost.any():
                self.new_target(np.flatnonzero(lost))
        fail = out | flipped | bad | self.sat        # sat: practice only, he was just sitting there. nothing more is coming, so he learns it's worth nothing
        timeout = (self.t >= self.T) | finished
        info = dict(hit=hit, flipped=flipped, out=out, calm=c, up=u[:, 2], speed=speed, bad=bad)
        return r * .1, fail, timeout, info

    sat = False
    def aim_at(self, f): return f[:, :3]

    def closeness(self):
        """How well placed he is to tongue the food. Standing ON it is bad: he can't reach under himself.
        He learned to stand on the spot in lesson 3, so without this he just parks his belly on the food."""
        q = self.qpos
        _, _, _, gap, _ = self.chase()
        d = self.spot() - q[:, :2]
        dist = np.linalg.norm(d, axis=1)
        f, _, _ = quat_axes(q[:, 3:7])
        off = np.abs(np.arctan2(f[:, 0] * d[:, 1] - f[:, 1] * d[:, 0], (f[:, :2] * d).sum(1)))
        aim = 0
        if self.opening or self.cutting or self.long:      # is his tongue pointing at it? the grabbing game taught him to always aim at the floor
            f3, mouth, _, _, _ = self.chase()
            want = unturn(q[:, 3:7], self.aim_at(f3) - mouth); want /= np.linalg.norm(want, axis=1, keepdims=True) + 1e-6
            aim = 15 * np.arccos(np.clip(want[:, 0] * np.cos(q[:, 19]) - want[:, 2] * np.sin(q[:, 19]), -1, 1)) * np.exp(-(dist / .7) ** 2)
        stand = self.stand() if self.long else np.where(self.item == 0, .20, .32) if self.cutting else .42      # the handle hangs over the edge, so closer
        return -aim - 100 * np.abs(dist - stand) - 12 * np.minimum(off, 1.5) * np.exp(-(dist / .7) ** 2) - (120 if self.opening or self.cutting or self.long else 60) * np.minimum(gap, .5)

    def pull(self, act, prev, d0, d1, phi0, u):
        """lessons 5 and 6: get near it, tongue on it, and open it. Any way of opening it counts, it's his kitchen."""
        r = -4.0 * np.clip((d0 - d1) / DT, -1.2, 1.2) - .15
        busy = self.open_now()
        # once it's moving, only opening it further pays. otherwise he'd lose points for the door swinging away
        r += np.where(busy > .15, 0, np.clip(self.closeness() - phi0, -15, 15))
        _, _, _, gap, _ = self.chase()
        r += .15 * self.sticky * (gap < .02)
        self.held = np.where((gap < .008) & (self.sticky > .4), self.held + 1, 0)
        first = (self.held >= 2) & ~self.stuck_once
        self.stuck_once |= first
        r += 6 * first + 40 * np.maximum(busy - self.best_open, 0)
        self.best_open = np.maximum(self.best_open, busy)
        r -= .01 * ((act - prev)[:, LEGS:] ** 2).mean(1) + .3 * (d1 > .9) * self.qpos[:, 20]
        return busy >= 1, r

    def chop(self, act, prev, d0, d1, phi0, made):
        """lesson 7: pull the handle down so the blade goes through, let it come up, slide it to the next spot, again."""
        r = -4.0 * np.clip((d0 - d1) / DT, -1.2, 1.2) - .15
        busy, knife = self.open_now(), self.item == 0
        # the points for getting close, for lining up and for bringing food into reach remember where they left off, also while something else counts. they used to start over every time
        # he lost the food and got it back, so losing and rescuing it over and over earned more than finishing the cut
        now = self.closeness(); count = ~(knife & (self.held > 0)); r += np.where(count, now - self.near_ref, 0); self.near_ref = np.where(count, now, self.near_ref)
        _, _, _, gap, _ = self.chase()
        r += .15 * self.sticky * (gap < .02)
        self.held = np.where((gap < .008) & (self.sticky > .4), self.held + 1, 0)
        first = (self.held >= 2) & ~self.stuck_once
        self.stuck_once |= first
        r += 6 * first + 40 * np.maximum(busy - self.best_open, 0) * knife
        self.best_open = np.maximum(self.best_open, busy)
        self.paid[knife, 0] = np.maximum(self.paid[knife, 0], self.best_open[knife]); self.paid[np.flatnonzero(first), 1 + self.item[first]] = 1; self.paid[made > 0] = 0
        # hanging off the handle: get in front of the cut, the knife comes along
        r += np.where(knife & (self.held > 0) & (made == 0), 80 * np.clip(self.side0 - np.abs(self.spot()[:, 0] - self.qpos[:, 0]), -.2, .2), 0)
        # closer to the blade pays, further away costs the same, so there's nothing to gain from dragging it back and forth
        # but only with the blade up over the food. Paying for it while the blade was still down taught him to shove the food along
        # going back has to cost exactly what going there paid. it used to be capped at 2 cm a moment: he pulled the knife over slowly, let it spring back in one jump, and earned
        # seven times more with that than with fetching the food
        L = self.look(); up = lambda x, lo: np.clip(x, lo, .2); clear = self.over0 & self.blade.over[:, 0]
        near = 800 * (up(self.off_ref, 0) - up(np.abs(L["off"]), 0)); self.off_ref = np.where(knife, np.abs(L["off"]), self.off_ref); near = np.where(clear, near, np.minimum(near, 0))
        r += np.where(made > 0, 0, 800 * (up(self.far0, -.05) - up(L["far"], -.05)) + near * knife)      # food out of reach: only moving the food counts, the knife can wait
        # the blade is still down in the food: up first, then sideways. otherwise it shoves the food along
        if RAM: r -= RAM * np.clip(np.abs(self.qvel[:, 20]) - .5, 0, 3) * (~(self.over0 & self.blade.over[:, 0]) & (np.abs(self.look()["chunk"][:, 0] + 1 - self.qpos[:, 21]) < self.look()["long"] + .01))      # slamming the blade sideways into the food
        if LIFT: r -= LIFT * np.clip(np.abs(self.qpos[:, 21] - self.slid0), 0, .02) * (~(self.over0 & self.blade.over[:, 0]) & (np.abs(self.look()["chunk"][:, 0] + 1 - self.qpos[:, 21]) < self.look()["long"] + .01))
        # getting food in place: sideways along its line, not into his mouth. off the line costs, back on it pays the same
        far = self.look()["astray"]; r += np.where((self.level > 4) & (made == 0), 300 * np.clip(self.line0 - far, -.3, .3), 0)
        r -= .01 * ((act - prev)[:, LEGS:] ** 2).mean(1) + .3 * (d1 > .9) * self.qpos[:, 20]
        return made > 0, r

    def grab(self, act, prev, d0, d1, phi0, u):
        """lesson 4: get near it, tongue on it, pull it in, hold it for a moment."""
        r = -4.0 * np.clip((d0 - d1) / DT, -1.2, 1.2) - .15      # closeness replaces the walking reward
        r += np.clip(self.closeness() - phi0, -15, 15)
        _, _, _, gap, mouth = self.chase()
        r += .15 * self.sticky * (gap < .02)
        stuck = (gap < .008) & (self.sticky > .4)
        self.held = np.where(stuck, self.held + 1, 0)
        first = (self.held >= 2) & ~self.stuck_once
        self.stuck_once |= first
        r += 6 * first
        self.best_in = np.where(first, mouth, self.best_in)
        better = np.where(self.stuck_once & stuck, np.maximum(self.best_in - mouth, 0), 0)
        self.best_in = np.where(self.stuck_once & stuck, np.minimum(self.best_in, mouth), self.best_in)
        r += 80 * better
        # tongue in his mouth with the food still on it
        inn = stuck & (self.qpos[:, 20] < .07) & (u[:, 2] > .5)
        self.safe = np.where(inn, self.safe + 1, 0)
        r += .5 * inn - .01 * ((act - prev)[:, LEGS:] ** 2).mean(1) - .3 * (d1 > .9) * self.qpos[:, 20]
        return self.safe >= 5, r


def Env(n, lesson, *a, **k):
    """the right room for a lesson"""
    from .grill import GrillEnv
    from .buns import BunEnv
    from .sauce import SauceEnv
    from .burger import BurgerEnv
    return {8: GrillEnv, 9: BunEnv, 10: SauceEnv, 12: BurgerEnv, 13: BurgerEnv}.get(lesson, FrankEnv)(n, lesson, *a, **k)


KNIFE_AGAIN = dict(lettuce=1.8, pickle=1.2, tomato=1)      # reviewing the knife means all three foods. it was only tomato before


class Classroom:
    """Most frogs practise today's lesson, a few keep reviewing old ones. Without the review he forgets:
    after 20 minutes of the grabbing game, "where everything is" fell from 89% to 34%."""
    REVIEW = {4: [3], 5: [3, 4], 6: [3, 4, 5], 7: [3, 4, 5, 6], 8: [3, 4, 5, 6, 7]}

    def __init__(self, n, lesson, seconds, share=.24, tape=None, extra=None, foods=None, small=None, near=None, **kw):
        """extra = {lesson: share of the frogs}, when some old lessons need more practice than others"""
        old = self.REVIEW.get(lesson, [3, 4] if lesson > 6 else [])
        old = {int(l): int(n * s) for l, s in extra.items() if int(l) < lesson} if extra else {l: int(n * share / len(old)) for l in old}
        today = n - sum(old.values()); foods = foods or (dict.fromkeys(CHOP, 1) if lesson == 7 else {None: 1})      # today's lesson, split over the foods if there are any. foods = {food: share}
        ends = np.round(np.cumsum([0, *foods.values()]) / sum(foods.values()) * today).astype(int); size = np.diff(ends)
        self.envs = [Env(int(k), lesson, seconds, food=f, small=small, near=near, **kw) for k, f in zip(size, foods)] + [Env(k_, l, BY_ID[l].get("seconds", 10), food=f, **kw) for l, k in old.items() if k for f, k_ in (zip(KNIFE_AGAIN, np.diff(np.round(np.cumsum([0, *KNIFE_AGAIN.values()]) / sum(KNIFE_AGAIN.values()) * k)).astype(int)) if l == 7 else [(None, k)]) if k_]
        self.pool = ThreadPoolExecutor(len(self.envs))    # the rooms run side by side, physics doesn't need python
        self.n, self.main = n, today       # the first `main` frogs do today's lesson
        self.cut = np.cumsum([0] + [e.n for e in self.envs])
        for e in self.envs:                               # so they don't all run out of time together
            e.t[:] = e.rng.integers(0, e.T, e.n)
        self.tapes = [tape(e, lesson) for e in self.envs[:len(foods)]] if tape else []       # saves real practice tries, see tape.py
        for t in self.tapes: t.share(self.tapes[0])

    def obs(self):
        return np.concatenate([e.obs() for e in self.envs])

    def step(self, a):
        who = self.tapes + self.envs[len(self.tapes):]
        out = list(self.pool.map(lambda x: x[0].step(a[x[1]:x[2]]), zip(who, self.cut, self.cut[1:])))
        return tuple(np.concatenate([o[k] for o in out]) for k in range(3)) + (None,)

    def reset(self, idx):
        for e, i, j in zip(self.envs, self.cut, self.cut[1:]):
            e.reset(idx[(idx >= i) & (idx < j)] - i)
        for t, i, j in zip(self.tapes, self.cut, self.cut[1:]): t.begin(idx[(idx >= i) & (idx < j)] - i)
