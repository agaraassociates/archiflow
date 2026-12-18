"use client";
import { Button } from "@/components/common/Button";
import { Plus } from "lucide-react";
import { Link } from "react-router-dom";
import { getAuthUser, hasPermission } from "@/lib/auth/session";
import "@/assets/styles/components/BoqHeaderActions.scss";

export function BoqHeaderActions({ clientId }) {
    const authUser = getAuthUser();
    if (!hasPermission(authUser, "boq.create")) {
        return null;
    }

    return (
        <Button className="boq-header-actions__btn" data-testid="new-boq-takeoff-btn" asChild>
            <Link to={`/boq/new?client=${clientId}`}>
                <Plus className="boq-header-actions__icon" /> New BOQ Takeoff
            </Link>
        </Button>
    );
}
