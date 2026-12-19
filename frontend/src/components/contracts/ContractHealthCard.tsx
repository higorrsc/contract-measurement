"use client";

import { AlertTriangle } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import type { ContractHealth } from "@/lib/api/client";
import {
  computeContractBarSegments,
  formatCurrencyBRL,
  getContractStatusBadgeVariant,
} from "@/lib/utils";

export function ContractHealthCard({ health }: { health: ContractHealth }) {
  const segments = computeContractBarSegments(health);

  return (
    <Card className="flex flex-col justify-between">
      <CardHeader className="pb-3">
        <div className="flex items-start justify-between gap-2">
          <div className="min-w-0">
            <CardTitle className="truncate text-base">
              {health.contract_number}
            </CardTitle>
            <CardDescription className="truncate">
              {health.supplier_name}
            </CardDescription>
          </div>
          <div className="flex shrink-0 items-center gap-1.5">
            {segments.isOverAllocated && (
              <Badge variant="destructive" className="gap-1">
                <AlertTriangle className="h-3 w-3" />
                Over-allocated
              </Badge>
            )}
            <Badge variant={getContractStatusBadgeVariant(health.status)}>
              {health.status}
            </Badge>
          </div>
        </div>
      </CardHeader>

      <CardContent className="space-y-4">
        <div className="space-y-1.5">
          <div className="flex items-center justify-between text-xs text-muted-foreground">
            <span>Consumption &amp; Reservation</span>
            <span className="font-medium tabular-nums text-foreground">
              {health.consumed_percentage}% consumed
            </span>
          </div>
          <div
            role="progressbar"
            aria-label={`Contract ${health.contract_number} consumption`}
            aria-valuemin={0}
            aria-valuemax={100}
            aria-valuenow={Math.round(segments.consumedPct)}
            className="flex h-2.5 w-full overflow-hidden rounded-full bg-muted"
          >
            <div
              className="h-full bg-primary transition-all"
              style={{ width: `${segments.consumedPct}%` }}
              title={`Consumed: ${segments.consumedPct}%`}
            />
            <div
              className="h-full bg-amber-500 transition-all"
              style={{ width: `${segments.reservedPct}%` }}
              title={`Reserved: ${segments.reservedPct}%`}
            />
          </div>
          <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-muted-foreground">
            <span className="inline-flex items-center gap-1.5">
              <span className="h-2 w-2 rounded-full bg-primary" />
              Consumed
            </span>
            <span className="inline-flex items-center gap-1.5">
              <span className="h-2 w-2 rounded-full bg-amber-500" />
              Reserved
            </span>
            <span className="inline-flex items-center gap-1.5">
              <span className="h-2 w-2 rounded-full bg-muted-foreground/30" />
              Available
            </span>
          </div>
        </div>

        <dl className="grid grid-cols-2 gap-3 border-t pt-3 text-sm">
          <div>
            <dt className="text-xs text-muted-foreground">Total Value</dt>
            <dd className="font-semibold tabular-nums">
              {formatCurrencyBRL(health.total_value)}
            </dd>
          </div>
          <div>
            <dt className="text-xs text-muted-foreground">Available</dt>
            <dd className="font-semibold tabular-nums text-emerald-400">
              {formatCurrencyBRL(health.available_balance)}
            </dd>
          </div>
          <div>
            <dt className="text-xs text-muted-foreground">Consumed</dt>
            <dd className="font-medium tabular-nums">
              {formatCurrencyBRL(health.consumed_balance)}
            </dd>
          </div>
          <div>
            <dt className="text-xs text-muted-foreground">Reserved</dt>
            <dd className="font-medium tabular-nums">
              {formatCurrencyBRL(health.reserved_balance)}
            </dd>
          </div>
        </dl>
      </CardContent>
    </Card>
  );
}
