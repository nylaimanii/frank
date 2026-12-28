"""Everything Frank uses after the grabbing game, as real physics. Made for a tongue and weak frog hands.

    from frank import objects
    m = objects.build(["fridge", "tomato", "cheese"])           Frank and the kitchen, with these in it
    m = objects.build(["board", "tomato"], cut=["tomato"])      the tomato is made of slices, held together until the blade goes through
    at = objects.Index(m)                                       where each thing lives in qpos and qvel

Sizes, weights and starting spots are in cooking.py. `python -m unittest tests.test_objects` tries every one alone.
Built on body.build_xml, so Frank is always the same Frank.
"""
import numpy as np
import mujoco
from . import body
from . import cooking as C
from .cooking import TOP, BOARD_Z, LANE, ITEMS, HINGES, CUTS

JAR, JAR_TOP = (-.35, .74), .125        # where the loose jar stands and how tall it is
LID = dict(size=(.070, .007), pos=(*JAR, TOP + JAR_TOP + .008))
COUNTER = ((.5, .985, TOP / 2), (2.25, .35, TOP / 2))

SOLID = 'contype="2" conaffinity="1"'   # touches Frank and food, but not other solid things (a door can sit in its frame)
_j = lambda v: " ".join(f"{x:.4f}" for x in np.atleast_1d(v))


def _hinge(name, joint, geoms, more=""):
    h = HINGES[name]
    return f'<body name="{name}" pos="{_j(h["at"])}">{more}<joint name="{name}" axis="{_j(h["axis"])}" range="{_j(h["range"])}" limited="true" {joint}/>{geoms}</body>'


def _box(pos, size, extra="", quat=(1, 0, 0, 0)):
    return f'<geom type="box" pos="{_j(pos)}" size="{_j(size)}" quat="{_j(quat)}" {extra}/>'


def _solid(*names):
    return "".join(_box(b[0], b[1], SOLID, b[2] if len(b) > 2 else (1, 0, 0, 0)) for n in names for b in C.FIXED[n])


# ---- lesson 5
def fridge():
    """Door hinged on the left. Stick to the handle or the door itself and pull. It stays where he leaves it."""
    return _solid("fridge") + _hinge("fridge_door", 'damping=".03" frictionloss=".05" armature=".002"',
        _box((.31, 0, .345), (.31, .035, .31), f'mass=".22" {SOLID}') +
        f'<geom name="fridge_handle" type="capsule" fromto=".54 -.055 .22 .54 -.055 .47" size=".014" mass=".03" friction="1.4 .02 .001" {SOLID}/>')


def jar():
    """A loose jar. He can pull the lid off, or tip the whole thing over so the pickles roll out."""
    wall = "".join(_box(p, s, 'mass=".005"', q) for p, s, q in C._ring(0, 0, .066, .056, .057, n=8))              # few walls on purpose, they're slow
    lid = LID
    return (f'<body name="jar" pos="{_j((*JAR, TOP))}"><freejoint name="jar"/><geom type="cylinder" pos="0 0 .006" size=".060 .006" mass=".16" condim="4"/>{wall}</body>'
            f'<body name="jar_lid" pos="{_j(lid["pos"])}"><freejoint name="jar_lid"/><geom name="jar_lid" type="cylinder" size="{_j(lid["size"])}" mass=".023" condim="6" friction="1 .01 .004"/>'
            f'<geom type="cylinder" pos="0 0 -.0095" size=".050 .0025" mass=".007"/></body>')      # fits inside the rim, so a bump doesn\'t slide it off


# ---- lesson 6
def stove():
    """The knob has a lever that points right when it's off. Push it down with a hand, or stick to it and pull down."""
    return _solid("stove", "pan") + _hinge("knob", 'damping=".004" frictionloss=".012" armature=".0004"',
        f'<geom type="cylinder" quat=".7071 .7071 0 0" size=".034 .014" mass=".012" {SOLID}/>'
        f'<geom name="knob_lever" type="box" pos=".045 -.022 0" size=".045 .010 .011" mass=".008" friction="1.4 .02 .001" {SOLID}/>')


