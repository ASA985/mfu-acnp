from typing import List, Dict, Tuple
from .base import BaseScheduler
from ..environment import Environment
from ..fire import Fire, FireRiskLevel
from ..uav import UAV, UAVType, UAVStatus


class CBBAScheduler(BaseScheduler):
    """CBBA 基线（Consensus-Based Bundle Algorithm 的集中式复现）。

    由于仿真器在每一步集中调用调度器，这里实现“bundle 构建 + 共识消解”
    的等价过程：每个 UAV 先按边际收益构建 bundle，再通过多轮共识解决冲突。
    每轮每个火点最多分配一架 UAV，与 MFU-ACNP 的分配粒度保持一致。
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

    def __init__(self, env: Environment, max_iterations: int = 10,
                 consensus_rounds: int = 5, max_tasks_per_uav: int = 1):
        super().__init__(env, max_iterations)
        self.grid_map = env.grid_map
        self.consensus_rounds = consensus_rounds
        self.max_tasks_per_uav = max_tasks_per_uav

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

        # 广播阶段：每架 UAV 评估所有火点，通信量 O(MN)。
        self.communication_count += len(idle_uavs) * len(active_fires)
        self.broadcast_count += len(idle_uavs)

        bids: Dict[int, Dict[int, float]] = {u.id: {} for u in idle_uavs}
        for uav in idle_uavs:
            for fire in active_fires:
                score = self._score(uav, fire)
                if score > 0:
                    bids[uav.id][fire.id] = score

        bundles: Dict[int, List[int]] = {u.id: [] for u in idle_uavs}
        winners: Dict[int, Tuple[int, float]] = {}

        # 共识阶段：多轮消解冲突，确保每架 UAV 的 bundle 与全局 winner 一致。
        for _ in range(self.consensus_rounds):
            changed = False
            for uav in idle_uavs:
                if len(bundles[uav.id]) >= self.max_tasks_per_uav:
                    continue
                candidates = []
                for fire_id, score in bids[uav.id].items():
                    if fire_id in bundles[uav.id]:
                        continue
                    current = winners.get(fire_id)
                    # 若该火点已被更高分（或同分但 id 更小）的 UAV 赢得，则跳过。
                    if current is not None:
                        other_score, other_id = current[1], current[0]
                        if other_score > score or (other_score == score and other_id <= uav.id):
                            continue
                    candidates.append((score, fire_id))
                if not candidates:
                    continue
                score, fire_id = max(candidates)
                previous = winners.get(fire_id)
                if previous is not None:
                    prev_id = previous[0]
                    bundles[prev_id] = [fid for fid in bundles[prev_id] if fid != fire_id]
                winners[fire_id] = (uav.id, score)
                bundles[uav.id].append(fire_id)
                changed = True
            if not changed:
                break

        for fire_id, (uav_id, _score_value) in winners.items():
            uav = self._get_uav_by_id(idle_uavs, uav_id)
            fire = self._get_fire_by_id(active_fires, fire_id)
            if uav is None or fire is None:
                continue
            uav.assign_target(fire.id, fire.position, self.env.current_time)
            fire.add_assigned_uav(uav.id)
            self.active_contracts[fire.id] = uav.id
            self.record_assignment(fire.id, uav.id)
            self.performance_metrics['tasks_assigned'] += 1
            self.bid_count += 1
            self.contract_count += 1
            self.communication_count += 1

        return self.active_contracts

    def _get_uav_by_id(self, uavs: List[UAV], uav_id: int) -> UAV:
        for uav in uavs:
            if uav.id == uav_id:
                return uav
        return None

    def _get_fire_by_id(self, fires: List[Fire], fire_id: int) -> Fire:
        for fire in fires:
            if fire.id == fire_id:
                return fire
        return None

    def handle_event(self, event_type: str, event_data: Dict) -> bool:
        # CBBA 通过下一步的 bundle 重建自然恢复，不做专门局部修复。
        return False
