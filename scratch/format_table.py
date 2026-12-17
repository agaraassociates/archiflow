import json

with open('scratch/classified_designs.json', 'r', encoding='utf-8') as f:
    records = json.load(f)

assert len(records) == 61

print("| ID | Name | Category | Status | Client | Project | File & Size | Created Date | Uploader | Classification |")
print("| :---: | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |")

for r in records:
    c_str = f"**{r['classification']}**"
    size_str = f"{r['size']} B" if r['size'] < 1024*1024 else f"{r['size']//1024} KB"
    file_info = f"`{r['file']}` ({size_str})"
    print(f"| {r['id']} | {r['name']} | `{r['category']}` | `{r['status']}` | {r['client']} | {r['project']} | {file_info} | {r['created']} | `{r['uploader']}` | {c_str} |")

