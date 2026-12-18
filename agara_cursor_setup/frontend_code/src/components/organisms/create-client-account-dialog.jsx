"use client";

import { useEffect, useId, useState } from "react";
import { AlertTriangle, Eye, EyeOff, KeyRound, Loader2 } from "lucide-react";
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
import { createClientAccountRecord } from "@/services/clientsService";
import "@/assets/styles/components/ClientFormDialog.scss";

export function CreateClientAccountDialog({
  open,
  onOpenChange,
  client,
  onSuccess,
}) {
  const passwordId = useId();
  const emailId = useId();

  const [password, setPassword] = useState("");
  const [email, setEmail] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [fieldErrors, setFieldErrors] = useState({});
  const [generalError, setGeneralError] = useState("");

  useEffect(() => {
    if (open) {
      setPassword("");
      setEmail("");
      setShowPassword(false);
      setFieldErrors({});
      setGeneralError("");
    }
  }, [open]);

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (submitting || !client?.id) return;

    setFieldErrors({});
    setGeneralError("");

    const errors = {};
    if (!password.trim()) {
      errors.password = "Password is required.";
    } else if (password.length < 8) {
      errors.password = "Password must be at least 8 characters.";
    }

    const trimmedEmail = email.trim();
    if (trimmedEmail && !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(trimmedEmail)) {
      errors.email = "Please enter a valid email address.";
    } else if (!trimmedEmail && !client.email) {
      errors.email = "Please provide a login email because client has no default email.";
    }

    if (Object.keys(errors).length > 0) {
      setFieldErrors(errors);
      return;
    }

    const payload = {
      password,
      ...(trimmedEmail ? { email: trimmedEmail } : {}),
    };

    setSubmitting(true);
    try {
      const res = await createClientAccountRecord(client.id, payload);
      toast.success(`Client portal account created for ${client.name}.`);

      // Immediately purge plaintext password from component memory
      setPassword("");
      setEmail("");

      if (onSuccess) {
        onSuccess(res?.client ?? res);
      }
      onOpenChange(false);
    } catch (err) {
      // Purge plaintext password on failure
      setPassword("");

      const apiErrors = err?.errors || {};
      const newFieldErrors = {};

      if (typeof apiErrors === "object") {
        for (const [key, val] of Object.entries(apiErrors)) {
          if (key === "non_field_errors" || key === "detail") {
            setGeneralError(Array.isArray(val) ? val[0] : String(val));
          } else if (key === "client") {
            setGeneralError(Array.isArray(val) ? val[0] : String(val));
          } else {
            newFieldErrors[key] = Array.isArray(val) ? val[0] : String(val);
          }
        }
      }

      setFieldErrors(newFieldErrors);

      const errorMsg =
        apiErrors?.non_field_errors?.[0] ||
        apiErrors?.client?.[0] ||
        apiErrors?.detail ||
        err?.message ||
        "Failed to create client login account.";

      if (!apiErrors?.non_field_errors && !apiErrors?.client) {
        setGeneralError(errorMsg);
      }
      toast.error(errorMsg);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <Dialog
      open={open}
      onOpenChange={(nextOpen) => {
        if (!submitting) {
          onOpenChange(nextOpen);
        }
      }}
    >
      <DialogContent
        className="client-form-dialog__content"
        data-testid="create-client-account-modal"
      >
        <DialogHeader>
          <DialogTitle style={{ display: "flex", alignItems: "center", gap: "0.5rem" }}>
            <KeyRound size={18} />
            Create Client Portal Login
          </DialogTitle>
        </DialogHeader>

        {generalError && (
          <div className="client-form-dialog__general-error" role="alert">
            <AlertTriangle size={16} />
            <span>{generalError}</span>
          </div>
        )}

        <form onSubmit={handleSubmit} className="client-form-dialog__form" noValidate>
          <p style={{ fontSize: "0.875rem", color: "var(--color-muted-foreground, #706a63)", margin: 0 }}>
            Create credentials for <strong>{client?.name}</strong> to sign in to the Client Portal.
          </p>

          <div className="client-form-dialog__field">
            <Label htmlFor={passwordId} className="client-form-dialog__label">
              Password <span className="client-form-dialog__required">*</span>
            </Label>
            <div style={{ position: "relative", display: "flex", alignItems: "center" }}>
              <Input
                id={passwordId}
                name="password"
                type={showPassword ? "text" : "password"}
                value={password}
                onChange={(e) => {
                  setPassword(e.target.value);
                  if (fieldErrors.password) {
                    setFieldErrors((prev) => ({ ...prev, password: undefined }));
                  }
                }}
                placeholder="At least 8 characters"
                className="client-form-dialog__input"
                style={{ paddingRight: "2.5rem" }}
                disabled={submitting}
                data-testid="client-account-password-input"
                autoComplete="new-password"
                autoFocus
              />
              <button
                type="button"
                onClick={() => setShowPassword((prev) => !prev)}
                disabled={submitting}
                style={{
                  position: "absolute",
                  right: "0.75rem",
                  background: "none",
                  border: "none",
                  cursor: "pointer",
                  color: "#706a63",
                  display: "flex",
                  alignItems: "center",
                }}
                aria-label={showPassword ? "Hide password" : "Show password"}
              >
                {showPassword ? <EyeOff size={16} /> : <Eye size={16} />}
              </button>
            </div>
            {fieldErrors.password && (
              <span className="client-form-dialog__error-text">{fieldErrors.password}</span>
            )}
          </div>

          <div className="client-form-dialog__field">
            <Label htmlFor={emailId} className="client-form-dialog__label">
              Login Email <span className="client-form-dialog__optional">(Optional)</span>
            </Label>
            <Input
              id={emailId}
              name="email"
              type="email"
              value={email}
              onChange={(e) => {
                setEmail(e.target.value);
                if (fieldErrors.email) {
                  setFieldErrors((prev) => ({ ...prev, email: undefined }));
                }
              }}
              placeholder={client?.email ? `Defaults to ${client.email}` : "client@example.com"}
              className="client-form-dialog__input"
              disabled={submitting}
              data-testid="client-account-email-input"
              autoComplete="off"
            />
            {fieldErrors.email && (
              <span className="client-form-dialog__error-text">{fieldErrors.email}</span>
            )}
            <span style={{ fontSize: "0.75rem", color: "var(--color-muted-foreground, #706a63)" }}>
              If omitted, the client's registered contact email ({client?.email || "none"}) will be used.
            </span>
          </div>

          <div className="client-form-dialog__actions">
            <Button
              type="button"
              variant="outline"
              size="sm"
              onClick={() => onOpenChange(false)}
              disabled={submitting}
              className="client-form-dialog__btn"
              data-testid="client-account-cancel-btn"
            >
              Cancel
            </Button>
            <Button
              type="submit"
              variant="default"
              size="sm"
              disabled={submitting}
              className="client-form-dialog__btn"
              data-testid="client-account-submit-btn"
            >
              {submitting ? (
                <>
                  <Loader2 className="animate-spin" size={14} />
                  Creating Account...
                </>
              ) : (
                "Create Account"
              )}
            </Button>
          </div>
        </form>
      </DialogContent>
    </Dialog>
  );
}

