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

FONT_PATH = None
for f in fm.fontManager.ttflist:
    if 'NotoSansCJK' in f.name or 'Noto Sans CJK' in f.name:
        FONT_PATH = f.fname
        break
if not FONT_PATH:
    for f in fm.fontManager.ttflist:
        if 'CJK' in f.name or 'cjk' in f.name.lower():
            FONT_PATH = f.fname
            break

if FONT_PATH:
    font_prop_cn = fm.FontProperties(fname=FONT_PATH)
    plt.rcParams['font.family'] = font_prop_cn.get_name()
else:
    try:
        plt.rcParams['font.family'] = 'Noto Sans CJK SC'
    except:
        pass

plt.rcParams.update({
    'font.size': 10,
    'axes.titlesize': 11,
    'axes.labelsize': 10,
    'legend.fontsize': 8,
    'xtick.labelsize': 9,
    'ytick.labelsize': 9,
    'figure.dpi': 150,
    'savefig.dpi': 300,
    'savefig.bbox': 'tight',
    'savefig.pad_inches': 0.05,
    'axes.linewidth': 0.8,
    'axes.spines.top': False,
    'axes.spines.right': False,
    'grid.alpha': 0.3,
    'grid.linewidth': 0.4,
})

DATA_PATH = ROOT + '/output/results/exp3_internal_comparison.json'
OUT_DIR   = ROOT + '/output/figures/exp3'

VERSION_KEYS  = ['MFU-ACNP-Full', 'MFU-ACNP-NoEvent']
VERSION_LABELS = {
    'MFU-ACNP-Full':    'MFU-ACNP (Full)',
    'MFU-ACNP-NoEvent': 'MFU-ACNP (w/o Event)',
}
VERSION_COLORS = {
    'MFU-ACNP-Full':    '#2196F3',
    'MFU-ACNP-NoEvent': '#FF7043',
}
SCENARIO_KEYS  = ['A_uav_failure', 'B_fire_escalation', 'C_composite']
SCENARIO_LABELS = {
    'A_uav_failure':     '(a) UAV Failure',
    'B_fire_escalation': '(b) Fire Escal.',
    'C_composite':       '(c) Composite',
}
SCENARIO_LABELS_CN = {
    'A_uav_failure':     '(a) 无人机失效',
    'B_fire_escalation': '(b) 火点升级',
    'C_composite':       '(c) 复合事件',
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


def cohens_d(a, b):
    va = [x for x in a if x is not None]
    vb = [x for x in b if x is not None]
    na, nb = len(va), len(vb)
    if na < 2 or nb < 2:
        return 0
    ma, mb = sum(va) / na, sum(vb) / nb
    sa = math.sqrt(sum((x - ma) ** 2 for x in va) / (na - 1))
    sb = math.sqrt(sum((x - mb) ** 2 for x in vb) / (nb - 1))
    sp = math.sqrt(((na - 1) * sa ** 2 + (nb - 1) * sb ** 2) / (na + nb - 2))
    return (ma - mb) / sp if sp > 0 else 0


def _significance_marker(ax, x1, x2, y_data1, y_data2, d_threshold=0.5):
    d = abs(cohens_d(y_data1, y_data2))
    if d > 1.5:
        sig = '***'
    elif d > 1.0:
        sig = '**'
    elif d > d_threshold:
        sig = '*'
    else:
        sig = 'ns'
    y_max = max(max(y_data1) if y_data1 else 0, max(y_data2) if y_data2 else 0)
    y = y_max * 1.06
    if y > 0:
        ax.plot([x1, x1, x2, x2], [y, y * 1.015, y * 1.015, y],
                color='black', linewidth=0.5, clip_on=False)
        ax.text((x1 + x2) / 2, y * 1.02, sig, ha='center', va='bottom',
                fontsize=8, fontweight='bold')
    return d, sig


def _paired_bar(ax, x_positions, means_a, errs_a, means_b, errs_b,
                label_a, label_b, color_a, color_b,
                ylabel, title, fmt='.1f', ylim_bottom=None,
                annotate=True, scenario_labels=None):
    width = 0.35
    x = np.arange(len(x_positions))

    bars_a = ax.bar(x - width / 2, means_a, width,
                    label=label_a, color=color_a,
                    edgecolor='white', linewidth=0.5,
                    yerr=errs_a, capsize=3, error_kw={'linewidth': 0.8})
    bars_b = ax.bar(x + width / 2, means_b, width,
                    label=label_b, color=color_b,
                    edgecolor='white', linewidth=0.5,
                    yerr=errs_b, capsize=3, error_kw={'linewidth': 0.8})

    if annotate:
        for bar, mean in zip(bars_a, means_a):
            ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + max(errs_a) * 0.3,
                    '{:{fmt}}'.format(mean, fmt=fmt), ha='center', va='bottom',
                    fontsize=7, fontweight='bold', color=color_a)
        for bar, mean in zip(bars_b, means_b):
            h = bar.get_height()
            offset = max(errs_b) * 0.3 if any(e > 0 for e in errs_b) else h * 0.02
            ax.text(bar.get_x() + bar.get_width() / 2, h + offset,
                    '{:{fmt}}'.format(mean, fmt=fmt), ha='center', va='bottom',
                    fontsize=7, fontweight='bold', color=color_b)

    ax.set_xticks(x)
    if scenario_labels:
        ax.set_xticklabels(scenario_labels, fontsize=8)
    ax.set_ylabel(ylabel)
    ax.set_title(title, fontweight='bold', pad=8)
    ax.grid(axis='y', alpha=0.3, linewidth=0.4)
    ax.legend(frameon=True, fancybox=False, edgecolor='gray', fontsize=7.5,
              loc='upper left' if title else 'best')
    if ylim_bottom is not None:
        ax.set_ylim(bottom=ylim_bottom)


