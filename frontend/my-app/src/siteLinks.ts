/** Every page a signed-out visitor can open. The address bar shows it as `#/<route>`. */
export type Route =
  | 'home'
  | 'how-it-works'
  | 'solutions'
  | 'demo'
  | 'about'
  | 'contact'
  | 'privacy'
  | 'terms'
  | 'login'

/**
 * Address of a page. Input: the route. Returns: the hash link for it ("#/" is the homepage).
 * Hash links keep every page deep-linkable and the Back button working without a server rule.
 */
export function href(route: Route): string {
  return route === 'home' ? '#/' : `#/${route}`
}

/** Shared button looks, so every call to action matches. Each is at least 44px tall. */
export const btnPrimary =
  'inline-flex items-center justify-center min-h-11 px-5 rounded-lg bg-dark-tertiary-container text-dark-on-tertiary-container text-[15px] font-semibold hover:opacity-90 transition-opacity'
export const btnSecondary =
  'inline-flex items-center justify-center min-h-11 px-5 rounded-lg border border-dark-outline text-dark-on-surface text-[15px] font-semibold hover:bg-dark-surface-container transition-colors'
