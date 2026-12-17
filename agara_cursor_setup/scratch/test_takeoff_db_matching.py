import sys, json

sys.path.insert(0, 'agara_cursor_setup/Agara')
import os, django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()
from apps.materials.models import Material, MaterialCategory, MaterialSubcategory

# 46 takeoff pairs
pairs = [
  ("architectural", "acp_panels"),
  ("architectural", "glass"),
  ("architectural", "marble"),
  ("civil_construction", "bricks"),
  ("civil_construction", "cement"),
  ("civil_construction", "concrete"),
  ("civil_construction", "plaster"),
  ("civil_construction", "reinforcement"),
  ("civil_construction", "structural_components"),
  ("civil_construction", "waterproofing"),
  ("doors_windows", "aluminium_windows"),
  ("doors_windows", "flush_doors"),
  ("doors_windows", "hardware"),
  ("doors_windows", "upvc_windows"),
  ("doors_windows", "wooden_doors"),
  ("electrical", "lighting"),
  ("electrical", "mcb"),
  ("electrical", "switches"),
  ("electrical", "wires"),
  ("fire_safety", "fire_extinguishers"),
  ("fire_safety", "smoke_detectors"),
  ("furniture", "boards"),
  ("furniture", "fabrics"),
  ("furniture", "furniture_hardware"),
  ("hvac", "air_conditioning"),
  ("hvac", "ventilation"),
  ("interior", "carpets"),
  ("interior", "decorative_finishes"),
  ("interior", "false_ceiling"),
  ("interior", "flooring"),
  ("interior", "laminates"),
  ("interior", "paints"),
  ("interior", "tiles"),
  ("interior", "vinyl_flooring"),
  ("interior", "wall_panels"),
  ("interior", "wallpapers"),
  ("interior", "wooden_flooring"),
  ("miscellaneous", "consumables"),
  ("modular_kitchen", "cabinets"),
  ("modular_kitchen", "kitchen_countertops"),
  ("plumbing", "bathroom_accessories"),
  ("plumbing", "cpvc"),
  ("plumbing", "faucets"),
  ("plumbing", "pipes"),
  ("plumbing", "sanitary_ware"),
  ("smart_home", "security")
]

SLUG_TO_BACKEND_ID = {
    "civil_construction": 1,
    "miscellaneous": 2,
    "interior": 3,
    "doors_windows": 4,
    "architectural": 5,
    "electrical": 6,
    "smart_home": 7,
    "plumbing": 8,
    "hvac": 9,
    "fire_safety": 10,
    "modular_kitchen": 11,
    "furniture": 12,
    "landscape": 13,
}

all_materials = list(Material.objects.all().select_related('subcategory', 'subcategory__category'))
print(f"Total active materials in DB: {len(all_materials)}")

matched_pairs = 0
unmatched_pairs = []

def normalize_slug(s):
    return s.lower().replace('&', 'and').replace('_', '').replace(' ', '').replace('-', '')

for cat_slug, sub_slug in pairs:
    target_cat_id = SLUG_TO_BACKEND_ID.get(cat_slug)
    norm_sub = normalize_slug(sub_slug)

    # Find materials matching category and subcategory
    matching_mats = []
    for m in all_materials:
        # Check category
        if m.subcategory.category_id != target_cat_id:
            c_norm = normalize_slug(m.subcategory.category.name)
            if c_norm != normalize_slug(cat_slug):
                continue
        # Check subcategory
        sc_norm = normalize_slug(m.subcategory.name)
        if norm_sub == sc_norm or norm_sub in sc_norm or sc_norm in norm_sub:
            matching_mats.append(m)
        elif norm_sub in ['reinforcement', 'structuralcomponents'] and sc_norm in ['tmtbar', 'steel', 'concrete']:
            matching_mats.append(m)
        elif norm_sub == 'flooring' and sc_norm in ['flooring', 'tiles', 'marble', 'wood']:
            matching_mats.append(m)
        elif norm_sub in ['acppanels'] and sc_norm in ['acp']:
            matching_mats.append(m)
        elif norm_sub in ['kitchencountertops'] and sc_norm in ['countertop']:
            matching_mats.append(m)
        elif norm_sub in ['bathroomaccessories'] and sc_norm in ['accessories', 'cpfitting']:
            matching_mats.append(m)
        elif norm_sub in ['sanitaryware'] and sc_norm in ['sanitaryware', 'sanitary']:
            matching_mats.append(m)
        elif norm_sub in ['smokedetectors', 'fireextinguishers'] and sc_norm in ['detectors', 'firesafety', 'protection']:
            matching_mats.append(m)

    if len(matching_mats) > 0:
        matched_pairs += 1
    else:
        unmatched_pairs.append((cat_slug, sub_slug))

print(f"Matched takeoff pairs to DB materials: {matched_pairs} / {len(pairs)}")
if unmatched_pairs:
    print("Unmatched pairs:", unmatched_pairs)

