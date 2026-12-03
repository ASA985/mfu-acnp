"""通信信道层：为任意调度器叠加丢包、延迟与带宽限制。

调度器本身仍按理想信道决策；本层在合同生成后模拟消息丢失/延迟/拥塞。
被丢弃的合同会在下一步重新协商，从而产生重传。
"""

import random
from typing import List, Dict

from .uav import UAV, UAVStatus
from .fire import Fire


class ChannelAwareScheduler:
    def __init__(self, scheduler, loss_rate: float = 0.0,
                 latency: float = 0.0, bandwidth: int = None,
                 disconnect_window=None, disconnect_fraction: float = 0.0,
                 rng: random.Random = None):
        self.scheduler = scheduler
        self.loss_rate = loss_rate
        self.latency = latency
        self.bandwidth = bandwidth
        # 间歇连接：在 disconnect_window 时间窗内，disconnect_fraction 比例的
        # UAV 暂时离线，其新合同被丢弃（近似链路中断/节点失联）。
        self.disconnect_window = disconnect_window
        self.disconnect_fraction = disconnect_fraction
        self._offline_ids = set()
        self._offline_initialized = False
        self.rng = rng or random.Random()
        self._history_len = 0
        self.dropped_contracts = 0
        self.delivered_contracts = 0

    def __getattr__(self, name):
        # 将 communication_count、active_contracts 等属性透传给内层调度器。
        return getattr(self.scheduler, name)

    def _cancel(self, fire_id: int, uav_id: int):
        env = self.scheduler.env
        uav = env.uavs.get(uav_id)
        fire = env.fires.get(fire_id)
        if uav is not None and uav.target == fire_id:
            uav.target = None
            uav.target_position = None
            uav.status = UAVStatus.IDLE
            uav.schedule_delay = 0.0
        if fire is not None:
            fire.remove_assigned_uav(uav_id)
        if self.scheduler.active_contracts.get(fire_id) == uav_id:
            del self.scheduler.active_contracts[fire_id]

    def assign_tasks(self, uavs: List[UAV], fires: List[Fire]) -> Dict[int, int]:
        result = self.scheduler.assign_tasks(uavs, fires)

        new_assignments = self.scheduler.assignment_history[self._history_len:]
        self._history_len = len(self.scheduler.assignment_history)

        # 间歇连接：时间窗内部分 UAV 离线，其新合同视为不可达而丢弃。
        if self.disconnect_window is not None and self.disconnect_fraction > 0:
            start, end = self.disconnect_window
            now = self.scheduler.env.current_time
            if start <= now <= end:
                if not self._offline_initialized:
                    ids = [u.id for u in self.scheduler.env.uavs.values()]
                    k = int(round(len(ids) * self.disconnect_fraction))
                    self._offline_ids = set(self.rng.sample(ids, k))
                    self._offline_initialized = True
                if self._offline_ids:
                    kept = []
                    for fire_id, uav_id in new_assignments:
                        if uav_id in self._offline_ids:
                            self.dropped_contracts += 1
                            self._cancel(fire_id, uav_id)
                        else:
                            kept.append((fire_id, uav_id))
                    new_assignments = kept

        # 带宽限制：单步最多交付 B 个合同，超出部分丢弃并在后续重试。
        if self.bandwidth is not None and len(new_assignments) > self.bandwidth:
            overflow = new_assignments[self.bandwidth:]
            new_assignments = new_assignments[:self.bandwidth]
            for fire_id, uav_id in overflow:
                self.dropped_contracts += 1
                self._cancel(fire_id, uav_id)

        for fire_id, uav_id in new_assignments:
            if self.rng.random() < self.loss_rate:
                self.dropped_contracts += 1
                self._cancel(fire_id, uav_id)
                continue
            self.delivered_contracts += 1
            if self.latency:
                uav = self.scheduler.env.uavs.get(uav_id)
                if uav is not None and uav.status == UAVStatus.MOVING_TO_TARGET:
                    uav.schedule_delay += self.latency

        return result
