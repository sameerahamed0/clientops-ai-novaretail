# NovaRetail Order Troubleshooting & Support Playbook

**Document ID:** KB-OPS-2026-02  
**Category:** Order Issues  

## 1. Missing Items in Multi-Item Orders
- Orders with 3 or more items from different regional warehouses may ship in **split packages**. Always verify whether multiple tracking numbers exist on the order record before initiating a replacement.

## 2. Account Login & Checkout Errors
- HTTP 500 or session timeouts during checkout are typically resolved by clearing browser cache/cookies or resetting MFA session tokens. Escalate persistent technical errors to Tier-2 Engineering with browser version and correlation ID.

## 3. SLA Response Targets
- Urgent tickets (duplicate charges, fraud, VIP escalations): **1 hour** first response target.
- High priority tickets (damaged items, pre-shipment cancellations): **4 hours**.
- Medium/Low tickets: **24 hours**.
