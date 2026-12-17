import os, sys

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
sys.path.insert(0, os.path.abspath('.'))
import django
django.setup()

from apps.projects.models import Project, Expense
from apps.documents.models import Document
from apps.calendar.models import CalendarEvent, ProjectMilestone
from apps.boq.models import BOQ
from apps.quotations.models import Quotation

p = Project.all_objects.get(pk=18)
print(f"Project 18: '{p.name}', Client: {p.client.name} (ID: {p.client.id}), Status: {p.status}, is_deleted: {p.is_deleted}")

print("\n--- Child Records for Project 18 ---")
for exp in Expense.all_objects.filter(project=p):
    print(f"  [Expense] ID: {exp.id}, Desc: '{exp.description}', Amount: {exp.amount}, is_deleted: {exp.is_deleted}")

for doc in Document.all_objects.filter(project=p):
    print(f"  [Document] ID: {doc.id}, Name: '{doc.name}', Type: {doc.document_type}, is_deleted: {doc.is_deleted}")

for ev in CalendarEvent.objects.filter(project=p):
    print(f"  [CalendarEvent] ID: {ev.id}, Title: '{ev.title}', Type: {ev.event_type}")

for boq in BOQ.all_objects.filter(project=p):
    print(f"  [BOQ] ID: {boq.id}, is_deleted: {boq.is_deleted}")

for qte in Quotation.all_objects.filter(project=p):
    print(f"  [Quotation] ID: {qte.id}, is_deleted: {qte.is_deleted}")
