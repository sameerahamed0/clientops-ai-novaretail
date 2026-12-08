import React from "react";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import App from "../App";
import { useCartStore } from "../hooks/useCartStore";

const MOCK_PRODUCT = {
  id: "prod-1",
  sku: "NR-SKU-1000",
  name: "AudioGear Pro Wireless Headphones",
  category: "Electronics",
  price: 199.99,
  original_price: 249.0,
  discount_percent: 20,
  stock_qty: 24,
  is_active: true,
  description: "Flagship spatial-audio wireless headphones.",
  image_url: "/images/prod-electronics.jpg",
  gallery: ["/images/prod-electronics.jpg"],
  specs: { Battery: "42 hours" },
  variants: ["Obsidian Black", "Lunar Silver"],
  rating: 4.8,
  review_count: 142,
  is_featured: true,
  is_new_arrival: true,
  created_at: new Date().toISOString(),
};

describe("NovaRetail Liquid Commerce Storefront", () => {
  beforeEach(() => {
    localStorage.clear();
    useCartStore.getState().clearCart();
    vi.stubGlobal(
      "fetch",
      vi.fn(async (url: string) => {
        if (url.includes("/storefront/categories")) {
          return new Response(
            JSON.stringify([{ name: "Electronics", count: 6, image_url: "/images/prod-electronics.jpg" }]),
            { status: 200 }
          );
        }
        if (url.includes("/storefront/catalog/prod-1")) {
          return new Response(
            JSON.stringify({ product: MOCK_PRODUCT, related_products: [] }),
            { status: 200 }
          );
        }
        if (url.includes("/storefront/catalog")) {
          return new Response(
            JSON.stringify({ items: [MOCK_PRODUCT], total: 1, page: 1, page_size: 12, total_pages: 1 }),
            { status: 200 }
          );
        }
        if (url.includes("/storefront/cart/estimate")) {
          return new Response(
            JSON.stringify({
              items: [{ ...MOCK_PRODUCT, product_id: "prod-1", variant: "Obsidian Black", qty: 1, unit_price: 199.99, line_total: 199.99 }],
              subtotal: 199.99,
              discount_code: null,
              discount_amount: 0,
              shipping_cost: 0,
              total: 199.99,
              delivery_method: "standard",
              stock_errors: [],
            }),
            { status: 200 }
          );
        }
        return new Response(JSON.stringify({}), { status: 200 });
      })
    );
  });

  it("renders homepage hero, categories, and featured products", async () => {
    render(<App />);
    await waitFor(() => {
      expect(screen.getByText(/Fluid Commerce/i)).toBeInTheDocument();
      expect(screen.getAllByText(/AudioGear Pro Wireless Headphones/i).length).toBeGreaterThan(0);
    });
  });

  it("adds item to cart via Zustand store and updates quantity", () => {
    useCartStore.getState().addItem({
      product_id: MOCK_PRODUCT.id,
      name: MOCK_PRODUCT.name,
      price: MOCK_PRODUCT.price,
      image_url: MOCK_PRODUCT.image_url,
      variant: "Obsidian Black",
      quantity: 1,
      stock_qty: 24,
    });
    expect(useCartStore.getState().items).toHaveLength(1);
    useCartStore.getState().updateQty("prod-1", "Obsidian Black", 3);
    expect(useCartStore.getState().items[0].quantity).toBe(3);
  });

  it("opens floating AI Shopping Concierge widget", async () => {
    render(<App />);
    const btn = await screen.findByLabelText("Open AI Shopping Assistant");
    fireEvent.click(btn);
    expect(screen.getByText("NovaRetail AI Concierge")).toBeInTheDocument();
  });
});
