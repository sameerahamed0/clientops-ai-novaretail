import React, { useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Heart, LogOut, MapPin, Package, Trash2, User } from "lucide-react";
import { storeApi } from "@/api/client";
import { useStoreAuth } from "@/hooks/useAuth";
import { GlassCard, LiquidButton } from "@/components/ui/liquid";
import { ProductCard } from "@/components/store/ProductCard";
import type { CustomerAddress, StoreOrder, StoreProduct } from "@/types";

export function AccountPage() {
  const { user, login, register, logout, refreshUser } = useStoreAuth();
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();
  const queryClient = useQueryClient();

  const initialTab = searchParams.get("tab") || "orders";
  const [tab, setTab] = useState(initialTab);
  const [authMode, setAuthMode] = useState<"login" | "register">("login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [fullName, setFullName] = useState("");
  const [authError, setAuthError] = useState("");

  // Address form
  const [addrLine1, setAddrLine1] = useState("");
  const [addrCity, setAddrCity] = useState("");
  const [addrState, setAddrState] = useState("");
  const [addrZip, setAddrZip] = useState("");

  // Profile edit
  const [editName, setEditName] = useState("");

  const profileQ = useQuery({
    queryKey: ["store-profile"],
    enabled: Boolean(user),
    queryFn: () =>
      storeApi<{ customer_code: string; tier: string; lifetime_value: number }>(
        "/storefront/account/profile"
      ),
  });

  const ordersQ = useQuery({
    queryKey: ["store-orders"],
    enabled: Boolean(user),
    queryFn: () => storeApi<StoreOrder[]>("/storefront/orders"),
  });

  const addressesQ = useQuery({
    queryKey: ["store-addresses"],
    enabled: Boolean(user),
    queryFn: () => storeApi<CustomerAddress[]>("/storefront/account/addresses"),
  });

  const wishlistQ = useQuery({
    queryKey: ["store-wishlist"],
    enabled: Boolean(user),
    queryFn: () => storeApi<StoreProduct[]>("/storefront/account/wishlist"),
  });

  const addAddrMut = useMutation({
    mutationFn: () =>
      storeApi("/storefront/account/addresses", {
        method: "POST",
        body: JSON.stringify({
          label: "Saved",
          full_name: user?.full_name || "Customer",
          line1: addrLine1,
          city: addrCity,
          state: addrState,
          postal_code: addrZip,
        }),
      }),
    onSuccess: () => {
      setAddrLine1("");
      setAddrCity("");
      setAddrState("");
      setAddrZip("");
      queryClient.invalidateQueries({ queryKey: ["store-addresses"] });
    },
  });

  const delAddrMut = useMutation({
    mutationFn: (id: string) =>
      storeApi(`/storefront/account/addresses/${id}`, { method: "DELETE" }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["store-addresses"] }),
  });

  const handleAuthSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setAuthError("");
    try {
      if (authMode === "login") {
        await login(email, password);
      } else {
        await register(email, password, fullName);
      }
      const redirect = searchParams.get("redirect");
      if (redirect) navigate(redirect);
    } catch (err) {
      setAuthError(err instanceof Error ? err.message : "Authentication failed");
    }
  };

  if (!user) {
    return (
      <div className="mx-auto max-w-md px-4 py-14">
        <GlassCard className="p-7 space-y-5">
          <div className="text-center space-y-1">
            <h1 className="font-display text-2xl font-bold">NovaRetail Account</h1>
            <p className="text-xs text-muted-foreground">
              Track orders, manage addresses, and access priority concierge support.
            </p>
          </div>

          <div className="grid grid-cols-2 gap-2 rounded-full bg-muted p-1">
            <button
              type="button"
              onClick={() => setAuthMode("login")}
              className={`rounded-full py-1.5 text-xs font-semibold ${
                authMode === "login" ? "bg-card shadow" : "text-muted-foreground"
              }`}
            >
              Sign In
            </button>
            <button
              type="button"
              onClick={() => setAuthMode("register")}
              className={`rounded-full py-1.5 text-xs font-semibold ${
                authMode === "register" ? "bg-card shadow" : "text-muted-foreground"
              }`}
            >
              Create Account
            </button>
          </div>

          {authError && <p className="text-xs text-red-500 text-center">{authError}</p>}

          <form onSubmit={handleAuthSubmit} className="space-y-3 text-xs">
            {authMode === "register" && (
              <input
                required
                placeholder="Full Name"
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                className="w-full h-10 rounded-xl border border-border bg-background px-3.5"
              />
            )}
            <input
              type="email"
              required
              placeholder="Email Address"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className="w-full h-10 rounded-xl border border-border bg-background px-3.5"
            />
            <input
              type="password"
              required
              minLength={8}
              placeholder="Password (min 8 chars)"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="w-full h-10 rounded-xl border border-border bg-background px-3.5"
            />
            <LiquidButton type="submit" className="w-full">
              {authMode === "login" ? "Sign In" : "Create Account"}
            </LiquidButton>
          </form>

          {authMode === "login" && (
            <div className="pt-3 border-t border-border text-center">
              <button
                type="button"
                onClick={() => {
                  setEmail("elena.vance.0@customer.example");
                  setPassword("NovaCustomer!2026");
                }}
                className="text-xs text-primary hover:underline font-medium"
              >
                Use Demo Customer (Elena Vance)
              </button>
            </div>
          )}
        </GlassCard>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-6xl px-4 sm:px-6 py-8 space-y-6">
      <GlassCard className="p-6 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="font-display text-2xl font-bold">{user.full_name}</h1>
          <p className="text-xs text-muted-foreground">
            {user.email} • Tier:{" "}
            <strong className="uppercase text-primary">{profileQ.data?.tier || "standard"}</strong>
          </p>
        </div>
        <div className="flex gap-2">
          <Link to="/support">
            <LiquidButton size="sm" variant="glass">Support Center</LiquidButton>
          </Link>
          <LiquidButton size="sm" variant="outline" onClick={logout}>
            <LogOut className="h-3.5 w-3.5" /> Sign Out
          </LiquidButton>
        </div>
      </GlassCard>

      <div className="flex flex-wrap gap-2">
        {[
          { id: "orders", label: "Order History", icon: Package },
          { id: "addresses", label: "Saved Addresses", icon: MapPin },
          { id: "wishlist", label: "Wishlist", icon: Heart },
          { id: "settings", label: "Account Settings", icon: User },
        ].map((t) => {
          const Icon = t.icon;
          return (
            <LiquidButton
              key={t.id}
              size="sm"
              variant={tab === t.id ? "primary" : "glass"}
              onClick={() => setTab(t.id)}
            >
              <Icon className="h-3.5 w-3.5" />
              {t.label}
            </LiquidButton>
          );
        })}
      </div>

      {tab === "orders" && (
        <div className="space-y-3">
          {(ordersQ.data || []).length === 0 ? (
            <GlassCard className="p-8 text-center text-xs text-muted-foreground">
              No orders placed yet.
            </GlassCard>
          ) : (
            ordersQ.data!.map((o) => (
              <GlassCard key={o.id} className="p-5 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                <div className="space-y-1 text-xs">
                  <p className="font-display text-sm font-bold">{o.order_number}</p>
                  <p className="text-muted-foreground">
                    Status: <strong className="text-foreground">{o.order_status}</strong> • Payment:{" "}
                    {o.payment_status} • Shipping: {o.shipping_status}
                  </p>
                  <p className="font-semibold">${o.total_amount.toFixed(2)}</p>
                </div>
                <Link to={`/orders/${o.order_number}`}>
                  <LiquidButton size="sm" variant="outline">Track &amp; View Details</LiquidButton>
                </Link>
              </GlassCard>
            ))
          )}
        </div>
      )}

      {tab === "addresses" && (
        <div className="grid gap-6 md:grid-cols-2">
          <div className="space-y-3">
            {(addressesQ.data || []).map((a) => (
              <GlassCard key={a.id} className="p-4 flex justify-between items-start text-xs">
                <div>
                  <p className="font-semibold">{a.label} — {a.full_name}</p>
                  <p className="text-muted-foreground">{a.line1}, {a.city}, {a.state} {a.postal_code}</p>
                </div>
                <button aria-label="Delete address" onClick={() => delAddrMut.mutate(a.id)} className="text-muted-foreground hover:text-red-500">
                  <Trash2 className="h-4 w-4" />
                </button>
              </GlassCard>
            ))}
          </div>
          <GlassCard className="p-5 space-y-3">
            <h2 className="text-sm font-bold">Add New Address</h2>
            <form
              onSubmit={(e) => {
                e.preventDefault();
                addAddrMut.mutate();
              }}
              className="space-y-2.5 text-xs"
            >
              <input required placeholder="Street Address" value={addrLine1} onChange={(e) => setAddrLine1(e.target.value)} className="w-full h-9 rounded-xl border border-border bg-background px-3" />
              <div className="grid grid-cols-3 gap-2">
                <input required placeholder="City" value={addrCity} onChange={(e) => setAddrCity(e.target.value)} className="h-9 rounded-xl border border-border bg-background px-3" />
                <input required placeholder="State" value={addrState} onChange={(e) => setAddrState(e.target.value)} className="h-9 rounded-xl border border-border bg-background px-3" />
                <input required placeholder="Postal" value={addrZip} onChange={(e) => setAddrZip(e.target.value)} className="h-9 rounded-xl border border-border bg-background px-3" />
              </div>
              <LiquidButton type="submit" size="sm">Save Address</LiquidButton>
            </form>
          </GlassCard>
        </div>
      )}

      {tab === "wishlist" && (
        <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
          {(wishlistQ.data || []).length === 0 ? (
            <GlassCard className="sm:col-span-4 p-8 text-center text-xs text-muted-foreground">
              Your saved account wishlist is empty. Tap the heart icon on any product while signed in.
            </GlassCard>
          ) : (
            wishlistQ.data!.map((p) => <ProductCard key={p.id} product={p} />)
          )}
        </div>
      )}

      {tab === "settings" && (
        <GlassCard className="p-6 max-w-md space-y-3 text-xs">
          <h2 className="text-sm font-bold">Profile Settings</h2>
          <input
            placeholder={user.full_name}
            value={editName}
            onChange={(e) => setEditName(e.target.value)}
            className="w-full h-9 rounded-xl border border-border bg-background px-3"
          />
          <LiquidButton
            size="sm"
            onClick={async () => {
              if (!editName.trim()) return;
              await storeApi("/storefront/account/profile", {
                method: "PATCH",
                body: JSON.stringify({ full_name: editName }),
              });
              await refreshUser();
              setEditName("");
            }}
          >
            Update Name
          </LiquidButton>
        </GlassCard>
      )}
    </div>
  );
}
