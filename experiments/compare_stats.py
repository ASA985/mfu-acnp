import os
import sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT + '')

import random
from src.environment import Environment
from src.fire import Fire
from src.uav import UAV, UAVType
from src.scheduler.ccnp_scheduler import CCNPScheduler
from src.scheduler.mfu_acnp_scheduler import MFU_ACNPScheduler


def test_both():
    for scale in [30, 60, 100]:
        print(f"\n{'='*50}")
        print(f"规模: {scale}")
        print(f"{'='*50}")
        
        # C-CNP
        random.seed(42)
        env = Environment(1000, 1000)
        risks = [3]*2 + [5]*3 + [10]*5
        for r in risks:
            env.add_fire(random.uniform(50, 950), random.uniform(50, 950), r)
        types = [UAVType.LIGHT]*3 + [UAVType.MEDIUM]*4 + [UAVType.HEAVY]*3
        for t in types * (scale // 10 + 1):
            if len(env.uavs) >= scale:
                break
            env.add_uav(random.uniform(50, 950), random.uniform(50, 950), t)
        
        scheduler = CCNPScheduler(env, max_iterations=5)
        scheduler.assign_tasks(list(env.uavs.values()), list(env.fires.values()))
        stats = scheduler.get_communication_stats()
        print(f"C-CNP: 广播={stats['broadcast_count']}, 投标={stats['bid_count']}, 合同={stats['contract_count']}, 总={stats['total_communication']}")
        
        # MFU-ACNP
        random.seed(42)
        env = Environment(1000, 1000)
        risks = [3]*2 + [5]*3 + [10]*5
        for r in risks:
            env.add_fire(random.uniform(50, 950), random.uniform(50, 950), r)
        types = [UAVType.LIGHT]*3 + [UAVType.MEDIUM]*4 + [UAVType.HEAVY]*3
        for t in types * (scale // 10 + 1):
            if len(env.uavs) >= scale:
                break
            env.add_uav(random.uniform(50, 950), random.uniform(50, 950), t)
        
        scheduler = MFU_ACNPScheduler(env, max_iterations=5)
        scheduler.assign_tasks(list(env.uavs.values()), list(env.fires.values()))
        stats = scheduler.get_communication_stats()
        print(f"MFU-ACNP: 广播={stats['broadcast_count']}, 投标={stats['bid_count']}, 合同={stats['contract_count']}, 总={stats['total_communication']}")


if __name__ == '__main__':
    test_both()