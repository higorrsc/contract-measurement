import type { CostCenter, CostCenterRollup } from "@/lib/api/client";

export interface CostCenterNodeInput {
  id: string;
  code: string;
  name: string;
  path: string;
  parentId: string | null;
  isActive: boolean;
  directAllocatedAmount?: string;
  subtreeAllocatedAmount?: string;
}

export interface CostCenterTreeNode extends CostCenterNodeInput {
  depth: number;
  isOrphan: boolean;
  children: CostCenterTreeNode[];
}

export function fromCostCenters(items: CostCenter[]): CostCenterNodeInput[] {
  return items.map((item) => ({
    id: item.id,
    code: item.code,
    name: item.name,
    path: item.path,
    parentId: item.parent_id ?? null,
    isActive: item.is_active,
  }));
}

export function fromCostCenterRollups(
  rollups: CostCenterRollup[]
): CostCenterNodeInput[] {
  return rollups.map((item) => ({
    id: item.cost_center_id,
    code: item.code,
    name: item.name,
    path: item.path,
    parentId: item.parent_id ?? null,
    isActive: item.is_active,
    directAllocatedAmount: item.direct_allocated_amount,
    subtreeAllocatedAmount: item.subtree_allocated_amount,
  }));
}

function compareNodes(a: CostCenterNodeInput, b: CostCenterNodeInput): number {
  const pathCmp = a.path.localeCompare(b.path);
  if (pathCmp !== 0) {
    return pathCmp;
  }
  return a.code.localeCompare(b.code);
}

/**
 * Reconstructs a hierarchical cost-center tree from flat API items.
 * Protects against cycles (visited-set) and promotes orphan nodes (missing parent) to root.
 */
export function buildCostCenterTree(
  items: CostCenterNodeInput[]
): CostCenterTreeNode[] {
  const byId = new Map<string, CostCenterNodeInput>();
  for (const item of items) {
    byId.set(item.id, item);
  }

  const childrenMap = new Map<string, CostCenterNodeInput[]>();
  const roots: Array<{ item: CostCenterNodeInput; isOrphan: boolean }> = [];

  for (const item of items) {
    if (!item.parentId) {
      roots.push({ item, isOrphan: false });
      continue;
    }
    if (!byId.has(item.parentId) || item.parentId === item.id) {
      roots.push({ item, isOrphan: true });
      continue;
    }
    const siblings = childrenMap.get(item.parentId) ?? [];
    siblings.push(item);
    childrenMap.set(item.parentId, siblings);
  }

  const visited = new Set<string>();

  function buildNode(
    item: CostCenterNodeInput,
    depth: number,
    isOrphan: boolean
  ): CostCenterTreeNode | null {
    if (visited.has(item.id)) {
      return null;
    }
    visited.add(item.id);

    const rawChildren = [...(childrenMap.get(item.id) ?? [])].sort(compareNodes);
    const children: CostCenterTreeNode[] = [];
    for (const child of rawChildren) {
      const built = buildNode(child, depth + 1, false);
      if (built) {
        children.push(built);
      }
    }

    return {
      ...item,
      depth,
      isOrphan,
      children,
    };
  }

  const sortedRoots = [...roots].sort((a, b) => compareNodes(a.item, b.item));
  const result: CostCenterTreeNode[] = [];
  for (const entry of sortedRoots) {
    const built = buildNode(entry.item, 0, entry.isOrphan);
    if (built) {
      result.push(built);
    }
  }

  // Fallback for disconnected pure cycles (all nodes in a cycle without any root)
  const remaining = items
    .filter((item) => !visited.has(item.id))
    .sort(compareNodes);
  for (const item of remaining) {
    const built = buildNode(item, 0, true);
    if (built) {
      result.push(built);
    }
  }

  return result;
}

/**
 * Collects the target node ID and all its descendant IDs so reparenting cannot create cycles.
 */
export function collectDescendantIds(
  nodes: CostCenterTreeNode[],
  targetId: string
): Set<string> {
  const excluded = new Set<string>();

  function collectSubtree(node: CostCenterTreeNode) {
    excluded.add(node.id);
    for (const child of node.children) {
      collectSubtree(child);
    }
  }

  function findAndCollect(list: CostCenterTreeNode[]): boolean {
    for (const node of list) {
      if (node.id === targetId) {
        collectSubtree(node);
        return true;
      }
      if (findAndCollect(node.children)) {
        return true;
      }
    }
    return false;
  }

  findAndCollect(nodes);
  return excluded;
}
