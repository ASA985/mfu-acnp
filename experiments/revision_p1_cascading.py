"""P1-G 级联失效与防振荡实验（IEEE Access 大修）。

在 t=20 和 t=40 注入 3/5/10 架 UAV 同时失效，比较：
  - MFU（带修复冷却与次数上限）
  - MFU（无冷却，noCooldown）
  - C-CNP-zero、Zhang、CBBA

指标：成功率、fire loss、makespan、平均恢复时间、未恢复火点数、
      重分配次数、冷却拦截次数（oscillation_events）。

运行：
    python experiments/revision_p1_cascading.py
输出：
    output/revision/p1_cascading.json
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

from src.fire import FireStatus, FireRiskLevel
from src.uav import UAVStatus, UAVType
from src.scheduler.greedy_risk_capability_scheduler import GreedyRiskCapabilityScheduler

import revision_p0_utility as p0
import revision_p0_baselines as baselines

SEEDS = list(range(42, 52))
SCENARIOS = ('stock', 'dispersed', 'scarce_heavy')
FAILURE_COUNTS = (3, 5, 10)
FAILURE_TIMES = (20, 40)
OUT_DIR = ROOT + '/output/revision'


def make_scheduler(name, env):
    if name == 'MFU':
        sched = baselines.make_scheduler('MFU-soft', env)
        return sched
    if name == 'MFU-noCooldown':
        sched = baselines.make_scheduler('MFU-soft', env)
        sched.REPAIR_COOLDOWN = 0.0
        sched.MAX_REPAIRS_PER_FIRE = 10 ** 9
        return sched
    if name == 'C-CNP-zero':
        return baselines.make_scheduler('C-CNP-zero', env)
    if name == 'Zhang':
        return baselines.make_scheduler('Zhang', env)
    if name == 'CBBA':
        return baselines.make_scheduler('CBBA', env)
    if name == 'GreedyRC':
        return GreedyRiskCapabilityScheduler(env)
    raise ValueError(name)


def inject_failures(env, scheduler, count, pending_recovery):
    candidates = [u for u in env.uavs.values()
                  if u.is_active and u.status in (UAVStatus.MOVING_TO_TARGET,
                                                  UAVStatus.EXTINGUISHING)
                  and u.target is not None]
    if len(candidates) < count:
        idle = [u for u in env.uavs.values()
                if u.is_active and u.status == UAVStatus.IDLE]
        random.shuffle(idle)
        candidates += idle[:count - len(candidates)]

    random.shuffle(candidates)
    selected = candidates[:count]
    injected = 0
    for uav in selected:
        fire_id = uav.target
        fire = env.fires.get(fire_id) if fire_id is not None else None
        uav.is_active = False
        uav.status = UAVStatus.IDLE
        uav.target = None
        uav.target_position = None
        if fire is not None:
            fire.remove_assigned_uav(uav.id)
            if not fire.is_extinguished:
                pending_recovery.setdefault(fire.id, env.current_time)
        scheduler.handle_event('uav_failure', {
            'failed_uav_id': uav.id,
            'fire_id': fire_id,
        })
        injected += 1
    return injected


def run_once(alg, scenario, failure_count, seed):
    random.seed(seed)
    env = p0.build_env(scenario, seed)
    scheduler = make_scheduler(alg, env)

    pending_recovery = {}
    recovery_times = []
    failures_injected = 0
    bursts_done = set()

    while not env.is_simulation_complete():
        if env.current_time in FAILURE_TIMES and env.current_time not in bursts_done:
            bursts_done.add(env.current_time)
            failures_injected += inject_failures(env, scheduler, failure_count, pending_recovery)

        active = env.get_active_fires()
        available = env.get_available_uavs()
        if active and available:
            scheduler.assign_tasks(list(env.uavs.values()), list(env.fires.values()))

        env.step()
        for fire in env.fires.values():
            if fire.is_extinguished and fire.extinguish_end_time is None:
                fire.extinguish_end_time = env.current_time

        for fire_id in list(pending_recovery):
            fire = env.fires.get(fire_id)
            if fire is None or fire.is_extinguished:
                recovery_times.append(env.current_time - pending_recovery.pop(fire_id))
                continue
            if any(u.is_active and u.target == fire_id for u in env.uavs.values()):
                recovery_times.append(env.current_time - pending_recovery.pop(fire_id))

    log = scheduler.event_response_log if hasattr(scheduler, 'event_response_log') else []
    replacement_success = sum(1 for e in log
                              if e.get('event_type') == 'uav_failure'
                              and e.get('action') == 'replacement'
                              and e.get('success'))
    cooldown_defers = sum(1 for e in log
                          if e.get('event_type') == 'uav_failure'
                          and e.get('action') == 'cooldown_defer')
    accelerated = sum(1 for e in log
                      if e.get('event_type') == 'uav_failure'
                      and e.get('action') == 'accelerated_fallback')

    return {
        'fire_loss': env.get_total_fire_loss(),
        'makespan': env.current_time,
        'success_rate': env.get_fire_control_success_rate(),
        'failures_injected': failures_injected,
        'recovery_success': replacement_success,
        'cooldown_defers': cooldown_defers,
        'accelerated_fallbacks': accelerated,
        'oscillation_events': getattr(scheduler, 'oscillation_events', 0),
        'mean_recovery_time': mean(recovery_times) if recovery_times else 0.0,
        'unresolved_fires': len(pending_recovery),
    }


REPEAT_TIMES = (20, 21, 22, 23, 24)
REPEAT_TIMES_EARLY = (2, 3, 4, 5, 6)


def run_repeated(alg, scenario, seed):
    """同一火点在短时间内被反复打断，用于验证 cooldown 防振荡。"""
    random.seed(seed)
    env = p0.build_env(scenario, seed)
    # 增加空闲预备队，使“可修复”情形下的冷却机制可被观测。
    for _ in range(30):
        env.add_uav(env.base_position[0], env.base_position[1], UAVType.MEDIUM)
    scheduler = make_scheduler(alg, env)
    fired = set()
    cooldown_defers = 0
    replacements = 0
    target_fire = None

    while not env.is_simulation_complete():
        if target_fire is None:
            active = [f for f in env.get_active_fires() if f.risk_level == FireRiskLevel.HIGH]
            if active:
                target_fire = active[0].id

        if (env.current_time in REPEAT_TIMES_EARLY and env.current_time not in fired
                and target_fire is not None):
            fired.add(env.current_time)
            fire = env.fires.get(target_fire)
            if fire is not None and not fire.is_extinguished:
                # 移除该火点上的一架 UAV（若有），再触发一次失效事件。
                assigned = [u for u in env.uavs.values()
                            if u.is_active and u.target == target_fire]
                failed_id = None
                if assigned:
                    uav = assigned[0]
                    failed_id = uav.id
                    uav.is_active = False
                    uav.status = UAVStatus.IDLE
                    uav.target = None
                    uav.target_position = None
                    fire.remove_assigned_uav(uav.id)
                scheduler.handle_event('uav_failure', {
                    'failed_uav_id': failed_id, 'fire_id': target_fire})
                log = scheduler.event_response_log if hasattr(scheduler, 'event_response_log') else []
                if log:
                    action = log[-1].get('action')
                    if action == 'cooldown_defer':
                        cooldown_defers += 1
                    elif action == 'replacement':
                        replacements += 1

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
        'cooldown_defers': cooldown_defers,
        'replacements': replacements,
        'oscillation_events': getattr(scheduler, 'oscillation_events', 0),
    }


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    algorithms = ('MFU', 'MFU-noCooldown', 'GreedyRC', 'C-CNP-zero', 'Zhang', 'CBBA')
    metrics = ('fire_loss', 'makespan', 'success_rate', 'failures_injected',
               'recovery_success', 'cooldown_defers', 'accelerated_fallbacks',
               'oscillation_events', 'mean_recovery_time', 'unresolved_fires')
    results = {}

    for scenario in SCENARIOS:
        results[scenario] = {}
        for failure_count in FAILURE_COUNTS:
            print('\n' + '=' * 100)
            print(f'Scenario={scenario}, simultaneous failures={failure_count} x {len(FAILURE_TIMES)} bursts')
            print('=' * 100)
            print(f"{'algorithm':<16}{'loss':>13}{'makespan':>10}{'success':>9}"
                  f"{'recovery_s':>12}{'cooldown':>10}{'oscill':>8}{'unresolved':>12}")
            results[scenario][failure_count] = {}
            for alg in algorithms:
                vals = [run_once(alg, scenario, failure_count, seed) for seed in SEEDS]
                summary = {key: mean(v[key] for v in vals) for key in metrics}
                results[scenario][failure_count][alg] = summary
                print(f"{alg:<16}{summary['fire_loss']:13.0f}"
                      f"{summary['makespan']:10.1f}"
                      f"{summary['success_rate'] * 100:8.1f}%"
                      f"{summary['mean_recovery_time']:12.1f}"
                      f"{summary['cooldown_defers']:10.1f}"
                      f"{summary['oscillation_events']:8.1f}"
                      f"{summary['unresolved_fires']:12.1f}")

    print('\n' + '=' * 100)
    print('Repeated interruptions on the same fire (t=20..24)')
    print('=' * 100)
    repeat_results = {}
    for scenario in SCENARIOS:
        repeat_results[scenario] = {}
        print(f'[{scenario}]')
        for alg in ('MFU', 'MFU-noCooldown'):
            vals = [run_repeated(alg, scenario, seed) for seed in SEEDS]
            summary = {key: mean(v[key] for v in vals)
                       for key in ('fire_loss', 'makespan', 'success_rate',
                                   'cooldown_defers', 'replacements', 'oscillation_events')}
            repeat_results[scenario][alg] = summary
            print(f"  {alg:<16} loss={summary['fire_loss']:.0f} "
                  f"success={summary['success_rate'] * 100:.1f}% "
                  f"cooldown_defers={summary['cooldown_defers']:.1f} "
                  f"replacements={summary['replacements']:.1f} "
                  f"oscill={summary['oscillation_events']:.1f}")
    results['repeated_interruptions'] = repeat_results

    path = os.path.join(OUT_DIR, 'p1_cascading.json')
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(results, f, indent=2, ensure_ascii=False)
    print(f'\nSaved -> {path}')


if __name__ == '__main__':
    main()
