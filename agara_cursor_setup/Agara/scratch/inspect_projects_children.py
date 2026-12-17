import os, sys

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
sys.path.insert(0, os.path.abspath('.'))
import django
django.setup()

from apps.projects.models import Project, Invoice, Expense, Payment, ProjectTask, SiteIssue, DailyLog
from apps.documents.models import Document
from apps.designs.models import Design
from apps.calendar.models import CalendarEvent, ProjectMilestone
from apps.boq.models import BOQ
from apps.quotations.models import Quotation

print('=== ALL PROJECTS IN DATABASE ===')
for p in Project.all_objects.all().order_by('id'):
    invoices = Invoice.all_objects.filter(project=p).count()
    expenses = Expense.all_objects.filter(project=p).count()
    payments = Payment.all_objects.filter(project=p).count()
    docs = Document.all_objects.filter(project=p).count()
    designs = Design.all_objects.filter(project=p).count()
    events = CalendarEvent.objects.filter(project=p).count()
    milestones = ProjectMilestone.objects.filter(project=p).count()
    tasks = ProjectTask.all_objects.filter(project=p).count()
    issues = SiteIssue.all_objects.filter(project=p).count()
    logs = DailyLog.all_objects.filter(project=p).count()
    boqs = BOQ.all_objects.filter(project=p).count()
    quotes = Quotation.all_objects.filter(project=p).count()
    
    total_children = invoices + expenses + payments + docs + designs + events + milestones + tasks + issues + logs + boqs + quotes
    
    print(f'ID {p.id}: "{p.name}" | Status: {p.status} | is_deleted: {p.is_deleted} | Total Children: {total_children}')
    if total_children > 0:
        details = []
        if invoices: details.append(f"Invoices: {invoices}")
        if expenses: details.append(f"Expenses: {expenses}")
        if payments: details.append(f"Payments: {payments}")
        if docs: details.append(f"Documents: {docs}")
        if designs: details.append(f"Designs: {designs}")
        if events: details.append(f"Events: {events}")
        if milestones: details.append(f"Milestones: {milestones}")
        if tasks: details.append(f"Tasks: {tasks}")
        if issues: details.append(f"Issues: {issues}")
        if logs: details.append(f"DailyLogs: {logs}")
        if boqs: details.append(f"BOQ: {boqs}")
        if quotes: details.append(f"Quotations: {quotes}")
        print(f"   -> Breakdown: {', '.join(details)}")
