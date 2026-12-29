"""The food. How it cooks, gets cut, seasoned, sauced and stacked, and how good the burger is.

ITEMS is every loose thing: sizes, weights, where it starts. FIXED is every solid thing that stays put.
Food() steps along with the physics, for n Franks at once. It only looks at where things really are.
grade() scores one burger 0-100, steps() says which of the 10 steps he really did.
Cooking values: 0 raw, 1 perfect, 2 burnt. Seasoning: 0 none, 1 good, 2 way too much.
"""
import numpy as np

TOP = .36                              # worktop height
# Frank sits up at the counter (edge at y .635) and his tongue gets to about y .9. Everything he uses is nearer than that.
PLATE = (2.10, .78, TOP + .008)        # where food lands, middle of the plate
PAN = (.35, .78, TOP + .020)           # inside of the pan. low and close: sitting up, his mouth is only just above the worktop
BOARD_Z = TOP + .03
LANE = .75                             # y of the groove on the board, food to cut lies in it
SAUCE_SPOT = {"bottom": (1.22, .89), "top": (1.38, .89)}   # best place for a bun: right behind its bottle. he pushes the bottle over and it squirts away from him
SIDEWAYS = (.7071, 0, .7071, 0)        # lying on its side, slices facing left and right
FLAT = (1, 0, 0, 0)
TURNED = (.7071, 0, 0, .7071)           # a quarter turn, so a soft side of the bottle faces him


SKIN = .007                            # how far food dents before the blade breaks through


def _i(kind, size, mass, pos, quat=FLAT, friction="1 .01 .004"):
    return dict(type=kind, size=size, mass=mass, pos=pos, quat=quat, friction=friction)


# size: ball (radius), disc (radius, half height), box (3 half sizes). pos is the middle of the thing.
SHELF = (.075, .27, .46)               # fridge shelves, top surface
ITEMS = {
    "tomato":  _i("sphere", (.045,), .06, (-2.05, .90, SHELF[0] + .045), SIDEWAYS),
    "lettuce": _i("sphere", (.065,), .09, (-2.29, .90, SHELF[0] + .065), SIDEWAYS),
    "patty":   _i("cylinder", (.062, .014), .08, (-2.29, .88, SHELF[1] + .014)),
    "cheese":  _i("box", (.055, .055, .007), .02, (-2.06, .88, SHELF[1] + .007)),
    "bottom":  _i("cylinder", (.064, .012), .03, (1.58, .76, TOP + .014 + .012)),
    "top":     _i("cylinder", (.064, .023), .035, (1.73, .76, TOP + .014 + .023)),
    "pickle":   _i("capsule", (.017, .036), .03, (-.35, .71, TOP + .067)),
    "pickle_b": _i("capsule", (.017, .036), .03, (-.376, .755, TOP + .067)),
    "pickle_c": _i("capsule", (.017, .036), .03, (-.324, .755, TOP + .067)),
    "ketchup": _i("cylinder", (.026, .06), .07, (1.22, .685, TOP + .06)),
    "mustard": _i("cylinder", (.026, .06), .07, (1.38, .685, TOP + .06)),
    "salt":    _i("cylinder", (.026, .038), .05, (-.06, .72, TOP + .038)),
    "pepper":  _i("cylinder", (.026, .038), .05, (.03, .72, TOP + .038)),
    "jar_lid": _i("cylinder", (.07, .013), .03, (-.35, .92, TOP + .174)),      # lesson 5 trains with this one, don't move it
}
# For the knife. Each piece is a disc: (name, radius, half height, mass, how far along from the middle).
# Weld neighbours together. A weld breaks when the blade goes through it. 0 and the last one are the ends.
CUTS = {
    "tomato":  [(.034, .012, .010, -.033), (.042, .007, .0133, -.014), (.045, .007, .0134, 0), (.042, .007, .0133, .014), (.034, .012, .010, .033)],
    "lettuce": [(.052, .0225, .026, -.0425), (.063, .010, .019, -.010), (.063, .010, .019, .010), (.052, .0225, .026, .0425)],
    "pickle":  [(.014, .0135, .005, -.0395)] + [(.017, .0065, .005, x) for x in (-.0195, -.0065, .0065, .0195)] + [(.014, .0135, .005, .0395)],
}
PIECES = {f"{k}_{i}": (k, i) for k, ps in CUTS.items() for i in range(len(ps))}


