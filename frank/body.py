"""Frank's physical body and the solid parts of the kitchen (MuJoCo).

This file is physics only. Everything you see (face, bow tie, hat, nice
kitchen) is drawn in web/frank.js, which follows the bodies named here.
Units are toy metres: x = along the counter, y = toward the back wall, z = up.
"""
import mujoco
from .cooking import ITEMS, HINGES, items_xml, fixed_xml

# The floor Frank is allowed to walk on. Leaving it is an "out of bounds".
BOUNDS = dict(x=(-2.6, 2.6), y=(-1.15, 0.55))

# Where Frank stands to use each thing. Lesson 3 teaches him these spots.
STATIONS = {
    "fridge": (-2.15, 0.25),
    "board": (-1.15, 0.25),
    "jar": (-0.35, 0.25),
    "stove": (0.55, 0.25),
    "sauce": (1.35, 0.25),
    "plate": (2.10, 0.25),
}

# Frank weighs about 1.4 kg. A real frog tongue pulls a bit more than the frog weighs.
TONGUE_PULL = 1.4 * 1.4 * 9.81
TONGUE_OUT = .34                 # how far it shoots out of his mouth
TIP = .02                        # radius of the sticky tip
# The tip was very light and pulled very hard, so with soft contact settings it sank 1 to 3 cm into whatever it stuck to.
# Now the surface is firm and the tongue has a bit more weight behind it, so it stays on the outside.
# The spit stretches 2 mm before it lets go. Without that, every little bump popped him off the fridge door (8 slips a try instead of 1).
FIRM = 'solref=".01 1" solimp=".95 .999 .002" priority="1" margin=".002" gap=".002"'
LONG = .26        # the rest of his tongue is solid too, not just the tip. it isn't sticky. pulled in, it sits inside him
MOUTH = (.205, 0, .035)          # on his face, in body coordinates

# Food he can pick up. size is (radius,) for balls, (radius, half height) for discs, 3 half sizes for boxes.
FOOD = {
    "tomato":  dict(type="sphere", size=(.045,), mass=.06),
    "lettuce": dict(type="sphere", size=(.065,), mass=.09),
    "patty":   dict(type="cylinder", size=(.062, .014), mass=.08),
    "cheese":  dict(type="box", size=(.055, .055, .007), mass=.02),
}
GAME = ["tomato", "lettuce", "patty", "cheese"]   # what's on the floor in lesson 4

JOINTS = [f"{s}_{j}" for s in "lr" for j in ("hip", "splay", "knee", "ankle", "shoulder", "elbow")]


def _leg(side):
    y = 1 if side == "l" else -1
    s = side
    return f"""
    <body name="{s}_thigh" pos="-.10 {.10*y} -.03">
      <joint name="{s}_hip" axis="0 1 0" range="-.5 2.3" class="big"/>
      <joint name="{s}_splay" axis="0 0 1" range="-.5 .5" class="big"/>
      <geom type="capsule" fromto="0 0 0 .125 {.045*y} 0" size=".034" mass=".07"/>
      <body name="{s}_shin" pos=".125 {.045*y} 0">
        <joint name="{s}_knee" axis="0 1 0" range="-2.4 .4" class="big"/>
        <geom type="capsule" fromto="0 0 0 -.125 0 -.055" size=".024" mass=".05"/>
        <body name="{s}_foot" pos="-.125 0 -.055">
          <joint name="{s}_ankle" axis="0 1 0" range="-.5 1.8" class="mid"/>
          <geom name="{s}_foot" type="box" pos=".07 {.012*y} -.018" size=".085 .042 .010" mass=".04" friction="1.4 .02 .001"/>
        </body>
      </body>
    </body>
    <body name="{s}_arm" pos=".115 {.105*y} -.045">
      <joint name="{s}_shoulder" axis="0 1 0" range="-1.2 1.2" class="mid"/>
      <geom type="capsule" fromto="0 0 0 -.01 {.03*y} -.055" size=".022" mass=".03"/>
      <body name="{s}_hand" pos="-.01 {.03*y} -.055">
        <joint name="{s}_elbow" axis="0 1 0" range="-1.2 1.2" class="mid"/>
        <geom type="capsule" fromto="0 0 0 .02 0 -.045" size=".018" mass=".02"/>
        <geom name="{s}_hand" type="sphere" pos=".025 0 -.05" size=".026" mass=".02" friction="1.4 .02 .001"/>
      </body>
    </body>"""


def _food(name, k):
    f = FOOD[name]
    return f"""
    <body name="{name}" pos="{-1.5 + .4 * k} -.9 {f['size'][-1]}">
      <freejoint name="{name}"/>
      <geom name="{name}" type="{f['type']}" size="{' '.join(map(str, f['size']))}" mass="{f['mass']}"
            condim="6" friction="1 .01 .004"/>
    </body>"""


def _hinge(name):
    """fridge door, stove knob: something that swings. Stiff enough to stay where it's left."""
    h = HINGES[name]; j = lambda v: " ".join(f"{x:.4f}" for x in v)
    grip = f'<geom type="box" pos="{j(h["handle"])}" size=".012 .02 .10" mass=".02"/>' if "handle" in h else ""
    return f"""
    <body name="{name}" pos="{j(h['at'])}">
      <joint name="{name}" axis="{j(h['axis'])}" range="{j(h['range'])}" limited="true" damping=".06" frictionloss=".12" armature=".002"/>
      <geom name="{name}" type="box" pos="{j(h['box'][0])}" size="{j(h['box'][1])}" mass="{h['mass']}" contype="2" conaffinity="1"/>
      {grip.replace("<geom", '<geom contype="2" conaffinity="1"')}
    </body>"""


