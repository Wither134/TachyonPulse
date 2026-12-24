import { Fragment, useMemo, useState } from 'react';
import { ChevronDown, ChevronRight } from 'lucide-react';
import StackTracePanel from './StackTracePanel';

export default function AsyncTasksView({ asyncData }) {
  const [categoryFilter, setCategoryFilter] = useState('all');
  const [search, setSearch] = useState('');
  const [expandedIds, setExpandedIds] = useState({});

  const tasks = asyncData?.tasks ?? [];
  const summary = asyncData?.summary;
  const lifecycle = asyncData?.lifecycle;
  const trackingEnabled = summary?.lifecycle_tracking_enabled ?? false;
  const recentFinished = lifecycle?.recent_finished ?? [];

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    return tasks.filter((task) => {
      if (categoryFilter !== 'all' && task.category !== categoryFilter) {
        return false;
      }
      if (!q) return true;
      return (
        String(task.task_name ?? '').toLowerCase().includes(q) ||
        String(task.coroutine ?? '').toLowerCase().includes(q)
      );
    });
  }, [tasks, categoryFilter, search]);

  const toggleExpand = (id) => {
    setExpandedIds((prev) => ({ ...prev, [id]: !prev[id] }));
  };

  const getStatusBadge = (status) => {
    if (status === 'pending') return 'badge-amber';
    if (status === 'done') return 'badge-emerald';
    if (status === 'cancelled') return 'badge-rose';
    return 'badge-slate';
  };

  const formatCount = (val) => (val != null ? val : 'Unavailable');

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '20px' }}>
      <div className="card">
        <div className="section-header">
          <div>
            <div className="section-title">Active Event-Loop Tasks</div>
            <div className="chart-subtitle">
              Monitored FastAPI/uvicorn asyncio event loop · Active:{' '}
              <span className="mono">{summary?.total_tasks ?? 0}</span> (App:{' '}
              <span className="mono">{summary?.application_active_tasks ?? 0}</span>, Framework:{' '}
              <span className="mono">{summary?.framework_active_tasks ?? 0}</span>) · Completed:{' '}
              <span className="mono">
                {trackingEnabled ? formatCount(summary?.completed_tasks) : 'Unavailable'}
              </span>{' '}
              · Cancelled:{' '}
              <span className="mono">
                {trackingEnabled ? formatCount(summary?.cancelled_tasks) : 'Unavailable'}
              </span>
            </div>
          </div>
          <div style={{ display: 'flex', gap: '8px', flexWrap: 'wrap' }}>
            {['all', 'application', 'framework'].map((cat) => (
              <button
                key={cat}
                className={`btn ${categoryFilter === cat ? 'btn-primary' : ''}`}
                onClick={() => setCategoryFilter(cat)}
                style={{ textTransform: 'capitalize' }}
              >
                {cat}
              </button>
            ))}
            <input
              type="text"
              className="search-input"
              placeholder="Filter task or coroutine..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
          </div>
        </div>

        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th style={{ width: '36px' }}></th>
                <th>Task Name</th>
                <th>Category</th>
                <th>Coroutine</th>
                <th>Status</th>
                <th>Elapsed</th>
                <th>Stack Depth</th>
              </tr>
            </thead>
            <tbody>
              {filtered.length === 0 ? (
                <tr>
                  <td colSpan={7} style={{ textAlign: 'center', color: 'var(--text-muted)', padding: '28px' }}>
                    No active tasks match your filter.
                  </td>
                </tr>
              ) : (
                filtered.map((task) => {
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
                        <td style={{ fontWeight: 600 }}>{task.task_name}</td>
                        <td>
                          <span
                            className={`badge ${
                              task.category === 'application' ? 'badge-emerald' : 'badge-slate'
                            }`}
                          >
                            {task.category ?? 'unknown'}
                          </span>
                        </td>
                        <td className="mono" style={{ color: 'var(--text-secondary)' }}>
                          {task.coroutine}
                        </td>
                        <td>
                          <span className={`badge ${getStatusBadge(task.status)}`}>
                            {task.status}
                          </span>
                        </td>
                        <td className="mono">
                          {task.elapsed_ms != null ? `${task.elapsed_ms} ms` : 'Unavailable'}
                        </td>
                        <td className="mono">{task.stack_depth}</td>
                      </tr>
                      {isOpen && (
                        <tr className="stack-row">
                          <td colSpan={7}>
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

      <div className="card">
        <div className="section-header">
          <div>
            <div className="section-title">Task Lifecycle History (Completed & Cancelled)</div>
            <div className="chart-subtitle">
              {trackingEnabled
                ? `Tracked via asyncio task factory · Application (Done: ${lifecycle?.application?.completed ?? 0}, Cancelled: ${lifecycle?.application?.cancelled ?? 0}) · Framework (Done: ${lifecycle?.framework?.completed ?? 0}, Cancelled: ${lifecycle?.framework?.cancelled ?? 0})`
                : 'Lifecycle tracking is unavailable on this event loop.'}
            </div>
          </div>
        </div>

        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Task Name</th>
                <th>Category</th>
                <th>Coroutine</th>
                <th>Outcome</th>
                <th>Duration</th>
              </tr>
            </thead>
            <tbody>
              {recentFinished.length === 0 ? (
                <tr>
                  <td colSpan={5} style={{ textAlign: 'center', color: 'var(--text-muted)', padding: '24px' }}>
                    {trackingEnabled
                      ? 'No completed or cancelled tasks recorded yet.'
                      : 'Lifecycle tracking unavailable.'}
                  </td>
                </tr>
              ) : (
                recentFinished.slice(0, 15).map((item, idx) => (
                  <tr key={`${item.task_id}-${item.finished_at}-${idx}`}>
                    <td style={{ fontWeight: 600 }}>{item.task_name}</td>
                    <td>
                      <span
                        className={`badge ${
                          item.category === 'application' ? 'badge-emerald' : 'badge-slate'
                        }`}
                      >
                        {item.category}
                      </span>
                    </td>
                    <td className="mono" style={{ color: 'var(--text-secondary)' }}>
                      {item.coroutine}
                    </td>
                    <td>
                      <span className={`badge ${getStatusBadge(item.status)}`}>
                        {item.status}
                      </span>
                    </td>
                    <td className="mono">{item.duration_ms} ms</td>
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
