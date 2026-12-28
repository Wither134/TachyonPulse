import { AlertTriangle, CheckCircle2, Clock, HeartPulse } from 'lucide-react';

function getHealthBadge(status) {
  if (status === 'HEALTHY') return 'badge-emerald';
  if (status === 'DEGRADED') return 'badge-amber';
  if (status === 'UNHEALTHY') return 'badge-rose';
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

export default function ProfilerHealthView({ healthData, historyData }) {
  const status = healthData?.status ?? '—';
  const reasons = healthData?.status_reasons ?? [];
  const durations = healthData?.durations_ms ?? {};
  const recentFailures = healthData?.recent_failures ?? [];
  const records = historyData?.records ?? [];

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '20px' }}>
      <div className="kpi-grid-3">
        <div className="card kpi-card">
          <div className="kpi-header">
            <span>Profiler Health Status</span>
            <span
              className="kpi-icon"
              style={{
                color:
                  status === 'HEALTHY'
                    ? 'var(--accent-emerald)'
                    : status === 'DEGRADED'
                      ? 'var(--accent-amber)'
                      : 'var(--accent-rose)',
              }}
            >
              <HeartPulse size={17} />
            </span>
          </div>
          <div>
            <span className={`badge ${getHealthBadge(status)}`}>{status}</span>
          </div>
          <div className="kpi-sub">
            {reasons[0] ?? 'Waiting for profiler health data...'}
          </div>
        </div>

        <div className="card kpi-card">
          <div className="kpi-header">
            <span>Last Successful Collection</span>
            <span className="kpi-icon" style={{ color: 'var(--accent-cyan)' }}>
              <CheckCircle2 size={17} />
            </span>
          </div>
          <div className="kpi-value" style={{ fontSize: '22px' }}>
            {formatTime(healthData?.last_success_timestamp)}
          </div>
          <div className="kpi-sub">
            Total collections: <span className="mono">{healthData?.total_collections ?? 0}</span> ·
            Missing events: <span className="mono">{healthData?.missing_metric_events ?? 0}</span>
          </div>
        </div>

        <div className="card kpi-card">
          <div className="kpi-header">
            <span>Collection Failures</span>
            <span className="kpi-icon" style={{ color: 'var(--accent-amber)' }}>
              <AlertTriangle size={17} />
            </span>
          </div>
          <div className="kpi-value" style={{ color: (healthData?.consecutive_failures ?? 0) > 0 ? 'var(--accent-rose)' : 'var(--accent-emerald)' }}>
            {healthData?.consecutive_failures ?? 0}{' '}
            <span style={{ fontSize: '14px', fontWeight: 500, color: 'var(--text-secondary)' }}>
              consecutive
            </span>
          </div>
          <div className="kpi-sub">
            Total failures: <span className="mono">{healthData?.total_failures ?? 0}</span>
          </div>
        </div>
      </div>

      <div className="card">
        <div className="section-header" style={{ marginBottom: '12px' }}>
          <div>
            <div className="section-title">Latest Collector Durations</div>
            <div className="chart-subtitle">
              Measured execution time per collector (thresholds: Degraded &ge;{' '}
              <span className="mono">{healthData?.thresholds?.degraded_duration_ms ?? 100} ms</span>,
              Unhealthy &ge;{' '}
              <span className="mono">{healthData?.thresholds?.unhealthy_duration_ms ?? 500} ms</span>)
            </div>
          </div>
        </div>

        <div className="kpi-grid-3">
          <div className="card" style={{ background: 'var(--bg-app)' }}>
            <div className="kpi-header">
              <span>Metrics Sampler</span>
              <Clock size={15} color="var(--accent-cyan)" />
            </div>
            <div className="kpi-value" style={{ fontSize: '22px', marginTop: '6px' }}>
              {durations.metrics != null ? `${durations.metrics} ms` : '—'}
            </div>
          </div>
          <div className="card" style={{ background: 'var(--bg-app)' }}>
            <div className="kpi-header">
              <span>Thread Collector</span>
              <Clock size={15} color="var(--accent-indigo)" />
            </div>
            <div className="kpi-value" style={{ fontSize: '22px', marginTop: '6px' }}>
              {durations.threads != null ? `${durations.threads} ms` : '—'}
            </div>
          </div>
          <div className="card" style={{ background: 'var(--bg-app)' }}>
            <div className="kpi-header">
              <span>Async Collector</span>
              <Clock size={15} color="var(--accent-emerald)" />
            </div>
            <div className="kpi-value" style={{ fontSize: '22px', marginTop: '6px' }}>
              {durations.async_tasks != null ? `${durations.async_tasks} ms` : '—'}
            </div>
          </div>
        </div>
      </div>

      {recentFailures.length > 0 && (
        <div className="card">
          <div className="section-header" style={{ marginBottom: '10px' }}>
            <div className="section-title">Recent Failures</div>
          </div>
          <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
            {recentFailures.map((fail, idx) => (
              <div key={`${fail.timestamp}-${idx}`} className="alert-error">
                <div className="alert-error-left">
                  <AlertTriangle size={16} color="var(--accent-rose)" />
                  <span>
                    <strong className="mono">[{fail.collector}]</strong> {fail.error}
                  </span>
                </div>
                <span className="mono" style={{ fontSize: '12px' }}>
                  {formatTime(fail.timestamp)}
                </span>
              </div>
            ))}
          </div>
        </div>
      )}

      <div className="card">
        <div className="section-header">
          <div>
            <div className="section-title">Health History</div>
            <div className="chart-subtitle">
              Bounded recent collection events ({historyData?.total_records ?? 0} /{' '}
              {historyData?.max_history ?? 50} max records)
            </div>
          </div>
        </div>

        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Time</th>
                <th>Collector</th>
                <th>Result</th>
                <th>Duration</th>
                <th>Notes</th>
                <th>Status</th>
              </tr>
            </thead>
            <tbody>
              {records.length === 0 ? (
                <tr>
                  <td colSpan={6} style={{ textAlign: 'center', color: 'var(--text-muted)', padding: '24px' }}>
                    No collection history recorded yet.
                  </td>
                </tr>
              ) : (
                records.map((rec, idx) => (
                  <tr key={`${rec.timestamp}-${rec.collector}-${idx}`}>
                    <td className="mono">{formatTime(rec.timestamp)}</td>
                    <td className="mono">{rec.collector}</td>
                    <td>
                      <span className={`badge ${rec.success ? 'badge-emerald' : 'badge-rose'}`}>
                        {rec.success ? 'Success' : 'Failed'}
                      </span>
                    </td>
                    <td className="mono">{rec.duration_ms} ms</td>
                    <td style={{ color: 'var(--text-secondary)' }}>
                      {rec.error
                        ? rec.error
                        : rec.missing_fields?.length > 0
                          ? `Missing: ${rec.missing_fields.join(', ')}`
                          : 'OK'}
                    </td>
                    <td>
                      <span className={`badge ${getHealthBadge(rec.status_after)}`}>
                        {rec.status_after}
                      </span>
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

