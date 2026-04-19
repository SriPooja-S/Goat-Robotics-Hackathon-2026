import React from 'react';

const STATE_LABELS = {
  moving: 'MOVE',
  waiting: 'WAIT',
  emergency_stop: 'E-STP',
  arrived: 'DONE',
  planning: 'PLAN',
  replanning: 'REPLN',
  deadlocked: 'LOCK',
  idle: 'IDLE',
};

export default function RobotList({ robots, selectedRobot, setSelectedRobot }) {
  return (
    <div className="panel" style={{ flex: 1, overflow: 'auto', maxHeight: '55%' }}>
      <div className="panel-title">Robots ({robots?.length || 0})</div>
      {robots?.map(robot => (
        <div
          key={robot.id}
          className={`robot-item ${selectedRobot === robot.id ? 'selected' : ''}`}
          onClick={() => setSelectedRobot(prev => prev === robot.id ? null : robot.id)}
        >
          <div className="robot-dot" style={{ background: robot.color }} />
          <span className="robot-id">{robot.id}</span>
          <span className={`robot-status ${robot.state}`}>
            {STATE_LABELS[robot.state] || robot.state}
          </span>
        </div>
      ))}

      {/* Selected robot details */}
      {selectedRobot && robots && (() => {
        const r = robots.find(x => x.id === selectedRobot);
        if (!r) return null;
        return (
          <div style={{
            marginTop: 8,
            padding: 8,
            background: 'var(--bg-card)',
            borderRadius: 4,
            fontSize: 10,
            lineHeight: 2,
          }}>
            <div style={{ color: 'var(--accent-cyan)', fontWeight: 600, marginBottom: 4 }}>
              {r.id} Details
            </div>
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 2 }}>
              <span style={{ color: 'var(--text-muted)' }}>Speed:</span>
              <span style={{ color: 'var(--accent-green)' }}>{r.speed?.toFixed(2)} m/s</span>
              <span style={{ color: 'var(--text-muted)' }}>Lane:</span>
              <span style={{ color: 'var(--text-secondary)' }}>{r.current_lane_id || '—'}</span>
              <span style={{ color: 'var(--text-muted)' }}>At:</span>
              <span style={{ color: 'var(--text-secondary)' }}>{r.current_node}</span>
              <span style={{ color: 'var(--text-muted)' }}>Goal:</span>
              <span style={{ color: 'var(--accent-amber)' }}>{r.goal_node}</span>
              <span style={{ color: 'var(--text-muted)' }}>Replans:</span>
              <span style={{ color: r.metrics?.replan_count > 3 ? 'var(--accent-red)' : 'var(--text-primary)' }}>
                {r.metrics?.replan_count}
              </span>
              <span style={{ color: 'var(--text-muted)' }}>E-Stops:</span>
              <span>{r.metrics?.emergency_stops}</span>
              <span style={{ color: 'var(--text-muted)' }}>Distance:</span>
              <span>{r.metrics?.total_distance?.toFixed(0)} px</span>
              <span style={{ color: 'var(--text-muted)' }}>Lanes:</span>
              <span>{r.metrics?.lanes_traversed}</span>
            </div>
          </div>
        );
      })()}
    </div>
  );
}
