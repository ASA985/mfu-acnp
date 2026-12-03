import sys
import os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT + '')

import json
import math
import random
import importlib.util
import os
from collections import defaultdict
from src.environment import Environment
from src.scheduler.mfu_acnp_scheduler import MFU_ACNPScheduler

SEEDS = list(range(42, 67))


def mean(xs):
    return sum(xs) / len(xs)


def std(xs):
    m = mean(xs)
    return math.sqrt(sum((x - m) ** 2 for x in xs) / (len(xs) - 1))


def ci95(xs):
    n = len(xs)
    m = mean(xs)
    s = std(xs)
    return 1.96 * s / math.sqrt(n)


def ttest_paired(a, b):
    d = [x - y for x, y in zip(a, b)]
    n = len(d)
    md = mean(d)
    sd = std(d)
    if sd == 0:
        return 0.0 if md != 0 else 1.0
    t = md / (sd / math.sqrt(n))
    df = n - 1
    x = df / (df + t * t)
    p = _betai(df / 2.0, 0.5, x)
    return p


def _betacf(a, b, x):
    MAXIT = 200
    EPS = 3e-12
    FPMIN = 1e-300
    qab = a + b
    qap = a + 1.0
    qam = a - 1.0
    c = 1.0
    d = 1.0 - qab * x / qap
    if abs(d) < FPMIN:
        d = FPMIN
    d = 1.0 / d
    h = d
    for m in range(1, MAXIT + 1):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1.0 + aa * d
        if abs(d) < FPMIN:
            d = FPMIN
        c = 1.0 + aa / c
        if abs(c) < FPMIN:
            c = FPMIN
        d = 1.0 / d
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1.0 + aa * d
        if abs(d) < FPMIN:
            d = FPMIN
        c = 1.0 + aa / c
        if abs(c) < FPMIN:
            c = FPMIN
        d = 1.0 / d
        delta = d * c
        h *= delta
        if abs(delta - 1.0) < EPS:
            break
    return h


def _betai(a, b, x):
    import math as _m
    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0
    lnpre = (_m.lgamma(a + b) - _m.lgamma(a) - _m.lgamma(b)
             + a * _m.log(x) + b * _m.log1p(-x))
    return _m.exp(lnpre) * _betacf(a, b, x) / a


def cohen_paired(a, b):
    d = [x - y for x, y in zip(a, b)]
    md = mean(d)
    sd = std(d)
    return md / sd if sd > 0 else (0.0 if md == 0 else float('inf'))


def wsr_p(a, b):
    d = [x - y for x, y in zip(a, b)]
    items = [(x, abs(x)) for x in d if abs(x) > 1e-12]
    n = len(items)
    if n < 2:
        return 1.0
    items.sort(key=lambda t: t[1])
    ranks = [0.0] * n
    i = 0
    while i < n:
        j = i
        while j + 1 < n and abs(items[j + 1][1] - items[i][1]) < 1e-12:
            j += 1
        avg = (i + j) / 2 + 1.0
        for k in range(i, j + 1):
            ranks[k] = avg
        i = j + 1
    from math import sqrt, erf
    Tpos = sum(ranks[k] for k, (x, _) in enumerate(items) if x > 0)
    mu = n * (n + 1) / 4
    sigma = sqrt(n * (n + 1) * (2 * n + 1) / 24)
    z = (Tpos - mu) / sigma
    return 2 * (1 - 0.5 * (1 + erf(abs(z) / sqrt(2))))


def fmt(x):
    return f"{x:.4g}"


def summarize(a, b, name):
    return {
        'name': name,
        'a_mean': mean(a), 'a_std': std(a), 'a_ci': ci95(a),
        'b_mean': mean(b), 'b_std': std(b), 'b_ci': ci95(b),
        'pt': ttest_paired(a, b), 'pwsr': wsr_p(a, b), 'd': cohen_paired(a, b),
    }


def exp1_stats():
    scales = [20, 40, 60, 80, 100, 120, 140, 160, 180, 200]
    out = {}
    from src.scheduler.ccnp_scheduler import CCNPScheduler
    from src.scheduler.dcta_scheduler import DCTAScheduler
    from src.scheduler.greedy_scheduler import GreedyScheduler
    from src.uav import UAVType
    import random as rnd
    algs = {'MFU-ACNP': MFU_ACNPScheduler, 'C-CNP': CCNPScheduler,
            'DCTA': DCTAScheduler, 'Greedy': GreedyScheduler}
    for scale in scales:
        out[scale] = {a: [] for a in algs}
        for run in range(5):
            for a, cls in algs.items():
                rnd.seed(42 + run)
                env = Environment(1000, 1000)
                risks = [3] * 2 + [5] * 3 + [10] * 5
                for _ in range(10):
                    env.add_fire(rnd.uniform(50, 950), rnd.uniform(50, 950), rnd.choice(risks))
                types = [UAVType.LIGHT] * 3 + [UAVType.MEDIUM] * 4 + [UAVType.HEAVY] * 3
                full = []
                while len(full) < scale:
                    full.extend(types)
                full = full[:scale]
                rnd.shuffle(full)
                for t in full:
                    env.add_uav(rnd.uniform(50, 950), rnd.uniform(50, 950), t)
                fires = list(env.fires.values())
                uavs = list(env.uavs.values())
                s = cls(env, max_iterations=5)
                s.assign_tasks(uavs, fires)
                out[scale][a].append(s.communication_count)
    return out


