from typing import List, Dict, Tuple
from .base import BaseScheduler
from ..environment import Environment
from ..fire import Fire
from ..uav import UAV, UAVStatus


class CCNPScheduler(BaseScheduler):
    CNP_BASE_DELAY = 15.0
    CNP_PER_BID_DELAY = 1.2

    def __init__(self, env: Environment, max_iterations: int = 10, zero_delay: bool = False):
        super().__init__(env, max_iterations)
        self.grid_map = env.grid_map
        self._negotiated_fires: set = set()
        self._first_call = True
        # zero_delay=True 用于“去除顺序通信延迟”的敏感性对照（R2/R4 要求）。
        self.zero_delay = zero_delay

    def _compute_cnp_delay(self, num_bidders: int) -> float:
        if self.zero_delay:
            return 0.0
        return self.CNP_BASE_DELAY + self.CNP_PER_BID_DELAY * num_bidders

    def assign_tasks(self, uavs: List[UAV], fires: List[Fire]) -> Dict[int, int]:
        active_fires = [f for f in fires if not f.is_extinguished]
        idle_uavs = [u for u in uavs if u.status == UAVStatus.IDLE and u.is_active]

        if not active_fires or not idle_uavs:
            return self.active_contracts

        pending_fires = [f for f in active_fires if f.id not in self._negotiated_fires]
        if not pending_fires:
            return self.active_contracts

        pending_fires.sort(key=lambda f: self.grid_map.euclidean_distance(
            f.position[0], f.position[1], 0, 0))

        per_fire_delay = self._compute_cnp_delay(len(idle_uavs))
        cumulative_delay = 0.0
        assigned_uav_ids = set()
        fire_planned_supply: Dict[int, float] = {}

        for fire in pending_fires:
            cumulative_delay += per_fire_delay

            self.communication_count += len(idle_uavs)
            self.broadcast_count += 1

            required = fire.get_required_resources()
            supplied = fire_planned_supply.get(fire.id, 0.0)

            if supplied >= required:
                self._negotiated_fires.add(fire.id)
                continue

            bids = []
            for uav in idle_uavs:
                if uav.id in assigned_uav_ids:
                    continue
                distance = self.grid_map.euclidean_distance(
                    uav.position[0], uav.position[1],
                    fire.position[0], fire.position[1])
                flight_cost = distance / uav.speed
                bids.append((uav, flight_cost))

            bids.sort(key=lambda x: x[1])

            for uav, flight_cost in bids:
                if supplied >= required:
                    break
                uav.assign_target(fire.id, fire.position, self.env.current_time,
                                  schedule_delay=cumulative_delay)
                fire.add_assigned_uav(uav.id)
                self.active_contracts[fire.id] = uav.id
                self.record_assignment(fire.id, uav.id)
                self.performance_metrics['tasks_assigned'] += 1
                self.contract_count += 1
                self.communication_count += 1
                supplied += uav.capacity
                assigned_uav_ids.add(uav.id)

            self._negotiated_fires.add(fire.id)
            fire_planned_supply[fire.id] = supplied

        return self.active_contracts

    def handle_event(self, event_type: str, event_data: Dict) -> bool:
        if event_type == 'fire_escalation':
            fire_id = event_data.get('fire_id')
            if fire_id is not None:
                self._negotiated_fires.discard(fire_id)
                self.event_response_log.append({
                    'time': self.env.current_time,
                    'event_type': 'fire_escalation',
                    'fire_id': fire_id,
                    'action': 'clear_negotiation_flag'
                })
                return True
        elif event_type == 'uav_failure':
            fire_id = event_data.get('fire_id')
            if fire_id is not None:
                self._negotiated_fires.discard(fire_id)
                self.event_response_log.append({
                    'time': self.env.current_time,
                    'event_type': 'uav_failure',
                    'fire_id': fire_id,
                    'action': 'clear_negotiation_flag'
                })
                return True
        return False