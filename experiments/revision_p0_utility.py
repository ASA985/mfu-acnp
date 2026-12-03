"""MFU-ACNP IEEE Access 大修的 P0 阶段实验。

目的
----
1. 验证风险自适应多因子效用是否真的能改变任务分配（R4/R6 的核心质疑）。
2. 用结果型指标（fire loss、makespan、wasted suppressant）替代/补充循环的
   matching accuracy 指标。
3. 报告候选上限 K 的 trade-off（通信量、运行时、峰值内存）。

原始硬类型过滤保留为 ``candidate_policy='type_strict'``，保证旧结果可复现；
修订机制为 ``candidate_policy='type_soft'`` / ``'mixed'``：所有空闲 UAV 进入
候选集，由（风险自适应）效用决定，从而真正激活权重向量。

在仓库根目录运行：
    python experiments/revision_p0_utility.py
"""

import sys
import os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

sys.path.insert(0, ROOT + '')

import json
import math
import os
import random
import time
import tracemalloc
from statistics import mean

from src.environment import Environment
from src.fire import FireRiskLevel
from src.scheduler.mfu_acnp_scheduler import MFU_ACNPScheduler
from src.uav import UAVType

RISKS = (FireRiskLevel.LOW, FireRiskLevel.MEDIUM, FireRiskLevel.HIGH)

SCENARIOS = {
    # 原始场景：所有 UAV 从基地起飞，重型机充足，硬过滤即可覆盖所有高风险火点。
    'stock': dict(fire_mix=(5, 4, 3), uav_mix=(14, 10, 6), dispersed=False),
    # 资源相同，但 UAV 分散部署，使距离真正区分候选。
    'dispersed': dict(fire_mix=(5, 4, 3), uav_mix=(14, 10, 6), dispersed=True),
    # 重型机稀缺：5 个高风险火点但只有 2 架重型机，强制高风险任务跨类型竞争。
    'scarce_heavy': dict(fire_mix=(3, 4, 5), uav_mix=(20, 8, 2), dispersed=True),
}

POLICIES = ('type_strict', 'mixed')

# 权重变体：风险等级 -> (alpha, beta, gamma)。
WEIGHT_VARIANTS = {
    'default': {
        FireRiskLevel.HIGH: (0.5, 0.4, 0.1),
        FireRiskLevel.MEDIUM: (0.3, 0.3, 0.4),
        FireRiskLevel.LOW: (0.2, 0.2, 0.6),
    },
    'capability': {
        FireRiskLevel.HIGH: (0.9, 0.1, 0.0),
        FireRiskLevel.MEDIUM: (0.5, 0.5, 0.0),
        FireRiskLevel.LOW: (0.9, 0.1, 0.0),
    },
    'distance': {
        FireRiskLevel.HIGH: (0.0, 0.0, 1.0),
        FireRiskLevel.MEDIUM: (0.0, 0.0, 1.0),
        FireRiskLevel.LOW: (0.0, 0.0, 1.0),
    },
    'high_cap_shift': {
        FireRiskLevel.HIGH: (0.6, 0.3, 0.1),
        FireRiskLevel.MEDIUM: (0.3, 0.3, 0.4),
        FireRiskLevel.LOW: (0.2, 0.2, 0.6),
    },
    'high_dist_shift': {
        FireRiskLevel.HIGH: (0.3, 0.3, 0.4),
        FireRiskLevel.MEDIUM: (0.3, 0.3, 0.4),
        FireRiskLevel.LOW: (0.2, 0.2, 0.6),
    },
}

SEEDS = list(range(42, 52))
K_VALUES = [5, 10, 20, 50]
OUT_DIR = ROOT + '/output/revision'


# ---------------------------------------------------------------------------
# 场景构造
# ---------------------------------------------------------------------------
def build_env(scenario_name, seed):
    spec = SCENARIOS[scenario_name]
    random.seed(seed)
    env = Environment(1000, 1000)
    env.max_simulation_time = 500

    n_low, n_med, n_high = spec['fire_mix']
    risks = [FireRiskLevel.LOW] * n_low + [FireRiskLevel.MEDIUM] * n_med + [FireRiskLevel.HIGH] * n_high
    random.shuffle(risks)
    for risk in risks:
        env.add_fire(random.uniform(50, 950), random.uniform(50, 950), risk)

    n_light, n_medium, n_heavy = spec['uav_mix']
    types = [UAVType.LIGHT] * n_light + [UAVType.MEDIUM] * n_medium + [UAVType.HEAVY] * n_heavy
    random.shuffle(types)
    for uav_type in types:
        if spec['dispersed']:
            x, y = random.uniform(50, 950), random.uniform(50, 950)
        else:
            x, y = env.base_position
        env.add_uav(x, y, uav_type)
    return env


