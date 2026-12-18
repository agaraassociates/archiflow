export function mapApiInvoice(invoice) {
    if (!invoice) {
        return null;
    }
    return {
        id: invoice.id,
        projectId: invoice.projectId ?? invoice.project_id,
        projectName: invoice.projectName ?? invoice.project_name ?? "",
        clientId: invoice.clientId ?? invoice.client_id,
        clientName: invoice.clientName ?? invoice.client_name ?? "",
        invoiceNumber: invoice.invoiceNumber ?? invoice.invoice_number ?? "",
        amount: Number(invoice.amount) || 0,
        issuedDate: invoice.issuedDate ?? invoice.issued_date ?? "",
        dueDate: invoice.dueDate ?? invoice.due_date ?? "",
        status: invoice.status ?? "pending",
        isOverdue: Boolean(invoice.isOverdue ?? invoice.is_overdue),
        notes: invoice.notes ?? "",
        createdAt: invoice.createdAt ?? invoice.created_at ?? "",
        updatedAt: invoice.updatedAt ?? invoice.updated_at ?? "",
        isDeleted: Boolean(invoice.isDeleted ?? invoice.is_deleted),
        deletedAt: invoice.deletedAt ?? invoice.deleted_at ?? null,
        deletedBy: invoice.deletedBy ?? invoice.deleted_by ?? null,
    };
}

export function mapApiInvoices(response) {
    if (!response) {
        return [];
    }
    const list = Array.isArray(response)
        ? response
        : Array.isArray(response?.data)
            ? response.data
            : Array.isArray(response?.results)
                ? response.results
                : [];
    return list.map(mapApiInvoice).filter(Boolean);
}

export function mapApiExpense(expense) {
    if (!expense) {
        return null;
    }
    return {
        id: expense.id,
        projectId: expense.projectId ?? expense.project_id,
        projectName: expense.projectName ?? expense.project_name ?? "",
        category: expense.category ?? "",
        description: expense.description ?? "",
        amount: Number(expense.amount) || 0,
        expenseDate: expense.expenseDate ?? expense.expense_date ?? "",
        notes: expense.notes ?? "",
        createdAt: expense.createdAt ?? expense.created_at ?? "",
        updatedAt: expense.updatedAt ?? expense.updated_at ?? "",
        isDeleted: Boolean(expense.isDeleted ?? expense.is_deleted),
        deletedAt: expense.deletedAt ?? expense.deleted_at ?? null,
        deletedBy: expense.deletedBy ?? expense.deleted_by ?? null,
    };
}

export function mapApiExpenses(response) {
    if (!response) {
        return [];
    }
    const list = Array.isArray(response)
        ? response
        : Array.isArray(response?.data)
            ? response.data
            : Array.isArray(response?.results)
                ? response.results
                : [];
    return list.map(mapApiExpense).filter(Boolean);
}

export function mapApiPayment(payment) {
    if (!payment) {
        return null;
    }
    return {
        id: payment.id,
        projectId: payment.projectId ?? payment.project_id,
        projectName: payment.projectName ?? payment.project_name ?? "",
        invoiceId: payment.invoiceId ?? payment.invoice_id ?? null,
        amount: Number(payment.amount) || 0,
        paymentDate: payment.paymentDate ?? payment.payment_date ?? "",
        reference: payment.reference ?? "",
        notes: payment.notes ?? "",
        createdAt: payment.createdAt ?? payment.created_at ?? "",
        updatedAt: payment.updatedAt ?? payment.updated_at ?? "",
        isDeleted: Boolean(payment.isDeleted ?? payment.is_deleted),
        deletedAt: payment.deletedAt ?? payment.deleted_at ?? null,
        deletedBy: payment.deletedBy ?? payment.deleted_by ?? null,
    };
}

export function mapApiPayments(response) {
    if (!response) {
        return [];
    }
    const list = Array.isArray(response)
        ? response
        : Array.isArray(response?.data)
            ? response.data
            : Array.isArray(response?.results)
                ? response.results
                : [];
    return list.map(mapApiPayment).filter(Boolean);
}

export function mapInvoiceToApi(invoice) {
    if (!invoice) return {};
    const payload = {};
    if (invoice.invoiceNumber !== undefined) {
        payload.invoice_number = invoice.invoiceNumber;
    } else if (invoice.invoice_number !== undefined) {
        payload.invoice_number = invoice.invoice_number;
    }
    if (invoice.amount !== undefined) {
        payload.amount = Number(invoice.amount) || 0;
    }
    if (invoice.issuedDate !== undefined) {
        payload.issued_date = invoice.issuedDate;
    } else if (invoice.issued_date !== undefined) {
        payload.issued_date = invoice.issued_date;
    }
    if (invoice.dueDate !== undefined) {
        payload.due_date = invoice.dueDate;
    } else if (invoice.due_date !== undefined) {
        payload.due_date = invoice.due_date;
    }
    if (invoice.status !== undefined) {
        payload.status = invoice.status;
    }
    if (invoice.notes !== undefined) {
        payload.notes = invoice.notes;
    }
    return payload;
}

