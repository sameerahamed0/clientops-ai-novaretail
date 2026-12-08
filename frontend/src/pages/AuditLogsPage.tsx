import React from "react";
import { useQuery } from "@tanstack/react-query";
import { apiRequest } from "@/api/client";
import { Badge, Card, Skeleton } from "@/components/ui/primitives";

export function AuditLogsPage() {
  const q = useQuery({
    queryKey: ["audit-logs"],
    queryFn: () =>
      apiRequest<
        Array<{
          id: string;
          user_id: string | null;
          action: string;
          resource_type: string;
          resource_id: string | null;
          details: Record<string, unknown>;
          correlation_id: string | null;
          created_at: string;
        }>
      >("/monitoring/audit-logs"),
  });

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Security &amp; Compliance Audit Logs</h1>
        <p className="text-sm text-muted-foreground">
          Immutable tenant-isolated record of authentication, document, ticket, and AI agent decisions.
        </p>
      </div>

      <Card className="p-5 overflow-x-auto">
        {q.isLoading ? (
          <Skeleton className="h-64" />
        ) : (
          <table className="w-full text-xs">
            <thead>
              <tr className="border-b border-border text-left text-muted-foreground">
                <th className="py-2">Timestamp</th>
                <th>Action</th>
                <th>Resource</th>
                <th>Correlation ID</th>
                <th>Details</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {(q.data || []).map((log) => (
                <tr key={log.id}>
                  <td className="py-2 whitespace-nowrap">
                    {new Date(log.created_at).toLocaleString()}
                  </td>
                  <td><Badge variant="info">{log.action}</Badge></td>
                  <td className="font-mono">{log.resource_type}</td>
                  <td className="font-mono text-muted-foreground">{log.correlation_id || "-"}</td>
                  <td className="max-w-xs truncate text-muted-foreground">
                    {JSON.stringify(log.details)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </Card>
    </div>
  );
}
