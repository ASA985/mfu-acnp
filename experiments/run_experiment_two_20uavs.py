import os
import sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT + '')

import random
import json
from src.environment import Environment
from src.fire import Fire, FireRiskLevel
from src.uav import UAV, UAVType, UAVStatus
from src.scheduler.ccnp_scheduler import CCNPScheduler
from src.scheduler.dcta_scheduler import DCTAScheduler
from src.scheduler.mfu_acnp_scheduler import MFU_ACNPScheduler
from src.scheduler.greedy_scheduler import GreedyScheduler


def mean(values):
    return sum(values) / len(values) if values else 0.0


def run_single_experiment(algorithm_name, scheduler_class, seed=42):
    random.seed(seed)

    env = Environment(1000, 1000)
    env.max_simulation_time = 500

    env.generate_experiment_two_fires()
    env.generate_experiment_two_uavs(num_light=9, num_medium=7, num_heavy=4)

    scheduler = scheduler_class(env, max_iterations=10)

    while not env.is_simulation_complete():
        active_fires = env.get_active_fires()
        available_uavs = env.get_available_uavs()

        if active_fires and available_uavs:
            scheduler.reset_metrics()
            scheduler.assign_tasks(
                list(env.uavs.values()),
                list(env.fires.values())
            )

        env.step()

        for fire in list(env.fires.values()):
            if fire.is_extinguished and fire.extinguish_end_time is None:
                fire.extinguish_end_time = env.current_time

    makespan = env.current_time
    total_fire_loss = env.get_total_fire_loss()
    fire_control_rate = env.get_fire_control_success_rate()
    avg_dispatch_response_speed = env.get_average_dispatch_response_speed()
    matching_accuracy = env.get_task_matching_accuracy(scheduler.assignment_history)

    extinguished_count = sum(1 for f in env.fires.values() if f.is_extinguished)
    total_fires = len(env.fires)

    return {
        'makespan': makespan,
        'total_fire_loss': total_fire_loss,
        'fire_control_rate': fire_control_rate,
        'fire_control_count': extinguished_count,
        'total_fires': total_fires,
        'avg_dispatch_response_speed': avg_dispatch_response_speed,
        'matching_accuracy': matching_accuracy,
    }


def run_experiment():
    print("=" * 70)
    print("实验二（资源受限）：异构火灾场景下的任务效能对抗 (20架UAV)")
    print("=" * 70)
    print("\n场景配置: 12个火点(低/中/高=5/4/3), 20架无人机(轻/中/重=9/7/4)")
    print("对比算法: MFU-ACNP, Greedy, C-CNP, DCTA")
    print("评价指标: Makespan, 火灾总损失度, 火点控制成功率, 调度响应速度, 任务匹配准确率")

    algorithms = {
        'MFU-ACNP': MFU_ACNPScheduler,
        'Greedy': GreedyScheduler,
        'C-CNP': CCNPScheduler,
        'DCTA': DCTAScheduler
    }

    num_runs = 25

    results = {alg: {
        'makespan': [],
        'total_fire_loss': [],
        'fire_control_rate': [],
        'fire_control_count': [],
        'avg_dispatch_response_speed': [],
        'matching_accuracy': []
    } for alg in algorithms}

    for run_idx in range(num_runs):
        seed = 42 + run_idx
        print(f"\n--- 第 {run_idx + 1}/{num_runs} 次仿真 (seed={seed}) ---")

        for alg_name, scheduler_class in algorithms.items():
            result = run_single_experiment(alg_name, scheduler_class, seed)

            results[alg_name]['makespan'].append(result['makespan'])
            results[alg_name]['total_fire_loss'].append(result['total_fire_loss'])
            results[alg_name]['fire_control_rate'].append(result['fire_control_rate'])
            results[alg_name]['fire_control_count'].append(result['fire_control_count'])
            results[alg_name]['avg_dispatch_response_speed'].append(result['avg_dispatch_response_speed'])
            results[alg_name]['matching_accuracy'].append(result['matching_accuracy'])

            if run_idx == 0:
                print(f"  {alg_name}: Makespan={result['makespan']:.1f}s, "
                      f"损失={result['total_fire_loss']:.1f}, "
                      f"控制率={result['fire_control_rate']:.2%}, "
                      f"调度响应速度={result['avg_dispatch_response_speed']:.1f}s, "
                      f"匹配准确率={result['matching_accuracy']:.2%}")

    summary = analyze_results(results, algorithms)
    save_results(results, summary)

    return results, summary


