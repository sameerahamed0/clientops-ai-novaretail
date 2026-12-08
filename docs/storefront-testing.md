# Storefront Testing Guide

## 1. Backend Storefront Integration & Isolation Tests
Executed via `pytest backend/tests/test_storefront.py -v`:
- **Catalog Filtering, Search, Sorting & Detail:** Verifies category filtering, `price_asc` sorting, search, and related products.
- **Cart Estimation, Sandbox Checkout & Order Tracking:** Verifies server-side `NOVA10` discount & shipping calculation, persistent cart upsert, simulated payment decline (`402`), valid sandbox checkout order creation + stock decrement + `PaymentTransaction`, and real order tracking.
- **Customer Isolation, RBAC, Support & AI Assistant:** Verifies `customer` role receives `403` on internal admin routes, Customer B receives `404` on Customer A's order and cannot view Customer A's tickets, unauthenticated `"Where is my order?"` prompts sign-in, authenticated order lookup returns real order data, and policy RAG citations work.

## 2. Frontend Storefront Component & State Tests
Defined in `novaretail-storefront/src/test/Storefront.test.tsx`:
- Homepage hero, category, and featured product rendering
- Zustand cart item addition and quantity updates
- Floating AI Shopping Concierge drawer interaction

Run in a Node.js 20+ environment:
```bash
cd novaretail-storefront
npm install
npm test
npm run build
```
