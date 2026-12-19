"""
pptbuilder :: AI image generation for PPT slides
================================================
A standalone copy of AURA's ``docgen/images.py``. The wire format and the
per-provider logic are unchanged; only the AURA-specific dependencies were
swapped for local, injectable equivalents:

    AURA                                   ->  standalone
    ─────────────────────────────────────────────────────────────
    services.registry.image_providers()     ->  manifest.image_providers()
    persistence.credential_vault.get_key()  ->  set_provider_key() / env var
    persistence.repositories.usage_repo     ->  no-op (no ledger in standalone)
    persistence.feature_flags.is_on(...)    ->  module flag _IMAGES_ENABLED

Set a key with ``pptbuilder.set_image_key("gemini-image", "AIza...")`` or the
environment variable ``GEMINI_IMAGE_KEY`` (key id uppercased, dashes->underscores).
"""

import base64
import os
import threading
import time
import uuid

from .manifest import image_providers

# ── local, injectable key + policy registry (replaces AURA persistence) ──────
_KEYS = {}                        # keyId -> api key
_IMAGES_ENABLED = True            # Master-Control equivalent (ON by default)
_DEFAULT_IMAGE_INTERVAL = 5.0     # seconds between requests on one key

_MAX_IMG = 8 * 1024 * 1024
_THROTTLE_LOCK = threading.Lock()
_THROTTLE = {}                   # key_id -> last request timestamp (RPM pacing)

STYLE_HINTS = {
    "flat illustration": "flat vector illustration, clean shapes, poster quality",
    "photorealistic": "photorealistic, natural light, high detail",
    "3d render": "3d render, soft studio lighting, depth of field",
    "watercolor": "soft watercolor illustration, paper texture",
    "line art": "minimal line art, generous white space",
    "holiday": "festive illustration, warm golden accents, celebratory mood",
}


def set_provider_key(key_id, key):
    """Register the IMAGES-ONLY api key for a provider's ``keyId`` slot."""
    _KEYS[str(key_id)] = str(key or "")


def get_key(key_id):
    """Resolve a key from the registry, falling back to an env var.

    Env var name = key id uppercased with ``-`` -> ``_`` (e.g. ``gemini-image``
    -> ``GEMINI_IMAGE_KEY``). Keeps secrets out of source code.
    """
    k = _KEYS.get(str(key_id))
    if k:
        return k
    return os.environ.get(str(key_id).upper().replace("-", "_") + "_KEY") or ""


def set_images_enabled(on):
    """Toggle AI image generation (Master Controls equivalent)."""
    global _IMAGES_ENABLED
    _IMAGES_ENABLED = bool(on)


def is_images_enabled():
    return _IMAGES_ENABLED


def providers():
    return image_providers()


def _key_id(prov):
    """The IMAGES-ONLY key slot for a provider — the chat key is never read."""
    return str(prov.get("keyId") or prov.get("id") or "").strip()


def availability(key_fn=None):
    """Which image provider has its IMAGES-ONLY key right now."""
    out = []
    for p in providers():
        has = bool((key_fn or get_key)(_key_id(p)))
        out.append({**p, "hasKey": has})
    return out


def models_for(pid):
    """The provider's selectable models — the manifest is the single source."""
    prov = next((p for p in providers() if p["id"] == pid), None)
    if not prov:
        return []
    return list(prov.get("models") or [{"id": prov.get("model", ""),
                                        "label": prov.get("model", "")}])


def _prompt(style, topic_hint):
    hint = STYLE_HINTS.get(str(style or "").lower().strip())
    base = f"{topic_hint}. {hint}." if hint else str(topic_hint or "").strip()
    return (base + " No text, no watermark, no logos.").strip()


def _log_usage(provider, model, kind, status, detail=""):
    """Spend ledger — fire-and-forget; the ledger must never break a build.
    Standalone: nothing to record, so this is a no-op."""
    return None


def _budget_check(kind="image"):
    """(allowed, info) — True when the call may proceed.

    Standalone has no shared budget, so image generation is never blocked.
    """
    return True, {}


def _clip_err(text, n=110):
    """Provider error bodies are raw JSON — turn them into one short line."""
    s = " ".join(str(text or "").split())
    s = s.replace('"', "'").replace("\\n", " ")
    return s[:n] + ("…" if len(s) > n else "")


