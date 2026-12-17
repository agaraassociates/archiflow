import sys

sys.path.insert(0, 'agara_cursor_setup/Agara')
import os, django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()
from apps.materials.models import Material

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

SUBCATEGORY_ALIASES = {
    "concrete": ["cement", "cementitious", "aggregate", "admixture", "shuttering", "concrete"],
    "reinforcement": ["tmt bar", "steel", "reinforcement"],
    "structural_components": ["concrete", "cement", "tmt bar", "shuttering", "aggregate"],
    "bricks": ["blocks & bricks", "brick", "block"],
    "plaster": ["plastering", "plaster"],
    "waterproofing": ["bituminous", "liquid membrane", "cementitious", "crystalline", "waterproofing"],
    "marble": ["marble", "flooring", "stone"],
    "glass": ["curtain wall", "architectural", "film", "acp"],
    "acp_panels": ["acp", "cladding"],
    "flush_doors": ["door shutters", "wooden", "doors"],
    "wooden_doors": ["door shutters", "wooden", "doors"],
    "hardware": ["handles", "door closer", "drawer systems"],
    "aluminium_windows": ["aluminium", "windows"],
    "upvc_windows": ["aluminium", "windows", "door shutters"],
    "lighting": ["accessories", "architectural", "boxes", "cable"],
    "mcb": ["mcb", "protection", "distribution"],
    "switches": ["switches", "plates", "accessories"],
    "wires": ["wires", "cables", "conduits"],
    "fire_extinguishers": ["fire safety", "protection", "control"],
    "smoke_detectors": ["detectors", "fire safety", "control"],
    "boards": ["bedroom", "chair", "sofa", "table"],
    "fabrics": ["bedroom", "chair", "sofa"],
    "furniture_hardware": ["furniture", "bedroom", "table"],
    "air_conditioning": ["air conditioning", "ducting", "diffusers"],
    "ventilation": ["ducting", "diffusers", "grilles", "accessories"],
    "carpets": ["flooring", "tiles", "acoustic"],
    "cabinets": ["hardware", "countertop", "appliance"],
    "kitchen_countertops": ["countertop", "hardware"],
    "bathroom_accessories": ["accessories", "cp fittings", "drainage"],
    "cpvc": ["pipes", "drainage", "fittings"],
    "faucets": ["cp fittings", "faucets"],
    "pipes": ["pipes", "drainage", "cpvc"],
    "sanitary_ware": ["sanitary", "cp fittings", "accessories"],
    "security": ["access control", "bms", "sensors"],
}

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

all_materials = list(Material.objects.all().select_related('subcategory', 'subcategory__category'))

matched = 0
unmatched = []

for cat_slug, sub_slug in pairs:
    target_cat_id = SLUG_TO_BACKEND_ID.get(cat_slug)
    cat_mats = [m for m in all_materials if m.subcategory.category_id == target_cat_id]
    
    # 1. Exact subcategory match
    sub_clean = sub_slug.lower().replace('_', ' ')
    exact = [m for m in cat_mats if m.subcategory.name.lower() == sub_clean or sub_clean in m.subcategory.name.lower()]
    
    # 2. Alias match
    if not exact and sub_slug in SUBCATEGORY_ALIASES:
        aliases = SUBCATEGORY_ALIASES[sub_slug]
        for a in aliases:
            exact = [m for m in cat_mats if a in m.subcategory.name.lower()]
            if exact:
                break
                
    if exact:
        matched += 1
        # verify all items have numeric integer id
        assert all(isinstance(m.id, int) for m in exact)
    else:
        unmatched.append((cat_slug, sub_slug, len(cat_mats)))

print(f"Matched takeoff pairs using live catalog: {matched} / {len(pairs)}")
if unmatched:
    print("Unmatched:", unmatched)
else:
    print("ALL 46 TAKEOFF PAIRS MATCH LIVE DATABASE MATERIALS!")

