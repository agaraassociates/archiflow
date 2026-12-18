import { createContext, useCallback, useContext, useEffect, useState } from "react";
import { Navigate, Outlet, useLocation } from "react-router-dom";
import {
    AUTH_EXPIRED_EVENT,
    clearAuth,
    getApiToken,
    getAuthUser,
    hasAllPermissions,
    hasAnyPermission,
    isClientUser,
    isDeprecatedCoFounder,
    isFounder,
    isStudioStaff,
    isUserActive,
    sanitizeRedirectPath,
    setAuth,
} from "@/lib/auth/session";
import { getMe, isNetworkError } from "@/lib/api";
import { isClientApprovedRoute } from "@/routes/route-guards";
import "@/assets/styles/components/ProtectedRoute.scss";

const AuthContext = createContext(null);

function isValidAuthenticatedUser(user) {
    if (!user || typeof user !== "object") return false;
    if (!isUserActive(user) || isDeprecatedCoFounder(user)) return false;
    return isStudioStaff(user) || isClientUser(user);
}

export function ProtectedRoute({
    children,
    requireStudioStaff = false,
    requireFounder = false,
    requiredPermissions = null,
    requireAllPermissions = false,
}) {
    const location = useLocation();
    const parentAuth = useContext(AuthContext);
    const isNested = Boolean(parentAuth);

    const [ready, setReady] = useState(() => (isNested ? parentAuth.ready : false));
    const [authenticated, setAuthenticated] = useState(() => (isNested ? parentAuth.authenticated : false));
    const [user, setUser] = useState(() => (isNested ? parentAuth.user : getAuthUser()));
    const [networkBlocked, setNetworkBlocked] = useState(false);

    const verifyAccess = useCallback(async (isActiveRef = { current: true }) => {
        const token = getApiToken();
        if (!token || typeof token !== "string" || !token.trim() || token.trim() === "session-auth") {
            clearAuth();
            if (isActiveRef.current) {
                setNetworkBlocked(false);
                setAuthenticated(false);
                setUser(null);
                setReady(true);
            }
            return;
        }

        try {
            const fetchedUser = await getMe();
            if (!isActiveRef.current) return;

            if (!isValidAuthenticatedUser(fetchedUser)) {
                clearAuth();
                setNetworkBlocked(false);
                setAuthenticated(false);
                setUser(null);
                return;
            }

            setAuth({ token, user: fetchedUser });
            setUser(fetchedUser);
            setAuthenticated(true);
            setNetworkBlocked(false);
        } catch (err) {
            if (!isActiveRef.current) return;

            if (isNetworkError(err)) {
                // Preserve valid stored session across transient network failures.
                const cachedUser = getAuthUser();
                if (isValidAuthenticatedUser(cachedUser)) {
                    setUser(cachedUser);
                    setAuthenticated(true);
                    setNetworkBlocked(false);
                } else {
                    setNetworkBlocked(true);
                    setAuthenticated(false);
                }
            } else {
                clearAuth();
                setNetworkBlocked(false);
                setUser(null);
                setAuthenticated(false);
            }
        } finally {
            if (isActiveRef.current) {
                setReady(true);
            }
        }
    }, []);

    useEffect(() => {
        if (isNested) {
            setReady(parentAuth.ready);
            setAuthenticated(parentAuth.authenticated);
            setUser(parentAuth.user);
            setNetworkBlocked(false);
            return;
        }

        const activeRef = { current: true };
        void verifyAccess(activeRef);

        const handleAuthExpired = () => {
            if (!activeRef.current) return;
            setNetworkBlocked(false);
            setUser(null);
            setAuthenticated(false);
            setReady(true);
        };

        if (typeof window !== "undefined") {
            window.addEventListener(AUTH_EXPIRED_EVENT, handleAuthExpired);
        }

        return () => {
            activeRef.current = false;
            if (typeof window !== "undefined") {
                window.removeEventListener(AUTH_EXPIRED_EVENT, handleAuthExpired);
            }
        };
    }, [isNested, parentAuth, verifyAccess]);

    const effectiveReady = isNested ? parentAuth.ready : ready;
    const effectiveAuthenticated = isNested ? parentAuth.authenticated : authenticated;
    const effectiveUser = isNested ? (parentAuth.user || getAuthUser()) : (user || getAuthUser());

    if (!effectiveReady) {
        return (
            <div className="protected-route">
                <div className="protected-route__spinner" />
            </div>
        );
    }

    if (!isNested && networkBlocked) {
        return (
            <div className="protected-route" role="alert" data-testid="protected-route-network-error">
                <div className="protected-route__notice">
                    <h2>Connection Interrupted</h2>
                    <p>Unable to verify your session due to a temporary network error. Your session has been preserved.</p>
                    <button
                        type="button"
                        className="protected-route__retry-btn"
                        onClick={() => {
                            setReady(false);
                            void verifyAccess();
                        }}
                        data-testid="protected-route-retry-btn"
                    >
                        Retry
                    </button>
                </div>
            </div>
        );
    }

    if (!effectiveAuthenticated) {
        const target = sanitizeRedirectPath(location.pathname + location.search);
        const redirect = encodeURIComponent(target);
        return <Navigate to={`/login?redirect=${redirect}`} replace />;
    }

    if (!isValidAuthenticatedUser(effectiveUser)) {
        return (
            <div className="protected-route" role="alert" data-testid="route-access-denied">
                <div className="protected-route__notice">
                    <h2>Access Denied</h2>
                    <p>Your account role is inactive or unauthorized to access this workspace.</p>
                </div>
            </div>
        );
    }

    if (isClientUser(effectiveUser)) {
        const isRestrictedPath = requireStudioStaff || requireFounder || !isClientApprovedRoute(location.pathname);
        if (isRestrictedPath && location.pathname !== "/dashboard") {
            return <Navigate to="/dashboard" replace />;
        }
    } else if (isStudioStaff(effectiveUser)) {
        if (requireFounder && !isFounder(effectiveUser)) {
            return (
                <div className="protected-route" role="alert" data-testid="route-access-denied">
                    <div className="protected-route__notice">
                        <h2>Founder Access Required</h2>
                        <p>Only Founder accounts are authorized to access this section.</p>
                    </div>
                </div>
            );
        }

        const perms = Array.isArray(requiredPermissions)
            ? requiredPermissions
            : (typeof requiredPermissions === "string" && requiredPermissions ? [requiredPermissions] : []);

        if (perms.length > 0) {
            const allowed = requireAllPermissions
                ? hasAllPermissions(effectiveUser, perms)
                : hasAnyPermission(effectiveUser, perms);
            if (!allowed) {
                return (
                    <div className="protected-route" role="alert" data-testid="route-access-denied">
                        <div className="protected-route__notice">
                            <h2>Permission Required</h2>
                            <p>You do not have permission to view this page.</p>
                        </div>
                    </div>
                );
            }
        }
    }

    const content = children ? <>{children}</> : <Outlet />;

    if (!isNested) {
        return (
            <AuthContext.Provider
                value={{
                    ready: effectiveReady,
                    authenticated: effectiveAuthenticated,
                    user: effectiveUser,
                }}
            >
                {content}
            </AuthContext.Provider>
        );
    }

    return content;
}
