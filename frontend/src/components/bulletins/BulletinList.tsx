"use client";

import { useState } from "react";
import { RotateCcw, Send, XCircle } from "lucide-react";
import { toast } from "sonner";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { ApiError, Bulletin, apiClient } from "@/lib/api/client";
import {
  formatCurrencyBRL,
  formatDateBR,
  getBulletinStatusBadgeVariant,
} from "@/lib/utils";

interface BulletinListProps {
  bulletins: Bulletin[];
  onChanged: () => Promise<void> | void;
}

export function BulletinList({ bulletins, onChanged }: BulletinListProps) {
  const [busyId, setBusyId] = useState<string | null>(null);

  async function runAction(
    id: string,
    action: () => Promise<Bulletin>,
    successMessage: string
  ) {
    setBusyId(id);
    try {
      await action();
      toast.success(successMessage);
      await onChanged();
    } catch (err: unknown) {
      toast.error(err instanceof ApiError ? err.message : "Action failed.");
    } finally {
      setBusyId(null);
    }
  }

  function renderActions(bulletin: Bulletin) {
    const isBusy = busyId === bulletin.id;
    return (
      <div className="flex flex-wrap items-center justify-end gap-2">
        {bulletin.status === "DRAFT" && (
          <Button
            type="button"
            size="sm"
            disabled={isBusy}
            onClick={() =>
              runAction(
                bulletin.id,
                () => apiClient.submitBulletin(bulletin.id),
                `Bulletin ${bulletin.bulletin_number} submitted.`
              )
            }
          >
            <Send className="mr-1.5 h-3.5 w-3.5" />
            Submit
          </Button>
        )}
        {bulletin.status === "REJECTED" && (
          <Button
            type="button"
            size="sm"
            variant="outline"
            disabled={isBusy}
            onClick={() =>
              runAction(
                bulletin.id,
                () => apiClient.reopenBulletin(bulletin.id),
                `Bulletin ${bulletin.bulletin_number} reopened.`
              )
            }
          >
            <RotateCcw className="mr-1.5 h-3.5 w-3.5" />
            Reopen
          </Button>
        )}
        {(bulletin.status === "DRAFT" || bulletin.status === "SUBMITTED") && (
          <Button
            type="button"
            size="sm"
            variant="destructive"
            disabled={isBusy}
            onClick={() =>
              runAction(
                bulletin.id,
                () => apiClient.cancelBulletin(bulletin.id),
                `Bulletin ${bulletin.bulletin_number} cancelled.`
              )
            }
          >
            <XCircle className="mr-1.5 h-3.5 w-3.5" />
            Cancel
          </Button>
        )}
      </div>
    );
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle>Bulletins</CardTitle>
      </CardHeader>
      <CardContent>
        {bulletins.length === 0 ? (
          <div className="rounded-lg border border-dashed py-8 text-center text-sm text-muted-foreground">
            No measurement bulletins found.
          </div>
        ) : (
          <>
            {/* Desktop Table (md+) */}
            <div className="hidden md:block">
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Number</TableHead>
                    <TableHead>Period</TableHead>
                    <TableHead>Status</TableHead>
                    <TableHead className="text-right">Total</TableHead>
                    <TableHead className="text-right">Actions</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {bulletins.map((b) => (
                    <TableRow key={b.id}>
                      <TableCell className="font-medium">
                        {b.bulletin_number}
                      </TableCell>
                      <TableCell className="text-muted-foreground">
                        {formatDateBR(b.period_start)} –{" "}
                        {formatDateBR(b.period_end)}
                      </TableCell>
                      <TableCell>
                        <Badge variant={getBulletinStatusBadgeVariant(b.status)}>
                          {b.status}
                        </Badge>
                      </TableCell>
                      <TableCell className="text-right font-medium tabular-nums">
                        {formatCurrencyBRL(b.total_amount)}
                      </TableCell>
                      <TableCell className="text-right">
                        {renderActions(b)}
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </div>

            {/* Mobile Cards (<768px) */}
            <div className="space-y-3 md:hidden">
              {bulletins.map((b) => (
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
                      <Badge variant={getBulletinStatusBadgeVariant(b.status)}>
                        {b.status}
                      </Badge>
                    </div>
                    <div className="flex items-center justify-between border-t pt-2">
                      <span className="text-sm font-semibold tabular-nums">
                        {formatCurrencyBRL(b.total_amount)}
                      </span>
                      {renderActions(b)}
                    </div>
                  </CardContent>
                </Card>
              ))}
            </div>
          </>
        )}
      </CardContent>
    </Card>
  );
}
