import sys
import os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT + '')

import importlib.util
import random
import json
import os
from collections import defaultdict
from src.environment import Environment
from src.fire import FireRiskLevel
from src.scheduler.mfu_acnp_scheduler import MFU_ACNPScheduler
from src.scheduler.ccnp_scheduler import CCNPScheduler
from src.scheduler.dcta_scheduler import DCTAScheduler
from src.scheduler.greedy_scheduler import GreedyScheduler
from src.uav import UAVStatus, UAVType

SEEDS = range(42, 67)
DEPLOY = {'30uav': dict(num_light=14, num_medium=10, num_heavy=6),
          '20uav': dict(num_light=9, num_medium=7, num_heavy=4)}


def mean(xs):
    return sum(xs) / len(xs) if xs else 0.0


def mean_skip_none(xs):
    v = [x for x in xs if x is not None]
    return sum(v) / len(v) if v else None


def mfu_variant_factory(**kw):
    def make(env, max_iterations=10, enable_event_handling=True, **extra):
        return MFU_ACNPScheduler(env, max_iterations=max_iterations,
                                 enable_event_handling=enable_event_handling, **kw)
    return make


def run_nominal(scheduler_factory, seed, deploy):
    random.seed(seed)
    env = Environment(1000, 1000)
    env.max_simulation_time = 500
    env.generate_experiment_two_fires()
    env.generate_experiment_two_uavs(**deploy)
    fire_risk = {f.id: f.risk_level for f in env.fires.values()}
    sched = scheduler_factory(env, max_iterations=10)

    refills = defaultdict(int)
    first_arrival = {}
    heavy_arrive = defaultdict(list)
    total_comm = 0

    def _heavy_arrived(u):
        if u.uav_type != UAVType.HEAVY:
            return
        if u.target is None or u.target not in fire_risk:
            return
        if fire_risk[u.target] != FireRiskLevel.HIGH:
            return
        if u.id in first_arrival:
            return
        if u.status == UAVStatus.EXTINGUISHING:
            first_arrival[u.id] = env.current_time
            heavy_arrive[u.target].append(env.current_time)

    while not env.is_simulation_complete():
        prev_status = {u.id: u.status for u in env.uavs.values()}
        active = env.get_active_fires()
        avail = env.get_available_uavs()
        if active and avail:
            sched.reset_metrics()
            sched.assign_tasks(list(env.uavs.values()), list(env.fires.values()))
            total_comm += sched.communication_count
        env.step()
        for u in env.uavs.values():
            if prev_status.get(u.id) == UAVStatus.REFILLING and u.status == UAVStatus.IDLE:
                refills[u.id] += 1
            _heavy_arrived(u)
        for f in env.fires.values():
            if f.is_extinguished and f.extinguish_end_time is None:
                f.extinguish_end_time = env.current_time

    acquired = sum((1 + refills[u.id]) * u.capacity for u in env.uavs.values())
    remaining = sum(u.current_resources for u in env.uavs.values())
    delivered = acquired - remaining
    util = delivered / acquired if acquired > 0 else 0.0
    heavy_lat = []
    for t in heavy_arrive.values():
        heavy_lat.append(min(t))

    return {
        'makespan': env.current_time,
        'loss': env.get_total_fire_loss(),
        'success': env.get_fire_control_success_rate(),
        'response': env.get_average_dispatch_response_speed(),
        'match': env.get_task_matching_accuracy(sched.assignment_history),
        'comm': total_comm,
        'utilization': util,
        'heavy_latency': mean(heavy_lat) if heavy_lat else None,
    }


