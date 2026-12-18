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
import { createExpense } from "@/services/financeService";
import "@/assets/styles/components/FinanceDialogs.scss";

function getTodayString() {
  return new Date().toISOString().split("T")[0];
}

const EXPENSE_CATEGORIES = [
  { value: "materials", label: "Materials" },
  { value: "labour", label: "Labour & Workforce" },
  { value: "subcontractor", label: "Subcontractor Services" },
  { value: "equipment", label: "Equipment & Machinery" },
  { value: "permits", label: "Permits & Approvals" },
  { value: "utilities", label: "Utilities & Site Services" },
  { value: "travel", label: "Travel & Logistics" },
  { value: "miscellaneous", label: "Miscellaneous" },
];

export function ExpenseCreateDialog({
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
  const [description, setDescription] = useState("");
  const [amount, setAmount] = useState("");
  const [expenseDate, setExpenseDate] = useState(getTodayString);
  const [category, setCategory] = useState("materials");
  const [notes, setNotes] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [fieldErrors, setFieldErrors] = useState({});
  const [generalError, setGeneralError] = useState("");

  useEffect(() => {
    if (!open) {
      setFieldErrors({});
      setGeneralError("");
      setDescription("");
      setAmount("");
      setExpenseDate(getTodayString());
      setCategory("materials");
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
      const msg = "You do not have permission to log expenses.";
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

    if (!description.trim()) {
      setFieldErrors((prev) => ({ ...prev, description: "Description is required." }));
      toast.error("Expense description is required.");
      return;
    }

    const numAmount = Number(amount);
    if (!amount || isNaN(numAmount) || numAmount < 0) {
      setFieldErrors((prev) => ({ ...prev, amount: "Please enter a valid amount (>= 0)." }));
      toast.error("Please enter a valid expense amount.");
      return;
    }

    if (!expenseDate) {
      setFieldErrors((prev) => ({ ...prev, expenseDate: "Expense date is required." }));
      toast.error("Expense date is required.");
      return;
    }

    setSubmitting(true);
    try {
      const payload = {
        description: description.trim(),
        amount: numAmount,
        expenseDate,
        category: category || undefined,
        notes: notes.trim() || undefined,
      };

      const result = await createExpense(targetProjectId, payload);
      toast.success("Expense logged successfully.");
      onOpenChange(false);
      if (onSuccess) {
        onSuccess(result);
      }
    } catch (err) {
      const errors = err?.errors;
      if (errors && typeof errors === "object") {
        const newFieldErrors = {};
        if (errors.description) newFieldErrors.description = Array.isArray(errors.description) ? errors.description[0] : errors.description;
        if (errors.amount) newFieldErrors.amount = Array.isArray(errors.amount) ? errors.amount[0] : errors.amount;
        if (errors.expense_date) newFieldErrors.expenseDate = Array.isArray(errors.expense_date) ? errors.expense_date[0] : errors.expense_date;
        if (errors.category) newFieldErrors.category = Array.isArray(errors.category) ? errors.category[0] : errors.category;
        if (errors.non_field_errors) setGeneralError(Array.isArray(errors.non_field_errors) ? errors.non_field_errors[0] : errors.non_field_errors);
        setFieldErrors(newFieldErrors);
      } else {
        setGeneralError(err?.message || "Failed to log expense.");
      }
      toast.error(err?.message || "Failed to log expense.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="finance-dialog__content" data-testid="expense-create-dialog">
        <DialogHeader>
          <DialogTitle>Log Expense</DialogTitle>
        </DialogHeader>

        {generalError && (
          <div className="finance-dialog__general-error" role="alert">
            {generalError}
          </div>
        )}

        <form onSubmit={handleSubmit} className="finance-dialog__form">
          {!initialProjectId && (
            <div className="finance-dialog__field">
              <Label htmlFor="expense-project">Project *</Label>
              <Select
                id="expense-project"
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

          <div className="finance-dialog__field">
            <Label htmlFor="expense-description">Description *</Label>
            <Input
              id="expense-description"
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="e.g. Cement bags & steel bars delivery"
              maxLength={255}
              required
              disabled={submitting}
            />
            {fieldErrors.description && (
              <span className="finance-dialog__error">{fieldErrors.description}</span>
            )}
          </div>

          <div className="finance-dialog__grid">
            <div className="finance-dialog__field">
              <Label htmlFor="expense-amount">Amount (₹) *</Label>
              <Input
                id="expense-amount"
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
              <Label htmlFor="expense-date">Expense Date *</Label>
              <Input
                id="expense-date"
                type="date"
                value={expenseDate}
                onChange={(e) => setExpenseDate(e.target.value)}
                required
                disabled={submitting}
              />
              {fieldErrors.expenseDate && (
                <span className="finance-dialog__error">{fieldErrors.expenseDate}</span>
              )}
            </div>
          </div>

          <div className="finance-dialog__field">
            <Label htmlFor="expense-category">Category</Label>
            <Select
              id="expense-category"
              value={category}
              onChange={(e) => setCategory(e.target.value)}
              disabled={submitting}
            >
              {EXPENSE_CATEGORIES.map((c) => (
                <option key={c.value} value={c.value}>
                  {c.label}
                </option>
              ))}
            </Select>
            {fieldErrors.category && (
              <span className="finance-dialog__error">{fieldErrors.category}</span>
            )}
          </div>

          <div className="finance-dialog__field">
            <Label htmlFor="expense-notes">Notes</Label>
            <Textarea
              id="expense-notes"
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              placeholder="Vendor name, receipt reference, or extra info..."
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
            <Button type="submit" disabled={submitting} data-testid="submit-expense-btn">
              {submitting ? "Logging..." : "Log Expense"}
            </Button>
          </div>
        </form>
      </DialogContent>
    </Dialog>
  );
}
