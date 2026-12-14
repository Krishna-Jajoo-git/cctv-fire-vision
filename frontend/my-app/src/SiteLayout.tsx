import { useEffect, useRef, useState, type ReactNode } from 'react'
import { Logo } from './Logo'
import { btnPrimary, href, type Route } from './siteLinks'

/** Main navigation, in the order shown in the header. */
const NAV: ReadonlyArray<{ route: Route; label: string }> = [
  { route: 'how-it-works', label: 'How it works' },
  { route: 'solutions', label: 'Solutions' },
  { route: 'demo', label: 'Demo' },
  { route: 'about', label: 'About' },
  { route: 'contact', label: 'Contact' },
]

interface SiteLayoutProps {
  /** The page being shown, so its nav link is marked as current. */
  route: Route
  children: ReactNode
}

/**
 * Frame shared by every public page: skip link, header with navigation and Login,
 * the page itself, and a footer. After a page change it scrolls to the top and
 * moves focus to the main area, so keyboard and screen-reader users start at the content.
 * Inputs: SiteLayoutProps. Returns: the page frame element.
 */
export function SiteLayout({ route, children }: SiteLayoutProps) {
  const [menuOpen, setMenuOpen] = useState(false)
  const mainRef = useRef<HTMLElement>(null)
  const firstRender = useRef(true)

  useEffect(() => {
    // Skip the first render: focusing <main> on load would hide the skip link.
    if (firstRender.current) {
      firstRender.current = false
      return
    }
    window.scrollTo(0, 0)
    mainRef.current?.focus({ preventScroll: true })
  }, [route])

  return (
    <div className="min-h-dvh flex flex-col bg-dark-surface text-dark-on-surface font-body">
      <a
        href="#main"
        className="skip-link"
        onClick={(e) => {
          // A real "#main" link would replace the page address; focus the area instead.
          e.preventDefault()
          mainRef.current?.focus()
        }}
      >
        Skip to main content
      </a>

      <header className="sticky top-0 z-40 bg-dark-surface border-b border-dark-outline-variant">
        <div className="max-w-6xl mx-auto flex items-center justify-between gap-4 px-4 lg:px-8 h-16">
          <a href={href('home')} className="flex items-center gap-2.5 min-h-11" aria-label="CCTV Fire Vision, home">
            <Logo size={34} />
            <span className="font-title text-[17px] font-semibold">CCTV Fire Vision</span>
          </a>

          <nav aria-label="Primary" className="hidden lg:flex items-center gap-1">
            {NAV.map((item) => (
              <a
                key={item.route}
                href={href(item.route)}
                aria-current={route === item.route ? 'page' : undefined}
                className={`inline-flex items-center min-h-11 px-3.5 rounded-lg text-[15px] font-medium transition-colors ${
                  route === item.route
                    ? 'text-dark-tertiary bg-dark-surface-container'
                    : 'text-dark-on-surface-variant hover:text-dark-on-surface hover:bg-dark-surface-container'
                }`}
              >
                {item.label}
              </a>
            ))}
          </nav>

          <div className="flex items-center gap-2">
            <a href={href('login')} className={btnPrimary}>
              Login
            </a>
            <button
              type="button"
              className="lg:hidden inline-flex items-center justify-center w-11 h-11 rounded-lg border border-dark-outline-variant"
              aria-expanded={menuOpen}
              aria-controls="mobile-menu"
              aria-label={menuOpen ? 'Close menu' : 'Open menu'}
              onClick={() => setMenuOpen((o) => !o)}
            >
              <span className="material-symbols-outlined" aria-hidden="true">
                {menuOpen ? 'close' : 'menu'}
              </span>
            </button>
          </div>
        </div>

        {menuOpen && (
          <nav id="mobile-menu" aria-label="Primary mobile" className="lg:hidden border-t border-dark-outline-variant px-4 py-3 flex flex-col">
            {NAV.map((item) => (
              <a
                key={item.route}
                href={href(item.route)}
                onClick={() => setMenuOpen(false)}
                aria-current={route === item.route ? 'page' : undefined}
                className={`flex items-center min-h-12 px-2 text-[16px] font-medium border-b border-dark-outline-variant last:border-b-0 ${
                  route === item.route ? 'text-dark-tertiary' : ''
                }`}
              >
                {item.label}
              </a>
            ))}
          </nav>
        )}
      </header>

      <main id="main" ref={mainRef} tabIndex={-1} className="flex-1 outline-none">
        {children}
      </main>

      <footer className="border-t border-dark-outline-variant bg-dark-surface-container-low">
        <div className="max-w-6xl mx-auto px-4 lg:px-8 py-12 grid gap-10 sm:grid-cols-2 lg:grid-cols-[1.4fr_1fr_1fr_1fr]">
          <div className="flex flex-col gap-3 max-w-xs">
            <a href={href('home')} className="flex items-center gap-2.5" aria-label="CCTV Fire Vision, home">
              <Logo size={32} />
              <span className="font-title text-[16px] font-semibold">CCTV Fire Vision</span>
            </a>
            <p className="text-[14px] text-dark-on-surface-variant">
              Early fire and smoke detection from the cameras you already have.
            </p>
          </div>
          <FooterColumn
            title="Product"
            links={[
              { route: 'how-it-works', label: 'How it works' },
              { route: 'solutions', label: 'Solutions' },
              { route: 'demo', label: 'Demo' },
            ]}
          />
          <FooterColumn
            title="Company"
            links={[
              { route: 'about', label: 'About' },
              { route: 'contact', label: 'Contact' },
              { route: 'login', label: 'Login' },
            ]}
          />
          <FooterColumn
            title="Legal"
            links={[
              { route: 'privacy', label: 'Privacy' },
              { route: 'terms', label: 'Terms' },
            ]}
          />
        </div>
        <div className="border-t border-dark-outline-variant">
          <p className="max-w-6xl mx-auto px-4 lg:px-8 py-5 text-[13px] text-dark-on-surface-variant">
            A prototype. It supplements certified fire detectors and alarms and does not replace them. ©{' '}
            {new Date().getFullYear()} CCTV Fire Vision.
          </p>
        </div>
      </footer>
    </div>
  )
}