# ---- lesson 7
SLIDE = .05                             # how far the knife slides each way
def board():
    """Food just lies on the board. The knife is on a hinge at the back with a weak spring, the handle hangs over the edge toward him.
    The hinge slides sideways too, so he can cut in another spot by moving the knife. Moving the food 14 mm was too fine for a frog.
    A small pull hangs from the handle: he ends up right under it and can't point his tongue straight up. The slide is stiff on purpose,
    a loose one shot to the end of the rod on any crooked tug. All the way down, the edge lies on the board."""
    return _solid("board") + _hinge("knife", 'damping=".02" frictionloss=".01" stiffness=".45" springref="1.0" armature=".002"',
        _box((0, -.18, .014), (.0025, .16, .026), f'name="blade" mass=".03" {SOLID}') +
        f'<geom name="knife_handle" type="capsule" fromto="0 -.345 .02 0 -.44 .02" size=".014" mass=".016" friction="1.4 .02 .001" {SOLID}/>'
        f'<geom name="knife_pull" type="capsule" fromto="0 -.43 .01 0 -.43 -.12" size=".012" mass=".004" friction="1.4 .02 .001" {SOLID}/>',
        f'<joint name="knife_slide" type="slide" axis="1 0 0" range="{-SLIDE} {SLIDE}" limited="true" damping="4" frictionloss="1"/>')


# ---- lesson 9
PUSH, REST = .014, .0105                # how far a bottle's side gives. just lying on it pushes it in by REST at most, that's not a squeeze
def bottle(name):
    """Four flat sides, so it doesn't roll away once it's lying down. The two sides facing him and away from him are soft, about 1.5 newtons."""
    b = ITEMS[name]
    pads = "".join(f'<body name="{name}_{s}"><joint name="{name}_{s}" type="slide" axis="{-x} 0 0" range="0 {PUSH}" limited="true" stiffness="110" damping="1.2" armature=".004"/>'
                   + _box((x * .029, 0, -.024), (.007, .026, .048), 'mass=".004" friction="1.4 .02 .001"') + "</body>" for s, x in (("a", 1), ("b", -1)))
    return (f'<body name="{name}" pos="{_j(b["pos"])}" quat="{_j(b["quat"])}"><freejoint name="{name}"/>'
            f'<geom name="{name}" type="box" pos="0 0 -.025" size=".020 .024 .055" mass=".064" condim="6" friction="1 .01 .004"/>'
            + "".join(f'<geom type="cylinder" pos="0 {y} -.025" size=".012 .055" mass=".012" condim="6" friction="1 .01 .004"/>' for y in (-.024, .024)) +
            f'<geom type="capsule" fromto="0 0 .03 0 0 .072" size=".008" mass=".004"/>{pads}</body>')


THINGS = dict(fridge=fridge, jar=jar, stove=stove, board=board, plate=lambda: _solid("plate"), bun_board=lambda: _solid("bun_board"),
              ketchup=lambda: bottle("ketchup"), mustard=lambda: bottle("mustard"))


