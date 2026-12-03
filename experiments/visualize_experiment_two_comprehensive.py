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

ALGORITHMS = ['MFU-ACNP', 'Greedy', 'C-CNP', 'DCTA']
COLORS = {
    'MFU-ACNP': '#2ecc71',
    'Greedy': '#95a5a6',
    'C-CNP': '#e74c3c',
    'DCTA': '#3498db'
}
MARKERS = {'MFU-ACNP': 'o', 'Greedy': 'd', 'C-CNP': 's', 'DCTA': '^'}

SCENARIOS = {
    '30uavs': {
        'label': 'Normal Resource (30 UAVs)',
        'data_path': ROOT + '/output/results/experiment_two_results.json',
        'scene_tag': '30 UAVs',
        'uav_config': '14 / 10 / 6'
    },
    '20uavs': {
        'label': 'Resource-Constrained (20 UAVs)',
        'data_path': ROOT + '/output/results/experiment_two_20uavs_results.json',
        'scene_tag': '20 UAVs',
        'uav_config': '9 / 7 / 4'
    }
}

BASE_OUTPUT_DIR = ROOT + '/output/figures'

METRIC_CONFIG = {
    'makespan': {
        'label': 'Makespan',
        'unit': 's',
        'ylim_pad': 0.15,
        'format': '.1f',
        'higher_better': False
    },
    'total_fire_loss': {
        'label': 'Total Fire Loss',
        'unit': '',
        'ylim_pad': 0.10,
        'format': '.0f',
        'higher_better': False
    },
    'fire_control_rate': {
        'label': 'Fire Control Success Rate',
        'unit': '%',
        'ylim_pad': 0.10,
        'format': '.1f',
        'multiplier': 100,
        'ylim': (0, 115),
        'higher_better': True
    },
    'avg_dispatch_response_speed': {
        'label': 'Dispatch Response Speed',
        'unit': 's',
        'ylim_pad': 0.10,
        'format': '.1f',
        'higher_better': False
    },
    'matching_accuracy': {
        'label': 'Task Matching Accuracy',
        'unit': '%',
        'ylim_pad': 0.10,
        'format': '.1f',
        'multiplier': 100,
        'ylim': (0, 115),
        'higher_better': True
    }
}


def load_data(data_path):
    with open(data_path, 'r', encoding='utf-8') as f:
        return json.load(f)


def compute_stats(values):
    arr = np.array(values)
    return {
        'mean': np.mean(arr),
        'std': np.std(arr, ddof=1),
        'min': np.min(arr),
        'max': np.max(arr),
        'median': np.median(arr),
        'q1': np.percentile(arr, 25),
        'q3': np.percentile(arr, 75),
    }


def add_value_labels(ax, bars, fmt, y_offset_pct=0.02):
    y_max = 0
    for bar in bars:
        height = bar.get_height()
        y_max = max(y_max, height)
        ax.annotate(f'{height:{fmt}}',
                    xy=(bar.get_x() + bar.get_width() / 2, height),
                    xytext=(0, 5), textcoords='offset points',
                    ha='center', va='bottom', fontsize=10, fontweight='bold')
    return y_max


def add_stats_textbox(ax, stats_dict, alg_names, metric_key):
    text_lines = []
    for alg in alg_names:
        s = stats_dict[alg]
        fmt = METRIC_CONFIG[metric_key]['format']
        mult = METRIC_CONFIG[metric_key].get('multiplier', 1)
        m = s['mean'] * mult
        sd = s['std'] * mult
        mn = s['min'] * mult
        mx = s['max'] * mult
        text_lines.append(f"{alg}: {m:{fmt}} ± {sd:{fmt}}")
    text_lines.append(f"Range: [{min(s['min'] * METRIC_CONFIG[metric_key].get('multiplier', 1) for s in stats_dict.values()):{fmt}}, "
                      f"{max(s['max'] * METRIC_CONFIG[metric_key].get('multiplier', 1) for s in stats_dict.values()):{fmt}}]")
    text_str = '\n'.join(text_lines)

    props = dict(boxstyle='round,pad=0.4', facecolor='lightyellow', alpha=0.9, edgecolor='gray')
    ax.text(0.98, 0.97, text_str, transform=ax.transAxes, fontsize=8,
            verticalalignment='top', horizontalalignment='right',
            bbox=props, family='monospace')


