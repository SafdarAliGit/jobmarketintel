import { createContext, useCallback, useContext, useEffect, useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { api, setUnauthorizedHandler } from "@/api/client";

const Ctx = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(undefined); // undefined = loading, null = anonymous
  const qc = useQueryClient();

  const refresh = useCallback(async () => {
    try {
      setUser(await api("/auth/me"));
    } catch {
      setUser(null);
    }
  }, []);

  useEffect(() => {
    refresh();
    setUnauthorizedHandler(() => setUser(null));
  }, [refresh]);

  const login = async (username, password) => {
    const u = await api("/auth/login", { method: "POST", body: { username, password } });
    qc.clear();
    setUser(u);
    return u;
  };
  const logout = async () => {
    try { await api("/auth/logout", { method: "POST" }); } catch { /* already logged out */ }
    qc.clear();
    setUser(null);
  };
  const can = (perm) => !!user?.permissions?.includes(perm);
  return <Ctx.Provider value={{ user, login, logout, refresh, can }}>{children}</Ctx.Provider>;
}

export const useAuth = () => useContext(Ctx);
