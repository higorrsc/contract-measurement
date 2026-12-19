"use client";

import { FormEvent, useState } from "react";
import { CheckCircle2, FileCheck2, XOctagon } from "lucide-react";
import { toast } from "sonner";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { ApiError, Bulletin, apiClient } from "@/lib/api/client";
import { formatCurrencyBRL, formatDateBR } from "@/lib/utils";

interface ApprovalQueueProps {
  bulletins: Bulletin[];
  onChanged: () => Promise<void> | void;
}

export function ApprovalQueue({ bulletins, onChanged }: ApprovalQueueProps) {
  const [busyId, setBusyId] = useState<string | null>(null);
  const [rejectTarget, setRejectTarget] = useState<Bulletin | null>(null);
  const [rejectReason, setRejectReason] = useState("");
  const [completeTarget, setCompleteTarget] = useState<Bulletin | null>(null);
  const [invoiceNumber, setInvoiceNumber] = useState("");

  const submitted = bulletins.filter((b) => b.status === "SUBMITTED");
  const approved = bulletins.filter((b) => b.status === "APPROVED");

  async function handleApprove(bulletin: Bulletin) {
    setBusyId(bulletin.id);
    try {
      await apiClient.approveBulletin(bulletin.id);
      toast.success(`Bulletin ${bulletin.bulletin_number} approved.`);
      await onChanged();
    } catch (err: unknown) {
      toast.error(
        err instanceof ApiError ? err.message : "Approval action failed."
      );
    } finally {
      setBusyId(null);
    }
  }

  async function handleRejectSubmit(event: FormEvent) {
    event.preventDefault();
    if (!rejectTarget) return;
    const trimmed = rejectReason.trim();
    if (!trimmed) {
      toast.error("Rejection reason is required.");
      return;
    }

    setBusyId(rejectTarget.id);
    try {
      await apiClient.rejectBulletin(rejectTarget.id, trimmed);
      toast.success(`Bulletin ${rejectTarget.bulletin_number} rejected.`);
      setRejectTarget(null);
      setRejectReason("");
      await onChanged();
    } catch (err: unknown) {
      toast.error(
        err instanceof ApiError ? err.message : "Rejection action failed."
      );
    } finally {
      setBusyId(null);
    }
  }

  async function handleCompleteSubmit(event: FormEvent) {
    event.preventDefault();
    if (!completeTarget) return;
    const trimmed = invoiceNumber.trim();
    if (!trimmed) {
      toast.error("Fiscal invoice number is required.");
      return;
    }

    setBusyId(completeTarget.id);
    try {
      await apiClient.completeBulletin(completeTarget.id, trimmed);
      toast.success(`Bulletin ${completeTarget.bulletin_number} completed.`);
      setCompleteTarget(null);
      setInvoiceNumber("");
      await onChanged();
    } catch (err: unknown) {
      toast.error(
        err instanceof ApiError ? err.message : "Completion action failed."
      );
    } finally {
      setBusyId(null);
    }
  }

  return (
    <div className="space-y-6">
      <Card>
        <CardHeader>
          <CardTitle>Pending Approval (SUBMITTED)</CardTitle>
        </CardHeader>
        <CardContent>
          {submitted.length === 0 ? (
            <div className="rounded-lg border border-dashed py-8 text-center text-sm text-muted-foreground">
              No bulletins awaiting approval.
            </div>
          ) : (
            <>
              <div className="hidden md:block">
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>Bulletin</TableHead>
                      <TableHead>Period</TableHead>
                      <TableHead className="text-right">Amount</TableHead>
                      <TableHead className="text-right">Actions</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {submitted.map((b) => (
                      <TableRow key={b.id}>
                        <TableCell className="font-medium">
                          {b.bulletin_number}
                        </TableCell>
                        <TableCell className="text-muted-foreground">
                          {formatDateBR(b.period_start)} –{" "}
                          {formatDateBR(b.period_end)}
                        </TableCell>
                        <TableCell className="text-right font-medium tabular-nums">
                          {formatCurrencyBRL(b.total_amount)}
                        </TableCell>
                        <TableCell className="text-right">
                          <div className="flex justify-end gap-2">
                            <Button
                              type="button"
                              size="sm"
                              disabled={busyId === b.id}
                              onClick={() => handleApprove(b)}
                            >
                              <CheckCircle2 className="mr-1.5 h-3.5 w-3.5" />
                              Approve
                            </Button>
                            <Button
                              type="button"
                              size="sm"
                              variant="destructive"
                              disabled={busyId === b.id}
                              onClick={() => {
                                setRejectTarget(b);
                                setRejectReason("");
                              }}
                            >
                              <XOctagon className="mr-1.5 h-3.5 w-3.5" />
                              Reject
                            </Button>
                          </div>
                        </TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              </div>

              <div className="space-y-3 md:hidden">
                {submitted.map((b) => (
                  <Card key={b.id} className="py-3">
                    <CardContent className="space-y-3 px-4">
                      <div className="flex items-start justify-between gap-2">
                        <div>
                          <p className="font-semibold">{b.bulletin_number}</p>
                          <p className="text-xs text-muted-foreground">
                            {formatDateBR(b.period_start)} –{" "}
                            {formatDateBR(b.period_end)}
                          </p>
                        </div>
                        <Badge variant="outline">{b.status}</Badge>
                      </div>
                      <div className="flex items-center justify-between border-t pt-2">
                        <span className="font-semibold tabular-nums">
                          {formatCurrencyBRL(b.total_amount)}
                        </span>
                        <div className="flex gap-2">
                          <Button
                            type="button"
                            size="sm"
                            disabled={busyId === b.id}
                            onClick={() => handleApprove(b)}
                          >
                            Approve
                          </Button>
                          <Button
                            type="button"
                            size="sm"
                            variant="destructive"
                            disabled={busyId === b.id}
                            onClick={() => {
                              setRejectTarget(b);
                              setRejectReason("");
                            }}
                          >
                            Reject
                          </Button>
                        </div>
                      </div>
                    </CardContent>
                  </Card>
                ))}
              </div>
            </>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Awaiting Supplier Fiscal Invoice (APPROVED)</CardTitle>
        </CardHeader>
        <CardContent>
          {approved.length === 0 ? (
            <div className="rounded-lg border border-dashed py-8 text-center text-sm text-muted-foreground">
              No bulletins awaiting fiscal invoice.
            </div>
          ) : (
            <>
              <div className="hidden md:block">
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>Bulletin</TableHead>
                      <TableHead>Period</TableHead>
                      <TableHead className="text-right">Amount</TableHead>
                      <TableHead className="text-right">Action</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {approved.map((b) => (
                      <TableRow key={b.id}>
                        <TableCell className="font-medium">
                          {b.bulletin_number}
                        </TableCell>
                        <TableCell className="text-muted-foreground">
                          {formatDateBR(b.period_start)} –{" "}
                          {formatDateBR(b.period_end)}
                        </TableCell>
                        <TableCell className="text-right font-medium tabular-nums">
                          {formatCurrencyBRL(b.total_amount)}
                        </TableCell>
                        <TableCell className="text-right">
                          <Button
                            type="button"
                            size="sm"
                            disabled={busyId === b.id}
                            onClick={() => {
                              setCompleteTarget(b);
                              setInvoiceNumber("");
                            }}
                          >
                            <FileCheck2 className="mr-1.5 h-3.5 w-3.5" />
                            Complete
                          </Button>
                        </TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              </div>

              <div className="space-y-3 md:hidden">
                {approved.map((b) => (
                  <Card key={b.id} className="py-3">
                    <CardContent className="space-y-3 px-4">
                      <div className="flex items-start justify-between gap-2">
                        <div>
                          <p className="font-semibold">{b.bulletin_number}</p>
                          <p className="text-xs text-muted-foreground">
                            {formatDateBR(b.period_start)} –{" "}
                            {formatDateBR(b.period_end)}
                          </p>
                        </div>
                        <Badge>{b.status}</Badge>
                      </div>
                      <div className="flex items-center justify-between border-t pt-2">
                        <span className="font-semibold tabular-nums">
                          {formatCurrencyBRL(b.total_amount)}
                        </span>
                        <Button
                          type="button"
                          size="sm"
                          disabled={busyId === b.id}
                          onClick={() => {
                            setCompleteTarget(b);
                            setInvoiceNumber("");
                          }}
                        >
                          Complete
                        </Button>
                      </div>
                    </CardContent>
                  </Card>
                ))}
              </div>
            </>
          )}
        </CardContent>
      </Card>

      {/* Single shared Reject Dialog */}
      <Dialog
        open={Boolean(rejectTarget)}
        onOpenChange={(open) => {
          if (!open) setRejectTarget(null);
        }}
      >
        <DialogContent>
          <form onSubmit={handleRejectSubmit}>
            <DialogHeader>
              <DialogTitle>
                Reject Bulletin {rejectTarget?.bulletin_number}
              </DialogTitle>
              <DialogDescription>
                Provide a clear rejection reason for the operator.
              </DialogDescription>
            </DialogHeader>
            <div className="my-4 space-y-2">
              <Label htmlFor="reject-reason">Rejection Reason</Label>
              <Input
                id="reject-reason"
                required
                placeholder="Reason for rejection"
                value={rejectReason}
                onChange={(e) => setRejectReason(e.target.value)}
              />
            </div>
            <DialogFooter>
              <Button
                type="button"
                variant="outline"
                onClick={() => setRejectTarget(null)}
              >
                Cancel
              </Button>
              <Button
                type="submit"
                variant="destructive"
                disabled={Boolean(busyId)}
              >
                Confirm Reject
              </Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>

      {/* Single shared Complete Dialog */}
      <Dialog
        open={Boolean(completeTarget)}
        onOpenChange={(open) => {
          if (!open) setCompleteTarget(null);
        }}
      >
        <DialogContent>
          <form onSubmit={handleCompleteSubmit}>
            <DialogHeader>
              <DialogTitle>
                Complete Bulletin {completeTarget?.bulletin_number}
              </DialogTitle>
              <DialogDescription>
                Enter the supplier fiscal invoice number to finalize payment.
              </DialogDescription>
            </DialogHeader>
            <div className="my-4 space-y-2">
              <Label htmlFor="fiscal-invoice">Fiscal Invoice Number</Label>
              <Input
                id="fiscal-invoice"
                required
                placeholder="NF-000123"
                value={invoiceNumber}
                onChange={(e) => setInvoiceNumber(e.target.value)}
              />
            </div>
            <DialogFooter>
              <Button
                type="button"
                variant="outline"
                onClick={() => setCompleteTarget(null)}
              >
                Cancel
              </Button>
              <Button type="submit" disabled={Boolean(busyId)}>
                Confirm Complete
              </Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>
    </div>
  );
}
