import sys
import os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT + '')

import json
import os
import matplotlib.pyplot as plt
import numpy as np

plt.rcParams['font.sans-serif'] = ['SimHei', 'DejaVu Sans', 'Arial Unicode MS']
plt.rcParams['axes.unicode_minus'] = False


def load_results():
    filepath = ROOT + '/output/results/experiment_one_results.json'
    with open(filepath, 'r', encoding='utf-8') as f:
        return json.load(f)


def plot_total_communication_vs_scale(results):
    scales = [20, 40, 60, 80, 100, 120, 140, 160, 180, 200]
    algorithms = ['MFU-ACNP', 'C-CNP', 'DCTA', 'Greedy']
    colors = ['#2ecc71', '#e74c3c', '#3498db', '#95a5a6']
    markers = ['o', 's', '^', 'd']
    
    plt.figure(figsize=(10, 6))
    
    for alg, color, marker in zip(algorithms, colors, markers):
        values = [results[str(s)][alg]['total_comm'] for s in scales]
        plt.plot(scales, values, label=alg, color=color, marker=marker, linewidth=2, markersize=8)
    
    plt.xlabel('UAV Scale (N)', fontsize=12)
    plt.ylabel('Total Communication', fontsize=12)
    plt.title('Total Communication vs UAV Scale', fontsize=14)
    plt.legend(fontsize=10)
    plt.grid(True, alpha=0.3)
    plt.tight_layout()
    
    output_dir = ROOT + '/output/figures'
    os.makedirs(output_dir, exist_ok=True)
    plt.savefig(f'{output_dir}/fig1_total_communication.png', dpi=150)
    plt.close()
    print(f"图表1已保存: {output_dir}/fig1_total_communication.png")


def plot_communication_bar(results):
    scales = [40, 80, 120, 160, 200]
    algorithms = ['MFU-ACNP', 'C-CNP', 'DCTA', 'Greedy']
    colors = ['#2ecc71', '#e74c3c', '#3498db', '#95a5a6']
    
    x = np.arange(len(scales))
    width = 0.2
    
    plt.figure(figsize=(10, 6))
    
    for i, (alg, color) in enumerate(zip(algorithms, colors)):
        values = [results[str(s)][alg]['total_comm'] for s in scales]
        plt.bar(x + i*width, values, width, label=alg, color=color)
    
    plt.xlabel('UAV Scale (N)', fontsize=12)
    plt.ylabel('Total Communication', fontsize=12)
    plt.title('Communication Comparison by Scale', fontsize=14)
    plt.xticks(x + 1.5*width, scales)
    plt.legend(fontsize=10)
    plt.grid(True, alpha=0.3, axis='y')
    plt.tight_layout()
    
    output_dir = ROOT + '/output/figures'
    plt.savefig(f'{output_dir}/fig2_communication_bar.png', dpi=150)
    plt.close()
    print(f"图表2已保存: {output_dir}/fig2_communication_bar.png")


def plot_reduction_rate(results):
    scales = [20, 40, 60, 80, 100, 120, 140, 160, 180, 200]
    
    reductions = []
    for s in scales:
        ccp = results[str(s)]['C-CNP']['total_comm']
        mfu = results[str(s)]['MFU-ACNP']['total_comm']
        reduction = (ccp - mfu) / ccp * 100
        reductions.append(reduction)
    
    plt.figure(figsize=(10, 6))
    
    plt.bar(scales, reductions, color='#2ecc71', alpha=0.8)
    plt.plot(scales, reductions, color='#27ae60', marker='o', linewidth=2, markersize=8)
    
    plt.xlabel('UAV Scale (N)', fontsize=12)
    plt.ylabel('Communication Reduction (%)', fontsize=12)
    plt.title('MFU-ACNP vs C-CNP: Communication Reduction Rate', fontsize=14)
    plt.grid(True, alpha=0.3, axis='y')
    
    for i, (s, r) in enumerate(zip(scales, reductions)):
        plt.annotate(f'{r:.1f}%', (s, r), textcoords="offset points", xytext=(0,10), ha='center', fontsize=9)
    
    plt.tight_layout()
    
    output_dir = ROOT + '/output/figures'
    plt.savefig(f'{output_dir}/fig3_reduction_rate.png', dpi=150)
    plt.close()
    print(f"图表3已保存: {output_dir}/fig3_reduction_rate.png")


