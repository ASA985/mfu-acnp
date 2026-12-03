# MFU-ACNP: Multi-Factor Utility Adaptive Contract Net Protocol

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.24779393.svg)](https://doi.org/10.5281/zenodo.24779393)

异构无人机（UAV）森林火灾调度的仿真与实验代码。该分支为**纯代码分支**，
不包含论文、投稿材料、模板与生成的图表。

## 目录结构

```
src/
  environment.py, fire.py, uav.py, grid_map.py, channel.py
  scheduler/            # MFU-ACNP 与基线调度器
    mfu_acnp_scheduler.py
    ccnp_scheduler.py
    dcta_scheduler.py
    greedy_scheduler.py
    cbba_scheduler.py
    zhang_cnp_scheduler.py
    optimal_scheduler.py
experiments/            # 复现实验与可视化脚本
docs/                   # 实验设计文档
ARCHITECTURE_DESIGN.md  # 架构与设计说明
MFU_ACNP_ALGORITHM_DOCUMENTATION.md
PROBLEM_MODELING.md
```

## 环境

Python 3.10+。仅核心仿真使用标准库；作图需要 numpy/matplotlib。

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## 运行实验

在仓库根目录运行：

```bash
# P0：效用激活 / 基线 / 通信扩展 / 火模型 / 信道
python experiments/revision_p0_utility.py
python experiments/revision_p0_baselines.py
python experiments/revision_p0_scaling.py
python experiments/revision_p0_environment.py
python experiments/revision_p0_channel.py

# P1：级联失效 / 续航 / 感知不确定性
python experiments/revision_p1_cascading.py
python experiments/revision_p1_energy.py
python experiments/revision_p1_perception.py

# 统计校正
python experiments/revision_stats.py

# 论文图（需要 matplotlib）
python experiments/visualize_revision.py
```

结果写入 `output/revision/*.json` 与 `output/revision/figures/`。

## 主要调度器

- `MFU_ACNPScheduler`：capability-tiered 有界候选、风险自适应效用、
  多 UAV 覆盖、事件驱动缓存、Swap/Replacement 与防振荡。
- 基线：`CCNPScheduler`（含 `zero_delay`）、`DCTAScheduler`、
  `GreedyScheduler`、`CBBAScheduler`、`ZhangCNPScheduler`、
  `OptimalScheduler`（小规模 Hungarian）。

## 说明

- 随机种子默认为 42 起；各脚本在文件内声明 seed 列表。
- `output/`、`.venv/`、`__pycache__/` 已被 `.gitignore` 忽略。
- 论文与投稿材料不在本分支。
