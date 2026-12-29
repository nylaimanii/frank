"""Every object alone, in the same physics Frank lives in. python -m unittest tests.test_objects"""
import unittest
import numpy as np
import mujoco
from mujoco import rollout
from frank import objects as O, cooking as C
from frank.body import TONGUE_PULL

HAND = 1.0          # newtons a sticky hand holds
FULL = mujoco.mjtState.mjSTATE_FULLPHYSICS


class World:
    """no Frank moving, he's parked out of the way. push() is a tongue or a hand with a known strength"""
    def __init__(self, names, **k):
        self.m = O.build(names, **k); self.d = mujoco.MjData(self.m); self.at = O.Index(self.m)
        self.d.qpos[:3] = [0, -1, .16]; mujoco.mj_forward(self.m, self.d); self.start = self.d.xpos.copy()

    def run(self, secs, push=None, each=None):
        for _ in range(int(secs / .005)):
            self.d.qfrc_applied[:] = 0
            for body, spot, force in (push(self) if push else []):
                b = self.m.body(body).id; p = self.d.xpos[b] + self.d.xmat[b].reshape(3, 3) @ np.array(spot, float)
                mujoco.mj_applyFT(self.m, self.d, np.array(force, float), np.zeros(3), p, b, self.d.qfrc_applied)
            mujoco.mj_step(self.m, self.d)
            if each: each(self)
        return self

    def angle(self, n): return float(self.d.qpos[self.at.joints[n][0]])
    def pos(self, n): return self.d.xpos[self.m.body(n).id]
    def up(self, n): return self.d.xmat[self.m.body(n).id][8]
    def moved(self, n): return float(np.linalg.norm(self.pos(n) - self.start[self.m.body(n).id]))


def toward(mouth, newtons):
    """a tongue can only pull toward the mouth"""
    def f(p): v = np.array(mouth, float) - p; return newtons * v / (np.linalg.norm(v) + 1e-9)
    return f


class Fridge(unittest.TestCase):
    names = ["fridge", "tomato", "lettuce", "patty", "cheese"]

    def test_stays_shut_and_food_stays_on_the_shelves(self):
        w = World(self.names).run(3); self.assertLess(abs(w.angle("fridge_door")), .02)
        for n in self.names[1:]: self.assertLess(w.moved(n), .02, n)

    def handle(self, newtons, mouth=(-1.95, .28, .25)):
        pull = toward(mouth, newtons)
        done = []
        def push(w):                               # lets go once the handle is at his face
            b = w.m.body("fridge_door").id; p = w.d.xpos[b] + w.d.xmat[b].reshape(3, 3) @ np.array([.54, -.055, .3])
            if np.linalg.norm(p - mouth) < .17: done.append(1)
            return [] if done else [("fridge_door", (.54, -.055, .3), pull(p))]
        return push

    def test_a_tenth_of_his_tongue_opens_it(self):
        w = World(self.names).run(1.5, self.handle(TONGUE_PULL / 10)); self.assertLess(w.angle("fridge_door"), -.5)
        a = w.angle("fridge_door"); w.run(2); self.assertLess(w.angle("fridge_door"), a + .1)        # stays open

    def test_a_hand_can_push_it_the_rest_of_the_way(self):
        w = World(self.names); w.d.qpos[w.at.joints["fridge_door"][0]] = -.6
        w.run(2, lambda w: [("fridge_door", (.5, .035, .3), w.d.xmat[w.m.body("fridge_door").id].reshape(3, 3) @ np.array([0, -HAND, 0]))])
        self.assertLess(w.angle("fridge_door"), -1.5)

    def test_food_comes_out_when_open(self):
        for n in self.names[1:]:
            w = World(self.names); w.d.qpos[w.at.joints["fridge_door"][0]] = -1.8; pull = toward((w.pos(n)[0], .42, .33), 2.5)
            near = []; w.run(1.5, lambda w: [(n, (0, 0, 0), pull(w.pos(n)))], lambda w: near.append(w.pos(n)[1])); self.assertLess(min(near), .5, n)


class Jar(unittest.TestCase):
    names = ["jar", "pickle", "pickle_b", "pickle_c"]

    def test_stands_there_closed(self):
        w = World(self.names).run(3)
        for n in self.names + ["jar_lid"]: self.assertLess(w.moved(n), .035 if "pickle" in n else .01, n)      # pickles lean on the glass
        f = C.Food(); f.step(.04, w.at.pose(w.d.qpos[None])); self.assertFalse(f.opened[0]); self.assertFalse(f.whole_pickle[0])

    def test_lid_survives_a_bump(self):
        w = World(self.names).run(.05, lambda w: [("jar_lid", (0, 0, 0), (0, -.5, 0))]).run(1)
        f = C.Food(); f.step(.04, w.at.pose(w.d.qpos[None])); self.assertFalse(f.opened[0])

    def test_lid_lifts_off(self):
        w = World(self.names).run(.4, lambda w: [("jar_lid", (0, 0, .007), (0, -.25, .9))])
        f = C.Food(); f.step(.04, w.at.pose(w.d.qpos[None])); self.assertTrue(f.opened[0]); self.assertGreater(w.up("jar"), .95)

    def test_tips_over_and_a_whole_pickle_rolls_out(self):
        pull = toward((-.35, .45, .42), 4.)
        w = World(self.names); f = C.Food(); tilt = []; f_ = lambda w: (f.step(.005, w.at.pose(w.d.qpos[None])), tilt.append(w.up("jar")))
        w.run(.5, lambda w: [("jar", (0, 0, .11), pull(w.pos("jar") + [0, 0, .11]))], f_).run(2, each=f_)
        self.assertLess(min(tilt), .3); self.assertTrue(f.opened[0]); self.assertTrue(f.whole_pickle[0])


