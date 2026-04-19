"""
Lane-Aware Pathfinding
A* algorithm with lane-aware cost functions including congestion,
safety levels, and reservation constraints.
"""

from __future__ import annotations
import heapq
import math
from typing import Dict, List, Optional, Tuple

from .lane_graph import LaneGraph, Lane, Node


def heuristic(n1: Node, n2: Node) -> float:
    """Euclidean distance heuristic"""
    return math.sqrt((n1.x - n2.x) ** 2 + (n1.y - n2.y) ** 2)


def astar(
    graph: LaneGraph,
    start: str,
    goal: str,
    robot_id: str = None,
    avoid_lanes: set = None,
    prefer_fast: bool = True,
) -> Optional[List[str]]:
    """
    A* pathfinding returning list of node IDs.
    
    Cost function considers:
    - Physical distance
    - Lane congestion
    - Safety level
    - Capacity constraints
    - Lane type penalties
    """
    if start == goal:
        return [start]
    if start not in graph.nodes or goal not in graph.nodes:
        return None

    avoid_lanes = avoid_lanes or set()
    goal_node = graph.nodes[goal]

    # (f_cost, g_cost, node_id, path)
    open_heap = []
    start_node = graph.nodes[start]
    h = heuristic(start_node, goal_node)
    heapq.heappush(open_heap, (h, 0.0, start, [start]))

    visited: Dict[str, float] = {}

    while open_heap:
        f, g, current, path = heapq.heappop(open_heap)

        if current == goal:
            return path

        if current in visited and visited[current] <= g:
            continue
        visited[current] = g

        for neighbor_id, lane in graph.neighbors(current):
            if lane.id in avoid_lanes:
                continue

            # Skip full lanes (unless robot already reserved it)
            if not lane.is_available(robot_id):
                continue

            # Edge cost = physical distance * routing_cost_multiplier
            curr_node = graph.nodes[current]
            nbr_node = graph.nodes[neighbor_id]
            dist = curr_node.distance_to(nbr_node)
            edge_cost = dist * lane.routing_cost()

            new_g = g + edge_cost
            if neighbor_id in visited and visited[neighbor_id] <= new_g:
                continue

            h = heuristic(nbr_node, goal_node)
            new_f = new_g + h
            heapq.heappush(open_heap, (new_f, new_g, neighbor_id, path + [neighbor_id]))

    return None  # No path found


def find_alternative_path(
    graph: LaneGraph,
    start: str,
    goal: str,
    robot_id: str,
    blocked_lanes: set,
) -> Optional[List[str]]:
    """Find path avoiding specified blocked/congested lanes"""
    return astar(graph, start, goal, robot_id=robot_id, avoid_lanes=blocked_lanes)


def path_to_lanes(graph: LaneGraph, path: List[str]) -> List[str]:
    """Convert node path to list of lane IDs"""
    lane_ids = []
    for i in range(len(path) - 1):
        lane = graph.get_lane_between(path[i], path[i + 1])
        if lane:
            lane_ids.append(lane.id)
    return lane_ids


def path_cost(graph: LaneGraph, path: List[str]) -> float:
    """Calculate total routing cost of a path"""
    total = 0.0
    for i in range(len(path) - 1):
        lane = graph.get_lane_between(path[i], path[i + 1])
        if lane:
            n1 = graph.nodes[path[i]]
            n2 = graph.nodes[path[i + 1]]
            total += n1.distance_to(n2) * lane.routing_cost()
    return total
