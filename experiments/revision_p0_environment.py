"""P0-E 火模型现实性实验（IEEE Access 大修）。

对比不同火模型假设下各算法的表现：
  - legacy：线性增长、无风、无地形、灭火不降强度（原论文模型）
  - wind：10 m/s 风速
  - terrain：每个火点随机坡度因子 0.8–1.5
  - nonlinear：logistic 增长 + 灭火降低强度
  - combined：logistic + 风 + 地形 + 灭火降强度

运行：
    python experiments/revision_p0_environment.py
输出：
    output/revision/p0_environment.json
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
from src.scheduler.cbba_scheduler import CBBAScheduler
from src.scheduler.zhang_cnp_scheduler import ZhangCNPScheduler

SEEDS = list(range(42, 52))
OUT_DIR = ROOT + '/output/revision'

SCENARIOS = {
    'legacy': dict(wind=0.0, growth='linear', suppression=0.0, terrain=False),
    'wind': dict(wind=10.0, growth='linear', suppression=0.0, terrain=False),
    'terrain': dict(wind=0.0, growth='linear', suppression=0.0, terrain=True),
    'nonlinear': dict(wind=0.0, growth='logistic', suppression=0.05, terrain=False),
    'combined': dict(wind=10.0, growth='logistic', suppression=0.08, terrain=True),
}

ALGORITHMS = ('MFU-soft', 'MFU-strict', 'C-CNP-zero', 'Zhang', 'CBBA', 'DCTA', 'Greedy')


def build_env(spec, seed):
    random.seed(seed)
    env = Environment(1000, 1000)
    env.max_simulation_time = 500
    env.weather = {
        'temperature': 30.0,
        'humidity': 30.0,
        'wind_speed': spec['wind'],
        'wind': spec['wind'],
    }

    risks = ([FireRiskLevel.LOW] * 5 + [FireRiskLevel.MEDIUM] * 4
             + [FireRiskLevel.HIGH] * 3)
    random.shuffle(risks)
    for risk in risks:
        fire = env.add_fire(random.uniform(50, 950), random.uniform(50, 950), risk)
        fire.growth_model = spec['growth']
        fire.suppression_intensity_rate = spec['suppression']
        fire.terrain_factor = random.uniform(0.8, 1.5) if spec['terrain'] else 1.0

    types = ([UAVType.LIGHT] * 14 + [UAVType.MEDIUM] * 10 + [UAVType.HEAVY] * 6)
    random.shuffle(types)
    for uav_type in types:
        env.add_uav(env.base_position[0], env.base_position[1], uav_type)
    return env


def make_scheduler(name, env):
    if name == 'MFU-soft':
        sched = MFU_ACNPScheduler(env, max_iterations=10, candidate_policy='mixed')
        sched.MAX_CANDIDATES = 20
        return sched
    if name == 'MFU-strict':
        return MFU_ACNPScheduler(env, max_iterations=10, candidate_policy='type_strict')
    if name == 'C-CNP-zero':
        return CCNPScheduler(env, zero_delay=True)
    if name == 'Zhang':
        return ZhangCNPScheduler(env)
    if name == 'CBBA':
        return CBBAScheduler(env)
    if name == 'DCTA':
        return DCTAScheduler(env)
    if name == 'Greedy':
        return GreedyScheduler(env)
    raise ValueError(name)


def run_once(alg, scenario, seed):
    env = build_env(SCENARIOS[scenario], seed)
    scheduler = make_scheduler(alg, env)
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
        'fire_loss': env.get_total_fire_loss(),
        'high_risk_loss': sum(f.get_fire_loss() for f in env.fires.values()
                              if f.risk_level == FireRiskLevel.HIGH),
        'makespan': env.current_time,
        'success_rate': env.get_fire_control_success_rate(),
        'wasted_suppressant': max(0.0, delivered - effective),
        'communication': (scheduler.communication_count
                          + getattr(scheduler, 'event_communication_count', 0)),
        'runtime_s': runtime,
    }


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    metrics = ('fire_loss', 'high_risk_loss', 'makespan', 'success_rate',
               'wasted_suppressant', 'communication', 'runtime_s')
    results = {}

    for scenario in SCENARIOS:
        print('\n' + '=' * 94)
        print(f'Scenario: {scenario}  {SCENARIOS[scenario]}')
        print('=' * 94)
        print(f"{'algorithm':<12}{'loss':>14}{'hidden loss':>14}{'makespan':>11}"
              f"{'success':>9}{'waste':>12}{'comm':>9}")
        results[scenario] = {}
        for alg in ALGORITHMS:
            vals = [run_once(alg, scenario, seed) for seed in SEEDS]
            summary = {key: mean(v[key] for v in vals) for key in metrics}
            results[scenario][alg] = summary
            print(f"{alg:<12}{summary['fire_loss']:14.0f}"
                  f"{summary['high_risk_loss']:14.0f}"
                  f"{summary['makespan']:11.1f}"
                  f"{summary['success_rate'] * 100:8.1f}%"
                  f"{summary['wasted_suppressant']:12.1f}"
                  f"{summary['communication']:9.0f}")

    # 模型敏感性：MFU-soft 在各模型下的相对变化。
    base = results['legacy']['MFU-soft']
    sensitivity = {}
    for scenario in SCENARIOS:
        mfu = results[scenario]['MFU-soft']
        sensitivity[scenario] = {
            metric: (mfu[metric] - base[metric]) / base[metric] * 100 if base[metric] else 0.0
            for metric in ('fire_loss', 'high_risk_loss', 'makespan')
        }
    results['mfu_sensitivity_vs_legacy_pct'] = sensitivity
    print('\nMFU-soft sensitivity vs legacy (%):')
    for scenario, values in sensitivity.items():
        print(f"  {scenario:<10} " + ', '.join(
            f"{k}={v:+.1f}%" for k, v in values.items()))

    path = os.path.join(OUT_DIR, 'p0_environment.json')
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(results, f, indent=2, ensure_ascii=False)
    print(f'\nSaved -> {path}')


if __name__ == '__main__':
    main()
