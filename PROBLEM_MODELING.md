# 无人机森林火灾仿真系统问题描述与数学建模

**文档版本**: V1.0  
**更新日期**: 2024年  
**作者**: 无人机森林火灾仿真系统开发团队

---

## 目录

1. [问题描述](#一问题描述)
2. [森林场景数学建模](#二森林场景数学建模)
3. [火情实体数学建模](#三火情实体数学建模)
4. [异构无人机数学建模](#四异构无人机数学建模)
5. [仿真环境数学建模](#五仿真环境数学建模)
6. [调度优化目标量化](#六调度优化目标量化)
7. [约束条件数学表达](#七约束条件数学表达)

---

## 一、问题描述

### 1.1 问题背景

森林火灾是威胁生态环境和人类安全的重大自然灾害。传统的人工灭火方式存在响应速度慢、人员安全风险高等问题。随着无人机技术的快速发展，利用异构无人机集群进行森林火灾监测和灭火成为一种高效、安全的解决方案。

然而，在大规模异构无人机集群任务调度场景中，存在以下核心挑战：

1. **通信开销大**：传统契约网协议采用全局广播机制，通信复杂度为O(M×N)
2. **响应延迟高**：动态联盟算法的三阶段流程导致决策延迟累积
3. **匹配精度低**：未充分考虑无人机能力与火点风险的异构匹配

**注**：M=火点数(固定)，N=UAV数(随规模变化)

### 1.2 问题定义

**场景设定**：
- 仿真区域：1000m × 1000m 的平坦地形
- 火点数量：5-15个（实验可调）
- 无人机数量：10-150架（实验可调）

**输入**：
- 仿真区域 A ⊂ R²，大小为 1000 × 1000
- 火点集合 F = {f₁, f₂, ..., fₘ}，每个火点具有位置、风险等级、所需资源量等属性
- 无人机集合 U = {u₁, u₂, ..., uₙ}，每个无人机具有类型、位置、资源量等属性

**输出**：
- 任务分配方案 π: U → F ∪ {∅}

**目标**：
- 最小化通信开销
- 最小化任务完成时间（Makespan）
- 最大化任务分配成功率

---

## 二、场景数学建模

### 2.1 仿真区域定义

仿真区域为 1000m × 1000m 的平坦地形，无地形起伏。

**边界约束**：
```
0 ≤ x ≤ 1000, 0 ≤ y ≤ 1000
```

**代码实现** (`src/grid_map.py`):
```python
class GridMap:
    def __init__(self, width: float = 1000.0, height: float = 1000.0):
        self.width = width
        self.height = height
    
    def is_valid_position(self, x: float, y: float) -> bool:
        return 0 <= x <= self.width and 0 <= y <= self.height
```

### 2.2 距离度量

**欧氏距离**：
```
d_euc(p₁, p₂) = √[(x₂ - x₁)² + (y₂ - y₁)²]
```

**代码实现** (`src/grid_map.py`):
```python
def euclidean_distance(self, x1: float, y1: float, x2: float, y2: float) -> float:
    return np.sqrt((x2 - x1) ** 2 + (y2 - y1) ** 2)
```

---

## 三、火情实体数学建模

### 3.1 火点状态模型

#### 3.1.1 状态空间

火点状态集合：
```
Sf = {NOT_BURNING, BURNING, EXTINGUISHED}
```

其中：
- NOT_BURNING: 未燃烧
- BURNING: 燃烧中
- EXTINGUISHED: 已熄灭

**代码实现** (`src/fire.py`):
```python
class FireStatus(Enum):
    NOT_BURNING = "not_burning"
    BURNING = "burning"
    EXTINGUISHED = "extinguished"
    REIGNITED = "reignited"
```

### 3.2 火势强度模型

### 3.2 火势参数模型

#### 3.2.1 火势等级定义

根据火势规模分为三个等级，与无人机能力对应：

| 火势等级 | 风险等级 | 资源需求上限 | 蔓延速率 | 初始半径 |
|---------|---------|-------------|---------|---------|
| 小型火 | LOW(3) | 50 | 0.3 m/s | 10m |
| 中型火 | MEDIUM(5) | 100 | 0.5 m/s | 15m |
| 大型火 | HIGH(10) | 200 | 0.8 m/s | 20m |

**设计说明**：
- **资源需求**：最大需求值（50/100/200），实际在[1, 最大值]范围内随机
- **强度演化**：小型每秒+1，中型每秒+5，大型每秒+8

**代码实现** (`src/fire.py`):
```python
RISK_LEVELS = {
    3:  {'resources_max': 50,  'spread_rate': 0.3, 'radius': 10, 'intensity_growth': 1.0},
    5:  {'resources_max': 100, 'spread_rate': 0.5, 'radius': 15, 'intensity_growth': 5.0},
    10: {'resources_max': 200, 'spread_rate': 0.8, 'radius': 20, 'intensity_growth': 8.0}
}

def __init__(self, x: float, y: float, risk_level: int = 3, fire_id: Optional[int] = None):
    self.risk_level = risk_level
    config = self.RISK_LEVELS[risk_level]
    # 资源需求在[1, 最大值]范围内随机
    self.required_resources = random.randint(1, config['resources_max'])
    self.spread_rate = config['spread_rate']
    self.radius = config['radius']
    self.intensity_growth = config['intensity_growth']
    # 强度在等级对应范围内随机
    if risk_level == 3:
        self.intensity = random.uniform(1.0, 2.0)   # 小型火
    elif risk_level == 5:
        self.intensity = random.uniform(2.0, 4.0)   # 中型火
    else:
        self.intensity = random.uniform(4.0, 6.0)   # 大型火
```

#### 3.2.2 强度演化模型

每时间步火势强度增加：

| 火势等级 | 强度增量/秒 |
|---------|-----------|
| 小型火 | +1.0 |
| 中型火 | +5.0 |
| 大型火 | +8.0 |

演化公式：
```
I(t+1) = I(t) + I_growth × Δt
```

**代码实现** (`src/fire.py`):
```python
def intensify(self, dt: float = 1.0):
    self.intensity += self.intensity_growth * dt
```

#### 3.2.3 蔓延���型

蔓延公式：
```
R(t+1) = R(t) + v_s × Δt
```

**代码实现** (`src/fire.py`):
```python
def spread(self, dt: float = 1.0):
    self.radius += self.spread_rate * dt
```

### 3.3 灭火进度模型

灭火进度计算：
```
φ(f) = Q_received / Q_required
```

灭火成功条件：
```
φ(f) ≥ 1.0 ⇒ 火点熄灭
```

**代码实现** (`src/fire.py`):
```python
def extinguish(self, amount: float) -> bool:
    self.resources_received += amount
    if self.resources_received >= self.required_resources:
        self.status = FireStatus.EXTINGUISHED
        self.is_extinguished = True
        return True
    return False
```

---

## 四、异构无人机数学建模

### 4.1 无人机类型模型

#### 4.1.1 类型定义

```
Tu = {LIGHT, MEDIUM, HEAVY}
```

**代码实现** (`src/uav.py`):
```python
class UAVType(Enum):
    LIGHT = "light"
    MEDIUM = "medium"
    HEAVY = "heavy"
```

#### 4.1.2 类型参数矩阵

| 类型 | 速度 v (m/s) | 压制力 η | 容量 C | 航程 Rmax (m) |
|------|-------------|----------|--------|---------------|
| LIGHT | 25 | 0.5 | 50 | 200 |
| MEDIUM | 18 | 1.0 | 100 | 300 |
| HEAVY | 12 | 1.5 | 200 | 400 |

**设计说明**：
- **LIGHT（小型）**：速度快(25m/s)，压制力弱(0.5)，容量小(50)，适合低风险小火
- **MEDIUM（中型）**：速度中等(18m/s)，压制力中等(1.0)，容量适中(100)，适合中风险火
- **HEAVY（大型）**：速度慢(12m/s)，压制力强(1.5)，容量大(200)，适合高风险大火

**代码实现** (`src/uav.py`):
```python
TYPE_PARAMS = {
    UAVType.LIGHT: {
        'speed': 25,
        'efficiency': 0.5,
        'capacity': 50,
        'range': 200
    },
    UAVType.MEDIUM: {
        'speed': 18,
        'efficiency': 1.0,
        'capacity': 100,
        'range': 300
    },
    UAVType.HEAVY: {
        'speed': 12,
        'efficiency': 1.5,
        'capacity': 200,
        'range': 400
    }
}
```

### 4.2 运动学模型

#### 4.2.1 位置更新

```
p(t+1) = p(t) + min((ptarget - p(t)) / ||ptarget - p(t)|| × v × Δt, ptarget - p(t))
```

**代码实现** (`src/uav.py`):
```python
def move_towards(self, target_x: float, target_y: float, dt: float = 1.0) -> bool:
    if self.status == UAVStatus.EXTINGUISHING:
        return False
        
    current_x, current_y = self.position
    distance = np.sqrt((target_x - current_x)**2 + (target_y - current_y)**2)
    
    max_move = self.speed * dt
    
    if distance <= max_move:
        self.position = (round(target_x, 2), round(target_y, 2))
        self.distance_traveled += distance
        return True
    else:
        ratio = max_move / distance
        new_x = current_x + (target_x - current_x) * ratio
        new_y = current_y + (target_y - current_y) * ratio
        self.position = (round(new_x, 2), round(new_y, 2))
        self.distance_traveled += max_move
        return False
```

#### 4.2.2 飞行时间估算

```
Tflight(u, f) = deuc(pu, pf) / vu
```

### 4.3 状态模型

#### 4.3.1 状态空间

```
Su = {SI, SM, SE, SR}
```

其中：
- SI: 空闲 (IDLE)
- SM: 前往目标 (MOVING_TO_TARGET)
- SE: 灭火中 (EXTINGUISHING)
- SR: 返回基地 (RETURNING)

**代码实现** (`src/uav.py`):
```python
class UAVStatus(Enum):
    IDLE = "idle"
    MOVING_TO_TARGET = "moving_to_target"
    EXTINGUISHING = "extinguishing"
    RETURNING = "returning"
```

#### 4.3.2 状态转移图

```
IDLE → MOVING_TO_TARGET → EXTINGUISHING → RETURNING → IDLE
  ↑                                                        ↓
  └────────────────────────────────────────────────────────┘
```

### 4.4 资源模型

#### 4.4.1 资源容量

```
Qu(u, r) ∈ [0, Cu], ∀r ∈ R
```

**代码实现** (`src/uav.py`):
```python
def __init__(self, ...):
    self.current_resources = {res: self.capacity for res in self.RESOURCE_TYPES}
```

#### 4.4.2 资源消耗

灭火时资源消耗：
```
Qu(u, r, t+1) = Qu(u, r, t) - min(Qu(u, r, t), Qreq(f, r) - Qrec(f, r))
```

**代码实现** (`src/uav.py`):
```python
def extinguish_fire(self, fire) -> Tuple[bool, str]:
    required = fire.get_required_resources()
    
    for resource_type, amount in required.items():
        if amount > 0 and self.current_resources.get(resource_type, 0) > 0:
            available = self.current_resources[resource_type]
            to_use = min(amount, available)
            
            fire.extinguish(resource_type, to_use * self.efficiency)
            self.current_resources[resource_type] -= to_use
```

#### 4.4.3 资源补充

返回基地时资源补充：
```
Qu(u, r) = Cu, ∀r ∈ R
```

**代码实现** (`src/uav.py`):
```python
def refill_resources(self):
    for res in self.RESOURCE_TYPES:
        self.current_resources[res] = self.capacity
```

### 4.5 能力匹配模型

#### 4.5.1 能力等级映射

| 无人机类型 | 能力等级 κ(u) |
|-----------|--------------|
| LIGHT | 1 |
| MEDIUM | 2 |
| HEAVY | 3 |

#### 4.5.2 风险需求映射

| 风险等级 | 需求等级 ρ(f) |
|---------|--------------|
| 3 (低) | 1 |
| 5 (中) | 2 |
| 10 (高) | 3 |

#### 4.5.3 匹配度计算

| 条件 | 匹配度 M(u, f) |
|------|---------------|
| κ(u) = ρ(f) | 1.0 |
| κ(u) > ρ(f) | 0.8 |
| κ(u) < ρ(f) | 0.3 |

**代码实现** (`src/dynamic_coalition_scheduler.py` 和 `src/mfu_acnp_scheduler.py`):
```python
def _calculate_capability_match(self, uav: UAV, fire: Fire) -> float:
    type_capability = {
        UAVType.LIGHT: 1,
        UAVType.MEDIUM: 2,
        UAVType.HEAVY: 3
    }
    
    risk_requirement = {
        3: 1,
        5: 2,
        10: 3
    }
    
    uav_capability = type_capability.get(uav.uav_type, 1)
    required_capability = risk_requirement.get(fire.risk_level, 2)
    
    if uav_capability == required_capability:
        return 1.0
    elif uav_capability > required_capability:
        return 0.8
    else:
        return 0.3
```

---

## 五、仿真环境数学建模

### 5.1 时间模型

#### 5.1.1 离散时间推进

```
t(k+1) = t(k) + Δt
```

其中 Δt 为时间步长。

**代码实现** (`src/environment.py`):
```python
def __init__(self, width: float = 1000.0, height: float = 1000.0, grid_size: float = 10.0):
    self.current_time = 0
    self.time_step = 1

def step(self):
    self.current_time += self.time_step
    
    for fire in self.fires.values():
        fire.update(self.current_time, self.weather)
        
    for uav in self.uavs.values():
        uav.update(self.current_time)
        
    self._record_state()
```

#### 5.1.2 仿真循环

```
∀t ∈ {0, 1, 2, ..., Tmax}: Update(F) → Update(U) → Schedule()
```
def _intensify(self, weather: Optional[Dict] = None):
    temperature = weather.get('temperature', 25.0)
    humidity = weather.get('humidity', 50.0)
    
    temp_factor = max(0.5, (temperature - 20) / 10)
    humidity_factor = max(0.5, (100 - humidity) / 50)
    
    self.intensity = min(
        self.initial_intensity * 2,
        self.intensity * (1 + 0.01 * temp_factor * humidity_factor)
    )
```

### 5.3 统计模型

#### 5.3.1 系统状态向量

```
X(t) = (Nf^active(t), Nf^ext(t), Nu^idle(t), Nu^busy(t))ᵀ
```

#### 5.3.2 性能指标

**代码实现** (`src/environment.py`):
```python
def get_statistics(self) -> Dict:
    total_fires = len(self.fires)
    active_fires = len(self.get_active_fires())
    extinguished_fires = sum(1 for f in self.fires.values() if f.status == 'extinguished')
    
    total_uavs = len(self.uavs)
    available_uavs = len(self.get_available_uavs())
    busy_uavs = total_uavs - available_uavs
    
    return {
        'time': self.current_time,
        'total_fires': total_fires,
        'active_fires': active_fires,
        'extinguished_fires': extinguished_fires,
        'total_uavs': total_uavs,
        'available_uavs': available_uavs,
        'busy_uavs': busy_uavs
    }
```

---

## 六、调度优化目标量化

### 6.1 通信开销最小化

#### 6.1.1 通信复杂度

```
Ccomm(π) = Σf∈F Σu∈U cbroadcast(f, u) + cbid(u, f) + ccontract(f, u)
```

#### 6.1.2 各算法通信复杂度

| 算法 | 通信复杂度 | 通信量公式 | 说明 |
|------|-----------|-----------|---------|------|
| D-Greedy | O(M) | M | 无广播，直接分配 |
| C-CNP | O(M×N) | M × N + M | 全局广播 |
| DCTA | O(k×M×N) | k × M × N | 多轮协商 |
| MFU-ACNP | O(M×K) | M × K | 定向广播 |

**说明**：M=火点数(固定)，N=UAV数(随规模)，K=候选集大小(K << N)

#### 6.1.3 MFU-ACNP定向广播优化

**代码实现** (`src/mfu_acnp_scheduler.py`):
```python
def _get_target_uavs(self, risk_level: int, available_uavs: List[UAV]) -> List[UAV]:
    if risk_level == 10:  # 高风险
        return [u for u in available_uavs if u.uav_type == UAVType.HEAVY]
    else:  # 中/低风险
        return [u for u in available_uavs 
                if u.uav_type in [UAVType.MEDIUM, UAVType.LIGHT]]
```

### 6.2 MFU-ACNP多因子效用函数

#### 6.2.1 效用函数

```
U(u, f) = α × S(u, f) + β × K(u, f) + γ × D(u, f)
```

其中：
- S(u, f): 适用性因子
- K(u, f): 抗性因子
- D(u, f): 距离因子

#### 6.2.2 权重配置

| 风险等级 | α | β | γ |
|---------|---|---|---|
| 高(10) | 0.5 | 0.4 | 0.1 |
| 中(5) | 0.3 | 0.3 | 0.4 |
| 低(3) | 0.2 | 0.2 | 0.6 |

**代码实现** (`src/mfu_acnp_scheduler.py`):
```python
WEIGHT_CONFIG = {
10: {'alpha': 0.5, 'beta': 0.4, 'gamma': 0.1},  # 高风险：注重能力匹配
        5: {'alpha': 0.3, 'beta': 0.3, 'gamma': 0.4},   # 中风险：平衡
        3: {'alpha': 0.2, 'beta': 0.2, 'gamma': 0.6}    # 低风险：注重距离
}
```

### 6.3 DCTA决策延迟模型

#### 6.3.1 三阶段时间惩罚

| 阶段 | 时间惩罚 |
|------|---------|
| 领导者选举 | 0.3s |
| 每轮协商 | 0.2s |
| 联盟形成 | 0.1s |

#### 6.3.2 总决策延迟

```
Tdecision^DCTA = 0.3 + k × 0.2 + 0.1 (秒)
```

其中 k 为协商轮数（默认为3）。

**代码实现** (`src/dynamic_coalition_scheduler.py`):
```python
PENALTY_ELECTION = 0.3
PENALTY_BIDDING_ROUND = 0.2
PENALTY_COALITION = 0.1
MAX_NEGOTIATION_ROUNDS = 3
```

---

## 七、约束条件数学表达

### 7.1 空间约束

#### 7.1.1 边界约束

```
pu ∈ A, ∀u ∈ U
pf ∈ A, ∀f ∈ F
```

**代码实现** (`src/grid_map.py`):
```python
def is_valid_position(self, x: float, y: float) -> bool:
    return 0 <= x <= self.width and 0 <= y <= self.height
```

#### 7.1.2 航程约束

```
dtotal(u) ≤ Rmax(u), ∀u ∈ U
```

**代码实现** (`src/uav.py`):
```python
self.max_range = params['range']  # 从TYPE_PARAMS获取
```

### 7.2 资源约束

#### 7.2.1 容量约束

```
Qu(u, r) ≤ Cu, ∀u ∈ U, r ∈ R
```

**代码实现** (`src/uav.py`):
```python
self.capacity = params['capacity']
self.current_resources = {res: self.capacity for res in self.RESOURCE_TYPES}
```

### 7.3 任务约束

#### 7.3.1 一对一分配约束

```
Σf∈F xuf ≤ 1, ∀u ∈ U
```

其中 xuf ∈ {0, 1} 表示无人机 u 是否分配给火点 f。

**代码实现** (`src/schedulers.py`):
```python
assigned_uavs = set()
# 每次分配后添加到已分配集合
assigned_uavs.add(best_uav_idx)
```

### 7.4 能力约束

#### 7.4.1 类型匹配约束

高风险火点优先分配重型无人机。

**代码实现** (`src/mfu_acnp_scheduler.py`):
```python
def _get_target_uavs(self, risk_level: int, available_uavs: List[UAV]) -> List[UAV]:
    if risk_level == 10:  # 高风险
        return [u for u in available_uavs if u.uav_type == UAVType.HEAVY]
```

### 7.5 状态约束

#### 7.5.1 空闲状态约束

```
xuf = 0, if Su ≠ SI
```

**代码实现** (`src/environment.py`):
```python
def get_available_uavs(self) -> List[Any]:
    from .uav import UAVStatus
    return [uav for uav in self.uavs.values() if uav.status == UAVStatus.IDLE]
```

#### 7.5.2 燃烧状态约束

```
xuf = 0, if Sf ≠ SB
```

**代码实现** (`src/environment.py`):
```python
def get_active_fires(self) -> List[Any]:
    from .fire import FireStatus
    return [fire for fire in self.fires.values() if fire.status == FireStatus.BURNING]
```

### 7.6 约束汇总

| 约束类型 | 数学表达 | 代码实现位置 |
|---------|---------|-------------|
| 边界约束 | p ∈ A | grid_map.py: is_valid_position() |
| 航程约束 | d ≤ Rmax | uav.py: max_range |
| 容量约束 | Q ≤ C | uav.py: capacity |
| 分配约束 | Σf xuf ≤ 1 | schedulers.py: assigned_uavs |
| 能力约束 | κ ≥ ρ - δ | mfu_acnp_scheduler.py: _get_target_uavs() |
| 状态约束 | Su = SI, Sf = SB | environment.py: get_available_uavs(), get_active_fires() |

---

## 附录

### A. 符号表

| 符号 | 含义 | 单位 |
|------|------|------|
| A | 仿真区域 | m² |
| F | 火点集合 | - |
| U | 无人机集合 | - |
| rf | 火点风险等级 | - |
| I | 火势强度 | - |
| vu | 无人机速度 | m/s |
| ηu | 无人机效率 | - |
| Cu | 无人机容量 | L |
| d | 距离 | m |
| T | 时间 | s | |

### B. 参数配置

| 参数 | 值 | 说明 |
|------|-----|------|
| 区域大小 | 1000 × 1000 m | 仿真区域尺寸 |
| Δt | 1 s | 时间步长 |
| k | 3 | DCTA协商轮数 |
| Tmax^response | 300 s | 最大响应时间 |

### C. 代码文件对照

| 模块 | 文件路径 | 主要类/函数 |
|------|---------|------------|
| 网格地图 | src/grid_map.py | GridMap |
| 火点 | src/fire.py | Fire, FireStatus |
| 无人机 | src/uav.py | UAV, UAVType, UAVStatus |
| 环境 | src/environment.py | Environment |
| D-Greedy/C-CNP | src/schedulers.py | GreedyScheduler, CCNPScheduler |
| DCTA | src/dynamic_coalition_scheduler.py | DynamicCoalitionScheduler |
| MFU-ACNP | src/mfu_acnp_scheduler.py | MFU_ACNPScheduler |

---

**文档完成日期**: 2024年  
**文档版本**: V1.0  
**开发团队**: 无人机森林火灾仿真系统开发团队