def fig1_escalated_fire_response(data):
    fig, axes = plt.subplots(1, 2, figsize=(7.5, 3.6))

    esc_scenarios = ['B_fire_escalation', 'C_composite']
    esc_labels = ['(b) Fire Escal.', '(c) Composite']

    x = np.arange(len(esc_scenarios))
    width = 0.35
    c_full = VERSION_COLORS['MFU-ACNP-Full']
    c_noev = VERSION_COLORS['MFU-ACNP-NoEvent']

    ax = axes[0]
    means_full, errs_full = [], []
    means_noev, errs_noev = [], []
    for skey in esc_scenarios:
        vf = [v for v in data[skey]['MFU-ACNP-Full']['escalated_fire_extinguish_time'] if v is not None]
        vn = [v for v in data[skey]['MFU-ACNP-NoEvent']['escalated_fire_extinguish_time'] if v is not None]
        sf, sn = stats(vf), stats(vn)
        means_full.append(sf['mean']); errs_full.append(sf['std'])
        means_noev.append(sn['mean']); errs_noev.append(sn['std'])

    bars_f = ax.bar(x - width / 2, means_full, width, label=VERSION_LABELS['MFU-ACNP-Full'],
                    color=c_full, edgecolor='white', linewidth=0.5,
                    yerr=errs_full, capsize=3, error_kw={'linewidth': 0.8})
    bars_n = ax.bar(x + width / 2, means_noev, width, label=VERSION_LABELS['MFU-ACNP-NoEvent'],
                    color=c_noev, edgecolor='white', linewidth=0.5,
                    yerr=errs_noev, capsize=3, error_kw={'linewidth': 0.8})

    for bar, m in zip(bars_f, means_full):
        ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + max(errs_full) * 0.4,
                '{:.1f}s'.format(m), ha='center', va='bottom',
                fontsize=7, fontweight='bold', color=c_full)
    for bar, m in zip(bars_n, means_noev):
        ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + max(errs_noev) * 0.4,
                '{:.1f}s'.format(m), ha='center', va='bottom',
                fontsize=7, fontweight='bold', color=c_noev)

    for si, skey in enumerate(esc_scenarios):
        vf = [v for v in data[skey]['MFU-ACNP-Full']['escalated_fire_extinguish_time'] if v is not None]
        vn = [v for v in data[skey]['MFU-ACNP-NoEvent']['escalated_fire_extinguish_time'] if v is not None]
        d, sig = _significance_marker(ax, si - width / 2, si + width / 2, vf, vn)
        impr = (means_noev[si] - means_full[si]) / means_noev[si] * 100
        ax.text(si, max(means_full[si], means_noev[si]) * 1.14,
                r'$\downarrow${:.0f}%'.format(impr),
                ha='center', fontsize=7.5, fontweight='bold', color='#1565C0')

    ax.set_xticks(x)
    ax.set_xticklabels(esc_labels, fontsize=8.5)
    ax.set_ylabel('Extinguish Time (s)')
    ax.set_title('(a) Escalated Fire Extinguish Time', fontweight='bold', pad=8)
    ax.grid(axis='y', alpha=0.3, linewidth=0.4)
    ax.legend(fontsize=7, frameon=True, fancybox=False, edgecolor='gray')

    ax = axes[1]
    means_full, errs_full = [], []
    means_noev, errs_noev = [], []
    for skey in esc_scenarios:
        vf = [v for v in data[skey]['MFU-ACNP-Full']['escalated_fire_cumulative_loss'] if v is not None]
        vn = [v for v in data[skey]['MFU-ACNP-NoEvent']['escalated_fire_cumulative_loss'] if v is not None]
        sf, sn = stats(vf), stats(vn)
        means_full.append(sf['mean']); errs_full.append(sf['std'])
        means_noev.append(sn['mean']); errs_noev.append(sn['std'])

    bars_f = ax.bar(x - width / 2, means_full, width, label=VERSION_LABELS['MFU-ACNP-Full'],
                    color=c_full, edgecolor='white', linewidth=0.5,
                    yerr=errs_full, capsize=3, error_kw={'linewidth': 0.8})
    bars_n = ax.bar(x + width / 2, means_noev, width, label=VERSION_LABELS['MFU-ACNP-NoEvent'],
                    color=c_noev, edgecolor='white', linewidth=0.5,
                    yerr=errs_noev, capsize=3, error_kw={'linewidth': 0.8})

    for bar, m in zip(bars_f, means_full):
        ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + max(errs_full) * 0.4,
                '{:.1f}k'.format(m / 1000), ha='center', va='bottom',
                fontsize=7, fontweight='bold', color=c_full)
    for bar, m in zip(bars_n, means_noev):
        ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + max(errs_noev) * 0.4,
                '{:.1f}k'.format(m / 1000), ha='center', va='bottom',
                fontsize=7, fontweight='bold', color=c_noev)

    for si, skey in enumerate(esc_scenarios):
        vf = [v for v in data[skey]['MFU-ACNP-Full']['escalated_fire_cumulative_loss'] if v is not None]
        vn = [v for v in data[skey]['MFU-ACNP-NoEvent']['escalated_fire_cumulative_loss'] if v is not None]
        d, sig = _significance_marker(ax, si - width / 2, si + width / 2, vf, vn)
        impr = (means_noev[si] - means_full[si]) / means_noev[si] * 100
        ax.text(si, max(means_full[si], means_noev[si]) * 1.14,
                r'$\downarrow${:.0f}%'.format(impr),
                ha='center', fontsize=7.5, fontweight='bold', color='#1565C0')

    ax.set_xticks(x)
    ax.set_xticklabels(esc_labels, fontsize=8.5)
    ax.set_ylabel('Cumulative Loss')
    ax.set_title('(b) Escalated Fire Cumulative Loss', fontweight='bold', pad=8)
    ax.grid(axis='y', alpha=0.3, linewidth=0.4)
    ax.legend(fontsize=7, frameon=True, fancybox=False, edgecolor='gray')

    fig.suptitle('Escalated Fire Event Response (Key Result)',
                 fontweight='bold', fontsize=12, y=1.02)
    plt.tight_layout()
    for ext in ['.pdf', '.png']:
        plt.savefig(os.path.join(OUT_DIR, 'fig1_escalated_fire_response' + ext))
    plt.close()
    print('  Fig 1: Escalated Fire Event Response (headline result)')


