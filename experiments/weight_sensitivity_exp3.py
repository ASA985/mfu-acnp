import sys
import os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT + '')

import importlib.util
import json
import os
from src.fire import FireRiskLevel
from src.scheduler.mfu_acnp_scheduler import MFU_ACNPScheduler

spec = importlib.util.spec_from_file_location(
    'rex3', ROOT + '/experiments/run_experiment_three.py')
M = importlib.util.module_from_spec(spec)
spec.loader.exec_module(M)

DEFAULT = {
    FireRiskLevel.HIGH:   (0.5, 0.4, 0.1),
    FireRiskLevel.MEDIUM: (0.3, 0.3, 0.4),
    FireRiskLevel.LOW:    (0.2, 0.2, 0.6),
}
SEEDS = list(range(42, 67))
SCEN = ['A_uav_failure', 'B_fire_escalation', 'C_composite']


def to_wc(weights):
    return {r: {'alpha': v[0], 'beta': v[1], 'gamma': v[2]} for r, v in weights.items()}


class _W(MFU_ACNPScheduler):
    def __init__(self, env, max_iterations=10, enable_event_handling=True):
        super().__init__(env, max_iterations=max_iterations,
                         enable_event_handling=enable_event_handling)
        self.WEIGHT_CONFIG = _W.wc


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


def run_scenario_once(weights, scen_key, seed):
    _W.wc = to_wc(weights)
    env = M.setup_environment(seed)
    events = M.SCENARIOS[scen_key]['events']
    return M.run_single_run(env, True, events, baseline=False)


def key(seed):
    return seed


def run_experiment():
    variants = make_variants()
    result = {}
    for scen in SCEN:
        default_metrics = {}
        per_variant = {}
        for name, cfg in variants.items():
            rows = []
            for seed in SEEDS:
                r = run_scenario_once(cfg, scen, seed)
                row = {
                    'makespan': r['makespan'],
                    'loss': r['total_fire_loss'],
                    'escfire_loss': r['escalated_fire_cumulative_loss'],
                    'escfire_ext': r['escalated_fire_extinguish_time'],
                    'recovery': r['task_recovery_time'],
                    'gap': r['fire_control_gap_duration'],
                    'match': r['matching_accuracy'],
                    'swap': r['swap_operations'],
                    'repl': r['replacement_operations'],
                }
                rows.append(row)
            per_variant[name] = rows
            if name == 'default':
                default_metrics = rows
        # stability of perturbation variants vs default (same seed row equality)
        stable = {}
        for name in variants:
            if name == 'default':
                continue
            identical = 0
            for a, b in zip(default_metrics, per_variant[name]):
                comp = [k for k in a if a[k] is not None and b[k] is not None]
                if not comp:
                    identical += 1
                    continue
                if all((abs(a[k] - b[k]) < 1e-6) if isinstance(a[k], float)
                       else (a[k] == b[k]) for k in comp):
                    identical += 1
            stable[name] = identical / len(SEEDS)
        perturb = {n: stable[n] for n in stable if not n.startswith('extreme')}

        def mmean(rows, k):
            vals = [x[k] for x in rows if x[k] is not None]
            return sum(vals) / len(vals) if vals else None

        result[scen] = {
            'default': {k: mmean(default_metrics, k) for k in default_metrics[0]},
            'perturbation_stable_seed_fraction_min': min(perturb.values()),
            'perturbation_stable_seed_fraction_mean': sum(perturb.values()) / len(perturb),
            'extreme_stable_seed_fraction': {n: stable[n] for n in stable if n.startswith('extreme')},
        }
        print(f"[{scen}] default:", {k: (round(v, 2) if isinstance(v, float) else v)
                                     for k, v in result[scen]['default'].items()})
        print(f"   perturb ±0.1 identical-seed fraction: min={result[scen]['perturbation_stable_seed_fraction_min']:.3f} "
              f"mean={result[scen]['perturbation_stable_seed_fraction_mean']:.3f}")
        print(f"   extreme identical-seed fraction: {result[scen]['extreme_stable_seed_fraction']}")

    outdir = ROOT + '/output/results'
    os.makedirs(outdir, exist_ok=True)
    with open(f'{outdir}/weight_sensitivity_exp3.json', 'w') as f:
        json.dump(result, f, indent=2, ensure_ascii=False, default=str)
    print('saved ->', f'{outdir}/weight_sensitivity_exp3.json')


if __name__ == '__main__':
    run_experiment()