def analyze_results(results, algorithms):
    print("\n" + "=" * 70)
    print("实验二(20架UAV) 结果汇总")
    print("=" * 70)

    summary = {}

    metrics = ['makespan', 'total_fire_loss', 'fire_control_rate', 'avg_dispatch_response_speed', 'matching_accuracy']
    metric_names = {
        'makespan': '任务完工时间(Makespan)',
        'total_fire_loss': '火灾总损失度',
        'fire_control_rate': '火点控制成功率',
        'avg_dispatch_response_speed': '调度响应速度',
        'matching_accuracy': '任务匹配准确率'
    }

    for metric in metrics:
        print(f"\n【{metric_names[metric]}】")
        print(f"{'算法':<15} {'均值':<12}")
        print("-" * 27)

        for alg_name in algorithms:
            values = results[alg_name][metric]
            avg = mean(values)

            if alg_name not in summary:
                summary[alg_name] = {}
            summary[alg_name][metric] = {'mean': avg}

            if metric in ['fire_control_rate', 'matching_accuracy']:
                print(f"{alg_name:<15} {avg:<12.2%}")
            else:
                print(f"{alg_name:<15} {avg:<12.2f}")

    print("\n" + "=" * 70)
    print("MFU-ACNP 优势分析 (资源受限场景)")
    print("=" * 70)

    mfu = summary['MFU-ACNP']
    for alg_name in ['Greedy', 'C-CNP', 'DCTA']:
        if alg_name not in summary:
            continue
        other = summary[alg_name]
        print(f"\nMFU-ACNP vs {alg_name}:")

        print(f"  Makespan: MFU-ACNP={mfu['makespan']['mean']:.2f}, {alg_name}={other['makespan']['mean']:.2f}")
        print(f"  火灾损失: MFU-ACNP={mfu['total_fire_loss']['mean']:.2f}, {alg_name}={other['total_fire_loss']['mean']:.2f}")
        print(f"  控制成功率: MFU-ACNP={mfu['fire_control_rate']['mean']:.2%}, {alg_name}={other['fire_control_rate']['mean']:.2%}")
        print(f"  调度响应速度: MFU-ACNP={mfu['avg_dispatch_response_speed']['mean']:.2f}, {alg_name}={other['avg_dispatch_response_speed']['mean']:.2f}")
        print(f"  匹配准确率: MFU-ACNP={mfu['matching_accuracy']['mean']:.2%}, {alg_name}={other['matching_accuracy']['mean']:.2%}")

    return summary


def save_results(results, summary):
    output_dir = ROOT + '/output/results'
    import os
    os.makedirs(output_dir, exist_ok=True)

    raw_data = {}
    for alg_name in results:
        raw_data[alg_name] = {}
        for metric in results[alg_name]:
            raw_data[alg_name][metric] = results[alg_name][metric]

    filepath = f'{output_dir}/experiment_two_20uavs_results.json'
    with open(filepath, 'w', encoding='utf-8') as f:
        json.dump({
            'raw_data': raw_data,
            'summary': summary
        }, f, indent=2, ensure_ascii=False)

    print(f"\n结果已保存到: {filepath}")

    latex = generate_latex_table(summary)
    latex_path = f'{output_dir}/experiment_two_20uavs_latex.tex'
    with open(latex_path, 'w', encoding='utf-8') as f:
        f.write(latex)
    print(f"LaTeX表格已保存到: {latex_path}")


def generate_latex_table(summary):
    latex = r"""\begin{table}[htbp]
\centering
\caption{异构火灾场景下各算法性能对比（资源受限：20架UAV）}
\label{tab:exp2_20uavs_comparison}
\begin{tabular}{|c|c|c|c|c|}
\hline
\textbf{指标} & \textbf{MFU-ACNP} & \textbf{Greedy} & \textbf{C-CNP} & \textbf{DCTA} \\ \hline
"""

    metric_names = {
        'makespan': 'Makespan (s)',
        'total_fire_loss': '火灾总损失度',
        'fire_control_rate': '火点控制成功率',
        'avg_dispatch_response_speed': '调度响应速度 (s)',
        'matching_accuracy': '任务匹配准确率'
    }

    for metric, name in metric_names.items():
        row = f"{name} & "
        for alg in ['MFU-ACNP', 'Greedy', 'C-CNP', 'DCTA']:
            mean_val = summary[alg][metric]['mean']
            if metric in ['fire_control_rate', 'matching_accuracy']:
                row += f"{mean_val:.1%} & "
            else:
                row += f"{mean_val:.1f} & "
        row = row.rstrip("& ") + r" \\ \hline" + "\n"
        latex += row

    latex += r"""\end{tabular}
\end{table}
"""
    return latex


if __name__ == '__main__':
    run_experiment()
