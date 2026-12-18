"use client";
import { useCallback, useEffect, useMemo, useState } from "react";
import { DEFAULT_MATERIAL_FILTERS } from "@/lib/materials/default-filters";
import {
    getMaterialMeta,
    getMaterialsPage,
    getDeletedMaterialsPage,
    toggleMaterialFavoriteRecord,
} from "@/services/materialsService";

export function useMaterialMeta(refreshTrigger = 0, enabled = true) {
    const [meta, setMeta] = useState(null);
    const [loading, setLoading] = useState(Boolean(enabled));
    useEffect(() => {
        if (!enabled) {
            setMeta(null);
            setLoading(false);
            return () => {};
        }
        let cancelled = false;
        (async () => {
            try {
                const data = await getMaterialMeta();
                if (!cancelled)
                    setMeta(data);
            }
            finally {
                if (!cancelled)
                    setLoading(false);
            }
        })();
        return () => {
            cancelled = true;
        };
    }, [refreshTrigger, enabled]);
    return { meta, loading };
}

export function useMaterialsPage(filters, page, limit = 50, refreshTrigger = 0, enabled = true) {
    const [result, setResult] = useState(null);
    const [loading, setLoading] = useState(Boolean(enabled));
    const [error, setError] = useState(null);
    const filterKey = useMemo(() => JSON.stringify({ filters, page, limit, refreshTrigger }), [filters, page, limit, refreshTrigger]);
    useEffect(() => {
        if (!enabled) {
            setResult(null);
            setError(null);
            setLoading(false);
            return () => {};
        }
        let cancelled = false;
        setLoading(true);
        setError(null);
        (async () => {
            try {
                const data = await getMaterialsPage(filters, page, limit);
                if (!cancelled) {
                    setResult({ materials: data.materials, meta: data.meta });
                }
            }
            catch (e) {
                if (!cancelled)
                    setError(e instanceof Error ? e.message : "Failed to load materials");
            }
            finally {
                if (!cancelled)
                    setLoading(false);
            }
        })();
        return () => {
            cancelled = true;
        };
    }, [filterKey, filters, page, limit, refreshTrigger, enabled]);
    const toggleFavorite = useCallback(async (id) => {
        const updated = await toggleMaterialFavoriteRecord(id);
        if (!updated)
            return;
        setResult((prev) => prev
            ? {
                ...prev,
                materials: prev.materials.map((material) => (material.id === id ? updated : material)),
            }
            : prev);
    }, []);
    return { result, loading, error, toggleFavorite, setResult };
}

export function useDeletedMaterialsPage(filters, page = 1, limit = 50, refreshTrigger = 0, enabled = true) {
    const [result, setResult] = useState(null);
    const [loading, setLoading] = useState(Boolean(enabled));
    const [error, setError] = useState(null);
    const filterKey = useMemo(() => JSON.stringify({ filters, page, limit, refreshTrigger }), [filters, page, limit, refreshTrigger]);
    useEffect(() => {
        if (!enabled) {
            setResult(null);
            setError(null);
            setLoading(false);
            return () => {};
        }
        let cancelled = false;
        setLoading(true);
        setError(null);
        (async () => {
            try {
                const data = await getDeletedMaterialsPage(filters, page, limit);
                if (!cancelled) {
                    setResult({ materials: data.materials, meta: data.meta });
                }
            }
            catch (e) {
                if (!cancelled)
                    setError(e instanceof Error ? e.message : "Failed to load recycle bin");
            }
            finally {
                if (!cancelled)
                    setLoading(false);
            }
        })();
        return () => {
            cancelled = true;
        };
    }, [filterKey, filters, page, limit, refreshTrigger, enabled]);
    return { result, loading, error, setResult };
}

export { DEFAULT_MATERIAL_FILTERS };
