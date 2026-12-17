/** Overview page of the console: headline numbers, status rings and recent incidents. */

export interface DashboardProps {
  cameras: number
  online: number
  alarming: number
  learning: number
  unacked: number
  incidents: ReadonlyArray<{ id: string; camera: string; kind: string; stage: number; confidence: number }>
  meanLatency: number
  detectorLive: boolean
  stale: boolean
  email: string
  role: string
  onOpenLive: () => void
  onOpenIncidents: () => void
}

const card = 'rounded-xl bg-dark-surface-container border border-dark-outline-variant p-5'

/**
 * A ring showing `value` out of `total`.
 * Inputs: the two counts and a caption. Returns: the figure.
 */
function Ring({ value, total, caption }: { value: number; total: number; caption: string }) {
  const share = total > 0 ? value / total : 0
  return (
    <figure className="flex flex-col items-center gap-2 m-0">
      <svg viewBox="0 0 36 36" className="w-32 h-32" role="img" aria-label={`${value} of ${total} ${caption}`}>
        <circle cx="18" cy="18" r="15.9" fill="none" strokeWidth="3" className="stroke-dark-surface-container-highest" />
        <circle
          cx="18" cy="18" r="15.9" fill="none" strokeWidth="3" pathLength={100}
          strokeDasharray={`${share * 100} 100`} transform="rotate(-90 18 18)" className="stroke-success"
        />
        <text x="18" y="21" textAnchor="middle" className="fill-dark-on-surface text-[9px] font-semibold">
          {value}/{total}
        </text>
      </svg>
      <figcaption className="text-[13px] text-dark-on-surface-variant">{caption}</figcaption>
    </figure>
  )
}

/** Render the overview from live counts. Inputs: DashboardProps. Returns: the page section. */
export function Dashboard(p: DashboardProps) {
  const metrics = [
    { icon: 'videocam', label: 'Cameras', value: String(p.cameras), note: `${p.online} online`, hot: false },
    { icon: 'local_fire_department', label: 'Active alerts', value: String(p.alarming), note: p.alarming ? 'Needs attention' : 'All clear', hot: p.alarming > 0 },
    { icon: 'warning', label: 'Unacknowledged', value: String(p.unacked), note: 'incidents', hot: false },
    { icon: 'speed', label: 'Inference', value: p.cameras ? `${p.meanLatency} ms` : '—', note: 'mean per frame', hot: false },
  ]
  return (
    <div className={`flex flex-col gap-6 ${p.stale ? 'opacity-60' : ''}`}>
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className="text-[11px] tracking-[0.25em] uppercase text-dark-tertiary">Live monitoring</p>
          <h2 className="font-headline text-3xl">Operations overview</h2>
        </div>
        {p.email && (
          <p className="rounded-xl bg-dark-surface-container border border-dark-outline-variant px-4 py-2.5 text-[13px]">
            {p.email} <span className="text-dark-on-surface-variant">· {p.role}</span>
          </p>
        )}
      </div>

      <section aria-label="Key figures" className="grid grid-cols-2 xl:grid-cols-4 gap-4">
        {metrics.map((m) => (
          <div key={m.label} className={`rounded-xl bg-dark-surface-container border p-5 ${m.hot ? 'border-critical' : 'border-dark-outline-variant'}`}>
            <p className="flex items-center gap-2 text-[14px] font-semibold">
              <span className="material-symbols-outlined text-[20px] text-dark-tertiary" aria-hidden="true">{m.icon}</span>
              {m.label}
            </p>
            <p className={`font-title text-4xl mt-3 tabular-nums ${m.hot ? 'text-critical' : ''}`}>{m.value}</p>
            <p className="text-[12px] text-dark-on-surface-variant mt-1">{m.note}</p>
          </div>
        ))}
      </section>

      <section aria-label="Status" className="grid md:grid-cols-3 gap-4">
        <div className={card}>
          <h3 className="font-title text-[15px] mb-4">Camera status</h3>
          <Ring value={p.online} total={p.cameras} caption="online" />
        </div>
        <div className={card}>
          <h3 className="font-title text-[15px] mb-4">Scene status</h3>
          <Ring value={p.cameras - p.alarming} total={p.cameras} caption={p.learning ? `clear · ${p.learning} learning` : 'clear'} />
        </div>
        <div className={card}>
          <h3 className="font-title text-[15px] mb-4">Detector</h3>
          <Ring value={p.detectorLive ? 1 : 0} total={1} caption={p.detectorLive ? 'model running' : 'detection off'} />
        </div>
      </section>

      <section className={card}>
        <div className="flex flex-wrap items-center justify-between gap-3 mb-3">
          <h3 className="font-title text-[15px]">Recent incidents</h3>
          <div className="flex gap-2">
            <button type="button" onClick={p.onOpenIncidents} className="px-3 py-1.5 rounded-lg bg-dark-surface-container-high text-[12px] font-semibold">All incidents</button>
            <button type="button" onClick={p.onOpenLive} className="px-3 py-1.5 rounded-lg bg-dark-tertiary-container text-dark-on-tertiary-container text-[12px] font-semibold">Open live view</button>
          </div>
        </div>
        {p.incidents.length === 0 ? (
          <p className="text-[13px] text-dark-on-surface-variant py-4">No incidents recorded.</p>
        ) : (
          <ul className="list-none m-0 p-0 divide-y divide-dark-outline-variant">
            {p.incidents.map((i) => (
              <li key={i.id} className="py-2.5 flex flex-wrap items-center gap-3 text-[13px]">
                <span className={`px-2 py-0.5 rounded text-[11px] font-semibold ${i.kind === 'FIRE' ? 'bg-critical text-on-critical' : 'bg-warning text-on-warning'}`}>{i.kind}</span>
                <span className="font-semibold">{i.camera}</span>
                <span className="text-dark-on-surface-variant">Stage {i.stage} · {Math.round(i.confidence * 100)}%</span>
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  )
}
