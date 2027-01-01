import { useCallback, useEffect, useRef, useState } from 'react';
import {
  Activity,
  AlertTriangle,
  Cpu,
  Database,
  Flame,
  Gauge,
  HeartPulse,
  Hourglass,
  LayoutDashboard,
  Layers,
  Pause,
  Play,
  RefreshCw,
  Server,
  TrendingUp,
} from 'lucide-react';
import {
  API_BASE_URL,
  captureRegressionBaseline,
  getAsyncTasks,
  getBlockingHistory,
  getBlockingStatus,
  getHealth,
  getHotspots,
  getHotspotsHistory,
  getHungTasks,
  getMetrics,
  getProfilerHealth,
  getProfilerHealthHistory,
  getQueryPerformance,
  getRegressions,
  getSnapshot,
  getSystemInfo,
  getThreads,
} from './api/client';
import OverviewView from './components/OverviewView';
import ThreadsView from './components/ThreadsView';
import AsyncTasksView from './components/AsyncTasksView';
import SystemInfoView from './components/SystemInfoView';
import RegressionsView from './components/RegressionsView';
import ProfilerHealthView from './components/ProfilerHealthView';
import HungTasksView from './components/HungTasksView';
import BlockingView from './components/BlockingView';
import HotspotsView from './components/HotspotsView';
import QueryPerformanceView from './components/QueryPerformanceView';

const MAX_HISTORY_POINTS = 60;

const REFRESH_OPTIONS = [
  { label: '500 ms', value: 500 },
  { label: '1 second', value: 1000 },
  { label: '2 seconds', value: 2000 },
  { label: '3 seconds', value: 3000 },
];

const NAV_ITEMS = [
  { id: 'overview', label: 'Overview', icon: LayoutDashboard },
  { id: 'threads', label: 'Threads', icon: Layers },
  { id: 'async', label: 'Async Tasks', icon: Activity },
  { id: 'hung-tasks', label: 'Hung Tasks', icon: Hourglass },
  { id: 'blocking', label: 'Blocking', icon: Gauge },
  { id: 'hotspots', label: 'CPU Hotspots', icon: Flame },
  { id: 'queries', label: 'Query Perf', icon: Database },
  { id: 'regressions', label: 'Regressions', icon: TrendingUp },
  { id: 'profiler-health', label: 'Profiler Health', icon: HeartPulse },
  { id: 'system', label: 'System Info', icon: Server },
];

function formatBackendTime(isoString) {
  if (!isoString) return '—';
  const parsed = new Date(isoString);
  if (Number.isNaN(parsed.getTime())) return '—';
  return parsed.toLocaleTimeString([], {
    hour12: false,
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
  });
}

