import sys
import os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT + '')

import random
import json
import os
from src.environment import Environment
from src.fire import FireRiskLevel
from src.scheduler.mfu_acnp_scheduler import MFU_ACNPScheduler

DEFAULT = {
    FireRiskLevel.HIGH:   (0.5, 0.4, 0.1),
    FireRiskLevel.MEDIUM: (0.3, 0.3, 0.4),
    FireRiskLevel.LOW:    (0.2, 0.2, 0.6),
}
SEEDS = range(42, 67)  # 25 runs, identical to Experiment 2
DEPLOYMENTS = {
    '30uav': dict(num_light=14, num_medium=10, num_heavy=6),
    '20uav': dict(num_light=9, num_medium=7, num_heavy=4),
}


def mean(xs):
    return sum(xs) / len(xs) if xs else 0.0


def neighbors(w):
    out = set()
    for i in range(3):
        for j in range(3):
            if i == j:
                continue
            if w[i] - 0.1 >= -1e-9 and w[j] + 0.1 <= 1.0 + 1e-9:
                v = list(w)
                v[i] -= 0.1
                v[j] += 0.1
                out.add(tuple(round(x, 4) for x in v))
    return sorted(out)


def make_variants():
    v = {'default': {r: DEFAULT[r] for r in DEFAULT}}
    for risk in (FireRiskLevel.HIGH, FireRiskLevel.MEDIUM, FireRiskLevel.LOW):
        for nv in neighbors(DEFAULT[risk]):
            cfg = {r: DEFAULT[r] for r in DEFAULT}
            cfg[risk] = nv
            v[f'{risk.name}_{nv}'] = cfg
    v['extreme_capability'] = {FireRiskLevel.HIGH: (0.9, 0.1, 0.0),
                               FireRiskLevel.MEDIUM: (0.5, 0.5, 0.0),
                               FireRiskLevel.LOW: (0.9, 0.1, 0.0)}
    v['extreme_distance'] = {FireRiskLevel.HIGH: (0.0, 0.0, 1.0),
                             FireRiskLevel.MEDIUM: (0.0, 0.0, 1.0),
                             FireRiskLevel.LOW: (0.0, 0.0, 1.0)}
    return v


def run_once(weights, seed, deploy):
    random.seed(seed)
    env = Environment(1000, 1000)
    env.max_simulation_time = 500
    env.generate_experiment_two_fires()
    env.generate_experiment_two_uavs(**deploy)

    sched = MFU_ACNPScheduler(env, max_iterations=10)
    wc = {}
    for risk, vec in weights.items():
        wc[risk] = {'alpha': vec[0], 'beta': vec[1], 'gamma': vec[2]}
    sched.WEIGHT_CONFIG = wc

    while not env.is_simulation_complete():
        active = env.get_active_fires()
        avail = env.get_available_uavs()
        if active and avail:
            sched.reset_metrics()
            sched.assign_tasks(list(env.uavs.values()), list(env.fires.values()))
        env.step()
        for f in env.fires.values():
            if f.is_extinguished and f.extinguish_end_time is None:
                f.extinguish_end_time = env.current_time

    final = {}
    for fid, uid in sched.assignment_history:
        final[fid] = uid
    return {
        'makespan': env.current_time,
        'loss': env.get_total_fire_loss(),
        'success': env.get_fire_control_success_rate(),
        'match': env.get_task_matching_accuracy(sched.assignment_history),
        'final': final,
    }


def run_deployment(deploy_name, deploy):
    variants = make_variants()
    default_finals = {seed: run_once(variants['default'], seed, deploy)['final'] for seed in SEEDS}
    raw = {name: {m: [] for m in ('makespan', 'loss', 'success', 'match')} for name in variants}
    stability = {name: [] for name in variants}
    for name, cfg in variants.items():
        for seed in SEEDS:
            r = run_once(cfg, seed, deploy)
            for m in raw[name]:
                raw[name][m].append(r[m])
            if name == 'default':
                stability[name].append(1.0)
            else:
                d = default_finals[seed]
                common = sum(1 for k, v in r['final'].items() if d.get(k) == v)
                total = len(set(d) | set(r['final']))
                stability[name].append(common / total if total else 1.0)

    print(f"\n===== {deploy_name} =====")
    print(f"{'variant':<24} {'match%':>8} {'makespan':>9} {'loss':>13} {'succ%':>7} {'stab%':>7}")
    for name in variants:
        m = raw[name]
        print(f"{name:<24} {mean(m['match'])*100:8.2f} {mean(m['makespan']):9.1f} "
              f"{mean(m['loss']):13.0f} {mean(m['success'])*100:7.2f} {mean(stability[name])*100:7.2f}")

    out = {
        'deployment': deploy_name,
        'num_seeds': len(SEEDS),
        'num_configs': len(variants),
        'default': {k: mean(raw['default'][k]) for k in raw['default']},
        'nondefault': {k: {'min': min(mean(raw[n][k]) for n in variants if n != 'default'),
                           'max': max(mean(raw[n][k]) for n in variants if n != 'default'),
                           'default': mean(raw['default'][k])}
                       for k in raw['default']},
        'assignment_identity_pct': {
            'min': min(mean(stability[n]) for n in variants if n != 'default') * 100,
            'mean': mean([mean(stability[n]) for n in variants if n != 'default']) * 100},
    }
    print('summary:', json.dumps(out, ensure_ascii=False))
    return out


def main():
    results = {}
    for dname, deploy in DEPLOYMENTS.items():
        results[dname] = run_deployment(dname, deploy)
    outdir = ROOT + '/output/results'
    os.makedirs(outdir, exist_ok=True)
    with open(f'{outdir}/weight_sensitivity.json', 'w') as f:
        json.dump(results, f, indent=2, ensure_ascii=False)
    print('\nsaved ->', f'{outdir}/weight_sensitivity.json')


if __name__ == '__main__':
    main()
