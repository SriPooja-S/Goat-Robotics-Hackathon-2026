"""
Standalone CLI runner — run simulation headlessly and print metrics.
Usage: python run_sim.py --robots 12 --ticks 500
"""

import argparse
import json
import time

from core.simulation import TrafficSimulation


def main():
    parser = argparse.ArgumentParser(description="Goat Robotics Traffic Sim CLI")
    parser.add_argument("--robots", type=int, default=10, help="Number of robots")
    parser.add_argument("--ticks", type=int, default=500, help="Ticks to simulate")
    parser.add_argument("--speed", type=float, default=3.0, help="Speed multiplier")
    parser.add_argument("--output", type=str, default=None, help="JSON output file")
    args = parser.parse_args()

    print(f"\n{'='*60}")
    print(f"  GOAT Robotics — Lane-Aware Traffic Control Simulator")
    print(f"{'='*60}")
    print(f"  Robots: {args.robots} | Ticks: {args.ticks} | Speed: {args.speed}x")
    print(f"{'='*60}\n")

    sim = TrafficSimulation(num_robots=args.robots)
    sim.set_speed(args.speed)
    sim.start()

    start_time = time.time()
    history = []

    for tick in range(args.ticks):
        state = sim.step()

        if tick % 100 == 0:
            m = state["metrics"]
            print(
                f"  Tick {tick:5d} | "
                f"Active: {m['robots_active']:2d} | "
                f"Arrived: {m['robots_arrived']:3d} | "
                f"Replans: {m['total_replans']:3d} | "
                f"Deadlocks: {m['total_deadlocks']:2d} | "
                f"E-Stops: {m['total_emergency_stops']:2d}"
            )

        if args.output:
            history.append({
                "tick": tick,
                "metrics": state["metrics"],
                "robot_states": [{"id": r["id"], "state": r["state"]} for r in state["robots"]],
            })

    wall_time = time.time() - start_time
    final = sim.get_state()
    m = final["metrics"]

    print(f"\n{'='*60}")
    print(f"  FINAL METRICS ({args.ticks} ticks in {wall_time:.2f}s wall time)")
    print(f"{'='*60}")
    print(f"  Elapsed sim time : {m['elapsed_time']:.1f}s")
    print(f"  Robots active    : {m['robots_active']}")
    print(f"  Total arrived    : {m['robots_arrived']}")
    print(f"  Avg delay        : {m['avg_delay']:.2f}s")
    print(f"  Total replans    : {m['total_replans']}")
    print(f"  Deadlocks resolvd: {m['total_deadlocks']}")
    print(f"  Emergency stops  : {m['total_emergency_stops']}")
    print(f"  Total distance   : {m['total_distance']:.0f} units")

    # Heatmap hotspots
    hotspots = final["hotspots"]
    print(f"\n  Top Congestion Hotspots:")
    for lane_id, score in hotspots:
        bar = '█' * int(score * 20)
        print(f"    {lane_id:8s} [{bar:<20s}] {score*100:.1f}%")

    # Deadlock history
    if final["deadlock_history"]:
        print(f"\n  Deadlock History (last 10):")
        for event in final["deadlock_history"]:
            print(f"    Tick {event['tick']:5d}: Cycle {event['cycle']} → resolved {event['resolved_robot']}")

    print(f"\n{'='*60}\n")

    if args.output:
        with open(args.output, "w") as f:
            json.dump({
                "config": {"robots": args.robots, "ticks": args.ticks},
                "final_metrics": m,
                "hotspots": hotspots,
                "deadlock_history": final["deadlock_history"],
                "history": history,
            }, f, indent=2)
        print(f"  Results saved to: {args.output}\n")


if __name__ == "__main__":
    main()
