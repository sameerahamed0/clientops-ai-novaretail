import React, { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { Heart, ShieldCheck, ShoppingBag, Star, Truck, ZoomIn } from "lucide-react";
import { storeApi } from "@/api/client";
import { useCartStore } from "@/hooks/useCartStore";
import { useStoreAuth } from "@/hooks/useAuth";
import { GlassCard, LiquidButton, Skeleton } from "@/components/ui/liquid";
import { ProductCard } from "@/components/store/ProductCard";
import type { StoreProduct } from "@/types";

export function ProductDetailPage() {
  const { productId } = useParams();
  const navigate = useNavigate();
  const { user } = useStoreAuth();
  const addItem = useCartStore((s) => s.addItem);
  const recordRecentlyViewed = useCartStore((s) => s.recordRecentlyViewed);
  const recentlyViewedIds = useCartStore((s) => s.recentlyViewedIds);
  const localWishlistIds = useCartStore((s) => s.localWishlistIds);
  const toggleLocalWishlist = useCartStore((s) => s.toggleLocalWishlist);

  const [selectedVariant, setSelectedVariant] = useState("");
  const [qty, setQty] = useState(1);
  const [zoomed, setZoomed] = useState(false);
  const [addedFeedback, setAddedFeedback] = useState(false);

  const detailQ = useQuery({
    queryKey: ["product-detail", productId],
    enabled: Boolean(productId),
    queryFn: () =>
      storeApi<{ product: StoreProduct; related_products: StoreProduct[] }>(
        `/storefront/catalog/${productId}`
      ),
  });

  useEffect(() => {
    if (detailQ.data?.product) {
      recordRecentlyViewed(detailQ.data.product.id);
      setSelectedVariant(detailQ.data.product.variants[0] || "Standard");
      setQty(1);
    }
  }, [detailQ.data?.product?.id]);

  if (detailQ.isLoading) {
    return (
      <div className="mx-auto max-w-7xl px-4 sm:px-6 py-10 grid gap-8 md:grid-cols-2">
        <Skeleton className="aspect-square" />
        <Skeleton className="h-96" />
      </div>
    );
  }

  const product = detailQ.data?.product;
  if (!product) {
    return (
      <div className="mx-auto max-w-3xl px-4 py-16 text-center space-y-4">
        <h1 className="font-display text-2xl font-bold">Product Not Found</h1>
        <Link to="/shop">
          <LiquidButton>Back to Shop</LiquidButton>
        </Link>
      </div>
    );
  }

  const activeVariant = selectedVariant || product.variants[0] || "Standard";
  const isWishlisted = localWishlistIds.includes(product.id);

  const addToBag = () => {
    addItem({
      product_id: product.id,
      name: product.name,
      price: product.price,
      image_url: product.image_url,
      variant: activeVariant,
      quantity: qty,
      stock_qty: product.stock_qty,
    });
    if (user) {
      storeApi("/storefront/cart/items", {
        method: "PUT",
        body: JSON.stringify({ product_id: product.id, variant: activeVariant, quantity: qty }),
      }).catch(() => {});
    }
    setAddedFeedback(true);
    setTimeout(() => setAddedFeedback(false), 2000);
  };

  return (
    <div className="mx-auto max-w-7xl px-4 sm:px-6 py-8 space-y-14">
      <div className="grid gap-10 lg:grid-cols-12 items-start">
        {/* Image Gallery with Interactive Zoom */}
        <div className="lg:col-span-6 space-y-3">
          <div
            onClick={() => setZoomed((z) => !z)}
            className="relative aspect-square overflow-hidden rounded-3xl liquid-glass cursor-zoom-in"
          >
            <img
              src={product.image_url}
              alt={product.name}
              className={`h-full w-full object-cover transition-transform duration-500 ${
                zoomed ? "scale-150" : "scale-100"
              }`}
            />
            <span className="absolute bottom-4 right-4 rounded-full liquid-glass px-3 py-1.5 text-[11px] font-medium flex items-center gap-1.5">
              <ZoomIn className="h-3.5 w-3.5" /> {zoomed ? "Click to reset" : "Click to zoom"}
            </span>
          </div>
        </div>

        {/* Product Info */}
        <div className="lg:col-span-6 space-y-6">
          <div className="space-y-2">
            <p className="text-xs uppercase tracking-widest text-primary font-semibold">
              {product.category} • SKU {product.sku}
            </p>
            <h1 className="font-display text-3xl sm:text-4xl font-bold tracking-tight">
              {product.name}
            </h1>
            {product.rating !== null && (
              <div className="flex items-center gap-2 text-xs">
                <Star className="h-4 w-4 fill-amber-400 text-amber-400" />
                <span className="font-semibold">{product.rating.toFixed(1)}</span>
                <span className="text-muted-foreground">({product.review_count} verified reviews)</span>
              </div>
            )}
          </div>

          <div className="flex items-baseline gap-3">
            <span className="font-display text-3xl font-bold">${product.price.toFixed(2)}</span>
            {product.original_price && (
              <span className="text-base text-muted-foreground line-through">
                ${product.original_price.toFixed(2)}
              </span>
            )}
            {product.discount_percent && (
              <span className="rounded-full bg-violet-600/15 text-violet-600 dark:text-violet-300 px-2.5 py-0.5 text-xs font-semibold">
                Save {product.discount_percent}%
              </span>
            )}
          </div>

          <p className="text-sm text-muted-foreground leading-relaxed">{product.description}</p>

          {/* Variants */}
          {product.variants.length > 0 && (
            <div className="space-y-2">
              <p className="text-xs font-semibold">Select Variant</p>
              <div className="flex flex-wrap gap-2">
                {product.variants.map((v) => (
                  <button
                    key={v}
                    type="button"
                    onClick={() => setSelectedVariant(v)}
                    className={`rounded-full px-4 py-1.5 text-xs border transition ${
                      activeVariant === v
                        ? "border-primary bg-primary/10 text-primary font-semibold"
                        : "border-border hover:bg-muted"
                    }`}
                  >
                    {v}
                  </button>
                ))}
              </div>
            </div>
          )}

          {/* Quantity & Stock */}
          <div className="flex items-center gap-4">
            <div className="inline-flex items-center rounded-full border border-border bg-card">
              <button
                type="button"
                aria-label="Decrease quantity"
                onClick={() => setQty((q) => Math.max(1, q - 1))}
                className="px-3.5 py-1.5 text-sm font-bold"
              >
                -
              </button>
              <span className="px-3 text-sm font-semibold">{qty}</span>
              <button
                type="button"
                aria-label="Increase quantity"
                onClick={() => setQty((q) => Math.min(product.stock_qty || 1, q + 1))}
                className="px-3.5 py-1.5 text-sm font-bold"
              >
                +
              </button>
            </div>
            <span className="text-xs text-muted-foreground">
              {product.stock_qty > 0 ? (
                <strong className="text-emerald-600">{product.stock_qty} available in stock</strong>
              ) : (
                <strong className="text-red-500">Currently out of stock</strong>
              )}
            </span>
          </div>

          {/* Actions */}
          <div className="flex flex-wrap gap-3 pt-1">
            <LiquidButton size="lg" disabled={product.stock_qty <= 0} onClick={addToBag}>
              <ShoppingBag className="h-4 w-4" />
              {addedFeedback ? "Added to Bag ✓" : "Add to Cart"}
            </LiquidButton>
            <LiquidButton
              size="lg"
              variant="glass"
              disabled={product.stock_qty <= 0}
              onClick={() => {
                addToBag();
                navigate("/checkout");
              }}
            >
              Buy Now
            </LiquidButton>
            <button
              type="button"
              aria-label="Toggle wishlist"
              onClick={() => toggleLocalWishlist(product.id)}
              className="h-12 w-12 rounded-full liquid-glass flex items-center justify-center"
            >
              <Heart className={`h-5 w-5 ${isWishlisted ? "fill-violet-600 text-violet-600" : ""}`} />
            </button>
          </div>

          {/* Specifications */}
          {Object.keys(product.specs).length > 0 && (
            <GlassCard className="p-5 space-y-3">
              <h2 className="text-xs font-bold uppercase tracking-wider text-muted-foreground">
                Technical Specifications
              </h2>
              <div className="grid grid-cols-2 gap-y-2 gap-x-4 text-xs">
                {Object.entries(product.specs).map(([k, v]) => (
                  <React.Fragment key={k}>
                    <span className="text-muted-foreground">{k}</span>
                    <span className="font-medium text-right">{String(v)}</span>
                  </React.Fragment>
                ))}
              </div>
            </GlassCard>
          )}

          {/* Shipping & Refund Highlights */}
          <div className="grid sm:grid-cols-2 gap-3 text-xs">
            <GlassCard className="p-4 flex gap-3 items-start">
              <Truck className="h-4 w-4 text-primary shrink-0 mt-0.5" />
              <div>
                <p className="font-semibold">Shipping Policy</p>
                <p className="text-muted-foreground mt-0.5">
                  Free Standard Ground on orders $75+. Express 2-day and Next-Day options at checkout.
                </p>
              </div>
            </GlassCard>
            <GlassCard className="p-4 flex gap-3 items-start">
              <ShieldCheck className="h-4 w-4 text-primary shrink-0 mt-0.5" />
              <div>
                <p className="font-semibold">Refund Guarantee</p>
                <p className="text-muted-foreground mt-0.5">
                  100% refund on unshipped cancellations and 30-day returns on delivered items.
                </p>
              </div>
            </GlassCard>
          </div>
        </div>
      </div>

      {/* Related Products */}
      {(detailQ.data?.related_products || []).length > 0 && (
        <section className="space-y-4">
          <h2 className="font-display text-2xl font-bold">Related Products</h2>
          <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
            {detailQ.data!.related_products.map((rel) => (
              <ProductCard key={rel.id} product={rel} />
            ))}
          </div>
        </section>
      )}

      {recentlyViewedIds.length > 1 && (
        <p className="text-xs text-muted-foreground">
          Recently viewed {recentlyViewedIds.length} product(s) in this session.
        </p>
      )}
    </div>
  );
}
