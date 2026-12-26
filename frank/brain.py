"""Frank's brain: a small neural net trained with PPO."""
import torch
import torch.nn as nn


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


def ppo(brain, opt, o, a, lp, adv, ret, epochs=4, mbs=4, clip=.2, target_kl=.012):
    N = o.shape[0]
    adv = (adv - adv.mean()) / (adv.std() + 1e-6)
    kls = []
    for _ in range(epochs):
        for idx in torch.randperm(N).chunk(mbs):
            d = brain.dist(o[idx])
            nlp = d.log_prob(a[idx]).sum(-1)
            ratio = (nlp - lp[idx]).exp()
            loss = -torch.min(ratio * adv[idx], ratio.clamp(1 - clip, 1 + clip) * adv[idx]).mean()
            loss = loss + .5 * (brain.value(o[idx]) - ret[idx]).pow(2).mean() - .002 * d.entropy().sum(-1).mean()
            opt.zero_grad(); loss.backward()
            nn.utils.clip_grad_norm_(brain.parameters(), 1.0)
            opt.step()
            with torch.no_grad():
                kls.append(((ratio - 1) - (nlp - lp[idx])).mean().item())
    kl = sum(kls) / len(kls)
    for g in opt.param_groups:   # keep learning steps a sane size
        if kl > target_kl * 2: g["lr"] = max(5e-5, g["lr"] / 1.5)
        elif kl < target_kl / 2: g["lr"] = min(1.5e-3, g["lr"] * 1.3)
    return kl
