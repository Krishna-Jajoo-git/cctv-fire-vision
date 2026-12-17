import { useEffect, useRef, useState } from 'react'
import { CtaBand, PageHero } from './SiteLayout'
import { btnPrimary, btnSecondary, href } from './siteLinks'

/** One recorded step from the real detector and alert logic, at `t` seconds into the clip. */
interface TimelineStep {
  t: number
  stage: number
  notify: boolean
  cls: string | null
  conf: number
}

interface Timeline {
  clip: string
  profile: string
  duration_sec: number
  steps: TimelineStep[]
}

interface DemoCamera {
  id: string
  /** Video under public/demo, or null when no clip has been added yet. */
  src: string | null
  /** True for the camera whose clip carries the recorded fire timeline. */
  fire?: boolean
}

// Five slots for one station. Drop more .mp4 files into public/demo and set `src`.
const CAMERAS: DemoCamera[] = [
  { id: 'CAM-01', src: '/demo/cam-normal-1.mp4' },
  { id: 'CAM-02', src: '/demo/cam-normal-2.mp4' },
  { id: 'CAM-03', src: '/demo/cam-fire.mp4', fire: true },
  { id: 'CAM-04', src: '/demo/cam-normal-3.mp4' },
  { id: 'CAM-05', src: '/demo/cam-normal-4.mp4' },
]

const STAGE_TEXT = ['Clear', 'Stage 1: fire confirmed', 'Stage 2: it has grown', 'Stage 3: still growing']

/**
 * Demo of a five-camera station built from recorded test clips. Four tiles stay
 * clear; on the fire camera the stage rises and a phone alert is shown at the
 * moments the real detector and alert logic raised them on that clip.
 * Takes no inputs. Returns: the demo page content (the site frame is added by SiteLayout).
 */
