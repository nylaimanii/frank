"""Does Frank follow real life? Looks at every moment of real tries, not at the score.

  python -m frank.rules brain.pt 7          8 tries of each food of lesson 7

touch     nothing moves unless he touches it, or something he moved touches it, or it's falling
jump      nothing teleports: nothing goes further in one physics step than it could
through   nothing goes deep into something else, and the blade never passes through food without cutting it
float     nothing hangs in the air
stays     cut food stays cut, cooked food stays cooked
"""
import collections, json, sys
import numpy as np
import mujoco

DEEP, FAST, STILL, FEET, LOOK = .012, 12., .05, .025, 3     # metres, m/s, m/s, metres. his feet are soft, they press about 9 mm into the floor when he pushes off. LOOK = 3 moments of .01 s, one picture of the video: a shorter dent can't be seen


class Watch:
    """follows one env and writes down anything that couldn't happen in a real kitchen"""
    def __init__(self, env, only=None):
        self.e, m = env, env.m; self.m, self.d = m, mujoco.MjData(m); self.found = []; self.only = range(env.n) if only is None else only
        top = lambda b: b if m.body_parentid[b] == 0 else top(m.body_parentid[b])
        self.root = np.array([top(b) if b else 0 for b in range(m.nbody)]); self.me = m.body("frank").id
        self.loose = [b for b in range(1, m.nbody) if self.root[b] == b and b != self.me and m.body_jntnum[b] and m.jnt_type[m.body_jntadr[b]] == 0]
        self.loose = [b for b in self.loose if m.geom_contype[m.geom_bodyid == b].any() or m.geom_conaffinity[m.geom_bodyid == b].any()]      # what isn't in the kitchen anymore only keeps its numbers, see objects.scene
        self.swing = [b for b in range(1, m.nbody) if self.root[b] == b and b != self.me and b not in self.loose and m.body_jntnum[b]]
        self.was = {}; self.last = {}; self.free = collections.Counter(); self.rest = collections.defaultdict(int); self.lately = {}; self.knife = m.body("knife").id if getattr(env, "cutting", None) else None
        self.cuts = env.broken().copy() if self.knife else None; self.cooked = env.fd.patty.copy() if hasattr(env, "fd") else None; self.pass_ = {}; self.deep = {}; self.spare = mujoco.MjData(m); self.tail = {}; self.by = collections.Counter(); self.tip = [g for g in range(m.ngeom) if m.body(m.geom_bodyid[g]).name == 'tongue_tip']

    def name(self, b): return self.m.body(b).name

    def part(self, g): return self.m.body(self.m.geom_bodyid[g]).name or "room"

    def add(self, i, rule, what): self.found.append(dict(who=int(i), t=round(float(self.e.t[i] * .04), 2), rule=rule, what=what))

    def step(self, reset=()):
        """after every env.step. reset = the ones that just started over"""
        e, m, d = self.e, self.m, self.d
        for i in self.only:
            if i in reset: self.was.pop(i, None); self.pass_.pop(i, None); self.deep.pop(i, None); self.tail.pop(i, None); self.forget(i); continue
            for u, s in enumerate(e.frames[i][1::2]):
                mujoco.mj_setState(m, d, s, mujoco.mjtState.mjSTATE_FULLPHYSICS)
                if self.knife: d.eq_active[:] = e.blade.on[i] > .5
                mujoco.mj_forward(m, d); links, deep = collections.defaultdict(set), {}
                for c in range(d.ncon):
                    k = d.contact[c]; a, b = self.root[m.geom_bodyid[k.geom1]], self.root[m.geom_bodyid[k.geom2]]
                    links[a].add(b); links[b].add(a)
                    if k.dist < -(FEET if 0 in (a, b) and self.me in (a, b) else DEEP) and a != b: q = self.part(k.geom1), self.part(k.geom2); deep[q] = max(deep.get(q, 0), -k.dist)
                old_deep = self.deep.get(i, {}); self.deep[i] = {q: (old_deep.get(q, (0, 0))[0] + 1, max(v, old_deep.get(q, (0, 0))[1])) for q, v in deep.items()}
                for q, (c, v) in self.deep[i].items():
                    if c == LOOK: self.add(i, "through", f"{q[0]} {1000 * v:.0f} mm into {q[1]}")
                for q in range(m.neq):
                    if d.eq_active[q]: a, b = m.eq_obj1id[q], m.eq_obj2id[q]; links[a].add(b); links[b].add(a)
                past = self.lately.setdefault(i, []); past.append({k: set(v) for k, v in links.items()}); del past[:-3]          # a bump goes on through the next thing within milliseconds, and by the time we look they don't touch anymore. so touches from the last .02 s count too (agent B found it: tongue, lettuce, pickle, bottle, tomato)
                near = collections.defaultdict(set)
                for q in past:
                    for k, v in q.items(): near[k] |= v
                touched, todo = {self.me}, [self.me]
                if self.knife:          # the blade pushes food with forces, not with touch points. what's right beside it is being pushed
                    B = e.blade; K = len(e.half); lr = np.minimum(*B.past(B.foods.index(e.cutting), d.qpos[23:23 + 7 * K].reshape(K, 7), -1.0 + d.qpos[21], d.qpos[22]))
                    for z in np.flatnonzero(lr > -.012): q = m.body(f"{e.cutting}_{z}").id; touched.add(q); todo.append(q)
                while todo:
                    for y in near[todo.pop()]:
                        if y and y not in touched: touched.add(y); todo.append(y)
                pos = d.xpos.copy(); ang = d.qpos.copy(); old = self.was.get(i)
                if old is not None:
                    for b in self.loose:
                        v = np.linalg.norm(pos[b] - old[0][b]) / .01
                        if v > FAST: self.add(i, "jump", f"{self.name(b)} at {v:.0f} m/s")
                        if b not in touched and e.t[i] - self.last.get(i, -99) > 12 and v > .1 and self.rest[i, b] >= 20 and pos[b][2] >= old[0][b][2] - .0005 and not links[b] - {0} and not self.licked(b) and not self.bumped(i, u, b, touched): self.add(i, "touch", f"{self.name(b)} started moving by itself")
                        self.rest[i, b] = self.rest[i, b] + 1 if v < STILL else 0          # still for .2 s, not only for one moment: a slice that lands on its edge rocks, nearly stops and then tips over flat, that's real (agent B found it)
                        self.free[i, b] = self.free[i, b] + 1 if not links[b] and v < .05 else 0
                        if self.free[i, b] == 15: self.add(i, "float", f"{self.name(b)} hangs in the air")
                    for b in self.swing:
                        j = m.body_jntadr[b] + m.body_jntnum[b] - 1; a = m.jnt_qposadr[j]
                        lo, hi = m.jnt_range[j]; w = d.qvel[m.jnt_dofadr[j]]; stop = m.jnt_limited[j] and (min(ang[a], old[1][a]) < lo and w > 0 or max(ang[a], old[1][a]) > hi and w < 0)      # turned past its end stop, the stop pushes it back
                        if m.jnt_stiffness[j] == 0 and b not in touched and not stop and abs(ang[a] - old[1][a]) > .01 and abs(d.qvel[m.jnt_dofadr[j]]) > abs(old[3][m.jnt_dofadr[j]]) + .2 and not self.bumped(i, u, b, touched): self.add(i, "touch", f"{self.name(b)} started moving by itself")
                    vel = np.linalg.norm(pos - old[0], axis=1) / .01
                else: vel = np.zeros(m.nbody)
                self.was[i] = pos, ang, vel, d.qvel.copy()
                if self.knife: self.blade(i, ang, ang[22])
            self.tail[i] = [s.copy() for s in e.frames[i][-4:]]      # a knock at the very end only shows in the next step
        if self.knife:
            now = e.broken()
            for i, w in np.argwhere(now & ~self.cuts): self.last[i] = self.last[i, w] = int(e.t[i])       # a fresh slice tips over by itself, that's real
            for i in self.only:
                if i not in reset and (self.cuts[i] & ~now[i]).any(): self.add(i, "stays", "cut food went back together")
            self.cuts = now.copy()
        if self.cooked is not None:
            now = e.fd.patty.copy()
            for i in self.only:
                if i not in reset and (now[i] < self.cooked[i] - 1e-6).any(): self.add(i, "stays", "cooked food got raw again")
            self.cooked = now

    def bumped(self, i, u, b, touched):
        """a knock can be shorter than the moments we look at, so look at the ones in between too. a shaker that is already flying can knock something as well"""
        m, D = self.m, self.spare; F = [*self.tail.get(i, []), *self.e.frames[i]]; end = len(F) - 6 + 2 * u; ok = set(touched) | {self.me}
        for s in F[max(0, end - 6):end]:
            mujoco.mj_setState(m, D, s, mujoco.mjtState.mjSTATE_FULLPHYSICS)
            if self.knife: D.eq_active[:] = self.e.blade.on[i] > .5
            mujoco.mj_forward(m, D)
            for c in range(D.ncon):
                a, z = self.root[m.geom_bodyid[D.contact[c].geom1]], self.root[m.geom_bodyid[D.contact[c].geom2]]
                o = z if a == b else a if z == b else 0
                if o and (o in ok or o in self.loose and np.linalg.norm(D.qvel[m.body_dofadr[o]:m.body_dofadr[o] + 3]) > .1): self.by.update([(self.name(b), self.part(D.contact[c].geom2 if a == b else D.contact[c].geom1))]); return True
        return False

    def licked(self, b):
        """is his tongue on it right now? his pull works a few mm away too, without a touch point"""
        return any(mujoco.mj_geomDistance(self.m, self.d, t, g, .02, None) < .012 for t in self.tip for g in np.flatnonzero(self.m.geom_bodyid == b) if self.m.geom_contype[g] or self.m.geom_conaffinity[g])

    def forget(self, i):
        for k in [k for k in self.free if k[0] == i]: del self.free[k]
        for k in [k for k in self.rest if k[0] == i]: del self.rest[k]
        self.lately.pop(i, None)

    def blade(self, i, pos, a):
        """the blade is inside food that isn't cut there, for longer than a blink. measured with the real tilted shape, slices next to a fresh cut are left out"""
        e = self.e; B = e.blade; f = B.foods.index(e.cutting); K = len(e.half); P = pos[23:23 + 7 * K].reshape(K, 7); cut = e.broken()[i]
        left, right = B.past(f, P, -1.0 + pos[21], a); deep = np.minimum(left, right) + .0025
        if hasattr(B, 'section'): deep = np.minimum(deep, B.section(f, P, -1.0 + pos[21], a)[0])      # the shortest way out, sideways or up. a dent in soft skin isn't going through
        for z in range(K):
            if any(0 <= w < K - 1 and cut[w] and e.t[i] - self.last.get((i, w), -99) < 8 for w in (z - 1, z)): deep[z] = 0
        if B.phase[i, f] in (2, 3): k = int(B.seam[i, f]); deep[max(0, k):k + 2] = 0        # sawing right there
        z = int(deep.argmax()); n = self.pass_.get(i, 0) + 1 if deep[z] > .013 else 0; self.pass_[i] = n
        if n == 6: self.add(i, "through", f"blade {1000 * deep[z]:.0f} mm into {e.cutting} that isn't cut there")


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


