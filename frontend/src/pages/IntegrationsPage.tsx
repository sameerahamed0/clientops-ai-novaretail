import React, { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Activity, Package, ShoppingCart, Users, Webhook } from "lucide-react";
import { apiRequest } from "@/api/client";
import { useToast } from "@/hooks/useToast";
import { Badge, Button, Card, Input, Select } from "@/components/ui/primitives";

export function IntegrationsPage() {
  const queryClient = useQueryClient();
  const { toast } = useToast();
  const [tab, setTab] = useState<"orders" | "customers" | "products" | "webhooks">("orders");
  const [connName, setConnName] = useState("");
  const [connType, setConnType] = useState("crm");
  const [baseUrl, setBaseUrl] = useState("");

  const connectorsQ = useQuery({
    queryKey: ["connectors"],
    queryFn: () =>
      apiRequest<
        Array<{
          id: string;
          name: string;
          connector_type: string;
          adapter_key: string;
          is_demo_adapter: boolean;
          last_status: string;
        }>
      >("/integrations/connectors"),
  });

  const ordersQ = useQuery({
    queryKey: ["commerce-orders"],
    queryFn: () =>
      apiRequest<
        Array<{
          order_number: string;
          customer_name: string;
          order_status: string;
          payment_status: string;
          shipping_status: string;
          total_amount: number;
        }>
      >("/integrations/commerce/orders?limit=30"),
  });

  const customersQ = useQuery({
    queryKey: ["commerce-customers"],
    queryFn: () =>
      apiRequest<
        Array<{ customer_code: string; full_name: string; email: string; tier: string; lifetime_value: number }>
      >("/integrations/commerce/customers?limit=30"),
  });

  const productsQ = useQuery({
    queryKey: ["commerce-products"],
    queryFn: () =>
      apiRequest<Array<{ sku: string; name: string; category: string; price: number; stock_qty: number }>>(
        "/integrations/commerce/products?limit=30"
      ),
  });

  const webhooksQ = useQuery({
    queryKey: ["webhook-events"],
    queryFn: () =>
      apiRequest<
        Array<{
          id: string;
          event_type: string;
          idempotency_key: string;
          signature_valid: boolean;
          status: string;
          created_at: string;
        }>
      >("/integrations/webhooks/events"),
  });

  const healthMut = useMutation({
    mutationFn: (id: string) =>
      apiRequest<{ status: string }>(`/integrations/connectors/${id}/health-check`, { method: "POST" }),
    onSuccess: (res) => {
      queryClient.invalidateQueries({ queryKey: ["connectors"] });
      toast({ title: `Connector health: ${res.status}`, variant: "success" });
    },
  });

  const addConnMut = useMutation({
    mutationFn: () =>
      apiRequest("/integrations/connectors", {
        method: "POST",
        body: JSON.stringify({
          name: connName,
          connector_type: connType,
          adapter_key: `${connType}_custom`,
          base_url: baseUrl,
          is_demo_adapter: false,
        }),
      }),
    onSuccess: () => {
      setConnName("");
      setBaseUrl("");
      queryClient.invalidateQueries({ queryKey: ["connectors"] });
      toast({ title: "Connector registered", variant: "success" });
    },
    onError: (err) => {
      toast({
        title: "Could not register connector",
        description: err instanceof Error ? err.message : undefined,
        variant: "error",
      });
    },
  });

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Integrations &amp; NovaRetail Commerce</h1>
        <p className="text-sm text-muted-foreground">
          Manage external API connectors, simulated NovaRetail ERP/OMS adapter data, and HMAC webhooks.
        </p>
      </div>

      {/* Connectors */}
      <div className="grid gap-4 lg:grid-cols-2">
        <Card className="p-5 space-y-3">
          <h2 className="text-sm font-semibold">Configured Connectors</h2>
          {(connectorsQ.data || []).map((c) => (
            <div key={c.id} className="flex items-center justify-between border border-border rounded p-3 text-xs">
              <div>
                <p className="font-semibold">{c.name}</p>
                <p className="text-muted-foreground">
                  {c.connector_type} • {c.is_demo_adapter ? "Simulated Demo Adapter" : "External HTTP Connector"}
                </p>
              </div>
              <div className="flex items-center gap-2">
                <Badge variant={c.last_status === "healthy" ? "success" : "warning"}>
                  {c.last_status}
                </Badge>
                <Button size="sm" variant="outline" onClick={() => healthMut.mutate(c.id)}>
                  <Activity className="h-3.5 w-3.5" />
                  Test
                </Button>
              </div>
            </div>
          ))}
        </Card>

        <Card className="p-5 space-y-3">
          <h2 className="text-sm font-semibold">Register External Connector</h2>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              addConnMut.mutate();
            }}
            className="space-y-2.5"
          >
            <Input
              required
              placeholder="Connector Name (e.g. Zendesk Production)"
              value={connName}
              onChange={(e) => setConnName(e.target.value)}
            />
            <div className="grid grid-cols-2 gap-2">
              <Select value={connType} onChange={(e) => setConnType(e.target.value)}>
                <option value="crm">CRM</option>
                <option value="helpdesk">Helpdesk</option>
                <option value="ecommerce">E-Commerce</option>
                <option value="custom_api">Custom API</option>
              </Select>
              <Input
                placeholder="https://api.example.com"
                value={baseUrl}
                onChange={(e) => setBaseUrl(e.target.value)}
              />
            </div>
            <Button type="submit" size="sm" disabled={addConnMut.isPending}>
              Add Connector
            </Button>
          </form>
        </Card>
      </div>

      {/* Commerce Explorer + Webhooks */}
      <Card className="p-5 space-y-4">
        <div className="flex flex-wrap gap-2 border-b border-border pb-3">
          <Button size="sm" variant={tab === "orders" ? "primary" : "outline"} onClick={() => setTab("orders")}>
            <ShoppingCart className="h-3.5 w-3.5" /> Orders ({ordersQ.data?.length ?? 0})
          </Button>
          <Button size="sm" variant={tab === "customers" ? "primary" : "outline"} onClick={() => setTab("customers")}>
            <Users className="h-3.5 w-3.5" /> Customers ({customersQ.data?.length ?? 0})
          </Button>
          <Button size="sm" variant={tab === "products" ? "primary" : "outline"} onClick={() => setTab("products")}>
            <Package className="h-3.5 w-3.5" /> Products ({productsQ.data?.length ?? 0})
          </Button>
          <Button size="sm" variant={tab === "webhooks" ? "primary" : "outline"} onClick={() => setTab("webhooks")}>
            <Webhook className="h-3.5 w-3.5" /> Webhook Events ({webhooksQ.data?.length ?? 0})
          </Button>
        </div>

        <div className="overflow-x-auto">
          {tab === "orders" && (
            <table className="w-full text-xs">
              <thead>
                <tr className="border-b border-border text-left text-muted-foreground">
                  <th className="py-2">Order #</th>
                  <th>Customer</th>
                  <th>Order Status</th>
                  <th>Payment</th>
                  <th>Shipping</th>
                  <th>Total</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border">
                {(ordersQ.data || []).map((o) => (
                  <tr key={o.order_number}>
                    <td className="py-2 font-mono font-semibold">{o.order_number}</td>
                    <td>{o.customer_name}</td>
                    <td><Badge variant="info">{o.order_status}</Badge></td>
                    <td>{o.payment_status}</td>
                    <td><Badge variant={o.shipping_status === "not_shipped" ? "warning" : "success"}>{o.shipping_status}</Badge></td>
                    <td>${o.total_amount.toFixed(2)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}

          {tab === "customers" && (
            <table className="w-full text-xs">
              <thead>
                <tr className="border-b border-border text-left text-muted-foreground">
                  <th className="py-2">Code</th>
                  <th>Name</th>
                  <th>Email</th>
                  <th>Tier</th>
                  <th>LTV</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border">
                {(customersQ.data || []).map((c) => (
                  <tr key={c.customer_code}>
                    <td className="py-2 font-mono">{c.customer_code}</td>
                    <td>{c.full_name}</td>
                    <td>{c.email}</td>
                    <td><Badge variant="neutral">{c.tier}</Badge></td>
                    <td>${c.lifetime_value.toFixed(2)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}

          {tab === "products" && (
            <table className="w-full text-xs">
              <thead>
                <tr className="border-b border-border text-left text-muted-foreground">
                  <th className="py-2">SKU</th>
                  <th>Product</th>
                  <th>Category</th>
                  <th>Price</th>
                  <th>Stock</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border">
                {(productsQ.data || []).map((p) => (
                  <tr key={p.sku}>
                    <td className="py-2 font-mono">{p.sku}</td>
                    <td>{p.name}</td>
                    <td>{p.category}</td>
                    <td>${p.price.toFixed(2)}</td>
                    <td>{p.stock_qty}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}

          {tab === "webhooks" && (
            <table className="w-full text-xs">
              <thead>
                <tr className="border-b border-border text-left text-muted-foreground">
                  <th className="py-2">Event Type</th>
                  <th>Idempotency Key</th>
                  <th>HMAC Valid</th>
                  <th>Status</th>
                  <th>Timestamp</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border">
                {(webhooksQ.data || []).map((w) => (
                  <tr key={w.id}>
                    <td className="py-2 font-mono">{w.event_type}</td>
                    <td className="font-mono">{w.idempotency_key}</td>
                    <td><Badge variant={w.signature_valid ? "success" : "danger"}>{String(w.signature_valid)}</Badge></td>
                    <td>{w.status}</td>
                    <td>{new Date(w.created_at).toLocaleString()}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      </Card>
    </div>
  );
}
