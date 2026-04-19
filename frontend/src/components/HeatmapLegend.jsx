import React from 'react';

export default function HeatmapLegend({ hotspots, graph }) {
  return (
    <>
      <div className="panel">
        <div className="panel-title">Lane Heatmap</div>
        <div className="heat-gradient" />
        <div className="heat-labels">
          <span>Cool</span>
          <span>Moderate</span>
          <span>Hot</span>
        </div>
        <div style={{ marginTop: 8, fontSize: 9, color: 'var(--text-muted)', lineHeight: 1.6 }}>
          <div style={{ display: 'flex', gap: 6, alignItems: 'center', marginBottom: 4 }}>
            <span style={{ width: 16, height: 3, background: '#1e2535', borderRadius: 2, display: 'inline-block' }} />
            Normal lane
          </div>
          <div style={{ display: 'flex', gap: 6, alignItems: 'center', marginBottom: 4 }}>
            <span style={{ width: 16, height: 3, background: '#9b4dff', borderRadius: 2, display: 'inline-block', borderStyle: 'dashed' }} />
            Reserved
          </div>
          <div style={{ display: 'flex', gap: 6, alignItems: 'center', marginBottom: 4 }}>
            <span style={{ width: 10, height: 10, background: '#00d4ff', borderRadius: '50%', display: 'inline-block' }} />
            Intersection node
          </div>
          <div style={{ display: 'flex', gap: 6, alignItems: 'center' }}>
            <span style={{ fontSize: 12 }}>⬡</span>
            Robot (hex = ID)
          </div>
        </div>
      </div>

      <div className="panel">
        <div className="panel-title">Congestion Hotspots</div>
        {hotspots && hotspots.length > 0 ? (
          hotspots.map(([laneId, score], i) => (
            <div key={laneId} className="hotspot-item">
              <div style={{ flex: 1 }}>
                <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                  <span style={{ color: 'var(--text-secondary)' }}>{laneId}</span>
                  <span style={{ color: score > 0.7 ? 'var(--accent-red)' : score > 0.4 ? 'var(--accent-amber)' : 'var(--accent-green)' }}>
                    {(score * 100).toFixed(0)}%
                  </span>
                </div>
                <div
                  className="hotspot-bar"
                  style={{
                    width: `${score * 100}%`,
                    background: score > 0.7 ? 'var(--accent-red)' : score > 0.4 ? 'var(--accent-amber)' : 'var(--accent-green)',
                  }}
                />
              </div>
            </div>
          ))
        ) : (
          <div style={{ color: 'var(--text-muted)', fontSize: 10 }}>No congestion detected</div>
        )}
      </div>
    </>
  );
}
