"""Frank's brain: a small neural net trained with PPO."""
import os

import torch
import torch.nn as nn


REMEMBER = float(os.environ.get("FRANK_REMEMBER", .02))      # .1 kept the knife too, but then he couldn't learn to pick up the shaker
FLOOR = float(os.environ.get("FRANK_FLOOR", 5e-5))      # the smallest learning rate
BOUND = float(os.environ.get("FRANK_BOUND", .02))       # 0 = like before dec 27


class Norm(nn.Module):
    def __init__(self, n):
        super().__init__()
        self.register_buffer("mean", torch.zeros(n))
        self.register_buffer("var", torch.ones(n))
        self.register_buffer("count", torch.tensor(1e-3))

    @torch.no_grad()
    def update(self, x):
        m, v, k = x.mean(0), x.var(0, unbiased=False), x.shape[0]
        tot = self.count + k
        dlt = m - self.mean
        self.var.copy_((self.var * self.count + v * k + dlt ** 2 * self.count * k / tot) / tot)
        self.mean.add_(dlt * k / tot)
        self.count.copy_(tot)

    def forward(self, x):
        return ((x - self.mean) / (self.var.sqrt() + 1e-4)).clamp(-8, 8)


class Brain(nn.Module):
    def __init__(self, obs, act):
        super().__init__()
        def net(out):
            return nn.Sequential(nn.Linear(obs, 192), nn.ELU(), nn.Linear(192, 128), nn.ELU(), nn.Linear(128, out))
        self.norm = Norm(obs)
        self.pi, self.v = net(act), net(1)
        self.logstd = nn.Parameter(torch.full((act,), -.5))
        with torch.no_grad():
            self.pi[-1].weight.mul_(.05)

    def dist(self, o):
        return torch.distributions.Normal(self.pi(self.norm(o)), self.logstd.clamp(-2.5, 0).exp())

    def value(self, o):
        return self.v(self.norm(o)).squeeze(-1)


def grow(ck, brain):
    """Fit an older, smaller brain into a bigger one. Old weights are copied, new inputs and outputs
    start at zero, so he does exactly what he did before until he learns to use the new parts.
    Needs new inputs and outputs to be added at the END of the old ones."""
    old, new, grew = ck["brain"], brain.state_dict(), False
    out = {}
    for k, w in new.items():
        o = old[k]
        if o.shape == w.shape:
            out[k] = o; continue
        assert all(a <= b for a, b in zip(o.shape, w.shape)), f"{k} got smaller"
        g = w.clone() if k in ("norm.var", "logstd") else torch.zeros_like(w)
        g[tuple(slice(0, a) for a in o.shape)] = o
        out[k] = g; grew = True
    if grew:   # the optimizer remembers a number per weight, so its memory has to grow too
        ck["opt"] = dict(ck["opt"], state={i: dict(s) for i, s in ck["opt"]["state"].items()})
        for i, p in enumerate(brain.parameters()):
            s = ck["opt"]["state"].get(i)
            if s is None: continue
            for m in ("exp_avg", "exp_avg_sq"):
                g = torch.zeros_like(p.data); g[tuple(slice(0, a) for a in s[m].shape)] = s[m]; s[m] = g
    ck["brain"] = out
    return grew


def ppo(brain, opt, o, a, lp, adv, ret, epochs=4, mbs=4, clip=.2, target_kl=float(os.environ.get("FRANK_KL", .012)), was=None, calm=None):
    """was = (which moments are from old lessons, what his brain did there when he passed them)"""
    N = o.shape[0]
    adv = (adv - adv.mean()) / (adv.std() + 1e-6)
    kls = []
    for _ in range(epochs):
        for idx in torch.randperm(N).chunk(mbs):
            d = brain.dist(o[idx])
            if calm is not None: d = torch.distributions.Normal(d.mean, d.stddev * calm[idx])
            nlp = d.log_prob(a[idx]).sum(-1)
            ratio = (nlp - lp[idx]).exp()
            loss = -torch.min(ratio * adv[idx], ratio.clamp(1 - clip, 1 + clip) * adv[idx]); loss = (loss if calm is None else loss * calm[idx, 0]).mean()      # with little wobble every bit of difference looks huge, so those count for less
            loss = loss + .5 * (brain.value(o[idx]) - ret[idx]).pow(2).mean() - .002 * d.entropy().sum(-1).mean()
            # asking for more than full strength does nothing extra, and out there the practice noise doesn't do anything either, so he can't learn from it
            loss = loss + BOUND * (d.mean.abs() - 1.1).clamp(min=0).pow(2).sum(-1).mean()
            if was is not None:       # drifting away from how he did the old jobs when he passed them costs something, so he doesn't forget them
                m = was[0][idx]; loss = loss + REMEMBER * ((d.mean.clamp(-1.1, 1.1) - was[1][idx].clamp(-1.1, 1.1))[:, :15].div(.16).pow(2).sum(-1) / 2 * m).sum() / m.sum().clamp(min=1)
            opt.zero_grad(); loss.backward()
            nn.utils.clip_grad_norm_(brain.parameters(), 1.0)
            opt.step()
            with torch.no_grad():
                kls.append(((ratio - 1) - (nlp - lp[idx]))[slice(None) if calm is None else calm[idx, 0] == 1].mean().item())
    kl = sum(kls) / len(kls)
    for g in opt.param_groups:   # keep learning steps a sane size
        if kl > target_kl * 2: g["lr"] = max(FLOOR, g["lr"] / 1.5)
        elif kl < target_kl / 2: g["lr"] = min(1.5e-3, g["lr"] * 1.3)
    return kl