def plot_metric_bar_box(data, scene_key, metric_key, output_dir):
    cfg = METRIC_CONFIG[metric_key]
    raw = data['raw_data']
    summary = data['summary']
    scene_label = SCENARIOS[scene_key]['label']
    scene_tag = SCENARIOS[scene_key]['scene_tag']

    fig, axes = plt.subplots(1, 2, figsize=(16, 6.5))
    fig.suptitle(f'{cfg["label"]} — {scene_label}', fontsize=15, fontweight='bold', y=1.02)

    mult = cfg.get('multiplier', 1)
    alg_names = ALGORITHMS
    means = [summary[alg][metric_key]['mean'] * mult for alg in alg_names]
    colors = [COLORS[alg] for alg in alg_names]

    bars = axes[0].bar(alg_names, means, color=colors, alpha=0.85,
                       edgecolor='black', linewidth=0.8)
    axes[0].set_ylabel(f'{cfg["label"]} ({cfg["unit"]})' if cfg['unit'] else cfg['label'], fontsize=12)
    axes[0].set_title(f'{cfg["label"]} — Mean Values', fontsize=13)
    axes[0].grid(True, alpha=0.3, axis='y')

    add_value_labels(axes[0], bars, cfg['format'])

    if 'ylim' in cfg:
        axes[0].set_ylim(cfg['ylim'])
    elif cfg.get('ylim_pad'):
        ymax = max(means) * (1 + cfg['ylim_pad'])
        ymin = min(means) * (1 - cfg['ylim_pad']) if min(means) > 0 else 0
        axes[0].set_ylim(ymin, ymax)

    stats_dict = {}
    all_data = []
    for alg in alg_names:
        values = [v * mult for v in raw[alg][metric_key]]
        all_data.append(values)
        stats_dict[alg] = compute_stats(raw[alg][metric_key])

    bp = axes[1].boxplot(all_data, tick_labels=alg_names, patch_artist=True,
                         widths=0.5, showmeans=True,
                         meanprops=dict(marker='D', markerfacecolor='darkred', markersize=7))
    for patch, alg in zip(bp['boxes'], alg_names):
        patch.set_facecolor(COLORS[alg])
        patch.set_alpha(0.7)

    for i, alg in enumerate(alg_names, start=1):
        s = stats_dict[alg]
        m = s['mean'] * mult
        axes[1].annotate(f'μ={m:{cfg["format"]}}',
                         xy=(i, m), xytext=(i + 0.3, m),
                         fontsize=9, color='darkred', fontweight='bold',
                         arrowprops=dict(arrowstyle='->', color='darkred', lw=1.0))

    axes[1].set_ylabel(f'{cfg["label"]} ({cfg["unit"]})' if cfg['unit'] else cfg['label'], fontsize=12)
    axes[1].set_title(f'{cfg["label"]} — Distribution (Box Plot)', fontsize=13)
    axes[1].grid(True, alpha=0.3, axis='y')

    add_stats_textbox(axes[0], stats_dict, alg_names, metric_key)

    plt.tight_layout()
    filepath = f'{output_dir}/metric_{metric_key}.png'
    plt.savefig(filepath, dpi=150, bbox_inches='tight')
    plt.close()
    print(f"  [OK] {filepath}")