class Stove(unittest.TestCase):
    def test_off_stays_off(self): self.assertLess(World(["stove"]).run(3).angle("knob"), .05)

    def test_weak_hand_turns_it_on_and_it_stays(self):
        w = World(["stove"]).run(1.5, lambda w: [("knob", (.08, -.03, .011), (0, 0, -.5))]); self.assertGreater(w.angle("knob"), 1.2)
        self.assertGreater(w.run(2).angle("knob"), 1.2)
        f = C.Food(); f.step(.04, {}, knob=[w.angle("knob")]); self.assertTrue(f.stove[0])

    def test_and_off_again(self):
        w = World(["stove"]); w.d.qpos[w.at.joints["knob"][0]] = 1.5
        w.run(1.5, lambda w: [("knob", (.08, -.03, 0), (.5, 0, .5))]); self.assertLess(w.angle("knob"), .8)

    def test_patty_lies_in_the_pan(self):
        w = World(["stove", "patty"], places={"patty": ((C.PAN[0], C.PAN[1], C.PAN[2] + .06), (1, 0, 0, 0))}).run(1.5)
        f = C.Food(); f.step(.04, w.at.pose(w.d.qpos[None])); p = w.pos("patty")[None]; self.assertTrue(f._in_pan(p, .014)[0])


def lying(food, seam):
    """in the groove, with this seam under the blade"""
    c = C.CUTS[food]; x = -1.0 - (c[seam][3] + c[seam][1]); return {food: ((x, C.LANE, C.BOARD_Z + max(p[0] for p in c) + .003), C.SIDEWAYS)}


