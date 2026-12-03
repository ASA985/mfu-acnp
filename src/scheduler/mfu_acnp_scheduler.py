from typing import List, Dict, Tuple
from .base import BaseScheduler
from ..environment import Environment
from ..fire import Fire, FireRiskLevel
from ..uav import UAV, UAVType, UAVStatus


class MFU_ACNPScheduler(BaseScheduler):
    RISK_LEVEL_MAP = {
        FireRiskLevel.HIGH: 3,
        FireRiskLevel.MEDIUM: 2,
        FireRiskLevel.LOW: 1
    }

    WEIGHT_CONFIG = {
        FireRiskLevel.HIGH: {'alpha': 0.5, 'beta': 0.4, 'gamma': 0.1},
        FireRiskLevel.MEDIUM: {'alpha': 0.3, 'beta': 0.3, 'gamma': 0.4},
        FireRiskLevel.LOW: {'alpha': 0.2, 'beta': 0.2, 'gamma': 0.6}
    }

    TYPE_COMPATIBILITY = {
        FireRiskLevel.HIGH: {UAVType.HEAVY: 1.0, UAVType.MEDIUM: 0.6, UAVType.LIGHT: 0.2},
        FireRiskLevel.MEDIUM: {UAVType.HEAVY: 0.6, UAVType.MEDIUM: 1.0, UAVType.LIGHT: 0.7},
        FireRiskLevel.LOW: {UAVType.HEAVY: 0.3, UAVType.MEDIUM: 0.6, UAVType.LIGHT: 1.0},
    }

    # type_soft 下的可行类型：保留跨类型竞争，但禁止明显能力不足的组合
    # （例如轻型机承担 HIGH 任务）；mixed 则不做该约束，用于消融。
    FEASIBLE_TYPES = {
        FireRiskLevel.HIGH: {UAVType.HEAVY, UAVType.MEDIUM},
        FireRiskLevel.MEDIUM: {UAVType.HEAVY, UAVType.MEDIUM, UAVType.LIGHT},
        FireRiskLevel.LOW: {UAVType.HEAVY, UAVType.MEDIUM, UAVType.LIGHT},
    }

    def __init__(self, env: Environment, max_iterations: int = 10, enable_logging: bool = True,
                 enable_event_handling: bool = True, enable_swap: bool = True,
                 enable_replacement: bool = True, use_global_broadcast: bool = False,
                 fixed_weights=None, candidate_policy: str = 'type_strict',
                 reannounce_interval: float = 5.0):
        super().__init__(env, max_iterations)
        self.grid_map = env.grid_map
        self.enable_logging = enable_logging
        self.enable_event_handling = enable_event_handling
        self.enable_swap = enable_swap
        self.enable_replacement = enable_replacement
        self.use_global_broadcast = use_global_broadcast
        self.fixed_weights = fixed_weights
        if candidate_policy not in ('type_strict', 'type_soft', 'mixed'):
            raise ValueError("candidate_policy must be one of: type_strict, type_soft, mixed")
        self.candidate_policy = candidate_policy
        self.task_pool: Dict[int, Dict] = {}
        self.MAX_CANDIDATES = 50
        self.TIMEOUT_WAIT = 5
        self.SWAP_RADIUS = 400
        self.REPLACEMENT_RADIUS = 300

        self.performance_metrics.update({
            'timeout_triggers': 0,
            'swap_operations': 0,
            'replacement_operations': 0,
            'primary_broadcasts': 0,
            'fallback_broadcasts': 0
        })

        self.swap_events = []
        self.replacement_events = []
        self.event_communication_count = 0
        self._accelerated_fallback_fires = set()
        self._full_dispatch = False

        # 事件驱动广播缓存：首次/需求上升时广播；之后只让缓存候选投标，
        # 避免每个仿真步都重复广播（否则总通信不再是 O(MK)）。
        self._candidate_cache: Dict[int, List[int]] = {}
        self._last_broadcast_time: Dict[int, float] = {}
        # 定期刷新候选（质量优先）vs 仅按需刷新（通信优先，可设 inf）。
        self.REANNOUNCE_INTERVAL = reannounce_interval

        # 防振荡：同一火点的局部修复需要冷却时间，且有次数上限。
        self.REPAIR_COOLDOWN = 5.0
        self.MAX_REPAIRS_PER_FIRE = 6
        self._last_repair_time: Dict[int, float] = {}
        self._repair_counts: Dict[int, int] = {}
        self.oscillation_events = 0

    def assign_tasks(self, uavs: List[UAV], fires: List[Fire]) -> Dict[int, int]:
        self.performance_metrics.update({
            'timeout_triggers': 0,
            'primary_broadcasts': 0,
            'fallback_broadcasts': 0,
            'tasks_assigned': 0
        })
        self._initialize_task_pool(fires)

        assigned_uavs_this_call = set()

        for iteration in range(self.max_iterations):
            if not self.task_pool:
                break

            available_uavs = [u for u in uavs if u.status == UAVStatus.IDLE and u.is_active
                             and u.id not in assigned_uavs_this_call]

            if not available_uavs:
                break

            broadcast_results = self._two_level_broadcast(available_uavs)

            bids = self._collect_bids(broadcast_results)

            winners = self._determine_winners(bids, available_uavs)

            for fire_id, winner_list in winners.items():
                fire = self.task_pool[fire_id]['fire']
                for uav_id, utility in winner_list:
                    self._award_contract(uav_id, fire_id)
                    uav = self._get_uav_by_id(available_uavs, uav_id)
                    if uav:
                        uav.assign_target(fire_id, fire.position, self.env.current_time)
                        fire.add_assigned_uav(uav_id)
                        assigned_uavs_this_call.add(uav_id)
                        self._accelerated_fallback_fires.discard(fire_id)

            for fire_id in list(self.task_pool.keys()):
                task_info = self.task_pool[fire_id]
                fire = task_info['fire']
                if fire.is_extinguished or fire.required_resources <= 0:
                    del self.task_pool[fire_id]
                else:
                    if self._full_dispatch:
                        task_info['status'] = 'unassigned'
                    else:
                        task_info['status'] = 'assigned'
                    task_info['required_resources'] = fire.get_required_resources()
                    task_info['intensity'] = fire.intensity

            if not self.task_pool:
                break

        return self.active_contracts

    def _initialize_task_pool(self, fires: List[Fire]):
        old_info = self.task_pool
        old_timeouts = {
            fid: info.get('timeout_counter', 0)
            for fid, info in old_info.items()
        }
        for fid in self._accelerated_fallback_fires:
            old_timeouts[fid] = self.TIMEOUT_WAIT - 1
        self.task_pool = {}
        for fire in fires:
            if fire.is_extinguished:
                self._candidate_cache.pop(fire.id, None)
                self._last_broadcast_time.pop(fire.id, None)
                continue
            # 需求上升或风险升级时，旧候选集失效，强制重新广播。
            previous = old_info.get(fire.id)
            if previous is not None:
                demand_increased = fire.get_required_resources() > previous.get('required_resources', 0)
                risk_changed = fire.risk_level != previous.get('risk_level')
                if demand_increased or risk_changed:
                    self._candidate_cache.pop(fire.id, None)
                    self._last_broadcast_time.pop(fire.id, None)
            timeout = old_timeouts.get(fire.id, 0)
            self.task_pool[fire.id] = {
                'fire': fire,
                'status': 'unassigned',
                'assigned_to': None,
                'risk_level': fire.risk_level,
                'intensity': fire.intensity,
                'required_resources': fire.get_required_resources(),
                'broadcast_level': 'primary',
                'timeout_counter': timeout
            }

    def _two_level_broadcast(self, available_uavs: List[UAV]) -> Dict[int, List[UAV]]:
        broadcast_results = {}

        for fire_id, task_info in self.task_pool.items():
            if task_info['status'] != 'unassigned':
                continue

            fire = task_info['fire']
            risk_level = task_info['risk_level']

            # 已广播过：只让仍空闲的缓存候选投标，不重复广播。
            cached_ids = self._candidate_cache.get(fire_id)
            if cached_ids:
                cached_uavs = [u for u in available_uavs if u.id in cached_ids]
                if cached_uavs:
                    broadcast_results[fire_id] = cached_uavs
                    task_info['broadcast_level'] = 'cached'
                    continue
                # 缓存候选都忙/不可用，按重广播间隔刷新，避免每步广播。
                last_time = self._last_broadcast_time.get(fire_id, -1e9)
                if self.env.current_time - last_time < self.REANNOUNCE_INTERVAL:
                    continue

            target_uavs = self._get_target_uavs(risk_level, available_uavs, fire)

            if target_uavs:
                broadcast_results[fire_id] = target_uavs
                task_info['broadcast_level'] = 'primary'
                self._candidate_cache[fire_id] = [u.id for u in target_uavs]
                self._last_broadcast_time[fire_id] = self.env.current_time
                self.communication_count += len(target_uavs)
                self.broadcast_count += 1
                self.performance_metrics['primary_broadcasts'] += 1
            else:
                fallback_uavs = self._fallback_broadcast(fire_id, task_info, available_uavs)
                if fallback_uavs:
                    broadcast_results[fire_id] = fallback_uavs
                    task_info['broadcast_level'] = 'fallback'
                    self._candidate_cache[fire_id] = [u.id for u in fallback_uavs]
                    self._last_broadcast_time[fire_id] = self.env.current_time
                    self.communication_count += len(fallback_uavs)
                    self.performance_metrics['timeout_triggers'] += 1

        return broadcast_results

    def _get_target_uavs(self, risk_level: FireRiskLevel, available_uavs: List[UAV],
                         fire: Fire = None) -> List[UAV]:
        target_uavs = []

        if self.use_global_broadcast:
            target_uavs = list(available_uavs)
        elif self.candidate_policy == 'type_strict':
            if risk_level == FireRiskLevel.HIGH:
                target_uavs = [u for u in available_uavs
                              if u.uav_type == UAVType.HEAVY and u.status == UAVStatus.IDLE]
            elif risk_level == FireRiskLevel.MEDIUM:
                target_uavs = [u for u in available_uavs
                              if u.uav_type in [UAVType.MEDIUM, UAVType.LIGHT]
                              and u.status == UAVStatus.IDLE]
            else:
                target_uavs = [u for u in available_uavs
                              if u.uav_type == UAVType.LIGHT and u.status == UAVStatus.IDLE]
                if not target_uavs:
                    target_uavs = [u for u in available_uavs
                                  if u.uav_type in [UAVType.MEDIUM, UAVType.LIGHT]
                                  and u.status == UAVStatus.IDLE]
        else:
            compatibility = self.TYPE_COMPATIBILITY.get(risk_level, {})

            def _rank_key(uav: UAV):
                distance = 0.0
                if fire is not None:
                    distance = self.grid_map.euclidean_distance(
                        uav.position[0], uav.position[1],
                        fire.position[0], fire.position[1])
                if self.candidate_policy == 'type_soft':
                    return (-compatibility.get(uav.uav_type, 0.0), distance, uav.id)
                return (distance, uav.id)

            if self.candidate_policy == 'type_soft':
                feasible = self.FEASIBLE_TYPES.get(risk_level, set())
                candidates = [u for u in available_uavs
                              if u.status == UAVStatus.IDLE and u.uav_type in feasible]
            else:
                candidates = [u for u in available_uavs if u.status == UAVStatus.IDLE]
            target_uavs = sorted(candidates, key=_rank_key)

        return target_uavs[:self.MAX_CANDIDATES]

    def _fallback_broadcast(self, fire_id: int, task_info: Dict, available_uavs: List[UAV]) -> List[UAV]:
        task_info['timeout_counter'] += 1

        if task_info['timeout_counter'] >= self.TIMEOUT_WAIT:
            if task_info['risk_level'] == FireRiskLevel.HIGH:
                medium_uavs = [u for u in available_uavs
                              if u.uav_type == UAVType.MEDIUM and u.status == UAVStatus.IDLE]
                if medium_uavs:
                    self.performance_metrics['fallback_broadcasts'] += 1
                    return medium_uavs[:self.MAX_CANDIDATES]

                light_uavs = [u for u in available_uavs
                               if u.uav_type == UAVType.LIGHT and u.status == UAVStatus.IDLE]
                if light_uavs:
                    self.performance_metrics['fallback_broadcasts'] += 1
                    return light_uavs[:self.MAX_CANDIDATES]
            else:
                all_idle = [u for u in available_uavs
                           if u.status == UAVStatus.IDLE]
                if all_idle:
                    self.performance_metrics['fallback_broadcasts'] += 1
                    return all_idle[:self.MAX_CANDIDATES]

        return []

    def _collect_bids(self, broadcast_results: Dict[int, List[UAV]]) -> Dict[int, List]:
        bids: Dict[int, List] = {}

        for fire_id, target_uavs in broadcast_results.items():
            if fire_id not in self.task_pool:
                continue

            task_info = self.task_pool[fire_id]
            fire = task_info['fire']

            fire_bids = []
            for uav in target_uavs:
                utility = self._calculate_multi_factor_utility(uav, fire, task_info)
                if utility > 0:
                    fire_bids.append((uav.id, utility))

            if fire_bids:
                bids[fire_id] = fire_bids
                self.bid_count += len(fire_bids)
                self.communication_count += len(fire_bids)

        return bids

    def _calculate_multi_factor_utility(self, uav: UAV, fire: Fire, task_info: Dict) -> float:
        S_ij = self._calculate_suitability_factor(uav, fire, task_info)
        K_ij = self._calculate_resistance_factor(uav, fire, task_info)
        D_ij = self._calculate_distance_factor(uav, fire)

        risk_level = task_info['risk_level']

        if self.fixed_weights is not None:
            alpha, beta, gamma = self.fixed_weights
        else:
            weights = self.WEIGHT_CONFIG.get(risk_level, self.WEIGHT_CONFIG[FireRiskLevel.LOW])
            alpha = weights['alpha']
            beta = weights['beta']
            gamma = weights['gamma']

        utility = alpha * S_ij + beta * K_ij + gamma * D_ij

        return utility

    def _calculate_suitability_factor(self, uav: UAV, fire: Fire, task_info: Dict) -> float:
        T_i_max = uav.capacity / max(uav.resource_consumption, 0.1)
        T_j_est = task_info['required_resources'] / max(uav.resource_consumption, 0.1)

        if T_j_est <= 0:
            return 0.0

        suitability = min(1.0, T_i_max / T_j_est)

        return suitability

    def _calculate_resistance_factor(self, uav: UAV, fire: Fire, task_info: Dict) -> float:
        E_i = uav.resource_consumption
        intensity = task_info['intensity']

        if intensity <= 0:
            return 1.0

        resistance = E_i / intensity

        return min(1.0, resistance)

    def _calculate_distance_factor(self, uav: UAV, fire: Fire) -> float:
        distance = self.grid_map.euclidean_distance(
            uav.position[0], uav.position[1],
            fire.position[0], fire.position[1]
        )

        # 用“到达时间”而非原始距离归一化：d_max = speed * T_ref，
        # 使更快的平台在同等距离下获得更高分数（避免重型机因射程大而被过度偏爱）。
        reference_time = 20.0
        travel_time = distance / max(uav.speed, 1.0)
        distance_factor = 1.0 / (1.0 + travel_time / reference_time)

        return distance_factor

    def _determine_winners(self, bids: Dict[int, List], available_uavs: List[UAV]) -> Dict[int, List[Tuple[int, float]]]:
        """按风险优先级为每个火点分配“足够覆盖需求”的多架 UAV。

        原实现每个火点每轮只分配一架 UAV，导致大需求火点需要多轮才能覆盖，
        在重型机稀缺时明显吃亏。修订后按效用降序依次中标，直到累计容量覆盖
        required_resources，与 C4 的载荷/覆盖语义一致。
        """
        winners: Dict[int, List[Tuple[int, float]]] = {}
        assigned_uavs = set()

        sorted_tasks = sorted(bids.items(),
                          key=lambda x: self.RISK_LEVEL_MAP.get(self.task_pool[x[0]]['risk_level'], 0),
                          reverse=True)

        for fire_id, task_bids in sorted_tasks:
            task_info = self.task_pool.get(fire_id)
            if not task_info or task_info['status'] != 'unassigned':
                continue

            task_bids.sort(key=lambda x: x[1], reverse=True)
            required = max(task_info.get('required_resources', 0.0), 0.0)
            supplied = 0.0
            selected: List[Tuple[int, float]] = []

            for uav_id, utility in task_bids:
                if uav_id in assigned_uavs:
                    continue
                uav = self._get_uav_by_id(available_uavs, uav_id)
                if uav is None:
                    continue
                selected.append((uav_id, utility))
                assigned_uavs.add(uav_id)
                supplied += max(uav.current_resources, 0.0)
                if supplied >= required:
                    break

            if selected:
                winners[fire_id] = selected

        return winners

    def _award_contract(self, uav_id: int, fire_id: int):
        self.active_contracts[fire_id] = uav_id
        self.record_assignment(fire_id, uav_id)
        self.contract_count += 1
        self.communication_count += 1
        self.performance_metrics['tasks_assigned'] += 1

        if fire_id in self.task_pool:
            self.task_pool[fire_id]['status'] = 'assigned'
            self.task_pool[fire_id]['timeout_counter'] = 0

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

    def _repair_allowed(self, fire_id: int) -> bool:
        last_time = self._last_repair_time.get(fire_id, -1e9)
        if self.env.current_time - last_time < self.REPAIR_COOLDOWN:
            self.oscillation_events += 1
            return False
        if self._repair_counts.get(fire_id, 0) >= self.MAX_REPAIRS_PER_FIRE:
            return False
        return True

    def _record_repair(self, fire_id: int):
        self._last_repair_time[fire_id] = self.env.current_time
        self._repair_counts[fire_id] = self._repair_counts.get(fire_id, 0) + 1

    def handle_event(self, event_type: str, event_data: Dict) -> bool:
        if not self.enable_event_handling:
            self.event_response_log.append({
                'time': self.env.current_time,
                'event_type': event_type,
                'action': 'event_handling_disabled',
                'success': False
            })
            return False
        if event_type == 'fire_escalation' and not self.enable_swap:
            self.event_response_log.append({
                'time': self.env.current_time,
                'event_type': event_type,
                'action': 'swap_disabled',
                'success': False
            })
            return False
        if event_type == 'uav_failure' and not self.enable_replacement:
            self.event_response_log.append({
                'time': self.env.current_time,
                'event_type': event_type,
                'action': 'replacement_disabled',
                'success': False
            })
            return False
        if event_type == 'fire_escalation':
            return self.handle_fire_escalation(event_data)
        elif event_type == 'uav_failure':
            return self.handle_uav_failure(event_data)
        return False

    def handle_fire_escalation(self, event_data: Dict) -> bool:
        fire_id = event_data.get('fire_id')
        if fire_id is None:
            return False

        fire = self.env.fires.get(fire_id)
        if not fire:
            return False

        if not self._repair_allowed(fire_id):
            self.event_response_log.append({
                'time': self.env.current_time, 'event_type': 'fire_escalation',
                'fire_id': fire_id, 'action': 'cooldown_defer', 'success': False
            })
            return False

        all_uavs = list(self.env.uavs.values())
        current_assigned = [u for u in all_uavs
                           if u.target == fire_id and u.is_active
                           and u.status in (UAVStatus.MOVING_TO_TARGET, UAVStatus.EXTINGUISHING)]

        if not current_assigned:
            return False

        has_light = any(u.uav_type == UAVType.LIGHT for u in current_assigned)
        if not has_light:
            self.event_response_log.append({
                'time': self.env.current_time, 'event_type': 'fire_escalation',
                'fire_id': fire_id, 'action': 'no_light_uav_to_swap',
                'success': True
            })
            return True

        def _heavy_in_range(uavs, radius):
            result = []
            for u in uavs:
                if u.uav_type != UAVType.HEAVY or not u.is_active:
                    continue
                if u.status != UAVStatus.IDLE:
                    continue
                if u.id in [a.id for a in current_assigned]:
                    continue
                d = self.grid_map.euclidean_distance(
                    u.position[0], u.position[1],
                    fire.position[0], fire.position[1])
                if d <= radius:
                    result.append((u, d))
            return result

        level1 = _heavy_in_range(all_uavs, self.SWAP_RADIUS)
        level1.sort(key=lambda x: x[1])

        level2 = []
        if not level1:
            level2 = _heavy_in_range(all_uavs, float('inf'))
            level2.sort(key=lambda x: x[1])

        keep_light = has_light

        heavy_uav = None
        search_level = None

        if level1:
            heavy_uav, _ = level1[0]
            if keep_light:
                search_level = 'level1_local_idle_dual'
            else:
                search_level = 'level1_local_idle'
        elif level2:
            heavy_uav, _ = level2[0]
            if keep_light:
                search_level = 'level2_global_idle_dual'
            else:
                search_level = 'level2_global_idle'
        else:
            busy_heavy = [u for u in all_uavs
                         if u.uav_type == UAVType.HEAVY and u.is_active
                         and u.status != UAVStatus.IDLE
                         and u.target != fire_id
                         and u.id not in [a.id for a in current_assigned]]

            if busy_heavy:
                task_info = {
                    'fire': fire, 'risk_level': fire.risk_level,
                    'intensity': fire.intensity,
                    'required_resources': fire.get_required_resources()
                }
                best_heavy = None
                best_net_gain = -float('inf')

                for bh in busy_heavy:
                    gain = self._calculate_multi_factor_utility(bh, fire, task_info)
                    old_fire = self.env.fires.get(bh.target) if bh.target else None
                    if old_fire:
                        old_info = {
                            'fire': old_fire, 'risk_level': old_fire.risk_level,
                            'intensity': old_fire.intensity,
                            'required_resources': old_fire.get_required_resources()
                        }
                        loss = self._calculate_multi_factor_utility(bh, old_fire, old_info)
                    else:
                        loss = 0.0
                    net_gain = gain - loss
                    if net_gain > best_net_gain:
                        best_net_gain = net_gain
                        best_heavy = bh

                THRESHOLD = 0.0
                if best_heavy and best_net_gain > THRESHOLD:
                    heavy_uav = best_heavy
                    search_level = 'level3_dynamic_dual'
                    keep_light = True
                elif best_heavy:
                    heavy_uav = best_heavy
                    search_level = 'level3_dual_extinguish'
                    keep_light = True

        if heavy_uav is not None and not keep_light:
            for old_uav in current_assigned:
                if old_uav.uav_type == UAVType.HEAVY:
                    continue
                old_uav.status = UAVStatus.IDLE
                old_uav.target = None
                old_uav.target_position = None
                fire.remove_assigned_uav(old_uav.id)

            if heavy_uav.target is not None and heavy_uav.target != fire_id:
                old_f = self.env.fires.get(heavy_uav.target)
                if old_f:
                    old_f.remove_assigned_uav(heavy_uav.id)
                if heavy_uav.target in self.active_contracts:
                    del self.active_contracts[heavy_uav.target]
                self._accelerated_fallback_fires.add(heavy_uav.target)

            heavy_uav.assign_target(fire.id, fire.position, self.env.current_time)
            heavy_uav.schedule_delay = 0
            fire.add_assigned_uav(heavy_uav.id)
            self.active_contracts[fire.id] = heavy_uav.id
            self.record_assignment(fire.id, heavy_uav.id)

            self.swap_events.append({
                'time': self.env.current_time, 'fire_id': fire.id,
                'old_uav': [u.id for u in current_assigned if u.uav_type != UAVType.HEAVY],
                'new_uav': heavy_uav.id, 'reason': 'fire_escalation',
                'search_level': search_level
            })
            self.performance_metrics['swap_operations'] += 1
            self.event_communication_count += 3

            self.event_response_log.append({
                'time': self.env.current_time, 'event_type': 'fire_escalation',
                'fire_id': fire_id, 'action': 'swap', 'search_level': search_level,
                'success': True
            })
            self._record_repair(fire_id)
            return True

        elif heavy_uav is not None and keep_light:
            if heavy_uav.target is not None and heavy_uav.target != fire_id:
                old_f = self.env.fires.get(heavy_uav.target)
                if old_f:
                    old_f.remove_assigned_uav(heavy_uav.id)
                if heavy_uav.target in self.active_contracts:
                    del self.active_contracts[heavy_uav.target]
                self._accelerated_fallback_fires.add(heavy_uav.target)

            heavy_uav.assign_target(fire.id, fire.position, self.env.current_time)
            heavy_uav.schedule_delay = 0
            fire.add_assigned_uav(heavy_uav.id)
            self.active_contracts[fire.id] = heavy_uav.id
            self.record_assignment(fire.id, heavy_uav.id)

            self.swap_events.append({
                'time': self.env.current_time, 'fire_id': fire.id,
                'light_kept': [u.id for u in current_assigned if u.uav_type == UAVType.LIGHT],
                'new_uav': heavy_uav.id, 'reason': 'dual_extinguish',
                'search_level': search_level
            })
            self.performance_metrics['swap_operations'] += 1
            self.event_communication_count += 2

            self.event_response_log.append({
                'time': self.env.current_time, 'event_type': 'fire_escalation',
                'fire_id': fire_id, 'action': 'dual_extinguish',
                'search_level': search_level, 'success': True
            })
            self._record_repair(fire_id)
            return True

        task_info = self.task_pool.get(fire_id)
        if task_info:
            task_info['timeout_counter'] = 0

        self.event_response_log.append({
            'time': self.env.current_time, 'event_type': 'fire_escalation',
            'fire_id': fire_id, 'action': 'deferred_to_next_round',
            'success': False
        })
        return False

    def handle_uav_failure(self, event_data: Dict) -> bool:
        fire_id = event_data.get('fire_id')
        failed_uav_id = event_data.get('failed_uav_id')

        if fire_id is None:
            self.event_response_log.append({
                'time': self.env.current_time,
                'event_type': 'uav_failure',
                'failed_uav_id': failed_uav_id,
                'fire_id': None,
                'action': 'no_fire_affected',
                'success': True
            })
            return True

        fire = self.env.fires.get(fire_id)
        if not fire:
            self.event_response_log.append({
                'time': self.env.current_time,
                'event_type': 'uav_failure',
                'fire_id': fire_id,
                'failed_uav_id': failed_uav_id,
                'action': 'fire_not_found',
                'success': False
            })
            return False

        if not self._repair_allowed(fire_id):
            self.event_response_log.append({
                'time': self.env.current_time,
                'event_type': 'uav_failure',
                'fire_id': fire_id,
                'failed_uav_id': failed_uav_id,
                'action': 'cooldown_defer',
                'success': False
            })
            return False

        all_uavs = list(self.env.uavs.values())

        task_info = self.task_pool.get(fire.id)
        if not task_info:
            task_info = {
                'fire': fire,
                'risk_level': fire.risk_level,
                'intensity': fire.intensity,
                'required_resources': fire.get_required_resources()
            }

        def _search_candidates(uav_list: List[UAV], max_distance: float) -> List[Tuple[UAV, float, float]]:
            candidates = []
            for uav in uav_list:
                if not uav.is_active or uav.status != UAVStatus.IDLE:
                    continue
                if uav.id == failed_uav_id:
                    continue
                distance = self.grid_map.euclidean_distance(
                    uav.position[0], uav.position[1],
                    fire.position[0], fire.position[1]
                )
                if distance <= max_distance:
                    utility = self._calculate_multi_factor_utility(uav, fire, task_info)
                    if utility > 0:
                        candidates.append((uav, utility, distance))
            return candidates

        level1_candidates = _search_candidates(all_uavs, self.REPLACEMENT_RADIUS)

        level2_candidates = []
        if not level1_candidates:
            level2_candidates = _search_candidates(all_uavs, float('inf'))

        if level1_candidates:
            level1_candidates.sort(key=lambda x: (x[1], -x[2]), reverse=True)
            best_uav, best_utility, best_dist = level1_candidates[0]
            search_level = 'level1_local'

        elif level2_candidates:
            level2_candidates.sort(key=lambda x: (x[1], -x[2]), reverse=True)
            best_uav, best_utility, best_dist = level2_candidates[0]
            search_level = 'level2_global'

        else:
            self._accelerated_fallback_fires.add(fire_id)
            self.event_response_log.append({
                'time': self.env.current_time,
                'event_type': 'uav_failure',
                'fire_id': fire_id,
                'failed_uav_id': failed_uav_id,
                'action': 'accelerated_fallback',
                'success': True
            })
            return True

        if best_uav.target is not None and best_uav.target != fire_id:
            old_fire_obj = self.env.fires.get(best_uav.target)
            if old_fire_obj:
                old_fire_obj.remove_assigned_uav(best_uav.id)
            if best_uav.target in self.active_contracts:
                del self.active_contracts[best_uav.target]
            self._accelerated_fallback_fires.add(best_uav.target)

        best_uav.assign_target(fire_id, fire.position, self.env.current_time)
        best_uav.schedule_delay = 0
        fire.add_assigned_uav(best_uav.id)
        self.active_contracts[fire_id] = best_uav.id
        self.record_assignment(fire_id, best_uav.id)
        self._accelerated_fallback_fires.discard(fire_id)

        self.replacement_events.append({
            'time': self.env.current_time,
            'fire_id': fire_id,
            'failed_uav': failed_uav_id,
            'replacement_uav': best_uav.id,
            'distance': best_dist,
            'utility': best_utility,
            'search_level': search_level,
            'reason': 'uav_failure'
        })
        self.performance_metrics['replacement_operations'] += 1
        self.event_communication_count += len(level1_candidates) + len(level2_candidates) + 2

        self.event_response_log.append({
            'time': self.env.current_time,
            'event_type': 'uav_failure',
            'fire_id': fire_id,
            'failed_uav_id': failed_uav_id,
            'replacement_uav_id': best_uav.id,
            'distance': best_dist,
            'search_level': search_level,
            'action': 'replacement',
            'success': True
        })
        self._record_repair(fire_id)
        return True