def plot_radar(data, scene_key, output_dir):
    summary = data['summary']
    scene_label = SCENARIOS[scene_key]['label']

    alg_names = ALGORITHMS
    categories = ['Makespan', 'Fire Loss', 'Control Rate', 'Dispatch Speed', 'Match Accuracy']
    N = len(categories)
    angles = np.linspace(0, 2 * np.pi, N, endpoint=False).tolist()
    angles += angles[:1]

    vals_raw = {
        alg: [
            summary[alg]['makespan']['mean'],
            summary[alg]['total_fire_loss']['mean'],
            summary[alg]['fire_control_rate']['mean'],
            summary[alg]['avg_dispatch_response_speed']['mean'],
            summary[alg]['matching_accuracy']['mean'],
        ] for alg in alg_names
    }

    max_makespan = max(v[0] for v in vals_raw.values()) or 1
    max_loss = max(v[1] for v in vals_raw.values()) or 1
    max_response = max(v[3] for v in vals_raw.values()) or 1

    fig, ax = plt.subplots(figsize=(9, 9), subplot_kw=dict(polar=True))
    fig.suptitle(f'Algorithm Performance Radar — {scene_label}', fontsize=15, fontweight='bold', y=1.02)

    for alg in alg_names:
        values = [
            1 - vals_raw[alg][0] / max_makespan,
            1 - vals_raw[alg][1] / max_loss,
            vals_raw[alg][2],
            1 - vals_raw[alg][3] / max_response,
            vals_raw[alg][4],
        ]
        values += values[:1]
        ax.plot(angles, values, 'o-', label=alg, color=COLORS[alg], linewidth=2.5, markersize=8)
        ax.fill(angles, values, alpha=0.08, color=COLORS[alg])

    ax.set_xticks(angles[:-1])
    ax.set_xticklabels(categories, fontsize=12, fontweight='bold')
    ax.set_ylim(0, 1.05)
    ax.set_yticks([0.2, 0.4, 0.6, 0.8, 1.0])
    ax.set_yticklabels(['0.2', '0.4', '0.6', '0.8', '1.0'], fontsize=8)
    ax.legend(loc='upper right', bbox_to_anchor=(1.35, 1.12), fontsize=11,
              framealpha=0.9, edgecolor='gray')

    plt.tight_layout()
    filepath = f'{output_dir}/radar_chart.png'
    plt.savefig(filepath, dpi=150, bbox_inches='tight')
    plt.close()
    print(f"  [OK] {filepath}")


def plot_comprehensive(data, scene_key, output_dir):
    summary = data['summary']
    scene_label = SCENARIOS[scene_key]['label']

    metrics = ['makespan', 'total_fire_loss', 'fire_control_rate',
               'avg_dispatch_response_speed', 'matching_accuracy']
    metric_labels = [
        'Makespan (s)', 'Total Fire Loss',
        'Fire Control Success Rate (%)',
        'Dispatch Response Speed (s)', 'Task Matching Accuracy (%)'
    ]

    fig, axes = plt.subplots(2, 3, figsize=(20, 13))
    axes = axes.flatten()
    fig.suptitle(f'Experiment II: Comprehensive Performance Metrics — {scene_label}',
                 fontsize=17, fontweight='bold', y=1.01)

    alg_names = ALGORITHMS

    for idx, (metric, label) in enumerate(zip(metrics, metric_labels)):
        ax = axes[idx]
        cfg = METRIC_CONFIG[metric]
        mult = cfg.get('multiplier', 1)

        means = [summary[alg][metric]['mean'] * mult for alg in alg_names]
        colors = [COLORS[alg] for alg in alg_names]

        bars = ax.bar(alg_names, means, color=colors, alpha=0.85,
                      edgecolor='black', linewidth=0.8)
        ax.set_ylabel(label, fontsize=12)
        ax.set_title(label, fontsize=13)
        ax.grid(True, alpha=0.3, axis='y')

        add_value_labels(ax, bars, cfg['format'])

        if 'ylim' in cfg:
            ax.set_ylim(cfg['ylim'])

        raw = data['raw_data']
        stats_text = ''
        for alg in alg_names:
            s = compute_stats([v * mult for v in raw[alg][metric]])
            stats_text += f'{alg}: {s["mean"]:{cfg["format"]}}±{s["std"]:{cfg["format"]}}\n'
        props = dict(boxstyle='round,pad=0.3', facecolor='lightyellow', alpha=0.85, edgecolor='gray')
        ax.text(0.98, 0.96, stats_text.strip(), transform=ax.transAxes, fontsize=7.5,
                verticalalignment='top', horizontalalignment='right',
                bbox=props, family='monospace')

    axes[5].axis('off')

    plt.tight_layout()
    filepath = f'{output_dir}/comprehensive_summary.png'
    plt.savefig(filepath, dpi=150, bbox_inches='tight')
    plt.close()
    print(f"  [OK] {filepath}")