export function mapExpenseToApi(expense) {
    if (!expense) return {};
    const payload = {};
    if (expense.category !== undefined) {
        payload.category = expense.category;
    }
    if (expense.description !== undefined) {
        payload.description = expense.description;
    }
    if (expense.amount !== undefined) {
        payload.amount = Number(expense.amount) || 0;
    }
    if (expense.expenseDate !== undefined) {
        payload.expense_date = expense.expenseDate;
    } else if (expense.expense_date !== undefined) {
        payload.expense_date = expense.expense_date;
    }
    if (expense.notes !== undefined) {
        payload.notes = expense.notes;
    }
    return payload;
}

export function mapPaymentToApi(payment) {
    if (!payment) return {};
    const payload = {};
    if (payment.invoiceId !== undefined) {
        payload.invoice_id = payment.invoiceId;
    } else if (payment.invoice_id !== undefined) {
        payload.invoice_id = payment.invoice_id;
    }
    if (payment.amount !== undefined) {
        payload.amount = Number(payment.amount) || 0;
    }
    if (payment.paymentDate !== undefined) {
        payload.payment_date = payment.paymentDate;
    } else if (payment.payment_date !== undefined) {
        payload.payment_date = payment.payment_date;
    }
    if (payment.reference !== undefined) {
        payload.reference = payment.reference;
    }
    if (payment.notes !== undefined) {
        payload.notes = payment.notes;
    }
    return payload;
}


function mapOptionalNumber(value) {
    if (value === null || value === undefined || value === "") {
        return null;
    }
    const num = Number(value);
    return Number.isNaN(num) ? null : num;
}

export function mapApiProjectFinanceSummary(summary) {
    if (!summary || typeof summary !== "object") {
        return null;
    }
    const raw = summary?.data && typeof summary.data === "object" && !Array.isArray(summary.data)
        ? summary.data
        : summary;
    return {
        invoiceTotal: mapOptionalNumber(raw.invoiceTotal ?? raw.invoice_total),
        expenseTotal: mapOptionalNumber(raw.expenseTotal ?? raw.expense_total),
        paymentTotal: mapOptionalNumber(raw.paymentTotal ?? raw.payment_total),
        paidAmount: mapOptionalNumber(raw.paidAmount ?? raw.paid_amount),
        outstandingAmount: mapOptionalNumber(raw.outstandingAmount ?? raw.outstanding_amount),
        pendingInvoiceTotal: mapOptionalNumber(raw.pendingInvoiceTotal ?? raw.pending_invoice_total),
        overdueInvoiceCount: mapOptionalNumber(raw.overdueInvoiceCount ?? raw.overdue_invoice_count),
        overdueInvoiceAmount: mapOptionalNumber(raw.overdueInvoiceAmount ?? raw.overdue_invoice_amount),
    };
}

export function mapApiGlobalFinanceSummary(summary) {
    if (!summary || typeof summary !== "object") {
        return null;
    }
    const raw = summary?.data && typeof summary.data === "object" && !Array.isArray(summary.data)
        ? summary.data
        : summary;
    const base = mapApiProjectFinanceSummary(raw);
    const projects = Array.isArray(raw.projects)
        ? raw.projects.map((p) => ({
            projectId: p.projectId ?? p.project_id ?? p.id ?? null,
            projectName: p.projectName ?? p.project_name ?? "",
            clientId: p.clientId ?? p.client_id ?? null,
            clientName: p.clientName ?? p.client_name ?? "",
            invoiceTotal: mapOptionalNumber(p.invoiceTotal ?? p.invoice_total),
            expenseTotal: mapOptionalNumber(p.expenseTotal ?? p.expense_total),
            paymentTotal: mapOptionalNumber(p.paymentTotal ?? p.payment_total),
            paidAmount: mapOptionalNumber(p.paidAmount ?? p.paid_amount),
            outstandingAmount: mapOptionalNumber(p.outstandingAmount ?? p.outstanding_amount),
            pendingInvoiceTotal: mapOptionalNumber(p.pendingInvoiceTotal ?? p.pending_invoice_total),
            overdueInvoiceCount: mapOptionalNumber(p.overdueInvoiceCount ?? p.overdue_invoice_count),
            overdueInvoiceAmount: mapOptionalNumber(p.overdueInvoiceAmount ?? p.overdue_invoice_amount),
        }))
        : [];
    return {
        ...base,
        projects,
    };
}
