import {
  useEffect,
  useState,
  useCallback,
  type ReactNode
} from "react";

import type {
  User
} from "./authTypes";

import { AuthContext } from "./authContextDefinition";

import {
  login as loginService,
  logout as logoutService,
  getCurrentUser
} from "../services/authService";

interface AuthProviderProps {
  children: ReactNode;
}

export function AuthProvider({
  children
}: AuthProviderProps) {

  const [user, setUser] = useState<User | null>(null);

  const [loading, setLoading] = useState(true);

  // Check existing login session when application starts
  useEffect(() => {

    let mounted = true;

    async function checkAuthentication() {

      try {
        const currentUser = await getCurrentUser();

        if (mounted) {
          setUser(currentUser);
        }

      } catch (error) {

        console.error(
          "Authentication check failed:",
          error
        );

        if (mounted) {
          setUser(null);
        }

      } finally {

        if (mounted) {
          setLoading(false);
        }
      }
    }

    checkAuthentication();

    return () => {
      mounted = false;
    };

  }, []);

  // Login function
  const handleLogin = useCallback(
    async (
      username: string,
      password: string
    ) => {

      const loggedInUser = await loginService(
        username,
        password
      );

      setUser(loggedInUser);
    },
    []
  );

  // Logout function
  const handleLogout = useCallback(
    async () => {

      await logoutService();

      setUser(null);
    },
    []
  );

  return (
    <AuthContext.Provider
      value={{
        user,
        loading,
        login: handleLogin,
        logout: handleLogout
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}
