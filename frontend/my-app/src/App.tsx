import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { CameraCard } from './CameraCard'
import { Logo } from './Logo'
import { SetupDialog } from './SetupDialog'
import { StatusBanners, type ActiveAlarm } from './StatusBanners'

const API_BASE = (import.meta.env.VITE_API_BASE as string | undefined) || 'http://127.0.0.1:8000'

// Data older than this is treated as not live (the poll runs every 1.5 s).
const STALE_AFTER_MS = 5000
// A manual threshold below this would alarm on almost any frame.
const MIN_THRESHOLD = 0.05

// v2: acks are keyed by event_id; the old composite keys could collide.
const ACKED_KEY = 'cfv.acked.v2'
const LAYOUT_KEY = 'cfv.layout'

// Column count per layout. Every camera stays on the page, so none is ever hidden.
const LAYOUTS = {
  large: { label: 'Large', grid: 'grid-cols-1 max-w-5xl' },
  medium: { label: '2 columns', grid: 'grid-cols-1 md:grid-cols-2' },
  small: { label: '3 columns', grid: 'grid-cols-1 md:grid-cols-2 xl:grid-cols-3' },
} as const
type LayoutId = keyof typeof LAYOUTS

const NAV_ITEMS = [
  { id: 'grid', icon: 'videocam', label: 'Live cameras' },
  { id: 'triage', icon: 'warning', label: 'Incidents' },
  { id: 'diagnostics', icon: 'analytics', label: 'Diagnostics' },
  { id: 'settings', icon: 'tune', label: 'Settings' },
] as const

type TabId = 'grid' | 'triage' | 'diagnostics' | 'settings'
type AlertState = 'NO_EVENT' | 'SMOKE' | 'FIRE' | 'UNCERTAIN'

/** Tabs only an admin may open; a regular user never sees them. */
const ADMIN_TABS: ReadonlyArray<TabId> = ['diagnostics', 'settings']

/**
 * Read the tab from the URL hash so a view can be bookmarked or linked.
 * Input: whether the signed-in person is an admin. Returns: the tab to show;
 * an admin-only tab typed into the URL by a regular user falls back to 'grid'.
 */
function tabFromHash(isAdmin: boolean): TabId {
  const hash = window.location.hash.slice(1)
  const known = NAV_ITEMS.some((item) => item.id === hash)
  if (!known || (!isAdmin && ADMIN_TABS.includes(hash as TabId))) return 'grid'
  return hash as TabId
}

