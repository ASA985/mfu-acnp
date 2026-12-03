from abc import ABC, abstractmethod
from typing import List, Dict, Tuple
from ..environment import Environment
from ..fire import Fire
from ..uav import UAV


class BaseScheduler(ABC):
    def __init__(self, env: Environment, max_iterations: int = 10):
        self.env = env
        self.max_iterations = max_iterations

        self.communication_count = 0
        self.broadcast_count = 0
        self.bid_count = 0
        self.contract_count = 0

        self.active_contracts: Dict[int, int] = {}
        self.all_assignments: Dict[int, int] = {}
        self.assignment_history: List[Tuple[int, int]] = []
        self.performance_metrics = {
            'communication_overhead': 0,
            'tasks_assigned': 0,
            'tasks_completed': 0
        }

        self.communication_timeline: Dict[float, int] = {}
        self.event_response_log: List[Dict] = []

    @abstractmethod
    def assign_tasks(self, uavs: List[UAV], fires: List[Fire]) -> Dict[int, int]:
        pass

    def handle_event(self, event_type: str, event_data: Dict) -> bool:
        return False

    def record_communication_snapshot(self):
        self.communication_timeline[self.env.current_time] = self.communication_count

    def get_communication_peak(self, window: float = 10.0, after_time: float = 30.0) -> int:
        times = sorted(t for t in self.communication_timeline if after_time <= t <= after_time + window)
        if not times:
            return 0
        counts = [self.communication_timeline[t] for t in times]
        return max(counts) - min(counts) if len(counts) > 1 else counts[0]

    def reset_metrics(self):
        self.communication_count = 0
        self.broadcast_count = 0
        self.bid_count = 0
        self.contract_count = 0
        self.active_contracts.clear()
        self.performance_metrics.update({
            'communication_overhead': 0,
            'tasks_assigned': 0,
            'tasks_completed': 0
        })

    def get_communication_stats(self) -> Dict:
        return {
            'total_communication': self.communication_count,
            'broadcast_count': self.broadcast_count,
            'bid_count': self.bid_count,
            'contract_count': self.contract_count,
            'communication_overhead': self.communication_count
        }

    def get_performance_metrics(self) -> Dict:
        return self.performance_metrics.copy()

    def get_all_assignments(self) -> Dict[int, int]:
        return self.all_assignments.copy()

    def get_assignment_history(self) -> List[Tuple[int, int]]:
        return self.assignment_history.copy()

    def record_assignment(self, fire_id: int, uav_id: int):
        self.all_assignments[fire_id] = uav_id
        self.assignment_history.append((fire_id, uav_id))
