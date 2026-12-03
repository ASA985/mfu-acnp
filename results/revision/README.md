# Revision result data

本目录保存 `experiments/revision_*.py` 生成的 JSON 结果，供复现表格与图。

| 文件 | 生成脚本 | 内容 |
|---|---|---|
| `p0_utility.json` | `revision_p0_utility.py` | 效用激活、K 扫描 |
| `p0_baselines.json` | `revision_p0_baselines.py` | MFU vs 基线 |
| `p0_scaling.json` | `revision_p0_scaling.py` | N=30/100/200 通信扩展 |
| `p0_environment.json` | `revision_p0_environment.py` | 风/地形/非线性火模型 |
| `p0_channel.json` | `revision_p0_channel.py` | 丢包/延迟/带宽 |
| `p1_cascading.json` | `revision_p1_cascading.py` | 级联失效/防振荡 |
| `p1_energy.json` | `revision_p1_energy.py` | 续航/强制返航 |
| `p1_perception.json` | `revision_p1_perception.py` | 风险误分类 |
| `stats_corrected.json` | `revision_stats.py` | Holm/BH 校正 |

所有脚本默认写入 `output/revision/`；本目录是归档副本，可用以下命令重新生成：

```bash
python experiments/revision_p0_utility.py
python experiments/revision_p0_baselines.py
python experiments/revision_p0_scaling.py
python experiments/revision_p0_environment.py
python experiments/revision_p0_channel.py
python experiments/revision_p1_cascading.py
python experiments/revision_p1_energy.py
python experiments/revision_p1_perception.py
python experiments/revision_stats.py
```

Zenodo DOI：10.5281/zenodo.24779393；GitHub：https://github.com/ASA985/mfu-acnp
