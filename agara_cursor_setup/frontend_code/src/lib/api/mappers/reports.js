/**
 * Normalizes live projects from /api/reports/project-summary/ & related feeds for Reports page project cards.
 * Preserves null when financial metrics are absent or restricted instead of inventing 0.
 */
export function mapReportProjects(projects = []) {
    const list = Array.isArray(projects)
        ? projects
        : Array.isArray(projects?.data)
            ? projects.data
            : Array.isArray(projects?.results)
                ? projects.results
                : Array.isArray(projects?.projects)
                    ? projects.projects
                    : [];

    return list.map((p) => {
        const id = p.id ?? p.project_id ?? p.projectId;
        const name = p.name ?? p.project_name ?? p.projectName;
        const rawBudget =
            p.budget ??
            p.boqTotal ??
            p.boq_total ??
            p.construction_metadata?.budget ??
            p.invoice_total;
        const budget =
            rawBudget !== undefined && rawBudget !== null && rawBudget !== "" && Number.isFinite(Number(rawBudget))
                ? Number(rawBudget)
                : null;

        const rawProfit =
            p.profit ??
            p.construction_metadata?.profit ??
            (p.paid_amount !== undefined && p.paid_amount !== null && p.expense_total !== undefined && p.expense_total !== null
                ? Number(p.paid_amount) - Number(p.expense_total)
                : null);
        const profit =
            rawProfit !== undefined && rawProfit !== null && rawProfit !== "" && Number.isFinite(Number(rawProfit))
                ? Number(rawProfit)
                : null;

        return {
            id,
            name,
            budget,
            profit,
            status: p.status ?? null,
            progressPercent:
                p.progressPercent !== undefined
                    ? p.progressPercent
                    : (p.progress_percent !== undefined ? p.progress_percent : null),
            milestoneSummary: p.milestoneSummary ?? p.milestone_summary ?? null,
            clientId: p.clientId ?? p.client_id,
            clientName: p.clientName ?? p.client_name,
        };
    });
}

/**
 * Builds a continuous, stable monthly time-series chart from live invoices and expenses.
 * Uses paid invoice amounts for revenue (matching the backend's established revenue definition)
 * and expense amounts for expenses.
 * Returns [] when there are no dated paid invoices or expenses so empty states remain accurate.
 */
export function buildRevenueChart(invoices = [], expenses = [], refDate = new Date()) {
    const revByMonth = {};
    const expByMonth = {};

    for (const inv of invoices) {
        if (inv.status === "paid" && (inv.issuedDate || inv.createdAt)) {
            const dateStr = inv.issuedDate || inv.createdAt;
            const m = dateStr.slice(0, 7);
            revByMonth[m] = (revByMonth[m] || 0) + Number(inv.amount || 0);
        }
    }

    for (const exp of expenses) {
        const dateStr = exp.expenseDate || exp.createdAt;
        if (dateStr) {
            const m = dateStr.slice(0, 7);
            expByMonth[m] = (expByMonth[m] || 0) + Number(exp.amount || 0);
        }
    }

    if (Object.keys(revByMonth).length === 0 && Object.keys(expByMonth).length === 0) {
        return [];
    }

    // Determine latest reference date from records or refDate
    let latest = refDate;
    const allDates = [
        ...invoices.filter((i) => i.status === "paid" && (i.issuedDate || i.createdAt)).map((i) => new Date(i.issuedDate || i.createdAt)),
        ...expenses.filter((e) => e.expenseDate || e.createdAt).map((e) => new Date(e.expenseDate || e.createdAt)),
    ].filter((d) => !isNaN(d.getTime()));

    if (allDates.length > 0) {
        const maxRecordDate = new Date(Math.max(...allDates.map((d) => d.getTime())));
        if (maxRecordDate > latest) {
            latest = maxRecordDate;
        }
    }

    const chart = [];
    const refYear = latest.getFullYear();
    const refMonth = latest.getMonth();

    // Build 12 calendar months ending at latest
    for (let i = 11; i >= 0; i--) {
        const d = new Date(refYear, refMonth - i, 1);
        const key = `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}`;
        const monthName = d.toLocaleString("en-US", { month: "short" });
        chart.push({
            month: monthName,
            monthKey: key,
            revenue: revByMonth[key] || 0,
            expenses: expByMonth[key] || 0,
        });
    }

    return chart;
}

/**
 * Aggregates live material rates or BOQ category costs by category for the Material Costs chart.
 * Skips entries whose numeric cost/price was omitted by the backend rather than inventing 0.
 */
export function mapMaterialCostByCategory(materials = []) {
    const list = Array.isArray(materials)
        ? materials
        : Array.isArray(materials?.results)
            ? materials.results
            : Array.isArray(materials?.data)
                ? materials.data
                : Array.isArray(materials?.items)
                    ? materials.items
                    : [];

    const categoryMap = new Map();
    for (const mat of list) {
        const rawPrice = mat.total ?? mat.currentPrice ?? mat.rate ?? mat.cost;
        if (rawPrice === undefined || rawPrice === null || rawPrice === "" || !Number.isFinite(Number(rawPrice))) {
            continue;
        }

        const catName =
            mat.categoryName ||
            mat.category_name ||
            mat.category?.name ||
            (typeof mat.category === "string" ? mat.category : null) ||
            mat.name ||
            "Other";
        const price = Number(rawPrice);
        categoryMap.set(catName, (categoryMap.get(catName) || 0) + price);
    }

    if (categoryMap.size === 0) {
        return [];
    }

    return Array.from(categoryMap.entries())
        .map(([category, total]) => ({
            category,
            cost: total >= 1000 ? Math.round(total / 1000) : Math.round(total),
        }))
        .sort((a, b) => b.cost - a.cost)
        .slice(0, 6);
}
