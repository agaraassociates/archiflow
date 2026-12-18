"use client";
import { useState } from "react";
import { Button } from "@/components/common/Button";
import { Plus } from "lucide-react";
import { QuotationCreateDialog } from "@/components/organisms/quotation-create-dialog";
import { getAuthUser, hasPermission } from "@/lib/auth/session";
import "@/assets/styles/components/QuotationsHeaderActions.scss";

export function QuotationsHeaderActions({ clientId }) {
    const [open, setOpen] = useState(false);
    const authUser = getAuthUser();
    if (!hasPermission(authUser, "quotations.create")) {
        return null;
    }

    return (
        <>
            <Button data-testid="new-quotation-btn" onClick={() => setOpen(true)}>
                <Plus className="quotations-header-actions__icon" /> New Quotation
            </Button>
            <QuotationCreateDialog open={open} onOpenChange={setOpen} clientId={clientId} />
        </>
    );
}
