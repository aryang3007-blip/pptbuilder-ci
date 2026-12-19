"""
pptbuilder — a self-contained PowerPoint / Word / Excel builder.
===============================================================
A portable copy of AURA's "PPT Builder" rendering engine, with every
AURA-specific dependency (services/registry, the persistence vault, the usage
ledger, the feature-flag system) replaced by local, injectable equivalents so
this package runs in **any** Python project — no AURA server required.

Quick start
-----------
    import pptbuilder

    spec = {
        "title": "Quarterly Review",
        "slides": [
            {"kind": "title", "title": "Quarterly Review", "subtitle": "Q4 2026"},
            {"kind": "bullets", "title": "Highlights",
             "bullets": ["Revenue +18%", "Shipped the new engine", "NPS 62"]},
            {"kind": "stats", "title": "By the numbers",
             "stats": [{"value": "18%", "label": "Revenue growth"},
                       {"value": "62", "label": "NPS"}]},
            {"kind": "conclusion", "title": "Next steps",
             "bullets": ["Scale the engine", "Hire 3 SREs"]},
        ],
    }

    # Full pipeline: validate -> resolve visuals -> render -> motion.
    res = pptbuilder.generate("pptx", spec, folder="out")
    print(res["ok"], res.get("path"), res.get("message"))

    # Or render a deck directly, no motion/visuals:
    res = pptbuilder.build_pptx(spec, folder="out")

Optional AI images
------------------
    pptbuilder.set_image_provider_key("gemini-image", "AIza...")
    pptbuilder.generate("pptx", spec, folder="out",
                        options={"images": {"enabled": True, "count": 1}})

Dependencies: python-pptx, openpyxl, python-docx (and optionally ddgs for web
image search). See requirements.txt.
"""

from .builder import (
    build,
    build_pptx,
    build_xlsx,
    build_docx,
    capabilities as builder_capabilities,
    validate_pptx,
    THEMES,
    default_folder,
    MAX_SLIDES,
    MAX_ROWS,
    MAX_COLS,
    MAX_SECTIONS,
)
from .outline import (
    validate,
    system_prompt,
    user_prompt,
    SCHEMAS,
    RULES,
    expand_image_markers,
)
from . import animations as animations_mod
from . import visuals as visuals_mod
from . import images as images_mod
from . import image_sources as image_sources_mod
from .service import (
    generate,
    capabilities,
    set_image_provider_key,
    get_image_provider_key,
    set_images_enabled,
)
from .manifest import (
    themes,
    transitions,
    animations,
    image_providers,
    register_provider,
    defaults,
)

# A deck spec example a caller can copy, plus the schema strings, for callers
# that build prompts in their own UI.
__version__ = "1.0.0-standalone"

__all__ = [
    "build", "build_pptx", "build_xlsx", "build_docx", "generate",
    "capabilities", "builder_capabilities", "validate_pptx",
    "validate", "system_prompt", "user_prompt", "expand_image_markers",
    "THEMES", "default_folder", "MAX_SLIDES", "MAX_ROWS", "MAX_COLS",
    "MAX_SECTIONS", "SCHEMAS", "RULES",
    "animations_mod", "visuals_mod", "images_mod", "image_sources_mod",
    "set_image_provider_key", "get_image_provider_key", "set_images_enabled",
    "themes", "transitions", "animations", "image_providers",
    "register_provider", "defaults", "__version__",
]
