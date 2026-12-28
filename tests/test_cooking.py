"""python -m unittest discover tests"""
import copy, unittest
import numpy as np
import mujoco
from frank import cooking as C
from frank.cooking import Food, grade, steps, ITEMS, PAN, PLATE, LAYERS, TOP, COOK

UP, DOWN = (1, 0, 0, 0), (0, 1, 0, 0)


def perfect():
    return dict(patty=[1, 1], toast=[1, 1], melt=1, season=[[1, 1], [1, 1]], sauce=dict(ketchup=1, mustard=1), mess=0,
                cut=dict(lettuce=1, tomato=1, pickle=1), count=dict(tomato=3, pickles=4, lettuce=1),
                stack=list(LAYERS), off={}, on_plate=True, did=dict(fridge=True, jar=True, stove=True))


def but(**k):
    s = copy.deepcopy(perfect()); s.update(k); return s


def at(x, y, z, q=UP, n=1):
    return np.tile(np.array([x, y, z], float), (n, 1)), np.tile(np.array(q, float), (n, 1))


def in_pan(name, q=UP): return at(PAN[0], PAN[1], PAN[2] + ITEMS[name]["size"][1], q)


class Grade(unittest.TestCase):
    def test_perfect(self):
        parts, total = grade(perfect())
        self.assertEqual(total, 100); self.assertTrue(all(v == 100 for v in parts.values())); self.assertTrue(all(steps(perfect()).values()))

    def test_worth_adds_up(self): self.assertEqual(sum(C.WORTH.values()), 100)

    def test_empty_plate(self):
        self.assertEqual(grade(but(stack=[], count={}))[1], 0)
        self.assertEqual(grade(Food().state())[1], 0)

    def bad(self, part, below, step=None, **k):
        parts, total = grade(but(**k)); self.assertLess(parts[part], below); self.assertLess(total, 100)
        if step: self.assertFalse(steps(but(**k))[step])

    def test_raw_patty(self): self.bad("patty", 1, "patty cooked, flipped, cheese melted", patty=[0, 0])
    def test_never_flipped(self): self.bad("patty", 30, "patty cooked, flipped, cheese melted", patty=[1, 0])
    def test_burnt_patty(self): self.bad("patty", 1, patty=[2, 2])
    def test_burnt_bun(self): self.bad("buns", 51, "buns toasted", toast=[1, 2])
    def test_only_one_bun_toasted(self): self.bad("buns", 51, "buns toasted", toast=[1, 0])
    def test_cold_cheese(self): self.bad("cheese", 31, melt=0)
    def test_no_seasoning(self): self.bad("seasoning", 1, "patty seasoned", season=[[0, 0], [0, 0]])
    def test_way_too_much_seasoning(self): self.bad("seasoning", 1, "patty seasoned", season=[[2, 2], [2, 2]])
    def test_seasoned_one_side(self):
        """Nyla, dec 28: one side is enough. but really with both, and not too much anywhere"""
        for side in ([[1, 1], [0, 0]], [[.2, 0], [.7, 1.3]]): self.assertTrue(steps(but(season=side))["patty seasoned"])
        self.assertEqual(grade(but(season=[[1, 1], [0, 0]]))[0]["seasoning"], 100)
    def test_seasoned_only_salt(self): self.bad("seasoning", 60, "patty seasoned", season=[[1, 0], [0, 1]])
    def test_one_side_way_too_much(self): self.bad("seasoning", 1, "patty seasoned", season=[[1, 1], [1.5, 0]])
    def test_no_pickles(self): self.bad("toppings", 70, "stacked right", stack=[l for l in LAYERS if l != "pickles"], count=dict(tomato=3, lettuce=1))
    def test_whole_pickle(self): self.bad("toppings", 70, "stacked right", stack=[l if l != "pickles" else "pickle whole" for l in LAYERS], count=dict(tomato=3, lettuce=1))
    def test_sauce_missing(self): self.bad("sauce", 51, "sauce on", sauce=dict(ketchup=1, mustard=0))
    def test_messy(self): self.bad("plate", 51, mess=.5)
    def test_crooked(self): self.bad("stack", 60, off={l: .06 for l in LAYERS})

    def test_wrong_order(self):
        s = list(LAYERS); s[2], s[3] = s[3], s[2]
        self.bad("stack", 80, "stacked right", stack=s)
        self.assertLess(grade(but(stack=LAYERS[::-1]))[0]["stack"], 5)

    def test_not_on_the_plate(self):
        self.assertLessEqual(grade(but(on_plate=False))[1], 50); self.assertFalse(steps(but(on_plate=False))["on the plate"])


