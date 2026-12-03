import sys
import os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT + '')

import random
import json
import os
import math
from src.environment import Environment
from src.fire import Fire, FireRiskLevel, FireStatus
from src.uav import UAV, UAVType, UAVStatus
from src.scheduler.mfu_acnp_scheduler import MFU_ACNPScheduler


VERSIONS = {
    'MFU-ACNP-Full':   {'label': 'MFU-ACNP (Full)',    'event_handling': True},
    'MFU-ACNP-NoEvent': {'label': 'MFU-ACNP (NoEvent)', 'event_handling': False},
}

SCENARIOS = {
    'A_uav_failure': {
        'name': 'Scenario A: UAV Failure',
        'events': [{'type': 'uav_failure', 'time': 30}],
        'metrics': [
            'task_recovery_time', 'fire_control_gap_duration',
            'fire_control_success_rate', 'makespan', 'total_fire_loss',
            'fire_control_rate', 'matching_accuracy', 'event_handled',
            'escalated_fire_extinguish_time', 'escalated_fire_cumulative_loss',
        ],
        'report_metrics': [
            ('task_recovery_time',          '平均灭火恢复时间 (s)'),
            ('fire_control_gap_duration',   '平均覆盖中断时长 (s)'),
            ('fire_control_success_rate',   '受影响火点最终灭火率'),
            ('makespan',                    '任务完成时间 (s)'),
            ('matching_accuracy',           '匹配精度'),
        ],
    },
    'B_fire_escalation': {
        'name': 'Scenario B: Fire Escalation',
        'events': [{'type': 'fire_escalation', 'time': 30}],
        'metrics': [
            'task_recovery_time', 'fire_control_gap_duration',
            'communication_extra_overhead', 'fire_control_success_rate',
            'system_continuity_index', 'makespan', 'total_fire_loss',
            'fire_control_rate', 'matching_accuracy', 'event_handled',
            'escalated_fire_extinguish_time', 'escalated_fire_cumulative_loss',
        ],
        'report_metrics': [
            ('task_recovery_time',          '平均灭火恢复时间 (s)'),
            ('fire_control_gap_duration',   '平均覆盖中断时长 (s)'),
            ('communication_extra_overhead','事件响应通信开销'),
            ('fire_control_success_rate',   '受影响火点最终灭火率'),
            ('system_continuity_index',     '火点强度稳定指数'),
            ('escalated_fire_extinguish_time', '升级火点事件后灭火时间 (s)'),
            ('escalated_fire_cumulative_loss', '升级火点事件后增量损失'),
            ('makespan',                    '任务完成时间 (s)'),
            ('matching_accuracy',           '匹配精度'),
        ],
    },
    'C_composite': {
        'name': 'Scenario C: Composite Events',
        'events': [
            {'type': 'uav_failure', 'time': 30},
            {'type': 'fire_escalation', 'time': 30},
        ],
        'metrics': [
            'task_recovery_time', 'fire_control_gap_duration',
            'fire_control_success_rate', 'system_continuity_index',
            'makespan', 'total_fire_loss',
            'fire_control_rate', 'matching_accuracy', 'event_handled',
            'swap_operations', 'replacement_operations',
            'escalated_fire_extinguish_time', 'escalated_fire_cumulative_loss',
        ],
        'report_metrics': [
            ('task_recovery_time',          '平均灭火恢复时间 (s)'),
            ('fire_control_gap_duration',   '平均覆盖中断时长 (s)'),
            ('fire_control_success_rate',   '受影响火点最终灭火率'),
            ('system_continuity_index',     '火点强度稳定指数'),
            ('escalated_fire_extinguish_time', '升级火点事件后灭火时间 (s)'),
            ('escalated_fire_cumulative_loss', '升级火点事件后增量损失'),
            ('makespan',                    '任务完成时间 (s)'),
            ('matching_accuracy',           '匹配精度'),
        ],
    },
}

