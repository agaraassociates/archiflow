import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { CANONICAL_PERMISSION_KEYS, clearAuth, setAuth } from "@/lib/auth/session";
import {
  ApiError,
  getDeletedExpenses,
  getDeletedInvoices,
  getDeletedPayments,
  getExpenses,
  getFinanceSummary,
  getInvoices,
  getPayments,
} from "@/lib/api";
import { mapApiGlobalFinanceSummary } from "@/lib/api/mappers/finance";
import {
  fetchClientFinanceData,
  fetchFinanceDashboardData,
  permanentDeleteExpenseRecord,
  permanentDeleteInvoiceRecord,
  permanentDeletePaymentRecord,
} from "@/services/financeService";
import { FinancePage } from "@/pages/FinancePage";
import { FinanceClient } from "@/components/features/finance/finance-client";
import { ClientFinanceView } from "@/components/features/finance/client-finance-view";
import { ProjectDetailPage } from "@/pages/ProjectDetailPage";
import { ProjectPaymentsTab } from "@/components/organisms/project-tab-panels";

function makeFounder(slot = 1) {
  return {
    id: slot,
    email: `founder${slot}@agara.test`,
    firstName: slot === 1 ? "Adarsh" : "CoOwner",
    lastName: "Studio",
    name: slot === 1 ? "Adarsh Studio" : "CoOwner Studio",
    role: "founder",
    rawRole: "founder",
    founderSlot: slot,
    isActive: true,
    restrictions: {},
  };
}

function makeAllAdminRestrictions(overrides = {}) {
  const base = {};
  for (const key of CANONICAL_PERMISSION_KEYS) {
    base[key] = true;
  }
  return { ...base, ...overrides };
}

function makeAdmin(restrictions = makeAllAdminRestrictions()) {
  return {
    id: 42,
    email: "admin@agara.test",
    firstName: "Asha",
    lastName: "Verma",
    name: "Asha Verma",
    role: "admin",
    rawRole: "admin",
    founderSlot: null,
    isActive: true,
    restrictions,
  };
}

const CLIENT_USER = {
  id: 20,
  email: "client@acme.test",
  firstName: "Acme",
  lastName: "Corp",
  name: "Acme Corp",
  role: "client",
  rawRole: "client",
  isActive: true,
  client: { id: 5, name: "Acme Corp" },
};

const DEPRECATED_CO_FOUNDER = {
  id: 99,
  email: "legacy@agara.test",
  firstName: "Legacy",
  lastName: "User",
  name: "Legacy User",
  role: "co_founder",
  rawRole: "co_founder",
  founderSlot: null,
  isActive: true,
  restrictions: makeAllAdminRestrictions(),
};

function jsonRes(body, status = 200) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

function makeInvoiceList(start, count, projectId = 7) {
  return Array.from({ length: count }, (_, idx) => {
    const id = start + idx;
    return {
      id,
      projectId,
      projectName: "Villa Seven",
      clientId: 5,
      clientName: "Acme Corp",
      invoiceNumber: `INV-${id}`,
      amount: "10000.00",
      issuedDate: "2026-10-01",
      dueDate: "2026-10-31",
      status: "pending",
      isOverdue: false,
      notes: "",
    };
  });
}

