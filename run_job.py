#!/usr/bin/env python3
"""CLI bridge for running the /pptbuilder package in GitHub Actions / CI."""
import argparse
import hashlib
import json
import os
import shutil
import sys
from pathlib import Path
from urllib.parse import urlparse

import requests
from PIL import Image, ImageEnhance, ImageOps


def clean(value):
    return " ".join(str(value or "").split()).strip()


def atomic_json(path: Path, payload: dict):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)


def normalize_photo(src_path: Path, out_dir: Path) -> Path:
    """EXIF-orient and lightly clean phone photos/scans without stretching."""
    out_dir.mkdir(parents=True, exist_ok=True)
    raw = src_path.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()[:16]
    dest = out_dir / f"asset-{digest}.jpg"
    if dest.exists():
        return dest
    with Image.open(src_path) as im:
        im = ImageOps.exif_transpose(im).convert("RGB")
        im = ImageOps.autocontrast(im, cutoff=1)
        im = ImageEnhance.Contrast(im).enhance(1.06)
        im.thumbnail((1600, 1200), Image.Resampling.LANCZOS)
        im.save(dest, "JPEG", quality=90, optimize=True)
    return dest


def resolve_user_assets(spec: dict, work_dir: Path) -> dict:
    """Download/normalize HTTPS user_assets into slide-targeted mappings."""
    assets = spec.get("user_assets")
    if not isinstance(assets, list) or not assets:
        return {}
    dl_dir = work_dir / "assets_raw"
    clean_dir = work_dir / "assets_clean"
    dl_dir.mkdir(parents=True, exist_ok=True)
    session = requests.Session()
    by_slide = {}
    globals_list = []

    for idx, entry in enumerate(assets):
        if isinstance(entry, dict):
            url = clean(entry.get("url") or entry.get("path") or "")
            slide_idx = entry.get("slide_index")
            if slide_idx is None and entry.get("slide") is not None:
                slide_idx = int(entry["slide"]) - 1
        else:
            url = clean(entry)
            slide_idx = None
        if not url:
            continue
        try:
            if url.startswith(("https://", "http://")):
                parsed = urlparse(url)
                if parsed.scheme != "https" or not parsed.netloc:
                    continue
                fname = dl_dir / f"dl-{idx}-{hashlib.sha256(url.encode()).hexdigest()[:12]}"
                if not fname.exists():
                    resp = session.get(url, timeout=25, headers={"User-Agent": "PPTBuilderCI/1.0"})
                    resp.raise_for_status()
                    fname.write_bytes(resp.content)
                local_img = normalize_photo(fname, clean_dir)
            else:
                local_path = Path(url).expanduser()
                if not local_path.is_file():
                    continue
                local_img = normalize_photo(local_path, clean_dir)
            if slide_idx is not None:
                by_slide.setdefault(int(slide_idx), []).append(str(local_img))
            else:
                globals_list.append(str(local_img))
        except Exception:
            continue

    slides = spec.get("slides") or []
    for i, slide in enumerate(slides):
        if not isinstance(slide, dict):
            continue
        if slide.get("image"):
            continue
        if i in by_slide and by_slide[i]:
            slide["image"] = by_slide[i][0]
        elif globals_list:
            slide["image"] = globals_list[i % len(globals_list)]
    return {"targeted_slides": sorted(by_slide.keys()), "global_count": len(globals_list)}


def main():
    parser = argparse.ArgumentParser(description="Run pptbuilder from a JSON spec.")
    parser.add_argument("--input", required=True)
    parser.add_argument("--state", default="state.json")
    parser.add_argument("--output", default="deck.pptx")
    parser.add_argument("--report", default="build_report.json")
    parser.add_argument("--work-dir", default="out")
    parser.add_argument("--min-slides", type=int, default=None)
    parser.add_argument("--allow-short", action="store_true")
    args = parser.parse_args()

    spec_path = Path(args.input)
    state_path = Path(args.state)
    output_path = Path(args.output)
    report_path = Path(args.report)
    work_dir = Path(args.work_dir)

    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    slides = spec.get("slides")
    if not isinstance(slides, list) or not slides:
        raise SystemExit("spec.json must contain a non-empty slides[] array")

    min_slides = args.min_slides if args.min_slides is not None else int(
        spec.get("minimum_slides", spec.get("requested_slides", 50))
    )
    warnings = []
    if len(slides) < min_slides and not args.allow_short:
        warnings.append(
            f"Only {len(slides)} slide(s) supplied; requested/minimum count is {min_slides}. No filler slides added."
        )

    spec_hash = hashlib.sha256(
        json.dumps(spec, sort_keys=True, ensure_ascii=False).encode("utf-8")
    ).hexdigest()

    asset_info = resolve_user_assets(spec, work_dir)

    # Wire optional Gemini image key from env if present.
    gemini_key = os.getenv("GEMINI_IMAGE_KEY") or os.getenv("GEMINI_API_KEY") or ""
    images_opts = dict(spec.get("images") or {})
    images_enabled = bool(images_opts.get("enabled", False))

    # Ensure repo root is on sys.path so `import pptbuilder` resolves.
    repo_root = Path(__file__).resolve().parent
    if str(repo_root) not in sys.path:
        sys.path.insert(0, str(repo_root))

    import pptbuilder  # noqa: E402

    if gemini_key:
        try:
            pptbuilder.set_image_provider_key("gemini-image", gemini_key)
        except Exception:
            pass
    try:
        pptbuilder.set_images_enabled(images_enabled)
    except Exception:
        pass

    options = {
        "theme": spec.get("theme") or "professional-dark",
        "transition": spec.get("transition") or "fade",
        "speed": spec.get("speed") or "med",
        "animation": spec.get("animation") or "none",
        "images": {
            "enabled": images_enabled,
            "count": int(images_opts.get("count") or 1),
            "style": images_opts.get("style") or spec.get("image_style") or "studio illustration",
            "provider": images_opts.get("provider") or "gemini",
            "mode": images_opts.get("mode") or "smart",
            "sourcePreference": images_opts.get("sourcePreference") or "auto",
        },
    }

    res = pptbuilder.generate("pptx", spec, folder=str(work_dir), options=options)
    ok = bool(res and res.get("ok"))
    built_path = Path(res["path"]) if (res and res.get("path")) else None

    if ok and built_path and built_path.is_file():
        output_path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(built_path, output_path)

    report = {
        "ok": ok,
        "spec_hash": spec_hash,
        "slide_count": len(slides),
        "warnings": warnings,
        "assets": asset_info,
        "output": str(output_path) if output_path.exists() else None,
        "builder_message": (res or {}).get("message", ""),
        "images": (res or {}).get("images", {}),
        "motion": (res or {}).get("motion", {}),
    }
    state = {
        "spec_hash": spec_hash,
        "status": "completed" if ok else "failed",
        "slide_count": len(slides),
        "failed": [] if ok else list(range(1, len(slides) + 1)),
    }
    atomic_json(report_path, report)
    atomic_json(state_path, state)

    if not ok:
        print(f"ERROR: pptbuilder.generate failed: {report['builder_message']}", file=sys.stderr)
        return 1
    print(f"OK: wrote {output_path} ({len(slides)} slides)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
