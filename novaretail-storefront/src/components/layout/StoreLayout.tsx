import React, { useEffect, useState } from "react";
import { Link, NavLink, Outlet, useNavigate } from "react-router-dom";
import { motion } from "framer-motion";
import {
  Heart,
  Menu,
  Moon,
  Search,
  ShoppingBag,
  Sun,
  User,
  X,
} from "lucide-react";
import { storeApi } from "@/api/client";
import { useCartStore } from "@/hooks/useCartStore";
import { useStoreAuth } from "@/hooks/useAuth";
import { NovaLogo } from "@/components/ui/liquid";
import { FloatingAIAssistant } from "@/components/assistant/FloatingAIAssistant";

export function StoreLayout() {
  const navigate = useNavigate();
  const { user } = useStoreAuth();
  const cartItems = useCartStore((s) => s.items);
  const wishlistIds = useCartStore((s) => s.localWishlistIds);
  const cartCount = cartItems.reduce((acc, i) => acc + i.quantity, 0);

  const [dark, setDark] = useState(() => localStorage.getItem("novaretail_theme") === "dark");
  const [mobileOpen, setMobileOpen] = useState(false);
  const [searchTerm, setSearchTerm] = useState("");
  const [footerEmail, setFooterEmail] = useState("");
  const [newsletterMsg, setNewsletterMsg] = useState("");

  useEffect(() => {
    document.documentElement.classList.toggle("dark", dark);
    localStorage.setItem("novaretail_theme", dark ? "dark" : "light");
  }, [dark]);

  const handleSearch = (e: React.FormEvent) => {
    e.preventDefault();
    navigate(searchTerm.trim() ? `/shop?search=${encodeURIComponent(searchTerm.trim())}` : "/shop");
    setMobileOpen(false);
  };

  const handleNewsletter = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await storeApi("/storefront/newsletter", {
        method: "POST",
        body: JSON.stringify({ email: footerEmail }),
      });
      setFooterEmail("");
      setNewsletterMsg("Subscribed to NovaRetail Atelier updates.");
    } catch {
      setNewsletterMsg("Please enter a valid email address.");
    }
  };

  const navLinks = [
    { to: "/", label: "Home" },
    { to: "/shop", label: "Shop" },
    { to: "/shop?view=categories", label: "Categories" },
    { to: "/shop?new_arrival=true", label: "New Arrivals" },
    { to: "/shop?featured=true", label: "Collections" },
    { to: "/support", label: "Support" },
  ];

  return (
    <div className="min-h-screen flex flex-col bg-background text-foreground liquid-ambient-bg">
      {/* Announcement Bar */}
      <div className="bg-gradient-to-r from-violet-700 via-indigo-700 to-sky-600 text-white text-[11px] font-medium py-1.5 px-4 text-center">
        Free Standard Shipping on orders $75+ • Use code <strong>NOVA10</strong> for 10% off • Winter Liquid Atelier Collection Now Live
      </div>

      {/* Sticky Liquid Glass Navbar */}
      <header className="sticky top-0 z-30 px-3 sm:px-6 pt-3">
        <div className="mx-auto max-w-7xl liquid-glass rounded-2xl px-4 py-2.5 flex items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <button
              aria-label="Open menu"
              onClick={() => setMobileOpen(true)}
              className="lg:hidden p-1.5 rounded-lg hover:bg-muted"
            >
              <Menu className="h-5 w-5" />
            </button>
            <Link to="/" aria-label="NovaRetail Home">
              <NovaLogo />
            </Link>
          </div>

          <nav className="hidden lg:flex items-center gap-5 text-sm font-medium" aria-label="Storefront navigation">
            {navLinks.map((lnk) => (
              <NavLink
                key={lnk.label}
                to={lnk.to}
                className={({ isActive }) =>
                  `transition-colors hover:text-primary ${
                    isActive && lnk.to === "/" ? "text-primary font-semibold" : "text-muted-foreground"
                  }`
                }
              >
                {lnk.label}
              </NavLink>
            ))}
          </nav>

          <div className="flex items-center gap-2">
            <form onSubmit={handleSearch} className="hidden md:flex items-center relative">
              <Search className="h-3.5 w-3.5 absolute left-3 text-muted-foreground" />
              <input
                value={searchTerm}
                onChange={(e) => setSearchTerm(e.target.value)}
                placeholder="Search products..."
                aria-label="Search products"
                className="h-9 w-44 lg:w-56 rounded-full border border-border bg-background/70 pl-8 pr-3 text-xs focus:outline-none focus:ring-2 focus:ring-primary/40"
              />
            </form>

            <button
              aria-label="Toggle theme"
              onClick={() => setDark((d) => !d)}
              className="p-2 rounded-full hover:bg-muted transition"
            >
              {dark ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
            </button>

            <Link
              to="/account?tab=wishlist"
              aria-label="Wishlist"
              className="relative p-2 rounded-full hover:bg-muted transition"
            >
              <Heart className="h-4 w-4" />
              {wishlistIds.length > 0 && (
                <span className="absolute -top-0.5 -right-0.5 h-4 w-4 rounded-full bg-violet-600 text-[10px] font-bold text-white flex items-center justify-center">
                  {wishlistIds.length}
                </span>
              )}
            </Link>

            <Link
              to="/account"
              aria-label="Customer Account"
              className="flex items-center gap-1.5 rounded-full px-2.5 py-1.5 hover:bg-muted text-xs font-medium transition"
            >
              <User className="h-4 w-4" />
              <span className="hidden sm:inline">{user ? user.full_name.split(" ")[0] : "Account"}</span>
            </Link>

            <Link
              to="/cart"
              aria-label="Shopping Bag"
              className="relative flex items-center gap-1.5 rounded-full bg-foreground text-background px-3 py-1.5 text-xs font-semibold hover:bg-violet-600 hover:text-white transition"
            >
              <ShoppingBag className="h-4 w-4" />
              <motion.span
                key={cartCount}
                initial={{ scale: 0.7 }}
                animate={{ scale: 1 }}
                transition={{ type: "spring", stiffness: 350, damping: 18 }}
              >
                {cartCount}
              </motion.span>
            </Link>
          </div>
        </div>
      </header>

      {/* Mobile Menu Drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 lg:hidden flex">
          <div className="fixed inset-0 bg-black/50" onClick={() => setMobileOpen(false)} />
          <div className="relative z-10 w-72 liquid-glass h-full p-5 flex flex-col gap-5">
            <div className="flex items-center justify-between">
              <NovaLogo />
              <button aria-label="Close mobile menu" onClick={() => setMobileOpen(false)}>
                <X className="h-5 w-5" />
              </button>
            </div>
            <form onSubmit={handleSearch} className="relative">
              <Search className="h-3.5 w-3.5 absolute left-3 top-3 text-muted-foreground" />
              <input
                value={searchTerm}
                onChange={(e) => setSearchTerm(e.target.value)}
                placeholder="Search products..."
                className="h-9 w-full rounded-full border border-border bg-background pl-8 pr-3 text-xs"
              />
            </form>
            <div className="flex flex-col gap-2">
              {navLinks.map((lnk) => (
                <Link
                  key={lnk.label}
                  to={lnk.to}
                  onClick={() => setMobileOpen(false)}
                  className="rounded-xl px-3 py-2 text-sm font-medium hover:bg-muted"
                >
                  {lnk.label}
                </Link>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* Page Body */}
      <main className="flex-1">
        <Outlet />
      </main>

      {/* Footer */}
      <footer className="mt-20 border-t border-border bg-card/60 backdrop-blur">
        <div className="mx-auto max-w-7xl px-6 py-14 grid gap-10 md:grid-cols-4">
          <div className="space-y-3">
            <NovaLogo />
            <p className="text-xs text-muted-foreground leading-relaxed">
              Discover More. Experience Better. Precision-crafted electronics, editorial fashion,
              and intelligent home essentials backed by ClientOps AI.
            </p>
          </div>

          <div className="space-y-2 text-xs">
            <p className="font-semibold text-sm">Customer Care</p>
            <div className="flex flex-col gap-1.5 text-muted-foreground">
              <Link to="/support" className="hover:text-primary">Customer Support</Link>
              <Link to="/orders/NR-202601" className="hover:text-primary">Track an Order</Link>
              <Link to="/policies/shipping" className="hover:text-primary">Shipping Policy</Link>
              <Link to="/policies/refund" className="hover:text-primary">Refund Policy</Link>
            </div>
          </div>

          <div className="space-y-2 text-xs">
            <p className="font-semibold text-sm">Legal &amp; Company</p>
            <div className="flex flex-col gap-1.5 text-muted-foreground">
              <Link to="/policies/about" className="hover:text-primary">About NovaRetail</Link>
              <Link to="/policies/privacy" className="hover:text-primary">Privacy Policy</Link>
              <Link to="/policies/terms" className="hover:text-primary">Terms of Service</Link>
              <a href="https://instagram.com" target="_blank" rel="noreferrer" className="hover:text-primary">
                Instagram • X • LinkedIn
              </a>
            </div>
          </div>

          <div className="space-y-3">
            <p className="font-semibold text-sm">Stay in the Know</p>
            <form onSubmit={handleNewsletter} className="flex gap-2">
              <input
                type="email"
                required
                value={footerEmail}
                onChange={(e) => setFooterEmail(e.target.value)}
                placeholder="you@example.com"
                className="flex-1 rounded-full border border-border bg-background px-3.5 py-2 text-xs"
              />
              <button
                type="submit"
                className="rounded-full bg-primary px-4 py-2 text-xs font-semibold text-white hover:brightness-110"
              >
                Join
              </button>
            </form>
            {newsletterMsg && <p className="text-[11px] text-emerald-600">{newsletterMsg}</p>}
          </div>
        </div>
        <div className="border-t border-border py-4 px-6 text-center text-[11px] text-muted-foreground">
          © 2026 NovaRetail Commerce • Powered by ClientOps AI
        </div>
      </footer>

      <FloatingAIAssistant />
    </div>
  );
}
