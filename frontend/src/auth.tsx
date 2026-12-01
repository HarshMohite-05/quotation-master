import { createContext, useContext, useEffect, type ReactNode } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { api, type Meta, type User } from "./api";

interface Auth {
  user: User | null;
  meta: Meta | undefined;
  loading: boolean;
  signIn: (identifier: string, password: string) => Promise<void>;
  signOut: () => Promise<void>;
}

const AuthContext = createContext<Auth | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const client = useQueryClient();
  const me = useQuery({
    queryKey: ["me"],
    queryFn: () => api.get<User>("/api/auth/me").catch(() => null),
    staleTime: 60_000,
  });
  const meta = useQuery({
    queryKey: ["meta"],
    queryFn: () => api.get<Meta>("/api/meta"),
    enabled: !!me.data,
    staleTime: Infinity,
  });

  useEffect(() => {
    // Any 401 (session expired after 30 idle minutes) returns the app to sign-in.
    const onSignedOut = () => {
      client.cancelQueries();
      client.removeQueries({ predicate: (q) => q.queryKey[0] !== "me" });
      client.setQueryData(["me"], null);
    };
    window.addEventListener("nirmaan:signed-out", onSignedOut);
    return () => window.removeEventListener("nirmaan:signed-out", onSignedOut);
  }, [client]);

  const value: Auth = {
    user: me.data ?? null,
    meta: meta.data,
    loading: me.isLoading,
    async signIn(identifier, password) {
      const user = await api.post<User>("/api/auth/login", { identifier, password });
      client.setQueryData(["me"], user);
    },
    async signOut() {
      await api.post("/api/auth/logout").catch(() => undefined);
      client.clear();
      client.setQueryData(["me"], null);
    },
  };
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
}