/**
 * One footer link column. Inputs: a heading and its links. Returns: the column element.
 */
function FooterColumn({ title, links }: { title: string; links: ReadonlyArray<{ route: Route; label: string }> }) {
  return (
    <nav aria-label={title}>
      <h2 className="text-[13px] font-semibold uppercase tracking-[0.12em] text-dark-on-surface-variant mb-3">{title}</h2>
      <ul className="flex flex-col">
        {links.map((l) => (
          <li key={l.route}>
            <a href={href(l.route)} className="inline-flex items-center min-h-11 text-[15px] hover:text-dark-tertiary">
              {l.label}
            </a>
          </li>
        ))}
      </ul>
    </nav>
  )
}

interface SectionProps {
  /** Small numbered label above the heading, for example "02 / How it works". */
  eyebrow?: string
  title?: string
  intro?: string
  /** Grey band instead of white, to separate neighbouring sections. */
  tinted?: boolean
  id?: string
  children?: ReactNode
}

/**
 * A page section with the numbered eyebrow, heading and intro used across the site.
 * Inputs: SectionProps. Returns: the section element.
 */
export function Section({ eyebrow, title, intro, tinted = false, id, children }: SectionProps) {
  const headingId = id ? `${id}-heading` : undefined
  return (
    <section id={id} aria-labelledby={title ? headingId : undefined} className={tinted ? 'bg-dark-surface-container-low' : ''}>
      <div className="max-w-6xl mx-auto px-4 lg:px-8 py-14 lg:py-20 flex flex-col gap-8">
        {(eyebrow || title || intro) && (
          <header className="flex flex-col gap-3 max-w-3xl">
            {eyebrow && <Eyebrow>{eyebrow}</Eyebrow>}
            {title && (
              <h2 id={headingId} className="font-headline text-3xl lg:text-4xl leading-tight">
                {title}
              </h2>
            )}
            {intro && <p className="text-[17px] text-dark-on-surface-variant">{intro}</p>}
          </header>
        )}
        {children}
      </div>
    </section>
  )
}

/** Small numbered label. Input: its text. Returns: the label element. */
export function Eyebrow({ children }: { children: ReactNode }) {
  return <p className="text-[13px] font-medium uppercase tracking-[0.14em] text-dark-tertiary">{children}</p>
}

interface PageHeroProps {
  eyebrow: string
  title: string
  intro: string
  children?: ReactNode
}

/**
 * Top block of an inner page: eyebrow, the page's single h1, and a short intro.
 * Inputs: PageHeroProps. Returns: the hero element.
 */
export function PageHero({ eyebrow, title, intro, children }: PageHeroProps) {
  return (
    <div className="border-b border-dark-outline-variant bg-dark-surface-container-low">
      <div className="max-w-6xl mx-auto px-4 lg:px-8 py-14 lg:py-20 flex flex-col gap-4">
        <Eyebrow>{eyebrow}</Eyebrow>
        <h1 className="font-display text-4xl lg:text-5xl leading-tight max-w-3xl">{title}</h1>
        <p className="text-[18px] text-dark-on-surface-variant max-w-2xl">{intro}</p>
        {children}
      </div>
    </div>
  )
}

/**
 * Full-width closing call to action, in navy, used at the foot of every main page.
 * Inputs: optional heading and text. Returns: the band element.
 */
export function CtaBand({
  title = 'See it on a station of five cameras.',
  text = 'Watch recorded clips run through the real detector, or log in and connect a camera of your own.',
}: {
  title?: string
  text?: string
}) {
  return (
    <section aria-labelledby="cta-heading" className="bg-dark-on-surface text-dark-surface">
      <div className="max-w-6xl mx-auto px-4 lg:px-8 py-14 lg:py-16 flex flex-col lg:flex-row lg:items-center lg:justify-between gap-6">
        <div className="flex flex-col gap-2 max-w-2xl">
          <h2 id="cta-heading" className="font-headline text-3xl leading-tight">
            {title}
          </h2>
          <p className="text-[16px] opacity-80">{text}</p>
        </div>
        <div className="flex flex-wrap gap-3">
          <a
            href={href('demo')}
            className="inline-flex items-center justify-center min-h-11 px-5 rounded-lg bg-dark-surface text-dark-on-surface text-[15px] font-semibold hover:opacity-90"
          >
            Watch the demo
          </a>
          <a
            href={href('login')}
            className="inline-flex items-center justify-center min-h-11 px-5 rounded-lg border border-dark-surface/50 text-dark-surface text-[15px] font-semibold hover:bg-dark-surface/10"
          >
            Log in
          </a>
        </div>
      </div>
    </section>
  )
}
