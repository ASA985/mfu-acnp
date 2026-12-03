import sys
import os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT + '')

import random
import time as _time
import json
import os
import math
from src.environment import Environment
from src.fire import FireRiskLevel
from src.uav import UAV, UAVType, UAVStatus
from src.scheduler.mfu_acnp_scheduler import MFU_ACNPScheduler
from src.scheduler.dcta_scheduler import DCTAScheduler

SEEDS = range(42, 67)


def mean(xs):
    return sum(xs) / len(xs) if xs else 0.0


def deploy_of(n):
    return dict(num_light=round(n * 0.3), num_medium=round(n * 0.4), num_heavy=round(n * 0.3))


def base_run(seed, uav30=True, n=None, m=12, fires_custom=None, wind=0.0, cap_scale=1.0,
             loss_p=0.0, disconnect=False, mult_fail=False):
    random.seed(seed)
    env = Environment(1000, 1000)
    env.max_simulation_time = 500
    if fires_custom is not None:
        nf = fires_custom
        risk_pool = [FireRiskLevel.LOW] * int(nf * 5 / 12) + [FireRiskLevel.MEDIUM] * int(nf * 4 / 12) \
            + [FireRiskLevel.HIGH] * (nf - int(nf * 5 / 12) - int(nf * 4 / 12))
        random.shuffle(risk_pool)
        for r in risk_pool:
            env.add_fire(random.uniform(50, 950), random.uniform(50, 950), r)
        env.generate_experiment_two_uavs(num_light=14, num_medium=10, num_heavy=6)
    elif n is not None:
        d = deploy_of(n)
        nf = m
        risk_pool = [FireRiskLevel.LOW] * int(nf * 5 / 12) + [FireRiskLevel.MEDIUM] * int(nf * 4 / 12) \
            + [FireRiskLevel.HIGH] * (nf - int(nf * 5 / 12) - int(nf * 4 / 12))
        random.shuffle(risk_pool)
        for r in risk_pool:
            env.add_fire(random.uniform(50, 950), random.uniform(50, 950), r)
        env.generate_experiment_two_uavs(**d)
    elif uav30:
        env.generate_experiment_two_fires()
        env.generate_experiment_two_uavs(num_light=14, num_medium=10, num_heavy=6)
    else:
        env.generate_experiment_two_fires()
        env.generate_experiment_two_uavs(num_light=9, num_medium=7, num_heavy=4)

    if cap_scale != 1.0:
        for u in env.uavs.values():
            u.capacity = round(u.capacity * cap_scale)
            u.current_resources = u.capacity

    if wind:
        env.weather['wind'] = wind

    # packet-loss subclass behavior: drop a fraction of submitted bids
    class _S(MFU_ACNPScheduler):
        def _collect_bids(self, broadcast_results):
            if loss_p <= 0:
                return super()._collect_bids(broadcast_results)
            rng = random.Random(seed * 10000 + int(env.current_time))
            for fid in list(broadcast_results.keys()):
                broadcast_results[fid] = [u for u in broadcast_results[fid]
                                          if rng.random() >= loss_p]
            return super()._collect_bids(broadcast_results)

    sched_cls = _S if loss_p > 0 else MFU_ACNPScheduler
    sched = sched_cls(env, max_iterations=10)

    # disconnection window plan (per run, deterministic per seed)
    disc_until = {}
    if disconnect:
        rng = random.Random(seed)
        t0 = rng.uniform(60, 160)
        dur = 25.0
        victims = rng.sample(list(env.uavs.values()), 3)
        for u in victims:
            disc_until[u.id] = (t0, t0 + dur)

    fail_times = []
    if mult_fail:
        rng = random.Random(seed)
        for _ in range(3):
            fail_times.append(rng.uniform(40, 220))
        fail_times.sort()

    assign_time = []
    step_time = []
    total_comm = 0

    while not env.is_simulation_complete():
        t = env.current_time
        if disconnect:
            for u in env.uavs.values():
                if u.id in disc_until:
                    a, b = disc_until[u.id]
                    if a <= t < b:
                        if u.is_active:
                            u.is_active = False
                    elif t >= b and not u.is_active:
                        u.is_active = True
        if mult_fail and fail_times and t >= fail_times[0]:
            fail_times.pop(0)
            cand = [u for u in env.uavs.values() if u.is_active and u.status in
                    (UAVStatus.MOVING_TO_TARGET, UAVStatus.EXTINGUISHING)]
            if cand:
                u = random.Random(seed).choice(cand) if False else cand[random.randrange(len(cand))]
                fid = u.target
                u.is_active = False
                if fid is not None:
                    sched.handle_event('uav_failure', {'fire_id': fid})

        active = env.get_active_fires()
        avail = env.get_available_uavs()
        if active and avail:
            sched.reset_metrics()
            t0 = _time.perf_counter()
            sched.assign_tasks(list(env.uavs.values()), list(env.fires.values()))
            assign_time.append(_time.perf_counter() - t0)
            total_comm += sched.communication_count
        t0 = _time.perf_counter()
        env.step()
        step_time.append(_time.perf_counter() - t0)
        for f in env.fires.values():
            if f.is_extinguished and f.extinguish_end_time is None:
                f.extinguish_end_time = env.current_time

    return {
        'makespan': env.current_time,
        'loss': env.get_total_fire_loss(),
        'success': env.get_fire_control_success_rate(),
        'match': env.get_task_matching_accuracy(sched.assignment_history),
        'comm': total_comm,
        'assign_ms': mean(assign_time) * 1e3 if assign_time else 0.0,
        'step_ms': mean(step_time) * 1e3 if step_time else 0.0,
        'max_assign_ms': max(assign_time) * 1e3 if assign_time else 0.0,
    }


