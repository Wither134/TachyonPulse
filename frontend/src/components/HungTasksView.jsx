import { Fragment, useState } from 'react';
import {
  Activity,
  AlertTriangle,
  ChevronDown,
  ChevronRight,
  Clock,
  Hourglass,
} from 'lucide-react';
import StackTracePanel from './StackTracePanel';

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

export default function HungTasksView({
  hungData,
  thresholdSeconds,
  onThresholdChange,
}) {
  const [expandedIds, setExpandedIds] = useState({});
  const [thresholdInput, setThresholdInput] = useState(String(thresholdSeconds));

  const activeCount = hungData?.active_task_count ?? 0;
  const stalledCount = hungData?.potentially_stalled_count ?? 0;
  const tasks = hungData?.tasks ?? [];
  const warnings = hungData?.warnings ?? [];

  const toggleExpand = (id) => {
    setExpandedIds((prev) => ({ ...prev, [id]: !prev[id] }));
  };

  const handleApplyThreshold = (e) => {
    e.preventDefault();
    const parsed = Number(thresholdInput);
    if (!Number.isFinite(parsed) || parsed <= 0) return;
    onThresholdChange(parsed);
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '20px' }}>
      <div className="kpi-grid-3">
        <div className="card kpi-card">
          <div className="kpi-header">
            <span>Active Event-Loop Tasks</span>
            <span className="kpi-icon" style={{ color: 'var(--accent-cyan)' }}>
              <Activity size={17} />
            </span>
          </div>
          <div className="kpi-value" style={{ color: 'var(--accent-cyan)' }}>
            {activeCount}
          </div>
          <div className="kpi-sub">
            Pending tasks inspected on monitored loop
          </div>
        </div>

        <div className="card kpi-card">
          <div className="kpi-header">
            <span>Potentially Stalled Tasks</span>
            <span
              className="kpi-icon"
              style={{
                color: stalledCount > 0 ? 'var(--accent-amber)' : 'var(--accent-emerald)',
              }}
            >
              <Hourglass size={17} />
            </span>
          </div>
          <div
            className="kpi-value"
            style={{
              color: stalledCount > 0 ? 'var(--accent-amber)' : 'var(--accent-emerald)',
            }}
          >
            {stalledCount}
          </div>
          <div className="kpi-sub">
            Threshold: <span className="mono">{hungData?.threshold_seconds ?? thresholdSeconds}s</span>
          </div>
        </div>

        <div className="card kpi-card">
          <div className="kpi-header">
            <span>Last Detection Check</span>
            <span className="kpi-icon" style={{ color: 'var(--accent-indigo)' }}>
              <Clock size={17} />
            </span>
          </div>
          <div className="kpi-value" style={{ fontSize: '22px' }}>
            {formatTime(hungData?.detection_timestamp)}
          </div>
          <div className="kpi-sub">
            Evaluates age &amp; observed stack progress
          </div>
        </div>
      </div>

      {warnings.length > 0 && (
        <div className="card" style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
          <div className="section-title" style={{ fontSize: '14px' }}>
            Detection Limitations &amp; Notices
          </div>
          {warnings.map((w, idx) => (
            <div
              key={idx}
              style={{
                display: 'flex',
                alignItems: 'flex-start',
                gap: '8px',
                fontSize: '12.5px',
                color: 'var(--text-secondary)',
              }}
            >
              <AlertTriangle size={15} color="var(--accent-amber)" style={{ flexShrink: 0, marginTop: '2px' }} />
              <span>{w}</span>
            </div>
          ))}
        </div>
      )}

      <div className="card">
        <div className="section-header">
          <div>
            <div className="section-title">Hung Async Task Detection</div>
            <div className="chart-subtitle">
              Tasks pending longer than the threshold with no observed stack progress are labeled{' '}
              <span className="mono">potentially_stalled</span>.
            </div>
          </div>

          <form
            onSubmit={handleApplyThreshold}
            style={{ display: 'flex', alignItems: 'center', gap: '8px', flexWrap: 'wrap' }}
          >
            <label htmlFor="hung-threshold-input" style={{ fontSize: '12.5px', color: 'var(--text-secondary)' }}>
              Threshold (s):
            </label>
            <input
              id="hung-threshold-input"
              type="number"
              min="1"
              step="1"
              className="search-input"
              style={{ minWidth: '90px', width: '90px' }}
              value={thresholdInput}
              onChange={(e) => setThresholdInput(e.target.value)}
            />
            <button type="submit" className="btn btn-primary">
              Apply
            </button>
          </form>
        </div>

        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th style={{ width: '36px' }}></th>
                <th>Task Name</th>
                <th>Task ID</th>
                <th>Age</th>
                <th>Detection Reason</th>
                <th>Stack Depth</th>
              </tr>
            </thead>
            <tbody>
              {tasks.length === 0 ? (
                <tr>
                  <td colSpan={6} style={{ textAlign: 'center', color: 'var(--text-muted)', padding: '28px' }}>
                    No potentially stalled tasks detected at threshold {hungData?.threshold_seconds ?? thresholdSeconds}s.
                  </td>
                </tr>
              ) : (
                tasks.map((task) => {
                  const isOpen = !!expandedIds[task.task_id];
                  return (
                    <Fragment key={task.task_id}>
                      <tr
                        className="data-row"
                        onClick={() => toggleExpand(task.task_id)}
                      >
                        <td>
                          {isOpen ? (
                            <ChevronDown size={16} color="var(--accent-cyan)" />
                          ) : (
                            <ChevronRight size={16} color="var(--text-muted)" />
                          )}
                        </td>
                        <td>
                          <div style={{ fontWeight: 600 }}>{task.task_name}</div>
                          <div className="mono" style={{ fontSize: '11.5px', color: 'var(--text-muted)' }}>
                            {task.coroutine}
                          </div>
                        </td>
                        <td className="mono" style={{ color: 'var(--text-secondary)' }}>
                          {task.task_id}
                        </td>
                        <td className="mono" style={{ color: 'var(--accent-amber)' }}>
                          {task.age_seconds != null ? `${task.age_seconds}s` : 'Unavailable'}
                        </td>
                        <td style={{ color: 'var(--text-secondary)', maxWidth: '380px' }}>
                          <span className="badge badge-amber" style={{ marginRight: '6px' }}>
                            {task.classification}
                          </span>
                          {task.reason}
                        </td>
                        <td className="mono">{task.stack_depth}</td>
                      </tr>
                      {isOpen && (
                        <tr className="stack-row">
                          <td colSpan={6}>
                            <StackTracePanel
                              title={`Stack Trace — ${task.task_name} (${task.coroutine})`}
                              frames={task.stack}
                            />
                          </td>
                        </tr>
                      )}
                    </Fragment>
                  );
                })
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}

