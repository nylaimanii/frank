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
    """Food lies in the groove. The knife is on a hinge at the back with a weak spring, the handle hangs over the edge toward him.
    The hinge slides sideways too, so he can cut in another spot by moving the knife. Moving the food 14 mm was too fine for a frog.
    A small pull hangs from the handle: he ends up right under it and can't point his tongue straight up. The slide is stiff on purpose,
    a loose one shot to the end of the rod on any crooked tug."""
    z = BOARD_Z
    rails = "".join(f'<geom type="capsule" fromto="{x0} {LANE + s * .034} {z + .002} {x1} {LANE + s * .034} {z + .002}" size=".008" {SOLID}/>'
                    for s in (-1, 1) for x0, x1 in ((-1.43, -1.012), (-.988, -.87)))
    return _solid("board") + rails + _hinge("knife", 'damping=".02" frictionloss=".01" stiffness=".45" springref="1.0" armature=".002"',
        _box((0, -.18, .016), (.0025, .16, .024), f'name="blade" mass=".03" {SOLID}') +
        f'<geom name="knife_handle" type="capsule" fromto="0 -.345 .02 0 -.44 .02" size=".014" mass=".016" friction="1.4 .02 .001" {SOLID}/>'
        f'<geom name="knife_pull" type="capsule" fromto="0 -.43 .01 0 -.43 -.12" size=".012" mass=".004" friction="1.4 .02 .001" {SOLID}/>',
        f'<joint name="knife_slide" type="slide" axis="1 0 0" range="{-SLIDE} {SLIDE}" limited="true" damping="4" frictionloss="1"/>')


# ---- lesson 9
PUSH, REST = .014, .0105                # how far a bottle's side gives. just lying on it pushes it in by REST at most, that's not a squeeze
def bottle(name):
    """Soft on two sides. Tip it over and press a side in with a hand, about 1.5 newtons."""
    b = ITEMS[name]
    pads = "".join(f'<body name="{name}_{s}"><joint name="{name}_{s}" type="slide" axis="{-x} 0 0" range="0 {PUSH}" limited="true" stiffness="110" damping="1.2" armature=".004"/>'
                   + _box((x * .039, 0, -.02), (.007, .020, .032), 'mass=".004" friction="1.4 .02 .001"') + "</body>" for s, x in (("a", 1), ("b", -1)))
    return (f'<body name="{name}" pos="{_j(b["pos"])}" quat="{_j(b["quat"])}"><freejoint name="{name}"/>'
            f'<geom name="{name}" type="cylinder" pos="0 0 -.025" size=".036 .055" mass=".088" condim="6" friction="1 .01 .004"/>'
            f'<geom type="capsule" fromto="0 0 .03 0 0 .072" size=".008" mass=".004"/>{pads}</body>')


THINGS = dict(fridge=fridge, jar=jar, stove=stove, board=board, plate=lambda: _solid("plate"), bun_board=lambda: _solid("bun_board"),
              ketchup=lambda: bottle("ketchup"), mustard=lambda: bottle("mustard"))


def scene(names, cut=(), edge=False, places=None):
    """The whole room as MuJoCo xml. names: anything in THINGS or ITEMS. places: {name: (pos, quat)} to start something somewhere else."""
    x = body.build_xml(edge)
    old = x[x.index('<geom name="cabinets"'):]; old = old[:old.index("/>") + 2]
    x = x.replace(old, _box(*COUNTER, SOLID))            # the old block went right through the fridge
    loose = [n for n in names if n not in THINGS and n != "jar_lid"]
    saved = {n: ITEMS[n] for n in places or {} if n in ITEMS}
    try:
        for n in saved: ITEMS[n] = dict(ITEMS[n], pos=tuple(places[n][0]), quat=tuple(places[n][1]))
        world = "".join(THINGS[n]() for n in names if n in THINGS) + C.items_xml(loose, cut)
    finally: ITEMS.update(saved)
    x = x.replace("</worldbody>", world + "</worldbody>")
    if "board" in names:                               # the blade goes through food, Blade() decides what that does
        parts = [p for n in loose for p in ([f"{n}_{i}" for i in range(len(CUTS[n]))] if n in cut else [n])]
        x = x.replace("</contact>", "".join(f'<exclude body1="knife" body2="{p}"/>' for p in parts) + "</contact>")
    if cut: x = x.replace("<actuator>", f"<equality>{C.welds_xml([n for n in cut if n in names])}</equality><actuator>")
    return x


