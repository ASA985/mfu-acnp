from enum import Enum
from typing import Optional, Tuple
import random
import math


class UAVType(Enum):
    LIGHT = "light"
    MEDIUM = "medium"
    HEAVY = "heavy"


class UAVStatus(Enum):
    IDLE = "idle"
    MOVING_TO_TARGET = "moving_to_target"
    EXTINGUISHING = "extinguishing"
    RETURNING = "returning"
    REFILLING = "refilling"


class UAV:
    TYPE_PARAMS = {
        UAVType.LIGHT: {
            'speed': 25,
            'resource_consumption': 1,
            'capacity': 50,
            'range': 200
        },
        UAVType.MEDIUM: {
            'speed': 18,
            'resource_consumption': 4,
            'capacity': 100,
            'range': 300
        },
        UAVType.HEAVY: {
            'speed': 12,
            'resource_consumption': 8,
            'capacity': 200,
            'range': 400
        }
    }

    REFILL_TIME = 10.0

    def __init__(self, x: float, y: float, uav_type: UAVType = UAVType.MEDIUM, uav_id: Optional[int] = None):
        self.id = uav_id if uav_id is not None else random.randint(1000, 9999)
        self.position = (round(x, 2), round(y, 2))
        self.uav_type = uav_type

        params = self.TYPE_PARAMS[uav_type]
        self.speed = params['speed']
        self.resource_consumption = params['resource_consumption']
        self.capacity = params['capacity']
        self.max_range = params['range']

        self.current_resources = self.capacity
        self.status = UAVStatus.IDLE
        self.target = None
        self.target_position = None
        self.distance_traveled = 0.0
        self.is_active = True

        self.refill_timer = 0.0
        self.schedule_delay = 0.0

        # 续航模型：None 表示无限续航（保持旧行为）；有限值时按飞行/灭火时间消耗。
        self.endurance = None
        self.energy_used = 0.0

        self.task_assign_time: Optional[float] = None
        self.task_arrive_time: Optional[float] = None
        self.task_complete_time: Optional[float] = None
        self.dispatch_response_times: list = []

        self.base_position = (0.0, 0.0)

    def assign_target(self, target_id, target_position: Tuple[float, float], current_time: float = 0.0, schedule_delay: float = 0.0):
        self.target = target_id
        self.target_position = target_position
        self.schedule_delay = schedule_delay
        self.status = UAVStatus.MOVING_TO_TARGET
        self.task_assign_time = current_time

    def move_towards(self, target_x: float, target_y: float, dt: float = 1.0) -> bool:
        if self.status == UAVStatus.EXTINGUISHING:
            return False

        current_x, current_y = self.position
        distance = math.sqrt((target_x - current_x)**2 + (target_y - current_y)**2)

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

    def extinguish_fire(self, fire, current_time: float = 0.0) -> Tuple[bool, str]:
        if self.status not in (UAVStatus.EXTINGUISHING, UAVStatus.MOVING_TO_TARGET):
            return False, "wrong_status"

        if self.current_resources <= 0:
            return False, "no_resources"

        consumption = min(self.resource_consumption, self.current_resources)
        fire.extinguish(consumption)
        self.current_resources -= consumption

        if fire.is_extinguished:
            self.task_complete_time = current_time
            self.status = UAVStatus.RETURNING
            fire.remove_assigned_uav(self.id)
        elif self.current_resources <= 0:
            self.status = UAVStatus.RETURNING
            fire.remove_assigned_uav(self.id)

        return True, "extinguishing"

    def refill_resources(self):
        self.current_resources = self.capacity

    def return_to_base(self, base_x: float, base_y: float, dt: float = 1.0):
        arrived = self.move_towards(base_x, base_y, dt)
        if arrived:
            self.status = UAVStatus.REFILLING
            self.refill_timer = self.REFILL_TIME
            self.target = None
            self.target_position = None

    def update_refill(self, dt: float = 1.0) -> bool:
        if self.status != UAVStatus.REFILLING:
            return False
        self.refill_timer -= dt
        if self.refill_timer <= 0:
            self.refill_resources()
            self.energy_used = 0.0
            self.status = UAVStatus.IDLE
            self.refill_timer = 0.0
            return True
        return False

    def calculate_flight_time(self, target_x: float, target_y: float) -> float:
        current_x, current_y = self.position
        distance = math.sqrt((target_x - current_x)**2 + (target_y - current_y)**2)
        return distance / self.speed
