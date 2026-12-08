# Customer Demonstration Script (10–15 Minutes) — NovaRetail

**Audience:** NovaRetail VP of Support Operations, IT Security Lead, Support Team Lead  
**Preconditions:** Backend seeded (`scripts/seed_novaretail.py`) and Frontend running.

## Minute 0–2: Problem Framing & Overview Dashboard
- Sign in on `/login` using the **NovaRetail Admin** quick-fill (`admin@novaretail.example`).
- Show the **Overview** view: active tenant (`NovaRetail`), 55+ tickets, AI approval rate, average resolution time, healthy integration & ingestion status.

## Minute 2–5: Enterprise Knowledge Upload & Chunk Inspection
- Navigate to **Knowledge Base** (`/knowledge`).
- Upload a new policy addendum (or show `NovaRetail_Refund_Policy.md`) with configurable chunk size/overlap.
- Click the **Chunk Inspector** eye icon to show exact extracted passages, page/chunk metadata, and `completed` status.

## Minute 5–7: Grounded RAG Assistant & Insufficient-Evidence Guard
- Navigate to **AI Assistant** (`/assistant`).
- Ask: *"What is our refund policy for an order that has not shipped?"*
- Point out the streaming response separating **Retrieved Facts** from **Interpretation**, plus clickable **Source Citations** panel.
- Ask an out-of-scope question (e.g. *"What is NovaRetail's corporate jet reimbursement policy?"*) to demonstrate the system refuses to hallucinate (`insufficient` evidence).

## Minute 7–10: Customer Support AI & Human-in-the-Loop Approval
- Navigate to **Support Tickets** (`/tickets`) and click **New Ticket**.
- Submit a ticket referencing order `NR-202601` asking to cancel an unshipped order and get a refund.
- Show automatic classification (`Refunds`), sentiment detection, verified order lookup (`shipping_status=not_shipped`), and policy-grounded draft response in `pending_approval`.
- Edit the draft response, add resolution notes, and click **Edit & Approve**.

## Minute 10–12: LangGraph Enterprise Support Agent
- Navigate to **AI Agents** (`/agents`).
- Run the **Enterprise Support Agent** linked to a ticket.
- Inspect the LangGraph node execution trace and validated tool invocations, showing the workflow pauses at `awaiting_approval` until a human clicks **Approve & Execute**.

## Minute 12–15: Analytics, Monitoring, Audit Trail & Tenant Isolation
- Open **Analytics** (`/analytics`) to show live Recharts trends and export the CSV report.
- Open **Monitoring** (`/monitoring`) to show subsystem latencies, honest token-usage reporting, and run the **AI Evaluation Suite**.
- Open **Audit Logs** (`/audit-logs`) to show the complete compliance trail with correlation IDs.
