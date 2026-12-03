# MFU-ACNP 系统架构设计文档（修订版）

## 文档说明

本文档严格基于《实验方案.md》中的明确要求，分析当前代码实现与实验方案的差异，并提出代码架构设计。**所有分析内容均以实验方案文档中的明确规定为准，不添加任何推断或扩展要求。**

***

## 第一部分：实验方案明确要求总结

### 1.1 四组实验目标

| 实验编号 | 实验名称 | 核心验证目标 | 明确要求的指标 |
|---------|---------|-------------|---------------|
| 实验一 | 大规模集群通信扩展性测试 | 两级定向广播与降级回退机制降低通信开销 | 总通信次数、单任务通信开销、通信开销降低率、任务分配成功率 |
| 实验二 | 异构火灾场景任务效能对抗 | 风险自适应多因子效用评估提升任务匹配质量 | Makespan、火灾总损失度、火点控制成功率、平均响应时间、任务匹配准确率 |
| 实验三 | 高动态环境突发应急测试 | 局部重谈判机制快速修复任务关系 | 事件响应延迟、任务恢复时间、通信峰值、任务中断时长、突发事件处理成功率 |
| 实验四 | 模块消融实验 | 验证各模块独立贡献与协同增益 | 通信开销、Makespan、火灾总损失度、动态事件处理成功率、任务恢复时间 |

### 1.2 实验方案明确要求的图表

**实验一图表：**
1. 折线图：总通信次数 vs 无人机规模
2. 折线图：单任务平均通信量 vs 无人机规模
3. 柱状图：不同算法的平均通信开销对比
4. 补充图：任务分配成功率对比图

**实验二图表：**
1. 柱状图：不同算法的 Makespan 对比
2. 柱状图：火灾总损失度对比
3. 折线图或箱线图：火势随时间变化曲线
4. 任务分配结果示意图

**实验三图表：**
1. 时间序列图：通信开销随时间变化曲线
2. 时间序列图：任务恢复状态随时间变化曲线
3. 柱状图：事件响应延迟对比
4. 案例流程图：突发事件触发后的局部重谈判过程

**实验四图表：**
1. 分组柱状图：不同模块版本的通信开销对比
2. 分组柱状图：不同模块版本的 Makespan 对比
3. 分组柱状图：动态事件处理成功率对比
4. 堆叠或递进式消融图

### 1.3 实验方案明确要求的对比算法

| 实验编号 | 对比算法 |
|---------|---------|
| 实验一 | MFU-ACNP、C-CNP、DCTA、可选Greedy |
| 实验二 | MFU-ACNP、Greedy、C-CNP、DCTA |
| 实验三 | MFU-ACNP、C-CNP、DCTA、可选Greedy |
| 实验四 | A:纯C-CNP、B:C-CNP+定向广播、C:+多因子效用、D:完整MFU-ACNP |

***

## 第二部分：当前实现与实验方案差异分析（严格对照）

### 2.1 差异分类总览

| 差异类别 | 影响程度 | 差异数量 | 优先级 |
|---------|---------|---------|--------|
| 🔴 严重差异 | 阻碍实验指标采集 | 6 | P0 |
| 🟡 中等差异 | 影响实验数据准确性 | 8 | P1 |
| 🟢 轻微差异 | 影响代码可维护性 | 4 | P2 |

### 2.2 详细差异分析（严格对照实验方案要求）

#### 2.2.1 实验一相关差异

| 编号 | 差异项 | 实验方案明确要求 | 当前实现状态 | 影响程度 | 修复建议 |
|-----|-------|----------------|-------------|---------|---------|
| E1-1 | 总通信次数统计 | 需要记录总通信次数 | 已实现 | 🟢轻微 | 保持现有实现 |
| E1-2 | 单任务通信开销 | 需要计算单任务平均通信量 | 已实现 | 🟢轻微 | 保持现有实现 |
| E1-3 | 通信开销降低率 | 需要计算降低率 | 缺少该指标计算 | 🟡中等 | 添加降低率计算 |
| E1-4 | 任务分配成功率 | 需要统计任务分配成功率 | 缺少该指标统计 | 🟡中等 | 添加成功率统计 |
| E1-5 | 规模扩展测试框架 | 支持7个规模档位(10,20,30,50,80,100,150) | 已实现 | 🟢轻微 | 保持现有实现 |

