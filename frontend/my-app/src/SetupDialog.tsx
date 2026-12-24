import { useEffect, useState } from 'react'
import { BROWSER_SOURCE, openWebcam, sendWebcam } from './browserCamera'
import { PLACE_GROUPS } from './places'

/**
 * Places a camera can watch, grouped by how likely and how costly a fire is there
 * (see places.ts). Each entry is [key the backend maps to a preset, label, usual
 * setting, hint]; "Other" uses the balanced settings.
 */
const PLACES: ReadonlyArray<readonly [string, string, 'indoor' | 'outdoor', string | undefined]> = [
  ...PLACE_GROUPS.map(
    (g) => [g.key, g.name, g.environment, `${g.examples}. ${g.risk}.`] as const,
  ),
  ['other', 'Other', 'indoor', undefined],
]

const SOURCE_PRESETS = [
  { label: "This device's webcam", value: BROWSER_SOURCE },
  { label: 'USB camera on the server', value: '0' },
  { label: 'Phone over Wi-Fi', value: 'http://192.168.1.25:8080/video' },
  { label: 'RTSP camera', value: 'rtsp://192.168.1.50:554/stream1' },
  { label: 'Video file', value: 'outputs/demo.mp4' },
]

interface CameraAnswers {
  place: string
  environment: 'indoor' | 'outdoor'
  routine: 'none' | 'flame' | 'smoke' | 'both'
  sensitivity: 'low' | 'normal' | 'high'
}

interface SetupDialogProps {
  /** Base URL of the backend API. */
  apiBase: string
  authToken?: string | null
  /** True right after sign-in, when no camera has been added yet. */
  firstRun: boolean
  /** Called after the camera connected, so the caller can refresh its list. */
  onConnected: () => Promise<void> | void
  /** Called when the dialog should close. */
  onClose: () => void
}

const inputClass =
  'w-full rounded-lg bg-dark-surface-container-lowest border border-dark-outline-variant px-3 py-2.5 text-[14px] text-dark-on-surface'

interface ChoiceProps<T extends string> {
  legend: string
  name: string
  value: T
  options: ReadonlyArray<{ value: T; label: string; hint?: string }>
  onChange: (value: T) => void
}

/**
 * One closed-choice question shown as a radio group.
 * Inputs: ChoiceProps. Returns: a fieldset element.
 */
function Choice<T extends string>({ legend, name, value, options, onChange }: ChoiceProps<T>) {
  return (
    <fieldset className="flex flex-col gap-2">
      <legend className="text-[14px] font-semibold mb-1">{legend}</legend>
      {options.map((opt) => (
        <label
          key={opt.value}
          className={`flex items-start gap-2.5 rounded-lg border px-3 py-2.5 min-h-11 text-[13px] cursor-pointer focus-within:ring-2 focus-within:ring-dark-tertiary ${
            value === opt.value
              ? 'border-dark-tertiary bg-dark-surface-container-high'
              : 'border-dark-outline-variant'
          }`}
        >
          <input
            type="radio"
            name={name}
            value={opt.value}
            checked={value === opt.value}
            onChange={() => onChange(opt.value)}
            className="mt-0.5"
          />
          <span>
            <span className="font-semibold">{opt.label}</span>
            {opt.hint && <span className="block text-dark-on-surface-variant">{opt.hint}</span>}
          </span>
        </label>
      ))}
    </fieldset>
  )
}

/**
 * Add-device dialog: connect one camera and answer the setup questions about
 * the place it watches. The answers tune the observation time, the thresholds
 * and when phone alarms go out; they never switch detection off.
 * Inputs: SetupDialogProps. Returns: the dialog element.
 */
