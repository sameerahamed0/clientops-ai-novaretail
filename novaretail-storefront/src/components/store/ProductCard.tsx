import React from "react";
import { Link } from "react-router-dom";
import { Eye, Heart, ShoppingBag, Star } from "lucide-react";
import { motion, useReducedMotion } from "framer-motion";
import { useCartStore } from "@/hooks/useCartStore";
import { useStoreAuth } from "@/hooks/useAuth";
import { storeApi } from "@/api/client";
import type { StoreProduct } from "@/types";

export function ProductCard({
  product,
  onQuickView,
  onAdded,
}: {
  product: StoreProduct;
  onQuickView?: (p: StoreProduct) => void;
  onAdded?: (msg: string) => void;
}) {
  const reduced = useReducedMotion();
  const { user } = useStoreAuth();
  const addItem = useCartStore((s) => s.addItem);
  const localWishlistIds = useCartStore((s) => s.localWishlistIds);
  const toggleLocalWishlist = useCartStore((s) => s.toggleLocalWishlist);

  const isWishlisted = localWishlistIds.includes(product.id);

  const handleQuickAdd = async (e: React.MouseEvent) => {
    e.preventDefault();
    if (product.stock_qty <= 0) return;
    const defaultVariant = product.variants[0] || "Standard";
    addItem({
      product_id: product.id,
      name: product.name,
      price: product.price,
      image_url: product.image_url,
      variant: defaultVariant,
      quantity: 1,
      stock_qty: product.stock_qty,
    });
    if (user) {
      storeApi("/storefront/cart/items", {
        method: "PUT",
        body: JSON.stringify({ product_id: product.id, variant: defaultVariant, quantity: 1 }),
      }).catch(() => {});
    }
    onAdded?.(`Added ${product.name} to bag`);
  };

  const handleWishlist = async (e: React.MouseEvent) => {
    e.preventDefault();
    toggleLocalWishlist(product.id);
    if (user) {
      if (isWishlisted) {
        storeApi(`/storefront/account/wishlist/${product.id}`, { method: "DELETE" }).catch(() => {});
      } else {
        storeApi(`/storefront/account/wishlist/${product.id}`, { method: "POST" }).catch(() => {});
      }
    }
  };

  return (
    <motion.div
      whileHover={reduced ? undefined : { y: -5 }}
      transition={{ duration: 0.25 }}
      className="group liquid-glass rounded-2xl overflow-hidden flex flex-col"
    >
      <div className="relative aspect-square overflow-hidden bg-muted/40">
        <Link to={`/products/${product.id}`} className="block h-full w-full">
          <img
            src={product.image_url}
            alt={product.name}
            loading="lazy"
            className="h-full w-full object-cover transition-transform duration-500 group-hover:scale-105"
          />
        </Link>

        {/* Top Badges */}
        <div className="absolute top-3 left-3 flex flex-col gap-1.5">
          {product.discount_percent && (
            <span className="rounded-full bg-violet-600 px-2.5 py-0.5 text-[11px] font-semibold text-white shadow">
              -{product.discount_percent}%
            </span>
          )}
          {product.is_new_arrival && (
            <span className="rounded-full bg-black/70 backdrop-blur px-2.5 py-0.5 text-[11px] font-medium text-white">
              New
            </span>
          )}
        </div>

        {/* Wishlist & Quick View */}
        <div className="absolute top-3 right-3 flex flex-col gap-2">
          <button
            type="button"
            aria-label={`Toggle wishlist for ${product.name}`}
            onClick={handleWishlist}
            className="flex h-8 w-8 items-center justify-center rounded-full liquid-glass text-foreground hover:scale-105 transition"
          >
            <Heart
              className={`h-4 w-4 ${isWishlisted ? "fill-violet-600 text-violet-600" : ""}`}
            />
          </button>
          {onQuickView && (
            <button
              type="button"
              aria-label={`Quick view ${product.name}`}
              onClick={() => onQuickView(product)}
              className="flex h-8 w-8 items-center justify-center rounded-full liquid-glass text-foreground hover:scale-105 transition opacity-0 group-hover:opacity-100 focus:opacity-100"
            >
              <Eye className="h-4 w-4" />
            </button>
          )}
        </div>

        {/* Quick Add */}
        <div className="absolute inset-x-3 bottom-3 translate-y-2 opacity-0 group-hover:translate-y-0 group-hover:opacity-100 focus-within:translate-y-0 focus-within:opacity-100 transition-all duration-200">
          <button
            type="button"
            disabled={product.stock_qty <= 0}
            onClick={handleQuickAdd}
            className="w-full flex items-center justify-center gap-2 rounded-full bg-foreground/90 text-background py-2 text-xs font-semibold backdrop-blur hover:bg-violet-600 hover:text-white transition disabled:opacity-50"
          >
            <ShoppingBag className="h-3.5 w-3.5" />
            {product.stock_qty > 0 ? "Quick Add" : "Out of Stock"}
          </button>
        </div>
      </div>

      <div className="p-4 flex-1 flex flex-col justify-between gap-2">
        <div>
          <p className="text-[11px] uppercase tracking-wider text-muted-foreground font-medium">
            {product.category}
          </p>
          <Link
            to={`/products/${product.id}`}
            className="mt-1 block text-sm font-semibold leading-snug hover:text-primary transition-colors line-clamp-2"
          >
            {product.name}
          </Link>
        </div>

        <div className="flex items-center justify-between pt-1">
          <div className="flex items-baseline gap-2">
            <span className="font-display text-base font-bold">${product.price.toFixed(2)}</span>
            {product.original_price && (
              <span className="text-xs text-muted-foreground line-through">
                ${product.original_price.toFixed(2)}
              </span>
            )}
          </div>
          {product.rating !== null && (
            <div className="flex items-center gap-1 text-xs text-muted-foreground">
              <Star className="h-3.5 w-3.5 fill-amber-400 text-amber-400" />
              <span className="font-medium text-foreground">{product.rating.toFixed(1)}</span>
              <span>({product.review_count})</span>
            </div>
          )}
        </div>
      </div>
    </motion.div>
  );
}
