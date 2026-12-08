import React, { Suspense, lazy } from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { StoreAuthProvider } from "@/hooks/useAuth";
import { Skeleton, StoreErrorBoundary } from "@/components/ui/liquid";
import { StoreLayout } from "@/components/layout/StoreLayout";

const HomePage = lazy(() => import("@/pages/HomePage").then((m) => ({ default: m.HomePage })));
const ShopPage = lazy(() => import("@/pages/ShopPage").then((m) => ({ default: m.ShopPage })));
const ProductDetailPage = lazy(() =>
  import("@/pages/ProductDetailPage").then((m) => ({ default: m.ProductDetailPage }))
);
const CartPage = lazy(() => import("@/pages/CartPage").then((m) => ({ default: m.CartPage })));
const CheckoutPage = lazy(() =>
  import("@/pages/CheckoutPage").then((m) => ({ default: m.CheckoutPage }))
);
const AccountPage = lazy(() =>
  import("@/pages/AccountPage").then((m) => ({ default: m.AccountPage }))
);
const OrderTrackingPage = lazy(() =>
  import("@/pages/OrderTrackingPage").then((m) => ({ default: m.OrderTrackingPage }))
);
const SupportPage = lazy(() =>
  import("@/pages/SupportPage").then((m) => ({ default: m.SupportPage }))
);
const PolicyPage = lazy(() =>
  import("@/pages/PolicyPage").then((m) => ({ default: m.PolicyPage }))
);

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      retry: 1,
      staleTime: 20_000,
    },
  },
});

function RouteLoader() {
  return (
    <div className="mx-auto max-w-7xl px-6 py-12 space-y-6">
      <Skeleton className="h-64" />
      <div className="grid gap-4 sm:grid-cols-4">
        <Skeleton className="h-52" />
        <Skeleton className="h-52" />
        <Skeleton className="h-52" />
        <Skeleton className="h-52" />
      </div>
    </div>
  );
}

export function App() {
  return (
    <StoreErrorBoundary>
      <QueryClientProvider client={queryClient}>
        <StoreAuthProvider>
          <BrowserRouter>
            <Suspense fallback={<RouteLoader />}>
              <Routes>
                <Route element={<StoreLayout />}>
                  <Route path="/" element={<HomePage />} />
                  <Route path="/shop" element={<ShopPage />} />
                  <Route path="/products/:productId" element={<ProductDetailPage />} />
                  <Route path="/cart" element={<CartPage />} />
                  <Route path="/checkout" element={<CheckoutPage />} />
                  <Route path="/account" element={<AccountPage />} />
                  <Route path="/orders/:orderNumber" element={<OrderTrackingPage />} />
                  <Route path="/support" element={<SupportPage />} />
                  <Route path="/policies/shipping" element={<PolicyPage topic="shipping" />} />
                  <Route path="/policies/refund" element={<PolicyPage topic="refund" />} />
                  <Route path="/policies/about" element={<PolicyPage topic="about" />} />
                  <Route path="/policies/privacy" element={<PolicyPage topic="privacy" />} />
                  <Route path="/policies/terms" element={<PolicyPage topic="terms" />} />
                  <Route path="*" element={<Navigate to="/" replace />} />
                </Route>
              </Routes>
            </Suspense>
          </BrowserRouter>
        </StoreAuthProvider>
      </QueryClientProvider>
    </StoreErrorBoundary>
  );
}

export default App;