#### 2.2.2 实验二相关差异

| 编号 | 差异项 | 实验方案明确要求 | 当前实现状态 | 影响程度 | 修复建议 |
|-----|-------|----------------|-------------|---------|---------|
| E2-1 | Makespan测量 | 需要记录任务完工时间 | 缺少精确测量机制 | 🟡中等 | 完善时间记录 |
| E2-2 | 火灾总损失度 | 需要计算火灾总损失度 | 缺少损失度计算 | 🔴严重 | 实现损失度计算 |
| E2-3 | 火点控制成功率 | 需要统计火点控制成功率 | 缺少该指标 | 🟡中等 | 添加成功率统计 |
| E2-4 | 平均响应时间 | 需要计算平均响应时间 | 缺少该指标 | 🟡中等 | 添加响应时间统计 |
| E2-5 | 任务匹配准确率 | 需要统计任务匹配准确率 | 缺少该指标 | 🔴严重 | 实现匹配准确率统计 |
| E2-6 | 火势演化曲线 | 需要生成火势随时间变化曲线 | 缺少完整数据记录 | 🟡中等 | 增强数据记录 |

#### 2.2.3 实验三相关差异

| 编号 | 差异项 | 实验方案明确要求 | 当前实现状态 | 影响程度 | 修复建议 |
|-----|-------|----------------|-------------|---------|---------|
| E3-1 | 事件响应延迟 | 需要记录事件响应延迟 | 缺少精确测量 | 🔴严重 | 新增延迟测量 |
| E3-2 | 任务恢复时间 | 需要记录任务恢复时间 | 缺少该指标 | 🔴严重 | 新增恢复时间统计 |
| E3-3 | 通信峰值 | 需要记录通信峰值 | 缺少峰值检测 | 🟡中等 | 实现峰值检测 |
| E3-4 | 任务中断时长 | 需要记录任务中断时长 | 缺少该指标 | 🟡中等 | 新增中断时长统计 |
| E3-5 | 突发事件处理成功率 | 需要统计处理成功率 | 缺少该指标 | 🟡中等 | 新增成功率统计 |
| E3-6 | 事件注入机制 | 需要在固定时刻注入突发事件 | 已实现手动注入 | 🟢轻微 | 保持现有实现 |

#### 2.2.4 实验四相关差异

| 编号 | 差异项 | 实验方案明确要求 | 当前实现状态 | 影响程度 | 修复建议 |
|-----|-------|----------------|-------------|---------|---------|
| E4-1 | 版本A:纯C-CNP | 需要纯C-CNP基线 | 已实现 | 🟢轻微 | 保持现有实现 |
| E4-2 | 版本B:C-CNP+定向广播 | 需要支持模块开关 | 缺少模块开关机制 | 🔴严重 | 实现模块化配置 |
| E4-3 | 版本C:+多因子效用 | 需要支持模块开关 | 缺少模块开关机制 | 🔴严重 | 实现模块化配置 |
| E4-4 | 版本D:完整MFU-ACNP | 需要完整版本 | 已实现 | 🟢轻微 | 保持现有实现 |

***

## 第三部分：架构设计（基于实验方案要求）

### 3.1 架构设计原则

1. **严格遵循原则**：所有设计以实验方案明确要求为准
2. **指标驱动原则**：架构设计以支持实验指标采集为核心
3. **模块化原则**：支持消融实验的模块开关
4. **可测试原则**：每个模块可独立测试

### 3.2 系统层次架构

