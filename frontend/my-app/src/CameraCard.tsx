import { useEffect, useRef, useState } from 'react'

export interface CameraView {
  stream_id: string
  name: string
  source: string
  source_type: 'usb' | 'ip'
  status: 'LIVE' | 'OFFLINE'
  stage: number
  max_stage: number
  profile: string | null
  confidence: number
  window_hits: number
  window_size: number
  effective_fire_threshold: number
  effective_smoke_threshold: number
  auto_threshold: boolean
  /** True while the camera is still learning what its surroundings look like. */
  learning: boolean
  learning_remaining_sec: number
  /** Still, smoke-like spots learned as background and now ignored. */
  background_regions: number
  inference_latency_ms: number
  last_event: string | null
  video_url: string
}

interface CameraCardProps {
  cam: CameraView
  apiBase: string
  state: 'NO_EVENT' | 'SMOKE' | 'FIRE' | 'UNCERTAIN'
  stale: boolean
  onResetGate: (streamId: string) => void
  /** Make the camera learn its surroundings again. Admins only. */
  onRelearn: (streamId: string) => void
  onDisconnect: (streamId: string) => void
  /** Show Reset gate and Disconnect. Admins only; a regular user can only watch. */
  canManage?: boolean
  authToken?: string | null
}

const STATE_LABEL = { NO_EVENT: 'Clear', SMOKE: 'Smoke', FIRE: 'Fire', UNCERTAIN: 'Uncertain' }

const STATE_BADGE = {
  NO_EVENT: 'bg-success/20 text-success border border-success/40',
  SMOKE: 'bg-warning text-on-warning',
  FIRE: 'bg-critical text-on-critical',
  UNCERTAIN: 'bg-dark-surface-container-highest text-dark-on-surface-variant',
}

const STATE_BORDER = {
  NO_EVENT: 'border-dark-outline-variant',
  SMOKE: 'border-warning',
  FIRE: 'border-critical',
  UNCERTAIN: 'border-dark-outline-variant',
}

const buttonClass =
  'inline-flex items-center justify-center w-8 h-8 rounded-md text-dark-on-surface-variant hover:bg-dark-surface-container-high hover:text-dark-on-surface'

/** An icon-only tile action. Input: the Material Symbols name. Returns: the glyph. */
const glyph = (name: string) => (
  <span className="material-symbols-outlined text-[18px]" aria-hidden="true">{name}</span>
)

/** Longest wait between attempts to reload a failed video feed. */
const MAX_RETRY_MS = 10000

/**
 * One camera tile: live video, state, snapshot, fullscreen and camera actions.
 * Inputs: CameraCardProps. Returns: the card element.
 */