def scene(names, cut=(), edge=False, places=None, gone=()):
    """The whole room as MuJoCo xml. names: anything in THINGS or ITEMS. places: {name: (pos, quat)} to start something somewhere else.
    gone: these left the kitchen and only keep their numbers in the state, see cooking.items_xml."""
    x = body.build_xml(edge)
    old = x[x.index('<geom name="cabinets"'):]; old = old[:old.index("/>") + 2]
    x = x.replace(old, _box(*COUNTER, SOLID))            # the old block went right through the fridge
    loose = [n for n in names if n not in THINGS and n != "jar_lid"]
    saved = {n: ITEMS[n] for n in places or {} if n in ITEMS}
    try:
        for n in saved: ITEMS[n] = dict(ITEMS[n], pos=tuple(places[n][0]), quat=tuple(places[n][1]))
        world = "".join(THINGS[n]() for n in names if n in THINGS) + C.items_xml(loose, cut, gone)
    finally: ITEMS.update(saved)
    x = x.replace("</worldbody>", world + "</worldbody>")
    if "board" in names:                               # the blade goes through food, Blade() decides what that does
        parts = [p for n in loose for p in ([f"{n}_{i}" for i in range(len(CUTS[n]))] if n in cut else [n])]
        x = x.replace("</contact>", "".join(f'<exclude body1="knife" body2="{p}"/>' for p in parts) + "</contact>")
    if cut: x = x.replace("<actuator>", f"<equality>{C.welds_xml([n for n in cut if n in names])}{_feel() if "board" in names else ""}</equality><actuator>")
    # his tongue already pulled from 2 mm away, and nothing pushes back there yet. the cheese only weighs 20 g: it jumped at him at 3.7 m/s, 18 mm in one step,
    # right through the tongue, and then it hung on it like on a skewer. now the tongue only pulls the cheese when it really touches it
    slices = [p for n in loose if n in cut for p in C.pieces(n)] if "board" not in names else []          # loose slices weigh 5 to 26 g. not at the board, he learned to cut with it like this
    for food in ("cheese", "bottom", "top", *slices):          # the bun halves are light too, and once his tongue went right through one (agent E saw it)
        if food in names or food in slices: x = x.replace("</contact>", f'<pair geom1="tongue_tip" geom2="{food}" condim="6" friction="2 2 .02 .015 .015" solref=".01 1" solimp=".95 .999 .002" margin=".002" gap="0"/></contact>', 1)
    return x


def build(names, cut=(), edge=False, places=None, gone=()):
    return mujoco.MjModel.from_xml_string(scene(names, cut, edge, places, gone))


class Index:
    """Finds things by name in a big (n, ...) state."""
    def __init__(self, m):
        self.m = m; free, slide = {}, {}
        for i in range(m.njnt):
            j = m.joint(i); (free if j.type[0] == 0 else slide)[j.name] = (int(j.qposadr[0]), int(j.dofadr[0]))
        free.pop("root", None); self.free, self.joints = free, slide
        self.welds = {m.equality(i).name: i for i in range(m.neq)}

    def pose(self, qpos):
        """{name: (pos, quat)} for cooking.Food.step"""
        return {n: (qpos[:, a:a + 3], qpos[:, a + 3:a + 7]) for n, (a, _) in self.free.items()}

    def angle(self, qpos, name): return qpos[:, self.joints[name][0]]

    def squeeze(self, qpos):
        """how hard each bottle is pressed, 0..1"""
        return {s: (np.maximum(*(self.angle(qpos, f"{s}_{k}") for k in "ab"))- REST).clip(0, PUSH - REST) / (PUSH - REST) for s in C.SAUCES if f"{s}_a" in self.joints}