def as_scheduler_weights(variant):
    vec = WEIGHT_VARIANTS[variant]
    return {
        risk: {'alpha': vec[risk][0], 'beta': vec[risk][1], 'gamma': vec[risk][2]}
        for risk in RISKS
    }


# ---------------------------------------------------------------------------
# 单次仿真
# ---------------------------------------------------------------------------
def run_once(scenario_name, policy, variant, seed, max_candidates=None):
    env = build_env(scenario_name, seed)
    scheduler = MFU_ACNPScheduler(
        env, max_iterations=10, candidate_policy=policy,
        enable_event_handling=False,
    )
    scheduler.WEIGHT_CONFIG = as_scheduler_weights(variant)
    if max_candidates is not None:
        scheduler.MAX_CANDIDATES = max_candidates
    elif policy != 'type_strict':
        # 与主结果 MFU-soft 对齐：跨类型候选使用 K=20。
        scheduler.MAX_CANDIDATES = 20

    initial_assignment = None
    assign_time = 0.0
    peak_memory = 0

    while not env.is_simulation_complete():
        active = env.get_active_fires()
        available = env.get_available_uavs()
        if active and available:
            if max_candidates is not None:
                tracemalloc.start()
            t0 = time.perf_counter()
            scheduler.assign_tasks(list(env.uavs.values()), list(env.fires.values()))
            assign_time += time.perf_counter() - t0
            if max_candidates is not None:
                _, peak = tracemalloc.get_traced_memory()
                peak_memory = max(peak_memory, peak)
                tracemalloc.stop()
            if initial_assignment is None:
                initial_assignment = dict(scheduler.active_contracts)

        env.step()
        for fire in env.fires.values():
            if fire.is_extinguished and fire.extinguish_end_time is None:
                fire.extinguish_end_time = env.current_time

    extinguished = [f for f in env.fires.values() if f.is_extinguished]
    total_suppressant = sum(f.total_suppressant_received for f in env.fires.values())
    effective_suppressant = sum(f.initial_required_resources for f in extinguished)
    wasted = max(0.0, total_suppressant - effective_suppressant)
    high_risk_loss = sum(
        f.get_fire_loss() for f in env.fires.values() if f.risk_level == FireRiskLevel.HIGH
    )

    return {
        'initial_assignment': initial_assignment or {},
        'makespan': env.current_time,
        'fire_loss': env.get_total_fire_loss(),
        'high_risk_loss': high_risk_loss,
        'success_rate': env.get_fire_control_success_rate(),
        'wasted_suppressant': wasted,
        'total_suppressant': total_suppressant,
        'communication': scheduler.communication_count + scheduler.event_communication_count,
        'assign_runtime_s': assign_time,
        'peak_memory_bytes': peak_memory,
    }


# ---------------------------------------------------------------------------
# 聚合与统计工具
# ---------------------------------------------------------------------------
def assignment_change_rate(base, other):
    keys = set(base) | set(other)
    if not keys:
        return 0.0
    changed = sum(1 for key in keys if base.get(key) != other.get(key))
    return changed / len(keys)


def aggregate(values):
    return mean(values) if values else 0.0


def _betacf(a, b, x):
    max_iter = 200
    eps = 3e-12
    fpmin = 1e-300
    qab = a + b
    qap = a + 1.0
    qam = a - 1.0
    c = 1.0
    d = 1.0 - qab * x / qap
    if abs(d) < fpmin:
        d = fpmin
    d = 1.0 / d
    h = d
    for m in range(1, max_iter + 1):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1.0 + aa * d
        if abs(d) < fpmin:
            d = fpmin
        c = 1.0 + aa / c
        if abs(c) < fpmin:
            c = fpmin
        d = 1.0 / d
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1.0 + aa * d
        if abs(d) < fpmin:
            d = fpmin
        c = 1.0 + aa / c
        if abs(c) < fpmin:
            c = fpmin
        d = 1.0 / d
        delta = d * c
        h *= delta
        if abs(delta - 1.0) < eps:
            break
    return h


def _betai(a, b, x):
    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0
    bt = math.exp(
        math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b)
        + a * math.log(x) + b * math.log(1.0 - x)
    )
    if x < (a + 1.0) / (a + b + 2.0):
        return bt * _betacf(a, b, x) / a
    return 1.0 - bt * _betacf(b, a, 1.0 - x) / b