def pieces(name):
    """The same food, already in pieces and sitting together where the whole one would be."""
    w = ITEMS[name]
    ax = np.array([1, 0, 0]) if w["quat"] == SIDEWAYS else np.array([0, 0, 1])
    return {f"{name}_{i}": _i("cylinder", (r, h), m, tuple(np.round(np.array(w["pos"]) + ax * x, 4)), w["quat"])
            for i, (r, h, m, x) in enumerate(CUTS[name])}


# Solid things that stay put: boxes as (middle, half sizes). The drawn kitchen matches these.
FIXED = {
    "counter": [((.5, 1.0, TOP / 2), (2.25, .35, TOP / 2))],
    "board": [((-1.15, .83, TOP + .015), (.30, .18, .015))],
    "bun_board": [((1.655, .76, TOP + .007), (.155, .09, .007))],
    "stove": [((.55, .93, TOP - .010), (.43, .28, .015))],
    "fridge": [((-2.18, 1.27, .53), (.31, .03, .51)), ((-2.47, 1.01, .53), (.02, .29, .51)), ((-1.89, 1.01, .53), (.02, .29, .51)),
               ((-2.18, 1.01, .0475), (.27, .27, .0275)), ((-2.18, 1.02, .262), (.27, .23, .008)), ((-2.18, 1.02, .452), (.27, .23, .008)),
               ((-2.18, 1.01, .85), (.27, .29, .19))],
}


def _ring(x, y, z, r, half, thick=.004, n=16):
    """a round wall made of boxes, for things you put stuff inside"""
    out, w = [], np.pi * (r + thick) / n * 1.05
    for a in np.arange(n) * 2 * np.pi / n:
        out.append(((x + (r + thick) * np.cos(a), y + (r + thick) * np.sin(a), z), (thick, w, half), (np.cos(a / 2), 0, 0, np.sin(a / 2))))
    return out


FIXED["pan"] = [((PAN[0], PAN[1], PAN[2] - .006), (.095, .095, .006))] + _ring(PAN[0], PAN[1], PAN[2] + .009, .132, .014)
FIXED["pan"] += [((PAN[0], PAN[1], PAN[2] - .006), (.125, .05, .006)), ((PAN[0], PAN[1], PAN[2] - .006), (.05, .125, .006))]
FIXED["plate"] = [((PLATE[0], PLATE[1], PLATE[2] - .004), (.09, .09, .004))] + _ring(PLATE[0], PLATE[1], PLATE[2] + .003, .118, .007)

FIXED["jar"] = [((-.35, .92, TOP + .007), (.045, .045, .007))] + _ring(-.35, .92, TOP + .08, .056, .08)

# Things on hinges. Name them exactly this in `props` and the kitchen draws them. The body's origin sits at `at`.
# Lesson 5 uses `fridge_door` straight from here. Tested versions of all of them, plus a loose jar and bottles, are in frank/objects.py.
HINGES = {
    "fridge_door": dict(at=(-2.49, .71, 0), axis=(0, 0, 1), range=(-1.9, 0), box=((.31, 0, .345), (.31, .035, .31)), handle=(.54, -.055, .42), mass=.25),
    "knob": dict(at=(.35, .63, TOP - .10), axis=(0, 1, 0), range=(0, 1.57)),       # 0 = lever pointing right, off. pushed down = on
    "knife": dict(at=(-1.0, 1.0, BOARD_Z + .012), axis=(-1, 0, 0), range=(0, .55)), # lies along y, handle toward Frank. 0 = down on the board
}


