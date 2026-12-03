import os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
"""统计校正：对 P0/P1 的所有 p 值做 Holm–Bonferroni 与 BH 校正。

同时提供配对 Cohen's d 与 bootstrap CI 的工具函数，供后续保存原始
per-seed 数据后使用。

运行：
    python experiments/revision_stats.py
输出：
    output/revision/stats_corrected.json
"""

import json
import math
import os
import random
from statistics import mean, stdev

OUT_DIR = ROOT + '/output/revision'


def holm_bonferroni(pvals):
    """Holm–Bonferroni 校正，返回与输入同序的 adjusted p。"""
    m = len(pvals)
    if m == 0:
        return []
    order = sorted(range(m), key=lambda i: pvals[i])
    adjusted = [1.0] * m
    running = 0.0
    for rank, idx in enumerate(order):
        value = min(1.0, (m - rank) * pvals[idx])
        running = max(running, value)
        adjusted[idx] = running
    return adjusted


def benjamini_hochberg(pvals):
    """Benjamini–Hochberg FDR 校正，返回与输入同序的 adjusted p。"""
    m = len(pvals)
    if m == 0:
        return []
    order = sorted(range(m), key=lambda i: pvals[i])
    adjusted = [1.0] * m
    running = 1.0
    for rank in range(m - 1, -1, -1):
        idx = order[rank]
        value = min(1.0, m / (rank + 1) * pvals[idx])
        running = min(running, value)
        adjusted[idx] = running
    return adjusted


def cohens_d_paired(diffs):
    """配对 Cohen's d = mean(diff) / sd(diff)。"""
    if len(diffs) < 2:
        return 0.0
    sd = stdev(diffs)
    return mean(diffs) / sd if sd > 0 else 0.0


def bootstrap_ci(values, n_boot=2000, alpha=0.05, seed=0):
    """对均值做 percentile bootstrap CI。"""
    if not values:
        return (0.0, 0.0)
    rng = random.Random(seed)
    means = []
    n = len(values)
    for _ in range(n_boot):
        sample = [values[rng.randrange(n)] for _ in range(n)]
        means.append(mean(sample))
    means.sort()
    lo = means[int((alpha / 2) * n_boot)]
    hi = means[int((1 - alpha / 2) * n_boot) - 1]
    return (lo, hi)


def correct_family(entries):
    """entries: list of (label, p)。返回带 holm/bh 的结果列表。"""
    pvals = [p for _, p in entries]
    holm = holm_bonferroni(pvals)
    bh = benjamini_hochberg(pvals)
    return [
        {'label': label, 'p': p, 'p_holm': holm[i], 'p_bh': bh[i]}
        for i, (label, p) in enumerate(entries)
    ]


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    out = {}

    baselines_path = os.path.join(OUT_DIR, 'p0_baselines.json')
    if os.path.exists(baselines_path):
        data = json.load(open(baselines_path, encoding='utf-8'))
        corrected = {}
        for scenario, payload in data.items():
            corrected[scenario] = {}
            for metric in ('fire_loss', 'high_risk_loss', 'makespan', 'wasted_suppressant'):
                entries = []
                for alg, comp in payload.get('comparisons', {}).items():
                    if metric in comp:
                        entries.append((f'{alg}:{metric}:paired_t',
                                        comp[metric]['p_paired_t']))
                        entries.append((f'{alg}:{metric}:wilcoxon',
                                        comp[metric]['p_wilcoxon']))
                if entries:
                    corrected[scenario][metric] = correct_family(entries)
        out['p0_baselines'] = corrected

    utility_path = os.path.join(OUT_DIR, 'p0_utility.json')
    if os.path.exists(utility_path):
        data = json.load(open(utility_path, encoding='utf-8'))
        corrected = {}
        for scenario, comparisons in data.get('outcome_comparison', {}).items():
            corrected[scenario] = {}
            for metric in ('fire_loss', 'high_risk_loss', 'makespan', 'wasted_suppressant'):
                entries = []
                for name, comp in comparisons.items():
                    if metric in comp:
                        entries.append((f'{name}:{metric}:paired_t',
                                        comp[metric]['p_paired_t']))
                        entries.append((f'{name}:{metric}:wilcoxon',
                                        comp[metric]['p_wilcoxon']))
                if entries:
                    corrected[scenario][metric] = correct_family(entries)
        out['p0_utility'] = corrected

    path = os.path.join(OUT_DIR, 'stats_corrected.json')
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(out, f, indent=2, ensure_ascii=False)

    print('Holm–Bonferroni / BH corrected p-values saved ->', path)
    for section, scenarios in out.items():
        print(f'\n[{section}]')
        for scenario, metrics in scenarios.items():
            for metric, rows in metrics.items():
                significant = [r for r in rows
                               if r['p_holm'] < 0.05 and r['label'].endswith('paired_t')]
                print(f'  {scenario}/{metric}: {len(rows)} tests, '
                      f'{len(significant)} Holm-significant paired-t')


if __name__ == '__main__':
    main()
