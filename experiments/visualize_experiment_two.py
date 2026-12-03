import sys
import os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT + '')
sys.path.insert(0, ROOT + '/.pip_packages')

import json
import os
import matplotlib.pyplot as plt
import numpy as np

plt.rcParams['font.sans-serif'] = ['SimHei', 'DejaVu Sans', 'Arial Unicode MS']
plt.rcParams['axes.unicode_minus'] = False

OUTPUT_DIR = ROOT + '/output/figures'
DATA_PATH = ROOT + '/output/results/experiment_two_results.json'

ALGORITHMS = ['MFU-ACNP', 'Greedy', 'C-CNP', 'DCTA']
COLORS = {'MFU-ACNP': '#2ecc71', 'Greedy': '#95a5a6', 'C-CNP': '#e74c3c', 'DCTA': '#3498db'}
MARKERS = {'MFU-ACNP': 'o', 'Greedy': 'd', 'C-CNP': 's', 'DCTA': '^'}


def load_results():
    with open(DATA_PATH, 'r', encoding='utf-8') as f:
        return json.load(f)


def plot_makespan_comparison(data):
    summary = data['summary']
    raw = data['raw_data']

    fig, axes = plt.subplots(1, 2, figsize=(14, 6))

    alg_names = ALGORITHMS
    means = [summary[alg]['makespan']['mean'] for alg in alg_names]
    colors = [COLORS[alg] for alg in alg_names]

    bars = axes[0].bar(alg_names, means, color=colors, alpha=0.8,
                       edgecolor='black', linewidth=0.5)
    axes[0].set_ylabel('Makespan (s)', fontsize=12)
    axes[0].set_title('Task Completion Time Comparison', fontsize=14)
    axes[0].grid(True, alpha=0.3, axis='y')

    for bar, val in zip(bars, means):
        axes[0].annotate(f'{val:.1f}',
                        (bar.get_x() + bar.get_width()/2, bar.get_height()),
                        textcoords="offset points", xytext=(0, 8), ha='center', fontsize=10)

    run_indices = list(range(1, len(raw['MFU-ACNP']['makespan']) + 1))
    for alg in alg_names:
        axes[1].plot(run_indices, raw[alg]['makespan'],
                    label=alg, color=COLORS[alg], marker=MARKERS[alg],
                    linewidth=1.5, markersize=4, alpha=0.8)
    axes[1].set_xlabel('Run Index', fontsize=12)
    axes[1].set_ylabel('Makespan (s)', fontsize=12)
    axes[1].set_title('Makespan Across Runs', fontsize=14)
    axes[1].legend(fontsize=10)
    axes[1].grid(True, alpha=0.3)

    plt.tight_layout()
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    plt.savefig(f'{OUTPUT_DIR}/exp2_makespan.png', dpi=150)
    plt.close()
    print(f"图表已保存: {OUTPUT_DIR}/exp2_makespan.png")


def plot_fire_loss_comparison(data):
    summary = data['summary']
    raw = data['raw_data']

    fig, axes = plt.subplots(1, 2, figsize=(14, 6))

    alg_names = ALGORITHMS
    means = [summary[alg]['total_fire_loss']['mean'] for alg in alg_names]
    colors = [COLORS[alg] for alg in alg_names]

    bars = axes[0].bar(alg_names, means, color=colors, alpha=0.8,
                       edgecolor='black', linewidth=0.5)
    axes[0].set_ylabel('Total Fire Loss', fontsize=12)
    axes[0].set_title('Fire Loss Comparison', fontsize=14)
    axes[0].grid(True, alpha=0.3, axis='y')

    for bar, val in zip(bars, means):
        axes[0].annotate(f'{val:.0f}',
                        (bar.get_x() + bar.get_width()/2, bar.get_height()),
                        textcoords="offset points", xytext=(0, 8), ha='center', fontsize=10)

    all_losses = []
    labels = []
    for alg in alg_names:
        all_losses.append(raw[alg]['total_fire_loss'])
        labels.append(alg)

    bp = axes[1].boxplot(all_losses, tick_labels=labels, patch_artist=True)
    for patch, alg in zip(bp['boxes'], alg_names):
        patch.set_facecolor(COLORS[alg])
        patch.set_alpha(0.6)
    axes[1].set_ylabel('Total Fire Loss', fontsize=12)
    axes[1].set_title('Fire Loss Distribution', fontsize=14)
    axes[1].grid(True, alpha=0.3, axis='y')

    plt.tight_layout()
    plt.savefig(f'{OUTPUT_DIR}/exp2_fire_loss.png', dpi=150)
    plt.close()
    print(f"图表已保存: {OUTPUT_DIR}/exp2_fire_loss.png")


