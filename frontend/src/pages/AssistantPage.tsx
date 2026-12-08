import React, { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  BookOpen,
  MessageSquarePlus,
  Send,
  ThumbsDown,
  ThumbsUp,
} from "lucide-react";
import { apiRequest, streamRagQuery } from "@/api/client";
import { useToast } from "@/hooks/useToast";
import { Badge, Button, Card, EmptyState, Input } from "@/components/ui/primitives";
import type { AIMessage, Citation } from "@/types";

export function AssistantPage() {
  const queryClient = useQueryClient();
  const { toast } = useToast();
  const [selectedConvId, setSelectedConvId] = useState<string | null>(null);
  const [question, setQuestion] = useState("");
  const [streamingText, setStreamingText] = useState("");
  const [isStreaming, setIsStreaming] = useState(false);
  const [activeCitations, setActiveCitations] = useState<Citation[]>([]);

  const convsQ = useQuery({
    queryKey: ["rag-conversations"],
    queryFn: () =>
      apiRequest<Array<{ id: string; title: string; updated_at: string }>>(
        "/rag/conversations"
      ),
  });

  const convDetailQ = useQuery({
    queryKey: ["rag-conversation", selectedConvId],
    enabled: Boolean(selectedConvId),
    queryFn: () =>
      apiRequest<{ id: string; title: string; messages: AIMessage[] }>(
        `/rag/conversations/${selectedConvId}`
      ),
  });

  const handleNewConversation = async () => {
    try {
      const created = await apiRequest<{ id: string }>("/rag/conversations", {
        method: "POST",
        body: JSON.stringify({ title: "New Enterprise Query" }),
      });
      setSelectedConvId(created.id);
      setActiveCitations([]);
      queryClient.invalidateQueries({ queryKey: ["rag-conversations"] });
    } catch (err) {
      toast({
        title: "Could not create conversation",
        description: err instanceof Error ? err.message : undefined,
        variant: "error",
      });
    }
  };

  const handleAsk = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!question.trim() || isStreaming) return;
    const qText = question.trim();
    setQuestion("");
    setIsStreaming(true);
    setStreamingText("");

    try {
      await streamRagQuery(
        { question: qText, conversation_id: selectedConvId, top_k: 5 },
        (token) => setStreamingText((prev) => prev + token),
        (payload) => {
          setSelectedConvId(payload.conversation_id);
          const msg = payload.message as AIMessage;
          setActiveCitations(msg.citations || []);
          queryClient.invalidateQueries({ queryKey: ["rag-conversations"] });
          queryClient.invalidateQueries({
            queryKey: ["rag-conversation", payload.conversation_id],
          });
        }
      );
    } catch (err) {
      toast({
        title: "RAG Query Failed",
        description: err instanceof Error ? err.message : "Unknown error",
        variant: "error",
      });
    } finally {
      setIsStreaming(false);
      setStreamingText("");
    }
  };

  const sendFeedback = async (msgId: string, feedback: "helpful" | "not_helpful") => {
    try {
      await apiRequest(`/rag/messages/${msgId}/feedback`, {
        method: "POST",
        body: JSON.stringify({ feedback }),
      });
      queryClient.invalidateQueries({ queryKey: ["rag-conversation", selectedConvId] });
      toast({ title: "Feedback recorded", variant: "success" });
    } catch (err) {
      toast({ title: "Feedback failed", variant: "error" });
    }
  };

  const messages = convDetailQ.data?.messages || [];

  return (
    <div className="grid gap-4 lg:grid-cols-12 h-[calc(100vh-8rem)]">
      {/* Conversations Sidebar */}
      <Card className="lg:col-span-3 p-3 flex flex-col overflow-hidden">
        <Button size="sm" onClick={handleNewConversation} className="w-full mb-3">
          <MessageSquarePlus className="h-4 w-4" />
          New Conversation
        </Button>
        <div className="flex-1 overflow-y-auto space-y-1">
          {(convsQ.data || []).map((c) => (
            <button
              key={c.id}
              onClick={() => {
                setSelectedConvId(c.id);
                setActiveCitations([]);
              }}
              className={`w-full text-left rounded-md px-3 py-2 text-xs truncate transition-colors ${
                selectedConvId === c.id
                  ? "bg-primary/10 text-primary font-semibold"
                  : "hover:bg-muted text-muted-foreground"
              }`}
            >
              {c.title}
            </button>
          ))}
        </div>
      </Card>

      {/* Main Chat Window */}
      <Card className="lg:col-span-6 p-4 flex flex-col overflow-hidden">
        <div className="border-b border-border pb-3 mb-3 flex items-center justify-between">
          <div>
            <h1 className="text-base font-semibold">Enterprise Knowledge Assistant</h1>
            <p className="text-xs text-muted-foreground">
              Grounded answers strictly from your organization&apos;s indexed documents
            </p>
          </div>
          <Badge variant="info">Hybrid RAG</Badge>
        </div>

        <div className="flex-1 overflow-y-auto space-y-4 pr-1">
          {messages.length === 0 && !isStreaming && (
            <EmptyState
              icon={<BookOpen className="h-5 w-5" />}
              title="Ask a question about company policies or operations"
              description='Try: "What is our refund policy for an order that has not shipped?"'
            />
          )}

          {messages.map((m) => (
            <div
              key={m.id}
              className={`rounded-lg p-3.5 text-sm ${
                m.role === "user"
                  ? "bg-primary text-primary-foreground ml-10"
                  : "bg-muted/60 border border-border mr-6"
              }`}
            >
              <div className="whitespace-pre-wrap leading-relaxed">{m.content}</div>
              {m.role === "assistant" && (
                <div className="mt-3 pt-2 border-t border-border flex flex-wrap items-center justify-between gap-2 text-xs">
                  <div className="flex flex-wrap items-center gap-1.5">
                    <Badge
                      variant={
                        m.evidence_status === "grounded"
                          ? "success"
                          : m.evidence_status === "partial"
                          ? "warning"
                          : "danger"
                      }
                    >
                      {m.evidence_status}
                    </Badge>
                    {m.confidence_score !== null && (
                      <span className="text-muted-foreground">
                        Confidence {(m.confidence_score * 100).toFixed(0)}%
                      </span>
                    )}
                    <span className="text-muted-foreground">• {m.provider_mode}</span>
                    {m.citations.length > 0 && (
                      <button
                        type="button"
                        onClick={() => setActiveCitations(m.citations)}
                        className="text-primary hover:underline font-medium"
                      >
                        View {m.citations.length} source(s)
                      </button>
                    )}
                  </div>
                  <div className="flex items-center gap-1">
                    <button
                      aria-label="Helpful"
                      onClick={() => sendFeedback(m.id, "helpful")}
                      className={`p-1 rounded hover:bg-muted ${
                        m.feedback === "helpful" ? "text-emerald-600" : "text-muted-foreground"
                      }`}
                    >
                      <ThumbsUp className="h-3.5 w-3.5" />
                    </button>
                    <button
                      aria-label="Not helpful"
                      onClick={() => sendFeedback(m.id, "not_helpful")}
                      className={`p-1 rounded hover:bg-muted ${
                        m.feedback === "not_helpful" ? "text-red-600" : "text-muted-foreground"
                      }`}
                    >
                      <ThumbsDown className="h-3.5 w-3.5" />
                    </button>
                  </div>
                </div>
              )}
            </div>
          ))}

          {isStreaming && (
            <div className="rounded-lg p-3.5 text-sm bg-muted/60 border border-border mr-6 whitespace-pre-wrap">
              {streamingText || "Retrieving enterprise knowledge and validating citations..."}
            </div>
          )}
        </div>

        <form onSubmit={handleAsk} className="mt-3 pt-3 border-t border-border flex gap-2">
          <Input
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            placeholder="Ask about refunds, shipping, warranties, or SLAs..."
            disabled={isStreaming}
          />
          <Button type="submit" disabled={isStreaming || !question.trim()}>
            <Send className="h-4 w-4" />
            Ask
          </Button>
        </form>
      </Card>

      {/* Source Citation Panel */}
      <Card className="lg:col-span-3 p-4 flex flex-col overflow-hidden">
        <h2 className="text-sm font-semibold border-b border-border pb-2.5 mb-3">
          Source Citations
        </h2>
        <div className="flex-1 overflow-y-auto space-y-3">
          {activeCitations.length === 0 ? (
            <p className="text-xs text-muted-foreground">
              Source document references and chunk excerpts appear here when an answer is generated or selected.
            </p>
          ) : (
            activeCitations.map((c, idx) => (
              <div key={idx} className="rounded-md border border-border p-3 text-xs space-y-1.5">
                <div className="flex items-center justify-between gap-2">
                  <Badge variant="info">[{c.marker}]</Badge>
                  <span className="text-muted-foreground">Score {c.score.toFixed(2)}</span>
                </div>
                <p className="font-semibold break-all">{c.filename}</p>
                <p className="text-[11px] text-muted-foreground">
                  {c.source_location}
                </p>
                <p className="text-muted-foreground leading-relaxed">{c.excerpt}...</p>
              </div>
            ))
          )}
        </div>
      </Card>
    </div>
  );
}
