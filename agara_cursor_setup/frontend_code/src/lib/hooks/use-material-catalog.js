"use client";
import { useCallback, useEffect, useState } from "react";
import { createMaterialCatalog } from "@/lib/boq/material-mapping";
import { getMaterialCategories } from "@/lib/api";
import { getCompactMaterials } from "@/services/materialsService";

export function useMaterialCatalog({ enabled = true } = {}) {
    const [catalog, setCatalog] = useState(null);
    const [loading, setLoading] = useState(enabled);
    const [error, setError] = useState(null);
    const [reloadToken, setReloadToken] = useState(0);

    const reload = useCallback(() => {
        setReloadToken((n) => n + 1);
    }, []);

    useEffect(() => {
        if (!enabled) {
            setLoading(false);
            setError(null);
            setCatalog(null);
            return () => {};
        }
        let cancelled = false;
        (async () => {
            try {
                setLoading(true);
                setError(null);
                const [materials, categoriesRes] = await Promise.all([
                    getCompactMaterials({ forceRefresh: reloadToken > 0 }),
                    getMaterialCategories().catch(() => ({ items: [] })),
                ]);
                if (!cancelled) {
                    const categories = categoriesRes?.items || categoriesRes?.data || [];
                    setCatalog(createMaterialCatalog(materials, categories));
                }
            } catch (err) {
                if (!cancelled) {
                    setError(err);
                    setCatalog(null);
                }
            } finally {
                if (!cancelled)
                    setLoading(false);
            }
        })();
        return () => {
            cancelled = true;
        };
    }, [enabled, reloadToken]);

    return { catalog, loading, error, reload };
}