interface ApiStreamInfo {
  stream_id: string
  name: string
  source: string
  source_type: 'usb' | 'ip'
  status: 'LIVE' | 'OFFLINE'
  state: 'no_event' | 'smoke' | 'fire' | 'uncertain'
  alert_active: boolean
  // True once the stage reached the one this camera alarms at; the banner and
  // siren follow this, not alert_active, so a quiet-until-it-grows place stays quiet.
  alarm_due: boolean
  active_class: string | null
  // 0 = clear, 1 = first confirmed alert, higher = it has grown (up to max_stage).
  stage: number
  max_stage: number
  profile: string | null
  confidence: number
  window_hits: number
  window_size: number
  alarm_duration_sec: number
  effective_fire_threshold: number
  effective_smoke_threshold: number
  auto_threshold: boolean
  // True while the camera learns what its surroundings look like; still smoke-like
  // spots seen then are ignored afterwards. Fire and moving smoke never are.
  learning: boolean
  learning_remaining_sec: number
  background_regions: number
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
  stage: number
  // Server-issued and stable across camera restarts, unlike frame_index.
  event_id: string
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

/**
 * Wall clock for the top bar.
 * Takes no inputs. Returns the time, ticking once a second so only this node
 * re-renders instead of the whole dashboard.
 */
function Clock() {
  const [now, setNow] = useState(() => new Date())
  useEffect(() => {
    const t = window.setInterval(() => setNow(new Date()), 1000)
    return () => window.clearInterval(t)
  }, [])
  return (
    <span className="font-mono text-[11px] text-dark-on-surface-variant tabular-nums">
      {now.toLocaleTimeString()}
    </span>
  )
}

interface AppProps {
  onSignOut: () => void
  /** True right after sign-in: the camera setup opens at once. */
  firstRun?: boolean
  /** Access level: admin can do everything; user can watch cameras and add devices. */
  role?: 'admin' | 'user'
  /** The signed-in address, shown next to the sign-out button. */
  email?: string
}

/**
 * Monitoring dashboard.
 * Inputs: a sign-out handler, whether this is the first screen after sign-in, and the role.
 * Returns: the dashboard element. This hides controls from a regular user in the UI only;
 * the backend has no login, so it is not a security boundary.
 */
export function App({ onSignOut, firstRun = false, role = 'user', email = '' }: AppProps) {
  const isAdmin = role === 'admin'
  const [activeTab, setActiveTab] = useState<TabId>(() => tabFromHash(isAdmin))
  const [streams, setStreams] = useState<ApiStreamInfo[]>([])
  const [alerts, setAlerts] = useState<ApiAlertEvent[]>([])
  // Acknowledgements survive a page reload.
  const [ackedKeys, setAckedKeys] = useState<Record<string, boolean>>(() => {
    try {
      return JSON.parse(localStorage.getItem(ACKED_KEY) ?? '{}') as Record<string, boolean>
    } catch {
      return {}
    }
  })
  const [layout, setLayout] = useState<LayoutId>(() => {
    const saved = localStorage.getItem(LAYOUT_KEY)
    return saved && saved in LAYOUTS ? (saved as LayoutId) : 'medium'
  })
  // The camera setup (with its questions) opens straight after sign-in.
  const [showSetup, setShowSetup] = useState(firstRun)
  const [alertFilter, setAlertFilter] = useState<'all' | 'active' | 'ack'>('all')
  const [metrics, setMetrics] = useState<ApiMetricsSummary | null>(null)
  const [config, setConfig] = useState<ApiGateConfig | null>(null)
  const [backendOnline, setBackendOnline] = useState(false)
  const [backendMode, setBackendMode] = useState<'mock' | 'live'>('mock')
  const [cudaReady, setCudaReady] = useState(false)
  const [modelPath, setModelPath] = useState<string | null>(null)
  // Flipped only when the value changes, so polling never re-renders the tree.
  const [stale, setStale] = useState(false)

  const [busy, setBusy] = useState(false)
  const [errorMsg, setErrorMsg] = useState<string | null>(null)
  const [alarmRinging, setAlarmRinging] = useState(false)

  // Settings form state
  const [autoThreshold, setAutoThreshold] = useState(true)
  const [fireThr, setFireThr] = useState('0.55')
  const [smokeThr, setSmokeThr] = useState('0.50')
  const [useProto, setUseProto] = useState(true)
  const [webhookInput, setWebhookInput] = useState('')
  const [saveNotice, setSaveNotice] = useState<string | null>(null)

  const [saveFailed, setSaveFailed] = useState(false)
  const [lastOkAt, setLastOkAt] = useState<number | null>(null)
  const [lostCameras, setLostCameras] = useState<Record<string, string>>({})
  const [soundOn, setSoundOn] = useState(false)

  const knownCamerasRef = useRef<Record<string, string>>({})
  const removedByUserRef = useRef<Set<string>>(new Set())
  const prevActiveRef = useRef<Record<string, boolean>>({})
  const alarmTimerRef = useRef<number | null>(null)
  const alarmBeepRef = useRef<number | null>(null)
  const audioCtxRef = useRef<AudioContext | null>(null)
  // 0 means "no poll has finished yet"; the poll loop fills it in, because
  // calling Date.now() during render is impure (react-hooks/purity).
  const lastOkAtRef = useRef(0)
  const configLoadedRef = useRef(false)
  // Stops a double click from sending the same mutating request twice.
  const mutatingRef = useRef(false)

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
    // Report whether the browser will actually play the alarm. setSoundOn bails
    // out when the value is unchanged, so this does not re-render the dashboard.
    const t = window.setInterval(() => {
      if (!audioCtxRef.current && window.AudioContext) audioCtxRef.current = new AudioContext()
      setSoundOn(audioCtxRef.current?.state === 'running')
    }, 1000)
    return () => {
      window.clearInterval(t)
      stopAlarm()
    }
  }, [stopAlarm])

  /** Compare a fresh camera list with the last one and record unexpected losses. Input: the list. Returns nothing. */
  const trackCameras = useCallback((list: ApiStreamInfo[]) => {
    const present = new Set(list.map((c) => c.stream_id))
    const gone: Record<string, string> = {}
    for (const [id, name] of Object.entries(knownCamerasRef.current)) {
      if (present.has(id)) continue
      if (!removedByUserRef.current.delete(id)) gone[id] = name
      // Forget the alarm state so a returning camera that is on fire rings again.
      delete prevActiveRef.current[id]
    }
    knownCamerasRef.current = Object.fromEntries(list.map((c) => [c.stream_id, c.name]))
    setLostCameras((prev) => {
      const next = { ...prev, ...gone }
      for (const id of present) delete next[id]
      return next
    })
  }, [])

  useEffect(() => {
    localStorage.setItem(ACKED_KEY, JSON.stringify(ackedKeys))
  }, [ackedKeys])

  useEffect(() => {
    localStorage.setItem(LAYOUT_KEY, layout)
  }, [layout])

  // Keep the URL and the visible tab in step, both ways.
  useEffect(() => {
    const onHash = () => setActiveTab(tabFromHash(isAdmin))
    window.addEventListener('hashchange', onHash)
    return () => window.removeEventListener('hashchange', onHash)
  }, [isAdmin])

  useEffect(() => {
    if (window.location.hash.slice(1) !== activeTab) {
      window.history.replaceState(null, '', `#${activeTab}`)
    }
  }, [activeTab])

  /** Unlock browser audio from a click and play one short test beep. Returns nothing. */
  async function handleTestSound() {
    if (!window.AudioContext) return
    const ctx = audioCtxRef.current ?? new AudioContext()
    audioCtxRef.current = ctx
    await ctx.resume()
    const osc = ctx.createOscillator()
    const gain = ctx.createGain()
    gain.gain.setValueAtTime(0.14, ctx.currentTime)
    osc.frequency.setValueAtTime(880, ctx.currentTime)
    osc.connect(gain)
    gain.connect(ctx.destination)
    osc.start()
    osc.stop(ctx.currentTime + 0.2)
    setSoundOn(ctx.state === 'running')
  }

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
        configLoadedRef.current = true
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

      const health = hRes.ok
        ? ((await hRes.json()) as { mode: 'mock' | 'live'; cuda: boolean; model?: string | null })
        : null
      setBackendOnline(health !== null)
      if (health) {
        setBackendMode(health.mode)
        setCudaReady(health.cuda)
        setModelPath(health.model ?? null)
        // The config is read once, but retried until the backend answers.
        if (!configLoadedRef.current) void loadConfig()
      }

      if (sRes.ok) {
        const list = (await sRes.json()) as ApiStreamInfo[]
        for (const cam of list) {
          const was = prevActiveRef.current[cam.stream_id] ?? false
          if (cam.alarm_due && !was) {
            triggerAlarm(cam.alarm_duration_sec)
            // Fullscreen would hide the fire banner, so leave it when an alarm starts.
            if (document.fullscreenElement) void document.exitFullscreen()
          }
          prevActiveRef.current[cam.stream_id] = cam.alarm_due
        }
        trackCameras(list)
        setStreams(list)
        lastOkAtRef.current = Date.now()
        setLastOkAt(lastOkAtRef.current)
      }

      // One dropped poll is normal; five seconds of silence is stale.
      if (hRes.ok && sRes.ok) setStale(false)
      else {
        // Before the first good poll, start the silence clock at the first failure.
        if (lastOkAtRef.current === 0) lastOkAtRef.current = Date.now()
        if (Date.now() - lastOkAtRef.current > STALE_AFTER_MS) setStale(true)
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
  }, [triggerAlarm, trackCameras, loadConfig])

  useEffect(() => {
    const initTimer = window.setTimeout(() => {
      void loadConfig()
      void pollBackend()
    }, 0)
    // shortcut: browsers throttle timers in a hidden tab to about once a minute,
    // so an alarm can be late while this tab is in the background. Catch up on
    // return; a desktop client or a server push is the real fix.
    const id = window.setInterval(() => void pollBackend(), 1500)
    const onVisible = () => {
      if (document.visibilityState === 'visible') void pollBackend()
    }
    document.addEventListener('visibilitychange', onVisible)
    return () => {
      window.clearTimeout(initTimer)
      window.clearInterval(id)
      document.removeEventListener('visibilitychange', onVisible)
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

  /** Disconnect a camera after confirmation. Input: its stream id. Returns nothing. */
  async function handleDisconnect(streamId: string) {
    if (mutatingRef.current) return
    if (!window.confirm(`Stop monitoring ${streamId}?`)) return
    mutatingRef.current = true
    // Marked before the request so a poll in between does not report it as lost.
    removedByUserRef.current.add(streamId)
    try {
      const res = await fetch(`${API_BASE}/api/v1/streams/${encodeURIComponent(streamId)}`, {
        method: 'DELETE',
      })
      if (!res.ok) removedByUserRef.current.delete(streamId)
      await pollBackend()
    } catch {
      removedByUserRef.current.delete(streamId)
      setErrorMsg(`Cannot reach backend at ${API_BASE}`)
    } finally {
      mutatingRef.current = false
    }
  }

  /** Disconnect every camera after one confirmation, which releases the devices. Returns nothing. */
  async function handleStopAll() {
    if (mutatingRef.current) return
    if (!window.confirm(`Stop all ${streams.length} cameras? Fire monitoring will stop.`)) return
    mutatingRef.current = true
    setErrorMsg(null)
    for (const { stream_id } of streams) {
      removedByUserRef.current.add(stream_id)
      try {
        const res = await fetch(`${API_BASE}/api/v1/streams/${encodeURIComponent(stream_id)}`, { method: 'DELETE' })
        if (!res.ok) throw new Error('disconnect failed')
      } catch {
        removedByUserRef.current.delete(stream_id)
        setErrorMsg(`Could not stop ${stream_id}.`)
      }
    }
    await pollBackend()
    mutatingRef.current = false
  }

  /** Reset one camera's persistence gate. Input: its stream id. Returns nothing. */
  async function handleResetGate(streamId: string) {
    if (mutatingRef.current) return
    mutatingRef.current = true
    try {
      const res = await fetch(`${API_BASE}/api/v1/streams/${encodeURIComponent(streamId)}/reset`, {
        method: 'POST',
      })
      if (!res.ok) setErrorMsg(`Could not reset the gate on ${streamId}.`)
      await pollBackend()
    } catch {
      setErrorMsg(`Cannot reach backend at ${API_BASE}`)
    } finally {
      mutatingRef.current = false
    }
  }

  /**
   * Make one camera learn its surroundings again, after asking first because
   * smoke in view during learning would be remembered as background.
   * Input: its stream id. Returns nothing.
   */
  async function handleRelearn(streamId: string) {
    if (mutatingRef.current) return
    const sure = window.confirm(
      `Learn the surroundings again on ${streamId}?\n\nFor about 20 seconds it will treat still, smoke-like spots as background. Only do this when there is no smoke or fire in view, for example after the camera was moved.`,
    )
    if (!sure) return
    mutatingRef.current = true
    try {
      const res = await fetch(`${API_BASE}/api/v1/streams/${encodeURIComponent(streamId)}/relearn`, {
        method: 'POST',
      })
      if (!res.ok) setErrorMsg(`Could not restart learning on ${streamId}.`)
      await pollBackend()
    } catch {
      setErrorMsg(`Cannot reach backend at ${API_BASE}`)
    } finally {
      mutatingRef.current = false
    }
  }

  /** Validate and save the gate settings. Input: the submit event. Returns nothing. */
  async function handleSaveConfig(e: React.FormEvent) {
    e.preventDefault()
    // Never write the form defaults over a config that never loaded.
    if (!config) return
    setSaveNotice(null)
    setSaveFailed(false)
    // Number('') is 0, so blank or tiny manual thresholds must be rejected here.
    const invalid = (v: string) => v.trim() === '' || !(Number(v) >= MIN_THRESHOLD && Number(v) <= 1)
    if (!autoThreshold && (invalid(fireThr) || invalid(smokeThr))) {
      setSaveFailed(true)
      setSaveNotice(`Not saved. Enter both thresholds, between ${MIN_THRESHOLD} and 1.`)
      return
    }
    try {
      const res = await fetch(`${API_BASE}/api/v1/config`, {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          auto_threshold: autoThreshold,
          // In auto mode the manual fields are ignored, so they are not sent.
          ...(autoThreshold ? {} : { fire_threshold: Number(fireThr), smoke_threshold: Number(smokeThr) }),
          use_prototype_duration: useProto,
          webhook_url: webhookInput,
        }),
      })
      if (res.ok) {
        const updated = (await res.json()) as ApiGateConfig
        setConfig(updated)
        setSaveNotice(`Saved (alarm duration: ${updated.alarm_duration_sec}s)`)
      } else {
        setSaveFailed(true)
        setSaveNotice('Failed to save settings.')
      }
    } catch {
      setSaveFailed(true)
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
    // Revoking synchronously cancels the download in Safari and Firefox.
    window.setTimeout(() => URL.revokeObjectURL(url), 1000)
  }

  const unackedCount = useMemo(
    () =>
      alerts.filter((a) => !ackedKeys[a.event_id]).length,
    [alerts, ackedKeys],
  )

  const meanLatency = useMemo(() => {
    if (streams.length === 0) return 0
    return Math.round(
      streams.reduce((acc, s) => acc + s.inference_latency_ms, 0) / streams.length,
    )
  }, [streams])

  const activeAlertsCount = useMemo(
    () => streams.filter((s) => s.alarm_due).length,
    [streams],
  )

  const activeAlarms: ActiveAlarm[] = streams
    .filter((s) => s.alarm_due)
    .map((s) => ({
      id: s.stream_id,
      name: s.name,
      kind: toAlertState(s.state) === 'SMOKE' ? 'SMOKE' : 'FIRE',
      since: s.last_event,
    }))

  // A background tab only shows its title, so the alarm has to reach it there.
  useEffect(() => {
    document.title =
      activeAlarms.length > 0
        ? `ALARM: ${activeAlarms.length} active, CCTV Fire Vision`
        : 'CCTV Fire Vision: spatiotemporal fire and smoke monitoring'
  }, [activeAlarms.length])

  const pageTitle = NAV_ITEMS.find((item) => item.id === activeTab)?.label

  return (
    <div className="min-h-dvh flex flex-col lg:flex-row bg-dark-surface text-dark-on-surface font-body">
      {/* Persistent Left Navigation Rail */}
      <aside className="w-full lg:w-64 shrink-0 lg:h-dvh lg:sticky lg:top-0 lg:overflow-y-auto bg-dark-surface-container-low border-b lg:border-b-0 lg:border-r border-dark-outline-variant flex flex-col justify-between gap-4 p-3 lg:p-4">
        <div className="flex flex-col gap-3 lg:gap-6">
          <div className="flex items-center gap-2 px-1">
            <Logo size={36} />
            <div className="flex flex-col min-w-0">
              <span className="font-title text-[15px] font-semibold text-dark-on-surface truncate">
                CCTV Fire Vision
              </span>
              <span className="font-mono text-[11px] text-dark-on-surface-variant">
                YOLO11s detector
              </span>
            </div>
          </div>

          <nav aria-label="Primary" className="grid grid-cols-2 sm:grid-cols-4 lg:flex lg:flex-col gap-1">
            {NAV_ITEMS.filter((item) => isAdmin || !ADMIN_TABS.includes(item.id)).map((item) => (
              <button
                key={item.id}
                type="button"
                onClick={() => setActiveTab(item.id)}
                aria-current={activeTab === item.id ? 'page' : undefined}
                className={`flex items-center justify-between gap-2 px-3 py-2.5 rounded-lg text-[13px] font-semibold transition-colors ${
                  activeTab === item.id
                    ? 'bg-dark-surface-container-high text-dark-tertiary'
                    : 'text-dark-on-surface-variant hover:bg-dark-surface-container hover:text-dark-on-surface'
                }`}
              >
                <span className="flex items-center gap-2.5">
                  <span className="material-symbols-outlined text-[18px]" aria-hidden="true">
                    {item.icon}
                  </span>
                  <span>{item.label}</span>
                </span>
                {item.id === 'grid' && (
                  <span className="font-mono text-[11px] px-1.5 py-0.5 rounded bg-dark-surface-container">
                    {streams.length}
                  </span>
                )}
                {item.id === 'triage' && unackedCount > 0 && (
                  <span className="inline-flex items-center justify-center min-w-5 h-5 px-1.5 rounded-full bg-dark-primary-container text-dark-on-primary-container font-mono text-[11px]">
                    {unackedCount}
                  </span>
                )}
              </button>
            ))}
          </nav>

          {/* Add device: opens the setup dialog with the camera and its questions */}
          <div className="rounded-lg bg-dark-surface-container border border-dark-outline-variant p-3 flex flex-col gap-2.5">
            <button
              type="button"
              onClick={() => setShowSetup(true)}
              className="w-full min-h-11 px-3 rounded bg-dark-tertiary-container text-dark-on-tertiary-container text-[14px] font-semibold hover:opacity-90 flex items-center justify-center gap-2"
            >
              <span className="material-symbols-outlined text-[20px]" aria-hidden="true">
                add
              </span>
              <span>Add device</span>
            </button>
            {isAdmin && (
              <button
                type="button"
                onClick={handleScanUsb}
                disabled={busy}
                className="w-full py-1.5 px-2.5 rounded bg-dark-surface-container-high hover:bg-dark-surface-container-highest text-dark-on-surface text-[12px] font-semibold flex items-center justify-center gap-1.5 border border-dark-outline-variant/60"
              >
                <span className="material-symbols-outlined text-[16px]" aria-hidden="true">
                  usb
                </span>
                <span>{busy ? 'Scanning...' : 'Scan USB cameras (default settings)'}</span>
              </button>
            )}
            {errorMsg && (
              <p role="alert" className="text-[12px] text-critical">
                {errorMsg}
              </p>
            )}
          </div>
        </div>

        {/* System Health Footer */}
        <div className="hidden lg:flex rounded-lg bg-dark-surface-container border border-dark-outline-variant p-3 flex-col gap-1.5">
          <div className="flex items-center justify-between">
            <span className="text-[11px] font-semibold text-dark-on-surface-variant">PIPELINE</span>
            <span className={`font-mono text-[11px] ${backendOnline && !stale ? 'text-success' : 'text-critical'}`}>
              {backendOnline && !stale ? `${backendMode.toUpperCase()}, online` : 'OFFLINE'}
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
        <header className="min-h-14 px-3 lg:px-6 py-2 bg-dark-surface-container-low border-b border-dark-outline-variant flex flex-wrap items-center justify-between gap-3 shrink-0">
          <div className="flex items-center gap-4 min-w-0">
            <h1 className="font-headline text-[18px] font-semibold text-dark-on-surface truncate">
              {pageTitle}
            </h1>
            <Clock />
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {alarmRinging && (
              <button
                type="button"
                onClick={stopAlarm}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded bg-critical text-on-critical text-[12px] font-semibold whitespace-nowrap animate-pulse"
              >
                <span className="material-symbols-outlined text-[16px]">notifications_off</span>
                <span>Silence Alarm</span>
              </button>
            )}
            <button
              type="button"
              onClick={handleTestSound}
              className={`px-3 py-1.5 rounded border text-[12px] font-semibold whitespace-nowrap ${
                soundOn ? 'border-dark-outline-variant' : 'border-warning bg-warning text-on-warning'
              }`}
            >
              {soundOn ? 'Test alarm sound' : 'Enable alarm sound'}
            </button>
            <div className="hidden xl:flex items-center gap-2 px-3 py-1.5 rounded bg-dark-surface-container border border-dark-outline-variant font-mono text-[11px]">
              <span className="text-dark-tertiary">YOLO11s: {meanLatency} ms</span>
              <span className="text-dark-outline-variant">|</span>
              <span>Gate: {config ? `${config.n_of_m_required}-of-${config.n_of_m_window}` : '3-of-5'}</span>
              <span className="text-dark-outline-variant">|</span>
              <span>Alarm: {config ? `${config.alarm_duration_sec}s` : '5s'}</span>
            </div>
            {isAdmin && (
              <button
                type="button"
                onClick={handleExportTelemetry}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded bg-dark-tertiary-container text-dark-on-tertiary-container text-[13px] font-semibold whitespace-nowrap hover:opacity-90"
              >
                <span className="material-symbols-outlined text-[17px]" aria-hidden="true">
                  download
                </span>
                <span>Export Telemetry</span>
              </button>
            )}
            {email && (
              <span className="text-[12px] text-dark-on-surface-variant whitespace-nowrap">
                {email} · {isAdmin ? 'Admin' : 'User'}
              </span>
            )}
            <button
              type="button"
              onClick={onSignOut}
              className="px-3 py-1.5 rounded border border-dark-outline-variant text-[12px] font-semibold whitespace-nowrap"
            >
              Sign out
            </button>
          </div>
        </header>

        <StatusBanners
          alarms={activeAlarms}
          soundOff={!soundOn}
          onEnableSound={handleTestSound}
          stale={stale}
          lastUpdate={lastOkAt ? new Date(lastOkAt).toLocaleTimeString() : null}
          detectionOff={backendOnline && backendMode === 'mock'}
          lostCameras={Object.values(lostCameras)}
          onDismissLost={() => setLostCameras({})}
          onViewCameras={() => setActiveTab('grid')}
        />

        {/* Tab Views */}
        <main className="flex-1 p-3 lg:p-6 flex flex-col gap-4 lg:gap-6">
          {activeTab === 'grid' && (
            <>
              {/* KPI Summary Strip */}
              <section className="grid grid-cols-2 lg:grid-cols-4 gap-4">
                <div className="rounded-xl bg-dark-surface-container border border-dark-outline-variant p-4">
                  <p className="text-[12px] text-dark-on-surface-variant">Connected Cameras</p>
                  <p className="font-headline text-2xl font-bold mt-1 tabular-nums">{streams.length}</p>
                  <p className="font-mono text-[11px] text-dark-on-surface-variant mt-1">
                    {streams.length ? (stale ? 'Last known' : 'Connected now') : 'Nothing monitored'}
                  </p>
                </div>
                <div className="rounded-xl bg-dark-surface-container border border-dark-outline-variant p-4">
                  <p className="text-[12px] text-dark-on-surface-variant">Active Alerts</p>
                  <p className={`font-headline text-2xl font-bold mt-1 tabular-nums ${activeAlertsCount ? 'text-critical' : ''}`}>
                    {activeAlertsCount}
                  </p>
                  <p className="font-mono text-[11px] text-dark-on-surface-variant mt-1">
                    {unackedCount} unacknowledged
                  </p>
                </div>
                <div className="rounded-xl bg-dark-surface-container border border-dark-outline-variant p-4">
                  <p className="text-[12px] text-dark-on-surface-variant">Mean Inference</p>
                  <p className="font-headline text-2xl font-bold mt-1 tabular-nums">
                    {streams.length ? `${meanLatency} ms` : '—'}
                  </p>
                  <p className="font-mono text-[11px] text-dark-tertiary mt-1">Target &lt; 80 ms</p>
                </div>
                <div className="rounded-xl bg-dark-surface-container border border-dark-outline-variant p-4">
                  <p className="text-[12px] text-dark-on-surface-variant">Alarm Duration</p>
                  <p className="font-headline text-2xl font-bold mt-1 tabular-nums">
                    {config ? `${config.alarm_duration_sec}s` : '—'}
                  </p>
                  <p className="font-mono text-[11px] text-dark-on-surface-variant mt-1">
                    {config ? (config.use_prototype_duration ? 'Prototype mode' : 'Default 2-min') : 'Not loaded'}
                  </p>
                </div>
              </section>

              {/* Dynamic Camera Grid: 0 = empty state, 1 = single card, 2+ = multi-column */}
              {streams.length === 0 ? (
                <section className="flex-1 min-h-[380px] rounded-xl bg-dark-surface-container border border-dashed border-dark-outline-variant flex flex-col items-center justify-center p-8 text-center gap-3">
                  <span
                    className="material-symbols-outlined text-4xl text-dark-tertiary"
                    aria-hidden="true"
                  >
                    videocam_off
                  </span>
                  <h2 className="font-headline text-lg font-semibold">No cameras connected</h2>
                  <p className="text-[13px] text-dark-on-surface-variant max-w-md">
                    Press <strong>Add device</strong> to connect a USB camera, an RTSP camera, or a phone
                    (<strong>IP Webcam</strong>, <strong>Iriun / DroidCam</strong>), and answer a few questions about
                    the place it watches. Only connected cameras appear here.
                  </p>
                  <button
                    type="button"
                    onClick={() => setShowSetup(true)}
                    className="mt-2 px-4 py-2 rounded-lg bg-dark-tertiary-container text-dark-on-tertiary-container text-[13px] font-semibold"
                  >
                    + Add device
                  </button>
                </section>
              ) : (
                <>
                  <div className="flex flex-wrap items-center justify-between gap-3">
                    <div role="group" aria-label="Grid layout" className="hidden md:flex gap-2">
                      {(Object.keys(LAYOUTS) as LayoutId[]).map((id) => (
                        <button
                          key={id}
                          type="button"
                          onClick={() => setLayout(id)}
                          aria-pressed={layout === id}
                          className={`px-3 py-1.5 rounded-lg text-[12px] font-semibold ${
                            layout === id
                              ? 'bg-dark-tertiary-container text-dark-on-tertiary-container'
                              : 'bg-dark-surface-container-high text-dark-on-surface-variant'
                          }`}
                        >
                          {LAYOUTS[id].label}
                        </button>
                      ))}
                    </div>
                    {isAdmin && (
                      <button
                        type="button"
                        onClick={handleStopAll}
                        className="ml-auto px-3 py-1.5 rounded-lg border border-critical text-critical text-[12px] font-semibold hover:bg-critical/20"
                      >
                        Stop all cameras
                      </button>
                    )}
                  </div>
                  <section
                    aria-label="Camera wall"
                    className={`grid gap-4 items-start ${LAYOUTS[layout].grid} ${stale ? 'opacity-60' : ''}`}
                  >
                    {streams.map((cam) => (
                      <CameraCard
                        key={cam.video_url}
                        cam={cam}
                        apiBase={API_BASE}
                        state={toAlertState(cam.state)}
                        stale={stale}
                        onResetGate={handleResetGate}
                        onRelearn={handleRelearn}
                        onDisconnect={handleDisconnect}
                        canManage={isAdmin}
                      />
                    ))}
                  </section>
                </>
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
                      aria-pressed={alertFilter === f}
                      className={`px-3 py-1.5 rounded-lg text-[12px] font-semibold capitalize ${
                        alertFilter === f
                          ? 'bg-dark-tertiary-container text-dark-on-tertiary-container'
                          : 'bg-dark-surface-container-high text-dark-on-surface-variant'
                      }`}
                    >
                      {f === 'ack' ? 'Acknowledged' : f === 'active' ? 'Unacknowledged' : 'All'}
                    </button>
                  ))}
                </div>
                <button
                  type="button"
                  disabled={unackedCount === 0}
                  onClick={() => {
                    if (!window.confirm(`Acknowledge all ${unackedCount} incidents?`)) return
                    const next: Record<string, boolean> = {}
                    alerts.forEach((a) => {
                      next[a.event_id] = true
                    })
                    setAckedKeys(next)
                  }}
                  className="px-3 py-1.5 rounded-lg bg-dark-surface-container-high text-[12px] font-semibold disabled:opacity-50"
                >
                  Acknowledge all
                </button>
              </div>

              {alerts.length === 0 ? (
                <p className="text-[13px] text-dark-on-surface-variant py-8 text-center">
                  {stale
                    ? 'Cannot reach the backend, so the incident history is unknown.'
                    : 'No confirmed FIRE or SMOKE incidents recorded yet.'}
                </p>
              ) : (alertFilter === 'active' && unackedCount === 0) ||
                (alertFilter === 'ack' && unackedCount === alerts.length) ? (
                <p className="text-[13px] text-dark-on-surface-variant py-8 text-center">
                  No incidents match this filter.
                </p>
              ) : (
                <div className="flex flex-col gap-2.5">
                  {alerts
                    .map((a) => ({ a, key: a.event_id }))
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
                              {st} · Stage {a.stage}
                            </span>
                            <div className="min-w-0">
                              <p className="text-[13px] font-semibold break-words">
                                {a.stream_id}: {a.reason}
                              </p>
                              <p className="font-mono text-[11px] text-dark-on-surface-variant">
                                {a.timestamp_sec.toFixed(1)}s after camera start, confidence {Math.round(a.confidence * 100)}%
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

          {activeTab === 'diagnostics' && isAdmin && (
            <section className="grid grid-cols-1 md:grid-cols-3 gap-4">
              <div className="rounded-xl bg-dark-surface-container border border-dark-outline-variant p-4">
                <p className="text-[12px] text-dark-on-surface-variant">Pipeline Mode &amp; Device</p>
                <p className="font-headline text-xl font-bold mt-1">
                  {backendMode.toUpperCase()} ({cudaReady ? 'CUDA GPU' : 'CPU'})
                </p>
                <p className="font-mono text-[11px] text-dark-tertiary mt-1 break-all">
                  {modelPath ?? 'No checkpoint loaded, detections are mocked'}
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
                    ? `R=${metrics.recall.toFixed(2)}, F1=${metrics.f1.toFixed(2)}`
                    : '—'}
                </p>
                <p className="font-mono text-[11px] text-dark-on-surface-variant mt-1">
                  TTD: {metrics?.ttd_sec !== null && metrics?.ttd_sec !== undefined ? `${metrics.ttd_sec.toFixed(1)}s` : '—'} (target 3–6s)
                </p>
              </div>
            </section>
          )}

          {activeTab === 'settings' && isAdmin && (
            <section className="max-w-xl rounded-xl bg-dark-surface-container border border-dark-outline-variant p-6">
              <h2 className="font-headline text-lg font-semibold mb-1">
                PersistenceGate &amp; Alarm Settings
              </h2>
              <p className="text-[12px] text-dark-on-surface-variant mb-4">
                Changes apply immediately to all connected cameras.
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
                    <strong>Automatic thresholds</strong>: adjust to scene noise
                  </span>
                </label>

                <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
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
                    disabled={!config}
                    className="px-4 py-2 rounded-lg bg-dark-tertiary-container text-dark-on-tertiary-container text-[13px] font-semibold disabled:opacity-50 disabled:cursor-not-allowed"
                  >
                    Save Configuration
                  </button>
                  {!config && (
                    <span className="text-[12px] text-dark-on-surface-variant">
                      Waiting for the backend before settings can be saved.
                    </span>
                  )}
                  {saveNotice && (
                    <span role="status" className={`font-mono text-[12px] ${saveFailed ? 'text-critical' : 'text-success'}`}>
                      {saveNotice}
                    </span>
                  )}
                </div>
              </form>
            </section>
          )}
        </main>
      </div>

      {showSetup && (
        <SetupDialog
          apiBase={API_BASE}
          firstRun={firstRun && streams.length === 0}
          onConnected={pollBackend}
          onClose={() => setShowSetup(false)}
        />
      )}
    </div>
  )
}

export default App
