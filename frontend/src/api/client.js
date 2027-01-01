const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000';

async function fetchJson(path, { signal } = {}) {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    headers: { Accept: 'application/json' },
    signal,
  });

  if (!response.ok) {
    let detail = `HTTP ${response.status}`;
    try {
      const body = await response.json();
      if (body?.detail) {
        detail = typeof body.detail === 'string' ? body.detail : JSON.stringify(body.detail);
      }
    } catch {
      // Ignore JSON parse errors on non-JSON error responses
    }
    throw new Error(`${path} failed: ${detail}`);
  }

  return response.json();
}

export function getHealth(options) {
  return fetchJson('/health', options);
}

export function getSystemInfo(options) {
  return fetchJson('/system', options);
}

export function getMetrics(options) {
  return fetchJson('/metrics', options);
}

export function getThreads({ includeStack = true, name = '', signal } = {}) {
  const params = new URLSearchParams({ include_stack: String(includeStack) });
  if (name.trim()) {
    params.set('name', name.trim());
  }
  return fetchJson(`/threads?${params.toString()}`, { signal });
}

export function getAsyncTasks({ includeStack = true, signal } = {}) {
  const params = new URLSearchParams({ include_stack: String(includeStack) });
  return fetchJson(`/async-tasks?${params.toString()}`, { signal });
}

export function getSnapshot({ includeStack = true, name = '', signal } = {}) {
  const params = new URLSearchParams({ include_stack: String(includeStack) });
  if (name.trim()) {
    params.set('name', name.trim());
  }
  return fetchJson(`/snapshot?${params.toString()}`, { signal });
}

export function getRegressions(options) {
  return fetchJson('/regressions', options);
}

export function getRegressionBaseline(options) {
  return fetchJson('/regressions/baseline', options);
}

export function getProfilerHealth(options) {
  return fetchJson('/profiler/health', options);
}

export function getProfilerHealthHistory({ limit = 30, signal } = {}) {
  const params = new URLSearchParams();
  if (limit != null) {
    params.set('limit', String(limit));
  }
  const qs = params.toString();
  return fetchJson(`/profiler/health/history${qs ? `?${qs}` : ''}`, { signal });
}

export function getHungTasks({ thresholdSeconds = 30, signal } = {}) {
  const params = new URLSearchParams({ threshold_seconds: String(thresholdSeconds) });
  return fetchJson(`/hung-tasks?${params.toString()}`, { signal });
}

export function getBlockingStatus(options) {
  return fetchJson('/blocking/status', options);
}

export function getBlockingHistory({ limit = 30, signal } = {}) {
  const params = new URLSearchParams();
  if (limit != null) {
    params.set('limit', String(limit));
  }
  const qs = params.toString();
  return fetchJson(`/blocking/history${qs ? `?${qs}` : ''}`, { signal });
}

export function getHotspots({ threadThreshold, processThreshold, signal } = {}) {
  const params = new URLSearchParams();
  if (threadThreshold != null) {
    params.set('thread_threshold', String(threadThreshold));
  }
  if (processThreshold != null) {
    params.set('process_threshold', String(processThreshold));
  }
  const qs = params.toString();
  return fetchJson(`/hotspots${qs ? `?${qs}` : ''}`, { signal });
}

export function getHotspotsHistory({ limit = 20, signal } = {}) {
  const params = new URLSearchParams();
  if (limit != null) {
    params.set('limit', String(limit));
  }
  const qs = params.toString();
  return fetchJson(`/hotspots/history${qs ? `?${qs}` : ''}`, { signal });
}

export function getQueryPerformance({ thresholdMs, limit = 50, signal } = {}) {
  const params = new URLSearchParams();
  if (thresholdMs != null) {
    params.set('threshold_ms', String(thresholdMs));
  }
  if (limit != null) {
    params.set('limit', String(limit));
  }
  const qs = params.toString();
  return fetchJson(`/query-performance${qs ? `?${qs}` : ''}`, { signal });
}

export async function captureRegressionBaseline({ signal } = {}) {
  const response = await fetch(`${API_BASE_URL}/regressions/baseline`, {
    method: 'POST',
    headers: { Accept: 'application/json' },
    signal,
  });

  if (!response.ok) {
    let detail = `HTTP ${response.status}`;
    try {
      const body = await response.json();
      if (body?.detail) {
        detail = typeof body.detail === 'string' ? body.detail : JSON.stringify(body.detail);
      }
    } catch {
      // Ignore JSON parse errors
    }
    throw new Error(`/regressions/baseline failed: ${detail}`);
  }

  return response.json();
}

export { API_BASE_URL };
