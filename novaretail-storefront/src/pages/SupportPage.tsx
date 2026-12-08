import React, { useState } from "react";
import { Link } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { LifeBuoy, Send } from "lucide-react";
import { storeApi } from "@/api/client";
import { useStoreAuth } from "@/hooks/useAuth";
import { GlassCard, LiquidButton } from "@/components/ui/liquid";
import type { StoreSupportTicket } from "@/types";

export function SupportPage() {
  const { user } = useStoreAuth();
  const queryClient = useQueryClient();
  const [subject, setSubject] = useState("");
  const [description, setDescription] = useState("");
  const [orderRef, setOrderRef] = useState("");

  const ticketsQ = useQuery({
    queryKey: ["storefront-tickets"],
    enabled: Boolean(user),
    queryFn: () => storeApi<StoreSupportTicket[]>("/storefront/tickets"),
  });

  const createMut = useMutation({
    mutationFn: () =>
      storeApi<StoreSupportTicket>("/storefront/tickets", {
        method: "POST",
        body: JSON.stringify({
          subject,
          description,
          order_reference: orderRef || null,
        }),
      }),
    onSuccess: () => {
      setSubject("");
      setDescription("");
      setOrderRef("");
      queryClient.invalidateQueries({ queryKey: ["storefront-tickets"] });
    },
  });

  if (!user) {
    return (
      <div className="mx-auto max-w-xl px-4 py-16 text-center">
        <GlassCard className="p-8 space-y-4">
          <LifeBuoy className="h-8 w-8 mx-auto text-primary" />
          <h1 className="font-display text-2xl font-bold">NovaRetail Support Center</h1>
          <p className="text-xs text-muted-foreground">
            Sign in to submit support requests and view human-approved specialist replies on your tickets.
          </p>
          <Link to="/account?redirect=/support">
            <LiquidButton>Sign In to Continue</LiquidButton>
          </Link>
        </GlassCard>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-6xl px-4 sm:px-6 py-8 space-y-6">
      <div>
        <p className="text-xs uppercase tracking-widest text-primary font-semibold">
          Integrated ClientOps Care
        </p>
        <h1 className="font-display text-3xl font-bold mt-1">Customer Support</h1>
      </div>

      <div className="grid gap-6 lg:grid-cols-12 items-start">
        <GlassCard className="lg:col-span-5 p-6 space-y-4">
          <h2 className="font-display text-lg font-bold">Submit Support Request</h2>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              createMut.mutate();
            }}
            className="space-y-3 text-xs"
          >
            <input
              required
              placeholder="Subject"
              value={subject}
              onChange={(e) => setSubject(e.target.value)}
              className="w-full h-9 rounded-xl border border-border bg-background px-3"
            />
            <input
              placeholder="Order Reference (e.g. NR-202601)"
              value={orderRef}
              onChange={(e) => setOrderRef(e.target.value)}
              className="w-full h-9 rounded-xl border border-border bg-background px-3"
            />
            <textarea
              required
              rows={4}
              placeholder="How can our specialists help?"
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              className="w-full rounded-xl border border-border bg-background p-3"
            />
            <LiquidButton type="submit" disabled={createMut.isPending}>
              <Send className="h-3.5 w-3.5" />
              {createMut.isPending ? "Submitting..." : "Submit Ticket"}
            </LiquidButton>
          </form>
        </GlassCard>

        <div className="lg:col-span-7 space-y-3">
          <h2 className="font-display text-lg font-bold">Your Support Tickets</h2>
          {(ticketsQ.data || []).map((t) => (
            <GlassCard key={t.id} className="p-5 space-y-2 text-xs">
              <div className="flex items-center justify-between">
                <span className="font-bold text-primary">{t.ticket_number}</span>
                <span className="rounded-full bg-primary/10 text-primary px-2.5 py-0.5 font-semibold capitalize">
                  {t.status.replace("_", " ")}
                </span>
              </div>
              <p className="text-sm font-semibold">{t.subject}</p>
              <p className="text-muted-foreground">{t.description}</p>
              {t.approved_responses.length > 0 && (
                <div className="mt-2 rounded-xl bg-emerald-500/10 border border-emerald-500/20 p-3 space-y-1">
                  <p className="font-semibold text-emerald-600">Approved Specialist Response:</p>
                  <p className="whitespace-pre-wrap">{t.approved_responses[0].response}</p>
                </div>
              )}
            </GlassCard>
          ))}
        </div>
      </div>
    </div>
  );
}
