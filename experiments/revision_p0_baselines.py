"""P0-D 基线对比实验（IEEE Access 大修）。

对比 MFU-ACNP（type_soft + 有界候选）与：
  - MFU-ACNP 原始硬过滤（type_strict）
  - Greedy、C-CNP（含顺序延迟）、C-CNP zero-delay、DCTA
  - CBBA（[36] 的集中式复现）
  - Zhang et al. 2022 hybrid CNP（[16] 的简化复现）
  - Optimal（小规模线性化最优，仅 small 场景）

运行：
    python experiments/revision_p0_baselines.py
输出：
    output/revision/p0_baselines.json
"""

import sys
import os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

sys.path.insert(0, ROOT + '')
sys.path.insert(0, ROOT + '/experiments')

import json
import os
import random
import time
from statistics import mean

from src.environment import Environment
from src.fire import FireRiskLevel
from src.uav import UAVType

from src.scheduler.mfu_acnp_scheduler import MFU_ACNPScheduler
from src.scheduler.ccnp_scheduler import CCNPScheduler
from src.scheduler.dcta_scheduler import DCTAScheduler
from src.scheduler.greedy_scheduler import GreedyScheduler
from src.scheduler.greedy_risk_capability_scheduler import GreedyRiskCapabilityScheduler
from src.scheduler.cbba_scheduler import CBBAScheduler
from src.scheduler.zhang_cnp_scheduler import ZhangCNPScheduler
from src.scheduler.optimal_scheduler import OptimalScheduler

import revision_p0_utility as p0

SEEDS = list(range(42, 52))
OUT_DIR = ROOT + '/output/revision'
SMALL = dict(fire_mix=(2, 2, 2), uav_mix=(2, 2, 2), dispersed=True)


def build_small_env(seed):
    """小规模实例：6 火点、6 UAV（含 Optimal 基线）。"""
    random.seed(seed)
    env = Environment(1000, 1000)
    env.max_simulation_time = 500
    n_low, n_med, n_high = SMALL['fire_mix']
    risks = [FireRiskLevel.LOW] * n_low + [FireRiskLevel.MEDIUM] * n_med + [FireRiskLevel.HIGH] * n_high
    random.shuffle(risks)
    for risk in risks:
        env.add_fire(random.uniform(50, 950), random.uniform(50, 950), risk)
    n_light, n_medium, n_heavy = SMALL['uav_mix']
    types = [UAVType.LIGHT] * n_light + [UAVType.MEDIUM] * n_medium + [UAVType.HEAVY] * n_heavy
    random.shuffle(types)
    for uav_type in types:
        env.add_uav(random.uniform(50, 950), random.uniform(50, 950), uav_type)
    return env


def make_scheduler(name, env):
    if name == 'MFU-soft':
        sched = MFU_ACNPScheduler(env, max_iterations=10, candidate_policy='mixed')
        sched.MAX_CANDIDATES = 20
        return sched
    if name == 'MFU-strict':
        return MFU_ACNPScheduler(env, max_iterations=10, candidate_policy='type_strict')
    if name == 'Greedy':
        return GreedyScheduler(env)
    if name == 'GreedyRC':
        return GreedyRiskCapabilityScheduler(env)
    if name == 'C-CNP':
        return CCNPScheduler(env)
    if name == 'C-CNP-zero':
        return CCNPScheduler(env, zero_delay=True)
    if name == 'DCTA':
        return DCTAScheduler(env)
    if name == 'CBBA':
        return CBBAScheduler(env)
    if name == 'Zhang':
        return ZhangCNPScheduler(env)
    if name == 'Optimal':
        return OptimalScheduler(env)
    raise ValueError(name)


