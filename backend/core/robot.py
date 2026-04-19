"""
Robot Agent
Full state machine for each robot including movement, safety behavior,
lane reservation, emergency stop, and replanning.
"""

from __future__ import annotations
import math
import time
import uuid
from dataclasses import dataclass, field
from enum import Enum
from typing import Dict, List, Optional, Tuple

from .lane_graph import LaneGraph, Lane
from .pathfinding import astar, path_to_lanes, find_alternative_path


class RobotState(str, Enum):
    IDLE = "idle"
    PLANNING = "planning"
    MOVING = "moving"
    WAITING = "waiting"          # Waiting for lane reservation
    EMERGENCY_STOP = "emergency_stop"
    REPLANNING = "replanning"
    ARRIVED = "arrived"
    DEADLOCKED = "deadlocked"


ROBOT_COLORS = [
    "#FF6B6B", "#4ECDC4", "#45B7D1", "#96CEB4",
    "#FFEAA7", "#DDA0DD", "#98D8C8", "#F7DC6F",
    "#BB8FCE", "#85C1E9", "#82E0AA", "#F0B27A",
]


@dataclass
class RobotMetrics:
    total_distance: float = 0.0
    total_time: float = 0.0
    wait_time: float = 0.0
    replan_count: int = 0
    emergency_stops: int = 0
    lanes_traversed: int = 0
    deadlocks_resolved: int = 0


