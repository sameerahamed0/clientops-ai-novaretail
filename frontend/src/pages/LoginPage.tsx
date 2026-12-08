import React, { useState } from "react";
import { ShieldCheck } from "lucide-react";
import { useAuth } from "@/hooks/useAuth";
import { useToast } from "@/hooks/useToast";
import { Button, Card, Input } from "@/components/ui/primitives";

const DEMO_ACCOUNTS = [
  { label: "NovaRetail Admin", email: "admin@novaretail.example", pass: "NovaAdmin!2026" },
  { label: "NovaRetail Manager", email: "manager@novaretail.example", pass: "NovaManager!2026" },
  { label: "Support Agent", email: "agent@novaretail.example", pass: "NovaAgent!2026" },
  { label: "Viewer", email: "viewer@novaretail.example", pass: "NovaViewer!2026" },
];

export function LoginPage() {
  const { login, register } = useAuth();
  const { toast } = useToast();
  const [mode, setMode] = useState<"login" | "register">("login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [fullName, setFullName] = useState("");
  const [orgName, setOrgName] = useState("");
  const [orgSlug, setOrgSlug] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    try {
      if (mode === "login") {
        await login(email, password);
        toast({ title: "Signed in to ClientOps AI", variant: "success" });
      } else {
        await register({
          email,
          password,
          full_name: fullName,
          organization_name: orgName,
          organization_slug: orgSlug,
        });
        toast({ title: "Organization registered successfully", variant: "success" });
      }
    } catch (err) {
      toast({
        title: "Authentication error",
        description: err instanceof Error ? err.message : "Failed to authenticate",
        variant: "error",
      });
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen flex items-center justify-center bg-background p-4">
      <div className="w-full max-w-md space-y-6">
        <div className="text-center space-y-2">
          <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-xl bg-primary text-primary-foreground shadow">
            <ShieldCheck className="h-6 w-6" />
          </div>
          <h1 className="text-2xl font-bold tracking-tight">ClientOps AI</h1>
          <p className="text-sm text-muted-foreground">
            Enterprise AI Deployment &amp; Operations Platform
          </p>
        </div>

        <Card className="p-6 space-y-4">
          <div className="grid grid-cols-2 gap-2 rounded-md bg-muted p-1">
            <button
              type="button"
              onClick={() => setMode("login")}
              className={`rounded py-1.5 text-xs font-semibold ${
                mode === "login" ? "bg-card shadow-sm" : "text-muted-foreground"
              }`}
            >
              Sign In
            </button>
            <button
              type="button"
              onClick={() => setMode("register")}
              className={`rounded py-1.5 text-xs font-semibold ${
                mode === "register" ? "bg-card shadow-sm" : "text-muted-foreground"
              }`}
            >
              Register Organization
            </button>
          </div>

          <form onSubmit={handleSubmit} className="space-y-3">
            {mode === "register" && (
              <>
                <div>
                  <label className="text-xs font-medium">Full Name</label>
                  <Input
                    required
                    value={fullName}
                    onChange={(e) => setFullName(e.target.value)}
                    placeholder="Maya Lin"
                  />
                </div>
                <div>
                  <label className="text-xs font-medium">Organization Name</label>
                  <Input
                    required
                    value={orgName}
                    onChange={(e) => {
                      setOrgName(e.target.value);
                      setOrgSlug(
                        e.target.value
                          .toLowerCase()
                          .replace(/[^a-z0-9]+/g, "-")
                          .replace(/(^-|-$)/g, "")
                      );
                    }}
                    placeholder="NovaRetail"
                  />
                </div>
                <div>
                  <label className="text-xs font-medium">Organization Slug</label>
                  <Input
                    required
                    pattern="^[a-z0-9-]+$"
                    value={orgSlug}
                    onChange={(e) => setOrgSlug(e.target.value)}
                    placeholder="novaretail"
                  />
                </div>
              </>
            )}

            <div>
              <label className="text-xs font-medium">Work Email</label>
              <Input
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="admin@novaretail.example"
              />
            </div>

            <div>
              <label className="text-xs font-medium">Password</label>
              <Input
                type="password"
                required
                minLength={8}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="••••••••"
              />
            </div>

            <Button type="submit" className="w-full" disabled={submitting}>
              {submitting
                ? "Please wait..."
                : mode === "login"
                ? "Sign In"
                : "Create Enterprise Workspace"}
            </Button>
          </form>

          {mode === "login" && (
            <div className="pt-3 border-t border-border">
              <p className="text-[11px] font-medium text-muted-foreground mb-2">
                NovaRetail Seeded Demo Accounts (click to pre-fill):
              </p>
              <div className="grid grid-cols-2 gap-1.5">
                {DEMO_ACCOUNTS.map((acc) => (
                  <Button
                    key={acc.email}
                    type="button"
                    variant="outline"
                    size="sm"
                    onClick={() => {
                      setEmail(acc.email);
                      setPassword(acc.pass);
                    }}
                  >
                    {acc.label}
                  </Button>
                ))}
              </div>
            </div>
          )}
        </Card>
      </div>
    </div>
  );
}