NUM_RUNS = 25
ALL_METRIC_KEYS = [
    'task_recovery_time', 'fire_control_gap_duration',
    'communication_extra_overhead', 'fire_control_success_rate',
    'system_continuity_index', 'makespan', 'total_fire_loss',
    'fire_control_rate', 'matching_accuracy', 'event_handled',
    'swap_operations', 'replacement_operations',
    'escalated_fire_extinguish_time', 'escalated_fire_cumulative_loss',
]
SEED_START = 42


def setup_environment(seed):
    random.seed(seed)
    env = Environment(1000, 1000)
    env.max_simulation_time = 500
    env.generate_experiment_two_fires()
    env.generate_experiment_two_uavs(num_light=9, num_medium=7, num_heavy=4)
    return env


def _extinguishing_uavs_for_fire(env, fire_id):
    return [u for u in env.uavs.values()
            if u.target == fire_id and u.is_active
            and u.status == UAVStatus.EXTINGUISHING]


def _fire_is_covered(env, fire_id):
    return len(_extinguishing_uavs_for_fire(env, fire_id)) > 0


def _fire_has_assigned_uav(env, fire_id):
    return any(u.target == fire_id and u.is_active for u in env.uavs.values())


def run_single_run(env, enable_event_handling, scenario_events, baseline=False):
    scheduler = MFU_ACNPScheduler(
        env, max_iterations=10,
        enable_event_handling=enable_event_handling,
    )
    scheduler._full_dispatch = True

    if not baseline:
        for ec in scenario_events:
            env.schedule_event(ec['type'], ec['time'])

    event_inject_time = None
    events_injected = False
    affected_fire_ids = set()
    escalated_fire_id = None
    escalated_fire_loss_pre = None
    escalated_fire_extinguish_time = None
    escalated_fire_loss_post = None

    task_recovery_times = {}
    gap_start = {}
    gap_end = {}

    pre_event_states = {}
    post_event_states = {}

    while not env.is_simulation_complete():
        new_events = env.process_events()

        if new_events:
            events_injected = True
            event_inject_time = env.current_time
            scheduler._full_dispatch = True

        for evt in new_events:
            fire_id = evt['result'].get('fire_id')
            evt_type = evt.get('type')
            if fire_id is not None:
                affected_fire_ids.add(fire_id)
                f = env.fires.get(fire_id)
                if f:
                    if evt_type == 'fire_escalation':
                        old_max_intensity = evt['result'].get('old_max_intensity', f.max_intensity)
                        old_growth_rate = evt['result'].get('old_growth_rate', f.intensity_growth)
                    else:
                        old_max_intensity = f.max_intensity
                        old_growth_rate = f.intensity_growth
                    pre_event_states[fire_id] = {
                        'intensity': f.intensity,
                        'max_intensity': old_max_intensity,
                        'cumulative_loss': f.cumulative_loss,
                        'growth_rate': old_growth_rate,
                    }
                if not _fire_has_assigned_uav(env, fire_id):
                    gap_start[fire_id] = env.current_time
                if evt_type == 'fire_escalation':
                    escalated_fire_id = fire_id
                    escalated_fire_loss_pre = f.cumulative_loss if f else None

            scheduler.handle_event(evt['type'], evt['result'])

            if fire_id is not None and fire_id not in gap_start:
                if not _fire_has_assigned_uav(env, fire_id):
                    gap_start[fire_id] = env.current_time

        if new_events:
            for fid, f in list(env.fires.items()):
                if f.is_extinguished:
                    continue
                if fid not in gap_start:
                    if not _fire_has_assigned_uav(env, fid):
                        gap_start[fid] = env.current_time

        if events_injected:
            if enable_event_handling:
                active_fires = env.get_active_fires()
                available_uavs = env.get_available_uavs()
                has_fallback = bool(scheduler._accelerated_fallback_fires)
                if active_fires and (available_uavs or has_fallback):
                    scheduler.assign_tasks(list(env.uavs.values()), list(env.fires.values()))
            else:
                residual_delay = 10
                if env.current_time >= event_inject_time + residual_delay:
                    active_fires = env.get_active_fires()
                    available_uavs = env.get_available_uavs()
                    if active_fires and available_uavs:
                        scheduler.assign_tasks(list(env.uavs.values()),
                                              list(env.fires.values()))
        else:
            if env.current_time == 0 or env.current_time % 10 == 0:
                scheduler.assign_tasks(list(env.uavs.values()), list(env.fires.values()))

        scheduler.record_communication_snapshot()
        env.step()

        for f in list(env.fires.values()):
            if f.is_extinguished and f.extinguish_end_time is None:
                f.extinguish_end_time = env.current_time
                if escalated_fire_id is not None and f.id == escalated_fire_id:
                    escalated_fire_extinguish_time = env.current_time
                    escalated_fire_loss_post = f.cumulative_loss

        for fid in list(affected_fire_ids):
            if fid in gap_start and fid not in gap_end:
                if _fire_has_assigned_uav(env, fid):
                    gap_end[fid] = env.current_time
            if _fire_is_covered(env, fid):
                if fid not in task_recovery_times:
                    task_recovery_times[fid] = env.current_time

        if event_inject_time is not None and event_inject_time + 20 <= env.current_time:
            for fid in affected_fire_ids:
                if fid not in post_event_states:
                    f = env.fires.get(fid)
                    if f:
                        post_event_states[fid] = {
                            'intensity': f.intensity,
                            'max_intensity': f.max_intensity,
                            'cumulative_loss': f.cumulative_loss,
                        }

    makespan = env.current_time
    total_fire_loss = env.get_total_fire_loss()
    fire_control_rate = env.get_fire_control_success_rate()
    matching_accuracy = env.get_task_matching_accuracy(scheduler.assignment_history)

    recovery_times = []
    for fid in affected_fire_ids:
        if fid in task_recovery_times:
            t0 = event_inject_time if event_inject_time is not None else 30.0
            recovery_times.append(task_recovery_times[fid] - t0)
    avg_task_recovery_time = (sum(recovery_times) / len(recovery_times)
                              if recovery_times else None)

    total_gap = 0.0
    for fid in affected_fire_ids:
        if fid not in gap_start:
            continue
        t_start = gap_start[fid]
        t_end = gap_end.get(fid, env.current_time)
        total_gap += max(0.0, t_end - t_start)
    avg_gap = total_gap / max(len(affected_fire_ids), 1)

    comm_extra = scheduler.event_communication_count if event_inject_time is not None else 0

    affected_extinguished_count = 0
    for fid in affected_fire_ids:
        f = env.fires.get(fid)
        if f and f.is_extinguished:
            affected_extinguished_count += 1
    fire_control_success = (affected_extinguished_count / max(len(affected_fire_ids), 1))

    continuity_values = []
    for fid in affected_fire_ids:
        pre_intensity = pre_event_states.get(fid, {}).get('intensity', 1)
        pre_max = pre_event_states.get(fid, {}).get('max_intensity', 200)
        post_intensity = post_event_states.get(fid, {}).get('intensity', pre_intensity)
        post_max = post_event_states.get(fid, {}).get('max_intensity', pre_max)
        pre_ratio = pre_intensity / max(pre_max, 1.0)
        post_ratio = post_intensity / max(post_max, 1.0)
        if pre_ratio > 0:
            ci = max(0.0, min(1.0, 1.0 - abs(post_ratio - pre_ratio) / pre_ratio))
            continuity_values.append(ci)
    avg_continuity = (sum(continuity_values) / len(continuity_values)
                      if continuity_values else 1.0)

    swap_count = scheduler.performance_metrics.get('swap_operations', 0)
    repl_count = scheduler.performance_metrics.get('replacement_operations', 0)

    event_handled = False
    if event_inject_time is not None:
        event_handled = any(
            e.get('success') for e in scheduler.event_response_log
            if e.get('time') == event_inject_time
        )

    escalated_fire_extinguish_time_s = None
    escalated_fire_cumulative_loss = None
    if escalated_fire_id is not None and escalated_fire_extinguish_time is not None:
        escalated_fire_extinguish_time_s = (escalated_fire_extinguish_time
                                            - event_inject_time)
        escalated_fire_cumulative_loss = (escalated_fire_loss_post
                                          - escalated_fire_loss_pre)

    return {
        'makespan': makespan,
        'total_fire_loss': total_fire_loss,
        'fire_control_rate': fire_control_rate,
        'matching_accuracy': matching_accuracy,
        'task_recovery_time': avg_task_recovery_time,
        'fire_control_gap_duration': avg_gap,
        'communication_extra_overhead': comm_extra,
        'fire_control_success_rate': fire_control_success,
        'system_continuity_index': avg_continuity,
        'event_handled': event_handled,
        'swap_operations': swap_count,
        'replacement_operations': repl_count,
        'num_affected_fires': len(affected_fire_ids),
        'affected_fire_ids': sorted(affected_fire_ids),
        'event_inject_time': event_inject_time,
        'escalated_fire_extinguish_time': escalated_fire_extinguish_time_s,
        'escalated_fire_cumulative_loss': escalated_fire_cumulative_loss,
    }


