import React from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { FlaskConical } from "lucide-react";
import { apiRequest } from "@/api/client";
import { Badge, Button, Card, Skeleton } from "@/components/ui/primitives";

interface MetricBucket {
  count: number;
  failures: number;
  avg_latency_ms: number;
}

interface OpsTelemetry {
  window_hours: number;
  ai_provider_mode: string;
  embedding_provider_mode: string;
  api_requests: MetricBucket;
  ai_requests: MetricBucket;
  retrieval: MetricBucket;
  embeddings: MetricBucket;
  ingestion: MetricBucket;
  agent_executions: MetricBucket;
  integrations: MetricBucket;
  token_usage: { available: boolean; prompt_tokens?: number; completion_tokens?: number; reason?: string };
  document_pipeline: Record<string, number>;
}

interface EvalReport {
  limitations: string;
  metrics: Record<string, number>;
  rag_cases: Array<{
    id: string;
    question: string;
    evidence_status: string;
    citation_correct: boolean;
    grounded_pass: boolean;
    cited_files: string[];
  }>;
  classification_cases: Array<{
    id: string;
    expected_category: string;
    predicted_category: string;
    correct: boolean;
  }>;
}

export function MonitoringPage() {
  const opsQ = useQuery({
    queryKey: ["monitoring-operations"],
    queryFn: () => apiRequest<OpsTelemetry>("/monitoring/operations"),
  });

  const evalMut = useMutation({
    mutationFn: () => apiRequest<EvalReport>("/monitoring/evaluation/run", { method: "POST" }),
  });

  const d = opsQ.data;
  const rows: Array<[string, MetricBucket | undefined]> = [
    ["API Requests", d?.api_requests],
    ["AI Generations", d?.ai_requests],
    ["Vector Retrieval", d?.retrieval],
    ["Embeddings", d?.embeddings],
    ["Document Ingestion", d?.ingestion],
    ["LangGraph Agents", d?.agent_executions],
    ["Integrations", d?.integrations],
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Production Monitoring &amp; AI Evaluation</h1>
          <p className="text-sm text-muted-foreground">
            Real-time latency, error rates, token accounting, and reproducible RAG quality checks.
          </p>
        </div>
        <Button onClick={() => evalMut.mutate()} disabled={evalMut.isPending}>
          <FlaskConical className="h-4 w-4" />
          {evalMut.isPending ? "Running Eval..." : "Run AI Evaluation Suite"}
        </Button>
      </div>

      {opsQ.isLoading ? (
        <Skeleton className="h-48" />
      ) : (
        <>
          <div className="grid gap-4 sm:grid-cols-3">
            <Card className="p-4 text-xs space-y-1">
              <p className="text-muted-foreground">Active AI / Embedding Providers</p>
              <p className="text-sm font-semibold">
                LLM: <Badge variant="info">{d?.ai_provider_mode}</Badge>{" "}
                Embeddings: <Badge variant="info">{d?.embedding_provider_mode}</Badge>
              </p>
            </Card>
            <Card className="p-4 text-xs space-y-1">
              <p className="text-muted-foreground">Token Usage (24h)</p>
              {d?.token_usage.available ? (
                <p className="text-sm font-semibold">
                  {d.token_usage.prompt_tokens} prompt / {d.token_usage.completion_tokens} completion
                </p>
              ) : (
                <p className="text-sm font-semibold text-amber-600 dark:text-amber-400">
                  Unavailable ({d?.token_usage.reason})
                </p>
              )}
            </Card>
            <Card className="p-4 text-xs space-y-1">
              <p className="text-muted-foreground">Document Pipeline</p>
              <p className="text-sm font-semibold">
                Completed: {d?.document_pipeline.completed ?? 0} • Failed: {d?.document_pipeline.failed ?? 0}
              </p>
            </Card>
          </div>

          <Card className="p-5 overflow-x-auto">
            <h2 className="text-sm font-semibold mb-3">Subsystem Telemetry (24h)</h2>
            <table className="w-full text-xs">
              <thead>
                <tr className="border-b border-border text-left text-muted-foreground">
                  <th className="py-2">Subsystem</th>
                  <th>Total Requests</th>
                  <th>Failures</th>
                  <th>Avg Latency (ms)</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border">
                {rows.map(([label, bucket]) => (
                  <tr key={label}>
                    <td className="py-2 font-medium">{label}</td>
                    <td>{bucket?.count ?? 0}</td>
                    <td>
                      <Badge variant={(bucket?.failures ?? 0) > 0 ? "danger" : "success"}>
                        {bucket?.failures ?? 0}
                      </Badge>
                    </td>
                    <td>{bucket?.avg_latency_ms ?? 0} ms</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </Card>
        </>
      )}

      {evalMut.data && (
        <Card className="p-5 space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold">AI Evaluation Results</h2>
            <Badge variant="info">Live Benchmark Run</Badge>
          </div>
          <p className="text-xs text-muted-foreground">{evalMut.data.limitations}</p>
          <div className="grid gap-3 sm:grid-cols-5">
            {Object.entries(evalMut.data.metrics).map(([k, v]) => (
              <div key={k} className="rounded border border-border p-3 text-xs">
                <p className="text-muted-foreground capitalize">{k.replace(/_/g, " ")}</p>
                <p className="text-lg font-bold mt-1">{(v * 100).toFixed(0)}%</p>
              </div>
            ))}
          </div>
        </Card>
      )}
    </div>
  );
}