def _pace(key_id, min_interval, sleep_fn=time.sleep):
    """RPM guard: never fire two image requests at `key_id` closer than
    min_interval seconds apart (0 = off)."""
    if min_interval <= 0:
        return False, 0.0
    with _THROTTLE_LOCK:
        now = time.time()
        last = _THROTTLE.get(key_id, 0.0)
        wait = min_interval - (now - last)
        if wait > 0:
            sleep_fn(wait)
            return True, wait
    return False, 0.0


def _mark(key_id):
    """Record that a request was sent on this key's RPM budget."""
    with _THROTTLE_LOCK:
        _THROTTLE[key_id] = time.time()


def _save(data, outdir, mime=""):
    """Save with the right extension per the payload mime/magic bytes."""
    os.makedirs(outdir, exist_ok=True)
    ext = ".png"
    mt = str(mime or "").lower()
    if "jpeg" in mt or "jpg" in mt or data.startswith(b"\xff\xd8"):
        ext = ".jpg"
    elif "webp" in mt or (data.startswith(b"RIFF") and data[8:12] == b"WEBP"):
        ext = ".webp"
    path = os.path.join(outdir, f"pptbuilder-img-{uuid.uuid4().hex[:12]}{ext}")
    with open(path, "wb") as fh:
        fh.write(data)
    return path


