import React, { useState } from "react";
import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { CheckCircle2, Lock, ShieldAlert } from "lucide-react";
import { storeApi } from "@/api/client";
import { useCartStore } from "@/hooks/useCartStore";
import { useStoreAuth } from "@/hooks/useAuth";
import { GlassCard, LiquidButton } from "@/components/ui/liquid";
import type { CartEstimate, CustomerAddress, StoreOrder } from "@/types";

const STEPS = [
  "1. Customer Info",
  "2. Shipping Address",
  "3. Delivery Method",
  "4. Order Review",
  "5. Sandbox Payment",
  "6. Confirmation",
];

export function CheckoutPage() {
  const { user } = useStoreAuth();
  const { items, discountCode, deliveryMethod, setDeliveryMethod, clearCart } = useCartStore();
  const [step, setStep] = useState(1);
  const [errorMsg, setErrorMsg] = useState("");
  const [submitting, setSubmitting] = useState(false);

  // Address fields
  const [fullName, setFullName] = useState(user?.full_name || "");
  const [phone, setPhone] = useState("");
  const [line1, setLine1] = useState("");
  const [line2, setLine2] = useState("");
  const [city, setCity] = useState("");
  const [stateCode, setStateCode] = useState("");
  const [postalCode, setPostalCode] = useState("");
  const [saveAddress, setSaveAddress] = useState(true);

  // Sandbox payment metadata (full PAN/CVV never stored)
  const [cardName, setCardName] = useState(user?.full_name || "");
  const [cardLast4, setCardLast4] = useState("4242");
  const [simulateDecline, setSimulateDecline] = useState(false);

  const [confirmed, setConfirmed] = useState<{
    order: StoreOrder;
    payment: { reference_code: string; status: string; provider: string; is_sandbox: boolean };
  } | null>(null);

  const addressesQ = useQuery({
    queryKey: ["checkout-addresses"],
    enabled: Boolean(user),
    queryFn: () => storeApi<CustomerAddress[]>("/storefront/account/addresses"),
  });

  const estimateQ = useQuery({
    queryKey: ["checkout-estimate", items, deliveryMethod, discountCode],
    enabled: items.length > 0 && !confirmed,
    queryFn: () =>
      storeApi<CartEstimate>("/storefront/cart/estimate", {
        method: "POST",
        body: JSON.stringify({
          items: items.map((i) => ({
            product_id: i.product_id,
            variant: i.variant,
            quantity: i.quantity,
          })),
          delivery_method: deliveryMethod,
          discount_code: discountCode || null,
        }),
      }),
  });

  if (!user) {
    return (
      <div className="mx-auto max-w-xl px-4 py-16 text-center">
        <GlassCard className="p-8 space-y-4">
          <Lock className="h-8 w-8 mx-auto text-primary" />
          <h1 className="font-display text-2xl font-bold">Sign In to Complete Checkout</h1>
          <p className="text-xs text-muted-foreground">
            Your bag is preserved. Please sign in or create a NovaRetail customer account to place your order.
          </p>
          <Link to="/account?redirect=/checkout">
            <LiquidButton>Sign In / Register</LiquidButton>
          </Link>
        </GlassCard>
      </div>
    );
  }

  if (confirmed) {
    return (
      <div className="mx-auto max-w-2xl px-4 py-12">
        <GlassCard className="p-8 space-y-5 text-center">
          <CheckCircle2 className="h-12 w-12 mx-auto text-emerald-500" />
          <h1 className="font-display text-3xl font-bold">Order Confirmed</h1>
          <p className="text-sm text-muted-foreground">
            Order <strong className="text-foreground">{confirmed.order.order_number}</strong> has been
            verified and persisted in NovaRetail Commerce.
          </p>
          <div className="rounded-2xl bg-muted/60 p-4 text-xs space-y-1.5 text-left">
            <p>
              <strong>Payment Reference:</strong> {confirmed.payment.reference_code} (
              {confirmed.payment.provider} — Sandbox Mode)
            </p>
            <p>
              <strong>Total Charged:</strong> ${confirmed.order.total_amount.toFixed(2)} USD
            </p>
            <p>
              <strong>Status:</strong> {confirmed.order.order_status} • Shipping:{" "}
              {confirmed.order.shipping_status}
            </p>
          </div>
          <div className="flex flex-wrap justify-center gap-3 pt-2">
            <Link to={`/orders/${confirmed.order.order_number}`}>
              <LiquidButton>Track Order</LiquidButton>
            </Link>
            <Link to="/shop">
              <LiquidButton variant="outline">Continue Shopping</LiquidButton>
            </Link>
          </div>
        </GlassCard>
      </div>
    );
  }

  const placeOrder = async () => {
    setErrorMsg("");
    setSubmitting(true);
    try {
      const res = await storeApi<{
        order: StoreOrder;
        payment: { reference_code: string; status: string; provider: string; is_sandbox: boolean };
      }>("/storefront/checkout", {
        method: "POST",
        body: JSON.stringify({
          items: items.map((i) => ({
            product_id: i.product_id,
            variant: i.variant,
            quantity: i.quantity,
          })),
          shipping_address: {
            full_name: fullName || user.full_name,
            phone,
            line1,
            line2,
            city,
            state: stateCode,
            postal_code: postalCode,
            country: "United States",
          },
          delivery_method: deliveryMethod,
          discount_code: discountCode || null,
          payment: {
            payment_mode: "sandbox_card",
            cardholder_name: cardName || user.full_name,
            last4: cardLast4.slice(-4).padStart(4, "4"),
            simulate_decline: simulateDecline,
          },
          save_address: saveAddress,
        }),
      });
      clearCart();
      setConfirmed(res);
      setStep(6);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Checkout failed");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="mx-auto max-w-5xl px-4 sm:px-6 py-8 space-y-6">
      <h1 className="font-display text-3xl font-bold">Checkout</h1>

      <div className="flex flex-wrap gap-2">
        {STEPS.map((label, idx) => (
          <span
            key={label}
            className={`rounded-full px-3 py-1 text-[11px] font-semibold ${
              step === idx + 1
                ? "bg-primary text-white"
                : step > idx + 1
                ? "bg-emerald-500/15 text-emerald-600"
                : "liquid-glass text-muted-foreground"
            }`}
          >
            {label}
          </span>
        ))}
      </div>

      {errorMsg && (
        <div className="rounded-2xl border border-red-300 bg-red-50 dark:bg-red-950/60 p-4 text-xs text-red-700 dark:text-red-200 flex items-center gap-2">
          <ShieldAlert className="h-4 w-4 shrink-0" />
          {errorMsg}
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-12 items-start">
        <GlassCard className="lg:col-span-8 p-6 space-y-5">
          {step === 1 && (
            <div className="space-y-4">
              <h2 className="font-display text-lg font-bold">Customer Information</h2>
              <div className="text-xs space-y-1">
                <p><strong>Name:</strong> {user.full_name}</p>
                <p><strong>Email:</strong> {user.email}</p>
              </div>
              <LiquidButton onClick={() => setStep(2)}>Continue to Shipping</LiquidButton>
            </div>
          )}

          {step === 2 && (
            <div className="space-y-4">
              <h2 className="font-display text-lg font-bold">Shipping Address</h2>
              {(addressesQ.data || []).length > 0 && (
                <div className="space-y-2">
                  <p className="text-xs font-semibold text-muted-foreground">Saved Addresses:</p>
                  <div className="grid sm:grid-cols-2 gap-2">
                    {addressesQ.data!.map((a) => (
                      <button
                        key={a.id}
                        type="button"
                        onClick={() => {
                          setFullName(a.full_name);
                          setPhone(a.phone);
                          setLine1(a.line1);
                          setLine2(a.line2);
                          setCity(a.city);
                          setStateCode(a.state);
                          setPostalCode(a.postal_code);
                        }}
                        className="text-left rounded-xl border border-border p-3 text-xs hover:border-primary"
                      >
                        <p className="font-semibold">{a.label} — {a.full_name}</p>
                        <p className="text-muted-foreground">{a.line1}, {a.city} {a.state}</p>
                      </button>
                    ))}
                  </div>
                </div>
              )}

              <div className="grid sm:grid-cols-2 gap-3 text-xs">
                <input required placeholder="Full Name" value={fullName} onChange={(e) => setFullName(e.target.value)} className="h-9 rounded-xl border border-border bg-background px-3" />
                <input placeholder="Phone" value={phone} onChange={(e) => setPhone(e.target.value)} className="h-9 rounded-xl border border-border bg-background px-3" />
                <input required placeholder="Street Address" value={line1} onChange={(e) => setLine1(e.target.value)} className="sm:col-span-2 h-9 rounded-xl border border-border bg-background px-3" />
                <input required placeholder="City" value={city} onChange={(e) => setCity(e.target.value)} className="h-9 rounded-xl border border-border bg-background px-3" />
                <input required placeholder="State" value={stateCode} onChange={(e) => setStateCode(e.target.value)} className="h-9 rounded-xl border border-border bg-background px-3" />
                <input required placeholder="Postal Code" value={postalCode} onChange={(e) => setPostalCode(e.target.value)} className="h-9 rounded-xl border border-border bg-background px-3" />
              </div>

              <label className="flex items-center gap-2 text-xs">
                <input type="checkbox" checked={saveAddress} onChange={(e) => setSaveAddress(e.target.checked)} />
                Save address to account
              </label>

              <div className="flex gap-2">
                <LiquidButton variant="outline" onClick={() => setStep(1)}>Back</LiquidButton>
                <LiquidButton
                  disabled={!line1.trim() || !city.trim() || !postalCode.trim()}
                  onClick={() => setStep(3)}
                >
                  Continue to Delivery
                </LiquidButton>
              </div>
            </div>
          )}

          {step === 3 && (
            <div className="space-y-4">
              <h2 className="font-display text-lg font-bold">Delivery Selection</h2>
              {(["standard", "express", "priority"] as const).map((m) => (
                <label key={m} className="flex items-center justify-between rounded-xl border border-border p-3.5 text-xs cursor-pointer">
                  <div className="flex items-center gap-2.5">
                    <input type="radio" checked={deliveryMethod === m} onChange={() => setDeliveryMethod(m)} />
                    <span className="font-semibold capitalize">{m} Delivery</span>
                  </div>
                  <span>{m === "standard" ? "Free $75+ / $7.99" : m === "express" ? "$18.99" : "$29.99"}</span>
                </label>
              ))}
              <div className="flex gap-2">
                <LiquidButton variant="outline" onClick={() => setStep(2)}>Back</LiquidButton>
                <LiquidButton onClick={() => setStep(4)}>Review Order</LiquidButton>
              </div>
            </div>
          )}

          {step === 4 && (
            <div className="space-y-4">
              <h2 className="font-display text-lg font-bold">Order Review</h2>
              <div className="divide-y divide-border text-xs">
                {(estimateQ.data?.items || []).map((it) => (
                  <div key={`${it.product_id}-${it.variant}`} className="py-2 flex justify-between">
                    <span>{it.name} ({it.variant}) × {it.qty}</span>
                    <span className="font-semibold">${it.line_total.toFixed(2)}</span>
                  </div>
                ))}
              </div>
              <div className="flex gap-2">
                <LiquidButton variant="outline" onClick={() => setStep(3)}>Back</LiquidButton>
                <LiquidButton onClick={() => setStep(5)}>Proceed to Payment</LiquidButton>
              </div>
            </div>
          )}

          {step === 5 && (
            <div className="space-y-4">
              <div className="rounded-xl bg-amber-500/10 border border-amber-500/30 p-3 text-xs text-amber-700 dark:text-amber-300">
                <strong>Sandbox Payment Mode:</strong> Live payment gateway credentials are not configured. No real card charges are processed and full card numbers are never stored.
              </div>
              <h2 className="font-display text-lg font-bold">Payment Details</h2>
              <div className="grid sm:grid-cols-2 gap-3 text-xs">
                <input
                  required
                  placeholder="Cardholder Name"
                  value={cardName}
                  onChange={(e) => setCardName(e.target.value)}
                  className="h-9 rounded-xl border border-border bg-background px-3"
                />
                <input
                  required
                  maxLength={4}
                  pattern="\d{4}"
                  placeholder="Test Card Last 4 (e.g. 4242)"
                  value={cardLast4}
                  onChange={(e) => setCardLast4(e.target.value.replace(/\D/g, "").slice(0, 4))}
                  className="h-9 rounded-xl border border-border bg-background px-3"
                />
              </div>
              <label className="flex items-center gap-2 text-xs text-muted-foreground">
                <input type="checkbox" checked={simulateDecline} onChange={(e) => setSimulateDecline(e.target.checked)} />
                Simulate sandbox payment decline (testing)
              </label>
              <div className="flex gap-2">
                <LiquidButton variant="outline" onClick={() => setStep(4)}>Back</LiquidButton>
                <LiquidButton disabled={submitting || cardLast4.length !== 4} onClick={placeOrder}>
                  {submitting ? "Verifying Payment..." : `Pay $${(estimateQ.data?.total ?? 0).toFixed(2)} (Sandbox)`}
                </LiquidButton>
              </div>
            </div>
          )}
        </GlassCard>

        <GlassCard className="lg:col-span-4 p-5 space-y-2 text-xs">
          <h3 className="font-display text-base font-bold">Verified Total</h3>
          <div className="flex justify-between">
            <span className="text-muted-foreground">Subtotal</span>
            <span>${(estimateQ.data?.subtotal ?? 0).toFixed(2)}</span>
          </div>
          <div className="flex justify-between">
            <span className="text-muted-foreground">Shipping</span>
            <span>${(estimateQ.data?.shipping_cost ?? 0).toFixed(2)}</span>
          </div>
          {(estimateQ.data?.discount_amount ?? 0) > 0 && (
            <div className="flex justify-between text-emerald-600">
              <span>Discount</span>
              <span>-${estimateQ.data?.discount_amount.toFixed(2)}</span>
            </div>
          )}
          <div className="flex justify-between text-base font-bold border-t border-border pt-2">
            <span>Total</span>
            <span>${(estimateQ.data?.total ?? 0).toFixed(2)}</span>
          </div>
        </GlassCard>
      </div>
    </div>
  );
}
