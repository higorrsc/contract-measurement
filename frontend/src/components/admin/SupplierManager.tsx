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
import { Skeleton } from "@/components/ui/skeleton";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { ApiError, Supplier, apiClient } from "@/lib/api/client";

export function SupplierManager() {
  const [suppliers, setSuppliers] = useState<Supplier[]>([]);
  const [loading, setLoading] = useState(true);
  const [taxId, setTaxId] = useState("");
  const [legalName, setLegalName] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const [editTarget, setEditTarget] = useState<Supplier | null>(null);
  const [editName, setEditName] = useState("");
  const [editActive, setEditActive] = useState(true);

  const refetch = useCallback(async () => {
    const rows = await apiClient.listSuppliers();
    setSuppliers(rows);
  }, []);

  useEffect(() => {
    let active = true;
    apiClient
      .listSuppliers()
      .then((rows) => {
        if (active) setSuppliers(rows);
      })
      .catch((err: unknown) => {
        if (active) {
          toast.error(
            err instanceof ApiError ? err.message : "Failed to load suppliers."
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
    setSubmitting(true);
    try {
      await apiClient.createSupplier(taxId.trim(), legalName.trim());
      toast.success("Supplier created.");
      setTaxId("");
      setLegalName("");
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
      await apiClient.updateSupplier(editTarget.id, {
        legal_name: editName.trim(),
        is_active: editActive,
      });
      toast.success("Supplier updated.");
      setEditTarget(null);
      await refetch();
    } catch (err: unknown) {
      toast.error(err instanceof ApiError ? err.message : "Update failed.");
    } finally {
      setSubmitting(false);
    }
  }

  function openEdit(supplier: Supplier) {
    setEditTarget(supplier);
    setEditName(supplier.legal_name);
    setEditActive(supplier.is_active);
  }

  return (
    <div className="grid gap-6 lg:grid-cols-[340px_1fr] lg:items-start">
      <Card>
        <CardHeader>
          <CardTitle>New Supplier</CardTitle>
        </CardHeader>
        <CardContent>
          <form onSubmit={handleCreate} className="space-y-4">
            <div className="space-y-2">
              <Label htmlFor="supplier-tax-id">Tax ID (CNPJ/CPF)</Label>
              <Input
                id="supplier-tax-id"
                required
                placeholder="12345678000199"
                value={taxId}
                onChange={(e) => setTaxId(e.target.value)}
              />
            </div>
            <div className="space-y-2">
              <Label htmlFor="supplier-legal-name">Legal Name</Label>
              <Input
                id="supplier-legal-name"
                required
                placeholder="Acme Engineering Ltd"
                value={legalName}
                onChange={(e) => setLegalName(e.target.value)}
              />
            </div>
            <Button type="submit" className="w-full" disabled={submitting}>
              <Plus className="mr-1.5 h-4 w-4" />
              Create Supplier
            </Button>
          </form>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Registered Suppliers</CardTitle>
        </CardHeader>
        <CardContent>
          {loading ? (
            <div className="space-y-2">
              <Skeleton className="h-10 w-full" />
              <Skeleton className="h-10 w-full" />
            </div>
          ) : suppliers.length === 0 ? (
            <div className="rounded-lg border border-dashed py-8 text-center text-sm text-muted-foreground">
              No suppliers registered.
            </div>
          ) : (
            <>
              <div className="hidden md:block">
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>Tax ID</TableHead>
                      <TableHead>Legal Name</TableHead>
                      <TableHead>Status</TableHead>
                      <TableHead className="text-right">Actions</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {suppliers.map((s) => (
                      <TableRow key={s.id}>
                        <TableCell className="font-mono text-xs">
                          {s.tax_id}
                        </TableCell>
                        <TableCell className="font-medium">
                          {s.legal_name}
                        </TableCell>
                        <TableCell>
                          <Badge variant={s.is_active ? "default" : "secondary"}>
                            {s.is_active ? "Active" : "Inactive"}
                          </Badge>
                        </TableCell>
                        <TableCell className="text-right">
                          <Button
                            type="button"
                            size="sm"
                            variant="outline"
                            onClick={() => openEdit(s)}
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
                {suppliers.map((s) => (
                  <Card key={s.id} className="py-3">
                    <CardContent className="space-y-2 px-4">
                      <div className="flex items-start justify-between gap-2">
                        <div className="min-w-0">
                          <p className="truncate font-medium">{s.legal_name}</p>
                          <p className="font-mono text-xs text-muted-foreground">
                            {s.tax_id}
                          </p>
                        </div>
                        <Badge variant={s.is_active ? "default" : "secondary"}>
                          {s.is_active ? "Active" : "Inactive"}
                        </Badge>
                      </div>
                      <div className="flex justify-end border-t pt-2">
                        <Button
                          type="button"
                          size="sm"
                          variant="outline"
                          onClick={() => openEdit(s)}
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
              <DialogTitle>Edit Supplier</DialogTitle>
              <DialogDescription>
                Update legal name or active status for {editTarget?.tax_id}.
              </DialogDescription>
            </DialogHeader>
            <div className="my-4 space-y-4">
              <div className="space-y-2">
                <Label htmlFor="edit-supplier-name">Legal Name</Label>
                <Input
                  id="edit-supplier-name"
                  required
                  value={editName}
                  onChange={(e) => setEditName(e.target.value)}
                />
              </div>
              <div className="flex items-center gap-2">
                <input
                  id="edit-supplier-active"
                  type="checkbox"
                  checked={editActive}
                  onChange={(e) => setEditActive(e.target.checked)}
                  className="h-4 w-4 rounded border-input"
                />
                <Label htmlFor="edit-supplier-active">Active</Label>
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
