#  GOAT Robotics — Lane-Aware Multi-Robot Traffic Control

A complete simulation system for multi-robot traffic management in structured warehouse/factory environments. Built for the **Lane-Aware Multi-Robot Traffic Control Hackathon**.

---

## Problem Approach

### Overview

The system solves multi-robot traffic control in three layers:

```
Layer 1 — Environment Model      → Lane Graph (nodes + directed/undirected lanes)
Layer 2 — Individual Intelligence → Robot State Machine (plan → move → replan)
Layer 3 — Collective Coordination → Deadlock detection, reservation, heatmap routing
```

### Key Design Decisions

#### 1. Graph-Based Lane Model
The warehouse is modeled as a **directed/undirected weighted graph** where:
- **Nodes** = waypoints (loading bays, storage slots, intersections)
- **Edges** = lanes with full metadata (speed, safety, type, capacity, congestion)

This gives us O(1) neighbor lookup, clean pathfinding, and easy lane-level policy enforcement.

#### 2. A\* Pathfinding with Lane-Aware Cost Function
Standard A\* is augmented with a composite edge cost:

```
edge_cost = euclidean_distance × routing_cost_multiplier

routing_cost = base_weight
             × (1 + 2 × congestion_score)
             × safety_penalty[level]
             × availability_penalty
```

This means robots **naturally avoid** congested, unsafe, and full lanes without any special-case logic.

#### 3. Robot State Machine
Each robot runs a 7-state machine:

```
IDLE → PLANNING → MOVING ⇄ WAITING ⇄ EMERGENCY_STOP
                    ↓              ↓
                REPLANNING    DEADLOCKED
                    ↓
                 ARRIVED → (respawn with new goal)
```

- **MOVING**: Advancing along current lane, checking following distances
- **WAITING**: Lane reservation denied or capacity exceeded — retrying every 10 ticks
- **EMERGENCY_STOP**: Robot ahead too close — stops and waits for clearance
- **REPLANNING**: Triggered by congestion/blocked lane — avoids problematic lane and re-runs A\*
- **DEADLOCKED**: Detected by deadlock detector — forced replan with priority preemption

#### 4. Lane Reservation System
Critical lanes (intersections, narrow corridors) use a **mutex-style reservation**:
- Robot requests reservation before entry
- If denied → enters WAITING state
- On exit → releases reservation, wakes next waiter
- Prevents head-on collisions in narrow single-capacity lanes

#### 5. Deadlock Detection (Wait-For Graph)
The system builds a **wait-for graph** every 15 ticks:
- Node = robot, directed edge = "robot A is waiting for lane held by robot B"
- DFS cycle detection finds cyclic waits
- Resolution: robot with fewest replans (lowest priority) is forced to replan with a blocked lane
- Fallback: any robot waiting > 60 ticks is forced to replan regardless

#### 6. Lane Heatmap for Routing Feedback
The heatmap is a **rolling-window occupancy tracker**:
- Records per-lane occupancy every 5 ticks over a 100-tick window
- Computes `heat = 0.4 × realtime_congestion + 0.6 × historical_usage_norm`
- Feeds back into lane `congestion_score`, which affects A\* routing cost
- Creates an **adaptive routing** loop: busy lanes become more expensive → robots self-route around them

---

## System Architecture

```
┌─────────────────────────────────────────────────────────┐
│                    React Dashboard                       │
│  ┌──────────┐  ┌──────────────┐  ┌──────────────────┐  │
│  │ SimCanvas│  │ MetricsPanel │  │ RobotList/Events │  │
│  │ (Canvas2D│  │ (Live KPIs)  │  │ (State & Log)    │  │
│  │ 60fps)   │  │              │  │                  │  │
│  └──────────┘  └──────────────┘  └──────────────────┘  │
│              WebSocket (/ws) + REST (/api/*)             │
└─────────────────────────────────────────────────────────┘
                          ↕ JSON / WS frames
┌─────────────────────────────────────────────────────────┐
│                   FastAPI Backend                        │
│  ┌────────────────────────────────────────────────────┐ │
│  │              TrafficSimulation                      │ │
│  │  ┌─────────┐  ┌────────┐  ┌──────────┐  ┌──────┐  │ │
│  │  │LaneGraph│  │Robot[] │  │Deadlock  │  │Heat  │  │ │
│  │  │(48 nodes│  │(1-20   │  │Detector  │  │map   │  │ │
│  │  │82 lanes)│  │agents) │  │(WFG+DFS) │  │      │  │ │
│  │  └─────────┘  └────────┘  └──────────┘  └──────┘  │ │
│  │         A* Pathfinding  ←  Heatmap Feedback         │ │
│  └────────────────────────────────────────────────────┘ │
└─────────────────────────────────────────────────────────┘
```

