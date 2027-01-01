import { AlertTriangle, Clock, Database, Gauge } from 'lucide-react';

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

export default function QueryPerformanceView({ queryData }) {
  const summary = queryData?.summary;
  const queries = queryData?.queries ?? [];
  const thresholdMs = queryData?.slow_query_threshold_ms ?? 500;
  const total = summary?.total_queries ?? 0;
  const slow = summary?.slow_queries ?? 0;

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '20px' }}>
      <div className="kpi-grid">
        <div className="card kpi-card">
          <div className="kpi-header">
            <span>Total Queries</span>
            <span className="kpi-icon" style={{ color: 'var(--accent-cyan)' }}>
              <Database size={17} />
            </span>
          </div>
          <div className="kpi-value" style={{ color: 'var(--accent-cyan)' }}>
            {total}
          </div>
          <div className="kpi-sub">
            Monitoring:{' '}
            <span className="mono">
              {queryData?.monitoring_enabled ? 'Enabled' : 'Disabled'}
            </span>
          </div>
        </div>

        <div className="card kpi-card">
          <div className="kpi-header">
            <span>Slow Queries</span>
            <span
              className="kpi-icon"
              style={{
                color: slow > 0 ? 'var(--accent-amber)' : 'var(--accent-emerald)',
              }}
            >
              <AlertTriangle size={17} />
            </span>
          </div>
          <div
            className="kpi-value"
            style={{
              color: slow > 0 ? 'var(--accent-amber)' : 'var(--accent-emerald)',
            }}
          >
            {slow}
          </div>
          <div className="kpi-sub">
            Threshold: <span className="mono">&ge; {thresholdMs} ms</span>
          </div>
        </div>

        <div className="card kpi-card">
          <div className="kpi-header">
            <span>Average Duration</span>
            <span className="kpi-icon" style={{ color: 'var(--accent-indigo)' }}>
              <Clock size={17} />
            </span>
          </div>
          <div className="kpi-value" style={{ color: 'var(--accent-indigo)' }}>
            {summary?.average_duration_ms != null
              ? `${summary.average_duration_ms} ms`
              : '—'}
          </div>
          <div className="kpi-sub">Across {total} recorded query(s)</div>
        </div>

        <div className="card kpi-card">
          <div className="kpi-header">
            <span>Max Duration</span>
            <span className="kpi-icon" style={{ color: 'var(--accent-amber)' }}>
              <Gauge size={17} />
            </span>
          </div>
          <div className="kpi-value" style={{ color: 'var(--accent-amber)' }}>
            {summary?.max_duration_ms != null
              ? `${summary.max_duration_ms} ms`
              : '—'}
          </div>
          <div className="kpi-sub">
            Max history: <span className="mono">{queryData?.max_history ?? 100}</span>
          </div>
        </div>
      </div>

      <div className="card">
        <div className="section-header">
          <div>
            <div className="section-title">Recorded Database Queries</div>
            <div className="chart-subtitle">
              {queryData?.note ?? 'Waiting for query performance data...'}
            </div>
          </div>
        </div>

        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Time</th>
                <th>Query Type</th>
                <th>Source</th>
                <th>Duration</th>
                <th>Status</th>
                <th>Summary</th>
              </tr>
            </thead>
            <tbody>
              {queries.length === 0 ? (
                <tr>
                  <td colSpan={6} style={{ textAlign: 'center', color: 'var(--text-muted)', padding: '28px' }}>
                    No database queries recorded yet. Real captured queries and demo entries (if any) will be clearly labeled here.
                  </td>
                </tr>
              ) : (
                queries.map((q, idx) => (
                  <tr key={`${q.timestamp}-${q.query_type}-${idx}`}>
                    <td className="mono">{formatTime(q.timestamp)}</td>
                    <td className="mono" style={{ fontWeight: 600 }}>{q.query_type}</td>
                    <td>
                      <span
                        className={`badge ${
                          q.source === 'captured' ? 'badge-emerald' : 'badge-slate'
                        }`}
                      >
                        {q.source}
                      </span>
                    </td>
                    <td
                      className="mono"
                      style={{
                        color: q.is_slow ? 'var(--accent-amber)' : 'var(--text-primary)',
                      }}
                    >
                      {q.duration_ms} ms
                    </td>
                    <td>
                      <span
                        className={`badge ${
                          q.is_slow ? 'badge-amber' : 'badge-emerald'
                        }`}
                      >
                        {q.is_slow ? 'Slow Query' : 'Normal'}
                      </span>
                    </td>
                    <td className="mono" style={{ color: 'var(--text-secondary)' }}>
                      {q.query_summary ?? '—'}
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

