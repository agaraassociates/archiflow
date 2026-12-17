class ReportType:
    PROJECT_SUMMARY = "project-summary"
    BOQ_SUMMARY = "boq-summary"
    FINANCIAL_SUMMARY = "financial-summary"
    CLIENT_PORTFOLIO = "client-portfolio"

    CHOICES = [
        (PROJECT_SUMMARY, "Project Summary"),
        (BOQ_SUMMARY, "BOQ Summary"),
        (FINANCIAL_SUMMARY, "Financial Summary"),
        (CLIENT_PORTFOLIO, "Client Portfolio"),
    ]

    ALL = (
        PROJECT_SUMMARY,
        BOQ_SUMMARY,
        FINANCIAL_SUMMARY,
        CLIENT_PORTFOLIO,
    )

    ENDPOINTS = {
        PROJECT_SUMMARY: "project-summary/",
        BOQ_SUMMARY: "boq-summary/",
        FINANCIAL_SUMMARY: "financial-summary/",
        CLIENT_PORTFOLIO: "client-portfolio/",
    }
