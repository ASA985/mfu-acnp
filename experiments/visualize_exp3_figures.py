import os
import sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT + '')

import json, os, math
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import matplotlib.font_manager as fm

plt.rcParams.update({
    'font.family': 'serif',
    'font.serif': ['Times New Roman', 'DejaVu Serif', 'Liberation Serif'],
    'font.size': 12,
    'axes.titlesize': 13,
    'axes.labelsize': 11,
    'legend.fontsize': 10,
    'xtick.labelsize': 10,
    'ytick.labelsize': 10,
    'figure.dpi': 150,
    'savefig.dpi': 300,
    'savefig.bbox': 'tight',
    'savefig.pad_inches': 0.12,
    'axes.linewidth': 1.0,
    'axes.spines.top': False,
    'axes.spines.right': False,
    'grid.alpha': 0.25,
    'grid.linewidth': 0.5,
})

DATA_PATH = ROOT + '/output/results/exp3_internal_comparison.json'
OUT_DIR   = ROOT + '/output/figures/exp3'

VERSION_LABELS = {
    'MFU-ACNP-Full':    'MFU-ACNP (Full)',
    'MFU-ACNP-NoEvent': 'MFU-ACNP (no Event)',
}
VERSION_COLORS = {
    'MFU-ACNP-Full':    '#2E86AB',
    'MFU-ACNP-NoEvent': '#A23B72',
}
SCENARIO_KEYS  = ['A_uav_failure', 'B_fire_escalation', 'C_composite']
SCENARIO_LABELS = {
    'A_uav_failure':     '(a) UAV Failure',
    'B_fire_escalation': '(b) Fire Escalation',
    'C_composite':       '(c) Composite',
}


def load():
    with open(DATA_PATH, 'r') as f:
        return json.load(f)


def stats(vals):
    v = [x for x in vals if x is not None]
    n = len(v)
    if n == 0:
        return dict(mean=0, std=0, n=0)
    m = sum(v) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in v) / (n - 1)) if n > 1 else 0
    return dict(mean=m, std=sd, n=n)


def draw_single_bar(ax, full_mean, noev_mean, metric_label, val_fmt='.1f', is_pct=False):
    """Draw a single paired-bar subplot with two bars (Full vs no Event). No error bars."""
    x = np.array([0])
    width = 0.32
    c_full = VERSION_COLORS['MFU-ACNP-Full']
    c_noev = VERSION_COLORS['MFU-ACNP-NoEvent']

    bar_f = ax.bar(x - width / 2, [full_mean], width,
                   color=c_full, edgecolor='white', linewidth=0.5)
    bar_n = ax.bar(x + width / 2, [noev_mean], width,
                   color=c_noev, edgecolor='white', linewidth=0.5)

    y_max = max(full_mean, noev_mean) * 1.15
    if y_max == 0:
        y_max = 1
    ax.set_ylim(0, y_max)

    for bar, m in [(bar_f, full_mean), (bar_n, noev_mean)]:
        if is_pct:
            txt = '{:.1f}%'.format(m * 100)
        elif abs(m) >= 1e6:
            txt = '{:.2f}M'.format(m / 1e6)
        elif abs(m) >= 1e3:
            txt = '{:.1f}k'.format(m / 1e3)
        else:
            txt = '{:{fmt}}'.format(m, fmt=val_fmt)
        ax.text(bar[0].get_x() + bar[0].get_width() / 2, bar[0].get_height(),
                txt, ha='center', va='bottom', fontsize=9, fontweight='bold',
                color=bar[0].get_facecolor())

    ax.set_xticks([])
    ax.set_title(metric_label, fontweight='bold', pad=6)
    ax.grid(axis='y', alpha=0.25, linewidth=0.5)
    ax.tick_params(axis='y', labelsize=9)


def add_shared_legend(fig, axes):
    """Add a single legend below all subplots, outside the plot area."""
    handles = [
        plt.Rectangle((0, 0), 1, 1, fc=VERSION_COLORS['MFU-ACNP-Full'],
                       edgecolor='white', linewidth=0.5),
        plt.Rectangle((0, 0), 1, 1, fc=VERSION_COLORS['MFU-ACNP-NoEvent'],
                       edgecolor='white', linewidth=0.5),
    ]
    labels = [VERSION_LABELS['MFU-ACNP-Full'], VERSION_LABELS['MFU-ACNP-NoEvent']]
    fig.legend(handles, labels, loc='lower center', ncol=2,
               frameon=True, fancybox=False, edgecolor='gray',
               fontsize=10, bbox_to_anchor=(0.5, 0.0))