def plot_fire_control_rate(data):
    summary = data['summary']
    raw = data['raw_data']

    fig, axes = plt.subplots(1, 2, figsize=(14, 6))

    alg_names = ALGORITHMS
    means = [summary[alg]['fire_control_rate']['mean'] * 100 for alg in alg_names]
    colors = [COLORS[alg] for alg in alg_names]

    bars = axes[0].bar(alg_names, means, color=colors, alpha=0.8,
                       edgecolor='black', linewidth=0.5)
    axes[0].set_ylabel('Fire Control Rate (%)', fontsize=12)
    axes[0].set_title('Fire Control Success Rate', fontsize=14)
    axes[0].set_ylim(0, 110)
    axes[0].grid(True, alpha=0.3, axis='y')

    for bar, val in zip(bars, means):
        axes[0].annotate(f'{val:.1f}%',
                        (bar.get_x() + bar.get_width()/2, bar.get_height()),
                        textcoords="offset points", xytext=(0, 8), ha='center', fontsize=10)

    all_rates = []
    labels = []
    for alg in alg_names:
        all_rates.append([v * 100 for v in raw[alg]['fire_control_rate']])
        labels.append(alg)

    bp = axes[1].boxplot(all_rates, tick_labels=labels, patch_artist=True)
    for patch, alg in zip(bp['boxes'], alg_names):
        patch.set_facecolor(COLORS[alg])
        patch.set_alpha(0.6)
    axes[1].set_ylabel('Fire Control Rate (%)', fontsize=12)
    axes[1].set_title('Fire Control Rate Distribution', fontsize=14)
    axes[1].grid(True, alpha=0.3, axis='y')

    plt.tight_layout()
    plt.savefig(f'{OUTPUT_DIR}/exp2_fire_control_rate.png', dpi=150)
    plt.close()
    print(f"图表已保存: {OUTPUT_DIR}/exp2_fire_control_rate.png")


def plot_dispatch_response_speed(data):
    summary = data['summary']
    raw = data['raw_data']

    fig, axes = plt.subplots(1, 2, figsize=(14, 6))

    alg_names = ALGORITHMS
    means = [summary[alg]['avg_dispatch_response_speed']['mean'] for alg in alg_names]
    colors = [COLORS[alg] for alg in alg_names]

    bars = axes[0].bar(alg_names, means, color=colors, alpha=0.8,
                       edgecolor='black', linewidth=0.5)
    axes[0].set_ylabel('Dispatch Response Speed (s)', fontsize=12)
    axes[0].set_title('Dispatch Response Speed Comparison', fontsize=14)
    axes[0].grid(True, alpha=0.3, axis='y')

    for bar, val in zip(bars, means):
        axes[0].annotate(f'{val:.1f}',
                        (bar.get_x() + bar.get_width()/2, bar.get_height()),
                        textcoords="offset points", xytext=(0, 8), ha='center', fontsize=10)

    all_times = []
    labels = []
    for alg in alg_names:
        all_times.append(raw[alg]['avg_dispatch_response_speed'])
        labels.append(alg)

    bp = axes[1].boxplot(all_times, tick_labels=labels, patch_artist=True)
    for patch, alg in zip(bp['boxes'], alg_names):
        patch.set_facecolor(COLORS[alg])
        patch.set_alpha(0.6)
    axes[1].set_ylabel('Dispatch Response Speed (s)', fontsize=12)
    axes[1].set_title('Dispatch Response Speed Distribution', fontsize=14)
    axes[1].grid(True, alpha=0.3, axis='y')

    plt.tight_layout()
    plt.savefig(f'{OUTPUT_DIR}/exp2_dispatch_response_speed.png', dpi=150)
    plt.close()
    print(f"图表已保存: {OUTPUT_DIR}/exp2_dispatch_response_speed.png")


def plot_matching_accuracy(data):
    summary = data['summary']
    raw = data['raw_data']

    fig, axes = plt.subplots(1, 2, figsize=(14, 6))

    alg_names = ALGORITHMS
    means = [summary[alg]['matching_accuracy']['mean'] * 100 for alg in alg_names]
    colors = [COLORS[alg] for alg in alg_names]

    bars = axes[0].bar(alg_names, means, color=colors, alpha=0.8,
                       edgecolor='black', linewidth=0.5)
    axes[0].set_ylabel('Matching Accuracy (%)', fontsize=12)
    axes[0].set_title('Task Matching Accuracy', fontsize=14)
    axes[0].set_ylim(0, 110)
    axes[0].grid(True, alpha=0.3, axis='y')

    for bar, val in zip(bars, means):
        axes[0].annotate(f'{val:.1f}%',
                        (bar.get_x() + bar.get_width()/2, bar.get_height()),
                        textcoords="offset points", xytext=(0, 8), ha='center', fontsize=10)

    all_acc = []
    labels = []
    for alg in alg_names:
        all_acc.append([v * 100 for v in raw[alg]['matching_accuracy']])
        labels.append(alg)

    bp = axes[1].boxplot(all_acc, tick_labels=labels, patch_artist=True)
    for patch, alg in zip(bp['boxes'], alg_names):
        patch.set_facecolor(COLORS[alg])
        patch.set_alpha(0.6)
    axes[1].set_ylabel('Matching Accuracy (%)', fontsize=12)
    axes[1].set_title('Matching Accuracy Distribution', fontsize=14)
    axes[1].grid(True, alpha=0.3, axis='y')

    plt.tight_layout()
    plt.savefig(f'{OUTPUT_DIR}/exp2_matching_accuracy.png', dpi=150)
    plt.close()
    print(f"图表已保存: {OUTPUT_DIR}/exp2_matching_accuracy.png")


