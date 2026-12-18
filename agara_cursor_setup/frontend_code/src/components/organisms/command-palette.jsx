"use client";
import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  CommandDialog,
  CommandEmpty,
  CommandGroup,
  CommandInput,
  CommandItem,
  CommandList,
} from "@/components/ui/command";
import { getAuthorizedNavItems } from "@/lib/constants";
import { getAuthUser, hasPermission, isClientUser } from "@/lib/auth/session";
import { fetchProjectsSummary, getProjectsSummary } from "@/services/projectsService";
import "@/assets/styles/components/CommandPalette.scss";

export function CommandPalette({ open, onOpenChange }) {
  const navigate = useNavigate();
  const [projects, setProjects] = useState([]);
  const authUser = getAuthUser();
  const visibleNavItems = getAuthorizedNavItems(authUser);
  const canSearchProjects = Boolean(
    authUser && (isClientUser(authUser) || hasPermission(authUser, "projects.view")),
  );

  useEffect(() => {
    const down = (e) => {
      if (e.key === "k" && (e.metaKey || e.ctrlKey)) {
        e.preventDefault();
        onOpenChange(!open);
      }
    };
    document.addEventListener("keydown", down);
    return () => document.removeEventListener("keydown", down);
  }, [open, onOpenChange]);

  useEffect(() => {
    if (!open || !canSearchProjects) {
      setProjects([]);
      return;
    }
    let cancelled = false;
    fetchProjectsSummary()
      .then((data) => {
        if (!cancelled && Array.isArray(data)) {
          setProjects(data);
        }
      })
      .catch((err) => {
        if (!cancelled) {
          console.warn("Could not load live projects in CommandPalette:", err);
          setProjects(getProjectsSummary());
        }
      });

    return () => {
      cancelled = true;
    };
  }, [open, canSearchProjects]);

  const run = (href) => {
    onOpenChange(false);
    navigate(href);
  };

  return (
    <CommandDialog open={open} onOpenChange={onOpenChange}>
      <CommandInput placeholder="Search pages and projects..." />
      <CommandList>
        <CommandEmpty>No results found.</CommandEmpty>
        {visibleNavItems.length > 0 && (
          <CommandGroup heading="Pages">
            {visibleNavItems.map((item) => (
              <CommandItem key={`${item.href}-${item.title}`} onSelect={() => run(item.href)}>
                <item.icon className="command-palette__item-icon" />
                {item.title}
              </CommandItem>
            ))}
          </CommandGroup>
        )}
        {canSearchProjects && projects.length > 0 && (
          <CommandGroup heading="Projects">
            {projects.map((project) => (
              <CommandItem
                key={project.id}
                onSelect={() => run(`/app/projects/${project.id}`)}
              >
                {project.name}
              </CommandItem>
            ))}
          </CommandGroup>
        )}
      </CommandList>
    </CommandDialog>
  );
}
