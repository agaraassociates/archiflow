"use client";
import { useState } from "react";
import { Link, Outlet, useLocation, useNavigate } from "react-router-dom";
import { ChevronDown, X } from "lucide-react";
import { Sidebar } from "@/components/organisms/sidebar";
import { AppHeader } from "@/components/organisms/app-header";
import { getAuthorizedNavItems, isNavItemActive } from "@/lib/constants";
import { AppLogo } from "@/components/atoms/app-logo";
import { Button } from "@/components/common/Button";
import { getAuthUser, hasPermission, clearAuth } from "@/lib/auth/session";
import { logout as logoutApi } from "@/lib/api";
import "@/assets/styles/layout/DashboardLayout.scss";

export function DashboardLayout() {
  const [mobileOpen, setMobileOpen] = useState(false);
  const [mobileExpandedItems, setMobileExpandedItems] = useState({});
  const location = useLocation();
  const navigate = useNavigate();
  const isDashboard = location.pathname === "/dashboard";

  const authUser = getAuthUser();
  const canCreateProject = hasPermission(authUser, "projects.create");
  const visibleItems = getAuthorizedNavItems(authUser);

  const toggleMobileExpand = (title) => {
    setMobileExpandedItems((prev) => ({
      ...prev,
      [title]: !prev[title],
    }));
  };

  async function handleLogout() {
    try {
      await logoutApi();
    } catch {
      // Always clear local auth even if the backend logout request fails.
    } finally {
      clearAuth();
      navigate("/login", { replace: true });
    }
  }

  return (
    <div
      className={`dashboard-layout${
        isDashboard ? " dashboard-layout--dashboard-bg" : ""
      }`}
    >
      <div className="dashboard-layout__header">
        <AppHeader onMenuClick={() => setMobileOpen(true)} />
      </div>

      {mobileOpen && (
        <div className="dashboard-layout__mobile-overlay">
          <div
            className="dashboard-layout__mobile-backdrop"
            onClick={() => setMobileOpen(false)}
          />
          <aside className="dashboard-layout__mobile-sidebar">
            <div className="dashboard-layout__mobile-header">
              <Link to="/dashboard" onClick={() => setMobileOpen(false)}>
                <AppLogo size="md" showName />
              </Link>
              <Button
                variant="ghost"
                size="icon"
                onClick={() => setMobileOpen(false)}
              >
                <X
                  className="dashboard-layout__mobile-close-icon"
                  strokeWidth={1.5}
                />
              </Button>
            </div>
            <nav className="dashboard-layout__mobile-nav">
              {visibleItems.map((item) => {
                const hasSubItems = Boolean(item.subItems && item.subItems.length > 0);
                const isExpanded = Boolean(mobileExpandedItems[item.title]);
                const isActive = isNavItemActive(item.href, location);

                return (
                  <div
                    key={item.title}
                    className="dashboard-layout__mobile-item-container"
                  >
                    {hasSubItems ? (
                      <button
                        type="button"
                        onClick={() => toggleMobileExpand(item.title)}
                        className={`dashboard-layout__mobile-nav-link dashboard-layout__mobile-nav-link--expandable${
                          isActive
                            ? " dashboard-layout__mobile-nav-link--active"
                            : ""
                        }`}
                        aria-expanded={isExpanded}
                      >
                        <div className="dashboard-layout__mobile-link-content">
                          <item.icon
                            className="dashboard-layout__mobile-nav-icon"
                            strokeWidth={1.5}
                          />
                          <span>{item.title}</span>
                        </div>
                        <ChevronDown
                          className={`dashboard-layout__mobile-chevron${
                            isExpanded
                              ? " dashboard-layout__mobile-chevron--expanded"
                              : ""
                          }`}
                          strokeWidth={1.5}
                        />
                      </button>
                    ) : (
                      <Link
                        to={item.href}
                        onClick={() => setMobileOpen(false)}
                        className={`dashboard-layout__mobile-nav-link${
                          isActive
                            ? " dashboard-layout__mobile-nav-link--active"
                            : ""
                        }`}
                      >
                        <item.icon
                          className="dashboard-layout__mobile-nav-icon"
                          strokeWidth={1.5}
                        />
                        <span>{item.title}</span>
                      </Link>
                    )}

                    {hasSubItems && isExpanded && (
                      <div className="dashboard-layout__mobile-subitems">
                        {item.subItems.map((sub) => {
                          if (sub.action === "logout") {
                            return (
                              <button
                                key={sub.title}
                                type="button"
                                onClick={async () => {
                                  setMobileOpen(false);
                                  await handleLogout();
                                }}
                                className="dashboard-layout__mobile-sublink"
                              >
                                <sub.icon
                                  className="dashboard-layout__mobile-sublink-icon"
                                  strokeWidth={1.5}
                                />
                                <span>{sub.title}</span>
                              </button>
                            );
                          }

                          const isSubActive =
                            location.pathname === sub.href;
                          return (
                            <Link
                              key={sub.title}
                              to={sub.href}
                              onClick={() => setMobileOpen(false)}
                              className={`dashboard-layout__mobile-sublink${
                                isSubActive
                                  ? " dashboard-layout__mobile-sublink--active"
                                  : ""
                              }`}
                            >
                              <sub.icon
                                className="dashboard-layout__mobile-sublink-icon"
                                strokeWidth={1.5}
                              />
                              <span>{sub.title}</span>
                            </Link>
                          );
                        })}
                      </div>
                    )}
                  </div>
                );
              })}
            </nav>
          </aside>
        </div>
      )}

      <div className="dashboard-layout__body">
        <div className="dashboard-layout__sidebar">
          <Sidebar />
        </div>

        <main
          className={`dashboard-layout__content${
            isDashboard ? " dashboard-layout__content--dashboard" : ""
          }`}
        >
          <Outlet />
        </main>
      </div>

      {canCreateProject && (
        <Link to="/app/projects/new" className="dashboard-layout__fab">
          <span className="dashboard-layout__fab-icon">+</span>
        </Link>
      )}
    </div>
  );
}
