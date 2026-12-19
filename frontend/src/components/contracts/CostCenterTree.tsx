"use client";

import { useMemo, useState } from "react";
import { ChevronDown, ChevronRight, FolderTree } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import type { CostCenterTreeNode } from "@/lib/domain/cost-center-tree";
import { formatCurrencyBRL } from "@/lib/utils";

interface CostCenterTreeProps {
  nodes: CostCenterTreeNode[];
  showAmounts?: boolean;
  renderActions?: (node: CostCenterTreeNode) => React.ReactNode;
  emptyMessage?: string;
}

function flattenVisible(
  nodes: CostCenterTreeNode[],
  expandedIds: Set<string>
): CostCenterTreeNode[] {
  const result: CostCenterTreeNode[] = [];

  function walk(list: CostCenterTreeNode[]) {
    for (const node of list) {
      result.push(node);
      if (node.children.length > 0 && expandedIds.has(node.id)) {
        walk(node.children);
      }
    }
  }

  walk(nodes);
  return result;
}

export function CostCenterTree({
  nodes,
  showAmounts = false,
  renderActions,
  emptyMessage = "No cost centers found.",
}: CostCenterTreeProps) {
  const [toggledIds, setToggledIds] = useState<Set<string>>(() => new Set());

  const expandedIds = useMemo(() => {
    const next = new Set<string>();
    for (const root of nodes) {
      if (!toggledIds.has(root.id)) {
        next.add(root.id);
      }
    }
    for (const id of toggledIds) {
      const isRoot = nodes.some((n) => n.id === id);
      if (!isRoot) {
        next.add(id);
      }
    }
    return next;
  }, [nodes, toggledIds]);

  function toggleNode(id: string) {
    setToggledIds((prev) => {
      const next = new Set(prev);
      if (next.has(id)) {
        next.delete(id);
      } else {
        next.add(id);
      }
      return next;
    });
  }

  if (nodes.length === 0) {
    return (
      <div className="flex flex-col items-center justify-center rounded-lg border border-dashed py-8 text-center text-sm text-muted-foreground">
        <FolderTree className="mb-2 h-6 w-6 opacity-60" />
        <p>{emptyMessage}</p>
      </div>
    );
  }

  const visibleNodes = flattenVisible(nodes, expandedIds);

  return (
    <div>
      {/* Desktop Tree-Table (lg+) */}
      <div className="hidden lg:block">
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead>Code &amp; Hierarchy</TableHead>
              <TableHead>Name</TableHead>
              <TableHead>Status</TableHead>
              {showAmounts && (
                <>
                  <TableHead className="text-right">Direct Allocated</TableHead>
                  <TableHead className="text-right">Subtree Allocated</TableHead>
                </>
              )}
              {renderActions && (
                <TableHead className="text-right">Actions</TableHead>
              )}
            </TableRow>
          </TableHeader>
          <TableBody>
            {visibleNodes.map((node) => {
              const hasChildren = node.children.length > 0;
              const isExpanded = expandedIds.has(node.id);
              return (
                <TableRow key={node.id}>
                  <TableCell>
                    <div
                      className="flex items-center gap-1.5"
                      style={{ paddingLeft: `${node.depth * 20}px` }}
                    >
                      {hasChildren ? (
                        <Button
                          type="button"
                          variant="ghost"
                          size="icon-xs"
                          aria-label={
                            isExpanded
                              ? `Collapse ${node.code}`
                              : `Expand ${node.code}`
                          }
                          onClick={() => toggleNode(node.id)}
                        >
                          {isExpanded ? (
                            <ChevronDown className="h-4 w-4" />
                          ) : (
                            <ChevronRight className="h-4 w-4" />
                          )}
                        </Button>
                      ) : (
                        <span className="inline-block w-6" />
                      )}
                      <span className="font-mono text-xs font-medium">
                        {node.code}
                      </span>
                      {node.isOrphan && (
                        <Badge variant="outline" className="text-[10px]">
                          Root-fallback
                        </Badge>
                      )}
                    </div>
                  </TableCell>
                  <TableCell className="font-medium">{node.name}</TableCell>
                  <TableCell>
                    <Badge variant={node.isActive ? "default" : "secondary"}>
                      {node.isActive ? "Active" : "Inactive"}
                    </Badge>
                  </TableCell>
                  {showAmounts && (
                    <>
                      <TableCell className="text-right tabular-nums">
                        {formatCurrencyBRL(node.directAllocatedAmount)}
                      </TableCell>
                      <TableCell className="text-right font-medium tabular-nums">
                        {formatCurrencyBRL(node.subtreeAllocatedAmount)}
                      </TableCell>
                    </>
                  )}
                  {renderActions && (
                    <TableCell className="text-right">
                      {renderActions(node)}
                    </TableCell>
                  )}
                </TableRow>
              );
            })}
          </TableBody>
        </Table>
      </div>

      {/* Mobile & Tablet Capped-Indent Card List (<1024px) */}
      <div className="space-y-2 lg:hidden">
        {visibleNodes.map((node) => {
          const hasChildren = node.children.length > 0;
          const isExpanded = expandedIds.has(node.id);
          const cappedDepth = Math.min(node.depth, 2);

          return (
            <div
              key={node.id}
              style={{ marginLeft: `${cappedDepth * 12}px` }}
            >
              <Card className="py-3">
                <CardContent className="space-y-2 px-3">
                  <div className="flex items-start justify-between gap-2">
                    <div className="flex min-w-0 items-center gap-1.5">
                      {hasChildren && (
                        <Button
                          type="button"
                          variant="ghost"
                          size="icon-xs"
                          aria-label={
                            isExpanded
                              ? `Collapse ${node.code}`
                              : `Expand ${node.code}`
                          }
                          onClick={() => toggleNode(node.id)}
                        >
                          {isExpanded ? (
                            <ChevronDown className="h-4 w-4" />
                          ) : (
                            <ChevronRight className="h-4 w-4" />
                          )}
                        </Button>
                      )}
                      <div className="min-w-0">
                        <div className="flex items-center gap-1.5">
                          <span className="font-mono text-xs font-semibold">
                            {node.code}
                          </span>
                          <span className="truncate text-sm font-medium">
                            {node.name}
                          </span>
                        </div>
                        <p
                          className="mt-0.5 max-w-[220px] truncate font-mono text-[11px] text-muted-foreground"
                          title={node.path}
                        >
                          {node.path}
                        </p>
                      </div>
                    </div>
                    <Badge
                      variant={node.isActive ? "default" : "secondary"}
                      className="shrink-0"
                    >
                      {node.isActive ? "Active" : "Inactive"}
                    </Badge>
                  </div>

                  {showAmounts && (
                    <div className="grid grid-cols-2 gap-2 border-t pt-2 text-xs">
                      <div>
                        <span className="text-muted-foreground">Direct: </span>
                        <span className="font-medium tabular-nums">
                          {formatCurrencyBRL(node.directAllocatedAmount)}
                        </span>
                      </div>
                      <div className="text-right">
                        <span className="text-muted-foreground">Subtree: </span>
                        <span className="font-semibold tabular-nums">
                          {formatCurrencyBRL(node.subtreeAllocatedAmount)}
                        </span>
                      </div>
                    </div>
                  )}

                  {renderActions && (
                    <div className="flex justify-end border-t pt-2">
                      {renderActions(node)}
                    </div>
                  )}
                </CardContent>
              </Card>
            </div>
          );
        })}
      </div>
    </div>
  );
}