```
┌─────────────────────────────────────────────────────────────────────────┐
│                          实验执行层                                       │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐ │
│  │  实验一执行器  │  │  实验二执行器  │  │  实验三执行器  │  │  实验四执行器  │ │
│  └──────────────┘  └──────────────┘  └──────────────┘  └──────────────┘ │
└─────────────────────────────────────────────────────────────────────────┘
                                    ↓
┌─────────────────────────────────────────────────────────────────────────┐
│                          指标采集层                                       │
│  ┌──────────────────────────────────────────────────────────────────┐   │
│  │                     MetricsCollector                              │   │
│  │  采集实验方案明确要求的所有指标                                     │   │
│  └──────────────────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────────────┘
                                    ↓
┌─────────────────────────────────────────────────────────────────────────┐
│                          调度器层                                         │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐    │
│  │ MFU-ACNP    │  │   C-CNP     │  │    DCTA      │  │   Greedy    │    │
│  │ Scheduler   │  │  Scheduler  │  │  Scheduler  │  │  Scheduler  │    │
│  └─────────────┘  └─────────────┘  └─────────────┘  └─────────────┘    │
│                                                                         │
│  ┌─────────────────────────────────────────────────────────────────┐   │
│  │              模块化配置（支持消融实验）                            │   │
│  │  - 定向广播模块开关                                              │   │
│  │  - 多因子效用模块开关                                            │   │
│  │  - 局部重谈判模块开关                                            │   │
│  └─────────────────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────────────┘
                                    ↓
┌─────────────────────────────────────────────────────────────────────────┐
│                          仿真层                                           │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐ │
│  │  Environment │  │   FireModel  │  │   UAVModel   │  │  EventEngine │ │
│  └──────────────┘  └──────────────┘  └──────────────┘  └──────────────┘ │
└─────────────────────────────────────────────────────────────────────────┘
                                    ↓
┌─────────────────────────────────────────────────────────────────────────┐
│                          可视化层                                         │
│  ┌──────────────────────────────────────────────────────────────────┐   │
│  │                     Visualizer                                    │   │
│  │  生成实验方案明确要求的所有图表                                     │   │
│  └──────────────────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────────────┘
```

***

## 第四部分：核心指标采集接口

### 4.1 实验一指标接口

```python
from abc import ABC, abstractmethod
from typing import Dict, List
from dataclasses import dataclass


@dataclass
class ExperimentOneMetrics:
    total_communication: int
    per_task_communication: float
    communication_reduction_rate: float
    task_assignment_success_rate: float


class IExperimentOneCollector(ABC):
    @abstractmethod
    def collect_metrics(self, scheduler, uavs, fires) -> ExperimentOneMetrics:
        pass
```

### 4.2 实验二指标接口

```python
@dataclass
class ExperimentTwoMetrics:
    makespan: float
    total_fire_loss: float
    fire_control_success_rate: float
    average_response_time: float
    task_matching_accuracy: float


class IExperimentTwoCollector(ABC):
    @abstractmethod
    def collect_metrics(self, simulation_result) -> ExperimentTwoMetrics:
        pass
```

### 4.3 实验三指标接口

```python
@dataclass
class ExperimentThreeMetrics:
    event_response_delay: float
    task_recovery_time: float
    communication_peak: int
    task_interruption_duration: float
    event_handling_success_rate: float


class IExperimentThreeCollector(ABC):
    @abstractmethod
    def collect_metrics(self, event_result) -> ExperimentThreeMetrics:
        pass
```

### 4.4 实验四指标接口

```python
@dataclass
class ExperimentFourMetrics:
    communication_overhead: int
    makespan: float
    total_fire_loss: float
    dynamic_event_success_rate: float
    task_recovery_time: float


class IExperimentFourCollector(ABC):
    @abstractmethod
    def collect_metrics(self, version: str, simulation_result) -> ExperimentFourMetrics:
        pass
```

***

## 第五部分：消融实验模块配置

### 5.1 模块开关配置

