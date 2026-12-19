import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { ContractHealthCard } from "@/components/contracts/ContractHealthCard";
import { mockContractHealth } from "@/test/fixtures/api-fixtures";

describe("ContractHealthCard", () => {
  it("renders contract summary, BRL values, and progressbar", () => {
    render(<ContractHealthCard health={mockContractHealth} />);

    expect(screen.getByText("CT-2026-001")).toBeInTheDocument();
    expect(screen.getByText("Acme Engineering Ltd")).toBeInTheDocument();
    expect(screen.getByText("25.00% consumed")).toBeInTheDocument();
    expect(screen.getByRole("progressbar")).toHaveAttribute(
      "aria-valuenow",
      "25"
    );
    expect(screen.queryByText("Over-allocated")).not.toBeInTheDocument();
  });

  it("renders over-allocated badge when consumed + reserved exceeds total", () => {
    render(
      <ContractHealthCard
        health={{
          ...mockContractHealth,
          total_value: "100.00",
          consumed_balance: "70.00",
          reserved_balance: "50.00",
          available_balance: "-20.00",
        }}
      />
    );

    expect(screen.getByText("Over-allocated")).toBeInTheDocument();
  });
});
