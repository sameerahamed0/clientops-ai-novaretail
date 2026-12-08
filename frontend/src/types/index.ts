export type UserRole =
  | "super_admin"
  | "org_admin"
  | "manager"
  | "support_agent"
  | "viewer";

export interface User {
  id: string;
  organization_id: string;
  email: string;
  full_name: string;
  role: UserRole;
  is_active: boolean;
  created_at: string;
}

export interface Organization {
  id: string;
  name: string;
  slug: string;
  industry: string;
  plan_tier: string;
  is_active: boolean;
  created_at: string;
}

export interface AuthSession {
  access_token: string;
  refresh_token: string;
  token_type: string;
  expires_in: number;
  user: User;
  organization: Organization;
}

export interface DocumentRecord {
  id: string;
  organization_id: string;
  original_filename: string;
  content_type: string;
  file_size_bytes: number;
  status: "pending" | "processing" | "completed" | "failed";
  error_message: string | null;
  retry_count: number;
  chunk_count: number;
  chunk_size: number;
  chunk_overlap: number;
  category: string;
  created_at: string;
  processed_at: string | null;
}

export interface DocumentChunk {
  id: string;
  document_id: string;
  chunk_index: number;
  page_number: number | null;
  source_location: string;
  content: string;
  token_count: number;
  created_at: string;
}

export interface Citation {
  marker: string;
  document_id: string;
  chunk_id?: string;
  filename: string;
  page_number: number | null;
  chunk_index: number;
  source_location: string;
  score: number;
  excerpt: string;
}

export interface AIMessage {
  id: string;
  conversation_id: string;
  role: "user" | "assistant";
  content: string;
  citations: Citation[];
  evidence_status: "grounded" | "partial" | "insufficient" | null;
  confidence_score: number | null;
  latency_ms: number | null;
  token_usage: { prompt_tokens: number; completion_tokens: number } | null;
  provider_mode: string | null;
  model_name: string | null;
  feedback: "helpful" | "not_helpful" | null;
  created_at: string;
}

export interface TicketAISuggestion {
  id: string;
  ticket_id: string;
  predicted_category: string;
  predicted_priority: string;
  sentiment: string;
  entities: { order_numbers?: string[]; customer_email?: string };
  recommended_actions: string[];
  evidence_summary: string;
  citations: Citation[];
  draft_response: string;
  final_response: string | null;
  decision_status: "pending" | "approved" | "edited_approved" | "rejected";
  reviewed_by: string | null;
  reviewed_at: string | null;
  rejection_reason: string | null;
  provider_mode: string;
  model_name: string;
  created_at: string;
}

export interface SupportTicket {
  id: string;
  ticket_number: string;
  organization_id: string;
  customer_name: string;
  customer_email: string;
  subject: string;
  description: string;
  category: string;
  priority: "low" | "medium" | "high" | "urgent";
  status: "open" | "pending_approval" | "in_progress" | "resolved" | "closed";
  assigned_agent_id: string | null;
  order_reference: string | null;
  sentiment: string | null;
  resolution_notes: string | null;
  created_at: string;
  updated_at: string;
  resolved_at: string | null;
  suggestions: TicketAISuggestion[];
}

export interface AgentExecution {
  id: string;
  agent_name: string;
  user_request: string;
  classified_intent: string | null;
  status: string;
  steps: { step: number; node: string; detail: string; timestamp: string }[];
  tool_calls: { tool: string; input: Record<string, unknown>; success: boolean; output: unknown }[];
  proposed_action: Record<string, unknown> | null;
  result: {
    recommendation?: string;
    response_draft?: string | null;
    order_info?: Record<string, unknown> | null;
    approved_action_outcome?: Record<string, unknown>;
  } | null;
  requires_approval: boolean;
  approved_by: string | null;
  approved_at: string | null;
  error_message: string | null;
  duration_ms: number | null;
  created_at: string;
}

export interface AnalyticsOverview {
  window_days: number;
  category_filter: string | null;
  summary: {
    total_tickets: number;
    open_tickets: number;
    pending_approval_tickets: number;
    in_progress_tickets: number;
    resolved_tickets: number;
    avg_resolution_hours: number;
    total_ai_suggestions: number;
    reviewed_ai_suggestions: number;
    ai_approval_rate_pct: number;
    ai_rejection_rate_pct: number;
    rag_queries: number;
    rag_grounded_queries: number;
    indexed_documents: number;
  };
  tickets_by_category: { category: string; count: number }[];
  tickets_by_priority: { priority: string; count: number }[];
  sentiment_distribution: { sentiment: string; count: number }[];
  daily_ticket_trends: { date: string; total: number; resolved: number }[];
}
