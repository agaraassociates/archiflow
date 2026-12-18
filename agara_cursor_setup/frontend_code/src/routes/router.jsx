import { lazy, Suspense } from "react";
import { createBrowserRouter, Navigate } from "react-router-dom";
import { ProtectedRoute } from "@/components/auth/ProtectedRoute";
import { DashboardLayout } from "@/components/templates/dashboard-layout";
import { AuthLayout } from "@/layouts/AuthLayout";
import { MainLayout } from "@/layouts/MainLayout";
import { HomePage } from "@/pages/HomePage";
import { DashboardPage } from "@/pages/DashboardPage";
import { LoginPage } from "@/pages/LoginPage";
import { ResetPasswordPage } from "@/pages/ResetPasswordPage";
import { ProjectsPage } from "@/pages/ProjectsPage";
import { ProjectDetailPage } from "@/pages/ProjectDetailPage";
import { DesignLibraryPage } from "@/pages/DesignLibraryPage";
import { DesignFolderPage } from "@/pages/DesignFolderPage";
import { NewProjectPage } from "@/pages/NewProjectPage";
import { ClientsPage } from "@/pages/ClientsPage";
import { ClientDetailPage } from "@/pages/ClientDetailPage";
import { DesignStudioPage } from "@/pages/DesignStudioPage";
import { BoqListPage } from "@/pages/BoqListPage";
import { BoqNewPage } from "@/pages/BoqNewPage";
import { BoqDetailPage } from "@/pages/BoqDetailPage";
import { QuotationsPage } from "@/pages/QuotationsPage";
import { QuotationDetailPage } from "@/pages/QuotationDetailPage";
import { MaterialsPage } from "@/pages/MaterialsPage";
import { VendorsPage } from "@/pages/VendorsPage";
import { ProcurementPage } from "@/pages/ProcurementPage";
import { SiteProgressPage } from "@/pages/SiteProgressPage";
import { DocumentsPage } from "@/pages/DocumentsPage";
import { ApprovalsPage } from "@/pages/ApprovalsPage";
import { TeamPage } from "@/pages/TeamPage";
import { CalendarPage } from "@/pages/CalendarPage";
import { FinancePage } from "@/pages/FinancePage";
import { ReportsPage } from "@/pages/ReportsPage";
import { SettingsPage } from "@/pages/SettingsPage";
import { ClientQueriesPage } from "@/pages/ClientQueriesPage";
import { AiAssistantPage } from "@/pages/AiAssistantPage";
import { NotFoundPage } from "@/pages/NotFoundPage";
import "@/assets/styles/pages/RouterFallback.scss";

const MarketingProjectsPage = lazy(
  () => import("@/pages/marketing/MarketingProjectsPage")
);
const MarketingProjectDetailPage = lazy(
  () => import("@/pages/marketing/MarketingProjectDetailPage")
);
const MarketingServicesPage = lazy(
  () => import("@/pages/marketing/MarketingServicesPage")
);
const MarketingAboutPage = lazy(
  () => import("@/pages/marketing/MarketingAboutPage")
);
const MarketingJournalPage = lazy(
  () => import("@/pages/marketing/MarketingJournalPage")
);
const MarketingJournalDetailPage = lazy(
  () => import("@/pages/marketing/MarketingJournalDetailPage")
);
const MarketingContactPage = lazy(
  () => import("@/pages/marketing/MarketingContactPage")
);

function withMarketingSuspense(element) {
  return (
    <Suspense
      fallback={<div className="router-fallback" />}
    >
      {element}
    </Suspense>
  );
}

