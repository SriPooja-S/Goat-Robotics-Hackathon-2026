import React, { useState } from 'react';

export default function ControlPanel({
  pause, setPause, speed, setSpeed,
  numRobots, setNumRobots, onReset,
  showHeatmap, setShowHeatmap,
}) {
  const [localRobots, setLocalRobots] = useState(numRobots);

  const handleReset = () => {
    setNumRobots(localRobots);
    onReset();
  };

  return (
    <div className="controls">
      {/* Pause / Resume */}
      <button
        className={`btn ${pause ? 'active' : ''}`}
        onClick={() => setPause(!pause)}
      >
        {pause ? '▶ RESUME' : '⏸ PAUSE'}
      </button>

      {/* Speed slider */}
      <div className="speed-control">
        <span>SPD</span>
        <input
          type="range"
          min="0.25"
          max="4"
          step="0.25"
          value={speed}
          onChange={e => setSpeed(parseFloat(e.target.value))}
        />
        <span className="speed-value">{speed}×</span>
      </div>

      {/* Heatmap toggle */}
      <button
        className={`btn ${showHeatmap ? 'active' : ''}`}
        onClick={() => setShowHeatmap(!showHeatmap)}
      >
        🌡 HEAT
      </button>

      {/* Robot count + Reset */}
      <div className="robot-count-control">
        <span style={{ color: 'var(--text-secondary)', fontSize: 10, marginRight: 4 }}>🤖</span>
        <input
          type="number"
          min="1"
          max="20"
          value={localRobots}
          onChange={e => setLocalRobots(parseInt(e.target.value) || 10)}
        />
      </div>

      <button className="btn danger" onClick={handleReset}>
        ↺ RESET
      </button>
    </div>
  );
}
