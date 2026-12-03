import os
import sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT + '')

import random
from src.environment import Environment
from src.fire import Fire
from src.uav import UAV, UAVType
from src.scheduler.mfu_acnp_scheduler import MFU_ACNPScheduler


def test_detail():
    random.seed(42)
    env = Environment(1000, 1000)
    
    # 创建火点
    risks = [3]*2 + [5]*3 + [10]*5
    for r in risks:
        env.add_fire(random.uniform(50, 950), random.uniform(50, 950), r)
    
    # 创建无人机
    types = [UAVType.LIGHT]*3 + [UAVType.MEDIUM]*4 + [UAVType.HEAVY]*3
    for t in types * 4:  # 30架
        env.add_uav(random.uniform(50, 950), random.uniform(50, 950), t)
    
    print(f"火点数量: {len(env.fires)}")
    print(f"无人机数量: {len(env.uavs)}")
    
    # 统计各类型火点和无人机
    high_fires = sum(1 for f in env.fires.values() if f.risk_level == 10)
    med_fires = sum(1 for f in env.fires.values() if f.risk_level == 5)
    low_fires = sum(1 for f in env.fires.values() if f.risk_level == 3)
    print(f"高风险火: {high_fires}, 中风险: {med_fires}, 低风险: {low_fires}")
    
    heavy_uavs = sum(1 for u in env.uavs.values() if u.uav_type == UAVType.HEAVY)
    med_uavs = sum(1 for u in env.uavs.values() if u.uav_type == UAVType.MEDIUM)
    light_uavs = sum(1 for u in env.uavs.values() if u.uav_type == UAVType.LIGHT)
    print(f"重型机: {heavy_uavs}, 中型机: {med_uavs}, 轻型机: {light_uavs}")
    
    scheduler = MFU_ACNPScheduler(env, max_iterations=5)
    fires = list(env.fires.values())
    uavs = list(env.uavs.values())
    
    scheduler.assign_tasks(uavs, fires)
    
    stats = scheduler.get_communication_stats()
    print(f"\n通信统计:")
    print(f"  广播次数: {stats['broadcast_count']}")
    print(f"  投标次数: {stats['bid_count']}")
    print(f"  合同次数: {stats['contract_count']}")
    print(f"  总通信: {stats['total_communication']}")


if __name__ == '__main__':
    for scale in [30, 60, 100]:
        print(f"\n{'='*40}")
        print(f"规模: {scale}")
        print(f"{'='*40}")
        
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
        
        heavy_uavs = sum(1 for u in env.uavs.values() if u.uav_type == UAVType.HEAVY)
        print(f"重型无人机: {len(env.uavs)}架中, {heavy_uavs}架重型")
        
        scheduler = MFU_ACNPScheduler(env, max_iterations=5)
        fires = list(env.fires.values())
        uavs = list(env.uavs.values())
        
        scheduler.assign_tasks(uavs, fires)
        
        stats = scheduler.get_communication_stats()
        print(f"  广播: {stats['broadcast_count']}, 投标: {stats['bid_count']}, 合同: {stats['contract_count']}")
        print(f"  总通信: {stats['total_communication']}")