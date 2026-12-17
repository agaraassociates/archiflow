import json

with open('scratch/all_designs_audit_dump.json', 'r', encoding='utf-8') as f:
    records = json.load(f)

print("=== CHECKING FILE AND CATEGORY COMBINATIONS ===")
mismatches = []
for r in records:
    fn = r['original_filename']
    ext = fn.split('.')[-1].lower() if '.' in fn else 'none'
    cat = r['design_type']
    mime = r['file_type']
    res_type = r['resource_type']
    
    # Check suspicious combinations:
    # 1. Walkthrough video that is a 1024-byte PNG or SVG
    # 2. CAD drawing that is SVG or PNG
    # 3. Wallpaper uploaded as floor_plan
    # 4. Dummy dummy sizes
    is_suspicious = False
    reasons = []
    
    if cat == 'walkthrough_video' and ext not in ['mp4', 'mov', 'webm', 'mkv', 'avi']:
        is_suspicious = True
        reasons.append(f"Category is walkthrough_video but file extension is .{ext}")
        
    if cat == 'cad' and ext in ['png', 'svg']:
        reasons.append(f"Category is CAD but file is static raster/vector .{ext} (not DWG/DXF)")
        
    if 'wallpaper' in fn.lower() or 'wallpaper' in r['name'].lower() or 'gods' in r['name'].lower():
        is_suspicious = True
        reasons.append("Desktop/Phone wallpaper uploaded as architectural drawing")
        
    if 'clouds' in fn.lower() or 'sky-1920x1080' in fn.lower():
        is_suspicious = True
        reasons.append("Stock nature wallpaper uploaded as floor_plan")
        
    if r['file_size'] == 1024 and ext == 'png' and cat in ['walkthrough_video', 'structural_drawing', 'working_drawing']:
        is_suspicious = True
        reasons.append(f"1024-byte dummy PNG uploaded for complex category '{cat}'")

    if reasons:
        mismatches.append((r['id'], r['name'], cat, fn, ext, mime, r['file_size'], reasons))

print(f"Total potential mismatches/suspicious files: {len(mismatches)}")
for m in mismatches:
    print(f"ID {m[0]:2d} | Name: {m[1]} | Cat: {m[2]} | File: {m[3]} | Size: {m[6]}B")
    for reason in m[7]:
        print(f"     -> {reason}")

