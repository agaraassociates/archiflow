import os
import sys
import subprocess
import time

base_dir = r"C:\Users\Admin\Downloads\agara_main_setup\agara_cursor_setup\Agara"
venv_python = os.path.join(base_dir, "venv", "Scripts", "python.exe")

apps = [
    "apps.core",
    "apps.accounts",
    "apps.clients",
    "apps.materials",
    "apps.boq",
    "apps.designs",
    "apps.documents",
    "apps.quotations",
    "apps.calendar",
    "apps.dashboard",
    "apps.configuration",
    "apps.projects",
]

print("Starting isolated test execution per app...\n")
results = {}

for app in apps:
    start_t = time.time()
    cmd = [venv_python, "manage.py", "test", app, "--no-input", "-v", "1"]
    res = subprocess.run(cmd, cwd=base_dir, capture_output=True, text=True)
    dur = round(time.time() - start_t, 2)
    output = res.stdout + res.stderr
    
    # Check for test summary line
    # e.g., "Ran X tests in Ys\n\nOK"
    passed = "OK" in output and res.returncode == 0
    test_count = "?"
    for line in output.splitlines():
        if line.startswith("Ran ") and "tests in" in line:
            test_count = line.split("Ran ")[1].split(" tests")[0].strip()
            break
        elif line.startswith("Ran ") and "test in" in line:
            test_count = line.split("Ran ")[1].split(" test")[0].strip()
            break
            
    status_str = "PASS" if passed else "FAIL"
    results[app] = {
        "status": status_str,
        "count": test_count,
        "duration": dur,
        "returncode": res.returncode,
        "output_tail": "\n".join(output.strip().splitlines()[-4:])
    }
    print(f"[{status_str}] {app}: {test_count} tests ({dur}s)")
    if not passed:
        print(f"   Error details:\n{results[app]['output_tail']}")

print("\n--- Summary of Test Runs ---")
total_ran = 0
all_passed = True
for app, data in results.items():
    if data["status"] == "PASS" and data["count"].isdigit():
        total_ran += int(data["count"])
    else:
        all_passed = False

print(f"Total tests executed: {total_ran}")
print(f"All apps passed: {all_passed}")