def plot_radar_chart(data):
    summary = data['summary']

    alg_names = ALGORITHMS

    makespan_vals = [summary[alg]['makespan']['mean'] for alg in alg_names]
    loss_vals = [summary[alg]['total_fire_loss']['mean'] for alg in alg_names]
    control_vals = [summary[alg]['fire_control_rate']['mean'] for alg in alg_names]
    response_vals = [summary[alg]['avg_dispatch_response_speed']['mean'] for alg in alg_names]
    match_vals = [summary[alg]['matching_accuracy']['mean'] for alg in alg_names]

    max_makespan = max(makespan_vals) if max(makespan_vals) > 0 else 1
    max_loss = max(loss_vals) if max(loss_vals) > 0 else 1
    max_response = max(response_vals) if max(response_vals) > 0 else 1

    categories = ['Makespan', 'Fire Loss', 'Control Rate', 'Dispatch Speed', 'Match Accuracy']
    N = len(categories)
    angles = np.linspace(0, 2 * np.pi, N, endpoint=False).tolist()
    angles += angles[:1]

    fig, ax = plt.subplots(figsize=(8, 8), subplot_kw=dict(polar=True))

    for alg in alg_names:
        values = [
            1 - summary[alg]['makespan']['mean'] / max_makespan,
            1 - summary[alg]['total_fire_loss']['mean'] / max_loss,
            summary[alg]['fire_control_rate']['mean'],
            1 - summary[alg]['avg_dispatch_response_speed']['mean'] / max_response,
            summary[alg]['matching_accuracy']['mean']
        ]
        values += values[:1]
        ax.plot(angles, values, 'o-', label=alg, color=COLORS[alg], linewidth=2, markersize=6)
        ax.fill(angles, values, alpha=0.1, color=COLORS[alg])

    ax.set_xticks(angles[:-1])
    ax.set_xticklabels(categories, fontsize=11)
    ax.set_ylim(0, 1)
    ax.legend(loc='upper right', bbox_to_anchor=(1.3, 1.1), fontsize=10)
    ax.set_title('Algorithm Performance Radar Chart', fontsize=14, pad=20)

    plt.tight_layout()
    plt.savefig(f'{OUTPUT_DIR}/exp2_radar_chart.png', dpi=150)
    plt.close()
    print(f"图表已保存: {OUTPUT_DIR}/exp2_radar_chart.png")


def plot_comprehensive_comparison(data):
    summary = data['summary']
    alg_names = ALGORITHMS

    metrics = ['makespan', 'total_fire_loss', 'fire_control_rate', 'avg_dispatch_response_speed', 'matching_accuracy']
    metric_labels = ['Makespan (s)', 'Fire Loss', 'Control Rate (%)', 'Dispatch Response Speed (s)', 'Match Accuracy (%)']

    fig, axes = plt.subplots(2, 3, figsize=(18, 12))
    axes = axes.flatten()

    for idx, (metric, label) in enumerate(zip(metrics, metric_labels)):
        ax = axes[idx]
        means = []
        for alg in alg_names:
            val = summary[alg][metric]['mean']
            if metric in ['fire_control_rate', 'matching_accuracy']:
                val *= 100
            means.append(val)

        colors = [COLORS[alg] for alg in alg_names]
        bars = ax.bar(alg_names, means, color=colors, alpha=0.8,
                      edgecolor='black', linewidth=0.5)
        ax.set_ylabel(label, fontsize=11)
        ax.set_title(label, fontsize=13)
        ax.grid(True, alpha=0.3, axis='y')

        for bar, val in zip(bars, means):
            ax.annotate(f'{val:.1f}',
                       (bar.get_x() + bar.get_width()/2, bar.get_height()),
                       textcoords="offset points", xytext=(0, 5), ha='center', fontsize=9)

    axes[5].axis('off')

    plt.suptitle('Experiment 2: Heterogeneous Fire Scenario - Comprehensive Comparison', fontsize=16, y=1.02)
    plt.tight_layout()
    plt.savefig(f'{OUTPUT_DIR}/exp2_comprehensive.png', dpi=150, bbox_inches='tight')
    plt.close()
    print(f"图表已保存: {OUTPUT_DIR}/exp2_comprehensive.png")


if __name__ == '__main__':
    data = load_results()

    print("=" * 60)
    print("生成实验二图表...")
    print("=" * 60)

    plot_makespan_comparison(data)
    plot_fire_loss_comparison(data)
    plot_fire_control_rate(data)
    plot_dispatch_response_speed(data)
    plot_matching_accuracy(data)
    plot_radar_chart(data)
    plot_comprehensive_comparison(data)

    print("\n" + "=" * 60)
    print("所有实验二图表生成完成!")
    print("=" * 60)
