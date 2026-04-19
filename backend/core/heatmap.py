"""
Lane Heatmap
Tracks real-time and historical lane usage.
Identifies congestion hotspots and informs routing decisions.
"""

from __future__ import annotations
from collections import defaultdict, deque
from typing import Dict, List, Tuple
import math

from .lane_graph import LaneGraph


class LaneHeatmap:
    """
    Tracks:
    - Real-time occupancy per lane
    - Historical usage frequency
    - Rolling congestion window (last N ticks)
    - Hotspot identification
    """

    WINDOW_SIZE = 100  # ticks for rolling average

    def __init__(self, graph: LaneGraph):
        self.graph = graph
        self.realtime_occupancy: Dict[str, int] = defaultdict(int)
        self.cumulative_usage: Dict[str, int] = defaultdict(int)
        self.rolling_window: Dict[str, deque] = {
            lid: deque(maxlen=self.WINDOW_SIZE)
            for lid in graph.lanes
        }
        self.tick_history: List[dict] = []
        self.max_usage: int = 1  # for normalization

    def update(self, tick: int):
        """Record current state of all lanes"""
        snapshot = {}
        for lid, lane in self.graph.lanes.items():
            occ = lane.current_occupancy
            self.realtime_occupancy[lid] = occ
            self.cumulative_usage[lid] += lane.historical_usage
            self.rolling_window[lid].append(occ)
            snapshot[lid] = occ

        # Update max for normalization
        if snapshot:
            self.max_usage = max(1, max(
                self.graph.lanes[lid].historical_usage
                for lid in self.graph.lanes
            ))

    def get_congestion_score(self, lane_id: str) -> float:
        """0.0-1.0 congestion based on rolling average"""
        window = self.rolling_window.get(lane_id)
        if not window:
            return 0.0
        avg = sum(window) / len(window)
        lane = self.graph.lanes.get(lane_id)
        if not lane:
            return 0.0
        return min(1.0, avg / max(1, lane.capacity))

    def get_hotspots(self, top_n: int = 5) -> List[Tuple[str, float]]:
        """Return top N congested lanes"""
        scores = [
            (lid, self.get_congestion_score(lid))
            for lid in self.graph.lanes
        ]
        scores.sort(key=lambda x: x[1], reverse=True)
        return scores[:top_n]

    def get_heatmap_data(self) -> Dict[str, dict]:
        """Full heatmap data for visualization"""
        data = {}
        for lid, lane in self.graph.lanes.items():
            usage_norm = lane.historical_usage / self.max_usage
            congestion = self.get_congestion_score(lid)
            heat = 0.4 * congestion + 0.6 * usage_norm

            data[lid] = {
                "lane_id": lid,
                "realtime_occupancy": self.realtime_occupancy.get(lid, 0),
                "historical_usage": lane.historical_usage,
                "congestion_score": round(congestion, 3),
                "heat_value": round(min(1.0, heat), 3),
                "from_node": lane.from_node,
                "to_node": lane.to_node,
            }
        return data

    def get_color_for_heat(self, heat: float) -> str:
        """Map 0-1 heat to color string (cool blue → hot red)"""
        r = int(heat * 255)
        g = int((1 - heat) * 200)
        b = int((1 - heat) * 255)
        return f"rgb({r},{g},{b})"

    def apply_to_routing(self):
        """Update graph lane congestion scores from heatmap"""
        for lid, lane in self.graph.lanes.items():
            lane.congestion_score = self.get_congestion_score(lid)