def fig2_system_performance(data):
    fig, axes = plt.subplots(1, 3, figsize=(9, 3.5))

    c_full = VERSION_COLORS['MFU-ACNP-Full']
    c_noev = VERSION_COLORS['MFU-ACNP-NoEvent']
    sc_labels = [SCENARIO_LABELS[s] for s in SCENARIO_KEYS]

    ax = axes[0]
    ms_f, es_f = [], []
    ms_n, es_n = [], []
    for skey in SCENARIO_KEYS:
        sf = stats(data[skey]['MFU-ACNP-Full']['makespan'])
        sn = stats(data[skey]['MFU-ACNP-NoEvent']['makespan'])
        ms_f.append(sf['mean']); es_f.append(sf['std'])
        ms_n.append(sn['mean']); es_n.append(sn['std'])

    _paired_bar(ax, SCENARIO_KEYS, ms_f, es_f, ms_n, es_n,
                VERSION_LABELS['MFU-ACNP-Full'], VERSION_LABELS['MFU-ACNP-NoEvent'],
                c_full, c_noev,
                'Makespan (s)', '(a) Makespan', '.0f',
                scenario_labels=sc_labels, annotate=False)

    for si, skey in enumerate(SCENARIO_KEYS):
        vf = data[skey]['MFU-ACNP-Full']['makespan']
        vn = data[skey]['MFU-ACNP-NoEvent']['makespan']
        _significance_marker(ax, si - 0.175, si + 0.175, vf, vn)

    ax = axes[1]
    lf, ef = [], []
    ln, en = [], []
    for skey in SCENARIO_KEYS:
        sf = stats(data[skey]['MFU-ACNP-Full']['total_fire_loss'])
        sn = stats(data[skey]['MFU-ACNP-NoEvent']['total_fire_loss'])
        lf.append(sf['mean']); ef.append(sf['std'])
        ln.append(sn['mean']); en.append(sn['std'])

    _paired_bar(ax, SCENARIO_KEYS, lf, ef, ln, en,
                VERSION_LABELS['MFU-ACNP-Full'], VERSION_LABELS['MFU-ACNP-NoEvent'],
                c_full, c_noev,
                'Total Fire Loss', '(b) Total Fire Loss', '.0f',
                scenario_labels=sc_labels, annotate=False)

    ax.yaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: '{:.1f}M'.format(v / 1e6)))

    for si, skey in enumerate(SCENARIO_KEYS):
        vf = data[skey]['MFU-ACNP-Full']['total_fire_loss']
        vn = data[skey]['MFU-ACNP-NoEvent']['total_fire_loss']
        _significance_marker(ax, si - 0.175, si + 0.175, vf, vn)

    ax = axes[2]
    af, ef = [], []
    an, en = [], []
    for skey in SCENARIO_KEYS:
        sf = stats(data[skey]['MFU-ACNP-Full']['matching_accuracy'])
        sn = stats(data[skey]['MFU-ACNP-NoEvent']['matching_accuracy'])
        af.append(sf['mean']); ef.append(sf['std'])
        an.append(sn['mean']); en.append(sn['std'])

    _paired_bar(ax, SCENARIO_KEYS, af, ef, an, en,
                VERSION_LABELS['MFU-ACNP-Full'], VERSION_LABELS['MFU-ACNP-NoEvent'],
                c_full, c_noev,
                'Matching Accuracy', '(c) Matching Accuracy', '.3f',
                ylim_bottom=0, scenario_labels=sc_labels, annotate=False)
    ax.yaxis.set_major_formatter(mticker.PercentFormatter(1.0))

    for si, skey in enumerate(SCENARIO_KEYS):
        vf = data[skey]['MFU-ACNP-Full']['matching_accuracy']
        vn = data[skey]['MFU-ACNP-NoEvent']['matching_accuracy']
        _significance_marker(ax, si - 0.175, si + 0.175, vf, vn)

    fig.suptitle('System-Level Task Performance',
                 fontweight='bold', fontsize=12, y=1.03)
    plt.tight_layout()
    for ext in ['.pdf', '.png']:
        plt.savefig(os.path.join(OUT_DIR, 'fig2_system_performance' + ext))
    plt.close()
    print('  Fig 2: System-Level Task Performance')


