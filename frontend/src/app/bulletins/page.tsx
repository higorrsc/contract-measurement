"use client";

import { FormEvent, useEffect, useState } from "react";
import { AppShell } from "@/components/AppShell";
import {
  ApiError,
  Bulletin,
  Contract,
  CostCenter,
  PreviewAllocationResponse,
  apiClient,
} from "@/lib/api/client";

interface AllocationRow {
  cost_center_id: string;
  percentage: string;
}

export default function BulletinsPage() {
  const [bulletins, setBulletins] = useState<Bulletin[]>([]);
  const [contracts, setContracts] = useState<Contract[]>([]);
  const [costCenters, setCostCenters] = useState<CostCenter[]>([]);
  const [contractId, setContractId] = useState("");
  const [bulletinNumber, setBulletinNumber] = useState("");
  const [periodStart, setPeriodStart] = useState("2026-01-01");
  const [periodEnd, setPeriodEnd] = useState("2026-01-31");
  const [totalAmount, setTotalAmount] = useState("1000.00");
  const [allocations, setAllocations] = useState<AllocationRow[]>([
    { cost_center_id: "", percentage: "100.00" },
  ]);
  const [preview, setPreview] = useState<PreviewAllocationResponse | null>(null);
  const [previewError, setPreviewError] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function refreshData() {
    const [bRows, cRows, ccRows] = await Promise.all([
      apiClient.listBulletins(),
      apiClient.listContracts(),
      apiClient.listCostCenters(),
    ]);
    setBulletins(bRows);
    setContracts(cRows);
    setCostCenters(ccRows);
    if (!contractId && cRows.length > 0) {
      setContractId(cRows[0].id);
    }
  }

  useEffect(() => {
    refreshData().catch((err: unknown) => {
      setError(err instanceof ApiError ? err.message : "Failed to load data.");
    });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    const validRows = allocations.filter(
      (a) => a.cost_center_id && a.percentage.trim() !== ""
    );
    if (validRows.length === 0 || !totalAmount.trim()) {
      setPreview(null);
      return;
    }

    const handle = setTimeout(() => {
      setPreviewError(null);
      apiClient
        .previewAllocations(totalAmount, validRows)
        .then(setPreview)
        .catch((err: unknown) => {
          setPreview(null);
          setPreviewError(
            err instanceof ApiError ? err.message : "Preview failed."
          );
        });
    }, 300);

    return () => clearTimeout(handle);
  }, [totalAmount, allocations]);

  async function handleCreate(event: FormEvent) {
    event.preventDefault();
    setError(null);
    try {
      await apiClient.createBulletin({
        contract_id: contractId,
        bulletin_number: bulletinNumber,
        period_start: periodStart,
        period_end: periodEnd,
        total_amount: totalAmount,
        allocations,
      });
      setBulletinNumber("");
      await refreshData();
    } catch (err: unknown) {
      setError(err instanceof ApiError ? err.message : "Create failed.");
    }
  }

  async function runAction(action: () => Promise<Bulletin>) {
    setError(null);
    try {
      await action();
      await refreshData();
    } catch (err: unknown) {
      setError(err instanceof ApiError ? err.message : "Action failed.");
    }
  }

  return (
    <AppShell>
      <h1>Measurement Bulletins</h1>
      {error && <div className="alert">{error}</div>}

      <div className="grid-2">
        <section className="card">
          <h2>New Draft Bulletin</h2>
          <form onSubmit={handleCreate}>
            <div className="form-grid">
              <div className="field">
                <label htmlFor="contract">Contract</label>
                <select
                  id="contract"
                  value={contractId}
                  onChange={(e) => setContractId(e.target.value)}
                  required
                >
                  <option value="">Select contract</option>
                  {contracts.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.contract_number} (Avail: {c.available_balance})
                    </option>
                  ))}
                </select>
              </div>
              <div className="field">
                <label htmlFor="bnum">Bulletin Number</label>
                <input
                  id="bnum"
                  value={bulletinNumber}
                  onChange={(e) => setBulletinNumber(e.target.value)}
                  placeholder="BM-2026-001"
                  required
                />
              </div>
              <div className="field">
                <label htmlFor="amount">Total Amount</label>
                <input
                  id="amount"
                  value={totalAmount}
                  onChange={(e) => setTotalAmount(e.target.value)}
                  required
                />
              </div>
              <div className="field">
                <label htmlFor="pstart">Period Start</label>
                <input
                  id="pstart"
                  type="date"
                  value={periodStart}
                  onChange={(e) => setPeriodStart(e.target.value)}
                  required
                />
              </div>
              <div className="field">
                <label htmlFor="pend">Period End</label>
                <input
                  id="pend"
                  type="date"
                  value={periodEnd}
                  onChange={(e) => setPeriodEnd(e.target.value)}
                  required
                />
              </div>
            </div>

            <h3>Cost-Center Targets</h3>
            {allocations.map((row, index) => (
              <div className="form-grid" key={index}>
                <div className="field">
                  <select
                    value={row.cost_center_id}
                    onChange={(e) => {
                      const next = [...allocations];
                      next[index] = { ...row, cost_center_id: e.target.value };
                      setAllocations(next);
                    }}
                    required
                  >
                    <option value="">Select cost center</option>
                    {costCenters.map((cc) => (
                      <option key={cc.id} value={cc.id}>
                        {cc.code} - {cc.name}
                      </option>
                    ))}
                  </select>
                </div>
                <div className="field">
                  <input
                    value={row.percentage}
                    onChange={(e) => {
                      const next = [...allocations];
                      next[index] = { ...row, percentage: e.target.value };
                      setAllocations(next);
                    }}
                    placeholder="100.00"
                    required
                  />
                </div>
              </div>
            ))}

            <div style={{ display: "flex", gap: 8 }}>
              <button
                type="button"
                className="btn"
                onClick={() =>
                  setAllocations([
                    ...allocations,
                    { cost_center_id: "", percentage: "0.00" },
                  ])
                }
              >
                Add Target
              </button>
              <button type="submit" className="btn btn-primary">
                Create Draft
              </button>
            </div>
          </form>
        </section>

        <section className="card">
          <h2>Live Leaf Allocation Preview</h2>
          {previewError && <div className="alert">{previewError}</div>}
          {!preview && !previewError && (
            <p className="muted">
              Select cost centers and percentages totaling 100.00% to preview leaf
              splits.
            </p>
          )}
          {preview && (
            <table className="table">
              <thead>
                <tr>
                  <th>Leaf Code</th>
                  <th>Name</th>
                  <th className="num">Share %</th>
                  <th className="num">Amount</th>
                </tr>
              </thead>
              <tbody>
                {preview.items.map((item) => (
                  <tr key={item.cost_center_id}>
                    <td>{item.cost_center_code}</td>
                    <td>{item.cost_center_name}</td>
                    <td className="num">{item.percentage}%</td>
                    <td className="num">{item.amount}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </section>
      </div>

      <section className="card">
        <h2>Bulletins</h2>
        <table className="table">
          <thead>
            <tr>
              <th>Number</th>
              <th>Period</th>
              <th>Status</th>
              <th className="num">Total</th>
              <th>Actions</th>
            </tr>
          </thead>
          <tbody>
            {bulletins.map((b) => (
              <tr key={b.id}>
                <td>{b.bulletin_number}</td>
                <td>
                  {b.period_start} .. {b.period_end}
                </td>
                <td>
                  <span className="badge">{b.status}</span>
                </td>
                <td className="num">{b.total_amount}</td>
                <td style={{ display: "flex", gap: 8 }}>
                  {b.status === "DRAFT" && (
                    <button
                      type="button"
                      className="btn btn-primary"
                      onClick={() => runAction(() => apiClient.submitBulletin(b.id))}
                    >
                      Submit
                    </button>
                  )}
                  {b.status === "REJECTED" && (
                    <button
                      type="button"
                      className="btn"
                      onClick={() => runAction(() => apiClient.reopenBulletin(b.id))}
                    >
                      Reopen
                    </button>
                  )}
                  {(b.status === "DRAFT" ||
                    b.status === "SUBMITTED" ||
                    b.status === "REJECTED") && (
                    <button
                      type="button"
                      className="btn btn-danger"
                      onClick={() => runAction(() => apiClient.cancelBulletin(b.id))}
                    >
                      Cancel
                    </button>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>
    </AppShell>
  );
}
