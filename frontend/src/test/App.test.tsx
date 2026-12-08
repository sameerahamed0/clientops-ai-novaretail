import React from "react";
import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import { describe, expect, it, vi, beforeEach } from "vitest";
import App from "../App";

describe("ClientOps AI Frontend", () => {
  beforeEach(() => {
    localStorage.clear();
    vi.restoreAllMocks();
  });

  it("renders login page and pre-fills demo account credentials", () => {
    render(<App />);
    expect(screen.getByText("ClientOps AI")).toBeInTheDocument();
    expect(screen.getAllByText("Sign In").length).toBeGreaterThanOrEqual(2);

    fireEvent.click(screen.getByText("NovaRetail Admin"));
    const emailInput = screen.getByPlaceholderText("admin@novaretail.example") as HTMLInputElement;
    expect(emailInput.value).toBe("admin@novaretail.example");
  });

  it("renders dashboard navigation and KPIs when authenticated", async () => {
    localStorage.setItem("clientops_access_token", "fake-access");
    localStorage.setItem("clientops_refresh_token", "fake-refresh");

    vi.stubGlobal(
      "fetch",
      vi.fn(async (url: string) => {
        if (url.includes("/auth/me")) {
          return new Response(
            JSON.stringify({
              user: {
                id: "u1",
                organization_id: "o1",
                email: "admin@novaretail.example",
                full_name: "Maya Lin",
                role: "org_admin",
                is_active: true,
                created_at: new Date().toISOString(),
              },
              organization: {
                id: "o1",
                name: "NovaRetail",
                slug: "novaretail",
                industry: "E-Commerce",
                plan_tier: "enterprise",
                is_active: true,
                created_at: new Date().toISOString(),
              },
            }),
            { status: 200 }
          );
        }
        if (url.includes("/analytics/overview")) {
          return new Response(
            JSON.stringify({
              window_days: 30,
              category_filter: null,
              summary: {
                total_tickets: 55,
                open_tickets: 10,
                pending_approval_tickets: 6,
                in_progress_tickets: 10,
                resolved_tickets: 29,
                avg_resolution_hours: 6.4,
                total_ai_suggestions: 55,
                reviewed_ai_suggestions: 35,
                ai_approval_rate_pct: 85.7,
                ai_rejection_rate_pct: 14.3,
                rag_queries: 12,
                rag_grounded_queries: 10,
                indexed_documents: 6,
              },
              tickets_by_category: [],
              tickets_by_priority: [],
              sentiment_distribution: [],
              daily_ticket_trends: [],
            }),
            { status: 200 }
          );
        }
        return new Response(JSON.stringify([]), { status: 200 });
      })
    );

    render(<App />);
    await waitFor(() => {
      expect(screen.getByText(/Welcome back, Maya Lin/i)).toBeInTheDocument();
    });
    expect(screen.getByText("Knowledge Base")).toBeInTheDocument();
    expect(screen.getByText("Support Tickets")).toBeInTheDocument();
    expect(screen.getByText("AI Agents")).toBeInTheDocument();
  });
});
