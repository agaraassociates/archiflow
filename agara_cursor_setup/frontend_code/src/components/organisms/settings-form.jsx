"use client";
import { useEffect, useState } from "react";
import { toast } from "sonner";
import { ApiError, formatUserRole, getMe, getSettings, getUsers, updateSettings } from "@/lib/api";
import { mapCompanySettings } from "@/lib/api/mappers/settings";
import { getAuthUser, hasPermission, isFounder } from "@/lib/auth/session";
import { canViewTeamDirectory } from "@/services/teamService";
import { useNavigate } from "react-router-dom";
import { PageHeader } from "@/components/templates/page-header";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/common/Card";
import { Button } from "@/components/common/Button";
import { Input } from "@/components/common/Input";
import { Label } from "@/components/common/Label";
import { Badge } from "@/components/common/Badge";
import { Avatar, AvatarFallback, AvatarImage } from "@/components/common/Avatar";
import { getInitials } from "@/lib/utils";
import { ArrowRight, MessageCircle } from "lucide-react";
import "@/assets/styles/components/SettingsForm.scss";

function formatSettingsError(error) {
    if (error instanceof ApiError && error.errors && typeof error.errors === "object") {
        const messages = Object.values(error.errors)
            .flat()
            .filter(Boolean);
        if (messages.length > 0) {
            return messages.join(" ");
        }
    }

    if (error instanceof ApiError) {
        return error.message;
    }

    return "Unable to save settings.";
}

function getProfileRoleLabel(user) {
    if (!user) return "";
    if (isFounder(user) && user.founderSlot) {
        return `Founder #${user.founderSlot}`;
    }
    return formatUserRole(user.rawRole || user.role);
}