def fig3_event_recovery(data):
    fig, axes = plt.subplots(1, 2, figsize=(7, 3.5))

    rec_scenarios = ['A_uav_failure', 'C_composite']
    rec_labels = ['(a) UAV Fail.', '(c) Composite']
    c_full = VERSION_COLORS['MFU-ACNP-Full']
    c_noev = VERSION_COLORS['MFU-ACNP-NoEvent']

    ax = axes[0]
    x = np.arange(len(rec_scenarios))
    width = 0.35

    means_full, errs_full = [], []
    means_noev, errs_noev = [], []
    all_vf, all_vn = [], []
    for skey in rec_scenarios:
        vf = [v for v in data[skey]['MFU-ACNP-Full']['task_recovery_time'] if v is not None]
        vn = [v for v in data[skey]['MFU-ACNP-NoEvent']['task_recovery_time'] if v is not None]
        all_vf.append(vf); all_vn.append(vn)
        sf, sn = stats(vf), stats(vn)
        means_full.append(sf['mean']); errs_full.append(sf['std'])
        means_noev.append(sn['mean']); errs_noev.append(sn['std'])

    _paired_bar(ax, rec_scenarios, means_full, errs_full, means_noev, errs_noev,
                VERSION_LABELS['MFU-ACNP-Full'], VERSION_LABELS['MFU-ACNP-NoEvent'],
                c_full, c_noev,
                'Recovery Time (s)', '(a) Task Recovery Time', '.1f',
                scenario_labels=rec_labels, annotate=False)

    for si in range(len(rec_scenarios)):
        _significance_marker(ax, si - 0.175, si + 0.175, all_vf[si], all_vn[si])
        impr = (means_noev[si] - means_full[si]) / max(means_noev[si], 1) * 100
        ax.text(si, max(means_full[si], means_noev[si]) * 1.14,
                r'$\downarrow${:.0f}%'.format(impr),
                ha='center', fontsize=7.5, fontweight='bold', color='#1565C0')

    ax = axes[1]
    means_full, errs_full = [], []
    means_noev, errs_noev = [], []
    all_vf, all_vn = [], []
    for skey in rec_scenarios:
        vf = [v for v in data[skey]['MFU-ACNP-Full']['fire_control_gap_duration'] if v is not None]
        vn = [v for v in data[skey]['MFU-ACNP-NoEvent']['fire_control_gap_duration'] if v is not None]
        all_vf.append(vf); all_vn.append(vn)
        sf, sn = stats(vf), stats(vn)
        means_full.append(sf['mean']); errs_full.append(sf['std'])
        means_noev.append(sn['mean']); errs_noev.append(sn['std'])

    _paired_bar(ax, rec_scenarios, means_full, errs_full, means_noev, errs_noev,
                VERSION_LABELS['MFU-ACNP-Full'], VERSION_LABELS['MFU-ACNP-NoEvent'],
                c_full, c_noev,
                'Gap Duration (s)', '(b) Coverage Gap Duration', '.1f',
                scenario_labels=rec_labels, annotate=False)

    for si in range(len(rec_scenarios)):
        _significance_marker(ax, si - 0.175, si + 0.175, all_vf[si], all_vn[si])
        if means_noev[si] > 0:
            impr = (means_noev[si] - means_full[si]) / means_noev[si] * 100
            ax.text(si, max(means_full[si], means_noev[si]) * 1.14,
                    r'$\downarrow${:.0f}%'.format(impr),
                    ha='center', fontsize=7.5, fontweight='bold', color='#1565C0')

    fig.suptitle('Event Recovery Performance',
                 fontweight='bold', fontsize=12, y=1.02)
    plt.tight_layout()
    for ext in ['.pdf', '.png']:
        plt.savefig(os.path.join(OUT_DIR, 'fig3_event_recovery' + ext))
    plt.close()
    print('  Fig 3: Event Recovery Performance')


