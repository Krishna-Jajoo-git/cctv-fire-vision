import { useState } from 'react'
import App from './App'
import { Login } from './Login'

const USER_KEY = 'cfv.user'

/**
 * Top-level shell: shows the demo login or the dashboard.
 * Takes no inputs. Returns the login page or the dashboard.
 */
export default function Root() {
  // sessionStorage keeps you signed in across reloads, until the tab is closed.
  const [user, setUser] = useState(() => sessionStorage.getItem(USER_KEY))

  /** Remember the signed-in address. Input: email. Returns nothing. */
  function handleLogin(email: string) {
    sessionStorage.setItem(USER_KEY, email)
    setUser(email)
  }

  /** Forget the session and return to the login page. Returns nothing. */
  function handleSignOut() {
    sessionStorage.removeItem(USER_KEY)
    setUser(null)
  }

  // The dashboard is unmounted while signed out, so it neither polls nor sounds alarms.
  return user ? <App onSignOut={handleSignOut} /> : <Login onLogin={handleLogin} />
}