def run_once(name, scenario, seed):
    if scenario == 'small':
        env = build_small_env(seed)
    else:
        env = p0.build_env(scenario, seed)

    scheduler = make_scheduler(name, env)
    runtime = 0.0

    while not env.is_simulation_complete():
        active = env.get_active_fires()
        available = env.get_available_uavs()
        if active and available:
            t0 = time.perf_counter()
            scheduler.assign_tasks(list(env.uavs.values()), list(env.fires.values()))
            runtime += time.perf_counter() - t0
        env.step()
        for fire in env.fires.values():
            if fire.is_extinguished and fire.extinguish_end_time is None:
                fire.extinguish_end_time = env.current_time

    extinguished = [f for f in env.fires.values() if f.is_extinguished]
    delivered = sum(f.total_suppressant_received for f in env.fires.values())
    effective = sum(f.initial_required_resources for f in extinguished)
    return {
        'makespan': env.current_time,
        'fire_loss': env.get_total_fire_loss(),
        'high_risk_loss': sum(f.get_fire_loss() for f in env.fires.values()
                              if f.risk_level == FireRiskLevel.HIGH),
        'success_rate': env.get_fire_control_success_rate(),
        'wasted_suppressant': max(0.0, delivered - effective),
        'communication': (scheduler.communication_count
                          + getattr(scheduler, 'event_communication_count', 0)),
        'runtime_s': runtime,
    }


def aggregate(values):
    return mean(values) if values else 0.0


def main():
    os.makedirs(OUT_DIR, exist_ok=True)

    scenarios = {
        'stock': ['MFU-soft', 'MFU-strict', 'Greedy', 'GreedyRC', 'C-CNP', 'C-CNP-zero', 'DCTA', 'CBBA', 'Zhang'],
        'dispersed': ['MFU-soft', 'MFU-strict', 'Greedy', 'GreedyRC', 'C-CNP', 'C-CNP-zero', 'DCTA', 'CBBA', 'Zhang'],
        'scarce_heavy': ['MFU-soft', 'MFU-strict', 'Greedy', 'GreedyRC', 'C-CNP', 'C-CNP-zero', 'DCTA', 'CBBA', 'Zhang'],
        'small': ['MFU-soft', 'MFU-strict', 'Greedy', 'GreedyRC', 'C-CNP-zero', 'DCTA', 'CBBA', 'Zhang', 'Optimal'],
    }
    metrics = ('fire_loss', 'high_risk_loss', 'makespan', 'success_rate',
               'wasted_suppressant', 'communication', 'runtime_s')

    results = {}
    for scenario, algorithms in scenarios.items():
        print('\n' + '=' * 90)
        print(f'Scenario: {scenario}')
        print('=' * 90)
        raw = {alg: {metric: [] for metric in metrics} for alg in algorithms}
        for alg in algorithms:
            for seed in SEEDS:
                r = run_once(alg, scenario, seed)
                for metric in metrics:
                    raw[alg][metric].append(r[metric])

        summary = {}
        for alg in algorithms:
            summary[alg] = {metric: aggregate(raw[alg][metric]) for metric in metrics}

        print(f"{'algorithm':<12}{'loss':>14}{'hidden loss':>14}{'makespan':>11}"
              f"{'success':>9}{'waste':>12}{'comm':>10}{'runtime ms':>12}")
        for alg in algorithms:
            s = summary[alg]
            print(f"{alg:<12}{s['fire_loss']:14.0f}{s['high_risk_loss']:14.0f}"
                  f"{s['makespan']:11.1f}{s['success_rate'] * 100:8.1f}%"
                  f"{s['wasted_suppressant']:12.1f}{s['communication']:10.0f}"
                  f"{s['runtime_s'] * 1000:12.2f}")

        # 以 MFU-soft 为参照做配对检验。
        comparisons = {}
        baseline = raw['MFU-soft']
        for alg in algorithms:
            if alg == 'MFU-soft':
                continue
            comparisons[alg] = {}
            for metric in ('fire_loss', 'high_risk_loss', 'makespan', 'wasted_suppressant'):
                a_vals = baseline[metric]
                b_vals = raw[alg][metric]
                t, p_t = p0.paired_t_test(a_vals, b_vals)
                _, p_w = p0.wilcoxon_signed_rank(a_vals, b_vals)
                comparisons[alg][metric] = {
                    'delta': aggregate(a_vals) - aggregate(b_vals),
                    't': t,
                    'p_paired_t': p_t,
                    'p_wilcoxon': p_w,
                }
        results[scenario] = {'summary': summary, 'comparisons': comparisons}

    path = os.path.join(OUT_DIR, 'p0_baselines.json')
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(results, f, indent=2, ensure_ascii=False)
    print(f'\nSaved -> {path}')


if __name__ == '__main__':
    main()