def fig4_mechanism_analysis(data):
    fig, axes = plt.subplots(1, 3, figsize=(9, 3.2))

    c_full = VERSION_COLORS['MFU-ACNP-Full']
    c_noev = VERSION_COLORS['MFU-ACNP-NoEvent']
    sc_labels = [SCENARIO_LABELS[s] for s in SCENARIO_KEYS]

    ax = axes[0]
    x = np.arange(len(SCENARIO_KEYS))
    width = 0.35
    rates_full, rates_noev = [], []
    for skey in SCENARIO_KEYS:
        eh = data[skey]['MFU-ACNP-Full']['event_handled']
        rates_full.append(sum(1 for v in eh if v) / max(len(eh), 1) * 100)
        eh = data[skey]['MFU-ACNP-NoEvent']['event_handled']
        rates_noev.append(sum(1 for v in eh if v) / max(len(eh), 1) * 100)

    ax.bar(x - width / 2, rates_full, width,
           label=VERSION_LABELS['MFU-ACNP-Full'],
           color=c_full, edgecolor='white', linewidth=0.5)
    ax.bar(x + width / 2, rates_noev, width,
           label=VERSION_LABELS['MFU-ACNP-NoEvent'],
           color=c_noev, edgecolor='white', linewidth=0.5)
    for si in range(len(SCENARIO_KEYS)):
        ax.text(si - width / 2, rates_full[si] + 1, '{:.0f}%'.format(rates_full[si]),
                ha='center', fontsize=7.5, fontweight='bold', color=c_full)
        ax.text(si + width / 2, rates_noev[si] + 1, '{:.0f}%'.format(rates_noev[si]),
                ha='center', fontsize=7.5, fontweight='bold', color=c_noev)
    ax.set_xticks(x)
    ax.set_xticklabels(sc_labels, fontsize=7.5)
    ax.set_ylabel('Event Handling Rate (%)')
    ax.set_title('(a) Event Handling Rate', fontweight='bold', pad=8)
    ax.set_ylim(0, 125)
    ax.grid(axis='y', alpha=0.3, linewidth=0.4)
    ax.legend(fontsize=6.5, frameon=True, fancybox=False, edgecolor='gray')

    ax = axes[1]
    swap_means, swap_errs = [], []
    repl_means, repl_errs = [], []
    for skey in SCENARIO_KEYS:
        ss = stats(data[skey]['MFU-ACNP-Full']['swap_operations'])
        sr = stats(data[skey]['MFU-ACNP-Full']['replacement_operations'])
        swap_means.append(ss['mean']); swap_errs.append(ss['std'])
        repl_means.append(sr['mean']); repl_errs.append(sr['std'])

    w2 = 0.3
    ax.bar(x - w2 / 2, swap_means, w2, label='Swap', color='#4CAF50',
           edgecolor='white', linewidth=0.5,
           yerr=swap_errs, capsize=3, error_kw={'linewidth': 0.6})
    ax.bar(x + w2 / 2, repl_means, w2, label='Replacement', color='#FF9800',
           edgecolor='white', linewidth=0.5,
           yerr=repl_errs, capsize=3, error_kw={'linewidth': 0.6})
    ax.set_xticks(x)
    ax.set_xticklabels(sc_labels, fontsize=7.5)
    ax.set_ylabel('Operation Count')
    ax.set_title('(b) Mechanism Usage (Full)', fontweight='bold', pad=8)
    ax.grid(axis='y', alpha=0.3, linewidth=0.4)
    ax.legend(fontsize=7, frameon=True, fancybox=False, edgecolor='gray')

    ax = axes[2]
    comm_scenarios = ['B_fire_escalation']
    comm_labels = [SCENARIO_LABELS['B_fire_escalation']]
    comm_means_f, comm_errs_f = [], []
    comm_means_n, comm_errs_n = [], []
    for skey in comm_scenarios:
        sf = stats(data[skey]['MFU-ACNP-Full']['communication_extra_overhead'])
        sn = stats(data[skey]['MFU-ACNP-NoEvent']['communication_extra_overhead'])
        comm_means_f.append(sf['mean']); comm_errs_f.append(sf['std'])
        comm_means_n.append(sn['mean']); comm_errs_n.append(sn['std'])

    cx = np.arange(len(comm_scenarios))
    cw = 0.35
    ax.bar(cx - cw / 2, comm_means_f, cw,
           label=VERSION_LABELS['MFU-ACNP-Full'],
           color=c_full, edgecolor='white', linewidth=0.5)
    ax.bar(cx + cw / 2, comm_means_n, cw,
           label=VERSION_LABELS['MFU-ACNP-NoEvent'],
           color=c_noev, edgecolor='white', linewidth=0.5)
    for si in range(len(comm_scenarios)):
        ax.text(si - cw / 2, comm_means_f[si] + 0.1, '{:.0f}'.format(comm_means_f[si]),
                ha='center', fontsize=8, fontweight='bold', color=c_full)
        ax.text(si + cw / 2, comm_means_n[si] + 0.1, '{:.0f}'.format(comm_means_n[si]),
                ha='center', fontsize=8, fontweight='bold', color=c_noev)
    ax.set_xticks(cx)
    ax.set_xticklabels(comm_labels, fontsize=8)
    ax.set_ylabel('Extra Messages')
    ax.set_title('(c) Communication Overhead', fontweight='bold', pad=8)
    ax.grid(axis='y', alpha=0.3, linewidth=0.4)
    ax.legend(fontsize=7, frameon=True, fancybox=False, edgecolor='gray')

    fig.suptitle('Mechanism Analysis',
                 fontweight='bold', fontsize=12, y=1.03)
    plt.tight_layout()
    for ext in ['.pdf', '.png']:
        plt.savefig(os.path.join(OUT_DIR, 'fig4_mechanism_analysis' + ext))
    plt.close()
    print('  Fig 4: Mechanism Analysis')


