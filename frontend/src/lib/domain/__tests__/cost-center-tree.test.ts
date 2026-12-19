import { describe, expect, it } from "vitest";
import {
  buildCostCenterTree,
  collectDescendantIds,
  fromCostCenterRollups,
  fromCostCenters,
} from "@/lib/domain/cost-center-tree";
import { mockCostCenters, mockRollups } from "@/test/fixtures/api-fixtures";

describe("cost-center-tree", () => {
  it("builds a sorted 3-level hierarchy from CostCenter list", () => {
    const tree = buildCostCenterTree(fromCostCenters(mockCostCenters));
    expect(tree).toHaveLength(1);
    expect(tree[0].code).toBe("CC-100");
    expect(tree[0].depth).toBe(0);
    expect(tree[0].isOrphan).toBe(false);
    expect(tree[0].children[0].code).toBe("CC-110");
    expect(tree[0].children[0].depth).toBe(1);
    expect(tree[0].children[0].children[0].code).toBe("CC-111");
    expect(tree[0].children[0].children[0].depth).toBe(2);
  });

  it("attaches rollup amounts from CostCenterRollup list", () => {
    const tree = buildCostCenterTree(fromCostCenterRollups(mockRollups));
    expect(tree[0].subtreeAllocatedAmount).toBe("25000.00");
    expect(tree[0].children[0].directAllocatedAmount).toBe("10000.00");
  });

  it("promotes orphan nodes to root with isOrphan=true", () => {
    const tree = buildCostCenterTree([
      {
        id: "orphan-1",
        code: "CC-999",
        name: "Orphan Node",
        path: "/MISSING/CC-999",
        parentId: "non-existent",
        isActive: true,
      },
    ]);
    expect(tree).toHaveLength(1);
    expect(tree[0].depth).toBe(0);
    expect(tree[0].isOrphan).toBe(true);
  });

  it("guards against circular parent references without infinite recursion", () => {
    const tree = buildCostCenterTree([
      {
        id: "a",
        code: "CC-A",
        name: "Node A",
        path: "/CC-A",
        parentId: "b",
        isActive: true,
      },
      {
        id: "b",
        code: "CC-B",
        name: "Node B",
        path: "/CC-B",
        parentId: "a",
        isActive: true,
      },
    ]);
    expect(tree.length).toBeGreaterThanOrEqual(1);
    const ids = new Set<string>();
    const collect = (nodes: typeof tree) => {
      for (const n of nodes) {
        ids.add(n.id);
        collect(n.children);
      }
    };
    collect(tree);
    expect(ids).toEqual(new Set(["a", "b"]));
  });

  it("collects target and all descendant IDs for reparent exclusion", () => {
    const tree = buildCostCenterTree(fromCostCenters(mockCostCenters));
    const excluded = collectDescendantIds(tree, "cc-child-a");
    expect(excluded).toEqual(new Set(["cc-child-a", "cc-leaf-a1"]));
  });
});
