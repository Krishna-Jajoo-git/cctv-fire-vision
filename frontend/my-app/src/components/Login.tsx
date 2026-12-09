
import { useState, type FormEvent } from "react";
import { useAuth } from "../auth/useAuth";
import {
  ShieldCheck,
  Eye,
  EyeOff,
  LockKeyhole,
  User
} from "lucide-react";

interface LoginProps {
  onSuccess: () => void;
}

export default function Login({
  onSuccess
}: LoginProps) {

  const { login } = useAuth();

  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");

  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  async function handleSubmit(
    event: FormEvent<HTMLFormElement>
  ) {
    event.preventDefault();

    setError("");

    if (!username.trim() || !password) {
      setError("Please enter your username and password.");
      return;
    }

    setLoading(true);

    try {
      await login(username.trim(), password);
      onSuccess();

    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Unable to sign in. Please try again."
      );

    } finally {
      setLoading(false);
    }
  }

  return (
    <main className="login-page">

      <form
        className="login-card"
        onSubmit={handleSubmit}
      >

        <div className="login-logo">
          <ShieldCheck size={42} />
        </div>

        <h1>CCTV Fire & Smoke Detection</h1>

        <p className="login-subtitle">
          Intelligent Surveillance Monitoring System
        </p>

        <div className="login-field">

          <label htmlFor="username">
            Username
          </label>

          <div className="input-wrapper">
            <User size={18} />

            <input
              id="username"
              type="text"
              placeholder="Enter your username"
              value={username}
              onChange={(event) =>
                setUsername(event.target.value)
              }
              autoComplete="username"
              required
            />
          </div>

        </div>

        <div className="login-field">

          <label htmlFor="password">
            Password
          </label>

          <div className="input-wrapper">
            <LockKeyhole size={18} />

            <input
              id="password"
              type={showPassword ? "text" : "password"}
              placeholder="Enter your password"
              value={password}
              onChange={(event) =>
                setPassword(event.target.value)
              }
              autoComplete="current-password"
              required
            />

            <button
              type="button"
              className="password-toggle"
              onClick={() =>
                setShowPassword(!showPassword)
              }
              aria-label={
                showPassword
                  ? "Hide password"
                  : "Show password"
              }
            >
              {showPassword
                ? <EyeOff size={18} />
                : <Eye size={18} />
              }
            </button>

          </div>

        </div>

        {error && (
          <div className="login-error" role="alert">
            {error}
          </div>
        )}

        <button
          type="submit"
          className="login-submit"
          disabled={loading}
        >
          {loading ? "Signing in..." : "Sign In"}
        </button>

        <p className="login-footer">
          Authorized Personnel Only
        </p>

      </form>

    </main>
  );
}
