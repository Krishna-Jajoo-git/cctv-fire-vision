import { useContext } from "react";
import { AuthContext } from "./authContextDefinition";
import type { AuthContextType } from "./authTypes";

// Custom hook to access authentication
export function useAuth(): AuthContextType {

  const context = useContext(AuthContext);

  if (!context) {
    throw new Error(
      "useAuth must be used inside AuthProvider"
    );
  }

  return context;
}
