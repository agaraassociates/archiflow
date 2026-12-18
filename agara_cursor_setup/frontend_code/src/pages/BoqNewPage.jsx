import { Suspense, useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { BoqWizardClient } from "@/components/features/lazy-modules";
import { Card, CardContent } from "@/components/common/Card";
import { Button } from "@/components/common/Button";
import { getProjectById } from "@/lib/api";
import { getAuthUser, hasPermission, isClientUser, isStudioStaff } from "@/lib/auth/session";
import "@/assets/styles/pages/BoqNewPage.scss";

function BoqNewContent() {
    const authUser = getAuthUser();
    const canCreateBoq = Boolean(
        isStudioStaff(authUser) &&
        !isClientUser(authUser) &&
        hasPermission(authUser, "boq.create")
    );
    const [searchParams] = useSearchParams();
    const rawClient = searchParams.get("client") ?? "";
    const rawProject = searchParams.get("project") || searchParams.get("projectId") || "";

    const [resolvedClientId, setResolvedClientId] = useState(rawClient);
    const [resolvedProjectId, setResolvedProjectId] = useState(rawProject);
    const [resolving, setResolving] = useState(canCreateBoq && !rawClient && Boolean(rawProject));

    useEffect(() => {
        if (!canCreateBoq) {
            setResolving(false);
            return () => {};
        }
        let active = true;
        if (!rawClient && rawProject) {
            setResolving(true);
            getProjectById(rawProject)
                .then((proj) => {
                    if (!active) return;
                    if (proj?.clientId) {
                        setResolvedClientId(String(proj.clientId));
                    }
                    if (proj?.id) {
                        setResolvedProjectId(String(proj.id));
                    }
                    setResolving(false);
                })
                .catch(() => {
                    if (active) setResolving(false);
                });
        } else {
            setResolvedClientId(rawClient);
            setResolvedProjectId(rawProject);
            setResolving(false);
        }
        return () => {
            active = false;
        };
    }, [canCreateBoq, rawClient, rawProject]);

    if (!canCreateBoq) {
        return (
            <div className="boq-new-page__empty" data-testid="boq-new-access-denied">
                <Card className="boq-new-page__empty-card">
                    <CardContent className="boq-new-page__empty-content">
                        <p className="boq-new-page__empty-title">Access Denied</p>
                        <p className="boq-new-page__empty-text" role="alert">
                            You do not have permission to create a BOQ.
                        </p>
                        <Button className="boq-new-page__empty-btn" asChild>
                            <Link to="/dashboard">Back to Dashboard</Link>
                        </Button>
                    </CardContent>
                </Card>
            </div>
        );
    }

    if (resolving) {
        return <div className="boq-new-page__loading">Resolving project workspace...</div>;
    }

    if (!resolvedClientId && !resolvedProjectId) {
        return (
            <div className="boq-new-page__empty">
                <Card className="boq-new-page__empty-card">
                    <CardContent className="boq-new-page__empty-content">
                        <p className="boq-new-page__empty-title">Select a client first</p>
                        <p className="boq-new-page__empty-text">
                            Open BOQ, pick a client workspace, then start a new takeoff.
                        </p>
                        <Button className="boq-new-page__empty-btn" asChild>
                            <Link to="/boq">Go to BOQ</Link>
                        </Button>
                    </CardContent>
                </Card>
            </div>
        );
    }
    return (
        <Suspense fallback={<div className="boq-new-page__loading">Loading wizard...</div>}>
            <BoqWizardClient clientId={resolvedClientId} initialProjectId={resolvedProjectId} />
        </Suspense>
    );
}

export function BoqNewPage() {
    return (
        <Suspense fallback={<div className="boq-new-page__loading">Loading...</div>}>
            <BoqNewContent />
        </Suspense>
    );
}
