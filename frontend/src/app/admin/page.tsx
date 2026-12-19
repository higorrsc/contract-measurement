"use client";

import { FormEvent, useEffect, useState } from "react";
import { AppShell } from "@/components/AppShell";
import {
  ApiError,
  CostCenter,
  Supplier,
  apiClient,
} from "@/lib/api/client";

export default function AdminPage() {
  const [suppliers, setSuppliers] = useState<Supplier[]>([]);
  const [costCenters, setCostCenters] = useState<CostCenter[]>([]);
  const [taxId, setTaxId] = useState("");
  const [legalName, setLegalName] = useState("");
  const [ccCode, setCcCode] = useState("");
  const [ccName, setCcName] = useState("");
  const [ccParent, setCcParent] = useState("");
  const [contractSupplierId, setContractSupplierId] = useState("");
  const [contractNumber, setContractNumber] = useState("");
  const [contractValue, setContractValue] = useState("10000.00");
  const [startDate, setStartDate] = useState("2026-01-01");
  const [endDate, setEndDate] = useState("2026-12-31");
  const [error, setError] = useState<string | null>(null);

  async function refresh() {
    const [sRows, ccRows] = await Promise.all([
      apiClient.listSuppliers(),
      apiClient.listCostCenters(),
    ]);
    setSuppliers(sRows);
    setCostCenters(ccRows);
    if (!contractSupplierId && sRows.length > 0) {
      setContractSupplierId(sRows[0].id);
    }
  }

  useEffect(() => {
    refresh().catch((err: unknown) => {
      setError(
        err instanceof ApiError ? err.message : "Failed to load master data."
      );
    });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  async function handleCreateSupplier(event: FormEvent) {
    event.preventDefault();
    setError(null);
    try {
      await apiClient.createSupplier(taxId, legalName);
      setTaxId("");
      setLegalName("");
      await refresh();
    } catch (err: unknown) {
      setError(err instanceof ApiError ? err.message : "Failed.");
    }
  }

  async function handleCreateCostCenter(event: FormEvent) {
    event.preventDefault();
    setError(null);
    try {
      await apiClient.createCostCenter(ccCode, ccName, ccParent || null);
      setCcCode("");
      setCcName("");
      setCcParent("");
      await refresh();
    } catch (err: unknown) {
      setError(err instanceof ApiError ? err.message : "Failed.");
    }
  }

  async function handleCreateContract(event: FormEvent) {
    event.preventDefault();
    setError(null);
    try {
      await apiClient.createContract({
        supplier_id: contractSupplierId,
        contract_number: contractNumber,
        total_value: contractValue,
        start_date: startDate,
        end_date: endDate,
      });
      setContractNumber("");
    } catch (err: unknown) {
      setError(err instanceof ApiError ? err.message : "Failed.");
    }
  }

  return (
    <AppShell>
      <h1>Master Data Administration</h1>
      {error && <div className="alert">{error}</div>}

      <div className="grid-2">
        <section className="card">
          <h2>New Supplier</h2>
          <form onSubmit={handleCreateSupplier}>
            <div className="form-grid">
              <div className="field">
                <label htmlFor="taxId">Tax ID</label>
                <input
                  id="taxId"
                  value={taxId}
                  onChange={(e) => setTaxId(e.target.value)}
                  required
                />
              </div>
              <div className="field">
                <label htmlFor="legalName">Legal Name</label>
                <input
                  id="legalName"
                  value={legalName}
                  onChange={(e) => setLegalName(e.target.value)}
                  required
                />
              </div>
            </div>
            <button type="submit" className="btn btn-primary">
              Create Supplier
            </button>
          </form>
        </section>

        <section className="card">
          <h2>New Cost Center</h2>
          <form onSubmit={handleCreateCostCenter}>
            <div className="form-grid">
              <div className="field">
                <label htmlFor="ccCode">Code</label>
                <input
                  id="ccCode"
                  value={ccCode}
                  onChange={(e) => setCcCode(e.target.value)}
                  required
                />
              </div>
              <div className="field">
                <label htmlFor="ccName">Name</label>
                <input
                  id="ccName"
                  value={ccName}
                  onChange={(e) => setCcName(e.target.value)}
                  required
                />
              </div>
              <div className="field">
                <label htmlFor="ccParent">Parent (optional)</label>
                <select
                  id="ccParent"
                  value={ccParent}
                  onChange={(e) => setCcParent(e.target.value)}
                >
                  <option value="">Root node</option>
                  {costCenters.map((cc) => (
                    <option key={cc.id} value={cc.id}>
                      {cc.code} - {cc.name}
                    </option>
                  ))}
                </select>
              </div>
            </div>
            <button type="submit" className="btn btn-primary">
              Create Cost Center
            </button>
          </form>
        </section>
      </div>

      <section className="card">
        <h2>New Contract</h2>
        <form onSubmit={handleCreateContract}>
          <div className="form-grid">
            <div className="field">
              <label htmlFor="ctSupplier">Supplier</label>
              <select
                id="ctSupplier"
                value={contractSupplierId}
                onChange={(e) => setContractSupplierId(e.target.value)}
                required
              >
                <option value="">Select supplier</option>
                {suppliers.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.legal_name} ({s.tax_id})
                  </option>
                ))}
              </select>
            </div>
            <div className="field">
              <label htmlFor="ctNumber">Contract Number</label>
              <input
                id="ctNumber"
                value={contractNumber}
                onChange={(e) => setContractNumber(e.target.value)}
                required
              />
            </div>
            <div className="field">
              <label htmlFor="ctValue">Total Value</label>
              <input
                id="ctValue"
                value={contractValue}
                onChange={(e) => setContractValue(e.target.value)}
                required
              />
            </div>
            <div className="field">
              <label htmlFor="ctStart">Start Date</label>
              <input
                id="ctStart"
                type="date"
                value={startDate}
                onChange={(e) => setStartDate(e.target.value)}
                required
              />
            </div>
            <div className="field">
              <label htmlFor="ctEnd">End Date</label>
              <input
                id="ctEnd"
                type="date"
                value={endDate}
                onChange={(e) => setEndDate(e.target.value)}
                required
              />
            </div>
          </div>
          <button type="submit" className="btn btn-primary">
            Create Contract
          </button>
        </form>
      </section>
    </AppShell>
  );
}
