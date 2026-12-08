import React, { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiRequest } from "@/api/client";
import { useAuth } from "@/hooks/useAuth";
import { useTheme } from "@/hooks/useTheme";
import { useToast } from "@/hooks/useToast";
import { Badge, Button, Card, Input, Select } from "@/components/ui/primitives";
import type { User, UserRole } from "@/types";

export function SettingsPage() {
  const { user, organization } = useAuth();
  const { theme, toggleTheme } = useTheme();
  const { toast } = useToast();
  const queryClient = useQueryClient();

  const [email, setEmail] = useState("");
  const [fullName, setFullName] = useState("");
  const [password, setPassword] = useState("");
  const [role, setRole] = useState<UserRole>("support_agent");

  const canManageUsers = user?.role === "org_admin" || user?.role === "super_admin";

  const usersQ = useQuery({
    queryKey: ["org-users"],
    enabled: canManageUsers,
    queryFn: () => apiRequest<User[]>("/organizations/users"),
  });

  const createUserMut = useMutation({
    mutationFn: () =>
      apiRequest("/organizations/users", {
        method: "POST",
        body: JSON.stringify({ email, full_name: fullName, password, role }),
      }),
    onSuccess: () => {
      setEmail("");
      setFullName("");
      setPassword("");
      queryClient.invalidateQueries({ queryKey: ["org-users"] });
      toast({ title: "Team member created", variant: "success" });
    },
    onError: (err) => {
      toast({
        title: "Could not create user",
        description: err instanceof Error ? err.message : undefined,
        variant: "error",
      });
    },
  });

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Workspace &amp; Access Settings</h1>
        <p className="text-sm text-muted-foreground">
          Organization metadata, display preferences, and role-based access control.
        </p>
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <Card className="p-5 space-y-3 text-sm">
          <h2 className="font-semibold">Organization Profile</h2>
          <div className="grid grid-cols-2 gap-2 text-xs">
            <span className="text-muted-foreground">Organization Name</span>
            <span className="font-medium">{organization?.name}</span>
            <span className="text-muted-foreground">Slug</span>
            <span className="font-mono">{organization?.slug}</span>
            <span className="text-muted-foreground">Industry</span>
            <span>{organization?.industry}</span>
            <span className="text-muted-foreground">Your Role</span>
            <span><Badge variant="info">{user?.role}</Badge></span>
          </div>
        </Card>

        <Card className="p-5 space-y-3">
          <h2 className="text-sm font-semibold">Appearance</h2>
          <p className="text-xs text-muted-foreground">
            Current theme: <strong className="capitalize">{theme}</strong>
          </p>
          <Button size="sm" variant="outline" onClick={toggleTheme}>
            Switch to {theme === "dark" ? "Light" : "Dark"} Theme
          </Button>
        </Card>
      </div>

      {canManageUsers && (
        <div className="grid gap-6 lg:grid-cols-12">
          <Card className="lg:col-span-7 p-5 space-y-3">
            <h2 className="text-sm font-semibold">Organization Members</h2>
            <div className="divide-y divide-border text-xs">
              {(usersQ.data || []).map((u) => (
                <div key={u.id} className="py-2.5 flex items-center justify-between">
                  <div>
                    <p className="font-medium">{u.full_name}</p>
                    <p className="text-muted-foreground">{u.email}</p>
                  </div>
                  <Badge variant="info">{u.role}</Badge>
                </div>
              ))}
            </div>
          </Card>

          <Card className="lg:col-span-5 p-5 space-y-3">
            <h2 className="text-sm font-semibold">Add Organization Member</h2>
            <form
              onSubmit={(e) => {
                e.preventDefault();
                createUserMut.mutate();
              }}
              className="space-y-2.5"
            >
              <Input
                required
                placeholder="Full Name"
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
              />
              <Input
                required
                type="email"
                placeholder="Work Email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
              />
              <Input
                required
                type="password"
                minLength={8}
                placeholder="Initial Password (min 8 chars)"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
              />
              <Select
                className="w-full"
                value={role}
                onChange={(e) => setRole(e.target.value as UserRole)}
              >
                <option value="org_admin">Organization Admin</option>
                <option value="manager">Manager</option>
                <option value="support_agent">Support Agent</option>
                <option value="viewer">Viewer</option>
              </Select>
              <Button type="submit" size="sm" disabled={createUserMut.isPending}>
                Create Member
              </Button>
            </form>
          </Card>
        </div>
      )}
    </div>
  );
}
