import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { ApprovalQueue } from "@/components/approvals/ApprovalQueue";
import { apiClient } from "@/lib/api/client";
import { mockBulletins } from "@/test/fixtures/api-fixtures";

vi.mock("sonner", () => ({
  toast: {
    success: vi.fn(),
    error: vi.fn(),
  },
}));

describe("ApprovalQueue", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("approves a submitted bulletin and refreshes", async () => {
    const onChanged = vi.fn();
    const approveSpy = vi
      .spyOn(apiClient, "approveBulletin")
      .mockResolvedValue({ ...mockBulletins[0], status: "APPROVED" });

    render(<ApprovalQueue bulletins={mockBulletins} onChanged={onChanged} />);

    const approveButtons = screen.getAllByRole("button", { name: /Approve/i });
    fireEvent.click(approveButtons[0]);

    await waitFor(() => {
      expect(approveSpy).toHaveBeenCalledWith("bm-1");
      expect(onChanged).toHaveBeenCalled();
    });
  });

  it("opens reject dialog and submits rejection reason", async () => {
    const onChanged = vi.fn();
    const rejectSpy = vi
      .spyOn(apiClient, "rejectBulletin")
      .mockResolvedValue({ ...mockBulletins[0], status: "REJECTED" });

    render(<ApprovalQueue bulletins={mockBulletins} onChanged={onChanged} />);

    const rejectButtons = screen.getAllByRole("button", { name: /Reject/i });
    fireEvent.click(rejectButtons[0]);

    const input = await screen.findByLabelText("Rejection Reason");
    fireEvent.change(input, { target: { value: "Missing attachment" } });
    fireEvent.click(screen.getByRole("button", { name: /Confirm Reject/i }));

    await waitFor(() => {
      expect(rejectSpy).toHaveBeenCalledWith("bm-1", "Missing attachment");
      expect(onChanged).toHaveBeenCalled();
    });
  });

  it("opens complete dialog and submits fiscal invoice number", async () => {
    const onChanged = vi.fn();
    const completeSpy = vi
      .spyOn(apiClient, "completeBulletin")
      .mockResolvedValue({ ...mockBulletins[1], status: "COMPLETED" });

    render(<ApprovalQueue bulletins={mockBulletins} onChanged={onChanged} />);

    const completeButtons = screen.getAllByRole("button", {
      name: /Complete/i,
    });
    fireEvent.click(completeButtons[0]);

    const input = await screen.findByLabelText("Fiscal Invoice Number");
    fireEvent.change(input, { target: { value: "NF-98765" } });
    fireEvent.click(screen.getByRole("button", { name: /Confirm Complete/i }));

    await waitFor(() => {
      expect(completeSpy).toHaveBeenCalledWith("bm-2", "NF-98765");
      expect(onChanged).toHaveBeenCalled();
    });
  });
});
