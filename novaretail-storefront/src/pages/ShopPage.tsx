import React, { useState } from "react";
import { useSearchParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { Search, SlidersHorizontal } from "lucide-react";
import { storeApi } from "@/api/client";
import { GlassCard, LiquidButton, Skeleton } from "@/components/ui/liquid";
import { ProductCard } from "@/components/store/ProductCard";
import { QuickViewModal } from "@/components/store/QuickViewModal";
import type { CatalogResponse, CategorySummary, StoreProduct } from "@/types";

export function ShopPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const [quickView, setQuickView] = useState<StoreProduct | null>(null);
  const [toastMsg, setToastMsg] = useState("");

  const category = searchParams.get("category") || "";
  const search = searchParams.get("search") || "";
  const sort = searchParams.get("sort") || "featured";
  const minPrice = searchParams.get("min_price") || "";
  const maxPrice = searchParams.get("max_price") || "";
  const inStockOnly = searchParams.get("in_stock") === "true";
  const featuredOnly = searchParams.get("featured") === "true";
  const newArrivalOnly = searchParams.get("new_arrival") === "true";
  const page = Number(searchParams.get("page") || "1");

  const updateParam = (key: string, val: string | null) => {
    const next = new URLSearchParams(searchParams);
    if (!val) next.delete(key);
    else next.set(key, val);
    if (key !== "page") next.set("page", "1");
    setSearchParams(next);
  };

  const categoriesQ = useQuery({
    queryKey: ["store-categories"],
    queryFn: () => storeApi<CategorySummary[]>("/storefront/categories"),
  });

  const catalogQ = useQuery({
    queryKey: [
      "store-catalog",
      category,
      search,
      sort,
      minPrice,
      maxPrice,
      inStockOnly,
      featuredOnly,
      newArrivalOnly,
      page,
    ],
    queryFn: () => {
      const qs = new URLSearchParams({ sort, page: String(page), page_size: "12" });
      if (category) qs.set("category", category);
      if (search) qs.set("search", search);
      if (minPrice) qs.set("min_price", minPrice);
      if (maxPrice) qs.set("max_price", maxPrice);
      if (inStockOnly) qs.set("in_stock_only", "true");
      if (featuredOnly) qs.set("featured", "true");
      if (newArrivalOnly) qs.set("new_arrival", "true");
      return storeApi<CatalogResponse>(`/storefront/catalog?${qs.toString()}`);
    },
  });

  return (
    <div className="mx-auto max-w-7xl px-4 sm:px-6 py-8 space-y-6">
      {toastMsg && (
        <div className="fixed top-20 right-6 z-50 liquid-glass rounded-full px-4 py-2 text-xs font-semibold text-primary">
          {toastMsg}
        </div>
      )}

      <div className="flex flex-col md:flex-row md:items-end justify-between gap-4">
        <div>
          <p className="text-xs uppercase tracking-widest text-primary font-semibold">
            NovaRetail Catalog
          </p>
          <h1 className="font-display text-3xl font-bold mt-1">
            {category || (newArrivalOnly ? "New Arrivals" : featuredOnly ? "Featured Collection" : "All Products")}
          </h1>
          <p className="text-xs text-muted-foreground mt-1">
            {catalogQ.data?.total ?? 0} curated items available
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div className="relative">
            <Search className="h-3.5 w-3.5 absolute left-3 top-3 text-muted-foreground" />
            <input
              value={search}
              onChange={(e) => updateParam("search", e.target.value || null)}
              placeholder="Filter by keyword..."
              className="h-9 rounded-full border border-border bg-card pl-8 pr-3 text-xs"
            />
          </div>
          <select
            aria-label="Sort products"
            value={sort}
            onChange={(e) => updateParam("sort", e.target.value)}
            className="h-9 rounded-full border border-border bg-card px-3 text-xs"
          >
            <option value="featured">Sort: Featured</option>
            <option value="price_asc">Price: Low to High</option>
            <option value="price_desc">Price: High to Low</option>
            <option value="newest">Newest</option>
            <option value="popularity">Popularity</option>
          </select>
        </div>
      </div>

      <div className="grid gap-6 lg:grid-cols-12">
        {/* Sidebar Filters */}
        <GlassCard className="lg:col-span-3 p-5 h-fit space-y-5">
          <div className="flex items-center justify-between">
            <span className="text-xs font-bold flex items-center gap-1.5">
              <SlidersHorizontal className="h-3.5 w-3.5" /> Filters
            </span>
            <button
              type="button"
              onClick={() => setSearchParams({})}
              className="text-[11px] text-primary hover:underline"
            >
              Reset
            </button>
          </div>

          <div className="space-y-1.5">
            <p className="text-xs font-semibold">Category</p>
            <button
              onClick={() => updateParam("category", null)}
              className={`block w-full text-left rounded-lg px-2.5 py-1.5 text-xs ${
                !category ? "bg-primary/10 text-primary font-semibold" : "text-muted-foreground hover:bg-muted"
              }`}
            >
              All Categories
            </button>
            {(categoriesQ.data || []).map((c) => (
              <button
                key={c.name}
                onClick={() => updateParam("category", c.name)}
                className={`flex items-center justify-between w-full text-left rounded-lg px-2.5 py-1.5 text-xs ${
                  category === c.name
                    ? "bg-primary/10 text-primary font-semibold"
                    : "text-muted-foreground hover:bg-muted"
                }`}
              >
                <span>{c.name}</span>
                <span>{c.count}</span>
              </button>
            ))}
          </div>

          <div className="space-y-2">
            <p className="text-xs font-semibold">Price Range ($)</p>
            <div className="grid grid-cols-2 gap-2">
              <input
                type="number"
                min={0}
                placeholder="Min"
                value={minPrice}
                onChange={(e) => updateParam("min_price", e.target.value || null)}
                className="h-8 rounded-lg border border-border bg-background px-2.5 text-xs"
              />
              <input
                type="number"
                min={0}
                placeholder="Max"
                value={maxPrice}
                onChange={(e) => updateParam("max_price", e.target.value || null)}
                className="h-8 rounded-lg border border-border bg-background px-2.5 text-xs"
              />
            </div>
          </div>

          <label className="flex items-center gap-2 text-xs cursor-pointer">
            <input
              type="checkbox"
              checked={inStockOnly}
              onChange={(e) => updateParam("in_stock", e.target.checked ? "true" : null)}
            />
            In Stock Only
          </label>
        </GlassCard>

        {/* Product Grid */}
        <div className="lg:col-span-9 space-y-6">
          {catalogQ.isLoading ? (
            <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
              {Array.from({ length: 6 }).map((_, i) => (
                <Skeleton key={i} className="h-80" />
              ))}
            </div>
          ) : (catalogQ.data?.items || []).length === 0 ? (
            <GlassCard className="p-10 text-center space-y-3">
              <p className="text-sm font-semibold">No products match your filters</p>
              <LiquidButton variant="outline" size="sm" onClick={() => setSearchParams({})}>
                Clear Filters
              </LiquidButton>
            </GlassCard>
          ) : (
            <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
              {(catalogQ.data?.items || []).map((p) => (
                <ProductCard
                  key={p.id}
                  product={p}
                  onQuickView={setQuickView}
                  onAdded={(m) => {
                    setToastMsg(m);
                    setTimeout(() => setToastMsg(""), 2500);
                  }}
                />
              ))}
            </div>
          )}

          {/* Pagination */}
          {catalogQ.data && catalogQ.data.total_pages > 1 && (
            <div className="flex justify-center gap-2 pt-2">
              {Array.from({ length: catalogQ.data.total_pages }).map((_, i) => {
                const pNum = i + 1;
                return (
                  <button
                    key={pNum}
                    onClick={() => updateParam("page", String(pNum))}
                    className={`h-8 w-8 rounded-full text-xs font-semibold transition ${
                      page === pNum ? "bg-primary text-white" : "liquid-glass hover:bg-muted"
                    }`}
                  >
                    {pNum}
                  </button>
                );
              })}
            </div>
          )}
        </div>
      </div>

      <QuickViewModal product={quickView} onClose={() => setQuickView(null)} />
    </div>
  );
}
