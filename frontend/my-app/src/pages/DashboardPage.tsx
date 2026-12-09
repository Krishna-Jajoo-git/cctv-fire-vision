import { useEffect, useMemo, useState } from 'react'
import '../App.css'
import { useAuth } from '../auth/useAuth';
import { useNavigate } from 'react-router-dom';

type AlertState = 'NO_EVENT' | 'SMOKE' | 'FIRE' | 'UNCERTAIN'
type FeedStatus = 'LIVE' | 'REVIEW' | 'OFFLINE'

interface Camera {
  id: string
  name: string
  location: string
  status: FeedStatus
  state: AlertState
  confidence: number
  windowHits: number
  windowSize: number
  lastEvent: string
  fps: number
  latencyMs: number
}

interface AlertEvent {
  id: string
  time: string
  camera: string
  location: string
  state: Exclude<AlertState, 'NO_EVENT'>
  confidence: number
  message: string
  acknowledged: boolean
}

interface Metric {
  label: string
  value: string
  detail: string
  tone?: 'good' | 'warn' | 'neutral'
}

const CAMERAS: Camera[] = [
  { id: 'CAM-01', name: 'North Gate', location: 'Perimeter / Gate A', status: 'LIVE', state: 'SMOKE', confidence: 0.86, windowHits: 4, windowSize: 5, lastEvent: '14:32:18', fps: 2.0, latencyMs: 62 },
  { id: 'CAM-02', name: 'Warehouse Aisle 3', location: 'Building B / Interior', status: 'LIVE', state: 'NO_EVENT', confidence: 0.08, windowHits: 0, windowSize: 5, lastEvent: '—', fps: 2.0, latencyMs: 58 },
  { id: 'CAM-03', name: 'Loading Dock', location: 'Logistics Bay', status: 'LIVE', state: 'NO_EVENT', confidence: 0.11, windowHits: 0, windowSize: 5, lastEvent: '13:58:04', fps: 2.0, latencyMs: 71 },
  { id: 'CAM-04', name: 'Server Room', location: 'Building A / L2', status: 'REVIEW', state: 'UNCERTAIN', confidence: 0.47, windowHits: 2, windowSize: 5, lastEvent: '14:21:52', fps: 2.0, latencyMs: 64 },
  { id: 'CAM-05', name: 'Fuel Storage', location: 'Yard / Restricted', status: 'LIVE', state: 'FIRE', confidence: 0.93, windowHits: 5, windowSize: 5, lastEvent: '14:33:05', fps: 2.0, latencyMs: 67 },
  { id: 'CAM-06', name: 'Parking Structure', location: 'South Lot / P2', status: 'OFFLINE', state: 'NO_EVENT', confidence: 0, windowHits: 0, windowSize: 5, lastEvent: '12:10:33', fps: 0, latencyMs: 0 },
]

const INITIAL_ALERTS: AlertEvent[] = [
  { id: 'A-1042', time: '14:33:05', camera: 'CAM-05', location: 'Fuel Storage', state: 'FIRE', confidence: 0.93, message: 'Persistent fire signature confirmed (5/5 windows).', acknowledged: false },
  { id: 'A-1041', time: '14:32:18', camera: 'CAM-01', location: 'North Gate', state: 'SMOKE', confidence: 0.86, message: 'Upward plume motion verified. N-of-M gate triggered.', acknowledged: false },
  { id: 'A-1040', time: '14:21:52', camera: 'CAM-04', location: 'Server Room', state: 'UNCERTAIN', confidence: 0.47, message: 'Borderline candidate logged (Phase 1: no alert action).', acknowledged: true },
  { id: 'A-1039', time: '13:58:04', camera: 'CAM-03', location: 'Loading Dock', state: 'SMOKE', confidence: 0.79, message: 'Transient smoke candidate cleared after cooldown.', acknowledged: true },
  { id: 'A-1038', time: '13:41:10', camera: 'CAM-01', location: 'North Gate', state: 'SMOKE', confidence: 0.81, message: 'Smoke plume detected; persistence confirmed (3/5).', acknowledged: true },
]

