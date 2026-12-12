import { useCallback, useEffect, useMemo, useRef, useState } from 'react'

const API_BASE = (import.meta.env.VITE_API_BASE as string | undefined) || 'http://127.0.0.1:8000'

type TabId = 'grid' | 'triage' | 'diagnostics' | 'settings'
type AlertState = 'NO_EVENT' | 'SMOKE' | 'FIRE' | 'UNCERTAIN'

interface ApiStreamInfo {
  stream_id: string
  name: string
  source: string
  source_type: 'usb' | 'ip'
  status: 'LIVE' | 'OFFLINE'
  state: 'no_event' | 'smoke' | 'fire' | 'uncertain'
  alert_active: boolean
  active_class: string | null
  confidence: number
  window_hits: number
  window_size: number
  alarm_duration_sec: number
  effective_fire_threshold: number
  effective_smoke_threshold: number
  auto_threshold: boolean
  fps: number
  inference_latency_ms: number
  last_event: string | null
  video_url: string
}

interface ApiAlertEvent {
  stream_id: string
  frame_index: number
  timestamp_sec: number
  state: 'no_event' | 'smoke' | 'fire' | 'uncertain'
  active_class: string | null
  confidence: number
  alarm_duration_sec: number
  reason: string
}

interface ApiMetricsSummary {
  mode: 'mock' | 'live'
  precision: number
  recall: number
  f1: number
  ttd_sec: number | null
  fah_per_hour: number
  fah_ci_95: [number, number]
  inference_latency_ms: number
}

interface ApiGateConfig {
  fire_threshold: number
  smoke_threshold: number
  auto_threshold: boolean
  n_of_m_required: number
  n_of_m_window: number
  cooldown_frames: number
  use_prototype_duration: boolean
  alarm_duration_sec: number
  webhook_url: string | null
}

function toAlertState(s: string): AlertState {
  switch (s.toLowerCase()) {
    case 'smoke':
      return 'SMOKE'
    case 'fire':
      return 'FIRE'
    case 'uncertain':
      return 'UNCERTAIN'
    default:
      return 'NO_EVENT'
  }
}

function stateBadgeClass(state: AlertState): string {
  switch (state) {
    case 'FIRE':
      return 'bg-critical text-on-critical'
    case 'SMOKE':
      return 'bg-warning text-on-warning'
    case 'UNCERTAIN':
      return 'bg-dark-surface-container-highest text-dark-on-surface-variant'
    default:
      return 'bg-success/20 text-success border border-success/40'
  }
}

function stateBorderClass(state: AlertState): string {
  switch (state) {
    case 'FIRE':
      return 'border-critical/80 shadow-[0_0_24px_rgba(239,68,68,0.18)]'
    case 'SMOKE':
      return 'border-warning/80 shadow-[0_0_24px_rgba(245,158,11,0.15)]'
    default:
      return 'border-dark-outline-variant'
  }
}