export default function App() {
  const [activeTab, setActiveTab] = useState('overview');
  const [runtime, setRuntime] = useState(null);
  const [threadsData, setThreadsData] = useState(null);
  const [asyncData, setAsyncData] = useState(null);
  const [health, setHealth] = useState(null);
  const [systemInfo, setSystemInfo] = useState(null);
  const [regressionData, setRegressionData] = useState(null);
  const [capturingBaseline, setCapturingBaseline] = useState(false);
  const [profilerHealth, setProfilerHealth] = useState(null);
  const [profilerHealthHistory, setProfilerHealthHistory] = useState(null);
  const [hungTasksData, setHungTasksData] = useState(null);
  const [hungThresholdSeconds, setHungThresholdSeconds] = useState(30);
  const [blockingStatus, setBlockingStatus] = useState(null);
  const [blockingHistory, setBlockingHistory] = useState(null);
  const [hotspotData, setHotspotData] = useState(null);
  const [hotspotHistory, setHotspotHistory] = useState(null);
  const [queryData, setQueryData] = useState(null);
  const [history, setHistory] = useState([]);

  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [autoRefresh, setAutoRefresh] = useState(true);
  const [refreshIntervalMs, setRefreshIntervalMs] = useState(1000);
  const [error, setError] = useState(null);
  const [lastUpdated, setLastUpdated] = useState(null);

  const inFlightRef = useRef(false);

  const appendHistorySample = useCallback((metricsPayload) => {
    const rawTimestamp = metricsPayload?.timestamp;
    if (!rawTimestamp) return;

    const label = formatBackendTime(rawTimestamp);
    setLastUpdated(label);

    setHistory((prev) => {
      if (prev.length > 0 && prev[prev.length - 1].timestamp === rawTimestamp) {
        return prev;
      }
      const nextPoint = {
        timestamp: rawTimestamp,
        label,
        systemCpu: metricsPayload?.system?.cpu_percent ?? 0,
        processCpu: metricsPayload?.process?.cpu_percent ?? 0,
        systemMem: metricsPayload?.system?.memory_percent ?? 0,
        processMemMb: metricsPayload?.process?.memory_mb ?? 0,
      };
      const updated = [...prev, nextPoint];
      return updated.slice(-MAX_HISTORY_POINTS);
    });
  }, []);

  // Full snapshot fetch used on initial load and manual refresh
  const fetchFullSnapshot = useCallback(
    async ({ isManual = false } = {}) => {
      if (inFlightRef.current) return;
      inFlightRef.current = true;
      if (isManual) setRefreshing(true);

      try {
        const [snapData, healthData, sysData, regData, pHealth, pHistory, hungRes, bStatus, bHistory, hData, hHistory, qData] = await Promise.all([
          getSnapshot({ includeStack: true }),
          getHealth(),
          getSystemInfo(),
          getRegressions(),
          getProfilerHealth(),
          getProfilerHealthHistory({ limit: 30 }),
          getHungTasks({ thresholdSeconds: hungThresholdSeconds }),
          getBlockingStatus(),
          getBlockingHistory({ limit: 30 }),
          getHotspots(),
          getHotspotsHistory({ limit: 20 }),
          getQueryPerformance({ limit: 50 }),
        ]);

        setRuntime(snapData.runtime);
        setThreadsData(snapData.threads);
        setAsyncData(snapData.async_tasks);
        setHealth(healthData);
        setSystemInfo(sysData);
        setRegressionData(regData);
        setProfilerHealth(pHealth);
        setProfilerHealthHistory(pHistory);
        setHungTasksData(hungRes);
        setBlockingStatus(bStatus);
        setBlockingHistory(bHistory);
        setHotspotData(hData);
        setHotspotHistory(hHistory);
        setQueryData(qData);
        setError(null);
        appendHistorySample(snapData.runtime);
      } catch (err) {
        setError(
          err instanceof Error
            ? err.message
            : 'Failed to connect to TachyonPulse backend.'
        );
      } finally {
        inFlightRef.current = false;
        setLoading(false);
        setRefreshing(false);
      }
    },
    [appendHistorySample]
  );

  // Lightweight periodic tick: avoids expensive stack collection on Overview
  const fetchPeriodicTick = useCallback(async () => {
    if (inFlightRef.current) return;
    inFlightRef.current = true;

    try {
      if (activeTab === 'threads') {
        const [metricsRes, threadsRes] = await Promise.all([
          getMetrics(),
          getThreads({ includeStack: true }),
        ]);
        setRuntime(metricsRes);
        setThreadsData(threadsRes);
        appendHistorySample(metricsRes);
      } else if (activeTab === 'async') {
        const [metricsRes, asyncRes] = await Promise.all([
          getMetrics(),
          getAsyncTasks({ includeStack: true }),
        ]);
        setRuntime(metricsRes);
        setAsyncData(asyncRes);
        appendHistorySample(metricsRes);
      } else if (activeTab === 'hung-tasks') {
        const [metricsRes, hungRes] = await Promise.all([
          getMetrics(),
          getHungTasks({ thresholdSeconds: hungThresholdSeconds }),
        ]);
        setRuntime(metricsRes);
        setHungTasksData(hungRes);
        appendHistorySample(metricsRes);
      } else if (activeTab === 'blocking') {
        const [metricsRes, bStatus, bHistory] = await Promise.all([
          getMetrics(),
          getBlockingStatus(),
          getBlockingHistory({ limit: 30 }),
        ]);
        setRuntime(metricsRes);
        setBlockingStatus(bStatus);
        setBlockingHistory(bHistory);
        appendHistorySample(metricsRes);
      } else if (activeTab === 'hotspots') {
        const [metricsRes, hData, hHistory] = await Promise.all([
          getMetrics(),
          getHotspots(),
          getHotspotsHistory({ limit: 20 }),
        ]);
        setRuntime(metricsRes);
        setHotspotData(hData);
        setHotspotHistory(hHistory);
        appendHistorySample(metricsRes);
      } else if (activeTab === 'queries') {
        const [metricsRes, qData] = await Promise.all([
          getMetrics(),
          getQueryPerformance({ limit: 50 }),
        ]);
        setRuntime(metricsRes);
        setQueryData(qData);
        appendHistorySample(metricsRes);
      } else if (activeTab === 'regressions') {
        const [metricsRes, regRes] = await Promise.all([
          getMetrics(),
          getRegressions(),
        ]);
        setRuntime(metricsRes);
        setRegressionData(regRes);
        appendHistorySample(metricsRes);
      } else if (activeTab === 'profiler-health') {
        const [metricsRes, pHealth, pHistory] = await Promise.all([
          getMetrics(),
          getProfilerHealth(),
          getProfilerHealthHistory({ limit: 30 }),
        ]);
        setRuntime(metricsRes);
        setProfilerHealth(pHealth);
        setProfilerHealthHistory(pHistory);
        appendHistorySample(metricsRes);
      } else if (activeTab === 'system') {
        const [metricsRes, healthRes, sysRes] = await Promise.all([
          getMetrics(),
          getHealth(),
          getSystemInfo(),
        ]);
        setRuntime(metricsRes);
        setHealth(healthRes);
        setSystemInfo(sysRes);
        appendHistorySample(metricsRes);
      } else {
        // Overview: lightweight /metrics only (no stack trace extraction)
        const metricsRes = await getMetrics();
        setRuntime(metricsRes);
        appendHistorySample(metricsRes);
      }
      setError(null);
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : 'Failed to connect to TachyonPulse backend.'
      );
    } finally {
      inFlightRef.current = false;
    }
  }, [activeTab, appendHistorySample]);

  useEffect(() => {
    fetchFullSnapshot();
  }, [fetchFullSnapshot]);

  useEffect(() => {
    if (!autoRefresh) return undefined;
    const timer = setInterval(() => {
      fetchPeriodicTick();
    }, refreshIntervalMs);
    return () => clearInterval(timer);
  }, [autoRefresh, refreshIntervalMs, fetchPeriodicTick]);

  const handleCaptureBaseline = useCallback(async () => {
    setCapturingBaseline(true);
    try {
      await captureRegressionBaseline();
      const regRes = await getRegressions();
      setRegressionData(regRes);
      setError(null);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : 'Failed to capture baseline.'
      );
    } finally {
      setCapturingBaseline(false);
    }
  }, []);

  const handleHungThresholdChange = useCallback(async (nextThreshold) => {
    setHungThresholdSeconds(nextThreshold);
    try {
      const hungRes = await getHungTasks({ thresholdSeconds: nextThreshold });
      setHungTasksData(hungRes);
      setError(null);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : 'Failed to update hung task threshold.'
      );
    }
  }, []);

  const currentNav = NAV_ITEMS.find((item) => item.id === activeTab);

  const getCount = (id) => {
    if (id === 'threads') return runtime?.python?.active_threads ?? threadsData?.total_threads;
    if (id === 'async') return asyncData?.total_tasks;
    if (id === 'hung-tasks') return hungTasksData?.potentially_stalled_count || null;
    if (id === 'blocking') return blockingStatus?.incident_count || null;
    if (id === 'hotspots') return hotspotData?.hotspot_count || null;
    if (id === 'queries') return queryData?.summary?.slow_queries || null;
    if (id === 'regressions') return regressionData?.potential_regressions?.length || null;
    return null;
  };

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-icon">
            <Cpu size={18} />
          </div>
          <div>
            <div className="brand-title">TachyonPulse</div>
            <div className="brand-sub">Async & Thread Profiler</div>
          </div>
        </div>

        <nav className="nav-list">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const count = getCount(item.id);
            return (
              <button
                key={item.id}
                className={`nav-item ${activeTab === item.id ? 'active' : ''}`}
                onClick={() => setActiveTab(item.id)}
              >
                <span className="nav-item-left">
                  <Icon size={16} />
                  <span>{item.label}</span>
                </span>
                {count != null && <span className="nav-count">{count}</span>}
              </button>
            );
          })}
        </nav>

        <div className="sidebar-footer">
          <div>API: <span className="mono">{API_BASE_URL}</span></div>
          <div>Last update: <span className="mono">{lastUpdated ?? '—'}</span></div>
          <div>
            Metric collection:{' '}
            <span className="mono">
              {runtime?.metric_collection_time_ms != null
                ? `${runtime.metric_collection_time_ms} ms`
                : '—'}
            </span>
          </div>
        </div>
      </aside>

      <div className="main-area">
        <header className="topbar">
          <div className="topbar-left">
            <h1 className="page-title">{currentNav?.label}</h1>
            <span className="status-pill">
              <span
                className={`status-dot ${
                  error ? 'error' : health?.status === 'healthy' ? 'healthy' : ''
                }`}
              />
              <span>
                {error
                  ? 'Disconnected'
                  : health?.status === 'healthy'
                    ? 'Healthy'
                    : 'Connecting'}
              </span>
            </span>
            {lastUpdated && (
              <span className="status-pill mono" title="Last successful backend sample">
                Updated {lastUpdated}
              </span>
            )}
          </div>

          <div className="topbar-controls">
            <select
              aria-label="Refresh interval"
              className="select-control"
              value={refreshIntervalMs}
              onChange={(e) => setRefreshIntervalMs(Number(e.target.value))}
            >
              {REFRESH_OPTIONS.map((opt) => (
                <option key={opt.value} value={opt.value}>
                  Every {opt.label}
                </option>
              ))}
            </select>

            <button
              className={`btn ${autoRefresh ? 'btn-active' : ''}`}
              onClick={() => setAutoRefresh((prev) => !prev)}
              title="Toggle automatic refresh"
            >
              {autoRefresh ? <Pause size={14} /> : <Play size={14} />}
              <span>{autoRefresh ? 'Auto: On' : 'Auto: Paused'}</span>
            </button>

            <button
              className="btn btn-primary"
              onClick={() => fetchFullSnapshot({ isManual: true })}
              disabled={refreshing}
            >
              <RefreshCw size={14} className={refreshing ? 'spin' : ''} />
              <span>Refresh</span>
            </button>
          </div>
        </header>

        <main className="content">
          {error && (
            <div className="alert-error" role="alert">
              <div className="alert-error-left">
                <AlertTriangle size={18} color="var(--accent-rose)" />
                <span>
                  <strong>API Error:</strong> {error}
                </span>
              </div>
              <button
                className="btn"
                onClick={() => fetchFullSnapshot({ isManual: true })}
              >
                Retry
              </button>
            </div>
          )}

          {loading && !runtime ? (
            <div className="card loading-state">
              <RefreshCw size={24} className="spin" color="var(--accent-cyan)" />
              <div>Connecting to TachyonPulse backend...</div>
            </div>
          ) : (
            <>
              {activeTab === 'overview' && (
                <OverviewView
                  runtime={runtime}
                  threadsData={threadsData}
                  asyncData={asyncData}
                  history={history}
                />
              )}
              {activeTab === 'threads' && (
                <ThreadsView threadsData={threadsData} runtime={runtime} />
              )}
              {activeTab === 'async' && (
                <AsyncTasksView asyncData={asyncData} />
              )}
              {activeTab === 'hung-tasks' && (
                <HungTasksView
                  hungData={hungTasksData}
                  thresholdSeconds={hungThresholdSeconds}
                  onThresholdChange={handleHungThresholdChange}
                />
              )}
              {activeTab === 'blocking' && (
                <BlockingView
                  blockingStatus={blockingStatus}
                  blockingHistory={blockingHistory}
                />
              )}
              {activeTab === 'hotspots' && (
                <HotspotsView
                  hotspotData={hotspotData}
                  hotspotHistory={hotspotHistory}
                />
              )}
              {activeTab === 'queries' && (
                <QueryPerformanceView queryData={queryData} />
              )}
              {activeTab === 'regressions' && (
                <RegressionsView
                  regressionData={regressionData}
                  onCaptureBaseline={handleCaptureBaseline}
                  capturingBaseline={capturingBaseline}
                />
              )}
              {activeTab === 'profiler-health' && (
                <ProfilerHealthView
                  healthData={profilerHealth}
                  historyData={profilerHealthHistory}
                />
              )}
              {activeTab === 'system' && (
                <SystemInfoView
                  systemInfo={systemInfo}
                  health={health}
                  runtime={runtime}
                />
              )}
            </>
          )}
        </main>
      </div>

      <nav className="mobile-nav">
        {NAV_ITEMS.map((item) => {
          const Icon = item.icon;
          return (
            <button
              key={item.id}
              className={`mobile-nav-btn ${activeTab === item.id ? 'active' : ''}`}
              onClick={() => setActiveTab(item.id)}
            >
              <Icon size={17} />
              <span>{item.label}</span>
            </button>
          );
        })}
      </nav>
    </div>
  );
}
