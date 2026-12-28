"""One frog, a brain for every job. The planner in grill.py looks at what's in front of him and picks the one next job.
This hands over to the brain that learned it. A job that passed is frozen: nothing trains it anymore, so nothing new can ruin it.

runs/team/team.json    {"season": {"file": "season.pt", "from": "...", "rate": .8, "frozen": true}, ...}
A Team works wherever a Brain does: quizzes, recordings, the rules checker."""
import json, os
from pathlib import Path
import torch
from .brain import Brain, grow
from .env import OBS, ACT

RUNS = Path(os.environ.get("FRANK_RUNS", Path(__file__).resolve().parent.parent / "runs"))
JOBS = {0: "stove", 1: "season", 2: "season", 3: "flip", 4: "cheese", 5: "wait", 6: "putdown", 7: "season2", 8: "walk"}      # 6: enough salt or pepper is on it, the shaker has to go back on the counter. the numbers are grill.py's jobs
JOB_AT = OBS - 15 - 18      # where he feels which job is next, the first six of see_more()
HAS = 70                     # where he feels that it's stuck to his tongue
JOBS_BUNS = {0: "stove", 4: "bun_in", 5: "wait", 8: "walk", 9: "bun_out"}      # lesson 9
TO = 46                      # where he feels the thing he's after: straight ahead or not, left or right, how far
assert OBS == 121, "his senses changed, check JOB_AT and TO"


def load(path):
    ck = torch.load(path, weights_only=True); b = Brain(OBS, ACT); grow(ck, b); b.load_state_dict(ck["brain"]); b.eval()
    return b.requires_grad_(False)


class Team:
    FAR, NEAR, TURNED = .45, .35, .866          # further from the salt than this (m), or not facing it (30 degrees): he walks there first
    def __init__(self, brains, lesson=8):
        """brains = {"season": Brain, ...}, one for every job"""
        self.jobs = JOBS_BUNS if lesson == 9 else JOBS; self.lesson = lesson; self.brains = {j: b for j, b in brains.items() if j in self.jobs.values()}; self.logstd = next(iter(brains.values())).logstd
        assert set(self.brains) == set(self.jobs.values()), f"no brain for {set(self.jobs.values()) - set(brains)}"

    @classmethod
    def from_runs(cls, folder=RUNS / "team", lesson=8):
        d = json.loads((folder / "team.json").read_text()); side = d.pop("side", {}); d["season"] = d.pop("first", d["season"]); d.setdefault("walk", d.pop("knife", dict(file="knife.pt"))); d["cheese"] = side if side.get("frozen") else d["cheese"]; s2 = d.get("season2", {}); d["season2"] = s2 if s2.get("frozen") or s2.get("sees") else d["season"]; files = {x["file"] for x in d.values()}      # side: the cheese when it isn't straight ahead. once that passed, it does all the cheese
        from .grill import GrillEnv; GrillEnv.see_other = bool(d["season"].get("sees")); GrillEnv.see_knob = bool(d["stove"].get("frozen"))       # the new stove brain feels how far the knob is turned, the old one never did
        have = {f: load(folder / f) for f in files}; return cls({job: have[x["file"]] for job, x in d.items()}, lesson)

    def _each(self, o, f, size):
        """only the brain whose job it is gets asked. never two at once"""
        job = o[:, JOB_AT:JOB_AT + 6]; assert bool((job.sum(1) == 1).all()), "he has to be on exactly one job"
        put, late = o[:, -1] > .5, o[:, JOB_AT + 8] >= .6; job = job.argmax(1)
        if self.lesson == 9:          # the buns: in while it's not toasted yet, out when it is. too far away or not facing it: he walks there first
            job = torch.where((job == 4) & (o[:, JOB_AT + 7] >= .6), 9, job)
            job = torch.where((job != 5) & ((o[:, TO + 2] > .55) | (o[:, TO] < .7) & (o[:, TO + 2] > .4)) & (o[:, HAS] == 0), 8, job)
        else: job = self.patty_job(o, job, late, put)
        out = torch.zeros(len(o), *size)
        for name, b in self.brains.items():
            m = torch.zeros(len(o), dtype=torch.bool)
            for k, n in self.jobs.items():
                if n == name: m |= job == k
            if m.any(): out[m] = f(b, o[m])
        return out

    def patty_job(self, o, job, late, put):
        job = torch.where(((job == 1) | (job == 2)) & late, 7, job); job = torch.where(put, 6, job)
        far = ((o[:, TO + 2] > self.FAR) | (o[:, TO] < self.TURNED) & (o[:, TO + 2] > self.NEAR)) & (o[:, HAS] == 0)          # not while it's on his tongue: with it stretched out over the patty it's further away than that, and he was sent back to walking in the middle of seasoning
        job = torch.where(((job == 1) | (job == 2) & (o[:, TO + 2] > .5)) & far, 8, job)          # the pepper too, he comes for that one first      # 7: salt or pepper, but the patty is flipped already. the shaker is further away and to the side then
        return job

    def dist(self, o):
        mean = self._each(o, lambda b, x: b.dist(x).mean, (ACT,)); sd = self._each(o, lambda b, x: b.dist(x).stddev, (ACT,))
        return torch.distributions.Normal(mean, sd)

    def value(self, o): return self._each(o, lambda b, x: b.value(x), ())
