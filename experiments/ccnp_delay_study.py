import sys
import os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT + '')

import random
import json
import os
from src.environment import Environment
from src.scheduler.ccnp_scheduler import CCNPScheduler
from src.scheduler.mfu_acnp_scheduler import MFU_ACNPScheduler

SEEDS = range(42, 67)


def run(seed, uav30, delay_mode):
    random.seed(seed)
    env = Environment(1000, 1000)
    env.max_simulation_time = 500
    env.generate_experiment_two_fires()
    if uav30:
        env.generate_experiment_two_uavs(num_light=14, num_medium=10, num_heavy=6)
    else:
        env.generate_experiment_two_uavs(num_light=9, num_medium=7, num_heavy=4)

    sched = CCNPScheduler(env, max_iterations=10)
    if delay_mode == 'zero':
        sched.CNP_BASE_DELAY = 0.0
        sched.CNP_PER_BID_DELAY = 0.0
    elif delay_mode == 'half':
        sched.CNP_BASE_DELAY = 7.5
        sched.CNP_PER_BID_DELAY = 0.6

    while not env.is_simulation_complete():
        active = env.get_active_fires()
        avail = env.get_available_uavs()
        if active and avail:
            sched.reset_metrics()
            sched.assign_tasks(list(env.uavs.values()), list(env.fires.values()))
        env.step()
        for f in env.fires.values():
            if f.is_extinguished and f.extinguish_end_time is None:
                f.extinguish_end_time = env.current_time

    return {
        'makespan': env.current_time,
        'loss': env.get_total_fire_loss(),
        'success': env.get_fire_control_success_rate(),
        'response': env.get_average_dispatch_response_speed(),
        'match': env.get_task_matching_accuracy(sched.assignment_history),
    }


def run_mfu(seed, uav30):
    random.seed(seed)
    env = Environment(1000, 1000)
    env.max_simulation_time = 500
    env.generate_experiment_two_fires()
    if uav30:
        env.generate_experiment_two_uavs(num_light=14, num_medium=10, num_heavy=6)
    else:
        env.generate_experiment_two_uavs(num_light=9, num_medium=7, num_heavy=4)
    sched = MFU_ACNPScheduler(env, max_iterations=10)
    while not env.is_simulation_complete():
        active = env.get_active_fires()
        avail = env.get_available_uavs()
        if active and avail:
            sched.reset_metrics()
            sched.assign_tasks(list(env.uavs.values()), list(env.fires.values()))
        env.step()
        for f in env.fires.values():
            if f.is_extinguished and f.extinguish_end_time is None:
                f.extinguish_end_time = env.current_time
    return {
        'makespan': env.current_time,
        'loss': env.get_total_fire_loss(),
        'success': env.get_fire_control_success_rate(),
        'response': env.get_average_dispatch_response_speed(),
        'match': env.get_task_matching_accuracy(sched.assignment_history),
    }


def stats(rows, key):
    vals = [r[key] for r in rows]
    return sum(vals) / len(vals)


def main():
    out = {}
    for tag, uav30 in (('30uav', True), ('20uav', False)):
        res = {}
        for mode in ('orig', 'half', 'zero'):
            res[mode] = [run(s, uav30, mode) for s in SEEDS]
        res['mfu'] = [run_mfu(s, uav30) for s in SEEDS]
        out[tag] = {m: {k: stats(res[m], k) for k in res[m][0]} for m in res}
        print(f"\n===== {tag} =====")
        for mode in ('mfu', 'orig', 'half', 'zero'):
            r = out[tag][mode]
            print(f"{mode:6s} makespan={r['makespan']:7.1f}  loss={r['loss']:12,.0f}  "
                  f"success={r['success']*100:5.1f}%  match={r['match']*100:5.2f}%  resp={r['response']:6.2f}")

    outdir = ROOT + '/output/results'
    os.makedirs(outdir, exist_ok=True)
    with open(f'{outdir}/ccnp_delay_study.json', 'w') as f:
        json.dump(out, f, indent=2, ensure_ascii=False)
    print('\nsaved ->', f'{outdir}/ccnp_delay_study.json')


if __name__ == '__main__':
    main()
