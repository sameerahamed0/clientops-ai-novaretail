import React, { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Check, Plus, Sparkles, Ticket, XCircle } from "lucide-react";
import { apiRequest } from "@/api/client";
import { useToast } from "@/hooks/useToast";
import {
  Badge,
  Button,
  Card,
  EmptyState,
  Input,
  Select,
  Skeleton,
  Textarea,
} from "@/components/ui/primitives";
import type { SupportTicket } from "@/types";

export function TicketsPage() {
  const queryClient = useQueryClient();
  const { toast } = useToast();
  const [statusFilter, setStatusFilter] = useState("");
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [showCreate, setShowCreate] = useState(false);

  // Create form
  const [customerName, setCustomerName] = useState("");
  const [customerEmail, setCustomerEmail] = useState("");
  const [subject, setSubject] = useState("");
  const [description, setDescription] = useState("");
  const [orderRef, setOrderRef] = useState("");

  // Review state
  const [editedDraft, setEditedDraft] = useState("");
  const [rejectionReason, setRejectionReason] = useState("");
  const [resolutionNotes, setResolutionNotes] = useState("");

  const ticketsQ = useQuery({
    queryKey: ["tickets", statusFilter],
    queryFn: () =>
      apiRequest<SupportTicket[]>(
        statusFilter ? `/tickets?status=${encodeURIComponent(statusFilter)}` : "/tickets"
      ),
  });

  const selectedTicket = (ticketsQ.data || []).find((t) => t.id === selectedId) || null;
  const latestSuggestion = selectedTicket?.suggestions?.[0] || null;

  const createMut = useMutation({
    mutationFn: () =>
      apiRequest<SupportTicket>("/tickets", {
        method: "POST",
        body: JSON.stringify({
          customer_name: customerName,
          customer_email: customerEmail,
          subject,
          description,
          order_reference: orderRef || null,
          auto_triage: true,
        }),
      }),
    onSuccess: (t) => {
      setShowCreate(false);
      setCustomerName("");
      setCustomerEmail("");
      setSubject("");
      setDescription("");
      setOrderRef("");
      setSelectedId(t.id);
      queryClient.invalidateQueries({ queryKey: ["tickets"] });
      toast({ title: `Ticket ${t.ticket_number} created & AI-triaged`, variant: "success" });
    },
    onError: (err) => {
      toast({
        title: "Ticket creation failed",
        description: err instanceof Error ? err.message : undefined,
        variant: "error",
      });
    },
  });

  const triageMut = useMutation({
    mutationFn: (ticketId: string) =>
      apiRequest(`/tickets/${ticketId}/triage`, { method: "POST" }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["tickets"] });
      toast({ title: "AI triage & draft refreshed", variant: "success" });
    },
  });

  const reviewMut = useMutation({
    mutationFn: (vars: {
      ticketId: string;
      suggestionId: string;
      decision: "approve" | "edit_and_approve" | "reject";
    }) =>
      apiRequest(`/tickets/${vars.ticketId}/suggestions/${vars.suggestionId}/review`, {
        method: "POST",
        body: JSON.stringify({
          decision: vars.decision,
          edited_response: vars.decision === "edit_and_approve" ? editedDraft : undefined,
          rejection_reason: vars.decision === "reject" ? rejectionReason : undefined,
          resolution_notes: resolutionNotes || undefined,
        }),
      }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["tickets"] });
      toast({ title: "Human review recorded & audited", variant: "success" });
    },
    onError: (err) => {
      toast({
        title: "Review action failed",
        description: err instanceof Error ? err.message : undefined,
        variant: "error",
      });
    },
  });

  const updatePriorityMut = useMutation({
    mutationFn: (vars: { ticketId: string; priority?: string; status?: string }) =>
      apiRequest(`/tickets/${vars.ticketId}`, {
        method: "PATCH",
        body: JSON.stringify({ priority: vars.priority, status: vars.status }),
      }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["tickets"] });
      toast({ title: "Ticket updated", variant: "success" });
    },
  });

  return (
    <div className="space-y-5">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Customer Support Queue</h1>
          <p className="text-sm text-muted-foreground">
            AI-assisted classification and response drafting with mandatory human approval.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Select value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}>
            <option value="">All Statuses</option>
            <option value="open">Open</option>
            <option value="pending_approval">Pending Approval</option>
            <option value="in_progress">In Progress</option>
            <option value="resolved">Resolved</option>
          </Select>
          <Button onClick={() => setShowCreate((v) => !v)}>
            <Plus className="h-4 w-4" />
            New Ticket
          </Button>
        </div>
      </div>

      {showCreate && (
        <Card className="p-5">
          <h2 className="text-sm font-semibold mb-3">Simulate Incoming Customer Ticket</h2>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              createMut.mutate();
            }}
            className="grid gap-3 md:grid-cols-3"
          >
            <Input
              required
              placeholder="Customer Name (e.g. Elena Vance)"
              value={customerName}
              onChange={(e) => setCustomerName(e.target.value)}
            />
            <Input
              required
              type="email"
              placeholder="Customer Email"
              value={customerEmail}
              onChange={(e) => setCustomerEmail(e.target.value)}
            />
            <Input
              placeholder="Order Reference (e.g. NR-202601)"
              value={orderRef}
              onChange={(e) => setOrderRef(e.target.value)}
            />
            <Input
              required
              className="md:col-span-3"
              placeholder="Subject"
              value={subject}
              onChange={(e) => setSubject(e.target.value)}
            />
            <Textarea
              required
              className="md:col-span-3"
              placeholder="Ticket Description..."
              value={description}
              onChange={(e) => setDescription(e.target.value)}
            />
            <div className="md:col-span-3 flex justify-end gap-2">
              <Button type="button" variant="outline" onClick={() => setShowCreate(false)}>
                Cancel
              </Button>
              <Button type="submit" disabled={createMut.isPending}>
                {createMut.isPending ? "Creating & Triaging..." : "Create & Run AI Triage"}
              </Button>
            </div>
          </form>
        </Card>
      )}

      <div className="grid gap-5 lg:grid-cols-12">
        {/* Ticket List */}
        <Card className="lg:col-span-5 p-4 space-y-2 max-h-[680px] overflow-y-auto">
          {ticketsQ.isLoading ? (
            <Skeleton className="h-60" />
          ) : (ticketsQ.data || []).length === 0 ? (
            <EmptyState
              icon={<Ticket className="h-5 w-5" />}
              title="No tickets match filter"
              description="Adjust your status filter or create a new customer support ticket."
            />
          ) : (
            (ticketsQ.data || []).map((t) => (
              <button
                key={t.id}
                onClick={() => {
                  setSelectedId(t.id);
                  setEditedDraft(t.suggestions?.[0]?.draft_response || "");
                  setResolutionNotes(t.resolution_notes || "");
                }}
                className={`w-full text-left rounded-md border p-3 transition-colors ${
                  selectedId === t.id
                    ? "border-primary bg-primary/5"
                    : "border-border hover:bg-muted/50"
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="text-xs font-bold text-primary">{t.ticket_number}</span>
                  <div className="flex gap-1">
                    <Badge
                      variant={
                        t.priority === "urgent" || t.priority === "high" ? "danger" : "neutral"
                      }
                    >
                      {t.priority}
                    </Badge>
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
                <p className="mt-1 text-sm font-medium truncate">{t.subject}</p>
                <p className="text-xs text-muted-foreground">
                  {t.customer_name} • {t.category}
                </p>
              </button>
            ))
          )}
        </Card>

        {/* Ticket Detail & Human-in-the-Loop AI Review */}
        <Card className="lg:col-span-7 p-5 space-y-4">
          {!selectedTicket ? (
            <EmptyState
              icon={<Sparkles className="h-5 w-5" />}
              title="Select a ticket to inspect AI recommendations"
              description="Review AI classification, sentiment, policy citations, and approve or edit drafted replies."
            />
          ) : (
            <>
              <div className="flex flex-wrap items-start justify-between gap-3 border-b border-border pb-3">
                <div>
                  <div className="flex items-center gap-2">
                    <span className="text-xs font-bold text-primary">
                      {selectedTicket.ticket_number}
                    </span>
                    <Badge variant="info">{selectedTicket.category}</Badge>
                    {selectedTicket.sentiment && (
                      <Badge variant="neutral">Sentiment: {selectedTicket.sentiment}</Badge>
                    )}
                  </div>
                  <h2 className="mt-1 text-base font-semibold">{selectedTicket.subject}</h2>
                  <p className="text-xs text-muted-foreground">
                    From {selectedTicket.customer_name} ({selectedTicket.customer_email})
                    {selectedTicket.order_reference
                      ? ` • Order ${selectedTicket.order_reference}`
                      : ""}
                  </p>
                </div>

                <div className="flex items-center gap-2">
                  <Select
                    aria-label="Priority"
                    value={selectedTicket.priority}
                    onChange={(e) =>
                      updatePriorityMut.mutate({
                        ticketId: selectedTicket.id,
                        priority: e.target.value,
                      })
                    }
                  >
                    <option value="low">Low</option>
                    <option value="medium">Medium</option>
                    <option value="high">High</option>
                    <option value="urgent">Urgent</option>
                  </Select>
                  <Button
                    size="sm"
                    variant="outline"
                    onClick={() => triageMut.mutate(selectedTicket.id)}
                    disabled={triageMut.isPending}
                  >
                    <Sparkles className="h-3.5 w-3.5" />
                    Re-run AI Triage
                  </Button>
                </div>
              </div>

              <div className="rounded-md bg-muted/50 p-3 text-sm">
                {selectedTicket.description}
              </div>

              {latestSuggestion && (
                <div className="space-y-3 border-t border-border pt-3">
                  <div className="flex items-center justify-between">
                    <h3 className="text-sm font-semibold">AI Suggestion &amp; Evidence</h3>
                    <Badge
                      variant={
                        latestSuggestion.decision_status === "approved" ||
                        latestSuggestion.decision_status === "edited_approved"
                          ? "success"
                          : latestSuggestion.decision_status === "rejected"
                          ? "danger"
                          : "warning"
                      }
                    >
                      {latestSuggestion.decision_status.replace("_", " ")}
                    </Badge>
                  </div>

                  <p className="text-xs text-muted-foreground">
                    {latestSuggestion.evidence_summary}
                  </p>

                  {latestSuggestion.recommended_actions.length > 0 && (
                    <ul className="list-disc pl-5 text-xs space-y-1">
                      {latestSuggestion.recommended_actions.map((a, idx) => (
                        <li key={idx}>{a}</li>
                      ))}
                    </ul>
                  )}

                  <div>
                    <label className="text-xs font-medium">
                      Suggested / Final Customer Response (Human Approval Required)
                    </label>
                    <Textarea
                      rows={5}
                      value={editedDraft}
                      onChange={(e) => setEditedDraft(e.target.value)}
                    />
                  </div>

                  <div className="grid gap-2 sm:grid-cols-2">
                    <Input
                      placeholder="Resolution notes (optional)"
                      value={resolutionNotes}
                      onChange={(e) => setResolutionNotes(e.target.value)}
                    />
                    <Input
                      placeholder="Rejection reason (if rejecting)"
                      value={rejectionReason}
                      onChange={(e) => setRejectionReason(e.target.value)}
                    />
                  </div>

                  <div className="flex flex-wrap gap-2">
                    <Button
                      size="sm"
                      disabled={reviewMut.isPending}
                      onClick={() =>
                        reviewMut.mutate({
                          ticketId: selectedTicket.id,
                          suggestionId: latestSuggestion.id,
                          decision: "approve",
                        })
                      }
                    >
                      <Check className="h-3.5 w-3.5" />
                      Approve Draft
                    </Button>
                    <Button
                      size="sm"
                      variant="secondary"
                      disabled={reviewMut.isPending || !editedDraft.trim()}
                      onClick={() =>
                        reviewMut.mutate({
                          ticketId: selectedTicket.id,
                          suggestionId: latestSuggestion.id,
                          decision: "edit_and_approve",
                        })
                      }
                    >
                      Edit &amp; Approve
                    </Button>
                    <Button
                      size="sm"
                      variant="destructive"
                      disabled={reviewMut.isPending}
                      onClick={() =>
                        reviewMut.mutate({
                          ticketId: selectedTicket.id,
                          suggestionId: latestSuggestion.id,
                          decision: "reject",
                        })
                      }
                    >
                      <XCircle className="h-3.5 w-3.5" />
                      Reject Suggestion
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
