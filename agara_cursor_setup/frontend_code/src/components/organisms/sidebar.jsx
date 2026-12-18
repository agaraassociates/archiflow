"use client";
import { useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { ChevronDown } from "lucide-react";
import { getAuthorizedNavItems, isNavItemActive } from "@/lib/constants";
import { ScrollArea } from "@/components/ui/scroll-area";
import { getAuthUser, clearAuth } from "@/lib/auth/session";
import { logout as logoutApi } from "@/lib/api";
import "@/assets/styles/components/Sidebar.scss";

export function Sidebar() {
  const [expandedItems, setExpandedItems] = useState({});
  const location = useLocation();
  const navigate = useNavigate();
  const authUser = getAuthUser();

  const visibleItems = getAuthorizedNavItems(authUser);
  const groups = [...new Set(visibleItems.map((item) => item.group || "Main"))];

  const toggleExpand = (title) => {
    setExpandedItems((prev) => ({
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
    <aside className="sidebar">
      <ScrollArea className="sidebar__scroll">
        <nav className="sidebar__nav">
          {groups.map((group) => (
            <div key={group}>
              <p className="sidebar__group-label">{group}</p>
              <div className="sidebar__group-items">
                {visibleItems
                  .filter((item) => (item.group || "Main") === group)
                  .map((item) => {
                    const hasSubItems = Boolean(item.subItems && item.subItems.length > 0);
                    const isExpanded = Boolean(expandedItems[item.title]);
                    const isActive = isNavItemActive(item.href, location);

                    return (
                      <div key={item.title} className="sidebar__item-container">
                        {hasSubItems ? (
                          <button
                            type="button"
                            onClick={() => toggleExpand(item.title)}
                            className={`sidebar__link sidebar__link--expandable${
                              isActive ? " sidebar__link--active" : ""
                            }`}
                            aria-expanded={isExpanded}
                          >
                            <div className="sidebar__link-content">
                              <item.icon
                                className="sidebar__link-icon"
                                strokeWidth={1.5}
                              />
                              <span>{item.title}</span>
                            </div>
                            <ChevronDown
                              className={`sidebar__chevron${
                                isExpanded ? " sidebar__chevron--expanded" : ""
                              }`}
                              strokeWidth={1.5}
                            />
                          </button>
                        ) : (
                          <Link
                            to={item.href}
                            className={`sidebar__link${
                              isActive ? " sidebar__link--active" : ""
                            }`}
                          >
                            <item.icon
                              className="sidebar__link-icon"
                              strokeWidth={1.5}
                            />
                            <span>{item.title}</span>
                          </Link>
                        )}

                        {hasSubItems && isExpanded && (
                          <div className="sidebar__subitems">
                            {item.subItems.map((sub) => {
                              if (sub.action === "logout") {
                                return (
                                  <button
                                    key={sub.title}
                                    type="button"
                                    onClick={() => {
                                      void handleLogout();
                                    }}
                                    className="sidebar__sublink"
                                  >
                                    <sub.icon
                                      className="sidebar__sublink-icon"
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
                                  className={`sidebar__sublink${
                                    isSubActive
                                      ? " sidebar__sublink--active"
                                      : ""
                                  }`}
                                >
                                  <sub.icon
                                    className="sidebar__sublink-icon"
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
              </div>
            </div>
          ))}
        </nav>
      </ScrollArea>
    </aside>
  );
}