def run_baseline():
    print("=" * 72)
    print(" Step 1: Baseline Verification (No Events, {} runs)".format(NUM_RUNS))
    print("=" * 72)

    seeds = list(range(SEED_START, SEED_START + NUM_RUNS))
    baseline = {v: {'makespan': [], 'total_fire_loss': [],
                    'fire_control_rate': [], 'matching_accuracy': []}
                for v in VERSIONS}

    for seed in seeds:
        for vk, vc in VERSIONS.items():
            env = setup_environment(seed)
            r = run_single_run(env, vc['event_handling'], [], baseline=True)
            for k in baseline[vk]:
                baseline[vk][k].append(r[k])

    for vk in VERSIONS:
        ms = compute_stats(baseline[vk]['makespan'])
        fc = compute_stats(baseline[vk]['fire_control_rate'])
        ma = compute_stats(baseline[vk]['matching_accuracy'])
        fl = compute_stats(baseline[vk]['total_fire_loss'])
        print("  {:25s}  任务完成时间 = {:7.1f} +/- {:5.1f} s   "
              "火灾控制率 = {:.2%} +/- {:.2%}   "
              "匹配精度 = {:.2%} +/- {:.2%}   "
              "总损失 = {:8.1f}".format(
                  VERSIONS[vk]['label'], ms['mean'], ms['std'],
                  fc['mean'], fc['std'], ma['mean'], ma['std'], fl['mean']))

    a = baseline['MFU-ACNP-Full']['makespan']
    b = baseline['MFU-ACNP-NoEvent']['makespan']
    diff = sum(abs(x - y) for x, y in zip(a, b)) / len(a)
    if diff < 1.0:
        print("\n  PASS: Mean makespan difference = {:.2f} s  "
              "(both versions equivalent without events)".format(diff))
    else:
        print("\n  WARNING: Mean makespan difference = {:.2f} s".format(diff))

    return baseline


