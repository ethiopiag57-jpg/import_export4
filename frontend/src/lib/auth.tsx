"use client";
import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import { api, setCsrfToken } from "./api";

export interface AuthUser {
  id: string;
  email: string;
  name: string;
  is_staff?: boolean;
  is_superuser?: boolean;
  role: string | null;
  company_id: string | null;
  company_name: string | null;
  company_status?: string | null;
  plan_name?: string | null;
  enabled_modules?: Record<string, boolean>;
  two_factor_enabled: boolean;
  company?: Record<string, unknown> | null;
  csrfToken?: string;
}

interface AuthContextValue {
  user: AuthUser | null;
  loading: boolean;
  refresh: () => Promise<void>;
  logout: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue>({
  user: null,
  loading: true,
  refresh: async () => { },
  logout: async () => { },
});

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<AuthUser | null>(null);
  const [loading, setLoading] = useState(true);

  const refresh = useCallback(async () => {
    try {
      const me = await api.get<AuthUser>("me");
      if (me.csrfToken) setCsrfToken(me.csrfToken);
      setUser(me);
    } catch {
      setUser(null);
    } finally {
      setLoading(false);
    }
  }, []);

  const logout = useCallback(async () => {
    try {
      await api.post("auth/logout");
    } finally {
      setUser(null);
    }
  }, []);

  useEffect(() => {
    refresh();
  }, [refresh]);

  return (
    <AuthContext.Provider value={{ user, loading, refresh, logout }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  return useContext(AuthContext);
}