const METRICS: Metric[] = [
  { label: 'mAP@50', value: '0.84', detail: 'Spatial baseline (YOLO11s)', tone: 'good' },
  { label: 'Recall (fixed)', value: '0.91', detail: 'Operating point for FAH sweep', tone: 'good' },
  { label: 'FAH', value: '0.42', detail: 'False alarms / hour (95% Poisson CI)', tone: 'good' },
  { label: 'TTD (mean)', value: '4.3 s', detail: 'Detection delay from emergence', tone: 'neutral' },
  { label: 'Inference', value: '64 ms', detail: 'Per 8-frame window (P50)', tone: 'good' },
  { label: 'Throughput', value: '15.6 FPS', detail: 'End-to-end pipeline', tone: 'neutral' },
]

function stateLabel(state: AlertState): string {
  switch (state) {
    case 'NO_EVENT': return 'No Event'
    case 'SMOKE': return 'Smoke'
    case 'FIRE': return 'Fire'
    case 'UNCERTAIN': return 'Uncertain'
  }
}

function stateTone(state: AlertState): string {
  switch (state) {
    case 'NO_EVENT': return 'tone-safe'
    case 'SMOKE': return 'tone-smoke'
    case 'FIRE': return 'tone-fire'
    case 'UNCERTAIN': return 'tone-uncertain'
  }
}

function formatPct(v: number): string {
  return `${Math.round(v * 100)}%`
}

function formatClock(d: Date): string {
  return d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' })
}

