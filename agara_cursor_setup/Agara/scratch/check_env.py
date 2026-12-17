import sys
import os

AGARA_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if AGARA_DIR not in sys.path:
    sys.path.insert(0, AGARA_DIR)

print("Python Executable:", sys.executable)
print("Python Version:", sys.version)
print("Prefix:", sys.prefix)
print("Base Prefix:", sys.base_prefix)

try:
    import reportlab
    print("ReportLab Version:", reportlab.__version__)
    print("ReportLab File:", reportlab.__file__)
except ImportError as e:
    print("ReportLab ImportError:", e)

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
import django
django.setup()

try:
    import apps.quotations.tests
    print("Successfully imported apps.quotations.tests!")
except Exception as e:
    print("Error importing apps.quotations.tests:", type(e), e)
