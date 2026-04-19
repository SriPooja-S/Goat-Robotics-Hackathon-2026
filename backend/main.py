"""
FastAPI Backend
- REST endpoints for simulation control
- WebSocket for real-time state streaming
"""

from __future__ import annotations
import asyncio
import json
import time
from typing import Optional

from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from core.simulation import TrafficSimulation

app = FastAPI(title="Goat Robotics - Lane-Aware Traffic Control", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Global simulation instance
sim: Optional[TrafficSimulation] = None
sim_lock = asyncio.Lock()


def get_sim() -> TrafficSimulation:
    global sim
    if sim is None:
        sim = TrafficSimulation(num_robots=10)
        sim.start()
    return sim


# ──────────────────────────────────────────────
# REST API
# ──────────────────────────────────────────────

@app.get("/")
def root():
    return {"status": "ok", "service": "Goat Robotics Traffic Control"}


@app.get("/api/state")
def get_state():
    return get_sim().get_state()


@app.get("/api/graph")
def get_graph():
    s = get_sim()
    return s.graph.to_dict()


@app.get("/api/metrics")
def get_metrics():
    s = get_sim()
    return s.metrics.to_dict()


@app.get("/api/heatmap")
def get_heatmap():
    s = get_sim()
    return s.heatmap.get_heatmap_data()


class SimConfig(BaseModel):
    num_robots: int = 10
    speed: float = 1.0


@app.post("/api/reset")
def reset_simulation(config: SimConfig):
    global sim
    sim = TrafficSimulation(num_robots=max(1, min(20, config.num_robots)))
    sim.set_speed(config.speed)
    sim.start()
    return {"status": "reset", "num_robots": config.num_robots}


@app.post("/api/pause")
def pause_simulation():
    s = get_sim()
    paused = s.toggle_pause()
    return {"paused": paused}


class SpeedConfig(BaseModel):
    multiplier: float = 1.0


@app.post("/api/speed")
def set_speed(config: SpeedConfig):
    s = get_sim()
    s.set_speed(config.multiplier)
    return {"speed_multiplier": s.speed_multiplier}


@app.get("/api/robots")
def get_robots():
    s = get_sim()
    return [r.to_dict() for r in s.robots]


@app.get("/api/robots/{robot_id}")
def get_robot(robot_id: str):
    s = get_sim()
    for r in s.robots:
        if r.id == robot_id:
            return r.to_dict()
    raise HTTPException(status_code=404, detail="Robot not found")


@app.get("/api/deadlocks")
def get_deadlock_history():
    s = get_sim()
    return {
        "history": s.deadlock_detector.detection_history,
        "total_resolved": s.deadlock_detector.resolution_count,
    }


# ──────────────────────────────────────────────
# WebSocket for real-time streaming
# ──────────────────────────────────────────────

class ConnectionManager:
    def __init__(self):
        self.active: list[WebSocket] = []

    async def connect(self, ws: WebSocket):
        await ws.accept()
        self.active.append(ws)

    def disconnect(self, ws: WebSocket):
        if ws in self.active:
            self.active.remove(ws)

    async def broadcast(self, data: dict):
        msg = json.dumps(data)
        dead = []
        for ws in self.active:
            try:
                await ws.send_text(msg)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.disconnect(ws)


manager = ConnectionManager()


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await manager.connect(websocket)
    s = get_sim()

    try:
        while True:
            # Receive control messages (non-blocking)
            try:
                data = await asyncio.wait_for(websocket.receive_text(), timeout=0.001)
                msg = json.loads(data)
                cmd = msg.get("cmd")
                if cmd == "pause":
                    s.toggle_pause()
                elif cmd == "speed":
                    s.set_speed(msg.get("value", 1.0))
                elif cmd == "reset":
                    s.reset(msg.get("num_robots", 10))
            except asyncio.TimeoutError:
                pass

            # Step simulation
            state = s.step()

            # Send lightweight update (every tick)
            await websocket.send_text(json.dumps({
                "type": "state",
                "tick": state["tick"],
                "robots": state["robots"],
                "metrics": state["metrics"],
                "hotspots": state["hotspots"],
                # Only send heatmap every 10 ticks to reduce bandwidth
                "heatmap": state["heatmap"] if state["tick"] % 10 == 0 else None,
            }))

            # ~20 ticks/sec
            await asyncio.sleep(0.05)

    except WebSocketDisconnect:
        manager.disconnect(websocket)
    except Exception as e:
        manager.disconnect(websocket)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