class Board(unittest.TestCase):
    DOWN = staticmethod(lambda w: [("knife", (0, -.42, .02), (0, 0, -HAND * 2.2))])

    def test_blade_springs_back_up(self):
        w = World(["board"]); a = w.angle("knife"); w.run(1); self.assertGreater(w.angle("knife"), .5)
        w.run(.7, self.DOWN); self.assertLess(w.angle("knife"), .05); w.run(1.5); self.assertGreater(w.angle("knife"), .5)

    def test_pulling_down_a_bit_crooked_keeps_the_knife_there(self):
        w = World(["board"]).run(.5); w.run(.3, lambda w: [("knife", (0, -.43, -.10), (.4, 0, -1.5))]); self.assertLess(w.angle("knife"), .1); self.assertLess(abs(w.angle("knife_slide")), .005)

    def test_slices_hold_together_until_cut(self):
        for food in C.CUTS:
            w = World(["board", food], cut=[food], places=lying(food, 1)); last = len(C.CUTS[food]) - 1
            gap = lambda: np.linalg.norm(w.pos(f"{food}_0") - w.pos(f"{food}_{last}")); g = gap()
            w.run(1).run(.5, lambda w: [(f"{food}_0", (0, 0, 0), (0, 0, 3 * 9.81 * C.ITEMS[food]["mass"]))]); self.assertLess(abs(gap() - g), .012, food)

    def test_survives_being_thrown_around(self):
        """a yank from his tongue must never blow up the physics, that would ruin a training run"""
        for food in C.CUTS:
            for trial in range(6):
                w = World(["board", food], cut=[food], places=lying(food, 1)); rng = np.random.default_rng(trial); g = 9.81 * C.ITEMS[food]["mass"]
                for _ in range(8):
                    v = rng.normal(size=3); v = v / np.linalg.norm(v) * 8 * g + [0, 0, g]; w.run(.25, lambda w: [(f"{food}_0", (0, .02, 0), v)])
                self.assertEqual(sum(x.number for x in w.d.warning), 0, food); self.assertLess(np.abs(w.d.qvel).max(), 400, food)

    @staticmethod
    def look(b):
        def each(w): b.step(w.d.qpos[None], w.d.qvel[None]); w.d.eq_active[:] = b.on[0] > .5
        return each

    def push(self, food, seam, force, secs=.8, off=0):
        """one push with a known strength. says how low the knife was when the slice came off, the deepest dent, and what's cut"""
        w = World(["board", food], cut=[food], places=lying(food, seam)); b = O.Blade(w.m); q = [w.at.free[f"{food}_{k}"][0] for k in range(len(C.CUTS[food]))]; w.d.qpos[q] += off; got = dict(at=None, dent=0, cuts=0); look = self.look(b)
        def each(w):
            n = b.broken()[food][0].sum(); look(w); got["dent"] = max(got["dent"], b.dent[0, 0])
            if b.broken()[food][0].sum() > n: got["at"] = w.angle("knife"); got["cuts"] += 1; k = int(np.flatnonzero(b.broken()[food][0])[0]); h = C.CUTS[food]; got["miss"] = (w.pos(f"{food}_{k}")[0] + h[k][1] + w.pos(f"{food}_{k + 1}")[0] - h[k + 1][1]) / 2 + 1 - w.angle("knife_slide")
        w.run(.5, each=each).run(secs, lambda w: [("knife", (0, -.43, -.10), (0, 0, -force))], each).run(1, each=each); return w, b, got

    def test_nothing_comes_off_before_the_blade_is_on_the_board(self):
        for food in C.CUTS:
            for force in (2.5, 4):
                w, b, got = self.push(food, 1, force); self.assertEqual(got["cuts"], 1, food); self.assertLess(got["at"], .015, food)
                edge = C.HINGES["knife"]["at"][2] - .012 + .25 * np.tan(got["at"]); self.assertLess(edge - C.BOARD_Z, .005, food)      # really touching

    def test_too_soft_is_a_dent_and_medium_is_half_a_cut(self):
        for food in C.CUTS:
            w, b, got = self.push(food, 1, .4, .5); self.assertEqual(got["cuts"], 0, food)
        w, b, got = self.push("tomato", 1, .4, .5); self.assertGreater(got["dent"], .002); self.assertLess(b.slit[0].max(), .05)
        w, b, got = self.push("tomato", 1, 1, .5); self.assertEqual(got["cuts"], 0); self.assertGreater(b.slit[0].max(), .15); self.assertLess(b.slit[0].max(), .9)

    def test_a_loose_end_falls_over_on_the_board(self):
        for food in ("tomato", "lettuce"):
            w, b, got = self.push(food, 0, 2.5); w.run(1); q = w.d.qpos[w.at.free[f"{food}_0"][0]:][3:7]; self.assertGreater(abs(C._up(q[None])[0]), .8, food); self.assertGreater(w.pos(f"{food}_0")[2], C.BOARD_Z)

    def test_the_picture_shows_the_same_cut_as_the_physics(self):
        """cooking.Food reads dents and half cuts off a recording. it has to find what Blade did"""
        w = World(["board", "tomato"], cut=["tomato"], places=lying("tomato", 1)); b = O.Blade(w.m); look, f, seen, k = self.look(b), C.Food(1), [], [0]
        def each(w):
            look(w); k[0] += 1
            if k[0] % 2 == 0: f.step(.02, {n: (w.d.xpos[w.m.body(n).id][None], w.d.xquat[w.m.body(n).id][None]) for n in ["knife", *(f"tomato_{z}" for z in range(5))]}, cuts=b.broken()); seen.append((f.frame(), b.slit[0][0].copy()))
        w.run(.5, each=each).run(.35, lambda w: [("knife", (0, -.43, -.10), (0, 0, -1))], each); got = seen[-1][0]["chop"]["tomato"]; self.assertEqual(got["loose"], []); self.assertEqual(got["slit"][0][0], 1); self.assertLess(abs(got["slit"][0][1] - seen[-1][1][1]), .1)
        w.run(1, self.DOWN, each); self.assertEqual(seen[-1][0]["chop"]["tomato"]["loose"], [1]); self.assertEqual(sum("juice" in q for q, _ in seen), 1)

    def chop(self, food, seam):
        w = World(["board", food], cut=[food], places=lying(food, seam)); b = O.Blade(w.m)
        each = self.look(b); w.run(1, each=each); self.assertEqual(b.on[0, b.w[0]].min(), 1, food)                       # hanging above it cuts nothing
        w.run(.8, self.DOWN, each); return w, b

    def test_one_chop_one_cut_in_the_right_place(self):
        for food in C.CUTS:
            for seam in range(len(C.CUTS[food]) - 1):
                w, b, got = self.push(food, seam, 1.5); self.assertEqual(got["cuts"], 1, food); self.assertLess(abs(got["miss"]), .004, food)

    def test_two_chops_make_a_real_slice(self):
        for food in C.CUTS:
            w, b = self.chop(food, 0)
            each = self.look(b)
            w.run(1.5, each=each)                                                          # blade comes back up
            k = int(np.flatnonzero(~b.broken()[food][0])[0]); h = C.CUTS[food]; seam = (w.pos(f"{food}_{k}")[0] + h[k][1] + w.pos(f"{food}_{k + 1}")[0] - h[k + 1][1]) / 2
            for z in range(len(h)): w.d.qpos[w.at.free[f"{food}_{z}"][0]] -= seam + 1 - w.angle("knife_slide")
            w.run(.1, each=each).run(.8, self.DOWN, each).run(1, each=each); self.assertEqual(b.broken()[food][0].sum(), 2, food)
            w.run(.3, lambda w: [(f"{food}_{k}", (0, 0, 0), (0, 0, 1.))], each); self.assertGreater(w.pos(f"{food}_{k}")[2] - w.pos(f"{food}_{k + 1}")[2], .02, food)

    def test_knife_slides_so_the_food_can_stay_put(self):
        """chop, move the knife along, chop again. nobody touches the food"""
        for food in C.CUTS:
            w, b = self.chop(food, 1); n = len(C.CUTS[food]) - 1
            each = self.look(b)
            w.run(.8, each=each).run(.4, lambda w: [("knife", (0, -.43, -.10), (TONGUE_PULL / 18, 0, 0))], each); self.assertEqual(b.broken()[food][0].sum(), 1, food)
            self.assertGreater(w.angle("knife_slide"), .005); x = w.angle("knife_slide"); w.run(1); self.assertLess(abs(w.angle("knife_slide") - x), .004)   # stays where he leaves it
            h = C.CUTS[food]
            for _ in range(2):                              # to the nearest slice line that isn't cut yet
                w.run(.8, each=each); line = [(w.pos(f"{food}_{k}")[0] + h[k][1] + w.pos(f"{food}_{k + 1}")[0] - h[k + 1][1]) / 2 + 1 for k in np.flatnonzero(~b.broken()[food][0])]
                w.d.qpos[w.at.joints["knife_slide"][0]] = min(line, key=lambda v: abs(v - w.angle("knife_slide"))); w.run(.8, each=each).run(.6, self.DOWN, each)
            self.assertGreaterEqual(b.broken()[food][0].sum(), 2, food)

    def sides(self, w, food):
        """on which side of the blade every piece is"""
        return [np.sign(w.pos(f"{food}_{k}")[0] + 1 - w.angle("knife_slide")) for k in range(len(C.CUTS[food]))]

    def test_a_lowered_knife_shoves_food_and_never_slides_through_it(self):
        for food in C.CUTS:
            for way in (-1, 1):
                w = World(["board", food], cut=[food], places=lying(food, 1)); b = O.Blade(w.m); each = self.look(b); down = lambda w: [("knife", (0, -.42, .02), (0, 0, -HAND * 2.2))]
                c, q = C.CUTS[food], [w.at.free[f"{food}_{k}"][0] for k in range(len(C.CUTS[food]))]; x = [w.d.qpos[z] + 1 - w.angle("knife_slide") for z in q]
                w.d.qpos[q] += .012 - min(v - k[1] for v, k in zip(x, c)) if way > 0 else -.012 - max(v + k[1] for v, k in zip(x, c))          # 12 mm beside the blade
                w.run(.6, down, each); before = self.sides(w, food); self.assertEqual(before, [way] * len(q), food); x = w.pos(f"{food}_0")[0]
                w.run(.6, lambda w: down(w) + [("knife", (0, -.42, .02), (way * TONGUE_PULL / 4, 0, 0))], each); self.assertEqual(self.sides(w, food), before, f"{food} went through the blade")
                self.assertGreater(way * (w.pos(f"{food}_0")[0] - x), .01, food); self.assertEqual(b.broken()[food].sum(), 0, food)

    def test_it_has_to_be_lifted_over_before_it_can_move_to_the_next_slice(self):
        """right after a cut the blade stands between the slices. pulled sideways while it comes up, it shoves them, it doesn't pass through"""
        for food in C.CUTS:
            for way in (-1, 1):
                w, b = self.chop(food, 1); each = self.look(b); c = C.CUTS[food]; q = [w.at.free[f"{food}_{k}"][0] for k in range(len(c))]; bad = []; before = self.sides(w, food)
                def watch(w):
                    each(w); P = np.stack([w.d.qpos[x:x + 7] for x in q])[None]; u = C.under_blade(food, P[..., :3], P[..., 3:], b.on[:, b.w[0]] > .5, b.slit[0], np.array([w.angle("knife")]), np.array([w.angle("knife_slide")]))
                    if u["edge"][0] < C.BOARD_Z + .6 * 2 * c[1][0]: bad.extend(k for k, (m, n) in enumerate(zip(before, self.sides(w, food))) if m != n)
                w.run(.5, lambda w: [("knife", (0, -.42, .02), (way * TONGUE_PULL / 6, 0, 0))], watch); self.assertEqual(bad, [], food)

    def test_pushing_hard_on_the_round_end_never_goes_through(self):
        for food in C.CUTS:
            c = C.CUTS[food]; w = World(["board", food], cut=[food], places=lying(food, 0)); b = O.Blade(w.m); each = self.look(b); q = [w.at.free[f"{food}_{k}"][0] for k in range(len(c))]; w.d.qpos[q] += c[0][1]*1.2 + .012; low = [9]
            w.run(.5, each=each)
            def deep(w):
                each(w); P = np.stack([w.d.qpos[x:x + 7] for x in q])[None]; u = C.under_blade(food, P[..., :3], P[..., 3:], b.on[:, b.w[0]] > .5, b.slit[0], np.array([w.angle("knife")]), np.array([w.angle("knife_slide")]))
                if b.phase[0, 0] == 1 and abs(u["off"][0]) > b.near(food): low[0] = min(low[0], u["edge"][0] - u["top"][0])
            w.run(.8, lambda w: [("knife", (0, -.43, -.10), (0, 0, -4))], deep); self.assertEqual(b.broken()[food].sum(), 0, food); self.assertGreater(low[0], -.022, food)

    def test_the_tilted_blade_stops_on_food_lying_flat(self):
        """on its face the food is wide, and the edge meets it nearer to the hinge than its middle. the skin has to hold it there"""
        c = C.CUTS["tomato"]; w = World(["board", "tomato"], cut=["tomato"], places=lying("tomato", 0)); b = O.Blade(w.m); q = [w.at.free[f"tomato_{k}"][0] for k in range(len(c))]
        x = np.array([w.d.qpos[i] for i in q]); z = C.BOARD_Z + x.max() + c[x.argmax()][1]
        for i, v in zip(q, x): w.d.qpos[i] = -1; w.d.qpos[i + 2] = z - v; w.d.qpos[i + 3:i + 7] = (0, 1, 0, 0)
        top = z - x.min() + c[x.argmin()][1]; hy, hz = C.HINGES["knife"]["at"][1:]; near = hy - w.d.qpos[q[0] + 1] - c[x.argmin()][0]; j = w.at.joints["knife"][0]
        for lift, held in ((.03, 0), (.006, 0), (-.01, 1)):         # the edge above it, just above it, 1 cm in it
            w.d.qpos[j] = np.arctan((top + lift - hz + b.EDGE) / near); b.step(w.d.qpos[None], w.d.qvel[None]); self.assertEqual(b.on[0, b.hold].any(), held, lift)

    def test_the_blade_cant_slip_in_from_the_side(self):
        """low beside the food, then it slides in near a slice line. the skin has to hold it, or it falls right through without cutting"""
        for food in ("lettuce", "tomato"):
            w = World(["board", food], cut=[food], places=lying(food, 1)); b = O.Blade(w.m); q, v = w.d.qpos[None].copy(), w.d.qvel[None].copy(); s, j = w.at.joints["knife_slide"][0], w.at.joints["knife"][0]
            P = lambda: q[0, [list(range(w.at.free[f"{food}_{k}"][0], w.at.free[f"{food}_{k}"][0] + 7)) for k in range(len(C.CUTS[food]))]]
            best = None
            for x in np.arange(-.06, .06, .001):
                for a in np.arange(.05, .55, .01):
                    lr = np.minimum(*b.past(0, P(), -1 + x, a)).max(); up = b.section(0, P(), -1 + x, a)[0].max(); u = C.under_blade(food, P()[None, :, :3], P()[None, :, 3:], np.ones((1, len(C.CUTS[food]) - 1), bool), b.slit[0], np.array([a]), np.array([x]))
                    if lr > .010 and .015 < up < .035 and u["k"][0] >= 0 and .004 < abs(u["off"][0]) < b.near(food): best = x, a
            self.assertIsNotNone(best, food); q[0, j] = best[1]; q[0, s] = -.3; b.step(q, v); q[0, s] = best[0]; b.step(q, v); self.assertTrue(b.on[0, b.hold].any(), food)

    def test_food_that_gets_into_the_blade_from_below_is_pushed_out(self):
        """the blade is up and still, and he shoves the food into it. nothing is "under" the blade then, but it's in there all the same"""
        w = World(["board", "lettuce"], cut=["lettuce"], places=lying("lettuce", 1)); K = len(C.CUTS["lettuce"]); b = O.Blade(w.m); r = np.random.default_rng(0); n = 0; j = w.at.joints["knife"][0]; hy, hz = C.HINGES["knife"]["at"][1:]
        for _ in range(4000):
            q, v = w.d.qpos[None].copy(), w.d.qvel[None].copy(); b.reset(np.arange(1)); b.on[0, b.w[0]] = 0; q[0, j] = .55; t = r.normal(size=4); a = w.at.free["lettuce_0"][0]; q[0, a:a + 3] = -1 + r.uniform(-.02, .02), hy - r.uniform(.03, .3), hz + r.uniform(-.08, .08); q[0, a + 3:a + 7] = t / np.linalg.norm(t)
            for k in range(1, K): q[0, w.at.free[f"lettuce_{k}"][0]] = 1 + k
            P = np.stack([q[0, w.at.free[f"lettuce_{k}"][0]:][:7] for k in range(K)]); u = C.under_blade("lettuce", P[None, :, :3], P[None, :, 3:], np.zeros((1, K - 1), bool), b.slit[0], np.array([.55]), np.array([0.]))
            if u["cover"][0] and u["edge"][0] < u["top"][0] + .004 or np.minimum(*b.past(0, P, -1, .55))[0] < .013: continue
            n += 1; q[0, a] += .3; b.step(q, v); q[0, a] -= .3; b.step(q, v); self.assertGreater(abs(v[0, w.at.free["lettuce_0"][1]] - v[0, w.at.joints["knife_slide"][1]]), .04)      # NUDGE is .05, the old blade did nothing at all
        self.assertGreater(n, 5)

    def test_cuts_work_in_the_fast_batch_physics(self):
        """the trainer runs many Franks through rollout. each needs its own cuts"""
        m = O.build(["board", "tomato"], cut=["tomato"], places=lying("tomato", 1)); d = mujoco.MjData(m); s = np.zeros(mujoco.mj_stateSize(m, FULL)); mujoco.mj_getState(m, d, s, FULL)
        b = O.Blade(m, 2); b.on[1, b.w[0]] = 0; s = np.repeat(s[None], 2, 0); a = b.at.free["tomato_4"]; s[:, 1 + m.nq + a[1]] = .5
        ctrl = np.concatenate([np.zeros((2, m.nu)), b.on], 1)[:, None].repeat(60, 1)
        out, _ = rollout.rollout(m, [mujoco.MjData(m)], s, ctrl, control_spec=O.Blade.spec); q = out[:, -1, 1:]
        gap = q[:, a[0]] - q[:, b.at.free["tomato_0"][0]]; self.assertLess(abs(gap[0] - .066), .006); self.assertGreater(gap[1], .08)


