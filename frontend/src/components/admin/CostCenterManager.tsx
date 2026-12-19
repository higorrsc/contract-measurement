"use client";

import { FormEvent, useCallback, useEffect, useMemo, useState } from "react";
import { GitFork, Pencil, Plus } from "lucide-react";
import { toast } from "sonner";
import { CostCenterTree } from "@/components/contracts/CostCenterTree";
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
import { ApiError, CostCenter, apiClient } from "@/lib/api/client";
import {
  CostCenterTreeNode,
  buildCostCenterTree,
  collectDescendantIds,
  fromCostCenters,
} from "@/lib/domain/cost-center-tree";

const ROOT_SENTINEL = "__root__";

export function CostCenterManager() {
  const [costCenters, setCostCenters] = useState<CostCenter[]>([]);
  const [loading, setLoading] = useState(true);
  const [code, setCode] = useState("");
  const [name, setName] = useState("");
  const [parentId, setParentId] = useState<string>(ROOT_SENTINEL);
  const [submitting, setSubmitting] = useState(false);

  const [editTarget, setEditTarget] = useState<CostCenterTreeNode | null>(null);
  const [editCode, setEditCode] = useState("");
  const [editName, setEditName] = useState("");
  const [editActive, setEditActive] = useState(true);

  const [reparentTarget, setReparentTarget] =
    useState<CostCenterTreeNode | null>(null);
  const [newParentId, setNewParentId] = useState<string>(ROOT_SENTINEL);

  const refetch = useCallback(async () => {
    const rows = await apiClient.listCostCenters();
    setCostCenters(rows);
  }, []);

  useEffect(() => {
    let active = true;
    apiClient
      .listCostCenters()
      .then((rows) => {
        if (active) setCostCenters(rows);
      })
      .catch((err: unknown) => {
        if (active) {
          toast.error(
            err instanceof ApiError
              ? err.message
              : "Failed to load cost centers."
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

  const treeNodes = useMemo(
    () => buildCostCenterTree(fromCostCenters(costCenters)),
    [costCenters]
  );

  const reparentExcludedIds = useMemo(() => {
    if (!reparentTarget) return new Set<string>();
    return collectDescendantIds(treeNodes, reparentTarget.id);
  }, [treeNodes, reparentTarget]);

  const validReparentOptions = useMemo(
    () => costCenters.filter((cc) => !reparentExcludedIds.has(cc.id)),
    [costCenters, reparentExcludedIds]
  );

  async function handleCreate(event: FormEvent) {
    event.preventDefault();
    setSubmitting(true);
    try {
      await apiClient.createCostCenter(
        code.trim(),
        name.trim(),
        parentId === ROOT_SENTINEL ? null : parentId
      );
      toast.success("Cost center created.");
      setCode("");
      setName("");
      setParentId(ROOT_SENTINEL);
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
      await apiClient.updateCostCenter(editTarget.id, {
        code: editCode.trim(),
        name: editName.trim(),
        is_active: editActive,
      });
      toast.success("Cost center updated.");
      setEditTarget(null);
      await refetch();
    } catch (err: unknown) {
      toast.error(err instanceof ApiError ? err.message : "Update failed.");
    } finally {
      setSubmitting(false);
    }
  }

  async function handleReparentSubmit(event: FormEvent) {
    event.preventDefault();
    if (!reparentTarget) return;
    setSubmitting(true);
    try {
      await apiClient.reparentCostCenter(reparentTarget.id, {
        new_parent_id: newParentId === ROOT_SENTINEL ? null : newParentId,
      });
      toast.success("Cost center moved.");
      setReparentTarget(null);
      await refetch();
    } catch (err: unknown) {
      toast.error(err instanceof ApiError ? err.message : "Reparent failed.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="grid gap-6 lg:grid-cols-[340px_1fr] lg:items-start">
      <Card>
        <CardHeader>
          <CardTitle>New Cost Center</CardTitle>
        </CardHeader>
        <CardContent>
          <form onSubmit={handleCreate} className="space-y-4">
            <div className="space-y-2">
              <Label htmlFor="cc-code">Code</Label>
              <Input
                id="cc-code"
                required
                placeholder="CC-OPS-01"
                value={code}
                onChange={(e) => setCode(e.target.value)}
              />
            </div>
            <div className="space-y-2">
              <Label htmlFor="cc-name">Name</Label>
              <Input
                id="cc-name"
                required
                placeholder="Field Operations"
                value={name}
                onChange={(e) => setName(e.target.value)}
              />
            </div>
            <div className="space-y-2">
              <Label htmlFor="cc-parent">Parent Cost Center</Label>
              <Select
                value={parentId}
                onValueChange={(value) => setParentId(value ?? ROOT_SENTINEL)}
              >
                <SelectTrigger id="cc-parent" className="w-full">
                  <SelectValue placeholder="(Root)" />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value={ROOT_SENTINEL}>(Root)</SelectItem>
                  {costCenters.map((cc) => (
                    <SelectItem key={cc.id} value={cc.id}>
                      {cc.code} - {cc.name}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>
            <Button type="submit" className="w-full" disabled={submitting}>
              <Plus className="mr-1.5 h-4 w-4" />
              Create Cost Center
            </Button>
          </form>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Cost Center Hierarchy</CardTitle>
        </CardHeader>
        <CardContent>
          {loading ? (
            <div className="space-y-2">
              <Skeleton className="h-10 w-full" />
              <Skeleton className="h-10 w-full" />
              <Skeleton className="h-10 w-full" />
            </div>
          ) : (
            <CostCenterTree
              nodes={treeNodes}
              renderActions={(node) => (
                <div className="flex justify-end gap-2">
                  <Button
                    type="button"
                    size="sm"
                    variant="outline"
                    onClick={() => {
                      setEditTarget(node);
                      setEditCode(node.code);
                      setEditName(node.name);
                      setEditActive(node.isActive);
                    }}
                  >
                    <Pencil className="mr-1.5 h-3.5 w-3.5" />
                    Edit
                  </Button>
                  <Button
                    type="button"
                    size="sm"
                    variant="outline"
                    onClick={() => {
                      setReparentTarget(node);
                      setNewParentId(node.parentId ?? ROOT_SENTINEL);
                    }}
                  >
                    <GitFork className="mr-1.5 h-3.5 w-3.5" />
                    Move
                  </Button>
                </div>
              )}
            />
          )}
        </CardContent>
      </Card>

      {/* Single shared Edit Dialog */}
      <Dialog
        open={Boolean(editTarget)}
        onOpenChange={(open) => {
          if (!open) setEditTarget(null);
        }}
      >
        <DialogContent>
          <form onSubmit={handleEditSubmit}>
            <DialogHeader>
              <DialogTitle>Edit Cost Center</DialogTitle>
              <DialogDescription>
                Update code, name, or active status.
              </DialogDescription>
            </DialogHeader>
            <div className="my-4 space-y-4">
              <div className="space-y-2">
                <Label htmlFor="edit-cc-code">Code</Label>
                <Input
                  id="edit-cc-code"
                  required
                  value={editCode}
                  onChange={(e) => setEditCode(e.target.value)}
                />
              </div>
              <div className="space-y-2">
                <Label htmlFor="edit-cc-name">Name</Label>
                <Input
                  id="edit-cc-name"
                  required
                  value={editName}
                  onChange={(e) => setEditName(e.target.value)}
                />
              </div>
              <div className="flex items-center gap-2">
                <input
                  id="edit-cc-active"
                  type="checkbox"
                  checked={editActive}
                  onChange={(e) => setEditActive(e.target.checked)}
                  className="h-4 w-4 rounded border-input"
                />
                <Label htmlFor="edit-cc-active">Active</Label>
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

      {/* Single shared Reparent Dialog */}
      <Dialog
        open={Boolean(reparentTarget)}
        onOpenChange={(open) => {
          if (!open) setReparentTarget(null);
        }}
      >
        <DialogContent>
          <form onSubmit={handleReparentSubmit}>
            <DialogHeader>
              <DialogTitle>
                Move Cost Center {reparentTarget?.code}
              </DialogTitle>
              <DialogDescription>
                Select a new parent cost center. Self and descendant nodes are
                excluded to prevent cycles.
              </DialogDescription>
            </DialogHeader>
            <div className="my-4 space-y-2">
              <Label htmlFor="reparent-select">New Parent</Label>
              <Select
                value={newParentId}
                onValueChange={(value) =>
                  setNewParentId(value ?? ROOT_SENTINEL)
                }
              >
                <SelectTrigger id="reparent-select" className="w-full">
                  <SelectValue placeholder="(Root)" />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value={ROOT_SENTINEL}>(Root)</SelectItem>
                  {validReparentOptions.map((cc) => (
                    <SelectItem key={cc.id} value={cc.id}>
                      {cc.code} - {cc.name}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>
            <DialogFooter>
              <Button
                type="button"
                variant="outline"
                onClick={() => setReparentTarget(null)}
              >
                Cancel
              </Button>
              <Button type="submit" disabled={submitting}>
                Confirm Move
              </Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>
    </div>
  );
}
