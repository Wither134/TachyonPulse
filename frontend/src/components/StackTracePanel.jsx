/**
 * Readable stack frame inspector for expanded thread or async task rows.
 */
export default function StackTracePanel({ frames, title }) {
  if (!frames || frames.length === 0) {
    return (
      <div className="stack-panel">
        <div className="stack-panel-header">
          <span>{title}</span>
          <span>0 frames</span>
        </div>
        <div style={{ padding: '12px', color: 'var(--text-muted)', fontSize: '12.5px' }}>
          No stack frames available for this item.
        </div>
      </div>
    );
  }

  return (
    <div className="stack-panel">
      <div className="stack-panel-header">
        <span>{title}</span>
        <span className="mono">{frames.length} frames (oldest → current)</span>
      </div>
      <div className="stack-frames">
        {frames.map((frame, index) => (
          <div key={`${frame.file}-${frame.line}-${index}`} className="stack-frame">
            <div className="stack-frame-top">
              <span className="frame-idx">#{index}</span>
              <span className="frame-fn">{frame.function}()</span>
              <span className="frame-loc">
                {frame.file}:{frame.line}
              </span>
            </div>
            {frame.code && <div className="frame-code">{frame.code}</div>}
          </div>
        ))}
      </div>
    </div>
  );
}

