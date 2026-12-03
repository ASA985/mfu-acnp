"""生成 IEEE Access 大修所需的论文图表。

读取 output/revision/*.json，输出 PNG + PDF 到
output/revision/figures/，并复制到
lunwen/IEEE_Access/manuscript/figures_revision/。

运行：
    python experiments/visualize_revision.py
"""

import json
import os
import shutil

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RESULT_DIR = os.path.join(ROOT, 'output', 'revision')
FIG_DIR = os.path.join(RESULT_DIR, 'figures')
MANU_DIR = os.path.join(ROOT, 'lunwen', 'IEEE_Access', 'manuscript', 'figures_revision')

ALGS = ['MFU-soft', 'GreedyRC', 'MFU-strict', 'C-CNP-zero', 'Zhang', 'CBBA']
COLORS = {
    'MFU-soft': '#1f4e79',
    'MFU-strict': '#8faadc',
    'GreedyRC': '#00b0f0',
    'C-CNP-zero': '#c00000',
    'Zhang': '#ed7d31',
    'CBBA': '#70ad47',
    'Greedy': '#7f7f7f',
    'DCTA': '#7030a0',
    'Optimal': '#000000',
}
SCENARIOS = ['stock', 'dispersed', 'scarce_heavy']
SCENARIO_LABELS = {'stock': 'Stock', 'dispersed': 'Dispersed', 'scarce_heavy': 'Scarce heavy'}


def load(name):
    path = os.path.join(RESULT_DIR, name)
    if not os.path.exists(path):
        return None
    with open(path, encoding='utf-8') as f:
        return json.load(f)


def save(fig, name):
    os.makedirs(FIG_DIR, exist_ok=True)
    os.makedirs(MANU_DIR, exist_ok=True)
    for ext in ('png', 'pdf'):
        out = os.path.join(FIG_DIR, f'{name}.{ext}')
        fig.savefig(out, bbox_inches='tight', dpi=300)
        shutil.copyfile(out, os.path.join(MANU_DIR, f'{name}.{ext}'))
    plt.close(fig)
    print('saved', name)


def fig_utility_activation(data):
    if not data:
        return
    fig, axes = plt.subplots(1, 2, figsize=(10, 3.6), sharey=True)
    variants = [('capability', 'Capability-heavy'), ('distance', 'Distance-heavy')]
    x = np.arange(len(SCENARIOS))
    width = 0.36
    for ax, (variant, title) in zip(axes, variants):
        strict = [data[s]['type_strict'][variant]['assignment_change_rate'] * 100
                  for s in SCENARIOS]
        mixed = [data[s]['mixed'][variant]['assignment_change_rate'] * 100
                 for s in SCENARIOS]
        ax.bar(x - width / 2, strict, width, label='Type-strict', color='#8faadc')
        ax.bar(x + width / 2, mixed, width, label='Mixed candidates', color='#1f4e79')
        ax.set_xticks(x)
        ax.set_xticklabels([SCENARIO_LABELS[s] for s in SCENARIOS])
        ax.set_title(title)
        ax.set_ylabel('Assignment change rate (%)')
        ax.grid(axis='y', alpha=0.3)
        ax.set_ylim(0, 105)
        for i, v in enumerate(mixed):
            ax.text(i + width / 2, v + 2, f'{v:.0f}%', ha='center', fontsize=8)
    axes[0].legend(frameon=False, loc='upper left')
    fig.tight_layout()
    save(fig, 'fig_revision_utility_activation')


def fig_main_comparison(data):
    if not data:
        return
    metrics = [('fire_loss', 'Fire loss'), ('makespan', 'Makespan (s)')]
    fig, axes = plt.subplots(1, 2, figsize=(12, 3.8))
    x = np.arange(len(SCENARIOS))
    width = 0.15
    algs = [a for a in ALGS if a in data[SCENARIOS[0]]['summary']]
    for ax, (metric, label) in zip(axes, metrics):
        for i, alg in enumerate(algs):
            vals = [data[s]['summary'][alg][metric] for s in SCENARIOS]
            ax.bar(x + (i - (len(algs) - 1) / 2) * width, vals, width,
                   label=alg, color=COLORS.get(alg))
        ax.set_xticks(x)
        ax.set_xticklabels([SCENARIO_LABELS[s] for s in SCENARIOS])
        ax.set_ylabel(label)
        ax.grid(axis='y', alpha=0.3)
    axes[0].set_title('Fire loss (lower is better)')
    axes[1].set_title('Makespan (lower is better)')
    axes[1].legend(frameon=False, fontsize=8, ncol=2)
    fig.tight_layout()
    save(fig, 'fig_revision_main_comparison')


