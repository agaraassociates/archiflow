"use client";
import { useEffect, useState } from "react";
import { toast } from "sonner";
import { Dialog, DialogContent, DialogHeader, DialogTitle, } from "@/components/ui/dialog";
import { Button } from "@/components/common/Button";
import { Input } from "@/components/common/Input";
import { Label } from "@/components/common/Label";
import { Textarea } from "@/components/common/Textarea";
import { Select } from "@/components/common/Select";
import { MATERIAL_CATEGORIES } from "@/lib/materials/categories";
import {
    addMaterialRecord,
    updateMaterialRecord,
    getMaterialSubcategories,
    validateManualRate,
    SLUG_TO_BACKEND_ID,
} from "@/services/materialsService";
import "@/assets/styles/components/MaterialFormDialog.scss";

export function MaterialFormDialog({ open, onOpenChange, material, onSaved }) {
    const isEdit = Boolean(material);
    const [name, setName] = useState(material?.name ?? "");
    const [sku, setSku] = useState(material?.sku ?? "");
    const [categoryId, setCategoryId] = useState(material?.categoryId ?? "interior");
    const [subcategoryId, setSubcategoryId] = useState(material?.subcategoryId ?? "");
    const [brand, setBrand] = useState(material?.brand ?? "");
    const [supplier, setSupplier] = useState(material?.supplier ?? "");
    const [unit, setUnit] = useState(material?.unit ?? "nos");
    const [currentPrice, setCurrentPrice] = useState(String(material?.currentPrice ?? ""));
    const [gst, setGst] = useState(String(material?.gst ?? "18"));
    const [specification, setSpecification] = useState(material?.specification ?? "");
    const [availability, setAvailability] = useState(material?.availability ?? "in_stock");
    const [dbSubcategories, setDbSubcategories] = useState([]);
    const [submitting, setSubmitting] = useState(false);
    const [submitError, setSubmitError] = useState(null);

    useEffect(() => {
        if (open) {
            setName(material?.name ?? "");
            setSku(material?.sku ?? "");
            setCategoryId(material?.categoryId ?? "interior");
            setSubcategoryId(material?.subcategoryId ?? "");
            setBrand(material?.brand ?? "");
            setSupplier(material?.supplier ?? "");
            setUnit(material?.unit ?? "nos");
            setCurrentPrice(String(material?.currentPrice ?? ""));
            setGst(String(material?.gst ?? "18"));
            setSpecification(material?.specification ?? "");
            setAvailability(material?.availability ?? "in_stock");
            setSubmitError(null);
        }
    }, [open, material]);

    useEffect(() => {
        let active = true;
        const catBackendId = /^\d+$/.test(String(categoryId)) ? categoryId : SLUG_TO_BACKEND_ID[categoryId];
        if (catBackendId) {
            getMaterialSubcategories({ category: catBackendId })
                .then((res) => {
                    if (active && res?.items?.length) {
                        setDbSubcategories(res.items.map((s) => ({ id: s.id, label: s.name })));
                    }
                })
                .catch(() => {});
        }
        return () => { active = false; };
    }, [categoryId]);

    const category = MATERIAL_CATEGORIES.find((c) => c.id === categoryId);
    const subcategories = dbSubcategories.length > 0 ? dbSubcategories : (category?.subcategories ?? []);

    const handleSubmit = async (e) => {
        e.preventDefault();
        setSubmitError(null);
        if (!name.trim() || !subcategoryId) {
            const msg = "Material name and subcategory are required.";
            setSubmitError(msg);
            toast.error(msg);
            return;
        }
        const rateCheck = validateManualRate(currentPrice);
        if (!rateCheck.valid) {
            setSubmitError(rateCheck.error);
            toast.error(rateCheck.error);
            return;
        }
        const payload = {
            name: name.trim(),
            unit: unit.trim() || "nos",
            categoryId,
            subcategoryId,
            brand: brand.trim() || "Generic",
            supplier: supplier.trim() || brand.trim() || "",
            currentPrice: rateCheck.value,
            rate: rateCheck.value,
            specification: specification.trim() || undefined,
            availability,
        };
        setSubmitting(true);
        try {
            let saved;
            if (isEdit && material) {
                saved = await updateMaterialRecord(material.id, payload);
                toast.success("Material updated");
            }
            else {
                saved = await addMaterialRecord(payload);
                toast.success("Material added to library");
            }
            onSaved?.(saved);
            onOpenChange(false);
        } catch (err) {
            const msg = err?.message || (isEdit ? "Failed to update material" : "Failed to add material");
            setSubmitError(msg);
            toast.error(msg);
        } finally {
            setSubmitting(false);
        }
    };
    return (
        <Dialog open={open} onOpenChange={(nextOpen) => { if (!submitting) onOpenChange(nextOpen); }}>
            <DialogContent className="material-form-dialog__content" data-testid="material-form-dialog">
                <DialogHeader>
                    <DialogTitle>{isEdit ? "Edit Material & Price" : "Add Material"}</DialogTitle>
                </DialogHeader>
                <form onSubmit={handleSubmit} noValidate className="material-form-dialog__form">
                    {submitError && (
                        <div role="alert" data-testid="material-form-error" style={{ color: "#b91c1c", fontSize: "0.875rem", marginBottom: "0.75rem" }}>
                            {submitError}
                        </div>
                    )}
                    <div className="material-form-dialog__grid">
                        <div className="material-form-dialog__field material-form-dialog__field--full">
                            <Label>Name</Label>
                            <Input value={name} onChange={(e) => setName(e.target.value)} className="material-form-dialog__input" required />
                        </div>
                        <div className="material-form-dialog__field">
                            <Label>SKU</Label>
                            <Input value={sku} onChange={(e) => setSku(e.target.value)} className="material-form-dialog__input" disabled={isEdit} placeholder={isEdit ? "" : "Auto-generated on save"} />
                        </div>
                        <div className="material-form-dialog__field">
                            <Label>Unit</Label>
                            <Input value={unit} onChange={(e) => setUnit(e.target.value)} className="material-form-dialog__input" />
                        </div>
                        <div className="material-form-dialog__field">
                            <Label>Category</Label>
                            <Select value={categoryId} onChange={(e) => { setCategoryId(e.target.value); setSubcategoryId(""); }} className="material-form-dialog__input">
                                {MATERIAL_CATEGORIES.map((c) => (<option key={c.id} value={c.id}>{c.label}</option>))}
                            </Select>
                        </div>
                        <div className="material-form-dialog__field">
                            <Label>Subcategory</Label>
                            <Select value={subcategoryId} onChange={(e) => setSubcategoryId(e.target.value)} className="material-form-dialog__input">
                                <option value="">Select...</option>
                                {subcategories.map((s) => (<option key={s.id} value={s.id}>{s.label}</option>))}
                            </Select>
                        </div>
                        <div className="material-form-dialog__field">
                            <Label>Brand</Label>
                            <Input value={brand} onChange={(e) => setBrand(e.target.value)} className="material-form-dialog__input" />
                        </div>
                        <div className="material-form-dialog__field">
                            <Label>Supplier</Label>
                            <Input value={supplier} onChange={(e) => setSupplier(e.target.value)} className="material-form-dialog__input" />
                        </div>
                        <div className="material-form-dialog__field">
                            <Label>Price (₹)</Label>
                            <Input
                                type="number"
                                step="0.01"
                                min="0"
                                value={currentPrice}
                                onChange={(e) => setCurrentPrice(e.target.value)}
                                className="material-form-dialog__input"
                                data-testid="material-rate-input"
                                required
                            />
                        </div>
                        <div className="material-form-dialog__field">
                            <Label>GST %</Label>
                            <Input type="number" value={gst} onChange={(e) => setGst(e.target.value)} className="material-form-dialog__input" />
                        </div>
                        <div className="material-form-dialog__field material-form-dialog__field--full">
                            <Label>Availability</Label>
                            <Select value={availability} onChange={(e) => setAvailability(e.target.value)} className="material-form-dialog__input">
                                {["in_stock", "low_stock", "out_of_stock", "made_to_order"].map((a) => (<option key={a} value={a}>{a.replace(/_/g, " ")}</option>))}
                            </Select>
                        </div>
                        <div className="material-form-dialog__field material-form-dialog__field--full">
                            <Label>Specification</Label>
                            <Textarea value={specification} onChange={(e) => setSpecification(e.target.value)} rows={2} className="material-form-dialog__textarea" />
                        </div>
                    </div>
                    <div className="material-form-dialog__actions">
                        <Button type="button" variant="outline" className="material-form-dialog__btn" onClick={() => onOpenChange(false)} disabled={submitting}>Cancel</Button>
                        <Button type="submit" className="material-form-dialog__btn" disabled={submitting} data-testid="material-form-submit-btn">
                            {submitting ? "Saving..." : (isEdit ? "Save" : "Add Material")}
                        </Button>
                    </div>
                </form>
            </DialogContent>
        </Dialog>
    );
}
