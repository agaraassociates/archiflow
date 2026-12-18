"use client";

import { useEffect, useId, useState } from "react";
import { toast } from "sonner";
import { Loader2 } from "lucide-react";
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
import { createClientCommunication } from "@/lib/api";
import { isNetworkError } from "@/lib/api/client";
import "@/assets/styles/components/FinanceDialogs.scss";

export const COMMUNICATION_TYPES = [
  { value: "meeting", label: "Meeting" },
  { value: "call", label: "Phone Call" },
  { value: "whatsapp", label: "WhatsApp" },
  { value: "email", label: "Email" },
];

function getTodayString() {
  return new Date().toISOString().split("T")[0];
}

export function LogCommunicationDialog({
  open,
  onOpenChange,
  clientId,
  clientName,
  onSuccess,
}) {
  const typeId = useId();
  const subjectId = useId();
  const dateId = useId();
  const summaryId = useId();

  const [type, setType] = useState("meeting");
  const [subject, setSubject] = useState("");
  const [date, setDate] = useState(getTodayString);
  const [summary, setSummary] = useState("");

  const [submitting, setSubmitting] = useState(false);
  const [fieldErrors, setFieldErrors] = useState({});
  const [generalError, setGeneralError] = useState("");

  useEffect(() => {
    if (!open) {
      setType("meeting");
      setSubject("");
      setDate(getTodayString());
      setSummary("");
      setFieldErrors({});
      setGeneralError("");
    }
  }, [open]);

  async function handleSubmit(e) {
    e.preventDefault();
    setFieldErrors({});
    setGeneralError("");

    const errors = {};
    if (!subject.trim()) {
      errors.subject = "Subject is required.";
    }
    if (!summary.trim()) {
      errors.summary = "Summary is required.";
    }
    if (!date) {
      errors.date = "Date is required.";
    }
    const validTypes = ["meeting", "call", "whatsapp", "email"];
    if (!validTypes.includes(type.toLowerCase())) {
      errors.type = "Invalid communication type.";
    }

    if (Object.keys(errors).length > 0) {
      setFieldErrors(errors);
      return;
    }

    setSubmitting(true);
    try {
      const newComm = await createClientCommunication(clientId, {
        type: type.toLowerCase(),
        subject: subject.trim(),
        summary: summary.trim(),
        date,
      });
      toast.success("Interaction logged successfully.");
      if (onSuccess) {
        onSuccess(newComm);
      }
      onOpenChange(false);
    } catch (err) {
      if (err?.status === 403) {
        setGeneralError("Access denied: You do not have permission to log communications.");
      } else if (err?.errors && typeof err.errors === "object") {
        const backendErrors = {};
        Object.entries(err.errors).forEach(([field, msgs]) => {
          const msg = Array.isArray(msgs) ? msgs[0] : String(msgs);
          if (field === "non_field_errors") {
            setGeneralError(msg);
          } else {
            backendErrors[field] = msg;
          }
        });
        setFieldErrors(backendErrors);
        if (!generalError && Object.keys(backendErrors).length === 0) {
          setGeneralError(err.message || "Failed to log communication.");
        }
      } else if (isNetworkError(err)) {
        setGeneralError("Network error. Please verify your connection.");
      } else {
        setGeneralError(err?.message || "Failed to save communication.");
      }
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="finance-dialog__content">
        <DialogHeader>
          <DialogTitle>Log Interaction {clientName ? `— ${clientName}` : ""}</DialogTitle>
        </DialogHeader>

        <form onSubmit={handleSubmit} className="finance-dialog__form">
          {generalError && (
            <div className="finance-dialog__general-error" role="alert">
              {generalError}
            </div>
          )}

          <div className="finance-dialog__grid">
            <div className="finance-dialog__field">
              <Label htmlFor={typeId}>Channel / Type *</Label>
              <Select
                id={typeId}
                value={type}
                onChange={(e) => setType(e.target.value)}
                disabled={submitting}
              >
                {COMMUNICATION_TYPES.map((t) => (
                  <option key={t.value} value={t.value}>
                    {t.label}
                  </option>
                ))}
              </Select>
              {fieldErrors.type && (
                <span className="finance-dialog__error">{fieldErrors.type}</span>
              )}
            </div>

            <div className="finance-dialog__field">
              <Label htmlFor={dateId}>Interaction Date *</Label>
              <Input
                id={dateId}
                type="date"
                value={date}
                onChange={(e) => setDate(e.target.value)}
                required
                disabled={submitting}
              />
              {fieldErrors.date && (
                <span className="finance-dialog__error">{fieldErrors.date}</span>
              )}
            </div>
          </div>

          <div className="finance-dialog__field">
            <Label htmlFor={subjectId}>Subject / Topic *</Label>
            <Input
              id={subjectId}
              value={subject}
              onChange={(e) => setSubject(e.target.value)}
              placeholder="e.g. Interior finishes review, budget update..."
              maxLength={255}
              required
              disabled={submitting}
            />
            {fieldErrors.subject && (
              <span className="finance-dialog__error">{fieldErrors.subject}</span>
            )}
          </div>

          <div className="finance-dialog__field">
            <Label htmlFor={summaryId}>Summary & Notes *</Label>
            <Textarea
              id={summaryId}
              value={summary}
              onChange={(e) => setSummary(e.target.value)}
              placeholder="Key discussion points, decisions made, client requests, next actions..."
              rows={4}
              required
              disabled={submitting}
            />
            {fieldErrors.summary && (
              <span className="finance-dialog__error">{fieldErrors.summary}</span>
            )}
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
            <Button type="submit" disabled={submitting}>
              {submitting ? (
                <>
                  <Loader2 className="animate-spin" /> Saving...
                </>
              ) : (
                "Log Interaction"
              )}
            </Button>
          </div>
        </form>
      </DialogContent>
    </Dialog>
  );
}