def plot_scale_200_comparison(results):
    algorithms = ['MFU-ACNP', 'C-CNP', 'DCTA', 'Greedy']
    colors = ['#2ecc71', '#e74c3c', '#3498db', '#95a5a6']
    
    values = [results['200'][alg]['total_comm'] for alg in algorithms]
    
    plt.figure(figsize=(8, 6))
    
    bars = plt.bar(algorithms, values, color=colors, alpha=0.8)
    
    plt.ylabel('Total Communication', fontsize=12)
    plt.title('Communication Comparison at Scale=200', fontsize=14)
    plt.grid(True, alpha=0.3, axis='y')
    
    for bar, val in zip(bars, values):
        plt.annotate(f'{val:.0f}', (bar.get_x() + bar.get_width()/2, bar.get_height()),
                    textcoords="offset points", xytext=(0,5), ha='center', fontsize=11)
    
    plt.tight_layout()
    
    output_dir = ROOT + '/output/figures'
    plt.savefig(f'{output_dir}/fig4_scale200_comparison.png', dpi=150)
    plt.close()
    print(f"图表4已保存: {output_dir}/fig4_scale200_comparison.png")


def generate_latex_table(results):
    scales = [20, 40, 60, 80, 100, 120, 140, 160, 180, 200]
    algorithms = ['MFU-ACNP', 'C-CNP', 'DCTA', 'Greedy']
    
    latex = r"""\begin{table}[htbp]
\centering
\caption{Total Communication vs UAV Scale}
\label{tab:comm_scale}
\begin{tabular}{|c|r|r|r|r|}
\hline
\textbf{Scale} & \textbf{MFU-ACNP} & \textbf{C-CNP} & \textbf{DCTA} & \textbf{Greedy} \\ \hline
"""
    
    for s in scales:
        row = f"{s} & "
        for alg in algorithms:
            val = results[str(s)][alg]['total_comm']
            row += f"{val:.1f} & "
        row = row.rstrip("& ") + r" \\ \hline" + "\n"
        latex += row
    
    latex += r"""\end{tabular}
\end{table}

\begin{table}[htbp]
\centering
\caption{Communication Reduction Rate (MFU-ACNP vs C-CNP)}
\label{tab:reduction}
\begin{tabular}{|c|r|}
\hline
\textbf{Scale} & \textbf{Reduction (\%)} \\ \hline
"""
    
    for s in scales:
        ccp = results[str(s)]['C-CNP']['total_comm']
        mfu = results[str(s)]['MFU-ACNP']['total_comm']
        reduction = (ccp - mfu) / ccp * 100
        latex += f"{s} & {reduction:.1f}\\%" + r" \\ \hline" + "\n"
    
    latex += r"""\end{tabular}
\end{table}
"""
    
    output_dir = ROOT + '/output/results'
    os.makedirs(output_dir, exist_ok=True)
    filepath = f'{output_dir}/experiment_one_latex.tex'
    with open(filepath, 'w', encoding='utf-8') as f:
        f.write(latex)
    
    print(f"LaTeX表格已保存: {filepath}")
    return latex


if __name__ == '__main__':
    results = load_results()
    
    print("=" * 60)
    print("生成图表...")
    print("=" * 60)
    
    plot_total_communication_vs_scale(results)
    plot_communication_bar(results)
    plot_reduction_rate(results)
    plot_scale_200_comparison(results)
    generate_latex_table(results)
    
    print("\n" + "=" * 60)
    print("所有图表生成完成!")
    print("=" * 60)