def items_xml(names, cut=(), gone=()):
    """MuJoCo bodies for these items. Names in `cut` come as pieces, welds() holds them together."""
    todo = {}
    for n in names:
        todo.update(pieces(n) if n in cut else {n: ITEMS[n]})
    j = lambda v: " ".join(f"{x:.4f}" for x in v)
    # slices are so light that a yank spins them until the physics blows up. a hair of space between them, a bit of drag and softer
    # welds fix that. tested against many settings, don't make the welds stiffer
    # `gone` isn't in the room anymore. it only keeps its 7 numbers, so older starts and brains still fit: nothing touches it, nothing pulls it, it stays where it is and isn't drawn
    ghost = ' contype="0" conaffinity="0"'
    for n in todo:
        if n in gone: todo[n] = dict(todo[n], drag=' damping=".5"')
        if n in PIECES: todo[n] = dict(todo[n], size=(todo[n]["size"][0], todo[n]["size"][1] - .0007), drag=' armature=".00005" damping=".0004"')
    return "".join(f'<body name="{n}" pos="{j(b["pos"])}" quat="{j(b["quat"])}"{' gravcomp="1"' if n in gone else ""}><joint type="free" name="{n}"{b.get("drag", "")}/>'
                   f'<geom name="{n}" type="{b["type"]}" size="{j(b["size"])}" mass="{b["mass"]}" condim="6" friction="{b["friction"]}"{ghost if n in gone else ""}/></body>'
                   for n, b in todo.items())


def welds_xml(cut):
    """Weld k of a food is between piece k and piece k+1. Goes inside <equality>."""
    return "".join(f'<weld name="{n}_w{i}" body1="{n}_{i}" body2="{n}_{i + 1}" solref=".015 1"/>' for n in cut for i in range(len(CUTS[n]) - 1))


def fixed_xml(names=tuple(FIXED)):
    j = lambda v: " ".join(f"{x:.4f}" for x in v)
    return "".join(f'<geom name="{n}_{i}" type="box" pos="{j(b[0])}" size="{j(b[1])}" quat="{j(b[2] if len(b) > 2 else FLAT)}"/>'
                   for n in names for i, b in enumerate(FIXED[n]))


# ---- cooking. seconds are toy seconds, so a try doesn't take all day
PAN_HEATS, PAN_COOLS = 2., 10.
COOK, TOAST, MELT = 16., 8., 4.        # seconds on a hot pan to be perfect. twice that and it's burnt. the patty is slow so he has time to season and add cheese
HEAT = .5                              # how fast the patty cooks and the buns toast, and burn. lower = more time for him, but it still burns if he leaves it there
SHAKE, SQUIRT = .5, .5                 # seasoning a second when shaken properly, seconds of spilling that ruins the plate
SAUCE_R, BLOB = .050, .020             # how far out sauce counts, how fat a line of it is. wide nozzle, a frog can't draw thin lines
_u = np.linspace(-1, 1, 11)
GRID = np.array([(x, y) for x in _u for y in _u if x * x + y * y <= 1]) * SAUCE_R
ENOUGH = .55                           # share of the bun that has sauce on it when it's just right
SAUCES, SAUCE_ON, SHAKERS = ("ketchup", "mustard"), ("bottom", "top"), ("salt", "pepper")
FROM_FRIDGE = ("patty", "cheese", "lettuce", "tomato")
LAYERS = ["bottom", "ketchup", "patty", "cheese", "tomato", "pickles", "lettuce", "mustard", "top"]


def _turn(q, v):
    t = 2 * np.cross(q[:, 1:], v)
    return v + q[:, :1] * t + np.cross(q[:, 1:], t)


def _up(q):
    """how much the thing's own top points up. 1 = right way up, -1 = upside down"""
    return 1 - 2 * (q[:, 1] ** 2 + q[:, 2] ** 2)


