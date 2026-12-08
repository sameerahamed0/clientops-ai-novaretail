import { create } from "zustand";
import { persist } from "zustand/middleware";

export interface LocalCartLine {
  product_id: string;
  name: string;
  price: number;
  image_url: string;
  variant: string;
  quantity: number;
  stock_qty: number;
}

interface CartStoreState {
  items: LocalCartLine[];
  recentlyViewedIds: string[];
  localWishlistIds: string[];
  discountCode: string;
  deliveryMethod: "standard" | "express" | "priority";
  addItem: (line: LocalCartLine) => void;
  updateQty: (productId: string, variant: string, quantity: number) => void;
  removeItem: (productId: string, variant: string) => void;
  clearCart: () => void;
  setDiscountCode: (code: string) => void;
  setDeliveryMethod: (method: "standard" | "express" | "priority") => void;
  recordRecentlyViewed: (productId: string) => void;
  toggleLocalWishlist: (productId: string) => void;
}

export const useCartStore = create<CartStoreState>()(
  persist(
    (set) => ({
      items: [],
      recentlyViewedIds: [],
      localWishlistIds: [],
      discountCode: "",
      deliveryMethod: "standard",
      addItem: (line) =>
        set((state) => {
          const idx = state.items.findIndex(
            (i) => i.product_id === line.product_id && i.variant === line.variant
          );
          if (idx >= 0) {
            const copy = [...state.items];
            copy[idx] = {
              ...copy[idx],
              quantity: Math.min(line.stock_qty, copy[idx].quantity + line.quantity),
            };
            return { items: copy };
          }
          return { items: [...state.items, line] };
        }),
      updateQty: (productId, variant, quantity) =>
        set((state) => ({
          items:
            quantity <= 0
              ? state.items.filter(
                  (i) => !(i.product_id === productId && i.variant === variant)
                )
              : state.items.map((i) =>
                  i.product_id === productId && i.variant === variant
                    ? { ...i, quantity: Math.min(i.stock_qty, quantity) }
                    : i
                ),
        })),
      removeItem: (productId, variant) =>
        set((state) => ({
          items: state.items.filter(
            (i) => !(i.product_id === productId && i.variant === variant)
          ),
        })),
      clearCart: () => set({ items: [], discountCode: "" }),
      setDiscountCode: (discountCode) => set({ discountCode }),
      setDeliveryMethod: (deliveryMethod) => set({ deliveryMethod }),
      recordRecentlyViewed: (productId) =>
        set((state) => ({
          recentlyViewedIds: [
            productId,
            ...state.recentlyViewedIds.filter((id) => id !== productId),
          ].slice(0, 6),
        })),
      toggleLocalWishlist: (productId) =>
        set((state) => ({
          localWishlistIds: state.localWishlistIds.includes(productId)
            ? state.localWishlistIds.filter((id) => id !== productId)
            : [productId, ...state.localWishlistIds],
        })),
    }),
    { name: "novaretail-cart-storage" }
  )
);
