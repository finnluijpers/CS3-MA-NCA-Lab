import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from "react";
import type { ReactNode } from "react";
import { api, setAccessToken, setUnauthorizedHandler } from "../api/client";
import type { Me, Role } from "../types/api";

interface AuthState {
  user: Me | null;
  /** Set when the session ended on its own (expired/invalid token) so Login can explain why. */
  sessionNotice: string | null;
  login: (username: string, password: string) => Promise<void>;
  logout: () => void;
  hasRole: (role: Role) => boolean;
}

const AuthContext = createContext<AuthState | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<Me | null>(null);
  const [sessionNotice, setSessionNotice] = useState<string | null>(null);
  const expiryTimer = useRef<number | undefined>(undefined);

  const clear = useCallback((notice: string | null) => {
    window.clearTimeout(expiryTimer.current);
    setAccessToken(null);
    setUser(null);
    setSessionNotice(notice);
  }, []);

  // Any authenticated request that comes back 401 ends the session.
  useEffect(() => {
    setUnauthorizedHandler(() => clear("Your session has expired. Please sign in again."));
    return () => setUnauthorizedHandler(null);
  }, [clear]);

  const login = useCallback(
    async (username: string, password: string) => {
      const token = await api.login(username, password);
      setAccessToken(token.access_token);
      try {
        const me = await api.me();
        setUser(me);
        setSessionNotice(null);
        window.clearTimeout(expiryTimer.current);
        // Sign out slightly before the token expires instead of waiting for a failing request.
        expiryTimer.current = window.setTimeout(
          () => clear("Your session has expired. Please sign in again."),
          Math.max(5, token.expires_in - 10) * 1000,
        );
      } catch (err) {
        setAccessToken(null);
        throw err;
      }
    },
    [clear],
  );

  const logout = useCallback(() => clear(null), [clear]);

  const value = useMemo<AuthState>(
    () => ({
      user,
      sessionNotice,
      login,
      logout,
      hasRole: (role) => user?.roles.includes(role) ?? false,
    }),
    [user, sessionNotice, login, logout],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthState {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside <AuthProvider>");
  return ctx;
}
