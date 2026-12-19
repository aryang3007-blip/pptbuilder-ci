"""
pptbuilder :: local manifest
============================
A self-contained replacement for AURA's ``services/registry.py`` +
``manifest.json``. It holds only "what is available" data — themes,
transitions, animations, image providers and per-feature defaults — so the
package has **no AURA imports** and runs in any project.

The palette colours themselves still live in ``builder.THEMES`` (copied
verbatim from AURA); this module only lists the theme *names* and the
defaults the build service falls back to.
"""

# ── theme names (palettes are in builder.THEMES) ────────────────────────────
THEMES = [
    "professional-dark",
    "professional-light",
    "academic",
    "minimal",
    "holiday",
    "neon",
]

TRANSITIONS = [
    "none", "fade", "push", "wipe", "split", "circle", "cover",
    "uncover", "zoom", "comb", "wheel", "plus", "random",
]

ANIMATIONS = ["none", "bounce", "float", "fade-in", "zoom-in"]

# ── image providers understood by images.generate ───────────────────────────
# A faithful copy of AURA's manifest.imageProviders. Add your own provider dict
# here, or call pptbuilder.images.register_provider({...}).
IMAGE_PROVIDERS = [
    {
        "id": "gemini",
        "keyId": "gemini-image",
        "label": "Google Gemini · Nano Banana",
        "kind": "gemini-image",
        "model": "gemini-3.1-flash-image",
        "models": [
            {"id": "gemini-3.1-flash-image", "label": "Nano Banana 2 · Flash Image"},
            {"id": "gemini-3.1-flash-lite-image", "label": "Nano Banana 2 Lite"},
            {"id": "gemini-3-pro-image", "label": "Nano Banana Pro"},
            {"id": "gemini-2.5-flash-image", "label": "Nano Banana (2.5 Flash Image)"},
        ],
    },
    {
        "id": "openai",
        "keyId": "openai-image",
        "label": "OpenAI · gpt-image-1",
        "kind": "openai-images",
        "model": "gpt-image-1",
        "models": [{"id": "gpt-image-1", "label": "gpt-image-1"}],
    },
    {
        "id": "openrouter",
        "keyId": "openrouter-image",
        "label": "OpenRouter · Nano Banana (Gemini)",
        "kind": "openrouter-images",
        "model": "google/gemini-3.1-flash-image",
        "models": [
            {"id": "google/gemini-3.1-flash-image", "label": "Nano Banana 2 · Flash Image"},
            {"id": "google/gemini-3.1-flash-lite-image", "label": "Nano Banana 2 Lite"},
            {"id": "google/gemini-3-pro-image", "label": "Nano Banana Pro"},
            {"id": "google/gemini-2.5-flash-image", "label": "Nano Banana (2.5)"},
        ],
    },
]

# ── per-feature defaults (mirrors AURA's registry.defaults) ─────────────────
_DEFAULTS = {
    "pptx": {
        "slides": 10,
        "theme": "professional-dark",
        "transition": "fade",
        "speed": "med",
        "animation": "none",
        "model": "gemini-3.8-flash",
        "images": {
            "enabled": False,   # OFF by default — decks build fine without it
            "count": 1,
            "style": "flat illustration",
            "provider": "gemini",
            "model": "gemini-3.1-flash-image",
            "keyId": "gemini-image",
            "mode": "smart",
            "sourcePreference": "auto",
        },
    },
    "docx": {"sections": 6},
    "xlsx": {"sheets": 1},
}


def themes():
    return list(THEMES)


def transitions():
    return list(TRANSITIONS)


def animations():
    return list(ANIMATIONS)


def image_providers():
    return [dict(p) for p in IMAGE_PROVIDERS]


def register_provider(provider):
    """Add/extend an image provider at runtime (e.g. a private gateway)."""
    if not isinstance(provider, dict) or not provider.get("id"):
        raise ValueError("provider needs at least an 'id'")
    IMAGE_PROVIDERS[:] = [p for p in IMAGE_PROVIDERS if p["id"] != provider["id"]]
    IMAGE_PROVIDERS.append(provider)


def defaults(fid):
    return dict(_DEFAULTS.get(fid, {}))