def plot_run_curves(data, scene_key, output_dir):
    raw = data['raw_data']
    scene_label = SCENARIOS[scene_key]['label']

    metrics = ['makespan', 'total_fire_loss', 'fire_control_rate',
               'avg_dispatch_response_speed', 'matching_accuracy']
    metric_info = [
        ('Makespan', 's'),
        ('Total Fire Loss', ''),
        ('Fire Control Success Rate', '%'),
        ('Dispatch Response Speed', 's'),
        ('Task Matching Accuracy', '%'),
    ]

    LINE_STYLES = {
        'MFU-ACNP': '-',
        'Greedy': '--',
        'C-CNP': ':',
        'DCTA': '-.'
    }

    MARKER_SIZES = {
        'MFU-ACNP': 7,
        'Greedy': 6,
        'C-CNP': 8,
        'DCTA': 5
    }

    MARKER_EDGES = {
        'MFU-ACNP': {'edgecolors': 'black', 'linewidths': 0.8},
        'Greedy': {'edgecolors': 'white', 'linewidths': 0.5},
        'C-CNP': {'edgecolors': 'black', 'linewidths': 1.0},
        'DCTA': {'edgecolors': 'white', 'linewidths': 0.5}
    }

    fig, axes = plt.subplots(2, 3, figsize=(20, 12))
    axes = axes.flatten()
    fig.suptitle(f'Experiment II: Per-Run Variation — {scene_label}',
                 fontsize=16, fontweight='bold', y=1.01)

    alg_names = ALGORITHMS
    run_indices = list(range(1, len(raw['MFU-ACNP']['makespan']) + 1))

    for idx, (metric, (name, unit)) in enumerate(zip(metrics, metric_info)):
        ax = axes[idx]
        mult = METRIC_CONFIG[metric].get('multiplier', 1)

        all_values = {}
        for alg in alg_names:
            all_values[alg] = [v * mult for v in raw[alg][metric]]

        value_groups = {}
        for alg in alg_names:
            avg = np.mean(all_values[alg])
            key = round(avg, 4)
            if key not in value_groups:
                value_groups[key] = []
            value_groups[key].append(alg)

        for alg in alg_names:
            values = all_values[alg]
            avg_val = np.mean(values)

            offset = 0
            group = value_groups.get(round(avg_val, 4), [])
            if len(group) > 1:
                sorted_group = sorted(group)
                pos = sorted_group.index(alg)
                if metric == 'fire_control_rate':
                    offset = (pos - len(sorted_group) / 2 + 0.5) * 1.5
                elif metric == 'makespan' and avg_val >= 499:
                    offset = (pos - len(sorted_group) / 2 + 0.5) * 3

            plot_values = [v + offset for v in values]

            ax.plot(run_indices, plot_values,
                    label=alg,
                    color=COLORS[alg],
                    marker=MARKERS[alg],
                    markersize=MARKER_SIZES[alg],
                    markeredgecolor=MARKER_EDGES[alg]['edgecolors'],
                    markeredgewidth=MARKER_EDGES[alg]['linewidths'],
                    linestyle=LINE_STYLES[alg],
                    linewidth=2.0 if LINE_STYLES[alg] == '-' else 1.8,
                    alpha=0.9)

            if offset != 0:
                ax.annotate(f'{alg}',
                            xy=(run_indices[-1], plot_values[-1]),
                            xytext=(5, 0), textcoords='offset points',
                            fontsize=7, color=COLORS[alg],
                            va='center', fontweight='bold')

        ax.set_xlabel('Simulation Run Index', fontsize=10)
        ax.set_ylabel(f'{name} ({unit})' if unit else name, fontsize=10)
        ax.set_title(f'{name}', fontsize=12)
        ax.legend(fontsize=8, loc='best', framealpha=0.9)
        ax.grid(True, alpha=0.3)

        for alg in alg_names:
            values = all_values[alg]
            avg_val = np.mean(values)
            group = value_groups.get(round(avg_val, 4), [])
            if len(group) > 1:
                sorted_group = sorted(group)
                pos = sorted_group.index(alg)
                if metric == 'fire_control_rate':
                    offset = (pos - len(sorted_group) / 2 + 0.5) * 1.5
                elif metric == 'makespan' and avg_val >= 499:
                    offset = (pos - len(sorted_group) / 2 + 0.5) * 3
                else:
                    offset = 0
            else:
                offset = 0
            ax.axhline(y=avg_val + offset, color=COLORS[alg], linestyle=':', alpha=0.5, linewidth=0.8)

        if metric == 'fire_control_rate':
            ax.text(0.02, 0.98, 'Note: MFU-ACNP & DCTA both = 100%\nLines offset for visibility',
                    transform=ax.transAxes, fontsize=7, va='top',
                    bbox=dict(boxstyle='round,pad=0.3', facecolor='lightyellow', alpha=0.8))
        elif metric == 'makespan':
            ax.text(0.02, 0.98, 'Note: Greedy & C-CNP both = 500s\nLines offset for visibility',
                    transform=ax.transAxes, fontsize=7, va='top',
                    bbox=dict(boxstyle='round,pad=0.3', facecolor='lightyellow', alpha=0.8))

    axes[5].axis('off')

    plt.tight_layout()
    filepath = f'{output_dir}/per_run_curves.png'
    plt.savefig(filepath, dpi=150, bbox_inches='tight')
    plt.close()
    print(f"  [OK] {filepath}")


