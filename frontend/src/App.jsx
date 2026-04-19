import React, { useState, useEffect, useRef, useCallback } from 'react';
import SimCanvas from './components/SimCanvas';
import MetricsPanel from './components/MetricsPanel';
import ControlPanel from './components/ControlPanel';
import HeatmapLegend from './components/HeatmapLegend';
import RobotList from './components/RobotList';
import EventLog from './components/EventLog';
import useSimulation from './hooks/useSimulation';
import './App.css';

export default function App() {
  const {
    state, metrics, heatmap, hotspots, connected,
    robots, pause, setPause, speed, setSpeed,
    resetSim, numRobots, setNumRobots,
    events, showHeatmap, setShowHeatmap,
    selectedRobot, setSelectedRobot,
  } = useSimulation();

  return (
    <div className="app">
      {/* Header */}
      <header className="app-header">
        <div className="header-left">
          <div className="logo">
            <span className="logo-icon">⬡</span>
            <div>
              <h1>GOAT Robotics</h1>
              <p>Lane-Aware Multi-Robot Traffic Control</p>
            </div>
          </div>
        </div>
        <div className="header-center">
          <div className={`connection-badge ${connected ? 'connected' : 'disconnected'}`}>
            <span className="dot" />
            {connected ? 'LIVE' : 'CONNECTING...'}
          </div>
          {metrics && (
            <div className="tick-display">
              TICK <span>{metrics.tick?.toLocaleString()}</span>
            </div>
          )}
        </div>
        <div className="header-right">
          <ControlPanel
            pause={pause}
            setPause={setPause}
            speed={speed}
            setSpeed={setSpeed}
            numRobots={numRobots}
            setNumRobots={setNumRobots}
            onReset={resetSim}
            showHeatmap={showHeatmap}
            setShowHeatmap={setShowHeatmap}
          />
        </div>
      </header>

      {/* Main layout */}
      <main className="app-main">
        {/* Left sidebar */}
        <aside className="sidebar-left">
          <MetricsPanel metrics={metrics} />
          <HeatmapLegend hotspots={hotspots} graph={state?.graph} />
        </aside>

        {/* Canvas */}
        <section className="canvas-section">
          <SimCanvas
            graph={state?.graph}
            robots={robots}
            heatmap={heatmap}
            showHeatmap={showHeatmap}
            selectedRobot={selectedRobot}
            setSelectedRobot={setSelectedRobot}
          />
        </section>

        {/* Right sidebar */}
        <aside className="sidebar-right">
          <RobotList
            robots={robots}
            selectedRobot={selectedRobot}
            setSelectedRobot={setSelectedRobot}
          />
          <EventLog events={events} />
        </aside>
      </main>
    </div>
  );
}
