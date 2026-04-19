import React from 'react';

function MetricRow({ label, value, unit = '', color = '' }) {
  return (
    <div className="metric-row">
      <span className="metric-label">{label}</span>
      <span className={`metric-value ${color}`}>
        {value !== undefined && value !== null ? value : '—'}
        {unit && <span style={{ fontSize: 9, marginLeft: 3, opacity: 0.6 }}>{unit}</span>}
      </span>
    </div>
  );
}

export default function MetricsPanel({ metrics }) {
  if (!metrics) {
    return (
      <div className="panel">
        <div className="panel-title">Performance Metrics</div>
        <div style={{ color: 'var(--text-muted)', fontSize: 11, padding: '8px 0' }}>
          Waiting for data...
        </div>
      </div>
    );
  }

  return (
    <div className="panel">
      <div className="panel-title">Performance Metrics</div>

      <MetricRow label="Active Robots" value={metrics.robots_active} color="cyan" />
      <MetricRow label="Completed" value={metrics.robots_arrived} color="green" />
      <MetricRow label="Elapsed" value={metrics.elapsed_time?.toFixed(1)} unit="s" />
      <MetricRow
        label="Avg Delay"
        value={metrics.avg_delay?.toFixed(2)}
        unit="s"
        color={metrics.avg_delay > 10 ? 'red' : metrics.avg_delay > 5 ? 'amber' : 'green'}
      />
      <MetricRow label="Total Replans" value={metrics.total_replans} color="amber" />
      <MetricRow
        label="Deadlocks Resolved"
        value={metrics.total_deadlocks}
        color={metrics.total_deadlocks > 0 ? 'red' : 'green'}
      />
      <MetricRow
        label="E-Stops"
        value={metrics.total_emergency_stops}
        color={metrics.total_emergency_stops > 5 ? 'red' : ''}
      />
      <MetricRow
        label="Total Distance"
        value={metrics.total_distance?.toFixed(0)}
        unit="px"
      />
    </div>
  );
}
