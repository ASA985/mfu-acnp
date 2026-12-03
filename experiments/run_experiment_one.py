import os
import sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT + '')

import random
import json
from src.environment import Environment
from src.fire import Fire
from src.uav import UAV, UAVType
from src.scheduler.ccnp_scheduler import CCNPScheduler
from src.scheduler.dcta_scheduler import DCTAScheduler
from src.scheduler.mfu_acnp_scheduler import MFU_ACNPScheduler
from src.scheduler.greedy_scheduler import GreedyScheduler


def set_random_seed(seed: int = 42):
    random.seed(seed)


def mean(values):
    return sum(values) / len(values) if values else 0.0


def create_fires_medium(env, num_fires: int = 10):
    """中等风险火配置: 20%低风险 + 30%中风险 + 50%高风险"""
    env.reset()
    env.fires.clear()
    env.fire_id_counter = 0
    
    risks = [3]*2 + [5]*3 + [10]*5
    
    for _ in range(num_fires):
        x = random.uniform(50, 950)
        y = random.uniform(50, 950)
        risk = random.choice(risks)
        env.add_fire(x, y, risk)
    
    return list(env.fires.values())


def create_uavs_medium(env, num_uavs: int):
    """中等机型配置: 30%轻型 + 40%中型 + 30%重型"""
    env.uavs.clear()
    env.uav_id_counter = 0
    
    types = [UAVType.LIGHT]*3 + [UAVType.MEDIUM]*4 + [UAVType.HEAVY]*3
    
    full_types = []
    while len(full_types) < num_uavs:
        full_types.extend(types)
    full_types = full_types[:num_uavs]
    random.shuffle(full_types)
    
    for uav_type in full_types:
        x = random.uniform(50, 950)
        y = random.uniform(50, 950)
        env.add_uav(x, y, uav_type)
    
    return list(env.uavs.values())


def run_simulation(scheduler, env, fires, uavs):
    assignments = scheduler.assign_tasks(uavs, fires)
    comm_stats = scheduler.get_communication_stats()
    
    task_pool_size = len([f for f in fires if not f.is_extinguished])
    success_rate = (len(assignments) / task_pool_size * 100) if task_pool_size > 0 else 0
    
    return {
        'total_comm': comm_stats['total_communication'],
        'broadcast': comm_stats['broadcast_count'],
        'bid': comm_stats['bid_count'],
        'contract': comm_stats['contract_count'],
        'tasks_assigned': len(assignments),
        'task_pool_size': task_pool_size,
        'success_rate': success_rate
    }


def run_experiment():
    print("=" * 70)
    print("实验一：大规模集群通信扩展性测试")
    print("=" * 70)
    print("\n配置: medium火情 + medium无人机")
    print("对比算法: MFU-ACNP, C-CNP, DCTA, Greedy")
    
    # 实验方案要求的规模档位
    uav_scales = [20, 40, 60, 80, 100, 120, 140, 160, 180, 200]
    num_runs = 5
    
    algorithms = {
        'MFU-ACNP': MFU_ACNPScheduler,
        'C-CNP': CCNPScheduler,
        'DCTA': DCTAScheduler,
        'Greedy': GreedyScheduler
    }
    
    results = {}
    
    for scale in uav_scales:
        results[scale] = {}
        
        for alg_name, scheduler_class in algorithms.items():
            comm_list = []
            success_list = []
            
            for run in range(num_runs):
                set_random_seed(42 + run)
                
                env = Environment(1000, 1000)
                fires = create_fires_medium(env, 10)
                uavs = create_uavs_medium(env, scale)
                
                scheduler = scheduler_class(env, max_iterations=5)
                result = run_simulation(scheduler, env, fires, uavs)
                
                comm_list.append(result['total_comm'])
                success_list.append(result['success_rate'])
            
            results[scale][alg_name] = {
                'total_comm': mean(comm_list),
                'success_rate': mean(success_list)
            }
        
        ccp = results[scale]['C-CNP']['total_comm']
        mfu = results[scale]['MFU-ACNP']['total_comm']
        print(f"规模{scale:3d}: C-CNP={ccp:.0f}, MFU-ACNP={mfu:.0f}, DCTA={results[scale]['DCTA']['total_comm']:.0f}, Greedy={results[scale]['Greedy']['total_comm']:.0f}")
    
    analyze_results(results, uav_scales)
    save_results(results)


def analyze_results(results, scales):
    print("\n" + "=" * 70)
    print("结果汇总")
    print("=" * 70)
    
    print("\n【总通信次数对比】")
    print(f"\n{'规模':<8}", end="")
    for alg in ['C-CNP', 'MFU-ACNP', 'DCTA', 'Greedy']:
        print(f"{alg:<12}", end="")
    print()
    print("-" * 55)
    
    for scale in scales:
        print(f"{scale:<8}", end="")
        for alg in ['C-CNP', 'MFU-ACNP', 'DCTA', 'Greedy']:
            val = results[scale][alg]['total_comm']
            print(f"{val:<12.0f}", end="")
        print()
    
    print("\n【任务分配成功率】")
    print(f"\n{'规模':<8}", end="")
    for alg in ['C-CNP', 'MFU-ACNP', 'DCTA', 'Greedy']:
        print(f"{alg:<12}", end="")
    print()
    print("-" * 55)
    
    for scale in scales:
        print(f"{scale:<8}", end="")
        for alg in ['C-CNP', 'MFU-ACNP', 'DCTA', 'Greedy']:
            val = results[scale][alg]['success_rate']
            print(f"{val:<12.1f}", end="")
        print()
    
    print("\n【MFU-ACNP vs C-CNP 通信降低率】")
    reductions = []
    for scale in scales:
        ccp = results[scale]['C-CNP']['total_comm']
        mfu = results[scale]['MFU-ACNP']['total_comm']
        reduction = (ccp - mfu) / ccp * 100 if ccp > 0 else 0
        reductions.append(reduction)
        print(f"  规模{scale:3d}: {reduction:+.1f}%")
    
    print(f"\n平均通信开销降低率: {mean(reductions):+.1f}%")


def save_results(results):
    output_dir = ROOT + '/output/results'
    import os
    os.makedirs(output_dir, exist_ok=True)
    
    filepath = f'{output_dir}/experiment_one_results.json'
    with open(filepath, 'w') as f:
        json.dump(results, f, indent=2)
    
    print(f"\n结果已保存到: {filepath}")


if __name__ == '__main__':
    run_experiment()