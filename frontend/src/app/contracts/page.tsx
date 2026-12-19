"use client";

import { useEffect, useMemo, useState } from "react";
import { AppShell } from "@/components/AppShell";
import { ContractHealthCard } from "@/components/contracts/ContractHealthCard";
import { CostCenterTree } from "@/components/contracts/CostCenterTree";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import {
  ApiError,
  ContractHealth,
  CostCenterRollup,
  apiClient,
} from "@/lib/api/client";
import {
  buildCostCenterTree,
  fromCostCenterRollups,
} from "@/lib/domain/cost-center-tree";

export default function ContractsPage() {
  const [contracts, setContracts] = useState<ContractHealth[]>([]);
  const [rollups, setRollups] = useState<CostCenterRollup[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    Promise.all([
      apiClient.listContractHealth(),
      apiClient.listCostCenterRollups(),
    ])
      .then(([contractRows, rollupRows]) => {
        if (!active) return;
        setContracts(contractRows);
        setRollups(rollupRows);
      })
      .catch((err: unknown) => {
        if (!active) return;
        setError(
          err instanceof ApiError ? err.message : "Failed to load analytics."
        );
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

  const treeNodes = useMemo(
    () => buildCostCenterTree(fromCostCenterRollups(rollups)),
    [rollups]
  );

  return (
    <AppShell>
      <div className="space-y-6">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">
            Contract Health &amp; Cost-Center Rollups
          </h1>
          <p className="text-sm text-muted-foreground">
            Financial execution overview and hierarchical cost allocation.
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

        <section className="space-y-3">
          <h2 className="text-lg font-semibold">Contracts Ledger</h2>
          {loading ? (
            <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
              {[1, 2, 3].map((item) => (
                <Card key={item}>
                  <CardHeader>
                    <Skeleton className="h-5 w-32" />
                    <Skeleton className="h-4 w-44" />
                  </CardHeader>
                  <CardContent className="space-y-3">
                    <Skeleton className="h-2.5 w-full" />
                    <div className="grid grid-cols-2 gap-3 pt-2">
                      <Skeleton className="h-9 w-full" />
                      <Skeleton className="h-9 w-full" />
                    </div>
                  </CardContent>
                </Card>
              ))}
            </div>
          ) : contracts.length === 0 ? (
            <Card>
              <CardContent className="py-8 text-center text-sm text-muted-foreground">
                No contracts found.
              </CardContent>
            </Card>
          ) : (
            <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
              {contracts.map((contract) => (
                <ContractHealthCard
                  key={contract.contract_id}
                  health={contract}
                />
              ))}
            </div>
          )}
        </section>

        <Card>
          <CardHeader>
            <CardTitle>Cost-Center Subtree Allocation Rollups</CardTitle>
            <CardDescription>
              Direct and subtree-aggregated allocations across active cost
              centers.
            </CardDescription>
          </CardHeader>
          <CardContent>
            {loading ? (
              <div className="space-y-2">
                <Skeleton className="h-10 w-full" />
                <Skeleton className="h-10 w-full" />
                <Skeleton className="h-10 w-full" />
              </div>
            ) : (
              <CostCenterTree nodes={treeNodes} showAmounts />
            )}
          </CardContent>
        </Card>
      </div>
    </AppShell>
  );
}