def run_scenario(scenario_key, scenario_cfg):
    print("\n" + "=" * 72)
    print(" {}".format(scenario_cfg['name']))
    print(" Events: {}".format(scenario_cfg['events']))
    print(" {} runs (seeds {}..{})".format(NUM_RUNS, SEED_START,
                                           SEED_START + NUM_RUNS - 1))
    print("=" * 72)

    metric_names = scenario_cfg['metrics']

    results = {v: {m: [] for m in metric_names} for v in VERSIONS}

    for run_idx in range(NUM_RUNS):
        seed = SEED_START + run_idx
        for vk, vc in VERSIONS.items():
            env = setup_environment(seed)
            r = run_single_run(env, vc['event_handling'], scenario_cfg['events'])
            for m in metric_names:
                results[vk][m].append(r[m])

        if run_idx == 0:
            print("\n  Seed 42 sample:")
            for vk in VERSIONS:
                rec = results[vk].get('task_recovery_time', [None])[0]
                rec_s = "{:.1f} s".format(rec) if rec is not None else "N/A"
                gap = results[vk].get('fire_control_gap_duration', [0])[0]
                succ = results[vk].get('fire_control_success_rate', [1.0])[0]
                cont = results[vk].get('system_continuity_index', [1.0])[0]
                comm = results[vk].get('communication_extra_overhead', [0])[0]
                esc_time = results[vk].get('escalated_fire_extinguish_time', [None])[0]
                esc_loss = results[vk].get('escalated_fire_cumulative_loss', [None])[0]
                esc_time_s = "{:.1f} s".format(esc_time) if esc_time is not None else "N/A"
                esc_loss_s = "{:.1f}".format(esc_loss) if esc_loss is not None else "N/A"
                print("    {:25s}  灭火恢复={:>10s}  中断={:6.1f} s  "
                      "灭火率={:.0%}  强度稳定={:.3f}  通信={:.0f}  "
                      "升级灭火={:>10s}  升级损失={:>10s}".format(
                          VERSIONS[vk]['label'], rec_s, gap, succ, cont, comm,
                          esc_time_s, esc_loss_s))

        if (run_idx + 1) % 10 == 0:
            print("    ... {:2d}/{:2d} runs done".format(run_idx + 1, NUM_RUNS))

    print_summary(scenario_cfg['name'], results, scenario_key)
    return results


