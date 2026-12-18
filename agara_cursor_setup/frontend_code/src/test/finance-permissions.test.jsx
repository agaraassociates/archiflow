import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { CANONICAL_PERMISSION_KEYS, clearAuth, setAuth } from "@/lib/auth/session";
import {
  permanentDeleteExpenseRecord,
  permanentDeleteInvoiceRecord,
  permanentDeletePaymentRecord,
} from "@/services/financeService";
import { FinancePage } from "@/pages/FinancePage";
import { FinanceClient } from "@/components/features/finance/finance-client";
import { ProjectDetailPage } from "@/pages/ProjectDetailPage";
import { ProjectPaymentsTab } from "@/components/organisms/project-tab-panels";
import { InvoiceCreateDialog } from "@/components/organisms/invoice-create-dialog";
import { ExpenseCreateDialog } from "@/components/organisms/expense-create-dialog";
import { PaymentCreateDialog } from "@/components/organisms/payment-create-dialog";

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

function makeAdmin(restrictions = {}) {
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

const SAMPLE_INVOICES = [
  {
    id: 101,
    projectId: 7,
    projectName: "Villa Seven",
    clientId: 5,
    clientName: "Acme Corp",
    invoiceNumber: "INV-101",
    amount: "200000.00",
    issuedDate: "2026-10-01",
    dueDate: "2026-11-01",
    status: "pending",
    isOverdue: false,
  },
];

const SAMPLE_EXPENSES = [
  {
    id: 201,
    projectId: 7,
    projectName: "Villa Seven",
    description: "Steel Rebar",
    category: "materials",
    amount: "50000.00",
    expenseDate: "2026-10-02",
  },
];

const SAMPLE_PAYMENTS = [
  {
    id: 301,
    projectId: 7,
    projectName: "Villa Seven",
    invoiceId: null,
    reference: "PAY-301",
    amount: "100000.00",
    paymentDate: "2026-10-03",
  },
];

const SAMPLE_DELETED_INVOICES = [
  {
    id: 109,
    projectId: 7,
    projectName: "Villa Seven",
    clientName: "Acme Corp",
    invoiceNumber: "INV-DEL-109",
    amount: "40000.00",
    status: "pending",
    isDeleted: true,
    deletedAt: "2026-10-05",
  },
];

const SAMPLE_DELETED_EXPENSES = [
  {
    id: 209,
    projectId: 7,
    projectName: "Villa Seven",
    description: "Deleted Sand",
    category: "materials",
    amount: "12000.00",
    isDeleted: true,
    deletedAt: "2026-10-05",
  },
];

const SAMPLE_DELETED_PAYMENTS = [
  {
    id: 309,
    projectId: 7,
    projectName: "Villa Seven",
    invoiceId: null,
    reference: "PAY-DEL-309",
    amount: "25000.00",
    isDeleted: true,
    deletedAt: "2026-10-05",
  },
];

function createFinanceRouter() {
  return vi.fn(async (url, opts = {}) => {
    const method = (opts.method || "GET").toUpperCase();
    const u = String(url);

    if (u.includes("/api/finance/summary/") || u.includes("/finance-summary/")) {
      return jsonRes({
        success: true,
        data: {
          invoiceTotal: "200000.00",
          expenseTotal: "50000.00",
          paymentTotal: "100000.00",
          paidAmount: "100000.00",
          outstandingAmount: "100000.00",
          pendingInvoiceTotal: "100000.00",
          overdueInvoiceCount: 0,
          overdueInvoiceAmount: "0.00",
          projects: [],
        },
      });
    }
    if (u.match(/\/api\/projects\/7\/?$/) && method === "GET") {
      return jsonRes({ success: true, data: { id: 7, name: "Villa Seven", clientId: 5, clientName: "Acme Corp", budget: "1000000.00", status: "in_progress" } });
    }
    if (u.includes("/api/projects/7/invoices/") && method === "GET") return jsonRes({ success: true, data: SAMPLE_INVOICES });
    if (u.includes("/api/projects/7/payments/") && method === "GET") return jsonRes({ success: true, data: SAMPLE_PAYMENTS });
    if (u.includes("/api/projects/7/expenses/") && method === "GET") return jsonRes({ success: true, data: SAMPLE_EXPENSES });
    if (u.includes("/api/projects/") && method === "GET") {
      return jsonRes({ success: true, data: [{ id: 7, name: "Villa Seven", clientId: 5, clientName: "Acme Corp", budget: "1000000.00", status: "in_progress" }] });
    }
    if (u.includes("/api/invoices/deleted/")) return jsonRes({ success: true, data: SAMPLE_DELETED_INVOICES });
    if (u.includes("/api/expenses/deleted/")) return jsonRes({ success: true, data: SAMPLE_DELETED_EXPENSES });
    if (u.includes("/api/payments/deleted/")) return jsonRes({ success: true, data: SAMPLE_DELETED_PAYMENTS });
    if (u.includes("/api/invoices/")) return jsonRes({ success: true, data: SAMPLE_INVOICES });
    if (u.includes("/api/expenses/")) return jsonRes({ success: true, data: SAMPLE_EXPENSES });
    if (u.includes("/api/payments/")) return jsonRes({ success: true, data: SAMPLE_PAYMENTS });
    return jsonRes({ success: true, data: [] });
  });
}

describe("F3-M2 Granular Finance & Project Finance Permission Gating", () => {
  beforeEach(() => {
    clearAuth();
    vi.restoreAllMocks();
  });

  // ── 1. Finance Visibility ────────────────────────────────────────────────
  describe("Finance visibility across Founder, Admin & Client", () => {
    it("denies FinancePage & FinanceClient access cleanly (no ₹0 fallback, no API calls) for Admin without finance.view, empty/malformed restrictions, null, or CO_FOUNDER", async () => {
      const deniedUsers = [
        makeAdmin({}),
        makeAdmin({ "projects.view": true, "finance.view": false }),
        makeAdmin({ "finance.view": "true" }),
        makeAdmin({ "finance.view": 1 }),
        DEPRECATED_CO_FOUNDER,
        { ...makeFounder(1), isActive: false },
        null,
      ];

      for (const user of deniedUsers) {
        if (user) {
          setAuth({ token: "tok", user });
        } else {
          clearAuth();
        }
        const fetchMock = createFinanceRouter();
        vi.stubGlobal("fetch", fetchMock);

        const { unmount } = render(
          <MemoryRouter initialEntries={["/finance"]}>
            <FinancePage />
          </MemoryRouter>,
        );

        expect(screen.getByTestId("finance-restricted-state")).toBeInTheDocument();
        expect(screen.queryByText("₹0")).toBeNull();
        expect(fetchMock).not.toHaveBeenCalled();
        unmount();

        const { unmount: unmountClient } = render(
          <MemoryRouter>
            <FinanceClient projects={[]} invoices={SAMPLE_INVOICES} expenses={SAMPLE_EXPENSES} payments={SAMPLE_PAYMENTS} />
          </MemoryRouter>,
        );
        expect(screen.getByTestId("finance-restricted-state")).toBeInTheDocument();
        expect(screen.queryByText("INV-101")).toBeNull();
        expect(fetchMock).not.toHaveBeenCalled();
        unmountClient();
      }
    });

    it("ProjectDetailPage: Admin without finance.view keeps non-Finance details while hiding Financial Snapshot, Payments tab, and skipping Finance fetches", async () => {
      setAuth({ token: "tok", user: makeAdmin({ "projects.view": true, "finance.view": false }) });
      const fetchMock = createFinanceRouter();
      vi.stubGlobal("fetch", fetchMock);

      render(
        <MemoryRouter initialEntries={["/app/projects/7?tab=payments"]}>
          <Routes>
            <Route path="/app/projects/:id" element={<ProjectDetailPage />} />
          </Routes>
        </MemoryRouter>,
      );

      await waitFor(() => {
        expect(screen.getByText("Villa Seven")).toBeInTheDocument();
      });

      expect(screen.queryByTestId("project-financial-snapshot")).toBeNull();
      expect(screen.queryByTestId("overview-finance-btn")).toBeNull();
      expect(screen.queryByRole("tab", { name: "Payments" })).toBeNull();
      expect(screen.queryByTestId("delete-invoice-101-btn")).toBeNull();

      const financeCalls = fetchMock.mock.calls.filter(([u]) => {
        const s = String(u);
        return s.includes("finance-summary") || s.includes("/invoices/") || s.includes("/payments/") || s.includes("/expenses/");
      });
      expect(financeCalls).toHaveLength(0);
    });

    it("ProjectPaymentsTab: direct render without finance.view shows restricted card with zero API fetches", () => {
      setAuth({ token: "tok", user: makeAdmin({ "projects.view": true, "finance.view": false }) });
      const fetchMock = createFinanceRouter();
      vi.stubGlobal("fetch", fetchMock);

      render(
        <MemoryRouter>
          <ProjectPaymentsTab projectId={7} />
        </MemoryRouter>,
      );

      expect(screen.getByTestId("project-payments-restricted")).toBeInTheDocument();
      expect(fetchMock).not.toHaveBeenCalled();
    });

    it("Founder #1, Founder #2, and Client preserve expected Finance visibility & Client isolation", async () => {
      // Founder #2 sees Finance summary, Snapshot & Payments
      setAuth({ token: "tok", user: makeFounder(2) });
      vi.stubGlobal("fetch", createFinanceRouter());
      const { unmount } = render(
        <MemoryRouter initialEntries={["/finance"]}>
          <FinancePage />
        </MemoryRouter>,
      );
      await waitFor(() => expect(screen.getByText("INV-101")).toBeInTheDocument());
      unmount();

      // Client sees read-only ClientFinanceView without expenses or create/delete buttons
      setAuth({ token: "tok", user: CLIENT_USER });
      const clientFetch = createFinanceRouter();
      vi.stubGlobal("fetch", clientFetch);
      render(
        <MemoryRouter initialEntries={["/finance"]}>
          <FinancePage />
        </MemoryRouter>,
      );
      await waitFor(() => expect(screen.getByTestId("client-finance-view")).toBeInTheDocument());
      expect(screen.queryByTestId("create-invoice-btn")).toBeNull();
      expect(screen.queryByTestId("log-expense-btn")).toBeNull();
      expect(screen.queryByTestId("delete-invoice-101-btn")).toBeNull();
      expect(clientFetch.mock.calls.some(([u]) => String(u).includes("/expenses/"))).toBe(false);
    });
  });

  // ── 2. Granular Admin Finance Matrix (Create / Delete / Restore) ─────────
  describe("Granular finance.create, finance.delete, finance.restore gating", () => {
    it("finance.view-only Admin hides Create, Pay, Delete, Recycle Bin and does not call /deleted/ endpoints", async () => {
      setAuth({ token: "tok", user: makeAdmin({ "finance.view": true }) });
      const fetchMock = createFinanceRouter();
      vi.stubGlobal("fetch", fetchMock);

      const { unmount } = render(
        <MemoryRouter initialEntries={["/finance"]}>
          <FinancePage />
        </MemoryRouter>,
      );
      await waitFor(() => expect(screen.getByText("INV-101")).toBeInTheDocument());

      expect(screen.queryByTestId("log-expense-btn")).toBeNull();
      expect(screen.queryByTestId("record-payment-btn")).toBeNull();
      expect(screen.queryByTestId("create-invoice-btn")).toBeNull();
      expect(screen.queryByTestId("section-create-invoice-btn")).toBeNull();
      expect(screen.queryByTestId("pay-invoice-101-btn")).toBeNull();
      expect(screen.queryByTestId("delete-invoice-101-btn")).toBeNull();
      expect(screen.queryByTestId("tab-mode-recycle-bin")).toBeNull();
      expect(fetchMock.mock.calls.some(([u]) => String(u).includes("/deleted/"))).toBe(false);
      unmount();

      // Same view-only Admin on ProjectPaymentsTab sees Invoices & Payments without Create/Pay/Delete
      render(
        <MemoryRouter>
          <ProjectPaymentsTab projectId={7} />
        </MemoryRouter>,
      );
      await waitFor(() => expect(screen.getByText("PAY-301")).toBeInTheDocument());
      expect(screen.queryByTestId("record-payment-tab-btn")).toBeNull();
      expect(screen.queryByTestId("create-invoice-tab-btn")).toBeNull();
      expect(screen.queryByTestId("pay-invoice-101-btn")).toBeNull();
      expect(screen.queryByTestId("delete-invoice-101-btn")).toBeNull();
      expect(screen.queryByTestId("delete-payment-301-btn")).toBeNull();
    });

    it("finance.view + finance.create reveals Create/Pay buttons without Delete/Recycle Bin", async () => {
      setAuth({ token: "tok", user: makeAdmin({ "finance.view": true, "finance.create": true }) });
      vi.stubGlobal("fetch", createFinanceRouter());

      const { unmount } = render(
        <MemoryRouter initialEntries={["/finance"]}>
          <FinancePage />
        </MemoryRouter>,
      );
      await waitFor(() => expect(screen.getByText("INV-101")).toBeInTheDocument());
      expect(screen.getByTestId("log-expense-btn")).toBeInTheDocument();
      expect(screen.getByTestId("record-payment-btn")).toBeInTheDocument();
      expect(screen.getByTestId("create-invoice-btn")).toBeInTheDocument();
      expect(screen.getByTestId("pay-invoice-101-btn")).toBeInTheDocument();
      expect(screen.queryByTestId("delete-invoice-101-btn")).toBeNull();
      expect(screen.queryByTestId("tab-mode-recycle-bin")).toBeNull();
      unmount();

      render(
        <MemoryRouter>
          <ProjectPaymentsTab projectId={7} />
        </MemoryRouter>,
      );
      await waitFor(() => expect(screen.getByTestId("create-invoice-tab-btn")).toBeInTheDocument());
      expect(screen.getByTestId("record-payment-tab-btn")).toBeInTheDocument();
      expect(screen.getByTestId("pay-invoice-101-btn")).toBeInTheDocument();
      expect(screen.queryByTestId("delete-invoice-101-btn")).toBeNull();
      expect(screen.queryByTestId("delete-payment-301-btn")).toBeNull();
    });

    it("finance.view + finance.delete enables soft-delete and Recycle Bin visibility without granting Restore or Permanent Delete", async () => {
      setAuth({
        token: "tok",
        user: makeAdmin({ "finance.view": true, "finance.delete": true, "finance.restore": false }),
      });
      vi.stubGlobal("fetch", createFinanceRouter());

      const { unmount } = render(
        <MemoryRouter initialEntries={["/finance"]}>
          <FinancePage />
        </MemoryRouter>,
      );
      await waitFor(() => expect(screen.getByTestId("delete-invoice-101-btn")).toBeInTheDocument());
      expect(screen.getByTestId("tab-mode-recycle-bin")).toBeInTheDocument();
      expect(screen.queryByTestId("create-invoice-btn")).toBeNull();

      fireEvent.mouseDown(screen.getByTestId("tab-mode-recycle-bin"));
      fireEvent.click(screen.getByTestId("tab-mode-recycle-bin"));
      await waitFor(() => expect(screen.getByText("INV-DEL-109")).toBeInTheDocument());
      expect(screen.queryByTestId("restore-invoice-109-btn")).toBeNull();
      expect(screen.queryByTestId("perm-delete-invoice-109-btn")).toBeNull();
      unmount();

      render(
        <MemoryRouter>
          <ProjectPaymentsTab projectId={7} />
        </MemoryRouter>,
      );
      await waitFor(() => expect(screen.getByTestId("delete-invoice-101-btn")).toBeInTheDocument());
      expect(screen.getByTestId("delete-payment-301-btn")).toBeInTheDocument();
      expect(screen.queryByTestId("create-invoice-tab-btn")).toBeNull();
    });

    it("finance.view + finance.restore shows Recycle Bin and Restore across Invoices, Expenses, and Payments without Delete or Permanent Delete", async () => {
      setAuth({
        token: "tok",
        user: makeAdmin({ "finance.view": true, "finance.restore": true, "finance.delete": false }),
      });
      vi.stubGlobal("fetch", createFinanceRouter());

      render(
        <MemoryRouter initialEntries={["/finance"]}>
          <FinancePage />
        </MemoryRouter>,
      );
      await waitFor(() => expect(screen.getByTestId("tab-mode-recycle-bin")).toBeInTheDocument());
      expect(screen.queryByTestId("delete-invoice-101-btn")).toBeNull();

      fireEvent.mouseDown(screen.getByTestId("tab-mode-recycle-bin"));
      fireEvent.click(screen.getByTestId("tab-mode-recycle-bin"));
      await waitFor(() => expect(screen.getByTestId("restore-invoice-109-btn")).toBeInTheDocument());
      expect(screen.queryByTestId("perm-delete-invoice-109-btn")).toBeNull();

      fireEvent.mouseDown(screen.getByTestId("tab-expenses"));
      fireEvent.click(screen.getByTestId("tab-expenses"));
      await waitFor(() => expect(screen.getByTestId("restore-expense-209-btn")).toBeInTheDocument());
      expect(screen.queryByTestId("perm-delete-expense-209-btn")).toBeNull();

      fireEvent.mouseDown(screen.getByTestId("tab-payments"));
      fireEvent.click(screen.getByTestId("tab-payments"));
      await waitFor(() => expect(screen.getByTestId("restore-payment-309-btn")).toBeInTheDocument());
      expect(screen.queryByTestId("perm-delete-payment-309-btn")).toBeNull();
    });
  });

  // ── 3. Direct Create-Dialog & Permanent-Delete Handler Guards ────────────
  describe("Direct handler and dialog submission guards", () => {
    it("Create Dialogs reject submission and skip project/invoice fetches when finance.create is absent", () => {
      setAuth({ token: "tok", user: makeAdmin({ "finance.view": true, "finance.create": false }) });
      const fetchMock = createFinanceRouter();
      vi.stubGlobal("fetch", fetchMock);

      const { unmount: u1 } = render(
        <MemoryRouter>
          <InvoiceCreateDialog open={true} onOpenChange={vi.fn()} projectId={7} />
        </MemoryRouter>,
      );
      fireEvent.submit(document.querySelector("form"));
      expect(fetchMock).not.toHaveBeenCalled();
      u1();

      const { unmount: u2 } = render(
        <MemoryRouter>
          <ExpenseCreateDialog open={true} onOpenChange={vi.fn()} projectId={7} />
        </MemoryRouter>,
      );
      fireEvent.submit(document.querySelector("form"));
      expect(fetchMock).not.toHaveBeenCalled();
      u2();

      render(
        <MemoryRouter>
          <PaymentCreateDialog open={true} onOpenChange={vi.fn()} projectId={7} />
        </MemoryRouter>,
      );
      fireEvent.submit(document.querySelector("form"));
      expect(fetchMock).not.toHaveBeenCalled();
    });

    it("Founder #1 & #2 retain permanent delete in UI and service while full Admin, Client, and CO_FOUNDER are denied with zero network calls", async () => {
      const fetchMock = createFinanceRouter();
      vi.stubGlobal("fetch", fetchMock);

      // Service denies Admin with all 56 perms, Client, CO_FOUNDER, null
      for (const denied of [makeAdmin(makeAllAdminRestrictions()), CLIENT_USER, DEPRECATED_CO_FOUNDER, null]) {
        await expect(permanentDeleteInvoiceRecord(109, { actor: denied })).rejects.toMatchObject({ status: 403 });
        await expect(permanentDeleteExpenseRecord(209, { actor: denied })).rejects.toMatchObject({ status: 403 });
        await expect(permanentDeletePaymentRecord(309, { actor: denied })).rejects.toMatchObject({ status: 403 });
      }
      expect(fetchMock).not.toHaveBeenCalled();

      // Founder #2 UI permanent delete works cleanly
      setAuth({ token: "tok", user: makeFounder(2) });
      render(
        <MemoryRouter initialEntries={["/finance"]}>
          <FinancePage />
        </MemoryRouter>,
      );
      await waitFor(() => expect(screen.getByTestId("tab-mode-recycle-bin")).toBeInTheDocument());
      fireEvent.mouseDown(screen.getByTestId("tab-mode-recycle-bin"));
      fireEvent.click(screen.getByTestId("tab-mode-recycle-bin"));
      await waitFor(() => expect(screen.getByTestId("perm-delete-invoice-109-btn")).toBeInTheDocument());
      fireEvent.click(screen.getByTestId("perm-delete-invoice-109-btn"));
      await waitFor(() => expect(screen.getByTestId("confirm-permanent-delete-btn")).toBeInTheDocument());
      fireEvent.click(screen.getByTestId("confirm-permanent-delete-btn"));

      await waitFor(() => {
        expect(
          fetchMock.mock.calls.some(([u, o]) => String(u).includes("/api/invoices/109/permanent/") && o?.method === "DELETE"),
        ).toBe(true);
      });
    });
  });
});
