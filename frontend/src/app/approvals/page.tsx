"use client";

import { useCallback, useEffect, useState } from "react";
import { AppShell } from "@/components/AppShell";
import { ApprovalQueue } from "@/components/approvals/ApprovalQueue";
import { Card, CardContent, CardHeader } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { ApiError, Bulletin, apiClient } from "@/lib/api/client";

export default function ApprovalsPage() {
  const [bulletins, setBulletins] = useState<Bulletin[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const refresh = useCallback(async () => {
    const rows = await apiClient.listBulletins();
    setBulletins(rows);
  }, []);

  useEffect(() => {
    let active = true;
    apiClient
      .listBulletins()
      .then((rows) => {
        if (active) setBulletins(rows);
      })
      .catch((err: unknown) => {
        if (active) {
          setError(
            err instanceof ApiError ? err.message : "Failed to load queue."
          );
        }
      })
      .finally(() => {
        if (active) {
          setLoading(false);
        }
      });

    return () => {
      active = false;
    };
  }, []);

  return (
    <AppShell>
      <div className="space-y-6">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">
            Approval Queue &amp; Invoice Completion
          </h1>
          <p className="text-sm text-muted-foreground">
            Review submitted bulletins and record supplier fiscal invoices.
          </p>
        </div>

        {error && (
          <div
            role="alert"
            className="rounded-md border border-destructive/30 bg-destructive/10 px-4 py-3 text-sm text-destructive"
          >
            {error}
          </div>
        )}

        {loading ? (
          <div className="space-y-6">
            {[1, 2].map((section) => (
              <Card key={section}>
                <CardHeader>
                  <Skeleton className="h-6 w-56" />
                </CardHeader>
                <CardContent className="space-y-2">
                  <Skeleton className="h-10 w-full" />
                  <Skeleton className="h-10 w-full" />
                </CardContent>
              </Card>
            ))}
          </div>
        ) : (
          <ApprovalQueue bulletins={bulletins} onChanged={refresh} />
        )}
      </div>
    </AppShell>
  );
}