def generate(prompt, style="flat illustration", provider="gemini", outdir=None,
             model=None, key_fn=None, urlopen_fn=None, base_override=None,
             retries=1, retry_delay=1.5, min_interval=None, sleep_fn=time.sleep):
    """
    Generate ONE image with the provider's (default or chosen) model.
    STRICT KEY SEPARATION: the request uses ONLY the provider's images-only
    key slot — never a chat key. Budget and RPM pacing are enforced locally.
    Returns {ok, path?, provider?, model?, message}.
    """
    # Master Controls equivalent: AI image generation must be explicitly on.
    if not _IMAGES_ENABLED:
        return {"ok": False, "off": True, "code": "feature_off",
                "message": "AI image generation is turned off — set "
                            "pptbuilder.set_images_enabled(True), or rely on "
                            "search-first visuals and native fallbacks."}

    prov = next((p for p in providers() if p["id"] == provider), None)
    if not prov:
        return {"ok": False, "message": f"unknown image provider '{provider}'"}
    choices = (prov.get("models") or [])
    default_model = prov.get("model") or (choices[0]["id"] if choices else "")
    use_model = str(model or default_model or "").strip()
    if choices and use_model and use_model not in {c["id"] for c in choices}:
        return {"ok": False, "message":
                f"unknown {prov['label']} image model '{use_model}'"}
    if not use_model:
        return {"ok": False, "message": f"no image model configured for {provider}"}
    key_id = _key_id(prov)
    key = (key_fn or get_key)(key_id)
    if not key:
        return {"ok": False, "message":
                f"no IMAGES-ONLY key for {prov['label']} — call "
                f"pptbuilder.set_image_key('{key_id}', 'YOUR_KEY') or set the "
                f"{key_id.upper().replace('-', '_')}_KEY environment variable."}

    # ── spend guard: block BEFORE the wire so a quota hit costs nothing ──
    allowed, info = _budget_check("image")
    if not allowed:
        used, cap = info.get("used", 0), info.get("cap", 0)
        msg = (f"daily image budget reached ({used}/{cap}) — the image was NOT "
               f"sent.")
        _log_usage(key_id, use_model, "image", "blocked", msg)
        return {"ok": False, "blocked": True, "message": msg,
                "provider": provider, "model": use_model, "keyId": key_id}

    # ── RPM pacing: never burst requests on one key ──
    if min_interval is None:
        min_interval = _DEFAULT_IMAGE_INTERVAL
    paced, waited = _pace(key_id, float(min_interval), sleep_fn=sleep_fn)

    import json
    import urllib.error
    import urllib.request

    full = _prompt(style, prompt)
    mime = ""
    last_err = ""
    attempts = 1 + max(0, int(retries))
    _mark(key_id)  # this key's RPM budget is consumed now
    for attempt in range(attempts):
        try:
            if prov["kind"] == "gemini-image":
                url = (base_override or "https://generativelanguage.googleapis.com/v1beta") \
                    + f"/models/{use_model}:generateContent?key={key}"
                body = json.dumps({
                    "contents": [{"parts": [{"text": full}]}],
                    "generationConfig": {"responseModalities": ["TEXT", "IMAGE"]},
                }).encode()
                req = urllib.request.Request(url, data=body,
                                             headers={"Content-Type": "application/json"})
                resp = json.loads((urlopen_fn or urllib.request.urlopen)(req).read())
                b64 = ""
                for cand in resp.get("candidates") or []:
                    for part in (cand.get("content") or {}).get("parts") or []:
                        inline = part.get("inlineData") or part.get("inline_data") or {}
                        if inline.get("data"):
                            b64 = inline["data"]
                            mime = inline.get("mimeType") or inline.get("mime_type") or ""
                            break
                    if b64:
                        break
            elif prov["kind"] == "imagen":  # legacy Imagen :predict
                url = (base_override or "https://generativelanguage.googleapis.com/v1beta") \
                    + f"/models/{use_model}:predict?key={key}"
                body = json.dumps({"instances": [{"prompt": full}],
                                   "parameters": {"sampleCount": 1}}).encode()
                req = urllib.request.Request(url, data=body,
                                             headers={"Content-Type": "application/json"})
                resp = json.loads((urlopen_fn or urllib.request.urlopen)(req).read())
                b64 = ((resp.get("predictions") or [{}])[0].get("bytesBase64Encoded") or "")
            elif prov["kind"] == "openai-images":
                url = "https://api.openai.com/v1/images/generations"
                body = json.dumps({"model": use_model, "prompt": full, "n": 1,
                                   "size": "1024x1024", "response_format": "b64_json"}).encode()
                req = urllib.request.Request(url, data=body, headers={
                    "Content-Type": "application/json",
                    "Authorization": f"Bearer {key}"})
                resp = json.loads((urlopen_fn or urllib.request.urlopen)(req).read())
                b64 = (resp.get("data") or [{}])[0].get("b64_json") or ""
            elif prov["kind"] == "openrouter-images":
                url = "https://openrouter.ai/api/v1/images"
                body = json.dumps({"model": use_model, "prompt": full, "n": 1}).encode()
                req = urllib.request.Request(url, data=body, headers={
                    "Content-Type": "application/json",
                    "Authorization": f"Bearer {key}"})
                resp = json.loads((urlopen_fn or urllib.request.urlopen)(req).read())
                item = (resp.get("data") or [{}])[0]
                b64 = item.get("b64_json") or ""
                mime = item.get("media_type") or mime
            else:
                return {"ok": False, "message": f"unsupported image provider kind '{prov['kind']}'"}
            break  # succeeded
        except urllib.error.HTTPError as e:
            last_err = f"{prov['label']} HTTP {e.code}: {_clip_err(e.read().decode('utf-8', 'ignore'))}"
            # 429/503 are transient quota/spike errors — retry with backoff.
            if e.code in (429, 503) and attempt < attempts - 1:
                time.sleep(retry_delay * (attempt + 1))
                continue
            _log_usage(key_id, use_model, "image", "error", last_err)
            return {"ok": False, "message": last_err}
        except Exception as e:
            last_err = f"{prov['label']} failed: {_clip_err(e)}"
            _log_usage(key_id, use_model, "image", "error", last_err)
            return {"ok": False, "message": last_err}

    if not b64:
        _log_usage(key_id, use_model, "image", "error", "no image data")
        return {"ok": False, "message": f"{prov['label']} returned no image data"}
    try:
        data = base64.b64decode(b64)
    except Exception as e:
        _log_usage(key_id, use_model, "image", "error", "bad base64")
        return {"ok": False, "message": f"{prov['label']} returned bad base64: {e}"}
    if len(data) > _MAX_IMG:
        _log_usage(key_id, use_model, "image", "error", "too large")
        return {"ok": False, "message": f"generated image too large ({len(data)} bytes)"}
    try:
        path = _save(data, outdir or os.path.expanduser("~/Documents/pptbuilder/images"), mime)
    except Exception as e:
        _log_usage(key_id, use_model, "image", "error", f"save: {e}")
        return {"ok": False, "message": f"could not save image: {e}"}
    _log_usage(key_id, use_model, "image", "ok", f"{len(data)} bytes")
    return {"ok": True, "path": path, "provider": provider, "model": use_model,
            "keyId": key_id, "paced": paced, "bytes": len(data),
            "mime": mime or "image/png"}
