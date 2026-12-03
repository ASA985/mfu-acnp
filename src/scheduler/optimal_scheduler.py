from typing import List, Dict, Tuple
from .base import BaseScheduler
from ..environment import Environment
from ..fire import Fire, FireRiskLevel
from ..uav import UAV, UAVType, UAVStatus


def _hungarian(cost: List[List[float]]) -> Tuple[List[int], float]:
    """标准匈牙利算法（要求行数 <= 列数）。

    返回 (assignment, min_cost)，其中 assignment[col] = row，且每行至多匹配一次。
    """
    n = len(cost)
    m = len(cost[0])
    u = [0.0] * (n + 1)
    v = [0.0] * (m + 1)
    p = [0] * (m + 1)
    way = [0] * (m + 1)

    for i in range(1, n + 1):
        p[0] = i
        j0 = 0
        minv = [float('inf')] * (m + 1)
        used = [False] * (m + 1)
        while True:
            used[j0] = True
            i0 = p[j0]
            delta = float('inf')
            j1 = 0
            for j in range(1, m + 1):
                if not used[j]:
                    cur = cost[i0 - 1][j - 1] - u[i0] - v[j]
                    if cur < minv[j]:
                        minv[j] = cur
                        way[j] = j0
                    if minv[j] < delta:
                        delta = minv[j]
                        j1 = j
            for j in range(m + 1):
                if used[j]:
                    u[p[j]] += delta
                    v[j] -= delta
                else:
                    minv[j] -= delta
            j0 = j1
            if p[j0] == 0:
                break
        while True:
            j1 = way[j0]
            p[j0] = p[j1]
            j0 = j1
            if j0 == 0:
                break

    assignment = [-1] * m
    for j in range(1, m + 1):
        if p[j] != 0:
            assignment[j - 1] = p[j] - 1
    return assignment, -v[0]


def solve_assignment(cost: List[List[float]]) -> Tuple[List[int], float]:
    """求解矩形分配：cost 为 UAV×Fire，返回 fire -> uav。"""
    n = len(cost)        # UAV 数
    m = len(cost[0])     # 火点数
    if n <= m:
        # 行=UAV <= 列=火点：assignment[fire] = uav
        return _hungarian(cost)

    # 行数多于列数时转置：行=火点 <= 列=UAV，assignment[uav] = fire。
    transposed = [[cost[i][j] for i in range(n)] for j in range(m)]
    assignment, total = _hungarian(transposed)
    result = [-1] * m
    for uav_idx, fire_idx in enumerate(assignment):
        if fire_idx != -1:
            result[fire_idx] = uav_idx
    return result, total


class OptimalScheduler(BaseScheduler):
    """小规模实例的集中式最优分配（线性化代价，单轮一对一）。

    仅用于验证 MFU-ACNP 与最优解的差距，不用于大规模场景。
    """

    RISK_VALUE = {
        FireRiskLevel.LOW: 1.0,
        FireRiskLevel.MEDIUM: 2.0,
        FireRiskLevel.HIGH: 3.0,
    }

    TYPE_COMPATIBILITY = {
        FireRiskLevel.HIGH: {UAVType.HEAVY: 1.0, UAVType.MEDIUM: 0.6, UAVType.LIGHT: 0.2},
        FireRiskLevel.MEDIUM: {UAVType.HEAVY: 0.6, UAVType.MEDIUM: 1.0, UAVType.LIGHT: 0.7},
        FireRiskLevel.LOW: {UAVType.HEAVY: 0.3, UAVType.MEDIUM: 0.6, UAVType.LIGHT: 1.0},
    }

    def __init__(self, env: Environment, max_iterations: int = 10):
        super().__init__(env, max_iterations)
        self.grid_map = env.grid_map

    TYPE_RANK = {UAVType.LIGHT: 1, UAVType.MEDIUM: 2, UAVType.HEAVY: 3}
    RISK_RANK = {FireRiskLevel.LOW: 1, FireRiskLevel.MEDIUM: 2, FireRiskLevel.HIGH: 3}

    def _cost(self, uav: UAV, fire: Fire) -> float:
        distance = self.grid_map.euclidean_distance(
            uav.position[0], uav.position[1], fire.position[0], fire.position[1])
        travel_time = distance / max(uav.speed, 1.0)

        type_rank = self.TYPE_RANK.get(uav.uav_type, 1)
        required_rank = self.RISK_RANK.get(fire.risk_level, 1)
        # 能力不足的分配视为不可行；能力过剩只加很小的惩罚。
        if type_rank < required_rank:
            return 1e6
        over_capability = type_rank - required_rank
        return travel_time + 2.0 * over_capability

    def assign_tasks(self, uavs: List[UAV], fires: List[Fire]) -> Dict[int, int]:
        active_fires = [f for f in fires if not f.is_extinguished]
        idle_uavs = [u for u in uavs if u.status == UAVStatus.IDLE and u.is_active]
        if not active_fires or not idle_uavs:
            return self.active_contracts

        cost = [[self._cost(uav, fire) for fire in active_fires] for uav in idle_uavs]
        assignment, _ = solve_assignment(cost)

        self.communication_count += len(idle_uavs) * len(active_fires)
        self.broadcast_count += 1

        for fire_idx, uav_idx in enumerate(assignment):
            if uav_idx < 0:
                continue
            uav = idle_uavs[uav_idx]
            fire = active_fires[fire_idx]
            uav.assign_target(fire.id, fire.position, self.env.current_time)
            fire.add_assigned_uav(uav.id)
            self.active_contracts[fire.id] = uav.id
            self.record_assignment(fire.id, uav.id)
            self.performance_metrics['tasks_assigned'] += 1
            self.contract_count += 1
            self.communication_count += 1

        return self.active_contracts

    def handle_event(self, event_type: str, event_data: Dict) -> bool:
        # 每步都会重新求解最优分配，无需专门的事件修复。
        return False