export function App() {
  const [activeTab, setActiveTab] = useState<TabId>('grid')
  const [streams, setStreams] = useState<ApiStreamInfo[]>([])
  const [alerts, setAlerts] = useState<ApiAlertEvent[]>([])
  const [ackedKeys, setAckedKeys] = useState<Record<string, boolean>>({})
  const [alertFilter, setAlertFilter] = useState<'all' | 'active' | 'ack'>('all')
  const [metrics, setMetrics] = useState<ApiMetricsSummary | null>(null)
  const [config, setConfig] = useState<ApiGateConfig | null>(null)
  const [backendOnline, setBackendOnline] = useState(false)
  const [backendMode, setBackendMode] = useState<'mock' | 'live'>('mock')
  const [cudaReady, setCudaReady] = useState(false)
  const [now, setNow] = useState(() => new Date())

  const [sourceInput, setSourceInput] = useState('')
  const [busy, setBusy] = useState(false)
  const [errorMsg, setErrorMsg] = useState<string | null>(null)
  const [alarmRinging, setAlarmRinging] = useState(false)
  const [retryMap, setRetryMap] = useState<Record<string, number>>({})

  // Settings form state
  const [autoThreshold, setAutoThreshold] = useState(true)
  const [fireThr, setFireThr] = useState('0.55')
  const [smokeThr, setSmokeThr] = useState('0.50')
  const [useProto, setUseProto] = useState(true)
  const [webhookInput, setWebhookInput] = useState('')
  const [saveNotice, setSaveNotice] = useState<string | null>(null)

  const prevActiveRef = useRef<Record<string, boolean>>({})
  const alarmTimerRef = useRef<number | null>(null)
  const alarmBeepRef = useRef<number | null>(null)
  const audioCtxRef = useRef<AudioContext | null>(null)

  const stopAlarm = useCallback(() => {
    if (alarmTimerRef.current !== null) {
      window.clearTimeout(alarmTimerRef.current)
      alarmTimerRef.current = null
    }
    if (alarmBeepRef.current !== null) {
      window.clearInterval(alarmBeepRef.current)
      alarmBeepRef.current = null
    }
    setAlarmRinging(false)
  }, [])

  const triggerAlarm = useCallback(
    (durationSec: number) => {
      stopAlarm()
      setAlarmRinging(true)
      const playBeep = () => {
        try {
          const AudioCtx =
            window.AudioContext ||
            (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext
          if (!AudioCtx) return
          if (!audioCtxRef.current) audioCtxRef.current = new AudioCtx()
          const ctx = audioCtxRef.current
          if (ctx.state === 'suspended') void ctx.resume()
          const osc = ctx.createOscillator()
          const gain = ctx.createGain()
          osc.type = 'sawtooth'
          osc.frequency.setValueAtTime(880, ctx.currentTime)
          gain.gain.setValueAtTime(0.14, ctx.currentTime)
          gain.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + 0.35)
          osc.connect(gain)
          gain.connect(ctx.destination)
          osc.start()
          osc.stop(ctx.currentTime + 0.36)
        } catch {
          // Ignore browser autoplay block until user interaction
        }
      }
      playBeep()
      alarmBeepRef.current = window.setInterval(playBeep, 700)
      alarmTimerRef.current = window.setTimeout(stopAlarm, durationSec * 1000)
    },
    [stopAlarm],
  )

  useEffect(() => {
    const t = window.setInterval(() => setNow(new Date()), 1000)
    return () => {
      window.clearInterval(t)
      stopAlarm()
    }
  }, [stopAlarm])

  const loadConfig = useCallback(async () => {
    try {
      const res = await fetch(`${API_BASE}/api/v1/config`)
      if (res.ok) {
        const c = (await res.json()) as ApiGateConfig
        setConfig(c)
        setAutoThreshold(c.auto_threshold)
        setFireThr(c.fire_threshold.toFixed(2))
        setSmokeThr(c.smoke_threshold.toFixed(2))
        setUseProto(c.use_prototype_duration)
        setWebhookInput(c.webhook_url ?? '')
      }
    } catch {
      // Ignore transient errors
    }
  }, [])

  const pollBackend = useCallback(async () => {
    try {
      const [hRes, sRes, aRes, mRes] = await Promise.all([
        fetch(`${API_BASE}/health`),
        fetch(`${API_BASE}/api/v1/streams`),
        fetch(`${API_BASE}/api/v1/alerts`),
        fetch(`${API_BASE}/api/v1/metrics/summary`),
      ])

      if (hRes.ok) {
        const h = (await hRes.json()) as { mode: 'mock' | 'live'; cuda: boolean }
        setBackendOnline(true)
        setBackendMode(h.mode)
        setCudaReady(h.cuda)
      }

      if (sRes.ok) {
        const list = (await sRes.json()) as ApiStreamInfo[]
        for (const cam of list) {
          const was = prevActiveRef.current[cam.stream_id] ?? false
          if (cam.alert_active && !was) {
            triggerAlarm(cam.alarm_duration_sec)
          }
          prevActiveRef.current[cam.stream_id] = cam.alert_active
        }
        setStreams(list)
      }

      if (aRes.ok) {
        const raw = (await aRes.json()) as ApiAlertEvent[]
        setAlerts(raw.slice().reverse())
      }

      if (mRes.ok) {
        setMetrics((await mRes.json()) as ApiMetricsSummary)
      }
    } catch {
      setBackendOnline(false)
    }
  }, [triggerAlarm])

  useEffect(() => {
    const initTimer = window.setTimeout(() => {
      void loadConfig()
      void pollBackend()
    }, 0)
    const id = window.setInterval(() => void pollBackend(), 1500)
    return () => {
      window.clearTimeout(initTimer)
      window.clearInterval(id)
    }
  }, [loadConfig, pollBackend])

  async function handleScanUsb() {
    setErrorMsg(null)
    setBusy(true)
    try {
      const res = await fetch(`${API_BASE}/api/v1/streams/scan`, { method: 'POST' })
      if (!res.ok) setErrorMsg('USB camera scan failed.')
      await pollBackend()
    } catch {
      setErrorMsg(`Cannot reach backend at ${API_BASE}`)
    } finally {
      setBusy(false)
    }
  }

  async function handleConnect(e: React.FormEvent) {
    e.preventDefault()
    if (!sourceInput.trim()) return
    setErrorMsg(null)
    setBusy(true)
    try {
      const res = await fetch(`${API_BASE}/api/v1/streams/connect`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ source: sourceInput.trim() }),
      })
      if (!res.ok) {
        const err = (await res.json()) as { detail?: string }
        setErrorMsg(err.detail ?? 'Failed to open camera source.')
      } else {
        setSourceInput('')
      }
      await pollBackend()
    } catch {
      setErrorMsg(`Cannot reach backend at ${API_BASE}`)
    } finally {
      setBusy(false)
    }
  }

  async function handleDisconnect(streamId: string) {
    try {
      await fetch(`${API_BASE}/api/v1/streams/${encodeURIComponent(streamId)}`, { method: 'DELETE' })
      await pollBackend()
    } catch {
      setErrorMsg(`Cannot reach backend at ${API_BASE}`)
    }
  }

  async function handleResetGate(streamId: string) {
    try {
      await fetch(`${API_BASE}/api/v1/streams/${encodeURIComponent(streamId)}/reset`, { method: 'POST' })
      await pollBackend()
    } catch {
      setErrorMsg(`Cannot reach backend at ${API_BASE}`)
    }
  }

  async function handleSaveConfig(e: React.FormEvent) {
    e.preventDefault()
    setSaveNotice(null)
    try {
      const res = await fetch(`${API_BASE}/api/v1/config`, {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          auto_threshold: autoThreshold,
          fire_threshold: Number(fireThr),
          smoke_threshold: Number(smokeThr),
          use_prototype_duration: useProto,
          webhook_url: webhookInput,
        }),
      })
      if (res.ok) {
        const updated = (await res.json()) as ApiGateConfig
        setConfig(updated)
        setSaveNotice(`Saved (alarm duration: ${updated.alarm_duration_sec}s)`)
      } else {
        setSaveNotice('Failed to save settings.')
      }
    } catch {
      setSaveNotice(`Cannot reach backend at ${API_BASE}`)
    }
  }

  function handleExportTelemetry() {
    const payload = {
      exported_at: new Date().toISOString(),
      backend_mode: backendMode,
      cuda: cudaReady,
      streams,
      metrics,
      alerts,
    }
    const blob = new Blob([JSON.stringify(payload, null, 2)], { type: 'application/json' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `cctv-fire-telemetry-${Date.now()}.json`
    a.click()
    URL.revokeObjectURL(url)
  }

  const unackedCount = useMemo(
    () =>
      alerts.filter((a) => !ackedKeys[`${a.stream_id}-${a.frame_index}-${a.timestamp_sec}`]).length,
    [alerts, ackedKeys],
  )

  const meanLatency = useMemo(() => {
    if (streams.length === 0) return 0
    return Math.round(
      streams.reduce((acc, s) => acc + s.inference_latency_ms, 0) / streams.length,
    )
  }, [streams])

  const activeAlertsCount = useMemo(
    () => streams.filter((s) => s.alert_active).length,
    [streams],
  )

  const pageTitle =
    activeTab === 'grid'
      ? 'Live Camera Grid & PersistenceGate'
      : activeTab === 'triage'
        ? 'Incident Triage & Alert Queue'
        : activeTab === 'diagnostics'
          ? 'Model Spatiotemporal Diagnostics'
          : 'Camera Zones & Threshold Settings'

  return (
    <div className="min-h-screen flex bg-dark-surface text-dark-on-surface font-body">
      {/* Persistent Left Navigation Rail */}
      <aside className="w-64 shrink-0 min-h-screen bg-dark-surface-container-low border-r border-dark-outline-variant flex flex-col justify-between p-4">
        <div className="flex flex-col gap-6">
          <div className="flex items-center gap-2 px-1">
            <div className="w-9 h-9 rounded-lg bg-dark-primary-container text-dark-on-primary-container flex items-center justify-center shrink-0">
              <span className="material-symbols-outlined text-lg" aria-hidden="true">
                local_fire_department
              </span>
            </div>
            <div className="flex flex-col min-w-0">
              <span className="font-title text-[15px] font-semibold text-dark-on-surface truncate">
                CCTV Fire Vision
              </span>
              <span className="font-mono text-[11px] text-dark-on-surface-variant">
                YOLO11s · ConvLSTM
              </span>
            </div>
          </div>

          <nav aria-label="Primary" className="flex flex-col gap-1">
            <button
              type="button"
              onClick={() => setActiveTab('grid')}
              className={`flex items-center justify-between gap-2 px-3 py-2.5 rounded-lg text-[13px] font-semibold transition-colors ${
                activeTab === 'grid'
                  ? 'bg-dark-surface-container-high text-dark-tertiary'
                  : 'text-dark-on-surface-variant hover:bg-dark-surface-container hover:text-dark-on-surface'
              }`}
            >
              <span className="flex items-center gap-2.5">
                <span className="material-symbols-outlined text-[18px]">videocam</span>
                <span>Live Camera Grid</span>
              </span>
              <span className="font-mono text-[11px] px-1.5 py-0.5 rounded bg-dark-surface-container">
                {streams.length}
              </span>
            </button>

            <button
              type="button"
              onClick={() => setActiveTab('triage')}
              className={`flex items-center justify-between gap-2 px-3 py-2.5 rounded-lg text-[13px] font-semibold transition-colors ${
                activeTab === 'triage'
                  ? 'bg-dark-surface-container-high text-dark-tertiary'
                  : 'text-dark-on-surface-variant hover:bg-dark-surface-container hover:text-dark-on-surface'
              }`}
            >
              <span className="flex items-center gap-2.5">
                <span className="material-symbols-outlined text-[18px]">warning</span>
                <span>Incident Triage</span>
              </span>
              {unackedCount > 0 && (
                <span className="inline-flex items-center justify-center min-w-5 h-5 px-1.5 rounded-full bg-dark-primary-container text-dark-on-primary-container font-mono text-[11px]">
                  {unackedCount}
                </span>
              )}
            </button>

            <button
              type="button"
              onClick={() => setActiveTab('diagnostics')}
              className={`flex items-center justify-between gap-2 px-3 py-2.5 rounded-lg text-[13px] font-semibold transition-colors ${
                activeTab === 'diagnostics'
                  ? 'bg-dark-surface-container-high text-dark-tertiary'
                  : 'text-dark-on-surface-variant hover:bg-dark-surface-container hover:text-dark-on-surface'
              }`}
            >
              <span className="flex items-center gap-2.5">
                <span className="material-symbols-outlined text-[18px]">analytics</span>
                <span>Model Diagnostics</span>
              </span>
            </button>

            <button
              type="button"
              onClick={() => setActiveTab('settings')}
              className={`flex items-center justify-between gap-2 px-3 py-2.5 rounded-lg text-[13px] font-semibold transition-colors ${
                activeTab === 'settings'
                  ? 'bg-dark-surface-container-high text-dark-tertiary'
                  : 'text-dark-on-surface-variant hover:bg-dark-surface-container hover:text-dark-on-surface'
              }`}
            >
              <span className="flex items-center gap-2.5">
                <span className="material-symbols-outlined text-[18px]">tune</span>
                <span>Zones &amp; Thresholds</span>
              </span>
            </button>
          </nav>

          {/* Dynamic Camera Connection Controls */}
          <div className="rounded-lg bg-dark-surface-container border border-dark-outline-variant p-3 flex flex-col gap-2.5">
            <span className="font-label text-[11px] font-semibold uppercase tracking-wider text-dark-on-surface-variant">
              Add Camera / Phone
            </span>
            <button
              type="button"
              onClick={handleScanUsb}
              disabled={busy}
              className="w-full py-1.5 px-2.5 rounded bg-dark-surface-container-high hover:bg-dark-surface-container-highest text-dark-on-surface text-[12px] font-semibold flex items-center justify-center gap-1.5 border border-dark-outline-variant/60"
            >
              <span className="material-symbols-outlined text-[16px]">usb</span>
              <span>{busy ? 'Scanning...' : 'Scan USB Cameras'}</span>
            </button>
            <div className="grid grid-cols-4 gap-1">
              {[
                { label: 'USB 1', val: '1' },
                { label: 'Wi-Fi', val: 'http://192.168.1.25:8080/video' },
                { label: 'RTSP', val: 'rtsp://192.168.1.50:554/stream1' },
                { label: 'MP4', val: 'outputs/demo.mp4' },
              ].map((preset) => (
                <button
                  key={preset.label}
                  type="button"
                  onClick={() => setSourceInput(preset.val)}
                  className="py-0.5 rounded bg-dark-surface-container-highest/60 hover:bg-dark-surface-container-highest text-[10px] font-mono text-dark-on-surface-variant"
                >
                  {preset.label}
                </button>
              ))}
            </div>
            <form onSubmit={handleConnect} className="flex gap-1.5">
              <input
                type="text"
                value={sourceInput}
                onChange={(e) => setSourceInput(e.target.value)}
                placeholder="1, http://ip:8080/video"
                className="flex-1 min-w-0 rounded bg-dark-surface-container-lowest border border-dark-outline-variant px-2 py-1 text-[12px] text-dark-on-surface font-mono focus:outline-none focus:border-dark-tertiary"
              />
              <button
                type="submit"
                disabled={busy}
                className="px-2.5 py-1 rounded bg-dark-tertiary-container text-dark-on-tertiary-container text-[12px] font-semibold hover:opacity-90"
              >
                Add
              </button>
            </form>
            {errorMsg && <p className="text-[11px] text-critical">{errorMsg}</p>}
          </div>
        </div>

        {/* System Health Footer */}
        <div className="rounded-lg bg-dark-surface-container border border-dark-outline-variant p-3 flex flex-col gap-1.5">
          <div className="flex items-center justify-between">
            <span className="text-[11px] font-semibold text-dark-on-surface-variant">PIPELINE</span>
            <span className={`font-mono text-[11px] ${backendOnline ? 'text-success' : 'text-critical'}`}>
              {backendOnline ? `${backendMode.toUpperCase()} · ONLINE` : 'OFFLINE'}
            </span>
          </div>
          <div className="flex items-center justify-between">
            <span className="text-[12px] text-dark-on-surface-variant">Streams</span>
            <span className="font-mono text-[12px] text-dark-on-surface tabular-nums">
              {streams.length} connected
            </span>
          </div>
          <div className="flex items-center justify-between">
            <span className="text-[12px] text-dark-on-surface-variant">Compute</span>
            <span className="font-mono text-[11px] text-dark-tertiary">
              {cudaReady ? 'RTX CUDA' : 'CPU'}
            </span>
          </div>
        </div>
      </aside>

      {/* Main Workspace */}
      <div className="flex-1 flex flex-col min-w-0">
        {/* Top Telemetry Bar */}
        <header className="h-14 px-6 bg-dark-surface-container-low border-b border-dark-outline-variant flex items-center justify-between gap-4 shrink-0">
          <div className="flex items-center gap-4 min-w-0">
            <h1 className="font-headline text-[18px] font-semibold text-dark-on-surface truncate">
              {pageTitle}
            </h1>
            <span className="font-mono text-[11px] text-dark-on-surface-variant tabular-nums">
              {now.toLocaleTimeString()}
            </span>
          </div>

          <div className="flex items-center gap-3">
            {alarmRinging && (
              <button
                type="button"
                onClick={stopAlarm}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded bg-critical text-white text-[12px] font-semibold animate-pulse"
              >
                <span className="material-symbols-outlined text-[16px]">notifications_off</span>
                <span>Silence Alarm</span>
              </button>
            )}
            <div className="hidden md:flex items-center gap-2 px-3 py-1.5 rounded bg-dark-surface-container border border-dark-outline-variant font-mono text-[11px]">
              <span className="text-dark-tertiary">YOLO11s: {meanLatency} ms</span>
              <span className="text-dark-outline-variant">|</span>
              <span>Gate: {config ? `${config.n_of_m_required}-of-${config.n_of_m_window}` : '3-of-5'}</span>
              <span className="text-dark-outline-variant">|</span>
              <span>Alarm: {config ? `${config.alarm_duration_sec}s` : '5s'}</span>
            </div>
            <button
              type="button"
              onClick={handleExportTelemetry}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded bg-dark-tertiary-container text-dark-on-tertiary-container text-[13px] font-semibold hover:opacity-90"
            >
              <span className="material-symbols-outlined text-[17px]">download</span>
              <span>Export Telemetry</span>
            </button>
          </div>
        </header>

        {/* Tab Views */}
        <main className="flex-1 p-6 flex flex-col gap-6 overflow-y-auto">
          {activeTab === 'grid' && (
            <>
              {/* KPI Summary Strip */}
              <section className="grid grid-cols-2 lg:grid-cols-4 gap-4">
                <div className="rounded-xl bg-dark-surface-container border border-dark-outline-variant p-4">
                  <p className="text-[12px] text-dark-on-surface-variant">Connected Cameras</p>
                  <p className="font-headline text-2xl font-bold mt-1 tabular-nums">{streams.length}</p>
                  <p className="font-mono text-[11px] text-success mt-1">Dynamic slots only</p>
                </div>
                <div className="rounded-xl bg-dark-surface-container border border-dark-outline-variant p-4">
                  <p className="text-[12px] text-dark-on-surface-variant">Active Alerts</p>
                  <p className="font-headline text-2xl font-bold mt-1 text-critical tabular-nums">
                    {activeAlertsCount}
                  </p>
                  <p className="font-mono text-[11px] text-dark-on-surface-variant mt-1">
                    {unackedCount} unacknowledged
                  </p>
                </div>
                <div className="rounded-xl bg-dark-surface-container border border-dark-outline-variant p-4">
                  <p className="text-[12px] text-dark-on-surface-variant">Mean Inference</p>
                  <p className="font-headline text-2xl font-bold mt-1 tabular-nums">{meanLatency} ms</p>
                  <p className="font-mono text-[11px] text-dark-tertiary mt-1">Target &lt; 80 ms</p>
                </div>
                <div className="rounded-xl bg-dark-surface-container border border-dark-outline-variant p-4">
                  <p className="text-[12px] text-dark-on-surface-variant">Alarm Duration</p>
                  <p className="font-headline text-2xl font-bold mt-1 tabular-nums">
                    {config ? `${config.alarm_duration_sec}s` : '5s'}
                  </p>
                  <p className="font-mono text-[11px] text-dark-on-surface-variant mt-1">
                    {config?.use_prototype_duration ? 'Prototype mode' : 'Default 2-min'}
                  </p>
                </div>
              </section>

              {/* Dynamic Camera Grid: 0 = empty state, 1 = single card, 2+ = multi-column */}
              {streams.length === 0 ? (
                <section className="flex-1 min-h-[380px] rounded-xl bg-dark-surface-container border border-dashed border-dark-outline-variant flex flex-col items-center justify-center p-8 text-center gap-3">
                  <span className="material-symbols-outlined text-4xl text-dark-tertiary">
                    videocam_off
                  </span>
                  <h2 className="font-headline text-lg font-semibold">No cameras connected</h2>
                  <p className="text-[13px] text-dark-on-surface-variant max-w-md">
                    Connect your phone via <strong>Iriun / DroidCam</strong> (USB) or{' '}
                    <strong>IP Webcam</strong> (<code>http://&lt;phone-ip&gt;:8080/video</code>) using the left sidebar. Only active cameras appear here.
                  </p>
                  <button
                    type="button"
                    onClick={handleScanUsb}
                    disabled={busy}
                    className="mt-2 px-4 py-2 rounded-lg bg-dark-tertiary-container text-dark-on-tertiary-container text-[13px] font-semibold"
                  >
                    {busy ? 'Scanning...' : 'Scan USB Cameras'}
                  </button>
                </section>
              ) : (
                <section
                  className={`grid gap-5 ${
                    streams.length === 1 ? 'grid-cols-1 max-w-4xl' : 'grid-cols-1 xl:grid-cols-2'
                  }`}
                >
                  {streams.map((cam) => {
                    const st = toAlertState(cam.state)
                    return (
                      <article
                        key={`${cam.video_url}-${retryMap[cam.stream_id] ?? 0}`}
                        className={`rounded-xl bg-dark-surface-container border overflow-hidden flex flex-col ${stateBorderClass(st)}`}
                      >
                        <div className="px-4 py-3 border-b border-dark-outline-variant/60 flex items-center justify-between gap-3">
                          <div className="min-w-0">
                            <div className="flex items-center gap-2">
                              <span className="font-title text-[15px] font-semibold truncate">
                                {cam.name}
                              </span>
                              <span
                                className={`px-2 py-0.5 rounded text-[11px] font-mono font-semibold ${stateBadgeClass(st)}`}
                              >
                                {st}
                              </span>
                            </div>
                            <p className="font-mono text-[11px] text-dark-on-surface-variant truncate">
                              {cam.stream_id} · src={cam.source} ({cam.source_type.toUpperCase()})
                            </p>
                          </div>

                          <div className="flex items-center gap-2 shrink-0">
                            <button
                              type="button"
                              onClick={() =>
                                setRetryMap((prev) => ({
                                  ...prev,
                                  [cam.stream_id]: (prev[cam.stream_id] ?? 0) + 1,
                                }))
                              }
                              className="px-2.5 py-1 rounded bg-dark-surface-container-high text-[11px] font-semibold hover:opacity-90"
                            >
                              Reload
                            </button>
                            <button
                              type="button"
                              onClick={() => handleResetGate(cam.stream_id)}
                              className="px-2.5 py-1 rounded bg-dark-surface-container-high text-[11px] font-semibold hover:opacity-90"
                            >
                              Reset Gate
                            </button>
                            <button
                              type="button"
                              onClick={() => handleDisconnect(cam.stream_id)}
                              className="px-2.5 py-1 rounded bg-critical/20 text-critical text-[11px] font-semibold hover:bg-critical/30"
                            >
                              Disconnect
                            </button>
                          </div>
                        </div>

                        <div className="relative w-full aspect-video bg-dark-surface-container-lowest">
                          <img
                            key={`${cam.video_url}-${retryMap[cam.stream_id] ?? 0}`}
                            src={`${API_BASE}${cam.video_url}&retry=${retryMap[cam.stream_id] ?? 0}`}
                            onError={() => {
                              window.setTimeout(() => {
                                setRetryMap((prev) => ({
                                  ...prev,
                                  [cam.stream_id]: (prev[cam.stream_id] ?? 0) + 1,
                                }))
                              }, 600)
                            }}
                            alt={`${cam.name} live feed`}
                            className="w-full h-full object-contain block"
                          />
                          <div className="absolute top-3 left-3 right-3 flex justify-between pointer-events-none">
                            <span className="px-2 py-1 rounded bg-black/65 font-mono text-[11px] text-white">
                              {cam.stream_id} · {cam.status}
                            </span>
                            <span className="px-2 py-1 rounded bg-black/65 font-mono text-[11px] text-white">
                              {cam.inference_latency_ms} ms
                            </span>
                          </div>
                        </div>

                        <div className="px-4 py-3 bg-dark-surface-container-low flex items-center justify-between gap-4">
                          <div className="flex items-center gap-2">
                            <span className="text-[11px] text-dark-on-surface-variant">
                              Persistence ({cam.window_hits}/{cam.window_size})
                            </span>
                            <div className="flex gap-1">
                              {Array.from({ length: cam.window_size }).map((_, i) => (
                                <span
                                  key={i}
                                  className={`w-4 h-2 rounded-sm ${
                                    i < cam.window_hits
                                      ? st === 'FIRE'
                                        ? 'bg-critical'
                                        : 'bg-warning'
                                      : 'bg-dark-surface-container-highest'
                                  }`}
                                />
                              ))}
                            </div>
                          </div>
                          <div className="flex items-center gap-4 font-mono text-[12px]">
                            <span>Conf: {Math.round(cam.confidence * 100)}%</span>
                            <span className="text-dark-tertiary">
                              {cam.auto_threshold ? 'Auto' : 'Manual'} Thr: F={cam.effective_fire_threshold.toFixed(2)} / S={cam.effective_smoke_threshold.toFixed(2)}
                            </span>
                            <span className="text-dark-on-surface-variant">
                              Last: {cam.last_event ?? '—'}
                            </span>
                          </div>
                        </div>
                      </article>
                    )
                  })}
                </section>
              )}
            </>
          )}

          {activeTab === 'triage' && (
            <section className="rounded-xl bg-dark-surface-container border border-dark-outline-variant p-5 flex flex-col gap-4">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div className="flex gap-2">
                  {(['all', 'active', 'ack'] as const).map((f) => (
                    <button
                      key={f}
                      type="button"
                      onClick={() => setAlertFilter(f)}
                      className={`px-3 py-1.5 rounded-lg text-[12px] font-semibold capitalize ${
                        alertFilter === f
                          ? 'bg-dark-tertiary-container text-dark-on-tertiary-container'
                          : 'bg-dark-surface-container-high text-dark-on-surface-variant'
                      }`}
                    >
                      {f === 'ack' ? 'Acknowledged' : f}
                    </button>
                  ))}
                </div>
                <button
                  type="button"
                  onClick={() => {
                    const next: Record<string, boolean> = {}
                    alerts.forEach((a) => {
                      next[`${a.stream_id}-${a.frame_index}-${a.timestamp_sec}`] = true
                    })
                    setAckedKeys(next)
                  }}
                  className="px-3 py-1.5 rounded-lg bg-dark-surface-container-high text-[12px] font-semibold"
                >
                  Acknowledge All
                </button>
              </div>

              {alerts.length === 0 ? (
                <p className="text-[13px] text-dark-on-surface-variant py-8 text-center">
                  No confirmed FIRE or SMOKE incidents recorded yet.
                </p>
              ) : (
                <div className="flex flex-col gap-2.5">
                  {alerts
                    .map((a) => ({ a, key: `${a.stream_id}-${a.frame_index}-${a.timestamp_sec}` }))
                    .filter(({ key }) =>
                      alertFilter === 'all'
                        ? true
                        : alertFilter === 'active'
                          ? !ackedKeys[key]
                          : Boolean(ackedKeys[key]),
                    )
                    .map(({ a, key }) => {
                      const st = toAlertState(a.state)
                      const acked = Boolean(ackedKeys[key])
                      return (
                        <div
                          key={key}
                          className={`p-3.5 rounded-lg bg-dark-surface-container-low border border-dark-outline-variant flex items-center justify-between gap-4 ${
                            acked ? 'opacity-60' : ''
                          }`}
                        >
                          <div className="flex items-center gap-3 min-w-0">
                            <span
                              className={`px-2 py-0.5 rounded font-mono text-[11px] font-semibold ${stateBadgeClass(st)}`}
                            >
                              {st}
                            </span>
                            <div className="min-w-0">
                              <p className="text-[13px] font-semibold truncate">
                                {a.stream_id} — {a.reason}
                              </p>
                              <p className="font-mono text-[11px] text-dark-on-surface-variant">
                                t={a.timestamp_sec.toFixed(1)}s · conf={Math.round(a.confidence * 100)}% · alarm={a.alarm_duration_sec}s
                              </p>
                            </div>
                          </div>
                          {acked ? (
                            <span className="font-mono text-[11px] text-success">ACKED</span>
                          ) : (
                            <button
                              type="button"
                              onClick={() => setAckedKeys((p) => ({ ...p, [key]: true }))}
                              className="px-3 py-1 rounded bg-dark-tertiary-container text-dark-on-tertiary-container text-[12px] font-semibold"
                            >
                              Ack
                            </button>
                          )}
                        </div>
                      )
                    })}
                </div>
              )}
            </section>
          )}

          {activeTab === 'diagnostics' && (
            <section className="grid grid-cols-1 md:grid-cols-3 gap-4">
              <div className="rounded-xl bg-dark-surface-container border border-dark-outline-variant p-4">
                <p className="text-[12px] text-dark-on-surface-variant">Pipeline Mode &amp; Device</p>
                <p className="font-headline text-xl font-bold mt-1">
                  {backendMode.toUpperCase()} ({cudaReady ? 'CUDA GPU' : 'CPU'})
                </p>
                <p className="font-mono text-[11px] text-dark-tertiary mt-1">
                  YOLO11s: outputs/weights/yolo11s_fire_smoke.pt
                </p>
              </div>
              <div className="rounded-xl bg-dark-surface-container border border-dark-outline-variant p-4">
                <p className="text-[12px] text-dark-on-surface-variant">FAH (95% Poisson CI)</p>
                <p className="font-headline text-xl font-bold mt-1 tabular-nums">
                  {metrics ? `${metrics.fah_per_hour.toFixed(2)} / hr` : '—'}
                </p>
                <p className="font-mono text-[11px] text-dark-on-surface-variant mt-1">
                  {metrics
                    ? `[${metrics.fah_ci_95[0].toFixed(2)}, ${metrics.fah_ci_95[1].toFixed(2)}] / hr`
                    : 'Waiting for metrics'}
                </p>
              </div>
              <div className="rounded-xl bg-dark-surface-container border border-dark-outline-variant p-4">
                <p className="text-[12px] text-dark-on-surface-variant">Recall / F1 / TTD</p>
                <p className="font-headline text-xl font-bold mt-1 tabular-nums">
                  {metrics
                    ? `R=${metrics.recall.toFixed(2)} · F1=${metrics.f1.toFixed(2)}`
                    : '—'}
                </p>
                <p className="font-mono text-[11px] text-dark-on-surface-variant mt-1">
                  TTD: {metrics?.ttd_sec !== null && metrics?.ttd_sec !== undefined ? `${metrics.ttd_sec.toFixed(1)}s` : '—'} (target 3–6s)
                </p>
              </div>
            </section>
          )}

          {activeTab === 'settings' && (
            <section className="max-w-xl rounded-xl bg-dark-surface-container border border-dark-outline-variant p-6">
              <h2 className="font-headline text-lg font-semibold mb-1">
                PersistenceGate &amp; Alarm Settings
              </h2>
              <p className="text-[12px] text-dark-on-surface-variant mb-4">
                Live updates apply immediately to all connected cameras via <code>PATCH /api/v1/config</code>.
              </p>
              <form onSubmit={handleSaveConfig} className="flex flex-col gap-4">
                <label className="flex items-center gap-2.5 text-[13px]">
                  <input
                    type="checkbox"
                    checked={autoThreshold}
                    onChange={(e) => setAutoThreshold(e.target.checked)}
                    className="rounded border-dark-outline-variant bg-dark-surface-container-lowest"
                  />
                  <span>
                    <strong>Auto-Adaptive Thresholds (Backend)</strong> — automatically adjusts cutoffs based on scene noise
                  </span>
                </label>

                <div className="grid grid-cols-2 gap-4">
                  <label className="flex flex-col gap-1 text-[12px]">
                    <span>Fire Threshold {autoThreshold ? '(Auto)' : ''}</span>
                    <input
                      type="number"
                      step="0.01"
                      min="0"
                      max="1"
                      disabled={autoThreshold}
                      value={fireThr}
                      onChange={(e) => setFireThr(e.target.value)}
                      className="rounded bg-dark-surface-container-lowest border border-dark-outline-variant px-3 py-2 font-mono text-[13px] disabled:opacity-50"
                    />
                  </label>
                  <label className="flex flex-col gap-1 text-[12px]">
                    <span>Smoke Threshold {autoThreshold ? '(Auto)' : ''}</span>
                    <input
                      type="number"
                      step="0.01"
                      min="0"
                      max="1"
                      disabled={autoThreshold}
                      value={smokeThr}
                      onChange={(e) => setSmokeThr(e.target.value)}
                      className="rounded bg-dark-surface-container-lowest border border-dark-outline-variant px-3 py-2 font-mono text-[13px] disabled:opacity-50"
                    />
                  </label>
                </div>

                <label className="flex items-center gap-2.5 text-[13px]">
                  <input
                    type="checkbox"
                    checked={useProto}
                    onChange={(e) => setUseProto(e.target.checked)}
                    className="rounded border-dark-outline-variant bg-dark-surface-container-lowest"
                  />
                  <span>
                    Use prototyping alarm duration (<strong>5s</strong> when checked,{' '}
                    <strong>120s / 2 min</strong> default when unchecked)
                  </span>
                </label>

                <label className="flex flex-col gap-1 text-[12px]">
                  <span>Mobile Webhook URL (optional, e.g. https://ntfy.sh/your-topic)</span>
                  <input
                    type="text"
                    value={webhookInput}
                    onChange={(e) => setWebhookInput(e.target.value)}
                    placeholder="https://ntfy.sh/cctv-fire-alarm"
                    className="rounded bg-dark-surface-container-lowest border border-dark-outline-variant px-3 py-2 font-mono text-[13px]"
                  />
                </label>

                <div className="flex items-center gap-3">
                  <button
                    type="submit"
                    className="px-4 py-2 rounded-lg bg-dark-tertiary-container text-dark-on-tertiary-container text-[13px] font-semibold"
                  >
                    Save Configuration
                  </button>
                  {saveNotice && <span className="font-mono text-[12px] text-success">{saveNotice}</span>}
                </div>
              </form>
            </section>
          )}
        </main>
      </div>
    </div>
  )
}

export default App
