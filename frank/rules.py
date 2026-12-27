"""Does Frank follow real life? Looks at every moment of real tries, not at the score.

  python -m frank.rules brain.pt 7          25 tries of lesson 7

touch     nothing moves unless he touches it, or something he moved touches it, or it's falling
jump      nothing teleports: nothing goes further in one physics step than it could
through   nothing goes deep into something else, and the blade never passes through food without cutting it
float     nothing hangs in the air
stays     cut food stays cut, cooked food stays cooked
"""
import collections, json, sys
import numpy as np
import mujoco

DEEP, FAST, STILL, FEET = .012, 12., .05, .025     # his feet are soft, they press about 9 mm into the floor when he pushes off
#          # metres, m/s, m/s


class Watch:
    """follows one env and writes down anything that couldn't happen in a real kitchen"""
    def __init__(self, env, only=None):
        self.e, m = env, env.m; self.m, self.d = m, mujoco.MjData(m); self.found = []; self.only = range(env.n) if only is None else only
        top = lambda b: b if m.body_parentid[b] == 0 else top(m.body_parentid[b])
        self.root = np.array([top(b) if b else 0 for b in range(m.nbody)]); self.me = m.body("frank").id
        self.loose = [b for b in range(1, m.nbody) if self.root[b] == b and b != self.me and m.body_jntnum[b] and m.jnt_type[m.body_jntadr[b]] == 0]
        self.swing = [b for b in range(1, m.nbody) if self.root[b] == b and b != self.me and b not in self.loose and m.body_jntnum[b]]
        self.was = {}; self.last = {}; self.free = collections.Counter(); self.knife = m.body("knife").id if getattr(env, "cutting", None) else None
        self.cuts = env.broken().copy() if self.knife else None; self.cooked = env.fd.patty.copy() if hasattr(env, "fd") else None; self.pass_ = {}

    def name(self, b): return self.m.body(b).name

    def add(self, i, rule, what): self.found.append(dict(who=int(i), t=round(float(self.e.t[i] * .04), 2), rule=rule, what=what))

    def step(self, reset=()):
        """after every env.step. reset = the ones that just started over"""
        e, m, d = self.e, self.m, self.d
        for i in self.only:
            if i in reset: self.was.pop(i, None); self.pass_.pop(i, None); self.forget(i); continue
            for s in e.frames[i][1::2]:
                mujoco.mj_setState(m, d, s, mujoco.mjtState.mjSTATE_FULLPHYSICS)
                if self.knife: d.eq_active[:] = e.blade.on[i] > .5
                mujoco.mj_forward(m, d); links, sup = collections.defaultdict(set), set()
                for c in range(d.ncon):
                    k = d.contact[c]; a, b = self.root[m.geom_bodyid[k.geom1]], self.root[m.geom_bodyid[k.geom2]]
                    links[a].add(b); links[b].add(a)
                    if k.dist < -(FEET if 0 in (a, b) and self.me in (a, b) else DEEP) and a != b: self.add(i, "through", f"{self.name(a) or 'room'} {1000 * -k.dist:.0f} mm into {self.name(b) or 'room'}")
                for q in range(m.neq):
                    if d.eq_active[q]: a, b = m.eq_obj1id[q], m.eq_obj2id[q]; links[a].add(b); links[b].add(a)
                touched, todo = {self.me}, [self.me]
                while todo:
                    for y in links[todo.pop()]:
                        if y and y not in touched: touched.add(y); todo.append(y)
                pos = d.xpos.copy(); ang = d.qpos.copy(); old = self.was.get(i)
                if old is not None:
                    for b in self.loose:
                        v = np.linalg.norm(pos[b] - old[0][b]) / .01
                        if v > FAST: self.add(i, "jump", f"{self.name(b)} at {v:.0f} m/s")
                        if b not in touched and e.t[i] - self.last.get(i, -99) > 12 and v > .1 and old[2][b] < STILL and pos[b][2] >= old[0][b][2] - .0005 and not links[b] - {0}: self.add(i, "touch", f"{self.name(b)} started moving by itself")
                        self.free[i, b] = self.free[i, b] + 1 if not links[b] and v < .05 else 0
                        if self.free[i, b] == 15: self.add(i, "float", f"{self.name(b)} hangs in the air")
                    for b in self.swing:
                        j = m.body_jntadr[b] + m.body_jntnum[b] - 1; a = m.jnt_qposadr[j]
                        if m.jnt_stiffness[j] == 0 and b not in touched and abs(ang[a] - old[1][a]) > .01 and abs(d.qvel[m.jnt_dofadr[j]]) > abs(old[3][m.jnt_dofadr[j]]) + .2: self.add(i, "touch", f"{self.name(b)} started moving by itself")
                    vel = np.linalg.norm(pos - old[0], axis=1) / .01
                else: vel = np.zeros(m.nbody)
                self.was[i] = pos, ang, vel, d.qvel.copy()
            if self.knife: self.blade(i)
        if self.knife:
            now = e.broken()
            for i in np.flatnonzero((now & ~self.cuts).any(1)): self.last[i] = int(e.t[i])       # a fresh slice tips over by itself, that's real
            for i in self.only:
                if i not in reset and (self.cuts[i] & ~now[i]).any(): self.add(i, "stays", "cut food went back together")
            self.cuts = now.copy()
        if self.cooked is not None:
            now = e.fd.patty.copy()
            for i in self.only:
                if i not in reset and (now[i] < self.cooked[i] - 1e-6).any(): self.add(i, "stays", "cooked food got raw again")
            self.cooked = now

    def forget(self, i):
        for k in [k for k in self.free if k[0] == i]: del self.free[k]

    def blade(self, i):
        """the blade came down through food: it has to have made a cut"""
        e = self.e; q = e.qpos[i]; K = len(e.half); p = q[23:23 + 7 * K].reshape(K, 7); a = q[22]; x = -1.0 + q[21]
        ax = 1 - 2 * (p[:, 5] ** 2 + p[:, 6] ** 2) * 0; reach = 1.0 - p[:, 1]
        edge = e.m.body("knife").pos[2] - .008 + reach * np.tan(a); inside = (np.abs(p[:, 0] - x) < e.half - .002) & (reach > .03) & (reach < .34) & (p[:, 2] > .37)
        r = np.array([c[0] for c in __import__("frank.cooking", fromlist=["x"]).CUTS[e.cutting]])
        deep = inside & (edge < p[:, 2] - .5 * r); up = edge > p[:, 2] + .8 * r; n = int(e.broken()[i].sum())
        st = self.pass_.get(i, dict(up=False, cuts=n))
        if (inside & up).any(): st = dict(up=True, cuts=n)
        if deep.any() and st["up"]:
            if n == st["cuts"]: self.add(i, "through", f"blade went through {e.cutting} piece {int(np.flatnonzero(deep)[0])} without cutting it")
            st = dict(up=False, cuts=n)
        self.pass_[i] = st