def fig_comm_scaling(data):
    if not data:
        return
    ns = [30, 100, 200]
    fig, ax = plt.subplots(figsize=(6.2, 4.0))
    styles = {
        'MFU-K10': ('#1f4e79', 'o', '-'),
        'MFU-K20': ('#2e75b6', 's', '-'),
        'MFU-K50': ('#9dc3e6', '^', '-'),
        'C-CNP': ('#c00000', 'D', '--'),
        'C-CNP-zero': ('#ff7f7f', 'x', ':'),
    }
    for alg, (color, marker, ls) in styles.items():
        vals = [data[str(n)][alg]['communication'] for n in ns]
        ax.plot(ns, vals, marker=marker, color=color, linestyle=ls, label=alg)
    # event-driven mode (only computed for N=100/200)
    event_ns = [100, 200]
    for alg, color, marker in [('MFU-K10', '#1f4e79', 'o'), ('MFU-K20', '#2e75b6', 's')]:
        vals = [data['event_driven_mode'][str(n)][alg]['communication'] for n in event_ns]
        ax.plot(event_ns, vals, marker=marker, color=color, linestyle='--',
                markerfacecolor='white', label=alg + ' (event)')
    ax.set_xlabel('Number of UAVs N')
    ax.set_ylabel('Cumulative communication messages')
    ax.set_xticks(ns)
    ax.grid(alpha=0.3)
    ax.legend(frameon=False, fontsize=8)
    ax.set_title('Communication scaling (solid: quality; dashed: event-driven)')
    fig.tight_layout()
    save(fig, 'fig_revision_comm_scaling')


def fig_channel_robustness(data):
    if not data:
        return
    conditions = [('ideal', 0.0), ('loss5', 5.0), ('loss10', 10.0), ('loss20', 20.0)]
    fig, axes = plt.subplots(1, 2, figsize=(11, 3.8))
    for alg in ['MFU-soft', 'GreedyRC', 'C-CNP-zero', 'Zhang', 'CBBA']:
        losses = [data['stock'][c]['summary'][alg]['fire_loss'] if 'summary' in data['stock'][c]
                  else data['stock'][c][alg]['fire_loss'] for c, _ in conditions]
        success = [data['stock'][c]['summary'][alg]['success_rate'] * 100 if 'summary' in data['stock'][c]
                   else data['stock'][c][alg]['success_rate'] * 100 for c, _ in conditions]
        p = [p for _, p in conditions]
        axes[0].plot(p, losses, marker='o', label=alg, color=COLORS.get(alg))
        axes[1].plot(p, success, marker='o', label=alg, color=COLORS.get(alg))
    axes[0].set_ylabel('Fire loss')
    axes[1].set_ylabel('Success rate (%)')
    for ax in axes:
        ax.set_xlabel('Packet loss rate (%)')
        ax.grid(alpha=0.3)
    axes[1].set_ylim(0, 105)
    axes[0].set_title('(a) Stock: fire loss')
    axes[1].set_title('(b) Stock: success rate')
    axes[1].legend(frameon=False, fontsize=8)
    fig.tight_layout()
    save(fig, 'fig_revision_channel_robustness')


def fig_fire_model(data):
    if not data:
        return
    scenarios = ['legacy', 'wind', 'terrain', 'nonlinear', 'combined']
    labels = ['Legacy', 'Wind', 'Terrain', 'Nonlinear', 'Combined']
    algs = ['MFU-soft', 'C-CNP-zero', 'Zhang', 'CBBA']
    x = np.arange(len(scenarios))
    width = 0.2
    fig, ax = plt.subplots(figsize=(8, 3.8))
    for i, alg in enumerate(algs):
        vals = [data[s][alg]['fire_loss'] for s in scenarios]
        ax.bar(x + (i - 1.5) * width, vals, width, label=alg, color=COLORS.get(alg))
    ax.set_xticks(x)
    ax.set_xticklabels(labels)
    ax.set_ylabel('Fire loss')
    ax.grid(axis='y', alpha=0.3)
    ax.legend(frameon=False, fontsize=8)
    ax.set_title('Fire-model sensitivity')
    fig.tight_layout()
    save(fig, 'fig_revision_fire_model')


def fig_cascading(data):
    if not data:
        return
    counts = [3, 5, 10]
    fig, axes = plt.subplots(1, 2, figsize=(11, 3.8))
    for ax, scenario in zip(axes, ['stock', 'scarce_heavy']):
        for alg in ['MFU', 'MFU-noCooldown', 'GreedyRC', 'C-CNP-zero', 'Zhang', 'CBBA']:
            vals = [data[scenario][str(c)][alg]['success_rate'] * 100 for c in counts]
            ax.plot(counts, vals, marker='o', label=alg)
        ax.set_xticks(counts)
        ax.set_xlabel('Simultaneous failures per burst')
        ax.set_ylabel('Success rate (%)')
        ax.set_ylim(0, 105)
        ax.grid(alpha=0.3)
        ax.set_title(SCENARIO_LABELS[scenario])
    axes[1].legend(frameon=False, fontsize=8)
    fig.tight_layout()
    save(fig, 'fig_revision_cascading')


def main():
    os.makedirs(FIG_DIR, exist_ok=True)
    os.makedirs(MANU_DIR, exist_ok=True)

    utility = load('p0_utility.json')
    if utility:
        fig_utility_activation(utility.get('utility_activation'))

    baselines = load('p0_baselines.json')
    if baselines:
        fig_main_comparison(baselines)

    scaling = load('p0_scaling.json')
    if scaling:
        fig_comm_scaling(scaling)

    channel = load('p0_channel.json')
    if channel:
        fig_channel_robustness(channel)

    environment = load('p0_environment.json')
    if environment:
        fig_fire_model(environment)

    cascading = load('p1_cascading.json')
    if cascading:
        fig_cascading(cascading)

    print('Figures written to', FIG_DIR)
    print('Copied to', MANU_DIR)


if __name__ == '__main__':
    main()