function DashboardPage() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();

  const [selectedId, setSelectedId] = useState<string>(CAMERAS[0].id);
  const [alerts, setAlerts] = useState<AlertEvent[]>(INITIAL_ALERTS);
  const [filter, setFilter] = useState<'all' | 'active' | 'ack'>('all');
  const [now, setNow] = useState<Date>(new Date());

  const handleLogout = async () => {
    try {
      await logout();
      navigate('/login', { replace: true });
    } catch (error) {
      console.error('Logout failed:', error);
    }
  };

  useEffect(() => {
    const t = window.setInterval(() => setNow(new Date()), 1000);
    return () => window.clearInterval(t);
  }, []);

  const selected = useMemo(
    () => CAMERAS.find((c) => c.id === selectedId) ?? CAMERAS[0],
    [selectedId],
  );

  const counts = useMemo(() => {
    const fire = CAMERAS.filter((c) => c.state === 'FIRE').length;
    const smoke = CAMERAS.filter((c) => c.state === 'SMOKE').length;
    const uncertain = CAMERAS.filter((c) => c.state === 'UNCERTAIN').length;
    const online = CAMERAS.filter((c) => c.status !== 'OFFLINE').length;

    return {
      fire,
      smoke,
      uncertain,
      online,
      total: CAMERAS.length,
    };
  }, []);

  const filteredAlerts = useMemo(() => {
    if (filter === 'active') {
      return alerts.filter((a) => !a.acknowledged);
    }

    if (filter === 'ack') {
      return alerts.filter((a) => a.acknowledged);
    }

    return alerts;
  }, [alerts, filter]);

  function acknowledge(id: string) {
    setAlerts((prev) =>
      prev.map((a) =>
        a.id === id ? { ...a, acknowledged: true } : a,
      ),
    );
  }

  function acknowledgeAll() {
    setAlerts((prev) =>
      prev.map((a) => ({ ...a, acknowledged: true })),
    );
  }

  return (
    <div className="app">
      <header className="topbar">
        <div className="brand">
          <div className="brand-mark" aria-hidden="true">
            <svg width="22" height="22" viewBox="0 0 24 24" fill="none">
              <path d="M12 3c2.5 3 6 5.5 6 9.5a6 6 0 1 1-12 0c0-2.2 1-4 2.5-5.7.5 1.6 1.5 2.7 2.8 3.7C11 8.5 11 5.8 12 3Z" fill="url(#flame)" />
              <path d="M12 13c1.2 1.4 2.5 2.4 2.5 4a2.5 2.5 0 1 1-5 0c0-1 .5-1.8 1.2-2.7.2.8.6 1.3 1.3 1.8-.1-1 0-2 .0-3.1Z" fill="#FFE3A3" />
              <defs>
                <linearGradient id="flame" x1="12" y1="3" x2="12" y2="20" gradientUnits="userSpaceOnUse">
                  <stop stopColor="#FFB454" />
                  <stop offset="1" stopColor="#FF5D5D" />
                </linearGradient>
              </defs>
            </svg>
          </div>
          <div className="brand-name">
            <span className="brand-title">CCTV Fire Vision</span>
            <span className="brand-sub">Spatiotemporal smoke &amp; fire detection</span>
          </div>
        </div>

        <div className="topbar-right">
          <div className="system-pill">
            <span className="dot dot-live" aria-hidden="true"></span>
            <span className="system-pill-label">System</span>
            <span className="system-pill-value">Operational</span>
          </div>
          <div className="clock" aria-label="Current time">
            <span className="clock-label">Local time</span>
            <span className="clock-value mono">{formatClock(now)}</span>
          </div>
          <div className="operator">
  <div className="operator-avatar" aria-hidden="true">
    {(user?.username || 'U').charAt(0).toUpperCase()}
  </div>

  <div className="operator-meta">
    <span className="operator-name">
      {user?.display_name || user?.username || 'User'}
    </span>

    <span className="operator-role">
      {user?.role || 'Operator'}
    </span>
  </div>

  <button
    type="button"
    className="btn-ghost"
    onClick={handleLogout}
  >
    Logout
  </button>
      </div>
        </div>
      </header>

      <div className="workspace">
        <aside className="sidebar">
          <div className="sidebar-section">
            <p className="nav-label">Console</p>
            <nav className="nav">
              <button type="button" className="nav-item active">
                <span className="nav-icon" aria-hidden="true">
                  <svg width="18" height="18" viewBox="0 0 24 24" fill="none"><path d="M4 5h7v6H4V5Zm9 0h7v6h-7V5ZM4 13h7v6H4v-6Zm9 0h7v6h-7v-6Z" stroke="currentColor" strokeWidth="1.5"/></svg>
                </span>
                <span className="nav-text">Live monitoring</span>
              </button>
              <button type="button" className="nav-item">
                <span className="nav-icon" aria-hidden="true">
                  <svg width="18" height="18" viewBox="0 0 24 24" fill="none"><path d="M12 8v5l3 2M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18Z" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round"/></svg>
                </span>
                <span className="nav-text">Event history</span>
                <span className="nav-badge">{alerts.length}</span>
              </button>
              <button type="button" className="nav-item">
                <span className="nav-icon" aria-hidden="true">
                  <svg width="18" height="18" viewBox="0 0 24 24" fill="none"><path d="M4 7h16M7 12h10M10 17h4" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round"/></svg>
                </span>
                <span className="nav-text">Analytics</span>
              </button>
              <button type="button" className="nav-item">
                <span className="nav-icon" aria-hidden="true">
                  <svg width="18" height="18" viewBox="0 0 24 24" fill="none"><path d="M12 15.5a3.5 3.5 0 1 0 0-7 3.5 3.5 0 0 0 0 7Z" stroke="currentColor" strokeWidth="1.5"/><path d="M19 12a7 7 0 0 0-.1-1l2.1-1.6-1.5-2.6-2.4 1a7 7 0 0 0-1.7-1l-.3-2.6h-3L11.8 6.8a7 7 0 0 0-1.7 1l-2.4-1-1.5 2.6L8.3 11a7 7 0 0 0 0 2l-2.1 1.6 1.5 2.6 2.4-1c.5.4 1.1.8 1.7 1l.3 2.6h3l.3-2.6c.6-.2 1.2-.6 1.7-1l2.4 1 1.5-2.6L18.9 13c.1-.3.1-.7.1-1Z" stroke="currentColor" strokeWidth="1.2"/></svg>
                </span>
                <span className="nav-text">System settings</span>
              </button>
            </nav>
          </div>

          <div className="sidebar-section sidebar-section-cameras">
            <div className="section-head">
              <p className="nav-label">Cameras</p>
              <span className="count-pill">{counts.online}/{counts.total} online</span>
            </div>
            <ul className="camera-list">
              {CAMERAS.map((cam) => (
                <li key={cam.id}>
                  <button
                    type="button"
                    className={`camera-item ${selectedId === cam.id ? 'selected' : ''}`}
                    onClick={() => setSelectedId(cam.id)}
                  >
                    <span className={`status-dot status-${cam.status.toLowerCase()}`} aria-hidden="true"></span>
                    <span className="camera-item-main">
                      <span className="camera-item-name">{cam.name}</span>
                      <span className="camera-item-id mono">{cam.id}</span>
                    </span>
                    <span className={`state-pill ${stateTone(cam.state)}`}>{stateLabel(cam.state)}</span>
                  </button>
                </li>
              ))}
            </ul>
          </div>

          <div className="sidebar-foot">
            <p className="sidebar-foot-label">Pipeline</p>
            <p className="sidebar-foot-value">YOLO11s + ConvLSTM + Flow + N-of-M</p>
            <p className="sidebar-foot-meta">Phase 1 · 640×640 · 2 FPS · 8-frame window</p>
          </div>
        </aside>
        <main className="main">
          <div className="page-head">
            <div>
              <p className="eyebrow">Monitoring / Live overview</p>
              <h1 className="page-title">Live monitoring</h1>
              <p className="page-sub">Real-time spatiotemporal detection across connected surveillance feeds.</p>
            </div>
            <div className="page-head-actions">
              <span className="meta-chip"><span className="meta-label">Model</span><span className="meta-value mono">yolo11s.pt</span></span>
              <span className="meta-chip"><span className="meta-label">Gate</span><span className="meta-value mono">3-of-5</span></span>
              <span className="meta-chip"><span className="meta-label">Window</span><span className="meta-value mono">8f / 2 FPS</span></span>
            </div>
          </div>

          <section className="summary-strip" aria-label="Status summary">
            <div className="summary-card">
              <p className="summary-label">Active alerts</p>
              <p className="summary-value tone-fire-text">{counts.fire + counts.smoke}</p>
              <p className="summary-detail">{counts.fire} fire · {counts.smoke} smoke</p>
            </div>
            <div className="summary-card">
              <p className="summary-label">Uncertain (logged)</p>
              <p className="summary-value tone-uncertain-text">{counts.uncertain}</p>
              <p className="summary-detail">Reserved for Phase 2 sigma routing</p>
            </div>
            <div className="summary-card">
              <p className="summary-label">Cameras online</p>
              <p className="summary-value">{counts.online}<span className="summary-value-muted">/{counts.total}</span></p>
              <p className="summary-detail">1 offline · 1 under review</p>
            </div>
            <div className="summary-card">
              <p className="summary-label">Mean inference</p>
              <p className="summary-value">64<span className="summary-unit">ms</span></p>
              <p className="summary-detail">Target &lt; 80 ms / window</p>
            </div>
          </section>

          <div className="content-grid">
            <section className="panel panel-feed">
              <div className="panel-head">
                <div>
                  <div className="panel-title-row">
                    <h2 className="panel-title">{selected.name}</h2>
                    <span className={`state-pill ${stateTone(selected.state)}`}>{stateLabel(selected.state)}</span>
                  </div>
                  <p className="panel-sub mono">{selected.id} · {selected.location}</p>
                </div>
                <div className="panel-head-right">
                  <span className={`live-badge ${selected.status === 'LIVE' ? 'is-live' : ''}`}>
                    <span className="live-badge-dot" aria-hidden="true"></span>
                    {selected.status === 'LIVE' ? 'LIVE' : selected.status}
                  </span>
                </div>
              </div>

              <div className="feed">
                <div className="feed-media">
                  <div className="feed-grid" aria-hidden="true"></div>
                  <div className="feed-vignette" aria-hidden="true"></div>
                  <div className="feed-overlay-top">
                    <span className="feed-tag">{selected.id}</span>
                    <span className="feed-tag">{selected.location}</span>
                    <span className="feed-tag feed-tag-right mono">{formatClock(now)}</span>
                  </div>

                  {selected.state !== 'NO_EVENT' && selected.state !== 'UNCERTAIN' && (
                    <div className={`detection-box ${selected.state === 'FIRE' ? 'box-fire' : 'box-smoke'}`}>
                      <span className="detection-label">
                        {stateLabel(selected.state)} {formatPct(selected.confidence)}
                      </span>
                      <span className="detection-corner tl" aria-hidden="true"></span>
                      <span className="detection-corner tr" aria-hidden="true"></span>
                      <span className="detection-corner bl" aria-hidden="true"></span>
                      <span className="detection-corner br" aria-hidden="true"></span>
                    </div>
                  )}

                  {selected.state === 'UNCERTAIN' && (
                    <div className="detection-box box-uncertain">
                      <span className="detection-label">Uncertain {formatPct(selected.confidence)}</span>
                    </div>
                  )}

                  <div className="feed-overlay-bottom">
                    <span className="feed-tag">{selected.fps.toFixed(1)} FPS</span>
                    <span className="feed-tag">{selected.latencyMs} ms</span>
                    <span className="feed-tag">640×640</span>
                    <span className="feed-tag">N-of-M {selected.windowHits}/{selected.windowSize}</span>
                  </div>

                  {selected.status === 'OFFLINE' && (
                    <div className="feed-offline">
                      <svg width="28" height="28" viewBox="0 0 24 24" fill="none" aria-hidden="true"><path d="M4 8a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V8Zm13 2 3-2v8l-3-2v-4Z" stroke="currentColor" strokeWidth="1.5"/><path d="m3 3 18 18" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round"/></svg>
                      <p className="feed-offline-title">Feed offline</p>
                      <p className="feed-offline-sub">No signal from {selected.id}. Check camera connection.</p>
                    </div>
                  )}
                </div>
              </div>

              <div className="feed-footer">
                <div className="feed-stat">
                  <span className="feed-stat-label">Confidence</span>
                  <span className="feed-stat-value mono">{formatPct(selected.confidence)}</span>
                </div>
                <div className="feed-stat">
                  <span className="feed-stat-label">Window hits</span>
                  <span className="feed-stat-value mono">{selected.windowHits} / {selected.windowSize}</span>
                </div>
                <div className="feed-stat">
                  <span className="feed-stat-label">Last event</span>
                  <span className="feed-stat-value mono">{selected.lastEvent}</span>
                </div>
                <div className="feed-stat">
                  <span className="feed-stat-label">Gate state</span>
                  <span className={`feed-stat-value ${stateTone(selected.state)}-text`}>{stateLabel(selected.state)}</span>
                </div>
              </div>
            </section>

            <section className="panel panel-alerts">
              <div className="panel-head">
                <div>
                  <h2 className="panel-title">Alert feed</h2>
                  <p className="panel-sub">Recent detections and system events.</p>
                </div>
                <button type="button" className="btn-ghost" onClick={acknowledgeAll}>Acknowledge all</button>
              </div>

              <div className="alert-filters">
                <button type="button" className={`filter-chip ${filter === 'all' ? 'active' : ''}`} onClick={() => setFilter('all')}>All</button>
                <button type="button" className={`filter-chip ${filter === 'active' ? 'active' : ''}`} onClick={() => setFilter('active')}>Active</button>
                <button type="button" className={`filter-chip ${filter === 'ack' ? 'active' : ''}`} onClick={() => setFilter('ack')}>Acknowledged</button>
              </div>

              <ul className="alert-list">
                {filteredAlerts.map((a) => (
                  <li key={a.id} className={`alert-item ${a.acknowledged ? 'is-ack' : ''}`}>
                    <div className={`alert-indicator ${stateTone(a.state)}`} aria-hidden="true"></div>
                    <div className="alert-body">
                      <div className="alert-top">
                        <span className={`alert-state ${stateTone(a.state)}-text`}>{stateLabel(a.state)}</span>
                        <span className="alert-time mono">{a.time}</span>
                      </div>
                      <p className="alert-msg">{a.message}</p>
                      <div className="alert-meta">
                        <span className="mono">{a.camera}</span>
                        <span className="meta-sep" aria-hidden="true">·</span>
                        <span>{a.location}</span>
                        <span className="meta-sep" aria-hidden="true">·</span>
                        <span className="mono">{formatPct(a.confidence)}</span>
                      </div>
                    </div>
                    <div className="alert-action">
                      {a.acknowledged ? (
                        <span className="ack-label">Ack'd</span>
                      ) : (
                        <button type="button" className="btn-ack" onClick={() => acknowledge(a.id)} aria-label={`Acknowledge ${a.id}`}>Ack</button>
                      )}
                    </div>
                  </li>
                ))}
              </ul>
            </section>
          </div>

          <section className="panel panel-metrics">
            <div className="panel-head">
              <div>
                <h2 className="panel-title">Model performance</h2>
                <p className="panel-sub">Phase 1 evaluation snapshot (video-level held-out split, 3-seed mean).</p>
              </div>
              <span className="meta-chip"><span className="meta-label">Split</span><span className="meta-value">Held-out / video-level</span></span>
            </div>
            <div className="metrics-grid">
              {METRICS.map((m) => (
                <div key={m.label} className="metric-card">
                  <p className="metric-label">{m.label}</p>
                  <p className={`metric-value ${m.tone === 'good' ? 'metric-good' : ''}`}>{m.value}</p>
                  <p className="metric-detail">{m.detail}</p>
                </div>
              ))}
            </div>
          </section>

          <footer className="footer">
            <p>Phase 1 detection engine · Deterministic N-of-M gate · UNCERTAIN reserved for Phase 2 (sigma routing)</p>
            <p className="mono dim">cctv-fire-vision / build dev</p>
          </footer>
        </main>
      </div>
    </div>
    
  )
}

export default DashboardPage
