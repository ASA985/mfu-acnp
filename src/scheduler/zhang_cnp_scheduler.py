from typing import List, Dict, Tuple
from .base import BaseScheduler
from ..environment import Environment
from ..fire import Fire, FireRiskLevel
from ..uav import UAV, UAVType, UAVStatus


class ZhangCNPScheduler(BaseScheduler):
    """Zhang et al. (Sensors 2022) 混合 CNP 基线的简化复现。

    原方法包含 buy-sell、Swap、Replacement 三类合同，投标效用为
    U = a*F + b*D + g*M（净收益、实时性、负载均衡）。这里在森林火灾任务上
    复现其核心逻辑：
      - buy-sell：全局广播 + 净收益/时效/负载加权投标；
      - Swap：火情升级时尝试用更强平台替换或增援；
      - Replacement：平台失效时重新拍卖其任务，必要时替换低收益任务。
    通信模型沿用其全局广播假设（O(MN)），不额外加入顺序延迟。
    """

    RISK_VALUE = {
        FireRiskLevel.LOW: 1.0,
        FireRiskLevel.MEDIUM: 2.0,
        FireRiskLevel.HIGH: 3.0,
    }

    TYPE_CAPABILITY = {
        UAVType.LIGHT: 1,
        UAVType.MEDIUM: 2,
        UAVType.HEAVY: 3,
    }

    def __init__(self, env: Environment, max_iterations: int = 10,
                 alpha: float = 0.5, beta: float = 0.3, gamma: float = 0.2):
        super().__init__(env, max_iterations)
        self.grid_map = env.grid_map
        self.alpha = alpha
        self.beta = beta
        self.gamma = gamma
        self._loads: Dict[int, int] = {}
        self.event_communication_count = 0

    def _load(self, uav_id: int) -> int:
        return self._loads.get(uav_id, 0)

    def _utility(self, uav: UAV, fire: Fire) -> float:
        required = max(fire.get_required_resources(), 1.0)
        distance = self.grid_map.euclidean_distance(
            uav.position[0], uav.position[1], fire.position[0], fire.position[1])
        travel_time = distance / max(uav.speed, 1.0)

        # 净收益：风险奖励 - 路径成本 - 风险成本（均归一化到 [0,1] 附近）。
        reward = self.RISK_VALUE.get(fire.risk_level, 1.0) / 3.0
        path_cost = min(1.0, distance / max(uav.max_range, 1.0))
        risk_cost = min(1.0, required / max(uav.capacity, 1.0)) * 0.1
        net_profit = reward - path_cost - risk_cost

        # 实时性：越近越好。
        real_time = 1.0 / (1.0 + travel_time)

        # 负载均衡：已分配任务越少越好。
        balance = 1.0 / (1.0 + self._load(uav.id))

        return self.alpha * net_profit + self.beta * real_time + self.gamma * balance

    def _can_contribute(self, uav: UAV, fire: Fire) -> bool:
        # 平台能力检查：至少能提供一定比例的灭火需求。
        return uav.capacity >= 0.3 * max(fire.get_required_resources(), 1.0)

    def assign_tasks(self, uavs: List[UAV], fires: List[Fire]) -> Dict[int, int]:
        active_fires = [f for f in fires if not f.is_extinguished]
        idle_uavs = [u for u in uavs if u.status == UAVStatus.IDLE and u.is_active]
        if not active_fires or not idle_uavs:
            return self.active_contracts

        # buy-sell：全局广播，按风险从高到低招标。
        ordered_fires = sorted(
            active_fires,
            key=lambda f: self.RISK_VALUE.get(f.risk_level, 1.0),
            reverse=True,
        )
        self.communication_count += len(idle_uavs) * len(ordered_fires)
        self.broadcast_count += len(ordered_fires)

        assigned_uav_ids = set()
        for fire in ordered_fires:
            if len(assigned_uav_ids) >= len(idle_uavs):
                break
            bids: List[Tuple[UAV, float]] = []
            for uav in idle_uavs:
                if uav.id in assigned_uav_ids:
                    continue
                if not self._can_contribute(uav, fire):
                    continue
                bids.append((uav, self._utility(uav, fire)))

            if not bids:
                continue
            bids.sort(key=lambda x: x[1], reverse=True)
            winner, _ = bids[0]

            winner.assign_target(fire.id, fire.position, self.env.current_time)
            fire.add_assigned_uav(winner.id)
            self.active_contracts[fire.id] = winner.id
            self.record_assignment(fire.id, winner.id)
            self.performance_metrics['tasks_assigned'] += 1
            self._loads[winner.id] = self._load(winner.id) + 1
            assigned_uav_ids.add(winner.id)
            self.bid_count += len(bids)
            self.contract_count += 1
            self.communication_count += len(bids) + 1

        return self.active_contracts

    def handle_event(self, event_type: str, event_data: Dict) -> bool:
        if event_type == 'fire_escalation':
            return self._handle_swap(event_data)
        if event_type == 'uav_failure':
            return self._handle_replacement(event_data)
        return False

    def _handle_swap(self, event_data: Dict) -> bool:
        fire_id = event_data.get('fire_id')
        fire = self.env.fires.get(fire_id) if fire_id is not None else None
        if fire is None:
            return False

        all_uavs = list(self.env.uavs.values())
        idle_uavs = [u for u in all_uavs if u.status == UAVStatus.IDLE and u.is_active]
        if not idle_uavs:
            return False

        # 选取能力最强的空闲平台增援升级火点。
        best = max(idle_uavs, key=lambda u: self._utility(u, fire))
        best.assign_target(fire.id, fire.position, self.env.current_time)
        fire.add_assigned_uav(best.id)
        self.active_contracts[fire.id] = best.id
        self.record_assignment(fire.id, best.id)
        self.performance_metrics['swap_operations'] = self.performance_metrics.get('swap_operations', 0) + 1
        self.event_communication_count += 3
        self.event_response_log.append({
            'time': self.env.current_time,
            'event_type': 'fire_escalation',
            'fire_id': fire_id,
            'action': 'swap_buy_sell',
            'success': True,
        })
        return True

    def _handle_replacement(self, event_data: Dict) -> bool:
        fire_id = event_data.get('fire_id')
        failed_uav_id = event_data.get('failed_uav_id')
        fire = self.env.fires.get(fire_id) if fire_id is not None else None
        if fire is None:
            return False

        all_uavs = list(self.env.uavs.values())
        idle_uavs = [u for u in all_uavs
                     if u.status == UAVStatus.IDLE and u.is_active and u.id != failed_uav_id]
        if not idle_uavs:
            return False

        best = max(idle_uavs, key=lambda u: self._utility(u, fire))
        best.assign_target(fire.id, fire.position, self.env.current_time)
        fire.add_assigned_uav(best.id)
        self.active_contracts[fire.id] = best.id
        self.record_assignment(fire.id, best.id)
        self.performance_metrics['replacement_operations'] = self.performance_metrics.get('replacement_operations', 0) + 1
        self.event_communication_count += len(idle_uavs) + 2
        self.event_response_log.append({
            'time': self.env.current_time,
            'event_type': 'uav_failure',
            'fire_id': fire_id,
            'failed_uav_id': failed_uav_id,
            'replacement_uav_id': best.id,
            'action': 'replacement_buy_sell',
            'success': True,
        })
        return True