def paired_t_test(a, b):
    n = len(a)
    if n < 2:
        return 0.0, 1.0
    diffs = [x - y for x, y in zip(a, b)]
    md = mean(diffs)
    var = sum((d - md) ** 2 for d in diffs) / (n - 1)
    if var <= 0:
        return (0.0, 1.0) if md == 0 else (float('inf') * (1 if md > 0 else -1), 0.0)
    t = md / math.sqrt(var / n)
    p = _betai((n - 1) / 2.0, 0.5, (n - 1) / ((n - 1) + t * t))
    return t, p


def wilcoxon_signed_rank(a, b):
    diffs = [x - y for x, y in zip(a, b)]
    nonzero = [d for d in diffs if d != 0]
    n = len(nonzero)
    if n == 0:
        return 0.0, 1.0
    abs_diffs = [abs(d) for d in nonzero]
    order = sorted(range(n), key=lambda i: abs_diffs[i])
    ranks = [0.0] * n
    tie_correction = 0.0
    i = 0
    while i < n:
        j = i
        while j + 1 < n and abs_diffs[order[j + 1]] == abs_diffs[order[i]]:
            j += 1
        avg_rank = (i + j + 2) / 2.0
        for k in range(i, j + 1):
            ranks[order[k]] = avg_rank
        ties = j - i + 1
        if ties > 1:
            tie_correction += ties ** 3 - ties
        i = j + 1
    w_plus = sum(ranks[i] for i in range(n) if nonzero[i] > 0)
    expected = n * (n + 1) / 4.0
    variance = n * (n + 1) * (2 * n + 1) / 24.0 - tie_correction / 48.0
    if variance <= 0:
        return w_plus, 1.0
    z = w_plus - expected
    z = (z - 0.5 * math.copysign(1.0, z)) / math.sqrt(variance)
    p = 2.0 * (1.0 - 0.5 * (1.0 + math.erf(abs(z) / math.sqrt(2.0))))
    return w_plus, min(1.0, p)


# ---------------------------------------------------------------------------
# 实验 A：效用是否真的改变分配？
# ---------------------------------------------------------------------------
def experiment_utility_activation():
    print('\n' + '=' * 78)
    print('Experiment A: weight sensitivity / utility activation')
    print('  A weight variant is "active" only if it changes the initial assignment.')
    print('=' * 78)

    results = {}
    variant_names = list(WEIGHT_VARIANTS.keys())

    for scenario in SCENARIOS:
        results[scenario] = {}
        for policy in POLICIES:
            default_runs = {}
            for seed in SEEDS:
                default_runs[seed] = run_once(scenario, policy, 'default', seed)

            policy_out = {}
            for variant in variant_names:
                changes = []
                outcomes = {k: [] for k in
                            ('fire_loss', 'high_risk_loss', 'makespan',
                             'success_rate', 'wasted_suppressant', 'communication')}
                for seed in SEEDS:
                    if variant == 'default':
                        run = default_runs[seed]
                        change = 0.0
                    else:
                        run = run_once(scenario, policy, variant, seed)
                        change = assignment_change_rate(
                            default_runs[seed]['initial_assignment'],
                            run['initial_assignment'])
                    changes.append(change)
                    for key in outcomes:
                        outcomes[key].append(run[key])

                policy_out[variant] = {
                    'assignment_change_rate': aggregate(changes),
                    'max_assignment_change_rate': max(changes) if changes else 0.0,
                    'outcomes': {k: aggregate(v) for k, v in outcomes.items()},
                }
            results[scenario][policy] = policy_out

        print(f"\n[{scenario}]  (change rate vs default initial assignment)")
        print(f"{'policy':<12}{'variant':<18}{'change%':>9}{'loss':>12}"
              f"{'makespan':>10}{'success':>9}{'waste':>11}")
        for policy in POLICIES:
            for variant in variant_names:
                row = results[scenario][policy][variant]
                out = row['outcomes']
                print(f"{policy:<12}{variant:<18}"
                      f"{row['assignment_change_rate'] * 100:9.1f}"
                      f"{out['fire_loss']:12.1f}{out['makespan']:10.1f}"
                      f"{out['success_rate'] * 100:8.1f}%{out['wasted_suppressant']:11.1f}")
    return results