export function CameraCard({ cam, apiBase, state, stale, onResetGate, onRelearn, onDisconnect, canManage = false, authToken = null }: CameraCardProps) {
  const [attempt, setAttempt] = useState(0)
  const [videoFailed, setVideoFailed] = useState(false)
  const [notice, setNotice] = useState('')
  const frameRef = useRef<HTMLDivElement>(null)
  const imgRef = useRef<HTMLImageElement>(null)
  const retryRef = useRef<number | null>(null)
  const delayRef = useRef(600)

  useEffect(
    () => () => {
      if (retryRef.current !== null) window.clearTimeout(retryRef.current)
    },
    [],
  )

  /** Reload the video element now. Returns nothing. */
  function reload() {
    setAttempt((n) => n + 1)
  }

  /** Schedule one retry, doubling the wait after each failure. Returns nothing. */
  function handleVideoError() {
    setVideoFailed(true)
    if (retryRef.current !== null) window.clearTimeout(retryRef.current)
    retryRef.current = window.setTimeout(reload, delayRef.current)
    delayRef.current = Math.min(delayRef.current * 2, MAX_RETRY_MS)
  }

  /** Clear the failure state once frames arrive. Returns nothing. */
  function handleVideoLoad() {
    setVideoFailed(false)
    delayRef.current = 600
  }

  /** Save the frame currently on screen as a PNG file. Returns nothing. */
  function handleSnapshot() {
    const img = imgRef.current
    if (!img || !img.naturalWidth) {
      setNotice('No video frame to save yet.')
      return
    }
    const canvas = document.createElement('canvas')
    canvas.width = img.naturalWidth
    canvas.height = img.naturalHeight
    canvas.getContext('2d')?.drawImage(img, 0, 0)
    try {
      const link = document.createElement('a')
      link.href = canvas.toDataURL('image/png')
      link.download = `${cam.stream_id}-${new Date().toISOString().replace(/[:.]/g, '-')}.png`
      link.click()
      setNotice('Snapshot saved to downloads.')
    } catch {
      // Thrown when the browser may not read pixels from the video server.
      setNotice('The browser blocked this snapshot.')
    }
  }

  return (
    <article className={`rounded-xl bg-dark-surface-container border overflow-hidden flex flex-col ${STATE_BORDER[state]}`}>
      <div className="px-3 py-2 flex flex-wrap items-center justify-between gap-2">
        <div
          className="min-w-0 flex flex-wrap items-center gap-2"
          title={`${cam.stream_id}, ${cam.source_type.toUpperCase()} ${cam.source}${cam.profile ? `, ${cam.profile} settings` : ''}`}
        >
          <h2 className="font-title text-[14px] truncate">{cam.name}</h2>
          <span className={`px-2 py-0.5 rounded text-[11px] font-semibold ${STATE_BADGE[state]}`}>{STATE_LABEL[state]}</span>
          {cam.stage > 0 && (
            <span className="px-2 py-0.5 rounded text-[11px] font-semibold border border-critical text-critical">
              Stage {cam.stage}/{cam.max_stage}
            </span>
          )}
          {cam.learning && (
            <span className="px-2 py-0.5 rounded text-[11px] font-semibold border border-dark-tertiary text-dark-tertiary">
              Learning {Math.ceil(cam.learning_remaining_sec)}s
            </span>
          )}
          {!cam.learning && cam.background_regions > 0 && (
            <span className="text-[11px] text-dark-on-surface-variant">{cam.background_regions} ignored as background</span>
          )}
        </div>

        <div className="flex items-center">
          <button type="button" onClick={handleSnapshot} className={buttonClass} aria-label="Snapshot" title="Snapshot">
            {glyph('photo_camera')}
          </button>
          {document.fullscreenEnabled && (
            <button type="button" onClick={() => void frameRef.current?.requestFullscreen()} className={buttonClass} aria-label="Fullscreen" title="Fullscreen">
              {glyph('fullscreen')}
            </button>
          )}
          <button type="button" onClick={reload} className={buttonClass} aria-label="Reload video" title="Reload video">
            {glyph('refresh')}
          </button>
          {canManage && (
            <>
              <button type="button" onClick={() => onResetGate(cam.stream_id)} className={buttonClass} aria-label="Reset alert gate" title="Reset alert gate">
                {glyph('restart_alt')}
              </button>
              <button type="button" onClick={() => onRelearn(cam.stream_id)} className={buttonClass} aria-label="Learn surroundings again" title="Learn surroundings again">
                {glyph('school')}
              </button>
              <button type="button" onClick={() => onDisconnect(cam.stream_id)} className={`${buttonClass} !text-critical`} aria-label="Disconnect camera" title="Disconnect camera">
                {glyph('link_off')}
              </button>
            </>
          )}
        </div>
      </div>

      <div ref={frameRef} className="relative w-full aspect-video bg-dark-surface-container-lowest">
        <img
          ref={imgRef}
          key={attempt}
          crossOrigin="anonymous"
          src={`${apiBase}${cam.video_url}&retry=${attempt}${authToken ? `&token=${encodeURIComponent(authToken)}` : ''}`}
          onError={handleVideoError}
          onLoad={handleVideoLoad}
          alt={`${cam.name} live feed`}
          className={`w-full h-full object-contain block ${videoFailed ? 'invisible' : ''}`}
        />
        {cam.status === 'OFFLINE' && (
          <p className="absolute inset-0 flex items-center justify-center bg-dark-surface-container-lowest text-[13px] text-warning">
            Camera offline. Reconnecting…
          </p>
        )}
        {videoFailed && cam.status !== 'OFFLINE' && (
          <p className="absolute inset-0 flex items-center justify-center text-[13px] text-dark-on-surface-variant">
            Video unavailable. Retrying…
          </p>
        )}
        {/* At the bottom, because the server draws its own label along the top of the video. */}
        <div className="absolute bottom-2 left-2 right-2 flex justify-between gap-2 pointer-events-none">
          <span className="px-2 py-1 rounded bg-dark-surface-container-lowest/80 font-mono text-[11px] text-dark-on-surface">
            {cam.name}, {stale ? 'NOT LIVE' : cam.status}
          </span>
          <span className="px-2 py-1 rounded bg-dark-surface-container-lowest/80 font-mono text-[11px] text-dark-on-surface tabular-nums">
            {cam.inference_latency_ms} ms
          </span>
        </div>
      </div>

      <div className="px-3 py-2.5 bg-dark-surface-container-low flex flex-wrap items-center justify-between gap-x-4 gap-y-1.5 text-[12px]">
        <div className="flex items-center gap-2">
          <span className="text-dark-on-surface-variant">
            Persistence {cam.window_hits}/{cam.window_size}
          </span>
          <div className="flex gap-1" aria-hidden="true">
            {Array.from({ length: cam.window_size }).map((_, i) => (
              <span
                key={i}
                className={`w-3 h-2 rounded-sm ${
                  i < cam.window_hits
                    ? state === 'FIRE'
                      ? 'bg-critical'
                      : 'bg-warning'
                    : 'bg-dark-surface-container-highest border border-dark-outline'
                }`}
              />
            ))}
          </div>
        </div>
        <div className="flex flex-wrap gap-x-4 gap-y-1 font-mono tabular-nums">
          <span>Confidence {Math.round(cam.confidence * 100)}%</span>
          <span>
            {cam.auto_threshold ? 'Auto' : 'Manual'} threshold: fire {cam.effective_fire_threshold.toFixed(2)}, smoke{' '}
            {cam.effective_smoke_threshold.toFixed(2)}
          </span>
          <span className="text-dark-on-surface-variant">Last alert {cam.last_event ?? '—'}</span>
        </div>
      </div>

      <p role="status" className={notice ? 'px-3 py-1.5 text-[12px] text-dark-on-surface-variant' : 'sr-only'}>
        {notice}
      </p>
    </article>
  )
}
