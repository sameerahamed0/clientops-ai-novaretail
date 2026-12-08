# Customer Discovery — NovaRetail

## 1. Initial Customer Interview Questions
1. **Knowledge Management:** Where do support policies, shipping SLAs, and product warranty guides currently live (SharePoint, Google Drive, PDFs, Confluence)? How frequently do policies change?
2. **Ticket Triage & Volume:** What is the daily inbound ticket volume by category (Refunds, Shipping, Order Issues, Payments)? How are tickets currently prioritized and routed?
3. **Commerce & ERP Context:** Which order management system holds live order/shipping/payment status, and what authentication model (API keys, OAuth, webhooks) does it support?
4. **Human-in-the-Loop & Compliance:** Are there legal or brand-safety rules prohibiting automated customer-facing replies without human review? What audit trail is required for refunds?
5. **Security & Isolation:** Do regional brands or B2B subsidiaries require strict multi-tenant data isolation?

## 2. Business Problem Discovery (NovaRetail)
- Support agents spend excessive time manually searching across fragmented refund, shipping, payment, and warranty documents.
- Incoming support tickets are manually categorized and prioritized, increasing first-response latency.
- Agents switch between ticketing views and order management screens to check whether an order has shipped before quoting refund rules.
- Leadership lacks a unified analytics view connecting ticket volume, resolution speed, and AI suggestion acceptance rates.
- Brand risk requires **100% human approval** before any AI-drafted customer communication or order resolution action is finalized.

## 3. Stakeholder Requirements
- **Head of Customer Operations (Manager):** Unified analytics dashboard, AI approval/rejection tracking, SLA visibility.
- **Support Team Lead / Agents:** Grounded policy answers with exact document citations, automatic ticket classification, editable draft replies.
- **IT & Security Admin (Org Admin):** RBAC across 5 roles, JWT revocation on logout, immutable audit logs, zero external data leakage.

## 4. Technical Constraints
- Single primary database stack (PostgreSQL + pgvector) to minimize operational footprint.
- Must run locally via Docker Compose for evaluation and air-gapped/offline demonstration (`AI_PROVIDER_MODE=demo`, `EMBEDDING_PROVIDER_MODE=demo_hash`).
- Must switch cleanly to OpenAI-compatible LLM/embedding endpoints via environment configuration without code changes.
