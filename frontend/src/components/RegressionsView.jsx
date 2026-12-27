import { AlertTriangle, CheckCircle2, Crosshair, ShieldAlert } from 'lucide-react';

const METRIC_ROWS = [
  { key: 'process_cpu_percent', label: 'Process CPU Usage', unit: '%' },
  { key: 'process_memory_mb', label: 'Process RSS Memory', unit: 'MB' },
  { key: 'thread_count', label: 'OS Process Thread Count', unit: 'threads' },
  { key: 'active_async_tasks', label: 'Active Async Tasks', unit: 'tasks' },
  { key: 'profiler_overhead_ms', label: 'Metric Collection Overhead', unit: 'ms' },
];

function getSeverityBadge(severity) {
  if (severity === 'high') return 'badge-rose';
  if (severity === 'medium') return 'badge-amber';
  if (severity === 'low') return 'badge-amber';
  return 'badge-emerald';
}

function formatTimestamp(isoString) {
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

export default function RegressionsView({
  regressionData,
  onCaptureBaseline,
  capturingBaseline,
}) {
  const baselineAvailable = regressionData?.baseline_available ?? false;
  const severity = regressionData?.severity ?? 'none';
  const alerts = regressionData?.potential_regressions ?? [];
  const skipped = regressionData?.skipped_metrics ?? [];
  const current = regressionData?.current_metrics ?? {};
  const baseline = regressionData?.baseline_metrics ?? {};
  const thresholds = regressionData?.thresholds ?? {};

  const alertByMetric = Object.fromEntries(alerts.map((a) => [a.metric, a]));
  const skippedByMetric = Object.fromEntries(skipped.map((s) => [s.metric, s]));

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '20px' }}>
      <div className="kpi-grid-3">
        <div className="card kpi-card">
          <div className="kpi-header">
            <span>Baseline Status</span>
            <span className="kpi-icon" style={{ color: 'var(--accent-cyan)' }}>
              <Crosshair size={17} />
            </span>
          </div>
          <div>
            <span
              className={`badge ${baselineAvailable ? 'badge-emerald' : 'badge-amber'}`}
            >
              {baselineAvailable ? 'Captured' : 'Not Captured'}
            </span>
          </div>
          <div className="kpi-sub">
            Captured at:{' '}
            <span className="mono">
              {formatTimestamp(regressionData?.baseline_captured_at)}
            </span>
          </div>
        </div>

        <div className="card kpi-card">
          <div className="kpi-header">
            <span>Potential Regression Severity</span>
            <span
              className="kpi-icon"
              style={{
                color:
                  severity === 'none'
                    ? 'var(--accent-emerald)'
                    : severity === 'high'
                      ? 'var(--accent-rose)'
                      : 'var(--accent-amber)',
              }}
            >
              <ShieldAlert size={17} />
            </span>
          </div>
          <div>
            <span className={`badge ${getSeverityBadge(severity)}`}>
              {severity === 'none' ? 'None' : severity}
            </span>
          </div>
          <div className="kpi-sub">
            {alerts.length} potential regression alert(s)
          </div>
        </div>

        <div className="card kpi-card">
          <div className="kpi-header">
            <span>Last Analysis</span>
            <span className="kpi-icon" style={{ color: 'var(--accent-indigo)' }}>
              <CheckCircle2 size={17} />
            </span>
          </div>
          <div className="kpi-value" style={{ fontSize: '22px' }}>
            {formatTimestamp(regressionData?.timestamp)}
          </div>
          <div className="kpi-sub">
            Status: <span className="mono">{regressionData?.status ?? '—'}</span>
          </div>
        </div>
      </div>

      <div className="card">
        <div className="section-header" style={{ marginBottom: alerts.length > 0 ? '14px' : '0' }}>
          <div>
            <div className="section-title">Performance Regression Analysis</div>
            <div className="chart-subtitle">
              {regressionData?.summary ?? 'Waiting for regression analysis...'}
            </div>
          </div>
          <button
            className="btn btn-primary"
            onClick={onCaptureBaseline}
            disabled={capturingBaseline}
          >
            <Crosshair size={14} />
            <span>
              {capturingBaseline
                ? 'Capturing...'
                : baselineAvailable
                  ? 'Recapture Baseline'
                  : 'Capture Baseline'}
            </span>
          </button>
        </div>

        {alerts.length > 0 && (
          <div style={{ display: 'flex', flexDirection: 'column', gap: '10px' }}>
            {alerts.map((alert) => (
              <div key={alert.metric} className="alert-error" style={{ background: 'rgba(251, 191, 36, 0.08)', borderColor: 'rgba(251, 191, 36, 0.3)', color: '#fde68a' }}>
                <div className="alert-error-left">
                  <AlertTriangle size={17} color="var(--accent-amber)" />
                  <span>{alert.message}</span>
                </div>
                <span className={`badge ${getSeverityBadge(alert.severity)}`}>
                  {alert.severity}
                </span>
              </div>
            ))}
          </div>
        )}
      </div>

      <div className="card">
        <div className="section-header">
          <div>
            <div className="section-title">Metric Comparison & Thresholds</div>
            <div className="chart-subtitle">
              Compares live runtime metrics against the captured baseline. Zero or missing baselines are skipped to avoid false alerts.
            </div>
          </div>
        </div>

        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Metric</th>
                <th>Current</th>
                <th>Baseline</th>
                <th>Change</th>
                <th>Threshold</th>
                <th>Status</th>
              </tr>
            </thead>
            <tbody>
              {METRIC_ROWS.map((row) => {
                const curVal = current[row.key];
                const baseVal = baseline[row.key];
                const thresh = thresholds[row.key];
                const alert = alertByMetric[row.key];
                const skip = skippedByMetric[row.key];

                let changeLabel = '—';
                if (
                  baselineAvailable &&
                  curVal != null &&
                  baseVal != null &&
                  Number(baseVal) > 0
                ) {
                  const pct = ((Number(curVal) - Number(baseVal)) / Number(baseVal)) * 100;
                  const sign = pct > 0 ? '+' : '';
                  changeLabel = `${sign}${pct.toFixed(1)}%`;
                }

                return (
                  <tr key={row.key}>
                    <td style={{ fontWeight: 600 }}>{row.label}</td>
                    <td className="mono">
                      {curVal != null ? `${curVal} ${row.unit}` : 'Unavailable'}
                    </td>
                    <td className="mono" style={{ color: 'var(--text-secondary)' }}>
                      {baselineAvailable && baseVal != null
                        ? `${baseVal} ${row.unit}`
                        : '—'}
                    </td>
                    <td className="mono">{changeLabel}</td>
                    <td className="mono" style={{ color: 'var(--text-secondary)' }}>
                      {thresh != null ? `+${thresh}%` : '—'}
                    </td>
                    <td>
                      {!baselineAvailable ? (
                        <span className="badge badge-slate">No Baseline</span>
                      ) : alert ? (
                        <span className={`badge ${getSeverityBadge(alert.severity)}`}>
                          Potential Regression
                        </span>
                      ) : skip ? (
                        <span className="badge badge-slate" title={skip.reason}>
                          Skipped ({skip.reason === 'zero_or_nonpositive_baseline' ? 'Zero Baseline' : 'Missing'})
                        </span>
                      ) : (
                        <span className="badge badge-emerald">Normal</span>
                      )}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}

