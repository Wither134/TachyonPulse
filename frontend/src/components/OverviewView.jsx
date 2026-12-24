import { Activity, Cpu, HardDrive, Layers, Server } from 'lucide-react';
import MetricChart from './MetricChart';

export default function OverviewView({ runtime, threadsData, asyncData, history }) {
  const processCpu = runtime?.process?.cpu_percent ?? 0;
  const systemCpu = runtime?.system?.cpu_percent ?? 0;
  const processMemMb = runtime?.process?.memory_mb ?? 0;
  const systemMemPct = runtime?.system?.memory_percent ?? 0;
  const totalMemGb = runtime?.system?.total_memory_gb ?? 0;
  const availableMemGb = runtime?.system?.available_memory_gb ?? 0;

  const pythonActiveThreads = runtime?.python?.active_threads ?? threadsData?.summary?.alive_threads ?? 0;
  const osProcessThreads = runtime?.process?.thread_count ?? 0;
  const daemonThreads = runtime?.python?.daemon_threads ?? threadsData?.summary?.daemon_threads ?? 0;

  const asyncSummary = asyncData?.summary;

  return (
    <>
      <div className="kpi-grid-3">
        <div className="card kpi-card">
          <div className="kpi-header">
            <span>System CPU Usage</span>
            <span className="kpi-icon" style={{ color: 'var(--accent-cyan)' }}>
              <Cpu size={17} />
            </span>
          </div>
          <div className="kpi-value" style={{ color: 'var(--accent-cyan)' }}>
            {systemCpu.toFixed(1)}%
          </div>
          <div className="kpi-sub">
            Host-wide CPU utilization (<span className="mono">psutil.cpu_percent</span>)
          </div>
        </div>

        <div className="card kpi-card">
          <div className="kpi-header">
            <span>TachyonPulse Process CPU</span>
            <span className="kpi-icon" style={{ color: 'var(--accent-emerald)' }}>
              <Cpu size={17} />
            </span>
          </div>
          <div className="kpi-value" style={{ color: 'var(--accent-emerald)' }}>
            {processCpu.toFixed(1)}%
          </div>
          <div className="kpi-sub">
            PID <span className="mono">{runtime?.process?.pid ?? '—'}</span> · Process CPU delta
          </div>
        </div>

        <div className="card kpi-card">
          <div className="kpi-header">
            <span>Process RSS Memory</span>
            <span className="kpi-icon" style={{ color: 'var(--accent-amber)' }}>
              <HardDrive size={17} />
            </span>
          </div>
          <div className="kpi-value" style={{ color: 'var(--accent-amber)' }}>
            {processMemMb.toFixed(1)} MB
          </div>
          <div className="kpi-sub">
            Resident Set Size of Python process
          </div>
        </div>

        <div className="card kpi-card">
          <div className="kpi-header">
            <span>System RAM</span>
            <span className="kpi-icon" style={{ color: 'var(--accent-indigo)' }}>
              <Server size={17} />
            </span>
          </div>
          <div className="kpi-value" style={{ color: 'var(--accent-indigo)' }}>
            {systemMemPct.toFixed(1)}%
          </div>
          <div className="kpi-sub">
            Available: <span className="mono">{availableMemGb} GB</span> / Total:{' '}
            <span className="mono">{totalMemGb} GB</span>
          </div>
        </div>

        <div className="card kpi-card">
          <div className="kpi-header">
            <span>Thread Statistics</span>
            <span className="kpi-icon" style={{ color: 'var(--accent-emerald)' }}>
              <Layers size={17} />
            </span>
          </div>
          <div className="kpi-value" style={{ color: 'var(--accent-emerald)' }}>
            {pythonActiveThreads} <span style={{ fontSize: '14px', fontWeight: 500, color: 'var(--text-secondary)' }}>Python</span>
          </div>
          <div className="kpi-sub">
            OS Process Threads: <span className="mono">{osProcessThreads}</span> · Daemon:{' '}
            <span className="mono">{daemonThreads}</span>
          </div>
        </div>

        <div className="card kpi-card">
          <div className="kpi-header">
            <span>Asyncio Tasks (Event Loop)</span>
            <span className="kpi-icon" style={{ color: 'var(--accent-cyan)' }}>
              <Activity size={17} />
            </span>
          </div>
          <div className="kpi-value" style={{ color: 'var(--accent-cyan)' }}>
            {asyncSummary?.total_tasks ?? 0}{' '}
            <span style={{ fontSize: '14px', fontWeight: 500, color: 'var(--text-secondary)' }}>
              active
            </span>
          </div>
          <div className="kpi-sub">
            App: <span className="mono">{asyncSummary?.application_active_tasks ?? 0}</span> ·
            Framework: <span className="mono">{asyncSummary?.framework_active_tasks ?? 0}</span> ·
            Done:{' '}
            <span className="mono">
              {asyncSummary?.completed_tasks != null ? asyncSummary.completed_tasks : 'Unavailable'}
            </span>{' '}
            · Cancelled:{' '}
            <span className="mono">
              {asyncSummary?.cancelled_tasks != null ? asyncSummary.cancelled_tasks : 'Unavailable'}
            </span>
          </div>
        </div>
      </div>

      <div className="charts-grid">
        <MetricChart
          title="CPU Utilization (%)"
          subtitle="System CPU vs TachyonPulse Process CPU (real timestamps, max 60 samples)"
          data={history}
          unit="%"
          maxY={100}
          series={[
            { key: 'systemCpu', label: 'System CPU (%)', color: '#22d3ee' },
            { key: 'processCpu', label: 'Process CPU (%)', color: '#34d399' },
          ]}
        />

        <MetricChart
          title="System RAM Usage (%)"
          subtitle={`Host memory utilization (${availableMemGb} GB available of ${totalMemGb} GB)`}
          data={history}
          unit="%"
          maxY={100}
          series={[
            { key: 'systemMem', label: 'System RAM (%)', color: '#818cf8' },
          ]}
        />
      </div>

      <div className="card">
        <div className="section-header" style={{ marginBottom: '8px' }}>
          <div>
            <div className="section-title">Process RSS Memory (MB)</div>
            <div className="chart-subtitle">
              TachyonPulse Python process resident set size over time · Metric collection time:{' '}
              <span className="mono">
                {runtime?.metric_collection_time_ms != null
                  ? `${runtime.metric_collection_time_ms} ms`
                  : '—'}
              </span>
            </div>
          </div>
          <span className="badge badge-slate mono">
            {history.length} / 60 samples
          </span>
        </div>
        <MetricChart
          title=""
          subtitle=""
          data={history}
          unit=" MB"
          maxY={null}
          series={[
            { key: 'processMemMb', label: 'Process RSS (MB)', color: '#fbbf24' },
          ]}
        />
      </div>
    </>
  );
}
