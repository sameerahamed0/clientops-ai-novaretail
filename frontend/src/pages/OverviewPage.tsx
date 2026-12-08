import React from "react";
import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import {
  Activity,
  Bot,
  CheckCircle2,
  FileText,
  Plug,
  Ticket,
  TrendingUp,
} from "lucide-react";
import { apiRequest } from "@/api/client";
import { useAuth } from "@/hooks/useAuth";
import { Badge, Button, Card, Skeleton } from "@/components/ui/primitives";
import type { AnalyticsOverview, DocumentRecord, SupportTicket } from "@/types";

export function OverviewPage() {
  const { user, organization } = useAuth();

  const analyticsQ = useQuery({
    queryKey: ["analytics-overview", 30],
    queryFn: () => apiRequest<AnalyticsOverview>("/analytics/overview?days=30"),
  });
  const ticketsQ = useQuery({
    queryKey: ["tickets-recent"],
    queryFn: () => apiRequest<SupportTicket[]>("/tickets"),
  });
  const docsQ = useQuery({
    queryKey: ["documents-list"],
    queryFn: () => apiRequest<DocumentRecord[]>("/documents"),
  });
  const connectorsQ = useQuery({
    queryKey: ["connectors-list"],
    queryFn: () => apiRequest<Array<{ id: string; name: string; last_status: string; is_demo_adapter: boolean }>>("/integrations/connectors"),
  });
  const opsQ = useQuery({
    queryKey: ["monitoring-ops"],
    queryFn: () =>
      apiRequest<{
        ai_provider_mode: string;
        ai_requests: { count: number; avg_latency_ms: number };
        document_pipeline: Record<string, number>;
      }>("/monitoring/operations"),
  });

  const s = analyticsQ.data?.summary;

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">
            Welcome back, {user?.full_name}
          </h1>
          <p className="text-sm text-muted-foreground">
            Operational command center for <strong>{organization?.name}</strong>
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Link to="/assistant">
            <Button size="sm">Ask AI Assistant</Button>
          </Link>
          <Link to="/tickets">
            <Button size="sm" variant="outline">Review Ticket Queue</Button>
          </Link>
        </div>
      </div>

      {/* KPI Grid */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {analyticsQ.isLoading ? (
          Array.from({ length: 4 }).map((_, i) => <Skeleton key={i} className="h-28" />)
        ) : (
          <>
            <Card className="p-4">
              <div className="flex items-center justify-between text-xs text-muted-foreground">
                <span>Total Tickets (30d)</span>
                <Ticket className="h-4 w-4 text-primary" />
              </div>
              <p className="mt-2 text-2xl font-bold">{s?.total_tickets ?? 0}</p>
              <p className="mt-1 text-xs text-muted-foreground">
                {s?.pending_approval_tickets ?? 0} awaiting human approval
              </p>
            </Card>
            <Card className="p-4">
              <div className="flex items-center justify-between text-xs text-muted-foreground">
                <span>AI Approval Rate</span>
                <CheckCircle2 className="h-4 w-4 text-emerald-500" />
              </div>
              <p className="mt-2 text-2xl font-bold">{s?.ai_approval_rate_pct ?? 0}%</p>
              <p className="mt-1 text-xs text-muted-foreground">
                {s?.reviewed_ai_suggestions ?? 0} reviewed suggestions
              </p>
            </Card>
            <Card className="p-4">
              <div className="flex items-center justify-between text-xs text-muted-foreground">
                <span>Avg Resolution Time</span>
                <TrendingUp className="h-4 w-4 text-blue-500" />
              </div>
              <p className="mt-2 text-2xl font-bold">{s?.avg_resolution_hours ?? 0} hrs</p>
              <p className="mt-1 text-xs text-muted-foreground">
                {s?.resolved_tickets ?? 0} resolved tickets
              </p>
            </Card>
            <Card className="p-4">
              <div className="flex items-center justify-between text-xs text-muted-foreground">
                <span>Indexed Knowledge Docs</span>
                <FileText className="h-4 w-4 text-indigo-500" />
              </div>
              <p className="mt-2 text-2xl font-bold">{s?.indexed_documents ?? 0}</p>
              <p className="mt-1 text-xs text-muted-foreground">
                {s?.rag_queries ?? 0} RAG queries executed
              </p>
            </Card>
          </>
        )}
      </div>

      <div className="grid gap-6 lg:grid-cols-3">
        {/* Recent Support Tickets */}
        <Card className="p-5 lg:col-span-2 space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold">Recent Support Tickets</h2>
            <Link to="/tickets" className="text-xs text-primary hover:underline">
              View all
            </Link>
          </div>
          {ticketsQ.isLoading ? (
            <Skeleton className="h-40" />
          ) : (
            <div className="divide-y divide-border">
              {(ticketsQ.data || []).slice(0, 5).map((t) => (
                <div key={t.id} className="py-2.5 flex items-center justify-between gap-3">
                  <div className="min-w-0">
                    <p className="text-sm font-medium truncate">
                      <span className="text-muted-foreground mr-1.5">{t.ticket_number}</span>
                      {t.subject}
                    </p>
                    <p className="text-xs text-muted-foreground">
                      {t.customer_name} • {t.category}
                    </p>
                  </div>
                  <div className="flex items-center gap-1.5 shrink-0">
                    <Badge
                      variant={
                        t.status === "resolved"
                          ? "success"
                          : t.status === "pending_approval"
                          ? "warning"
                          : "info"
                      }
                    >
                      {t.status.replace("_", " ")}
                    </Badge>
                  </div>
                </div>
              ))}
            </div>
          )}
        </Card>

        {/* System Health, Ingestion & Integrations */}
        <div className="space-y-4">
          <Card className="p-5 space-y-3">
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-semibold">System Health &amp; AI</h2>
              <Activity className="h-4 w-4 text-emerald-500" />
            </div>
            <div className="space-y-2 text-xs">
              <div className="flex justify-between">
                <span className="text-muted-foreground">API &amp; Database</span>
                <Badge variant="success">Healthy</Badge>
              </div>
              <div className="flex justify-between">
                <span className="text-muted-foreground">AI Provider Mode</span>
                <Badge variant="info">{opsQ.data?.ai_provider_mode || "demo"}</Badge>
              </div>
              <div className="flex justify-between">
                <span className="text-muted-foreground">AI Requests (24h)</span>
                <span className="font-medium">{opsQ.data?.ai_requests.count ?? 0}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-muted-foreground">Ingestion Completed</span>
                <span className="font-medium">
                  {(docsQ.data || []).filter((d) => d.status === "completed").length} docs
                </span>
              </div>
            </div>
          </Card>

          <Card className="p-5 space-y-3">
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-semibold">Integration Status</h2>
              <Plug className="h-4 w-4 text-primary" />
            </div>
            <div className="space-y-2">
              {(connectorsQ.data || []).map((c) => (
                <div key={c.id} className="flex items-center justify-between text-xs">
                  <span className="truncate font-medium">{c.name}</span>
                  <Badge variant={c.last_status === "healthy" ? "success" : "warning"}>
                    {c.is_demo_adapter ? "Demo" : c.last_status}
                  </Badge>
                </div>
              ))}
              {(!connectorsQ.data || connectorsQ.data.length === 0) && (
                <p className="text-xs text-muted-foreground">No connectors configured yet.</p>
              )}
            </div>
          </Card>

          <Card className="p-5 space-y-2">
            <div className="flex items-center gap-2 text-sm font-semibold">
              <Bot className="h-4 w-4 text-primary" />
              Enterprise Support Agent
            </div>
            <p className="text-xs text-muted-foreground">
              LangGraph-controlled workflows with strict RBAC tools and mandatory human approval.
            </p>
            <Link to="/agents">
              <Button size="sm" variant="outline" className="w-full mt-1">
                Open Agent Console
              </Button>
            </Link>
          </Card>
        </div>
      </div>
    </div>
  );
}
