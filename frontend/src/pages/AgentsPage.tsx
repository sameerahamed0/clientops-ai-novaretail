import React, { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Bot, CheckCircle, Play, XCircle } from "lucide-react";
import { apiRequest } from "@/api/client";
import { useToast } from "@/hooks/useToast";
import {
  Badge,
  Button,
  Card,
  Input,
  Select,
  Skeleton,
  Textarea,
} from "@/components/ui/primitives";
import type { AgentExecution, SupportTicket } from "@/types";

export function AgentsPage() {
  const queryClient = useQueryClient();
  const { toast } = useToast();
  const [userRequest, setUserRequest] = useState(
    "Inspect ticket, verify order shipping status, check refund policy, and propose resolution."
  );
  const [ticketId, setTicketId] = useState("");
  const [selectedExecId, setSelectedExecId] = useState<string | null>(null);
  const [notes, setNotes] = useState("");

  const execsQ = useQuery({
    queryKey: ["agent-executions"],
    queryFn: () => apiRequest<AgentExecution[]>("/agents/executions"),
  });

  const ticketsQ = useQuery({
    queryKey: ["tickets-for-agent"],
    queryFn: () => apiRequest<SupportTicket[]>("/tickets"),
  });

  const runMut = useMutation({
    mutationFn: () =>
      apiRequest<AgentExecution>("/agents/support-agent/run", {
        method: "POST",
        body: JSON.stringify({
          user_request: userRequest,
          ticket_id: ticketId || null,
        }),
      }),
    onSuccess: (ex) => {
      setSelectedExecId(ex.id);
      queryClient.invalidateQueries({ queryKey: ["agent-executions"] });
      toast({
        title: `Agent workflow ${ex.status.replace("_", " ")}`,
        variant: "success",
      });
    },
    onError: (err) => {
      toast({
        title: "Agent execution failed",
        description: err instanceof Error ? err.message : undefined,
        variant: "error",
      });
    },
  });

  const decisionMut = useMutation({
    mutationFn: (vars: { id: string; approve: boolean }) =>
      apiRequest<AgentExecution>(`/agents/executions/${vars.id}/decision`, {
        method: "POST",
        body: JSON.stringify({ approve: vars.approve, notes: notes || undefined }),
      }),
    onSuccess: (ex) => {
      queryClient.invalidateQueries({ queryKey: ["agent-executions"] });
      queryClient.invalidateQueries({ queryKey: ["tickets"] });
      toast({ title: `Execution ${ex.status}`, variant: "success" });
    },
    onError: (err) => {
      toast({
        title: "Decision failed",
        description: err instanceof Error ? err.message : undefined,
        variant: "error",
      });
    },
  });

  const selected =
    (execsQ.data || []).find((e) => e.id === selectedExecId) ||
    (execsQ.data || [])[0] ||
    null;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Enterprise Support Agent (LangGraph)</h1>
        <p className="text-sm text-muted-foreground">
          Controlled multi-step agent workflow with RBAC-bounded tools and mandatory human approval for consequential actions.
        </p>
      </div>

      <Card className="p-5">
        <form
          onSubmit={(e) => {
            e.preventDefault();
            runMut.mutate();
          }}
          className="space-y-3"
        >
          <div className="grid gap-3 md:grid-cols-3">
            <div className="md:col-span-2">
              <label className="text-xs font-medium">Agent Objective</label>
              <Textarea
                rows={2}
                required
                value={userRequest}
                onChange={(e) => setUserRequest(e.target.value)}
              />
            </div>
            <div>
              <label className="text-xs font-medium">Link Support Ticket (Optional)</label>
              <Select
                className="w-full mt-1"
                value={ticketId}
                onChange={(e) => setTicketId(e.target.value)}
              >
                <option value="">None (general request)</option>
                {(ticketsQ.data || []).slice(0, 20).map((t) => (
                  <option key={t.id} value={t.id}>
                    {t.ticket_number} — {t.subject.slice(0, 40)}
                  </option>
                ))}
              </Select>
            </div>
          </div>
          <Button type="submit" disabled={runMut.isPending}>
            <Play className="h-4 w-4" />
            {runMut.isPending ? "Executing LangGraph..." : "Run Enterprise Support Agent"}
          </Button>
        </form>
      </Card>

      <div className="grid gap-6 lg:grid-cols-12">
        <Card className="lg:col-span-4 p-4 space-y-2 max-h-[540px] overflow-y-auto">
          <h2 className="text-sm font-semibold">Recent Executions</h2>
          {execsQ.isLoading ? (
            <Skeleton className="h-40" />
          ) : (
            (execsQ.data || []).map((ex) => (
              <button
                key={ex.id}
                onClick={() => setSelectedExecId(ex.id)}
                className={`w-full text-left rounded border p-3 text-xs space-y-1 ${
                  selected?.id === ex.id ? "border-primary bg-primary/5" : "border-border"
                }`}
              >
                <div className="flex items-center justify-between">
                  <span className="font-semibold">{ex.classified_intent || "agent_run"}</span>
                  <Badge
                    variant={
                      ex.status === "completed"
                        ? "success"
                        : ex.status === "awaiting_approval"
                        ? "warning"
                        : "danger"
                    }
                  >
                    {ex.status.replace("_", " ")}
                  </Badge>
                </div>
                <p className="truncate text-muted-foreground">{ex.user_request}</p>
              </button>
            ))
          )}
        </Card>

        <Card className="lg:col-span-8 p-5 space-y-4">
          {!selected ? (
            <div className="flex items-center gap-2 text-sm text-muted-foreground">
              <Bot className="h-4 w-4" />
              Run the agent above to inspect its LangGraph node execution trace.
            </div>
          ) : (
            <>
              <div className="flex items-center justify-between border-b border-border pb-3">
                <div>
                  <h2 className="text-sm font-semibold">{selected.agent_name}</h2>
                  <p className="text-xs text-muted-foreground">
                    Intent: {selected.classified_intent} • Duration: {selected.duration_ms} ms
                  </p>
                </div>
                <Badge
                  variant={
                    selected.status === "completed"
                      ? "success"
                      : selected.status === "awaiting_approval"
                      ? "warning"
                      : "danger"
                  }
                >
                  {selected.status.replace("_", " ")}
                </Badge>
              </div>

              {selected.result?.recommendation && (
                <div className="rounded-md bg-muted/50 p-3 text-xs whitespace-pre-wrap leading-relaxed">
                  {selected.result.recommendation}
                </div>
              )}

              <div>
                <h3 className="text-xs font-semibold mb-2">LangGraph Execution Trace</h3>
                <div className="space-y-1.5">
                  {selected.steps.map((st) => (
                    <div
                      key={st.step}
                      className="flex items-start gap-2 rounded border border-border px-3 py-1.5 text-xs"
                    >
                      <Badge variant="info">#{st.step}</Badge>
                      <span className="font-mono font-semibold">{st.node}</span>
                      <span className="text-muted-foreground">{st.detail}</span>
                    </div>
                  ))}
                </div>
              </div>

              {selected.tool_calls.length > 0 && (
                <div>
                  <h3 className="text-xs font-semibold mb-2">Validated Tool Invocations</h3>
                  <div className="space-y-1.5">
                    {selected.tool_calls.map((tc, i) => (
                      <div key={i} className="rounded border border-border px-3 py-2 text-xs">
                        <span className="font-mono font-semibold">{tc.tool}</span>{" "}
                        <Badge variant={tc.success ? "success" : "danger"}>
                          {tc.success ? "ok" : "error"}
                        </Badge>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {selected.status === "awaiting_approval" && (
                <div className="border-t border-border pt-3 space-y-3">
                  <p className="text-xs font-semibold text-amber-600 dark:text-amber-400">
                    Human Approval Required Before Consequential Action Execution
                  </p>
                  <Input
                    placeholder="Operator approval/rejection notes..."
                    value={notes}
                    onChange={(e) => setNotes(e.target.value)}
                  />
                  <div className="flex gap-2">
                    <Button
                      size="sm"
                      disabled={decisionMut.isPending}
                      onClick={() => decisionMut.mutate({ id: selected.id, approve: true })}
                    >
                      <CheckCircle className="h-3.5 w-3.5" />
                      Approve &amp; Execute
                    </Button>
                    <Button
                      size="sm"
                      variant="destructive"
                      disabled={decisionMut.isPending}
                      onClick={() => decisionMut.mutate({ id: selected.id, approve: false })}
                    >
                      <XCircle className="h-3.5 w-3.5" />
                      Reject Action
                    </Button>
                  </div>
                </div>
              )}
            </>
          )}
        </Card>
      </div>
    </div>
  );
}
