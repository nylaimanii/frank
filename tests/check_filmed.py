"""checks filmed burgers from the recording alone, without trusting what the filming says. python tests/check_filmed.py none|two|all files..., for no slices, lettuce and tomato, or the pickle too"""
import sys, json, numpy as np; sys.path.insert(0, str(__import__('pathlib').Path(__file__).parents[1]))
from frank.burger import START, FULL_START, HALF, PLATE, C
def up(q): return 1 - 2 * (q[..., 1] ** 2 + q[..., 2] ** 2)          # w x y z
def check(f, sl):
    r = json.load(open(f)); m = r['meta']; P = {k: np.array(v['pos'], float) for k, v in r['props'].items()}; Q = {k: np.array(v['quat'], float) for k, v in r['props'].items()}; B = np.array(r['pos'], float); F = r['food']; fps = r['fps']; bad = []; no = lambda ok, w: None if ok else bad.append(w)
    slices = {2: ['lettuce_1', 'tomato_2'], 3: ['lettuce_1', 'tomato_2', 'pickle_2'], 0: []}[sl]; food = ['bottom', 'patty', 'cheese', *slices, 'top']; S = {**START, **(FULL_START if sl else {})}
    no(all(k in P for k in food), 'something is missing in the recording'); no(sl != 2 or 'pickle_2' not in P or np.abs(P['pickle_2'][:, :2]).max() > 0 and 'pickles' not in F[-1]['stack'], 'pickle')
    # cold start
    a = F[0]; off = {k: round(float(np.linalg.norm(P[k][0][:2] - S[k]) * 100), 1) for k in P if k in S and k != 'pickle_2' or k == 'pickle_2' and sl == 3}
    no(max(off.values()) < 3, f'not at their places at the start {off}'); no(a['patty'] == 0 and a['toast'] == 0 and not a['stove'] and max(a['sauce'].values()) == 0 and a['stack'] == [] and max(map(max, a['season'])) == 0, 'not a cold start')
    # jumps
    top = {}
    for k in [x for x in P if x != 'knob' and not (x == 'pickle_2' and sl != 3)]: v = np.linalg.norm(np.diff(P[k], axis=0), axis=1) * fps; top[k] = round(float(v.max()), 1)
    fr = np.linalg.norm(np.diff(B[:, 0], axis=0), axis=1) * fps; top['frank'] = round(float(fr.max()), 1); no(max(top.values()) < 6, f'jump {top}'); no(np.isfinite(B).all() and all(np.isfinite(v).all() for v in P.values()), 'nan')
    # floor, for the whole film
    low = {k: round(float(P[k][:, 2].min()), 3) for k in food}; no(min(low.values()) > C.TOP - .02, f'food fell {low}')
    # how it lies at the end, and whether it stays
    e = {k: P[k][-1] for k in food}; b = e['bottom']; dist = {k: round(float(np.linalg.norm(e[k][:2] - b[:2]) * 100), 1) for k in food[1:]}; z = [e[k][2] for k in food]
    # the pickle lies beside the tomato, both on the lettuce, and the top half on both of them
    on = {**{food[i + 1]: [food[i]] for i in range(len(food) - 1)}, **(dict(pickle_2=['lettuce_1'], top=['tomato_2', 'pickle_2']) if sl == 3 else {})}
    no(all(e[k][2] > e[u][2] + .003 for k, us in on.items() for u in us), f'order from below {dict(zip(food, np.round(z, 3)))}'); no(np.linalg.norm(b[:2] - np.array(PLATE[:2])) < .08, 'not on the plate'); no(dist['patty'] < 3 and dist['cheese'] < 6 and dist['top'] < 3, f'too far off {dist}'); no(all(dist[k] < 6 for k in slices), f'slice off {dist}')
    if sl == 3: no(np.linalg.norm(e['pickle_2'][:2] - e['tomato_2'][:2]) > .03, 'pickle and tomato in the same place')
    if sl == 3:      # only said, not a fail: the rule from before the filming lets it peek out
        t_, q_ = np.meshgrid(np.linspace(0, 2 * np.pi, 360, endpoint=False), .017 * np.sqrt((np.arange(200) + .5) / 200)); at_ = e['pickle_2'][:2] + np.stack([q_ * np.cos(t_), q_ * np.sin(t_)], -1)
        print(f"    {np.mean(np.linalg.norm(at_ - e['top'][:2], axis=-1) < .064):.0%} of the pickle is under the top bun")
    gap = {k: round(float(e[k][2] - HALF[k] - max(e[u][2] + HALF[u] for u in us)) * 1000, 1) for k, us in on.items()}; no(max(gap.values()) < 12 and min(gap.values()) > -4, f'gaps in mm {gap}')
    ups = {k: round(float(up(Q[k][-1])), 2) for k in food}; no(ups['top'] > .95 and ups['bottom'] > .95 and abs(ups['patty']) > .95 and all(abs(ups[k]) > .9 for k in slices), f'tilted {ups}')
    n = int(1.5 * fps); mv = {k: round(float(np.linalg.norm(P[k][-n:] - P[k][-1], axis=1).max() * 1000), 1) for k in food}; slow = {k: round(float(np.linalg.norm(P[k][-1] - P[k][-6]) * fps / 5 * 100), 1) for k in food}; no(max(slow.values()) < 1.5, f'still moving, cm/s {slow}')
    # when each came to stay on the pile, in the right order
    when = {k: round(float((np.flatnonzero(np.linalg.norm(P[k] - P['bottom'] - (e[k] - b), axis=1) > .06)[-1] + 1 if (np.linalg.norm(P[k] - P['bottom'] - (e[k] - b), axis=1) > .06).any() else 0) / fps), 1) for k in food[1:]}; w = [when[k] for k in food[1:] if k != 'cheese']; no(w == sorted(w), f'came in another order {when}')
    x = F[-1]; want = ['bottom', 'ketchup', 'patty', 'cheese', *[{'lettuce_1': 'lettuce', 'tomato_2': 'tomato', 'pickle_2': 'pickles'}[k] for k in slices], 'mustard', 'top']; no(sorted(x['stack']) == sorted(want), f'stack {x["stack"]}'); no(min(x['toast_each']) >= .6 and .6 <= min(x['patty_sides']) and max(x['patty_sides']) < 1.6 and x['flipped'] and x['melt'] >= .6 and min(x['sauce'].values()) >= .5, f'cooking {x["patty_sides"]} {x["toast_each"]} {x["melt"]} {x["sauce"]}'); no(max(map(max, x['season'])) >= .5, 'no salt')
    steps = np.array([[*g['patty_sides'], *g['toast_each'], g['melt']] for g in F]); no(np.abs(np.diff(steps, axis=0)).max() < .05, f'cooking jumps {np.abs(np.diff(steps, axis=0)).max():.2f}')
    no(not m['broken'], f"rules {m['broken'][:3]}")
    print(f.split('/')[-1], 'CLEAN' if not bad else 'LOOK: ' + ' | '.join(bad)); print('   ', m['seconds'], 's, seed', m.get('seed'), 'filming says good', m['good'], '| cm off the bun', dist, '| gaps mm', gap, '| moved in the last 1.5 s, mm', mv, '| fastest m/s', top, '| on the pile for good at', when, '| patty', x['patty_sides'], 'toast', x['toast_each'], 'sauce', x['sauce']); return not bad
if __name__ == '__main__':
    n = {'two': 2, 'all': 3, 'none': 0}[sys.argv[1]]
    for f in sys.argv[2:]: check(f, n)
