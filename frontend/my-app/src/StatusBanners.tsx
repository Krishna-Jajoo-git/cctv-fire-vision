export interface ActiveAlarm {
  id: string
  name: string
  kind: 'FIRE' | 'SMOKE'
  since: string | null
}

interface StatusBannersProps {
  alarms: ActiveAlarm[]
  /** True when the browser will not play the alarm, e.g. before any click. */
  soundOff: boolean
  /** Called to unlock audio and prove it plays. */
  onEnableSound: () => void
  /** True when no fresh camera data has arrived recently. */
  stale: boolean
  /** Clock time of the last successful update, or null if there never was one. */
  lastUpdate: string | null
  detectionOff: boolean
  /** Names of cameras that disappeared without the user disconnecting them. */
  lostCameras: string[]
  onDismissLost: () => void
  /** Names of cameras that stopped sending video and are being reconnected. */
  offlineCameras: string[]
  /** True when the server refused this sign-in. */
  signInRefused: boolean
  onViewCameras: () => void
}

const bannerClass = 'px-6 py-3 flex flex-wrap items-center justify-between gap-3 text-[14px] font-semibold'
const buttonClass = 'px-3 py-1.5 rounded border border-current text-[12px] font-semibold'

/**
 * Safety banners shown above every tab: active fire or smoke, lost data,
 * detection switched off, and cameras that stopped on their own.
 * Inputs: StatusBannersProps. Returns: the banner stack (empty when all is well).
 */
export function StatusBanners({
  alarms,
  soundOff,
  onEnableSound,
  stale,
  lastUpdate,
  detectionOff,
  lostCameras,
  onDismissLost,
  offlineCameras,
  signInRefused,
  onViewCameras,
}: StatusBannersProps) {
  return (
    // The live region stays mounted so screen readers announce banners as they appear.
    <div role="alert" className="sticky top-0 z-20">
      {alarms.map((a) => (
        <div
          key={a.id}
          className={`${bannerClass} ${a.kind === 'FIRE' ? 'bg-critical text-on-critical' : 'bg-warning text-on-warning'}`}
        >
          <span>
            {a.kind} detected on {a.name}
            {a.since ? ` at ${a.since}` : ''}
            {stale ? ' (last known)' : ''}
          </span>
          <button type="button" onClick={onViewCameras} className={buttonClass}>
            View cameras
          </button>
        </div>
      ))}

      {soundOff && alarms.length > 0 && (
        <div className={`${bannerClass} bg-critical text-on-critical`}>
          <span>Alarm sound is off, so this page is silent. Enable it to hear the alarm.</span>
          <button type="button" onClick={onEnableSound} className={buttonClass}>
            Enable sound
          </button>
        </div>
      )}

      {stale && (
        <div className={`${bannerClass} bg-warning text-on-warning`}>
          <span>
            Connection lost. This screen is not live
            {lastUpdate ? `; last update at ${lastUpdate}.` : '; no data received yet.'}
          </span>
        </div>
      )}

      {signInRefused && (
        <div className={`${bannerClass} bg-critical text-on-critical`}>
          <span>The server refused this sign-in, so nothing here is being updated. Sign out and use an approved account.</span>
        </div>
      )}

      {offlineCameras.length > 0 && (
        <div className={`${bannerClass} bg-warning text-on-warning`}>
          <span>Camera offline: {offlineCameras.join(', ')}. Not monitored; reconnecting.</span>
        </div>
      )}

      {detectionOff && (
        <div className={`${bannerClass} bg-warning text-on-warning`}>
          <span>Detection is OFF (mock mode). Fire and smoke will not be detected.</span>
        </div>
      )}

      {lostCameras.length > 0 && (
        <div className={`${bannerClass} bg-warning text-on-warning`}>
          <span>Camera stopped: {lostCameras.join(', ')}. It is no longer being monitored.</span>
          <button type="button" onClick={onDismissLost} className={buttonClass}>
            Dismiss
          </button>
        </div>
      )}
    </div>
  )
}
