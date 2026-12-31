import { AlertTriangle, Cpu, Flame, Activity } from 'lucide-react';

function getSamplingBadge(status) {
  if (status === 'active') return 'badge-emerald';
  if (status === 'initializing') return 'badge-amber';
  return 'badge-rose';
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

export default function HotspotsView({ hotspotData, hotspotHistory }) {
  const samplingStatus = hotspotData?.sampling_status ?? 'unavailable';
  const processCpu = hotspotData?.process_cpu_percent;
  const hotspotCount = hotspotData?.hotspot_count ?? 0;
  const hotspots = hotspotData?.hotspots ?? [];
  const threads = hotspotData?.threads ?? [];
  const warnings = hotspotData?.warnings ?? [];
  const records = hotspotHistory?.records ?? [];
  const thresholds = hotspotData?.thresholds;

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '20px' }}>
      <div className="kpi-grid-3">
        <div className="card kpi-card">
          <div className="kpi-header">
            <span>Process CPU Usage</span>
            <span className="kpi-icon" style={{ color: 'var(--accent-cyan)' }}>
              <Cpu size={17} />
            </span>
          </div>
          <div className="kpi-value" style={{ color: 'var(--accent-cyan)' }}>
            {processCpu != null ? `${processCpu.toFixed(1)}%` : 'Unavailable'}
          </div>
          <div className="kpi-sub">
            Process threshold:{' '}
            <span className="mono">{thresholds?.process_cpu_percent ?? 80}%</span>{' '}
            {hotspotData?.process_hotspot ? '· Exceeded' : '· Normal'}
          </div>
        </div>

        <div className="card kpi-card">
          <div className="kpi-header">
            <span>Potential Hotspot Threads</span>
            <span
              className="kpi-icon"
              style={{
                color: hotspotCount > 0 ? 'var(--accent-amber)' : 'var(--accent-emerald)',
              }}
            >
              <Flame size={17} />
            </span>
          </div>
          <div
            className="kpi-value"
            style={{
              color: hotspotCount > 0 ? 'var(--accent-amber)' : 'var(--accent-emerald)',
            }}
          >
            {hotspotCount}
          </div>
          <div className="kpi-sub">
            Thread threshold:{' '}
            <span className="mono">{thresholds?.thread_cpu_percent ?? 50}%</span>
          </div>
        </div>

        <div className="card kpi-card">
          <div className="kpi-header">
            <span>Sampling Status</span>
            <span className="kpi-icon" style={{ color: 'var(--accent-indigo)' }}>
              <Activity size={17} />
            </span>
          </div>
          <div>
            <span
              className={`badge ${getSamplingBadge(samplingStatus)}`}
              style={{ textTransform: 'capitalize' }}
            >
              {samplingStatus}
            </span>
          </div>
          <div className="kpi-sub">
            OS: <span className="mono">{hotspotData?.operating_system ?? '—'}</span> ·
            Per-thread CPU:{' '}
            <span className="mono">
              {hotspotData?.per_thread_cpu_available ? 'Available' : 'Unavailable'}
            </span>
          </div>
        </div>
      </div>

      {warnings.length > 0 && (
        <div className="card" style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
          {warnings.map((w, idx) => (
            <div
              key={idx}
              style={{
                display: 'flex',
                alignItems: 'center',
                gap: '8px',
                fontSize: '12.5px',
                color: 'var(--text-secondary)',
              }}
            >
              <AlertTriangle size={15} color="var(--accent-amber)" />
              <span>{w}</span>
            </div>
          ))}
        </div>
      )}

      {hotspots.length > 0 && (
        <div className="card">
          <div className="section-header" style={{ marginBottom: '10px' }}>
            <div className="section-title">Detected Potential CPU Hotspots</div>
          </div>
          <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
            {hotspots.map((h) => (
              <div
                key={`${h.thread_id}-${h.native_id}`}
                className="alert-error"
                style={{
                  background: 'rgba(251, 191, 36, 0.08)',
                  borderColor: 'rgba(251, 191, 36, 0.3)',
                  color: '#fde68a',
                }}
              >
                <div className="alert-error-left">
                  <Flame size={16} color="var(--accent-amber)" />
                  <span>{h.reason}</span>
                </div>
                <span className="badge badge-amber">{h.classification}</span>
              </div>
            ))}
          </div>
        </div>
      )}

      <div className="card">
        <div className="section-header">
          <div>
            <div className="section-title">Per-Thread CPU Usage</div>
            <div className="chart-subtitle">
              {hotspotData?.note ?? 'Waiting for consecutive CPU samples...'}
            </div>
          </div>
        </div>

        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Thread Name</th>
                <th>Thread ID</th>
                <th>OS Native ID</th>
                <th>Thread CPU</th>
                <th>Cumulative CPU Time</th>
                <th>Status</th>
              </tr>
            </thead>
            <tbody>
              {threads.length === 0 ? (
                <tr>
                  <td colSpan={6} style={{ textAlign: 'center', color: 'var(--text-muted)', padding: '24px' }}>
                    {hotspotData?.per_thread_cpu_available
                      ? 'No thread CPU samples available.'
                      : 'Per-thread CPU measurement is unavailable.'}
                  </td>
                </tr>
              ) : (
                threads.map((t) => (
                  <tr key={`${t.thread_id}-${t.native_id}`}>
                    <td style={{ fontWeight: 600 }}>{t.thread_name}</td>
                    <td className="mono" style={{ color: 'var(--text-secondary)' }}>
                      {t.thread_id}
                    </td>
                    <td className="mono" style={{ color: 'var(--text-secondary)' }}>
                      {t.native_id ?? '—'}
                    </td>
                    <td className="mono">
                      {t.cpu_percent != null ? `${t.cpu_percent.toFixed(2)}%` : 'Pending baseline'}
                    </td>
                    <td className="mono" style={{ color: 'var(--text-secondary)' }}>
                      {t.cpu_time_seconds != null ? `${t.cpu_time_seconds}s` : '—'}
                    </td>
                    <td>
                      {t.is_potential_hotspot ? (
                        <span className="badge badge-amber">Potential Hotspot</span>
                      ) : (
                        <span className="badge badge-emerald">Normal</span>
                      )}
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>

      <div className="card">
        <div className="section-header">
          <div>
            <div className="section-title">Recent Hotspot History</div>
            <div className="chart-subtitle">
              Bounded sampling history ({hotspotHistory?.total_records ?? 0} /{' '}
              {hotspotHistory?.max_history ?? 50} max records)
            </div>
          </div>
        </div>

        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Time</th>
                <th>Sampling Status</th>
                <th>Process CPU</th>
                <th>Hotspot Threads</th>
                <th>Summary</th>
              </tr>
            </thead>
            <tbody>
              {records.length === 0 ? (
                <tr>
                  <td colSpan={5} style={{ textAlign: 'center', color: 'var(--text-muted)', padding: '24px' }}>
                    No hotspot history recorded yet.
                  </td>
                </tr>
              ) : (
                records.map((rec, idx) => (
                  <tr key={`${rec.timestamp}-${idx}`}>
                    <td className="mono">{formatTime(rec.timestamp)}</td>
                    <td>
                      <span className={`badge ${getSamplingBadge(rec.sampling_status)}`}>
                        {rec.sampling_status}
                      </span>
                    </td>
                    <td className="mono">
                      {rec.process_cpu_percent != null ? `${rec.process_cpu_percent.toFixed(1)}%` : '—'}
                    </td>
                    <td className="mono">{rec.hotspot_count}</td>
                    <td style={{ color: 'var(--text-secondary)' }}>{rec.note}</td>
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