### Data Flow (per tick)
```
1. Spawn staggered robots (plan A* path on spawn)
2. For each robot: compute speed → advance position → handle lane transitions
3. Deadlock detection (every 15 ticks) → force replan victims
4. Heatmap update (every 5 ticks) → write congestion back to lanes
5. Handle arrivals → respawn with new goal
6. Broadcast state over WebSocket → frontend renders
```

---

## Tech Stack & Justification

### Backend: Python + FastAPI

| Choice | Justification |
|--------|--------------|
| **Python** | Ideal for rapid simulation/algorithm prototyping. Rich ecosystem for graph algorithms. Clean dataclass-based models. |
| **FastAPI** | Async-native, built-in WebSocket support, automatic OpenAPI docs, Pydantic validation. Perfect for real-time simulation APIs. |
| **WebSockets** | Push-based state streaming at 10-20 ticks/sec — much more efficient than polling REST for a live simulation. |
| **Pure Python (no numpy/scipy)** | The simulation logic (A\*, state machines, graph traversal) is graph-traversal-heavy, not matrix-math-heavy. Pure Python keeps dependencies minimal and deployment simple. |

**Why not ROS?** ROS2 would be appropriate for real hardware integration, but adds massive complexity for a simulation-only hackathon context. FastAPI gives us the API surface we need with none of the overhead.

### Frontend: React + Canvas2D

| Choice | Justification |
|--------|--------------|
| **React** | Component model perfectly matches the dashboard layout: canvas, metrics panel, robot list, event log are all independent stateful components. |
| **HTML5 Canvas2D** | A real-time simulation with 10-20 robots moving every frame requires imperative drawing, not declarative DOM updates. Canvas gives 60fps with full control over robot/lane/heatmap rendering. React handles the surrounding UI. |
| **WebSocket hook** | Native browser WebSocket — no library overhead. State updates flow directly from backend ticks to canvas renders. |
| **No heavy charting library for canvas** | The simulation map is custom-drawn. Recharts is only used for metrics sparklines if added. |

**Why not Three.js/WebGL?** Overkill for a 2D warehouse map with <20 robots. Canvas2D achieves 60fps with minimal complexity.

### Infrastructure

| Choice | Justification |
|--------|--------------|
| **Docker Compose** | Single command to run backend + frontend. No local Python/Node version conflicts. |
| **Nginx** | Serves React build and proxies `/api` and `/ws` to the backend — production-ready in one config. |

---

## Project Structure

```
goat-robotics/
├── backend/
│   ├── core/
│   │   ├── __init__.py
│   │   ├── lane_graph.py      # Graph model: Node, Lane, LaneGraph, create_warehouse_map()
│   │   ├── pathfinding.py     # A* with lane-aware cost function
│   │   ├── robot.py           # Robot agent + 7-state state machine
│   │   ├── deadlock.py        # Wait-for graph, DFS cycle detection, resolution
│   │   ├── heatmap.py         # Rolling-window heatmap, hotspot detection
│   │   └── simulation.py      # Orchestration engine, tick loop, metrics
│   ├── api/
│   │   └── __init__.py
│   ├── main.py                # FastAPI app, REST endpoints, WebSocket
│   ├── run_sim.py             # Headless CLI runner for testing/benchmarking
│   ├── requirements.txt
│   └── Dockerfile
│
├── frontend/
│   ├── public/
│   │   └── index.html
│   ├── src/
│   │   ├── App.jsx             # Root layout (header + 3-column main)
│   │   ├── App.css             # Industrial dark theme (CSS variables)
│   │   ├── index.js
│   │   ├── hooks/
│   │   │   └── useSimulation.js  # WebSocket state management hook
│   │   └── components/
│   │       ├── SimCanvas.jsx     # Canvas2D renderer (robots, lanes, heatmap)
│   │       ├── MetricsPanel.jsx  # Live KPI display
│   │       ├── ControlPanel.jsx  # Pause/speed/reset controls
│   │       ├── HeatmapLegend.jsx # Heat scale + congestion hotspots
│   │       ├── RobotList.jsx     # Per-robot status + selected robot details
│   │       └── EventLog.jsx      # Live event stream
│   ├── package.json
│   ├── Dockerfile
│   └── nginx.conf
│
├── docker-compose.yml
└── README.md
```

---

## Core Modules

### `lane_graph.py` — Environment Model

```python
# Lane metadata
Lane(
    id, from_node, to_node,
    directed=True,
    max_speed=400.0,          # units/sec (pixel scale)
    safety_level=SafetyLevel.MEDIUM,
    lane_type=LaneType.NORMAL,
    congestion_score=0.0,     # 0-1, updated by heatmap
    historical_usage=0,
    capacity=2,
    requires_reservation=False,
)
```

