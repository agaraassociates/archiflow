"use client";
import { useEffect, useState } from "react";
import { toast } from "sonner";
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Button } from "@/components/common/Button";
import { Input } from "@/components/common/Input";
import { Label } from "@/components/common/Label";
import { Select } from "@/components/common/Select";
import { Textarea } from "@/components/common/Textarea";
import { getProjects, getProjectInvoices } from "@/lib/api";
import { getAuthUser, hasPermission, isClientUser } from "@/lib/auth/session";
import { createPayment } from "@/services/financeService";
import { formatCurrency } from "@/lib/utils";
import "@/assets/styles/components/FinanceDialogs.scss";

function getTodayString() {
  return new Date().toISOString().split("T")[0];
}

export function PaymentCreateDialog({
  open,
  onOpenChange,
  projectId: initialProjectId,
  projects: initialProjects,
  invoiceId: initialInvoiceId,
  invoices: initialInvoices,
  defaultAmount,
  onSuccess,
}) {
  const authUser = getAuthUser();
  const canCreateFinance = !isClientUser(authUser) && hasPermission(authUser, "finance.create");
  const [liveProjects, setLiveProjects] = useState([]);
  const [selectedProjectId, setSelectedProjectId] = useState(initialProjectId ? String(initialProjectId) : "");
  const [projectInvoices, setProjectInvoices] = useState([]);
  const [selectedInvoiceId, setSelectedInvoiceId] = useState(initialInvoiceId ? String(initialInvoiceId) : "");
  const [amount, setAmount] = useState(defaultAmount ? String(defaultAmount) : "");
  const [paymentDate, setPaymentDate] = useState(getTodayString);
  const [reference, setReference] = useState("");
  const [notes, setNotes] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [fieldErrors, setFieldErrors] = useState({});
  const [generalError, setGeneralError] = useState("");

  useEffect(() => {
    if (!open) {
      setFieldErrors({});
      setGeneralError("");
      setSelectedInvoiceId(initialInvoiceId ? String(initialInvoiceId) : "");
      setAmount(defaultAmount ? String(defaultAmount) : "");
      setPaymentDate(getTodayString());
      setReference("");
      setNotes("");
      return;
    }

    if (initialProjectId) {
      setSelectedProjectId(String(initialProjectId));
    }
    if (initialInvoiceId) {
      setSelectedInvoiceId(String(initialInvoiceId));
    }
    if (defaultAmount) {
      setAmount(String(defaultAmount));
    }
  }, [open, initialProjectId, initialInvoiceId, defaultAmount]);

  useEffect(() => {
    if (!open || initialProjectId || !canCreateFinance) return;

    if (initialProjects && initialProjects.length > 0) {
      setLiveProjects(initialProjects);
      if (!selectedProjectId) {
        setSelectedProjectId(String(initialProjects[0].id));
      }
      return;
    }

    let active = true;
    getProjects()
      .then((res) => {
        const list = Array.isArray(res) ? res : res?.data ?? res?.results ?? [];
        if (active && list.length > 0) {
          setLiveProjects(list);
          if (!selectedProjectId) {
            setSelectedProjectId(String(list[0].id));
          }
        }
      })
      .catch(() => {});

    return () => {
      active = false;
    };
  }, [open, initialProjectId, initialProjects, selectedProjectId, canCreateFinance]);

  const projects = initialProjects?.length ? initialProjects : liveProjects;
  const currentProjectId = initialProjectId || selectedProjectId;

  useEffect(() => {
    if (!open || !currentProjectId || !canCreateFinance) {
      setProjectInvoices([]);
      return;
    }

    if (initialInvoices && initialInvoices.length > 0) {
      const filtered = initialInvoices.filter(
        (inv) => String(inv.projectId) === String(currentProjectId)
      );
      setProjectInvoices(filtered);
      return;
    }

    let active = true;
    getProjectInvoices(currentProjectId)
      .then((res) => {
        if (!active) return;
        const list = Array.isArray(res) ? res : res?.data ?? res?.results ?? [];
        setProjectInvoices(list);
      })
      .catch(() => {
        if (active) setProjectInvoices([]);
      });

    return () => {
      active = false;
    };
  }, [open, currentProjectId, initialInvoices, canCreateFinance]);

  const eligibleInvoices = projectInvoices.filter(
    (inv) => inv.status !== "cancelled" && (inv.status !== "paid" || String(inv.id) === String(selectedInvoiceId))
  );

  const handleInvoiceChange = (invId) => {
    setSelectedInvoiceId(invId);
    if (invId) {
      const inv = projectInvoices.find((i) => String(i.id) === String(invId));
      if (inv && (!amount || Number(amount) === 0)) {
        setAmount(String(inv.amount || ""));
      }
    }
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setFieldErrors({});
    setGeneralError("");

    if (!canCreateFinance) {
      const msg = "You do not have permission to record payments.";
      setGeneralError(msg);
      toast.error(msg);
      return;
    }

    if (!currentProjectId) {
      setGeneralError("Please select a project.");
      toast.error("Please select a project.");
      return;
    }

    const numAmount = Number(amount);
    if (!amount || isNaN(numAmount) || numAmount < 0) {
      setFieldErrors((prev) => ({ ...prev, amount: "Please enter a valid amount (>= 0)." }));
      toast.error("Please enter a valid payment amount.");
      return;
    }

    if (!paymentDate) {
      setFieldErrors((prev) => ({ ...prev, paymentDate: "Payment date is required." }));
      toast.error("Payment date is required.");
      return;
    }

    setSubmitting(true);
    try {
      const payload = {
        amount: numAmount,
        paymentDate,
        invoiceId: selectedInvoiceId ? Number(selectedInvoiceId) : null,
        reference: reference.trim() || undefined,
        notes: notes.trim() || undefined,
      };

      const result = await createPayment(currentProjectId, payload);
      toast.success("Payment recorded successfully.");
      onOpenChange(false);
      if (onSuccess) {
        onSuccess(result);
      }
    } catch (err) {
      const errors = err?.errors;
      if (errors && typeof errors === "object") {
        const newFieldErrors = {};
        if (errors.amount) newFieldErrors.amount = Array.isArray(errors.amount) ? errors.amount[0] : errors.amount;
        if (errors.payment_date) newFieldErrors.paymentDate = Array.isArray(errors.payment_date) ? errors.payment_date[0] : errors.payment_date;
        if (errors.invoice_id) newFieldErrors.invoiceId = Array.isArray(errors.invoice_id) ? errors.invoice_id[0] : errors.invoice_id;
        if (errors.reference) newFieldErrors.reference = Array.isArray(errors.reference) ? errors.reference[0] : errors.reference;
        if (errors.non_field_errors) setGeneralError(Array.isArray(errors.non_field_errors) ? errors.non_field_errors[0] : errors.non_field_errors);
        setFieldErrors(newFieldErrors);
      } else {
        setGeneralError(err?.message || "Failed to record payment.");
      }
      toast.error(err?.message || "Failed to record payment.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="finance-dialog__content" data-testid="payment-create-dialog">
        <DialogHeader>
          <DialogTitle>Record Payment</DialogTitle>
        </DialogHeader>

        {generalError && (
          <div className="finance-dialog__general-error" role="alert">
            {generalError}
          </div>
        )}

        <form onSubmit={handleSubmit} className="finance-dialog__form">
          {!initialProjectId && (
            <div className="finance-dialog__field">
              <Label htmlFor="payment-project">Project *</Label>
              <Select
                id="payment-project"
                value={selectedProjectId}
                onChange={(e) => {
                  setSelectedProjectId(e.target.value);
                  setSelectedInvoiceId("");
                }}
                disabled={submitting}
              >
                {projects.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.name}
                  </option>
                ))}
              </Select>
            </div>
          )}

          <div className="finance-dialog__field">
            <Label htmlFor="payment-invoice">Link to Invoice (Optional)</Label>
            <Select
              id="payment-invoice"
              value={selectedInvoiceId}
              onChange={(e) => handleInvoiceChange(e.target.value)}
              disabled={submitting}
            >
              <option value="">No invoice linked (General payment)</option>
              {eligibleInvoices.map((inv) => (
                <option key={inv.id} value={inv.id}>
                  {inv.invoiceNumber || `Invoice #${inv.id}`} — {formatCurrency(inv.amount)} ({inv.status})
                </option>
              ))}
            </Select>
            {fieldErrors.invoiceId && (
              <span className="finance-dialog__error">{fieldErrors.invoiceId}</span>
            )}
          </div>

          <div className="finance-dialog__grid">
            <div className="finance-dialog__field">
              <Label htmlFor="payment-amount">Amount (₹) *</Label>
              <Input
                id="payment-amount"
                type="number"
                step="0.01"
                min="0"
                value={amount}
                onChange={(e) => setAmount(e.target.value)}
                placeholder="0.00"
                required
                disabled={submitting}
              />
              {fieldErrors.amount && (
                <span className="finance-dialog__error">{fieldErrors.amount}</span>
              )}
            </div>

            <div className="finance-dialog__field">
              <Label htmlFor="payment-date">Payment Date *</Label>
              <Input
                id="payment-date"
                type="date"
                value={paymentDate}
                onChange={(e) => setPaymentDate(e.target.value)}
                required
                disabled={submitting}
              />
              {fieldErrors.paymentDate && (
                <span className="finance-dialog__error">{fieldErrors.paymentDate}</span>
              )}
            </div>
          </div>

          <div className="finance-dialog__field">
            <Label htmlFor="payment-reference">Payment Reference / Transaction ID</Label>
            <Input
              id="payment-reference"
              value={reference}
              onChange={(e) => setReference(e.target.value)}
              placeholder="e.g. UPI/2026/98765432, NEFT-HDFC-001, CHQ #123456"
              maxLength={128}
              disabled={submitting}
            />
            {fieldErrors.reference && (
              <span className="finance-dialog__error">{fieldErrors.reference}</span>
            )}
          </div>

          <div className="finance-dialog__field">
            <Label htmlFor="payment-notes">Notes</Label>
            <Textarea
              id="payment-notes"
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              placeholder="Payer details, bank info, or confirmation notes..."
              rows={3}
              disabled={submitting}
            />
          </div>

          <div className="finance-dialog__actions">
            <Button
              type="button"
              variant="outline"
              onClick={() => onOpenChange(false)}
              disabled={submitting}
            >
              Cancel
            </Button>
            <Button type="submit" disabled={submitting} data-testid="submit-payment-btn">
              {submitting ? "Recording..." : "Record Payment"}
            </Button>
          </div>
        </form>
      </DialogContent>
    </Dialog>
  );
}
