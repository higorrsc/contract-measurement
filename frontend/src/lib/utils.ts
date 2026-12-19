import type { BulletinStatus, ContractHealth, ContractStatus } from "@/lib/api/client";

export { cn } from "cn";

export type BadgeVariant = "default" | "secondary" | "destructive" | "outline";

const brlFormatter = new Intl.NumberFormat("pt-BR", {
  style: "currency",
  currency: "BRL",
});

export function formatCurrencyBRL(
  value: string | number | null | undefined
): string {
  if (value === null || value === undefined || value === "") {
    return brlFormatter.format(0);
  }
  const numeric = typeof value === "number" ? value : Number(value);
  if (!Number.isFinite(numeric)) {
    return brlFormatter.format(0);
  }
  return brlFormatter.format(numeric);
}

export function formatDateBR(isoDate: string | null | undefined): string {
  if (!isoDate) {
    return "—";
  }
  const dateOnlyMatch = /^(\d{4})-(\d{2})-(\d{2})/.exec(isoDate);
  if (!dateOnlyMatch) {
    return isoDate;
  }
  const [, year, month, day] = dateOnlyMatch;
  return `${day}/${month}/${year}`;
}

export interface ContractBarSegments {
  consumedPct: number;
  reservedPct: number;
  availablePct: number;
  isOverAllocated: boolean;
}

export function computeContractBarSegments(
  health: Pick<
    ContractHealth,
    "total_value" | "consumed_balance" | "reserved_balance"
  >
): ContractBarSegments {
  const total = Number(health.total_value);
  if (!Number.isFinite(total) || total <= 0) {
    return {
      consumedPct: 0,
      reservedPct: 0,
      availablePct: 0,
      isOverAllocated: false,
    };
  }

  const consumed = Math.max(0, Number(health.consumed_balance) || 0);
  const reserved = Math.max(0, Number(health.reserved_balance) || 0);

  const rawConsumedPct = (consumed / total) * 100;
  const rawReservedPct = (reserved / total) * 100;

  const consumedPct = Math.min(100, Math.max(0, rawConsumedPct));
  const reservedPct = Math.min(
    Math.max(0, 100 - consumedPct),
    Math.max(0, rawReservedPct)
  );
  const availablePct = Math.max(0, 100 - consumedPct - reservedPct);

  return {
    consumedPct: Number(consumedPct.toFixed(2)),
    reservedPct: Number(reservedPct.toFixed(2)),
    availablePct: Number(availablePct.toFixed(2)),
    isOverAllocated: rawConsumedPct + rawReservedPct > 100.001,
  };
}

const BULLETIN_STATUS_VARIANTS: Record<BulletinStatus, BadgeVariant> = {
  DRAFT: "secondary",
  SUBMITTED: "outline",
  APPROVED: "default",
  COMPLETED: "default",
  REJECTED: "destructive",
  CANCELLED: "outline",
};

export function getBulletinStatusBadgeVariant(status: string): BadgeVariant {
  return (
    BULLETIN_STATUS_VARIANTS[status as BulletinStatus] ?? "outline"
  );
}

const CONTRACT_STATUS_VARIANTS: Record<ContractStatus, BadgeVariant> = {
  ACTIVE: "default",
  SUSPENDED: "secondary",
  CLOSED: "outline",
};

export function getContractStatusBadgeVariant(status: string): BadgeVariant {
  return (
    CONTRACT_STATUS_VARIANTS[status as ContractStatus] ?? "outline"
  );
}
