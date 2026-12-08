# ADR-002: LangGraph StateGraph with Mandatory Human-in-the-Loop Approval

- **Status:** Accepted
- **Context:** Enterprise customers prohibit autonomous AI agents from issuing refunds, modifying resolved tickets, or emailing customers without human oversight.
- **Decision:** Implement the `Enterprise Support Agent` using LangGraph `StateGraph` with Pydantic-validated read tools, RBAC permission checks, a step limit (`MAX_AGENT_STEPS = 10`), and a conditional routing edge to `request_human_approval` (`status = awaiting_approval`) whenever a mutating/external action is proposed.
- **Consequences:** Guarantees deterministic execution bounds, complete step/tool auditability, and human accountability prior to consequential state changes.
