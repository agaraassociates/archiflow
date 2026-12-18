"use client";
import { useState, useEffect } from "react";
import { getAllClients, setStoreClients, getOfflineSeedClients } from "@/lib/store/client-store";
import { getClients, isNetworkError } from "@/lib/api";
import { FormField } from "@/components/molecules/form-field";
import { Input } from "@/components/common/Input";
import { Select } from "@/components/common/Select";
import "@/assets/styles/components/ClientPicker.scss";

export function ClientPicker({
  mode,
  clientId,
  newClientName,
  onModeChange,
  onClientIdChange,
  onNewClientNameChange,
  onClientSelect,
  className,
}) {
  const [clients, setClients] = useState(() => getAllClients());

  useEffect(() => {
    let cancelled = false;
    getClients()
      .then((data) => {
        if (cancelled) return;
        const list = Array.isArray(data) ? data : data?.data ?? [];
        if (Array.isArray(list)) {
          setClients(list);
          setStoreClients(list);
          if (clientId && onClientSelect) {
            const found = list.find((c) => String(c.id) === String(clientId));
            if (found) onClientSelect(found);
          }
        }
      })
      .catch((err) => {
        if (cancelled) return;
        if (isNetworkError(err)) {
          const fallback = getAllClients();
          if (fallback.length === 0) {
            setClients(getOfflineSeedClients());
          }
        }
      });
    return () => {
      cancelled = true;
    };
  }, [clientId, onClientSelect]);

  const rootClassName = ["client-picker", className].filter(Boolean).join(" ");

  return (
    <FormField label="Client" required className={rootClassName}>
      <div className="client-picker__body">
        <div className="client-picker__mode-toggle">
          <button
            type="button"
            onClick={() => {
              onModeChange("existing");
              if (onClientSelect && clientId) {
                const found = clients.find((c) => String(c.id) === String(clientId));
                onClientSelect(found || null);
              }
            }}
            className={`client-picker__mode-btn${
              mode === "existing" ? " client-picker__mode-btn--active" : ""
            }`}
          >
            Select existing
          </button>
          <button
            type="button"
            onClick={() => {
              onModeChange("new");
              if (onClientSelect) onClientSelect(null);
            }}
            className={`client-picker__mode-btn${
              mode === "new" ? " client-picker__mode-btn--active" : ""
            }`}
          >
            Add new client
          </button>
        </div>

        {mode === "existing" ? (
          clients.length > 0 ? (
            <Select
              value={clientId}
              onChange={(e) => {
                const nextId = e.target.value;
                onClientIdChange(nextId);
                if (onClientSelect) {
                  const found = clients.find((c) => String(c.id) === String(nextId));
                  onClientSelect(found || null);
                }
              }}
            >
              <option value="">Choose a client</option>
              {clients.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.name}
                  {c.company ? ` · ${c.company}` : ""}
                </option>
              ))}
            </Select>
          ) : (
            <p className="client-picker__empty">
              No clients yet. Switch to &quot;Add new client&quot; to enter a
              name.
            </p>
          )
        ) : (
          <Input
            value={newClientName}
            onChange={(e) => onNewClientNameChange(e.target.value)}
            placeholder="Client or company name"
            className="client-picker__input"
          />
        )}
      </div>
    </FormField>
  );
}

export function resolveClientDisplayName(mode, clientId, newClientName) {
  if (mode === "new") return newClientName.trim();
  const client = getAllClients().find((c) => String(c.id) === String(clientId));
  return client?.name ?? "";
}

export function resolveClientObject(clientId) {
  if (!clientId) return null;
  const client = getAllClients().find((c) => String(c.id) === String(clientId));
  return client || null;
}
