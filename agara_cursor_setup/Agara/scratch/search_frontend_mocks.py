import os
import re

src_dir = r"C:\Users\Admin\Downloads\agara_main_setup\agara_cursor_setup\frontend_code\src"
print("=== SEARCHING FRONTEND FOR MOCKS, PLACEHOLDERS & STUBS ===")

mock_files = []
mock_keywords = []
todo_keywords = []

for root, dirs, files in os.walk(src_dir):
    for f in files:
        path = os.path.join(root, f)
        rel = os.path.relpath(path, src_dir)
        
        # Check filename
        if any(k in f.lower() for k in ["mock", "dummy", "fake", "stub"]):
            mock_files.append(rel)
            
        if f.endswith((".js", ".jsx", ".ts", ".tsx")):
            try:
                with open(path, "r", encoding="utf-8", errors="ignore") as file:
                    content = file.read()
                    
                    # Check for mock variables
                    if re.search(r"\b(mockData|dummyData|MOCK_[A-Z_]+|fakeData)\b", content):
                        mock_keywords.append(rel)
                        
                    # Check for TODO / Not implemented
                    matches = re.findall(r"(TODO|not implemented|coming soon|placeholder)", content, re.IGNORECASE)
                    if matches:
                        todo_keywords.append((rel, len(matches)))
            except Exception:
                pass

print(f"\nFiles with 'mock/dummy' in name ({len(mock_files)}):")
for f in mock_files[:20]:
    print(f"  {f}")

print(f"\nFiles referencing mockData/MOCK_* ({len(mock_keywords)}):")
for f in mock_keywords[:20]:
    print(f"  {f}")

print(f"\nFiles referencing TODO/Not implemented ({len(todo_keywords)}):")
for f, count in sorted(todo_keywords, key=lambda x: -x[1])[:20]:
    print(f"  {f} ({count} occurrences)")
