import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { CostCenterTree } from "@/components/contracts/CostCenterTree";
import {
  buildCostCenterTree,
  fromCostCenterRollups,
} from "@/lib/domain/cost-center-tree";
import { mockRollups } from "@/test/fixtures/api-fixtures";

describe("CostCenterTree", () => {
  it("renders empty state when there are no nodes", () => {
    render(<CostCenterTree nodes={[]} />);
    expect(screen.getByText("No cost centers found.")).toBeInTheDocument();
  });

  it("renders root and allows expanding/collapsing child nodes", () => {
    const nodes = buildCostCenterTree(fromCostCenterRollups(mockRollups));
    render(<CostCenterTree nodes={nodes} showAmounts />);

    expect(screen.getAllByText("CC-100").length).toBeGreaterThan(0);
    expect(screen.getAllByText("CC-110").length).toBeGreaterThan(0);

    const collapseButtons = screen.getAllByRole("button", {
      name: /Collapse CC-100/i,
    });
    fireEvent.click(collapseButtons[0]);

    expect(screen.queryByText("CC-110")).not.toBeInTheDocument();

    const expandButtons = screen.getAllByRole("button", {
      name: /Expand CC-100/i,
    });
    fireEvent.click(expandButtons[0]);
    expect(screen.getAllByText("CC-110").length).toBeGreaterThan(0);
  });
});