describe("F3-M1 Core Finance Data Integrity", () => {
  beforeEach(() => {
    clearAuth();
    vi.restoreAllMocks();
    setAuth({ token: "tok", user: makeFounder(1) });
  });

  // ── 1. Global Finance Summary ────────────────────────────────────────────
  describe("Global Finance Summary (F3-01)", () => {
    it("getFinanceSummary() maps Studio/Client envelopes, returns null on 404, and propagates 500 errors", async () => {
      vi.stubGlobal(
        "fetch",
        vi.fn(async () => jsonRes({ success: true, data: { invoiceTotal: "100.00", paidAmount: "50.00", outstandingAmount: "50.00", projects: [] } })),
      );
      await expect(getFinanceSummary()).resolves.toMatchObject({ invoiceTotal: 100, paidAmount: 50, outstandingAmount: 50 });

      vi.stubGlobal("fetch", vi.fn(async () => jsonRes({ detail: "Not found" }, 404)));
      await expect(getFinanceSummary()).resolves.toBeNull();

      vi.stubGlobal("fetch", vi.fn(async () => jsonRes({ detail: "Server error" }, 500)));
      await expect(getFinanceSummary()).rejects.toMatchObject({ status: 500 });
    });

    it("maps Studio global summary and Client 4-field allowlist without inventing missing values", () => {
      const studioMapped = mapApiGlobalFinanceSummary({
        success: true,
        data: {
          invoiceTotal: "500000.00",
          expenseTotal: "180000.00",
          paymentTotal: "350000.00",
          paidAmount: "350000.00",
          outstandingAmount: "100000.00",
          pendingInvoiceTotal: "100000.00",
          overdueInvoiceCount: 0,
          overdueInvoiceAmount: "0.00",
          projects: [
            {
              projectId: 7,
              projectName: "Villa Seven",
              clientId: 5,
              clientName: "Acme Corp",
              invoiceTotal: "500000.00",
              expenseTotal: "180000.00",
              paymentTotal: "350000.00",
              paidAmount: "350000.00",
              outstandingAmount: "100000.00",
              pendingInvoiceTotal: "100000.00",
              overdueInvoiceCount: 0,
              overdueInvoiceAmount: "0.00",
            },
          ],
        },
      });

      expect(studioMapped).toMatchObject({
        invoiceTotal: 500000,
        expenseTotal: 180000,
        paymentTotal: 350000,
        paidAmount: 350000,
        outstandingAmount: 100000,
        pendingInvoiceTotal: 100000,
        overdueInvoiceCount: 0,
        overdueInvoiceAmount: 0,
      });
      expect(studioMapped.projects).toHaveLength(1);
      expect(studioMapped.projects[0].clientName).toBe("Acme Corp");

      const clientMapped = mapApiGlobalFinanceSummary({
        success: true,
        data: {
          invoiceTotal: "250000.00",
          paidAmount: "100000.00",
          outstandingAmount: "150000.00",
          pendingInvoiceTotal: "150000.00",
          projects: [
            {
              projectId: 7,
              projectName: "Villa Seven",
              invoiceTotal: "250000.00",
              paidAmount: "100000.00",
              outstandingAmount: "150000.00",
              pendingInvoiceTotal: "150000.00",
            },
          ],
        },
      });

      expect(clientMapped.invoiceTotal).toBe(250000);
      expect(clientMapped.paidAmount).toBe(100000);
      expect(clientMapped.outstandingAmount).toBe(150000);
      expect(clientMapped.expenseTotal).toBeNull();
      expect(clientMapped.paymentTotal).toBeNull();
      expect(clientMapped.overdueInvoiceCount).toBeNull();
      expect(clientMapped.overdueInvoiceAmount).toBeNull();
      expect(clientMapped.projects[0].expenseTotal).toBeNull();
      expect(clientMapped.projects[0].clientName).toBe("");
    });

    it("loads Studio GET /api/finance/summary/ in FinancePage when ProjectSerializer omits spent/profit and removes hardcoded trend", async () => {
      const fetchMock = vi.fn(async (url) => {
        const u = String(url);
        if (u.includes("/api/finance/summary/")) {
          return jsonRes({
            success: true,
            data: {
              invoiceTotal: "600000.00",
              expenseTotal: "200000.00",
              paymentTotal: "500000.00",
              paidAmount: "500000.00",
              outstandingAmount: "100000.00",
              pendingInvoiceTotal: "100000.00",
              overdueInvoiceCount: 1,
              overdueInvoiceAmount: "100000.00",
              projects: [
                {
                  projectId: 7,
                  projectName: "Villa Seven",
                  clientId: 5,
                  clientName: "Acme Corp",
                  invoiceTotal: "600000.00",
                  expenseTotal: "200000.00",
                  paymentTotal: "500000.00",
                  paidAmount: "500000.00",
                  outstandingAmount: "100000.00",
                  pendingInvoiceTotal: "100000.00",
                  overdueInvoiceCount: 1,
                  overdueInvoiceAmount: "100000.00",
                },
              ],
            },
          });
        }
        if (u.includes("/api/projects/")) {
          // Real ProjectSerializer omits spent and profit completely
          return jsonRes({
            success: true,
            data: [{ id: 7, name: "Villa Seven", clientId: 5, clientName: "Acme Corp", budget: "1200000.00", status: "in_progress" }],
          });
        }
        if (u.includes("/api/invoices/deleted/")) return jsonRes({ success: true, data: [] });
        if (u.includes("/api/expenses/deleted/")) return jsonRes({ success: true, data: [] });
        if (u.includes("/api/payments/deleted/")) return jsonRes({ success: true, data: [] });
        if (u.includes("/api/invoices/")) return jsonRes({ success: true, data: [] });
        if (u.includes("/api/expenses/")) return jsonRes({ success: true, data: [] });
        if (u.includes("/api/payments/")) return jsonRes({ success: true, data: [] });
        return jsonRes({ success: true, data: [] });
      });
      vi.stubGlobal("fetch", fetchMock);

      render(
        <MemoryRouter initialEntries={["/finance"]}>
          <FinancePage />
        </MemoryRouter>,
      );

      await waitFor(() => {
        expect(screen.getByText("₹5.0L")).toBeInTheDocument();
      });

      expect(screen.getByText("₹2.0L")).toBeInTheDocument();
      expect(screen.getByText("₹3.0L")).toBeInTheDocument();
      expect(screen.getByText(/1 overdue invoices/)).toBeInTheDocument();
      expect(screen.queryByText("+12% this quarter")).toBeNull();
      expect(fetchMock.mock.calls.some(([u]) => String(u).includes("/api/finance/summary/"))).toBe(true);
    });

    it("loads Client global summary from GET /api/finance/summary/ without calling expenses", async () => {
      setAuth({ token: "tok", user: CLIENT_USER });
      const fetchMock = vi.fn(async (url) => {
        const u = String(url);
        if (u.includes("/api/finance/summary/")) {
          return jsonRes({
            success: true,
            data: {
              invoiceTotal: "400000.00",
              paidAmount: "250000.00",
              outstandingAmount: "100000.00",
              pendingInvoiceTotal: "100000.00",
              projects: [],
            },
          });
        }
        if (u.includes("/api/projects/")) return jsonRes({ success: true, data: [] });
        if (u.includes("/api/invoices/")) return jsonRes({ success: true, data: [] });
        if (u.includes("/api/payments/")) return jsonRes({ success: true, data: [] });
        return jsonRes({ success: true, data: [] });
      });
      vi.stubGlobal("fetch", fetchMock);

      const data = await fetchClientFinanceData();
      expect(data.financeSummary).toMatchObject({
        invoiceTotal: 400000,
        paidAmount: 250000,
        outstandingAmount: 100000,
        expenseTotal: null,
      });
      expect(fetchMock.mock.calls.some(([u]) => String(u).includes("/expenses/"))).toBe(false);

      render(
        <MemoryRouter>
          <ClientFinanceView
            projects={data.projects}
            invoices={data.invoices}
            payments={data.payments}
            financeSummary={data.financeSummary}
          />
        </MemoryRouter>,
      );

      expect(screen.getByText("₹4.0L")).toBeInTheDocument();
      expect(screen.getByText("₹2.5L")).toBeInTheDocument();
      expect(screen.getByText("₹1.0L")).toBeInTheDocument();
    });

    it("computes project-scoped totalProfit correctly from summary rather than selectedProject.profit === 0", async () => {
      const fetchMock = vi.fn(async (url) => {
        const u = String(url);
        if (u.includes("/api/projects/7/finance-summary/")) {
          return jsonRes({
            success: true,
            data: {
              invoiceTotal: "900000.00",
              expenseTotal: "350000.00",
              paymentTotal: "800000.00",
              paidAmount: "800000.00",
              outstandingAmount: "100000.00",
              pendingInvoiceTotal: "100000.00",
              overdueInvoiceCount: 0,
              overdueInvoiceAmount: "0.00",
            },
          });
        }
        if (u.includes("/api/projects/")) {
          return jsonRes({
            success: true,
            data: [{ id: 7, name: "Villa Seven", budget: "1000000.00" }],
          });
        }
        return jsonRes({ success: true, data: [] });
      });
      vi.stubGlobal("fetch", fetchMock);

      const dashboard = await fetchFinanceDashboardData(7);
      render(
        <MemoryRouter>
          <FinanceClient
            projects={dashboard.projects}
            invoices={dashboard.invoices}
            expenses={dashboard.expenses}
            payments={dashboard.payments}
            selectedProjectId="7"
            financeSummary={dashboard.financeSummary}
          />
        </MemoryRouter>,
      );

      // paidAmount (800,000) - expenseTotal (350,000) = 450,000 (not 0!)
      expect(screen.getByText("₹8.0L")).toBeInTheDocument();
      expect(screen.getByText("₹3.5L")).toBeInTheDocument();
      expect(screen.getByText("₹4.5L")).toBeInTheDocument();
    });
  });

  // ── 2. Financial Calculations (F3-02) ────────────────────────────────────
  describe("Cancelled & overdue invoice calculations (F3-02)", () => {
    const MIXED_INVOICES = [
      { id: 1, projectId: 7, projectName: "Villa Seven", clientName: "Acme", invoiceNumber: "INV-PAID", amount: 300000, status: "paid", isOverdue: false, dueDate: "2026-09-01" },
      { id: 2, projectId: 7, projectName: "Villa Seven", clientName: "Acme", invoiceNumber: "INV-CANC", amount: 500000, status: "cancelled", isOverdue: true, dueDate: "2026-08-01" },
      { id: 3, projectId: 7, projectName: "Villa Seven", clientName: "Acme", invoiceNumber: "INV-OVER", amount: 150000, status: "pending", isOverdue: true, dueDate: "2026-09-15" },
      { id: 4, projectId: 7, projectName: "Villa Seven", clientName: "Acme", invoiceNumber: "INV-PEND", amount: 50000, status: "pending", isOverdue: false, dueDate: "2027-01-15" },
    ];

    it("excludes paid and cancelled from pending/overdue fallbacks, honors isOverdue, and hides Pay for paid/cancelled in FounderFinanceDashboard & ProjectPaymentsTab", async () => {
      vi.stubGlobal("fetch", vi.fn(async () => jsonRes({ success: true, data: [] })));

      const { unmount } = render(
        <MemoryRouter>
          <FinanceClient
            projects={[{ id: 7, name: "Villa Seven", budget: 1000000 }]}
            invoices={MIXED_INVOICES}
            expenses={[]}
            payments={[]}
            financeSummary={null}
          />
        </MemoryRouter>,
      );

      // Pending Collections = 150,000 (isOverdue) + 50,000 (pending) = 200,000 (cancelled 500k excluded!)
      expect(screen.getByText("₹2.0L")).toBeInTheDocument();
      // Only INV-OVER is counted overdue (INV-CANC has isOverdue: true but is cancelled -> excluded!)
      expect(screen.getByText("1 overdue invoices")).toBeInTheDocument();

      // Pay buttons only for pending/overdue (ids 3 and 4), NEVER paid (1) or cancelled (2)
      expect(screen.queryByTestId("pay-invoice-1-btn")).toBeNull();
      expect(screen.queryByTestId("pay-invoice-2-btn")).toBeNull();
      expect(screen.getByTestId("pay-invoice-3-btn")).toBeInTheDocument();
      expect(screen.getByTestId("pay-invoice-4-btn")).toBeInTheDocument();
      unmount();

      // ClientFinanceView fallback also matches backend rules (totalInvoiced includes cancelled, paidAmount excludes cancelled, outstanding omits cancelled/paid)
      const { unmount: unmountClient } = render(
        <MemoryRouter>
          <ClientFinanceView projects={[]} invoices={MIXED_INVOICES} payments={[]} financeSummary={null} />
        </MemoryRouter>,
      );
      expect(screen.getByText("₹10.0L")).toBeInTheDocument();
      expect(screen.getAllByText("₹3.0L").length).toBeGreaterThanOrEqual(1);
      expect(screen.getByText("₹2.0L")).toBeInTheDocument();
      unmountClient();

      // ProjectPaymentsTab also hides Pay for paid & cancelled
      vi.stubGlobal(
        "fetch",
        vi.fn(async (url) => {
          if (String(url).includes("/invoices/")) {
            return jsonRes({ success: true, data: MIXED_INVOICES });
          }
          return jsonRes({ success: true, data: [] });
        }),
      );
      render(
        <MemoryRouter>
          <ProjectPaymentsTab projectId={7} />
        </MemoryRouter>,
      );

      await waitFor(() => {
        expect(screen.getByTestId("pay-invoice-3-btn")).toBeInTheDocument();
      });
      expect(screen.queryByTestId("pay-invoice-1-btn")).toBeNull();
      expect(screen.queryByTestId("pay-invoice-2-btn")).toBeNull();
      expect(screen.getByTestId("pay-invoice-4-btn")).toBeInTheDocument();
    });
  });

  // ── 3. Pagination (F3-03) ────────────────────────────────────────────────
  describe("Complete Finance pagination (F3-03)", () => {
    it("follows absolute & relative next links across >20 invoices, deleted invoices, expenses, and payments with deduplication", async () => {
      const fetchMock = vi.fn(async (url) => {
        const u = String(url);
        if (u.includes("/api/invoices/deleted/")) {
          if (u.includes("page=2")) {
            return jsonRes({
              success: true,
              count: 25,
              next: null,
              data: makeInvoiceList(20, 6).map((i) => ({ ...i, isDeleted: true })), // id 20 overlaps with page 1
            });
          }
          return jsonRes({
            success: true,
            count: 25,
            next: "/api/invoices/deleted/?page=2",
            data: makeInvoiceList(1, 20).map((i) => ({ ...i, isDeleted: true })),
          });
        }
        if (u.includes("/api/invoices/")) {
          if (u.includes("page=2")) {
            return jsonRes({ success: true, count: 24, next: null, data: makeInvoiceList(20, 5) });
          }
          return jsonRes({
            success: true,
            count: 24,
            next: "http://localhost:8000/api/invoices/?page=2",
            data: makeInvoiceList(1, 20),
          });
        }
        if (u.includes("/api/expenses/")) {
          const isDeleted = u.includes("/deleted/");
          if (u.includes("page=2")) {
            return jsonRes({
              success: true,
              next: null,
              data: Array.from({ length: 5 }, (_, i) => ({ id: 21 + i, description: `Exp ${21 + i}`, amount: 100, isDeleted })),
            });
          }
          return jsonRes({
            success: true,
            next: isDeleted ? "/api/expenses/deleted/?page=2" : "/api/expenses/?page=2",
            data: Array.from({ length: 20 }, (_, i) => ({ id: 1 + i, description: `Exp ${1 + i}`, amount: 100, isDeleted })),
          });
        }
        if (u.includes("/api/payments/")) {
          const isDeleted = u.includes("/deleted/");
          if (u.includes("page=2")) {
            return jsonRes({
              success: true,
              next: null,
              data: Array.from({ length: 3 }, (_, i) => ({ id: 21 + i, reference: `PAY-${21 + i}`, amount: 500, isDeleted })),
            });
          }
          return jsonRes({
            success: true,
            next: isDeleted ? "/api/payments/deleted/?page=2" : "/api/payments/?page=2",
            data: Array.from({ length: 20 }, (_, i) => ({ id: 1 + i, reference: `PAY-${1 + i}`, amount: 500, isDeleted })),
          });
        }
        return jsonRes({ success: true, data: [] });
      });
      vi.stubGlobal("fetch", fetchMock);

      const invoices = await getInvoices();
      expect(invoices).toHaveLength(24);
      expect(invoices[23].id).toBe(24);

      const deletedInvoices = await getDeletedInvoices();
      expect(deletedInvoices).toHaveLength(25);

      const expenses = await getExpenses();
      expect(expenses).toHaveLength(25);
      const deletedExpenses = await getDeletedExpenses();
      expect(deletedExpenses).toHaveLength(25);

      const payments = await getPayments();
      expect(payments).toHaveLength(23);
      const deletedPayments = await getDeletedPayments();
      expect(deletedPayments).toHaveLength(23);
    });

    it("guards against next URL cycles, honors explicit page param, and propagates page 2 errors", async () => {
      // Cycle test: page 1 -> page 2 -> page 1
      const cycleFetch = vi.fn(async (url) => {
        const u = String(url);
        if (u.includes("page=2")) {
          return jsonRes({
            success: true,
            next: "/api/invoices/",
            data: makeInvoiceList(21, 2),
          });
        }
        return jsonRes({
          success: true,
          next: "/api/invoices/?page=2",
          data: makeInvoiceList(1, 20),
        });
      });
      vi.stubGlobal("fetch", cycleFetch);

      const cycled = await getInvoices();
      expect(cycled).toHaveLength(22);
      expect(cycleFetch).toHaveBeenCalledTimes(2);

      // Explicit page param stops after 1 call
      cycleFetch.mockClear();
      const singlePage = await getInvoices({ page: 2 });
      expect(singlePage).toHaveLength(2);
      expect(cycleFetch).toHaveBeenCalledTimes(1);

      // Page 2 error propagates instead of silently returning page 1
      vi.stubGlobal(
        "fetch",
        vi.fn(async (url) => {
          if (String(url).includes("page=2")) {
            return jsonRes({ detail: "Page 2 error" }, 500);
          }
          return jsonRes({ success: true, next: "/api/invoices/?page=2", data: makeInvoiceList(1, 20) });
        }),
      );
      await expect(getInvoices()).rejects.toMatchObject({ status: 500 });
    });
  });

  // ── 4. Restore Response, Summary Refresh & Error UI (F3-09) ──────────────
  describe("Restore handling, summary refresh & Recycle Bin errors (F3-09)", () => {
    it("preserves unwrapped restore fields, refreshes summary after restore/delete, and rejects failed mutations without false updates", async () => {
      let summaryCallCount = 0;
      let inv50Restored = false;
      const restoredInv50 = {
        id: 50,
        projectId: 7,
        projectName: "Villa Seven",
        clientName: "Acme Corp",
        invoiceNumber: "INV-50-UPDATED",
        amount: "150000.00",
        dueDate: "2026-12-20",
        status: "paid",
        isDeleted: false,
      };

      const fetchMock = vi.fn(async (url, opts = {}) => {
        const method = (opts.method || "GET").toUpperCase();
        const u = String(url);

        if (u.includes("/api/finance/summary/")) {
          summaryCallCount += 1;
          const paidAmount = summaryCallCount >= 2 ? "450000.00" : "300000.00";
          return jsonRes({
            success: true,
            data: {
              invoiceTotal: paidAmount,
              expenseTotal: "100000.00",
              paymentTotal: paidAmount,
              paidAmount,
              outstandingAmount: "0.00",
              pendingInvoiceTotal: "0.00",
              overdueInvoiceCount: 0,
              overdueInvoiceAmount: "0.00",
              projects: [],
            },
          });
        }
        if (u.includes("/api/invoices/50/restore/") && method === "POST") {
          inv50Restored = true;
          return jsonRes({ success: true, data: restoredInv50 });
        }
        if (u.match(/\/api\/invoices\/60\/?$/) && method === "DELETE") {
          return jsonRes({ detail: "Active payment blocks deletion." }, 400);
        }
        if (u.includes("/api/invoices/deleted/")) {
          return jsonRes({
            success: true,
            data: inv50Restored
              ? []
              : [
                {
                  id: 50,
                  projectId: 7,
                  invoiceNumber: "INV-50-OLD",
                  amount: "150000.00",
                  status: "pending",
                  isDeleted: true,
                  deletedAt: "2026-10-01",
                },
              ],
          });
        }
        if (u.includes("/api/invoices/")) {
          return jsonRes({
            success: true,
            data: inv50Restored
              ? [restoredInv50, { id: 60, projectId: 7, invoiceNumber: "INV-60", amount: "10000.00", status: "pending" }]
              : [{ id: 60, projectId: 7, invoiceNumber: "INV-60", amount: "10000.00", status: "pending" }],
          });
        }
        return jsonRes({ success: true, data: [] });
      });
      vi.stubGlobal("fetch", fetchMock);

      const { unmount } = render(
        <MemoryRouter initialEntries={["/finance"]}>
          <FinancePage />
        </MemoryRouter>,
      );

      await waitFor(() => {
        expect(screen.getByText("₹3.0L")).toBeInTheDocument();
      });

      // Failed delete keeps item in active list and does NOT refresh summary
      fireEvent.click(screen.getByTestId("delete-invoice-60-btn"));
      await waitFor(() => expect(screen.getByTestId("confirm-delete-btn")).toBeInTheDocument());
      fireEvent.click(screen.getByTestId("confirm-delete-btn"));
      await waitFor(() => expect(screen.getByText("Active payment blocks deletion.")).toBeInTheDocument());
      expect(summaryCallCount).toBe(1);
      fireEvent.click(screen.getByRole("button", { name: "Cancel" }));

      // Switch to Recycle Bin & restore INV-50 -> summary refreshed and server-updated INV-50-UPDATED shown!
      fireEvent.mouseDown(screen.getByTestId("tab-mode-recycle-bin"));
      fireEvent.click(screen.getByTestId("tab-mode-recycle-bin"));
      await waitFor(() => expect(screen.getByTestId("restore-invoice-50-btn")).toBeInTheDocument());

      fireEvent.click(screen.getByTestId("restore-invoice-50-btn"));
      await waitFor(() => expect(screen.getByTestId("confirm-restore-btn")).toBeInTheDocument());
      fireEvent.click(screen.getByTestId("confirm-restore-btn"));

      await waitFor(() => {
        expect(screen.getByText("₹4.5L")).toBeInTheDocument();
      });
      expect(summaryCallCount).toBeGreaterThanOrEqual(2);

      // Switch back to Active -> restored row reflects server-returned INV-50-UPDATED & paid
      fireEvent.mouseDown(screen.getByTestId("tab-mode-active"));
      fireEvent.click(screen.getByTestId("tab-mode-active"));
      await waitFor(() => {
        expect(screen.getByText("INV-50-UPDATED")).toBeInTheDocument();
      });
      unmount();

      // Standalone FinanceClient test without parent onRefresh proves local handler directly consumes unwrapped restore response
      inv50Restored = false;
      render(
        <MemoryRouter>
          <FinanceClient projects={[]} invoices={[]} expenses={[]} payments={[]} />
        </MemoryRouter>,
      );
      fireEvent.mouseDown(screen.getByTestId("tab-mode-recycle-bin"));
      fireEvent.click(screen.getByTestId("tab-mode-recycle-bin"));
      await waitFor(() => expect(screen.getByTestId("restore-invoice-50-btn")).toBeInTheDocument());
      fireEvent.click(screen.getByTestId("restore-invoice-50-btn"));
      await waitFor(() => expect(screen.getByTestId("confirm-restore-btn")).toBeInTheDocument());
      fireEvent.click(screen.getByTestId("confirm-restore-btn"));
      await waitFor(() => expect(screen.queryByTestId("confirm-restore-btn")).toBeNull());
      fireEvent.mouseDown(screen.getByTestId("tab-mode-active"));
      fireEvent.click(screen.getByTestId("tab-mode-active"));
      await waitFor(() => {
        expect(screen.getByText("INV-50-UPDATED")).toBeInTheDocument();
      });
    });

    it("renders Recycle Bin error state with Retry while preserving active tab & mode", async () => {
      let failDeleted = true;
      vi.stubGlobal(
        "fetch",
        vi.fn(async (url) => {
          const u = String(url);
          if (u.includes("/deleted/")) {
            if (failDeleted) {
              return jsonRes({ detail: "Recycle bin service timeout" }, 500);
            }
            if (u.includes("/expenses/deleted/")) {
              return jsonRes({ success: true, data: [{ id: 88, description: "Recovered Cement", amount: 5000, isDeleted: true }] });
            }
            return jsonRes({ success: true, data: [] });
          }
          return jsonRes({ success: true, data: [] });
        }),
      );

      render(
        <MemoryRouter>
          <FinanceClient projects={[]} invoices={[]} expenses={[]} payments={[]} />
        </MemoryRouter>,
      );

      fireEvent.mouseDown(screen.getByTestId("tab-expenses"));
      fireEvent.click(screen.getByTestId("tab-expenses"));
      fireEvent.mouseDown(screen.getByTestId("tab-mode-recycle-bin"));
      fireEvent.click(screen.getByTestId("tab-mode-recycle-bin"));

      await waitFor(() => {
        expect(screen.getByTestId("finance-recycle-bin-error")).toBeInTheDocument();
      });
      expect(screen.getByText("Recycle bin service timeout")).toBeInTheDocument();

      failDeleted = false;
      fireEvent.click(screen.getByTestId("retry-recycle-bin-btn"));

      await waitFor(() => {
        expect(screen.getByText("Recovered Cement")).toBeInTheDocument();
      });
    });

    it("refreshes ProjectDetailPage Financial Snapshot after ProjectPaymentsTab mutations", async () => {
      let summaryReads = 0;
      vi.stubGlobal(
        "fetch",
        vi.fn(async (url, opts = {}) => {
          const method = (opts.method || "GET").toUpperCase();
          const u = String(url);
          if (u.includes("/api/projects/7/finance-summary/")) {
            summaryReads += 1;
            const amount = summaryReads >= 2 ? "600000.00" : "250000.00";
            return jsonRes({
              success: true,
              data: {
                invoiceTotal: amount,
                expenseTotal: "0.00",
                paymentTotal: "0.00",
                paidAmount: "0.00",
                outstandingAmount: amount,
                pendingInvoiceTotal: amount,
                overdueInvoiceCount: 0,
                overdueInvoiceAmount: "0.00",
              },
            });
          }
          if (u.match(/\/api\/projects\/7\/?$/) && method === "GET") {
            return jsonRes({ success: true, data: { id: 7, name: "Villa Seven", budget: "1000000.00", status: "in_progress" } });
          }
          if (u.includes("/api/projects/7/invoices/") && method === "POST") {
            return jsonRes({ success: true, data: { id: 91, projectId: 7, invoiceNumber: "INV-91", amount: "350000.00", status: "pending" } }, 201);
          }
          if (u.match(/\/api\/invoices\/90\/?$/) && method === "DELETE") {
            return jsonRes({ success: true });
          }
          if (u.includes("/api/projects/7/invoices/") && method === "GET") {
            return jsonRes({
              success: true,
              data: [{ id: 90, projectId: 7, invoiceNumber: "INV-90", amount: "250000.00", status: "pending", issuedDate: "2026-10-01", dueDate: "2026-11-01" }],
            });
          }
          return jsonRes({ success: true, data: [] });
        }),
      );

      render(
        <MemoryRouter initialEntries={["/app/projects/7?tab=payments"]}>
          <Routes>
            <Route path="/app/projects/:id" element={<ProjectDetailPage />} />
          </Routes>
        </MemoryRouter>,
      );

      await waitFor(() => {
        expect(screen.getByTestId("delete-invoice-90-btn")).toBeInTheDocument();
      });
      const initialCalls = summaryReads;
      expect(initialCalls).toBe(1);

      fireEvent.click(screen.getByTestId("delete-invoice-90-btn"));
      await waitFor(() => expect(screen.getByRole("button", { name: "Move to Recycle Bin" })).toBeInTheDocument());
      fireEvent.click(screen.getByRole("button", { name: "Move to Recycle Bin" }));

      await waitFor(() => {
        expect(summaryReads).toBe(2);
      });
    });
  });

  // ── 5. Permanent Delete Founder Guard Parity (F3-M1) ─────────────────────
  describe("Founder-only permanent delete guards across invoices, expenses & payments", () => {
    it("allows active Founder #1 and #2 (both explicit actor and auth fallback) and rejects non-Founders with zero fetch calls", async () => {
      const fetchMock = vi.fn(async () => jsonRes({ success: true }));
      vi.stubGlobal("fetch", fetchMock);

      // Explicit Founder #1 & #2
      for (const f of [makeFounder(1), makeFounder(2)]) {
        await expect(permanentDeleteInvoiceRecord(10, { actor: f })).resolves.toBeTruthy();
        await expect(permanentDeleteExpenseRecord(11, { actor: f })).resolves.toBeTruthy();
        await expect(permanentDeletePaymentRecord(12, { actor: f })).resolves.toBeTruthy();
      }
      expect(fetchMock).toHaveBeenCalledTimes(6);

      // Omitted actor falls back to getAuthUser() -> allowed for authenticated Founder #1 and #2
      fetchMock.mockClear();
      setAuth({ token: "tok", user: makeFounder(2) });
      await expect(permanentDeleteInvoiceRecord(10)).resolves.toBeTruthy();
      await expect(permanentDeleteExpenseRecord(11)).resolves.toBeTruthy();
      await expect(permanentDeletePaymentRecord(12)).resolves.toBeTruthy();
      expect(fetchMock).toHaveBeenCalledTimes(3);

      // Denied actors -> ApiError 403 and zero fetch calls
      fetchMock.mockClear();
      const deniedActors = [
        makeAdmin(),
        CLIENT_USER,
        DEPRECATED_CO_FOUNDER,
        null,
        { ...makeFounder(1), isActive: false },
        "founder",
        [],
        { role: "unknown" },
      ];
      for (const actor of deniedActors) {
        await expect(permanentDeleteInvoiceRecord(10, { actor })).rejects.toMatchObject({ name: "ApiError", status: 403 });
        await expect(permanentDeleteExpenseRecord(11, { actor })).rejects.toMatchObject({ name: "ApiError", status: 403 });
        await expect(permanentDeletePaymentRecord(12, { actor })).rejects.toMatchObject({ name: "ApiError", status: 403 });
      }
      expect(fetchMock).not.toHaveBeenCalled();

      // Omitted actor when authenticated as Admin also rejects locally
      setAuth({ token: "tok", user: makeAdmin() });
      await expect(permanentDeletePaymentRecord(12)).rejects.toBeInstanceOf(ApiError);
      expect(fetchMock).not.toHaveBeenCalled();
    });

    it("hides permanent delete UI for full Admin in FounderFinanceDashboard and passes Founder actor when confirmed", async () => {
      // Full Admin sees NO permanent delete buttons in Recycle Bin
      setAuth({ token: "tok", user: makeAdmin() });
      const fetchMock = vi.fn(async (url) => {
        if (String(url).includes("/api/invoices/deleted/")) {
          return jsonRes({ success: true, data: [{ id: 70, invoiceNumber: "INV-DEL", amount: "1000.00", isDeleted: true, deletedAt: "2026-10-01" }] });
        }
        return jsonRes({ success: true, data: [] });
      });
      vi.stubGlobal("fetch", fetchMock);

      const { unmount } = render(
        <MemoryRouter>
          <FinanceClient projects={[]} invoices={[]} expenses={[]} payments={[]} />
        </MemoryRouter>,
      );
      fireEvent.mouseDown(screen.getByTestId("tab-mode-recycle-bin"));
      fireEvent.click(screen.getByTestId("tab-mode-recycle-bin"));
      await waitFor(() => expect(screen.getByTestId("restore-invoice-70-btn")).toBeInTheDocument());
      expect(screen.queryByTestId("perm-delete-invoice-70-btn")).toBeNull();
      unmount();

      // Founder triggers permanent delete cleanly
      setAuth({ token: "tok", user: makeFounder(1) });
      render(
        <MemoryRouter>
          <FinanceClient projects={[]} invoices={[]} expenses={[]} payments={[]} />
        </MemoryRouter>,
      );
      fireEvent.mouseDown(screen.getByTestId("tab-mode-recycle-bin"));
      fireEvent.click(screen.getByTestId("tab-mode-recycle-bin"));
      await waitFor(() => expect(screen.getByTestId("perm-delete-invoice-70-btn")).toBeInTheDocument());
      fireEvent.click(screen.getByTestId("perm-delete-invoice-70-btn"));
      await waitFor(() => expect(screen.getByTestId("confirm-permanent-delete-btn")).toBeInTheDocument());
      fireEvent.click(screen.getByTestId("confirm-permanent-delete-btn"));

      await waitFor(() => {
        expect(
          fetchMock.mock.calls.some(([u, o]) => String(u).includes("/api/invoices/70/permanent/") && o?.method === "DELETE"),
        ).toBe(true);
      });
    });
  });
});
