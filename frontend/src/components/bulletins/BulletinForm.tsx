"use client";

import { FormEvent, useEffect, useState } from "react";
import { Plus, Trash2 } from "lucide-react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import {
  ApiError,
  Contract,
  CostCenter,
  PreviewAllocationResponse,
  apiClient,
} from "@/lib/api/client";
import { formatCurrencyBRL } from "@/lib/utils";

interface AllocationRow {
  cost_center_id: string;
  percentage: string;
}

interface BulletinFormProps {
  contracts: Contract[];
  costCenters: CostCenter[];
  onCreated: () => Promise<void> | void;
}

export function BulletinForm({
  contracts,
  costCenters,
  onCreated,
}: BulletinFormProps) {
  const [contractId, setContractId] = useState(contracts[0]?.id ?? "");
  const [bulletinNumber, setBulletinNumber] = useState("");
  const [periodStart, setPeriodStart] = useState("2026-01-01");
  const [periodEnd, setPeriodEnd] = useState("2026-01-31");
  const [totalAmount, setTotalAmount] = useState("1000.00");
  const [allocations, setAllocations] = useState<AllocationRow[]>([
    { cost_center_id: "", percentage: "100.00" },
  ]);
  const [preview, setPreview] = useState<PreviewAllocationResponse | null>(
    null
  );
  const [previewError, setPreviewError] = useState<string | null>(null);
  const [validationError, setValidationError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const selectedContractId = contractId || contracts[0]?.id || "";

  useEffect(() => {
    const validRows = allocations.filter(
      (a) => a.cost_center_id && a.percentage.trim() !== ""
    );
    if (validRows.length === 0 || !totalAmount.trim()) {
      return;
    }

    const handle = setTimeout(() => {
      setPreviewError(null);
      apiClient
        .previewAllocations(totalAmount, validRows)
        .then(setPreview)
        .catch((err: unknown) => {
          setPreview(null);
          setPreviewError(
            err instanceof ApiError ? err.message : "Preview failed."
          );
        });
    }, 300);

    return () => clearTimeout(handle);
  }, [totalAmount, allocations]);

  const hasValidPreviewInput =
    totalAmount.trim() !== "" &&
    allocations.some((a) => a.cost_center_id && a.percentage.trim() !== "");
  const activePreview = hasValidPreviewInput ? preview : null;

  const percentageSum = allocations.reduce((acc, row) => {
    const parsed = Number(row.percentage);
    return acc + (Number.isFinite(parsed) ? parsed : 0);
  }, 0);

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    setValidationError(null);

    if (!selectedContractId) {
      setValidationError("Select a contract.");
      return;
    }
    if (!bulletinNumber.trim()) {
      setValidationError("Bulletin number is required.");
      return;
    }
    if (allocations.some((a) => !a.cost_center_id)) {
      setValidationError("Select a cost center for every allocation row.");
      return;
    }
    if (Math.abs(percentageSum - 100) > 0.01) {
      setValidationError("Allocation percentages must sum to 100.00%.");
      return;
    }

    setSubmitting(true);
    try {
      await apiClient.createBulletin({
        contract_id: selectedContractId,
        bulletin_number: bulletinNumber.trim(),
        period_start: periodStart,
        period_end: periodEnd,
        total_amount: totalAmount,
        allocations,
      });
      toast.success(`Draft bulletin ${bulletinNumber.trim()} created.`);
      setBulletinNumber("");
      await onCreated();
    } catch (err: unknown) {
      const msg = err instanceof ApiError ? err.message : "Create failed.";
      setValidationError(msg);
      toast.error(msg);
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle>New Draft Bulletin</CardTitle>
      </CardHeader>
      <CardContent>
        {validationError && (
          <div
            role="alert"
            className="mb-4 rounded-md border border-destructive/30 bg-destructive/10 px-3 py-2 text-sm text-destructive"
          >
            {validationError}
          </div>
        )}
        <form onSubmit={handleSubmit} className="space-y-4">
          <div className="grid gap-4 sm:grid-cols-2">
            <div className="space-y-2">
              <Label htmlFor="bulletin-contract">Contract</Label>
              <Select
                value={selectedContractId}
                onValueChange={(value) => setContractId(value ?? "")}
              >
                <SelectTrigger id="bulletin-contract" className="w-full">
                  <SelectValue placeholder="Select contract" />
                </SelectTrigger>
                <SelectContent>
                  {contracts.map((c) => (
                    <SelectItem key={c.id} value={c.id}>
                      {c.contract_number} ({c.status})
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>

            <div className="space-y-2">
              <Label htmlFor="bulletin-number">Bulletin Number</Label>
              <Input
                id="bulletin-number"
                required
                placeholder="BM-2026-001"
                value={bulletinNumber}
                onChange={(e) => setBulletinNumber(e.target.value)}
              />
            </div>

            <div className="space-y-2">
              <Label htmlFor="period-start">Period Start</Label>
              <Input
                id="period-start"
                type="date"
                required
                value={periodStart}
                onChange={(e) => setPeriodStart(e.target.value)}
              />
            </div>

            <div className="space-y-2">
              <Label htmlFor="period-end">Period End</Label>
              <Input
                id="period-end"
                type="date"
                required
                value={periodEnd}
                onChange={(e) => setPeriodEnd(e.target.value)}
              />
            </div>

            <div className="space-y-2 sm:col-span-2">
              <Label htmlFor="total-amount">Total Amount</Label>
              <Input
                id="total-amount"
                required
                value={totalAmount}
                onChange={(e) => setTotalAmount(e.target.value)}
              />
            </div>
          </div>

          <div className="space-y-2 border-t pt-4">
            <div className="flex items-center justify-between">
              <Label>Cost Center Allocations</Label>
              <span className="text-xs text-muted-foreground tabular-nums">
                Sum: {percentageSum.toFixed(2)}%
              </span>
            </div>

            <div className="space-y-2">
              {allocations.map((row, idx) => (
                <div
                  key={idx}
                  className="grid grid-cols-1 gap-2 sm:grid-cols-[1fr_110px_auto]"
                >
                  <Select
                    value={row.cost_center_id}
                    onValueChange={(value) => {
                      const next = [...allocations];
                      next[idx] = {
                        ...next[idx],
                        cost_center_id: value ?? "",
                      };
                      setAllocations(next);
                    }}
                  >
                    <SelectTrigger
                      aria-label={`Cost center row ${idx + 1}`}
                      className="w-full"
                    >
                      <SelectValue placeholder="Select cost center" />
                    </SelectTrigger>
                    <SelectContent>
                      {costCenters.map((cc) => (
                        <SelectItem key={cc.id} value={cc.id}>
                          {cc.code} - {cc.name}
                        </SelectItem>
                      ))}
                    </SelectContent>
                  </Select>

                  <Input
                    aria-label={`Percentage row ${idx + 1}`}
                    value={row.percentage}
                    onChange={(e) => {
                      const next = [...allocations];
                      next[idx] = {
                        ...next[idx],
                        percentage: e.target.value,
                      };
                      setAllocations(next);
                    }}
                    placeholder="%"
                  />

                  <Button
                    type="button"
                    variant="outline"
                    size="icon"
                    aria-label={`Remove allocation row ${idx + 1}`}
                    disabled={allocations.length === 1}
                    onClick={() =>
                      setAllocations(allocations.filter((_, i) => i !== idx))
                    }
                  >
                    <Trash2 className="h-4 w-4" />
                  </Button>
                </div>
              ))}
            </div>

            <Button
              type="button"
              variant="outline"
              size="sm"
              onClick={() =>
                setAllocations([
                  ...allocations,
                  { cost_center_id: "", percentage: "0.00" },
                ])
              }
            >
              <Plus className="mr-1.5 h-3.5 w-3.5" />
              Add Allocation
            </Button>
          </div>

          {previewError && (
            <p className="text-xs text-destructive">{previewError}</p>
          )}

          {activePreview && (
            <div className="rounded-md border bg-muted/40 p-3 text-xs">
              <p className="font-medium text-foreground">
                Live Allocation Preview (
                {formatCurrencyBRL(activePreview.total_amount)})
              </p>
              <ul className="mt-1.5 space-y-1 text-muted-foreground">
                {activePreview.items.map((item) => (
                  <li
                    key={item.cost_center_id}
                    className="flex justify-between tabular-nums"
                  >
                    <span>
                      {item.cost_center_code} ({item.percentage}%)
                    </span>
                    <span className="font-medium text-foreground">
                      {formatCurrencyBRL(item.amount)}
                    </span>
                  </li>
                ))}
              </ul>
            </div>
          )}

          <Button type="submit" className="w-full" disabled={submitting}>
            {submitting ? "Creating Draft..." : "Create Draft"}
          </Button>
        </form>
      </CardContent>
    </Card>
  );
}