def fig5_baseline(data):
    if '_baseline' not in data:
        print('  Fig 5: Baseline -- no data, skipping')
        return

    bl = data['_baseline']
    fig, axes = plt.subplots(2, 2, figsize=(8, 5.5))
    axes = axes.flatten()
    c_full = VERSION_COLORS['MFU-ACNP-Full']
    c_noev = VERSION_COLORS['MFU-ACNP-NoEvent']

    metric_config = [
        (0, 'makespan', 'Makespan (s)'),
        (1, 'total_fire_loss', 'Total Fire Loss'),
        (2, 'fire_control_rate', 'Fire Control Rate'),
        (3, 'matching_accuracy', 'Matching Accuracy'),
    ]

    n_runs = min(len(bl['MFU-ACNP-Full']['makespan']), 25)
    rx = np.arange(n_runs)
    w = 0.35

    for ax_idx, (_, mkey, mlabel) in enumerate(metric_config):
        ax = axes[ax_idx]
        v1 = bl['MFU-ACNP-Full'][mkey][:n_runs]
        v2 = bl['MFU-ACNP-NoEvent'][mkey][:n_runs]

        ax.bar(rx - w / 2, v1, w, label=VERSION_LABELS['MFU-ACNP-Full'],
               color=c_full, edgecolor='white', linewidth=0.3, alpha=0.8)
        ax.bar(rx + w / 2, v2, w, label=VERSION_LABELS['MFU-ACNP-NoEvent'],
               color=c_noev, edgecolor='white', linewidth=0.3, alpha=0.8)

        ax.set_xlabel('Run Index', fontsize=8)
        ax.set_ylabel(mlabel, fontsize=9)
        ax.set_title(mlabel, fontweight='bold', fontsize=9)
        ax.set_xticks(rx[::5])
        ax.grid(axis='y', alpha=0.3, linewidth=0.4)
        if ax_idx == 0:
            ax.legend(fontsize=7, frameon=True, fancybox=False, edgecolor='gray')

    fig.suptitle('Baseline Verification: Identical Performance w/o Events (n={})'.format(n_runs),
                 fontweight='bold', fontsize=11, y=1.01)
    plt.tight_layout()
    for ext in ['.pdf', '.png']:
        plt.savefig(os.path.join(OUT_DIR, 'fig5_baseline_verification' + ext))
    plt.close()
    print('  Fig 5: Baseline Verification')


