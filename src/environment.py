from typing import List, Dict, Optional
import random
from .fire import Fire, FireStatus, FireRiskLevel
from .uav import UAV, UAVType, UAVStatus
from .grid_map import GridMap


class Environment:
    def __init__(self, width: float = 1000.0, height: float = 1000.0, grid_size: float = 10.0):
        self.width = width
        self.height = height
        self.grid_size = grid_size
        self.current_time = 0
        self.time_step = 1
        self.grid_map = GridMap(width, height)

        self.base_position = (0.0, 0.0)

        self.fires: Dict[int, Fire] = {}
        self.uavs: Dict[int, UAV] = {}
        self.weather = {'temperature': 25.0, 'humidity': 50.0}

        self.fire_id_counter = 0
        self.uav_id_counter = 0

        self.max_simulation_time = 500

        self.pending_events = []
        self.event_history = []

        # 有限续航下因电量耗尽而强制返航的次数。
        self.forced_returns = 0

    def add_fire(self, x: float, y: float, risk_level=FireRiskLevel.LOW) -> Fire:
        if isinstance(risk_level, int):
            risk_map = {3: FireRiskLevel.LOW, 5: FireRiskLevel.MEDIUM, 10: FireRiskLevel.HIGH}
            risk_level = risk_map.get(risk_level, FireRiskLevel.LOW)
        fire = Fire(x, y, risk_level, self.fire_id_counter)
        self.fires[self.fire_id_counter] = fire
        self.fire_id_counter += 1
        return fire

    def add_uav(self, x: float, y: float, uav_type: UAVType = UAVType.MEDIUM) -> UAV:
        uav = UAV(x, y, uav_type, self.uav_id_counter)
        uav.base_position = self.base_position
        self.uavs[self.uav_id_counter] = uav
        self.uav_id_counter += 1
        return uav

    def get_active_fires(self) -> List[Fire]:
        return [fire for fire in self.fires.values() if fire.status == FireStatus.BURNING and not fire.is_extinguished]

    def get_available_uavs(self) -> List[UAV]:
        return [uav for uav in self.uavs.values()
                if uav.status == UAVStatus.IDLE and uav.is_active]

    def get_busy_uavs(self) -> List[UAV]:
        return [uav for uav in self.uavs.values() if uav.status != UAVStatus.IDLE and uav.is_active]

    def get_statistics(self) -> Dict:
        total_fires = len(self.fires)
        active_fires = len(self.get_active_fires())
        extinguished_fires = sum(1 for f in self.fires.values() if f.status == FireStatus.EXTINGUISHED)

        total_uavs = len(self.uavs)
        available_uavs = len(self.get_available_uavs())
        busy_uavs = total_uavs - available_uavs

        total_loss = sum(f.get_fire_loss() for f in self.fires.values())

        return {
            'time': self.current_time,
            'total_fires': total_fires,
            'active_fires': active_fires,
            'extinguished_fires': extinguished_fires,
            'total_uavs': total_uavs,
            'available_uavs': available_uavs,
            'busy_uavs': busy_uavs,
            'total_fire_loss': total_loss
        }

    def step(self):
        self.current_time += self.time_step

        for fire in self.fires.values():
            fire.update(self.current_time, self.weather)

        for uav in self.uavs.values():
            if not uav.is_active:
                continue

            # 有限续航：飞行/灭火累计时间达到 endurance 后强制返航补给。
            if (uav.endurance is not None
                    and uav.status in (UAVStatus.MOVING_TO_TARGET, UAVStatus.EXTINGUISHING)):
                uav.energy_used += self.time_step
                if uav.energy_used >= uav.endurance:
                    if uav.target is not None:
                        fire = self._get_fire_by_id(uav.target)
                        if fire is not None:
                            fire.remove_assigned_uav(uav.id)
                    uav.target = None
                    uav.target_position = self.base_position
                    uav.status = UAVStatus.RETURNING
                    self.forced_returns += 1

            if uav.status == UAVStatus.MOVING_TO_TARGET and uav.target_position:
                if uav.schedule_delay > 0:
                    uav.schedule_delay -= self.time_step
                    if uav.schedule_delay < 0:
                        uav.schedule_delay = 0
                    continue

                arrived = uav.move_towards(uav.target_position[0], uav.target_position[1], self.time_step)
                if arrived:
                    uav.status = UAVStatus.EXTINGUISHING
                    uav.task_arrive_time = self.current_time
                    if uav.task_assign_time is not None:
                        uav.dispatch_response_times.append(self.current_time - uav.task_assign_time)
                    fire = self._get_fire_by_id(uav.target)
                    if fire and fire.extinguish_start_time is None:
                        fire.extinguish_start_time = self.current_time

            elif uav.status == UAVStatus.EXTINGUISHING:
                fire = self._get_fire_by_id(uav.target)
                if fire and not fire.is_extinguished:
                    uav.extinguish_fire(fire, self.current_time)
                elif fire and fire.is_extinguished:
                    uav.status = UAVStatus.RETURNING
                    fire.remove_assigned_uav(uav.id)

            elif uav.status == UAVStatus.RETURNING:
                uav.return_to_base(self.base_position[0], self.base_position[1], self.time_step)

            elif uav.status == UAVStatus.REFILLING:
                uav.update_refill(self.time_step)

    def _get_fire_by_id(self, fire_id):
        return self.fires.get(fire_id)

    def generate_experiment_two_fires(self):
        risk_distribution = (
            [FireRiskLevel.LOW] * 5 +
            [FireRiskLevel.MEDIUM] * 4 +
            [FireRiskLevel.HIGH] * 3
        )
        random.shuffle(risk_distribution)

        for risk in risk_distribution:
            x = random.uniform(50, self.width - 50)
            y = random.uniform(50, self.height - 50)
            self.add_fire(x, y, risk)

    def generate_experiment_two_uavs(self, num_light=14, num_medium=10, num_heavy=6):
        type_distribution = (
            [UAVType.LIGHT] * num_light +
            [UAVType.MEDIUM] * num_medium +
            [UAVType.HEAVY] * num_heavy
        )
        random.shuffle(type_distribution)

        for uav_type in type_distribution:
            self.add_uav(self.base_position[0], self.base_position[1], uav_type)

    def is_simulation_complete(self) -> bool:
        if self.current_time >= self.max_simulation_time:
            return True
        active_fires = self.get_active_fires()
        if not active_fires:
            return True
        return False

    def get_makespan(self) -> float:
        if not self.fires:
            return 0.0
        max_end_time = 0.0
        all_extinguished = all(f.is_extinguished for f in self.fires.values())
        if all_extinguished:
            for fire in self.fires.values():
                if fire.extinguish_end_time is not None:
                    max_end_time = max(max_end_time, fire.extinguish_end_time)
            return max_end_time
        return self.current_time

    def get_total_fire_loss(self) -> float:
        return sum(f.get_fire_loss() for f in self.fires.values())

    def get_fire_control_success_rate(self) -> float:
        if not self.fires:
            return 0.0
        extinguished = sum(1 for f in self.fires.values() if f.is_extinguished)
        return extinguished / len(self.fires)

    def get_average_dispatch_response_speed(self) -> float:
        all_dispatch_response_times = []
        for uav in self.uavs.values():
            all_dispatch_response_times.extend(uav.dispatch_response_times)
        if not all_dispatch_response_times:
            return 0.0
        return sum(all_dispatch_response_times) / len(all_dispatch_response_times)

    def get_task_matching_accuracy(self, assignment_history) -> float:
        if not assignment_history:
            return 0.0

        correct_matches = 0
        total_matches = 0

        MATCHING_RULES = {
            FireRiskLevel.LOW: UAVType.LIGHT,
            FireRiskLevel.MEDIUM: UAVType.MEDIUM,
            FireRiskLevel.HIGH: UAVType.HEAVY,
        }

        if isinstance(assignment_history, dict):
            items = assignment_history.items()
        else:
            items = assignment_history

        for fire_id, uav_id in items:
            fire = self.fires.get(fire_id)
            uav = self.uavs.get(uav_id)
            if fire is None or uav is None:
                continue
            total_matches += 1
            expected_type = MATCHING_RULES.get(fire.risk_level)
            if expected_type and uav.uav_type == expected_type:
                correct_matches += 1

        if total_matches == 0:
            return 0.0
        return correct_matches / total_matches

    def schedule_event(self, event_type: str, event_time: float, **kwargs):
        self.pending_events.append({
            'type': event_type,
            'time': event_time,
            'params': kwargs
        })

    def process_events(self):
        new_events = [e for e in self.pending_events if e['time'] == self.current_time]
        results = []
        for event in new_events:
            result = None
            if event['type'] == 'uav_failure':
                result = self._inject_uav_failure()
            elif event['type'] == 'fire_escalation':
                result = self._inject_fire_escalation()
            self.event_history.append({
                'time': self.current_time,
                'type': event['type'],
                'result': result
            })
            results.append({'type': event['type'], 'result': result})
        self.pending_events = [e for e in self.pending_events if e['time'] != self.current_time]
        return results

    def _inject_uav_failure(self):
        busy_heavy_uavs = [u for u in self.uavs.values()
                          if u.uav_type == UAVType.HEAVY
                          and u.status in (UAVStatus.EXTINGUISHING, UAVStatus.MOVING_TO_TARGET)
                          and u.target is not None
                          and u.is_active]
        if not busy_heavy_uavs:
            idle_heavy = [u for u in self.uavs.values()
                         if u.uav_type == UAVType.HEAVY
                         and u.status == UAVStatus.IDLE
                         and u.is_active]
            if idle_heavy:
                failed_uav = random.choice(idle_heavy)
                failed_uav.is_active = False
                return {'failed_uav_id': failed_uav.id, 'fire_id': None}
            return {'failed_uav_id': None, 'fire_id': None}

        failed_uav = random.choice(busy_heavy_uavs)
        failed_uav.is_active = False
        failed_uav.status = UAVStatus.IDLE
        fire_id = failed_uav.target
        failed_uav.target = None
        failed_uav.target_position = None
        fire = self.fires.get(fire_id)
        if fire:
            fire.remove_assigned_uav(failed_uav.id)
        return {'failed_uav_id': failed_uav.id, 'fire_id': fire_id}

    def _inject_fire_escalation(self):
        low_fires = [f for f in self.fires.values()
                    if f.risk_level == FireRiskLevel.LOW
                    and not f.is_extinguished
                    and f.status == FireStatus.BURNING]
        if low_fires:
            escalated_fire = random.choice(low_fires)
            old_risk = escalated_fire.risk_level
            old_max_intensity = escalated_fire.max_intensity
            old_growth_rate = escalated_fire.intensity_growth
            escalated_fire.risk_level = FireRiskLevel.HIGH
            escalated_fire.intensity_growth = 4.0
            escalated_fire.max_intensity = 200.0
            escalated_fire.spread_rate = 0.8
            high_config = Fire.RISK_CONFIG[FireRiskLevel.HIGH]
            old_max = escalated_fire.resources_max
            escalated_fire.resources_max = high_config['resources_max']
            escalated_fire.required_resources += (escalated_fire.resources_max - old_max)
            return {
                'fire_id': escalated_fire.id,
                'old_risk': str(old_risk),
                'new_risk': 'HIGH',
                'old_max_intensity': old_max_intensity,
                'old_growth_rate': old_growth_rate,
            }
        return {'fire_id': None}

    def reset(self):
        self.current_time = 0
        self.fires.clear()
        self.uavs.clear()
        self.fire_id_counter = 0
        self.uav_id_counter = 0
        self.forced_returns = 0
