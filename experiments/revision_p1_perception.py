"""P1-I 风险感知不确定性实验（IEEE Access 大修）。

以概率 p 将火点感知风险错分为其它等级；真实风险保持 true_risk_level。
评估误分类对 loss、成功率、真实类型匹配率的影响。

运行：
    python experiments/revision_p1_perception.py
输出：
    output/revision/p1_perception.json
"""

import sys
import os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

sys.path.insert(0, ROOT + '')
sys.path.insert(0, ROOT + '/experiments')

import json
import os
import random
from statistics import mean

from src.fire import FireRiskLevel
from src.uav import UAVType

import revision_p0_utility as p0
import revision_p0_baselines as baselines

SEEDS = list(range(42, 52))
SCENARIOS = ('stock', 'scarce_heavy')
ALGORITHMS = ('MFU-soft', 'C-CNP-zero', 'Zhang', 'CBBA')
MISCLASS_RATES = (0.0, 0.1, 0.2, 0.3)
OUT_DIR = ROOT + '/output/revision'

EXPECTED_TYPE = {
    FireRiskLevel.LOW: UAVType.LIGHT,
    FireRiskLevel.MEDIUM: UAVType.MEDIUM,
    FireRiskLevel.HIGH: UAVType.HEAVY,
}
RISKS = (FireRiskLevel.LOW, FireRiskLevel.MEDIUM, FireRiskLevel.HIGH)


def misclassify(env, rate, rng):
    changed = 0
    for fire in env.fires.values():
        if rng.random() < rate:
            alternatives = [r for r in RISKS if r != fire.true_risk_level]
            fire.risk_level = rng.choice(alternatives)
            changed += 1
    return changed


def type_match_rate(env, assignment_history, use_true_risk):
    last = {}
    for fire_id, uav_id in assignment_history:
        last[fire_id] = uav_id
    correct = 0
    total = 0
    for fire_id, uav_id in last.items():
        fire = env.fires.get(fire_id)
        uav = env.uavs.get(uav_id)
        if fire is None or uav is None:
            continue
        risk = fire.true_risk_level if use_true_risk else fire.risk_level
        expected = EXPECTED_TYPE.get(risk)
        total += 1
        if expected == uav.uav_type:
            correct += 1
    return correct / total if total else 0.0


def run_once(alg, scenario, rate, seed):
    env = p0.build_env(scenario, seed)
    rng = random.Random(seed * 1000 + 31)
    misclassified = misclassify(env, rate, rng)
    scheduler = baselines.make_scheduler(alg, env)

    while not env.is_simulation_complete():
        active = env.get_active_fires()
        available = env.get_available_uavs()
        if active and available:
            scheduler.assign_tasks(list(env.uavs.values()), list(env.fires.values()))
        env.step()
        for fire in env.fires.values():
            if fire.is_extinguished and fire.extinguish_end_time is None:
                fire.extinguish_end_time = env.current_time

    return {
        'fire_loss': env.get_total_fire_loss(),
        'high_risk_loss_true': sum(f.get_fire_loss() for f in env.fires.values()
                                     if f.true_risk_level == FireRiskLevel.HIGH),
        'makespan': env.current_time,
        'success_rate': env.get_fire_control_success_rate(),
        'misclassified': misclassified,
        'type_match_true': type_match_rate(env, scheduler.assignment_history, True),
        'type_match_perceived': type_match_rate(env, scheduler.assignment_history, False),
    }


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    results = {}
    for scenario in SCENARIOS:
        results[scenario] = {}
        for rate in MISCLASS_RATES:
            print('\n' + '=' * 86)
            print(f'Scenario={scenario}, misclassification rate={rate * 100:.0f}%')
            print('=' * 86)
            print(f"{'algorithm':<12}{'loss':>14}{'hidden loss':>14}{'makespan':>10}"
                  f"{'success':>9}{'match_true':>11}")
            results[scenario][f'{rate:.1f}'] = {}
            for alg in ALGORITHMS:
                vals = [run_once(alg, scenario, rate, seed) for seed in SEEDS]
                summary = {key: mean(v[key] for v in vals)
                           for key in ('fire_loss', 'high_risk_loss_true', 'makespan',
                                       'success_rate', 'misclassified',
                                       'type_match_true', 'type_match_perceived')}
                results[scenario][f'{rate:.1f}'][alg] = summary
                print(f"{alg:<12}{summary['fire_loss']:14.0f}"
                      f"{summary['high_risk_loss_true']:14.0f}"
                      f"{summary['makespan']:10.1f}"
                      f"{summary['success_rate'] * 100:8.1f}%"
                      f"{summary['type_match_true'] * 100:10.1f}%")

    path = os.path.join(OUT_DIR, 'p1_perception.json')
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(results, f, indent=2, ensure_ascii=False)
    print(f'\nSaved -> {path}')


if __name__ == '__main__':
    main()