class RulesTest(unittest.TestCase):
    def test_finds_floating_and_going_through(self):
        w = World(["patty", "cheese"]); R = O.Rules(w.m); w.run(1); self.assertEqual(R.look(w.d), [])
        w.d.qpos[w.at.free["cheese"][0]:][:3] = w.pos("patty"); mujoco.mj_forward(w.m, w.d); self.assertTrue(any(x.startswith("through") for x in R.look(w.d)))
        w.d.qpos[w.at.free["cheese"][0] + 2] += .3; w.d.qvel[:] = 0; w.d.qfrc_applied[w.at.free["cheese"][1] + 2] = 9.81 * C.ITEMS["cheese"]["mass"]; mujoco.mj_forward(w.m, w.d); self.assertIn("floats: cheese", R.look(w.d))


class Loose(unittest.TestCase):
    def test_the_tongue_doesnt_go_through_the_cheese(self):
        """it pulled from 2 mm away with nothing pushing back, the 20 g slice jumped onto the tongue and hung on it like on a skewer"""
        m = O.build(["stove", "cheese"]); at = [i for i in range(m.npair) if {m.geom(m.pair_geom1[i]).name, m.geom(m.pair_geom2[i]).name} == {"tongue_tip", "cheese"}]
        self.assertEqual(len(at), 1); self.assertEqual(m.pair_gap[at[0]], 0)

    def test_everything_on_the_counter_stays_put(self):
        names = ["bun_board", "bottom", "top", "ketchup", "mustard", "salt", "pepper", "plate"]; w = World(names).run(3)
        for n in w.at.free: self.assertLess(w.moved(n), .02, n)

    def test_his_tongue_can_lift_every_one(self):
        for n in ITEMS_LIFT:
            w = World([n]); start = w.pos(n)[2]; w.run(.4, lambda w: [(n, (0, 0, 0), (0, 0, TONGUE_PULL / 6))]); self.assertGreater(w.pos(n)[2], start + .05, n)

    def test_shaker_salts_the_patty(self):
        """tipped onto its side and shaken, the way a tongue can hold it"""
        m = O.build(["salt", "patty"]); at = O.Index(m); f = C.Food(); q = m.qpos0.copy(); a, b = at.free["salt"][0], at.free["patty"][0]
        q[b:b + 3] = [.0, .75, C.TOP + .014]
        for k in range(50):
            q[a:a + 7] = [-.05, .75, .52 + .012 * (k % 2), .7071, 0, .7071, 0]; f.step(.04, at.pose(q[None]))
        self.assertTrue(.6 < f.season[0, 1, 0] < 1.4)

    def test_sauce_room(self):
        """the ketchup first, then the mustard, and only when enough is on it and the bottle is down again"""
        from frank.sauce import SauceEnv, STAND, BUNS
        e = SauceEnv(1, 10, 20, seed=0, threads=1); f = e.fd; self.assertEqual((int(e.w[0]), int(e.job[0])), (0, 1)); self.assertFalse(e.fin().any())
        f.sauced[:, 0] = True; self.assertEqual(e.fin()[0].tolist(), [True, False]); a = 1 + 22; z = e.s[0, a + 2]; e.s[0, a + 2] = .6; self.assertFalse(e.fin()[0, 0]); e.s[0, a + 2] = z      # still in the air
        e.new_target(np.arange(1)); self.assertEqual(int(e.w[0]), 1); f.sauced[:, 1] = True; e.mix(); e.lies[:] = 9; e.plan(); self.assertTrue(e.good_[0]); self.assertFalse(e.did[0])
        m = SauceEnv(1, 10, 20, seed=0, threads=1, small=10.2); self.assertEqual(int(m.w[0]), 1); self.assertGreater(m.fd.sauce[0, 0], .9)
        for k in range(4): self.assertGreater(np.abs(e.real(k)[0, 0] - .55), .43 + .06)          # nothing lies on the edge of the stove, it would tip


