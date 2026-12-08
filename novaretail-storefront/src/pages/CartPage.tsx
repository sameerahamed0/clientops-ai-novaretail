import React from "react";
import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { ShoppingBag, Trash2 } from "lucide-react";
import { storeApi } from "@/api/client";
import { useCartStore } from "@/hooks/useCartStore";
import { GlassCard, LiquidButton } from "@/components/ui/liquid";
import type { CartEstimate } from "@/types";

export function CartPage() {
  const {
    items,
    discountCode,
    deliveryMethod,
    updateQty,
    removeItem,
    setDiscountCode,
    setDeliveryMethod,
  } = useCartStore();

  const estimateQ = useQuery({
    queryKey: ["cart-estimate", items, deliveryMethod, discountCode],
    enabled: items.length > 0,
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

  if (items.length === 0) {
    return (
      <div className="mx-auto max-w-2xl px-4 py-20 text-center">
        <GlassCard className="p-10 space-y-4">
          <ShoppingBag className="h-10 w-10 mx-auto text-muted-foreground" />
          <h1 className="font-display text-2xl font-bold">Your Shopping Bag is Empty</h1>
          <p className="text-xs text-muted-foreground">
            Explore NovaRetail’s curated electronics, fashion, and home objects.
          </p>
          <Link to="/shop" className="inline-block">
            <LiquidButton>Continue Shopping</LiquidButton>
          </Link>
        </GlassCard>
      </div>
    );
  }

  const est = estimateQ.data;

  return (
    <div className="mx-auto max-w-7xl px-4 sm:px-6 py-8 space-y-6">
      <h1 className="font-display text-3xl font-bold">Shopping Bag</h1>

      <div className="grid gap-8 lg:grid-cols-12 items-start">
        <div className="lg:col-span-8 space-y-3">
          {items.map((item) => (
            <GlassCard
              key={`${item.product_id}-${item.variant}`}
              className="p-4 flex items-center gap-4"
            >
              <img
                src={item.image_url}
                alt={item.name}
                className="h-20 w-20 rounded-xl object-cover shrink-0"
              />
              <div className="flex-1 min-w-0">
                <Link
                  to={`/products/${item.product_id}`}
                  className="text-sm font-semibold hover:text-primary truncate block"
                >
                  {item.name}
                </Link>
                <p className="text-xs text-muted-foreground">Variant: {item.variant}</p>
                <p className="text-xs font-semibold mt-1">${item.price.toFixed(2)} each</p>
              </div>
              <div className="flex items-center gap-2">
                <div className="inline-flex items-center rounded-full border border-border bg-card">
                  <button
                    type="button"
                    aria-label="Decrease item quantity"
                    onClick={() => updateQty(item.product_id, item.variant, item.quantity - 1)}
                    className="px-2.5 py-1 text-xs font-bold"
                  >
                    -
                  </button>
                  <span className="px-2 text-xs font-semibold">{item.quantity}</span>
                  <button
                    type="button"
                    aria-label="Increase item quantity"
                    onClick={() => updateQty(item.product_id, item.variant, item.quantity + 1)}
                    className="px-2.5 py-1 text-xs font-bold"
                  >
                    +
                  </button>
                </div>
                <button
                  type="button"
                  aria-label="Remove item"
                  onClick={() => removeItem(item.product_id, item.variant)}
                  className="p-2 text-muted-foreground hover:text-red-500"
                >
                  <Trash2 className="h-4 w-4" />
                </button>
              </div>
            </GlassCard>
          ))}
        </div>

        {/* Server-Validated Order Summary */}
        <GlassCard className="lg:col-span-4 p-6 space-y-4">
          <h2 className="font-display text-lg font-bold">Order Summary</h2>

          <div className="space-y-2 text-xs">
            <label className="font-semibold block">Delivery Method</label>
            <select
              value={deliveryMethod}
              onChange={(e) =>
                setDeliveryMethod(e.target.value as "standard" | "express" | "priority")
              }
              className="w-full h-9 rounded-xl border border-border bg-background px-3 text-xs"
            >
              <option value="standard">Standard Ground (Free over $75 / $7.99)</option>
              <option value="express">Express Two-Day ($18.99)</option>
              <option value="priority">Next-Day Priority ($29.99)</option>
            </select>
          </div>

          <div className="space-y-1.5 text-xs">
            <label className="font-semibold block">Promo Code (NOVA10 / LIQUID15)</label>
            <input
              value={discountCode}
              onChange={(e) => setDiscountCode(e.target.value.toUpperCase())}
              placeholder="Enter discount code"
              className="w-full h-9 rounded-xl border border-border bg-background px-3 text-xs"
            />
          </div>

          <div className="border-t border-border pt-3 space-y-2 text-xs">
            <div className="flex justify-between">
              <span className="text-muted-foreground">Server-Verified Subtotal</span>
              <span>${(est?.subtotal ?? 0).toFixed(2)}</span>
            </div>
            {(est?.discount_amount ?? 0) > 0 && (
              <div className="flex justify-between text-emerald-600">
                <span>Discount ({est?.discount_code})</span>
                <span>-${est?.discount_amount.toFixed(2)}</span>
              </div>
            )}
            <div className="flex justify-between">
              <span className="text-muted-foreground">Shipping</span>
              <span>{est?.shipping_cost === 0 ? "Free" : `$${(est?.shipping_cost ?? 0).toFixed(2)}`}</span>
            </div>
            <div className="flex justify-between text-base font-bold border-t border-border pt-2">
              <span>Total</span>
              <span>${(est?.total ?? 0).toFixed(2)}</span>
            </div>
          </div>

          {est?.stock_errors && est.stock_errors.length > 0 && (
            <p className="text-xs text-red-500">{est.stock_errors.join("; ")}</p>
          )}

          <Link to="/checkout" className="block">
            <LiquidButton className="w-full" size="lg">
              Proceed to Checkout
            </LiquidButton>
          </Link>
        </GlassCard>
      </div>
    </div>
  );
}
