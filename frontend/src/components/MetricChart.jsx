import { useState } from 'react';

/**
 * Responsive SVG time-series chart for live telemetry metrics.
 */
export default function MetricChart({
  title,
  subtitle,
  data,
  series,
  unit = '%',
  maxY = 100,
}) {
  const [hoverIdx, setHoverIdx] = useState(null);

  const width = 560;
  const height = 200;
  const pad = { top: 14, right: 14, bottom: 26, left: 40 };
  const plotW = width - pad.left - pad.right;
  const plotH = height - pad.top - pad.bottom;

  const maxSeriesValue = Math.max(
    10,
    ...data.flatMap((point) => series.map((s) => Number(point[s.key] ?? 0)))
  );
  const computedMaxY =
    maxY !== null ? Math.max(maxY, Math.ceil(maxSeriesValue)) : maxSeriesValue * 1.15;

  const getX = (idx) => {
    if (data.length <= 1) return pad.left + plotW;
    return pad.left + (idx / (data.length - 1)) * plotW;
  };

  const getY = (val) => {
    const clamped = Math.max(0, Math.min(computedMaxY, Number(val ?? 0)));
    return pad.top + plotH - (clamped / computedMaxY) * plotH;
  };

  const yTicks = [0, 0.25, 0.5, 0.75, 1].map((ratio) => ({
    value: Math.round(computedMaxY * ratio),
    y: pad.top + plotH - ratio * plotH,
  }));

  const activePoint =
    hoverIdx !== null && data[hoverIdx] ? data[hoverIdx] : data[data.length - 1];

  return (
    <div className="card chart-card">
      <div className="chart-header">
        <div>
          <div className="chart-title">{title}</div>
          <div className="chart-subtitle">{subtitle}</div>
        </div>
        <div className="chart-legend">
          {series.map((s) => (
            <span key={s.key} className="legend-item">
              <span className="legend-dot" style={{ backgroundColor: s.color }} />
              <span>{s.label}</span>
            </span>
          ))}
        </div>
      </div>

      <div
        className="chart-svg-wrap"
        onMouseLeave={() => setHoverIdx(null)}
      >
        {data.length === 0 ? (
          <div className="loading-state" style={{ padding: '60px 0' }}>
            Waiting for samples...
          </div>
        ) : (
          <>
            <svg
              viewBox={`0 0 ${width} ${height}`}
              preserveAspectRatio="none"
              style={{ width: '100%', height: '100%', overflow: 'visible' }}
            >
              <defs>
                {series.map((s) => (
                  <linearGradient
                    key={s.key}
                    id={`grad-${s.key}`}
                    x1="0"
                    y1="0"
                    x2="0"
                    y2="1"
                  >
                    <stop offset="0%" stopColor={s.color} stopOpacity="0.28" />
                    <stop offset="100%" stopColor={s.color} stopOpacity="0.0" />
                  </linearGradient>
                ))}
              </defs>

              {yTicks.map((t) => (
                <g key={t.value}>
                  <line
                    x1={pad.left}
                    x2={width - pad.right}
                    y1={t.y}
                    y2={t.y}
                    stroke="rgba(148,163,184,0.12)"
                    strokeDasharray="3 3"
                  />
                  <text
                    x={pad.left - 8}
                    y={t.y + 4}
                    textAnchor="end"
                    fill="#64748b"
                    fontSize="10"
                    fontFamily="var(--font-mono)"
                  >
                    {t.value}
                    {unit}
                  </text>
                </g>
              ))}

              {series.map((s) => {
                const points = data.map((d, i) => `${getX(i)},${getY(d[s.key])}`);
                const linePath = `M ${points.join(' L ')}`;
                const areaPath = `${linePath} L ${getX(data.length - 1)},${pad.top + plotH} L ${getX(0)},${pad.top + plotH} Z`;

                return (
                  <g key={s.key}>
                    {data.length > 1 && (
                      <path d={areaPath} fill={`url(#grad-${s.key})`} />
                    )}
                    <path
                      d={linePath}
                      fill="none"
                      stroke={s.color}
                      strokeWidth="2.2"
                      strokeLinejoin="round"
                      strokeLinecap="round"
                    />
                    {data.map((d, i) => (
                      <circle
                        key={i}
                        cx={getX(i)}
                        cy={getY(d[s.key])}
                        r={hoverIdx === i ? 4.5 : 2}
                        fill={s.color}
                        opacity={hoverIdx === i || data.length === 1 ? 1 : 0.45}
                      />
                    ))}
                  </g>
                );
              })}

              {data.map((_, i) => {
                const sliceW = plotW / Math.max(1, data.length);
                return (
                  <rect
                    key={i}
                    x={getX(i) - sliceW / 2}
                    y={pad.top}
                    width={sliceW}
                    height={plotH}
                    fill="transparent"
                    onMouseEnter={() => setHoverIdx(i)}
                  />
                );
              })}

              {data.length > 0 && (
                <>
                  <text
                    x={pad.left}
                    y={height - 6}
                    fill="#64748b"
                    fontSize="10"
                    fontFamily="var(--font-mono)"
                  >
                    {data[0].label}
                  </text>
                  <text
                    x={width - pad.right}
                    y={height - 6}
                    textAnchor="end"
                    fill="#64748b"
                    fontSize="10"
                    fontFamily="var(--font-mono)"
                  >
                    {data[data.length - 1].label}
                  </text>
                </>
              )}
            </svg>

            {activePoint && (
              <div className="chart-tooltip mono">
                <span style={{ color: '#94a3b8' }}>{activePoint.label}</span>
                {series.map((s) => (
                  <span key={s.key} style={{ color: s.color }}>
                    {s.label}: {Number(activePoint[s.key] ?? 0).toFixed(1)}
                    {unit}
                  </span>
                ))}
              </div>
            )}
          </>
        )}
      </div>
    </div>
  );
}

