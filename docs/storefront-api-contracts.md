# Storefront API Contracts (`/api/v1/storefront`)

| Method | Endpoint | Auth | Purpose |
| :--- | :--- | :--- | :--- |
| `GET` | `/storefront/catalog` | Public | Paginated product listing with `category`, `search`, `min_price`, `max_price`, `in_stock_only`, `featured`, `new_arrival`, `sort` |
| `GET` | `/storefront/categories` | Public | Category counts and representative images |
| `GET` | `/storefront/catalog/{product_id}` | Public | Product detail + up to 4 related products |
| `POST` | `/storefront/newsletter` | Public | Persist newsletter subscription |
| `POST` | `/storefront/auth/register` | Public | Register `customer` user + linked `CommerceCustomer`, issue JWT tokens |
| `POST` | `/storefront/cart/estimate` | Public | Server-side price, promo code (`NOVA10`, `LIQUID15`), shipping, and stock validation |
| `GET` / `PUT` / `DELETE` | `/storefront/cart` & `/storefront/cart/items` | JWT | Persistent server cart CRUD + `/storefront/cart/merge` |
| `POST` | `/storefront/checkout` | JWT | Server-validated order creation, inventory decrement, sandbox `PaymentTransaction` |
| `GET` / `PATCH` | `/storefront/account/profile` | JWT | Customer profile & loyalty tier |
| `GET` / `POST` / `DELETE` | `/storefront/account/addresses` | JWT | Customer saved shipping addresses |
| `GET` / `POST` / `DELETE` | `/storefront/account/wishlist` | JWT | Customer persistent wishlist |
| `GET` | `/storefront/orders` & `/orders/{order_number}` | JWT | Customer-owned order history and tracking |
| `GET` / `POST` | `/storefront/tickets` | JWT | Customer support tickets integrated into ClientOps AI queue |
| `POST` | `/storefront/ai/chat` | Optional JWT | AI Shopping Assistant (catalog search/compare, RAG policy citations, auth-gated order lookup) |
