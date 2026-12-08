import React, { useState } from "react";
import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { motion, useReducedMotion } from "framer-motion";
import { ArrowRight, ShieldCheck, Sparkles, Truck, Zap } from "lucide-react";
import { storeApi } from "@/api/client";
import { GlassCard, LiquidButton, LiquidReveal, Skeleton } from "@/components/ui/liquid";
import { ProductCard } from "@/components/store/ProductCard";
import { QuickViewModal } from "@/components/store/QuickViewModal";
import type { CatalogResponse, CategorySummary, StoreProduct } from "@/types";

const CATEGORY_META: Record<string, string> = {
  Electronics: "/images/prod-electronics.jpg",
  Fashion: "/images/prod-fashion.jpg",
  "Home & Living": "/images/prod-home.jpg",
  "Beauty & Personal Care": "/images/prod-beauty.jpg",
  "Sports & Outdoors": "/images/prod-outdoors.jpg",
  "Watches & Accessories": "/images/prod-watch.jpg",
};

export function HomePage() {
  const reduced = useReducedMotion();
  const [quickView, setQuickView] = useState<StoreProduct | null>(null);
  const [toastMsg, setToastMsg] = useState("");
  const [email, setEmail] = useState("");
  const [subStatus, setSubStatus] = useState("");

  const featuredQ = useQuery({
    queryKey: ["store-featured"],
    queryFn: () => storeApi<CatalogResponse>("/storefront/catalog?featured=true&page_size=4"),
  });

  const arrivalsQ = useQuery({
    queryKey: ["store-arrivals"],
    queryFn: () => storeApi<CatalogResponse>("/storefront/catalog?new_arrival=true&page_size=8"),
  });

  const categoriesQ = useQuery({
    queryKey: ["store-categories"],
    queryFn: () => storeApi<CategorySummary[]>("/storefront/categories"),
  });

  const notify = (msg: string) => {
    setToastMsg(msg);
    setTimeout(() => setToastMsg(""), 3000);
  };

  const handleSubscribe = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await storeApi("/storefront/newsletter", {
        method: "POST",
        body: JSON.stringify({ email }),
      });
      setEmail("");
      setSubStatus("You're on the NovaRetail private release list.");
    } catch {
      setSubStatus("Please provide a valid email address.");
    }
  };

  return (
    <div className="space-y-20 pb-10">
      {toastMsg && (
        <div className="fixed top-20 right-6 z-50 liquid-glass rounded-full px-4 py-2 text-xs font-semibold text-primary">
          {toastMsg}
        </div>
      )}

      {/* Cinematic Liquid Hero */}
      <section className="mx-auto max-w-7xl px-4 sm:px-6 pt-6">
        <div className="relative overflow-hidden rounded-[2rem] border border-white/15 bg-slate-950 text-white min-h-[520px] flex items-center">
          <img
            src="/images/hero-liquid.jpg"
            alt="NovaRetail Liquid Atelier Collection"
            className="absolute inset-0 h-full w-full object-cover opacity-75"
          />
          <div className="absolute inset-0 bg-gradient-to-r from-slate-950/90 via-slate-950/60 to-transparent" />

          {/* Ambient animated orbs */}
          {!reduced && (
            <motion.div
              animate={{ y: [0, -14, 0], opacity: [0.4, 0.7, 0.4] }}
              transition={{ duration: 7, repeat: Infinity, ease: "easeInOut" }}
              className="absolute -top-16 right-16 h-64 w-64 rounded-full bg-violet-600/30 blur-3xl pointer-events-none"
            />
          )}

          <div className="relative z-10 max-w-2xl p-8 sm:p-14 space-y-6">
            <motion.div
              initial={reduced ? undefined : { opacity: 0, y: 12 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.5 }}
              className="inline-flex items-center gap-2 rounded-full bg-white/10 backdrop-blur-md border border-white/20 px-3.5 py-1 text-xs font-medium"
            >
              <Sparkles className="h-3.5 w-3.5 text-sky-400" />
              Discover More. Experience Better.
            </motion.div>

            <motion.h1
              initial={reduced ? undefined : { opacity: 0, y: 18 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.6, delay: 0.08 }}
              className="font-display text-4xl sm:text-6xl font-bold tracking-tight leading-[1.05]"
            >
              Precision Form.{" "}
              <span className="bg-gradient-to-r from-violet-300 to-sky-300 bg-clip-text text-transparent">
                Fluid Commerce.
              </span>
            </motion.h1>

            <motion.p
              initial={reduced ? undefined : { opacity: 0, y: 18 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.6, delay: 0.16 }}
              className="text-sm sm:text-base text-slate-300 leading-relaxed max-w-xl"
            >
              Explore NovaRetail’s curated collection of flagship acoustics, architectural fashion,
              smart living objects, and botanical skincare—backed by real-time inventory and AI concierge care.
            </motion.p>

            <motion.div
              initial={reduced ? undefined : { opacity: 0, y: 16 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.6, delay: 0.24 }}
              className="flex flex-wrap gap-3 pt-1"
            >
              <Link to="/shop?featured=true">
                <LiquidButton size="lg">
                  Shop Collection
                  <ArrowRight className="h-4 w-4" />
                </LiquidButton>
              </Link>
              <Link to="/shop">
                <LiquidButton
                  size="lg"
                  variant="glass"
                  className="text-white border-white/25 bg-white/10 hover:bg-white/20"
                >
                  Explore Products
                </LiquidButton>
              </Link>
            </motion.div>
          </div>

          {/* Floating Translucent Stat Accent */}
          <div className="hidden lg:block absolute right-8 bottom-8 z-10 w-64 rounded-2xl bg-white/10 backdrop-blur-xl border border-white/20 p-4 text-xs space-y-1">
            <p className="text-sky-300 font-semibold">Live Dispatch Guarantee</p>
            <p className="text-slate-200 leading-relaxed">
              Orders before 2:00 PM EST ship same business day with full 30-day transparent returns.
            </p>
          </div>
        </div>
      </section>

      {/* Featured Categories */}
      <section className="mx-auto max-w-7xl px-4 sm:px-6 space-y-6">
        <LiquidReveal className="flex items-end justify-between">
          <div>
            <p className="text-xs uppercase tracking-widest text-primary font-semibold">Curated Worlds</p>
            <h2 className="font-display text-2xl sm:text-3xl font-bold mt-1">Shop by Category</h2>
          </div>
          <Link to="/shop" className="text-xs font-semibold text-primary hover:underline">
            All categories →
          </Link>
        </LiquidReveal>

        <div className="grid gap-4 grid-cols-2 md:grid-cols-3 lg:grid-cols-6">
          {(categoriesQ.data || Object.keys(CATEGORY_META).map((name) => ({ name, count: 6, image_url: CATEGORY_META[name] }))).map(
            (cat) => (
              <Link
                key={cat.name}
                to={`/shop?category=${encodeURIComponent(cat.name)}`}
                className="group"
              >
                <GlassCard hoverable className="p-3 text-center space-y-2.5 h-full">
                  <div className="aspect-square rounded-xl overflow-hidden bg-muted/40">
                    <img
                      src={cat.image_url || CATEGORY_META[cat.name] || "/images/prod-electronics.jpg"}
                      alt={cat.name}
                      loading="lazy"
                      className="h-full w-full object-cover transition-transform duration-500 group-hover:scale-105"
                    />
                  </div>
                  <div>
                    <p className="text-xs font-semibold leading-tight">{cat.name}</p>
                    <p className="text-[11px] text-muted-foreground">{cat.count} pieces</p>
                  </div>
                </GlassCard>
              </Link>
            )
          )}
        </div>
      </section>

      {/* Featured Products */}
      <section className="mx-auto max-w-7xl px-4 sm:px-6 space-y-6">
        <LiquidReveal className="flex items-end justify-between">
          <div>
            <p className="text-xs uppercase tracking-widest text-primary font-semibold">Signature Edit</p>
            <h2 className="font-display text-2xl sm:text-3xl font-bold mt-1">Featured Objects</h2>
          </div>
          <Link to="/shop?featured=true" className="text-xs font-semibold text-primary hover:underline">
            View collection →
          </Link>
        </LiquidReveal>

        {featuredQ.isLoading ? (
          <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-4">
            {Array.from({ length: 4 }).map((_, i) => (
              <Skeleton key={i} className="h-80" />
            ))}
          </div>
        ) : (
          <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-4">
            {(featuredQ.data?.items || []).map((p) => (
              <ProductCard
                key={p.id}
                product={p}
                onQuickView={setQuickView}
                onAdded={notify}
              />
            ))}
          </div>
        )}
      </section>

      {/* Editorial Promotional Banner */}
      <section className="mx-auto max-w-7xl px-4 sm:px-6">
        <LiquidReveal>
          <div className="liquid-glass rounded-3xl p-8 sm:p-12 grid gap-8 md:grid-cols-2 items-center bg-gradient-to-br from-violet-600/10 via-transparent to-sky-500/10">
            <div className="space-y-4">
              <span className="inline-block rounded-full bg-primary/15 text-primary px-3 py-1 text-xs font-semibold">
                Winter Solstice Capsule
              </span>
              <h2 className="font-display text-3xl sm:text-4xl font-bold tracking-tight">
                Engineered Calm for Every Space
              </h2>
              <p className="text-sm text-muted-foreground leading-relaxed">
                Pair our flagship AudioGear acoustics with AuraSmart climate intelligence.
                Apply code <strong className="text-foreground">LIQUID15</strong> at checkout for 15% off seasonal editions.
              </p>
              <Link to="/shop?sort=popularity" className="inline-block pt-1">
                <LiquidButton>Explore Seasonal Capsule</LiquidButton>
              </Link>
            </div>
            <div className="grid grid-cols-2 gap-4">
              <img
                src="/images/prod-home.jpg"
                alt="Home & Living Atelier"
                loading="lazy"
                className="rounded-2xl aspect-square object-cover shadow-md"
              />
              <img
                src="/images/prod-watch.jpg"
                alt="ChronoFit Wearable"
                loading="lazy"
                className="rounded-2xl aspect-square object-cover shadow-md mt-6"
              />
            </div>
          </div>
        </LiquidReveal>
      </section>

      {/* New Arrivals */}
      <section className="mx-auto max-w-7xl px-4 sm:px-6 space-y-6">
        <LiquidReveal className="flex items-end justify-between">
          <div>
            <p className="text-xs uppercase tracking-widest text-primary font-semibold">Just Landed</p>
            <h2 className="font-display text-2xl sm:text-3xl font-bold mt-1">New Arrivals</h2>
          </div>
          <Link to="/shop?new_arrival=true" className="text-xs font-semibold text-primary hover:underline">
            Shop all arrivals →
          </Link>
        </LiquidReveal>

        <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-4">
          {(arrivalsQ.data?.items || []).slice(0, 4).map((p) => (
            <ProductCard key={p.id} product={p} onQuickView={setQuickView} onAdded={notify} />
          ))}
        </div>
      </section>

      {/* Brand Experience Section */}
      <section className="mx-auto max-w-7xl px-4 sm:px-6">
        <div className="grid gap-4 md:grid-cols-3">
          <GlassCard className="p-6 space-y-2">
            <Truck className="h-5 w-5 text-primary" />
            <h3 className="font-display text-base font-bold">Express Dispatch</h3>
            <p className="text-xs text-muted-foreground leading-relaxed">
              Free standard shipping on orders $75+ and same-day dispatch before 2 PM EST.
            </p>
          </GlassCard>
          <GlassCard className="p-6 space-y-2">
            <ShieldCheck className="h-5 w-5 text-primary" />
            <h3 className="font-display text-base font-bold">30-Day Effortless Returns</h3>
            <p className="text-xs text-muted-foreground leading-relaxed">
              Instant pre-shipment cancellations and prepaid labels on damaged or defective items.
            </p>
          </GlassCard>
          <GlassCard className="p-6 space-y-2">
            <Zap className="h-5 w-5 text-primary" />
            <h3 className="font-display text-base font-bold">AI Concierge + Human Care</h3>
            <p className="text-xs text-muted-foreground leading-relaxed">
              Real-time product specs, order tracking, and human-verified support powered by ClientOps AI.
            </p>
          </GlassCard>
        </div>
      </section>

      {/* Newsletter */}
      <section className="mx-auto max-w-3xl px-4 sm:px-6 text-center">
        <GlassCard className="p-8 sm:p-10 space-y-4">
          <h2 className="font-display text-2xl font-bold">Join the NovaRetail Atelier</h2>
          <p className="text-xs text-muted-foreground">
            Receive early access to studio editions and seasonal member privileges.
          </p>
          <form onSubmit={handleSubscribe} className="flex flex-col sm:flex-row gap-2 max-w-md mx-auto">
            <input
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="Enter your email address"
              className="flex-1 rounded-full border border-border bg-background px-4 py-2.5 text-xs"
            />
            <LiquidButton type="submit">Subscribe</LiquidButton>
          </form>
          {subStatus && <p className="text-xs text-emerald-600 font-medium">{subStatus}</p>}
        </GlassCard>
      </section>

      <QuickViewModal product={quickView} onClose={() => setQuickView(null)} />
    </div>
  );
}
