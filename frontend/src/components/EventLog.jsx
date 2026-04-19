import React, { useEffect, useRef } from 'react';

const EVENT_STYLES = {
  arrived: 'arrived',
  deadlocks_resolved: 'deadlock',
  replan_congestion: 'replan',
  replan_broken_path: 'replan',
  waiting_reservation: 'replan',
  emergency: 'emergency',
};

function formatEvent(event) {
  const { event: type, robot_id, tick } = event;
  switch (type) {
    case 'arrived': return `${robot_id} reached goal`;
    case 'deadlocks_resolved': return `Deadlock resolved: ${event.robots?.join(', ')}`;
    case 'replan_congestion': return `${robot_id} replanning (congestion)`;
    case 'replan_broken_path': return `${robot_id} replanning (broken path)`;
    case 'waiting_reservation': return `${robot_id} waiting for reservation`;
    case 'resumed': return `${robot_id} resumed`;
    case 'deadlock_resolved': return `${robot_id} deadlock resolved`;
    default: return `${robot_id || ''} ${type}`;
  }
}

export default function EventLog({ events }) {
  const bottomRef = useRef(null);

  return (
    <div className="panel event-log" style={{ flex: 1 }}>
      <div className="panel-title">Event Log</div>
      <div style={{ maxHeight: 200, overflowY: 'auto' }}>
        {events.length === 0 && (
          <div style={{ color: 'var(--text-muted)', fontSize: 10, padding: '4px 0' }}>
            Waiting for events...
          </div>
        )}
        {events.map((ev, i) => (
          <div key={i} className="event-item">
            <span className="event-tick">{ev.tick}</span>
            <span className={`event-msg ${EVENT_STYLES[ev.event] || ''}`}>
              {formatEvent(ev)}
            </span>
          </div>
        ))}
        <div ref={bottomRef} />
      </div>
    </div>
  );
}
