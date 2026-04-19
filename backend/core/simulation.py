"""
Traffic Control Simulation Engine
Orchestrates all robots, the lane graph, deadlock detection,
heatmap tracking, and performance metrics collection.
"""

from __future__ import annotations
import random
import time
from typing import Dict, List, Optional, Tuple

from .lane_graph import LaneGraph, create_warehouse_map
from .robot import Robot, RobotState, ROBOT_COLORS
from .pathfinding import astar
from .deadlock import DeadlockDetector
from .heatmap import LaneHeatmap


class SimulationMetrics:
    def __init__(self):
        self.tick: int = 0
        self.elapsed_time: float = 0.0
        self.robots_arrived: int = 0
        self.robots_active: int = 0
        self.total_deadlocks: int = 0
        self.total_replans: int = 0
        self.total_emergency_stops: int = 0
        self.avg_throughput: float = 0.0
        self.avg_delay: float = 0.0
        self.total_distance: float = 0.0
        self.total_completions: int = 0  # persists across respawns

    def to_dict(self):
        return {
            "tick": self.tick,
            "elapsed_time": round(self.elapsed_time, 2),
            "robots_arrived": self.robots_arrived,
            "robots_active": self.robots_active,
            "total_completions": self.total_completions,
            "total_deadlocks": self.total_deadlocks,
            "total_replans": self.total_replans,
            "total_emergency_stops": self.total_emergency_stops,
            "avg_throughput": round(self.avg_throughput, 3),
            "avg_delay": round(self.avg_delay, 2),
            "total_distance": round(self.total_distance, 2),
        }


class TrafficSimulation:
    """
    Main simulation loop.
    Tick-based at configurable dt.
    """

    DT = 0.1         # seconds per tick (doubled)
    HEATMAP_UPDATE_INTERVAL = 5  # ticks

    def __init__(self, num_robots: int = 10):
        self.graph = create_warehouse_map()
        self.robots: List[Robot] = []
        self.deadlock_detector = DeadlockDetector()
        self.heatmap = LaneHeatmap(self.graph)
        self.metrics = SimulationMetrics()
        self.tick = 0
        self.events: List[dict] = []
        self.paused = False
        self.speed_multiplier = 1.0

        self._spawn_robots(num_robots)

    def _get_spawn_nodes(self) -> List[str]:
        """Top row nodes (loading areas) for spawn"""
        return [nid for nid in self.graph.nodes if nid.startswith("R0")]

    def _get_goal_nodes(self) -> List[str]:
        """Bottom row nodes (storage areas) for goals"""
        return [nid for nid in self.graph.nodes if nid.startswith("R5")]

    def _spawn_robots(self, count: int):
        spawn_nodes = self._get_spawn_nodes()
        goal_nodes = self._get_goal_nodes()

        used_starts = []
        for i in range(count):
            color = ROBOT_COLORS[i % len(ROBOT_COLORS)]
            # Spread robots across different start positions
            start = spawn_nodes[i % len(spawn_nodes)]
            goal = random.choice(goal_nodes)
            while goal == start:
                goal = random.choice(goal_nodes)

            robot = Robot(f"R{i+1:02d}", start, goal, color)
            robot.spawn_tick = i * 3  # staggered spawn
            self.robots.append(robot)

        # Set initial positions
        for robot in self.robots:
            robot.set_position_from_node(self.graph)

    def start(self):
        """Initialize all robots"""
        for robot in self.robots:
            if robot.spawn_tick == 0:
                robot.plan_path(self.graph)
                robot.set_position_from_node(self.graph)

    def step(self) -> dict:
        """Advance simulation by one tick"""
        if self.paused:
            return self._build_state()

        self.tick += 1
        t = self.tick * self.DT

        # Spawn staggered robots
        for robot in self.robots:
            if robot.state == RobotState.IDLE and robot.spawn_tick == self.tick:
                robot.plan_path(self.graph)
                robot.set_position_from_node(self.graph)

        # Step all robots
        tick_events = []
        for robot in self.robots:
            event = robot.step(self.graph, self.robots, self.DT * self.speed_multiplier, self.tick)
            if event.get("event"):
                tick_events.append(event)

        # Deadlock detection every 15 ticks
        if self.tick % 15 == 0:
            resolved = self.deadlock_detector.detect_and_resolve(
                self.robots, self.graph, self.tick
            )
            if resolved:
                tick_events.append({"tick": self.tick, "event": "deadlocks_resolved", "robots": resolved})
                self.metrics.total_deadlocks += len(resolved)

        # Heatmap update
        if self.tick % self.HEATMAP_UPDATE_INTERVAL == 0:
            self.heatmap.update(self.tick)
            self.heatmap.apply_to_routing()

        # Respawn arrived robots with new goals
        self._handle_arrivals()

        # Update metrics
        self._update_metrics(t)

        return self._build_state()

    def _handle_arrivals(self):
        """Respawn robots that have arrived"""
        goal_nodes = self._get_goal_nodes()
        spawn_nodes = self._get_spawn_nodes()

        for robot in self.robots:
            if robot.state == RobotState.ARRIVED:
                self.metrics.total_completions += 1  # track before reset
                # Pick new start/goal
                new_start = robot.current_node
                if random.random() < 0.4:
                    new_goal = random.choice(spawn_nodes)
                else:
                    new_goal = random.choice(goal_nodes)
                while new_goal == new_start:
                    new_goal = random.choice(goal_nodes)

                robot.goal_node = new_goal
                robot.start_node = new_start
                robot.path = []
                robot.blocked_lanes.clear()
                robot.state = RobotState.IDLE
                robot.spawn_tick = self.tick + random.randint(2, 8)
                robot.arrival_tick = None

    def _update_metrics(self, t: float):
        self.metrics.tick = self.tick
        self.metrics.elapsed_time = t
        self.metrics.robots_arrived = self.metrics.total_completions
        self.metrics.robots_active = sum(
            1 for r in self.robots if r.state in (
                RobotState.MOVING, RobotState.WAITING, RobotState.EMERGENCY_STOP
            )
        )
        self.metrics.total_replans = sum(r.metrics.replan_count for r in self.robots)
        self.metrics.total_emergency_stops = sum(r.metrics.emergency_stops for r in self.robots)
        self.metrics.total_distance = sum(r.metrics.total_distance for r in self.robots)

        if t > 0:
            self.metrics.avg_throughput = self.metrics.total_completions / t
        total_wait = sum(r.metrics.wait_time for r in self.robots)
        n = len(self.robots)
        self.metrics.avg_delay = total_wait / n if n else 0

    def _build_state(self) -> dict:
        """Build full state snapshot for API"""
        return {
            "tick": self.tick,
            "robots": [r.to_dict() for r in self.robots],
            "graph": self.graph.to_dict(),
            "heatmap": self.heatmap.get_heatmap_data(),
            "hotspots": self.heatmap.get_hotspots(5),
            "metrics": self.metrics.to_dict(),
            "deadlock_history": self.deadlock_detector.detection_history[-10:],
        }

    def get_state(self) -> dict:
        return self._build_state()

    def set_speed(self, multiplier: float):
        self.speed_multiplier = max(0.1, min(5.0, multiplier))

    def toggle_pause(self):
        self.paused = not self.paused
        return self.paused

    def reset(self, num_robots: int = 10):
        self.__init__(num_robots)
        self.start()