def compute_stats(values):
    v = [x for x in values if x is not None]
    n = len(v)
    if n == 0:
        return {'mean': 0.0, 'std': 0.0, 'min': 0.0, 'max': 0.0, 'n_valid': 0}
    m = sum(v) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in v) / (n - 1)) if n > 1 else 0.0
    return {'mean': m, 'std': sd, 'min': min(v), 'max': max(v), 'n_valid': n}


def print_summary(name, results, scenario_key):
    print("\n  --- {}  Summary ---".format(name))
    report_metrics = SCENARIOS[scenario_key]['report_metrics']

    for mkey, mlabel in report_metrics:
        print("    {}:".format(mlabel))
        for vk in VERSIONS:
            st = compute_stats(results[vk][mkey])
            print("      {:25s}  {:12.3f} +/- {:10.3f}  (n={})".format(
                VERSIONS[vk]['label'], st['mean'], st['std'], st['n_valid']))


def save_results(all_data):
    out_dir = ROOT + '/output/results'
    os.makedirs(out_dir, exist_ok=True)

    ser = {}
    for key, val in all_data.items():
        if key == '_baseline':
            ser['_baseline'] = {
                v: {m: [None if x is None else x for x in val[v][m]]
                    for m in val[v]}
                for v in VERSIONS
            }
        else:
            ser[key] = {
                v: {m: [None if x is None else x for x in val[v].get(m, [None] * NUM_RUNS)]
                    for m in ALL_METRIC_KEYS}
                for v in VERSIONS
            }

    fp = os.path.join(out_dir, 'exp3_internal_comparison.json')
    with open(fp, 'w', encoding='utf-8') as f:
        json.dump(ser, f, indent=2, ensure_ascii=False)
    print("\nResults saved to: {}".format(fp))


def main():
    print("=" * 72)
    print(" EXP III: Internal Mechanism Comparison — MFU-ACNP")
    print(" Event-Triggered Local Renegotiation: Swap & Replacement")
    print("=" * 72)
    print(" Config: 20 UAVs (L/M/H = 9/7/4), 12 Fires (L/M/H = 5/4/3)")
    print(" Map: 1000m x 1000m, Base: (0, 0), T_max = 500 s")
    print(" Events injected at T = 30 s")
    print(" {} runs per scenario (seeds {}..{})".format(NUM_RUNS, SEED_START,
                                                         SEED_START + NUM_RUNS - 1))
    print("=" * 72)

    all_data = {}

    all_data['_baseline'] = run_baseline()

    for skey, scfg in SCENARIOS.items():
        all_data[skey] = run_scenario(skey, scfg)

    save_results(all_data)
    return all_data


if __name__ == '__main__':
    main()