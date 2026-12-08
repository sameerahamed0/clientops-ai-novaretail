import React from "react";
import { Link, useParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { CheckCircle2, Circle, PackageCheck } from "lucide-react";
import { storeApi } from "@/api/client";
import { useStoreAuth } from "@/hooks/useAuth";
import { GlassCard, LiquidButton, Skeleton } from "@/components/ui/liquid";
import type { StoreOrder } from "@/types";

const TIMELINE_STEPS = [
  "Order Placed",
  "Confirmed",
  "Processing",
  "Shipped",
  "Out for Delivery",
  "Delivered",
];

function resolveStepIndex(order: StoreOrder): number {
  const s = order.shipping_status.toLowerCase();
  const o = order.order_status.toLowerCase();
  if (s === "delivered" || o === "delivered") return 5;
  if (s === "out_for_delivery") return 4;
  if (s === "in_transit" || o === "shipped") return 3;
  if (o === "processing") return 2;
  if (o === "confirmed") return 1;
  return 0;
}

export function OrderTrackingPage() {
  const { orderNumber } = useParams();
  const { user } = useStoreAuth();

  const q = useQuery({
    queryKey: ["track-order", orderNumber],
    enabled: Boolean(user && orderNumber),
    queryFn: () => storeApi<StoreOrder>(`/storefront/orders/${orderNumber}`),
  });

  if (!user) {
    return (
      <div className="mx-auto max-w-xl px-4 py-16 text-center">
        <GlassCard className="p-8 space-y-4">
          <h1 className="font-display text-2xl font-bold">Sign In to Track Your Order</h1>
          <p className="text-xs text-muted-foreground">
            Order tracking is restricted to authenticated customers who own the order.
          </p>
          <Link to={`/account?redirect=/orders/${orderNumber}`}>
            <LiquidButton>Sign In</LiquidButton>
          </Link>
        </GlassCard>
      </div>
    );
  }

  if (q.isLoading) {
    return (
      <div className="mx-auto max-w-4xl px-4 py-10">
        <Skeleton className="h-72" />
      </div>
    );
  }

  const order = q.data;
  if (!order) {
    return (
      <div className="mx-auto max-w-xl px-4 py-16 text-center">
        <GlassCard className="p-8 space-y-3">
          <h1 className="font-display text-xl font-bold">Order Not Found</h1>
          <p className="text-xs text-muted-foreground">
            We couldn&apos;t locate order {orderNumber} under your account.
          </p>
          <Link to="/account">
            <LiquidButton variant="outline">View My Orders</LiquidButton>
          </Link>
        </GlassCard>
      </div>
    );
  }

  const currentIdx = resolveStepIndex(order);

  return (
    <div className="mx-auto max-w-4xl px-4 sm:px-6 py-8 space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <p className="text-xs uppercase tracking-widest text-primary font-semibold">
            Live Order Tracking
          </p>
          <h1 className="font-display text-3xl font-bold mt-1">{order.order_number}</h1>
          <p className="text-xs text-muted-foreground">
            Placed {order.ordered_at ? new Date(order.ordered_at).toLocaleString() : "-"}
          </p>
        </div>
        <Link to="/support">
          <LiquidButton size="sm" variant="glass">Need Help with This Order?</LiquidButton>
        </Link>
      </div>

      {/* 6-Stage Real Status Timeline */}
      <GlassCard className="p-6 space-y-6">
        <div className="grid grid-cols-2 sm:grid-cols-6 gap-3">
          {TIMELINE_STEPS.map((label, idx) => {
            const done = idx <= currentIdx;
            return (
              <div key={label} className="flex flex-col items-center text-center gap-1.5">
                {done ? (
                  <CheckCircle2 className="h-6 w-6 text-primary" />
                ) : (
                  <Circle className="h-6 w-6 text-muted-foreground/40" />
                )}
                <span className={`text-[11px] font-semibold ${done ? "text-foreground" : "text-muted-foreground"}`}>
                  {label}
                </span>
              </div>
            );
          })}
        </div>

        <div className="grid sm:grid-cols-4 gap-4 border-t border-border pt-4 text-xs">
          <div>
            <p className="text-muted-foreground">Order Status</p>
            <p className="font-semibold capitalize mt-0.5">{order.order_status}</p>
          </div>
          <div>
            <p className="text-muted-foreground">Payment Status</p>
            <p className="font-semibold capitalize mt-0.5">{order.payment_status}</p>
          </div>
          <div>
            <p className="text-muted-foreground">Carrier &amp; Tracking</p>
            <p className="font-semibold mt-0.5">
              {order.carrier && order.tracking_number
                ? `${order.carrier} • ${order.tracking_number}`
                : "Awaiting carrier dispatch"}
            </p>
          </div>
          <div>
            <p className="text-muted-foreground">Estimated Delivery</p>
            <p className="font-semibold mt-0.5">
              {order.estimated_delivery_at
                ? new Date(order.estimated_delivery_at).toLocaleDateString()
                : "Unavailable"}
            </p>
          </div>
        </div>
      </GlassCard>

      <GlassCard className="p-6 space-y-3">
        <h2 className="font-display text-base font-bold flex items-center gap-2">
          <PackageCheck className="h-4 w-4 text-primary" /> Order Items
        </h2>
        <div className="divide-y divide-border text-xs">
          {order.items.map((it, idx) => (
            <div key={idx} className="py-2.5 flex justify-between">
              <div>
                <p className="font-semibold">{it.name}</p>
                <p className="text-muted-foreground">
                  SKU {it.sku} • Qty {it.qty}
                </p>
              </div>
              <span className="font-semibold">
                ${((it.line_total ?? (it.unit_price ?? it.price ?? 0) * it.qty)).toFixed(2)}
              </span>
            </div>
          ))}
        </div>
        <div className="border-t border-border pt-3 flex justify-between text-sm font-bold">
          <span>Order Total</span>
          <span>${order.total_amount.toFixed(2)}</span>
        </div>
      </GlassCard>
    </div>
  );
}