class Cooking(unittest.TestCase):
    def setUp(self): C.HEAT = 1.          # these check the cooking itself, at full heat
    def tearDown(self): C.HEAT = .5
    def cook(self, f, secs, pose, **k):
        for _ in range(round(secs / .04)): f.step(.04, pose, **k)

    def hot(self):
        f = Food(); self.cook(f, 3, {}, knob=[1.5]); return f

    def test_needs_fire(self):
        f = Food(); self.cook(f, 20, {"patty": in_pan("patty")}, knob=[0]); self.assertEqual(f.patty.max(), 0)

    def test_cook_and_flip(self):
        f = self.hot(); self.cook(f, COOK, {"patty": in_pan("patty")})
        self.assertAlmostEqual(f.patty[0, 0], 1, 1); self.assertEqual(f.patty[0, 1], 0); self.assertFalse(f.frame()["flipped"])
        self.cook(f, COOK, {"patty": in_pan("patty", DOWN)})
        self.assertAlmostEqual(f.patty[0, 1], 1, 1); self.assertTrue(f.frame()["flipped"]); self.assertAlmostEqual(f.frame()["patty"], 1, 1)

    def test_lower_heat(self):
        """HEAT slows the patty and the buns, it's the same stove. both still burn"""
        try:
            C.HEAT = .5; f = self.hot(); self.cook(f, COOK, {"patty": in_pan("patty")}); self.assertAlmostEqual(f.patty[0, 0], .5, 1); self.cook(f, 2 * COOK, {"patty": in_pan("patty")}); self.assertGreater(f.patty[0, 0], 1.4)
            f = self.hot(); self.cook(f, C.TOAST, {"bottom": in_pan("bottom", DOWN)}); self.assertAlmostEqual(f.toast[0, 0], .5, 1); self.cook(f, 2 * C.TOAST, {"bottom": in_pan("bottom", DOWN)}); self.assertGreater(f.toast[0, 0], 1.4)
        finally: C.HEAT = .5

    def test_time_to_season_and_melt(self):
        """after the flip a slow frog gets 20 s for salt, pepper and cheese, and the patty is still fine"""
        f = self.hot(); self.cook(f, COOK, {"patty": in_pan("patty")}); self.cook(f, 20, {"patty": in_pan("patty", DOWN)})
        self.assertTrue(.6 <= f.patty[0, 1] <= 1.4)

    def test_burns(self):
        f = self.hot(); self.cook(f, 2 * COOK + 5, {"patty": in_pan("patty")}); self.assertEqual(f.patty[0, 0], 2)

    def test_cheese(self):
        cheese = at(PAN[0], PAN[1], PAN[2] + .028 + .007)
        f = Food(); self.cook(f, 10, {"patty": in_pan("patty"), "cheese": cheese}); self.assertEqual(f.melt[0], 0)   # cold patty
        f = self.hot(); self.cook(f, 10, {"patty": in_pan("patty"), "cheese": cheese}); self.assertEqual(f.melt[0], 1)
        f = self.hot(); self.cook(f, 10, {"patty": in_pan("patty"), "cheese": at(0, 0, 0)}); self.assertEqual(f.melt[0], 0)

    def test_buns_cut_side_down(self):
        f = self.hot(); self.cook(f, C.TOAST, {"bottom": in_pan("bottom", UP)}); self.assertEqual(f.toast[0, 0], 0)
        self.cook(f, C.TOAST, {"bottom": in_pan("bottom", DOWN)}); self.assertAlmostEqual(f.toast[0, 0], 1, 1)
        self.cook(f, C.TOAST, {"top": in_pan("top", UP)}); self.assertAlmostEqual(f.toast[0, 1], 1, 1)

    def test_seasoning(self):
        f = Food(); patty = at(0, .8, TOP + .014)
        def shake(secs, q, x=0):
            for k in range(round(secs / .04)): f.step(.04, {"patty": patty, "salt": at(x, .8, .55 + .01 * (k % 2), q)})
        shake(2, UP); self.assertEqual(f.season.max(), 0)              # right way up, nothing comes out
        shake(2, DOWN, x=.3); self.assertEqual(f.season.max(), 0)      # missed
        shake(2, DOWN); self.assertTrue(.6 < f.season[0, 1, 0] < 1.4); self.assertEqual(f.season[0, 0, 0], 0); self.assertEqual(f.season[0, 1, 1], 0)
        shake(5, DOWN); self.assertEqual(f.season[0, 1, 0], 2)

    def test_sauce(self):
        """shaken out like the salt: tipped over and moving. standing, or tipped and still, nothing comes out"""
        f = Food(); bun = at(0, .8, TOP + .012)
        for q, way in ((UP, 1), (DOWN, 0)):
            f = Food()
            for t in np.linspace(-1, 1, 40): f.step(.04, {"bottom": bun, "ketchup": at(t * .045 * way, .8, .60, q)})
            self.assertEqual(f.sauce[0, 0], 0); self.assertEqual(f.mess[0], 0)
        for t in np.linspace(-1, 1, 150): f.step(.04, {"bottom": bun, "ketchup": at(t * .045, .8 + np.sin(t * 13) * .035, .60, DOWN)})
        self.assertGreater(f.sauce[0, 0], .8); self.assertEqual(f.mess[0], 0); self.assertEqual(f.frame()["drip"][0][1], "bottom")
        for x in (.5, .51): f.step(.04, {"bottom": bun, "ketchup": at(x, .8, .6, DOWN)})
        for x in (.52, .53): f.step(.04, {"bottom": bun, "ketchup": at(x, .8, .6, DOWN)})
        self.assertGreater(f.mess[0], 0); self.assertEqual(f.frame()["drip"][0][1], "")

    def test_many_at_once(self):
        f = Food(3); p, q = in_pan("patty"); p = np.repeat(p, 3, 0); p[1, 0] += 1
        for _ in range(round((COOK + 2) / .04)): f.step(.04, {"patty": (p, np.repeat(q, 3, 0))}, knob=[1.5, 1.5, 0])
        self.assertGreater(f.patty[0, 0], .9); self.assertEqual(f.patty[1:].max(), 0)
        f.reset([0]); self.assertEqual(f.patty.max(), 0)


