import { describe, expect, it } from "vitest";
import {
  computeContractBarSegments,
  formatCurrencyBRL,
  formatDateBR,
  getBulletinStatusBadgeVariant,
  getContractStatusBadgeVariant,
} from "@/lib/utils";

describe("utils", () => {
  it("formats BRL currency and handles null/invalid inputs", () => {
    expect(formatCurrencyBRL("1234.56")).toMatch(/R\$\s*1\.234,56/);
    expect(formatCurrencyBRL(null)).toMatch(/R\$\s*0,00/);
    expect(formatCurrencyBRL("invalid")).toMatch(/R\$\s*0,00/);
  });

  it("formats ISO dates to dd/MM/yyyy", () => {
    expect(formatDateBR("2026-01-31")).toBe("31/01/2026");
    expect(formatDateBR(null)).toBe("—");
  });

  it("computes contract bar segments safely when total_value is zero", () => {
    expect(
      computeContractBarSegments({
        total_value: "0.00",
        consumed_balance: "100.00",
        reserved_balance: "50.00",
      })
    ).toEqual({
      consumedPct: 0,
      reservedPct: 0,
      availablePct: 0,
      isOverAllocated: false,
    });
  });

  it("clamps stacked segments to 100% and flags over-allocation", () => {
    const result = computeContractBarSegments({
      total_value: "100.00",
      consumed_balance: "70.00",
      reserved_balance: "50.00",
    });
    expect(result.consumedPct).toBe(70);
    expect(result.reservedPct).toBe(30);
    expect(result.availablePct).toBe(0);
    expect(result.isOverAllocated).toBe(true);
  });

  it("maps bulletin and contract statuses to badge variants with fallback", () => {
    expect(getBulletinStatusBadgeVariant("REJECTED")).toBe("destructive");
    expect(getBulletinStatusBadgeVariant("UNKNOWN")).toBe("outline");
    expect(getContractStatusBadgeVariant("ACTIVE")).toBe("default");
    expect(getContractStatusBadgeVariant("OTHER")).toBe("outline");
  });
});
