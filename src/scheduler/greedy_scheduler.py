from typing import List, Dict, Tuple
from .base import BaseScheduler
from ..environment import Environment
from ..fire import Fire
from ..uav import UAV, UAVStatus


class GreedyScheduler(BaseScheduler):
    GREEDY_MAX_DISTANCE = 780.0

    def __init__(self, env: Environment, max_iterations: int = 10):
        super().__init__(env, max_iterations)
        self.grid_map = env.grid_map

    def assign_tasks(self, uavs: List[UAV], fires: List[Fire]) -> Dict[int, int]:
        active_fires = [f for f in fires if not f.is_extinguished]
        idle_uavs = [u for u in uavs if u.status == UAVStatus.IDLE and u.is_active]

        if not active_fires or not idle_uavs:
            return self.active_contracts

        for uav in idle_uavs:
            best_fire = None
            best_dist = float('inf')

            for fire in active_fires:
                dist = self.grid_map.euclidean_distance(
                    uav.position[0], uav.position[1],
                    fire.position[0], fire.position[1])

                if dist > self.GREEDY_MAX_DISTANCE:
                    continue

                if dist < best_dist:
                    best_dist = dist
                    best_fire = fire

            if best_fire is None:
                continue

            uav.assign_target(best_fire.id, best_fire.position, self.env.current_time)
            best_fire.add_assigned_uav(uav.id)
            self.active_contracts[best_fire.id] = uav.id
            self.record_assignment(best_fire.id, uav.id)
            self.performance_metrics['tasks_assigned'] += 1
            self.contract_count += 1
            self.communication_count += 2

        return self.active_contracts

    def handle_event(self, event_type: str, event_data: Dict) -> bool:
        return False
