"""P0-F 通信现实性实验（IEEE Access 大修）。

在调度器外层叠加通信信道：
  - 丢包率 p = 0 / 5% / 10% / 20%
  - 固定延迟 2 步
  - 单步带宽上限 20 个合同

指标：fire loss、makespan、成功率、重传率（dropped / (delivered+dropped)）。

运行：
    python experiments/revision_p0_channel.py
输出：
    output/revision/p0_channel.json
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

from src.channel import ChannelAwareScheduler
from src.fire import FireRiskLevel

import revision_p0_utility as p0
import revision_p0_baselines as baselines

SEEDS = list(range(42, 52))
OUT_DIR = ROOT + '/output/revision'

SCENARIOS = ('stock', 'dispersed', 'scarce_heavy')
ALGORITHMS = ('MFU-soft', 'GreedyRC', 'C-CNP-zero', 'Zhang', 'CBBA')
CONDITIONS = {
    'ideal': dict(loss_rate=0.0, latency=0.0, bandwidth=None),
    'loss5': dict(loss_rate=0.05, latency=0.0, bandwidth=None),
    'loss10': dict(loss_rate=0.10, latency=0.0, bandwidth=None),
    'loss20': dict(loss_rate=0.20, latency=0.0, bandwidth=None),
    'latency2': dict(loss_rate=0.0, latency=2.0, bandwidth=None),
    'bw20': dict(loss_rate=0.0, latency=0.0, bandwidth=20),
    'disconnect': dict(loss_rate=0.0, latency=0.0, bandwidth=None, disconnect_window=(0, 500), disconnect_fraction=0.3),
}


def run_once(alg, scenario, condition, seed):
    env = p0.build_env(scenario, seed)
    inner = baselines.make_scheduler(alg, env)
    spec = CONDITIONS[condition]
    scheduler = ChannelAwareScheduler(
        inner,
        loss_rate=spec['loss_rate'],
        latency=spec['latency'],
        bandwidth=spec['bandwidth'],
        disconnect_window=spec.get('disconnect_window'),
        disconnect_fraction=spec.get('disconnect_fraction', 0.0),
        rng=random.Random(seed * 1000 + 7),
    )

    while not env.is_simulation_complete():
        active = env.get_active_fires()
        available = env.get_available_uavs()
        if active and available:
            scheduler.assign_tasks(list(env.uavs.values()), list(env.fires.values()))
        env.step()
        for fire in env.fires.values():
            if fire.is_extinguished and fire.extinguish_end_time is None:
                fire.extinguish_end_time = env.current_time

    extinguished = [f for f in env.fires.values() if f.is_extinguished]
    delivered = sum(f.total_suppressant_received for f in env.fires.values())
    effective = sum(f.initial_required_resources for f in extinguished)
    attempts = scheduler.delivered_contracts + scheduler.dropped_contracts
    return {
        'fire_loss': env.get_total_fire_loss(),
        'high_risk_loss': sum(f.get_fire_loss() for f in env.fires.values()
                              if f.risk_level == FireRiskLevel.HIGH),
        'makespan': env.current_time,
        'success_rate': env.get_fire_control_success_rate(),
        'wasted_suppressant': max(0.0, delivered - effective),
        'communication': (inner.communication_count
                          + getattr(inner, 'event_communication_count', 0)),
        'dropped_contracts': scheduler.dropped_contracts,
        'delivered_contracts': scheduler.delivered_contracts,
        'retransmission_rate': (scheduler.dropped_contracts / attempts) if attempts else 0.0,
    }


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    metrics = ('fire_loss', 'high_risk_loss', 'makespan', 'success_rate',
               'wasted_suppressant', 'communication', 'dropped_contracts',
               'delivered_contracts', 'retransmission_rate')
    results = {}

    for scenario in SCENARIOS:
        results[scenario] = {}
        print('\n' + '=' * 96)
        print(f'Scenario: {scenario}')
        print('=' * 96)
        print(f"{'condition':<10}{'algorithm':<12}{'loss':>14}{'makespan':>10}"
              f"{'success':>9}{'retrans%':>10}{'dropped':>9}")
        for condition in CONDITIONS:
            results[scenario][condition] = {}
            for alg in ALGORITHMS:
                vals = [run_once(alg, scenario, condition, seed) for seed in SEEDS]
                summary = {key: mean(v[key] for v in vals) for key in metrics}
                results[scenario][condition][alg] = summary
                print(f"{condition:<10}{alg:<12}{summary['fire_loss']:14.0f}"
                      f"{summary['makespan']:10.1f}"
                      f"{summary['success_rate'] * 100:8.1f}%"
                      f"{summary['retransmission_rate'] * 100:9.1f}%"
                      f"{summary['dropped_contracts']:9.1f}")

    path = os.path.join(OUT_DIR, 'p0_channel.json')
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(results, f, indent=2, ensure_ascii=False)
    print(f'\nSaved -> {path}')


if __name__ == '__main__':
    main()