export function SettingsForm({ hideHeader = false, onNavigateTab }) {
    const sessionUser = getAuthUser();
    const [currentUser, setCurrentUser] = useState(sessionUser);
    const [profileName, setProfileName] = useState(sessionUser?.name ?? sessionUser?.email ?? "Account");
    const [displayStudioName, setDisplayStudioName] = useState("");
    const [studioName, setStudioName] = useState("");
    const [email, setEmail] = useState("");
    const [phone, setPhone] = useState("");
    const [loadingSettings, setLoadingSettings] = useState(true);
    const [loadError, setLoadError] = useState(null);
    const [saving, setSaving] = useState(false);
    const [saveError, setSaveError] = useState(null);
    const navigate = useNavigate();
    const [team, setTeam] = useState([]);
    const [loadingTeam, setLoadingTeam] = useState(true);

    const canUpdateSettings = hasPermission(currentUser, "settings.update");
    const canViewTeam = canViewTeamDirectory(currentUser);

    useEffect(() => {
        let cancelled = false;

        async function loadSettings() {
            setLoadingSettings(true);
            setLoadError(null);

            try {
                const settings = await getSettings();

                if (cancelled) {
                    return;
                }

                const mapped = mapCompanySettings(settings);
                if (mapped) {
                    setStudioName(mapped.studioName);
                    setEmail(mapped.email);
                    setPhone(mapped.phone);
                    if (mapped.studioName) {
                        setDisplayStudioName(mapped.studioName);
                    }
                }
            }
            catch (error) {
                if (!cancelled) {
                    setLoadError(formatSettingsError(error));
                }
            }
            finally {
                if (!cancelled) {
                    setLoadingSettings(false);
                }
            }
        }

        void getMe()
            .then((me) => {
                if (!cancelled && me) {
                    setCurrentUser(me);
                    setProfileName(me.name || me.email || "Account");
                }
            })
            .catch(() => {
                // Keep session user fallback from initial state.
            });

        loadSettings();

        if (canViewTeam) {
            getUsers({ studioOnly: true })
                .then((members) => {
                    if (!cancelled && Array.isArray(members)) {
                        setTeam(members);
                    }
                })
                .catch(() => {
                    // Keep default state on error
                })
                .finally(() => {
                    if (!cancelled) {
                        setLoadingTeam(false);
                    }
                });
        } else {
            setTeam([]);
            setLoadingTeam(false);
        }

        return () => {
            cancelled = true;
        };
    }, [canViewTeam]);

    const handleSave = async () => {
        if (!canUpdateSettings) {
            setSaveError("You do not have permission to update studio settings.");
            return;
        }

        const trimmedStudioName = studioName.trim();

        if (!trimmedStudioName) {
            setSaveError("Studio Name cannot be empty.");
            toast.error("Studio Name cannot be empty.");
            return;
        }

        setSaving(true);
        setSaveError(null);

        try {
            const settings = await updateSettings({
                studioName: trimmedStudioName,
                email,
                phone,
            });
            const mapped = mapCompanySettings(settings);

            if (mapped) {
                setStudioName(mapped.studioName);
                setEmail(mapped.email);
                setPhone(mapped.phone);
                if (mapped.studioName) {
                    setDisplayStudioName(mapped.studioName);
                }
            }

            toast.success("Settings saved");
        }
        catch (error) {
            const message = formatSettingsError(error);
            setSaveError(message);
            toast.error(message);
        }
        finally {
            setSaving(false);
        }
    };

    const handleTeamNavigate = () => {
        if (onNavigateTab) {
            onNavigateTab("team");
        } else {
            navigate("/settings?tab=team");
        }
    };

    const profileRoleLabel = getProfileRoleLabel(currentUser);
    const profileAvatar = currentUser?.avatar || null;

    return (<div className="settings-form">
      {!hideHeader && (
        <PageHeader title="Settings" description="Manage your studio profile and preferences"/>
      )}

      <Card>
        <CardHeader><CardTitle>Your Profile</CardTitle></CardHeader>
        <CardContent className="settings-form__profile-content">
          <Avatar className="settings-form__profile-avatar">
            {profileAvatar ? <AvatarImage src={profileAvatar} alt={profileName}/> : null}
            <AvatarFallback>{getInitials(profileName)}</AvatarFallback>
          </Avatar>
          <div>
            <p className="settings-form__profile-name" data-testid="settings-profile-name">{profileName}</p>
            {profileRoleLabel ? (
              <p className="settings-form__profile-role" data-testid="settings-profile-role">{profileRoleLabel}</p>
            ) : null}
            {displayStudioName ? (
              <p className="settings-form__profile-role">{displayStudioName}</p>
            ) : null}
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader><CardTitle>Studio Profile</CardTitle></CardHeader>
        <CardContent className="settings-form__studio-content">
          {loadingSettings ? (<p className="settings-form__profile-role">Loading studio settings...</p>) : null}
          {loadError ? (<p className="settings-form__profile-role">{loadError}</p>) : null}
          <div className="settings-form__field">
            <Label>Studio Name</Label>
            <Input
              value={studioName}
              onChange={(e) => setStudioName(e.target.value)}
              disabled={!canUpdateSettings || loadingSettings || saving}
              data-testid="settings-studio-name-input"
            />
          </div>
          <div className="settings-form__field">
            <Label>Email</Label>
            <Input
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              disabled={!canUpdateSettings || loadingSettings || saving}
              data-testid="settings-studio-email-input"
            />
          </div>
          <div className="settings-form__field">
            <Label>Phone</Label>
            <Input
              value={phone}
              onChange={(e) => setPhone(e.target.value)}
              disabled={!canUpdateSettings || loadingSettings || saving}
              data-testid="settings-studio-phone-input"
            />
          </div>
          {saveError ? (<p className="settings-form__profile-role">{saveError}</p>) : null}
          {canUpdateSettings ? (
            <Button
              onClick={handleSave}
              disabled={loadingSettings || saving || Boolean(loadError)}
              data-testid="settings-save-btn"
            >
              {saving ? "Saving..." : "Save Changes"}
            </Button>
          ) : (
            <p className="settings-form__profile-role" data-testid="settings-readonly-notice">
              Read-only access. Requires the <code>settings.update</code> permission to edit studio settings.
            </p>
          )}
        </CardContent>
      </Card>

      {canViewTeam && (
        <Card>
          <CardHeader className="settings-form__team-header">
            <CardTitle>Team Members ({loadingTeam ? "..." : team.length})</CardTitle>
            <Button
              variant="outline"
              size="sm"
              onClick={handleTeamNavigate}
              className="settings-form__team-manage-btn"
            >
              Manage Team
              <ArrowRight className="settings-form__btn-icon" />
            </Button>
          </CardHeader>
          <CardContent className="settings-form__team-content">
            {team.map((member) => (<div key={member.id} className="settings-form__team-member">
                <Avatar>
                  {member.avatar ? <AvatarImage src={member.avatar} alt={member.name}/> : null}
                  <AvatarFallback className="settings-form__team-avatar-fallback">{getInitials(member.name)}</AvatarFallback>
                </Avatar>
                <div className="settings-form__team-info">
                  <p className="settings-form__team-name">{member.name}</p>
                  <p className="settings-form__team-role">{member.role}</p>
                </div>
                <Badge variant={member.active ? "outline" : "secondary"}>
                  {member.active ? "Active" : "Inactive"}
                </Badge>
              </div>))}
            <Button variant="outline" className="settings-form__invite-btn" onClick={handleTeamNavigate}>
              View Full Studio Roster ({team.length})
            </Button>
          </CardContent>
        </Card>
      )}

      <Card>
        <CardHeader><CardTitle>Integrations</CardTitle></CardHeader>
        <CardContent className="settings-form__integrations">
          <div className="settings-form__integration-row">
            <div className="settings-form__integration-main">
              <MessageCircle className="settings-form__integration-icon"/>
              <div>
                <p className="settings-form__integration-name">WhatsApp Business</p>
                <p className="settings-form__integration-desc">Sync client messages</p>
              </div>
            </div>
            <Button variant="outline" size="sm" onClick={() => toast.info("WhatsApp integration setup started")}>Connect</Button>
          </div>
          <div className="settings-form__integration-row">
            <div>
              <p className="settings-form__integration-name">Tally ERP</p>
              <p className="settings-form__integration-desc">Accounting sync</p>
            </div>
            <Button variant="outline" size="sm" onClick={() => toast.info("Tally connection wizard opened")}>Connect</Button>
          </div>
        </CardContent>
      </Card>

      <Card className="settings-form__billing-card">
        <CardHeader><CardTitle>Billing Plan</CardTitle></CardHeader>
        <CardContent>
          <div className="settings-form__billing-row">
            <div>
              <p className="settings-form__billing-name">Professional Plan</p>
              <p className="settings-form__billing-meta">₹4,999/month · Up to 15 projects</p>
            </div>
            <Badge>Active</Badge>
          </div>
          <Button variant="outline" className="settings-form__billing-btn" onClick={() => toast.info("Subscription portal opened")}>Manage Subscription</Button>
        </CardContent>
      </Card>
    </div>);
}
