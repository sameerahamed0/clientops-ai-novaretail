# Storefront Architecture — NovaRetail Liquid Commerce

## 1. Shared-Backend Integration Model
`novaretail-storefront/` is a standalone React 18 + TypeScript + Vite SPA that connects directly to the existing ClientOps AI FastAPI backend (`backend/app/api/v1/storefront.py`) and PostgreSQL/pgvector database—avoiding duplicate product, customer, or order tables.

## 2. Shared Data Tables & Storefront Extensions
- **Reused Core Tables:** `organizations` (`novaretail`), `users` (extended with `UserRole.CUSTOMER`), `commerce_customers`, `commerce_products`, `commerce_orders`, `support_tickets`, `document_chunks`.
- **Storefront Persistence Tables (`0002_storefront_commerce`):** `customer_addresses`, `wishlist_items`, `cart_items`, `newsletter_subscribers`, `payment_transactions`.

## 3. Security & Isolation Boundaries
- Customer JWTs carry `role="customer"`, which grants only `storefront:*` permissions and returns HTTP `403` on internal ClientOps admin APIs (`/tickets`, `/analytics/overview`, `/documents`, `/monitoring/audit-logs`).
- Orders, addresses, cart items, wishlist items, and support tickets are filtered strictly by `organization_id` and `current_user.id` / `current_user.email`.
- Checkout never trusts client-supplied unit prices, discounts, or totals; `_compute_server_pricing()` recalculates everything from `CommerceProduct` and validates `stock_qty` atomically before creating `CommerceOrder` and `PaymentTransaction`.