class Rules:
    """Real life rules, from nyla: he touches things to use them, one thing at a time, nothing floats or goes through anything.
    look(d) after a physics step says what's wrong right now, `broken` keeps count. For tests and for checking recordings.
    A tongue is soft, so it may squish 12 mm into what it holds. Anything else may overlap 6 mm."""
    SOFT, HARD = .012, .006

    def __init__(self, m):
        self.m, self.at = m, Index(m); self.name = [m.body(i).name for i in range(m.nbody)]
        frog = m.body("frank").id; self.his = np.array([self._under(b, frog) for b in range(m.nbody)])
        self.loose = {m.body(n).id: n for n in self.at.free}; self.tip = m.body("tongue_tip").id
        self.owner = np.array([next((r for r in self.loose if self._under(b, r)), b) for b in range(m.nbody)])     # a bottle's soft side is the bottle
        self.broken = {}; self.worst = {}

    def _under(self, b, root):
        while b > 0:
            if b == root: return True
            b = self.m.body_parentid[b]
        return False

    def look(self, d):
        bad, touched, by_him = [], set(), {}; one = {b: b for b in self.loose}       # food that isn't cut yet is one thing
        for e in np.flatnonzero(d.eq_active):
            if self.m.eq_type[e] == mujoco.mjtEq.mjEQ_WELD: a, b = (one[int(x[e])] for x in (self.m.eq_obj1id, self.m.eq_obj2id)); one = {k: a if v == b else v for k, v in one.items()}
        for c in d.contact:
            a, b = (int(self.owner[self.m.geom_bodyid[g]]) for g in (c.geom1, c.geom2))
            if a == b or self.his[a] and self.his[b]: continue
            if c.dist < .001: touched |= {a, b}
            for x, y in ((a, b), (b, a)):
                if self.his[x] and y in self.loose and c.dist < .001: by_him.setdefault(self.name[x], set()).add(self.loose[one[y]])
            depth, soft = -c.dist, self.tip in (a, b)
            if depth > (self.SOFT if soft else self.HARD):
                k = "through: " + " + ".join(sorted((self.name[a] or "room", self.name[b] or "room"))); bad.append(k); self.worst[k] = max(self.worst.get(k, 0), round(float(depth), 4))
        touched = {one.get(b, b) for b in touched}
        for b, n in self.loose.items():
            if d.xpos[b, 2] > -.1 and one[b] not in touched and d.qacc[self.at.free[n][1] + 2] > -7: bad.append(f"floats: {n}")
        if d.act[0] > .3 and len(by_him.get("tongue_tip", ())) > 1: bad.append("two at once: " + " + ".join(sorted(by_him["tongue_tip"])))
        self.touching = by_him
        for k in bad: self.broken[k] = self.broken.get(k, 0) + 1
        return bad


HOLDS = np.arange(0, .6, .0125)          # the blade can meet food at any height, so there's one of these every few mm
def _feel():
    """What cutting feels like, on the hinge of the knife. hold_*: the skin, a spring the blade presses into. drag: sawing down through the inside.
    All off by themselves. Blade() turns them on for one Frank at a time."""
    return "".join(f'<joint name="hold_{i}" joint1="knife" polycoef="{a:.4f} 0 0 0 0" active="false" solref="-2700 -110" solimp=".5 .5 .001"/>' for i, a in enumerate(HOLDS)) + \
        '<joint name="drag" joint1="knife" active="false" solref="-.01 -35" solimp=".5 .5 .001"/>'


