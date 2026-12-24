#!/usr/bin/env python3
"""Audit a Blockbench .bbmodel's per-face UVs against the texture actually used.

Read-only. This checks bookkeeping (bounds, integer rectangles, overlap, coverage),
not artistic quality or whether a particular Minecraft runtime can load the atlas.
Requires Pillow.
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import io
import json
import math
import sys
from collections import Counter
from pathlib import Path

try:
    from PIL import Image, ImageChops
except ImportError as exc:  # pragma: no cover - dependency message
    raise SystemExit("audit_atlas_uv.py needs Pillow: python -m pip install Pillow") from exc


def _decode_data_uri(source):
    if not isinstance(source, str) or not source.startswith("data:") or "," not in source:
        return None
    header, payload = source.split(",", 1)
    try:
        raw = base64.b64decode(payload) if ";base64" in header else payload.encode("utf-8")
        return Image.open(io.BytesIO(raw))
    except Exception:
        return None


def _rect(uv):
    if not isinstance(uv, (list, tuple)) or len(uv) != 4:
        raise ValueError("uv must have four numbers")
    if not all(isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) for v in uv):
        raise ValueError("uv values must be finite numbers")
    return [int(round(v)) for v in uv]


def audit(model_path, texture_path=None, compare_pixels=False):
    model_path = Path(model_path)
    data = json.loads(model_path.read_text(encoding="utf-8"))
    textures = data.get("textures") or []
    elements = [e for e in (data.get("elements") or []) if e.get("type", "cube") == "cube"]
    errors, warnings = [], []
    if not textures:
        errors.append("no textures on project")
        return {"ok": False, "errors": errors, "warnings": warnings}

    actual = None
    actual_source = None
    if texture_path:
        tp = Path(texture_path)
        if not tp.is_file():
            errors.append(f"texture file not found: {tp}")
        else:
            actual = Image.open(tp)
            actual.load()
            actual_source = str(tp.resolve())
    embedded = None
    for t in textures:
        if t.get("id") == "0" or t is textures[0]:
            embedded = _decode_data_uri(t.get("source"))
            break
    if actual is None and embedded is not None:
        actual = embedded
        actual_source = "embedded texture 0"
    if actual is None:
        tw, th = textures[0].get("width"), textures[0].get("height")
        if not tw or not th:
            errors.append("cannot determine texture dimensions; pass --texture PNG")
            return {"ok": False, "errors": errors, "warnings": warnings}
        fw, fh = tw, th
    else:
        fw, fh = actual.size
    tex = textures[0]
    declared = {
        "texture.width/height": [tex.get("width"), tex.get("height")],
        "texture.uv_width/uv_height": [tex.get("uv_width"), tex.get("uv_height")],
        "project.resolution": [data.get("resolution", {}).get("width"), data.get("resolution", {}).get("height")],
    }
    for k, pair in declared.items():
        if pair != [fw, fh]:
            warnings.append(f"{k} declares {pair}, actual/first-texture is [{fw}, {fh}]")

    counts = [0] * (fw * fh)
    rect_counter = Counter()
    faces = []
    invalid = 0
    noninteger = 0
    out_of_bounds = 0
    degenerate = 0
    unmapped = 0
    transparent_faces = 0
    texture_refs = Counter()
    rgba = None
    alpha_band = None
    if actual is not None:
        rgba = actual.convert("RGBA")
        alpha_band = rgba.getchannel("A").tobytes()

    for element in elements:
        for face_name, face in (element.get("faces") or {}).items():
            uv = face.get("uv")
            if face.get("texture") is None:
                unmapped += 1
                continue
            texture_refs[str(face.get("texture"))] += 1
            try:
                raw = _rect(uv)
            except ValueError as exc:
                invalid += 1
                faces.append({"cube": element.get("name"), "face": face_name, "error": str(exc)})
                continue
            x0, y0, x1, y1 = raw
            if any(float(v) != int(v) for v in uv if isinstance(v, float)):
                noninteger += 1
            if x0 > x1 or y0 > y1:
                # Descending storage is a convention choice, not an error by itself.
                x0, x1, y0, y1 = min(x0, x1), max(x0, x1), min(y0, y1), max(y0, y1)
            rect_counter[(x0, y0, x1, y1)] += 1
            if x0 == x1 or y0 == y1:
                degenerate += 1
                continue
            if x0 < 0 or y0 < 0 or x1 > fw or y1 > fh:
                out_of_bounds += 1
                continue
            live = 0
            for y in range(y0, y1):
                row = y * fw
                for x in range(x0, x1):
                    counts[row + x] += 1
                    if alpha_band is None or alpha_band[row + x] > 0:
                        live += 1
            if alpha_band is not None and live == 0:
                transparent_faces += 1
            faces.append({"cube": element.get("name"), "face": face_name, "rect": [x0, y0, x1, y1]})

    used_pixels = sum(1 for c in counts if c > 0)
    overlap_pixels = sum(1 for c in counts if c > 1)
    allocated_pixels = sum(c for c in counts)  # multiset of face-claimed pixels
    duplicates = [[list(k), n] for k, n in rect_counter.items() if n > 1]
    if invalid:
        errors.append(f"{invalid} faces have invalid UV data")
    if noninteger:
        warnings.append(f"{noninteger} faces have non-integer UV coordinates")
    if out_of_bounds:
        errors.append(f"{out_of_bounds} faces leave the atlas")
    if degenerate:
        errors.append(f"{degenerate} faces have zero-area UVs")
    if unmapped:
        errors.append(f"{unmapped} faces have no texture reference")
    if len(textures) > 1 or any(k != "0" for k in texture_refs):
        warnings.append(f"multiple textures/references present: refs={dict(texture_refs)}; this report audits texture 0 only")
    if overlap_pixels:
        errors.append(f"{overlap_pixels} atlas pixels are claimed by more than one face")
    if duplicates:
        warnings.append(f"{len(duplicates)} UV rectangles are intentionally or accidentally shared")
    if transparent_faces:
        warnings.append(f"{transparent_faces} faces sample only alpha=0 pixels")

    source_info = {}
    if actual_source:
        source_info = {"source": actual_source, "width": fw, "height": fh, "mode": None if actual is None else actual.mode}
        if actual is not None:
            digest = hashlib.sha256(actual.convert("RGBA").tobytes()).hexdigest()
            source_info["rgba_sha256"] = digest
    if texture_path and embedded is not None and actual is not None:
        if embedded.size != actual.size:
            errors.append("embedded texture and external PNG have different dimensions")
        else:
            diff = ImageChops.difference(embedded.convert("RGBA"), actual.convert("RGBA"))
            if any(high != 0 for _, high in diff.getextrema()):
                warnings.append("embedded texture differs visually from external PNG")
            else:
                source_info["embedded_rgba_matches_external"] = True
    if texture_path and compare_pixels and embedded is not None and actual is not None and embedded.size == actual.size:
        raw_a, raw_b = embedded.convert("RGB").tobytes(), actual.convert("RGB").tobytes()
        source_info["rgb_pixel_differences"] = sum(1 for i in range(0, len(raw_a), 3) if raw_a[i:i+3] != raw_b[i:i+3])

    report = {
        "ok": not errors,
        "model": str(model_path.resolve()),
        "texture": source_info,
        "counts": {
            "cubes": len(elements),
            "groups": len(data.get("groups") or []),
            "declared_faces": sum(len(e.get("faces") or {}) for e in elements),
            "audited_faces": len(faces),
            "texture_references": dict(texture_refs),
            "unique_uv_rectangles": len(rect_counter),
            "shared_rectangle_groups": len(duplicates),
            "invalid_uv_faces": invalid,
            "non_integer_uv_faces": noninteger,
            "zero_area_faces": degenerate,
            "out_of_bounds_faces": out_of_bounds,
            "transparent_only_faces": transparent_faces,
        },
        "atlas": {
            "pixels": fw * fh,
            "union_uv_pixels": used_pixels,
            "face_claim_area_pixels": allocated_pixels,
            "overlap_pixels": overlap_pixels,
            "uv_coverage_percent": round(used_pixels * 100.0 / (fw * fh), 3),
        },
        "warnings": warnings,
        "errors": errors,
    }
    return report


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("model", help="Blockbench .bbmodel")
    ap.add_argument("--texture", help="PNG actually used by the target runtime")
    ap.add_argument("--compare-pixels", action="store_true", help="also compare embedded/external RGB pixels")
    ap.add_argument("--output", help="write JSON report here (UTF-8)")
    a = ap.parse_args(argv)
    report = audit(a.model, a.texture, a.compare_pixels)
    text = json.dumps(report, ensure_ascii=False, indent=2)
    if a.output:
        Path(a.output).write_text(text + "\n", encoding="utf-8")
    print(text)
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
