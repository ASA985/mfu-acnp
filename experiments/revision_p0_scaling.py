"""P0 大规模通信扩展性实验（IEEE Access 大修）。

目的：验证 O(MK) 的有界候选是否在 N >> K 时真正降低通信，
      并给出不同 K 下的 loss / makespan / runtime trade-off。

运行：
    python experiments/revision_p0_scaling.py
输出：
    output/revision/p0_scaling.json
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
from src.scheduler.greedy_scheduler import GreedyScheduler
from src.scheduler.cbba_scheduler import CBBAScheduler
from src.scheduler.zhang_cnp_scheduler import ZhangCNPScheduler

SEEDS = list(range(42, 47))
N_VALUES = [30, 100, 200]
K_VALUES = [10, 20, 50]
OUT_DIR = ROOT + '/output/revision'


def uav_mix(n):
    light = round(0.47 * n)
    medium = round(0.33 * n)
    heavy = n - light - medium
    return light, medium, heavy


def build_env(n_uavs, seed):
    random.seed(seed)
    env = Environment(1000, 1000)
    env.max_simulation_time = 500

    risks = ([FireRiskLevel.LOW] * 5 + [FireRiskLevel.MEDIUM] * 4
             + [FireRiskLevel.HIGH] * 3)
    random.shuffle(risks)
    for risk in risks:
        env.add_fire(random.uniform(50, 950), random.uniform(50, 950), risk)

    light, medium, heavy = uav_mix(n_uavs)
    types = [UAVType.LIGHT] * light + [UAVType.MEDIUM] * medium + [UAVType.HEAVY] * heavy
    random.shuffle(types)
    for uav_type in types:
        env.add_uav(env.base_position[0], env.base_position[1], uav_type)
    return env


def make_scheduler(name, env):
    if name.startswith('MFU-K'):
        k = int(name.split('K')[1])
        sched = MFU_ACNPScheduler(env, max_iterations=10, candidate_policy='mixed')
        sched.MAX_CANDIDATES = k
        return sched
    if name == 'MFU-strict':
        return MFU_ACNPScheduler(env, max_iterations=10, candidate_policy='type_strict')
    if name == 'C-CNP':
        return CCNPScheduler(env)
    if name == 'C-CNP-zero':
        return CCNPScheduler(env, zero_delay=True)
    if name == 'Greedy':
        return GreedyScheduler(env)
    if name == 'CBBA':
        return CBBAScheduler(env)
    if name == 'Zhang':
        return ZhangCNPScheduler(env)
    raise ValueError(name)


def run_once(name, n_uavs, seed, reannounce_interval=None):
    env = build_env(n_uavs, seed)
    scheduler = make_scheduler(name, env)
    if reannounce_interval is not None:
        scheduler.REANNOUNCE_INTERVAL = reannounce_interval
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

    return {
        'communication': (scheduler.communication_count
                          + getattr(scheduler, 'event_communication_count', 0)),
        'runtime_s': runtime,
        'makespan': env.current_time,
        'fire_loss': env.get_total_fire_loss(),
        'success_rate': env.get_fire_control_success_rate(),
    }


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    algorithms = (['MFU-K%d' % k for k in K_VALUES]
                  + ['MFU-strict', 'C-CNP', 'C-CNP-zero', 'Greedy', 'CBBA', 'Zhang'])
    results = {}

    for n_uavs in N_VALUES:
        print('\n' + '=' * 90)
        print(f'N = {n_uavs} UAVs')
        print('=' * 90)
        print(f"{'algorithm':<12}{'comm':>12}{'runtime ms':>12}"
              f"{'makespan':>11}{'loss':>14}{'success':>9}")
        results[n_uavs] = {}
        for alg in algorithms:
            vals = [run_once(alg, n_uavs, seed) for seed in SEEDS]
            summary = {key: mean(v[key] for v in vals)
                       for key in ('communication', 'runtime_s', 'makespan',
                                   'fire_loss', 'success_rate')}
            results[n_uavs][alg] = summary
            print(f"{alg:<12}{summary['communication']:12.1f}"
                  f"{summary['runtime_s'] * 1000:12.2f}"
                  f"{summary['makespan']:11.1f}"
                  f"{summary['fire_loss']:14.0f}"
                  f"{summary['success_rate'] * 100:8.1f}%")

    # 计算 MFU 相对 C-CNP 的通信节省比例。
    savings = {}
    for n_uavs in N_VALUES:
        cnp_comm = results[n_uavs]['C-CNP']['communication']
        savings[n_uavs] = {
            'MFU-K%d' % k: 1.0 - results[n_uavs]['MFU-K%d' % k]['communication'] / cnp_comm
            for k in K_VALUES
        }
    results['communication_saving_vs_CCNP'] = savings
    print('\nCommunication saving vs C-CNP:')
    for n_uavs in N_VALUES:
        print(f"  N={n_uavs}: " + ', '.join(
            f"{k}={v * 100:.1f}%" for k, v in savings[n_uavs].items()))

    # 通信优先模式：仅在需求上升/候选耗尽时刷新（不再周期性重广播）。
    print('\nEvent-driven mode (reannounce_interval=inf):')
    event_mode = {}
    for n_uavs in (100, 200):
        event_mode[n_uavs] = {}
        for k in (10, 20):
            alg = 'MFU-K%d' % k
            vals = [run_once(alg, n_uavs, seed, reannounce_interval=1e9)
                    for seed in SEEDS]
            summary = {key: mean(v[key] for v in vals)
                       for key in ('communication', 'runtime_s', 'makespan',
                                   'fire_loss', 'success_rate')}
            event_mode[n_uavs][alg] = summary
            cnp_comm = results[n_uavs]['C-CNP']['communication']
            saving = 1.0 - summary['communication'] / cnp_comm
            print(f"  N={n_uavs} {alg}: comm={summary['communication']:.0f} "
                  f"(saving vs C-CNP {saving * 100:.1f}%), "
                  f"loss={summary['fire_loss']:.0f}, makespan={summary['makespan']:.1f}")
    results['event_driven_mode'] = event_mode

    path = os.path.join(OUT_DIR, 'p0_scaling.json')
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(results, f, indent=2, ensure_ascii=False)
    print(f'\nSaved -> {path}')


if __name__ == '__main__':
    main()
