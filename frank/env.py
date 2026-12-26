"""Many Franks practising at once. Vectorised, runs on normal CPU cores."""
import os
import numpy as np
import mujoco
from mujoco import rollout
from .body import build_model, BOUNDS, STATIONS, JOINTS, FOOD, GAME, MOUTH, TIP, TONGUE_OUT

FULL = mujoco.mjtState.mjSTATE_FULLPHYSICS
SKIP = 8            # physics steps per decision (0.005 * 8 = 25 decisions a second)
DT = 0.005 * SKIP
LEGS = len(JOINTS)
ACT = LEGS + 5      # + tongue aim, tongue out, tongue sticky, left hand sticky, right hand sticky
OBS = 53 + 24       # the first 53 never move, so an old brain can be grown (see brain.grow)
REACH = 0.24


def quat_axes(q):
    w, x, y, z = q.T
    fwd = np.stack([1 - 2 * (y * y + z * z), 2 * (x * y + w * z), 2 * (x * z - w * y)], 1)
    left = np.stack([2 * (x * y - w * z), 1 - 2 * (x * x + z * z), 2 * (y * z + w * x)], 1)
    up = np.stack([2 * (x * z + w * y), 2 * (y * z - w * x), 1 - 2 * (x * x + y * y)], 1)
    return fwd, left, up


def turn(q, p):
    """rotate vectors p by quaternions q"""
    t = 2 * np.cross(q[:, 1:], p)
    return p + q[:, :1] * t + np.cross(q[:, 1:], t)


def unturn(q, p):
    return turn(q * np.array([1, -1, -1, -1]), p)


class FrankEnv:
    """practice = share of tries that start with food right in front of him. Only the trainer uses it:
    tests and recordings always start from scratch."""
    def __init__(self, n=256, lesson=1, seconds=10, seed=0, threads=None, film=False, practice=0.):
        self.food = GAME if lesson == 4 else []
        self.practice = practice
        self.m = build_model(edge=film, food=self.food)
        self.nq, self.nv = self.m.nq, self.m.nv
        self.n, self.lesson, self.film = n, lesson, film
        self.T = int(seconds / DT)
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
        k = len(self.food)
        self.item = np.zeros(n, int)                 # which food he's after
        self.held = np.zeros(n)                      # how many decisions in a row it's been stuck to his tongue
        self.safe = np.zeros(n)                      # ...and pulled all the way in
        self.stuck_once = np.zeros(n, bool)
        self.best_in = np.zeros(n)                   # closest he's pulled it to his mouth so far
        self.bonus = np.zeros(n)
        self.eased = np.zeros(n, bool)               # did this try start close to the goal, for practice
        self.kind = np.array([["sphere", "cylinder", "box"].index(FOOD[f]["type"]) for f in self.food], int)
        self.size = np.array([(FOOD[f]["size"] + (0, 0))[:3] for f in self.food]).reshape(k, 3)
        self.tall = np.array([FOOD[f]["size"][-1] for f in self.food])
        self.reset(np.arange(n))

    # state layout: time, qpos(nq), qvel(nv), act. Frank: qpos 0-20 (root 7, legs 12, tongue aim, tongue out), qvel 0-19
    @property
    def qpos(self): return self.s[:, 1:1 + self.nq]
    @property
    def qvel(self): return self.s[:, 1 + self.nq:1 + self.nq + self.nv]
    @property
    def sticky(self): return self.s[:, 1 + self.nq + self.nv]

    def food_pos(self):
        return self.qpos[:, 21:].reshape(self.n, len(self.food), 7)

    def tongue(self):
        """mouth and tongue tip, in the room"""
        q = self.qpos
        mouth = q[:, :3] + turn(q[:, 3:7], np.repeat(np.array([MOUTH]), self.n, 0))
        way = np.stack([np.cos(q[:, 19]), 0 * q[:, 19], -np.sin(q[:, 19])], 1)
        return mouth, mouth + turn(q[:, 3:7], way) * q[:, 20:21]

    def chase(self):
        """everything about the food he's after: position, gap from tongue tip to its surface, distance to mouth"""
        i = np.arange(self.n)
        f = self.food_pos()[i, self.item]
        mouth, tip = self.tongue()
        p = unturn(f[:, 3:7], tip - f[:, :3])
        s, kind = self.size[self.item], self.kind[self.item]
        ball = np.linalg.norm(p, axis=1) - s[:, 0]
        e = np.stack([np.hypot(p[:, 0], p[:, 1]) - s[:, 0], np.abs(p[:, 2]) - s[:, 1]], 1)
        disc = np.linalg.norm(np.maximum(e, 0), axis=1) + np.minimum(e.max(1), 0)
        e = np.abs(p) - s
        box = np.linalg.norm(np.maximum(e, 0), axis=1) + np.minimum(e.max(1), 0)
        gap = np.choose(kind, [ball, disc, box]) - TIP
        return f, mouth, tip, gap, np.linalg.norm(f[:, :3] - mouth, axis=1)

    def new_target(self, i):
        k = len(i)
        if self.food:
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
        self.s[i] = self.s0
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
        if self.food:
            self.scatter(i, yaw)
        self.new_target(i)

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
            self.see_food(),
        ], 1).astype(np.float32)

    def see_food(self):
        o = np.zeros((self.n, 14))
        if self.food:
            f, mouth, tip, gap, _ = self.chase()
            q = self.qpos[:, 3:7]
            fv = self.qvel[:, 20:].reshape(self.n, len(self.food), 6)[np.arange(self.n), self.item, :3]
            o[:, 0:3] = np.clip(unturn(q, f[:, :3] - mouth), -1, 1) * 2
            o[:, 3:6] = np.clip(unturn(q, f[:, :3] - tip), -.5, .5) * 4
            o[:, 6] = np.clip(gap, -.1, .5) * 4
            o[:, 7] = np.minimum(self.held, 5) / 5
            o[:, 8:11] = np.clip(unturn(q, fv - self.qvel[:, :3]), -2, 2) * .5
            o[:, 11:14] = self.size[self.item] * 10
        return o

    def step(self, act):
        act = np.clip(act, -1, 1)
        prev = self.a
        legs = act[:, :LEGS]
        ctrl = np.concatenate([np.where(legs >= 0, legs * self.hi, -legs * self.lo),
                               .75 + np.where(act[:, 12:13] >= 0, act[:, 12:13] * .55, act[:, 12:13] * 1.25),
                               np.maximum(act[:, 13:14], 0) * TONGUE_OUT, np.maximum(act[:, 14:], 0)], 1)
        if self.food:
            phi0 = self.closeness()
        d0 = np.linalg.norm(self.target - self.qpos[:, :2], axis=1)
        st, _ = self.ro.rollout(self.m, self.ds, self.s, np.repeat(ctrl[:, None], SKIP, 1))
        self.frames = st
        self.s = st[:, -1].copy()
        self.a = act
        self.t += 1
        bad = ~np.isfinite(self.s).all(1)
        if bad.any():
            self.s[bad] = self.s0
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
        if self.food:
            hit, extra = self.grab(act, prev, d0, d1, phi0, u)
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
        if hit.any():
            self.new_target(np.flatnonzero(hit))
        if self.food:
            # food rolls. follow it, and give up on it if it leaves the kitchen
            self.target[:] = self.food_pos()[np.arange(self.n), self.item, :2]
            lost = ((np.abs(self.target[:, 0]) > 2.7) | (self.target[:, 1] < BOUNDS["y"][0] - .1)) & ~hit
            if lost.any():
                self.new_target(np.flatnonzero(lost))
        fail = out | flipped | bad
        timeout = self.t >= self.T
        info = dict(hit=hit, flipped=flipped, out=out, calm=c, up=u[:, 2], speed=speed, bad=bad)
        return r * .1, fail, timeout, info

    def closeness(self):
        """How well placed he is to tongue the food. Standing ON it is bad: he can't reach under himself.
        He learned to stand on the spot in lesson 3, so without this he just parks his belly on the food."""
        q = self.qpos
        _, _, _, gap, _ = self.chase()
        d = self.food_pos()[np.arange(self.n), self.item, :2] - q[:, :2]
        dist = np.linalg.norm(d, axis=1)
        f, _, _ = quat_axes(q[:, 3:7])
        off = np.abs(np.arctan2(f[:, 0] * d[:, 1] - f[:, 1] * d[:, 0], (f[:, :2] * d).sum(1)))
        return -100 * np.abs(dist - .42) - 12 * np.minimum(off, 1.5) * np.exp(-(dist / .7) ** 2) - 60 * np.minimum(gap, .5)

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