class Blade:
    """Real cutting. The skin holds the blade up and dents. Push hard enough and it breaks, and the blade saws down, held by the food.
    Only when the edge lies on the board is the slice loose, and then it tips over. Stop halfway and it's half cut, next time he goes on from there.
    Too soft: a dent, and it springs back. On the round end, where there's no slice to cut: the food slips away from under the blade.

        st = blade.roll(ro, ds, s, ctrl, SKIP)      instead of ro.rollout(...). same frames back, (n, SKIP, state)
        made = blade.step(qpos, qvel)               how many cuts each Frank finished in that time

    `on` is (n, m.neq): the first ones are the slices, 1 = still together."""
    spec = int(mujoco.mjtState.mjSTATE_CTRL) | int(mujoco.mjtState.mjSTATE_EQ_ACTIVE)
    SUB = 2                             # physics steps between looks, 10 ms. a chop is quick
    BREAK = C.SKIN                      # metres the skin gives before it breaks. about 2 newtons on the handle
    NUDGE = .05                         # m/s. .25 knocked the lettuce off the board
    FIRM = 8                            # how many more springs help when he pushes harder than the skin gives
    SINK, INSIDE = .045, .006           # a blade that slipped in from the side: this deep at most, and at least this far from both sides, then the skin holds it
    THROWN = .014                       # deeper than pressing gets it
    EDGE = .012                         # the edge is this far under the hinge

    def __init__(self, m, n=1):
        self.m, self.at, self.n = m, Index(m), n
        self.foods = [f for f in CUTS if f"{f}_0" in self.at.free]
        self.w = [np.array([self.at.welds[f"{f}_w{k}"] for k in range(len(CUTS[f]) - 1)]) for f in self.foods]
        self.ad = [np.array([self.at.free[f"{f}_{k}"] for k in range(len(CUTS[f]))]) for f in self.foods]
        self.hold = np.array([self.at.welds[f"hold_{i}"] for i in range(len(HOLDS))]); self.drag = self.at.welds["drag"]
        self.on = np.ones((n, m.neq)); z = lambda *a, t=float: np.zeros((n, len(self.foods), *a), t)
        self.over = z(t=bool)           # the blade is up above the food, ready
        self.phase = z(t=int)           # 0 not touching, 1 pressing on the skin, 2 inside, 3 on the board
        self.seam = z(t=int); self.dent = z(); self.was = np.full((n, len(self.foods)), -9.)      # was: height of the edge at the last look
        mass = lambda b: m.body_subtreemass[m.body(b).id]
        self.kg = [np.array([mass(f"{f}_{k}") for k in range(len(CUTS[f]))]) for f in self.foods]; self.knife_kg = mass("knife")
        t = np.arange(16) * np.pi / 8; ring = np.stack([np.cos(t), np.sin(t), 0 * t], 1)            # points round both ends of every piece
        self.rim = [np.array([np.concatenate([ring * [c[0], c[0], 0] + [0, 0, z * c[1]] for z in (-1, 1)]) for c in CUTS[f]]) for f in self.foods]
        self.side = [np.zeros((n, len(CUTS[f]))) for f in self.foods]       # which side of the blade each piece was on when they last didn't touch
        self.slit = [np.zeros((n, len(w))) for w in self.w]      # how deep each cut is, 0..1
        self.made, self.rolled = np.zeros(n, int), False
        self.reset(np.arange(n))

    @classmethod
    def near(cls, food):
        """how close to a slice line the blade has to be. The last bit, the food shifts under the blade by itself while he presses"""
        return max(.012, max(c[1] for c in CUTS[food][1:-1]) + .001)

    def reset(self, i):
        self.on[i] = 1; self.on[np.ix_(np.atleast_1d(i), [*self.hold, self.drag])] = 0
        self.over[i] = False; self.phase[i] = 0; self.was[i] = -9; self.dent[i] = 0; self.made[i] = 0
        for s in self.slit + self.side: s[i] = 0

    def broken(self):
        """for cooking.Food.step(cuts=...)"""
        return {f: self.on[:, w] < .5 for f, w in zip(self.foods, self.w)}

    def roll(self, ro, ds, s, ctrl, skip):
        out = []; nq, nv = self.m.nq, self.m.nv
        for _ in range(skip // self.SUB):
            st, _ = ro.rollout(self.m, ds, s, np.repeat(np.concatenate([ctrl, self.on], 1)[:, None], self.SUB, 1), control_spec=self.spec)
            s = st[:, -1].copy(); self.made += self.touch(s[:, 1:1 + nq], s[:, 1 + nq:1 + nq + nv]); st = st.copy(); st[:, -1] = s; out.append(st)
        self.rolled = True
        return np.concatenate(out, 1)

    def step(self, qpos, qvel):
        if not self.rolled: self.made += self.touch(qpos, qvel)
        made, self.made, self.rolled = self.made, np.zeros(self.n, int), False
        return made

    def _close(self, food, P, x, a):
        """is any piece near enough to the blade to be touching it? quick, for all of them at once"""
        hy, hz = C.HINGES["knife"]["at"][1:]; R = np.array([np.hypot(*c[:2]) for c in CUTS[food]]); reach = hy - P[..., 1]
        return ((np.abs(P[..., 0] - x[:, None]) < R) & (reach > .02 - R) & (reach < .35 + R) & (P[..., 2] + R > hz + (reach - R) * np.tan(a)[:, None] - self.EDGE)).any(1)

    def past(self, f, P, x, a):
        """how far each piece sticks out left and right of the blade, counting only what's higher than the edge. P (pieces, 7). Both above 0: the blade is inside it"""
        K = len(P); w = C._turn(np.repeat(P[:, 3:], 32, 0), self.rim[f].reshape(-1, 3)).reshape(K, 32, 3) + P[:, None, :3]
        hy, hz = C.HINGES["knife"]["at"][1:]; reach = hy - w[..., 1]; on = (reach > .02) & (reach < .35) & (w[..., 2] > hz + reach * np.tan(a) - self.EDGE / np.cos(a) + .002)
        d = w[..., 0] - x; return np.where(on, -d, -9).max(1), np.where(on, d, -9).max(1)

    def section(self, f, P, x, a):
        """the tilted edge against the food exactly where the blade is. up: how far each piece reaches above the edge there. meet: the knife angle where the edge just touches it"""
        K = len(P); w = (C._turn(np.repeat(P[:, 3:], 32, 0), self.rim[f].reshape(-1, 3)).reshape(K, 32, 3) + P[:, None, :3]).reshape(K, 2, 16, 3)
        p = np.concatenate([w[:, 0], w[:, 1], w[:, 0]], 1); q = np.concatenate([np.roll(w[:, 0], -1, 1), np.roll(w[:, 1], -1, 1), w[:, 1]], 1)
        dx = q[..., 0] - p[..., 0]; t = (x - p[..., 0]) / np.where(np.abs(dx) < 1e-9, 1e-9, dx); c = p + t[..., None] * (q - p); hy, hz = C.HINGES["knife"]["at"][1:]
        r = hy - c[..., 1]; on = (t >= 0) & (t <= 1) & (r > .02) & (r < .35); r = np.maximum(r, .02)
        return np.where(on, c[..., 2] - (hz + r * np.tan(a) - self.EDGE / np.cos(a)), -9).max(1), np.where(on, np.arctan((c[..., 2] - hz + self.EDGE) / r), -9).max(1)

    def _keep_out(self, f, e, P, x, a, slide, ad, qvel, skip):
        """the blade is solid, for whatever is beside it. They push each other: the food stops against the blade, or the blade takes it along, heavy against light"""
        left, right = self.past(f, P[e], x, a); inside = (left > -.0025) & (right > -.0025); inside[list(skip)] = False; mem = self.side[f][e]; done = set()
        mem[~inside] = np.sign(P[e, ~inside, 0] - x)
        for q in np.flatnonzero(inside):
            if q in done: continue
            ps = list(self._chunk(f, e, q)); done.update(ps); s = mem[ps]
            if set(ps) & set(skip) or not s.all(): continue            # not seen apart yet: a start with the blade already in it
            side = s[0] if s[0] and (s == s[0]).all() else (1 if left[ps].max() < right[ps].max() else -1)
            deep = (left if side > 0 else right)[ps].max() + .0025; kg = self.kg[f][ps].sum(); v = np.mean([qvel[e, ad[z][1]] for z in ps]); vk = qvel[e, slide]
            both = (kg * v + self.knife_kg * vk) / (kg + self.knife_kg) if side * (v - vk) < 0 else None
            if both is not None: v = vk = both
            apart = max(0, min(.5, deep / .02) - side * (v - vk)); share = self.knife_kg / (kg + self.knife_kg); qvel[e, slide] = vk - side * apart * (1 - share)
            for z in ps: qvel[e, ad[z][1]] = v + side * apart * share

    def _together(self, f, e, ps, ad, qvel):
        """the blade sits in the food: sideways they move as one, and the weight of both counts"""
        s = self.at.joints["knife_slide"][1]; kg = self.kg[f][ps]; v = (self.knife_kg * qvel[e, s] + (kg * [qvel[e, ad[z][1]] for z in ps]).sum()) / (self.knife_kg + kg.sum()); qvel[e, s] = v; return v

    def _aside(self, side, vx=0):
        """how fast food slips away from the blade when it isn't being cut. Slowly, or when the blade is beside it, as fast as the knife comes"""
        way = np.sign(side) or 1
        return way * max(self.NUDGE, way * vx)

    def _chunk(self, f, e, k):
        """everything still joined to piece k"""
        lo = hi = k; on = self.on[e, self.w[f]] > .5
        while lo > 0 and on[lo - 1]: lo -= 1
        while hi < len(on) and on[hi]: hi += 1
        return range(lo, hi + 1)

    def touch(self, qpos, qvel):
        """one look: where is the edge, what is under it, what happens. Changes qvel of food the blade is in."""
        made = np.zeros(self.n, int); a, sx = self.at.angle(qpos, "knife"), self.at.angle(qpos, "knife_slide"); vx = qvel[:, self.at.joints["knife_slide"][1]]
        self.on[:, self.hold] = 0; self.on[:, self.drag] = 0
        for f, food in enumerate(self.foods):
            ad = self.ad[f]; P = np.stack([qpos[:, q:q + 7] for q, _ in ad], 1); on = self.on[:, self.w[f]] > .5
            u = C.under_blade(food, P[..., :3], P[..., 3:], on, self.slit[f], a, sx)
            ph, near = self.phase[:, f], self.near(food); self.dent[:, f] = 0
            busy = (u["cover"] & (u["edge"] < u["top"] + .004)) | (ph > 0)
            for e in np.flatnonzero(self._close(food, P, u["x"], a) & ~busy): busy[e] = np.minimum(*self.past(f, P[e], u["x"][e], a[e])).max() > -.0025      # it got in from beside or below, so nothing is "under" the blade
            busy = np.flatnonzero(busy)
            free = np.ones(self.n, bool); free[busy] = False; self.side[f][free] = np.sign(P[free, :, 0] - u["x"][free, None])
            self.over[:, f] |= u["edge"] > u["tall"]
            for e in busy:
                k, off, top, edge = int(u["k"][e]), u["off"][e], u["top"][e], u["edge"][e]; good = k >= 0 and abs(off) < near; mine = []; fresh = False
                def push(ps, v, stop=False):
                    for q in ps:
                        d = ad[q][1]; qvel[e, d] = v
                        if stop: qvel[e, d + 1] = 0; qvel[e, d + 3:d + 6] = 0
                if ph[e] < 2 and not good and u["cover"][e]:                     # no slice line here, maybe it lies flat or crooked: then the edge meets it nearer to the hinge
                    up, me = self.section(f, P[e], u["x"][e], a[e]); q = int(up.argmax())
                    if ph[e] == 0 and self.was[e, f] > -9 and .001 < up[q] < self.SINK:      # it slid over the food and sank in: when up is the shortest way out, or it's well inside, it rests on top, it can't sink deeper
                        lr = self.past(f, P[e], u["x"][e], a[e]); ph[e] = up[q] < min(lr[0][q], lr[1][q]) + .0025 or min(lr[0][q], lr[1][q]) > self.INSIDE; self.over[e, f] &= ph[e] == 0
                    if up[q] > top - edge: top = edge + up[q]; u["meet"][e] = me[q]; u["piece"][e] = q
                if ph[e] == 0 and good and u["cover"][e] and self.was[e, f] > -9:       # the same near a slice line: it slipped in from the side, so the skin holds it there too
                    up, me = self.section(f, P[e], u["x"][e], a[e]); q = int(up.argmax()); lr = self.past(f, P[e], u["x"][e], a[e])
                    if .001 < up[q] < self.SINK and min(lr[0][q], lr[1][q]) > self.INSIDE: ph[e] = 1; self.over[e, f] = False; top = max(top, edge + up[q]); u["meet"][e] = me[q]; u["piece"][e] = q
                if ph[e] == 0:
                    if u["cover"][e] and edge < top and self.was[e, f] > top - .003: ph[e] = 1; self.over[e, f] = False      # it came from above
                if ph[e] == 1:
                    if not u["cover"][e] or edge > top + .003: ph[e] = 0; self.over[e, f] = True; continue
                    self.dent[e, f] = max(0, top - edge); ps = mine = list(self._chunk(f, e, u["piece"][e]))
                    if good:
                        push(ps, self._together(f, e, ps, ad, qvel) - np.clip(off / .03, -.25, .25), True)
                        if top - edge > self.BREAK and abs(off) < .003: ph[e] = 2; self.seam[e, f] = k
                    else:
                        v = self._aside(P[e, ps, 0].mean() - u["x"][e]) * (1 + 2 * np.clip((top - edge) / self.BREAK - .5, 0, 1))        # the harder he presses, the faster it slips out. .15 at most
                        if top - edge > self.THROWN:                 # it didn't get in by pressing: he shoved it into the blade. the blade stops it, and it goes back out quicker
                            v *= 2.5
                            for z in ps: d = ad[z][1]; qvel[e, d + 1] *= .3; qvel[e, d + 2] = min(qvel[e, d + 2], 0) * .3 - .2
                        push(ps, v)
                    if ph[e] == 1:                                   # the skin. Past what it gives and still no slice line there: it doesn't let the blade in, however hard he pushes
                        j = int(np.clip(u["meet"][e] / .0125, 0, len(HOLDS) - 1)); hard = int(np.clip((top - edge - self.BREAK - .008 * good) / .001, 0, self.FIRM)); self.on[e, self.hold[j:j + 1 + hard]] = 1
                if ph[e] == 2:
                    k = self.seam[e, f]; off = u["seams"][e, k] - u["x"][e]; r2 = u["full"][e, k] - C.BOARD_Z
                    if edge > u["full"][e, k] + .003: ph[e] = 0; self.over[e, f] = True; continue
                    mine = list(self._chunk(f, e, k)); push(mine, self._together(f, e, mine, ad, qvel) - np.clip(off / .03, -.2, .2), True)
                    self.slit[f][e, k] = max(self.slit[f][e, k], min(1, (u["full"][e, k] - edge) / r2)); self.on[e, self.drag] = 1
                    if a[e] < .014:
                        self.on[e, self.w[f][k]] = 0; self.on[e, self.drag] = 0; self.slit[f][e, k] = 1; made[e] += 1; ph[e] = 3; fresh = True
                        for side, ps in ((-1, self._chunk(f, e, k)), (1, self._chunk(f, e, k + 1))):
                            push(ps, .12 * side)
                            if len(ps) == 1: self._topple(food, e, ps[0], side, qpos, qvel, ad)
                elif ph[e] == 3:
                    k = self.seam[e, f]
                    if a[e] > .10: ph[e] = 0
                if not fresh: self._keep_out(f, e, P, u["x"][e], a[e], self.at.joints["knife_slide"][1], ad, qvel, mine)
            self.was[:, f] = u["edge"]
            self.over[:, f] &= (a > .03) | (u["edge"] > u["tall"])         # all the way down, he has to lift it again first
        return made

    def _topple(self, food, e, q, side, qpos, qvel, ad):
        """a loose slice falls over, away from the blade. Just enough push to get it over its own edge"""
        r, h = CUTS[food][q][:2]; d = ad[q][1]; quat = qpos[e:e + 1, ad[q][0] + 3:ad[q][0] + 7]
        w = 1.35 * np.sqrt(2 * 9.81 * (np.hypot(r, h) - r) / (1.25 * r * r + 4 / 3 * h * h)) + .8
        qvel[e, d:d + 3] = [side * (w * r * .8 + .03), 0, w * h]; qvel[e, d + 3:d + 6] = C._turn(quat * [1, -1, -1, -1], np.array([[0., side * w, 0]]))[0]