def fig6_improvement_overview(data):
    fig, ax = plt.subplots(1, 1, figsize=(8, 4))

    metrics_info = [
        ('escalated_fire_cumulative_loss', 'Escalated\nCumul. Loss', ['B_fire_escalation', 'C_composite'], True),
        ('escalated_fire_extinguish_time', 'Escalated\nExting. Time', ['B_fire_escalation', 'C_composite'], True),
        ('fire_control_gap_duration', 'Coverage\nGap Duration', ['A_uav_failure', 'C_composite'], True),
        ('task_recovery_time', 'Task\nRecovery Time', ['A_uav_failure', 'C_composite'], True),
        ('makespan', 'Makespan', SCENARIO_KEYS, False),
        ('total_fire_loss', 'Total\nFire Loss', SCENARIO_KEYS, False),
        ('matching_accuracy', 'Matching\nAccuracy', SCENARIO_KEYS, False),
    ]

    all_improvements = []
    all_labels = []

    for mkey, mlabel, scenarios, percent in metrics_info:
        for skey in scenarios:
            vf = [v for v in data[skey]['MFU-ACNP-Full'][mkey] if v is not None]
            vn = [v for v in data[skey]['MFU-ACNP-NoEvent'][mkey] if v is not None]
            if not vf or not vn:
                continue
            mf = sum(vf) / len(vf)
            mn = sum(vn) / len(vn)
            if mn > 0:
                if percent and mkey.endswith('_loss'):
                    imp = (mn - mf) / mn * 100
                elif percent:
                    imp = (mn - mf) / mn * 100
                elif mkey == 'matching_accuracy':
                    imp = (mf - mn) / max(mn, 0.001) * 100
                else:
                    imp = (mn - mf) / max(mn, 1) * 100
            else:
                imp = 0
            all_improvements.append(imp)
            lbl = '{} ({})'.format(mlabel, skey[0])
            all_labels.append(lbl)

    colors = ['#D32F2F' if v > 20 else '#FF7043' if v > 10 else '#FFCA28' if v > 0 else '#BDBDBD'
              for v in all_improvements]
    y_pos = np.arange(len(all_improvements))

    bars = ax.barh(y_pos, all_improvements, height=0.6, color=colors,
                   edgecolor='white', linewidth=0.5)

    for bar, val in zip(bars, all_improvements):
        xpos = bar.get_width()
        label = '+{:.1f}%'.format(val) if val >= 0 else '{:.1f}%'.format(val)
        ax.text(xpos + 0.5, bar.get_y() + bar.get_height() / 2,
                label, va='center', fontsize=8, fontweight='bold',
                color=bar.get_facecolor())

    ax.set_yticks(y_pos)
    ax.set_yticklabels(all_labels, fontsize=7.5)
    ax.set_xlabel('Relative Improvement of Full over w/o Event (%)')
    ax.set_title('Performance Improvement Overview', fontweight='bold', pad=10)
    ax.axvline(x=0, color='black', linewidth=0.8)
    ax.grid(axis='x', alpha=0.3, linewidth=0.4)
    ax.invert_yaxis()

    from matplotlib.patches import Patch
    legend_elements = [
        Patch(facecolor='#D32F2F', label='Strong (>20%)'),
        Patch(facecolor='#FF7043', label='Moderate (10-20%)'),
        Patch(facecolor='#FFCA28', label='Mild (0-10%)'),
    ]
    ax.legend(handles=legend_elements, fontsize=7, loc='lower right',
              frameon=True, fancybox=False, edgecolor='gray',
              title='Improvement Level', title_fontsize=7.5)

    plt.tight_layout()
    for ext in ['.pdf', '.png']:
        plt.savefig(os.path.join(OUT_DIR, 'fig6_improvement_overview' + ext))
    plt.close()
    print('  Fig 6: Performance Improvement Overview')


