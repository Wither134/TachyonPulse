import { AlertTriangle, Clock, Gauge, ShieldAlert } from 'lucide-react';

function getStatusBadge(status) {
  if (status === 'normal') return 'badge-emerald';
  if (status === 'warning') return 'badge-amber';
  if (status === 'critical') return 'badge-rose';
  return 'badge-slate';
}

function formatTime(isoString) {
  if (!isoString) return '—';
  const d = new Date(isoString);
  if (Number.isNaN(d.getTime())) return '—';
  return d.toLocaleTimeString([], {
    hour12: false,
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
  });
}

export default function BlockingView({ blockingStatus, blockingHistory }) {
  const status = blockingStatus?.status ?? 'unavailable';
  const thresholds = blockingStatus?.thresholds;
  const incidents = blockingHistory?.incidents ?? [];

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '20px' }}>
      <div className="kpi-grid-3">
        <div className="card kpi-card">
          <div className="kpi-header">
            <span>Event-Loop Status</span>
            <span
              className="kpi-icon"
              style={{
                color:
                  status === 'normal'
                    ? 'var(--accent-emerald)'
                    : status === 'warning'
                      ? 'var(--accent-amber)'
                      : status === 'critical'
                        ? 'var(--accent-rose)'
                        : 'var(--text-muted)',
              }}
            >
              <ShieldAlert size={17} />
            </span>
          </div>
          <div>
            <span className={`badge ${getStatusBadge(status)}`} style={{ textTransform: 'uppercase' }}>
              {status}
            </span>
          </div>
          <div className="kpi-sub">
            {blockingStatus?.note ?? 'Waiting for event-loop lag telemetry...'}
          </div>
        </div>

        <div className="card kpi-card">
          <div className="kpi-header">
            <span>Observed Event-Loop Lag</span>
            <span className="kpi-icon" style={{ color: 'var(--accent-cyan)' }}>
              <Gauge size={17} />
            </span>
          </div>
          <div className="kpi-value" style={{ color: 'var(--accent-cyan)' }}>
            {blockingStatus?.latest_lag_ms != null
              ? `${blockingStatus.latest_lag_ms} ms`
              : 'Unavailable'}
          </div>
          <div className="kpi-sub">
            Max observed:{' '}
            <span className="mono">
              {blockingStatus?.max_observed_lag_ms != null
                ? `${blockingStatus.max_observed_lag_ms} ms`
                : '—'}
            </span>{' '}
            · Samples: <span className="mono">{blockingStatus?.total_samples ?? 0}</span>
          </div>
        </div>

        <div className="card kpi-card">
          <div className="kpi-header">
            <span>Detected Stall Incidents</span>
            <span className="kpi-icon" style={{ color: 'var(--accent-amber)' }}>
              <AlertTriangle size={17} />
            </span>
          </div>
          <div
            className="kpi-value"
            style={{
              color:
                (blockingStatus?.incident_count ?? 0) > 0
                  ? 'var(--accent-amber)'
                  : 'var(--accent-emerald)',
            }}
          >
            {blockingStatus?.incident_count ?? 0}
          </div>
          <div className="kpi-sub">
            Warning: <span className="mono">{blockingStatus?.warning_count ?? 0}</span> · Critical:{' '}
            <span className="mono">{blockingStatus?.critical_count ?? 0}</span>
          </div>
        </div>
      </div>

      <div className="card">
        <div className="section-header" style={{ marginBottom: '0' }}>
          <div>
            <div className="section-title">Lag Monitor Configuration</div>
            <div className="chart-subtitle">
              Monitor active:{' '}
              <span className="mono">{blockingStatus?.monitoring_active ? 'Yes' : 'No'}</span> ·
              Sample interval:{' '}
              <span className="mono">{thresholds?.sample_interval_ms ?? 100} ms</span> ·
              Warning:{' '}
              <span className="mono">{thresholds?.warning_ms ?? 50} ms</span> ·
              Critical:{' '}
              <span className="mono">{thresholds?.critical_ms ?? 200} ms</span>
            </div>
          </div>
          <span className="status-pill mono">
            <Clock size={13} />
            <span>Last sample: {formatTime(blockingStatus?.last_sample_timestamp)}</span>
          </span>
        </div>
      </div>

      <div className="card">
        <div className="section-header">
          <div>
            <div className="section-title">Recent Blocking Incidents</div>
            <div className="chart-subtitle">
              Bounded incident log ({blockingHistory?.returned_records ?? 0} shown of{' '}
              {blockingHistory?.total_incidents ?? 0} total, max {blockingHistory?.max_history ?? 50} stored)
            </div>
          </div>
        </div>

        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Time</th>
                <th>Severity</th>
                <th>Observed Lag</th>
                <th>Threshold Exceeded</th>
                <th>Attribution</th>
              </tr>
            </thead>
            <tbody>
              {incidents.length === 0 ? (
                <tr>
                  <td colSpan={5} style={{ textAlign: 'center', color: 'var(--text-muted)', padding: '28px' }}>
                    No event-loop blocking incidents recorded.
                  </td>
                </tr>
              ) : (
                incidents.map((inc, idx) => (
                  <tr key={`${inc.timestamp}-${idx}`}>
                    <td className="mono">{formatTime(inc.timestamp)}</td>
                    <td>
                      <span className={`badge ${getStatusBadge(inc.severity)}`}>
                        {inc.severity}
                      </span>
                    </td>
                    <td className="mono" style={{ color: 'var(--accent-amber)' }}>
                      {inc.observed_lag_ms} ms
                    </td>
                    <td className="mono" style={{ color: 'var(--text-secondary)' }}>
                      &ge; {inc.threshold_exceeded_ms} ms
                    </td>
                    <td style={{ color: 'var(--text-secondary)' }}>
                      {inc.attribution_note}
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}

