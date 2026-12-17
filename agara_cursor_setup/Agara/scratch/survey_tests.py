import os
import re

apps_dir = "apps"
test_counts = {}
total_tests = 0

for root, dirs, files in os.walk(apps_dir):
    for f in files:
        if f.startswith("test") and f.endswith(".py"):
            path = os.path.join(root, f)
            with open(path, "r", encoding="utf-8", errors="ignore") as file:
                content = file.read()
                tests = re.findall(r"def (test_[a-zA-Z0-9_]+)\(", content)
                test_counts[path] = len(tests)
                total_tests += len(tests)

print(f"Total test methods found: {total_tests}")
for p, c in sorted(test_counts.items(), key=lambda x: -x[1]):
    print(f"  {p}: {c} tests")
