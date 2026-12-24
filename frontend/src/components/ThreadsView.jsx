import { Fragment, useMemo, useState } from 'react';
import { ChevronDown, ChevronRight } from 'lucide-react';
import StackTracePanel from './StackTracePanel';

export default function ThreadsView({ threadsData, runtime }) {
  const [search, setSearch] = useState('');
  const [expandedIds, setExpandedIds] = useState({});

  const threads = threadsData?.threads ?? [];
  const summary = threadsData?.summary;

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    if (!q) return threads;
    return threads.filter((t) =>
      String(t.thread_name ?? '').toLowerCase().includes(q)
    );
  }, [threads, search]);

  const toggleExpand = (id) => {
    setExpandedIds((prev) => ({ ...prev, [id]: !prev[id] }));
  };

  return (
    <div className="card">
      <div className="section-header">
        <div>
          <div className="section-title">Thread Monitoring</div>
          <div className="chart-subtitle">
            Python Active Threads: <span className="mono">{runtime?.python?.active_threads ?? summary?.alive_threads ?? 0}</span>{' '}
            · OS Process Threads: <span className="mono">{runtime?.process?.thread_count ?? '—'}</span>{' '}
            · Daemon Threads: <span className="mono">{summary?.daemon_threads ?? runtime?.python?.daemon_threads ?? 0}</span>{' '}
            · Total Stack Frames: <span className="mono">{summary?.total_stack_frames ?? 0}</span>
          </div>
        </div>
        <input
          type="text"
          className="search-input"
          placeholder="Filter by thread name..."
          value={search}
          onChange={(e) => setSearch(e.target.value)}
        />
      </div>

      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th style={{ width: '36px' }}></th>
              <th>Thread Name</th>
              <th>Thread ID</th>
              <th>Status</th>
              <th>Stack Depth</th>
              <th>Current Function</th>
            </tr>
          </thead>
          <tbody>
            {filtered.length === 0 ? (
              <tr>
                <td colSpan={6} style={{ textAlign: 'center', color: 'var(--text-muted)', padding: '28px' }}>
                  No threads match your filter.
                </td>
              </tr>
            ) : (
              filtered.map((thread) => {
                const isOpen = !!expandedIds[thread.thread_id];
                return (
                  <Fragment key={thread.thread_id}>
                    <tr
                      className="data-row"
                      onClick={() => toggleExpand(thread.thread_id)}
                    >
                      <td>
                        {isOpen ? (
                          <ChevronDown size={16} color="var(--accent-cyan)" />
                        ) : (
                          <ChevronRight size={16} color="var(--text-muted)" />
                        )}
                      </td>
                      <td>
                        <div style={{ fontWeight: 600 }}>{thread.thread_name}</div>
                        {thread.is_daemon && (
                          <span className="badge badge-slate" style={{ marginTop: '4px' }}>
                            Daemon
                          </span>
                        )}
                      </td>
                      <td className="mono" style={{ color: 'var(--text-secondary)' }}>
                        {thread.thread_id}
                      </td>
                      <td>
                        <span
                          className={`badge ${
                            thread.is_alive ? 'badge-emerald' : 'badge-rose'
                          }`}
                        >
                          {thread.is_alive ? 'Alive' : 'Stopped'}
                        </span>
                      </td>
                      <td className="mono">{thread.stack_depth}</td>
                      <td className="mono" style={{ color: 'var(--accent-cyan)' }}>
                        {thread.current_function ? `${thread.current_function}()` : '—'}
                      </td>
                    </tr>
                    {isOpen && (
                      <tr className="stack-row">
                        <td colSpan={6}>
                          <StackTracePanel
                            title={`Stack Trace — ${thread.thread_name} (ID: ${thread.thread_id})`}
                            frames={thread.stack}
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
  );
}