def _room(fixed):
    """the real counter, fridge and so on instead of one plain block. contype 2 so doors don't scrape on their own frame"""
    if not fixed: return '<geom name="cabinets" type="box" pos="0 1.0 .17" size="2.75 .35 .17"/>'
    return fixed_xml(fixed).replace("<geom", '<geom contype="2" conaffinity="1"')


def build_xml(edge=False, food=(), hinges=(), fixed=()):
    acts = "\n".join(
        f'<position name="{j}" joint="{j}" kp="{14 if j[2:] in ("hip","splay","knee") else 7}" '
        f'forcerange="-{6 if j[2:] in ("hip","splay","knee") else 3} {6 if j[2:] in ("hip","splay","knee") else 3}"/>'
        for j in JOINTS)
    return f"""
<mujoco model="frank">
  <compiler angle="radian"/>
  <option timestep=".005" iterations="6" ls_iterations="8" ccd_iterations="60" integrator="implicitfast"/>
  <default>
    <geom condim="3" friction="1 .02 .001" solref=".01 1"/>
    <default class="big"><joint damping=".22" armature=".006" limited="true"/></default>
    <default class="mid"><joint damping=".12" armature=".003" limited="true"/></default>
  </default>
  <worldbody>
    {'<geom name="floor" type="box" pos="0 .1 -.2" size="2.72 1.3 .2"/>' if edge else '<geom name="floor" type="plane" size="6 6 .1"/>'}
    {_room(fixed)}
    <body name="frank" pos="0 -.3 .16">
      <freejoint name="root"/>
      <geom name="belly" type="ellipsoid" size=".17 .13 .095" mass=".75"/>
      <geom name="head" type="ellipsoid" pos=".11 0 .055" size=".115 .115 .075" mass=".15"/>
      {_leg("l")}{_leg("r")}
      <body name="tongue" pos="{MOUTH[0]} 0 {MOUTH[2]}">
        <joint name="tongue_aim" axis="0 1 0" range="-.5 1.3" limited="true" damping=".09" armature=".008"/>
        <geom type="sphere" size=".012" mass=".005" contype="0" conaffinity="0"/>
        <body name="tongue_tip">
          <joint name="tongue_out" type="slide" axis="1 0 0" range="0 {TONGUE_OUT}" limited="true" damping="4" armature=".05"/>
          <geom name="tongue_tip" type="sphere" size="{TIP}" mass=".01" condim="6" friction="2 .02 .015" {FIRM}/>
          <body name="tongue_long"><geom name="tongue_long" type="capsule" fromto="-.02 0 0 -{LONG} 0 0" size=".009" mass=".001" condim="3" friction=".3 .01 .001" solref=".01 1" solimp=".95 .99 .002"/></body>
        </body>
      </body>
    </body>
    {"".join(_food(f, k) for k, f in enumerate(food) if f in FOOD)}{items_xml([f for f in food if f not in FOOD])}
    {"".join(map(_hinge, hinges))}
  </worldbody>
  <contact>
    <exclude body1="frank" body2="l_shin"/><exclude body1="frank" body2="r_shin"/>
    <exclude body1="frank" body2="l_foot"/><exclude body1="frank" body2="r_foot"/>
    <exclude body1="frank" body2="l_hand"/><exclude body1="frank" body2="r_hand"/>
    <exclude body1="frank" body2="tongue_tip"/>
    {"".join(f'<exclude body1="{b}" body2="tongue_long"/>' for b in ["frank", "tongue"] + [a + c for a in ("l_", "r_") for c in ("thigh", "shin", "foot", "arm", "hand")])}
    <exclude body1="l_hand" body2="tongue_tip"/><exclude body1="r_hand" body2="tongue_tip"/>
    <exclude body1="l_arm" body2="tongue_tip"/><exclude body1="r_arm" body2="tongue_tip"/>
    <exclude body1="l_foot" body2="tongue_tip"/><exclude body1="r_foot" body2="tongue_tip"/>
    <exclude body1="l_thigh" body2="l_foot"/><exclude body1="r_thigh" body2="r_foot"/>
  </contact>
  <actuator>{acts}
    <position name="tongue_aim" joint="tongue_aim" kp="2" forcerange="-1.5 1.5"/>
    <position name="tongue_out" joint="tongue_out" kp="70" forcerange="-{TONGUE_PULL:.2f} {TONGUE_PULL:.2f}"/>
    <!-- sticky spit takes a moment to grab and a moment to let go -->
    <general name="tongue_stick" body="tongue_tip" dyntype="filterexact" dynprm=".06" gainprm="{TONGUE_PULL:.2f}" ctrllimited="true" ctrlrange="0 1"/>
    <adhesion name="l_stick" body="l_hand" gain="1" ctrlrange="0 1"/>
    <adhesion name="r_stick" body="r_hand" gain="1" ctrlrange="0 1"/>
  </actuator>
</mujoco>"""


def build_model(edge=False, food=(), hinges=(), fixed=()):
    """edge=True gives the floor a real edge, so in recordings he falls off the kitchen."""
    return mujoco.MjModel.from_xml_string(build_xml(edge, food, hinges, fixed))
