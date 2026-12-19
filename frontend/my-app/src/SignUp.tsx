import { useState } from 'react'
import { isFirebaseConfigured, signInWithFirebase } from './firebase/firebaseConfig'
import type { Role } from './Login'
import { Logo } from './Logo'

const API_BASE = (import.meta.env.VITE_API_BASE as string | undefined) || 'http://127.0.0.1:8000'

const inputClass =
  'w-full min-h-11 rounded-lg bg-dark-surface border border-dark-outline px-3 py-2.5 text-[16px] text-dark-on-surface'

interface SignUpProps {
  /** Called once the new account is signed in. */
  onLogin: (email: string, role: Role, token?: string | null) => void
  /** Return to the sign-in form. */
  onBack: () => void
}

/**
 * POST JSON to a sign-up endpoint.
 * Inputs: the path after /api/v1/signup/ and the body. Returns: the parsed reply.
 * Throws an Error carrying the server's message when the request fails.
 */
async function post(path: string, body: object) {
  const res = await fetch(`${API_BASE}/api/v1/signup/${path}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  }).catch(() => {
    throw new Error(`Cannot reach the backend at ${API_BASE}.`)
  })
  const data = await res.json().catch(() => ({}))
  if (!res.ok) throw new Error(typeof data.detail === 'string' ? data.detail : 'Check the details and try again.')
  return data
}

/**
 * Two-step sign-up: ask for a code by email, then enter the code and a password.
 * Inputs: SignUpProps. Returns: the sign-up page element.
 */
export function SignUp({ onLogin, onBack }: SignUpProps) {
  const [email, setEmail] = useState('')
  const [code, setCode] = useState('')
  const [password, setPassword] = useState('')
  const [codeSent, setCodeSent] = useState(false)
  const [notice, setNotice] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  /** Run one request with the buttons disabled, showing any error. */
  async function run(action: () => Promise<void>) {
    setBusy(true)
    setError('')
    try {
      await action()
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Something went wrong.')
    } finally {
      setBusy(false)
    }
  }

  /** Ask the backend to send a code to the typed address. */
  async function sendCode() {
    const data = await post('request-code', { email: email.trim() })
    setCodeSent(true)
    setNotice(
      data.delivery === 'email'
        ? `We sent a 6-digit code to ${email.trim()}. It expires in 10 minutes.`
        : 'Email is not set up, so the code was printed in the backend terminal.',
    )
  }

  /** Check the code, then sign the new account in. */
  async function verify() {
    const data = await post('verify', { email: email.trim(), code: code.trim(), password })
    if (!data.account_created || !isFirebaseConfigured) {
      // Demo mode has no accounts, and a new sign-up is never an admin.
      onLogin(data.email, 'user', null)
      return
    }
    const res = await signInWithFirebase(data.email, password)
    const admins = String(import.meta.env.VITE_ADMIN_EMAILS ?? '')
      .split(',')
      .map((s) => s.trim().toLowerCase())
    onLogin(res.email, admins.includes(res.email.toLowerCase()) ? 'admin' : 'user', res.token)
  }

  return (
    <div className="flex items-center justify-center px-4 py-14 lg:py-20 bg-dark-surface-container-low">
      <section aria-labelledby="signup-heading" className="w-full max-w-md rounded-2xl bg-dark-surface border border-dark-outline-variant shadow-card p-6 sm:p-8 flex flex-col gap-6">
        <div className="flex items-center gap-3">
          <Logo size={44} />
          <div>
            <h1 id="signup-heading" className="font-headline text-2xl">Create account</h1>
            <p className="text-[15px] text-dark-on-surface-variant mt-0.5">We email you a code to confirm your address.</p>
          </div>
        </div>

        <form
          onSubmit={(e) => {
            e.preventDefault()
            void run(codeSent ? verify : sendCode)
          }}
          className="flex flex-col gap-4"
        >
          <label className="flex flex-col gap-1.5 text-[15px] font-medium">
            <span>Email address</span>
            <input type="email" required autoComplete="email" value={email} readOnly={codeSent} onChange={(e) => setEmail(e.target.value)} className={inputClass} />
          </label>

          {codeSent && (
            <>
              <p role="status" className="text-[14px] text-dark-on-surface-variant">{notice}</p>
              <label className="flex flex-col gap-1.5 text-[15px] font-medium">
                <span>6-digit code</span>
                <input inputMode="numeric" required pattern="[0-9]{6}" maxLength={6} autoComplete="one-time-code" value={code} onChange={(e) => setCode(e.target.value)} className={inputClass} />
              </label>
              <label className="flex flex-col gap-1.5 text-[15px] font-medium">
                <span>Choose a password (6 characters or more)</span>
                <input type="password" required minLength={6} maxLength={128} autoComplete="new-password" value={password} onChange={(e) => setPassword(e.target.value)} className={inputClass} />
              </label>
            </>
          )}

          {error && (
            <p role="alert" className="text-[14px] text-critical font-medium">{error}</p>
          )}

          <button type="submit" disabled={busy} className="min-h-11 rounded-lg bg-dark-tertiary-container text-dark-on-tertiary-container text-[15px] font-semibold hover:opacity-90 disabled:opacity-50">
            {busy ? 'Please wait...' : codeSent ? 'Verify and create account' : 'Send code'}
          </button>
          {codeSent && (
            <button type="button" disabled={busy} onClick={() => { setCodeSent(false); setCode(''); setError('') }} className="min-h-11 text-[15px] underline">
              Change email or resend code
            </button>
          )}
        </form>

        <button type="button" onClick={onBack} className="min-h-11 text-[15px] font-semibold underline">
          Back to sign in
        </button>
      </section>
    </div>
  )
}
