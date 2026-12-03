from typing import List, Dict, Tuple
from .base import BaseScheduler
from ..environment import Environment
from ..fire import Fire, FireRiskLevel
from ..uav import UAV, UAVType, UAVStatus


class GreedyRiskCapabilityScheduler(BaseScheduler):
    """风险+能力感知的贪心基线（无协商）。

    该基线用于区分“分配准则”与“协商协议”的贡献：它使用与 MFU-ACNP 相同的
    风险→类型兼容性与能力覆盖信息，但以单步贪心方式分配，不进行投标/广播/
    局部修复。每个火点按风险降序处理，从空闲 UAV 中贪心选择得分最高者，
    直到累计容量覆盖剩余需求；每次分配计 2 条消息（与 Greedy 一致）。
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

    def _score(self, uav: UAV, fire: Fire) -> float:
        compatibility = self.TYPE_COMPATIBILITY.get(fire.risk_level, {}).get(uav.uav_type, 0.0)
        distance = self.grid_map.euclidean_distance(
            uav.position[0], uav.position[1], fire.position[0], fire.position[1])
        distance_score = 1.0 / (1.0 + distance / max(uav.max_range, 1.0))
        required = max(fire.get_required_resources(), 1.0)
        coverage = min(1.0, uav.capacity / required)
        risk_score = self.RISK_VALUE.get(fire.risk_level, 1.0) / 3.0
        return 0.4 * compatibility + 0.2 * coverage + 0.2 * distance_score + 0.2 * risk_score

    def assign_tasks(self, uavs: List[UAV], fires: List[Fire]) -> Dict[int, int]:
        active_fires = [f for f in fires if not f.is_extinguished]
        idle_uavs = [u for u in uavs if u.status == UAVStatus.IDLE and u.is_active]
        if not active_fires or not idle_uavs:
            return self.active_contracts

        ordered = sorted(active_fires,
                         key=lambda f: self.RISK_VALUE.get(f.risk_level, 1.0), reverse=True)
        available = set(u.id for u in idle_uavs)

        for fire in ordered:
            required = max(fire.get_required_resources(), 0.0)
            supplied = 0.0
            while available and supplied < required:
                best_uav = None
                best_score = -1.0
                for uav in idle_uavs:
                    if uav.id not in available:
                        continue
                    score = self._score(uav, fire)
                    if score > best_score:
                        best_score = score
                        best_uav = uav
                if best_uav is None:
                    break
                available.discard(best_uav.id)
                best_uav.assign_target(fire.id, fire.position, self.env.current_time)
                fire.add_assigned_uav(best_uav.id)
                self.active_contracts[fire.id] = best_uav.id
                self.record_assignment(fire.id, best_uav.id)
                self.performance_metrics['tasks_assigned'] += 1
                self.contract_count += 1
                self.communication_count += 2
                supplied += max(best_uav.current_resources, 0.0)

        return self.active_contracts

    def handle_event(self, event_type: str, event_data: Dict) -> bool:
        return False
