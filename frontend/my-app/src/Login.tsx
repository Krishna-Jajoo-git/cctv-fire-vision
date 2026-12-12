import { useState } from 'react'

interface LoginProps {
  /** Called with the entered Gmail address once the form passes validation. */
  onLogin: (email: string) => void
}

const GMAIL_PATTERN = /^[^\s@]+@gmail\.com$/i

const inputClass =
  'w-full rounded-lg bg-dark-surface-container-lowest border border-dark-outline-variant px-3 py-2.5 text-[16px] text-dark-on-surface'

/**
 * Demo sign-in screen: accepts any @gmail.com address with any non-empty password.
 * This is NOT authentication; the password is never checked, stored or sent.
 * Inputs: LoginProps. Returns: the login page element.
 */
export function Login({ onLogin }: LoginProps) {
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [showPassword, setShowPassword] = useState(false)
  const [error, setError] = useState<{ field: 'email' | 'password'; message: string } | null>(null)

  /** Validate the two fields and sign in. Input: the submit event. Returns nothing. */
  function handleSubmit(e: React.FormEvent) {
    e.preventDefault()
    if (!GMAIL_PATTERN.test(email.trim())) {
      setError({ field: 'email', message: 'Enter a Gmail address, for example name@gmail.com.' })
    } else if (!password) {
      setError({ field: 'password', message: 'Enter a password.' })
    } else {
      onLogin(email.trim())
    }
  }

  return (
    <div className="min-h-dvh flex items-center justify-center p-4 bg-dark-surface text-dark-on-surface font-body">
      <main className="w-full max-w-sm rounded-xl bg-dark-surface-container border border-dark-outline-variant p-6 flex flex-col gap-5">
        <div>
          <h1 className="font-headline text-xl font-semibold">CCTV Fire Vision</h1>
          <p className="text-[13px] text-dark-on-surface-variant mt-1">Sign in to open the dashboard.</p>
        </div>

        <form onSubmit={handleSubmit} noValidate className="flex flex-col gap-4">
          <label className="flex flex-col gap-1.5 text-[13px]">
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
          <label className="flex flex-col gap-1.5 text-[13px]">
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
          <label className="flex items-center gap-2 text-[13px]">
            <input type="checkbox" checked={showPassword} onChange={(e) => setShowPassword(e.target.checked)} />
            <span>Show password</span>
          </label>

          {error && (
            <p id="login-error" role="alert" className="text-[13px] text-critical">
              {error.message}
            </p>
          )}

          <button
            type="submit"
            className="min-h-11 rounded-lg bg-dark-tertiary-container text-dark-on-tertiary-container text-[14px] font-semibold hover:opacity-90"
          >
            Sign in
          </button>
        </form>

        <p className="text-[12px] text-dark-on-surface-variant">
          Demo login: any Gmail address and any password will work.
        </p>
      </main>
    </div>
  )
}
