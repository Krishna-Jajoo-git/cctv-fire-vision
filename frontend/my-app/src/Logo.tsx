interface LogoProps {
  /** Width and height in pixels. */
  size?: number
  /** Accessible name. Leave empty when the product name is written next to the mark. */
  title?: string
}

/**
 * The CCTV Fire Vision mark: a camera lens ring with a flame inside, on a dark tile.
 * Inputs: LogoProps. Returns: an inline SVG (it scales without blurring and needs no extra request).
 * The same drawing is saved as public/favicon.svg for the browser tab.
 */
export function Logo({ size = 36, title = '' }: LogoProps) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 64 64"
      role={title ? 'img' : undefined}
      aria-label={title || undefined}
      aria-hidden={title ? undefined : true}
      className="shrink-0"
    >
      <defs>
        <linearGradient id="cfv-flame" x1="32" y1="9" x2="32" y2="48" gradientUnits="userSpaceOnUse">
          <stop offset="0" stopColor="#FDBA74" />
          <stop offset="0.55" stopColor="#F97316" />
          <stop offset="1" stopColor="#DC2626" />
        </linearGradient>
      </defs>
      <rect width="64" height="64" rx="12" fill="#0B1324" />
      {/* Lens ring, with a gap at the top where the flame tip breaks out of it. */}
      <path
        d="M26.5 10.9 A22 22 0 1 0 37.5 10.9"
        fill="none"
        stroke="#7DD3FC"
        strokeWidth="3.5"
        strokeLinecap="round"
      />
      {/* Flame. */}
      <path
        d="M32 9 C34 19 43 24 43 35 C43 42.5 38 47.5 32 47.5 C26 47.5 21 42.5 21 35 C21 29.5 24 27 25.5 23 C27.5 26 29 27 30.5 27 C30.5 20 30 14 32 9 Z"
        fill="url(#cfv-flame)"
      />
      {/* Hot core. */}
      <path
        d="M32 29 C33 33 37 35 37 39.5 C37 43 34.8 45 32 45 C29.2 45 27 43 27 39.5 C27 36.5 30 34 32 29 Z"
        fill="#FEF3C7"
        opacity="0.9"
      />
    </svg>
  )
}
