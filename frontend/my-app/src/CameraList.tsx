import { useState } from 'react'
import type { CameraView } from './CameraCard'

interface CameraListProps {
  cameras: ReadonlyArray<CameraView & { alarm_due: boolean }>
  /** The camera shown on its own, or null for all of them. */
  focused: string | null
  onFocus: (streamId: string | null) => void
}

const row = 'w-full flex items-center gap-2.5 px-3 py-2 rounded-lg text-left text-[13px]'

/**
 * Searchable side list of cameras; choosing one shows it on its own.
 * Inputs: CameraListProps. Returns: the panel element.
 */
export function CameraList({ cameras, focused, onFocus }: CameraListProps) {
  const [query, setQuery] = useState('')
  const shown = cameras.filter((c) => `${c.name} ${c.stream_id}`.toLowerCase().includes(query.trim().toLowerCase()))
  return (
    <aside aria-label="Camera list" className="w-full md:w-60 shrink-0 border-b md:border-b-0 md:border-r border-dark-outline-variant p-3 flex flex-col gap-2">
      <input
        type="search"
        value={query}
        onChange={(e) => setQuery(e.target.value)}
        placeholder="Search cameras"
        aria-label="Search cameras"
        className="w-full rounded-lg bg-dark-surface-container border border-dark-outline-variant px-3 py-2 text-[13px]"
      />
      <button type="button" onClick={() => onFocus(null)} aria-pressed={focused === null} className={`${row} font-semibold ${focused === null ? 'bg-dark-surface-container-high text-dark-tertiary' : ''}`}>
        All cameras ({cameras.length})
      </button>
      {shown.map((c) => (
        <button key={c.stream_id} type="button" onClick={() => onFocus(c.stream_id)} aria-pressed={focused === c.stream_id} className={`${row} ${focused === c.stream_id ? 'bg-dark-surface-container-high' : 'hover:bg-dark-surface-container'}`}>
          <span className={`w-2 h-2 rounded-full shrink-0 ${c.alarm_due ? 'bg-critical' : c.status === 'LIVE' ? 'bg-success' : 'bg-dark-outline'}`} aria-hidden="true" />
          <span className="truncate">{c.name}</span>
          <span className="sr-only">{c.alarm_due ? 'alerting' : c.status}</span>
        </button>
      ))}
    </aside>
  )
}
