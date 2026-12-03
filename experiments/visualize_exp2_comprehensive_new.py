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

plt.rcParams.update({
    'font.family': 'sans-serif',
    'font.sans-serif': ['Arial', 'Helvetica', 'DejaVu Sans', 'Liberation Sans'],
    'font.size': 10,
    'axes.titlesize': 12,
    'axes.labelsize': 10,
    'legend.fontsize': 10,
    'xtick.labelsize': 9,
    'ytick.labelsize': 9,
    'figure.dpi': 600,
    'savefig.dpi': 600,
    'savefig.bbox': 'tight',
    'savefig.pad_inches': 0.1,
    'axes.linewidth': 1.2,
    'axes.spines.top': False,
    'axes.spines.right': False,
    'grid.alpha': 0.2,
    'grid.linewidth': 0.5,
})

OUT_DIR = ROOT + '/output/figures/exp3/exp2new'

ALGORITHMS = ['MFU-ACNP', 'DCTA', 'Greedy', 'C-CNP']
ALG_LABELS = {
    'MFU-ACNP': 'MFU-ACNP',
    'DCTA':     'DCTA',
    'Greedy':   'Greedy',
    'C-CNP':    'C-CNP',
}
COLORS = {
    'MFU-ACNP': '#2E86AB',
    'DCTA':     '#F18F01',
    'Greedy':   '#C73E1D',
    'C-CNP':    '#6A4C93',
}

SCENARIOS = [
    {
        'key': '30uav',
        'data_path': ROOT + '/output/results/experiment_two_results.json',
        'title': 'Experiment 2 — Performance Comparison (30 UAVs)',
        'prefix': 'exp2_comprehensive_30uav',
    },
    {
        'key': '20uav',
        'data_path': ROOT + '/output/results/experiment_two_20uavs_results.json',
        'title': 'Experiment 2 — Performance Comparison (20 UAVs)',
        'prefix': 'exp2_comprehensive_20uav',
    },
]


def load(path):
    with open(path, 'r') as f:
        return json.load(f)


def stats(vals):
    v = [x for x in vals if x is not None]
    n = len(v)
    if n == 0:
        return dict(mean=0, std=0, n=0)
    m = sum(v) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in v) / (n - 1)) if n > 1 else 0
    return dict(mean=m, std=sd, n=n)


def fmt_value(m, is_pct=False):
    if is_pct:
        return '{:.1f}%'.format(m * 100)
    elif abs(m) >= 1e6:
        return '{:.2f}M'.format(m / 1e6)
    elif abs(m) >= 1e3:
        return '{:.1f}k'.format(m / 1e3)
    else:
        if m >= 100:
            return '{:.0f}'.format(m)
        elif m >= 10:
            return '{:.1f}'.format(m)
        else:
            return '{:.2f}'.format(m)


def draw_metric_panel(ax, data, metric_key, metric_label):
    means = []
    for alg in ALGORITHMS:
        vals = data['raw_data'][alg][metric_key]
        s = stats(vals)
        means.append(s['mean'])

    x = np.arange(len(ALGORITHMS))
    width = 0.55

    for i, (alg, m) in enumerate(zip(ALGORITHMS, means)):
        c = COLORS[alg]
        ax.bar(i, m, width, color=c, edgecolor='white',
               linewidth=1.0, zorder=2)
        is_pct = (metric_key in ['fire_control_rate', 'matching_accuracy'])
        txt = fmt_value(m, is_pct)
        offset = max(means) * 0.02
        ax.text(i, m + offset, txt, ha='center', va='bottom', fontsize=10,
                fontweight='bold', color=c, zorder=3)

    ymax = max(means) * 1.2 if max(means) > 0 else 1
    ax.set_ylim(0, ymax)

    ax.set_xticks(x)
    ax.set_xticklabels([ALG_LABELS[a] for a in ALGORITHMS], fontsize=9)
    ax.set_title(metric_label, fontweight='bold', fontsize=12, pad=8)
    ax.grid(axis='y', alpha=0.2, linewidth=0.5, zorder=0)
    ax.tick_params(axis='y', labelsize=8)


def make_comprehensive_chart(data, suptitle, prefix):
    fig, axes = plt.subplots(3, 2, figsize=(8, 9))
    ((ax0, ax1), (ax2, ax3), (ax4, ax5)) = axes

    fig.suptitle(suptitle, fontweight='bold', fontsize=14, y=1.005)

    draw_metric_panel(ax0, data, 'makespan', 'Makespan (s)')
    draw_metric_panel(ax1, data, 'total_fire_loss', 'Total Fire Loss')

    draw_metric_panel(ax2, data, 'fire_control_rate', 'Fire Control Rate')
    draw_metric_panel(ax3, data, 'avg_dispatch_response_speed',
                      'Avg Dispatch Response Speed (s)')

    draw_metric_panel(ax4, data, 'matching_accuracy', 'Matching Accuracy')

    # Legend panel
    ax5.axis('off')
    ax5.set_xlim(0, 1)
    ax5.set_ylim(0, 1)
    ax5.text(0.5, 0.95, 'Legend', ha='center', va='top',
             fontsize=12, fontweight='bold', transform=ax5.transAxes)

    y_start = 0.78
    y_step = 0.16
    for i, alg in enumerate(ALGORITHMS):
        yi = y_start - i * y_step
        ax5.add_patch(plt.Rectangle(
            (0.18, yi - 0.04), 0.16, 0.08,
            fc=COLORS[alg], ec='white', linewidth=0.8,
            transform=ax5.transAxes))
        ax5.text(0.40, yi, ALG_LABELS[alg], ha='left', va='center',
                 fontsize=11, transform=ax5.transAxes)

    plt.tight_layout(rect=[0, 0, 1, 0.97])

    for fmt in ['pdf', 'png']:
        fpath = os.path.join(OUT_DIR, prefix + '.' + fmt)
        plt.savefig(fpath)
        print('  {} ({:.0f} KB)'.format(fpath, os.path.getsize(fpath) / 1024))

    plt.close()


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    print('Generating Experiment 2 comprehensive charts...\n')

    for sc in SCENARIOS:
        print('Scenario — {}:'.format(sc['key']))
        data = load(sc['data_path'])
        make_comprehensive_chart(data, sc['title'], sc['prefix'])
        print()

    print('Done. Ready for MDPI submission.')


if __name__ == '__main__':
    main()