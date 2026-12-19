import type { components } from "./schema";

export type UserMe = components["schemas"]["UserMeResponse"];
export type Supplier = components["schemas"]["SupplierResponse"];
export type CostCenter = components["schemas"]["CostCenterResponse"];
export type Contract = components["schemas"]["ContractResponse"];
export type Bulletin = components["schemas"]["BulletinResponse"];
export type BulletinStatus = components["schemas"]["BulletinStatus"];
export type ContractStatus = components["schemas"]["ContractStatus"];
export type PreviewAllocationResponse =
  components["schemas"]["PreviewAllocationResponse"];
export type ContractHealth = components["schemas"]["ContractHealthResponse"];
export type CostCenterRollup = components["schemas"]["CostCenterRollupResponse"];
export type UpdateSupplierPayload =
  components["schemas"]["UpdateSupplierRequest"];
export type UpdateCostCenterPayload =
  components["schemas"]["UpdateCostCenterRequest"];
export type ReparentCostCenterPayload =
  components["schemas"]["ReparentCostCenterRequest"];
export type UpdateContractPayload =
  components["schemas"]["UpdateContractRequest"];

export interface AuthHandlers {
  onUnauthorized?: () => void;
  onForbidden?: (message: string) => void;
}

let authHandlers: AuthHandlers = {};

export function setAuthHandlers(handlers: AuthHandlers): void {
  authHandlers = handlers;
}

export class ApiError extends Error {
  status: number;

  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

export async function bffFetch<T>(
  path: string,
  init: RequestInit = {}
): Promise<T> {
  const headers = new Headers(init.headers);
  if (init.body && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }

  const response = await fetch(path, {
    ...init,
    headers,
    credentials: "same-origin",
  });

    if (!response.ok) {
    let detail = `Request failed with status ${response.status}`;
    try {
      const parsed = (await response.json()) as { detail?: string };
      if (parsed.detail) {
        detail = parsed.detail;
      }
    } catch {
      // keep fallback message
    }
    if (response.status === 401) {
      authHandlers.onUnauthorized?.();
    } else if (response.status === 403) {
      authHandlers.onForbidden?.(detail);
    }
    throw new ApiError(response.status, detail);
  }

  if (response.status === 204) {
    return undefined as T;
  }
  return (await response.json()) as T;
}

export const apiClient = {
  login: (email: string, password: string) =>
    bffFetch<UserMe>("/api/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    }),
  logout: () => bffFetch<{ logged_out: boolean }>("/api/auth/logout", { method: "POST" }),
  me: () => bffFetch<UserMe>("/api/proxy/auth/me"),
  listSuppliers: () => bffFetch<Supplier[]>("/api/proxy/suppliers"),
  createSupplier: (tax_id: string, legal_name: string) =>
    bffFetch<Supplier>("/api/proxy/suppliers", {
      method: "POST",
      body: JSON.stringify({ tax_id, legal_name }),
    }),
  updateSupplier: (id: string, payload: UpdateSupplierPayload) =>
    bffFetch<Supplier>(`/api/proxy/suppliers/${id}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  listCostCenters: () => bffFetch<CostCenter[]>("/api/proxy/cost-centers"),
  createCostCenter: (code: string, name: string, parent_id: string | null) =>
    bffFetch<CostCenter>("/api/proxy/cost-centers", {
      method: "POST",
      body: JSON.stringify({ code, name, parent_id }),
    }),
  updateCostCenter: (id: string, payload: UpdateCostCenterPayload) =>
    bffFetch<CostCenter>(`/api/proxy/cost-centers/${id}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  reparentCostCenter: (id: string, payload: ReparentCostCenterPayload) =>
    bffFetch<CostCenter>(`/api/proxy/cost-centers/${id}/reparent`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  listContracts: () => bffFetch<Contract[]>("/api/proxy/contracts"),
  createContract: (payload: {
    supplier_id: string;
    contract_number: string;
    total_value: string;
    start_date: string;
    end_date: string;
  }) =>
    bffFetch<Contract>("/api/proxy/contracts", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  updateContract: (id: string, payload: UpdateContractPayload) =>
    bffFetch<Contract>(`/api/proxy/contracts/${id}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  listContractHealth: () =>
    bffFetch<ContractHealth[]>("/api/proxy/analytics/contracts"),
  listCostCenterRollups: () =>
    bffFetch<CostCenterRollup[]>("/api/proxy/analytics/cost-centers"),
  previewAllocations: (
    total_amount: string,
    allocations: Array<{ cost_center_id: string; percentage: string }>
  ) =>
    bffFetch<PreviewAllocationResponse>("/api/proxy/allocations/preview", {
      method: "POST",
      body: JSON.stringify({ total_amount, allocations }),
    }),
  listBulletins: () => bffFetch<Bulletin[]>("/api/proxy/bulletins"),
  createBulletin: (payload: {
    contract_id: string;
    bulletin_number: string;
    period_start: string;
    period_end: string;
    total_amount: string;
    allocations: Array<{ cost_center_id: string; percentage: string }>;
  }) =>
    bffFetch<Bulletin>("/api/proxy/bulletins", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  submitBulletin: (id: string) =>
    bffFetch<Bulletin>(`/api/proxy/bulletins/${id}/submit`, { method: "POST" }),
  approveBulletin: (id: string) =>
    bffFetch<Bulletin>(`/api/proxy/bulletins/${id}/approve`, { method: "POST" }),
  rejectBulletin: (id: string, reason: string) =>
    bffFetch<Bulletin>(`/api/proxy/bulletins/${id}/reject`, {
      method: "POST",
      body: JSON.stringify({ reason }),
    }),
  reopenBulletin: (id: string) =>
    bffFetch<Bulletin>(`/api/proxy/bulletins/${id}/reopen`, { method: "POST" }),
  cancelBulletin: (id: string) =>
    bffFetch<Bulletin>(`/api/proxy/bulletins/${id}/cancel`, { method: "POST" }),
  completeBulletin: (id: string, invoice_number: string) =>
    bffFetch<Bulletin>(`/api/proxy/bulletins/${id}/complete`, {
      method: "POST",
      body: JSON.stringify({ invoice_number }),
    }),
};
