import React, { useRef, useEffect, useCallback } from 'react';

// Color maps
const LANE_TYPE_COLOR = {
  normal:       '#1a2535',
  narrow:       '#1e2040',
  intersection: '#1e3020',
  human_zone:   '#2d1a1a',
};
const SAFETY_STROKE = {
  low:    '#1e3555',
  medium: '#1e2535',
  high:   '#3d1e1e',
};

function heatToColor(heat) {
  // 0=blue, 0.5=green, 0.75=amber, 1=red
  const h = Math.max(0, Math.min(1, heat));
  if (h < 0.5) {
    const t = h / 0.5;
    const r = Math.round(0 + t * 0);
    const g = Math.round(102 * t + 255 * (1 - t) * 0);
    const b = Math.round(255 * (1 - t) + 136 * t);
    return `rgba(${r},${Math.round(100 + 155 * t)},${Math.round(255 - 120 * t)},0.85)`;
  } else {
    const t = (h - 0.5) / 0.5;
    const r = Math.round(255 * t);
    const g = Math.round(170 * (1 - t));
    const b = 0;
    return `rgba(${r},${g},0,0.85)`;
  }
}

function getLaneWidth(lane) {
  const base = { normal: 8, narrow: 5, intersection: 12, human_zone: 10 };
  return base[lane.lane_type] || 8;
}

