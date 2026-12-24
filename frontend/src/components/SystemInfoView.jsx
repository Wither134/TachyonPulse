export default function SystemInfoView({ systemInfo, health, runtime }) {
  return (
    <div className="info-grid">
      <div className="card">
        <div className="section-title" style={{ marginBottom: '12px' }}>
          Host & Python Environment
        </div>
        <div className="info-list">
          <div className="info-row">
            <span className="info-key">Operating System</span>
            <span className="info-val">{systemInfo?.operating_system ?? '—'}</span>
          </div>
          <div className="info-row">
            <span className="info-key">Platform</span>
            <span className="info-val">{systemInfo?.platform ?? '—'}</span>
          </div>
          <div className="info-row">
            <span className="info-key">Processor</span>
            <span className="info-val">{systemInfo?.processor || '—'}</span>
          </div>
          <div className="info-row">
            <span className="info-key">CPU Cores</span>
            <span className="info-val">{systemInfo?.cpu_cores ?? '—'}</span>
          </div>
          <div className="info-row">
            <span className="info-key">Python Version</span>
            <span className="info-val">{systemInfo?.python_version ?? runtime?.python?.version ?? '—'}</span>
          </div>
        </div>
      </div>

      <div className="card">
        <div className="section-title" style={{ marginBottom: '12px' }}>
          Service & Process Details
        </div>
        <div className="info-list">
          <div className="info-row">
            <span className="info-key">Service</span>
            <span className="info-val">{health?.service ?? 'TachyonPulse'}</span>
          </div>
          <div className="info-row">
            <span className="info-key">Version</span>
            <span className="info-val">{health?.version ?? '—'}</span>
          </div>
          <div className="info-row">
            <span className="info-key">Health Status</span>
            <span className="info-val">
              <span className={`badge ${health?.status === 'healthy' ? 'badge-emerald' : 'badge-rose'}`}>
                {health?.status ?? 'unknown'}
              </span>
            </span>
          </div>
          <div className="info-row">
            <span className="info-key">Process ID (PID)</span>
            <span className="info-val">{runtime?.process?.pid ?? '—'}</span>
          </div>
          <div className="info-row">
            <span className="info-key">System RAM (Available / Total)</span>
            <span className="info-val">
              {runtime?.system?.available_memory_gb != null && runtime?.system?.total_memory_gb != null
                ? `${runtime.system.available_memory_gb} GB / ${runtime.system.total_memory_gb} GB`
                : '—'}
            </span>
          </div>
          <div className="info-row">
            <span className="info-key">Metric Collection Time</span>
            <span className="info-val">
              {runtime?.metric_collection_time_ms != null
                ? `${runtime.metric_collection_time_ms} ms`
                : '—'}
            </span>
          </div>
        </div>
      </div>
    </div>
  );
}