class Classroom:
    """Most frogs practise today's lesson, a few keep reviewing old ones. Without the review he forgets:
    after 20 minutes of the grabbing game, "where everything is" fell from 89% to 34%."""
    REVIEW = {4: [3], 5: [3, 4], 6: [3, 4]}

    def __init__(self, n, lesson, seconds, share=.2, tape=None, **kw):
        old = self.REVIEW.get(lesson, [3, 4] if lesson > 6 else [])
        each = int(n * share / len(old)) if old else 0
        self.envs = [FrankEnv(n - each * len(old), lesson, seconds, **kw)] + [FrankEnv(each, l, 10, **kw) for l in old]
        self.n, self.main = n, n - each * len(old)       # the first `main` frogs do today's lesson
        self.cut = np.cumsum([0] + [e.n for e in self.envs])
        for e in self.envs:                               # so they don't all run out of time together
            e.t[:] = e.rng.integers(0, e.T, e.n)
        self.tape = tape and tape(self.envs[0], lesson)   # saves real practice tries, see tape.py

    def obs(self):
        return np.concatenate([e.obs() for e in self.envs])

    def step(self, a):
        out = [(self.tape if self.tape and e is self.envs[0] else e).step(a[i:j]) for e, i, j in zip(self.envs, self.cut, self.cut[1:])]
        return tuple(np.concatenate([o[k] for o in out]) for k in range(3)) + (None,)

    def reset(self, idx):
        for e, i, j in zip(self.envs, self.cut, self.cut[1:]):
            e.reset(idx[(idx >= i) & (idx < j)] - i)
        if self.tape: self.tape.begin(idx[idx < self.main])
