"use client";

import { useEffect, useState } from "react";
import { getMe } from "@/lib/api";
import { getAuthUser, setAuth, getApiToken } from "@/lib/auth/session";
import { getInitials } from "@/lib/utils";
import { Badge } from "@/components/common/Badge";
import { Button } from "@/components/common/Button";
import {
  User,
  Building2,
  Mail,
  Phone,
  MapPin,
  ShieldCheck,
  Info,
  RefreshCw,
  Loader2,
} from "lucide-react";
import "@/assets/styles/components/ClientProfileView.scss";

/**
 * Isolated Client Profile component for Client Portal users.
 * Renders only the authenticated client's own profile attributes.
 * Exposes strictly no studio settings, team rosters, or editable admin inputs.
 */
export function ClientProfileView({ initialUser }) {
  const [user, setUser] = useState(() => initialUser || getAuthUser());
  const [refreshing, setRefreshing] = useState(false);

  useEffect(() => {
    let active = true;

    async function loadFreshProfile() {
      try {
        const fresh = await getMe();
        if (active && fresh) {
          setUser(fresh);
          const token = getApiToken();
          if (token) {
            setAuth({ token, user: fresh });
          }
        }
      } catch {
        // Fall back to existing user state if fetch fails
      }
    }

    void loadFreshProfile();

    return () => {
      active = false;
    };
  }, []);

  async function handleRefresh() {
    setRefreshing(true);
    try {
      const fresh = await getMe();
      if (fresh) {
        setUser(fresh);
        const token = getApiToken();
        if (token) {
          setAuth({ token, user: fresh });
        }
      }
    } catch {
      // Ignored
    } finally {
      setRefreshing(false);
    }
  }

  const client = user?.client || {};
  const clientName = client.name || user?.name || "Client";
  const companyName = client.companyName || client.company || "—";
  const email = user?.email || client.email || "—";
  const phone = client.phone || "—";
  const location = client.city || client.address || "—";
  const isActive = user?.isActive ?? true;

  return (
    <div className="client-profile-view">
      {/* Hero Card */}
      <div className="client-profile-view__hero-card">
        <div className="client-profile-view__hero-content">
          <div className="client-profile-view__hero-left">
            <div className="client-profile-view__avatar" aria-hidden="true">
              {getInitials(clientName)}
            </div>
            <div className="client-profile-view__hero-info">
              <h2 className="client-profile-view__hero-name">{clientName}</h2>
              {companyName !== "—" && (
                <p className="client-profile-view__hero-company">{companyName}</p>
              )}
            </div>
          </div>

          <div className="client-profile-view__hero-badges">
            <Badge variant={isActive ? "success" : "secondary"}>
              {isActive ? "Portal Active" : "Portal Inactive"}
            </Badge>
            <Badge variant="outline">Client Account</Badge>
          </div>
        </div>
      </div>

      {/* Profile Details Card */}
      <div className="client-profile-view__details-card">
        <div className="client-profile-view__details-header">
          <h3 className="client-profile-view__details-title">Account Information</h3>
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={handleRefresh}
            disabled={refreshing}
          >
            {refreshing ? (
              <Loader2 className="w-3.5 h-3.5 animate-spin mr-1.5" />
            ) : (
              <RefreshCw className="w-3.5 h-3.5 mr-1.5" />
            )}
            Refresh
          </Button>
        </div>

        <div className="client-profile-view__grid">
          <div className="client-profile-view__field">
            <span className="client-profile-view__field-label">
              <User className="client-profile-view__field-icon" />
              Client Name
            </span>
            <p className="client-profile-view__field-value">{clientName}</p>
          </div>

          <div className="client-profile-view__field">
            <span className="client-profile-view__field-label">
              <Building2 className="client-profile-view__field-icon" />
              Company Name
            </span>
            <p className="client-profile-view__field-value">{companyName}</p>
          </div>

          <div className="client-profile-view__field">
            <span className="client-profile-view__field-label">
              <Mail className="client-profile-view__field-icon" />
              Login Email
            </span>
            <p className="client-profile-view__field-value">{email}</p>
          </div>

          <div className="client-profile-view__field">
            <span className="client-profile-view__field-label">
              <Phone className="client-profile-view__field-icon" />
              Contact Phone
            </span>
            <p className="client-profile-view__field-value">{phone}</p>
          </div>

          <div className="client-profile-view__field">
            <span className="client-profile-view__field-label">
              <MapPin className="client-profile-view__field-icon" />
              Address / City
            </span>
            <p className="client-profile-view__field-value">{location}</p>
          </div>

          <div className="client-profile-view__field">
            <span className="client-profile-view__field-label">
              <ShieldCheck className="client-profile-view__field-icon" />
              Portal Status
            </span>
            <p className="client-profile-view__field-value">
              {isActive ? "Active (Login Enabled)" : "Inactive"}
            </p>
          </div>
        </div>
      </div>

      {/* Information Notice */}
      <div className="client-profile-view__notice-card">
        <Info className="client-profile-view__notice-icon" />
        <p className="client-profile-view__notice-text">
          <strong>Managed Account:</strong> Your contact information, address, and credentials
          are managed by your studio team. To request updates to your company name, email, or
          phone number, please reach out to your project manager or studio administrator.
        </p>
      </div>
    </div>
  );
}

