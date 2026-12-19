import type {
  Bulletin,
  Contract,
  ContractHealth,
  CostCenter,
  CostCenterRollup,
  PreviewAllocationResponse,
  Supplier,
  UserMe,
} from "@/lib/api/client";

export const mockAdminUser: UserMe = {
  id: "user-admin-1",
  email: "admin@e2e.local",
  role: "ADMIN",
  is_active: true,
};

export const mockSupplier: Supplier = {
  id: "sup-1",
  tax_id: "12345678000199",
  legal_name: "Acme Engineering Ltd",
  is_active: true,
};

export const mockCostCenters: CostCenter[] = [
  {
    id: "cc-root",
    code: "CC-100",
    name: "Operations",
    parent_id: null,
    path: "/CC-100",
    is_active: true,
  },
  {
    id: "cc-child-a",
    code: "CC-110",
    name: "North Plant",
    parent_id: "cc-root",
    path: "/CC-100/CC-110",
    is_active: true,
  },
  {
    id: "cc-leaf-a1",
    code: "CC-111",
    name: "Maintenance",
    parent_id: "cc-child-a",
    path: "/CC-100/CC-110/CC-111",
    is_active: true,
  },
];

export const mockRollups: CostCenterRollup[] = [
  {
    cost_center_id: "cc-root",
    code: "CC-100",
    name: "Operations",
    parent_id: null,
    path: "/CC-100",
    is_active: true,
    direct_allocated_amount: "0.00",
    subtree_allocated_amount: "25000.00",
  },
  {
    cost_center_id: "cc-child-a",
    code: "CC-110",
    name: "North Plant",
    parent_id: "cc-root",
    path: "/CC-100/CC-110",
    is_active: true,
    direct_allocated_amount: "10000.00",
    subtree_allocated_amount: "25000.00",
  },
  {
    cost_center_id: "cc-leaf-a1",
    code: "CC-111",
    name: "Maintenance",
    parent_id: "cc-child-a",
    path: "/CC-100/CC-110/CC-111",
    is_active: true,
    direct_allocated_amount: "15000.00",
    subtree_allocated_amount: "15000.00",
  },
];

export const mockContracts: Contract[] = [
  {
    id: "ct-1",
    supplier_id: "sup-1",
    contract_number: "CT-2026-001",
    total_value: "100000.00",
    reserved_balance: "15000.00",
    consumed_balance: "25000.00",
    available_balance: "60000.00",
    status: "ACTIVE",
    start_date: "2026-01-01",
    end_date: "2026-12-31",
  },
];

export const mockContractHealth: ContractHealth = {
  contract_id: "ct-1",
  contract_number: "CT-2026-001",
  supplier_name: "Acme Engineering Ltd",
  status: "ACTIVE",
  total_value: "100000.00",
  reserved_balance: "15000.00",
  consumed_balance: "25000.00",
  available_balance: "60000.00",
  consumed_percentage: "25.00",
};

export const mockPreviewResponse: PreviewAllocationResponse = {
  total_amount: "1000.00",
  items: [
    {
      cost_center_id: "cc-leaf-a1",
      cost_center_code: "CC-111",
      cost_center_name: "Maintenance",
      cost_center_path: "/CC-100/CC-110/CC-111",
      percentage: "100.00",
      amount: "1000.00",
    },
  ],
};

export const mockBulletins: Bulletin[] = [
  {
    id: "bm-1",
    contract_id: "ct-1",
    bulletin_number: "BM-2026-001",
    period_start: "2026-01-01",
    period_end: "2026-01-31",
    total_amount: "5000.00",
    status: "SUBMITTED",
    created_by: "user-op-1",
    approved_by: null,
    rejection_reason: null,
    allocations: [],
  },
  {
    id: "bm-2",
    contract_id: "ct-1",
    bulletin_number: "BM-2026-002",
    period_start: "2026-02-01",
    period_end: "2026-02-28",
    total_amount: "8000.00",
    status: "APPROVED",
    created_by: "user-op-1",
    approved_by: "user-app-1",
    rejection_reason: null,
    allocations: [],
  },
];
