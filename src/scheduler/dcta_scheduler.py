from typing import List, Dict, Tuple
from .base import BaseScheduler
from ..environment import Environment
from ..fire import Fire, FireRiskLevel
from ..uav import UAV, UAVType, UAVStatus


class DCTAScheduler(BaseScheduler):
    RISK_NUMERIC = {
        FireRiskLevel.LOW: 1,
        FireRiskLevel.MEDIUM: 2,
        FireRiskLevel.HIGH: 3
    }

    TYPE_CAPABILITY = {
        UAVType.LIGHT: 1,
        UAVType.MEDIUM: 2,
        UAVType.HEAVY: 3
    }

    def __init__(self, env: Environment, max_iterations: int = 10):
        super().__init__(env, max_iterations)
        self.grid_map = env.grid_map

        self.ALPHA = 0.5
        self.BETA = 0.5
        self.PENALTY_ELECTION = 0.3
        self.PENALTY_BIDDING_ROUND = 0.2
        self.PENALTY_COALITION = 0.1
        self.MAX_NEGOTIATION_ROUNDS = 3
        self.NEGOTIATION_DELAY_PER_ROUND = 2.5
        self.negotiation_delay = 0.0

    def assign_tasks(self, uavs: List[UAV], fires: List[Fire]) -> Dict[int, int]:
        active_fires = [f for f in fires if not f.is_extinguished]

        for fire in active_fires:
            idle_uavs = [u for u in uavs if u.status == UAVStatus.IDLE and u.is_active]

            if not idle_uavs:
                continue

            self.communication_count += len(idle_uavs)

            coalition = self._form_coalition(fire, idle_uavs)

            if coalition:
                negotiation_delay = self.MAX_NEGOTIATION_ROUNDS * self.NEGOTIATION_DELAY_PER_ROUND
                leader_id = coalition[0]
                leader = self._get_uav_by_id(idle_uavs, leader_id)
                if leader:
                    leader.assign_target(fire.id, fire.position, self.env.current_time,
                                        schedule_delay=negotiation_delay)
                    fire.add_assigned_uav(leader_id)
                    self.active_contracts[fire.id] = leader_id
                    self.record_assignment(fire.id, leader_id)
                    self.performance_metrics['tasks_assigned'] += 1
                    self.contract_count += 1
                    self.communication_count += 1

                    for member_id in coalition[1:]:
                        member = self._get_uav_by_id(idle_uavs, member_id)
                        if member:
                            member.assign_target(fire.id, fire.position, self.env.current_time,
                                                schedule_delay=negotiation_delay)
                            fire.add_assigned_uav(member_id)
                            self.record_assignment(fire.id, member_id)
                            self.communication_count += 1

                self.negotiation_delay += negotiation_delay

        return self.active_contracts

    def handle_event(self, event_type: str, event_data: Dict) -> bool:
        if event_type == 'fire_escalation':
            fire_id = event_data.get('fire_id')
            if fire_id is not None:
                self.negotiation_delay = 0.0
                self.event_response_log.append({
                    'time': self.env.current_time,
                    'event_type': 'fire_escalation',
                    'fire_id': fire_id,
                    'action': 'reset_negotiation'
                })
                return True
        elif event_type == 'uav_failure':
            fire_id = event_data.get('fire_id')
            if fire_id is not None:
                self.negotiation_delay = 0.0
                self.event_response_log.append({
                    'time': self.env.current_time,
                    'event_type': 'uav_failure',
                    'fire_id': fire_id,
                    'action': 'reset_negotiation'
                })
                return True
        return False

    def _form_coalition(self, fire: Fire, uavs: List[UAV]) -> Tuple[int, ...]:
        if not uavs:
            return ()

        leader = self._leader_election(fire, uavs)
        coalition = [leader.id]

        required_resources = fire.get_required_resources()
        leader_capacity = leader.capacity

        if leader_capacity >= required_resources:
            return tuple(coalition)

        remaining_resources = required_resources - leader_capacity

        bids = self._collect_bids(leader, uavs, remaining_resources)

        for uav_id, _ in bids[:2]:
            coalition.append(uav_id)

        self.communication_count += len(bids)

        return tuple(coalition)

    def _leader_election(self, fire: Fire, uavs: List[UAV]) -> UAV:
        scores = []
        fire_pos = fire.position

        for uav in uavs:
            dist = self.grid_map.euclidean_distance(
                uav.position[0], uav.position[1],
                fire_pos[0], fire_pos[1]
            )

            dist_score = 1.0 / (dist + 1.0)
            capability_score = self._calculate_capability_match(uav, fire)

            total_score = self.ALPHA * dist_score + self.BETA * capability_score
            scores.append((uav, total_score))

        scores.sort(key=lambda x: x[1], reverse=True)

        return scores[0][0]

    def _calculate_capability_match(self, uav: UAV, fire: Fire) -> float:
        uav_capability = self.TYPE_CAPABILITY.get(uav.uav_type, 1)
        required_capability = self.RISK_NUMERIC.get(fire.risk_level, 2)

        if uav_capability == required_capability:
            return 1.0
        elif uav_capability > required_capability:
            return 0.8
        else:
            return 0.3

    def _collect_bids(self, leader: UAV, uavs: List[UAV], remaining_resources: float) -> List[Tuple[int, float]]:
        bids = []

        candidate_uavs = [u for u in uavs if u.id != leader.id]

        for uav in candidate_uavs:
            dist = self.grid_map.euclidean_distance(
                uav.position[0], uav.position[1],
                leader.position[0], leader.position[1]
            )

            estimated_time = dist / uav.speed
            energy_cost = remaining_resources

            score = estimated_time + energy_cost * 0.1
            bids.append((uav.id, score))

        bids.sort(key=lambda x: x[1])

        return bids

    def _get_uav_by_id(self, uavs: List[UAV], uav_id: int) -> UAV:
        for uav in uavs:
            if uav.id == uav_id:
                return uav
        return None
