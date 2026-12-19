import { fireEvent, render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { BulletinForm } from "@/components/bulletins/BulletinForm";
import { apiClient } from "@/lib/api/client";
import {
  mockContracts,
  mockCostCenters,
  mockPreviewResponse,
} from "@/test/fixtures/api-fixtures";

vi.mock("sonner", () => ({
  toast: {
    success: vi.fn(),
    error: vi.fn(),
  },
}));

describe("BulletinForm", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("shows validation error when allocation percentages do not sum to 100%", async () => {
    render(
      <BulletinForm
        contracts={mockContracts}
        costCenters={mockCostCenters}
        onCreated={vi.fn()}
      />
    );

    const previewSpy = vi
      .spyOn(apiClient, "previewAllocations")
      .mockResolvedValue(mockPreviewResponse);

    fireEvent.change(screen.getByLabelText("Bulletin Number"), {
      target: { value: "BM-2026-099" },
    });

    // Change percentage from 100.00 to 50.00 without selecting cost center
    fireEvent.change(screen.getByLabelText("Percentage row 1"), {
      target: { value: "50.00" },
    });

    fireEvent.click(screen.getByRole("button", { name: /Create Draft/i }));

    expect(
      await screen.findByText(/Select a cost center for every allocation row/i)
    ).toBeInTheDocument();
    expect(previewSpy).not.toHaveBeenCalled();
  });

  it("adds and removes allocation rows dynamically", () => {
    render(
      <BulletinForm
        contracts={mockContracts}
        costCenters={mockCostCenters}
        onCreated={vi.fn()}
      />
    );

    expect(screen.getByLabelText("Percentage row 1")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /Add Allocation/i }));
    expect(screen.getByLabelText("Percentage row 2")).toBeInTheDocument();

    fireEvent.click(
      screen.getByRole("button", { name: /Remove allocation row 2/i })
    );
    expect(screen.queryByLabelText("Percentage row 2")).not.toBeInTheDocument();
  });
});
