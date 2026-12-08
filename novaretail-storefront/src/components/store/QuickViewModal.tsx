import React, { useState } from "react";
import { Link } from "react-router-dom";
import { AnimatePresence, motion } from "framer-motion";
import { ShoppingBag, X } from "lucide-react";
import { useCartStore } from "@/hooks/useCartStore";
import { LiquidButton } from "@/components/ui/liquid";
import type { StoreProduct } from "@/types";

export function QuickViewModal({
  product,
  onClose,
}: {
  product: StoreProduct | null;
  onClose: () => void;
}) {
  const addItem = useCartStore((s) => s.addItem);
  const [variant, setVariant] = useState("");

  if (!product) return null;
  const activeVariant = variant || product.variants[0] || "Standard";

  return (
    <AnimatePresence>
      <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          onClick={onClose}
          className="fixed inset-0 bg-black/55 backdrop-blur-sm"
        />
        <motion.div
          role="dialog"
          aria-modal="true"
          aria-label={product.name}
          initial={{ opacity: 0, scale: 0.95, y: 12 }}
          animate={{ opacity: 1, scale: 1, y: 0 }}
          exit={{ opacity: 0, scale: 0.95, y: 12 }}
          className="relative z-10 w-full max-w-2xl liquid-glass rounded-3xl overflow-hidden grid md:grid-cols-2"
        >
          <button
            aria-label="Close quick view"
            onClick={onClose}
            className="absolute right-4 top-4 z-20 flex h-8 w-8 items-center justify-center rounded-full liquid-glass"
          >
            <X className="h-4 w-4" />
          </button>

          <div className="aspect-square bg-muted/40">
            <img
              src={product.image_url}
              alt={product.name}
              className="h-full w-full object-cover"
            />
          </div>

          <div className="p-6 flex flex-col justify-between space-y-4">
            <div className="space-y-3">
              <p className="text-xs uppercase tracking-wider text-muted-foreground">
                {product.category} • {product.sku}
              </p>
              <h2 className="font-display text-xl font-bold">{product.name}</h2>
              <div className="flex items-baseline gap-2.5">
                <span className="font-display text-2xl font-bold">
                  ${product.price.toFixed(2)}
                </span>
                {product.original_price && (
                  <span className="text-sm text-muted-foreground line-through">
                    ${product.original_price.toFixed(2)}
                  </span>
                )}
              </div>
              <p className="text-xs leading-relaxed text-muted-foreground">
                {product.description}
              </p>
              {product.variants.length > 0 && (
                <div>
                  <p className="text-xs font-semibold mb-1.5">Variant</p>
                  <div className="flex flex-wrap gap-1.5">
                    {product.variants.map((v) => (
                      <button
                        key={v}
                        type="button"
                        onClick={() => setVariant(v)}
                        className={`rounded-full px-3 py-1 text-xs border transition ${
                          activeVariant === v
                            ? "border-primary bg-primary/10 text-primary font-semibold"
                            : "border-border text-muted-foreground"
                        }`}
                      >
                        {v}
                      </button>
                    ))}
                  </div>
                </div>
              )}
              <p className="text-xs text-muted-foreground">
                Availability:{" "}
                <strong className="text-foreground">
                  {product.stock_qty > 0 ? `${product.stock_qty} in stock` : "Out of stock"}
                </strong>
              </p>
            </div>

            <div className="flex flex-col gap-2 pt-2">
              <LiquidButton
                disabled={product.stock_qty <= 0}
                onClick={() => {
                  addItem({
                    product_id: product.id,
                    name: product.name,
                    price: product.price,
                    image_url: product.image_url,
                    variant: activeVariant,
                    quantity: 1,
                    stock_qty: product.stock_qty,
                  });
                  onClose();
                }}
              >
                <ShoppingBag className="h-4 w-4" />
                Add to Bag
              </LiquidButton>
              <Link to={`/products/${product.id}`} onClick={onClose} className="w-full">
                <LiquidButton variant="outline" className="w-full">
                  View Full Details
                </LiquidButton>
              </Link>
            </div>
          </div>
        </motion.div>
      </div>
    </AnimatePresence>
  );
}
