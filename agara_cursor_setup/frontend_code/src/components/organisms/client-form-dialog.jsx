"use client";

import { useEffect, useId, useState } from "react";
import { AlertTriangle, Loader2 } from "lucide-react";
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
import { createClientRecord, updateClientRecord } from "@/services/clientsService";
import "@/assets/styles/components/ClientFormDialog.scss";

export const CLIENT_TYPES = [
  { value: "Residential", label: "Residential" },
  { value: "Commercial", label: "Commercial" },
  { value: "Industrial", label: "Industrial" },
  { value: "Institutional", label: "Institutional" },
];

export function ClientFormDialog({
  open,
  onOpenChange,
  mode = "create",
  client = null,
  onSuccess,
}) {
  const isEdit = mode === "edit" || Boolean(client?.id);

  const nameId = useId();
  const companyId = useId();
  const typeId = useId();
  const emailId = useId();
  const phoneId = useId();
  const cityId = useId();
  const gstinId = useId();
  const notesId = useId();
  const createPortalAccountId = useId();
  const portalPasswordId = useId();
  const portalEmailId = useId();

  const [name, setName] = useState("");
  const [company, setCompany] = useState("");
  const [type, setType] = useState("Residential");
  const [email, setEmail] = useState("");
  const [phone, setPhone] = useState("");
  const [city, setCity] = useState("");
  const [gstin, setGstin] = useState("");
  const [notes, setNotes] = useState("");

  // Portal Account creation states (only for create mode)
  const [createPortalAccount, setCreatePortalAccount] = useState(false);
  const [portalPassword, setPortalPassword] = useState("");
  const [portalEmail, setPortalEmail] = useState("");

  const [submitting, setSubmitting] = useState(false);
  const [fieldErrors, setFieldErrors] = useState({});
  const [generalError, setGeneralError] = useState("");

  useEffect(() => {
    if (open) {
      setFieldErrors({});
      setGeneralError("");
      if (isEdit && client) {
        setName(client.name || "");
        setCompany(client.company || "");
        setType(client.type || "Residential");
        setEmail(client.email || "");
        setPhone(client.phone || "");
        setCity(client.city || "");
        setGstin(client.gstin || "");
        setNotes(client.notes || "");
      } else {
        setName("");
        setCompany("");
        setType("Residential");
        setEmail("");
        setPhone("");
        setCity("");
        setGstin("");
        setNotes("");
        setCreatePortalAccount(false);
        setPortalPassword("");
        setPortalEmail("");
      }
    }
  }, [open, isEdit, client]);

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (submitting) return;

    setFieldErrors({});
    setGeneralError("");

    const errors = {};
    const trimmedName = name.trim();
    if (!trimmedName) {
      errors.name = "Client name is required.";
    }

    if (email.trim() && !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email.trim())) {
      errors.email = "Please enter a valid email address.";
    }

    if (!isEdit && createPortalAccount) {
      if (!portalPassword.trim()) {
        errors.portalPassword = "Password is required for client login.";
      } else if (portalPassword.length < 8) {
        errors.portalPassword = "Password must be at least 8 characters.";
      }

      if (portalEmail.trim() && !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(portalEmail.trim())) {
        errors.portalEmail = "Please enter a valid portal login email.";
      } else if (!portalEmail.trim() && !email.trim()) {
        errors.portalEmail = "Please provide either a client email or a portal login email.";
      }
    }

    if (Object.keys(errors).length > 0) {
      setFieldErrors(errors);
      return;
    }

    const payload = {
      name: trimmedName,
      company: company.trim(),
      type: type || "Residential",
      email: email.trim(),
      phone: phone.trim(),
      city: city.trim(),
      gstin: gstin.trim(),
      notes: notes.trim(),
    };

    if (!isEdit && createPortalAccount) {
      payload.account = {
        password: portalPassword,
        ...(portalEmail.trim() ? { email: portalEmail.trim() } : {}),
      };
    }

    setSubmitting(true);
    try {
      let result;
      if (isEdit && client?.id) {
        result = await updateClientRecord(client.id, payload);
        toast.success(`Client "${trimmedName}" updated successfully.`);
      } else {
        result = await createClientRecord(payload);
        toast.success(`Client "${trimmedName}" created successfully.`);
      }

      // Reset sensitive password from memory
      setPortalPassword("");
      setPortalEmail("");
      setCreatePortalAccount(false);

      const savedClient = result?.data ?? result;
      if (onSuccess) {
        onSuccess(savedClient);
      }
      onOpenChange(false);
    } catch (err) {
      // Clear password on error as well
      setPortalPassword("");

      const apiErrors = err?.errors || {};
      const newFieldErrors = {};

      if (typeof apiErrors === "object") {
        for (const [key, val] of Object.entries(apiErrors)) {
          if (key === "non_field_errors") {
            setGeneralError(Array.isArray(val) ? val[0] : String(val));
          } else if (key === "account" && typeof val === "object") {
            if (val.password) {
              newFieldErrors.portalPassword = Array.isArray(val.password) ? val.password[0] : String(val.password);
            }
            if (val.email) {
              newFieldErrors.portalEmail = Array.isArray(val.email) ? val.email[0] : String(val.email);
            }
            if (val.non_field_errors) {
              setGeneralError(Array.isArray(val.non_field_errors) ? val.non_field_errors[0] : String(val.non_field_errors));
            }
          } else {
            newFieldErrors[key] = Array.isArray(val) ? val[0] : String(val);
          }
        }
      }

      setFieldErrors(newFieldErrors);

      const errorMsg =
        apiErrors?.non_field_errors?.[0] ||
        err?.message ||
        (isEdit ? "Failed to update client." : "Failed to create client.");

      if (!apiErrors?.non_field_errors) {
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
        data-testid={isEdit ? "edit-client-dialog" : "create-client-dialog"}
      >
        <DialogHeader>
          <DialogTitle>
            {isEdit ? "Edit Client Details" : "Create New Client"}
          </DialogTitle>
        </DialogHeader>

        {generalError && (
          <div className="client-form-dialog__general-error" role="alert">
            <AlertTriangle size={16} />
            <span>{generalError}</span>
          </div>
        )}

        <form onSubmit={handleSubmit} className="client-form-dialog__form" noValidate>
          <div className="client-form-dialog__grid">
            {/* Name */}
            <div className="client-form-dialog__field">
              <Label htmlFor={nameId} className="client-form-dialog__label">
                Client Name <span className="client-form-dialog__required">*</span>
              </Label>
              <Input
                id={nameId}
                name="name"
                value={name}
                onChange={(e) => {
                  setName(e.target.value);
                  if (fieldErrors.name) {
                    setFieldErrors((prev) => ({ ...prev, name: undefined }));
                  }
                }}
                placeholder="e.g. Kiran Desai"
                className="client-form-dialog__input"
                disabled={submitting}
                data-testid="client-form-name-input"
                autoFocus
              />
              {fieldErrors.name && (
                <span className="client-form-dialog__error-text">{fieldErrors.name}</span>
              )}
            </div>

            {/* Company */}
            <div className="client-form-dialog__field">
              <Label htmlFor={companyId} className="client-form-dialog__label">
                Company / Organization
              </Label>
              <Input
                id={companyId}
                name="company"
                value={company}
                onChange={(e) => setCompany(e.target.value)}
                placeholder="e.g. Apex Tech Ventures"
                className="client-form-dialog__input"
                disabled={submitting}
                data-testid="client-form-company-input"
              />
              {fieldErrors.company && (
                <span className="client-form-dialog__error-text">{fieldErrors.company}</span>
              )}
            </div>

            {/* Client Type */}
            <div className="client-form-dialog__field">
              <Label htmlFor={typeId} className="client-form-dialog__label">
                Client Type
              </Label>
              <Select
                id={typeId}
                name="type"
                value={type}
                onChange={(e) => setType(e.target.value)}
                className="client-form-dialog__select"
                disabled={submitting}
                data-testid="client-form-type-select"
              >
                {CLIENT_TYPES.map((t) => (
                  <option key={t.value} value={t.value}>
                    {t.label}
                  </option>
                ))}
              </Select>
              {fieldErrors.type && (
                <span className="client-form-dialog__error-text">{fieldErrors.type}</span>
              )}
            </div>

            {/* City */}
            <div className="client-form-dialog__field">
              <Label htmlFor={cityId} className="client-form-dialog__label">
                City / Location
              </Label>
              <Input
                id={cityId}
                name="city"
                value={city}
                onChange={(e) => setCity(e.target.value)}
                placeholder="e.g. Bengaluru"
                className="client-form-dialog__input"
                disabled={submitting}
                data-testid="client-form-city-input"
              />
              {fieldErrors.city && (
                <span className="client-form-dialog__error-text">{fieldErrors.city}</span>
              )}
            </div>

            {/* Email */}
            <div className="client-form-dialog__field">
              <Label htmlFor={emailId} className="client-form-dialog__label">
                Email Address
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
                placeholder="e.g. client@example.com"
                className="client-form-dialog__input"
                disabled={submitting}
                data-testid="client-form-email-input"
              />
              {fieldErrors.email && (
                <span className="client-form-dialog__error-text">{fieldErrors.email}</span>
              )}
            </div>

            {/* Phone */}
            <div className="client-form-dialog__field">
              <Label htmlFor={phoneId} className="client-form-dialog__label">
                Phone Number
              </Label>
              <Input
                id={phoneId}
                name="phone"
                type="tel"
                value={phone}
                onChange={(e) => setPhone(e.target.value)}
                placeholder="e.g. +91 98765 43210"
                className="client-form-dialog__input"
                disabled={submitting}
                data-testid="client-form-phone-input"
              />
              {fieldErrors.phone && (
                <span className="client-form-dialog__error-text">{fieldErrors.phone}</span>
              )}
            </div>

            {/* GSTIN */}
            <div className="client-form-dialog__field client-form-dialog__field--full">
              <Label htmlFor={gstinId} className="client-form-dialog__label">
                GSTIN / Tax ID
              </Label>
              <Input
                id={gstinId}
                name="gstin"
                value={gstin}
                onChange={(e) => setGstin(e.target.value)}
                placeholder="e.g. 29ABCDE1234F1Z5"
                className="client-form-dialog__input"
                disabled={submitting}
                data-testid="client-form-gstin-input"
              />
              {fieldErrors.gstin && (
                <span className="client-form-dialog__error-text">{fieldErrors.gstin}</span>
              )}
            </div>

            {/* Notes */}
            <div className="client-form-dialog__field client-form-dialog__field--full">
              <Label htmlFor={notesId} className="client-form-dialog__label">
                Notes & Preferences
              </Label>
              <Textarea
                id={notesId}
                name="notes"
                value={notes}
                onChange={(e) => setNotes(e.target.value)}
                placeholder="Special architectural requirements, design preferences, or billing notes..."
                className="client-form-dialog__textarea"
                disabled={submitting}
                data-testid="client-form-notes-textarea"
                rows={3}
              />
              {fieldErrors.notes && (
                <span className="client-form-dialog__error-text">{fieldErrors.notes}</span>
              )}
            </div>
          </div>

          {/* Client Portal Account section (create mode only) */}
          {!isEdit && (
            <div className="client-form-dialog__portal-section" data-testid="client-portal-section">
              <label htmlFor={createPortalAccountId} className="client-form-dialog__checkbox-row">
                <input
                  id={createPortalAccountId}
                  type="checkbox"
                  checked={createPortalAccount}
                  onChange={(e) => {
                    setCreatePortalAccount(e.target.checked);
                    if (!e.target.checked) {
                      setPortalPassword("");
                      setPortalEmail("");
                      setFieldErrors((prev) => ({
                        ...prev,
                        portalPassword: undefined,
                        portalEmail: undefined,
                      }));
                    }
                  }}
                  disabled={submitting}
                  className="client-form-dialog__checkbox"
                  data-testid="create-portal-account-checkbox"
                />
                <span className="client-form-dialog__checkbox-label">
                  Create Client Portal Login
                </span>
              </label>

              {createPortalAccount && (
                <div className="client-form-dialog__portal-fields">
                  <p className="client-form-dialog__portal-hint">
                    Provision login credentials for this client to access their project portal.
                  </p>

                  <div className="client-form-dialog__grid" style={{ marginTop: "0.5rem" }}>
                    {/* Password */}
                    <div className="client-form-dialog__field">
                      <Label htmlFor={portalPasswordId} className="client-form-dialog__label">
                        Password <span className="client-form-dialog__required">*</span>
                      </Label>
                      <Input
                        id={portalPasswordId}
                        name="portalPassword"
                        type="password"
                        value={portalPassword}
                        onChange={(e) => {
                          setPortalPassword(e.target.value);
                          if (fieldErrors.portalPassword) {
                            setFieldErrors((prev) => ({ ...prev, portalPassword: undefined }));
                          }
                        }}
                        placeholder="At least 8 characters"
                        disabled={submitting}
                        className="client-form-dialog__input"
                        data-testid="portal-password-input"
                        autoComplete="new-password"
                      />
                      {fieldErrors.portalPassword && (
                        <span className="client-form-dialog__error-text">{fieldErrors.portalPassword}</span>
                      )}
                    </div>

                    {/* Portal Email (Optional) */}
                    <div className="client-form-dialog__field">
                      <Label htmlFor={portalEmailId} className="client-form-dialog__label">
                        Login Email <span className="client-form-dialog__optional">(Optional)</span>
                      </Label>
                      <Input
                        id={portalEmailId}
                        name="portalEmail"
                        type="email"
                        value={portalEmail}
                        onChange={(e) => {
                          setPortalEmail(e.target.value);
                          if (fieldErrors.portalEmail) {
                            setFieldErrors((prev) => ({ ...prev, portalEmail: undefined }));
                          }
                        }}
                        placeholder={email.trim() ? `Defaults to ${email.trim()}` : "Defaults to client email"}
                        disabled={submitting}
                        className="client-form-dialog__input"
                        data-testid="portal-email-input"
                        autoComplete="off"
                      />
                      {fieldErrors.portalEmail && (
                        <span className="client-form-dialog__error-text">{fieldErrors.portalEmail}</span>
                      )}
                    </div>
                  </div>
                </div>
              )}
            </div>
          )}

          <div className="client-form-dialog__actions">
            <Button
              type="button"
              variant="outline"
              size="sm"
              onClick={() => onOpenChange(false)}
              disabled={submitting}
              className="client-form-dialog__btn"
              data-testid="client-form-cancel-btn"
            >
              Cancel
            </Button>
            <Button
              type="submit"
              variant="default"
              size="sm"
              disabled={submitting}
              className="client-form-dialog__btn"
              data-testid="client-form-submit-btn"
            >
              {submitting ? (
                <>
                  <Loader2 className="animate-spin" size={14} />
                  {isEdit ? "Saving..." : "Creating..."}
                </>
              ) : isEdit ? (
                "Save Changes"
              ) : (
                "Create Client"
              )}
            </Button>
          </div>
        </form>
      </DialogContent>
    </Dialog>
  );
}