class Buns(unittest.TestCase):
    def test_planner(self):
        """stove, bottom in, wait, out, top in, wait, out. only from where things are, so a job that failed comes again"""
        from frank.buns import BunEnv, SPOTS, HALF, DOWN
        e = BunEnv(1, 9, 20, seed=0, threads=1); s = e.s[0]; f = e.fd; job = lambda: tuple(int(x[0]) for x in e.next())
        def put(k, xy, z, q): a = 1 + 36 + 7 * k; s[a:a + 2] = xy; s[a + 2] = z + HALF[k]; s[a + 3:a + 7] = q
        side = lambda k, q=None: put(k, SPOTS[k], C.TOP + .005, DOWN[k] if q is None else q); pan = lambda k, q=None: put(k, C.PAN[:2], C.PAN[2], DOWN[k] if q is None else q)
        side(0); side(1); self.assertEqual(job(), (0, 0, 0)); f.stove[:] = True; self.assertEqual(job(), (4, 0, 0)); pan(0); self.assertEqual(job(), (5, 0, 0)); pan(0, DOWN[1]); self.assertEqual(job(), (4, 0, 0))      # upside down: again
        pan(0); f.toast[0, 0] = .7; self.assertEqual(job(), (4, 0, 1)); side(0); self.assertEqual(job(), (4, 1, 0)); pan(1); self.assertEqual(job()[0], 5); f.toast[0, 1] = 1; self.assertEqual(job(), (4, 1, 1)); e.busy_with[:] = -1; e.plan(); self.assertFalse(e.good_[0])
        side(1); e.plan(); self.assertTrue(e.good_[0]); f.toast[0, 0] = 1.5; e.plan(); self.assertFalse(e.good_[0])

    def test_tongue_through_a_bun(self):
        """a tongue inside a bun is seen, one that only touches it isn't. and the tongue feels every light thing the firm way"""
        import mujoco
        from frank.buns import BunEnv
        e = BunEnv(1, 9, 20, seed=0, threads=1); s = e.s[0]; s[1 + 20] = .2; _, mouth, tip, _, _ = e.chase(); way = (tip - mouth)[0] / np.linalg.norm(tip - mouth)
        for k in (0, 1):
            a = 1 + 36 + 7 * k; keep = s[a:a + 7].copy(); s[a:a + 3] = mouth[0] + way * .12; self.assertTrue(e.through()[0]); s[a:a + 3] = tip[0] + way * .09; self.assertFalse(e.through()[0]); s[a:a + 7] = keep
        pairs = {frozenset(e.m.geom(int(g)).name for g in (e.m.pair_geom1[i], e.m.pair_geom2[i])) for i in range(e.m.npair)}
        for b in ("bottom", "top"): self.assertIn(frozenset(("tongue_tip", b)), pairs)


