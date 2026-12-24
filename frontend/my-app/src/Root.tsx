import { onIdTokenChanged } from 'firebase/auth'
import { useEffect, useState } from 'react'
import App from './App'
import { stopWebcams } from './browserCamera'
import { Demo } from './Demo'
import { auth, isFirebaseConfigured, signOutFirebase } from './firebase/firebaseConfig'
import { Home } from './Home'
import { About, Contact, HowItWorks, Privacy, Solutions, Terms } from './InfoPages'
import { Login, type Role } from './Login'
import { SiteLayout } from './SiteLayout'
import type { Route } from './siteLinks'

const USER_KEY = 'cfv.user'
const ROLE_KEY = 'cfv.role'

/** Every public route name, used to check what the address bar asks for. */
const ROUTES: ReadonlyArray<Route> = ['home', 'how-it-works', 'solutions', 'demo', 'about', 'contact', 'privacy', 'terms', 'login']

/**
 * Work out which public page the address bar asks for.
 * Input: the location hash, for example "#/demo". Returns: that route, or "home" for
 * an empty or unknown hash (including the dashboard's own tab hashes).
 */
function routeFromHash(hash: string): Route {
  const name = hash.replace(/^#\/?/, '').split(/[/?]/)[0]
  return (ROUTES as ReadonlyArray<string>).includes(name) && name !== 'home' ? (name as Route) : 'home'
}

/**
 * Top-level shell. Signed out: the public pages, one per address (`#/demo`, `#/about`, ...),
 * so each can be linked to and the Back button works. Signed in: the dashboard, which opens
 * the camera setup straight after sign-in. Takes no inputs. Returns the page for the current state.
 */
export default function Root() {
  // sessionStorage keeps you signed in across reloads, until the tab is closed.
  const [user, setUser] = useState(() => sessionStorage.getItem(USER_KEY))
  // Anything other than a stored "admin" is treated as a plain user.
  const [role, setRole] = useState<Role>(() => (sessionStorage.getItem(ROLE_KEY) === 'admin' ? 'admin' : 'user'))
  const [authToken, setAuthToken] = useState<string | null>(null)
  const [route, setRoute] = useState<Route>(() => routeFromHash(window.location.hash))
  // True only for the sign-in that just happened, so a reload does not reopen the setup.
  const [justSignedIn, setJustSignedIn] = useState(false)

  // Keep Firebase ID token fresh automatically when Firebase Auth is active.
  useEffect(() => {
    if (!isFirebaseConfigured || !auth) return
    return onIdTokenChanged(auth, async (fbUser) => {
      if (fbUser) {
        const token = await fbUser.getIdToken()
        setAuthToken(token)
        if (fbUser.email) {
          sessionStorage.setItem(USER_KEY, fbUser.email)
          setUser(fbUser.email)
        }
      } else {
        setAuthToken(null)
      }
    })
  }, [])

  // Follow the address bar, so links, Back and Forward all change the page.
  useEffect(() => {
    const onHash = () => setRoute(routeFromHash(window.location.hash))
    window.addEventListener('hashchange', onHash)
    return () => window.removeEventListener('hashchange', onHash)
  }, [])

  // Each page sets its own tab title, so browser history and bookmarks are readable.
  useEffect(() => {
    const titles: Record<Route, string> = {
      home: 'CCTV Fire Vision: early fire and smoke detection',
      'how-it-works': 'How it works | CCTV Fire Vision',
      solutions: 'Solutions | CCTV Fire Vision',
      demo: 'Demo | CCTV Fire Vision',
      about: 'About | CCTV Fire Vision',
      contact: 'Contact | CCTV Fire Vision',
      privacy: 'Privacy | CCTV Fire Vision',
      terms: 'Terms | CCTV Fire Vision',
      login: 'Login | CCTV Fire Vision',
    }
    if (!user) document.title = titles[route]
  }, [route, user])

  /** Remember the signed-in address, role, and optional JWT. */
  function handleLogin(email: string, newRole: Role, token?: string | null) {
    sessionStorage.setItem(USER_KEY, email)
    sessionStorage.setItem(ROLE_KEY, newRole)
    setUser(email)
    setRole(newRole)
    setAuthToken(token ?? null)
    setJustSignedIn(true)
    // Leave "#/login" behind so the dashboard starts on its own default tab.
    window.location.hash = ''
  }

  /** Forget the session and return to the homepage. Returns nothing. */
  function handleSignOut() {
    stopWebcams()
    void signOutFirebase()
    sessionStorage.removeItem(USER_KEY)
    sessionStorage.removeItem(ROLE_KEY)
    setUser(null)
    setAuthToken(null)
    setJustSignedIn(false)
    window.location.hash = '#/'
    setRoute('home')
  }

  // The dashboard is unmounted while signed out, so it neither polls nor sounds alarms.
  if (user) return <App onSignOut={handleSignOut} firstRun={justSignedIn} role={role} email={user} authToken={authToken} />

  return (
    <SiteLayout route={route}>
      {route === 'home' && <Home />}
      {route === 'how-it-works' && <HowItWorks />}
      {route === 'solutions' && <Solutions />}
      {route === 'demo' && <Demo />}
      {route === 'about' && <About />}
      {route === 'contact' && <Contact />}
      {route === 'privacy' && <Privacy />}
      {route === 'terms' && <Terms />}
      {route === 'login' && <Login onLogin={handleLogin} />}
    </SiteLayout>
  )
}
