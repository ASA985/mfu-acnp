"""P1-H 能耗/续航敏感性实验（IEEE Access 大修）。

为 UAV 设置有限续航（飞行+灭火累计时间），耗尽后强制返航补给。
对比 MFU-soft、C-CNP-zero、Zhang、CBBA 在不同 endurance 下的表现。

运行：
    python experiments/revision_p1_energy.py
输出：
    output/revision/p1_energy.json
"""

import sys
import os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

sys.path.insert(0, ROOT + '')
sys.path.insert(0, ROOT + '/experiments')

import json
import os
from statistics import mean

import revision_p0_utility as p0
import revision_p0_baselines as baselines

SEEDS = list(range(42, 52))
SCENARIOS = ('stock', 'scarce_heavy')
ALGORITHMS = ('MFU-soft', 'C-CNP-zero', 'Zhang', 'CBBA')
ENDURANCE_VALUES = (None, 200, 100, 50)
OUT_DIR = ROOT + '/output/revision'


def run_once(alg, scenario, endurance, seed):
    env = p0.build_env(scenario, seed)
    for uav in env.uavs.values():
        uav.endurance = endurance
        uav.energy_used = 0.0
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
        'makespan': env.current_time,
        'success_rate': env.get_fire_control_success_rate(),
        'forced_returns': env.forced_returns,
    }


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    results = {}
    for scenario in SCENARIOS:
        results[scenario] = {}
        for endurance in ENDURANCE_VALUES:
            label = 'inf' if endurance is None else str(endurance)
            print('\n' + '=' * 80)
            print(f'Scenario={scenario}, endurance={label}')
            print('=' * 80)
            print(f"{'algorithm':<12}{'loss':>14}{'makespan':>10}{'success':>9}{'forced_ret':>12}")
            results[scenario][label] = {}
            for alg in ALGORITHMS:
                vals = [run_once(alg, scenario, endurance, seed) for seed in SEEDS]
                summary = {key: mean(v[key] for v in vals)
                           for key in ('fire_loss', 'makespan', 'success_rate', 'forced_returns')}
                results[scenario][label][alg] = summary
                print(f"{alg:<12}{summary['fire_loss']:14.0f}"
                      f"{summary['makespan']:10.1f}"
                      f"{summary['success_rate'] * 100:8.1f}%"
                      f"{summary['forced_returns']:12.1f}")

    path = os.path.join(OUT_DIR, 'p1_energy.json')
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(results, f, indent=2, ensure_ascii=False)
    print(f'\nSaved -> {path}')


if __name__ == '__main__':
    main()
