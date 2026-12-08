import { Navigate, useNavigate } from "react-router-dom";
import Login from "../components/Login";
import { useAuth } from "../auth/useAuth";

export default function LoginPage() {
  const navigate = useNavigate();
  const { user, loading } = useAuth();

  if (loading) {
    return (
      <div className="auth-loading">
        Checking authentication...
      </div>
    );
  }

  if (user) {
    return <Navigate to="/dashboard" replace />;
  }

  return (
    <Login
      onSuccess={() => navigate("/dashboard", { replace: true })}
    />
  );
}