export function Demo() {
  const [timeline, setTimeline] = useState<Timeline | null>(null)
  const [time, setTime] = useState(0) // seconds into the fire clip
  const [playing, setPlaying] = useState(true)
  const [missing, setMissing] = useState<Record<string, boolean>>({})
  const videoRefs = useRef<Record<string, HTMLVideoElement | null>>({})

  useEffect(() => {
    let cancelled = false
    fetch('/demo/timeline.json')
      .then((r) => (r.ok ? (r.json() as Promise<Timeline>) : null))
      .then((t) => {
        if (!cancelled && t) setTimeline(t)
      })
      .catch(() => undefined)
    return () => {
      cancelled = true
    }
  }, [])

  // Pause or resume every clip together so the tiles stay in step.
  useEffect(() => {
    for (const video of Object.values(videoRefs.current)) {
      if (!video) continue
      if (playing) void video.play().catch(() => undefined)
      else video.pause()
    }
  }, [playing])

  const steps = timeline?.steps ?? []
  // The stage now is the last recorded step at or before the playhead.
  const current = steps.filter((s) => s.t <= time).at(-1)
  const stage = current?.stage ?? 0
  const alarms = steps.filter((s) => s.notify && s.t <= time)

  return (
    <>
      <PageHero
        eyebrow="Demo station"
        title="Five cameras, one station, one fire."
        intro="Recorded clips replayed as the cameras of one station. Four stay clear. On CAM-03 the stage rises and a phone alert appears at the moments the real detector raised them."
      >
        <div className="flex flex-wrap gap-3 pt-2">
          <button type="button" onClick={() => setPlaying((p) => !p)} aria-pressed={!playing} className={btnSecondary}>
            {playing ? 'Pause demo' : 'Play demo'}
          </button>
          <a href={href('login')} className={btnPrimary}>
            Log in to connect your own
          </a>
        </div>
      </PageHero>

      <div className="px-4 lg:px-8 py-10 flex flex-col gap-5 max-w-6xl mx-auto">
        <p className="text-[13px] text-dark-on-surface-variant max-w-3xl">
          Recorded test clips from a public fire dataset, replayed as five cameras of one station. Nothing here
          is a live feed. CAM-01, 02, 04 and 05 are different views and moments cut from two indoor lab
          recordings with no fire. On the fire camera, the stages and alerts are the recorded output of the real
          detector and alert logic on that clip (standard settings). Forest fire video:{' '}
          <a href="https://commons.wikimedia.org/wiki/File:Mountain_Forest_Fire_in_Pauri_Garhwal_District.webm">
            RachnaChaudhary1, CC BY-SA 4.0
          </a>
          , resized and looped.
        </p>

        {stage > 0 && (
          <div role="alert" className="flex flex-wrap items-center gap-3 bg-critical text-on-critical px-4 py-3 rounded-lg">
            <span className="material-symbols-outlined" aria-hidden="true">local_fire_department</span>
            <strong className="text-[14px]">CAM-03: {STAGE_TEXT[Math.min(stage, 3)]}</strong>
          </div>
        )}

        <div className="grid gap-5 lg:grid-cols-[1fr_20rem] items-start">
          <section aria-label="Station cameras" className="grid gap-4 grid-cols-1 sm:grid-cols-2 xl:grid-cols-3">
            {CAMERAS.map((cam) => {
              const alarming = cam.fire && stage > 0
              const hasClip = cam.src !== null && !missing[cam.id]
              return (
                <article
                  key={cam.id}
                  className={`rounded-xl bg-dark-surface-container border overflow-hidden ${
                    alarming ? 'border-critical' : 'border-dark-outline-variant'
                  }`}
                >
                  <div className="relative aspect-video bg-dark-surface-container-lowest">
                    {hasClip ? (
                      <video
                        ref={(el) => {
                          videoRefs.current[cam.id] = el
                        }}
                        src={cam.src ?? undefined}
                        muted
                        loop
                        autoPlay
                        playsInline
                        onError={() => setMissing((m) => ({ ...m, [cam.id]: true }))}
                        onTimeUpdate={cam.fire ? (e) => setTime(e.currentTarget.currentTime) : undefined}
                        aria-label={`${cam.id} recorded clip`}
                        className="w-full h-full object-cover block"
                      />
                    ) : (
                      <p className="absolute inset-0 flex items-center justify-center px-4 text-center text-[12px] text-dark-on-surface-variant">
                        No clip added yet for this slot
                      </p>
                    )}
                    <span className="absolute top-2 left-2 px-2 py-1 bg-dark-surface-container-lowest/80 font-mono text-[11px]">
                      {cam.id}
                    </span>
                  </div>
                  <div className="px-3 py-2.5 flex items-center justify-between text-[12px]">
                    <span className="text-dark-on-surface-variant">{hasClip ? 'Recorded clip' : 'Empty slot'}</span>
                    {alarming ? (
                      <span className="px-2 py-0.5 rounded bg-critical text-on-critical font-mono font-semibold">Stage {stage}</span>
                    ) : (
                      <span className="px-2 py-0.5 rounded bg-success/20 text-success border border-success/40 font-mono font-semibold">Clear</span>
                    )}
                  </div>
                </article>
              )
            })}
          </section>

          <aside aria-label="Phone alerts" className="rounded-xl bg-dark-surface-container border border-dark-outline-variant p-4 flex flex-col gap-3">
            <h2 className="font-headline text-[15px] font-semibold flex items-center gap-2">
              <span className="material-symbols-outlined text-[18px]" aria-hidden="true">smartphone</span>
              Alerts sent to the phone
            </h2>
            {alarms.length === 0 ? (
              <p className="text-[13px] text-dark-on-surface-variant">No alerts yet. Watch CAM-03.</p>
            ) : (
              <ul className="flex flex-col gap-2">
                {alarms
                  .slice()
                  .reverse()
                  .map((a) => (
                    <li key={a.t} className="border border-critical rounded-lg p-3 text-[13px]">
                      <p className="font-semibold">CAM-03 · Stage {a.stage}</p>
                      <p className="text-dark-on-surface-variant">
                        {a.cls === 'fire' ? 'Fire' : 'Smoke'} at {a.t.toFixed(1)} s, confidence {Math.round(a.conf * 100)}%
                      </p>
                    </li>
                  ))}
              </ul>
            )}
            <p className="text-[12px] text-dark-on-surface-variant">
              Each time the fire grows, the stage goes up and a new alert is sent.
            </p>
          </aside>
        </div>
      </div>
      <CtaBand title="Ready to connect a camera of your own?" text="Log in, answer four questions about where it is, and watch it in the dashboard." />
    </>
  )
}
