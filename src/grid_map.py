import math
from typing import Tuple
import random


class GridMap:
    def __init__(self, width: float = 1000.0, height: float = 1000.0):
        self.width = width
        self.height = height

    def is_valid_position(self, x: float, y: float) -> bool:
        return 0 <= x <= self.width and 0 <= y <= self.height

    def euclidean_distance(self, x1: float, y1: float, x2: float, y2: float) -> float:
        return math.sqrt((x2 - x1) ** 2 + (y2 - y1) ** 2)

    def random_position(self) -> Tuple[float, float]:
        return (random.uniform(0, self.width), random.uniform(0, self.height))