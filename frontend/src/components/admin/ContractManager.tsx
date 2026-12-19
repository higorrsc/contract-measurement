"use client";

import { FormEvent, useCallback, useEffect, useState } from "react";
import { Pencil, Plus } from "lucide-react";
import { toast } from "sonner";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import {
  ApiError,
  Contract,
  ContractStatus,
  Supplier,
  apiClient,
} from "@/lib/api/client";
import {
  formatCurrencyBRL,
  formatDateBR,
  getContractStatusBadgeVariant,
} from "@/lib/utils";

const CONTRACT_STATUSES: ContractStatus[] = ["ACTIVE", "SUSPENDED", "CLOSED"];

export function ContractManager() {
  const [contracts, setContracts] = useState<Contract[]>([]);
  const [suppliers, setSuppliers] = useState<Supplier[]>([]);
  const [loading, setLoading] = useState(true);

  const [supplierId, setSupplierId] = useState("");
  const [contractNumber, setContractNumber] = useState("");
  const [totalValue, setTotalValue] = useState("100000.00");
  const [startDate, setStartDate] = useState("2026-01-01");
  const [endDate, setEndDate] = useState("2026-12-31");
  const [submitting, setSubmitting] = useState(false);

  const [editTarget, setEditTarget] = useState<Contract | null>(null);
  const [editValue, setEditValue] = useState("");
  const [editStatus, setEditStatus] = useState<ContractStatus>("ACTIVE");
  const [editStart, setEditStart] = useState("");
  const [editEnd, setEditEnd] = useState("");

  const refetch = useCallback(async () => {
    const [contractRows, supplierRows] = await Promise.all([
      apiClient.listContracts(),
      apiClient.listSuppliers(),
    ]);
    setContracts(contractRows);
    setSuppliers(supplierRows);
    setSupplierId((prev) => prev || supplierRows[0]?.id || "");
  }, []);

  useEffect(() => {
    let active = true;
    Promise.all([apiClient.listContracts(), apiClient.listSuppliers()])
      .then(([contractRows, supplierRows]) => {
        if (!active) return;
        setContracts(contractRows);
        setSuppliers(supplierRows);
        setSupplierId((prev) => prev || supplierRows[0]?.id || "");
      })
      .catch((err: unknown) => {
        if (active) {
          toast.error(
            err instanceof ApiError ? err.message : "Failed to load contracts."
          );
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  async function handleCreate(event: FormEvent) {
    event.preventDefault();
    if (!supplierId) {
      toast.error("Select a supplier first.");
      return;
    }
    setSubmitting(true);
    try {
      await apiClient.createContract({
        supplier_id: supplierId,
        contract_number: contractNumber.trim(),
        total_value: totalValue,
        start_date: startDate,
        end_date: endDate,
      });
      toast.success("Contract created.");
      setContractNumber("");
      await refetch();
    } catch (err: unknown) {
      toast.error(err instanceof ApiError ? err.message : "Create failed.");
    } finally {
      setSubmitting(false);
    }
  }

  async function handleEditSubmit(event: FormEvent) {
    event.preventDefault();
    if (!editTarget) return;
    setSubmitting(true);
    try {
      await apiClient.updateContract(editTarget.id, {
        total_value: editValue,
        status: editStatus,
        start_date: editStart,
        end_date: editEnd,
      });
      toast.success("Contract updated.");
      setEditTarget(null);
      await refetch();
    } catch (err: unknown) {
      toast.error(err instanceof ApiError ? err.message : "Update failed.");
    } finally {
      setSubmitting(false);
    }
  }

  function openEdit(contract: Contract) {
    setEditTarget(contract);
    setEditValue(contract.total_value);
    setEditStatus(contract.status);
    setEditStart(contract.start_date);
    setEditEnd(contract.end_date);
  }

  const supplierNameMap = new Map(suppliers.map((s) => [s.id, s.legal_name]));

  return (
    <div className="grid gap-6 lg:grid-cols-[340px_1fr] lg:items-start">
      <Card>
        <CardHeader>
          <CardTitle>New Contract</CardTitle>
        </CardHeader>
        <CardContent>
          <form onSubmit={handleCreate} className="space-y-4">
            <div className="space-y-2">
              <Label htmlFor="contract-supplier">Supplier</Label>
              <Select
                value={supplierId}
                onValueChange={(value) => setSupplierId(value ?? "")}
              >
                <SelectTrigger id="contract-supplier" className="w-full">
                  <SelectValue placeholder="Select supplier" />
                </SelectTrigger>
                <SelectContent>
                  {suppliers.map((s) => (
                    <SelectItem key={s.id} value={s.id}>
                      {s.legal_name}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>

            <div className="space-y-2">
              <Label htmlFor="contract-number">Contract Number</Label>
              <Input
                id="contract-number"
                required
                placeholder="CT-2026-001"
                value={contractNumber}
                onChange={(e) => setContractNumber(e.target.value)}
              />
            </div>

            <div className="space-y-2">
              <Label htmlFor="contract-total-value">Total Value</Label>
              <Input
                id="contract-total-value"
                required
                value={totalValue}
                onChange={(e) => setTotalValue(e.target.value)}
              />
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div className="space-y-2">
                <Label htmlFor="contract-start">Start Date</Label>
                <Input
                  id="contract-start"
                  type="date"
                  required
                  value={startDate}
                  onChange={(e) => setStartDate(e.target.value)}
                />
              </div>
              <div className="space-y-2">
                <Label htmlFor="contract-end">End Date</Label>
                <Input
                  id="contract-end"
                  type="date"
                  required
                  value={endDate}
                  onChange={(e) => setEndDate(e.target.value)}
                />
              </div>
            </div>

            <Button type="submit" className="w-full" disabled={submitting}>
              <Plus className="mr-1.5 h-4 w-4" />
              Create Contract
            </Button>
          </form>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Registered Contracts</CardTitle>
        </CardHeader>
        <CardContent>
          {loading ? (
            <div className="space-y-2">
              <Skeleton className="h-10 w-full" />
              <Skeleton className="h-10 w-full" />
            </div>
          ) : contracts.length === 0 ? (
            <div className="rounded-lg border border-dashed py-8 text-center text-sm text-muted-foreground">
              No contracts registered.
            </div>
          ) : (
            <>
              <div className="hidden md:block">
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>Contract</TableHead>
                      <TableHead>Supplier</TableHead>
                      <TableHead>Term</TableHead>
                      <TableHead>Status</TableHead>
                      <TableHead className="text-right">Total Value</TableHead>
                      <TableHead className="text-right">Actions</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {contracts.map((c) => (
                      <TableRow key={c.id}>
                        <TableCell className="font-medium">
                          {c.contract_number}
                        </TableCell>
                        <TableCell className="text-muted-foreground">
                          {supplierNameMap.get(c.supplier_id) ?? c.supplier_id}
                        </TableCell>
                        <TableCell className="text-xs text-muted-foreground">
                          {formatDateBR(c.start_date)} –{" "}
                          {formatDateBR(c.end_date)}
                        </TableCell>
                        <TableCell>
                          <Badge
                            variant={getContractStatusBadgeVariant(c.status)}
                          >
                            {c.status}
                          </Badge>
                        </TableCell>
                        <TableCell className="text-right font-medium tabular-nums">
                          {formatCurrencyBRL(c.total_value)}
                        </TableCell>
                        <TableCell className="text-right">
                          <Button
                            type="button"
                            size="sm"
                            variant="outline"
                            onClick={() => openEdit(c)}
                          >
                            <Pencil className="mr-1.5 h-3.5 w-3.5" />
                            Edit
                          </Button>
                        </TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              </div>

              <div className="space-y-3 md:hidden">
                {contracts.map((c) => (
                  <Card key={c.id} className="py-3">
                    <CardContent className="space-y-2 px-4">
                      <div className="flex items-start justify-between gap-2">
                        <div className="min-w-0">
                          <p className="font-semibold">{c.contract_number}</p>
                          <p className="truncate text-xs text-muted-foreground">
                            {supplierNameMap.get(c.supplier_id) ??
                              c.supplier_id}
                          </p>
                          <p className="text-xs text-muted-foreground">
                            {formatDateBR(c.start_date)} –{" "}
                            {formatDateBR(c.end_date)}
                          </p>
                        </div>
                        <Badge
                          variant={getContractStatusBadgeVariant(c.status)}
                        >
                          {c.status}
                        </Badge>
                      </div>
                      <div className="flex items-center justify-between border-t pt-2">
                        <span className="font-semibold tabular-nums">
                          {formatCurrencyBRL(c.total_value)}
                        </span>
                        <Button
                          type="button"
                          size="sm"
                          variant="outline"
                          onClick={() => openEdit(c)}
                        >
                          Edit
                        </Button>
                      </div>
                    </CardContent>
                  </Card>
                ))}
              </div>
            </>
          )}
        </CardContent>
      </Card>

      <Dialog
        open={Boolean(editTarget)}
        onOpenChange={(open) => {
          if (!open) setEditTarget(null);
        }}
      >
        <DialogContent>
          <form onSubmit={handleEditSubmit}>
            <DialogHeader>
              <DialogTitle>
                Edit Contract {editTarget?.contract_number}
              </DialogTitle>
              <DialogDescription>
                Update contract value, status, or term dates.
              </DialogDescription>
            </DialogHeader>
            <div className="my-4 space-y-4">
              <div className="space-y-2">
                <Label htmlFor="edit-contract-value">Total Value</Label>
                <Input
                  id="edit-contract-value"
                  required
                  value={editValue}
                  onChange={(e) => setEditValue(e.target.value)}
                />
              </div>
              <div className="space-y-2">
                <Label htmlFor="edit-contract-status">Status</Label>
                <Select
                  value={editStatus}
                  onValueChange={(value) =>
                    setEditStatus((value as ContractStatus) ?? "ACTIVE")
                  }
                >
                  <SelectTrigger id="edit-contract-status" className="w-full">
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    {CONTRACT_STATUSES.map((status) => (
                      <SelectItem key={status} value={status}>
                        {status}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div className="space-y-2">
                  <Label htmlFor="edit-contract-start">Start Date</Label>
                  <Input
                    id="edit-contract-start"
                    type="date"
                    required
                    value={editStart}
                    onChange={(e) => setEditStart(e.target.value)}
                  />
                </div>
                <div className="space-y-2">
                  <Label htmlFor="edit-contract-end">End Date</Label>
                  <Input
                    id="edit-contract-end"
                    type="date"
                    required
                    value={editEnd}
                    onChange={(e) => setEditEnd(e.target.value)}
                  />
                </div>
              </div>
            </div>
            <DialogFooter>
              <Button
                type="button"
                variant="outline"
                onClick={() => setEditTarget(null)}
              >
                Cancel
              </Button>
              <Button type="submit" disabled={submitting}>
                Save Changes
              </Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>
    </div>
  );
}
