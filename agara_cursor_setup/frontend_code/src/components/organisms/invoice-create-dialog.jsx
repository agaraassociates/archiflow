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
import { getProjects } from "@/lib/api";
import { getAuthUser, hasPermission, isClientUser } from "@/lib/auth/session";
import { createInvoice } from "@/services/financeService";
import "@/assets/styles/components/FinanceDialogs.scss";

function getTodayString() {
  return new Date().toISOString().split("T")[0];
}

function getDueDateString(daysAhead = 30) {
  const d = new Date();
  d.setDate(d.getDate() + daysAhead);
  return d.toISOString().split("T")[0];
}

export function InvoiceCreateDialog({
  open,
  onOpenChange,
  projectId: initialProjectId,
  projects: initialProjects,
  onSuccess,
}) {
  const authUser = getAuthUser();
  const canCreateFinance = !isClientUser(authUser) && hasPermission(authUser, "finance.create");
  const [liveProjects, setLiveProjects] = useState([]);
  const [selectedProjectId, setSelectedProjectId] = useState(initialProjectId ? String(initialProjectId) : "");
  const [invoiceNumber, setInvoiceNumber] = useState("");
  const [amount, setAmount] = useState("");
  const [issuedDate, setIssuedDate] = useState(getTodayString);
  const [dueDate, setDueDate] = useState(() => getDueDateString(30));
  const [status, setStatus] = useState("pending");
  const [notes, setNotes] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [fieldErrors, setFieldErrors] = useState({});
  const [generalError, setGeneralError] = useState("");

  useEffect(() => {
    if (!open) {
      setFieldErrors({});
      setGeneralError("");
      setInvoiceNumber("");
      setAmount("");
      setIssuedDate(getTodayString());
      setDueDate(getDueDateString(30));
      setStatus("pending");
      setNotes("");
      return;
    }

    if (initialProjectId) {
      setSelectedProjectId(String(initialProjectId));
    }
  }, [open, initialProjectId]);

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

  const handleSubmit = async (e) => {
    e.preventDefault();
    setFieldErrors({});
    setGeneralError("");

    if (!canCreateFinance) {
      const msg = "You do not have permission to create invoices.";
      setGeneralError(msg);
      toast.error(msg);
      return;
    }

    const targetProjectId = initialProjectId || selectedProjectId;
    if (!targetProjectId) {
      setGeneralError("Please select a project.");
      toast.error("Please select a project.");
      return;
    }

    const numAmount = Number(amount);
    if (!amount || isNaN(numAmount) || numAmount < 0) {
      setFieldErrors((prev) => ({ ...prev, amount: "Please enter a valid amount (>= 0)." }));
      toast.error("Please enter a valid invoice amount.");
      return;
    }

    if (!issuedDate) {
      setFieldErrors((prev) => ({ ...prev, issuedDate: "Issued date is required." }));
      toast.error("Issued date is required.");
      return;
    }

    if (!dueDate) {
      setFieldErrors((prev) => ({ ...prev, dueDate: "Due date is required." }));
      toast.error("Due date is required.");
      return;
    }

    if (dueDate < issuedDate) {
      setFieldErrors((prev) => ({ ...prev, dueDate: "Due date cannot be before issued date." }));
      toast.error("Due date cannot be before issued date.");
      return;
    }

    setSubmitting(true);
    try {
      const payload = {
        amount: numAmount,
        issuedDate,
        dueDate,
        status,
        invoiceNumber: invoiceNumber.trim() || undefined,
        notes: notes.trim() || undefined,
      };

      const result = await createInvoice(targetProjectId, payload);
      toast.success("Invoice created successfully.");
      onOpenChange(false);
      if (onSuccess) {
        onSuccess(result);
      }
    } catch (err) {
      const errors = err?.errors;
      if (errors && typeof errors === "object") {
        const newFieldErrors = {};
        if (errors.amount) newFieldErrors.amount = Array.isArray(errors.amount) ? errors.amount[0] : errors.amount;
        if (errors.due_date) newFieldErrors.dueDate = Array.isArray(errors.due_date) ? errors.due_date[0] : errors.due_date;
        if (errors.issued_date) newFieldErrors.issuedDate = Array.isArray(errors.issued_date) ? errors.issued_date[0] : errors.issued_date;
        if (errors.invoice_number) newFieldErrors.invoiceNumber = Array.isArray(errors.invoice_number) ? errors.invoice_number[0] : errors.invoice_number;
        if (errors.status) newFieldErrors.status = Array.isArray(errors.status) ? errors.status[0] : errors.status;
        if (errors.non_field_errors) setGeneralError(Array.isArray(errors.non_field_errors) ? errors.non_field_errors[0] : errors.non_field_errors);
        setFieldErrors(newFieldErrors);
      } else {
        setGeneralError(err?.message || "Failed to create invoice.");
      }
      toast.error(err?.message || "Failed to create invoice.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="finance-dialog__content" data-testid="invoice-create-dialog">
        <DialogHeader>
          <DialogTitle>Create Invoice</DialogTitle>
        </DialogHeader>

        {generalError && (
          <div className="finance-dialog__general-error" role="alert">
            {generalError}
          </div>
        )}

        <form onSubmit={handleSubmit} className="finance-dialog__form">
          {!initialProjectId && (
            <div className="finance-dialog__field">
              <Label htmlFor="invoice-project">Project *</Label>
              <Select
                id="invoice-project"
                value={selectedProjectId}
                onChange={(e) => setSelectedProjectId(e.target.value)}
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

          <div className="finance-dialog__grid">
            <div className="finance-dialog__field">
              <Label htmlFor="invoice-number">Invoice Number</Label>
              <Input
                id="invoice-number"
                value={invoiceNumber}
                onChange={(e) => setInvoiceNumber(e.target.value)}
                placeholder="e.g. INV-2026-001"
                maxLength={64}
                disabled={submitting}
              />
              {fieldErrors.invoiceNumber && (
                <span className="finance-dialog__error">{fieldErrors.invoiceNumber}</span>
              )}
            </div>

            <div className="finance-dialog__field">
              <Label htmlFor="invoice-amount">Amount (₹) *</Label>
              <Input
                id="invoice-amount"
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
          </div>

          <div className="finance-dialog__grid">
            <div className="finance-dialog__field">
              <Label htmlFor="invoice-issued-date">Issued Date *</Label>
              <Input
                id="invoice-issued-date"
                type="date"
                value={issuedDate}
                onChange={(e) => setIssuedDate(e.target.value)}
                required
                disabled={submitting}
              />
              {fieldErrors.issuedDate && (
                <span className="finance-dialog__error">{fieldErrors.issuedDate}</span>
              )}
            </div>

            <div className="finance-dialog__field">
              <Label htmlFor="invoice-due-date">Due Date *</Label>
              <Input
                id="invoice-due-date"
                type="date"
                value={dueDate}
                onChange={(e) => setDueDate(e.target.value)}
                required
                disabled={submitting}
              />
              {fieldErrors.dueDate && (
                <span className="finance-dialog__error">{fieldErrors.dueDate}</span>
              )}
            </div>
          </div>

          <div className="finance-dialog__field">
            <Label htmlFor="invoice-status">Status</Label>
            <Select
              id="invoice-status"
              value={status}
              onChange={(e) => setStatus(e.target.value)}
              disabled={submitting}
            >
              <option value="pending">Pending</option>
              <option value="paid">Paid</option>
              <option value="cancelled">Cancelled</option>
            </Select>
            {fieldErrors.status && (
              <span className="finance-dialog__error">{fieldErrors.status}</span>
            )}
          </div>

          <div className="finance-dialog__field">
            <Label htmlFor="invoice-notes">Notes</Label>
            <Textarea
              id="invoice-notes"
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              placeholder="Additional notes or payment terms..."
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
            <Button type="submit" disabled={submitting} data-testid="submit-invoice-btn">
              {submitting ? "Creating..." : "Create Invoice"}
            </Button>
          </div>
        </form>
      </DialogContent>
    </Dialog>
  );
}