class Burger(unittest.TestCase):
    """the whole-burger kitchen, lesson 12"""
    def test_alone_or_together(self):
        """with the same moves every frog has exactly the same try alone as in a batch. once one frog's ketchup counted as everybody's seasoning, and the numbers looked twice as good"""
        from frank.burger import BurgerEnv, KEEP, C as food, PAN, HALF, UP, PLATE, THINGS, DOWN
        def put(e, i, n, xy, z, q): a = 23 + 7 * THINGS.index(n); e.s[i, a:a + 2] = xy; e.s[i, a + 2] = z + HALF[n]; e.s[i, a + 3:a + 7] = q
        def ready(e, i, part):          # one frog on the ketchup, one on the patty, one at the stove, one with the bun in the pan
            if part != "stove": put(e, i, "bottom", PLATE, food.PLATE[2], UP); e.fd.toast[i, 0] = .8
            if part == "patty": put(e, i, "patty", PAN[:2], PAN[2], UP); e.fd.sauced[i, 0] = True; e.fd.season[i, 1] = .2
            if part == "turn bottom": put(e, i, "bottom", PAN[:2], PAN[2], DOWN)
            e.go(np.array([i]), np.array([part], object))
        parts = ["ketchup", "patty", "stove", "turn bottom"]; e = BurgerEnv(4, 12, 20, seed=1); s0 = e.s.copy(); g = np.random.default_rng(0); acts = g.normal(0, .4, (60, 4, 17)).astype(np.float32); seen = []
        for i, p in enumerate(parts): ready(e, i, p)
        for k in range(60):
            if k == 30: e.go(np.array([0]), np.array(["ketchup"], object))          # he starts the ketchup again: nobody else may notice
            seen.append((e.obs().copy(), e.s.copy())); e.step(acts[k])
        for i, p in enumerate(parts):
            x = BurgerEnv(1, 12, 20, seed=9); x.s[:] = s0[i:i + 1]; ready(x, 0, p)
            for k in range(60):
                if k == 30 and i == 0: x.go(np.array([0]), np.array(["ketchup"], object))
                np.testing.assert_allclose(x.obs()[0], seen[k][0][i], atol=1e-5, err_msg=f"{p} {k}"); np.testing.assert_allclose(x.s[0], seen[k][1][i], atol=1e-9); x.step(acts[k][i:i + 1])
            for q in KEEP: np.testing.assert_allclose(getattr(x.fd, q)[0], getattr(e.fd, q)[i], atol=1e-9, err_msg=f"{p} {q}")

    def test_full(self):
        """lesson 13: lettuce, tomato, the pickle beside it, then the top half. in this order, from what's in front of him, and the finished burger reads right"""
        from frank.burger import BurgerEnv, C as food, PAN, HALF, UP, DOWN, PLATE, SLICES, THINGS, PARTS, STOP
        for l, k in ((12, -.34), (13, -.36)): x = BurgerEnv(4, l, 5, seed=2); self.assertLess(np.abs(x.real("ketchup")[:, 0] - k).max(), .011)          # lesson 12 keeps its own places
        self.assertEqual(BurgerEnv(1, 12, 5).all, THINGS); e = BurgerEnv(1, 13, 20, seed=1); f = e.fd; job = lambda: e.next()[0]; self.assertEqual(e.all, THINGS + SLICES); self.assertEqual(e.lost()[0], "")
        def put(n, xy, z, q=UP): a = 23 + 7 * e.all.index(n); e.s[0, a:a + 2] = xy; e.s[0, a + 2] = z + HALF[n]; e.s[0, a + 3:a + 7] = q
        def on(n, dx=0, dy=0, dz=0, q=UP): g = e.spot(n)[0]; put(n, (g[0] + dx, g[1] + dy), g[2] - HALF[n] + dz, q)
        z = food.PLATE[2]; f.stove[:] = True; f.toast[:] = .8; f.season[0, 1] = .8; f.patty[:] = .9; f.melt[:] = .8; f.sauced[0, 0] = True
        put("bottom", PLATE, z); put("patty", PLATE, z + .024, DOWN); put("cheese", PLATE, z + .052); self.assertEqual(job(), "mustard"); f.sauced[0, 1] = True
        self.assertEqual(job(), "lettuce"); on("lettuce_1", dx=.04); self.assertEqual(job(), "lettuce"); on("lettuce_1", q=DOWN); self.assertEqual(job(), "tomato")          # both sides of a slice are the same
        on("tomato_2"); self.assertEqual(job(), "pickle"); on("pickle_2", dy=.072, dz=.0126); self.assertEqual(job(), "pickle"); on("pickle_2"); self.assertEqual(job(), "top in")          # on top of the tomato it doesn't count
        put("top", PAN[:2], PAN[2]); self.assertEqual(job(), "top out"); on("top"); self.assertEqual(job(), STOP); self.assertTrue(e.burger()[0]); keep = e.s.copy()
        st = food.read_stack({m: (p[0], q[0]) for m, (p, q) in e.pose().items()}, {k: v[0] for k, v in f.cuts.items()}, f.sauce[0]); self.assertEqual(set(st[0]), {"bottom", "ketchup", "patty", "cheese", "lettuce", "tomato", "pickles", "mustard", "top"}); self.assertTrue(st[3])
        on("top", q=DOWN); self.assertFalse(e.burger()[0]); e.s[:] = keep; put("pickle_2", (-.88, .72), food.TOP); self.assertFalse(e.burger()[0]); put("tomato_2", (0., -.5), 0); self.assertEqual(e.lost()[0], "tomato_2 on the floor")
        for n in SLICES: self.assertIn(n, [e.m.geom(int(g)).name for g in e.m.pair_geom2])          # his tongue feels them the firm way

    def test_no_pickle(self):
        """lettuce and tomato only, its own setting. the burger says what's really on it"""
        from frank.burger import BurgerEnv, C as food, PAN, UP, DOWN, PLATE, HALF, STOP
        self.assertTrue(BurgerEnv(1, 13, 5).pickle); e = BurgerEnv(1, 13, 20, seed=1, pickle=False); f = e.fd; job = lambda: e.next()[0]; g = e.m.geom("pickle_2"); self.assertEqual((int(g.contype[0]), int(g.conaffinity[0])), (0, 0)); self.assertNotIn("pickle", e.views); self.assertNotIn(g.id, [int(x) for x in e.m.pair_geom2])          # his tongue can't feel it either
        def put(n, xy, z, q=UP): a = 23 + 7 * e.all.index(n); e.s[0, a:a + 2] = xy; e.s[0, a + 2] = z + HALF[n]; e.s[0, a + 3:a + 7] = q
        z = food.PLATE[2]; f.stove[:] = True; f.toast[:] = .8; f.season[0, 1] = .8; f.patty[:] = .9; f.melt[:] = .8; f.sauced[:] = True; put("bottom", PLATE, z); put("patty", PLATE, z + .024, DOWN); put("cheese", PLATE, z + .052); self.assertEqual(job(), "lettuce")
        for n, then in (("lettuce_1", "tomato"), ("tomato_2", "top in")): p = e.spot(n)[0]; self.assertAlmostEqual(p[1], PLATE[1]); put(n, p[:2], p[2] - HALF[n]); self.assertEqual(job(), then)
        put("top", PAN[:2], PAN[2]); self.assertEqual(job(), "top out"); p = e.spot("top")[0]; put("top", p[:2], p[2] - HALF["top"]); self.assertEqual(job(), STOP); self.assertTrue(e.burger()[0])
        st = food.read_stack({m: (p[0], q[0]) for m, (p, q) in e.pose().items()}, {k: v[0] for k, v in f.cuts.items()}, f.sauce[0])[0]; self.assertNotIn("pickles", st); self.assertIn("tomato", st); put("pickle_2", (0., -.5), 0); self.assertEqual(e.lost()[0], "")

    def test_still_right(self):
        """with everything on it, it only counts when it's still a burger half a second after he let go"""
        from frank.burger import BurgerEnv, UP, ACT, KEEP; z = np.load("frank/starts_full.npz")
        def room():
            e = BurgerEnv(1, 13, 20, seed=1, pickle=False); e.s[:] = z["lettuce"][:1]; i = np.arange(1); [getattr(e.fd, k).__setitem__(slice(None), z["lettuce|" + k][:1]) for k in KEEP]; e.sliced(i); e.fd.toast[:] = 1; e.s[:, 1] = 1.9; e.s[:, 2] = -.6
            for x in [*e.slices, "top"]: a = 23 + 7 * e.all.index(x); e.s[:, a:a + 3] = e.spot(x) + [0, 0, .001]; e.s[:, a + 3:a + 7] = UP
            e.s[:, 1 + e.nq:] = 0; e.fd.pose = e.pose(); e.go(i, np.full(1, "top out", object)); return e
        def run(e, n):
            for k in range(n): e.obs(); e.step(np.zeros((1, ACT), np.float32))
        e = room(); k = 0
        while not e.win[0] and k < 100: k += 1; run(e, 1)
        self.assertTrue(e.win[0]); self.assertGreater(e.right[0], 12); self.assertTrue(e.burger()[0])
        e = room()
        while e.right[0] < 5: run(e, 1)
        e.s[0, 23 + 7 * e.all.index("top")] += .04; run(e, 40); self.assertFalse(e.win[0]); self.assertEqual(e.right[0], 0)          # slid off its place in between

    def test_mustard(self):
        """only what lands on the cheese counts, and the cheese takes it along"""
        from frank.cooking import Food, GRID
        f = Food(3); f.sauce_on = ["bottom", "cheese"]; up = np.tile([1., 0, 0, 0], (3, 1)); down = np.tile([0., 1, 0, 0], (3, 1)); c = np.tile([0., .78, .43], (3, 1)); q = up.copy(); q[2] = down[2]          # the third cheese lies on its other side, that's fine too
        for k in range(60):
            b = c + [0, 0, .14]; b[1, 0] += .2; b[:, 1] += .03 * np.sin(k * .8)          # the second frog shakes it next to the burger
            f.pose = {"cheese": (c, q), "mustard": (b, down)}; f._sauce(.04, "mustard")
        self.assertGreater(f.sauce[0, 1], .2); self.assertEqual(f.sauce[1, 1], 0); self.assertGreater(f.sauce[2, 1], .2); self.assertTrue(all(d[1] == "cheese" for d in f.drips[0])); self.assertTrue(all(d[1] == "" for d in f.drips[1])); self.assertEqual(f.sauce[:, 0].max(), 0)

    def test_who(self):
        """every part gets the brains it learned with, and nobody else's"""
        from frank.burger import BurgerEnv
        want = {"stove": {"stove", "walk"}, "bottom in": {"bun_in", "walk"}, "wait bottom": {"wait"}, "turn bottom": {"flip"}, "bottom out": {"bun_out", "walk"}, "ketchup": {"ketchup"}, "patty in": {"bun_in", "walk"},
                "patty": {"season", "walk", "season2", "putdown", "stove", "flip", "cheese", "wait"}, "patty out": {"patty_out"}, "top in": {"bun_in", "walk"}, "wait top": {"wait"}, "top out": {"top_out"}, "mustard": {"mustard", "wait"}}
        e = BurgerEnv(13, 12, 20, seed=1); e.go(np.arange(13), np.array(list(want), object))
        for k in range(30):
            e.obs(); who = e.who()
            for p, w in zip(e.on, who): self.assertIn(w, want[p], p)
            if k == 0: e.s[list(want).index("top in"), 21] = .25; self.assertEqual(e.who()[list(want).index("top in")], "bun_in")          # his tongue is still out: in first, then walk
            e.step(np.zeros((13, 17), np.float32))

    def test_plan(self):
        """only from what's in front of him"""
        from frank.burger import BurgerEnv, C as food, PAN, HALF, UP, DOWN, PLATE, THINGS
        e = BurgerEnv(1, 12, 20, seed=1); f = e.fd; job = lambda: e.next()[0]
        self.assertEqual(BurgerEnv(3, 12, 20, seed=2).lost().tolist(), [""] * 3)          # nothing has fallen yet, so nobody has lost
        def put(n, xy, z, q): a = 23 + 7 * THINGS.index(n); e.s[0, a:a + 2] = xy; e.s[0, a + 2] = z + HALF[n]; e.s[0, a + 3:a + 7] = q
        self.assertEqual(job(), "stove"); f.stove[:] = True; self.assertEqual(job(), "bottom in"); put("bottom", PAN[:2], PAN[2], DOWN); self.assertEqual(job(), "wait bottom"); f.toast[0, 0] = .7; self.assertEqual(job(), "turn bottom")
        put("bottom", PAN[:2], PAN[2], UP); self.assertEqual(job(), "bottom out"); put("bottom", PLATE, food.PLATE[2], UP); self.assertEqual(job(), "patty in"); put("patty", PAN[:2], PAN[2], UP); self.assertEqual(job(), "patty"); f.season[0, 1] = .8; self.assertEqual(job(), "ketchup"); f.sauced[0, 0] = True; self.assertEqual(job(), "patty"); f.season[0, 1] = 0
        q = PLATE; z = food.PLATE[2]; keep = e.s.copy(); f.patty[:] = .9; f.season[0, 1] = .8; f.melt[:] = .8; put("cheese", PAN[:2], PAN[2] + .028, UP); self.assertEqual(job(), "patty out")
        put("patty", q, z + .024, DOWN); put("cheese", q, z + .052, UP); self.assertEqual(job(), "mustard"); f.sauced[0, 1] = True; self.assertEqual(job(), "top in"); put("cheese", (q[0] + .06, q[1]), z + .052, UP); self.assertNotEqual(job(), "top in"); put("cheese", q, z + .052, UP)
        put("top", PAN[:2], PAN[2], UP); self.assertEqual(job(), "wait top"); f.toast[0, 1] = .7; self.assertEqual(job(), "top out"); put("top", q, z + .024 + .028 + .014, UP); self.assertEqual(job(), "over"); put("top", q, z + .024 + .028 + .014, DOWN); self.assertNotEqual(job(), "over"); put("top", q, z + .024 + .028 + .044, UP); self.assertNotEqual(job(), "over"); put("top", q, z + .024 + .028 + .014, UP); put("bottom", q, z, DOWN); self.assertNotEqual(job(), "over")          # the bun upside down: that's not a burger
        e.s[:] = keep; f.season[:] = 0
        put("salt", (0., -.5), 0, UP); self.assertEqual(e.lost()[0], "salt on the floor"); f.season[0, 1] = .8; self.assertEqual(e.lost()[0], ""); put("patty", (0., -.5), 0, UP); self.assertEqual(e.lost()[0], "patty on the floor")


ITEMS_LIFT = ["bottom", "top", "ketchup", "mustard", "salt", "pepper", "cheese", "patty"]
if __name__ == "__main__": unittest.main()