export const router = createBrowserRouter([
  {
    element: <MainLayout />,
    children: [
      { path: "/", element: <HomePage /> },
      {
        path: "/projects",
        element: withMarketingSuspense(<MarketingProjectsPage />),
      },
      {
        path: "/projects/:id",
        element: withMarketingSuspense(<MarketingProjectDetailPage />),
      },
      {
        path: "/services",
        element: withMarketingSuspense(<MarketingServicesPage />),
      },
      {
        path: "/about",
        element: withMarketingSuspense(<MarketingAboutPage />),
      },
      {
        path: "/journal",
        element: withMarketingSuspense(<MarketingJournalPage />),
      },
      {
        path: "/journal/:slug",
        element: withMarketingSuspense(<MarketingJournalDetailPage />),
      },
      {
        path: "/contact",
        element: withMarketingSuspense(<MarketingContactPage />),
      },
    ],
  },
  {
    element: <AuthLayout />,
    children: [
      { path: "/login", element: <LoginPage /> },
      { path: "/signup", element: <Navigate to="/login" replace /> },
      { path: "/reset-password", element: <ResetPasswordPage /> },
    ],
  },
  {
    element: (
      <ProtectedRoute>
        <DashboardLayout />
      </ProtectedRoute>
    ),
    children: [
      // Client-approved routes (Clients scoped by backend; Studio Staff gated by canonical permissions)
      { path: "/dashboard", element: <DashboardPage /> },
      {
        element: <ProtectedRoute requiredPermissions={["projects.view"]} />,
        children: [
          { path: "/app/projects", element: <ProjectsPage /> },
          { path: "/app/projects/:id", element: <ProjectDetailPage /> },
        ],
      },
      {
        element: <ProtectedRoute requiredPermissions={["site_progress.view"]} />,
        children: [{ path: "/site-progress", element: <SiteProgressPage /> }],
      },
      {
        element: <ProtectedRoute requiredPermissions={["documents.view"]} />,
        children: [{ path: "/documents", element: <DocumentsPage /> }],
      },
      {
        element: <ProtectedRoute requiredPermissions={["finance.view"]} />,
        children: [{ path: "/finance", element: <FinancePage /> }],
      },
      {
        element: <ProtectedRoute requiredPermissions={["queries.view"]} />,
        children: [{ path: "/client/queries", element: <ClientQueriesPage /> }],
      },
      {
        element: <ProtectedRoute requiredPermissions={["settings.view"]} />,
        children: [{ path: "/settings", element: <SettingsPage /> }],
      },

      // Studio-only routes (restricted to active Founders and permitted Admins)
      {
        element: <ProtectedRoute requireStudioStaff />,
        children: [
          {
            element: <ProtectedRoute requireStudioStaff requiredPermissions={["projects.create"]} />,
            children: [{ path: "/app/projects/new", element: <NewProjectPage /> }],
          },
          {
            element: <ProtectedRoute requireStudioStaff requiredPermissions={["designs.view"]} />,
            children: [
              { path: "/app/projects/:projectId/designs", element: <DesignLibraryPage /> },
              { path: "/app/projects/:projectId/designs/:folderId", element: <DesignFolderPage /> },
              { path: "/design-studio", element: <DesignStudioPage /> },
            ],
          },
          {
            element: <ProtectedRoute requireStudioStaff requiredPermissions={["clients.view"]} />,
            children: [
              { path: "/clients", element: <ClientsPage /> },
              { path: "/clients/:id", element: <ClientDetailPage /> },
            ],
          },
          {
            element: <ProtectedRoute requireStudioStaff requiredPermissions={["boq.view"]} />,
            children: [
              { path: "/boq", element: <BoqListPage /> },
              { path: "/boq/:id", element: <BoqDetailPage /> },
            ],
          },
          {
            element: <ProtectedRoute requireStudioStaff requiredPermissions={["boq.create"]} />,
            children: [{ path: "/boq/new", element: <BoqNewPage /> }],
          },
          {
            element: <ProtectedRoute requireStudioStaff requiredPermissions={["quotations.view"]} />,
            children: [
              { path: "/quotations", element: <QuotationsPage /> },
              { path: "/quotations/:id", element: <QuotationDetailPage /> },
            ],
          },
          {
            element: <ProtectedRoute requireStudioStaff requiredPermissions={["materials.view"]} />,
            children: [{ path: "/materials", element: <MaterialsPage /> }],
          },
          {
            element: <ProtectedRoute requireStudioStaff requiredPermissions={["users.view"]} />,
            children: [{ path: "/team", element: <TeamPage /> }],
          },
          {
            element: <ProtectedRoute requireStudioStaff requiredPermissions={["calendar.view"]} />,
            children: [{ path: "/calendar", element: <CalendarPage /> }],
          },
          {
            element: <ProtectedRoute requireStudioStaff requiredPermissions={["reports.view"]} />,
            children: [{ path: "/reports", element: <ReportsPage /> }],
          },
          {
            element: <ProtectedRoute requireStudioStaff requireFounder />,
            children: [
              { path: "/vendors", element: <VendorsPage /> },
              { path: "/procurement", element: <ProcurementPage /> },
              { path: "/approvals", element: <ApprovalsPage /> },
              { path: "/ai-assistant", element: <AiAssistantPage /> },
            ],
          },
        ],
      },
    ],
  },
  { path: "*", element: <NotFoundPage /> },
]);