def fig1_system_performance(data):
    """Fig 1: System performance — makespan, total_fire_loss, matching_accuracy.
    Layout: 2 rows x 2 cols; matching accuracy at bottom-left."""
    fig, axes = plt.subplots(2, 2, figsize=(8, 6))
    ((ax0, ax1), (ax2, ax3)) = axes

    sc_labels = [SCENARIO_LABELS[s] for s in SCENARIO_KEYS]
    c_full = VERSION_COLORS['MFU-ACNP-Full']
    c_noev = VERSION_COLORS['MFU-ACNP-NoEvent']

    # (a) Makespan — 3 bars per version
    ax = ax0
    x = np.arange(3)
    width = 0.32
    ms_f, ms_n = [], []
    for skey in SCENARIO_KEYS:
        ms_f.append(stats(data[skey]['MFU-ACNP-Full']['makespan'])['mean'])
        ms_n.append(stats(data[skey]['MFU-ACNP-NoEvent']['makespan'])['mean'])
    ax.bar(x - width / 2, ms_f, width, color=c_full, edgecolor='white', linewidth=0.5)
    ax.bar(x + width / 2, ms_n, width, color=c_noev, edgecolor='white', linewidth=0.5)
    for i in range(3):
        ax.text(i - width / 2, ms_f[i], '{:.0f}'.format(ms_f[i]), ha='center', va='bottom',
                fontsize=9, fontweight='bold', color=c_full)
        ax.text(i + width / 2, ms_n[i], '{:.0f}'.format(ms_n[i]), ha='center', va='bottom',
                fontsize=9, fontweight='bold', color=c_noev)
    ax.set_xticks(x)
    ax.set_xticklabels(sc_labels, fontsize=9)
    ax.set_title('Makespan (s)', fontweight='bold', pad=6)
    ax.grid(axis='y', alpha=0.25, linewidth=0.5)
    ax.tick_params(axis='y', labelsize=9)

    # (b) Total Fire Loss — 3 bars per version
    ax = ax1
    lf, ln = [], []
    for skey in SCENARIO_KEYS:
        lf.append(stats(data[skey]['MFU-ACNP-Full']['total_fire_loss'])['mean'])
        ln.append(stats(data[skey]['MFU-ACNP-NoEvent']['total_fire_loss'])['mean'])
    ax.bar(x - width / 2, lf, width, color=c_full, edgecolor='white', linewidth=0.5)
    ax.bar(x + width / 2, ln, width, color=c_noev, edgecolor='white', linewidth=0.5)
    for i in range(3):
        ax.text(i - width / 2, lf[i], '{:.2f}M'.format(lf[i] / 1e6), ha='center', va='bottom',
                fontsize=8, fontweight='bold', color=c_full)
        ax.text(i + width / 2, ln[i], '{:.2f}M'.format(ln[i] / 1e6), ha='center', va='bottom',
                fontsize=8, fontweight='bold', color=c_noev)
    ax.set_xticks(x)
    ax.set_xticklabels(sc_labels, fontsize=9)
    ax.set_title('Total Fire Loss', fontweight='bold', pad=6)
    ax.grid(axis='y', alpha=0.25, linewidth=0.5)
    ax.tick_params(axis='y', labelsize=9)

    # (c) Matching Accuracy — 3 bars per version
    ax = ax2
    af, an = [], []
    for skey in SCENARIO_KEYS:
        af.append(stats(data[skey]['MFU-ACNP-Full']['matching_accuracy'])['mean'])
        an.append(stats(data[skey]['MFU-ACNP-NoEvent']['matching_accuracy'])['mean'])
    ax.bar(x - width / 2, af, width, color=c_full, edgecolor='white', linewidth=0.5)
    ax.bar(x + width / 2, an, width, color=c_noev, edgecolor='white', linewidth=0.5)
    for i in range(3):
        ax.text(i - width / 2, af[i], '{:.1f}%'.format(af[i] * 100), ha='center', va='bottom',
                fontsize=9, fontweight='bold', color=c_full)
        ax.text(i + width / 2, an[i], '{:.1f}%'.format(an[i] * 100), ha='center', va='bottom',
                fontsize=9, fontweight='bold', color=c_noev)
    ax.set_xticks(x)
    ax.set_xticklabels(sc_labels, fontsize=9)
    ax.set_title('Matching Accuracy', fontweight='bold', pad=6)
    ax.grid(axis='y', alpha=0.25, linewidth=0.5)
    ax.tick_params(axis='y', labelsize=9)

    ax3.axis('off')

    add_shared_legend(fig, axes)
    fig.suptitle('System-Level Task Performance', fontweight='bold', fontsize=14, y=1.01)
    plt.tight_layout(rect=[0, 0.08, 1, 0.95])
    for ext in ['.pdf', '.png']:
        plt.savefig(os.path.join(OUT_DIR, 'fig1_system_performance' + ext))
    plt.close()
    print('  Fig 1: System-Level Task Performance')


