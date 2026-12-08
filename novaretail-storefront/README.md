# NovaRetail — Premium Liquid Commerce Storefront

Customer-facing e-commerce storefront for **NovaRetail** (*"Discover More. Experience Better."*), integrated directly with the **ClientOps AI** FastAPI backend, PostgreSQL database, RAG policy knowledge base, and Support Ticket workflows.

## Features
- **Liquid Glass Editorial UI:** Light & dark themes, translucent floating surfaces, Framer Motion animations respecting `prefers-reduced-motion`, bespoke local studio photography in `public/images/`.
- **Live Product Catalog & PDP:** Category/price/availability filters, sorting, search, Quick View modal, gallery zoom, technical specifications, variant selection, and real backend stock counts.
- **Persistent Shopping Bag & Validated Checkout:** Guest + server-persisted cart merge, server-side pricing/discount/shipping validation, 6-step checkout with sandbox payment abstraction (`last4` masked only).
- **Customer Account & Order Tracking:** Registration, JWT auth with refresh rotation, saved addresses, wishlist, order history, and 6-stage real order tracking timeline.
- **Integrated AI Shopping Concierge & Support:** Floating AI assistant querying live catalog, ClientOps RAG policies, and authenticated customer orders; integrated Support Center creating tickets directly in ClientOps AI.

## Setup
```bash
cd novaretail-storefront
npm install
npm run dev   # http://localhost:5174
```

### Environment Variable
- `VITE_API_BASE_URL` (default: `http://localhost:8000/api/v1`)

### Demo Customer Credentials
- **Email:** `elena.vance.0@customer.example`
- **Password:** `NovaCustomer!2026`
- **Promo Codes:** `NOVA10` (10% off), `LIQUID15` (15% off)