def build(names, cut=(), edge=False, places=None):
    return mujoco.MjModel.from_xml_string(scene(names, cut, edge, places))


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
        bad, touched, by_him = [], set(), {}
        for c in d.contact:
            a, b = (int(self.owner[self.m.geom_bodyid[g]]) for g in (c.geom1, c.geom2))
            if a == b or self.his[a] and self.his[b]: continue
            if c.dist < .001: touched |= {a, b}
            for x, y in ((a, b), (b, a)):
                if self.his[x] and y in self.loose and c.dist < .001: by_him.setdefault(self.name[x], set()).add(self.loose[y])
            depth, soft = -c.dist, self.tip in (a, b)
            if depth > (self.SOFT if soft else self.HARD):
                k = "through: " + " + ".join(sorted((self.name[a] or "room", self.name[b] or "room"))); bad.append(k); self.worst[k] = max(self.worst.get(k, 0), round(float(depth), 4))
        for b, n in self.loose.items():
            if b not in touched and d.qacc[self.at.free[n][1] + 2] > -7: bad.append(f"floats: {n}")
        if d.act[0] > .3 and len(by_him.get("tongue_tip", ())) > 1: bad.append("two at once: " + " + ".join(sorted(by_him["tongue_tip"])))
        self.touching = by_him
        for k in bad: self.broken[k] = self.broken.get(k, 0) + 1
        return bad


class Blade:
    """Cuts. A weld between two slices breaks when the edge of the blade comes down through it, one per chop.
    He has to lift the blade over the food again and move the food along before the next one.
    `on` is (n, welds): 1 = still together. Feed it to the physics as eq_active (see `spec`)."""
    # rollout.rollout(..., control_spec=Blade.spec), control = [ctrl, on]
    spec = int(mujoco.mjtState.mjSTATE_CTRL) | int(mujoco.mjtState.mjSTATE_EQ_ACTIVE)
    KICK = .05                          # m/s each way. the blade is 5 mm thick, it pushes the two sides apart

    def __init__(self, m, n=1):
        self.at, self.n = Index(m), n
        self.foods = [f for f in CUTS if f"{f}_0" in self.at.free]
        self.on = np.ones((n, m.neq)); self.over = np.zeros((n, len(self.foods)), bool)

    def reset(self, i): self.on[i] = 1; self.over[i] = False

    def broken(self):
        """for cooking.Food.step(cuts=...)"""
        return {f: np.stack([self.on[:, self.at.welds[f"{f}_w{k}"]] < .5 for k in range(len(CUTS[f]) - 1)], 1) for f in self.foods}

    def step(self, qpos, qvel):
        """Call after every physics chunk. Changes qvel a little where something was just cut. Returns how many cuts each Frank made."""
        made = np.zeros(self.n, int); a = self.at.angle(qpos, "knife"); hx, hy, hz = HINGES["knife"]["at"]; hx = hx + self.at.angle(qpos, "knife_slide")[:, None]; i = np.arange(self.n)
        for f_i, f in enumerate(self.foods):
            ad = [self.at.free[f"{f}_{k}"] for k in range(len(CUTS[f]))]
            p = np.stack([qpos[:, q:q + 3] for q, _ in ad], 1)
            ax = np.stack([C._turn(qpos[:, q + 3:q + 7], np.tile([0., 0, 1], (self.n, 1))) for q, _ in ad], 1)
            half = np.array([c[1] for c in CUTS[f]]); r = max(c[0] for c in CUTS[f])
            seam = (p[:, :-1] + ax[:, :-1] * half[:-1, None] + p[:, 1:] - ax[:, 1:] * half[1:, None]) / 2
            w = [self.at.welds[f"{f}_w{k}"] for k in range(len(CUTS[f]) - 1)]
            reach = hy - seam[..., 1]
            edge = hz - .008 + reach * np.tan(a)[:, None]                       # height of the blade's edge right above each seam
            ok = (self.on[:, w] > .5) & (np.abs(ax[:, :-1, 0]) > .85) & (reach > .03) & (reach < .34) & (np.abs(seam[..., 2] - BOARD_Z) < .1)
            gap = np.where(ok, np.abs(seam[..., 0] - hx), 9); k = gap.argmin(1)
            down = edge[i, k] < seam[i, k, 2] - .5 * r
            cut = self.over[:, f_i] & down & (gap[i, k] < half[1:-1].min() + .001)
            self.over[:, f_i] = np.where(down, False, self.over[:, f_i] | (edge[i, k] > seam[i, k, 2] + .8 * r))
            for e in np.flatnonzero(cut):
                self.on[e, w[k[e]]] = 0; way = np.sign(seam[e, -1, 0] - seam[e, 0, 0]) or 1.
                lo, hi = k[e], k[e] + 1                                            # everything still joined on each side moves together
                while lo > 0 and self.on[e, w[lo - 1]] > .5: lo -= 1
                while hi < len(w) and self.on[e, w[hi]] > .5: hi += 1
                for q in range(lo, hi + 1): qvel[e, ad[q][1]] += self.KICK * way * (1 if q > k[e] else -1)
            made += cut
        return made