# ---------------------------------------------------------------------------
# 实验 B：strict vs soft 与不同权重变体的结果对比
# ---------------------------------------------------------------------------
def experiment_outcome_comparison():
    print('\n' + '=' * 78)
    print('Experiment B: outcome metrics and paired significance tests')
    print('=' * 78)

    metrics = ('fire_loss', 'high_risk_loss', 'makespan', 'wasted_suppressant', 'success_rate')
    results = {}

    for scenario in SCENARIOS:
        strict = {seed: run_once(scenario, 'type_strict', 'default', seed) for seed in SEEDS}
        strict_dist = {seed: run_once(scenario, 'type_strict', 'distance', seed) for seed in SEEDS}
        mixed_default = {seed: run_once(scenario, 'mixed', 'default', seed) for seed in SEEDS}
        mixed_cap = {seed: run_once(scenario, 'mixed', 'capability', seed) for seed in SEEDS}
        mixed_dist = {seed: run_once(scenario, 'mixed', 'distance', seed) for seed in SEEDS}

        comparisons = {
            'mixed_default_vs_strict': (mixed_default, strict),
            'mixed_default_vs_type_distance_baseline': (mixed_default, strict_dist),
            'mixed_capability_vs_default': (mixed_cap, mixed_default),
            'mixed_distance_vs_default': (mixed_dist, mixed_default),
        }
        results[scenario] = {}
        print(f"\n[{scenario}]")
        for name, (a_runs, b_runs) in comparisons.items():
            entry = {}
            for metric in metrics:
                a_vals = [a_runs[s][metric] for s in SEEDS]
                b_vals = [b_runs[s][metric] for s in SEEDS]
                t, p_t = paired_t_test(a_vals, b_vals)
                _, p_w = wilcoxon_signed_rank(a_vals, b_vals)
                entry[metric] = {
                    'mean_a': aggregate(a_vals),
                    'mean_b': aggregate(b_vals),
                    'delta': aggregate(a_vals) - aggregate(b_vals),
                    't': t,
                    'p_paired_t': p_t,
                    'p_wilcoxon': p_w,
                }
            results[scenario][name] = entry
            loss = entry['fire_loss']
            mk = entry['makespan']
            print(f"  {name}: dLoss={loss['delta']:+.2f} "
                  f"(p_t={loss['p_paired_t']:.4f}, p_w={loss['p_wilcoxon']:.4f}), "
                  f"dMakespan={mk['delta']:+.2f} (p_t={mk['p_paired_t']:.4f})")
    return results


# ---------------------------------------------------------------------------
# 实验 C：候选上限 K 的 trade-off
# ---------------------------------------------------------------------------
def experiment_k_sweep():
    print('\n' + '=' * 78)
    print('Experiment C: candidate cap K trade-off (scarce_heavy, mixed, default weights)')
    print('=' * 78)

    results = {}
    print(f"{'K':>5}{'comm':>12}{'loss':>12}{'makespan':>11}"
          f"{'success':>9}{'waste':>11}{'assign_ms':>12}{'peak_KB':>10}")
    for k in K_VALUES:
        runs = [run_once('scarce_heavy', 'mixed', 'default', seed, max_candidates=k)
                for seed in SEEDS]
        entry = {
            'communication': aggregate([r['communication'] for r in runs]),
            'fire_loss': aggregate([r['fire_loss'] for r in runs]),
            'makespan': aggregate([r['makespan'] for r in runs]),
            'success_rate': aggregate([r['success_rate'] for r in runs]),
            'wasted_suppressant': aggregate([r['wasted_suppressant'] for r in runs]),
            'assign_runtime_s': aggregate([r['assign_runtime_s'] for r in runs]),
            'peak_memory_bytes': aggregate([r['peak_memory_bytes'] for r in runs]),
        }
        results[k] = entry
        print(f"{k:>5}{entry['communication']:12.1f}{entry['fire_loss']:12.1f}"
              f"{entry['makespan']:11.1f}{entry['success_rate'] * 100:8.1f}%"
              f"{entry['wasted_suppressant']:11.1f}"
              f"{entry['assign_runtime_s'] * 1000:12.2f}"
              f"{entry['peak_memory_bytes'] / 1024:10.1f}")
    return results


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    payload = {
        'config': {
            'scenarios': SCENARIOS,
            'policies': POLICIES,
            'weight_variants': {k: {r.value: v for r, v in vec.items()}
                                for k, vec in WEIGHT_VARIANTS.items()},
            'seeds': SEEDS,
            'k_values': K_VALUES,
        },
        'utility_activation': experiment_utility_activation(),
        'outcome_comparison': experiment_outcome_comparison(),
        'k_sweep': experiment_k_sweep(),
    }
    path = os.path.join(OUT_DIR, 'p0_utility.json')
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(payload, f, indent=2, ensure_ascii=False)
    print(f"\nSaved -> {path}")


if __name__ == '__main__':
    main()