class Robot:
    """
    Individual robot agent with:
    - State machine (idle → planning → moving → arrived)
    - Lane-aware speed control
    - Collision/following distance safety
    - Lane reservation management
    - Emergency stop
    - Dynamic replanning
    """

    SAFE_FOLLOWING_DIST = 40.0   # pixels
    EMERGENCY_STOP_DIST = 18.0

    def __init__(self, robot_id: str, start_node: str, goal_node: str, color: str = "#FF6B6B"):
        self.id = robot_id
        self.start_node = start_node
        self.goal_node = goal_node
        self.color = color

        # Position (interpolated between nodes)
        self.current_node: str = start_node
        self.next_node: Optional[str] = None
        self.x: float = 0.0
        self.y: float = 0.0
        self.progress: float = 0.0   # 0.0 → 1.0 along current edge

        # Path
        self.path: List[str] = []      # remaining node path
        self.full_path: List[str] = [] # complete planned path
        self.lane_path: List[str] = [] # lane id sequence

        # State
        self.state: RobotState = RobotState.IDLE
        self.speed: float = 0.0
        self.target_speed: float = 2.0
        self.current_lane_id: Optional[str] = None
        self.wait_ticks: int = 0
        self.blocked_lanes: set = set()

        # Metrics
        self.metrics = RobotMetrics()
        self.spawn_tick: int = 0
        self.arrival_tick: Optional[int] = None

    def set_position_from_node(self, graph: LaneGraph):
        node = graph.nodes.get(self.current_node)
        if node:
            self.x = node.x
            self.y = node.y

    def plan_path(self, graph: LaneGraph, avoid: set = None) -> bool:
        """Compute A* path to goal"""
        self.state = RobotState.PLANNING
        path = astar(graph, self.current_node, self.goal_node,
                     robot_id=self.id, avoid_lanes=avoid or self.blocked_lanes)
        if path and len(path) > 1:
            self.path = path[:]
            self.full_path = path[:]
            self.lane_path = path_to_lanes(graph, path)
            self.state = RobotState.MOVING
            self.next_node = self.path[1] if len(self.path) > 1 else None
            self.progress = 0.0
            return True
        elif path and len(path) == 1:
            # Already at goal
            self.state = RobotState.ARRIVED
            return True
        else:
            self.state = RobotState.WAITING
            return False

    def replan(self, graph: LaneGraph, block_lane: str = None) -> bool:
        """Dynamic replanning from current position"""
        if block_lane:
            self.blocked_lanes.add(block_lane)
        self.metrics.replan_count += 1
        self.state = RobotState.REPLANNING
        result = self.plan_path(graph, avoid=self.blocked_lanes)
        if not result:
            # Try without avoid set (maybe lanes cleared)
            self.blocked_lanes.clear()
            result = self.plan_path(graph)
        return result

    def request_lane_reservation(self, graph: LaneGraph, lane_id: str) -> bool:
        return graph.reserve_lane(lane_id, self.id)

    def release_current_lane(self, graph: LaneGraph):
        if self.current_lane_id:
            graph.release_lane(self.current_lane_id, self.id)
            # Decrement occupancy
            lane = graph.lanes.get(self.current_lane_id)
            if lane:
                lane.current_occupancy = max(0, lane.current_occupancy - 1)
            self.current_lane_id = None

    def compute_target_speed(self, graph: LaneGraph, robots: List["Robot"]) -> float:
        """
        Speed control considering:
        - Lane speed limit + safety
        - Congestion
        - Following distance to robot ahead
        """
        if not self.current_lane_id:
            return 2.0

        lane = graph.lanes.get(self.current_lane_id)
        if not lane:
            return 2.0

        base_speed = lane.effective_speed()

        # Check for robots meaningfully ahead on same lane
        lane_len = self._lane_length(graph)
        min_dist = float('inf')
        for other in robots:
            if other.id == self.id:
                continue
            if (other.current_lane_id == self.current_lane_id
                    and other.progress > self.progress + 0.05   # must be clearly ahead
                    and other.state not in (RobotState.IDLE, RobotState.ARRIVED)):
                dist = (other.progress - self.progress) * lane_len
                if dist < min_dist:
                    min_dist = dist

        e_stop = self.EMERGENCY_STOP_DIST
        safe_dist = self.SAFE_FOLLOWING_DIST

        # Emergency stop only if very close
        if min_dist < e_stop:
            if self.state != RobotState.EMERGENCY_STOP:
                self.state = RobotState.EMERGENCY_STOP
                self.metrics.emergency_stops += 1
            return 0.0

        # Safe following distance - slow proportionally
        if min_dist < safe_dist:
            factor = (min_dist - e_stop) / max(1.0, safe_dist - e_stop)
            if self.state == RobotState.EMERGENCY_STOP:
                self.state = RobotState.MOVING
            return base_speed * max(0.15, factor)

        if self.state == RobotState.EMERGENCY_STOP:
            self.state = RobotState.MOVING

        return base_speed

    def _lane_length(self, graph: LaneGraph) -> float:
        if not self.current_lane_id:
            return 100.0
        lane = graph.lanes.get(self.current_lane_id)
        if not lane:
            return 100.0
        n1 = graph.nodes.get(lane.from_node)
        n2 = graph.nodes.get(lane.to_node)
        if n1 and n2:
            return n1.distance_to(n2)
        return 100.0

    def step(self, graph: LaneGraph, robots: List["Robot"], dt: float, tick: int) -> dict:
        """
        Advance robot simulation by dt seconds.
        Returns event dict for logging.
        """
        event = {"robot_id": self.id, "tick": tick, "state": self.state.value, "event": None}

        if self.state in (RobotState.IDLE, RobotState.PLANNING, RobotState.ARRIVED):
            return event

        if self.state == RobotState.WAITING or self.state == RobotState.REPLANNING:
            self.wait_ticks += 1
            self.metrics.wait_time += dt
            # Retry every 10 ticks
            if self.wait_ticks % 10 == 0:
                if self.plan_path(graph):
                    self.wait_ticks = 0
                    event["event"] = "resumed"
            return event

        if self.state == RobotState.DEADLOCKED:
            # Force replan with random avoidance
            self.metrics.deadlocks_resolved += 1
            self.replan(graph)
            event["event"] = "deadlock_resolved"
            return event

        # MOVING or EMERGENCY_STOP
        if not self.path or len(self.path) < 2:
            if self.current_node == self.goal_node:
                self.state = RobotState.ARRIVED
                self.arrival_tick = tick
                self.release_current_lane(graph)
                event["event"] = "arrived"
            return event

        # Get next lane
        target_node = self.path[1]
        lane = graph.get_lane_between(self.current_node, target_node)

        if lane is None:
            # Broken path, replan
            self.replan(graph)
            event["event"] = "replan_broken_path"
            return event

        # Request reservation if needed
        if lane.requires_reservation and self.progress < 0.01:
            if not self.request_lane_reservation(graph, lane.id):
                self.state = RobotState.WAITING
                self.metrics.wait_time += dt
                event["event"] = "waiting_reservation"
                return event

        # Enter lane
        if self.progress < 0.01:
            # Check capacity
            if lane.current_occupancy >= lane.capacity and lane.id != self.current_lane_id:
                # Congestion: replan
                self.replan(graph, block_lane=lane.id)
                event["event"] = "replan_congestion"
                return event

            # Entering new lane
            if self.current_lane_id != lane.id:
                self.release_current_lane(graph)
                self.current_lane_id = lane.id
                lane.current_occupancy += 1
                lane.historical_usage += 1

        # Compute speed
        target_spd = self.compute_target_speed(graph, robots)
        # Smooth acceleration
        self.speed += (target_spd - self.speed) * min(1.0, dt * 3.0)

        if self.speed < 0.01:
            self.metrics.wait_time += dt
            return event

        # Advance progress
        lane_len = self._lane_length(graph)
        delta_progress = (self.speed * dt) / max(1.0, lane_len)
        self.progress += delta_progress

        # Interpolate position
        n1 = graph.nodes[self.current_node]
        n2 = graph.nodes[target_node]
        t = min(1.0, self.progress)
        self.x = n1.x + (n2.x - n1.x) * t
        self.y = n1.y + (n2.y - n1.y) * t

        # Update metrics
        self.metrics.total_distance += self.speed * dt

        # Reached next node
        if self.progress >= 1.0:
            # Update congestion
            graph.update_congestion(lane.id, max(0, lane.current_occupancy - 1))
            self.release_current_lane(graph)

            self.current_node = target_node
            self.path.pop(0)
            self.progress = 0.0
            self.metrics.lanes_traversed += 1

            if self.current_node == self.goal_node:
                self.state = RobotState.ARRIVED
                self.arrival_tick = tick
                event["event"] = "arrived"
            else:
                self.state = RobotState.MOVING

        return event

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "x": round(self.x, 2),
            "y": round(self.y, 2),
            "current_node": self.current_node,
            "next_node": self.next_node,
            "goal_node": self.goal_node,
            "state": self.state.value,
            "speed": round(self.speed, 3),
            "progress": round(self.progress, 3),
            "current_lane_id": self.current_lane_id,
            "color": self.color,
            "path": self.path[:],
            "metrics": {
                "total_distance": round(self.metrics.total_distance, 2),
                "wait_time": round(self.metrics.wait_time, 2),
                "replan_count": self.metrics.replan_count,
                "emergency_stops": self.metrics.emergency_stops,
                "lanes_traversed": self.metrics.lanes_traversed,
            }
        }
