import { useState, useEffect, useRef, useCallback } from 'react';

const WS_URL = 'ws://localhost:8000/ws';
const REST_URL = 'http://localhost:8000';

export default function useSimulation() {
  const [state, setState] = useState(null);
  const [metrics, setMetrics] = useState(null);
  const [heatmap, setHeatmap] = useState(null);
  const [hotspots, setHotspots] = useState([]);
  const [robots, setRobots] = useState([]);
  const [connected, setConnected] = useState(false);
  const [pause, setPauseState] = useState(false);
  const [speed, setSpeedState] = useState(1.0);
  const [numRobots, setNumRobots] = useState(10);
  const [events, setEvents] = useState([]);
  const [showHeatmap, setShowHeatmap] = useState(true);
  const [selectedRobot, setSelectedRobot] = useState(null);

  const wsRef = useRef(null);
  const graphRef = useRef(null);
  const reconnectTimer = useRef(null);

  const addEvent = useCallback((event) => {
    setEvents(prev => {
      const newEvents = [event, ...prev].slice(0, 50);
      return newEvents;
    });
  }, []);

  const connect = useCallback(() => {
    if (wsRef.current?.readyState === WebSocket.OPEN) return;

    const ws = new WebSocket(WS_URL);
    wsRef.current = ws;

    ws.onopen = () => {
      setConnected(true);
      clearTimeout(reconnectTimer.current);
    };

    ws.onclose = () => {
      setConnected(false);
      reconnectTimer.current = setTimeout(connect, 2000);
    };

    ws.onerror = () => {
      ws.close();
    };

    ws.onmessage = (e) => {
      try {
        const msg = JSON.parse(e.data);
        if (msg.type === 'state') {
          setRobots(msg.robots || []);
          setMetrics(msg.metrics || null);
          setHotspots(msg.hotspots || []);

          if (msg.heatmap) {
            setHeatmap(msg.heatmap);
          }

          // Detect events from robot state changes
          if (msg.robots) {
            msg.robots.forEach(r => {
              if (r.state === 'arrived' && r.metrics?.lanes_traversed > 0) {
                // Only log occasionally to avoid spam
              }
            });
          }
        }
      } catch (err) {
        console.error('WS parse error', err);
      }
    };
  }, []);

  useEffect(() => {
    connect();
    // Fetch initial graph state
    fetch(`${REST_URL}/api/state`)
      .then(r => r.json())
      .then(data => {
        setState(data);
        graphRef.current = data.graph;
        if (data.heatmap) setHeatmap(data.heatmap);
      })
      .catch(() => {});

    return () => {
      clearTimeout(reconnectTimer.current);
      wsRef.current?.close();
    };
  }, [connect]);

  // Keep graph in state when received
  useEffect(() => {
    if (state?.graph && !graphRef.current) {
      graphRef.current = state.graph;
    }
  }, [state]);

  const send = useCallback((msg) => {
    if (wsRef.current?.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify(msg));
    }
  }, []);

  const setPause = useCallback((val) => {
    setPauseState(val);
    send({ cmd: 'pause' });
  }, [send]);

  const setSpeed = useCallback((val) => {
    setSpeedState(val);
    send({ cmd: 'speed', value: val });
  }, [send]);

  const resetSim = useCallback(() => {
    fetch(`${REST_URL}/api/reset`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ num_robots: numRobots, speed }),
    })
      .then(r => r.json())
      .then(() => {
        setEvents([]);
        // Re-fetch graph
        return fetch(`${REST_URL}/api/state`);
      })
      .then(r => r.json())
      .then(data => {
        setState(data);
        graphRef.current = data.graph;
        if (data.heatmap) setHeatmap(data.heatmap);
      })
      .catch(() => {});
  }, [numRobots, speed]);

  return {
    state: state ? { ...state, graph: graphRef.current || state.graph } : null,
    metrics,
    heatmap,
    hotspots,
    robots,
    connected,
    pause,
    setPause,
    speed,
    setSpeed,
    resetSim,
    numRobots,
    setNumRobots,
    events,
    showHeatmap,
    setShowHeatmap,
    selectedRobot,
    setSelectedRobot,
  };
}
