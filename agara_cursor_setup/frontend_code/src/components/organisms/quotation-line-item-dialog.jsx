"use client";

import { useEffect, useState } from "react";
import * as Dialog from "@radix-ui/react-dialog";
import { X } from "lucide-react";
import { toast } from "sonner";
import { Button } from "@/components/common/Button";
import { Input } from "@/components/common/Input";
import { Label } from "@/components/common/Label";
import { addLineItemRecord, updateLineItemRecord } from "@/services/quotationsService";
import { getAuthUser, hasPermission } from "@/lib/auth/session";
import { formatCurrency } from "@/lib/utils";
import "@/assets/styles/components/QuotationLineItemDialog.scss";

export function QuotationLineItemDialog({
    open,
    onOpenChange,
    versionId,
    item = null,
    onSaved,
}) {
    const isEdit = Boolean(item?.id);
    const [description, setDescription] = useState("");
    const [quantity, setQuantity] = useState("1");
    const [unit, setUnit] = useState("nos");
    const [rate, setRate] = useState("0");
    const [submitting, setSubmitting] = useState(false);
    const [errors, setErrors] = useState({});

    useEffect(() => {
        if (open) {
            if (item) {
                setDescription(item.description || "");
                setQuantity(String(item.quantity ?? 1));
                setUnit(item.unit || "nos");
                setRate(String(item.rate ?? 0));
            } else {
                setDescription("");
                setQuantity("1");
                setUnit("nos");
                setRate("0");
            }
            setErrors({});
            setSubmitting(false);
        }
    }, [open, item]);

    const numQty = Number(quantity) || 0;
    const numRate = Number(rate) || 0;
    const computedAmount = Math.max(0, numQty * numRate);

    const handleSubmit = async (e) => {
        e.preventDefault();
        const requiredPermission = isEdit ? "quotations.update" : "quotations.create";
        if (!hasPermission(getAuthUser(), requiredPermission)) {
            toast.error("Permission denied", {
                description: isEdit
                    ? "You do not have permission to update quotation line items."
                    : "You do not have permission to add quotation line items.",
            });
            return;
        }
        const descTrimmed = description.trim();
        const newErrors = {};

        if (!descTrimmed) {
            newErrors.description = "Description is required.";
        }
        if (numQty <= 0 || isNaN(numQty)) {
            newErrors.quantity = "Quantity must be greater than 0.";
        }
        if (!unit.trim()) {
            newErrors.unit = "Unit is required.";
        }
        if (numRate < 0 || isNaN(numRate)) {
            newErrors.rate = "Rate must be 0 or greater.";
        }

        if (Object.keys(newErrors).length > 0) {
            setErrors(newErrors);
            const firstErr = Object.values(newErrors)[0];
            toast.error(firstErr);
            return;
        }

        if (!versionId) {
            toast.error("Quotation version not selected.");
            return;
        }

        setSubmitting(true);
        setErrors({});

        try {
            const payload = {
                description: descTrimmed,
                quantity: numQty,
                unit: unit.trim(),
                rate: numRate,
            };

            if (isEdit) {
                await updateLineItemRecord(versionId, item.id, payload);
                toast.success("Line item updated", {
                    description: `Updated ${descTrimmed} (${formatCurrency(computedAmount)})`,
                });
            } else {
                await addLineItemRecord(versionId, payload);
                toast.success("Line item added", {
                    description: `Added ${descTrimmed} (${formatCurrency(computedAmount)})`,
                });
            }

            onOpenChange?.(false);
            onSaved?.();
        } catch (err) {
            const errMsg = err?.message || (isEdit ? "Failed to update line item." : "Failed to add line item.");
            toast.error(errMsg);
            setErrors({ submit: errMsg });
        } finally {
            setSubmitting(false);
        }
    };

    return (
        <Dialog.Root open={open} onOpenChange={onOpenChange}>
            <Dialog.Portal>
                <Dialog.Overlay className="quotation-line-item-dialog__overlay" data-testid="quotation-line-item-overlay" />
                <Dialog.Content className="quotation-line-item-dialog__content" data-testid="quotation-line-item-dialog">
                    <div className="quotation-line-item-dialog__header">
                        <Dialog.Title className="quotation-line-item-dialog__title">
                            {isEdit ? "Edit Line Item" : "Add Line Item"}
                        </Dialog.Title>
                        <Dialog.Description className="quotation-line-item-dialog__description">
                            {isEdit
                                ? "Update the description, quantity, unit, or rate for this item."
                                : "Add a new work or material line item to this quotation revision."}
                        </Dialog.Description>
                        <Dialog.Close asChild>
                            <button
                                type="button"
                                className="quotation-line-item-dialog__close"
                                aria-label="Close"
                                disabled={submitting}
                            >
                                <X size={18} />
                            </button>
                        </Dialog.Close>
                    </div>

                    <form onSubmit={handleSubmit} className="quotation-line-item-dialog__form">
                        <div className="quotation-line-item-dialog__field">
                            <Label htmlFor="line-item-desc">Item Description *</Label>
                            <Input
                                id="line-item-desc"
                                value={description}
                                onChange={(e) => {
                                    setDescription(e.target.value);
                                    if (errors.description) setErrors((prev) => ({ ...prev, description: null }));
                                }}
                                placeholder="e.g. Italian Marble Flooring, Electrical Conduit Fitting..."
                                disabled={submitting}
                                autoFocus
                            />
                            {errors.description && (
                                <p className="quotation-line-item-dialog__error" role="alert">
                                    {errors.description}
                                </p>
                            )}
                        </div>

                        <div className="quotation-line-item-dialog__row">
                            <div className="quotation-line-item-dialog__field">
                                <Label htmlFor="line-item-qty">Quantity *</Label>
                                <Input
                                    id="line-item-qty"
                                    type="number"
                                    step="0.01"
                                    min="0.01"
                                    value={quantity}
                                    onChange={(e) => {
                                        setQuantity(e.target.value);
                                        if (errors.quantity) setErrors((prev) => ({ ...prev, quantity: null }));
                                    }}
                                    disabled={submitting}
                                />
                                {errors.quantity && (
                                    <p className="quotation-line-item-dialog__error" role="alert">
                                        {errors.quantity}
                                    </p>
                                )}
                            </div>

                            <div className="quotation-line-item-dialog__field">
                                <Label htmlFor="line-item-unit">Unit *</Label>
                                <Input
                                    id="line-item-unit"
                                    value={unit}
                                    onChange={(e) => {
                                        setUnit(e.target.value);
                                        if (errors.unit) setErrors((prev) => ({ ...prev, unit: null }));
                                    }}
                                    placeholder="sqft, nos, sqm..."
                                    disabled={submitting}
                                />
                                {errors.unit && (
                                    <p className="quotation-line-item-dialog__error" role="alert">
                                        {errors.unit}
                                    </p>
                                )}
                            </div>

                            <div className="quotation-line-item-dialog__field">
                                <Label htmlFor="line-item-rate">Rate (₹) *</Label>
                                <Input
                                    id="line-item-rate"
                                    type="number"
                                    step="0.01"
                                    min="0"
                                    value={rate}
                                    onChange={(e) => {
                                        setRate(e.target.value);
                                        if (errors.rate) setErrors((prev) => ({ ...prev, rate: null }));
                                    }}
                                    disabled={submitting}
                                />
                                {errors.rate && (
                                    <p className="quotation-line-item-dialog__error" role="alert">
                                        {errors.rate}
                                    </p>
                                )}
                            </div>
                        </div>

                        <div className="quotation-line-item-dialog__preview">
                            <span className="quotation-line-item-dialog__preview-label">Computed Amount:</span>
                            <span className="quotation-line-item-dialog__preview-amount">
                                {formatCurrency(computedAmount)}
                            </span>
                        </div>

                        {errors.submit && (
                            <p className="quotation-line-item-dialog__error" role="alert">
                                {errors.submit}
                            </p>
                        )}

                        <div className="quotation-line-item-dialog__footer">
                            <Button
                                type="button"
                                variant="outline"
                                onClick={() => onOpenChange?.(false)}
                                disabled={submitting}
                            >
                                Cancel
                            </Button>
                            <Button type="submit" disabled={submitting}>
                                {submitting ? "Saving..." : isEdit ? "Save Changes" : "Add Item"}
                            </Button>
                        </div>
                    </form>
                </Dialog.Content>
            </Dialog.Portal>
        </Dialog.Root>
    );
}