def under_blade(food, p, q, on, slit, angle, slide):
    """What the knife is over. p (n, pieces, 3), q (n, pieces, 4), on (n, seams) still joined, slit (n, seams) how deep they're cut.
    x: where the blade is. edge: height of the edge there. top: height of the food under it. k, off: closest slice line that isn't cut, and how far it is."""
    n, K = p.shape[:2]; i = np.arange(n); r, h = np.array([c[0] for c in CUTS[food]]), np.array([c[1] for c in CUTS[food]]); hx, hy, hz = HINGES["knife"]["at"]
    ax = _turn(q.reshape(-1, 4), np.tile([0., 0, 1], (n * K, 1))).reshape(n, K, 3); x = hx + slide
    wide = np.abs(ax[..., 0]) * h + np.sqrt(np.maximum(0, 1 - ax[..., 0] ** 2)) * r; tops = p[..., 2] + np.abs(ax[..., 2]) * h + np.sqrt(np.maximum(0, 1 - ax[..., 2] ** 2)) * r
    reach = hy - p[..., 1]; here = (np.abs(p[..., 2] - BOARD_Z) < .15) & (reach > .02) & (reach < .35)
    a, b = p[:, :-1] + ax[:, :-1] * h[:-1, None], p[:, 1:] - ax[:, 1:] * h[1:, None]; seams = ((a + b) / 2)[..., 0]
    stand = (np.abs(ax[:, :-1, 0]) > .85) & here[:, :-1]; full = np.maximum(tops[:, :-1], tops[:, 1:]); far = np.where(on & stand, np.abs(seams - x[:, None]), 9)
    k = far.argmin(1); k = np.where(far[i, k] < 9, k, -1); off = np.where(k >= 0, seams[i, k] - x, 9)
    cover = here & (np.abs(p[..., 0] - x[:, None]) < wide + .0015); high = np.where(cover, tops, -9); piece = high.argmax(1); top = high[i, piece]
    cut_here = (k >= 0) & (np.abs(off) < .004); top = np.where(cut_here, np.minimum(top, full[i, k] - slit[i, k] * (full[i, k] - BOARD_Z)), top)
    rch = np.maximum(reach[i, piece], .05); edge = hz + rch * np.tan(angle) - .012 / np.cos(angle)
    return dict(x=x, k=k, off=off, cover=cover.any(1), piece=piece, top=top, edge=edge, meet=np.arctan((top - hz + .012) / rch), seams=seams, full=full,
                gap=np.abs((b - a)[..., 0]), tall=np.where(here, tops, 0).max(1), wide=wide, tops=np.where(here, tops, -9), rch=rch)