def run_mfu(seed, deploy, **kw):
    random.seed(seed)
    env = Environment(1000, 1000)
    env.max_simulation_time = 500
    env.generate_experiment_two_fires()
    env.generate_experiment_two_uavs(**deploy)
    s = MFU_ACNPScheduler(env, max_iterations=10, **kw)
    comm = 0
    while not env.is_simulation_complete():
        af = env.get_active_fires()
        au = env.get_available_uavs()
        if af and au:
            s.reset_metrics()
            s.assign_tasks(list(env.uavs.values()), list(env.fires.values()))
            comm += s.communication_count
        env.step()
        for f in env.fires.values():
            if f.is_extinguished and f.extinguish_end_time is None:
                f.extinguish_end_time = env.current_time
    return {'makespan': env.current_time, 'loss': env.get_total_fire_loss(),
            'success': env.get_fire_control_success_rate(),
            'match': env.get_task_matching_accuracy(s.assignment_history),
            'comm': comm}


def exp3_pairs():
    e3 = json.load(open(ROOT + '/output/results/exp3_internal_comparison.json'))
    out = {}
    scen_map = {'A_uav_failure': ['task_recovery_time', 'fire_control_gap_duration',
                                  'makespan', 'total_fire_loss', 'matching_accuracy'],
                'B_fire_escalation': ['escalated_fire_cumulative_loss',
                                      'escalated_fire_extinguish_time', 'makespan',
                                      'total_fire_loss', 'matching_accuracy'],
                'C_composite': ['makespan', 'total_fire_loss', 'matching_accuracy']}
    for sk, mets in scen_map.items():
        for m in mets:
            a = e3[sk]['MFU-ACNP-Full'][m]
            b = e3[sk]['MFU-ACNP-NoEvent'][m]
            out[f'{sk}.{m}'] = summarize(a, b, f'{sk}.{m}')
    return out


def main():
    res = {}
    # exp1
    e1 = exp1_stats()
    res['exp1'] = {str(k): {a: {'mean': mean(v), 'std': std(v), 'runs': v} for a, v in algs.items()}
                   for k, algs in e1.items()}
    # exp2 paired (raw lists from stored json)
    for tag, fn in (('30uav', 'experiment_two_results.json'),
                    ('20uav', 'experiment_two_20uavs_results.json')):
        d = json.load(open(fROOT + '/output/results/{fn}'))
        raw = d['raw_data']
        mets = [('makespan', 'makespan'), ('total_fire_loss', 'loss'),
                ('fire_control_rate', 'success'), ('avg_dispatch_response_speed', 'response'),
                ('matching_accuracy', 'match')]
        pairs = {}
        for k1, k2 in mets:
            for base in ('DCTA', 'Greedy', 'C-CNP'):
                a = raw['MFU-ACNP'][k1]
                b = raw[base][k1]
                pairs[f'{k2}_vs_{base}'] = summarize(a, b, f'{k2}_vs_{base}')
        res[f'exp2_{tag}'] = pairs
    # exp3
    res['exp3'] = exp3_pairs()
    # ablation pairs: rerun minimal (nominal full vs global; events full vs swap_off etc.)
    DEPLOY = {'30uav': dict(num_light=14, num_medium=10, num_heavy=6),
              '20uav': dict(num_light=9, num_medium=7, num_heavy=4)}
    abl = {}
    for dname, dep in DEPLOY.items():
        fa, fb = [], []
        for s in SEEDS:
            fa.append(run_mfu(s, dep))
            fb.append(run_mfu(s, dep, use_global_broadcast=True))
        abl[f'nominal_{dname}_match'] = summarize([r['match'] for r in fa],
                                                  [r['match'] for r in fb], 'match')
        abl[f'nominal_{dname}_loss'] = summarize([r['loss'] for r in fa],
                                                 [r['loss'] for r in fb], 'loss')
        abl[f'nominal_{dname}_comm'] = summarize([r['comm'] for r in fa],
                                                 [r['comm'] for r in fb], 'comm')
    # events pairs via module
    spec = importlib.util.spec_from_file_location(
        'rex3', ROOT + '/experiments/run_experiment_three.py')
    M = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(M)

    class _S(MFU_ACNPScheduler):
        def __init__(self, env, max_iterations=10, enable_event_handling=True):
            super().__init__(env, max_iterations=max_iterations,
                             enable_event_handling=enable_event_handling,
                             enable_swap=_S.sw, enable_replacement=_S.rp)

    def ev(scen, sw, rp):
        rows = []
        for seed in SEEDS:
            _S.sw, _S.rp = sw, rp
            M.MFU_ACNPScheduler = _S
            env = M.setup_environment(seed)
            r = M.run_single_run(env, True, M.SCENARIOS[scen]['events'], baseline=False)
            rows.append(r)
        return rows

    for scen, key, sw, rp in [('A_uav_failure', 'A', True, False),
                              ('B_fire_escalation', 'B', False, True),
                              ('C_composite', 'C', False, False)]:
        full = ev(scen, True, True)
        var = ev(scen, sw, rp)
        mets = ['makespan', 'total_fire_loss', 'matching_accuracy',
                'task_recovery_time', 'fire_control_gap_duration',
                'escalated_fire_cumulative_loss', 'escalated_fire_extinguish_time']
        for m in mets:
            a = [r[m] for r in full]
            b = [r[m] for r in var]
            if any(x is not None for x in a) and any(x is not None for x in b):
                abl[f'event_{key}_{m}'] = summarize(a, b, m)
    res['ablation'] = abl
    outdir = ROOT + '/output/results'
    with open(f'{outdir}/stats_summary.json', 'w') as f:
        json.dump(res, f, indent=2, ensure_ascii=False)
    print('saved stats_summary.json; sample keys:', len(res['ablation']))
    for k in list(res['exp2_30uav'])[:2]:
        v = res['exp2_30uav'][k]
        print(k, {kk: round(float(vv), 4) if isinstance(vv, float) else vv
                  for kk, vv in v.items() if kk != 'runs'})


if __name__ == '__main__':
    main()