def world(names, cut=(), fixed=tuple(C.FIXED)):
    return mujoco.MjModel.from_xml_string(f"""<mujoco><option timestep=".005" iterations="6" ls_iterations="8" integrator="implicitfast"/>
      <default><geom solref=".01 1"/></default>
      <worldbody><geom type="plane" size="6 6 .1"/>{C.fixed_xml(fixed)}{C.items_xml(names, cut)}</worldbody>
      <equality>{C.welds_xml(cut)}</equality></mujoco>""")


def poses(m, d):
    return {m.body(b).name: (d.xpos[b][None].copy(), d.xquat[b][None].copy()) for b in range(1, m.nbody)}


class RealPhysics(unittest.TestCase):
    """the sizes have to work in the same physics Frank lives in"""
    def settle(self, cut):
        m = world([n for n in ITEMS if not n.startswith(("pickle", "jar"))], cut); d = mujoco.MjData(m); mujoco.mj_forward(m, d); a = d.xpos.copy()
        for _ in range(800): mujoco.mj_step(m, d)
        for b in range(1, m.nbody):
            self.assertLess(np.linalg.norm(d.xpos[b] - a[b]), .035, m.body(b).name)

    def test_everything_stays_where_it_starts(self): self.settle(())
    def test_pieces_stay_together(self): self.settle(("tomato", "lettuce"))

    def test_same_sizes_as_the_grabbing_game(self):
        from frank.body import FOOD
        for k, f in FOOD.items():
            if k in ITEMS:
                self.assertEqual(tuple(f["size"]), ITEMS[k]["size"], k); self.assertAlmostEqual(f["mass"], ITEMS[k]["mass"], 3, k)
        for k, ps in C.CUTS.items(): self.assertAlmostEqual(sum(p[2] for p in ps), ITEMS[k]["mass"], 3)

    def test_a_real_stack_stands_up_and_scores(self):
        cut = ("tomato", "lettuce", "pickle")
        m = world(["bottom", "patty", "cheese", *cut, "top"], cut); d = mujoco.MjData(m)
        d.eq_active[:] = 0                                              # everything is cut
        z = PLATE[2]
        def put(name, x=0, y=0, half=None, up=True):
            nonlocal z
            j = m.joint(name).qposadr[0]; h = half or m.geom(name).size[1 if m.geom(name).type[0] != 6 else 2]
            d.qpos[j:j + 7] = [PLATE[0] + x, PLATE[1] + y, z + h + .001, *UP]
            if up: z += 2 * h + .001
        for n in ("bottom", "patty", "cheese", "tomato_2"): put(n)
        for k in range(1, 5): put(f"pickle_{k}", .025 * np.cos(k * 1.571), .025 * np.sin(k * 1.571), up=k == 4)
        put("lettuce_1"); put("top")
        for _ in range(800): mujoco.mj_step(m, d)
        f = Food(); f.patty[:] = f.toast[:] = f.melt[:] = f.season[:] = 1; f.sauced[:] = True
        f.step(.04, poses(m, d), cuts={k: np.ones((1, len(C.CUTS[k]) - 1), bool) for k in cut})
        s = f.state(); self.assertEqual(s["stack"], LAYERS); self.assertTrue(s["on_plate"]); self.assertGreaterEqual(grade(s)[1], 97)


if __name__ == "__main__": unittest.main()
