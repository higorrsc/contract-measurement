"use client";

import { useEffect, useState } from "react";
import { AppShell } from "@/components/AppShell";
import { ApiError, Bulletin, apiClient } from "@/lib/api/client";

export default function ApprovalsPage() {
  const [bulletins, setBulletins] = useState<Bulletin[]>([]);
  const [rejectReasons, setRejectReasons] = useState<Record<string, string>>({});
  const [invoiceNumbers, setInvoiceNumbers] = useState<Record<string, string>>({});
  const [error, setError] = useState<string | null>(null);

  async function refresh() {
    const rows = await apiClient.listBulletins();
    setBulletins(rows);
  }

  useEffect(() => {
    refresh().catch((err: unknown) => {
      setError(err instanceof ApiError ? err.message : "Failed to load queue.");
    });
  }, []);

  async function runAction(action: () => Promise<Bulletin>) {
    setError(null);
    try {
      await action();
      await refresh();
    } catch (err: unknown) {
      setError(err instanceof ApiError ? err.message : "Approval action failed.");
    }
  }

  const submitted = bulletins.filter((b) => b.status === "SUBMITTED");
  const approved = bulletins.filter((b) => b.status === "APPROVED");

  return (
    <AppShell>
      <h1>Approval Queue &amp; Invoice Completion</h1>
      {error && <div className="alert">{error}</div>}

      <section className="card">
        <h2>Pending Approval (SUBMITTED)</h2>
        <table className="table">
          <thead>
            <tr>
              <th>Bulletin</th>
              <th>Period</th>
              <th className="num">Amount</th>
              <th>Rejection Reason</th>
              <th>Actions</th>
            </tr>
          </thead>
          <tbody>
            {submitted.map((b) => (
              <tr key={b.id}>
                <td>{b.bulletin_number}</td>
                <td>
                  {b.period_start} .. {b.period_end}
                </td>
                <td className="num">{b.total_amount}</td>
                <td>
                  <input
                    placeholder="Reason if rejecting"
                    value={rejectReasons[b.id] ?? ""}
                    onChange={(e) =>
                      setRejectReasons({
                        ...rejectReasons,
                        [b.id]: e.target.value,
                      })
                    }
                  />
                </td>
                <td style={{ display: "flex", gap: 8 }}>
                  <button
                    type="button"
                    className="btn btn-primary"
                    onClick={() =>
                      runAction(() => apiClient.approveBulletin(b.id))
                    }
                  >
                    Approve
                  </button>
                  <button
                    type="button"
                    className="btn btn-danger"
                    onClick={() =>
                      runAction(() =>
                        apiClient.rejectBulletin(b.id, rejectReasons[b.id] ?? "")
                      )
                    }
                  >
                    Reject
                  </button>
                </td>
              </tr>
            ))}
            {submitted.length === 0 && (
              <tr>
                <td colSpan={5} className="muted">
                  No bulletins awaiting approval.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </section>

      <section className="card">
        <h2>Awaiting Supplier Fiscal Invoice (APPROVED)</h2>
        <table className="table">
          <thead>
            <tr>
              <th>Bulletin</th>
              <th className="num">Amount</th>
              <th>Fiscal Invoice Number</th>
              <th>Action</th>
            </tr>
          </thead>
          <tbody>
            {approved.map((b) => (
              <tr key={b.id}>
                <td>{b.bulletin_number}</td>
                <td className="num">{b.total_amount}</td>
                <td>
                  <input
                    placeholder="NF-000123"
                    value={invoiceNumbers[b.id] ?? ""}
                    onChange={(e) =>
                      setInvoiceNumbers({
                        ...invoiceNumbers,
                        [b.id]: e.target.value,
                      })
                    }
                  />
                </td>
                <td>
                  <button
                    type="button"
                    className="btn btn-primary"
                    onClick={() =>
                      runAction(() =>
                        apiClient.completeBulletin(
                          b.id,
                          invoiceNumbers[b.id] ?? ""
                        )
                      )
                    }
                  >
                    Mark Completed
                  </button>
                </td>
              </tr>
            ))}
            {approved.length === 0 && (
              <tr>
                <td colSpan={4} className="muted">
                  No approved bulletins awaiting invoice receipt.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </section>
    </AppShell>
  );
}
