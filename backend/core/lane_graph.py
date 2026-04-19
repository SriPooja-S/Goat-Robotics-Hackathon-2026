"""
Lane Graph Model
Graph-based representation of the warehouse map with nodes as waypoints
and edges as lanes. Supports directed/undirected lanes with full metadata.
"""

from __future__ import annotations
import json
import math
import random
from dataclasses import dataclass, field, asdict
from enum import Enum
from typing import Dict, List, Optional, Tuple, Set


class LaneType(str, Enum):
    NORMAL = "normal"
    NARROW = "narrow"
    INTERSECTION = "intersection"
    HUMAN_ZONE = "human_zone"


class SafetyLevel(str, Enum):
    LOW = "low"        # Open areas, fast movement allowed
    MEDIUM = "medium"  # Standard warehouse lanes
    HIGH = "high"      # Near humans or critical zones


@dataclass
class Node:
    id: str
    x: float
    y: float
    label: str = ""
    is_intersection: bool = False

    def distance_to(self, other: "Node") -> float:
        return math.sqrt((self.x - other.x) ** 2 + (self.y - other.y) ** 2)

    def to_dict(self):
        return asdict(self)


@dataclass
class Lane:
    id: str
    from_node: str
    to_node: str
    directed: bool = True
    max_speed: float = 2.0          # m/s
    safety_level: SafetyLevel = SafetyLevel.MEDIUM
    lane_type: LaneType = LaneType.NORMAL
    congestion_score: float = 0.0   # 0.0 - 1.0
    historical_usage: int = 0
    capacity: int = 2               # max robots at once
    current_occupancy: int = 0
    reserved_by: Optional[str] = None  # robot_id that reserved
    requires_reservation: bool = False
    weight: float = 1.0             # routing cost multiplier

    def effective_speed(self) -> float:
        """Speed adjusted for congestion and safety"""
        speed = self.max_speed
        # Reduce for congestion
        speed *= (1.0 - 0.6 * self.congestion_score)
        # Reduce for safety level
        if self.safety_level == SafetyLevel.HIGH:
            speed *= 0.5
        elif self.safety_level == SafetyLevel.MEDIUM:
            speed *= 0.75
        return max(15.0, speed)

    def is_available(self, robot_id: str = None) -> bool:
        if self.requires_reservation:
            if self.reserved_by is None:
                return True
            return self.reserved_by == robot_id
        return self.current_occupancy < self.capacity

    def routing_cost(self) -> float:
        """Composite cost for pathfinding"""
        base = self.weight
        congestion_penalty = 1 + 2 * self.congestion_score
        safety_penalty = {"low": 1.0, "medium": 1.2, "high": 2.0}[self.safety_level.value]
        availability = 1.0 if self.current_occupancy < self.capacity else 5.0
        return base * congestion_penalty * safety_penalty * availability

    def to_dict(self):
        d = asdict(self)
        d['safety_level'] = self.safety_level.value
        d['lane_type'] = self.lane_type.value
        return d


class LaneGraph:
    """
    Core graph structure for the warehouse map.
    Nodes = waypoints/locations
    Edges = lanes with full metadata
    """

    def __init__(self):
        self.nodes: Dict[str, Node] = {}
        self.lanes: Dict[str, Lane] = {}
        self._adjacency: Dict[str, List[str]] = {}  # node_id -> [lane_ids]

    def add_node(self, node: Node):
        self.nodes[node.id] = node
        if node.id not in self._adjacency:
            self._adjacency[node.id] = []

    def add_lane(self, lane: Lane):
        self.lanes[lane.id] = lane
        self._adjacency.setdefault(lane.from_node, []).append(lane.id)
        if not lane.directed:
            # For undirected, create reverse adjacency
            self._adjacency.setdefault(lane.to_node, []).append(lane.id)

    def get_lanes_from(self, node_id: str) -> List[Lane]:
        lane_ids = self._adjacency.get(node_id, [])
        lanes = []
        for lid in lane_ids:
            lane = self.lanes[lid]
            # For undirected lanes, check direction
            if lane.from_node == node_id or not lane.directed:
                lanes.append(lane)
        return lanes

    def get_lane_between(self, from_node: str, to_node: str) -> Optional[Lane]:
        for lane in self.get_lanes_from(from_node):
            if lane.to_node == to_node or (not lane.directed and lane.from_node == to_node):
                return lane
        return None

    def neighbors(self, node_id: str) -> List[Tuple[str, Lane]]:
        """Return (neighbor_node_id, lane) pairs"""
        result = []
        for lane in self.get_lanes_from(node_id):
            if lane.from_node == node_id:
                result.append((lane.to_node, lane))
            elif not lane.directed and lane.to_node == node_id:
                result.append((lane.from_node, lane))
        return result

    def update_congestion(self, lane_id: str, occupancy: int):
        lane = self.lanes.get(lane_id)
        if lane:
            lane.current_occupancy = occupancy
            lane.congestion_score = min(1.0, occupancy / max(1, lane.capacity))
            lane.historical_usage += 1

    def reserve_lane(self, lane_id: str, robot_id: str) -> bool:
        lane = self.lanes.get(lane_id)
        if lane and lane.requires_reservation:
            if lane.reserved_by is None or lane.reserved_by == robot_id:
                lane.reserved_by = robot_id
                return True
            return False
        return True  # No reservation needed

    def release_lane(self, lane_id: str, robot_id: str):
        lane = self.lanes.get(lane_id)
        if lane and lane.reserved_by == robot_id:
            lane.reserved_by = None

    def to_dict(self):
        return {
            "nodes": {nid: n.to_dict() for nid, n in self.nodes.items()},
            "lanes": {lid: l.to_dict() for lid, l in self.lanes.items()},
        }