def check(brain, lesson, n=8, seed=0, seconds=None, food=None, practice=0.):
    import torch
    from .env import Env
    from .lessons import BY_ID
    e = Env(n, lesson, seconds or BY_ID[lesson].get("seconds", 10), seed=seed, threads=2, **({"food": food} if food else {}), practice=practice)
    w = Watch(e); al = np.ones(n, bool)
    for _ in range(e.T):
        with torch.no_grad(): a = brain.dist(torch.from_numpy(e.obs())).mean.numpy()
        _, f, t, _ = e.step(a); w.only = np.flatnonzero(al); w.step(); al &= ~(f | t)
        if not al.any(): break
    return w.found


if __name__ == "__main__":
    import torch
    from .brain import Brain, grow
    from .env import OBS, ACT, CHOP
    torch.set_num_threads(1); ck = torch.load(sys.argv[1], weights_only=True); b = Brain(OBS, ACT); grow(ck, b); b.load_state_dict(ck["brain"]); L = int(sys.argv[2])
    for f in CHOP if L == 7 else [None]:
        r = check(b, L, 8, food=f); c = collections.Counter((x["rule"], x["what"].split(" mm")[0] if x["rule"] != "through" else x["what"].split(" ", 1)[0] + " " + x["what"].split("into")[-1]) for x in r)
        print("lesson", L, f or "", "tries with a problem:", len({x["who"] for x in r}), "of 8", dict(c.most_common(8)), flush=True)
