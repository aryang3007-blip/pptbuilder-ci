# pptbuilder

A **standalone, dependency-free copy of AURA's PPT Builder rendering engine**.
It turns a simple JSON-like outline (a Python `dict`) into real Office files —
`.pptx`, `.xlsx`, `.docx` — with intentionally-designed slide layouts, optional
entrance animations and slide transitions, and an optional *Visual Resolution
Engine* that finds web images or generates AI images (then falls back to native
PowerPoint shapes so a deck **always completes**).

It was extracted from the `aura/services/docgen` package so it can live in any
project. **Every AURA-specific import has been replaced by a local equivalent:**

| AURA dependency | replaced by |
|---|---|
| `services/registry.py` + `manifest.json` | `pptbuilder/manifest.py` |
| `persistence.credential_vault` (API keys) | `set_image_provider_key()` / env vars |
| `persistence.repositories` (usage ledger) | no-op (no shared budget) |
| `persistence.feature_flags` | a module flag (`set_images_enabled`) |

The rendering code (`builder.py`, `animations.py`, `image_sources.py`, the
builders) is otherwise **byte-for-byte the same engine** that ships in AURA.

## Install

```bash
pip install -r requirements.txt
# or: pip install python-pptx openpyxl python-docx   (+ ddgs for web search)
```

## Use it

```python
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

# Full pipeline (validate -> visuals -> render -> motion):
res = pptbuilder.generate("pptx", spec, folder="out")
print(res["ok"], res.get("path"), res.get("message"))

# Or render directly, no motion/visuals:
res = pptbuilder.build_pptx(spec, folder="out")
```

Run the bundled example: `python -m pptbuilder.example`

### Slide kinds
`title`, `section`, `bullets`, `two-column`, `process`, `timeline`, `stats`,
`comparison`, `quote`, `image`, `conclusion`, `references`. See
`pptbuilder.outline.SCHEMAS` for the exact outline shape, and
`pptbuilder.outline.system_prompt()` / `user_prompt()` if you generate outlines
with an LLM.

### Themes / motion
`pptbuilder.themes()` → `professional-dark, professional-light, academic,
minimal, holiday, neon`. Pass `options={"theme": "neon", "transition": "fade",
"animation": "bounce", "speed": "med"}` to `generate()`.

### Optional images (search-first, AI fallback)
```python
pptbuilder.set_image_provider_key("gemini-image", "AIza...")   # or env GEMINI_IMAGE_KEY
res = pptbuilder.generate("pptx", spec, folder="out",
                          options={"images": {"enabled": True, "count": 1,
                                              "provider": "gemini"}})
```
Without a key, the engine reports honestly and falls back to native visuals —
it never fails the deck. Web search needs the optional `ddgs` package; AI
generation needs a configured provider key.

## API

| function | purpose |
|---|---|
| `generate(kind, spec, folder, options)` | full pipeline + motion |
| `build(kind, spec, folder, resolver)` | dispatch to a builder |
| `build_pptx / build_xlsx / build_docx(spec, folder)` | direct rendering |
| `capabilities()` | what is installed + themes/transitions/animations |
| `validate(kind, spec)` | outline validation |
| `system_prompt(kind, ...)` / `user_prompt(...)` | LLM prompt helpers |
| `set_image_provider_key(id, key)` / `get_image_provider_key(id)` | AI key registry |
| `set_images_enabled(bool)` | toggle AI image generation |
| `themes()` / `transitions()` / `animations()` / `image_providers()` | manifest lists |
| `default_folder()` | where files go (per-user `Downloads/pptbuilder`) |

All builders are honest: if `python-pptx` (etc.) is missing they say exactly
which `pip install` fixes it and refuse to write a fake file. Every generated
deck is re-opened and validated after save.
