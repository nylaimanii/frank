"""Many Franks practising at once. Vectorised, runs on normal CPU cores."""
import os
import numpy as np
import mujoco
from mujoco import rollout
from .body import build_model, BOUNDS, STATIONS, JOINTS

FULL = mujoco.mjtState.mjSTATE_FULLPHYSICS
SKIP = 8            # physics steps per decision (0.005 * 8 = 25 decisions a second)
DT = 0.005 * SKIP
OBS = 53
ACT = len(JOINTS)
REACH = 0.24


def quat_axes(q):
    w, x, y, z = q.T
    fwd = np.stack([1 - 2 * (y * y + z * z), 2 * (x * y + w * z), 2 * (x * z - w * y)], 1)
    left = np.stack([2 * (x * y - w * z), 1 - 2 * (x * x + z * z), 2 * (y * z + w * x)], 1)
    up = np.stack([2 * (x * z + w * y), 2 * (y * z - w * x), 1 - 2 * (x * x + y * y)], 1)
    return fwd, left, up


class FrankEnv:
    def __init__(self, n=256, lesson=1, seconds=10, seed=0, threads=None, film=False):
        self.m = build_model(edge=film)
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
        rng = self.m.jnt_range[1:]
        self.lo, self.hi = rng[:, 0] * .85, rng[:, 1] * .85
        self.s = np.repeat(s[None], n, 0)
        self.a = np.zeros((n, ACT))
        self.t = np.zeros(n, int)
        self.target = np.zeros((n, 2))
        self.got = np.zeros(n, int)
        self.calm = np.zeros(n)
        self.last_station = np.full(n, -1)
        self.reset(np.arange(n))

    # state layout: time, qpos(19), qvel(18), ...
    @property
    def qpos(self): return self.s[:, 1:20]
    @property
    def qvel(self): return self.s[:, 20:38]

    def new_target(self, i):
        k = len(i)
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
        self.new_target(i)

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
            q[:, 7:], v[:, 6:] * .08, self.a,
            np.stack([tf, tl, np.minimum(dist[:, 0], 1.5)], 1),
            q[:, 0:1] / 2.6, q[:, 1:2], h,
        ], 1).astype(np.float32)

    def step(self, act):
        act = np.clip(act, -1, 1)
        prev = self.a
        ctrl = np.where(act >= 0, act * self.hi, -act * self.lo)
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
        jerk = ((act - prev) ** 2).mean(1)
        # calm: 1 = expert chef, 0 = losing it
        c = np.exp(-(1.6 * jerk + .035 * (v[:, 3:6] ** 2).sum(1) + 1.2 * np.maximum(0, .9 - u[:, 2])))
        self.calm = .97 * self.calm + .03 * c
        speed = np.clip((d0 - d1) / DT, -1.2, 1.2)
        lr = ((act[:, [0, 2, 3]] - act[:, [6, 8, 9]]) ** 2).mean(1)
        # Calm only pays once he's really moving. Pay for it too early and he learns
        # that standing still like a statue is the calmest thing a frog can do.
        w = {1: .0, 2: .25}.get(self.lesson, .5)
        r = 4.0 * speed + .3 * face * (speed > .05) + .1 * u[:, 2] - .15 + w * c * np.clip(speed * 4, 0, 1)
        r -= (.02 + .08 * w) * jerk + .02 * lr + .0006 * (v[:, 6:] ** 2).mean(1)
        hit = (d1 < REACH) & (u[:, 2] > .5)
        # right thing = big reward, and it grows when he does it back to back
        r += hit * (12 + 4 * np.minimum(self.got, 4))
        flipped = u[:, 2] < .1
        out = ((q[:, 0] < BOUNDS["x"][0]) | (q[:, 0] > BOUNDS["x"][1]) |
               (q[:, 1] < BOUNDS["y"][0]) | (q[:, 1] > BOUNDS["y"][1]))
        r -= 6 * flipped + (4 if self.lesson == 1 else 10) * out
        self.got += hit
        if hit.any():
            self.new_target(np.flatnonzero(hit))
        fail = out | flipped | bad
        timeout = self.t >= self.T
        info = dict(hit=hit, flipped=flipped, out=out, calm=c, up=u[:, 2], speed=speed, bad=bad)
        return r * .1, fail, timeout, info