**Warehouse Map**: 8×6 grid of waypoints (48 nodes, 82 lanes):
- Rows 1 & 4: Fast highways (bidirectional, cap=3, speed=400)
- Rows 0 & 5: Human zones (slow, cap=1, safety=HIGH)
- Rows 2 & 3: Standard corridors
- Even columns: Main vertical arteries (intersection reservations)
- Odd columns: Narrow single-capacity lanes (requires reservation)

### `pathfinding.py` — A\* Search

```python
def astar(graph, start, goal, robot_id=None, avoid_lanes=set()):
    # Heuristic: euclidean distance
    # Edge cost: distance × routing_cost (congestion + safety + availability)
    # Returns: List[node_id] or None
```

### `robot.py` — Robot Agent

Each robot maintains:
- **Position**: interpolated (x, y) between nodes
- **Path**: remaining node sequence from A\*
- **State**: 7-state FSM
- **Speed**: smoothly accelerated toward `target_speed`, reduced by following distance
- **Metrics**: distance, wait_time, replan_count, emergency_stops, lanes_traversed

### `deadlock.py` — Deadlock Detection

```
Every 15 ticks:
  1. Build wait-for graph: robot → set of robots blocking its next lane
  2. DFS to find cycles
  3. For each cycle: preempt robot with min(replan_count)
  4. Fallback: any robot waiting > 60 ticks → force replan
```

### `heatmap.py` — Lane Heatmap

```
Every 5 ticks:
  1. Record current_occupancy per lane into rolling deque(maxlen=100)
  2. heat = 0.4 × avg_occupancy/capacity + 0.6 × historical_usage/max_usage
  3. Write congestion_score back to lane → affects A* routing cost
  4. Identify top-N hotspots for dashboard display
```

### `simulation.py` — Orchestration

```
TrafficSimulation.step():
  1. Spawn robots at their scheduled tick
  2. robot.step() for all robots
  3. deadlock_detector.detect_and_resolve() every 15 ticks
  4. heatmap.update() + apply_to_routing() every 5 ticks
  5. _handle_arrivals() → respawn with new goals
  6. _update_metrics()
  7. Return full state snapshot
```

---

## Expected System Outputs

### 1. Robot Trajectories

Each robot produces a trajectory: a time-ordered sequence of (x, y, node, state, speed) snapshots. Visible in real-time on the canvas as robot positions, and via the `/api/robots/{id}` endpoint.

**Example output:**
```json
{
  "id": "R01",
  "x": 347.2,
  "y": 183.5,
  "current_node": "R2C3",
  "goal_node": "R5C6",
  "state": "moving",
  "speed": 285.4,
  "path": ["R2C3", "R2C4", "R3C4", "R4C4", "R5C4", "R5C5", "R5C6"],
  "metrics": {
    "total_distance": 4821.3,
    "wait_time": 1.2,
    "replan_count": 1,
    "emergency_stops": 0,
    "lanes_traversed": 18
  }
}
```

### 2. Lane Heatmap Visualization

The canvas renders lanes with a **heat color gradient** (cool blue → hot red) based on combined real-time occupancy and historical usage. Toggle with the `HEAT` button.

Dashboard also shows:
- Top 5 congestion hotspots by lane ID with % score and bar chart
- Dashed purple overlay for reserved lanes

### 3. Performance Metrics

Live metrics available via `/api/metrics` and the dashboard sidebar:

| Metric | Description |
|--------|-------------|
| `robots_active` | Currently moving/waiting robots |
| `total_completions` | Total tasks completed (persists across respawns) |
| `avg_throughput` | Completions per second |
| `avg_delay` | Average robot wait time in seconds |
| `total_replans` | Times A\* was rerun due to congestion |
| `total_deadlocks` | Deadlock cycles detected and resolved |
| `total_emergency_stops` | Safety stops triggered |
| `total_distance` | Cumulative distance all robots have traveled |

**Example CLI output after 600 ticks:**
```
  Total arrived    : 162
  Avg delay        : 3.10s
  Total replans    : 7
  Deadlocks resolvd: 0
  Emergency stops  : 3
  Top Hotspot      : L0022 [█████] 26.0%
```

---

## Setup Instructions

### Option A: Docker (Recommended)

**Prerequisites**: Docker Desktop installed and running.

```bash
# 1. Clone the project
git clone <repo-url>
cd goat-robotics

# 2. Start everything
docker-compose up --build

# 3. Open dashboard
open http://localhost:3000

# 4. (Optional) API docs
open http://localhost:8000/docs
```

### Option B: Local Development

**Prerequisites**: Python 3.10+, Node.js 18+

#### Backend