```python
from dataclasses import dataclass


@dataclass
class ModuleConfig:
    enable_targeted_broadcast: bool = True
    enable_multi_factor_utility: bool = True
    enable_local_renegotiation: bool = True


ABLATION_VERSIONS = {
    'A': ModuleConfig(
        enable_targeted_broadcast=False,
        enable_multi_factor_utility=False,
        enable_local_renegotiation=False
    ),
    'B': ModuleConfig(
        enable_targeted_broadcast=True,
        enable_multi_factor_utility=False,
        enable_local_renegotiation=False
    ),
    'C': ModuleConfig(
        enable_targeted_broadcast=True,
        enable_multi_factor_utility=True,
        enable_local_renegotiation=False
    ),
    'D': ModuleConfig(
        enable_targeted_broadcast=True,
        enable_multi_factor_utility=True,
        enable_local_renegotiation=True
    )
}
```

***

## 第六部分：图表生成接口

### 6.1 实验一图表生成器

```python
from abc import ABC, abstractmethod


class IExperimentOneVisualizer(ABC):
    @abstractmethod
    def plot_total_communication_vs_scale(self, results: Dict) -> str:
        """折线图：总通信次数 vs 无人机规模"""
        pass
    
    @abstractmethod
    def plot_per_task_communication_vs_scale(self, results: Dict) -> str:
        """折线图：单任务平均通信量 vs 无人机规模"""
        pass
    
    @abstractmethod
    def plot_communication_comparison_bar(self, results: Dict) -> str:
        """柱状图：不同算法的平均通信开销对比"""
        pass
    
    @abstractmethod
    def plot_assignment_success_rate(self, results: Dict) -> str:
        """补充图：任务分配成功率对比图"""
        pass
```

### 6.2 实验二图表生成器

```python
class IExperimentTwoVisualizer(ABC):
    @abstractmethod
    def plot_makespan_comparison(self, results: Dict) -> str:
        """柱状图：不同算法的 Makespan 对比"""
        pass
    
    @abstractmethod
    def plot_fire_loss_comparison(self, results: Dict) -> str:
        """柱状图：火灾总损失度对比"""
        pass
    
    @abstractmethod
    def plot_fire_evolution_curve(self, results: Dict) -> str:
        """折线图或箱线图：火势随时间变化曲线"""
        pass
    
    @abstractmethod
    def plot_task_assignment_diagram(self, results: Dict) -> str:
        """任务分配结果示意图"""
        pass
```

### 6.3 实验三图表生成器

```python
class IExperimentThreeVisualizer(ABC):
    @abstractmethod
    def plot_communication_time_series(self, results: Dict) -> str:
        """时间序列图：通信开销随时间变化曲线"""
        pass
    
    @abstractmethod
    def plot_recovery_time_series(self, results: Dict) -> str:
        """时间序列图：任务恢复状态随时间变化曲线"""
        pass
    
    @abstractmethod
    def plot_response_delay_comparison(self, results: Dict) -> str:
        """柱状图：事件响应延迟对比"""
        pass
    
    @abstractmethod
    def plot_renegotiation_flowchart(self, results: Dict) -> str:
        """案例流程图：突发事件触发后的局部重谈判过程"""
        pass
```

### 6.4 实验四图表生成器

```python
class IExperimentFourVisualizer(ABC):
    @abstractmethod
    def plot_communication_ablation(self, results: Dict) -> str:
        """分组柱状图：不同模块版本的通信开销对比"""
        pass
    
    @abstractmethod
    def plot_makespan_ablation(self, results: Dict) -> str:
        """分组柱状图：不同模块版本的 Makespan 对比"""
        pass
    
    @abstractmethod
    def plot_event_success_ablation(self, results: Dict) -> str:
        """分组柱状图：动态事件处理成功率对比"""
        pass
    
    @abstractmethod
    def plot_stacked_ablation(self, results: Dict) -> str:
        """堆叠或递进式消融图"""
        pass
```

***

## 第七部分：文件结构设计

