# Integration Playbook — ClientOps AI

## 1. Commerce Adapter Configuration
- Currently active: `NovaRetailDemoCommerceAdapter` (`COMMERCE_ADAPTER_MODE=novaretail_demo`), backed by tenant-scoped `commerce_customers`, `commerce_products`, and `commerce_orders` tables.
- To integrate a live Shopify/Magento/ERP system later:
  1. Implement a subclass of `BaseCommerceAdapter` (`backend/app/integrations/commerce.py`) using `HttpExternalConnector` (`backend/app/integrations/connector.py`).
  2. Configure credentials via environment variables (`COMMERCE_API_KEY`, `COMMERCE_BASE_URL`) — never store secrets in frontend code.
  3. Register the connector metadata via `POST /api/v1/integrations/connectors` (`is_demo_adapter=false`) and test with `/health-check`.

## 2. Inbound Webhook Setup
- **Endpoint:** `POST /api/v1/integrations/webhooks/incoming/{organization_id}`
- **Headers:** `Content-Type: application/json`, `X-ClientOps-Signature: sha256=<hex_hmac_sha256>`
- **Body Schema:**
  ```json
  {
    "event_type": "order.updated",
    "idempotency_key": "unique-event-id-123",
    "data": { "order_number": "NR-202601", "shipping_status": "shipped" }
  }
  ```
- **Signature Verification:** Computed over raw request body bytes using the active `WebhookSubscription.signing_secret` (or `WEBHOOK_DEFAULT_SECRET` fallback). Invalid signatures return HTTP `401` before idempotency checks.
- **Idempotency:** Duplicate `idempotency_key` deliveries for the same `organization_id` return HTTP `200` with `"duplicate": true` without reprocessing.

## 3. Troubleshooting Integrations
- **401 Invalid Signature:** Verify sender computes HMAC-SHA256 over the exact raw UTF-8 body bytes (not re-serialized JSON) using the subscription's secret.
- **Connector Health Degraded:** Check `base_url` reachability, bearer/API-key header configuration, and `EXTERNAL_API_TIMEOUT_SECONDS`.