class Food:
    def __init__(self, n=1):
        self.n = n
        z = lambda *s: np.zeros((n, *s))
        self.pan = z(); self.stove = np.zeros(n, bool)
        self.patty = z(2); self.hot = z()                 # each side, and how hot it is
        self.toast = z(2); self.melt = z()                # bottom and top bun
        self.season = z(2, 2)                             # [side of the patty][salt, pepper]
        self.sauce_on = list(SAUCE_ON)          # in the whole burger the mustard goes on the cheese, nyla decided that on dec 28
        self.sauced = np.zeros((n, 2, len(GRID)), bool); self.mess = z()
        self.cuts = {k: np.zeros((n, len(p) - 1), bool) for k, p in CUTS.items()}
        self.out = np.zeros((n, len(FROM_FRIDGE)), bool)
        self.opened, self.whole_pickle, self.lit = (np.zeros(n, bool) for _ in range(3))
        self.chop = {k: dict(over=np.zeros(n, bool), inside=np.full(n, -1), dent=z(), at=z(), slit=z(len(p) - 1), up=z(len(p) - 1, 3)) for k, p in CUTS.items()}
        self.pose, self.drips, self.juice = {}, [[] for _ in range(n)], [[] for _ in range(n)]

    def reset(self, i):
        for a in (self.pan, self.stove, self.patty, self.hot, self.toast, self.melt, self.season, self.sauced, self.mess,
                  self.out, self.opened, self.whole_pickle, self.lit, *self.cuts.values()):
            a[i] = 0
        for c in self.chop.values():
            for k, a in c.items(): a[i] = -1 if k == "inside" else 0
        for k in np.atleast_1d(i): self.drips[k] = []; self.juice[k] = []
        self._last = None; self._bottle = None

    _last, _bottle = None, None
    sauce_on = None                         # what each sauce has to land on

    def _where(self, name):
        """middle of a food, whole or in pieces"""
        if name in self.pose: return self.pose[name][0]
        ps = [self.pose[f"{name}_{i}"][0] for i in range(len(CUTS.get(name, ()))) if f"{name}_{i}" in self.pose]
        return np.mean(ps, 0) if ps else None

    def step(self, dt, pose, knob=None, cuts=None):
        """pose: {name: (pos (n,3), quat (n,4))} for whatever is in the room. knob: angle (n,).
        cuts: {"tomato": (n, welds) True where the weld is broken}."""
        self.pose = pose
        self.drips = [[] for _ in range(self.n)]
        if knob is not None: self.stove = np.asarray(knob) > .8
        self.lit |= self.stove
        self.pan += np.where(self.stove, dt / PAN_HEATS, -dt / PAN_COOLS); self.pan = self.pan.clip(0, 1)
        fire = np.where(self.pan > .5, self.pan, 0)
        if "patty" in pose:
            p, q = pose["patty"]; up = _up(q)
            on = self._in_pan(p, ITEMS["patty"]["size"][1]) & (np.abs(up) > .8)
            self._cook(self.patty, np.where(up > 0, 0, 1), on * fire * HEAT * dt / COOK)
            self.hot = np.clip(self.hot + np.where(on & (fire > 0), dt / 3, -dt / 15), 0, 1)
            if "cheese" in pose:
                c = pose["cheese"][0]; d = c[:, 2] - p[:, 2]
                sits = (np.linalg.norm(c[:, :2] - p[:, :2], axis=1) < .045) & (d > .01) & (d < .035)
                self.melt = np.clip(self.melt + sits * (self.hot > .5) * self.hot * dt / MELT, 0, 1)
            self._season(dt, p, q, up)
        for k, name in enumerate(SAUCE_ON):              # buns only toast cut side down
            if name in pose:
                p, q = pose[name]; cut_down = _up(q) * (-1, 1)[k] > .8
                on = self._in_pan(p, ITEMS[name]["size"][1]) & cut_down
                self._cook(self.toast, np.full(self.n, k), on * fire * HEAT * dt / TOAST)
        for k in SAUCES: self._sauce(dt, k)
        self.juice = [[] for _ in range(self.n)]; was = {k: v.copy() for k, v in self.cuts.items()}
        for k, v in (cuts or {}).items(): self.cuts[k] |= np.asarray(v, bool)
        if "knife" in pose:
            for food in CUTS:
                if f"{food}_0" in pose: self._knife(food, was[food])
        for k, name in enumerate(FROM_FRIDGE):
            w = self._where(name)
            if w is not None: self.out[:, k] |= (w[:, 1] < .68) | (w[:, 0] > -1.86)
        if "jar_lid" in pose:
            lid = pose["jar_lid"][0] - np.array(ITEMS["jar_lid"]["pos"])
            if "jar" in pose:                                  # a loose jar can be knocked over, so look from the jar
                j, q = pose["jar"]; lid = _turn(q * np.array([1, -1, -1, -1]), pose["jar_lid"][0] - j) - [0, 0, .133]
            self.opened |= np.linalg.norm(lid, axis=1) > .05
        w = self._where("pickle")
        if w is not None:
            at = w - np.array([-.35, .74, TOP])
            if "jar" in pose: at = _turn(pose["jar"][1] * np.array([1, -1, -1, -1]), w - pose["jar"][0])
            clear = (np.hypot(at[:, 0], at[:, 1]) > .075) | (at[:, 2] > .175) | (at[:, 2] < 0)
            self.whole_pickle |= clear & ~self.cuts["pickle"].any(1)

    def _in_pan(self, p, half):
        return (np.hypot(p[:, 0] - PAN[0], p[:, 1] - PAN[1]) < .085) & (np.abs(p[:, 2] - PAN[2] - half) < .012)

    def _cook(self, a, side, by):
        i = np.arange(self.n); a[i, side] = np.minimum(2, a[i, side] + by)

    def _season(self, dt, p, q, up):
        now = {}
        for k, name in enumerate(SHAKERS):
            if name not in self.pose: continue
            s, sq = self.pose[name]; now[name] = s.copy()
            # nearly on its side and shaken is enough. a frog can't turn his wrist over
            hole = s + _turn(sq, np.tile([0, 0, ITEMS[name]["size"][1]], (self.n, 1)))
            old = (self._last or {}).get(name, s)
            shake = np.clip(np.linalg.norm(s - old, axis=1) / dt / .3, 0, 1)
            flow = (_up(sq) < .3) * shake * SHAKE * dt         # lying there on its side it gives nothing, he has to shake it
            over = (np.hypot(*(hole - p)[:, :2].T) < .062) & (hole[:, 2] > p[:, 2]) & (np.abs(up) > .7)
            side = np.where(up > 0, 1, 0)                 # it lands on whichever side faces up
            i = np.arange(self.n)
            self.season[i, side, k] = np.minimum(2, self.season[i, side, k] + over * flow)
        self._last = now

    def _sauce(self, dt, name):
        """like the shaker: he tips the bottle over and shakes it. standing, or just lying there, nothing comes out"""
        k = SAUCES.index(name)
        if name not in self.pose: return
        b, bq = self.pose[name]; old = self._bottle or {}; fast = np.linalg.norm(b - old.get(name, b), axis=1) / dt; self._bottle = {**old, name: b.copy()}
        tip = b + _turn(bq, np.tile([0, 0, ITEMS[name]["size"][1]], (self.n, 1)))
        flows = (_up(bq) < .3) & (fast > .1) & (fast < 5)
        way = _turn(bq, np.tile([0., 0, 1], (self.n, 1))); way[:, 2] = 0; tip = tip + .02 * way
        hit = np.zeros(self.n, bool); at = np.zeros((self.n, 3))
        on = self.sauce_on[k]
        if on in self.pose:
            t, tq = self.pose[on]
            at = _turn(tq * np.array([1, -1, -1, -1]), tip - t)
            hit = flows & (np.hypot(at[:, 0], at[:, 1]) < .062) & ((np.abs(_up(tq)) if on == "cheese" else _up(tq) * (1, -1)[k]) > .7) & (tip[:, 2] > t[:, 2])
            near = np.linalg.norm(at[:, None, :2] - GRID[None], axis=2) < BLOB
            self.sauced[:, k] |= hit[:, None] & near
        self.mess += (flows & ~hit) * dt / SQUIRT * .25
        self.mess = self.mess.clip(0, 1)
        for i in np.flatnonzero(flows):
            if hit[i]: self.drips[i].append([name, on, *np.round(at[i, :2], 4).tolist()])
            else:
                x, y = tip[i, :2]
                self.drips[i].append([name, "", *np.round([x, y, TOP if .635 < y < 1.35 and -1.75 < x < 2.75 else 0], 4).tolist()])

    @property
    def sauce(self):
        """0 none, 1 plenty. (n, [ketchup, mustard])"""
        return np.minimum(1, self.sauced.mean(2) / ENOUGH)

    # ---- one Frank at a time from here
    def state(self, i=0):
        """everything grade() needs"""
        stack, off, count, on_plate = read_stack({k: (p[i], q[i]) for k, (p, q) in self.pose.items()},
                                                 {k: c[i] for k, c in self.cuts.items()}, self.sauce[i])
        return dict(patty=self.patty[i].tolist(), toast=self.toast[i].tolist(), melt=float(self.melt[i]), season=self.season[i].tolist(),
                    sauce=dict(zip(SAUCES, self.sauce[i].tolist())), mess=float(self.mess[i]),
                    cut={k: float(c[i].mean()) for k, c in self.cuts.items()}, count=count, stack=stack, off=off, on_plate=on_plate,
                    did=dict(fridge=bool(self.out[i].all()), jar=bool(self.opened[i] and self.whole_pickle[i]), stove=bool(self.lit[i])))

    def _knife(self, food, was):
        """For the picture: where the food is dented and how deep the cuts are, read off where the blade really is. objects.Blade is what does the cutting."""
        K = len(CUTS[food]); c = self.chop[food]; kp, kq = self.pose["knife"]; angle, slide = -2 * np.arctan2(kq[:, 1], kq[:, 0]), kp[:, 0] - HINGES["knife"]["at"][0]
        p, q = (np.stack([self.pose[f"{food}_{k}"][z] for k in range(K)], 1) for z in (0, 1))
        u = under_blade(food, p, q, ~self.cuts[food], c["slit"], angle, slide); c["over"] |= u["edge"] > u["tall"]; c["dent"][:] = 0
        for i in range(self.n):
            for k in np.flatnonzero(self.cuts[food][i] & ~was[i]):
                c["slit"][i, k] = 1; c["inside"][i] = -1; c["over"][i] = False; self.juice[i].append([food, round(float(u["x"][i]), 4), round(float(p[i, k:k + 2, 1].mean()), 4)])
            k, inn = u["k"][i], c["inside"][i]; pressed = c["over"][i] and u["cover"][i] and u["edge"][i] < u["top"][i]
            if inn < 0 and pressed and k >= 0 and abs(u["off"][i]) < .004 and u["top"][i] - u["edge"][i] > SKIN: inn = k
            if inn >= 0 and (u["edge"][i] > u["full"][i, inn] + .003 or self.cuts[food][i, inn]): inn = -1
            if inn >= 0:
                d = min(1, (u["full"][i, inn] - u["edge"][i]) / (u["full"][i, inn] - BOARD_Z))
                if d > c["slit"][i, inn]: c["slit"][i, inn] = d; c["up"][i, inn] = _turn(q[i, inn][None] * [1, -1, -1, -1], np.array([[0., 0, 1]]))[0]
            elif pressed: c["dent"][i], c["at"][i] = u["top"][i] - u["edge"][i], u["x"][i]
            c["inside"][i] = inn
        c["over"] &= (angle > .03) | (u["edge"] > u["tall"])

    def frame(self, i=0):
        """what goes in the run file for this moment"""
        s = self.state(i); r = lambda v: np.round(v, 3).tolist()
        out = dict(patty=round(worst(s["patty"]), 3), patty_sides=r(s["patty"]), flipped=min(s["patty"]) > .05, hot=round(float(self.hot[i]), 3),
                   toast=round(worst(s["toast"]), 3), toast_each=r(s["toast"]), melt=round(s["melt"], 3), stove=bool(self.stove[i]),
                   season=r(s["season"]), cut={k: round(v, 3) for k, v in s["cut"].items()},
                   sauce={k: round(v, 3) for k, v in s["sauce"].items()}, stack=s["stack"], plate=s["on_plate"])
        if self.drips[i]: out["drip"] = self.drips[i]
        if self.juice[i]: out["juice"] = self.juice[i]
        for k, c in self.chop.items():                     # dent: [how deep, where]. slit: [which, how deep, which way is up in the food]. loose: cut all the way
            if c["slit"][i].any() or c["dent"][i] > .0005:
                out.setdefault("chop", {})[k] = dict(dent=[round(float(c["dent"][i]), 4), round(float(c["at"][i]), 4)] if c["dent"][i] > .0005 else None, loose=np.flatnonzero(self.cuts[k][i]).tolist(),
                                                     slit=[[int(z), round(float(c["slit"][i, z]), 3), *r(c["up"][i, z])] for z in np.flatnonzero((c["slit"][i] > 0) & ~self.cuts[k][i])])
        return out


