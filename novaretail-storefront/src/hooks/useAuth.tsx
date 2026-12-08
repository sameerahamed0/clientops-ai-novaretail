import React, { createContext, useContext, useEffect, useState } from "react";
import { clearStoreTokens, getStoreTokens, setStoreTokens, storeApi } from "@/api/client";
import { useCartStore } from "@/hooks/useCartStore";
import type { CustomerUser } from "@/types";

interface StoreAuthContextValue {
  user: CustomerUser | null;
  loading: boolean;
  login: (email: string, password: string) => Promise<void>;
  register: (email: string, password: string, fullName: string) => Promise<void>;
  logout: () => Promise<void>;
  refreshUser: () => Promise<void>;
}

const StoreAuthContext = createContext<StoreAuthContextValue | null>(null);

export function StoreAuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<CustomerUser | null>(null);
  const [loading, setLoading] = useState(true);
  const items = useCartStore((s) => s.items);

  const loadMe = async () => {
    const res = await storeApi<{ user: CustomerUser }>("/auth/me");
    setUser(res.user);
  };

  useEffect(() => {
    const { accessToken } = getStoreTokens();
    if (!accessToken) {
      setLoading(false);
      return;
    }
    loadMe()
      .catch(() => clearStoreTokens())
      .finally(() => setLoading(false));
  }, []);

  const syncCartAfterAuth = async () => {
    if (items.length > 0) {
      try {
        await storeApi("/storefront/cart/merge", {
          method: "POST",
          body: JSON.stringify({
            items: items.map((i) => ({
              product_id: i.product_id,
              variant: i.variant,
              quantity: i.quantity,
            })),
          }),
        });
      } catch {
        // Non-blocking sync
      }
    }
  };

  const login = async (email: string, password: string) => {
    const res = await storeApi<{
      access_token: string;
      refresh_token: string;
      user: CustomerUser;
    }>("/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    });
    setStoreTokens(res.access_token, res.refresh_token);
    setUser(res.user);
    await syncCartAfterAuth();
  };

  const register = async (email: string, password: string, fullName: string) => {
    const res = await storeApi<{
      access_token: string;
      refresh_token: string;
      user: CustomerUser;
    }>("/storefront/auth/register", {
      method: "POST",
      body: JSON.stringify({ email, password, full_name: fullName }),
    });
    setStoreTokens(res.access_token, res.refresh_token);
    setUser(res.user);
    await syncCartAfterAuth();
  };

  const logout = async () => {
    const { refreshToken } = getStoreTokens();
    try {
      await storeApi("/auth/logout", {
        method: "POST",
        body: JSON.stringify({ refresh_token: refreshToken }),
      });
    } catch {
      // ignore
    }
    clearStoreTokens();
    setUser(null);
  };

  return (
    <StoreAuthContext.Provider
      value={{ user, loading, login, register, logout, refreshUser: loadMe }}
    >
      {children}
    </StoreAuthContext.Provider>
  );
}

export function useStoreAuth() {
  const ctx = useContext(StoreAuthContext);
  if (!ctx) throw new Error("useStoreAuth must be used inside StoreAuthProvider");
  return ctx;
}
