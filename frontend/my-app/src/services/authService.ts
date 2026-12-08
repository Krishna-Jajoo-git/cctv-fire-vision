
import type { User } from "../auth/authTypes";

const API_URL =
  import.meta.env.VITE_API_BASE_URL ||
  "http://localhost:8000";

const USE_MOCK =
  import.meta.env.VITE_USE_MOCK === "true";

const MOCK_SESSION_KEY = "cfv_demo_user";

let csrfToken: string | null = null;

// Get CSRF token from backend
async function getCsrfToken(): Promise<string> {
  const response = await fetch(
    `${API_URL}/api/v1/auth/csrf`,
    {
      credentials: "include"
    }
  );

  if (!response.ok) {
    throw new Error("Unable to obtain CSRF token");
  }

  const data = await response.json();

  if (typeof data.csrf_token !== "string") {
    throw new Error("Invalid CSRF response");
  }

  const token: string = data.csrf_token;

  csrfToken = token;

  return token;
}

// Login user
export async function login(
  username: string,
  password: string
): Promise<User> {

  if (USE_MOCK) {
    if (!username.trim() || !password) {
      throw new Error("Enter username and password");
    }

    const demoUser: User = {
      id: 1,
      username,
      display_name: username,
      role: "operator",
      is_active: true
    };

    // Demo-only session; not real authentication
    sessionStorage.setItem(
      MOCK_SESSION_KEY,
      JSON.stringify(demoUser)
    );

    return demoUser;
  }

  const token = await getCsrfToken();

  const response = await fetch(
    `${API_URL}/api/v1/auth/login`,
    {
      method: "POST",
      credentials: "include",
      headers: {
        "Content-Type": "application/json",
        "X-CSRF-Token": token
      },
      body: JSON.stringify({
        username,
        password
      })
    }
  );

  if (!response.ok) {
    if (response.status === 401) {
      throw new Error("Invalid username or password");
    }

    throw new Error(`Login failed: ${response.status}`);
  }

  const data = await response.json();

  return data.user as User;
}

// Get currently logged-in user
export async function getCurrentUser(): Promise<User | null> {

  if (USE_MOCK) {
    const savedUser = sessionStorage.getItem(MOCK_SESSION_KEY);

    if (!savedUser) {
      return null;
    }

    try {
      return JSON.parse(savedUser) as User;
    } catch {
      sessionStorage.removeItem(MOCK_SESSION_KEY);
      return null;
    }
  }

  const response = await fetch(
    `${API_URL}/api/v1/auth/me`,
    {
      credentials: "include"
    }
  );

  if (response.status === 401) {
    return null;
  }

  if (!response.ok) {
    throw new Error("Unable to verify user session");
  }

  return response.json() as Promise<User>;
}

// Logout user
export async function logout(): Promise<void> {

  if (USE_MOCK) {
    sessionStorage.removeItem(MOCK_SESSION_KEY);
    return;
  }

  const token = csrfToken || await getCsrfToken();

  const response = await fetch(
    `${API_URL}/api/v1/auth/logout`,
    {
      method: "POST",
      credentials: "include",
      headers: {
        "X-CSRF-Token": token
      }
    }
  );

  if (!response.ok) {
    throw new Error("Logout failed");
  }

  csrfToken = null;
}