def generate_report(data):
    lines = []
    lines.append("=" * 80)
    lines.append("Experiment 3: MFU-ACNP Internal Mechanism Comparison")
    lines.append("Event-triggered local renegotiation: Swap & Replacement")
    lines.append("Statistical Report")
    lines.append("=" * 80)
    lines.append("")
    lines.append("Configuration:")
    lines.append("  20 UAVs  (Light/Medium/Heavy = 9 / 7 / 4)")
    lines.append("  12 Fires (Low/Medium/High    = 5 / 4 / 3)")
    lines.append("  Map: 1000 m x 1000 m, Base at (0, 0)")
    lines.append("  Max simulation time: 500 s")
    lines.append("  Event injection time T = 30 s")
    lines.append("  25 runs per scenario (seeds 42..66)")
    lines.append("")
    lines.append("-" * 80)

    SCENARIO_REPORT_METRICS = {
        'A_uav_failure': [
            ('task_recovery_time',          'Task Recovery Time (s)',         '.2f'),
            ('fire_control_gap_duration',   'Coverage Gap Duration (s)',      '.2f'),
            ('fire_control_success_rate',   'Affected Fire Extinguish Rate',  '.3f'),
            ('makespan',                    'Makespan (s)',                   '.2f'),
            ('total_fire_loss',             'Total Fire Loss',               '.2f'),
            ('matching_accuracy',           'Matching Accuracy',             '.4f'),
        ],
        'B_fire_escalation': [
            ('task_recovery_time',          'Task Recovery Time (s)',         '.2f'),
            ('escalated_fire_extinguish_time', 'Escalated Fire Ext. Time (s)', '.2f'),
            ('escalated_fire_cumulative_loss', 'Escalated Fire Cumul. Loss',  '.2f'),
            ('communication_extra_overhead','Event Comm. Overhead',          '.1f'),
            ('fire_control_success_rate',   'Affected Fire Extinguish Rate',  '.3f'),
            ('system_continuity_index',     'System Continuity Index',       '.3f'),
            ('makespan',                    'Makespan (s)',                   '.2f'),
            ('total_fire_loss',             'Total Fire Loss',               '.2f'),
            ('matching_accuracy',           'Matching Accuracy',             '.4f'),
        ],
        'C_composite': [
            ('task_recovery_time',          'Task Recovery Time (s)',         '.2f'),
            ('fire_control_gap_duration',   'Coverage Gap Duration (s)',      '.2f'),
            ('escalated_fire_extinguish_time', 'Escalated Fire Ext. Time (s)', '.2f'),
            ('escalated_fire_cumulative_loss', 'Escalated Fire Cumul. Loss',  '.2f'),
            ('fire_control_success_rate',   'Affected Fire Extinguish Rate',  '.3f'),
            ('system_continuity_index',     'System Continuity Index',       '.3f'),
            ('makespan',                    'Makespan (s)',                   '.2f'),
            ('total_fire_loss',             'Total Fire Loss',               '.2f'),
            ('matching_accuracy',           'Matching Accuracy',             '.4f'),
        ],
    }

    for skey in SCENARIO_KEYS:
        lines.append("")
        lines.append("  " + SCENARIO_LABELS[skey])
        lines.append("  " + "-" * 70)
        hdr = "  {:<34s} {:>18s} {:>18s}  {:>6s}".format(
            "Metric", "MFU-ACNP (Full)", "MFU-ACNP (w/o Event)", "d")
        lines.append(hdr)
        lines.append("  " + "-" * 70)

        for mkey, mlabel, mfmt in SCENARIO_REPORT_METRICS[skey]:
            s_full = stats(data[skey]['MFU-ACNP-Full'][mkey])
            s_noev = stats(data[skey]['MFU-ACNP-NoEvent'][mkey])
            f_str = "{:{fmt}} +/- {:{fmt}} (n={})".format(
                s_full['mean'], s_full['std'], s_full['n'], fmt=mfmt)
            n_str = "{:{fmt}} +/- {:{fmt}} (n={})".format(
                s_noev['mean'], s_noev['std'], s_noev['n'], fmt=mfmt)
            vals_full = [v for v in data[skey]['MFU-ACNP-Full'][mkey] if v is not None]
            vals_noev = [v for v in data[skey]['MFU-ACNP-NoEvent'][mkey] if v is not None]
            d = abs(cohens_d(vals_full, vals_noev))
            d_str = "{:.2f}".format(d)
            lines.append("  {:<34s} {:>18s} {:>18s}  {:>6s}".format(
                mlabel, f_str, n_str, d_str))

    lines.append("")
    lines.append("-" * 80)
    lines.append("Cohen's d interpretation: |d| < 0.3: negligible, 0.3-0.5: small,")
    lines.append("  0.5-0.8: medium, 0.8-1.2: large, > 1.2: very large effect size.")
    lines.append("=" * 80)

    fp = os.path.join(OUT_DIR, 'statistical_report.txt')
    with open(fp, 'w') as f:
        f.write('\n'.join(lines))
    print('  Report: statistical_report.txt')


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    print("Generating publication-quality figures and report...\n")
    data = load()

    fig1_escalated_fire_response(data)
    fig2_system_performance(data)
    fig3_event_recovery(data)
    fig4_mechanism_analysis(data)
    fig5_baseline(data)
    fig6_improvement_overview(data)

    print("")
    generate_report(data)
    print("")
    print("Output directory: {}".format(OUT_DIR))
    print("Done.")


if __name__ == '__main__':
    main()