import { Link } from 'react-router-dom'
import { ShieldAlert } from 'lucide-react'

export default function UnauthorizedPage() {
  return (
    <main className="login-page">
      <div className="login-card">
        <div className="login-logo">
          <ShieldAlert size={42} />
        </div>

        <h1>Access denied</h1>

        <p className="login-subtitle">
          Your account does not have permission to view this page.
        </p>

        <Link className="login-submit login-link" to="/dashboard">
          Back to dashboard
        </Link>
      </div>
    </main>
  )
}