export default function SimCanvas({ graph, robots, heatmap, showHeatmap, selectedRobot, setSelectedRobot }) {
  const canvasRef = useRef(null);
  const animRef = useRef(null);
  const graphRef = useRef(null);
  const robotsRef = useRef([]);
  const heatmapRef = useRef(null);
  const showHeatRef = useRef(showHeatmap);

  useEffect(() => { robotsRef.current = robots || []; }, [robots]);
  useEffect(() => { if (heatmap) heatmapRef.current = heatmap; }, [heatmap]);
  useEffect(() => { if (graph?.nodes) graphRef.current = graph; }, [graph]);
  useEffect(() => { showHeatRef.current = showHeatmap; }, [showHeatmap]);

  const drawFrame = useCallback(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    const g = graphRef.current;
    const robots = robotsRef.current;
    const hm = heatmapRef.current;
    const showHeat = showHeatRef.current;

    ctx.clearRect(0, 0, canvas.width, canvas.height);

    // Background grid
    ctx.strokeStyle = 'rgba(255,255,255,0.025)';
    ctx.lineWidth = 1;
    const gridSize = 40;
    for (let x = 0; x < canvas.width; x += gridSize) {
      ctx.beginPath(); ctx.moveTo(x, 0); ctx.lineTo(x, canvas.height); ctx.stroke();
    }
    for (let y = 0; y < canvas.height; y += gridSize) {
      ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(canvas.width, y); ctx.stroke();
    }

    if (!g) return;

    // Draw lanes
    Object.values(g.lanes).forEach(lane => {
      const n1 = g.nodes[lane.from_node];
      const n2 = g.nodes[lane.to_node];
      if (!n1 || !n2) return;

      ctx.lineWidth = getLaneWidth(lane);
      ctx.lineCap = 'round';

      if (showHeat && hm && hm[lane.id]) {
        const heat = hm[lane.id].heat_value || 0;
        ctx.strokeStyle = heatToColor(heat);
        ctx.globalAlpha = 0.7 + heat * 0.3;
      } else {
        ctx.strokeStyle = LANE_TYPE_COLOR[lane.lane_type] || '#1a2535';
        ctx.globalAlpha = 1;
      }

      ctx.beginPath();
      ctx.moveTo(n1.x, n1.y);
      ctx.lineTo(n2.x, n2.y);
      ctx.stroke();

      // Lane border
      ctx.lineWidth = getLaneWidth(lane) + 2;
      ctx.strokeStyle = SAFETY_STROKE[lane.safety_level] || '#1e2535';
      ctx.globalAlpha = 0.3;
      ctx.beginPath();
      ctx.moveTo(n1.x, n1.y);
      ctx.lineTo(n2.x, n2.y);
      ctx.stroke();
      ctx.globalAlpha = 1;

      // Direction arrow (for directed lanes)
      if (lane.directed) {
        const mx = (n1.x + n2.x) / 2;
        const my = (n1.y + n2.y) / 2;
        const angle = Math.atan2(n2.y - n1.y, n2.x - n1.x);
        const arrowLen = 6;
        ctx.save();
        ctx.translate(mx, my);
        ctx.rotate(angle);
        ctx.strokeStyle = 'rgba(0,212,255,0.25)';
        ctx.lineWidth = 1.5;
        ctx.beginPath();
        ctx.moveTo(-arrowLen, -arrowLen / 2);
        ctx.lineTo(0, 0);
        ctx.lineTo(-arrowLen, arrowLen / 2);
        ctx.stroke();
        ctx.restore();
      }
    });

    // Draw nodes
    Object.values(g.nodes).forEach(node => {
      const isIntersection = node.is_intersection;
      const r = isIntersection ? 6 : 4;

      // Outer ring
      ctx.beginPath();
      ctx.arc(node.x, node.y, r + 2, 0, Math.PI * 2);
      ctx.fillStyle = isIntersection ? 'rgba(0,212,255,0.1)' : 'rgba(255,255,255,0.05)';
      ctx.fill();

      // Inner dot
      ctx.beginPath();
      ctx.arc(node.x, node.y, r, 0, Math.PI * 2);
      ctx.fillStyle = isIntersection ? '#00d4ff' : '#1e3550';
      ctx.strokeStyle = isIntersection ? 'rgba(0,212,255,0.5)' : '#2a3550';
      ctx.lineWidth = 1;
      ctx.fill();
      ctx.stroke();

      // Label for special nodes
      if (node.label) {
        ctx.fillStyle = 'rgba(122,138,160,0.7)';
        ctx.font = '8px JetBrains Mono';
        ctx.textAlign = 'center';
        ctx.fillText(node.label, node.x, node.y - 10);
      }
    });

    // Draw robots
    robots.forEach(robot => {
      if (!robot) return;
      const { x, y, state, color, id } = robot;
      if (x === undefined || y === undefined) return;

      const isSelected = selectedRobot === id;
      const isEmergency = state === 'emergency_stop';
      const isDeadlocked = state === 'deadlocked';

      // Selection ring
      if (isSelected) {
        ctx.beginPath();
        ctx.arc(x, y, 16, 0, Math.PI * 2);
        ctx.strokeStyle = 'rgba(0,212,255,0.6)';
        ctx.lineWidth = 1.5;
        ctx.setLineDash([4, 4]);
        ctx.stroke();
        ctx.setLineDash([]);
      }

      // Glow for emergency/deadlock
      if (isEmergency || isDeadlocked) {
        ctx.beginPath();
        ctx.arc(x, y, 12, 0, Math.PI * 2);
        const grad = ctx.createRadialGradient(x, y, 0, x, y, 12);
        grad.addColorStop(0, 'rgba(255,51,85,0.4)');
        grad.addColorStop(1, 'rgba(255,51,85,0)');
        ctx.fillStyle = grad;
        ctx.fill();
      }

      // Robot body
      const bodySize = 9;
      ctx.save();
      ctx.translate(x, y);

      // Body shadow
      ctx.shadowColor = color;
      ctx.shadowBlur = isSelected ? 12 : 6;

      // Hexagon robot body
      ctx.beginPath();
      for (let i = 0; i < 6; i++) {
        const angle = (i * Math.PI) / 3 - Math.PI / 6;
        const px = Math.cos(angle) * bodySize;
        const py = Math.sin(angle) * bodySize;
        i === 0 ? ctx.moveTo(px, py) : ctx.lineTo(px, py);
      }
      ctx.closePath();
      ctx.fillStyle = color;
      ctx.globalAlpha = 0.9;
      ctx.fill();
      ctx.strokeStyle = 'rgba(255,255,255,0.4)';
      ctx.lineWidth = 1;
      ctx.stroke();
      ctx.shadowBlur = 0;
      ctx.globalAlpha = 1;

      // ID label inside
      ctx.fillStyle = 'rgba(0,0,0,0.8)';
      ctx.font = 'bold 7px JetBrains Mono';
      ctx.textAlign = 'center';
      ctx.textBaseline = 'middle';
      ctx.fillText(id, 0, 0);

      ctx.restore();

      // State indicator dot
      let statusColor = '#00ff88';
      if (state === 'waiting') statusColor = '#ffaa00';
      else if (state === 'emergency_stop' || state === 'deadlocked') statusColor = '#ff3355';
      else if (state === 'planning' || state === 'replanning') statusColor = '#9b4dff';
      else if (state === 'idle') statusColor = '#3d4d65';
      else if (state === 'arrived') statusColor = '#00d4ff';

      ctx.beginPath();
      ctx.arc(x + 7, y - 7, 3, 0, Math.PI * 2);
      ctx.fillStyle = statusColor;
      ctx.fill();

      // Path preview for selected robot
      if (isSelected && robot.path && robot.path.length > 1 && g.nodes) {
        ctx.beginPath();
        ctx.setLineDash([4, 6]);
        ctx.strokeStyle = 'rgba(0,212,255,0.4)';
        ctx.lineWidth = 1.5;
        let first = true;
        for (const nodeId of robot.path) {
          const n = g.nodes[nodeId];
          if (!n) continue;
          first ? ctx.moveTo(n.x, n.y) : ctx.lineTo(n.x, n.y);
          first = false;
        }
        ctx.stroke();
        ctx.setLineDash([]);
      }
    });

    // Draw reserved lanes indicator
    if (g.lanes) {
      Object.values(g.lanes).forEach(lane => {
        if (lane.reserved_by && g.nodes[lane.from_node] && g.nodes[lane.to_node]) {
          const n1 = g.nodes[lane.from_node];
          const n2 = g.nodes[lane.to_node];
          ctx.strokeStyle = 'rgba(155,77,255,0.6)';
          ctx.lineWidth = 2;
          ctx.setLineDash([6, 6]);
          ctx.beginPath();
          ctx.moveTo(n1.x, n1.y);
          ctx.lineTo(n2.x, n2.y);
          ctx.stroke();
          ctx.setLineDash([]);
        }
      });
    }

  }, [selectedRobot]);

  useEffect(() => {
    const loop = () => {
      drawFrame();
      animRef.current = requestAnimationFrame(loop);
    };
    animRef.current = requestAnimationFrame(loop);
    return () => cancelAnimationFrame(animRef.current);
  }, [drawFrame]);

  // Handle canvas resize
  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const resize = () => {
      canvas.width = canvas.offsetWidth;
      canvas.height = canvas.offsetHeight;
    };
    resize();
    const ro = new ResizeObserver(resize);
    ro.observe(canvas);
    return () => ro.disconnect();
  }, []);

  const handleClick = useCallback((e) => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const rect = canvas.getBoundingClientRect();
    const mx = e.clientX - rect.left;
    const my = e.clientY - rect.top;

    // Hit test robots
    const robots = robotsRef.current;
    for (const robot of robots) {
      const dx = robot.x - mx;
      const dy = robot.y - my;
      if (Math.sqrt(dx * dx + dy * dy) < 14) {
        setSelectedRobot(prev => prev === robot.id ? null : robot.id);
        return;
      }
    }
    setSelectedRobot(null);
  }, [setSelectedRobot]);

  return (
    <div style={{ width: '100%', height: '100%', position: 'relative' }}>
      <canvas
        ref={canvasRef}
        style={{ width: '100%', height: '100%', cursor: 'crosshair', display: 'block' }}
        onClick={handleClick}
      />
      <div className="canvas-overlay">
        {selectedRobot
          ? `Selected: ${selectedRobot} — click canvas to deselect`
          : 'Click a robot to inspect path'}
      </div>
    </div>
  );
}
