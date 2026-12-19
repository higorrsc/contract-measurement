"use client";

import { useEffect, useState } from "react";
import { AppShell } from "@/components/AppShell";
import {
  ApiError,
  ContractHealth,
  CostCenterRollup,
  apiClient,
} from "@/lib/api/client";

export default function ContractsPage() {
  const [contracts, setContracts] = useState<ContractHealth[]>([]);
  const [rollups, setRollups] = useState<CostCenterRollup[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    Promise.all([
      apiClient.listContractHealth(),
      apiClient.listCostCenterRollups(),
    ])
      .then(([contractRows, rollupRows]) => {
        setContracts(contractRows);
        setRollups(rollupRows);
      })
      .catch((err: unknown) => {
        setError(
          err instanceof ApiError ? err.message : "Failed to load analytics."
        );
      });
  }, []);

  return (
    <AppShell>
      <h1>Contract Health &amp; Cost-Center Rollups</h1>
      {error && <div className="alert">{error}</div>}

      <section className="card">
        <h2>Contracts Ledger</h2>
        <table className="table">
          <thead>
            <tr>
              <th>Contract</th>
              <th>Supplier</th>
              <th>Status</th>
              <th className="num">Total</th>
              <th className="num">Reserved</th>
              <th className="num">Consumed</th>
              <th className="num">Available</th>
              <th className="num">Consumed %</th>
            </tr>
          </thead>
          <tbody>
            {contracts.map((c) => (
              <tr key={c.contract_id}>
                <td>{c.contract_number}</td>
                <td>{c.supplier_name}</td>
                <td>
                  <span className="badge">{c.status}</span>
                </td>
                <td className="num">{c.total_value}</td>
                <td className="num">{c.reserved_balance}</td>
                <td className="num">{c.consumed_balance}</td>
                <td className="num">{c.available_balance}</td>
                <td className="num">{c.consumed_percentage}%</td>
              </tr>
            ))}
            {contracts.length === 0 && (
              <tr>
                <td colSpan={8} className="muted">
                  No contracts found.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </section>

      <section className="card">
        <h2>Cost-Center Subtree Allocation Rollups</h2>
        <table className="table">
          <thead>
            <tr>
              <th>Code</th>
              <th>Name</th>
              <th>Active</th>
              <th className="num">Direct Allocated</th>
              <th className="num">Subtree Allocated</th>
            </tr>
          </thead>
          <tbody>
            {rollups.map((r) => (
              <tr key={r.cost_center_id}>
                <td>{r.code}</td>
                <td>{r.name}</td>
                <td>{r.is_active ? "Yes" : "No"}</td>
                <td className="num">{r.direct_allocated_amount}</td>
                <td className="num">{r.subtree_allocated_amount}</td>
              </tr>
            ))}
            {rollups.length === 0 && (
              <tr>
                <td colSpan={5} className="muted">
                  No cost centers found.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </section>
    </AppShell>
  );
}
