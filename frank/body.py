"""Frank's physical body and the solid parts of the kitchen (MuJoCo).

This file is physics only. Everything you see (face, bow tie, hat, nice
kitchen) is drawn in web/scene.js, which follows the bodies named here.
Units are toy metres: x = along the counter, y = toward the back wall, z = up.
"""
import mujoco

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


def build_xml(edge=False):
    acts = "\n".join(
        f'<position name="{j}" joint="{j}" kp="{14 if j[2:] in ("hip","splay","knee") else 7}" '
        f'forcerange="-{6 if j[2:] in ("hip","splay","knee") else 3} {6 if j[2:] in ("hip","splay","knee") else 3}"/>'
        for j in JOINTS)
    return f"""
<mujoco model="frank">
  <compiler angle="radian"/>
  <option timestep=".005" iterations="6" ls_iterations="8" integrator="implicitfast"/>
  <default>
    <geom condim="3" friction="1 .02 .001" solref=".01 1"/>
    <default class="big"><joint damping=".22" armature=".006" limited="true"/></default>
    <default class="mid"><joint damping=".12" armature=".003" limited="true"/></default>
  </default>
  <worldbody>
    {'<geom name="floor" type="box" pos="0 .1 -.2" size="2.72 1.3 .2"/>' if edge else '<geom name="floor" type="plane" size="6 6 .1"/>'}
    <geom name="cabinets" type="box" pos="0 1.0 .17" size="2.75 .35 .17"/>
    <body name="frank" pos="0 -.3 .16">
      <freejoint name="root"/>
      <geom name="belly" type="ellipsoid" size=".17 .13 .095" mass=".75"/>
      <geom name="head" type="ellipsoid" pos=".11 0 .055" size=".115 .115 .075" mass=".15"/>
      {_leg("l")}{_leg("r")}
    </body>
  </worldbody>
  <contact>
    <exclude body1="frank" body2="l_shin"/><exclude body1="frank" body2="r_shin"/>
    <exclude body1="frank" body2="l_foot"/><exclude body1="frank" body2="r_foot"/>
    <exclude body1="frank" body2="l_hand"/><exclude body1="frank" body2="r_hand"/>
    <exclude body1="l_thigh" body2="l_foot"/><exclude body1="r_thigh" body2="r_foot"/>
  </contact>
  <actuator>{acts}</actuator>
</mujoco>"""


def build_model(edge=False):
    """edge=True gives the floor a real edge, so in recordings he falls off the kitchen."""
    return mujoco.MjModel.from_xml_string(build_xml(edge))