def honest(brain, lesson, n=200, seed=0, small=None):
    """a quiz where a try only counts if nothing in it broke a real life rule. (passed, passed and real, what went wrong)"""
    import torch
    from .env import Env, CHOP
    from .lessons import BY_ID
    foods = list(CHOP) if lesson == 7 else [None]; won = real = total = 0; bad = []
    for k, f in enumerate(foods):
        m = -(-n // len(foods)); e = Env(m, lesson, BY_ID[lesson].get("seconds", 10), seed=seed + k, threads=2, **({"food": f} if f else {}), **({"small": small} if small else {})); w = Watch(e); al = np.ones(m, bool); ok = ~al
        if hasattr(brain, "enter"): brain.enter(e)
        for _ in range(e.T):
            with torch.no_grad(): a = brain.dist(torch.from_numpy(e.obs())).mean.numpy()
            _, x, t, _ = e.step(a); w.only = np.flatnonzero(al); w.step(); g = e.good(); ok |= al & g & ~x; al &= ~(x | t | g)
            if not al.any(): break
        cheat = {x["who"] for x in w.found}; won += ok.sum(); real += sum(ok[i] and i not in cheat for i in range(m)); total += m
        bad += [dict(x, food=f, passed=bool(ok[x["who"]])) for x in w.found]
    return won / total, real / total, bad


if __name__ == "__main__":
    import torch
    from .brain import Brain, grow
    from .env import OBS, ACT, CHOP
    torch.set_num_threads(1); ck = torch.load(sys.argv[1], weights_only=True); b = Brain(OBS, ACT); grow(ck, b); b.load_state_dict(ck["brain"]); L = int(sys.argv[2])
    for f in CHOP if L == 7 else [None]:
        r = check(b, L, 8, food=f); c = collections.Counter((x["rule"], x["what"].split(" mm")[0] if x["rule"] != "through" else x["what"].split(" ", 1)[0] + " " + x["what"].split("into")[-1]) for x in r)
        print("lesson", L, f or "", "tries with a problem:", len({x["who"] for x in r}), "of 8", dict(c.most_common(8)), flush=True)