def generate_stats_report(data, scene_key, output_dir):
    raw = data['raw_data']
    scene_label = SCENARIOS[scene_key]['label']
    scene_tag = SCENARIOS[scene_key]['scene_tag']

    metrics = ['makespan', 'total_fire_loss', 'fire_control_rate',
               'avg_dispatch_response_speed', 'matching_accuracy']

    lines = []
    lines.append(f"Experiment II Statistical Report — {scene_tag}")
    lines.append(f"Scene: {scene_label}")
    lines.append(f"UAV Config: Light/Medium/Heavy = {SCENARIOS[scene_key]['uav_config']}")
    lines.append(f"Simulation Runs: 25 (seeds 42–66)")
    lines.append("=" * 75)
    lines.append("")

    for metric in metrics:
        cfg = METRIC_CONFIG[metric]
        mult = cfg.get('multiplier', 1)
        lines.append(f"Metric: {cfg['label']} ({cfg['unit']})" if cfg['unit'] else f"Metric: {cfg['label']}")
        lines.append("-" * 55)
        lines.append(f"{'Algorithm':<15} {'Mean':>12} {'Std':>12} {'Min':>12} {'Max':>12} {'Median':>12}")
        lines.append("-" * 75)

        for alg in ALGORITHMS:
            s = compute_stats([v * mult for v in raw[alg][metric]])
            lines.append(f"{alg:<15} {s['mean']:12.4f} {s['std']:12.4f} "
                         f"{s['min']:12.4f} {s['max']:12.4f} {s['median']:12.4f}")

        lines.append("")

    report = '\n'.join(lines)
    filepath = f'{output_dir}/statistics_report.txt'
    with open(filepath, 'w', encoding='utf-8') as f:
        f.write(report)
    print(f"  [OK] {filepath}")

    print(f"\n{report}")


def process_scene(scene_key):
    cfg = SCENARIOS[scene_key]
    output_dir = f'{BASE_OUTPUT_DIR}/exp2_{scene_key}'
    os.makedirs(output_dir, exist_ok=True)

    print(f"\n{'=' * 70}")
    print(f"Processing: {cfg['label']}")
    print(f"Data: {cfg['data_path']}")
    print(f"Output: {output_dir}")
    print(f"{'=' * 70}")

    data = load_data(cfg['data_path'])

    for metric_key in METRIC_CONFIG:
        plot_metric_bar_box(data, scene_key, metric_key, output_dir)

    plot_radar(data, scene_key, output_dir)
    plot_comprehensive(data, scene_key, output_dir)
    plot_run_curves(data, scene_key, output_dir)
    generate_stats_report(data, scene_key, output_dir)


if __name__ == '__main__':
    print("=" * 70)
    print("Experiment II: Comprehensive Visualization Pipeline")
    print("=" * 70)
    print(f"Scenarios: Normal Resource (30 UAVs) & Resource-Constrained (20 UAVs)")
    print(f"Metrics: Makespan, Fire Loss, Control Rate, Dispatch Speed, Match Accuracy")
    print(f"Charts per scenario: 5 metric charts + radar + comprehensive + run curves")
    print(f"Reports per scenario: Statistical summary")
    print(f"Total output: {(5+1+1+1)*2} = 16 figures + 2 reports")

    for scene_key in ['30uavs', '20uavs']:
        process_scene(scene_key)

    print(f"\n{'=' * 70}")
    print("All visualizations and statistical reports generated successfully!")
    print(f"Output directories:")
    print(f"  - {BASE_OUTPUT_DIR}/exp2_30uavs/")
    print(f"  - {BASE_OUTPUT_DIR}/exp2_20uavs/")
    print(f"{'=' * 70}")