def worst(sides):
    """both sides have to be right, so the one furthest from perfect counts"""
    return float(max(sides, key=lambda v: abs(v - 1)))


def read_stack(pose, cuts, sauce):
    """Looks at where everything ended up. Returns layers bottom to top, how far off centre each is, slices used, on the plate or not."""
    base = pose["bottom"][0] if "bottom" in pose else np.array(PLATE)
    on_plate = bool(np.hypot(base[0] - PLATE[0], base[1] - PLATE[1]) < .08 and abs(base[2] - PLATE[2]) < .03)
    if "bottom" in pose and _up(pose["bottom"][1][None])[0] < .7: return [], {}, {}, False
    seen, count = {}, {}
    for name, (p, q) in pose.items():
        if name not in PIECES and name not in ITEMS or name in SAUCES + SHAKERS + ("jar_lid",): continue
        d = np.hypot(*(p - base)[:2])
        if d > .06 or p[2] < base[2] - .005 or p[2] > base[2] + .25: continue
        layer = name
        if name in PIECES:
            food, k = PIECES[name]; c = cuts[food]
            free = 0 < k < len(c) and c[k - 1] and c[k]   # a real slice, loose on both sides
            layer = {"pickle": "pickles"}.get(food, food) if free else food + " chunk"
        elif name in CUTS or name.startswith("pickle_"): layer = name + " whole"
        if layer == "top" and _up(q[None])[0] < .7: layer = "top upside down"
        seen.setdefault(layer, []).append(p); count[layer] = count.get(layer, 0) + 1
    if "bottom" not in seen: on_plate = on_plate and bool(seen)
    if len(seen) < 2 and "bottom" in seen: return ["bottom"], {"bottom": 0.}, count, on_plate
    order = sorted(seen, key=lambda l: np.mean([p[2] for p in seen[l]]))
    off = {l: round(float(np.hypot(*(np.mean(seen[l], 0) - base)[:2])), 4) for l in order}
    for s, bun, after in (("ketchup", "bottom", 1), ("mustard", "top", 0)):
        if bun in order and sauce[SAUCES.index(s)] > .1: order.insert(order.index(bun) + after, s); off[s] = off[bun]
    return order, off, count, on_plate


