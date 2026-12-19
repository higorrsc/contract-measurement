"use client";

import { useCallback, useEffect, useState } from "react";
import { AppShell } from "@/components/AppShell";
import { BulletinForm } from "@/components/bulletins/BulletinForm";
import { BulletinList } from "@/components/bulletins/BulletinList";
import { Card, CardContent, CardHeader } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import {
  ApiError,
  Bulletin,
  Contract,
  CostCenter,
  apiClient,
} from "@/lib/api/client";

export default function BulletinsPage() {
  const [bulletins, setBulletins] = useState<Bulletin[]>([]);
  const [contracts, setContracts] = useState<Contract[]>([]);
  const [costCenters, setCostCenters] = useState<CostCenter[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const refreshData = useCallback(async () => {
    const [bRows, cRows, ccRows] = await Promise.all([
      apiClient.listBulletins(),
      apiClient.listContracts(),
      apiClient.listCostCenters(),
    ]);
    setBulletins(bRows);
    setContracts(cRows);
    setCostCenters(ccRows);
  }, []);

  useEffect(() => {
    let active = true;
    Promise.all([
      apiClient.listBulletins(),
      apiClient.listContracts(),
      apiClient.listCostCenters(),
    ])
      .then(([bRows, cRows, ccRows]) => {
        if (!active) return;
        setBulletins(bRows);
        setContracts(cRows);
        setCostCenters(ccRows);
      })
      .catch((err: unknown) => {
        if (active) {
          setError(
            err instanceof ApiError ? err.message : "Failed to load data."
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
            Measurement Bulletins
          </h1>
          <p className="text-sm text-muted-foreground">
            Create draft measurement bulletins, preview allocations, and submit
            for approval.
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
          <div className="grid gap-6 lg:grid-cols-2">
            {[1, 2].map((panel) => (
              <Card key={panel}>
                <CardHeader>
                  <Skeleton className="h-6 w-44" />
                </CardHeader>
                <CardContent className="space-y-3">
                  <Skeleton className="h-10 w-full" />
                  <Skeleton className="h-10 w-full" />
                  <Skeleton className="h-10 w-full" />
                </CardContent>
              </Card>
            ))}
          </div>
        ) : (
          <div className="grid gap-6 lg:grid-cols-2 lg:items-start">
            <BulletinForm
              contracts={contracts}
              costCenters={costCenters}
              onCreated={refreshData}
            />
            <BulletinList bulletins={bulletins} onChanged={refreshData} />
          </div>
        )}
      </div>
    </AppShell>
  );
}
