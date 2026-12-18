"use client";
import { useEffect, useState } from "react";
import { Link, useNavigate, useLocation } from "react-router-dom";
import {
  Search,
  Bell,
  CheckSquare,
  Calendar,
  ChevronDown,
  Menu,
} from "lucide-react";
import { Button } from "@/components/common/Button";
import { Avatar, AvatarFallback, AvatarImage } from "@/components/common/Avatar";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { CommandPalette } from "@/components/organisms/command-palette";
import BrandLogo from "@/components/navigation/BrandLogo";
import { DEFAULT_PROJECT_ID } from "@/lib/constants";
import { getInitials } from "@/lib/utils";
import { fetchProjectsSummary, getProjectsSummary } from "@/services/projectsService";
import { getNotificationsSummary } from "@/services/notificationsService";
import {
  clearAuth,
  getAuthUser,
  hasPermission,
  isClientUser,
  isFounder,
} from "@/lib/auth/session";
import { formatUserRole, logout as logoutApi } from "@/lib/api";
import "@/assets/styles/components/AppHeader.scss";

export function AppHeader({ onMenuClick, glass = false }) {
  const navigate = useNavigate();
  const location = useLocation();
  const [commandOpen, setCommandOpen] = useState(false);
  const [projects, setProjects] = useState([]);
  const [notifications, setNotifications] = useState([]);
  const [unreadCount, setUnreadCount] = useState(0);

  const authUser = getAuthUser();
  const isClient = isClientUser(authUser);
  const canViewProjects = Boolean(authUser && (isClient || hasPermission(authUser, "projects.view")));
  const canViewSiteProgress = Boolean(authUser && (isClient || hasPermission(authUser, "site_progress.view")));
  const canViewCalendar = hasPermission(authUser, "calendar.view");

  useEffect(() => {
    let cancelled = false;
    try {
      const summary = getNotificationsSummary();
      setNotifications(summary.data);
      setUnreadCount(summary.meta.unread);
    } catch {
      setNotifications([]);
      setUnreadCount(0);
    }

    if (!canViewProjects) {
      setProjects([]);
      return () => {
        cancelled = true;
      };
    }

    fetchProjectsSummary()
      .then((data) => {
        if (!cancelled && Array.isArray(data)) {
          setProjects(data);
        }
      })
      .catch((err) => {
        if (!cancelled) {
          console.warn("Could not load live projects in AppHeader:", err);
          setProjects(getProjectsSummary());
        }
      });

    return () => {
      cancelled = true;
    };
  }, [canViewProjects]);

  const isSiteProgress = location.pathname.startsWith("/site-progress");
  const isProjectDetail = location.pathname.startsWith("/app/projects/");

  const searchParams = new URLSearchParams(location.search);
  const activeProjectId = isSiteProgress
    ? (searchParams.get("projectId") || searchParams.get("project"))
    : isProjectDetail
    ? (location.pathname.match(/^\/app\/projects\/([^/]+)/)?.[1])
    : null;

  const currentProject =
    (activeProjectId && projects.find((p) => String(p.id) === String(activeProjectId) || String(p.slug) === String(activeProjectId))) ??
    projects.find((p) => p.id === DEFAULT_PROJECT_ID) ??
    projects[0];

  const getProjectHref = (projectId) => {
    if (isSiteProgress) {
      const sp = new URLSearchParams(location.search);
      sp.set("projectId", projectId);
      return `/site-progress?${sp.toString()}`;
    }
    return `/app/projects/${projectId}`;
  };
  const displayName = authUser?.name || authUser?.email || "Account";
  const displayEmail = authUser?.email || "";
  const displayRole = authUser
    ? (isFounder(authUser) && authUser.founderSlot
      ? `Founder #${authUser.founderSlot}`
      : formatUserRole(authUser.rawRole || authUser.role))
    : "";
  const displayAvatar = authUser?.avatar || null;

  async function handleLogout() {
    try {
      await logoutApi();
    }
    catch {
      // Always clear local auth even if the backend logout request fails.
    }
    finally {
      clearAuth();
      navigate("/login", { replace: true });
    }
  }

  return (
    <>
      <header
        className={`app-header${glass ? " app-header--glass" : ""}`}
      >
        <div className="app-header__brand">
          <BrandLogo compact to="/dashboard" />
        </div>

        <Button
          variant="ghost"
          size="icon"
          className="app-header__menu-btn"
          onClick={onMenuClick}
        >
          <Menu className="app-header__action-icon" />
        </Button>

        {/* <button
          type="button"
          onClick={() => setCommandOpen(true)}
          className="app-header__search"
        >
          <Search className="app-header__search-icon" />
          <span className="app-header__search-text">
            Search projects, clients, pages...
          </span>
          <kbd className="app-header__kbd">⌘K</kbd>
        </button> */}

        <div className="app-header__actions">
          {canViewProjects && (
            <DropdownMenu>
              <DropdownMenuTrigger asChild>
                <Button variant="outline" className="app-header__project-btn" data-testid="app-header-project-btn">
                  <span className="app-header__project-name">
                    {currentProject?.name || "Select Project"}
                  </span>
                  <ChevronDown className="app-header__project-chevron" />
                </Button>
              </DropdownMenuTrigger>
              <DropdownMenuContent align="end" className="app-header__project-menu">
                <DropdownMenuLabel>Switch Project</DropdownMenuLabel>
                <DropdownMenuSeparator />
                {projects.map((p) => (
                  <DropdownMenuItem key={p.id} asChild>
                    <Link to={getProjectHref(p.id)} data-testid={`switch-project-${p.id}-link`}>
                      {p.name}
                    </Link>
                  </DropdownMenuItem>
                ))}
              </DropdownMenuContent>
            </DropdownMenu>
          )}

          <DropdownMenu>
            <DropdownMenuTrigger asChild>
              <Button
                variant="ghost"
                size="icon"
                className="app-header__icon-btn"
              >
                <Bell className="app-header__bell-icon" />
                {unreadCount > 0 && (
                  <span className="app-header__badge">{unreadCount}</span>
                )}
              </Button>
            </DropdownMenuTrigger>
            <DropdownMenuContent align="end" className="app-header__notifications-menu">
              <DropdownMenuLabel>Notifications</DropdownMenuLabel>
              <DropdownMenuSeparator />
              {notifications.slice(0, 5).map((n) => (
                <DropdownMenuItem key={n.id} asChild>
                  <Link
                    to={n.href || "#"}
                    className="app-header__notification-link"
                  >
                    <span
                      className={`app-header__notification-title${!n.read
                        ? " app-header__notification-title--unread"
                        : ""
                        }`}
                    >
                      {n.title}
                    </span>
                    <span className="app-header__notification-message">
                      {n.message}
                    </span>
                  </Link>
                </DropdownMenuItem>
              ))}
            </DropdownMenuContent>
          </DropdownMenu>

          {canViewSiteProgress && (
            <Button
              variant="ghost"
              size="icon"
              className="app-header__icon-btn"
              asChild
            >
              <Link to="/site-progress" data-testid="header-site-progress-link">
                <CheckSquare className="app-header__action-icon" />
              </Link>
            </Button>
          )}

          {canViewCalendar && (
            <Button
              variant="ghost"
              size="icon"
              className="app-header__calendar-btn"
              asChild
            >
              <Link to="/calendar" data-testid="header-calendar-link">
                <Calendar className="app-header__action-icon" />
              </Link>
            </Button>
          )}

          <DropdownMenu>
            <DropdownMenuTrigger asChild>
              <Button variant="ghost" className="app-header__avatar-btn" data-testid="header-user-menu-trigger">
                <Avatar className="app-header__avatar">
                  {displayAvatar ? (
                    <AvatarImage
                      src={displayAvatar}
                      alt={displayName}
                      className="app-header__avatar-image"
                    />
                  ) : null}
                  <AvatarFallback className="app-header__avatar-fallback">
                    {getInitials(displayName)}
                  </AvatarFallback>
                </Avatar>
              </Button>
            </DropdownMenuTrigger>
            <DropdownMenuContent align="end">
              <DropdownMenuLabel>
                <div data-testid="header-user-name">{displayName}</div>
                {displayEmail ? (
                  <div className="app-header__user-role" data-testid="header-user-email">{displayEmail}</div>
                ) : null}
                {displayRole ? (
                  <div className="app-header__user-role" data-testid="header-user-role">{displayRole}</div>
                ) : null}
              </DropdownMenuLabel>
              <DropdownMenuSeparator />
              <DropdownMenuItem asChild>
                <Link to="/settings">Settings</Link>
              </DropdownMenuItem>
              <DropdownMenuItem
                onClick={() => {
                  void handleLogout();
                }}
              >
                Logout
              </DropdownMenuItem>
            </DropdownMenuContent>
          </DropdownMenu>
        </div>
      </header>

      {commandOpen && (
        <CommandPalette open={commandOpen} onOpenChange={setCommandOpen} />
      )}
    </>
  );
}