# ---- the score
WORTH = dict(buns=15, patty=20, seasoning=10, cheese=10, toppings=15, sauce=10, stack=10, plate=10)
NEED = dict(tomato=1, pickles=3, lettuce=1)


def _right(v, slack=.15):
    """1 when it's about perfect, 0 when raw or burnt"""
    d = abs(v - 1)
    return 1. if d <= slack else max(0., 1 - (d - slack) / (1 - slack))


def _in_order(stack):
    """longest run of layers that are in the right order"""
    t = np.zeros((len(stack) + 1, len(LAYERS) + 1), int)
    for a, x in enumerate(stack):
        for b, y in enumerate(LAYERS):
            t[a + 1, b + 1] = t[a, b] + 1 if x == y else max(t[a, b + 1], t[a + 1, b])
    return int(t[-1, -1])


def grade(s):
    """(parts 0-100 each, total 0-100). Only what's in the burger counts. Not on the plate = half."""
    st = s["stack"]; has = lambda l: l in st
    if len(st) == 0: return {k: 0 for k in WORTH}, 0
    both = lambda v: (np.mean(v) + min(v)) / 2         # one bad side drags it down
    p = {}
    p["buns"] = np.mean([has(b) * _right(t) for b, t in zip(SAUCE_ON, s["toast"])])
    p["patty"] = has("patty") * both([_right(v) for v in s["patty"]])
    p["seasoning"] = has("patty") * max(both([_right(v, .4) for v in side]) for side in s["season"]) * (max(v for side in s["season"] for v in side) <= 1.4)      # one good side is enough, too much on either one isn't
    p["cheese"] = has("cheese") * (.3 + .7 * min(1, s["melt"] / .85))
    p["toppings"] = np.mean([min(1, s["count"].get(k, 0) / n) if has(k) else 0 for k, n in NEED.items()])
    p["sauce"] = np.mean([has(k) * min(1, s["sauce"][k] / .85) for k in SAUCES])
    right, extra = _in_order(st), sum(l not in LAYERS for l in st)
    centred = np.mean([1 - min(1, max(0, s["off"].get(l, 0) - .012) / .048) for l in st])
    p["stack"] = max(0, right / len(LAYERS) - .1 * extra) ** 2 * (.5 + .5 * centred)
    p["plate"] = s["on_plate"] * right / len(LAYERS) * (1 - s["mess"])
    total = sum(p[k] * w for k, w in WORTH.items()) * (1 if s["on_plate"] else .5)
    return {k: round(100 * float(v)) for k, v in p.items()}, round(float(total))


def steps(s):
    """The 10 steps from Nyla's list. All True = he really made a burger."""
    st, c, ok = s["stack"], s["cut"], lambda v: .6 <= v <= 1.4
    sliced = lambda k: s["count"].get(k, 0) >= NEED[k]
    return {
        "food out of the fridge": s["did"]["fridge"],
        "lettuce and tomato cut": c["lettuce"] >= .6 and c["tomato"] >= .5,
        "pickle out and sliced": s["did"]["jar"] and c["pickle"] >= .6,
        "stove on": s["did"]["stove"],
        "patty seasoned": any(all(ok(v) for v in side) for side in s["season"]) and all(v <= 1.4 for side in s["season"] for v in side),      # one side is enough
        "patty cooked, flipped, cheese melted": all(ok(v) for v in s["patty"]) and s["melt"] >= .6,
        "buns toasted": all(ok(v) for v in s["toast"]),
        "sauce on": all(v >= .5 for v in s["sauce"].values()),
        "stacked right": st == LAYERS and all(sliced(k) for k in NEED),
        "on the plate": s["on_plate"] and st == LAYERS,
    }
