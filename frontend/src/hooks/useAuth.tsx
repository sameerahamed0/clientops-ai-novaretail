import React, { createContext, useContext, useEffect, useState } from "react";
import { apiRequest, clearStoredTokens, getStoredTokens, setStoredTokens } from "@/api/client";
import type { AuthSession, Organization, User } from "@/types";

interface AuthContextValue {
  user: User | null;
  organization: Organization | null;
  loading: boolean;
  login: (email: string, password: string) => Promise<void>;
  register: (payload: {
    email: string;
    password: string;
    full_name: string;
    organization_name: string;
    organization_slug: string;
  }) => Promise<void>;
  logout: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [organization, setOrganization] = useState<Organization | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const { accessToken } = getStoredTokens();
    if (!accessToken) {
      setLoading(false);
      return;
    }
    apiRequest<{ user: User; organization: Organization }>("/auth/me")
      .then((res) => {
        setUser(res.user);
        setOrganization(res.organization);
      })
      .catch(() => {
        clearStoredTokens();
      })
      .finally(() => setLoading(false));
  }, []);

  const login = async (email: string, password: string) => {
    const res = await apiRequest<AuthSession>("/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    });
    setStoredTokens(res.access_token, res.refresh_token);
    setUser(res.user);
    setOrganization(res.organization);
  };

  const register = async (payload: {
    email: string;
    password: string;
    full_name: string;
    organization_name: string;
    organization_slug: string;
  }) => {
    const res = await apiRequest<AuthSession>("/auth/register", {
      method: "POST",
      body: JSON.stringify(payload),
    });
    setStoredTokens(res.access_token, res.refresh_token);
    setUser(res.user);
    setOrganization(res.organization);
  };

  const logout = async () => {
    const { refreshToken } = getStoredTokens();
    try {
      await apiRequest("/auth/logout", {
        method: "POST",
        body: JSON.stringify({ refresh_token: refreshToken }),
      });
    } catch {
      // Clear local session regardless
    }
    clearStoredTokens();
    setUser(null);
    setOrganization(null);
  };

  return (
    <AuthContext.Provider value={{ user, organization, loading, login, register, logout }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
}
