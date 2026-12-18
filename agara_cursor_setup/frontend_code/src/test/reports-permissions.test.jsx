import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { toast } from "sonner";
import { CANONICAL_PERMISSION_KEYS, clearAuth, setAuth } from "@/lib/auth/session";
import { getAuthorizedNavItems } from "@/lib/constants";
import { buildRevenueChart, mapMaterialCostByCategory, mapReportProjects } from "@/lib/api/mappers/reports";
import { exportStudioReportPdf, fetchStudioReportsData } from "@/services/reportsService";
import { generateQuotationPdfRecord } from "@/services/quotationsService";
import { ReportsPage } from "@/pages/ReportsPage";
import { SettingsPage } from "@/pages/SettingsPage";
import { ReportsClient } from "@/components/features/reports/reports-client";
import { QuotationDetailActions } from "@/components/organisms/quotation-detail-actions";
import { SiteProgressPage } from "@/pages/SiteProgressPage";
import { Sidebar } from "@/components/organisms/sidebar";
import { CommandPalette } from "@/components/organisms/command-palette";

function makeFounder(slot = 1) {
  return {
    id: slot,
    email: `founder${slot}@agara.test`,
    firstName: slot === 1 ? "Adarsh" : "Meera",
    lastName: "Studio",
    name: slot === 1 ? "Adarsh Studio" : "Meera Studio",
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

function clickRadixTab(element) {
  fireEvent.mouseDown(element);
  fireEvent.click(element);
}

const PROJECT_SUMMARY_PAYLOAD = {
  success: true,
  report: {
    summary: { total_projects: 1, active_projects: 1 },
    projects: [
      {
        id: 7,
        name: "Villa Seven",
        client_id: 5,
        client_name: "Acme Corp",
        status: "in_progress",
        is_active: true,
        progress_percent: 60,
        milestone_summary: { total: 4, completed: 2, upcoming: 1, in_progress: 1, delayed: 0 },
      },
    ],
  },
};

const FINANCIAL_SUMMARY_PAYLOAD = {
  success: true,
  report: {
    summary: {
      invoice_total: "500000.00",
      expense_total: "120000.00",
      payment_total: "350000.00",
      paid_amount: "350000.00",
      outstanding_amount: "150000.00",
      overdue_invoice_count: 0,
      overdue_invoice_amount: "0.00",
    },
    projects: [
      {
        project_id: 7,
        project_name: "Villa Seven",
        client_id: 5,
        client_name: "Acme Corp",
        invoice_total: "500000.00",
        expense_total: "120000.00",
        payment_total: "350000.00",
        paid_amount: "350000.00",
        outstanding_amount: "150000.00",
        overdue_invoice_count: 0,
        overdue_invoice_amount: "0.00",
      },
    ],
  },
};

const BOQ_SUMMARY_PAYLOAD = {
  success: true,
  data: {
    summary: { totalBoqValue: "800000.00", projectCount: 1, itemCount: 5 },
    projects: [
      {
        projectId: 7,
        projectName: "Villa Seven",
        clientId: 5,
        clientName: "Acme Corp",
        boqTotal: "800000.00",
        itemCount: 5,
        categories: [
          { categoryId: 1, categoryName: "Flooring", floorAreaName: "Ground", total: "300000.00" },
        ],
      },
    ],
  },
};

function createReportsFetchMock(overrides = {}) {
  return vi.fn((url) => {
    const path = String(url);
    if (overrides[path]) {
      return Promise.resolve(overrides[path]);
    }
    if (path.startsWith("/api/reports/project-summary/")) {
      return Promise.resolve(jsonRes(PROJECT_SUMMARY_PAYLOAD));
    }
    if (path.startsWith("/api/reports/financial-summary/")) {
      return Promise.resolve(jsonRes(FINANCIAL_SUMMARY_PAYLOAD));
    }
    if (path.startsWith("/api/reports/boq-summary/")) {
      return Promise.resolve(jsonRes(BOQ_SUMMARY_PAYLOAD));
    }
    if (path.startsWith("/api/reports/client-portfolio/")) {
      return Promise.resolve(jsonRes({
        success: true,
        report: {
          summary: { total_clients: 1, total_projects: 1 },
          clients: [{ client_id: 5, client_name: "Acme Corp", project_count: 1, active_project_count: 1 }],
        },
      }));
    }
    if (path.startsWith("/api/reports/types/")) {
      return Promise.resolve(jsonRes({
        success: true,
        report_types: [
          { type: "financial-summary", label: "Financial Summary" },
          { type: "project-summary", label: "Project Summary" },
          { type: "boq-summary", label: "BOQ Summary" },
          { type: "client-portfolio", label: "Client Portfolio" },
        ],
      }));
    }
    if (path.startsWith("/api/invoices/")) {
      return Promise.resolve(jsonRes({
        results: [
          {
            id: 101,
            project: 7,
            invoice_number: "INV-101",
            amount: "350000.00",
            issued_date: "2026-10-05",
            due_date: "2026-10-20",
            status: "paid",
          },
        ],
        next: null,
      }));
    }
    if (path.startsWith("/api/expenses/")) {
      return Promise.resolve(jsonRes({
        results: [
          {
            id: 201,
            project: 7,
            description: "Cement",
            category: "materials",
            amount: "120000.00",
            expense_date: "2026-10-10",
          },
        ],
        next: null,
      }));
    }
    if (path.startsWith("/api/materials/")) {
      return Promise.resolve(jsonRes({
        results: [
          { id: 1, name: "Italian Marble", category_name: "Stone", current_price: 4500 },
        ],
        count: 1,
        next: null,
      }));
    }
    if (path.startsWith("/api/clients/")) {
      return Promise.resolve(jsonRes({ results: [{ id: 5, name: "Acme Corp" }], next: null }));
    }
    if (path.startsWith("/api/projects/")) {
      return Promise.resolve(jsonRes({ results: [{ id: 7, name: "Villa Seven", client: 5 }], next: null }));
    }
    return Promise.resolve(jsonRes({ success: true, data: [] }));
  });
}

describe("F3-M3 Reports & PDF Integration, Permission Gating & Mock Cleanup", () => {
  beforeEach(() => {
    clearAuth();
    vi.restoreAllMocks();
    vi.spyOn(toast, "error").mockImplementation(() => {});
    vi.spyOn(toast, "success").mockImplementation(() => {});
    vi.spyOn(toast, "info").mockImplementation(() => {});
  });

  describe("Reports Visibility & Access Control (reports.view)", () => {
    it("denies ReportsPage & ReportsClient cleanly with zero API calls for Admin without reports.view, Client, CO_FOUNDER, malformed restrictions, and null user", async () => {
      const fetchMock = createReportsFetchMock();
      vi.stubGlobal("fetch", fetchMock);

      const deniedActors = [
        null,
        makeAdmin({}),
        makeAdmin({ "reports.view": "true", "reports.export": true }),
        makeAdmin({ "reports.export": true, "finance.view": true, "materials.view": true }),
        { ...makeAdmin({ "reports.view": true }), isActive: false },
        CLIENT_USER,
        DEPRECATED_CO_FOUNDER,
      ];

      for (const actor of deniedActors) {
        if (actor) {
          setAuth({ token: "tok", user: actor });
        } else {
          clearAuth();
        }
        const { unmount } = render(
          <MemoryRouter>
            <ReportsPage />
          </MemoryRouter>,
        );
        expect(screen.getByTestId("reports-access-denied")).toBeInTheDocument();
        expect(screen.queryByTestId("reports-export-btn")).not.toBeInTheDocument();
        unmount();

        // Direct ReportsClient check also fails closed
        const { unmount: unmountClient } = render(
          <MemoryRouter>
            <ReportsClient
              dashboard={{ revenueChart: [{ month: "Oct", revenue: 1000, expenses: 200 }] }}
              projects={[{ id: 7, name: "Villa Seven", budget: 500000, profit: 300000 }]}
              materialCostByCategory={[{ category: "Stone", cost: 5 }]}
            />
          </MemoryRouter>,
        );
        expect(screen.getByTestId("reports-access-denied")).toBeInTheDocument();
        unmountClient();
      }

      expect(fetchMock).not.toHaveBeenCalled();

      await expect(fetchStudioReportsData({}, { actor: makeAdmin({}) })).rejects.toThrow(/permission/i);
      expect(fetchMock).not.toHaveBeenCalled();
    });

    it("grants Founder #1 & Founder #2 full Reports access across Revenue, Projects, Material Costs, Profit Trends & Export", async () => {
      for (const slot of [1, 2]) {
        const fetchMock = createReportsFetchMock();
        vi.stubGlobal("fetch", fetchMock);
        setAuth({ token: `founder-${slot}`, user: makeFounder(slot) });

        const { unmount } = render(
          <MemoryRouter>
            <ReportsPage />
          </MemoryRouter>,
        );

        await waitFor(() => {
          expect(screen.getByTestId("reports-tab-revenue")).toBeInTheDocument();
        });
        expect(screen.getByTestId("reports-tab-projects")).toBeInTheDocument();
        expect(screen.getByTestId("reports-tab-materials")).toBeInTheDocument();
        expect(screen.getByTestId("reports-tab-profit")).toBeInTheDocument();
        expect(screen.getByTestId("reports-export-btn")).toBeInTheDocument();
        // Vendor Performance mock tab must not exist
        expect(screen.queryByText(/Vendor Performance/i)).not.toBeInTheDocument();
        expect(screen.queryByText(/Kajaria/i)).not.toBeInTheDocument();
        unmount();
      }
    });
  });

  describe("Category Permissions: finance.view & materials.view", () => {
    it("reports.view without finance.view or materials.view views Projects safely while skipping all Finance & Materials API calls", async () => {
      const fetchMock = createReportsFetchMock();
      vi.stubGlobal("fetch", fetchMock);
      setAuth({
        token: "rep-only",
        user: makeAdmin({ "reports.view": true }),
      });

      render(
        <MemoryRouter>
          <ReportsPage />
        </MemoryRouter>,
      );

      await waitFor(() => {
        expect(screen.getByTestId("report-project-card-7")).toBeInTheDocument();
      });

      expect(screen.queryByTestId("reports-tab-revenue")).not.toBeInTheDocument();
      expect(screen.queryByTestId("reports-tab-profit")).not.toBeInTheDocument();
      expect(screen.queryByTestId("reports-tab-materials")).not.toBeInTheDocument();
      expect(screen.queryByTestId("reports-export-btn")).not.toBeInTheDocument();
      // Must NOT expose Budget / Profit labels or ₹0 fallbacks when finance.view is absent
      expect(screen.queryByText(/^Budget$/i)).not.toBeInTheDocument();
      expect(screen.queryByText(/^Profit$/i)).not.toBeInTheDocument();

      const calledUrls = fetchMock.mock.calls.map(([u]) => String(u));
      expect(calledUrls.some((u) => u.includes("/api/reports/project-summary/"))).toBe(true);
      expect(calledUrls.some((u) => u.includes("/api/reports/financial-summary/"))).toBe(false);
      expect(calledUrls.some((u) => u.includes("/api/reports/boq-summary/"))).toBe(false);
      expect(calledUrls.some((u) => u.includes("/api/invoices/"))).toBe(false);
      expect(calledUrls.some((u) => u.includes("/api/expenses/"))).toBe(false);
      expect(calledUrls.some((u) => u.includes("/api/materials/"))).toBe(false);
    });

    it("reports.view + materials.view loads Material Costs across pagination without Finance calls, and finance.view permits Finance sections", async () => {
      const fetchMock = vi.fn((url) => {
        const path = String(url);
        if (path.startsWith("/api/reports/project-summary/")) {
          return Promise.resolve(jsonRes(PROJECT_SUMMARY_PAYLOAD));
        }
        if (path === "/api/materials/?page=1") {
          return Promise.resolve(jsonRes({
            results: [{ id: 1, name: "Italian Marble", category_name: "Stone", current_price: 4500 }],
            count: 2,
            next: "http://localhost:8000/api/materials/?page=2",
          }));
        }
        if (path === "/api/materials/?page=2") {
          return Promise.resolve(jsonRes({
            results: [{ id: 2, name: "Teak Wood", category_name: "Timber", current_price: 3500 }],
            count: 2,
            next: null,
          }));
        }
        return Promise.resolve(jsonRes({ success: true }));
      });
      vi.stubGlobal("fetch", fetchMock);
      setAuth({
        token: "rep-mat",
        user: makeAdmin({ "reports.view": true, "materials.view": true }),
      });

      const { unmount } = render(
        <MemoryRouter>
          <ReportsPage />
        </MemoryRouter>,
      );

      await waitFor(() => {
        expect(screen.getByTestId("reports-tab-materials")).toBeInTheDocument();
      });
      expect(screen.queryByTestId("reports-tab-revenue")).not.toBeInTheDocument();
      expect(screen.queryByTestId("reports-tab-profit")).not.toBeInTheDocument();

      const calledUrls = fetchMock.mock.calls.map(([u]) => String(u));
      expect(calledUrls).toContain("/api/materials/?page=1");
      expect(calledUrls).toContain("/api/materials/?page=2");
      expect(calledUrls.some((u) => u.includes("/api/invoices/") || u.includes("/api/expenses/") || u.includes("/api/reports/financial-summary/"))).toBe(false);
      unmount();

      // Now grant finance.view + reports.view (without materials.view)
      const finFetchMock = createReportsFetchMock();
      vi.stubGlobal("fetch", finFetchMock);
      setAuth({
        token: "rep-fin",
        user: makeAdmin({ "reports.view": true, "finance.view": true }),
      });

      render(
        <MemoryRouter>
          <ReportsPage />
        </MemoryRouter>,
      );

      await waitFor(() => {
        expect(screen.getByTestId("reports-tab-revenue")).toBeInTheDocument();
      });
      expect(screen.getByTestId("reports-tab-profit")).toBeInTheDocument();
      expect(screen.queryByTestId("reports-tab-materials")).not.toBeInTheDocument();
      expect(finFetchMock.mock.calls.some(([u]) => String(u).includes("/api/materials/"))).toBe(false);
    });
  });

  describe("Report PDF Export (reports.export) & Error Handling", () => {
    it("enforces reports.export on UI, modal options, and service layer, blocking financial-summary without finance.view", async () => {
      const fetchMock = createReportsFetchMock();
      vi.stubGlobal("fetch", fetchMock);

      // 1. Admin without reports.export cannot invoke exportStudioReportPdf directly
      await expect(
        exportStudioReportPdf({
          reportType: "project-summary",
          clientId: 5,
          actor: makeAdmin({ "reports.view": true, "finance.view": true }),
        }),
      ).rejects.toThrow(/permission/i);
      expect(fetchMock).not.toHaveBeenCalled();

      // 2. ReportsClient direct fallback without onExport never shows fake success toast
      setAuth({
        token: "export-admin",
        user: makeAdmin({ "reports.view": true, "reports.export": true }),
      });
      const { unmount: unmountDirect } = render(
        <MemoryRouter>
          <ReportsClient projects={[{ id: 7, name: "Villa Seven" }]} />
        </MemoryRouter>,
      );
      fireEvent.click(screen.getByTestId("reports-export-btn"));
      expect(toast.success).not.toHaveBeenCalled();
      expect(toast.error).toHaveBeenCalled();
      unmountDirect();

      // 3. Admin with reports.export=true & finance.view=false cannot export financial-summary
      await expect(
        exportStudioReportPdf({
          reportType: "financial-summary",
          clientId: 5,
          actor: makeAdmin({ "reports.view": true, "reports.export": true }),
        }),
      ).rejects.toThrow(/Financial Summary/i);
      expect(fetchMock).not.toHaveBeenCalled();

      // 4. Permitted export flow opens valid secure_url cleanly
      const openSpy = vi.spyOn(window, "open").mockImplementation(() => null);
      fetchMock.mockImplementation((url, options = {}) => {
        if (String(url) === "/api/reports/project-summary/generate-pdf/" && options.method === "POST") {
          return Promise.resolve(
            jsonRes({
              success: true,
              result: {
                report_type: "project-summary",
                document_id: 55,
                document_name: "Project Summary - Acme Corp.pdf",
                secure_url: "https://cdn.example.com/reports/project-summary.pdf",
              },
            }, 201),
          );
        }
        return createReportsFetchMock()(url, options);
      });

      setAuth({
        token: "export-no-fin",
        user: makeAdmin({ "reports.view": true, "reports.export": true }),
      });
      render(
        <MemoryRouter>
          <ReportsPage />
        </MemoryRouter>,
      );

      await waitFor(() => {
        expect(screen.getByTestId("reports-export-btn")).toBeInTheDocument();
      });

      fireEvent.click(screen.getByTestId("reports-export-btn"));

      await waitFor(() => {
        expect(screen.getByTestId("report-type-select")).toBeInTheDocument();
      });
      // Financial Summary option is withheld when finance.view=false
      const typeSelect = screen.getByTestId("report-type-select");
      const optionValues = Array.from(typeSelect.querySelectorAll("option")).map((o) => o.value);
      expect(optionValues).not.toContain("financial-summary");
      expect(optionValues).toContain("project-summary");

      fireEvent.change(screen.getByLabelText(/Client/i), { target: { value: "5" } });
      fireEvent.click(screen.getByRole("button", { name: /Export PDF/i }));

      await waitFor(() => {
        expect(openSpy).toHaveBeenCalledWith(
          "https://cdn.example.com/reports/project-summary.pdf",
          "_blank",
          "noopener,noreferrer",
        );
      });
      expect(toast.success).toHaveBeenCalled();
    });

    it("surfaces actionable errors for missing/invalid PDF URLs without creating dummy Blobs or calling toast.success", async () => {
      const blobSpy = vi.spyOn(globalThis, "Blob");
      const openSpy = vi.spyOn(window, "open").mockImplementation(() => null);
      vi.stubGlobal(
        "fetch",
        vi.fn((url, options = {}) => {
          if (String(url) === "/api/reports/financial-summary/generate-pdf/" && options.method === "POST") {
            return Promise.resolve(
              jsonRes({
                success: true,
                result: {
                  report_type: "financial-summary",
                  document_id: 56,
                  document_name: "Broken.pdf",
                  secure_url: "javascript:alert(1)",
                },
              }, 201),
            );
          }
          return createReportsFetchMock()(url, options);
        }),
      );

      setAuth({ token: "founder-1", user: makeFounder(1) });

      await expect(
        exportStudioReportPdf({
          reportType: "financial-summary",
          clientId: 5,
          actor: makeFounder(1),
        }),
      ).rejects.toThrow(/valid PDF URL/i);
      expect(openSpy).not.toHaveBeenCalled();
      expect(blobSpy).not.toHaveBeenCalled();

      render(
        <MemoryRouter>
          <ReportsPage />
        </MemoryRouter>,
      );

      await waitFor(() => {
        expect(screen.getByTestId("reports-export-btn")).toBeInTheDocument();
      });

      fireEvent.click(screen.getByTestId("reports-export-btn"));
      await waitFor(() => {
        expect(screen.getByLabelText(/Client/i)).toBeInTheDocument();
      });

      fireEvent.change(screen.getByLabelText(/Client/i), { target: { value: "5" } });
      fireEvent.click(screen.getByRole("button", { name: /Export PDF/i }));

      await waitFor(() => {
        expect(screen.getByRole("alert")).toHaveTextContent(/valid PDF URL/i);
      });
      expect(openSpy).not.toHaveBeenCalled();
      expect(toast.success).not.toHaveBeenCalled();
      expect(blobSpy).not.toHaveBeenCalled();
      // Dialog stays open after failed export
      expect(screen.getByRole("button", { name: /Export PDF/i })).toBeInTheDocument();
    });
  });

  describe("Quotation PDF Authorization (quotations.generate_pdf)", () => {
    it("gates Generate/Regenerate PDF and service calls strictly on quotations.generate_pdf while preserving freeze immutability", async () => {
      const fetchMock = vi.fn((url) => {
        if (String(url).includes("/generate-pdf/")) {
          return Promise.resolve(
            jsonRes({
              success: true,
              version: {
                id: 12,
                version_number: 1,
                is_frozen: true,
                pdf_secure_url: "https://cdn.example.com/quotes/q1-v1.pdf",
              },
            }),
          );
        }
        return Promise.resolve(jsonRes({ success: true }));
      });
      vi.stubGlobal("fetch", fetchMock);
      const openSpy = vi.spyOn(window, "open").mockImplementation(() => null);

      // 1. Admin with reports.export=true & quotations.view=true ONLY (NO quotations.generate_pdf)
      const adminNoQuoPdf = makeAdmin({
        "quotations.view": true,
        "reports.export": true,
      });
      setAuth({ token: "no-qpdf", user: adminNoQuoPdf });

      await expect(
        generateQuotationPdfRecord(12, true, { actor: adminNoQuoPdf }),
      ).rejects.toThrow(/permission/i);
      expect(fetchMock).not.toHaveBeenCalled();

      const { unmount } = render(
        <QuotationDetailActions
          quoteId={9}
          status="draft"
          currentVersion={{ id: 12, versionNumber: 1, isFrozen: true, pdfSecureUrl: "" }}
          onUpdated={vi.fn()}
        />,
      );
      expect(screen.queryByTestId("quotation-generate-pdf-btn")).not.toBeInTheDocument();
      unmount();

      // View PDF still works when existing valid PDF is present without quotations.generate_pdf, but Regenerate PDF is hidden
      const { unmount: unmountExisting } = render(
        <QuotationDetailActions
          quoteId={9}
          status="sent"
          currentVersion={{
            id: 12,
            versionNumber: 1,
            isFrozen: true,
            pdfSecureUrl: "https://cdn.example.com/quotes/existing.pdf",
          }}
          onUpdated={vi.fn()}
        />,
      );
      expect(screen.getByTestId("quotation-view-pdf-btn")).toBeInTheDocument();
      expect(screen.queryByTestId("quotation-regenerate-pdf-btn")).not.toBeInTheDocument();
      fireEvent.click(screen.getByTestId("quotation-view-pdf-btn"));
      expect(openSpy).toHaveBeenCalledWith(
        "https://cdn.example.com/quotes/existing.pdf",
        "_blank",
        "noopener,noreferrer",
      );
      expect(fetchMock).not.toHaveBeenCalled();
      unmountExisting();

      // 2. Admin WITH quotations.generate_pdf ONLY (no quotations.freeze):
      //    - Unfrozen draft hides freeze-first Generate PDF and fails closed in generateQuotationPdfRecord()
      //    - Frozen version still permits Generate PDF cleanly
      const adminWithQuoPdf = makeAdmin({
        "quotations.view": true,
        "quotations.generate_pdf": true,
      });
      setAuth({ token: "yes-qpdf", user: adminWithQuoPdf });

      await expect(
        generateQuotationPdfRecord(13, false, { actor: adminWithQuoPdf }),
      ).rejects.toThrow(/freeze/i);
      expect(fetchMock).not.toHaveBeenCalled();

      const { unmount: unmountUnfrozenNoFreeze } = render(
        <QuotationDetailActions
          quoteId={9}
          status="draft"
          currentVersion={{ id: 13, versionNumber: 1, isFrozen: false, pdfSecureUrl: "" }}
          onUpdated={vi.fn()}
        />,
      );
      expect(screen.queryByTestId("quotation-generate-pdf-btn")).not.toBeInTheDocument();
      unmountUnfrozenNoFreeze();

      // 3. Admin WITH BOTH quotations.generate_pdf AND quotations.freeze opens Freeze dialog on unfrozen drafts
      const adminWithQuoFreezeAndPdf = makeAdmin({
        "quotations.view": true,
        "quotations.freeze": true,
        "quotations.generate_pdf": true,
      });
      setAuth({ token: "yes-qfreeze-qpdf", user: adminWithQuoFreezeAndPdf });

      const { unmount: unmountUnfrozen } = render(
        <QuotationDetailActions
          quoteId={9}
          status="draft"
          currentVersion={{ id: 13, versionNumber: 1, isFrozen: false, pdfSecureUrl: "" }}
          onUpdated={vi.fn()}
        />,
      );
      fireEvent.click(screen.getByTestId("quotation-generate-pdf-btn"));
      // Unfrozen prompts Freeze dialog rather than calling /generate-pdf/
      expect(screen.getByText(/Freeze Quotation Version/i)).toBeInTheDocument();
      expect(fetchMock).not.toHaveBeenCalled();
      unmountUnfrozen();

      // 4. Frozen version generates PDF cleanly with quotations.generate_pdf alone
      setAuth({ token: "yes-qpdf", user: adminWithQuoPdf });
      const { unmount: unmountFrozen } = render(
        <QuotationDetailActions
          quoteId={9}
          status="sent"
          currentVersion={{ id: 12, versionNumber: 1, isFrozen: true, pdfSecureUrl: "" }}
          onUpdated={vi.fn()}
        />,
      );
      fireEvent.click(screen.getByTestId("quotation-generate-pdf-btn"));
      await waitFor(() => {
        expect(fetchMock).toHaveBeenCalledWith(
          "/api/quotations/versions/12/generate-pdf/",
          expect.objectContaining({ method: "POST" }),
        );
      });
      expect(openSpy).toHaveBeenCalledWith(
        "https://cdn.example.com/quotes/q1-v1.pdf",
        "_blank",
        "noopener,noreferrer",
      );
      unmountFrozen();
    });
  });

  describe("Mock Cleanup, Null Preservation & Error vs Empty States", () => {
    it("distinguishes empty datasets from failed API requests and preserves null vs 0 in mappers", async () => {
      // 1. Empty buildRevenueChart returns [] instead of 12 fake zero months
      expect(buildRevenueChart([], [])).toEqual([]);

      // 2. mapReportProjects preserves null when backend omits financial values, and keeps explicit 0
      const mapped = mapReportProjects([
        { id: 1, name: "No Finance Project", status: "planning", progress_percent: 25 },
        { id: 2, name: "Zero Budget Project", budget: 0, paid_amount: 0, expense_total: 0 },
      ]);
      expect(mapped[0].budget).toBeNull();
      expect(mapped[0].profit).toBeNull();
      expect(mapped[1].budget).toBe(0);
      expect(mapped[1].profit).toBe(0);

      // 3. mapMaterialCostByCategory skips backend-scrubbed categories without numeric totals
      expect(mapMaterialCostByCategory([{ categoryName: "Flooring" }])).toEqual([]);

      // 4. API failure surfaces explicit section error instead of empty message or fabricated fallback
      vi.stubGlobal(
        "fetch",
        vi.fn((url) => {
          const path = String(url);
          if (path.startsWith("/api/reports/project-summary/")) {
            return Promise.resolve(jsonRes(PROJECT_SUMMARY_PAYLOAD));
          }
          if (path.startsWith("/api/invoices/") || path.startsWith("/api/expenses/") || path.startsWith("/api/reports/financial-summary/")) {
            return Promise.resolve(jsonRes({ detail: "Upstream error" }, 500));
          }
          return Promise.resolve(jsonRes({ results: [], count: 0, next: null }));
        }),
      );

      setAuth({ token: "founder-1", user: makeFounder(1) });
      const { unmount } = render(
        <MemoryRouter>
          <ReportsPage />
        </MemoryRouter>,
      );

      await waitFor(() => {
        expect(screen.getByTestId("reports-finance-error")).toBeInTheDocument();
      });
      expect(screen.queryByTestId("reports-finance-empty")).not.toBeInTheDocument();
      clickRadixTab(screen.getByTestId("reports-tab-materials"));
      expect(screen.getByTestId("reports-materials-empty")).toBeInTheDocument();
      unmount();
    });

    it("removes hardcoded Site Progress mock stat cards (12/14, ₹1.2L, Inspection Reports 3) while keeping real Site Progress tabs", async () => {
      vi.stubGlobal(
        "fetch",
        vi.fn((url) => {
          if (String(url).startsWith("/api/projects/")) {
            return Promise.resolve(jsonRes({ results: [{ id: 7, name: "Villa Seven" }], next: null }));
          }
          return Promise.resolve(jsonRes({ data: [], results: [] }));
        }),
      );
      setAuth({ token: "founder-1", user: makeFounder(1) });

      render(
        <MemoryRouter initialEntries={["/site-progress?project=7"]}>
          <SiteProgressPage />
        </MemoryRouter>,
      );

      await waitFor(() => {
        expect(screen.getByText(/Kanban/i)).toBeInTheDocument();
      });

      expect(screen.queryByText("12/14")).not.toBeInTheDocument();
      expect(screen.queryByText("₹1.2L")).not.toBeInTheDocument();
      expect(screen.queryByText(/Inspection Reports/i)).not.toBeInTheDocument();
      expect(screen.getByText(/Milestones & Progress/i)).toBeInTheDocument();
      expect(screen.getByText(/Daily Logs/i)).toBeInTheDocument();
    });
  });

  describe("Navigation Visibility (NAV_ITEMS & Settings Reports Tab)", () => {
    it("excludes standalone Reports from sidebar NAV_ITEMS, restores exact sidebar order, and keeps Reports accessible inside Settings", () => {
      const founderItems = getAuthorizedNavItems(makeFounder(1));
      expect(founderItems.some((i) => i.href === "/reports" || i.title === "Reports")).toBe(false);
      expect(founderItems.map((i) => `${i.group}:${i.title}`)).toEqual([
        "Main:Dashboard",
        "Main:Projects",
        "Main:Clients",
        "Design & Estimation:Design",
        "Design & Estimation:BOQ",
        "Design & Estimation:Quotations",
        "Execution:Material Library",
        "Business:Documents",
        "Business:Calendar",
        "System:Settings",
      ]);

      expect(getAuthorizedNavItems(makeFounder(2)).some((i) => i.href === "/reports")).toBe(false);
      expect(getAuthorizedNavItems(makeAdmin({ "reports.view": true })).some((i) => i.href === "/reports")).toBe(false);
      expect(getAuthorizedNavItems(CLIENT_USER).some((i) => i.href === "/reports")).toBe(false);
      expect(getAuthorizedNavItems(DEPRECATED_CO_FOUNDER).some((i) => i.href === "/reports")).toBe(false);

      setAuth({ token: "rep-nav", user: makeAdmin({ "reports.view": true, "settings.view": true }) });
      const { unmount } = render(
        <MemoryRouter>
          <Sidebar />
          <CommandPalette open onOpenChange={vi.fn()} />
        </MemoryRouter>,
      );
      expect(screen.queryByText("Reports")).not.toBeInTheDocument();
      expect(screen.getAllByText("Settings").length).toBeGreaterThanOrEqual(2);
      unmount();

      vi.stubGlobal(
        "fetch",
        vi.fn().mockResolvedValue(new Response(JSON.stringify({ success: true, data: [] }), { status: 200 })),
      );
      const { unmount: unmountSettings } = render(
        <MemoryRouter initialEntries={["/settings?tab=reports"]}>
          <SettingsPage />
        </MemoryRouter>,
      );
      expect(screen.getByTestId("tab-settings-reports")).toBeInTheDocument();
      unmountSettings();

      setAuth({ token: "no-rep-settings", user: makeAdmin({ "settings.view": true }) });
      render(
        <MemoryRouter initialEntries={["/settings?tab=reports"]}>
          <SettingsPage />
        </MemoryRouter>,
      );
      expect(screen.queryByTestId("tab-settings-reports")).not.toBeInTheDocument();
    });
  });
});
