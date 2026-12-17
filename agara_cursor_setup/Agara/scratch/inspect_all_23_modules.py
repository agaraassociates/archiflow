import os
import re

frontend_src = r"C:\Users\Admin\Downloads\agara_main_setup\agara_cursor_setup\frontend_code\src"
backend_apps = r"C:\Users\Admin\Downloads\agara_main_setup\agara_cursor_setup\Agara\apps"

modules = [
    ("Auth & User Mgmt", ["LoginPage.jsx", "SignupPage.jsx", "TeamPage.jsx"], "accounts"),
    ("Founder/Admin Access", ["ProtectedRoute.jsx", "TeamPage.jsx"], "core/permissions.py"),
    ("Client Access & Isolation", ["ProtectedRoute.jsx", "ClientQueriesPage.jsx"], "projects/permissions.py"),
    ("Dashboard", ["DashboardPage.jsx"], "dashboard"),
    ("Projects", ["ProjectsPage.jsx", "ProjectDetailPage.jsx", "NewProjectPage.jsx"], "projects"),
    ("Clients", ["ClientsPage.jsx", "ClientDetailPage.jsx"], "clients"),
    ("Project Milestones", ["SiteProgressPage.jsx", "ProjectDetailPage.jsx"], "calendar"),
    ("Activities & Audit Trail", ["project-tab-panels.jsx"], "audit"),
    ("Site Progress", ["SiteProgressPage.jsx"], "projects"),
    ("Project Kanban / Tasks", ["SiteProgressPage.jsx"], "projects"),
    ("Site Issues", ["SiteProgressPage.jsx"], "projects"),
    ("Daily Logs", ["SiteProgressPage.jsx"], "projects"),
    ("Site Photos", ["SiteProgressPage.jsx", "ProjectDetailPage.jsx"], "documents"),
    ("Documents", ["DocumentsPage.jsx"], "documents"),
    ("Designs and Drawings", ["DesignLibraryPage.jsx", "DesignFolderPage.jsx", "DesignStudioPage.jsx"], "designs"),
    ("Materials", ["MaterialsPage.jsx", "VendorsPage.jsx", "ProcurementPage.jsx"], "materials"),
    ("BOQ", ["BoqListPage.jsx", "BoqNewPage.jsx", "BoqDetailPage.jsx"], "boq"),
    ("Quotations", ["QuotationsPage.jsx", "QuotationDetailPage.jsx"], "quotations"),
    ("Finance (Inv/Exp/Pmt)", ["FinancePage.jsx"], "projects"),
    ("Calendar & Milestones", ["CalendarPage.jsx"], "calendar"),
    ("Reports", ["ReportsPage.jsx"], "dashboard"),
    ("Configuration & Settings", ["SettingsPage.jsx"], "configuration"),
    ("Client Queries & Comments", ["ClientQueriesPage.jsx", "ProjectDetailPage.jsx"], "projects"),
]

print("=== CHECKING FRONTEND PAGES & BACKEND APPS FOR 23 MODULES ===")
for name, fe_files, be_app in modules:
    fe_status = []
    for f in fe_files:
        found = False
        for root, dirs, files in os.walk(frontend_src):
            if f in files:
                found = True
                fe_status.append(f"{f}: OK")
                break
        if not found:
            fe_status.append(f"{f}: NOT FOUND")
    
    be_found = os.path.exists(os.path.join(backend_apps, be_app)) or os.path.exists(os.path.join(backend_apps, be_app.split("/")[0]))
    print(f"\n[{name}]")
    print(f"  Frontend: {', '.join(fe_status)}")
    print(f"  Backend ({be_app}): {'OK' if be_found else 'NOT FOUND'}")