def create_warehouse_map() -> LaneGraph:
    """
    Create a realistic warehouse map with:
    - Main horizontal corridors (fast lanes)
    - Vertical connector lanes
    - Intersection zones
    - Loading/unloading areas (human zones)
    - Narrow access lanes to shelves
    """
    g = LaneGraph()

    # Grid: 8 columns x 6 rows of waypoints
    # Naming: R{row}C{col}
    rows, cols = 6, 8
    spacing_x, spacing_y = 100, 85

    # Add nodes
    for r in range(rows):
        for c in range(cols):
            nid = f"R{r}C{c}"
            x = 60 + c * spacing_x
            y = 60 + r * spacing_y
            is_intersection = (r in [2, 3] and c in [2, 4, 6]) or (r in [0, 5])
            label = ""
            if r == 0:
                label = f"Loading-{c}"
            elif r == 5:
                label = f"Storage-{c}"
            g.add_node(Node(nid, x, y, label, is_intersection))

    lane_counter = 0

    def add_lane(fn, tn, directed=True, max_speed=2.0, safety=SafetyLevel.MEDIUM,
                 ltype=LaneType.NORMAL, capacity=2, requires_res=False):
        nonlocal lane_counter
        lid = f"L{lane_counter:04d}"
        lane_counter += 1
        lane = Lane(
            id=lid, from_node=fn, to_node=tn, directed=directed,
            max_speed=max_speed, safety_level=safety,
            lane_type=ltype, capacity=capacity,
            requires_reservation=requires_res
        )
        g.add_lane(lane)
        return lid

    # Horizontal main corridors (rows 1 and 4 = fast bidirectional highways)
    for r in [1, 4]:
        for c in range(cols - 1):
            fn, tn = f"R{r}C{c}", f"R{r}C{c+1}"
            add_lane(fn, tn, directed=False, max_speed=400.0,
                     safety=SafetyLevel.LOW, ltype=LaneType.NORMAL, capacity=3)

    # Row 0 and 5 (human zones near loading/storage)
    for r in [0, 5]:
        for c in range(cols - 1):
            fn, tn = f"R{r}C{c}", f"R{r}C{c+1}"
            add_lane(fn, tn, directed=False, max_speed=150.0,
                     safety=SafetyLevel.HIGH, ltype=LaneType.HUMAN_ZONE, capacity=1)

    # Middle rows (2 and 3) - standard lanes
    for r in [2, 3]:
        for c in range(cols - 1):
            fn, tn = f"R{r}C{c}", f"R{r}C{c+1}"
            lt = LaneType.INTERSECTION if c in [2, 4, 6] else LaneType.NORMAL
            add_lane(fn, tn, directed=False, max_speed=300.0,
                     safety=SafetyLevel.MEDIUM, ltype=lt, capacity=2)

    # Vertical connectors
    for c in range(cols):
        for r in range(rows - 1):
            fn, tn = f"R{r}C{c}", f"R{r+1}C{c}"
            # Narrow lanes at shelf columns (odd cols 1,3,5,7)
            if c % 2 == 1:
                add_lane(fn, tn, directed=True, max_speed=200.0,
                         safety=SafetyLevel.MEDIUM, ltype=LaneType.NARROW,
                         capacity=1, requires_res=True)
            else:
                # Main vertical arteries at even cols
                is_crit = c in [2, 4, 6]
                add_lane(fn, tn, directed=False, max_speed=350.0,
                         safety=SafetyLevel.LOW if not is_crit else SafetyLevel.MEDIUM,
                         ltype=LaneType.INTERSECTION if is_crit else LaneType.NORMAL,
                         capacity=2, requires_res=is_crit)

    return g
