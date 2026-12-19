"use client";

import { ShieldAlert } from "lucide-react";
import { AppShell, useSession } from "@/components/AppShell";
import { AdminSubNav } from "@/components/admin/AdminSubNav";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";

function AdminRoleGate({ children }: { children: React.ReactNode }) {
  const { user, isLoading } = useSession();

  if (isLoading) {
    return (
      <div className="space-y-4">
        <Skeleton className="h-9 w-80" />
        <Skeleton className="h-48 w-full" />
      </div>
    );
  }

  if (!user || user.role !== "ADMIN") {
    return (
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-destructive">
            <ShieldAlert className="h-5 w-5" />
            Access Denied (403)
          </CardTitle>
        </CardHeader>
        <CardContent className="text-sm text-muted-foreground">
          Administrator privileges (ADMIN) are required to manage suppliers,
          cost centers, and contracts.
        </CardContent>
      </Card>
    );
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">
          Master Data Administration
        </h1>
        <p className="text-sm text-muted-foreground">
          Manage suppliers, hierarchical cost centers, and contracts.
        </p>
      </div>
      <AdminSubNav />
      {children}
    </div>
  );
}

export default function AdminLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <AppShell>
      <AdminRoleGate>{children}</AdminRoleGate>
    </AppShell>
  );
}