```
AUas/
├── src/
│   ├── core/                          # 核心模块
│   │   ├── __init__.py
│   │   ├── environment.py
│   │   ├── uav.py
│   │   ├── fire.py
│   │   └── grid_map.py
│   │
│   ├── scheduler/                     # 调度器模块
│   │   ├── __init__.py
│   │   ├── base.py
│   │   ├── mfu_acnp_scheduler.py
│   │   ├── ccnp_scheduler.py
│   │   ├── dca_scheduler.py
│   │   └── greedy_scheduler.py
│   │
│   ├── metrics/                       # 指标采集模块
│   │   ├── __init__.py
│   │   ├── interfaces.py              # 指标采集接口
│   │   ├── experiment_one_collector.py
│   │   ├── experiment_two_collector.py
│   │   ├── experiment_three_collector.py
│   │   └── experiment_four_collector.py
│   │
│   ├── visualization/                 # 可视化模块
│   │   ├── __init__.py
│   │   ├── interfaces.py              # 图表生成接口
│   │   ├── experiment_one_visualizer.py
│   │   ├── experiment_two_visualizer.py
│   │   ├── experiment_three_visualizer.py
│   │   └── experiment_four_visualizer.py
│   │
│   └── experiment/                    # 实验执行模块
│       ├── __init__.py
│       ├── experiment_one.py
│       ├── experiment_two.py
│       ├── experiment_three.py
│       └── experiment_four.py
│
├── experiments/                       # 实验脚本
│   ├── run_experiment_one.py
│   ├── run_experiment_two.py
│   ├── run_experiment_three.py
│   └── run_experiment_four.py
│
├── tests/                             # 测试模块
│   ├── test_metrics/
│   └── test_experiments/
│
├── output/                            # 输出目录
│   ├── results/
│   └── figures/
│
└── docs/
    ├── 实验方案.md
    └── ARCHITECTURE_DESIGN.md
```

***

## 第八部分：实施优先级

### 8.1 P0优先级（严重差异，必须修复）

| 编号 | 差异项 | 修复任务 |
|-----|-------|---------|
| E2-2 | 火灾总损失度计算 | 实现损失度计算模块 |
| E2-5 | 任务匹配准确率统计 | 实现匹配准确率统计 |
| E3-1 | 事件响应延迟测量 | 实现延迟测量模块 |
| E3-2 | 任务恢复时间统计 | 实现恢复时间统计 |
| E4-2 | 模块开关机制 | 实现模块化配置支持版本B |
| E4-3 | 模块开关机制 | 实现模块化配置支持版本C |

### 8.2 P1优先级（中等差异，需要完善）

| 编号 | 差异项 | 修复任务 |
|-----|-------|---------|
| E1-3 | 通信开销降低率 | 添加降低率计算 |
| E1-4 | 任务分配成功率 | 添加成功率统计 |
| E2-1 | Makespan测量 | 完善时间记录 |
| E2-3 | 火点控制成功率 | 添加成功率统计 |
| E2-4 | 平均响应时间 | 添加响应时间统计 |
| E2-6 | 火势演化曲线 | 增强数据记录 |
| E3-3 | 通信峰值检测 | 实现峰值检测 |
| E3-4 | 任务中断时长 | 新增中断时长统计 |
| E3-5 | 突发事件处理成功率 | 新增成功率统计 |

***

## 第九部分：总结

### 9.1 修正说明

本文档已严格按照《实验方案.md》的明确要求进行修订，删除了以下过度添加的内容：

1. **删除了未在实验方案中明确要求的算法细节**
   - 删除了关于"低风险火点广播给轻型机"的推断
   - 删除了关于"联盟组建机制"的扩展设计

2. **删除了未在实验方案中明确要求的指标**
   - 只保留实验方案明确列出的指标
   - 删除了自行添加的额外统计量

3. **简化了架构设计**
   - 只保留支持实验方案要求所需的核心模块
   - 删除了过度设计的组件

### 9.2 差异统计

| 类别 | 数量 |
|-----|------|
| 严重差异 | 6 |
| 中等差异 | 8 |
| 轻微差异 | 4 |
| **总计** | **18** |

### 9.3 下一步行动

1. **立即行动**：实现P0优先级的6个严重差异修复
2. **后续完善**：实现P1优先级的9个中等差异修复
3. **测试验证**：确保所有指标采集符合实验方案要求

***

**文档版本**: V1.1（修订版）  
**修订日期**: 2026-04-16  
**修订说明**: 严格基于实验方案文档要求，删除过度添加的内容