```bash
cd backend

# Create virtual environment
python -m venv venv
source venv/bin/activate        # macOS/Linux
# OR: venv\Scripts\activate     # Windows

# Install dependencies
pip install -r requirements.txt

# Start server
uvicorn main:app --reload --host 0.0.0.0 --port 8000

# Verify: http://localhost:8000/docs
```

#### Frontend

```bash
cd frontend

# Install dependencies
npm install

# Start dev server (auto-proxies /api and /ws to :8000)
npm start

# Open http://localhost:3000
```

#### Headless CLI (no frontend needed)

```bash
cd backend
python run_sim.py --robots 12 --ticks 1000 --speed 2.0

# Save results to JSON
python run_sim.py --robots 10 --ticks 500 --output results.json
```

---

## Configuration

### Backend — `simulation.py`

```python
TrafficSimulation(num_robots=10)  # 1-20 robots
sim.set_speed(multiplier)         # 0.25x - 4x
sim.DT = 0.1                      # seconds per tick
sim.HEATMAP_UPDATE_INTERVAL = 5   # ticks between heatmap updates
```

### Robot — `robot.py`

```python
Robot.SAFE_FOLLOWING_DIST = 40.0  # px: slow down if robot is this close ahead
Robot.EMERGENCY_STOP_DIST = 18.0  # px: full stop if robot is this close
```

### Map — `lane_graph.py`

```python
rows, cols = 6, 8          # grid dimensions
spacing_x, spacing_y = 100, 85   # pixel spacing between nodes
```

### Deadlock — `deadlock.py`

```python
# In simulation.py tick loop:
if self.tick % 15 == 0:     # detection interval
    ...
robot.wait_ticks > 60       # fallback timeout
```

---

## API Reference

### REST Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/` | Health check |
| GET | `/api/state` | Full simulation state (graph + robots + heatmap + metrics) |
| GET | `/api/metrics` | Performance metrics only |
| GET | `/api/robots` | All robot states |
| GET | `/api/robots/{id}` | Single robot state |
| GET | `/api/heatmap` | Full heatmap data per lane |
| GET | `/api/deadlocks` | Deadlock history and resolution count |
| GET | `/api/graph` | Static graph (nodes + lanes) |
| POST | `/api/reset` | Reset simulation `{"num_robots": 10, "speed": 1.0}` |
| POST | `/api/pause` | Toggle pause |
| POST | `/api/speed` | Set speed `{"multiplier": 2.0}` |

**Interactive docs**: http://localhost:8000/docs

### WebSocket `/ws`

**Incoming (server → client)** — every tick:
```json
{
  "type": "state",
  "tick": 142,
  "robots": [ { "id": "R01", "x": 347, "y": 183, "state": "moving", ... } ],
  "metrics": { "total_completions": 47, "avg_delay": 2.1, ... },
  "hotspots": [ ["L0022", 0.26], ["L0023", 0.23] ],
  "heatmap": { "L0022": { "heat_value": 0.26, ... } }  // every 10 ticks
}
```

**Outgoing (client → server)**:
```json
{ "cmd": "pause" }
{ "cmd": "speed", "value": 2.0 }
{ "cmd": "reset", "num_robots": 15 }
```

---

## Evaluation Criteria Coverage

| Criterion | Implementation |
|-----------|---------------|
| **Deadlock handling** | Wait-for graph with DFS cycle detection every 15 ticks; priority-based preemption; 60-tick timeout fallback |
| **Traffic efficiency** | A\* with congestion-weighted costs; heatmap feedback loop; staggered robot spawning; lane capacity enforcement |
| **Safety correctness** | Emergency stop (18px threshold); safe following distance (40px); per-lane safety level multipliers; human zone speed limits; lane reservation for critical paths |
| **Lane-aware intelligence** | 4 lane types, 3 safety levels, per-lane capacity + reservation; heatmap-driven routing; dynamic replanning on congestion |
| **Scalability** | Up to 20 robots via UI slider; 48-node 82-lane graph; ~600 ticks/sec on CPU; WebSocket stream handles all clients |

---

## Video Demo 
[Click here to watch the full demo](https://www.loom.com/share/d042c0fe468a4c61bc9ab77efd1eb4bb)

##  Screenshots

### Dashboard
![Dashboard](screenshots/dashboard.png)

### Output
![Output](screenshots/image.png)


## Results Summary

Running `python run_sim.py --robots 10 --ticks 600 --speed 1.0`:

```
Elapsed sim time : 60.0s
Total completions: 162 tasks
Avg delay        : 3.10s
Avg throughput   : 2.7 tasks/sec
Total replans    : 7
Deadlocks        : 0
Emergency stops  : 3
Total distance   : ~110,000 units
```

The system demonstrates continuous, deadlock-free operation with automatic congestion avoidance and safety behavior across 10 robots completing 162 delivery tasks in 60 simulated seconds.
