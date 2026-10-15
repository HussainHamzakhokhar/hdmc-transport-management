"use client";

import {
  createContext, useContext, useEffect, useState, ReactNode,
} from "react";
import type { User } from "@/types";
import {
  getStoredUser,
  getAccessToken,
  setAccessToken,
  clearSession,
  refreshSession,
} from "@/lib/auth";
import { authApi } from "@/lib/api";

interface AuthContextValue {
  user: User | null;
  token: string | null;
  loading: boolean;
  setUser: (u: User | null) => void;
  logout: () => void;
}

const AuthContext = createContext<AuthContextValue>({
  user: null,
  token: null,
  loading: true,
  setUser: () => {},
  logout: () => {},
});

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [token, setToken] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    async function init() {
      const t = getAccessToken();
      const u = getStoredUser();
      if (t && u) {
        setToken(t);
        setUser(u);
        try {
          const me = await authApi.me();
          setUser(me);
        } catch {
          const refreshed = await refreshSession();
          if (refreshed) {
            setToken(refreshed);
            try {
              const me = await authApi.me();
              setUser(me);
            } catch {
              clearSession();
              setUser(null);
              setToken(null);
            }
          } else {
            clearSession();
            setUser(null);
            setToken(null);
          }
        }
      }
      setLoading(false);
    }
    init();
  }, []);

  const logout = async () => {
    const { logout: doLogout } = await import("@/lib/auth");
    await doLogout();
    setUser(null);
    setToken(null);
    setAccessToken(null);
  };

  return (
    <AuthContext.Provider value={{ user, token, loading, setUser, logout }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthContextValue {
  return useContext(AuthContext);
}