export function SetupDialog({ apiBase, authToken = null, firstRun, onConnected, onClose }: SetupDialogProps) {
  const [source, setSource] = useState('')
  const [name, setName] = useState('')
  const [answers, setAnswers] = useState<CameraAnswers>({
    place: 'home',
    environment: 'indoor',
    routine: 'none',
    sensitivity: 'normal',
  })
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  // Escape closes the dialog, as people expect from one.
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose()
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [onClose])

  /** Update one answer. Inputs: the field and its new value. Returns nothing. */
  function setAnswer<K extends keyof CameraAnswers>(key: K, value: CameraAnswers[K]) {
    setAnswers((prev) => ({ ...prev, [key]: value }))
  }

  /** Send the camera and its answers to the backend. Input: the submit event. Returns nothing. */
  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault()
    if (!source.trim()) {
      setError('Enter a camera number, a video address or a video file path.')
      return
    }
    setError(null)
    setBusy(true)
    let media: MediaStream | null = null
    try {
      if (source.trim() === BROWSER_SOURCE) {
        try {
          media = await openWebcam()
        } catch (err) {
          setError((err as Error).message)
          return
        }
      }
      // Each browser camera gets its own source, so two people never share one.
      const sent = media ? `${BROWSER_SOURCE}:${Math.random().toString(36).slice(2, 10)}` : source.trim()
      const headers: Record<string, string> = { 'Content-Type': 'application/json' }
      if (authToken) headers.Authorization = `Bearer ${authToken}`
      const res = await fetch(`${apiBase}/api/v1/streams/connect`, {
        method: 'POST',
        headers,
        body: JSON.stringify({ source: sent, name: name.trim() || undefined, answers }),
      })
      if (!res.ok) {
        // A rejected answer comes back as a list; a camera that will not open as a string.
        const body = (await res.json().catch(() => ({}))) as { detail?: unknown }
        setError(typeof body.detail === 'string' ? body.detail : 'The camera could not be added.')
        return
      }
      if (media) {
        const info = (await res.json()) as { video_url: string }
        sendWebcam(apiBase, info.video_url, media, authToken)
        media = null // now owned by sendWebcam
      }
      await onConnected()
      onClose()
    } catch {
      setError(`Cannot reach the backend at ${apiBase}.`)
    } finally {
      media?.getTracks().forEach((t) => t.stop()) // the camera did not connect
      setBusy(false)
    }
  }

  return (
    <div className="fixed inset-0 z-50 overflow-y-auto bg-dark-on-surface/60 p-3 sm:p-6">
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby="setup-title"
        className="mx-auto w-full max-w-xl rounded-xl bg-dark-surface shadow-card border border-dark-outline-variant p-5 flex flex-col gap-5"
      >
        <header>
          <h2 id="setup-title" className="font-headline text-xl font-semibold">
            {firstRun ? 'Connect your first camera' : 'Add a device'}
          </h2>
          <p className="text-[13px] text-dark-on-surface-variant mt-1">
            Your answers tune how long the system watches and how readily it alarms for this
            place. Detection is never switched off: a fire that grows always raises an alarm.
          </p>
          <p className="text-[13px] text-dark-on-surface-variant mt-2">
            After you connect, the camera first spends about 20 seconds learning what the place
            normally looks like. A still wall, lamp or reflection it keeps mistaking for smoke is
            remembered and ignored. Fire, and smoke that moves or grows, are never ignored.
          </p>
        </header>

        <form onSubmit={handleSubmit} noValidate className="flex flex-col gap-5">
          <section className="flex flex-col gap-2">
            <label htmlFor="setup-source" className="text-[14px] font-semibold">
              Camera
            </label>
            <input
              id="setup-source"
              autoFocus
              value={source}
              onChange={(e) => setSource(e.target.value)}
              placeholder="0, rtsp://…, http://phone-ip:8080/video or a video file"
              className={`${inputClass} font-mono`}
            />
            <div className="flex flex-wrap gap-1.5">
              {SOURCE_PRESETS.map((p) => (
                <button
                  key={p.label}
                  type="button"
                  onClick={() => setSource(p.value)}
                  className="px-2.5 py-1 rounded bg-dark-surface-container-high text-[12px] text-dark-on-surface-variant hover:text-dark-on-surface"
                >
                  {p.label}
                </button>
              ))}
            </div>
            <input
              aria-label="Camera name (optional)"
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="Name, for example Loading bay (optional)"
              className={inputClass}
            />
          </section>

          <Choice
            legend="Where is this camera?"
            name="place"
            value={answers.place}
            options={PLACES.map(([value, label, , hint]) => ({ value, label, hint }))}
            onChange={(place) => {
              // Picking a place also pre-fills indoors/outdoors, which can still be changed.
              const picked = PLACES.find(([value]) => value === place)
              setAnswers((a) => ({ ...a, place, environment: picked ? picked[2] : a.environment }))
            }}
          />

          <Choice
            legend="Is it indoors or outdoors?"
            name="environment"
            value={answers.environment}
            onChange={(v) => setAnswer('environment', v)}
            options={[
              { value: 'indoor', label: 'Indoors' },
              { value: 'outdoor', label: 'Outdoors', hint: 'Sunlight, fog and dust make the system wait longer.' },
            ]}
          />

          <Choice
            legend="Is fire or smoke part of normal work here?"
            name="routine"
            value={answers.routine}
            onChange={(v) => setAnswer('routine', v)}
            options={[
              { value: 'none', label: 'No', hint: 'Any fire or smoke is unusual.' },
              { value: 'flame', label: 'Flame is normal', hint: 'Cooking, welding, a bonfire. Alarm once it has clearly grown.' },
              { value: 'smoke', label: 'Smoke is normal', hint: 'Vehicles, cooking, people smoking. Alarm once it has clearly grown.' },
              { value: 'both', label: 'Both are normal' },
            ]}
          />

          <Choice
            legend="How sensitive should detection be?"
            name="sensitivity"
            value={answers.sensitivity}
            onChange={(v) => setAnswer('sensitivity', v)}
            options={[
              { value: 'high', label: 'High', hint: 'Alarm on small, early signs. Expect more false alarms.' },
              { value: 'normal', label: 'Normal' },
              { value: 'low', label: 'Low', hint: 'Wait for clearer evidence. Fewer false alarms, later warning.' },
            ]}
          />

          {error && (
            <p role="alert" className="text-[13px] text-critical">
              {error}
            </p>
          )}

          <div className="flex flex-wrap justify-end gap-2">
            <button
              type="button"
              onClick={onClose}
              className="min-h-11 px-4 rounded-lg border border-dark-outline-variant text-[14px] font-semibold"
            >
              {firstRun ? 'Skip for now' : 'Cancel'}
            </button>
            <button
              type="submit"
              disabled={busy}
              className="min-h-11 px-5 rounded-lg bg-dark-tertiary-container text-dark-on-tertiary-container text-[14px] font-semibold hover:opacity-90 disabled:opacity-60"
            >
              {busy ? 'Connecting…' : 'Connect camera'}
            </button>
          </div>
        </form>

        <p className="text-[12px] text-dark-on-surface-variant">
          The settings behind these answers are starting values that have not been validated on
          real sites yet.
        </p>
      </div>
    </div>
  )
}