def nominal_part():
    variants = {
        'full': mfu_variant_factory(),
        'no_directed_broadcast': mfu_variant_factory(use_global_broadcast=True),
        'fixed_equal_weights': mfu_variant_factory(fixed_weights=(1 / 3, 1 / 3, 1 / 3)),
        'Greedy': GreedyScheduler,
        'C-CNP': CCNPScheduler,
        'DCTA': DCTAScheduler,
    }
    out = {}
    for dname, deploy in DEPLOY.items():
        res = {v: {k: [] for k in
                   ('makespan', 'loss', 'success', 'response', 'match', 'comm', 'utilization', 'heavy_latency')}
               for v in variants}
        for v, fac in variants.items():
            for s in SEEDS:
                r = run_nominal(fac, s, deploy)
                for k in res[v]:
                    res[v][k].append(r[k])
        out[dname] = {v: {k: (mean(res[v][k]) if k != 'heavy_latency'
                              else mean_skip_none(res[v][k])) for k in res[v]} for v in variants}
        print(f"\n===== nominal {dname} =====")
        hdr = f"{'variant':<22} {'match%':>7} {'make':>7} {'loss':>13} {'succ%':>6} {'comm':>7} {'util%':>6} {'H-lat':>7}"
        print(hdr)
        for v in variants:
            r = out[dname][v]
            hl = f"{r['heavy_latency']:.1f}" if r['heavy_latency'] else '   -'
            print(f"{v:<22} {r['match']*100:7.2f} {r['makespan']:7.1f} {r['loss']:13,.0f} "
                  f"{r['success']*100:6.1f} {r['comm']:7.0f} {r['utilization']*100:6.1f} {hl:>7}")
    return out


def events_part():
    spec = importlib.util.spec_from_file_location(
        'rex3', ROOT + '/experiments/run_experiment_three.py')
    M = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(M)
    scen = ['A_uav_failure', 'B_fire_escalation', 'C_composite']
    variants = {
        'full': dict(enable_swap=True, enable_replacement=True),
        'swap_off': dict(enable_swap=False, enable_replacement=True),
        'repl_off': dict(enable_swap=True, enable_replacement=False),
        'both_off': dict(enable_swap=False, enable_replacement=False),
    }

    class _S(MFU_ACNPScheduler):
        def __init__(self, env, max_iterations=10, enable_event_handling=True):
            super().__init__(env, max_iterations=max_iterations,
                             enable_event_handling=enable_event_handling,
                             enable_swap=_S.kw['enable_swap'],
                             enable_replacement=_S.kw['enable_replacement'])

    out = {}
    for sk in scen:
        out[sk] = {}
        for v, kw in variants.items():
            _S.kw = kw
            rows = []
            for seed in SEEDS:
                env = M.setup_environment(seed)
                M.MFU_ACNPScheduler = _S
                r = M.run_single_run(env, True, M.SCENARIOS[sk]['events'], baseline=False)
                rows.append(r)
            out[sk][v] = {m: mean([r[m] for r in rows if r[m] is not None]) for m in
                          ('makespan', 'total_fire_loss', 'matching_accuracy',
                           'escalated_fire_cumulative_loss', 'escalated_fire_extinguish_time',
                           'task_recovery_time', 'fire_control_gap_duration',
                           'fire_control_success_rate')}
        print(f"\n===== events {sk} =====")
        for v in variants:
            r = out[sk][v]
            esc = r['escalated_fire_cumulative_loss']
            esc_s = f"{esc/1000:.0f}k" if esc else '   -'
            ext = f"{r['escalated_fire_extinguish_time']:.0f}" if r['escalated_fire_extinguish_time'] else '  -'
            rec = f"{r['task_recovery_time']:.1f}" if r['task_recovery_time'] else '   -'
            print(f"{v:<9} make={r['makespan']:6.1f} loss={r['total_fire_loss']/1e6:6.2f}M "
                  f"match={r['matching_accuracy']*100:5.1f}% escLoss={esc_s} ext={ext} rec={rec}")
    return out


def main():
    nominal = nominal_part()
    events = events_part()
    outdir = ROOT + '/output/results'
    os.makedirs(outdir, exist_ok=True)
    with open(f'{outdir}/ablation_nominal.json', 'w') as f:
        json.dump(nominal, f, indent=2, ensure_ascii=False)
    with open(f'{outdir}/ablation_events.json', 'w') as f:
        json.dump(events, f, indent=2, ensure_ascii=False, default=str)
    print('\nsaved ->', outdir)


if __name__ == '__main__':
    main()