def collect(cfg, tag, keys=('makespan', 'loss', 'success', 'match', 'comm', 'assign_ms', 'step_ms', 'max_assign_ms')):
    rows = [base_run(s, **cfg) for s in SEEDS]
    out = {k: mean([r[k] for r in rows]) for k in keys}
    for k in keys:
        vals = [r[k] for r in rows]
        m = mean(vals)
        out[k + '_std'] = math.sqrt(sum((v - m) ** 2 for v in vals) / (len(vals) - 1))
    return out


def main():
    out = {}
    print('wind sensitivity (30uav):')
    for w in (0, 5, 10, 20):
        out[f'wind_{w}'] = collect({'wind': w}, 'wind')
        r = out[f'wind_{w}']
        print(f'  wind={w}: make={r["makespan"]:.1f} loss={r["loss"]/1e6:.2f}M succ={r["success"]*100:.1f}%')

    print('endurance/payload scale (20uav, resource-constrained):')
    for c in (0.7, 1.0, 1.3):
        out[f'cap_{c}_20uav'] = collect({'uav30': False, 'cap_scale': c}, 'cap')
        r = out[f'cap_{c}_20uav']
        print(f'  cap={c}: make={r["makespan"]:.1f} loss={r["loss"]/1e6:.2f}M succ={r["success"]*100:.1f}%')

    print('packet loss (30uav):')
    for p in (0.0, 0.1, 0.2):
        out[f'ploss_{p}'] = collect({'loss_p': p}, 'ploss')
        r = out[f'ploss_{p}']
        print(f'  p={p}: make={r["makespan"]:.1f} loss={r["loss"]/1e6:.2f}M comm={r["comm"]:.0f}')

    print('disconnection (30uav):')
    out['disconn'] = collect({'disconnect': True}, 'disc')
    r = out['disconn']
    print(f'  disc: make={r["makespan"]:.1f} loss={r["loss"]/1e6:.2f}M succ={r["success"]*100:.1f}%')

    print('repeated random failures (20uav):')
    out['multifail'] = collect({'uav30': False, 'mult_fail': True}, 'fail')
    r = out['multifail']
    print(f'  mfail: make={r["makespan"]:.1f} loss={r["loss"]/1e6:.2f}M succ={r["success"]*100:.1f}%')

    print('fire-count scaling at N=30 (MFU):')
    for m in (6, 12, 20):
        out[f'M{m}_N30'] = collect({'fires_custom': m}, 'mscale')
        r = out[f'M{m}_N30']
        print(f'  M={m}: make={r["makespan"]:.1f} loss={r["loss"]/1e6:.2f}M succ={r["success"]*100:.1f}%')

    print('large full missions M=20 (MFU) + runtime:')
    for n in (60, 100):
        out[f'N{n}_M20'] = collect({'n': n, 'm': 20}, 'scale')
        r = out[f'N{n}_M20']
        print(f'  N={n}: make={r["makespan"]:.1f} loss={r["loss"]/1e6:.2f}M succ={r["success"]*100:.1f}% '
              f'match={r["match"]*100:.1f}% comm={r["comm"]:.0f} assign_avg={r["assign_ms"]:.3f}ms '
              f'step_avg={r["step_ms"]:.3f}ms')

    outdir = ROOT + '/output/results'
    os.makedirs(outdir, exist_ok=True)
    with open(f'{outdir}/sensitivity_scaling.json', 'w') as f:
        json.dump(out, f, indent=2, ensure_ascii=False)
    print('saved ->', f'{outdir}/sensitivity_scaling.json')


if __name__ == '__main__':
    main()
