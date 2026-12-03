from enum import Enum
from typing import Optional, Dict, List
import random
import math


class FireRiskLevel(Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class FireStatus(Enum):
    NOT_BURNING = "not_burning"
    BURNING = "burning"
    EXTINGUISHED = "extinguished"
    REIGNITED = "reignited"


class Fire:
    RISK_CONFIG = {
        FireRiskLevel.LOW: {
            'resources_max': 50,
            'intensity_growth': 1.0,
            'radius': 10,
            'spread_rate': 0.3,
        },
        FireRiskLevel.MEDIUM: {
            'resources_max': 100,
            'intensity_growth': 5.0,
            'radius': 15,
            'spread_rate': 0.5,
        },
        FireRiskLevel.HIGH: {
            'resources_max': 200,
            'intensity_growth': 8.0,
            'radius': 20,
            'spread_rate': 0.8,
        }
    }

    RISK_NUMERIC = {
        FireRiskLevel.LOW: 1,
        FireRiskLevel.MEDIUM: 2,
        FireRiskLevel.HIGH: 3,
    }

    def __init__(self, x: float, y: float, risk_level: FireRiskLevel = FireRiskLevel.LOW,
                 fire_id: Optional[int] = None, growth_model: str = 'linear',
                 suppression_intensity_rate: float = 0.0, terrain_factor: float = 1.0):
        self.id = fire_id if fire_id is not None else random.randint(1000, 9999)
        # 火模型开关：'linear'（原模型）/'logistic'/'exponential'。
        self.growth_model = growth_model
        # 灭火同时降低强度的系数（0 表示仅扣减 required_resources，保持旧行为）。
        self.suppression_intensity_rate = suppression_intensity_rate
        # 地形/坡度对增长与蔓延的乘性因子。
        self.terrain_factor = terrain_factor
        self.position = (round(x, 2), round(y, 2))
        self.risk_level = risk_level
        # 真实风险等级（用于感知不确定性实验；默认与 risk_level 相同）。
        self.true_risk_level = risk_level
        config = self.RISK_CONFIG[risk_level]

        self.resources_max = config['resources_max']
        self.required_resources = random.randint(self.resources_max // 2, self.resources_max)
        self.initial_required_resources = self.required_resources

        self.intensity_growth = config['intensity_growth']
        self.radius = config['radius']
        self.spread_rate = config['spread_rate']

        self.max_intensity = float(self.resources_max)
        self.intensity = random.uniform(1.0, min(5.0, self.max_intensity * 0.1))

        self.status = FireStatus.BURNING
        self.is_extinguished = False

        self.assigned_uavs: List[int] = []
        self.extinguish_start_time: Optional[float] = None
        self.extinguish_end_time: Optional[float] = None

        self.cumulative_loss = 0.0
        self.total_suppressant_received = 0.0

    def get_required_resources(self) -> float:
        return self.required_resources

    def extinguish(self, amount: float) -> bool:
        self.required_resources -= amount
        self.total_suppressant_received += amount
        # 修订模型：灭火不仅扣减需求，还按比例降低强度；旧模型此系数为 0。
        if self.suppression_intensity_rate > 0:
            self.intensity = max(1.0, self.intensity - amount * self.suppression_intensity_rate)
        if self.required_resources <= 0:
            self.required_resources = 0
            self.status = FireStatus.EXTINGUISHED
            self.is_extinguished = True
            return True
        return False

    def intensify(self, dt: float = 1.0, factor: float = 1.0):
        if self.status == FireStatus.BURNING and not self.is_extinguished:
            if self.growth_model == 'logistic':
                delta = (self.intensity_growth
                         * max(0.0, 1.0 - self.intensity / max(self.max_intensity, 1e-9))
                         * dt)
            elif self.growth_model == 'exponential':
                delta = 0.05 * self.intensity_growth * self.intensity * dt
            else:
                delta = self.intensity_growth * dt
            self.intensity += delta * factor
            if self.intensity >= self.max_intensity:
                self.intensity = self.max_intensity

    def spread(self, dt: float = 1.0, factor: float = 1.0):
        if self.status == FireStatus.BURNING and not self.is_extinguished:
            self.radius += self.spread_rate * factor * dt

    def update(self, time: float, weather: Optional[Dict] = None):
        if self.status == FireStatus.BURNING and not self.is_extinguished:
            weather = weather or {}
            wind_speed = weather.get('wind_speed', weather.get('wind', 0.0))
            wind_factor = 1.0 + 0.02 * max(0.0, wind_speed)
            environmental_factor = self.terrain_factor * wind_factor

            self.intensify(1.0, environmental_factor)
            self.spread(1.0, environmental_factor)
            self.cumulative_loss += self.intensity * self.radius

            temperature = weather.get('temperature', 25.0)
            humidity = weather.get('humidity', 50.0)
            temp_factor = max(0.5, (temperature - 20) / 10)
            humidity_factor = max(0.5, (100 - humidity) / 50)
            self.intensity = min(
                self.max_intensity,
                self.intensity * (1 + 0.01 * temp_factor * humidity_factor)
            )

    def get_fire_loss(self) -> float:
        if self.is_extinguished:
            return self.cumulative_loss
        return self.cumulative_loss + self.intensity * self.radius

    def add_assigned_uav(self, uav_id: int):
        if uav_id not in self.assigned_uavs:
            self.assigned_uavs.append(uav_id)

    def remove_assigned_uav(self, uav_id: int):
        if uav_id in self.assigned_uavs:
            self.assigned_uavs.remove(uav_id)
