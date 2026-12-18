"use client";
import { useCallback, useEffect, useState } from "react";
import { toast } from "sonner";
import {
    Search,
    Plus,
    Upload,
    Download,
    LayoutGrid,
    Table2,
    Truck,
    Tag,
    List,
    ImageIcon,
    SlidersHorizontal,
    GitCompare,
    X,
    Check,
    RotateCcw,
    Trash2,
    AlertTriangle,
    Loader2,
} from "lucide-react";
import { MaterialCategorySidebar } from "@/components/organisms/material-library/material-category-sidebar";
import { MaterialViews } from "@/components/organisms/material-library/material-views";
import { MaterialDetailSheet } from "@/components/organisms/material-library/material-detail-sheet";
import { PageHeader } from "@/components/templates/page-header";
import { Button } from "@/components/common/Button";
import { Input } from "@/components/common/Input";
import { Badge } from "@/components/common/Badge";
import {
    DropdownMenu,
    DropdownMenuContent,
    DropdownMenuItem,
    DropdownMenuLabel,
    DropdownMenuSeparator,
    DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { DEFAULT_MATERIAL_FILTERS } from "@/lib/materials/default-filters";
import { getAuthUser, hasAnyPermission, hasPermission, isClientUser, isFounder, isStudioStaff } from "@/lib/auth/session";
import { getCategoryLabel, getSubcategoryLabel } from "@/lib/materials/categories";
import { cx } from "@/lib/utils";
import { MaterialFormDialog } from "@/components/organisms/material-library/material-form-dialog";
import { MaterialImportDialog } from "@/components/organisms/material-library/material-import-dialog";
import {
    archiveMaterialRecord,
    restoreMaterialRecord,
    permanentDeleteMaterialRecord,
    getDeletedMaterialCategoriesPage,
    restoreMaterialCategoryRecord,
    permanentDeleteMaterialCategoryRecord,
    getDeletedMaterialSubcategoriesPage,
    restoreMaterialSubcategoryRecord,
    permanentDeleteMaterialSubcategoryRecord,
} from "@/services/materialsService";
import {
    useMaterialMeta,
    useMaterialsPage,
    useDeletedMaterialsPage,
} from "@/lib/hooks/use-materials";
import "@/assets/styles/components/MaterialLibrary.scss";

const VIEW_MODES = [
    { id: "category_grid", label: "Categories", icon: LayoutGrid },
    { id: "table", label: "Table", icon: Table2 },
    { id: "vendor", label: "Vendor", icon: Truck },
    { id: "brand", label: "Brand", icon: Tag },
    { id: "price_list", label: "Price List", icon: List },
    { id: "gallery", label: "Gallery", icon: ImageIcon },
];

export function MaterialLibrary() {
    const authUser = getAuthUser();
    const isAllowedStaff = isStudioStaff(authUser) && !isClientUser(authUser);
    const canViewMaterials = isAllowedStaff && hasPermission(authUser, "materials.view");
    const canCreateMaterial = isAllowedStaff && hasPermission(authUser, "materials.create");
    const canUpdateMaterial = isAllowedStaff && hasPermission(authUser, "materials.update");
    const canDeleteMaterial = isAllowedStaff && hasPermission(authUser, "materials.delete");
    const canRestoreMaterial = isAllowedStaff && hasPermission(authUser, "materials.restore");
    const canImportMaterials = isAllowedStaff && hasAnyPermission(authUser, ["materials.create", "materials.update"]);
    const canViewRecycleBin = isAllowedStaff && hasAnyPermission(authUser, ["materials.restore", "materials.delete"]);
    const canPermanentlyDelete = isFounder(authUser);
    const [lifecycleTab, setLifecycleTab] = useState("active");
    const [recycleEntityTab, setRecycleEntityTab] = useState("materials");
    const [filters, setFilters] = useState(DEFAULT_MATERIAL_FILTERS);
    const [page, setPage] = useState(1);
    const [deletedPage, setDeletedPage] = useState(1);
    const [deletedCatPage, setDeletedCatPage] = useState(1);
    const [deletedSubPage, setDeletedSubPage] = useState(1);
    const [deletedCatsState, setDeletedCatsState] = useState({
        items: [],
        total: 0,
        totalPages: 1,
        loading: false,
        error: null,
    });
    const [deletedSubsState, setDeletedSubsState] = useState({
        items: [],
        total: 0,
        totalPages: 1,
        loading: false,
        error: null,
    });
    const [viewMode, setViewMode] = useState("table");
    const [expandedCategories, setExpandedCategories] = useState(new Set(["interior", "civil_construction"]));
    const [selectedMaterial, setSelectedMaterial] = useState(null);
    const [compareIds, setCompareIds] = useState([]);
    const [compareCache, setCompareCache] = useState({});
    const [showCompare, setShowCompare] = useState(false);
    const [addOpen, setAddOpen] = useState(false);
    const [importOpen, setImportOpen] = useState(false);
    const [refreshKey, setRefreshKey] = useState(0);
    const refresh = () => setRefreshKey((v) => v + 1);

    const [archiveConfirmOpen, setArchiveConfirmOpen] = useState(false);
    const [archiveTarget, setArchiveTarget] = useState(null);
    const [archiveError, setArchiveError] = useState(null);
    const [isArchiving, setIsArchiving] = useState(false);

    const [restoreConfirmOpen, setRestoreConfirmOpen] = useState(false);
    const [restoreTarget, setRestoreTarget] = useState(null);
    const [restoreError, setRestoreError] = useState(null);
    const [isRestoring, setIsRestoring] = useState(false);

    const [permanentDeleteConfirmOpen, setPermanentDeleteConfirmOpen] = useState(false);
    const [permanentDeleteTarget, setPermanentDeleteTarget] = useState(null);
    const [permanentDeleteError, setPermanentDeleteError] = useState(null);
    const [isPermanentDeleting, setIsPermanentDeleting] = useState(false);

    const { meta } = useMaterialMeta(refreshKey, canViewMaterials);
    const { result, loading, error: listError, toggleFavorite } = useMaterialsPage(filters, page, 50, refreshKey, canViewMaterials);
    const {
        result: deletedResult,
        loading: deletedLoading,
        error: deletedError,
    } = useDeletedMaterialsPage(filters, deletedPage, 50, refreshKey, canViewMaterials && canViewRecycleBin);

    const deletedMaterials = deletedResult?.materials ?? [];
    const deletedCount = deletedResult?.meta.total ?? deletedMaterials.length;
    const deletedTotalPages = deletedResult?.meta.totalPages ?? 1;

    useEffect(() => {
        if (!canViewMaterials || !canViewRecycleBin || lifecycleTab !== "recycle-bin" || recycleEntityTab !== "categories") {
            return () => {};
        }
        let cancelled = false;
        setDeletedCatsState((prev) => ({ ...prev, loading: true, error: null }));
        getDeletedMaterialCategoriesPage(deletedCatPage)
            .then((data) => {
                if (!cancelled) {
                    setDeletedCatsState({
                        items: data.categories || [],
                        total: data.meta?.total ?? 0,
                        totalPages: data.meta?.totalPages ?? 1,
                        loading: false,
                        error: null,
                    });
                }
            })
            .catch((err) => {
                if (!cancelled) {
                    setDeletedCatsState((prev) => ({
                        ...prev,
                        loading: false,
                        error: err instanceof Error ? err.message : "Failed to load deleted categories.",
                    }));
                }
            });
        return () => {
            cancelled = true;
        };
    }, [canViewMaterials, canViewRecycleBin, lifecycleTab, recycleEntityTab, deletedCatPage, refreshKey]);

    useEffect(() => {
        if (!canViewMaterials || !canViewRecycleBin || lifecycleTab !== "recycle-bin" || recycleEntityTab !== "subcategories") {
            return () => {};
        }
        let cancelled = false;
        setDeletedSubsState((prev) => ({ ...prev, loading: true, error: null }));
        getDeletedMaterialSubcategoriesPage(deletedSubPage)
            .then((data) => {
                if (!cancelled) {
                    setDeletedSubsState({
                        items: data.subcategories || [],
                        total: data.meta?.total ?? 0,
                        totalPages: data.meta?.totalPages ?? 1,
                        loading: false,
                        error: null,
                    });
                }
            })
            .catch((err) => {
                if (!cancelled) {
                    setDeletedSubsState((prev) => ({
                        ...prev,
                        loading: false,
                        error: err instanceof Error ? err.message : "Failed to load deleted subcategories.",
                    }));
                }
            });
        return () => {
            cancelled = true;
        };
    }, [canViewMaterials, canViewRecycleBin, lifecycleTab, recycleEntityTab, deletedSubPage, refreshKey]);

    useEffect(() => {
        setPage(1);
        setDeletedPage(1);
    }, [filters, refreshKey]);
    const stats = meta?.stats ?? { total: 0, inStock: 0, lowStock: 0, favorites: 0, brands: 0, vendors: 0 };
    const brands = meta?.brands ?? [];
    const vendors = meta?.vendors ?? [];
    const filteredMaterials = result?.materials ?? [];
    const totalCount = result?.meta.total ?? 0;
    const totalPages = result?.meta.totalPages ?? 1;
    const updateFilters = useCallback((patch) => {
        setFilters((prev) => ({ ...prev, ...patch }));
    }, []);
    const handleSelectCategory = (categoryId, subcategoryId) => {
        updateFilters({ categoryId, subcategoryId });
        if (subcategoryId)
            setViewMode("table");
    };
    const handleToggleExpand = (categoryId) => {
        setExpandedCategories((prev) => {
            const next = new Set(prev);
            if (next.has(categoryId))
                next.delete(categoryId);
            else
                next.add(categoryId);
            return next;
        });
    };
    const handleToggleFavorite = async (id) => {
        await toggleFavorite(id);
        if (selectedMaterial?.id === id) {
            setSelectedMaterial((prev) => (prev ? { ...prev, isFavorite: !prev.isFavorite } : null));
        }
        refresh();
    };
    const handleToggleCompare = (id) => {
        const material = filteredMaterials.find((m) => m.id === id);
        setCompareIds((prev) => {
            if (prev.includes(id))
                return prev.filter((x) => x !== id);
            if (prev.length >= 4) {
                toast.error("Compare up to 4 materials at a time");
                return prev;
            }
            if (material) {
                setCompareCache((cache) => ({ ...cache, [id]: material }));
            }
            return [...prev, id];
        });
    };
    const compareMaterials = compareIds
        .map((id) => compareCache[id] ?? filteredMaterials.find((m) => m.id === id))
        .filter(Boolean);
    const breadcrumb = filters.categoryId && filters.subcategoryId
        ? `${getCategoryLabel(filters.categoryId)} › ${getSubcategoryLabel(filters.categoryId, filters.subcategoryId)}`
        : filters.categoryId
            ? getCategoryLabel(filters.categoryId)
            : filters.quickFilter === "favorites"
                ? "Favorites"
                : filters.quickFilter === "recent"
                    ? "Recently Used"
                    : filters.quickFilter === "frequent"
                        ? "Frequently Used"
                        : "All Materials";
    const activeFilterCount = filters.brands.length + filters.vendors.length + filters.availability.length + (filters.priceMin != null ? 1 : 0) + (filters.priceMax != null ? 1 : 0);

    const handleConfirmArchive = async () => {
        if (!archiveTarget?.id) return;
        setIsArchiving(true);
        setArchiveError(null);
        try {
            await archiveMaterialRecord(archiveTarget.id);
            setArchiveConfirmOpen(false);
            const targetName = archiveTarget.name;
            setArchiveTarget(null);
            setSelectedMaterial(null);
            refresh();
            toast.success(`"${targetName}" moved to Recycle Bin.`);
        } catch (err) {
            const message = err?.message || "Failed to archive material.";
            setArchiveError(message);
            toast.error(message);
        } finally {
            setIsArchiving(false);
        }
    };

    const handleConfirmRestore = async () => {
        if (!restoreTarget?.id) return;
        setIsRestoring(true);
        setRestoreError(null);
        const targetType = restoreTarget.targetType || "material";
        try {
            if (targetType === "category") {
                await restoreMaterialCategoryRecord(restoreTarget.id);
                if (deletedCatsState.items.length === 1 && deletedCatPage > 1) {
                    setDeletedCatPage((p) => p - 1);
                }
            } else if (targetType === "subcategory") {
                await restoreMaterialSubcategoryRecord(restoreTarget.id);
                if (deletedSubsState.items.length === 1 && deletedSubPage > 1) {
                    setDeletedSubPage((p) => p - 1);
                }
            } else {
                await restoreMaterialRecord(restoreTarget.id);
                if (deletedMaterials.length === 1 && deletedPage > 1) {
                    setDeletedPage((p) => p - 1);
                }
            }
            setRestoreConfirmOpen(false);
            const targetName = restoreTarget.name;
            setRestoreTarget(null);
            refresh();
            toast.success(`"${targetName}" restored.`);
        } catch (err) {
            const message = err?.message || "Failed to restore record.";
            setRestoreError(message);
            toast.error(message);
        } finally {
            setIsRestoring(false);
        }
    };

    const handleConfirmPermanentDelete = async () => {
        if (!permanentDeleteTarget?.id) return;
        setIsPermanentDeleting(true);
        setPermanentDeleteError(null);
        const targetType = permanentDeleteTarget.targetType || "material";
        try {
            if (targetType === "category") {
                await permanentDeleteMaterialCategoryRecord(permanentDeleteTarget.id);
                if (deletedCatsState.items.length === 1 && deletedCatPage > 1) {
                    setDeletedCatPage((p) => p - 1);
                }
            } else if (targetType === "subcategory") {
                await permanentDeleteMaterialSubcategoryRecord(permanentDeleteTarget.id);
                if (deletedSubsState.items.length === 1 && deletedSubPage > 1) {
                    setDeletedSubPage((p) => p - 1);
                }
            } else {
                await permanentDeleteMaterialRecord(permanentDeleteTarget.id);
                if (deletedMaterials.length === 1 && deletedPage > 1) {
                    setDeletedPage((p) => p - 1);
                }
            }
            setPermanentDeleteConfirmOpen(false);
            const targetName = permanentDeleteTarget.name;
            setPermanentDeleteTarget(null);
            refresh();
            toast.success(`"${targetName}" permanently deleted.`);
        } catch (err) {
            const message = err?.message || "Failed to permanently delete record.";
            setPermanentDeleteError(message);
            toast.error(message);
        } finally {
            setIsPermanentDeleting(false);
        }
    };

    const handleFormSaved = (savedMaterial) => {
        if (savedMaterial && selectedMaterial?.id === savedMaterial.id) {
            setSelectedMaterial(savedMaterial);
        }
        refresh();
    };

    if (!canViewMaterials) {
        return (
            <div className="material-library" data-testid="materials-access-denied">
                <PageHeader title="Master Material Library" description="Material catalogue and pricing management" />
                <div role="alert" style={{ padding: "2rem", textAlign: "center" }}>
                    <p>You do not have permission to view materials.</p>
                </div>
            </div>
        );
    }

    return (
        <div className="material-library">
            <PageHeader title="Master Material Library" description="Single source of truth for materials across BOQ, quotations, procurement, and site execution — 1,700+ Agara library items">
                {canImportMaterials && (
                    <Button
                        variant="outline"
                        className="material-library__header-btn"
                        onClick={() => setImportOpen(true)}
                        data-testid="open-material-import-btn"
                    >
                        <Upload className="material-library__header-btn-icon" /> Import Excel
                    </Button>
                )}
                <Button variant="outline" className="material-library__header-btn" onClick={() => toast.success("Export started", { description: `${totalCount} materials exported to CSV` })}>
                    <Download className="material-library__header-btn-icon" /> Export
                </Button>
                {canCreateMaterial && (
                    <Button
                        className="material-library__header-btn"
                        onClick={() => { setSelectedMaterial(null); setAddOpen(true); }}
                        data-testid="open-add-material-btn"
                    >
                        <Plus className="material-library__header-btn-icon" /> Add Material
                    </Button>
                )}
            </PageHeader>

            <div className="material-library__nav-bar">
                <Tabs
                    value={lifecycleTab}
                    onValueChange={(tab) => {
                        setLifecycleTab(tab);
                        if (tab === "recycle-bin") setDeletedPage(1);
                        else setPage(1);
                    }}
                    className="material-library__mode-tabs"
                >
                    <TabsList>
                        <TabsTrigger value="active" data-testid="tab-active-materials">
                            Active Materials
                            <span className="material-library__tab-count">{totalCount}</span>
                        </TabsTrigger>
                        {canViewRecycleBin && (
                            <TabsTrigger value="recycle-bin" data-testid="tab-recycle-bin">
                                <Trash2 size={13} style={{ marginRight: "0.375rem" }} />
                                Recycle Bin
                                {deletedCount > 0 && (
                                    <span className="material-library__tab-count material-library__tab-count--alert">
                                        {deletedCount}
                                    </span>
                                )}
                            </TabsTrigger>
                        )}
                    </TabsList>
                </Tabs>
            </div>

            {lifecycleTab === "active" && (
                <>
                    <div className="material-library__stats">
                        {[
                            { label: "Total Materials", value: stats.total },
                            { label: "In Stock", value: stats.inStock },
                            { label: "Low Stock", value: stats.lowStock },
                            { label: "Favorites", value: stats.favorites },
                            { label: "Brands", value: stats.brands },
                            { label: "Vendors", value: stats.vendors },
                        ].map((s) => (
                            <div key={s.label} className="material-library__stat">
                                <p className="material-library__stat-value">{s.value}</p>
                                <p className="material-library__stat-label">{s.label}</p>
                            </div>
                        ))}
                    </div>

                    <div className="material-library__layout">
                        <div className="material-library__sidebar-wrap">
                            <MaterialCategorySidebar
                                selectedCategoryId={filters.categoryId}
                                selectedSubcategoryId={filters.subcategoryId}
                                expandedCategories={expandedCategories}
                                quickFilter={filters.quickFilter}
                                categoryCounts={meta?.categoryCounts ?? {}}
                                subcategoryCounts={meta?.subcategoryCounts ?? {}}
                                onSelectCategory={handleSelectCategory}
                                onToggleExpand={handleToggleExpand}
                                onQuickFilter={(qf) => updateFilters({ quickFilter: qf, categoryId: null, subcategoryId: null })}
                            />
                        </div>

                        <div className="material-library__main">
                            <div className="material-library__toolbar">
                                <div className="material-library__toolbar-row">
                                    <div className="material-library__search-wrap">
                                        <Search className="material-library__search-icon" />
                                        <Input
                                            placeholder="Search by name, SKU, brand, supplier, specification..."
                                            className="material-library__search-input"
                                            value={filters.search}
                                            onChange={(e) => updateFilters({ search: e.target.value })}
                                        />
                                    </div>
                                    <div className="material-library__actions">
                                        <DropdownMenu>
                                            <DropdownMenuTrigger asChild>
                                                <Button variant="outline" size="sm" className="material-library__filter-btn">
                                                    <SlidersHorizontal className="material-library__filter-icon" /> Filters
                                                    {activeFilterCount > 0 && (
                                                        <Badge className="material-library__filter-badge">{activeFilterCount}</Badge>
                                                    )}
                                                </Button>
                                            </DropdownMenuTrigger>
                                            <DropdownMenuContent align="end" className="material-library__filter-menu">
                                                <DropdownMenuLabel>Availability</DropdownMenuLabel>
                                                {["in_stock", "low_stock", "out_of_stock", "made_to_order"].map((a) => (
                                                    <DropdownMenuItem
                                                        key={a}
                                                        onSelect={(e) => {
                                                            e.preventDefault();
                                                            const checked = !filters.availability.includes(a);
                                                            updateFilters({
                                                                availability: checked
                                                                    ? [...filters.availability, a]
                                                                    : filters.availability.filter((x) => x !== a),
                                                            });
                                                        }}
                                                    >
                                                        <Check
                                                            className={cx(
                                                                "material-library__filter-check",
                                                                filters.availability.includes(a)
                                                                    ? "material-library__filter-check--visible"
                                                                    : "material-library__filter-check--hidden",
                                                            )}
                                                        />
                                                        {a.replace(/_/g, " ")}
                                                    </DropdownMenuItem>
                                                ))}
                                                <DropdownMenuSeparator />
                                                <DropdownMenuLabel>Price range (₹)</DropdownMenuLabel>
                                                <div className="material-library__filter-price" onClick={(e) => e.stopPropagation()}>
                                                    <Input
                                                        type="number"
                                                        placeholder="Min"
                                                        className="material-library__filter-price-input"
                                                        value={filters.priceMin ?? ""}
                                                        onChange={(e) => updateFilters({ priceMin: e.target.value ? Number(e.target.value) : null })}
                                                    />
                                                    <Input
                                                        type="number"
                                                        placeholder="Max"
                                                        className="material-library__filter-price-input"
                                                        value={filters.priceMax ?? ""}
                                                        onChange={(e) => updateFilters({ priceMax: e.target.value ? Number(e.target.value) : null })}
                                                    />
                                                </div>
                                                <DropdownMenuSeparator />
                                                <DropdownMenuLabel>Brand</DropdownMenuLabel>
                                                {brands.slice(0, 12).map((b) => (
                                                    <DropdownMenuItem
                                                        key={b}
                                                        onSelect={(e) => {
                                                            e.preventDefault();
                                                            const checked = !filters.brands.includes(b);
                                                            updateFilters({
                                                                brands: checked
                                                                    ? [...filters.brands, b]
                                                                    : filters.brands.filter((x) => x !== b),
                                                            });
                                                        }}
                                                    >
                                                        <Check
                                                            className={cx(
                                                                "material-library__filter-check",
                                                                filters.brands.includes(b)
                                                                    ? "material-library__filter-check--visible"
                                                                    : "material-library__filter-check--hidden",
                                                            )}
                                                        />
                                                        {b}
                                                    </DropdownMenuItem>
                                                ))}
                                                <DropdownMenuSeparator />
                                                <DropdownMenuLabel>Vendor</DropdownMenuLabel>
                                                {vendors.slice(0, 10).map((v) => (
                                                    <DropdownMenuItem
                                                        key={v}
                                                        onSelect={(e) => {
                                                            e.preventDefault();
                                                            const checked = !filters.vendors.includes(v);
                                                            updateFilters({
                                                                vendors: checked
                                                                    ? [...filters.vendors, v]
                                                                    : filters.vendors.filter((x) => x !== v),
                                                            });
                                                        }}
                                                    >
                                                        <Check
                                                            className={cx(
                                                                "material-library__filter-check",
                                                                filters.vendors.includes(v)
                                                                    ? "material-library__filter-check--visible"
                                                                    : "material-library__filter-check--hidden",
                                                            )}
                                                        />
                                                        {v}
                                                    </DropdownMenuItem>
                                                ))}
                                            </DropdownMenuContent>
                                        </DropdownMenu>

                                        {compareIds.length > 0 && (
                                            <Button variant="secondary" size="sm" className="material-library__compare-btn" onClick={() => setShowCompare(true)}>
                                                <GitCompare className="material-library__filter-icon" /> Compare ({compareIds.length})
                                            </Button>
                                        )}
                                    </div>
                                </div>

                                <div className="material-library__breadcrumb-row">
                                    <div>
                                        <h2 className="material-library__breadcrumb-title">{breadcrumb}</h2>
                                        <p className="material-library__breadcrumb-count">{totalCount} materials</p>
                                    </div>
                                    <div className="material-library__view-modes scrollbar-thin">
                                        {VIEW_MODES.map((mode) => (
                                            <button
                                                key={mode.id}
                                                type="button"
                                                onClick={() => setViewMode(mode.id)}
                                                className={cx(
                                                    "material-library__view-mode",
                                                    viewMode === mode.id && "material-library__view-mode--active",
                                                )}
                                            >
                                                <mode.icon className="material-library__view-mode-icon" strokeWidth={1.5} />
                                                {mode.label}
                                            </button>
                                        ))}
                                    </div>
                                </div>
                            </div>

                            <div className="material-library__content scrollbar-thin">
                                {loading ? (
                                    <div className="material-library__loading">
                                        {Array.from({ length: 8 }).map((_, i) => (
                                            <div key={i} className="material-library__skeleton" />
                                        ))}
                                    </div>
                                ) : listError ? (
                                    <div className="material-library__empty-recycle" role="alert" data-testid="materials-list-error">
                                        <AlertTriangle size={36} style={{ color: "var(--color-danger, #b95c5c)" }} />
                                        <p className="material-library__empty-heading" style={{ color: "var(--color-danger, #b95c5c)" }}>
                                            Failed to load materials
                                        </p>
                                        <p className="material-library__empty-text">{listError}</p>
                                        <Button variant="outline" size="sm" onClick={refresh} data-testid="materials-retry-btn">
                                            Retry
                                        </Button>
                                    </div>
                                ) : (
                                    <>
                                        <MaterialViews
                                            materials={filteredMaterials}
                                            viewMode={viewMode}
                                            selectedId={selectedMaterial?.id ?? null}
                                            compareIds={compareIds}
                                            categoryId={filters.categoryId}
                                            subcategoryId={filters.subcategoryId}
                                            subcategoryCounts={meta?.subcategoryCounts ?? {}}
                                            onSelect={setSelectedMaterial}
                                            onEdit={canUpdateMaterial ? (m) => {
                                                setSelectedMaterial(m);
                                                setAddOpen(true);
                                            } : null}
                                            onToggleFavorite={handleToggleFavorite}
                                            onToggleCompare={handleToggleCompare}
                                            onSelectSubcategory={(catId, subId) => {
                                                handleSelectCategory(catId, subId);
                                                setViewMode("table");
                                            }}
                                        />
                                        {totalPages > 1 && (viewMode === "table" || viewMode === "price_list" || viewMode === "gallery") && (
                                            <div className="material-library__pagination">
                                                <p className="material-library__pagination-text">
                                                    Page {page} of {totalPages}
                                                </p>
                                                <div className="material-library__pagination-actions">
                                                    <Button variant="outline" size="sm" disabled={page <= 1} onClick={() => setPage((p) => p - 1)}>
                                                        Previous
                                                    </Button>
                                                    <Button variant="outline" size="sm" disabled={page >= totalPages} onClick={() => setPage((p) => p + 1)}>
                                                        Next
                                                    </Button>
                                                </div>
                                            </div>
                                        )}
                                    </>
                                )}
                            </div>
                        </div>
                    </div>
                </>
            )}

            {lifecycleTab === "recycle-bin" && (
                <div className="material-library__main" data-testid="recycle-bin-view">
                    <div className="material-library__toolbar">
                        <div className="material-library__toolbar-row">
                            <div style={{ display: "flex", gap: "0.5rem", flexWrap: "wrap" }}>
                                <Button
                                    type="button"
                                    variant={recycleEntityTab === "materials" ? "default" : "outline"}
                                    size="sm"
                                    onClick={() => setRecycleEntityTab("materials")}
                                    data-testid="recycle-subtab-materials"
                                >
                                    Materials
                                </Button>
                                <Button
                                    type="button"
                                    variant={recycleEntityTab === "categories" ? "default" : "outline"}
                                    size="sm"
                                    onClick={() => {
                                        setRecycleEntityTab("categories");
                                        setDeletedCatPage(1);
                                    }}
                                    data-testid="recycle-subtab-categories"
                                >
                                    Categories
                                </Button>
                                <Button
                                    type="button"
                                    variant={recycleEntityTab === "subcategories" ? "default" : "outline"}
                                    size="sm"
                                    onClick={() => {
                                        setRecycleEntityTab("subcategories");
                                        setDeletedSubPage(1);
                                    }}
                                    data-testid="recycle-subtab-subcategories"
                                >
                                    Subcategories
                                </Button>
                            </div>
                            {recycleEntityTab === "materials" && (
                                <div className="material-library__search-wrap">
                                    <Search className="material-library__search-icon" />
                                    <Input
                                        placeholder="Search deleted materials by name, SKU..."
                                        className="material-library__search-input"
                                        value={filters.search}
                                        onChange={(e) => updateFilters({ search: e.target.value })}
                                    />
                                </div>
                            )}
                            <div className="material-library__breadcrumb-count">
                                {recycleEntityTab === "categories"
                                    ? `${deletedCatsState.total} deleted categories`
                                    : recycleEntityTab === "subcategories"
                                        ? `${deletedSubsState.total} deleted subcategories`
                                        : `${deletedCount} deleted items`}
                            </div>
                        </div>
                    </div>

                    <div className="material-library__content scrollbar-thin">
                        {recycleEntityTab === "materials" && (
                            deletedLoading ? (
                                <div className="material-library__loading">
                                    {Array.from({ length: 5 }).map((_, i) => (
                                        <div key={i} className="material-library__skeleton" />
                                    ))}
                                </div>
                            ) : deletedError ? (
                                <div className="material-library__empty-recycle" role="alert" data-testid="recycle-bin-error">
                                    <AlertTriangle size={36} style={{ color: "var(--color-danger, #b95c5c)" }} />
                                    <p className="material-library__empty-heading" style={{ color: "var(--color-danger, #b95c5c)" }}>
                                        Failed to load Recycle Bin
                                    </p>
                                    <p className="material-library__empty-text">{deletedError}</p>
                                    <Button variant="outline" size="sm" onClick={refresh} data-testid="recycle-bin-retry-btn">
                                        Retry
                                    </Button>
                                </div>
                            ) : deletedMaterials.length === 0 ? (
                            <div className="material-library__empty-recycle">
                                <Trash2 size={40} className="material-library__empty-icon" />
                                <h3 className="material-library__empty-heading">Recycle Bin is empty</h3>
                                <p className="material-library__empty-text">
                                    No deleted materials found. Archived materials appear here and can be restored or permanently removed.
                                </p>
                            </div>
                        ) : (
                            <div className="material-library__recycle-container">
                                <table className="material-library__recycle-table">
                                    <thead>
                                        <tr>
                                            <th>Material</th>
                                            <th>Category</th>
                                            <th>Brand / Supplier</th>
                                            <th>Rate</th>
                                            <th>Deleted At</th>
                                            <th>Deleted By</th>
                                            <th style={{ textAlign: "right" }}>Actions</th>
                                        </tr>
                                    </thead>
                                    <tbody>
                                        {deletedMaterials.map((mat) => (
                                            <tr key={mat.id} data-testid={`deleted-material-row-${mat.id}`}>
                                                <td>
                                                    <div className="material-library__recycle-item-name">{mat.name}</div>
                                                    <div className="material-library__recycle-item-sku">{mat.sku}</div>
                                                </td>
                                                <td>
                                                    <div>{mat.categoryName || mat.category || "General"}</div>
                                                    {mat.subcategoryName && (
                                                        <div style={{ fontSize: "11px", color: "var(--color-muted-foreground)" }}>
                                                            {mat.subcategoryName}
                                                        </div>
                                                    )}
                                                </td>
                                                <td>{mat.brand || mat.supplier || "—"}</td>
                                                <td>₹{Number(mat.currentPrice ?? mat.rate ?? 0).toLocaleString("en-IN")}/{mat.unit}</td>
                                                <td>
                                                    <span style={{ fontSize: "12px", color: "var(--color-muted-foreground)" }}>
                                                        {mat.deletedAt
                                                            ? new Date(mat.deletedAt).toLocaleString("en-IN", {
                                                                  dateStyle: "medium",
                                                                  timeStyle: "short",
                                                              })
                                                            : "Recently"}
                                                    </span>
                                                </td>
                                                <td>
                                                    <span style={{ fontSize: "12px" }}>
                                                        {mat.deletedBy ? `User #${mat.deletedBy}` : "System"}
                                                    </span>
                                                </td>
                                                <td style={{ textAlign: "right" }}>
                                                    <div className="material-library__recycle-actions">
                                                        {canRestoreMaterial && (
                                                            <Button
                                                                variant="outline"
                                                                size="sm"
                                                                onClick={() => {
                                                                    setRestoreTarget(mat);
                                                                    setRestoreError(null);
                                                                    setRestoreConfirmOpen(true);
                                                                }}
                                                                disabled={isRestoring || isPermanentDeleting}
                                                                title={`Restore ${mat.name}`}
                                                                aria-label={`Restore ${mat.name}`}
                                                                data-testid={`restore-material-btn-${mat.id}`}
                                                            >
                                                                <RotateCcw size={13} style={{ marginRight: "0.25rem" }} />
                                                                Restore
                                                            </Button>
                                                        )}
                                                        {canPermanentlyDelete && (
                                                            <Button
                                                                variant="outline"
                                                                size="sm"
                                                                className="material-library__btn--permanent-delete"
                                                                onClick={() => {
                                                                    setPermanentDeleteTarget(mat);
                                                                    setPermanentDeleteError(null);
                                                                    setPermanentDeleteConfirmOpen(true);
                                                                }}
                                                                disabled={isRestoring || isPermanentDeleting}
                                                                title={`Permanently delete ${mat.name}`}
                                                                aria-label={`Permanently delete ${mat.name}`}
                                                                data-testid={`permanent-delete-material-btn-${mat.id}`}
                                                            >
                                                                <Trash2 size={13} style={{ marginRight: "0.25rem" }} />
                                                                Delete Permanently
                                                            </Button>
                                                        )}
                                                    </div>
                                                </td>
                                            </tr>
                                        ))}
                                    </tbody>
                                </table>
                                {deletedTotalPages > 1 && (
                                    <div className="material-library__pagination">
                                        <p className="material-library__pagination-text">
                                            Page {deletedPage} of {deletedTotalPages}
                                        </p>
                                        <div className="material-library__pagination-actions">
                                            <Button
                                                variant="outline"
                                                size="sm"
                                                disabled={deletedPage <= 1}
                                                onClick={() => setDeletedPage((p) => p - 1)}
                                            >
                                                Previous
                                            </Button>
                                            <Button
                                                variant="outline"
                                                size="sm"
                                                disabled={deletedPage >= deletedTotalPages}
                                                onClick={() => setDeletedPage((p) => p + 1)}
                                            >
                                                Next
                                            </Button>
                                        </div>
                                    </div>
                                )}
                            </div>
                        ))}
                        {recycleEntityTab === "categories" && (
                            deletedCatsState.loading ? (
                                <div className="material-library__loading">
                                    {Array.from({ length: 3 }).map((_, i) => (
                                        <div key={i} className="material-library__skeleton" />
                                    ))}
                                </div>
                            ) : deletedCatsState.error ? (
                                <div className="material-library__empty-recycle" role="alert" data-testid="recycle-categories-error">
                                    <AlertTriangle size={36} style={{ color: "var(--color-danger, #b95c5c)" }} />
                                    <p className="material-library__empty-heading" style={{ color: "var(--color-danger, #b95c5c)" }}>
                                        Failed to load deleted categories
                                    </p>
                                    <p className="material-library__empty-text">{deletedCatsState.error}</p>
                                    <Button variant="outline" size="sm" onClick={refresh} data-testid="recycle-categories-retry-btn">
                                        Retry
                                    </Button>
                                </div>
                            ) : deletedCatsState.items.length === 0 ? (
                                <div className="material-library__empty-recycle">
                                    <Trash2 size={40} className="material-library__empty-icon" />
                                    <h3 className="material-library__empty-heading">No deleted categories</h3>
                                </div>
                            ) : (
                                <div className="material-library__recycle-container">
                                    <table className="material-library__recycle-table">
                                        <thead>
                                            <tr>
                                                <th>Category</th>
                                                <th>Deleted At</th>
                                                <th>Deleted By</th>
                                                <th style={{ textAlign: "right" }}>Actions</th>
                                            </tr>
                                        </thead>
                                        <tbody>
                                            {deletedCatsState.items.map((cat) => (
                                                <tr key={cat.id} data-testid={`deleted-category-row-${cat.id}`}>
                                                    <td>{cat.name}</td>
                                                    <td>{cat.deletedAt ? new Date(cat.deletedAt).toLocaleString("en-IN", { dateStyle: "medium", timeStyle: "short" }) : "Recently"}</td>
                                                    <td>{cat.deletedBy ? `User #${cat.deletedBy}` : "System"}</td>
                                                    <td style={{ textAlign: "right" }}>
                                                        <div className="material-library__recycle-actions">
                                                            {canRestoreMaterial && (
                                                                <Button
                                                                    variant="outline"
                                                                    size="sm"
                                                                    onClick={() => {
                                                                        setRestoreTarget({ ...cat, targetType: "category" });
                                                                        setRestoreError(null);
                                                                        setRestoreConfirmOpen(true);
                                                                    }}
                                                                    disabled={isRestoring || isPermanentDeleting}
                                                                    data-testid={`restore-category-btn-${cat.id}`}
                                                                >
                                                                    <RotateCcw size={13} style={{ marginRight: "0.25rem" }} />
                                                                    Restore
                                                                </Button>
                                                            )}
                                                            {canPermanentlyDelete && (
                                                                <Button
                                                                    variant="outline"
                                                                    size="sm"
                                                                    className="material-library__btn--permanent-delete"
                                                                    onClick={() => {
                                                                        setPermanentDeleteTarget({ ...cat, targetType: "category" });
                                                                        setPermanentDeleteError(null);
                                                                        setPermanentDeleteConfirmOpen(true);
                                                                    }}
                                                                    disabled={isRestoring || isPermanentDeleting}
                                                                    data-testid={`permanent-delete-category-btn-${cat.id}`}
                                                                >
                                                                    <Trash2 size={13} style={{ marginRight: "0.25rem" }} />
                                                                    Delete Permanently
                                                                </Button>
                                                            )}
                                                        </div>
                                                    </td>
                                                </tr>
                                            ))}
                                        </tbody>
                                    </table>
                                </div>
                            )
                        )}
                        {recycleEntityTab === "subcategories" && (
                            deletedSubsState.loading ? (
                                <div className="material-library__loading">
                                    {Array.from({ length: 3 }).map((_, i) => (
                                        <div key={i} className="material-library__skeleton" />
                                    ))}
                                </div>
                            ) : deletedSubsState.error ? (
                                <div className="material-library__empty-recycle" role="alert" data-testid="recycle-subcategories-error">
                                    <AlertTriangle size={36} style={{ color: "var(--color-danger, #b95c5c)" }} />
                                    <p className="material-library__empty-heading" style={{ color: "var(--color-danger, #b95c5c)" }}>
                                        Failed to load deleted subcategories
                                    </p>
                                    <p className="material-library__empty-text">{deletedSubsState.error}</p>
                                    <Button variant="outline" size="sm" onClick={refresh} data-testid="recycle-subcategories-retry-btn">
                                        Retry
                                    </Button>
                                </div>
                            ) : deletedSubsState.items.length === 0 ? (
                                <div className="material-library__empty-recycle">
                                    <Trash2 size={40} className="material-library__empty-icon" />
                                    <h3 className="material-library__empty-heading">No deleted subcategories</h3>
                                </div>
                            ) : (
                                <div className="material-library__recycle-container">
                                    <table className="material-library__recycle-table">
                                        <thead>
                                            <tr>
                                                <th>Subcategory</th>
                                                <th>Category</th>
                                                <th>Deleted At</th>
                                                <th>Deleted By</th>
                                                <th style={{ textAlign: "right" }}>Actions</th>
                                            </tr>
                                        </thead>
                                        <tbody>
                                            {deletedSubsState.items.map((sub) => (
                                                <tr key={sub.id} data-testid={`deleted-subcategory-row-${sub.id}`}>
                                                    <td>{sub.name}</td>
                                                    <td>{sub.category?.name || `Category #${sub.categoryId ?? ""}`}</td>
                                                    <td>{sub.deletedAt ? new Date(sub.deletedAt).toLocaleString("en-IN", { dateStyle: "medium", timeStyle: "short" }) : "Recently"}</td>
                                                    <td>{sub.deletedBy ? `User #${sub.deletedBy}` : "System"}</td>
                                                    <td style={{ textAlign: "right" }}>
                                                        <div className="material-library__recycle-actions">
                                                            {canRestoreMaterial && (
                                                                <Button
                                                                    variant="outline"
                                                                    size="sm"
                                                                    onClick={() => {
                                                                        setRestoreTarget({ ...sub, targetType: "subcategory" });
                                                                        setRestoreError(null);
                                                                        setRestoreConfirmOpen(true);
                                                                    }}
                                                                    disabled={isRestoring || isPermanentDeleting}
                                                                    data-testid={`restore-subcategory-btn-${sub.id}`}
                                                                >
                                                                    <RotateCcw size={13} style={{ marginRight: "0.25rem" }} />
                                                                    Restore
                                                                </Button>
                                                            )}
                                                            {canPermanentlyDelete && (
                                                                <Button
                                                                    variant="outline"
                                                                    size="sm"
                                                                    className="material-library__btn--permanent-delete"
                                                                    onClick={() => {
                                                                        setPermanentDeleteTarget({ ...sub, targetType: "subcategory" });
                                                                        setPermanentDeleteError(null);
                                                                        setPermanentDeleteConfirmOpen(true);
                                                                    }}
                                                                    disabled={isRestoring || isPermanentDeleting}
                                                                    data-testid={`permanent-delete-subcategory-btn-${sub.id}`}
                                                                >
                                                                    <Trash2 size={13} style={{ marginRight: "0.25rem" }} />
                                                                    Delete Permanently
                                                                </Button>
                                                            )}
                                                        </div>
                                                    </td>
                                                </tr>
                                            ))}
                                        </tbody>
                                    </table>
                                </div>
                            )
                        )}
                    </div>
                </div>
            )}

            {selectedMaterial && (
                <>
                    <div className="material-library__overlay" onClick={() => setSelectedMaterial(null)} />
                    <MaterialDetailSheet
                        material={selectedMaterial}
                        onClose={() => setSelectedMaterial(null)}
                        onToggleFavorite={handleToggleFavorite}
                        onArchive={canDeleteMaterial ? (mat) => {
                            const target = typeof mat === "object" ? mat : selectedMaterial;
                            setArchiveTarget(target);
                            setArchiveError(null);
                            setArchiveConfirmOpen(true);
                        } : null}
                        onEdit={canUpdateMaterial ? (m) => {
                            setSelectedMaterial(m);
                            setAddOpen(true);
                        } : null}
                        onRefresh={refresh}
                    />
                </>
            )}

            {showCompare && compareMaterials.length > 0 && (
                <div className="material-library__compare-bar">
                    <div className="material-library__compare-panel">
                        <div className="material-library__compare-header">
                            <h3 className="material-library__compare-title">
                                <GitCompare className="material-library__compare-title-icon" /> Material Comparison
                            </h3>
                            <Button variant="ghost" size="icon" className="material-library__compare-close" onClick={() => setShowCompare(false)}>
                                <X className="material-library__compare-close-icon" />
                            </Button>
                        </div>
                        <div className="material-library__compare-grid">
                            {compareMaterials.map((m) => (
                                <div key={m.id} className="material-library__compare-item">
                                    <p className="material-library__compare-item-name">{m.name}</p>
                                    <p className="material-library__compare-item-brand">{m.brand}</p>
                                    <p className="material-library__compare-item-price">
                                        ₹{m.currentPrice.toLocaleString("en-IN")}/{m.unit}
                                    </p>
                                    <p className="material-library__compare-item-meta">
                                        {m.availability.replace(/_/g, " ")} · {m.leadTimeDays}d
                                    </p>
                                </div>
                            ))}
                        </div>
                    </div>
                </div>
            )}

            {/* Archive Confirmation Dialog */}
            <Dialog
                open={archiveConfirmOpen}
                onOpenChange={(open) => {
                    if (!isArchiving) {
                        setArchiveConfirmOpen(open);
                        if (!open) {
                            setArchiveTarget(null);
                            setArchiveError(null);
                        }
                    }
                }}
            >
                <DialogContent className="material-lifecycle-dialog" data-testid="archive-material-dialog">
                    <DialogHeader>
                        <DialogTitle>Move Material to Recycle Bin</DialogTitle>
                    </DialogHeader>

                    <div className="material-lifecycle-dialog__body">
                        <p className="material-lifecycle-dialog__message">
                            Are you sure you want to move <strong>{archiveTarget?.name}</strong> ({archiveTarget?.sku || `MAT-${archiveTarget?.id}`}) to the Recycle Bin? It can be restored later.
                        </p>
                        <p className="material-lifecycle-dialog__note">
                            Archived materials will no longer appear in active material selections or new BOQ item pickers.
                        </p>
                        {archiveError && (
                            <div className="material-lifecycle-dialog__error" role="alert">
                                <AlertTriangle size={16} />
                                <span>{archiveError}</span>
                            </div>
                        )}
                    </div>

                    <div className="material-lifecycle-dialog__actions">
                        <Button
                            variant="outline"
                            size="sm"
                            onClick={() => {
                                setArchiveConfirmOpen(false);
                                setArchiveTarget(null);
                                setArchiveError(null);
                            }}
                            disabled={isArchiving}
                        >
                            Cancel
                        </Button>
                        <Button
                            variant="destructive"
                            size="sm"
                            onClick={handleConfirmArchive}
                            disabled={isArchiving}
                            data-testid="confirm-archive-material-btn"
                        >
                            {isArchiving ? (
                                <>
                                    <Loader2 className="animate-spin" size={14} style={{ marginRight: "0.375rem" }} />
                                    Moving...
                                </>
                            ) : (
                                "Move to Recycle Bin"
                            )}
                        </Button>
                    </div>
                </DialogContent>
            </Dialog>

            {/* Restore Confirmation Dialog */}
            <Dialog
                open={restoreConfirmOpen}
                onOpenChange={(open) => {
                    if (!isRestoring) {
                        setRestoreConfirmOpen(open);
                        if (!open) {
                            setRestoreTarget(null);
                            setRestoreError(null);
                        }
                    }
                }}
            >
                <DialogContent className="material-lifecycle-dialog" data-testid="restore-material-dialog">
                    <DialogHeader>
                        <DialogTitle>Restore Material</DialogTitle>
                    </DialogHeader>

                    <div className="material-lifecycle-dialog__body">
                        <p className="material-lifecycle-dialog__message">
                            Are you sure you want to restore <strong>{restoreTarget?.name}</strong> ({restoreTarget?.sku || `MAT-${restoreTarget?.id}`})? This will make the material active again in the library.
                        </p>
                        {restoreError && (
                            <div className="material-lifecycle-dialog__error" role="alert">
                                <AlertTriangle size={16} />
                                <span>{restoreError}</span>
                            </div>
                        )}
                    </div>

                    <div className="material-lifecycle-dialog__actions">
                        <Button
                            variant="outline"
                            size="sm"
                            onClick={() => {
                                setRestoreConfirmOpen(false);
                                setRestoreTarget(null);
                                setRestoreError(null);
                            }}
                            disabled={isRestoring}
                        >
                            Cancel
                        </Button>
                        <Button
                            variant="default"
                            size="sm"
                            onClick={handleConfirmRestore}
                            disabled={isRestoring}
                            data-testid="confirm-restore-material-btn"
                        >
                            {isRestoring ? (
                                <>
                                    <Loader2 className="animate-spin" size={14} style={{ marginRight: "0.375rem" }} />
                                    Restoring...
                                </>
                            ) : (
                                "Restore Material"
                            )}
                        </Button>
                    </div>
                </DialogContent>
            </Dialog>

            {/* Permanent Delete Confirmation Dialog */}
            <Dialog
                open={permanentDeleteConfirmOpen}
                onOpenChange={(open) => {
                    if (!isPermanentDeleting) {
                        setPermanentDeleteConfirmOpen(open);
                        if (!open) {
                            setPermanentDeleteTarget(null);
                            setPermanentDeleteError(null);
                        }
                    }
                }}
            >
                <DialogContent className="material-lifecycle-dialog" data-testid="permanent-delete-material-dialog">
                    <DialogHeader>
                        <DialogTitle>Permanently Delete Material</DialogTitle>
                    </DialogHeader>

                    <div className="material-lifecycle-dialog__body">
                        <p className="material-lifecycle-dialog__message">
                            This action cannot be undone. Are you sure you want to permanently delete <strong>{permanentDeleteTarget?.name}</strong> ({permanentDeleteTarget?.sku || `MAT-${permanentDeleteTarget?.id}`})? All material data will be permanently removed from the database.
                        </p>
                        <p className="material-lifecycle-dialog__note">
                            <strong>Safety Restriction:</strong> The server strictly blocks permanent deletion if this material is referenced by any BOQ item (active or soft-deleted).
                        </p>
                        {permanentDeleteError && (
                            <div className="material-lifecycle-dialog__error" role="alert">
                                <AlertTriangle size={16} />
                                <span>{permanentDeleteError}</span>
                            </div>
                        )}
                    </div>

                    <div className="material-lifecycle-dialog__actions">
                        <Button
                            variant="outline"
                            size="sm"
                            onClick={() => {
                                setPermanentDeleteConfirmOpen(false);
                                setPermanentDeleteTarget(null);
                                setPermanentDeleteError(null);
                            }}
                            disabled={isPermanentDeleting}
                        >
                            Cancel
                        </Button>
                        <Button
                            variant="destructive"
                            size="sm"
                            onClick={handleConfirmPermanentDelete}
                            disabled={isPermanentDeleting}
                            data-testid="confirm-permanent-delete-material-btn"
                        >
                            {isPermanentDeleting ? (
                                <>
                                    <Loader2 className="animate-spin" size={14} style={{ marginRight: "0.375rem" }} />
                                    Deleting Permanently...
                                </>
                            ) : (
                                "Delete Permanently"
                            )}
                        </Button>
                    </div>
                </DialogContent>
            </Dialog>

            {(canCreateMaterial || (canUpdateMaterial && Boolean(selectedMaterial))) && (
                <MaterialFormDialog open={addOpen} onOpenChange={setAddOpen} material={selectedMaterial} onSaved={handleFormSaved} />
            )}
            {canImportMaterials && (
                <MaterialImportDialog open={importOpen} onOpenChange={setImportOpen} onImported={refresh} />
            )}
        </div>
    );
}