def fig2_scene_a(data):
    """Fig 2: Scene A — task_recovery_time, fire_control_gap_duration, makespan, matching_accuracy.
    Layout: 2 rows x 2 cols."""
    skey = 'A_uav_failure'
    sd = data[skey]

    metrics = [
        ('Task Recovery Time (s)', 'task_recovery_time', '.1f', False),
        ('Coverage Gap Duration (s)', 'fire_control_gap_duration', '.1f', False),
        ('Makespan (s)', 'makespan', '.0f', False),
        ('Matching Accuracy', 'matching_accuracy', '.3f', True),
    ]

    fig, axes = plt.subplots(2, 2, figsize=(8, 6))

    for idx, (mlabel, mkey, vfmt, is_pct) in enumerate(metrics):
        ax = axes[idx // 2][idx % 2]
        vf = [v for v in sd['MFU-ACNP-Full'][mkey] if v is not None]
        vn = [v for v in sd['MFU-ACNP-NoEvent'][mkey] if v is not None]
        sf, sn = stats(vf), stats(vn)
        draw_single_bar(ax, sf['mean'], sn['mean'], mlabel, vfmt, is_pct)

    add_shared_legend(fig, axes)
    fig.suptitle('Scenario A: UAV Failure', fontweight='bold', fontsize=14, y=1.01)
    plt.tight_layout(rect=[0, 0.08, 1, 0.95])
    for ext in ['.pdf', '.png']:
        plt.savefig(os.path.join(OUT_DIR, 'fig2_scene_a' + ext))
    plt.close()
    print('  Fig 2: Scenario A — UAV Failure')


def fig3_scene_b(data):
    """Fig 3: Scene B — escalated_fire_extinguish_time, escalated_fire_cumulative_loss,
    makespan, matching_accuracy. Layout: 2 rows x 2 cols."""
    skey = 'B_fire_escalation'
    sd = data[skey]

    metrics = [
        ('Escalated Fire Extinguish Time (s)', 'escalated_fire_extinguish_time', '.0f', False),
        ('Escalated Fire Cumulative Loss', 'escalated_fire_cumulative_loss', '.0f', False),
        ('Makespan (s)', 'makespan', '.0f', False),
        ('Matching Accuracy', 'matching_accuracy', '.3f', True),
    ]

    fig, axes = plt.subplots(2, 2, figsize=(8, 6))

    for idx, (mlabel, mkey, vfmt, is_pct) in enumerate(metrics):
        ax = axes[idx // 2][idx % 2]
        vf = [v for v in sd['MFU-ACNP-Full'][mkey] if v is not None]
        vn = [v for v in sd['MFU-ACNP-NoEvent'][mkey] if v is not None]
        sf, sn = stats(vf), stats(vn)
        draw_single_bar(ax, sf['mean'], sn['mean'], mlabel, vfmt, is_pct)

    add_shared_legend(fig, axes)
    fig.suptitle('Scenario B: Fire Escalation', fontweight='bold', fontsize=14, y=1.01)
    plt.tight_layout(rect=[0, 0.08, 1, 0.95])
    for ext in ['.pdf', '.png']:
        plt.savefig(os.path.join(OUT_DIR, 'fig3_scene_b' + ext))
    plt.close()
    print('  Fig 3: Scenario B — Fire Escalation')


def fig4_scene_c(data):
    """Fig 4: Scene C — 6 metrics. Layout: 3 rows x 2 cols."""
    skey = 'C_composite'
    sd = data[skey]

    metrics = [
        ('Task Recovery Time (s)', 'task_recovery_time', '.1f', False),
        ('Coverage Gap Duration (s)', 'fire_control_gap_duration', '.1f', False),
        ('Escalated Fire Extinguish Time (s)', 'escalated_fire_extinguish_time', '.0f', False),
        ('Escalated Fire Cumulative Loss', 'escalated_fire_cumulative_loss', '.0f', False),
        ('Makespan (s)', 'makespan', '.0f', False),
        ('Matching Accuracy', 'matching_accuracy', '.3f', True),
    ]

    fig, axes = plt.subplots(3, 2, figsize=(8, 8))

    for idx, (mlabel, mkey, vfmt, is_pct) in enumerate(metrics):
        ax = axes[idx // 2][idx % 2]
        vf = [v for v in sd['MFU-ACNP-Full'][mkey] if v is not None]
        vn = [v for v in sd['MFU-ACNP-NoEvent'][mkey] if v is not None]
        sf, sn = stats(vf), stats(vn)
        draw_single_bar(ax, sf['mean'], sn['mean'], mlabel, vfmt, is_pct)

    add_shared_legend(fig, axes)
    fig.suptitle('Scenario C: Composite Events', fontweight='bold', fontsize=14, y=1.01)
    plt.tight_layout(rect=[0, 0.06, 1, 0.95])
    for ext in ['.pdf', '.png']:
        plt.savefig(os.path.join(OUT_DIR, 'fig4_scene_c' + ext))
    plt.close()
    print('  Fig 4: Scenario C — Composite Events')


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    print('Generating revised publication-quality figures...\n')
    data = load()

    fig1_system_performance(data)
    fig2_scene_a(data)
    fig3_scene_b(data)
    fig4_scene_c(data)

    print('\nOutput directory: {}'.format(OUT_DIR))
    print('Done.')


if __name__ == '__main__':
    main()