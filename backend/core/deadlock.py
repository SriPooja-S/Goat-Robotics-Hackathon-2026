"""
Deadlock Detection and Resolution
Detects cyclic waiting patterns among robots and resolves them
using priority-based preemption and forced replanning.
"""

from __future__ import annotations
from typing import Dict, List, Optional, Set, Tuple
from collections import defaultdict

from .robot import Robot, RobotState


class DeadlockDetector:
    """
    Detects deadlocks using a wait-for graph.
    A deadlock occurs when there is a cycle:
      Robot A waits for Robot B's lane
      Robot B waits for Robot C's lane
      Robot C waits for Robot A's lane
    """

    def __init__(self):
        self.detection_history: List[dict] = []
        self.resolution_count: int = 0

    def build_wait_for_graph(self, robots: List[Robot]) -> Dict[str, Set[str]]:
        """
        Build wait-for graph: robot_id -> set of robot_ids it's waiting on
        """
        # Map: lane_id -> robot_id (who occupies it)
        lane_occupant: Dict[str, str] = {}
        for robot in robots:
            if robot.current_lane_id and robot.state == RobotState.MOVING:
                lane_occupant[robot.current_lane_id] = robot.id

        # Map: robot_id -> lane_id it wants next
        wait_for: Dict[str, Set[str]] = defaultdict(set)

        for robot in robots:
            if robot.state not in (RobotState.WAITING, RobotState.EMERGENCY_STOP):
                continue
            if len(robot.path) < 2:
                continue

            # What lane does this robot need?
            from .lane_graph import LaneGraph  # avoid circular at module level
            # We'll pass graph in detect()
            # For now just store the target node
            pass

        return wait_for

    def detect_cycles(self, wait_for: Dict[str, Set[str]]) -> List[List[str]]:
        """DFS cycle detection on wait-for graph"""
        visited: Set[str] = set()
        rec_stack: Set[str] = set()
        cycles: List[List[str]] = []

        def dfs(node: str, path: List[str]):
            visited.add(node)
            rec_stack.add(node)
            path.append(node)

            for neighbor in wait_for.get(node, set()):
                if neighbor not in visited:
                    dfs(neighbor, path)
                elif neighbor in rec_stack:
                    # Found cycle
                    cycle_start = path.index(neighbor)
                    cycles.append(path[cycle_start:])

            path.pop()
            rec_stack.discard(node)

        for node in list(wait_for.keys()):
            if node not in visited:
                dfs(node, [])

        return cycles

    def detect_and_resolve(self, robots: List[Robot], graph, tick: int) -> List[str]:
        """
        Main entry point: detect deadlocks and resolve them.
        Returns list of robot IDs that were resolved.
        """
        resolved = []

        # Build occupancy map
        lane_occupants: Dict[str, List[str]] = defaultdict(list)
        for robot in robots:
            if robot.current_lane_id:
                lane_occupants[robot.current_lane_id].append(robot.id)

        # Find robots waiting for same lanes (potential deadlock)
        waiting_robots = [r for r in robots if r.state in (
            RobotState.WAITING, RobotState.EMERGENCY_STOP
        ) and r.wait_ticks > 20]

        if len(waiting_robots) < 2:
            return resolved

        # Simple deadlock heuristic: multiple robots waiting for each other
        # Find robots mutually blocking each other
        robot_map = {r.id: r for r in robots}
        wait_for: Dict[str, Set[str]] = defaultdict(set)

        for robot in waiting_robots:
            if len(robot.path) < 2:
                continue
            target = robot.path[1] if len(robot.path) > 1 else None
            if not target:
                continue
            lane = graph.get_lane_between(robot.current_node, target)
            if not lane:
                continue
            # Who is in the lane robot needs?
            for occupant_id in lane_occupants.get(lane.id, []):
                if occupant_id != robot.id:
                    wait_for[robot.id].add(occupant_id)

        # Detect cycles
        cycles = self.detect_cycles(wait_for)

        for cycle in cycles:
            if len(cycle) < 2:
                continue

            # Resolve: pick lowest-priority robot (most replan attempts) to replan
            cycle_robots = [robot_map[rid] for rid in cycle if rid in robot_map]
            if not cycle_robots:
                continue

            # Robot with fewest metrics gets priority (must yield)
            victim = min(cycle_robots, key=lambda r: r.metrics.replan_count)
            victim.state = RobotState.DEADLOCKED
            victim.wait_ticks = 0
            resolved.append(victim.id)

            self.resolution_count += 1
            self.detection_history.append({
                "tick": tick,
                "cycle": cycle,
                "resolved_robot": victim.id
            })

        # Also handle long-waiting robots (heuristic deadlock)
        for robot in robots:
            if robot.wait_ticks > 60 and robot.state == RobotState.WAITING:
                robot.state = RobotState.DEADLOCKED
                robot.wait_ticks = 0
                resolved.append(robot.id)

        return resolved
