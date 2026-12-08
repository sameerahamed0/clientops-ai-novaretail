import React, { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Download } from "lucide-react";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { apiRequest, downloadCsvReport } from "@/api/client";
import { useToast } from "@/hooks/useToast";
import { Button, Card, Select, Skeleton } from "@/components/ui/primitives";
import type { AnalyticsOverview } from "@/types";

const CHART_COLORS = ["#2563eb", "#10b981", "#f59e0b", "#ef4444", "#8b5cf6", "#06b6d4", "#64748b"];

export function AnalyticsPage() {
  const { toast } = useToast();
  const [days, setDays] = useState("30");
  const [category, setCategory] = useState("");

  const q = useQuery({
    queryKey: ["analytics", days, category],
    queryFn: () => {
      const params = new URLSearchParams({ days });
      if (category) params.set("category", category);
      return apiRequest<AnalyticsOverview>(`/analytics/overview?${params.toString()}`);
    },
  });

  const s = q.data?.summary;

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Business Intelligence &amp; Analytics</h1>
          <p className="text-sm text-muted-foreground">
            Real database-backed support performance, AI approval rates, and knowledge usage.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Select value={days} onChange={(e) => setDays(e.target.value)}>
            <option value="7">Last 7 days</option>
            <option value="30">Last 30 days</option>
            <option value="90">Last 90 days</option>
          </Select>
          <Select value={category} onChange={(e) => setCategory(e.target.value)}>
            <option value="">All Categories</option>
            <option value="Order Issues">Order Issues</option>
            <option value="Refunds">Refunds</option>
            <option value="Payments">Payments</option>
            <option value="Shipping">Shipping</option>
            <option value="Product Information">Product Information</option>
            <option value="Technical Issues">Technical Issues</option>
            <option value="General Queries">General Queries</option>
          </Select>
          <Button
            variant="outline"
            size="sm"
            onClick={() =>
              downloadCsvReport(category || undefined).catch(() =>
                toast({ title: "Export failed", variant: "error" })
              )
            }
          >
            <Download className="h-4 w-4" />
            Export CSV
          </Button>
        </div>
      </div>

      {q.isLoading ? (
        <Skeleton className="h-72" />
      ) : (
        <>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
            <Card className="p-4">
              <p className="text-xs text-muted-foreground">Total Tickets</p>
              <p className="text-xl font-bold mt-1">{s?.total_tickets ?? 0}</p>
            </Card>
            <Card className="p-4">
              <p className="text-xs text-muted-foreground">Open / Pending</p>
              <p className="text-xl font-bold mt-1">
                {(s?.open_tickets ?? 0) + (s?.pending_approval_tickets ?? 0)}
              </p>
            </Card>
            <Card className="p-4">
              <p className="text-xs text-muted-foreground">Resolved</p>
              <p className="text-xl font-bold mt-1">{s?.resolved_tickets ?? 0}</p>
            </Card>
            <Card className="p-4">
              <p className="text-xs text-muted-foreground">Avg Resolution</p>
              <p className="text-xl font-bold mt-1">{s?.avg_resolution_hours ?? 0} h</p>
            </Card>
            <Card className="p-4">
              <p className="text-xs text-muted-foreground">AI Approval / Reject</p>
              <p className="text-xl font-bold mt-1">
                {s?.ai_approval_rate_pct ?? 0}% / {s?.ai_rejection_rate_pct ?? 0}%
              </p>
            </Card>
          </div>

          <div className="grid gap-6 lg:grid-cols-2">
            <Card className="p-5">
              <h2 className="text-sm font-semibold mb-4">Daily Ticket Volume &amp; Resolutions</h2>
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <AreaChart data={q.data?.daily_ticket_trends || []}>
                    <CartesianGrid strokeDasharray="3 3" opacity={0.2} />
                    <XAxis dataKey="date" tick={{ fontSize: 11 }} />
                    <YAxis tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Area type="monotone" dataKey="total" stroke="#2563eb" fill="#2563eb" fillOpacity={0.2} />
                    <Area type="monotone" dataKey="resolved" stroke="#10b981" fill="#10b981" fillOpacity={0.2} />
                  </AreaChart>
                </ResponsiveContainer>
              </div>
            </Card>

            <Card className="p-5">
              <h2 className="text-sm font-semibold mb-4">Tickets by Category</h2>
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={q.data?.tickets_by_category || []}>
                    <CartesianGrid strokeDasharray="3 3" opacity={0.2} />
                    <XAxis dataKey="category" tick={{ fontSize: 10 }} />
                    <YAxis tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Bar dataKey="count" fill="#2563eb" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </Card>

            <Card className="p-5">
              <h2 className="text-sm font-semibold mb-4">Priority Distribution</h2>
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie
                      data={q.data?.tickets_by_priority || []}
                      dataKey="count"
                      nameKey="priority"
                      outerRadius={85}
                      label
                    >
                      {(q.data?.tickets_by_priority || []).map((_, idx) => (
                        <Cell key={idx} fill={CHART_COLORS[idx % CHART_COLORS.length]} />
                      ))}
                    </Pie>
                    <Tooltip />
                  </PieChart>
                </ResponsiveContainer>
              </div>
            </Card>

            <Card className="p-5">
              <h2 className="text-sm font-semibold mb-4">Customer Sentiment Distribution</h2>
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={q.data?.sentiment_distribution || []}>
                    <CartesianGrid strokeDasharray="3 3" opacity={0.2} />
                    <XAxis dataKey="sentiment" tick={{ fontSize: 11 }} />
                    <YAxis tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Bar dataKey="count" fill="#8b5cf6" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </Card>
          </div>
        </>
      )}
    </div>
  );
}
