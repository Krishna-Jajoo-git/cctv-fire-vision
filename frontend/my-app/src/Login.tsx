import { useState } from 'react'
import { isFirebaseConfigured, signInWithFirebase, signInWithGoogle } from './firebase/firebaseConfig'
import { Logo } from './Logo'
import { SignUp } from './SignUp'

/** Access level of a signed-in person. Admin can do everything; user can watch and add cameras. */
export type Role = 'admin' | 'user'

/** The one demo admin account. Placeholder credentials, not real authentication. */
const ADMIN_EMAIL = 'admin@gmail.com'
const ADMIN_PASSWORD = 'admin'

interface LoginProps {
  /** Called with the email, role, and optional Firebase ID token once signed in. */
  onLogin: (email: string, role: Role, token?: string | null) => void
}

const GMAIL_PATTERN = /^[^\s@]+@gmail\.com$/i

const inputClass =
  'w-full min-h-11 rounded-lg bg-dark-surface border border-dark-outline px-3 py-2.5 text-[16px] text-dark-on-surface'

/**
 * Demo sign-in screen: accepts any @gmail.com address with any non-empty password.
 * This is NOT authentication; the password is never checked, stored or sent.
 * Inputs: LoginProps. Returns: the login page element.
 */
export function Login({ onLogin }: LoginProps) {
  const [signingUp, setSigningUp] = useState(false)
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [showPassword, setShowPassword] = useState(false)
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState<{ field: 'email' | 'password'; message: string } | null>(null)

  /** Validate the two fields and sign in (Firebase Auth when configured, demo fallback otherwise). */
  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault()
    const cleanEmail = email.trim()
    if (!cleanEmail || (!isFirebaseConfigured && !GMAIL_PATTERN.test(cleanEmail))) {
      setError({ field: 'email', message: 'Enter a Gmail address, for example name@gmail.com.' })
      return
    }
    if (!password) {
      setError({ field: 'password', message: 'Enter a password.' })
      return
    }

    if (isFirebaseConfigured) {
      setSubmitting(true)
      try {
        const res = await signInWithFirebase(cleanEmail, password)
        const adminList = String(import.meta.env.VITE_ADMIN_EMAILS ?? ADMIN_EMAIL)
          .split(',')
          .map((s) => s.trim().toLowerCase())
          .filter(Boolean)
        const isAdmin = adminList.includes(res.email.toLowerCase())
        onLogin(res.email, isAdmin ? 'admin' : 'user', res.token)
      } catch (err: unknown) {
        const msg = err instanceof Error ? err.message : 'Firebase sign-in failed.'
        setError({ field: 'password', message: msg })
      } finally {
        setSubmitting(false)
      }
      return
    }

    if (cleanEmail.toLowerCase() === ADMIN_EMAIL && password !== ADMIN_PASSWORD) {
      // The admin address needs its password; every other address gets user access.
      setError({ field: 'password', message: 'Wrong password for the admin account.' })
    } else {
      const isAdmin = cleanEmail.toLowerCase() === ADMIN_EMAIL
      onLogin(cleanEmail, isAdmin ? 'admin' : 'user', null)
    }
  }

  async function handleGoogleLogin() {
    setError(null)
    setSubmitting(true)
    try {
      const res = await signInWithGoogle()
      const adminList = String(import.meta.env.VITE_ADMIN_EMAILS ?? ADMIN_EMAIL)
        .split(',')
        .map((s) => s.trim().toLowerCase())
        .filter(Boolean)
      const isAdmin = adminList.includes(res.email.toLowerCase())
      onLogin(res.email, isAdmin ? 'admin' : 'user', res.token)
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : 'Google sign-in failed.'
      setError({ field: 'password', message: msg })
    } finally {
      setSubmitting(false)
    }
  }

  if (signingUp) return <SignUp onLogin={onLogin} onBack={() => setSigningUp(false)} />

  return (
    <div className="flex items-center justify-center px-4 py-14 lg:py-20 bg-dark-surface-container-low">
      <section aria-labelledby="login-heading" className="w-full max-w-md rounded-2xl bg-dark-surface border border-dark-outline-variant shadow-card p-6 sm:p-8 flex flex-col gap-6">
        <div className="flex items-center gap-3">
          <Logo size={44} />
          <div>
            <h1 id="login-heading" className="font-headline text-2xl">Sign in</h1>
            <p className="text-[15px] text-dark-on-surface-variant mt-0.5">Open the CCTV Fire Vision dashboard.</p>
          </div>
        </div>

        <form onSubmit={handleSubmit} noValidate className="flex flex-col gap-4">
          <label className="flex flex-col gap-1.5 text-[15px] font-medium">
            <span>Gmail address</span>
            <input
              type="email"
              name="email"
              autoComplete="username"
              value={email}
              aria-invalid={error?.field === 'email' || undefined}
              aria-describedby={error?.field === 'email' ? 'login-error' : undefined}
              onChange={(e) => {
                setEmail(e.target.value)
                setError(null)
              }}
              className={inputClass}
            />
          </label>
          <label className="flex flex-col gap-1.5 text-[15px] font-medium">
            <span>Password</span>
            <input
              type={showPassword ? 'text' : 'password'}
              name="password"
              autoComplete="current-password"
              value={password}
              aria-invalid={error?.field === 'password' || undefined}
              aria-describedby={error?.field === 'password' ? 'login-error' : undefined}
              onChange={(e) => {
                setPassword(e.target.value)
                setError(null)
              }}
              className={inputClass}
            />
          </label>
          <label className="flex items-center gap-2.5 min-h-11 text-[15px]">
            <input
              type="checkbox"
              className="w-5 h-5 accent-[oklch(50%_0.12_240)]"
              checked={showPassword}
              onChange={(e) => setShowPassword(e.target.checked)}
            />
            <span>Show password</span>
          </label>

          {error && (
            <p id="login-error" role="alert" className="text-[14px] text-critical font-medium">
              {error.message}
            </p>
          )}

          <button
            type="submit"
            disabled={submitting}
            className="min-h-11 rounded-lg bg-dark-tertiary-container text-dark-on-tertiary-container text-[15px] font-semibold hover:opacity-90 disabled:opacity-50"
          >
            {submitting ? 'Signing in...' : 'Sign in'}
          </button>
          {isFirebaseConfigured && (
            <button
              type="button"
              disabled={submitting}
              onClick={() => void handleGoogleLogin()}
              className="min-h-11 rounded-lg bg-dark-surface-container-high border border-dark-outline-variant text-dark-on-surface text-[15px] font-semibold hover:opacity-90 disabled:opacity-50"
            >
              Continue with Google
            </button>
          )}
        </form>

        <button type="button" onClick={() => setSigningUp(true)} className="min-h-11 text-[15px] font-semibold underline">
          New here? Create an account
        </button>

        <p className="text-[14px] text-dark-on-surface-variant">
          Demo login: any Gmail address and any password gives user access. The admin account has full access.
        </p>
      </section>
    </div>
  )
}
